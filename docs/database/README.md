# Database and persistence

Stage 4 documents the existing 3.19 implementation at commit f86bf1332d08228214d67c92a3c668b84a821f61. Branch design- is retained from Stage 3. No application schema, migration or production database was modified.

Existing denotes verified implementation; Proposed denotes future recommendations; Decided denotes accepted policy still requiring implementation. D02 accepts persistent unresolved cleanup diagnostics, but has not selected a schema. See [architecture](../architecture/README.md), [storage decision](../architecture/decisions/002-storage-and-recovery.md) and [active source](../../src/sorting_machine.py).

## Purpose and locations

SQLite is required by the implemented undo/history workflows. It stores paths and operation state, not copies of user file contents. DATABASE_PATH is BASE_DIRECTORY/sorting_history.db. BASE_DIRECTORY is the repository root in source mode and the executable's directory in frozen mode.

UI settings use sorting_machine_settings.json in the same base directory. load_settings defaults on malformed/unreadable data; save_settings writes a temporary file and replaces the original. Settings are separate from history and are not included by a SQLite-only backup.

There is no server database, account ownership, synchronization or seed-data service. Filesystem permissions of the current Windows account govern access. History contains potentially sensitive names and absolute paths.

## Relationships

```mermaid
erDiagram
    sorting_history ||..o| undo_problems : "logical record_id reference"
    sorting_history }o..o{ archived_folders : "logical batch_id grouping"
    sorting_history }o..o{ archive_cleanup_problems : "logical batch_id grouping"
    sorting_history {
        INTEGER id PK
        TEXT batch_id
        TEXT original_path
        TEXT destination_path
        INTEGER undone
    }
    undo_problems {
        INTEGER record_id PK
        TEXT batch_id
        TEXT code
    }
    archived_folders {
        INTEGER id PK
        TEXT batch_id
        TEXT archived_path
        INTEGER restored
    }
    owned_archives {
        TEXT path PK
        TEXT device
        TEXT inode
    }
    archive_cleanup_problems {
        TEXT batch_id PK
        TEXT archive_path PK
        TEXT code
        TEXT detail
        TEXT timestamp
    }
```

Relationships are application conventions, not SQL foreign keys. A batch has no dedicated parent table. owned_archives is matched by a derived directory path and filesystem identity; it has no SQL relationship to an individual batch. P07 adds archive_cleanup_problems keyed by batch and archive path. Internal sqlite_sequence is SQLite bookkeeping.

## Column definitions

A dash in Default means no declared default. INTEGER PRIMARY KEY columns alias SQLite rowid and generate an ID when omitted. PRAGMA reports their notnull flag as zero despite their identity semantics.

### sorting_history

Purpose: retain each successful file move and whether undo restored it. Source: DatabaseManager.create_or_upgrade_schema, SortWorker.insert_history and ReverseSortWorker.run.

| Column | Type | Nullability / key | Default | Meaning |
| --- | --- | --- | --- | --- |
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | Generated | Move identifier |
| batch_id | TEXT | NOT NULL | — | Sort session identifier |
| original_path | TEXT | NOT NULL | — | Original file path |
| destination_path | TEXT | NOT NULL | — | Sorted file path |
| filename | TEXT | NOT NULL | — | File display name |
| timestamp | TEXT | NOT NULL | — | Application-generated time |
| undone | INTEGER | NOT NULL | 0 | App treats 0/1 as pending/restored |
| created_folder | INTEGER | NOT NULL | 0 | Whether move created its category folder |

Index idx_sorting_history_batch(batch_id, undone, id) supports outstanding batch moves and batch history. Reads also order all history by id and find the newest outstanding move. No uniqueness rule prevents duplicate paths across sessions. No SQL CHECK restricts flags to 0/1 or validates timestamp/path format.

Existing lifecycle: insert after moving a file, update undone after restoring, retain completed history. No automatic expiry or history-row deletion was found. Access is through the main manager and worker connections. Proposed: define retention and duplicate/path invariants before adding constraints.

### archived_folders

Purpose: track original directory structure moved into Archives. Source: schema initializer, SortWorker.insert_archived_folder and ReverseSortWorker.restore_archived_folders.

| Column | Type | Nullability / key | Default | Meaning |
| --- | --- | --- | --- | --- |
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | Generated | Archive record |
| batch_id | TEXT | NOT NULL | — | Associated session |
| original_path | TEXT | NOT NULL | — | Original directory |
| archived_path | TEXT | NOT NULL | — | Directory inside Archives |
| timestamp | TEXT | NOT NULL | — | Recorded operation time |
| restored | INTEGER | NOT NULL | 0 | App treats 0/1 as outstanding/restored |

Index idx_archived_folders_batch(batch_id, restored, id) supports outstanding folders and batch summaries. Paths and batch IDs are not unique; there are no foreign keys or CHECK constraints.

Existing lifecycle: directory moves first, then insert/commit; restoration updates restored. Records remain after restoration. Collisions leave folders and outstanding records intact. Database failures attempt filesystem rollback.

### undo_problems

Purpose: remember the most recent per-file undo failure. Source: DatabaseManager.add_undo_problems_table and ReverseSortWorker.record_problem/clear_problem.

| Column | Type | Nullability / key | Default | Meaning |
| --- | --- | --- | --- | --- |
| record_id | INTEGER | PRIMARY KEY | Rowid semantics | Logical sorting_history.id |
| batch_id | TEXT | NOT NULL | — | Session for grouping |
| code | TEXT | NOT NULL | — | Application problem code |
| detail | TEXT | NOT NULL | Empty string | Error explanation |
| timestamp | TEXT | NOT NULL | — | Last recorded failure time |

Index idx_undo_problems_batch(batch_id) supports session lookup. record_id implies at most one stored problem per file record, but no FOREIGN KEY enforces that it exists in sorting_history. Codes are not constrained to an SQL enum.

Existing lifecycle: INSERT OR REPLACE on failure; delete when the file is successfully restored. Diagnosis can prioritize current filesystem observations over an old saved reason. Cleanup warnings for Archives are not inserted here. Failure to save/delete a problem rolls back that separate write without undoing file restoration.

### owned_archives

Purpose: record an Archives directory whose creation the app witnessed. Source: ensure_archive_tracking, create_archive_root and ReverseSortWorker.cleanup_archives.

| Column | Type | Nullability / key | Default | Meaning |
| --- | --- | --- | --- | --- |
| path | TEXT | PRIMARY KEY; no explicit NOT NULL | — | Directory path string |
| device | TEXT | NOT NULL | — | String form of stat.st_dev |
| inode | TEXT | NOT NULL | — | String form of stat.st_ino |

SQLite creates an automatic unique index for the text primary key. This ordinary rowid table does not explicitly reject NULL path values; the current application passes a string. No additional indexes or foreign keys exist.

Existing lifecycle: lazily create table; insert/replace only after creating a directory; retain entries while the directory contains content; delete the entry after successful empty-directory removal. Missing or changed directories can leave stale tracking rows. Ownership belongs to this application history, not a Windows user identity or file permission grant.

Cleanup compares recorded device/inode, rejects redirected paths and calls rmdir. No recursive deletion is used. Legacy directories without records remain preserved. Proposed: test identity reuse, path normalization/case and stale-row handling before changing this behavior.

### archive_cleanup_problems

Purpose: retain unresolved app-owned Archives cleanup warnings for session history. Source: DatabaseManager schema creation, ReverseSortWorker cleanup and HistoryRefreshWorker refresh.

| Column | Type | Nullability / key | Default | Meaning |
| --- | --- | --- | --- | --- |
| batch_id | TEXT | NOT NULL; composite PRIMARY KEY | — | Sort session |
| archive_path | TEXT | NOT NULL; composite PRIMARY KEY | — | App-owned Archives directory |
| code | TEXT | NOT NULL | — | archive_cleanup or archive_nonempty |
| detail | TEXT | NOT NULL | Empty string | Last observed error |
| timestamp | TEXT | NOT NULL | — | Last failed attempt |

The composite key keeps one current warning per session and path. A successful removal or confirmed missing folder clears rows for that path across sessions. There is no foreign key, automatic expiry or separate index. Diagnostic write failure cannot make the filesystem operation transactional; CI and installed-GUI behavior remain unverified.

## Transactions and consistency

DatabaseManager owns the GUI connection. Workers create their own connections with a 30-second timeout. The manager and its create_worker_connection helper enable foreign_keys, but workers also open direct connections and no schema foreign keys exist. WAL, custom journal/synchronous settings, user_version and a migration ledger are not configured in the inspected source.

File and archive moves precede SQL inserts/updates. Each successful operation commits separately. A database failure triggers rollback and best-effort filesystem compensation. Cancellation therefore preserves already committed work. SQLite transactions cannot atomically cover shutil.move or rmdir.

Directory creation and owned_archives insertion are also separate operations. Failed tracking insertion attempts removal of the newly created directory. Removal followed by failed SQL deletion can leave a stale row. Diagnostic writes commit independently.

Proposed invariants for later implementation are preserving user content on collisions, never claiming ownership of an untracked directory, and making partial outcomes recoverable. These need failure-injection and concurrent-modification tests, not just schema checks.

## Initialization and migrations

Current startup creates sorting_history if missing, inspects PRAGMA table_info, and adds created_folder and undone when absent, both NOT NULL DEFAULT 0. It then creates archive history, diagnostics and indexes in one transaction.

P04 detects an existing database needing additive upgrade before changing schema, creates a `before-upgrade` backup, checks its integrity, and stops if either step fails. Schema operations commit together. `add_undo_problems_table` no longer creates a backup after earlier columns have committed. This does not repair an already incompatible or corrupt database.

owned_archives is created lazily during archive operations or undo cleanup. It does not backfill ownership from old archive records. CREATE TABLE IF NOT EXISTS does not validate an existing table's full shape.

Existing migration scope is additive compatibility for expected legacy tables, not arbitrary damaged or partially incompatible databases. There is no automatic downgrade or general migration rollback implementation. Proposed: schema versions, verified backup gates and explicit recovery tests should be considered in later stages.

## Backup, restore and recovery

DatabaseManager.backup(label) uses SQLite's online backup API to create a sibling file named sorting_history.LABEL.YYYYMMDD-HHMMSS-microseconds.db. It refuses to overwrite an existing target and returns None on SQLite error. Backup files have no implemented expiry. This snapshots database state only, not the selected filesystem or settings.

Proposed recovery procedure, not an implemented app feature:

1. Stop all application instances before file-level recovery.
2. Preserve the affected database, any SQLite journal/WAL sidecars if present, settings and relevant user files. Do not delete the failed database.
3. Validate a backup copy with SQLite integrity_check and inspect its schema using an isolated copy.
4. Compare its recorded paths with actual file locations. Restoring old history does not reverse file moves.
5. Restore only after resolving that mismatch; retain the displaced state and a rollback copy.
6. Open with a compatible app version and inspect history before attempting undo.

This procedure has not been exercised end to end against an installed app. A filesystem/database mismatch requires case-specific review; do not blindly replace a database and retry all moves.

## D02 persistence and recovery policy

Retain the existing executable-adjacent database and settings paths for now. History and backup files have no automatic expiration; user-initiated removal must explain the effect on undo and recovery. Future schema changes must stop if a distinct backup cannot be created and validated with `PRAGMA integrity_check`. P04 now gates the currently supported additive upgrade; Windows CI and broader failure injection remain pending. P07 implements persistent cleanup warnings provisionally, with GUI and CI verification still pending. Downgrade of a newer database is unsupported; preserve both old and new copies and use a verified pre-upgrade backup with the matching app version in isolation. See [decision 002](../architecture/decisions/002-storage-and-recovery.md).

P07 now adds `archive_cleanup_problems(batch_id TEXT NOT NULL, archive_path TEXT NOT NULL, code TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '', timestamp TEXT NOT NULL, PRIMARY KEY(batch_id, archive_path))`. No foreign key is declared. A failed cleanup upserts the warning; a successful removal or a later confirmed missing folder deletes warnings for that path across sessions. Other warnings remain until a later retry. The table is created by the guarded additive schema upgrade, so existing databases receive a verified pre-upgrade backup. GUI and CI verification are pending.

## Development data, synchronization and retention

No production seed script exists. Use disposable fixtures from [tests/test_archive_cleanup.py](../../tests/test_archive_cleanup.py) and [tests/test_database_migration.py](../../tests/test_database_migration.py); never seed a user's history. The migration tests extract the production DatabaseManager while the archive tests simplify schema and stub Qt.

Synchronization and cloud conflict handling are not applicable to the current offline implementation. Local conflicts are handled through destination checks and partial-result reporting. Concurrent app instances remain an unresolved policy.

Retention is effectively indefinite for move/archive history and backups. undo_problems and owned_archives have targeted deletion paths only. No encryption-at-rest or application authentication is implemented. Native filesystem permissions remain the access boundary.

## Verification performed for Stage 4

The actual DatabaseManager and ensure_archive_tracking definitions were extracted through Python AST and run against temporary databases, without importing the UI or opening user databases.

- Fresh table definitions, indexes and empty foreign-key lists were inspected using SQLite PRAGMAs.
- A synthetic legacy table missing undone and created_folder was upgraded; its existing row retained ID 1 and received both zero defaults.
- The before-3.11 backup was created when history existed and diagnostics did not.
- An explicit backup passed integrity_check with result ok.
- Reopening and repeating initialization succeeded.
- The corrected verification script closed every connection and temporary cleanup passed.

The initial harness left a backup reader open and encountered Windows temporary-file cleanup failure. Closing that reader fixed the harness; the corrected run passed. This was not an application migration failure.

Verification used the available uv-managed Python 3.15 interpreter. Python 3.12 packaging, live GUI migration, corrupted-database recovery, low-disk scenarios and downgrade compatibility were not tested in this stage. No reusable test or application code was added during documentation.

## Open decisions and stage boundary

Decide retention and deletion policy, schema-version tracking, backup-failure behavior, concurrent-instance support, diagnostic persistence, data-directory migration, backup encryption requirements and downgrade policy before implementation. No new table is proposed as already approved.

Stage 4 is complete for the inspected schema. Next is Stage 5, authentication and security documentation, only after user continuation.

