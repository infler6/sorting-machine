# Machine setup

Stage 8 documents the inspected checkout at f86bf1332d08228214d67c92a3c668b84a821f61 on design-. No application code changed. An ignored .venv was created locally for verification.

## Supported environment and prerequisites

The existing installer targets Windows x64compatible and advertises Windows 11. Exact older Windows support remains unresolved. Existing CI uses windows-2025; this does not establish every consumer Windows version.

| Tool | Project requirement | Observed locally in Stage 8 |
| --- | --- | --- |
| Python | 3.12 for builds | uv-managed CPython 3.12.16 available and used |
| PySide6 | 6.9.3 | Installed; import/window check passed |
| PyInstaller | 6.16.0 for packaging | Not installed or tested during this stage |
| PowerShell | 7 in existing build guide | 7.6.9 |
| Git | Source checkout | 2.56.0.windows.2 |
| Inno Setup | 6; ISCC.exe on PATH or default location | Not found on PATH or default location |
| Python launcher | py -3.12 in existing quick start | py and plain python not on this session's PATH |
| uv | Optional local environment manager, not project requirement | Available and used |
| Git Bash | Optional build.sh / verify-release.sh wrapper | Not exercised in Stage 8 |

Runtime requirements are in [requirements.txt](../../requirements.txt). Build requirements include them through [requirements-build.txt](../../requirements-build.txt). No full dependency lockfile is present. Direct versions are pinned; do not describe all transitive resolution as locked.

No database server, container, API key or cloud account is required to run the desktop app. Installing dependencies and downloading releases require network access.

## Obtain and open the source

PowerShell, from a writable parent directory you choose, for a new checkout only:

```powershell
git clone https://github.com/infler6/sorting-machine.git
Set-Location sorting-machine
git status --short
git branch --show-current
```

Expected result is a checkout containing src, requirements.txt and build.ps1. Cloning was not repeated during Stage 8. If you already have a checkout, open that existing folder and preserve uncommitted work; do not clone over it.

This session uses:
`C:/Users/infle/.codex/visualizations/2026/12/13/01a27066-0d41-7d23-b0dc-9577d1822fb1/release-319`.

All subsequent commands use PowerShell from the repository root unless stated otherwise. Open the folder in your preferred editor; no editor-specific extension is required.

## Create the Python environment

For a machine with the Windows Python launcher and Python 3.12 installed:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Expected result is a project-local interpreter and PySide6 6.9.3. This standard launcher path is source-verified but was not executed because py is unavailable here. Do not overwrite an existing environment with a different interpreter without inspecting it first.

The alternative actually verified in this session, using an already-installed Python 3.12 through uv:

```powershell
uv --cache-dir ../.uv-cache venv --python 3.12 --no-python-downloads .venv
uv --cache-dir ../.uv-cache pip install --python .venv/Scripts/python.exe -r requirements.txt
.\.venv\Scripts\python.exe -m ensurepip
.\.venv\Scripts\python.exe -m pip check
```

The uv-created environment initially omitted pip; ensurepip makes it compatible with build.ps1, which invokes python -m pip. Expected final output is No broken requirements found. All four commands succeeded in this session after network access for PyPI was permitted.

Use the explicit environment interpreter in every command; shell activation is optional. There is no need to change PowerShell execution policy to run the Python executable.

## Configuration, database and fixtures

No .env.example or required environment file exists. Do not invent API credentials or copy secrets into the repository. Normal startup loads local settings or defaults.

Source startup creates/upgrades sorting_history.db at repository root. It uses sorting_machine_settings.json there for settings. Frozen builds use the installed executable's directory instead. No separate migration command exists. owned_archives is created lazily when archive tracking/cleanup needs it. Read [database documentation](../database/README.md) before recovery or data relocation.

No production seed command exists. For a manual trial, create a disposable folder outside protected application/cache locations with copies of sample files and an empty subfolder. Never seed or replace your real history database for testing. The regression suite already creates its own temporary fixtures.

## Start and confirm the app

PowerShell, repository root:

```powershell
.\.venv\Scripts\python.exe src/sorting_machine.py
```

Expected result is the Sorting Machine 3.19 window, with Organize, Analysis, Activity, Undo History and Settings. Select the disposable folder, inspect the preview, sort, then undo the matching session. Confirm original file content and folder structure return and app-owned empty Archives is removed.

This exact visible launch and manual sorting journey were not performed in Stage 8. Instead, a temporary harness loaded the actual module, redirected history/settings and the database default to a temporary directory, created QApplication and SortingMachine with QT_QPA_PLATFORM=offscreen, processed events, checked the window title and closed storage. That check passed without writing a real user database. It is startup evidence, not visual or full end-to-end verification.

For normal manual use, do not set QT_QPA_PLATFORM=offscreen. If a prior shell has that variable set, remove it from that shell before a visible launch.

## Tests and checks

PowerShell, repository root:

```powershell
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Verified results were Python 3.12.16, no broken dependencies and eight passing tests. [The suite](../../tests/test_archive_cleanup.py) extracts actual worker definitions with Qt signals stubbed. It does not test every GUI, sorting, migration or packaging path.

## Build the installer

Install Inno Setup 6 separately, then ensure ISCC.exe is on PATH or installed in its standard Program Files (x86) directory. PowerShell, repository root:

```powershell
pwsh -NoProfile -File ./build.ps1
```

The script enforces Python 3.12, installs requirements-build.txt, runs Inno Setup and prints the installer checksum. Expected output file is installer/Sorting-Machine-Setup.exe. Detailed build errors are written to packaging/windows/build/build.log.

The optional build.ps1 -InstallInnoSetup path invokes Chocolatey if Inno is missing. It requires Chocolatey and appropriate installation permissions; this is not a universal machine prerequisite and was not run in Stage 8.

Git Bash alternative, repository root:

```bash
bash build.sh
```

This wrapper requires cygpath and pwsh.exe and invokes the same build.ps1. It was inspected, not executed here.

Installer builds were not verified locally because Inno Setup was unavailable. Do not infer a successful installer build from passing Python tests.

## Installation and release verification

The existing test-windows.ps1 explicitly refuses to run unless GITHUB_ACTIONS=true. It belongs on the disposable Windows runner in [the workflow](../../.github/workflows/check-windows-installer.yml). Do not spoof that variable to run it against a personal machine.

For manual installation testing, use a disposable Windows VM, run the built installer, confirm startup and check upgrade behavior with representative history/settings. This procedure was not executed in Stage 8.

Git Bash, repository root, checks an already-published installer:

```bash
bash verify-release.sh v3.19
```

Expected result is a successful release checksum message. This command downloads temporary assets and removes its temporary download files. It was inspected, not rerun in Stage 8. Publication itself follows [RELEASE-PROCESS.md](../../RELEASE-PROCESS.md) and is outside this stage.

## Stop and preserve state

Close the application normally after work finishes. The app blocks closure while workers/history refresh are active; use Pause/Cancel where offered and let the current operation finish. No server or daemon needs stopping.

Do not delete sorting_history.db to resolve an ordinary UI problem. Keep it and related backups/settings for recovery. The .venv directory is a replaceable dependency environment; replacing it is separate from application data recovery. No deletion commands are required by this setup guide.

## Troubleshooting

| Symptom | Check | Action / limitation |
| --- | --- | --- |
| py or python unavailable | Get-Command py,python,uv | Use the verified uv path if Python 3.12 is installed through uv; otherwise install/configure Python 3.12 |
| Wrong Python version | Explicit .venv interpreter --version | Use a 3.12 environment; do not accidentally reuse the 3.15 interpreter for packaging |
| No module named pip | .venv interpreter -m pip --version | Run the environment interpreter with -m ensurepip |
| PySide6 missing | pip check and interpreter path | Install requirements.txt into the same environment used to launch |
| Download blocked | Dependency install error | Resolve network/proxy access; do not disable TLS checks |
| No window | Inspect terminal error and QT_QPA_PLATFORM | Use a desktop session and unset an unintended offscreen override |
| Inno compiler unavailable | Get-Command ISCC.exe | Install Inno Setup 6 or add its directory to PATH |
| Build failure | packaging/windows/build/build.log | Use the first actionable error; preserve log without sharing private paths unnecessarily |
| Windows smoke script refuses local execution | Read script guard | Use the GitHub Actions workflow or a separate manual VM check |
| History differs between installed/source app | Compare BASE_DIRECTORY locations | They use separate storage; do not blindly copy/merge databases |
| UI too large for display | Minimum 1100 × 720 logical size | Smaller logical desktop support remains unresolved |
| Installer trust warning | Artifact/signature check | Current installer was observed unsigned in Stage 5; signing is unresolved, not fixed by setup |

## Verification and stage boundary

Existing dependencies, build guards, paths and commands were checked against source. Created ignored .venv with CPython 3.12.16, installed pinned runtime dependencies, bootstrapped pip, passed dependency verification and all eight tests, and completed the isolated offscreen startup check. Network installation initially failed in the sandbox and succeeded with authorized network access.

No application code changed. No installer tooling, release, website or repository permission was changed. Visual interaction, full installer building, upgrade testing and older Windows compatibility remain unverified in this stage.

Next is Stage 9, testing documentation. Stop until the user requests continuation.

