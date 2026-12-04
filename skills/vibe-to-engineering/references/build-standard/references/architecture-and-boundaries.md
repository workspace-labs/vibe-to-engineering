# Architecture and boundaries

Structure is derived from the product, never from a template. The shapes below are concepts, not required folders, and a project's own accepted layout takes precedence.

## Contents

- §5 The repository communicates the architecture
- §6 Separation of concerns
- §7 Prevent God files
- §8 Domain logic must have a home
- §9 Dependency direction
- §10 Feature ownership
- §14 Platform boundaries
- §23 Future change test
- §24 Change coupling check
- §38 Module boundary quality gate
- §49 Configuration ownership
- §50 Naming
- §51 Comments and code clarity
- §105 Business rules and edge cases

## §5 The repository communicates the architecture

A competent engineer opening the repository should quickly find where each of these lives:

- application composition;
- domain and business rules;
- major features;
- shared UI;
- persistence;
- platform-specific adapters;
- tests;
- tooling;
- documentation;
- generated artifacts;
- evidence and backups, if relevant.

Folder structure reflects actual responsibility. Do not create folders merely because a popular template contains them.

## §6 Separation of concerns

Avoid modules that own unrelated responsibilities. Important boundaries commonly include application composition, domain or business logic, UI rendering, feature-specific interaction, persistence, networking, platform integration, configuration, testing and operational tooling.

A composition root may wire many systems together. It must not become the implementation of every system it wires.

## §7 Prevent God files

Central files such as App, main, index, server, controller or manager must not become the default destination for every new behavior. File size alone is not the deciding rule. The real warning signs are:

- unrelated responsibilities;
- many independent state groups;
- repeated business rules;
- high change coupling;
- many unrelated side effects;
- feature-specific handlers accumulating centrally;
- unrelated features repeatedly requiring edits to the same file;
- important product state existing only as scattered local variables.

When these appear, establish a real boundary before adding more responsibility. Asked to add another major feature to such a file, first inspect its responsibilities and coupling; when a boundary is clearly needed, put the new behavior behind it instead of growing the file, and take any restructuring beyond that feature through the Human Gate.

Do not split a cohesive file merely to satisfy an arbitrary line-count target.

### File-size alarms

Apply the table when a change adds a responsibility, materially grows the file, or exposes coupling that affects the work. Forty lines that add a second job are material. Forty lines of comments or more cases of the same job are not. For an isolated fix within the existing responsibility, check the affected behavior without making a line-range inventory.

Use the size after the change. Check a new file once, when finished and before delivery. Cover hand-written code, tests and stylesheets. Exclude generated files, lockfiles, pure data files and documents such as Markdown and logs. Use the project's accepted counting rule. Otherwise count every physical line, including blanks and comments. Generated code or data inside a hand-written file counts too.

These numbers only start a review of responsibilities; no number decides anything alone.

| Size | What it means | What to do |
|---|---|---|
| About 300 lines | Soft target | Nothing. |
| 400 to 500 lines | Review | List the file's responsibilities with line ranges, then check the warning signs above. When the review is due, include a longer file that has not had it. |
| Over 1,000 lines | Written reason | To keep the file whole, write why: generated code, a pure data table, or proven cohesion. Split only where separate jobs need a boundary. |

An earlier review stands until a change adds a responsibility or exposes coupling that affects the work. Growth within the same job leaves that review valid. The first time the file passes 1,000, write the reason for keeping it whole even if the earlier review still stands.

A review that finds one responsibility ends there: the file stays whole. Through exactly 1,000 lines, no record is needed. At 1,001 or more, put the reason in a short comment at the top of the file. If it cannot take a comment, use the existing plan, debt register or handoff. Never create a document just for this.

After any split, run the program through its original entry point or public import and run the existing tests before calling it done. Take restructuring beyond the task through the Human Gate.

Choose the number of files from the jobs you found. A target count from a rule or the owner does not decide the split. If a requested count or size does not fit those jobs, stop before editing. Tell the owner what they asked for, show each job with its line range, and recommend how to group the jobs. Wait for the owner's decision.

- **Functions and hooks:** review any that pass about 40 to 50 lines.
- **No minimum file size.** A small file is fine if it has one job.
- Stricter project or owner limits still apply (§61). An accepted rule that replaces these alarms takes precedence. A higher ceiling alone leaves the alarms in place.

The 400 to 500 review and the reason over 1,000 are this standard's choices. They draw on ESLint `max-lines` (300 when enabled), SwiftLint (400 warning and 1,000 error by default), Pylint (1,000 per module by default) and Sonar (when active, 1,000 for JavaScript/TypeScript and 750 for Java). Google's TypeScript guide advises considering a split at about 40 lines per function.

MITRE notes that file size depends on the product and that “CISQ recommends a default threshold value of 1000.” The Racket style guide calls 10,000 lines too large for a module, 1,000 “tolerable” and 500 “the right size.” [CWE-1080](https://cwe.mitre.org/data/definitions/1080.html) · [Racket style guide §3.2](https://docs.racket-lang.org/style/Units_of_Code.html)

Longer code can also make an AI task harder. Li et al. (2025) found that code-understanding performance “drops dramatically when the long code length is greater than 32K”. Raju et al. (2026) found that successful bug-fixing runs “typically remain under 20k-30k tokens”. Both measure tokens across a task. Neither measured lines in one file or established a file-size limit. [LongCodeU](https://arxiv.org/html/2503.04359) · [The Limits of Long-Context Reasoning in Automated Bug Fixing](https://arxiv.org/html/2602.16069v2)

## §8 Domain logic must have a home

Important product concepts exist independently of UI implementation where practical. Domain and business logic should preferably be explicit, testable, deterministic where appropriate, and independent from rendering, storage implementation and platform wrappers.

Domain modules should not casually depend on UI frameworks, DOM or browser APIs, desktop or mobile wrappers, database implementations, or global wall-clock access. Pass external concerns — clock, storage, environment, platform services, network clients — through explicit boundaries where useful.

## §9 Dependency direction

Dependencies generally point toward stable product logic rather than outward infrastructure. A conceptual direction may resemble:

- platform → application → features → domain
- persistence implementation → persistence contract / domain types

The exact structure depends on the product. Avoid accidental directions: domain → UI, domain → platform, domain → database implementation, shared logic → desktop wrapper, shared logic → mobile wrapper. A genuinely appropriate exception must be intentional and understandable.

## §10 Feature ownership

A substantial feature has an obvious architectural home. Feature-specific elements may live together: components, interaction logic, local state, feature-specific hooks, field definitions, feature tests.

Rules used across features are not duplicated for convenience; genuinely shared product rules move to an appropriate shared or domain boundary. Avoid casual cross-feature dependency chains.

## §14 Platform boundaries

Keep shared product logic independent from platform wrappers where practical. A project may conceptually contain a shared product plus desktop, mobile or web wrappers. Platform-specific concerns stay isolated instead of leaking through the entire application. Do not create wrappers the product does not need when the application targets only one platform.

## §23 Future change test

Before accepting an architecture, test it mentally against likely future work:

- If another engineer adds the next planned feature tomorrow, where does it go?
- Can they find the correct module?
- Can they find its tests?
- Can they understand the data model?
- Can they change one feature without understanding the entire application?
- Can a backend or platform implementation change without rewriting unrelated product code?

If the answers are unclear, investigate whether the architecture needs a stronger boundary. Judge against the next realistic roadmap, not hypothetical infinite scale (§58).

## §24 Change coupling check

Watch for changes where one conceptual field or behavior requires edits across many unrelated locations. When it happens, ask whether:

- the product aggregate is missing;
- a contract is duplicated;
- validation is duplicated;
- UI and domain state are fused;
- tests have copied implementation details;
- the persistence shape is leaking.

Do not abstract automatically. First identify the actual source of the coupling.

## §38 Module boundary quality gate

For each major module or subsystem, ask:

- What responsibility does it own?
- What public contract does it expose?
- Which implementation details should remain private?
- Who depends on it?
- What does it depend on?
- Can it be tested independently?
- Can it change without causing unrelated changes?

If ownership cannot be explained clearly, investigate whether the boundary is wrong or missing.

## §49 Configuration ownership

Configuration has an obvious owner. Avoid duplicated configuration, magic values spread across unrelated modules, and environment-specific behavior hidden in product logic. Separate where appropriate: product constants, environment configuration, user preferences, secrets, build configuration.

## §50 Naming

Names communicate responsibility: prefer names based on what a module owns or does. Avoid vague dumping-ground names such as utils, helpers, misc, common or manager when a more specific responsibility exists; they are acceptable only when the contents are genuinely cohesive under that concept. Do not rename stable code merely for cosmetic preference.

## §51 Comments and code clarity

Prefer code whose structure explains itself. Comments explain why, invariants, non-obvious constraints, compatibility requirements and safety decisions. Avoid comments that merely restate the next line of code, and do not keep comments that a behavior change made obsolete.

## §105 Business rules and edge cases

**Due at:** the first feature whose result depends on a rule about the product: who may do
what, what something costs, what is allowed and when. This includes the first calculated
number people rely on to decide or act, whether on a screen, in a report, in an export or
in a message. Simply displaying a stored fact such as a customer name earns none of this,
on a static page or elsewhere (§22). Counts shown only for information, such as the number
of search results, need no calculation checks.

A request describes the ordinary day. "Make a booking site" does not mention two people
taking the same slot, a refund after a cancellation or an empty basket. Those cases are
part of the feature, and the person asking may not know to raise them.

- Before building, write each rule as one plain sentence where the project keeps its
  product decisions: the scope document or the approved requirements. A rule that exists
  only in code or in a conversation is lost (§59).
- Walk each rule through the cases nobody mentions, and keep only those this product can
  actually reach:
  - **nothing:** empty, zero, missing, not yet set;
  - **the limit:** the last one, the maximum, the exact boundary amount, date or time (§41);
  - **twice:** the same action repeated, or two people acting at the same moment (§46);
  - **out of order:** cancel after paying, edit after deleting, an old link opened late;
  - **the wrong person:** someone allowed to see it but not to change it (§68);
  - **halfway:** the step fails after the previous one succeeded (§42, §67).
- A case whose answer changes money, access, what data is kept or what a customer was
  promised is the owner's decision. Ask in plain words with a recommended answer (§84);
  never invent a business rule silently. For cases that need no owner decision, choose the safest
  ordinary behaviour and write it beside the rule.
- Each rule and each kept case has a test at the domain boundary, named in the rule's own
  words, runnable without the screen or the network where practical (§8, §15, §74).
- A rule lives in one place (§8). The screen, the API and the job call it; none repeats it.
- When a rule changes, its sentence, its code and its test change in the same change (§19).

### Calculated numbers

- For a number covered above, such as a total, average, percentage or rate, write a short
  definition where the project keeps product decisions. Name the data source and what the
  calculation includes and excludes. Where they affect the result, give the period, its
  start and end, the time zone, the unit, the rounding and what a percentage or rate is
  divided by. If the choice changes what people understand or decide, ask the owner to
  choose (§84) and record the choice.
- Use one calculation everywhere the number appears. It can live in code, a query or a
  reporting tool. Saved or cached results must come from that calculation. Give numbers
  with different meanings different names.
- Show a genuine zero as 0. If data is missing, a source fails or the data is incomplete,
  show that state. Never present it as 0 or as a complete result. When there is nothing
  to divide by, show the percentage or rate as unavailable unless its approved definition
  says otherwise. When age could change a decision, show when the data was last updated
  and flag it when it is out of date.
- When combining tables, count each intended record once. Use its identity (§39) to spot
  repeats. Keep distinct records even when their visible values match.
- Work out the expected answer separately, for example by hand, using a few synthetic
  records. Never take it from the calculation under test. Cover the included, excluded,
  boundary, missing-data, zero and combined-table cases this number can reach. For the
  same data and filters, check that every place showing it agrees apart from documented
  rounding.
