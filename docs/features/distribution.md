# Feature: Windows packaging, installation and updates

## Status
Existing v3.19 release; P19 is Partial on the review branch. A disposable Windows upgrade check is added to CI but has not run there yet. P20 signing remains Deferred by D04. P22/P23 are blocked by the open release gates in [release readiness](../release-candidate/README.md).

## User outcome
Build a versioned installer, verify installation and launch, publish release artifacts, then users close the app and install the update.

## Scope
Covers windows packaging, installation and updates in the current product. Accounts, cloud synchronization and automatic updating are excluded unless explicitly identified as later decisions.

## Dependencies
Release policy, signing decision, regression gates. See [architecture](../architecture/README.md), [design](../design/README.md), [database](../database/README.md) and [security](../auth-and-security/README.md).

## User flow
Build a versioned installer, verify installation and launch, publish release artifacts, then users close the app and install the update.

## UI requirements
Follow the screen, dialog, keyboard and status rules in the [design guide](../design/README.md). Show loading, empty, partial, cancelled and failure states only where applicable. Preserve focus when results update and expose full paths through details.

## Data and interfaces
APP_VERSION, tag, installer identity and checksum assets; existing history/settings retained separately.

Existing extension points: build.ps1, build_installer.py, sorting-machine.iss, test-windows.ps1, release workflow. Desktop symbols are in [src/sorting_machine.py](../../src/sorting_machine.py); distribution and website paths are listed in the [audit](../audit/README.md). No new API, IPC contract or schema is approved by this guide.

## Permissions
Desktop operations run under the current OS user's permissions. Filesystem-changing actions require confirmation and worker-side validation. Website visitors receive public content only. Release publication requires maintainer/workflow authorization. Apply the operation-specific [access matrix](../auth-and-security/README.md#access-matrix-and-enforcement).

## Implementation steps
1. Add regression execution to CI in a later task.
2. Test upgrading with representative existing history/settings.
3. Define signature ownership before implementing signing.
4. Verify the release version, setup copy and downloadable bytes agree.

## Acceptance criteria
- Version/tag match.
- Installer installs and opens on the supported Windows runner.
- Published artifact matches its checksum.
- Existing user state survives a tested upgrade.

## Verification
Existing commands are `./build.ps1 -InstallInnoSetup` and `./test-windows.ps1` in PowerShell, and `bash verify-release.sh v3.19` in Git Bash, all from repository root. `test-upgrade-windows.ps1` runs only on a disposable GitHub Actions Windows runner, after the prior v3.19 installer and a newly built candidate are available. It installs both into the same path, seeds representative settings and legacy history, launches the upgraded application, and checks retained data and database integrity. It has parsed successfully but has not run on CI.

The existing repository setup copy and published v3.19 asset both hash to SHA-256 `7a73e5f3520d325a8ed49941953230a0222457523db30aef12ef3059b947a15a` and are 51,433,546 bytes. The setup copy reports ProductVersion 3.19. This verifies the existing release identity only. The full suite runs from repository root with `python -m unittest discover -s tests -v`; its success cannot substitute for the installer upgrade and GUI checks.

## Release and recovery
Keep prior releases. Older executable installation is not proof that downgraded history is compatible. Current installer is unsigned.

