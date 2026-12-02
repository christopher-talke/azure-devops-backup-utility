# Alerts

Use **Send a test alert** after setup to check that messages arrive.

Every hour the dashboard checks your backups. It sends an alert when:

- a backup fails, stops early or was not uploaded
- a backup is overdue
- a backup has errors, shrinks a lot or loses a project
- the dashboard cannot read backup storage
- a backup is healthy again

You get one message per change, plus a daily reminder while a backup is failing. If one channel is down, only that channel is retried an hour later. Files still being uploaded are ignored for two hours.

The hourly check runs inside the Function App, so it cannot report that the app itself is stopped. Add an Azure Monitor availability or Function failure alert for that.

Set these as Function App settings. Use [Key Vault references](https://learn.microsoft.com/en-us/azure/app-service/app-service-key-vault-references) for passwords and web addresses, because anyone with a Teams or webhook address can post to it.

| Setting | Meaning |
|---|---|
| `BACKUP_MAX_AGE_HOURS` | A backup older than this is overdue. Default `192` (8 days). Use `36` for daily backups |
| `DASHBOARD_URL` | Dashboard address, used for links in messages |

## Email

| Setting | Meaning |
|---|---|
| `ALERT_EMAIL_TO` | One or more addresses, separated by commas |
| `ALERT_EMAIL_FROM` | Sender address |
| `ALERT_SMTP_HOST` | Email server, for example `smtp.azurecomm.net` |
| `ALERT_SMTP_PORT` | Default `587`. Use `465` for implicit TLS |
| `ALERT_SMTP_USER`, `ALERT_SMTP_PASSWORD` | Sign-in details |

The connection to the email server must be encrypted. Microsoft plans to retire password sign-in for Exchange Online, so we suggest [Azure Communication Services](https://learn.microsoft.com/en-us/azure/communication-services/quickstarts/email/send-email-smtp/smtp-authentication).

## Teams

In the Teams **Workflows** app, create a workflow that posts to a channel when a webhook request is received. Put its address in `ALERT_TEAMS_URL`. Add a co-owner so it keeps working if someone leaves.

Choose the option that lets anyone with the address trigger the workflow. Old Office 365 connector addresses [were retired in May 2026](https://learn.microsoft.com/en-us/microsoftteams/platform/webhooks-and-connectors/how-to/connectors-using).

## Webhook

Set `ALERT_WEBHOOK_URL` (must be `https://`). It receives a JSON POST:

```json
{"version": 1, "event": "failed", "title": "Backup failed", "organisation": "contoso",
 "status": "failed", "reasons": ["The backup files were not uploaded"],
 "latest_backup": "20261129T020000Z", "link": "https://..."}
```

`event` is `failed`, `warning`, `recovered` or `test`. Redirects are refused.

Set `ALERT_WEBHOOK_SECRET` to sign each request. `X-Backup-Signature` is `sha256=` and the HMAC-SHA256 of `{X-Backup-Timestamp}.{body}`. Check it, and refuse old timestamps.

## Test it

Press **Send a test alert** on the dashboard's **Alerts** page.
