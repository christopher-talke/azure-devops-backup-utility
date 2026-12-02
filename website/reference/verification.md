# Integrity & Verification

Samples are chosen at random, so a pass covers those items and not the whole backup.

## File Integrity

- Each file recorded in `inventory.json` includes a `sha256` checksum. Folders, such as cloned repositories, do not. [Code](src:inventory.Inventory.add)
- The `manifest.json` records timing, entity counts, error counts, and any limits applied. [Code](src:inventory.Inventory.write)
- The full log of every run is saved in `log.jsonl`. [Code](src:runlog.saved_log)
- Archives are verified (member listing read back) before the uncompressed source is removed. [Code](src:compress.compress_directory)
- Errors are tracked in `errors.jsonl` with timestamps and PAT scrubbing. [Code](src:inventory.Inventory.add_error)

## Live Verification

When `--verify` is passed, the tool samples `--verify-samples` items (default 3) per category per project after backup completes and compares them against the live ADO instance.

### Verification Checks

| Category | Check |
|----------|-------|
| [git](src:verify._verify_git) | HEAD SHA of default branch matches live |
| [boards](src:verify._verify_work_items) | `System.Rev` matches live work item |
| [pipelines](src:verify._verify_pipelines) | `revision` field matches live build definition |
| [pull_requests](src:verify._verify_pull_requests) | `status` field matches live PR |
| [wikis](src:verify._verify_wikis) | Pages file is non-empty |
| [artifacts](src:verify._verify_artifacts) | Package count matches live feed |
| [dashboards](src:verify._verify_dashboards) | Dashboard ID exists in live instance |
| [testplans](src:verify._verify_testplans) | Test plan ID exists in live instance |

### Behaviour

- Items modified after the backup started are automatically skipped. [Code](src:verify._is_fresh)
- Results are written to `_indexes/verification_report.json`. [Code](src:verify._write_report)
- Exit code is `2` on any verification failure (as opposed to `0` for success or `1` for backup errors). [Code](src:orchestrator._run)

### Usage

```bash
# Verify with default 3 samples per category
python src/cli.py --verify

# Verify with more samples to check more items
python src/cli.py --verify --verify-samples 10
```

The verification report includes per-item results with status (`pass`, `fail`, `skip` or `error`).
