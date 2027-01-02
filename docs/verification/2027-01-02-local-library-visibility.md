# Conditional Local Library Visibility Verification — 2027-01-02

## Current status — PENDING controller

The 2.5.8 documentation is prepared, but this report is not a live-GUI, CI, release, or publication approval. GUI verification and the final whole-task review remain **PENDING controller**. CI, tagging, release creation, publication, public-delivery checks, and shared-checkout installation ZIP delivery also remain **PENDING controller**. Documentation test evidence below reflects only commands actually run; it does not satisfy the live or final-review gates.

## Reviewed implementation and offline evidence

- Implementation commit: `eb2752b504571db86b2579ce46c5b8decc5a7574` (`feat: show local library only when configured`).
- Independent Task 1 specification and quality reviews completed with **zero actionable findings**. This is not the final whole-task independent review, which remains pending.
- Task 1 clean-HEAD command: `python -B -m unittest discover -s tests -v`.
- Task 1 clean-HEAD result: **1596 tests, OK, 4 skipped** (155.531 s).
- Exact synthetic local fixture: `smb://server/share`. Missing, blank, ASCII-whitespace, and Unicode-whitespace variants exercised visibility without reading a real server. Tests also covered saving a nonblank path, clearing while local content was open, Home/focus behavior, nonlocal screen preservation, and hidden-control routing.
- Visibility depends only on whether the configured path is nonblank after whitespace stripping; it performs **no SMB/network validation**. The synthetic fixture and offline tests do not establish server availability, credentials, catalog loading, or actual SMB playback. No new SMB playback claim is made here.

## Private backup state — incomplete, controller action required

Private backup location: `%LOCALAPPDATA%\Temp\opencode\kodi-local-visibility-live-backup-2027-01-02`.

All nonvolatile runtime and settings content is currently reported fully copied. Copying the live `tmdb_service_state/lease.lock` is blocked, and the remaining source lock was left in place. Therefore this is **not yet a verified complete live backup**. The controller must resolve and verify the outstanding live-file backup before candidate synchronization or live changes.

An earlier complete protected backup exists and must remain untouched. This documentation task did not open, read, edit, move, or delete it. No settings values, hashes, or raw log snippets are included in this report.

## Live GUI and sanitized evidence — PENDING controller

No live Kodi was accessed by this documentation task. The controller must use the prescribed Kodi 21.2 live harness only after resolving the backup state, then record sanitized evidence for:

- blank or whitespace-only path hiding Local library;
- saving a nonblank path showing it without restarting Kodi;
- clearing the path from local content returning to Home with ordinary valid focus, also without restart;
- navigation from control 2005 to 2006 while control 2009 is hidden;
- preservation of nonlocal screens and restoration of the user's configuration after testing.

These GUI observations, including any focus or playback result, are currently **NOT RUN**. In particular, no-network visibility checks must not be presented as actual SMB connectivity or playback verification.

## Documentation-change verification

The focused documentation suite passed: `python -B -m unittest tests.test_documentation` reported **44 tests, OK**. The required pre-commit full suite reported **1597 tests, 4 skipped, one error**, solely the intentional dirty-tree release guard (`tracked runtime or checkout sources differ from HEAD`). After committing the owned documentation and synchronizing the initially omitted current technical badge/install links, the clean-HEAD full suite passed: **1597 tests, OK, 4 skipped** (130.564 s). `python -B scripts/verify_release.py` reported **version 2.5.8 and 70 runtime files**; `git diff --check` and `git status --short --branch` were clean at that checkpoint. Exact RED, intermediate failure, pre-commit, post-commit, verifier, diff, and status results are recorded in `.superpowers/sdd/2027-01-02-local-library-visibility/task-2-docs-report.md`. No success is inferred from Task 1's earlier suite.
