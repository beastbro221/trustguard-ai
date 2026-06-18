// pages/organization.js — Multi-tenant Organization management.

import React, { useState, useEffect, useCallback } from "react";
import { listOrgs, createOrg, getOrg, getOrgMembers, inviteOrgMember } from "../services/api";

export default function Organization() {
  const [orgs, setOrgs] = useState([]);
  const [selected, setSelected] = useState(null);
  const [detail, setDetail] = useState(null);
  const [members, setMembers] = useState([]);
  const [showCreate, setShowCreate] = useState(false);
  const [name, setName] = useState("");
  const [invUser, setInvUser] = useState("");
  const [invRole, setInvRole] = useState("member");
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");

  const load = useCallback(async () => {
    try { setOrgs(await listOrgs()); } catch (_) {}
    setLoading(false);
  }, []);

  useEffect(() => { load(); }, [load]);

  async function handleCreate(e) {
    e.preventDefault();
    try {
      await createOrg({ name });
      setName(""); setShowCreate(false); setMsg("Organization created!");
      load();
    } catch (e) { setMsg(e.message); }
  }

  async function selectOrg(org) {
    setSelected(org);
    try {
      const [d, m] = await Promise.all([getOrg(org.id), getOrgMembers(org.id)]);
      setDetail(d); setMembers(m);
    } catch (_) {}
  }

  async function handleInvite(e) {
    e.preventDefault();
    try {
      await inviteOrgMember(selected.id, invUser, invRole);
      setInvUser(""); setMsg("Member invited!");
      setMembers(await getOrgMembers(selected.id));
    } catch (e) { setMsg(e.message); }
  }

  if (selected && detail) {
    const plan = detail.plan || {};
    const mau = detail.mau_status || {};
    return (
      <div className="org-page">
        <button className="app-back-btn" onClick={() => { setSelected(null); setDetail(null); }}>← Back to Organizations</button>
        <div className="org-detail-header">
          <div className="org-detail-icon">{detail.name[0].toUpperCase()}</div>
          <div>
            <h1 className="org-detail-name">{detail.name}</h1>
            <span className="org-slug">/{detail.slug}</span>
          </div>
          <span className="org-plan-badge">{(detail.plan_tier || "free").toUpperCase()}</span>
        </div>

        {/* Usage Stats */}
        <div className="org-stats-grid">
          {[
            { label: "Members", value: detail.member_count, icon: "👥", color: "#00b4d8" },
            { label: "MAU", value: mau.mau_current ?? 0, icon: "📊", color: mau.is_exceeded ? "#ff2d55" : "#00e5a0" },
            { label: "MAU Limit", value: mau.mau_limit === -1 ? "∞" : mau.mau_limit, icon: "📈", color: "#f5a623" },
            { label: "API Today", value: detail.usage?.api_calls_today ?? 0, icon: "⚡", color: "#00b4d8" },
          ].map(s => (
            <div className="org-stat-card" key={s.label}>
              <div className="org-stat-icon">{s.icon}</div>
              <div className="org-stat-value" style={{ color: s.color }}>{s.value}</div>
              <div className="org-stat-label">{s.label}</div>
            </div>
          ))}
        </div>

        {/* Plan Info */}
        <div className="sec-section">
          <h3 className="sec-section-title" style={{ margin: 0 }}>Plan: {plan.name || detail.plan_tier}</h3>
          <div className="plan-features">
            {(plan.features || []).map(f => (
              <span className="plan-feat-pill" key={f}>✓ {f.replace(/_/g, " ")}</span>
            ))}
          </div>
          {plan.price_monthly > 0 && (
            <div className="plan-price">${plan.price_monthly}/mo</div>
          )}
        </div>

        {/* Members */}
        <div className="sec-section">
          <div className="sec-section-header" style={{ marginBottom: 16 }}>
            <h3 className="sec-section-title" style={{ margin: 0 }}>Members</h3>
          </div>
          <div className="members-list">
            {members.map(m => (
              <div className="member-row" key={m.user_id}>
                <div className="member-avatar">{m.username[0].toUpperCase()}</div>
                <div className="member-info">
                  <span className="member-name">{m.username}</span>
                  <span className="member-email">{m.email}</span>
                </div>
                <span className={`member-role role-${m.role}`}>{m.role.toUpperCase()}</span>
              </div>
            ))}
          </div>

          {/* Invite */}
          <form onSubmit={handleInvite} className="invite-form">
            <input className="field-input" value={invUser} onChange={e => setInvUser(e.target.value)}
              placeholder="Username to invite" required style={{ flex: 1 }} />
            <select className="field-input" value={invRole} onChange={e => setInvRole(e.target.value)} style={{ width: 120 }}>
              <option value="member">Member</option>
              <option value="admin">Admin</option>
            </select>
            <button className="btn btn--primary" type="submit">Invite</button>
          </form>
        </div>

        {msg && <div className="sec-msg sec-msg--ok">{msg}</div>}
      </div>
    );
  }

  return (
    <div className="org-page">
      <div className="page-header">
        <div>
          <h1 className="page-title">Organizations</h1>
          <p className="page-subtitle">Manage your B2B organizations, members, and billing.</p>
        </div>
        <button className="btn btn--primary" onClick={() => setShowCreate(true)}>+ Create Organization</button>
      </div>

      {showCreate && (
        <div className="modal-overlay" onClick={() => setShowCreate(false)}>
          <div className="modal-card" onClick={e => e.stopPropagation()}>
            <div className="modal-header"><h2 className="modal-title">New Organization</h2><button className="modal-close" onClick={() => setShowCreate(false)}>✕</button></div>
            <form onSubmit={handleCreate} className="modal-form">
              <div className="field-group">
                <label className="field-label">Organization Name</label>
                <input className="field-input" value={name} onChange={e => setName(e.target.value)} placeholder="Acme Corp" required />
              </div>
              <div className="modal-footer">
                <button type="button" className="btn btn--ghost" onClick={() => setShowCreate(false)}>Cancel</button>
                <button type="submit" className="btn btn--primary">Create →</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {loading && <div className="page-loading">Loading…</div>}
      {!loading && orgs.length === 0 && (
        <div className="apps-empty">
          <div className="apps-empty-icon">🏢</div>
          <h2 className="apps-empty-title">No organizations yet</h2>
          <p className="apps-empty-sub">Create your first organization to manage teams and billing.</p>
          <button className="btn btn--primary" onClick={() => setShowCreate(true)}>Create Organization →</button>
        </div>
      )}

      <div className="apps-grid">
        {orgs.map(org => (
          <div className="app-card" key={org.id} onClick={() => selectOrg(org)}>
            <div className="app-card-header">
              <div className="app-card-icon" style={{ background: "linear-gradient(135deg, #6366f1, #00b4d8)" }}>{org.name[0].toUpperCase()}</div>
              <div className="app-card-meta">
                <h3 className="app-card-name">{org.name}</h3>
                <span className="org-plan-badge">{(org.plan_tier || "free").toUpperCase()}</span>
              </div>
            </div>
            <div className="app-card-client-id">
              <span className="app-label">Your Role</span>
              <span className={`member-role role-${org.role}`}>{(org.role || "member").toUpperCase()}</span>
            </div>
            <div className="app-card-footer">
              <span className="app-created">{org.created_at ? new Date(org.created_at).toLocaleDateString() : "—"}</span>
            </div>
          </div>
        ))}
      </div>

      {msg && <div className="sec-msg sec-msg--ok">{msg}</div>}
    </div>
  );
}
