import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app import app
from core.exceptions import ExternalServiceException


class ApiRouteTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_health_route(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["status"], "healthy")

    @patch("routers.provider_usage.provider_usage_service.refresh", new_callable=AsyncMock)
    def test_provider_usage_route(self, refresh):
        refresh.return_value = {
            name: {
                "status": "not_configured",
                "source": "provider_reported",
                "retrieved_at": "2026-09-16T00:00:00+00:00",
                "reporting_period": None,
                "metrics": [],
                "dashboard_url": None,
                "stale": False,
            }
            for name in ("gemini", "openrouter", "cloudflare")
        }
        response = self.client.get("/api/v1/provider-usage")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.json()["data"]), {"gemini", "openrouter", "cloudflare"})

    @patch("routers.provider_usage.provider_usage_service.refresh", new_callable=AsyncMock)
    def test_repeated_manual_refresh_returns_cached_data(self, refresh):
        refresh.return_value = {"gemini": {"status": "not_configured"}}
        response = self.client.post("/api/v1/provider-usage/refresh")
        repeated_response = self.client.post("/api/v1/provider-usage/refresh")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(repeated_response.status_code, 200)
        self.assertEqual(repeated_response.json()["data"]["gemini"]["status"], "not_configured")

    def test_model_capabilities_route(self):
        response = self.client.get("/api/v1/provider-usage/models")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.json()["data"]), {"audio", "video", "text"})

    @patch("services.model_routing.env.GEMINI_API_KEY", "test-key")
    @patch("services.model_routing.env.GEMINI_BASE_URL", "https://gemini.example/openai/")
    def test_gemini_model_settings_route_includes_multimodal_choices(self):
        response = self.client.get("/api/v1/llm/models")

        self.assertEqual(response.status_code, 200)
        data = response.json()["data"]
        model_ids = {model["id"] for model in data["models"]}
        self.assertTrue(data["configured"])
        self.assertEqual(len(model_ids), 10)
        self.assertIn("gemini-3.6-flash", model_ids)
        self.assertIn("gemini-4-hydrogen", model_ids)
        self.assertTrue(
            all(model.get("preview") for model in data["models"] if model["id"].endswith("preview"))
        )

    def test_audio_record_route(self):
        response = self.client.post(
            "/api/v1/records",
            json={
                "processing_mode": "audio",
                "transcript": "hello",
                "generated_content": "# Summary",
                "metadata": {"source_type": "upload", "original_name": "demo.mp3"},
                "title": "Demo Transcript",
                "publish": False,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["data"]["output_path"].endswith("/index.html"))

    @patch("routers.audio.delete_object")
    @patch("google.genai.Client")
    @patch("services.gemini_video.requests.get")
    @patch("services.gemini_video.generate_download_url", return_value="https://storage.example/video")
    @patch("services.gemini_video.get_model_candidates", return_value=[{"model": "test-video"}])
    @patch("routers.link.upload_bytes")
    @patch("routers.link.download_media", return_value=(b"fixture-video", "mp4", "video/mp4"))
    def test_downloaded_video_link_uses_its_media_and_preserves_transcript(
        self, download, upload, _models, download_url, storage_get, gemini, delete
    ):
        url = "https://www.rednote.com/discovery/item/fixture"
        spoken = "The copper telescope tracks Saturn."
        stored_media = storage_get.return_value.__enter__.return_value
        stored_media.headers = {}
        stored_media.iter_content.return_value = [b"fixture-video"]
        provider_file = SimpleNamespace(name="files/fixture", state="ACTIVE")
        provider = gemini.return_value

        def upload_video(file, config):
            self.assertEqual(Path(file).read_bytes(), b"fixture-video")
            self.assertEqual(config["mime_type"], "video/mp4")
            return provider_file

        def transcribe(**request):
            self.assertIs(request["contents"][0], provider_file)
            return SimpleNamespace(text=json.dumps({
                "segments": [{"start_seconds": 1, "end_seconds": 3, "spoken_text": spoken}],
            }))

        provider.files.upload.side_effect = upload_video
        provider.models.generate_content.side_effect = transcribe

        submission = self.client.post("/api/v1/link/transcription-tasks", json={
            "url": url, "processing_mode": "audio_video",
        })
        self.assertEqual(submission.status_code, 200)
        task_id = submission.json()["data"]["task_id"]
        source_key = f"temporary/{task_id}/source.mp4"
        download.assert_called_once()
        self.assertEqual(download.call_args.args[0], url)
        upload.assert_called_once_with(source_key, b"fixture-video", "video/mp4")
        download_url.assert_called_once_with(source_key)
        delete.assert_called_once_with(source_key)

        task = self.client.get(f"/api/v1/audio/transcription-tasks/{task_id}").json()["data"]
        self.assertEqual(task["status"], "finished")
        self.assertEqual(task["result"][0]["text"], spoken)
        record = self.client.post("/api/v1/records", json={
            "processing_mode": "audio_video",
            "transcript": task["result"],
            "generated_content": f"# Telescope demonstration\n\n### Summary\n{spoken}",
            "visual_analysis": task["visual_analysis"],
            "metadata": {"source_type": "link", "source_url": url},
        })
        self.assertEqual(record.status_code, 200)
        data = record.json()["data"]
        document = data["files"][data["output_path"]]
        self.assertIn(url, document)
        self.assertIn(f"<h2>Transcript</h2><pre>{spoken}</pre>", document)

    def test_output_folder_validation(self):
        payload = {"transcript": "hello", "generated_content": "summary", "metadata": {}, "title": "Demo"}
        for folder in ("../escape", "-hidden", "a/b", "a" * 65):
            self.assertEqual(self.client.post("/api/v1/records", json={**payload, "folder_name": folder}).status_code, 422)
        response = self.client.post("/api/v1/records", json={**payload, "folder_name": "Team_1"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("/Team_1-", response.json()["data"]["output_path"])

    @patch("routers.records.create_completion")
    def test_automatic_folder_uses_generated_heading_without_another_completion(self, completion):
        response = self.client.post("/api/v1/records", json={
            "transcript": "Welcome back everyone",
            "generated_content": "\n# Solar Storage Costs\n## English\n### Summary\nBattery prices",
            "metadata": {"created_at": "2026-01-01T00:30:00+01:00"},
        })
        self.assertEqual(response.status_code, 200)
        data = response.json()["data"]
        self.assertEqual(data["title"], "Solar Storage Costs")
        self.assertEqual(data["output_path"], "records/audio-video/2025/12/solar-storage-costs-20251231-233000-00/index.html")
        completion.assert_not_called()

    @patch("routers.records.create_completion", side_effect=RuntimeError("unavailable"))
    def test_title_fallback_uses_transcript_and_rejects_empty(self, _completion):
        response = self.client.post("/api/v1/records", json={
            "transcript": "深度学习的实际应用", "generated_content": "# Summary", "metadata": {},
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["title"], "深度学习的实际应用")
        response = self.client.post("/api/v1/records", json={
            "transcript": "", "generated_content": "# Summary", "metadata": {},
        })
        self.assertEqual(response.status_code, 422)

    @patch("routers.records.create_completion", side_effect=RuntimeError("unavailable"))
    def test_punctuation_title_falls_back_to_transcript(self, _completion):
        response = self.client.post("/api/v1/records", json={
            "title": "!!!", "transcript": "Actual words", "generated_content": "# Summary", "metadata": {},
        })
        self.assertEqual(response.json()["data"]["title"], "Actual words")
        response = self.client.post("/api/v1/records", json={
            "title": "...", "transcript": "...", "generated_content": "!!!", "metadata": {},
        })
        self.assertEqual(response.status_code, 422)

    @patch("routers.records.publish_bundle")
    def test_existing_bundle_can_retry_publication(self, publish):
        publish.return_value = {"commit_sha": "abc123", "repository_url": "https://github.com/owner/output"}
        response = self.client.post(
            "/api/v1/records/publish",
            json={"title": "Demo", "files": {"record.md": "hello"}},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["commit_sha"], "abc123")

    @patch("routers.records.publish_bundle")
    def test_create_returns_reconciled_published_bundle(self, publish):
        publish.return_value = {"commit_sha": "abc", "output_path": "new/index.html",
                                "files": {"new/index.html": "new"}, "manifest": {"output_path": "new/index.html"}}
        response = self.client.post("/api/v1/records", json={
            "title": "Demo", "transcript": "hello", "generated_content": "summary", "metadata": {}, "publish": True,
        })
        data = response.json()["data"]
        self.assertEqual(data["output_path"], "new/index.html")
        self.assertEqual(data["manifest"]["output_path"], data["output_path"])
        self.assertEqual(data["files"], {"new/index.html": "new"})
        self.assertEqual(data["publication"]["commit_sha"], "abc")

    @patch("routers.records.publish_bundle", side_effect=RuntimeError("secret-token"))
    def test_failed_publication_preserves_record_without_leaking_error(self, _publish):
        with self.assertLogs("routers.records", level="ERROR") as logs:
            response = self.client.post(
                "/api/v1/records",
                json={
                    "processing_mode": "audio",
                    "transcript": "hello",
                    "generated_content": "# Summary",
                    "metadata": {"source_type": "upload", "original_name": "demo.mp3"},
                    "title": "Demo",
                    "publish": True,
                },
            )
        data = response.json()["data"]
        self.assertEqual(data["publication"]["status"], "failed")
        self.assertEqual(
            data["publication"]["error_message"],
            "Unexpected error while publishing output (RuntimeError)",
        )
        self.assertIn(data["output_path"], data["files"])
        self.assertNotIn("secret-token", response.text + str(logs.output))

    @patch(
        "routers.records.publish_bundle",
        side_effect=ExternalServiceException("GitHub output", "GitHub returned HTTP 403"),
    )
    def test_failed_publication_returns_safe_service_diagnostic(self, _publish):
        response = self.client.post("/api/v1/records", json={
            "processing_mode": "audio",
            "transcript": "hello",
            "generated_content": "# Summary",
            "metadata": {},
            "title": "Demo",
            "publish": True,
        })

        self.assertEqual(response.status_code, 200)
        publication = response.json()["data"]["publication"]
        self.assertEqual(publication["status"], "failed")
        self.assertEqual(publication["error_code"], "github_publication_failed")
        self.assertEqual(
            publication["error_message"],
            "External service error from GitHub output: GitHub returned HTTP 403",
        )


if __name__ == "__main__":
    unittest.main()
