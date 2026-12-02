# Dashboard

"Healthy" means no problems were found in the backup records. Test a restore now and then too.

A lightweight Azure Function that reads backup metadata from Azure Blob Storage and presents it in a simple web UI.

Administrators can quickly review backup health, errors, inventory, and verification results without downloading or decompressing archives.

It never changes your backups, and never opens the backup files. It reads the `_indexes/` files and checks that the backup files were uploaded. You can download each log.

## What You Can See

- **Known problems:** Healthy, Warning or Failed, with the reason
- **Late backups** and backups that shrank
- **Each project:** what was saved and what failed
- **Errors**, grouped, with a suggested fix
- **Changes** since the previous backup
- **The full log** of each backup, with search and download
- **Search** across saved items and checks
- **[Alerts](./alerts)** by email, Teams and webhook

## Preview

These pictures show the current dashboard with made-up data. It follows your light or dark setting. Use the **Light** and **Dark** buttons to see both. The layout is meant to feel familiar if you use Azure DevOps. This is an independent project. It is not made, endorsed or supported by Microsoft. Azure DevOps is a Microsoft trademark.

### Overview

<DashboardShot page="overview" alt="Overview: backup health, a trend chart and recent backups" />

### One backup

<DashboardShot page="backup" alt="One backup: errors, size, time taken and the result for each project" />

### Errors

<DashboardShot page="errors" alt="Errors: grouped, with a suggested fix" />

### Full log

<DashboardShot page="log" alt="Log: every message, with search and download" />

### Alerts

<DashboardShot page="alerts" alt="Alerts: channels in use and a test button" />

## Next Steps

- [Setup & Deployment](./setup) - install and configure the dashboard
- [Alerts](./alerts) - email, Teams and webhooks
- [API Reference](./api) - available HTTP endpoints
