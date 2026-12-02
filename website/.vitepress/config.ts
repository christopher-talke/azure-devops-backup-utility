import { readFileSync } from 'node:fs'
import { defineConfig } from 'vitepress'

// Made by tools/transparency.py. [Code](src:redact.redact) becomes a link to that exact line.
const sourceLinks: Record<string, string> = JSON.parse(
  readFileSync(new URL('../parts/generated/links.json', import.meta.url), 'utf8'))

export default defineConfig({
  title: 'ADO Backup Utility',
  description: 'Open source Azure DevOps backup to storage you control. Early access beta.',
  base: '/azure-devops-backup-utility/',
  lastUpdated: true,
  cleanUrls: true,

  markdown: {
    config(md) {
      const normalize = md.normalizeLink
      md.normalizeLink = (url) => {
        if (!url.startsWith('src:')) return normalize(url)
        const link = sourceLinks[url.slice(4)]
        if (!link) throw new Error(`No such code: ${url}`)
        return link
      }
    },
  },
  srcExclude: ['README.md', 'parts/**'],

  head: [
    ['meta', { property: 'og:title', content: 'ADO Backup Utility' }],
    ['meta', { property: 'og:description', content: 'Open source Azure DevOps backup to storage you control. Early access beta.' }],
    ['meta', { property: 'og:type', content: 'website' }],
  ],

  themeConfig: {
    siteTitle: 'ADO Backup Utility',
    logo: { light: '/logo.svg', dark: '/logo-dark.svg', alt: '' },
    nav: [
      { text: 'Guide', link: '/guide/' },
      { text: 'Reference', link: '/reference/components' },
      { text: 'Transparency', link: '/reference/transparency' },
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
          text: 'Transparency',
          items: [
            { text: 'Check for Yourself', link: '/reference/transparency' },
            { text: 'Dependencies', link: '/reference/dependencies' },
            { text: 'Claims and Proof', link: '/reference/claims' },
          ],
        },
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
      message: 'Open source early access beta. Provided as is, without support. MIT License. Not made, endorsed or supported by Microsoft.',
      copyright: 'Copyright Christopher Talke',
    },

    search: {
      provider: 'local',
    },
  },
})
