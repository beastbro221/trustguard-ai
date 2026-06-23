// mvp/legal/Legal.js — Public legal pages: Terms, Privacy, DPA.

import React from "react";

const DOCS = {
  terms: {
    title: "Terms of Service",
    updated: "Last updated: June 2026",
    sections: [
      ["1. Agreement", "By accessing or using TrustGuard AI (the \"Service\") you agree to these Terms. If you are using the Service on behalf of an organization, you represent that you are authorized to bind that organization."],
      ["2. The Service", "TrustGuard AI provides continuous identity verification, risk scoring, and adaptive access control. We may update features over time. We provide the Service on a subscription basis per the plan selected by your organization."],
      ["3. Acceptable Use", "You agree not to misuse the Service, attempt to breach its security, reverse engineer it, or use it to violate the rights of others or applicable law."],
      ["4. Subscriptions & Billing", "Paid plans are billed in advance via our payment processor. Exceeding plan limits may result in throttling or a 402 Payment Required response. You may upgrade, downgrade, or cancel from the billing portal."],
      ["5. Data", "Your use of the Service is also governed by our Privacy Policy and, for business customers, our Data Processing Agreement."],
      ["6. Termination", "We may suspend or terminate access for violations of these Terms. You may stop using the Service at any time; closing your workspace triggers irreversible deletion of tenant data."],
      ["7. Disclaimer & Liability", "The Service is provided \"as is\". To the maximum extent permitted by law, TrustGuard AI is not liable for indirect or consequential damages."],
    ],
  },
  privacy: {
    title: "Privacy Policy",
    updated: "Last updated: June 2026",
    sections: [
      ["1. Overview", "This policy explains what we collect, why, and your choices. We act as a data processor for the telemetry our customers send us, and as a controller for account data."],
      ["2. What We Collect", "Account data (name, email, organization), authentication telemetry (login time, IP-derived country, device fingerprint, behavioral signals), and audit logs of security-relevant actions."],
      ["3. How We Use It", "To verify identity, compute trust scores, detect threats, and provide the Service. We do not sell personal data."],
      ["4. Retention", "Audit and telemetry data is retained for the period configured by your organization. Closing a workspace irreversibly deletes its data."],
      ["5. Your Rights", "Depending on your jurisdiction (GDPR/CCPA) you may have rights to access, correct, or delete your data. Contact your workspace administrator or our support team."],
      ["6. Security", "We use encryption in transit, scoped access controls, and immutable audit logging. No system is perfectly secure, but Zero Trust is our core design principle."],
    ],
  },
  dpa: {
    title: "Data Processing Agreement",
    updated: "Last updated: June 2026",
    sections: [
      ["1. Roles", "For Customer Personal Data processed via the Service, the Customer is the Controller and TrustGuard AI is the Processor under GDPR Art. 28 (and equivalent CCPA service-provider terms)."],
      ["2. Scope of Processing", "We process authentication and behavioral telemetry solely to provide identity verification and threat detection on the Customer's instruction."],
      ["3. Sub-processors", "We use vetted sub-processors (cloud hosting, email delivery, payment processing). A current list is available on request; we provide notice of changes."],
      ["4. Security Measures", "Encryption in transit, role-based access control, tenant isolation, immutable audit logging, and breach notification commitments."],
      ["5. Data Subject Requests", "We assist the Controller in responding to data-subject access, correction, and erasure requests, including via the platform's data-deletion controls."],
      ["6. Deletion & Return", "On termination, Customer Personal Data is deleted within the retention window, or sooner on request via the workspace closure (GDPR erasure) flow."],
      ["7. International Transfers", "Where data is transferred across borders, we rely on appropriate safeguards such as Standard Contractual Clauses."],
    ],
  },
};

export default function Legal({ doc = "terms", onBack }) {
  const d = DOCS[doc] || DOCS.terms;
  return (
    <div className="mvp-root">
      <div className="mvp-topbar">
        <div className="mvp-brand">TrustGuard <span>AI</span></div>
        <div className="mvp-spacer" />
        <button className="mvp-logout" onClick={onBack}>← Back to home</button>
      </div>
      <div className="mvp-page" style={{ maxWidth: 820 }}>
        <h1 className="mvp-h1">{d.title}</h1>
        <p className="mvp-sub">{d.updated}</p>
        <div className="mvp-card">
          {d.sections.map(([h, body]) => (
            <div key={h} style={{ marginBottom: 18 }}>
              <h3 style={{ color: "var(--text)", textTransform: "none", letterSpacing: 0, fontSize: "1rem", marginBottom: 6 }}>{h}</h3>
              <p style={{ color: "var(--muted)", lineHeight: 1.7, margin: 0, fontSize: "0.92rem" }}>{body}</p>
            </div>
          ))}
        </div>
        <p className="mvp-sub" style={{ marginTop: 16 }}>
          This is a template for demonstration. Have your own counsel review before production use.
        </p>
      </div>
    </div>
  );
}
