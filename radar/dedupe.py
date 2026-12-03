"""Azonos ingatlanhoz tartozó hirdetések felismerése és összevonása."""
import re

from . import textparse as tp

ERŐS, LEHETSEGES = 2.5, 1.5


def _szavak(s):
    return {w for w in re.findall(r"[a-záéíóöőúüű0-9]{4,}", (s or "").lower())}


def jaccard(a, b):
    a, b = _szavak(a), _szavak(b)
    if len(a) < 15 or len(b) < 15:
        return None
    return len(a & b) / len(a | b)


def _kozel(x, y, abs_tures, rel_tures):
    return abs(x - y) <= max(abs_tures, rel_tures * max(x, y))


def egyezes(a, b):
    """a, b: {'adat':..., 'szoveg':..., 'kep':...}  -> (pont, indokok)"""
    aa, ba = a["adat"], b["adat"]
    ha, hb = aa.get("hely"), ba.get("hely")
    if not ha or not hb or ha["telepules"] != hb["telepules"]:
        return 0.0, ["eltérő vagy ismeretlen település"]
    if ha.get("kerulet") and hb.get("kerulet") and ha["kerulet"] != hb["kerulet"]:
        return 0.0, ["eltérő kerület"]
    pont, indok = 0.0, []
    lt_a, lt_b = aa["lakoterulet"]["ertek"], ba["lakoterulet"]["ertek"]
    if lt_a and lt_b:
        if _kozel(lt_a, lt_b, 3, 0.03):
            pont += 1
            indok.append("azonos házméret")
        else:
            pont -= 1.5
    tl_a, tl_b = aa["telek"]["ertek"], ba["telek"]["ertek"]
    if tl_a and tl_b:
        if _kozel(tl_a, tl_b, 10, 0.03):
            pont += 1
            indok.append("azonos telekméret")
        else:
            pont -= 1.5
    ar_a, ar_b = aa["ar"]["ertek"], ba["ar"]["ertek"]
    if ar_a and ar_b and _kozel(ar_a, ar_b, 0, 0.10):
        pont += 0.5
        indok.append("hasonló ár")
    j = jaccard(a.get("szoveg"), b.get("szoveg"))
    if j is not None and j >= 0.45:
        pont += 1.5
        indok.append(f"hasonló hirdetésszöveg ({j:.0%})")
    if a.get("kep") and a.get("kep") == b.get("kep"):
        pont += 2
        indok.append("azonos fénykép")
    ca, cb = aa.get("cim"), ba.get("cim")
    if ca and cb and ca.get("utca") and cb.get("utca"):
        if ca["utca"].lower() == cb["utca"].lower():
            pont += 1
            indok.append("azonos utca")
        else:
            pont -= 2
    return pont, indok


def csoportosit(hirdetesek, elemzesek, szetvalasztott, osszevonasok):
    """hirdetesek: {lid: hirdetés}, elemzesek: {lid: adat}
    Visszaad: (csoportok {pid: [lid]}, lehetseges {pid: [(pid2, indok)]})"""
    sorrend = sorted(hirdetesek, key=lambda l: (hirdetesek[l]["elso_eszleles"] or "", l))
    csoportok = []  # [{'lidek': [...], 'kepviselo': {...}}]
    lehetseges = []
    for lid in sorrend:
        h = hirdetesek[lid]
        uj = {"adat": elemzesek[lid], "szoveg": (h.get("leiras") or "") + " " + (h.get("kiegeszites") or ""),
              "kep": h.get("kep")}
        legjobb, legjobb_pont, legjobb_indok = None, 0, None
        if lid not in szetvalasztott:
            for cs in csoportok:
                if cs["lidek"][0] in szetvalasztott:
                    continue
                if any(hirdetesek[x]["url"] == h["url"] for x in cs["lidek"]):
                    legjobb, legjobb_pont = cs, 99
                    break
                p, ind = max((egyezes(uj, tag) for tag in cs["tagok"]), key=lambda x: x[0])
                if p > legjobb_pont:
                    legjobb, legjobb_pont, legjobb_indok = cs, p, ind
        if legjobb is not None and legjobb_pont >= ERŐS:
            legjobb["lidek"].append(lid)
            legjobb["tagok"].append(uj)
            legjobb["indokok"].append(legjobb_indok or ["azonos hirdetés-URL"])
        else:
            if legjobb is not None and legjobb_pont >= LEHETSEGES:
                lehetseges.append((lid, legjobb["lidek"][0], legjobb_indok))
            csoportok.append({"lidek": [lid], "tagok": [uj], "indokok": []})

    # kézi összevonások (listing-azonosítók szerint tárolva)
    def keres(lid):
        for cs in csoportok:
            if lid in cs["lidek"]:
                return cs
        return None

    for par in osszevonasok or []:
        if len(par) != 2:
            continue
        a, b = keres(par[0]), keres(par[1])
        if a and b and a is not b:
            a["lidek"].extend(b["lidek"])
            a["tagok"].extend(b["tagok"])
            a["indokok"].append(["kézi összevonás"])
            csoportok.remove(b)

    eredmeny = {}
    egyezes_indok = {}
    for cs in csoportok:
        lidek = sorted(cs["lidek"], key=lambda l: (hirdetesek[l]["elso_eszleles"] or "", l))
        pid = "p" + lidek[0]
        eredmeny[pid] = lidek
        egyezes_indok[pid] = sorted({i for ind in cs["indokok"] for i in ind})
    lid2pid = {l: p for p, ls in eredmeny.items() for l in ls}
    lehet = {}
    for lid, masik_lid, ind in lehetseges:
        pa, pb = lid2pid.get(lid), lid2pid.get(masik_lid)
        if pa and pb and pa != pb:
            lehet.setdefault(pa, []).append({"ingatlan": pb, "indok": ind})
            lehet.setdefault(pb, []).append({"ingatlan": pa, "indok": ind})
    return eredmeny, lehet, egyezes_indok
