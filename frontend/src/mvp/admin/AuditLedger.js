// mvp/admin/AuditLedger.js — Immutable security ledger (paginated).

import React, { useEffect, useMemo, useState } from "react";
import { getMvpAuditLogs } from "../../services/api";

const PAGE_SIZE = 15;

function fmt(ts) {
  if (!ts) return "—";
  try { return new Date(ts).toLocaleString(); } catch { return ts; }
}

function sevClass(sev) {
  if (sev === "critical") return "sev sev-high";
  if (sev === "warning") return "sev sev-medium";
  return "sev sev-low";
}

export default function AuditLedger() {
  const [logs, setLogs]   = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [page, setPage]   = useState(0);
  const [filter, setFilter] = useState("");

  useEffect(() => {
    getMvpAuditLogs()
      .then(setLogs)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  const filtered = useMemo(() => {
    if (!filter) return logs;
    const f = filter.toLowerCase();
    return logs.filter(l =>
      (l.event_type || "").toLowerCase().includes(f) ||
      (l.message || "").toLowerCase().includes(f) ||
      (l.ip_address || "").toLowerCase().includes(f));
  }, [logs, filter]);

  const pages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const slice = filtered.slice(page * PAGE_SIZE, page * PAGE_SIZE + PAGE_SIZE);

  return (
    <div>
      <div className="admin-toolbar">
        <div><h3 style={{ margin: 0 }}>Security Ledger</h3>
          <p className="mvp-sub" style={{ margin: "4px 0 0" }}>Immutable, verifiable event trail for your workspace.</p></div>
        <input className="input-inline" placeholder="Filter events / IP…" value={filter}
               onChange={e => { setFilter(e.target.value); setPage(0); }} />
      </div>

      {error && <div className="mvp-error">{error}</div>}

      <div className="mvp-card">
        {loading ? <div className="mvp-loading">Loading…</div>
          : slice.length === 0 ? <div className="mvp-empty">No events.</div>
          : (
          <>
            <table className="mvp-table">
              <thead><tr><th>Timestamp</th><th>Event</th><th>Severity</th><th>Actor</th><th>IP</th><th>Detail</th></tr></thead>
              <tbody>
                {slice.map(l => (
                  <tr key={l.id}>
                    <td className="mono">{fmt(l.created_at)}</td>
                    <td>{l.event_type}</td>
                    <td><span className={sevClass(l.severity)}>{l.severity}</span></td>
                    <td>{l.user_id ?? "—"}</td>
                    <td className="mono">{l.ip_address || "—"}</td>
                    <td>{l.message}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="pager">
              <button className="admin-btn admin-btn--ghost admin-btn--sm"
                      disabled={page === 0} onClick={() => setPage(p => p - 1)}>← Prev</button>
              <span>Page {page + 1} / {pages}</span>
              <button className="admin-btn admin-btn--ghost admin-btn--sm"
                      disabled={page >= pages - 1} onClick={() => setPage(p => p + 1)}>Next →</button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
