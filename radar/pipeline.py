"""Egy keresési futás: gyűjtés → tárolás/ártörténet → elemzés → összevonás → értékelés → értesítés."""
import datetime as dt
import hashlib
import statistics
import traceback

from . import config, dedupe, evaluate, notify, scoring, textparse as tp
from .sources import FORRAS_KATALOGUS, PORTALOK, portal_nev

UJRAHIRDETES_NAP = 30


def lid_of(url):
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]


def _nap(a, b):
    try:
        return (dt.datetime.fromisoformat(b) - dt.datetime.fromisoformat(a)).days
    except (TypeError, ValueError):
        return None


def ures_radar():
    return {"verzio": 1, "hirdetesek": {}, "ingatlanok": {}, "geo_cache": {}, "feldolgozott_levelek": [],
            "ertesitesek": {"elkuldott": {}, "fuggo": [], "naplo": []}, "futasok": [], "forras_statusz": {},
            "pid_aliasok": {}}


def kezi_hirdetesek(felh):
    ki = []
    for k in (felh or {}).get("kezi_hirdetesek", []):
        url = (k.get("url") or "").strip() or f"kezi:{k['id']}"
        st = {}
        for mezo, kulcs in (("ar", "ar"), ("alapterulet", "alapterulet"), ("telek", "telek")):
            try:
                if k.get(kulcs) not in (None, ""):
                    st[mezo] = float(str(k[kulcs]).replace(" ", "").replace(",", "."))
            except ValueError:
                pass
        if "ar" in st:
            st["ar"] = int(st["ar"]) if st["ar"] > 1000 else int(st["ar"] * 1_000_000)
        if k.get("telepules"):
            st["telepules"] = k["telepules"]
        if k.get("utca"):
            st["cim"] = k["utca"]
        ki.append({"forras": "kezi", "portal": url.split("/")[2] if url.startswith("http") else "kézi", "url": url,
                   "cim_sor": k.get("cim") or "", "leiras": k.get("leiras") or "", "strukturalt": st, "kep": None,
                   "eszlelve": k.get("hozzaadva")})
    return ki


def _hirdetes_ar(h):
    st = h.get("strukturalt") or {}
    if st.get("ar"):
        return int(st["ar"])
    return tp.ar_kinyeres((h.get("leiras") or "") + " " + (h.get("kiegeszites") or ""))


def frissit_hirdetesek(radar, nyers, ido, felh):
    esemenyek = []  # {'tipus','lid', ...}
    inaktiv = (felh or {}).get("inaktiv_jelolesek", {})
    for n in nyers:
        lid = lid_of(n["url"])
        h = radar["hirdetesek"].get(lid)
        ar = None
        if h is None:
            h = {"id": lid, "forras": n["forras"], "portal": n.get("portal"), "url": n["url"], "cim_sor": n.get("cim_sor") or "",
                 "leiras": n.get("leiras") or "", "strukturalt": n.get("strukturalt") or {}, "kep": n.get("kep"),
                 "elso_eszleles": ido, "utolso_eszleles": ido, "ar_tortenet": [], "esemenyek": []}
            radar["hirdetesek"][lid] = h
            ar = _hirdetes_ar(h)
            if ar:
                h["ar_tortenet"].append({"ar": ar, "datum": ido})
            h["esemenyek"].append({"tipus": "uj_hirdetes", "datum": ido})
            esemenyek.append({"tipus": "uj_hirdetes", "lid": lid})
            continue
        # meglévő hirdetés
        jeloles = inaktiv.get(lid)
        if jeloles and jeloles < ido and h["utolso_eszleles"] <= jeloles and n["forras"] != "kezi":
            h["esemenyek"].append({"tipus": "visszatert", "datum": ido})
            esemenyek.append({"tipus": "visszatert", "lid": lid, "datum": ido})
        h["utolso_eszleles"] = ido
        if len(n.get("leiras") or "") >= len(h.get("leiras") or "") or n["forras"] == "kezi":
            h["leiras"] = n.get("leiras") or h.get("leiras") or ""
        if len(n.get("cim_sor") or "") > len(h.get("cim_sor") or "") or n["forras"] == "kezi":
            h["cim_sor"] = n.get("cim_sor") or h["cim_sor"]
        st = dict(h.get("strukturalt") or {})
        st.update({k: v for k, v in (n.get("strukturalt") or {}).items() if v not in (None, "")})
        h["strukturalt"] = st
        if n.get("kep"):
            h["kep"] = n["kep"]
        ar = _hirdetes_ar(h)
        if ar and (not h["ar_tortenet"] or h["ar_tortenet"][-1]["ar"] != ar):
            elozo = h["ar_tortenet"][-1]["ar"] if h["ar_tortenet"] else None
            h["ar_tortenet"].append({"ar": ar, "datum": ido})
            if elozo:
                tipus = "arcsokkenes" if ar < elozo else "aremelkedes"
                h["esemenyek"].append({"tipus": tipus, "datum": ido, "regi": elozo, "uj": ar})
                esemenyek.append({"tipus": tipus, "lid": lid, "regi": elozo, "uj": ar})
    return esemenyek


def hirdetes_aktiv(h, felh):
    jel = (felh or {}).get("inaktiv_jelolesek", {}).get(h["id"])
    return not (jel and jel >= h["utolso_eszleles"])


def _osszevont_adat(lidek, radar):
    szovegek, latott = [], set()
    st = {}
    for lid in sorted(lidek, key=lambda l: radar["hirdetesek"][l]["utolso_eszleles"]):
        h = radar["hirdetesek"][lid]
        for s in (h.get("leiras"), h.get("kiegeszites")):
            if s and s.strip() and s.strip() not in latott:
                latott.add(s.strip())
                szovegek.append(s.strip())
        st.update({k: v for k, v in (h.get("strukturalt") or {}).items() if v not in (None, "")})
    cim_sorok = " | ".join(radar["hirdetesek"][l].get("cim_sor") or "" for l in lidek)[:600]
    st["cim_sor"] = cim_sorok
    return tp.elemez("\n\n".join(szovegek), st)


def _elteresek(lidek, elemzesek, radar):
    ki = []
    for mezo, nev in (("ar", "Ár"), ("lakoterulet", "Lakóterület / alapterület"), ("telek", "Telekméret"), ("falazat", "Falazat")):
        ertekek = {}
        for l in lidek:
            v = elemzesek[l][mezo]["ertek"]
            if v is not None:
                ertekek[portal_nev(radar["hirdetesek"][l].get("portal") or "")] = v
        if len(set(map(str, ertekek.values()))) > 1:
            ki.append({"mezo": nev, "ertekek": ertekek})
    return ki


def ar_osszegzes(lidek, radar, felh):
    pontok = []
    for l in lidek:
        h = radar["hirdetesek"][l]
        for p in h["ar_tortenet"]:
            pontok.append({"datum": p["datum"], "ar": p["ar"], "portal": portal_nev(h.get("portal") or ""), "lid": l})
    pontok.sort(key=lambda x: x["datum"])
    if not pontok:
        return {"tortenet": []}
    aktivak = [radar["hirdetesek"][l] for l in lidek if hirdetes_aktiv(radar["hirdetesek"][l], felh) and radar["hirdetesek"][l]["ar_tortenet"]]
    forras = max(aktivak or [radar["hirdetesek"][l] for l in lidek if radar["hirdetesek"][l]["ar_tortenet"]],
                 key=lambda h: h["utolso_eszleles"])
    aktualis = forras["ar_tortenet"][-1]["ar"]
    elso = pontok[0]["ar"]
    valtozasok = [p for i, p in enumerate(pontok) if i > 0 and p["ar"] != pontok[i - 1]["ar"]]
    return {"elso_ar": elso, "aktualis_ar": aktualis, "legalacsonyabb_ar": min(p["ar"] for p in pontok),
            "valtozas_ft": aktualis - elso, "valtozas_szazalek": round((aktualis - elso) / elso * 100, 1) if elso else None,
            "utolso_valtozas": valtozasok[-1]["datum"] if valtozasok else None, "tortenet": pontok}


def futtat(radar, felh, geo, gyujtok, ido, kuldo=None, alkalmazas_url=""):
    """gyujtok: {forras_id: callable(radar, beallitasok) -> (nyers_lista, info)}
    kuldo: callable(cimzett, targy, szoveg, html) – hibánál kivételt dob."""
    b = config.beallitasok(felh)
    felh = felh or {}
    naplo = {"kezdete": ido, "forrasok": {}, "uj_ingatlanok": 0, "uj_hirdetesek": 0, "arvaltozasok": 0,
             "hibak": [], "ertesitesek": None}
    nyers = []
    for fid, fn in gyujtok.items():
        fs = radar["forras_statusz"].setdefault(fid, {})
        try:
            lista, info = fn(radar, b)
            nyers.extend(lista)
            fs.update({"utolso_siker": ido, "hiba": None, "utolso_talalat": len(lista)})
            naplo["forrasok"][fid] = {"ok": True, "talalat": len(lista), "info": info}
            for h in (info or {}).get("hibak", []):
                naplo["hibak"].append(f"{fid}: {h}")
        except Exception as e:
            fs.update({"utolso_hiba": ido, "hiba": str(e)[:300]})
            naplo["forrasok"][fid] = {"ok": False, "hiba": str(e)[:300]}
            naplo["hibak"].append(f"{fid}: {e}")
            traceback.print_exc()
    kezi = kezi_hirdetesek(felh)
    nyers.extend(kezi)
    radar["forras_statusz"].setdefault("kezi", {}).update({"utolso_siker": ido, "utolso_talalat": len(kezi), "hiba": None})
    naplo["forrasok"]["kezi"] = {"ok": True, "talalat": len(kezi)}

    elozo_pid_ar = {pid: (ing.get("ar") or {}).get("aktualis_ar") for pid, ing in radar["ingatlanok"].items()}
    elozo_kat = {pid: ing["ertekeles"]["kategoria"] for pid, ing in radar["ingatlanok"].items()}
    elozo_lid2pid = {l: pid for pid, ing in radar["ingatlanok"].items() for l in ing["hirdetesek"]}

    esemenyek = frissit_hirdetesek(radar, nyers, ido, felh)
    naplo["uj_hirdetesek"] = sum(1 for e in esemenyek if e["tipus"] == "uj_hirdetes")
    naplo["arvaltozasok"] = sum(1 for e in esemenyek if e["tipus"] in ("arcsokkenes", "aremelkedes"))

    # felhasználói kiegészítő szövegek
    for lid, szoveg in (felh.get("kiegeszito_szovegek") or {}).items():
        if lid in radar["hirdetesek"]:
            radar["hirdetesek"][lid]["kiegeszites"] = szoveg

    # hirdetésenkénti elemzés
    elemzesek = {}
    for lid, h in radar["hirdetesek"].items():
        st = dict(h.get("strukturalt") or {})
        st["cim_sor"] = h.get("cim_sor")
        elemzesek[lid] = tp.elemez(((h.get("leiras") or "") + "\n\n" + (h.get("kiegeszites") or "")).strip(), st)

    csoportok, lehetseges, egyezes_indok = dedupe.csoportosit(
        radar["hirdetesek"], elemzesek, set(felh.get("szetvalasztasok") or []), felh.get("osszevonasok") or [])

    # régi azonosítók átirányítása (kedvencek, megjegyzések ne vesszenek el)
    for pid, lidek in csoportok.items():
        for l in lidek:
            regi = elozo_lid2pid.get(l)
            if regi and regi != pid and regi not in csoportok:
                radar["pid_aliasok"][regi] = pid

    origo = (b["kiindulopont"]["lat"], b["kiindulopont"]["lon"])
    uj_ingatlanok = {}
    for pid, lidek in csoportok.items():
        adat = _osszevont_adat(lidek, radar)
        hely_geo = None
        if adat.get("hely"):
            pont = geo.helymeghatarozas(adat["hely"], adat.get("cim"))
            if pont:
                ut = geo.kozuti_tavolsag(origo, (pont["lat"], pont["lon"]))
                hely_geo = {"lat": pont["lat"], "lon": pont["lon"], "pontossag": pont["pontossag"], "leiras": pont["leiras"],
                            "km": ut["km"] if ut else None, "perc": ut["perc"] if ut else None,
                            "szolgaltato": ut["szolgaltato"] if ut else None}
        ertek = evaluate.ertekel(adat, hely_geo, b)
        hirdetesek = [radar["hirdetesek"][l] for l in lidek]
        elso = min(h["elso_eszleles"] for h in hirdetesek)
        utolso = max(h["utolso_eszleles"] for h in hirdetesek)
        hely = adat.get("hely") or {}
        telep = (hely.get("telepules") or "Ismeretlen település") + (f" {hely['kerulet']}. kerület" if hely.get("kerulet") else "")
        lt = adat["lakoterulet"]["ertek"]
        uj_ingatlanok[pid] = {
            "id": pid, "hirdetesek": lidek, "adat": adat, "geo": hely_geo, "ertekeles": ertek,
            "megnevezes": f"Családi ház, {telep}" + (f", {lt:g} m²" if lt else ""),
            "elso_eszleles": elso, "utolso_eszleles": utolso,
            "aktiv": any(hirdetes_aktiv(h, felh) for h in hirdetesek),
            "forrasok": [{"lid": h["id"], "portal": portal_nev(h.get("portal") or ""), "url": h["url"] if h["url"].startswith("http") else None,
                          "ar": h["ar_tortenet"][-1]["ar"] if h["ar_tortenet"] else None, "elso": h["elso_eszleles"],
                          "utolso": h["utolso_eszleles"], "aktiv": hirdetes_aktiv(h, felh), "forras": h["forras"],
                          "cim_sor": (h.get("cim_sor") or "")[:300], "kep": h.get("kep"),
                          "van_leiras": bool((h.get("leiras") or h.get("kiegeszites") or "").strip())} for h in hirdetesek],
            "linkek": [h["url"] for h in hirdetesek if h["url"].startswith("http")],
            "kep": next((h["kep"] for h in hirdetesek if h.get("kep")), None),
            "elteresek": _elteresek(lidek, elemzesek, radar),
            "lehetseges_duplikatum": lehetseges.get(pid, []),
            "egyezes_indok": egyezes_indok.get(pid, []),
            "ar": ar_osszegzes(lidek, radar, felh),
            "fenykep_elemzes": {"allapot": "nem aktív", "indok": "Ingyenes, jogtiszta automatikus képelemzés nem érhető el; a modul a beállításokban jelölhető be később."},
        }

    # piaci összehasonlítás és pontozás
    m2arak = [i["adat"]["ar"]["ertek"] / i["adat"]["lakoterulet"]["ertek"] for i in uj_ingatlanok.values()
              if i["adat"]["ar"]["ertek"] and i["adat"]["lakoterulet"]["ertek"] and i["ertekeles"]["kategoria"] != "kizart"]
    piaci = statistics.median(m2arak) if len(m2arak) >= 5 else None
    for ing in uj_ingatlanok.values():
        if ing["ertekeles"]["kategoria"] != "kizart":
            ing["pontozas"] = scoring.pontoz(ing["adat"], ing["geo"], ing["ertekeles"], b, piaci)
        else:
            ing["pontozas"] = {"pont": None, "miert": [], "elonyok": [], "kockazatok": [], "hianyzik": [], "ellenorizendo": []}
        if ing["ertekeles"]["kategoria"] == "alku":
            ing["alku"] = evaluate.alku_becsles(ing["adat"], ing["ar"].get("tortenet", []), _nap(ing["elso_eszleles"], ido), piaci, b)
        ing["piaci_m2ar"] = piaci

    # hirdetési események ingatlanszintre (újrahirdetés felismerése)
    lid2pid = {l: p for p, ls in csoportok.items() for l in ls}
    ing_esemenyek = []
    for e in esemenyek:
        pid = lid2pid.get(e["lid"])
        if not pid:
            continue
        ing = uj_ingatlanok[pid]
        if e["tipus"] == "uj_hirdetes":
            tobbi = [radar["hirdetesek"][l] for l in ing["hirdetesek"] if l != e["lid"]]
            if tobbi and all((not hirdetes_aktiv(h, felh)) or (_nap(h["utolso_eszleles"], ido) or 0) >= UJRAHIRDETES_NAP for h in tobbi):
                ing_esemenyek.append({"tipus": "ujrahirdetes", "pid": pid, "lid": e["lid"]})
                radar["hirdetesek"][e["lid"]]["esemenyek"].append({"tipus": "ujrahirdetes", "datum": ido})
        else:
            ing_esemenyek.append(dict(e, pid=pid))
    for pid, ing in uj_ingatlanok.items():
        ing["esemenyek"] = sorted([dict(ev, portal=portal_nev(radar["hirdetesek"][l].get("portal") or ""))
                                   for l in ing["hirdetesek"] for ev in radar["hirdetesek"][l]["esemenyek"]],
                                  key=lambda x: x["datum"])
        ing["uj"] = ing["elso_eszleles"] == ido
        ing["arcsokkent_most"] = any(x["tipus"] == "arcsokkenes" and x["datum"] == ido for x in ing["esemenyek"])

    naplo["uj_ingatlanok"] = sum(1 for i in uj_ingatlanok.values() if i["uj"])
    radar["ingatlanok"] = uj_ingatlanok

    # ------------------------------------------------ értesítések
    ert = radar["ertesitesek"]
    tiltott = set(felh.get("elutasitott") or [])
    be = b["ertesitesek"]
    uj_tetelek = []

    def jelolt(kulcs, esemeny, ing, reszlet=""):
        if not be.get(esemeny, True):
            return
        if kulcs in ert["elkuldott"] or any(t["kulcs"] == kulcs for t in ert["fuggo"]):
            return
        uj_tetelek.append({"kulcs": kulcs, "esemeny": esemeny, "pid": ing["id"], "reszlet": reszlet, "letrejott": ido})

    for pid, ing in uj_ingatlanok.items():
        kat = ing["ertekeles"]["kategoria"]
        if kat == "kizart" or pid in tiltott:
            continue
        pont = ing["pontozas"]["pont"] or 0
        if kat == "megfelelo":
            jelolt("megfelelo:" + pid, "uj_megfelelo", ing,
                   "Új, a feltételeknek megfelelőnek tűnő ingatlan." if ing["uj"] else "Az ingatlan a frissített adatok alapján megfelelővé vált.")
        elif ing["uj"] and kat in ("ellenorizendo", "alku") and pont >= b["igeretes_min_pont"]:
            jelolt("igeretes:" + pid, "uj_igeretes", ing,
                   f"Új, {('alkulehetőség' if kat == 'alku' else 'ellenőrizendő')} ingatlan, {pont} pont.")
        akt = (ing.get("ar") or {}).get("aktualis_ar")
        regi = elozo_pid_ar.get(pid)
        if regi is None:
            for l in ing["hirdetesek"]:
                if elozo_lid2pid.get(l) in elozo_pid_ar:
                    regi = elozo_pid_ar[elozo_lid2pid[l]]
                    break
        if akt and regi and akt < regi and (kat in ("megfelelo", "alku") or pont >= b["igeretes_min_pont"]):
            jelolt(f"arcsokk:{pid}:{akt}", "arcsokkenes", ing,
                   f"Árcsökkenés: {notify._ft(regi)} → {notify._ft(akt)} ({(akt - regi) / regi * 100:.1f}%).")
        if akt and regi and regi > b["max_ar"] >= akt:
            jelolt(f"keret:{pid}:{akt}", "keretbe_kerult", ing, f"Az ár a keretbe került: {notify._ft(regi)} → {notify._ft(akt)}.")
    for e in ing_esemenyek:
        ing = uj_ingatlanok[e["pid"]]
        if ing["ertekeles"]["kategoria"] == "kizart" or e["pid"] in tiltott:
            continue
        if e["tipus"] == "ujrahirdetes":
            jelolt(f"ujra:{e['pid']}:{e['lid']}", "ujrahirdetes", ing, "Egy korábban látott ingatlant újra meghirdettek.")
        elif e["tipus"] == "visszatert":
            jelolt(f"vissza:{e['lid']}:{e['datum'][:10]}", "visszatert", ing, "Egy korábban eltűntként jelölt hirdetés újra megjelent.")

    cimzett = (b.get("ertesitesi_email") or "").strip()
    if not cimzett or kuldo is None:
        for t in uj_tetelek:
            ert["elkuldott"][t["kulcs"]] = {"datum": ido, "allapot": "kihagyva (nincs beállítva e-mail-küldés)"}
        naplo["ertesitesek"] = {"kuldve": 0, "kihagyva": len(uj_tetelek),
                                "megjegyzes": "Nincs értesítési e-mail-cím vagy Gmail-hozzáférés beállítva." if uj_tetelek else None}
    else:
        ert["fuggo"].extend(uj_tetelek)
        ert["fuggo"] = [t for t in ert["fuggo"] if (_nap(t["letrejott"], ido) or 0) <= 7 and t["pid"] in uj_ingatlanok]
        if ert["fuggo"]:
            tetelek = [{"esemeny": t["esemeny"], "reszlet": t["reszlet"], "ingatlan": uj_ingatlanok[t["pid"]]} for t in ert["fuggo"]]
            targy, szoveg, html = notify.level_osszeallitas(tetelek, alkalmazas_url)
            try:
                kuldo(cimzett, targy, szoveg, html)
                for t in ert["fuggo"]:
                    ert["elkuldott"][t["kulcs"]] = {"datum": ido, "allapot": "elküldve"}
                ert["naplo"].append({"datum": ido, "statusz": "elküldve", "targy": targy, "db": len(tetelek)})
                naplo["ertesitesek"] = {"kuldve": len(tetelek)}
                ert["fuggo"] = []
            except Exception as e:
                ert["naplo"].append({"datum": ido, "statusz": "hiba", "hiba": str(e)[:300], "db": len(tetelek)})
                naplo["ertesitesek"] = {"kuldve": 0, "hiba": str(e)[:300], "ujraprobalas": "a következő futáskor"}
                naplo["hibak"].append(f"E-mail-küldés sikertelen: {e}")
        else:
            naplo["ertesitesek"] = {"kuldve": 0}
    ert["naplo"] = ert["naplo"][-200:]

    naplo["hibak"].extend(geo.hibak[:20])
    naplo["vege"] = notify.most()
    naplo["statusz"] = "sikeres" if not naplo["hibak"] else "részben sikeres"
    naplo["ingatlanok_szama"] = len(uj_ingatlanok)
    radar["futasok"].append(naplo)
    radar["futasok"] = radar["futasok"][-200:]
    radar["utolso_futas"] = ido
    radar["forras_katalogus"] = FORRAS_KATALOGUS
    radar["portalok"] = [{"domain": d, "nev": n, "web": w, "megjegyzes": m,
                          "talalt": sum(1 for h in radar["hirdetesek"].values() if (h.get("portal") or "") == d),
                          "utolso": max((h["utolso_eszleles"] for h in radar["hirdetesek"].values() if (h.get("portal") or "") == d), default=None)}
                         for d, n, w, m in PORTALOK]
    return naplo
