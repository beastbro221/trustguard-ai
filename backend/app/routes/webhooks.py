# routes/webhooks.py — Webhook management endpoints.

import os
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app.models.organization import OrgMembership
from app.models.webhook import WebhookEndpoint
from app.services.webhooks import send_test_event, validate_webhook_url
from app.utils.security import get_current_user

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])


class WebhookCreateRequest(BaseModel):
    url: str
    event_types: str = "trust_score_changed,session_terminated,anomaly_detected,mfa_triggered"
    org_id: Optional[int] = None


@router.post("")
def create_webhook(
    body: WebhookCreateRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Register a new webhook endpoint."""
    # SSRF guard: reject non-HTTPS or private-IP targets.
    try:
        validate_webhook_url(body.url)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    # Org membership check: if org_id is supplied, caller must be an admin of that org.
    if body.org_id is not None:
        membership = db.query(OrgMembership).filter(
            OrgMembership.org_id == body.org_id,
            OrgMembership.user_id == current_user.id,
            OrgMembership.role.in_(["owner", "admin"]),
        ).first()
        if not membership:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You must be an admin of the specified organization.",
            )
    secret = f"whsec_{os.urandom(24).hex()}"

    wh = WebhookEndpoint(
        user_id=current_user.id,
        org_id=body.org_id,
        url=body.url,
        secret=secret,
        event_types=body.event_types,
    )
    db.add(wh)
    db.commit()
    db.refresh(wh)

    return {
        "id": wh.id,
        "url": wh.url,
        "secret": secret,  # shown once
        "event_types": wh.event_types.split(","),
        "is_active": wh.is_active,
        "created_at": wh.created_at.isoformat(),
        "message": "Webhook created. Save the secret — it won't be shown again.",
    }


@router.get("")
def list_webhooks(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """List all webhooks for the current user."""
    webhooks = db.query(WebhookEndpoint).filter(
        WebhookEndpoint.user_id == current_user.id
    ).all()

    return [
        {
            "id": wh.id,
            "url": wh.url,
            "event_types": wh.event_types.split(",") if wh.event_types else [],
            "is_active": wh.is_active,
            "failure_count": wh.failure_count,
            "last_triggered": wh.last_triggered.isoformat() if wh.last_triggered else None,
            "created_at": wh.created_at.isoformat(),
        }
        for wh in webhooks
    ]


@router.delete("/{webhook_id}")
def delete_webhook(
    webhook_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Delete a webhook endpoint."""
    wh = db.query(WebhookEndpoint).filter(
        WebhookEndpoint.id == webhook_id,
        WebhookEndpoint.user_id == current_user.id,
    ).first()
    if not wh:
        raise HTTPException(status_code=404, detail="Webhook not found")

    db.delete(wh)
    db.commit()
    return {"message": "Webhook deleted"}


@router.post("/{webhook_id}/test")
def test_webhook(
    webhook_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Send a test event to verify webhook connectivity."""
    wh = db.query(WebhookEndpoint).filter(
        WebhookEndpoint.id == webhook_id,
        WebhookEndpoint.user_id == current_user.id,
    ).first()
    if not wh:
        raise HTTPException(status_code=404, detail="Webhook not found")

    # Re-validate on test too — URL could theoretically be mutated in DB.
    try:
        validate_webhook_url(wh.url)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    result = send_test_event(wh.url, wh.secret)
    return result
