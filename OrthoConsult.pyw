"""OrthoConsult – lanceur.

Windows : double-cliquer sur ce fichier (extension .pyw = pas de fenêtre noire).
Autre : python3 OrthoConsult.pyw
"""
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def main():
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
        from app.db import DB
        from app.main_window import MainWindow

        cfg = config.load()
        ddir = config.data_dir(cfg)
        db = DB(str(ddir / "orthoconsult.sqlite"))
        win = MainWindow(db, cfg, ddir)
        win.show()
    except Exception:  # noqa: BLE001
        QMessageBox.critical(None, "OrthoConsult – erreur au démarrage",
                             traceback.format_exc())
        return 1
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
