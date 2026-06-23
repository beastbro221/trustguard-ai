// @ts-check
/** @type {import('@docusaurus/types').Config} */
const config = {
  title: 'TrustGuard AI Docs',
  tagline: 'AI-Driven Zero Trust Identity Fabric — Developer Documentation',
  favicon: 'img/favicon.ico',
  url: 'https://docs.trustguard.ai',
  baseUrl: '/',
  organizationName: 'trustguard-ai',
  projectName: 'trustguard-docs',
  onBrokenLinks: 'throw',
  onBrokenMarkdownLinks: 'warn',

  i18n: {
    defaultLocale: 'en',
    locales: ['en'],
  },

  presets: [
    [
      'classic',
      /** @type {import('@docusaurus/preset-classic').Options} */
      ({
        docs: {
          sidebarPath: './sidebars.js',
          routeBasePath: '/',
        },
        blog: false,
        theme: {
          customCss: './src/css/custom.css',
        },
      }),
    ],
  ],

  themeConfig:
    /** @type {import('@docusaurus/preset-classic').ThemeConfig} */
    ({
      colorMode: {
        defaultMode: 'dark',
        respectPrefersColorScheme: true,
      },
      navbar: {
        title: 'TrustGuard AI',
        logo: {
          alt: 'TrustGuard AI',
          src: 'img/logo.svg',
        },
        items: [
          { type: 'docSidebar', sidebarId: 'docsSidebar', position: 'left', label: 'Documentation' },
          { href: 'https://github.com/trustguard-ai/trustguard', label: 'GitHub', position: 'right' },
          { href: 'https://app.trustguard.ai', label: 'Dashboard', position: 'right' },
        ],
      },
      footer: {
        style: 'dark',
        links: [
          {
            title: 'Docs',
            items: [
              { label: 'Quick Start', to: '/quickstart' },
              { label: 'API Reference', to: '/api-reference/authentication' },
            ],
          },
          {
            title: 'Legal',
            items: [
              { label: 'Terms of Service', href: 'https://app.trustguard.ai/terms' },
              { label: 'Privacy Policy', href: 'https://app.trustguard.ai/privacy' },
              { label: 'DPA', href: 'https://app.trustguard.ai/dpa' },
            ],
          },
          {
            title: 'Support',
            items: [
              { label: 'Status Page', href: 'https://status.trustguard.ai' },
              { label: 'Contact Support', href: 'mailto:support@trustguard.ai' },
            ],
          },
        ],
        copyright: `Copyright © ${new Date().getFullYear()} TrustGuard AI. All rights reserved.`,
      },
      prism: {
        theme: require('prism-react-renderer').themes.vsDark,
        additionalLanguages: ['bash', 'json', 'python'],
      },
    }),
};

module.exports = config;
