from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import bootstrap_fresh_0015 as bootstrap
from scripts.schema_compare_readonly import comparison_result
from scripts import seed_inventory as seedcheck
from scripts.private_database_url import read_url


class Connection:
    def __init__(self, selected="glitter_new_test", locked=True, connection_id=41, grants=True):
        self.selected = selected
        self.locked = locked
        self.connection_id = connection_id
        self.grants = grants
        self.closed = False
        self.commits = 0
        self.released = False

    def scalar(self, statement, parameters=None):
        sql = str(statement)
        if "DATABASE()" in sql:
            return self.selected
        if "GET_LOCK" in sql:
            return 1 if self.locked else 0
        if "IS_USED_LOCK" in sql:
            return 41 if self.locked else None
        if "CONNECTION_ID" in sql:
            return self.connection_id
        if "RELEASE_LOCK" in sql:
            self.released = True
            return 1
        raise AssertionError(sql)

    def exec_driver_sql(self, statement):
        assert statement == "SHOW GRANTS FOR CURRENT_USER()"
        privileges = "SELECT, INSERT, CREATE, INDEX, REFERENCES, SHOW VIEW, TRIGGER, EVENT, CREATE ROUTINE, ALTER ROUTINE, EXECUTE" if self.grants else "SELECT"
        return SimpleNamespace(all=lambda: [(f"GRANT {privileges} ON `glitter\\_new\\_test`.* TO `bootstrap`@`localhost`",)])

    def commit(self):
        self.commits += 1

    def close(self):
        self.closed = True


class GrantConnection:
    def __init__(self, grants):
        self.grants = grants

    def exec_driver_sql(self, statement):
        assert statement == "SHOW GRANTS FOR CURRENT_USER()"
        return SimpleNamespace(all=lambda: [(grant,) for grant in self.grants])


class Engine:
    def __init__(self, connection):
        self.connection = connection
        self.disposed = False

    def connect(self):
        return self.connection

    def dispose(self):
        self.disposed = True


def arguments(**changes):
    values = {"url_file": Path("/private/approved-url"), "target_database": "glitter_new_test", "confirm_target": "glitter_new_test", "confirm_bootstrap": bootstrap.BASELINE_ID, "operator_verified_empty": True}
    values.update(changes)
    return SimpleNamespace(**values)


def arrange(monkeypatch, connection=None, fail=None):
    connection = connection or Connection()
    engine = Engine(connection)
    events = []
    monkeypatch.setattr(bootstrap, "read_url", lambda path: SimpleNamespace(database="glitter_new_test"))
    monkeypatch.setattr(bootstrap.sa, "create_engine", lambda *args, **kwargs: engine)
    for name in ("empty_database", "validate_manifest", "create_schema", "create_seeds", "verify_schema", "verify_seeds", "handoff"):
        def step(*args, _name=name, **kwargs):
            events.append(_name)
            if _name == fail:
                raise bootstrap.BootstrapError("password=must-not-leak")
            if _name == "validate_manifest":
                return {"approved": True}
        monkeypatch.setattr(bootstrap, name, step)
    return connection, engine, events


def test_explicit_target_and_intent_required(monkeypatch):
    connection, engine, events = arrange(monkeypatch)
    for changes in ({"confirm_target": "wrong"}, {"confirm_bootstrap": "wrong"}, {"operator_verified_empty": False}, {"target_database": "other", "confirm_target": "other"}):
        with pytest.raises(SystemExit):
            bootstrap.bootstrap(arguments(**changes))
    assert events == []
    assert not connection.closed
    assert not engine.disposed


def test_private_url_file_permissions_and_link(tmp_path):
    private = tmp_path / "database-url"
    private.write_text("mysql+pymysql://user:secret@localhost/glitter_new_test", encoding="utf-8")
    private.chmod(0o600)
    assert read_url(private).database == "glitter_new_test"
    private.chmod(0o644)
    with pytest.raises(ValueError):
        read_url(private)
    private.chmod(0o600)
    link = tmp_path / "database-link"
    link.symlink_to(private)
    with pytest.raises(OSError):
        read_url(link)


def test_missing_or_wrong_url_file(tmp_path):
    with pytest.raises(OSError):
        read_url(tmp_path / "missing")
    invalid = tmp_path / "invalid"
    invalid.write_text("sqlite:///memory", encoding="utf-8")
    invalid.chmod(0o600)
    with pytest.raises(ValueError):
        read_url(invalid)


def test_current_manifest_blocks_schema_creation():
    with pytest.raises(bootstrap.BootstrapError, match="pending approval"):
        bootstrap.validate_manifest(object())


def test_existing_objects_and_alembic_version_are_rejected():
    class Result:
        def first(self):
            return ("alembic_version",)

    class Existing:
        def execute(self, statement):
            return Result()

    with pytest.raises(bootstrap.BootstrapError):
        bootstrap.empty_database(Existing())


def test_lock_failure_never_checks_or_writes(monkeypatch):
    connection, engine, events = arrange(monkeypatch, Connection(locked=False))
    with pytest.raises(SystemExit, match="bootstrap lock acquisition"):
        bootstrap.bootstrap(arguments())
    assert events == []
    assert connection.closed and engine.disposed


def test_insufficient_metadata_visibility_stops_before_write(monkeypatch):
    connection, engine, events = arrange(monkeypatch, Connection(grants=False))
    with pytest.raises(SystemExit, match="empty database verification"):
        bootstrap.bootstrap(arguments())
    assert events == []
    assert connection.released and connection.closed and engine.disposed


def test_metadata_privileges_reject_global_or_extra_scope():
    required = "SELECT, INSERT, CREATE, INDEX, REFERENCES, SHOW VIEW, TRIGGER, EVENT, CREATE ROUTINE, ALTER ROUTINE, EXECUTE"
    target = "`glitter\\_new\\_test`.*"
    with pytest.raises(bootstrap.BootstrapError, match="global"):
        bootstrap.verify_metadata_privileges(GrantConnection([f"GRANT USAGE, SELECT ON *.* TO 'bootstrap'@'localhost'", f"GRANT {required} ON {target} TO 'bootstrap'@'localhost'"]), "glitter_new_test")
    with pytest.raises(bootstrap.BootstrapError, match="scope"):
        bootstrap.verify_metadata_privileges(GrantConnection([f"GRANT {required} ON {target} TO 'bootstrap'@'localhost'", f"GRANT SELECT ON `other\\_db`.* TO 'bootstrap'@'localhost'"]), "glitter_new_test")


def test_connection_replacement_stops_before_write(monkeypatch):
    connection, engine, events = arrange(monkeypatch, Connection(connection_id=42))
    with pytest.raises(SystemExit, match="empty database verification"):
        bootstrap.bootstrap(arguments())
    assert events == []
    assert connection.released and connection.closed and engine.disposed


@pytest.mark.parametrize("failed", ("empty_database", "validate_manifest", "create_schema", "create_seeds", "verify_schema", "verify_seeds", "handoff"))
def test_failed_stage_stops_before_later_steps_and_redacts(monkeypatch, failed):
    connection, engine, events = arrange(monkeypatch, fail=failed)
    with pytest.raises(SystemExit) as caught:
        bootstrap.bootstrap(arguments())
    assert "must-not-leak" not in str(caught.value)
    assert events[-1] == failed
    if failed == "handoff":
        assert "revision may already be recorded" in str(caught.value)
    if failed != "handoff":
        assert "handoff" not in events
    assert connection.released and connection.closed and engine.disposed


def test_successful_stage_order_and_cleanup(monkeypatch):
    connection, engine, events = arrange(monkeypatch)
    assert bootstrap.bootstrap(arguments()) == 0
    assert events == ["empty_database", "validate_manifest", "create_schema", "create_seeds", "verify_schema", "verify_seeds", "handoff", "verify_schema", "verify_seeds"]
    assert connection.released and connection.closed and engine.disposed


def test_post_stamp_failure_reports_possible_revision(monkeypatch):
    connection, engine, events = arrange(monkeypatch)
    calls = 0

    def final_schema(*args, **kwargs):
        nonlocal calls
        calls += 1
        events.append("verify_schema")
        if calls == 2:
            raise bootstrap.BootstrapError("sensitive detail")

    monkeypatch.setattr(bootstrap, "verify_schema", final_schema)
    with pytest.raises(SystemExit) as caught:
        bootstrap.bootstrap(arguments())
    assert "revision may already be recorded" in str(caught.value)
    assert "sensitive detail" not in str(caught.value)
    assert connection.released and connection.closed and engine.disposed


def test_unexpected_permission_grant_fails_exact_seed_check(monkeypatch):
    observed = seedcheck.expected_seed()
    observed["grants"] = observed["grants"] + [("member", "admin.access")]
    monkeypatch.setattr(seedcheck, "seed_inventory", lambda connection: observed)
    differences = seedcheck.seed_differences(object(), exact=True)
    assert any(item["seed"] == "grants" and item["unexpected"] for item in differences)


def test_duplicate_seed_row_fails_candidate_exact_check(monkeypatch):
    observed = seedcheck.expected_seed()
    observed["roles"] = observed["roles"] + [observed["roles"][0]]
    monkeypatch.setattr(seedcheck, "seed_inventory", lambda connection: observed)
    assert any(item["seed"] == "roles" and item["unexpected"] for item in seedcheck.seed_differences(object(), exact=True))


def test_incomplete_schema_comparison_has_separate_exit_status():
    assert comparison_result([], ["implicit_indexes"]) == ("Incomplete", 3)
    assert comparison_result([{"table": "users"}], ["implicit_indexes"]) == ("Mismatch", 2)


def test_bootstrap_rejects_incomplete_schema_before_handoff(monkeypatch):
    native = {"tables": [(name, "InnoDB", "utf8mb4_unicode_ci") for name in bootstrap.Base.metadata.tables]}
    monkeypatch.setattr(bootstrap, "native_inventory", lambda connection: native)
    monkeypatch.setattr(bootstrap, "schema_comparison", lambda connection, metadata, observed: ([], ["unverified_required_property"], []))
    with pytest.raises(bootstrap.BootstrapError, match="Baseline schema differs"):
        bootstrap.verify_schema(object(), {"storage_engine": "InnoDB", "collation": "utf8mb4_unicode_ci"})


def test_bootstrap_does_not_block_on_historical_index_creation_audit_alone(monkeypatch):
    native = {"tables": [(name, "InnoDB", "utf8mb4_unicode_ci") for name in bootstrap.Base.metadata.tables]}
    monkeypatch.setattr(bootstrap, "native_inventory", lambda connection: native)
    monkeypatch.setattr(bootstrap, "schema_comparison", lambda connection, metadata, observed: ([], [], [{"finding": "historical_index_creation_provenance"}]))
    monkeypatch.setattr(bootstrap, "native_objects", lambda connection: {"views": [], "triggers": [], "routines": [], "events": [], "sequences": []})
    monkeypatch.setattr(bootstrap.sa, "inspect", lambda connection: SimpleNamespace(has_table=lambda name: False))
    bootstrap.verify_schema(object(), {"storage_engine": "InnoDB", "collation": "utf8mb4_unicode_ci"})


def test_alembic_handoff_uses_supplied_connection(monkeypatch):
    observed = {}

    def stamp(configuration, revision):
        observed["connection"] = configuration.attributes["connection"]
        observed["revision"] = revision

    monkeypatch.setattr(bootstrap.command, "stamp", stamp)
    connection = object()
    bootstrap.handoff(connection)
    assert observed == {"connection": connection, "revision": "0015_production"}
