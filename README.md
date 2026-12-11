# Sorting Machine

Sorting Machine is a Windows desktop app that organizes files into folders by type. Preview the proposed moves before sorting and use Undo History to put files back after a sorting session.

## Download

**[Download Sorting Machine for Windows (.exe)](https://github.com/infler6/sorting-machine/releases/latest/download/Sorting-Machine-Setup.exe)**

Open the [latest GitHub release](https://github.com/infler6/sorting-machine/releases/latest) to find the Windows installer, checksum, and source archives for the same version.

| Download | Contents |
| --- | --- |
| [SHA-256 checksum](https://github.com/infler6/sorting-machine/releases/latest/download/SHA256SUMS.txt) | Verify the installer download. |
| Source code (ZIP or TAR.GZ) | Download the app source and installer build files from the release’s **Assets** section. |

See the [setup guide](setup/) for installation and everyday use. The folder also contains a copy of the Windows installer.

## How the Windows installer is built

1. [`src/sorting_machine.py`](src/sorting_machine.py) contains the app and its version. The [installer build helper](packaging/windows/build_installer.py) stages a copy with the Sorting Machine logo and first-run welcome, then bundles it with PyInstaller.
2. [`sorting-machine.iss`](packaging/windows/sorting-machine.iss) tells Inno Setup how to package the app and [branding assets](packaging/windows/assets/), create Start menu and optional desktop shortcuts, and recognize an existing installation during an update.
3. The [Windows build check](.github/workflows/check-windows-installer.yml) compiles the installer, installs it in a temporary directory, and confirms the app window opens. The [release workflow](.github/workflows/sorting-machine-release.yml) runs for a matching version tag and publishes the installer and its SHA-256 checksum together.

To build from a checkout on Windows with Python 3.12, PowerShell 7, and Inno Setup 6, run one of these commands from the repository root.

| Shell | Command |
| --- | --- |
| PowerShell | `pwsh -NoProfile -File ./packaging/windows/build.ps1` |
| Git Bash | `bash packaging/windows/build.sh` |

The build writes `installer/Sorting-Machine-Setup.exe` and prints its SHA-256 hash. See the [packaging guide](packaging/windows/README.md) for build troubleshooting and the [release runbook](docs/release-process.md) for publishing and updating the downloadable copy in `setup/`.

## Browse the repository

| Path | Contents |
| --- | --- |
| [`src/`](src/) | Active desktop app source. |
| [`setup/`](setup/) | Windows installer and installation guide. |
| [`requirements.txt`](requirements.txt) | Python dependencies. |
| [`packaging/windows/`](packaging/windows/) | Windows installer scripts, PyInstaller configuration, and branding assets. |
| [`archive/backups/`](archive/backups/) | Five earlier copies of the app source. |
| [Project documentation](docs/development.md) | Development commands, build steps, [project history](docs/project-history.md), and the [complete file inventory](docs/repository-files.json). |
| [`LICENSE`](LICENSE) | Project license. |

## Sort a folder

1. Open Sorting Machine and choose the folder you want to organize. The scan includes its subfolders.
2. Check the original and destination paths in the preview. For example, `holiday.jpg` can move into a `JPG` folder. For your first sort, try a folder with a few copies of files.
3. Select **Start Sorting** and review the confirmation. Moving project or application files can break software that expects those files in their original locations.

## Undo a sort

Open **Undo History**, choose the sorting session, and review its details. Keep the local `sorting_history.db` file. It stores the paths the app uses to put files back.

## Run from source

On Windows with Python 3.12, run these commands from the project folder.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src/sorting_machine.py
```

