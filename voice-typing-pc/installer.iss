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
#ifndef BaseBuild
  #define BaseBuild "0"
#endif
; UpdateOnly: 이미 설치된 PC에 바뀐 조각만 덮어쓰는 작은 업데이트 전용 설치 파일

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
#ifdef UpdateOnly
OutputBaseFilename=말로쓰는키보드PC_업데이트
#else
OutputBaseFilename=말로쓰는키보드PC_설치
#endif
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

#ifdef UpdateOnly
[Files]
Source: "{#SrcDir}\need_packs.txt"; Flags: dontcopy
Source: "{#SrcDir}\need_files.txt"; Flags: dontcopy
Source: "{#SrcDir}\*"; DestDir: "{app}"; Excludes: "\need_packs.txt,\need_files.txt"; Flags: ignoreversion recursesubdirs createallsubdirs
#else
[Tasks]
Name: "desktopicon"; Description: "바탕 화면에 아이콘 만들기"; GroupDescription: "아이콘:"

[Files]
Source: "{#SrcDir}\*"; DestDir: "{app}"; Excludes: "\VoiceTyping.exe,test_wavs,\models\fw-turbo"; Flags: ignoreversion recursesubdirs createallsubdirs
; 큰 위스퍼 모델: 가벼운 판이 깔린 PC에 '고쳐서 설치'하면 넣지 않는다 (업데이트만)
Source: "{#SrcDir}\models\fw-turbo\*"; DestDir: "{app}\models\fw-turbo"; Flags: ignoreversion recursesubdirs createallsubdirs skipifsourcedoesntexist; Check: WantBigModel
Source: "{#SrcDir}\VoiceTyping.exe"; DestDir: "{app}"; DestName: "{#AppExe}"; Flags: ignoreversion
Source: "{#GuideFile}"; DestDir: "{app}"; DestName: "사용법.txt"; Flags: ignoreversion

[Icons]
Name: "{userprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon
#endif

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

function IsLightPrev(): Boolean;
{ 이미 깔린 것이 가벼운 판(큰 위스퍼 모델 없음)인가 }
begin
  Result := (PrevKind <> 0) and (PrevLoc <> '') and DirExists(AddBackslash(PrevLoc) + 'models') and
            not DirExists(AddBackslash(PrevLoc) + 'models\fw-turbo');
end;

function BuildOf(const V: String): Integer;
{ '1.1.94' → 94 (모르면 0) }
var
  S: String;
  P: Integer;
begin
  S := V;
  P := Pos('.', S); if P > 0 then Delete(S, 1, P);
  P := Pos('.', S); if P > 0 then Delete(S, 1, P);
  Result := StrToIntDef(S, 0);
end;

function FilesOk(): Boolean;
{ packs.json이 없는 PC(예전 가벼운 판·zip으로 쓰던 것): 업데이트 파일에 담지 않은 부분이 이 PC에 이미 최신인지 파일마다 견준다 }
var
  Lines: TArrayOfString;
  I, P: Integer;
  F, H: String;
begin
  Result := False;
  ExtractTemporaryFile('need_files.txt');
  if not LoadStringsFromFile(ExpandConstant('{tmp}\need_files.txt'), Lines) then exit;
  for I := 0 to GetArrayLength(Lines) - 1 do
  begin
    P := Pos('|', Lines[I]);
    if P = 0 then continue;
    F := AddBackslash(PrevLoc) + Copy(Lines[I], 1, P - 1);
    H := Copy(Lines[I], P + 1, Length(Lines[I]));
    if Length(F) > 250 then continue;          { 아주 긴 경로는 건너뛴다 }
    if not FileExists(F) then exit;
    if CompareText(GetSHA256OfFile(F), H) <> 0 then exit;
  end;
  Result := True;
end;

function PacksOk(): Boolean;
{ 업데이트 전용: 담지 않은 조각이 이 PC에 이미 최신으로 있는지 (packs.json과 need_packs.txt 비교) }
var
  Need: TArrayOfString;
  Have: AnsiString;
  I, P: Integer;
  K, H: String;
begin
  Result := False;
  if not LoadStringFromFile(AddBackslash(PrevLoc) + 'packs.json', Have) then
  begin
    Result := (BuildOf(PrevVer) >= StrToIntDef('{#BaseBuild}', 999999)) or FilesOk();
    exit;
  end;
  ExtractTemporaryFile('need_packs.txt');
  if not LoadStringsFromFile(ExpandConstant('{tmp}\need_packs.txt'), Need) then exit;
  for I := 0 to GetArrayLength(Need) - 1 do
  begin
    P := Pos('=', Need[I]);
    if P = 0 then continue;
    K := Copy(Need[I], 1, P - 1);
    H := Copy(Need[I], P + 1, Length(Need[I]));
    if Pos('"' + K + '": "' + H + '"', String(Have)) = 0 then exit;
  end;
  Result := True;
end;

function InitializeSetup(): Boolean;
var
  Prev, This: Integer;
begin
  Result := True;
  FindPrevious();
  Prev := BuildOf(PrevVer);
  This := BuildOf('{#AppVersion}');
#ifdef UpdateOnly
  if PrevKind = 0 then
  begin
    SuppressibleMsgBox('설치된 말로 쓰는 키보드 PC가 없습니다.' + #13#10 +
                       '이 파일은 이미 설치된 PC용 업데이트입니다. 전체 설치 파일(voice-typing-pc-setup)로 먼저 설치하세요.',
                       mbInformation, MB_OK, IDOK);
    Result := False;
    exit;
  end;
  if (Prev >= This) and (Prev > 0) then
  begin
    SuppressibleMsgBox('이미 같거나 더 새 버전(' + PrevVer + ')이 설치되어 있습니다. 업데이트할 것이 없습니다.',
                       mbInformation, MB_OK, IDOK);
    Result := False;
    exit;
  end;
  if not PacksOk() then
  begin
    SuppressibleMsgBox('설치된 버전(' + PrevVer + ')이 오래되어 이 작은 업데이트 파일로는 바꿀 수 없습니다.' + #13#10#13#10 +
                       '· 프로그램 알림 영역 메뉴 › ''새 버전 설치''를 쓰면 필요한 부분만 받아 바뀝니다.' + #13#10 +
                       '· 또는 전체 설치 파일로 ''고쳐서 설치''를 하세요 (설정은 그대로).',
                       mbInformation, MB_OK, IDOK);
    Result := False;
    exit;
  end;
#else
  if Prev > This then
  begin
    SuppressibleMsgBox('이미 더 새 버전(' + PrevVer + ')이 설치되어 있습니다.' + #13#10 +
                       '이 설치 파일(' + '{#AppVersion}' + ')은 옛 버전이라 설치하지 않습니다.' + #13#10 +
                       '옛 버전으로 되돌리려면 먼저 프로그램을 지운 뒤 설치하세요.', mbInformation, MB_OK, IDOK);
    Result := False;
    exit;
  end;
#endif
end;

function LightNote(): String;
begin
  if IsLightPrev() then
    Result := ' (가벼운 판 — 고쳐서 설치하면 프로그램만 새 버전으로 바뀌고 큰 모델은 넣지 않습니다)'
  else
    Result := '';
end;

procedure InitializeWizard();
begin
#ifdef UpdateOnly
  exit;
#endif
  if PrevKind = 0 then exit;
  ModePage := CreateInputOptionPage(wpWelcome,
    '이미 설치된 프로그램이 있습니다',
    '어떻게 설치할지 고르세요.',
    '설치된 버전: ' + PrevVer + LightNote() + #13#10 + '위치: ' + PrevLoc + #13#10#13#10 +
    '이번에 설치할 버전: {#AppVersion}',
    True, False);
  ModePage.Add('고쳐서 설치 — 기존 프로그램에 새 버전을 덮어씁니다. 설정·문구·사전은 그대로 둡니다 (권장)');
  ModePage.Add('지우고 새로 설치 — 기존 프로그램을 지운 뒤 새로 설치합니다. 설정·문구·사전은 남겨 둡니다');
  ModePage.Add('모두 지우고 새로 설치 — 설정·문구·사전·내 목소리까지 지운 뒤 처음 상태로 설치합니다');
  ModePage.SelectedValueIndex := StrToIntDef(ExpandConstant('{param:MODE|0}'), 0);   { 관리자 배포용: /MODE=0·1·2 }
end;

function Mode(): Integer; forward;

function WantBigModel(): Boolean;
begin
  { 가벼운 판에 고쳐서 설치(업데이트) → 큰 모델은 넣지 않는다. 지우고 새로 설치하면 전체를 넣는다 }
  Result := not (IsLightPrev() and (Mode() = 0));
end;

function Mode(): Integer;
begin
#ifdef UpdateOnly
  Result := -1;
  exit;
#endif
  if PrevKind = 0 then Result := -1 else Result := ModePage.SelectedValueIndex;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
#ifdef UpdateOnly
  exit;
#endif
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

procedure CurPageChanged(CurPageID: Integer);
begin
#ifdef UpdateOnly
  { 업데이트 전용: 늘 지금 설치된 자리에 덮어쓴다 }
  if (CurPageID = wpReady) and (PrevLoc <> '') then
    WizardForm.DirEdit.Text := RemoveBackslashUnlessRoot(PrevLoc);
#endif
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
