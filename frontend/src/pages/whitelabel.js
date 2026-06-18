// pages/whitelabel.js — Whitelabel Branding: customisable OAuth login page.

import React, { useState, useEffect } from "react";
import { getWhitelabelConfig, updateWhitelabelConfig, resetWhitelabelConfig } from "../services/api";

export default function Whitelabel() {
  const [config, setConfig] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState("");

  useEffect(() => {
    async function load() {
      try { setConfig(await getWhitelabelConfig()); } catch (_) {}
      setLoading(false);
    }
    load();
  }, []);

  async function handleSave() {
    setSaving(true); setMsg("");
    try {
      const res = await updateWhitelabelConfig(config);
      setConfig(res.config);
      setMsg("✓ Branding saved successfully!");
    } catch (e) { setMsg(`Error: ${e.message}`); }
    setSaving(false);
  }

  async function handleReset() {
    if (!window.confirm("Reset all branding to TrustGuard defaults?")) return;
    try {
      const res = await resetWhitelabelConfig();
      setConfig(res.config);
      setMsg("✓ Branding reset to defaults.");
    } catch (e) { setMsg(`Error: ${e.message}`); }
  }

  function updateField(field, value) {
    setConfig(prev => ({ ...prev, [field]: value }));
  }

  if (loading) return <div className="page-loading">Loading branding…</div>;
  if (!config) return <div className="page-loading">Unable to load branding configuration.</div>;

  return (
    <div className="whitelabel-page">
      <div className="page-header">
        <div>
          <h1 className="page-title">Whitelabel Branding</h1>
          <p className="page-subtitle">Customise the hosted OAuth login page with your organisation's branding.</p>
        </div>
        <div style={{ display: "flex", gap: 10 }}>
          <button className="btn btn--ghost" onClick={handleReset}>Reset Defaults</button>
          <button className={`btn btn--primary ${saving ? "btn--loading" : ""}`} onClick={handleSave} disabled={saving}>
            {saving ? <>Saving…</> : "💾 Save Changes"}
          </button>
        </div>
      </div>

      <div className="wl-layout">
        {/* Editor Panel */}
        <div className="wl-editor">
          {/* Brand Identity */}
          <div className="sec-section">
            <div className="sec-section-header">
              <div className="sec-section-icon">🎨</div>
              <div>
                <h2 className="sec-section-title">Brand Identity</h2>
                <p className="sec-section-sub">Your company name and logo for the login page.</p>
              </div>
            </div>
            <div className="wl-fields">
              <div className="field-group">
                <label className="field-label">Company Name</label>
                <input className="field-input" value={config.company_name}
                  onChange={e => updateField("company_name", e.target.value)} />
              </div>
              <div className="field-group">
                <label className="field-label">Logo URL</label>
                <input className="field-input" value={config.logo_url}
                  onChange={e => updateField("logo_url", e.target.value)}
                  placeholder="https://your-company.com/logo.svg" />
              </div>
              <div className="field-group">
                <label className="field-label">Login Title</label>
                <input className="field-input" value={config.login_title}
                  onChange={e => updateField("login_title", e.target.value)} />
              </div>
              <div className="field-group">
                <label className="field-label">Login Subtitle</label>
                <input className="field-input" value={config.login_subtitle}
                  onChange={e => updateField("login_subtitle", e.target.value)} />
              </div>
            </div>
          </div>

          {/* Colors */}
          <div className="sec-section">
            <div className="sec-section-header">
              <div className="sec-section-icon">🎨</div>
              <div>
                <h2 className="sec-section-title">Color Palette</h2>
                <p className="sec-section-sub">Customise the color scheme for your login page.</p>
              </div>
            </div>
            <div className="wl-color-grid">
              {[
                { field: "primary_color", label: "Primary" },
                { field: "accent_color", label: "Accent" },
                { field: "background_color", label: "Background" },
                { field: "text_color", label: "Text" },
              ].map(c => (
                <div className="wl-color-item" key={c.field}>
                  <label className="field-label">{c.label}</label>
                  <div className="wl-color-input-row">
                    <input
                      type="color"
                      className="wl-color-picker"
                      value={config[c.field]}
                      onChange={e => updateField(c.field, e.target.value)}
                    />
                    <input
                      className="field-input wl-color-hex"
                      value={config[c.field]}
                      onChange={e => updateField(c.field, e.target.value)}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Custom Domain */}
          <div className="sec-section">
            <div className="sec-section-header">
              <div className="sec-section-icon">🌐</div>
              <div>
                <h2 className="sec-section-title">Custom Domain</h2>
                <p className="sec-section-sub">Host the login page on your own domain.</p>
              </div>
            </div>
            <div className="wl-fields">
              <div className="field-group">
                <label className="field-label">Custom Domain</label>
                <input className="field-input" value={config.custom_domain}
                  onChange={e => updateField("custom_domain", e.target.value)}
                  placeholder="auth.your-company.com" />
              </div>
              <div className="wl-domain-info">
                <p className="wl-domain-note">
                  Add a CNAME record pointing to <code>auth.trustguard.ai</code>
                </p>
              </div>
            </div>
          </div>

          {/* Options */}
          <div className="sec-section">
            <div className="sec-section-header">
              <div className="sec-section-icon">⚙️</div>
              <div>
                <h2 className="sec-section-title">Options</h2>
                <p className="sec-section-sub">Additional display settings.</p>
              </div>
            </div>
            <div className="wl-options">
              <label className="wl-toggle-row">
                <span>Show "Powered by TrustGuard" badge</span>
                <button
                  className={`wl-toggle ${config.show_powered_by ? "wl-toggle--on" : ""}`}
                  onClick={() => updateField("show_powered_by", !config.show_powered_by)}
                >
                  <div className="wl-toggle-knob" />
                </button>
              </label>
              <div className="field-group" style={{ marginTop: 16 }}>
                <label className="field-label">Theme</label>
                <div className="wl-theme-toggles">
                  {["dark", "light"].map(t => (
                    <button key={t}
                      className={`wl-theme-btn ${config.theme === t ? "wl-theme-btn--active" : ""}`}
                      onClick={() => updateField("theme", t)}
                    >
                      {t === "dark" ? "🌙" : "☀️"} {t.charAt(0).toUpperCase() + t.slice(1)}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Live Preview */}
        <div className="wl-preview-container">
          <div className="wl-preview-label">Live Preview</div>
          <div
            className="wl-preview"
            style={{
              background: config.background_color,
              color: config.text_color,
            }}
          >
            <div className="wl-preview-card" style={{ borderColor: config.primary_color + "33" }}>
              {config.logo_url ? (
                <img src={config.logo_url} alt="Logo" className="wl-preview-logo" />
              ) : (
                <div className="wl-preview-logo-placeholder" style={{ background: `linear-gradient(135deg, ${config.primary_color}, ${config.accent_color})` }}>
                  {config.company_name?.[0]?.toUpperCase() || "T"}
                </div>
              )}
              <h3 className="wl-preview-title" style={{ color: config.text_color }}>
                {config.company_name}
              </h3>
              <p className="wl-preview-subtitle" style={{ color: config.text_color + "88" }}>
                {config.login_title}
              </p>

              <div className="wl-preview-field">
                <div className="wl-preview-field-label" style={{ color: config.text_color + "99" }}>Email</div>
                <div className="wl-preview-input" style={{ borderColor: config.primary_color + "44" }}>user@company.com</div>
              </div>
              <div className="wl-preview-field">
                <div className="wl-preview-field-label" style={{ color: config.text_color + "99" }}>Password</div>
                <div className="wl-preview-input" style={{ borderColor: config.primary_color + "44" }}>••••••••</div>
              </div>

              <div
                className="wl-preview-btn"
                style={{
                  background: `linear-gradient(135deg, ${config.primary_color}, ${config.accent_color})`,
                  color: config.background_color,
                }}
              >
                Sign In →
              </div>

              {config.show_powered_by && (
                <div className="wl-preview-powered" style={{ color: config.text_color + "55" }}>
                  Secured by TrustGuard AI
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      {msg && <div className="sec-msg sec-msg--ok" style={{ marginTop: 16 }}>{msg}</div>}
    </div>
  );
}
