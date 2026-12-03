; Installateur Windows d'OrthoConsult (Inno Setup).
; Installation dans le dossier de l'utilisateur : pas besoin de droits administrateur.
; Application seule (~200 Mo). Les modèles voix + IA (~2,6 Go) sont dans un pack à part
; (models.iss), installé une seule fois : les mises à jour restent légères.

#define AppVersion GetEnv("APP_VERSION")
#if AppVersion == ""
  #define AppVersion "0.1.0"
#endif

[Setup]
AppId={{6F2B7C1E-4E0B-4E7B-9C61-0A7D3B2F9A11}
AppName=OrthoConsult
AppVersion={#AppVersion}
AppPublisher=OrthoConsult
DefaultDirName={localappdata}\Programs\OrthoConsult
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
OutputDir=..\Output
OutputBaseFilename=OrthoConsult-Setup-{#AppVersion}
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\OrthoConsult.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ShowLanguageDialog=no

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "Créer une icône sur le bureau"; GroupDescription: "Raccourcis :"

[Files]
; data\ et config.json ne sont JAMAIS livrés : une mise à jour ne peut pas écraser les patients.
Source: "..\dist\OrthoConsult\*"; DestDir: "{app}"; Excludes: "\data,\data\*,\config.json,\models,\models\*"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\OrthoConsult"; Filename: "{app}\OrthoConsult.exe"
Name: "{userdesktop}\OrthoConsult"; Filename: "{app}\OrthoConsult.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\OrthoConsult.exe"; Description: "Lancer OrthoConsult"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; À la désinstallation, on retire aussi les modèles (installés par le pack à part).
Type: filesandordirs; Name: "{app}\models"

; Les données (dossier data : patients, images) ne sont jamais supprimées,
; ni par une mise à jour, ni par la désinstallation.
