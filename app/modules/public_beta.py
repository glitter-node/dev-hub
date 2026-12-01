from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from app.core.models import AuditLog, BetaFeedback, BetaOnboarding, BetaPolicyAcceptance, User, utcnow
from app.core.public_beta import matching_policy_form, published_policies, record_acceptance
from app.core.security import get_session, limit_request, require_csrf
from app.core.web import current_user, permission_names, render

CATEGORIES = ('bug', 'idea', 'accessibility', 'other')
STATUSES = ('open', 'in_review', 'resolved', 'closed')
PAGE_SIZE = 20


def setup(templates, settings, factory):
    router = APIRouter(include_in_schema=False)

    def enabled():
        if not settings.service_policies_enabled:
            raise HTTPException(404, 'not_found')

    def member(request, db, locked=False):
        user, _ = current_user(request, db, settings)
        if not user:
            raise HTTPException(401, 'login_required')
        if locked:
            user = db.get(User, user.id, with_for_update=True, populate_existing=True)
            session = get_session(db, request.cookies.get(settings.session_cookie_name), lock=True)
            if not user or user.status != 'active' or not session or session.user_id != user.id:
                raise HTTPException(401, 'login_required')
        return user

    def operator(request, db, locked=False):
        user = member(request, db, locked)
        permissions = permission_names(db, user.id)
        required = {'admin.access', 'beta.feedback.read'}
        if locked:
            required.add('beta.feedback.manage')
        if not required.issubset(permissions):
            raise HTTPException(403, 'forbidden')
        return user, {name: True for name in permissions}

    def listing(db, query, before):
        if before is not None:
            query = query.where(BetaFeedback.id < before)
        rows = db.scalars(query.order_by(BetaFeedback.id.desc()).limit(PAGE_SIZE + 1)).all()
        return rows[:PAGE_SIZE], rows[PAGE_SIZE - 1].id if len(rows) > PAGE_SIZE else None

    @router.get('/beta')
    def beta_home(request: Request):
        enabled()
        with factory() as db:
            return render(templates, request, settings, db, 'beta_help.html')

    @router.get('/policies/{kind}')
    def policy(request: Request, kind: str, fingerprint: str | None = None):
        enabled()
        if kind not in ('terms', 'privacy', 'community'):
            raise HTTPException(404, 'not_found')
        published = published_policies(settings)
        if fingerprint is not None and (not published or fingerprint != published[1]):
            raise HTTPException(409, 'beta_policy_changed')
        with factory() as db:
            return render(templates, request, settings, db, 'beta_policy.html', {'policy_kind': kind, 'policy_item': published[0][kind] if published else None}, 200 if published else 503)

    @router.get('/dashboard/onboarding')
    def onboarding(request: Request):
        enabled()
        with factory() as db:
            user = member(request, db)
            state = db.get(BetaOnboarding, user.id)
            published = published_policies(settings)
            accepted = db.scalar(select(BetaPolicyAcceptance.id).where(BetaPolicyAcceptance.user_id == user.id, BetaPolicyAcceptance.fingerprint == published[1]).limit(1)) if published else None
            history = db.scalars(select(BetaPolicyAcceptance).where(BetaPolicyAcceptance.user_id == user.id).order_by(BetaPolicyAcceptance.id.desc()).limit(10)).all()
            return render(templates, request, settings, db, 'beta_onboarding.html', {'policy_history': history, 'onboarding_dismissed': bool(state and state.dismissed), 'policy_accepted': bool(accepted and user.profile and user.profile.terms_version == settings.terms_version and user.profile.privacy_version == settings.privacy_version)})

    @router.post('/dashboard/onboarding')
    async def update_onboarding(request: Request):
        enabled()
        form = await request.form()
        require_csrf(request, form)
        action = form.get('action')
        if action not in ('dismiss', 'restore'):
            raise HTTPException(422, 'invalid_input')
        def change():
            with factory.begin() as db:
                user = member(request, db, True)
                state = db.get(BetaOnboarding, user.id)
                if state is None:
                    db.add(BetaOnboarding(user_id=user.id, dismissed=action == 'dismiss'))
                else:
                    state.dismissed = action == 'dismiss'
        await run_in_threadpool(change)
        return RedirectResponse('/dashboard' if action == 'dismiss' else '/dashboard/onboarding', 303)

    @router.post('/dashboard/onboarding/accept')
    async def accept_policies(request: Request):
        enabled()
        form = await request.form()
        require_csrf(request, form)
        published = published_policies(settings)
        if not matching_policy_form(form, published):
            raise HTTPException(409, 'beta_policy_changed')
        def change():
            with factory.begin() as db:
                user = member(request, db, True)
                if user.profile is None:
                    raise HTTPException(409, 'invalid_input')
                limit_request(db, f'beta-policy:{user.id}', 10, 3600)
                exists = db.scalar(select(BetaPolicyAcceptance.id).where(BetaPolicyAcceptance.user_id == user.id, BetaPolicyAcceptance.fingerprint == published[1]).limit(1))
                if not exists or user.profile.terms_version != settings.terms_version or user.profile.privacy_version != settings.privacy_version:
                    user.profile.terms_version = settings.terms_version
                    user.profile.privacy_version = settings.privacy_version
                    user.profile.consented_at = utcnow()
                    record_acceptance(db, user.id, published)
                    db.add(AuditLog(actor_id=user.id, action='beta.policy.accepted', target_type='user', target_id=user.id))
        await run_in_threadpool(change)
        return RedirectResponse('/dashboard/onboarding', 303)

    @router.get('/dashboard/feedback')
    def feedback_list(request: Request, before: int | None = None):
        enabled()
        with factory() as db:
            user = member(request, db)
            rows, next_before = listing(db, select(BetaFeedback).where(BetaFeedback.user_id == user.id), before)
            return render(templates, request, settings, db, 'beta_feedback.html', {'feedback_rows': rows, 'next_before': next_before, 'categories': CATEGORIES})

    @router.post('/dashboard/feedback')
    async def submit_feedback(request: Request):
        enabled()
        if not settings.beta_feedback_enabled:
            raise HTTPException(503, 'beta_intake_closed')
        form = await request.form()
        require_csrf(request, form)
        category = form.get('category')
        title = form.get('title', '')
        body = form.get('body', '')
        if not isinstance(title, str) or not isinstance(body, str):
            raise HTTPException(422, 'invalid_input')
        title, body = title.strip(), body.strip()
        if category not in CATEGORIES or not 1 <= len(title) <= 150 or not 1 <= len(body) <= 4000:
            raise HTTPException(422, 'invalid_input')
        def create():
            with factory.begin() as db:
                user = member(request, db, True)
                limit_request(db, f'beta-feedback:{user.id}', 5, 3600)
                item = BetaFeedback(user_id=user.id, category=category, title=title, body=body, response='')
                db.add(item)
                db.flush()
                return item.id
        item_id = await run_in_threadpool(create)
        return RedirectResponse(f'/dashboard/feedback/{item_id}', 303)

    @router.get('/dashboard/feedback/{item_id}')
    def feedback_detail(request: Request, item_id: int):
        enabled()
        with factory() as db:
            user = member(request, db)
            item = db.scalar(select(BetaFeedback).where(BetaFeedback.id == item_id, BetaFeedback.user_id == user.id))
            if not item:
                raise HTTPException(404, 'not_found')
            return render(templates, request, settings, db, 'beta_feedback_detail.html', {'item': item})

    @router.post('/dashboard/feedback/{item_id}/withdraw')
    async def withdraw_feedback(request: Request, item_id: int):
        enabled()
        form = await request.form()
        require_csrf(request, form)
        def withdraw():
            with factory.begin() as db:
                user = member(request, db, True)
                item = db.scalar(select(BetaFeedback).where(BetaFeedback.id == item_id, BetaFeedback.user_id == user.id).with_for_update())
                if not item:
                    raise HTTPException(404, 'not_found')
                if item.status != 'withdrawn':
                    item.title = item.body = item.response = ''
                    item.status = 'withdrawn'
                    item.revision += 1
                    db.add(AuditLog(actor_id=user.id, action='beta.feedback.withdrawn', target_type='beta_feedback', target_id=item.id))
        await run_in_threadpool(withdraw)
        return RedirectResponse(f'/dashboard/feedback/{item_id}', 303)

    @router.get('/admin/beta')
    def admin_feedback(request: Request, status: str = 'all', before: int | None = None):
        enabled()
        if status not in ('all', 'withdrawn', *STATUSES):
            raise HTTPException(422, 'invalid_input')
        with factory() as db:
            _, permissions = operator(request, db)
            query = select(BetaFeedback)
            if status != 'all':
                query = query.where(BetaFeedback.status == status)
            rows, next_before = listing(db, query, before)
            return render(templates, request, settings, db, 'beta_admin.html', {'admin_section': 'beta', 'admin_permissions': permissions, 'feedback_rows': rows, 'next_before': next_before, 'status_filter': status, 'statuses': STATUSES, 'policy_published': bool(published_policies(settings))})

    @router.get('/admin/beta/{item_id}')
    def admin_detail(request: Request, item_id: int):
        enabled()
        with factory() as db:
            _, permissions = operator(request, db)
            item = db.get(BetaFeedback, item_id)
            if not item:
                raise HTTPException(404, 'not_found')
            return render(templates, request, settings, db, 'beta_admin.html', {'admin_section': 'beta', 'admin_permissions': permissions, 'item': item, 'statuses': STATUSES})

    @router.post('/admin/beta/{item_id}')
    async def admin_update(request: Request, item_id: int):
        enabled()
        form = await request.form()
        require_csrf(request, form)
        status = form.get('status')
        response = form.get('response', '')
        if not isinstance(response, str):
            raise HTTPException(422, 'invalid_input')
        response = response.strip()
        if status not in STATUSES or len(response) > 4000:
            raise HTTPException(422, 'invalid_input')
        def change():
            with factory.begin() as db:
                user, _ = operator(request, db, True)
                item = db.get(BetaFeedback, item_id, with_for_update=True)
                if not item:
                    raise HTTPException(404, 'not_found')
                if item.status == 'withdrawn' or form.get('revision') != str(item.revision):
                    raise HTTPException(409, 'beta_feedback_changed')
                item.status = status
                item.response = response
                item.updated_at = utcnow()
                item.revision += 1
                db.add(AuditLog(actor_id=user.id, action='beta.feedback.reviewed', target_type='beta_feedback', target_id=item.id, details=status))
        await run_in_threadpool(change)
        return RedirectResponse(f'/admin/beta/{item_id}', 303)

    return router
