# Architecture and technology decisions

Stage 2 documentation is complete for commit f86bf1332d08228214d67c92a3c668b84a821f61. No application changes are included. Read the [audit](../audit/README.md) for the repository inventory and inspection limits.

Existing denotes verified implementation. Proposed denotes a recommendation awaiting implementation approval. Decided is reserved for user-approved scope or choices. Unknown denotes an unresolved requirement. Continuing Stage 2 authorizes documentation, not acceptance of every proposed change.

## System boundaries

```mermaid
flowchart LR
    User --> UI["Qt UI and controller"]
    UI --> Scan["Scan and destination planning"]
    UI --> Sort["Sort worker"]
    UI --> Undo["Undo worker"]
    UI --> History["History refresh worker"]
    Scan --> FS["Selected filesystem"]
    Sort --> FS
    Undo --> FS
    Sort --> DB["Local SQLite"]
    Undo --> DB
    History --> DB
    UI --> Settings["Local JSON settings"]
    Browser --> Website["Static website"]
    Website --> Releases["GitHub installer releases"]
```

All desktop components currently live in [src/sorting_machine.py](../../src/sorting_machine.py). These are logical boundaries, not separately deployed services or existing Python packages.

| Component | Existing responsibility and interface | Boundary |
| --- | --- | --- |
| main / SortingMachine | QApplication startup, selected folder, file plan, operation state, settings, dialogs and worker lifecycle | GUI event loop |
| FileClassifier / DestinationPlanner | Extension grouping and proposed destinations | Local planning logic |
| ScanWorker | Traverse selected root, produce preview and errors, report progress | QThread |
| SortWorker | Validate and move files, record batch history, archive emptied folders | QThread with filesystem access and own SQLite connection |
| ReverseSortWorker | Restore folders/files for a batch, preserve collisions, update history and clean tracked empty Archives | QThread with filesystem access and own SQLite connection |
| HistoryRefreshWorker | Query and group sessions, diagnose remaining items | QThread with own connection |
| DatabaseManager | Schema upgrades, main connection, history access and backups | SQLite persistence |
| Settings helpers | Load defaults or JSON; write temporary file then replace | Local persistence |
| Qt widgets, themes and motion | Render views and interactions | UI only in intended responsibility |
| Website HTML | Explain app and link to installer | Separate browser runtime, no desktop bridge |
| Packaging scripts | Prepare branded source copy, build executable and installer | Build-time subprocesses |

## Typical user flows

### Start, scan and sort

1. main() creates QApplication, loads settings, constructs SortingMachine, applies theme and displays the window.
2. The user selects a folder. Validation checks protected roots and redirected paths; ScanWorker constructs the proposed move list.
3. The controller holds selected_folder, file_plan, scan_errors and scan_cancelled. The preview exposes proposed destinations before confirmation.
4. start_sorting checks eligibility, copies the plan, creates SortWorker and connects progress, stage, completion and failure signals. Undo controls are disabled while the operation starts.
5. The worker checks current filesystem state again, creates category directories, moves files and commits history. A failed history write triggers best-effort restoration of the moved file.
6. After a complete pass, eligible empty folders are moved into Archives and recorded. Cancelled sorting skips archiving.
7. The result updates analysis/history and returns the UI to an available state.

A preview is not a filesystem lock. Other processes can change files before or during execution.

### Undo and cleanup

1. Select a batch in Undo History; the controller reads outstanding move and archived-folder records and shows confirmation.
2. ReverseSortWorker restores archived folders before files. Existing original paths are preserved, not overwritten.
3. Each restored file updates its history row. File failures are classified and recorded separately in undo_problems.
4. Cleanup checks session roots from history, verifies owned_archives identity and calls rmdir only. Non-empty, replaced or untracked directories are preserved.
5. The worker emits problem counts and completion. The controller displays the result and refreshes history.

Existing limits include cleanup warnings that are not persisted and exceptional exits that can bypass normal cleanup. The Stage 1 audit identifies these as proposed follow-up work rather than completed guarantees.

## State, processes and concurrency

The GUI maintains operation and worker references, session summaries and the current plan in memory. Durable history is SQLite; UI preferences are JSON. Pausing/cancelling uses threading.Event and cooperative checks between operations. An operation already moving a file is allowed to finish. The main window refuses closure while work or history refresh is active, then closes its database connection.

QThreads share a process; they are not an OS isolation boundary. Signals carry progress and results back to the GUI. The app contains no observed IPC server, native web bridge, background daemon or single-instance coordinator. Multiple application instances and concurrent modification of the same folder remain an unresolved support policy.

The installer requests lowest privileges and defaults to the user's LocalAppData Programs directory. The running app uses current-user permissions. Filesystem authorization and protected-path validation must remain separate from UI visibility.

## Persistence, configuration and error handling

[Storage decision record](decisions/002-storage-and-recovery.md) describes SQLite and JSON. Runtime constants define version, extension categories and paths. Source mode stores data at repository root; packaged mode stores it beside the executable. No configuration server or cloud secrets are needed for normal sorting.

load_settings returns defaults for missing, malformed or unreadable JSON. save_settings returns a boolean after temporary-file replacement. The source comment referring to settings beside main.py is stale; BASE_DIRECTORY is authoritative.

Workers report progress, completion and fatal failures through signals. Individual file undo problems persist in SQLite; archive cleanup summaries do not. There is no observed central persistent runtime logging subsystem. The packaging helper writes [packaging/windows/build/build.log](../../packaging/windows/build_installer.py), including subprocess output and exceptions. Proposed diagnostic changes must redact personal paths where appropriate and define retention before implementation.

SQLite commits cannot make a filesystem move atomic. Rollback moves are best effort. Crash recovery, competing file changes and database upgrade failures require explicit tests and policy before promising guaranteed recovery.

## Offline behavior and integrations

Sorting, preview, undo, settings and history operate locally. There is no implemented synchronization or remote conflict resolution. Local conflicts preserve occupied destinations and report problems.

GitHub Actions builds and publishes releases. The website is hosted separately through Vercel and links to GitHub-hosted installers. No website-to-app API was found. Accounts, cloud sync and automatic updates are not required by any current documented user flow; adding them is deferred.

## Build, packaging, updates and rollback

The supported release path is [build.ps1](../../build.ps1), [build_installer.py](../../packaging/windows/build_installer.py), and [sorting-machine.iss](../../packaging/windows/sorting-machine.iss). Python 3.12, PySide6 6.9.3 and PyInstaller 6.16.0 are specified. Inno Setup 6 patch version and transitive Python dependencies are not fully locked.

The helper prepares a generated source copy with branding and first-run behavior before PyInstaller bundles it. The root .spec points directly at active source and can produce a different build. Canonical packaging and deterministic output need a documented maintenance policy.

Updates currently require downloading and running an installer. Release tags must match APP_VERSION. Windows CI builds, installs and opens the app. Release publication verifies checksum assets. Code signing is not configured in the reviewed scripts. A checksum supports byte comparison but does not replace publisher signing.

Proposed release gates include running regression tests in CI, validating upgrades with existing data, and keeping website links, setup copy and release metadata synchronized. Rollback must account for database compatibility; reinstalling an older executable alone is not a verified data recovery procedure.

## Decisions and implementation consequences

- [001 — Runtime and component boundaries](decisions/001-runtime-and-boundaries.md)
- [002 — Storage and recovery](decisions/002-storage-and-recovery.md)
- [003 — Packaging and distribution](decisions/003-packaging-and-distribution.md)

No framework replacement, server, account system or schema migration is Decided. The records recommend retaining the existing stack while addressing concrete reliability and release gaps.

## Verification and remaining questions

Re-read active startup, controller state, sorting/undo signal wiring, settings writes, worker cancellation, shutdown, build helper and installer configuration. Local tracked code remains unchanged at the audit SHA. This stage used static verification; Stage 1's eight passing tests are prior evidence, not a new runtime certification.

Before implementation, decide supported Windows versions, simultaneous-instance behavior, whether to move runtime data to a dedicated user-data directory, whether cleanup warnings require persistent history, and who owns executable signing and release credentials. Select a canonical editable website source and clarify the role of the root PyInstaller spec.

Next is Stage 3, UI and design rules on design-. Do not create or switch to that branch until Stage 3 is requested.

