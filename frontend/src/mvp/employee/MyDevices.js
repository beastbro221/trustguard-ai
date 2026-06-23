// mvp/employee/MyDevices.js — Trusted / unknown / current devices.

import React, { useEffect, useState } from "react";
import { getMyDevices } from "../../services/api";

function fmt(ts) { try { return new Date(ts).toLocaleString(); } catch { return ts || "—"; } }

function statusTag(status) {
  if (status === "current") return <span className="sev sev-low">● Current</span>;
  if (status === "trusted") return <span className="sev sev-low">Trusted</span>;
  if (status === "blocked") return <span className="sev sev-high">Blocked</span>;
  return <span className="sev sev-medium">Unknown</span>;
}

export default function MyDevices() {
  const [devices, setDevices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError]     = useState("");

  useEffect(() => {
    getMyDevices().then(setDevices).catch(e => setError(e.message)).finally(() => setLoading(false));
  }, []);

  return (
    <div>
      <h1 className="mvp-h1">My Devices</h1>
      <p className="mvp-sub">Devices that have accessed your account.</p>
      {error && <div className="mvp-error">{error}</div>}
      <div className="mvp-card">
        {loading ? <div className="mvp-loading">Loading…</div>
          : devices.length === 0 ? <div className="mvp-empty">No devices recorded.</div>
          : (
          <table className="mvp-table">
            <thead><tr><th>Device</th><th>Status</th><th>Logins</th><th>Country</th><th>Last seen</th></tr></thead>
            <tbody>
              {devices.map((d, i) => (
                <tr key={i}>
                  <td>{d.device}</td>
                  <td>{statusTag(d.status)}</td>
                  <td>{d.login_count}</td>
                  <td>{d.country || "—"}</td>
                  <td className="mono">{fmt(d.last_seen)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      <p className="mvp-sub" style={{ marginTop: 14 }}>
        Devices seen more than once are marked Trusted. A brand-new device shows as Unknown
        until you've used it again.
      </p>
    </div>
  );
}
