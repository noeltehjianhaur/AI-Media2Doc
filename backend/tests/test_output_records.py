import base64
import unittest
from concurrent.futures import ThreadPoolExecutor

from services.output_records import build_output_bundle, read_manifest, sanitize_title


class OutputRecordTests(unittest.TestCase):
    def build(self, **kwargs):
        return build_output_bundle(
            title=kwargs.pop("title", "测试 Demo"),
            processing_mode=kwargs.pop("processing_mode", "audio"),
            transcript=kwargs.pop("transcript", "Hello"),
            generated_content=kwargs.pop("generated_content", "Summary"),
            metadata=kwargs.pop("metadata", {"created_at": "2026-01-02T03:04:05Z"}),
            **kwargs,
        )

    def test_title_preserves_unicode(self):
        self.assertEqual(sanitize_title("Building: HTML / 测试!!!"), "building-html-测试")

    def test_single_self_contained_record_and_reconciled_manifest(self):
        data = base64.b64encode(b"\x89PNG\r\n\x1a\nimage").decode()
        bundle = self.build(
            processing_mode="audio_video",
            metadata={"created_at": "2026-01-02T03:04:05Z", "recording_date": "2025-12-31T23:30:00-02:00",
                      "source_type": "link", "source_url": "https://example.com/?q=</script>",
                      "language_1": "English", "language_2": "中文"},
            generated_content=("## English\nEnglish learning notes\n### Mindmap\n- Root\n"
                               "  - Child <script>alert(1)</script>\n### Summary\nSafe #image[12]\n"
                               "## 中文\n中文学习笔记"),
            visual_analysis={"flowchart": [{"source": "<start>", "target": "end"}]},
            screenshots=[{"timestamp": 12, "data_url": "data:image/png;base64," + data},
                         {"timestamp": 0, "data_url": "data:image/png;base64,aGVsbG8="}],
            folder_name="Project_1",
        )
        self.assertEqual(len(bundle["files"]), 1)
        self.assertIn("/2026/01/Project_1-", bundle["output_path"])
        self.assertIn("20260101-013000-", bundle["output_path"])
        document = bundle["files"][bundle["output_path"]]
        self.assertEqual(read_manifest(document), bundle["manifest"])
        self.assertEqual(bundle["manifest"]["metadata"]["recording_date"], "2026-01-01T01:30:00+00:00")
        self.assertIn('aria-label="Mind map"', document)
        self.assertIn("English learning notes", document)
        self.assertIn("中文学习笔记", document)
        self.assertIn("Source URL: https://example.com/?q=&lt;/script&gt;", document)
        self.assertIn('aria-label="Process flowchart"', document)
        self.assertIn("data:image/png;base64," + data, document)
        self.assertNotIn("aGVsbG8=", document)
        self.assertNotIn("<script>alert", document)
        self.assertNotIn("#image[12]", document)
        self.assertNotIn('src="http', document)

    def test_audio_also_html_and_sequences_increment(self):
        first = self.build(title="Sequences Test")
        second = self.build(title="Sequences Test")
        self.assertTrue(first["output_path"].endswith("-00/index.html"))
        self.assertTrue(second["output_path"].endswith("-01/index.html"))
        self.assertEqual(len(first["files"]), 1)

    def test_upload_drops_source_url_everywhere(self):
        bundle = self.build(metadata={"source_type": "upload", "original_name": "demo.mp3",
                                      "source_url": "https://private.example/video"})
        self.assertNotIn("source_url", bundle["manifest"]["metadata"])
        self.assertNotIn("private.example", bundle["files"][bundle["output_path"]])
        self.assertEqual(read_manifest(bundle["files"][bundle["output_path"]]), bundle["manifest"])

    def test_concurrent_generation_reserves_unique_sequences(self):
        with ThreadPoolExecutor(max_workers=12) as executor:
            bundles = list(executor.map(lambda _: self.build(title="Concurrent test"), range(40)))
        paths = {bundle["output_path"] for bundle in bundles}
        self.assertEqual(len(paths), 40)
        self.assertTrue(any(path.endswith("-00/index.html") for path in paths))

    def test_invalid_folders_rejected(self):
        for folder in ("..", "/a", "a/b", "-a", "a-", "a" * 65, "a b"):
            with self.subTest(folder=folder), self.assertRaises(ValueError):
                self.build(folder_name=folder)


if __name__ == "__main__":
    unittest.main()
