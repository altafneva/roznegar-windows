; Mawaqit installer (Inno Setup 6). Built by the CI:  iscc /DAppVersion=1.6.0 installer\Mawaqit.iss
; - installs for the current user only (no admin prompt) into %LOCALAPPDATA%\Programs\Mawaqit
; - a newer setup installs over the older one in place (same AppId); notes and settings live in %APPDATA%\Mawaqit
;   and are never touched by the installer or the uninstaller
; - closes a running Mawaqit or old Roznegar first, and removes the old Roznegar start-with-Windows entry
;   (the app writes its own entry again on its first start when "Start with Windows" was on)

#ifndef AppVersion
  #define AppVersion "1.6.0"
#endif

[Setup]
AppId={{8C5B0E8E-5A7B-4E0F-9E2B-6D3F1A2C4B71}
AppName=Mawaqit
AppVersion={#AppVersion}
AppVerName=Mawaqit {#AppVersion}
AppPublisher=Mawaqit
VersionInfoVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\Mawaqit
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist-installer
OutputBaseFilename=Mawaqit-Setup-{#AppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\Mawaqit.exe
UninstallDisplayName=Mawaqit
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[InstallDelete]
; the program files of the previous version (never the notes, which are in %APPDATA%)
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\Mawaqit\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Mawaqit"; Filename: "{app}\Mawaqit.exe"
Name: "{autodesktop}\Mawaqit"; Filename: "{app}\Mawaqit.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "Roznegar"; Flags: deletevalue dontcreatekey
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "IranCalendarWidget"; Flags: deletevalue dontcreatekey

[Run]
Filename: "{app}\Mawaqit.exe"; Description: "Start Mawaqit now"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM Mawaqit.exe"; Flags: runhidden; RunOnceId: "StopMawaqit"

[Code]
procedure StopApp(const Exe: String);
var
  Rc: Integer;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM ' + Exe, '', SW_HIDE, ewWaitUntilTerminated, Rc);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  StopApp('Mawaqit.exe');
  StopApp('Roznegar.exe');
  Sleep(800);
  Result := '';
end;
