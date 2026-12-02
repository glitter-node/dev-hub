from collections import Counter

import sqlalchemy as sa

from scripts.schema_semantics import checks_equal, column_type_equal, default_value, index_signature, integer_display_width


def native_inventory(connection):
    server_version = connection.scalar(sa.text("SELECT VERSION()"))
    schema = connection.execute(sa.text("SELECT DEFAULT_CHARACTER_SET_NAME, DEFAULT_COLLATION_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME = DATABASE()")).one()
    tables = connection.execute(sa.text("SELECT TABLE_NAME, ENGINE, TABLE_COLLATION FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE' ORDER BY TABLE_NAME")).all()
    columns = connection.execute(sa.text("SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT, EXTRA, CHARACTER_SET_NAME, COLLATION_NAME, GENERATION_EXPRESSION FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() ORDER BY TABLE_NAME, ORDINAL_POSITION")).all()
    indexes = connection.execute(sa.text("SELECT TABLE_NAME, INDEX_NAME, SEQ_IN_INDEX, COLUMN_NAME, SUB_PART, INDEX_TYPE, NON_UNIQUE, COLLATION, IGNORED, INDEX_COMMENT FROM information_schema.STATISTICS WHERE TABLE_SCHEMA = DATABASE() ORDER BY TABLE_NAME, INDEX_NAME, SEQ_IN_INDEX")).all()
    foreign_keys = connection.execute(sa.text("SELECT TABLE_NAME, CONSTRAINT_NAME, ORDINAL_POSITION, COLUMN_NAME, REFERENCED_TABLE_SCHEMA, REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME FROM information_schema.KEY_COLUMN_USAGE WHERE TABLE_SCHEMA = DATABASE() AND REFERENCED_TABLE_NAME IS NOT NULL ORDER BY TABLE_NAME, CONSTRAINT_NAME, ORDINAL_POSITION")).all()
    return {"server_version": server_version, "database_charset": schema[0], "database_collation": schema[1], "database_name": connection.scalar(sa.text("SELECT DATABASE()")), "tables": [(row[0], row[1], row[2]) for row in tables], "columns": [tuple(row) for row in columns], "indexes": [tuple(row) for row in indexes], "foreign_keys": [tuple(row) for row in foreign_keys]}


def native_objects(connection):
    tables = connection.execute(sa.text("SELECT TABLE_NAME, TABLE_TYPE, ENGINE FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE() ORDER BY TABLE_NAME")).all()
    triggers = connection.execute(sa.text("SELECT TRIGGER_NAME FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = DATABASE() ORDER BY TRIGGER_NAME")).all()
    routines = connection.execute(sa.text("SELECT ROUTINE_NAME, ROUTINE_TYPE FROM information_schema.ROUTINES WHERE ROUTINE_SCHEMA = DATABASE() ORDER BY ROUTINE_NAME, ROUTINE_TYPE")).all()
    events = connection.execute(sa.text("SELECT EVENT_NAME FROM information_schema.EVENTS WHERE EVENT_SCHEMA = DATABASE() ORDER BY EVENT_NAME")).all()
    return {
        "views": sorted(row[0] for row in tables if row[1] == "VIEW"),
        "sequences": sorted(row[0] for row in tables if row[1] == "SEQUENCE" or str(row[2]).upper() == "SEQUENCE"),
        "triggers": sorted(row[0] for row in triggers),
        "routines": sorted((row[0], row[1]) for row in routines),
        "events": sorted(row[0] for row in events),
    }


def _compare_columns(table, inspector, native, dialect):
    differences = []
    unsupported = []
    name = table.name
    reflected = inspector.get_columns(name)
    physical = [row for row in native["columns"] if row[0] == name]
    reflected_by_name = {row["name"]: row for row in reflected}
    physical_by_name = {row[1]: row for row in physical}
    expected_names = [column.name for column in table.columns]
    observed_names = [row[1] for row in physical]
    if expected_names != observed_names or len(reflected) != len(reflected_by_name):
        differences.append({"table": name, "field": "column_order_or_names", "expected": expected_names, "observed": observed_names})
    for column in table.columns:
        if column.name not in reflected_by_name or column.name not in physical_by_name:
            continue
        observed = reflected_by_name[column.name]
        row = physical_by_name[column.name]
        if not column_type_equal(column, observed["type"], str(row[2]), dialect):
            differences.append({"table": name, "column": column.name, "field": "type", "expected": str(column.type.compile(dialect=dialect)), "observed": row[2]})
        if bool(column.nullable) != bool(observed["nullable"]) or bool(column.nullable) != (row[3] == "YES"):
            differences.append({"table": name, "column": column.name, "field": "nullable"})
        declared = default_value(column.server_default.arg, declared=True) if column.server_default is not None else ("absent", None)
        actual = default_value(row[4])
        if declared != actual and not (declared == ("absent", None) and actual == ("sql_null", None) and column.nullable):
            differences.append({"table": name, "column": column.name, "field": "server_default", "expected": declared, "observed": actual})
        expected_auto = table.autoincrement_column is column
        actual_auto = "auto_increment" in str(row[5]).lower().split()
        if expected_auto != actual_auto:
            differences.append({"table": name, "column": column.name, "field": "auto_increment", "expected": expected_auto, "observed": actual_auto})
        if row[8] or "generated" in str(row[5]).lower():
            differences.append({"table": name, "column": column.name, "field": "generated_column"})
        if row[6] and row[6] != native["database_charset"]:
            unsupported.append(f"{name}.{column.name}:column_character_set_override")
        if row[7] and row[7] != native["database_collation"]:
            unsupported.append(f"{name}.{column.name}:column_collation_override")
        width = integer_display_width(column, str(row[2]), dialect, native["server_version"])
        if width == "unverified":
            unsupported.append(f"{name}.{column.name}:integer_display_width")
        elif width == "mismatch":
            differences.append({"table": name, "column": column.name, "field": "integer_display_width", "expected": str(column.type.compile(dialect=dialect)), "observed": row[2]})
    return differences, unsupported


def _compare_constraints(table, inspector):
    name = table.name
    differences = []
    unsupported = []
    if [column.name for column in table.primary_key.columns] != (inspector.get_pk_constraint(name).get("constrained_columns") or []):
        differences.append({"table": name, "field": "primary_key"})
    expected_fk = Counter((tuple(item.column_keys), item.referred_table.schema or "", item.referred_table.name, tuple(element.column.name for element in item.elements), (item.ondelete or "RESTRICT").upper(), (item.onupdate or "RESTRICT").upper()) for item in table.foreign_key_constraints)
    reflected_fk = inspector.get_foreign_keys(name)
    observed_fk = Counter((tuple(item.get("constrained_columns") or ()), item.get("referred_schema") or "", item.get("referred_table") or "", tuple(item.get("referred_columns") or ()), ((item.get("options") or {}).get("ondelete") or "RESTRICT").upper(), ((item.get("options") or {}).get("onupdate") or "RESTRICT").upper()) for item in reflected_fk)
    if expected_fk != observed_fk:
        differences.append({"table": name, "field": "foreign_keys", "expected": sorted(expected_fk.elements()), "observed": sorted(observed_fk.elements())})
    for item in table.foreign_key_constraints:
        if item.name and not any(row.get("name") == item.name and tuple(row.get("constrained_columns") or ()) == tuple(item.column_keys) for row in reflected_fk):
            differences.append({"table": name, "field": "foreign_key_name", "expected": item.name})
    expected_unique = sorted(((item.name, tuple(column.name for column in item.columns)) for item in table.constraints if isinstance(item, sa.UniqueConstraint)), key=lambda item: (item[0] or "", item[1]))
    remaining = list(inspector.get_unique_constraints(name))
    verified = {}
    for constraint_name, columns in expected_unique:
        matches = [item for item in remaining if tuple(item.get("column_names") or ()) == columns and (constraint_name is None or item.get("name") == constraint_name)]
        if len(matches) != 1:
            differences.append({"table": name, "field": "unique", "expected": [constraint_name, columns], "observed_matches": len(matches)})
        else:
            match = matches[0]
            remaining.remove(match)
            verified[match.get("name")] = columns
    for item in remaining:
        differences.append({"table": name, "field": "unexpected_unique", "observed": item.get("name")})
    expected_checks = {item.name: str(item.sqltext) for item in table.constraints if isinstance(item, sa.CheckConstraint) and item.name}
    observed_checks = {item["name"]: str(item.get("sqltext") or "") for item in inspector.get_check_constraints(name) if item.get("name")}
    for check_name in sorted(expected_checks.keys() | observed_checks.keys()):
        if check_name not in expected_checks or check_name not in observed_checks:
            differences.append({"table": name, "field": "check", "name": check_name})
            continue
        equal = checks_equal(expected_checks[check_name], observed_checks[check_name])
        if equal is False:
            differences.append({"table": name, "field": "check", "name": check_name, "expected": expected_checks[check_name], "observed": observed_checks[check_name]})
        elif equal is None:
            unsupported.append(f"{name}.{check_name}:check_expression")
    return differences, unsupported, verified, reflected_fk, expected_fk == observed_fk


def _compare_native_foreign_keys(table, native):
    name = table.name
    selected = native["database_name"]
    rows = [row for row in native["foreign_keys"] if row[0] == name]
    groups = {}
    for row in rows:
        groups.setdefault(row[1], []).append(row)
    observed = Counter()
    differences = []
    for constraint_name, parts in groups.items():
        parts = sorted(parts, key=lambda row: row[2])
        if [row[2] for row in parts] != list(range(1, len(parts) + 1)):
            differences.append({"table": name, "field": "native_foreign_key_order", "name": constraint_name})
        schemas = {row[4] for row in parts}
        if schemas != {selected}:
            differences.append({"table": name, "field": "cross_schema_reference", "name": constraint_name, "observed": sorted(str(value) for value in schemas)})
        observed[(tuple(row[3] for row in parts), parts[0][5], tuple(row[6] for row in parts))] += 1
    expected = Counter((tuple(item.column_keys), item.referred_table.name, tuple(element.column.name for element in item.elements)) for item in table.foreign_key_constraints)
    if observed != expected:
        differences.append({"table": name, "field": "native_foreign_keys", "expected": sorted(expected.elements()), "observed": sorted(observed.elements())})
    return differences


def _compare_indexes(table, native, verified_unique, foreign_keys, foreign_keys_equal):
    name = table.name
    differences = []
    unsupported = []
    audit_findings = []
    all_indexes = {}
    for row in native["indexes"]:
        if row[0] == name:
            all_indexes.setdefault(row[1], []).append(row)
    by_name = {}
    for index_name, rows in all_indexes.items():
        if index_name != "PRIMARY":
            by_name[index_name] = rows
    for foreign_key in foreign_keys:
        columns = tuple(foreign_key.get("constrained_columns") or ())
        support = []
        for index_name, rows in all_indexes.items():
            signature = index_signature(rows)
            if signature and signature[3] == "BTREE" and signature[0][:len(columns)] == columns and signature[1][:len(columns)] == tuple(None for _ in columns) and signature[4][:len(columns)] == tuple("A" for _ in columns):
                support.append(index_name)
        if not columns or not support:
            differences.append({"table": name, "field": "missing_fk_supporting_index", "foreign_key": foreign_key.get("name"), "columns": columns})
    explicit_names = {item.name for item in table.indexes}
    for item in sorted(table.indexes, key=lambda index: index.name):
        columns = tuple(column.name for column in item.columns)
        if any(not isinstance(expression, sa.Column) for expression in item.expressions):
            unsupported.append(f"{name}.{item.name}:index_expression_or_order")
            continue
        lengths = item.dialect_options["mysql"].get("length")
        if isinstance(lengths, dict):
            prefixes = tuple(lengths.get(column) for column in columns)
        elif isinstance(lengths, int):
            prefixes = tuple(lengths for _ in columns)
        else:
            prefixes = tuple(None for _ in columns)
        expected_type = (item.dialect_options["mysql"].get("using") or "BTREE").upper()
        signature = index_signature(by_name.get(item.name, []))
        if item.name in by_name and signature is None:
            unsupported.append(f"{name}.{item.name}:index_native_metadata")
        elif signature != (columns, prefixes, bool(item.unique), expected_type, tuple("A" for _ in columns)):
            differences.append({"table": name, "field": "index", "name": item.name, "expected": [columns, prefixes, bool(item.unique), expected_type, tuple("A" for _ in columns)], "observed": signature})
    for index_name, rows in sorted(by_name.items()):
        if index_name in explicit_names:
            continue
        signature = index_signature(rows)
        if signature is None:
            if index_name in verified_unique:
                unsupported.append(f"{name}.{index_name}:index_native_metadata")
            else:
                differences.append({"table": name, "field": "unexpected_index", "name": index_name, "observed": "unresolved native properties"})
            continue
        if index_name in verified_unique:
            if signature == (verified_unique[index_name], tuple(None for _ in verified_unique[index_name]), True, "BTREE", tuple("A" for _ in verified_unique[index_name])):
                continue
            differences.append({"table": name, "field": "unique_backing_index", "name": index_name, "observed": signature})
            continue
        supporting = [item for item in foreign_keys if signature and signature == (tuple(item.get("constrained_columns") or ()), tuple(None for _ in signature[0]), False, "BTREE", tuple("A" for _ in signature[0])) and index_name in {item.get("name"), (item.get("constrained_columns") or [None])[0]}]
        if foreign_keys_equal and len(supporting) == 1:
            audit_findings.append({"table": name, "index": index_name, "finding": "historical_index_creation_provenance", "status": "Not Verified"})
            continue
        else:
            differences.append({"table": name, "field": "unexpected_index", "name": index_name, "observed": signature})
    return differences, unsupported, audit_findings


def schema_comparison(connection, metadata, native=None):
    inspector = sa.inspect(connection)
    native = native if native is not None else native_inventory(connection)
    expected = set(metadata.tables)
    observed = set(inspector.get_table_names()) - {"alembic_version"}
    differences = []
    unsupported = []
    audit_findings = []
    for name in sorted(expected | observed):
        if name not in expected or name not in observed:
            differences.append({"table": name, "issue": "unexpected" if name not in expected else "missing"})
            continue
        table = metadata.tables[name]
        columns, column_unknown = _compare_columns(table, inspector, native, connection.engine.dialect)
        constraints, constraint_unknown, unique, foreign_keys, fk_equal = _compare_constraints(table, inspector)
        indexes, index_unknown, index_audit = _compare_indexes(table, native, unique, foreign_keys, fk_equal)
        differences.extend(columns + constraints + _compare_native_foreign_keys(table, native) + indexes)
        unsupported.extend(column_unknown + constraint_unknown + index_unknown)
        audit_findings.extend(index_audit)
    return differences, sorted(set(unsupported)), sorted(audit_findings, key=lambda item: (item["table"], item["index"]))


def schema_differences(connection, metadata):
    differences, unsupported, _ = schema_comparison(connection, metadata)
    return differences + [{"field": "unsupported_schema_metadata", "detail": item} for item in unsupported]


def seed_inventory(connection):
    queries = {
        "roles": "SELECT id, name FROM roles ORDER BY id",
        "permissions": "SELECT id, name FROM permissions ORDER BY id",
        "grants": "SELECT r.name, p.name FROM role_permissions rp JOIN roles r ON r.id=rp.role_id JOIN permissions p ON p.id=rp.permission_id ORDER BY r.name,p.name",
        "categories": "SELECT name, slug, sort_order FROM categories ORDER BY slug",
        "technologies": "SELECT name, slug, kind, sort_order FROM technologies ORDER BY slug",
        "moderation_policy": "SELECT id, intake_enabled, reports_per_hour FROM moderation_policy ORDER BY id",
    }
    return {key: [tuple(row) for row in connection.execute(sa.text(query))] for key, query in queries.items()}
