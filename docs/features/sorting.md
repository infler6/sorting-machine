# Feature: Confirmed file sorting

## Status
Existing with P10 failure recovery changes. P10 remains Partial pending broader rollback and Windows CI checks.

## User outcome
Review preview, confirm the operation, observe progress and inspect moved/skipped/failed counts.

## Scope
Covers confirmed file sorting in the current product. Accounts, cloud synchronization and automatic updating are excluded unless explicitly identified as later decisions.

## Dependencies
Preview planning; history storage; operation controls; SEC-01/02. See [architecture](../architecture/README.md), [design](../design/README.md), [database](../database/README.md) and [security](../auth-and-security/README.md).

## User flow
Review preview, confirm the operation, observe progress and inspect moved/skipped/failed counts. Destination collisions or permissions produce preserved files and reported failures.

## UI requirements
Follow the screen, dialog, keyboard and status rules in the [design guide](../design/README.md). Show loading, empty, partial, cancelled and failure states only where applicable. Preserve focus when results update and expose full paths through details.

## Data and interfaces
sorting_history batch UUID, original/destination paths, created_folder and per-move commit.

Existing extension points: start_sorting, SortWorker.run, move_one_file, insert_history. Desktop symbols are in [src/sorting_machine.py](../../src/sorting_machine.py); distribution and website paths are listed in the [audit](../audit/README.md). No new API, IPC contract or schema is approved by this guide.

## Permissions
Desktop operations run under the current OS user's permissions. Filesystem-changing actions require confirmation and worker-side validation. Website visitors receive public content only. Release publication requires maintainer/workflow authorization. Apply the operation-specific [access matrix](../auth-and-security/README.md#access-matrix-and-enforcement).

## Implementation steps
1. Trace all checks from confirmation to the worker-side move.
2. Add disposable-file cases for denied moves, changing destinations and database commit failure.
3. Verify best-effort compensation preserves content when history recording fails.
4. Keep totals and analysis tied to actual successful moves, not planned totals.

## Acceptance criteria
- No move occurs before confirmation.
- Existing destination content is preserved.
- Successful moves receive history rows.
- Partial outcomes remain inspectable.

## Verification
`tests/test_file_workflow.py` compares file contents and history rows after an injected denied move, failed insert and failed commit. The successful move in a partial batch is then undone. A failed history save now reports both locations if restoring the file also fails. Real access-denied and failed-compensation cases remain pending.

The existing filesystem suite runs from repository root with `python -m unittest discover -s tests -v`. It covers only the cases described in [the test source](../../tests/test_archive_cleanup.py). A pass is not evidence that all acceptance criteria in this guide are satisfied. GUI checks require a configured desktop development environment.

## Release and recovery
Preserve files and history after partial completion; no blanket automatic rerun or deletion of prior state.

