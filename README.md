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

## Browse the repository

| Path | Contents |
| --- | --- |
| [`src/`](src/) | Active desktop app source. |
| [`setup/`](setup/) | Windows installer and installation guide. |
| [`requirements.txt`](requirements.txt) | Python dependencies. |
| [`packaging/windows/`](packaging/windows/) | Windows installer scripts, PyInstaller configuration, and branding assets. |
| [`archive/backups/`](archive/backups/) | Five earlier copies of the app source. |
| [Project documentation](docs/development.md) | Development commands, build steps, [project history](docs/project-history.md), and the [complete file inventory](docs/repository-files.json). |
| [Release workflow](.github/workflows/sorting-machine-release.yml) | Builds, tests, and publishes the Windows installer. |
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

## Build a release

The Windows release workflow builds the installer from a tag matching `APP_VERSION` in `src/sorting_machine.py`. It tests a silent installation before publishing the installer and its SHA-256 checksum.

Use the [Windows packaging guide](packaging/windows/README.md) for a local build and the [release runbook](docs/release-process.md) for publishing and verifying a version.
