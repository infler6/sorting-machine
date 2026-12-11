param(
    [switch]$InstallInnoSetup
)

$ErrorActionPreference = 'Stop'
$project = Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')
Push-Location -LiteralPath $project
try {
    $compiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if (-not $compiler) {
        $inno = Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6\ISCC.exe'
        if (-not (Test-Path -LiteralPath $inno) -and $InstallInnoSetup) {
            choco install innosetup --yes --no-progress
            if ($LASTEXITCODE) { exit $LASTEXITCODE }
        }
        if (-not (Test-Path -LiteralPath $inno)) {
            throw 'Install Inno Setup 6 or put ISCC.exe on PATH.'
        }
        $compiler = Get-Command $inno
    }

    $python = '.\.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $python)) {
        if (Get-Command py.exe -ErrorAction SilentlyContinue) {
            py -3.12 -m venv .venv
        } else {
            python -m venv .venv
        }
        if ($LASTEXITCODE) { exit $LASTEXITCODE }
    }

    & $python -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))'
    if ($LASTEXITCODE) { throw 'Create the project .venv with Python 3.12 before building.' }
    & $python -m pip install -r packaging/windows/requirements-build.txt
    if ($LASTEXITCODE) { exit $LASTEXITCODE }

    & $compiler.Source 'packaging/windows/sorting-machine.iss'
    if ($LASTEXITCODE) {
        $log = 'packaging/windows/build/build.log'
        if (Test-Path -LiteralPath $log) {
            Get-Content -LiteralPath $log -Tail 100
        }
        throw 'Inno Setup could not build the installer.'
    }

    $installer = Get-Item -LiteralPath 'installer/Sorting-Machine-Setup.exe'
    Get-FileHash -LiteralPath $installer.FullName -Algorithm SHA256
} finally {
    Pop-Location
}
