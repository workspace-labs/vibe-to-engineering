---
name: software-engineering-build-standard
description: "Use when writing or changing code in a software project: adding or extending a feature or command, starting a new application or project, refactoring or reorganizing a repository, changing architecture, persistence, databases, data models, state or target platforms, organizing tests or tooling, reducing technical debt, or reviewing engineering quality. Sizes the work as tiny, substantial or architectural and builds in module and state ownership, dependency direction, data contracts, tests, documentation and Git hygiene from the start, without over-engineering; tiny fixes get no ceremony. Not for explanation-only questions or mechanical documentation or copy edits. Explicit task scope, project-specific instructions, accepted ADRs and owner decisions take precedence."
---

# Software Engineering Build Standard

Standard version: 1.22.0

Never build software first and organize it later. Architecture, repository structure, module ownership, dependency direction, testing, documentation, Git hygiene, maintainability and extensibility are part of implementation from the beginning. Working code with poor engineering structure is not complete.

Professional engineering is not maximum abstraction, excessive folders, unnecessary interfaces, premature frameworks or fashionable patterns. The architecture must be proportional to the actual product.

**Goal (§65):** the software works today, its structure explains itself, another engineer can safely change it tomorrow, and the architecture is no more complicated than the product actually requires. <!-- defines §65 -->

Rule IDs §1–§106 are stable anchors for this standard; findings, plans and handoffs may cite them.

## Precedence (§61)

<!-- defines §61 -->

This standard is general. It does not replace, and it yields to:

- explicit task scope and explicit owner decisions, including the owner's standing instructions that apply across projects;
- repository-local instructions (for example AGENTS.md, CLAUDE.md, contributing, engineering, layout or design guides);
- accepted ADRs (architecture decision records, short notes explaining important design choices) and accepted project-specific architecture;
- security requirements.

When a project has a more specific accepted rule — a mandated folder layout, file-size limit, finding format, approval step, commit policy or delivery format — follow the project rule. When a project rule appears unsafe or contradictory, report the conflict with evidence instead of silently overriding it. Commits, pushes and approvals follow the project's and owner's rules: where you may not commit yourself, ask for the baseline or rollback point rather than skipping it.

Narrower technique skills and guides (testing, incremental delivery, interface design, migrations, debugging) complement this standard rather than compete with it: this standard decides placement, boundaries, proportion and gates; they supply technique.

## Size the work before acting (§33–§35, §62–§63)

| Work | Examples | Required depth |
|---|---|---|
| Tiny | typo, small UI adjustment, small isolated bug, simple configuration change, or an isolated show/hide control the screen forgets when it closes | Search this and other files for uses and dependencies. Choose Tiny only if nothing else connects to the change and nothing saved changes. Make the smallest coherent fix. No audit, no architecture report, no new structure. (§33) <!-- defines §33 --> |
| Substantial | new feature, subsystem extension, a screen that starts saving a filter choice | Adding a new saved value is Substantial if existing values, their format, meaning and compatibility stay unchanged. Check the default and what happens if the value is missing or broken (§43, §44). Answer the design questions before building. Use the matching workflow. (§34) <!-- defines §34 --> |
| Architectural | new app or project, major subsystem, architecture change, change to the format, meaning or compatibility of existing saved data, state model change, large refactor, repository restructuring, platform expansion, high-frequency or historical data feature | Use the full workflow. Answer the design questions and pass any required Human Gate before building. (§35) <!-- defines §35 --> |

**Project scale (§63).** Match structure to product size and lifetime. <!-- defines §63 -->

- **Small:** simple repository, few clear modules, lightweight tests, concise README, minimal tooling. Never manufacture enterprise architecture.
- **Medium:** clearer feature boundaries, domain or shared logic, a persistence boundary, organized tests and tools, documentation, platform separation where relevant.
- **Large or long-lived:** architecture documentation, explicit subsystem ownership, dependency direction, data contracts, migration strategy, test architecture, operational tooling, ADRs, release and recovery procedures.

**Throwaway prototypes (§62).** Keep a declared spike or prototype minimal. Skip foundation work and protect secrets and private data (§27). When it starts becoming the product, say so and follow the existing-project workflow. <!-- defines §62 -->

Skip architecture reports for small, obvious tasks. Once required decisions are settled, build.

## Workflows

<!-- defines §1 -->

Substantial work follows this order, with planning proportional to the task (§1):

UNDERSTAND → DESIGN BOUNDARIES → DEFINE STRUCTURE → PLAN → REQUIRED DECISION GATE → IMPLEMENT → TEST → VERIFY → REVIEW → REQUIRED ACCEPTANCE GATE

Pass any required architecture decision gate before implementation. A later delivery or acceptance gate follows the project's workflow; it does not substitute for approval of the design.

### Before the first edit (§18)

Before running an unfamiliar test, build or install command, inspect the scripts, wrappers and hooks it actually runs. Check which files, credentials, databases and external services it can reach. If it could use live credentials or affect systems outside the test workspace, use an isolated workspace or profile with synthetic data, test-only credentials and a safe destination. If you cannot bound its effects to the authorized scope, record which check is blocked and why. Apply the same check to unfamiliar commands used after editing.

In an existing Git project, record the starting point before changing any file: the base commit and the working-tree state, naming any changes that are not yours. For substantial or architectural work, also run the tests that cover the area and record the result, exactly as it ran; if they cannot run, record why. Tiny work records only the commit and working-tree state. This is the baseline the builder handoff reports later.

### Existing project (§2, §34, §58, §63)

<!-- defines §2 -->

For a tiny fix, read project instructions and trace the affected behavior. An isolated storage-key lookup qualifies if the contract and saved data stay intact. A connected change is Substantial unless Architectural criteria apply. After editing, check the fix and anything the search found connected to it.

For substantial work, trace affected parts before editing. Inspect their entry points, responsibilities, dependencies, data, checks and applicable decisions. Include affected build and release paths.

For architectural work, understand the whole project before editing. Never assume its architecture. Check the repository root, Git state, source layout, entry points, application composition, major features, domain rules, state ownership, persistence, platform-specific code, tests, tooling, documentation, dependencies, build and release path, and its own instructions and ADRs.

INSPECT → AUDIT IF NECESSARY → PLAN → HUMAN GATE IF ARCHITECTURAL → IMPLEMENT IN COHERENT SLICES → TEST → VERIFY → REVIEW

Understand the current architecture before proposing changes. Never reorganize blindly or rebuild a working project for imperfect structure alone. Before a major feature, check whether the architecture can support it safely. If it cannot, do only the necessary foundation work first.

If the layout makes the requested work unsafe and a local change cannot resolve it, show the owner the evidence, pause that work and offer a structural assessment with the separate vibe-to-engineering skill. A long file alone, a tree that only looks different from an example, or a tiny fix does not qualify. If the skill is unavailable, tell the owner and leave the work paused for their decision.

In a project shared with other people, such as a workplace or team repository, follow its existing documentation habits (§19). Do not create a document file the repository does not already have — a README, CHANGELOG, `docs/` page or ADR — without asking the owner first, and name every document you added in the handoff.

### New project (§3, §34, §63)

<!-- defines §3 -->

#### The three-step chain

1. **Plan.** Before building a whole project, read [§87](references/coverage-and-evidence.md#87-project-coverage-and-approved-documents) and use the approved requirements and plan from project-docs or equivalent approved documents. An explicit owner-approved exception covers only its stated scope. If neither covers the work, ask the owner and wait.
2. **Build.** Apply this standard within the approved scope. An ordinary feature in an existing project uses its accepted plan.
3. **Check.** Before deployment or handover of the finished build, use checkflow and wait for a clean check. If unavailable, ask the owner how to continue.

REQUIREMENTS → ARCHITECTURE → REPOSITORY FOUNDATION → DATA/STATE MODEL → TEST STRATEGY → IMPLEMENTATION

Before substantial feature development, decide the repository boundary, source structure, application composition, domain and feature strategy, persistence and platform boundaries, state ownership, dependency direction, testing strategy, locations for tools and docs, generated-artifact policy and Git baseline. Start with the six pieces in the [layout map](references/layout-map.md). Add each responsibility only when the product earns it.

### Engineering-quality audit or cleanup (§28)

<!-- defines §28 -->

Do not refactor immediately:

AUDIT → CURRENT ARCHITECTURE → FINDINGS → TARGET ARCHITECTURE → HUMAN GATE → INCREMENTAL MIGRATION → RECONCILE AND CLOSE (§73)

Distinguish actual correctness risk, structural debt, maintainability debt, cleanup and optional improvement. Report findings in the §29 format and never inflate severity to justify restructuring.

### Refactoring or restructuring (§20, §21, §54)

**Incremental refactoring (§20).** Prefer small coherent slices unless a big-bang rewrite has a compelling reason. Move coherent, well-tested, appropriately isolated, stable modules with minimal logic changes. Keep purely structural work free of intended behavior changes (§54). Never hide a product rewrite in cleanup. <!-- defines §20 -->

**Slice-level checks (§21).** Give each slice one objective, explicit scope, expected behavior change, risk, tests, a rollback point and acceptance criteria. After each significant slice, follow IMPLEMENT → VERIFY → REVIEW → HUMAN GATE. Wait for any required approval before the next slice. <!-- defines §21 -->

### Defect found in review (§53)

<!-- defines §53 -->

Do not immediately rewrite the surrounding architecture. First isolate the exact defect, its root cause, the affected contract, a reproduction, the required correction and the regression tests; then fix the smallest coherent scope that closes the defect. Record architecture work discovered during the fix separately unless it is necessary for correctness.

## Design questions before substantial building (§4, §34)

<!-- defines §4 -->

Derive the answers from the product, never from an arbitrary folder template:

- What responsibility is being introduced, and where should it live?
- Who owns its state, and who is allowed to depend on it?
- What external systems does it depend on?
- How will it be tested? How will it be persisted?
- What happens if it becomes much larger, and what future work is likely to extend it?

For architectural work, also establish: what exists now; what problem is being solved; which boundary owns it; what dependencies it introduces; what data and state change; the persistence implications; migration or compatibility risks; the rollback point; and whether a Human Gate is required.

## Always-on rules

- **Structure reflects responsibility (§5, §6).** Folders show real responsibility, never a popular template. A composition root wires systems together; it does not implement them.
- **No God files (§7).** Keep unrelated jobs out of central files, and never split a cohesive file just to meet a line count. An isolated fix gets a focused behavior check. When a change adds a responsibility, materially grows the file, or exposes coupling that affects the work, use the [file-size alarms](references/architecture-and-boundaries.md#file-size-alarms): review at 400 to 500 lines, written reason over 1,000.
- **Domain logic has a home (§8, §9, §10).** Product rules stay independent of UI, storage, platform wrappers and global clock access where practical; dependencies point toward stable product logic; each substantial feature has an obvious home; shared rules are not duplicated.
- **Boundaries are explicit (§11–§14, §39–§42, §49).** Persistence, platforms and configuration sit behind intentional boundaries; canonical data contracts, units and time models are defined; every important piece of state has an owner; failures are owned, not scattered as UI messages.
- **Backend and frontend behaviour (§66–§72, §106).** For server work use [the backend guide](references/backend.md), including what the server does [when too many requests arrive](references/backend.md#106-overload-and-traffic-spikes); for screens use [the frontend guide](references/frontend.md). Apply each rule only when its due-at trigger is met.
- **Business rules and edge cases (§105).** Before you build a feature with a product rule, or build or change a calculated number people rely on to decide or act, [write the rule down and walk the cases nobody mentioned](references/architecture-and-boundaries.md#105-business-rules-and-edge-cases): nothing, the limit, twice, out of order, the wrong person, halfway. Simply displaying a stored fact or an informational count does not trigger this route. The owner decides cases that change money, access or data and choices that change what the number means to people.
- **Team workflow and lifecycle (§74–§83).** Use [the team and lifecycle guide](references/team-and-lifecycle.md) for test levels, CI, review, ADRs, releases, environments, privacy, dependency health, incidents and ownership. Apply each part only when its due-at trigger is met; a solo or tiny project earns no team ceremony.
- **Platform services (§91–§104).** When the product earns a public address, sessions or tenants, central sign-in or a directory integration (Keycloak/LDAP, §92), background jobs, realtime, uploads, mail, payments, webhooks, search, an audit log, caching or a second running copy, infrastructure code, public pages or measurement, use [the platform services guide](references/platform-services.md). Each applies only at its due-at trigger; the stack's existing mechanism comes before a new service.
- **Teach and hand over (§84–§86).** [Teach while building](references/team-and-lifecycle.md#84-teach-while-building) in plain words when needed, with no lessons on tiny tasks; keep [handover documentation](references/team-and-lifecycle.md#85-the-ten-year-handover) current as its triggers are met, and [map an unfamiliar project](references/team-and-lifecycle.md#86-taking-over-a-project) before changing features when its map or settings list is missing.
- **Data model before time-based features (§12).** Before movement, telemetry, history, replay, collaboration, event streams, background automation or time-based simulation, verify the data model can carry identity, time, ordering and history.
- **Repository hygiene (§15–§19, §25–§27, §47, §48).** Tests are architecture, tooling is not testing, source is not evidence, Git tells the truth, documentation is part of engineering. Never commit or expose keys, passwords, secrets, tokens or private user or device data.
- **Do not over-engineer (§22).** Without a concrete product need, do not add interfaces for every class, repositories, services or managers for appearance, dependency-injection frameworks, global state libraries, empty future feature folders, dozens of tiny files, fashionable design patterns, microservices, event buses, databases or complex build systems. Every abstraction must solve a real problem of responsibility, dependency direction, testing, change isolation, platform isolation, maintainability or extensibility. Prefer the simplest architecture that remains structurally sound. <!-- defines §22 -->
- **Realistic roadmap (§23, §58).** Test the architecture against the next realistic roadmap, not hypothetical infinite scale, and build no infrastructure for speculative features. <!-- defines §58 -->
- **Repository over memory (§59).** Conversation context is not a substitute for repository engineering. Important project knowledge lives in source, tests, documentation, ADRs, Git history and explicit project plans, so the project stays understandable to an agent that never saw earlier conversations. <!-- defines §59 -->

New projects, substantial work and material data/security/release changes use [coverage and engineering evidence (§87–§90)](references/coverage-and-evidence.md). Tiny unrelated corrections keep their narrow workflow.

## Human Gate (§30, §44)

<!-- defines §30 -->

Major architecture decisions and new recurring costs belong to the human owner. Never silently decide to:

- replace the architecture;
- change the persistence strategy, data-model semantics or platform strategy;
- restructure the repository at scale;
- break the compatibility of released software (persisted data, public APIs, package or application identity, signing identity, file formats, configuration, user workflows);
- delete important historical or recovery material;
- start a recurring charge or add recurring spend through a service already in use.

Instead: present the current state → explain the problem → propose the target → explain the trade-offs → explain the migration risk → wait for the Human Gate. Minor implementation choices inside an already approved architecture need no extra approval.

For each change listed above, including new recurring spend, the owner's initial request starts the assessment. Even if that request says "do the work", get the owner's approval after they review the concrete decision. Present the current state, the problem, the proposed target, the trade-offs and any migration risk. Wait for the owner's answer before implementing the change, including creating a replacement, writing a migration or marking an ADR accepted. Introducing or materially changing a runtime, library or platform outside the accepted stack is its own decision and waits too. Reusing the accepted stack, including its standard library, within the approved design and spend needs no extra gate. An earlier approval of the same concrete design remains valid. Ask again only when a material decision changes or the project's workflow requires it.

For new recurring spend, state the service, expected cost and usage assumptions (or what remains unknown), and who pays. Use a current price or an approved quote. Never state a price from memory. Wait for the owner's approval before implementing, provisioning or enabling the paid workload. Reuse approval only when it covers that workload and its spend.

**Cost of one paid action. Due at:** before enabling the first workflow that can materially incur operating charges, and again when rates or usage change enough to matter. Estimate the cost to complete one action from start to finish. Include each paid step through delivery and state which failed attempts and retries you expect to be charged for. Show fixed or shared bills separately and agree any allocation with the owner. Use current rates or an approved quote and state your assumptions and known unknowns. A free tier with paid overages can qualify. Any fully local project with no paid operation skips this estimate.

## Stop conditions (§56)

<!-- defines §56 -->

Stop and report instead of improvising when:

- required data is missing, or repository identity is uncertain;
- a migration behaves differently than predicted;
- signing or package identity differs from what was expected;
- private data may be at risk;
- tests reveal an unexplained regression;
- the architecture requires an unapproved major decision;
- a supposedly structural change requires a behavior change;
- evidence contradicts the task's assumptions;
- a new request falls outside the approved scope and the person who approves the scope has not decided it.
  Where approved project documents govern the work, a change agreed only in a meeting
  still needs an approved requirement and acceptance check, even if the scope approver
  made the decision. Stop the affected work and name the missing requirement, check or
  approval. Proceed once the revised documents covering that work have the required approval.

Never "make it work" by destroying data or bypassing safeguards.

## Completion (§31, §32, §60, §64)

<!-- defines §64 -->

For substantial work, apply the [definition of done, self-check and handoff](references/review-and-completion.md) in proportion to the task. Verify requested behavior, architectural placement, tests, build/type/lint and Git status where applicable, documentation impact, known risks and whether a Human Gate is required. Report the smallest correction for each concerning answer. Claim only checks performed and say what remains unverified.

Reconcile [project coverage and approved documents (§87)](references/coverage-and-evidence.md#87-project-coverage-and-approved-documents) against actual evidence before claiming substantial work complete. Preserve the project’s human-only approval and checked statuses.

When code starts reading or changes a setting, run the [handover check](references/team-and-lifecycle.md#85-the-ten-year-handover).

For meaningful builder work, including a small change to a contract, load `engineering-builder-handoff` before your final message if it is installed. It sets the handoff format. Skip it for tiny fixes unless the owner or project requires a handoff. Skip it for review or explanation alone.

### Closing an audit or a restructuring (§73)

<!-- defines §73 -->

When audit-led work or any substantial or architectural restructuring finishes or stops, [reconcile the original findings or problems](references/review-and-completion.md#audit-and-restructuring-closure-73), including when the owner stops work partway.

## References — load only what the task needs

| File | Load when the work involves |
|---|---|
| [references/coverage-and-evidence.md](references/coverage-and-evidence.md) | new/substantial project coverage, approved-document handoff, changed trust/data boundaries, recovery, release channels and stronger assurance claims |
| [references/layout-map.md](references/layout-map.md) | creating a project or adding a part to one, and deciding where a folder or a file belongs: the full layout, and when each piece becomes due |
| [references/trees/README.md](references/trees/README.md) | starting a project of any known type: the chooser table and staged example trees (website, webapp, API backend, desktop, mobile, CLI, library, AI service, data pipeline, monorepo) showing what each type earns, stage by stage — examples, never templates. In a new or existing project, use the chooser’s AI service example when adding or improving a product feature that itself calls a model. Keep the project’s established structure. |
| [references/architecture-and-boundaries.md](references/architecture-and-boundaries.md) | where code lives, feature or module boundaries, God-file risk, dependency direction, platform wrappers, change coupling, configuration, naming, comments, business rules and edge cases |
| [references/data-state-and-runtime.md](references/data-state-and-runtime.md) | persistence or databases, data contracts, units, time, state ownership, migrations, compatibility, error handling, async or concurrency, performance |
| [references/backend.md](references/backend.md) | API contracts and errors, reliability and operations, backend security, secrets and API keys, containers, overload and traffic spikes — each at its due-at trigger |
| [references/frontend.md](references/frontend.md) | server data and screen state, remote-data views, forms, accessibility, frontend security, performance, languages and screen sizes — each at its due-at trigger |
| [references/platform-services.md](references/platform-services.md) | HTTPS and domains, sessions and tenants, central sign-in and directory integration (Keycloak/LDAP), background jobs and schedules, realtime, uploads and files, email, payments, webhooks, search, audit logs, caching and scaling, infrastructure as code, public pages and SEO, analytics and error tracking — each at its due-at trigger |
| [references/team-and-lifecycle.md](references/team-and-lifecycle.md) | test levels and CI gates, branches and review, ADR lifecycle, releases, environments and flags, privacy, dependency health, incidents, code ownership, teaching, handover documentation, adding or changing configuration settings, or taking over an unfamiliar project — each at its due-at trigger |
| [references/repository-and-delivery.md](references/repository-and-delivery.md) | tests, tooling, evidence and artifacts, Git and commits, documentation, ADRs, dependencies, generated files, build and release, secrets and private data, dead code |
| [references/review-and-completion.md](references/review-and-completion.md) | findings, reviews, zero-behavior-change refactors, technical debt, definition of done, self-check, handoff |
