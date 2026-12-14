; ============================================================
; Inno Setup 6 安装脚本：PDF通用文字水印去除工具
; 构建：ISCC.exe /DMyVersion=1.0.0 packaging\windows\installer.iss
; 产物：dist\watermark-remover-<版本>-setup.exe
; ============================================================

#ifndef MyVersion
  #define MyVersion "1.0.0"
#endif

#define MyAppName "PDF通用文字水印去除工具"
#define MyAppExeName "watermark-remover.exe"
#define MyAppPublisher "watermark-remover"

[Setup]
AppId={{8B6C9F1E-3F3B-4E8C-9B7A-6D2A61C0E5F1}
AppName={#MyAppName}
AppVersion={#MyVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\watermark-remover
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=..\..\dist
OutputBaseFilename=watermark-remover-{#MyVersion}-setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#MyAppExeName}
; 不随系统启动：不创建任何自启动项

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务:"; Flags: checkedonce

[Files]
Source: "..\..\dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\卸载 {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "启动 {#MyAppName}"; Flags: nowait postinstall skipifsilent
