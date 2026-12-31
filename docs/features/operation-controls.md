# Feature: Progress, pause, cancel and shutdown

## Status
Existing with P11 registered-worker busy guard. Event-loop pause/cancel/close verification remains pending.

## User outcome
Start an operation, pause/resume when supported, or cancel.

## Scope
Covers progress, pause, cancel and shutdown in the current product. Accounts, cloud synchronization and automatic updating are excluded unless explicitly identified as later decisions.

## Dependencies
Scan/sort/undo workers; design dialog states. See [architecture](../architecture/README.md), [design](../design/README.md), [database](../database/README.md) and [security](../auth-and-security/README.md).

## User flow
Start an operation, pause/resume when supported, or cancel. The current file operation finishes before cooperative cancellation. Closing the main window while busy is blocked.

## UI requirements
Follow the screen, dialog, keyboard and status rules in the [design guide](../design/README.md). Show loading, empty, partial, cancelled and failure states only where applicable. Preserve focus when results update and expose full paths through details.

## Data and interfaces
threading.Event, worker references, operation state, Qt signals; no extra tables.

Existing extension points: OperationDialog, request_cancel, set_paused, wait_while_paused, SortingMachine.closeEvent. Desktop symbols are in [src/sorting_machine.py](../../src/sorting_machine.py); distribution and website paths are listed in the [audit](../audit/README.md). No new API, IPC contract or schema is approved by this guide.

## Permissions
Desktop operations run under the current OS user's permissions. Filesystem-changing actions require confirmation and worker-side validation. Website visitors receive public content only. Release publication requires maintainer/workflow authorization. Apply the operation-specific [access matrix](../auth-and-security/README.md#access-matrix-and-enforcement).

## Implementation steps
1. Map which operations expose pause versus cancel.
2. Test cancellation while paused and before the next file/folder begins.
3. Verify busy-state controls lock before worker startup and restore on all terminal signals.
4. Check close-window behavior during work and history refresh.

## Acceptance criteria
- No duplicate start while busy.
- Cancel is acknowledged without claiming instant termination.
- Completed work remains recorded.
- UI returns to usable state after errors.

## Verification
`tests/test_file_workflow.py` verifies cancellation while already paused before a move, confirms registered sort/reverse/history workers count as busy before their deferred thread starts, and checks that close is refused while a worker is registered. Actual event-loop pause/resume, focus and shutdown still need interactive Windows verification.

The existing filesystem suite runs from repository root with `python -m unittest discover -s tests -v`. It covers only the cases described in [the test source](../../tests/test_archive_cleanup.py). A pass is not evidence that all acceptance criteria in this guide are satisfied. GUI checks require a configured desktop development environment.

## Release and recovery
Never forcibly terminate a worker during a move as a substitute for cooperative cancellation.

