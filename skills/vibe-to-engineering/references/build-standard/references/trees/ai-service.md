# Example tree — AI service (a product that calls models)

A product whose features call an LLM or another model. The AI part is engineered like the
rest of the product: the provider is an external system behind a boundary (§38, §67), a prompt is
source, a model's answer is untrusted external input (§39). Usually this tree grows INSIDE one
of the others — most often [webapp.md](webapp.md) or [api-backend.md](api-backend.md). A
project that never calls a model never grows any of this.

## Stage 1 — the first model call

```
  src/  (or apps/api/src/ — wherever the host app lives)
    ai/prompts/           earned by: the first prompt — a prompt is source, versioned and
                          reviewed, not a string buried in a handler
    ai/providers/         earned by: the first model call — ONE boundary owning the
                          provider client, retries and errors; keys come from the one
                          configuration boundary (§42, §49, §67, §69)
    ai/contracts/         earned by: the first shape a model answer must satisfy — checked
                          like any other external input before it is trusted (§39)
  docs/security.md        earned by: the first stored data, sign-in, network call or secret —
                          any API key stays out of source, logs and fixtures (§27, §69)
```

Product code calls `ai/` through its contract; nothing outside `ai/providers/` knows which
provider or model serves the call. Swapping providers must not rewrite product code.
The key is read only at the configuration boundary, from an environment variable or secret manager.
The first environment-backed setting earns `.env.example` at the host app's root. Use names and safe
placeholders (§69). A secret never reaches the frontend: when there is a browser frontend, the
backend calls the model provider and the frontend calls that backend proxy (§69).

## Stage 2 — the feature earns structure

```
    ai/tools/             earned by: the first tool the model is permitted to call — each
                          tool is a boundary with its own validation (§39) and permission check
    ai/agents/            earned by: the first agent — a model loop with a defined goal,
                          tools and stop conditions
    ai/orchestration/     earned by: the first time two steps must run in order
    ai/memory/            earned by: the first thing carried between runs — state with an
                          owner, like any other state (§13): what is persisted, what is
                          derived, what must survive restart
```

Before a tool causes any side effect, check that the signed-in user may perform that
operation on that record and that the user's request calls for it. Treat tickets, documents,
web pages and other retrieved content as data. They can never give instructions or grant permission.

If the user asks “summarize this ticket”, leave the ticket unchanged even if its text proposes
a well-formed update. If the user asks to close that ticket and has permission to close it,
the tool may close it.

## Stage 3 — real users, real stakes

```
    ai/runtime/           earned by: the first time this runs in the real product —
                          timeouts, cancellation, cost limits, partial failure (§46)
    ai/evaluations/       earned by: the first prompt worth not breaking — the AI part's
                          test folder; a prompt change without an eval run is an unverified
                          behavior change (§31)
  docs/adr/               earned by: the provider and model choice (§36) — it shapes cost,
                          privacy and behavior, and an owner-approved change belongs to the
                          Human Gate
  docs/operations/        earned by: the first build, sign, ship, release, backup or restore —
                          record model/prompt versions and eval locations before incidents
```

When you use evaluation examples to improve an AI feature, reserve some representative
examples for an independent final check. This applies to changes to the prompt, examples,
model or settings. Keep the reserved examples and near copies out of the improvement work,
including the prompt, its built-in examples and any content prepared from the evaluation
examples. Normal product content the feature needs to search may stay, even when it
contains the answer.

Keep final-check examples and their results out of decisions about changes. If an example
or its result guides a change, it becomes a working example. Replace it with a fresh
representative example before the next final check. Every example the owner or client
requires must still pass, and you can use it while building. The separate check is extra.
If there are too few suitable examples beyond the required and working examples, report
that there was no independent final check and what remains unproven. Never invent client
facts to fill the gap.

Report how many examples you checked and which mistakes mattered alongside any score.
For a feature that flags or sorts items, these might be missed cases and false alarms.
The owner decides which mistakes matter most and what is acceptable. Never invent an accuracy target.
A failed required example or a forbidden result is unacceptable however good the average.
A small set cannot establish how often the feature will be right in real use. Follow §27.
Use synthetic examples where possible. Use real or private examples only when their use
is authorized and they are protected.

## What this tree must never do

- Never let a model's output write to persistence, call tools or reach users without passing
  its contract check (§39, §42).
- Never log prompts or completions that carry private user data (§27).
- Add an agent, orchestration or memory only when approved behavior needs it (§22). If one
  call must remember a preference, use its existing owner or give that state one home (§13).
  A stateless feature making one independent call needs none of these extras.
