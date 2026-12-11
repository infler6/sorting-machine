# Sorting Machine

Sorting Machine is a Windows desktop app for organizing files by type. Choose a folder to preview the moves. For example, a photo named `holiday.jpg` can move into a folder named `JPG`.

**Windows release v3.18** · Preview file moves, sort by type, and undo a sorting session.

**[Download the Windows installer (.exe)](https://github.com/infler6/sorting-machine/releases/latest/download/Sorting-Machine-Setup.exe)** · [Download the source ZIP](https://github.com/infler6/sorting-machine/archive/refs/heads/main.zip) · [View the app code](main.py)

Open `Sorting-Machine-Setup.exe` to install the app. [Release notes](https://github.com/infler6/sorting-machine/releases/latest) · [SHA-256 checksum](https://github.com/infler6/sorting-machine/releases/latest/download/SHA256SUMS.txt)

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
