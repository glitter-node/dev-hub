import hashlib
import json
from functools import lru_cache
from pathlib import Path

from app.core.models import BetaPolicyAcceptance


@lru_cache(maxsize=8)
def read_policy_file(path):
    if not path:
        return None
    try:
        target = Path(path)
        if not target.is_absolute() or not target.is_file():
            return None
        with target.open('rb') as source:
            raw = source.read(262145)
        if len(raw) > 262144:
            return None
        data = json.loads(raw)
        if not isinstance(data, dict) or data.get('approved') is not True:
            return None
        for kind in ('terms', 'privacy', 'community'):
            item = data[kind]
            if not isinstance(item, dict) or not isinstance(item.get('version'), str) or not 1 <= len(item['version']) <= 40 or item['version'].strip() != item['version']:
                return None
            texts = item['texts']
            for locale in ('ko', 'en', 'ja', 'zh-CN'):
                if not isinstance(texts[locale], str) or not texts[locale].strip() or len(texts[locale]) > 30000:
                    return None
        return data, hashlib.sha256(raw).hexdigest()
    except (OSError, ValueError, KeyError, TypeError):
        return None


def service_policies_enabled(settings):
    return settings.public_beta_enabled or getattr(settings, "production_enabled", False)


def published_policies(settings):
    if not service_policies_enabled(settings) or not settings.policies_ready:
        return None
    result = read_policy_file(settings.beta_policy_file)
    if not result:
        return None
    data, fingerprint = result
    if (data['terms']['version'], data['privacy']['version']) != (settings.terms_version, settings.privacy_version):
        return None
    if getattr(settings, "production_enabled", False) and fingerprint != settings.production_policy_sha256:
        return None
    return data, fingerprint


def registration_available(settings):
    base = bool(settings.registration_enabled and settings.policies_ready and settings.terms_version and settings.privacy_version)
    if not base:
        return False
    if not service_policies_enabled(settings):
        return getattr(settings, "app_env", "development") != "production"
    return bool(published_policies(settings) and settings.auth_email_verification_required and settings.smtp_host and settings.smtp_from_address)


def matching_policy_form(form, published):
    return bool(published and form.get('terms_version') == published[0]['terms']['version'] and form.get('privacy_version') == published[0]['privacy']['version'] and form.get('policy_fingerprint') == published[1] and form.get('terms') == 'on' and form.get('privacy') == 'on')


def record_acceptance(db, user_id, published):
    data, fingerprint = published
    db.add(BetaPolicyAcceptance(user_id=user_id, terms_version=data['terms']['version'], privacy_version=data['privacy']['version'], fingerprint=fingerprint))
