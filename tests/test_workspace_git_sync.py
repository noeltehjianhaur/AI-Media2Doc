import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "workspace_git_sync.py"
ENV = {
    **os.environ,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_TERMINAL_PROMPT": "0",
}


def git(repo, *args, check=True):
    location = ["--git-dir", str(repo)] if repo.name == "remote.git" else ["-C", str(repo)]
    return subprocess.run(
        ["git", *location, *args], env=ENV, text=True,
        capture_output=True, check=check,
    ).stdout.strip()


class WorkspaceGitSyncTests(unittest.TestCase):
    def setUp(self):
        self.sandbox = Path(tempfile.mkdtemp(prefix="workspace-sync-test-"))
        self.addCleanup(shutil.rmtree, self.sandbox, onerror=self.remove_readonly)
        self.remote = self.sandbox / "remote.git"
        self.seed = self.sandbox / "seed"
        self.local = self.sandbox / "local"
        subprocess.run(["git", "init", "--bare", str(self.remote)], env=ENV,
                       capture_output=True, check=True)
        self.seed.mkdir()
        git(self.seed, "init")
        self.configure(self.seed)
        git(self.seed, "checkout", "-b", "main")
        git(self.seed, "remote", "add", "origin", str(self.remote))
        (self.seed / "scripts").mkdir()
        shutil.copyfile(SCRIPT, self.seed / "scripts" / SCRIPT.name)
        git(self.seed, "add", "scripts")
        self.commit(self.seed, "base.txt", "base")
        git(self.seed, "push", "-u", "origin", "main")
        git(self.remote, "symbolic-ref", "HEAD", "refs/heads/main")
        self.local.mkdir()
        git(self.local, "init")
        git(self.local, "remote", "add", "origin", str(self.remote))
        git(self.local, "fetch", "origin", "main")
        git(self.local, "checkout", "-b", "main", "--track", "origin/main")
        self.configure(self.local)

    @staticmethod
    def remove_readonly(remove, path, exc_info):
        if not isinstance(exc_info[1], PermissionError):
            raise exc_info[1]
        os.chmod(path, stat.S_IWRITE)
        remove(path)

    def configure(self, repo):
        git(repo, "config", "user.name", "Sync Test")
        git(repo, "config", "user.email", "sync-test@example.invalid")

    def commit(self, repo, path, content):
        (repo / path).write_text(content)
        git(repo, "add", path)
        git(repo, "commit", "-m", content)

    def run_sync(self, source=None):
        args = [sys.executable, str(self.local / "scripts" / SCRIPT.name)]
        if source is not None:
            args.append("--copilot-hook")
        return subprocess.run(args, input=json.dumps({"source": source}) if source else None,
                              cwd=self.local, env=ENV, capture_output=True, text=True)

    def refs(self):
        return git(self.local, "for-each-ref", "--format=%(refname) %(objectname)",
                   "refs/workspace-sync/").splitlines()

    def test_copilot_start_syncs_main_and_returns_hook_json(self):
        filename = "\u5c0f\u7ea2\u4e66.txt"
        self.commit(self.seed, filename, "incoming")
        git(self.seed, "push")
        result = self.run_sync(source="new")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Fast-forwarded", json.loads(result.stdout)["additionalContext"])
        self.assertEqual((self.local / filename).read_text(), "incoming")
        self.assertEqual(len(self.refs()), 2)
        result = self.run_sync(source="resume")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Already synchronized", json.loads(result.stdout)["additionalContext"])

    def test_copilot_resume_skips_non_main_branches(self):
        git(self.local, "checkout", "-b", "feature")
        result = self.run_sync(source="resume")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("skipped", json.loads(result.stdout)["additionalContext"])
        self.assertEqual(self.refs(), [])

    def test_copilot_start_reports_dirty_state_without_updating(self):
        (self.local / "base.txt").write_text("local edits")
        result = self.run_sync(source="startup")
        self.assertEqual(result.returncode, 1)
        self.assertIn("working tree or index has changes", result.stderr)
        self.assertEqual((self.local / "base.txt").read_text(), "local edits")
        self.assertEqual(self.refs(), [])

    def test_equal_and_behind_create_backups_and_fast_forward(self):
        old = git(self.local, "rev-parse", "HEAD")
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Already synchronized", result.stdout)
        self.assertEqual(len(self.refs()), 2)

        self.commit(self.seed, "incoming.txt", "incoming")
        git(self.seed, "push")
        tracking = git(self.local, "rev-parse", "refs/remotes/origin/main")
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Fast-forwarded", result.stdout)
        self.assertEqual((self.local / "incoming.txt").read_text(), "incoming")
        self.assertEqual(git(self.local, "rev-parse", "refs/remotes/origin/main"), tracking)
        self.assertTrue(any(ref.endswith(" " + old) and "/before " in ref
                            for ref in self.refs()))
        self.assertEqual(len(self.refs()), 4)

    def test_ahead_does_not_push_and_preserves_backup(self):
        self.commit(self.local, "outgoing.txt", "outgoing")
        head = git(self.local, "rev-parse", "HEAD")
        remote = git(self.remote, "rev-parse", "refs/heads/main")
        git(self.local, "remote", "set-url", "--push", "origin", str(self.sandbox / "other"))
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ahead", result.stdout)
        self.assertEqual(git(self.remote, "rev-parse", "refs/heads/main"), remote)
        self.assertEqual(git(self.local, "rev-parse", "HEAD"), head)
        self.assertTrue(any(ref.endswith(" " + head) and "/before " in ref
                            for ref in self.refs()))

    def test_dirty_and_untracked_are_left_untouched(self):
        for kind in ("modified", "staged", "untracked"):
            with self.subTest(kind=kind):
                path = self.local / ("new.txt" if kind == "untracked" else "base.txt")
                path.write_text(kind)
                if kind == "staged":
                    git(self.local, "add", "base.txt")
                result = self.run_sync()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("untracked", result.stderr)
                self.assertEqual(path.read_text(), kind)
                self.assertEqual(self.refs(), [])
                if kind == "untracked":
                    path.unlink()
                else:
                    path.write_text("base")
                    git(self.local, "add", "base.txt")

    def test_divergence_does_not_change_branches(self):
        self.commit(self.local, "local.txt", "local")
        self.commit(self.seed, "remote.txt", "remote")
        git(self.seed, "push")
        local = git(self.local, "rev-parse", "HEAD")
        remote = git(self.remote, "rev-parse", "main")
        result = self.run_sync()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("diverged", result.stderr)
        self.assertEqual(git(self.local, "rev-parse", "HEAD"), local)
        self.assertEqual(git(self.remote, "rev-parse", "main"), remote)
        self.assertEqual(len(self.refs()), 2)

    def test_ignored_file_is_not_overwritten(self):
        (self.local / ".git" / "info" / "exclude").write_text("protected.txt\n")
        (self.local / "protected.txt").write_text("local ignored data")
        self.commit(self.seed, "protected.txt", "incoming data")
        git(self.seed, "push")
        head = git(self.local, "rev-parse", "HEAD")
        result = self.run_sync()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("failed", result.stderr)
        self.assertEqual((self.local / "protected.txt").read_text(), "local ignored data")
        self.assertEqual(git(self.local, "rev-parse", "HEAD"), head)
        self.assertEqual(len(self.refs()), 2)

    def test_fetch_failure_keeps_backup_and_reports_error(self):
        git(self.local, "remote", "set-url", "origin", str(self.sandbox / "missing"))
        result = self.run_sync()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("git fetch failed", result.stderr)
        self.assertEqual(len(self.refs()), 1)

    def test_hidden_index_flags_are_rejected(self):
        for flag in ("--assume-unchanged", "--skip-worktree"):
            with self.subTest(flag=flag):
                git(self.local, "update-index", flag, "base.txt")
                (self.local / "base.txt").write_text("protected")
                result = self.run_sync()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("skip-worktree or assume-unchanged", result.stderr)
                self.assertEqual((self.local / "base.txt").read_text(), "protected")
                git(self.local, "update-index", f"--no-{flag[2:]}", "base.txt")
                (self.local / "base.txt").write_text("base")

    def test_detached_head_is_rejected(self):
        git(self.local, "checkout", "--detach")
        result = self.run_sync()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("detached", result.stderr)
        self.assertEqual(self.refs(), [])


if __name__ == "__main__":
    unittest.main()
