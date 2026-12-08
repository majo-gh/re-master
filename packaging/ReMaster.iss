; Instalátor Re-Master (Inno Setup 6)
#define AppVersion "1.00"

[Setup]
AppId={{8F2C6A41-3B7E-4D19-A6C2-5E0B9D7F1A23}
AppName=Re-Master
AppVersion={#AppVersion}
AppVerName=Re-Master {#AppVersion}
AppPublisher=Martin Jonáš
AppPublisherURL=https://remaster.majo.cz
AppSupportURL=https://remaster.majo.cz
DefaultDirName={autopf}\Re-Master
DefaultGroupName=Re-Master
DisableProgramGroupPage=yes
OutputDir=Output
OutputBaseFilename=ReMaster-Setup-{#AppVersion}
SetupIconFile=remaster.ico
UninstallDisplayIcon={app}\ReMaster.exe
LicenseFile=LICENSE.txt
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

[Languages]
Name: "czech"; MessagesFile: "compiler:Languages\Czech.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\ReMaster\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "..\build\cdrdao\*"; DestDir: "{app}\cdrdao"; Flags: recursesubdirs ignoreversion
Source: "..\notification\*.wav"; DestDir: "{app}\notification"; Flags: ignoreversion
Source: "..\build\source\*"; DestDir: "{app}\source"; Flags: ignoreversion
Source: "ReMaster-source.zip"; DestDir: "{app}\source"; Flags: ignoreversion
Source: "LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Re-Master"; Filename: "{app}\ReMaster.exe"
Name: "{autodesktop}\Re-Master"; Filename: "{app}\ReMaster.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\ReMaster.exe"; Description: "{cm:LaunchProgram,Re-Master}"; Flags: nowait postinstall skipifsilent
