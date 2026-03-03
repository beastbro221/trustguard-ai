// components/AdminPanel.js — SOC Admin: active sessions, high-risk users, analytics
import React, { useState, useEffect, useCallback } from "react";
import {
  getActiveSessions, getHighRiskUsers, getAnalytics,
  terminateSession, listUsers
} from "../services/api";

const RISK_COLOR = {
  Low:      "#00ff94",
  Medium:   "#ffc107",
  High:     "#ff6b35",
  Critical: "#ff2d55",
};

export default function AdminPanel() {
  const [tab,       setTab]      = useState("overview");
  const [analytics, setAnalytics] = useState(null);
  const [sessions,  setSessions]  = useState([]);
  const [highRisk,  setHighRisk]  = useState([]);
  const [users,     setUsers]     = useState([]);
  const [loading,   setLoading]   = useState(false);
  const [error,     setError]     = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [ana, sess, hr] = await Promise.all([
        getAnalytics(), getActiveSessions(), getHighRiskUsers()
      ]);
      setAnalytics(ana);
      setSessions(sess);
      setHighRisk(hr);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  useEffect(() => {
    if (tab === "users") {
      listUsers().then(setUsers).catch(e => setError(e.message));
    }
  }, [tab]);

  async function handleTerminate(sessionId) {
    try {
      await terminateSession(sessionId);
      await load();
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <div className="dashboard-content">
      <div className="dash-header">
        <div>
          <h1 className="dash-title">SOC Admin Console</h1>
          <p className="dash-sub">Real-time threat monitoring and session management</p>
        </div>
        <button className="btn-secondary btn-sm" onClick={load} disabled={loading}>
          {loading ? <span className="spin" /> : "↺"} Refresh
        </button>
      </div>

      {error && <div className="alert-error">{error}</div>}

      {/* Tabs */}
      <div className="tab-bar">
        {["overview", "sessions", "high-risk", "users"].map(t => (
          <button key={t} className={`tab-btn ${tab === t ? "tab-btn--active" : ""}`}
            onClick={() => setTab(t)}>
            {t.charAt(0).toUpperCase() + t.slice(1).replace("-", " ")}
          </button>
        ))}
      </div>

      {/* ── Overview ─────────────────────────────────────────────────────── */}
      {tab === "overview" && analytics && (
        <div>
          <div className="metric-grid">
            <div className="metric-card">
              <div className="metric-icon">◉</div>
              <div className="metric-value">{analytics.active_sessions}</div>
              <div className="metric-label">Active Sessions</div>
            </div>
            <div className="metric-card metric-card--warn">
              <div className="metric-icon">⚠</div>
              <div className="metric-value">{analytics.high_risk_count}</div>
              <div className="metric-label">High Risk Sessions</div>
            </div>
            <div className="metric-card">
              <div className="metric-icon">◎</div>
              <div className="metric-value">{analytics.avg_trust_score}</div>
              <div className="metric-label">Avg Trust Score</div>
            </div>
            <div className="metric-card metric-card--alert">
              <div className="metric-icon">▲</div>
              <div className="metric-value">{analytics.total_anomalies}</div>
              <div className="metric-label">Total Anomalies</div>
            </div>
          </div>

          <div className="card">
            <div className="card-title">Recent Security Events</div>
            <div className="events-list">
              {analytics.recent_events.map((e, i) => (
                <div key={i} className={`event-row sev-${e.severity}`}>
                  <div className={`event-dot sev-dot-${e.severity}`} />
                  <div className="event-body">
                    <span className="event-type">{e.event_type}</span>
                    <span className="event-msg">{e.message}</span>
                  </div>
                  <span className="event-ts">
                    {e.created_at ? new Date(e.created_at).toLocaleTimeString() : "—"}
                  </span>
                </div>
              ))}
              {analytics.recent_events.length === 0 && (
                <p className="empty-msg">No events recorded yet.</p>
              )}
            </div>
          </div>
        </div>
      )}

      {/* ── Active Sessions ───────────────────────────────────────────────── */}
      {tab === "sessions" && (
        <div className="card">
          <div className="card-title">Active Sessions ({sessions.length})</div>
          {sessions.length === 0
            ? <p className="empty-msg">No active sessions.</p>
            : (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>User</th><th>Role</th><th>Score</th><th>Risk</th>
                    <th>Anomalies</th><th>IP</th><th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {sessions.map(s => (
                    <tr key={s.id}>
                      <td className="td-username">{s.username}</td>
                      <td><span className={`role-tag role-${s.role}`}>{s.role}</span></td>
                      <td>
                        <div className="inline-score">
                          <div className="inline-bar" style={{
                            width: `${s.trust_score}%`,
                            background: RISK_COLOR[s.risk_level] || "#fff"
                          }} />
                          <span>{s.trust_score}</span>
                        </div>
                      </td>
                      <td>
                        <span className={`risk-chip risk-${s.risk_level?.toLowerCase()}`}>
                          {s.risk_level}
                        </span>
                      </td>
                      <td className="td-center">{s.anomaly_count}</td>
                      <td className="td-ip">{s.ip_address || "—"}</td>
                      <td>
                        <button className="btn-terminate" onClick={() => handleTerminate(s.id)}>
                          ✕ Kill
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )
          }
        </div>
      )}

      {/* ── High Risk ─────────────────────────────────────────────────────── */}
      {tab === "high-risk" && (
        <div className="card">
          <div className="card-title">
            High Risk Users
            <span className="card-badge">{highRisk.length}</span>
          </div>
          {highRisk.length === 0
            ? <p className="empty-msg">No high-risk sessions detected.</p>
            : highRisk.map(u => (
              <div key={u.session_id} className="risk-user-row">
                <div className="risk-user-left">
                  <div className="risk-avatar">{u.username[0].toUpperCase()}</div>
                  <div>
                    <div className="risk-username">{u.username}</div>
                    <div className="risk-meta">{u.role} · {u.ip_address}</div>
                  </div>
                </div>
                <div className="risk-user-right">
                  <div style={{ color: RISK_COLOR[u.risk_level], fontWeight: 700, fontSize: "1.5rem" }}>
                    {u.trust_score}
                  </div>
                  <span className={`risk-chip risk-${u.risk_level?.toLowerCase()}`}>{u.risk_level}</span>
                  <button className="btn-terminate" onClick={() => handleTerminate(u.session_id)}>
                    Force Logout
                  </button>
                </div>
              </div>
            ))
          }
        </div>
      )}

      {/* ── Users ─────────────────────────────────────────────────────────── */}
      {tab === "users" && (
        <div className="card">
          <div className="card-title">Registered Users</div>
          <table className="data-table">
            <thead>
              <tr><th>ID</th><th>Username</th><th>Email</th><th>Role</th><th>Status</th><th>Failed</th><th>Last Login</th></tr>
            </thead>
            <tbody>
              {users.map(u => (
                <tr key={u.id}>
                  <td className="td-id">{u.id}</td>
                  <td className="td-username">{u.username}</td>
                  <td className="td-email">{u.email}</td>
                  <td><span className={`role-tag role-${u.role}`}>{u.role}</span></td>
                  <td>
                    <span className={`status-badge ${u.is_active ? "status-active" : "status-inactive"}`}>
                      {u.is_active ? "Active" : "Disabled"}
                    </span>
                  </td>
                  <td className="td-center">{u.failed_attempts}</td>
                  <td className="td-ts">{u.last_login ? new Date(u.last_login).toLocaleString() : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}