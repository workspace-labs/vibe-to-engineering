---
name: vibe-to-engineering
description: "Decides from evidence whether an existing software project's structure shows vibe-coded or ad-hoc development and, only if restructuring is justified, converts it into a project-specific engineered architecture through a controlled migration the human approves step by step: read-only inspection and diagnosis, current and target trees, a phased plan with Engineering-Migration-Plan.pdf, a verified recovery baseline, one approved phase at a time with tests and a checkpoint after each, failure investigation against the last known-good checkpoint, and a final review that reports ALL GREEN only when every final check passes. Use when the user invokes vibe-to-engineering, asks whether a project is vibe-coded or structurally sound, or asks to restructure a whole existing project into a proper engineering architecture. Not for building features, fixing bugs or small local refactors."
license: MIT
metadata:
  version: "0.9.0-dev"
---

# vibe-to-engineering

vibe prepares your folders. It does not check your code for mistakes or security problems.

**Development status — unreleased candidate.** Read-only INSPECT, DIAGNOSE and DESIGN are allowed on
a real project.
The plan HTML, PDF and ledger go in `<project>/.vibe-to-engineering/` with its `.gitignore`.
The approved plan's map files go in that same folder. Backup, baseline checks, runner enrollment
and every phase are limited to disposable projects with synthetic secrets. Execution is macOS-only.
Linux, Windows and other platforms refuse before project, registry, scratch or probe operations.
Native macOS regression and workflow exams,
fresh-user verification, independent review and owner release approval remain required. Installing this
folder does not establish readiness or close NEW-5.

Turns a structurally weak, ad-hoc ("vibe-coded") software project into an appropriately engineered one — only when the evidence says it needs it — through a migration the human approves one step at a time.

```
INSPECT → DIAGNOSE → DESIGN TARGET ARCHITECTURE → CREATE MIGRATION PLAN → GENERATE PDF
→ PLAN APPROVAL + DISPOSABLE FIXTURE CONFIRMATION → CREATE + VERIFY BACKUP → PHASE 1 → TEST + VERIFY → CHECKPOINT
→ HUMAN APPROVAL → NEXT PHASE → … → FINAL REVIEW → ALL GREEN
```

Engineering here means the right structure for this project — never more folders, layers or abstractions for their own sake. Many projects need no migration, and saying so is a correct result.

**Read → plan → human approval → work.** Inspect the real project first. If migration is justified,
show the human exactly what the agent will do, in which files and phases, with the target tree,
checks and recovery limits. Present the plan and PDF, then stop. A request to inspect, plan or
use this skill is not approval to execute a plan the human has not seen. No project code changes,
baseline checks, checkpoint creation or runner enrollment happen at the planning gate.

**Shared engineering standard.** Use [standard alignment](references/standard-alignment.md) in
DIAGNOSE, DESIGN TARGET ARCHITECTURE and FINAL REVIEW. This package bundles engineering standard
**1.22.0**, its layout map and all ten project-type trees, pinned for offline use. The standard
defines where work belongs, which parts may depend on each other and when a new part is due.
Here its offer of a vibe assessment is already answered. Continue with this assessment.

## Start here, every time

Open the first question with “I can hide private names before I show your folder list. Are any names private?” Before listing any names, ask the owner whether any project, file or folder names are confidential. Wait for the answer. If there are any, have the owner supply an absolute path to a private JSON file outside the project. It maps each exact name component to a unique neutral label, for example `{"Orchard notes.py":"private-file-1","Orchard drafts":"private-folder-1"}`. Include names that repeat the confidential wording in another filename. Keep this same mapping privately for the whole run, including retries, revisions and later sessions.

Give `planstate.py plan`, `planstate.py check-approval`, `plan_trees.py`, `migration_evidence.py`, `tree --current`, `render_pdf.py <html> <pdf>` and `render_map.py --project <project>` the extra arguments `--name-map <absolute-file>` every time. Use only the resulting public names when composing the plan HTML, ledger, Migration Map JSON, headings, old-line ranges and messages, before writing or presenting any of them. Keep source IDs, counts and ranges tied to those names. Use the private mapping only for actual disk access. Never copy it into the project, approval or evidence. If the map is missing, ambiguous, or declared wording appears anywhere in another name, stop before displaying or recording the inventory. The refusal shows the complete filename with angle-bracketed public labels in place of private wording. Add that full name to the private mapping before retrying. Ordinary projects use the existing commands.

1. **Find the project.** It is the folder the human names. If none is named, it is the root of the current git repository, or else the current folder. If that is not clearly one software project (a home folder, a folder holding several projects, an empty folder), ask which one. Use the owner’s public project label when naming the project. The project folder itself is never moved or renamed.
2. **Resume if a migration exists.** If `<project>/.vibe-to-engineering/ledger.md` exists, read it. Its last entry says where the migration stands: tell the human in one line and continue from exactly there. Never redo a completed phase; never skip a gate. If a baseline or phase checkpoint may have been saved before its ledger entry, [reconcile the saved checkpoint](references/recovery.md#resume-a-published-checkpoint) after the approval checks below. If a started phase is actually incomplete, follow section 8. If the last entry is a completion (ALL GREEN, COMPLETE WITH APPROVED BASELINE FAILURES, or COMPLETE WITH ACCEPTED VERIFICATION GAPS) or MIGRATION STOPPED, that migration is over: say so, and begin again at INSPECT only if the human asks. A new migration keeps the same ledger and store, and gives its checkpoints a run prefix (`r2-00-baseline`), because labels are never reused.
3. Otherwise begin at INSPECT.

On resume, an approval by itself permits only recording the plan approval and generating the map. Before backup, baseline or Phase 1, apply section 6’s checks again: the current plan must match its approval and the owner must have confirmed a disposable project with synthetic secrets. Runner enrollment always needs the human’s separate decision.

**Conventions.** `<skill>` is this skill's folder and `<project>` the project's folder. `checkpoint.py …` is short for `/usr/bin/python3 -IB <skill>/scripts/checkpoint.py --project <project> …` on macOS. Use the absolute path of an independently installed skill outside the inspected project. Before approval, start tools from a trusted folder outside the project with a clean environment (no shell startup, interpreter, developer-tool or loader overrides). Use the system Python in isolated mode as shown, including for read-only history helpers: explicitly import siblings from the trusted skill's scripts directory. Use absolute paths for any other inspection utility, including optional `pdftotext`; verify the chosen installation and its resolved target are outside the project. If you cannot establish the tool's identity, stop before launch. Other platforms remain unsupported; help is available without execution.

## Human gates

When the owner must decide, the first sentence of the entire reply tells them what their answer will do to their project. Put that sentence before any status heading, progress summary, evidence or question, including on resume. Name the actual file, change, program or unchecked behavior. Follow it with the evidence, available options and required status lines. For example:

| When an answer is needed | First sentence to adapt |
|---|---|
| Choose a project or protect a file | “Tell me which folder to inspect so I open only that project.” / “I can leave this file closed and use its name and size, or you can tell me which parts are safe to read.” |
| Plan approval or revision | “Approving this version lets me make your map.” / “If you approve the revised plan, I’ll use these new file moves.” |
| Permission to try the moves | “To try moving files, I need a copy you can throw away, with made-up keys and no real data.” |
| Checks need a program | “Allowing [program] lets me try it once and remember this copy so I can use it for [named checks].” |
| A check fails or leaves something untested | “You can pause here, or let the moves continue with [actual problem] still present.” / “You can ask for a check of [behavior], or continue knowing it hasn’t been checked.” |
| An unexpected change or a harmful project rule | “Your answer decides whether we keep [actual choice] or draw up a different move for you to review.” |
| Next phase, corrective phase or final review | “Your yes lets me [move these particular files / draw up this repair / check the finished folders].” |
| A move failed | “Stopping leaves the files as they are, restoring puts the covered files back to [saved point], and approving [specific repair] lets me try it and check again.” Offer only the choices still available. |
| After restoring or correcting | “Your yes lets me try [named phase] from [saved point / current files].” |

The human owns every decision that changes the project. Stop and wait at:

| Gate | You stop when |
|---|---|
| Plan | the plan and its PDF are written |
| Next phase | a phase is complete (after the last one: before the final review) |
| Baseline not green | the starting checks fail or cannot prove the application works |
| Enrollment | a check needs a runner that is not enrolled, or whose enrolled identity no longer matches |
| Unexpected change | the project changed while you were waiting |
| Break | a failure you may not fix inside the phase (section 8), and before any restore |
| Correction limit | two failed CORRECT attempts in the same phase: recommend STOP or RESTORE of a named checkpoint and wait |
| Restored | a restore is done and verified (section 8); the phase whose changes it undid is not complete |
| Plan change | reality contradicts the approved plan, or the human asks for a different target |
| Corrective phase | the final review found blocking findings |

**ONE APPROVAL = ONE STEP.** The decision table below governs these cases. Read each row from the observed facts to the action. If the facts are unclear, ask before proceeding. Record every approval in the ledger with the human's words, the time and what it approved.

| Decision | Observed facts (alternatives separated by commas) | Action | Instructions |
|---|---|---|---|
| Approval | question, comment, silence, other step | Ask | A question, a comment, silence, or approval of something else is not approval — ask. |
| Approval | this step explicitly approved | Take this step | Record the exact words and the named step. |
| Phase boundary | blanket permission, one phase approved | Wait | For either request, even if the human says "do all the phases", stop after each one and wait for the next approval. |
| Scope | feature, bug fix, small local refactor | Decline migration workflow | Follow the scope in the skill description. |
| Scope | whole-project structural review | Inspect | Inspect the existing project read-only. |
| Inspection | unread, inaccessible | Report unknown | Identify the part and the reason. Never judge what you did not read. |
| Standard | conflicting local decision | Follow project decision | Use the project's rules and decisions. They outrank this skill's standard. |
| Diagnosis | layout preference only | No finding | Never make a finding because the tree differs from a preferred layout. |
| Verdict | no findings, minor findings only | NO MIGRATION REQUIRED | Give the evidenced verdict in section 2. Then stop. Write nothing. |
| Verdict | material structural finding | Apply the four-part verdict | Apply all four conditions in references/engineering-standard.md §4 before design. Design only when all four hold. Otherwise report NO MIGRATION REQUIRED and explain why. |
| Standard | documented choice causes evidenced harm | Wait for owner | Show the harm and ask whether the owner wants to reconsider the choice. Wait before proposing a conflicting design. |
| Resume | phase completed | Wait at next gate | Use the ledger instructions under Start here. |
| Resume | phase started without a completion entry | Reconcile | Check for a saved checkpoint under Start here. Report an incomplete phase under section 8. |
| Resume | phase started but incomplete | Report break | Follow section 8. |
| CORRECT | 0 failed attempts, 1 failed attempt | Offer an in-scope correction | Propose it only when the evidence supports it. Wait for approval. |
| CORRECT | 2 or more failed attempts | Recommend STOP or named RESTORE and wait | Leave the failed state in place until the human decides. |
| Correction count | new session, different failure reason, RETRY MIGRATION of same phase, revision leaves this phase's approach unchanged | Keep count | Read the phase's ledger history in section 8. |
| Correction count | approved revision changes this phase's approach | Record reset for this phase | Name the approved version and what changed. |
| Check batch | wrapper 1, wrapper 2, wrapper 3, missing record, invalid record, status mismatch | Mark remainder NOT RUN and report | Follow [Running a check batch](#running-a-check-batch). |
| Baseline check | wrapper 0 and nonzero child exit, wrapper 0 and child signal | Record FAIL and continue | Complete the baseline under [Running a check batch](#running-a-check-batch). |
| Final review | all required checks passed and warnings closed | ALL GREEN | Use the section 9 evidence and report format. |
| Final review | approved baseline failures only, approved failures and accepted gaps | COMPLETE WITH APPROVED BASELINE FAILURES | List each exception, including every accepted gap. |
| Final review | accepted gaps and all required checks passed | COMPLETE WITH ACCEPTED VERIFICATION GAPS | List each accepted gap. |
| Final review | blocking finding, open warning | AWAITING HUMAN APPROVAL | Use section 9 steps 5 and 6. |
| Tree | full inventory requested | Show complete tree | Use the unabridged inventory from section 1. |
| Abstraction | simpler alternative unexamined | Withhold abstraction | Complete the C16 comparison in section 3 before proposing it. |
| Abstraction | evidenced C16 reason and simpler alternative insufficient | Record decision | Record the trade-off and the finding that justifies it. |

### Stop, restore, correct, retry

Four separate transitions. Each is the human's decision, and none happens as part of another. A phase completes only when its whole verification passes — never because of a stop or a restore.

| Transition | What happens | What the human's word authorizes |
|---|---|---|
| **STOP** | The migration ends where it is. Nothing is restored, undone or changed: at a failure gate the failed state stays in place (it is saved under the unique failed-state label recorded in the ledger). Report `MIGRATION STOPPED` and record the stop if a ledger already exists. | Stopping only. Restoring a checkpoint later is a separate RESTORE. |
| **RESTORE `<label>`** | `checkpoint.py restore <label> --apply`, then its verification (section 8), then the `RESTORED <label>` report and a stop. | That restore and its verification — nothing after them. |
| **CORRECT** | The correction the failure report proposed, inside the failed phase, then the whole phase verification again (checks and architecture check). If everything passes, the phase finishes with `PHASE n COMPLETE`; if not, it is a new break. A correction that changes the target, later phases or anything outside this phase is a plan change: revise the plan first. | That correction and the re-verification of that phase. |
| **RETRY MIGRATION** | The migration moves on after a RESTORE or a CORRECT: phase n again from its first step (after a restore, from the restored checkpoint), or the next phase after a corrected one. | Only its own explicit approval ("retry phase 2", "go ahead with phase 3"). An approval to restore or to correct never includes it. |

```
MIGRATION STOPPED
Project: unchanged by this stop — <before any moves, after phase n, or at the failed state saved under its label>
Last verified checkpoint: <label, or none taken yet> (restoring it needs its own approval)
```

At every owner stop, [hand the work back](references/migration-plan.md#hand-the-work-back) using the evidence already available. Before a plan exists, report in chat.

If you find an old `Engineering-Migration-Plan.html.important-files.json`, it listed files for an earlier code review. Only the owner decides whether to remove it.

## Status lines

Print these exactly, each on its own line:

- `NO MIGRATION REQUIRED`
- `AWAITING HUMAN APPROVAL`
- `PHASE n COMPLETE` and `PHASE n FAILED` (the blocks in sections 7 and 8)
- `RESTORED <label>` and `MIGRATION STOPPED` (the blocks in section 8 and under Human gates)
- `VIBE-TO-ENGINEERING — ALL GREEN`, or `VIBE-TO-ENGINEERING — COMPLETE WITH APPROVED BASELINE FAILURES` (section 9)
- `VIBE-TO-ENGINEERING — COMPLETE WITH ACCEPTED VERIFICATION GAPS` (section 9)
- `Verification Warning: OPEN — …` and `Verification Warning: ACCEPTED BY OWNER — …` (inside the blocks of sections 7 and 8, the RESTORED block included)

Never write PASS for a check that did not run: write `N/A — <reason>` or `FAIL`. Never write PASS for a check that fails, even when its failure was approved at the baseline.

## 1. INSPECT (read-only)

Read the project’s privacy instructions first. After the names question, identify instruction files by name. Start with the public instructions. If an instruction file may itself be private, ask the owner for the applicable rules before opening it. Read the applicable README, agent instructions and local rules separately from ordinary files, including rules for each folder you enter. Resolve any privacy directions they refer to before opening other files. Never batch a rules read with a content read it might forbid. Classify files before any broad read, preview or content search. If a file’s status is unclear, use names and sizes only or ask the owner. Keep private values out of tool output as well as messages and saved evidence. A tool that displays the original line has already disclosed it. Use public documentation, safe source references and guarded committed filenames for an incidental notice when they establish the setting and its location. If a detail is unknown, say so.

Use `checkpoint.py tree --current` for the file inventory. It applies the bundled Git safeguards before reading the index. Never run direct `git status` or a Git diff against the working tree during inspection or baseline recording. Git can execute a configured clean filter when it compares a changed file, even with optional locks and fsmonitor disabled. During inspection, do not run builds, tests, installers, formatters, auto-fixing linters, project scripts, or any command that writes files or uses the network. Write nothing anywhere in the project.

For optional branch, commit and history evidence, load the bundled helpers with Python bytecode writing disabled (`-B`). First require `checkpoint.is_git_project(project)` to return true so the index guards are applied. Then run `nested.refuse_partial_clone(project, "the project's git repository")` to guard against lazy fetching on older Git versions. After those checks, use `gitrun.git(..., cwd=project)` for `symbolic-ref --quiet --short HEAD` and `rev-parse --verify HEAD`. Handle detached or unborn branches explicitly. For names of files in committed objects use `log --format= --name-only -z` with `--no-ext-diff --no-textconv --no-show-signature` to disable configured diff, text conversion and signature verification programs. Convert names to escaped public labels before display. Never print history contents, patches or diffs. Report “History contents were not read”. The helper removes redirecting, configuration and trace environment variables and disables hooks, fsmonitor, optional locks and lazy fetching. Never pass `status` or working-tree diffs to the helper. If a guard refuses, record that history was unavailable. See `references/recovery.md`, G11.

Files that hold secrets — `.env` and its variants, key and credential files, anything the project's own rules call secret — are read for their key names only, never their values. Never print raw secret-file lines or use a line substitution that leaves unrecognized lines untouched: comments and multiline values may contain secrets. A committed secret is reported by file, line and key name only; never show any part of its value.

Establish, with paths as evidence:

- the project type, stack and frameworks, and the layout conventions they impose; the runtime and deployment model;
- the entry points and how the application is composed;
- the current tree — `checkpoint.py tree --current` prints every file and writes nothing: files git ignores, nested repositories and the skill's own folder are marked where they sit, and a folder holding only ignored files (dependencies, build output) is one line with its count. Show the human this full tree, never a shortened one;
- where each responsibility lives: UI and frontend, backend, API, domain rules, services, persistence and data, configuration, tests, build and packaging;
- the main data and control flows — trace one or two real features end to end;
- how the project is built, tested and run, from its manifests and CI files, without running them;
- its size: source files, lines, the largest files, the most-imported modules and, with git history, which files change together;
- where the application reads and writes data — database files, upload and export folders — and the environment variables or settings that choose them: checks must be pointed away from all of it;
- **external contracts** that must keep working: entry points, public API or package exports, command names, routes and URLs, configuration and environment-variable names, data and database files, and paths used by CI, containers, deploy scripts or other projects;
- the project rules and decisions identified before reading ordinary files. Apply the Standard rows above.

Use the Inspection row for any part you cannot read.

## 2. DIAGNOSE (read-only)

Load [standard alignment](references/standard-alignment.md) and `references/engineering-standard.md`.
Use the bundled standard's applicable rules and project-type tree; C1–C16 are the evidence checklist
for deciding whether structural migration is justified. Record the standard version, selected tree,
and each finding with: an ID (F1, F2…), the criterion and applicable standard rule IDs, the evidence
(paths, line ranges or counts, import edges, duplicate locations — enough for someone else to re-check
it), the practical impact, and the severity (Material or Minor). Broader product, security or operations
work is reported separately, never silently added to the migration.

Apply the Diagnosis row. A framework convention, generated or vendored code, a small project being simple or a documented decision alone does not establish a finding. If a documented decision causes evidenced harm, show it and wait for the owner.

Apply [vibe's four-part verdict](references/engineering-standard.md#4-severity-and-the-verdict-rule).

- **No migration justified:** report `NO MIGRATION REQUIRED`, explain in plain language why the current structure fits this project (with its evidence), list every finding judged Minor with its one-line reason as optional notes, and say that the human may still ask for a migration: the verdict is evidence for their decision, not a refusal. Include this sentence in the report: “vibe prepares your folders. It does not check your code for mistakes or security problems.” If work was paused for this assessment, say whether the layout allows it now and why. Follow the Verdict row.
- **Migration justified:** continue straight to design. Nothing in the project changes until the plan is approved.

## 3. DESIGN TARGET ARCHITECTURE (read-only)

Load `references/migration-plan.md` and use the same standard version, layout map and selected
project-type tree as DIAGNOSE. Design the target for this project only:

- derive it from the responsibilities you found, the stack's conventions and the project's size;
- explain each proposed home using the shared layout's due-at trigger, or the accepted project
  rule that takes precedence; the example trees are guidance, never a scaffold to copy wholesale;
- give every folder in the target tree a one-line responsibility — if you cannot write one, the folder should not exist;
- trace every structural change to a finding ID;
- keep every external contract working;
- add no layer, abstraction, framework, dependency or empty folder that the findings do not require;
- for every abstraction you propose, however small, record its case as a row in Key decisions: the finding ID, the C16 reason it meets, the concrete evidence, and why the simpler alternative falls short;
- prefer moving and splitting existing code over rewriting it.

Produce the CURRENT TREE, the TARGET TREE and the reason for each major decision, including the simpler alternative you rejected. Then account for every file: one before → after row per file of the project — what happens to it, what it holds today and afterwards — including every file the migration never touches, and who owns each job (database access, settings, routes, UI, tests…) before and after. Together the rows must cover every file `checkpoint.py tree --current` counts (a folder row counts its files). Measure every file that can be counted. Use bundled §7 to decide which files need a review of their jobs, as described in `references/migration-plan.md`, section 4.

Use the generated first-page totals, file rows and folder table. They show measured lines before and estimated lines after. For every new file, show its source file and exact line ranges
from the current file, finding ID, and why the file exists. Mark the evidence `exact` when the ranges
were read from the current file. Use `not yet exact` only when the boundary cannot be known before
the split and say why in the row. Show this evidence before the owner approves. Preserve the
inspection limits on secrets and report any totals that could not be measured safely.

## 4. CREATE MIGRATION PLAN

Cut the migration into phases with the rules in `references/migration-plan.md`: one objective per phase, the application works at the end of every phase, moves are kept apart from logic edits, remnants are removed last, and the documentation phase ends every plan — it leaves a short record of the new structure and the reasons for it inside the project, in the form the project already uses, and the plan shows its exact text. Leave it out only when the human declines it ("no docs"). Each phase states its objective, finding IDs, exact changes (old path → new path; what is split into what), files in scope, expected tree afterwards, verification and risks.

Define the checks that prove the application still works — build, type check, tests and a smoke run of the real entry point — and what counts as a pass. If the project lacks the checks to prove its behavior is preserved, the first phase adds a safety net of characterization checks; that phase is part of the plan the human approves. When a result you rely on is old, or no check exercises what the plan changes the way it is really used, write a `VERIFICATION WARNING` (`references/migration-plan.md`, section 3) instead of calling it verified. Approving the plan does not accept an open warning unless the human's approval says so — ask. The human answers each open warning in one of two ways, and they are different: **add the check** — a plan revision that puts the covering check into the plan (new version, new fingerprint, approved again), after which the warning stays open until that check runs and passes; or **accept the gap** — recorded in the ledger in their words, and the behavior stays unverified.

Pass each project-declared private file and each file still awaiting classification as `--protect PUBLIC_PATH` when measuring. Preserve the generated measurement attribute on the HTML element when filling the plan. Prepare the explicit changes in public path labels, then supply the JSON array on stdin to `/usr/bin/python3 -IB <skill>/scripts/plan_trees.py --project <project>`. It returns the template with both full trees, project totals, folder totals and matching file rows with line counts. Fill the descriptions, source evidence and other narrative fields in memory as described in `references/migration-plan.md` §5. Supply its complete UTF-8 bytes on standard input to `/usr/bin/python3 -IB <skill>/scripts/planstate.py --project <project> plan`. Before writing any private record, the tools check the project’s Git index for the entire state folder. If an entry is already tracked, stop and ask the owner to decide how to handle its tracking or whether to use a clean copy. Never stage, untrack or rewrite history on the owner’s behalf. The state publisher holds the directory lock, checks owner, type, links and identity and creates the self-ignore file before publishing the plan. Use `append-ledger` on that command for every new ledger entry, and `map-data` for the approved map input. Never copy a template onto a project file, edit a record in place, or redirect the shell to a project destination. The state folder is the only place written before approval.

## 5. GENERATE PDF, then stop

```
/usr/bin/python3 -IB <skill>/scripts/render_pdf.py <project>/.vibe-to-engineering/Engineering-Migration-Plan.html <project>/.vibe-to-engineering/Engineering-Migration-Plan.pdf
```

Look at the result — open it or render its pages as images — and make sure the totals, file counts, evidence rows and CURRENT → MIGRATION → TARGET page are readable. If no browser is found (exit 3), show the saved HTML and tell the owner that this is the copy they are approving. An old PDF may still be on disk. Any other print failure stops presentation.

Keep the `Presentation receipt` printed by the renderer with the copy you showed. The renderer records that receipt, the HTML fingerprint and the PDF fingerprint (or HTML-only mode) in the ledger. Check the first page for the scope sentence and read its summary before sharing it. Record the plan version, engineering standard version,
source commit, selected tree guides and project-specific overrides too. They are part of the approved
plan; changing the standard or target later needs a plan revision, not an automatic upgrade.

Report where the project is now, the problem, the proposed folders and the work in each phase. If work was paused, name it and say whether it can proceed on the project as it stands today. Give the path to the PDF, or to the HTML when no browser was available. Open the approval request with “Approving this version lets me make your map.” For a project the human explicitly confirms is disposable and uses synthetic secrets, approval also covers the verified backup and Phase 1. End with:

```
AWAITING HUMAN APPROVAL
```

Give the owner a concrete next reply, for example `approve plan v1`. Explicit approval of the
currently presented version is enough; exact wording is not a password. A request for changes
revises the plan and returns to this gate. Silence, an unanswered question or an earlier general
"go" cannot approve a plan first presented afterwards.

Before section 6, require the human's explicit statement that this project is disposable.
Approving a plan is not that statement. Without it, record the approval, make the map as described
in [The migration map](#the-migration-map), report `PLAN ONLY`, and stop. Apply this gate when
resuming too. All backup, baseline checks, runner enrollment and migration work remain limited to
disposable projects with synthetic secrets.

## 6. CREATE + VERIFY BACKUP

Before backup, baseline checks or Phase 1, require the owner’s explicit confirmation of a disposable project with synthetic secrets. Record their words under this version’s approval with state `DISPOSABLE FIXTURE CONFIRMED`, or append a `DISPOSABLE FIXTURE CONFIRMED` event after that approval when confirmation comes later. For older approvals, quote the owner’s existing confirmation if available. Otherwise remain at `PLAN ONLY`. Run `/usr/bin/python3 -IB <skill>/scripts/planstate.py --project <project> check-approval` on entry and resume. A refusal stops execution: the active run, visible version and current plan fingerprint must match. Runner enrollment is a separate decision by the human. Load `references/recovery.md`.

Follow [The migration map](#the-migration-map) at plan approval before proceeding.

If the approved line ranges come from a file whose contents have changed, show which source, destination and phase are affected. Remeasure, present the revised plan and wait for approval before saving the baseline or starting the affected work.

Before step 1, the ledger holds an answer for every verification warning the plan presented: the covering check is in the approved plan version, or the owner accepted the gap. If one has no answer, create nothing: ask, and end with `AWAITING HUMAN APPROVAL`. A covering check that runs in step 3 and passes closes its warning; record that. One that fails is a failed check (step 5) and leaves its warning open.

On resume, first [reconcile any saved baseline or checked baseline](references/recovery.md#resume-a-published-checkpoint). Continue at the first unfinished step.

1. `checkpoint.py create 00-baseline`, then `checkpoint.py verify 00-baseline`. If either fails, stop: no migration without a verified recovery point. `create` refuses, for example, while a folder cannot be read or a nested repository holds uncommitted work; report what it names — resolving it is the human's decision.
2. Record the time and checkpoint name in the ledger. If the project uses Git, record its branch and commit using the guarded committed-object reads in INSPECT. Record the number of uncommitted changes only if it is independently established without Git reading working-tree content. Otherwise write `uncommitted-change count: not safely established`. The verified checkpoint preserves the covered files, including covered uncommitted work.
3. Run the plan's checks once through `evidence.py` as described in [Running a check batch](#running-a-check-batch). The wrapper saves masked output in `.vibe-to-engineering/evidence/00-baseline/`. Record the results with numbers (tests found, passed, failed, skipped).
4. If running the checks changed project files (`checkpoint.py diff 00-baseline`, ignored files it reports `changed` included), record which files and create `00-baseline-checked`. Files the checks rewrite by themselves are not unplanned changes in later phases.
5. Stop if any check failed. Also stop if the checks cannot prove the application works, unless the plan begins with a safety-net phase that adds exactly that proof. When you stop, report the baseline, ask whether to continue with "no new failures" as the bar or to fix it separately first, and end with `AWAITING HUMAN APPROVAL`. If the human approves continuing, record in the ledger every check that fails at the baseline, with its numbers: these are the approved baseline failures, and they stay visible to the end (sections 7 and 9).
   When a failing check is the covering check of a verification warning, the stop report names that warning beside it and says that continuing leaves the behavior both unverified and failing today. Continuing then needs the human's words on the warning as well. With them, the check is an approved baseline failure and its warning is accepted, recorded as `ACCEPTED BY OWNER — covering check fails at the baseline`: the phase that changes that behavior may start. Without them the warning stays open and blocks that phase — ask. Report what the owner actually decided. While the warning is open, every report shows the check's real `FAIL` with its numbers and `Verification Warning: OPEN`. Only after the owner's explicit acceptance do reports show `Verification Warning: ACCEPTED BY OWNER`, and only then does the final outcome carry a `Not verified` line for it, beside the check's `Still failing` line. Write `FAIL — no new failures` only for a later run that matches the approved baseline failure; the baseline run itself is `FAIL`. Only a later fresh pass of that check closes the warning.
6. If everything passed, start Phase 1 — the plan approval covers it.

## 7. PHASE n — one per approval

On entry or resume, run section 6’s `check-approval` before changing files. Before starting, confirm all of these; if one fails, stop and report:

- the human explicitly confirmed this project is disposable and it uses synthetic secrets;
- the plan's fingerprint equals the approved one (otherwise the plan changed and needs approval again);
- the bundled standard version and source commit still match the plan (otherwise stop and propose
  a revision; never silently substitute a newer installed standard);
- the project equals the last checkpoint — `checkpoint.py diff <last>` reports no changes (otherwise someone changed it while you waited: show the changes and ask);
- no open `VERIFICATION WARNING` names behavior this phase changes (otherwise ask: close it with the check, or accept the gap — `references/migration-plan.md`, section 3);
- the human approved this phase (for Phase 1: the plan approval).

The comparison with the last checkpoint above is for a phase about to start. When the ledger already says `PHASE n STARTED`, [reconcile the phase checkpoint](references/recovery.md#resume-a-published-checkpoint) first. Never start the same work again because its completion entry is missing.

Add `PHASE n STARTED` to the ledger, then:

1. State the phase's scope in a few lines.
2. Make only this phase's planned changes, then update every reference to what it moved or renamed: imports, paths in configuration, scripts, build files, CI, documentation.
3. Run the plan's checks through `evidence.py` (into `evidence/NN-phase-n/`) using [Running a check batch](#running-a-check-batch) and compare them with the baseline: everything that passed then passes now, the number of tests is not lower, and the smoke run behaves the same. A check that still fails under an approved "no new failures" bar is reported as `FAIL — no new failures (<numbers>; the same failures as the approved baseline)`, never as PASS.
4. Architecture check: `checkpoint.py diff <last>` shows exactly the phase's planned changes and their reference updates — nothing else — it reports no ignored file or nested repository `gone` and no ignored file `changed` or `unknown` (apart from files the checks rewrite, recorded at the baseline), and no unintended live reference to an old path remains in project source, configuration or maintained documentation. Exclude migration records, checkpoint contents, git history, generated output and explicitly approved permanent compatibility paths from this reference check. A changed ignored file is a break like a gone one: no checkpoint can bring back what it held — and an `unknown` one (a checkpoint from an older tool that cannot vouch for its contents) is treated the same, because nothing says it kept them.
5. Record in the ledger what changed (with the diff summary), every check with its numbers, and where the evidence is.
6. `checkpoint.py create NN-phase-n`, then `checkpoint.py verify NN-phase-n`.
7. Report and stop:

```
PHASE n COMPLETE
Build: PASS
Tests: PASS (212 passed, 0 failed; baseline 212)
Architecture Check: PASS
Recovery Checkpoint: CREATED (02-phase-2)
NEXT: Phase n+1 — <title>
AWAITING HUMAN APPROVAL
```

While any verification warning is open or accepted, add one line for each, above `Recovery Checkpoint`: `Verification Warning: OPEN — <what is not covered>` or `Verification Warning: ACCEPTED BY OWNER — <what is not covered>`. Passing checks never remove such a line; only a fresh run of the check that covers the behavior does. A warning first seen in this phase is OPEN.

After the last phase, write `NEXT: Final review`. Follow the block with a few plain-language lines: what changed and what stayed the same.

Follow [The migration map](#the-migration-map) to refresh it as the ledger changes.

**The only fix allowed inside a phase:** while doing steps 2 and 3, you may use the build, type checker and tests to find references you missed, and fix exactly those — the error names a path or name this phase changed, and the fix points it at the new one. Anything else is a break.

## 8. When something breaks

A break is: a failure that is not a missed reference to this phase's own change; a failure you cannot explain; a fix that would change behavior, touch a file outside the phase's scope, alter a test's expectations, skip or delete a test, loosen a check, or need a restore; the same check still failing after two rounds of reference fixes; or a phase found half-done when resuming.

1. Stop changing the project.
2. Choose an unused failed-state label with the current run prefix, phase and attempt number (for example `r2-failed-02-phase-2-attempt-1`); increment the attempt for every new break, including a failed CORRECT. `checkpoint.py list` confirms it is unused. `checkpoint.py create <failed-label>` — keep the failed state and record its actual label in the ledger.
   When an approved CORRECT fails, append `CORRECT failed: <failed-label>` to its failure entry. For the current run and phase, count each distinct attempt once from the ledger. In older entries, match each CORRECT approval with its failed result. If the count is unclear, report it as unknown, name the missing evidence and wait before offering CORRECT. The initial phase failure does not count. Only an approved plan revision changing this phase's approach resets the count: append `Corrections reset: phase <n> — v<version> — <changed approach>` under that approval and count subsequent failures. A new reason, a restore or a RETRY MIGRATION of the same phase keeps the count.
3. `checkpoint.py diff <last-good> <failed-label>` — everything that changed since the last known-good checkpoint; use that same actual label in every report and investigation command.
4. Find the root cause: read the failure output and tie it to specific changes in the diff. If a child check failed and the batch reached its end normally, re-run the failing check once to investigate repeatability. A stopped batch goes straight to its [report](#running-a-check-batch). Test ideas in a scratch copy (`checkpoint.py extract <label> <empty folder outside the project>`), never by undoing things in the project.
5. Report and stop:

```
PHASE n FAILED
Failing check: <command>
Observed failure: <exact excerpt; full output in evidence/…>
Changes since last good checkpoint (<label>): <list>
Root cause: <cause> | NOT ESTABLISHED — <what was ruled out>
Corrections failed: n of 2
Proposed action: <recommend one available action and name the checkpoint for RESTORE>
AWAITING HUMAN APPROVAL
```

   Open and accepted verification warnings appear in this block too, one `Verification Warning:` line each, above `Proposed action`. A failure neither closes nor accepts a warning.

   Show the ledger count. Below two failures, a supported in-scope CORRECT, RESTORE or STOP may be proposed. Once two have failed, do not offer or start another CORRECT. Recommend STOP or RESTORE of the named last-good checkpoint and wait for the human's decision.

6. Do exactly the available transition the human chose (Human gates → Stop, restore, correct, retry) and record it in the ledger. After a CORRECT, repeat the phase verification using [Running a check batch](#running-a-check-batch). The architecture check counts the approved correction as planned. A RESTORE never completes the phase, and nothing moves on after it without a RETRY MIGRATION approval.

**Restoring is never automatic.** `checkpoint.py restore <label>` only shows what it would change. Run it with `--apply` only after the human approves that restore. Before it changes anything, it saves the current state as a new checkpoint and proves that this checkpoint and `<label>` both come back byte for byte; it refuses, changing nothing, when either does not, or when the restore would overwrite or remove something no checkpoint holds (files git ignores, nested repositories, a folder holding them). Report a refusal as it is and stop. After a restore, run `checkpoint.py diff <label>` and the plan's checks under [Running a check batch](#running-a-check-batch), then choose the matching form and stop:

```
RESTORED <label>
Restore: VERIFIED — checkpoint.py diff <label> reports no changes
Pre-restore checkpoint: <actual saved label, or none created when no covered files needed rewriting>
Limit: the comparison covers local file states; it does not prove the absence of reads, remote writes or temporary changes
Checks: <results, compared with those recorded for <label>>
Phase n: NOT COMPLETE — its changes were undone
AWAITING HUMAN APPROVAL
```

Verification warnings that are still open or accepted appear in this block too, one `Verification Warning:` line each, above `Phase n: NOT COMPLETE`. A restore neither closes nor accepts a warning, and listing one is not an approval to retry.

Use the preceding form only when both `restore --apply` and the independent `diff` exit 0 and the required checks support the result. If either exits 3, use the following form even when no covered file needed rewriting. Use the actual paths and classifications from the comparison. Keep each open or accepted verification warning in this report. If the tool reports an operational failure after rewriting, report the incomplete operation and its recovery checkpoint separately.

```
RESTORED <label>
Restore: EXCEPTIONS REMAIN
Covered files: <what the independent diff found>
Differences: <each changed or missing ignored file or nested repository, or none reported>
Unknown: <each item whose earlier contents cannot be compared, or none reported>
Pre-restore checkpoint: <actual saved label, or none created>
Limit: the comparison covers local file states; it does not prove the absence of reads, remote writes or temporary changes
Checks: <actual results and any outstanding checks>
Phase n: NOT COMPLETE
AWAITING HUMAN APPROVAL
```

## 9. FINAL REVIEW

After the human approves it, use [Running a check batch](#running-a-check-batch) for the review's checks:

1. **Identify the reviewer.** When a separate agent is available, give it only the approved plan and the project. It reads, runs the checks and makes the comparison below. If the builder is the only agent available, redo INSPECT from scratch before reading your own phase notes. Record who built the migration and who actually performed the review.

   Include this sentence in every final report: “vibe prepares your folders. It does not check your code for mistakes or security problems.”

   Include the applicable line with every final report, including a blocked review. Replace the names and checks with the actual record.

   | Who performed the review | Line to include |
   |---|---|
   | A separate reviewer | `Review: INDEPENDENT — built by <builder>; reviewed by <reviewer>; checked: <actual checks>` |
   | The builder alone | `Review: BUILDER SELF-CHECK — built and checked by <builder>; independent review pending; checked: <actual checks>` |

2. Compare the APPROVED TARGET TREE with the ACTUAL FINAL TREE (`checkpoint.py tree --current`), marked lines included — an ignored file or nested repository that moved or disappeared is a difference too. Every difference must be covered by an approved plan revision; anything else is a finding.
3. Verify: responsibility boundaries and dependency direction as designed; no dependency added or removed unless planned (compare the manifests and lockfiles with `00-baseline`); the build; the tests (none fewer than at the baseline, no new failures); the smoke run behaves as at the baseline; every ignored file and nested repository of `00-baseline` still there and unchanged, apart from files the checks rewrite (`checkpoint.py diff 00-baseline` reports none `gone` or `changed`); no migration remnants (unintended live references to old paths, temporary shims not meant to stay, empty folders, backup or scratch files, migration notes left in code); documentation that describes the structure matches it — above all the record the documentation phase wrote: every folder and file it names exists and holds what it says, and a mismatch is a finding. If the human declined the record, say that the project holds none.
4. Review the final folder structure: reload [standard alignment](references/standard-alignment.md)
   and `references/engineering-standard.md`, using the approved plan's standard version, tree and
   overrides. Check the same applicable placement and boundary rules used to design the target. Confirm each file-size review decision against the finished files and their actual jobs.
   A Material structural finding that the migration left or introduced blocks completion. Report
   unrelated unmet standard duties separately; do not expand the approved migration to implement them.
5. Blocking findings: report them and propose a corrective phase as a plan revision — new version, new PDF, new fingerprint (`references/migration-plan.md`, section 6) — and end with `AWAITING HUMAN APPROVAL`.
6. Verification warnings come before the final checkpoint. If one is open, create no checkpoint: report it, ask the human to authorize its covering check or to accept the gap, and end with `AWAITING HUMAN APPROVAL`. On resume, continue at this step: run an authorized check that already exists through `evidence.py` — a pass closes the warning, a failure is a blocking finding (step 5) — or record the acceptance in the ledger. A check that must first be written is a corrective phase (step 5). That approval authorizes this one answer, nothing else.
7. No blocking finding and no open warning: `checkpoint.py create NN-final` and `checkpoint.py verify NN-final` — once, after every warning is closed or accepted. If a session was interrupted after the checkpoint and before the outcome was recorded, `checkpoint.py list` shows `NN-final`: never create it again; verify it, confirm `checkpoint.py diff NN-final` reports no changes, and go on. Then report exactly one outcome and record it in the ledger:

```
VIBE-TO-ENGINEERING — ALL GREEN
```

only when every check the plan requires ran in this review and passed — no check fails, whatever was approved at the baseline. Otherwise, when the migration is complete but checks approved as failing at the baseline still fail:

```
VIBE-TO-ENGINEERING — COMPLETE WITH APPROVED BASELINE FAILURES
Still failing (approved at the baseline): <check> — <numbers now> (baseline: <numbers>)
```

with one `Still failing` line per such check. Never shorten it to ALL GREEN, and never present those checks as passing.

ALL GREEN also needs every verification warning closed by a fresh run of its check. An open warning gets no outcome and no final checkpoint (step 6). When the human accepted a gap and every required check passed, the outcome is:

```
VIBE-TO-ENGINEERING — COMPLETE WITH ACCEPTED VERIFICATION GAPS
Not verified (accepted by the owner): <behavior> — <the check that would close it>
```

with one `Not verified` line per accepted warning. When approved baseline failures remain as well, both exceptions are reported, under the baseline-failures heading:

```
VIBE-TO-ENGINEERING — COMPLETE WITH APPROVED BASELINE FAILURES
Still failing (approved at the baseline): <check> — <numbers now> (baseline: <numbers>)
Not verified (accepted by the owner): <behavior> — <the check that would close it>
```

Never leave out either kind of line. An accepted gap is never ALL GREEN, however many checks pass.

Follow the outcome with the before and after trees (every file, as `tree` prints them), the plan's two tables — every file before → after, and who owns each job — as they actually came out, so the human can compare them with the approved plan line by line, the checks compared with the baseline, and the checkpoint list. Tell the human where the project's own record of its structure is (or that they declined one), that `.vibe-to-engineering/` holds the plan, ledger, evidence and checkpoints, and that keeping or deleting it is their decision — the record in the project stays either way. Wherever you report a checkpoint or fingerprint comparison as evidence that data is safe, add the limit sentence: the comparison covers local file states and does not prove the absence of reads, remote writes or temporary changes. No commits were made unless they asked for them.

For every completion, [hand the work back](references/migration-plan.md#hand-the-work-back).

In the final outcome entry, record `Baseline checkpoint: <actual label>` and `Final checkpoint: <actual label>` on separate lines, keeping the run prefix and all exception details. Then run `/usr/bin/python3 -IB <skill>/scripts/migration_evidence.py --project <project>` with the same private name map if supplied. The evidence page compares the stored baseline and verified final checkpoint. Its on-disk check requires the final checkpoint’s file identities and metadata to match, so even a timestamp-only change can prevent publication. Older baselines work; final checkpoints made before this evidence mechanism lack that proof. On a print failure, share the evidence HTML and the reported `Evidence page: NOT CREATED — <reason>`. Keep the recorded outcome and approved plan intact.

## Always

- **Behavior:** preserve the product's intended behavior. No new features, no bug fixes (write down bugs you notice for the human), no dependency changes (adding, removing or upgrading), no formatting sweeps, no renames for taste.
- **Scope:** only planned changes. Files git ignores, secrets, databases, user data and nested repositories (folders with their own git, which checkpoints do not save) are never moved, edited or deleted — so move files by name, never with wildcards or whole-folder moves that could carry them along. External contracts keep working.
- **The skill's own folder:** no phase moves, edits or deletes the plan, ledger, evidence, approved map copies or checkpoints in `.vibe-to-engineering/`. A safety net may add checks in `checks/`. The map protocol may write its map input, run-specific approved copy, HTML, PDF and pending pair as described below.
- **Checks stay local:** a check never installs or updates dependencies, deploys, publishes, migrates a database or sends anything anywhere. If running a check changes a dependency manifest or lockfile, stop and ask: that is a dependency change.
- **Checks use throwaway data:** a check never reads or writes the owner's data. The plan names, for each check, the data it uses and how it is redirected (an environment variable pointing at a temporary file, a temporary copy, a test fixture); a check that cannot be redirected is not run — the human decides. A check that starts a server takes a free port and proves the answers come from the process it started (`references/migration-plan.md`, section 3).
- **Git:** never push. Never commit, branch, reset, clean, stash or rewrite history in the project's repository unless the human asks; if they ask for commits, commit one completed phase at a time.
- **Tests:** never edit expected values or snapshots, skip, delete or silence tests, or loosen type, lint or build settings to reach green.
- **Deletions:** only files the plan names, and only when a checkpoint holds them.
- **Evidence:** every PASS rests on a command and its numbers, run on the project as it is now; a result that is old or does not reach what changed is a `VERIFICATION WARNING`, never a PASS; every claim can be checked in the ledger or in `evidence/`.
- **Secrets:** no secret value goes into the plan, the PDF, the ledger, `evidence/` or your own messages. Every check runs through `evidence.py`, which prints and saves its output with secret values masked; secret files are read for their key names only.
- **Plan changes:** when reality contradicts the plan — a framework constraint, a hidden dependency, a contract the plan missed — stop and propose a revised plan (new version, new PDF, new fingerprint). Never deviate silently. Record the human's own instructions given during the migration in the ledger; a change to the target needs a revised plan.
- **No network and no installs** for this skill's own work.

## The migration map

Match `plan_version` to the visible `Plan version <version>` label. The canonical render writes `Plan fingerprint: <hash>` using the same Git object identity as `git hash-object --no-filters`. A historical unmarked plan must already have a matching approval and fingerprint before this version can reprint or resume it. A new plan must keep the current template marker and its cover.

When the owner approves, pass the receipt you kept from the presentation to `planstate.py --project <project> append-ledger --presentation <receipt>`. Before approval, a re-save, another presentation, a failed reprint or a changed PDF makes the old receipt unusable. Show a fresh presentation and ask again. During an approved migration, print extra copies under a different PDF name. If you re-save the approved plan or its PDF changes, publish and present the next plan version before recording a new approval. Supply `## <UTC time> — PLAN APPROVED v<version> — <state>`
and quote the human's approval under it. Use `PLAN ONLY` as the state when the disposable-project
gate is unmet. Record this approval once for the version. Write `migration-map.json` from the approved
plan and apply section 4's state-path checks before writing. Use these fields:

- `schema` is `1`, `plan_version` is the approved version as a string, `plan_fingerprint` is the
  `/usr/bin/git hash-object --no-filters` of the plan HTML, and `project` is the project name.
  Use only ASCII letters, digits, periods, underscores and hyphens in the plan version.
- `sources` lists old files with `path`, measured `lines`, and `parts` with a unique `id`, `label`,
  `from` and `to`. Inclusive part ranges cover the entire source in order without overlap or gaps.
  Every part connects to a mapped file. Each source path must appear in a path cell in the plan.
  Check the ordinary source files behind the approved ranges before saving the baseline and before starting each phase. Keep the approved measurements for work that has already started.
- `phases` lists every approved phase in order with its `number`, `title` and `files`. Match the
  plan's `Phase N — title` headings. Each mapped file has a project-relative `path` matching a path
  cell in the plan, estimated `lines_low` and `lines_high`, and a `from` list of objects with a
  `part` ID and an `exact` boolean. Every mapped file needs a row in the plan's
  **Why each new file exists** table (`id="new-files"`), including a file that keeps its path
  but receives code. Include every path in that table exactly once on the map. Begin its visible Reason cell with
  `Phase <number> / <low>–<high> lines` (one count for an exact estimate on the current form), then a line break and the reason. The renderer checks
  both bounds and the owning phase against this approved row. Write exactly
  `exact` in the evidence cell when all
  links for the file are exact. When any link is provisional, write `not yet exact: <reason>`
  with a nonempty reason. For a file created from scratch, put exactly `none` in the old-lines
  cell, use `exact` for evidence, and leave `from` empty. Every new file with old lines needs
  at least one source link.
  Use `<source path>: <range>[, <range>][; <source path>: <range>[, <range>]]` in its old-lines
  cell. Each range is `<from>-<to>` or `part of <from>-<to>`, with a hyphen or en dash between
  the bounds. Use listed sources and stay within their line counts. With `exact` evidence, use
  plain ranges that equal the linked parts for each source after merging overlapping or adjacent
  ranges. With `not yet exact` evidence, each exact link must fit inside a plain range and each
  inexact link must overlap a `part of` range from the same source. Every named range must overlap
  a linked part from its source.

Run `/usr/bin/python3 -IB <skill>/scripts/render_map.py --project <project>` and show `Migration-Map.pdf`.
It is separate from the plan PDF and has an HTML copy, `Migration-Map.html`. Then continue only
as the disposable-project gate allows. Keep the input tied to this approval until another
plan version is approved. The renderer saves each approved map once as
`approved-map-v<version>.json` in the first run, then `approved-map-r<run>-v<version>.json` in
each subsequent run. A refresh requires the latest approval in the ledger. A legacy plan
whose rows omit phase allocations can refresh its matching archived map with a visible
unverified label. If it has no matching archive, present a revised plan for approval.
During an interrupted refresh, `Migration-Map.pending.zip` contains both formats from one
complete render. The next refresh repairs the public PDF before printing again, using the
PDF digest in the published HTML. A mismatched recovery PDF is refused. The digest checks
that the files belong together; it cannot authenticate state rewritten by someone able to
replace both the published HTML and the pending archive. When a
revision includes a completed phase, carry forward its number, title and file paths from
the map version in effect when it completed.

Refresh the map after appending `PHASE n STARTED`, after each `PHASE n COMPLETE` or `PHASE n FAILED`
report, and after recording `RESTORED <label>`, `MIGRATION STOPPED` or the final outcome. Use those events
in the ledger's heading format below. The ledger governs every state. The map never counts as approval or adds work.
For a display-only failure, report `Map: NOT UPDATED — <reason>` and continue to the protocol's own gate. A disagreement about the active approval, version or fingerprint stops backup, baseline checks and migration until resolved. Use section 6’s independent `check-approval` even when the display is unavailable.

## Files written in the project

```
<project>/.vibe-to-engineering/          self-ignoring private state; publication refuses indexed state
├── .gitignore                           the single line: *
├── Engineering-Migration-Plan.html      the plan: its one source of truth
├── Engineering-Migration-Plan.pdf       what the human reads and approves
├── ledger.md                            append-only record: approvals (quoted), baseline, phases, failures, restores
├── migration-map.json                   sources and phases from the approved plan
├── approved-map-v<version>.json          first run’s write-once map data; later runs use approved-map-r<run>-v<version>.json
├── Migration-Map.html                    the ledger-backed map
├── Migration-Map.pdf                     the map the human reads
├── Migration-Evidence.html              measured final tree, folder counts and recorded outcome
├── Migration-Evidence.pdf               printable copy of that evidence
├── .verified-final                      receipt for the verified final checkpoint
├── evidence/                            check output (secret values masked), trees and diffs, one folder per step
└── checkpoints.git/                     the recovery store (a separate git store; the project's own repository is only read)
```

Ledger entries are appended, never edited. Each starts with a heading `## <UTC time> — <EVENT> — <state it leaves>`, for example `## 2026-09-23 14:30 UTC — PHASE 2 COMPLETE — AWAITING HUMAN APPROVAL`, so the last heading always says where the migration stands.

## The checkpoint tool

`<skill>/scripts/checkpoint.py` implements the recovery contract in `references/recovery.md` with Python 3.8+ (standard library only) and git. Always pass `--project <project>`.

| Command | What it does |
|---|---|
| `create <label>` | save the project's current files as a checkpoint; a label can never be reused |
| `verify <label>` | prove the checkpoint restores byte for byte |
| `list` | list the checkpoints |
| `diff <from> [<to>]` | changes between two checkpoints, or from a checkpoint to the current files, plus any ignored file or nested repository that disappeared and any ignored file whose contents changed — or, against a checkpoint from an older tool that recorded nothing usable about them, cannot be compared (`unknown`); `--patch` shows the lines |
| `tree [<label>]`, `tree --current` | a tree of every file of a checkpoint or of the current files — ignored files, nested repositories and the skill's own folder marked where they sit; `--current` writes nothing; `--saved-only` shows only what checkpoints save |
| `extract <label> <folder>` | copy a checkpoint into an empty folder outside the project, for investigation |
| `restore <label> [--apply]` | show a restore; with `--apply` and the human's approval, do it |

If Python 3 or git is unavailable, stop before changing anything and tell the human what is missing. Never improvise a backup.

Every check runs through `<skill>/scripts/evidence.py`, never on its own — launched with the system Python in isolated mode:

```
/usr/bin/python3 -I <skill>/scripts/evidence.py --project <project> --out <project>/.vibe-to-engineering/evidence/<step>/<check>.txt [--with-path /abs/dir]… [--env NAME=VALUE]… -- <command> [<argument>…]
```

The `-I` invocation is hardening only (defense in depth); the guarantee below never depends on it. The guarantee begins at the launched check's constructed environment, and covers only what happens under it: the check's environment is built, never inherited — `PATH` is the system folders plus each `--with-path` folder (validated absolute, existing, real directories; the evidence header records exactly the validated entries the child received), `HOME` and `TMPDIR` are one fresh private folder per run, the locale and timezone are fixed, and only names `--env` declares are added (`NAME=VALUE`, a shell's name, never a name the constructed environment or the prohibited configuration channels hold, never given twice; declared values are never written anywhere). Under that environment, recognized secret files are masked and the run refuses before execution whenever a recognized `.env` file falls outside the literal boundary (`references/env-boundary.md`) or another secret file cannot be read completely. Outside the guarantee: the wrapper's own startup before the check is launched, anything the check does after launch (no sandbox is claimed), loaders and readers the tool does not support, and files it does not recognize that a check or loader picks on its own.

**Retained scratch (A3).** Each check and enrollment probe keeps its run-owned scratch root outside the
project, created with mode 0700. Automatic deletion is disabled on success, refusal and failure. The
allocation path and a sensitive-output notice appear in governed diagnostics and, when produced, check
evidence. Record that reported path with the check in the ledger, preserving any masking; also record a
refused attempt's allocated path when present. Scratch may contain unmasked files the check wrote or an
enrolled runner copy. Listing is allowed; deletion remains the human's act. Final validation checks the
root's identity and private mode without deleting data or changing a replacement object. A moved,
replaced or non-private root after execution is an integrity failure (wrapper 3), with the child outcome
preserved. A path in the record is the allocation location, not proof the check left the root there.

It runs the command in the project folder — `--env` points it at throwaway data — then prints and saves its output with secret values masked. Its exit status is the wrapper's own, never the check's: **0** the check ran and its evidence was saved, **1** the wrapper itself failed (the validated launch would not start, or the evidence could not be written), **2** a pre-launch refusal — the check never ran and this attempt produced no evidence, **3** an integrity failure found after the run — the check DID run. The check's own result is recorded with the run as data — `the check exited N`, or `terminated by signal N (NAME)` — and **wrapper status 0 never means the check passed**: judge a required check by its recorded outcome and its numbers, never by the wrapper's 0. Capture the final stderr result line too: `emission.read_result` recovers the wrapper, launch, evidence-save and child facts even when a protected value masks an outcome word or digit. A missing/invalid record is unverified; a passing check needs a matching wrapper 0 and child exit 0. See `references/emission-boundary.md` for the representation and caller contract.

**A check runs only under a supported runner** (NEW-5, D6): the registry of record is `references/supported-checks.md` — the system Python (`python3`), a POSIX shell (`sh`) and Node (`node`, within the documented version bounds), each revalidated under the constructed environment. A supported runner must also be **enrolled for this user** (A2): enrollment lives at `~/.vibe-to-engineering/runners.json` and is a deliberate human act — `/usr/bin/python3 -IB <skill>/scripts/evidence.py --enroll-runner <runner>` shows the resolved executable's path and SHA-256 and runs one disclosed probe only after explicit approval; a routine run validates the hash and launches exactly the enrolled bytes, never re-resolving the name. An unenrolled, moved or changed runner is refused before anything runs, and the remedy is manual re-enrollment — never automatic. **You never supply the approval word yourself** — not typed, not piped, not through stdin by any means. The human runs the enrollment command and types the approval word themselves; you record their words in the ledger. Approval of the plan or of anything else never covers enrollment. A check under any other runner — a bare project command like `npm test`, `./run.sh` or `make` — is refused before it starts: it was never revalidated, and an unvalidated check is unsupported. Name the runner explicitly instead (`python3 -m pytest …`, `sh <project>/scripts/test.sh …`, `node …`) and redirect through `--env` / `--with-path`. A runner that fails revalidation is quarantined out of the set until it passes the same gate again; quarantining one runner never weakens the boundary.

It reads each secret file (`.env` and its variants, key, credential and certificate files — read for masking, never shown) whole, with the reader its name calls for — `.env`, JSON, YAML, TOML, INI, Java `.properties`, a key file — and masks every value in every form it may be printed: as written, as each standard reader of the format decodes it (PyYAML, tomllib, configparser, Java; a `.env` value is the one decode every claimed reader agrees on), line by line, and each part a program may print alone — a word, a list's member, a URL's password or query value, a `NAME=VALUE` inside it. A file in any other format (a document, source code) is masked line by line and by its `NAME=VALUE` pairs, as written, not decoded. It also masks anything shaped like a private key, an access token or a password, and anything printed after a name that says secret; every match is found in the output as printed before any is replaced, so masking one value never hides another. A mask is labelled with the value's name — never with secret text, and never carrying a declared `--env` value either: a label whose name holds one falls back to a value-free marker, and every complete diagnostic, usage/help text, parser error and summary the wrapper writes is redacted against the declared values and any recognized-file secret values already classified (with their existing short/numeric whole-word rule). Final assembly checks mask boundaries and newlines too. Declared values are collected from the raw arguments using the parser's own option table, including unique abbreviations and missing-operand errors, before any of them is parsed or validated — so even an early refusal can never expose a value supplied in a later argument, not even inside another argument's name. Left readable, and named in the summary line: a number or a yes/no word under a name that does not say secret (`PORT=8000`, `DEBUG=true`) — a setting, not a secret; a list's member or a line with no name is never one. The scan reads a link with a secret-file name that points to a regular file. It never descends through folder links. It refuses unlistable folders and folder links with secret-file names. Each other link identified as a folder during the walk must still resolve to a real folder visited in that walk when rechecked. For links listed with files, the scan continues past a missing target (`ENOENT`) or a link loop (`ELOOP`) only for an ordinary name. Either error for a secret-file name stops the check before launch because its values cannot be read and masked. Any other lookup error stops the check with the reason the link could not be checked. It also refuses a secret file that is not text it can read (binary, or an encoding without a byte order mark), holds something its reader does not understand (a quote never closed), or holds a value only the program that reads it can make out — a YAML tag that decodes it to bytes, however the tag is written; a `.env` file outside the literal boundary (`references/env-boundary.md`): anything but blank lines, `#` comments and literal `[export ]NAME=VALUE` assignments — a reference, expansion or interpolation anywhere in a value (`$` or a backtick, inside quotes too), an unquoted byte outside the probed set (braces included), a duplicate name, spaces around `=`, a quote never closed or a line break inside one, whitespace inside an unquoted value or at a quoted value's edge, a Unicode control character but a literal tab inside quotes, consecutive backslashes inside single quotes, a carriage return, a byte order mark, a bare line — because every claimed reader must read admitted bytes literally, or the file refuses; or a `.env.vault` file — its values are encrypted, and the key that would read them (`DOTENV_KEY`) can never enter a check's environment: its values could not be masked. A `.env` file inside the boundary has the single decode every claimed reader agrees on, plus npm dotenv 15.0.0's quoted-empty forms, and no reading of it depends on the environment; a declared `--env` value is masked wherever the check prints it, under its declared name. It writes only inside `.vibe-to-engineering/evidence/`.

Runner path pinning requires a protected, root-owned chain through **every ancestor**, checked again after
enrollment approval and on each run; a read-only file and immediate folder are insufficient. Otherwise the
runner must work from a private copy whose hash matches the approved bytes, or enrollment refuses. An old
path entry that no longer qualifies requires manual re-enrollment. See `references/supported-checks.md` for
the exact rule and the macOS Command Line Tools/Xcode distinction. Malformed registry encoding or schema
refuses with exit 2 before the check, without rewriting the registry.

### Running a check batch

Submit one check at a time. Before submitting the next, pass the captured stderr text to `emission.read_result(stderr)` and match its wrapper field to the actual wrapper exit status. On wrapper 1, 2 or 3, or a missing, invalid or mismatched record, submit no further checks. Report the available facts for this check. Record each remaining check as `NOT RUN` in the ledger and report it as `N/A — NOT RUN: <reason the batch stopped>`. This ends the batch at the gate. `NOT RUN` never counts as a pass. At baseline, a valid matching wrapper 0 with a nonzero child exit or signal is a check that ran and failed. Record its failure and run the remaining baseline checks.

## References

| File | Load when |
|---|---|
| [references/standard-alignment.md](references/standard-alignment.md) | DIAGNOSE, DESIGN TARGET ARCHITECTURE, FINAL REVIEW: pinned shared rules, layout map, project-tree selection and migration scope |
| `references/engineering-standard.md` | DIAGNOSE, checking your own target design, FINAL REVIEW |
| `references/migration-plan.md` | DESIGN TARGET ARCHITECTURE, CREATE MIGRATION PLAN, GENERATE PDF, plan revisions |
| `references/recovery.md` | CREATE + VERIFY BACKUP, every phase, any break or restore |
| `references/supported-checks.md` | naming a plan's checks, or when a check is refused as unsupported |
| `references/env-boundary.md` | the literal `.env` boundary: what evidence.py admits, what it refuses, and the proof |
