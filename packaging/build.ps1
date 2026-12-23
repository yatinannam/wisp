# Builds Wisp and its installer into %LOCALAPPDATA%\wisp\dist, outside OneDrive.
# The installer needs NSIS 3. Set NSIS_HOME if it is not found.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$work = Join-Path $env:LOCALAPPDATA 'wisp'
$python = Join-Path $work 'venv\Scripts\python.exe'
$app = Join-Path $work 'dist\wisp'
$version = (Select-String -Path "$root\pyproject.toml" -Pattern '^version = "(.+)"').Matches[0].Groups[1].Value
$installer = Join-Path $work "dist\wisp-setup-$version.exe"

# Ship exactly the packages in uv.lock, which has a hash for each. Fix a difference with: uv sync --locked
$env:UV_PROJECT_ENVIRONMENT = Join-Path $work 'venv'
Push-Location $root
uv sync --locked --check --quiet
$same = $LASTEXITCODE -eq 0
Pop-Location
if (-not $same) { throw 'The environment differs from uv.lock.' }

& $python -m PyInstaller --noconfirm --log-level ERROR --distpath "$work\dist" --workpath "$work\build" "$root\packaging\wisp.spec"
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed.' }
& $python "$root\packaging\licences.py" "$app\licences"
if ($LASTEXITCODE -ne 0) { throw 'Could not collect the licences.' }

$places = @($env:NSIS_HOME, "${env:ProgramFiles(x86)}\NSIS", "$env:LOCALAPPDATA\electron-builder\Cache\nsis\nsis-3.0.4.1") | Where-Object { $_ }
$nsis = $places | ForEach-Object { Join-Path $_ 'makensis.exe' } | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $nsis) { throw 'NSIS was not found. Install it from https://nsis.sourceforge.io or set NSIS_HOME.' }
& $nsis /V2 "/DVERSION=$version" "/DSOURCE=$app" "/DOUTPUT=$installer" "$root\packaging\installer.nsi"
if ($LASTEXITCODE -ne 0) { throw 'NSIS failed.' }

$size = (Get-ChildItem $app -Recurse -File | Measure-Object Length -Sum).Sum
'Built {0}: {1:N0} MB, installed {2:N0} MB' -f $installer, ((Get-Item $installer).Length / 1MB), ($size / 1MB)
'SHA-256: ' + (Get-FileHash $installer -Algorithm SHA256).Hash.ToLower()
