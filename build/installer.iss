#define AppName "ContextVault"
#define AppVersion "1.0.0"
#define AppPublisher "ContextVault"
#define RepoRoot AddBackslash(SourcePath) + ".."
#define BuildOutputDir AddBackslash(SourcePath) + "output"

[Setup]
AppId={{2A943915-2F83-4E0C-9C87-B86283C8D291}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#BuildOutputDir}
OutputBaseFilename=ContextVault-Setup-v1.0.0
SetupIconFile={#SourcePath}\ContextVault.ico
UninstallDisplayIcon={app}\ContextVault.exe
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a Desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked
Name: "startup"; Description: "Run ContextVault automatically at Windows startup"; GroupDescription: "Startup options:"; Flags: unchecked

[Files]
Source: "{#RepoRoot}\dist\ContextVault\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\ContextVault"; Filename: "{app}\ContextVault.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\ContextVault"; Filename: "{app}\ContextVault.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "ContextVault"; ValueData: """{app}\ContextVault.exe"""; Tasks: startup; Flags: uninsdeletevalue

[Run]
Filename: "{app}\ContextVault.exe"; Description: "Launch ContextVault"; Flags: postinstall nowait skipifsilent unchecked