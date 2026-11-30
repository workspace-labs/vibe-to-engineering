"""Pure whole-file masking contract; all identifying values are assembled in memory."""
import base64
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/vibe-to-engineering/scripts"
with patch.object(sys, "path", [str(SCRIPTS)] + sys.path):
    from source_mask import mask_source

LABEL = "<hidden value>"


def hidden_cases():
    """Input, expected output and distinctive private pieces (chosen independently of the matcher)."""
    a, b, c = "Qv" + "42", "Jm" + "93", "Zw" + "76"
    payload = (a + b + c) * 3
    cases = []

    def add(path, before, expected, private):
        cases.append((path, before, expected.replace("~", LABEL), tuple(private)))

    for value in (
        "s" + "k_live_" + payload, "s" + "k-" + payload, "gh" + "p_" + payload,
        "git" + "hub_pat_" + payload, "xo" + "xb-" + payload,
        "AK" + "IA" + (a + b).upper() * 2, "AI" + "za" + payload[:35],
        "ey" + "J" + a * 2 + "." + b * 2 + "." + c * 2,
        "gl" + "pat-" + payload, "n" + "pm_" + payload, "h" + "f_" + payload,
        "s" + "b_publishable_" + payload, "w" + "hsec_" + payload,
    ):
        add("neutral.md", value, "~", [value])
    add("sample.js", 'const t = "' + payload + '";', 'const t = "~";', [a, b, c])
    start, end = "-----BEGIN " + "PRIVATE KEY-----", "-----END " + "PRIVATE KEY-----"
    add("neutral.md", start+"\r\n"+a+"\r\n"+b+"\r\n"+end, "~\r\n~\r\n~\r\n~", [a,b])
    add("neutral.md", start+"\n"+a, "~\n~", [a])
    add("service.conf", "https://guest:"+a+"@example.invalid/path", "https://guest:~@example.invalid/path", [a])
    add("initial.sql", "ALTER ROLE fixture PASSWORD '"+a+"';", "ALTER ROLE fixture PASSWORD '~';", [a])
    add("service.py", 'password = """'+a+'\n'+b+'\n'+c+'"""', 'password = """~\n~\n~"""',[a,b,c])
    add("config.yaml", 'site:\n  secret: |-\n    '+a+'\n    '+b+'\n  role: editor\n',
        'site:\n  secret: |-\n    ~\n    ~\n  role: editor\n',[a,b])
    add("config.yaml", 'token: '+a+' '+b, "token: ~", [a,b])
    add("config.json", '{"credential": "'+a+" "+b+'", "role": "writer"}',
        '{"credential": "~", "role": "writer"}', [a,b])
    add("main.zsh", "export SERVICE_TOKEN="+a, "export SERVICE_TOKEN=~",[a])
    add("main.ts", '/* password: '+a+' */', '/* password: ~ */',[a])
    add("main.swift", 'let accessToken: String = "'+a+'\\"'+b+'";',
        'let accessToken: String = "~";',[a,b])
    add("index.html", '<meta content="'+a+'" name="api_key">', '<meta content="~" name="api_key">',[a])
    add("index.xml", '<string name="api_key">'+b+'</string>', '<string name="api_key">~</string>',[b])
    add("values.xml", '<password>'+c+'</password>', '<password>~</password>',[c])
    add("a.js", 'const left="'+a+'";const right="'+b+'";const token=left+right;',
        'const left="~";const right="~";const token=left+right;', [a,b])
    add("a.js", 'const p="'+a+'";const apiKey=`'+b+'${p}'+c+'`;',
        'const p="~";const apiKey=`~`;', [a,b,c])
    add("a.js", 'const parts=["'+a+'",\n"'+b+'"];\nconst authToken=parts.join("");',
        'const parts=["~",\n"~"];\nconst authToken=parts.join("");',[a,b])
    add("a.js", 'const x=["'+'gl'+'pat-'+'","'+a+b+c+'"].join("");',
        'const x=["~","~"].join("");',[a,b,c])
    add("a.js", 'const head="'+'gl'+'pat-'+'";const tail="'+a+b+c+'";const x=head+tail;',
        'const head="~";const tail="~";const x=head+tail;', [a,b,c])
    add("a.py", 'secret = ("'+a+'"\n          "'+b+'")', 'secret = ("~"\n          "~")',[a,b])
    encoded = base64.b64encode(("g"+"hp_"+payload).encode()).decode()
    add("text.md", encoded, "~", [encoded])
    escaped = r"\x67" + "hp_" + payload
    add("x.js", 'let neutral="'+escaped+'";','let neutral="~";',[a,b,c])
    add("file.py", '# Authorization: Bearer '+payload,'# Authorization: Bearer ~',[a,b,c])
    add("login.sql", "INSERT INTO accounts (role, password) VALUES ('guest','"+a+"'),('staff','"+b+"');",
        "INSERT INTO accounts (role, password) VALUES ('guest','~'),('staff','~');", [a,b])
    add("client.py", "config.update(password='"+a+"', role='staff')",
        "config.update(password='~', role='staff')",[a])
    add("sample.php", "$token = '"+a+"\n"+b+"';", "$token = '~\n~';",[a,b])
    add("entry.sh", 'client_secret="'+a+'\n'+b+'"', 'client_secret="~\n~"', [a,b])
    add("config.yml","secret: "+a+"\n  "+b+"\n  "+c+"\nuser: staff",
        "secret: ~\n  ~\n  ~\nuser: staff",[a,b,c])
    add("comments.js", "// here's a value: password='"+a+"'", "// here's a value: password='~'", [a])
    add("comments.ts", "const apiKey='"+a+"'; // repeated "+a,
        "const apiKey='~'; // repeated ~", [a])
    add("settings.ts", "const url='https://example.invalid/a?access_token="+a+"&page=2';",
        "const url='https://example.invalid/a?access_token=~&page=2';",[a])
    add("main.js",'return ["'+'gl'+'pat-'+'","'+a+b+c+'"].join("");',
        'return ["~","~"].join("");',[a,b,c])
    add("settings.h", '#define API_KEY "'+a+'"', '#define API_KEY "~"', [a])
    add("job.sh", 'export password='+a+'\\\n'+b,'export password=~\n~', [a,b])
    add("short.md", "secret: "+a+" "+b, "secret: ~", [a,b])
    add("data.xml", "<password><![CDATA["+a+"]]></password>", "<password><![CDATA[~]]></password>", [a])
    add("db.py",'opts["sessionKey"] = "'+a+'"','opts["sessionKey"] = "~"', [a])
    add("view.js", 'cache["accessToken"] = "'+a+'"+"'+b+'";',
        'cache["accessToken"] = "~"+"~";', [a,b])
    add("mail.rb", '{ :password => "'+a+'" }', '{ :password => "~" }', [a])
    add("opts.php", "[ 'secret' => '"+b+"' ]", "[ 'secret' => '~' ]", [b])
    add("make.sql", "ALTER USER actor IDENTIFIED BY '"+a+"''"+b+"''"+c+"';",
        "ALTER USER actor IDENTIFIED BY '~';", [a,b,c])
    add("send.js", 'const h="gh";const p="p_";let z="'+a*6+'";send(h+p+z);',
        'const h="~";const p="~";let z="~";send(h+p+z);', [a])
    add("public.js", 'const name="cache-'+payload+'-entries";', 'const name="~";', [a,b,c])
    phrase = "-".join(("account", "permission", "summary"))
    add("public.ts", 'const secret="'+phrase+'";', 'const secret="~";', [phrase])
    add("mime.ts", 'const title="application/vnd.'+payload+'+json";', 'const title="~";', [a,b,c])
    return cases


def ordinary_cases():
    digest = "ab" * 32
    image = "data:image/png;base64," + base64.b64encode(b"harmless image fixture").decode()
    return (
        ('component.ts', 'queryKey: ["orders"]'), ('component.ts', 'process.env.API_KEY'),
        ('service.py','token = getToken()'), ('component.tsx','key={item.id}'),
        ('data.sql','REFERENCES users(id)'), ('style.css', '.menu { color: #b1b2b3; }'),
        ('config.yaml','role: staff\nroute: /settings/preferences'), ('app.ts','const role = "administrator";'),
        ('ids.json', '{"id":"01234567-89ab-cdef-0123-456789abcdef"}'),
        ('package-lock.json', '{"checksum":"'+digest+'"}'),
        ('layout.html','<img src="'+image+'">'),
        ('service.py','title = "A long sentence about the monthly report and the ordinary jobs it lists."'),
        ('types.ts', 'const label="application/vnd.widget+xml";'),
        ('cfg.ts', 'const name="ACCOUNT_RECOVERY_INTERVAL";'),
        ('api.ts', 'const name="Origin-Policy-Preference";'),
        ('copy.ts', 'const slug="service-delivery-preferences";'),
        ('lib.ts', 'const module="org.example.account.history";'),
        ('option.py', "opts['sessionKey'] = load()"),
        ('route.rb', '{ :role => "reader" }'), ('schema.sql', "SELECT 'one''s choice';"),
        ('lookup.js', 'const token=process.env["API_KEY"];'), ('env.py', 'token = getenv("APP_TOKEN")'),
        ('a.sql',"CREATE POLICY read_it ON orders FOR SELECT TO logged_in USING (owner_id = uid());"),
        ('index.js', 'router.get("/v1/orders/:id", handler);'), ('server.rs','let p = "./public/files/report.csv";')
    )


class SourceMask(unittest.TestCase):
    def test_whole_files_and_all_contiguous_line_ranges(self):
        for i,(path, before, expected, private) in enumerate(hidden_cases()):
            with self.subTest(case=i, path=path):
                got = mask_source(before,path)
                self.assertEqual(got,expected)
                lines = got.splitlines(keepends=True)
                for start in range(len(lines)):
                    for stop in range(start+1,len(lines)+1):
                        view = "".join(lines[start:stop])
                        # No private four-character substring, except words independently present
                        # in the handwritten public expectation (such as a label).
                        for value in private:
                            for j in range(len(value)-3):
                                part = value[j:j+4]
                                if part not in expected:
                                    self.assertNotIn(part,view)

    def test_ordinary_examples_remain_readable(self):
        for path, source in ordinary_cases():
            with self.subTest(path=path):
                self.assertEqual(mask_source(source,path),source)

    def test_both_ends_of_long_line_and_dense_input_refusal(self):
        a,b = "Xa"+"12","Bp"+"34"
        middle = " " * 100000
        self.assertEqual(mask_source('token="'+a+'";'+middle+'secret="'+b+'"','x.js'),
                         'token="'+LABEL+'";'+middle+'secret="'+LABEL+'"')
        with self.assertRaisesRegex(ValueError, "^source exceeds masking complexity limit$"):
            mask_source(";"*150000)

    def test_all_fixtures_through_show_search_errors_and_name_map(self):
        from contextlib import nullcontext, redirect_stdout, redirect_stderr
        from io import StringIO
        from types import SimpleNamespace
        from tempfile import TemporaryDirectory
        import re
        import stat
        with patch.object(sys, "path", [str(SCRIPTS)] + sys.path):
            import read_source
            from private_names import NameMap
            from read_source_files import SourceFiles

        def capture(args):
            out, err = StringIO(), StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                code = read_source.main(args)
            return out.getvalue() + err.getvalue(), code

        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        project = Path(scratch.name).resolve()
        for i, (filename, original, expected, private) in enumerate(hidden_cases()):
            for names in (None, NameMap({"Orchard": "private-garden"})):
                with self.subTest(case=i, mapped=bool(names)):
                    path = ("Orchard/" + filename).encode()
                    source = original + "\n// Orchard marker"
                    data = source.encode("utf-16" if i % 2 else "utf-8")
                    info = SimpleNamespace(st_mode=stat.S_IFREG, st_ino=1, st_dev=1,
                                           st_nlink=1, st_size=len(data))
                    reader = SimpleNamespace(files={path: info}, remember=lambda p: info,
                                             measuring=lambda p: nullcontext(), verify=lambda p: None,
                                             read=lambda p, limit: data)
                    found = SimpleNamespace(files=[path], ignored=[], nested=[])
                    with patch("read_source_files.secret_identities", return_value=set()):
                        files = SourceFiles(project, found, False, reader, names)
                    label = files.label(path)
                    count = len(source.splitlines())
                    modes = [(["show", label], 0), (["search", "marker", "--context", "3"], 0)]
                    modes += [(["show", label, "--lines", "%d-%d" % (a,b)], 0)
                              for a in range(1,count+1) for b in range(a,count+1)]
                    fragments = {p[j:j+4] for p in private for j in range(len(p)-3)
                                 if p[j:j+4] not in expected and p[j:j+4] not in label}
                    guess = next((p[:4] for p in private if p[:4] in fragments), None)
                    with patch.object(read_source.checkpoint, "require_supported_platform"), \
                         patch.object(read_source.checkpoint, "resolve_project", return_value=project), \
                         patch.object(read_source, "load_name_map", return_value=names), \
                         patch.object(read_source, "open_sources", return_value=files):
                        for argv, code in modes:
                            output, result = capture(argv)
                            self.assertEqual(result,code)
                            for fragment in fragments:
                                self.assertNotIn(fragment,output)
                            if names:
                                self.assertNotIn("Orchard",output)
                        if guess:
                            for argv in (["search", "--", guess], ["search","--regex","--",re.escape(guess)]):
                                output,code = capture(argv)
                                self.assertEqual(code,0)
                                self.assertIn("0 matching lines",output)
                            for argv in (["search", "--regex","--","("+guess+"+"],
                                         ["show",label,"--lines",guess+"!"]):
                                output,code = capture(argv)
                                self.assertEqual(code,1)
                                for fragment in fragments:
                                    self.assertNotIn(fragment,output)
