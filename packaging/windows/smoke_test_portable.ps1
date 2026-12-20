# Unpack the portable Windows zip, start PreWarning from it, and check that it
# keeps running, writes its logs and state next to the application and writes
# nothing to the user's AppData folders.
#
# Usage: smoke_test_portable.ps1 -Zip <path to prewarning-<version>-windows.zip>
# Used by CI on a Windows runner.
param(
    [Parameter(Mandatory)] [string] $Zip
)
$ErrorActionPreference = "Stop"

$RunSeconds = 20
$ExeName = "prewarning.exe"
# Must match utils/app_dirs.py and the PyInstaller layout.
$DataDirName = "PreWarning"
$ResourcesDirName = "_internal"

function Fail([string] $Message) {
    Write-Host "FAIL: $Message"
    exit 1
}

$appDataDirs = @((Join-Path $env:APPDATA $DataDirName), (Join-Path $env:LOCALAPPDATA $DataDirName))
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $appDataDirs

$unpacked = Join-Path $env:RUNNER_TEMP "portable"
Expand-Archive -Path $Zip -DestinationPath $unpacked
$exe = Get-ChildItem -Path $unpacked -Recurse -Filter $ExeName | Select-Object -First 1
if (-not $exe) { Fail "$ExeName not found in $Zip" }
$resources = Join-Path $exe.DirectoryName $ResourcesDirName
$log = Join-Path $resources "logs\prewarning.log"
$dataDir = Join-Path $resources "data"

$stamp = Get-Date
$app = Start-Process -PassThru -FilePath $exe.FullName
Start-Sleep $RunSeconds
if ($app.HasExited) { Fail "PreWarning exited with code $($app.ExitCode) within ${RunSeconds}s" }
Stop-Process -Id $app.Id -Force
$app.WaitForExit()

if (-not (Test-Path $log)) { Fail "$log was not created" }
Get-Content $log -Tail 20
if ((Get-Item $log).LastWriteTime -lt $stamp) { Fail "$log was not written by this run" }
if (-not (Test-Path $dataDir)) { Fail "$dataDir was not created" }
foreach ($dir in $appDataDirs) {
    if (Test-Path $dir) { Fail "the portable copy wrote to $dir" }
}

Write-Host "OK: PreWarning ran for ${RunSeconds}s from the zip and wrote its files next to the application"
