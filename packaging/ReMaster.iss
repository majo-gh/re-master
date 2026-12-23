; Instalátor Re-Master (Inno Setup 6)
; SPDX-License-Identifier: GPL-3.0-or-later
#define AppVersion "2.08"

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
ShowLanguageDialog=auto
DirExistsWarning=no

[Languages]
Name: "czech"; MessagesFile: "compiler:Languages\Czech.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
czech.InstalledTitle=Nainstalovaná verze
czech.InstalledDesc=V počítači je už nainstalovaný Re-Master audio %1.
czech.InstalledText=Vyberte, co chcete udělat, a pokračujte tlačítkem dole.
czech.OptUpdate=Aktualizovat na verzi %1 (nastavení a seznamy skladeb zůstanou zachované)
czech.OptUninstall=Odinstalovat současnou verzi z počítače
czech.OptDowngrade=Nainstalovat starší verzi %1 místo novější %2
czech.NewerWarn=Nainstalovaná verze %1 je novější než tato verze %2. Starší verze nemusí znát všechna nastavení novější verze.
czech.NewerConfirm=Rozumím, chci opravdu nainstalovat starší verzi
czech.BtnUninstall=&Odinstalovat
czech.BtnClose=&Zavřít
czech.Uninstalling=Odinstalovávám Re-Master audio %1…
czech.Uninstalled=Re-Master audio %1 byl z počítače odinstalován. Průvodce zavřete tlačítkem Zavřít.
czech.UninstallFailed=Odinstalování se nepodařilo dokončit. Zkuste to prosím znovu.
czech.RunningTitle=Program je spuštěný
czech.RunningDesc=Před instalací je potřeba Re-Master audio zavřít.
czech.RunningText=Re-Master audio je právě spuštěný. Zavřete ho prosím. Pokud je skrytý v oznamovací oblasti vedle hodin, klikněte na jeho ikonu pravým tlačítkem a zvolte Ukončit.%n%nPotom pokračujte tlačítkem Další.
czech.StillRunning=Re-Master audio pořád běží. Zavřete ho a klikněte znovu.
czech.UpdateCaption=Aktualizace Re-Master audio
czech.UpdateTitle=Aktualizace na verzi %1
czech.UpdateDesc=Počkejte prosím, program se potom sám spustí.
czech.CancelAsk=&Opravdu ukončit?
english.InstalledTitle=Installed version
english.InstalledDesc=Re-Master audio %1 is already installed on this computer.
english.InstalledText=Choose what you want to do and continue with the button below.
english.OptUpdate=Update to version %1 (settings and track lists are kept)
english.OptUninstall=Uninstall the current version from the computer
english.OptDowngrade=Install the older version %1 instead of the newer %2
english.NewerWarn=The installed version %1 is newer than this version %2. An older version may not know all settings of the newer one.
english.NewerConfirm=I understand, I really want to install the older version
english.BtnUninstall=&Uninstall
english.BtnClose=&Close
english.Uninstalling=Uninstalling Re-Master audio %1…
english.Uninstalled=Re-Master audio %1 has been removed from the computer. Close the wizard with the Close button.
english.UninstallFailed=Uninstalling could not be finished. Please try again.
english.RunningTitle=The program is running
english.RunningDesc=Re-Master audio has to be closed before installing.
english.RunningText=Re-Master audio is currently running. Please close it. If it is hidden in the notification area next to the clock, right-click its icon and choose Quit.%n%nThen continue with the Next button.
english.StillRunning=Re-Master audio is still running. Close it and click again.
english.UpdateCaption=Re-Master audio update
english.UpdateTitle=Updating to version %1
english.UpdateDesc=Please wait, the program will start by itself.
english.CancelAsk=&Really quit?

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
; obrázky průvodce musí být první – jinak se kvůli nim při otevření rozbalí celý archiv (asi 10 s čekání)
Source: "wizard\small_*.bmp"; Flags: dontcopy
Source: "..\dist\ReMaster\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "..\build\cdrdao\*"; DestDir: "{app}\cdrdao"; Flags: recursesubdirs ignoreversion
Source: "..\notification\*.wav"; DestDir: "{app}\notification"; Flags: ignoreversion
; zdrojové kódy se neinstalují, jsou na GitHubu – instaluje se jen soubor s odkazy na ně
Source: "..\build\source\SOURCES.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion

[InstallDelete]
; složka se zdrojovými kódy ze starších verzí
Type: filesandordirs; Name: "{app}\source"

[Icons]
Name: "{autoprograms}\Re-Master audio"; Filename: "{app}\ReMaster.exe"
Name: "{autodesktop}\Re-Master audio"; Filename: "{app}\ReMaster.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\ReMaster.exe"; Description: "{cm:LaunchProgram,Re-Master audio}"; Flags: nowait postinstall skipifsilent
; aktualizace spuštěná z programu: nová verze se sama spustí, bez oprávnění správce
Filename: "{app}\ReMaster.exe"; Flags: nowait runasoriginaluser skipifnotsilent; Check: IsUpdate

[Code]
{ Všechno se odehrává v okně průvodce, bez samostatných dialogových oken:
  - běžící program: vlastní krok „Program je spuštěný“ (a upozornění na kroku Připraveno),
  - nainstalovaná verze: krok s volbou Aktualizovat / Odinstalovat; u novější nainstalované
    verze upozornění a zaškrtávací políčko, bez kterého instalace nepokračuje,
  - odinstalování proběhne tiše a výsledek se ukáže na stejném kroku,
  - Storno se potvrzuje druhým kliknutím na stejné tlačítko,
  - aktualizace spuštěná z programu (/SILENT /UPDATE=1, viz core/updates.py) ukáže jen průběh. }
const
  UninstKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{8F2C6A41-3B7E-4D19-A6C2-5E0B9D7F1A23}_is1';

var
  ExistPage: TInputOptionWizardPage;
  RunPage: TWizardPage;
  RunNote, ExistNote, ReadyNote: TNewStaticText;
  NewerBox: TNewCheckBox;
  InstalledVer, UninstCmd: String;
  BtnWidth, NextGap, BackGap: Integer;
  ForceClose, Downgrade, Uninstalled, CancelArmed, AppClosed, Installed: Boolean;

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
  { aktualizace: zavření programu už se ověřilo, dotaz trvá až několik sekund a okno zatím není vidět }
  if AppClosed then
    Exit;
  try
    Locator := CreateOleObject('WbemScripting.SWbemLocator');
    Service := Locator.ConnectServer('.', 'root\CIMV2');
    Procs := Service.ExecQuery('SELECT ProcessId FROM Win32_Process WHERE Name = ''ReMaster.exe''');
    Result := Procs.Count > 0;
  except
    Result := False;
  end;
end;

{ číslo verze „2.05“ -> 2005 (pro porovnání) }
function VerNum(V: String): Integer;
var
  P: Integer;
begin
  P := Pos('.', V);
  if P = 0 then
    Result := StrToIntDef(V, 0) * 1000
  else
    Result := StrToIntDef(Copy(V, 1, P - 1), 0) * 1000 + StrToIntDef(Copy(V, P + 1, 3), 0);
end;

{ aktualizace spuštěná přímo z programu }
function IsUpdate(): Boolean;
begin
  Result := WizardSilent and (ExpandConstant('{param:UPDATE|0}') = '1');
end;

{ Souborem vedle instalátoru dá programu vědět, že má oprávnění a program se může zavřít,
  a počká na to (nejvýš minutu). }
function WaitForApp(): Boolean;
var
  I: Integer;
begin
  SaveStringToFile(ExpandConstant('{srcexe}') + '.started', '1', False);
  I := 0;
  Result := not AppIsRunning();
  while (not Result) and (I < 120) do
  begin
    Sleep(500);
    I := I + 1;
    Result := not AppIsRunning();
  end;
end;

function InitializeSetup(): Boolean;
begin
  Result := True;
  if IsUpdate and IsAdmin then
  begin
    AppClosed := WaitForApp();
    if not AppClosed then
    begin
      Result := False;
      Exit;
    end;
  end;
  if not InstalledValue('UninstallString', UninstCmd) then
    UninstCmd := '';
  if not InstalledValue('DisplayVersion', InstalledVer) then
    InstalledVer := '?';
  Downgrade := (UninstCmd <> '') and (VerNum(InstalledVer) > VerNum('{#AppVersion}'));
end;

function NoteLabel(Parent: TWinControl; Top, Width: Integer): TNewStaticText;
begin
  Result := TNewStaticText.Create(WizardForm);
  Result.Parent := Parent;
  Result.Left := 0;
  Result.Top := Top;
  Result.AutoSize := False;
  Result.WordWrap := True;
  Result.Width := Width;
  Result.Height := ScaleY(48);
end;

function Max(A, B: Integer): Integer;
begin
  if A > B then
    Result := A
  else
    Result := B;
end;

{ Tlačítka dole široká podle svého textu. Pravý okraj Storna zůstává na místě, ostatní se posunou doleva. }
procedure FitButtons;
var
  Right: Integer;
begin
  if BtnWidth = 0 then
  begin
    { původní rozměry od Inno Setup: šířka a mezery mezi tlačítky }
    BtnWidth := WizardForm.CancelButton.Width;
    NextGap := WizardForm.CancelButton.Left - WizardForm.NextButton.Left - WizardForm.NextButton.Width;
    BackGap := WizardForm.NextButton.Left - WizardForm.BackButton.Left - WizardForm.BackButton.Width;
  end;
  Right := WizardForm.CancelButton.Left + WizardForm.CancelButton.Width;
  WizardForm.CancelButton.Width := Max(BtnWidth, WizardForm.CalculateButtonWidth([WizardForm.CancelButton.Caption]));
  WizardForm.CancelButton.Left := Right - WizardForm.CancelButton.Width;
  Right := WizardForm.CancelButton.Left - NextGap;
  WizardForm.NextButton.Width := Max(BtnWidth, WizardForm.CalculateButtonWidth([WizardForm.NextButton.Caption]));
  WizardForm.NextButton.Left := Right - WizardForm.NextButton.Width;
  Right := WizardForm.NextButton.Left - BackGap;
  WizardForm.BackButton.Width := Max(BtnWidth, WizardForm.CalculateButtonWidth([WizardForm.BackButton.Caption]));
  WizardForm.BackButton.Left := Right - WizardForm.BackButton.Width;
end;

{ tlačítko dole podle volby: Další / Odinstalovat; u starší verze jen se zaškrtnutým potvrzením }
procedure UpdateExistButton;
begin
  if Uninstalled then
  begin
    WizardForm.NextButton.Caption := CustomMessage('BtnClose');
    WizardForm.NextButton.Enabled := True;
    FitButtons;
    Exit;
  end;
  if ExistPage.SelectedValueIndex = 1 then
    WizardForm.NextButton.Caption := CustomMessage('BtnUninstall')
  else
    WizardForm.NextButton.Caption := SetupMessage(msgButtonNext);
  WizardForm.NextButton.Enabled := (ExistPage.SelectedValueIndex = 1) or (not Downgrade) or NewerBox.Checked;
  NewerBox.Enabled := ExistPage.SelectedValueIndex = 0;
  FitButtons;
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
  if Downgrade then
    ExistPage.Add(FmtMessage(CustomMessage('OptDowngrade'), ['{#AppVersion}', InstalledVer]))
  else
    ExistPage.Add(FmtMessage(CustomMessage('OptUpdate'), ['{#AppVersion}']));
  ExistPage.Add(CustomMessage('OptUninstall'));
  ExistPage.SelectedValueIndex := 0;
  ExistPage.CheckListBox.OnClickCheck := @ExistChoiceClick;
  ExistPage.CheckListBox.Height := ScaleY(52);
  ExistNote := NoteLabel(ExistPage.Surface, ExistPage.CheckListBox.Top + ExistPage.CheckListBox.Height + ScaleY(12),
                         ExistPage.SurfaceWidth);
  NewerBox := TNewCheckBox.Create(WizardForm);
  NewerBox.Parent := ExistPage.Surface;
  NewerBox.Left := 0;
  NewerBox.Top := ExistNote.Top + ExistNote.Height + ScaleY(4);
  NewerBox.Width := ExistPage.SurfaceWidth;
  NewerBox.Height := ScaleY(20);
  NewerBox.Caption := CustomMessage('NewerConfirm');
  NewerBox.OnClick := @ExistChoiceClick;
  NewerBox.Visible := Downgrade;
  if Downgrade then
  begin
    ExistNote.Caption := FmtMessage(CustomMessage('NewerWarn'), [InstalledVer, '{#AppVersion}']);
    ExistNote.Font.Color := $27 * 65536 + $9F * 256 + $EF;     { oranžová #EF9F27 (BGR) }
  end;
end;

procedure CreateRunPage;
var
  L: TNewStaticText;
begin
  RunPage := CreateCustomPage(wpWelcome, CustomMessage('RunningTitle'), CustomMessage('RunningDesc'));
  L := NoteLabel(RunPage.Surface, 0, RunPage.SurfaceWidth);
  L.Height := ScaleY(90);
  L.Caption := CustomMessage('RunningText');
  RunNote := NoteLabel(RunPage.Surface, L.Top + L.Height + ScaleY(8), RunPage.SurfaceWidth);
  RunNote.Font.Color := $32 * 65536 + $32 * 256 + $D0;        { červená (BGR) }
  { upozornění na kroku Připraveno – pod přehledem instalace }
  WizardForm.ReadyMemo.Height := WizardForm.ReadyMemo.Height - ScaleY(40);
  ReadyNote := NoteLabel(WizardForm.ReadyPage, WizardForm.ReadyMemo.Top + WizardForm.ReadyMemo.Height + ScaleY(6),
                         WizardForm.ReadyMemo.Width);
  ReadyNote.Left := WizardForm.ReadyMemo.Left;
  ReadyNote.Height := ScaleY(32);
  ReadyNote.Font.Color := RunNote.Font.Color;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := False;
  if PageID = ExistPage.ID then
    Result := UninstCmd = ''
  else if PageID = RunPage.ID then
    Result := not AppIsRunning();
end;

procedure DoUninstall;
var
  Code: Integer;
begin
  WizardForm.NextButton.Enabled := False;
  WizardForm.BackButton.Enabled := False;
  WizardForm.CancelButton.Enabled := False;
  ExistNote.Font.Color := WizardForm.PageNameLabel.Font.Color;
  ExistNote.Caption := FmtMessage(CustomMessage('Uninstalling'), [InstalledVer]);
  NewerBox.Visible := False;
  WizardForm.Repaint;
  Exec(RemoveQuotes(UninstCmd), '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART', '', SW_HIDE,
       ewWaitUntilTerminated, Code);
  { odinstalační program se kopíruje do dočasné složky a skončí dřív než samotné odinstalování }
  Code := 0;
  while InstalledValue('UninstallString', UninstCmd) and (Code < 60) do
  begin
    Sleep(500);
    Code := Code + 1;
  end;
  WizardForm.CancelButton.Enabled := True;
  WizardForm.BackButton.Enabled := True;
  if InstalledValue('UninstallString', UninstCmd) then
  begin
    ExistNote.Caption := CustomMessage('UninstallFailed');
    ExistNote.Font.Color := $32 * 65536 + $32 * 256 + $D0;
    UpdateExistButton;
    Exit;
  end;
  Uninstalled := True;
  ExistPage.CheckListBox.Enabled := False;
  WizardForm.BackButton.Enabled := False;
  ExistNote.Caption := FmtMessage(CustomMessage('Uninstalled'), [InstalledVer]);
  UpdateExistButton;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if CurPageID = RunPage.ID then
  begin
    Result := not AppIsRunning();
    if Result then
      RunNote.Caption := ''
    else
      RunNote.Caption := CustomMessage('StillRunning');
  end;
  { těsně před instalací znovu – program mohl být mezitím spuštěn }
  if CurPageID = wpReady then
  begin
    Result := not AppIsRunning();
    if Result then
      ReadyNote.Caption := ''
    else
      ReadyNote.Caption := CustomMessage('StillRunning');
  end;
  if CurPageID = ExistPage.ID then
  begin
    if Uninstalled then
    begin
      ForceClose := True;
      WizardForm.Close;
      Result := False;
    end
    else if ExistPage.SelectedValueIndex = 1 then
    begin
      DoUninstall;
      Result := False;
    end;
  end;
end;

{ Storno: první kliknutí se zeptá přímo na tlačítku, druhé instalaci ukončí }
procedure CancelButtonClick(CurPageID: Integer; var Cancel, Confirm: Boolean);
begin
  Confirm := False;
  { přerušená aktualizace by nechala program jen napůl přepsaný }
  if IsUpdate then
  begin
    Cancel := False;
    Exit;
  end;
  if ForceClose or CancelArmed then
    Exit;
  CancelArmed := True;
  Cancel := False;
  WizardForm.CancelButton.Caption := CustomMessage('CancelAsk');
  FitButtons;
end;

procedure ResetCancel;
begin
  if not CancelArmed then
    Exit;
  CancelArmed := False;
  WizardForm.CancelButton.Caption := SetupMessage(msgButtonCancel);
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
  CreateExistPage;      { krok Program je spuštěný se vloží před něj }
  CreateRunPage;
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
  ResetCancel;
  if CurPageID = ExistPage.ID then
    UpdateExistButton;
  FitButtons;
  if IsUpdate then
  begin
    WizardForm.Caption := CustomMessage('UpdateCaption');
    WizardForm.PageNameLabel.Caption := FmtMessage(CustomMessage('UpdateTitle'), ['{#AppVersion}']);
    WizardForm.PageDescriptionLabel.Caption := CustomMessage('UpdateDesc');
    WizardForm.CancelButton.Visible := False;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
    Installed := True;
end;

{ aktualizace se nedokončila: znovu spustit program, který se kvůli ní zavřel }
procedure DeinitializeSetup();
var
  Dir: String;
  Code: Integer;
begin
  if AppClosed and (not Installed) and InstalledValue('InstallLocation', Dir) then
    if FileExists(AddBackslash(Dir) + 'ReMaster.exe') then
      ExecAsOriginalUser(AddBackslash(Dir) + 'ReMaster.exe', '', '', SW_SHOWNORMAL, ewNoWait, Code);
end;
