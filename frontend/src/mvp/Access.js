// Session explorer and role management.
import React, { useEffect, useState } from "react";
import { TokenStore } from "../services/api";

const BASE = (process.env.REACT_APP_API_URL || "") + "/api/v1/access";

async function call(path, method = "GET", body) {
  const res = await fetch(BASE + path, {
    method,
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${TokenStore.get()}` },
    body: body && JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : `HTTP ${res.status}`);
  return data;
}

const line = { display: "flex", gap: 12, flexWrap: "wrap", alignItems: "center", marginBottom: 8 };

function useList(path) {
  const [rows, setRows] = useState([]);
  const [message, setMessage] = useState("");
  const load = () => call(path).then(setRows).catch(e => setMessage(e.message));
  useEffect(() => { load(); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const act = (to, method, body, done) =>
    call(to, method, body).then(() => { setMessage(done); load(); }).catch(e => setMessage(e.message));
  return { rows, message, act };
}

export function Sessions() {
  const { rows, message, act } = useList("/sessions");
  const [find, setFind] = useState("");
  const shown = rows.filter(s => `${s.username} ${s.device} ${s.country} ${s.ip}`.toLowerCase().includes(find.toLowerCase()));
  return (
    <div className="mvp-card">
      <h2>Session explorer</h2>
      {message && <div className="mvp-banner mvp-banner--mfa">{message}</div>}
      <input className="input-inline" aria-label="Search sessions" placeholder="Search user, device, IP"
             value={find} onChange={e => setFind(e.target.value)} />
      {shown.map(s => (
        <div key={s.id} style={line}>
          <strong style={{ minWidth: 120 }}>{s.username}</strong>
          <span>{s.device}</span><span>{s.country}</span><span className="mvp-sub">{s.ip}</span>
          <span>trust {Math.round(s.trust_score)}</span>
          {s.active && !s.mine
            ? <button className="admin-btn admin-btn--ghost" onClick={() => act(`/sessions/${s.id}/end`, "POST", undefined, "Session ended")}>End session</button>
            : <span className="mvp-sub">{s.active ? "you" : "ended"}</span>}
        </div>
      ))}
    </div>
  );
}

export function Roles() {
  const { rows, message, act } = useList("/members");
  return (
    <div className="mvp-card">
      <h2>Roles</h2>
      <p className="mvp-sub">Changing a role signs that person out.</p>
      {message && <div className="mvp-banner mvp-banner--mfa">{message}</div>}
      {rows.map(m => (
        <div key={m.id} style={line}>
          <strong style={{ minWidth: 140 }}>{m.username}</strong>
          <select className="input-inline" aria-label={`Role for ${m.username}`} value={m.role} disabled={m.locked}
                  onChange={e => act(`/members/${m.id}`, "PUT", { role: e.target.value }, `Saved ${m.username}`)}>
            <option value="user">Employee</option>
            <option value="analyst">Analyst</option>
            <option value="admin">Admin</option>
          </select>
        </div>
      ))}
    </div>
  );
}
