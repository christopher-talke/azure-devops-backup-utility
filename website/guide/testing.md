# Help Test the Beta

The code is written, reviewed by AI and tested automatically. The next step is real use on different Azure DevOps organisations, and you can help with one small project.

Testing is voluntary and there is no support service, but every report is useful.

## Before you start

- Use a **test project** with nothing private in it.
- Use a token that can **only read**. It can read every project you can see, so a test account is safest. Some organisation data needs more access, so expect errors there.
- Save the backup somewhere **private**. It can hold code, names, email addresses and logs.
- Check that your workplace allows it.
- Never test restore against a repository you care about.

## A first test

```bash
export AZURE_DEVOPS_ORG_URL="https://dev.azure.com/your-org"
export AZURE_DEVOPS_EXT_PAT="your-read-only-token"
export PYTHONPATH=src

python src/cli.py --projects "YourTestProject" --exclude org,permissions --verify
```

Feeds shared by the whole organisation are also read. Add `artifacts` to `--exclude` to skip them.

Then check:

1. Did it finish? What is in `_indexes/errors.jsonl`?
2. Do the counts match Azure DevOps?
3. Can you clone a saved repository, and does it have every branch and tag?
4. Open some work items. Are the fields, comments and attachments there?
5. Are any passwords, tokens or keys in the backup?

## What we need tested most

| Area | Why |
|---|---|
| A full run on a real organisation | The main thing left to prove |
| Git LFS | Needs a run with real LFS files |
| Wiki clones | Needs a check on Azure |
| Package downloads | Needs a run against real feeds |
| Permissions and organisation data | Need higher access |
| Large projects | Speed and Azure limits need measuring |
| Restore | Tested locally, next step is Azure |
| Dashboard | Tested locally, next step is Azure |
| Email and Teams alerts | Needs a check with real services |
| Windows and macOS | No results recorded |

## Tell us what happened

[Report a result](https://github.com/christopher-talke/azure-devops-backup-utility/issues/new/choose). **Reports that it worked help as much as bugs.**

Reports are public. Remove tokens, names, email addresses, web addresses and private project names. Do not attach a backup.

If you find a security problem, do not post the details. Open a report that says only "security problem". A reply is not guaranteed.

## When will it leave beta?

There is no promise or date. We want to see, on real organisations:

- full backups of different sizes, checked by hand
- repositories and wikis restored and compared
- each area in the table above
- no known way for a backup to lose data without reporting it
