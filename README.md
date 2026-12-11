# Sorting Machine

Sorting Machine is a Windows desktop app that organizes files into folders by type. Preview the proposed moves before sorting and use Undo History to put files back after a sorting session.

## Download

Open the [latest GitHub release](https://github.com/infler6/sorting-machine/releases/latest) to find the Windows installer, checksum, and source archives for the same version.

| Download | Contents |
| --- | --- |
| [Windows installer (.exe)](https://github.com/infler6/sorting-machine/releases/latest/download/Sorting-Machine-Setup.exe) | Install or update Sorting Machine on Windows. |
| [SHA-256 checksum](https://github.com/infler6/sorting-machine/releases/latest/download/SHA256SUMS.txt) | Verify the installer download. |
| Source code (ZIP or TAR.GZ) | Download the app source and installer build files from the release’s **Assets** section. |

## Browse the repository

| Path | Contents |
| --- | --- |
| [`main.py`](main.py) | Desktop app source. |
| [`requirements.txt`](requirements.txt) | Python dependencies. |
| [`Sorting Machine.spec`](Sorting%20Machine.spec) | PyInstaller configuration. |
| [`Branded-Setup-Kit/`](Branded-Setup-Kit/) | Inno Setup script, branding assets, and installer build helper. |
| [Release workflow](.github/workflows/sorting-machine-release.yml) | Builds, tests, and publishes the Windows installer. |
| [`LICENSE`](LICENSE) | Project license. |
| `main_backup*.py` | Earlier copies of the app source. |

## Sort a folder

1. Open Sorting Machine and choose the folder you want to organize. The scan includes its subfolders.
2. Check the original and destination paths in the preview. For your first sort, try a folder with a few copies of files.
3. Select **Start Sorting** and review the confirmation. Moving project or application files can break software that expects those files in their original locations.

## Undo a sort

Open **Undo History**, choose the sorting session, and review its details. Keep the local `sorting_history.db` file. It stores the paths the app uses to put files back.

## Run from source

On Windows with Python 3.12, run these commands from the project folder.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

## Build a release

The Windows release workflow builds the installer from a tag matching `APP_VERSION` in `main.py`. It tests a silent installation before publishing the installer and its SHA-256 checksum.
