#!/usr/bin/env python3
"""Conservatively synchronize the current branch with its configured upstream."""

import os
from pathlib import Path
import subprocess
import sys
import uuid


ROOT = Path(__file__).resolve().parent.parent
ENV = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_MERGE_AUTOEDIT": "no"}


class SyncError(Exception):
    pass


def git(*args, check=True):
    result = subprocess.run(
        ["git", "-C", str(ROOT), *args],
        capture_output=True,
        text=True,
        env=ENV,
    )
    if check and result.returncode:
        detail = result.stderr.strip() or result.stdout.strip() or "unknown Git error"
        raise SyncError(f"git {args[0]} failed: {detail}")
    return result


def clean():
    entries = git("ls-files", "-v", "-z").stdout.split("\0")
    if any(entry and (entry[0] == "S" or entry[0].islower()) for entry in entries):
        raise SyncError("index contains skip-worktree or assume-unchanged files; clear those flags first")
    if git("status", "--porcelain=v1", "--untracked-files=all",
           "--ignore-submodules=none").stdout:
        raise SyncError("working tree or index has changes or untracked files; nothing was synchronized")


def ancestor(first, second):
    result = git("merge-base", "--is-ancestor", first, second, check=False)
    if result.returncode not in (0, 1):
        raise SyncError(f"could not compare history: {result.stderr.strip()}")
    return result.returncode == 0


def sync():
    top = Path(git("rev-parse", "--show-toplevel").stdout.strip()).resolve()
    if top != ROOT:
        raise SyncError("script must be run from its own repository root")
    branch = git("symbolic-ref", "--quiet", "--short", "HEAD", check=False)
    if branch.returncode:
        raise SyncError("HEAD is detached; select a branch with an upstream")
    branch = branch.stdout.strip()
    clean()
    if any(entry.startswith("160000 ") for entry in
           git("ls-files", "--stage", "-z").stdout.split("\0")):
        raise SyncError("repositories with submodules are not synchronized automatically")

    def config(key):
        result = git("config", "--get-all", key, check=False)
        values = result.stdout.splitlines()
        if result.returncode or len(values) != 1 or not values[0]:
            raise SyncError(f"expected exactly one {key} setting")
        return values[0]

    remote = config(f"branch.{branch}.remote")
    upstream = config(f"branch.{branch}.merge")
    if remote == "." or not upstream.startswith("refs/heads/"):
        raise SyncError("upstream must be a branch on a named remote")
    head = git("rev-parse", "--verify", "HEAD^{commit}").stdout.strip()
    prefix = f"refs/workspace-sync/{uuid.uuid4().hex}"
    before_ref, remote_ref = f"{prefix}/before", f"{prefix}/remote"
    git("update-ref", before_ref, head, "")
    print(f"Backup of local HEAD: {before_ref} ({head})", flush=True)
    git("fetch", "--no-tags", "--no-prune", "--no-prune-tags", "--refmap=",
        "--no-recurse-submodules",
        "--no-write-fetch-head", "--no-auto-maintenance", "--", remote,
        f"{upstream}:{remote_ref}")
    remote_head = git("rev-parse", "--verify", f"{remote_ref}^{{commit}}").stdout.strip()
    print(f"Fetched upstream backup: {remote_ref} ({remote_head})", flush=True)
    if any(entry.startswith("160000 ") for entry in
           git("ls-tree", "-r", "-z", remote_head).stdout.split("\0")):
        raise SyncError("upstream contains submodules; synchronize manually")

    if git("symbolic-ref", "--quiet", "--short", "HEAD").stdout.strip() != branch \
            or git("rev-parse", "HEAD").stdout.strip() != head:
        raise SyncError("branch or HEAD changed during synchronization")
    clean()
    if head == remote_head:
        print("Already synchronized.")
    elif ancestor(head, remote_head):
        git("merge", "--ff-only", "--no-autostash", "--no-overwrite-ignore", remote_ref)
        print("Fast-forwarded local branch.")
    elif ancestor(remote_head, head):
        print("Local branch is ahead; no branch changes made and nothing pushed.")
    else:
        raise SyncError("local and upstream histories diverged (or history is incomplete); resolve manually")


def main():
    try:
        sync()
    except (SyncError, OSError) as exc:
        print(f"Workspace Git sync failed: {exc}", file=sys.stderr, flush=True)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
