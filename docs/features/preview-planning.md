# Feature: Classification and move preview

## Status
Existing with P09 deterministic scan-order and full-path accessible-text improvements. P09 remains Partial pending Windows CI and UI path review.

## User outcome
After scanning, review each original path and proposed category destination.

## Scope
Covers classification and move preview in the current product. Accounts, cloud synchronization and automatic updating are excluded unless explicitly identified as later decisions.

## Dependencies
Folder scan; sorting validation. See [architecture](../architecture/README.md), [design](../design/README.md), [database](../database/README.md) and [security](../auth-and-security/README.md).

## User flow
After scanning, review each original path and proposed category destination. Conflicting destination names require safe planning; changes after preview are rechecked during sorting.

## UI requirements
Follow the screen, dialog, keyboard and status rules in the [design guide](../design/README.md). Show loading, empty, partial, cancelled and failure states only where applicable. Preserve focus when results update and expose full paths through details.

## Data and interfaces
In-memory plan dictionaries; extension/category rules in active source.

Existing extension points: FileClassifier, DestinationPlanner, ItemListModel, FileCardDelegate. Desktop symbols are in [src/sorting_machine.py](../../src/sorting_machine.py); distribution and website paths are listed in the [audit](../audit/README.md). No new API, IPC contract or schema is approved by this guide.

## Permissions
Desktop operations run under the current OS user's permissions. Filesystem-changing actions require confirmation and worker-side validation. Website visitors receive public content only. Release publication requires maintainer/workflow authorization. Apply the operation-specific [access matrix](../auth-and-security/README.md#access-matrix-and-enforcement).

## Implementation steps
1. Inventory supported extensions and fallback classification directly from constants.
2. Add deterministic cases for mixed-case extensions, extensionless files and occupied destinations.
3. Ensure full original/destination paths are available in accessible details.
4. Document which plan fields SortWorker consumes before refactoring.

## Acceptance criteria
- Every eligible file has a proposed destination.
- The preview is read-only.
- Names and destinations agree with the subsequent operation or an explicit changed-state error.

## Verification
`tests/test_file_workflow.py` repeats a mixed-case, extensionless and occupied-name scan, then verifies that recorded destinations equal the preview. `ItemListModel` exposes its full-path tooltip through `AccessibleTextRole`. On-screen path review and changed-state interaction checks remain pending.

The existing filesystem suite runs from repository root with `python -m unittest discover -s tests -v`. It covers only the cases described in [the test source](../../tests/test_archive_cleanup.py). A pass is not evidence that all acceptance criteria in this guide are satisfied. GUI checks require a configured desktop development environment.

## Release and recovery
Do not treat cached previews as durable authorization; rescan when plan assumptions are no longer valid.

