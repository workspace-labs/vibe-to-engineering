"""Source-language leads for inspection. Patterns match syntax and have a fixed public explanation."""
import re
from typing import NamedTuple


class Area(NamedTuple):
    title: str
    reason: str
    names: object
    strong: object
    ordinary: object


def area(title, reason, names, strong="", ordinary=""):
    def pattern(source):
        return re.compile(source, re.IGNORECASE) if source else None
    return Area(title, reason, pattern(names), pattern(strong), pattern(ordinary))


AREAS = (
    area("Keys and settings", "key or configuration reference",
         r"(?:^|[/._-])(?:config|settings|credentials?|secrets?|env)(?:[/._-]|$)",
         ordinary=r"\b(?:process\.env|import\.meta\.env|os\.environ|BuildConfig|"
         r"ProcessInfo\.processInfo\.environment|ENV\s*\[|ENV\.fetch|Deno\.env\.get)\b|"
         r"\b(?:getenv|LookupEnv|GetEnvironmentVariable|env)\s*\(|\b(?:configuration|config)\s*\[\s*['\"]"),
    area("Identity and permissions", "identity, role or session handling",
         r"(?:^|[/._-])(?:auth(?:entication|orization)?|login|logout|sessions?|identity|rbac|roles?|permissions?|admin(?:istration)?)(?:[/._-]|$)",
         r"\b(?:signIn|signOut|isAdmin|requireRole|getSession|current_user|currentUser|authenticate|authorize|hasPermission|"
         r"isAuthenticated|auth\.uid|session\.(?:get|user)|request\.user|req\.user|(?:user|claims)\.role|"
         r"PreAuthorize|authorizeRequests|authorizeHttpRequests|isUserInRole|isInRole|hasRole|has_role|"
         r"login_required|permission_required|permission_classes|RequiresRoles|RolesAllowed|Secured|"
         r"AuthenticationFilter|AuthorizationFilter|AuthorizeAttribute|AuthenticationMiddleware)\b|"
         r"\[\s*(?:Authorize|AllowAnonymous)\b|"
         r"\bbefore_(?:action|filter)\s*(?:\(\s*)?[:'\"](?:authenticate|require|authorize|ensure|verify|check)|"
         r"\b(?:req\.auth\.(?:require|get)|(?:session|authentication)Manager\.(?:create|get|validate)|"
         r"jwt[s]?\.(?:verify|decode|require|parse|parser|parseWithClaims)|verifyJWT|jwtVerify|decode_token|"
         r"parse_signed|(?:bcrypt|argon2|passwordHasher|passwordEncoder|hash)\.(?:checkpw|compare(?:Sync)?|CompareHashAndPassword|verify(?:Password)?|matches|check)|"
         r"check_password(?:_hash)?|verify_password|password_verify|compareHashAndPassword)\s*\(|"
         r"\b(?:cookies?|cookieJar)\s*(?:\.\s*(?:get\s*\(\s*['\"]|set\s*\(\s*['\"])?|\[\s*['\"])(?:session|sid|auth|connect\.sid)|"
         r"\b(?:Set-Cookie|httpOnly|set_session_cookie|session_start|session_regenerate_id)\b|"
         r"\bcurrent_setting\(\s*['\"]request\.jwt\."),
    area("Database and storage", "stored records, rules or file transfers",
         r"(?:\.sql$|(?:^|[/._-])(?:migrations?|schema|policies|storage|uploads?|downloads?)(?:[/._-]|$))",
         r"\b(?:(?:create|alter|drop)\s+(?:(?:or\s+replace|materialized)\s+)?(?:policy|table|function|procedure|trigger|view)|"
         r"row\s+level\s+security|security\s+(?:definer|invoker)|grant\s+(?:select|insert|update|execute|all)|"
         r"match\s+/databases|allow\s+(?:read|write)|storage\.from|putObject|getObject|uploadFile|downloadFile|send_file|request\.files|req\.file|multipart/form-data)\b|"
         r"\b(?:insert\s+into|delete\s+from|update\s+[\w.]{1,100}\s+set)\b|"
         r"\b(?:rpc|callproc|executeProcedure|update_all|delete_all|updateMany|createMany|deleteMany|findOneAndUpdate|"
         r"SaveChanges(?:Async)?|Execute(?:Update|Delete)(?:Async)?|upsert|updateOrCreate|bulk_create|bulk_update)\s*\(|"
         r"\b(?:entityManager|repo(?:sitory)?|session|db|ctx|context)\.(?:save|persist|merge|delete|commit|add|exec(?:Context)?|transaction|autoMigrate)\s*\(|"
         r"\b(?:prisma|db|database)\.\w{1,80}\.(?:create|update|delete|save|insert)\s*\(|"
         r"\.(?:save|destroy|update|create)!\s*\(|\b(?:managedObjectContext|modelContext)\.(?:save|insert|delete)\s*\(|"
         r"\.(?:filter|where)\([^()\n]{0,160}\)\.(?:update|delete)\s*\(|"
         r"\b(?:storage|bucket|blobClient)\b.{0,100}\.(?:upload|download|put|delete|save|openRead)\s*\(",
         r"\b(?:select\s+(?:distinct\s+)?[\w.*(][^;\n]{0,180}?\s+from\s+[\w.\x22\x60]|"
         r"db::table|\.?(?:findUnique|findMany|findByPk|findOneBy|findById|firstOrDefaultAsync|ToListAsync|"
         r"getRepository|queryRowContext|queryContext|queryRow|fetchAllAssociative|executeQuery|rawQuery|pluck|whereRaw)\s*\(|"
         r"objects\.(?:get|filter|all|exclude|raw|select_related)\s*\(|"
         r"(?:db|knex|supabase|prisma|repository|entityManager)\.(?:from|table|query|find|select|raw)\s*\(|"
         r"\w+\.query\(\s*on:|\b[A-Z]\w*\.where\s*\()"),
    area("Server entry points", "incoming request handler",
         r"(?:^|[/._-])(?:api|handlers?|endpoints?|controllers?|routes?|server)(?:[/._-]|$)",
         r"(?:\b(?:app|router|server|fastify|routes?|blueprint|api|endpoint|application|bp)\.(?:get|post|put|patch|delete|use|route|listen|add_route|"
         r"map(?:get|put|post|patch|delete|group|controllers))\s*\(|"
         r"\b(?:HandleFunc|createServer|urlpatterns|do_GET|do_POST|HttpGet|HttpPost|HttpPut|HttpPatch|HttpDelete)\b|"
         r"@(?:\w+\.)?(?:RestController|(?:Request|Put|Patch|Delete|Get|Post)Mapping|Controller|Route|api_view|"
         r"route|get|post|put|patch|delete)\b|\b(?:Route|Router)::(?:any|get|post|put|patch|delete)\s*\(|"
         r"\bexport\s+(?:async\s+)?function\s+(?:GET|POST|PUT|DELETE|PATCH)\s*\(|"
         r"^\s*['\"]use server['\"]|\b(?:routing\s*\{\s*)?(?:get|post|put|patch|delete)\s*(?:\(\s*['\"]/[^'\"]*['\"]\s*\)\s*\{|"
         r"\s+['\"]/[^'\"]*['\"]\s+do\b))"),
    area("Outside text, links and commands", "renders outside text, opens a resource or runs a command",
         r"(?:^|[/._-])(?:shell|launcher|webview|subprocess)(?:[/._-]|$)",
         r"\b(?:innerHTML|outerHTML|dangerouslySetInnerHTML|v-html|insertAdjacentHTML|openExternal|openURL|window\.open|"
         r"openFile|readFileSync|readFile|eval|execFile|execSync|child_process|subprocess\.(?:run|Popen)|os\.system|Runtime\.getRuntime|ProcessBuilder)\b|"
         r"\b(?:open|fopen|exec|spawn|unserialize|Marshal\.load|(?:pickle|dill)\.loads?|yaml\.(?:unsafe_load|load)|"
         r"ObjectInputStream|readObject|exec\.Command(?:Context)?|Process\.Start|document\.write(?:ln)?|"
         r"(?:window\.)?location\.(?:assign|replace)|Redirect(?:ToAction|ToRoute|Response)?|loadURL|"
         r"UIApplication\.shared\.open|(?:ipcRenderer|ipcMain)\.(?:invoke|handle|send|on)|evaluateJavaScript|postMessage)\s*\(|"
         r"\b(?:loadDataWithBaseURL|loadHTMLString|loadHTML)\s*\(|\bheader\s*\(\s*['\"]Location\s*:|"
         r"\bredirect_to\b|\b(?:location\.href|location\.window)\s*="),
    area("App and browser settings", "desktop, browser or mobile permissions and isolation",
         r"(?:^|/)(?:AndroidManifest\.xml|Info\.plist|[^/]+\.entitlements|manifest\.json|electron-builder\.[^/]+|tauri\.conf\.json)$",
         r"\b(?:contextIsolation|nodeIntegration|BrowserWindow|webSecurity|uses-permission|android:exported|NSAppTransportSecurity|"
         r"setJavaScriptEnabled|content.security.policy|host_permissions|chrome\.permissions|WKWebView(?:Configuration)?|"
         r"rejectUnauthorized|InsecureSkipVerify|verify_mode|CURLOPT_SSL_VERIFY(?:PEER|HOST)|setAllowFileAccess|"
         r"allowFileAccess|setAllowUniversalAccessFromFileURLs|setAllowContentAccess|AllowAnyOrigin|WithOrigins|"
         r"allowedOrigins|CORS_ALLOWED_ORIGINS|allow_origins|Access-Control-Allow-Origin|"
         r"(?:session|csrf)_cookie_(?:secure|httponly|samesite)|setHostnameVerifier|javaScriptCanOpenWindowsAutomatically|"
         r"javaScriptEnabled|tls\.Config|minimumTLSProtocolVersion|setSSLSocketFactory|"
         r"DangerousAcceptAnyServerCertificateValidator|ipc(?:Main|Renderer)\.(?:on|handle|invoke|send))\b|"
         r"\b(?:CORS|addCorsMappings|UseCors|setAllowedOriginPatterns)\s*\(|\bverify\s*=\s*False\b|"
         r"\bssl\s*=\s*(?:false|False)\b|\.allow(?:InvalidCertificates|InvalidHostnames)\b"),
    area("Other services", "outgoing service request",
         r"(?:^|[/._-])(?:integrations?|webhooks?|httpclient)(?:[/._-]|$)",
         ordinary=r"\bHttpResponse\s*<[^>]{1,100}>[^;]{0,150}\.send\s*\(|(?<![\w.:])(?:(?:window|globalThis)\.)?fetch\s*\(|\b(?:XMLHttpRequest|WebSocket|EventSource|URLSession|HttpClient|HttpRequest|urlopen|curl_exec|"
         r"(?:axios|requests|httpx|http|aiohttp)\.(?:get|post|put|patch|delete|head|request|PostForm|(?:Async)?Client|NewRequest(?:WithContext)?)|"
         r"(?:httpClient|http|client)\.(?:Do|(?:Get(?:String|ByteArray|Stream|FromJson)?|Send|Post|Put|Delete)(?:Async)|newCall)|"
         r"Http::(?:get|post|put|patch|delete)|"
         r"Net::HTTP\.(?:get(?:_response)?|post|start)|RestTemplate|WebClient\.builder)\s*[.(]"),
    area("Money, dates and limits", "calculation, deadline or limit",
         r"(?:^|[/._-])(?:billing|payments?|prices?|pricing|tax|quotas?|limits?|deadlines?)(?:[/._-]|$)",
         ordinary=r"\b(?:\w{0,45}_)?(?:amount(?:_cents)?|price|fee|tax|balance|discount|totalCents|subTotal|expiry|deadline|expiresAt|quota|limit|MAX_[A-Z_]+)"
         r"\s*(?:[<>!=+*/-]=?|:)|(?:[><=/*+-])\s*[$]?(?:quota|discount|unit_price|taxRate|capacity|limit)\b|"
         r"\b(?:Date\.now|DateTime\.now|datetime\.(?:now|utcnow)|BigDecimal|Decimal|calculate(?:Fee|Total|Price)|rateLimit|"
         r"timedelta|dateAdd|dateDiff|addDate|(?:add|plus|minus)(?:Days|Hours|Minutes|Seconds|Months|Years)|"
         r"time\.(?:Since|Until)|DateInterval|addingTimeInterval|"
         r"dateByAddingTimeInterval|Calendar\.current\.date|Duration\.between)\s*\(|"
         r"\b(?:ends?_at|expires_at|endDate)\s*-\s*(?:begins?_at|starts?_at|startDate)|"
         r"\b(?:Time|Date)\.(?:current|today)\s*[-+]\s*\d+\.(?:days?|minutes?|hours?|weeks?)|"
         r"\bBigDecimal\s+\w+\s*=.{0,120}\.(?:multiply|divide|subtract|add)\s*\(|"
         r"\.(?:multiply|subtract)\(\s*(?:tax|fee|rate|price)\w*"),
    area("Saved data, errors and background work", "cached data, quiet error handling or background work",
         r"(?:^|[/._-])(?:workers?|queues?|cron|cache|jobs?|persistence)(?:[/._-]|$)",
         ordinary=r"\b(?:localStorage|sessionStorage|indexedDB|SharedPreferences|getSharedPreferences|UserDefaults|AsyncStorage|enqueue|"
         r"scheduleJob|WorkManager|setInterval|create_task|serviceWorker|Scheduled|shared_task|background_task|"
         r"scheduleAtFixedRate|perform_later|perform_async|BackgroundService|BackgroundTasks|NewTicker|cron\.schedule)\b|"
         r"\b(?:_?cache|caches|redis|memcached)\.(?:(?:get|set|remove)(?:String|Async|StringAsync)?|put|match|open|delete|remember|fetch)\s*\(|"
         r"\b(?:prefs|preferences)\.edit\(\)\.put\w+\(|^\s*go\s+[\w.]+\s*\(|"
         r"::dispatch(?:Sync|AfterResponse)?\s*\(|\bcatch\s*(?:\([^)]{0,120}\))?\s*\{\s*\}|"
         r"\bexcept\b[^:\n]{0,100}:\s*pass\b|\.catch\s*\(\s*\(\s*\)\s*=>\s*(?:\{\s*\}|null|undefined)|\brescue\s+nil\b"),
)
