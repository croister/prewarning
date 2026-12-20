; Inno Setup script for the PreWarning installer.
; Built by scripts/package_windows.py, which stages the PyInstaller output with
; installed.flag in build\windows\prewarning and passes these defines:
;   AppVersion         the full version, e.g. 2.4.0-dev+abc1234
;   AppVersionNumeric  the numeric version, e.g. 2.4.0
;   StagingDir         the staged application directory
;   OutputDir          where to write the installer
;   ProjectDir         the project directory (for LICENSE and favicon.ico)

#ifndef AppVersion
  #error AppVersion must be defined
#endif
#ifndef AppVersionNumeric
  #error AppVersionNumeric must be defined
#endif
#ifndef StagingDir
  #error StagingDir must be defined
#endif
#ifndef OutputDir
  #error OutputDir must be defined
#endif
#ifndef ProjectDir
  #error ProjectDir must be defined
#endif

#define AppName "PreWarning"
#define AppExeName "prewarning.exe"
#define AppPublisher "Christian Lindblom"
#define AppUrl "https://github.com/croister/prewarning"
; Never change AppGuid: it identifies the installation for upgrades and
; uninstalling. The MSI uses its own UpgradeCode.
#define AppGuid "AF71B1DD-9EB6-45DB-899E-B6FE2115BEEA"
; The per-user data folder name, see utils/app_dirs.py WINDOWS_APP_DIR_NAME.
#define DataDirName "PreWarning"
#define SettingsDir "{userappdata}\" + DataDirName
#define LocalDataDir "{localappdata}\" + DataDirName
; Passed to a silent uninstall to also delete the user data.
#define DeleteUserDataParam "/DELETEUSERDATA"

[Setup]
AppId={{{#AppGuid}}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppUrl}
AppSupportURL={#AppUrl}/issues
AppUpdatesURL={#AppUrl}/releases
VersionInfoVersion={#AppVersionNumeric}
VersionInfoProductVersion={#AppVersionNumeric}
VersionInfoProductTextVersion={#AppVersion}
; Install for the current user without administrator rights by default, and
; offer an installation for all users, which asks for administrator rights.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog commandline
; {autopf} is %LOCALAPPDATA%\Programs for the current user and
; C:\Program Files for all users.
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile={#ProjectDir}\LICENSE
SetupIconFile={#ProjectDir}\favicon.ico
UninstallDisplayIcon={app}\{#AppExeName}
UninstallDisplayName={#AppName}
OutputDir={#OutputDir}
OutputBaseFilename={#AppName}-{#AppVersion}-setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; Close a running PreWarning before files are replaced.
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#StagingDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; Remove the files of the previous version before an upgrade, so files that a
; new version no longer ships do not stay behind.
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExeName}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[Code]
{ Uninstalling keeps the settings, voices and logs of the current user, unless
  the user chooses to delete them, or {#DeleteUserDataParam} is passed to a
  silent uninstall. Only the data of the user who uninstalls can be reached. }

function HasDeleteUserDataParam: Boolean;
var
  I: Integer;
begin
  Result := False;
  for I := 1 to ParamCount do
    if CompareText(ParamStr(I), '{#DeleteUserDataParam}') = 0 then
      Result := True;
end;

procedure DeleteUserData;
begin
  DelTree(ExpandConstant('{#SettingsDir}'), True, True, True);
  DelTree(ExpandConstant('{#LocalDataDir}'), True, True, True);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep <> usPostUninstall then
    Exit;
  if UninstallSilent then
  begin
    if HasDeleteUserDataParam then
      DeleteUserData;
  end
  else if MsgBox('Do you also want to delete your {#AppName} settings, voices and logs?' + #13#10#13#10 +
      ExpandConstant('{#SettingsDir}') + #13#10 +
      ExpandConstant('{#LocalDataDir}') + #13#10#13#10 +
      'Choose No to keep them for a later installation.',
      mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
    DeleteUserData;
end;
