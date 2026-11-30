"""Source ranges, labels and near-neighbour controls for the six literal-context corrections."""
import random
import re
import string
import sys
import unittest
from unittest.mock import patch

from support import ROOT

sys.path.insert(0, str(ROOT / "skills/vibe-to-engineering/scripts"))
from source_mask import HIDDEN, mask_source_with_lines


def values():
    rng = random.Random(301126)
    return ("maple" + "cedar", "".join(rng.choices(string.ascii_letters + string.digits, k=40)))


def positives():
    word, random_value = values()
    rng = random.Random(73)
    short_mixed = "".join(rng.choices(string.ascii_letters, k=10))
    short_consonants = "".join(rng.choices("bcdfgjkpqvwxz", k=10))

    def expand(part):
        return part.replace("VALUE", word).replace("RANDOM", random_value)

    templates = {
        "F05.3": [
            ("x.ts", 'const pw = process.env.DB_PASSWORD ??\n  "{|VALUE|}";'),
            ("x.js", "let fallback = process.env.SERVICE_SECRET\n  ?? '{|VALUE|}';"),
            ("x.tsx", 'const mode =\r\n process.env.ACCESS_TOKEN ??\r\n "{|VALUE|}";'),
        ],
        "F05.4": [
            ("x.cs", 's = "Server=x; Password = {|VALUE|}; Database=y";'),
            ("x.py", "cfg = 'host=db pwd\t=\t{|VALUE|} port=22'"),
            ("x.go", 'cfg := "Server=local; User Password  ={|VALUE|};Mode=reader"'),
        ],
        "F05.5": [
            ("Dockerfile", "ENV X {|RANDOM|}"),
            ("Dockerfile.dev", "env DESTINATION\t{|RANDOM|}"),
            ("Dockerfile.test", 'ENV  ADDRESS  "{|RANDOM|}"'),
            ("x.sh", "curl '-uadmin:{|VALUE|}'"),
            ("x.bash", 'curl  "-uservice:{|VALUE|}" https://example.invalid'),
            ("x.zsh", "curl\t'--user=guest:{|VALUE|}'"),
        ],
        "F06.2": [
            ("x.js", '{ Authorization: `{|Bearer ${token ?? "VALUE"}|}` }'),
            ("x.py", """{'Authorization': f"{|Bearer {token or 'VALUE'}|}"}"""),
            ("x.ts", '{ Authorization: "{|Bearer VALUE|}" }'),
            ("x.py", "{'Authorization': '{|Basic VALUE|}'}"),
            ("x.js", '{ Authorization: `{|Token VALUE|}` }'),
            ("x.py", '''{'Authorization': "{|Bearer {token}|}"}'''),
        ],
        "F06.3": [
            ("x.tsx", '<input type="password" value={"{|VALUE|}"} />'),
            ("x.js", '<input type="password" value={"{|VALUE|}"} />'),
            ("x.mjs", '<input type="password" value={"{|VALUE|}"} />'),
            ("x.jsx", "<input defaultValue={ '{|VALUE|}' } type='password'/>"),
            ("x.tsx", '<input type="password" value={"{|VALUE}suffix|}"} />'),
            ("x.html", '<input value={|{VALUE}|} type=password>'),
            ("x.html", '<input value={|VALUE|} type=password>'),
            ("x.html", '<input type=password value="{|VALUE|}">'),
        ],
        "F06.4": [
            ("x.txt", "Authorization: Bearer {|VALUE|}"),
            ("x.sh", "curl -H 'Authorization: Bearer {|VALUE|}'"),
            ("x.py", 'message = "Use Authorization: Bearer {|VALUE|} for this request"'),
            ("x.ts", 'header.set("Authorization", "{|Bearer VALUE|}");'),
            ("x.py", 'msg = "Allow Bearer {|RANDOM|} for this operation"'),
            ("x.sh", 'echo "Received Bearer {|' + short_mixed + '|} from caller"'),
            ("x.js", 'const msg = "Received Bearer {|' + short_consonants + '|} from caller";'),
            ("x.py", 'msg = "Allow Bearer {|ghp_RANDOM|} for this operation"'),
            ("x.js", 'const raw="Bearer {|VALUE|}";'),
        ],
    }
    for item, rows in templates.items():
        for path, marked in rows:
            span = re.search(r"\{\|(.*?)\|\}", marked)
            source = expand(marked.replace("{|", "").replace("|}", ""))
            expected = marked[:span.start()] + HIDDEN + marked[span.end():]
            yield item, (path, source, expected, [expand(span[1])])


def ordinary():
    return {
        "F06.2": [
            ("x.ts", '{ Authorization: `Bearer ${token}` }'),
            ("x.js", '{ Authorization: `Bearer ${token ?? other}` }'),
            ("x.js", '{ Authorization: `Bearer ${\n  token ??\n  other\n}` }'),
            ("x.js", '{ Authorization: `Token ${session?.token || getToken()}` }'),
            ("x.py", "{'Authorization': f'Token {current or previous}'}"),
            ("x.py", '{"Authorization": f"Bearer {token}"}'),
            ("x.jsx", 'const options = { Authorization: `Basic ${user.key}` };'),
            ("x.py", "{'Authorization': f'Token {session.token}'}"),
            ("x.js", '{ Authorization: `Token ${ accessToken }` }'),
        ],
        "F06.3": [
            ("x.tsx", '<input type="password" value={password} />'),
            ("x.js", '<input type="password" value={password} />'),
            ("x.cjs", '<input type="password" value={form.value} />'),
            ("x.jsx", '<input type="password" value={form.password} />'),
            ("x.tsx", "<input defaultValue={initial} type='password'/>"),
            ("x.tsx", '<input type=password defaultValue={ draft.first } />'),
        ],
        "F06.4": [
            ("x.py", 'msg = "Only Bearer tokens are supported"'),
            ("x.ts", 'const help = "Only Bearer tokens.";'),
            ("x.js", 'const help = "Reject Bearer credentials!";'),
            ("x.ts", 'const message = "Bearer authentication requires a login";'),
            ("x.js", 'throw Error("Choose Bearer credentials");'),
        ],
    }


class ContextCorrections(unittest.TestCase):
    def test_awaited_javascript_header_references_and_literal_arguments(self):
        from test_important_signal_priority import from_source
        for expression in ("await getToken()", "await current", "  await\tclient.token()  ",
                           "await\n session.key", "cached ?? await loader.read()", "getToken()"):
            source = "{ Authorization: `Bearer ${" + expression + "}` }"
            with self.subTest(expression=expression):
                self.assertEqual(mask_source_with_lines(source, "request.ts"), (source, ()))
                self.assertIsNone(from_source("request.ts", source))

        value = "".join(random.Random(4206).choices(string.ascii_lowercase, k=10))
        for expression in ("get('" + value + "')", 'await get("' + value + '")',
                           "cached ?? await client.read('" + value + "')"):
            source = "{ Authorization: `Bearer ${" + expression + "}` }"
            with self.subTest(expression=expression):
                expected = "{ Authorization: `" + HIDDEN + "` }"
                self.assertEqual(mask_source_with_lines(source, "request.ts"), (expected, (1,)))

    def test_literal_values(self):
        for item, (path, source, expected, private) in positives():
            with self.subTest(item=item, source=source):
                line = source[:source.index(private[0])].count("\n")+1
                self.assertEqual(mask_source_with_lines(source, path), (expected, (line,)))

    def test_header_references_do_not_promote_files(self):
        from test_important_signal_priority import from_source
        for path, source in ordinary()["F06.2"]:
            with self.subTest(path=path, source=source):
                self.assertIsNone(from_source(path, source))

    def test_readable_and_no_key_metadata(self):
        for item, rows in ordinary().items():
            for path, source in rows:
                with self.subTest(item=item, source=source):
                    self.assertEqual(mask_source_with_lines(source, path), (source, ()))


class ContextReader(unittest.TestCase):
    def test_ranges_guesses_context_and_names(self):
        import test_source_outputs
        cases = [row for item, row in positives() if item.startswith("F05")]
        with patch.object(test_source_outputs, "hidden_cases", return_value=cases):
            test_source_outputs.SourceOutputs().test_file_slices_search_errors_and_public_names_for_each_fixture()
