"""Apparence : palette, styles et petits éléments dessinés (logo, avatars)."""
import hashlib

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPalette, QPen
from PySide6.QtWidgets import QStyle, QStyledItemDelegate, QWidget

# ------------------------------------------------------------------ palette
PAPER = "#F2F5F7"      # fond clinique
CARD = "#FFFFFF"
INK = "#1C2B36"        # ardoise (barre latérale, titres)
INK_SOFT = "#5B6B77"
LINE = "#DCE3E8"
SCRUB = "#1F7A8C"      # bleu-vert de tenue de bloc (accent)
SCRUB_DARK = "#165B69"
FILM = "#0D1922"       # négatoscope
BONE = "#E6EFF3"
GLOW = "#7FD3EA"
SIGNAL = "#D64545"     # test positif
CALM = "#2E9E6A"       # test négatif
AMBER = "#F2B33D"

AVATAR_COLORS = ["#1F7A8C", "#7A5CC2", "#C2603A", "#2E8B57", "#B0457B", "#3D6FB6",
                 "#8A7A2E", "#4E8C8C"]

# catégorie de chaque section du formulaire -> couleur du liseré
SECTION_CATEGORY = {
    "contexte": "hist", "histoire": "hist", "motifs": "hist", "douleur": "hist",
    "traitements": "hist",
    "inspection": "exam", "palpation": "exam", "conflit": "exam", "biceps": "exam",
    "coiffe": "exam", "mobilite": "exam", "instabilite": "exam",
    "radio": "img", "imagerie": "img", "bio": "img",
    "constant": "score", "scores": "score", "conclusion": "concl",
}
CATEGORY_COLOR = {"hist": "#8A9AA6", "exam": SCRUB, "img": "#3D6FB6", "score": AMBER,
                  "concl": INK}

VISIT_COLORS = {"Première consultation": "#3D6FB6", "Suivi": SCRUB,
                "Pré-opératoire": "#C2603A", "Post-opératoire": "#7A5CC2"}

FONT_FAMILIES = ["Inter", "Segoe UI", "SF Pro Text", "Helvetica Neue", "Arial"]

QSS = f"""
* {{ font-size: 13px; color: {INK}; }}
QMainWindow, QDialog {{ background: {PAPER}; }}
QToolTip {{ background: {INK}; color: white; border: none; padding: 4px 6px; }}

/* ---------- barre latérale ---------- */
QFrame#sidebar {{ background: {INK}; }}
QFrame#sidebar QLabel {{ color: #C9D5DD; }}
QLineEdit#search {{ background: #26394A; color: white; border: 1px solid #33495C;
    border-radius: 9px; padding: 7px 10px; }}
QLineEdit#search:focus {{ border-color: {GLOW}; }}
QListWidget#plist {{ background: transparent; border: none; outline: none; }}
QPushButton#newPatient {{ background: {SCRUB}; color: white; border: none;
    border-radius: 9px; padding: 10px; font-weight: 600; }}
QPushButton#newPatient:hover {{ background: #2590A4; }}

/* ---------- boutons ---------- */
QPushButton {{ background: {CARD}; border: 1px solid {LINE}; border-radius: 8px;
    padding: 6px 14px; }}
QPushButton:hover {{ border-color: {SCRUB}; color: {SCRUB}; }}
QPushButton:focus {{ border-color: {SCRUB}; }}
QPushButton[primary="true"] {{ background: {SCRUB}; color: white; border: none;
    font-weight: 600; padding: 7px 16px; }}
QPushButton[primary="true"]:hover {{ background: {SCRUB_DARK}; color: white; }}
QPushButton[danger="true"]:hover {{ border-color: {SIGNAL}; color: {SIGNAL}; }}

/* ---------- champs ---------- */
QLineEdit, QPlainTextEdit, QComboBox {{ background: {CARD}; border: 1px solid {LINE};
    border-radius: 6px; padding: 3px 6px; selection-background-color: {SCRUB}; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border-color: {SCRUB}; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid #B8C4CC;
    border-radius: 4px; background: white; }}
QCheckBox::indicator:checked {{ background: {SCRUB}; border-color: {SCRUB}; }}

/* ---------- onglets ---------- */
QTabWidget::pane {{ border: none; background: transparent; top: -1px; }}
QTabBar::tab {{ background: transparent; border: none; padding: 9px 16px;
    color: {INK_SOFT}; font-weight: 600; border-bottom: 3px solid transparent; }}
QTabBar::tab:selected {{ color: {INK}; border-bottom: 3px solid {SCRUB}; }}
QTabBar::tab:hover {{ color: {SCRUB}; }}

/* ---------- tableaux ---------- */
QTableWidget {{ background: {CARD}; border: 1px solid {LINE}; border-radius: 10px;
    gridline-color: transparent; alternate-background-color: #F7F9FA;
    selection-background-color: #D8EEF2; selection-color: {INK}; }}
QHeaderView::section {{ background: {CARD}; border: none; border-bottom: 1px solid {LINE};
    padding: 8px 6px; color: {INK_SOFT}; font-weight: 600; }}

/* ---------- cartes / sections du formulaire ---------- */
QFrame#card {{ background: {CARD}; border: 1px solid {LINE}; border-radius: 12px; }}
QGroupBox {{ background: {CARD}; border: 1px solid {LINE}; border-left: 4px solid #8A9AA6;
    border-radius: 8px; margin-top: 16px; padding: 10px 8px 6px 8px; font-weight: 600; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 6px; padding: 0 4px;
    color: {INK}; font-size: 14px; }}
""" + "".join(
    f'QGroupBox[cat="{k}"] {{ border-left: 4px solid {v}; }}\n'
    for k, v in CATEGORY_COLOR.items()) + f"""
QLabel#chip {{ background: #E5EEF2; color: {INK}; border-radius: 10px; padding: 2px 10px;
    max-height: 22px; }}
QLabel#verdictUp {{ background: #DDF3E8; color: #1D6B47; border-radius: 10px;
    padding: 3px 10px; font-weight: 600; }}
QLabel#verdictDown {{ background: #FBE3E3; color: #9B2C2C; border-radius: 10px;
    padding: 3px 10px; font-weight: 600; }}
QLabel#verdictFlat {{ background: #EEF1F3; color: {INK_SOFT}; border-radius: 10px;
    padding: 3px 10px; font-weight: 600; }}
QLabel#banner {{ background: #FFF4DA; color: #7A5700; border: 1px solid #F3D58A;
    border-radius: 8px; padding: 6px; font-weight: 600; }}
QLabel#analysis {{ background: {CARD}; border: 1px solid {LINE}; border-radius: 10px;
    padding: 10px 12px; font-size: 13px; }}
QScrollArea {{ background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QStatusBar {{ color: {INK_SOFT}; }}
QMenuBar {{ background: {PAPER}; }}
"""


def apply(app):
    f = QFont()
    f.setFamilies(FONT_FAMILIES)
    f.setPointSizeF(10)
    app.setFont(f)
    pal = app.palette()
    pal.setColor(QPalette.Highlight, QColor(SCRUB))
    app.setPalette(pal)
    app.setStyleSheet(QSS)


def avatar_color(key):
    h = int(hashlib.md5(key.encode()).hexdigest()[:6], 16)
    return QColor(AVATAR_COLORS[h % len(AVATAR_COLORS)])


def initials(last, first):
    last = (last or "").replace("DEMO-", "")
    return ((first or "?")[:1] + (last or "?")[:1]).upper()


def paint_avatar(p, rect, text, color, font_px):
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawEllipse(rect)
    f = QFont(p.font())
    f.setPixelSize(font_px)
    f.setBold(True)
    p.setFont(f)
    p.setPen(Qt.white)
    p.drawText(rect, Qt.AlignCenter, text)


class Avatar(QWidget):
    def __init__(self, size=52):
        super().__init__()
        self.setFixedSize(size, size)
        self.text, self.color = "", QColor(SCRUB)

    def set(self, text, color):
        self.text, self.color = text, color
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        paint_avatar(p, QRectF(self.rect()).adjusted(1, 1, -1, -1), self.text, self.color,
                     int(self.width() * 0.36))


class JointMark(QWidget):
    """Logo : humérus proximal face à la glène, dessiné au trait."""

    def __init__(self, size=30, disc=False):
        super().__init__()
        self.setFixedSize(size, size)
        self.disc = disc

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        s = self.width()
        if self.disc:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(INK))
            p.drawEllipse(QRectF(0, 0, s, s))
            p.translate(s * 0.16, s * 0.14)
            p.scale(0.68, 0.68)
        # glène : arc concave
        p.setPen(QPen(QColor(GLOW), s * 0.08, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(-s * 0.24, s * 0.02, s * 0.62, s * 0.62), -55 * 16, 110 * 16)
        # humérus : tête + trochiter + diaphyse
        bone = QPainterPath()
        bone.addEllipse(QPointF(s * 0.54, s * 0.33), s * 0.20, s * 0.20)
        tub = QPainterPath()
        tub.addEllipse(QPointF(s * 0.70, s * 0.41), s * 0.12, s * 0.12)
        bone = bone.united(tub)
        shaft = QPainterPath()
        shaft.moveTo(s * 0.46, s * 0.42)
        shaft.lineTo(s * 0.80, s * 0.44)
        shaft.lineTo(s * 0.71, s * 1.0)
        shaft.lineTo(s * 0.55, s * 1.0)
        shaft.closeSubpath()
        bone = bone.united(shaft)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(BONE))
        p.drawPath(bone)
        p.end()


class PatientDelegate(QStyledItemDelegate):
    """Ligne de la liste des patients : avatar + nom + code/âge."""
    ROLE_SUB = Qt.UserRole + 1
    ROLE_NAMES = Qt.UserRole + 2

    def sizeHint(self, option, index):
        return QSize(option.rect.width(), 54)

    def paint(self, p, option, index):
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(option.rect).adjusted(4, 3, -4, -3)
        if option.state & QStyle.State_Selected:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#2C4558"))
            p.drawRoundedRect(r, 9, 9)
            p.setBrush(QColor(GLOW))
            p.drawRoundedRect(QRectF(r.left(), r.top() + 10, 3, r.height() - 20), 1.5, 1.5)
        elif option.state & QStyle.State_MouseOver:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#243747"))
            p.drawRoundedRect(r, 9, 9)
        last, first = index.data(self.ROLE_NAMES)
        av = QRectF(r.left() + 10, r.center().y() - 16, 32, 32)
        paint_avatar(p, av, initials(last, first), avatar_color(last + first), 12)
        f = QFont(option.font)
        f.setPixelSize(14)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(QColor("white"))
        tx = av.right() + 10
        p.drawText(QRectF(tx, r.top() + 7, r.right() - tx - 6, 20),
                   Qt.AlignLeft | Qt.AlignVCenter, index.data(Qt.DisplayRole))
        f.setPixelSize(12)
        f.setWeight(QFont.Normal)
        p.setFont(f)
        p.setPen(QColor("#93A6B3"))
        p.drawText(QRectF(tx, r.top() + 26, r.right() - tx - 6, 18),
                   Qt.AlignLeft | Qt.AlignVCenter, index.data(self.ROLE_SUB))
        p.restore()


class ScoreMeter(QWidget):
    """Barre 0–100 qui passe du rouge au vert selon le score."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(8)
        self.setMinimumWidth(60)
        self.value = None

    def set_value(self, v):
        self.value = v
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0, 1, 0, -1)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#E6ECF0"))
        p.drawRoundedRect(r, 3, 3)
        if self.value is not None:
            v = max(0, min(100, self.value))
            col = QColor(SIGNAL) if v < 50 else QColor(AMBER) if v < 75 else QColor(CALM)
            p.setBrush(col)
            p.drawRoundedRect(QRectF(r.left(), r.top(), r.width() * v / 100, r.height()), 3, 3)
        p.end()
