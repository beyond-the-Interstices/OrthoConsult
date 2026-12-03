"""Imagerie : stockage des JPEG, frise chronologique, visionneuse et comparaison."""
import shutil
import uuid
from datetime import date
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap, QTransform
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
                               QFormLayout, QFrame, QGraphicsPixmapItem, QGraphicsScene,
                               QGraphicsView, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QScrollArea, QVBoxLayout, QWidget)

from . import db as dbm
from . import security, theme
from .widgets import DateField, iso_to_fr

IMAGE_KINDS = ["Radio face", "Radio face RE", "Radio face RI", "Radio profil de Lamy",
               "Radio axillaire", "Radio de Bernageau", "Scanner coronal", "Scanner axial",
               "Scanner sagittal", "Scanner 3D", "Arthro-scanner", "IRM coronale",
               "IRM axiale", "IRM sagittale", "Autre"]
EXTENSIONS = (".jpg", ".jpeg", ".png")
THUMB = 150
_thumb_cache = {}


# ------------------------------------------------------------------ fichiers
def store_file(data_dir, patient_code, src):
    """Copie l'image dans le dossier du patient, chiffrée (.enc)."""
    src = Path(src)
    folder = Path(data_dir) / "images" / patient_code
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex[:12]}{src.suffix.lower()}.enc"
    security.write_atomic(folder / name, security.encrypt_file_bytes(src.read_bytes()))
    return f"images/{patient_code}/{name}"


def load_image(data_dir, rel):
    """Déchiffre une image en mémoire (jamais en clair sur le disque)."""
    p = abs_path(data_dir, rel)
    try:
        raw = p.read_bytes()
        if rel.endswith(".enc"):
            raw = security.decrypt_file_bytes(raw)
    except Exception:  # noqa: BLE001
        return QImage()
    return QImage.fromData(raw)


def migrate_images(db, data_dir):
    """Chiffre les images d'une ancienne version et efface les originaux en clair."""
    n = 0
    for img in db.images():
        rel = img["rel_path"]
        if rel.endswith(".enc"):
            continue
        p = abs_path(data_dir, rel)
        if p.exists():
            security.write_atomic(Path(str(p) + ".enc"),
                                  security.encrypt_file_bytes(p.read_bytes()))
            security.shred(p)
            db.update_image(img["id"], rel_path=rel + ".enc")
            n += 1
    return n


def abs_path(data_dir, rel):
    return Path(data_dir) / rel


def remove_file(data_dir, rel):
    try:
        abs_path(data_dir, rel).unlink()
    except OSError:
        pass
    _thumb_cache.pop(rel, None)


def remove_patient_folder(data_dir, code):
    shutil.rmtree(Path(data_dir) / "images" / code, ignore_errors=True)


def thumbnail(data_dir, rel):
    if rel not in _thumb_cache:
        img = load_image(data_dir, rel)
        if img.isNull():
            pm = QPixmap(THUMB, THUMB)
            pm.fill(QColor("#333"))
        else:
            pm = QPixmap.fromImage(img.scaled(THUMB, THUMB, Qt.KeepAspectRatio,
                                              Qt.SmoothTransformation))
        _thumb_cache[rel] = pm
    return _thumb_cache[rel]


def is_image(path):
    return str(path).lower().endswith(EXTENSIONS)


# ------------------------------------------------------------------ ajout
class AddImagesDialog(QDialog):
    """Date, côté, type et consultation liée pour un lot d'images."""

    def __init__(self, parent, db, patient, files, joint):
        super().__init__(parent)
        self.setWindowTitle("Ajouter des images")
        self.cons = [c for c in db.consultations(patient["id"]) if c["joint"] == joint]
        lay = QVBoxLayout(self)
        strip = QHBoxLayout()
        for f in files[:6]:
            lab = QLabel()
            img = (QImage.fromData(security.decrypt_file_bytes(Path(f).read_bytes()))
                   if str(f).endswith(".enc") else QImage(str(f)))
            if not img.isNull():
                lab.setPixmap(QPixmap.fromImage(img.scaled(90, 90, Qt.KeepAspectRatio,
                                                           Qt.SmoothTransformation)))
            lab.setStyleSheet("background:#0D1922; border-radius:6px; padding:3px;")
            strip.addWidget(lab)
        if len(files) > 6:
            strip.addWidget(QLabel(f"+{len(files) - 6}"))
        strip.addStretch()
        lay.addLayout(strip)
        lay.addWidget(QLabel(f"{len(files)} image(s) à ajouter au dossier de "
                             f"{patient['first_name']} {patient['last_name']}."))
        form = QFormLayout()
        self.consult = QComboBox()
        self.consult.addItem("Aucune (image seule)", None)
        for c in reversed(self.cons):
            self.consult.addItem(f"{iso_to_fr(c['visit_date'])} – {c['visit_type']} – "
                                 f"{c['side']}", c["id"])
        self.d = DateField()
        self.side = QComboBox()
        self.side.addItems([""] + dbm.SIDES)
        self.kind = QComboBox()
        self.kind.setEditable(True)
        self.kind.addItems(IMAGE_KINDS)
        self.notes = QLineEdit()
        form.addRow("Consultation liée", self.consult)
        form.addRow("Date de l'examen *", self.d)
        form.addRow("Côté *", self.side)
        form.addRow("Type d'image", self.kind)
        form.addRow("Commentaire", self.notes)
        lay.addLayout(form)
        tip = QLabel("Conseil : recadrez le bandeau avec le nom du patient avant l'export "
                     "depuis le logiciel d'imagerie.")
        tip.setStyleSheet(f"color:{theme.INK_SOFT}; font-size:12px;")
        tip.setWordWrap(True)
        lay.addWidget(tip)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Ajouter")
        bb.button(QDialogButtonBox.Ok).setProperty("primary", True)
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.consult.currentIndexChanged.connect(self._from_consult)
        # par défaut : la consultation la plus récente, si elle date d'aujourd'hui
        self.d.setValue(date.today().isoformat())
        if self.cons:
            self.side.setCurrentText(self.cons[-1]["side"] or "")
            if self.cons[-1]["visit_date"] == date.today().isoformat():
                self.consult.setCurrentIndex(1)
        self.resize(520, 0)

    def _from_consult(self):
        cid = self.consult.currentData()
        c = next((c for c in self.cons if c["id"] == cid), None)
        if c:
            self.d.setValue(c["visit_date"])
            self.side.setCurrentText(c["side"] or "")

    def _ok(self):
        if not self.d.value() or not self.side.currentText():
            QMessageBox.warning(self, "Images", "Indiquez la date de l'examen et le côté.")
            return
        self.accept()

    def values(self):
        return dict(consultation_id=self.consult.currentData(), img_date=self.d.value(),
                    side=self.side.currentText(), kind=self.kind.currentText().strip() or None,
                    notes=self.notes.text().strip() or None)


# ------------------------------------------------------------------ vue zoomable
class ImageView(QGraphicsView):
    """Fond noir de négatoscope, molette = zoom, glisser = déplacer."""
    viewChanged = Signal()

    def __init__(self):
        super().__init__()
        self.setScene(QGraphicsScene(self))
        self.item = QGraphicsPixmapItem()
        self.item.setTransformationMode(Qt.SmoothTransformation)
        self.scene().addItem(self.item)
        self.setBackgroundBrush(QColor("#05090C"))
        self.setFrameShape(QFrame.NoFrame)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._img = QImage()
        self.inverted = False
        self.horizontalScrollBar().valueChanged.connect(self.viewChanged)
        self.verticalScrollBar().valueChanged.connect(self.viewChanged)

    def load(self, data_dir, rel):
        self._img = load_image(data_dir, rel)
        self._apply()
        self.fit()

    def _apply(self):
        img = QImage(self._img)
        if self.inverted and not img.isNull():
            img.invertPixels()
        self.item.setPixmap(QPixmap.fromImage(img))
        self.scene().setSceneRect(self.item.boundingRect())

    def set_inverted(self, on):
        self.inverted = on
        self._apply()

    def fit(self):
        if not self.item.pixmap().isNull():
            self.fitInView(self.item, Qt.KeepAspectRatio)
        self.viewChanged.emit()

    def wheelEvent(self, e):
        f = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
        self.scale(f, f)
        self.viewChanged.emit()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.transform().m11() <= self._fit_scale() * 1.01:
            self.fit()

    def _fit_scale(self):
        r = self.item.boundingRect()
        if r.isEmpty():
            return 1
        return min(self.viewport().width() / r.width(), self.viewport().height() / r.height())

    # état relatif (zoom par rapport à l'ajustement + centre normalisé) pour synchroniser
    def state(self):
        r = self.item.boundingRect()
        c = self.mapToScene(self.viewport().rect().center())
        rel = self.transform().m11() / (self._fit_scale() or 1)
        return rel, (c.x() / max(r.width(), 1), c.y() / max(r.height(), 1))

    def set_state(self, rel, center):
        r = self.item.boundingRect()
        s = rel * self._fit_scale()
        self.setTransform(QTransform.fromScale(s, s))
        self.centerOn(QPointF(center[0] * r.width(), center[1] * r.height()))


def caption(db, img):
    delay = None
    s = db.last_surgery_before(img["patient_id"], img["joint"], img["side"], img["img_date"])
    if s:
        delay = (date.fromisoformat(img["img_date"]) - date.fromisoformat(s["surg_date"])).days
    bits = [iso_to_fr(img["img_date"]), img["kind"] or "Image", img["side"]]
    txt = " – ".join(b for b in bits if b)
    return txt + (f"  ({dbm.format_delay(delay)} post-op)" if delay is not None else
                  "  (pré-op)" if db.interventions(img["patient_id"]) else "")


class ViewerDialog(QDialog):
    def __init__(self, parent, db, data_dir, images, index):
        super().__init__(parent)
        self.db, self.data_dir, self.images, self.i = db, data_dir, images, index
        self.setWindowTitle("Imagerie")
        self.setWindowFlag(Qt.WindowMaximizeButtonHint, True)
        self.view = ImageView()
        self.title = QLabel()
        self.title.setStyleSheet("font-size:15px; font-weight:700;")
        prev_b, next_b = QPushButton("◀ Précédente"), QPushButton("Suivante ▶")
        prev_b.clicked.connect(lambda: self.go(-1))
        next_b.clicked.connect(lambda: self.go(1))
        fit = QPushButton("Ajuster")
        fit.clicked.connect(self.view.fit)
        inv = QCheckBox("Inverser")
        inv.toggled.connect(self.view.set_inverted)
        bar = QHBoxLayout()
        bar.addWidget(self.title, 1)
        for w in (inv, fit, prev_b, next_b):
            bar.addWidget(w)
        self.notes = QLabel()
        self.notes.setStyleSheet(f"color:{theme.INK_SOFT};")
        lay = QVBoxLayout(self)
        lay.addLayout(bar)
        lay.addWidget(self.view, 1)
        lay.addWidget(self.notes)
        self.resize(1000, 850)
        self.show_current()

    def go(self, step):
        self.i = (self.i + step) % len(self.images)
        self.show_current()

    def show_current(self):
        img = self.images[self.i]
        self.view.load(self.data_dir, img["rel_path"])
        self.title.setText(caption(self.db, img))
        self.notes.setText(img["notes"] or "")


class ComparePane(QWidget):
    def __init__(self, db, data_dir, images, selected_id, parent=None):
        super().__init__(parent)
        self.db, self.data_dir, self.images = db, data_dir, images
        self.combo = QComboBox()
        for img in images:
            self.combo.addItem(caption(db, img), img["id"])
        self.view = ImageView()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.combo)
        lay.addWidget(self.view, 1)
        self.combo.currentIndexChanged.connect(self._load)
        self.combo.setCurrentIndex(max(0, self.combo.findData(selected_id)))
        self._load()

    def _load(self, *_):
        img = self.images[self.combo.currentIndex()]
        self.view.load(self.data_dir, img["rel_path"])


class CompareDialog(QDialog):
    """Deux images côte à côte, zoom et déplacement synchronisés."""

    def __init__(self, parent, db, data_dir, images, left_id, right_id):
        super().__init__(parent)
        self.setWindowTitle("Comparer deux images")
        self.setWindowFlag(Qt.WindowMaximizeButtonHint, True)
        self.a = ComparePane(db, data_dir, images, left_id)
        self.b = ComparePane(db, data_dir, images, right_id)
        self.sync = QCheckBox("Synchroniser le zoom et le déplacement")
        self.sync.setChecked(True)
        inv = QCheckBox("Inverser")
        inv.toggled.connect(lambda on: (self.a.view.set_inverted(on),
                                        self.b.view.set_inverted(on)))
        fit = QPushButton("Ajuster")
        fit.clicked.connect(lambda: (self.a.view.fit(), self.b.view.fit()))
        top = QHBoxLayout()
        title = QLabel("Comparer")
        title.setStyleSheet("font-size:15px; font-weight:700;")
        top.addWidget(title)
        top.addStretch()
        top.addWidget(self.sync)
        top.addWidget(inv)
        top.addWidget(fit)
        row = QHBoxLayout()
        row.addWidget(self.a, 1)
        row.addWidget(self.b, 1)
        lay = QVBoxLayout(self)
        lay.addLayout(top)
        lay.addLayout(row, 1)
        hint = QLabel("Molette : zoom. Cliquer-glisser : déplacer.")
        hint.setStyleSheet(f"color:{theme.INK_SOFT};")
        lay.addWidget(hint)
        self._busy = False
        self.a.view.viewChanged.connect(lambda: self._mirror(self.a.view, self.b.view))
        self.b.view.viewChanged.connect(lambda: self._mirror(self.b.view, self.a.view))
        self.resize(1400, 850)

    def _mirror(self, src, dst):
        if self._busy or not self.sync.isChecked():
            return
        self._busy = True
        rel, c = src.state()
        dst.set_state(rel, c)
        self._busy = False


# ------------------------------------------------------------------ frise
class Thumb(QFrame):
    clicked = Signal(int)
    opened = Signal(int)

    def __init__(self, img, pixmap, label):
        super().__init__()
        self.iid = img["id"]
        self.setObjectName("thumb")
        self.setCursor(Qt.PointingHandCursor)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(4)
        pic = QLabel()
        pic.setFixedSize(THUMB, THUMB)
        pic.setAlignment(Qt.AlignCenter)
        pic.setPixmap(pixmap)
        pic.setStyleSheet("background:#05090C; border-radius:6px;")
        cap = QLabel(label)
        cap.setWordWrap(True)
        cap.setFixedWidth(THUMB)
        cap.setStyleSheet("font-size:12px;")
        lay.addWidget(pic)
        lay.addWidget(cap)
        self.set_selected(False)

    def set_selected(self, on):
        self.selected = on
        self.setStyleSheet(
            f"QFrame#thumb {{ background:{'#D8EEF2' if on else theme.CARD};"
            f" border:2px solid {theme.SCRUB if on else theme.LINE}; border-radius:10px; }}")

    def mousePressEvent(self, e):
        self.clicked.emit(self.iid)

    def mouseDoubleClickEvent(self, e):
        self.opened.emit(self.iid)


class ImagingTab(QWidget):
    changed = Signal()

    def __init__(self, main):
        super().__init__()
        self.main = main
        self.setAcceptDrops(True)
        self.selected = []
        bar = QHBoxLayout()
        add = QPushButton("Ajouter des images")
        add.setProperty("primary", True)
        add.clicked.connect(self.add_dialog)
        self.side = QComboBox()
        self.side.addItems(["Les deux côtés"] + dbm.SIDES)
        self.side.currentIndexChanged.connect(self.refresh)
        cmp_b = QPushButton("Comparer")
        cmp_b.setToolTip("Sélectionnez deux images (clic), ou laissez vide pour comparer "
                         "la plus ancienne et la plus récente.")
        cmp_b.clicked.connect(self.compare)
        edit = QPushButton("Modifier")
        edit.clicked.connect(self.edit_selected)
        dele = QPushButton("Supprimer")
        dele.setProperty("danger", True)
        dele.clicked.connect(self.delete_selected)
        bar.addWidget(add)
        bar.addWidget(cmp_b)
        bar.addSpacing(12)
        bar.addWidget(QLabel("<b>Côté</b>"))
        bar.addWidget(self.side)
        bar.addStretch()
        bar.addWidget(edit)
        bar.addWidget(dele)
        self.body = QWidget()
        self.body_l = QVBoxLayout(self.body)
        self.body_l.setAlignment(Qt.AlignTop)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(self.body)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.addLayout(bar)
        lay.addWidget(scroll, 1)
        hint = QLabel("Glissez-déposez des JPEG ici. Clic : sélectionner (2 pour comparer). "
                      "Double-clic : ouvrir en grand.")
        hint.setStyleSheet(f"color:{theme.INK_SOFT}; font-size:12px;")
        lay.addWidget(hint)

    # ---- données
    def _images(self):
        if self.main.pid is None:
            return []
        imgs = [i for i in self.main.db.images(self.main.pid) if i["joint"] == self.main.joint]
        side = self.side.currentText()
        if side in dbm.SIDES:
            imgs = [i for i in imgs if i["side"] == side]
        return imgs

    def refresh(self, *_):
        while self.body_l.count():
            it = self.body_l.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
            elif it.layout():
                _clear(it.layout())
        self.selected = []
        imgs = self._images()
        self.thumbs = {}
        if not imgs:
            empty = QLabel("Aucune image pour l'instant.\nAjoutez une radio ou une coupe de "
                           "scanner : elles se rangeront ici par date, avec les "
                           "interventions.")
            empty.setAlignment(Qt.AlignCenter)
            empty.setStyleSheet(f"color:{theme.INK_SOFT}; font-size:14px; padding:40px;")
            self.body_l.addWidget(empty)
            return
        side = self.side.currentText()
        surg = [s for s in self.main.db.interventions(self.main.pid)
                if s["joint"] == self.main.joint and (side not in dbm.SIDES or
                                                      s["side"] == side)]
        by_date = {}
        for img in imgs:
            by_date.setdefault(img["img_date"], []).append(img)
        events = [(d, "img", v) for d, v in by_date.items()] + \
                 [(s["surg_date"], "surg", s) for s in surg]
        events.sort(key=lambda e: (e[0], e[1] == "img"))
        for d, kind, payload in events:
            if kind == "surg":
                lab = QLabel(f"✂  {payload['procedure']} – {payload['side']} – "
                             f"{iso_to_fr(d)}")
                lab.setStyleSheet(f"color:#9A6400; background:#FFF4DA; border-radius:8px;"
                                  f"padding:6px 10px; font-weight:600;")
                self.body_l.addWidget(lab)
                continue
            head = QLabel(f"{iso_to_fr(d)}")
            head.setStyleSheet("font-size:14px; font-weight:700; padding-top:6px;")
            self.body_l.addWidget(head)
            row = QHBoxLayout()
            row.setSpacing(10)
            row.setAlignment(Qt.AlignLeft)
            for img in payload:
                t = Thumb(img, thumbnail(self.main.data_dir, img["rel_path"]),
                          f"{img['kind'] or 'Image'} – {img['side']}")
                t.clicked.connect(self.toggle)
                t.opened.connect(self.open_viewer)
                self.thumbs[img["id"]] = t
                row.addWidget(t)
            self.body_l.addLayout(row)

    def toggle(self, iid):
        if iid in self.selected:
            self.selected.remove(iid)
        else:
            self.selected.append(iid)
            if len(self.selected) > 2:
                self.selected.pop(0)
        for k, t in self.thumbs.items():
            t.set_selected(k in self.selected)

    # ---- actions
    def add_dialog(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Choisir des images", "",
                                                "Images (*.jpg *.jpeg *.png)")
        if files:
            self.add_files(files)

    def add_files(self, files):
        files = [f for f in files if is_image(f)]
        if not files or self.main.pid is None:
            return
        p = self.main.db.patient(self.main.pid)
        d = AddImagesDialog(self, self.main.db, p, files, self.main.joint)
        if not d.exec():
            return
        v = d.values()
        for f in files:
            rel = store_file(self.main.data_dir, p["code"], f)
            self.main.db.add_image(p["id"], self.main.joint, v["side"], v["img_date"],
                                   v["kind"], rel, Path(f).name, v["consultation_id"],
                                   v["notes"])
        self.refresh()
        self.changed.emit()

    def open_viewer(self, iid):
        imgs = self._images()
        idx = next(i for i, im in enumerate(imgs) if im["id"] == iid)
        ViewerDialog(self, self.main.db, self.main.data_dir, imgs, idx).exec()

    def compare(self):
        imgs = self._images()
        if len(imgs) < 2:
            QMessageBox.information(self, "Comparer", "Il faut au moins deux images.")
            return
        if len(self.selected) == 2:
            a, b = sorted(self.selected,
                          key=lambda i: next(im["img_date"] for im in imgs if im["id"] == i))
        else:
            a, b = imgs[0]["id"], imgs[-1]["id"]
        CompareDialog(self, self.main.db, self.main.data_dir, imgs, a, b).exec()

    def edit_selected(self):
        if len(self.selected) != 1:
            QMessageBox.information(self, "Modifier", "Sélectionnez une seule image.")
            return
        img = self.main.db.image(self.selected[0])
        p = self.main.db.patient(self.main.pid)
        d = AddImagesDialog(self, self.main.db, p, [abs_path(self.main.data_dir,
                                                            img["rel_path"])],
                            self.main.joint)
        d.setWindowTitle("Modifier l'image")
        d.consult.setCurrentIndex(max(0, d.consult.findData(img["consultation_id"])))
        d.d.setValue(img["img_date"])
        d.side.setCurrentText(img["side"] or "")
        d.kind.setCurrentText(img["kind"] or "")
        d.notes.setText(img["notes"] or "")
        if d.exec():
            self.main.db.update_image(img["id"], **d.values())
            self.refresh()

    def delete_selected(self):
        if not self.selected:
            QMessageBox.information(self, "Supprimer", "Sélectionnez d'abord une image.")
            return
        n = len(self.selected)
        if QMessageBox.question(self, "Supprimer", f"Supprimer définitivement {n} image(s) ?",
                                QMessageBox.Yes | QMessageBox.No,
                                QMessageBox.No) != QMessageBox.Yes:
            return
        for iid in self.selected:
            img = self.main.db.image(iid)
            remove_file(self.main.data_dir, img["rel_path"])
            self.main.db.delete_image(iid)
        self.refresh()
        self.changed.emit()

    # ---- glisser-déposer
    def dragEnterEvent(self, e):
        if self.main.pid is not None and e.mimeData().hasUrls() and any(
                is_image(u.toLocalFile()) for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.add_files([u.toLocalFile() for u in e.mimeData().urls()])


def _clear(layout):
    while layout.count():
        it = layout.takeAt(0)
        if it.widget():
            it.widget().deleteLater()
        elif it.layout():
            _clear(it.layout())


# ------------------------------------------------------------------ radios fictives
def make_demo_xray(path, scenario, seed=0, size=(900, 1050)):
    """Dessine une « radio » d'épaule stylisée (clairement fictive) pour la démo."""
    import random
    rnd = random.Random(seed)
    W, H = size
    img = QImage(W, H, QImage.Format_RGB32)
    img.fill(QColor("#0A0A0A"))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    # parties molles
    p.setBrush(QColor(45, 45, 45))
    p.drawEllipse(QRectF(W * 0.05, H * 0.05, W * 1.1, H * 1.1))
    bone = QColor(200, 200, 196)
    head_y = H * (0.36 if scenario in ("cuff_pre", "cuff_retear") else 0.40)
    # scapula + glène
    p.setBrush(QColor(150, 150, 146))
    p.drawPolygon([QPointF(W * 0.02, H * 0.25), QPointF(W * 0.36, H * 0.30),
                   QPointF(W * 0.40, H * 0.52), QPointF(W * 0.10, H * 0.95),
                   QPointF(W * 0.0, H * 0.9)])
    # clavicule + acromion
    p.setBrush(QColor(175, 175, 170))
    p.drawRoundedRect(QRectF(W * 0.0, H * 0.10, W * 0.75, H * 0.06), 30, 30)
    p.drawRoundedRect(QRectF(W * 0.38, H * 0.17, W * 0.42, H * 0.07), 30, 30)
    # tête humérale + diaphyse
    flat = scenario in ("arthrose_pre",)
    p.setBrush(bone)
    head = QRectF(W * 0.36, head_y, W * 0.40, H * (0.30 if flat else 0.34))
    p.drawEllipse(head)
    p.drawRect(QRectF(W * 0.50, head_y + H * 0.20, W * 0.20, H))
    # médullaire
    p.setBrush(QColor(120, 120, 116))
    p.drawRect(QRectF(W * 0.555, head_y + H * 0.30, W * 0.09, H))
    if flat:
        p.setBrush(QColor(225, 225, 220))
        p.drawEllipse(QRectF(W * 0.45, head_y + H * 0.27, W * 0.10, H * 0.06))
    if scenario == "calcif_pre":
        p.setBrush(QColor(245, 245, 240))
        p.drawEllipse(QRectF(W * 0.62, head_y - H * 0.03, W * 0.07, H * 0.035))
    metal = QColor(250, 250, 250)
    if scenario in ("cuff_post", "cuff_retear"):
        p.setBrush(metal)
        for dx in (0.63, 0.68):
            p.drawRoundedRect(QRectF(W * dx, head_y + H * 0.04, W * 0.025, H * 0.05), 4, 4)
    if scenario == "tsa_post":
        p.setBrush(metal)
        p.drawChord(QRectF(W * 0.36, head_y, W * 0.40, H * 0.34), 30 * 16, 220 * 16)
        p.drawRect(QRectF(W * 0.57, head_y + H * 0.20, W * 0.06, H * 0.40))
    if scenario == "rsa_post":
        p.setBrush(metal)
        p.drawEllipse(QRectF(W * 0.30, H * 0.40, W * 0.16, H * 0.14))
        p.drawRect(QRectF(W * 0.45, H * 0.50, W * 0.14, H * 0.10))
        p.drawRect(QRectF(W * 0.57, H * 0.55, W * 0.06, H * 0.42))
    if scenario == "fracture_pre":
        p.setPen(QPen(QColor(20, 20, 20), 10))
        p.drawLine(QPointF(W * 0.45, head_y + H * 0.24), QPointF(W * 0.75, head_y + H * 0.19))
        p.setPen(Qt.NoPen)
    if scenario == "orif_post":
        p.setBrush(metal)
        p.drawRoundedRect(QRectF(W * 0.66, head_y + H * 0.05, W * 0.04, H * 0.45), 8, 8)
        for k in range(4):
            p.drawRect(QRectF(W * 0.46, head_y + H * (0.10 + k * 0.05), W * 0.24, H * 0.012))
    if scenario == "latarjet_post":
        p.setBrush(metal)
        for k in range(2):
            p.drawRect(QRectF(W * 0.18, H * (0.43 + k * 0.06), W * 0.20, H * 0.014))
    # grain
    for _ in range(9000):
        g = rnd.randint(0, 40)
        p.setPen(QColor(g, g, g, 60))
        p.drawPoint(rnd.randint(0, W - 1), rnd.randint(0, H - 1))
    p.setPen(QColor(230, 200, 90))
    f = p.font()
    f.setPixelSize(26)
    f.setBold(True)
    p.setFont(f)
    p.drawText(QRectF(20, 16, W - 40, 40), Qt.AlignLeft, "DÉMO – image fictive")
    p.end()
    img.save(str(path), "JPEG", 88)
