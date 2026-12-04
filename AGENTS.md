# Maintaining vibe-to-engineering

Read the [scope and operating limits](skills/vibe-to-engineering/SKILL.md) before changing the package. It inspects folder structure on macOS. A real project can receive a plan and its approved map. Moving files requires explicit confirmation of a disposable copy with made-up keys.

The [README package map](README.md#repository-layout) names each program and template. The installable package lives in `skills/vibe-to-engineering/`. Tests and validation tools live in `tests/`.

- For the stage reading order and owner decisions, start at `SKILL.md`. Follow the plan guide for design through approval, the recovery guide for migration and final review, and the supported-checks guide when running checks.
- For approval and resume, start with `planstate.py` and `mapledger.py`. `plan_entries.py` reads the saved plan used by these commands. `project_state.py` guards access to the project and its state folder. `state_records.py` owns locked reads and publication, including final-checkpoint receipts.
- For map changes, `map_allocation.py` checks assignments of source lines and `map_layout.py` builds the pages. `render_map.py` coordinates publication. See the [README test map](README.md#tests) for the shared fixtures, approval checks, print tests and import checks.
- For recovery and verification, start with `checkpoint.py` and [the recovery contract](skills/vibe-to-engineering/references/recovery.md). For check output and masking, start with `evidence.py` and [the output contract](skills/vibe-to-engineering/references/emission-boundary.md).
- For the bundled standard, follow [the refresh procedure](skills/vibe-to-engineering/references/standard-alignment.md#maintaining-this-bundle). The plan records which version governs a migration.

Run `python3 -B tests/run_validation.py --scope portable` for the portable checks. Follow [the native test instructions](README.md#tests) for the full macOS run with pinned readers and a browser. Record actual runs in [TEST-EVIDENCE.md](TEST-EVIDENCE.md) and user-facing changes in [CHANGELOG.md](CHANGELOG.md).
