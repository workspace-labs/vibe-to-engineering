"""Hand-labelled F08 programs. Each snippet is a separate file with a neutral name."""
from important_signal_examples import cases

FORMS = {
    "Keys and settings": r"""
rs|let stage = std::env::var("REGION")?;
rs|let lang = std :: env ::\n    var ("LANGUAGE");
php|$stage = $_ENV["REGION"];
php|return $_ENV\n    ['DISPLAY_NAME'];
""",
    "Identity and permissions": r"""
js|const viewer = await auth.getUser();
js|return auth\n    .getUser ();
ts|let session = await getServerSession(options);
ts|return getServerSession\n  (options)
py|def show(viewer = Depends(get_current_user)): ...
py|viewer = Depends(\n    get_current_user)
php|if (Auth::check()) { show(); }
php|return Auth ::\n user ();
swift|context.evaluatePolicy(.deviceOwnerAuthentication, localizedReason: why)
swift|guard await policyContext\n   .evaluatePolicy (.deviceOwnerAuthentication, localizedReason: message) else { return }
ts|if (ability.can('read', item)) render(item)
ts|return ability\n  .can ("list", archive);
rb|return unless can? :read, document
rb|authorize! :edit, account
php|return Gate :: allows ('view', $item);
php|if (Gate::\n    allows ('modify', $thing)) show();
js|const privileges = account.permissions
py|if context["role"] == "owner": ...
rb|return unless role == :editor
php|return $account->role;
rb|access = principal[:permission]
py|permitted = roles in allowed_groups
ts|if (account?.roles.includes("staff")) render()
go|if principal.Role != allowed { return }
ts|const { role } = user
js|if (permission) { send(); }
py|if ('admin' in permissions): allow()
py|if not permissions: return None
rb|return unless roles
ts|if (!permissions) goBack()
ts|if (role && fallback) draw()
py|if permission or override: show()
ts|const { id, role } = profile
ts|const { permissions: grants } = identity
py|if profile.get("permission") != required: return
""",
    "Database and storage": r"""
js|await Product.findByIdAndUpdate(id, edits)
ts|await Book\n  .findByIdAndUpdate (record, changes)
py|rows = session.query(Item).filter_by(active=True)
py|values = (store.query(\n    Document)\n    .filter_by(archived=False))
rb|Book.find(params[:id]).update(title: title)
rb|User.find(lookup)\n    .update (name: display)
php|Item::where('sku', $sku)->delete();
php|Entry :: where(\n  'edition', $value\n)->delete ();
js|return Event.findByIdAndDelete (id);
rb|Order.find(lookup(user)).update(updated)
php|Item::where('category', $name)->first();
""",
    "Server entry points": r"""
ts|export default async function handler(req, res) { send(req, res); }
js|export default async function lookup (\n  request, response) { present(request, response) }
js|export const POST = async (request) => reply(request)
ts|export const PATCH =\n async (req: Request) => reply(req)
ts|Deno.serve(handler)
ts|Deno\n  .serve (processItem)
go|r.POST("/books", saveBook)
go|endpoints.PATCH("/items", updateItem)
go|mux.Handle(path, h)
go|serverMux.Handle ("/inventory", inventoryHandler)
go|engine.POST("/list", read)
js|export default async function handler(input, output) { read(input, output) }
rb|resources :orders
rb|resources( :volumes )
""",
    "Outside text, links and commands": r"""
js|window.location = destination
js|window\n  .location = result.next
py|return HttpResponseRedirect(chosen)
py|next_url = HttpResponseRedirect(\n    target)
ts|bridge.addEventListener('message', receive)
js|window.addEventListener(\n    "message", listener)
py|return mark_safe(result)
py|heading = mark_safe (text)
erb|<%= raw post.description %>
erb|<%= raw(summary) %>
php|echo $_GET['message'];
php|echo\n  $_GET ["title"];
cs|var serializer = new BinaryFormatter();
cs|BinaryFormatter formatter = CreateFormatter();
js|bridge.on("message", onIncoming)
""",
    "App and browser settings": r"""
py|CORS_ALLOW_ALL_ORIGINS = True
py|settings.CORS_ALLOW_ALL_ORIGINS = enabled
java|@CrossOrigin(origins = allowed)
java|@CrossOrigin\npublic class Catalog {}
py|ctx = ssl._create_unverified_context()
py|return ssl\n    ._create_unverified_context ()
java|http.csrf().disable();
java|security.csrf()\n    .disable ();
py|@csrf_exempt
py|@csrf_exempt\ndef form(request): ...
js|process.env.NODE_TLS_REJECT_UNAUTHORIZED = "0"
sh|export NODE_TLS_REJECT_UNAUTHORIZED=0
""",
    "Other services": r"""
js|await axios({ method: "get", url: target })
ts|return axios (\n   { url: endpoint })
cs|await _http.GetAsync(uri);
cs|return await networkClient\n  .PostAsJsonAsync (target, body);
rb|resp = Faraday.get(endpoint)
rb|Faraday\n   .post (target, fields)
php|return $client->request("GET", $address);
php|$answer = $service ->\n   request ('PUT', $target);
""",
    "Money, dates and limits": r"""
ts|const due = addDays(start, 4)
ts|return differenceInHours(current, previous)
js|const remaining = differenceInMinutes (due, now)
kt|val span = ChronoUnit.DAYS.between(start, end)
kt|val months = ChronoUnit.MONTHS\n   .between (opening, closing)
go|return created.Add(72 * time.Hour)
go|end := today.Add(\n grace * time.Minute)
rb|end_at = 3.days.from_now
rb|start = 2.weeks.ago
js|const span = end.getTime() - start.getTime()
ts|const margin = offset + scheduled\n   .getTime()
js|due.setDate(due.getDate() + 4)
ts|target.setDate (\n source.getDate () + offset)
js|if (files.length >= maxUploads) throw error
py|if max_records < count: return False
cs|if (items.Count > settings.MaxAttachments) return false;
py|if count >= MAX_UPLOADS: return None
ts|return items.length > limitCount
""",
    "Saved data, errors and background work": r"""
js|try { display(x) } catch (error) { return null }
ts|} catch (err) {\n    return [];\n}
js|return retrieve().catch(err => [])
ts|return request().catch(() => ({}))
py|except LookupError: return []
py|except ValueError as problem:\n    return None
cs|catch (Exception problem) { return default; }
cs|catch (TimeoutException)\n{\n    return null;\n}
go|if err != nil { return nil }
go|if problem != nil {\n   return nil, nil\n}
rb|rescue LookupError\n  []\nend
rb|begin; load; rescue; nil; end
kt|return result.getOrNull()
kt|val entry = runCatching { lookup(id) }\n    .getOrNull ()
swift|let model = try? lookup(id)
swift|return try? decode(bytes)
ts|const data = useQuery({ queryKey: ids, queryFn: getItems })
tsx|const entry = useSWR(path, read)
ts|const queries = useQueryClient()
js|await swr.mutate(key, nextState)
ts|const save = useMutation(options)
ts|client.setQueryData(ids, incoming)
ts|queryClient.invalidateQueries({ queryKey: ids })
js|client.writeQuery({ query, data: changes })
py|@lru_cache(maxsize=10)
py|@functools.lru_cache()
java|@Cacheable("items")
java|@Cacheable\npublic String title() { return heading; }
php|return Cache::remember('shelf', 40, $read);
php|return Cache ::\n  remember ($id, $ttl, $fn);
go|if err != nil { return Record{}, nil }
rb|current = find_group(name) rescue []
py|except KeyError:\n    return default_value
cs|catch { return Array.Empty<string>(); }
js|if (error) return null;
ts|if (response.error) {\n return [];\n}
py|if problem is not None:\n    return {}
cs|if (outcome.IsFailure) return default;
rb|return [] if err
kt|if (result.isFailure) { return emptyList() }
swift|guard error == nil else { return nil }
go|if err != nil { return nil, err }
js|setTimeout(refresh, 500)
ts|return setTimeout (\n   retry, delay)
""",
}

HARMLESS = r"""
ts|import { Header } from "@/components/inventory/warehouse-navigation"
tsx|import("@/features/invoices/OrderHistoryPanel")
js|export {total} from "@company/shared-calculations/formatInvoice"
js|require("@acme/badges/ReadReceiptIndicator")
java|return Class.forName("com.example.books.VolumeFormatter");
ts|export type Role = "viewer" | "staff";
ts|interface Membership { roles: string[]; permissions: string[] }
tsx|return <button role="tab">Library</button>
tsx|return <span className="grid-cols-[auto_minmax(0,1fr)]" />
tsx|return <label className="items-center gap-4">Display</label>
css|.selected-row[role=option] { padding: 4px; }
js|const columns = ["title", "permission", "role", "status"]
ts|select("edition,title,author,publication_date")
js|return t("catalogue.header.columnNames.lastUpdated")
ts|translate("inventory.panel.actions.archiveBook")
js|emit("CurrentVolumeChangedByEditorV2")
js|const text = "PendingBookRevisionStatus"
py|labels = ["Draft", "Printed", "Reserved", "Unlisted"]
py|print("Please choose a role")
php|return strtoupper($permissionCaption);
go|return strings.TrimSpace(displayName)
cs|return String.Join(" ", captions);
java|return title.toLowerCase();
kt|val caption = words.firstOrNull()
rb|values.map { |word| word.capitalize }
js|const cell = rows.find(item => item.code === column.code)
js|const selected = cards.filter(card => card.selected)
ts|const calculateMaxWidth = (titles) => titles.length * 8
js|const sorted = quantities.slice(0, displayCount)
js|return item.displayRoleName
tsx|return <input data-testid="invoice-row-9-selectButton" />
md|This chapter discusses signing in and loading dates.
txt|The list of fields is alphabetical.
ts|type Header = {\n role: string\n permissions: string[]\n}
js|const label = "Order" + "Status" + "Updated" + "Today"
js|const progress = coordinates.Add(point)
js|const label = renderDuration(amountOfText)
html|<span aria-label="User permissions">Profile</span>
js|const caption = "Use setTimeout() to delay the transition"
ts|const message = "Field: member.role"
py|label = "Example of return profile.permissions"
js|const heading = "Test the window.location = value example"
js|const help = "Call axios({ with options"
js|const name = "// library documentation"
js|const now = label; // useQuery(example) is a label
css|.grid .item { flex: 1; }
ts|const title = <button className="plain">Show</button>
ts|const docs = `Examples\nwindow.location = target\n`
py|description = '''Settings used in an example\nCORS_ALLOW_ALL_ORIGINS = True\n'''
go|package publisher /* notes\nDeno.serve(handler)\n*/
ts|const { first: role } = colors
js|const cell = r.get(column);
"""


def examples():
    for number, (area, examples_text) in enumerate(FORMS.items(), 1):
        for filename, source in cases(examples_text):
            yield "unit%d_%s" % (number, filename), area, source
    for filename, source in cases(HARMLESS):
        yield "basic_" + filename, None, source
