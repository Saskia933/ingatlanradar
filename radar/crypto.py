"""Jelszavas titkosítás (AES-256-GCM, PBKDF2-SHA256 kulcsképzés, gzip tömörítés).

Ugyanezt a formátumot a böngészős felület (index.html) Web Crypto API-val olvassa és írja.
"""
import base64
import gzip
import json
import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

ITERACIO = 250_000
_kulcs_cache = {}


def _kulcs(jelszo: str, so: bytes, iteracio: int) -> bytes:
    k = (jelszo, so, iteracio)
    if k not in _kulcs_cache:
        kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=so, iterations=iteracio)
        _kulcs_cache[k] = kdf.derive(jelszo.encode("utf-8"))
    return _kulcs_cache[k]


def titkosit(adat, jelszo: str) -> str:
    nyers = gzip.compress(json.dumps(adat, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), mtime=0)
    so = os.urandom(16)
    iv = os.urandom(12)
    ct = AESGCM(_kulcs(jelszo, so, ITERACIO)).encrypt(iv, nyers, None)
    b = lambda x: base64.b64encode(x).decode("ascii")
    return json.dumps({"v": 1, "kdf": "PBKDF2-SHA256", "iter": ITERACIO, "salt": b(so), "iv": b(iv), "ct": b(ct)})


class RosszJelszo(Exception):
    pass


def visszafejt(szoveg: str, jelszo: str):
    d = json.loads(szoveg)
    so = base64.b64decode(d["salt"])
    iv = base64.b64decode(d["iv"])
    ct = base64.b64decode(d["ct"])
    try:
        nyers = AESGCM(_kulcs(jelszo, so, int(d.get("iter", ITERACIO)))).decrypt(iv, ct, None)
    except Exception as e:  # InvalidTag
        raise RosszJelszo("Hibás jelszó vagy sérült adatfájl") from e
    return json.loads(gzip.decompress(nyers).decode("utf-8"))
