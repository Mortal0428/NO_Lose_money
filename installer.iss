[Setup]
AppName=No Lose Money
AppVersion=2.1.0
AppPublisher=NoLoseMoney
DefaultDirName={autopf}\NoLoseMoney
DefaultGroupName=No Lose Money
OutputDir=installer_output
OutputBaseFilename=NoLoseMoney_Setup_2.1.0
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=lowest
DisableDirPage=no
AllowNoIcons=yes
SetupIconFile=assets\NoLoseMoney.ico
UninstallDisplayIcon={app}\NoLoseMoney.exe

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加选项:"; Flags: checkedonce

[Files]
Source: "dist\NoLoseMoney\NoLoseMoney.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\NoLoseMoney\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "config.example.json"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\No Lose Money"; Filename: "{app}\NoLoseMoney.exe"
Name: "{group}\卸载 No Lose Money"; Filename: "{uninstallexe}"
Name: "{autodesktop}\No Lose Money"; Filename: "{app}\NoLoseMoney.exe"; Tasks: desktopicon

[Run]
Filename: "{cmd}"; Parameters: "/C taskkill /f /im explorer.exe 2>nul & del /a /q ""%localappdata%\IconCache.db"" 2>nul & start explorer.exe"; Description: "刷新桌面图标缓存"; Flags: runhidden
Filename: "{app}\NoLoseMoney.exe"; Description: "启动 No Lose Money"; Flags: nowait postinstall skipifsilent