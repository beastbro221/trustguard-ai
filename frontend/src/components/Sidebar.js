// components/Sidebar.js — Collapsible navigation sidebar
import React from "react";

const NAV_ITEMS = [
  { id: "dashboard", icon: "⬡", label: "Dashboard"  },
  { id: "admin",     icon: "◈", label: "SOC Admin"  },
  { id: "logs",      icon: "≡", label: "Audit Logs" },
];

export default function Sidebar({ activePage, onNavigate, userRole, username, onLogout }) {
  const canAdmin = userRole === "admin" || userRole === "analyst";

  return (
    <aside className="sidebar">
      {/* Brand */}
      <div className="sidebar-brand">
        <div className="sidebar-logo">
          <svg viewBox="0 0 36 36" fill="none">
            <path d="M18 1L2 8v10c0 8.8 6.8 17 16 19.4C27.2 35 34 26.8 34 18V8L18 1z"
              fill="url(#sg)" />
            <path d="M12 18l4 4 8-8" stroke="#0a0f1a" strokeWidth="2.5"
              strokeLinecap="round" strokeLinejoin="round" />
            <defs>
              <linearGradient id="sg" x1="2" y1="1" x2="34" y2="36">
                <stop stopColor="#00ff94" />
                <stop offset="1" stopColor="#00b4ff" />
              </linearGradient>
            </defs>
          </svg>
        </div>
        <div className="sidebar-brand-text">
          <span className="brand-name">TrustGuard</span>
          <span className="brand-sub">AI Platform</span>
        </div>
      </div>

      {/* User info */}
      <div className="sidebar-user">
        <div className="user-avatar">{username?.[0]?.toUpperCase() || "U"}</div>
        <div className="user-info">
          <span className="user-name">{username}</span>
          <span className={`user-role role-${userRole}`}>{userRole?.toUpperCase()}</span>
        </div>
      </div>

      {/* Nav */}
      <nav className="sidebar-nav">
        {NAV_ITEMS.map(item => {
          if ((item.id === "admin" || item.id === "logs") && !canAdmin) return null;
          return (
            <button
              key={item.id}
              className={`nav-item ${activePage === item.id ? "nav-item--active" : ""}`}
              onClick={() => onNavigate(item.id)}
            >
              <span className="nav-icon">{item.icon}</span>
              <span className="nav-label">{item.label}</span>
              {activePage === item.id && <div className="nav-active-bar" />}
            </button>
          );
        })}
      </nav>

      {/* Footer */}
      <div className="sidebar-footer">
        <div className="system-status">
          <div className="status-dot" />
          <span className="status-text">System Operational</span>
        </div>
        <button className="logout-btn" onClick={onLogout}>
          <span>⏻</span> Sign Out
        </button>
      </div>
    </aside>
  );
}