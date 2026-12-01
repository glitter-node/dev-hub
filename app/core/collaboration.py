from sqlalchemy import and_, or_, select, false, func

from app.core.models import AuditLog, Organization, OrganizationMember, OrganizationProject, OrganizationTeam, OrganizationTeamMember, Project, ProjectCollaborator, ProjectTeamGrant, User


ROLES = {"contributor", "editor", "release_manager"}


def personal_owner(project):
    return project.personal_owner_id or project.owner_id


def personal_owner_column():
    return func.coalesce(Project.personal_owner_id, Project.owner_id)


def organization_owned_filter():
    return select(OrganizationProject.project_id).where(OrganizationProject.project_id == Project.id, OrganizationProject.owned.is_(True)).correlate(Project).exists()


def personal_project_filter(user_id):
    return and_(personal_owner_column() == user_id, ~organization_owned_filter())


def ownership(db, project):
    link = db.get(OrganizationProject, project.id)
    return link if link and link.owned else None


def organization_role(db, org, user_id, lock=False):
    if org is None or user_id is None:
        return None
    if org.owner_id == user_id:
        return "owner"
    member = db.get(OrganizationMember, (org.id, user_id), with_for_update=lock, populate_existing=lock)
    return member.role if member else None


def capabilities(db, settings, project, user_id, lock=False):
    if project is None or user_id is None:
        return set()
    principal = db.get(User, user_id, with_for_update=lock, populate_existing=lock)
    if principal is None or principal.status != "active":
        return set()
    link = db.get(OrganizationProject, project.id, with_for_update=lock, populate_existing=lock)
    enabled = bool(settings and settings.collaboration_enabled)
    owned = bool(link and link.owned)
    if not owned and personal_owner(project) == user_id:
        return {"read", "manage", "owner", "editor", "release_manager", "collaborate"}
    if not enabled:
        return set()
    org = db.get(Organization, link.organization_id, with_for_update=lock, populate_existing=lock) if link else None
    org_role = organization_role(db, org, user_id, lock)
    if owned and org_role in {"owner", "admin"}:
        result = {"read", "manage", "editor", "release_manager", "collaborate"}
        if org_role == "owner":
            result.add("owner")
        return result
    result = set()
    if not owned:
        namespace = db.get(User, personal_owner(project))
        if namespace is None or namespace.status != "active":
            return result
    entry = db.get(ProjectCollaborator, (project.id, user_id), with_for_update=lock, populate_existing=lock)
    if entry and entry.accepted and entry.role in ROLES:
        result.update({"read", "collaborate", entry.role})
    if owned and org_role:
        query = select(ProjectTeamGrant.role).join(OrganizationTeam, OrganizationTeam.id == ProjectTeamGrant.team_id).join(OrganizationTeamMember, OrganizationTeamMember.team_id == OrganizationTeam.id).where(ProjectTeamGrant.project_id == project.id, OrganizationTeam.organization_id == org.id, OrganizationTeamMember.user_id == user_id)
        for role in db.scalars(query.with_for_update() if lock else query):
            if role in ROLES:
                result.update({"read", "collaborate", role})
    return result


def delegated(db, settings, project, user_id, role, lock=False):
    return role in capabilities(db, settings, project, user_id, lock)


def can_manage(db, settings, project, user_id, lock=False):
    return delegated(db, settings, project, user_id, "manage", lock)


def is_owner(db, settings, project, user_id, lock=False):
    return delegated(db, settings, project, user_id, "owner", lock)


def public_project(db, project, lock=False):
    if project is None or project.visibility != "public" or project.moderation_restricted:
        return False
    link = db.get(OrganizationProject, project.id, with_for_update=lock, populate_existing=lock)
    org = db.get(Organization,link.organization_id,with_for_update=lock,populate_existing=lock) if link and link.owned else None
    owner_id = org.owner_id if org else personal_owner(project)
    owner = db.get(User,owner_id,with_for_update=lock,populate_existing=lock)
    return bool(owner and owner.status == "active")


def can_view_project(db, settings, project, user_id, lock=False):
    if project is None:
        return False
    return public_project(db,project,lock) or delegated(db, settings, project, user_id, "read", lock)


def manager_filter(user_id, enabled=True, owner_only=False):
    owned = select(OrganizationProject.project_id).where(OrganizationProject.project_id == Project.id, OrganizationProject.owned.is_(True)).correlate(Project).exists()
    personal = and_(personal_owner_column() == user_id, ~owned)
    if not enabled:
        return personal
    member = select(OrganizationMember.user_id).where(OrganizationMember.organization_id == Organization.id, OrganizationMember.user_id == user_id, OrganizationMember.role == "admin").correlate(Organization).exists()
    org_manager = select(OrganizationProject.project_id).join(Organization, Organization.id == OrganizationProject.organization_id).where(OrganizationProject.project_id == Project.id, OrganizationProject.owned.is_(True), Organization.owner_id == user_id if owner_only else or_(Organization.owner_id == user_id, member)).correlate(Project).exists()
    return or_(personal, org_manager)


def grant_filter(user_id, enabled=True, role=None):
    manager = manager_filter(user_id, enabled)
    if not enabled:
        return manager
    owner_active = select(User.id).where(User.id == personal_owner_column(), User.status == "active").correlate(Project).exists()
    owned = select(OrganizationProject.project_id).where(OrganizationProject.project_id == Project.id, OrganizationProject.owned.is_(True)).correlate(Project).exists()
    direct = select(ProjectCollaborator.project_id).where(ProjectCollaborator.project_id == Project.id, ProjectCollaborator.user_id == user_id, ProjectCollaborator.accepted.is_(True), ProjectCollaborator.role == role if role else ProjectCollaborator.role.in_(ROLES)).correlate(Project).exists()
    member = select(OrganizationMember.user_id).where(OrganizationMember.organization_id == OrganizationProject.organization_id, OrganizationMember.user_id == user_id).correlate(OrganizationProject).exists()
    team = select(ProjectTeamGrant.project_id).join(OrganizationProject, OrganizationProject.project_id == ProjectTeamGrant.project_id).join(OrganizationTeam, OrganizationTeam.id == ProjectTeamGrant.team_id).join(OrganizationTeamMember, OrganizationTeamMember.team_id == OrganizationTeam.id).where(ProjectTeamGrant.project_id == Project.id, OrganizationProject.owned.is_(True), OrganizationTeam.organization_id == OrganizationProject.organization_id, OrganizationTeamMember.user_id == user_id, member, ProjectTeamGrant.role == role if role else ProjectTeamGrant.role.in_(ROLES)).correlate(Project).exists()
    return or_(manager, and_(or_(owner_active, owned), direct), team)


def public_filter():
    personal_active = select(User.id).where(User.id == personal_owner_column(), User.status == "active").correlate(Project).exists()
    owned = select(OrganizationProject.project_id).where(OrganizationProject.project_id == Project.id,OrganizationProject.owned.is_(True)).correlate(Project).exists()
    org_active = select(OrganizationProject.project_id).join(Organization,Organization.id==OrganizationProject.organization_id).join(User,User.id==Organization.owner_id).where(OrganizationProject.project_id==Project.id,OrganizationProject.owned.is_(True),User.status=="active").correlate(Project).exists()
    return and_(Project.moderation_restricted.is_(False),Project.visibility=="public",or_(and_(~owned,personal_active),org_active))


def visible_filter(user_id, enabled=True):
    return or_(public_filter(), grant_filter(user_id, enabled) if user_id is not None else false())


def responsible_user(db, project):
    link = ownership(db, project)
    org = db.get(Organization, link.organization_id) if link else None
    return org.owner_id if org else personal_owner(project)


def record_organization_activity(db, project, actor_id, action):
    link = ownership(db, project)
    if link:
        db.add(AuditLog(actor_id=actor_id, action="organization." + action, target_type="organization", target_id=link.organization_id))
