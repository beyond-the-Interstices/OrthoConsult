"""Lecture d'une dictée d'examen d'épaule, sans IA.

Règles fixes : rapides, prévisibles, et tout ce qui est reconnu est montré au chirurgien
avant d'entrer dans le formulaire. L'IA locale (si disponible) complète ce qui reste.
"""
import re
import unicodedata
from dataclasses import dataclass


@dataclass
class Finding:
    key: str
    value: object
    snippet: str
    source: str = "Règle"
    note: str = ""


# ------------------------------------------------------------------ normalisation
def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFD", s)
                   if unicodedata.category(c) != "Mn")


UNITS = {"zero": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5,
         "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10, "onze": 11, "douze": 12,
         "treize": 13, "quatorze": 14, "quinze": 15, "seize": 16, "vingt": 20,
         "vingts": 20, "trente": 30, "quarante": 40, "cinquante": 50, "soixante": 60,
         "cent": 100, "cents": 100}


def words_to_digits(text):
    """« cent vingt » -> 120, « quatre-vingt-dix » -> 90, « six » -> 6."""
    toks = re.split(r"(\s+|-|[,.;:!?%])", text)
    words = [(t, t.strip().lower()) for t in toks]
    out, group = [], []

    def value(ws):
        cur = 0
        for w in ws:
            v = UNITS[w]
            if v == 100:
                cur = (cur or 1) * 100
            elif w in ("vingt", "vingts") and cur % 100 == 4:
                cur += 76                              # quatre-vingt(s)
            else:
                cur += v
        return str(cur)

    def is_num(w, has_group):
        return w in UNITS and (w not in ("un", "une") or has_group)

    i = 0
    while i < len(words):
        raw, w = words[i]
        if is_num(w, bool(group)):
            group.append(w)
        elif group and (w == "" or w == "-" or w.isspace() or w == "et") and \
                any(is_num(x, True) for _, x in words[i + 1:i + 4] if x.strip(" -")):
            nxt = next((x for _, x in words[i + 1:] if x.strip(" -") and x != "et"), "")
            if not is_num(nxt, True):
                out.append(value(group))
                group = []
                out.append(raw)
        else:
            if group:
                out.append(value(group))
                group = []
                if w.isspace() or w == "":
                    out.append(raw)
                    i += 1
                    continue
            out.append(raw)
        i += 1
    if group:
        out.append(value(group))
    return re.sub(r"(\d)(?=[a-z])", r"\1 ", "".join(out))


def normalize(text):
    s = text.replace("’", "'").replace("°", " degres ")
    s = strip_accents(s.lower())
    s = words_to_digits(s)
    s = re.sub(r"\bd(\d{1,2})\b", r"t\1", s)              # D12 (dorsal) -> T12
    s = re.sub(r"\b(\d)\s+(a|b)\b(?=.*?)", r"\1\2", s)     # 4 a -> 4a
    return s


# ------------------------------------------------------------------ vocabulaire
POS = r"(positifs?|positives?|presents?|presentes?|\+)"
NEG = r"(negatifs?|negatives?|absents?|absentes?|normaux|normale?s?)"
NEG_BEFORE = r"(pas d[e']\s*|absence d[e']\s*|sans\s+)"

# test clinique -> synonymes (du plus long au plus court au moment du test)
TRI = {
    "neer": ["neer"],
    "hawkins": ["hawkins kennedy", "hawkins"],
    "yocum": ["yocum"],
    "palm_up": ["palm up"],
    "obrien": ["o'brien", "obrien", "o brien"],
    "re1_force": ["re1 force", "force en rotation externe"],
    "re2_patte": ["signe de la patte", "re2 patte"],
    "rari": ["rari"],
    "belly_press": ["belly press"],
    "lift_off_actif": ["lift off actif"],
    "lift_off": ["lift off"],
    "asym_re": ["asymetrie de rotation externe", "asymetrie re"],
    "bear_hug": ["bear hug"],
    "clairon": ["signe du clairon", "clairon", "hornblower"],
    "portillon": ["signe du portillon", "portillon"],
    "inst_apprehension_ant": ["apprehension anterieure", "test d'apprehension", "apprehension"],
    "inst_tiroir_ant": ["tiroir anterieur"],
    "inst_recentrage": ["test de recentrage", "recentrage", "relocation"],
    "inst_ressaut": ["ressaut"],
    "inst_push_pull": ["push pull"],
    "inst_knee_shoulder": ["knee shoulder"],
    "inst_apprehension_inf": ["apprehension inferieure"],
    "inst_tiroir_inf": ["tiroir inferieur", "sulcus"],
    "inst_hyperabduction": ["hyper abduction", "hyperabduction"],
    "inst_hyperlaxite": ["hyperlaxite"],
    "inst_apprehension_post": ["apprehension posterieure"],
    "inst_tiroir_post": ["tiroir posterieur"],
    "inst_jerk": ["jerk test", "jerk"],
    "inst_kim": ["kim test", "test de kim", "kim"],
    "amyo_se": ["amyotrophie du sus epineux", "amyotrophie sus epineux",
                "amyotrophie sus epineuse"],
    "amyo_spe": ["amyotrophie du sous epineux", "amyotrophie sous epineux",
                 "amyotrophie sous epineuse"],
    "amyo_deltoide": ["amyotrophie deltoidienne", "amyotrophie du deltoide"],
    "palp_ac": ["acromio claviculaire", "palpation de l'ac", "ac douloureuse"],
    "palp_trochiter": ["trochiter"],
    "palp_gouttiere": ["gouttiere bicipitale", "gouttiere"],
    "palp_craquements": ["craquements"],
    "dl_nocturne": ["douleurs nocturnes", "douleur nocturne", "la nuit", "nocturnes",
                    "nocturne"],
    "dl_repos": ["douleur au repos", "douleurs au repos"],
    "dl_anterieure": ["douleur anterieure"],
    "dl_posterieure": ["douleur posterieure"],
    "dl_laterale": ["douleur laterale"],
    "dl_superieure": ["douleur superieure"],
    "dl_irradiations": ["irradiations", "irradiation"],
    "tt_infiltrations": ["infiltrations", "infiltration"],
    "tt_reeducation": ["reeducation", "kinesitherapie", "kine"],
}
TRI_ITEMS = sorted(((syn, key) for key, syns in TRI.items() for syn in syns),
                   key=lambda x: -len(x[0]))

# valeurs « douloureux / implicite positif » pour certains tests
IMPLICIT_POS = {"palp_ac": r"douloureu", "palp_trochiter": r"douloureu",
                "palp_gouttiere": r"douloureu"}

ROM = [  # (regex sur le texte normalisé, clé de base)
    (r"elevation (anterieure )?passive|\beap\b", "eap"),
    (r"elevation (anterieure )?(active )?|antepulsion|\beaa\b|\b(leve|monte|eleve)\b"
     r"( le bras)?", "eaa"),
    (r"rotation externe en abduction|\bre ?2\b", "re2"),
    (r"rotation interne en abduction|\bri ?2\b", "ri2"),
    (r"rotation externe (coude au corps )?|\bre ?1\b", "re1"),
]
RI_LEVEL = r"(cuisse|fesse|sacrum|[lt]\d{1,2})"
RI_PAT = r"(rotation interne|main dans le dos|\bri ?1\b)"

NUM = r"(-?\d{1,3}(?:[.,]\d)?)"


def _num(s):
    return float(s.replace(",", ".")) if "," in s or "." in s else int(s)


SIMPLE_NUM = [  # (regex, clé, min, max)
    (rf"\beva\b\D{{0,12}}{NUM}", "eva", 0, 10),
    (rf"douleur (cotee )?a {NUM} sur 10", "eva", 0, 10),
    (rf"(?<!isis )(?<!ucla )\b{NUM} sur 10\b", "eva", 0, 10),
    (rf"\bases\b\D{{0,8}}{NUM}", "ases", 0, 100),
    (rf"\bssv\b\D{{0,8}}{NUM}", "ssv", 0, 100),
    (rf"\bucla\b\D{{0,8}}{NUM}", "ucla", 0, 35),
    (rf"\bwosi\b\D{{0,8}}{NUM}", "wosi", 0, 100),
    (rf"\bisis\b\D{{0,8}}{NUM}", "isis", 0, 10),
    (rf"\bgagey\b\D{{0,8}}{NUM}", "inst_gagey", 0, 180),
    (rf"(espace (sous|acromio)[ -]?(acromial|humeral)|\beah\b)\D{{0,8}}{NUM}", "rx_eah", 0, 20),
    (rf"\btaille\b\D{{0,6}}{NUM}", "taille", 100, 230),
    (rf"{NUM} ?(cm|centimetres)\b", "taille", 100, 230),
    (rf"\bpoids\b\D{{0,6}}{NUM}", "poids", 30, 250),
    (rf"{NUM} ?(kg|kilos?)\b", "poids", 30, 250),
    (rf"constant douleur\D{{0,6}}{NUM}", "cs_douleur_hom", 0, 15),
    (rf"constant activite\D{{0,6}}{NUM}", "cs_activite_hom", 0, 20),
    (rf"constant mobilite\D{{0,6}}{NUM}", "cs_mobilite_hom", 0, 40),
    (rf"constant force\D{{0,6}}{NUM}", "cs_force_hom", 0, 25),
]

CHOICES = [
    (r"\bhamada\D{0,8}(1|2|3|4a|4b|5)\b", "rx_hamada", lambda m: m.group(1)),
    (r"\bacromion (de )?(type )?(1|2|3|iii|ii|i)\b", "rx_acromion",
     lambda m: {"1": "I", "2": "II", "3": "III", "i": "I", "ii": "II", "iii": "III"}[m.group(3)]),
    (r"\b(walch|glene)\D{0,8}\b(a1|a2|b1|b2|b3|c|d)\b", "rx_glene", lambda m: m.group(2).upper()),
    (r"\bcalcification\D{0,12}\b(type )?(a|b|c|d)\b", "rx_calcif", lambda m: m.group(2).upper()),
    (r"\bpopeye\b", "lb_aspect", lambda m: "Popeye"),
    (r"\btraumatique\b", "mode_debut", lambda m: "Traumatique"),
    (r"\bprogressi(f|ve) aggrave", "mode_debut", lambda m: "Progressif aggravé / trauma"),
    (r"\bprogressi(f|ve)\b", "mode_debut", lambda m: "Progressif"),
    (r"\bjobe\b[^.]{0,40}?\b(normal|douloureux|douloureuse|delores|dolores|doloureux|"
     r"faible|impossible|positif|negatif)", "jobe",
     lambda m: {"normal": "Normal", "faible": "Faible", "impossible": "Impossible",
                "positif": "Douloureux", "negatif": "Normal"}.get(m.group(1), "Douloureux")),
]

CHECKS = [
    (r"\bnon[ -]fumeur", "fumeur", False),
    (r"\bfumeur\b", "fumeur", True),
    (r"accident du travail", "at", True),
    (r"maladie professionnelle", "mp", True),
    (r"\bretraite\b", "retraite", True),
    (r"\b(omarthrose|arthrose)\b", "rx_arthrose", True),
    (r"\bnecrose\b", "rx_necrose", True),
    (r"(encoche de )?hill sachs", "rx_hill_sachs", True),
]

FREE_TEXT = [  # (regex sur le texte original, clé)
    (r"diagnostic\s*(clinique)?\s*[:,]?\s*([^.\n]+)", "diagnostic"),
    (r"indication\s*[:,]?\s*([^.\n]+)", "indication"),
    (r"ant[ée]c[ée]dents?\s*[:,]?\s*([^.\n]+)", "antecedents"),
    (r"\bhistoire\s*[:,]?\s*([^.\n]+)", "histoire"),
]

CONTRA = (r"(controlateral|cote (sain|saint|sein|sains|5|cinq)\b|cote oppose|"
          r"de l'autre cote|autre epaule)")


def parse(text):
    """Retourne (côté détecté ou None, [Finding])."""
    found = {}

    def add(key, value, snippet, note=""):
        if key not in found:
            found[key] = Finding(key, value, snippet.strip(), "Règle", note)

    original = text.strip()
    # ---- texte libre (sur le texte original, accents conservés), puis on le retire
    remaining = original
    for pat, key in FREE_TEXT:
        m = re.search(pat, remaining, flags=re.I)
        if m:
            val = m.group(m.lastindex).strip(" :,;")
            if val:
                add(key, val[0].upper() + val[1:], m.group(0))
                remaining = remaining[:m.start()] + "." + remaining[m.end():]

    norm = normalize(remaining)
    norm = re.sub(r"[-_/]", " ", norm)
    norm = re.sub(r"\s+", " ", norm)

    # ---- côté
    side = None
    m = re.search(r"epaule (droite|gauche)|\bcote (droit|gauche)\b|\b(droite|gauche) dominant",
                  norm)
    if m:
        w = next(g for g in m.groups() if g)
        side = "Droit" if w.startswith("droit") else "Gauche"

    clauses = []
    for sentence in re.split(r"[.;\n]", norm):
        contra = False
        parts = [p.strip() for p in re.split(r",| puis | ensuite ", sentence) if p.strip()]
        # Whisper coupe souvent « élévation antérieure, 120 » : on recolle le nombre seul
        # (ou « à 6 », « 120 degrés ») à la rubrique qui le précède.
        merged = []
        for p in parts:
            if merged and re.fullmatch(rf"(a |de )?{NUM}( degres| ?°| mm| sur 10)?", p):
                merged[-1] = merged[-1] + " " + p
            else:
                merged.append(p)
        rom_like = "|".join(p for p, _ in ROM) + "|" + RI_PAT
        for c in merged:
            if re.search(CONTRA, c):
                contra = True       # vaut pour les amplitudes qui suivent dans la phrase
            elif re.search(r"homolateral|cote opere|cote atteint", c):
                contra = False
            elif contra and not re.search(rom_like, c):
                contra = False      # une autre rubrique (Hamada, test…) referme le côté sain
            clauses.append((c, contra))
    pending = []
    for c, contra in clauses:
        sfx = "_con" if contra else "_hom"

        # amplitudes
        rom_spans = []
        for pat, base in ROM:
            m = next((m for m in re.finditer(rf"({pat})\D{{0,28}}?{NUM}", c)
                      if not any(m.start() < e and m.end() > s0 for s0, e in rom_spans)),
                     None)
            if m:
                rom_spans.append((m.start(), m.end()))
                v = _num(m.group(m.lastindex))
                key = base + sfx
                passive = re.search(r"\bpassive?\b", c[m.start():m.end() + 10])
                if passive and base in ("re1", "re2", "ri2"):
                    key = base + "p" + sfx
                lim = 180 if base in ("eaa", "eap") else 150
                if -90 <= v <= lim:
                    add(key, v, m.group(0))
        m = re.search(rf"{RI_PAT}\D{{0,25}}?\b{RI_LEVEL}\b", c)
        if m:
            lvl = m.group(2)
            lvl = lvl.capitalize() if lvl in ("cuisse", "fesse", "sacrum") else lvl.upper()
            key = ("ri1p" if re.search(r"\bpassive?\b", c) else "ri1") + sfx
            add(key, lvl, m.group(0))

        # nombres simples
        for pat, key, lo, hi in SIMPLE_NUM:
            m = re.search(pat, c)
            if m:
                nums = [g for g in m.groups() if g and re.fullmatch(r"-?\d+([.,]\d)?", g)]
                if nums:
                    v = _num(nums[0])
                    if lo <= v <= hi:
                        if key.endswith("_hom") and contra:
                            key = key[:-4] + "_con"
                        add(key, v, m.group(0))

        # listes de choix
        for pat, key, fn in CHOICES:
            m = re.search(pat, c)
            if m:
                add(key, fn(m), m.group(0))

        # cases à cocher
        for pat, key, val in CHECKS:
            m = re.search(pat, c)
            if m and key not in found:
                add(key, val, m.group(0))

        # tests cliniques +/−
        tests, used = [], []
        for syn, key in TRI_ITEMS:
            for m in re.finditer(rf"\b{re.escape(syn)}\b", c):
                if any(m.start() < e and m.end() > s for s, e in used):
                    continue
                used.append((m.start(), m.end()))
                tests.append((m.start(), key, syn))
        tests.sort()
        if not tests:
            pol_p, pol_n = re.search(POS, c), re.search(NEG, c)
            if pending and (pol_p or pol_n) and not (pol_p and pol_n) and \
                    len(c.split()) <= 3:                       # « positifs », « négatif »
                for key, src in pending:
                    add(key, "+" if pol_p else "-", src + " / " + c)
            pending = []
            continue
        mp = re.search(POS, c)
        mn = re.search(NEG, c)
        plural = re.search(r"\b(positifs|positives|negatifs|negatives)\b", c)
        for pos, key, syn in tests:
            before = c[max(0, pos - 20):pos]
            if re.search(NEG_BEFORE + r"$", before) or re.search(NEG_BEFORE, before[-14:]):
                add(key, "-", c, "négatif (« pas de »)")
            elif mn and not mp:
                add(key, "-", c)
            elif mp and not mn:
                add(key, "+", c)
            elif mp and mn:
                # chacun prend le mot le plus proche après lui
                after = c[pos:]
                p2, n2 = re.search(POS, after), re.search(NEG, after)
                if p2 and (not n2 or p2.start() < n2.start()):
                    add(key, "+", c)
                elif n2:
                    add(key, "-", c)
            elif key in IMPLICIT_POS and re.search(IMPLICIT_POS[key], c):
                add(key, "+", c, "douloureux = positif")
            elif key.startswith("dl_") or key.startswith("amyo_") or key == "palp_craquements":
                add(key, "+", c, "mentionné = présent")
            else:
                pending.append((key, c))
        if plural and pending:
            val = "+" if re.search(r"positi", plural.group(0)) else "-"
            for key, src in pending:
                add(key, val, src + " / " + c)
            pending = []
        elif mp or mn:
            pending = []

    return side, list(found.values())
