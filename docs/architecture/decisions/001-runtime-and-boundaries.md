# 001 — Runtime and component boundaries

Status: D01 decided; implementation and platform verification pending.

## Context and evidence

The [active module](../../../src/sorting_machine.py) contains Qt UI, controller, background workers, planning and persistence. The [audit](../../audit/README.md) found no backend or shared service package.

## Proposed direction

Retain Python/PySide6 and the offline desktop model. Clarify UI, operation and persistence responsibilities before considering incremental module extraction. Keep the website an independent distribution surface.

## Alternatives and consequences

Keeping the monolith minimizes immediate migration but makes isolated testing difficult. Incremental extraction can improve tests while preserving user behavior, at the cost of import and packaging changes. A web/native framework rewrite would require reimplementing filesystem and UI behavior without a demonstrated need.

## Migration and verification

No extraction is implemented in this stage. A later task should move one boundary at a time, preserve worker signals and database behavior, and check source startup, installer branding and packaged startup.

## D01 runtime policy

Target Windows 10 and Windows 11 on x64 hardware. The Inno script currently specifies `ArchitecturesAllowed=x64compatible`; this policy does not claim that both Windows releases have been smoke-tested. Record each OS result before advertising it as verified support. Other Windows versions and ARM devices are outside the current support target.

Allow one running Sorting Machine instance per Windows user. The current `QApplication` startup has no instance lock, so this is a requirement for P11, not an existing guarantee. A second launch should focus the first window and exit without starting another operation. Keep the lock per user so separate Windows accounts remain independent. Before enforcement, test startup failure, stale-lock recovery, and close-while-busy behavior without losing committed history.

