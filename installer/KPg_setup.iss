; K-Pg (Korea – Point georeferencer) 설치 파일 스크립트 (Inno Setup)
;
; 사용법
;   1) PyInstaller를 --onedir 로 빌드해 dist\K-Pg\ 폴더를 만든다
;   2) 저장소의 installer 폴더에 있는 이 파일을 그대로 쓴다 (경로는 저장소 최상위 기준)
;   3) Inno Setup Compiler로 열고 [Build] > [Compile] (또는 Ctrl+F9)
;   4) installer\output\K-Pg_1.3.1_Setup.exe 가 생성됨 → 이 파일 하나만 배포
;
; 버전을 올릴 때는 아래 MyAppVersion 만 바꾸면 된다. (AppId 는 절대 바꾸지 말 것:
; 같은 AppId 여야 새 버전이 기존 설치를 덮어쓰고 제거 목록에도 하나로 남는다)

#define MyAppName      "K-Pg"
#define MyAppFullName  "Korea – Point georeferencer"
#define MyAppVersion   "1.3.1"
#define MyAppPublisher "Taeyoung Jang"
#define MyAppContact   "ptiliids@gmail.com"
#define MyAppExeName   "K-Pg.exe"

[Setup]
; 이 파일은 installer 폴더에 있으므로, 경로 기준을 저장소 최상위로 맞춤
SourceDir=..
AppId={{1FAD95FD-0D7F-4138-A98D-9FA09DE07D2D}
AppName={#MyAppName} ({#MyAppFullName})
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppContact={#MyAppContact}
; 관리자 권한 없이 사용자 계정에 설치 (기본 위치: %LOCALAPPDATA%\Programs\K-Pg)
; 설치 화면에서 '모든 사용자용 설치'를 고르면 Program Files 로 설치됨
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
DefaultDirName={autopf}\{#MyAppName}
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=app.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName} {#MyAppVersion} ({#MyAppFullName})
OutputDir=installer\output
OutputBaseFilename={#MyAppName}_{#MyAppVersion}_Setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
; onedir 빌드 결과 전체. config.json(키가 적힌 개발용 파일)은 실수로라도 넣지 않음
Source: "dist\{#MyAppName}\*"; DestDir: "{app}"; Excludes: "config.json"; \
    Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; \
    Flags: nowait postinstall skipifsilent

; 참고: 최근 기록·즐겨찾기(%APPDATA%\K-Pg\history.json)는 제거해도 남겨 둠
;       → 다시 설치하거나 새 버전으로 바꿔도 기록이 유지됨
