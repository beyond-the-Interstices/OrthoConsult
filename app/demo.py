"""Patients fictifs pour tester l'application (noms préfixés « DEMO »)."""
import random
from datetime import date, timedelta

JOINT = "epaule"

# (nom, prénom, naissance, sexe, dominant, profession, côté, diagnostic,
#  intervention ou None, [(jours depuis 1re consultation, Constant homo)], extras)
CASES = [
    ("DEMO-ARNAUD", "Paul", "1968-04-12", "Homme", "Droitier", "Maçon", "Droit",
     "Rupture transfixiante du sus-épineux", "Réparation de coiffe arthroscopique",
     [(0, 48), (40, 50), (130, 41), (215, 58), (310, 70), (490, 79)], {"rx_hamada": "1"}),
    ("DEMO-BERNARD", "Claire", "1962-09-03", "Femme", "Droitier", "Secrétaire", "Droit",
     "Rupture du sus-épineux", "Réparation de coiffe arthroscopique",
     [(0, 50), (35, 51), (125, 47), (190, 56), (280, 58), (460, 59)], {"rx_hamada": "1"}),
    ("DEMO-COLIN", "Hugo", "2000-02-18", "Homme", "Droitier", "Étudiant", "Droit",
     "Instabilité antérieure récidivante", "Butée coracoïdienne (Latarjet)",
     [(0, 74), (30, 75), (110, 68), (200, 86), (300, 93)],
     {"inst_apprehension_ant": "+", "inst_recentrage": "+", "rx_hill_sachs": True,
      "isis": 6, "wosi": 42, "motif_instabilite": True}),
    ("DEMO-DUBOIS", "Monique", "1951-11-27", "Femme", "Droitier", "Retraitée", "Droit",
     "Omarthrose centrée", "Prothèse totale anatomique",
     [(0, 31), (60, 30), (150, 45), (240, 66), (420, 76)],
     {"rx_arthrose": True, "rx_glene": "A1", "retraite": True}),
    ("DEMO-ETIENNE", "Gérard", "1946-06-08", "Homme", "Droitier", "Retraité", "Droit",
     "Omarthrose excentrée", "Prothèse totale inversée",
     [(0, 25), (45, 24), (140, 42), (230, 63), (400, 68), (760, 60)],
     {"rx_arthrose": True, "rx_hamada": "4a", "motif_pseudoparalytique": True,
      "retraite": True}),
    ("DEMO-FOURNIER", "Sophie", "1979-01-30", "Femme", "Gaucher", "Infirmière", "Gauche",
     "Tendinopathie calcifiante du sus-épineux", "Exérèse de calcification",
     [(0, 55), (90, 52), (170, 69), (260, 82)], {"rx_calcif": "A"}),
    ("DEMO-GARNIER", "Luc", "1973-07-14", "Homme", "Droitier", "Commercial", "Gauche",
     "Capsulite rétractile", None,
     [(0, 42), (60, 51), (150, 66), (300, 80)], {"motif_raideur": True}),
    ("DEMO-HENRY", "Isabelle", "1958-03-22", "Femme", "Droitier", "Aide-soignante", "Droit",
     "Fracture de l'humérus proximal 3 parts", "Ostéosynthèse humérus proximal",
     [(0, 20), (45, 28), (100, 44), (190, 61), (370, 67)],
     {"motif_fracture": True, "rx_fracture": True}),
    ("DEMO-JOLY", "Marc", "1965-12-05", "Homme", "Droitier", "Chauffeur", "Droit",
     "Rupture du sus- et sous-épineux", "Réparation de coiffe arthroscopique",
     [(0, 52), (30, 53), (120, 46), (210, 61), (300, 56), (480, 45)],
     {"rx_hamada": "2", "fumeur": True}),
    ("DEMO-KLEIN", "Nadia", "1985-05-19", "Femme", "Droitier", "Professeure", "Droit",
     "Conflit sous-acromial", None, [(0, 63)], {"neer": "+", "hawkins": "+"}),
]

FIRST_NAMES_SURGEON = ["Dr Exemple", "Dr Test"]


def _visit(total, contro_total, rnd, extras, first):
    f = total / 100
    pain = max(0, min(15, round(15 * f + rnd.uniform(-1.5, 1.5))))
    act = max(0, min(20, round(20 * f + rnd.uniform(-1.5, 1.5))))
    mob = max(0, min(40, round(40 * f + rnd.uniform(-2, 2))))
    force = max(0, min(25, total - pain - act - mob))
    cf = contro_total / 100
    d = {
        "cs_douleur_hom": pain, "cs_activite_hom": act, "cs_mobilite_hom": mob,
        "cs_force_hom": force,
        "cs_douleur_con": 15, "cs_activite_con": 19, "cs_mobilite_con": round(40 * cf),
        "cs_force_con": max(0, contro_total - 15 - 19 - round(40 * cf)),
        "eva": max(0, min(10, round(9 * (1 - f) + rnd.uniform(-0.5, 0.5)))),
        "eaa_hom": int(min(180, 60 + 115 * f + rnd.uniform(-8, 8))),
        "eaa_con": 170, "eap_hom": int(min(180, 90 + 90 * f)), "eap_con": 175,
        "re1_hom": int(10 + 50 * f + rnd.uniform(-5, 5)), "re1_con": 60,
        "re2_hom": int(20 + 70 * f), "re2_con": 90,
        "ri2_hom": int(20 + 50 * f), "ri2_con": 70,
        "ri1_hom": ["Fesse", "Sacrum", "L5", "L3", "L1", "T12"][min(5, int(f * 6))],
        "ri1_con": "T8",
        "ases": round(min(100, total * 1.02 + rnd.uniform(-4, 4)), 1),
        "ssv": int(min(100, total + rnd.uniform(-6, 6)) // 5 * 5),
        "taille": rnd.randint(158, 186), "poids": rnd.randint(55, 95),
    }
    if first:
        d.update({"motif_douleur": True, "dl_nocturne": "+" if f < 0.6 else "-",
                  "mode_debut": rnd.choice(["Progressif", "Traumatique"])})
        d.update(extras)
    return d


# radios fictives : (scénario avant chirurgie, après chirurgie[, tardif])
XRAYS = {
    "DEMO-ARNAUD": ("cuff_pre", "cuff_post"),
    "DEMO-BERNARD": ("cuff_pre", "cuff_post"),
    "DEMO-COLIN": ("normal", "latarjet_post"),
    "DEMO-DUBOIS": ("arthrose_pre", "tsa_post"),
    "DEMO-ETIENNE": ("arthrose_pre", "rsa_post"),
    "DEMO-FOURNIER": ("calcif_pre", "normal"),
    "DEMO-HENRY": ("fracture_pre", "orif_post"),
    "DEMO-JOLY": ("cuff_pre", "cuff_post", "cuff_retear"),
    "DEMO-KLEIN": ("normal",),
}


def _add_xrays(db, data_dir, pid, code, last, side):
    from pathlib import Path
    import tempfile
    from .imaging import make_demo_xray, store_file
    scen = XRAYS.get(last)
    if not scen:
        return
    cons = db.consultations(pid)
    surg = db.interventions(pid)
    sdate = surg[0]["surg_date"] if surg else None
    pre = [c for c in cons if not sdate or c["visit_date"] < sdate]
    post = [c for c in cons if sdate and c["visit_date"] > sdate]
    picks = [(pre[0], scen[0])]
    if len(scen) > 1 and post:
        picks.append((post[0], scen[1]))
    if len(scen) > 2 and len(post) > 1:
        picks.append((post[-1], scen[2]))
    elif len(scen) > 1 and len(post) > 2:
        picks.append((post[-1], scen[1]))
    tmp = Path(tempfile.mkdtemp())
    for k, (c, sc) in enumerate(picks):
        f = tmp / f"{code}_{k}.jpg"
        make_demo_xray(f, sc, seed=pid * 10 + k)
        rel = store_file(data_dir, code, f)
        db.add_image(pid, JOINT, side, c["visit_date"], "Radio face", rel, f.name, c["id"],
                     "Image fictive de démonstration")


def populate(db, data_dir=None, seed=7):
    rnd = random.Random(seed)
    start0 = date.today() - timedelta(days=900)
    n = 0
    for (last, first, birth, sex, dom, prof, side, diag, proc, visits, extras) in CASES:
        pid = db.add_patient(last_name=last, first_name=first, birth_date=birth, sex=sex,
                             dominant=dom, profession=prof,
                             notes="Patient fictif – données de démonstration")
        start = start0 + timedelta(days=rnd.randint(0, 120))
        surgeon = rnd.choice(FIRST_NAMES_SURGEON)
        surg_day = None
        if proc:
            surg_day = start + timedelta(days=visits[1][0] + 14)
            db.save_intervention(None, pid, JOINT, side, surg_day.isoformat(), proc, surgeon,
                                 None)
        for i, (offset, total) in enumerate(visits):
            vdate = start + timedelta(days=offset)
            if vdate > date.today():
                break
            if i == 0:
                vtype = "Première consultation"
            elif surg_day and vdate < surg_day:
                vtype = "Pré-opératoire"
            elif surg_day:
                vtype = "Post-opératoire"
            else:
                vtype = "Suivi"
            data = _visit(total, rnd.randint(86, 95), rnd, extras, i == 0)
            data["diagnostic"] = diag
            if i == 0 and proc:
                data["indication"] = proc
            db.save_consultation(None, pid, JOINT, vdate.isoformat(), vtype, side, surgeon,
                                 data)
        if data_dir is not None:
            _add_xrays(db, data_dir, pid, db.patient(pid)["code"], last, side)
        n += 1
    return n
