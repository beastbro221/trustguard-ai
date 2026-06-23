// mvp/superadmin/SuperAdminPortal.js — Platform owner console.
//
// NEVER shown to customers. Global platform visibility: metrics, tenant
// management (suspend / reactivate / impersonate), and the platform user directory.

import React, { useEffect, useState } from "react";
import {
  saMetrics, saOrgs, saUsers, saSuspend, saReactivate, saImpersonate, saForceLogout,
  saTenantDetail, saGetSettings, saUpdateSettings, saLeads,
} from "../../services/api";

const TABS = [
  { id: "dashboard", label: "Global Dashboard" },
  { id: "tenants", label: "Tenants" },
  { id: "users", label: "Platform Users" },
  { id: "leads", label: "Sales Leads" },
  { id: "settings", label: "Platform Settings" },
];

function Dashboard() {
  const [m, setM] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => { saMetrics().then(setM).catch(e => setError(e.message)); }, []);
  if (error) return <div className="mvp-error">{error}</div>;
  if (!m) return <div className="mvp-loading">Loading platform metrics…</div>;
  return (
    <div>
      <h3 className="wiz-step-label">Platform</h3>
      <div className="mvp-grid" style={{ gridTemplateColumns: "repeat(4,1fr)", marginBottom: 16 }}>
        <div className="mvp-card"><h3>Organizations</h3><div className="gauge-score">{m.organizations.total}</div></div>
        <div className="mvp-card"><h3>Active</h3><div className="gauge-score" style={{ color: "#00e5a0" }}>{m.organizations.active}</div></div>
        <div className="mvp-card"><h3>Suspended</h3><div className="gauge-score" style={{ color: m.organizations.suspended ? "#ff2d55" : "#00e5a0" }}>{m.organizations.suspended}</div></div>
        <div className="mvp-card"><h3>Users</h3><div className="gauge-score" style={{ color: "#00b4d8" }}>{m.users.total}</div></div>
      </div>
      <div className="mvp-grid" style={{ gridTemplateColumns: "repeat(3,1fr)" }}>
        <div className="mvp-card"><h3>Active Sessions</h3><div className="gauge-score" style={{ color: "#9b8cff" }}>{m.users.active_sessions}</div></div>
        <div className="mvp-card"><h3>Paying Subscriptions</h3><div className="gauge-score" style={{ color: "#00e5a0" }}>{m.subscriptions.active_paying}</div></div>
        <div className="mvp-card"><h3>Estimated MRR</h3><div className="gauge-score" style={{ color: "#00e5a0" }}>${m.subscriptions.estimated_mrr_usd}</div></div>
      </div>
      <div className="mvp-card" style={{ marginTop: 16 }}>
        <h3>Plan Distribution</h3>
        {Object.entries(m.organizations.by_tier || {}).map(([t, n]) => (
          <div className="kv" key={t}><span>{t}</span><span>{n}</span></div>
        ))}
      </div>
    </div>
  );
}

function Tenants() {
  const [orgs, setOrgs] = useState([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [detail, setDetail] = useState(null);
  function load() { saOrgs().then(setOrgs).catch(e => setError(e.message)); }
  useEffect(() => { load(); }, []);

  async function view(o) {
    try { setDetail(await saTenantDetail(o.id)); } catch (e) { setError(e.message); }
  }

  async function suspend(o) {
    const reason = window.prompt(`Suspend ${o.name}? Reason:`, "Policy violation");
    if (reason === null) return;
    try { await saSuspend(o.id, reason); setNotice(`${o.name} suspended.`); load(); } catch (e) { setError(e.message); }
  }
  async function reactivate(o) { try { await saReactivate(o.id); setNotice(`${o.name} reactivated.`); load(); } catch (e) { setError(e.message); } }
  async function impersonate(o) {
    try { const r = await saImpersonate(o.id); setNotice(`Impersonation token for ${o.name} issued (15 min, audited): ${r.impersonating}`); }
    catch (e) { setError(e.message); }
  }

  return (
    <div>
      {error && <div className="mvp-error">{error}</div>}
      {notice && <div className="notice-ok">{notice}</div>}
      {detail && (
        <div className="mvp-card" style={{ marginBottom: 16, borderColor: "rgba(0,229,160,0.3)" }}>
          <div className="admin-toolbar">
            <h3 style={{ margin: 0 }}>{detail.name} — Tenant Detail</h3>
            <button className="admin-btn admin-btn--ghost admin-btn--sm" onClick={() => setDetail(null)}>Close</button>
          </div>
          <div className="mvp-grid" style={{ gridTemplateColumns: "1fr 1fr" }}>
            <div>
              <div className="kv"><span>Domain</span><span>{detail.domain || "—"} {detail.domain_verified ? "✓" : ""}</span></div>
              <div className="kv"><span>Plan</span><span>{detail.plan_tier}</span></div>
              <div className="kv"><span>Subscription</span><span>{detail.subscription_status}</span></div>
              <div className="kv"><span>Owner</span><span>{detail.owner?.email || "—"}</span></div>
            </div>
            <div>
              <div className="kv"><span>Members</span><span>{detail.usage.members}</span></div>
              <div className="kv"><span>Sessions</span><span>{detail.usage.sessions}</span></div>
              <div className="kv"><span>Incidents</span><span>{detail.usage.incidents}</span></div>
              <div className="kv"><span>Suspended</span><span>{detail.is_suspended ? "Yes" : "No"}</span></div>
            </div>
          </div>
        </div>
      )}
      <div className="mvp-card">
        <h3>All Tenants</h3>
        {orgs.length === 0 ? <div className="mvp-empty">No tenants.</div> : (
          <table className="mvp-table">
            <thead><tr><th>Organization</th><th>Plan</th><th>Status</th><th>Members</th><th>Owner</th><th>Actions</th></tr></thead>
            <tbody>
              {orgs.map(o => (
                <tr key={o.id}>
                  <td>{o.name}<div className="mono" style={{ color: "#4d6480", fontSize: "0.72rem" }}>{o.slug}</div></td>
                  <td><span className="risk-tag">{o.plan_tier}</span></td>
                  <td>{o.is_suspended ? <span className="sev sev-high">suspended</span> : <span className="sev sev-low">{o.subscription_status}</span>}</td>
                  <td>{o.members}</td>
                  <td className="mono">{o.owner_email || "—"}</td>
                  <td style={{ whiteSpace: "nowrap" }}>
                    <button className="admin-btn admin-btn--ghost admin-btn--sm" onClick={() => view(o)}>View</button>{" "}
                    {o.is_suspended
                      ? <button className="admin-btn admin-btn--ghost admin-btn--sm" onClick={() => reactivate(o)}>Reactivate</button>
                      : <button className="admin-btn admin-btn--danger admin-btn--sm" onClick={() => suspend(o)}>Suspend</button>}{" "}
                    <button className="admin-btn admin-btn--ghost admin-btn--sm" onClick={() => impersonate(o)}>Impersonate</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

function Leads() {
  const [leads, setLeads] = useState([]);
  const [error, setError] = useState("");
  useEffect(() => { saLeads().then(setLeads).catch(e => setError(e.message)); }, []);
  return (
    <div>
      {error && <div className="mvp-error">{error}</div>}
      <div className="mvp-card">
        <h3>Contact Sales Leads</h3>
        {leads.length === 0 ? <div className="mvp-empty">No leads yet.</div> : (
          <table className="mvp-table">
            <thead><tr><th>Name</th><th>Email</th><th>Company</th><th>Message</th><th>Status</th></tr></thead>
            <tbody>
              {leads.map(l => (
                <tr key={l.id}><td>{l.name}</td><td className="mono">{l.email}</td><td>{l.company || "—"}</td><td>{l.message || "—"}</td><td><span className="risk-tag">{l.status}</span></td></tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

function Settings() {
  const [s, setS] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  useEffect(() => { saGetSettings().then(setS).catch(e => setError(e.message)); }, []);
  async function save() {
    setError(""); setNotice("");
    try { await saUpdateSettings(s); setNotice("Platform settings saved."); } catch (e) { setError(e.message); }
  }
  if (!s) return <div className="mvp-loading">Loading…</div>;
  return (
    <div>
      {error && <div className="mvp-error">{error}</div>}
      {notice && <div className="notice-ok">{notice}</div>}
      <div className="mvp-card">
        <h3>Platform Settings</h3>
        <div className="fld"><label>Platform name</label>
          <input className="input-inline" style={{ width: "100%" }} value={s.platform_name || ""} onChange={e => setS({ ...s, platform_name: e.target.value })} /></div>
        <div className="fld"><label>Support email</label>
          <input className="input-inline" style={{ width: "100%" }} value={s.support_email || ""} onChange={e => setS({ ...s, support_email: e.target.value })} /></div>
        <div className="toggle-row">
          <div><div className="t-label">Allow new signups</div></div>
          <label className="switch"><input type="checkbox" checked={!!s.allow_signups} onChange={e => setS({ ...s, allow_signups: e.target.checked })} /><span className="slider" /></label>
        </div>
        <div className="toggle-row">
          <div><div className="t-label">Maintenance mode</div><div className="t-desc">Blocks tenant traffic platform-wide.</div></div>
          <label className="switch"><input type="checkbox" checked={!!s.maintenance_mode} onChange={e => setS({ ...s, maintenance_mode: e.target.checked })} /><span className="slider" /></label>
        </div>
        <div className="fld" style={{ marginTop: 12 }}><label>Announcement banner</label>
          <input className="input-inline" style={{ width: "100%" }} value={s.announcement || ""} onChange={e => setS({ ...s, announcement: e.target.value })} placeholder="Shown to all tenants" /></div>
        <button className="admin-btn" onClick={save}>Save Settings</button>
      </div>
    </div>
  );
}

function Users() {
  const [users, setUsers] = useState([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  function load() { saUsers().then(setUsers).catch(e => setError(e.message)); }
  useEffect(() => { load(); }, []);

  async function forceLogout(u) {
    try { await saForceLogout(u.id); setNotice(`Revoked ${u.username}'s sessions.`); } catch (e) { setError(e.message); }
  }

  return (
    <div>
      {error && <div className="mvp-error">{error}</div>}
      {notice && <div className="notice-ok">{notice}</div>}
      <div className="mvp-card">
        <h3>Platform User Directory</h3>
        {users.length === 0 ? <div className="mvp-empty">No users.</div> : (
          <table className="mvp-table">
            <thead><tr><th>User</th><th>Email</th><th>Role</th><th>Org</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
              {users.map(u => (
                <tr key={u.id}>
                  <td>{u.username}{u.is_superadmin && <span className="sev sev-low" style={{ marginLeft: 6 }}>super</span>}</td>
                  <td className="mono">{u.email}</td>
                  <td><span className="risk-tag">{u.role}</span></td>
                  <td>{u.org || "—"}</td>
                  <td>{u.is_quarantined ? <span className="sev sev-high">quarantined</span> : u.is_active ? <span className="sev sev-low">active</span> : <span className="sev sev-medium">disabled</span>}</td>
                  <td><button className="admin-btn admin-btn--danger admin-btn--sm" onClick={() => forceLogout(u)}>Force Logout</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

export default function SuperAdminPortal() {
  const [tab, setTab] = useState("dashboard");
  return (
    <div className="mvp-page">
      <h1 className="mvp-h1">Platform Operations</h1>
      <p className="mvp-sub">Super Admin · global visibility across all tenants. Not visible to customers.</p>
      <div className="admin-tabs">
        {TABS.map(t => <button key={t.id} className={tab === t.id ? "active" : ""} onClick={() => setTab(t.id)}>{t.label}</button>)}
      </div>
      {tab === "dashboard" && <Dashboard />}
      {tab === "tenants" && <Tenants />}
      {tab === "users" && <Users />}
      {tab === "leads" && <Leads />}
      {tab === "settings" && <Settings />}
    </div>
  );
}
