# Dashboard

"Healthy" means no problems were found in the backup records. Test a restore now and then too.

A lightweight Azure Function that reads backup metadata from Azure Blob Storage and presents it in a simple web UI.

Administrators can quickly review backup health, errors, inventory, and verification results without downloading or decompressing archives.

It never changes or downloads your backups. It reads the `_indexes/` files and checks that the backup files were uploaded.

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

The picture shows made-up data. The layout is meant to feel familiar if you use Azure DevOps. This is an independent project. It is not made, endorsed or supported by Microsoft. Azure DevOps is a Microsoft trademark.

![ADO Backup Utility dashboard](../public/images/dashboard-preview.png)

## Next Steps

- [Setup & Deployment](./setup) - install and configure the dashboard
- [Alerts](./alerts) - email, Teams and webhooks
- [API Reference](./api) - available HTTP endpoints
