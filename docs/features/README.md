# Feature guides

Stage 6 is complete for baseline f86bf1332d08228214d67c92a3c668b84a821f61 on design-. Application code is unchanged. Existing behavior and Proposed implementation work are distinguished inside each guide. Continuing documentation does not approve those changes.

## Coverage of the audit

| Guide | Baseline status |
| --- | --- |
| [Folder selection and recursive scanning](folder-scan.md) | Existing |
| [Classification and move preview](preview-planning.md) | Existing |
| [Confirmed file sorting](sorting.md) | Existing |
| [Empty-folder archiving and Archives ownership](archiving.md) | Existing with compatibility limits |
| [Session undo](undo.md) | Existing |
| [Activity and Undo History browsing](history.md) | Existing |
| [Undo problems and recovery feedback](diagnostics.md) | Partial |
| [Progress, pause, cancel and shutdown](operation-controls.md) | Existing |
| [Analysis and category summaries](analysis.md) | Existing |
| [Themes, settings and motion](appearance.md) | Existing with accessibility gaps |
| [Offline operation, history storage and backups](local-storage.md) | Existing |
| [Windows packaging, installation and updates](distribution.md) | Existing |
| [Website tour and installer downloads](website.md) | Existing; source workflow incomplete |

All implemented features in the [Stage 1 inventory](../audit/README.md#features-and-implementation-status) are mapped above. Shared concerns such as risk confirmation and SQL persistence are covered in sorting, preview, local storage and the security guide.

## Explicit deferrals

- Accounts/login and cloud synchronization have no existing implementation or approved requirement. Revisit only if product scope changes.
- Automatic updates are not implemented. Distribution covers manual installation and upgrade verification.
- Comprehensive GUI/accessibility automation is proposed across the individual guides; Stage 9 will consolidate the testing plan.
- Native IPC/server APIs are absent; no feature guide invents new services.
- Historical backup source files are references, not independent active features.

## How to use these guides

Use the [template](feature-template.md) for additional features. Stage 7 will sequence the proposed tasks by dependency; these files do not create an implementation schedule. Existing verification commands and missing coverage are stated separately. Manual checks should use disposable fixtures and copies, never valuable user data.

Source names and paths were checked against the checkout during Stage 6. The regression suite and installer builds were not rerun for these documentation-only changes. Existing Stage 1/4 verification evidence retains its original limits.

Next is Stage 7, implementation plan. Stop until the user requests continuation.

