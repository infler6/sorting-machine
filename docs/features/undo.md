# Feature: Session undo

## Status
Existing. All implementation steps below are Proposed later work. Existing status refers to observed baseline behavior, not completion of the proposed steps. No application code changed in Stage 6.

## User outcome
Choose a session, review confirmation and undo.

## Scope
Covers session undo in the current product. Accounts, cloud synchronization and automatic updating are excluded unless explicitly identified as later decisions.

## Dependencies
History; archive ownership; operation controls; undo path-validation parity. See [architecture](../architecture/README.md), [design](../design/README.md), [database](../database/README.md) and [security](../auth-and-security/README.md).

## User flow
Choose a session, review confirmation and undo. Restore archived directories first, then files. Collisions preserve remaining items; cancellation preserves completed restorations.

## UI requirements
Follow the screen, dialog, keyboard and status rules in the [design guide](../design/README.md). Show loading, empty, partial, cancelled and failure states only where applicable. Preserve focus when results update and expose full paths through details.

## Data and interfaces
sorting_history.undone, archived_folders.restored and undo_problems.

Existing extension points: undo_session, ReverseSortWorker.run, restore_archived_folders. Desktop symbols are in [src/sorting_machine.py](../../src/sorting_machine.py); distribution and website paths are listed in the [audit](../audit/README.md). No new API, IPC contract or schema is approved by this guide.

## Permissions
Desktop operations run under the current OS user's permissions. Filesystem-changing actions require confirmation and worker-side validation. Website visitors receive public content only. Release publication requires maintainer/workflow authorization. Apply the operation-specific [access matrix](../auth-and-security/README.md#access-matrix-and-enforcement).

## Implementation steps
1. Add consistent ancestor/reparse validation to the later implementation plan, with compatibility review.
2. Exercise current missing-file, occupied-path and database-failure branches using copies.
3. Verify repeated/partial undo updates only outstanding records.
4. Check session selection and confirmation against the exact batch ID.

## Acceptance criteria
- Selecting a card does not execute undo.
- Other sessions remain intact.
- Restored counts match committed rows.
- Unresolved items retain recoverable locations.

## Verification
The P05/P06 local suite now tests unsafe-path rejection without moving a file and cancellation after one restoration while the next remains outstanding. A simulated redirected ancestor passes; a real Windows symlink case skipped because this account lacks symlink privilege. Denied access, junction changes and overlapping sessions still need checks.

The existing filesystem suite runs from repository root with `python -m unittest discover -s tests -v`. It covers only the cases described in [the test source](../../tests/test_archive_cleanup.py). A pass is not evidence that all acceptance criteria in this guide are satisfied. GUI checks require a configured desktop development environment.

## Release and recovery
History describes file locations but cannot make filesystem/SQL operations atomic. Retain failed records and avoid blind retries after external changes.

