# Project Instructions

## Release checklist

`README.md` must be updated with every release. Before creating a Git tag or publishing a GitHub release:

1. Update the README version badge so it exactly matches the `version` attribute in `addon.xml`.
2. Review and update the feature descriptions so they reflect all user-visible changes since the previous release.
3. Review and update the setup and installation instructions, including the latest-release link and installation ZIP guidance.
4. Include the README update in the release preparation commit; do not tag or publish until these checks are complete.
5. Write GitHub release notes for ordinary users, not developers. Lead with user-visible benefits and changes, include concise installation or upgrade steps and important practical limitations. Do not include internal implementation names, test counts, archive hashes or diagnostic logs in the user-facing release description; keep those in technical documentation or linked verification reports.
6. Always retain the latest installation ZIP in the user-facing shared project root (the checkout the user accesses through Explorer/Kodi/SMB) as `plugin.video.yawspreloaded-<version>.zip`. When releasing from an isolated worktree, copy the verified archive to the primary shared checkout too; leaving it only in an internal agent worktree is not sufficient. Keep it out of Git and after publication confirm its bytes match the attached public asset. Older installation ZIPs in the shared project root may be deleted only after the newer archive has been verified; this does not authorize deleting archives elsewhere.
7. After publishing, verify that the release targets the intended commit and that the installation archive is attached.

A release is incomplete while README version information, features, setup instructions, or installation instructions are stale, or while its release notes are written for developers instead of ordinary users.

## Live Kodi testing

For automated testing in a live Windows Microsoft Store Kodi 21.2 instance (EventServer remote control, `PrintWindow` screenshots, and `kodi.log` parsing), use `scripts/kodi_live_harness.py` and follow `docs/verification/live-kodi-testing.md`.
