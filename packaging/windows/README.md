# Build the Windows installer

From the repository root on Windows, create a Python 3.12 environment and install the build dependencies.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt PyInstaller==6.16.0
```

Open `packaging/windows/sorting-machine.iss` in Inno Setup 6 and select **Build → Compile**. The build helper stages the app with installer branding and the first-run welcome, then packages it with PyInstaller.

The finished installer is `installer/Sorting-Machine-Setup.exe` from the repository root. If compilation fails, check `packaging/windows/build/build.log`.

Test the installer on Windows before distribution. Verify that it launches, preserves the existing installation location during an update, and creates any shortcuts you selected.
