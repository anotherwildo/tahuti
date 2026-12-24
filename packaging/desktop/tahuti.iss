; The Windows installer (Inno Setup).
;   iscc /DVersion=0.3.0 packaging\desktop\tahuti.iss
; expects dist\Tahuti (from PyInstaller)

[Setup]
AppId={{E57B1A94-3D62-4C8F-A0B7-18F2D9C4603E}
AppName=Tahuti
AppVersion={#Version}
AppVerName=Tahuti {#Version}
AppPublisher=William Maitland
AppPublisherURL=https://williammaitland.net/apps.html#tahuti
AppSupportURL=https://github.com/anotherwildo/tahuti/issues
SourceDir=..\..
OutputDir=dist
OutputBaseFilename=Tahuti-{#Version}-Windows-Setup
DefaultDirName={autopf}\Tahuti
DefaultGroupName=Tahuti
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\Tahuti.exe
SetupIconFile=build\tahuti.ico
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
MinVersion=10.0.17763
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "Add a desktop shortcut"; Flags: unchecked

[InstallDelete]
; an update replaces the app's own files, so none are left over from the old version
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "dist\Tahuti\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Tahuti"; Filename: "{app}\Tahuti.exe"
Name: "{autodesktop}\Tahuti"; Filename: "{app}\Tahuti.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Tahuti.exe"; Description: "Open Tahuti"; Flags: nowait postinstall skipifsilent
