"""Kötelező feltételek ellenőrzése, találati kategória, hitelezhetőség, alkulehetőség."""
from . import textparse as tp

OK, ELL, KI = "teljesül", "ellenőrizendő", "nem teljesül"

KATEGORIA_NEVEK = {
    "megfelelo": "Megfelelőnek tűnik",
    "ellenorizendo": "Ellenőrizendő",
    "alku": "Alkulehetőség",
    "kizart": "Kizárt",
}


def _f(kulcs, nev, statusz, indok):
    return {"kulcs": kulcs, "nev": nev, "statusz": statusz, "indok": indok}


def _ft(x):
    return f"{x:,.0f} Ft".replace(",", " ")


def _norm_nev(x):
    return (x or "").strip().lower()


def hitel_statusz(ar, hitel_szoveg, b):
    """A 4 hitelezhetőségi státusz egyike + magyarázat."""
    if ar is not None and ar <= b["hitel_kivetel_max_ar"]:
        megj = ""
        if hitel_szoveg["szoveg_szerint"] == "Nem hitelezhető":
            megj = " (a hirdetés szerint nem hitelezhető, de ebben az árkategóriában ez nem kizáró ok)"
        return "Hitelezhetőség nem feltétel", f"Az ár legfeljebb {_ft(b['hitel_kivetel_max_ar'])}{megj}."
    s = hitel_szoveg["szoveg_szerint"]
    if s == "Nem hitelezhető":
        return s, "A hirdetés kizárja a banki finanszírozást: " + "; ".join(hitel_szoveg["negativ"][:2])
    if s == "Valószínűleg hitelezhető":
        return s, "A hirdetés alapján nincs ismert akadály (" + "; ".join(hitel_szoveg["pozitiv"][:2]) + \
               "). A tényleges hitelezhetőséget csak a bank igazolhatja."
    kock = [k["ok"] for k in hitel_szoveg["kockazatok"]]
    if kock:
        return "Hitelezhetőség ellenőrizendő", "Lehetséges akadályok: " + ", ".join(kock) + "."
    return "Hitelezhetőség ellenőrizendő", "A hirdetés nem tartalmaz elegendő információt a banki finanszírozhatóságról."


def ertekel(adat, hely_geo, b, ar_info=None):
    """adat: textparse.elemez() kimenete (összevont ingatlanszinten);
    hely_geo: {'pontossag','km','perc'} vagy None."""
    f = []
    ar = adat["ar"]["ertek"]

    # 1. típus
    tk = tp.tipus_kategoria(adat["tipus"]["ertek"])
    if tk == "haz":
        f.append(_f("tipus", "Önálló családi ház", OK, "A hirdetés családi házként írja le."))
    elif tk == "nem_haz":
        f.append(_f("tipus", "Önálló családi ház", KI, f"A hirdetés szerint: {adat['tipus']['ertek']} ({adat['tipus'].get('megjegyzes') or ''})."))
    else:
        f.append(_f("tipus", "Önálló családi ház", ELL, adat["tipus"].get("ellenorzes") or adat["tipus"].get("ellentmondas") or "A típus bizonytalan."))

    # 2. távolság
    max_km = float(b["max_kozuti_km"])
    if not adat.get("hely"):
        f.append(_f("tavolsag", f"Legfeljebb {max_km:g} km közúton", ELL, "A település nem állapítható meg a hirdetésből."))
    elif not hely_geo or hely_geo.get("km") is None:
        f.append(_f("tavolsag", f"Legfeljebb {max_km:g} km közúton", ELL, "A közúti távolság kiszámítása nem sikerült (később újrapróbálja)."))
    else:
        km, pont = hely_geo["km"], hely_geo["pontossag"]
        if pont in ("cím", "utca"):
            tures = 0.0 if pont == "cím" else 1.0
            if km <= max_km - tures:
                f.append(_f("tavolsag", f"Legfeljebb {max_km:g} km közúton", OK, f"{km:g} km közúton ({pont} alapján)."))
            elif km > max_km + tures:
                f.append(_f("tavolsag", f"Legfeljebb {max_km:g} km közúton", KI, f"{km:g} km közúton ({pont} alapján)."))
            else:
                f.append(_f("tavolsag", f"Legfeljebb {max_km:g} km közúton", ELL, f"{km:g} km – a határ közelében, utcaszintű pontossággal."))
        else:
            ra = 15.0 if adat["hely"]["telepules"] == "Budapest" and not adat["hely"].get("kerulet") else 6.0
            if km + ra <= max_km:
                f.append(_f("tavolsag", f"Legfeljebb {max_km:g} km közúton", OK,
                            f"Kb. {km:g} km a település közepéig; {ra:g} km biztonsági ráhagyással is a határon belül (becsült hely)."))
            elif km - ra > max_km:
                f.append(_f("tavolsag", f"Legfeljebb {max_km:g} km közúton", KI,
                            f"Kb. {km:g} km a település közepéig; {ra:g} km ráhagyással is a határon kívül."))
            else:
                f.append(_f("tavolsag", f"Legfeljebb {max_km:g} km közúton", ELL,
                            f"Kb. {km:g} km a település közepéig – csak településszintű hely ismert, pontos távolság nem állapítható meg."))

    # 3. kizárt település
    kizart = {_norm_nev(x) for x in b.get("kizart_telepulesek", [])}
    telep = (adat.get("hely") or {}).get("telepules")
    if telep and _norm_nev(telep) in kizart:
        f.append(_f("telepules", "Nem kizárt település", KI, f"{telep} a kizárt települések listáján van."))
    elif telep:
        f.append(_f("telepules", "Nem kizárt település", OK, f"{telep}"))
    else:
        f.append(_f("telepules", "Nem kizárt település", ELL, "A település ismeretlen."))

    # 4. falazat
    fz = adat["falazat"]
    fk = tp.falazat_kategoria(fz["ertek"])
    elfogadott = [x.lower() for x in b.get("elfogadott_falazat", ["tégla"])]
    if fk == "ismeretlen":
        f.append(_f("falazat", "Falazat: " + ", ".join(b.get("elfogadott_falazat", ["tégla"])), ELL, "A falazat nincs megadva."))
    elif fk == "ellentmondasos":
        f.append(_f("falazat", "Falazat: " + ", ".join(b.get("elfogadott_falazat", ["tégla"])), ELL, fz.get("ellentmondas") or "Ellentmondásos falazat."))
    elif fz["ertek"].lower() in elfogadott:
        f.append(_f("falazat", "Falazat: " + ", ".join(b.get("elfogadott_falazat", ["tégla"])), OK, f"{fz['ertek']} ({fz['forras']})."))
    else:
        f.append(_f("falazat", "Falazat: " + ", ".join(b.get("elfogadott_falazat", ["tégla"])), KI, f"{fz['ertek']} – {fz.get('megjegyzes') or ''}"))

    # 5. lakóterület
    lt = adat["lakoterulet"]
    mn = float(b["min_lakoterulet"])
    if lt["ertek"] is None:
        f.append(_f("lakoterulet", f"Min. {mn:g} m² lakóterület", ELL, "A tényleges lakóterület nem állapítható meg."))
    elif lt["ertek"] < mn:
        f.append(_f("lakoterulet", f"Min. {mn:g} m² lakóterület", KI, f"{lt['ertek']:g} m² ({lt.get('megjegyzes') or lt['forras']})."))
    elif lt["bizonyossag"] == tp.ALACSONY or lt.get("ellentmondas"):
        f.append(_f("lakoterulet", f"Min. {mn:g} m² lakóterület", ELL, f"{lt['ertek']:g} m², de bizonytalan: {lt.get('ellenorzes') or lt.get('ellentmondas')}"))
    else:
        f.append(_f("lakoterulet", f"Min. {mn:g} m² lakóterület", OK, f"{lt['ertek']:g} m² ({lt.get('megjegyzes') or lt['forras']})."))

    # 6. telek
    tl = adat["telek"]
    mt = float(b["min_telek"])
    if tl["ertek"] is None:
        f.append(_f("telek", f"Min. {mt:g} m² önálló telek", ELL, "A telekméret nem szerepel."))
    elif tl["ertek"] < mt and tl["bizonyossag"] != tp.ALACSONY:
        f.append(_f("telek", f"Min. {mt:g} m² önálló telek", KI, f"{tl['ertek']:g} m²."))
    elif tl["bizonyossag"] == tp.ALACSONY:
        f.append(_f("telek", f"Min. {mt:g} m² önálló telek", ELL, f"{tl['ertek']:g} m², de {tl.get('ellentmondas') or 'bizonytalan'}."))
    else:
        f.append(_f("telek", f"Min. {mt:g} m² önálló telek", OK, f"{tl['ertek']:g} m²."))

    # 7–10. jogi feltételek
    j = adat["jogi"]
    kiz = {k["ok"]: k for k in j["kizaro"]}
    ell_okok = [k["ok"] for k in j["ellenorizendo"]]
    poz = set(j["pozitiv"])
    tehermentes = "Tehermentesnek hirdetik" in poz or "Tehermentesíthető" in poz

    if "Csak tulajdoni hányad eladó" in kiz or "Használati megosztás (nem önálló telek)" in kiz:
        ok = kiz.get("Csak tulajdoni hányad eladó") or kiz.get("Használati megosztás (nem önálló telek)")
        f.append(_f("tulajdon", "Önálló 1/1 tulajdonszerzés", KI, f"{ok['ok']}: „{ok['idezet']}”"))
    elif any("hányad" in x for x in ell_okok):
        f.append(_f("tulajdon", "Önálló 1/1 tulajdonszerzés", ELL, next(x for x in ell_okok if "hányad" in x)))
    elif "1/1 tulajdon" in poz or "Önálló helyrajzi szám" in poz or (tehermentes and tk == "haz"):
        f.append(_f("tulajdon", "Önálló 1/1 tulajdonszerzés", OK, ", ".join(sorted(poz & {"1/1 tulajdon", "Önálló helyrajzi szám"})) or "Önálló családi ház, tehermentesnek hirdetve; nincs résztulajdonra utaló jel."))
    else:
        f.append(_f("tulajdon", "Önálló 1/1 tulajdonszerzés", ELL, "A hirdetés nem nyilatkozik a tulajdoni viszonyokról."))

    teher_ok = [x for x in ell_okok if any(s in x for s in ("Jelzálog", "Végrehajtás", "tilalom", "Árverés", "Rendezetlen"))]
    if teher_ok:
        f.append(_f("tehermentes", "Tehermentes tulajdonszerzés", ELL, "; ".join(teher_ok)))
    elif tehermentes:
        f.append(_f("tehermentes", "Tehermentes tulajdonszerzés", OK, "; ".join(sorted(poz & {"Tehermentesnek hirdetik", "Tehermentesíthető"})) + (" – " + "; ".join(j["megjegyzes"]) if j["megjegyzes"] else "")))
    else:
        f.append(_f("tehermentes", "Tehermentes tulajdonszerzés", ELL, "A hirdetés nem tartalmaz információt a terhekről – nem tekinthető automatikusan tehermentesnek."))

    if "Haszonélvezeti jog terheli" in kiz:
        f.append(_f("haszonelvezet", "Haszonélvezet nélkül", KI, f"„{kiz['Haszonélvezeti jog terheli']['idezet']}”"))
    elif any("Haszonélvezeti" in x for x in ell_okok):
        f.append(_f("haszonelvezet", "Haszonélvezet nélkül", ELL, next(x for x in ell_okok if "Haszonélvezeti" in x)))
    elif "Haszonélvezettől mentes" in poz or tehermentes:
        f.append(_f("haszonelvezet", "Haszonélvezet nélkül", OK, "Haszonélvezettől mentes" if "Haszonélvezettől mentes" in poz else "Tehermentesnek hirdetik, haszonélvezet nem szerepel."))
    else:
        f.append(_f("haszonelvezet", "Haszonélvezet nélkül", ELL, "Nem derül ki, terheli-e haszonélvezet."))

    if "Osztatlan közös tulajdon" in kiz:
        f.append(_f("osztatlan", "Nem osztatlan közös tulajdon", KI, f"„{kiz['Osztatlan közös tulajdon']['idezet']}”"))
    elif "Önálló helyrajzi szám" in poz or "1/1 tulajdon" in poz or (tk == "haz" and tehermentes):
        f.append(_f("osztatlan", "Nem osztatlan közös tulajdon", OK, "Nincs osztatlan közös tulajdonra utaló jel."))
    else:
        f.append(_f("osztatlan", "Nem osztatlan közös tulajdon", ELL, "A tulajdoni forma nem derül ki a hirdetésből."))

    # 11. ár
    if ar is None:
        f.append(_f("ar", f"Ár legfeljebb {_ft(b['max_ar'])}", ELL, "Az ár ismeretlen."))
    elif ar <= b["max_ar"]:
        f.append(_f("ar", f"Ár legfeljebb {_ft(b['max_ar'])}", OK, _ft(ar)))
    elif ar <= b["alku_max_ar"]:
        f.append(_f("ar", f"Ár legfeljebb {_ft(b['max_ar'])}", ELL, f"{_ft(ar)} – a keret felett, alkulehetőségként kezelve (felső határ: {_ft(b['alku_max_ar'])})."))
    else:
        f.append(_f("ar", f"Ár legfeljebb {_ft(b['max_ar'])}", KI, f"{_ft(ar)} – az alkulehetőségek felső határa ({_ft(b['alku_max_ar'])}) felett."))

    # 12. hitelezhetőség
    hs, hindok = hitel_statusz(ar, adat["hitel"], b)
    if hs == "Hitelezhetőség nem feltétel":
        f.append(_f("hitel", f"{_ft(b['hitel_kivetel_max_ar'])} felett banki hitelezhetőség", OK, hindok))
    elif ar is None:
        f.append(_f("hitel", f"{_ft(b['hitel_kivetel_max_ar'])} felett banki hitelezhetőség", ELL, "Az ár ismeretlen, ezért nem dönthető el, feltétel-e. " + hindok))
    elif hs == "Nem hitelezhető":
        f.append(_f("hitel", f"{_ft(b['hitel_kivetel_max_ar'])} felett banki hitelezhetőség", KI, hindok))
    elif hs == "Valószínűleg hitelezhető":
        f.append(_f("hitel", f"{_ft(b['hitel_kivetel_max_ar'])} felett banki hitelezhetőség", OK, hindok))
    else:
        f.append(_f("hitel", f"{_ft(b['hitel_kivetel_max_ar'])} felett banki hitelezhetőség", ELL, hindok))

    allapotok = [x["statusz"] for x in f]
    if KI in allapotok:
        kat = "kizart"
    elif ar is not None and b["max_ar"] < ar <= b["alku_max_ar"]:
        kat = "alku"
    elif ELL in allapotok:
        kat = "ellenorizendo"
    else:
        kat = "megfelelo"
    return {
        "kategoria": kat,
        "kategoria_nev": KATEGORIA_NEVEK[kat],
        "feltetelek": f,
        "kizaro_okok": [x["nev"] + ": " + x["indok"] for x in f if x["statusz"] == KI],
        "ellenorizendo": [x["nev"] + ": " + x["indok"] for x in f if x["statusz"] == ELL],
        "hitel_statusz": hs,
        "hitel_indok": hindok,
        "jogi_statusz": j["statusz"],
    }


def alku_becsles(adat, ar_tortenet, napok_ota, piaci_m2ar, b):
    """Csak becslés: az eladó elfogadási hajlandóságáról nem állít semmit biztosan."""
    ar = adat["ar"]["ertek"]
    if ar is None:
        return None
    pont = 0.0
    tenyezok = []
    for j in adat.get("alku") or []:
        pont += j["suly"]
        tenyezok.append(j["nev"])
    if len(ar_tortenet) >= 2:
        elso = ar_tortenet[0]["ar"]
        if ar < elso:
            pont += 2
            tenyezok.append(f"Már csökkentették az árat ({(elso - ar) / elso * 100:.1f}%)")
    if napok_ota is not None and napok_ota >= 60:
        pont += 1.5 if napok_ota >= 120 else 1
        tenyezok.append(f"{napok_ota} napja figyelt hirdetés")
    lt = adat["lakoterulet"]["ertek"]
    if piaci_m2ar and lt:
        sajat = ar / lt
        if sajat > piaci_m2ar * 1.1:
            pont += 1.5
            tenyezok.append(f"Az m²-ár ({sajat/1000:.0f} e Ft) a megfigyelt átlag ({piaci_m2ar/1000:.0f} e Ft) felett van")
    allapot = adat["allapot"]["ertek"] or ""
    if "felújítandó" in allapot:
        pont += 1
        tenyezok.append("Felújítási igény")
    if adat.get("kockazatok"):
        pont += 0.5
        tenyezok.append("Műszaki kockázatok a hirdetésben")
    also = min(3 + pont * 1.0, 12)
    felso = min(5 + pont * 1.5, 18)
    szint = "alacsony" if pont < 2 else ("közepes" if pont < 4.5 else "magasabb")
    becsult_also = round(ar * (1 - felso / 100), -5)
    becsult_felso = round(ar * (1 - also / 100), -5)
    return {
        "szint": szint,
        "kedvezmeny_szazalek": [round(also, 1), round(felso, 1)],
        "becsult_ar": [becsult_also, becsult_felso],
        "kereten_belul_lehet": becsult_also <= b["max_ar"],
        "tenyezok": tenyezok,
        "figyelmeztetes": "Ez csak becslés. Nem jelenti, hogy az eladó biztosan elfogadna alacsonyabb ajánlatot. "
                          f"A tényleges vásárlási keret: {_ft(b['max_ar'])}.",
    }
