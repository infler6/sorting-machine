# Build the Windows installer

`packaging/` contains the Inno Setup script, the build script and the installer artwork. The application entry point is `main.py` at the repository root.

## Build locally

Install Python 3.12 and Inno Setup 6 on Windows. Run these commands from the repository root.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt PyInstaller==6.16.0
```

Open `packaging/Sorting-Machine-Setup.iss` in Inno Setup Compiler and choose **Build → Compile**. The installer appears at `installer/Sorting-Machine-Setup.exe`. If the Python build fails, check `packaging/build/build.log`.

Keep the same `AppId` in the Inno Setup script so Windows recognizes updates as the same application.

## Publish on GitHub

Set `APP_VERSION` in `main.py`, commit and push, then create and push a matching tag, such as `v3.19` for version `3.19`. The release workflow builds and smoke-tests the Windows installer, then publishes `Sorting-Machine-Setup.exe` and `SHA256SUMS.txt` under **Releases**.

The source files and build scripts go in Git. Generated installers belong in GitHub Releases. The app's settings, sorting history, and recovery files are local user data.
