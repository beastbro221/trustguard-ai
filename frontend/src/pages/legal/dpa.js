// pages/legal/dpa.js — Data Processing Agreement page.

import React from "react";

export default function DPA() {
  return (
    <div className="legal-page">
      <div className="legal-container">
        <h1 className="legal-title">Data Processing Agreement</h1>
        <p className="legal-updated">Last updated: June 18, 2026</p>

        <section className="legal-section">
          <h2>1. Scope</h2>
          <p>
            This Data Processing Agreement ("DPA") forms part of the Terms of Service between TrustGuard AI
            ("Processor") and the Customer ("Controller") regarding the processing of personal data.
          </p>
        </section>

        <section className="legal-section">
          <h2>2. Definitions</h2>
          <ul>
            <li><strong>Personal Data:</strong> Any information relating to an identified or identifiable natural person</li>
            <li><strong>Processing:</strong> Any operation performed on Personal Data</li>
            <li><strong>Data Subject:</strong> The individual whose Personal Data is processed</li>
            <li><strong>Sub-processor:</strong> A third party engaged by the Processor to process Personal Data</li>
          </ul>
        </section>

        <section className="legal-section">
          <h2>3. Categories of Data Processed</h2>
          <table className="legal-table">
            <thead>
              <tr><th>Category</th><th>Data Elements</th><th>Purpose</th></tr>
            </thead>
            <tbody>
              <tr><td>Identity</td><td>Username, email</td><td>Authentication</td></tr>
              <tr><td>Network</td><td>IP addresses</td><td>Geo-velocity, threat detection</td></tr>
              <tr><td>Device</td><td>Browser, OS, fingerprint</td><td>Device trust scoring</td></tr>
              <tr><td>Behavioral</td><td>Typing patterns, mouse movement</td><td>Biometric verification</td></tr>
              <tr><td>Activity</td><td>Login times, API calls</td><td>Anomaly detection, billing</td></tr>
            </tbody>
          </table>
        </section>

        <section className="legal-section">
          <h2>4. Obligations of the Processor</h2>
          <ul>
            <li>Process Personal Data only on documented instructions from the Controller</li>
            <li>Ensure persons authorized to process data have committed to confidentiality</li>
            <li>Implement appropriate technical and organizational security measures</li>
            <li>Assist the Controller in responding to Data Subject requests</li>
            <li>Delete or return all Personal Data upon termination of services</li>
            <li>Make available all information necessary to demonstrate compliance</li>
          </ul>
        </section>

        <section className="legal-section">
          <h2>5. Sub-processors</h2>
          <table className="legal-table">
            <thead>
              <tr><th>Sub-processor</th><th>Purpose</th><th>Location</th></tr>
            </thead>
            <tbody>
              <tr><td>Amazon Web Services</td><td>Cloud infrastructure, data storage</td><td>US / EU</td></tr>
              <tr><td>Stripe</td><td>Payment processing</td><td>US</td></tr>
              <tr><td>Resend</td><td>Transactional email</td><td>US</td></tr>
              <tr><td>Sentry</td><td>Error monitoring</td><td>US</td></tr>
            </tbody>
          </table>
          <p>
            The Processor will notify the Controller at least 30 days before engaging a new Sub-processor.
            The Controller may object to the engagement within 14 days.
          </p>
        </section>

        <section className="legal-section">
          <h2>6. Security Measures</h2>
          <ul>
            <li>Encryption in transit (TLS 1.3) and at rest (AES-256)</li>
            <li>Password hashing with bcrypt (cost factor 12)</li>
            <li>Role-based access control (RBAC)</li>
            <li>Automated database backups with 30-day retention</li>
            <li>Rate limiting and progressive tarpitting</li>
            <li>Continuous anomaly detection via machine learning</li>
            <li>SOC 2 Type II compliance (in progress)</li>
          </ul>
        </section>

        <section className="legal-section">
          <h2>7. Data Breach Notification</h2>
          <p>
            The Processor will notify the Controller of any Personal Data breach within 72 hours of becoming aware
            of it, providing details of the breach, affected data, and remediation steps taken.
          </p>
        </section>

        <section className="legal-section">
          <h2>8. International Transfers</h2>
          <p>
            Where Personal Data is transferred outside the EEA, the Processor ensures adequate safeguards
            through Standard Contractual Clauses (Module 2: Controller to Processor) as approved by the
            European Commission.
          </p>
        </section>

        <section className="legal-section">
          <h2>9. Contact</h2>
          <p>
            Data Protection Officer: <a href="mailto:dpo@trustguard.ai">dpo@trustguard.ai</a>
          </p>
        </section>
      </div>
    </div>
  );
}
