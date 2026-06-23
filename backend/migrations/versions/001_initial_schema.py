"""Initial schema — all existing tables plus Phase 1-2 columns.

Revision ID: 001_initial
Revises: None
Create Date: 2026-06-18
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── users ─────────────────────────────────────────────────────────────────
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("username", sa.String(64), unique=True, index=True, nullable=False),
        sa.Column("email", sa.String(128), unique=True, index=True, nullable=False),
        sa.Column("hashed_password", sa.String(256), nullable=False),
        sa.Column("role", sa.Enum("admin", "analyst", "user", name="userrole"), default="user", nullable=False),
        sa.Column("is_active", sa.Boolean(), default=True),
        sa.Column("failed_attempts", sa.Integer(), default=0),
        sa.Column("last_ip", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("last_login", sa.DateTime(timezone=True), nullable=True),
        # Phase 2: email verification
        sa.Column("email_verified", sa.Boolean(), default=False),
        sa.Column("email_verify_token", sa.String(256), nullable=True),
        sa.Column("email_verify_expires", sa.DateTime(timezone=True), nullable=True),
    )

    # ── active_sessions ───────────────────────────────────────────────────────
    op.create_table(
        "active_sessions",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("token_jti", sa.String(128), unique=True, index=True),
        sa.Column("trust_score", sa.Float(), default=100.0),
        sa.Column("risk_level", sa.String(16), default="Low"),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("is_active", sa.Boolean(), default=True),
        sa.Column("anomaly_count", sa.Integer(), default=0),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── audit_logs ────────────────────────────────────────────────────────────
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("event_type", sa.String(64), nullable=False, index=True),
        sa.Column("severity", sa.String(16), default="info"),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("event_metadata", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── organizations ─────────────────────────────────────────────────────────
    op.create_table(
        "organizations",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("slug", sa.String(100), nullable=False, unique=True, index=True),
        sa.Column("plan_tier", sa.String(30), default="free"),
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("mau_limit", sa.Integer(), default=100),
        sa.Column("api_limit", sa.Integer(), default=1000),
        sa.Column("is_active", sa.Boolean(), default=True),
        sa.Column("created_at", sa.DateTime()),
        # Phase 1: Stripe billing columns
        sa.Column("stripe_customer_id", sa.String(100), nullable=True, unique=True, index=True),
        sa.Column("stripe_subscription_id", sa.String(100), nullable=True),
        sa.Column("subscription_status", sa.String(30), default="inactive"),
        sa.Column("current_period_end", sa.DateTime(), nullable=True),
    )

    # ── org_memberships ───────────────────────────────────────────────────────
    op.create_table(
        "org_memberships",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False, index=True),
        sa.Column("org_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=False, index=True),
        sa.Column("role", sa.String(30), default="member"),
        sa.Column("joined_at", sa.DateTime()),
    )

    # ── org_usage_logs ────────────────────────────────────────────────────────
    op.create_table(
        "org_usage_logs",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("org_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=False, index=True),
        sa.Column("date", sa.String(10), nullable=False),
        sa.Column("api_calls", sa.Integer(), default=0),
        sa.Column("auth_events", sa.Integer(), default=0),
        sa.Column("unique_users", sa.Integer(), default=0),
    )

    # ── oauth_apps ────────────────────────────────────────────────────────────
    op.create_table(
        "oauth_apps",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("client_id", sa.String(64), unique=True, index=True, nullable=False),
        sa.Column("client_secret", sa.String(128), nullable=False),
        sa.Column("redirect_uris", sa.Text(), nullable=False),
        sa.Column("scopes", sa.String(500), default="openid profile email"),
        sa.Column("app_type", sa.String(30), default="web"),
        sa.Column("status", sa.String(20), default="pending"),
        sa.Column("is_active", sa.Boolean(), default=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── oauth_authorization_codes ─────────────────────────────────────────────
    op.create_table(
        "oauth_authorization_codes",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("code", sa.String(128), unique=True, index=True, nullable=False),
        sa.Column("client_id", sa.String(64), nullable=False, index=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("redirect_uri", sa.String(500), nullable=False),
        sa.Column("scopes", sa.String(500)),
        sa.Column("code_challenge", sa.String(256), nullable=True),
        sa.Column("code_challenge_method", sa.String(10), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used", sa.Boolean(), default=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── oauth_tokens ──────────────────────────────────────────────────────────
    op.create_table(
        "oauth_tokens",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("access_token", sa.String(256), unique=True, index=True, nullable=False),
        sa.Column("refresh_token", sa.String(256), unique=True, nullable=True),
        sa.Column("token_type", sa.String(20), default="Bearer"),
        sa.Column("client_id", sa.String(64), nullable=False, index=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("scopes", sa.String(500)),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked", sa.Boolean(), default=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── devices ───────────────────────────────────────────────────────────────
    op.create_table(
        "devices",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False, index=True),
        sa.Column("fingerprint", sa.String(256), nullable=False, index=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("platform", sa.String(64), nullable=True),
        sa.Column("browser", sa.String(64), nullable=True),
        sa.Column("is_trusted", sa.Boolean(), default=False),
        sa.Column("first_seen", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("last_seen", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── mfa_enrollments ───────────────────────────────────────────────────────
    op.create_table(
        "mfa_enrollments",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), unique=True, nullable=False),
        sa.Column("secret", sa.String(64), nullable=False),
        sa.Column("is_verified", sa.Boolean(), default=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── webhook_endpoints ─────────────────────────────────────────────────────
    op.create_table(
        "webhook_endpoints",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("org_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=True, index=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("url", sa.String(500), nullable=False),
        sa.Column("secret", sa.String(128), nullable=False),
        sa.Column("event_types", sa.Text()),
        sa.Column("is_active", sa.Boolean(), default=True),
        sa.Column("created_at", sa.DateTime()),
        sa.Column("last_triggered", sa.DateTime(), nullable=True),
        sa.Column("failure_count", sa.Integer(), default=0),
    )

    # ── tenant_branding (Phase 2) ─────────────────────────────────────────────
    op.create_table(
        "tenant_branding",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("org_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), unique=True, nullable=False, index=True),
        sa.Column("primary_color", sa.String(20), default="#00b4d8"),
        sa.Column("accent_color", sa.String(20), default="#00e5a0"),
        sa.Column("background_color", sa.String(20), default="#080e1a"),
        sa.Column("text_color", sa.String(20), default="#e8f4ff"),
        sa.Column("logo_url", sa.String(500), default=""),
        sa.Column("company_name", sa.String(200), default="TrustGuard AI"),
        sa.Column("login_title", sa.String(200)),
        sa.Column("login_subtitle", sa.String(300)),
        sa.Column("custom_domain", sa.String(200), default=""),
        sa.Column("custom_css", sa.Text(), default=""),
        sa.Column("theme", sa.String(20), default="dark"),
        sa.Column("show_powered_by", sa.Boolean(), default=True),
        sa.Column("created_at", sa.DateTime()),
        sa.Column("updated_at", sa.DateTime()),
    )


def downgrade() -> None:
    op.drop_table("tenant_branding")
    op.drop_table("webhook_endpoints")
    op.drop_table("mfa_enrollments")
    op.drop_table("devices")
    op.drop_table("oauth_tokens")
    op.drop_table("oauth_authorization_codes")
    op.drop_table("oauth_apps")
    op.drop_table("org_usage_logs")
    op.drop_table("org_memberships")
    op.drop_table("organizations")
    op.drop_table("audit_logs")
    op.drop_table("active_sessions")
    op.drop_table("users")
    sa.Enum(name="userrole").drop(op.get_bind())
