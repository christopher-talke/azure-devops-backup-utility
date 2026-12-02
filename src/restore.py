"""Restore Git repositories and project wikis from a backup into EMPTY repositories.

Azure DevOps has no general restore API. Other data is kept as JSON for manual
rebuilding. Nothing is pushed unless --apply is given, and a target repository
that already has any branch or tag is always refused.

Example:
    python src/restore.py BACKUP/projects/Proj/git/repo https://dev.azure.com/org/Proj/_git/new --apply
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

import azcli


def _git(repo: Path, *args: str, env: dict[str, str], pat: str) -> str:
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env=env, timeout=7200)
    if result.returncode != 0:
        raise azcli.AzCliError(azcli._scrub_pat(f"git {args[0]} failed: {result.stderr.strip()}", pat))
    return result.stdout


def _refs(text: str) -> dict[str, str]:
    """Branches and tags only: Azure DevOps creates pull request refs itself."""
    pairs = (line.split() for line in text.splitlines())
    return {ref: sha for sha, ref in pairs
            if ref.startswith(("refs/heads/", "refs/tags/")) and not ref.endswith("^{}")}


def _unpack(archive: Path, folder: Path) -> Path:
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar.getmembers():
            target = (folder / member.name).resolve()
            if not (member.isfile() or member.isdir()) or folder.resolve() not in target.parents:
                raise azcli.AzCliError(f"Unsafe entry in archive: {member.name}")
        tar.extractall(folder)
    found = [p.parent for p in folder.glob("*/HEAD")]
    if len(found) != 1:
        raise azcli.AzCliError("Archive does not contain exactly one repository")
    return found[0]


def restore(source: Path, target: str, *, pat: str = "", apply: bool = False) -> int:
    """Push a backed-up mirror to an empty repository. Returns the number of refs."""
    env = azcli.git_env(target, pat)
    with tempfile.TemporaryDirectory() as tmp:
        repo = _unpack(source, Path(tmp)) if source.name.endswith(".tar.gz") else source
        if not (repo / "HEAD").exists():
            raise azcli.AzCliError(f"Not a repository mirror: {source}")
        _git(repo, "fsck", "--connectivity-only", env=env, pat=pat)
        local = _refs(_git(repo, "for-each-ref", "--format=%(objectname) %(refname)", env=env, pat=pat))
        if _git(repo, "ls-remote", target, env=env, pat=pat).strip():
            raise azcli.AzCliError("Target repository is not empty; refusing to change it")
        print(f"{len(local)} branches and tags {'to restore' if apply else 'would be restored'}")
        if not apply or not local:
            return len(local)
        if azcli._uses_lfs(repo):
            _git(repo, "lfs", "push", "--all", target, env=env, pat=pat)
        _git(repo, "push", "--no-verify", target, "refs/heads/*:refs/heads/*", "refs/tags/*:refs/tags/*", env=env, pat=pat)
        remote = _refs(_git(repo, "ls-remote", target, env=env, pat=pat))
        if remote != local:
            raise azcli.AzCliError("Restored branches or tags do not match the backup")
        print("Restored and checked")
        return len(local)


def main(argv: list[str] | None = None) -> int:
    import os
    parser = argparse.ArgumentParser(prog="ado-restore", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path, help="Mirror folder, or its .tar.gz from --compress repos")
    parser.add_argument("target", help="URL of an empty repository")
    parser.add_argument("--apply", action="store_true", help="Push. Without this, only checks are run")
    args = parser.parse_args(argv)
    pat = os.environ.get("AZURE_DEVOPS_EXT_PAT") or os.environ.get("SYSTEM_ACCESSTOKEN") or ""
    try:
        restore(args.source, args.target, pat=pat, apply=args.apply)
        return 0
    except (azcli.AzCliError, OSError, tarfile.TarError, subprocess.SubprocessError) as exc:
        print(f"Restore failed: {azcli._scrub_pat(str(exc), pat)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
