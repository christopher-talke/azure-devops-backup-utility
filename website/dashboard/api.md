# Dashboard API Reference

Every address needs a signed-in user. All are read-only, except the test alert.

`{run}` is `{host}/{org}/{timestamp}`, for example `dev.azure.com/myorg/20260410T020000Z`.

| Method | Address | Result | Options |
|---|---|---|---|
| GET | `/api/overview` | Status of each organisation, and alert setup | |
| GET | `/api/backups` | Backups, newest first | `limit` (max 200), `offset`, `org`, `status` |
| GET | `/api/backups/{run}` | One backup | |
| GET | `/api/backups/{run}/errors` | Errors, and repeated errors grouped | `q`, `category`, `limit`, `offset` |
| GET | `/api/backups/{run}/inventory` | Saved items | `q`, `category`, `limit`, `offset` |
| GET | `/api/backups/{run}/verification` | Check results. `exists` is false if none were run | `q`, `status`, `limit`, `offset` |
| GET | `/api/backups/{run}/log` | The full log. `exists` is false if there is none, `cut` is true if only the newest part is shown | `q`, `level`, `limit`, `offset`, `download=1` |
| GET | `/api/backups/{run}/changes` | Differences from the previous backup | |
| POST | `/api/alerts/test` | Sends a test alert. Needs header `X-Requested-With: ado-backup-dashboard` | |

Lists return `{"total": 900, "rows": [...]}`. Add `refresh=1` to skip the five-minute cache.

| Code | Meaning |
|---|---|
| 401 | Not signed in, or sign-in is not turned on |
| 404 | No such backup or file |
| 502 | Backup storage could not be read |

## How status is decided

| Status | When |
|---|---|
| Failed | Unfinished, no summary, no or empty backup files, nothing saved, at least 10% of items had errors, a check did not match, or overdue |
| Warning | Any other errors, 20% smaller than usual, a project disappeared, checks could not run, or `--max-items` was used |
| Healthy | None of these |

"Healthy" does not prove that a restore will work, so [test a restore](../guide/restore) now and then.

"Usual" is the middle value of the last five finished backups with the same settings.
