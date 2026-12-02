# ADO Backup Utility

> [!WARNING]
> **Early access beta.** This is a free, open source tool made with AI (Anthropic's Claude). The code has been reviewed by AI and its automated tests pass, but it still needs testing on real Azure DevOps organisations. There is no guarantee or support, and you run it yourself, so keep another backup. [Help test it](website/guide/testing.md) or [report a result](https://github.com/christopher-talke/azure-devops-backup-utility/issues/new/choose).

A command-line backup tool for Azure DevOps. It copies Azure DevOps data to disk using Azure CLI and Git. Package files are downloaded over HTTPS.

`ado-restore` puts Git repositories and project wikis back into empty repositories. Other data is saved as JSON or files for you to keep and use.

## Features

- **Wide coverage:** repositories, pull requests, work items, pipelines, artifacts, wikis, test plans, dashboards, users and permissions. See [the full list](website/reference/components.md). [Code](https://christopher-talke.github.io/azure-devops-backup-utility/reference/claims#coverage)
- **Full Git copies:** mirror clones with every branch, tag and commit, plus Git LFS files. [Code](https://christopher-talke.github.io/azure-devops-backup-utility/reference/claims#git-copies)
- **Work item detail:** fields, links, comments, full history and attachments. Also saves deleted items that are still in the recycle bin, without their full history. [Code](https://christopher-talke.github.io/azure-devops-backup-utility/reference/claims#work-items)
- **Complete lists:** reads every page of results, and reports an error rather than saving a shortened list. [Code](https://christopher-talke.github.io/azure-devops-backup-utility/reference/claims#complete-lists)
- **Handles busy servers:** retries failed requests, waiting longer each time. [Code](https://christopher-talke.github.io/azure-devops-backup-utility/reference/claims#retries)
- **Clear errors:** records failed requests, keeps going, and exits with an error code. [Code](https://christopher-talke.github.io/azure-devops-backup-utility/reference/claims#errors-recorded)
- **Removes secrets:** blanks out known secret fields in saved JSON. Personal data is kept. [Code](https://christopher-talke.github.io/azure-devops-backup-utility/reference/claims#secret-names)
- **Checks its work:** records a SHA-256 checksum for each listed file. `--verify` compares random samples with Azure DevOps. [Code](https://christopher-talke.github.io/azure-devops-backup-utility/reference/claims#checksums)
- **Restores Git and wikis:** checks first, needs an empty repository, then compares every branch and tag. [Code](https://christopher-talke.github.io/azure-devops-backup-utility/reference/claims#restore)
- **Runs on a schedule:** samples for Azure Pipelines and GitHub Actions, with Azure Blob Storage and AWS S3. [Code](https://christopher-talke.github.io/azure-devops-backup-utility/reference/claims#schedules)
- **Dashboard and alerts:** backup health, errors and changes, with email, Teams and webhook alerts. [Code](https://christopher-talke.github.io/azure-devops-backup-utility/reference/claims#dashboard)
- **Easy to set up:** Python, Azure CLI and Git. The backup tool needs no extra Python packages (PyYAML is optional). [Code](https://christopher-talke.github.io/azure-devops-backup-utility/reference/claims#no-packages)

## Dashboard Preview

Shown with sample data.

| Light | Dark |
|---|---|
| ![Dashboard overview in light mode](website/public/images/dashboard-overview-light.png) | ![Dashboard overview in dark mode](website/public/images/dashboard-overview-dark.png) |

## Prerequisites

| Requirement | Version |
|---|---|
| Python | >= 3.9 |
| Azure CLI | >= 2.30 |
| Azure DevOps CLI extension | Auto-installed if missing |
| Git | Any recent version |
| Git LFS | Only if a repository uses it |

## Quick Start

Start with a small project and a read-only token.

```bash
export AZURE_DEVOPS_ORG_URL="https://dev.azure.com/your-org"
export AZURE_DEVOPS_EXT_PAT="your-read-only-token"

PYTHONPATH=src python src/cli.py --projects "YourTestProject" --exclude org,permissions --verify
```

## Documentation

Full documentation is at **[christopher-talke.github.io/azure-devops-backup-utility](https://christopher-talke.github.io/azure-devops-backup-utility/)**:

- [Installation & Prerequisites](https://christopher-talke.github.io/azure-devops-backup-utility/guide/installation)
- [Authentication (Pipeline Identity + PAT)](https://christopher-talke.github.io/azure-devops-backup-utility/guide/authentication)
- [Configuration (CLI flags, env vars, YAML)](https://christopher-talke.github.io/azure-devops-backup-utility/guide/configuration)
- [Output Structure](https://christopher-talke.github.io/azure-devops-backup-utility/guide/output-structure)
- [CI/CD Examples](https://christopher-talke.github.io/azure-devops-backup-utility/guide/ci-cd)
- [Backup Components](https://christopher-talke.github.io/azure-devops-backup-utility/reference/components)
- [Transparency: what it depends on, and proof for each claim](https://christopher-talke.github.io/azure-devops-backup-utility/reference/transparency)
- [Security & Redaction](https://christopher-talke.github.io/azure-devops-backup-utility/reference/security)
- [Integrity & Verification](https://christopher-talke.github.io/azure-devops-backup-utility/reference/verification)
- [Dashboard](https://christopher-talke.github.io/azure-devops-backup-utility/dashboard/)

## CI/CD Examples

Sample pipelines are in the [`examples/`](examples/) folder for Azure Pipelines and GitHub Actions, with upload targets for build artifacts, Azure Blob Storage, and AWS S3.

## Contributing

**The best way to help is to [test the beta](website/guide/testing.md).**

See [DEVELOPMENT.md](DEVELOPMENT.md) for development setup, architecture, testing, and contribution guidelines.

## No Guarantees or Support

This is an independent project. It is not made, endorsed or supported by Microsoft. Azure DevOps is a Microsoft trademark.

This project is provided as it is. You run it yourself and are responsible for the result. Opening an issue does not mean you will get a reply or a fix.

## Licence

MIT - See [LICENSE](LICENSE).
