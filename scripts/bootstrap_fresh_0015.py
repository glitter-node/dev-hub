import argparse
import hashlib
import json
import re
from importlib.metadata import version as package_version
from pathlib import Path

import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from sqlalchemy.schema import CreateIndex, CreateTable

from baselines.revision_0015_schema import Base
from baselines.revision_0015_seed import ALEMBIC_REVISION, BASELINE_ID, CATEGORIES, GRANTS, MODERATION_POLICY, PERMISSIONS, ROLES, TECHNOLOGIES, technology_slug
from scripts.private_database_url import read_url
from scripts.schema_inventory import native_inventory, native_objects, schema_comparison
from scripts.seed_inventory import seed_differences


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "baselines" / "revision_0015_manifest.json"
SCHEMA = ROOT / "baselines" / "revision_0015_schema.py"
SEED = ROOT / "baselines" / "revision_0015_seed.py"


class BootstrapError(Exception):
    pass


def validate_manifest(connection):
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if manifest.get("baseline_id") != BASELINE_ID or manifest.get("alembic_revision") != ALEMBIC_REVISION:
        raise BootstrapError("Baseline identity mismatch")
    for path, key in ((SCHEMA, "schema_sha256"), (SEED, "seed_sha256")):
        if hashlib.sha256(path.read_bytes()).hexdigest() != manifest.get(key):
            raise BootstrapError("Baseline integrity mismatch")
    if manifest.get("approved") is not True:
        raise BootstrapError("Baseline physical profile is pending approval")
    for key in ("character_set", "collation", "storage_engine", "mariadb_version", "sqlalchemy_version", "pymysql_version"):
        if not isinstance(manifest.get(key), str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", manifest[key]):
            raise BootstrapError("Incomplete baseline physical profile")
    if not isinstance(manifest.get("sql_mode"), str):
        raise BootstrapError("Incomplete baseline physical profile")
    if manifest["character_set"] != "utf8mb4" or manifest["storage_engine"].lower() != "innodb":
        raise BootstrapError("Unsupported baseline physical profile")
    if sa.__version__ != manifest["sqlalchemy_version"]:
        raise BootstrapError("SQLAlchemy version differs from approved baseline")
    if package_version("PyMySQL") != manifest["pymysql_version"] or connection.engine.dialect.name != "mysql" or connection.engine.dialect.driver != "pymysql":
        raise BootstrapError("Database driver differs from approved baseline")
    version = connection.scalar(sa.text("SELECT VERSION()"))
    if version != manifest["mariadb_version"] or "mariadb" not in version.lower():
        raise BootstrapError("MariaDB version differs from approved baseline")
    if connection.scalar(sa.text("SELECT @@sql_mode")) != manifest["sql_mode"]:
        raise BootstrapError("SQL mode differs from approved baseline")
    native = native_inventory(connection)
    if native["database_charset"].lower() != manifest["character_set"].lower() or native["database_collation"].lower() != manifest["collation"].lower():
        raise BootstrapError("Database charset or collation differs from approved baseline")
    return manifest


def empty_database(connection):
    queries = (
        "SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE()",
        "SELECT TRIGGER_NAME FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = DATABASE()",
        "SELECT ROUTINE_NAME FROM information_schema.ROUTINES WHERE ROUTINE_SCHEMA = DATABASE()",
        "SELECT EVENT_NAME FROM information_schema.EVENTS WHERE EVENT_SCHEMA = DATABASE()",
    )
    for query in queries:
        if connection.execute(sa.text(query)).first() is not None:
            raise BootstrapError("Target database is not empty")


def verify_metadata_privileges(connection, database):
    required = {"SELECT", "INSERT", "CREATE", "INDEX", "REFERENCES", "SHOW VIEW", "TRIGGER", "EVENT", "CREATE ROUTINE", "ALTER ROUTINE", "EXECUTE"}
    grants = [row[0] for row in connection.exec_driver_sql("SHOW GRANTS FOR CURRENT_USER()").all()]
    escaped_database = database.replace(chr(92), chr(92) * 2).replace("_", chr(92) + "_").replace("%", chr(92) + "%").replace("`", "``")
    target = f"`{escaped_database}`.*"
    scoped = set()
    for grant in grants:
        if not grant.startswith("GRANT ") or " ON " not in grant or " WITH GRANT OPTION" in grant:
            raise BootstrapError("Unsupported or grantable database privilege")
        privilege_clause, scope_clause = grant.split(" ON ", 1)
        scope = scope_clause.split(" TO ", 1)[0]
        privileges = privilege_clause.removeprefix("GRANT ")
        parsed = {item.strip().upper() for item in privileges.split(",")}
        if scope == "*.*":
            if parsed != {"USAGE"}:
                raise BootstrapError("Unexpected global database privilege")
            continue
        if scope != target:
            raise BootstrapError("Unexpected database privilege scope")
        scoped.update(parsed)
    if "ALL PRIVILEGES" not in scoped and not required.issubset(scoped):
        raise BootstrapError("Metadata visibility privileges are insufficient")


def verify_lock_owner(connection, lock_name, connection_id):
    owner = connection.scalar(sa.text("SELECT IS_USED_LOCK(:name)"), {"name": lock_name})
    current = connection.scalar(sa.text("SELECT CONNECTION_ID()"))
    if owner != connection_id or current != connection_id:
        raise BootstrapError("Bootstrap connection or lock ownership changed")


def create_schema(connection, manifest, lock_name, connection_id):
    for table in Base.metadata.sorted_tables:
        verify_lock_owner(connection, lock_name, connection_id)
        table.dialect_options["mysql"]["engine"] = manifest["storage_engine"]
        table.dialect_options["mysql"]["charset"] = manifest["character_set"]
        table.dialect_options["mysql"]["collate"] = manifest["collation"]
        connection.execute(CreateTable(table))
        for index in sorted(table.indexes, key=lambda item: item.name):
            verify_lock_owner(connection, lock_name, connection_id)
            connection.execute(CreateIndex(index))
    connection.commit()


def create_seeds(connection):
    with connection.begin():
        for identifier, name in ROLES:
            connection.execute(sa.text("INSERT INTO roles (id, name) VALUES (:id, :name)"), {"id": identifier, "name": name})
        for identifier, name in PERMISSIONS:
            connection.execute(sa.text("INSERT INTO permissions (id, name) VALUES (:id, :name)"), {"id": identifier, "name": name})
        role_ids = {name: identifier for identifier, name in ROLES}
        permission_ids = {name: identifier for identifier, name in PERMISSIONS}
        for role, permission in GRANTS:
            connection.execute(sa.text("INSERT INTO role_permissions (role_id, permission_id) VALUES (:role_id, :permission_id)"), {"role_id": role_ids[role], "permission_id": permission_ids[permission]})
        for order, (name, slug) in enumerate(CATEGORIES):
            connection.execute(sa.text("INSERT INTO categories (name, slug, description, active, sort_order, created_at, updated_at) VALUES (:name, :slug, '', 1, :sort_order, UTC_TIMESTAMP(), UTC_TIMESTAMP())"), {"name": name, "slug": slug, "sort_order": order})
        order = 0
        for kind, names in TECHNOLOGIES:
            for name in names:
                connection.execute(sa.text("INSERT INTO technologies (name, slug, kind, description, active, sort_order, created_at, updated_at) VALUES (:name, :slug, :kind, '', 1, :sort_order, UTC_TIMESTAMP(), UTC_TIMESTAMP())"), {"name": name, "slug": technology_slug(name), "kind": kind, "sort_order": order})
                order += 1
        connection.execute(sa.text("INSERT INTO moderation_policy (id, intake_enabled, reports_per_hour, updated_at) VALUES (:id, :intake_enabled, :reports_per_hour, UTC_TIMESTAMP())"), MODERATION_POLICY)


def verify_schema(connection, manifest, with_revision=False):
    native = native_inventory(connection)
    differences, unsupported, _ = schema_comparison(connection, Base.metadata, native)
    expected_tables = set(Base.metadata.tables)
    physical_tables = {row[0] for row in native["tables"]} - {"alembic_version"}
    if physical_tables != expected_tables or differences or unsupported:
        raise BootstrapError("Baseline schema differs from physical schema")
    if any(native_objects(connection).values()):
        raise BootstrapError("Unexpected native database object")
    if any(engine.lower() != manifest["storage_engine"].lower() or collation.lower() != manifest["collation"].lower() for name, engine, collation in native["tables"] if name != "alembic_version"):
        raise BootstrapError("Table engine or collation differs from approved baseline")
    has_revision_table = sa.inspect(connection).has_table("alembic_version")
    if has_revision_table != with_revision:
        raise BootstrapError("Alembic revision table differs from handoff state")
    revisions = sorted(connection.scalars(sa.text("SELECT version_num FROM alembic_version"))) if has_revision_table else []
    if revisions != ([ALEMBIC_REVISION] if with_revision else []):
        raise BootstrapError("Alembic revision differs from baseline handoff state")


def verify_seeds(connection):
    if seed_differences(connection, exact=True):
        raise BootstrapError("Required baseline seed differs from physical data")


def handoff(connection):
    configuration = Config(str(ROOT / "alembic.ini"))
    configuration.set_main_option("script_location", str(ROOT / "migrations"))
    configuration.set_main_option("prepend_sys_path", str(ROOT))
    configuration.attributes["connection"] = connection
    command.stamp(configuration, ALEMBIC_REVISION)


def bootstrap(args):
    stage = "configuration validation"
    engine = None
    lock_connection = None
    lock_name = None
    connection_id = None
    lock_acquired = False
    try:
        if args.confirm_bootstrap != BASELINE_ID or args.target_database != args.confirm_target or not args.operator_verified_empty:
            raise BootstrapError("Explicit bootstrap confirmation is missing")
        url = read_url(args.url_file)
        if url.database != args.target_database or not re.fullmatch(r"[A-Za-z0-9_]+", args.target_database):
            raise BootstrapError("Target database confirmation mismatch")
        engine = sa.create_engine(url, pool_pre_ping=False, echo=False, hide_parameters=True, connect_args={"charset": "utf8mb4", "connect_timeout": 5})
        stage = "target database validation"
        lock_connection = engine.connect()
        selected = lock_connection.scalar(sa.text("SELECT DATABASE()"))
        if selected != args.target_database:
            raise BootstrapError("Connected database differs from confirmed target")
        stage = "bootstrap lock acquisition"
        lock_name = "glitter_bootstrap_" + hashlib.sha256(selected.encode("utf-8")).hexdigest()[:40]
        if lock_connection.scalar(sa.text("SELECT GET_LOCK(:name, 0)"), {"name": lock_name}) != 1:
            raise BootstrapError("Bootstrap lock could not be acquired")
        lock_acquired = True
        connection_id = lock_connection.scalar(sa.text("SELECT CONNECTION_ID()"))
        stage = "empty database verification"
        verify_metadata_privileges(lock_connection, selected)
        verify_lock_owner(lock_connection, lock_name, connection_id)
        empty_database(lock_connection)
        stage = "baseline integrity verification"
        manifest = validate_manifest(lock_connection)
        stage = "schema creation"
        verify_lock_owner(lock_connection, lock_name, connection_id)
        create_schema(lock_connection, manifest, lock_name, connection_id)
        stage = "required seed data creation"
        verify_lock_owner(lock_connection, lock_name, connection_id)
        lock_connection.commit()
        create_seeds(lock_connection)
        stage = "schema verification"
        verify_lock_owner(lock_connection, lock_name, connection_id)
        verify_schema(lock_connection, manifest)
        stage = "seed data verification"
        verify_seeds(lock_connection)
        lock_connection.commit()
        stage = "alembic revision handoff"
        verify_lock_owner(lock_connection, lock_name, connection_id)
        handoff(lock_connection)
        lock_connection.commit()
        stage = "final verification"
        verify_lock_owner(lock_connection, lock_name, connection_id)
        verify_schema(lock_connection, manifest, with_revision=True)
        verify_seeds(lock_connection)
        print(f"Bootstrap {BASELINE_ID} handed off at {ALEMBIC_REVISION}")
        return 0
    except Exception:
        suffix = "; Alembic revision may already be recorded" if stage in {"alembic revision handoff", "final verification"} else ""
        raise SystemExit(f"Bootstrap failed during {stage}{suffix}; target requires operator inspection") from None
    finally:
        cleanup_failed = False
        if lock_connection is not None:
            if lock_acquired:
                try:
                    if lock_connection.scalar(sa.text("SELECT RELEASE_LOCK(:name)"), {"name": lock_name}) != 1:
                        cleanup_failed = True
                except Exception:
                    cleanup_failed = True
            try:
                lock_connection.close()
            except Exception:
                cleanup_failed = True
        if engine is not None:
            try:
                engine.dispose()
            except Exception:
                cleanup_failed = True
        if cleanup_failed:
            raise SystemExit("Bootstrap resource cleanup failed; operator inspection required") from None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url-file", type=Path, required=True)
    parser.add_argument("--target-database", required=True)
    parser.add_argument("--confirm-target", required=True)
    parser.add_argument("--confirm-bootstrap", required=True)
    parser.add_argument("--operator-verified-empty", action="store_true")
    return bootstrap(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
