// mvp/admin/Billing.js — Usage metrics + Stripe customer portal link.

import React, { useEffect, useState } from "react";
import { getBillingUsage, createPortalSession } from "../../services/api";

function Bar({ label, current, limit }) {
  const unlimited = limit === -1 || limit == null;
  const pct = unlimited ? 0 : Math.min(100, Math.round((current / limit) * 100));
  const warn = pct >= 80;
  return (
    <div className="usage-row">
      <div className="u-head">
        <span>{label}</span>
        <span>{current}{unlimited ? "" : ` / ${limit}`} {unlimited ? "(unlimited)" : `(${pct}%)`}</span>
      </div>
      {!unlimited && <div className={`progress ${warn ? "warn" : ""}`}><div style={{ width: `${pct}%` }} /></div>}
    </div>
  );
}

export default function Billing({ orgId }) {
  const [usage, setUsage]   = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError]   = useState("");
  const [busy, setBusy]     = useState(false);

  useEffect(() => {
    getBillingUsage()
      .then(setUsage)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  async function openPortal() {
    setBusy(true); setError("");
    try {
      const { portal_url } = await createPortalSession(orgId);
      if (portal_url) window.location.href = portal_url;
    } catch (e) {
      setError(e.message || "Stripe portal unavailable. Configure billing first.");
    } finally { setBusy(false); }
  }

  if (loading) return <div className="mvp-loading">Loading usage…</div>;

  return (
    <div>
      <div className="admin-toolbar">
        <div><h3 style={{ margin: 0 }}>Billing & Usage</h3>
          <p className="mvp-sub" style={{ margin: "4px 0 0" }}>
            Plan: <strong style={{ color: "var(--text)" }}>{usage?.plan_name || "Free"}</strong>
          </p></div>
        <button className="admin-btn" disabled={busy} onClick={openPortal}>
          {busy ? "Opening…" : "Manage Subscription →"}
        </button>
      </div>

      {error && <div className="mvp-error">{error}</div>}

      <div className="mvp-card">
        <h3>Current Usage</h3>
        {usage && (
          <>
            <Bar label="Monthly Active Users" current={usage.mau?.current ?? 0} limit={usage.mau?.limit ?? 100} />
            <Bar label="API Calls (today)" current={usage.api_calls?.today ?? 0} limit={usage.api_calls?.limit ?? 1000} />
            <Bar label="Applications" current={usage.apps?.current ?? 0} limit={usage.apps?.limit ?? 2} />
            <Bar label="Webhooks" current={usage.webhooks?.current ?? 0} limit={usage.webhooks?.limit ?? 1} />
          </>
        )}
      </div>

      <p className="mvp-sub" style={{ marginTop: 16 }}>
        The "Manage Subscription" button opens the Stripe-hosted Customer Portal to upgrade,
        cancel, or update your card. (Requires Stripe keys configured on the backend.)
      </p>
    </div>
  );
}
