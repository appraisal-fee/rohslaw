; 말로 쓰는 키보드 PC 설치 프로그램 (Inno Setup 6)
; 이미 설치돼 있으면 '고쳐서 설치 / 지우고 새로 설치 / 모두 지우고 새로 설치' 가운데 고르게 한다.
; 관리자 권한 없이 이 사용자에게만 설치한다 (병원 PC에서 관리자 권한이 없어도 되게).

#define AppName "말로 쓰는 키보드 PC"
#define AppExe "말로쓰는키보드PC.exe"
#ifndef AppVersion
  #define AppVersion "1.1.0"
#endif
#ifndef SrcDir
  #define SrcDir "dist\VoiceTyping"
#endif
#ifndef OutDir
  #define OutDir "."
#endif
#ifndef GuideFile
  #define GuideFile "사용법.txt"
#endif

[Setup]
AppId=MalloKeyboardPC
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=노상엽
DefaultDirName={localappdata}\Programs\MalloKeyboardPC
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
UsePreviousAppDir=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#OutDir}
OutputBaseFilename=말로쓰는키보드PC_설치
Compression=lzma2/fast
SolidCompression=no
LZMANumBlockThreads=4
WizardStyle=modern
UninstallDisplayName={#AppName}
UninstallDisplayIcon={app}\{#AppExe}
AppMutex=MalloKeyboardPC.SingleInstance
CloseApplications=yes
RestartApplications=no

[Languages]
#if FileExists(CompilerPath + "Languages\Korean.isl")
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"
#else
Name: "default"; MessagesFile: "compiler:Default.isl"
#endif

[Tasks]
Name: "desktopicon"; Description: "바탕 화면에 아이콘 만들기"; GroupDescription: "아이콘:"

[Files]
Source: "{#SrcDir}\*"; DestDir: "{app}"; Excludes: "\VoiceTyping.exe,test_wavs"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#SrcDir}\VoiceTyping.exe"; DestDir: "{app}"; DestName: "{#AppExe}"; Flags: ignoreversion
Source: "{#GuideFile}"; DestDir: "{app}"; DestName: "사용법.txt"; Flags: ignoreversion

[Icons]
Name: "{userprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "지금 실행하기"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\models"

[Code]
const
  UKEY = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\';
  RUNKEY = 'Software\Microsoft\Windows\CurrentVersion\Run';
var
  ModePage: TInputOptionWizardPage;
  PrevKind: Integer;            { 0 없음, 1 설치 프로그램으로 깐 것, 2 zip을 풀어 쓰던 것 }
  PrevUninst, PrevLoc, PrevVer, PrevExe: String;

function DataDir(): String;
begin
  Result := ExpandConstant('{userappdata}\MalloKeyboardPC');
end;

procedure FindPrevious();
begin
  PrevKind := 0;
  if RegQueryStringValue(HKCU, UKEY + 'MalloKeyboardPC_is1', 'UninstallString', PrevUninst) then
  begin
    PrevKind := 1;
    RegQueryStringValue(HKCU, UKEY + 'MalloKeyboardPC_is1', 'InstallLocation', PrevLoc);
    RegQueryStringValue(HKCU, UKEY + 'MalloKeyboardPC_is1', 'DisplayVersion', PrevVer);
  end
  else if RegQueryStringValue(HKCU, UKEY + 'MalloKeyboardPC', 'DisplayIcon', PrevExe) then
  begin
    PrevKind := 2;
    RegQueryStringValue(HKCU, UKEY + 'MalloKeyboardPC', 'InstallLocation', PrevLoc);
    RegQueryStringValue(HKCU, UKEY + 'MalloKeyboardPC', 'DisplayVersion', PrevVer);
    if not FileExists(PrevExe) then PrevKind := 0;      { 폴더를 손으로 지운 경우 }
  end;
end;

procedure InitializeWizard();
begin
  FindPrevious();
  if PrevKind = 0 then exit;
  ModePage := CreateInputOptionPage(wpWelcome,
    '이미 설치된 프로그램이 있습니다',
    '어떻게 설치할지 고르세요.',
    '설치된 버전: ' + PrevVer + #13#10 + '위치: ' + PrevLoc + #13#10#13#10 +
    '이번에 설치할 버전: {#AppVersion}',
    True, False);
  ModePage.Add('고쳐서 설치 — 기존 프로그램에 새 버전을 덮어씁니다. 설정·문구·사전은 그대로 둡니다 (권장)');
  ModePage.Add('지우고 새로 설치 — 기존 프로그램을 지운 뒤 새로 설치합니다. 설정·문구·사전은 남겨 둡니다');
  ModePage.Add('모두 지우고 새로 설치 — 설정·문구·사전·내 목소리까지 지운 뒤 처음 상태로 설치합니다');
  ModePage.SelectedValueIndex := StrToIntDef(ExpandConstant('{param:MODE|0}'), 0);   { 관리자 배포용: /MODE=0·1·2 }
end;

function Mode(): Integer;
begin
  if PrevKind = 0 then Result := -1 else Result := ModePage.SelectedValueIndex;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if (PrevKind <> 0) and (CurPageID = ModePage.ID) then
  begin
    if (Mode() = 0) and (PrevLoc <> '') then
      WizardForm.DirEdit.Text := RemoveBackslashUnlessRoot(PrevLoc)
    else
      WizardForm.DirEdit.Text := ExpandConstant('{localappdata}\Programs\MalloKeyboardPC');
    if Mode() = 2 then
      Result := SuppressibleMsgBox('설정·문구·서식·교정 사전·의학용어·내 목소리를 모두 지웁니다. 되돌릴 수 없습니다.' + #13#10 +
                       '남겨 둘 것이 있으면 먼저 프로그램의 설정 › 옮기기 › 설정 내보내기를 하세요.' + #13#10#13#10 +
                       '계속할까요?', mbConfirmation, MB_YESNO, IDYES) = IDYES;
  end;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  { 이미 깔린 것이 있으면 설치 위치는 위에서 고른 방식대로 정한다 }
  Result := (PageID = wpSelectDir) and (PrevKind <> 0);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code, I: Integer;
  Args: String;
begin
  Result := '';
  if Mode() < 1 then
  begin
    { 고쳐서 설치: zip으로 쓰던 것은 예전 '설치된 앱' 항목만 정리한다 (이 설치 프로그램 항목으로 바뀜) }
    if PrevKind = 2 then RegDeleteKeyIncludingSubkeys(HKCU, UKEY + 'MalloKeyboardPC');
    exit;
  end;
  if PrevKind = 1 then
  begin
    Args := '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART';
    if Mode() = 2 then Args := Args + ' /DELDATA';
    Exec(RemoveQuotes(PrevUninst), Args, '', SW_HIDE, ewWaitUntilTerminated, Code);
  end
  else if PrevKind = 2 then
  begin
    Args := '--uninstall --quiet';
    if Mode() = 1 then Args := Args + ' --keep-data';
    Exec(PrevExe, Args, '', SW_HIDE, ewWaitUntilTerminated, Code);
    { 예전 프로그램은 끝난 뒤 뒤에서 파일을 지운다: 잠깐 기다린다 }
    for I := 1 to 60 do
    begin
      if not FileExists(PrevExe) then break;
      Sleep(500);
    end;
  end;
  if Mode() = 2 then DelTree(DataDir(), True, True, True);
end;

function CmdHas(const S: String): Boolean;
var
  I: Integer;
begin
  Result := False;
  for I := 1 to ParamCount do
    if CompareText(ParamStr(I), S) = 0 then Result := True;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
    RegDeleteValue(HKCU, RUNKEY, 'MalloKeyboardPC');      { 윈도우 시작 때 켜기 해제 }
  if CurUninstallStep = usPostUninstall then
  begin
    if UninstallSilent then
    begin
      if CmdHas('/DELDATA') then DelTree(DataDir(), True, True, True);
    end
    else if DirExists(DataDir()) then
    begin
      if MsgBox('설정·문구·서식·교정 사전·의학용어·내 목소리도 지울까요?' + #13#10 +
                '(지우지 않으면 다시 설치할 때 그대로 씁니다)', mbConfirmation, MB_YESNO) = IDYES then
        DelTree(DataDir(), True, True, True);
    end;
  end;
end;
