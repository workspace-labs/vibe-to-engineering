"""Corrective fixtures for interpolation and short text assembled from separate literals."""
import random
import string
import unittest
from unittest.mock import patch

import test_source_outputs
from source_mask import HIDDEN, mask_source_with_lines


def pieces(seed):
    rng = random.Random(seed)
    return ["".join(rng.choices(string.ascii_letters + string.digits, k=8)) for _ in range(3)]


def interpolations():
    forms = [
        ("view.js", "const ", "`", "${%s}", "", "packet"),
        ("view.ts", "const ", "`", "${%s}", "-", "message"),
        ("page.rb", "", '"', "#{%s}", "", "envelope"),
        ("worker.js", "const ", "`", "${%s}", "", "withPrefix"),
        ("model.py", "", 'f"', "{%s}", "", "packet"),
        ("view.kt", "val ", '"', "$%s", "", "bundle"),
        ("options.ts", "const ", "`", "${%s}", "-", "apiKey"),
    ]
    for i, (path, decl, quote, slot, sep, target) in enumerate(forms):
        values = pieces(19 if target == "withPrefix" else 346 + i)
        if target == "withPrefix":
            values = ["sk_" + "live_", values[0], values[1] + values[2]]
        names = ["first", "middle", "last"] if i % 2 else ["north", "east", "west"]
        rhs = sep.join(slot % name for name in names)
        before, after = [], []
        for name, value in zip(names, values):
            before.append(f'{decl}{name} = "{value}";')
            after.append(f'{decl}{name} = "{HIDDEN}";')
        before.append(f"{decl}{target} = {quote}{rhs}{quote[-1]};")
        after.append(f"{decl}{target} = {quote}{HIDDEN}{quote[-1]};")
        yield path, "\n".join(before), "\n".join(after), values


def additions():
    for seed, name, quote, space in [(6, "buffer", '"', " "), (21, "part", "'", ""), (35, "data", '"', "  ")]:
        first, second = pieces(seed)[:2]
        source = f"let {name} = {quote}{first}{quote};\n{name}{space}+={space}{quote}{second}{quote};\nnew Client({name});"
        expected = f"let {name} = {quote}{HIDDEN}{quote};\n{name}{space}+={space}{quote}{HIDDEN}{quote};\nnew Client({name});"
        yield "reader.ts", source, expected, [first, second]


class JoinedMask(unittest.TestCase):
    def test_interpolated_parts(self):
        for path, original, expected, _ in interpolations():
            with self.subTest(path=path):
                self.assertEqual(mask_source_with_lines(original, path), (expected, (1, 2, 3, 4)))

    def test_two_appended_parts(self):
        for path, original, expected, _ in additions():
            with self.subTest(original=original):
                self.assertEqual(mask_source_with_lines(original, path), (expected, (1, 2)))

    def test_joined_labels_keep_source_and_line_metadata(self):
        for left, right in [("Shipment", "Received"), ("customerId", "StatusV2"), ("catalog", "display"),
                            ("recalculated", "assignments"), ("group2012", "welcome2025"),
                            ("internationalization", "preferences"), ("requestHTML", "ElementRows"),
                            ("XMLHTTPRequest", "Parser"), ("monthlyTotal", "Item3DViewer"), ("firstX", "Projection")]:
            for source in [f'let value="{left}"; value+="{right}";',
                           f'const left="{left}", right="{right}"; const tag=`${{left}}-${{right}}`;']:
                with self.subTest(source=source):
                    self.assertEqual(mask_source_with_lines(source, "view.js"), (source, ()))

    def test_short_random_sections_inside_a_shell_or_make_value(self):
        first, middle, last = pieces(563)
        for path, value in [("launch.sh", first + "/" + middle + "+" + last),
                            ("Makefile", first + "+" + middle + "/" + last)]:
            self.assertEqual(mask_source_with_lines("X=" + value, path), ("X=" + HIDDEN, (1,)))


class JoinedReader(unittest.TestCase):
    def test_reader_slices_search_context_and_name_maps(self):
        with patch("test_source_outputs.hidden_cases", return_value=[*interpolations(), *additions()]):
            test_source_outputs.SourceOutputs().test_file_slices_search_errors_and_public_names_for_each_fixture()
