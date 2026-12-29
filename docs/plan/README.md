# Implementation plan

Stage 7 is documentation only, based on commit f86bf1332d08228214d67c92a3c668b84a821f61 on design-. No task below was implemented during this stage. [Feature guides](../features/README.md), [audit](../audit/README.md) and [architecture decisions](../architecture/README.md#decisions-and-implementation-consequences) supply the evidence and constraints.

## Baseline and status rules

Existing release is 3.19. Stage 1's eight filesystem tests and Stage 4's temporary schema checks passed under the available local interpreter. They do not replace a fresh Python 3.12 source/build baseline for later implementation. The current CI builds and opens the installer but does not invoke the regression suite. Source, packaging and workflows remain unchanged.

Ready means prerequisites are known, not permission to skip the user's stage boundary. Proposed means unimplemented work. Decision pending requires an explicit recorded choice. Conditional tasks can be deferred only with an accepted rationale and stated consequences; dependency satisfaction must never be inferred from elapsed time or merely writing code. A task is Done only when its acceptance criteria have evidence, or is explicitly Deferred rather than Done.

Stages 8–11 remain documentation work. Stage 12 is the implementation entry point. This plan does not authorize deployment, signing purchases, credentials changes or implementation now.

## Task register

Paths in the Files/modules column are repository-relative for code and relative to docs for documentation. Proposed test/source paths are identified as new; existing extension points were checked against the repository.

| ID | Task | Dependencies | Files/modules | Acceptance criteria | Verification | Status |
| --- | --- | --- | --- | --- | --- | --- |
| P01 | Reproduce baseline on Python 3.12 | — | requirements-build.txt; build.ps1; tests/test_archive_cleanup.py | Record exact commit, interpreter and dependencies; eight tests pass; source opens and installer installs/launches | V1 and isolated V2 passed on Python 3.12.16. V3 could not run because Inno Setup 6 is unavailable in this environment; installer installation/launch remains unverified | Partial — installer check blocked |
| D01 | Resolve supported OS, concurrency and packaging policy | P01 | architecture/decisions/001-runtime-and-boundaries.md; 003-packaging-and-distribution.md | Record supported Windows versions; choose single/concurrent instance policy and canonical packaging path | Review decisions against observed baseline and update affected guides | Decision pending |
| D02 | Resolve storage, backup and diagnostic policy | P01 | architecture/decisions/002-storage-and-recovery.md; database/README.md | Choose data location, backup-failure behavior, diagnostic persistence and retention; define downgrade expectations | Record alternatives and explicit accepted outcome | Decision pending |
| D03 | Accept accessibility and motion requirements | P01 | design/README.md; features/appearance.md | Agree minimum window/DPI targets, focus behavior and reduced-motion policy | Review proposed rules and mark accepted versus deferred individually | Decision pending |
| D04 | Choose website source and signing policy | P01 | architecture/decisions/003-packaging-and-distribution.md; auth-and-security/README.md | Name canonical website source, compatibility of both HTML URLs and signing owner/provider or explicit deferral | Record publication consequences and credential responsibility without storing secrets | Decision pending |
| P02 | Run current filesystem suite in Windows CI | P01 | .github/workflows/check-windows-installer.yml; tests/test_archive_cleanup.py | A failing test fails CI before publication; passing suite runs on Python 3.12 | Observe PR run; intentionally failed test only on an isolated temporary verification branch | Proposed |
| P03 | Add maintained schema and backup regression coverage | P02 | src/sorting_machine.py DatabaseManager; tests/ new schema tests | Legacy records survive additive upgrades; repeated startup works; backup integrity and failure results are tested | V1 with disposable databases, including malformed/incompatible fixtures | Proposed |
| P04 | Implement accepted migration/recovery behavior | P03, D02 | DatabaseManager; ensure_archive_tracking; database/README.md | Only accepted policy changes applied; old state recoverable; no silent history merge or lost row | Failure injection for backup/commit/initialization; existing and new tests pass | Conditional on D02 |
| P05 | Make undo path validation consistent | P02, D01 | ReverseSortWorker; validate_sort_root; is_path_redirect; tests/ | File and archived-folder undo rejects redirected/protected destinations and preserves recoverable items | Disposable Windows fixtures for regular paths, denied access, changed ancestors and reparse points | Proposed |
| P06 | Cover exceptional Archives cleanup outcomes | P05, P03 | ReverseSortWorker.run/cleanup_archives; tests/test_archive_cleanup.py | Unexpected failure and cancellation preserve content; cleanup outcomes reported; no recursive deletion or inferred legacy ownership | Failure injection before/after restoration and cleanup; compare actual contents and committed history | Proposed |
| P07 | Handle persistent cleanup diagnostics if selected | P04, P06, D02 | problem diagnosis; ProblemsDialog; schema changes only if accepted | Every accepted diagnostic persists/retries/clears according to policy; no false fully-recovered status | Restart app after failed cleanup; verify history and message lifecycle using disposable data | Conditional on D02 |
| P08 | Validate folder-selection and scan outcomes | P02, P05 | choose_folder; ScanWorker; LandingPage; tests/ | Chooser/drop inputs share validation; empty/cancelled/error states distinct; scanning moves nothing | Scan fixtures and manual keyboard flow; compare before/after contents | Proposed |
| P09 | Test and correct destination planning edge cases | P08 | FileClassifier; DestinationPlanner; ItemListModel; tests/ | Mixed-case/extensionless/colliding names yield deterministic previews with full-path details | Pure planner fixtures plus preview-to-worker agreement tests | Proposed |
| P10 | Harden sort and archive failure handling | P09, P04, P06 | SortWorker; archive_empty_folders; tests/ | Move/commit failures retain content and accurate partial history; archive collisions preserve directories | Inject filesystem/SQL failures into disposable end-to-end sorts; then undo recorded results | Proposed |
| P11 | Verify operation lifecycle and shutdown | P10, D01 | OperationDialog; worker events; SortingMachine.closeEvent; GUI tests | No duplicate starts; pause/cancel/close behavior matches committed progress on success and failure | Qt event-loop tests and manual pause-then-cancel/close-while-busy checks | Proposed |
| P12 | Reconcile history filters and undo status | P07, P11 | HistoryRefreshWorker; HistoryPage; SessionCard; tests/ | Counts/order/filters match stored batches; refresh errors preserve previous data; partial statuses are accurate | Query fixtures plus GUI checks with completed/partial/cancelled sessions | Proposed |
| P13 | Validate analysis totals and chart alternatives | P10, D03 | AnalysisPage; build_category_stats; charts; tests/ | Zero/one/many categories reconcile across chart/table; partial totals reflect completed work | Aggregation tests and minimum-size/DPI checks; accessible text equivalent | Proposed |
| P14 | Handle settings persistence failures | P03, D03 | load_settings/save_settings; SettingsPage; tests/ | Invalid settings use defaults; denied writes show accurate persistence state; choices survive restart | Malformed JSON, permission-denied writes and restart tests without touching personal settings | Proposed |
| P15 | Implement accepted reduced-motion behavior | P14, D03 | Motion; motion_choice_from; animations; design/README.md | Accepted policy suppresses specified animations; saved preference and Windows setting interact predictably | Event-loop checks and Windows animation-setting matrix; no change to operation timing | Conditional on D03 |
| P16 | Complete focus and accessible-control behavior | P11, P12, P13, P15, D03 | custom delegates; dialogs; navigation; theme controls | All primary journeys usable by keyboard; focus visible/restored; names and chart equivalents available | Tab/Shift+Tab/Enter/Escape checks, Narrator checks and all-theme/DPI review | Proposed |
| P17 | Establish reproducible website source | D04 | index.html; indexupdatedsrmachine3.html; proposed source/build files | Chosen source produces deployable HTML; preserved public URLs and release links; documented build command | Compare generated pages and inspect both download anchors; actual browser smoke checks | Conditional on D04 |
| P18 | Add website accessibility and release-link checks | P17, D03 | website sources/tests; website guide | Tour navigable on keyboard/mobile; reduced motion respected; both download URLs and displayed version agree | Browser tests and HTTP/artifact verification; no universal FPS promise | Proposed |
| P19 | Verify upgrades and release identity | P04, P10, D01 | test-windows.ps1; packaging/windows/; distribution guide | Upgrade retains representative settings/history and correct version; installer identity preserved | Install old/current builds on disposable Windows runner; source and packaged smoke checks | Proposed |
| P20 | Implement signing if selected | P19, D04 | release workflow; packaging scripts; secure platform configuration | Artifact verifies against accepted publisher; signing credentials never committed/logged | Supported signature-verification tooling against release candidate; failure blocks publication | Conditional on D04 |
| P21 | Review dependencies and release workflow permissions | P02, D04 | requirements files; workflow action references; embedded website libraries | Document inventory/advisory review; implement accepted pin/permission changes with license preservation | Clean Windows build and functional checks after each dependency change | Proposed |
| P22 | Prepare integrated release candidate | P06, P07, P08, P09, P10, P11, P12, P13, P14, P15, P16, P18, P19, P20, P21 | APP_VERSION; CHANGELOG.md; setup guide; release workflow | Selected milestone tasks complete or explicitly deferred with reasons; full relevant checks pass; rollback documented | V1–V4 plus feature-specific GUI/manual evidence; unresolved blockers named | Proposed |
| P23 | Publish and verify selected release | P22 | GitHub release; setup/; website; README and inventory | Tag/version/installer/checksum agree; website and setup copy deliver same artifact; documentation current | Download released artifact, compare checksum, confirm HTTP and installation result | Awaiting release authorization |

Each implementation task includes updating its linked feature guide and recording its own verification result. Split a task further before editing if its reviewable scope grows beyond the stated acceptance criteria. No cross-cutting module extraction is required merely to complete this plan.

## Milestones and sequence

1. **Baseline and decisions** — P01, D01–D04. Reproduce the existing release and resolve policy choices before changing behavior.
2. **Foundations** — P02–P07. Put regression coverage into CI, establish data compatibility and address undo-path/cleanup gaps.
3. **File workflow** — P08–P13. Deliver small flows from select/scan through preview, sort, cancel, history and analysis. Each retains its own verification.
4. **Appearance and accessibility** — P14–P16 after accepted design rules. Preserve file behavior while improving feedback and access.
5. **Distribution** — P17–P21. Canonical website source, release-link checks, upgrade compatibility, signing choice and dependency maintenance.
6. **Integrated release** — P22–P23. Select actual release scope, resolve deferred-task consequences and publish only after relevant evidence passes.

Milestones are dependency gates, not calendar promises. Independent tasks may later proceed separately if ownership and shared-file edits are coordinated. No agents or concurrent implementation were requested for this stage.

## Verification commands

All commands below are discovered from the current repository. Run from repository root. Do not apply disposable-data tests to a user's working folders.

| ID | Command / environment | Purpose and limitation |
| --- | --- | --- |
| V1 | PowerShell: .\\.venv\\Scripts\\python.exe -m unittest discover -s tests -v | Existing eight regressions; requires configured Python environment. Does not prove all proposed criteria |
| V2 | PowerShell: .\\.venv\\Scripts\\python.exe src/sorting_machine.py | Source startup and disposable-folder manual journeys; may create local history/settings |
| V3 | PowerShell: ./build.ps1 -InstallInnoSetup then ./test-windows.ps1 | Existing installer build/install/launch check; can install tooling and execute installer, use a disposable Windows runner |
| V4 | Git Bash: bash verify-release.sh v3.19 | Existing release checksum check; replace tag only after a new release exists |

Stage 8 will document environment prerequisites. New feature-specific suites and browser checks are proposed verification work, not fabricated existing commands. Every GUI check should record app commit, Windows version, scaling, chosen theme, fixture and result. Preserve useful failure artifacts without copying sensitive paths or credentials into public documentation.

## Coverage and deferrals

| Feature guide | Plan tasks |
| --- | --- |
| [Folder scan](../features/folder-scan.md) | P05, P08 |
| [Preview planning](../features/preview-planning.md) | P09 |
| [Sorting](../features/sorting.md) | P10 |
| [Archiving](../features/archiving.md) | P06, P10 |
| [Undo](../features/undo.md) | P05, P06, P10 |
| [Diagnostics](../features/diagnostics.md) | D02, P07 |
| [History](../features/history.md) | P12 |
| [Operation controls](../features/operation-controls.md) | D01, P11 |
| [Analysis](../features/analysis.md) | P13 |
| [Appearance](../features/appearance.md) | D03, P14–P16 |
| [Local storage](../features/local-storage.md) | D02, P03, P04 |
| [Distribution](../features/distribution.md) | D01, D04, P19–P23 |
| [Website](../features/website.md) | D04, P17, P18, P23 |

Accounts, cloud synchronization, automatic updates, mobile desktop-app layouts and a framework rewrite remain deferred because no accepted requirement establishes them. Storage relocation and persistent cleanup diagnostics are conditional choices, not automatic migration work. Signing may remain deferred if explicitly accepted; release notes must then accurately describe the unsigned installer.

## Next executable task

After the remaining P01 installer check is available, begin **D01**. Confirm checkout status, preserve existing work, configure the documented Python 3.12 environment, run current tests and source startup with disposable files, and reproduce build/install/launch on an isolated Windows runner. Record actual results before changing code.

P01 execution record for this Stage 12 turn: checkout remains on branch design- with the documentation work uncommitted and preserved. Python 3.12.16 is active, pip check reports no broken requirements, all eight tests pass, and an offscreen source startup with temporary database/settings opens the actual Sorting Machine 3.19 window and processes events. Inno Setup 6 is absent, so build.ps1, installer creation and test-windows.ps1 were not run. P01 is Partial until that installer check is performed on an appropriate Windows environment.

The next action in this staged conversation is **Stage 8 — machine setup documentation**, not P01 execution.

## Release and recovery discipline

For each change, retain a reviewable commit and update its feature documentation. For data-sensitive changes preserve compatible backups and test recovery before release. Reverting code does not reverse filesystem moves or database migrations. Release scope must state deferred decisions and remaining known limitations.

At publication, update the executable, checksum, setup copy, website links and release documentation together, then verify actual downloaded bytes. Do not replace a working link with an unpublished asset. Preserve prior release artifacts; assess data compatibility before recommending downgrade.

## Stage verification

Re-read current feature inventory, storage/packaging decisions, workflow and guide requirements. Confirmed checkout SHA and preserved untracked stage documents and release verification files. The task dependency graph and documentation links are checked separately before completion. No runtime/build tests were rerun solely for this planning change.

No implementation task is marked Done. The progress tracker marks only Stage 7 documentation complete.

