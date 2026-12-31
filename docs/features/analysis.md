# Feature: Analysis and category summaries

## Status
Existing with P13 aggregation and chart text equivalents. Minimum-size, DPI and Narrator checks remain pending.

## User outcome
Inspect scan totals and category breakdown; after sorting, inspect actual result totals.

## Scope
Covers analysis and category summaries in the current product. Accounts, cloud synchronization and automatic updating are excluded unless explicitly identified as later decisions.

## Dependencies
Scan/planning; sorting results; accessible charts. See [architecture](../architecture/README.md), [design](../design/README.md), [database](../database/README.md) and [security](../auth-and-security/README.md).

## User flow
Inspect scan totals and category breakdown; after sorting, inspect actual result totals. Seven featured categories and Others keep charts bounded.

## UI requirements
Follow the screen, dialog, keyboard and status rules in the [design guide](../design/README.md). Show loading, empty, partial, cancelled and failure states only where applicable. Preserve focus when results update and expose full paths through details.

## Data and interfaces
Derived in-memory statistics and worker results; no new table.

Existing extension points: AnalysisPage, build_category_stats, HorizontalBarChart, DonutChart, BreakdownTable. Desktop symbols are in [src/sorting_machine.py](../../src/sorting_machine.py); distribution and website paths are listed in the [audit](../audit/README.md). No new API, IPC contract or schema is approved by this guide.

## Permissions
Desktop operations run under the current OS user's permissions. Filesystem-changing actions require confirmation and worker-side validation. Website visitors receive public content only. Release publication requires maintainer/workflow authorization. Apply the operation-specific [access matrix](../auth-and-security/README.md#access-matrix-and-enforcement).

## Implementation steps
1. Trace byte/count aggregation and Others grouping.
2. Add zero-file, one-category and many-category fixtures.
3. Test that completed and partial results use actual outcomes.
4. Provide tabular equivalents and readable labels at the minimum window size.

## Acceptance criteria
- Chart/table totals agree.
- Empty data does not fabricate progress.
- Partial sorting is visibly distinguished.

## Verification
`tests/test_file_workflow.py` checks zero, one and many categories, including Others totals and partial-result inputs. The offscreen `AnalysisPage` exposes chart and breakdown accessible descriptions containing category file/byte values. Manual minimum-size, DPI, keyboard and Narrator checks remain pending.

The existing filesystem suite runs from repository root with `python -m unittest discover -s tests -v`. It covers only the cases described in [the test source](../../tests/test_archive_cleanup.py). A pass is not evidence that all acceptance criteria in this guide are satisfied. GUI checks require a configured desktop development environment.

## Release and recovery
Derived statistics can be recomputed; do not rewrite history to make chart totals agree.

