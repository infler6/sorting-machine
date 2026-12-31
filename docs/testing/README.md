# Testing strategy and verification

Stage 9 documented the baseline at f86bf1332d08228214d67c92a3c668b84a821f61 on design-. Stage 12 has since added tests and changed workflows. Existing means implemented; Proposed means planned coverage. Passing local tests is not equivalent to satisfying every feature acceptance criterion. The [task register](../plan/README.md) and [release readiness record](../release-candidate/README.md) hold the current acceptance status.

Read [setup](../setup/README.md), [feature guides](../features/README.md), [implementation plan](../plan/README.md), [database](../database/README.md) and [design rules](../design/README.md).

P02 adds `python -m unittest discover -s tests -v` before installer compilation in the Windows check and release workflows. Both PowerShell steps propagate a nonzero exit code, so a failing regression prevents later build/publication steps. P09–P16 add disposable file/SQLite and offscreen Qt checks; P17–P18 add generated-HTML and browser checks. The Windows check workflow now installs test dependencies before the suite and runs a disposable upgrade test after installation. Installed GUI checks and a run of the changed workflows on GitHub remain required before these tasks are marked Done.

## Existing tests and limits

[tests/test_archive_cleanup.py](../../tests/test_archive_cleanup.py) began with the eight baseline unittest cases listed below and now includes additional P05–P07 cases. They execute selected AST definitions from the active source using real temporary files and SQLite, with QThread/Signal replaced by stubs. New scanner and controller-outcome cases are in [tests/test_scan_worker.py](../../tests/test_scan_worker.py) and [tests/test_scan_outcomes.py](../../tests/test_scan_outcomes.py).

| Existing test | Evidence it provides |
| --- | --- |
| test_no_archive_records_and_repeated_cycles | Empty owned Archives removed over three cycles without archived-folder records |
| test_user_created_directory_survives | Untracked existing directory preserved |
| test_nonempty_other_session_and_user_content_survive | Non-empty directory and file preserved; archive_nonempty reported |
| test_changed_identity_is_preserved | Modified stored inode prevents removal |
| test_cleanup_failure_does_not_break_undo | Simulated rmdir denial reports archive_cleanup |
| test_cancelled_undo_still_cleans_empty_archive | Pre-cancelled undo cleans eligible empty Archives and emits cancelled completion |
| test_collision_preserves_archived_folder_and_reports_it | Existing original directory and archived copy preserved; collision reported |
| test_file_restore_and_archive_cleanup | File content restored, undone set and empty Archives removed |

Important limits found by inspection:

- Tests use simplified table definitions rather than the production DatabaseManager initializer.
- is_path_redirect is replaced by a lambda using is_symlink/is_junction. This does not exercise the actual reparse-point helper.
- Signal instances are class attributes with shared event lists. Assertions that only check a non-empty event list can pass because an earlier test emitted an event. Proposed: clear/isolate signal recordings per test and assert each run's exact emissions.
- timestamp_now is not included in the extracted namespace. Future tests entering record_problem need the real helper or an explicit deterministic replacement.
- The other-session test uses a named directory, not an actual second session's history records.
- Pre-cancellation is not evidence of cancellation during a move or while paused.
- No Qt event-loop, GUI focus, comprehensive sorting, migration or performance coverage is provided by this suite.

These are testing gaps, not newly implemented fixes. Stage 8 ran all eight tests successfully under Python 3.12.16, checked dependencies and created the actual window offscreen with temporary storage. That offscreen harness is not a committed test and does not validate visible rendering.

## Test layers and mock boundaries

| Layer | Proposed scope | Use real components | Mock only where needed |
| --- | --- | --- | --- |
| Unit | Classification, destination planning, aggregation, settings validation and problem classification | Pure functions, fixed input/output fixtures | Clock, platform preferences and intentionally injected exceptions |
| Filesystem/database integration | Sort/undo/archive, schema upgrades, history consistency, backups | Temporary filesystem and production SQLite schema | Precise failure points for denied move/commit/rmdir |
| Worker/event-loop integration | Progress, terminal signals, pause/cancel and shutdown | QApplication, QThread and event delivery | User actions or deterministic trigger points |
| GUI end-to-end | Choose, preview, confirm, sort, inspect history, undo and settings restart | Actual UI and disposable folders | No fake filesystem results for the main successful journey |
| Packaging | Versioned build, install, launch and update | Built installer on disposable Windows runner/VM | No stubbed installer success |
| Website | Navigation, reduced motion and release targets | Browser rendering and HTTP responses | Stable local assets for deterministic interaction tests; separate live-link checks |

Do not mock the code whose correctness is being asserted. In particular, ownership identity, production schema initialization and file-content preservation need direct integration evidence. Use bounded waits on signals/events rather than arbitrary sleeps. Record a timeout as a failure with diagnostics.

## Deterministic fixtures

Proposed fixtures create a unique test root, explicit tiny file contents and their original relative paths. Include mixed-case extensions, extensionless files, Unicode names, deep paths, empty nested folders, decoration files, collisions and one untracked Archives directory. Use fixed logical batch identifiers and controlled timestamps where ordering matters.

Take before/after inventories of relative paths, file bytes and database state. Compare content, not just counts. Seed isolated history through the production schema where testing migrations or constraints. Keep historical migration fixtures separate and explain which old schema they represent.

Every connection, worker and file handle must close before removing a temporary directory. On failure, retain only the generated fixture artifacts in a documented test-output location. Never point fixtures at actual Desktop, Documents, installed history or valuable files.

Windows junction/reparse tests need platform support and may need privileges. If unavailable, record a skip with its reason and require a suitable Windows-runner check for release acceptance. A skip is not a pass for that requirement.

Permission-denial and low-space tests should use controlled disposable environments or narrowly injected failures. Do not change permissions on personal/system directories or fill the user's disk.

## Feature-to-test coverage

| Feature / critical acceptance | Existing evidence | Proposed tests / plan task |
| --- | --- | --- |
| Folder scan is read-only; invalid roots rejected | P08 scanner/controller fixtures and one production-worker disposable scan | Manual keyboard/drop, real denied-access and long-scan cancellation checks remain; P08 |
| Preview destinations deterministic and readable | Repeated mixed-case/extensionless/collision scan and preview-to-recorded-move fixture | On-screen full-path review and changed preview inputs; P09 |
| Confirmed sort preserves content on failure | No full sort integration suite | Actual move/history sequence, collision, commit failure and compensation; P10 |
| Archiving preserves non-empty/untracked content | Targeted cleanup tests | Actual archive creation, nested structure, ignored files and two real sessions; P06/P10 |
| Undo restores exact batch and leaves collisions | File restoration and folder collision cases | Partial/cancelled undo, missing paths, commit failure, repeated undo and cross-session isolation; P05/P06 |
| Diagnostics explain remaining items | Count assertions only | Current-state precedence, literal path rendering, persistence if selected; P07 |
| History totals/order/filters match records | Disposable production-schema batch fixtures and offscreen filter; refresh error preserves prior sessions | Live keyboard filtering and CI; P12 |
| Pause/cancel/close preserve completed work | Paused pre-cancelled sort and registered-worker busy guard | Live pause/resume, close while busy and fatal worker exit; P11 |
| Analysis chart/table totals agree | Zero/one/many aggregation, Others reconciliation, partial inputs and offscreen accessible text | Minimum-size/DPI/Narrator checks; P13 |
| Appearance persists and remains accessible | Offscreen startup only | Restart, malformed settings, save denial, theme/DPI/focus and motion checks; P14–P16 |
| Storage migrates and backs up correctly | Stage 4 temporary probes | Maintain legacy fixtures, repeated initialization, backup failure and corruption recovery; P03/P04 |
| Installer runs and upgrades compatibly | Existing v3.19 asset and setup copy match; Windows upgrade test added to CI | Execute upgrade on disposable runner with representative history/settings; signing remains deferred; P19/P20 |
| Website navigation/downloads work | Generated source parity, static checks, headless Chrome smoke and v3.19 artifact download/hash pass | Visible keyboard/mobile review and deployed URL checks; P17/P18 |

Accounts, login/session revocation, cloud synchronization and IPC endpoints do not exist in the current product, so tests for those features are not applicable. Denied OS filesystem access and public download failures are applicable.

## Negative and recovery cases

Proposed acceptance tests should separately exercise missing source, non-file source, occupied target, permission denial, path changed after preview, reparse-point ancestors, invalid settings, unreadable database, migration failure, backup failure and interrupted operations.

For each case assert user-content preservation, correct remaining location, committed history, accurate terminal state and actionable feedback. An exception alone is not sufficient evidence of safe behavior. Cancellation must preserve completed work and avoid claiming the remaining items were restored.

Test restart after partial work. Restore a backup only in an isolated recovery fixture and verify that database paths correspond to actual file locations. An old database snapshot cannot reverse later filesystem moves automatically.

## UI accessibility and platform checks

Proposed manual matrix uses the default 1340 × 860 and minimum 1100 × 720 logical windows, plus 125%, 150% and 200% Windows scaling. Exercise every theme, long paths and large lists.

For each primary journey verify Tab/Shift+Tab, Enter/Space, Escape where applicable, visible focus, focus restoration after dialogs, accessible names, readable full-path details and Narrator announcements. Charts need equivalent text/table data.

Verify Windows animation preferences and explicit app motion choices separately. Existing code defaults to fade when Windows animations are off; do not record that as full animation suppression. Proposed stronger behavior requires implementation and subsequent tests.

Offscreen tests cannot prove visual contrast, Narrator behavior, physical display refresh rate or actual GPU performance. Avoid claiming a universal 90–120 FPS result from timer callbacks.

## Local and CI commands

Run these existing local commands from repository root in PowerShell after [setup](../setup/README.md):

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

To isolate one existing case:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_archive_cleanup.py -k test_file_restore_and_archive_cleanup -v
```

The full-suite command passed in Stage 8. The filtered command is standard unittest invocation and was not executed during this stage.

[Check Windows installer](../../.github/workflows/check-windows-installer.yml) runs on main pushes, PRs and manual dispatch. It uses Python 3.12, runs unittest as a failing gate, then runs `build.ps1 -InstallInnoSetup`, `test-windows.ps1` and the new disposable upgrade check. The edited workflow still needs a successful run for this branch.

test-windows.ps1 checks GITHUB_ACTIONS=true and is intended for a disposable runner. Do not spoof that guard locally. It installs the built executable and looks for a main window; it does not test sorting or upgrade compatibility.

The [release workflow](../../.github/workflows/sorting-machine-release.yml) checks tag/version agreement, builds and installs the executable, creates checksums, uploads release artifacts and verifies the downloaded upload. Its artifact retention is three days. [verify-release.sh](../../verify-release.sh) verifies a published download from Git Bash using bash verify-release.sh v3.19.

The website commands are `python tools/build_site.py --check`, `python -m unittest discover -s tests -p test_website.py -v`, `node tools/site-browser-smoke.mjs` and `python tools/verify_site_release.py`. A full local installer build remains unavailable without Inno Setup; the Windows runner supplies that evidence.

## Failure evidence and reporting

Existing output includes unittest console tracebacks, GitHub Actions step logs and packaging/windows/build/build.log. Proposed test artifacts should include commit, Python/Qt/Windows versions, test ID, fixture seed, expected/actual result, traceback, relative filesystem inventory and sanitized database rows. GUI failures should include a screenshot and relevant focus/status description.

Use a documented ignored artifact directory when implemented; none is created by this stage. Exclude credentials and real user paths. CI artifact retention must be explicit. Do not upload an entire user's history database.

A test result should be Pass, Fail, Skip with reason, or Not run. Separate infrastructure failures from application failures. Record known baseline failures; do not hide them by broad exception handling or silently weakening assertions.

## Release gates and completion

Proposed gates are passing relevant unit/integration checks, real Windows install/launch, selected upgrade/recovery cases, accepted UI checks and artifact/version/link verification. Unimplemented or skipped critical criteria require an explicit release decision, not a green label.

Stage 9 inspected existing tests, CI and the implementation plan and documented the mock/schema weaknesses above. No new tests were written or rerun solely for this documentation change. Later implementation must strengthen evidence before closing the corresponding plan tasks.

Stage 10 and Stage 11 documentation are complete. Stage 12 implementation remains in progress; use the task register and release readiness record for the next checks.

