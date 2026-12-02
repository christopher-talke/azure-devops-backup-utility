# Security & Redaction

Known secret fields in saved JSON are removed. Git history, attachments, package files, logs and free text are saved as they are, and the tool does not encrypt backups. Keep them in private, encrypted storage.

## Credential Handling

- The PAT is passed to Git and Azure CLI through environment variables, not command arguments
- Git clone authentication uses `GIT_CONFIG_COUNT` / `GIT_CONFIG_KEY` / `GIT_CONFIG_VALUE` environment variables with Base64-encoded Basic auth, so it stays out of `argv` and the git config on disk
- Error messages written to `errors.jsonl` are scrubbed of PAT values before persisting (both at the orchestrator level and within each scope module)

## Field Redaction

Fields matching the following names (case-insensitive) are replaced with `***REDACTED***`:

`password`, `secret`, `token`, `privatekey`, `private_key`, `certificate`, `apikey`, `api_key`, `accesstoken`, `access_token`, `connectionstring`, `connection_string`, `securefileid`, `client_secret`, `clientsecret`, `sas_token`, `sastoken`, `encrypted_value`, `encryptedvalue`, `credentials`, `subscription_key`, `subscriptionkey`

## Path Redaction

The following dot-separated JSON paths are redacted:

- `authorization.parameters`
- `configuration.value`
- `data.accesstoken`

## Contextual Redaction

Objects containing `"isSecret": true` (or `issecret`, `is_secret`) have their `value` field redacted automatically. This catches Azure DevOps variable group secrets where the key name is generic.

## Exceptions

- Access list `token` fields are kept. They name the protected object and are not secrets.
- Package downloads use HTTPS directly. The PAT is removed when a download moves to another host.

## Output Hardening

- Backup directories are created with `0700` permissions on Unix systems
- File names derived from API data are sanitised to prevent path traversal (`..` is stripped)
- The `output_dir` config value is validated to reject `..` path components
- Compression operations verify the archive is readable before deleting the source directory
