// Clock in and out, breaks, time-off requests; leads also approve and export.
import React, { useEffect, useState } from "react";
import { TokenStore } from "../services/api";

const BASE = (process.env.REACT_APP_API_URL || "") + "/api/v1/work";

async function call(path, body) {
  const res = await fetch(BASE + path, {
    method: body ? "POST" : "GET",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${TokenStore.get()}` },
    body: body && JSON.stringify(body),
  });
  if (!res.ok) {
    const d = (await res.json().catch(() => ({}))).detail;
    throw new Error(typeof d === "string" ? d : "Please check your details.");
  }
  return path.endsWith(".csv") ? res.blob() : res.json();
}

const hours = m => `${Math.floor(m / 60)}h ${m % 60}m`;
const line = { display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center", marginBottom: 8 };

export default function Attendance({ team }) {
  const [shifts, setShifts] = useState([]);
  const [requests, setRequests] = useState([]);
  const [form, setForm] = useState({ kind: "leave", day_from: "", day_to: "", note: "" });
  const [message, setMessage] = useState("");

  const load = () => Promise.all([call(team ? "/team" : "/me"), call("/requests")])
    .then(([s, r]) => { setShifts(s); setRequests(team ? r : r.filter(x => x.mine)); })
    .catch(e => setMessage(e.message));
  useEffect(() => { load(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const send = (path, body, done) =>
    call(path, body).then(() => { setMessage(done); load(); }).catch(e => setMessage(e.message));

  async function download() {
    try {
      const link = document.createElement("a");
      link.href = URL.createObjectURL(await call("/timesheet.csv"));
      link.download = "timesheet.csv";
      link.click();
      URL.revokeObjectURL(link.href);
    } catch (e) { setMessage(e.message); }
  }

  const field = key => ({ value: form[key], className: "input-inline", "aria-label": key,
                          onChange: e => setForm({ ...form, [key]: e.target.value }) });

  return (
    <div>
      {message && <div className="mvp-banner mvp-banner--mfa">{message}</div>}
      <div className="mvp-card">
        <h2>{team ? "Team attendance (last 31 days)" : "My time"}</h2>
        {team ? <button className="admin-btn" onClick={download}>Export CSV</button> : (
          <div style={line}>
            {[["in", "Clock in"], ["break", "Start break"], ["resume", "End break"], ["out", "Clock out"]].map(([a, label]) => (
              <button key={a} className="admin-btn" onClick={() => send("/clock", { action: a }, label + " saved")}>{label}</button>
            ))}
          </div>
        )}
        {!shifts.length && <p className="mvp-sub">No shifts yet.</p>}
        {shifts.map(s => (
          <div key={s.username + s.started_at} style={line}>
            {team && <strong>{s.username}</strong>}
            <span>{new Date(s.started_at).toLocaleString()}</span>
            <span>{hours(s.worked_minutes)}</span>
            <span className="mvp-sub">{s.state}</span>
          </div>
        ))}
      </div>
      <div className="mvp-card">
        <h2>{team ? "Requests" : "Ask for time off or a correction"}</h2>
        {!team && (
          <div style={line}>
            <select {...field("kind")}><option value="leave">Time off</option><option value="correction">Time correction</option></select>
            <input type="date" {...field("day_from")} />
            <input type="date" {...field("day_to")} />
            <input placeholder="Reason" {...field("note")} />
            <button className="admin-btn" onClick={() => send("/requests", form, "Sent for approval")}>Send</button>
          </div>
        )}
        {requests.map(r => (
          <div key={r.id} style={line}>
            {team && <strong>{r.username}</strong>}
            <span>{r.kind === "leave" ? "Time off" : "Correction"}: {r.day_from} to {r.day_to}</span>
            <span className="mvp-sub">{r.note}</span>
            {team && r.status === "pending" && !r.mine ? (
              <>
                <button className="admin-btn" onClick={() => send(`/requests/${r.id}`, { approve: true }, "Approved")}>Approve</button>
                <button className="admin-btn admin-btn--ghost" onClick={() => send(`/requests/${r.id}`, { approve: false }, "Denied")}>Deny</button>
              </>
            ) : <b>{r.status}</b>}
          </div>
        ))}
      </div>
    </div>
  );
}
