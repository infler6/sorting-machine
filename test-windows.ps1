$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true') {
    throw 'Run this check in GitHub Actions on a disposable Windows runner.'
}

Push-Location -LiteralPath $PSScriptRoot
try {
    $setup = Get-Item -LiteralPath 'installer/Sorting-Machine-Setup.exe'
    $install = Join-Path $env:RUNNER_TEMP 'sorting-machine-smoke-test'
    $arguments = '/VERYSILENT /SUPPRESSMSGBOXES /SP- /NORESTART /NOICONS /DIR="{0}"' -f $install
    $installer = Start-Process -FilePath $setup.FullName -ArgumentList $arguments -WindowStyle Hidden -Wait -PassThru
    $appPath = Join-Path $install 'Sorting Machine.exe'
    if ($installer.ExitCode -or -not (Test-Path -LiteralPath $appPath -PathType Leaf)) {
      throw "Windows installation failed (installer exit code $($installer.ExitCode))."
    }

    # Skip the first-run dialog so the check can see the main window.
    Set-Content -LiteralPath (Join-Path $install 'sorting_machine_settings.json') -Encoding ascii -Value '{"first_launch_welcome_seen":true}'
    $app = [System.Diagnostics.Process]::Start($appPath)
    $deadline = (Get-Date).AddSeconds(60)
    try {
      do {
        # A PyInstaller one-file bundle creates a child process for the GUI.
        $window = Get-Process -Name 'Sorting Machine' -ErrorAction SilentlyContinue |
          Where-Object { $_.Path -eq $appPath -and $_.MainWindowTitle -like 'Sorting Machine *' } |
          Select-Object -First 1
        if (-not $window) {
          Start-Sleep -Seconds 1
        }
      } until ($window -or $app.HasExited -or (Get-Date) -ge $deadline)

      if (-not $window) {
        throw 'The installed application did not open its main window.'
      }
      Write-Host "Opened $($window.MainWindowTitle)"
    } finally {
      Get-Process -Name 'Sorting Machine' -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -eq $appPath } |
        Stop-Process -Force -ErrorAction SilentlyContinue
    }
} finally {
    Pop-Location
}
