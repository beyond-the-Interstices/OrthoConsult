"""Champs de saisie et construction automatique des formulaires."""
import re
from datetime import date

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDoubleValidator, QIntValidator
from . import theme
from PySide6.QtWidgets import (QCheckBox, QComboBox, QGridLayout, QGroupBox, QHBoxLayout,
                               QLabel, QLineEdit, QPlainTextEdit, QToolButton, QWidget)


# ---------------------------------------------------------------- dates
def iso_to_fr(iso):
    if not iso:
        return ""
    y, m, d = iso.split("-")
    return f"{d}/{m}/{y}"


def fr_to_iso(text):
    m = re.fullmatch(r"\s*(\d{1,2})/(\d{1,2})/(\d{4})\s*", text or "")
    if not m:
        return None
    try:
        return date(int(m[3]), int(m[2]), int(m[1])).isoformat()
    except ValueError:
        return None


class DateField(QLineEdit):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.setPlaceholderText("jj/mm/aaaa")
        self.setFixedWidth(95)
        self.textChanged.connect(self._check)
        self.textChanged.connect(self.changed)

    def _check(self, t):
        bad = bool(t.strip()) and fr_to_iso(t) is None
        self.setStyleSheet("background:#fde2e2;" if bad else "")

    def value(self):
        return fr_to_iso(self.text())

    def is_valid(self):
        return not self.text().strip() or self.value() is not None

    def setValue(self, iso):
        self.setText(iso_to_fr(iso))


# ---------------------------------------------------------------- nombres
class NumberField(QWidget):
    changed = Signal()

    def __init__(self, kind="int", minimum=None, maximum=None, suffix=""):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(3)
        self.edit = QLineEdit()
        self.edit.setFixedWidth(55)
        self.edit.setAlignment(Qt.AlignRight)
        self.kind = kind
        lo = -100000 if minimum is None else minimum
        hi = 100000 if maximum is None else maximum
        if kind == "int":
            self.edit.setValidator(QIntValidator(lo, hi))
        else:
            v = QDoubleValidator(lo, hi, 2)
            v.setNotation(QDoubleValidator.StandardNotation)
            self.edit.setValidator(v)
        self.range = (lo, hi)
        lay.addWidget(self.edit)
        if suffix:
            s = QLabel(suffix)
            s.setStyleSheet("color:#666;")
            lay.addWidget(s)
        lay.addStretch()
        self.edit.textChanged.connect(self.changed)

    def value(self):
        t = self.edit.text().strip().replace(",", ".")
        if not t or t in ("-", "."):
            return None
        try:
            v = int(t) if self.kind == "int" else float(t)
        except ValueError:
            return None
        lo, hi = self.range
        return v if lo <= v <= hi else None

    def setValue(self, v):
        if v is None:
            self.edit.clear()
        elif self.kind == "int":
            self.edit.setText(str(int(v)))
        else:
            self.edit.setText(f"{v:g}".replace(".", ","))


# ---------------------------------------------------------------- test clinique +/−
class TriState(QWidget):
    """Deux boutons : + (positif, rouge) / − (négatif, vert). Rien = non fait."""
    changed = Signal()
    STYLE = f"""
    QToolButton {{border:1px solid #C9D3DA; border-radius:11px; background:#fff;
                 min-width:24px; min-height:22px; font-weight:bold; color:#7B8A95;}}
    QToolButton:hover {{border-color:#8FA1AD;}}
    QToolButton#pos:checked {{background:{theme.SIGNAL}; color:white; border-color:{theme.SIGNAL};}}
    QToolButton#neg:checked {{background:{theme.CALM}; color:white; border-color:{theme.CALM};}}
    """

    def __init__(self):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        self.pos = QToolButton(text="+", objectName="pos", checkable=True)
        self.neg = QToolButton(text="−", objectName="neg", checkable=True)
        self.pos.setToolTip("Positif")
        self.neg.setToolTip("Négatif")
        for b in (self.pos, self.neg):
            b.setFocusPolicy(Qt.NoFocus)
            lay.addWidget(b)
        self.setStyleSheet(self.STYLE)
        self.pos.toggled.connect(lambda on: on and self.neg.setChecked(False))
        self.neg.toggled.connect(lambda on: on and self.pos.setChecked(False))
        self.pos.toggled.connect(self.changed)
        self.neg.toggled.connect(self.changed)

    def value(self):
        return "+" if self.pos.isChecked() else "-" if self.neg.isChecked() else None

    def setValue(self, v):
        self.pos.setChecked(v == "+")
        self.neg.setChecked(v == "-")


# ---------------------------------------------------------------- constructeur
class FieldAdapter:
    """Interface commune get/set pour tous les types de champs."""

    def __init__(self, ftype, widget):
        self.type, self.widget = ftype, widget

    def get(self):
        w, t = self.widget, self.type
        if t in ("int", "float", "date", "tri"):
            return w.value()
        if t == "check":
            return w.isChecked()
        if t == "choice":
            return w.currentText() or None
        if t == "text":
            return w.text().strip() or None
        if t == "longtext":
            return w.toPlainText().strip() or None

    def set(self, v):
        w, t = self.widget, self.type
        if t in ("int", "float", "date", "tri"):
            w.setValue(v)
        elif t == "check":
            w.setChecked(bool(v))
        elif t == "choice":
            i = w.findText(v) if v else 0
            w.setCurrentIndex(max(i, 0))
        elif t == "text":
            w.setText(v or "")
        elif t == "longtext":
            w.setPlainText(v or "")


def make_widget(f):
    t = f["type"]
    if t in ("int", "float"):
        w = NumberField(t, f.get("min"), f.get("max"), f.get("suffix", ""))
    elif t == "date":
        w = DateField()
    elif t == "tri":
        w = TriState()
    elif t == "check":
        w = QCheckBox()
    elif t == "choice":
        w = QComboBox()
        w.addItems([""] + list(f["options"]))
        w.setMinimumWidth(70)
    elif t == "text":
        w = QLineEdit()
    elif t == "longtext":
        w = QPlainTextEdit()
        w.setFixedHeight(54)
    else:
        raise ValueError(t)
    return w


def change_signal(w):
    for name in ("changed", "textChanged", "toggled", "currentIndexChanged"):
        if hasattr(w, name):
            return getattr(w, name)


class SectionForm:
    """Construit les QGroupBox d'un schéma et lit/écrit les valeurs (dict)."""

    def __init__(self, schema):
        self.schema = schema
        self.fields = {}          # key -> FieldAdapter
        self.labels = {}          # key -> QLabel (pour surligner les champs dictés)
        self.computed = {}        # key -> QLabel
        self.boxes = []           # (col, QGroupBox)
        for s in schema.SECTIONS:
            box = QGroupBox(s["title"])
            box.setProperty("cat", theme.SECTION_CATEGORY.get(s["id"], "hist"))
            grid = QGridLayout(box)
            grid.setHorizontalSpacing(8)
            grid.setVerticalSpacing(3)
            if s.get("type") == "table":
                self._build_table(s, grid)
            else:
                self._build_list(s, grid)
            self.boxes.append((s["col"], box))
        for a in self.fields.values():
            change_signal(a.widget).connect(self.refresh_computed)

    def _build_list(self, s, grid):
        for r, f in enumerate(s["fields"]):
            w = make_widget(f)
            self.fields[f["key"]] = FieldAdapter(f["type"], w)
            if f["type"] == "longtext":
                lab = QLabel(f["label"])
                self.labels[f["key"]] = lab
                grid.addWidget(lab, r * 2, 0, 1, 2)
                grid.addWidget(w, r * 2 + 1, 0, 1, 2)
            else:
                lab = QLabel(f["label"])
                self.labels[f["key"]] = lab
                grid.addWidget(lab, r * 2, 0)
                grid.addWidget(w, r * 2, 1, alignment=Qt.AlignLeft)
        grid.setColumnStretch(0, 1)

    def _build_table(self, s, grid):
        for c, (_, title) in enumerate(s["columns"]):
            h = QLabel(f"<b>{title}</b>")
            grid.addWidget(h, 0, c + 1)
        for r, row in enumerate(s["rows"], start=1):
            lab = QLabel(row["label"])
            grid.addWidget(lab, r, 0)
            for c, (ck, _) in enumerate(s["columns"]):
                self.labels[f"{row['key']}_{ck}"] = lab
                w = make_widget({**row, "suffix": row.get("suffix", "")})
                self.fields[f"{row['key']}_{ck}"] = FieldAdapter(row["type"], w)
                grid.addWidget(w, r, c + 1)
        r = len(s["rows"]) + 1
        if s.get("computed"):
            grid.addWidget(QLabel("<b>Total (/100)</b>"), r, 0)
            self.meters = {}
            for c, key in enumerate(["constant_total_hom", "constant_total_con"]):
                lab = QLabel("—")
                lab.setStyleSheet(f"font-weight:700; font-size:18px; color:{theme.INK};")
                self.computed[key] = lab
                grid.addWidget(lab, r, c + 1)
                m = theme.ScoreMeter()
                self.meters[key] = m
                grid.addWidget(m, r + 1, c + 1)
            grid.addWidget(QLabel("Ratio homo / contro"), r + 2, 0, 1, 1)
            lab = QLabel("—")
            lab.setStyleSheet(f"font-weight:700; color:{theme.SCRUB};")
            self.computed["constant_ratio"] = lab
            grid.addWidget(lab, r + 2, 1, 1, 2)
        grid.setColumnStretch(0, 1)

    def values(self):
        d = {k: a.get() for k, a in self.fields.items()}
        d = {k: v for k, v in d.items() if v not in (None, False, "")}
        d.update({k: v for k, v in self.schema.compute_derived(d).items() if v is not None})
        return d

    def set_values(self, data):
        for k, a in self.fields.items():
            a.set(data.get(k))
        self.refresh_computed()

    def refresh_computed(self, *_):
        if not self.computed:
            return
        vals = {k: a.get() for k, a in self.fields.items()}
        der = self.schema.compute_derived(vals)
        for k, lab in self.computed.items():
            v = der.get(k)
            lab.setText("—" if v is None else (f"{v} %" if k == "constant_ratio" else str(v)))
            if k in getattr(self, "meters", {}):
                self.meters[k].set_value(v)

    def mark_dictated(self, keys):
        """Surligne en jaune les champs remplis par la dictée, jusqu'à validation."""
        for k in keys:
            lab = self.labels.get(k)
            if lab:
                lab.setStyleSheet("background:#FFE9A8; border-radius:4px; padding:0 4px;")
                lab.setToolTip("Rempli par la dictée – à vérifier")

    def clear_marks(self):
        for lab in self.labels.values():
            lab.setStyleSheet("")
            lab.setToolTip("")

    def invalid_dates(self):
        return [k for k, a in self.fields.items()
                if a.type == "date" and not a.widget.is_valid()]
