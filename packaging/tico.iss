; Instalador do Tico para Windows (Inno Setup 6).
; Gerado pelo GitHub Actions; para gerar na mão:
;   python scripts/build.py
;   iscc /DAppVersion=0.8.0 packaging\tico.iss

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{7B6E0C2A-5E1B-4C1F-9A7E-71C0A3D5B1E4}
AppName=Tico
AppVersion={#AppVersion}
AppVerName=Tico {#AppVersion}
AppPublisher=Comunidade Tico
AppPublisherURL=https://github.com/JorgeLucas2003/Tico-Amigo-Virtual
AppSupportURL=https://github.com/JorgeLucas2003/Tico-Amigo-Virtual/issues
DefaultDirName={localappdata}\Programs\Tico
DefaultGroupName=Tico
DisableProgramGroupPage=yes
; Instala só para o usuário atual: não pede senha de administrador.
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=TicoSetup-{#AppVersion}
SetupIconFile=..\build\tico.ico
UninstallDisplayIcon={app}\Tico.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
LicenseFile=..\LICENSE

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Atalhos:"
Name: "startup"; Description: "Abrir o Tico quando o Windows iniciar"; GroupDescription: "Atalhos:"; Flags: unchecked

[Files]
Source: "..\dist\Tico\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Tico"; Filename: "{app}\Tico.exe"
Name: "{group}\Desinstalar o Tico"; Filename: "{uninstallexe}"
Name: "{userdesktop}\Tico"; Filename: "{app}\Tico.exe"; Tasks: desktopicon
Name: "{userstartup}\Tico"; Filename: "{app}\Tico.exe"; Tasks: startup

[Run]
Filename: "{app}\Tico.exe"; Description: "Abrir o Tico agora"; Flags: nowait postinstall skipifsilent

[Code]
// A memória e as configurações ficam em %USERPROFILE%\.tico e são mantidas
// ao desinstalar (para o Tico lembrar de você se for reinstalado).
