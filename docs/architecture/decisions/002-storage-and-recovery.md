# 002 — Storage and recovery

Status: Existing implementation documented; migration choices remain Proposed.

## Context and evidence

[DatabaseManager and worker code](../../../src/sorting_machine.py) use SQLite history, archived_folders, undo_problems and owned_archives. JSON holds UI preferences. Each worker uses its own connection. Runtime paths depend on whether the executable is frozen.

## Proposed direction

Retain SQLite and JSON. Preserve existing data and ownership semantics. Specify crash recovery and failure diagnostics before changing schemas. Add migration, failure-injection and concurrent-access coverage in later implementation tasks.

## Alternatives and consequences

Keeping data beside the executable preserves current behavior and portability, but installation-path changes can split history and arbitrary install locations may be unwritable. A dedicated user-data directory separates installation from state, but needs discovery, backup and conflict handling for existing data. A remote database introduces network and account requirements unsupported by current workflows.

## Migration requirements

No storage relocation or schema change is approved. Any later migration must identify the old data, preserve a consistent backup, define behavior when both destinations exist, validate before switching, and retain a recoverable old copy. Never silently merge histories.

## Open decisions

Define multiple-instance support, history retention, persistent cleanup diagnostics, recovery from filesystem/database divergence and compatibility with older installers. Ordinary SQL rollback cannot undo an external filesystem move.

