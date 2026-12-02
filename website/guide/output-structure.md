# Output Structure

Backups are written to a timestamped directory under the output root. The structure is organised by host, organisation, and timestamp.

```
ado-backup/{host}/{org}/{YYYYMMDDTHHMMSSZ}/
  org/
    users.json  groups.json  memberships.json  service_principals.json
    agent_pools.json  service_hooks.json  notification_subscriptions.json
    processes.json  processes/{process}/
    permissions/security_namespaces.json  permissions/acls/{namespace}.json
    artifacts/                        # organisation-wide feeds
  projects/{project}/
    metadata/       project, teams, areas, iterations, team_members/
    git/            repos, policies, {repo}/ (mirror), {repo}_branches, {repo}_tags
    pull_requests/  {repo}/pull_requests.json, {repo}/{id}/
    boards/         work_items/, teams/{team}/, queries, tags, deleted_work_items
    pipelines/      pipelines, definitions/, release_definitions/, variable_groups,
                    service_connections, runs_index, logs/{run}/
    artifacts/      feeds, feed_{name}_*.json, files/ (with --package-files)
    dashboards/     dashboards.json, {name}_{id}.json
    wikis/          wikis.json, wiki_{name}_pages.json, {name}.git/
    test_plans/     plans, {plan id}/
  _indexes/
    manifest.json  inventory.json  errors.jsonl  verification_report.json
```

If a name has characters that are unsafe in a path, they become `_` and a short code is added. This stops `A B` and `A_B` sharing a folder.

With `--compress all`, `{timestamp}.tar.gz` is written and `_indexes/` stays beside it.

## Index Files

The `_indexes/` directory contains metadata about the backup run:

### `manifest.json`

Records backup start/end timestamps, total entity and error counts, and any limits that were applied (`max_items`, `since`, components).

### `inventory.json`

Lists every exported file with its SHA-256 checksum, computed at write time. You can use it to see if a file changed later. Repositories and other files saved outside the list have no checksum here.

### `errors.jsonl`

One JSON record per error encountered during the backup. Each record includes a timestamp, category, entity name, and error message. PAT values are scrubbed from error messages before persisting.

### `verification_report.json`

Written only when `--verify` is used. Contains pass/fail/skip results for each sampled item. See [Integrity & Verification](../reference/verification) for details.
