# vibe-to-engineering

vibe prepares your folders. It does not check your code for mistakes or security problems.

An Agent Skill that inspects an existing software project, decides from evidence whether its structure shows signs of ad-hoc ("vibe-coded") development, and — only if restructuring is justified — moves it to an architecture designed for that project, through a migration the human approves one phase at a time.

```
INSPECT → DIAGNOSE → DESIGN TARGET ARCHITECTURE → CREATE MIGRATION PLAN → GENERATE PDF
→ PLAN APPROVAL + DISPOSABLE FIXTURE CONFIRMATION → CREATE + VERIFY BACKUP → PHASE 1 → TEST + VERIFY → CHECKPOINT
→ HUMAN APPROVAL → NEXT PHASE → … → FINAL REVIEW → ALL GREEN
```

**Read the project → present a plan → wait for human approval → execute the approved phase.**
Invoking the skill starts inspection and planning, not permission to change code. When a migration
is justified, the agent shows its exact proposed work and target tree in a PDF. Replying
`approve plan v1` (or explicitly approving the presented version in your own words) records
the approval and generates the Migration Map. For a project you explicitly confirm is disposable
and uses synthetic secrets, the approval also covers the verified recovery baseline and Phase 1.
On entry and resume, `check-approval` verifies the current plan against the active approval before backup or execution. Runner enrollment requires a separate human decision. Every later phase has its own approval.

The 0.9.0-dev candidate keeps diagnosis, target design and final review aligned with engineering standard
**1.22.0**, including its layout map and ten project-type trees. File-size alarms live only in §7 of
that standard; this skill keeps no number of its own. The versioned references are
bundled for offline use; plans record the source commit and the selected project tree.
See [standard alignment](skills/vibe-to-engineering/references/standard-alignment.md).

C16 requires evidence of a present cost or risk and a reason the simplest design needs each
proposed abstraction. The plan's Key decisions record its finding ID, C16 reason, evidence
and why the simpler alternative falls short. You can inspect, diagnose, design and produce a
plan PDF for a real project. Backup, baseline checks, runner enrollment and all phases require
a disposable project with synthetic secrets. See the [validation results](TEST-EVIDENCE.md).

## What it does

- **Reads before it judges.** Inspection and diagnosis are read-only: no builds, tests or scripts run, and nothing in the project is written.
- **Can say no.** Every finding cites evidence someone else can re-check. A project whose structure already fits gets `NO MIGRATION REQUIRED`, and nothing is written. It never imposes one folder tree on every project, and it treats more folders or more abstraction as a cost, not as engineering.
- **Keeps confidential names out of the inventory and PDFs.** Before inspection, the owner can designate names in a private map kept outside the project. The plan and Migration Map reuse the inventory’s neutral labels and keep their links to measured source lines.
- **Plans before it touches anything.** A justified migration gets current and target trees, a before → after file inventory, phased steps and an `Engineering-Migration-Plan.pdf`. The PDF shows CURRENT → MIGRATION → TARGET on one page, measured and estimated file and line totals, per-file line counts and source evidence for every new file. Then it stops at `AWAITING HUMAN APPROVAL`.
- **Shows when a file needs a closer look.** The plan counts lines in manuals as well as code. Where the standard calls for a review, it shows which jobs the file does and where each one belongs. A file with one job can stay whole.
- **Warns when the proof is thin.** A check result that is old, or that never exercises what the plan changes the way it is really used (storage checked with a page reload but never with a full restart), gets a `VERIFICATION WARNING`. It is never reported as a pass, and the human decides whether to add the check or accept the gap. An accepted gap stays in every report and the migration ends as `COMPLETE WITH ACCEPTED VERIFICATION GAPS`, never as ALL GREEN.
- **Shows the whole proposed change.** A read-only inventory and one change list generate the trees, line counts for each file and folder, project totals and largest-file candidates. A size estimate can be a range. Existing documentation, reports and proof files count under the same rules as source code.
- **Measures the result.** After the outcome is recorded, a separate evidence page compares the stored baseline and verified final checkpoint. It shows file and line counts by folder alongside the exact outcome and its exceptions.
- **Maps the approved plan.** The separate Migration Map shows which old ranges feed each planned file, the line estimates and the phase states recorded in the ledger. It refreshes as a phase starts, completes or fails, and after a restore or stop.
- **Verifies a recovery baseline.** After approval and explicit confirmation that the project is disposable with synthetic secrets, it saves the recovery contract's covered files, including uncommitted work in that set, and proves those files restore byte for byte. Ignored files and nested repositories are outside that saved set; checkpoints do not comprehensively back up local data or secrets. It refuses when it cannot account for the covered files or a nested repository has uncommitted work.
- **One phase per approval.** After each phase: checks compared with the baseline, the change compared with the plan, a new verified checkpoint, a report, and a stop.
- **Investigates failures instead of guessing.** A break stops the work, saves the broken state, compares it with the last known-good checkpoint and reports the root cause and the options. A restore needs the human's approval. A refusal before rewriting leaves the covered files as they were. If verification fails after rewriting, the tool reports an incomplete restore and names the checkpoint holding their previous state. A saved-file match with missing, changed or unverified ignored data returns status 3.
- **Names who performed the final review.** A separate reviewer records an independent review. When only the builder can re-inspect the project, the final report names the builder and labels the result a builder self-check, with independent review pending. The approved target tree is compared with the actual final tree, and `VIBE-TO-ENGINEERING — ALL GREEN` is reported only when nothing blocking remains and every final check passes. Checks that were already failing when the human approved going ahead anyway are named in a separate completion status instead.

It never adds features, fixes bugs or changes dependencies, commits nothing unless asked, never pushes, and never touches files git ignores, secrets, data or nested repositories.

## Development status

Round B joins the folder assessment to build standard 1.22.0. When the assessment or migration ends, the owner can see which requested work can go ahead and which checks a new maintainer can repeat. [Round B evidence](TEST-EVIDENCE.md)

Round A Fix 1, 2026-12-04. The commit `Preserve approval when reprinting a migration plan`, directly after `fc19c6e`, has **300 portable tests** and **679 full macOS tests**. The added macOS test prints an approved plan again and checks that its original PDF, approval and Migration Map still work. Round A Fix 1 was approved. [Revisions, checks and earlier results](TEST-EVIDENCE.md)

Earlier Round A results on 2026-12-04 were 300 portable and 678 full macOS tests at `fc19c6e`. The sample plan had 11 pages.

Earlier on 2026-12-04, `34b227a` passed 296 portable and 666 native tests on macOS. At `b761a61`, the 11-page sample was checked at the cover and folder table, 294 portable tests passed on Python 3.9, 3.12 and 3.15, and all 661 native tests passed on CLT Python 3.9.

A1 (the literal `.env` boundary) and A2 (per-user runner enrollment and protected launch) are accepted.
The R2 confidentiality/status slice (R2-F2/F3/F4/F6: no declared value in any emitted byte, confidentiality
before admission finishes, the recorded `--with-path` entries pinned to what the child received, and the
wrapper's own 0/1/2/3 status namespace with the check's outcome recorded as data) is implemented.
Independent review verified F2, F4 and F6; Kimi's final re-review verified the remaining F3-R1
ambiguous-attached-option correction, and the owner accepted F3-R1 on 2026-09-29.
Kimi reproduced all 307 tests passing, including the four required reader-matrix tests, on macOS arm64
with CLT Python 3.9.6. The current output and
caller result contract is in [emission-boundary.md](skills/vibe-to-engineering/references/emission-boundary.md).
This skill is still an unreleased candidate. Earlier development added A3
scratch retention and A4 macOS-only execution refusal. The October 8 candidate passed **346 native
macOS regression tests**, plus **84 portable checks on each of Windows, Linux and macOS**, with no
failures, errors or skips. See [TEST-EVIDENCE.md](TEST-EVIDENCE.md) for the tested revision and CI logs.
Workflow and release verification remain pending. The historical 307-test result above predates these changes.
On a real project, keep writes to the plan, PDF, ledger and approved map in the skill's state folder.
Before any backup, baseline check, enrollment or phase, the owner must explicitly confirm the
project is disposable and uses synthetic secrets. Without that confirmation the agent records
plan approval, makes the map, reports `PLAN ONLY` and stops. Approving a plan is not that confirmation.
See `skills/vibe-to-engineering/references/env-boundary.md`.

**Latest update:** [LASTUPDATE.md](LASTUPDATE.md) records what is fixed, the review evidence,
and the remaining work in order. Historical delivery notes describe their status at the time;
use LASTUPDATE.md for current release status and the verification still required.

## Install

For development evaluation on macOS, the installable package is `skills/vibe-to-engineering`,
including its bundled license. Copy that folder into your agent's skills folder. Real projects
are limited to planning and the approved map. Migration execution requires a disposable project
with synthetic secrets and the owner's explicit confirmation.

Claude Code:

```bash
mkdir -p ~/.claude/skills
cp -R skills/vibe-to-engineering ~/.claude/skills/
```

Codex:

```bash
mkdir -p ~/.agents/skills
cp -R skills/vibe-to-engineering ~/.agents/skills/
```

Other agents that read Agent Skills: copy the same folder into that agent's skills folder. To update, replace the whole folder.

## Use

Open your agent in the project you want checked and say:

```
/vibe-to-engineering
```

or `Use the vibe-to-engineering skill.` (in Codex, `$vibe-to-engineering`). The skill knows the whole protocol; invoke it again at any point and it picks up where the migration stands.

## What it writes in a project

Inspection and diagnosis write nothing. When migration is needed, private records go in the self-ignoring folder below. Before writing, the tools check the project’s Git index for entries in that folder. If Git already tracks one, they stop. The owner decides how to handle tracking or whether to use a clean project copy. The tools leave the index unchanged.

```
<project>/.vibe-to-engineering/
├── .gitignore                         the single line: *
├── Engineering-Migration-Plan.html    the plan
├── Engineering-Migration-Plan.pdf     what the human approves
├── ledger.md                          approvals, baseline, phases, failures, restores
├── migration-map.json                 sources and phases from the approved plan
├── approved-map-v<version>.json        write-once map data for the approved version
├── Migration-Map.html                  the ledger-backed map
├── Migration-Map.pdf                   the map the human reads
├── Migration-Evidence.html            measured final tree and folder comparison
├── Migration-Evidence.pdf             printable final evidence
├── .verified-final                    verified final checkpoint receipt
├── evidence/                          check output (secret values masked), trees and diffs
└── checkpoints.git/                   the recovery store; the project's own repository is only read
```

Keeping or deleting this folder is the human's decision. Check execution also retains its private
run-owned scratch folder outside the project and records its location in the evidence and ledger.
Scratch may contain sensitive output; keeping or deleting it is the human's decision too.

## Requirements

- **Python 3.8 or newer**, standard library only, for the bundled runtime scripts. The validation suite and reader-matrix tooling require **Python 3.9 or newer**.
- **git** — checkpoints are git objects in their own store, for projects with or without git.
- **A Chrome-family browser** (Chrome, Chromium, Edge, Brave, or one downloaded by Playwright) to print the plan as a PDF. Without one, the plan stays readable as HTML.

The runtime installs nothing and does not fetch dependencies. Reader-matrix preparation is a
separate development step that may fetch its pinned artifacts; tests never download them.

## Platforms

Execution is restricted to **macOS** in this development version. Unsupported platforms refuse at
the command boundary before project access, tool writes or check execution. Python's own startup
precedes that boundary. This restriction is not a release-readiness claim.

| Platform | Current scope |
|---|---|
| macOS | Development execution target. See [validation results](TEST-EVIDENCE.md) for the 0.6.4-dev candidate and earlier revisions. Workflow exams and release approval remain pending. |
| Linux | Unsupported execution target. Portable package/unit and refusal checks do not establish Linux support. |
| Windows | Unsupported execution target. Portable package/unit and refusal checks do not establish Windows support. |

Linux and Windows support require their own implementations and native release exams. The pinned
reader matrix additionally requires **macOS arm64**, Bash 3.2 at `/bin/sh`, and local Node v20.20.2.
Preparation checks these prerequisites before writing or fetching anything.

## Tests

Portable validation on Windows, Linux or macOS (Python 3.9+):

```bash
python -B tests/run_validation.py --scope portable
```

Both scopes scan the current public source for personal home-path patterns before starting the worker. To check a release candidate against confidential names, keep the owner’s JSON name-to-label map outside the checkout and run:

```bash
python -B tests/package_privacy.py --root . --history --name-map /absolute/external/names.json
```

The report gives counts for current source and for the paths, blobs and commit objects reachable from local refs. Omit `--name-map` for a path-pattern-only check. A source archive has no history to check. Shallow history, matching entries or an incomplete scan return a nonzero status.

This explicitly selected scope checks package metadata, pure logic and unsupported-platform refusal.
It does not enroll a real runner or run the full migration workflow. Run the native macOS regression
scope from a disposable checkout with the pinned readers and browser prepared:

```bash
# Start in the reviewed checkout or its git archive on native macOS arm64.
# Select the installed Node v20.20.2 and either full Chrome or the pinned CI shell.
export V2E_NODE="$(command -v node)"
export V2E_BROWSER="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
validation_tmp="$(mktemp -d)"
export V2E_READER_MATRIX_DIR="$validation_tmp/readers"
"$V2E_NODE" --version
/Library/Developer/CommandLineTools/usr/bin/python3 -B tests/reader_matrix_prepare.py "$V2E_READER_MATRIX_DIR"
/Library/Developer/CommandLineTools/usr/bin/python3 -B tests/run_validation.py --scope macos --output "$validation_tmp/results"
```

Install the Command Line Tools (Git, cc and Apple Python), Bash 3.2 at `/bin/sh`, and Poppler
(`pdftotext` and `pdfinfo` in a standard system or Homebrew prefix). CI selects the Playwright
1.64.0 Chromium headless shell revision 1248 instead of full Chrome. The summary records the
selected browser executable, version and SHA-256 so the two runs can be distinguished. It also
records the host, Python, Node, reader manifest, harness, pinned provenance and source revision.
A checkout records local changes alongside HEAD; a Git export carries its source commit.
An ordinary copy without Git metadata records its revision as unavailable. Missing required
readers are failures. A partial or skipped run cannot replace the macOS release exam. The original
`python3 -B -m unittest discover -s tests -v` remains the complete suite command on a suitable macOS host;
its supported-platform execution expectations are intentionally not converted into Windows/Linux passes.

The evidence tests enroll the interpreter running the suite into an isolated HOME, so it must have a safe
pin mode. The reviewed macOS host used `/Library/Developer/CommandLineTools/usr/bin/python3 -B -m unittest discover -s tests -v`:
its resolved path has a protected ancestor chain. Xcode's Python under admin-writable `/Applications` does
not, and its framework executable cannot run as a relocated copy. That combination must refuse; do not
loosen the runner gate to make a test interpreter enroll.

The October repair regressions cover same-second restore checkpoints in `tests/test_restore_labels.py`,
boolean masking in `tests/test_secret_scalars.py`, guarded inspection in `tests/test_inspection_git.py`,
escaped plan examples in `tests/test_render_pdf.py`, destination integrity in
`tests/test_evidence_destination.py` and command-line refusals in `tests/test_cli_boundary.py`.

`tests/test_a2_corrective.py` guards A2's independently found approval/copy race, replacement through a
higher ancestor or intermediate symlink, stale path-pin assumptions, and malformed registry encodings and
schema versions. It uses real compiled invocation markers, isolated registries and safe-run controls.

`tests/test_checkpoint.py`, `tests/test_nested.py`, `tests/test_watched.py` and `tests/test_tree.py` check every guarantee of the recovery contract on throwaway projects, under deliberately hostile git settings (`tests/support.py` holds the fixtures they share; to run one file, `python3 -m unittest discover -s tests -p test_nested.py -v` — discovery is what puts the shared fixtures on the path). Point `V2E_CHECKPOINT` at another implementation to test it against the same contract. `tests/test_render_pdf.py` checks the template and the PDF renderer; its render test is skipped when no browser is installed. `tests/test_evidence.py` checks that a check's output masks secret values or that the check refuses to run. The destination suite checks that output stays inside the evidence folder; `tests/test_evidence_readings.py` checks that a value is masked whole as each program reading its format reads it — or that the run stops before the check when only that program can make the reading out (its `.env` reader-model expectations are superseded by the literal boundary below); `tests/test_env_literal.py` checks the v0.1 literal `.env` boundary itself — the grammar, the end-to-end admission/refusal contract, the brace regression and the combination tests against the real local readers; `tests/test_literal_matrix.py` re-proves the boundary differentially against every claimed reader (bash 3.2, six Node versions, npm dotenv 0.4.0–18.0.4, python-dotenv 1.2.3) from hash-verified artifacts prepared by `tests/reader_matrix_prepare.py`, and is skipped as NOT VERIFIED when they are not prepared — set `V2E_REQUIRE_MATRIX=1` to make that a failure instead. `tests/test_evidence_node.py` checks wrapper refusal before launch for nonliteral fixtures and masking for admitted comment fixtures. Live Node reads come from `DifferentialMatrix.test_every_claimed_reader_stays_inside_the_masked_set` in `tests/test_literal_matrix.py`, which invokes the pinned Node executables with `--env-file`. `tests/test_childenv.py` checks the constructed check environment itself — the synthesized profile, retained run-owned scratch roots and tamper detection, `--with-path` validation, the prohibited names, and the Windows case-folding and `SystemRoot` rules (structurally; native Windows verification is pending). `tests/test_evidence_stage1.py` and `tests/test_evidence_node.py` check the launch path against that construction: declared names only in the header, never values; a declared winner masked rather than refused; `.env.vault` refused; an unsupported runner refused before it runs. `tests/test_check_registry.py` guards the supported-check registry and its revalidation gate. `tests/test_stage1_acceptance.py` is the stage-1 acceptance suite: paired adversarial runs under hostile parent environments, prohibited-name admission attempts, refusal-means-no-launch proofs, real `sh` and Node exercises, and seeded property runs (environment invariance, declared-value confidentiality, masking). `tests/test_final_review_r1.py` holds one regression test per finding of the stage-1 final review's R1 corrective, each failing against the reviewed candidate. `tests/test_final_review_r2.py` holds the R2 corrective's regressions — A2 runner identity (enrollment disclosure and approval, hash-only routine validation, the launched bytes pinned to the enrolled ones, swap and registry-tampering refusals) and the confidentiality/status slice (safe mask labels and the governed emission path, two-phase admission with redacted parser and refusal diagnostics, the recorded `--with-path` entries pinned to the child's, and the wrapper's 0/1/2/3 status namespace with the child's exit code or signal recorded as data); `tests/test_r2_confidentiality.py` adds the deterministic adversarial battery over generated `--env` name/value sets and orderings, plus the emission module's unit contract, and `tests/test_r2_status.py` the full status matrix (child exits and real signals, pre-launch refusals, spawn and evidence-write failures, post-launch failures never reported as refusals); the shared evidence fixture in `tests/enrolled.py` isolates both POSIX and Windows home variables and checks the registry path before enrolling the suite's runners; native regression runs also require an isolated process environment. `tests/test_protocol.py` guards the wording the protocol depends on in `SKILL.md`, its references and the plan template: gate transitions, completion outcomes, the full trees, the every-file table, the documentation phase, throwaway data and secrets.

`tests/test_emission_corrective.py`, `tests/test_r2_emission_corrective.py` and
`tests/test_emission_result.py` cover the F2/F3/F6 review counterexamples, full output boundaries,
parser grammar and recoverable results. The original confidentiality battery now checks complete output
and child outcomes without the former single-character/outcome exemptions.
`tests/test_f3_ambiguous.py` covers the remaining refusal leak (`--e=A=value` / `--en=A=value`),
its related input forms and preserved option/command-boundary controls.

`tests/test_reader_platform.py` checks the reader-matrix prerequisites without downloading artifacts.
`tests/test_platform_render.py` checks renderer refusal before plan access, browser lookup or writes;
`tests/test_enrolled_isolation.py` checks both home resolvers and the fixture's registry containment,
with enrollment mocked. These checks do not establish native macOS execution behavior.

Map approval, source allocation and archive tests live in `tests/test_map_approval.py`. Display and print tests live in `tests/test_render_map.py`. Both use the disposable projects in `tests/map_fixture.py`. The package import checks in `tests/test_script_imports.py` cover imports inside functions as well as module-level imports.

## Repository layout

```
skills/vibe-to-engineering/
├── LICENSE                          MIT license included in the copied package
├── SKILL.md                         start, privacy rules, verdict, gates and reading order
├── agents/openai.yaml               display name and default prompt for Codex
├── references/
│   ├── standard-alignment.md        apply the pinned standard to a migration
│   ├── build-standard/              standard.md, guides, project trees, source.json and licence
│   ├── engineering-standard.md      how a project's structure is judged
│   ├── migration-plan.md            design, plan, print, approval and map instructions
│   ├── recovery.md                  backup, phases, recovery, checkpoints and final review
│   ├── stage1-acceptance.md         the NEW-5 stage-1 acceptance evidence, for the independent review
│   ├── supported-checks.md          eligible checks, runner enrollment and check batches
│   ├── env-boundary.md              the literal .env boundary: admitted, refused, claimed readers, proof
│   └── emission-boundary.md         complete-output protection and recoverable wrapper/child results
├── scripts/
│   ├── platformgate.py              macOS execution boundary, before file access or writes
│   ├── checkpoint.py                the recovery tool (the command)
│   ├── final_checkpoint.py          ties final evidence to a verified checkpoint
│   ├── store_transaction.py         publishes checkpoint stores and detects interrupted exchanges
│   ├── gitrun.py                    runs git safely; the platform helpers
│   ├── nested.py                    nested repositories
│   ├── watched.py                   ignored files: watched, not saved
│   ├── treeview.py                  the tree view
│   ├── plan_trees.py                generates plan trees, file rows, allocations and project totals
│   ├── plan_changes.py              applies planned changes to the projected inventory
│   ├── plan_sections.py             recognizes the plan form and checks its cover
│   ├── plan_entries.py              reads the saved plan and identifies its exact contents
│   ├── project_state.py             guards project paths and access to the state folder
│   ├── state_records.py             locks, reads and atomically publishes state records
│   ├── planstate.py                 publishes the plan and ledger, checks approval
│   ├── private_names.py             maps owner-held names to public labels
│   ├── plan_file_reader.py          verifies working-file identity during reads
│   ├── plan_measure.py              identifies protected inputs and measures saved files
│   ├── plan_lines.py                combines measured counts and estimated ranges by folder
│   ├── migration_evidence.py        final checkpoint comparison → evidence page
│   ├── migration_measure.py         measures the two stored checkpoint trees
│   ├── evidence.py                  runs a check and keeps its output, secrets masked
│   ├── evidencefile.py              protects evidence destinations during check execution
│   ├── runner_registry.py           admits and records approved local check runners
│   ├── trusted_tools.py             selects executables for inspection and printing
│   ├── emission.py                  protects assembled output and retains recoverable result facts
│   ├── childenv.py                  constructs the check's environment; the prohibited names
│   ├── envliteral.py                the literal .env boundary (which .env files reach a check at all)
│   ├── secretsources.py             identifies protected inputs before a check
│   ├── secretformats.py             reads each kind of secret file for evidence.py
│   ├── secretforms.py               every form a secret value may be printed in
│   ├── nodekeys.py                  the keys Node's .env loaders read (provenance record; not wired)
│   ├── map_allocation.py            checks which source lines belong to each planned file
│   ├── map_layout.py                turns planned files and recorded progress into map pages
│   ├── mapledger.py                 reads recorded approval and phase progress for the map
│   ├── mappair.py                   publishes and recovers the map HTML and PDF together
│   ├── render_pdf.py                static HTML → PDF
│   └── render_map.py                approved plan and ledger → Migration Map
└── assets/
    ├── plan-template.html           the plan’s layout
    └── evidence-template.html       the final comparison and outcome
tests/                               conformance, renderer and protocol tests
```

## Why a new skill

Before building, the open skills ecosystem was searched (2026-09-23, five queries, about 25 results). The closest skills each cover part of this job — phased refactoring, restructuring plans, cleanup of AI-generated code, audits — but none combines an evidence-based verdict that can say "no migration", a verified recovery baseline, one approved phase at a time with checkpoints, failure investigation against the last good checkpoint, and a final target-versus-actual review.

## License

MIT — see [LICENSE](LICENSE).

### Reproduce A1 verification

Prepare reader artifacts separately (recorded hashes; no dependency installation):

```bash
export V2E_NODE="$(command -v node)"
export V2E_READER_MATRIX_DIR="$(mktemp -d)/readers"
python3 -B tests/reader_matrix_prepare.py "$V2E_READER_MATRIX_DIR"
V2E_REQUIRE_MATRIX=1 python3 -B -m unittest discover -s tests -p 'test_literal_matrix.py' -v
```

Choose a fresh preparation directory on macOS arm64. Preparation requires Bash 3.2 at `/bin/sh`,
the selected local Node v20.20.2 executable, and the documented reader artifacts. Preparation may fetch a missing artifact; tests never fetch.
The output name must be unused. Set `V2E_READER_ARCHIVES` to a retained archive directory to prepare offline. All extractions must match their archives exactly. Altered imports, redirected entries, changed
harnesses, crashes, malformed output and missing observations cannot count as successful coverage.
Boundary and matrix-integrity regressions also run without the downloaded matrix:
`python3 -B -m unittest discover -s tests -p 'test_a1_*regressions.py' -v`.
