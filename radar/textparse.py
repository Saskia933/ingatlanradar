"""Szabályalapú magyar hirdetésszöveg-elemző.

Nem kulcsszó-lista egyszerű keresése: mondatokra bont, figyeli a tagadást
("nem hitelezhető", "haszonélvezettől mentes"), a részletező szerkezeteket
("120 m², ebből 35 m² garázs"), és jelzi az ellentmondásokat.
Minden kinyert adat mellé forrást, bizonyosságot és ellenőrzési igényt ad.
"""
import re
import unicodedata

from . import settlements

MAGAS, KOZEPES, ALACSONY, ISMERETLEN = "magas", "közepes", "alacsony", "ismeretlen"


def mezo(ertek=None, forras="", biz=ISMERETLEN, ellentmondas=None, ellenorzes=None, megj=None):
    return {"ertek": ertek, "forras": forras, "bizonyossag": biz if ertek is not None else ISMERETLEN,
            "ellentmondas": ellentmondas, "ellenorzes": ellenorzes, "megjegyzes": megj}


def norm(s):
    s = unicodedata.normalize("NFC", s or "")
    s = s.replace(" ", " ").replace(" ", " ").replace("m^2", "m²")
    s = re.sub(r"[ \t]+", " ", s)
    return s


def mondatok(s):
    reszek = re.split(r"(?<=[.!?;])\s+(?=[A-ZÁÉÍÓÖŐÚÜŰ0-9„\"(])|\n+|•|•|(?<=\S)\s+-\s+(?=[A-ZÁÉÍÓÖŐÚÜŰ])", s)
    return [r.strip() for r in reszek if r and r.strip()]


def _szam(t):
    t = t.strip().replace(" ", "")
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", t):
        t = t.replace(".", "")
    t = t.replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


TAGADO_ELOTT = re.compile(r"(?:\bnem\b|\bnincs(?:en)?\b|\bnincsen\b|\bsem\b|\bmentes\b|\bnélkül\b|\bkizárt\b)[^.;,]{0,12}$", re.I)
TAGADO_UTAN = re.compile(r"^(?:\w*(?:tól|től))?[^.;,]{0,14}?(?:\bnélkül\b|(?:^|[\s-])mentes\b|\bnincs(?:en)?\b|\bnem terheli\b|\bnem áll fenn\b|\bnem szerepel\b)", re.I)
TORLES_UTAN = re.compile(r"^[^.;]{0,60}?(?:törl[ée]s(?:re kerül)?|törölhető|töröltet|kiváltható|kiváltásra|vételárból|megszűn|lemond|rendezhető|rendezésre kerül)", re.I)


def tagadott(s, start, end):
    elotte = s[max(0, start - 30):start]
    utana = s[end:end + 40]
    return bool(TAGADO_ELOTT.search(elotte)) or bool(TAGADO_UTAN.search(utana))


def torolheto(s, end):
    return bool(TORLES_UTAN.search(s[end:end + 80]))


# ---------------------------------------------------------------- ár
AR_MINTAK = [
    (re.compile(r"(\d{1,3}(?:[.,]\d{1,3})?)\s*(?:millió|milló|mill\.?|mio\.?)\s*(?:ft|forint|huf)?", re.I), 1_000_000),
    (re.compile(r"(\d{1,3}(?:[.,]\d{1,3})?)\s*m\.?\s*ft\b", re.I), 1_000_000),
    (re.compile(r"(\d{1,3}(?:[.,]\d{1,3})?)\s*mft\b", re.I), 1_000_000),
    (re.compile(r"(\d{1,3}(?:[ .]\d{3}){2})\s*(?:ft|forint|huf|,-)", re.I), 1),
    (re.compile(r"(\d{7,9})\s*(?:ft|forint|huf)\b", re.I), 1),
]
AR_KIZARO_ELOTT = re.compile(r"(rezsi\w*|bérleti\s*díj\w*|havi|törlesztő\w*|kaució|önerő|támogatás\w*|jövedelem|kölcsön\w*|albérlet\w*|közös\s*költség|hitel(?:összeg|keret|t)?\w*:)\W{0,3}(?:[\wáéíóöőúüű]+\W{1,3}){0,2}$", re.I)
AR_KULCS_ELOTT = re.compile(r"(irányár|vételár|eladási ár|\bár\b|\bára\b|ára:|ár:|csak)[^.]{0,20}$", re.I)


def ar_kinyeres(szoveg):
    s = norm(szoveg)
    jeloltek = []
    for minta, szorzo in AR_MINTAK:
        for m in minta.finditer(s):
            v = _szam(m.group(1))
            if v is None:
                continue
            ar = int(round(v * szorzo))
            if not (3_000_000 <= ar <= 2_000_000_000):
                continue
            elotte = s[max(0, m.start() - 40):m.start()]
            utana = s[m.end():m.end() + 8]
            if AR_KIZARO_ELOTT.search(elotte) or re.match(r"\s*/\s*(hó|hónap|év)", utana):
                continue
            prio = 2 if AR_KULCS_ELOTT.search(elotte) else 1
            if re.search(r"(helyett|→|->)\s*$", s[m.end():m.end() + 12]):
                prio = 0  # régi ár
            jeloltek.append((prio, m.start(), ar))
    if not jeloltek:
        return None
    jeloltek.sort(key=lambda x: (-x[0], x[1]))
    return jeloltek[0][2]


# --------------------------------------------------------- területek
TERULET_RE = re.compile(
    r"(\d{1,3}(?:[ .]\d{3})+|\d{1,5}(?:[.,]\d{1,2})?)\s*-?\s*(m2|m²|nm2|nm|négyzetméter|négyszögöl|n\.\s?öl|nöl|négyszögölös)"
    r"(?:\s?-?\s?(?:es|as|os|ös|en|on|ön|n|nyi|ben|ból))?(?![\wÀ-ž])", re.I)

KAT_SZAVAK = [
    ("telek", r"telk|telek|\bkertes telek|földterület|\btelekterület"),
    ("lako", r"lakóterület|lakótér|lakó terület|hasznos lakó|lakófelület"),
    ("hasznos", r"hasznos"),
    ("brutto", r"bruttó|beépített|összes alapterület|összesen|teljes alapterület"),
    ("nem_lako", r"garázs|garázz|pince|pincé|tároló|melléképület|mellékép|műhely|nyári konyha|terasz|erkély|padlás|kazánház|kamra|ól\b|csűr|pajta|fészer|garázsok|kocsibeálló|gépkocsibeálló|teraszok|loggia|pergola|gazdasági épület|üzlethelyiség|iroda"),
    ("helyiseg", r"szoba|nappali|konyh|fürdő|háló|étkező|előszoba|\bhall\b|gardrób|\bwc\b|közlekedő|dolgozó"),
    ("potencial", r"beépíthető|bővíthető|további|kialakítható|lehetőség"),
    ("ha", r"alapterület|\bház\b|\bháza\b|házat|épület|otthon|lakóház|családi ház|ingatlan|lakás|szintes|földszint|emelet|tetőtér"),
]
EBBOL_RE = re.compile(r"(ebből|melyből|amelyből|amiből|amelyből|ebbe(?:n)? beletartozik|beleértve|része a|része egy|tartalmazza|benne van|ebből a)\s*(?:egy\s*)?[^.;]{0,15}$", re.I)
KULON_RE = re.compile(r"(külön|különálló|plusz|\+|mellett|továbbá|valamint|emellett|ezen felül|ezenfelül|és egy|kívül)[^.;]{0,25}$", re.I)


def _kategoria(s, start, end):
    elotte = s[max(0, start - 45):start].lower()
    elotte = re.split(r"\d", elotte)[-1] if re.search(r"\d\s*(?:m2|m²|nm)", elotte) else elotte
    utana = re.split(r"\d", s[end:end + 30].lower())[0]
    legjobb = None
    for kat, minta in KAT_SZAVAK:
        for m in re.finditer(minta, elotte):
            tav = len(elotte) - m.end()
            # közvetlenül a szám után álló szó (pl. "600 m² telek") erősebb
            if legjobb is None or tav < legjobb[0]:
                legjobb = (tav, kat)
        m = re.match(r"[\s\-]{0,3}(?:" + minta + ")", utana)
        if m:
            tav = 0.5
            if legjobb is None or tav < legjobb[0]:
                legjobb = (tav, kat)
    return legjobb[1] if legjobb else "ismeretlen"


def teruletek(szoveg):
    s = norm(szoveg)
    eredmeny = []
    for m in TERULET_RE.finditer(s):
        v = _szam(m.group(1))
        if v is None or v <= 0:
            continue
        egyseg = m.group(2).lower()
        negyszogol = "öl" in egyseg or "nöl" in egyseg
        if negyszogol:
            v = round(v * 3.5966)
        kat = "telek" if negyszogol else _kategoria(s, m.start(), m.end())
        elotte = s[max(0, m.start() - 40):m.start()]
        eredmeny.append({"ertek": v, "kat": kat, "pozicio": m.start(),
                         "ebbol": bool(EBBOL_RE.search(elotte)), "kulon": bool(KULON_RE.search(elotte)),
                         "szoveg": s[max(0, m.start() - 35):m.end() + 20].strip()})
    return eredmeny


def lakoterulet(leiras, strukturalt=None):
    """A tényleges lakóterület meghatározása."""
    ter = teruletek(leiras or "")
    lako = [t for t in ter if t["kat"] == "lako"]
    hasznos = [t for t in ter if t["kat"] == "hasznos"]
    ha = [t for t in ter if t["kat"] in ("ha", "ismeretlen") and 25 <= t["ertek"] <= 1000]
    brutto = [t for t in ter if t["kat"] == "brutto"]
    nem_lako = [t for t in ter if t["kat"] == "nem_lako"]
    reszek = {"nem_lakofunkcio": [{"ertek": t["ertek"], "szoveg": t["szoveg"]} for t in nem_lako]}
    if brutto:
        reszek["brutto"] = brutto[0]["ertek"]

    eredmeny = None
    if lako:
        alap = lako[0]
        levon = [t for t in nem_lako if t["ebbol"] and t["pozicio"] > alap["pozicio"]]
        ertek = alap["ertek"] - sum(t["ertek"] for t in levon)
        eredmeny = mezo(ertek, "hirdetés szövege (lakóterület)", MAGAS if not levon else KOZEPES,
                        megj=("Levonva: " + ", ".join(f"{t['ertek']:g} m²" for t in levon)) if levon else None)
    else:
        alap = (hasznos or ha or [None])[0]
        if alap:
            levon = [t for t in nem_lako if t["ebbol"] and t["pozicio"] > alap["pozicio"]
                     and t["pozicio"] - alap["pozicio"] < 160]
            ertek = alap["ertek"] - sum(t["ertek"] for t in levon)
            bizonytalan = [t for t in nem_lako if not t["ebbol"] and not t["kulon"]
                           and abs(t["pozicio"] - alap["pozicio"]) < 120]
            biz = KOZEPES
            ellenorzes = None
            megj = None
            if levon:
                megj = "A teljes " + f"{alap['ertek']:g} m²-ből levonva a nem lakófunkciójú részek: " + \
                       ", ".join(f"{t['ertek']:g} m²" for t in levon)
            if bizonytalan:
                biz = ALACSONY
                ellenorzes = "Nem egyértelmű, hogy a megadott alapterület tartalmazza-e: " + \
                             ", ".join(t["szoveg"] for t in bizonytalan)
            forras = "hirdetés szövege (" + ("hasznos alapterület" if alap["kat"] == "hasznos" else "alapterület") + ")"
            eredmeny = mezo(ertek, forras, biz, ellenorzes=ellenorzes, megj=megj)
    if strukturalt:
        if eredmeny is None:
            van_nem_lako = bool(nem_lako)
            eredmeny = mezo(float(strukturalt), "portál adata (alapterület)", ALACSONY,
                            ellenorzes="A portálon megadott alapterület; nem biztos, hogy csak lakóterület"
                            + (" (a szöveg nem lakófunkciójú részt is említ)" if van_nem_lako else ""),
                            megj="Felső határként kezelve")
        else:
            elteres = abs(float(strukturalt) - eredmeny["ertek"]) / max(1.0, float(strukturalt))
            if elteres > 0.05 and not eredmeny.get("megjegyzes"):
                eredmeny["ellentmondas"] = f"A portál {strukturalt:g} m²-t ír, a szöveg {eredmeny['ertek']:g} m²-t"
    if eredmeny is None:
        eredmeny = mezo(ellenorzes="A lakóterület nem állapítható meg a hirdetésből")
    elif re.search(r"(garázz?s?\w*|pincé\w*|tároló\w*|terasz\w*)\s*(együtt|is beleértve|beleszámítva)|beleértve a (garázs|pincé|tároló|terasz)", leiras or "", re.I) \
            and eredmeny["bizonyossag"] != ALACSONY and "Levonva" not in (eredmeny.get("megjegyzes") or "") and "levonva" not in (eredmeny.get("megjegyzes") or ""):
        eredmeny["bizonyossag"] = ALACSONY
        eredmeny["ellenorzes"] = "A megadott terület nem lakófunkciójú részt is tartalmaz (pl. garázs, pince); a tényleges lakóterület kisebb lehet"
    eredmeny["reszek"] = reszek
    return eredmeny


def telekmeret(leiras, strukturalt=None):
    ter = [t for t in teruletek(leiras or "") if t["kat"] == "telek" and t["ertek"] >= 50]
    eredmeny = None
    if ter:
        eredmeny = mezo(ter[0]["ertek"], "hirdetés szövege", KOZEPES if strukturalt is None else MAGAS)
        if len({round(t["ertek"]) for t in ter}) > 1:
            eredmeny["ellentmondas"] = "Több eltérő telekméret: " + ", ".join(f"{t['ertek']:g} m²" for t in ter[:4])
            eredmeny["bizonyossag"] = ALACSONY
    if strukturalt:
        if eredmeny is None:
            eredmeny = mezo(float(strukturalt), "portál adata", KOZEPES)
        elif abs(float(strukturalt) - eredmeny["ertek"]) / float(strukturalt) > 0.05:
            eredmeny["ellentmondas"] = f"A portál {strukturalt:g} m²-t ír, a szöveg {eredmeny['ertek']:g} m²-t"
            eredmeny["bizonyossag"] = ALACSONY
    return eredmeny or mezo(ellenorzes="A telekméret nem szerepel a hirdetésben")


# -------------------------------------------------------- falazat
TEGLA_RE = re.compile(r"tégl[aáé]\w*|porotherm|\bb\s?30\b|kisméretű tégla|kis méretű tégla|nagyméretű tégla|leier|wienerberger|kerámia falazó", re.I)
TEGLA_NEM_FAL = re.compile(r"^\w*\s*(kerítés|burkolat|burkolás|kémény|grill|lábazat|padló|kerti|díszítés|mintás|járda|kocsibeálló)", re.I)
NEM_TEGLA = [
    ("vályog", re.compile(r"vályog\w*|vert fal|sárfal|vertfal", re.I)),
    ("vegyes falazat", re.compile(r"vegyes falazat\w*|vegyes falaz\w*|vegyes szerkezet\w*|vegyes építés\w*", re.I)),
    ("könnyűszerkezet", re.compile(r"könnyűszerkezet\w*|könnyű szerkezet\w*|szendvicspanel\w*|fa vázas|favázas|osb", re.I)),
    ("fa", re.compile(r"\bfaház\w*|\bfa ház\w*|gerendaház\w*|boronaház\w*|fa szerkezetű ház|fából épült|rönkház\w*", re.I)),
    ("panel", re.compile(r"panelház\w*|panelből|betonpanel\w*|panel szerkezet\w*|panelépület\w*|vasbeton panel\w*", re.I)),
    ("egyéb (pórusbeton / zsalukő / kő)", re.compile(r"ytong|pórusbeton|gázbeton|zsalukő|zsaluzott beton|\bkőház|terméskő ház|vasbeton monolit", re.I)),
]


def falazat(leiras, strukturalt=None):
    s = norm(leiras or "")
    tegla = []
    for m in TEGLA_RE.finditer(s):
        if "vályogtégla" in s[max(0, m.start() - 6):m.end()].lower():
            continue
        if TEGLA_NEM_FAL.search(s[m.end():m.end() + 25]):
            continue
        if tagadott(s, m.start(), m.end()):
            continue
        tegla.append(m.group(0))
    negativ = []
    for nev, minta in NEM_TEGLA:
        for m in minta.finditer(s):
            if tagadott(s, m.start(), m.end()):
                continue
            negativ.append((nev, s[max(0, m.start() - 30):m.end() + 30].strip()))
            break
    if strukturalt:
        sl = strukturalt.lower()
        if "tégla" in sl:
            tegla.append("portál: " + strukturalt)
        else:
            for nev, minta in NEM_TEGLA:
                if minta.search(sl) or nev.split()[0] in sl:
                    negativ.append((nev, "portál: " + strukturalt))
    if negativ and not tegla:
        return mezo(negativ[0][0], "hirdetés szövege", MAGAS if len(negativ) == 1 else KOZEPES,
                    megj="; ".join(n[1] for n in negativ))
    if negativ and tegla:
        if any(n[0] == "vegyes falazat" for n in negativ):
            return mezo("vegyes falazat", "hirdetés szövege", MAGAS,
                        ellentmondas="Tégla és nem tégla szerkezet is szerepel",
                        megj="; ".join(n[1] for n in negativ))
        return mezo("ellentmondásos (tégla + " + ", ".join(sorted({n[0] for n in negativ})) + ")",
                    "hirdetés szövege", ALACSONY,
                    ellentmondas="A szöveg téglát és más szerkezetet is említ: " + "; ".join(n[1] for n in negativ),
                    ellenorzes="Helyszínen / tervrajzon ellenőrizni, mely épületrész milyen falazatú")
    if tegla:
        return mezo("tégla", "hirdetés szövege" if not tegla[0].startswith("portál") else "portál adata",
                    MAGAS if len(tegla) > 1 or not tegla[0].startswith("portál") else KOZEPES)
    return mezo(ellenorzes="A falazat nincs megadva a hirdetésben")


def falazat_kategoria(ertek):
    """tegla / nem_tegla / ellentmondasos / ismeretlen"""
    if ertek is None:
        return "ismeretlen"
    if ertek == "tégla":
        return "tegla"
    if ertek.startswith("ellentmondásos"):
        return "ellentmondasos"
    return "nem_tegla"


# ----------------------------------------------------- ingatlantípus
TIPUS_NEG = [
    ("ikerház", re.compile(r"ikerház\w*|ikerlakás\w*|ikerházi", re.I)),
    ("sorház", re.compile(r"sorház\w*|sorházi", re.I)),
    ("társasházi lakás", re.compile(r"társasház\w*|panellakás\w*|téglalakás\w*|lakás eladó|eladó lakás|emeleti lakás|lakásszövetkezet", re.I)),
    ("házrész", re.compile(r"házrész\w*|ház fele\b|ház felét|fél ház", re.I)),
    ("nyaraló / hétvégi ház", re.compile(r"nyaraló\w*|hétvégi ház\w*|üdülő\b|üdülőház|víkendház|zártkerti ház", re.I)),
]
TIPUS_POZ = re.compile(r"családi ház\w*|családiház\w*|önálló ház\w*|kertes ház\w*|családi otthon|szabadon álló|szabadonálló|különálló ház|egyszintes ház|kétszintes ház|lakóház", re.I)
NYARALO_RENDBEN = re.compile(r"állandó lakhatás|egész éves|egész évben lakható|lakóházként nyilvántartott|kivett lakóház", re.I)


def tipus(leiras, strukturalt=None):
    s = norm(leiras or "")
    neg = []
    for nev, minta in TIPUS_NEG:
        for m in minta.finditer(s):
            if tagadott(s, m.start(), m.end()):
                continue
            kornyezet = s[max(0, m.start() - 25):m.end() + 25].lower()
            if nev == "társasházi lakás" and re.search(r"nem társasház|társasház helyett|társasházi lakásból", kornyezet):
                continue
            if nev == "nyaraló / hétvégi ház" and re.search(r"nyaralónak is|üdülőövezet|közel|közelében|üdülő(?:k|kkel)", kornyezet):
                continue
            neg.append((nev, kornyezet.strip()))
            break
    poz = bool(TIPUS_POZ.search(s))
    st = (strukturalt or "").lower()
    if st:
        for nev, minta in TIPUS_NEG:
            if minta.search(st):
                neg.append((nev, "portál kategória: " + strukturalt))
        if re.search(r"családi|\bház\b|haz\b|ház\W*$", st) and not any(n[1].startswith("portál") for n in neg):
            poz = True
    if neg:
        nyaralo = [n for n in neg if n[0].startswith("nyaraló")]
        egyeb = [n for n in neg if not n[0].startswith("nyaraló")]
        if egyeb:
            return mezo(egyeb[0][0], "hirdetés szövege", MAGAS, megj=egyeb[0][1])
        if NYARALO_RENDBEN.search(s):
            return mezo("családi ház", "hirdetés szövege", KOZEPES,
                        ellenorzes="Nyaralóként is említett ingatlan; ellenőrizni a lakóházként való nyilvántartást",
                        megj=nyaralo[0][1])
        if poz:
            return mezo("bizonytalan (családi ház / nyaraló)", "hirdetés szövege", ALACSONY,
                        ellentmondas="Családi házként és nyaralóként is említi",
                        ellenorzes="Ellenőrizni, hogy állandó lakhatásra alkalmas, lakóházként nyilvántartott-e")
        return mezo("nyaraló / hétvégi ház", "hirdetés szövege", KOZEPES, megj=nyaralo[0][1])
    if poz:
        return mezo("családi ház", "hirdetés szövege" if TIPUS_POZ.search(s) else "portál kategória",
                    MAGAS if TIPUS_POZ.search(s) else KOZEPES)
    return mezo(ellenorzes="Az ingatlan típusa nem állapítható meg egyértelműen")


def tipus_kategoria(ertek):
    if ertek is None:
        return "ismeretlen"
    if ertek == "családi ház":
        return "haz"
    if ertek.startswith("bizonytalan"):
        return "bizonytalan"
    return "nem_haz"


# ----------------------------------------------------- jogi helyzet
def jogi(leiras):
    s = norm(leiras or "")
    kizaro, ellenorizendo, pozitiv, megjegyzes = [], [], [], []

    def kor(m, n=40):
        return s[max(0, m.start() - n):m.end() + n].strip()

    for m in re.finditer(r"osztatlan\s*közös\w*", s, re.I):
        if not tagadott(s, m.start(), m.end()):
            kizaro.append(("Osztatlan közös tulajdon", kor(m)))
            break
    for m in re.finditer(r"(ügyvédi\s*)?használati\s*megosztás\w*|ügyvédi megosztás\w*|használati megállapodás\w*", s, re.I):
        if not tagadott(s, m.start(), m.end()):
            kizaro.append(("Használati megosztás (nem önálló telek)", kor(m)))
            break
    for m in re.finditer(r"résztulajdon\w*|tulajdoni\s*hányad\w*|tulajdonrész\w*|eszmei\s*hányad\w*|(?<!\d)([1-9])\s*/\s*([2-9]|1\d)(?:-?\s?(?:ed|ad|od|öd))?\s*(?:rész|tulajdon|hányad)\w*", s, re.I):
        if tagadott(s, m.start(), m.end()):
            continue
        k = kor(m, 60).lower()
        if re.search(r"eladó|értékesít|megvásárolható|kerül eladásra|megvehető|eladásra kínál", k) and not re.search(r"teljes ingatlan|egészében|együtt|mindkét|1/1", k):
            kizaro.append(("Csak tulajdoni hányad eladó", kor(m, 60)))
        else:
            ellenorizendo.append(("Tulajdoni hányad szerepel a szövegben – a teljes 1/1 tulajdon megszerezhetősége ellenőrizendő", kor(m, 60)))
        break
    for m in re.finditer(r"(holtig\s*tartó\s*)?haszonélvez\w*", s, re.I):
        if tagadott(s, m.start(), m.end()):
            pozitiv.append("Haszonélvezettől mentes")
        elif torolheto(s, m.end()):
            ellenorizendo.append(("Haszonélvezeti jog szerepel, a szöveg szerint megszüntethető – ellenőrizendő", kor(m)))
        else:
            kizaro.append(("Haszonélvezeti jog terheli", kor(m)))
        break
    for m in re.finditer(r"jelzálog\w*|bankhitel terheli|hitel van rajta|hitellel terhelt|kölcsön terheli", s, re.I):
        if tagadott(s, m.start(), m.end()):
            pozitiv.append("Jelzálogtól mentes")
        elif torolheto(s, m.end()):
            megjegyzes.append("Jelzálog terheli, de a szöveg szerint az adásvétel során törölhető / kiváltható")
            pozitiv.append("Tehermentesíthető")
        else:
            ellenorizendo.append(("Jelzálogjog szerepel – az adásvétel során történő tehermentesítés ellenőrizendő", kor(m)))
        break
    for m in re.finditer(r"végrehajtás\w*", s, re.I):
        if not tagadott(s, m.start(), m.end()):
            ellenorizendo.append(("Végrehajtási jog / végrehajtás említése – magas jogi kockázat", kor(m)))
            break
    for m in re.finditer(r"elidegenítési\s*(és\s*terhelési\s*)?tilalom\w*|terhelési tilalom\w*", s, re.I):
        if not tagadott(s, m.start(), m.end()):
            ellenorizendo.append(("Elidegenítési és terhelési tilalom – feloldhatósága ellenőrizendő", kor(m)))
            break
    for m in re.finditer(r"árverés\w*|árverez\w*|\bmbvk\b|licit\w*", s, re.I):
        if not tagadott(s, m.start(), m.end()):
            ellenorizendo.append(("Árverés / licit – eltérő vásárlási folyamat és jogi kockázat", kor(m)))
            break
    if re.search(r"rendezetlen\s*(jogi|tulajdon)", s, re.I):
        ellenorizendo.append(("Rendezetlen jogi helyzet", ""))
    if re.search(r"(per[-–\s]*(,|és)?\s*)?teher\s*-?\s*(és\s*igény)?\s*mentes|tehermentes\w*|per-, teher|per- és tehermentes|igénymentes", s, re.I):
        pozitiv.append("Tehermentesnek hirdetik")
    if re.search(r"\b1\s*/\s*1\b|1/1-es|kizárólagos tulajdon|egyszemélyes tulajdon|egy tulajdonos", s, re.I):
        pozitiv.append("1/1 tulajdon")
    if re.search(r"önálló\s*helyrajzi\s*szám\w*|külön helyrajzi szám\w*|saját helyrajzi szám\w*", s, re.I):
        pozitiv.append("Önálló helyrajzi szám")

    if kizaro:
        statusz = "Kizáró feltétel azonosítható"
    elif ellenorizendo:
        statusz = "Ellenőrizendő"
    elif "Tehermentesnek hirdetik" in pozitiv or "Tehermentesíthető" in pozitiv:
        statusz = "Megfelelőnek tűnik"
    else:
        statusz = "Ellenőrizendő"
        ellenorizendo.append(("A hirdetés nem tartalmaz jogi információt (tehermentesség, haszonélvezet) – nem tekinthető automatikusan tehermentesnek", ""))
    return {
        "statusz": statusz,
        "kizaro": [{"ok": a, "idezet": b} for a, b in kizaro],
        "ellenorizendo": [{"ok": a, "idezet": b} for a, b in ellenorizendo],
        "pozitiv": sorted(set(pozitiv)),
        "megjegyzes": megjegyzes,
        "teendo": "A tulajdoni lap és a térképmásolat beszerzése, ügyvédi ellenőrzése minden esetben szükséges.",
    }


# ------------------------------------------------- hitelezhetőség
HITEL_NEG = re.compile(
    r"nem\s*hitelezhető|hitelre\s*nem|hitelből\s*nem|nem\s*vásárolható\s*meg\s*hitel\w*|bank(?:i|ok)?\s*(?:hitel\w*\s*)?nem\s*finanszíroz\w*|"
    r"(?:csak|kizárólag)\s*készpénz\w*|készpénzes\s*(?:vevő|vásárló|vételár)\w*(?![^.]{0,12}előny)|"
    r"banki\s*finanszírozásra\s*(?:nem|alkalmatlan)|bankilag\s*nem|banki\s*értékbecslésre\s*(?:nem|alkalmatlan)|"
    r"nem\s*befogadható|hitelképtelen\s*ingatlan|hitelre\s*alkalmatlan", re.I)
HITEL_POZ = re.compile(
    r"(?<!nem )(?<!nem\s)hitelezhető|hitelre\s*is|hitellel\s*is|bankképes|banki\s*finanszírozásra\s*alkalmas|"
    r"csok\w*|babaváró|otthon start|otthonstart|falusi\s*csok|hitel\w*\s*(?:is\s*)?igénybe\s*vehető|kivett\s*lakóház|"
    r"lakóházként\s*nyilvántartott|használatbavételi\s*engedéllyel\s*rendelkez\w*|van\s*használatbavételi", re.I)
HITEL_KOCKAZAT = [
    ("Zártkerti ingatlan", re.compile(r"zártkert\w*", re.I)),
    ("Gazdasági épületként nyilvántartott", re.compile(r"(kivett\s*)?gazdasági\s*épület\w*", re.I)),
    ("Engedély nélküli építmény / hozzáépítés", re.compile(r"engedély\s*nélkül\w*|engedély nélküli|nincs\s*(?:meg\s*)?(?:az\s*)?(?:építési\s*)?engedély", re.I)),
    ("Hiányzó használatbavételi engedély", re.compile(r"nincs\s*(?:meg\s*)?(?:még\s*)?(?:a\s*)?használatbavételi|használatbavételi\s*engedély\s*nélkül|használatbavételi\s*folyamatban", re.I)),
    ("Fennmaradási engedély kérdése", re.compile(r"fennmaradási\s*engedély\w*", re.I)),
    ("Térképmásolaton nem szereplő épület", re.compile(r"térképmásolaton\s*nem\s*szerepel\w*|nincs\s*feltüntetve\s*a\s*térkép|nincs\s*rajta\s*a\s*térképmásolaton", re.I)),
    ("Rendezetlen jogi helyzet", re.compile(r"rendezetlen\w*", re.I)),
    ("Osztatlan közös tulajdon", re.compile(r"osztatlan\s*közös\w*", re.I)),
    ("Készpénzes vevő előnyben", re.compile(r"készpénzes\s*(?:vevő|vásárló)\w*\s*előny\w*", re.I)),
]


def hitelezhetoseg_szoveg(leiras):
    s = norm(leiras or "")
    neg = []
    for m in HITEL_NEG.finditer(s):
        if m.group(0).lower().startswith("nem") and re.search(r"(nem\s*csak|nemcsak)\s*$", s[max(0, m.start() - 8):m.start() + 8], re.I):
            continue
        mondat = re.split(r"(?<=[.!?])\s+", s[max(0, m.start() - 80):m.end() + 80])
        neg.append(next((x.strip() for x in mondat if m.group(0) in x), m.group(0)))
    s_nelkul = HITEL_NEG.sub(" ", s)
    poz = []
    for m in HITEL_POZ.finditer(s_nelkul):
        if not tagadott(s_nelkul, m.start(), m.end()):
            mondat = re.split(r"(?<=[.!?])\s+", s_nelkul[max(0, m.start() - 60):m.end() + 60])
            poz.append(next((x.strip() for x in mondat if m.group(0) in x), m.group(0)))
    kock = []
    for nev, minta in HITEL_KOCKAZAT:
        m = minta.search(s)
        if m and not (nev == "Osztatlan közös tulajdon" and tagadott(s, m.start(), m.end())):
            if nev == "Fennmaradási engedély kérdése" and re.search(r"(megvan|rendelkezik|kiadták|megkapta)", s[m.start() - 40:m.end() + 40], re.I):
                continue
            kock.append({"ok": nev, "idezet": s[max(0, m.start() - 30):m.end() + 30].strip()})
    if neg:
        alap = "Nem hitelezhető"
    elif kock:
        alap = "Hitelezhetőség ellenőrizendő"
    elif poz:
        alap = "Valószínűleg hitelezhető"
    else:
        alap = "Hitelezhetőség ellenőrizendő"
    return {"szoveg_szerint": alap, "negativ": neg, "pozitiv": poz, "kockazatok": kock}


# ------------------------------------------------- állapot, kockázat
ALLAPOTOK = [
    ("új építésű", r"új\s*építésű|újépítésű|újonnan épült|átadás\w*\s*20\d\d|kulcsrakész"),
    ("újszerű", r"újszerű"),
    ("felújított", r"felújított|teljeskörűen felújít|teljes körűen felújít|frissen felújít|felújításra került"),
    ("jó állapotú", r"jó állapot\w*|kiváló állapot\w*|rendezett állapot\w*|megkímélt"),
    ("közepes állapotú", r"közepes állapot\w*|átlagos állapot\w*|lakható állapot\w*"),
    ("erősen felújítandó", r"erősen felújítandó|teljes felújításra szorul|felújításra szoruló|teljes felújítás\w* szükséges|lakhatatlan|romos|bontandó|bontásra"),
    ("felújítandó", r"felújítandó|felújításra vár|felújítást igényel|korszerűsítendő|frissítésre szorul"),
]
KOCKAZATOK = [
    ("Nedvesedés / vizesedés", r"vizes(?:edik|edés|ek| fal)|nedves\w*|salétrom\w*|talajnedvesség|felszívód\w*", 3),
    ("Beázás", r"beáz\w*|ázik a tető|beázott", 3),
    ("Penészedés", r"penész\w*", 2),
    ("Repedések / statikai kérdés", r"repedés\w*|repedt|statikai\w*|süllyed\w*|megsüllyed\w*|alapozás\s*nélkül", 4),
    ("Azbeszt (pala tető)", r"azbeszt\w*|\bpala\s*(?:tető|fedés)\w*|palatető\w*|palafedés\w*", 3),
    ("Régi tető / tetőfelújítás szükséges", r"tető\w*\s*(?:felújítandó|cserére szorul|beázik|rossz)|tetőcsere\s*szükséges", 3),
    ("Régi elektromos hálózat", r"régi\s*(?:villany|elektromos)\w*|alumínium\s*vezeték\w*|villanyhálózat\s*felújítandó", 2),
    ("Közművek hiánya", r"nincs\s*(?:bevezetve\s*)?(?:a\s*)?(?:gáz|csatorna|víz|közmű)\w*|közművesítetlen|emésztő|szikkasztó", 2),
    ("Régi nyílászárók", r"régi\s*(?:fa\s*)?nyílászáró\w*|nyílászárók\s*cserére|szimpla\s*üveg", 1),
    ("Fűtés korszerűsítése szükséges", r"vegyestüzelés\w*|cserépkály\w*|konvektor\w*|nincs\s*fűtés", 1),
    ("Szigeteletlen épület", r"szigeteletlen|nincs\s*szigetel\w*|hőszigetelés\s*nélkül", 1),
    ("Árvíz- / belvízveszély", r"belvíz\w*|árvíz\w*|ártér\w*|ártéri", 3),
    ("Lejtős / nehezen megközelíthető telek", r"meredek|erősen lejtős|nehezen megközelíthető|földút", 1),
    ("Bérlő / lakó az ingatlanban", r"bérlővel|bérlő\s*lakja|lakottan|lakóval együtt", 2),
]


def allapot(leiras):
    s = norm(leiras or "").lower()
    for nev, minta in ALLAPOTOK:
        m = re.search(minta, s)
        if m and not tagadott(s, m.start(), m.end()):
            return mezo(nev, "hirdetés szövege", KOZEPES)
    return mezo(ellenorzes="Az állapot nincs megadva")


def muszaki_kockazatok(leiras):
    s = norm(leiras or "")
    ki = []
    for nev, minta, suly in KOCKAZATOK:
        m = re.search(minta, s, re.I)
        if m and not tagadott(s, m.start(), m.end()):
            ki.append({"nev": nev, "sulyossag": suly, "idezet": s[max(0, m.start() - 35):m.end() + 35].strip(),
                       "forras": "hirdetés szövege"})
    return ki


ALKU_JELEK = [
    ("Alkuképes / irányár", r"alkuképes|alku\s*lehetséges|irányár|árban\s*(?:lehet\s*)?(?:alku|megegyez)|ár\s*megegyezés\s*szerint|rugalmas\w*\s*(?:ár|eladó)", 2),
    ("Sürgős eladás", r"sürgős\w*|mielőbb\w*|költözés\s*miatt\s*sürg|gyors\s*eladás|azonnal\s*költözhető", 1),
    ("Árcsökkentés a szövegben", r"árcsökken\w*|leárazva|leárazott|árat\s*csökkent|új\s*ár", 2),
    ("Csere / beszámítás", r"csere\w*\s*(?:is\s*)?(?:érdekel|lehetséges|szóba)|beszámít\w*", 1),
]


def alku_jelek(leiras):
    s = norm(leiras or "")
    return [{"nev": n, "suly": w} for n, m, w in ALKU_JELEK if re.search(m, s, re.I)]


CIM_RE = re.compile(
    r"([A-ZÁÉÍÓÖŐÚÜŰ][a-záéíóöőúüű]+(?:[ -][A-ZÁÉÍÓÖŐÚÜŰa-záéíóöőúüű][a-záéíóöőúüű]+){0,3})\s+"
    r"(utca|út|u\.|tér|köz|sor|sétány|dűlő|lejtő|körút|fasor|liget|park|lakópark)\b\.?\s*(\d{1,4}(?:/[A-Za-z0-9]+|\s?[a-z]\b)?)?")
CIM_TILTO = re.compile(r"^(Fő|Az|A|Egy|Kertes|Csendes|Nyugodt|Zsákutca|Aszfaltos|Közeli|Közel|Belső|Új|Kis|Nagy|Saját)$")


def cim(leiras, elsodleges=""):
    for szoveg in (elsodleges, leiras):
        s = norm(szoveg or "")
        for m in CIM_RE.finditer(s):
            nev = m.group(1).strip()
            if CIM_TILTO.match(nev) or (m.group(2) in ("park", "liget", "sor") and not m.group(3)):
                continue
            return {"utca": f"{nev} {m.group(2)}", "hazszam": (m.group(3) or "").strip() or None}
    return None


def egyeb_adatok(leiras):
    s = norm(leiras or "")
    ki = {}
    m = re.search(r"(?:épült|építés\w*\s*(?:éve|ideje)?:?|építési év:?)\s*(?:kb\.?\s*)?(?:a\s*)?(1[89]\d\d|20[0-3]\d)", s, re.I)
    if m:
        ki["epitesi_ev"] = int(m.group(1))
    m = re.search(r"(\d{1,2})\s*(?:\+\s*(\d)\s*(?:fél)?)?\s*szob\w*", s, re.I)
    if m:
        ki["szobak"] = m.group(0)
    m = re.search(r"(gázcirkó|gáz cirkó|kondenzációs kazán|hőszivattyú\w*|padlófűtés\w*|vegyes\s*tüzelés\w*|távfűtés|cserépkály\w*|gázkonvektor\w*|elektromos fűtés)", s, re.I)
    if m:
        ki["futes"] = m.group(0)
    return ki


def elemez(leiras, strukturalt=None):
    """A teljes elemzés: strukturalt = portál/e-mail által adott mezők
    (ar, alapterulet, telek, telepules, cim, tipus, falazat, cim_sor)."""
    st = strukturalt or {}
    leiras = norm(leiras or "")
    fej = " ".join(str(st.get(k) or "") for k in ("cim_sor", "telepules", "cim"))
    ar_szoveg = ar_kinyeres(leiras)
    if st.get("ar"):
        ar = mezo(int(st["ar"]), "portál / értesítő adata", MAGAS)
        if ar_szoveg and abs(ar_szoveg - st["ar"]) / st["ar"] > 0.02:
            ar["ellentmondas"] = f"A szövegben {ar_szoveg:,} Ft szerepel".replace(",", " ")
    elif ar_szoveg:
        ar = mezo(ar_szoveg, "hirdetés szövege", KOZEPES)
    else:
        ar = mezo(ellenorzes="Az ár nem szerepel")

    hely = None
    if st.get("telepules"):
        h = settlements.fo_telepules(st["telepules"]) or {"telepules": st["telepules"].strip(), "kerulet": None}
        hely = {"telepules": h["telepules"], "kerulet": h.get("kerulet"), "bizonyossag": MAGAS, "forras": "portál / értesítő adata"}
    if not hely or (hely["telepules"] == "Budapest" and not hely.get("kerulet")):
        h = settlements.fo_telepules(leiras, fej)
        if h and (not hely or h["telepules"] == "Budapest"):
            hely = {"telepules": h["telepules"], "kerulet": h.get("kerulet") or (hely or {}).get("kerulet"),
                    "bizonyossag": h["bizonyossag"], "forras": "hirdetés szövege"}
    c = cim(leiras, fej) if not st.get("cim") else {"utca": st["cim"], "hazszam": None}

    return {
        "ar": ar,
        "lakoterulet": lakoterulet(leiras, st.get("alapterulet")),
        "telek": telekmeret(leiras, st.get("telek")),
        "falazat": falazat(leiras, st.get("falazat")),
        "tipus": tipus(leiras + " " + (st.get("cim_sor") or ""), st.get("tipus")),
        "allapot": allapot(leiras),
        "jogi": jogi(leiras),
        "hitel": hitelezhetoseg_szoveg(leiras),
        "kockazatok": muszaki_kockazatok(leiras),
        "alku": alku_jelek(leiras),
        "hely": hely,
        "cim": c,
        "egyeb": egyeb_adatok(leiras),
        "leiras_hossz": len(leiras),
    }
