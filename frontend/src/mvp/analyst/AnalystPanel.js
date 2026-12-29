// mvp/analyst/AnalystPanel.js — SOC / Security Analyst console.
//
// Threat monitoring, incident triage, and forensic explainability. No billing
// or workspace configuration — purely security operations.

import React, { useState } from "react";
import SocConsole from "./SocConsole";
import WorkHours from "./WorkHours";
import Attendance from "../Attendance";
import GeoFencing from "./GeoFencing";
import Incidents from "../admin/Incidents";
import AIExplainability from "../admin/AIExplainability";
import ThreatIntel from "../admin/ThreatIntel";

const TABS = [
  { id: "soc", label: "Threat Stream" },
  { id: "incidents", label: "Incident Triage" },
  { id: "forensics", label: "Forensics (Explainability)" },
  { id: "threat", label: "Threat Intel" },
  { id: "hours", label: "Work Hours" },
  { id: "geo", label: "Geo-fencing" },
  { id: "attendance", label: "Attendance" },
];

export default function AnalystPanel() {
  const [tab, setTab] = useState("soc");
  return (
    <div className="mvp-page">
      <div className="admin-tabs">
        {TABS.map(t => (
          <button key={t.id} className={tab === t.id ? "active" : ""} onClick={() => setTab(t.id)}>{t.label}</button>
        ))}
      </div>
      {tab === "soc" && <SocConsole />}
      {tab === "hours" && <WorkHours />}
      {tab === "geo" && <GeoFencing />}
      {tab === "attendance" && <Attendance team />}
      {tab === "incidents" && <Incidents />}
      {tab === "forensics" && <AIExplainability />}
      {tab === "threat" && <ThreatIntel />}
    </div>
  );
}
