// pages/billing.js — Billing & Usage Management with Stripe integration.

import React, { useState, useEffect } from "react";
import {
  getBillingPlans, getBillingUsage, getBillingInvoices,
  createCheckoutSession, createPortalSession, getSubscription,
} from "../services/api";

const PLAN_ICONS = { free: "🌱", pro: "⚡", enterprise: "🏢" };
const PLAN_COLORS = { free: "#8ba5c5", pro: "#00b4d8", enterprise: "#00e5a0" };

export default function Billing() {
  const [plans, setPlans] = useState([]);
  const [usage, setUsage] = useState(null);
  const [invoices, setInvoices] = useState([]);
  const [subscription, setSubscription] = useState(null);
  const [loading, setLoading] = useState(true);
  const [upgradeLoading, setUpgradeLoading] = useState(null);
  const [portalLoading, setPortalLoading] = useState(false);

  useEffect(() => {
    async function load() {
      try {
        const [p, u, inv, sub] = await Promise.all([
          getBillingPlans().catch(() => []),
          getBillingUsage().catch(() => null),
          getBillingInvoices().catch(() => []),
          getSubscription().catch(() => null),
        ]);
        setPlans(p); setUsage(u); setInvoices(inv); setSubscription(sub);
      } catch (_) {}
      setLoading(false);
    }
    load();
  }, []);

  // ── Stripe Checkout ───────────────────────────────────────────────────────
  async function handleUpgrade(plan) {
    const priceId = plan.stripe_price_id;
    const orgId = subscription?.org_id || usage?.org_id;

    if (!priceId) {
      alert(plan.tier === "enterprise"
        ? "Contact sales for Enterprise pricing."
        : "Stripe billing is not yet configured. Contact your administrator.");
      return;
    }
    if (!orgId) {
      alert("Create an organization first before upgrading.");
      return;
    }

    setUpgradeLoading(plan.tier);
    try {
      const result = await createCheckoutSession(orgId, priceId);
      if (result.checkout_url) {
        window.location.href = result.checkout_url;
      }
    } catch (err) {
      alert("Failed to create checkout session: " + err.message);
    } finally {
      setUpgradeLoading(null);
    }
  }

  // ── Stripe Customer Portal ────────────────────────────────────────────────
  async function handleManageSubscription() {
    const orgId = subscription?.org_id || usage?.org_id;
    if (!orgId) return;

    setPortalLoading(true);
    try {
      const result = await createPortalSession(orgId);
      if (result.portal_url) {
        window.location.href = result.portal_url;
      }
    } catch (err) {
      alert("Failed to open billing portal: " + err.message);
    } finally {
      setPortalLoading(false);
    }
  }

  if (loading) return <div className="page-loading">Loading billing data…</div>;

  const currentPlan = usage?.current_plan || "free";
  const hasStripe = usage?.stripe?.customer_id;

  return (
    <div className="billing-page">
      <div className="page-header">
        <div>
          <h1 className="page-title">Billing & Usage</h1>
          <p className="page-subtitle">Manage your subscription, track usage metrics, and view invoices.</p>
        </div>
        <div className="billing-header-actions">
          <div className="billing-badge">
            <span className="billing-badge-icon">{PLAN_ICONS[currentPlan]}</span>
            <span className="billing-badge-name" style={{ color: PLAN_COLORS[currentPlan] }}>
              {usage?.plan_name || "Free"} Plan
            </span>
          </div>
          {hasStripe && (
            <button
              className="btn btn--secondary btn--sm"
              onClick={handleManageSubscription}
              disabled={portalLoading}
            >
              {portalLoading ? <span className="spinner" /> : "⚙️"} Manage Subscription
            </button>
          )}
        </div>
      </div>

      {/* Subscription Status Banner */}
      {subscription?.subscription_status === "past_due" && (
        <div className="billing-alert billing-alert--danger">
          <span className="billing-alert-icon">⚠️</span>
          <div>
            <strong>Payment Failed</strong>
            <p>Your last payment could not be processed. Please update your payment method to avoid service interruption.</p>
          </div>
          <button className="btn btn--danger btn--sm" onClick={handleManageSubscription}>
            Update Payment →
          </button>
        </div>
      )}

      {/* Usage Overview */}
      {usage && (
        <div className="billing-usage-section">
          <h2 className="sec-section-title" style={{ margin: "0 0 20px" }}>📊 Current Usage</h2>
          <div className="billing-usage-grid">
            <UsageCard
              label="Monthly Active Users"
              current={usage.mau.current}
              limit={usage.mau.limit}
              icon="👥"
              color="#00b4d8"
            />
            <UsageCard
              label="API Calls Today"
              current={usage.api_calls.today}
              limit={usage.api_calls.limit}
              icon="⚡"
              color="#00e5a0"
            />
            <UsageCard
              label="Connected Apps"
              current={usage.apps.current}
              limit={usage.apps.limit}
              icon="🔌"
              color="#f5a623"
            />
            <UsageCard
              label="Active Webhooks"
              current={usage.webhooks.current}
              limit={usage.webhooks.limit}
              icon="🔗"
              color="#6366f1"
            />
          </div>

          {/* Storage */}
          <div className="billing-storage">
            <div className="billing-storage-item">
              <span className="billing-storage-label">Audit Log Storage</span>
              <span className="billing-storage-value">{usage.storage.audit_logs_gb} GB</span>
            </div>
            <div className="billing-storage-item">
              <span className="billing-storage-label">Telemetry Data</span>
              <span className="billing-storage-value">{usage.storage.telemetry_gb} GB</span>
            </div>
          </div>
        </div>
      )}

      {/* Stripe Integration Status */}
      {usage?.stripe && (
        <div className="sec-section">
          <div className="sec-section-header">
            <div className="sec-section-icon">💳</div>
            <div>
              <h2 className="sec-section-title">Stripe Billing</h2>
              <p className="sec-section-sub">Automated subscription management via Stripe.</p>
            </div>
            <span
              className="defense-status"
              style={{
                color: usage.stripe.status === "active" ? "#00e5a0"
                  : usage.stripe.status === "past_due" ? "#ff6b35" : "#8ba5c5"
              }}
            >
              ● {usage.stripe.status}
            </span>
          </div>
          <div className="billing-stripe-grid">
            <div className="billing-stripe-item">
              <span className="app-label">Customer ID</span>
              <code className="app-cred-code">{usage.stripe.customer_id}</code>
            </div>
            <div className="billing-stripe-item">
              <span className="app-label">Subscription ID</span>
              <code className="app-cred-code">{usage.stripe.subscription_id || "—"}</code>
            </div>
            <div className="billing-stripe-item">
              <span className="app-label">Next Invoice</span>
              <span className="app-value">{usage.stripe.next_invoice || "—"}</span>
            </div>
            <div className="billing-stripe-item">
              <span className="app-label">Amount Due</span>
              <span className="app-value" style={{ color: "#00e5a0", fontWeight: 700 }}>
                ${(usage.stripe.amount_due / 100).toFixed(2)}
              </span>
            </div>
          </div>
        </div>
      )}

      {/* Plan Comparison */}
      <div className="billing-plans-section">
        <h2 className="sec-section-title" style={{ margin: "0 0 20px" }}>🏷️ Available Plans</h2>
        <div className="billing-plans-grid">
          {plans.map(plan => {
            const isActive = plan.tier === currentPlan;
            const color = PLAN_COLORS[plan.tier] || "#8ba5c5";
            const isUpgrade = plan.price_monthly > (plans.find(p => p.tier === currentPlan)?.price_monthly || 0);
            return (
              <div
                className={`billing-plan-card ${isActive ? "billing-plan--active" : ""}`}
                key={plan.tier}
                style={{ borderColor: isActive ? color : undefined }}
              >
                {isActive && <div className="billing-plan-current">CURRENT PLAN</div>}
                <div className="billing-plan-icon">{PLAN_ICONS[plan.tier]}</div>
                <h3 className="billing-plan-name" style={{ color }}>{plan.name}</h3>
                <div className="billing-plan-price">
                  <span className="billing-price-amount">${plan.price_monthly}</span>
                  <span className="billing-price-period">/month</span>
                </div>
                <div className="billing-plan-limits">
                  <div className="billing-limit-row">
                    <span>MAU Limit</span>
                    <span>{plan.mau_limit === -1 ? "Unlimited" : plan.mau_limit.toLocaleString()}</span>
                  </div>
                  <div className="billing-limit-row">
                    <span>Daily API Calls</span>
                    <span>{plan.api_daily_limit === -1 ? "Unlimited" : plan.api_daily_limit.toLocaleString()}</span>
                  </div>
                  <div className="billing-limit-row">
                    <span>Applications</span>
                    <span>{plan.apps_limit === -1 ? "Unlimited" : plan.apps_limit}</span>
                  </div>
                  <div className="billing-limit-row">
                    <span>Webhooks</span>
                    <span>{plan.webhooks_limit === -1 ? "Unlimited" : plan.webhooks_limit}</span>
                  </div>
                </div>
                <div className="billing-plan-features">
                  {plan.features.map(f => (
                    <span className="plan-feat-pill" key={f}>✓ {f.replace(/_/g, " ")}</span>
                  ))}
                </div>
                {!isActive && (
                  <button
                    className={`btn ${isUpgrade ? "btn--primary" : "btn--secondary"} btn--full`}
                    style={{ marginTop: 16 }}
                    onClick={() => handleUpgrade(plan)}
                    disabled={upgradeLoading === plan.tier}
                  >
                    {upgradeLoading === plan.tier
                      ? <><span className="spinner" /> Processing…</>
                      : `${isUpgrade ? "Upgrade" : "Downgrade"} →`
                    }
                  </button>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Invoices */}
      {invoices.length > 0 && (
        <div className="sec-section">
          <h2 className="sec-section-title" style={{ margin: "0 0 16px" }}>📄 Recent Invoices</h2>
          <div className="billing-invoices">
            {invoices.map(inv => (
              <div className="billing-invoice-row" key={inv.id}>
                <div className="billing-invoice-info">
                  <span className="billing-invoice-id">{inv.id}</span>
                  <span className="billing-invoice-date">{inv.date}</span>
                </div>
                <span className="billing-invoice-plan">{inv.plan}</span>
                <span className="billing-invoice-amount">${(inv.amount / 100).toFixed(2)}</span>
                <span className={`billing-invoice-status billing-invoice--${inv.status}`}>
                  {inv.status === "paid" ? "✓ Paid" : "○ Pending"}
                </span>
                {inv.pdf_url && inv.pdf_url !== "#" && (
                  <a href={inv.pdf_url} target="_blank" rel="noopener noreferrer" className="btn btn--ghost btn--sm">
                    PDF ↗
                  </a>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ── Usage Card Component ─────────────────────────────────────────────────────

function UsageCard({ label, current, limit, icon, color }) {
  const isUnlimited = limit === -1;
  const pct = isUnlimited ? 0 : Math.min(100, (current / limit) * 100);
  const isWarning = !isUnlimited && pct >= 80;
  const barColor = isWarning ? "#ff6b35" : color;

  return (
    <div className="billing-usage-card">
      <div className="billing-usage-header">
        <span className="billing-usage-icon">{icon}</span>
        <span className="billing-usage-label">{label}</span>
      </div>
      <div className="billing-usage-value" style={{ color }}>{current.toLocaleString()}</div>
      <div className="billing-usage-limit">
        {isUnlimited ? "Unlimited" : `of ${limit.toLocaleString()}`}
      </div>
      {!isUnlimited && (
        <div className="billing-usage-bar">
          <div
            className="billing-usage-fill"
            style={{ width: `${pct}%`, background: barColor }}
          />
        </div>
      )}
      {isUnlimited && (
        <div className="billing-usage-bar">
          <div className="billing-usage-fill billing-usage-fill--unlimited" />
        </div>
      )}
    </div>
  );
}
