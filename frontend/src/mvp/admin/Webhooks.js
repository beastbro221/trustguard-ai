// mvp/admin/Webhooks.js — Webhook registration + delivery health.

import React, { useEffect, useState } from "react";
import { listWebhooks, createWebhook, deleteWebhook, testWebhook } from "../../services/api";

export default function Webhooks({ orgId }) {
  const [hooks, setHooks]     = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError]     = useState("");
  const [url, setUrl]         = useState("");
  const [secret, setSecret]   = useState(null);
  const [testResult, setTestResult] = useState(null);

  async function load() {
    try { setHooks(await listWebhooks()); }
    catch (e) { setError(e.message); }
    finally { setLoading(false); }
  }
  useEffect(() => { load(); }, []);

  async function handleCreate(e) {
    e.preventDefault();
    setError("");
    try {
      const wh = await createWebhook({ url, org_id: orgId || null });
      setSecret(wh.secret); setUrl(""); load();
    } catch (e) { setError(e.message); }
  }

  async function handleTest(id) {
    setTestResult(null);
    try { const r = await testWebhook(id); setTestResult({ id, ...r }); }
    catch (e) { setError(e.message); }
  }

  async function handleDelete(id) {
    if (!window.confirm("Delete this webhook endpoint?")) return;
    try { await deleteWebhook(id); load(); } catch (e) { setError(e.message); }
  }

  return (
    <div>
      <div className="admin-toolbar">
        <div><h3 style={{ margin: 0 }}>Webhooks</h3>
          <p className="mvp-sub" style={{ margin: "4px 0 0" }}>Receive risk alerts at your own HTTPS endpoints.</p></div>
      </div>

      {error && <div className="mvp-error">{error}</div>}
      {secret && (
        <div className="secret-box">
          <div className="lbl">Signing Secret (HMAC-SHA256)</div>
          <div className="val">{secret}</div>
          <div className="secret-warn">⚠ Save this secret — used to verify payloads. Shown once.</div>
          <button className="admin-btn admin-btn--ghost admin-btn--sm" style={{ marginTop: 10 }}
                  onClick={() => setSecret(null)}>Dismiss</button>
        </div>
      )}

      <form className="mvp-card" style={{ marginBottom: 16 }} onSubmit={handleCreate}>
        <div className="fld"><label>Endpoint URL</label>
          <input className="input-inline" style={{ width: "100%" }} value={url}
                 onChange={e => setUrl(e.target.value)} placeholder="https://api.theircompany.com/trustguard-alerts" required /></div>
        <button className="admin-btn" type="submit">Register Webhook</button>
      </form>

      <div className="mvp-card">
        <h3>Delivery Health</h3>
        {loading ? <div className="mvp-loading">Loading…</div>
          : hooks.length === 0 ? <div className="mvp-empty">No webhooks registered.</div>
          : (
          <table className="mvp-table">
            <thead><tr><th>URL</th><th>Status</th><th>Failures</th><th>Last Delivery</th><th></th></tr></thead>
            <tbody>
              {hooks.map(h => (
                <tr key={h.id}>
                  <td className="mono">{h.url}</td>
                  <td>{h.is_active
                    ? <span className="http-ok">● Active</span>
                    : <span className="http-fail">● Disabled</span>}</td>
                  <td className={h.failure_count ? "http-fail" : ""}>{h.failure_count || 0}</td>
                  <td>{h.last_triggered ? new Date(h.last_triggered).toLocaleString() : "Never"}
                    {testResult && testResult.id === h.id && (
                      <span> · <span className={testResult.success ? "http-ok" : "http-fail"}>
                        HTTP {testResult.status || (testResult.success ? 200 : 500)}
                      </span></span>
                    )}
                  </td>
                  <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                    <button className="admin-btn admin-btn--ghost admin-btn--sm" onClick={() => handleTest(h.id)}>Test</button>{" "}
                    <button className="admin-btn admin-btn--danger admin-btn--sm" onClick={() => handleDelete(h.id)}>Delete</button>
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
