# Install Sorting Machine on Windows

This folder contains a copy of the **Sorting Machine v3.18** Windows installer. Use the [latest release](https://github.com/infler6/sorting-machine/releases/latest) for the newest installer, checksum, and source archives.

## Install or update

1. Download [`Sorting-Machine-Setup.exe`](Sorting-Machine-Setup.exe?raw=true).
2. If you’re updating, close Sorting Machine before running the installer.
3. Open the downloaded file and follow the setup wizard. When updating, choose the same installation folder as your existing copy.
4. Open **Sorting Machine** from the Start menu. You can also create a desktop shortcut during setup.

## Verify the v3.18 installer

From the folder containing the downloaded installer, run this command in PowerShell.

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\Sorting-Machine-Setup.exe
```

Compare the result with [`SHA256SUMS.txt`](https://github.com/infler6/sorting-machine/releases/download/v3.18/SHA256SUMS.txt). For another version, use the checksum attached to its release.

## Sort a folder

1. Choose the folder you want to organize. Sorting Machine scans its subfolders too.
2. Review each file’s current location and proposed destination. For example, `holiday.jpg` can move into a `JPG` folder.
3. Select **Start Sorting** and review the confirmation before continuing.

## Before sorting

Review the proposed destinations before confirming a sort. Start with copies of files in a small folder and keep a separate backup of important data. Sorting can disrupt projects, shortcuts, or other programs that expect files at their original paths. Undo History depends on the local `sorting_history.db` file and may be unable to restore files that were changed or removed after sorting. You decide which folder to sort and whether to confirm the move. The [MIT license](../LICENSE) includes the project's warranty and liability disclaimer.

## Undo a sort

Open **Undo History**, select the sorting session, and review the files before restoring them. Keep `sorting_history.db` so the app can find past sessions.
