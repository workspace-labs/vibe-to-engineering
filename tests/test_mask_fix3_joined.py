"""Corrective fixtures for interpolation and short text assembled from separate literals."""
import random
import string
import tempfile
import unittest
from pathlib import Path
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


def separated_interpolations():
    # Supply the expected definition and template spans directly for each language.
    forms = [
        ("view.js", "${%s}", ".", ".", "result", 0),
        ("view.js", "${%s}", ":", ":", "result", 0),
        ("page.php", "{$%s}", "", "", "result", 0),
        ("view.py", "{ %s }", "", "", "result", 0),
        ("page.rb", "#{ %s }", "", "", "result", 0),
        ("view.js", "${ %s }", "", "", "f", 0),
        ("view.js", "${ %s }", "", "", "apiKey", 0),
        ("view.js", "${%s}", "_", "_", "result", 563),
        ("view.js", "${%s}", "/", "/", "result", 563),
    ]
    for left, right, seed in [("!", "!", 0), ("::", "::", 0), ("@", "@", 0), ("#", "#", 0),
                              (" ", " ", 0), ("|", "/", 54), (" + ", " ~ ", 0), ("—", "—", 0)]:
        forms.append(("view.ts", "${%s}", left, right, "output", seed))
    for path, slot, left, right, target, seed in forms:
        values = pieces(seed)
        declarations, expected = [], []
        name_prefix = "const " if path.endswith((".js", ".ts")) else "$" if path.endswith(".php") else ""
        names = ("north", "east", "west")
        for name, val in zip(names, values):
            declarations.append(f'{name_prefix}{name} = "{val}";')
            expected.append(f'{name_prefix}{name} = "{HIDDEN}";')
        opening, closing = ("`", "`") if path.endswith((".js", ".ts")) else ('f"' if path.endswith(".py") else '"', '"')
        assembled = slot % names[0] + left + slot % names[1] + right + slot % names[2]
        declarations.append(f"{name_prefix}{target} = {opening}{assembled}{closing};")
        expected.append(f"{name_prefix}{target} = {opening}{HIDDEN}{closing};")
        yield path, "\n".join(declarations), "\n".join(expected), values


def large_join_source(count):
    return "\n".join(
        f'const a{i}="orders",b{i}="list",c{i}="empty";const row{i}=`${{a{i}}}.${{b{i}}}.${{c{i}}}`;'
        for i in range(count)
    )


class JoinedMask(unittest.TestCase):
    def test_punctuation_and_spaced_interpolations(self):
        for path, source, expected, _ in separated_interpolations():
            with self.subTest(path=path, join=source.splitlines()[-1]):
                self.assertEqual(mask_source_with_lines(source, path), (expected, (1, 2, 3, 4)))

    def test_ordinary_interpolations_keep_their_text_and_have_no_marked_lines(self):
        for values, template in [
            (["orders", "list", "empty"], "${a}.${b}.${c}"),
            (["localhost", "8080"], "${a}:${b}"),
            (["2026", "12", "01"], "${a}-${b}-${c}"),
            (["11", "23", "364"], "v${a}.${b}.${c}"),
            (["button", "primary", "active"], "${a}--${b} ${c}"),
            (["blockName", "elementName", "modifierName"], "${a}__${b}--${c}"),
            (["Margaret", "Hamilton"], "${a} ${b}"),
            (["/account/settings", "notifications"], "${a}/${b}"),
        ]:
            lines = [f'const {name} = "{val}";' for name, val in zip("abc", values)]
            source = "\n".join(lines + [f"const label = `{template}`;"])
            with self.subTest(template=template):
                self.assertEqual(mask_source_with_lines(source, "view.js"), (source, ()))

    def test_known_provider_shape_assembled_from_readable_words_and_punctuation(self):
        values = ("gh" + "p", "customerService", "AccountRecords")
        lines = [f'const {name} = "{val}";' for name, val in zip("abc", values)]
        template = "const label = `${a}_${b}${c}`;"
        expected = [f'const {name} = "{HIDDEN}";' for name in "abc"]
        self.assertEqual(mask_source_with_lines("\n".join(lines + [template]), "view.js"),
                         ("\n".join(expected + [f"const label = `{HIDDEN}`;"]), (1, 2, 3, 4)))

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
    def test_separated_interpolation_ranges_search_context_and_name_maps(self):
        with patch("test_source_outputs.hidden_cases", return_value=list(separated_interpolations())):
            test_source_outputs.SourceOutputs().test_file_slices_search_errors_and_public_names_for_each_fixture()

    def test_large_file_of_separate_joins_can_be_read(self):
        from read_source_files import open_sources
        source = large_join_source(2200)
        with tempfile.TemporaryDirectory() as folder:
            project = Path(folder).resolve()
            (project / "labels.js").write_text(source, encoding="utf-8")
            files = open_sources(project)
            self.assertEqual(files.read_with_lines(b"labels.js"), (source, None, ()))
            files.verify()

    def test_reader_slices_search_context_and_name_maps(self):
        with patch("test_source_outputs.hidden_cases", return_value=[*interpolations(), *additions()]):
            test_source_outputs.SourceOutputs().test_file_slices_search_errors_and_public_names_for_each_fixture()
