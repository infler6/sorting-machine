# Feature: Offline operation, history storage and backups

## Status
Existing. All implementation steps below are Proposed later work. Existing status refers to observed baseline behavior, not completion of the proposed steps. No application code changed in Stage 6.

## User outcome
Use scanning/sorting/undo offline.

## Scope
Covers offline operation, history storage and backups in the current product. Accounts, cloud synchronization and automatic updating are excluded unless explicitly identified as later decisions.

## Dependencies
Database decisions; local permissions and recovery policy. See [architecture](../architecture/README.md), [design](../design/README.md), [database](../database/README.md) and [security](../auth-and-security/README.md).

## User flow
Use scanning/sorting/undo offline. History persists across restarts. Schema initialization upgrades supported old tables and backup creates a SQLite snapshot.

## UI requirements
Follow the screen, dialog, keyboard and status rules in the [design guide](../design/README.md). Show loading, empty, partial, cancelled and failure states only where applicable. Preserve focus when results update and expose full paths through details.

## Data and interfaces
Four application tables plus JSON preferences; see database guide.

Existing extension points: DatabaseManager, ensure_archive_tracking, BASE_DIRECTORY, backup. Desktop symbols are in [src/sorting_machine.py](../../src/sorting_machine.py); distribution and website paths are listed in the [audit](../audit/README.md). No new API, IPC contract or schema is approved by this guide.

## Permissions
Desktop operations run under the current OS user's permissions. Filesystem-changing actions require confirmation and worker-side validation. Website visitors receive public content only. Release publication requires maintainer/workflow authorization. Apply the operation-specific [access matrix](../auth-and-security/README.md#access-matrix-and-enforcement).

## Implementation steps
1. Convert Stage 4 disposable schema checks into later maintained tests.
2. Test denied writes, incompatible schema, backup failure and history reopening.
3. Define migration versioning and data relocation only after decisions.
4. Document that restoring a database does not undo external file moves.

## Acceptance criteria
- No network is required for core operations.
- Legacy records survive supported upgrades.
- Backup content passes integrity checks.
- Failed backup is not mistaken for a valid recovery point.

## Verification
Maintained P03/P04 tests now cover legacy rows, repeat upgrade, backup integrity/failure, invalid backup and incompatible schema rollback. All pass locally on Python 3.12.16. Production corruption recovery and Windows CI remain unverified.

The existing filesystem suite runs from repository root with `python -m unittest discover -s tests -v`. It covers only the cases described in [the test source](../../tests/test_archive_cleanup.py). A pass is not evidence that all acceptance criteria in this guide are satisfied. GUI checks require a configured desktop development environment.

## Release and recovery
No sync or automatic merge. Preserve old database and settings before any approved migration; do not seed real user history.

