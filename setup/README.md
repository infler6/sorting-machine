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

## Undo a sort

Open **Undo History**, select the sorting session, and review the files before restoring them. Keep `sorting_history.db` so the app can find past sessions.
