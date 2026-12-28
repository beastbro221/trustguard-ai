// mvp/admin/Team.js — Workspace members: invites + Kick/Revoke offboarding.

import PasswordInput from "../PasswordInput";
import React, { useEffect, useState } from "react";
import { getOrgMembers, inviteOrgMember, offboardMember, createMember } from "../../services/api";

export default function Team({ orgId }) {
  const [members, setMembers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError]     = useState("");
  const [notice, setNotice]   = useState("");
  const [email, setEmail]     = useState("");
  const [role, setRole]       = useState("member");
  // Create-account form
  const [showCreate, setShowCreate] = useState(false);
  const [nu, setNu] = useState("");
  const [ne, setNe] = useState("");
  const [np, setNp] = useState("");
  const [nUserRole, setNUserRole] = useState("user");
  const [nWsRole, setNWsRole] = useState("member");

  async function load() {
    try { setMembers(await getOrgMembers(orgId)); }
    catch (e) { setError(e.message); }
    finally { setLoading(false); }
  }
  useEffect(() => { if (orgId) load(); }, [orgId]); // eslint-disable-line

  async function handleInvite(e) {
    e.preventDefault();
    setError(""); setNotice("");
    try {
      const r = await inviteOrgMember(orgId, email, role);
      setNotice(r.message || `Invitation sent to ${email}`);
      setEmail("");
    } catch (e) { setError(e.message); }
  }

  async function handleKick(userId, username) {
    if (!window.confirm(`Revoke all sessions and offboard ${username}? This is immediate.`)) return;
    setError(""); setNotice("");
    try {
      const r = await offboardMember(orgId, userId);
      setNotice(`${username} offboarded — ${r.sessions_terminated} session(s) killed, tokens revoked.`);
      load();
    } catch (e) { setError(e.message); }
  }

  async function handleCreate(e) {
    e.preventDefault();
    setError(""); setNotice("");
    try {
      const r = await createMember(orgId, {
        username: nu, email: ne, password: np, role: nWsRole, user_role: nUserRole,
      });
      setNotice(`Account created: ${r.username} (${r.role}).`);
      setNu(""); setNe(""); setNp(""); setShowCreate(false);
      load();
    } catch (e) { setError(e.message); }
  }

  return (
    <div>
      <div className="admin-toolbar">
        <div><h3 style={{ margin: 0 }}>Team & Access</h3>
          <p className="mvp-sub" style={{ margin: "4px 0 0" }}>Invite members, create accounts, and instantly revoke access.</p></div>
        <button className="admin-btn" onClick={() => setShowCreate(v => !v)}>+ Create Account</button>
      </div>

      {error  && <div className="mvp-error">{error}</div>}
      {notice && <div className="notice-ok">{notice}</div>}

      {showCreate && (
        <form className="mvp-card" style={{ marginBottom: 16 }} onSubmit={handleCreate}>
          <h3>Create Member Account</h3>
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
            <input className="input-inline" style={{ flex: 1, minWidth: 140 }} placeholder="username" value={nu} onChange={e => setNu(e.target.value)} required />
            <input className="input-inline" style={{ flex: 1, minWidth: 180 }} type="email" placeholder="email" value={ne} onChange={e => setNe(e.target.value)} required />
            <PasswordInput className="input-inline" style={{ flex: 1, minWidth: 140 }} placeholder="password" value={np} onChange={e => setNp(e.target.value)} required />
          </div>
          <div style={{ display: "flex", gap: 10, marginTop: 10, alignItems: "center" }}>
            <label className="mvp-sub" style={{ margin: 0 }}>Platform role</label>
            <select className="input-inline" value={nUserRole} onChange={e => setNUserRole(e.target.value)}>
              <option value="user">Employee</option><option value="analyst">Analyst (SOC)</option><option value="admin">Admin</option>
            </select>
            <label className="mvp-sub" style={{ margin: 0 }}>Workspace role</label>
            <select className="input-inline" value={nWsRole} onChange={e => setNWsRole(e.target.value)}>
              <option value="member">Member</option><option value="admin">Admin</option>
            </select>
            <button className="admin-btn" type="submit">Create</button>
          </div>
        </form>
      )}

      <form className="mvp-card" style={{ marginBottom: 16, display: "flex", gap: 10, alignItems: "flex-end", flexWrap: "wrap" }}
            onSubmit={handleInvite}>
        <div className="fld" style={{ flex: 1, minWidth: 220, marginBottom: 0 }}>
          <label>Invite by email</label>
          <input className="input-inline" style={{ width: "100%" }} type="email" value={email}
                 onChange={e => setEmail(e.target.value)} placeholder="teammate@company.com" required />
        </div>
        <select className="input-inline" value={role} onChange={e => setRole(e.target.value)}>
          <option value="member">Member</option>
          <option value="admin">Admin</option>
        </select>
        <button className="admin-btn" type="submit">Send Invite</button>
      </form>

      <div className="mvp-card">
        {loading ? <div className="mvp-loading">Loading…</div>
          : members.length === 0 ? <div className="mvp-empty">No members yet.</div>
          : (
          <table className="mvp-table">
            <thead><tr><th>User</th><th>Email</th><th>Role</th><th>Joined</th><th></th></tr></thead>
            <tbody>
              {members.map(m => (
                <tr key={m.user_id}>
                  <td>{m.username}</td>
                  <td className="mono">{m.email}</td>
                  <td><span className="risk-tag">{m.role}</span></td>
                  <td>{m.joined_at ? new Date(m.joined_at).toLocaleDateString() : "—"}</td>
                  <td style={{ textAlign: "right" }}>
                    {m.role !== "owner" && (
                      <button className="admin-btn admin-btn--danger admin-btn--sm"
                              onClick={() => handleKick(m.user_id, m.username)}>Kick / Revoke</button>
                    )}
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
