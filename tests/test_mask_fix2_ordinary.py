"""Paired ordinary and private controls for the source reader's lexical heuristics."""
from pathlib import Path
import random
import string
import sys
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/vibe-to-engineering/scripts"
sys.path.insert(0, str(SCRIPTS))
from source_mask import HIDDEN, mask_source_with_lines


def named():
    cases = [
        ('import-path', 'import Menu from "@/components/ui/dropdown-menu"'),
        ('alias-import', 'import { filters } from "@/lib/orders/useOrderFilters"'),
        ('scope-import', 'import "@radix-ui/react-navigation-menu"'),
        ('lazy', 'import("@/pages/CustomerOrdersPage")'),
        ('require', 'require("@acme/shared-components/orderHelper")'),
        ('class-load', 'Class.forName("com.example.orders.OrderServiceFactory")'),
        ('role', '''@PreAuthorize("hasRole('ADMIN')")'''),
        ('policy', 'create policy "Managers_can_read_Orders_2026" on orders'),
        ('columns', 'select("id,title,created_at,status,owner_id")'),
        ('translation', 't("orders.table.columnHeaders.createdAt")'),
        ('event', 'emit("OrderStatusChangedByManagerV2")'),
        ('error-code', '"ERR_ORDER_42_ALREADY_CLOSED"'),
        ('test-id', '<tr data-testid="order-row-3-approveButton"/>'),
        ('style', '<div className="grid-cols-[1fr_auto_minmax(0,2fr)]"/>'),
        ('svg', '<path d="M12,2L2,7v10l10,5l10-5V7L12,2z"/>'),
        ('date', '''format("yyyy-MM-dd'T'HH:mm:ssXXX")'''),
        ('list', 'const states=["Draft","Sent","Paid","Overdue","Cancelled"];'),
        ('plus', '"Order" + "Created" + "Successfully" + "Now"'),
        ('dependency', '{"dependencies":{"jsonwebtoken":"^9.0.3"}}'),
        ('authorization', 'authorization != "granted"'),
        ('field', 'switch (token.type) { case "string": return true; }'),
        ('token', 'token == "("'),
    ]
    for name, src in cases:
        yield name, 'package.json' if name == 'dependency' else 'app.tsx', src


def fresh():
    # Same syntactic families in a separate vocabulary; fixed before the implementation.
    templates = [
        ('import', 'panel.ts', 'import {{ type Route }} from\n"{pkg}"'),
        ('export', 'index.js', "export * from '{pkg}';"),
        ('require', 'load.js', "require(\n '{pkg}'\n)"),
        ('forName', 'Type.java', 'Class.forName(\n"{qual}"\n);'),
        ('role', 'Guard.java', '''@PreAuthorize( "hasAuthority('{caps}_WRITE_2025')" )'''),
        ('policy', 'access.sql', 'CREATE POLICY "{caps}_edit_{word}_2025" ON documents'),
        ('columns', 'query.js', 'select("id,{snake}_key,status,entry_id")'),
        ('translation', 'page.js', "t('{path}.editor.columnHeaders.updatedBy')"),
        ('event', 'state.ts', 'emit("{word}RecordSavedByEditorV3")'),
        ('status', 'error.rb', "'ERR_{caps}_32_ALREADY_HANDLED'"),
        ('test-id', 'list.tsx', '<td data-testid="{snake}-row-7-reviewButton"/>'),
        ('grid', 'view.tsx', '''<section className='grid-cols-[2fr_auto_minmax(20px,1fr)]'/>'''),
        ('drawing', 'view.svg', '<path d="M18,3l4,8v12l13,6l9-4V5L18,3z"/>'),
        ('date-format', 'view.kt', '''format("yyyy-MM-dd'T'HH:mm:ss.SSSXXX")'''),
        ('list', 'a.py', "items = ['{word}', 'Preparing', 'Assigned', 'Released']"),
        ('join', 'a.py', "name = '{word}' + 'Released' + 'For' + 'Editing'"),
        ('dep', 'package.json', '{{"optionalDependencies":{{"my-{snake}-token":"~2.1.5"}}}}'),
        ('grant', 'auth.ts', '''state.authorization !== '{word}' '''),
        ('case', 'parser.ts', 'switch (parser.token.type) {{case "{word}": break;}}'),
        ('reverse', 'parser.py', ''''{word}' == lexer.token'''),
        ('comment', 'worker.py', "password = '{word}'\n# {word} remains a display name"),
    ]
    for word, caps, snake in [('Invoice', 'INVOICE', 'invoice'), ('Ledger', 'LEDGER', 'ledger'), ('Ticket', 'TICKET', 'ticket')]:
        for label, filename, template in templates:
            src = template.format(word=word, caps=caps, snake=snake, pkg='@desk/shared-editor/'+word+'ViewModels',
                                  path=snake+'.sync', qual='org.publicdata.'+snake+'.'+word+'ListenerFactory')
            yield label+'-'+snake, filename, src


class OrdinarySyntax(unittest.TestCase):
    def test_named_and_fresh_ordinary_syntax(self):
        for label, filename, src in (*named(), *fresh()):
            with self.subTest(label=label):
                expected = src
                marks = ()
                if label.startswith('comment-'):
                    expected = src[:src.index("'")+1]+HIDDEN+src[src.index("'",src.index("'")+1):]
                    marks = (1,)
                self.assertEqual(mask_source_with_lines(src, filename), (expected,marks))

    def test_unlabelled_random_controls_in_data_positions(self):
        rng = random.Random(61130)
        for alphabet in [string.ascii_letters, string.ascii_lowercase, string.ascii_uppercase, string.ascii_letters+string.digits]:
            for delimiter in ['', '/', '+', '-', '_']:
                chunks = [''.join(rng.choices(alphabet,k=12)) for _ in range(2)]
                for prefix in ['', 'acme_live_']:
                    value = prefix+delimiter.join(chunks)
                    with self.subTest(value=value):
                        self.assertEqual(mask_source_with_lines('v="'+value+'"','a.js'), ('v="'+HIDDEN+'"',(1,)))

    def test_random_only_words_across_length_and_alphabet(self):
        rng = random.Random(202612)
        for alphabet in [string.ascii_letters, string.ascii_lowercase, string.ascii_uppercase,
                         string.ascii_letters+string.digits]:
            for size in (24,40):
                misses = []
                for i in range(250):
                    value = ''.join(rng.choices(alphabet,k=size))
                    if mask_source_with_lines('v="'+value+'"','a.js') != ('v="'+HIDDEN+'"',(1,)):
                        misses.append(i)
                self.assertEqual(misses,[],(alphabet,size))

    def test_two_long_segments_with_internal_separator(self):
        rng = random.Random(118)
        for alphabet in [string.ascii_letters+string.digits, string.ascii_letters,
                         string.ascii_lowercase, string.ascii_uppercase]:
            for i in range(200):
                raw = ''.join(rng.choices(alphabet,k=24))
                delimiter = "/+-_"[i % 4]
                value = raw[:12]+delimiter+raw[12:]
                self.assertEqual(mask_source_with_lines('"'+value+'"','a.js'),('"'+HIDDEN+'"',(1,)))

    def test_lowercase_words_keep_their_boundaries_when_joined(self):
        source = 'const tags = ["brick", "gravel", "clay", "chalk", "timber"]; tags.join("");'
        assembled = '"brick"+"gravel"+"clay"+"chalk"+"timber"'
        for src in (source,assembled):
            self.assertEqual(mask_source_with_lines(src,'a.js'),(src,()))

    def test_adjacent_source_and_public_comment_words_remain_readable(self):
        for src in ["let usage = '<secret>';\nconst next='readable';", "read.password('Password: '); read(value);",
                    "const secret='Invoice24'; // Invoice24 is the title"]:
            expected = src.replace("'Invoice24'", "'"+HIDDEN+"'")
            self.assertEqual(mask_source_with_lines(src,'a.js')[0],expected)
        self.assertEqual(mask_source_with_lines("# basic examples in a chapter","a.py")[1],())
        value = "dX" + "Nlcjpwdw=="  # Synthetic HTTP Basic user:pw.
        self.assertEqual(mask_source_with_lines("Basic "+value,"a.txt")[0],"Basic "+HIDDEN)

    def test_explicit_syntax_wins_over_entropy_only(self):
        rng = random.Random(85)
        for template in ['import "{}"', 'export * from "{}"', 'require("{}")','Class.forName("{}")',
                         'CREATE POLICY "{}" ON files','@PreAuthorize("{}")']:
            for known in [False, True]:
                value = ('g'+'hp_' if known else '')+''.join(rng.choices(string.ascii_letters+string.digits,k=40))
                with self.subTest(template=template, known=known):
                    source=template.format(value)
                    expected=template.format(HIDDEN) if known else source
                    self.assertEqual(mask_source_with_lines(source,'a.ts'), (expected,(1,) if known else ()))

    def test_source_key_names_distinguish_storage_from_credentials(self):
        rng = random.Random(8703)
        short = ''.join(rng.choices(string.ascii_lowercase, k=10))
        opaque = ''.join(rng.choices(string.ascii_letters + string.digits, k=40))
        known = 'gh' + 'p_' + opaque
        for name, value, quote in [('SIDEBAR_KEY', 'shop.sidebar', '"'), ('DRAFTS_KEY', 'drafts', "'"),
                                   ('ERROR_KEY', 'error', '"'), ('EDITOR_PANE_KEY', 'pane', "'")]:
            line = 'const ' + name + ' = ' + quote + value + quote + ';'
            with self.subTest(name=name):
                self.assertEqual(mask_source_with_lines(line, 'layout.ts'), (line, ()))
            for private in (opaque, known):
                self.assertEqual(mask_source_with_lines(line.replace(value, private), 'layout.ts'),
                                 (line.replace(value, HIDDEN), (1,)))

        for name in ('MAILGUN_KEY', 'OPENAI_KEY', 'STRIPE_LIVE_KEY', 'AWS_BACKUP_KEY',
                     'API_ISSUER_KEY', 'MAPBOX_KEY', 'SMTP_KEY', 'REFRESH_TOKEN_SIGN_KEY',
                     'BACKUP_SALT_KEY', 'DEMO_PASSPHRASE_KEY', 'PUBLICATION_MAPTILER_KEY', 'TOMTOM_KEY',
                     'MAILJET_KEY', 'OPENROUTER_KEY', 'DEEPSEEK_KEY', 'AMAZON_KEY', 'RAZORPAY_KEY'):
            for quote in ("'", '"'):
                pattern = "const " + name + " = " + quote + "{}" + quote + ";"
                with self.subTest(name=name, quote=quote):
                    self.assertEqual(mask_source_with_lines(pattern.format(short), 'service.js'),
                                     (pattern.format(HIDDEN), (1,)))

    def test_arbitrary_uppercase_key_is_still_sensitive_in_settings_and_env_defaults(self):
        value = ''.join(random.Random(3087).choices(string.ascii_lowercase, k=10))
        for path, template in [('a.ts', 'const mode = process.env.SIDEBAR_KEY ?? "{}";'),
                               ('env.js', 'const mode = process.env["DRAFTS_KEY"] || "{}";'),
                               ('read.py', 'mode = os.getenv("ERROR_KEY", "{}")'),
                               ('read.rb', 'mode = ENV.fetch("DRAFTS_KEY", "{}")'),
                               ('reader.py', 'mode = os.environ.get("ERROR_KEY") or "{}"'),
                               ('prefs.rb', 'mode = ENV.fetch("PANELS_KEY") || "{}"'),
                               ('options.env', 'DRAFTS_KEY={}'),
                               ('settings.sh', 'export SIDEBAR_KEY="{}"'),
                               ('settings.js', 'process.env.EDITOR_KEY = "{}"'),
                               ('cache.js', 'process.env["EDITOR_KEY"] = "{}";'),
                               ('prefs.py', "os.environ['DRAFTS_KEY']='{}'"),
                               ('db.toml', 'driver="Server=x; EDITOR_KEY={}; Database=y"'),
                               ('options.toml', 'driver="Server=x; DRAFTS_KEY = {}; Database=y"'),
                               ('service.json', '{{"link":"https://example.test/?SIDEBAR_KEY={}&page=3"}}'),
                               ('theme.toml', 'SIDEBAR_KEY = "{}"'),
                               ('ui.conf', 'EDITOR_PANE_KEY={}'),
                               ('a.json', '{{"DRAFTS_KEY":"{}"}}'),
                               ('resources.plist', '<key>ERROR_KEY</key><string>{}</string>'),
                               ('a.yml', 'ERROR_KEY: {}')]:
            with self.subTest(path=path):
                self.assertEqual(mask_source_with_lines(template.format(value), path),
                                 (template.format(HIDDEN), (1,)))
        for path, text in [('read.py', 'mode = os.getenv("STORAGE_KEY", "widgets")'),
                           ('settings.yml', 'CACHE_KEY: widgets'),
                           ('layout.ts', 'panes["SIDEBAR_KEY"]="sidebar"'),
                           ('prefs.json', '{"PRIMARY_KEY":"widget"}')]:
            self.assertEqual(mask_source_with_lines(text, path), (text, ()))
