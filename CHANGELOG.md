# Changelog

## Unreleased

Early access beta. Automated tests pass, but this version has not yet been run against a live Azure DevOps organisation.

### Upgrade notes

- **Folder names:** names with unsafe characters now end in a short code, so `A B` and `A_B` no longer share a folder.
- **Permissions** moved to `org/permissions/` and are saved once for the whole organisation.
- **`pat_tokens` is no longer saved.** That API needs an interactive Entra sign-in.
- **Dashboard sign-in:** it refuses every request until App Service authentication is on. Its API addresses changed, and it needs Python 3.10 or newer.
- **Exit codes:** `1` for backup errors, `2` for bad settings or a verification problem, `130` when interrupted.

### Added

- `ado-restore`: restores Git repositories and project wikis into empty repositories. It only checks unless `--apply` is given.
- Git LFS files, full pipeline definitions, deleted work items, boards for every team, processes, service hooks and delivery plans.
- `--package-files`: downloads NuGet, npm, Python, Maven and Universal package files.
- Dashboard: health status with reasons, overdue and shrinking backups, results per project, grouped errors, changes, search, pages and dark mode.
- Alerts by email, Teams and webhook.
- Backup summary per project, and a record of whether the run finished.
- Contract tests that run a whole backup against routes published by Azure DevOps.
- Test workflow, Dependabot settings, beta test form and Help Test page.

### Fixed

- Requests for permissions, group members, service connections, variable groups, teams, work items and pull requests that were wrong or failed.
- Access list names were blanked out, which made permission backups unusable.
- Lists that could be cut short now report an error.
- Dashboard no longer shows "No errors recorded" when errors fail to load.
- Dashboard no longer mixes up two backups after quick clicks.
- GitHub Blob Storage sample now uploads to the folder the dashboard reads.
- `--compress all` keeps `_indexes/` readable.
- Sample settings no longer stop at 500 items.

### Security

- Updated website packages with known security holes.
- Dashboard requires sign-in and sends strict browser security headers.
- Package downloads never pass the token on to another host.

### Changed

- The 11 mock tests that expected the old, wrong requests were replaced by contract tests.
- Website and docs now match the code, with an early access notice. Each main request links to its Microsoft REST 7.2 page.
