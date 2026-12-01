"""Hand-labelled named arguments and complete HTTP metadata labels."""
from itertools import product
import random
import string
import unittest
from unittest.mock import patch

from test_mask_fix5_joins import VALUES, cases
from test_mask_fix6_layouts import literal
from test_mask_fix7_calls import SEPARATORS, call
from source_mask import HIDDEN, mask_source_with_lines


ARGUMENT_POSITIONS = ("first", "middle", "last")


def format_call(values, separator, language, name, multiline, hidden):
    names = ("p", "q", "r") if language == "ruby" else ("$p", "$q", "$r")
    ending = "" if language == "ruby" else ";"
    definitions = [f"{key} = {literal(value, hidden)}{ending}" for key, value in zip(names, values)]
    template = literal(separator.join(["%s"] * len(names)), False)
    return definitions, call(name, (template, *names), multiline)


def named_call_forms(values, separator, position, multiline, hidden=False):
    for label, language, name, command in [
        ("ruby-format", "ruby", "format", False),
        ("ruby-kernel", "ruby", "Kernel.format", False),
        ("ruby-command", "ruby", "format", True),
        ("ruby-kernel-command", "ruby", "Kernel.format", True),
        ("php-sprintf", "php", "sprintf", False),
        ("php-global", "php", r"\sprintf", False),
    ]:
        definitions, expression = format_call(values, separator, language, name, multiline, hidden)
        path, other, ending = ("sample.rb", "u", "") if language == "ruby" else ("sample.php", "$u", ";")
        named = "k: " + expression
        trailing = "tail: " + other
        args = {
            "first": (named, trailing),
            "middle": (other, named, trailing),
            "last": (other, named),
        }[position]
        if command:
            joiner = ",\n  " if multiline else ", "
            invocation = "send " + joiner.join(args)
        else:
            invocation = call("send", args, multiline)
        yield label, path, "\n".join([*definitions, invocation + ending])


def branch_call_forms(values, separator, multiline, hidden):
    ruby, ruby_call = format_call(values, separator, "ruby", "format", multiline, hidden)
    php, php_call = format_call(values, separator, "php", "sprintf", multiline, hidden)
    yield "ruby-hash", "sample.rb", "\n".join([*ruby, "data = { k: " + ruby_call + " }"])
    yield "ruby-ternary", "sample.rb", "\n".join([*ruby, "data = ready ? empty : " + ruby_call])
    yield "php-ternary", "sample.php", "\n".join([*php, "$data = $ready ? $empty : " + php_call + ";"])


def media_forms(values, hidden=False):
    pieces = tuple(literal(value, hidden) for value in values)
    yield "python-join", "sample.py", 'z = "".join([' + ", ".join(pieces) + "])"
    definitions = [f"final String {key} = {piece};" for key, piece in zip("pqr", pieces)]
    yield "java-join", "Sample.java", "\n".join([*definitions, 'String z = String.join("", p, q, r);'])


class CallContexts(unittest.TestCase):
    def assert_hidden_forms(self, fixtures):
        for label, (path, source, expected, _), lines in cases(fixtures):
            with self.subTest(form=label):
                self.assertEqual(mask_source_with_lines(source, path), (expected, lines))

    def test_named_arguments_hide_only_the_marked_pieces(self):
        for separator, position, multiline in product(SEPARATORS, ARGUMENT_POSITIONS, (False, True)):
            with self.subTest(separator=separator, position=position, multiline=multiline):
                self.assert_hidden_forms(named_call_forms(VALUES, separator, position, multiline, True))

    def test_hash_values_and_ternary_alternatives_keep_call_detection(self):
        for separator, multiline in product(SEPARATORS, (False, True)):
            with self.subTest(separator=separator, multiline=multiline):
                self.assert_hidden_forms(branch_call_forms(VALUES, separator, multiline, True))

    def test_method_calls_stay_readable(self):
        for language, name in [
            ("ruby", "Formatter::format"),
            ("ruby", "Formatter.format"),
            ("php", "Formatter::sprintf"),
            ("php", "$formatter->sprintf"),
        ]:
            path, ending = ("sample.rb", "") if language == "ruby" else ("sample.php", ";")
            for separator, multiline in product(SEPARATORS, (False, True)):
                definitions, expression = format_call(VALUES, separator, language, name, multiline, False)
                fixture = (name, path, "\n".join([*definitions, "send(k: " + expression + ")" + ending]))
                for _, (path, source, _, _), _ in cases([fixture]):
                    with self.subTest(method=name, separator=separator, multiline=multiline):
                        self.assertEqual(mask_source_with_lines(source, path), (source, ()))

    def test_arbitrary_media_subtypes_do_not_exempt_already_hidden_values(self):
        # Each seed gives three values that 184e015 hid in both languages.
        for prefix, seed in [
            ("text", 1), ("application", 41), ("image", 2), ("audio", 2),
            ("font", 1), ("multipart", 0), ("video", 2),
        ]:
            rng = random.Random(seed)
            alphabet = string.ascii_lowercase + string.digits
            values = tuple(prefix + "/" + rng.choice(string.ascii_lowercase) + "".join(rng.choices(alphabet, k=9))
                           for _ in VALUES)
            expected = {
                label: (source, (1,) if language.endswith(".py") else (1, 2, 3))
                for label, language, source in media_forms((HIDDEN,) * len(values))
            }
            for label, path, source in media_forms(values):
                with self.subTest(form=label, prefix=prefix):
                    self.assertEqual(mask_source_with_lines(source, path), expected[label])

    def test_complete_known_http_labels_remain_readable(self):
        for values in [
            ("GET", "utf-8", "text/html"),
            ("POST", "application/json", "UTF-16"),
            ("application/octet-stream", "image/png", "text/plain"),
            ("image/svg+xml", "multipart/form-data", "US-ASCII"),
        ]:
            for label, path, source in media_forms(values):
                with self.subTest(form=label, values=values):
                    self.assertEqual(mask_source_with_lines(source, path), (source, ()))
            for label, path, source in named_call_forms(values, ".", "middle", True):
                with self.subTest(form=label, values=values):
                    self.assertEqual(mask_source_with_lines(source, path), (source, ()))


class CallContextsReader(unittest.TestCase):
    def test_ranges_search_guesses_context_and_name_maps(self):
        import test_source_outputs
        forms = [*named_call_forms(VALUES, ".", "middle", True, True),
                 *branch_call_forms(VALUES, "-", True, True)]
        fixtures = [case for _, case, _ in cases(forms)]
        with patch.object(test_source_outputs, "hidden_cases", return_value=fixtures):
            test_source_outputs.SourceOutputs().test_file_slices_search_errors_and_public_names_for_each_fixture()
