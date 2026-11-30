# Who can open what?

During INSPECT, read project-owned source and access rules. Keep this read-only. Make no requests to a running site or database, logins, or attempts to get in. Give evidence locations and plain-language conclusions without attack steps, working examples, keys, passwords or personal records. Use the owner's public name-map labels in paths and prose, and escape inserted text for HTML.

## Coverage

Look for pages and routes, API and server endpoints, database tables and row rules, database functions (especially functions with higher rights than the caller), file storage, realtime channels, user-triggered background jobs and admin actions. Above the table, name the kinds searched, where you looked, how many ways in you found and how many have rows. List what was not read, including unread ways in and the reason. An unread way still appears in coverage. Never describe it as checked.

Give each way to reach private data or a privileged action a row for each differing kind of access: read, create, change, delete, download or run. Omit purely public data. Include shared records with private fields. Record who should be allowed and the source of that expectation (a document, rule or code). If unstated, write “not stated: ask the owner”.

## Reading the check

Follow each operation to the check that actually runs on the server or in the database. Record the way in and check as project-relative file:line citations. Read the condition itself. A comment or rule name cannot establish enforcement. Determine what the check proves: signed in, holds the required role, owns or shares this record. Trace roles and identity to a source the user cannot change. A browser or app-screen check, hidden button, client-side role, route guard or hard-to-guess ID cannot establish server enforcement.

Read effective rules together in migration order. Later migrations may replace, add to or drop earlier rules. Several permissive rules usually widen access. Higher-rights code may bypass row rules. Check reading and writing new values separately.

- **No check found** goes first. If a way checks only that someone is signed in when ownership is required, cite that check, say “signed in” and use this result for the missing ownership check.
- **Check found** requires a cited server or database check covering this way, this operation and the expected access.
- **Could not confirm** requires a specific gap, such as a hosted dashboard rule, an unreadable dependency, or an expectation that neither documentation nor code settles. Put the missing evidence in the row. Not looking is not a result.

If there is no login, shared or private data, and no privileged action, report **Not applicable —** followed by the reason and supporting evidence. A planned login is not evidence of protection.

## Report and plan form

Report security problems to the owner immediately and separately. Access results are outside C1–C16, never count as Material, and never decide the migration or propose access fixes in a structural phase. In the final message, show the access results with **No check found** rows first. For **NO MIGRATION REQUIRED**, give the same coverage, rows or evidenced exception, and the fixed sentence in the report itself. Never describe the project as safe, secure or protected.

Keep this sentence on the plan page and in the no-migration report:

> This page comes from reading the code. It does not prove that the project is protected. Only a test with separate fake users on a private copy can show whether these checks work.

In the generated template, fill the coverage paragraph first. Keep the “Not applicable” paragraph only when the evidence supports it. Otherwise replace that whole paragraph with this table, filling every cell and repeating the body row as needed:

```html
<table>
  <thead><tr><th>Private data or action</th><th>Way in</th><th>Expected access and source</th><th>Where checked</th><th>What the check proves</th><th>Result</th></tr></thead>
  <tbody><tr><td>{{DATA_AND_OPERATION}}</td><td>{{WAY_AND_LOCATION}}</td><td>{{EXPECTATION_AND_SOURCE}}</td><td>{{CHECK_LOCATION_OR_GAP}}</td><td>{{WHAT_IS_PROVED}}</td><td>{{RESULT}}</td></tr></tbody>
</table>
```

The printer checks the form, not whether the reading is right. The new template carries its format marker on the outer HTML element. Removing the access section leaves the marker in place and printing refuses. Reprint an older approved plan from its original bytes so its approval fingerprint remains valid.
