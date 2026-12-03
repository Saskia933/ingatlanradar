"""Belépési pont a GitHub Actions számára.

Módok:
  scheduled  – óránként indul, de csak a beállított időpontokban (pl. 08:00, 18:00) dolgozik
  run        – azonnali keresés („Keresés indítása most” gomb)
  test_email – tesztértesítés küldése
"""
import datetime as dt
import json
import os
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

GYOKER = Path(__file__).resolve().parent.parent
ADAT = GYOKER / "data"
RADAR_FAJL = ADAT / "radar.enc"
FELH_FAJL = ADAT / "felhasznalo.enc"
UTEMEZES_FAJL = ADAT / "utemezes.json"
ALLAPOT_FAJL = ADAT / "allapot.json"
TZ = ZoneInfo("Europe/Budapest")


def _json(p, alap):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return alap


def esedekes_idopont(most_helyi, idopontok, utolso_slot):
    """A legutóbbi, már elmúlt tervezett időpont, ha még nem futott le. Különben None."""
    jeloltek = []
    for nap_elteres in (0, 1):
        nap = (most_helyi - dt.timedelta(days=nap_elteres)).date()
        for t in idopontok:
            try:
                o, p = map(int, t.split(":"))
            except ValueError:
                continue
            slot = dt.datetime(nap.year, nap.month, nap.day, o, p, tzinfo=TZ)
            if slot <= most_helyi:
                jeloltek.append(slot)
    if not jeloltek:
        return None
    legutobbi = max(jeloltek)
    if utolso_slot and legutobbi.isoformat() <= utolso_slot:
        return None
    return legutobbi


def main():
    mod = (os.environ.get("MODE") or (sys.argv[1] if len(sys.argv) > 1 else "scheduled")).strip()
    if mod not in ("scheduled", "run", "test_email"):
        mod = "scheduled"
    most_utc = dt.datetime.now(dt.timezone.utc)
    most_helyi = most_utc.astimezone(TZ)
    allapot = _json(ALLAPOT_FAJL, {})
    slot = None
    if mod == "scheduled":
        idopontok = _json(UTEMEZES_FAJL, {}).get("idopontok") or ["08:00", "18:00"]
        slot = esedekes_idopont(most_helyi, idopontok, allapot.get("utolso_slot"))
        if slot is None:
            print(f"Nincs esedékes keresés ({most_helyi:%Y-%m-%d %H:%M}, időpontok: {', '.join(idopontok)}).")
            return 0

    # ettől a ponttól kellenek a külső csomagok
    from . import crypto, geo as geomod, notify, pipeline
    from .sources import email_alerts

    jelszo = os.environ.get("RADAR_JELSZO", "")
    if not jelszo:
        print("HIBA: a RADAR_JELSZO titok nincs beállítva a GitHub tárolóban (Settings → Secrets and variables → Actions).")
        return 1
    try:
        felh = crypto.visszafejt(FELH_FAJL.read_text(), jelszo) if FELH_FAJL.exists() else {}
    except crypto.RosszJelszo:
        print("HIBA: a RADAR_JELSZO nem egyezik a felületen megadott jelszóval.")
        return 1
    radar = crypto.visszafejt(RADAR_FAJL.read_text(), jelszo) if RADAR_FAJL.exists() else pipeline.ures_radar()

    gmail = os.environ.get("GMAIL_CIM", "").strip()
    gmail_jelszo = os.environ.get("GMAIL_ALKALMAZAS_JELSZO", "").replace(" ", "").strip()
    from .config import beallitasok
    b = beallitasok(felh)
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    app_url = f"https://{repo.split('/')[0]}.github.io/{repo.split('/')[1]}/" if "/" in repo else ""

    kuldo = None
    if gmail and gmail_jelszo:
        def kuldo(cimzett, targy, szoveg, html):
            notify.kuld(gmail, gmail_jelszo, cimzett, targy, szoveg, html)

    ido = most_utc.isoformat(timespec="seconds")

    if mod == "test_email":
        cimzett = (b.get("ertesitesi_email") or "").strip()
        bejegyzes = {"datum": ido, "tipus": "teszt"}
        if not cimzett:
            bejegyzes.update(statusz="hiba", hiba="Nincs megadva értesítési e-mail-cím a Beállításokban.")
        elif not kuldo:
            bejegyzes.update(statusz="hiba", hiba="A GMAIL_CIM és GMAIL_ALKALMAZAS_JELSZO titok nincs beállítva.")
        else:
            ingatlanok = [i for i in radar["ingatlanok"].values() if i["ertekeles"]["kategoria"] != "kizart"]
            ingatlanok.sort(key=lambda i: -(i.get("pontozas", {}).get("pont") or 0))
            if ingatlanok:
                tetelek = [{"esemeny": "uj_megfelelo", "reszlet": "TESZTÉRTESÍTÉS – ez egy meglévő találat mintaként.", "ingatlan": ingatlanok[0]}]
                targy, szoveg, html = notify.level_osszeallitas(tetelek, app_url)
                targy = "[TESZT] " + targy
            else:
                targy = "[TESZT] IngatlanRadar tesztértesítés"
                szoveg = "Az e-mail-küldés működik. Még nincs megjelenítendő találat."
                html = "<p>Az e-mail-küldés működik. Még nincs megjelenítendő találat.</p>"
            try:
                kuldo(cimzett, targy, szoveg, html)
                bejegyzes.update(statusz="elküldve", targy=targy)
            except Exception as e:
                bejegyzes.update(statusz="hiba", hiba=str(e)[:300])
        radar["ertesitesek"]["naplo"].append(bejegyzes)
        RADAR_FAJL.write_text(crypto.titkosit(radar, jelszo))
        print("Tesztértesítés:", bejegyzes["statusz"], bejegyzes.get("hiba", ""))
        return 0

    gyujtok = {}
    if b["email_forras"].get("aktiv", True):
        if gmail and gmail_jelszo:
            domainek = b["email_forras"]["portal_domainek"]
            feloldo = email_alerts.kovetolink_feloldo()

            def email_gyujto(radar, b):
                mar = set(radar.get("feldolgozott_levelek", []))
                lista, uj_id, info = email_alerts.gyujt(gmail, gmail_jelszo, domainek, mar,
                                                       b["email_forras"].get("visszatekintes_nap", 14),
                                                       radar.get("utolso_futas"), feloldo)
                radar["feldolgozott_levelek"] = (radar.get("feldolgozott_levelek", []) + uj_id)[-3000:]
                return lista, info
            gyujtok["email"] = email_gyujto
        else:
            def nincs(radar, b):
                raise RuntimeError("A Gmail-hozzáférés (GMAIL_CIM, GMAIL_ALKALMAZAS_JELSZO) nincs beállítva.")
            gyujtok["email"] = nincs

    g = geomod.Geo(radar.setdefault("geo_cache", {}))
    naplo = pipeline.futtat(radar, felh, g, gyujtok, ido, kuldo, app_url)
    naplo["mod"] = "ütemezett" if mod == "scheduled" else "kézi indítás"
    RADAR_FAJL.write_text(crypto.titkosit(radar, jelszo))
    allapot["utolso_futas"] = ido
    if slot is not None:
        allapot["utolso_slot"] = slot.isoformat()
    ALLAPOT_FAJL.write_text(json.dumps(allapot, ensure_ascii=False, indent=1))
    print(f"Kész: {naplo['ingatlanok_szama']} ingatlan, {naplo['uj_ingatlanok']} új, "
          f"{naplo['arvaltozasok']} árváltozás, {len(naplo['hibak'])} hiba/figyelmeztetés.")
    for h in naplo["hibak"]:
        # a napló nyilvános lehet: személyes adatot nem írunk ki
        print(" -", h[:200])
    return 0


if __name__ == "__main__":
    sys.exit(main())
