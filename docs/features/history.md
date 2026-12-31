# Feature: Activity and Undo History browsing

## Status
Existing with P12 query and offscreen filter checks. Keyboard and Windows CI verification remain pending.

## User outcome
Open Activity or Undo History, filter sessions, expand details and refresh.

## Scope
Covers activity and undo history browsing in the current product. Accounts, cloud synchronization and automatic updating are excluded unless explicitly identified as later decisions.

## Dependencies
Database; analysis of undo statuses. See [architecture](../architecture/README.md), [design](../design/README.md), [database](../database/README.md) and [security](../auth-and-security/README.md).

## User flow
Open Activity or Undo History, filter sessions, expand details and refresh. Empty history, loading and refresh failure must remain distinguishable.

## UI requirements
Follow the screen, dialog, keyboard and status rules in the [design guide](../design/README.md). Show loading, empty, partial, cancelled and failure states only where applicable. Preserve focus when results update and expose full paths through details.

## Data and interfaces
Batch groups, category summaries and outstanding archive counts from SQLite.

Existing extension points: HistoryRefreshWorker, HistoryPage, SessionCard, refresh_history. Desktop symbols are in [src/sorting_machine.py](../../src/sorting_machine.py); distribution and website paths are listed in the [audit](../audit/README.md). No new API, IPC contract or schema is approved by this guide.

## Permissions
Desktop operations run under the current OS user's permissions. Filesystem-changing actions require confirmation and worker-side validation. Website visitors receive public content only. Release publication requires maintainer/workflow authorization. Apply the operation-specific [access matrix](../auth-and-security/README.md#access-matrix-and-enforcement).

## Implementation steps
1. Map ordering and grouping queries to displayed session numbers.
2. Add fixtures with fully undone, partially undone and folder-only outstanding work.
3. Verify refresh failure does not silently replace valid displayed history with empty state.
4. Test filter and expanded-card keyboard behavior.

## Acceptance criteria
- Displayed counts reconcile with history.
- Refresh remains responsive.
- Eligible undo actions refer to the selected batch.

## Verification
`tests/test_file_workflow.py` uses isolated SQLite batches to check ordering, counts, partial undo and folders-pending status; an offscreen `HistoryPage` filter shows only the selected batch. A refresh error leaves the controller's prior sessions intact. The worker now reports unreadable `undo_problems` rather than silently hiding diagnostic rows. Keyboard and live refresh checks remain pending.

The existing filesystem suite runs from repository root with `python -m unittest discover -s tests -v`. It covers only the cases described in [the test source](../../tests/test_archive_cleanup.py). A pass is not evidence that all acceptance criteria in this guide are satisfied. GUI checks require a configured desktop development environment.

## Release and recovery
Retain history; retention/deletion policy is unresolved and must precede any purge feature.

