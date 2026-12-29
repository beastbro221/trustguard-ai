// mvp/employee/EmployeePortal.js — Employee self-service portal (screens 31–36).

import React, { useState } from "react";
import EmployeeDashboard from "./EmployeeDashboard";
import MyDevices from "./MyDevices";
import MySessions from "./MySessions";
import MfaCenter from "./MfaCenter";
import SecurityActivity from "./SecurityActivity";
import AccountSettings from "./AccountSettings";
import Attendance from "../Attendance";

const TABS = [
  { id: "dashboard", label: "Dashboard" },
  { id: "time",      label: "My Time" },
  { id: "devices",   label: "My Devices" },
  { id: "sessions",  label: "My Sessions" },
  { id: "mfa",       label: "MFA Center" },
  { id: "activity",  label: "Security Activity" },
  { id: "settings",  label: "Account" },
];

export default function EmployeePortal({ onLogout }) {
  const [tab, setTab] = useState("dashboard");

  return (
    <div className="mvp-page">
      <div className="admin-tabs">
        {TABS.map(t => (
          <button key={t.id} className={tab === t.id ? "active" : ""} onClick={() => setTab(t.id)}>{t.label}</button>
        ))}
      </div>

      {tab === "dashboard" && <EmployeeDashboard />}
      {tab === "time"      && <Attendance />}
      {tab === "devices"   && <MyDevices />}
      {tab === "sessions"  && <MySessions onLoggedOut={onLogout} />}
      {tab === "mfa"       && <MfaCenter />}
      {tab === "activity"  && <SecurityActivity />}
      {tab === "settings"  && <AccountSettings onPasswordChanged={onLogout} />}
    </div>
  );
}
