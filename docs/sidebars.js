/** @type {import('@docusaurus/plugin-content-docs').SidebarsConfig} */
const sidebars = {
  docsSidebar: [
    'intro',
    'quickstart',
    {
      type: 'category',
      label: 'API Reference',
      items: [
        'api-reference/authentication',
        'api-reference/trust-scoring',
        'api-reference/webhooks',
        'api-reference/billing',
      ],
    },
    {
      type: 'category',
      label: 'SDK Guides',
      items: [
        'sdk-guides/react-sdk',
        'sdk-guides/python-sdk',
      ],
    },
    {
      type: 'category',
      label: 'Webhook Schemas',
      items: [
        'webhook-schemas/trust_score_changed',
        'webhook-schemas/session_terminated',
        'webhook-schemas/anomaly_detected',
      ],
    },
  ],
};

module.exports = sidebars;
