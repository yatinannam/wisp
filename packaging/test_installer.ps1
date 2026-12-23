# Tests the installer with a stand-in for Wisp, under another name and in its own folders,
# so an installed Wisp, its settings and the mouse are never touched. Takes about 30 seconds.
$ErrorActionPreference = 'Stop'
$name = 'WispInstallerTest'
$app = "$env:LOCALAPPDATA\Programs\$name"
$key = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$name"
$run = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
$link = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\$name.lnk"
$work = Join-Path $env:LOCALAPPDATA 'wisp\build\installer-test'
$places = @($env:NSIS_HOME, "${env:ProgramFiles(x86)}\NSIS", "$env:LOCALAPPDATA\electron-builder\Cache\nsis\nsis-3.0.4.1") | Where-Object { $_ }
$nsis = $places | ForEach-Object { Join-Path $_ 'makensis.exe' } | Where-Object { Test-Path $_ } | Select-Object -First 1

function Assert-That($what, $is) {
    if (-not $is) { throw "FAILED: $what" }
    "ok: $what"
}
function Clear-Test {
    foreach ($folder in $app, "$app.old", "$app.new", $work) { if (Test-Path $folder) { Remove-Item $folder -Recurse -Force -Confirm:$false } }
    if (Test-Path $key) { Remove-Item $key -Recurse -Confirm:$false }
    if (Test-Path $link) { Remove-Item $link -Confirm:$false }
}
function Build-Installer($version) {
    # The stand-in writes down how it was started.
    New-Item -ItemType Directory -Force "$work\$version\_internal" | Out-Null
    Set-Content "$work\$version\_internal\version.txt" $version -Encoding ascii
    Set-Content "$work\app.nsi" @"
SilentInstall silent
RequestExecutionLevel user
OutFile "$work\$version\Wisp.exe"
Section
  FileOpen `$0 "$work\started.txt" w
  FileWrite `$0 `$CMDLINE
  FileClose `$0
SectionEnd
"@ -Encoding ascii
    & $nsis /V1 "$work\app.nsi"
    Set-Content "$work\lesson.nsi" @"
SilentInstall silent
RequestExecutionLevel user
OutFile "$work\$version\wisp-console.exe"
Section
  Sleep 30000
SectionEnd
"@ -Encoding ascii
    & $nsis /V1 "$work\lesson.nsi"
    & $nsis /V1 "/DNAME=$name" "/DVERSION=$version" "/DSOURCE=$work\$version" "/DOUTPUT=$work\setup-$version.exe" "$PSScriptRoot\installer.nsi"
    if ($LASTEXITCODE -ne 0) { throw 'NSIS failed.' }
}
function Install-Version($version, $more) {
    Remove-Item "$work\started.txt" -ErrorAction SilentlyContinue -Confirm:$false
    $done = Start-Process "$work\setup-$version.exe" "/S $more".Trim() -Wait -PassThru
    Start-Sleep -Milliseconds 700  # the stand-in needs a moment to write
    $done.ExitCode
}
function Get-Installed { if (Test-Path "$app\_internal\version.txt") { (Get-Content "$app\_internal\version.txt").Trim() } }
function Get-Started { if (Test-Path "$work\started.txt") { ((Get-Content "$work\started.txt") -replace '^".*?"\s*', '').Trim() -replace '\s+', ' ' } }

try {
    Clear-Test
    Build-Installer '1.0.0'
    Build-Installer '2.0.0'

    Assert-That 'a first install works' ((Install-Version '1.0.0') -eq 0 -and (Get-Installed) -eq '1.0.0')
    Assert-That 'it starts nothing by itself' ($null -eq (Get-Started))
    Assert-That 'Windows knows it' ((Get-ItemProperty $key).DisplayVersion -eq '1.0.0' -and (Test-Path $link))

    $lock = [IO.File]::Open("$app\_internal\version.txt", 'Open', 'Read', 'Read')
    $code = Install-Version '2.0.0' '/RESTART'
    $lock.Close()
    Assert-That 'a file in use stops the update' ($code -eq 2)
    Assert-That 'the old version is still complete' ((Get-Installed) -eq '1.0.0' -and (Test-Path "$app\Wisp.exe"))
    Assert-That 'the old version starts again' ((Get-Started) -eq '--hidden')

    $lesson = Start-Process "$app\wisp-console.exe" -PassThru
    $code = Install-Version '2.0.0' '/RESTART'
    $wasRunning = -not $lesson.HasExited
    Stop-Process $lesson
    Assert-That 'a running lesson stops the update' ($wasRunning -and $code -eq 2 -and (Get-Installed) -eq '1.0.0')
    Assert-That 'and loses no file' ((Test-Path "$app\Uninstall.exe") -and (Test-Path "$app\wisp-console.exe") -and -not (Test-Path "$app.old"))

    Set-Content "$app.new" 'a file where the new version should go'
    $code = Install-Version '2.0.0' '/RESTART=off'
    Remove-Item "$app.new" -Confirm:$false
    Assert-That 'a failure while unpacking stops the update' ($code -ne 0)
    Assert-That 'the old version is still complete after that' ((Get-Installed) -eq '1.0.0' -and (Test-Path "$app\Uninstall.exe"))
    Assert-That 'the old version starts again and stays off' ((Get-Started) -eq '--hidden --off')

    Assert-That 'an update works' ((Install-Version '2.0.0' '/RESTART=off') -eq 0 -and (Get-Installed) -eq '2.0.0')
    Assert-That 'the new version starts and stays off' ((Get-Started) -eq '--hidden --updated --off')
    Assert-That 'nothing is left behind' (-not (Test-Path "$app.old") -and -not (Test-Path "$app.new"))

    New-ItemProperty $run $name -Value 'test' -Force | Out-Null
    Start-Process "$app\Uninstall.exe" '/S' -Wait
    for ($i = 0; $i -lt 40 -and ((Test-Path $key) -or (Test-Path $app)); $i++) { Start-Sleep -Milliseconds 250 }  # it goes on as a copy
    Assert-That 'uninstalling removes everything' (-not (Test-Path $app) -and -not (Test-Path $key) -and -not (Test-Path $link))
    Assert-That 'it no longer starts with Windows' ($null -eq (Get-ItemProperty $run).$name)
} finally {
    Remove-ItemProperty $run $name -ErrorAction SilentlyContinue
    Clear-Test
}
