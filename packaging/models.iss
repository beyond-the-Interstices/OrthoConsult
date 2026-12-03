; Pack « Modèles » d'OrthoConsult : reconnaissance vocale + IA (~2,6 Go).
; À installer UNE fois par ordinateur, avant ou après l'application.
; Découpé en morceaux < 2 Go (limite GitHub) : garder .exe et .bin dans le même dossier.

#define ModelsVersion GetEnv("MODELS_VERSION")
#if ModelsVersion == ""
  #define ModelsVersion "1"
#endif

[Setup]
AppId={{9B1E4F27-2C3D-4A8E-B5F6-71C2D0E4A3B9}
AppName=OrthoConsult – Modèles (voix et IA)
AppVersion={#ModelsVersion}
DefaultDirName={localappdata}\Programs\OrthoConsult
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
Uninstallable=no
CreateUninstallRegKey=no
OutputDir=..\Output
OutputBaseFilename=OrthoConsult-Modeles-{#ModelsVersion}
SetupIconFile=icon.ico
Compression=lzma2/fast
SolidCompression=no
DiskSpanning=yes
DiskSliceSize=1900000000
SlicesPerDisk=1
WizardStyle=modern
ShowLanguageDialog=no

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[Files]
Source: "..\dist\OrthoConsult\models\*"; DestDir: "{app}\models"; Flags: ignoreversion recursesubdirs createallsubdirs
