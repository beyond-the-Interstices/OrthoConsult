"""Fenêtre principale : liste des patients et dossier patient."""
import json
import os
import subprocess
import sys
from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QComboBox, QFrame, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
                               QMessageBox, QPushButton, QStackedWidget, QTableWidget,
                               QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from . import db as dbm
from . import export_xlsx, imaging, schemas, security, theme
from .login import ChangePasswordDialog, UsersDialog
from .imaging import ImagingTab
from .chart import EvolutionChart, Sparkline, analyze
from .dialogs import (ConsultationDialog, ExportDialog, InterventionDialog, PatientDialog,
                      banner)
from .widgets import iso_to_fr

JOINT = "epaule"   # seule articulation disponible pour l'instant


def table(headers):
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.verticalHeader().setVisible(False)
    t.setAlternatingRowColors(True)
    t.setShowGrid(False)
    t.setFocusPolicy(Qt.NoFocus)
    t.verticalHeader().setDefaultSectionSize(36)
    t.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    t.horizontalHeader().setStretchLastSection(True)
    return t


def item(text, data=None):
    it = QTableWidgetItem("" if text is None else str(text))
    if data is not None:
        it.setData(Qt.UserRole, data)
    return it


class MainWindow(QMainWindow):
    def __init__(self, db, cfg, data_dir, accounts=None):
        super().__init__()
        self.db, self.cfg, self.data_dir = db, cfg, data_dir
        self.accounts = accounts
        self.schema = schemas.get(JOINT)
        self.joint = JOINT
        self.pid = None
        self.setWindowTitle("OrthoConsult – consultations orthopédiques")
        self.resize(1250, 800)
        self._menus()

        # ---- barre latérale : patients
        left = QFrame(objectName="sidebar")
        left.setFixedWidth(300)
        ll = QVBoxLayout(left)
        ll.setContentsMargins(14, 16, 14, 14)
        ll.setSpacing(10)
        brand = QHBoxLayout()
        brand.addWidget(theme.JointMark(30))
        name = QLabel("OrthoConsult")
        name.setStyleSheet("color:white; font-size:19px; font-weight:700;")
        brand.addWidget(name)
        brand.addStretch()
        ll.addLayout(brand)
        ll.addSpacing(4)
        self.search = QLineEdit(placeholderText="Rechercher un nom ou un code", objectName="search")
        self.search.textChanged.connect(self.refresh_patients)
        self.plist = QListWidget(objectName="plist")
        self.plist.setItemDelegate(theme.PatientDelegate(self.plist))
        self.plist.setMouseTracking(True)
        self.plist.currentItemChanged.connect(self._patient_selected)
        b_new = QPushButton("Nouveau patient", objectName="newPatient")
        b_new.setCursor(Qt.PointingHandCursor)
        b_new.clicked.connect(self.new_patient)
        self.pcount = QLabel()
        self.pcount.setStyleSheet("color:#7F93A1; font-size:12px;")
        ll.addWidget(self.search)
        ll.addWidget(self.plist, 1)
        ll.addWidget(self.pcount)
        ll.addWidget(b_new)

        # ---- zone principale : dossier patient
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(22, 16, 22, 10)
        rl.setSpacing(10)
        if cfg.get("test_banner", True):
            rl.addWidget(banner())
        self.stack = QStackedWidget()
        rl.addWidget(self.stack, 1)

        empty = QWidget()
        el = QVBoxLayout(empty)
        el.setAlignment(Qt.AlignCenter)
        mark = theme.JointMark(72, disc=True)
        el.addWidget(mark, alignment=Qt.AlignCenter)
        t1 = QLabel("Choisissez un patient à gauche")
        t1.setStyleSheet("font-size:20px; font-weight:700;")
        t2 = QLabel("ou créez-en un pour commencer sa première consultation.")
        t2.setStyleSheet(f"color:{theme.INK_SOFT}; font-size:14px;")
        el.addWidget(t1, alignment=Qt.AlignCenter)
        el.addWidget(t2, alignment=Qt.AlignCenter)
        self.stack.addWidget(empty)

        dossier = QWidget()
        dl = QVBoxLayout(dossier)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.addWidget(self._header())
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        dl.addWidget(self.tabs, 1)
        self.tabs.addTab(self._tab_consults(), "Consultations")
        self.tabs.addTab(self._tab_interventions(), "Interventions")
        self.imaging = ImagingTab(self)
        self.tabs.addTab(self.imaging, "Imagerie")
        self.evo_tab = self._tab_evolution()
        self.tabs.addTab(self.evo_tab, "Évolution")
        self.tabs.currentChanged.connect(
            lambda i: self.tabs.widget(i) is self.evo_tab and self.refresh_chart())
        self.stack.addWidget(dossier)

        central = QWidget()
        cl = QHBoxLayout(central)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        cl.addWidget(left)
        cl.addWidget(right, 1)
        self.setCentralWidget(central)
        me = security.user()
        self.statusBar().showMessage(
            (f"Connecté : {me['display']}   ·   " if me else "") +
            ("Données chiffrées" if db.key else f"Base de données : {db.path}"))
        self.refresh_patients()
        self._show_patient()

    def _header(self):
        card = QFrame(objectName="card")
        h = QHBoxLayout(card)
        h.setContentsMargins(16, 12, 16, 12)
        h.setSpacing(14)
        self.avatar = theme.Avatar(56)
        h.addWidget(self.avatar)
        mid = QVBoxLayout()
        mid.setSpacing(6)
        self.h_name = QLabel()
        self.h_name.setStyleSheet("font-size:22px; font-weight:700;")
        mid.addWidget(self.h_name)
        self.chips = QHBoxLayout()
        self.chips.setSpacing(6)
        mid.addLayout(self.chips)
        h.addLayout(mid, 1)
        right = QVBoxLayout()
        right.setSpacing(4)
        right.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.h_spark_title = QLabel()
        self.h_spark_title.setStyleSheet(f"color:{theme.INK_SOFT}; font-size:12px;")
        self.spark = Sparkline()
        self.verdict = QLabel()
        right.addWidget(self.h_spark_title, alignment=Qt.AlignRight)
        right.addWidget(self.spark, alignment=Qt.AlignRight)
        right.addWidget(self.verdict, alignment=Qt.AlignRight)
        h.addLayout(right)
        b_edit = QPushButton("Modifier l'identité")
        b_edit.clicked.connect(self.edit_patient)
        h.addWidget(b_edit, alignment=Qt.AlignTop)
        return card

    # ------------------------------------------------------------------ menus
    def _menus(self):
        m = self.menuBar().addMenu("&Fichier")
        for text, fn, sc in [("Exporter vers Excel…", self.export, "Ctrl+E"),
                             ("Ouvrir le dossier des données", self.open_data_dir, None),
                             (None, None, None),
                             ("Charger des patients fictifs (démo)", self.load_demo, None),
                             (None, None, None),
                             ("Quitter", self.close, "Ctrl+Q")]:
            if text is None:
                m.addSeparator()
                continue
            a = QAction(text, self)
            if sc:
                a.setShortcut(sc)
            a.triggered.connect(fn)
            m.addAction(a)
        if self.accounts is not None:
            s = self.menuBar().addMenu("&Session")
            a = QAction("Verrouiller", self)
            a.setShortcut("Ctrl+L")
            a.triggered.connect(lambda: QApplication.instance()._autolock.lock())
            s.addAction(a)
            a = QAction("Changer mon mot de passe…", self)
            a.triggered.connect(lambda: ChangePasswordDialog(self, self.accounts).exec())
            s.addAction(a)
            if security.is_admin():
                a = QAction("Utilisateurs et code de secours…", self)
                a.triggered.connect(lambda: UsersDialog(self, self.accounts).exec())
                s.addAction(a)
        p = self.menuBar().addMenu("&Patient")
        for text, fn in [("Nouveau patient", self.new_patient),
                         ("Modifier l'identité…", self.edit_patient),
                         ("Supprimer le patient…", self.delete_patient)]:
            a = QAction(text, self)
            a.triggered.connect(fn)
            p.addAction(a)

    # ------------------------------------------------------------------ onglets
    def _tab_consults(self):
        w = QWidget()
        l = QVBoxLayout(w)
        self.ctable = table(["Date", "Type", "Côté", "Délai post-op"] +
                            [t for _, t in self.schema.SUMMARY_COLUMNS] +
                            ["Diagnostic", "Médecin"])
        self.ctable.doubleClicked.connect(self.open_consult)
        l.addWidget(self.ctable)
        row = QHBoxLayout()
        self.b_cnew = QPushButton("Nouvelle consultation")
        self.b_cnew.setProperty("primary", True)
        self.b_cnew.clicked.connect(self.new_consult)
        b_open = QPushButton("Ouvrir")
        b_open.clicked.connect(self.open_consult)
        b_del = QPushButton("Supprimer")
        b_del.setProperty("danger", True)
        b_del.clicked.connect(self.delete_consult)
        row.addWidget(self.b_cnew)
        row.addWidget(b_open)
        row.addStretch()
        row.addWidget(b_del)
        l.addLayout(row)
        return w

    def _tab_interventions(self):
        w = QWidget()
        l = QVBoxLayout(w)
        self.itable = table(["Date", "Côté", "Intervention", "Chirurgien", "Notes"])
        self.itable.doubleClicked.connect(self.edit_interv)
        l.addWidget(self.itable)
        row = QHBoxLayout()
        b = QPushButton("Ajouter une intervention")
        b.setProperty("primary", True)
        b.clicked.connect(self.new_interv)
        b2 = QPushButton("Modifier")
        b2.clicked.connect(self.edit_interv)
        b3 = QPushButton("Supprimer")
        b3.setProperty("danger", True)
        b3.clicked.connect(self.delete_interv)
        row.addWidget(b)
        row.addWidget(b2)
        row.addStretch()
        row.addWidget(b3)
        l.addLayout(row)
        return w

    def _tab_evolution(self):
        w = QWidget()
        l = QVBoxLayout(w)
        row = QHBoxLayout()
        self.metric_box = QComboBox()
        for key, label, hb in self.schema.TRACKABLE:
            self.metric_box.addItem(label, (key, hb))
        self.eside = QComboBox()
        self.eside.addItems(dbm.SIDES)
        self.metric_box.currentIndexChanged.connect(self.refresh_chart)
        self.eside.currentIndexChanged.connect(self.refresh_chart)
        row.addWidget(QLabel("<b>Indicateur</b>"))
        row.addWidget(self.metric_box)
        row.addSpacing(20)
        row.addWidget(QLabel("<b>Côté</b>"))
        row.addWidget(self.eside)
        row.addStretch()
        l.addLayout(row)
        self.chart = EvolutionChart()
        l.addWidget(self.chart, 1)
        self.analysis = QLabel()
        self.analysis.setWordWrap(True)
        self.analysis.setObjectName("analysis")
        l.addWidget(self.analysis)
        self.mcid_src = QLabel()
        self.mcid_src.setStyleSheet(f"color:{theme.INK_SOFT}; font-size:12px;")
        self.mcid_src.setWordWrap(True)
        l.addWidget(self.mcid_src)
        return w

    # ------------------------------------------------------------------ patients
    def refresh_patients(self, *_):
        keep = self.pid
        self.plist.blockSignals(True)
        self.plist.clear()
        rows = self.db.patients(self.search.text())
        for p in rows:
            age = dbm.age_at(p["birth_date"])
            it = QListWidgetItem(f"{p['first_name']} {p['last_name']}")
            it.setData(Qt.UserRole, p["id"])
            it.setData(theme.PatientDelegate.ROLE_NAMES, (p["last_name"], p["first_name"]))
            it.setData(theme.PatientDelegate.ROLE_SUB,
                       f"{p['code']}" + (f"   {age} ans" if age is not None else ""))
            self.plist.addItem(it)
            if p["id"] == keep:
                self.plist.setCurrentItem(it)
        self.plist.blockSignals(False)
        self.pcount.setText(f"{len(rows)} patient" + ("s" if len(rows) > 1 else ""))

    def _patient_selected(self, cur, _prev=None):
        self.pid = cur.data(Qt.UserRole) if cur else None
        self._show_patient()

    def _show_patient(self):
        if self.pid is None:
            self.stack.setCurrentIndex(0)
            self.ctable.setRowCount(0)
            self.itable.setRowCount(0)
            return
        self.stack.setCurrentIndex(1)
        p = self.db.patient(self.pid)
        age = dbm.age_at(p["birth_date"])
        self.avatar.set(theme.initials(p["last_name"], p["first_name"]),
                        theme.avatar_color(p["last_name"] + p["first_name"]))
        self.h_name.setText(f"{p['first_name']} {p['last_name']}")
        while self.chips.count():
            w = self.chips.takeAt(0).widget()
            if w:
                w.deleteLater()
        for text in [p["code"],
                     f"{age} ans" if age is not None else None,
                     f"né(e) le {iso_to_fr(p['birth_date'])}" if p["birth_date"] else None,
                     p["sex"], p["dominant"], p["profession"]]:
            if text:
                self.chips.addWidget(QLabel(text, objectName="chip"))
        self.chips.addStretch()
        self.refresh_consults()
        self.refresh_interventions()
        cons = self.db.consultations(self.pid)
        if cons and cons[-1]["side"]:
            self.eside.blockSignals(True)
            self.eside.setCurrentText(cons[-1]["side"])
            self.eside.blockSignals(False)
        self._refresh_header_trend(cons)
        self.imaging.refresh()
        self.refresh_chart()

    def _refresh_header_trend(self, cons):
        """Mini-courbe du Constant + pastille de verdict dans l'en-tête."""
        side = cons[-1]["side"] if cons else None
        pts = []
        for c in cons:
            if c["side"] != side:
                continue
            d = json.loads(c["data"])
            v = self.schema.compute_derived(d).get("constant_total_hom")
            if v is not None:
                pts.append((date.fromisoformat(c["visit_date"]), v))
        self.spark.set_values([v for _, v in pts])
        if len(pts) < 2:
            self.h_spark_title.setText("")
            self.verdict.setText("")
            self.verdict.setVisible(False)
            return
        self.h_spark_title.setText(f"Constant, épaule {side.lower()}")
        surg = [(date.fromisoformat(i["surg_date"]), i["procedure"])
                for i in self.db.interventions(self.pid) if i["side"] == side]
        mcid = ((self.cfg.get("mcid") or {}).get("constant_total_hom") or {}).get("value")
        ref, _ = analyze(pts, surg, mcid, True)
        delta = pts[-1][1] - pts[ref][1]
        if mcid and delta >= mcid:
            name, txt = "verdictUp", f"▲ {delta:+g} depuis la référence"
        elif mcid and delta <= -mcid:
            name, txt = "verdictDown", f"▼ {delta:+g} depuis la référence"
        else:
            name, txt = "verdictFlat", f"{delta:+g} depuis la référence"
        self.verdict.setObjectName(name)
        self.verdict.setText(txt)
        self.verdict.setVisible(True)
        self.verdict.style().unpolish(self.verdict)
        self.verdict.style().polish(self.verdict)

    def new_patient(self):
        d = PatientDialog(self, self.db)
        if d.exec():
            self.search.clear()
            self.pid = d.saved_id
            self.refresh_patients()
            self._show_patient()

    def edit_patient(self):
        if self.pid is None:
            return
        d = PatientDialog(self, self.db, self.db.patient(self.pid))
        if d.exec():
            self.refresh_patients()
            self._show_patient()

    def delete_patient(self):
        if self.pid is None:
            return
        p = self.db.patient(self.pid)
        r = QMessageBox.question(self, "Supprimer", f"Supprimer définitivement "
                                 f"{p['last_name']} {p['first_name']} et toutes ses "
                                 f"consultations ?", QMessageBox.Yes | QMessageBox.No,
                                 QMessageBox.No)
        if r == QMessageBox.Yes:
            imaging.remove_patient_folder(self.data_dir, p["code"])
            self.db.delete_patient(self.pid)
            self.pid = None
            self.refresh_patients()
            self._show_patient()

    # ------------------------------------------------------------------ consultations
    def refresh_consults(self):
        rows = self.db.consultations(self.pid)
        t = self.ctable
        t.setRowCount(0)
        for c in reversed(rows):
            data = json.loads(c["data"])
            data.update(self.schema.compute_derived(data))
            r = t.rowCount()
            t.insertRow(r)
            vals = [iso_to_fr(c["visit_date"]), c["visit_type"], c["side"],
                    dbm.format_delay(dbm.postop_delay(self.db, c))]
            vals += [data.get(k) for k, _ in self.schema.SUMMARY_COLUMNS]
            vals += [data.get("diagnostic") or data.get("diag_clinique"), c["surgeon"]]
            for i, v in enumerate(vals):
                it = item(v, c["id"] if i == 0 else None)
                if i == 1 and v:
                    it.setText(f"●  {v}")
                    it.setForeground(QColor(theme.VISIT_COLORS.get(v, theme.INK)))
                t.setItem(r, i, it)

    def _selected_id(self, t):
        r = t.currentRow()
        return t.item(r, 0).data(Qt.UserRole) if r >= 0 and t.item(r, 0) else None

    def new_consult(self):
        if self.pid is None:
            return
        d = ConsultationDialog(self, self.db, self.schema, self.db.patient(self.pid),
                               cfg=self.cfg)
        if d.exec():
            self._show_patient()

    def open_consult(self, *_):
        cid = self._selected_id(self.ctable)
        if not cid:
            return
        d = ConsultationDialog(self, self.db, self.schema, self.db.patient(self.pid),
                               self.db.consultation(cid), cfg=self.cfg)
        if d.exec():
            self._show_patient()

    def delete_consult(self):
        cid = self._selected_id(self.ctable)
        if cid and QMessageBox.question(self, "Supprimer", "Supprimer cette consultation ?",
                                        QMessageBox.Yes | QMessageBox.No,
                                        QMessageBox.No) == QMessageBox.Yes:
            self.db.delete_consultation(cid)
            self._show_patient()

    # ------------------------------------------------------------------ interventions
    def refresh_interventions(self):
        t = self.itable
        t.setRowCount(0)
        for i in reversed(self.db.interventions(self.pid)):
            r = t.rowCount()
            t.insertRow(r)
            for c, v in enumerate([iso_to_fr(i["surg_date"]), i["side"], i["procedure"],
                                   i["surgeon"], i["notes"]]):
                t.setItem(r, c, item(v, i["id"] if c == 0 else None))

    def new_interv(self):
        if self.pid is None:
            return
        d = InterventionDialog(self, self.db, self.db.patient(self.pid), JOINT,
                               default_surgeon=self.cfg.get("default_surgeon", ""))
        if d.exec():
            self._after_interv()

    def edit_interv(self, *_):
        iid = self._selected_id(self.itable)
        if not iid:
            return
        row = next(i for i in self.db.interventions(self.pid) if i["id"] == iid)
        d = InterventionDialog(self, self.db, self.db.patient(self.pid), JOINT, row)
        if d.exec():
            self._after_interv()

    def delete_interv(self):
        iid = self._selected_id(self.itable)
        if iid and QMessageBox.question(self, "Supprimer", "Supprimer cette intervention ?",
                                        QMessageBox.Yes | QMessageBox.No,
                                        QMessageBox.No) == QMessageBox.Yes:
            self.db.delete_intervention(iid)
            self._after_interv()

    def _after_interv(self):
        self._show_patient()

    # ------------------------------------------------------------------ évolution
    def refresh_chart(self, *_):
        if self.pid is None:
            return
        key, hb = self.metric_box.currentData()
        side = self.eside.currentText()
        cons = self.db.consultations(self.pid)
        pts = []
        for c in cons:
            if c["side"] != side or c["joint"] != JOINT:
                continue
            data = json.loads(c["data"])
            data.update(self.schema.compute_derived(data))
            v = data.get(key)
            if isinstance(v, (int, float)):
                pts.append((date.fromisoformat(c["visit_date"]), v))
        surg = [(date.fromisoformat(i["surg_date"]), i["procedure"])
                for i in self.db.interventions(self.pid)
                if i["side"] == side and i["joint"] == JOINT]
        m = (self.cfg.get("mcid") or {}).get(key) or {}
        mcid = m.get("value")
        ref, lines = analyze(pts, surg, mcid, hb)
        self.chart.set_data(f"{self.metric_box.currentText()} – épaule {side.lower()}",
                            pts, surg, mcid, hb, ref)
        self.analysis.setText("<br>".join(lines))
        self.mcid_src.setText(
            f"MCID utilisé : {mcid:g} – {m.get('source', '')}. Valeur dépendante de la "
            f"pathologie, modifiable dans config.json." if mcid else
            "Pas de MCID défini pour cet indicateur (ajoutez-le dans config.json si besoin).")

    # ------------------------------------------------------------------ fichier
    def export(self):
        default = self.data_dir / f"export_orthoconsult_{date.today():%Y%m%d}.xlsx"
        d = ExportDialog(self, default)
        if not d.exec():
            return
        path = d.path.text().strip()
        try:
            n = export_xlsx.export(self.db, path, d.ident.isChecked(), d.free.isChecked())
        except PermissionError:
            QMessageBox.critical(self, "Export", "Impossible d'écrire le fichier. Est-il "
                                 "ouvert dans Excel ?")
            return
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "Export", f"Erreur pendant l'export :\n{e}")
            return
        QMessageBox.information(self, "Export", f"{n} consultation(s) exportée(s) vers :\n"
                                f"{path}")

    def open_data_dir(self):
        path = str(self.data_dir)
        try:
            if sys.platform.startswith("win"):
                os.startfile(path)  # noqa: S606
            elif sys.platform == "darwin":
                subprocess.Popen(["open", path])
            else:
                subprocess.Popen(["xdg-open", path])
        except OSError:
            QMessageBox.information(self, "Données", path)

    def load_demo(self):
        from . import demo
        r = QMessageBox.question(self, "Patients fictifs",
                                 "Ajouter une dizaine de patients fictifs (noms « DEMO ») "
                                 "pour tester l'application ?",
                                 QMessageBox.Yes | QMessageBox.No)
        if r == QMessageBox.Yes:
            n = demo.populate(self.db, self.data_dir)
            self.refresh_patients()
            QMessageBox.information(self, "Patients fictifs", f"{n} patients ajoutés.")
