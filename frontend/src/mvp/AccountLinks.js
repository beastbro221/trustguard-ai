// Screens reached from email links, plus "Forgot password".
import PasswordInput from "./PasswordInput";
import React, { useState } from "react";

const BASE = (process.env.REACT_APP_API_URL || "") + "/api/v1/auth";
const ORGS = (process.env.REACT_APP_API_URL || "") + "/api/v1/orgs";

export const ACCOUNT_PATHS = ["/verify-email", "/reset-password", "/accept-invite", "/forgot-password"];

const SCREENS = {
  "/verify-email":    { title: "Verify your email", button: "Verify", fields: [] },
  "/forgot-password": { title: "Forgot password", button: "Send reset link",
                        fields: [["email", "Email", "email"]] },
  "/reset-password":  { title: "Choose a new password", button: "Save password",
                        fields: [["new_password", "New password", "password"]] },
  "/accept-invite":   { title: "Join your workspace", button: "Accept invite",
                        fields: [["username", "Username", "text"], ["password", "Password", "password"]] },
};

async function send(path, token, values) {
  if (path === "/verify-email") {
    return fetch(`${BASE}/verify-email?token=${encodeURIComponent(token)}`);
  }
  const url = path === "/accept-invite" ? `${ORGS}/accept-invite` : BASE + path;
  const body = path === "/forgot-password" ? values : { ...values, token };
  return fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export default function AccountLinks({ path }) {
  const screen = SCREENS[path];
  const [token] = useState(() => new URLSearchParams(window.location.search).get("token") || "");
  const [values, setValues] = useState({});
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setMessage("");
    try {
      const res = await send(path, token, values);
      const data = await res.json().catch(() => ({}));
      const detail = typeof data.detail === "string" ? data.detail : "Please check your details.";
      setMessage(res.ok ? data.message || "Done." : detail);
    } catch {
      setMessage("Could not reach the server. Try again.");
    }
    setBusy(false);
  }

  return (
    <div className="login-wrap">
      <div className="login-card">
        <h2>{screen.title}</h2>
        <form onSubmit={submit}>
          {screen.fields.map(([name, label, type]) => (
            <div className="fld" key={name}>
              <label htmlFor={name}>{label}</label>
              {type === "password"
                ? <PasswordInput id={name} required value={values[name] || ""}
                     onChange={e => setValues({ ...values, [name]: e.target.value })} />
                : <input id={name} type={type} required value={values[name] || ""}
                     onChange={e => setValues({ ...values, [name]: e.target.value })} />}
            </div>
          ))}
          {message && <div className="mvp-banner mvp-banner--mfa">{message}</div>}
          <button className="btn-primary" disabled={busy}>{busy ? "Please wait…" : screen.button}</button>
        </form>
        <p className="login-hint"><a href="/">Back to sign in</a></p>
      </div>
    </div>
  );
}
