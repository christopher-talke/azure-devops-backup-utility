# Backup Components

This page lists what the tool saves. The requests were compared with Microsoft's REST 7.2 docs and the routes Azure DevOps publishes.

Every row links to the Azure DevOps REST 7.2 page for that data. Everything is on by default, except package files.

## Organisation

| Data | Request | Reference |
|---|---|---|
| Users, groups, service principals | graph users / groups / serviceprincipals | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/graph/users/list?view=azure-devops-rest-7.2) |
| Group members | graph memberships, per group, direction=down | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/graph/memberships/list?view=azure-devops-rest-7.2) |
| Agent pools | distributedtask pools | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/distributedtask/pools/get-agent-pools?view=azure-devops-rest-7.2) |
| Service hooks | hooks subscriptions | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/hooks/subscriptions/list?view=azure-devops-rest-7.2) |
| Notifications | notification subscriptions | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/notification/subscriptions/list?view=azure-devops-rest-7.2) |
| Processes | processes processes | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/processes/processes/list?view=azure-devops-rest-7.2) |
| Work item types, fields, behaviors, rules | processes workItemTypes / fields / behaviors / rules | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/processes/work-item-types/list?view=azure-devops-rest-7.2) |

## Permissions

| Data | Request | Reference |
|---|---|---|
| Security namespaces | security securitynamespaces | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/security/security-namespaces/query?view=azure-devops-rest-7.2) |
| All access lists | security accesscontrollists, per namespace | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/security/access-control-lists/query?view=azure-devops-rest-7.2) |

## Projects

| Data | Request | Reference |
|---|---|---|
| Projects | `az devops project list` / `show` | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/core/projects/list?view=azure-devops-rest-7.2) |
| Teams | `az devops team list` | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/core/teams/get-teams?view=azure-devops-rest-7.2) |
| Team members | core members | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/core/teams/get-team-members-with-extended-properties?view=azure-devops-rest-7.2) |
| Areas, iterations | wit classificationNodes | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/wit/classification-nodes/get?view=azure-devops-rest-7.2) |

## Git

| Data | Request | Reference |
|---|---|---|
| Repositories | `az repos list`, then `git clone --mirror` and Git LFS | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/git/repositories/list?view=azure-devops-rest-7.2) |
| Branches, tags | git refs | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/git/refs/list?view=azure-devops-rest-7.2) |
| Policies | policy configurations | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/policy/configurations/list?view=azure-devops-rest-7.2) |

## Pull requests

| Data | Request | Reference |
|---|---|---|
| Pull requests | git pullRequests, filtered by repository | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/git/pull-requests/get-pull-requests?view=azure-devops-rest-7.2) |
| Threads | git pullRequestThreads | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/git/pull-request-threads/list?view=azure-devops-rest-7.2) |
| Work items | git pullRequestWorkItems | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/git/pull-request-work-items/list?view=azure-devops-rest-7.2) |
| Labels | git pullRequestLabels | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/git/pull-request-labels/list?view=azure-devops-rest-7.2) |
| Iterations | git pullRequestIterations | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/git/pull-request-iterations/list?view=azure-devops-rest-7.2) |

## Boards

| Data | Request | Reference |
|---|---|---|
| Work item IDs | wit wiql | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/wit/wiql/query-by-wiql?view=azure-devops-rest-7.2) |
| Work items | wit workItemsBatch | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/wit/work-items/get-work-items-batch?view=azure-devops-rest-7.2) |
| Revisions | wit revisions | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/wit/revisions/list?view=azure-devops-rest-7.2) |
| Comments | wit comments | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/wit/comments/get-comments?view=azure-devops-rest-7.2) |
| Attachments | wit attachments | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/wit/attachments/get?view=azure-devops-rest-7.2) |
| Deleted work items | wit recyclebin | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/wit/recyclebin/get-deleted-work-items?view=azure-devops-rest-7.2) |
| Queries | wit queries, every level | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/wit/queries/list?view=azure-devops-rest-7.2) |
| Tags | wit tags | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/wit/tags/list?view=azure-devops-rest-7.2) |
| Boards for every team | work boards | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/work/boards/get?view=azure-devops-rest-7.2) |
| Team settings | work teamsettings | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/work/teamsettings/get?view=azure-devops-rest-7.2) |
| Sprints | work iterations | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/work/iterations/list?view=azure-devops-rest-7.2) |
| Capacity | work capacities | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/work/capacities/get-capacities-with-identity-ref-and-totals?view=azure-devops-rest-7.2) |

## Pipelines

| Data | Request | Reference |
|---|---|---|
| Full pipeline definitions | build definitions | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/build/definitions/get?view=azure-devops-rest-7.2) |
| Runs | build builds | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/build/builds/list?view=azure-devops-rest-7.2) |
| Logs | build logs | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/build/builds/get-build-log?view=azure-devops-rest-7.2) |
| Classic releases | release definitions | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/release/definitions/get?view=azure-devops-rest-7.2) |
| Variable groups | distributedtask variablegroups | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/distributedtask/variablegroups/get-variable-groups?view=azure-devops-rest-7.2) |
| Queues | distributedtask queues | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/distributedtask/queues/get-agent-queues?view=azure-devops-rest-7.2) |
| Environments | distributedtask environments | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/environments/environments/list?view=azure-devops-rest-7.2) |
| Secure files (names only) | distributedtask securefiles | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/distributedtask/securefiles/get-secure-files?view=azure-devops-rest-7.2) |
| Task groups | distributedtask taskgroups | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/distributedtask/taskgroups/list?view=azure-devops-rest-7.2) |
| Service connections (secrets removed) | serviceendpoint endpoints | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/serviceendpoint/endpoints/get-service-endpoints?view=azure-devops-rest-7.2) |

## Artifacts

| Data | Request | Reference |
|---|---|---|
| Feeds | packaging feeds | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/artifacts/feed-management/get-feeds?view=azure-devops-rest-7.2) |
| Feed permissions | packaging permissions | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/artifacts/feed-management/get-feed-permissions?view=azure-devops-rest-7.2) |
| Retention | packaging retentionpolicies | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/artifacts/retention-policies/get-retention-policy?view=azure-devops-rest-7.2) |
| Package versions | packaging packages | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/artifacts/artifact-details/get-packages?view=azure-devops-rest-7.2) |
| Package files (`--package-files`) | NuGet, npm, Python, Maven, Universal | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/artifactspackagetypes/nuget/download-package?view=azure-devops-rest-7.2) |

## Dashboards, wikis and test plans

| Data | Request | Reference |
|---|---|---|
| Dashboards and widgets | dashboard dashboards | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/dashboard/dashboards/get?view=azure-devops-rest-7.2) |
| Wikis | wiki wikis, then a Git clone | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/wiki/wikis/list?view=azure-devops-rest-7.2) |
| Wiki pages | wiki pages | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/wiki/pages/get-page?view=azure-devops-rest-7.2) |
| Test plans | testplan plans | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/testplan/test-plans/list?view=azure-devops-rest-7.2) |
| Test suites | testplan suites | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/testplan/test-suites/get-test-suites-for-plan?view=azure-devops-rest-7.2) |
| Test cases and points | testplan suitetestcase / testpoint | [docs](https://learn.microsoft.com/en-us/rest/api/azure/devops/testplan/suite-test-case/get-test-case-list?view=azure-devops-rest-7.2) |

## Not backed up

- Secret values, secure file contents and personal access tokens. Azure DevOps does not return the first two. The token API needs an interactive Entra sign-in.
- Test run results, build artifacts and Cargo package files.
- Repositories that are disabled. These are recorded as errors.
- Installed extensions, billing and audit logs.
