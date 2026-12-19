# Builds Wisp into %LOCALAPPDATA%\wisp, outside OneDrive, and prints its size.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$work = Join-Path $env:LOCALAPPDATA 'wisp'
$python = Join-Path $work 'venv\Scripts\python.exe'
$app = Join-Path $work 'dist\wisp'
$zip = Join-Path $work 'dist\wisp.zip'

& $python -m PyInstaller --noconfirm --log-level ERROR --distpath "$work\dist" --workpath "$work\build" "$root\packaging\wisp.spec"
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed.' }

if (Test-Path $zip) { Remove-Item $zip }
& "$env:SystemRoot\System32\tar.exe" -a -c -f $zip -C "$work\dist" wisp
if ($LASTEXITCODE -ne 0) { throw 'Could not create the zip file.' }

$size = (Get-ChildItem $app -Recurse -File | Measure-Object Length -Sum).Sum
'Built {0}: {1:N0} MB, {2:N0} MB zipped' -f $app, ($size / 1MB), ((Get-Item $zip).Length / 1MB)
