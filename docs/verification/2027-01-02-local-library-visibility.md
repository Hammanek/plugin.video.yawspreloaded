# Conditional Local Library Visibility Verification — 2027-01-02

## Current status — PENDING controller

The 2.5.8 documentation is prepared and the bounded native Kodi GUI checks below passed. The final whole-task review remains **PENDING controller**. CI, tagging, release creation, publication, public-delivery checks, and shared-checkout installation ZIP delivery also remain **PENDING controller**. Documentation and live evidence below reflects only commands actually run; it does not by itself satisfy the final-review or publication gates.

## Reviewed implementation and offline evidence

- Implementation commit: `eb2752b504571db86b2579ce46c5b8decc5a7574` (`feat: show local library only when configured`).
- Independent Task 1 specification and quality reviews completed with **zero actionable findings**. This is not the final whole-task independent review, which remains pending.
- Task 1 clean-HEAD command: `python -B -m unittest discover -s tests -v`.
- Task 1 clean-HEAD result: **1596 tests, OK, 4 skipped** (155.531 s).
- Exact synthetic local fixture: `smb://server/share`. Missing, blank, ASCII-whitespace, and Unicode-whitespace variants exercised visibility without reading a real server. Tests also covered saving a nonblank path, clearing while local content was open, Home/focus behavior, nonlocal screen preservation, and hidden-control routing.
- Visibility depends only on whether the configured path is nonblank after whitespace stripping; it performs **no SMB/network validation**. The synthetic fixture and offline tests do not establish server availability, credentials, catalog loading, or actual SMB playback. No new SMB playback claim is made here.

## Private backup and candidate — verified

Private backup location: `%LOCALAPPDATA%\Temp\opencode\kodi-local-visibility-live-backup-2027-01-02`.

- The active `tmdb_service_state/lease.lock` initially failed copying and even shared-read with an `IOException`; all 51 other addon-data files matched. The cause was isolated to this runtime lock, not a claimed complete backup.
- Before candidate synchronization, native Kodi `Quit()` completed and the process was confirmed stopped. The repeated copy then verified **52/52 addon-data files byte-for-byte**, including the formerly locked file. The 70-file installed runtime was also preserved.
- Build `3fd1dced8f901a9de826200b3e3be3fc8beea1de` used the exact `verify_release` archive result for 2.5.8. Candidate installation compared **70/70 runtime members byte-for-byte, zero mismatches**. The installed manifest reports 2.5.8.
- The earlier protected backup was not modified. No private settings values or raw log excerpts are included here.

## Live GUI and sanitized evidence — PASS within stated scope

The prescribed Windows Microsoft Store Kodi 21.2 EventServer/`PrintWindow` harness ran the native Nocturne window as one continuous process. No restart occurred between Settings-close transitions.

1. An initially blank path showed Home without **Lokální knihovna**; all other visible navigation remained. Screenshot `01_blank_home.png` was inspected locally.
2. From **Hledat** (2005), Right focused **Chci si stáhnout** (2006), visibly skipping the hidden Local-library target. Screenshot `02_search_right_to_queue.png` confirms the focus pill on 2006.
3. A synthetic nonblank SMB-shaped test value was saved through Kodi's in-process `Addon.setSetting`; this is not test of SMB connectivity. The ordinary external `Addon.OpenSettings` builtin did not refresh Nocturne and was not accepted as a success. Using Nocturne's own **Nastavení** button and closing that dialog showed **Lokální knihovna** immediately, without restart (`04_saved_path_native_settings.png`).
4. The original path was restored internally from the private backup, without printing its value. Native Local-library activation opened real cached local content (`05_original_path_local_screen.png`); no playback action was requested.
5. An empty-string API write did not persist in this particular live profile and was not counted as a clearing success. A deliberately saved whitespace-only value was confirmed both through a fresh in-process Kodi read (stripped empty) and persisted storage. Closing Nocturne's own Settings then redirected to **Domů**, removed Local-library navigation and left visibly valid native focus on Nastavení (`08_whitespace_local_home.png`). Offline tests separately cover literally empty paths including that same return branch.
6. Restoring the original nonblank path and closing Settings re-exposed the menu (`07_restored_original_menu.png`). Subsequent comparison confirmed **all saved setting values match the pre-test backup and `settings.xml` bytes are identical**. The final live Kodi remains on the candidate 2.5.8 with the original configuration.

Screenshots are temporary private test artifacts, not repository deliverables. The current Kodi log yielded **0 error signatures** from the harness parser. These observations establish native visibility and focus transitions only. They do not establish a manually navigated SMB browse-dialog edit, new SMB connectivity, or SMB playback verification. No Webshare/TMDB account mutations or download operations were performed.

## Documentation-change verification

The focused documentation suite passed: `python -B -m unittest tests.test_documentation` reported **44 tests, OK**. The required pre-commit full suite reported **1597 tests, 4 skipped, one error**, solely the intentional dirty-tree release guard (`tracked runtime or checkout sources differ from HEAD`). After committing the owned documentation and synchronizing the initially omitted current technical badge/install links, the clean-HEAD full suite passed: **1597 tests, OK, 4 skipped** (130.564 s). `python -B scripts/verify_release.py` reported **version 2.5.8 and 70 runtime files**; `git diff --check` and `git status --short --branch` were clean at that checkpoint. Exact RED, intermediate failure, pre-commit, post-commit, verifier, diff, and status results are recorded in `.superpowers/sdd/2027-01-02-local-library-visibility/task-2-docs-report.md`. No success is inferred from Task 1's earlier suite.
