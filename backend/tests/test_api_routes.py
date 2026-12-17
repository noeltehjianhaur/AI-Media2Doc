import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app import app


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
        self.assertIn(data["output_path"], data["files"])
        self.assertNotIn("secret-token", response.text + str(logs.output))


if __name__ == "__main__":
    unittest.main()