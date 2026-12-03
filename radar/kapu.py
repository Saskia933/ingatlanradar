"""Gyors ellenőrzés (csak a Python alapcsomagjaival): esedékes-e most ütemezett keresés."""
import datetime as dt
import os

from .main import ALLAPOT_FAJL, TZ, UTEMEZES_FAJL, _json, esedekes_idopont

if __name__ == "__main__":
    mod = os.environ.get("MODE", "scheduled")
    if mod != "scheduled":
        print("esedekes=igen")
    else:
        idopontok = _json(UTEMEZES_FAJL, {}).get("idopontok") or ["08:00", "18:00"]
        s = esedekes_idopont(dt.datetime.now(dt.timezone.utc).astimezone(TZ), idopontok, _json(ALLAPOT_FAJL, {}).get("utolso_slot"))
        print("esedekes=" + ("igen" if s else "nem"))
