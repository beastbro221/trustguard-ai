# services/webauthn_service.py — FIDO2 / WebAuthn ceremonies (Phase 1).
#
# Phishing-resistant MFA: YubiKeys, Apple Touch ID / Face ID, Windows Hello.
# Wraps the `webauthn` (py_webauthn) library with lazy imports so the rest of
# the app keeps working even if the optional dependency isn't installed yet.

import base64
import json
import logging
from typing import Optional

from app.config import settings

logger = logging.getLogger("trustguard.webauthn")


class WebAuthnUnavailable(Exception):
    """Raised when the webauthn library is not installed."""
    pass


def _lib():
    try:
        import webauthn  # noqa
        return webauthn
    except ImportError as e:
        raise WebAuthnUnavailable(
            "The 'webauthn' package is required for FIDO2/WebAuthn. "
            "Install it with: pip install webauthn"
        ) from e


def is_available() -> bool:
    try:
        _lib()
        return True
    except WebAuthnUnavailable:
        return False


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


# ── Registration ──────────────────────────────────────────────────────────────

def begin_registration(user_id: int, username: str, existing_cred_ids: list) -> dict:
    """
    Generate registration (attestation) options for the client.
    Returns a tuple-like dict: {"options": <json-serializable>, "challenge": <b64url str>}.
    """
    wa = _lib()
    from webauthn.helpers.structs import (
        PublicKeyCredentialDescriptor,
        AuthenticatorSelectionCriteria,
        ResidentKeyRequirement,
        UserVerificationRequirement,
    )

    exclude = [
        PublicKeyCredentialDescriptor(id=base64.urlsafe_b64decode(_pad(cid)))
        for cid in existing_cred_ids
    ]

    options = wa.generate_registration_options(
        rp_id=settings.WEBAUTHN_RP_ID,
        rp_name=settings.WEBAUTHN_RP_NAME,
        user_id=str(user_id).encode("utf-8"),
        user_name=username,
        user_display_name=username,
        exclude_credentials=exclude,
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.PREFERRED,
            user_verification=UserVerificationRequirement.PREFERRED,
        ),
    )

    options_json = json.loads(wa.options_to_json(options))
    challenge_b64 = _b64url(options.challenge)
    return {"options": options_json, "challenge": challenge_b64}


def finish_registration(credential: dict, expected_challenge_b64: str) -> dict:
    """
    Verify the client's attestation response.
    Returns dict with credential_id (b64url), public_key (b64url), sign_count, transports.
    """
    wa = _lib()

    verification = wa.verify_registration_response(
        credential=credential,
        expected_challenge=base64.urlsafe_b64decode(_pad(expected_challenge_b64)),
        expected_rp_id=settings.WEBAUTHN_RP_ID,
        expected_origin=settings.WEBAUTHN_ORIGIN,
    )

    transports = ""
    try:
        resp = credential.get("response", {}) if isinstance(credential, dict) else {}
        transports = ",".join(resp.get("transports", []) or [])
    except Exception:
        pass

    return {
        "credential_id": _b64url(verification.credential_id),
        "public_key": _b64url(verification.credential_public_key),
        "sign_count": verification.sign_count,
        "transports": transports,
    }


# ── Authentication ────────────────────────────────────────────────────────────

def begin_authentication(cred_ids: list, require_verification: bool = False) -> dict:
    """Generate authentication (assertion) options."""
    wa = _lib()
    from webauthn.helpers.structs import PublicKeyCredentialDescriptor, UserVerificationRequirement

    allow = [
        PublicKeyCredentialDescriptor(id=base64.urlsafe_b64decode(_pad(cid)))
        for cid in cred_ids
    ]
    options = wa.generate_authentication_options(
        rp_id=settings.WEBAUTHN_RP_ID,
        allow_credentials=allow,
        user_verification=(UserVerificationRequirement.REQUIRED if require_verification
                           else UserVerificationRequirement.PREFERRED),
    )
    return {
        "options": json.loads(wa.options_to_json(options)),
        "challenge": _b64url(options.challenge),
    }


def finish_authentication(
    credential: dict,
    expected_challenge_b64: str,
    public_key_b64: str,
    current_sign_count: int,
    require_verification: bool = False,
) -> dict:
    """Verify an assertion. Returns dict with new_sign_count."""
    wa = _lib()

    verification = wa.verify_authentication_response(
        credential=credential,
        expected_challenge=base64.urlsafe_b64decode(_pad(expected_challenge_b64)),
        expected_rp_id=settings.WEBAUTHN_RP_ID,
        expected_origin=settings.WEBAUTHN_ORIGIN,
        credential_public_key=base64.urlsafe_b64decode(_pad(public_key_b64)),
        credential_current_sign_count=current_sign_count,
        require_user_verification=require_verification,
    )
    return {"new_sign_count": verification.new_sign_count}


def _pad(b64url: str) -> str:
    """Re-pad a base64url string so it can be decoded."""
    return b64url + "=" * (-len(b64url) % 4)
