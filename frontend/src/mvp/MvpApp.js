// mvp/MvpApp.js — Focused TrustGuard MVP shell.
//
// Five screens: Login, User Dashboard, Admin Dashboard, User Detail, Alerts.
// Answers one question: "Is the currently logged-in user still legitimate?"

import React, { useState, useEffect } from "react";
import Login from "./Login";
import Landing from "./landing/Landing";
import TenantWizard from "./TenantWizard";
import UserDashboard from "./UserDashboard";
import AdminPortal from "./admin/AdminPortal";
import EmployeePortal from "./employee/EmployeePortal";
import AnalystPanel from "./analyst/AnalystPanel";
import SuperAdminPortal from "./superadmin/SuperAdminPortal";
import Legal from "./legal/Legal";
import Alerts from "./Alerts";
import { TokenStore, logout } from "../services/api";
import AccountLinks, { ACCOUNT_PATHS } from "./AccountLinks";
import GeoWatch from "./GeoWatch";
import "./mvp.css";

function Shield() {
  return (
    <svg viewBox="0 0 40 40" fill="none">
      <path d="M20 2L4 9v11c0 9.4 6.8 18.2 16 20.4C29.2 38.2 36 29.4 36 20V9L20 2z" fill="url(#sg2)" />
      <path d="M14 20l4 4 8-8" stroke="#fff" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
      <defs>
        <linearGradient id="sg2" x1="4" y1="2" x2="36" y2="40">
          <stop offset="0%" stopColor="#00e5a0" /><stop offset="100%" stopColor="#00b4d8" />
        </linearGradient>
      </defs>
    </svg>
  );
}

export default function MvpApp() {
  const path = window.location.pathname;
  return ACCOUNT_PATHS.includes(path) ? <AccountLinks path={path} /> : <Portal />;
}

function Portal() {
  // Kept for this browser tab, so a refresh does not sign the person out.
  const [session, setSession] = useState(() => {
    try { return TokenStore.get() ? JSON.parse(sessionStorage.getItem("tg_session")) : null; }
    catch { return null; }
  });
  useEffect(() => {
    if (session) sessionStorage.setItem("tg_session", JSON.stringify(session));
    else sessionStorage.removeItem("tg_session");
  }, [session]);
  const [page, setPage]       = useState("dashboard");
  const [view, setView]       = useState(() => (/[?&]sso(_error)?=/.test(window.location.search) ? "auth" : "landing"));      // landing | auth | wizard | legal
  const [authMode, setAuthMode] = useState("login");      // login | register
  const [legalDoc, setLegalDoc] = useState("terms");

  // ── Crisp helpdesk widget (env-gated) ─────────────────────────────────────
  useEffect(() => {
    const id = process.env.REACT_APP_CRISP_WEBSITE_ID;
    if (!id || window.$crisp) return;
    window.$crisp = [];
    window.CRISP_WEBSITE_ID = id;
    const s = document.createElement("script");
    s.src = "https://client.crisp.chat/l.js";
    s.async = true;
    document.head.appendChild(s);
  }, []);

  async function handleLogout() {
    try { await logout(); } catch { /* sign out locally even if the server is unreachable */ }
    TokenStore.clear();
    setSession(null);
    setPage("dashboard");
    setView("landing");
  }

  // Public marketing site (before authentication)
  if (!session && view === "landing") {
    return (
      <Landing
        onStart={() => setView("wizard")}
        onDemo={()  => setView("wizard")}
        onLogin={() => { setAuthMode("login"); setView("auth"); }}
        onLegal={(doc) => { setLegalDoc(doc); setView("legal"); }}
      />
    );
  }

  if (!session && view === "legal") {
    return <Legal doc={legalDoc} onBack={() => setView("landing")} />;
  }

  // Tenant creation / onboarding wizard
  if (!session && view === "wizard") {
    return (
      <TenantWizard
        onBack={() => setView("landing")}
        onComplete={(s) => { setSession(s); setPage("dashboard"); }}
      />
    );
  }

  if (!session) {
    return (
      <Login
        initialMode={authMode}
        onBack={() => setView("landing")}
        onSuccess={(s) => { setSession(s); setPage("dashboard"); }}
      />
    );
  }

  const role = session.role;
  const geoWatch = (
    <GeoWatch onOutside={() => {
      handleLogout();
      window.alert("You left your work boundary and were signed out. Ask your analyst for permission.");
    }} />
  );
  const isSuperadmin = !!session.is_superadmin;

  // ── Employee portal (standard users) ──────────────────────────────────────
  if (role === "user") {
    return (
      <div className="mvp-root">
        {geoWatch}
        <div className="mvp-topbar">
          <div className="mvp-brand"><Shield /> TrustGuard <span>AI</span></div>
          <div className="mvp-spacer" />
          <span className="mvp-user"><strong>{session.username}</strong> · employee</span>
          <button className="mvp-logout" onClick={handleLogout}>Sign out</button>
        </div>
        <EmployeePortal onLogout={handleLogout} />
      </div>
    );
  }

  // ── Analyst / SOC console ─────────────────────────────────────────────────
  if (role === "analyst") {
    return (
      <div className="mvp-root">
        {geoWatch}
        <div className="mvp-topbar">
          <div className="mvp-brand"><Shield /> TrustGuard <span>AI</span></div>
          <span className="mvp-user" style={{ marginLeft: 12, color: "#9b8cff" }}>SOC Analyst</span>
          <div className="mvp-spacer" />
          <span className="mvp-user"><strong>{session.username}</strong> · analyst</span>
          <button className="mvp-logout" onClick={handleLogout}>Sign out</button>
        </div>
        <AnalystPanel />
      </div>
    );
  }

  // ── Admin console (+ Super Admin "Platform" view if applicable) ───────────
  const nav = [
    { id: "dashboard", label: "Dashboard" },
    { id: "admin", label: "Workspace" },
    { id: "alerts", label: "Alerts" },
    ...(isSuperadmin ? [{ id: "platform", label: "⬢ Platform" }] : []),
  ];

  return (
    <div className="mvp-root">
        {geoWatch}
      <div className="mvp-topbar">
        <div className="mvp-brand"><Shield /> TrustGuard <span>AI</span></div>
        <nav className="mvp-nav">
          {nav.map(n => (
            <button key={n.id} className={page === n.id ? "active" : ""} onClick={() => setPage(n.id)}>
              {n.label}
            </button>
          ))}
        </nav>
        <div className="mvp-spacer" />
        <span className="mvp-user"><strong>{session.username}</strong> · {isSuperadmin ? "super admin" : role}</span>
        <button className="mvp-logout" onClick={handleLogout}>Sign out</button>
      </div>

      {page === "dashboard" && <UserDashboard session={session} />}
      {page === "admin" && <AdminPortal />}
      {page === "alerts" && <Alerts isAdmin={true} />}
      {page === "platform" && isSuperadmin && <SuperAdminPortal />}
    </div>
  );
}
