import React, { useState } from "react";
import Login    from "./components/login";
import Sidebar  from "./components/Sidebar";
import Home     from "./pages/home";
import Admin    from "./pages/admin";
import Logs     from "./pages/logs";
import Apps     from "./pages/apps";
import Organization from "./pages/organization";
import Security     from "./pages/security";
import SOC          from "./pages/soc";
import Compliance   from "./pages/compliance";
import Integrations from "./pages/integrations";
import Billing      from "./pages/billing";
import Whitelabel   from "./pages/whitelabel";
import Developers   from "./pages/developers";
import { logout, TokenStore } from "./services/api";
import "./App.css";

export default function App() {
  const [session,  setSession]  = useState(null);
  const [page,     setPage]     = useState("dashboard");

  function handleLoginSuccess(data) {
    setSession(data);
    setPage("dashboard");
  }

  async function handleLogout() {
    try { await logout(); } catch (_) {}
    setSession(null);
    setPage("dashboard");
  }

  function handleSessionKilled() {
    TokenStore.clear();
    setSession(null);
  }

  if (!session) {
    return <Login onSuccess={handleLoginSuccess} />;
  }

  const canAdmin = session.role === "admin" || session.role === "analyst";

  return (
    <div className="app-shell">
      <Sidebar
        activePage = {page}
        onNavigate = {setPage}
        userRole   = {session.role}
        username   = {session.username}
        onLogout   = {handleLogout}
      />
      <main className="app-main">
        {page === "dashboard" && (
          <Home session={session} onSessionKilled={handleSessionKilled} />
        )}
        {page === "apps"         && <Apps session={session} />}
        {page === "organization" && <Organization />}
        {page === "security"     && <Security />}
        {page === "soc"          && canAdmin && <SOC />}
        {page === "compliance"   && <Compliance />}
        {page === "integrations" && <Integrations />}
        {page === "billing"      && <Billing />}
        {page === "whitelabel"   && <Whitelabel />}
        {page === "developers"   && <Developers />}
        {page === "admin"        && canAdmin && <Admin />}
        {page === "logs"         && canAdmin && <Logs  />}
        {(page === "admin" || page === "logs" || page === "soc") && !canAdmin && (
          <div className="access-denied">
            <div className="denied-icon">🔒</div>
            <h2>Access Denied</h2>
            <p>You need Admin or Analyst role to view this page.</p>
          </div>
        )}
      </main>
    </div>
  );
}