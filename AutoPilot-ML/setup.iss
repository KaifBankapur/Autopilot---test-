[Setup]
AppName=AutoPilot-ML
AppVersion=1.0
AppPublisher=AutoPilot Team
DefaultDirName={autopf}\AutoPilot-ML
DefaultGroupName=AutoPilot-ML
OutputDir=.
OutputBaseFilename=AutoPilot-ML-Setup
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=lowest
DisableProgramGroupPage=yes

[Files]
Source: "*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: ".git\*,venv\*,node_modules\*,__pycache__\*,*.iss,*.exe"

[Icons]
Name: "{autoprograms}\AutoPilot-ML"; Filename: "{app}\start_autopilot.bat"; WorkingDir: "{app}"
Name: "{autodesktop}\AutoPilot-ML"; Filename: "{app}\start_autopilot.bat"; WorkingDir: "{app}"

[Run]
Filename: "{app}\setup.bat"; Description: "Run Initial Setup (Install Dependencies & Models)"; Flags: postinstall shellexec
