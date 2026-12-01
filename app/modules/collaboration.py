from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select, or_, delete, and_
from app.core.models import Organization, OrganizationMember, OrganizationInvite, OrganizationTeam, OrganizationTeamMember, OrganizationProject, ProjectCollaborator, Project, User, AuditLog, ProjectTeamGrant, ProjectOwnershipTransfer, Notification, Release, ReleaseNotificationJob
from app.core.communication import require_member, bounded_text, page_number, communication_limit, blocked
from app.core.collaboration import ROLES, capabilities, can_manage, is_owner, ownership, visible_filter, grant_filter, responsible_user, organization_role, personal_owner
from app.core.communication_notifications import notify
from app.core.security import require_csrf
from app.core.web import render, current_user


def setup(templates, settings, factory):
    router = APIRouter(include_in_schema=False)

    def enabled():
        if not settings.collaboration_enabled:
            raise HTTPException(404, "not_found")

    def organization(db, oid, lock=False):
        row = db.get(Organization, oid, with_for_update=lock)
        if row is None:
            raise HTTPException(404, "not_found")
        return row

    def role(db, org, user, lock=False):
        if not user:
            return None
        if org.owner_id == user.id:
            return "owner"
        return organization_role(db,org,user.id,lock)

    def integer(form, key):
        value = str(form.get(key, ""))
        if not value.isdigit() or len(value) > 18 or int(value) < 1:
            raise HTTPException(422, "invalid_input")
        return int(value)

    def invite_notification(db, recipient_id, actor_id, kind, target_id):
        db.execute(delete(Notification).where(Notification.recipient_id == recipient_id, Notification.kind == kind, Notification.target_id == target_id))
        notify(db, settings, recipient_id, actor_id, kind, target_id)

    @router.get("/organizations")
    def directory(request: Request):
        enabled()
        with factory() as db:
            user, _ = current_user(request, db, settings)
            page = page_number(request)
            query = select(Organization).where((Organization.visibility == "public") & Organization.moderation_restricted.is_(False))
            if user:
                query = select(Organization).where(or_((Organization.visibility == "public") & Organization.moderation_restricted.is_(False), Organization.owner_id == user.id, Organization.id.in_(select(OrganizationMember.organization_id).where(OrganizationMember.user_id == user.id))))
            rows = db.scalars(query.order_by(Organization.id.desc()).offset((page-1)*20).limit(21)).all()
            invites = db.execute(select(OrganizationInvite, Organization.name).join(Organization, Organization.id == OrganizationInvite.organization_id).where(OrganizationInvite.user_id == user.id).order_by(OrganizationInvite.organization_id).offset((page-1)*20).limit(21)).all() if user else []
            projects = db.execute(select(ProjectCollaborator, Project.name).join(Project, Project.id == ProjectCollaborator.project_id).where(ProjectCollaborator.user_id == user.id, or_(ProjectCollaborator.accepted.is_(False), grant_filter(user.id))).order_by(Project.id).offset((page-1)*20).limit(21)).all() if user else []
            shared = db.execute(select(Project, User.username).join(User, User.id == Project.owner_id).where(grant_filter(user.id), ~select(ProjectCollaborator.project_id).where(ProjectCollaborator.project_id == Project.id, ProjectCollaborator.user_id == user.id).correlate(Project).exists()).order_by(Project.id.desc()).offset((page-1)*20).limit(21)).all() if user else []
            transfers = db.execute(select(ProjectOwnershipTransfer, Project.name, Organization.name).join(Project, Project.id == ProjectOwnershipTransfer.project_id).outerjoin(Organization, Organization.id==ProjectOwnershipTransfer.target_org_id).where(ProjectOwnershipTransfer.recipient_id == user.id).order_by(Project.id).offset((page-1)*20).limit(21)).all() if user else []
            return render(templates, request, settings, db, "organizations.html", {"organizations": rows[:20], "more": any(len(items)>20 for items in (rows,shared,invites,projects,transfers)), "page": page, "invites": invites[:20], "collaborations": projects[:20], "shared": shared[:20], "transfers": transfers[:20]})

    @router.post("/organizations")
    async def create(request: Request):
        enabled()
        form = await request.form()
        require_csrf(request, form)
        with factory.begin() as db:
            user = require_member(request, db, settings)
            communication_limit(db, "organization-create", user.id, 10, 3600)
            org = Organization(owner_id=user.id, name=bounded_text(form.get("name"),120), description="", visibility="private")
            db.add(org)
            db.flush()
            oid = org.id
        return RedirectResponse(f"/organizations/{oid}",303)

    @router.get("/organizations/{oid}")
    def detail(request: Request, oid: int):
        enabled()
        with factory() as db:
            user, _ = current_user(request, db, settings)
            org = organization(db, oid)
            access = role(db, org, user)
            if not access and (org.visibility != "public" or org.moderation_restricted):
                raise HTTPException(404,"not_found")
            page = page_number(request)
            members = db.execute(select(OrganizationMember, User.username).join(User, User.id == OrganizationMember.user_id).where(OrganizationMember.organization_id == oid).order_by(OrganizationMember.user_id).offset((page-1)*20).limit(21)).all() if access else []
            teams = db.scalars(select(OrganizationTeam).where(OrganizationTeam.organization_id == oid).limit(100)).all() if access else []
            team_members = db.execute(select(OrganizationTeamMember, User.username).join(User, User.id == OrganizationTeamMember.user_id).join(OrganizationTeam, OrganizationTeam.id == OrganizationTeamMember.team_id).where(OrganizationTeam.organization_id == oid).limit(1000)).all() if access else []
            projects = db.execute(select(Project, User.username, OrganizationProject.owned).join(OrganizationProject, OrganizationProject.project_id == Project.id).join(User, User.id == Project.owner_id).where(OrganizationProject.organization_id == oid, visible_filter(user.id if user else None)).order_by(Project.id).limit(100)).all()
            return render(templates, request, settings, db, "organization_detail.html", {"org":org,"owner_username":db.get(User,org.owner_id).username if access else None,"access":access,"members":members[:20],"page":page,"more":len(members)>20,"activity":db.scalars(select(AuditLog).where(AuditLog.target_type=="organization",AuditLog.target_id==oid).order_by(AuditLog.id.desc()).limit(20)).all() if access in {"owner","admin"} else [],"teams":teams,"team_members":team_members,"projects":projects})

    @router.post("/organizations/{oid}/actions")
    async def actions(request: Request, oid: int):
        enabled()
        form = await request.form()
        require_csrf(request, form)
        action = str(form.get("action",""))
        with factory.begin() as db:
            user = require_member(request, db, settings)
            if db.get(User, user.id, with_for_update=True, populate_existing=True).status != "active":
                raise HTTPException(403,"forbidden")
            org = organization(db, oid, True)
            access = role(db, org, user, True)
            communication_limit(db,"organization-action",user.id,60,60)
            if action in {"accept","decline"}:
                invite = db.get(OrganizationInvite,(oid,user.id),with_for_update=True,populate_existing=True)
                if not invite:
                    raise HTTPException(404,"not_found")
                if action == "accept":
                    inviter = db.get(User,invite.inviter_id or org.owner_id,with_for_update=True,populate_existing=True)
                    inviter_role = organization_role(db,org,inviter.id,True) if inviter else None
                    if not inviter or inviter.status != "active" or invite.role not in {"member","admin"} or inviter_role not in {"owner","admin"} or invite.role == "admin" and inviter_role != "owner" or blocked(db,user.id,org.owner_id) or blocked(db,user.id,inviter.id):
                        raise HTTPException(403,"forbidden")
                if action == "accept" and not access:
                    db.add(OrganizationMember(organization_id=oid,user_id=user.id,role=invite.role))
                db.delete(invite)
            elif action == "leave" and access in {"admin","member"}:
                db.execute(delete(OrganizationTeamMember).where(OrganizationTeamMember.user_id==user.id,OrganizationTeamMember.team_id.in_(select(OrganizationTeam.id).where(OrganizationTeam.organization_id==oid))))
                db.delete(db.get(OrganizationMember,(oid,user.id)))
            elif access in {"owner","admin"}:
                if action == "edit":
                    org.name = bounded_text(form.get("name"),120)
                    org.description = str(form.get("description","")).strip()[:4000]
                    visibility = str(form.get("visibility",""))
                    if visibility not in {"public","private"}:
                        raise HTTPException(422,"invalid_input")
                    org.visibility = visibility
                elif action in {"invite","remove","transfer","team_add","team_remove","set_member_role"}:
                    target = db.scalar(select(User).where(User.username==str(form.get("username","")),User.status=="active").with_for_update())
                    if not target or target.id==org.owner_id or action=="invite" and blocked(db,user.id,target.id):
                        raise HTTPException(422,"invalid_input")
                    member = db.get(OrganizationMember,(oid,target.id),with_for_update=True,populate_existing=True)
                    if action == "invite":
                        chosen = str(form.get("role","member"))
                        if chosen not in {"member","admin"} or chosen=="admin" and access!="owner" or member:
                            raise HTTPException(422,"invalid_input")
                        invite = db.get(OrganizationInvite,(oid,target.id))
                        if invite is None:
                            db.add(OrganizationInvite(organization_id=oid,user_id=target.id,role=chosen,inviter_id=user.id))
                            invite_notification(db,target.id,user.id,"organization_invite",oid)
                        else:
                            if invite.role=="admin" and access!="owner":
                                raise HTTPException(403,"forbidden")
                            invite.role=chosen
                            invite.inviter_id=user.id
                            invite_notification(db,target.id,user.id,"organization_invite",oid)
                    elif action == "remove":
                        if not member or member.role=="admin" and access!="owner":
                            raise HTTPException(403,"forbidden")
                        db.execute(delete(OrganizationTeamMember).where(OrganizationTeamMember.user_id==target.id,OrganizationTeamMember.team_id.in_(select(OrganizationTeam.id).where(OrganizationTeam.organization_id==oid))))
                        db.delete(member)
                    elif action == "set_member_role":
                        chosen = str(form.get("role",""))
                        if access != "owner" or not member or chosen not in {"admin","member"}:
                            raise HTTPException(403,"forbidden")
                        member.role = chosen
                    elif action == "transfer":
                        if access!="owner" or not member or member.role!="admin":
                            raise HTTPException(403,"forbidden")
                        db.delete(member)
                        db.add(OrganizationMember(organization_id=oid,user_id=user.id,role="admin"))
                        org.owner_id=target.id
                        db.execute(delete(ProjectOwnershipTransfer).where(or_(ProjectOwnershipTransfer.source_org_id==oid,ProjectOwnershipTransfer.target_org_id==oid)))
                        db.execute(delete(OrganizationTeamMember).where(OrganizationTeamMember.user_id==target.id,OrganizationTeamMember.team_id.in_(select(OrganizationTeam.id).where(OrganizationTeam.organization_id==oid))))
                    else:
                        team_id = str(form.get("team_id",""))
                        team = db.get(OrganizationTeam,int(team_id)) if team_id.isdigit() and len(team_id)<19 else None
                        if not team or team.organization_id!=oid or not member:
                            raise HTTPException(404,"not_found")
                        entry = db.get(OrganizationTeamMember,(team.id,target.id))
                        if action=="team_add" and not entry:
                            db.add(OrganizationTeamMember(team_id=team.id,user_id=target.id))
                        elif action=="team_remove" and entry:
                            db.delete(entry)
                elif action in {"team_rename", "team_delete"}:
                    tid = str(form.get("team_id", ""))
                    team = db.get(OrganizationTeam, int(tid)) if tid.isdigit() and len(tid)<19 else None
                    if not team or team.organization_id != oid:
                        raise HTTPException(404, "not_found")
                    if action == "team_rename":
                        team.name = bounded_text(form.get("name"),120)
                    else:
                        db.execute(delete(OrganizationTeamMember).where(OrganizationTeamMember.team_id==team.id))
                        db.delete(team)
                elif action == "cancel_invite":
                    target = db.scalar(select(User).where(User.username==str(form.get("username",""))))
                    invite = db.get(OrganizationInvite,(oid,target.id)) if target else None
                    if not invite or invite.role=="admin" and access!="owner":
                        raise HTTPException(404,"not_found")
                    db.delete(invite)
                elif action == "team_create":
                    db.add(OrganizationTeam(organization_id=oid,name=bounded_text(form.get("name"),120)))
                elif action in {"link","unlink"}:
                    pid = str(form.get("project_id",""))
                    project = db.get(Project,int(pid),with_for_update=True) if pid.isdigit() and len(pid)<19 else None
                    if not project or not is_owner(db,settings,project,user.id,True) or ownership(db,project):
                        raise HTTPException(404,"not_found")
                    link = db.get(OrganizationProject,project.id)
                    if action=="link" and not link:
                        db.add(OrganizationProject(project_id=project.id,organization_id=oid))
                    elif action=="unlink" and link and link.organization_id==oid and not link.owned:
                        db.delete(link)
                    else:
                        raise HTTPException(409,"invalid_input")
                else:
                    raise HTTPException(422,"invalid_input")
            else:
                raise HTTPException(403,"forbidden")
            db.add(AuditLog(actor_id=user.id,action="organization."+action,target_type="organization",target_id=oid))
        return RedirectResponse("/organizations" if action in {"leave","decline"} else f"/organizations/{oid}",303)

    @router.get("/collaboration/projects/{pid}")
    def collaborators(request: Request,pid:int):
        enabled()
        with factory() as db:
            user=require_member(request,db,settings)
            project=db.get(Project,pid)
            entry=db.get(ProjectCollaborator,(pid,user.id))
            permissions = capabilities(db,settings,project,user.id)
            if "collaborate" not in permissions:
                raise HTTPException(404,"not_found")
            rows=db.execute(select(ProjectCollaborator,User.username).join(User,User.id==ProjectCollaborator.user_id).where(ProjectCollaborator.project_id==pid).where(or_(ProjectCollaborator.accepted.is_(True), ProjectCollaborator.user_id==user.id) if "manage" not in permissions else True).order_by(ProjectCollaborator.user_id).offset((page_number(request)-1)*20).limit(21)).all()
            return render(templates,request,settings,db,"project_collaboration.html",{"project":project,"collaborators":rows[:20],"page":page_number(request),"more":len(rows)>20,"can_edit":"editor" in permissions,"can_release":"release_manager" in permissions,"owner":"manage" in permissions,"can_transfer":"owner" in permissions,"can_leave":bool(entry and entry.accepted),"owner_username":project.owner.username,"owned_link":ownership(db,project),"transfer":db.get(ProjectOwnershipTransfer,pid) if "owner" in permissions else None,"transfer_organizations":db.scalars(select(Organization).where(or_((Organization.visibility=="public") & Organization.moderation_restricted.is_(False),Organization.owner_id==user.id,Organization.id.in_(select(OrganizationMember.organization_id).where(OrganizationMember.user_id==user.id))), Organization.id != (ownership(db,project).organization_id if ownership(db,project) else 0)).order_by(Organization.name,Organization.id).limit(100)).all() if "owner" in permissions else [],"teams_for_grants":db.scalars(select(OrganizationTeam).where(OrganizationTeam.organization_id==ownership(db,project).organization_id).order_by(OrganizationTeam.name,OrganizationTeam.id).limit(100)).all() if "manage" in permissions and ownership(db,project) else [],"grants":db.execute(select(ProjectTeamGrant,OrganizationTeam.name).join(OrganizationTeam,OrganizationTeam.id==ProjectTeamGrant.team_id).where(ProjectTeamGrant.project_id==pid).order_by(ProjectTeamGrant.team_id).limit(100)).all() if "manage" in permissions else []})

    @router.post("/collaboration/projects/{pid}")
    async def collaboration_action(request:Request,pid:int):
        enabled()
        form=await request.form()
        require_csrf(request,form)
        action=str(form.get("action",""))
        with factory.begin() as db:
            user=require_member(request,db,settings)
            project=db.get(Project,pid,with_for_update=True,populate_existing=True)
            if db.get(User,user.id,with_for_update=True,populate_existing=True).status != "active":
                raise HTTPException(403,"forbidden")
            if not project:
                raise HTTPException(404,"not_found")
            communication_limit(db,"project-collaboration",user.id,60,60)
            if action in {"accept","decline","leave"}:
                entry=db.get(ProjectCollaborator,(pid,user.id),with_for_update=True,populate_existing=True)
                if not entry:
                    raise HTTPException(404,"not_found")
                if action=="accept":
                    manager_id = responsible_user(db,project)
                    inviter_id = entry.inviter_id or manager_id
                    if entry.accepted or entry.role not in ROLES or blocked(db,user.id,manager_id) or blocked(db,user.id,inviter_id) or not can_manage(db,settings,project,inviter_id,True):
                        raise HTTPException(403,"forbidden")
                    entry.accepted=True
                else:
                    if (action == "leave") != bool(entry.accepted):
                        raise HTTPException(409,"invalid_input")
                    db.delete(entry)
            elif action in {"invite","remove","set_role"} and can_manage(db,settings,project,user.id,True):
                target=db.scalar(select(User).where(User.username==str(form.get("username","")),User.status=="active").with_for_update())
                if not target or target.id==user.id or action=="invite" and (blocked(db,user.id,target.id) or can_manage(db,settings,project,target.id)):
                    raise HTTPException(422,"invalid_input")
                entry=db.get(ProjectCollaborator,(pid,target.id),with_for_update=True,populate_existing=True)
                chosen = str(form.get("role","contributor"))
                if chosen not in {"contributor","editor","release_manager"}:
                    raise HTTPException(422,"invalid_input")
                if action=="set_role" and entry and entry.accepted:
                    entry.role=chosen
                elif action=="invite" and not entry:
                    db.add(ProjectCollaborator(project_id=pid,user_id=target.id,role=chosen,accepted=False,inviter_id=user.id))
                    invite_notification(db,target.id,user.id,"project_invite",pid)
                elif action=="remove" and entry:
                    db.delete(entry)
                else:
                    raise HTTPException(409,"invalid_input")
            elif action in {"team_grant", "team_revoke"}:
                if not can_manage(db,settings,project,user.id,True):
                    raise HTTPException(403,"forbidden")
                link = ownership(db,project)
                team = db.get(OrganizationTeam,integer(form,"team_id"),with_for_update=True)
                if not link or not team or team.organization_id != link.organization_id:
                    raise HTTPException(404,"not_found")
                grant = db.get(ProjectTeamGrant,(pid,team.id),with_for_update=True)
                chosen = str(form.get("role","contributor"))
                if action == "team_grant" and chosen in ROLES:
                    if grant:
                        grant.role = chosen
                    else:
                        db.add(ProjectTeamGrant(project_id=pid,team_id=team.id,role=chosen))
                elif action == "team_revoke" and grant:
                    db.delete(grant)
                else:
                    raise HTTPException(422,"invalid_input")
                db.add(AuditLog(actor_id=user.id,action="organization."+action,target_type="organization",target_id=link.organization_id))
            elif action in {"request_transfer","cancel_transfer","accept_transfer","decline_transfer"}:
                transfer = db.get(ProjectOwnershipTransfer,pid,with_for_update=True)
                link = db.get(OrganizationProject,pid,with_for_update=True,populate_existing=True)
                source_id = link.organization_id if link and link.owned else None
                if action == "request_transfer":
                    if not is_owner(db,settings,project,user.id,True):
                        raise HTTPException(403,"forbidden")
                    if transfer:
                        raise HTTPException(409,"invalid_input")
                    target_raw = str(form.get("organization_id",""))
                    target_org = organization(db,integer(form,"organization_id"),True) if target_raw not in {"","personal"} else None
                    target_id = target_org.id if target_org else None
                    if target_org and (target_org.visibility != "public" or target_org.moderation_restricted) and not organization_role(db,target_org,user.id,True):
                        raise HTTPException(404,"not_found")
                    if target_org:
                        if target_id == source_id:
                            raise HTTPException(422,"invalid_input")
                        recipient = target_org.owner_id
                    else:
                        target_name = bounded_text(form.get("recipient_username"),40)
                        person = db.scalar(select(User).where(User.username==target_name,User.status=="active").with_for_update())
                        if not person or source_id is None and personal_owner(project)==person.id:
                            raise HTTPException(422,"invalid_input")
                        recipient = person.id
                    person = db.get(User,recipient,with_for_update=True,populate_existing=True)
                    if not person or person.status != "active" or blocked(db,user.id,recipient):
                        raise HTTPException(403,"forbidden")
                    db.add(ProjectOwnershipTransfer(project_id=pid,source_org_id=source_id,target_org_id=target_id,requester_id=user.id,recipient_id=recipient))
                    invite_notification(db,recipient,user.id,"ownership_invite",pid)
                elif action == "cancel_transfer":
                    if not transfer or not is_owner(db,settings,project,user.id,True):
                        raise HTTPException(404,"not_found")
                    db.delete(transfer)
                elif action == "decline_transfer":
                    if not transfer or transfer.recipient_id != user.id:
                        raise HTTPException(404,"not_found")
                    db.delete(transfer)
                else:
                    if not transfer or transfer.recipient_id != user.id or transfer.source_org_id != source_id or not is_owner(db,settings,project,transfer.requester_id,True) or blocked(db,user.id,transfer.requester_id):
                        raise HTTPException(403,"forbidden")
                    target_org = organization(db,transfer.target_org_id,True) if transfer.target_org_id else None
                    if target_org and target_org.owner_id != user.id:
                        raise HTTPException(403,"forbidden")
                    db.execute(delete(ProjectTeamGrant).where(ProjectTeamGrant.project_id==pid))
                    db.execute(delete(ProjectCollaborator).where(ProjectCollaborator.project_id==pid,ProjectCollaborator.accepted.is_(False)))
                    db.execute(delete(ReleaseNotificationJob).where(ReleaseNotificationJob.release_id.in_(select(Release.id).where(Release.project_id==pid))))
                    if target_org:
                        project.personal_owner_id = None
                        if link:
                            link.organization_id = target_org.id
                            link.owned = True
                        else:
                            db.add(OrganizationProject(project_id=pid,organization_id=target_org.id,owned=True))
                    else:
                        project.personal_owner_id = None if user.id == project.owner_id else user.id
                        if link:
                            db.delete(link)
                    for oid in {source_id,transfer.target_org_id} - {None}:
                        db.add(AuditLog(actor_id=user.id,action="organization.ownership_transfer",target_type="organization",target_id=oid))
                    db.delete(transfer)
            else:
                raise HTTPException(403,"forbidden")
            db.add(AuditLog(actor_id=user.id,action="project.collaboration."+action,target_type="project",target_id=pid))
            current_link = ownership(db,project)
            if current_link and action in {"invite","remove","set_role","accept","leave","decline"}:
                db.add(AuditLog(actor_id=user.id,action="organization."+action,target_type="organization",target_id=current_link.organization_id))
        return RedirectResponse("/organizations" if action in {"decline","leave","accept_transfer","decline_transfer"} else f"/collaboration/projects/{pid}",303)

    return router
