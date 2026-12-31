# UI and design rules

Stage 3 is complete as documentation on branch design-. Baseline is commit f86bf1332d08228214d67c92a3c668b84a821f61. No UI or application code was changed.

Existing means verified in source. Proposed rules are implementable recommendations. D03 decisions below accept specific accessibility and motion requirements; they are not claims of implemented behavior. Unknown identifies missing runtime evidence.

## D03 accepted requirements

- Keep 1100 × 720 logical pixels as the minimum and 1340 × 860 as the default window size. Support 100%, 125%, 150% and 200% Windows display scaling at or above that logical minimum. Content and dialog actions must remain reachable by keyboard and scrolling at the minimum. Smaller screens are deferred until a compact layout is designed.
- Require visible keyboard focus independent of hover and selected state. Follow the focus order described below; trap focus inside modal dialogs, put initial focus on Cancel for file-changing confirmations and restore focus to the invoker on close. Custom painted lists, charts and icon-only controls need accessible names or equivalent text. Verify each theme with keyboard and Narrator before calling this complete.
- Use a persisted `reduced` motion preference with `system` as the default. The Windows reduced-animation setting always activates reduced motion, even if an older saved Slide/Fade choice exists. Reduced motion removes page travel, ripple, hover glow movement, startup and decorative count/progress animations; state and operation progress still update immediately. Existing `motion` and `motion_speed` settings remain readable for backward compatibility. P15 implements the new preference and precedence in the review branch; live Windows preference changes and assistive-technology behavior remain unverified.
- Accept the contrast targets below as test criteria, including focus boundaries and disabled states. Rendered contrast and assistive-technology behavior remain unverified.

See [architecture](../architecture/README.md), [audit](../audit/README.md) and [active source](../../src/sorting_machine.py). Component names below refer to that module.

## Product scope and navigation

Existing sidebar destinations are Organize, Analysis, Activity, Undo History and Settings. Settings is pinned below the other destinations; version appears beneath navigation. NavButton exposes an accessible name; a checked button and NavPill identify the active page.

The desktop app is the design scope. The separate website remains a distribution tour and has no desktop file access. Its responsive design requires a separate browser specification if later requested.

Primary journeys are selecting a folder, reviewing a proposed sort, confirming and observing sorting, reviewing analysis/activity, undoing a selected session, inspecting remaining problems and adjusting appearance.

## Layout and typography

All numeric layout values use Qt logical pixels. make_font rounds sizes to integer pixels, not points.

| Token or measurement | Existing value | Proposed rule |
| --- | --- | --- |
| Window | Default 1340 × 860; minimum 1100 × 720 | Preserve minimum until compact layouts are designed and verified |
| Outer layout | 14 margin and gap | Keep one consistent outer gutter |
| Sidebar | 240 wide; margins 16/24/16/20 | Keep fixed while content expands |
| Main pages | 30/22/30/22 margins; 14 layout gap | Use these for Analysis, History and Settings |
| Common card | 22/18/22/20 margins; 12 gap | Reuse make_card rather than arbitrary card padding |
| Dialog frame | Outer 28/24/28/32; inner 24/16/24/22 | Preserve framing and reserve space for actions |
| Font fallback | Segoe UI Variable Text, Segoe UI, Inter, Helvetica Neue, Arial | Preserve system-first stack |
| Application default | 13 px | Proposed body 14 px, secondary 12 px, labels 13 px semibold, page titles 28 px semibold |
| Button label/icon | 13 px DemiBold; 18 × 18 icon | Keep icon and label vertically centered |
| Primary button | Radius 14, padding 11/22 | At least 36 px height for ordinary desktop actions |
| Ghost button | Radius 14, padding 10/18 | Same minimum interaction height |
| Pill | Radius 16, padding 7/20 | Use for filters or small mode choices |
| Card/surface radii | Several existing radii, including 18/20/22 | Proposed standard card radius 20; dialogs 22; small fields 8 |
| Hero | Choose control 440 × 96; drop zone 440 × 240 | Must fit at minimum window width without covering navigation |
| Gaps | Existing 6, 8, 10, 12, 14, 16, 18 and 24 | Prefer 8 within a group, 14 between controls, 24 between sections |

Proposed: long paths elide in list rows and expose their full value through an accessible detail view and copy action. Never use a clipped path as the only confirmation of a destructive operation. Wrap explanatory text; do not shrink fonts to fit. Keep primary actions visible while long content scrolls.

## Color, elevation and icons

The [theme token appendix](theme-tokens.md) contains exact values extracted from THEMES without executing the app. Six themes exist; device is a selector that resolves to dark or light. Default is dark. apply_theme_values, build_palette and build_stylesheet apply semantic values.

Use WINDOW_TOP/BOTTOM for the outer background, SURFACE for cards, SURFACE_RAISED for raised content, BORDER for edges, TEXT/MUTED/FAINT for text hierarchy, ACCENT/ON_ACCENT for main actions, and SUCCESS/WARNING/DANGER for semantic status. Navigation uses its dedicated selected and sidebar tokens. Do not hardcode a dark-theme foreground into another palette.

Existing stylesheet border radii and painted glows are distinct from a centralized elevation system. Proposed: base surfaces use a 1 px BORDER outline; floating dialogs use a soft black shadow at 20% opacity, blur 24, offset 0/8. Shadows must not carry meaning or reduce text clarity. This shadow recipe is not claimed as existing.

Existing icons are painted by paint_icon/make_icon, with branding assets added to the packaged app. Proposed: use existing icon names for actions, retain text labels for primary actions and give every icon-only control a descriptive accessible name. Never use color alone to communicate failure or selection.

Proposed acceptance targets are 4.5:1 normal text, 3:1 large text, and 3:1 essential component/focus boundaries. Existing source comments report higher contrast checks, but no independent rendered contrast audit was performed here. Verify all themes, states and translucent backgrounds before claiming compliance.

## Reusable components and states

| Component | Existing mapping | Proposed behavior |
| --- | --- | --- |
| Navigation | Sidebar, NavButton, NavPill | Exactly one selected destination; visible keyboard focus independent of selection |
| Buttons | make_button, MotionLayer | Hover, pressed, focus and disabled states; disabled controls neither activate nor appear selected |
| Cards | make_card, SessionCard | Predictable padding; expansion does not hide sibling actions |
| Category chips | ChipCloud, history filter pills | Selection expressed by checked state and label; keyboard reachable |
| Lists | ItemListModel, FileCardDelegate | Rows preserve original/destination distinction; support keyboard selection and accessible details |
| Charts | HorizontalBarChart, DonutChart, BreakdownTable | Labels and tabular values convey the same data; seven featured categories plus Others |
| Notices | NoticeDialog | Plain title, reason, consequence and specific next action |
| Operation UI | OperationDialog, ProgressTrack | Text status, progress and route; cancellation reports completed work |
| Problems | ProblemPanel, ProblemListDelegate, ProblemsDialog | Explain why an item remains, where it is, and what a user can do |
| Settings | ThemeCard, ModeToggle, motion controls | Visible checked state, immediate preview, persistence and a clear save-failure message |

These states are requirements for later verification, not a claim that every component already implements them.

## Screen specifications

### Organize

Existing LandingPage provides a prominent choose-folder control and DropZone. Proposed order is title, short purpose, choose action, then drag/drop alternative. Initial state shows no invented file totals. Invalid or inaccessible input displays a reason and keeps Choose available. Scanning shows the selected path, progress and cancellation. A no-files result explains why sorting is unavailable and offers another folder.

Acceptance: keyboard users can choose a folder without dragging; invalid roots cannot proceed; cancellation does not silently become a successful scan; selected path remains identifiable.

### Analysis and preview

Existing AnalysisPage uses a header, toolbar, status banner, statistics, charts and category breakdown. Proposed order is selected folder, scan status, summary totals, proposed moves, then confirmation action. Charts supplement the file preview.

Before sorting, the action is enabled only when there is a valid plan. During an operation, prevent duplicate submission. After partial completion, distinguish moved, skipped and failed items. A completed zero-item scan must not resemble an error or successful sort.

Acceptance: users can inspect original and destination paths before approving; totals agree across statistics and rows; resizing does not overlap chart labels or primary actions.

### Activity

Existing HistoryPage is reused for history presentation. Activity communicates past sessions and category summaries. Proposed filters sit above a scrolling session list; Refresh stays reachable. Loading, empty history and failed refresh must have distinct messages. A refresh failure must not make existing displayed history appear deleted.

Acceptance: session order and dates are legible; filters identify their active state; summary counters agree with stored records.

### Undo History

Show a session's folder, date, status and outstanding work. SessionCard expansion reveals details. Proposed primary action is Undo Session only where eligible; completed sessions remain inspectable. Confirmation identifies the selected batch, number of files/folders, collision policy and any relevant newer sessions.

Existing completion reports restored counts and problem counts. Existing cleanup warnings are immediate and are not separate persistent history entries. Proposed: make the distinction visible and provide a way to revisit cleanup details if persistence is later accepted.

Acceptance: undo never starts on merely selecting a card; partial/cancelled results retain their status; unresolved files and folders have actionable detail; button text never promises that every item will be restored.

### Settings

Existing SettingsPage has Standard and Color Palettes rows plus motion settings. Choices are device, dark, light and four named palettes. Motion offers Slide/Fade and Relaxed/Normal/Quick speeds.

Proposed: theme changes preserve active page, scroll position and focus. Group labels identify mutually exclusive choices. Save failures must be visible while distinguishing the temporary visual choice from the persisted value. Reset behavior is not specified as existing and requires a later decision.

Acceptance: changes survive restart when saved, device mode resolves consistently, all text remains readable after a palette change, and controls remain usable by keyboard.

## Dialogs, confirmation and notifications

Existing RoundedDialog underlies NoticeDialog and OperationDialog. Progress dialogs expose pause/resume, cancel, current item and route. The main window blocks closure while workers or history refresh are active.

Proposed confirmation order is operation title, selected path/session, consequence, then Cancel and the specifically named action. Default focus belongs to Cancel for filesystem-changing actions. Enter activates the focused control; Escape cancels a confirmation. During active work, Escape/window close must not pretend to terminate the worker; expose the cooperative Cancel action and acknowledge its pending state.

Proposed operation states are Running, Paused, Cancelling, Completed, Partially completed and Failed. Cancelling immediately disables repeated cancel requests while the current move finishes. Completion reports counts and remaining work. Avoid transient-only notifications for failures involving file locations.

Acceptance: dismissing a result does not undo completed changes; user confirmation is required before sorting or undo; disabling actions is explained when its cause is not obvious.

## Keyboard, focus and accessibility

Existing accessible names were found for navigation, theme cards and the mode toggle. No comprehensive explicit tab order or shortcut scheme was found. Accessibility of custom painted rows and charts remains Unknown pending assistive-technology testing.

Proposed focus order follows sidebar, page header actions, filters, content and final actions. Tab/Shift+Tab traverse controls; Space activates buttons; arrows navigate exclusive choices. Dialogs contain focus and restore it to their invoking control when closed. Use a 2 px focus outline with 2 px separation, checked against the active palette. Selected state must remain distinguishable when focus moves away.

Proposed names include Choose folder, Pause sorting, Resume sorting, Cancel sorting, Refresh history and Undo session followed by its displayed identifier. Tooltips supplement names. Status updates should be exposed accessibly without announcing every filename at high frequency.

Do not add undocumented global shortcuts that conflict with text selection or native dialogs. Ctrl+C should copy selectable path text. Preserve native title bar, minimize/maximize and resize conventions. Verify with Windows keyboard navigation and Narrator before claiming accessibility.

## Motion and reduced motion

Existing page transition base is 330 ms, crossfade 260 ms, fade-in 240 ms and startup 360 ms. Motion speed multipliers are Relaxed 1.45, Normal 1.0 and Quick 0.6. MotionLayer adds hover glow and click ripple.

Existing reduced-motion handling only chooses Fade by default when Windows animation effects are off. A saved choice can override that default; no user-facing Off choice exists. This is a gap, not full reduced-motion compliance.

Proposed: add a persistent System/Reduced motion policy that suppresses travel, ripple and startup animation when reduction is active. Use immediate state changes or a short opacity transition no longer than 100 ms. Animation must never delay cancellation or data updates. This is a future implementation proposal.

## Responsive sizing and acceptance matrix

The app is currently desktop-only with minimum 1100 × 720 logical pixels. No compact or mobile layout is implemented.

| Scenario | Proposed acceptance |
| --- | --- |
| 1100 × 720 | Sidebar, current page actions and dialog actions remain reachable; overflow scrolls |
| 1340 × 860 | Default layout is balanced; lists use available height |
| 1920 × 1080 | Cards expand without oversized typography or excessive line length |
| Windows scaling 125%, 150%, 200% | Text/icons remain crisp; no clipped action labels; minimum logical size remains usable |
| Long filenames and deep paths | Full values available in details; no ambiguous confirmation |
| Large lists | Scrolling stays responsive; progress and cancel remain operable |
| Every theme | Text, disabled states, selection and focus retain legibility |
| Reduced-motion preference | Current limitation reproduced; proposed behavior tested after implementation |

Screens smaller than the minimum logical window require a later compact-layout decision; this document does not claim existing support.

## Component gaps and next work

Proposed later tasks include a complete focus order, accessible custom-list/chart representations, reliable save-failure feedback, true reduced-motion behavior and persistent cleanup details if approved. Consolidating spacing/radii and adding visual regression coverage should follow acceptance of these rules.

Source inspection verified dimensions, semantic palettes, navigation destinations, controls, settings keys and motion timings. No GUI screenshots, theme contrast measurements, DPI tests or assistive-technology tests were run in this documentation stage. Visual rules and acceptance checks are therefore specified, not runtime-certified.

Stage 3 produced the initial guide. D03 later accepted the requirements above; implementation is tracked by P14–P16.

