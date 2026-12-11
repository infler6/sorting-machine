# Sorting Machine

Sorting Machine is a Windows desktop app for organizing files by type. Choose a folder to preview the moves. For example, a photo named `holiday.jpg` can move into a folder named `JPG`.

## Install on Windows

**[Download Sorting Machine for Windows](https://github.com/infler6/sorting-machine/releases/latest/download/Sorting-Machine-Setup.exe)**

Open `Sorting-Machine-Setup.exe` to install the app. [View release notes and checksums](https://github.com/infler6/sorting-machine/releases/latest).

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

## Build the Windows installer

See the [Windows packaging guide](packaging/README.md) for local builds and GitHub releases.
