"""Send login events to the webhooks of the user's workspace, without slowing the login."""
import logging
import threading
from types import SimpleNamespace

from sqlalchemy import or_

from app.models.organization import OrgMembership
from app.models.webhook import WebhookEndpoint
from app.services.webhooks import dispatch_event

logger = logging.getLogger("trustguard.login_events")


def _deliver(events, endpoints, data):
    for event in events:
        try:
            dispatch_event(event, data, endpoints)
        except Exception as exc:
            logger.warning("Webhook delivery failed: %s", exc)


def notify_login(db, user, score: int, decision: str, anomaly: bool) -> None:
    orgs = [m.org_id for m in db.query(OrgMembership).filter(OrgMembership.user_id == user.id)]
    rows = db.query(WebhookEndpoint).filter(
        WebhookEndpoint.is_active == True,
        or_(WebhookEndpoint.org_id.in_(orgs),
            (WebhookEndpoint.org_id == None) & (WebhookEndpoint.user_id == user.id)),
    ).all()
    if not rows:
        return
    # Plain copies, because the database session closes before the thread finishes.
    endpoints = [SimpleNamespace(url=r.url, secret=r.secret, event_types=r.event_types, is_active=True)
                 for r in rows]
    events = ["trust_score_changed"]
    events += {"mfa": ["mfa_triggered"], "terminate": ["session_terminated"]}.get(decision, [])
    if anomaly:
        events.append("anomaly_detected")
    data = {"username": user.username, "trust_score": score, "decision": decision}
    threading.Thread(target=_deliver, args=(events, endpoints, data), daemon=True).start()
