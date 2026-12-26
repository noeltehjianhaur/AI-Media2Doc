import unittest

from core.exceptions import ExternalServiceException
from services.gemini_video import parse_visual_response


class GeminiVideoParsingTests(unittest.TestCase):
    def test_visual_response_is_normalized(self):
        result = parse_visual_response(
            '{"detected_language":"en","summary":"Demo","segments":['
            '{"start_seconds":1,"end_seconds":3,"spoken_text":"Hello",'
            '"on_screen_text":"VS Code","visual_actions":["open file"],'
            '"important":true}],"flowchart":[]}'
        )

        self.assertEqual(result["detected_language"], "en")
        self.assertEqual(result["segments"][0]["start_time"], 1000)
        self.assertEqual(result["segments"][0]["on_screen_text"], "VS Code")
        self.assertNotIn("html", result)

    def test_rejects_missing_content_instead_of_accepting_empty_transcript(self):
        for payload in ('{"segments":[]}', '{"segments":[{"spoken_text":null,"on_screen_text":"  " }]}'):
            with self.subTest(payload=payload), self.assertRaisesRegex(
                ExternalServiceException, "No spoken or visual transcript"
            ):
                parse_visual_response(payload)

    def test_accepts_visual_evidence_without_inventing_speech(self):
        result = parse_visual_response(
            '{"segments":[{"spoken_text":null,"on_screen_text":"Saturn",'
            '"visual_actions":["Aim telescope"]}]}'
        )
        self.assertEqual(result["segments"][0]["text"], "")
        self.assertEqual(result["segments"][0]["on_screen_text"], "Saturn")


if __name__ == "__main__":
    unittest.main()