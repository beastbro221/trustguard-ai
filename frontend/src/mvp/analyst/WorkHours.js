// Analyst sets each employee's region and allowed login hours.
import React, { useEffect, useState } from "react";
import { getSchedules, saveSchedule } from "../../services/api";

const ZONES = typeof Intl.supportedValuesOf === "function"
  ? Intl.supportedValuesOf("timeZone") : ["Asia/Kolkata", "UTC"];
// Some browsers list India only under its old name.
const ALL_ZONES = [...new Set(["Asia/Kolkata", "UTC", ...ZONES])];

export default function WorkHours() {
  const [rows, setRows] = useState([]);
  const [message, setMessage] = useState("");

  useEffect(() => { getSchedules().then(setRows).catch(e => setMessage(e.message)); }, []);

  const change = (id, key, value) =>
    setRows(rows.map(r => (r.user_id === id ? { ...r, [key]: value } : r)));

  async function save(row) {
    try {
      await saveSchedule(row.user_id, {
        timezone: row.timezone || "Asia/Kolkata",
        start_time: row.start_time || "09:00",
        end_time: row.end_time || "18:00",
      });
      setMessage(`Saved hours for ${row.username}`);
    } catch (e) { setMessage(e.message); }
  }

  return (
    <div className="mvp-card">
      <h2>Work hours</h2>
      <p className="mvp-sub">Logins outside these hours, or from a device in a different time, are marked unusual.</p>
      {message && <div className="mvp-banner mvp-banner--mfa">{message}</div>}
      <datalist id="zones">{ALL_ZONES.map(z => <option key={z} value={z} />)}</datalist>
      {rows.map(r => (
        <div key={r.user_id} style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 8, alignItems: "center" }}>
          <strong style={{ minWidth: 120 }}>{r.username}</strong>
          <input className="input-inline" list="zones" aria-label="Timezone" value={r.timezone || "Asia/Kolkata"}
                 onChange={e => change(r.user_id, "timezone", e.target.value)} />
          <input className="input-inline" type="time" aria-label="Start" value={r.start_time || "09:00"}
                 onChange={e => change(r.user_id, "start_time", e.target.value)} />
          <input className="input-inline" type="time" aria-label="End" value={r.end_time || "18:00"}
                 onChange={e => change(r.user_id, "end_time", e.target.value)} />
          <button className="admin-btn" onClick={() => save(r)}>Save</button>
          {!r.timezone && <span className="mvp-sub">not set yet</span>}
        </div>
      ))}
    </div>
  );
}
