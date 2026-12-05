#define AppName "Twenty Questions"
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#ifndef SourceDir
  #define SourceDir "..\dist\TwentyQuestions"
#endif
#ifndef IconFile
  #define IconFile "..\build\icons\twenty-questions.ico"
#endif

[Setup]
AppId={{8F6B2E1C-5B7A-4C1E-9A43-2D7E6A1B9C10}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Twenty Questions team
DefaultDirName={autopf}\TwentyQuestions
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputBaseFilename=TwentyQuestions-Setup-{#AppVersion}
SetupIconFile={#IconFile}
UninstallDisplayIcon={app}\TwentyQuestions.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\TwentyQuestions.exe"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\TwentyQuestions.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\TwentyQuestions.exe"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
  begin
    if MsgBox('Also remove my data (accounts, saved games, leaderboard and settings)?', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(ExpandConstant('{userappdata}\TwentyQuestions'), True, True, True);
  end;
end;
