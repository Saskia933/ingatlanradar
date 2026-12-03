"""0–100 pontos értékelés (csak nem kizárt ingatlanokra), indoklással."""
from . import textparse as tp


def _lin(x, x0, x1, y0, y1):
    if x <= x0:
        return y0
    if x >= x1:
        return y1
    return y0 + (y1 - y0) * (x - x0) / (x1 - x0)


def pontoz(adat, hely_geo, ert, b, piaci_m2ar=None):
    s = b["sulyok"]
    resz, elonyok, hatranyok, hianyzik = {}, [], [], []
    ar = adat["ar"]["ertek"]
    lt = adat["lakoterulet"]["ertek"]
    tl = adat["telek"]["ertek"]

    # Ár-érték arány
    if ar and lt:
        m2ar = ar / lt
        ref = piaci_m2ar or 550_000
        relativ = _lin(m2ar / ref, 0.6, 1.4, 1.0, 0.1)
        keret = _lin(ar / b["max_ar"], 0.6, 1.15, 1.0, 0.2)
        frac = 0.6 * relativ + 0.4 * keret
        resz["ar_ertek"] = frac
        szoveg = f"{m2ar/1000:.0f} e Ft/m²" + (f" (megfigyelt átlag: {ref/1000:.0f} e Ft/m²)" if piaci_m2ar else "")
        (elonyok if frac >= 0.65 else hatranyok if frac < 0.4 else []).append("Ár-érték: " + szoveg)
    elif ar:
        resz["ar_ertek"] = 0.35 * _lin(ar / b["max_ar"], 0.6, 1.15, 1.0, 0.2)
    else:
        resz["ar_ertek"] = 0.2
        hianyzik.append("Ár")

    # Elhelyezkedés
    if hely_geo and hely_geo.get("km") is not None:
        frac = _lin(hely_geo["km"], 8, float(b["max_kozuti_km"]), 1.0, 0.25)
        if hely_geo["pontossag"] == "település":
            frac *= 0.85
        resz["elhelyezkedes"] = frac
        t = f"{hely_geo['km']:g} km" + (f", kb. {hely_geo['perc']} perc" if hely_geo.get("perc") else "")
        (elonyok if hely_geo["km"] <= 15 else hatranyok if hely_geo["km"] > 28 else []).append("Távolság: " + t)
    else:
        resz["elhelyezkedes"] = 0.25
        hianyzik.append("Pontos hely / közúti távolság")

    # Házméret
    if lt:
        resz["hazmeret"] = _lin(lt, float(b["min_lakoterulet"]), 160, 0.4, 1.0)
        if lt >= 130:
            elonyok.append(f"Tágas: {lt:g} m² lakóterület")
    else:
        resz["hazmeret"] = 0.25
        hianyzik.append("Lakóterület")

    # Telekméret
    if tl:
        resz["telekmeret"] = _lin(tl, float(b["min_telek"]), 1300, 0.4, 1.0)
        if tl >= 1000:
            elonyok.append(f"Nagy telek: {tl:g} m²")
    else:
        resz["telekmeret"] = 0.25
        hianyzik.append("Telekméret")

    # Műszaki állapot és kockázatok
    allapot = adat["allapot"]["ertek"]
    alap = {"új építésű": 1.0, "újszerű": 0.95, "felújított": 0.9, "jó állapotú": 0.8, "közepes állapotú": 0.6,
            "felújítandó": 0.45, "erősen felújítandó": 0.25}.get(allapot, 0.55)
    kock = adat.get("kockazatok") or []
    alap -= sum(k["sulyossag"] for k in kock) * 0.05
    resz["muszaki"] = max(0.0, min(1.0, alap))
    if allapot in ("új építésű", "újszerű", "felújított"):
        elonyok.append("Állapot: " + allapot)
    elif allapot in ("felújítandó", "erősen felújítandó"):
        hatranyok.append("Állapot: " + allapot)
    elif not allapot:
        hianyzik.append("Műszaki állapot")
    for k in kock:
        hatranyok.append("Műszaki kockázat: " + k["nev"])

    # Adatok teljessége és megbízhatósága
    mezok = ["ar", "lakoterulet", "telek", "falazat", "tipus", "allapot"]
    jo = sum(1 for m in mezok if adat[m]["ertek"] is not None and adat[m]["bizonyossag"] in (tp.MAGAS, tp.KOZEPES))
    ellent = sum(1 for m in mezok if adat[m].get("ellentmondas"))
    frac = jo / len(mezok) - 0.15 * ellent
    if hely_geo and hely_geo.get("pontossag") in ("cím", "utca"):
        frac += 0.1
    if adat.get("leiras_hossz", 0) < 200:
        frac -= 0.15
        hianyzik.append("Teljes hirdetésszöveg (csak rövid kivonat áll rendelkezésre)")
    resz["adatminoseg"] = max(0.0, min(1.0, frac))
    for m in ("falazat", "tipus"):
        if adat[m]["ertek"] is None:
            hianyzik.append({"falazat": "Falazat", "tipus": "Ingatlantípus"}[m])

    ossz_suly = sum(s.values()) or 100
    reszpont = {k: round(resz[k] * s[k] * 100 / ossz_suly, 1) for k in s}
    pont = round(sum(reszpont.values()))

    if ert["hitel_statusz"] == "Valószínűleg hitelezhető":
        elonyok.append("Valószínűleg hitelezhető")
    if adat["jogi"]["statusz"] == "Megfelelőnek tűnik":
        elonyok.append("Jogi helyzet a hirdetés alapján rendezettnek tűnik")
    nevek = {"ar_ertek": "Ár-érték arány", "elhelyezkedes": "Elhelyezkedés és közúti távolság", "hazmeret": "Ház mérete",
             "telekmeret": "Telek mérete", "muszaki": "Műszaki állapot és kockázatok", "adatminoseg": "Adatok teljessége és megbízhatósága"}
    miert = [f"{nevek[k]}: {reszpont[k]:g} / {s[k] * 100 / ossz_suly:g}" for k in s]
    return {"pont": pont, "reszpontok": reszpont, "miert": miert, "elonyok": elonyok, "kockazatok": hatranyok,
            "hianyzik": sorted(set(hianyzik), key=hianyzik.index), "ellenorizendo": ert["ellenorizendo"]}
