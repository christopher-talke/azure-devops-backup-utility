# Security & Redaction

<!--@include: ../parts/generated/stamp.md-->

Known secret fields in saved JSON are removed. Git history, attachments, package files, logs and free text are saved as they are, and the tool does not encrypt backups. Keep them in private, encrypted storage.

::: danger Personal data is not removed
Names, email addresses, comments and access lists are saved. There is no setting to remove them.
:::

## Your token

- It is passed to Git and Azure CLI in environment variables, not command arguments. [Git code](src:azcli.git_env) · [Azure CLI code](src:orchestrator._run)
- Git gets it through `GIT_CONFIG_COUNT`, `GIT_CONFIG_KEY_0` and `GIT_CONFIG_VALUE_0`, so it is not saved in the Git settings on disk. [Code](src:azcli.git_env)
- It is removed from errors saved to `errors.jsonl`. Only the exact token text is found, not encoded copies. [Code](src:inventory.Inventory.add_error)
- It, its encoded forms and common kinds of secret are removed from the saved log. Names and error text are kept. [Code](src:runlog.scrub)
- It is removed from package downloads that move to another host. [Code](src:azcli._NoAuthRedirect)

## What is blanked out

Matching values become `***REDACTED***` [before JSON is saved](src:export.Exporter.save). [The function that does it](src:redact.redact_dict).

### Field names

Capital letters do not matter. [The list in the code](src:redact.SENSITIVE_KEYS):

<!--@include: ../parts/generated/secret-names.md-->

### Paths

Counted from the top of each saved item. [The list in the code](src:redact.SENSITIVE_PATHS):

<!--@include: ../parts/generated/secret-paths.md-->

### Marked as secret

If an object has `isSecret`, `issecret` or `is_secret` set to true, its `value` is blanked out. [Code](src:redact._has_secret_sibling)

## What is not blanked out

- Personal data. [The function has no rule for it](src:redact.redact_dict)
- Secrets in fields with other names, such as a webhook address in a service hook. [Where service hooks are saved](src:scopes.org.backup_org)
- Secrets in Git history, attachments, package files, logs, descriptions and comments. [Where Git is copied](src:azcli.git_clone) · [Where files are downloaded](src:azcli.download_binary)
- Access list `token` fields. They name the protected object and are not secrets. [Code](src:scopes.permissions.backup_permissions)

## Files

- JSON folders are set to `0700` (your user only) on Linux and macOS. Parent folders you own are changed too. [Code](src:writers._secure_mkdir)
- Names from Azure DevOps are cleaned so they cannot write outside the backup folder. [Code](src:paths.safe_name)
- An `output_dir` that contains `..` is refused. [Code](src:config.BackupConfig.validate)
- An archive's file list is read back before the original folder is deleted. [Code](src:compress.compress_directory)

## Changes to your computer

- Azure CLI's default organisation and project are changed, and stay changed. [Code](src:azcli.configure_defaults)
- The newest Azure DevOps extension is installed if it is missing. [Code](src:azcli.ensure_devops_extension)
