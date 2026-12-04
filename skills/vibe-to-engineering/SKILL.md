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

Read the project’s privacy instructions first. After the names question, identify instruction files by name. Start with the public instructions. If an instruction file may itself be private, ask the owner for the applicable rules before opening it. Read the applicable README, agent instructions and local rules separately from ordinary files, including rules for each folder you enter. Resolve any privacy directions they refer to before opening other files. Never batch a rules read with a content read it might forbid. Classify files before any broad read, preview or content search. If a file’s status is unclear, use names and sizes only or ask the owner. Keep private values out of tool output as well as messages and saved evidence. A tool that displays the original line has already disclosed it. Use public documentation, safe source references and guarded committed filenames for an incidental notice when they establish the setting and its location. If a detail is unknown, say so.

Apply these rules before opening a ledger on resume, too. Once you have classified it as safe to read:

2. **Resume if a migration exists.** If `<project>/.vibe-to-engineering/ledger.md` exists, read it. Its last entry says where the migration stands: tell the human in one line and continue from exactly there. Never redo a completed phase; never skip a gate. If a baseline or phase checkpoint may have been saved before its ledger entry, [reconcile the saved checkpoint](references/recovery.md#resume-a-published-checkpoint) after the approval checks below. If a started phase is actually incomplete, follow section 8. If the last entry is a completion (ALL GREEN, COMPLETE WITH APPROVED BASELINE FAILURES, or COMPLETE WITH ACCEPTED VERIFICATION GAPS) or MIGRATION STOPPED, that migration is over: say so, and begin again at INSPECT only if the human asks. A new migration keeps the same ledger and store, and gives its checkpoints a run prefix (`r2-00-baseline`), because labels are never reused.
3. Otherwise begin at INSPECT.

On resume, an approval by itself permits only recording the plan approval and generating the map. Before backup, baseline or Phase 1, apply section 6’s checks again: the current plan must match its approval and the owner must have confirmed a disposable project with synthetic secrets. Runner enrollment always needs the human’s separate decision.

On resume, identify every open or accepted verification warning in the current run. Read the instructions for the recorded stage before acting. An unanswered warning stays open. Report it and wait at its gate; an accepted gap stays visible. A stopped migration needs a new request even to inspect again.

| Decision | Observed facts (alternatives separated by commas) | Action | Instructions |
|---|---|---|---|
| Resume | phase completed | Wait at next gate | Use the ledger instructions under Start here. |
| Resume | phase started without a completion entry | Reconcile | Check for a saved checkpoint under Start here. Report an incomplete phase under section 8. |
| Resume | phase started but incomplete | Report break | Follow section 8. |

**Conventions.** `<skill>` is this skill's folder and `<project>` the project's folder. `checkpoint.py …` is short for `/usr/bin/python3 -IB <skill>/scripts/checkpoint.py --project <project> …` on macOS. Use the absolute path of an independently installed skill outside the inspected project. Before approval, start tools from a trusted folder outside the project with a clean environment (no shell startup, interpreter, developer-tool or loader overrides). Use the system Python in isolated mode as shown, including for read-only history helpers: explicitly import siblings from the trusted skill's scripts directory. Use absolute paths for any other inspection utility, including optional `pdftotext`; verify the chosen installation and its resolved target are outside the project. If you cannot establish the tool's identity, stop before launch. Other platforms remain unsupported; help is available without execution.

## Human gates

When the owner must decide, the first sentence of the entire reply tells them what their answer will do to their project. Put that sentence before any status heading, progress summary, evidence or question, including on resume. Name the actual file, change, program or unchecked behavior. Follow it with the evidence, available options and required status lines. For example:

| When an answer is needed | First sentence to adapt |
|---|---|
| Choose a project or protect a file | “Tell me which folder to inspect so I open only that project.” / “I can leave this file closed and use its name and size, or you can tell me which parts are safe to read.” |
| An unexpected change or a harmful project rule | “Your answer decides whether we keep [actual choice] or draw up a different move for you to review.” |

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

**ONE APPROVAL = ONE STEP.** The decision rows at each stage govern these cases. Read each row from the observed facts to the action. If the facts are unclear, ask before proceeding. Record every approval in the ledger with the human's words, the time and what it approved.

| Decision | Observed facts (alternatives separated by commas) | Action | Instructions |
|---|---|---|---|
| Approval | question, comment, silence, other step | Ask | A question, a comment, silence, or approval of something else is not approval — ask. |
| Approval | this step explicitly approved | Take this step | Record the exact words and the named step. |
| Phase boundary | blanket permission, one phase approved | Wait | For either request, even if the human says "do all the phases", stop after each one and wait for the next approval. |
| Scope | feature, bug fix, small local refactor | Decline migration workflow | Follow the scope in the skill description. |
| Scope | whole-project structural review | Inspect | Inspect the existing project read-only. |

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

## Read before each stage

Read only the stage you have reached and the sections it calls for. The numbers below are the workflow stages. On resume, read its instructions before acting on the ledger.

| Stage | Read before you proceed |
|---|---|
| 1. Inspect | Start here and INSPECT below. Apply the privacy rules before any project content, including a saved ledger. |
| 2. Diagnose | DIAGNOSE below, [standard alignment](references/standard-alignment.md), its required bundled guides and [the evidence criteria](references/engineering-standard.md). If the verdict is NO MIGRATION REQUIRED, report it and stop. |
| 3. Design | [Design target architecture](references/migration-plan.md#3-design-target-architecture-read-only), the plan guide’s design rules, the criteria and the same standard and selected project tree. |
| 4. Plan or revise | [Create migration plan](references/migration-plan.md#4-create-migration-plan) and the plan guide’s phase, verification, document and revision rules. Read [the supported checks](references/supported-checks.md) when naming checks. |
| 5. Print and present | [Generate PDF, then stop](references/migration-plan.md#5-generate-pdf-then-stop) and the plan guide’s template and print instructions. Wait for approval of the presented version. |
| Plan approved | [The migration map](references/migration-plan.md#the-migration-map). Without separate disposable-fixture confirmation, record the approval, make the map and stop at PLAN ONLY. |
| 6. Backup and baseline | [Create and verify backup](references/recovery.md#6-create--verify-backup), the recovery contract, [the checkpoint commands](references/recovery.md#the-checkpoint-tool) and [running checks](references/supported-checks.md#running-checks). |
| 7. Each phase | [Phase instructions](references/recovery.md#7-phase-n--one-per-approval), the recovery contract and [running checks](references/supported-checks.md#running-checks). Stop after each phase. |
| 8. Break, correction or restore | [When something breaks](references/recovery.md#8-when-something-breaks), the recovery contract, the four transitions here and [running checks](references/supported-checks.md#running-checks). |
| 9. Final review | After approval, read [final review](references/recovery.md#9-final-review), standard alignment, the evidence criteria and [running checks](references/supported-checks.md#running-checks). |

## 1. INSPECT (read-only)

Before any content read, follow the privacy rules under Start here, including for each folder you enter.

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
- the project rules and decisions identified before reading ordinary files. Apply the Standard rows in DIAGNOSE.

Use the Inspection row for any part you cannot read.

| Decision | Observed facts (alternatives separated by commas) | Action | Instructions |
|---|---|---|---|
| Inspection | unread, inaccessible | Report unknown | Identify the part and the reason. Never judge what you did not read. |
| Tree | full inventory requested | Show complete tree | Use the unabridged inventory from section 1. |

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

| Decision | Observed facts (alternatives separated by commas) | Action | Instructions |
|---|---|---|---|
| Standard | conflicting local decision | Follow project decision | Use the project's rules and decisions. They outrank this skill's standard. |
| Diagnosis | layout preference only | No finding | Never make a finding because the tree differs from a preferred layout. |
| Verdict | no findings, minor findings only | NO MIGRATION REQUIRED | Give the evidenced verdict in section 2. Then stop. Write nothing. |
| Verdict | material structural finding | Apply the four-part verdict | Apply all four conditions in references/engineering-standard.md §4 before design. Design only when all four hold. Otherwise report NO MIGRATION REQUIRED and explain why. |
| Standard | documented choice causes evidenced harm | Wait for owner | Show the harm and ask whether the owner wants to reconsider the choice. Wait before proposing a conflicting design. |

## Always

- **Behavior:** preserve the product's intended behavior. No new features, no bug fixes (write down bugs you notice for the human), no dependency changes (adding, removing or upgrading), no formatting sweeps, no renames for taste.
- **Scope:** only planned changes. Files git ignores, secrets, databases, user data and nested repositories (folders with their own git, which checkpoints do not save) are never moved, edited or deleted — so move files by name, never with wildcards or whole-folder moves that could carry them along. External contracts keep working.
- **The skill's own folder:** no phase moves, edits or deletes the plan, ledger, evidence, approved map copies or checkpoints in `.vibe-to-engineering/`. A safety net may add checks in `checks/`. The map protocol may write its map input, run-specific approved copy, HTML, PDF and pending pair as described in [The migration map](references/migration-plan.md#the-migration-map).
- **Checks stay local:** a check never installs or updates dependencies, deploys, publishes, migrates a database or sends anything anywhere. If running a check changes a dependency manifest or lockfile, stop and ask: that is a dependency change.
- **Checks use throwaway data:** a check never reads or writes the owner's data. The plan names, for each check, the data it uses and how it is redirected (an environment variable pointing at a temporary file, a temporary copy, a test fixture); a check that cannot be redirected is not run — the human decides. A check that starts a server takes a free port and proves the answers come from the process it started ([verification rules](references/migration-plan.md#3-verification-proving-behavior-is-preserved)).
- **Git:** never push. Never commit, branch, reset, clean, stash or rewrite history in the project's repository unless the human asks; if they ask for commits, commit one completed phase at a time.
- **Tests:** never edit expected values or snapshots, skip, delete or silence tests, or loosen type, lint or build settings to reach green.
- **Deletions:** only files the plan names, and only when a checkpoint holds them.
- **Evidence:** every PASS rests on a command and its numbers, run on the project as it is now; a result that is old or does not reach what changed is a `VERIFICATION WARNING`, never a PASS; every claim can be checked in the ledger or in `evidence/`.
- **Secrets:** no secret value goes into the plan, the PDF, the ledger, `evidence/` or your own messages. Every check runs through `evidence.py`, which prints and saves its output with secret values masked; secret files are read for their key names only.
- **Plan changes:** when reality contradicts the plan — a framework constraint, a hidden dependency, a contract the plan missed — stop and propose a revised plan (new version, new PDF, new fingerprint). Never deviate silently. Record the human's own instructions given during the migration in the ledger; a change to the target needs a revised plan.
- **No network and no installs** for this skill's own work.
