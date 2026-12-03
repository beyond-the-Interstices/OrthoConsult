"""Courbe d'évolution d'un indicateur (style « appli de muscu »)."""
import math
from datetime import date

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen,
                           QRadialGradient)
from PySide6.QtWidgets import QWidget

from .theme import AMBER, BONE, FILM, SCRUB

MUTED = "#6F8796"


def analyze(points, surgeries, mcid, higher_better):
    """points : [(date, valeur)] triés. Retourne (index_reference, lignes de texte)."""
    if not points:
        return None, ["Aucune valeur saisie pour cet indicateur."]
    sign = 1 if higher_better else -1
    ref = 0
    if surgeries:
        first_surg = surgeries[0][0]
        pre = [i for i, (d, _) in enumerate(points) if d <= first_surg]
        if pre:
            ref = pre[-1]
    lines = []
    rd, rv = points[ref]
    ld, lv = points[-1]
    preop = bool(surgeries) and rd <= surgeries[0][0]
    lines.append(f"Référence : {rv:g} le {rd:%d/%m/%Y}"
                 + (" (dernière valeur avant chirurgie)" if preop else " (première valeur)"))
    if len(points) == 1 or ref == len(points) - 1:
        lines.append("Pas encore de valeur de suivi après la référence.")
        return ref, lines
    delta = lv - rv
    lines.append(f"Dernière valeur : {lv:g} le {ld:%d/%m/%Y}  →  variation {delta:+g}")
    gain = sign * delta
    if mcid:
        if gain >= mcid:
            lines.append(f"✅ Amélioration cliniquement significative (≥ MCID {mcid:g})")
        elif gain <= -mcid:
            lines.append(f"🔻 Dégradation cliniquement significative (≥ MCID {mcid:g})")
        else:
            lines.append(f"➖ Variation inférieure au MCID ({mcid:g})")
    post = points[ref:]
    if len(post) >= 3:
        d1 = sign * (post[-1][1] - post[-2][1])
        d2 = sign * (post[-2][1] - post[-3][1])
        if mcid:
            if d1 <= -mcid:
                lines.append("⚠️ Tendance : baisse nette depuis la dernière visite")
            elif abs(d1) < mcid / 2 and abs(d2) < mcid / 2:
                lines.append("⏸ Tendance : plateau (2 dernières variations < ½ MCID)")
            elif d1 > 0:
                lines.append("↗ Tendance : toujours en progression")
            else:
                lines.append("↘ Tendance : légère baisse depuis la dernière visite")
        else:
            lines.append("Tendance : " + ("en hausse" if d1 > 0 else
                                          "stable" if d1 == 0 else "en baisse")
                         + " depuis la dernière visite (pas de MCID défini)")
    return ref, lines


def nice_step(span, target=6):
    raw = span / target if span else 1
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


class EvolutionChart(QWidget):
    """Courbe façon négatoscope : la progression « brille » comme de l'os sur un film."""

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(320)
        self.points, self.surgeries = [], []
        self.mcid, self.higher_better, self.ref = None, True, None
        self.title = ""

    def set_data(self, title, points, surgeries, mcid, higher_better, ref):
        self.title, self.points, self.surgeries = title, points, surgeries
        self.mcid, self.higher_better, self.ref = mcid, higher_better, ref
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()
        frame = QRectF(0.5, 0.5, W - 1, H - 1)
        bg = QRadialGradient(QPointF(W * 0.5, H * 0.45), max(W, H) * 0.75)
        bg.setColorAt(0, QColor("#16293A"))
        bg.setColorAt(1, QColor(FILM))
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(frame, 14, 14)

        L, R, T, B = 58, 28, 46, 44
        plot = QRectF(L, T, W - L - R, H - T - B)
        f = QFont(self.font())
        f.setPixelSize(15)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(QColor(BONE))
        p.drawText(QRectF(22, 12, W - 44, 24), Qt.AlignLeft | Qt.AlignVCenter, self.title)
        f.setPixelSize(11)
        f.setWeight(QFont.Normal)
        p.setFont(f)
        if not self.points:
            p.setPen(QColor(MUTED))
            p.drawText(plot, Qt.AlignCenter,
                       "Pas encore de valeur pour cet indicateur.\n"
                       "Elle apparaîtra ici dès la prochaine consultation saisie.")
            return

        dates = [d for d, _ in self.points] + [d for d, _ in self.surgeries]
        x0, x1 = min(dates).toordinal(), max(dates).toordinal()
        if x0 == x1:
            x0, x1 = x0 - 15, x1 + 15
        pad = (x1 - x0) * 0.06
        x0, x1 = x0 - pad, x1 + pad
        vals = [v for _, v in self.points]
        thr = None
        if self.mcid and self.ref is not None:
            rv = self.points[self.ref][1]
            thr = rv + self.mcid if self.higher_better else rv - self.mcid
            vals.append(thr)
        y0, y1 = min(vals), max(vals)
        if y0 == y1:
            y0, y1 = y0 - 5, y1 + 5
        step = nice_step(y1 - y0)
        y0 = math.floor((y0 - step * 0.3) / step) * step
        y1 = math.ceil((y1 + step * 0.3) / step) * step
        if y0 == y1:
            y1 = y0 + step

        def X(d):
            return plot.left() + (d.toordinal() - x0) / (x1 - x0) * plot.width()

        def Y(v):
            return plot.bottom() - (v - y0) / (y1 - y0) * plot.height()

        # zone « au-delà du MCID »
        if thr is not None:
            zone = (QRectF(plot.left(), plot.top(), plot.width(), Y(thr) - plot.top())
                    if self.higher_better else
                    QRectF(plot.left(), Y(thr), plot.width(), plot.bottom() - Y(thr)))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(46, 158, 106, 38))
            p.drawRect(zone.intersected(plot))

        # grille
        v = y0
        while v <= y1 + 1e-9:
            y = Y(v)
            p.setPen(QPen(QColor(127, 211, 234, 22), 1))
            p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            p.setPen(QColor(MUTED))
            p.drawText(QRectF(0, y - 8, L - 10, 16), Qt.AlignRight | Qt.AlignVCenter, f"{v:g}")
            v += step

        # chirurgies
        for d, label in self.surgeries:
            x = X(d)
            p.setPen(QPen(QColor(AMBER), 1.4, Qt.DashLine))
            p.drawLine(QPointF(x, plot.top()), QPointF(x, plot.bottom()))
            p.setPen(QColor(AMBER))
            p.drawText(QRectF(x + 6, plot.top() - 1, 420, 14), Qt.AlignLeft,
                       f"{label} · {d:%d/%m/%y}")

        # référence + seuil
        if self.ref is not None:
            rv = self.points[self.ref][1]
            p.setPen(QPen(QColor(230, 239, 243, 90), 1, Qt.DotLine))
            p.drawLine(QPointF(plot.left(), Y(rv)), QPointF(plot.right(), Y(rv)))
            p.setPen(QColor(MUTED))
            p.drawText(QRectF(plot.right() - 200, Y(rv) + 2, 198, 14), Qt.AlignRight,
                       "référence")
            if thr is not None:
                p.setPen(QPen(QColor("#5FD39B"), 1.2, Qt.DashLine))
                p.drawLine(QPointF(plot.left(), Y(thr)), QPointF(plot.right(), Y(thr)))
                p.setPen(QColor("#5FD39B"))
                p.drawText(QRectF(plot.right() - 260, Y(thr) - 16, 258, 14), Qt.AlignRight,
                           f"gain cliniquement significatif "
                           f"({'+' if self.higher_better else '−'}{self.mcid:g})")

        # courbe : halo + aire + trait
        pts = [QPointF(X(d), Y(v)) for d, v in self.points]
        line = QPainterPath(pts[0])
        for pt in pts[1:]:
            line.lineTo(pt)
        area = QPainterPath(line)
        area.lineTo(pts[-1].x(), plot.bottom())
        area.lineTo(pts[0].x(), plot.bottom())
        area.closeSubpath()
        grad = QLinearGradient(0, plot.top(), 0, plot.bottom())
        grad.setColorAt(0, QColor(127, 211, 234, 70))
        grad.setColorAt(1, QColor(127, 211, 234, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(grad)
        p.drawPath(area)
        p.setBrush(Qt.NoBrush)
        for width, alpha in ((12, 18), (7, 40)):
            p.setPen(QPen(QColor(127, 211, 234, alpha), width, Qt.SolidLine, Qt.RoundCap,
                          Qt.RoundJoin))
            p.drawPath(line)
        p.setPen(QPen(QColor(BONE), 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(line)

        last_label_x = -999
        for i, ((d, v), pt) in enumerate(zip(self.points, pts)):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(127, 211, 234, 60))
            p.drawEllipse(pt, 9, 9)
            p.setBrush(QColor(AMBER) if i == self.ref else QColor(BONE))
            p.drawEllipse(pt, 4.5, 4.5)
            f.setWeight(QFont.DemiBold)
            p.setFont(f)
            p.setPen(QColor(BONE))
            p.drawText(QRectF(pt.x() - 30, pt.y() - 26, 60, 14), Qt.AlignCenter, f"{v:g}")
            f.setWeight(QFont.Normal)
            p.setFont(f)
            if pt.x() - last_label_x > 56:
                p.setPen(QColor(MUTED))
                p.drawText(QRectF(pt.x() - 32, plot.bottom() + 10, 64, 14), Qt.AlignCenter,
                           f"{d:%d/%m/%y}")
                last_label_x = pt.x()
        p.end()


class Sparkline(QWidget):
    """Mini-courbe du Constant dans l'en-tête du dossier."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(150, 40)
        self.values = []

    def set_values(self, values):
        self.values = values
        self.setVisible(len(values) >= 2)
        self.update()

    def paintEvent(self, _):
        if len(self.values) < 2:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        lo, hi = min(self.values), max(self.values)
        span = (hi - lo) or 1
        W, H = self.width() - 8, self.height() - 10
        pts = [QPointF(4 + i * W / (len(self.values) - 1), 5 + H - (v - lo) / span * H)
               for i, v in enumerate(self.values)]
        path = QPainterPath(pts[0])
        for pt in pts[1:]:
            path.lineTo(pt)
        p.setPen(QPen(QColor(SCRUB), 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(path)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(SCRUB))
        p.drawEllipse(pts[-1], 3.5, 3.5)
        p.end()
