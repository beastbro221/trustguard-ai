// Company onboarding: its own section of the admin page.
import React, { useEffect, useState } from "react";
import { getDomainChallenge, verifyDomain, updateTenantSettings, inviteOrgMember } from "../../services/api";

export default function Onboarding({ orgId }) {
  const [dns, setDns] = useState(null);
  const [domain, setDomain] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("member");
  const [message, setMessage] = useState("");

  useEffect(() => {
    getDomainChallenge(orgId).then(c => setDns(c?.dns_record || null)).catch(() => {});
  }, [orgId]);

  async function run(action, done) {
    setMessage("");
    try { await action(); setMessage(done); }
    catch (e) { setMessage(e.message); }
  }

  return (
    <div>
      {message && <div className="mvp-banner mvp-banner--mfa">{message}</div>}
      <div className="mvp-card">
        <h2>1. Verify your company domain</h2>
        {dns && <p className="mvp-sub">Add a DNS {dns.type} record. Host: <b>{dns.host}</b> Value: <b>{dns.value}</b></p>}
        <input className="input-inline" aria-label="Domain" placeholder="company.com" value={domain}
               onChange={e => setDomain(e.target.value)} />
        <button className="admin-btn" disabled={!domain}
                onClick={() => run(() => verifyDomain(orgId, domain), "Domain verified")}>Verify</button>
      </div>
      <div className="mvp-card">
        <h2>2. Login protection</h2>
        <button className="admin-btn"
                onClick={() => run(() => updateTenantSettings(orgId, { require_mfa: true }), "MFA is now required for everyone")}>
          Require MFA for everyone
        </button>
      </div>
      <div className="mvp-card">
        <h2>3. Invite your team</h2>
        <input className="input-inline" type="email" aria-label="Email" placeholder="name@company.com" value={email}
               onChange={e => setEmail(e.target.value)} />
        <select className="input-inline" aria-label="Role" value={role} onChange={e => setRole(e.target.value)}>
          <option value="member">Employee</option>
          <option value="admin">Admin</option>
        </select>
        <button className="admin-btn" disabled={!email}
                onClick={() => run(() => inviteOrgMember(orgId, email, role), "Invite sent")}>Send invite</button>
      </div>
    </div>
  );
}
