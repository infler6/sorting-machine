param(
    [Parameter(Mandatory = $true)][string]$PreviousInstaller,
    [Parameter(Mandatory = $true)][string]$CurrentInstaller
)

$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true') {
    throw 'Run this check only on a disposable GitHub Actions Windows runner.'
}

$previous = (Resolve-Path -LiteralPath $PreviousInstaller).Path
$current = (Resolve-Path -LiteralPath $CurrentInstaller).Path
$install = Join-Path $env:RUNNER_TEMP 'sorting-machine-upgrade-test'
$appPath = Join-Path $install 'Sorting Machine.exe'
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'

function Install-Version([string]$path) {
    $arguments = '/VERYSILENT /SUPPRESSMSGBOXES /SP- /NORESTART /NOICONS /DIR="{0}"' -f $install
    $result = Start-Process -FilePath $path -ArgumentList $arguments -WindowStyle Hidden -Wait -PassThru
    if ($result.ExitCode -or -not (Test-Path -LiteralPath $appPath -PathType Leaf)) {
        throw "Installer failed with exit code $($result.ExitCode): $path"
    }
}

Install-Version $previous
$settings = Join-Path $install 'sorting_machine_settings.json'
$database = Join-Path $install 'sorting_history.db'
Set-Content -LiteralPath $settings -Encoding utf8 -NoNewline -Value '{"first_launch_welcome_seen":true,"theme":"light","motion":"fade"}'
$env:SORTING_MACHINE_UPGRADE_DB = $database
& $python -c @'
import os, sqlite3
db = sqlite3.connect(os.environ['SORTING_MACHINE_UPGRADE_DB'])
db.execute('CREATE TABLE sorting_history (id INTEGER PRIMARY KEY, batch_id TEXT NOT NULL, original_path TEXT NOT NULL, destination_path TEXT NOT NULL, filename TEXT NOT NULL, timestamp TEXT NOT NULL)')
db.execute("INSERT INTO sorting_history VALUES (1, 'upgrade-fixture', 'C:/fixture/a.txt', 'C:/fixture/TXT/a.txt', 'a.txt', '2020-01-01 00:00:00')")
db.commit()
db.close()
'@
if ($LASTEXITCODE) { exit $LASTEXITCODE }

Install-Version $current
if (-not (Test-Path -LiteralPath $settings) -or -not (Test-Path -LiteralPath $database)) {
    throw 'Reinstall removed settings or history.'
}
$saved = Get-Content -LiteralPath $settings -Raw | ConvertFrom-Json
if ($saved.theme -cne 'light' -or $saved.motion -cne 'fade') {
    throw 'Reinstall changed saved settings.'
}

$app = [System.Diagnostics.Process]::Start($appPath)
$deadline = (Get-Date).AddSeconds(60)
try {
    do {
        $window = Get-Process -Name 'Sorting Machine' -ErrorAction SilentlyContinue |
            Where-Object { $_.Path -eq $appPath -and $_.MainWindowTitle -like 'Sorting Machine *' } |
            Select-Object -First 1
        if (-not $window) { Start-Sleep -Seconds 1 }
    } until ($window -or (Get-Date) -ge $deadline)
    if (-not $window) { throw 'Upgraded application did not open its main window.' }
} finally {
    Get-Process -Name 'Sorting Machine' -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -eq $appPath } |
        Stop-Process -Force -ErrorAction SilentlyContinue
}

& $python -c @'
import os, sqlite3
db = sqlite3.connect(os.environ['SORTING_MACHINE_UPGRADE_DB'])
assert db.execute("SELECT batch_id, original_path FROM sorting_history WHERE id=1").fetchone() == ('upgrade-fixture', 'C:/fixture/a.txt')
assert {'undone', 'created_folder'}.issubset({row[1] for row in db.execute('PRAGMA table_info(sorting_history)')})
assert db.execute('PRAGMA integrity_check').fetchone() == ('ok',)
db.close()
'@
if ($LASTEXITCODE) { exit $LASTEXITCODE }
$saved = Get-Content -LiteralPath $settings -Raw | ConvertFrom-Json
if ($saved.theme -cne 'light' -or $saved.motion -cne 'fade') {
    throw 'Launching the upgraded app changed saved settings.'
}
Write-Host 'Upgrade retained settings and the legacy history row.'
