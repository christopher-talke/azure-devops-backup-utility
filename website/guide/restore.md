# Restoring

Try this with a new, empty repository first.

`ado-restore` puts a backed-up Git repository or project wiki into an **empty** repository.

```bash
# 1. Check only. Nothing is changed.
PYTHONPATH=src python src/restore.py BACKUP/projects/Proj/git/repo https://dev.azure.com/org/Proj/_git/new
# 2. Restore.
PYTHONPATH=src python src/restore.py BACKUP/projects/Proj/git/repo https://dev.azure.com/org/Proj/_git/new --apply
```

- The source can be a mirror folder, or its `.tar.gz` from `--compress repos`. [Code](src:restore._unpack)
- A target that already has branches or tags is refused. [Code](src:restore.restore)
- Branches, tags and LFS files are restored, then branches and tags are compared with the backup. [Code](src:restore.restore)
- Set `AZURE_DEVOPS_EXT_PAT` to a token with Code write access. [Code](src:restore.main)

Everything else is saved as JSON and must be rebuilt by hand. Do not count on secrets being in the backup, so keep those somewhere else.
