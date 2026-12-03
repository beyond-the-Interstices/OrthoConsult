"""Fenêtres de saisie : patient, consultation, intervention, export."""
from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
                               QFormLayout, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QMessageBox, QPlainTextEdit, QPushButton, QScrollArea,
                               QVBoxLayout, QWidget)

from . import db as dbm
from . import theme
from .widgets import DateField, SectionForm

BANNER_TEXT = ("Mode test : patients fictifs uniquement, pas de vrais patients avant "
               "l'accord du DPO et de la DSI.")

INTERVENTIONS_EPAULE = [
    "Réparation de coiffe arthroscopique", "Acromioplastie", "Ténotomie du long biceps",
    "Ténodèse du long biceps", "Butée coracoïdienne (Latarjet)", "Bankart arthroscopique",
    "Remplissage de Hill-Sachs","Prothèse totale anatomique",
    "Prothèse totale inversée", "Hémi-arthroplastie", "Ostéosynthèse humérus proximal",
    "Exérèse de calcification", "Arthrolyse", "Résection du bout distal de la clavicule",
    "Stabilisation acromio-claviculaire", "Transfert tendineux", "Reprise de prothèse",
]


def banner():
    lab = QLabel(BANNER_TEXT, objectName="banner")
    lab.setAlignment(Qt.AlignCenter)
    return lab


# ====================================================================== patient
class PatientDialog(QDialog):
    def __init__(self, parent, db, patient=None):
        super().__init__(parent)
        self.db, self.patient = db, patient
        self.setWindowTitle("Patient")
        form = QFormLayout()
        self.code = QLabel(patient["code"] if patient else db.next_code())
        self.last = QLineEdit()
        self.first = QLineEdit()
        self.birth = DateField()
        self.sex = QComboBox()
        self.sex.addItems([""] + dbm.SEXES)
        self.dom = QComboBox()
        self.dom.addItems(["", "Droitier", "Gaucher", "Ambidextre"])
        self.prof = QLineEdit()
        self.notes = QPlainTextEdit()
        self.notes.setFixedHeight(60)
        for lab, w in [("Code", self.code), ("Nom *", self.last), ("Prénom *", self.first),
                       ("Date de naissance", self.birth), ("Sexe", self.sex),
                       ("Côté dominant", self.dom), ("Profession", self.prof),
                       ("Notes", self.notes)]:
            form.addRow(lab, w)
        if patient:
            self.last.setText(patient["last_name"])
            self.first.setText(patient["first_name"])
            self.birth.setValue(patient["birth_date"])
            self.sex.setCurrentText(patient["sex"] or "")
            self.dom.setCurrentText(patient["dominant"] or "")
            self.prof.setText(patient["profession"] or "")
            self.notes.setPlainText(patient["notes"] or "")
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.save)
        bb.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(bb)
        self.resize(420, 0)
        self.saved_id = None

    def save(self):
        if not self.last.text().strip() or not self.first.text().strip():
            QMessageBox.warning(self, "Patient", "Nom et prénom sont obligatoires.")
            return
        if not self.birth.is_valid():
            QMessageBox.warning(self, "Patient", "Date de naissance invalide (jj/mm/aaaa).")
            return
        vals = dict(last_name=self.last.text().strip().upper(),
                    first_name=self.first.text().strip().title(),
                    birth_date=self.birth.value(), sex=self.sex.currentText() or None,
                    dominant=self.dom.currentText() or None,
                    profession=self.prof.text().strip() or None,
                    notes=self.notes.toPlainText().strip() or None)
        if self.patient:
            self.db.update_patient(self.patient["id"], **vals)
            self.saved_id = self.patient["id"]
        else:
            self.saved_id = self.db.add_patient(**vals)
        self.accept()


# ================================================================= consultation
class ConsultationDialog(QDialog):
    def __init__(self, parent, db, schema, patient, cons=None, cfg=None):
        super().__init__(parent)
        self.db, self.schema, self.patient, self.cons = db, schema, patient, cons
        self.cfg = cfg or {}
        age = dbm.age_at(patient["birth_date"])
        self.setWindowTitle(f"{schema.JOINT_LABEL} – {patient['last_name']} "
                            f"{patient['first_name']} ({patient['code']})")
        self.setWindowFlag(Qt.WindowMaximizeButtonHint, True)

        # ---- en-tête
        head = QHBoxLayout()
        head.setSpacing(8)
        av = theme.Avatar(40)
        av.set(theme.initials(patient["last_name"], patient["first_name"]),
               theme.avatar_color(patient["last_name"] + patient["first_name"]))
        head.addWidget(av)
        title = QLabel(f"{patient['first_name']} {patient['last_name']}")
        title.setStyleSheet("font-size:18px; font-weight:700;")
        head.addWidget(title)
        for text in [patient["code"], f"{age} ans" if age is not None else None,
                     patient["sex"], patient["dominant"]]:
            if text:
                head.addWidget(QLabel(text, objectName="chip"))
        head.addStretch()
        self.vdate = DateField()
        self.vtype = QComboBox()
        self.vtype.addItems(dbm.VISIT_TYPES)
        self.side = QComboBox()
        self.side.addItems([""] + dbm.SIDES)
        self.surgeon = QLineEdit()
        self.surgeon.setFixedWidth(170)
        for lab, w in [("Date", self.vdate), ("Type", self.vtype), ("Côté", self.side),
                       ("Médecin", self.surgeon)]:
            head.addWidget(QLabel(f"<b>{lab}</b>"))
            head.addWidget(w)
        self.btn_dictate = QPushButton("🎙  Dicter")
        self.btn_dictate.setProperty("primary", True)
        self.btn_dictate.setToolTip("Dicter l'examen : le formulaire se remplit, vous vérifiez.")
        self.btn_dictate.clicked.connect(self.dictate)
        head.addSpacing(8)
        head.addWidget(self.btn_dictate)

        # ---- formulaire en colonnes
        self.form = SectionForm(schema)
        cols = {}
        body = QWidget()
        hl = QHBoxLayout(body)
        hl.setAlignment(Qt.AlignTop)
        for col, box in self.form.boxes:
            if col not in cols:
                v = QVBoxLayout()
                v.setAlignment(Qt.AlignTop)
                cols[col] = v
            cols[col].addWidget(box)
        for c in sorted(cols):
            cols[c].addStretch()
            w = QWidget()
            w.setLayout(cols[c])
            w.setMinimumWidth(300)
            hl.addWidget(w, 1)
        scroll = QScrollArea()
        scroll.setWidget(body)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        bb = QDialogButtonBox()
        self.btn_save = bb.addButton("Valider", QDialogButtonBox.AcceptRole)
        bb.addButton("Annuler", QDialogButtonBox.RejectRole)
        self.btn_save.setProperty("primary", True)
        bb.accepted.connect(self.save)
        bb.rejected.connect(self.reject)
        QShortcut(QKeySequence.Save, self, activated=self.save)

        lay = QVBoxLayout(self)
        if self.cfg.get("test_banner", True):
            lay.addWidget(banner())
        lay.addLayout(head)
        lay.addWidget(scroll, 1)
        hint = QLabel(f"Tests cliniques : <b style='color:{theme.SIGNAL}'>+</b> positif, "
                      f"<b style='color:{theme.CALM}'>−</b> négatif, rien = non fait. "
                      "Ctrl+S pour valider.")
        hint.setStyleSheet(f"color:{theme.INK_SOFT};")
        bl = QHBoxLayout()
        bl.addWidget(hint)
        bl.addStretch()
        bl.addWidget(bb)
        lay.addLayout(bl)
        self.resize(1450, 900)

        # ---- valeurs
        if cons:
            self.vdate.setValue(cons["visit_date"])
            self.vtype.setCurrentText(cons["visit_type"] or "")
            self.side.setCurrentText(cons["side"] or "")
            self.surgeon.setText(cons["surgeon"] or "")
            import json
            self.form.set_values(json.loads(cons["data"]))
        else:
            self.vdate.setValue(date.today().isoformat())
            prev = db.consultations(patient["id"])
            if prev:
                last = prev[-1]
                self.side.setCurrentText(last["side"] or "")
                self.surgeon.setText(last["surgeon"] or "")
                self.vtype.setCurrentText("Suivi")
            else:
                self.surgeon.setText(self.cfg.get("default_surgeon", ""))
            self.form.set_values({})
        self._initial = self._snapshot()
        self.saved_id = None

    def dictate(self):
        from .dictation_dialog import DictationDialog
        dlg = DictationDialog(self, self.schema, self.cfg)
        if not dlg.exec():
            return
        side, vals = dlg.accepted_values()
        if side:
            self.side.setCurrentText(side)
        for key, v in vals.items():
            a = self.form.fields.get(key)
            if not a:
                continue
            if a.type == "longtext" and a.get():
                v = a.get() + "\n" + v           # on ajoute, on n'écrase pas
            a.set(v)
        self.form.refresh_computed()
        self.form.mark_dictated(list(vals))

    def _snapshot(self):
        return (self.vdate.text(), self.vtype.currentText(), self.side.currentText(),
                self.surgeon.text(), repr(sorted(self.form.values().items())))

    def save(self):
        if not self.vdate.value():
            QMessageBox.warning(self, "Consultation", "Date de consultation obligatoire "
                                "(jj/mm/aaaa).")
            return
        if not self.side.currentText():
            QMessageBox.warning(self, "Consultation", "Indiquez le côté examiné.")
            return
        bad = self.form.invalid_dates()
        if bad:
            QMessageBox.warning(self, "Consultation", "Certaines dates sont invalides "
                                "(surlignées en rouge).")
            return
        self.form.clear_marks()
        self.saved_id = self.db.save_consultation(
            self.cons["id"] if self.cons else None, self.patient["id"], self.schema.JOINT_ID,
            self.vdate.value(), self.vtype.currentText(), self.side.currentText(),
            self.surgeon.text().strip() or None, self.form.values())
        self._initial = self._snapshot()
        self.accept()

    def reject(self):
        if self._snapshot() != self._initial:
            r = QMessageBox.question(self, "Modifications non enregistrées",
                                     "Quitter sans enregistrer les modifications ?",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                return
        super().reject()


# ================================================================= intervention
class InterventionDialog(QDialog):
    def __init__(self, parent, db, patient, joint, interv=None, default_surgeon=""):
        super().__init__(parent)
        self.db, self.patient, self.joint, self.interv = db, patient, joint, interv
        self.setWindowTitle("Intervention")
        form = QFormLayout()
        self.d = DateField()
        self.side = QComboBox()
        self.side.addItems([""] + dbm.SIDES)
        self.proc = QComboBox()
        self.proc.setEditable(True)
        self.proc.addItems([""] + INTERVENTIONS_EPAULE)
        self.proc.setMinimumWidth(320)
        self.surgeon = QLineEdit(default_surgeon)
        self.notes = QPlainTextEdit()
        self.notes.setFixedHeight(70)
        for lab, w in [("Date *", self.d), ("Côté *", self.side), ("Intervention *", self.proc),
                       ("Chirurgien", self.surgeon), ("Notes", self.notes)]:
            form.addRow(lab, w)
        if interv:
            self.d.setValue(interv["surg_date"])
            self.side.setCurrentText(interv["side"] or "")
            self.proc.setCurrentText(interv["procedure"])
            self.surgeon.setText(interv["surgeon"] or "")
            self.notes.setPlainText(interv["notes"] or "")
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.save)
        bb.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(bb)

    def save(self):
        if not self.d.value() or not self.side.currentText() or \
                not self.proc.currentText().strip():
            QMessageBox.warning(self, "Intervention", "Date, côté et intervention sont "
                                "obligatoires.")
            return
        self.db.save_intervention(self.interv["id"] if self.interv else None,
                                  self.patient["id"], self.joint, self.side.currentText(),
                                  self.d.value(), self.proc.currentText().strip(),
                                  self.surgeon.text().strip() or None,
                                  self.notes.toPlainText().strip() or None)
        self.accept()


# ======================================================================= export
class ExportDialog(QDialog):
    def __init__(self, parent, default_path):
        super().__init__(parent)
        self.setWindowTitle("Exporter vers Excel")
        lay = QVBoxLayout(self)
        info = QLabel("Par défaut, l'export est <b>pseudonymisé</b> : chaque patient est "
                      "identifié par son code (P0001…), sans nom ni date de naissance "
                      "(l'âge est calculé à chaque consultation).<br><br>"
                      "Attention : un fichier pseudonymisé reste une donnée de santé "
                      "personnelle. Ne pas l'envoyer par messagerie personnelle ni le "
                      "copier sur une clé USB non chiffrée.")
        info.setWordWrap(True)
        lay.addWidget(info)
        self.ident = QCheckBox("Inclure nom, prénom et date de naissance (déconseillé)")
        self.free = QCheckBox("Inclure les champs de texte libre (histoire, antécédents, "
                              "notes…) – peuvent contenir des informations identifiantes")
        self.free.setChecked(True)
        self.ident.toggled.connect(self._warn)
        lay.addWidget(self.ident)
        lay.addWidget(self.free)
        row = QHBoxLayout()
        self.path = QLineEdit(str(default_path))
        b = QPushButton("Parcourir…")
        b.clicked.connect(self._browse)
        row.addWidget(self.path, 1)
        row.addWidget(b)
        lay.addLayout(row)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Exporter")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.resize(560, 0)

    def _warn(self, on):
        if on:
            QMessageBox.warning(self, "Données identifiantes",
                                "Le fichier contiendra les noms et dates de naissance. "
                                "Il ne doit pas quitter l'ordinateur ou le réseau de "
                                "l'hôpital.")

    def _browse(self):
        p, _ = QFileDialog.getSaveFileName(self, "Enregistrer l'export", self.path.text(),
                                           "Classeur Excel (*.xlsx)")
        if p:
            self.path.setText(p if p.lower().endswith(".xlsx") else p + ".xlsx")
