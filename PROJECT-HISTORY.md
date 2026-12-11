# Project history

Git history records the source that shipped and how the repository was reorganized.

| Milestone | Recorded change |
| --- | --- |
| [v3.18 source tag](https://github.com/infler6/sorting-machine/tree/v3.18) | Original published layout with `main.py`, `Sorting Machine.spec`, `Branded-Setup-Kit/`, and five root-level backups. |
| [v3.18 release](https://github.com/infler6/sorting-machine/releases/tag/v3.18) | Windows installer, SHA-256 checksum, and tagged source archives. |
| [Source and packaging reorganization](https://github.com/infler6/sorting-machine/commit/da61ebb138568eace49135567e8c5cb48a75b33d) | Moved the active source under `src/`, build files under `packaging/windows/`, and backups under `archive/backups/`. |
| [Setup folder](https://github.com/infler6/sorting-machine/commit/38a981434a1605b2f7d0b584646766f2af75db12) | Added a copy of the published installer and a guide. |
| [Windows build check](https://github.com/infler6/sorting-machine/commit/56e803414179bacdb33f9f1fdc6caa424316946d) | Added a separate Windows build, install, and launch check for changes to the source and installer. |

## Installer cleanup branch

The [Windows download and packaging update](https://github.com/infler6/sorting-machine/pull/4) is integrated into `main`. Its direct download link, installer build instructions, and upgrade guidance are available from the repository homepage. The current tree retains the five archived Python snapshots and the standalone PyInstaller spec.

## Old and current file locations

| Original location | Current location |
| --- | --- |
| `main.py` | [`src/sorting_machine.py`](src/sorting_machine.py) |
| `Sorting Machine.spec` | [`sorting-machine.spec`](sorting-machine.spec) |
| `Branded-Setup-Kit/build_installer_app.py` | [`packaging/windows/build_installer.py`](packaging/windows/build_installer.py) |
| `Branded-Setup-Kit/Sorting-Machine-Setup.iss` | [`packaging/windows/sorting-machine.iss`](packaging/windows/sorting-machine.iss) |
| `Branded-Setup-Kit/assets/` | [`packaging/windows/assets/`](packaging/windows/assets/) |
| `Branded-Setup-Kit/READ-ME.txt` | [`packaging/windows/README.md`](WINDOWS-BUILD.md) |
| `main_backup_1.py`, `main_backup2.py`, `main_backup3.py`, `main_backup_4.py`, `main_backup_5.py` | [`archive/backups/main-backup-1.py` through `main-backup-5.py`](archive/backups/) |

The root file list now surfaces the Windows build commands, dependency list, PyInstaller spec, and project and release guides.

The original publisher kit was a local tool for the root-level layout. The current process uses the [Windows build guide](WINDOWS-BUILD.md), [GitHub Actions workflows](.github/workflows/), and [release runbook](RELEASE-PROCESS.md).
