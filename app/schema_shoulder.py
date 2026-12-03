"""Définition de l'examen d'épaule.

Le formulaire, l'export Excel et les courbes d'évolution sont tous générés
à partir de cette description. Pour ajouter une articulation (genou, hanche...),
créer un fichier sur le même modèle et l'enregistrer dans app/schemas.py.

Types de champs :
  text      ligne de texte
  longtext  texte multi-lignes
  int/float nombre (optionnel : min, max, suffix)
  date      date jj/mm/aaaa
  choice    liste déroulante (options)
  check     case à cocher (oui/non)
  tri       test clinique : + (positif) / − (négatif) / non fait
"""

JOINT_ID = "epaule"
JOINT_LABEL = "Épaule"

RI_LEVELS = ["Cuisse", "Fesse", "Sacrum", "L5", "L4", "L3", "L2", "L1",
             "T12", "T11", "T10", "T9", "T8", "T7", "T6", "T5"]


def F(key, label, type_="tri", **kw):
    d = {"key": key, "label": label, "type": type_}
    d.update(kw)
    return d


SECTIONS = [
    # ---------------- colonne 0 ----------------
    {"id": "contexte", "title": "Contexte", "col": 0, "fields": [
        F("taille", "Taille", "int", min=100, max=230, suffix="cm"),
        F("poids", "Poids", "int", min=30, max=250, suffix="kg"),
        F("sport", "Sport", "text"),
        F("niveau_sport", "Niveau", "choice",
          options=["Loisir", "Compétition", "Haut niveau"]),
        F("at", "Accident du travail", "check"),
        F("mp", "Maladie professionnelle", "check"),
        F("retraite", "Retraité", "check"),
        F("fumeur", "Fumeur", "check"),
    ]},
    {"id": "histoire", "title": "Histoire de la maladie", "col": 0, "fields": [
        F("mode_debut", "Mode de début", "choice",
          options=["Traumatique", "Progressif", "Progressif aggravé / trauma"]),
        F("date_trauma", "Date du traumatisme", "date"),
        F("histoire", "Histoire", "longtext"),
        F("antecedents", "Antécédents", "longtext"),
    ]},
    {"id": "motifs", "title": "Motifs de consultation", "col": 0, "fields": [
        F("motif_douleur", "Douleur", "check"),
        F("motif_instabilite", "Instabilité", "check"),
        F("motif_pseudoparalytique", "Épaule pseudo-paralytique", "check"),
        F("motif_paralytique", "Épaule paralytique", "check"),
        F("motif_impotence", "Impotence", "check"),
        F("motif_perte_re", "Perte RE active", "check"),
        F("motif_raideur", "Raideur", "check"),
        F("motif_fracture", "Fracture", "check"),
        F("motif_esthetique", "Gêne esthétique", "check"),
    ]},
    {"id": "douleur", "title": "Douleur", "col": 0, "fields": [
        F("douleur_debut", "Date de début", "date"),
        F("eva", "EVA", "int", min=0, max=10, suffix="/10"),
        F("dl_anterieure", "Antérieure"),
        F("dl_posterieure", "Postérieure"),
        F("dl_laterale", "Latérale"),
        F("dl_superieure", "Supérieure"),
        F("dl_irradiations", "Irradiations"),
        F("dl_repos", "Au repos"),
        F("dl_nocturne", "Nocturne"),
    ]},
    {"id": "traitements", "title": "Traitements préalables", "col": 0, "fields": [
        F("tt_medicaux", "Médicaux"),
        F("tt_infiltrations", "Infiltrations"),
        F("tt_infiltrations_nb", "Nb infiltrations", "int", min=0, max=50),
        F("tt_reeducation", "Rééducation"),
        F("tt_reeducation_nb", "Nb séances", "int", min=0, max=500),
        F("tt_chirurgie", "Chirurgie antérieure", "text"),
    ]},

    # ---------------- colonne 1 ----------------
    {"id": "inspection", "title": "Inspection", "col": 1, "fields": [
        F("amyo_se", "Amyotrophie sus-épineux"),
        F("amyo_spe", "Amyotrophie sous-épineux"),
        F("amyo_deltoide", "Amyotrophie deltoïde"),
        F("saillie_clavicule", "Saillie clavicule"),
        F("saillie_scapula", "Saillie scapula"),
        F("hematome", "Hématome"),
        F("cicatrice_cheloide", "Cicatrice chéloïde"),
    ]},
    {"id": "palpation", "title": "Palpation", "col": 1, "fields": [
        F("palp_ac", "Acromio-claviculaire"),
        F("palp_trochiter", "Trochiter"),
        F("palp_gouttiere", "Gouttière LB"),
        F("palp_craquements", "Craquements"),
        F("palp_rachis", "Rachis"),
        F("palp_fixateurs", "Fixateurs"),
    ]},
    {"id": "conflit", "title": "Signes de conflit", "col": 1, "fields": [
        F("neer", "Neer"),
        F("hawkins", "Hawkins"),
        F("yocum", "Yocum"),
    ]},
    {"id": "biceps", "title": "Long biceps", "col": 1, "fields": [
        F("lb_aspect", "Aspect", "choice", options=["Normal", "Popeye"]),
        F("palm_up", "Palm-up"),
        F("obrien", "O'Brien"),
    ]},
    {"id": "coiffe", "title": "Coiffe", "col": 1, "fields": [
        F("jobe", "Jobe (sus-épineux)", "choice",
          options=["Normal", "Douloureux", "Faible", "Impossible"]),
        F("re1_force", "RE1 force (sous-épineux)"),
        F("re2_patte", "RE2 patte (sous-épineux)"),
        F("rari", "RARI (sous-épineux)"),
        F("belly_press", "Belly-press (sous-scap.)"),
        F("lift_off_actif", "Lift-off actif (sous-scap.)"),
        F("lift_off", "Lift-off (sous-scap.)"),
        F("asym_re", "Asymétrie RE (sous-scap.)"),
        F("bear_hug", "Bear-hug (sous-scap.)"),
        F("clairon", "Clairon (petit rond)"),
        F("portillon", "Portillon (petit rond)"),
    ]},

    # ---------------- colonne 2 ----------------
    {"id": "mobilite", "title": "Mobilité", "col": 2, "type": "table",
     "columns": [("hom", "Homolatéral"), ("con", "Controlatéral")],
     "rows": [
         {"key": "eaa", "label": "EAA (active)", "type": "int", "min": 0, "max": 180, "suffix": "°"},
         {"key": "re1", "label": "RE1 (active)", "type": "int", "min": -90, "max": 120, "suffix": "°"},
         {"key": "ri1", "label": "RI1 (active)", "type": "choice", "options": RI_LEVELS},
         {"key": "re2", "label": "RE2 (active)", "type": "int", "min": -90, "max": 150, "suffix": "°"},
         {"key": "ri2", "label": "RI2 (active)", "type": "int", "min": -90, "max": 120, "suffix": "°"},
         {"key": "eap", "label": "EAP (passive)", "type": "int", "min": 0, "max": 180, "suffix": "°"},
         {"key": "re1p", "label": "RE1 (passive)", "type": "int", "min": -90, "max": 120, "suffix": "°"},
         {"key": "ri1p", "label": "RI1 (passive)", "type": "choice", "options": RI_LEVELS},
         {"key": "re2p", "label": "RE2 (passive)", "type": "int", "min": -90, "max": 150, "suffix": "°"},
         {"key": "ri2p", "label": "RI2 (passive)", "type": "int", "min": -90, "max": 120, "suffix": "°"},
     ]},
    {"id": "constant", "title": "Score de Constant", "col": 2, "type": "table",
     "columns": [("hom", "Homolatéral"), ("con", "Controlatéral")],
     "rows": [
         {"key": "cs_douleur", "label": "Douleur (/15)", "type": "int", "min": 0, "max": 15},
         {"key": "cs_activite", "label": "Activité (/20)", "type": "int", "min": 0, "max": 20},
         {"key": "cs_mobilite", "label": "Mobilité (/40)", "type": "int", "min": 0, "max": 40},
         {"key": "cs_force", "label": "Force (/25)", "type": "int", "min": 0, "max": 25},
     ],
     "computed": ["constant_total_hom", "constant_total_con", "constant_ratio"]},
    {"id": "instabilite", "title": "Instabilité", "col": 2, "fields": [
        F("inst_apprehension_ant", "Appréhension antérieure"),
        F("inst_tiroir_ant", "Tiroir antérieur"),
        F("inst_recentrage", "Recentrage"),
        F("inst_ressaut", "Ressaut"),
        F("inst_push_pull", "Push-pull test"),
        F("inst_knee_shoulder", "Knee-shoulder test"),
        F("inst_apprehension_inf", "Appréhension inférieure"),
        F("inst_tiroir_inf", "Tiroir inférieur"),
        F("inst_gagey", "Gagey", "int", min=0, max=180, suffix="°"),
        F("inst_gagey_asym", "Gagey asymétrique", "check"),
        F("inst_hyperabduction", "Hyper-abduction"),
        F("inst_hyperlaxite", "Hyperlaxité"),
        F("inst_apprehension_post", "Appréhension postérieure"),
        F("inst_tiroir_post", "Tiroir postérieur"),
        F("inst_jerk", "Jerk test"),
        F("inst_kim", "Kim test"),
        F("inst_volontaire_ant", "Volontaire antérieure"),
        F("inst_volontaire_post", "Volontaire postérieure"),
        F("inst_volontaire_inf", "Volontaire inférieure"),
    ]},

    # ---------------- colonne 3 ----------------
    {"id": "radio", "title": "Radiographie", "col": 3, "fields": [
        F("rx_arthrose", "Arthrose", "check"),
        F("rx_necrose", "Nécrose", "check"),
        F("rx_dysplasie", "Dysplasie", "check"),
        F("rx_fracture", "Fracture", "check"),
        F("rx_sepsis", "Sepsis", "check"),
        F("rx_synthese", "Matériel de synthèse", "check"),
        F("rx_seq_fracture", "Séquelle de fracture", "check"),
        F("rx_prothese", "Prothèse", "check"),
        F("rx_acromion", "Acromion (Bigliani)", "choice", options=["I", "II", "III"]),
        F("rx_eah", "Espace acromio-huméral", "int", min=0, max=20, suffix="mm"),
        F("rx_glene", "Glène (Walch)", "choice",
          options=["A1", "A2", "B1", "B2", "B3", "C", "D"]),
        F("rx_hill_sachs", "Hill-Sachs", "check"),
        F("rx_hill_sachs_re", "Hill-Sachs visible en RE", "check"),
        F("rx_calcif", "Calcification (SFA)", "choice", options=["A", "B", "C", "D"]),
        F("rx_hamada", "Hamada", "choice", options=["1", "2", "3", "4a", "4b", "5"]),
    ]},
    {"id": "imagerie", "title": "Imagerie complémentaire", "col": 3, "fields": [
        F("arthroscanner", "Arthro-scanner", "longtext"),
        F("arthroirm", "Arthro-IRM", "longtext"),
        F("irm", "IRM", "longtext"),
    ]},
    {"id": "bio", "title": "Bilan biologique", "col": 3, "fields": [
        F("bio_gb", "GB", "float", min=0, max=100, suffix="G/L"),
        F("bio_pnn", "PNN", "float", min=0, max=100, suffix="G/L"),
        F("bio_vs", "VS", "int", min=0, max=200, suffix="mm"),
        F("bio_crp", "CRP", "float", min=0, max=500, suffix="mg/L"),
    ]},
    {"id": "scores", "title": "Scores", "col": 3, "fields": [
        F("ucla", "UCLA", "int", min=0, max=35, suffix="/35"),
        F("ases", "ASES", "float", min=0, max=100, suffix="/100"),
        F("ssv", "SSV", "int", min=0, max=100, suffix="%"),
        F("wosi", "WOSI", "float", min=0, max=100, suffix="%"),
        F("isis", "ISIS", "int", min=0, max=10, suffix="/10"),
    ]},
    {"id": "conclusion", "title": "Conclusion", "col": 3, "fields": [
        F("diag_clinique", "Diagnostic clinique", "text"),
        F("diagnostic", "Diagnostic retenu", "text"),
        F("indication", "Indication", "longtext"),
    ]},
]


def compute_derived(data):
    """Valeurs calculées à partir des champs saisis (Constant)."""
    out = {}
    for side in ("hom", "con"):
        parts = [data.get(f"{k}_{side}") for k in
                 ("cs_douleur", "cs_activite", "cs_mobilite", "cs_force")]
        out[f"constant_total_{side}"] = (sum(parts) if all(isinstance(p, (int, float))
                                                          for p in parts) else None)
    h, c = out["constant_total_hom"], out["constant_total_con"]
    out["constant_ratio"] = round(100 * h / c, 1) if h is not None and c else None
    return out


DERIVED_LABELS = {
    "constant_total_hom": ("Score de Constant", "Total homolatéral (/100)"),
    "constant_total_con": ("Score de Constant", "Total controlatéral (/100)"),
    "constant_ratio": ("Score de Constant", "Ratio homo/controlatéral (%)"),
}

# Indicateurs proposés dans l'onglet « Évolution ».
# higher_better : sens d'amélioration. Les MCID sont dans config.json (modifiables).
TRACKABLE = [
    ("constant_total_hom", "Constant (homolatéral)", True),
    ("constant_ratio", "Constant relatif au côté sain (%)", True),
    ("eva", "EVA douleur", False),
    ("ases", "ASES", True),
    ("ssv", "SSV (%)", True),
    ("ucla", "UCLA", True),
    ("wosi", "WOSI (%)", True),
    ("isis", "ISIS", False),
    ("eaa_hom", "Élévation antérieure active (°)", True),
    ("re1_hom", "RE1 active (°)", True),
    ("re2_hom", "RE2 active (°)", True),
    ("ri2_hom", "RI2 active (°)", True),
    ("eap_hom", "Élévation antérieure passive (°)", True),
]

# Colonnes du tableau des consultations (clé, titre)
SUMMARY_COLUMNS = [("eva", "EVA"), ("constant_total_hom", "Constant"),
                   ("eaa_hom", "EAA"), ("ssv", "SSV")]


def all_fields():
    """Liste à plat (section, clé, libellé, type, options) pour export/dictionnaire."""
    out = []
    for s in SECTIONS:
        if s.get("type") == "table":
            for r in s["rows"]:
                for ck, cl in s["columns"]:
                    out.append((s["title"], f"{r['key']}_{ck}", f"{r['label']} – {cl}",
                                r["type"], r.get("options")))
            for k in s.get("computed", []):
                sec, lab = DERIVED_LABELS[k]
                out.append((sec, k, lab, "calculé", None))
        else:
            for f in s["fields"]:
                out.append((s["title"], f["key"], f["label"], f["type"], f.get("options")))
    return out
