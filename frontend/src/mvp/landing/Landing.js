// mvp/landing/Landing.js — Marketing website (Home).
//
// Sections: Hero, Platform Overview, Why TrustGuard (stats), How It Works,
// Competitive Comparison, Customer Stories, Pricing, Footer.

import React, { useState } from "react";
import "./landing.css";
import { contactSales } from "../../services/api";

function ContactModal({ onClose }) {
  const [f, setF] = useState({ name: "", email: "", company: "", message: "" });
  const [sent, setSent] = useState(false);
  const [err, setErr] = useState("");
  async function submit(e) {
    e.preventDefault(); setErr("");
    try { await contactSales(f); setSent(true); } catch (e) { setErr(e.message); }
  }
  return (
    <div style={{ position: "fixed", inset: 0, background: "rgba(0,0,0,0.6)", display: "flex",
                  alignItems: "center", justifyContent: "center", zIndex: 50, padding: 20 }}
         onClick={onClose}>
      <div className="login-card" style={{ maxWidth: 460 }} onClick={e => e.stopPropagation()}>
        {sent ? (
          <div style={{ textAlign: "center", padding: "10px 0" }}>
            <div style={{ fontSize: "2.4rem" }}>✓</div>
            <h2>Thanks!</h2>
            <p className="sub">Our team will reach out shortly.</p>
            <button className="lp-btn lp-btn--primary" onClick={onClose}>Close</button>
          </div>
        ) : (
          <form onSubmit={submit}>
            <h2 style={{ margin: "0 0 6px" }}>Book a Demo</h2>
            <p className="sub">Tell us a bit about you and we'll be in touch.</p>
            {err && <div className="mvp-error" style={{ marginBottom: 10 }}>{err}</div>}
            <div className="fld"><label>Name</label><input value={f.name} onChange={e => setF({ ...f, name: e.target.value })} required /></div>
            <div className="fld"><label>Work email</label><input type="email" value={f.email} onChange={e => setF({ ...f, email: e.target.value })} required /></div>
            <div className="fld"><label>Company</label><input value={f.company} onChange={e => setF({ ...f, company: e.target.value })} /></div>
            <div className="fld"><label>Message</label><input value={f.message} onChange={e => setF({ ...f, message: e.target.value })} placeholder="What are you looking to solve?" /></div>
            <button className="btn-primary" type="submit">Request Demo</button>
            <div className="login-toggle"><button type="button" className="link-btn" onClick={onClose}>Cancel</button></div>
          </form>
        )}
      </div>
    </div>
  );
}

function Logo() {
  return (
    <svg viewBox="0 0 40 40" fill="none">
      <path d="M20 2L4 9v11c0 9.4 6.8 18.2 16 20.4C29.2 38.2 36 29.4 36 20V9L20 2z" fill="url(#lpg)" />
      <path d="M14 20l4 4 8-8" stroke="#fff" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
      <defs><linearGradient id="lpg" x1="4" y1="2" x2="36" y2="40">
        <stop offset="0%" stopColor="#00e5a0" /><stop offset="100%" stopColor="#00b4d8" />
      </linearGradient></defs>
    </svg>
  );
}

function TrustGraph() {
  // A small identity trust graph: a user linked to devices, sessions, apps.
  const nodes = [
    { id: "user", x: 160, y: 120, r: 22, c: "#00e5a0", label: "USER" },
    { id: "d1", x: 60,  y: 50,  r: 13, c: "#00b4d8", label: "Device" },
    { id: "d2", x: 60,  y: 190, r: 13, c: "#00b4d8", label: "Device" },
    { id: "s1", x: 270, y: 55,  r: 13, c: "#00b4d8", label: "Session" },
    { id: "app",x: 285, y: 165, r: 13, c: "#ffb020", label: "App" },
    { id: "risk",x: 175,y: 215, r: 11, c: "#ff2d55", label: "Risk" },
  ];
  const map = Object.fromEntries(nodes.map(n => [n.id, n]));
  const edges = [
    ["user", "d1"], ["user", "d2"], ["user", "s1"], ["user", "app"],
  ];
  return (
    <svg className="lp-graph" viewBox="0 0 330 250">
      {edges.map(([a, b], i) => (
        <line key={i} className="edge" x1={map[a].x} y1={map[a].y} x2={map[b].x} y2={map[b].y} />
      ))}
      <line className="edge risk" x1={map.user.x} y1={map.user.y} x2={map.risk.x} y2={map.risk.y} />
      {nodes.map(n => (
        <g className="node" key={n.id}>
          <circle cx={n.x} cy={n.y} r={n.r} fill={`${n.c}22`} stroke={n.c}>
            {n.id === "user" && <animate attributeName="r" values={`${n.r};${n.r + 3};${n.r}`} dur="2.4s" repeatCount="indefinite" />}
          </circle>
          <text className="lbl" x={n.x} y={n.y + n.r + 12} textAnchor="middle">{n.label}</text>
        </g>
      ))}
    </svg>
  );
}

const CARDS = [
  { ic: "🪪", t: "Identity Verification", d: "Continuously confirm the human behind every session, not just at login." },
  { ic: "💻", t: "Device Trust", d: "Posture-check OS, encryption, and patch state before granting access." },
  { ic: "🧠", t: "Risk Engine", d: "Isolation-Forest ML scores every login from behavioral signals." },
  { ic: "🛰️", t: "Threat Detection", d: "Impossible travel, credential stuffing, and session hijacking, caught live." },
  { ic: "🔐", t: "Zero Trust Access", d: "Adaptive allow / step-up / terminate decisions on every request." },
  { ic: "🔎", t: "AI Explainability", d: "Every decision shows why it triggered, with contributing factors." },
];

const STEPS = [
  { t: "Identity Verification", d: "Authenticate the user and bind the session to a known identity." },
  { t: "Behavior Analysis", d: "Collect device, location, time, and behavioral telemetry." },
  { t: "Trust Scoring", d: "The ML engine computes a 0–100 trust score in real time." },
  { t: "Autonomous Response", d: "Allow, step up to MFA, or terminate — automatically." },
];

const COMPARE = [
  ["Continuous Verification", "yes", "partial", "partial"],
  ["Identity Graph", "yes", "no", "partial"],
  ["AI Explainability", "yes", "no", "partial"],
  ["Session Risk Scoring", "yes", "no", "yes"],
  ["Adaptive Response Engine", "yes", "partial", "partial"],
];

const STORIES = [
  { q: "TrustGuard cut our identity-related incidents by more than half in the first quarter.", who: "VP Security", co: "FinTech Scale-up" },
  { q: "The trust graph made lateral-movement investigations something our junior analysts can actually run.", who: "SOC Lead", co: "Healthcare SaaS" },
  { q: "Adaptive step-up MFA stopped a live credential-stuffing wave without a single support ticket.", who: "CISO", co: "Global Retailer" },
];

const PLANS = [
  { n: "Starter", p: "$0", per: "/mo", feats: ["Up to 100 MAU", "Trust scoring", "Email + password auth", "Basic alerts"], featured: false },
  { n: "Growth", p: "$99", per: "/mo", feats: ["Up to 10k MAU", "Device trust + geo-fencing", "Webhooks + API keys", "Policy builder", "Audit ledger"], featured: true },
  { n: "Enterprise", p: "Custom", per: "", feats: ["Unlimited MAU", "SSO / SAML / SCIM", "Trust graph + IR center", "SOC 2 / ISO evidence", "Dedicated success"], featured: false },
];

function cell(v) {
  if (v === "yes") return <span className="yes">✓</span>;
  if (v === "no") return <span className="no">✗</span>;
  return <span className="partial">Partial</span>;
}

export default function Landing({ onStart, onLogin, onLegal }) {
  const [showContact, setShowContact] = useState(false);
  const openDemo = () => setShowContact(true);
  return (
    <div className="lp">
      {showContact && <ContactModal onClose={() => setShowContact(false)} />}
      {/* Nav */}
      <nav className="lp-nav">
        <div className="lp-logo"><Logo /> TrustGuard <span>AI</span></div>
        <div className="lp-links">
          <button onClick={() => document.getElementById("platform")?.scrollIntoView({ behavior: "smooth" })}>Platform</button>
          <button onClick={() => document.getElementById("how")?.scrollIntoView({ behavior: "smooth" })}>How it works</button>
          <button onClick={() => document.getElementById("compare")?.scrollIntoView({ behavior: "smooth" })}>Compare</button>
          <button onClick={() => document.getElementById("pricing")?.scrollIntoView({ behavior: "smooth" })}>Pricing</button>
        </div>
        <div className="spacer" />
        <button className="lp-btn lp-btn--ghost" onClick={onLogin}>Sign in</button>
        <button className="lp-btn lp-btn--primary" onClick={onStart}>Start Free Trial</button>
      </nav>

      {/* Hero */}
      <header className="lp-container lp-hero">
        <div>
          <span className="lp-eyebrow">Zero Trust Identity Platform</span>
          <h1>Continuous Identity Trust for Every <span className="grad">User, Device, Session</span> & Application</h1>
          <p>TrustGuard AI scores trust on every interaction and responds autonomously —
             allowing, challenging, or terminating access the moment risk changes.</p>
          <div className="cta-row">
            <button className="lp-btn lp-btn--primary lp-btn--lg" onClick={onStart}>Start Free Trial</button>
            <button className="lp-btn lp-btn--ghost lp-btn--lg" onClick={openDemo}>Book a Demo</button>
          </div>
        </div>
        <div className="lp-visual">
          <div className="panel-head"><b>Live Identity Trust Graph</b><span className="live">Real-time</span></div>
          <TrustGraph />
          <div className="lp-mini">
            <div><div className="v" style={{ color: "#00e5a0" }}>87</div><div className="k">Trust</div></div>
            <div><div className="v" style={{ color: "#ffb020" }}>3</div><div className="k">Alerts</div></div>
            <div><div className="v" style={{ color: "#00b4d8" }}>1.2k</div><div className="k">Sessions</div></div>
          </div>
        </div>
      </header>

      {/* Platform Overview */}
      <section className="lp-section" id="platform">
        <div className="lp-container">
          <h2 className="lp-h2">The TrustGuard AI Platform</h2>
          <p className="lp-sub">One platform to verify identity, trust devices, score risk, and respond — continuously.</p>
          <div className="lp-cards">
            {CARDS.map(c => (
              <div className="lp-card" key={c.t}><div className="ic">{c.ic}</div><h3>{c.t}</h3><p>{c.d}</p></div>
            ))}
          </div>
        </div>
      </section>

      {/* Why — stats */}
      <section className="lp-section alt">
        <div className="lp-container">
          <h2 className="lp-h2">Why TrustGuard</h2>
          <p className="lp-sub">Outcomes security teams measure.</p>
          <div className="lp-stats">
            <div><div className="v">98%</div><div className="k">Attack Detection</div></div>
            <div><div className="v">40%</div><div className="k">Faster Incident Response</div></div>
            <div><div className="v">60%</div><div className="k">Lower Identity Risk</div></div>
          </div>
        </div>
      </section>

      {/* How it works */}
      <section className="lp-section" id="how">
        <div className="lp-container">
          <h2 className="lp-h2">How It Works</h2>
          <p className="lp-sub">From login to autonomous response in milliseconds.</p>
          <div className="lp-steps">
            {STEPS.map((s, i) => (
              <div className="lp-step" key={s.t}><div className="num">{i + 1}</div><h3>{s.t}</h3><p>{s.d}</p></div>
            ))}
          </div>
        </div>
      </section>

      {/* Comparison */}
      <section className="lp-section alt" id="compare">
        <div className="lp-container">
          <h2 className="lp-h2">How We Compare</h2>
          <p className="lp-sub">Built for continuous, explainable identity trust.</p>
          <table className="lp-table">
            <thead><tr><th>Capability</th><th className="us">TrustGuard</th><th>Cisco Duo</th><th>CrowdStrike</th></tr></thead>
            <tbody>
              {COMPARE.map(row => (
                <tr key={row[0]}><td>{row[0]}</td><td>{cell(row[1])}</td><td>{cell(row[2])}</td><td>{cell(row[3])}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Stories */}
      <section className="lp-section">
        <div className="lp-container">
          <h2 className="lp-h2">Customer Stories</h2>
          <p className="lp-sub">Security leaders who trust TrustGuard.</p>
          <div className="lp-stories">
            {STORIES.map((s, i) => (
              <div className="lp-story" key={i}>
                <p>“{s.q}”</p>
                <div className="who"><b>{s.who}</b>{s.co}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Pricing */}
      <section className="lp-section alt" id="pricing">
        <div className="lp-container">
          <h2 className="lp-h2">Pricing</h2>
          <p className="lp-sub">Start free. Scale when you're ready.</p>
          <div className="lp-pricing">
            {PLANS.map(pl => (
              <div className={`lp-plan ${pl.featured ? "featured" : ""}`} key={pl.n}>
                <h3>{pl.n}</h3>
                <div className="price">{pl.p}<small>{pl.per}</small></div>
                <ul>{pl.feats.map(f => <li key={f}>{f}</li>)}</ul>
                <button className={`lp-btn ${pl.featured ? "lp-btn--primary" : "lp-btn--ghost"}`} style={{ width: "100%" }}
                        onClick={pl.n === "Enterprise" ? openDemo : onStart}>
                  {pl.n === "Enterprise" ? "Contact Sales" : "Start Free Trial"}
                </button>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="lp-footer">
        <div className="lp-container lp-foot-grid">
          <div>
            <div className="lp-logo" style={{ marginBottom: 12 }}><Logo /> TrustGuard <span>AI</span></div>
            <p>Continuous identity trust for every user, device, session, and application.</p>
          </div>
          <div><h4>Resources</h4><button onClick={onStart}>Documentation</button><button onClick={onStart}>Support</button><button onClick={onStart}>Status</button></div>
          <div><h4>Product</h4><button onClick={() => document.getElementById("platform")?.scrollIntoView({ behavior: "smooth" })}>Platform</button><button onClick={() => document.getElementById("pricing")?.scrollIntoView({ behavior: "smooth" })}>Pricing</button><button onClick={openDemo}>Book a Demo</button></div>
          <div><h4>Legal</h4><button onClick={() => onLegal && onLegal("privacy")}>Privacy</button><button onClick={() => onLegal && onLegal("terms")}>Terms</button><button onClick={() => onLegal && onLegal("dpa")}>DPA</button></div>
        </div>
        <div className="lp-container lp-copy">© {new Date().getFullYear()} TrustGuard AI. All rights reserved.</div>
      </footer>
    </div>
  );
}
