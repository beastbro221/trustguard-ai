// mvp/admin/AdminPortal.js — Tenant-owner control plane.
//
// Tenant-scoped: the Admin manages their own workspace only — never global
// platform metrics. Resolves the admin's organization (workspace) and exposes
// API keys, webhooks, team, risk policy, audit ledger, and billing.

import React, { useEffect, useState } from "react";
import { listOrgs, createOrg } from "../../services/api";
import AdminDashboard from "../AdminDashboard";
import TrustGraph from "./TrustGraph";
import AIExplainability from "./AIExplainability";
import Incidents from "./Incidents";
import ThreatIntel from "./ThreatIntel";
import Reports from "./Reports";
import ApiKeys from "./ApiKeys";
import Webhooks from "./Webhooks";
import Team from "./Team";
import Groups from "./Groups";
import RiskPolicy from "./RiskPolicy";
import AuditLedger from "./AuditLedger";
import Developers from "./Developers";
import Billing from "./Billing";
import Onboarding from "./Onboarding";
import WorkHours from "../analyst/WorkHours";
import Attendance from "../Attendance";
import { Sessions, Roles } from "../Access";
import MfaCenter from "../employee/MfaCenter";
import AccessRules from "./AccessRules";
import DirectorySync from "./DirectorySync";
import SecuritySummary from "../SecuritySummary";
import GeoFencing from "../analyst/GeoFencing";

const TABS = [
  { id: "onboarding", label: "Company Onboarding" },
  { id: "hours", label: "Work Hours" },
  { id: "geo", label: "Geo-fencing" },
  { id: "sessions", label: "Sessions" },
  { id: "summary", label: "Security Summary" },
  { id: "roles", label: "Roles" },
  { id: "rules", label: "Access Rules" },
  { id: "scim", label: "Directory Sync" },
  { id: "mysecurity", label: "My Sign-in Security" },
  { id: "attendance", label: "Attendance" },
  { id: "overview", label: "Risk Overview" },
  { id: "graph",    label: "Trust Graph" },
  { id: "incidents", label: "Incidents" },
  { id: "threat",   label: "Threat Intel" },
  { id: "explain",  label: "AI Explainability" },
  { id: "team",     label: "Team & Access" },
  { id: "groups",   label: "Groups" },
  { id: "keys",     label: "API Keys" },
  { id: "developers", label: "Developers" },
  { id: "webhooks", label: "Webhooks" },
  { id: "policy",   label: "Risk Policy" },
  { id: "ledger",   label: "Audit Ledger" },
  { id: "reports",  label: "Reports" },
  { id: "billing",  label: "Billing" },
];

function CreateWorkspace({ onCreated }) {
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setBusy(true); setError("");
    try { onCreated(await createOrg({ name })); }
    catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }

  return (
    <div className="mvp-page">
      <h1 className="mvp-h1">Create your workspace</h1>
      <p className="mvp-sub">Your organization is the segregated slice you manage. Name it to begin.</p>
      {error && <div className="mvp-error">{error}</div>}
      <form className="mvp-card" style={{ maxWidth: 460 }} onSubmit={submit}>
        <div className="fld"><label>Workspace name</label>
          <input className="input-inline" style={{ width: "100%" }} value={name}
                 onChange={e => setName(e.target.value)} placeholder="Acme Corp" required /></div>
        <button className="admin-btn" disabled={busy}>{busy ? "Creating…" : "Create Workspace"}</button>
      </form>
    </div>
  );
}

export default function AdminPortal() {
  const [org, setOrg]       = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError]   = useState("");
  const [tab, setTab]       = useState("overview");

  async function resolveOrg() {
    try {
      const orgs = await listOrgs();
      setOrg(orgs && orgs.length ? orgs[0] : null);
    } catch (e) { setError(e.message); }
    finally { setLoading(false); }
  }
  useEffect(() => { resolveOrg(); }, []);

  if (loading) return <div className="mvp-page"><div className="mvp-loading">Loading workspace…</div></div>;
  if (error)   return <div className="mvp-page"><div className="mvp-error">{error}</div></div>;
  if (!org)    return <CreateWorkspace onCreated={setOrg} />;

  const orgId = org.id;

  return (
    <div className="mvp-page">
      <h1 className="mvp-h1">{org.name}</h1>
      <p className="mvp-sub">Workspace administration · plan: {org.plan_tier || "free"}</p>

      <div className="admin-tabs">
        {TABS.map(t => (
          <button key={t.id} className={tab === t.id ? "active" : ""} onClick={() => setTab(t.id)}>
            {t.label}
          </button>
        ))}
      </div>

      {tab === "onboarding" && <Onboarding orgId={orgId} />}
      {tab === "hours" && <WorkHours />}
      {tab === "geo" && <GeoFencing />}
      {tab === "sessions" && <Sessions />}
      {tab === "summary" && <SecuritySummary />}
      {tab === "roles" && <Roles />}
      {tab === "rules" && <AccessRules />}
      {tab === "scim" && <DirectorySync />}
      {tab === "mysecurity" && <MfaCenter />}
      {tab === "attendance" && <Attendance team />}
      {tab === "overview" && <AdminDashboard />}
      {tab === "graph"    && <TrustGraph />}
      {tab === "incidents" && <Incidents />}
      {tab === "threat"   && <ThreatIntel />}
      {tab === "explain"  && <AIExplainability />}
      {tab === "team"     && <Team orgId={orgId} />}
      {tab === "groups"   && <Groups orgId={orgId} />}
      {tab === "keys"     && <ApiKeys />}
      {tab === "developers" && <Developers />}
      {tab === "webhooks" && <Webhooks orgId={orgId} />}
      {tab === "policy"   && <RiskPolicy orgId={orgId} />}
      {tab === "ledger"   && <AuditLedger />}
      {tab === "reports"  && <Reports />}
      {tab === "billing"  && <Billing orgId={orgId} />}
    </div>
  );
}
