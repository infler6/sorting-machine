# Feature: Themes, settings and motion

## Status
Existing with P14–P16 settings, reduced-motion and focus improvements under review. Windows DPI, keyboard and Narrator checks remain pending.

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
3. Implement the D03 `system`/`reduced` preference and make Windows reduced-animation setting take precedence; existing Windows preference only defaults to fade.
4. Implement visible focus and accessible equivalents for custom controls; verify text and focus contrast across all palettes at 100–200% scaling.

## Acceptance criteria
- Saved choices survive restart.
- Unknown values use defaults.
- Selected controls and focus remain visible.
- Windows reduced-animation setting and the saved reduced preference suppress the specified decorative motion without delaying progress updates.
- The 1100 × 720 minimum and 100–200% scaling matrix keep primary controls and dialog actions reachable.

## Verification
`tests/test_settings.py` covers malformed/unknown settings, restart persistence, failed replace, and the `system`/`reduced`/`full` motion preference. Offscreen tests check immediate progress and page changes. The Windows animation setting always takes precedence, and reduced motion suppresses decorative transitions while retaining status updates. Confirmation and list focus checks are in `tests/test_settings.py` and `tests/test_file_workflow.py`. Live DPI, all-theme focus and Narrator verification remain pending.

The existing filesystem suite runs from repository root with `python -m unittest discover -s tests -v`. It covers only the cases described in [the test source](../../tests/test_archive_cleanup.py). A pass is not evidence that all acceptance criteria in this guide are satisfied. GUI checks require a configured desktop development environment.

## Release and recovery
Keep settings separate from history. Any new setting needs backward-compatible defaults.

