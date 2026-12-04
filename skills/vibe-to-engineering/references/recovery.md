# Recovery

The backup and checkpoint system. Section 1 is the contract: what any implementation must guarantee, whatever the operating system or language. Section 2 is the store format, so different implementations can share one store. Section 3 is the bundled implementation, `scripts/checkpoint.py`. Section 4 covers the differences between platforms. Section 5 is how to investigate a break with it.

This skill remains in development. The bundled command currently permits execution only on macOS; Linux and Windows refuse before accessing the project. Passing the recorded component reviews does not establish whole-skill release readiness. See the repository's `LASTUPDATE.md` for the remaining release gates.

## Contents

1. The recovery contract
2. Store format
3. The bundled tool: scripts/checkpoint.py
4. Platforms
5. Investigating a break

Workflow stages: [backup](#6-create--verify-backup), [each phase](#7-phase-n--one-per-approval), [breaks and restores](#8-when-something-breaks), [final review](#9-final-review). See also [the checkpoint commands](#the-checkpoint-tool).

## 1. The recovery contract

Every implementation of the checkpoint tool must guarantee all of these. The conformance tests in the skill's source repository (`tests/test_checkpoint.py`) check each one.

| # | Guarantee |
|---|---|
| G1 | **Complete.** A checkpoint holds every file of the project that git would not ignore — tracked or not, committed or not — byte for byte, with symbolic links and the executable bit, under the names the files have on disk, each exactly once (on a disk that ignores letter case or Unicode normalization, `Ä.txt` and `ä.txt` are one file and one name). In a project without git, it holds everything except the default exclusions (section 2) and whatever the project's own `.gitignore` files exclude. The tool proves it before saving: a walk of the disk made without git must find exactly the listed files plus the ignored ones, and every saved file's bytes, link and executable bit are hashed and compared by the tool itself. A folder it cannot read, or a file git leaves out without saying so, refuses the checkpoint. **Nested repositories** (folders with their own git — tracked, untracked or ignored by the project) are not saved: they are named on every `create`, and a checkpoint is refused while one — or a repository nested inside it — holds staged, uncommitted or unmerged changes, untracked files, or a submodule at another commit than it records. A folder in a repository git refuses to open (another user's, for example) is refused, never treated as a plain folder. |
| G2 | **Hands off.** Creating, verifying, listing, comparing and extracting checkpoints write nothing in the project outside `.vibe-to-engineering/`. The project's own git repository is only ever read: its commits, branches, index and configuration never change. |
| G3 | **Permanent labels.** A label names one checkpoint forever; creating it again is refused. |
| G4 | **Proven restorable.** `verify` writes the checkpoint into an empty folder on the project's own disk and confirms that exactly the saved names come back — two names the disk treats as one collide there, and one goes missing — and, by hashing the raw bytes, that every file, link and executable bit is identical. |
| G5 | **Honest comparison.** `diff` lists every added, deleted, modified and moved file between two states, recognizing moves. |
| G6 | **Safe restore.** `restore` changes nothing without `--apply`. With it, in this order: it saves the current state as a new checkpoint; proves that this checkpoint and the one to restore both come back identical (G4); refuses — changing nothing in the project — if either does not, if the restore would overwrite, replace or remove anything checkpoints do not hold (an ignored or excluded file or link, a folder that still holds one, a nested repository, or a folder only reachable under another spelling), or if the project changed meanwhile; only then deletes and writes files; and afterwards confirms that the project matches the checkpoint and that everything checkpoints do not hold is still there, reporting any difference. Without `--apply` it reports the same refusal. |
| G7 | **Self-contained.** Everything lives in `<project>/.vibe-to-engineering/`, which excludes itself from the project's git and from every checkpoint. Before writing anything, the tool refuses a state folder, ignore file or store that is — or holds — a link, junction or special file, and a store that points git at another repository (`commondir`, `objects/info/alternates`). It also refuses a store it cannot read in full, and any store file that is a second name (hard link) for another file — except its own `config`, `info/attributes` and `info/exclude`, which it replaces whole. The fingerprint key beside the store (G10) gets the same check, and a store configured as a partial clone — git would fetch missing objects from a remote — is refused. Every git command on the store runs with `core.logAllRefUpdates=false`, so git creates no missing reference log there; a reference log that already exists still receives git's appends, and the hard-link refusal is what keeps them from reaching a file outside the store. It writes its own files whole and renames them into place, never through a link or a second name for another file. |
| G8 | **Fail closed.** Any error stops the command with a non-zero exit code and a message, and the protocol then stops. |
| G9 | **Read-only, complete tree.** `tree --current` writes nothing anywhere in the project, and shows every file: the ones a checkpoint saves and — marked where they sit — every file git ignores, every nested repository and the tool's own folder, so nothing is left out without a word. A folder holding only ignored files is one line with its file count. |
| G10 | **Ignored files are watched, not saved.** Files git ignores (dependencies, build output, but also local databases and `.env` files) are not in checkpoints. Each checkpoint records every ignored file by name — one entry per file, so losing one file from a folder that still exists is caught — and every nested repository, and `diff` and `restore` report any that have disappeared since — so a phase that moved one by mistake is caught, and nobody believes a restore brought it back; a nested repository that an ignore rule starts or stops matching only moves from one list to the other, and is not called gone. Outside dependency, build-output and cache folders, each checkpoint also records every ignored file's size and fingerprint — the SHA-256 of its bytes, or, for a file that holds secrets, a keyed fingerprint (HMAC-SHA256 with a random key kept beside the store, `.vibe-to-engineering/fingerprint.key`, made on first use and readable by the owner only), which tells nothing about the file to anyone without the key; neither reads a byte into any output — and `diff` and `restore` report one whose contents changed: an overwritten or emptied database is caught, although no checkpoint can bring its contents back. A file whose record cannot vouch for its contents — a checkpoint from before keyed fingerprints recorded a secret file's modification time, which says nothing about its bytes, and an older one recorded nothing — is listed as `unknown`, never called unchanged, so a diff or a restore against such a checkpoint cannot certify that a secret file kept its contents. A checkpoint that recorded no contents is read through its list of ignored files: every watched file it names, and every file inside a folder it lists as one entry, counts as recorded with nothing known about its contents — so two such checkpoints, compared with each other in either direction, list those files as `unknown` too. A watched file that cannot be read stops the command. |
| G11 | **Isolated from git settings.** No hook, file-system monitor, filter program or remote helper that git is configured with ever runs — git never fetches an object it lacks (`GIT_NO_LAZY_FETCH=1` on every call; on a git older than 2.46, a nested repository or a store set up as a partial clone is refused instead — a repository nested in a nested one too, before its recorded commit is read) — a repository whose git keeps a sparse or a split index, nested or the project's own, is refused before git runs anything that reads its index, because git expands a sparse index just to list the files, writing objects there and, on a partial clone, fetching them first, and rewrites the time of a split index's shared index file every time it reads the index (the tool reads the index file itself to tell) — and no setting from the environment or the user's configuration changes what a checkpoint holds (executable bits and links included) or makes git write anywhere else: settings given through the environment (`GIT_CONFIG_COUNT`, `GIT_CONFIG_PARAMETERS`, `GIT_CONFIG`), templates and trace files are ignored. The project's own ignore rules still apply, including the user's global excludes file. |

## 2. Store format

Every implementation must read and write exactly this, so tools on different platforms can share one store.

- **Location:** `<project>/.vibe-to-engineering/checkpoints.git` — a bare git repository, separate from the project's own.
- **Self-exclusion:** `<project>/.vibe-to-engineering/.gitignore` holds the single line `*`, followed by a newline. An existing ignore file with different contents is refused before store writes; it is not silently overwritten.
- **Store configuration:** `core.autocrlf=false`, `core.safecrlf=false`, `core.longpaths=true`, written with `git config --file <store>/config`. The store is created with `git init --bare --template=`, so no template hooks are copied in.
- **Inspection scratch** uses a checked external temporary directory. Git children get an external temporary root and disabled Trace2 destinations even when the global Git configuration requests a trace. Normal working-tree and global ignore rules still apply.
- **Every git command** uses the system Git at `/usr/bin/git` on macOS and gives its helpers a system-only executable search path. It runs with `-c core.hooksPath=<the null device> -c core.fsmonitor=false`, which outrank every configuration file, and without the environment variables that set configuration for one command or redirect git's reads and writes (`GIT_CONFIG`, `GIT_CONFIG_PARAMETERS`, `GIT_CONFIG_COUNT` and its keys and values, `GIT_TEMPLATE_DIR`, `GIT_TRACE*`). Commands on the store also run with `-c core.filemode=true -c core.symlinks=true`, except on Windows.
- **`info/attributes`** holds `* -text -filter -ident -working-tree-encoding`. It outranks the project's own `.gitattributes`, so no line-ending conversion or filter ever changes a file's bytes on the way in or out.
- **`info/exclude`** holds `/.vibe-to-engineering/` and, for projects without git, the default exclusions: `node_modules/`, `bower_components/`, `.venv/`, `venv/`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, `.mypy_cache/`, `.tox/`, `.gradle/`, `.next/`, `.nuxt/`, `.parcel-cache/`, `.turbo/`, `.DS_Store`, `Thumbs.db`.
- **Is it a git project?** Yes when the project folder is inside a git work tree and that repository does not ignore the folder itself. When git cannot open a repository there, the folder is plain only when no `.git` entry exists in it or in any folder above it on the same file system (git looks no further either) and git's own message (read untranslated) says `not a git repository (or any of the parent directories)` (or `… up to mount point`); any other failure — another user's repository, a `.git` file whose pointer is broken — stops the command with git's message. A repository whose index is a sparse index (an entry of mode `040000`, or the `sdir` extension, in `<git dir>/index` or the shared index a split index names) or a split index (a `link` extension naming a shared index file, whose time git rewrites every time it reads the index) — each read from the file, never through git — stops the command before git reads that index; so does an index file the tool cannot read.
- **Which files:** in a git project, the project's own view — `git ls-files --cached --others --exclude-standard`, run in the project folder read-only (`GIT_OPTIONAL_LOCKS=0`). Otherwise, the store's view — `git --git-dir=<store> --work-tree=<project> ls-files --others --exclude-standard`. In both cases paths under `.vibe-to-engineering/` are dropped, and git may print no warning (it warns, and exits 0, when it cannot open a folder). Each path is spelled the way it is on disk: a name the folder does not list exactly (git may report the letter case a file had when it was added, or a precomposed form of a decomposed Unicode name) is replaced by the one directory entry that is the same file — found by the file's identity (device and inode), never by comparing spellings — and each path is kept once. Nested repositories — listed by git as folders ending in `/` (untracked ones, and ignored ones wherever they are), or tracked as gitlinks — are not saved.
- **Complete:** a walk of the project made without git — every regular file and link, skipping entries named `.git`, the state folder and the contents of nested repositories — must find exactly the listed files plus the ignored files (below). Any difference, or a folder the walk cannot read, refuses the snapshot. Each nested repository must hold no work its own commits do not: run inside it, `rev-parse --show-toplevel` names that folder; before anything else runs there, a partial clone on a git older than 2.46, a sparse index and a split index (read from the index file as above) are refused; `diff-index --cached --quiet --ignore-submodules=none HEAD` finds nothing (with no commit yet, its index must be empty); `ls-files --others --exclude-standard` lists nothing; and every entry of `ls-files -s -v --debug` matches the disk — a file when its stat data equals what git recorded and it did not change in the same instant the index was written, otherwise when its bytes hash to the recorded blob; a link by its target — a plain file where a link was is a change, unless `core.symlinks` is off in that repository; the executable bit while `core.filemode` is on; a submodule by its checked-out commit. Repositories nested in it (its gitlinks, and the entries ending in `/` of `ls-files --others --ignored --exclude-standard`) are checked the same way. `git status` is never used: re-reading a file runs any filter program the git settings name for it. So a file git converts on checkout (line endings, a filter) counts as changed once its stat data changes; `git status`, run there by the human, refreshes git's record.
- **Snapshot:** those paths are added to a temporary index file (`update-index --add`) and written as a tree (`write-tree`). The project's own index is never used. The tool then reads the tree back and compares it with the files on disk itself — the same names; for each, the blob id of its bytes (or link target) computed without git, and its mode — and refuses the snapshot on any difference.
- **Checkpoint:** a commit of that tree (`commit-tree --no-gpg-sign -F -`, the message on standard input; author and committer `vibe-to-engineering <checkpoint@vibe-to-engineering.invalid>`, no parent) referenced by `refs/checkpoints/<label>`, which is created only if it does not exist yet. Its message is `vibe-to-engineering checkpoint: <label>`, a blank line, then `ignored-by-git: ` followed by a JSON list of the ignored entries at that moment — `ls-files --others --ignored --exclude-standard` in the same view as above: every ignored file listed on its own, an ignored nested repository once with a trailing `/`, the state folder left out — and a line `nested-repositories: ` followed by a JSON list of the nested repositories it does not save, each with a trailing `/` (an ignored nested repository stays on the ignored line only, where it has always been recorded; it is checked like the others) — and a line `ignored-contents: ` followed by a JSON object mapping each watched ignored file to `[size, fingerprint]`. Watched means every ignored file except those inside a folder named `node_modules`, `bower_components`, `.venv`, `venv`, `__pycache__`, `.pytest_cache`, `.mypy_cache`, `.tox`, `.gradle`, `.next`, `.nuxt`, `.parcel-cache`, `.turbo`, `dist`, `build`, `target`, `coverage` or `.cache`, and files named `*.pyc`, `.DS_Store` or `Thumbs.db`. The fingerprint is `sha256:<hex>` of the file's bytes (of its target, for a link), or `hmac:<hex>` — HMAC-SHA256 of the same bytes with the key in `.vibe-to-engineering/fingerprint.key` (32 random bytes as one line of hex, made on first use, mode 0600) — when its lowercased name matches `.env`, `.env.*`, `*.env`, `*.pem`, `*.key`, `*.p12`, `*.pfx`, `*.keystore`, `*.jks`, `id_rsa*`, `id_ecdsa*`, `id_ed25519*`, `*credential*` or `*secret*`. A checkpoint from before the key recorded `mtime:<nanoseconds>` for those files; such a record, like a checkpoint that recorded no contents at all, is compared with nothing: `diff` and `restore` list the file as `unknown` — a change cannot be told — never as unchanged. A checkpoint without an `ignored-contents:` line is read through its `ignored-by-git:` line: each watched file it names, and each file inside a folder it lists as one entry on either list, counts as recorded with nothing known about its contents — `unknown` whatever it is compared with, another such checkpoint included. A checkpoint without one of these lines is read as recording nothing on it.
- **Labels:** lowercase letters, digits, `.`, `_` and `-`; starting with a letter or digit; at most 64 characters; no `..`; not ending in `.` or `.lock`.
- **Current state:** `diff` and `restore` snapshot the current files the same way, without creating a ref.

## 3. The bundled tool: scripts/checkpoint.py

Python 3.8 or newer, standard library only, plus git on the PATH. `checkpoint.py` is the command; the modules beside it each own one part of the job — `gitrun.py` (running git safely, the platform helpers), `nested.py` (nested repositories), `watched.py` (ignored files: watched, not saved), `treeview.py` (the tree view), and `platformgate.py` (the macOS-only execution boundary) — and `evidence.py` runs a check with its secrets masked, reading each secret file with `secretformats.py` (one reader per format) and `secretforms.py` (every form a value may be printed in). git is called with argument lists, never through a shell.

```
/usr/bin/python3 -IB <skill>/scripts/checkpoint.py --project <project> <command> …
```

| Command | Does | Writes |
|---|---|---|
| `create <label>` | snapshot the current files as checkpoint `<label>` | the store |
| `verify <label>` | write the checkpoint into an empty temporary folder on the project's disk and confirm that exactly its names come back, every file identical | a private staging directory on the same volume, removed afterwards |
| `list` | list the checkpoints with time, file count and commit | nothing |
| `diff <from> [<to>] [--patch] [--path <p>]…` | changes from `<from>` to `<to>` (default: the current files); moves shown as `R`; ignored files and nested repositories that disappeared listed as `gone`, and watched ignored files whose contents changed as `changed`, or whose change cannot be told (a checkpoint that recorded only a modification time, or nothing — on either side) as `unknown` | the private staging copy (unreferenced objects discarded) |
| `tree [<label>]`, `tree --current` `[--depth N]` `[--saved-only]` | tree of every file of a checkpoint (from the lists it recorded), or of the current files: ignored files, nested repositories and the tool's own folder marked where they sit, then the count of each kind. The default opens all saved levels. An explicit `--depth N` labels the view as shortened. `--saved-only` shows only the saved files | nothing |
| `extract <label> <folder>` | write a checkpoint's files into a new or empty folder outside the project | only that folder |
| `restore <label> [--apply]` | without `--apply`: what would change, or why it would be refused. With it: save the current state as `pre-restore-<time>`, prove it and `<label>` come back identical, refuse if anything checkpoints do not hold is in the way, then delete the files added since the checkpoint, write the checkpoint's files and confirm the result (G6) | the project — after approval only |

Exit codes: `0` success; `1` error; `2` usage; `3` differences found by `diff`, or covered files match on restore but ignored or nested data differs or remains unverified.

One case a restore cannot see in advance: it brings back older ignore rules under which a file that is ignored now would be in scope, and the checkpoint does not hold that file. The restore leaves the file untouched, its own check afterwards reports the difference as "did not complete", and the state from before is in the pre-restore checkpoint.

Before changing project files, restore compares both the saved-file state and the watched ignored-file fingerprints with the state recorded when preparation began. An ignored database change during preparation therefore stops the restore. After writing, it checks the original watched names again and reports changed contents as an incomplete restore. These comparisons cover the defined saved files and watched ignored files; they do not prove absence of reads, remote writes, or temporary changes between observations. Ignored contents are never backed up by a checkpoint.

Comparing with the current files uses an external staging copy. The live store retains the published checkpoints.

Labels used by the protocol: `00-baseline`, `00-baseline-checked`, `01-phase-1`, `02-phase-2` …, `NN-final`, plus the tool's own `pre-restore-<time>`. Failed-state labels carry the run, phase and attempt, for example `r2-failed-02-phase-2-attempt-1` then `r2-failed-02-phase-2-attempt-2`. A label can never be reused. Subsequent migrations also prefix their baseline, phase and final labels with the new run (for example `r2-00-baseline`).

The tool refuses to treat a home folder or a file-system root as a project, and refuses to extract into the project itself. It also refuses a state folder or store it cannot show to be isolated (G7), a folder it cannot read (G1), a nested repository holding unsaved work (G1) and a repository git refuses to open (G1) — each with a message naming what to look at.

An existing fingerprint key must be a regular file owned by this user, readable only by its owner, with a single name and no extended access list on macOS. The tool checks the opened file and its identity before accepting its bytes. If imported key permissions or identity are ambiguous, stop and resolve the state with the owner.

### Checkpoint publication

On macOS each store operation that can write holds an exclusive lock on the opened state directory. Git writes to a private staging copy on the same volume outside the project. A checkpoint becomes visible when the tool publishes its completed bare repository under `checkpoints.git`. An existing store is first moved to the reserved recovery name `.v2e-previous-checkpoints.git`. Both moves require an empty destination. If another directory appears, the tool refuses and preserves the displaced data. A changed directory or a busy lock is a reason to stop. Staging needs space for the store copies. Choose an external temporary directory on the project's volume when the system temporary directory uses a different volume.

If the reserved recovery directory remains after an interruption, preserve it and any current store and stop for owner-directed recovery before creating another checkpoint. The old store retains its labels. When the public name is empty, the owner can restore the intact prior directory under that name. When both names exist, establish which labels each contains before selecting the version to keep. Unreferenced objects produced solely for a diff are discarded with the staging directory.

### Resume a published checkpoint

After the store was published normally, an interruption can leave the ledger one step behind. First confirm the active plan approval and disposable project under [the backup stage](#6-create--verify-backup). Use `checkpoint.py list` and the ledger to identify the exact label expected for the current run, approved version and step. A label from an earlier run, revision or attempt cannot finish this one. If the timing, approval or identity is unclear, stop and explain what cannot be matched.

- **Verify the saved copy.** Never create an existing label again or substitute a different name. Verify each saved copy with `checkpoint.py verify <label>`. Compare today's files to the latest expected copy with `checkpoint.py diff <label>`. Both checks must exit 0. If either fails or any file differs, stop before writing a completion entry or changing files. Open the reply with the choice the owner can make, for example “You can keep these files where they are, or ask me to show you a revised move for [file].” Then show the discrepancy. Use that order for a disagreement about the phase or its checks as well.
- **Baseline.** When `00-baseline` exists but its entry is missing, record the verified original checkpoint and resume at the first missing baseline check or decision. Keep the actual counts and outstanding warnings. If the checks already produced `00-baseline-checked`, verify both saved copies, compare today's files against the checked label, and compare the two labels against the recorded changes caused by the approved checks. An unexplained difference or missing evidence stops recovery. Never take a fresh baseline over changed files.
- **Phase.** Require the current attempt's `PHASE n STARTED` entry and its approval. Compare `checkpoint.py diff <previous> <label>` with the approved changes and reference updates, including the ignored-file limits in section 7. Match every planned check to this attempt's saved evidence, counts and baseline result. Repeat missing verification under the check-batch rules, then confirm today's files still match the phase checkpoint. If results conflict, a check cannot be verified, or work differs from the approved phase, stop and report the discrepancy. Only after everything matches, append the missing evidence and completion entry once and wait for the next approval. If the expected phase label is absent, handle the unfinished phase under section 8.

## 4. Platforms

The contract and store format describe requirements for future implementations too. The current CLI checks its platform before project resolution, Git commands, or store writes. `--help` remains available everywhere.

- **macOS — the only permitted execution platform; still in development.** Earlier component reviews ran on macOS arm64 with Python 3.9.6. The full workflow exam and other release gates remain pending. The recovery code handles case-insensitive and normalization-insensitive names by matching the on-disk file identity; conformance tests cover case-only renames and decomposed names.
- **Linux — refused.** Native implementation work and a native release exam are required before enabling it.
- **Windows — refused.** Existing platform helpers do not establish support. Outstanding questions include link fidelity, executable-bit semantics, reparse points, file replacement while open, and long paths. In particular, the legacy Windows verification branch can accept a saved link restored as a plain file; the execution gate keeps that unvalidated branch out of this release.
- **Another implementation** must follow sections 1 and 2 exactly and pass both conformance tests and its native release exam before being enabled.

Run the full suite on macOS with the required reader-matrix dependencies. Targeted refusal tests may run elsewhere. Tests that bypass the platform gate on disposable fixtures exercise individual logic only and cannot certify another platform. Never run enrollment tests with the real user profile; isolate both `HOME` and `USERPROFILE` on Windows.

## 5. Investigating a break

1. Choose an unused label with the current run prefix, phase and attempt number, such as `r2-failed-02-phase-2-attempt-1`; increment the attempt after every new break, including a failed correction. Check `list`, then `create <failed-label>` — keep the broken state before anything else and record the actual label in the ledger.
2. `diff <last-good> <failed-label>` — every change since the last known-good checkpoint, using that same actual label. Add `--patch --path <file>` to see the lines of one file.
3. Re-run the failing check once: a failure that comes and goes is reported as such.
4. Tie the failure to specific changes. To test an idea, `extract` the last good checkpoint (or the failed one) into an empty scratch folder outside the project and try it there. If the scratch copy needs installed dependencies, point it at the project's own dependency folder; installing anything needs the human's approval.
5. Narrow it down: with many changes, apply half of them to a scratch copy of the last good checkpoint, check, and repeat on the half that fails.
6. Never undo changes in the project to investigate. Undoing is a restore, and a restore is the human's decision.

## 6. CREATE + VERIFY BACKUP

Before backup, baseline checks or Phase 1, require the owner’s explicit confirmation of a disposable project with synthetic secrets. Record their words under this version’s approval with state `DISPOSABLE FIXTURE CONFIRMED`, or append a `DISPOSABLE FIXTURE CONFIRMED` event after that approval when confirmation comes later. For older approvals, quote the owner’s existing confirmation if available. Otherwise remain at `PLAN ONLY`. Run `/usr/bin/python3 -IB <skill>/scripts/planstate.py --project <project> check-approval` on entry and resume. A refusal stops execution: the active run, visible version and current plan fingerprint must match. Runner enrollment is a separate decision by the human. Read [the recovery contract](#1-the-recovery-contract).

Follow [The migration map](migration-plan.md#the-migration-map) at plan approval before proceeding.

If the approved line ranges come from a file whose contents have changed, show which source, destination and phase are affected. Remeasure, present the revised plan and wait for approval before saving the baseline or starting the affected work.

Before step 1, the ledger holds an answer for every verification warning the plan presented: the covering check is in the approved plan version, or the owner accepted the gap. If one has no answer, create nothing: ask, and end with `AWAITING HUMAN APPROVAL`. A covering check that runs in step 3 and passes closes its warning; record that. One that fails is a failed check (step 5) and leaves its warning open.

On resume, first [reconcile any saved baseline or checked baseline](recovery.md#resume-a-published-checkpoint). Continue at the first unfinished step.

1. `checkpoint.py create 00-baseline`, then `checkpoint.py verify 00-baseline`. If either fails, stop: no migration without a verified recovery point. `create` refuses, for example, while a folder cannot be read or a nested repository holds uncommitted work; report what it names — resolving it is the human's decision.
2. Record the time and checkpoint name in the ledger. If the project uses Git, record its branch and commit using the guarded committed-object reads in INSPECT. Record the number of uncommitted changes only if it is independently established without Git reading working-tree content. Otherwise write `uncommitted-change count: not safely established`. The verified checkpoint preserves the covered files, including covered uncommitted work.
3. Run the plan's checks once through `evidence.py` as described in [Running a check batch](supported-checks.md#running-a-check-batch). The wrapper saves masked output in `.vibe-to-engineering/evidence/00-baseline/`. Record the results with numbers (tests found, passed, failed, skipped).
4. If running the checks changed project files (`checkpoint.py diff 00-baseline`, ignored files it reports `changed` included), record which files and create `00-baseline-checked`. Files the checks rewrite by themselves are not unplanned changes in later phases.
5. Stop if any check failed. Also stop if the checks cannot prove the application works, unless the plan begins with a safety-net phase that adds exactly that proof. When you stop, report the baseline, ask whether to continue with "no new failures" as the bar or to fix it separately first, and end with `AWAITING HUMAN APPROVAL`. If the human approves continuing, record in the ledger every check that fails at the baseline, with its numbers: these are the approved baseline failures, and they stay visible to the end (sections 7 and 9).
   When a failing check is the covering check of a verification warning, the stop report names that warning beside it and says that continuing leaves the behavior both unverified and failing today. Continuing then needs the human's words on the warning as well. With them, the check is an approved baseline failure and its warning is accepted, recorded as `ACCEPTED BY OWNER — covering check fails at the baseline`: the phase that changes that behavior may start. Without them the warning stays open and blocks that phase — ask. Report what the owner actually decided. While the warning is open, every report shows the check's real `FAIL` with its numbers and `Verification Warning: OPEN`. Only after the owner's explicit acceptance do reports show `Verification Warning: ACCEPTED BY OWNER`, and only then does the final outcome carry a `Not verified` line for it, beside the check's `Still failing` line. Write `FAIL — no new failures` only for a later run that matches the approved baseline failure; the baseline run itself is `FAIL`. Only a later fresh pass of that check closes the warning.
6. If everything passed, start Phase 1 — the plan approval covers it.

| When an answer is needed | First sentence to adapt |
|---|---|
| Permission to try the moves | “To try moving files, I need a copy you can throw away, with made-up keys and no real data.” |
| A check fails or leaves something untested | “You can pause here, or let the moves continue with [actual problem] still present.” / “You can ask for a check of [behavior], or continue knowing it hasn’t been checked.” |

| Decision | Observed facts (alternatives separated by commas) | Action | Instructions |
|---|---|---|---|
| Baseline check | wrapper 0 and nonzero child exit, wrapper 0 and child signal | Record FAIL and continue | Complete the baseline under [Running a check batch](supported-checks.md#running-a-check-batch). |

## 7. PHASE n — one per approval

On entry or resume, run section 6’s `check-approval` before changing files. Before starting, confirm all of these; if one fails, stop and report:

- the human explicitly confirmed this project is disposable and it uses synthetic secrets;
- the plan's fingerprint equals the approved one (otherwise the plan changed and needs approval again);
- the bundled standard version and source commit still match the plan (otherwise stop and propose
  a revision; never silently substitute a newer installed standard);
- the project equals the last checkpoint — `checkpoint.py diff <last>` reports no changes (otherwise someone changed it while you waited: show the changes and ask);
- no open `VERIFICATION WARNING` names behavior this phase changes (otherwise ask: close it with the check, or accept the gap — [verification rules](migration-plan.md#3-verification-proving-behavior-is-preserved));
- the human approved this phase (for Phase 1: the plan approval).

The comparison with the last checkpoint above is for a phase about to start. When the ledger already says `PHASE n STARTED`, [reconcile the phase checkpoint](recovery.md#resume-a-published-checkpoint) first. Never start the same work again because its completion entry is missing.

Add `PHASE n STARTED` to the ledger, then:

1. State the phase's scope in a few lines.
2. Make only this phase's planned changes, then update every reference to what it moved or renamed: imports, paths in configuration, scripts, build files, CI, documentation.
3. Run the plan's checks through `evidence.py` (into `evidence/NN-phase-n/`) using [Running a check batch](supported-checks.md#running-a-check-batch) and compare them with the baseline: everything that passed then passes now, the number of tests is not lower, and the smoke run behaves the same. A check that still fails under an approved "no new failures" bar is reported as `FAIL — no new failures (<numbers>; the same failures as the approved baseline)`, never as PASS.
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

Follow [The migration map](migration-plan.md#the-migration-map) to refresh it as the ledger changes.

**The only fix allowed inside a phase:** while doing steps 2 and 3, you may use the build, type checker and tests to find references you missed, and fix exactly those — the error names a path or name this phase changed, and the fix points it at the new one. Anything else is a break.

| When an answer is needed | First sentence to adapt |
|---|---|
| Next phase, corrective phase or final review | “Your yes lets me [move these particular files / draw up this repair / check the finished folders].” |

## 8. When something breaks

A break is: a failure that is not a missed reference to this phase's own change; a failure you cannot explain; a fix that would change behavior, touch a file outside the phase's scope, alter a test's expectations, skip or delete a test, loosen a check, or need a restore; the same check still failing after two rounds of reference fixes; or a phase found half-done when resuming.

1. Stop changing the project.
2. Choose an unused failed-state label with the current run prefix, phase and attempt number (for example `r2-failed-02-phase-2-attempt-1`); increment the attempt for every new break, including a failed CORRECT. `checkpoint.py list` confirms it is unused. `checkpoint.py create <failed-label>` — keep the failed state and record its actual label in the ledger.
   When an approved CORRECT fails, append `CORRECT failed: <failed-label>` to its failure entry. For the current run and phase, count each distinct attempt once from the ledger. In older entries, match each CORRECT approval with its failed result. If the count is unclear, report it as unknown, name the missing evidence and wait before offering CORRECT. The initial phase failure does not count. Only an approved plan revision changing this phase's approach resets the count: append `Corrections reset: phase <n> — v<version> — <changed approach>` under that approval and count subsequent failures. A new reason, a restore or a RETRY MIGRATION of the same phase keeps the count.
3. `checkpoint.py diff <last-good> <failed-label>` — everything that changed since the last known-good checkpoint; use that same actual label in every report and investigation command.
4. Find the root cause: read the failure output and tie it to specific changes in the diff. If a child check failed and the batch reached its end normally, re-run the failing check once to investigate repeatability. A stopped batch goes straight to its [report](supported-checks.md#running-a-check-batch). Test ideas in a scratch copy (`checkpoint.py extract <label> <empty folder outside the project>`), never by undoing things in the project.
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

6. Do exactly the available transition the human chose ([Stop, restore, correct, retry](../SKILL.md#stop-restore-correct-retry)) and record it in the ledger. After a CORRECT, repeat the phase verification using [Running a check batch](supported-checks.md#running-a-check-batch). The architecture check counts the approved correction as planned. A RESTORE never completes the phase, and nothing moves on after it without a RETRY MIGRATION approval.

**Restoring is never automatic.** `checkpoint.py restore <label>` only shows what it would change. Run it with `--apply` only after the human approves that restore. Before it changes anything, it saves the current state as a new checkpoint and proves that this checkpoint and `<label>` both come back byte for byte; it refuses, changing nothing, when either does not, or when the restore would overwrite or remove something no checkpoint holds (files git ignores, nested repositories, a folder holding them). Report a refusal as it is and stop. After a restore, run `checkpoint.py diff <label>` and the plan's checks under [Running a check batch](supported-checks.md#running-a-check-batch), then choose the matching form and stop:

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

| When an answer is needed | First sentence to adapt |
|---|---|
| A move failed | “Stopping leaves the files as they are, restoring puts the covered files back to [saved point], and approving [specific repair] lets me try it and check again.” Offer only the choices still available. |
| After restoring or correcting | “Your yes lets me try [named phase] from [saved point / current files].” |

| Decision | Observed facts (alternatives separated by commas) | Action | Instructions |
|---|---|---|---|
| CORRECT | 0 failed attempts, 1 failed attempt | Offer an in-scope correction | Propose it only when the evidence supports it. Wait for approval. |
| CORRECT | 2 or more failed attempts | Recommend STOP or named RESTORE and wait | Leave the failed state in place until the human decides. |
| Correction count | new session, different failure reason, RETRY MIGRATION of same phase, revision leaves this phase's approach unchanged | Keep count | Read the phase's ledger history in section 8. |
| Correction count | approved revision changes this phase's approach | Record reset for this phase | Name the approved version and what changed. |

## 9. FINAL REVIEW

When the owner must decide, use the first-sentence rule under [Human gates](../SKILL.md#human-gates) and the examples for [a corrective phase](#7-phase-n--one-per-approval) or [a check that leaves something untested](#6-create--verify-backup).

After the human approves it, use [Running a check batch](supported-checks.md#running-a-check-batch) for the review's checks:

1. **Identify the reviewer.** When a separate agent is available, give it only the approved plan and the project. It reads, runs the checks and makes the comparison below. If the builder is the only agent available, redo INSPECT from scratch before reading your own phase notes. Record who built the migration and who actually performed the review.

   Include this sentence in every final report: “vibe prepares your folders. It does not check your code for mistakes or security problems.”

   Include the applicable line with every final report, including a blocked review. Replace the names and checks with the actual record.

   | Who performed the review | Line to include |
   |---|---|
   | A separate reviewer | `Review: INDEPENDENT — built by <builder>; reviewed by <reviewer>; checked: <actual checks>` |
   | The builder alone | `Review: BUILDER SELF-CHECK — built and checked by <builder>; independent review pending; checked: <actual checks>` |

2. Compare the APPROVED TARGET TREE with the ACTUAL FINAL TREE (`checkpoint.py tree --current`), marked lines included — an ignored file or nested repository that moved or disappeared is a difference too. Every difference must be covered by an approved plan revision; anything else is a finding.
3. Verify: responsibility boundaries and dependency direction as designed; no dependency added or removed unless planned (compare the manifests and lockfiles with `00-baseline`); the build; the tests (none fewer than at the baseline, no new failures); the smoke run behaves as at the baseline; every ignored file and nested repository of `00-baseline` still there and unchanged, apart from files the checks rewrite (`checkpoint.py diff 00-baseline` reports none `gone` or `changed`); no migration remnants (unintended live references to old paths, temporary shims not meant to stay, empty folders, backup or scratch files, migration notes left in code); documentation that describes the structure matches it — above all the record the documentation phase wrote: every folder and file it names exists and holds what it says, and a mismatch is a finding. If the human declined the record, say that the project holds none.
4. Review the final folder structure: reload [standard alignment](standard-alignment.md)
   and `references/engineering-standard.md`, using the approved plan's standard version, tree and
   overrides. Check the same applicable placement and boundary rules used to design the target. Confirm each file-size review decision against the finished files and their actual jobs.
   A Material structural finding that the migration left or introduced blocks completion. Report
   unrelated unmet standard duties separately; do not expand the approved migration to implement them.
5. Blocking findings: report them and propose a corrective phase as a plan revision — new version, new PDF, new fingerprint ([revising an approved plan](migration-plan.md#6-revising-an-approved-plan)) — and end with `AWAITING HUMAN APPROVAL`.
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

For every completion, [hand the work back](migration-plan.md#hand-the-work-back).

In the final outcome entry, record `Baseline checkpoint: <actual label>` and `Final checkpoint: <actual label>` on separate lines, keeping the run prefix and all exception details. Then run `/usr/bin/python3 -IB <skill>/scripts/migration_evidence.py --project <project>` with the same private name map if supplied. The evidence page compares the stored baseline and verified final checkpoint. Its on-disk check requires the final checkpoint’s file identities and metadata to match, so even a timestamp-only change can prevent publication. Older baselines work; final checkpoints made before this evidence mechanism lack that proof. On a print failure, share the evidence HTML and the reported `Evidence page: NOT CREATED — <reason>`. Keep the recorded outcome and approved plan intact.

| Decision | Observed facts (alternatives separated by commas) | Action | Instructions |
|---|---|---|---|
| Final review | all required checks passed and warnings closed | ALL GREEN | Use the section 9 evidence and report format. |
| Final review | approved baseline failures only, approved failures and accepted gaps | COMPLETE WITH APPROVED BASELINE FAILURES | List each exception, including every accepted gap. |
| Final review | accepted gaps and all required checks passed | COMPLETE WITH ACCEPTED VERIFICATION GAPS | List each accepted gap. |
| Final review | blocking finding, open warning | AWAITING HUMAN APPROVAL | Use section 9 steps 5 and 6. |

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
