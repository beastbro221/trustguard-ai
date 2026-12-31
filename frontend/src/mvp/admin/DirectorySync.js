// SCIM: give your identity provider an address and a token.
import React, { useState } from "react";
import { TokenStore } from "../../services/api";

const API = process.env.REACT_APP_API_URL || window.location.origin;

export default function DirectorySync() {
  const [token, setToken] = useState("");
  const [message, setMessage] = useState("");

  async function create() {
    if (!window.confirm("Create a new token? Any old token stops working.")) return;
    const res = await fetch(`${API}/api/v1/access/scim-token`, {
      method: "POST", headers: { Authorization: `Bearer ${TokenStore.get()}` },
    });
    const data = await res.json().catch(() => ({}));
    setToken(res.ok ? data.token : "");
    setMessage(res.ok ? "Copy the token now. It is shown only once." : data.detail || "Could not create a token.");
  }

  return (
    <div className="mvp-card">
      <h2>Directory sync (SCIM)</h2>
      <p className="mvp-sub">New people need an address on your verified company domain.</p>
      <p>Base URL: <code>{API}/api/v1/scim/v2</code></p>
      {message && <div className="mvp-banner mvp-banner--mfa">{message}</div>}
      {token && <p><code style={{ wordBreak: "break-all" }}>{token}</code></p>}
      <button className="admin-btn" onClick={create}>Create token</button>
    </div>
  );
}
