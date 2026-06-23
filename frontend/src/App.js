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
import Terms        from "./pages/legal/terms";
import Privacy      from "./pages/legal/privacy";
import DPA          from "./pages/legal/dpa";
import Onboarding   from "./pages/onboarding";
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

  // ── Legal pages (accessible without login) ────────────────────────────────
  if (page === "terms")      return <Terms />;
  if (page === "privacy")    return <Privacy />;
  if (page === "dpa")        return <DPA />;
  if (page === "onboarding") return <Onboarding onComplete={() => setPage("dashboard")} />;

  if (!session) {
    return <Login onSuccess={handleLoginSuccess} onNavigate={setPage} />;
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

      {/* ── Crisp Helpdesk Widget (Phase 6) ────────────────────────────────── */}
      <CrispWidget />
    </div>
  );
}

// ── Crisp Chat Widget ────────────────────────────────────────────────────────
function CrispWidget() {
  React.useEffect(() => {
    const CRISP_WEBSITE_ID = process.env.REACT_APP_CRISP_WEBSITE_ID;
    if (!CRISP_WEBSITE_ID) return; // Skip if not configured

    window.$crisp = [];
    window.CRISP_WEBSITE_ID = CRISP_WEBSITE_ID;

    const script = document.createElement("script");
    script.src = "https://client.crisp.chat/l.js";
    script.async = true;
    document.head.appendChild(script);

    return () => {
      // Cleanup on unmount
      const el = document.querySelector('script[src="https://client.crisp.chat/l.js"]');
      if (el) el.remove();
    };
  }, []);

  return null;
}