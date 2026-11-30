"""Synthetic source fragments with independently labelled inspection areas. No fragment runs."""

# First field is the source language. Every path in the signal inventory is otherwise neutral.
GROUPS = {
    "Keys and settings": r"""
ts|const region = process.env.CATALOGUE_REGION
js|const stage = import.meta.env.MODE
py|timeout = os.environ.get("READ_TIMEOUT")
go|port := os.Getenv("SERVICE_PORT")
java|String host = System.getenv("SERVICE_HOST");
kt|val schema = BuildConfig.SCHEMA
cs|var zone = Environment.GetEnvironmentVariable("TIME_ZONE");
rb|locale = ENV.fetch("DISPLAY_LOCALE")
php|$port = getenv('DISPLAY_PORT');
swift|let setting = ProcessInfo.processInfo.environment["PAGE_SIZE"]
ts|const zone = Deno.env.get("ZONE")
""",
    "Identity and permissions": r"""
py|@login_required
rb|before_action :authenticate_member!
cs|[Authorize(Roles = "editor")]
java|if (request.isUserInRole("editor")) { render(); }
kt|val claims = JWT.require(algorithm).build().verify(raw)
go|err := bcrypt.CompareHashAndPassword(stored, typed)
swift|let viewer = try req.auth.require(Member.self)
ts|const ok = await argon2.verify(digest, supplied)
js|const sid = req.cookies.session_id
py|viewer = jwt.decode(raw, signingMaterial, algorithms=choices)
php|if (password_verify($entry, $stored)) { continueView(); }
rb|return unless current_account.has_role?(:owner)
sql|SELECT current_setting('request.jwt.claims', true)
cs|if (User.IsInRole("reader")) return View();
""",
    "Database and storage": r"""
ts|await prisma.edition.findUnique({ where: selector })
js|await db.from("editions").upsert(changed)
go|rows, err := db.QueryContext(ctx, query, edition)
py|record = Edition.objects.filter(active=True).first()
rb|Edition.where(visible: true).update_all(listed: true)
cs|var item = await context.Editions.FirstOrDefaultAsync(filter);
java|entityManager.persist(edition);
php|$record = DB::table('editions')->first();
sql|CREATE OR REPLACE FUNCTION catalogue_total() RETURNS bigint
swift|try await Edition.query(on: req.db).all()
py|row = conn.execute("SELECT label FROM editions WHERE id = ?", key)
js|const result = await client.rpc('lookup_edition', args)
kt|val saved = repository.save(entity)
sql|ALTER POLICY readers ON editions USING (visible)
ts|await storage.bucket(bucketName).upload(localPath)
""",
    "Server entry points": r"""
ts|'use server'
py|@blueprint.route("/editions", methods=["GET"])
rb|get '/editions' do
cs|app.MapPost("/editions", SaveEdition);
java|@PutMapping("/editions")
kt|routing { post("/editions") { receiveEdition() } }
go|mux.HandleFunc("/editions", listEditions)
swift|app.get("editions", use: showEditions)
php|Route::patch('/editions', $handler);
ts|export async function POST(request) {
js|router.delete(path, removeEdition)
py|@api_view(['POST'])
""",
    "Outside text, links and commands": r"""
js|document.write(fragment)
py|item = pickle.loads(blob)
rb|view = YAML.load(body)
php|$item = unserialize($data);
go|cmd := exec.CommandContext(ctx, tool, args...)
java|return new ObjectInputStream(stream).readObject();
kt|webView.loadUrl(destination)
swift|UIApplication.shared.open(target)
cs|return RedirectToAction(actionName);
js|res.redirect(nextPage)
ts|ipcRenderer.invoke("open-edition", edition)
py|return redirect(target)
rb|redirect_to destination
cs|System.Diagnostics.Process.Start(info);
py|value = yaml.load(stream, Loader=yaml.Loader)
""",
    "App and browser settings": r"""
js|const transport = new Agent({ rejectUnauthorized: false })
ts|app.use(cors({ origin: origins }))
py|requests.get(service, verify=False)
go|clientConfig := tls.Config{InsecureSkipVerify: true}
kt|settings.allowFileAccess = false
cs|builder.WithOrigins(frontend).AllowCredentials();
java|webSettings.setAllowFileAccess(false);
swift|let isolation = WKWebViewConfiguration()
php|curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, false);
rb|client.verify_mode = OpenSSL::SSL::VERIFY_NONE
ts|ipcMain.handle("open-edition", handleOpen)
py|CORS_ALLOWED_ORIGINS = trusted_frontends
""",
    "Other services": r"""
js|await fetch(upstream, options)
ts|const reply = await axios.patch(remote, body)
py|response = httpx.get(url, params=params)
go|res, err := client.Do(req)
kt|val call = client.newCall(request)
cs|var result = await httpClient.GetAsync(uri);
java|var result = client.sendAsync(req, handler);
rb|reply = Net::HTTP.get_response(uri)
php|return curl_exec($handle);
swift|let reply = try await URLSession.shared.data(for: request)
py|reply = requests.post(remote, json=fields)
""",
    "Money, dates and limits": r"""
py|expires = start + timedelta(days=grace)
go|deadline := now.AddDate(0, 1, 0)
swift|let end = Calendar.current.date(byAdding: .day, value: 2, to: start)
kt|val due = today.plusDays(creditDays)
js|const cents = Math.round(price * 100)
rb|subtotal = unit_price * quantity
cs|var due = invoiceDate.AddDays(terms);
java|BigDecimal gross = net.multiply(taxRate);
sql|SELECT amount_cents * quantity FROM invoice_lines
php|$total = $subtotal + $tax;
ts|if (used >= quota) return exhausted()
py|difference = ends_at - begins_at
""",
    "Saved data, errors and background work": r"""
py|@shared_task
ts|await cache.put(request, response)
go|ticker := time.NewTicker(refresh)
swift|UserDefaults.standard.set(selected, forKey: field)
kt|val preferences = context.getSharedPreferences(key, mode)
java|scheduler.scheduleAtFixedRate(job, start, interval, unit);
rb|RefreshEditions.perform_later(user.id)
cs|_cache.Set(cacheKey, value);
js|localStorage.setItem("selection", selected)
py|except LookupError:\n    pass
rb|item = lookup(id) rescue nil
js|work().catch(() => {})
sql|SELECT cron.schedule(job_name, interval_text, job_text)
php|RefreshEditions::dispatch($edition);
""",
}

HARMLESS = """
ts|export type Role = "staff" | "guest";
ts|export interface SessionBadge { session: string; role: Role }
ts|type Pair = { get: () => string; set: (s: string) => void }
ts|type Permissions = Record<string, boolean>
ts|const permissionLabel = "Permission"
js|function limitText(text) { return text.slice(0, 24) }
js|const columns = [{key: "status", label: "Status"}]
js|const button = document.createElement("button")
tsx|return <button type="button">Choose</button>
tsx|return <p key={row.id}>{row.title}</p>
css|.session-badge { color: navy; padding: 4px }
css|.permissions .role { display: inline-block }
css|input[type=password] { border: 1px solid grey }
md|Review the session cookies with the administrator.
md|The next edition contains a chapter on date calculations.
txt|The word permissions appears on the card.
txt|The column says SELECT as a hint to readers.
md|Read about background jobs and saved data.
py|status_names = ["open", "closed"]
py|def label_for(role): return role.replace("_", " ")
py|session_title = header.capitalize()
py|sql_color = theme.palette["foreground"]
kt|val first = items.firstOrNull()
kt|val text = title.trim()
java|String label = tokenLabel.strip();
java|return heading.equalsIgnoreCase(title);
cs|var roleCaption = captions.FirstOrDefault();
cs|return string.Join(", ", names);
rb|labels = names.map(&:capitalize)
rb|caption = item.fetch(:caption, "Title")
php|$format = strtoupper($roleName);
php|return array_values($fields);
swift|let heading = titles.first ?? "Edition"
swift|let result = words.joined(separator: " ")
go|sort.Strings(titles)
go|return strings.TrimSpace(label)
js|const accepted = options.filter(option => option.enabled)
js|const selected = rows.find(row => row.name === requested)
ts|function calculateWidth(text: string) { return text.length * 8 }
ts|const note = "Please open the catalogue"
py|label = "waiting for background work"
sql|-- permission to edit this caption
sqltxt|Select a date and add your description.
json|{"key":"title","label":"Edition","roleLabel":"Role"}
yaml|permissionsLabel: Permissions
html|<button aria-label="Open menu">Menu</button>
html|<label for="role">Member role</label>
js|const placeholder = "<hidden value>"
tsx|const columns = [{ key: "account", title: "Account" }]
js|const dayName = ["Sunday", "Monday"][dayIndex]
"""

def cases(block):
    for index, line in enumerate(block.strip().splitlines(), 1):
        suffix, code = line.split("|", 1)
        yield "part%03d." % index + suffix, code.replace("\\n", "\n")
