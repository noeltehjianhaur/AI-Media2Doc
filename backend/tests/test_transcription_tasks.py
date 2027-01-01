import unittest
from types import SimpleNamespace
from unittest.mock import patch

from models import ProcessingMode
from routers import audio


class TranscriptionTaskTests(unittest.TestCase):
    def setUp(self):
        audio.ASR_TASKS.clear()

    def test_task_record_preserves_mode_and_source_metadata(self):
        task_id = audio.create_transcription_record(
            "temporary/task/source.mp4",
            processing_mode=ProcessingMode.AUDIO_VIDEO,
            source_type="upload",
            original_name="Demo.mp4",
        )

        task = audio.ASR_TASKS[task_id]
        self.assertEqual(task["status"], "queued")
        self.assertEqual(task["processing_mode"], "audio_video")
        self.assertEqual(task["source_type"], "upload")
        self.assertEqual(task["original_name"], "Demo.mp4")

    @patch("routers.audio.delete_object")
    @patch("routers.audio.transcribe_audio")
    def test_completed_audio_task_deletes_temporary_source(self, transcribe, delete):
        transcribe.return_value = ("hello", {"provider": "gemini"})
        key = "temporary/task/source.mp3"
        task_id = audio.create_transcription_record(key)

        audio.run_transcription_task(task_id, key)

        self.assertEqual(audio.ASR_TASKS[task_id]["status"], "completed")
        self.assertEqual(audio.ASR_TASKS[task_id]["usage"]["provider"], "gemini")
        delete.assert_called_once_with(key)

    def test_failed_task_response_includes_the_provider_error(self):
        task_id = audio.create_transcription_record("temporary/task/source.mp3")
        audio.ASR_TASKS[task_id]["status"] = "failed"
        audio.ASR_TASKS[task_id]["error"] = "ASR: No spoken text was detected"

        response = __import__("asyncio").run(audio.get_transcription_task(task_id))

        self.assertEqual(response.data["error"], "ASR: No spoken text was detected")

    def test_audio_transcription_uses_the_selected_gemini_model(self):
        provider = {
            "provider": "gemini",
            "name": "Google Gemini",
            "model": "gemini-3.6-flash",
            "api_key": "test-key",
        }
        response = SimpleNamespace(
            content=b"audio-bytes",
            raise_for_status=lambda: None,
        )

        with (
            patch("routers.audio.generate_download_url", return_value="https://audio.example/file"),
            patch("routers.audio.requests.get", return_value=response),
            patch("routers.audio.get_model_candidates", return_value=[provider]) as candidates,
            patch("google.genai.Client") as client_factory,
        ):
            client_factory.return_value.models.generate_content.return_value = SimpleNamespace(
                text="spoken words",
                usage_metadata=None,
            )
            text, usage = audio.transcribe_audio(
                "temporary/task/source.mp3",
                selected_model="gemini-3.6-flash",
            )

        candidates.assert_called_once_with("audio", selected_model="gemini-3.6-flash")
        client_factory.assert_called_once_with(api_key="test-key")
        request = client_factory.return_value.models.generate_content.call_args.kwargs
        self.assertEqual(request["model"], "gemini-3.6-flash")
        self.assertEqual(request["contents"][1], audio.TRANSCRIPTION_PROMPT)
        self.assertEqual(text, "spoken words")
        self.assertEqual(usage["model"], "gemini-3.6-flash")


if __name__ == "__main__":
    unittest.main()
