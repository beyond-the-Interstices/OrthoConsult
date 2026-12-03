"""Moteurs locaux : reconnaissance vocale (Whisper) et IA de compréhension (Ollama / llama.cpp).

Tout tourne sur l'ordinateur. Aucun son ni texte n'est envoyé sur internet, à condition
d'utiliser Ollama en local (http://localhost) ou un fichier de modèle llama.cpp.
Chaque moteur est facultatif : sans lui, l'app fonctionne avec les règles seules.
"""
import json
import re
import urllib.error
import urllib.request

from .dictation_rules import Finding

# vocabulaire donné à Whisper pour mieux reconnaître les termes d'orthopédie
# Exemple de dictée donné à Whisper : il imite ce style (chiffres en nombres, « côté sain »,
# « douloureux »…), ce qui réduit les erreurs. Pas de liste de sigles : elle faisait écrire
# « ASES » à la place de « à six ».
WHISPER_PROMPT = ("Épaule droite. EVA à 6, douleurs nocturnes. Jobe douloureux, belly-press "
                  "négatif, lift-off négatif. Neer et Hawkins positifs, Yocum négatif. "
                  "Élévation antérieure 120, rotation externe 30, rotation interne L3. "
                  "Côté sain : élévation 170, rotation externe 60. Appréhension négative. "
                  "Hamada 2, acromion type 2. Diagnostic : rupture du sus-épineux. "
                  "Indication : réparation de coiffe.")


# ------------------------------------------------------------------ index des champs
def field_index(schema):
    idx = {}
    for s in schema.SECTIONS:
        if s.get("type") == "table":
            for r in s["rows"]:
                for ck, cl in s["columns"]:
                    idx[f"{r['key']}_{ck}"] = {**r, "key": f"{r['key']}_{ck}",
                                              "label": f"{r['label']} – {cl}",
                                              "section": s["title"]}
        else:
            for f in s["fields"]:
                idx[f["key"]] = {**f, "section": s["title"]}
    return idx


def validate(meta, value):
    """Retourne la valeur nettoyée, ou None si elle n'est pas acceptable pour ce champ."""
    t = meta["type"]
    if value is None or value == "":
        return None
    if t == "tri":
        v = str(value).strip().lower()
        return "+" if v in ("+", "positif", "positive", "pos", "true", "oui") else \
               "-" if v in ("-", "−", "negatif", "négatif", "negative", "négative", "neg",
                            "false", "non") else None
    if t == "check":
        if isinstance(value, bool):
            return value
        return {"oui": True, "true": True, "non": False, "false": False}.get(
            str(value).lower())
    if t in ("int", "float"):
        try:
            v = float(str(value).replace(",", "."))
        except ValueError:
            return None
        if t == "int":
            if v != int(v):
                return None
            v = int(v)
        lo, hi = meta.get("min"), meta.get("max")
        if (lo is not None and v < lo) or (hi is not None and v > hi):
            return None
        return v
    if t == "choice":
        for o in meta["options"]:
            if str(value).strip().lower() == o.lower():
                return o
        return None
    if t in ("text", "longtext"):
        return str(value).strip() or None
    return None


# ------------------------------------------------------------------ reconnaissance vocale
class Speech:
    """Enregistrement micro (sounddevice) + transcription (faster-whisper)."""
    _model = None

    def __init__(self, cfg):
        v = cfg.get("voice", {})
        from .config import MODELS_DIR
        bundled = MODELS_DIR / "whisper-small"
        self.model_name = v.get("whisper_model") or (str(bundled) if bundled.exists()
                                                     else "small")
        self.frames, self.stream, self.rate = [], None, 16000

    @staticmethod
    def check():
        import sys
        from .config import MODELS_DIR
        if getattr(sys, "frozen", False) and not (MODELS_DIR / "whisper-small").exists():
            return False, ("Pack « Modèles » non installé : installez-le une fois (page "
                           "Releases du projet). En attendant, tapez ou collez le texte.")
        try:
            import faster_whisper  # noqa: F401
        except Exception:  # noqa: BLE001
            return False, ("Reconnaissance vocale non installée (paquet faster-whisper). "
                           "Vous pouvez taper ou coller le texte, ou utiliser la dictée "
                           "du système.")
        try:
            import sounddevice as sd
            if not any(d["max_input_channels"] > 0 for d in sd.query_devices()):
                return False, "Aucun micro détecté."
        except Exception:  # noqa: BLE001
            return False, ("Micro inaccessible. Sur Mac : Réglages Système › Confidentialité "
                           "et sécurité › Microphone, autorisez le Terminal.")
        return True, "Micro prêt."

    def start(self):
        import sounddevice as sd
        self.frames = []
        self.stream = sd.InputStream(samplerate=self.rate, channels=1, dtype="float32",
                                     callback=lambda d, *_: self.frames.append(d.copy()))
        self.stream.start()

    def stop(self):
        import numpy as np
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None
        return np.concatenate(self.frames)[:, 0] if self.frames else None

    def transcribe(self, audio):
        from faster_whisper import WhisperModel
        if Speech._model is None or Speech._model[0] != self.model_name:
            Speech._model = (self.model_name,
                             WhisperModel(self.model_name, device="cpu", compute_type="int8"))
        segs, _ = Speech._model[1].transcribe(audio, language="fr", beam_size=5,
                                              initial_prompt=WHISPER_PROMPT,
                                              vad_filter=True)
        return " ".join(s.text.strip() for s in segs).strip()


# ------------------------------------------------------------------ IA locale
SYSTEM_PROMPT = """Tu aides un chirurgien orthopédiste à remplir un formulaire d'examen d'épaule.
Tu reçois une dictée. Pour CHAQUE information réellement dite, renvoie un élément avec :
- key : la clé du champ (liste ci-dessous),
- value : la valeur,
- quote : les mots EXACTS de la dictée qui la justifient (copiés tels quels).
Règles absolues :
- Si ce n'est pas dit explicitement, ne le mets pas. Une liste vide est une bonne réponse.
- Tests cliniques : "+" si positif/présent/douloureux, "-" si négatif/absent/normal.
- Amplitudes du côté examiné : clés "_hom" ; côté sain/autre côté : clés "_con".
- side : "Droit" ou "Gauche" seulement si c'est dit, sinon "".
/no_think

Champs :
"""


def field_list(idx):
    lines = []
    for k, m in idx.items():
        if m["type"] == "date":
            continue
        extra = f" = {'/'.join(m['options'])}" if m["type"] == "choice" else ""
        t = {"tri": "+/-", "check": "oui/non", "int": "nombre", "float": "nombre",
             "text": "texte", "longtext": "texte"}.get(m["type"], m["type"])
        lines.append(f"{k} | {m['label']} | {t}{extra}")
    return "\n".join(lines)


def json_schema(idx):
    keys = [k for k, m in idx.items() if m["type"] != "date"]
    return {"type": "object", "properties": {
        "side": {"type": "string", "enum": ["Droit", "Gauche", ""]},
        "items": {"type": "array", "items": {
            "type": "object",
            "properties": {"key": {"type": "string", "enum": keys},
                           "value": {"type": ["string", "number", "boolean"]},
                           "quote": {"type": "string"}},
            "required": ["key", "value", "quote"]}}},
        "required": ["side", "items"]}


# ---- garde-fou : une valeur de l'IA n'est gardée que si la dictée la contient vraiment
EXTRA_WORDS = {
    "eva": ["eva", "sur 10", "mal", "douleur"], "dl_nocturne": ["nuit", "nocturne"],
    "dl_repos": ["repos"], "eaa": ["elev", "leve", "monte", "antepulsion", "eaa"],
    "eap": ["elev", "passive", "eap"], "re1": ["rotation externe", "re1", "re 1"],
    "re2": ["abduction", "re2", "re 2"], "ri1": ["dos", "rotation interne", "ri1", "fesse",
                                                 "sacrum"],
    "ri2": ["abduction", "ri2", "ri 2"], "re1p": ["passive"], "re2p": ["passive"],
    "ri1p": ["passive"], "ri2p": ["passive"], "indication": ["indication", "propos",
                                                              "proposer", "on va"],
    "diagnostic": ["diagnostic"], "diag_clinique": ["diagnostic"],
    "antecedents": ["antecedent"], "histoire": ["histoire"],
}
GENERIC = {"active", "passive", "homolateral", "controlateral", "test", "signe", "sous",
           "scap", "epineux", "type", "score"}


def _words(s):
    return re.findall(r"[a-z0-9']+", s)


def key_words(key, meta):
    from .dictation_rules import TRI, normalize
    base = re.sub(r"_(hom|con)$", "", key)
    words = list(EXTRA_WORDS.get(base, [])) + list(TRI.get(key, []))
    lab = normalize(meta["label"].split("–")[0].split("(")[0])
    words += [w for w in _words(lab) if len(w) >= 4 and w not in GENERIC]
    return words


def grounded(text_norm, key, meta, value, quote):
    """Vrai si la citation existe dans la dictée et contient le champ ET la valeur."""
    from .dictation_rules import NEG, NEG_BEFORE, POS, normalize
    q = normalize(quote or "")
    qw = [w for w in _words(q) if len(w) >= 3]
    tw = set(_words(text_norm))
    if not qw or sum(w in tw for w in qw) / len(qw) < 0.8:
        return False
    if not any(k in q for k in key_words(key, meta)):
        return False
    contra = re.search(r"controlateral|cote sain|cote oppose|autre cote", q)
    if key.endswith("_con") != bool(contra):
        return False
    t = meta["type"]
    if t in ("int", "float"):
        return re.search(rf"\b{re.escape(str(value))}\b", q) is not None
    if t == "tri":
        if value == "+":
            return bool(re.search(POS, q) or re.search(r"douloureu|mal\b", q))
        return bool(re.search(NEG, q) or re.search(NEG_BEFORE, q))
    if t == "choice":
        val = normalize(str(value))
        return val in q or (val.lower() in ("i", "ii", "iii") and
                            str({"i": 1, "ii": 2, "iii": 3}[val.lower()]) in q)
    return True


class LocalAI:
    """Ollama (Mac/PC) ou llama.cpp (fichier .gguf). Rien ne sort de l'ordinateur."""

    def __init__(self, cfg):
        v = cfg.get("voice", {})
        self.backend = v.get("llm_backend", "ollama")
        self.url = v.get("ollama_url", "http://localhost:11434").rstrip("/")
        self.model = v.get("ollama_model", "qwen2.5:3b")
        self.gguf = v.get("llamacpp_model_path", "")
        if not self.gguf:
            from .config import MODELS_DIR
            found = sorted(MODELS_DIR.glob("*.gguf")) if MODELS_DIR.exists() else []
            self.gguf = str(found[0]) if found else ""
        self._llama = None

    def check(self):
        if self.backend == "none":
            return False, "IA locale désactivée (config.json)."
        if self.backend == "llamacpp":
            try:
                import llama_cpp  # noqa: F401
            except BaseException as e:  # noqa: BLE001
                return False, f"IA intégrée indisponible ({e.__class__.__name__}: {e})"[:200]
            from pathlib import Path
            if not self.gguf or not Path(self.gguf).exists():
                return False, "IA indisponible : pack « Modèles » non installé."
            return True, f"IA intégrée : {Path(self.gguf).stem}"
        if not re.match(r"https?://(localhost|127\.0\.0\.1)(:\d+)?$", self.url):
            return False, "Ollama doit tourner sur cet ordinateur (localhost) uniquement."
        try:
            with urllib.request.urlopen(self.url + "/api/tags", timeout=1.5) as r:
                tags = json.load(r)
        except (urllib.error.URLError, OSError, ValueError):
            return False, "Ollama n'est pas lancé sur cet ordinateur."
        names = [m.get("name", "") for m in tags.get("models", [])]
        if not any(n == self.model or n.split(":")[0] == self.model for n in names):
            return False, (f"Modèle « {self.model} » absent d'Ollama. Dans le Terminal : "
                           f"ollama pull {self.model}")
        return True, f"IA locale : {self.model} (Ollama)"

    def extract(self, text, idx):
        system = SYSTEM_PROMPT + field_list(idx)
        user = f"Dictée :\n{text}"
        schema = json_schema(idx)
        if self.backend == "llamacpp":
            if self._llama is None:
                from llama_cpp import Llama
                import os
                self._llama = Llama(model_path=self.gguf, n_ctx=6144, verbose=False,
                                    n_threads=max(2, (os.cpu_count() or 4) - 1))
            out = self._llama.create_chat_completion(
                messages=[{"role": "system", "content": system},
                          {"role": "user", "content": user}],
                response_format={"type": "json_object", "schema": schema}, temperature=0,
                max_tokens=900)
            raw = out["choices"][0]["message"]["content"]
        else:
            body = json.dumps({"model": self.model, "stream": False, "format": schema,
                               "options": {"temperature": 0},
                               "messages": [{"role": "system", "content": system},
                                            {"role": "user", "content": user}]}).encode()
            req = urllib.request.Request(self.url + "/api/chat", data=body,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=300) as r:
                raw = json.load(r)["message"]["content"]
        try:
            return json.loads(raw)
        except ValueError:
            m = re.search(r"\{.*\}", raw, re.S)
            return json.loads(m.group(0)) if m else {}


def merge(rule_side, rule_findings, ai_json, idx, text=""):
    """Règles d'abord. L'IA ne fait que proposer, et seulement ce qu'elle peut citer.

    Une proposition de l'IA est rejetée si sa citation n'existe pas dans la dictée ou ne
    contient pas le champ et la valeur (garde-fou contre les inventions).
    """
    from .dictation_rules import normalize
    side = rule_side
    out = {}
    for f in rule_findings:
        if f.key not in idx:
            continue
        meta = idx[f.key]
        f.value = f.value if meta["type"] == "check" else validate(meta, f.value)
        if f.value is not None:
            out[f.key] = f
    rejected = 0
    if ai_json:
        tn = normalize(text)
        ai_side = ai_json.get("side")
        if ai_side in ("Droit", "Gauche") and not side and \
                re.search(r"\b(droit|gauche)", tn):
            side = ai_side
        for it in ai_json.get("items", []):
            k = it.get("key")
            if k not in idx:
                continue
            val = validate(idx[k], it.get("value"))
            if val is None or (val is False and idx[k]["type"] == "check"):
                continue
            if not grounded(tn, k, idx[k], val, it.get("quote", "")):
                rejected += 1
                continue
            if k in out:
                if out[k].value != val:
                    out[k].note = (out[k].note + " · " if out[k].note else "") + \
                                  f"l'IA comprend « {val} »"
                    out[k].source = "Règle ≠ IA"
                elif out[k].source == "Règle":
                    out[k].source = "Règle + IA"
            else:
                out[k] = Finding(k, val, it.get("quote", ""), "IA",
                                 f"« {it.get('quote', '').strip()} »")
    order = list(idx)
    merge.rejected = rejected
    return side, sorted(out.values(), key=lambda f: order.index(f.key))


merge.rejected = 0
