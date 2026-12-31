# Feature: Folder selection and recursive scanning

## Status
Existing with P08 scan-outcome improvements. Chooser and drop inputs share `begin_scan`; directory-read errors are now reported, and a cancelled scan cannot leave a sortable plan. GUI keyboard verification remains pending.

## User outcome
Select a regular folder, wait for the scan, then inspect its file plan.

## Scope
Covers folder selection and recursive scanning in the current product. Accounts, cloud synchronization and automatic updating are excluded unless explicitly identified as later decisions.

## Dependencies
Preview planning; path-validation policy SEC-01. See [architecture](../architecture/README.md), [design](../design/README.md), [database](../database/README.md) and [security](../auth-and-security/README.md).

## User flow
Select a regular folder, wait for the scan, then inspect its file plan. Reject protected or redirected roots; report inaccessible items. Cancel returns a visibly incomplete result.

## UI requirements
Follow the screen, dialog, keyboard and status rules in the [design guide](../design/README.md). Show loading, empty, partial, cancelled and failure states only where applicable. Preserve focus when results update and expose full paths through details.

## Data and interfaces
In-memory file_plan, scan_errors and scan_cancelled; no move-history writes during scanning.

Existing extension points: choose_folder, ScanWorker, validate_sort_root. Desktop symbols are in [src/sorting_machine.py](../../src/sorting_machine.py); distribution and website paths are listed in the [audit](../audit/README.md). No new API, IPC contract or schema is approved by this guide.

## Permissions
Desktop operations run under the current OS user's permissions. Filesystem-changing actions require confirmation and worker-side validation. Website visitors receive public content only. Release publication requires maintainer/workflow authorization. Apply the operation-specific [access matrix](../auth-and-security/README.md#access-matrix-and-enforcement).

## Implementation steps
1. Map the folder chooser and drop-zone input to the same validation path.
2. Maintain isolated fixtures for protected paths, redirected ancestors, unreadable children and scan cancellation; add a visible Windows permission-denial check.
3. Keep cancelled scans off the sortable preview; incomplete scans with read errors must show a warning before sorting.
4. Expose readable warning details and keyboard-accessible folder selection.

## Acceptance criteria
- Scanning never moves user files.
- Rejected roots provide a reason.
- Cancellation and empty-folder results are distinguishable.

## Verification
P08 adds scanner and controller-outcome tests for nested files, read-only inventory, validation failure, directory-read error, cancellation, empty scan and complete preview. The production ScanWorker also scanned one disposable folder and left its file bytes unchanged. Manual keyboard chooser/drop, real denied-access directory and cancelled long scan checks remain pending.

The existing filesystem suite runs from repository root with `python -m unittest discover -s tests -v`. It covers only the cases described in [the test source](../../tests/test_archive_cleanup.py). A pass is not evidence that all acceptance criteria in this guide are satisfied. GUI checks require a configured desktop development environment.

## Release and recovery
Retain original input and error details; do not persist a new plan as a completed sorting session.

