// Conditional access: "when X, then require MFA or block".
import React, { useEffect, useState } from "react";
import { TokenStore } from "../../services/api";

const BASE = (process.env.REACT_APP_API_URL || "") + "/api/v1/access/rules";
const CONDITIONS = { new_device: "Device is new", outside_hours: "Outside work hours",
                     country_is: "Country is", role_is: "Role is" };
const ACTIONS = { require_mfa: "Require MFA", block: "Block sign-in" };

async function call(path = "", method = "GET", body) {
  const res = await fetch(BASE + path, {
    method,
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${TokenStore.get()}` },
    body: body && JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Please check the rule.");
  return data;
}

export default function AccessRules() {
  const [rules, setRules] = useState([]);
  const [form, setForm] = useState({ name: "", condition: "new_device", value: "", action: "require_mfa" });
  const [message, setMessage] = useState("");
  const load = () => call().then(setRules).catch(e => setMessage(e.message));
  useEffect(() => { load(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const run = (promise, done) => promise.then(() => { setMessage(done); load(); }).catch(e => setMessage(e.message));
  const field = key => ({ value: form[key], className: "input-inline", "aria-label": key,
                          onChange: e => setForm({ ...form, [key]: e.target.value }) });
  const options = map => Object.entries(map).map(([v, label]) => <option key={v} value={v}>{label}</option>);
  const line = { display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center", marginBottom: 8 };

  return (
    <div className="mvp-card">
      <h2>Access rules</h2>
      <p className="mvp-sub">Checked at every sign-in. Block rules never apply to the workspace owner.</p>
      {message && <div className="mvp-banner mvp-banner--mfa">{message}</div>}
      <div style={line}>
        <input placeholder="Rule name" {...field("name")} />
        <select {...field("condition")}>{options(CONDITIONS)}</select>
        {["country_is", "role_is"].includes(form.condition) &&
          <input placeholder={form.condition === "role_is" ? "user / analyst / admin" : "IN"} {...field("value")} />}
        <select {...field("action")}>{options(ACTIONS)}</select>
        <button className="admin-btn" disabled={!form.name} onClick={() => run(call("", "POST", form), "Rule added")}>Add rule</button>
      </div>
      {rules.map(r => (
        <div key={r.id} style={line}>
          <strong>{r.name}</strong>
          <span>When: {CONDITIONS[r.condition]} {r.value}</span>
          <span>Then: {ACTIONS[r.action]}</span>
          <button className="admin-btn admin-btn--ghost" onClick={() => run(call(`/${r.id}`, "DELETE"), "Rule removed")}>Delete</button>
        </div>
      ))}
    </div>
  );
}
