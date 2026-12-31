// Period summary with CSV export and a print / PDF view.
import React, { useEffect, useState } from "react";
import { TokenStore } from "../services/api";

const BASE = (process.env.REACT_APP_API_URL || "") + "/api/v1/summary";
const get = path => fetch(BASE + path, { headers: { Authorization: `Bearer ${TokenStore.get()}` } })
  .then(res => { if (!res.ok) throw new Error(`Could not load the report (HTTP ${res.status})`); return res; });

const esc = text => String(text).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const SECTIONS = [["totals", "Activity"], ["risks", "Risk events"], ["attention", "People to review"]];

export default function SecuritySummary() {
  const [days, setDays] = useState(30);
  const [data, setData] = useState(null);
  const [message, setMessage] = useState("");

  useEffect(() => {
    get(`?days=${days}`).then(r => r.json()).then(setData).catch(e => setMessage(e.message));
  }, [days]);

  async function download() {
    try {
      const link = document.createElement("a");
      link.href = URL.createObjectURL(await (await get(`/export.csv?days=${days}`)).blob());
      link.download = `security-summary-${days}d.csv`;
      link.click();
      URL.revokeObjectURL(link.href);
    } catch (e) { setMessage(e.message); }
  }

  function print() {
    const page = window.open("", "_blank");
    if (!page) { setMessage("Allow pop-ups to print the report."); return; }
    const tables = SECTIONS.map(([key, title]) => `<h2>${title}</h2><table>${data[key].map(r =>
      `<tr><td>${esc(r.label || r.username)}</td><td>${r.count}</td></tr>`).join("") || "<tr><td>Nothing</td></tr>"}</table>`);
    page.document.write(`<title>Security summary</title><style>body{font-family:sans-serif;margin:40px}
      td{border-bottom:1px solid #ccc;padding:6px 24px 6px 0}</style><h1>TrustGuard security summary</h1>
      <p>Last ${data.days} days, ${data.people} people. Generated ${new Date(data.generated_at).toLocaleString()}.</p>${tables.join("")}`);
    page.document.close();
    page.print();                           // choose "Save as PDF" in the print window
  }

  return (
    <div className="mvp-card">
      <h2>Security summary</h2>
      {message && <div className="mvp-banner mvp-banner--mfa">{message}</div>}
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
        <select className="input-inline" aria-label="Period" value={days} onChange={e => setDays(Number(e.target.value))}>
          {[7, 30, 90, 365].map(d => <option key={d} value={d}>Last {d} days</option>)}
        </select>
        <button className="admin-btn" onClick={download}>Export CSV</button>
        <button className="admin-btn admin-btn--ghost" disabled={!data} onClick={print}>Print or save as PDF</button>
      </div>
      {data && SECTIONS.map(([key, title]) => (
        <div key={key}>
          <h3>{title}</h3>
          {!data[key].length && <p className="mvp-sub">Nothing in this period.</p>}
          {data[key].map(r => (
            <div key={r.label || r.username} style={{ display: "flex", gap: 12 }}>
              <span style={{ minWidth: 220 }}>{r.label || r.username}</span><strong>{r.count}</strong>
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}
