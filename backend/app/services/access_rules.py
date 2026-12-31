from app.models.access_rule import AccessRule
from app.models.organization import OrgMembership


def apply_access_rules(db, user, factors, country: str, assessment: dict) -> bool:
    """Apply the workspace rules. Returns True if a rule demands MFA."""
    rows = db.query(AccessRule, OrgMembership.role).join(
        OrgMembership, OrgMembership.org_id == AccessRule.org_id,
    ).filter(OrgMembership.user_id == user.id).all()
    need_mfa = False
    for rule, org_role in rows:
        matched = {
            "new_device": factors.new_device,
            "outside_hours": factors.unusual_time,
            "country_is": country.upper() == rule.value.upper(),
            "role_is": user.role.value == rule.value,
        }.get(rule.condition, False)
        if not matched:
            continue
        if rule.action == "require_mfa":
            need_mfa = True
        elif org_role != "owner":             # a rule can never lock out the owner
            assessment.update(decision="terminate", session_terminated=True)
            assessment["breakdown"].append({"factor": f"Access rule: {rule.name}", "penalty": 0})
    if need_mfa and assessment["decision"] == "allow":
        assessment["decision"] = "mfa"
    return need_mfa
