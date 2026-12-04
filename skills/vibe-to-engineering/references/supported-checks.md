# Supported checks — the NEW-5 stage-1 registry (D6)

This document is the registry of record for the supported-check set. A check launched through
`scripts/evidence.py` runs only when its runner is in the supported set below **and enrolled for this user**
(A2, R2-F5): the executable the command resolves to — under the launch's own working directory, so a
relative path is judged where it will actually run — must exist, be executable, match a supported final name
after links resolve, and then match the user's enrollment registry
(`~/.vibe-to-engineering/runners.json`): the resolved path must be the enrolled path and the bytes there must
hash to the enrolled SHA-256. Routine validation never executes the candidate — the pre-A2 per-run profile
probe was itself the R2-F5 defect: it gave untrusted candidates execution privileges, and the launch that
followed was not pinned to the probed bytes. `evidence.py`'s gate implements this list exactly, and
`tests/test_check_registry.py` proves the gate and this list agree. A check under any other runner, under a
runner named on the quarantine list, under an unenrolled runner, or under a runner whose identity moved or
changed since enrollment is **refused before execution** (exit 2): it was never revalidated under the
constructed environment, and an unvalidated check is unsupported. A quarantined runner re-enters the
supported set only by passing the same four-part revalidation again, with its evidence added here.

The development release is **macOS-only**. Evidence execution and runner enrollment refuse Linux,
Windows and other platforms before project/registry access, scratch creation or a probe. The presence
of historical cross-platform helper code does not establish support; native implementations and release
exams remain roadmap work. Help is read-only and remains available on every platform.

## Contents

- [Runner enrollment (A2)](#runner-enrollment-a2)
- [Revalidation evidence](#revalidation-evidence-2026-09-27-under-the-constructed-environment-of-stage-1)
- [Rules this registry lives by](#rules-this-registry-lives-by)

- [Running checks](#running-checks) and [running a check batch](#running-a-check-batch)

## Runner enrollment (A2)

Enrollment is the only way a runner enters the registry, and it is a deliberate human act — there is no
automatic enrollment and no automatic re-enrollment:

1. `/usr/bin/python3 -IB <skill>/scripts/evidence.py --enroll-runner <runner> [--with-path /abs/dir]…` resolves the candidate the
   same way the gate does (an absolute path, or a name on the system folders plus the given `--with-path`
   folders, links resolved, kind judged by the resolved final name), and refuses anything that is not a real
   executable **binary** of the supported platform (Mach-O on macOS — a script under a runner's name is
   refused without ever being run, so a lookalike's payload cannot act even during vetting — final-review R1).
2. The tool discloses the resolved path, size and SHA-256, the pin mode, and the one probe it will run.
3. Only the typed approval word runs the disclosed probe — the profile answer each runner below, checked but
   never shown, Node held to the version bounds — and records the identity. The bytes are hashed again after
   approval, and a probe copy's own reading must also match the approved size and hash before it can execute.
   The agent never supplies the approval word itself — not typed, not piped, not through stdin by any means;
   the human runs the command and types it.
4. Each entry records a pin mode. **pin: path** requires the file and **every ancestor**, checked from `/`
   downward with no-follow opens, to be root-owned, without group/other write bits, without an extended ACL,
   and unwritable by the current user. The chain is checked again after approval and on every routine run;
   an old path entry whose protection cannot be proved refuses and requires manual re-enrollment. A sandbox
   denying `os.access` is not sufficient proof. This conservative rule admits the measured `/bin/sh` and
   Command Line Tools Python under `/Library`; it rejects the admin-writable `/Applications` ancestor of
   this Mac's Xcode Python. The macOS ACL check uses the standard library's `ctypes` to read native metadata,
   never executes the candidate, and refuses path pinning on an ACL, a read error or an unverified platform.
   **pin: copy** for any other location: the launch is a private copy written from the very bytes just hashed,
   inside the run's scratch root. A candidate with neither pin mode is refused: SIP platform binaries cannot
   be copy-executed, and a framework executable can depend on its original location. No installation's name
   alone grants path pinning, and nothing automatically changes an existing registry entry's pin mode.

A moved runner (the command resolves elsewhere than the enrolled path), a changed runner (the bytes no longer
hash to the enrolled SHA-256) and a malformed registry all refuse before the check runs; the remedy named is
manual re-enrollment, never an automatic one. Enrollment is **not** protection against an attacker who
controls the user's account — such an attacker can rewrite the registry itself; the guarantee inside that
boundary is that the bytes launched are the bytes enrolled, exercised by `tests/test_final_review_r2.py`
and `tests/test_a2_corrective.py`: an
unenrolled candidate is never executed by routine validation, approval binds to the disclosed bytes, a
successful check launches bytes whose hash equals the enrollment record, and replaced binaries, retargeted
symlinks and swaps between validation and launch cannot substitute another program.

Every check and enrollment probe retains its private scratch root outside the project, initially mode
0700. Its allocation path is reported with a sensitive-output notice; check evidence includes the same
governed path. No automatic deletion occurs, including on refusal or failure. Final validation checks
the root's identity and private mode without changing it. Listing is allowed; only the human deletes
retained data. Record the reported path with the check in the migration ledger, preserving any masking.

At enrollment, one open runner supplies both the executable header and the bytes hashed for
disclosure. Each subsequent hash or private copy verifies the header from that same read. An
incomplete update refuses before its bytes can be probed or launched.

The registry lives in the current user's real home directory. Its directory chain must use plain
directories. macOS's native `/tmp` and `/var` aliases are recognized. The home, registry directory
and existing registry file must belong to the current user and disallow group or other writes.
The registry directory and file must have no extended ACL, and the file must have one name.
Enrollment checks these conditions before disclosure,
rechecks the admitted directory identities when saving, and serializes updates to the same folder.

The registry is UTF-8 JSON with integer `version: 1` (booleans and floating-point values are not schema
versions) and a `runners` object. Bad encoding, JSON or required entry types refuse with exit 2, a manual
remedy, no check/evidence and no registry rewrite. Native ACL semantics are documented in Apple's
[ACL implementation](https://github.com/apple-oss-distributions/Libc/blob/main/posix1e/acl_file.c):
`acl_get_fd` reads an open object; absence is reported through `filesec_get_property`, not a pathname lookup.

The supported set (the gate's table, one kind per runner; the profile each must answer at enrollment):

- **python** — resolved final name `python3` or `python3.<minor>` (any CPython 3 the check's constructed PATH
  resolves; measured: 3.9.6, the macOS system Python). Probe: `-I -c "import sys; print(sys.version_info[0])"`
  must answer `3`.
- **sh** — resolved final name `sh` (measured: `/bin/sh` = bash 3.2.57 — the version the literal `.env`
  boundary's shell evidence is measured against, `references/env-boundary.md`). Probe: `echo ${BASH_VERSION:-none}`
  must answer a bash **3.2** version — any other shell (dash, later bash) is a different profile than the
  boundary was revalidated against and refuses loudly.
- **node** — resolved final name `node` (measured: v20.20.2; the `.env` reader profiles are version-bounded by
  the boundary's claimed reader set: Node v20.7–v26.10 and npm dotenv v0.4.0–v18.0.4). Probe: `--version` must
  answer a version within those bounds.

Quarantine list: **empty** (no runner failed revalidation).

A plan's check names its runner explicitly (`python3 -m pytest …`, `sh <project>/scripts/test.sh …`, `node …`), never a
bare project command (`npm test`, `./run.sh`, `make`): those resolve to runners outside the set and are
refused. A project check that cannot run under a supported runner is not run until it passes revalidation —
the human decides, per the plan rules.

## Revalidation evidence (2026-09-27, under the constructed environment of stage 1)

Each runner below completed the four-part revalidation (D6): (1) environment-dependency enumeration,
(2) absence behavior, (3) throwaway-data routing with masking, (4) boundary-invariant regression checks.
Evidence for parts 2–4 is the named tests in the suite (`python3 -m unittest discover -s tests` — 179 tests,
OK, run 2026-09-27 with the gate and the R1 corrective in place), each of which runs real checks through
`evidence.py` under the constructed environment. The 2026-09-28 A2 corrective (R2-F5) changed the gate's
mechanism — enrollment identity plus hash-only validation, the profile probe moved to enrollment, the launch
pinned to the enrolled bytes — without changing the supported set or any profile; its regressions are
`tests/test_final_review_r2.py`, and every test below now runs with the suite's runners enrolled into an
isolated test HOME (`tests/enrolled.py`), never the real per-user registry.

### python

1. **Enumeration.** A CPython check can consult: the `PYTHON*` startup and steering variables (`PYTHONPATH`,
   `PYTHONHOME`, `PYTHONSTARTUP`, `PYTHONDONTWRITEBYTECODE`, `PYTHONWARNINGS`, …) — all D3-prohibited
   (`PYTHON*` is never inherited and never admitted via `--env`); `HOME`, `PATH`, `LC_ALL`, `LANG`, `TZ` — all
   synthesized by the profile; on macOS the runtime-added `__CF_USER_TEXT_ENCODING` — pinned into the mapping
   (Gate-2 clarification); `__PYVENV_LAUNCHER__` is set by a framework build's own `main()` after launch,
   child-side, outside the boundary. Bytecode caches are governed by the check's own `-B` flag
   (`PYTHONDONTWRITEBYTECODE` can never be declared — D3).
2. **Absence.** With every inherited name absent, CPython starts cleanly — `test_a_check_inherits_nothing_but_
   the_constructed_environment` runs a check under a deliberately hostile parent environment (function
   definitions, proxies, wrong `HOME`/`TMPDIR`) and the child sees exactly the constructed mapping.
3. **Throwaway routing.** `test_a_check_is_pointed_at_throwaway_data` and
   `test_a_name_the_env_flag_gives_the_check_never_stops_the_run` (tests/test_evidence.py): the check reads
   only the declared throwaway values, and every declared value is masked in the evidence.
4. **Boundary invariants.** The whole suite, including the Round-9 controls and the B4 / skipped DEL/SOH byte
   outcomes (tests/test_evidence_readings.py), green under the new boundary.

### sh

1. **Enumeration.** A shell check can consult: `ENV`, `BASH_ENV`, `SHELLOPTS`, `BASHOPTS`, `BASH_FUNC_*` — all
   D3-prohibited, so absent: no startup file is read, no function is inherited (B1 is eliminated by
   construction); `HOME` — synthesized, so `~` resolves to the run's scratch home; `PATH` — synthesized plus
   governed `--with-path` folders only; `LC_ALL`/`LANG` — fixed (locale-decided values stay refused by the
   reader model); `IFS`, `CDPATH` and the shell's own variables (`RANDOM`, `SECONDS`, …) — absent, and the
   reader model refuses a file value that would depend on them.
2. **Absence.** The suite's shell checks source `.env` files under `/bin/sh` with nothing inherited
   (tests/test_evidence_readings.py, tests/test_env_literal.py); a `.env` file is admitted only inside the
   literal boundary (`references/env-boundary.md` — literal assignments, no references or expansion), and
   anything outside it refuses before launch, loud failure, never silent. (The stage-1 reader-model wording
   here predates the boundary; the model is superseded, the refusals retained and widened.)
3. **Throwaway routing.** Declared `--env` values reach the check and are masked wherever printed
   (tests/test_evidence_stage1.py, `test_a_declared_value_that_wins_a_reading_is_masked_as_the_winner`).
4. **Boundary invariants.** The literal boundary's own proofs — the grammar tests, the brace regression and
   combination tests (tests/test_env_literal.py), and the differential matrix over every claimed reader
   (tests/test_literal_matrix.py) — plus the retained refusal regressions (bad-substitution, unclosed-quote,
   DEL/SOH kept-byte, BOM), all green. (The inheritance-era STALE rule is gone with R1: no inherited function
   can stand in for a command under the constructed environment.)

### node

1. **Enumeration.** A Node check can consult: `NODE_OPTIONS` — D3-prohibited; `DOTENV_CONFIG_*`, `DOTENV_KEY`
   — D3-prohibited (`DOTENV_*`), so `.env.vault` can never be decrypted and a recognized `.env.vault` is
   always refused; `NPM_CONFIG_*` — D3-prohibited (case-insensitive); the proxies — D3-prohibited; `NODE_ENV`
   — absent unless declared (old npm dotenv's `.env.$NODE_ENV` second file is a recognized secret file under
   `.env.*`, masked regardless); `HOME`, `PATH`, locale, `TZ` — synthesized.
2. **Absence.** With nothing inherited, Node's loaders take the file's own values — and a `.env` file is
   admitted only inside the literal boundary, so every admitted value is the one decode the claimed readers
   agree on. A file whose keys only some loader would read (quoted, tabbed or space-bearing names, colon
   separators, bare lines) refuses before launch — NODE-PRECEDENCE is superseded by the boundary
   (tests/test_evidence_node.py, the supersession record in `references/env-boundary.md`).
3. **Throwaway routing.** A declared name a Node loader would keep over the file's is masked as the winner
   (tests/test_evidence_stage1.py).
4. **Boundary invariants.** The claimed Node reader set — v20.7.0, v20.20.2, v22.0.0, v22.16.0, v24.21.0,
   v26.10.0, and npm dotenv 0.4.0–18.0.4 — is exercised live over the admitted corpus in
   `tests/test_literal_matrix.py`, every decode proven inside the masked set.

## Rules this registry lives by

- The set changes only by owner decision, and an entry changes only with its four-part revalidation evidence
  re-executed and recorded here.
- Failure of one runner's revalidation quarantines that runner (move its entry to the quarantine list with the
  reason); it never weakens the boundary and never blocks stage-1 acceptance by itself. Failure of a boundary
  invariant blocks stage-1 acceptance.
- The run's exit status is the wrapper's own namespace, never the check's (owner decision 5.3, R2-F6): 0 the
  check ran and its evidence was produced — never "the check passed"; 1 a wrapper operational failure; 2 a
  pre-launch refusal (nothing ran, no new evidence) — the refusals this registry defines are all of that
  kind; 3 a post-launch integrity failure (the check ran). The check's own exit code or signal is recorded
  with the run as data, and a caller judges a required check by that recorded outcome. The final stderr
  line retains wrapper/launch/evidence/child facts even when literal outcome text collides with a protected
  value; decode with `emission.read_result` and require agreement with the process status. Missing or
  invalid results are unverified. See `references/emission-boundary.md` for the format and caller contract.
- Platform scope: this registry is revalidated on macOS only. No other platform is claimed (the Windows
  requirements recorded in the stage-1 design contract §13 stand; the Windows name-handling corrective in
  `childenv.py` is structural, verified by unit tests only — never natively — and does not change that scope).

## Running checks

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

| When an answer is needed | First sentence to adapt |
|---|---|
| Checks need a program | “Allowing [program] lets me try it once and remember this copy so I can use it for [named checks].” |

| Decision | Observed facts (alternatives separated by commas) | Action | Instructions |
|---|---|---|---|
| Check batch | wrapper 1, wrapper 2, wrapper 3, missing record, invalid record, status mismatch | Mark remainder NOT RUN and report | Follow [Running a check batch](#running-a-check-batch). |

For the literal .env boundary, read [the admitted and refused forms](env-boundary.md).
