import unittest
from unittest.mock import Mock, patch
from urllib.parse import unquote

import requests

from core.exceptions import ExternalServiceException
from services.github_output import publish_bundle
from services.output_records import build_output_bundle, read_manifest


class FakeGitHub:
    def __init__(self, existing=(), conflict=False):
        self.existing = set(existing)
        self.conflict = conflict
        self.ref = "parent"
        self.updates = []
        self.on_conflict = None

    def __call__(self, method, url, **kwargs):
        path = "/graphql" if url.endswith("/graphql") else unquote(url.split("/repos/owner/output", 1)[1])
        payload = kwargs.get("json", {})
        data = {}
        if method == "GET" and path.startswith("/git/ref/"):
            data = {"object": {"sha": self.ref}}
        elif method == "GET" and path.startswith("/git/commits/"):
            data = {"tree": {"sha": "root"}}
        elif method == "GET" and path.startswith("/git/trees/"):
            prefix = path[len("/git/trees/"):]
            prefix = "" if prefix == "root" else prefix + "/"
            items = {}
            for entry in self.existing:
                if entry.startswith(prefix):
                    rest = entry[len(prefix):]
                    name = rest.split("/")[0]
                    is_tree = "/" in rest
                    items[name] = {"path": name, "type": "tree" if is_tree else "blob",
                                   "sha": prefix + name}
            data = {"tree": list(items.values()), "truncated": False}
        elif method == "POST" and path == "/graphql":
            self.updates.append(payload["variables"]["input"])
            if self.conflict:
                self.conflict = False
                self.ref = "other-commit"
                if self.on_conflict:
                    self.existing.add(self.on_conflict)
                data = {"errors": [{"message": "stale head"}]}
            else:
                data = {"data": {"createCommitOnBranch": {"commit": {"oid": "new-commit"}}}}
        else:
            raise AssertionError((method, path))
        response = Mock()
        response.json.return_value = data
        return response


@patch("services.github_output.env.GITHUB_OUTPUT_ENABLED", True)
@patch("services.github_output.env.GITHUB_OUTPUT_TOKEN", "secret-token")
@patch("services.github_output.env.GITHUB_OUTPUT_REPOSITORY", "owner/output")
@patch("services.github_output.env.GITHUB_OUTPUT_BRANCH", "main")
class GitHubOutputTests(unittest.TestCase):
    def bundle(self):
        return build_output_bundle("GitHub test", "audio", "hello", "summary",
                                   {"created_at": "2026-01-02T03:04:05Z"})

    def test_existing_folder_and_concurrent_writer_are_not_overwritten(self):
        bundle = self.bundle()
        path = bundle["output_path"]
        base = path.rsplit("-", 1)[0]
        existing = base + "-01/unrelated.txt"
        github = FakeGitHub(existing=[path.replace("/index.html", "/other.txt"), existing], conflict=True)
        github.on_conflict = base + "-02/other.txt"
        with patch("services.github_output.requests.request", side_effect=github):
            result = publish_bundle(bundle["files"], "Add record")
        self.assertEqual(result["output_path"], base + "-03/index.html")
        self.assertEqual(result["manifest"]["output_path"], result["output_path"])
        self.assertEqual(result["manifest"]["files"], {result["output_path"]: None})
        self.assertEqual(read_manifest(result["files"][result["output_path"]]), result["manifest"])
        self.assertEqual(github.updates[-1]["fileChanges"]["additions"][0]["path"], result["output_path"])
        self.assertEqual(len(github.updates), 2)
        self.assertEqual([update["expectedHeadOid"] for update in github.updates], ["parent", "other-commit"])

    def test_existing_generic_path_or_parent_blob_is_rejected(self):
        for path, existing in (("x.txt", "x.txt"), ("dir/file.txt", "dir")):
            with self.subTest(path=path):
                github = FakeGitHub(existing=[existing])
                with patch("services.github_output.requests.request", side_effect=github):
                    with self.assertRaises(ExternalServiceException):
                        publish_bundle({path: "new"}, "Add")
                self.assertEqual(github.updates, [])

    def test_http_failure_does_not_expose_credentials(self):
        response = Mock(status_code=401)
        response.raise_for_status.side_effect = requests.HTTPError("secret-token", response=response)
        with patch("services.github_output.requests.request", return_value=response):
            with self.assertRaises(ExternalServiceException) as raised:
                publish_bundle({"record.md": "hello"}, "Add")
        self.assertIn("HTTP 401", raised.exception.message)
        self.assertNotIn("secret-token", raised.exception.message)


if __name__ == "__main__":
    unittest.main()
