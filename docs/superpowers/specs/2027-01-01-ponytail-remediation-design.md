# Ponytail remediation design

## Intent
Remove all 15 concrete findings from the read-only ponytail audit, then repeat the audit until no actionable findings remain. Preserve ordinary Webshare, TMDB, local SMB playback and Nocturne/Classic behavior.

## Goals and constraints
- One user, one Kodi GUI, one native TMDB service and bounded workers are the load contract. Do not add dependencies or convert finite collections into errors.
- Keep secrets in settings/authenticated transport only. Never log raw username/password, WST, TMDB token, signed query or authenticated SMB path.
- Downloads default to fail-if-exists and preserve old bytes on all failures. Search history uses filtered strings and durable atomic writes.
- State produced by a component must be understood by that same component: launcher pending state, release checkout, local catalog and terminal job records.
- Changes are test-first and use existing types and helpers. No architecture rewrite, release-number bump or new configuration option merely to hide a finding.
- The request explicitly opts out of further questions. Native implementation in the existing isolated worktree, followed by a fresh whole-diff review and repeat ponytail audit.

## Approaches
1. **Chosen — smallest contract corrections at shared producers/consumers.** Authentication gets a username binding; errors/redaction and data durability share focused helpers; transport delivers large rails safely; coordinator and tests are updated with the owning module.
2. **Rejected — raise collection limits or ignore risks.** Merely postpones fixed-limit failures and does not meet zero findings.
3. **Rejected — new framework/process/services.** Adds dependencies and duplicates existing lifecycle/state machinery without addressing root causes.

## Batches
1. Authentication/download/data safety: token account binding, secret-free logs, fail-if-exists.
2. Lifecycle and packaged-source integrity: pending grammar and clean HEAD packaging.
3. Large collections and interactive operation retries: bounded transport and correct deduplication.
4. Catalog/cancellation/idle safety: complete-scan deletion, cancelled-context cleanup and empty-poll backoff.
5. History and debug redaction: one filtered source for both UIs, atomic JSON writes and sanitized transport log records.
6. Dead-code cleanup plus full suite, fresh review and repeat ponytail audits. Documentation is updated only where behavior or verification contracts change.
