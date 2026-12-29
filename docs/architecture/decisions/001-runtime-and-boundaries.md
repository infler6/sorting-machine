# 001 — Runtime and component boundaries

Status: Existing baseline documented; proposed direction awaits approval.

## Context and evidence

The [active module](../../../src/sorting_machine.py) contains Qt UI, controller, background workers, planning and persistence. The [audit](../../audit/README.md) found no backend or shared service package.

## Proposed direction

Retain Python/PySide6 and the offline desktop model. Clarify UI, operation and persistence responsibilities before considering incremental module extraction. Keep the website an independent distribution surface.

## Alternatives and consequences

Keeping the monolith minimizes immediate migration but makes isolated testing difficult. Incremental extraction can improve tests while preserving user behavior, at the cost of import and packaging changes. A web/native framework rewrite would require reimplementing filesystem and UI behavior without a demonstrated need.

## Migration and verification

No extraction is implemented in this stage. A later task should move one boundary at a time, preserve worker signals and database behavior, and check source startup, installer branding and packaged startup. Decide single-instance versus concurrent-instance support before adding coordination.

