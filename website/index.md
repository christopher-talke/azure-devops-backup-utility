---
layout: home

hero:
  name: "ADO Backup Utility"
  text: "Backups for Azure DevOps"
  tagline: Back up Azure DevOps repositories, work items, pipelines, wikis and more to storage you control. Open source and in early access.
  actions:
    - theme: brand
      text: Get Started
      link: /guide/
    - theme: alt
      text: Help Test the Beta
      link: /guide/testing
    - theme: alt
      text: View on GitHub
      link: https://github.com/christopher-talke/azure-devops-backup-utility

features:
  - title: Wide coverage
    details: Repositories, pull requests, work items, pipelines, artifacts, wikis, test plans, dashboards, users and permissions.
    link: /reference/claims#coverage
    linkText: See the code
  - title: Full Git copies
    details: Mirror clones with every branch, tag and commit, plus Git LFS. Restores into an empty repository.
    link: /reference/claims#git-copies
    linkText: See the code
  - title: Built for schedules
    details: Samples for Azure Pipelines and GitHub Actions, with Azure Blob Storage and AWS S3.
    link: /reference/claims#schedules
    linkText: See the code
  - title: Handles problems
    details: Retries busy servers, reads every page of results, and records failed requests with a clear exit code.
    link: /reference/claims#retries
    linkText: See the code
  - title: Secrets and checks
    details: Blanks out known secret fields, adds SHA-256 checksums, and can compare random samples with Azure DevOps.
    link: /reference/claims#secret-names
    linkText: See the code
  - title: Dashboard and alerts
    details: See backup health, errors and changes. Get alerts by email, Teams or webhook.
    link: /reference/claims#dashboard
    linkText: See the code
---

<!--@include: ./parts/beta.md-->

<style>
.section-title {
  text-align: center;
  font-size: 28px;
  font-weight: 700;
  margin: 3rem 0 0.5rem;
}

.section-subtitle {
  text-align: center;
  color: var(--vp-c-text-2);
  margin-bottom: 2rem;
  font-size: 16px;
}

.coverage-wrapper {
  max-width: 960px;
  margin: 0 auto;
  padding: 0 1.5rem;
}

.quickstart-wrapper {
  max-width: 700px;
  margin: 0 auto;
  padding: 0 1.5rem;
}

.faq-wrapper {
  max-width: 760px;
  margin: 0 auto;
  padding: 0 1.5rem 2rem;
}

.faq-wrapper h3 {
  font-size: 17px;
  font-weight: 600;
  margin: 2rem 0 0.5rem;
  color: var(--vp-c-text-1);
}

.faq-wrapper p {
  color: var(--vp-c-text-2);
  font-size: 15px;
  line-height: 1.7;
  margin: 0;
}

.warranty-wrapper {
  max-width: 760px;
  margin: 0 auto;
  padding: 1.5rem;
  border: 1px solid var(--vp-c-divider);
  border-radius: 8px;
  background: var(--vp-c-bg-soft);
}

.warranty-wrapper p {
  color: var(--vp-c-text-2);
  font-size: 14px;
  line-height: 1.7;
  margin: 0.75rem 0 0;
}

.warranty-wrapper ul {
  color: var(--vp-c-text-2);
  font-size: 14px;
  line-height: 1.7;
  padding-left: 1.5rem;
  margin: 0.5rem 0;
}

.cta-section {
  text-align: center;
  padding: 3rem 1.5rem;
  margin-top: 2rem;
}

.cta-section h2 {
  font-size: 24px;
  margin-bottom: 0.5rem;
}

.cta-section p {
  color: var(--vp-c-text-2);
  margin-bottom: 1.5rem;
}

.cta-button {
  display: inline-block;
  padding: 10px 24px;
  background: var(--vp-c-brand-1);
  text-decoration: none !important;
  color: white !important;
  border-radius: 20px;
  font-weight: 600;
  font-size: 14px;
  transition: opacity 0.2s;
}

.cta-button.alt {
  background: var(--vp-c-brand-soft);
}

.cta-button:hover {
  opacity: 0.75;
}

table th:nth-child(1) {
  width: 250px;
  max-width: 300px;
}
</style>

<h2 class="section-title">Backup Coverage</h2>
<p class="section-subtitle">What the tool saves</p>

<div class="coverage-wrapper">

### Repositories

| Feature | Status | Notes |
|---|---|---|
| Mirror clone | <span class="pill-built">Included</span> | Every branch, tag and commit, plus Git LFS |
| Branch refs | <span class="pill-built">Included</span> | Structured JSON via `git/refs` |
| Tag refs | <span class="pill-built">Included</span> | Structured JSON via `git/refs` |
| Branch policies | <span class="pill-built">Included</span> | Per project |
| Repository metadata | <span class="pill-built">Included</span> | Default branch, size, properties |
| Repository permissions | <span class="pill-built">Included</span> | In the organisation access lists. Needs high access |

### Pull Requests

| Feature | Status | Notes |
|---|---|---|
| PR metadata (all statuses) | <span class="pill-built">Included</span> | Title, author, timestamps, reviewers, votes |
| PR comment threads | <span class="pill-built">Included</span> | All threads including resolved/active state |
| PR work item links | <span class="pill-built">Included</span> | Linked work items per PR |
| PR labels | <span class="pill-built">Included</span> | Via `git/pullRequestLabels` |
| PR iteration history | <span class="pill-built">Included</span> | Via `git/pullRequestIterations` |

### Boards & Work Items

| Feature | Status | Notes |
|---|---|---|
| Work items (all fields) | <span class="pill-built">Included</span> | Read in batches |
| Work item relations | <span class="pill-built">Included</span> | Included with each work item |
| Work item history | <span class="pill-built">Included</span> | Full revision history per work item |
| Work item attachments | <span class="pill-built">Included</span> | Files downloaded |
| Saved queries | <span class="pill-built">Included</span> | Every folder level |
| Board column/swimlane config | <span class="pill-built">Included</span> | Board definitions, columns, and rows |
| Team settings & iterations | <span class="pill-built">Included</span> | Via `work/teamsettings` and `work/iterations` |
| Iteration & area paths | <span class="pill-built">Included</span> | Up to 20 levels |

### Pipelines

| Feature | Status | Notes |
|---|---|---|
| Pipeline definitions | <span class="pill-built">Included</span> | Settings for each pipeline. YAML files are in the repositories |
| Variable groups | <span class="pill-built">Included</span> | Secret values are not saved |
| Environments & secure files | <span class="pill-built">Included</span> | Secure file contents not exported |
| Task groups (classic) | <span class="pill-built">Included</span> | Via `distributedtask/taskgroups` |
| Release definitions (classic) | <span class="pill-built">Included</span> | Via `release/definitions` |
| Service connections | <span class="pill-built">Included</span> | Secrets are not saved |
| Agent pools and queues | <span class="pill-built">Included</span> | Metadata only |
| Pipeline run history | <span class="pill-built">Included</span> | Configurable `--max-items` and `--since` filtering |
| Pipeline run logs | <span class="pill-built">Included</span> | Log files per build run |

### Artifacts

| Feature | Status | Notes |
|---|---|---|
| Feed configurations | <span class="pill-built">Included</span> | Via `packaging/feeds` |
| Packages | <span class="pill-built">Included</span> | Version lists. Files with `--package-files`, except Cargo |
| Feed permissions | <span class="pill-built">Included</span> | Via `packaging/permissions` |
| Retention policies | <span class="pill-built">Included</span> | Via `packaging/retentionpolicies` |

### Access & Identity

| Feature | Status | Notes |
|---|---|---|
| Users | <span class="pill-built">Included</span> | AAD/MSA users via `graph/users` |
| Groups & memberships | <span class="pill-built">Included</span> | Security groups and group memberships |
| Security namespaces | <span class="pill-built">Included</span> | Read once for the organisation |
| Access lists | <span class="pill-built">Included</span> | All access lists in the organisation |
| Service principals | <span class="pill-built">Included</span> | Names and IDs only. Personal access tokens are not saved |

### Dashboards, Wikis & Test Plans

| Feature | Status | Notes |
|---|---|---|
| Dashboards & widgets | <span class="pill-built">Included</span> | Dashboard list plus per-dashboard widget config |
| Notification subscriptions | <span class="pill-built">Included</span> | Via `notification/subscriptions` |
| Wiki page content | <span class="pill-built">Included</span> | Page list and a Git clone with history |
| Test plans | <span class="pill-built">Included</span> | Via `testplan/plans` |
| Test suites | <span class="pill-built">Included</span> | Per plan. Test results are not saved |

Every request is [linked to its source code](/reference/components).

**Not included:** secret values, secure file contents, test results, build output and disabled repositories. See [the full list](/reference/components#not-backed-up).

</div>

<h2 class="section-title">Quick Start</h2>
<p class="section-subtitle">Start with a small project and a read-only token</p>

<div class="quickstart-wrapper">

```bash
export AZURE_DEVOPS_ORG_URL="https://dev.azure.com/your-org"
export AZURE_DEVOPS_EXT_PAT="your-read-only-token"

PYTHONPATH=src python src/cli.py \
  --projects "YourTestProject" \
  --exclude org,permissions \
  --verify
```

</div>

<h2 class="section-title">Dashboard</h2>
<p class="section-subtitle">Optional web page and alerts. Shown with sample data</p>

<div class="dashboard-screenshot">
  <img src="./public/images/dashboard-preview.png" alt="ADO Backup Utility dashboard showing backup history, errors, and verification results">
</div>

<h2 class="section-title">FAQ</h2>

<div class="faq-wrapper">

<h3>Can I rely on it?</h3>
<p>It is in early access and still needs testing on real organisations. Use it beside another backup, and check the results.</p>

<h3>Will someone help me if it breaks?</h3>
<p>No support is provided. You can report a problem, but you may not get a reply or a fix.</p>

<h3>Why does this tool exist?</h3>
<p>You can recover a deleted organisation or project for 28 days. Azure DevOps also has recycle bins for some items. But Microsoft says it <a href="https://learn.microsoft.com/en-us/azure/devops/organizations/security/data-protection">does not support restoring assets that customers delete by accident</a>, such as repositories, work items and attachments. This tool gives you your own copy.</p>

<h3>Is it a disaster recovery tool?</h3>
<p>No. It is a backup tool that also restores Git repositories and project wikis. Other data is saved as JSON or files, and you would need to rebuild it.</p>

<h3>What data does it back up?</h3>
<p>
See the <a href="/azure-devops-backup-utility/reference/components">Backup Components</a> reference for the list, and for what is left out.
</p>

<h3>Was it made with AI?</h3>
<p>Yes, with Anthropic's Claude. The requests were compared with Microsoft's REST 7.2 docs, and automated tests check them against routes published by Azure DevOps. The code is open for you to review.</p>

<h3>How can I help?</h3>
<p><a href="/azure-devops-backup-utility/guide/testing">Test it on a small project</a> and tell us what happened. You can also review the code on GitHub.</p>

</div>

<h2 class="section-title">No Guarantees, No Support</h2>

<div class="warranty-wrapper">
  <p>This tool is provided <strong>as-is</strong> under the <a href="https://github.com/christopher-talke/azure-devops-backup-utility/blob/main/LICENSE">MIT License</a>. By using it, you accept the following:</p>

  <ul>
    <li>The authors and contributors provide <strong>no warranty</strong>, express or implied, regarding fitness for purpose, data completeness, or reliability.</li>
    <li>The authors are <strong>not liable</strong> for data loss, service disruption, missed backups, incorrect data, or any other damages arising from use of this tool.</li>
    <li>This is an open source project. You are responsible for <strong>testing, operating, and maintaining</strong> it in your own environment - including keeping dependencies up to date and verifying that backups complete successfully.</li>
    <li>Backup completeness depends on the permissions granted to the authenticated identity. Data you cannot see may be left out without an error.</li>
    <li><strong>No support is provided.</strong> Nobody has to reply, fix a problem or recover your data. Reporting an issue does not change this.</li>
    <li>You choose to run it. You must <strong>set it up, secure it, check it and fix it yourself</strong>, including any Azure costs and your own legal or workplace rules.</li>
    <li>Check that your backups are complete and current before relying on them for recovery.</li>
    <li>You will not use this tool as your only backup, or for disaster recovery.</li>
  </ul>
</div>

<div class="cta-section">
  <h2>Help test the beta</h2>
  <p>Try it on a small project and share what you find.</p>
  <a class="cta-button" href="/azure-devops-backup-utility/guide/testing">Help Test It</a>
  <a class="cta-button alt" style="margin-left: 1rem;" href="https://github.com/christopher-talke/azure-devops-backup-utility/issues/new/choose">Report a Result</a>
</div>
