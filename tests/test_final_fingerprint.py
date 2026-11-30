"""The final evidence fingerprint retains file identity across a simulated device renumbering."""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "vibe-to-engineering" / "scripts"
with patch.object(sys, "path", [str(SCRIPTS)] + sys.path):
    import final_checkpoint
    from gitrun import Fail


class FinalFingerprint(unittest.TestCase):
    def setUp(self):
        self.stats = {
            name: SimpleNamespace(st_dev=55, st_ino=inode, st_mode=33188, st_size=17,
                                  st_mtime_ns=12_000_000_000, st_ctime_ns=14_000_000_000)
            for name, inode in ((b"src/one.txt", 101), (b"cache.key", 102))
        }
        self.found = SimpleNamespace(files=[b"src/one.txt"], ignored=[b"cache.key"], nested=[b"sub/"],
                                     disk=SimpleNamespace(lstat=self.stats.__getitem__))

    def test_device_number_only_can_change_for_saved_and_watched_files(self):
        original = final_checkpoint.disk_witness(self.found)
        for info in self.stats.values():
            info.st_dev += 1
        self.assertEqual(final_checkpoint.disk_witness(self.found), original)
        final_checkpoint.require_disk(original, self.found)

    def test_each_retained_identity_field_still_refuses_drift(self):
        original = final_checkpoint.disk_witness(self.found)
        for name, info in self.stats.items():
            for field in ("st_ino", "st_mode", "st_size", "st_mtime_ns", "st_ctime_ns"):
                with self.subTest(path=name, field=field), patch.object(info, field, getattr(info, field) + 1):
                    with self.assertRaisesRegex(Fail, "current project differs"):
                        final_checkpoint.require_disk(original, self.found)

    def test_device_independent_format_and_missing_fingerprint_refusal(self):
        self.assertEqual(final_checkpoint.DISK_MARK, "evidence-disk-v1: ")
        with self.assertRaisesRegex(Fail, "no on-disk evidence fingerprint"):
            final_checkpoint.require_disk(None, self.found)
