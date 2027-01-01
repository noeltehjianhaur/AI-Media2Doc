import unittest
from unittest.mock import Mock, patch

from core.exceptions import ExternalServiceException
from models import ProcessingMode
from routers import audio, link


class LinkModeTests(unittest.TestCase):
    def setUp(self):
        audio.ASR_TASKS.clear()

    def test_youtube_video_mode_uses_direct_url(self):
        url = "https://www.youtube.com/watch?v=abc123"
        task_id = audio.create_transcription_record(
            "",
            processing_mode=ProcessingMode.AUDIO_VIDEO,
            source_type="link",
            source_url=url,
        )

        with patch("routers.link.download_media") as download, patch(
            "routers.audio.analyze_video",
            return_value=({"segments": [{"text": "Video speech"}]}, {}),
        ) as analyze:
            link.run_link_transcription_task(task_id, url)

        download.assert_not_called()
        analyze.assert_called_once_with(filename=None, source_url=url, selected_model=None)

    def test_audio_mode_requests_mp3(self):
        with patch("routers.link._download_with_ytdlp", return_value=b"audio") as download:
            data, extension, content_type = link.download_media(
                "https://example.com/video", ProcessingMode.AUDIO
            )

        self.assertEqual(data, b"audio")
        self.assertEqual((extension, content_type), ("mp3", "audio/mpeg"))
        self.assertEqual(download.call_args.args[1], ProcessingMode.AUDIO)

    def test_xhs_short_share_link_resolves_to_the_post_url(self):
        destination = (
            "https://www.xiaohongshu.com/discovery/item/"
            "6b2d155100000000250395e2?xsec_source=app_share&xsec_token=fixture"
        )
        response = Mock(status_code=302, headers={"Location": destination})

        with patch("routers.link.requests.get", return_value=response) as get:
            normalized = link.normalize_video_url("http://xhslink.com/o/example")

        self.assertEqual(normalized, destination)
        get.assert_called_once_with(
            "http://xhslink.com/o/example",
            allow_redirects=False,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=15,
        )
        response.close.assert_called_once()

    def test_rednote_url_maps_to_the_matching_xhs_post(self):
        url = (
            "https://www.rednote.com/discovery/item/"
            "6b2d155100000000250395e2?xsec_token=fixture\\&xsec_source=pc_collect"
        )

        normalized = link.normalize_video_url(url)

        self.assertEqual(
            normalized,
            "https://www.xiaohongshu.com/discovery/item/"
            "6b2d155100000000250395e2?xsec_token=fixture&xsec_source=pc_collect",
        )

    def test_xhs_format_selector_skips_unknown_codec_direct_format(self):
        url = "https://www.xiaohongshu.com/discovery/item/example"

        video_format = link._format_selector(url, ProcessingMode.AUDIO_VIDEO)
        audio_format = link._format_selector(url, ProcessingMode.AUDIO)

        self.assertIn("[vcodec!=none][acodec!=none]", video_format)
        self.assertIn("[acodec!=none]", audio_format)
        self.assertNotIn("/best[ext=mp4]/best", video_format)

    def test_other_sites_keep_the_existing_format_selection(self):
        url = "https://example.com/video"

        self.assertEqual(
            link._format_selector(url, ProcessingMode.AUDIO_VIDEO),
            "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        )
        self.assertEqual(
            link._format_selector(url, ProcessingMode.AUDIO), "bestaudio/best"
        )

    def test_xhs_short_link_rejects_external_redirects(self):
        response = Mock(
            status_code=302,
            headers={"Location": "http://127.0.0.1/private"},
        )

        with patch("routers.link.requests.get", return_value=response):
            with self.assertRaises(ExternalServiceException):
                link.normalize_video_url("http://xhslink.com/o/example")

        response.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
