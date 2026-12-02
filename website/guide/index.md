# Introduction

<!--@include: ../parts/beta.md-->

ADO Backup Utility (`ado-backup`) is a command-line backup tool. It copies Azure DevOps data to disk using Azure CLI and Git. Package files are downloaded over HTTPS.

`ado-restore` puts Git repositories and project wikis back into empty repositories. Other data is saved as JSON or files for you to keep and use.

## Features

- **Wide coverage:** repositories, pull requests, work items, pipelines, artifacts, wikis, test plans, dashboards, users and permissions. See [the full list](/reference/components). [Code](/reference/claims#coverage)
- **Full Git copies:** mirror clones with every branch, tag and commit, plus Git LFS files. [Code](/reference/claims#git-copies)
- **Work item detail:** fields, links, comments, full history and attachments. Also saves deleted items that are still in the recycle bin, without their full history. [Code](/reference/claims#work-items)
- **Complete lists:** reads every page of results, and reports an error rather than saving a shortened list. [Code](/reference/claims#complete-lists)
- **Handles busy servers:** retries failed requests, waiting longer each time. [Code](/reference/claims#retries)
- **Clear errors:** records failed requests, keeps going, and exits with an error code. [Code](/reference/claims#errors-recorded)
- **Removes secrets:** blanks out known secret fields in saved JSON. Personal data is kept. [Code](/reference/claims#secret-names)
- **Checks its work:** records a SHA-256 checksum for each listed file. `--verify` compares random samples with Azure DevOps. [Code](/reference/claims#checksums)
- **Restores Git and wikis:** checks first, needs an empty repository, then compares every branch and tag. [Code](/reference/claims#restore)
- **Runs on a schedule:** samples for Azure Pipelines and GitHub Actions, with Azure Blob Storage and AWS S3. [Code](/reference/claims#schedules)
- **Dashboard and alerts:** backup health, errors and changes, with email, Teams and webhook alerts. [Code](/reference/claims#dashboard)
- **Easy to set up:** Python, Azure CLI and Git. The backup tool needs no extra Python packages (PyYAML is optional). [Code](/reference/claims#no-packages)

## Quick Start

Start with a small project and a read-only token. This skips organisation and permission data, which need more access.

```bash
export AZURE_DEVOPS_ORG_URL="https://dev.azure.com/your-org"
export AZURE_DEVOPS_EXT_PAT="your-read-only-token"
export PYTHONPATH=src

python src/cli.py --projects "YourTestProject" --exclude org,permissions --verify
```

## What's Next

- [Help Test the Beta](./testing) - what to try and how to report it
- [Installation & Prerequisites](./installation) - set up your environment
- [Authentication](./authentication) - configure pipeline identity or PAT access
- [Configuration](./configuration) - learn all CLI flags, env vars, and YAML options
- [Output Structure](./output-structure) - understand the backup directory layout
- [CI/CD Examples](./ci-cd) - sample pipeline definitions
