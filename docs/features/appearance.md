# Feature: Themes, settings and motion

## Status
Existing with accessibility gaps. All implementation steps below are Proposed later work. Existing status refers to observed baseline behavior, not completion of the proposed steps. No application code changed in Stage 6.

## User outcome
Choose device or one of six themes and select slide/fade speed.

## Scope
Covers themes, settings and motion in the current product. Accounts, cloud synchronization and automatic updating are excluded unless explicitly identified as later decisions.

## Dependencies
Stage 3 design tokens; settings storage and SEC-05. See [architecture](../architecture/README.md), [design](../design/README.md), [database](../database/README.md) and [security](../auth-and-security/README.md).

## User flow
Choose device or one of six themes and select slide/fade speed. Changes preview immediately and save locally; invalid settings fall back to defaults.

## UI requirements
Follow the screen, dialog, keyboard and status rules in the [design guide](../design/README.md). Show loading, empty, partial, cancelled and failure states only where applicable. Preserve focus when results update and expose full paths through details.

## Data and interfaces
sorting_machine_settings.json, theme/motion/motion_speed values.

Existing extension points: SettingsPage, ThemeCard, load_settings, save_settings, choose_theme, choose_motion, Motion. Desktop symbols are in [src/sorting_machine.py](../../src/sorting_machine.py); distribution and website paths are listed in the [audit](../audit/README.md). No new API, IPC contract or schema is approved by this guide.

## Permissions
Desktop operations run under the current OS user's permissions. Filesystem-changing actions require confirmation and worker-side validation. Website visitors receive public content only. Release publication requires maintainer/workflow authorization. Apply the operation-specific [access matrix](../auth-and-security/README.md#access-matrix-and-enforcement).

## Implementation steps
1. Add persistence/restart and malformed-JSON tests.
2. Verify save-failure feedback instead of silently promising persistence.
3. Plan true reduced-motion suppression if approved; existing Windows preference only defaults to fade.
4. Review focus and text contrast across all palettes.

## Acceptance criteria
- Saved choices survive restart.
- Unknown values use defaults.
- Selected controls and focus remain visible.
- Reduced-motion limitations are stated accurately.

## Verification
No full settings/GUI suite exists. Proposed checks cover every theme, save denial, DPI scaling and Windows animation preference.

The existing filesystem suite runs from repository root with `python -m unittest discover -s tests -v`. It covers only the cases described in [the test source](../../tests/test_archive_cleanup.py). A pass is not evidence that all acceptance criteria in this guide are satisfied. GUI checks require a configured desktop development environment.

## Release and recovery
Keep settings separate from history. Any new setting needs backward-compatible defaults.

