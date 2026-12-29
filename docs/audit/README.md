# Stage 1 repository audit

Status: complete for the inspected snapshot. Stage 2 has not started.

## Evidence and scope

Audited commit `f86bf1332d08228214d67c92a3c668b84a821f61` on local branch `main`; GitHub main matched through `git ls-remote`. The checkout is `C:/Users/infle/.codex/visualizations/2026/12/13/01a27066-0d41-7d23-b0dc-9577d1822fb1/release-319`. The previously used OneDrive project directory was unavailable, so this existing release checkout is the audit project.

Existing means observed in tracked source or configuration. Proposed means an audit recommendation, not implementation approval. Unknown means evidence is insufficient. Decided means explicitly accepted by the user. Only the Stage 1 documentation scope is Decided.

No tracked AGENTS.md or checkout-local AGENTS.md was found. Existing untracked `.release-verify/` was preserved. No application, build or workflow code was changed. No new branch is needed for Stage 1; the guide reserves `design-` for Stage 3.

## Project details

| Item | Verified finding |
| --- | --- |
| Purpose | Sorting Machine 3.19 organizes local files by extension, previews moves and records undo history |
| Users | Windows users organizing selected folders |
| Platforms | Windows installer uses x64compatible; build enforces Python 3.12; Windows 11 is advertised on the website. Exact older Windows support is Unknown |
| Operation | Local desktop application with an independently hosted static promotional website |
| Offline | Desktop sorting and history use local files. Installer downloads require network access |
| Accounts | No account, login, server session or role implementation found in active app |
| Distribution | PyInstaller, Inno Setup, GitHub Releases, repository setup copy and website links |
| Status | Released 3.19; eight filesystem regression tests pass in this audit. GUI and installer were not rerun during Stage 1 |

## Repository map

| Paths | Responsibility |
| --- | --- |
| [src/sorting_machine.py](../../src/sorting_machine.py) | Single active desktop module, main entry point, Qt UI, workers, database, settings and filesystem operations |
| [index.html](../../index.html), [indexupdatedsrmachine3.html](../../indexupdatedsrmachine3.html) | Bundled static website copies containing styles, fonts, art, scripts and download links |
| [requirements.txt](../../requirements.txt), [requirements-build.txt](../../requirements-build.txt) | Runtime and packaging dependency declarations |
| [packaging/windows/](../../packaging/windows/) | Installer build helper, Inno script, license and branding assets |
| [sorting-machine.spec](../../sorting-machine.spec) | Alternative PyInstaller specification pointing to active source |
| [build.ps1](../../build.ps1), [build.sh](../../build.sh) | Windows build entry and Git Bash wrapper |
| [test-windows.ps1](../../test-windows.ps1), [verify-release.sh](../../verify-release.sh) | Installation/launch verification and release checksum verification |
| [tests/test_archive_cleanup.py](../../tests/test_archive_cleanup.py) | Eight worker/filesystem regressions with Qt signals stubbed |
| [.github/workflows/](../../.github/workflows/) | Windows build check and tagged/manual release publication |
| [.github/sorting-machine-source.json](../../.github/sorting-machine-source.json), [.github/sorting-machine-kit.txt](../../.github/sorting-machine-kit.txt) | Packaging inventory and kit location |
| [setup/](../../setup/) | Published installer copy and installation instructions |
| [archive/backups/](../../archive/backups/) | Five historical Python snapshots, not active application entry points |
| [docs/repository-files.json](../repository-files.json) | Existing tracked-file inventory |
| Root Markdown, LICENSE and Git attributes/ignore files | Project, development, release, licensing and maintenance documentation |

No separate backend service, shared package, nested active application, npm manifest or dependency lockfile was found. Historical source snapshots, embedded third-party Three.js/font code, binary installer/assets, caches, Git internals and downloaded verification output were excluded from rewrites and exhaustive code review. Their roles were inventoried.

## Architecture and stack

Existing runtime is Python with PySide6 6.9.3; packaging pins PyInstaller 6.16.0. Python 3.12 is enforced by build.ps1 and used by CI. Inno Setup 6 and windows-2025 runners are referenced, without a pinned Inno patch version. Requirements pin direct packages but do not provide a complete transitive lock.

The desktop main() starts QApplication and the main window. ScanWorker builds the preview; DestinationPlanner determines destinations; SortWorker moves files and records history; ReverseSortWorker restores archived folders before files; HistoryRefreshWorker groups sessions and diagnoses unresolved items. QThread workers communicate with the GUI using signals and separate SQLite connections. Filesystem access occurs with the current OS user's permissions.

The installer helper parses and modifies a generated copy of source to add branding and first-launch UI. Therefore the bundled application is not byte-identical to the raw source module. build.log is written beneath packaging/windows/build. The root spec is a second packaging path and needs explicit maintenance expectations.

The website is a separate WebGL tour and installer download surface. It does not execute desktop sorting. GitHub Releases hosts the executable. Vercel hosting is established by this project's prior verified deployment, but account-side configuration is not stored in the inspected tree and was not re-audited here.

## Features and implementation status

| Feature | Status and evidence |
| --- | --- |
| Recursive scan, extension categories and preview | Existing in ScanWorker, FileClassifier and DestinationPlanner |
| Sorting, conflict avoidance and risk confirmation | Existing in SortWorker, validate_sort_root and assess_sort_risk |
| Empty-folder archiving | Existing in archive_empty_folders |
| Session undo and problem diagnosis | Existing in ReverseSortWorker and HistoryRefreshWorker |
| Empty Archives cleanup | Existing in create_archive_root and cleanup_archives; targeted tests pass |
| Pause/cancel and progress | Existing worker events and operation dialog signals |
| Analysis and history pages | Existing AnalysisPage and HistoryPage |
| Theme, motion and settings | Existing SettingsPage, theme definitions, load_settings/save_settings |
| Offline desktop operation | Existing local storage and filesystem design; no network client found in active app |
| Website tour/downloads | Existing bundled HTML; browser rendering not exercised in this audit |
| Login, cloud sync, automatic updates | No implementation found; no decision to add these features |
| Comprehensive GUI/accessibility testing | Unknown coverage beyond installer launch smoke check |

## Storage and data flow

[DatabaseManager](../../src/sorting_machine.py) creates/upgrades SQLite tables directly; no separate migrations framework exists.

- sorting_history records batch, original/destination paths, filename, timestamp, undone state and created-folder flag. It has a batch/undone/id index.
- archived_folders records original and archived directory paths, batch, timestamp and restored state, with a batch/restored/id index.
- undo_problems uses record_id as its primary key and stores batch, code, detail and timestamp, with a batch index.
- owned_archives is lazily created by ensure_archive_tracking and stores directory path plus device/inode identity as text.

Moves occur before history commits, with best-effort filesystem rollback after database failure. This is not an atomic transaction spanning the filesystem and SQLite. Undo uses original paths and batch records; collisions are preserved rather than overwritten. A database backup is attempted when introducing undo_problems to existing history.

Source mode stores sorting_history.db and sorting_machine_settings.json at the repository root. Frozen mode stores them beside the executable. Settings use a temporary file followed by os.replace. Installer default location is the user's LocalAppData Programs directory. Personal filesystem paths are sensitive data, and backups require the same care as the primary database.

## Authentication, configuration and trust boundaries

Existing desktop access relies on the OS account and filesystem permissions. No role matrix or application credentials were found. Path checks reject protected roots and redirected paths in sorting. Undo handling should receive separate review; sorting guards alone do not prove every undo path is protected against concurrent filesystem changes.

Configuration is local constants and JSON settings. Git ignore rules exclude databases, recovery reports, .env files and signing-key extensions. These ignore rules are not proof that Git history contains no secrets; no exhaustive history secret scan was performed. GitHub release publication uses the workflow token with contents-write permission in the publish job. No executable-signing step was found in the reviewed packaging files.

## README inventory and proposed updates

| Existing README | Audit assessment / Proposed follow-up |
| --- | --- |
| [Root](../../README.md) | Current 3.19 download information; add documentation index in Stage 11 |
| [setup](../../setup/README.md) | Installation, checksum and Archives testing instructions present; expand tested upgrade/recovery evidence later |
| [archive/backups](../../archive/backups/README.md) | Correctly identifies historical snapshots; preserve |

No incorrectly named readme.ms was found in this checkout. Root DEVELOPMENT, WINDOWS-BUILD, RELEASE-PROCESS, CHANGELOG and PROJECT-HISTORY guides were also inventoried. New Stage 1 documents supplement these guides rather than replace them.

## Verification

Commands run from the checkout root in PowerShell unless indicated.

| Check | Result |
| --- | --- |
| git status --short; git branch --show-current; git rev-parse HEAD | main at the audited SHA; pre-existing .release-verify directory retained |
| git ls-files and README/AGENTS discovery | Active modules, scripts, assets, website copies and snapshots accounted for |
| git ls-remote origin refs/heads/main | Remote main matched the local SHA |
| uv --cache-dir ../.uv-cache run --no-project --no-python-downloads python -m unittest discover -s tests -v | All eight tests passed; local interpreter is managed by uv, not the enforced Python 3.12 build environment |
| Source/schema/workflow inspection | Entry points, four tables, build chain and release permissions verified statically |

Discovered project commands not executed in Stage 1 include build.ps1 -InstallInnoSetup, test-windows.ps1 and bash verify-release.sh v3.19. build.sh requires Git Bash on Windows and PowerShell 7. Full build, live GUI, packaging, sign-in-free browser rendering and destructive filesystem manual scenarios were not rerun for this documentation-only audit.

## Gaps, risks and unresolved decisions

1. Existing CI builds and launches the installer but does not invoke tests/test_archive_cleanup.py. Proposed: wire the suite into CI in a later implementation task.
2. The eight tests extract selected AST definitions and stub Qt. They do not establish full GUI, migration, concurrency, accessibility or exhaustive undo correctness.
3. owned_archives only tracks witnessed creation. Legacy untracked directories remain. Cleanup warnings are immediate, not persisted into Undo History. These limits are documented in 3.19.
4. cleanup_archives runs on the normal worker path, not a finally block. An unexpected failure before that call can skip cleanup. The original issue's “every undo attempt” expectation needs additional failure-path coverage.
5. No full migration/recovery/version compatibility suite was found. Filesystem rollback is best effort and needs failure injection tests.
6. Two bundled website files duplicate code/assets. There is no editable website source tree or bundling command in this repository. Decide the canonical website editing/build workflow.
7. The existing JSON inventory describes tracked files before this audit. It will need the new documentation entries during the documentation integration stage.
8. Historical v3.18 examples and history entries are not automatically stale. verify-release.sh still uses v3.18 as a usage example.
9. Exact supported Windows versions, signing policy, minimum hardware, release rollback policy and supported concurrent application instances remain Unknown.
10. Confirm whether the unavailable OneDrive project contains newer uncommitted work before treating this checkout as the sole development source.

## Stage boundary

Stage 1 is complete for the available, current GitHub checkout. No architecture decision, design branch, application fix, migration or deployment was performed. Next is Stage 2, architecture and technology decisions, only after the user says “Continue to the next stage.”

