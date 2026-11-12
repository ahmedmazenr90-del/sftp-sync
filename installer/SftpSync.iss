#define AppVersion "0.3.11"
#define RepoRoot SourcePath + ".."
#define Payload RepoRoot + "\build\installer-payload"
[Setup]
AppId={{C22B7A5B-69B7-4C2C-8B72-3C994A7EA5D1}
AppName=SFTP Sync
AppVersion={#AppVersion}
AppPublisher=SFTP Sync
AppPublisherURL=https://github.com/ahmedmazenr90-del/sftp-sync
DefaultDirName={autopf}\SftpSync
DefaultGroupName=SFTP Sync
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; Windows Server 2012 R2 (NT 6.3) minimum; native runtime testing remains required.
MinVersion=6.3
WizardStyle=modern
OutputDir={#RepoRoot}\release
OutputBaseFilename=Setup
Compression=lzma2
SolidCompression=yes
SetupLogging=yes
UninstallDisplayIcon={app}\SftpSync.exe
CloseApplications=yes
RestartApplications=no
DisableWelcomePage=no
[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; Flags: checkedonce
[Files]
Source: "{#Payload}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Payload}\support\Service.ps1"; Flags: dontcopy
Source: "{#Payload}\support\Service.cmd"; Flags: dontcopy
[Icons]
Name: "{group}\SFTP Sync"; Filename: "{app}\SftpSync.exe"; Parameters: "--ui"; WorkingDir: "{app}"
Name: "{autodesktop}\SFTP Sync"; Filename: "{app}\SftpSync.exe"; Parameters: "--ui"; WorkingDir: "{app}"; Tasks: desktopicon
Name: "{group}\Uninstall SFTP Sync"; Filename: "{uninstallexe}"
[Run]
Filename: "{app}\SftpSync.exe"; Parameters: "--ui"; Description: "Open SFTP Sync to configure and test a connection"; Flags: nowait postinstall skipifsilent runascurrentuser
[Code]
var
  InstallationCompleted: Boolean;
function LegacyServer: Boolean;
begin
  Result := GetWindowsVersion < $0A000000;
end;

function RunServiceHook(const Operation: String): Boolean;
var
  ResultCode: Integer;
  ScriptPath: String;
  Args: String;
  Executable: String;
begin
  if LegacyServer then begin
    if (Operation = 'Prepare') or (Operation = 'Resume') then
      ScriptPath := ExpandConstant('{tmp}\Service.cmd')
    else
      ScriptPath := ExpandConstant('{app}\support\Service.cmd');
    Executable := ExpandConstant('{sys}\cmd.exe');
    Args := '/D /C ""' + ScriptPath + '" "' + Operation +
      '" "' + ExpandConstant('{app}') + '" "' +
      ExpandConstant('{tmp}\SftpSync-service-state.txt') + '""';
  end else begin
    if (Operation = 'Prepare') or (Operation = 'Resume') then
      ScriptPath := ExpandConstant('{tmp}\Service.ps1')
    else
      ScriptPath := ExpandConstant('{app}\support\Service.ps1');
    Executable := ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe');
    Args := '-NoProfile -ExecutionPolicy Bypass -File "' + ScriptPath + '" -Operation ' + Operation +
      ' -InstallDir "' + ExpandConstant('{app}') + '" -StateFile "' +
      ExpandConstant('{tmp}\SftpSync-service-state.txt') + '"';
  end;
  Result := Exec(Executable, Args, '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Result := Result and (ResultCode = 0);
end;
function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  { Fresh installs have no worker to stop. Do not invoke the PowerShell
    pre-install hook: older Windows versions may reject the hook itself,
    which previously produced a misleading "Cannot stop" error. }
  if not RegKeyExists(HKLM, 'SYSTEM\CurrentControlSet\Services\SftpSync') then
    Exit;
  if LegacyServer then
    ExtractTemporaryFile('Service.cmd')
  else
    ExtractTemporaryFile('Service.ps1');
  if not RunServiceHook('Prepare') then
    Result := 'Cannot prepare the existing SFTP Sync service. Check %TEMP%\SftpSync-install-error.log and rerun setup.';
end;
procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then begin
    if not RunServiceHook('Configure') then
      RaiseException('SFTP Sync could not configure or start its service. Review %TEMP%\SftpSync-install-error.log and rerun Setup.exe to repair.');
    if not RunServiceHook('Verify') then
      RaiseException('Installed application verification failed. Review the setup log and rerun Setup.exe.');
    InstallationCompleted := True;
  end;
end;
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then begin
    if not RunServiceHook('Remove') then
      RaiseException('Cannot stop/remove SFTP Sync service. Installation files have been retained.');
  end;
end;

procedure DeinitializeSetup;
var
  PreviousState: AnsiString;
begin
  if not InstallationCompleted then begin
    if LoadStringFromFile(ExpandConstant('{tmp}\SftpSync-service-state.txt'), PreviousState) then begin
      if Pos('Running', String(PreviousState)) > 0 then
        RunServiceHook('Resume');
    end;
  end;
end;
