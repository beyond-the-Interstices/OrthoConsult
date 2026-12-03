"""Base de données locale (un seul fichier SQLite)."""
import json
import os
import sqlite3
from datetime import date, datetime

SQL = """
CREATE TABLE IF NOT EXISTS patients (
    id          INTEGER PRIMARY KEY,
    code        TEXT UNIQUE NOT NULL,
    last_name   TEXT NOT NULL,
    first_name  TEXT NOT NULL,
    birth_date  TEXT,
    sex         TEXT,
    dominant    TEXT,
    profession  TEXT,
    notes       TEXT,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS consultations (
    id          INTEGER PRIMARY KEY,
    patient_id  INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    joint       TEXT NOT NULL,
    visit_date  TEXT NOT NULL,
    visit_type  TEXT,
    side        TEXT,
    surgeon     TEXT,
    data        TEXT NOT NULL DEFAULT '{}',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS interventions (
    id          INTEGER PRIMARY KEY,
    patient_id  INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    joint       TEXT NOT NULL,
    side        TEXT,
    surg_date   TEXT NOT NULL,
    procedure   TEXT NOT NULL,
    surgeon     TEXT,
    notes       TEXT
);
CREATE TABLE IF NOT EXISTS images (
    id              INTEGER PRIMARY KEY,
    patient_id      INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    consultation_id INTEGER REFERENCES consultations(id) ON DELETE SET NULL,
    joint           TEXT NOT NULL,
    side            TEXT,
    img_date        TEXT NOT NULL,
    kind            TEXT,
    rel_path        TEXT NOT NULL,
    original_name   TEXT,
    notes           TEXT,
    created_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_img_patient ON images(patient_id, img_date);
CREATE INDEX IF NOT EXISTS ix_cons_patient ON consultations(patient_id, visit_date);
CREATE INDEX IF NOT EXISTS ix_int_patient ON interventions(patient_id, surg_date);
"""

VISIT_TYPES = ["Première consultation", "Suivi", "Pré-opératoire", "Post-opératoire"]
SIDES = ["Droit", "Gauche"]
SEXES = ["Homme", "Femme"]


def now():
    return datetime.now().isoformat(timespec="seconds")


def age_at(birth_iso, at_iso=None):
    if not birth_iso:
        return None
    b = date.fromisoformat(birth_iso)
    a = date.fromisoformat(at_iso) if at_iso else date.today()
    return a.year - b.year - ((a.month, a.day) < (b.month, b.day))


class DB:
    """Base SQLite. Avec une clé : chiffrée sur le disque, déchiffrée seulement en mémoire."""

    def __init__(self, path, key=None):
        self.path, self.key = str(path), key
        if key is None:
            self.conn = sqlite3.connect(self.path)
        else:
            from . import security
            self.conn = sqlite3.connect(":memory:")
            if os.path.exists(self.path):
                with open(self.path, "rb") as f:
                    raw = security.decrypt(key, f.read(), security.MAGIC_DB)
                self.conn.deserialize(raw)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SQL)
        self._commit()

    def _commit(self):
        self.conn.commit()
        if self.key is not None:
            from . import security
            security.write_atomic(self.path, security.encrypt(
                self.key, self.conn.serialize(), security.MAGIC_DB))

    # ---------- patients ----------
    def next_code(self):
        row = self.conn.execute(
            "SELECT code FROM patients WHERE code LIKE 'P%' ORDER BY code DESC LIMIT 1").fetchone()
        n = int(row["code"][1:]) + 1 if row else 1
        return f"P{n:04d}"

    def add_patient(self, **p):
        p.setdefault("code", self.next_code())
        p["created_at"] = now()
        cols = ",".join(p)
        cur = self.conn.execute(
            f"INSERT INTO patients ({cols}) VALUES ({','.join('?' * len(p))})", list(p.values()))
        self._commit()
        return cur.lastrowid

    def update_patient(self, pid, **p):
        sets = ",".join(f"{k}=?" for k in p)
        self.conn.execute(f"UPDATE patients SET {sets} WHERE id=?", [*p.values(), pid])
        self._commit()

    def delete_patient(self, pid):
        self.conn.execute("DELETE FROM patients WHERE id=?", (pid,))
        self._commit()

    def patient(self, pid):
        return self.conn.execute("SELECT * FROM patients WHERE id=?", (pid,)).fetchone()

    def patients(self, search=""):
        q = f"%{search.strip()}%"
        return self.conn.execute(
            "SELECT * FROM patients WHERE last_name LIKE ? OR first_name LIKE ? OR code LIKE ?"
            " ORDER BY last_name COLLATE NOCASE, first_name COLLATE NOCASE", (q, q, q)).fetchall()

    # ---------- consultations ----------
    def save_consultation(self, cid, patient_id, joint, visit_date, visit_type, side,
                          surgeon, data):
        payload = json.dumps(data, ensure_ascii=False)
        if cid:
            self.conn.execute(
                "UPDATE consultations SET visit_date=?, visit_type=?, side=?, surgeon=?,"
                " data=?, updated_at=? WHERE id=?",
                (visit_date, visit_type, side, surgeon, payload, now(), cid))
        else:
            cur = self.conn.execute(
                "INSERT INTO consultations (patient_id, joint, visit_date, visit_type, side,"
                " surgeon, data, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (patient_id, joint, visit_date, visit_type, side, surgeon, payload, now(), now()))
            cid = cur.lastrowid
        self._commit()
        return cid

    def delete_consultation(self, cid):
        self.conn.execute("DELETE FROM consultations WHERE id=?", (cid,))
        self._commit()

    def consultation(self, cid):
        return self.conn.execute("SELECT * FROM consultations WHERE id=?", (cid,)).fetchone()

    def consultations(self, patient_id=None):
        if patient_id is None:
            return self.conn.execute(
                "SELECT * FROM consultations ORDER BY patient_id, visit_date").fetchall()
        return self.conn.execute(
            "SELECT * FROM consultations WHERE patient_id=? ORDER BY visit_date",
            (patient_id,)).fetchall()

    # ---------- interventions ----------
    def save_intervention(self, iid, patient_id, joint, side, surg_date, procedure,
                          surgeon, notes):
        if iid:
            self.conn.execute(
                "UPDATE interventions SET side=?, surg_date=?, procedure=?, surgeon=?, notes=?"
                " WHERE id=?", (side, surg_date, procedure, surgeon, notes, iid))
        else:
            cur = self.conn.execute(
                "INSERT INTO interventions (patient_id, joint, side, surg_date, procedure,"
                " surgeon, notes) VALUES (?,?,?,?,?,?,?)",
                (patient_id, joint, side, surg_date, procedure, surgeon, notes))
            iid = cur.lastrowid
        self._commit()
        return iid

    def delete_intervention(self, iid):
        self.conn.execute("DELETE FROM interventions WHERE id=?", (iid,))
        self._commit()

    def interventions(self, patient_id=None):
        if patient_id is None:
            return self.conn.execute(
                "SELECT * FROM interventions ORDER BY patient_id, surg_date").fetchall()
        return self.conn.execute(
            "SELECT * FROM interventions WHERE patient_id=? ORDER BY surg_date",
            (patient_id,)).fetchall()

    # ---------- images ----------
    def add_image(self, patient_id, joint, side, img_date, kind, rel_path, original_name,
                  consultation_id=None, notes=None):
        cur = self.conn.execute(
            "INSERT INTO images (patient_id, consultation_id, joint, side, img_date, kind,"
            " rel_path, original_name, notes, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (patient_id, consultation_id, joint, side, img_date, kind, rel_path,
             original_name, notes, now()))
        self._commit()
        return cur.lastrowid

    def update_image(self, iid, **f):
        sets = ",".join(f"{k}=?" for k in f)
        self.conn.execute(f"UPDATE images SET {sets} WHERE id=?", [*f.values(), iid])
        self._commit()

    def delete_image(self, iid):
        self.conn.execute("DELETE FROM images WHERE id=?", (iid,))
        self._commit()

    def image(self, iid):
        return self.conn.execute("SELECT * FROM images WHERE id=?", (iid,)).fetchone()

    def images(self, patient_id=None):
        if patient_id is None:
            return self.conn.execute(
                "SELECT * FROM images ORDER BY patient_id, img_date, id").fetchall()
        return self.conn.execute(
            "SELECT * FROM images WHERE patient_id=? ORDER BY img_date, id",
            (patient_id,)).fetchall()

    def last_surgery_before(self, patient_id, joint, side, at_iso):
        return self.conn.execute(
            "SELECT * FROM interventions WHERE patient_id=? AND joint=? AND side=?"
            " AND surg_date<=? ORDER BY surg_date DESC LIMIT 1",
            (patient_id, joint, side, at_iso)).fetchone()


def postop_delay(db, cons):
    """Délai depuis la dernière intervention du même côté (jours) ou None."""
    s = db.last_surgery_before(cons["patient_id"], cons["joint"], cons["side"],
                               cons["visit_date"])
    if not s:
        return None
    return (date.fromisoformat(cons["visit_date"]) - date.fromisoformat(s["surg_date"])).days


def format_delay(days):
    if days is None:
        return ""
    if days < 60:
        return f"J+{days}"
    if days < 730:
        return f"M+{round(days / 30.44)}"
    return f"A+{days / 365.25:.1f}"


def migrate_plain_db(plain_path, enc_path, key):
    """Chiffre une ancienne base en clair, puis efface l'original."""
    from . import security
    src = sqlite3.connect(str(plain_path))
    raw = src.serialize()
    src.close()
    security.write_atomic(enc_path, security.encrypt(key, raw, security.MAGIC_DB))
    security.shred(plain_path)
