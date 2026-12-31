# 002 — Storage and recovery

Status: D02 decided; implementation and failure testing pending.

## Context and evidence

[DatabaseManager and worker code](../../../src/sorting_machine.py) use SQLite history, archived_folders, undo_problems and owned_archives. JSON holds UI preferences. Each worker uses its own connection. Runtime paths depend on whether the executable is frozen.

## Proposed direction

Retain SQLite and JSON. Preserve existing data and ownership semantics. Specify crash recovery and failure diagnostics before changing schemas. Add migration, failure-injection and concurrent-access coverage in later implementation tasks.

## Alternatives and consequences

Keeping data beside the executable preserves current behavior and portability, but installation-path changes can split history and arbitrary install locations may be unwritable. A dedicated user-data directory separates installation from state, but needs discovery, backup and conflict handling for existing data. A remote database introduces network and account requirements unsupported by current workflows.

## Migration requirements

No storage relocation or schema change is approved. Any later migration must identify the old data, preserve a consistent backup, define behavior when both destinations exist, validate before switching, and retain a recoverable old copy. Never silently merge histories.

## D02 policy

- Keep `sorting_history.db` and `sorting_machine_settings.json` in the existing base directory for this release line. No automatic relocation or merge is approved. A later relocation needs an explicit migration task, including old/new location discovery and conflict handling.
- Retain history, archive ownership records, and database backup files until the user explicitly removes them. Do not add silent expiry or deletion. A future cleanup control must explain that history contains absolute paths and that deleting it can reduce undo capability. Settings can be reset independently.
- Before any future schema change affecting existing data, create a distinct SQLite backup and confirm `PRAGMA integrity_check` returns `ok`. If backup creation or validation fails, abort that migration and keep the original database available. P04 now enforces this gate for the supported additive upgrade with disposable legacy fixtures. Broader failure testing and Windows CI are still pending.
- Keep per-file `undo_problems` rows until successful restoration clears them. Persist Archives cleanup failures across restart as unresolved diagnostics, with batch/path context and an explicit retry action. P07 now stores these in `archive_cleanup_problems` and clears warnings when cleanup later succeeds or the folder is confirmed missing. Do not mark a batch fully recovered while a relevant diagnostic remains unresolved. GUI and CI checks are still pending.
- Treat filesystem moves and SQLite commits as separate failure domains. On restart, show the recorded partial state and offer inspection/retry; never infer success or automatically reverse an unrecorded move. P03/P04/P06/P10 must test failures on both sides of the boundary.
- Downgrade is unsupported for a database opened by a newer schema. An older installer may be installed, but it must not write to a newer database until compatibility is verified. Recovery uses a verified pre-upgrade backup plus the matching older app in an isolated directory, after preserving a copy of the current database and settings. Never silently overwrite or merge the newer state.

The D01 single-instance policy reduces simultaneous writers but does not replace SQLite transaction and lock testing. Ordinary SQL rollback cannot undo an external filesystem move.

