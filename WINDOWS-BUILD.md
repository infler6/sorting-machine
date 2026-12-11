# Build the Windows installer

Use Windows, Python 3.12, PowerShell 7, and Inno Setup 6. Run these commands from the repository root.

## PowerShell

```powershell
pwsh -NoProfile -File ./build.ps1
```

## Git Bash on Windows

```bash
bash build.sh
```

Both commands create or reuse the Python 3.12 environment in `.venv`, install the dependencies listed in [`requirements-build.txt`](requirements-build.txt), compile the installer, and print its SHA-256 hash.

The result is `installer/Sorting-Machine-Setup.exe`. If PyInstaller fails, see `packaging/windows/build/build.log`. If Inno Setup is installed outside its default location, add the directory containing `ISCC.exe` to your PATH.

## Build in the Inno Setup GUI

Create the environment and install the build requirements first.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
```

Open [`sorting-machine.iss`](packaging/windows/sorting-machine.iss) in Inno Setup and select **Build → Compile**. Inno Setup calls [`build_installer.py`](packaging/windows/build_installer.py). The helper stages a copy of the app with installer branding and the first-run welcome, and PyInstaller bundles that copy. [`sorting-machine.spec`](sorting-machine.spec) records the configuration for a direct PyInstaller build.

The [Windows Actions check](.github/workflows/check-windows-installer.yml) uses the same PowerShell build script. The [launch test](test-windows.ps1) installs the result in a temporary location on its Windows runner and looks for the app's main window. Keep the existing `AppId` in the Inno Setup script so Windows recognizes a new installer as an update. For a manual upgrade test, use a disposable Windows VM and check that the installer preserves your existing installation location, history, and settings.
