# routes/public.py — Unauthenticated public endpoints (Phase 0).

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app.models.platform import ContactLead

router = APIRouter(prefix="/public", tags=["Public"])


class ContactRequest(BaseModel):
    name: str
    email: str
    company: Optional[str] = None
    message: Optional[str] = None


@router.post("/contact")
def contact_sales(body: ContactRequest, db: Session = Depends(get_db)):
    """Record a Contact Sales submission from the marketing site."""
    lead = ContactLead(name=body.name.strip(), email=body.email.strip(),
                       company=(body.company or "").strip() or None,
                       message=(body.message or "").strip() or None)
    db.add(lead); db.commit()
    return {"message": "Thanks — our team will reach out shortly."}
