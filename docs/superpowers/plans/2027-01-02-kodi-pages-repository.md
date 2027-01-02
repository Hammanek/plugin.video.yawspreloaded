# Kodi GitHub Pages Repository Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Publish a native Kodi repository on this repository's `gh-pages` branch so users can install once and receive future stable YAWsP releases through Kodi updates.

**Architecture:** A small stdlib generator validates and stages release ZIPs, their declared assets and the Kodi catalog. The existing `gh-pages` tree is the append-only source of historic files; one serialized workflow rebuilds metadata from the published release tag and commit without trusting later `main` bytes. A one-time dispatch seeds 2.5.7, then native Kodi 21.2 update testing proves the real 2.5.6 → 2.5.7 path.

**Tech Stack:** Python 3.8+ stdlib (`zipfile`, `xml.etree`, `pathlib`, `hashlib`), GitHub Actions, `gh` CLI, GitHub Pages branch deployment, Kodi `xbmc.addon.repository`.

**Spec:** [Kodi Pages repository design](../specs/2027-01-02-kodi-pages-repository-design.md)

## Global Constraints

- Do not change plugin runtime code, its 2.5.7 version or the already published plugin ZIP. No new Python dependencies or GitHub Actions.
- Public root is `https://hammanek.github.io/plugin.video.yawspreloaded/`; repository identity/version is `repository.yawspreloaded` / `1.0.0`.
- Stable releases only. Publication is serialized, non-force and append-only: identical existing files are reused, differing bytes at an existing filename are rejected.
- Resolve the release tag commit, require `tag == "v" + version`, require that commit in freshly fetched `origin/main`, and compare the downloaded asset byte-for-byte with `verify_release` in a clean detached checkout of that exact commit.
- Never print GitHub credentials, Webshare/TMDB credentials or signed URLs. Do not print or expose local Kodi settings during live verification.
- No fake future plugin release for testing. Preserve previous repository versions and declared asset files.

## Review Focus

- Crafted absolute/traversal/symlink ZIP members or duplicate/misleading manifests must fail before touching Pages bytes — Task 1 adversarial ZIP tests.
- A tag, manifest, asset filename, archive contents or detached release commit mismatch must not publish — Tasks 1–2 offline tests and Task 4 tag validation.
- Concurrent/rerun publication must not delete or substitute a previous archive; different bytes at the same name must fail — Task 1 collision/idempotence tests and Task 4 repeated dispatch.
- Missing externally hosted `<assets>` files must fail catalog generation — Task 1 missing/unsafe-assets tests.
- The live result must be a native Kodi update from public 2.5.6 to 2.5.7, not merely a repository install or catalog fetch — Task 5 version comparison and sanitized logs.

---

### Task 1: Validate and stage a complete Kodi catalog

**Files:**
- Create: `scripts/kodi_repository.py`, `distribution/repository.addon.xml`, `distribution/index.html`, `tests/test_kodi_repository.py`.
- Reuse: `resources/icon.png` as repository icon input; do not add it to plugin runtime selection.

**Interfaces:**
- `read_archive(archive_path) -> (addon_id: str, version: str, manifest_bytes: bytes, assets: dict[str, bytes])`: validate one rooted regular-file ZIP and declared regular assets before any write; reject unsafe/duplicate/symlink/non-`addon.xml`-root inputs.
- `stage_archive(site_root, archive_path, expected_id, expected_version) -> (addon_id, version)`: stage `<id>/<id>-<version>.zip` and every declared asset below `<id>/`; atomically accept identical reruns and reject any differing existing destination without partial writes.
- `create_repository_archive(template_path, icon_path, site_url, output_path) -> None`: build the root-folder `repository.yawspreloaded` ZIP with Kodi 21 `<extension point="xbmc.addon.repository"><dir>…</dir></extension>`, HTTPS `info`, `checksum` and `datadir zip="true"`.
- `write_catalog(site_root) -> (xml_bytes: bytes, md5_hex: str)`: validate staged archive sets and sibling assets, emit one `<addons>` root plus `addons.xml.md5`; write only after all inputs pass.
- CLI: `init --site PATH --template PATH --icon PATH --index PATH --site-url URL`, `stage --site PATH --asset PATH --tag vX.Y.Z`, and `catalog --site PATH`.

- [ ] Write failing tempdir tests for initial repository/plugin staging (including UTF-8 BOM and a Unicode summary), exact repo XML `<dir>` entries, single `<addons>` collection, MD5 bytes, unchanged second run and preservation of an older archive. Use synthetic versioned ZIPs plus the real icon.
- [ ] Write failing adversarial tests: absolute/`..`/backslash paths, duplicate names, symlink/nonregular members, malformed/mismatched manifest, tag/version mismatch, missing/escaping external assets and different bytes at the same output filename. Assert pre-existing file bytes remain intact on every failure.
- [ ] Run `python -B -m unittest tests.test_kodi_repository -v` and observe the missing generator and rejected-path failures; do not ship fixtures containing secrets.
- [ ] Implement only the interfaces above, the Czech repository/index templates and ordinary `100644` ZIP members. Keep all ZIP paths POSIX, repository/plugin archives directly one level below site root and copies staged in memory until all conflict checks pass.
- [ ] Rerun focused tests and confirm expected PASS, including zero output for an idempotent rerun and exactly one MD5 for the catalog bytes.
- [ ] Commit `feat: add validated kodi pages repository generator`.

### Task 2: Automate release publication and expose user instructions

**Files:**
- Create: `.github/workflows/kodi-repository.yml`.
- Modify: `README.md`, `TECHNICAL.md`, `tests/test_documentation.py`.

**Interfaces:**
- Workflow dispatch input `tag` is required; release events use `github.event.release.tag_name`. Both select the identical download/validation/stage path.
- Job `publish` has `contents: write`, concurrency `pages-publish`, `cancel-in-progress: false`, and uses only the existing pinned checkout/setup-python actions.

- [ ] Add failing documentation/workflow tests that require the visible **Automatické aktualizace** README heading near **Instalace**, exact repository ZIP URL, one-time Kodi instructions, preserved manual release ZIP instructions, dispatch+release triggers, prerelease rejection, serialized non-force publication and immutable detached-tag validation.
- [ ] Run the selected documentation tests and observe missing README/workflow evidence.
- [ ] Add the workflow with three source boundaries: current workflow/generator checkout, clean detached release-tag checkout for `verify_release`, and restored `gh-pages` worktree. Fetch the tag and `origin/main`, peel the tag, assert `v` matches the asset version and ancestry, download exactly one uniquely named asset, rebuild/compare expected archive bytes, then invoke Task 1 `catalog`/`stage` and focused tests before the only non-force push.
- [ ] Bootstrap a missing `gh-pages` checkout from Task 1 `init`; otherwise check out existing `gh-pages`. Preserve history. Use repository-scoped GitHub CLI authentication already provided by Actions without printing tokens.
- [ ] Document in README next to installation: download `repository.yawspreloaded-1.0.0.zip`, **Doplňky → Instalovat ze souboru zip**, enable automatic Kodi updates, and retain manual release installation. Document safety/append-only publication and public URL in TECHNICAL.
- [ ] Run documentation, generator and YAML/static review checks; then run full `python -B -m unittest discover -s tests` and `python -B scripts/verify_release.py`.
- [ ] Commit `feat: automate kodi repository releases and instructions`.

### Task 3: Review and merge the distribution tooling

**Files:**
- Review the complete spec Task 1 + Task 2 branch diff, not production addon behavior.
- Create: `docs/verification/2027-01-02-kodi-pages-repository.md` only from observed verification results.

**Interfaces:** Clean `main` contains the tooling synchronously in feature and primary checkouts; plugin 2.5.7 public asset bytes remain unchanged.

- [ ] Obtain one independent whole-branch review limited to security, atomicity, Kodi repository compatibility and live-test truthfulness. Resolve every actionable finding through a new regression before continuing.
- [ ] Re-run full tests and release verification, inspect the exact commits and fast-forward the approved branch to `main` without force or unrelated changes.
- [ ] Push `main`; wait for the public Offline tests workflow Python 3.8 and 3.12 both to pass. Keep the previously released tag and asset unchanged.
- [ ] Push only intended documentation/tooling commits; record actual commands, conclusions and any unverified state in the verification report.

### Task 4: Publish the existing 2.5.7 repository safely

**Files:**
- Remote-only: `gh-pages` root artifacts and GitHub Pages `legacy` branch deployment.
- Update: `docs/verification/2027-01-02-kodi-pages-repository.md`.

**Interfaces:** Public repository ZIP URL from the spec; no new addon release is created.

- [ ] Create or initialize `gh-pages` through dispatch of `kodi-repository.yml` with `tag=v2.5.7`; use Settings → Pages → **Deploy from a branch → `gh-pages` / root** (or equivalent official API) and await a successful Pages build.
- [ ] Independently fetch `index.html`, `addons.xml`, `addons.xml.md5`, repository ZIP, plugin ZIP and both declared icons. Assert HTTP 200, non-secret content, catalog/<dir> semantics, correct MD5 and plugin asset byte identity to the v2.5.7 GitHub release.
- [ ] Repeat the same dispatch. Confirm no historical substitution, no duplicate plugin entry, identical assets and a clean/idempotent catalog.
- [ ] Record actual public evidence and failed/unverified conditions in the verification report; do not call the Pages job a Kodi update test.

### Task 5: Prove a native Kodi update and close cleanly

**Files:**
- Modify only the technical verification report from real results; no addon runtime code.

**Interfaces:** Existing tested public 2.5.6 and 2.5.7 assets; recovery backups remain outside Git and contain no copied secrets in logs/reports.

- [ ] Back up the current installed addon runtime and addon data without printing settings. Prepare an isolated/restorable Kodi 21.2 test state with the public 2.5.6 plugin installed.
- [ ] Install `repository.yawspreloaded` from public Pages, enable repository updates and request a native refresh/update. Require the installed `addon.xml` and all runtime files to match public 2.5.7 afterward, with no unexpected authentication data in captured output.
- [ ] Verify Webshare/TMDB read-only smoke only if already configured; restore the test environment to the intended latest release if any test state remains. Record exact evidence and any user-visible limitations.
- [ ] Run final full tests, `verify_release`, `git diff --check` and both checkout status checks. Finish with zero actionable review findings, public catalog/release consistent, and no untracked artifact left in Git or a temporary Kodi profile owning the user's ongoing session.
