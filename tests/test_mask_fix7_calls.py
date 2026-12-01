"""Hand-labelled calls and object wrappers that assemble literal values."""
from itertools import product
import unittest
from unittest.mock import patch

from test_mask_fix5_joins import VALUES, cases
from test_mask_fix6_layouts import literal, plus
from source_mask import mask_source_with_lines


POSITIONS = ("assigned", "returned", "argument")
SEPARATORS = ("", ".", "-", r"\n")


def arguments(opening, closing, items, multiline, trailing=False):
    if multiline:
        return opening + "\n    " + ",\n    ".join(items) + ("," if trailing else "") + "\n" + closing
    return opening + ", ".join(items) + closing


def call(name, args, multiline, trailing=False):
    return name + arguments("(", ")", args, multiline, trailing)


def placed(definitions, assigned, expression, position, ending):
    if position == "assigned":
        line = assigned + " = " + expression
    elif position == "returned":
        line = "return " + expression
    else:
        line = "send(" + expression + ")"
    return "\n".join([*definitions, line + ending])


def scalar_call_forms(values, separators, multiline, hidden):
    """The final field is the expression with individually marked source spans."""
    names = ("p1", "p2", "p3")[:len(values)]
    literal_values = [literal(value, hidden) for value in values]
    ordinary_defs = [f"{name} = {piece}" for name, piece in zip(names, literal_values)]
    # List joins take a single separator. For controls with mixed separators,
    # combine the nonuniform prefix in one literal.
    join_prefix = "".join(value + sep for value, sep in zip(values[:-2], separators[:-1]))
    sep = literal(separators[-1], False)

    def join_pieces(named, declarations, prefix, suffix):
        if len(set(separators)) == 1:
            return named, declarations
        merged, other = (literal(join_prefix + values[-2], hidden), literal_values[-1])
        return named[-2:], [f"{prefix}{name} = {piece}{suffix}" for name, piece in zip(named[-2:], (merged, other))]

    def formatted(slots):
        pieces = [slot + separator for slot, separator in zip(slots, separators)] + [slots[-1]]
        return literal("".join(pieces), False)

    python_names, python_defs = join_pieces(names, ordinary_defs, "", "")
    inline = literal_values if len(set(separators)) == 1 else [
        literal(join_prefix + values[-2], hidden), literal_values[-1],
    ]
    for label, collection, contents, definitions in [
        ("list", ("[", "]"), python_names, python_defs),
        ("tuple", ("(", ")"), python_names, python_defs),
        ("literals", ("[", "]"), inline, []),
    ]:
        group = arguments(*collection, contents, multiline)
        yield "python-" + label, "sample.py", definitions, "packet", "", sep + ".join(" + group + ")"
    percent = formatted(["%s"] * len(values))
    braces = formatted(["{}"] * len(values))
    numbered = formatted(["{%d}" % i for i in range(len(values))])
    yield "python-format", "sample.py", ordinary_defs, "packet", "", call(braces + ".format", names, multiline)
    yield "python-percent", "sample.py", ordinary_defs, "packet", "", percent + " % " + arguments("(", ")", names, multiline)
    ruby_names = tuple(name.upper() for name in names)
    ruby_defs = [f"{name} = {piece}" for name, piece in zip(ruby_names, literal_values)]
    yield "ruby-format", "sample.rb", ruby_defs, "packet", "", call("format", (percent, *ruby_names), multiline)
    php_names = tuple("$" + name for name in names)
    php_defs = [f"{name} = {piece};" for name, piece in zip(php_names, literal_values)]
    yield "php-sprintf", "sample.php", php_defs, "$packet", ";", call("sprintf", (percent, *php_names), multiline)

    for label, path, prefix, assigned, ending, join_name, format_name, template in [
        ("kotlin", "Sample.kt", "val ", "val packet", "", "", percent + ".format", None),
        ("java", "Sample.java", "final String ", "String packet", ";", "String.join", "String.format", percent),
        ("csharp", "Sample.cs", "const string ", "string packet", ";", "string.Join", "string.Format", numbered),
        ("go", "sample.go", "const ", "var packet", "", "", "fmt.Sprintf", percent),
    ]:
        definitions = [f"{prefix}{line}{ending}" for line in ordinary_defs]
        selected, join_defs = join_pieces(names, definitions, prefix, ending)
        if label == "kotlin":
            joined = call("listOf", selected, multiline) + ".joinToString(" + sep + ")"
        elif label == "go":
            group = "[]string" + arguments("{", "}", selected, multiline, trailing=True)
            joined = call("strings.Join", (group, sep), multiline, trailing=True)
        else:
            joined = call(join_name, (sep, *selected), multiline)
        yield label + "-join", path, join_defs, assigned, ending, joined
        format_args = names if template is None else (template, *names)
        yield label + "-format", path, definitions, assigned, ending, call(
            format_name, format_args, multiline, trailing=label == "go",
        )


def object_call_forms(values, separators, multiline, hidden):
    fields = ("p1", "p2", "p3")[:len(values)]
    members = [f"{key}: {literal(value, hidden)}" for key, value in zip(fields, values)]
    body = arguments("{", "}", members, multiline)
    for label, wrapped in [
        ("seal", "Object.seal(" + body + ")"),
        ("generic-freeze", "Object.freeze<Parts>(" + body + ")"),
        ("angle-assertion", "<Parts>" + body),
    ]:
        access = ["pieces." + key for key in fields]
        expression = plus(access, separators, hidden)
        if multiline:
            expression = expression.replace(" + ", " +\n    ")
        yield "typescript-" + label, "sample.ts", ["const pieces = " + wrapped + ";"], "const packet", ";", expression


def call_forms(values, separators, position, multiline, hidden):
    forms = [*scalar_call_forms(values, separators, multiline, hidden),
             *object_call_forms(values, separators, multiline, hidden)]
    for label, path, definitions, assigned, ending, expression in forms:
        yield label, path, placed(definitions, assigned, expression, position, ending)


class CallMask(unittest.TestCase):
    def test_calls_and_object_wrappers_hide_the_marked_pieces(self):
        for position, multiline, separator in product(POSITIONS, (False, True), SEPARATORS):
            fixtures = call_forms(VALUES, (separator, separator), position, multiline, True)
            for label, (path, original, expected, _), lines in cases(fixtures):
                with self.subTest(form=label, position=position, multiline=multiline, separator=separator):
                    self.assertEqual(mask_source_with_lines(original, path), (expected, lines))

    def test_ordinary_values_keep_source_and_metadata(self):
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
            for position, multiline in product(POSITIONS, (False, True)):
                for label, path, source in call_forms(values, separators, position, multiline, False):
                    with self.subTest(form=label, values=values, position=position, multiline=multiline):
                        self.assertEqual(mask_source_with_lines(source, path), (source, ()))

        transport_labels = (("utf-8", "text/html", "GET"), ("POST", "application/json", "UTF-16"))
        for values, position, multiline, separator in product(transport_labels, POSITIONS, (False, True), SEPARATORS):
            for label, path, definitions, assigned, ending, expression in scalar_call_forms(
                    values, (separator, separator), multiline, False):
                with self.subTest(form=label, values=values, position=position, multiline=multiline, separator=separator):
                    source = placed(definitions, assigned, expression, position, ending)
                    self.assertEqual(mask_source_with_lines(source, path), (source, ()))

    def test_common_paths_keep_their_arguments(self):
        values = ('"/api/v1"', '"users"', '"all"')
        for name, path in (("os.path.join", "sample.py"), ("path.join", "sample.js")):
            for position, multiline in product(POSITIONS, (False, True)):
                with self.subTest(call=name, position=position, multiline=multiline):
                    expression = call(name, values, multiline)
                    source = placed([], "result", expression, position, "")
                    self.assertEqual(mask_source_with_lines(source, path), (source, ()))

    def test_repeated_call_arguments_share_the_existing_work_limit(self):
        repeats = 512
        names = ", ".join(["piece"] * repeats)
        template = "{}" * repeats
        calls = {"join": f'"".join([{names}])', "format": f'"{template}".format({names})'}
        for value, (method, expression) in product(("", "a"), calls.items()):
            definition = " + ".join([literal(value, False)] * repeats)
            source = f"piece = {definition}\nreturn {expression}"
            with self.subTest(empty=not value, call=method):
                with self.assertRaisesRegex(ValueError, "^source exceeds masking complexity limit$"):
                    mask_source_with_lines(source, "sample.py")


class CallReader(unittest.TestCase):
    def test_ranges_search_guesses_context_and_name_maps(self):
        import test_source_outputs
        forms = call_forms(VALUES, (".", "."), "argument", True, True)
        fixtures = [case for _, case, _ in cases(forms)]
        with patch.object(test_source_outputs, "hidden_cases", return_value=fixtures):
            test_source_outputs.SourceOutputs().test_file_slices_search_errors_and_public_names_for_each_fixture()
