// mvp/admin/ApiKeys.js — Developer API key management (client_id / client_secret).

import React, { useEffect, useState } from "react";
import { listApps, registerApp, rotateSecret, deleteApp } from "../../services/api";

export default function ApiKeys() {
  const [apps, setApps]       = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError]     = useState("");
  const [creating, setCreating] = useState(false);
  const [name, setName]       = useState("");
  const [redirect, setRedirect] = useState("");
  const [revealed, setRevealed] = useState(null); // { client_id, client_secret }

  async function load() {
    try { setApps(await listApps()); }
    catch (e) { setError(e.message); }
    finally { setLoading(false); }
  }
  useEffect(() => { load(); }, []);

  async function handleCreate(e) {
    e.preventDefault();
    setError("");
    try {
      const app = await registerApp({
        name,
        redirect_uris: redirect ? [redirect] : ["https://localhost/callback"],
        scopes: "openid profile trust_score",
      });
      setRevealed({ client_id: app.client_id, client_secret: app.client_secret });
      setName(""); setRedirect(""); setCreating(false);
      load();
    } catch (e) { setError(e.message); }
  }

  async function handleRotate(id) {
    setError("");
    try {
      const r = await rotateSecret(id);
      setRevealed({ client_id: r.client_id, client_secret: r.client_secret });
    } catch (e) { setError(e.message); }
  }

  async function handleDelete(id) {
    if (!window.confirm("Revoke this API key? Applications using it will lose access.")) return;
    try { await deleteApp(id); load(); } catch (e) { setError(e.message); }
  }

  return (
    <div>
      <div className="admin-toolbar">
        <div><h3 style={{ margin: 0 }}>API Keys</h3>
          <p className="mvp-sub" style={{ margin: "4px 0 0" }}>Connect your application to TrustGuard's risk API.</p></div>
        <button className="admin-btn" onClick={() => setCreating(v => !v)}>+ New API Key</button>
      </div>

      {error && <div className="mvp-error">{error}</div>}

      {revealed && (
        <div className="secret-box">
          <div className="lbl">Client ID</div>
          <div className="val">{revealed.client_id}</div>
          <div className="lbl" style={{ marginTop: 10 }}>Client Secret</div>
          <div className="val">{revealed.client_secret}</div>
          <div className="secret-warn">⚠ Copy the secret now — it will never be shown again.</div>
          <button className="admin-btn admin-btn--ghost admin-btn--sm" style={{ marginTop: 10 }}
                  onClick={() => setRevealed(null)}>Dismiss</button>
        </div>
      )}

      {creating && (
        <form className="mvp-card" style={{ marginBottom: 16 }} onSubmit={handleCreate}>
          <div className="fld"><label>Application name</label>
            <input className="input-inline" style={{ width: "100%" }} value={name}
                   onChange={e => setName(e.target.value)} placeholder="My Backend" required /></div>
          <div className="fld"><label>Redirect URI (optional)</label>
            <input className="input-inline" style={{ width: "100%" }} value={redirect}
                   onChange={e => setRedirect(e.target.value)} placeholder="https://api.mycompany.com/callback" /></div>
          <button className="admin-btn" type="submit">Generate Key</button>
        </form>
      )}

      <div className="mvp-card">
        {loading ? <div className="mvp-loading">Loading…</div>
          : apps.length === 0 ? <div className="mvp-empty">No API keys yet.</div>
          : (
          <table className="mvp-table">
            <thead><tr><th>Name</th><th>Client ID</th><th>Status</th><th>Created</th><th></th></tr></thead>
            <tbody>
              {apps.map(a => (
                <tr key={a.id}>
                  <td>{a.name}</td>
                  <td className="mono">{a.client_id}</td>
                  <td><span className="risk-tag">{a.approval_status}</span></td>
                  <td>{a.created_at ? new Date(a.created_at).toLocaleDateString() : "—"}</td>
                  <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                    <button className="admin-btn admin-btn--ghost admin-btn--sm" onClick={() => handleRotate(a.id)}>Rotate</button>{" "}
                    <button className="admin-btn admin-btn--danger admin-btn--sm" onClick={() => handleDelete(a.id)}>Revoke</button>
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
