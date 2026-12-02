import argparse
import hashlib
import json
from importlib.metadata import version as package_version
from pathlib import Path

import sqlalchemy as sa

from app.core.database import Base as CurrentBase
from app.core.production import EXPECTED_REVISION
import app.core.models
from baselines.revision_0015_schema import Base as BaselineBase
from baselines.revision_0015_seed import ALEMBIC_REVISION, BASELINE_ID
from scripts.private_database_url import read_url
from scripts.schema_inventory import native_inventory, native_objects, schema_comparison
from scripts.seed_inventory import seed_differences


def verify_baseline_files():
    root = Path(__file__).resolve().parents[1] / "baselines"
    manifest = json.loads((root / "revision_0015_manifest.json").read_text(encoding="utf-8"))
    if manifest.get("baseline_id") != BASELINE_ID or manifest.get("alembic_revision") != ALEMBIC_REVISION:
        raise ValueError("Baseline identity mismatch")
    for filename, key in (("revision_0015_schema.py", "schema_sha256"), ("revision_0015_seed.py", "seed_sha256")):
        if hashlib.sha256((root / filename).read_bytes()).hexdigest() != manifest.get(key):
            raise ValueError("Baseline integrity mismatch")
    return manifest


def comparison_result(differences, unsupported):
    if differences:
        return "Mismatch", 2
    if unsupported:
        return "Incomplete", 3
    return "Match", 0


def revision_differences(has_table, revisions, expected_revision, candidate):
    if candidate:
        return [] if not has_table else [{"field": "alembic_version", "expected": "absent", "observed": revisions}]
    return [] if has_table and revisions == [expected_revision] else [{"field": "alembic_version", "expected": [expected_revision], "observed": revisions}]


def object_differences(objects, candidate):
    if not candidate:
        return []
    return [{"field": "unexpected_native_objects", "kind": kind, "observed": names} for kind, names in sorted(objects.items()) if names]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url-file", required=True, type=Path)
    parser.add_argument("--reference", choices=("model", "baseline"), default="model")
    parser.add_argument("--candidate", action="store_true")
    args = parser.parse_args()
    try:
        manifest = verify_baseline_files() if args.reference == "baseline" else None
        url = read_url(args.url_file)
        engine = sa.create_engine(url, pool_pre_ping=False, echo=False, hide_parameters=True, connect_args={"charset": "utf8mb4", "connect_timeout": 5})
    except Exception:
        raise SystemExit("The private MariaDB URL file could not be loaded") from None
    result_emitted = False
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("START TRANSACTION READ ONLY")
            inspector = sa.inspect(connection)
            has_revision_table = inspector.has_table("alembic_version")
            revisions = sorted(connection.scalars(sa.text("SELECT version_num FROM alembic_version"))) if has_revision_table else []
            metadata = CurrentBase.metadata if args.reference == "model" else BaselineBase.metadata
            native = native_inventory(connection)
            objects = native_objects(connection)
            differences, schema_unsupported, audit_findings = schema_comparison(connection, metadata, native)
            expected_revision = EXPECTED_REVISION if args.reference == "model" else ALEMBIC_REVISION
            differences.extend(revision_differences(has_revision_table, revisions, expected_revision, args.candidate))
            differences.extend(object_differences(objects, args.candidate))
            unsupported = ["native_object_visibility_requires_admin_socket", "physical_ddl_equivalence", *schema_unsupported]
            seed_checked = args.candidate or args.reference == "baseline"
            seed_issues = seed_differences(connection, exact=args.candidate) if seed_checked else []
            differences.extend(seed_issues)
            if args.reference == "baseline":
                if not args.candidate:
                    unsupported.append("additional_user_or_operator_seed_rows_are_not_classified")
                if manifest.get("approved") is not True or not manifest.get("collation") or not manifest.get("storage_engine"):
                    unsupported.append("baseline_collation_and_engine_pending_operator_confirmation")
                else:
                    if sa.__version__ != manifest.get("sqlalchemy_version"):
                        differences.append({"field": "sqlalchemy_compiler_version", "expected": manifest.get("sqlalchemy_version"), "observed": sa.__version__})
                    driver_version = package_version("PyMySQL")
                    if driver_version != manifest.get("pymysql_version"):
                        differences.append({"field": "database_driver_version", "expected": manifest.get("pymysql_version"), "observed": driver_version})
                    server_version = connection.scalar(sa.text("SELECT VERSION()"))
                    if server_version != manifest.get("mariadb_version"):
                        differences.append({"field": "mariadb_version", "expected": manifest.get("mariadb_version"), "observed": server_version})
                    sql_mode = connection.scalar(sa.text("SELECT @@sql_mode"))
                    if sql_mode != manifest.get("sql_mode"):
                        differences.append({"field": "sql_mode", "expected": manifest.get("sql_mode"), "observed": sql_mode})
                    if native["database_charset"].lower() != manifest["character_set"].lower() or native["database_collation"].lower() != manifest["collation"].lower():
                        differences.append({"field": "database_character_set_or_collation", "expected": [manifest["character_set"], manifest["collation"]], "observed": [native["database_charset"], native["database_collation"]]})
                    for name, engine, collation in native["tables"]:
                        if name != "alembic_version" and (engine.lower() != manifest["storage_engine"].lower() or collation.lower() != manifest["collation"].lower()):
                            differences.append({"table": name, "field": "engine_or_collation", "expected": [manifest["storage_engine"], manifest["collation"]], "observed": [engine, collation]})
            else:
                if not args.candidate:
                    unsupported.append("seed_comparison_not_requested_for_model_reference")
            result, exit_status = comparison_result(differences, unsupported)
            domains = {
                "structural_schema_verification": "Mismatch" if any(item.get("table") or item.get("field") == "alembic_version" for item in differences) else ("Incomplete" if schema_unsupported else "Represented Fields Match"),
                "native_database_object_verification": "Mismatch" if args.candidate and any(objects.values()) else "Incomplete: metadata visibility requires independent administrator evidence",
                "seed_verification": ("Mismatch" if seed_issues else "Exact Candidate Match") if args.candidate else ("Required Rows Match; extras not classified" if seed_checked and not seed_issues else "Mismatch" if seed_issues else "Not Verified"),
                "physical_ddl_equivalence": "Not Verified",
                "baseline_provenance": "Not Verified: local hashes do not authenticate origin",
                "environment_profile_approval": "Approved" if manifest is not None and manifest.get("approved") is True else "Pending",
                "user_data_verification": "Not Verified: separate release obligation",
                "file_storage_verification": "Not Verified: separate release obligation",
                "overall_release_readiness": "Blocked",
            }
            print(json.dumps({"mode": "candidate" if args.candidate else "installed", "reference": args.reference, "expected_revision": expected_revision, "revision_table_present": has_revision_table, "database_revisions": revisions, "native_inventory": native, "native_objects": objects, "verification_domains": domains, "audit_findings": audit_findings, "historical_fk_index_creation": "Not Verified; informational audit finding distinct from structural support", "differences": differences, "represented_fields_match": not differences, "result": result, "overall_verification": "Not Verified" if unsupported else result, "unsupported_or_not_verified": sorted(set(unsupported))}, ensure_ascii=False, indent=2, sort_keys=True))
            result_emitted = True
            return exit_status
    except Exception:
        raise SystemExit("Schema inspection failed; inspect private operator logs") from None
    finally:
        try:
            engine.dispose()
        except Exception:
            if not result_emitted:
                raise SystemExit("Schema inspection cleanup failed") from None


if __name__ == "__main__":
    raise SystemExit(main())
