# Feature: Empty-folder archiving and Archives ownership

## Status
Existing with compatibility limits. P06/P07 cleanup improvements and a P10 sort-time collision fixture are in review; broader failure and Windows checks remain.

## User outcome
After a completed sort, eligible empty folders move into Archives.

## Scope
Covers empty-folder archiving and archives ownership in the current product. Accounts, cloud synchronization and automatic updating are excluded unless explicitly identified as later decisions.

## Dependencies
Sorting; undo; filesystem identity policy. See [architecture](../architecture/README.md), [design](../design/README.md), [database](../database/README.md) and [security](../auth-and-security/README.md).

## User flow
After a completed sort, eligible empty folders move into Archives. Undo restores tracked folders and removes an empty Archives directory only when its recorded ownership and identity match.

## UI requirements
Follow the screen, dialog, keyboard and status rules in the [design guide](../design/README.md). Show loading, empty, partial, cancelled and failure states only where applicable. Preserve focus when results update and expose full paths through details.

## Data and interfaces
archived_folders and owned_archives; paths, device/inode and restored flag.

Existing extension points: archive_empty_folders, is_recursively_empty, create_archive_root, cleanup_archives. Desktop symbols are in [src/sorting_machine.py](../../src/sorting_machine.py); distribution and website paths are listed in the [audit](../audit/README.md). No new API, IPC contract or schema is approved by this guide.

## Permissions
Desktop operations run under the current OS user's permissions. Filesystem-changing actions require confirmation and worker-side validation. Website visitors receive public content only. Release publication requires maintainer/workflow authorization. Apply the operation-specific [access matrix](../auth-and-security/README.md#access-matrix-and-enforcement).

## Implementation steps
1. Add archiving fixtures covering ignored decoration files, nested empty directories and redirects.
2. Exercise archive-history failure compensation and directory creation failures.
3. Add exceptional-exit cleanup coverage without recursive deletion.
4. Define stale ownership-record handling before changing schema or cleanup.

## Acceptance criteria
- Non-empty or untracked Archives survives.
- Original folder structure is restored when paths are free.
- Cancelled sorts do not archive remaining folders.
- Cleanup failure does not erase successful undo results.

## Verification
The expanded local suite covers repeated cleanup, missing archive records, non-empty content, ownership mismatch, cancellation after one restoration, collision and expected/unexpected cleanup failure. `tests/test_file_workflow.py` also verifies that sort-time archiving chooses `Work (1)`, preserves an existing `Archives/Work` directory and its content, and restores a moved folder when its history commit fails. Failed-compensation and real access-denied checks remain pending.

The existing filesystem suite runs from repository root with `python -m unittest discover -s tests -v`. It covers only the cases described in [the test source](../../tests/test_archive_cleanup.py). A pass is not evidence that all acceptance criteria in this guide are satisfied. GUI checks require a configured desktop development environment.

## Release and recovery
Legacy ownership cannot be assumed. Preserve untracked directories; document immediate cleanup warnings separately from persistent history.

