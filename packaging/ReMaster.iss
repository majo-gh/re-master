; Instalátor Re-Master (Inno Setup 6)
#define AppVersion "1.15"

[Setup]
AppId={{8F2C6A41-3B7E-4D19-A6C2-5E0B9D7F1A23}
AppName=Re-Master audio
AppVersion={#AppVersion}
AppVerName=Re-Master audio {#AppVersion}
AppPublisher=Martin Jonáš
AppCopyright=Copyright © 2026 Martin Jonáš
AppPublisherURL=https://remaster.majo.cz
AppSupportURL=https://remaster.majo.cz
AppUpdatesURL=https://remaster.majo.cz
DefaultDirName={autopf}\Re-Master
DefaultGroupName=Re-Master audio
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
WizardImageFile=wizard\large.bmp
WizardSmallImageFile=wizard\small_rec.bmp
WizardImageStretch=yes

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
Source: "wizard\small_*.bmp"; Flags: dontcopy

[Icons]
Name: "{autoprograms}\Re-Master audio"; Filename: "{app}\ReMaster.exe"
Name: "{autodesktop}\Re-Master audio"; Filename: "{app}\ReMaster.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\ReMaster.exe"; Description: "{cm:LaunchProgram,Re-Master audio}"; Flags: nowait postinstall skipifsilent

[Code]
{ Odkaz na webové stránky vlevo dole na každé stránce průvodce }
procedure WebLinkClick(Sender: TObject);
var
  Code: Integer;
begin
  ShellExec('open', 'https://remaster.majo.cz', '', '', SW_SHOWNORMAL, ewNoWait, Code);
end;

procedure AddWebLink;
var
  L: TNewStaticText;
begin
  L := TNewStaticText.Create(WizardForm);
  L.Parent := WizardForm;
  L.Caption := 'remaster.majo.cz';
  L.Cursor := crHand;
  L.Font.Style := [fsUnderline];
  L.Font.Color := $75 * 65536 + $9E * 256 + $1D;   { zelená #1D9E75 (BGR) }
  L.OnClick := @WebLinkClick;
  L.Left := ScaleX(16);
  L.Top := WizardForm.CancelButton.Top + (WizardForm.CancelButton.Height - L.Height) div 2;
end;

{ Hlavička průvodce: ikona programu s jedním nápisem podle fáze instalace
  (Recording -> Remastering -> Burning). }
procedure InitializeWizard;
var
  Img: TBitmapImage;
  H: Integer;
begin
  { obrázek na závěrečné stránce: zachovat poměr stran a vystředit svisle }
  Img := WizardForm.WizardBitmapImage2;
  H := Img.Width * 314 div 164;
  if H < Img.Height then
  begin
    Img.Top := Img.Top + (Img.Height - H) div 2;
    Img.Height := H;
  end;
  ExtractTemporaryFile('small_rec.bmp');
  ExtractTemporaryFile('small_rm.bmp');
  ExtractTemporaryFile('small_cd.bmp');
  Img := WizardForm.WizardSmallBitmapImage;
  Img.Stretch := True;
  Img.Width := ScaleX(150);
  Img.Height := ScaleY(55);
  Img.Left := WizardForm.MainPanel.Width - Img.Width - ScaleX(6);
  Img.Top := (WizardForm.MainPanel.Height - Img.Height) div 2;
  WizardForm.PageNameLabel.Width := Img.Left - WizardForm.PageNameLabel.Left - ScaleX(8);
  WizardForm.PageDescriptionLabel.Width := Img.Left - WizardForm.PageDescriptionLabel.Left - ScaleX(8);
  AddWebLink;
end;

procedure CurPageChanged(CurPageID: Integer);
var
  Name: String;
begin
  if (CurPageID = wpSelectTasks) or (CurPageID = wpReady) then
    Name := 'small_rm.bmp'
  else if (CurPageID = wpPreparing) or (CurPageID = wpInstalling) or (CurPageID = wpFinished) then
    Name := 'small_cd.bmp'
  else
    Name := 'small_rec.bmp';
  WizardForm.WizardSmallBitmapImage.Bitmap.LoadFromFile(ExpandConstant('{tmp}\') + Name);
end;
