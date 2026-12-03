"""OrthoConsult – lanceur.

Windows : double-cliquer sur ce fichier (extension .pyw = pas de fenêtre noire).
Autre : python3 OrthoConsult.pyw
"""
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def diagnostic():
    """OrthoConsult.exe --diagnostic : écrit diagnostic.txt à côté du programme."""
    import platform
    out = [f"OrthoConsult diagnostic – Python {sys.version.split()[0]} – {platform.platform()}"]
    for name in ("PySide6", "openpyxl", "cryptography", "numpy", "faster_whisper",
                 "ctranslate2", "sounddevice", "llama_cpp"):
        try:
            mod = __import__(name)
            out.append(f"OK   {name} {getattr(mod, '__version__', '')}")
        except BaseException:  # noqa: BLE001
            out.append(f"FAIL {name}\n" + traceback.format_exc())
    try:
        from app import config
        from app.config import MODELS_DIR
        out.append(f"models: {sorted(p.name for p in MODELS_DIR.glob('*'))}")
        from app.voice_engines import LocalAI, Speech
        out.append(f"speech: {Speech.check()}")
        out.append(f"ai: {LocalAI(config.load()).check()}")
    except BaseException:  # noqa: BLE001
        out.append(traceback.format_exc())
    base = Path(sys.executable).parent if getattr(sys, "frozen", False) else \
        Path(__file__).resolve().parent
    (base / "diagnostic.txt").write_text("\n".join(out), encoding="utf-8")
    return 0


def main():
    if "--diagnostic" in sys.argv:
        return diagnostic()
    from PySide6.QtWidgets import QApplication, QMessageBox

    app = QApplication(sys.argv)
    app.setApplicationName("OrthoConsult")
    from PySide6.QtGui import QIcon
    icon = Path(__file__).resolve().parent / "app" / "icon.png"
    if getattr(sys, "frozen", False):
        icon = Path(sys._MEIPASS) / "app" / "icon.png"
    app.setWindowIcon(QIcon(str(icon)))
    app.setStyle("Fusion")
    try:
        from app import config, theme
        theme.apply(app)
        from app import security
        from app.db import DB, migrate_plain_db
        from app.imaging import migrate_images
        from app.login import AutoLock, LoginDialog, SetupDialog
        from app.main_window import MainWindow

        cfg = config.load()
        ddir = config.data_dir(cfg)
        accounts = security.Accounts(ddir)
        plain = ddir / security.PLAIN_DB_FILE
        enc = ddir / security.DB_FILE

        dlg = (LoginDialog(accounts) if accounts.exists()
               else SetupDialog(accounts, plain.exists()))
        if not dlg.exec():
            return 0
        key, user = dlg.result_key, dlg.result_user
        security.start_session(key, user)

        if plain.exists() and not enc.exists():
            migrate_plain_db(plain, enc, key)          # ancienne version : on chiffre
        db = DB(enc, key)
        migrate_images(db, ddir)

        win = MainWindow(db, cfg, ddir, accounts)
        win.show()
        app._autolock = AutoLock(app, accounts, cfg.get("lock_minutes", 10))
    except Exception:  # noqa: BLE001
        QMessageBox.critical(None, "OrthoConsult – erreur au démarrage",
                             traceback.format_exc())
        return 1
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
