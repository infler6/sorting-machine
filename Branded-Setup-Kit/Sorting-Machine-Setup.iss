; Extract the kit into a folder immediately inside the project containing main.py.
#define BuildPython AddBackslash(SourcePath) + "..\.venv\Scripts\python.exe"
#if !FileExists(BuildPython)
  #error Open the extracted script from the kit folder beside main.py and .venv.
#endif
#if Exec(BuildPython, "build_installer_app.py", SourcePath) != 0
  #error The app build failed. Open build\build.log inside the extracted kit for the error.
#endif
#include "build\version.iss"
#define AppName "Sorting Machine"
#define AppExe "Sorting Machine.exe"

[Setup]
AppId={{1377D7BC-A4FD-4DE8-847C-3E68C6C37E71}
AppName={#AppName}
AppVersion={#AppVersion}
ArchitecturesAllowed=x64compatible
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
LicenseFile=LICENSE.txt
DisableWelcomePage=no
DisableDirPage=no
DisableProgramGroupPage=no
DisableReadyPage=no
DisableFinishedPage=no
AlwaysShowDirOnReadyPage=yes
WizardStyle=modern
Uninstallable=yes
SetupIconFile=assets\Sorting-Machine.ico
WizardSmallImageFile=assets\Sorting-Machine.png
WizardImageFile=assets\Wizard-Brand.png
UninstallDisplayIcon={app}\Sorting-Machine.ico
OutputDir=..\installer
OutputBaseFilename=Sorting-Machine-Setup

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "build\dist\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion
Source: "assets\Sorting-Machine.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"; IconFilename: "{app}\Sorting-Machine.ico"; WorkingDir: "{app}"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; IconFilename: "{app}\Sorting-Machine.ico"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Description: "Launch {#AppName}"; Flags: nowait postinstall skipifsilent
