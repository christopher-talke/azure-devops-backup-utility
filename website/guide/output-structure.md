# Output Structure

Backups are written to a timestamped directory under the output root. The structure is organised by host, organisation, and timestamp.

Click through a backup below. Pick a zip setting to see what changes.

<FolderTree />

::: details Plain text version
<!--@include: ../parts/generated/tree.md-->
:::

A test compares this list with the files a real run writes.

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

### `log.jsonl`

The full log, at the most detail, whatever `--verbose` is set to. Each line is one message with its time, level and source. The dashboard shows it under **Log**. The token and common kinds of secret are removed, but names and error text are kept.

### `verification_report.json`

Written only when `--verify` is used. Contains pass/fail/skip results for each sampled item. See [Integrity & Verification](../reference/verification) for details.
