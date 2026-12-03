"""Export Excel (une ligne par consultation, une colonne par item d'examen)."""
import json
from datetime import date, datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import db as dbm
from . import schemas

HEAD_FILL = PatternFill("solid", fgColor="1F4E79")
HEAD_FONT = Font(color="FFFFFF", bold=True)
FREE_TEXT = ("longtext",)   # histoire, antécédents, imagerie, indication


def _cell_value(ftype, v):
    if v is None:
        return 0 if ftype == "check" else None
    if ftype == "check":
        return 1 if v else 0
    if ftype == "date":
        return date.fromisoformat(v)
    return v


def _sheet(wb, title, headers, rows, widths=None):
    ws = wb.create_sheet(title)
    ws.append(headers)
    for c in ws[1]:
        c.fill, c.font = HEAD_FILL, HEAD_FONT
        c.alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[1].height = 45
    for r in rows:
        ws.append(r)
    for i, h in enumerate(headers, start=1):
        w = (widths or {}).get(h) or min(max(len(str(h)) * 0.9, 9), 28)
        ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            if isinstance(c.value, (date, datetime)):
                c.number_format = "DD/MM/YYYY"
    ws.freeze_panes = "B2" if title != "Lisez-moi" else None
    if rows:
        ws.auto_filter.ref = ws.dimensions
    return ws


def export(db, path, include_identifiers=False, include_free_text=True):
    wb = Workbook()
    wb.remove(wb.active)
    patients = {p["id"]: p for p in db.patients()}
    cons_all = db.consultations()
    ints_all = db.interventions()

    # ---------- Lisez-moi
    ws = wb.create_sheet("Lisez-moi")
    lines = [
        ("Export OrthoConsult", datetime.now().strftime("%d/%m/%Y %H:%M")),
        ("Type d'export", "IDENTIFIANT (noms inclus)" if include_identifiers
         else "Pseudonymisé (codes patients)"),
        ("Texte libre inclus", "oui" if include_free_text else "non"),
        ("Patients", len(patients)),
        ("Consultations", len(cons_all)),
        ("Interventions", len(ints_all)),
        ("Images", len(db.images())),
        ("", ""),
        ("Tests cliniques", "+ = positif, - = négatif, vide = non fait"),
        ("Cases à cocher", "1 = oui, 0 = non / non renseigné"),
        ("Délai post-op", "jours depuis la dernière intervention du même côté"),
        ("Avertissement", "Même pseudonymisées, ces données restent des données de santé "
                          "à caractère personnel (RGPD). Usage réservé à l'équipe de soins / "
                          "au protocole de recherche déclaré."),
    ]
    for a, b in lines:
        ws.append([a, b])
    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 90
    for r in ws.iter_rows(min_row=1, max_col=1):
        r[0].font = Font(bold=True)

    # ---------- Patients
    first_visit = {}
    for c in cons_all:
        first_visit.setdefault(c["patient_id"], c["visit_date"])
    ph = ["Code"] + (["Nom", "Prénom", "Date de naissance"] if include_identifiers else []) + \
         ["Sexe", "Côté dominant", "Âge à la 1re consultation", "Profession"] + \
         (["Notes"] if include_free_text else [])
    prow = []
    for p in patients.values():
        r = [p["code"]]
        if include_identifiers:
            r += [p["last_name"], p["first_name"],
                  date.fromisoformat(p["birth_date"]) if p["birth_date"] else None]
        r += [p["sex"], p["dominant"], dbm.age_at(p["birth_date"], first_visit.get(p["id"])),
              p["profession"]]
        if include_free_text:
            r.append(p["notes"])
        prow.append(r)
    _sheet(wb, "Patients", ph, prow)

    # ---------- Consultations (une feuille par articulation)
    for joint, schema in schemas.SCHEMAS.items():
        fields = [f for f in schema.all_fields()
                  if include_free_text or f[3] not in FREE_TEXT]
        base = ["Code", "N° consultation", "Date", "Type", "Côté", "Médecin", "Âge",
                "Délai post-op (j)"]
        headers = base + [f"{sec} | {lab}" for sec, _, lab, _, _ in fields]
        rows = []
        for c in cons_all:
            if c["joint"] != joint:
                continue
            p = patients[c["patient_id"]]
            data = json.loads(c["data"])
            data.update({k: v for k, v in schema.compute_derived(data).items()
                         if v is not None})
            r = [p["code"], c["id"], date.fromisoformat(c["visit_date"]), c["visit_type"],
                 c["side"], c["surgeon"], dbm.age_at(p["birth_date"], c["visit_date"]),
                 dbm.postop_delay(db, c)]
            r += [_cell_value(ft, data.get(k)) for _, k, _, ft, _ in fields]
            rows.append(r)
        _sheet(wb, f"Consult. {schema.JOINT_LABEL}"[:31], headers, rows)

    # ---------- Interventions
    ih = ["Code", "Articulation", "Date", "Côté", "Intervention", "Chirurgien"] + \
         (["Notes"] if include_free_text else [])
    irow = []
    for i in ints_all:
        r = [patients[i["patient_id"]]["code"], schemas.get(i["joint"]).JOINT_LABEL,
             date.fromisoformat(i["surg_date"]), i["side"], i["procedure"], i["surgeon"]]
        if include_free_text:
            r.append(i["notes"])
        irow.append(r)
    _sheet(wb, "Interventions", ih, irow, widths={"Intervention": 36})

    # ---------- Imagerie
    gh = ["Code", "Date", "Côté", "Type d'image", "N° consultation liée", "Fichier"]
    grow = [[patients[g["patient_id"]]["code"], date.fromisoformat(g["img_date"]), g["side"],
             g["kind"], g["consultation_id"], g["rel_path"]] for g in db.images()]
    _sheet(wb, "Imagerie", gh, grow, widths={"Fichier": 40, "Type d'image": 22})

    # ---------- Dictionnaire
    drows = []
    for joint, schema in schemas.SCHEMAS.items():
        for sec, key, lab, ft, opts in schema.all_fields():
            drows.append([schema.JOINT_LABEL, sec, lab, key, ft,
                          " / ".join(opts) if opts else ""])
    _sheet(wb, "Dictionnaire", ["Articulation", "Section", "Item", "Clé", "Type",
                                "Valeurs possibles"], drows,
           widths={"Section": 24, "Item": 34, "Clé": 22, "Valeurs possibles": 50})

    wb.save(path)
    return len(cons_all)
