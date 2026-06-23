// mvp/admin/Groups.js — Workspace groups (Phase 0).

import React, { useEffect, useState } from "react";
import { listGroups, createGroup, deleteGroup, addGroupMember, getOrgMembers } from "../../services/api";

export default function Groups({ orgId }) {
  const [groups, setGroups]   = useState([]);
  const [members, setMembers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError]     = useState("");
  const [name, setName]       = useState("");
  const [desc, setDesc]       = useState("");

  async function load() {
    try {
      const [g, mm] = await Promise.all([listGroups(orgId), getOrgMembers(orgId)]);
      setGroups(g); setMembers(mm);
    } catch (e) { setError(e.message); }
    finally { setLoading(false); }
  }
  useEffect(() => {
    if (orgId) load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [orgId]);

  async function create(e) {
    e.preventDefault(); setError("");
    try { await createGroup(orgId, { name, description: desc }); setName(""); setDesc(""); load(); }
    catch (e) { setError(e.message); }
  }
  async function addMember(gid, uid) {
    if (!uid) return;
    try { await addGroupMember(orgId, gid, Number(uid)); load(); } catch (e) { setError(e.message); }
  }
  async function remove(gid) {
    if (!window.confirm("Delete this group?")) return;
    try { await deleteGroup(orgId, gid); load(); } catch (e) { setError(e.message); }
  }

  return (
    <div>
      <div className="admin-toolbar">
        <div><h3 style={{ margin: 0 }}>Groups</h3>
          <p className="mvp-sub" style={{ margin: "4px 0 0" }}>Organize members into groups for policy and access scoping.</p></div>
      </div>
      {error && <div className="mvp-error">{error}</div>}

      <form className="mvp-card" style={{ marginBottom: 16, display: "flex", gap: 10, alignItems: "flex-end", flexWrap: "wrap" }} onSubmit={create}>
        <div className="fld" style={{ flex: 1, minWidth: 160, marginBottom: 0 }}>
          <label>Group name</label>
          <input className="input-inline" style={{ width: "100%" }} value={name} onChange={e => setName(e.target.value)} placeholder="Engineering" required />
        </div>
        <div className="fld" style={{ flex: 2, minWidth: 200, marginBottom: 0 }}>
          <label>Description</label>
          <input className="input-inline" style={{ width: "100%" }} value={desc} onChange={e => setDesc(e.target.value)} placeholder="Optional" />
        </div>
        <button className="admin-btn" type="submit">Create Group</button>
      </form>

      {loading ? <div className="mvp-loading">Loading…</div>
        : groups.length === 0 ? <div className="mvp-card"><div className="mvp-empty">No groups yet.</div></div>
        : groups.map(g => (
          <div className="mvp-card" key={g.id} style={{ marginBottom: 12 }}>
            <div className="admin-toolbar">
              <div><strong>{g.name}</strong> <span className="risk-tag">{g.member_count} members</span>
                {g.description && <div className="mvp-sub" style={{ margin: "4px 0 0" }}>{g.description}</div>}</div>
              <button className="admin-btn admin-btn--danger admin-btn--sm" onClick={() => remove(g.id)}>Delete</button>
            </div>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 10 }}>
              {g.members.map(mm => <span key={mm.user_id} className="risk-tag">{mm.username}</span>)}
              {g.members.length === 0 && <span className="mvp-sub">No members</span>}
            </div>
            <select className="input-inline" defaultValue="" onChange={e => { addMember(g.id, e.target.value); e.target.value = ""; }}>
              <option value="">+ Add member…</option>
              {members.map(mm => <option key={mm.user_id} value={mm.user_id}>{mm.username}</option>)}
            </select>
          </div>
        ))}
    </div>
  );
}
