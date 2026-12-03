# OrthoConsult – prototype (épaule)

Local desktop app for structured orthopaedic consultations, inspired by the 4D shoulder
software. Everything stays on the computer it runs on: one database file, no internet.

**Test mode:** use made-up patients only until the DPO and DSI have agreed. The yellow
banner reminds users of this; it can be switched off in `config.json` (`"test_banner": false`)
once approval is in place.

## Install on Windows (colleagues)

Two downloads on the project's **Releases** page:

1. **The app** (`OrthoConsult-Setup-x.y.z.exe`, ~200 MB): every update is just this file.
2. **The models pack** (`OrthoConsult-Modeles-1.exe` + `.bin` files, ~2.6 GB): voice
   recognition and AI. Install it **once per computer**; keep its files in one folder.

Double-click each `.exe`. No administrator rights needed; everything installs in your user
folder. Updates install over the old version; patients and images (`data` folder) are never
deleted, not even by uninstalling. Without the models pack, the app works fully except voice
(you can still type or paste dictation text).

Hospital PCs may block unknown programs: IT may need to approve OrthoConsult first.

## Building the Windows installer

GitHub builds it automatically: **Actions › Build Windows › Run workflow**, enter a version
number, wait ~30–60 min, then the installer appears under **Releases**.
(Recipe: `.github/workflows/build-windows.yml`, installer: `packaging/installer.iss`.)

## Install for development (Python)

1. Python 3.10 or newer.
2. Install the two packages:
   `pip install -r requirements.txt` (or ask IT to install `PySide6-Essentials` and `openpyxl`).
3. Start:
   - **Windows:** double-click **OrthoConsult.pyw**.
   - **Mac:** open Terminal, type `cd ` (with a space), drag the OrthoConsult folder onto the
     Terminal window, press Enter, then run `python3 OrthoConsult.pyw`.
     (First time: `python3 -m pip install -r requirements.txt`.)
   - **Linux:** `python3 OrthoConsult.pyw`.

On first launch, a `data` folder (database) and `config.json` (settings) are created next
to the app. If that folder isn't writable, the data goes to `OrthoConsult-data` in your
home folder. The status bar shows the database location.

## Security

- **Personal logins.** The first launch creates an administrator account and shows a
  **recovery code** once: write it down and keep it away from the computer. The
  administrator adds colleagues (Session › Utilisateurs) with a temporary password they
  can change (Session › Changer mon mot de passe).
- **Encrypted data.** The database and every image are encrypted (AES-256-GCM). The
  database is decrypted only in memory, never on disk. Each user's password unlocks the
  data key; passwords themselves are never stored.
- **Auto-lock** after 10 minutes without activity (`lock_minutes` in `config.json`), or
  right away with Ctrl+L. Open windows, including a consultation being typed, are hidden
  and restored intact after the password.
- **Forgotten password:** an administrator resets it, or anyone uses the recovery code.
  If every password **and** the recovery code are lost, the data cannot be recovered,
  by design.
- Updating from 0.1.0: the first launch encrypts the existing data, then erases the
  unencrypted copies.
- Not covered: the Excel export is a normal, unencrypted file. Keep it on the hospital
  network.

## Sharing

Each copy of the app has its own database and image folder (`data/`). Copying the folder to a colleague gives them
the app, not your patients. Data moves between people only through the Excel export,
until the app is installed once on a hospital server that everyone opens.

## Use

- **Fichier → Charger des patients fictifs (démo)** adds 10 made-up patients (names
  start with "DEMO") with realistic follow-up, to try the progress charts.
- **Nouveau patient** → **Nouvelle consultation**: the full shoulder exam form (same
  sections as the 4D screens). Clinical tests: **+** positive (red), **−** negative
  (green), nothing = not done. The Constant total and the homo/contralateral ratio are
  calculated automatically. Ctrl+S saves.
- **Interventions** tab: record surgery (date, side, procedure). Follow-up visits then show
  the post-op delay (J+, M+), and surgery appears on the charts.
- **Imagerie** tab: drag JPEG/PNG images in (X-rays, scanner slices, MRI), give them a
  date, side and type, and link them to a consultation. They line up by date with the
  surgeries between them. Click two images and press **Comparer** to see them side by side
  with zoom and movement synchronised (with nothing selected, it compares the oldest and
  the newest). Double-click opens an image full screen; **Inverser** flips black and white.
  Images are copied into `data/images/<patient code>/`, so the originals can be deleted.
- **Évolution** tab: one score over time (Constant, EVA, ASES, SSV, ROM…), with the
  reference value (last value before surgery), the MCID threshold, and a plain-language
  verdict: significant improvement / below MCID / plateau / clear drop.
- **Fichier → Exporter vers Excel** (Ctrl+E): one row per consultation, one column per
  exam item, plus Patients, Interventions, Imagerie (list of images) and a Dictionnaire sheet explaining every column.
  The export is **pseudonymised by default** (codes P0001…, age instead of date of birth).

## Voice dictation

In a consultation, press **🎙 Dicter**, speak, press **Arrêter**. The text appears (you can
correct it, or type/paste instead of speaking), then **Analyser le texte** shows exactly what
was understood: field, value, and where it came from. Untick anything wrong, press **Remplir
le formulaire**; dictated fields stay highlighted in yellow until you press Valider.

Two layers, both 100% on the computer:
- **Rules (always on, no AI):** understands structured dictation instantly: "EVA à 6, Jobe
  douloureux, belly-press négatif, Neer et Hawkins positifs, élévation 120, rotation externe
  30, rotation interne L3, côté sain élévation 170, Hamada 2, diagnostic : …, indication : …".
- **Local AI (optional):** a small model via Ollama or llama.cpp catches free phrasing
  ("le Kim est franchement positif"). If rules and AI disagree, the row is shown in red and
  left unticked; the rules' value is kept.

What "Dicter" says ("rotation externe", "côté sain", "pas de douleur nocturne") is in the
French dictation guide below.

The Windows installer already contains everything below. These steps are only for running
the Python version.

### Setup on Mac (Apple Silicon)
1. `python3 -m pip install -r requirements-voice.txt`
2. Ollama is already installed: in Terminal, `ollama pull qwen2.5:3b`
3. Allow the microphone for Terminal (System Settings › Privacy & Security › Microphone).
4. The first dictation downloads the speech model once (~0.5 GB). After that it works offline.

### Setup on the hospital PC (16 GB RAM, ~5 GB free while hospital software runs)
- Stay small: speech model `small` and a ~3B AI model (about 2 GB). A 7–8B model will not fit
  comfortably in 5 GB and will be very slow.
- IT must install: `faster-whisper`, `sounddevice`, `numpy`, and either the Ollama app or
  `llama-cpp-python`. Check these exist for the hospital's Python version first.
- No internet download on that PC: copy the speech model folder and the `.gguf` AI model file
  onto it, then set their paths in `config.json` (`voice` section:
  `"whisper_model": "<folder>"`, `"llm_backend": "llamacpp"`,
  `"llamacpp_model_path": "<file.gguf>"`).
- Without any of this, dictation still works by typing or pasting text (rules only).

### Dictation guide
Side: "épaule droite / gauche". Opposite side: start the sentence with "côté sain" (applies
to the end of that sentence). Tests: name + "positif/négatif"; "Neer et Hawkins positifs"
works; "pas de …" = negative. Numbers can be said as words ("cent vingt").
Free text: "Diagnostic : …", "Indication : …", "Antécédents : …", "Histoire : …"
(each runs to the end of the sentence).

## MCID values

Set in `config.json`, editable. Defaults (rotator-cuff populations, adapt to your cohort):
Constant 10.4 (Kukkonen 2013), ASES 11.1 (Cvetanovich 2019), EVA 1.4 (Tashjian 2009).
Set a value to `null` to hide its threshold.

## Adding the knee (or another joint)

The form, Excel columns and charts are all generated from `app/schema_shoulder.py`.
A knee module = a new `schema_genou.py` file on the same model, registered in
`app/schemas.py`. (The main window currently opens the shoulder module only.)

## Files

| File | Role |
|---|---|
| `OrthoConsult.pyw` | launcher |
| `app/schema_shoulder.py` | shoulder exam definition (sections, fields, scores, tracked metrics) |
| `app/db.py` | SQLite database (patients, consultations, interventions) |
| `app/dialogs.py` | patient / consultation / intervention / export windows |
| `app/main_window.py` | main window |
| `app/chart.py` | progress chart and plateau/MCID analysis |
| `app/export_xlsx.py` | Excel export |
| `app/imaging.py` | image storage, timeline, viewer, side-by-side comparison |
| `app/dictation_rules.py` | rule-based reading of French dictation |
| `app/voice_engines.py` | local speech-to-text (Whisper) and local AI (Ollama / llama.cpp) |
| `app/dictation_dialog.py` | dictation window |
| `app/demo.py` | made-up patients and made-up X-rays |

## Not included yet

User logins, access log, letter generation (courrier), DxCare integration,
DICOM import,
encryption of the database file. These are needed before real patients and moving to
a hospital server.
