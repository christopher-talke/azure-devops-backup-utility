# Installation & Prerequisites

<!--@include: ../parts/beta.md-->

## Before You Install

1. Pick a small project to start with.
2. Review the code if your workplace needs it.
3. Make a read-only token. It can read **every** project you can see, not only the test one.
4. Keep your current backup running.
5. Plan to run and look after it yourself.

## Requirements

| Requirement | Version |
|---|---|
| Python | >= 3.9 |
| Azure CLI | >= 2.30 |
| Azure DevOps CLI extension | Auto-installed if missing |
| Git LFS | Needed only if a repository uses it |
| Git | Any recent version |

The tool needs **no extra Python packages**. If PyYAML is installed, it is used to read settings. See [everything it depends on](/reference/dependencies).

## Installation

### Option 1: Run directly (no install)

```bash
git clone https://github.com/christopher-talke/azure-devops-backup-utility.git
cd azure-devops-backup-utility

export PYTHONPATH=src
python src/cli.py --help
```

### Option 2: Install as a package

```bash
git clone https://github.com/christopher-talke/azure-devops-backup-utility.git
cd azure-devops-backup-utility

pip install -e .
ado-backup --help
```

## Azure CLI Setup

The tool requires the Azure CLI with the DevOps extension. If the extension is not installed, the tool will attempt to install the newest version automatically.

To install manually:

```bash
az extension add --name azure-devops
```

Verify your setup:

```bash
az --version        # Should be >= 2.30
az devops --help    # Should show DevOps commands
git --version       # Any recent version
python --version    # Should be >= 3.9
```

## Next Steps

Follow [the first test](./testing#a-first-test), then [tell us what happened](./testing#tell-us-what-happened).

Once your environment is ready, [configure authentication](./authentication) to connect to your Azure DevOps organisation.
