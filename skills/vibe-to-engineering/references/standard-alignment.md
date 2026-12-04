# Shared engineering standard

Use this reference in DIAGNOSE, DESIGN TARGET ARCHITECTURE and FINAL REVIEW.
The standard decides where each job belongs, what it may depend on and when it earns its own place.
Vibe weighs the evidence and risk, applies its four-part verdict, and governs approvals and recovery.

## Pinned source, available offline

This package carries engineering standard **1.22.0**, from
`workspace-labs/software-engineering-build-standard` commit
`9c9f1079c66f8e417fffe7d2f987293aa256d128`.

- [Standard entrypoint](build-standard/standard.md) — the upstream instructions, preserved byte for byte
  under a different filename so this resource cannot be discovered as a second skill. One
  change is made to the bundled guides so their links work offline: a link to `../SKILL.md`
  points to `../standard.md`. The manifest records that rewrite and both hashes of each file
  it touched.
- [Layout map](build-standard/references/layout-map.md) — responsibility homes and the moment each is due.
- [Project-tree chooser](build-standard/references/trees/README.md) — ten staged project families.
- [Source manifest](build-standard/source.json) — source paths and SHA-256 for every bundled document.
- [Upstream licence](build-standard/LICENSE).

Read the entrypoint, layout map and chooser. Then read the matching family tree(s), plus only the
conditional guides earned by the project's existing responsibilities. A desktop app, CLI,
website, webapp, API, mobile app, library, AI service, data pipeline and monorepo have
different shapes; do not manufacture a second deployable or turn examples into empty scaffolding.
An Agent Skill keeps its instruction-package layout, as the coverage guide explains.
Use the AI tree alongside the host tree only for an existing feature that calls a model.
A project with no matching example tree — a game, for instance — is still judged: use the layout
map and the conventions of its engine or framework, record "no example tree" as the tree
selection in the plan, and never force it into another family's tree.

The bundle is self-contained. Do not fetch a newer standard, install a sibling skill or choose
whichever installed copy happens to be newer. If the pinned resources are missing, inconsistent
with the manifest or unreadable, report the missing evidence and stop before designing a target.
Do not guess from memory or silently fall back to the old criteria alone.

## Apply the standard within migration scope

1. **Inspect first.** Identify the actual project type, framework, size, features and runtimes.
   Reuse its approved scope, architecture and decisions. Owner instructions and project-specific
   rules take precedence, followed by framework conventions; explain conflicts to the owner.
2. **Diagnose with evidence.** Use [C1–C16](engineering-standard.md) to establish structural
   harm and migration benefit. Cite the applicable upstream rule IDs (§) where relevant.
   Use the standard’s finding type (§29) and vibe’s Material or Minor impact where each helps
   explain the decision. Keep the finding’s original ID and apply vibe’s four-part verdict.
3. **Map existing responsibilities.** For each proposed move or split, record the finding ID,
   target home, applicable due-at trigger and any accepted override. Preserve a healthy existing
   home. A tree mismatch alone is never a Material finding.
4. **Keep broader work separate.** Rules about security, reliability, services, accessibility,
   privacy, release or testing may expose real unmet duties. Report those plainly. They do not
   authorize new features, new services, changed dependencies, changed data, bug fixes or altered
   product behavior inside a structural migration. Keep structural corrections and the approved
   characterization safety net in the plan; let the owner decide other work separately.
5. **Use the same basis throughout.** For a new plan, the plan and ledger name version 1.22.0, the source commit,
   selected tree guides and project overrides. The final reviewer uses that approved basis,
   checks every changed responsibility against it and verifies the actual target tree.

Read the platform-services guide when existing jobs, realtime, storage, notifications, payments,
webhooks, search or other services need a structural home. Their existence earns the relevant
rules; an example folder is never a reason to add the capability. The data, frontend, backend,
lifecycle and coverage guides apply by the same due-at rule, within the migration boundary above.
For an existing mail flow, trace where the project builds and sends its messages when mapping that responsibility.
This skill's stricter read-only planning, data protection and approval rules still govern execution.

## File size has one home

Read [§7 of the bundled standard](build-standard/references/architecture-and-boundaries.md#file-size-alarms) at diagnosis, when estimating the target, and after the move. Keep measuring and estimating every file that can be counted. Apply the engineering review to hand-written code, tests and styles. Documents, generated files, lockfiles and pure data stay in the inventory and are exempt from this review.

Use the finished size. From §7’s review band onward, list the jobs with line ranges when the change adds a job, materially grows the file or reveals a dependency that affects the work. Check a new file when finished. Moving a file intact with the same jobs and dependencies does not trigger a review. An earlier review still holds if the file only grew within the same job.

At the first crossing of §7’s written-reason threshold, even a previously reviewed file needs a reason to stay whole. Put that reason at the top of the file or, if it cannot take comments, in the existing plan, debt register or handoff. If a requested file count or size would separate the wrong jobs, stop before editing. Show the requested limit, the jobs and their line ranges, and how you recommend grouping them. Wait for the owner’s decision.

## The plan is the owner's decision

The plan states what the agent will do: exact files and boundaries, intended target, phase order,
checks and pass criteria, protected files and recovery limits, risks and the documentation left
behind. Show the current tree and target tree in the PDF and explain the practical benefit.

After presenting the plan, end with `AWAITING HUMAN APPROVAL` and wait. Approval alone records the presented version and generates its map. Before backup, baseline checks or Phase 1, the owner must separately confirm a disposable project with synthetic secrets. On entry and resume, run section 6’s `check-approval` against the current plan and active ledger. Runner enrollment requires the human’s own separate decision.
Approving an inspection, asking for a plan, or saying "go" before the plan exists is not that
approval. A requested revision gets a new plan version and fingerprint and comes back for approval.
Each later phase and final review keeps its existing approval gate. Record approval in the ledger;
do not start checks or change code while merely waiting for the answer.

## Maintaining this bundle

Update the snapshot only as an explicit skill-maintenance change, never during a project migration.
Take the upstream standard entrypoint and its complete reference tree from one reviewed commit,
and keep their bytes intact, with one exception that must be carried forward on every refresh:
in the bundled guides, rewrite each link target `](../SKILL.md` to `](../standard.md`, because
the entrypoint is bundled under that name. Without it those links break offline. Include the
licence and regenerate `source.json` with the `link_rewrite` record and, for each file the
rewrite touched, both `sha256` (bundled) and `upstream_sha256`.
Update this router, package version, changelog and plan guidance together. Run the package and
portable checks and independent agent exercises; record what was actually observed.

A migration already approved under an older bundle keeps its recorded basis. If that bundle is
no longer available, stop and propose a revised plan for the new one. Never silently change the
criteria in the middle of an approved migration, and never describe tests of this instruction
update as approval or release of the whole migration runtime.
