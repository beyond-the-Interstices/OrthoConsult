"""Paramètres (config.json à côté de l'application, créé au premier lancement)."""
import json
import os
from pathlib import Path

import sys

# Application installée (.exe) : le dossier de l'exécutable ; sinon le dossier du projet.
APP_DIR = (Path(sys.executable).resolve().parent if getattr(sys, "frozen", False)
           else Path(__file__).resolve().parent.parent)
MODELS_DIR = APP_DIR / "models"

DEFAULTS = {
    # Bandeau rappelant d'utiliser uniquement des patients fictifs.
    # Passer à false seulement après accord du DPO et de la DSI.
    "test_banner": True,
    "default_surgeon": "",
    # Verrouillage automatique après N minutes sans activité (0 = jamais).
    "lock_minutes": 10,
    # Dossier des données. Vide = dossier "data" à côté de l'application.
    "data_dir": "",
    # Dictée vocale (tout reste sur l'ordinateur).
    # Vide = modèles fournis avec l'application (dossier "models").
    # whisper_model : dossier du modèle, ou "small"/"medium" (téléchargé si internet).
    # llm_backend : "llamacpp" (IA intégrée, fichier .gguf), "ollama" ou "none".
    "voice": {
        "whisper_model": "",
        "llm_backend": "llamacpp",
        "ollama_url": "http://localhost:11434",
        "ollama_model": "qwen2.5:3b",
        "llamacpp_model_path": "",
    },
    # MCID utilisés dans l'onglet Évolution. Valeurs dépendantes de la pathologie :
    # à adapter à votre population. Mettre null pour ne pas afficher de seuil.
    "mcid": {
        "constant_total_hom": {"value": 10.4,
                               "source": "Kukkonen 2013, JSES – réparation de coiffe"},
        "ases": {"value": 11.1,
                 "source": "Cvetanovich 2019, JSES – réparation de coiffe"},
        "eva": {"value": 1.4,
                "source": "Tashjian 2009, JSES – pathologie de coiffe"},
    },
}


def load():
    path = APP_DIR / "config.json"
    cfg = json.loads(json.dumps(DEFAULTS))
    if path.exists():
        try:
            user = json.loads(path.read_text(encoding="utf-8"))
            cfg.update({k: v for k, v in user.items() if k not in ("mcid", "voice")})
            cfg["mcid"].update(user.get("mcid", {}))
            cfg["voice"].update(user.get("voice", {}))
        except (OSError, ValueError):
            pass
    else:
        try:
            path.write_text(json.dumps(DEFAULTS, indent=2, ensure_ascii=False),
                            encoding="utf-8")
        except OSError:
            pass
    return cfg


def data_dir(cfg):
    candidates = [Path(cfg["data_dir"])] if cfg.get("data_dir") else []
    candidates += [APP_DIR / "data", Path.home() / "OrthoConsult-data"]
    for d in candidates:
        try:
            d.mkdir(parents=True, exist_ok=True)
            test = d / ".write_test"
            test.write_text("ok")
            test.unlink()
            return d
        except OSError:
            continue
    raise RuntimeError("Aucun dossier inscriptible pour les données.")
