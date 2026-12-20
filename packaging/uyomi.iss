; Uyomi's installer (Inno Setup 6): from the dist\app\Uyomi folder built by PyInstaller.
;
;     ISCC.exe /DAppVersion=1.2.0 packaging\uyomi.iss      (packaging\build.ps1 does it)
;
; Installs for the current user only (no administrator rights) in %LOCALAPPDATA%\Programs\Uyomi;
; Start menu shortcut carrying Uyomi's notification identity; desktop shortcut and start with Windows
; optional. Uninstalling removes Uyomi's Yomitan bridge but keeps the settings (AppData\Roaming\Uyomi) and
; the imported dictionaries (AppData\Local\Uyomi).

#ifndef AppVersion
  #define AppVersion "1.2.0"
#endif
#define Root ".."

[Setup]
AppId={{6F1C2B7E-4E0A-4B8E-9C35-2D7A1E9B5C10}
AppName=Uyomi
AppVersion={#AppVersion}
AppVerName=Uyomi {#AppVersion}
AppPublisher=JosiolaMenace
AppPublisherURL=https://github.com/JosiolaMenace/Uyomi
AppSupportURL=https://github.com/JosiolaMenace/Uyomi/issues
AppUpdatesURL=https://github.com/JosiolaMenace/Uyomi/releases
AppCopyright=Copyright (C) 2026 JosiolaMenace, GPL-3.0-or-later
DefaultDirName={autopf}\Uyomi
DefaultGroupName=Uyomi
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#Root}\dist
OutputBaseFilename=Uyomi-{#AppVersion}-setup
SetupIconFile={#Root}\assets\uyomi.ico
UninstallDisplayIcon={app}\Uyomi.exe
UninstallDisplayName=Uyomi
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[CustomMessages]
en.AutoStart=Start Uyomi when signing in to Windows
fr.AutoStart=Lancer Uyomi à l'ouverture de session Windows
en.Launch=Start Uyomi now
fr.Launch=Lancer Uyomi maintenant

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "autostart"; Description: "{cm:AutoStart}"

[Files]
Source: "{#Root}\dist\app\Uyomi\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Root}\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "{#Root}\THIRD_PARTY.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
; same path and identity as the shortcut Uyomi writes itself (notifications in its name)
Name: "{userprograms}\Uyomi"; Filename: "{app}\Uyomi.exe"; WorkingDir: "{app}"; AppUserModelID: "Uyomi"
Name: "{userdesktop}\Uyomi"; Filename: "{app}\Uyomi.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Registry]
; same value as the "Start Uyomi when signing in" option of the settings
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Uyomi"; \
  ValueData: """{app}\Uyomi.exe"""; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\Uyomi.exe"; Description: "{cm:Launch}"; Flags: nowait postinstall skipifsilent

[InstallDelete]
; the app's former name (Ukiyomi, until 1.1): an update keeps its folder but not its programs and shortcuts
Type: files; Name: "{app}\Ukiyomi.exe"
Type: files; Name: "{app}\ukiyomi-bridge.exe"
Type: files; Name: "{userprograms}\Ukiyomi.lnk"
Type: files; Name: "{userdesktop}\Ukiyomi.lnk"

[UninstallRun]
Filename: "{app}\uyomi-bridge.exe"; Parameters: "--uninstall"; Flags: runhidden waituntilterminated; \
  RunOnceId: "RemoveYomitanBridge"

[UninstallDelete]
Type: files; Name: "{userprograms}\Uyomi.lnk"

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  { start with Windows enabled later from Uyomi's settings: removed too }
  if CurUninstallStep = usUninstall then
    RegDeleteValue(HKEY_CURRENT_USER, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Uyomi');
end;
