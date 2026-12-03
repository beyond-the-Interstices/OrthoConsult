; Installateur Windows d'OrthoConsult (Inno Setup).
; Installation dans le dossier de l'utilisateur : pas besoin de droits administrateur.
; Le fichier est découpé en morceaux < 2 Go (limite GitHub) : setup.exe + .bin.
; Garder tous les fichiers dans le même dossier avant de lancer l'installation.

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
Compression=lzma2/fast
SolidCompression=no
DiskSpanning=yes
DiskSliceSize=1900000000
SlicesPerDisk=1
WizardStyle=modern
ShowLanguageDialog=no

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "Créer une icône sur le bureau"; GroupDescription: "Raccourcis :"

[Files]
; data\ et config.json ne sont JAMAIS livrés : une mise à jour ne peut pas écraser les patients.
Source: "..\dist\OrthoConsult\*"; DestDir: "{app}"; Excludes: "\data,\data\*,\config.json"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\OrthoConsult"; Filename: "{app}\OrthoConsult.exe"
Name: "{userdesktop}\OrthoConsult"; Filename: "{app}\OrthoConsult.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\OrthoConsult.exe"; Description: "Lancer OrthoConsult"; Flags: nowait postinstall skipifsilent

; Les données (dossier data : patients, images) ne sont jamais supprimées,
; ni par une mise à jour, ni par la désinstallation.
