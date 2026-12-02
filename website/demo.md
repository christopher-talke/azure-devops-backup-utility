# Demo

The dashboard picture shows made-up data.

## Example Output

This is what the tool printed in our automated test. The test uses a pretend Azure DevOps with one small project, so every step takes about 0 seconds.

```
08:53:51 [INFO] orchestrator: Backup started at 20261202T215351Z
08:53:51 [INFO] orchestrator: Organisation: https://dev.azure.com/o
08:53:51 [INFO] orchestrator: Output root : ado-backup/dev.azure.com/o/20261202T215351Z
08:53:51 [INFO] orchestrator: Components  : artifacts, boards, dashboards, git, org, permissions, pipelines, projects, pull_requests, testplans, wikis
08:53:51 [INFO] scopes.org: Backing up organisation-level data …
08:53:51 [INFO] orchestrator: Started permissions for 'organisation'
08:53:51 [INFO] orchestrator: Finished permissions for 'organisation' in 0.0s
08:53:51 [INFO] orchestrator: Started artifacts for 'organisation'
08:53:51 [INFO] orchestrator: Finished artifacts for 'organisation' in 0.0s
08:53:51 [INFO] orchestrator: Found 1 project(s) to back up
08:53:51 [INFO] orchestrator: Processing project 'My Proj' …
08:53:51 [INFO] orchestrator: Started projects for 'My Proj'
08:53:51 [INFO] orchestrator: Finished projects for 'My Proj' in 0.0s
08:53:51 [INFO] orchestrator: Started git for 'My Proj'
08:53:51 [INFO] orchestrator: Finished git for 'My Proj' in 0.0s
08:53:51 [INFO] orchestrator: Started boards for 'My Proj'
08:53:51 [INFO] orchestrator: Finished boards for 'My Proj' in 0.0s
08:53:51 [INFO] orchestrator: Started pipelines for 'My Proj'
08:53:51 [INFO] orchestrator: Finished pipelines for 'My Proj' in 0.0s
08:53:51 [INFO] orchestrator: Started pull_requests for 'My Proj'
08:53:51 [INFO] orchestrator: Finished pull_requests for 'My Proj' in 0.0s
08:53:51 [INFO] orchestrator: Started artifacts for 'My Proj'
08:53:51 [INFO] orchestrator: Finished artifacts for 'My Proj' in 0.0s
08:53:51 [INFO] orchestrator: Started dashboards for 'My Proj'
08:53:51 [INFO] orchestrator: Finished dashboards for 'My Proj' in 0.0s
08:53:51 [INFO] orchestrator: Started wikis for 'My Proj'
08:53:51 [INFO] orchestrator: Finished wikis for 'My Proj' in 0.0s
08:53:51 [INFO] orchestrator: Started testplans for 'My Proj'
08:53:51 [INFO] orchestrator: Finished testplans for 'My Proj' in 0.0s
08:53:51 [INFO] inventory: Manifest written: 78 entities, 0 errors
08:53:51 [INFO] orchestrator: ============================================================
08:53:51 [INFO] orchestrator: Backup complete: 78 entities, 0 errors
08:53:51 [INFO] orchestrator: Output: ado-backup/dev.azure.com/o/20261202T215351Z
08:53:51 [INFO] orchestrator: Finished with exit code 0
```

The [saved log](./guide/output-structure#log-jsonl) has more detail than this.

## Dashboard Preview

The optional [dashboard](./dashboard/):

![Dashboard Preview](./public/images/dashboard-preview.png)

## What to Expect

After a run, you'll find a structured directory tree with:

- **Mirror clones** of your Git repositories
- **JSON exports** of work items, pipelines, PRs, and other entities
- **SHA-256 checksums** for files in the inventory
- **A manifest** with timing, entity counts, and any errors encountered

See the [Output Structure](./guide/output-structure) page for the full directory layout.
