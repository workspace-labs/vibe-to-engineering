"""Thirty small ordinary modules with editable, independently authored display records."""
from pathlib import Path
import sys
import unittest

TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS.parent / "skills/vibe-to-engineering/scripts"))
from source_mask import mask_source_with_lines


class ReadableProject(unittest.TestCase):
    def test_names_values_and_physical_rows_stay_intact(self):
        files = sorted((TESTS / "fixtures/readable-source").iterdir())
        self.assertEqual(len(files), 30)
        total = 0
        for path in files:
            original = path.read_bytes().decode("utf-8").replace("\r\n", "\n")
            total += len(original.splitlines())
            with self.subTest(path=path.name):
                shown, lines = mask_source_with_lines(original, path.name)
                self.assertEqual(shown, original)
                self.assertEqual(lines, ())
        self.assertEqual(total, 3498)
