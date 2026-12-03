"""Écrans de connexion : première installation, connexion, verrouillage, utilisateurs."""
import time

from PySide6.QtCore import QEvent, QObject, QTimer, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog,
                               QDialogButtonBox, QFormLayout, QHBoxLayout, QHeaderView,
                               QLabel, QLineEdit, QMessageBox, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from . import security, theme
from .security import AuthError


def _pw():
    e = QLineEdit()
    e.setEchoMode(QLineEdit.Password)
    return e


def _brand(subtitle):
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setAlignment(Qt.AlignCenter)
    lay.setSpacing(6)
    mark = theme.JointMark(64, disc=True)
    lay.addWidget(mark, alignment=Qt.AlignCenter)
    lay.addSpacing(4)
    t = QLabel("OrthoConsult")
    t.setMinimumHeight(32)
    t.setStyleSheet("font-size:22px; font-weight:700;")
    lay.addWidget(t, alignment=Qt.AlignCenter)
    s = QLabel(subtitle)
    s.setStyleSheet(f"color:{theme.INK_SOFT};")
    s.setWordWrap(True)
    s.setAlignment(Qt.AlignCenter)
    s.setMinimumHeight(40)
    lay.addWidget(s)
    w.setMinimumHeight(180)
    return w


def _primary(text):
    b = QPushButton(text)
    b.setProperty("primary", True)
    b.setDefault(True)
    return b


# ================================================================ code de secours
class RecoveryCodeDialog(QDialog):
    def __init__(self, parent, code, first=True):
        super().__init__(parent)
        self.setWindowTitle("Code de secours")
        lay = QVBoxLayout(self)
        txt = QLabel(
            "Notez ce code de secours et rangez-le en lieu sûr (pas sur cet ordinateur).<br>"
            "Il est le <b>seul moyen</b> de récupérer les données si tous les mots de passe "
            "sont oubliés. Il ne sera plus jamais affiché." if first else
            "Nouveau code de secours. L'ancien ne fonctionne plus. Notez-le en lieu sûr.")
        txt.setWordWrap(True)
        lay.addWidget(txt)
        c = QLabel(code)
        c.setTextInteractionFlags(Qt.TextSelectableByMouse)
        c.setAlignment(Qt.AlignCenter)
        c.setStyleSheet(f"font-family: Menlo, Consolas, monospace; font-size:18px; "
                        f"font-weight:700; letter-spacing:1px; background:{theme.CARD};"
                        f"border:1px solid {theme.LINE}; border-radius:8px; padding:14px;")
        lay.addWidget(c)
        copy = QPushButton("Copier")
        copy.clicked.connect(lambda: QGuiApplication.clipboard().setText(code))
        lay.addWidget(copy, alignment=Qt.AlignLeft)
        self.ok = QCheckBox("J'ai noté ce code en lieu sûr")
        lay.addWidget(self.ok)
        go = _primary("Continuer")
        go.setEnabled(False)
        self.ok.toggled.connect(go.setEnabled)
        go.clicked.connect(self.accept)
        lay.addWidget(go, alignment=Qt.AlignRight)
        self.setMinimumWidth(620)

    def reject(self):
        if self.ok.isChecked():
            super().reject()


# ================================================================ première installation
class SetupDialog(QDialog):
    def __init__(self, accounts, has_old_data):
        super().__init__()
        self.accounts = accounts
        self.result_key = self.result_user = None
        self.setWindowTitle("OrthoConsult – première utilisation")
        lay = QVBoxLayout(self)
        lay.addWidget(_brand("Créez le compte administrateur. Les données patients seront "
                             "chiffrées : sans mot de passe, elles sont illisibles."))
        if has_old_data:
            info = QLabel("Les données existantes sur cet ordinateur seront chiffrées, puis "
                          "les copies en clair effacées.")
            info.setObjectName("banner")
            info.setWordWrap(True)
            lay.addWidget(info)
        form = QFormLayout()
        self.display = QLineEdit(placeholderText="ex. Dr Dupont")
        self.login = QLineEdit(placeholderText="ex. dupont")
        self.pw1, self.pw2 = _pw(), _pw()
        form.addRow("Nom affiché", self.display)
        form.addRow("Identifiant", self.login)
        form.addRow("Mot de passe", self.pw1)
        form.addRow("Confirmer", self.pw2)
        lay.addLayout(form)
        hint = QLabel(f"Au moins {security.MIN_PASSWORD} caractères. Une phrase courte est "
                      "plus sûre et plus facile à retenir.")
        hint.setStyleSheet(f"color:{theme.INK_SOFT}; font-size:12px;")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        go = _primary("Créer le compte")
        go.clicked.connect(self.create)
        lay.addWidget(go, alignment=Qt.AlignRight)
        self.setMinimumWidth(500)

    def create(self):
        d, lg = self.display.text().strip(), self.login.text().strip()
        if not d or not lg:
            QMessageBox.warning(self, "Compte", "Nom affiché et identifiant obligatoires.")
            return
        if self.pw1.text() != self.pw2.text():
            QMessageBox.warning(self, "Compte", "Les deux mots de passe sont différents.")
            return
        try:
            key, code = self.accounts.create_first_admin(lg, d, self.pw1.text())
        except AuthError as e:
            QMessageBox.warning(self, "Compte", str(e))
            return
        RecoveryCodeDialog(self, code).exec()
        self.result_key, self.result_user = key, self.accounts.find(lg)
        self.accept()


# ================================================================ connexion / verrou
class LoginDialog(QDialog):
    def __init__(self, accounts, locked_user=None):
        super().__init__()
        self.accounts, self.locked = accounts, locked_user
        self.result_key = self.result_user = None
        self.failures = 0
        self.setWindowTitle("OrthoConsult – " + ("verrouillé" if locked_user else "connexion"))
        self.setWindowFlag(Qt.WindowCloseButtonHint, False)
        lay = QVBoxLayout(self)
        lay.addWidget(_brand(f"Session de {locked_user['display']} verrouillée."
                             if locked_user else "Connectez-vous pour ouvrir les dossiers."))
        form = QFormLayout()
        self.who = QComboBox()
        for u in accounts.users():
            self.who.addItem(u["display"], u["login"])
        if locked_user:
            self.who.setCurrentIndex(self.who.findData(locked_user["login"]))
            self.who.setEnabled(False)
        self.pw = _pw()
        form.addRow("Utilisateur", self.who)
        form.addRow("Mot de passe", self.pw)
        lay.addLayout(form)
        self.msg = QLabel()
        self.msg.setStyleSheet(f"color:{theme.SIGNAL};")
        lay.addWidget(self.msg)
        row = QHBoxLayout()
        forgot = QPushButton("Mot de passe oublié ?")
        forgot.setFlat(True)
        forgot.clicked.connect(self.forgot)
        quit_b = QPushButton("Quitter")
        quit_b.clicked.connect(self.quit)
        self.go = _primary("Déverrouiller" if locked_user else "Ouvrir")
        self.go.clicked.connect(self.attempt)
        row.addWidget(forgot)
        row.addStretch()
        row.addWidget(quit_b)
        row.addWidget(self.go)
        lay.addLayout(row)
        self.pw.setFocus()
        self.resize(420, 0)

    def attempt(self):
        self.go.setEnabled(False)
        QApplication.processEvents()
        try:
            key, user = self.accounts.login(self.who.currentData(), self.pw.text())
        except AuthError as e:
            self.failures += 1
            wait = min(2 ** (self.failures - 1), 30) if self.failures >= 3 else 0
            self.msg.setText(str(e) + (f" Nouvel essai possible dans {wait} s." if wait else ""))
            self.pw.clear()
            QTimer.singleShot(wait * 1000, lambda: self.go.setEnabled(True))
            return
        self.result_key, self.result_user = key, user
        self.accept()

    def forgot(self):
        RecoveryResetDialog(self, self.accounts).exec()

    def quit(self):
        if self.locked:
            r = QMessageBox.question(self, "Quitter", "Quitter OrthoConsult ? Les "
                                     "modifications non enregistrées seront perdues.",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                return
        self.reject()

    def reject(self):          # Échap ne ferme pas l'écran de verrouillage
        if self.sender() is None and self.locked:
            return
        super().reject()


class RecoveryResetDialog(QDialog):
    """Code de secours -> nouveau mot de passe pour un utilisateur."""

    def __init__(self, parent, accounts):
        super().__init__(parent)
        self.accounts = accounts
        self.setWindowTitle("Récupérer l'accès")
        lay = QVBoxLayout(self)
        txt = QLabel("Un administrateur peut réinitialiser votre mot de passe (menu Session "
                     "› Utilisateurs). Sinon, saisissez le code de secours créé à "
                     "l'installation.")
        txt.setWordWrap(True)
        lay.addWidget(txt)
        form = QFormLayout()
        self.code = QLineEdit(placeholderText="XXXX-XXXX-XXXX-XXXX-XXXX-XXXX")
        self.who = QComboBox()
        for u in accounts.users():
            self.who.addItem(u["display"], u["login"])
        self.pw1, self.pw2 = _pw(), _pw()
        form.addRow("Code de secours", self.code)
        form.addRow("Utilisateur", self.who)
        form.addRow("Nouveau mot de passe", self.pw1)
        form.addRow("Confirmer", self.pw2)
        lay.addLayout(form)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.apply)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def apply(self):
        if self.pw1.text() != self.pw2.text():
            QMessageBox.warning(self, "Récupération", "Les deux mots de passe sont différents.")
            return
        try:
            key = self.accounts.recover(self.code.text())
            self.accounts.set_password(key, self.who.currentData(), self.pw1.text())
        except AuthError as e:
            msg = "Code de secours incorrect." if "Mot de passe" in str(e) else str(e)
            QMessageBox.warning(self, "Récupération", msg)
            return
        QMessageBox.information(self, "Récupération", "Mot de passe changé. Vous pouvez vous "
                                "connecter.")
        self.accept()


# ================================================================ gestion des comptes
class ChangePasswordDialog(QDialog):
    def __init__(self, parent, accounts):
        super().__init__(parent)
        self.accounts = accounts
        self.setWindowTitle("Changer mon mot de passe")
        form = QFormLayout(self)
        self.old, self.pw1, self.pw2 = _pw(), _pw(), _pw()
        form.addRow("Mot de passe actuel", self.old)
        form.addRow("Nouveau", self.pw1)
        form.addRow("Confirmer", self.pw2)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.apply)
        bb.rejected.connect(self.reject)
        form.addRow(bb)

    def apply(self):
        me = security.user()
        try:
            key, _ = self.accounts.login(me["login"], self.old.text())
            if self.pw1.text() != self.pw2.text():
                raise AuthError("Les deux nouveaux mots de passe sont différents.")
            self.accounts.set_password(key, me["login"], self.pw1.text())
        except AuthError as e:
            QMessageBox.warning(self, "Mot de passe", str(e))
            return
        QMessageBox.information(self, "Mot de passe", "Mot de passe changé.")
        self.accept()


class UsersDialog(QDialog):
    def __init__(self, parent, accounts):
        super().__init__(parent)
        self.accounts = accounts
        self.setWindowTitle("Utilisateurs")
        lay = QVBoxLayout(self)
        self.t = QTableWidget(0, 3)
        self.t.setHorizontalHeaderLabels(["Nom", "Identifiant", "Rôle"])
        self.t.verticalHeader().setVisible(False)
        self.t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.t.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        lay.addWidget(self.t)
        row = QHBoxLayout()
        for text, fn in [("Ajouter", self.add), ("Réinitialiser le mot de passe", self.reset),
                         ("Supprimer", self.remove), ("Nouveau code de secours",
                                                      self.new_code)]:
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
        lay.addLayout(row)
        self.refresh()
        self.resize(620, 360)

    def refresh(self):
        self.t.setRowCount(0)
        for u in self.accounts.users():
            r = self.t.rowCount()
            self.t.insertRow(r)
            for c, v in enumerate([u["display"], u["login"],
                                   "Administrateur" if u["role"] == "admin" else "Utilisateur"]):
                self.t.setItem(r, c, QTableWidgetItem(v))

    def _selected(self):
        r = self.t.currentRow()
        return self.t.item(r, 1).text() if r >= 0 else None

    def add(self):
        d = QDialog(self)
        d.setWindowTitle("Nouvel utilisateur")
        f = QFormLayout(d)
        disp, lg, pw = QLineEdit(), QLineEdit(), _pw()
        role = QComboBox()
        role.addItem("Utilisateur", "user")
        role.addItem("Administrateur", "admin")
        f.addRow("Nom affiché", disp)
        f.addRow("Identifiant", lg)
        f.addRow("Mot de passe provisoire", pw)
        f.addRow("Rôle", role)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        f.addRow(bb)
        if not d.exec():
            return
        try:
            self.accounts.add_user(security.key(), lg.text().strip(), disp.text().strip(),
                                   pw.text(), role.currentData())
        except AuthError as e:
            QMessageBox.warning(self, "Utilisateur", str(e))
            return
        QMessageBox.information(self, "Utilisateur", "Compte créé. Donnez-lui le mot de passe "
                                "provisoire en personne ; il pourra le changer (menu Session).")
        self.refresh()

    def reset(self):
        lg = self._selected()
        if not lg:
            return
        d = QDialog(self)
        d.setWindowTitle(f"Nouveau mot de passe pour {lg}")
        f = QFormLayout(d)
        pw = _pw()
        f.addRow("Mot de passe provisoire", pw)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        f.addRow(bb)
        if d.exec():
            try:
                self.accounts.set_password(security.key(), lg, pw.text())
            except AuthError as e:
                QMessageBox.warning(self, "Utilisateur", str(e))

    def remove(self):
        lg = self._selected()
        if not lg or lg == security.user()["login"]:
            QMessageBox.information(self, "Utilisateur", "Sélectionnez un autre compte que "
                                    "le vôtre.")
            return
        if QMessageBox.question(self, "Supprimer", f"Supprimer le compte « {lg} » ? Les "
                                "données patients ne sont pas touchées.",
                                QMessageBox.Yes | QMessageBox.No,
                                QMessageBox.No) == QMessageBox.Yes:
            try:
                self.accounts.remove(lg)
            except AuthError as e:
                QMessageBox.warning(self, "Utilisateur", str(e))
            self.refresh()

    def new_code(self):
        if QMessageBox.question(self, "Code de secours", "Créer un nouveau code de secours ? "
                                "L'ancien cessera de fonctionner.",
                                QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            RecoveryCodeDialog(self, self.accounts.new_recovery_code(security.key()),
                               first=False).exec()


# ================================================================ verrouillage auto
class AutoLock(QObject):
    """Verrouille après N minutes sans activité : contenu masqué, mot de passe demandé."""

    def __init__(self, app, accounts, minutes):
        super().__init__()
        self.app, self.accounts = app, accounts
        self.minutes = minutes
        self.last = time.monotonic()
        self.locked = False
        app.installEventFilter(self)
        self.timer = QTimer(self, interval=10_000, timeout=self.check)
        if minutes and minutes > 0:
            self.timer.start()

    def eventFilter(self, obj, ev):
        if ev.type() in (QEvent.MouseButtonPress, QEvent.KeyPress, QEvent.Wheel,
                         QEvent.MouseMove):
            self.last = time.monotonic()
        return False

    def check(self):
        if not self.locked and time.monotonic() - self.last > self.minutes * 60:
            self.lock()

    def lock(self):
        if self.locked:
            return
        self.locked = True
        covered = []
        for w in QApplication.topLevelWidgets():
            if w.isVisible() and w.isWindow():
                cover = QWidget(w)
                cover.setStyleSheet(f"background:{theme.PAPER};")
                cover.setAttribute(Qt.WA_StyledBackground, True)
                cover.setGeometry(w.rect())
                cover.show()
                cover.raise_()
                covered.append((w, cover, w.windowTitle()))
                w.setWindowTitle("OrthoConsult – verrouillé")
        dlg = LoginDialog(self.accounts, locked_user=security.user())
        ok = dlg.exec()
        for w, cover, title in covered:
            cover.deleteLater()
            w.setWindowTitle(title)
        self.locked = False
        self.last = time.monotonic()
        if not ok:
            QApplication.exit(0)
