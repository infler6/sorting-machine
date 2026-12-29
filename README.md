# Sorting Machine

Sorting Machine is a Windows desktop app that organizes files into folders by type. Preview the proposed moves before sorting and use Undo History to put files back after a sorting session.

**[Download the complete ZIP](https://github.com/infler6/sorting-machine/archive/refs/heads/main.zip)** · **[Get the Windows installer (.exe)](https://github.com/infler6/sorting-machine/releases/latest/download/Sorting-Machine-Setup.exe)**

The documentation index is in [`docs/README.md`](docs/README.md). It links to the repository audit, architecture, design, database, security, feature, setup, testing, debugging and implementation-plan guides.

The ZIP includes the Windows installer, current source code, and build files. Choose **Extract All**, open `setup`, and double-click `Sorting-Machine-Setup.exe`.

| Inside the ZIP | What to open |
| --- | --- |
| Windows installer · v3.19 | [`setup/Sorting-Machine-Setup.exe`](setup/Sorting-Machine-Setup.exe?raw=true) · [Installation guide](setup/README.md) |
| Application source | [`src/sorting_machine.py`](src/sorting_machine.py) · [Run from source](DEVELOPMENT.md) |
| Release details | [Changelog](CHANGELOG.md) · [v3.19 release](https://github.com/infler6/sorting-machine/releases/tag/v3.19) · [Installer checksum](https://github.com/infler6/sorting-machine/releases/download/v3.19/SHA256SUMS.txt) |

## Version 3.19

Undo now removes empty Archives directories whose creation the app recorded, including when the session has no archived-folder records. Non-empty directories and unresolved archived folders are preserved. Cleanup failures appear in the undo result.

Older Archives directories without ownership records remain preserved. Cleanup warnings are shown immediately and are not saved as separate history entries.

[Website](https://www.sortmyfile.app/) · [Test the fix](setup/README.md#test-the-archives-fix) · [Regression tests](tests/test_archive_cleanup.py)
## Built with

- **Python 3.12 and PySide6** power the Windows desktop app.
- **SQLite** stores Undo History through SQL queries in the Python code.
- **PyInstaller and Inno Setup** bundle the app and create the Windows installer. [Windows build guide](WINDOWS-BUILD.md)
- **PowerShell** runs the installer build and the Windows install and launch check. [Build script](build.ps1) · [Launch check](test-windows.ps1)

## Full folder tree

Select any filename or folder to open it on `main`. The [JSON inventory](docs/repository-files.json) provides the same file list in a machine-readable format.

**`sorting-machine/`**

- [`.gitattributes`](.gitattributes) — Sets Bash line endings and GitHub language detection rules.
- [`.github/`](.github/) — GitHub Actions and release metadata.
  - [`sorting-machine-kit.txt`](.github/sorting-machine-kit.txt) — Points the release workflow to the Windows installer kit.
  - [`sorting-machine-source.json`](.github/sorting-machine-source.json) — Records source paths tracked by the original publisher.
  - [`workflows/`](.github/workflows/) — Automated Windows checks and releases.
    - [`check-windows-installer.yml`](.github/workflows/check-windows-installer.yml) — Builds, installs, and launches the app on Windows.
    - [`sorting-machine-release.yml`](.github/workflows/sorting-machine-release.yml) — Builds tagged versions and publishes the EXE and checksum.
- [`.gitignore`](.gitignore) — Ignores build output, local app data, and credential files.
- [`CHANGELOG.md`](CHANGELOG.md) — Summarizes the published release and changes in development.
- [`DEVELOPMENT.md`](DEVELOPMENT.md) — Shows how to run and test the app from source.
- [`LICENSE`](LICENSE) — MIT license for the project.
- [`PROJECT-HISTORY.md`](PROJECT-HISTORY.md) — Records milestones and maps the old layout to the current one.
- [`README.md`](README.md) — Repository homepage with download, usage, and build details.
- [`RELEASE-PROCESS.md`](RELEASE-PROCESS.md) — Explains how to tag, publish, and verify a release.
- [`WINDOWS-BUILD.md`](WINDOWS-BUILD.md) — Explains Windows builds and troubleshooting.
- [`archive/`](archive/) — Historical project files.
  - [`backups/`](archive/backups/) — Earlier snapshots of the Python app.
    - [`README.md`](archive/backups/README.md) — Explains why the snapshots are kept.
    - [`main-backup-1.py`](archive/backups/main-backup-1.py) — Archived v3.2 app source.
    - [`main-backup-2.py`](archive/backups/main-backup-2.py) — Archived v3.7 app source.
    - [`main-backup-3.py`](archive/backups/main-backup-3.py) — Archived v3.8 app source.
    - [`main-backup-4.py`](archive/backups/main-backup-4.py) — Archived v3.11 app source.
    - [`main-backup-5.py`](archive/backups/main-backup-5.py) — Archived v3.17 app source.
- [`build.ps1`](build.ps1) — Sets up Python, compiles the EXE, and prints its SHA-256.
- [`build.sh`](build.sh) — Runs the PowerShell build from Git Bash on Windows.
- [`docs/`](docs/) — Machine-readable file inventory.
  - [`repository-files.json`](docs/repository-files.json) — Machine-readable inventory of all tracked files.
  - [`README.md`](docs/README.md) — Documentation index.
  - [`audit/`](docs/audit/) — Repository audit.
  - [`architecture/`](docs/architecture/) — Architecture and decision records.
  - [`design/`](docs/design/) — UI rules and theme tokens.
  - [`database/`](docs/database/) — SQLite schema and recovery behavior.
  - [`auth-and-security/`](docs/auth-and-security/) — Access rules and security requirements.
  - [`features/`](docs/features/) — Feature guides and template.
  - [`plan/`](docs/plan/) — Dependency-ordered implementation plan.
  - [`setup/`](docs/setup/) — Verified machine setup instructions.
  - [`testing/`](docs/testing/) — Test strategy and coverage limits.
  - [`debugging/`](docs/debugging/) — Debugging workflow and troubleshooting table.
- [`packaging/`](packaging/) — Files used to package the app.
  - [`windows/`](packaging/windows/) — Windows installer definition, build helper, and branding assets.
    - [`LICENSE.txt`](packaging/windows/LICENSE.txt) — License text shown by the setup wizard.
    - [`assets/`](packaging/windows/assets/) — Images and icons used by the installer and app.
      - [`Sorting-Machine.ico`](packaging/windows/assets/Sorting-Machine.ico) — Icon for the EXE and Windows shortcuts.
      - [`Sorting-Machine.png`](packaging/windows/assets/Sorting-Machine.png) — Logo shown in the app and setup wizard.
      - [`Wizard-Brand.png`](packaging/windows/assets/Wizard-Brand.png) — Artwork for the installer wizard.
    - [`build_installer.py`](packaging/windows/build_installer.py) — Adds branding and first-run welcome, then bundles the app.
    - [`sorting-machine.iss`](packaging/windows/sorting-machine.iss) — Defines installer files, shortcuts, and upgrade behavior.
- [`requirements-build.txt`](requirements-build.txt) — Lists PyInstaller and includes the app dependencies.
- [`requirements.txt`](requirements.txt) — Pins PySide6, the desktop app dependency.
- [`setup/`](setup/) — Windows download and end-user guide.
  - [`README.md`](setup/README.md) — Explains installation, checksum verification, sorting, and undo.
  - [`Sorting-Machine-Setup.exe`](setup/Sorting-Machine-Setup.exe) — Windows installer copied from the published v3.19 release.
- [`sorting-machine.spec`](sorting-machine.spec) — Configuration for a direct PyInstaller build.
- [`src/`](src/) — Active application source.
  - [`sorting_machine.py`](src/sorting_machine.py) — Runs the UI, previews and sorts files, and restores moves.
- [`test-windows.ps1`](test-windows.ps1) — Installs and launches the app on the Windows Actions runner.
- [`verify-release.sh`](verify-release.sh) — Downloads a tagged installer and checks its SHA-256.

See the [development guide](DEVELOPMENT.md) for the source setup and the [project history](PROJECT-HISTORY.md) for the earlier layout.

## How the Windows installer is built

1. [`src/sorting_machine.py`](src/sorting_machine.py) contains the app and its version. The [installer build helper](packaging/windows/build_installer.py) stages a copy with the Sorting Machine logo and first-run welcome, then bundles it with PyInstaller.
2. [`sorting-machine.iss`](packaging/windows/sorting-machine.iss) tells Inno Setup how to package the app and [branding assets](packaging/windows/assets/), create Start menu and optional desktop shortcuts, and recognize an existing installation during an update.
3. The [Windows build check](.github/workflows/check-windows-installer.yml) compiles the installer, installs it in a temporary directory, and confirms the app window opens. The [release workflow](.github/workflows/sorting-machine-release.yml) runs for a matching version tag and publishes the installer and its SHA-256 checksum together.

To build from a checkout on Windows with Python 3.12, PowerShell 7, and Inno Setup 6, run one of these commands from the repository root.

| Shell | Command |
| --- | --- |
| PowerShell | `pwsh -NoProfile -File ./build.ps1` |
| Git Bash | `bash build.sh` |

The build writes `installer/Sorting-Machine-Setup.exe` and prints its SHA-256 hash. See the [packaging guide](WINDOWS-BUILD.md) for build troubleshooting and the [release runbook](RELEASE-PROCESS.md) for publishing and updating the downloadable copy in `setup/`.

## Sort a folder

1. Open Sorting Machine and choose the folder you want to organize. The scan includes its subfolders.
2. Check the original and destination paths in the preview. For example, `holiday.jpg` can move into a `JPG` folder. For your first sort, try a folder with a few copies of files.
3. Select **Start Sorting** and review the confirmation. Moving project or application files can break software that expects those files in their original locations.

## Before sorting

Sorting Machine moves files from their current locations. Review the preview and choose a small folder first. Keep a separate backup of important files. Moving project files, application data, or files used by other programs can break those programs. Undo History uses a local database and may be unable to restore files that were changed or removed after sorting. You decide which folder to sort and whether to confirm the move. The [MIT license](LICENSE) includes the project's warranty and liability disclaimer.

## Undo a sort

Open **Undo History**, choose the sorting session, and review its details. Keep the local `sorting_history.db` file. It stores the paths the app uses to put files back.

## Run from source

On Windows with Python 3.12, run these commands from the project folder.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src/sorting_machine.py
```


## Website and regression suite

- [Live website](https://www.sortmyfile.app/) · [Homepage source](index.html) · [Standalone HTML copy](indexupdatedsrmachine3.html)
- [Archives cleanup tests](tests/test_archive_cleanup.py) · [Test instructions](DEVELOPMENT.md#archives-regression-tests)
- ## Getting Started

### Windows

1. Download the latest installer from the Releases page.
2. Run `Sorting-Machine-Setup.exe`.
3. Follow the installation prompts.
4. Launch Sorting Machine from the Start menu.

### From source

```powershell
git clone https://github.com/infler6/sorting-machine.git
cd sorting-machine
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python src/sorting_machine.py
## Contributors

- [axionyxi](https://github.com/axionyxi)
