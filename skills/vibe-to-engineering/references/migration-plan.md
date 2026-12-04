# Migration plan

How to design the target architecture, cut the phases, prove behavior is preserved, and write the plan the human approves.

For confidential paths, follow the owner-held name map in SKILL.md under “Start here, every time”. Fill the plan, source ranges and map using the inventory’s public labels from the start. Supply the same name map to both print commands.

## Contents

1. Designing the target architecture
2. Cutting phases
3. Verification: proving behavior is preserved
4. The plan document
5. Filling the template and rendering the PDF
6. Revising an approved plan

## 1. Designing the target architecture

Start from what the project is, never from a template.

Load [standard-alignment.md](standard-alignment.md). Keep the engineering standard version and
source commit used in DIAGNOSE. Read its layout map, the tree chooser and only the family trees
and conditional guides this project actually needs. The target is the shared standard applied
to this project's existing responsibilities, within the findings and approved migration scope.

- **Inventory first.** List the responsibilities you found — features, domain rules, integrations, persistence, UI, configuration, wiring — and where each one lives now.
- **Choose the organizing principle from evidence.** Group by feature when changes mostly stay inside one feature (history shows a feature's files changing together); group by technical responsibility when the project is small or has a single feature. Use one principle consistently, mixing only where the stack dictates (for example a framework's routes folder).
- **Shared code** is code that two or more features use today. Code one feature uses lives with that feature.
- **The composition root** — the entry file — wires modules together and holds no feature logic.
- **Respect conventions and contracts.** Paths the framework or tools require stay where they must. External contracts keep their names and locations, or get a compatibility path that the plan names explicitly.
- **Proportion.** Every folder in the target tree has a one-line responsibility and at least one file that belongs there today. No folders for future use, no layers that only pass calls through, no interfaces with a single implementation unless a boundary or testing need is named.
- **Traceability.** Every structural change cites the finding it fixes. A change without a finding is not part of the plan.
- **Shared placement.** For each changed responsibility, name its target home, the applicable
  standard rule or due-at trigger, and any accepted project or framework rule taking precedence.
  Preserve a healthy existing home. Do not add empty folders or missing product capabilities
  merely because the shared map illustrates them.
- **Minimal movement.** A file that is already in a sensible place stays there. Rename only when a name misleads (C8), never for taste.

Before writing the plan, check the design against `engineering-standard.md`, above all C16 (overengineering).

## 2. Cutting phases

- **One objective per phase,** small enough that a failure can be traced to it and a reviewer can read its diff in one sitting. Split large moves by area.
- **The application works at the end of every phase,** and every phase is a safe place to stop for good.
- **Typical order:** safety net (only if needed) → pure moves and renames → splitting oversized modules → fixing boundaries and dependency direction → removing duplication → removing remnants and temporary shims → updating documentation that describes the structure → the documentation phase. Leave out what the project does not need.
- **The documentation phase comes last,** before the final review, and is approved like any other. It leaves a short record of the structure inside the project, in the form the project already uses: a new ADR in its ADR folder and format, if it has ADRs; a section in its architecture notes or CONTRIBUTING file, if it has those; otherwise a "Project layout" section in the README — one line per top-level folder or file saying its job — and a few lines for the key decisions, each with the simpler alternative rejected. It creates `docs/adr/` only if the owner asks for ADRs. The record describes the structure as it now is and why, never the migration's history (phases, checkpoints, dates of runs). The plan shows its exact text, so the owner approves the words, not the idea of a document. The owner may decline it at the plan gate ("no docs"): the revised plan has no documentation phase, the ledger records the decision, and the final report says the project holds no record.
- **Keep moves apart from logic edits.** A move phase moves files and updates the references to them, nothing else, so the diff recognizes every move. Splitting or rewriting code comes in its own phase.
- **Tests travel with their code:** a phase that moves code updates the tests' paths and imports in the same phase.
- **A rename that changes only letter case** (`Utils.js` → `utils.js`) is its own small step: on case-insensitive file systems (the macOS and Windows defaults) it is easy to get wrong. Prefer renames that change more than case.
- **Temporary compatibility shims** (for example a re-export left at an old path) only where an external contract or a large set of importers needs one. Each shim has a phase that removes it, or is declared permanent because a contract requires it.
- **No dependency changes.** If a finding can only be fixed by adding, removing or upgrading a dependency, list it in the plan as out of scope; the human decides about it separately.
- **Move files by name.** Never move with wildcards or whole-folder moves that could also carry files git ignores (local databases, `.env` files, build output): those are not in any checkpoint.

## 3. Verification: proving behavior is preserved

List the exact commands that run at the baseline and after every phase:

- **Build, type check, lint** — only the ones the project already uses.
- **Tests** — the project's own test command; record how many tests it finds.
- **A smoke run of the real entry point**, chosen by project type:
  - command-line tool or script: run it on a sample input and compare the output with the baseline's;
  - web server or API: start it, call the main routes, compare status codes and key content, stop it;
  - web front end: build it, load the main page in a headless browser, check the key content renders without errors;
  - library: from a small throwaway script outside the project, import the public entry points and call one function of each;
  - desktop or mobile app: build it, launch it, capture the main screen and compare it with the baseline capture.

  Stop anything the smoke run starts.

**Browser and Electron safety-net checks.** When writing a project-specific UI check:

- Before writing it, list the app’s external requests. Keep outbound network blocked. Serve exact local fixtures for the requests the check needs, including fonts, from files already in the project. If a font is unavailable, select a system fallback and record which face it replaced. Download nothing and keep the console assertions.
- Give each wait a deadline and wait for the state the next action needs. Check that its element is present, visible and enabled, the menu is open, or the named font faces have loaded. After a reload, wait for the new page and its required control. A fixed delay or a “document complete” event alone proves none of these.
- On timeout, report the missing state. Never conceal it with a retry, a longer delay or a weaker assertion. Run the harness at least twice against the unchanged baseline. If results differ, report both at the gate and withhold the harness as a safety net. Record a cause only when evidence establishes it.

**A check that starts a server** or another long-running process proves it is talking to the process it started:

- it takes a free port the system hands out (bind to port 0) and passes it in, never a default or fixed port — or, when the application cannot be given one, it confirms the port is free before starting;
- it keeps the process handle, waits for the application's own start-up signal (a log line or a health route), and fails at once if the process exits;
- before and after the calls, it confirms that its own process is still running and is the one listening on that port — another program, or a copy left running by an earlier check, answering instead is a failure, never a pass;
- it starts only when no earlier check's process is still running, and afterwards stops its process and confirms it is gone;
- it records the port, the process id and the start-up log in `evidence/`.

**Checks use throwaway data, never the owner's.** Before the baseline, the plan names for each check where the application reads and writes data — database files, upload and export folders — and how the check redirects it: an environment variable pointing at a temporary file, a temporary copy, or a test fixture. A check that would touch the owner's data is refused at the plan stage; a check that cannot be redirected is not run, and the human decides. Where the stack allows it, checks write no caches into the project (for example `PYTHONDONTWRITEBYTECODE=1`); otherwise the plan names the caches they write.

**Checks stay local.** A check never installs or updates dependencies, deploys, publishes, migrates or seeds a database, or sends anything anywhere. If the project's own build or test command does any of that (an `npm ci` inside `build`, for example), say so in the plan and propose a local alternative; if dependencies are missing, the baseline stops and the human decides.

**Pass means:** every check that passed at the baseline passes; the number of tests found is not lower (moved tests can silently fall outside the runner's file pattern); the smoke results match the baseline.

**Warn when the proof is old or does not reach the change.** Before presenting the plan, and again in every phase report and the final review, hold each result you rely on against what the plan changes:

- **Old:** the result was recorded before the project's current state — in an earlier session, at another commit, as a CI badge or a README claim, or before a later change to the files it covers. Run the check again where this stage allows it; otherwise warn.
- **Does not cover:** no check exercises the changed behavior the way it is really used. Example: the plan moves the code that saves data, and storage was checked with a page reload but never with a full restart of the application — a reload can pass from memory while nothing reached the disk.

Write each one as `VERIFICATION WARNING — <what is old or not covered> — <what the plan changes there> — <the check that would close it>`. A warning is not a failure and never a pass: it stands in the plan's summary and its Verification and recovery section and in every report until it is closed, and the behavior it names is never called verified. The human decides: add the check (in the safety-net phase), or accept the gap, recorded in the ledger in their words.

Every warning has one state, recorded in the ledger:

- **Open** — not decided yet. A plan may be presented with open warnings; planning stays read-only and runs nothing to close them. An approval that does not answer an open warning does not accept its gap: ask before the baseline. No phase that changes the behavior a warning names starts while it is open, and the final review reports no outcome while one is open.
- **Closed** — the check that covers the behavior ran through `evidence.py` on the project as it is now, and passed. Only that fresh run closes a warning; an older result, a different check passing, or the owner's word does not.
- **Accepted** — the human chose, in their own words, to go on without the check. The phases may proceed. The behavior stays unverified to the end: acceptance is permission to continue, never a pass.

The human answers an open warning in one of two ways, and they are not the same. **Add the check:** before the baseline this is a plan revision (section 6) that puts the covering check into the plan — in the safety-net phase when it has to be written — and the warning stays open until that check runs and passes. At a later gate, a check that already exists runs under that one approval; one that must be written is a corrective phase. **Accept the gap:** the warning becomes accepted. Authorizing a check never accepts the gap, and accepting the gap never authorizes a check.

A covering check that runs and fails closes nothing: the warning stays open. At the baseline the human may still approve continuing under "no new failures"; if their approval also speaks to the warning, it becomes accepted and the check stays a visible approved baseline failure (SKILL.md, section 6). If it does not, ask.

Every phase report, a failed one and a `RESTORED` report included, carries one `Verification Warning` line per open or accepted warning. A migration with an accepted warning finishes as `COMPLETE WITH ACCEPTED VERIFICATION GAPS` — or, when approved baseline failures remain as well, as `COMPLETE WITH APPROVED BASELINE FAILURES` with its `Not verified` lines — never as ALL GREEN (SKILL.md, sections 7, 8 and 9).

**Thin safety net?** If the tests do not cover the behavior the migration touches, the plan starts with a safety-net phase: characterization checks that record today's behavior (outputs for sample inputs, responses of key routes, rendered text) and compare against it after every phase. Keep them in `.vibe-to-engineering/checks/` unless the human wants them added to the project's own tests.

Use one stable behavior label for each warning. Record its decision on a line of its own in the ledger, as `Verification Warning: OPEN — <behavior>` or `Verification Warning: ACCEPTED BY OWNER — <behavior>`. When a fresh covering check passes, record `Verification Warning: CLOSED — <same behavior>` beside its evidence. The map carries each decision forward until another decision for that label or a new migration.

### Hand the work back

At completion or an owner stop, use the original diagnosis, the approved changes (if any), and the evidence for the files as they stand. Give the owner these answers. Use public names. A result on a disposable copy applies only to that copy.

- For **every original finding ID**, including minor ones, say what is resolved, what remains, the evidence, and which work the remainder affects. Include unfinished changes at a stop. A planned move or an accepted gap alone proves nothing was fixed.
- Name the **original request** and answer for each affected part using the table below. If there was no referral, say so. Starting the original work is a separate decision.
- Under **Checks to run again**, give the command, any required setup or local fixture, what it checks, and its last result. Say which checks a maintainer can run from a fresh checkout. Name each check available only in `.vibe-to-engineering/checks/` or another private location. Offer to keep those checks with the project's tests; wait for the owner's choice before copying anything. If no checks ran or none exist, say so.

| What the evidence shows for this part of the request | Answer |
|---|---|
| The layout allows the work and the evidence settles each previous blocker | Can proceed |
| A finding still prevents safe work | Still blocked — give its ID |
| The evidence does not settle a blocker | Still unverified — name the missing check or evidence |

Point the next maintainer to the project's layout notes, if kept. The ledger, map, evidence and checkpoints stay in the private migration folder. Identify any scratch folders and local runner enrollment needed for the checks. The owner decides what to keep. A fresh checkout lacks these local records.

When a referred change can proceed, hand that part back to the build standard. Size the change on its own and record its starting state and checks under §18 before editing.

A completed migration can leave part of the request unverified. A stop can leave other parts ready. At a stop use only the evidence already available; stop authorizes no further checks or changes.

## 4. The plan document

The plan is written for the project's owner, who may not be a developer: plain language first, technical detail after. Its sections, in this order (the template has them all):

1. **Summary for the owner** — the original request and which finding IDs hold it up, if any; where the project is now, the Material findings in plain words, the proposed architecture, one line per phase, and the approval scope. Approval records the plan and generates the map. The backup and Phase 1 also require the owner's explicit statement that the project is disposable and has synthetic secrets.
2. **CURRENT → MIGRATION → TARGET** — one landscape page: the current tree, the phases as numbered steps, the target tree.
3. **Findings** — ID, severity, criterion, evidence, impact. Minor findings too, marked as not acted on.
4. **Target architecture** — the target tree with a one-line responsibility for each folder, and every major decision with its reason and the simpler alternative rejected.
   Include an **Engineering basis**: standard version, source commit, project type, selected
   tree guides, due-at placement decisions and accepted project-specific overrides. This fixes
   which rules the owner approves and the final reviewer checks. Follow this section with the generated **Full tree: before** and **Full tree: after** pages, then **Lines in every folder: before and after**. Add the files and lines stored directly in each folder to get the project total. A count including subfolders already includes the folders inside it.
5. **Every file: before → after** — one row per file of the project, the ones the migration never touches included: its path; what happens to it (same · edited · moved → new path · split → parts · removed · new · ignored — never touched · nested repository — never touched); what it holds today and what it will hold afterwards, one line each. Rows are grouped by folder; a dependency or build-output folder is one row, and in a large project a folder whose files all stay the same may be one row (`src/ui/ — 42 files, unchanged`). The totals from the closing line of `checkpoint.py tree --current` stand above it, so the owner can see that no file was left out. Then **who owns each job**: every responsibility — database access, settings, routes, UI, domain rules, tests… — with the file or files that own it today and afterwards. Two owners before and one after is the point of a migration, in one glance.

   **Review candidates:** Keep the measurements and estimates for every file, including an intact move. Apply [§7 to the proposed change](standard-alignment.md#file-size-has-one-home). Only where a review is due, mark the row `review candidate` and show the jobs with their line ranges. Recheck the decision against the finished file.

   The helper fills the summary, largest files, folder table and both line columns of every file row.
   If a review depends on an estimated range, show the whole range and explain what the high end could require. Under **Why each new
   file exists**, list every new path, the old path and exact line ranges it comes from, the finding ID,
   and why the new file exists. Mark ranges read from the current file as `exact`. Use `not yet exact`
   only when the boundary cannot be known before the split, and give the reason in that row.
   The owner sees these rows before approval. For an output with no countable text, fill the separate purpose row and describe its place in its phase. The Migration Map allocates text lines only.

6. **Migration phases** — a summary table, then for each phase: objective, findings fixed, changes (old path → new path; what is split into what), files in scope, expected tree afterwards, verification, risks. Then the record the documentation phase leaves in the project: where it goes and its exact text.
7. **Verification and recovery** — the checks and what a pass means; how the backup and checkpoints work; what happens on a failure; that a restore needs approval.
8. **What will not change** — the behavior and external contracts that stay as they are; what is out of scope (features, bug fixes, dependencies, data).
9. **Risks** — each with likelihood, impact and mitigation.
10. **Approval** — plan version and date, what approval authorizes, how to approve. Approval alone records the plan and generates its map. On entry and resume, section 6’s `check-approval` must match the active approval and confirm the owner has identified a disposable project with synthetic secrets. Runner enrollment requires a separate human decision.

The two trees on the overview page are plain text in the checkpoint tool's tree format, without its title line and closing count lines, trimmed to the depth that shows the change — at most about 30 lines per tree on the overview page (`checkpoint.py tree --depth 2` shortens one). They keep the lines `tree` marks — files git ignores, nested repositories and the skill's own folder — so the plan itself shows what the migration never touches; when there are many, one marked line per folder is enough, because section 5 lists every file. The page never hides a line that does not fit; it spills visibly, which is one more reason to look at the PDF. In the current tree, mark what moves or disappears (`→ moves`, `✗ removed`); in the target tree, mark what is new (`+ new`).

## 5. Filling the template and rendering the PDF

1. From outside the project, pass a JSON array of planned changes on standard input to `/usr/bin/python3 -IB <skill>/scripts/plan_trees.py --project <project>`. Include `--name-map <absolute-file>` when the owner supplied a map. The helper reads the same current inventory as `checkpoint.py tree --current` and emits the template to standard output. Unlisted saved files stay unchanged. Use public project-relative paths. A split lists all its outputs, including the original path if one part stays there.

   Example input:

   ```json
   [
     {"op":"move","from":"old/format.py","to":"src/format.py"},
     {"op":"split","from":"report.py","to":["src/read.py","src/write.py"],"lines":[[35,45],18]},
     {"op":"edit","from":"README.md","lines":[20,25]},
     {"op":"remove","from":"old/notes.txt"},
     {"op":"new","to":"tests/test_format.py","lines":16}
   ]
   ```

   Give an `edit` or `new` row one `lines` estimate. Each estimate is a nonnegative integer or a pair `[low, high]` of nonnegative integers with `low <= high`. On a split, supply one entry in destination order for every output, even a source path kept in place. A move carries its measured count. Moves and removals take no estimate. Use the literal `"binary"`, `"symbolic link"` or `"secret file"` for an output of that kind. The file remains in the inventory with a label in its line cell.

   The helper also fills destination paths and sizes in **Why each new file exists**. Keep the rows for new and split text outputs. A move or edit has an optional allocation row. Keep it if the file receives mapped code and otherwise remove the whole marked block. Fill the remaining evidence, finding, phase and reason fields for the retained rows. Exact sizes appear once. Labelled non-text outputs have their own purpose rows and take no line allocation.

   The before count includes saved documentation, historical plans, reports and proof files. A line count does not establish what a file proves. Pass `--protect PUBLIC_PATH` to `plan_trees.py` for each additional file the owner or project marks secret. The helper recognizes secret filenames even in ignored folders. It checks physical file identity (device and inode) before reading ordinary files. A secret-named link also protects its endpoint, inside or outside the project, when the operating system can identify it from metadata. A missing, looping or inaccessible endpoint cannot be identified. Saved symbolic links keep their link label.

   A saved, nonempty file with the same Git index object as a known secret also gets the secret label. Separate ordinary files can have the same byte length or even the same unsaved contents. They are counted, including zero lines for a separate empty file. Git applies its own ignore rules. The helper stops before inventory if an ignore file is a known physical secret. A missing, unreadable or changing saved file stops measurement. The error uses its displayed path, including the owner’s public label when a name map is in use. Inspect a stable working copy with trusted Git configuration.

   The tree displays control characters, undecodable bytes and literal backslashes with visible escapes. The change list accepts printable UTF-8 paths with `/` separators. Entries outside that notation remain visible and unchanged.

   Keep both full trees, all generated counts, and the file/change cells as generated. Starting at 100 saved files in the measured before inventory, the table gives the highest wholly unchanged folder one row with its saved-file count. A change or planned destination anywhere beneath a folder keeps it open down to its unchanged subfolders. Root files and marked excluded entries keep their own rows. Both full trees still list every saved file.

   Write the descriptions beside the generated numbers. Changes to a path, operation or estimate require a fresh run of the helper before approval. The lowest estimates add up to the low end of the total. The highest estimates add up to its high end. When a total affects the owner’s decision, show one worked example from the actual rows and identify any unknown amounts. The cover names possible largest files. Folder change includes subfolders and reads “uncertain” when the estimate allows more than one outcome. Large counts use commas to separate thousands. A range of changes reads, for example, “-25 to +30”. If the migration uses an unchanged grouped file as a source for a mapped file, put its exact public path in a phase’s **From** path cell so the map can verify it. Reconcile the summary, overview and phase allocations with the file rows. To revise a path or action, correct the change list and regenerate. The before tree is measured and the after tree is planned. Only the overview uses the shortened trees.

   Use section 4’s `planstate.py` with `plan` for the complete HTML, `append-ledger` for each ledger addition and `map-data` for the approved map input. It publishes into the locked state directory and maintains its self-ignore file. Stop on any refusal.
2. Replace every `{{PLACEHOLDER}}`. Repeat the rows and blocks marked "repeat" as often as needed and delete unused ones. Escape `&`, `<` and `>` in inserted text. Text that really contains two braces is written `&#123;&#123;`.
3. Keep the file static and self-contained: no scripts or event handlers, and no external stylesheets, fonts or images. The file begins with the template's `<!DOCTYPE html>` line, with nothing but ordinary spaces before it. The renderer refuses leftover placeholders, scripts, external resources and anything before the doctype, blocks every network lookup while it prints, and prints nothing when the browser reports the plan against its content security policy.
4. Render: `/usr/bin/python3 -IB <skill>/scripts/render_pdf.py <html> <pdf>`. It looks for Chrome, Chromium, Edge or Brave, in their installation folders, including Playwright's browser cache. To select a different trusted browser, set `V2E_BROWSER` to its absolute installation path outside the project. Put the plan under the project's `.vibe-to-engineering/` folder; a standalone HTML file uses its own containing directory as the project. It prints under a content security policy — the browser runs no script and loads nothing but images written into the plan — and refuses any `<meta>` line besides the template's two.
5. The renderer rejects an input/output collision and unsafe destination links. It renders beside the destination and replaces an existing PDF only after a successful browser exit and validation; a failure leaves the previous PDF intact. Use the standard plan filenames in the state folder for the copy the owner will approve. Keep its printed presentation receipt. Show the resulting PDF, or the HTML only if the browser was unavailable (exit 3). Check that the scope sentence is on the cover and that the summary agrees with it. A print failure may leave an earlier PDF on disk. Retry before showing anything. Pass the saved receipt with the owner’s approval as described in SKILL.md section 5 and The migration map. Standalone prints and historical reprints are exports.

## 6. Revising an approved plan

A revision gets a new version number in the plan, a new PDF, a new fingerprint and a new approval. Record in the ledger what changed and why. Completed phases stay completed; the revision covers what remains.
