// pages/legal/terms.js — Terms of Service page.

import React from "react";

export default function Terms() {
  return (
    <div className="legal-page">
      <div className="legal-container">
        <h1 className="legal-title">Terms of Service</h1>
        <p className="legal-updated">Last updated: June 18, 2026</p>

        <section className="legal-section">
          <h2>1. Acceptance of Terms</h2>
          <p>
            By accessing or using TrustGuard AI ("Service"), you agree to be bound by these Terms of Service ("Terms").
            If you are using the Service on behalf of an organization, you represent that you have the authority to bind
            that organization to these Terms.
          </p>
        </section>

        <section className="legal-section">
          <h2>2. Description of Service</h2>
          <p>
            TrustGuard AI is an AI-driven Zero Trust Identity Fabric that provides continuous identity validation,
            behavioral biometrics analysis, anomaly detection, and adaptive access control for web applications.
          </p>
        </section>

        <section className="legal-section">
          <h2>3. Account Registration</h2>
          <p>
            You must provide accurate and complete information when creating an account. You are responsible for
            maintaining the security of your account credentials and for all activities under your account.
          </p>
        </section>

        <section className="legal-section">
          <h2>4. Subscription Plans &amp; Billing</h2>
          <p>
            Paid subscriptions are billed monthly via Stripe. You authorize us to charge your payment method
            on a recurring basis. You may cancel your subscription at any time through the billing portal.
            Refunds are provided on a pro-rata basis for annual plans only.
          </p>
          <ul>
            <li><strong>Free:</strong> Up to 100 MAU, 1,000 daily API calls, 2 applications</li>
            <li><strong>Professional ($99/mo):</strong> Up to 10,000 MAU, 50,000 daily API calls, 20 applications</li>
            <li><strong>Enterprise ($499/mo):</strong> Unlimited MAU and API calls, dedicated support, SLA 99.99%</li>
          </ul>
        </section>

        <section className="legal-section">
          <h2>5. Acceptable Use</h2>
          <p>You agree not to:</p>
          <ul>
            <li>Use the Service for any unlawful purpose</li>
            <li>Attempt to reverse-engineer, decompile, or extract source code</li>
            <li>Interfere with the integrity or performance of the Service</li>
            <li>Transmit malware or exploit vulnerabilities</li>
            <li>Exceed your plan's usage limits through automated means</li>
          </ul>
        </section>

        <section className="legal-section">
          <h2>6. Data Ownership</h2>
          <p>
            You retain ownership of all data you submit to the Service ("Customer Data"). We process Customer Data
            solely to provide the Service and as described in our Privacy Policy. Upon account termination, you may
            request export of your data within 30 days.
          </p>
        </section>

        <section className="legal-section">
          <h2>7. Service Level Agreement</h2>
          <p>
            Enterprise customers receive a 99.99% uptime SLA. Service credits are issued for downtime exceeding
            the SLA threshold. Free and Professional plans are provided on a best-effort basis.
          </p>
        </section>

        <section className="legal-section">
          <h2>8. Limitation of Liability</h2>
          <p>
            TO THE MAXIMUM EXTENT PERMITTED BY LAW, TRUSTGUARD AI SHALL NOT BE LIABLE FOR ANY INDIRECT, INCIDENTAL,
            SPECIAL, CONSEQUENTIAL, OR PUNITIVE DAMAGES ARISING FROM YOUR USE OF THE SERVICE.
          </p>
        </section>

        <section className="legal-section">
          <h2>9. Termination</h2>
          <p>
            Either party may terminate the agreement at any time. Upon termination, your access to the Service will
            cease, and we will delete your data within 90 days unless required by law to retain it.
          </p>
        </section>

        <section className="legal-section">
          <h2>10. Governing Law</h2>
          <p>
            These Terms shall be governed by the laws of the State of Delaware, USA, without regard to conflict of
            law principles.
          </p>
        </section>

        <section className="legal-section">
          <h2>11. Contact</h2>
          <p>
            For questions about these Terms, contact us at <a href="mailto:legal@trustguard.ai">legal@trustguard.ai</a>.
          </p>
        </section>
      </div>
    </div>
  );
}
