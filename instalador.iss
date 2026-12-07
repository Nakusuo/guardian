[Setup]
AppName=Guardian
AppVersion=1.2
AppPublisher=Guardian
DefaultDirName={localappdata}\Guardian
DefaultGroupName=Guardian
PrivilegesRequired=lowest
OutputDir=salida
OutputBaseFilename=Instalar_Guardian
SetupIconFile=guardian.ico
UninstallDisplayIcon={app}\Guardian.exe
Compression=lzma2
SolidCompression=yes
DisableProgramGroupPage=yes
CloseApplications=no
RestartApplications=no
WizardStyle=modern

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "escritorio"; Description: "Crear un icono en el escritorio"
Name: "inicio"; Description: "Iniciar Guardian automaticamente al encender la PC"

[Files]
Source: "dist\Guardian.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Guardian"; Filename: "{app}\Guardian.exe"
Name: "{userdesktop}\Guardian"; Filename: "{app}\Guardian.exe"; Tasks: escritorio
Name: "{userstartup}\Guardian"; Filename: "{app}\Guardian.exe"; Parameters: "--auto"; Tasks: inicio

[Run]
Filename: "{app}\Guardian.exe"; Description: "Abrir Guardian ahora"; Flags: nowait postinstall skipifsilent

[Code]
procedure CerrarGuardian();
var
  R: Integer;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM Guardian.exe', '', SW_HIDE, ewWaitUntilTerminated, R);
  Sleep(800);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  CerrarGuardian();
  Result := '';
end;

function InitializeUninstall(): Boolean;
begin
  CerrarGuardian();
  Result := True;
end;


