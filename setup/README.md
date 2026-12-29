# Install Sorting Machine on Windows

For the complete documentation set, see the [repository documentation index](../docs/README.md). The [machine setup guide](../docs/setup/README.md) covers source setup, dependency checks, troubleshooting and release verification.

This folder contains a copy of the **Sorting Machine v3.19** Windows installer. Use the [latest release](https://github.com/infler6/sorting-machine/releases/latest) for the newest installer, checksum, and source archives.

## Install or update

1. Download [`Sorting-Machine-Setup.exe`](Sorting-Machine-Setup.exe?raw=true).
2. If you’re updating, close Sorting Machine before running the installer.
3. Open the downloaded file and follow the setup wizard. When updating, choose the same installation folder as your existing copy.
4. Open **Sorting Machine** from the Start menu. You can also create a desktop shortcut during setup.

## Verify the v3.19 installer

From the folder containing the downloaded installer, run this command in PowerShell.

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\Sorting-Machine-Setup.exe
```

Compare the result with [`SHA256SUMS.txt`](https://github.com/infler6/sorting-machine/releases/download/v3.19/SHA256SUMS.txt). For another version, use the checksum attached to its release.

## Sort a folder

1. Choose the folder you want to organize. Sorting Machine scans its subfolders too.
2. Review each file’s current location and proposed destination. For example, `holiday.jpg` can move into a `JPG` folder.
3. Select **Start Sorting** and review the confirmation before continuing.

## Before sorting

Review the proposed destinations before confirming a sort. Start with copies of files in a small folder and keep a separate backup of important data. Sorting can disrupt projects, shortcuts, or other programs that expect files at their original paths. Undo History depends on the local `sorting_history.db` file and may be unable to restore files that were changed or removed after sorting. You decide which folder to sort and whether to confirm the move. The [MIT license](../LICENSE) includes the project's warranty and liability disclaimer.

## Undo a sort

Open **Undo History**, select the sorting session, and review the files before restoring them. Keep `sorting_history.db` so the app can find past sessions.

## Test the Archives fix

1. Install version 3.19 and reopen the app.
2. Create a disposable folder containing sample.txt and an empty folder named Empty-Test. Let the app create Archives.
3. Sort the folder. Confirm Empty-Test appears inside Archives.
4. Undo that session. Confirm sample.txt and Empty-Test return and the empty Archives directory disappears.
5. Repeat the sort and undo twice.
6. Sort again, place keep.txt inside Archives, then undo. Archives and keep.txt must remain, and the undo result should report remaining items.

The app preserves pre-existing Archives directories when it has no ownership record. Cleanup warnings appear in the immediate undo result. This update does not retroactively identify directories created by older versions.

## Developer references

- [Application source](../src/sorting_machine.py)
- [Testing strategy](../docs/testing/README.md)
- [Debugging guide](../docs/debugging/README.md)
- [Release process](../RELEASE-PROCESS.md)
