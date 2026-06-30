import os
import tempfile
import unittest
from pathlib import Path

from transcriber_app.transcription import (
    ProgressEstimator,
    ensure_parent_dir,
    format_seconds,
    safe_existing_file,
)


class HelperTests(unittest.TestCase):
    def test_format_seconds_uses_clock_style(self):
        self.assertEqual(format_seconds(0), "00:00")
        self.assertEqual(format_seconds(65.2), "01:05")
        self.assertEqual(format_seconds(3661.8), "01:01:02")

    def test_estimator_reports_eta_from_audio_progress(self):
        estimator = ProgressEstimator(total_audio_seconds=100)
        eta = estimator.estimate(elapsed_seconds=20, audio_seconds_done=25)
        self.assertEqual(eta, 60)

    def test_estimator_returns_none_without_progress(self):
        estimator = ProgressEstimator(total_audio_seconds=100)
        self.assertIsNone(estimator.estimate(elapsed_seconds=20, audio_seconds_done=0))

    def test_safe_existing_file_accepts_real_file(self):
        with tempfile.NamedTemporaryFile(delete=False) as handle:
            path = handle.name
        try:
            self.assertEqual(safe_existing_file(path), Path(path).resolve())
        finally:
            os.unlink(path)

    def test_ensure_parent_dir_creates_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "nested" / "out.txt"
            ensure_parent_dir(target)
            self.assertTrue(target.parent.exists())


if __name__ == "__main__":
    unittest.main()
