import { defineConfig } from 'vitepress'

export default defineConfig({
  title: 'Azure DevOps Backup Utility (Beta)',
  description: 'Open source Azure DevOps backup to storage you control. Early access beta.',
  base: '/azure-devops-backup-utility/',
  lastUpdated: true,
  cleanUrls: true,
  srcExclude: ['README.md', 'parts/**'],

  head: [
    ['meta', { property: 'og:title', content: 'Azure DevOps Backup Utility (Beta)' }],
    ['meta', { property: 'og:description', content: 'Open source Azure DevOps backup to storage you control. Early access beta.' }],
    ['meta', { property: 'og:type', content: 'website' }],
  ],

  themeConfig: {
    siteTitle: 'ADO Backup (Beta)',
    nav: [
      { text: 'Guide', link: '/guide/' },
      { text: 'Reference', link: '/reference/components' },
      { text: 'Dashboard', link: '/dashboard/' },
      { text: 'Demo', link: '/demo' },
      { text: 'Help Test', link: '/guide/testing' },
    ],

    sidebar: {
      '/guide/': [
        {
          text: 'Getting Started',
          items: [
            { text: 'Introduction', link: '/guide/' },
            { text: 'Help Test the Beta', link: '/guide/testing' },
            { text: 'Installation', link: '/guide/installation' },
            { text: 'Authentication', link: '/guide/authentication' },
            { text: 'Configuration', link: '/guide/configuration' },
            { text: 'Output Structure', link: '/guide/output-structure' },
            { text: 'Restoring', link: '/guide/restore' },
            { text: 'CI/CD Examples', link: '/guide/ci-cd' },
          ],
        },
      ],
      '/reference/': [
        {
          text: 'Reference',
          items: [
            { text: 'Backup Components', link: '/reference/components' },
            { text: 'Security & Redaction', link: '/reference/security' },
            { text: 'Integrity & Verification', link: '/reference/verification' },
            { text: 'Performance & Storage', link: '/reference/performance' },
          ],
        },
      ],
      '/dashboard/': [
        {
          text: 'Dashboard',
          items: [
            { text: 'Overview', link: '/dashboard/' },
            { text: 'Setup & Deployment', link: '/dashboard/setup' },
            { text: 'Alerts', link: '/dashboard/alerts' },
            { text: 'API Reference', link: '/dashboard/api' },
          ],
        },
      ],
    },

    socialLinks: [
      { icon: 'github', link: 'https://github.com/christopher-talke/azure-devops-backup-utility' },
    ],

    editLink: {
      pattern: 'https://github.com/christopher-talke/azure-devops-backup-utility/edit/main/website/:path',
      text: 'Edit this page on GitHub',
    },

    footer: {
      message: 'Open source early access beta. Provided as is, without support. MIT License.',
      copyright: 'Copyright Christopher Talke',
    },

    search: {
      provider: 'local',
    },
  },
})
