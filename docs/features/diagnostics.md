# Feature: Undo problems and recovery feedback

## Status
Partial. P07 now persists app-owned Archives cleanup warnings and exposes them in refreshed session details. GUI and CI verification remain pending.

## User outcome
Inspect undo results and session details.

## Scope
Covers undo problems and recovery feedback in the current product. Accounts, cloud synchronization and automatic updating are excluded unless explicitly identified as later decisions.

## Dependencies
Undo/history; security SEC-07; persistent-warning decision. See [architecture](../architecture/README.md), [design](../design/README.md), [database](../database/README.md) and [security](../auth-and-security/README.md).

## User flow
Inspect undo results and session details. Explain missing, occupied or inaccessible items using actual locations and suggested actions. Archive cleanup warnings currently appear only in the immediate result.

## UI requirements
Follow the screen, dialog, keyboard and status rules in the [design guide](../design/README.md). Show loading, empty, partial, cancelled and failure states only where applicable. Preserve focus when results update and expose full paths through details.

## Data and interfaces
undo_problems stores file-level code/detail. archive_cleanup_problems stores unresolved batch/path/code/detail/timestamp for Archives cleanup. Immediate result counts are still emitted separately.

Existing extension points: diagnose_unrestored_file, diagnose_archived_folder, ProblemPanel, ProblemsDialog, record_problem. Desktop symbols are in [src/sorting_machine.py](../../src/sorting_machine.py); distribution and website paths are listed in the [audit](../audit/README.md). No new API, IPC contract or schema is approved by this guide.

## Permissions
Desktop operations run under the current OS user's permissions. Filesystem-changing actions require confirmation and worker-side validation. Website visitors receive public content only. Release publication requires maintainer/workflow authorization. Apply the operation-specific [access matrix](../auth-and-security/README.md#access-matrix-and-enforcement).

## Implementation steps
1. Inventory every problem code and its user-facing explanation.
2. Test stale recorded reasons against current filesystem diagnosis.
3. Verify the implemented persistent cleanup warnings in the installed GUI, including retry after permission changes and manual removal of the empty folder. A successful retry clears warnings for that archive path across sessions.
4. Ensure filename/path text is escaped and full details remain accessible.

## Acceptance criteria
- Every displayed problem has a reason and useful next action.
- Warnings do not imply that all files failed.
- Persisted cleanup warnings appear after restart and clear after a successful retry or confirmed missing folder.

## Verification
Disposable tests cover warning persistence, refreshed history status and clearing after retry. The installed GUI, rich-text literal rendering and current-state precedence still need verification.

The existing filesystem suite runs from repository root with `python -m unittest discover -s tests -v`. It covers only the cases described in [the test source](../../tests/test_archive_cleanup.py). A pass is not evidence that all acceptance criteria in this guide are satisfied. GUI checks require a configured desktop development environment.

## Release and recovery
Recovery instructions must preserve both history and files; do not automatically overwrite colliding originals.

