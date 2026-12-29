# Debugging guide

Stage 10 documents debugging for version 3.19 at baseline commit f86bf1332d08228214d67c92a3c668b84a821f61 on design-. No application or workflow code changed.

Existing means observed in implementation. Proposed means future work awaiting approval. Unknown means evidence is insufficient.

## First record

Capture the app version, repository commit, Windows version and display scaling, source or installed mode, selected folder type, theme/motion choice, exact action, steps, expected and actual results, full error text, and whether files moved. Reproduce with copies in a disposable folder. Sanitize personal paths, credentials and filenames before sharing.

## Diagnostic order

1. Reproduce with a small disposable fixture and preserve it.
2. Confirm version, execution mode and storage location.
3. Run the smallest relevant test.
4. Classify the layer: path validation, scan, planning, file move, SQLite, worker lifecycle, UI, packaging or release.
5. Inspect the user-facing error and relevant log.
6. Compare relative file inventories, bytes, database rows and settings before and after.
7. Use the debugger at the failing boundary.
8. Fix the cause and add a regression test when behavior should remain stable.
9. Run focused and full checks, then the relevant installer or browser check.
10. Record Pass, Fail, Skip with reason, or Not run.

Never retry sort or undo blindly after filesystem/database divergence. Preserve the database, settings and affected files first.

## Project entry points

| Area | Inspect | Evidence |
| --- | --- | --- |
| Selection/scan | validate_sort_root, ScanWorker, choose_folder | Selected path, scan errors, cancellation and file-plan count |
| Planning | FileClassifier, DestinationPlanner, ItemListModel | Extension, source path, destination and collision |
| Sorting | start_sorting, SortWorker.run, move_one_file | Progress, history row, destination contents and operation state |
| Archives | archive_empty_folders, create_archive_root, cleanup_archives | archived_folders, owned_archives, device/inode and remaining content |
| Undo | undo_session, restore_archived_folders, ReverseSortWorker.run | Batch ID, counts, undone/restored flags and problem codes |
| History | HistoryRefreshWorker.run, history_refresh_failed | SQLite integrity, query rows and session grouping |
| Settings | load_settings, save_settings, SettingsPage | JSON validity, values and save result |
| Lifecycle | request_cancel, set_paused, closeEvent, worker_finished | Worker state, operation name and terminal signal |
| Installer | build.ps1, build_installer.py, sorting-machine.iss, test-windows.ps1 | build.log, version, installer exit code and installed path |
| Release | release workflow and verify-release.sh | Tag, checksum, HTTP response and version/link agreement |

## Logs and debugger

The desktop app has no central persistent runtime log. Failure dialogs escape messages. Per-file undo problems are stored in SQLite. Packaging exceptions and subprocess output go to packaging/windows/build/build.log. GitHub Actions exposes step logs. The installer smoke script reports to Actions logs.

Useful commands from repository root in PowerShell are:

    .\\.venv\\Scripts\\python.exe --version
    .\\.venv\\Scripts\\python.exe -m pip check
    .\\.venv\\Scripts\\python.exe -m unittest discover -s tests -v
    .\\.venv\\Scripts\\python.exe -m unittest discover -s tests -p test_archive_cleanup.py -k test_file_restore_and_archive_cleanup -v
    .\\.venv\\Scripts\\python.exe -m pdb src/sorting_machine.py

The focused test passed during Stage 10. The full suite passed during Stage 8. Use pdb breakpoints around ScanWorker.run, SortWorker.move_one_file, ReverseSortWorker.restore_archived_folders, cleanup_archives, HistoryRefreshWorker.run and controller failure handlers. Avoid verbose tracing except with tiny fixtures. Remove temporary instrumentation before committing.

The release workflow uses QT_QPA_PLATFORM=offscreen for headless construction. It cannot validate rendering, focus or display performance. Do not use it for normal visible debugging.

## Database and filesystem checks

Close the app and copy the database to an isolated directory before inspection. A useful check is:

    .\\.venv\\Scripts\\python.exe -c "import sqlite3; c=sqlite3.connect('sorting_history.db'); print(c.execute('PRAGMA integrity_check').fetchone()); print(c.execute(\"SELECT name FROM sqlite_master WHERE type='table'\").fetchall()); c.close()"

Expected integrity is ('ok',). A valid database does not prove paths still exist. For undo, compare sorting_history original_path, destination_path, undone and created_folder; archived_folders original_path, archived_path and restored; undo_problems code/detail; and owned_archives identity. Do not edit rows manually first. File moves and SQL writes are not one atomic transaction. See the database recovery guide.

## Troubleshooting

| Symptom | Possible cause | Verify | Fix and recovery |
| --- | --- | --- | --- |
| Protected-folder message | Windows/app/profile root or redirect | Check validate_sort_root and path class | Choose a regular personal folder; no files should have moved |
| Fewer scan results | Permission, metadata exclusion or cancellation | Inspect scan errors and cancelled flag | Resolve access or choose another folder |
| Unexpected destination | Classification rule or changed source state | Inspect classifier and plan row | Correct rule or rescan; preview is not a lock |
| File not restored | Missing path, occupied original, permission or in-use error | Compare both paths and undo_problems | Resolve conflict and retry; never overwrite |
| Empty Archives remains | Untracked/changed identity, redirect or cleanup failure | Inspect owned_archives, identity and result code | Preserve untracked content; resolve permission; never recurse |
| Archives contains items | User or other session content | List contents and compare archive rows | Review remaining items; content is preserved |
| History refresh fails | Locked/corrupt database or read error | Copy database and run integrity check | Preserve original and validate a backup before recovery |
| Settings reset | Missing/malformed JSON or unknown value | Validate JSON and load_settings | Restore valid keys or choose settings again |
| UI does not open | Dependency, display/session or startup error | Run explicit interpreter and inspect terminal | Fix environment and use visible desktop session |
| Build fails | Python, dependency or Inno problem | Inspect first actionable build.log line | Use Python 3.12, pinned requirements and ISCC.exe |
| Installed app fails | Package or first-run problem | Run Actions smoke check and inspect installed path | Rebuild tagged commit; keep prior release |
| Checksum fails | Wrong tag or stale asset | Run verify-release.sh | Stop publication until artifact matches |
| SmartScreen warning | Current installer is unsigned | Get-AuthenticodeSignature | Follow signing decision; do not disable Windows protection |

## Reporting and recovery

Include sanitized version/commit, OS/scaling, operation, exact reproduction, fixture, error, command/result and what remained on disk and in history. Packaging reports may include build.log excerpts without credentials. GUI screenshots must be checked for private paths.

For a failure after a move, verify both paths and compensation. For undo, distinguish restored files from files still at destination. For Archives, verify ownership identity and directory contents. rmdir is intentionally non-recursive. Do not forcibly terminate a worker while a move is active.

Existing artifacts are unittest output, Actions logs and build.log. Proposed future artifacts should include commit, environment versions, test ID, expected/actual result, sanitized inventory and screenshot where relevant. Separate infrastructure failures from application failures.

## Verification and boundary

Stage 10 inspected actual handlers, worker methods, build logs, smoke guards, release checks and debugger availability. The focused filesystem test passed. No application, test or workflow code changed. No recovery command, database edit or installer rebuild ran.

Next is Stage 11, README updates. Stop until the user requests continuation.

