from types import SimpleNamespace

import sqlalchemy as sa
from sqlalchemy.dialects import mysql

from scripts.schema_compare_readonly import comparison_result, object_differences, revision_differences
from scripts.schema_inventory import _compare_columns, _compare_constraints, _compare_indexes, _compare_native_foreign_keys, native_objects
from scripts.schema_semantics import checks_equal, column_type_equal, default_value, index_signature, integer_display_width


def test_boolean_requires_native_tinyint_one():
    column = sa.Column("enabled", sa.Boolean)
    dialect = mysql.dialect()
    assert column_type_equal(column, mysql.TINYINT(), "tinyint(1)", dialect)
    assert not column_type_equal(column, mysql.TINYINT(), "tinyint(2)", dialect)
    assert not column_type_equal(column, mysql.TINYINT(unsigned=True), "tinyint(1) unsigned", dialect)


def test_mariadb_default_integer_width_is_version_and_type_scoped():
    dialect = mysql.dialect()
    integer = sa.Column("count", sa.Integer)
    bigint = sa.Column("id", sa.BigInteger)
    assert integer_display_width(integer, "int(11)", dialect, "10.11.11-MariaDB") == "match"
    assert integer_display_width(bigint, "bigint(20)", dialect, "10.11.11-MariaDB") == "match"
    assert integer_display_width(integer, "int(10)", dialect, "10.11.11-MariaDB") == "mismatch"
    assert integer_display_width(bigint, "bigint(20)", dialect, "10.6.1-MariaDB") == "unverified"
    assert integer_display_width(sa.Column("id", mysql.INTEGER(display_width=8)), "int(8)", dialect, "10.11.11-MariaDB") == "match"
    assert integer_display_width(sa.Column("id", mysql.INTEGER(display_width=8)), "int(11)", dialect, "10.11.11-MariaDB") == "mismatch"
    assert integer_display_width(integer, "int(11) unsigned", dialect, "10.11.11-MariaDB") == "unverified"
    assert integer_display_width(integer, "int(11) zerofill", dialect, "10.11.11-MariaDB") == "unverified"


def test_defaults_keep_null_and_string_case_distinct():
    assert default_value("open", declared=True) == default_value("'open'")
    assert default_value("open", declared=True) != default_value("'Open'")
    assert default_value("NULL") != default_value("'NULL'")
    assert default_value("CURRENT_TIMESTAMP") != default_value("'CURRENT_TIMESTAMP'")


def test_check_tokenization_preserves_literals_operators_and_order():
    assert checks_equal("status in ('open', 'closed')", "`status` in ('open','closed')")
    assert checks_equal("a <> b", "`a` <> `b`")
    assert not checks_equal("status = 'Open'", "`status` = 'open'")
    assert not checks_equal("a < b", "a > b")
    assert not checks_equal("a < b", "b > a")
    assert checks_equal("a || b", "a || b") is None


def test_index_signature_preserves_order_prefix_and_uniqueness():
    rows = [
        ("items", "ix_items", 1, "owner_id", None, "BTREE", 1, "A", "NO", ""),
        ("items", "ix_items", 2, "slug", 12, "BTREE", 1, "A", "NO", ""),
    ]
    assert index_signature(rows) == (("owner_id", "slug"), (None, 12), False, "BTREE", ("A", "A"))
    assert index_signature(list(reversed(rows))) == index_signature(rows)
    assert index_signature([("items", "ix_items", 1, None, None, "BTREE", 1, "A", "NO", "")]) is None
    assert index_signature([("items", "ix_items", 1, "owner_id", None, "BTREE", 1, "A", "YES", "")]) is None


def test_unnamed_unique_matches_generated_name_and_detects_duplicate():
    table = sa.Table("items", sa.MetaData(), sa.Column("id", sa.Integer, primary_key=True), sa.Column("slug", sa.String(30)), sa.UniqueConstraint("slug"))
    class Inspector:
        def get_pk_constraint(self, name):
            return {"constrained_columns": ["id"]}

        def get_foreign_keys(self, name):
            return []

        def get_unique_constraints(self, name):
            return [{"name": "slug", "column_names": ["slug"]}]

        def get_check_constraints(self, name):
            return []

    differences, unsupported, verified, _, _ = _compare_constraints(table, Inspector())
    assert not differences and not unsupported and verified == {"slug": ("slug",)}
    duplicate = Inspector()
    duplicate.get_unique_constraints = lambda name: [{"name": "slug", "column_names": ["slug"]}, {"name": "other", "column_names": ["slug"]}]
    differences, _, _, _, _ = _compare_constraints(table, duplicate)
    assert any(item["field"] == "unexpected_unique" for item in differences)


def test_named_unique_preserves_exact_name():
    table = sa.Table("items", sa.MetaData(), sa.Column("id", sa.Integer, primary_key=True), sa.Column("slug", sa.String(30)), sa.UniqueConstraint("slug", name="uq_items_slug"))
    inspector = SimpleNamespace(
        get_pk_constraint=lambda name: {"constrained_columns": ["id"]},
        get_foreign_keys=lambda name: [],
        get_unique_constraints=lambda name: [{"name": "slug", "column_names": ["slug"]}],
        get_check_constraints=lambda name: [],
    )
    differences, _, _, _, _ = _compare_constraints(table, inspector)
    assert any(item["field"] == "unique" for item in differences)


def test_verified_unique_backing_index_is_not_extra():
    table = sa.Table("items", sa.MetaData(), sa.Column("slug", sa.String(30)))
    native = {"indexes": [("items", "slug", 1, "slug", None, "BTREE", 0, "A", "NO", "")]}
    differences, unsupported, audit = _compare_indexes(table, native, {"slug": ("slug",)}, [], True)
    assert not differences and not unsupported
    assert not audit


def test_fk_supporting_index_is_structural_and_unexpected_index_is_mismatch():
    table = sa.Table("items", sa.MetaData(), sa.Column("owner_id", sa.Integer))
    native = {"indexes": [("items", "owner_id", 1, "owner_id", None, "BTREE", 1, "A", "NO", "")]}
    fk = [{"name": "items_ibfk_1", "constrained_columns": ["owner_id"]}]
    differences, unsupported, audit = _compare_indexes(table, native, {}, fk, True)
    assert not differences and not unsupported
    assert audit == [{"table": "items", "index": "owner_id", "finding": "historical_index_creation_provenance", "status": "Not Verified"}]
    native["indexes"] = [("items", "surprise", 1, "owner_id", None, "BTREE", 1, "A", "NO", "")]
    differences, _, _ = _compare_indexes(table, native, {}, fk, True)
    assert any(item["field"] == "unexpected_index" for item in differences)
    for modified in (
        ("items", "owner_id", 1, "owner_id", 4, "BTREE", 1, "A", "NO", ""),
        ("items", "owner_id", 1, "owner_id", None, "BTREE", 0, "A", "NO", ""),
        ("items", "owner_id", 1, "owner_id", None, "BTREE", 1, "D", "NO", ""),
        ("items", "owner_id", 1, "owner_id", None, "BTREE", 1, "A", "YES", ""),
    ):
        native["indexes"] = [modified]
        differences, _, _ = _compare_indexes(table, native, {}, fk, True)
        assert any(item["field"] == "unexpected_index" for item in differences)
        if modified[6] == 1:
            assert any(item["field"] == "missing_fk_supporting_index" for item in differences)
    native["indexes"] = []
    differences, _, _ = _compare_indexes(table, native, {}, fk, True)
    assert any(item["field"] == "missing_fk_supporting_index" for item in differences)


def test_explicit_index_order_and_prefix_mismatch():
    table = sa.Table("items", sa.MetaData(), sa.Column("a", sa.Integer), sa.Column("b", sa.String(30)), sa.Index("ix_items_ab", "a", "b"))
    native = {"indexes": [("items", "ix_items_ab", 1, "b", 10, "BTREE", 1, "A", "NO", ""), ("items", "ix_items_ab", 2, "a", None, "BTREE", 1, "A", "NO", "")]}
    differences, _, _ = _compare_indexes(table, native, {}, [], True)
    assert any(item["field"] == "index" for item in differences)
    native["indexes"] = [("items", "ix_items_ab", 1, "a", None, "HASH", 1, "A", "NO", ""), ("items", "ix_items_ab", 2, "b", None, "HASH", 1, "A", "NO", "")]
    differences, _, _ = _compare_indexes(table, native, {}, [], True)
    assert any(item["field"] == "index" for item in differences)


def test_foreign_key_on_update_difference_is_preserved():
    metadata = sa.MetaData()
    parent = sa.Table("parents", metadata, sa.Column("id", sa.Integer, primary_key=True))
    table = sa.Table("children", metadata, sa.Column("id", sa.Integer, primary_key=True), sa.Column("parent_id", sa.Integer, sa.ForeignKey(parent.c.id, onupdate="CASCADE")))
    inspector = SimpleNamespace(
        get_pk_constraint=lambda name: {"constrained_columns": ["id"]},
        get_foreign_keys=lambda name: [{"constrained_columns": ["parent_id"], "referred_table": "parents", "referred_columns": ["id"], "options": {"onupdate": "RESTRICT"}}],
        get_unique_constraints=lambda name: [],
        get_check_constraints=lambda name: [],
    )
    differences, _, _, _, _ = _compare_constraints(table, inspector)
    assert any(item["field"] == "foreign_keys" for item in differences)


def test_native_cross_schema_reference_is_blocking():
    metadata = sa.MetaData()
    parent = sa.Table("parents", metadata, sa.Column("id", sa.Integer, primary_key=True))
    table = sa.Table("children", metadata, sa.Column("parent_id", sa.Integer, sa.ForeignKey(parent.c.id)))
    native = {"database_name": "candidate", "foreign_keys": [("children", "children_ibfk_1", 1, "parent_id", "other_schema", "parents", "id")]}
    differences = _compare_native_foreign_keys(table, native)
    assert any(item["field"] == "cross_schema_reference" for item in differences)


def test_explicit_leftmost_prefix_index_supports_foreign_key():
    table = sa.Table("items", sa.MetaData(), sa.Column("owner_id", sa.Integer), sa.Column("id", sa.Integer), sa.Index("ix_owner_id", "owner_id", "id"))
    native = {"indexes": [
        ("items", "ix_owner_id", 1, "owner_id", None, "BTREE", 1, "A", "NO", ""),
        ("items", "ix_owner_id", 2, "id", None, "BTREE", 1, "A", "NO", ""),
    ]}
    fk = [{"name": "items_ibfk_1", "constrained_columns": ["owner_id"]}]
    differences, unsupported, audit = _compare_indexes(table, native, {}, fk, True)
    assert not differences and not unsupported and not audit


def test_column_order_missing_column_and_autoincrement_are_detected():
    table = sa.Table("items", sa.MetaData(), sa.Column("id", sa.Integer, primary_key=True), sa.Column("title", sa.String(20)))
    inspector = SimpleNamespace(get_columns=lambda name: [{"name": "title", "type": mysql.VARCHAR(20), "nullable": True, "default": None}])
    native = {"server_version": "10.11.11-MariaDB", "database_charset": "utf8mb4", "database_collation": "utf8mb4_unicode_ci", "columns": [("items", "title", "varchar(20)", "YES", None, "", "utf8mb4", "utf8mb4_unicode_ci", None)]}
    differences, _ = _compare_columns(table, inspector, native, mysql.dialect())
    assert any(item["field"] == "column_order_or_names" for item in differences)
    inspector.get_columns = lambda name: [{"name": "id", "type": mysql.INTEGER(), "nullable": False, "default": None}, {"name": "title", "type": mysql.VARCHAR(20), "nullable": True, "default": None}]
    native["columns"] = [("items", "id", "int(11)", "NO", None, "", None, None, None), native["columns"][0]]
    differences, _ = _compare_columns(table, inspector, native, mysql.dialect())
    assert any(item["field"] == "auto_increment" for item in differences)


def test_resolved_autoincrement_variants():
    metadata = sa.MetaData()
    parent = sa.Table("parents", metadata, sa.Column("id", sa.Integer, primary_key=True))
    explicit = sa.Table("explicit", metadata, sa.Column("id", sa.Integer, primary_key=True, autoincrement=True))
    disabled = sa.Table("disabled", metadata, sa.Column("id", sa.Integer, primary_key=True, autoincrement=False))
    automatic = sa.Table("automatic", metadata, sa.Column("id", sa.Integer, primary_key=True))
    ignored_fk = sa.Table("ignored_fk", metadata, sa.Column("id", sa.Integer, sa.ForeignKey(parent.c.id), primary_key=True, autoincrement="ignore_fk"))
    foreign_key = sa.Table("foreign_key", metadata, sa.Column("id", sa.Integer, sa.ForeignKey(parent.c.id), primary_key=True))
    composite = sa.Table("composite", metadata, sa.Column("a", sa.Integer, primary_key=True), sa.Column("b", sa.Integer, primary_key=True))
    text_key = sa.Table("text_key", metadata, sa.Column("id", sa.String(20), primary_key=True))
    assert explicit.autoincrement_column is explicit.c.id
    assert disabled.autoincrement_column is None
    assert automatic.autoincrement_column is automatic.c.id
    assert ignored_fk.autoincrement_column is ignored_fk.c.id
    assert foreign_key.autoincrement_column is None
    assert composite.autoincrement_column is None
    assert text_key.autoincrement_column is None


def test_candidate_requires_absent_revision_table():
    assert revision_differences(False, [], "0015_production", True) == []
    assert revision_differences(True, [], "0015_production", True)
    assert revision_differences(True, ["0015_production"], "0015_production", False) == []
    assert revision_differences(False, [], "0015_production", False)
    assert comparison_result([], ["integer_display_width"]) == ("Incomplete", 3)


def test_candidate_native_objects_are_mismatches_and_visibility_remains_separate():
    objects = {"views": ["unexpected_view"], "triggers": [], "routines": [], "events": [], "sequences": []}
    assert object_differences(objects, True) == [{"field": "unexpected_native_objects", "kind": "views", "observed": ["unexpected_view"]}]
    assert object_differences(objects, False) == []


def test_native_object_inventory_includes_sequence_engine():
    class Result:
        def __init__(self, rows):
            self.rows = rows

        def all(self):
            return self.rows

    class Connection:
        def execute(self, statement):
            query = str(statement)
            if "information_schema.TABLES" in query:
                return Result([("v", "VIEW", None), ("s", "BASE TABLE", "SEQUENCE")])
            return Result([])

    objects = native_objects(Connection())
    assert objects["views"] == ["v"]
    assert objects["sequences"] == ["s"]
