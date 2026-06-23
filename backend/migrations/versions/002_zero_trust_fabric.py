"""Phase 1/3/5/6 additions — consent tracking, superadmin, token revocation,
password reset, kill switch, multi-provider billing, MFA backup codes, WebAuthn.

Revision ID: 002_zero_trust_fabric
Revises: 001_initial
Create Date: 2026-06-22
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "002_zero_trust_fabric"
down_revision: Union[str, None] = "001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column(table: str, column: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return column in {c["name"] for c in insp.get_columns(table)}


def _has_table(table: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return insp.has_table(table)


def _add(table: str, column: sa.Column):
    if not _has_column(table, column.name):
        op.add_column(table, column)


def upgrade() -> None:
    # ── users: superadmin, password reset, token revocation, consent ─────────
    _add("users", sa.Column("is_superadmin", sa.Boolean(), server_default=sa.false()))
    _add("users", sa.Column("password_reset_token", sa.String(256), nullable=True))
    _add("users", sa.Column("password_reset_expires", sa.DateTime(timezone=True), nullable=True))
    _add("users", sa.Column("tokens_valid_after", sa.DateTime(timezone=True), nullable=True))
    _add("users", sa.Column("tos_accepted_at", sa.DateTime(timezone=True), nullable=True))
    _add("users", sa.Column("tos_accepted_ip", sa.String(64), nullable=True))

    # ── organizations: kill switch + razorpay + billing provider ─────────────
    _add("organizations", sa.Column("billing_provider", sa.String(20), server_default="stripe"))
    _add("organizations", sa.Column("razorpay_customer_id", sa.String(100), nullable=True))
    _add("organizations", sa.Column("razorpay_subscription_id", sa.String(100), nullable=True))
    _add("organizations", sa.Column("is_suspended", sa.Boolean(), server_default=sa.false()))
    _add("organizations", sa.Column("suspended_reason", sa.String(255), nullable=True))
    _add("organizations", sa.Column("suspended_at", sa.DateTime(), nullable=True))

    # ── mfa_backup_codes ─────────────────────────────────────────────────────
    if not _has_table("mfa_backup_codes"):
        op.create_table(
            "mfa_backup_codes",
            sa.Column("id", sa.Integer(), primary_key=True, index=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False, index=True),
            sa.Column("code_hash", sa.String(128), nullable=False),
            sa.Column("is_used", sa.Boolean(), server_default=sa.false()),
            sa.Column("used_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )

    # ── webauthn_credentials ─────────────────────────────────────────────────
    if not _has_table("webauthn_credentials"):
        op.create_table(
            "webauthn_credentials",
            sa.Column("id", sa.Integer(), primary_key=True, index=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False, index=True),
            sa.Column("credential_id", sa.String(512), nullable=False, unique=True, index=True),
            sa.Column("public_key", sa.Text(), nullable=False),
            sa.Column("sign_count", sa.Integer(), server_default="0"),
            sa.Column("device_label", sa.String(120), server_default="Security Key"),
            sa.Column("transports", sa.String(120), nullable=True),
            sa.Column("aaguid", sa.String(64), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.Column("last_used", sa.DateTime(), nullable=True),
        )

    # ── webauthn_challenges ──────────────────────────────────────────────────
    if not _has_table("webauthn_challenges"):
        op.create_table(
            "webauthn_challenges",
            sa.Column("id", sa.Integer(), primary_key=True, index=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False, index=True),
            sa.Column("challenge", sa.String(256), nullable=False),
            sa.Column("purpose", sa.String(20), server_default="register"),
            sa.Column("expires_at", sa.DateTime(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )


def downgrade() -> None:
    for t in ("webauthn_challenges", "webauthn_credentials", "mfa_backup_codes"):
        if _has_table(t):
            op.drop_table(t)

    for col in ("suspended_at", "suspended_reason", "is_suspended",
                "razorpay_subscription_id", "razorpay_customer_id", "billing_provider"):
        if _has_column("organizations", col):
            op.drop_column("organizations", col)

    for col in ("tos_accepted_ip", "tos_accepted_at", "tokens_valid_after",
                "password_reset_expires", "password_reset_token", "is_superadmin"):
        if _has_column("users", col):
            op.drop_column("users", col)
