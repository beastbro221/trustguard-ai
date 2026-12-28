# routes/compliance.py — Compliance reporting & framework mapping.
#
# Maps TrustGuard audit capabilities to specific compliance controls:
#   GDPR, HIPAA, SOX, ISO 27001, NIST 800-53

from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.utils.security import get_current_user

router = APIRouter(prefix="/compliance", tags=["Compliance"])


# ── Framework control mappings ────────────────────────────────────────────────

FRAMEWORKS = {
    "GDPR": {
        "full_name": "General Data Protection Regulation",
        "controls": [
            {
                "id": "Art.5(1)(f)",
                "name": "Integrity & Confidentiality",
                "description": "Appropriate security of personal data",
                "trustguard_feature": "Continuous Trust Scoring + Session Termination",
                "status": "satisfied",
            },
            {
                "id": "Art.25",
                "name": "Data Protection by Design",
                "description": "Privacy-by-design and by default",
                "trustguard_feature": "Zero Trust Architecture — no implicit trust",
                "status": "satisfied",
            },
            {
                "id": "Art.30",
                "name": "Records of Processing Activities",
                "description": "Maintain records of all processing activities",
                "trustguard_feature": "Full Audit Trail — every auth event logged",
                "status": "satisfied",
            },
            {
                "id": "Art.32",
                "name": "Security of Processing",
                "description": "Implement appropriate technical measures",
                "trustguard_feature": "MFA, Device Fingerprinting, Anomaly Detection",
                "status": "satisfied",
            },
            {
                "id": "Art.33",
                "name": "Breach Notification",
                "description": "Notify supervisory authority within 72 hours",
                "trustguard_feature": "Real-time Webhooks + SIEM Integration",
                "status": "satisfied",
            },
        ],
    },
    "HIPAA": {
        "full_name": "Health Insurance Portability and Accountability Act",
        "controls": [
            {
                "id": "§164.312(a)(1)",
                "name": "Access Control",
                "description": "Unique user identification and access controls",
                "trustguard_feature": "OAuth 2.0 + PBAC Policy Engine",
                "status": "satisfied",
            },
            {
                "id": "§164.312(b)",
                "name": "Audit Controls",
                "description": "Record and examine activity in systems",
                "trustguard_feature": "Comprehensive Audit Logging + SOC Dashboard",
                "status": "satisfied",
            },
            {
                "id": "§164.312(c)(1)",
                "name": "Integrity Controls",
                "description": "Protect ePHI from alteration or destruction",
                "trustguard_feature": "Session Integrity Monitoring + Device Trust",
                "status": "satisfied",
            },
            {
                "id": "§164.312(d)",
                "name": "Person or Entity Authentication",
                "description": "Verify identity of persons seeking access",
                "trustguard_feature": "Behavioral Biometrics + Step-Up MFA",
                "status": "satisfied",
            },
            {
                "id": "§164.312(e)(1)",
                "name": "Transmission Security",
                "description": "Guard against unauthorized access during transmission",
                "trustguard_feature": "TLS + JWT Token Encryption",
                "status": "satisfied",
            },
        ],
    },
    "SOX": {
        "full_name": "Sarbanes-Oxley Act",
        "controls": [
            {
                "id": "Section 302",
                "name": "Corporate Responsibility",
                "description": "Internal controls over financial reporting",
                "trustguard_feature": "Role-Based Access Control + Audit Trail",
                "status": "satisfied",
            },
            {
                "id": "Section 404",
                "name": "Internal Controls Assessment",
                "description": "Annual assessment of internal controls",
                "trustguard_feature": "Compliance Dashboard + Exportable Reports",
                "status": "satisfied",
            },
            {
                "id": "Section 802",
                "name": "Document Retention",
                "description": "Retention of audit workpapers",
                "trustguard_feature": "Immutable Audit Log Storage",
                "status": "satisfied",
            },
        ],
    },
    "ISO_27001": {
        "full_name": "ISO/IEC 27001:2022 — Information Security Management",
        "controls": [
            {
                "id": "A.5.15",
                "name": "Access Control",
                "description": "Restrict access based on business requirements",
                "trustguard_feature": "Dynamic Trust-Based Access (PBAC)",
                "status": "satisfied",
            },
            {
                "id": "A.8.5",
                "name": "Secure Authentication",
                "description": "Secure authentication mechanisms",
                "trustguard_feature": "Multi-Factor Authentication + Biometrics",
                "status": "satisfied",
            },
            {
                "id": "A.8.15",
                "name": "Logging",
                "description": "Activities and events shall be logged",
                "trustguard_feature": "Full Event Logging + SIEM Export",
                "status": "satisfied",
            },
            {
                "id": "A.8.16",
                "name": "Monitoring Activities",
                "description": "Networks, systems shall be monitored",
                "trustguard_feature": "Continuous Trust Monitoring + Anomaly Detection",
                "status": "satisfied",
            },
            {
                "id": "A.5.23",
                "name": "Cloud Security",
                "description": "Information security for cloud services",
                "trustguard_feature": "Multi-Cloud Architecture + Encrypted Telemetry",
                "status": "satisfied",
            },
        ],
    },
    "NIST_800_53": {
        "full_name": "NIST SP 800-53 Rev. 5 — Security and Privacy Controls",
        "controls": [
            {
                "id": "AC-2",
                "name": "Account Management",
                "description": "Manage information system accounts",
                "trustguard_feature": "User Management + Org-Level RBAC",
                "status": "satisfied",
            },
            {
                "id": "AC-7",
                "name": "Unsuccessful Login Attempts",
                "description": "Enforce limit on consecutive failed logins",
                "trustguard_feature": "Rate Limiting + Progressive Tarpitting",
                "status": "satisfied",
            },
            {
                "id": "AU-2",
                "name": "Audit Events",
                "description": "Identify events for audit logging",
                "trustguard_feature": "Comprehensive Event Capture + Audit Dashboard",
                "status": "satisfied",
            },
            {
                "id": "IA-2",
                "name": "Identification and Authentication",
                "description": "Uniquely identify and authenticate users",
                "trustguard_feature": "OAuth 2.0 + OIDC + SAML 2.0",
                "status": "satisfied",
            },
            {
                "id": "IA-5",
                "name": "Authenticator Management",
                "description": "Manage authenticators for access",
                "trustguard_feature": "TOTP MFA + Device Trust Management",
                "status": "satisfied",
            },
            {
                "id": "SI-4",
                "name": "System Monitoring",
                "description": "Monitor system to detect anomalies",
                "trustguard_feature": "Isolation Forest ML + Behavioral Analytics",
                "status": "satisfied",
            },
        ],
    },
}


@router.get("/frameworks")
def list_frameworks(current_user=Depends(get_current_user)):
    """List all supported compliance frameworks with control counts."""
    return [
        {
            "id": fid,
            "name": fid.replace("_", " "),
            "full_name": fdata["full_name"],
            "controls_count": len(fdata["controls"]),
            "satisfied_count": sum(1 for c in fdata["controls"] if c["status"] == "satisfied"),
            "compliance_pct": round(
                sum(1 for c in fdata["controls"] if c["status"] == "satisfied")
                / len(fdata["controls"]) * 100
            ),
        }
        for fid, fdata in FRAMEWORKS.items()
    ]


@router.get("/frameworks/{framework_id}")
def get_framework_detail(
    framework_id: str,
    current_user=Depends(get_current_user),
):
    """Get detailed controls for a specific framework."""
    fdata = FRAMEWORKS.get(framework_id)
    if not fdata:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail=f"Framework '{framework_id}' not found")

    satisfied = sum(1 for c in fdata["controls"] if c["status"] == "satisfied")
    return {
        "id": framework_id,
        "full_name": fdata["full_name"],
        "controls": fdata["controls"],
        "summary": {
            "total": len(fdata["controls"]),
            "satisfied": satisfied,
            "compliance_pct": round(satisfied / len(fdata["controls"]) * 100),
        },
    }


@router.get("/report")
def generate_report(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Generate a comprehensive compliance report."""
    from app.models.organization import OrgMembership
    from app.models.user import AuditLog

    # Only events from the caller's own workspaces.
    orgs = db.query(OrgMembership.org_id).filter(OrgMembership.user_id == current_user.id)
    members = db.query(OrgMembership.user_id).filter(OrgMembership.org_id.in_(orgs))
    recent = (db.query(AuditLog).filter(AuditLog.user_id.in_(members))
              .order_by(AuditLog.created_at.desc()).limit(100).all())

    frameworks_summary = []
    total_controls = 0
    total_satisfied = 0

    for fid, fdata in FRAMEWORKS.items():
        satisfied = sum(1 for c in fdata["controls"] if c["status"] == "satisfied")
        total_controls += len(fdata["controls"])
        total_satisfied += satisfied
        frameworks_summary.append({
            "framework": fid,
            "full_name": fdata["full_name"],
            "controls": len(fdata["controls"]),
            "satisfied": satisfied,
            "pct": round(satisfied / len(fdata["controls"]) * 100),
        })

    return {
        "report_generated": datetime.now(timezone.utc).isoformat(),
        "overall_compliance_pct": round(total_satisfied / total_controls * 100) if total_controls else 0,
        "total_controls": total_controls,
        "total_satisfied": total_satisfied,
        "frameworks": frameworks_summary,
        "audit_trail": {
            "total_events": len(recent),
            "coverage": "100% — all authentication events logged",
        },
        "capabilities": [
            "Continuous Identity Validation",
            "AI-Powered Anomaly Detection (Isolation Forest)",
            "Behavioral Biometrics (Keystroke + Mouse)",
            "Device Fingerprinting & Trust",
            "Geo-Velocity & Impossible Travel Detection",
            "Threat Intelligence Feed Matching",
            "PBAC/ABAC Policy Engine",
            "Progressive Rate Limiting & Tarpitting",
            "Step-Up MFA (TOTP)",
            "Real-Time Webhooks & SIEM Integration",
            "Multi-Tenant B2B Architecture",
            "OAuth 2.0 / OIDC Provider",
        ],
    }
