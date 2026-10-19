import unittest
import numpy as np
import tempfile
import soundfile as sf
import os
import re

from app.core.audio_utils import is_audio_silent
from app.services.pronunciation_service import word_to_ipa, match_spoken_words


class TestPronunciationService(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()

    def tearDown(self):
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_audio_silence_detection(self):
        # 1. Pure silence
        silent_audio = np.zeros(16000, dtype=np.float32)
        silent_path = os.path.join(self.temp_dir, "silent.wav")
        sf.write(silent_path, silent_audio, 16000)
        self.assertTrue(is_audio_silent(silent_path))

        # 2. Spoken sound (sine wave simulating human speech energy)
        t = np.linspace(0, 1, 16000, endpoint=False)
        voice_audio = 0.5 * np.sin(2 * np.pi * 200 * t).astype(np.float32)
        voice_path = os.path.join(self.temp_dir, "voice.wav")
        sf.write(voice_path, voice_audio, 16000)
        self.assertFalse(is_audio_silent(voice_path))

    def test_word_to_ipa(self):
        ipa_hello = word_to_ipa("hello")
        self.assertTrue(len(ipa_hello) > 0)
        self.assertIn("HH", ipa_hello.upper())

    def test_speaker_prefix_stripping(self):
        target = "Anna: Hi there! I am Anna, the new marketing specialist."
        cleaned = re.sub(r"^[A-Za-z0-9_\s]+:\s*", "", target).strip()
        self.assertEqual(cleaned, "Hi there! I am Anna, the new marketing specialist.")

    def test_match_spoken_words_partial(self):
        target = ["welcome", "to", "hilton", "hotel", "how", "may", "i", "assist", "you", "today"]
        spoken = ["welcome", "to", "hilton", "hotel"]
        matched = match_spoken_words(target, spoken)
        self.assertEqual(matched, [0, 1, 2, 3])

    def test_match_spoken_words_omission(self):
        target = ["i", "want", "to", "go", "to", "the", "supermarket"]
        spoken = ["i", "want", "go", "supermarket"]
        matched = match_spoken_words(target, spoken)
        self.assertEqual(matched, [0, 1, 3, 6])

    def test_match_spoken_words_full(self):
        target = ["hello", "world"]
        spoken = ["hello", "world"]
        matched = match_spoken_words(target, spoken)
        self.assertEqual(matched, [0, 1])

    def test_match_spoken_words_mismatch(self):
        target = ["welcome", "to", "hilton"]
        spoken = ["good", "morning", "everyone"]
        matched = match_spoken_words(target, spoken)
        self.assertEqual(matched, [])

    def test_match_spoken_words_duplicate_words(self):
        # Kịch bản thực tế khi câu có từ trùng lặp ("me" xuất hiện 2 lần)
        # Target: "Excuse me, could you tell me how to get to the station?"
        # User chỉ đọc: "Could you tell me how to get to the station?"
        target = ["excuse", "me", "could", "you", "tell", "me", "how", "to", "get", "to", "the", "station"]
        spoken = ["could", "you", "tell", "me", "how", "to", "get", "to", "the", "station"]
        matched = match_spoken_words(target, spoken)
        self.assertEqual(matched, [2, 3, 4, 5, 6, 7, 8, 9, 10, 11])


if __name__ == "__main__":
    unittest.main()

