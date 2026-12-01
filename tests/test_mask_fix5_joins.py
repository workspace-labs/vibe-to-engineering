"""Hand-labelled separator joins and nearby ordinary code."""
import random
import re
import string
import sys
import unittest
from unittest.mock import patch

from support import ROOT

sys.path.insert(0, str(ROOT / "skills/vibe-to-engineering/scripts"))
from source_mask import HIDDEN, mask_source_with_lines


VALUES = ("@A@", "@B@", "@C@")
MASK_SPAN = re.compile(r"\[\[(.*?)\]\]")


def js_bindings():
    return 'const a = "[[@A@]]";\nconst b = "[[@B@]]";\nconst c = "[[@C@]]";\n'


def table_forms():
    js = js_bindings()
    for sep_name, separator in (("newline", r"\n"), ("tab", r"\t"), ("hex", r"\x2e")):
        yield ("template-" + sep_name, "sample.js",
               js + "const packet = `[[${a}" + separator + "${b}" + separator + "${c}]]`;")
    yield ("template-leading-space", "sample.js", js + "const packet = `[[ ${a}.${b}.${c}]]`;")
    yield ("template-argument", "sample.js", js + r"send(`[[${a}\t${b}\t${c}]]`);")
    for sep_name, separator in (("dot", "."), ("colon", ":"), ("escaped-newline", r"\n")):
        literal = '"[[' + separator + ']]"'
        yield ("addition-" + sep_name, "sample.js", js + f"const packet = a + {literal} + b + {literal} + c;")
    yield ("concat", "sample.js", js + 'const packet = a.concat("[[.]]", b, "[[.]]", c);')
    yield ("concat-argument", "sample.js", js + 'send(a.concat("[[.]]", b).concat("[[.]]", c));')
    constants = js + 'const separator = "[[.]]";\n'
    yield ("constant-addition", "sample.js", constants + "const packet = a + separator + b + separator + c;")
    yield ("constant-template", "sample.js", constants + "const packet = `[[${a}${separator}${b}${separator}${c}]]`;")
    yield ("members", "sample.js", '''const p = {
  a: "[[@A@]]",
  b: "[[@B@]]",
  c: "[[@C@]]"
};
const packet = p.a + "[[.]]" + p.b + "[[.]]" + p.c;''')
    yield ("members-constant", "sample.js", '''const p = {
  a: "[[@A@]]",
  b: "[[@B@]]",
  c: "[[@C@]]"
};
const separator = "[[.]]";
send(p.a + separator + p.b + separator + p.c);''')
    yield ("implicit-python", "sample.py", '''packet = (
    "[[@A@]]"
    "[[.]]"
    "[[@B@]]"
    "[[.]]"
    "[[@C@]]"
)''')
    yield ("implicit-python-on-one-line", "sample.py",
           'packet = "[[@A@]]" "[[.]]" "[[@B@]]" "[[.]]" "[[@C@]]"')


def append_forms():
    yield ("php-dot", "sample.php", '''$a = "[[@A@]]";
$b = "[[@B@]]";
$c = "[[@C@]]";
$packet = $a . "[[::]]" . $b . "[[::]]" . $c;''')
    yield ("augmented-addition", "sample.js", '''let packet = "[[@A@]]";
packet += "[[:]]";
packet += "[[@B@]]";
packet += "[[:]]";
packet += "[[@C@]]";''')
    yield ("array-appends", "sample.js", '''const pieces = [];
pieces.push("[[@A@]]", "[[::]]");
pieces.push("[[@B@]]", "[[::]]");
pieces.push("[[@C@]]");
const packet = pieces.join("");''')
    yield ("python-join-receiver", "sample.py", '''pieces = Joinable()
pieces.append("[[@A@]]")
pieces.append("[[@B@]]")
pieces.append("[[@C@]]")
pieces.join(".")''')
    yield ("builder-appends", "Sample.java", '''StringBuilder packet = new StringBuilder();
packet.append("[[@A@]]");
packet.append("[[ ]]");
packet.append("[[@B@]]");
packet.append("[[ ]]");
packet.append("[[@C@]]");''')


def private_values():
    rng = random.Random(0)
    return tuple("".join(rng.choices(string.ascii_letters + string.digits, k=8)) for _ in VALUES)


def cases(forms):
    private = private_values()
    for form, path, marked in forms:
        original = MASK_SPAN.sub(r"\1", marked)
        for placeholder, value in zip(VALUES, private):
            original = original.replace(placeholder, value)
        expected = MASK_SPAN.sub(HIDDEN, marked)
        lines = tuple(sorted({marked.count("\n", 0, match.start()) + 1 for match in MASK_SPAN.finditer(marked)}))
        yield form, (path, original, expected, private), lines


class SeparatorMask(unittest.TestCase):
    def test_reported_joins_hide_each_marked_value(self):
        for form, (path, original, expected, _), lines in cases(table_forms()):
            with self.subTest(form=form):
                self.assertEqual(mask_source_with_lines(original, path), (expected, lines))

    def test_dot_and_append_forms_hide_each_marked_value(self):
        for form, (path, original, expected, _), lines in cases(append_forms()):
            with self.subTest(form=form):
                self.assertEqual(mask_source_with_lines(original, path), (expected, lines))

    def test_ordinary_labels_keep_source_and_metadata_in_both_forms(self):
        for values, separators in [
            (("orders", "list", "empty"), (".", ".")),
            (("localhost", "8080"), (":",)),
            (("2026", "12", "01"), ("-", "-")),
            (("11", "23", "364"), (".", ".")),
            (("button", "primary", "active"), ("--", " ")),
            (("blockName", "elementName", "modifierName"), ("__", "--")),
            (("Margaret", "Hamilton"), (" ",)),
            (("/account/settings", "notifications"), ("/",)),
        ]:
            names = "abc"[:len(values)]
            declarations = [f'const {name} = "{value}";' for name, value in zip(names, values)]
            template = "${a}"
            addition = "a"
            for separator, name in zip(separators, names[1:]):
                template += separator + "${" + name + "}"
                addition += f' + "{separator}" + {name}'
            for expression in ("`" + template + "`", addition):
                with self.subTest(expression=expression, values=values):
                    source = "\n".join(declarations + ["const label = " + expression + ";"])
                    self.assertEqual(mask_source_with_lines(source, "view.js"), (source, ()))

    def test_private_join_does_not_mask_separator_in_an_ordinary_key(self):
        marked = js_bindings() + (
            r'const packet = a + "[[\u002e]]" + b + "[[\u002e]]" + c;' "\n"
            r'const label = "orders" + "\u002e" + "list" + "\u002e" + "empty";'
        )
        fixture = ("shared-escape", "sample.js", marked)
        _, (path, original, expected, _), lines = next(cases([fixture]))
        self.assertEqual(mask_source_with_lines(original, path), (expected, lines))

    def test_single_character_table_keeps_source_and_metadata(self):
        source = '''alphabet = (
    "q" "." "V" ":" "3" "\\n" "z" "." "X" ":" "7" "\\n"
    "k" "." "W" ":" "0" "\\n" "n" "." "R" ":" "8" "\\n"
)'''
        plain_alphabet = 'alphabet = (' + " ".join(f'"{c}"' for c in string.ascii_lowercase) + ')'
        for table in (source, plain_alphabet):
            self.assertEqual(mask_source_with_lines(table, "table.py"), (table, ()))


class SeparatorReader(unittest.TestCase):
    def test_ranges_search_guesses_context_and_name_maps(self):
        import test_source_outputs
        fixtures = [case for _, case, _ in cases([*table_forms(), *append_forms()])]
        with patch.object(test_source_outputs, "hidden_cases", return_value=fixtures):
            test_source_outputs.SourceOutputs().test_file_slices_search_errors_and_public_names_for_each_fixture()
