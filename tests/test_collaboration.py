from types import SimpleNamespace

from app.core.collaboration import capabilities, can_view_project, is_owner, personal_owner
from app.core.models import Organization, OrganizationMember, OrganizationProject, ProjectCollaborator, User


def context(owned=False, effective_owner=None, direct=None, organization_role=None, team_roles=(), enabled=True):
    project = SimpleNamespace(id=10, owner_id=1, personal_owner_id=effective_owner, visibility="private", moderation_restricted=False)
    org = SimpleNamespace(id=20, owner_id=2)
    def get(model, key, **kwargs):
        if model is User:
            return SimpleNamespace(status="active")
        if model is OrganizationProject:
            return SimpleNamespace(organization_id=20, owned=True) if owned else None
        if model is Organization:
            return org
        if model is OrganizationMember:
            return SimpleNamespace(role=organization_role) if organization_role and key == (20, 3) else None
        if model is ProjectCollaborator:
            return SimpleNamespace(role=direct, accepted=True) if direct and key == (10, 3) else None
        return None
    db = SimpleNamespace(get=get, scalars=lambda query: team_roles)
    return db, SimpleNamespace(collaboration_enabled=enabled), project


def test_legacy_personal_owner():
    db, settings, project = context()
    assert personal_owner(project) == 1
    assert is_owner(db, settings, project, 1)
    assert not can_view_project(db, settings, project, 3)


def test_transfer_removes_namespace_owner_authority():
    db, settings, project = context(effective_owner=3)
    assert is_owner(db, settings, project, 3)
    assert not can_view_project(db, settings, project, 1)


def test_organization_owner_and_admin_boundaries():
    db, settings, project = context(owned=True, organization_role="admin")
    assert is_owner(db, settings, project, 2)
    assert "manage" in capabilities(db, settings, project, 3)
    assert not is_owner(db, settings, project, 3)
    assert not can_view_project(db, settings, project, 1)


def test_team_and_direct_roles_combine_without_owner_authority():
    db, settings, project = context(owned=True, direct="editor", organization_role="member", team_roles=("release_manager",))
    assert capabilities(db, settings, project, 3) == {"read", "collaborate", "editor", "release_manager"}


def test_team_membership_required_and_gate_fails_closed():
    db, settings, project = context(owned=True, team_roles=("editor",))
    assert not can_view_project(db, settings, project, 3)
    settings.collaboration_enabled = False
    assert not can_view_project(db, settings, project, 1)
    assert not can_view_project(db, settings, project, 2)
