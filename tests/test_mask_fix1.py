"""Exercise the F05/F06 corpus through masking, F08 metadata, and the storage/display path."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from test_mask_fix1_cases import positives, controls
from support import ROOT
sys.path.insert(0,str(ROOT / "skills/vibe-to-engineering/scripts"))
from source_mask import mask_source_with_lines


class MaskFix(unittest.TestCase):
    def test_fix2_hidden_values(self):
        from mask_fix2_cases import cases
        for name, path, original, expected, _ in cases():
            with self.subTest(name=name, path=path):
                shown, lines = mask_source_with_lines(original, path)
                self.assertEqual(shown, expected)
                self.assertTrue(lines)

    def test_hidden_values_and_metadata(self):
        for cases in positives():
            for name, path, original, expected, private in cases:
                with self.subTest(name=name,path=path):
                    shown, lines = mask_source_with_lines(original,path)
                    self.assertEqual(shown,expected)
                    self.assertTrue(lines)
                    self.assertTrue(all(type(line) is int and 1 <= line <= len(expected.splitlines()) for line in lines))
                    for value in private:
                        for n in range(len(value)-3):
                            if value[n:n+4] not in expected:
                                self.assertNotIn(value[n:n+4],shown)

    def test_ordinary_and_no_metadata(self):
        for cases in controls():
            for name,path,original in cases:
                with self.subTest(name=name,path=path):
                    self.assertEqual(mask_source_with_lines(original,path), (original, ()))
        self.assertEqual(mask_source_with_lines('message = "<hidden value>"','a.py')[1],())
        self.assertEqual(mask_source_with_lines('const a=0;\r\nconst secret="example";\r\nread(a);','a.ts')[1],(2,))


class MaskReaderFix(unittest.TestCase):
    def test_fix2_selections_search_context_and_name_map(self):
        import test_source_outputs
        from mask_fix2_cases import cases
        fixtures = [row[1:] for row in cases()]
        with patch.object(test_source_outputs, "hidden_cases", return_value=fixtures):
            test_source_outputs.SourceOutputs().test_file_slices_search_errors_and_public_names_for_each_fixture()

    def test_correction_corpus_selections_search_and_context(self):
        import test_source_outputs
        fixtures = [row[1:] for group in positives() for row in group]
        from test_mask_fix1_cases import supplemental
        extra, _ = supplemental()
        for name, path, original, expected in extra:
            value = "password" if name == "same-yaml" else "hazel" + "mint"
            fixtures.append((path, original, expected, [value]))
        with patch.object(test_source_outputs,"hidden_cases",return_value=fixtures):
            test_source_outputs.SourceOutputs().test_file_slices_search_errors_and_public_names_for_each_fixture()


class AdditionalMaskControls(unittest.TestCase):
    def test_repeated_config_positions_and_supported_variants(self):
        from test_mask_fix1_cases import supplemental
        positive, ordinary = supplemental()
        for name,path,original,expected in positive:
            with self.subTest(case=name):
                shown,lines = mask_source_with_lines(original,path)
                self.assertEqual(shown,expected)
                self.assertTrue(lines)
        for name,path,original in ordinary:
            with self.subTest(case=name):
                self.assertEqual(mask_source_with_lines(original,path),(original,()))
