; Instalátor Re-Master (Inno Setup 6)
#define AppVersion "2.05"

[Setup]
AppId={{8F2C6A41-3B7E-4D19-A6C2-5E0B9D7F1A23}
AppName=Re-Master audio
AppVersion={#AppVersion}
AppVerName=Re-Master audio {#AppVersion}
AppPublisher=Martin Jonáš
AppCopyright=Copyright © 2026 Martin Jonáš
AppPublisherURL=https://remasteraudio.com
AppSupportURL=https://remasteraudio.com
AppUpdatesURL=https://remasteraudio.com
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

[CustomMessages]
czech.InstalledTitle=Nainstalovaná verze
czech.InstalledDesc=V počítači je už nainstalovaný Re-Master audio %1.
czech.InstalledText=Vyberte, co chcete udělat, a pokračujte tlačítkem dole.
czech.OptUpdate=Aktualizovat na verzi %1 (nastavení a seznamy skladeb zůstanou zachované)
czech.OptUninstall=Odinstalovat současnou verzi z počítače
czech.BtnUninstall=&Odinstalovat
czech.AppRunning=Re-Master audio je právě spuštěný.%n%nPřed pokračováním ho prosím zavřete. Pokud je skrytý v oznamovací oblasti vedle hodin, klikněte na jeho ikonu pravým tlačítkem a zvolte Ukončit.%n%nPotom klikněte na Opakovat.
english.InstalledTitle=Installed version
english.InstalledDesc=Re-Master audio %1 is already installed on this computer.
english.InstalledText=Choose what you want to do and continue with the button below.
english.OptUpdate=Update to version %1 (settings and track lists are kept)
english.OptUninstall=Uninstall the current version from the computer
english.BtnUninstall=&Uninstall
english.AppRunning=Re-Master audio is currently running.%n%nPlease close it before continuing. If it is hidden in the notification area next to the clock, right-click its icon and choose Quit.%n%nThen click Retry.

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
{ Nainstalovaná verze: vlastní krok průvodce (s ikonou v záhlaví jako ostatní kroky)
  s volbou Aktualizovat / Odinstalovat. Bez nainstalované verze se krok přeskočí. }
const
  UninstKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{8F2C6A41-3B7E-4D19-A6C2-5E0B9D7F1A23}_is1';

var
  ExistPage: TInputOptionWizardPage;
  InstalledVer, UninstCmd: String;
  ForceClose: Boolean;

function InstalledValue(const Name: String; var Value: String): Boolean;
begin
  Result := RegQueryStringValue(HKLM, UninstKey, Name, Value) or
            RegQueryStringValue(HKCU, UninstKey, Name, Value);
end;

{ běží Re-Master (i starší verze bez mutexu)? – dotaz přes WMI na proces ReMaster.exe }
function AppIsRunning(): Boolean;
var
  Locator, Service, Procs: Variant;
begin
  Result := False;
  try
    Locator := CreateOleObject('WbemScripting.SWbemLocator');
    Service := Locator.ConnectServer('.', 'root\CIMV2');
    Procs := Service.ExecQuery('SELECT ProcessId FROM Win32_Process WHERE Name = ''ReMaster.exe''');
    Result := Procs.Count > 0;
  except
    Result := False;
  end;
end;

{ dokud program běží, upozorňovat; Zrušit = instalaci ukončit }
function AppClosed(): Boolean;
begin
  Result := True;
  while AppIsRunning() do
  begin
    if SuppressibleMsgBox(CustomMessage('AppRunning'), mbError, MB_RETRYCANCEL, IDCANCEL) = IDCANCEL then
    begin
      Result := False;
      Exit;
    end;
  end;
end;

function InitializeSetup(): Boolean;
begin
  Result := AppClosed();
  if not Result then
    Exit;
  if not InstalledValue('UninstallString', UninstCmd) then
    UninstCmd := '';
  if not InstalledValue('DisplayVersion', InstalledVer) then
    InstalledVer := '?';
end;

{ tlačítko dole podle volby: Další / Odinstalovat }
procedure UpdateExistButton;
begin
  if ExistPage.SelectedValueIndex = 1 then
    WizardForm.NextButton.Caption := CustomMessage('BtnUninstall')
  else
    WizardForm.NextButton.Caption := SetupMessage(msgButtonNext);
end;

procedure ExistChoiceClick(Sender: TObject);
begin
  UpdateExistButton;
end;

procedure CreateExistPage;
begin
  ExistPage := CreateInputOptionPage(wpWelcome, CustomMessage('InstalledTitle'),
    FmtMessage(CustomMessage('InstalledDesc'), [InstalledVer]),
    CustomMessage('InstalledText'), True, False);
  ExistPage.Add(FmtMessage(CustomMessage('OptUpdate'), ['{#AppVersion}']));
  ExistPage.Add(CustomMessage('OptUninstall'));
  ExistPage.SelectedValueIndex := 0;
  ExistPage.CheckListBox.OnClickCheck := @ExistChoiceClick;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := (PageID = ExistPage.ID) and (UninstCmd = '');
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Code: Integer;
begin
  Result := True;
  { těsně před instalací znovu – program mohl být mezitím spuštěn }
  if CurPageID = wpReady then
  begin
    Result := AppClosed();
    if not Result then
    begin
      ForceClose := True;
      WizardForm.Close;
      Exit;
    end;
  end;
  if (CurPageID = ExistPage.ID) and (ExistPage.SelectedValueIndex = 1) then
  begin
    { odinstalovat současnou verzi a průvodce zavřít }
    Exec(RemoveQuotes(UninstCmd), '', '', SW_SHOW, ewWaitUntilTerminated, Code);
    ForceClose := True;
    WizardForm.Close;
    Result := False;
  end;
end;

procedure CancelButtonClick(CurPageID: Integer; var Cancel, Confirm: Boolean);
begin
  if ForceClose then
    Confirm := False;      { po odinstalování se průvodce zavře bez dotazu }
end;

{ Odkaz na webové stránky vlevo dole na každé stránce průvodce }
procedure WebLinkClick(Sender: TObject);
var
  Code: Integer;
begin
  ShellExec('open', 'https://remasteraudio.com', '', '', SW_SHOWNORMAL, ewNoWait, Code);
end;

procedure AddWebLink;
var
  L: TNewStaticText;
begin
  L := TNewStaticText.Create(WizardForm);
  L.Parent := WizardForm;
  L.Caption := 'remasteraudio.com';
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
  CreateExistPage;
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
  if CurPageID = ExistPage.ID then
    UpdateExistButton;
end;
