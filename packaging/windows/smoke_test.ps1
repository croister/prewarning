# Install PreWarning with the Inno Setup installer, start it, check that it
# keeps running and writes its files to the user's AppData folders, then
# uninstall it, first keeping and then deleting the user data.
#
# Usage: smoke_test.ps1 -Installer <path to setup.exe> [-AllUsers]
# Used by CI on a Windows runner.
param(
    [Parameter(Mandatory)] [string] $Installer,
    [switch] $AllUsers
)
$ErrorActionPreference = "Stop"

$RunSeconds = 20
# Must match AppGuid and the names in prewarning.iss.
$AppGuid = "AF71B1DD-9EB6-45DB-899E-B6FE2115BEEA"
$UninstallKeyName = "{$AppGuid}_is1"
$ExeName = "prewarning.exe"
$UninstallerName = "unins000.exe"
$DeleteUserDataParam = "/DELETEUSERDATA"
$SilentParams = @("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART")
# The first installation runs in Swedish and must set the application language.
$InstallerLanguage = "swedish"
$ExpectedAppLanguage = "sv"
# Must match utils/app_dirs.py.
$DataDirName = "PreWarning"
$InstalledMarker = "_internal\installed.flag"

$Settings = Join-Path $env:APPDATA $DataDirName
$LocalData = Join-Path $env:LOCALAPPDATA $DataDirName
$SettingsFile = Join-Path $Settings "prewarning.ini"
$LoggingConfigFile = Join-Path $Settings "logging.yaml"
$SoundFile = Join-Path $LocalData "sounds\ding.mp3"
$LogFile = Join-Path $LocalData "logs\prewarning.log"

function Fail([string] $Message) {
    Write-Host "FAIL: $Message"
    exit 1
}

function Install-PreWarning([string[]] $Extra = @()) {
    $scope = if ($AllUsers) { "/ALLUSERS" } else { "/CURRENTUSER" }
    $log = Join-Path $env:RUNNER_TEMP "setup.log"
    $p = Start-Process -Wait -PassThru -FilePath $Installer `
        -ArgumentList ($SilentParams + @($scope, "/LOG=`"$log`"") + $Extra)
    if ($p.ExitCode -ne 0) {
        Get-Content $log -Tail 40
        Fail "the installer exited with code $($p.ExitCode)"
    }
}

function Get-InstallDir {
    $root = if ($AllUsers) { "HKLM" } else { "HKCU" }
    $key = "${root}:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$UninstallKeyName"
    if (-not (Test-Path $key)) { Fail "the uninstall entry $key was not created" }
    return (Get-ItemProperty $key).InstallLocation.TrimEnd("\")
}

function Uninstall-PreWarning([string] $InstallDir, [string[]] $Extra = @()) {
    $p = Start-Process -Wait -PassThru -FilePath (Join-Path $InstallDir $UninstallerName) `
        -ArgumentList ($SilentParams + $Extra)
    if ($p.ExitCode -ne 0) { Fail "the uninstaller exited with code $($p.ExitCode)" }
    # The uninstaller finishes in a copy of itself; wait for the folder to go.
    for ($i = 0; $i -lt 30 -and (Test-Path $InstallDir); $i++) { Start-Sleep 1 }
    if (Test-Path $InstallDir) { Fail "$InstallDir was not removed" }
}

Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $Settings, $LocalData

Write-Host "--- install in $InstallerLanguage"
Install-PreWarning @("/LANG=$InstallerLanguage")
$languageLine = Select-String -Path $SettingsFile -Pattern '^\s*language\s*=\s*(\S+)'
if (-not $languageLine) { Fail "the installer did not write the language to $SettingsFile" }
$language = $languageLine.Matches[0].Groups[1].Value
if ($language -ne $ExpectedAppLanguage) { Fail "the language is $language, expected $ExpectedAppLanguage" }
Write-Host "The installer set the application language to $language"
$installDir = Get-InstallDir
$expectedParent = if ($AllUsers) { $env:ProgramFiles } else { Join-Path $env:LOCALAPPDATA "Programs" }
if (-not $installDir.StartsWith($expectedParent, [StringComparison]::OrdinalIgnoreCase)) {
    Fail "installed in $installDir, expected below $expectedParent"
}
$exe = Join-Path $installDir $ExeName
if (-not (Test-Path (Join-Path $installDir $InstalledMarker))) {
    Fail "installed.flag is missing"
}
Write-Host "Installed in $installDir"

Write-Host "--- start"
$stamp = Get-Date
$app = Start-Process -PassThru -FilePath $exe
Start-Sleep $RunSeconds
if ($app.HasExited) { Fail "PreWarning exited with code $($app.ExitCode) within ${RunSeconds}s" }
Stop-Process -Id $app.Id -Force
$app.WaitForExit()

foreach ($path in @($SettingsFile, $LoggingConfigFile, $SoundFile, $LogFile)) {
    if (-not (Test-Path $path)) { Fail "$path was not created" }
}
Get-Content $LogFile -Tail 20
$written = Get-ChildItem -Recurse -File $installDir | Where-Object { $_.LastWriteTime -gt $stamp }
if ($written) { Fail "files were written inside ${installDir}: $($written.FullName -join ', ')" }

Write-Host "--- upgrade in place, in English"
Install-PreWarning @("/LANG=english")
if ((Get-InstallDir) -ne $installDir) { Fail "the upgrade installed in a different folder" }
if (-not (Select-String -Quiet -Path $SettingsFile -Pattern "^\s*language\s*=\s*$ExpectedAppLanguage\s*$")) {
    Fail "the upgrade changed the language in $SettingsFile"
}

Write-Host "--- uninstall, keeping the user data"
Uninstall-PreWarning $installDir
if (-not (Test-Path $SettingsFile)) { Fail "the settings were deleted" }
if (-not (Test-Path $SoundFile)) { Fail "the voices were deleted" }

Write-Host "--- reinstall, uninstall with $DeleteUserDataParam"
Install-PreWarning
Uninstall-PreWarning (Get-InstallDir) @($DeleteUserDataParam)
if ((Test-Path $Settings) -or (Test-Path $LocalData)) { Fail "the user data was not deleted" }

Write-Host "OK: PreWarning installed, ran for ${RunSeconds}s, wrote its files to AppData, upgraded and uninstalled"
