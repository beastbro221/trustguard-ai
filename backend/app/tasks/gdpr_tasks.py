# tasks/gdpr_tasks.py — GDPR "right to erasure" data nuke (Phase 6).
#
# When a tenant closes their account, this Celery task irreversibly deletes
# ALL of their data: telemetry, device fingerprints, biometric baselines,
# custom configs (branding, webhooks, oauth apps), audit logs, MFA, sessions,
# memberships, the users that belong only to this org, and the org row itself.
#
# Runnable synchronously too (purge_tenant_data) for environments without Celery.

import logging

logger = logging.getLogger("trustguard.gdpr")

# Celery is optional — the synchronous purge_tenant_data() must work even when
# the celery package / broker isn't available (e.g. local dev, single process).
try:
    from app.tasks.celery_app import celery_app
    _CELERY = True
except Exception:  # ImportError or broker config issues
    celery_app = None
    _CELERY = False


def purge_tenant_data(org_id: int) -> dict:
    """
    Irreversibly delete every trace of a tenant. Returns a summary of deletions.
    Safe to call directly (without Celery).
    """
    from app.database import SessionLocal
    from app.models.organization import Organization, OrgMembership, OrgUsageLog
    from app.models.user import User, ActiveSession, AuditLog
    from app.models.device import DeviceProfile, BiometricBaselineRecord
    from app.models.mfa import (
        MFAEnrollment, MFABackupCode, WebAuthnCredential, WebAuthnChallenge,
    )
    from app.models.webhook import WebhookEndpoint
    from app.models.branding import TenantBranding
    from app.models.oauth_app import OAuthApp, OAuthCode

    db = SessionLocal()
    summary = {"org_id": org_id, "deleted": {}}
    try:
        org = db.query(Organization).filter(Organization.id == org_id).first()
        if not org:
            return {"org_id": org_id, "status": "not_found"}

        memberships = db.query(OrgMembership).filter(OrgMembership.org_id == org_id).all()
        member_ids = [m.user_id for m in memberships]

        # Only delete users that belong to NO other organization
        users_to_delete = []
        for uid in member_ids:
            other = db.query(OrgMembership).filter(
                OrgMembership.user_id == uid,
                OrgMembership.org_id != org_id,
            ).count()
            if other == 0:
                users_to_delete.append(uid)

        def _wipe(model, field, ids):
            if not ids:
                return 0
            n = db.query(model).filter(field.in_(ids)).delete(synchronize_session=False)
            return n

        # Tenant-scoped configs
        summary["deleted"]["branding"] = db.query(TenantBranding).filter(
            TenantBranding.org_id == org_id).delete(synchronize_session=False)
        summary["deleted"]["webhooks"] = db.query(WebhookEndpoint).filter(
            WebhookEndpoint.org_id == org_id).delete(synchronize_session=False)
        summary["deleted"]["usage_logs"] = db.query(OrgUsageLog).filter(
            OrgUsageLog.org_id == org_id).delete(synchronize_session=False)

        # Per-user data (telemetry, device fingerprints, biometrics, MFA, sessions)
        summary["deleted"]["devices"] = _wipe(DeviceProfile, DeviceProfile.user_id, users_to_delete)
        summary["deleted"]["biometrics"] = _wipe(BiometricBaselineRecord, BiometricBaselineRecord.user_id, users_to_delete)
        summary["deleted"]["mfa"] = _wipe(MFAEnrollment, MFAEnrollment.user_id, users_to_delete)
        summary["deleted"]["backup_codes"] = _wipe(MFABackupCode, MFABackupCode.user_id, users_to_delete)
        summary["deleted"]["webauthn"] = _wipe(WebAuthnCredential, WebAuthnCredential.user_id, users_to_delete)
        _wipe(WebAuthnChallenge, WebAuthnChallenge.user_id, users_to_delete)
        summary["deleted"]["sessions"] = _wipe(ActiveSession, ActiveSession.user_id, users_to_delete)
        summary["deleted"]["audit_logs"] = _wipe(AuditLog, AuditLog.user_id, users_to_delete)

        # OAuth apps owned by these users (+ their codes)
        owned_apps = db.query(OAuthApp).filter(OAuthApp.owner_id.in_(users_to_delete)).all() if users_to_delete else []
        app_ids = [a.id for a in owned_apps]
        if app_ids:
            db.query(OAuthCode).filter(OAuthCode.app_id.in_(app_ids)).delete(synchronize_session=False)
            db.query(OAuthApp).filter(OAuthApp.id.in_(app_ids)).delete(synchronize_session=False)
        summary["deleted"]["oauth_apps"] = len(app_ids)

        # Memberships, then users, then org
        db.query(OrgMembership).filter(OrgMembership.org_id == org_id).delete(synchronize_session=False)
        summary["deleted"]["users"] = _wipe(User, User.id, users_to_delete)
        db.query(Organization).filter(Organization.id == org_id).delete(synchronize_session=False)
        summary["deleted"]["organization"] = 1

        db.commit()
        summary["status"] = "purged"
        logger.warning(f"GDPR data nuke complete for org {org_id}: {summary['deleted']}")
        return summary
    except Exception as e:
        db.rollback()
        logger.error(f"GDPR data nuke failed for org {org_id}: {e}")
        return {"org_id": org_id, "status": "error", "error": str(e)}
    finally:
        db.close()


if _CELERY:
    @celery_app.task(name="app.tasks.gdpr_tasks.nuke_tenant")
    def nuke_tenant(org_id: int) -> dict:
        """Celery entrypoint for the GDPR data nuke."""
        return purge_tenant_data(org_id)
else:
    def nuke_tenant(org_id: int) -> dict:  # type: ignore[misc]
        """Synchronous fallback when Celery is unavailable (no .delay attr)."""
        return purge_tenant_data(org_id)
