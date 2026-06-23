// pages/legal/privacy.js — Privacy Policy page (GDPR/CCPA compliant).

import React from "react";

export default function Privacy() {
  return (
    <div className="legal-page">
      <div className="legal-container">
        <h1 className="legal-title">Privacy Policy</h1>
        <p className="legal-updated">Last updated: June 18, 2026</p>

        <section className="legal-section">
          <h2>1. Introduction</h2>
          <p>
            TrustGuard AI ("we," "us," "our") is committed to protecting your privacy. This Privacy Policy describes
            how we collect, use, and share information when you use our Zero Trust Identity platform.
          </p>
        </section>

        <section className="legal-section">
          <h2>2. Information We Collect</h2>
          <h3>2.1 Information You Provide</h3>
          <ul>
            <li>Account information: username, email address, password (hashed)</li>
            <li>Organization details: company name, billing information</li>
            <li>Support communications</li>
          </ul>
          <h3>2.2 Information Collected Automatically</h3>
          <ul>
            <li><strong>IP Addresses:</strong> Used for geo-velocity analysis and threat detection</li>
            <li><strong>Device Fingerprints:</strong> Browser type, OS, screen resolution for device trust</li>
            <li><strong>Behavioral Telemetry:</strong> Typing patterns, mouse movements (for biometric analysis)</li>
            <li><strong>Login Activity:</strong> Timestamps, success/failure, anomaly scores</li>
            <li><strong>API Usage:</strong> Request counts, endpoints accessed, response times</li>
          </ul>
        </section>

        <section className="legal-section">
          <h2>3. How We Use Information</h2>
          <ul>
            <li>Provide, maintain, and improve the Service</li>
            <li>Detect anomalies and prevent unauthorized access (core product function)</li>
            <li>Calculate trust scores and risk assessments</li>
            <li>Enforce usage limits and billing</li>
            <li>Send transactional emails (verification, invites, alerts)</li>
            <li>Generate aggregated analytics for compliance reports</li>
          </ul>
        </section>

        <section className="legal-section">
          <h2>4. Data Retention</h2>
          <ul>
            <li><strong>Audit Logs:</strong> Retained for 12 months, then archived or deleted</li>
            <li><strong>Behavioral Telemetry:</strong> Retained for 90 days for model training</li>
            <li><strong>Account Data:</strong> Retained while account is active, deleted within 90 days of termination</li>
            <li><strong>Backups:</strong> Encrypted, retained for 30 days</li>
          </ul>
        </section>

        <section className="legal-section">
          <h2>5. Data Sharing</h2>
          <p>We do not sell your personal data. We share data only with:</p>
          <ul>
            <li><strong>Stripe:</strong> Payment processing (PCI DSS compliant)</li>
            <li><strong>AWS:</strong> Cloud infrastructure and storage (SOC 2 compliant)</li>
            <li><strong>Resend:</strong> Transactional email delivery</li>
            <li><strong>Sentry:</strong> Error tracking (anonymized)</li>
            <li><strong>Law enforcement:</strong> When required by applicable law</li>
          </ul>
        </section>

        <section className="legal-section">
          <h2>6. Your Rights (GDPR / CCPA)</h2>
          <p>You have the right to:</p>
          <ul>
            <li><strong>Access:</strong> Request a copy of your personal data</li>
            <li><strong>Rectification:</strong> Correct inaccurate data</li>
            <li><strong>Erasure:</strong> Request deletion ("right to be forgotten")</li>
            <li><strong>Portability:</strong> Export your data in a machine-readable format</li>
            <li><strong>Object:</strong> Object to processing for legitimate interests</li>
            <li><strong>Restriction:</strong> Restrict processing under certain circumstances</li>
            <li><strong>Opt-Out of Sale:</strong> We do not sell data (CCPA)</li>
          </ul>
          <p>
            To exercise these rights, email <a href="mailto:privacy@trustguard.ai">privacy@trustguard.ai</a>.
            We will respond within 30 days.
          </p>
        </section>

        <section className="legal-section">
          <h2>7. Security</h2>
          <p>
            We implement industry-standard security measures including: TLS encryption in transit, AES-256 encryption
            at rest, bcrypt password hashing, HMAC-SHA256 webhook signatures, and regular security audits.
          </p>
        </section>

        <section className="legal-section">
          <h2>8. International Transfers</h2>
          <p>
            Data may be processed in the United States. For EU/EEA transfers, we rely on Standard Contractual Clauses
            (SCCs) approved by the European Commission.
          </p>
        </section>

        <section className="legal-section">
          <h2>9. Changes to This Policy</h2>
          <p>
            We may update this Privacy Policy periodically. We will notify you of material changes via email
            or in-app notification at least 30 days before they take effect.
          </p>
        </section>

        <section className="legal-section">
          <h2>10. Contact</h2>
          <p>
            Data Protection Officer: <a href="mailto:dpo@trustguard.ai">dpo@trustguard.ai</a><br />
            General inquiries: <a href="mailto:privacy@trustguard.ai">privacy@trustguard.ai</a>
          </p>
        </section>
      </div>
    </div>
  );
}
