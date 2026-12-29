# Feature: Website tour and installer downloads

## Status
Existing; source workflow incomplete. All implementation steps below are Proposed later work. Existing status refers to observed baseline behavior, not completion of the proposed steps. No application code changed in Stage 6.

## User outcome
Visitors scroll the eleven-section tour and download the Windows installer from either button.

## Scope
Covers website tour and installer downloads in the current product. Accounts, cloud synchronization and automatic updating are excluded unless explicitly identified as later decisions.

## Dependencies
Published release; canonical website-source decision. See [architecture](../architecture/README.md), [design](../design/README.md), [database](../database/README.md) and [security](../auth-and-security/README.md).

## User flow
Visitors scroll the eleven-section tour and download the Windows installer from either button. The browser does not organize local files.

## UI requirements
Follow the screen, dialog, keyboard and status rules in the [design guide](../design/README.md). Show loading, empty, partial, cancelled and failure states only where applicable. Preserve focus when results update and expose full paths through details.

## Data and interfaces
Bundled HTML/assets; two HTTPS GitHub release links; no desktop database access.

Existing extension points: index.html, indexupdatedsrmachine3.html. Desktop symbols are in [src/sorting_machine.py](../../src/sorting_machine.py); distribution and website paths are listed in the [audit](../audit/README.md). No new API, IPC contract or schema is approved by this guide.

## Permissions
Desktop operations run under the current OS user's permissions. Filesystem-changing actions require confirmation and worker-side validation. Website visitors receive public content only. Release publication requires maintainer/workflow authorization. Apply the operation-specific [access matrix](../auth-and-security/README.md#access-matrix-and-enforcement).

## Implementation steps
1. Select canonical editable source and reproducible bundling process before redesign.
2. Check both HTML copies and both installer targets after updates.
3. Test keyboard navigation, reduced motion and loading on desktop/mobile.
4. Verify actual refresh-rate behavior without promising 120 FPS on every device.

## Acceptance criteria
- Both buttons point to the intended release.
- Downloads return the expected executable.
- Tour remains navigable with reduced motion.
- Website claims match desktop behavior.

## Verification
No website test harness is tracked in this checkout. Proposed checks compare links/artifact checksums and exercise real browsers; these were not run in Stage 6.

The existing filesystem suite runs from repository root with `python -m unittest discover -s tests -v`. It covers only the cases described in [the test source](../../tests/test_archive_cleanup.py). A pass is not evidence that all acceptance criteria in this guide are satisfied. GUI checks require a configured desktop development environment.

## Release and recovery
Retain the previous deployable HTML and working release target for rollback. Do not alter desktop files from the browser.

