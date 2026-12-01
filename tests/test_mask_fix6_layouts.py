"""Hand-labelled declarations and layouts that assemble literal values."""
from textwrap import indent
import unittest
from unittest.mock import patch

from test_mask_fix5_joins import VALUES, cases
from source_mask import mask_source_with_lines


def mark(value, hidden):
    return "[[" + value + "]]" if value and hidden else value


def literal(value, hidden):
    return '"' + mark(value, hidden) + '"'


def interleave(values, separators):
    parts = [values[0]]
    for separator, value in zip(separators, values[1:]):
        if separator:
            parts.append(separator)
        parts.append(value)
    return parts


def plus(names, separators, hidden):
    return " + ".join(interleave(names, [literal(s, hidden) if s else "" for s in separators]))


def interpolation(names, separators, slot, quote, hidden):
    value = "".join(interleave([slot % name for name in names], separators))
    return quote + mark(value, hidden) + quote[-1]


def scalar_forms(values, separators, hidden):
    for label, path, declaration, tail, target, slot, quote in [
        ("kotlin", "Sample.kt", "const val %s", "", "val packet", "${%s}", '"'),
        ("private-kotlin", "Sample.kt", "private const val %s", "", "val packet", "${%s}", '"'),
        ("csharp", "Sample.cs", "const string %s", ";", "const string packet", "", ""),
        ("static-csharp", "Sample.cs", "private static readonly string %s", ";",
         "string packet", "{%s}", '$"'),
        ("final-python", "sample.py", "%s: Final[str]", "", "packet", "{%s}", 'f"'),
        ("frozen-ruby", "sample.rb", "%s", ".freeze", "packet", "#{%s}", '"'),
    ]:
        names = ("P1", "P2", "P3") if path.endswith(".rb") else ("p1", "p2", "p3")
        names = names[:len(values)]
        definitions = "\n".join(
            declaration % name + " = " + literal(value, hidden) + tail
            for name, value in zip(names, values)
        )
        ending = ";" if path.endswith(".cs") else ""
        yield label + "-addition", path, definitions + f"\n{target} = {plus(names, separators, hidden)}{ending}"
        if slot:
            result = interpolation(names, separators, slot, quote, hidden)
            yield label + "-interpolation", path, definitions + f"\n{target} = {result}{ending}"


def object_forms(values, separators, hidden):
    names = ("p1", "p2", "p3")[:len(values)]
    body = "{ " + ", ".join(f"{name}: {literal(value, hidden)}" for name, value in zip(names, values)) + " }"
    for label, declaration in [
        ("typed-object", "const o: Parts = %s;"),
        ("generic-object", "const o: Record<string, string> = %s;"),
        ("multiline-generic-object", "const o: Record<\n  string,\n  string\n> = %s;"),
        ("compact-generic-object", "const o: Record<string, string>=%s;"),
        ("frozen-object", "const o = Object.freeze(%s);"),
        ("typed-frozen-object", "const o: Parts = Object.freeze(%s);"),
        ("parenthesized-object", "const o = (%s);"),
        ("typed-parenthesized-object", "const o: Parts = (%s);"),
    ]:
        result = plus(["o." + name for name in names], separators, hidden)
        yield label, "sample.ts", declaration % body + f"\nconst packet = {result};"


def adjacent_forms(values, separators, hidden):
    literals = [literal(piece, hidden) for piece in interleave(values, separators)]
    block = indent("\n".join(literals), "    ")
    for label, source in [
        ("later-argument", f"send(\n    url,\n{block},\n)"),
        ("keyword-argument", f"send(\n    url,\n    payload=\n{block},\n)"),
        ("list-item", f'records = [\n    "start",\n{block},\n    "end",\n]'),
        ("dictionary-value", f'records = {{\n    "payload":\n{block},\n}}'),
        ("backslash-continuation", "packet = " + " \\\n    ".join(literals)),
    ]:
        yield label, "sample.py", source


def implode_forms(values, separators, hidden):
    names = ("$a", "$b", "$c")[:len(values)]
    # implode has one separator. Keep a differently separated suffix in one
    # literal when spelling the two ordinary CSS labels with mixed separators.
    if separators[0] != separators[-1]:
        values = values[0], "".join(interleave(values[1:], separators[1:]))
        names = names[:len(values)]
    definitions = "\n".join(f"{key} = {literal(value, hidden)};" for key, value in zip(names, values))
    arguments = ", ".join(names)
    separator = literal(separators[0], hidden)
    for name in ("implode", "join"):
        yield name, "sample.php", definitions + f"\n$packet = {name}({separator}, [{arguments}]);"


def positive_forms(factory):
    for name, separator in [("none", ""), ("dot", "."), ("colon", ":"), ("escape", r"\n")]:
        for variant, path, source in factory(VALUES, (separator, separator), True):
            yield variant + "-" + name, path, source


def go_forms():
    for declaration in ("const", "var"):
        definitions = "\n".join(
            f'{declaration} {name} string = "{mark(value, True)}"'
            for name, value in zip(("x", "y", "z"), VALUES)
        )
        yield declaration, "sample.go", definitions + '\nvar packet = x + "[[.]]" + y + "[[.]]" + z'


class DeclarationMask(unittest.TestCase):
    def assert_hidden_forms(self, forms):
        for form, (path, original, expected, _), lines in cases(forms):
            with self.subTest(form=form):
                self.assertEqual(mask_source_with_lines(original, path), (expected, lines))

    def test_typed_scalars_and_frozen_constants(self):
        self.assert_hidden_forms(positive_forms(scalar_forms))

    def test_declared_objects(self):
        self.assert_hidden_forms(positive_forms(object_forms))

    def test_adjacent_string_layouts(self):
        self.assert_hidden_forms(positive_forms(adjacent_forms))

    def test_php_implode_and_join(self):
        self.assert_hidden_forms(positive_forms(implode_forms))

        source = '''define("P1", "[[@A@]]");
define("P2", "[[@B@]]");
define("P3", "[[@C@]]");
$packet = implode("[[.]]", [P1, P2, P3]);'''
        self.assert_hidden_forms([("defined-php-constants", "sample.php", source)])

    def test_go_typed_const_and_var_keep_their_name(self):
        self.assert_hidden_forms(go_forms())

    def test_ordinary_labels_keep_source_and_metadata(self):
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
            for factory in (scalar_forms, object_forms, adjacent_forms, implode_forms):
                for form, path, source in factory(values, separators, False):
                    with self.subTest(form=form, values=values):
                        self.assertEqual(mask_source_with_lines(source, path), (source, ()))

    def test_multiline_one_letter_list_stays_readable(self):
        letters = "\n".join(f'    "{letter}"' for letter in "abcdefghijklmnopqrstuvwxyz")
        for items in (letters, ",\n".join(letters.splitlines())):
            source = 'alphabet = [\n    "start",\n' + items + ',\n    "end",\n]\n'
            self.assertEqual(mask_source_with_lines(source, "table.py"), (source, ()))


class DeclarationReader(unittest.TestCase):
    def test_ranges_search_guesses_context_and_name_maps(self):
        import test_source_outputs
        # Exercise each declaration and layout through real saved-file reads.
        forms = []
        for factory in (scalar_forms, object_forms, adjacent_forms, implode_forms):
            forms.extend(factory(VALUES, (".", "."), True))
        fixtures = [case for _, case, _ in cases(forms)]
        with patch.object(test_source_outputs, "hidden_cases", return_value=fixtures):
            test_source_outputs.SourceOutputs().test_file_slices_search_errors_and_public_names_for_each_fixture()
