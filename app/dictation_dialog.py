"""Fenêtre de dictée : parler, relire le texte, vérifier ce qui a été compris, remplir."""
import time

from PySide6.QtCore import QThread, QTimer, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QDialog, QHBoxLayout,
                               QHeaderView, QLabel, QPlainTextEdit, QPushButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout)

from . import theme
from .dictation_rules import parse
from .voice_engines import LocalAI, Speech, field_index, merge

EXAMPLE = ("Exemple : « Épaule droite. EVA à 6, douleurs nocturnes. Jobe douloureux, "
           "belly-press négatif. Neer et Hawkins positifs. Élévation antérieure 120, "
           "rotation externe 30, rotation interne L3. Côté sain : élévation 170. Hamada 2. "
           "Diagnostic : rupture du sus-épineux. Indication : réparation de coiffe. »")


class Worker(QThread):
    done = Signal(object, object)       # résultat, erreur

    def __init__(self, fn, *args):
        super().__init__()
        self.fn, self.args = fn, args

    def run(self):
        try:
            self.done.emit(self.fn(*self.args), None)
        except Exception as e:  # noqa: BLE001
            self.done.emit(None, e)


def show_value(meta, v):
    if meta["type"] == "tri":
        return "Positif (+)" if v == "+" else "Négatif (−)"
    if meta["type"] == "check":
        return "Oui" if v else "Non"
    return f"{v}{' ' + meta['suffix'] if meta.get('suffix') else ''}"


class DictationDialog(QDialog):
    def __init__(self, parent, schema, cfg):
        super().__init__(parent)
        self.setWindowTitle("Dicter l'examen")
        self.idx = field_index(schema)
        self.speech = Speech(cfg)
        self.ai = LocalAI(cfg)
        self.result = (None, [])
        self._workers = []

        # ---- micro
        self.mic = QPushButton("●  Appuyer pour dicter")
        self.mic.setCheckable(True)
        self.mic.setMinimumHeight(46)
        self.mic.setStyleSheet(
            f"QPushButton {{ background:{theme.SCRUB}; color:white; border:none;"
            f" border-radius:23px; font-size:15px; font-weight:700; padding:0 22px; }}"
            f"QPushButton:checked {{ background:{theme.SIGNAL}; }}"
            f"QPushButton:disabled {{ background:#B8C4CC; }}")
        self.mic.toggled.connect(self._toggle_mic)
        self.mic_state = QLabel()
        self.mic_state.setWordWrap(True)
        self.mic_state.setStyleSheet(f"color:{theme.INK_SOFT};")
        ok, msg = Speech.check()
        self.mic.setEnabled(ok)
        self.mic_state.setText(msg)
        self._t0 = 0
        self.timer = QTimer(self, interval=250, timeout=self._tick)

        top = QHBoxLayout()
        top.addWidget(self.mic)
        top.addWidget(self.mic_state, 1)

        # ---- texte
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("Le texte dicté apparaît ici. Vous pouvez aussi le taper, "
                                     "le coller ou le corriger avant l'analyse.\n\n" + EXAMPLE)
        self.text.setMinimumHeight(120)

        # ---- IA
        self.use_ai = QCheckBox("Demander aussi à l'IA intégrée (phrases libres – propositions "
                                "à cocher)")
        ai_ok, ai_msg = self.ai.check()
        self.use_ai.setEnabled(ai_ok)
        self.use_ai.setChecked(False)          # plus lent ; à cocher au besoin
        self.ai_state = QLabel(ai_msg)
        self.ai_state.setStyleSheet(f"color:{theme.INK_SOFT}; font-size:12px;")
        self.analyse = QPushButton("Analyser le texte")
        self.analyse.setProperty("primary", True)
        self.analyse.clicked.connect(self.run_analysis)
        arow = QHBoxLayout()
        arow.addWidget(self.use_ai)
        arow.addStretch()
        arow.addWidget(self.analyse)

        # ---- résultats
        self.side_lab = QLabel()
        self.side_lab.setStyleSheet("font-weight:700;")
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["", "Rubrique", "Valeur comprise", "Origine",
                                              "Remarque"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setDefaultSectionSize(30)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.ResizeToContents)
        hh.setStretchLastSection(True)

        self.fill = QPushButton("Remplir le formulaire")
        self.fill.setProperty("primary", True)
        self.fill.setEnabled(False)
        self.fill.clicked.connect(self.accept)
        cancel = QPushButton("Annuler")
        cancel.clicked.connect(self.reject)
        brow = QHBoxLayout()
        note = QLabel("Décochez ce qui est faux. Les champs remplis seront surlignés en jaune "
                      "dans le formulaire jusqu'à la validation.")
        note.setWordWrap(True)
        note.setStyleSheet(f"color:{theme.INK_SOFT};")
        brow.addWidget(note, 1)
        brow.addWidget(cancel)
        brow.addWidget(self.fill)

        lay = QVBoxLayout(self)
        lay.addLayout(top)
        lay.addWidget(self.text)
        lay.addLayout(arow)
        lay.addWidget(self.ai_state)
        lay.addWidget(self.side_lab)
        lay.addWidget(self.table, 1)
        lay.addLayout(brow)
        self.resize(820, 720)

    # ---------------------------------------------------------------- micro
    def _toggle_mic(self, on):
        if on:
            try:
                self.speech.start()
            except Exception as e:  # noqa: BLE001
                self.mic.setChecked(False)
                self.mic_state.setText(f"Impossible d'ouvrir le micro : {e}")
                return
            self._t0 = time.time()
            self.timer.start()
            self.mic.setText("■  Arrêter")
        else:
            self.timer.stop()
            self.mic.setText("●  Appuyer pour dicter")
            audio = self.speech.stop()
            if audio is None or len(audio) < 8000:
                self.mic_state.setText("Enregistrement trop court.")
                return
            self.mic.setEnabled(False)
            self.mic_state.setText("Transcription en cours… (la première fois, le modèle "
                                   "se charge : quelques dizaines de secondes)")
            self._run(self.speech.transcribe, audio, then=self._transcribed)

    def _tick(self):
        s = int(time.time() - self._t0)
        self.mic_state.setText(f"Enregistrement… {s // 60}:{s % 60:02d}  – parlez normalement, "
                               "puis appuyez sur Arrêter.")

    def _transcribed(self, text, err):
        self.mic.setEnabled(True)
        if err:
            self.mic_state.setText(f"Erreur de transcription : {err}")
            return
        cur = self.text.toPlainText().strip()
        self.text.setPlainText((cur + "\n" if cur else "") + (text or ""))
        self.mic_state.setText("Texte prêt. Relisez-le, puis « Analyser le texte ».")
        self.run_analysis()

    # ---------------------------------------------------------------- analyse
    def _run(self, fn, *args, then):
        w = Worker(fn, *args)
        w.done.connect(then)
        w.finished.connect(lambda: self._workers.remove(w) if w in self._workers else None)
        self._workers.append(w)
        w.start()

    def run_analysis(self):
        text = self.text.toPlainText().strip()
        if not text:
            return
        side, rules = parse(text)
        self.result = merge(side, rules, None, self.idx)
        self._show()
        if self.use_ai.isChecked() and self.use_ai.isEnabled():
            self.analyse.setEnabled(False)
            self.ai_state.setText("L'IA locale relit la dictée… (10 à 60 secondes)")
            self._run(self.ai.extract, text, self.idx,
                      then=lambda js, err: self._ai_done(side, rules, js, err))

    def _ai_done(self, side, rules, js, err):
        self.analyse.setEnabled(True)
        if err:
            self.ai_state.setText(f"IA locale indisponible ({err}). Résultat des règles seul.")
            return
        _, rules = parse(self.text.toPlainText().strip())   # copies neuves
        self.result = merge(side, rules, js, self.idx, self.text.toPlainText())
        n = merge.rejected
        self.ai_state.setText("Analyse terminée. Les propositions de l'IA sont décochées : "
                              "cochez celles qui sont justes."
                              + (f" {n} proposition(s) sans preuve dans la dictée ont été "
                                 "écartées." if n else ""))
        self._show()

    def _show(self):
        side, findings = self.result
        self.side_lab.setText(f"Côté compris : {side}" if side else
                              "Côté : non dicté (gardez celui du formulaire)")
        t = self.table
        t.setRowCount(0)
        for f in findings:
            meta = self.idx[f.key]
            r = t.rowCount()
            t.insertRow(r)
            cb = QCheckBox()
            cb.setChecked(f.source not in ("Règle ≠ IA", "IA"))
            t.setCellWidget(r, 0, cb)
            t.setItem(r, 1, QTableWidgetItem(f"{meta['section']} › {meta['label']}"))
            val = QTableWidgetItem(show_value(meta, f.value))
            if meta["type"] == "tri":
                val.setForeground(QColor(theme.SIGNAL if f.value == "+" else theme.CALM))
            t.setItem(r, 2, val)
            src = QTableWidgetItem(f.source)
            if f.source == "Règle ≠ IA":
                src.setForeground(QColor(theme.SIGNAL))
            elif f.source == "IA":
                src.setForeground(QColor("#9A6400"))
            t.setItem(r, 3, src)
            t.setItem(r, 4, QTableWidgetItem(f.note))
            t.item(r, 1).setData(Qt.UserRole, f.key)
        self.fill.setEnabled(bool(findings) or bool(side))
        self.fill.setText(f"Remplir le formulaire ({len(findings)})")

    def accepted_values(self):
        side, findings = self.result
        vals = {}
        for r in range(self.table.rowCount()):
            if self.table.cellWidget(r, 0).isChecked():
                key = self.table.item(r, 1).data(Qt.UserRole)
                vals[key] = next(f.value for f in findings if f.key == key)
        return side, vals

    def reject(self):
        if self.speech.stream:
            self.speech.stop()
        super().reject()
