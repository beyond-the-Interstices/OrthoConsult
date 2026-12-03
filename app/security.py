"""Chiffrement des données patients et comptes utilisateurs.

Principe
- Toutes les données (base + images) sont chiffrées avec UNE clé de données aléatoire
  (AES-256-GCM). Sur le disque, rien n'est lisible sans cette clé.
- Chaque utilisateur possède une copie de cette clé, elle-même chiffrée avec une clé
  dérivée de SON mot de passe (scrypt). Le mot de passe n'est jamais stocké.
- Un code de secours (affiché une seule fois à la création) permet de récupérer l'accès
  si tous les mots de passe sont oubliés. Sans mot de passe ni code de secours, les
  données sont définitivement illisibles : c'est voulu.
- La base est déchiffrée uniquement en mémoire, jamais en clair sur le disque.
"""
import base64
import hashlib
import json
import os
import secrets
import uuid
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC_DB = b"OCDB1"
MAGIC_IMG = b"OCIM1"
USERS_FILE = "users.json"
DB_FILE = "orthoconsult.db.enc"
PLAIN_DB_FILE = "orthoconsult.sqlite"          # ancienne version non chiffrée
MIN_PASSWORD = 8

_session = {"key": None, "user": None}


class AuthError(Exception):
    pass


# ------------------------------------------------------------------ primitives
def _b64(b):
    return base64.b64encode(b).decode()


def _unb64(s):
    return base64.b64decode(s.encode())


def _kdf(secret, salt):
    return hashlib.scrypt(secret.encode("utf-8"), salt=salt, n=2 ** 15, r=8, p=1,
                          maxmem=64 * 1024 * 1024, dklen=32)


def encrypt(key, data, magic):
    nonce = os.urandom(12)
    return magic + nonce + AESGCM(key).encrypt(nonce, data, magic)


def decrypt(key, blob, magic):
    if not blob.startswith(magic):
        raise ValueError("Fichier non reconnu")
    nonce = blob[len(magic):len(magic) + 12]
    return AESGCM(key).decrypt(nonce, blob[len(magic) + 12:], magic)


def _wrap(data_key, secret):
    salt = os.urandom(16)
    nonce = os.urandom(12)
    ct = AESGCM(_kdf(secret, salt)).encrypt(nonce, data_key, b"wrap")
    return {"salt": _b64(salt), "nonce": _b64(nonce), "wrapped": _b64(ct)}


def _unwrap(entry, secret):
    try:
        return AESGCM(_kdf(secret, _unb64(entry["salt"]))).decrypt(
            _unb64(entry["nonce"]), _unb64(entry["wrapped"]), b"wrap")
    except Exception as e:  # noqa: BLE001
        raise AuthError("Mot de passe incorrect.") from e


def write_atomic(path, data):
    path = Path(path)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def shred(path):
    """Écrase puis supprime un fichier en clair (au mieux : un SSD peut garder des copies)."""
    path = Path(path)
    try:
        size = path.stat().st_size
        with open(path, "r+b") as f:
            f.write(os.urandom(size))
            f.flush()
            os.fsync(f.fileno())
        path.unlink()
    except OSError:
        pass


def recovery_code():
    raw = base64.b32encode(secrets.token_bytes(15)).decode()       # 24 caractères
    return "-".join(raw[i:i + 4] for i in range(0, 24, 4))


def normalize_code(code):
    return code.replace("-", "").replace(" ", "").upper()


# ------------------------------------------------------------------ comptes
class Accounts:
    def __init__(self, data_dir):
        self.path = Path(data_dir) / USERS_FILE
        self.data = json.loads(self.path.read_text(encoding="utf-8")) \
            if self.path.exists() else None

    def exists(self):
        return self.data is not None and bool(self.data.get("users"))

    def users(self):
        return list(self.data["users"]) if self.data else []

    def _save(self):
        write_atomic(self.path, json.dumps(self.data, indent=2, ensure_ascii=False)
                     .encode("utf-8"))

    def create_first_admin(self, login, display, password):
        """Première installation : crée la clé de données, l'admin et le code de secours."""
        check_password(password)
        data_key = AESGCM.generate_key(bit_length=256)
        code = recovery_code()
        self.data = {"version": 1,
                     "recovery": _wrap(data_key, normalize_code(code)),
                     "users": []}
        self._add(data_key, login, display, password, "admin")
        return data_key, code

    def _add(self, data_key, login, display, password, role):
        if any(u["login"].lower() == login.lower() for u in self.data["users"]):
            raise AuthError("Cet identifiant existe déjà.")
        self.data["users"].append({"id": uuid.uuid4().hex[:8], "login": login,
                                   "display": display, "role": role,
                                   **_wrap(data_key, password)})
        self._save()

    def add_user(self, data_key, login, display, password, role="user"):
        check_password(password)
        self._add(data_key, login, display, password, role)

    def find(self, login):
        u = next((u for u in self.data["users"] if u["login"].lower() == login.lower()),
                 None)
        if not u:
            raise AuthError("Identifiant inconnu.")
        return u

    def login(self, login, password):
        u = self.find(login)
        return _unwrap(u, password), u

    def set_password(self, data_key, login, new_password):
        check_password(new_password)
        u = self.find(login)
        u.update(_wrap(data_key, new_password))
        self._save()

    def recover(self, code):
        return _unwrap(self.data["recovery"], normalize_code(code))

    def new_recovery_code(self, data_key):
        code = recovery_code()
        self.data["recovery"] = _wrap(data_key, normalize_code(code))
        self._save()
        return code

    def remove(self, login):
        u = self.find(login)
        admins = [x for x in self.data["users"] if x["role"] == "admin"]
        if u["role"] == "admin" and len(admins) == 1:
            raise AuthError("Impossible de supprimer le dernier administrateur.")
        self.data["users"].remove(u)
        self._save()


def check_password(pw):
    if len(pw) < MIN_PASSWORD:
        raise AuthError(f"Le mot de passe doit faire au moins {MIN_PASSWORD} caractères.")


# ------------------------------------------------------------------ session
def start_session(key, user):
    _session["key"], _session["user"] = key, user


def key():
    if _session["key"] is None:
        raise RuntimeError("Aucune session ouverte")
    return _session["key"]


def user():
    return _session["user"]


def is_admin():
    return bool(_session["user"]) and _session["user"]["role"] == "admin"


def encrypt_file_bytes(data):
    return encrypt(key(), data, MAGIC_IMG)


def decrypt_file_bytes(blob):
    return decrypt(key(), blob, MAGIC_IMG)
