import hashlib
import json
from pathlib import Path

import sqlalchemy as sa
from sqlalchemy.dialects import mysql

import app.core.models
from app.core.database import Base as ModelBase
from baselines.revision_0015_schema import Base as BaselineBase
from baselines.revision_0015_seed import BASELINE_ID
from scripts.schema_compare_readonly import revision_differences
from scripts.schema_inventory import _compare_columns


EXPECTED_ORDER = {
    "audit_logs": "id actor_id action target_type target_id created_at details",
    "content_reports": "id reporter_id target_type target_id reason description message_evidence status created_at target_author_id reviewer_id evidence reviewed_at",
    "developer_profiles": "user_id headline location company visibility avatar_media_id created_at updated_at moderation_restricted",
    "discussion_replies": "id discussion_id author_id parent_id body hidden deleted_at created_at updated_at moderation_hidden moderation_previous_hidden",
    "organizations": "id owner_id name description visibility created_at moderation_restricted",
    "project_comments": "id project_id author_id root_id reply_to_id body deleted_at created_at updated_at hidden moderation_hidden moderation_previous_hidden",
    "project_discussions": "id project_id author_id category title body pinned locked resolved hidden deleted_at created_at updated_at last_activity_at moderation_hidden moderation_previous_hidden",
    "projects": "id owner_id name slug summary description category_id cover_media_id repository_url website_url demo_url documentation_url license_name development_status visibility published_at created_at updated_at discussions_enabled project_comments_enabled release_comments_enabled personal_owner_id moderation_restricted",
    "release_comments": "id release_id author_id root_id reply_to_id body deleted_at created_at updated_at hidden moderation_hidden moderation_previous_hidden",
    "social_activities": "id actor_id project_id event_type created_at release_id",
    "user_profiles": "user_id display_name bio avatar website_url locale theme terms_version privacy_version consented_at created_at updated_at theme_hue",
}

EXPECTED_DEFAULTS = {
    ("project_comments", "hidden"): "0",
    ("projects", "discussions_enabled"): "1",
    ("projects", "project_comments_enabled"): "1",
    ("projects", "release_comments_enabled"): "1",
    ("release_comments", "hidden"): "0",
    ("release_notification_jobs", "last_follow_id"): "0",
    ("release_notification_jobs", "max_follow_id"): "0",
    ("release_notification_jobs", "completed"): "0",
}


def test_model_and_frozen_baseline_orders_match_production_evidence():
    for metadata in (ModelBase.metadata, BaselineBase.metadata):
        for name, names in EXPECTED_ORDER.items():
            assert [column.name for column in metadata.tables[name].columns] == names.split()


def test_model_and_frozen_baseline_server_defaults_match_production_evidence():
    for metadata in (ModelBase.metadata, BaselineBase.metadata):
        for (name, column), value in EXPECTED_DEFAULTS.items():
            assert str(metadata.tables[name].c[column].server_default.arg) == value


def test_frozen_baseline_source_identity_and_hashes():
    root = Path(__file__).resolve().parents[1] / "baselines"
    manifest = json.loads((root / "revision_0015_manifest.json").read_text(encoding="utf-8"))
    assert manifest["baseline_id"] == BASELINE_ID == "glitter-mariadb-0015-source-3"
    assert manifest["approved"] is False
    for filename, key in (("revision_0015_schema.py", "schema_sha256"), ("revision_0015_seed.py", "seed_sha256")):
        assert hashlib.sha256((root / filename).read_bytes()).hexdigest() == manifest[key]


class ColumnInspector:
    def __init__(self, columns):
        self.columns = columns

    def get_columns(self, name):
        return self.columns


def test_missing_default_and_changed_physical_order_remain_mismatches():
    table = sa.Table("sample", sa.MetaData(), sa.Column("id", sa.Integer, primary_key=True, autoincrement=True), sa.Column("enabled", sa.Boolean, nullable=False, server_default="1"))
    reflected = [{"name": column.name, "type": column.type, "nullable": column.nullable} for column in table.columns]
    native = {
        "columns": [
            ("sample", "enabled", "tinyint(1)", "NO", None, "", None, None, None),
            ("sample", "id", "int(11)", "NO", None, "auto_increment", None, None, None),
        ],
        "database_charset": "utf8mb4",
        "database_collation": "utf8mb4_unicode_ci",
        "server_version": "10.11.11-MariaDB",
    }
    differences, _ = _compare_columns(table, ColumnInspector(reflected), native, mysql.dialect())
    assert {item["field"] for item in differences} >= {"column_order_or_names", "server_default"}


def test_old_candidate_evidence_does_not_approve_new_baseline():
    assert BASELINE_ID != "glitter-mariadb-0015-source-1"
    assert revision_differences(False, [], "0015_production", True) == []
    assert revision_differences(True, [], "0015_production", True)
    assert revision_differences(False, [], "0015_production", False)
    assert revision_differences(True, ["0015_production"], "0015_production", False) == []


def test_social_activity_historical_constraint_names_are_frozen():
    for metadata in (ModelBase.metadata, BaselineBase.metadata):
        table = metadata.tables["social_activities"]
        assert {item.name for item in table.foreign_key_constraints} >= {"fk_social_activities_release_id"}
        assert {item.name for item in table.constraints if isinstance(item, sa.UniqueConstraint)} >= {"uq_social_activities_release_id"}
