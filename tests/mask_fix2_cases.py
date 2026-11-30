"""Synthetic inputs with hand-marked value boundaries, independent of the masking rules."""
import random
import re
import string


NAMES = """SECRET_KEY secretKey SECRET_KEY_BASE JWT_SECRET_KEY APP_KEY MASTER_KEY STRIPE_KEY
apiSecretKey license_key ssh_key ACCESS_KEY_ID password1 apiKey1 API_KEY_2 TOKEN_V2 API_KEY_LIVE
PASSWORD_PROD DB_PASSWORD_STAGING passwordOld passwordValue tokenValue secretValue pin_code"""
VARIANTS = """jwtSecretKeyBase twilioKey SMTP_KEY SSH_KEY_NEW jwtSecretId accessKeyDefault
apiKeyV4 passphraseStaging passwordDev CLIENT_SECRET_TEST API_KEY_PROD API_KEY_ID pinCodeOld"""

# Inside {|...|} only the literal bytes are expected to change.
FORMS = [
    ("map-key", "py", 'USERS = {Q{|@K|}Q: QaliceQ}'),
    ("index-key", "js", 'return owners[Q{|@K|}Q];'),
    ("map-random", "py", 'people = {Q{|@R|}Q: 1}'),
    ("index-random", "ts", 'return tenants[Q{|@R|}Q];'),
    ("json-key", "json", '{"{|@R|}": {"role": "admin"}}'),
    ("assoc-key", "php", 'array(Q{|@R|}Q => QactorQ)'),
    ("hash-key", "rb", '{Q{|@R|}Q => QownerQ}'),
    ("value-control", "py", '{QownerQ: Q{|@K|}Q}'),
    ("rust-ref", "rs", 'pub const @N: &str = Q{|@V|}Q;'),
    ("rust-lifetime", "rs", """pub const @N: &'static str = "{|@V|}";"""),
    ("ternary-lines", "tsx", "const @N = enabled\n  ? find()\n  : Q{|@V|}Q;"),
    ("ternary-then-newline", "js", "const @N = ready ?\n Q{|@V|}Q\n : get();"),
    ("curl-quoted-login", "sh", "curl -uQadmin:{|@V|}Q"),
    ("yaml-reverse-comment", "yml", "- value: Q{|@V|}Q # retained\n  name: @N"),
    ("dot-break", "php", "$a=Q{|@A|}Q; $b=Q{|@B|}Q; $c=Q{|@C|}Q; echo $a .\n $b . $c;"),
    ("chain-break", "java", "sb.append(Q{|@A|}Q)\n.append(Q{|@B|}Q)\n.append(Q{|@C|}Q);"),
    ("rust-newline", "rs", 'pub const @N:\n  &str = "{|@V|}";'),
    ("php-define", "php", 'define(Q@NQ, Q{|@V|}Q);'),
    ("getenv", "py", 'os.getenv(Q@NQ, Q{|@V|}Q)'),
    ("environ-get", "py", 'os.environ.get(Q@NQ, Q{|@V|}Q)'),
    ("env-fetch", "rb", 'ENV.fetch(Q@NQ, Q{|@V|}Q)'),
    ("then", "ts", 'const @N = ready ? Q{|@V|}Q : read();'),
    ("else", "js", 'const @N = ready ? read() : Q{|@V|}Q;'),
    ("yaml-list-equals", "yml", 'env:\n  - @N={|@V|}'),
    ("yaml-inline", "yaml", 'db: { user: app, @N: {|@V|} }'),
    ("xml-add", "xml", '<add key=Q@NQ value=Q{|@V|}Q />'),
    ("xml-comment", "xml", '<!-- @N: {|@V|} -->'),
    ("url-query", "py", 'url=Qpostgres://me:{|@V?x|}@host/dbQ'),
    ("url-fragment", "rs", 'let uri = Qmysql://me:{|@V#x|}@host/aQ;'),
    ("properties", "js", 'const p = {a: Q{|@A|}Q, b: Q{|@B|}Q, c: Q{|@C|}Q}; send(p.a + p.b + p.c);'),
    ("concat-dot", "php", '$a=Q{|@A|}Q; $b=Q{|@B|}Q; $c=Q{|@C|}Q; echo $a . $b . $c;'),
    ("adjacent", "py", 'v = (Q{|@A|}Q\n     Q{|@B|}Q\n     Q{|@C|}Q)'),
    ("yaml-comment-pair", "yml", '- name: @N # profile\n  value: {|@V|}'),
    ("yaml-reversed", "yml", '- value: Q{|@V|}Q\n  name: @N'),
    ("json-pair", "json", '{"name": "@N", "value": "{|@V|}"}'),
    ("json-reversed", "json", '{"value": "{|@V|}",\n"name": "@N"}'),
    ("go-group", "go", 'var (\n  @N string = "{|@V|}"\n)'),
    ("equals-method", "java", 'if (account.password.equals("{|@V|}")) return;'),
    ("when", "kt", 'when (user.password) {\n "{|@V|}" -> save()\n}'),
    ("jsx-input", "tsx", '<input defaultValue=Q{|@V|}Q type=QpasswordQ/>'),
    ("sql-named", "sql", "select vault.create_secret(new_secret => '{|@V|}');"),
    ("argv", "py", 'argv = [Q--tokenQ, Q{|@V|}Q]'),
    ("curl-short", "sh", 'curl -uadmin:{|@V|}'),
    ("connection", "go", 's := "host=db user=app password={|@V|}"'),
    ("shell-random", "sh", 'X={|@R|}'),
    ("docker-random", "Dockerfile", 'ENV X={|@R|}'),
    ("shell-random-separator", "sh", 'X={|@A/@B+@C|}'),
    ("make-random-separator", "Makefile", 'X = {|@A+@B/@C|}'),
    ("connection-semicolon-spaces", "py", 's="Server=db; Password={|@V @A|}; Pool=main"'),
    ("make-random", "Makefile", 'X = {|@R|}'),
    ("jsx-line", "jsx", '<p>\n  {|@R|}\n</p>'),
    ("jsx-words", "tsx", '<aside>Use {|@R|} here</aside>'),
    ("charcode-hex", "js", 'v=String.fromCharCode({|@HEX|});'),
    ("charcode-spread", "ts", 'v=String.fromCharCode(...[{|@DEC|}]);'),
    ("self-add", "js", 'let v=Q{|@A|}Q; v=v+Q{|@B|}Q; v=v+Q{|@C|}Q;'),
    ("php-dot-equals", "php", '$v=Q{|@A|}Q; $v .= Q{|@B|}Q; $v .= Q{|@C|}Q;'),
    ("ruby-shift", "rb", 'v=Q{|@A|}Q; v << Q{|@B|}Q; v << Q{|@C|}Q;'),
    ("append-chain", "java", 'buffer.append(Q{|@A|}Q).append(Q{|@B|}Q).append(Q{|@C|}Q);'),
]


def cases():
    rng = random.Random(20261130)
    for run in range(2):
        names = NAMES.split() if run == 0 else VARIANTS.split()
        rows = FORMS + [("named-"+n, "js" if run == 0 else "yml",
                         (n+' = Q{|@V|}Q;' if run == 0 else n+': {|@V|}')) for n in names]
        for name, ext, template in rows:
            def fake(n):
                return "".join(rng.choices(string.ascii_letters+string.digits,k=n))
            key = "gh" + "p_" + fake(36)
            words = {"@N": ("API_TOKEN","dbPasswordStaging")[run], "@K": key,
                     "@V": "".join(rng.choices(string.ascii_lowercase,k=10)), "@R": fake(40),
                     "@HEX": ", ".join(hex(ord(c)) for c in key), "@DEC": ",".join(str(ord(c)) for c in key)}
            words.update({a: fake(8) for a in ("@A","@B","@C")})
            quote = "'" if run and ext not in ("rs", "java", "go", "kt", "json") else '"'
            body = template.replace("Q", quote)
            if run:
                body = body.replace(', ', ',  ').replace(' = ', '  =  ').replace(' + ', '  +  ')
                body = body.replace('p.a','part.one').replace('p.b','part.two').replace('p.c','part.three')
                body = body.replace('const p ', 'const part ').replace('{a:', '{one:').replace(',  b:',',  two:').replace(',  c:',',  three:')
            for marker, val in words.items():
                body = body.replace(marker,val)
            private = tuple(re.findall(r"\{\|(.*?)\|\}", body))
            yield (("named" if not run else "fresh")+"/"+name, ext if ext in ("Makefile","Dockerfile") else "case."+ext,
                   body.replace("{|","").replace("|}",""), re.sub(r"\{\|.*?\|\}", "<hidden value>", body), private)
