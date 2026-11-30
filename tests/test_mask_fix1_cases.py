"""Hand-labelled corrective corpus. Braces with bars enclose exactly one masked span."""
import random
import string


def positives():
    # Synthetic scalars, including short dictionary-like text which has no recognizable prefix.
    rng = random.Random(991)
    values = {"@V": "mar" + "blenut", "@W": "tan" + "gerose",
              "@R": "".join(rng.choices(string.ascii_letters + string.digits, k=40))}
    for key in ("@A", "@B", "@C"):
        values[key] = "".join(rng.choices(string.ascii_letters + string.digits, k=8))
    key = "g" + "hp_" + values["@R"]
    values["@N"] = ",".join(str(ord(ch)) for ch in key)
    # Segments in a char-code builder are separately masked numeric literals.
    def one(row):
        import re
        name, path, annotated = row
        def expand(s):
            for src, dst in values.items():
                s = s.replace(src, dst)
            return s
        source = expand(annotated.replace("{|", "").replace("|}", ""))
        parts = re.findall(r"\{\|(.*?)\|\}", annotated, re.S)
        expected = re.sub(r"\{\|.*?\|\}", "<hidden value>", annotated, flags=re.S)
        return name, path, source, expected, tuple(expand(p) for p in parts)
    named = [
        ("property", "a.cs", 'public string ApiKey { get; } = "{|@V|}";'),
        ("go-type","a.go",'const dbPassword string = "{|@V|}"'),
        ("env-default","a.ts",'const pw = process.env.DB_PASSWORD ?? "{|@V|}";'),
        ("header","a.ts",'setHeader("Authorization", "{|@V|}");'),
        ("setter","a.java",'user.setPassword("{|@V|}");'),
        ("storage","a.js",'localStorage.setItem("token", "{|@V|}");'),
        ("equals","a.js",'password === "{|@V|}"'),
        ("equal","a.py",'password == "{|@V|}"'),
        ("switch","a.cs",'switch (password) { case "{|@V|}": break; }'),
        ("unindented-list","a.yaml","passwords:\n- {|@V|}\nowner: library"),
        ("paired-bare","a.yaml","- name: DB_PASSWORD\n  value: {|@V|}"),
        ("paired-quoted","a.yaml",'- name: DB_PASSWORD\n  value: "{|@V|}"'),
        ("docker-equals","Dockerfile","ENV DB_PASSWORD={|@V|}"),
        ("docker-space","Dockerfile","ENV DB_PASSWORD {|@V|}"),
        ("docker-arg","Dockerfile","ARG API_TOKEN={|@V|}"),
        ("make","Makefile","DB_PASSWORD = {|@V|}"),
        ("shell-extensionless","entry","export DB_PASSWORD={|@V|}"),
        ("batch","a.bat","set DB_PASSWORD={|@V|}"),
        ("plist","a.plist","<key>ApiToken</key>\n<string>{|@V|}</string>"),
        ("input","a.html",'<input type="password" value="{|@V|}">'),
        ("sql-set-config","a.sql","set_config('app.jwt_secret', '{|@V|}', false)"),
        ("sql-set-to","a.sql",'''ALTER DATABASE d SET "app.jwt_secret" TO '{|@V|}' '''.rstrip()),
        ("vault-call","a.sql","vault.create_secret('{|@V|}', 'name')"),
        ("connection","a.cs",'var cfg = "Database=warehouse;Password={|@V|};";'),
        ("old-comment","a.js","// old password: {|@V|}"),
        ("option","a.sh","example --token {|@V|}"),
        ("basic-cli","a.sh","curl -u admin:{|@V|}"),
        ("url-at","a.js",'fetch("postgres://me:{|@V@@W|}@host/x");'),
        ("url-slash","a.js",'fetch("postgres://me:{|@V/@W|}@host/x");'),
        ("yaml-opaque","a.yml","value: {|@R|}"),
        ("properties-opaque","a.properties","x={|@R|}"),
        ("jsx-opaque","a.tsx","<p>{|@R|}</p>"),
        ("route-opaque","a.ts",'const page="/{|@R|}";'),
        ("query-opaque","a.py",'send("?q={|@R|}")'),
        ("hook-opaque","a.js",'fetch("https://hooks.example.test/services/{|@R|}");'),
        ("slack-hook","a.js",'send("https://hooks.slack.com/services/{|@A|}/{|@B|}/{|@R|}")'),
        ("discord-hook","a.js",'send("https://discord.com/api/webhooks/123456789/{|@R|}")'),
        ("push-parts","a.js",'parts.push("{|@A|}"); parts.push("{|@B|}"); const apiKey=parts.join("");'),
        ("plus-equals","a.ts",'let v = "{|@A|}"; v += "{|@B|}"; new Client(v);'),
        ("numeric-build","a.js",'const val=String.fromCharCode({|@N|});'),
        ("comment-tick","a.js",'// use ` here\nconst a="{|@A|}";const b="{|@B|}";const c="{|@C|}";const apiKey=a+b+c;'),
    ]
    fresh = [
        ("init-property","x.cs",'internal string ServiceToken { get; init; } = "{|@V|}";'),
        ("static-property","x.cs",'private static string DbPassword { get; set; } = "{|@W|}";'),
        ("go-var","x.go",'var authToken string = "{|@W|}"'),
        ("go-key","x.go",'const clientApiKey string = "{|@W|}"'),
        ("or-fallback","x.js",'const value = env.ACCESS_TOKEN || "{|@W|}";'),
        ("elvis-fallback","x.kt",'val value = config.serviceToken ?: "{|@W|}"'),
        ("header-append","x.kt",'headers.append("X-Api-Key", "{|@W|}")'),
        ("dict-put","x.java",'map.put("refresh_token", "{|@W|}");'),
        ("cookie-set","x.py",'cookies.set("session_token", "{|@W|}")'),
        ("session-set","x.java",'account.setSessionToken("{|@V|}");'),
        ("setter-php","x.php","$account->setApiKey('{|@V|}');"),
        ("setter-snake","x.py","client.set_password('{|@V|}')"),
        ("not-equal","x.go",'if cfg.ApiKey != "{|@W|}" { return }'),
        ("negative-equal","x.js",'if (profile.secret !== "{|@W|}") return;'),
        ("switch-multiple","x.ts",'switch (cfg.apiKey) {case "{|@V|}": case "{|@W|}": break;}'),
        ("indented-items","x.yml","access_tokens:\n  - {|@V|}\n  - {|@W|}"),
        ("quoted-items","x.yml",'api_keys:\n- "{|@W|}"'),
        ("nested-pair","x.yaml","env:\n  - name: SERVICE_TOKEN\n    value: {|@W|}\n  - name: PORT\n    value: 80"),
        ("pair-quoted-name","x.yml","- name: 'CLIENT_SECRET'\n  value: '{|@V|}'"),
        ("container-stage","Dockerfile.build","ENV SERVICE_TOKEN {|@W|}"),
        ("container-several","Dockerfile","ENV COLOR=blue DATABASE_PASSWORD={|@V|}"),
        ("make-default","Makefile","APP_PASSWORD ?= {|@W|}"),
        ("make-immediate","project.mk","SIGNING_KEY := {|@V|}"),
        ("shell-declare","start","#!/bin/sh\nDB_TOKEN={|@W|}\nexport DB_TOKEN"),
        ("batch-quote","launch.cmd",'set "API_TOKEN={|@W|}"'),
        ("plist-spaced","main.plist","<key>app.password</key>  <string>{|@W|}</string>"),
        ("plist-multi","main.plist","<key>Theme</key><string>Blue</string><key>Secret</key><string>{|@W|}</string>"),
        ("input-reversed","index.html","<input value='{|@V|}' type='password' />"),
        ("form-name","index.html",'<input name="auth_token" value="{|@V|}">'),
        ("sql-qualified","config.sql","SELECT pg_catalog.set_config('service.api_key','{|@V|}',true);"),
        ("sql-role","db.sql","ALTER ROLE worker SET app.access_token TO '{|@W|}';"),
        ("sql-vault","db.sql","SELECT vault.create_secret('{|@W|}', 'archive', 'daily');"),
        ("oledb","main.cs",'driver.Open("User ID=catalog;PWD={|@W|};Mode=Read;");'),
        ("simple-comment","x.go","// retained db_password = {|@V|}"),
        ("doc-comment","x.py","# copied API_TOKEN: {|@W|}"),
        ("long-option","job.sh","publish --api-key {|@W|} --quiet"),
        ("option-equals","job.sh","publish --password={|@W|}"),
        ("curl-long","script","curl --user reader:{|@W|} https://example.invalid"),
        ("uri-combined","a.py","db='redis://service:{|@V/@W@port|}@db.invalid/4'"),
        ("uri-query","a.kt",'val url="mysql://user:{|@W@@V|}@db.host/catalog?view=plain"'),
        ("yaml-list-opaque","queue.yaml","inputs:\n  - {|@R|}"),
        ("env-plain-opaque","app.cfg","picture={|@R|}"),
        ("jsx-nested","x.tsx","<section><span>{|@R|}</span></section>"),
        ("deep-route","x.rb","get '/landing/{|@R|}/overview'"),
        ("hash-query","x.ts",'track("/welcome?lang=en&ref={|@R|}");'),
        ("webhook-slash","x.ts",'post("https://hooks.example.invalid/team/trigger/{|@R|}/send")'),
        ("discord-beta","x.ts",'post("https://discordapp.com/api/webhooks/999999/{|@R|}")'),
        ("array-push-list","x.ts",'bits.push("{|@A|}","{|@B|}"); cfg.token=bits.join("");'),
        ("push-newline","x.ts",'const chunks=[];chunks.push("{|@A|}");\nchunks.push("{|@C|}"); account.password=chunks.join("");'),
        ("append-python","x.py","bits.append('{|@A|}')\nbits.append('{|@B|}')\napi_key=''.join(bits)"),
        ("mutable-tail","x.js",'let word="{|@C|}";word+="{|@A|}";new Api(word);'),
        ("mutable-third","x.ts",'let word="{|@A|}";word+="{|@B|}";word+="{|@C|}";'),
        ("charcodes-spaced","x.ts","process(String.fromCharCode({|@N|}));"),
        ("comment-double","x.js",'// quote: "\nconst a="{|@A|}",b="{|@B|}"; const token=a+b;'),
        ("multicomment-tick","x.ts",'/* sample ` quote */\nconst a="{|@A|}"; const secret=a;'),
        ("regexp-tick","x.ts",'const marker=/[`]/; const seed="{|@A|}"; const passphrase=seed;'),
        ("jsx-tick","x.tsx",'const title=<p>type ` below</p>;\nconst src="{|@B|}";const credential=src;'),
        ("ordinary-text-tick","x.md",'A lone ` character.\nconst f="{|@C|}"; const api_key=f;'),
        ("complete-repeat","x.py",'pw="{|@V|}"\npassword=pw\nlabel="{|@V|}"'),
        ("symbolic-fallback","x.ts",'const appPassword = lookup() ?? "{|@W|}";'),
        ("keyword-arg","x.py",'account.sign_in(api_key="{|@V|}", mode="profile")'),
    ]
    return [one(row) for row in named], [one(row) for row in fresh]


def controls():
    named = [
        ('status','a.ts','{ key: "status", label: "Status" }; updateStatus(row.status);'),
        ('type','a.ts','type TokenType = "user" | "admin"; isAdmin(user) && user.role === "admin"'),
        ('caption','a.ts','const passwordLabel = "Password"; function checkPassword(p) { return p; }'),
        ('verify','a.py','role = claims.get("role", "guest")\ntoken_ok = verify(token, role)\nreturn role == "guest"'),
        ('allow','a.ts','const role=user.user_metadata.role ?? "member"; const authorization = checkRole(role, "orders.read");'),
        ('session','a.ts','const session=await getSession("main"); const token=session.access_token;'),
        ('ci','x.yml','permissions:\n  contents: read\nsecrets:\n  inherit: true\ntoken: ${{ secrets.GITHUB_TOKEN }}'),
    ]
    rows = [
        ('enum','ts','type RefreshTokenType = "bearer" | "refresh";'),('header-meta','js','const apiKeyHeaderName = "X-Api-Key";'),
        ('caption','py','password_help = "Enter your account password"'),('counter','go','tokenCount := 35'),
        ('hint','rb','secret_hint = "Ask your administrator"'),('err','ts','const passwordErrorMessage = "Too short";'),
        ('pattern','java','String passwordPattern = "letters";'),('typealias','cs','var credentialType = "identity";'),
        ('expiration','kt','val tokenExpiry = "overnight"'),('flag','go','token_valid := true'),
        ('verified','ts','const tokenVerified = checkSignature(input, "current");'),('minimum','js','const minPasswordLength = 16;'),
        ('placeholder','tsx','const passwordPlaceholder = "Enter passphrase";'),('button','tsx','<button key="confirm">Confirm</button>'),
        ('column','json','{"key":"visible","name":"Visible"}'),('identifier','go','const key = "archive"'),
        ('list','kt','val key = listOf("mode", "retry")'),('role','py','role = read_claim("role", "staff")\ntoken = fetch_user(role)'),
        ('route','rb','route = "/members/inbox"\nauthorization = Permit.new(route, "member")'),
        ('permission','ts','const token = verify(rights, "jobs.read", "active");'),
        ('role-map','php',"$token = roles_for($user, 'reader');"),('session-fn','java','String token = session.get("name");'),
        ('lookup','py','password = settings.get("password")'),('userprop','js','const token = viewer.profile.sessionToken;'),
        ('hash','py','digest = verify_password(input, stored_hash, "scrypt")'),
        ('checker','cs','var valid = checker.CheckPassword(input, "staff");'),
        ('unset','ts','removeHeader("Authorization");'),('get-key','js','localStorage.getItem("token");'),
        ('button2','jsx','<div key={item.key} title="Token count" />'),
        ('schema','sql','ALTER TABLE tokens ADD COLUMN secret_name varchar(64);'),
        ('roles','sql',"SELECT role FROM users WHERE role = 'editor';"),('policy','sql',"CREATE POLICY actor ON posts USING(role = 'member');"),
        ('plist-label','plist','<key>tokenLabel</key><string>Token ID</string>'),
        ('safe-uri','py','dest="postgres://reader@db.invalid/archive"'),
        ('uri-mail','ts','const page="https://example.invalid/team/@editor";'),
        ('path','kt','val folder="/components/roles/permissions/navigation-bar"'),
        ('query','rb',"uri='/search?order=updated_at&sort=descending'"),
        ('dotted','ts','const prop="org.example.membership.entitlements";'),
        ('checksum','json','{"state":"by_date","role":"operations-reader"}'),
        ('source','swift','let value = Bundle.main.object(forInfoDictionaryKey: "TokenName")'),
        ('env-template','yaml','password: ${{ env.SERVICE_PASS }}'),('yaml-list','yaml','secrets:\n  inherit: true\npermissions:\n  packages: read'),
        ('ci-job','yml','jobs:\n  publish:\n    secrets: inherit'),('ci-all','yml','permissions: read-all'),
        ('ci-env','sh','export ACCESS_TOKEN="${EXISTING_TOKEN}"'),('docker-env','Dockerfile','ARG API_TOKEN'),
        ('comment-prose','md','Each password field can be empty.'),('css','css','.token-count { color: #415a67; }'),
        ('template','html','<input type="password" placeholder="Your password">'),
        ('display','html','<label for="password">Password recovery</label>'),
        ('present','py','token = None\nif token is None: return'),('condition','ts','const password = form.password ?? undefined;'),
        ('wire','js','usePasswordPolicy("employee");'),('status','rb','token_status = "renewal"'),
        ('dict','ts','const labels={ sessionKeyLabel: "Session key", tokenName: "Token name" };'),
        ('shell-ref','sh','TOKEN=$EXTERNAL_VALUE'),('env-name','go','secret := os.Getenv("SERVICE_SECRET")'),
        ('setting','py','token = env["API_TOKEN"]'),('obj-id','kt','val role = claims.role ?: "operator"'),
        ('cache','swift','let cacheKey = "session-state"'),('json-key','json','{"api_key_name":"SEARCH_API_KEY"}'),
        ('limit','rs','let token_limit = 1024;'),('document','ts','const help="password: use at least eight letters";'),
    ]
    named.append(("reverse-equal","x.rb","return if 'marblenut' == token"))
    return named, [(name, "x."+ext if ext != "Dockerfile" else ext, text) for name,ext,text in rows]


def supplemental():
    v = "hazel" + "mint"
    visible = "<hidden value>"
    required = [
        ("same-yaml", "a.yaml", "password: password", "password: "+visible),
        ("duplicate-bare","a.yaml","token: "+v+"\nlabel: "+v+"\n"+v+": available",
         "token: "+visible+"\nlabel: "+visible+"\n"+v+": available"),
        ("duplicate-ini","a.ini","PASSWORD="+v+"\ncaption="+v,"PASSWORD="+visible+"\ncaption="+visible),
        ("indexed-fallback","a.ts",'const mode=process.env["ADMIN_TOKEN"] ?? "'+v+'";',
         'const mode=process.env["ADMIN_TOKEN"] ?? "'+visible+'";'),
        ("env-call-fallback","a.py",'v = os.getenv("SERVICE_SECRET") or "'+v+'"',
         'v = os.getenv("SERVICE_SECRET") or "'+visible+'"'),
        ("ruby-symbol-index","a.rb",'cfg[:password] = "'+v+'"','cfg[:password] = "'+visible+'"'),
        ("ruby-key-index","a.rb",'params[:session_token] = "'+v+'"','params[:session_token] = "'+visible+'"'),
        ("sql-prefixed-string","q.sql","select set_config('app.api_token',E'"+v+"',false);",
         "select set_config('app.api_token',E'"+visible+"',false);"),
        ("html-unquoted","q.html","<input type=password value="+v+">","<input type=password value="+visible+">"),
        ("html-unquoted-name","q.html","<input value="+v+" name=api_key>","<input value="+visible+" name=api_key>"),
    ]
    ordinary = [
        ("uri-port","a.ts","let link='https://host:443/a@b/test'"),
        ("uri-mail-port","a.kt",'val page="http://internal:8080/path/@alice"'),
        ("plain-symbol","s.rb",'params[:role] = "owner"'),
        ("value-only-key","x.yml","description: unchanged\nunchanged: displayed"),
        ("env-label","x.go",'v := os.Getenv("TOKEN_LABEL")'),
        ("workflow-grants","workflow.yml","permissions:\n  id-token: write\n  contents: read\n  issues: 'none'"),
        ("sql-nonkey","c.sql","select set_config('app.title',E'Please enter',true);"),
        ("field-not-password","a.html","<input type=text value=search>"),
    ]
    return required,ordinary
