"""Települések és budapesti városrészek felismerése a hirdetési szövegekben."""
import re
import unicodedata

# A Camponától nagyjából 50 km-es körzetben lévő települések (a felismeréshez).
# A lista bővíthető; a tényleges távolságot mindig útvonaltervező számolja.
TELEPULESEK = [
    "Budapest", "Budaörs", "Törökbálint", "Diósd", "Érd", "Tárnok", "Sóskút", "Biatorbágy",
    "Páty", "Budakeszi", "Budajenő", "Telki", "Perbál", "Tök", "Zsámbék", "Herceghalom",
    "Pusztazámor", "Százhalombatta", "Ercsi", "Tordas", "Gyúró", "Martonvásár",
    "Ráckeresztúr", "Baracska", "Kajászó", "Vál", "Etyek", "Alcsútdoboz", "Bicske",
    "Felcsút", "Iváncsa", "Besnyő", "Adony", "Szigetszentmiklós", "Halásztelek", "Tököl",
    "Szigethalom", "Szigetcsép", "Szigetszentmárton", "Szigetújfalu", "Ráckeve", "Makád",
    "Lórév", "Dunaharaszti", "Taksony", "Dunavarsány", "Délegyháza", "Majosháza", "Áporka",
    "Kiskunlacháza", "Bugyi", "Alsónémedi", "Ócsa", "Felsőpakony", "Gyál", "Vecsés", "Üllő",
    "Gyömrő", "Péteri", "Monor", "Monorierdő", "Maglód", "Ecser", "Pécel", "Isaszeg",
    "Gödöllő", "Kerepes", "Kistarcsa", "Csömör", "Nagytarcsa", "Mogyoród", "Fót", "Dunakeszi",
    "Göd", "Veresegyház", "Őrbottyán", "Erdőkertes", "Szada", "Pomáz", "Budakalász",
    "Szentendre", "Üröm", "Pilisborosjenő", "Solymár", "Nagykovácsi", "Remeteszőlős",
    "Pilisszentiván", "Pilisvörösvár", "Piliscsaba", "Tinnye", "Pilisszentkereszt",
    "Csobánka", "Leányfalu", "Tahitótfalu", "Pócsmegyer", "Szigetmonostor", "Dunabogdány",
    "Sülysáp", "Úri", "Mende", "Gomba", "Bénye", "Káva", "Csévharaszt", "Vasad",
    "Nyáregyháza", "Inárcs", "Kakucs", "Dabas", "Hernád", "Pilisjászfalu", "Üröm",
    "Visegrád", "Pilis", "Tápiószecső", "Zsámbok", "Tura", "Vácrátót", "Sződ", "Csomád",
    "Kisoroszi", "Szár", "Újbarok", "Mány", "Óbarok", "Zichyújfalu", "Kápolnásnyék",
    "Velence", "Gárdony", "Pázmánd", "Nadap", "Vereb", "Lovasberény", "Dunaújváros",
    "Kulcs", "Rácalmás", "Szabadszállás", "Örkény", "Pusztavacs", "Táborfalva",
]

# Alternatív nevek, településrészek -> település
ALIASOK = {
    "Érdliget": "Érd", "Parkváros": "Érd", "Tusculanum": "Érd",
    "Bia": "Biatorbágy", "Torbágy": "Biatorbágy",
    "Szigetszentmiklós-Lakihegy": "Szigetszentmiklós", "Lakihegy": "Szigetszentmiklós",
    "Dunakeszi-Alag": "Dunakeszi", "Alag": "Dunakeszi",
    "Pomázi": "Pomáz", "Ercsi": "Ercsi", "Monori": "Monor",
}

# Budapesti városrészek -> kerület (római szám)
VAROSRESZEK = {
    "Budafok": "XXII", "Nagytétény": "XXII", "Budatétény": "XXII", "Baross Gábor-telep": "XXII",
    "Kelenföld": "XI", "Gazdagrét": "XI", "Sasad": "XI", "Albertfalva": "XI", "Őrmező": "XI",
    "Csepel": "XXI", "Királyerdő": "XXI", "Pesterzsébet": "XX", "Soroksár": "XXIII",
    "Kispest": "XIX", "Wekerletelep": "XIX", "Pestszentlőrinc": "XVIII", "Pestszentimre": "XVIII",
    "Rákoskeresztúr": "XVII", "Rákosmente": "XVII", "Rákoshegy": "XVII", "Rákoscsaba": "XVII",
    "Rákosliget": "XVII", "Rákosszentmihály": "XVI", "Mátyásföld": "XVI", "Sashalom": "XVI",
    "Cinkota": "XVI", "Árpádföld": "XVI", "Rákospalota": "XV", "Pestújhely": "XV",
    "Újpest": "IV", "Békásmegyer": "III", "Óbuda": "III", "Csillaghegy": "III",
    "Pasarét": "II", "Hűvösvölgy": "II", "Pesthidegkút": "II", "Zugló": "XIV",
    "Angyalföld": "XIII", "Svábhegy": "XII", "Mátyáshegy": "III", "Kőbánya": "X",
}

ROMAI = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII",
         "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX", "XXI", "XXII", "XXIII"]

TOLDALEKOK = ["", "on", "en", "ön", "n", "i", "ban", "ben", "ra", "re", "ról", "ről", "hoz",
              "hez", "höz", "tól", "től", "nál", "nél", "ig", "ot", "et", "öt", "t", "ba", "be",
              "beli", "béli", "iak", "iek", "ból", "ből", "ba"]


def norm(s: str) -> str:
    return unicodedata.normalize("NFC", s or "")


def _nev_minta(nev: str) -> re.Pattern:
    toldalek = "|".join(sorted({re.escape(t) for t in TOLDALEKOK if t}, key=len, reverse=True))
    return re.compile(r"(?<![\wÀ-ž])" + re.escape(nev) + r"(?:" + toldalek + r")?(?![\wÀ-ž])")


_MINTAK = None


def _mintak():
    global _MINTAK
    if _MINTAK is None:
        nevek = {}
        for t in TELEPULESEK:
            nevek[t] = ("telepules", t)
        for a, t in ALIASOK.items():
            nevek[a] = ("telepules", t)
        for v, k in VAROSRESZEK.items():
            nevek[v] = ("varosresz", k)
        # hosszabb nevek elöl, hogy a „Gödöllő” ne „Göd” legyen
        _MINTAK = [(n, info, _nev_minta(n)) for n, info in sorted(nevek.items(), key=lambda x: -len(x[0]))]
    return _MINTAK


KERULET_RE = re.compile(r"\b(?:Budapest[,\s]*)?([IVXL]{1,5})\.\s*(?:ker(?:ület|\.)|kerület)", re.I)
KERULET_SZAM_RE = re.compile(r"\b(\d{1,2})\.\s*ker(?:ület|\.)", re.I)
IRSZ_BP_RE = re.compile(r"\b1(\d{2})\d\s+Budapest|\bBudapest,?\s+1(\d{2})\d\b")


def kerulet_romai(szam: int):
    if 1 <= szam <= 23:
        return ROMAI[szam - 1]
    return None


def felismer(szoveg: str):
    """Visszaadja a felismert helyeket előfordulási sorrendben:
    [{'telepules': 'Érd', 'kerulet': None, 'pozicio': 12}, ...]"""
    s = norm(szoveg)
    talalatok = []
    foglalt = []

    def utkozik(a, b):
        return any(not (b <= x or a >= y) for x, y in foglalt)

    for nev, (tipus, ertek), minta in _mintak():
        for m in minta.finditer(s):
            if utkozik(m.start(), m.end()):
                continue
            foglalt.append((m.start(), m.end()))
            if tipus == "telepules":
                talalatok.append({"telepules": ertek, "kerulet": None, "pozicio": m.start()})
            else:
                talalatok.append({"telepules": "Budapest", "kerulet": ertek, "pozicio": m.start(), "varosresz": nev})
    for m in KERULET_RE.finditer(s):
        r = m.group(1).upper()
        if r in ROMAI:
            talalatok.append({"telepules": "Budapest", "kerulet": r, "pozicio": m.start()})
    for m in KERULET_SZAM_RE.finditer(s):
        r = kerulet_romai(int(m.group(1)))
        if r:
            talalatok.append({"telepules": "Budapest", "kerulet": r, "pozicio": m.start()})
    for m in IRSZ_BP_RE.finditer(s):
        szam = int(m.group(1) or m.group(2))
        r = kerulet_romai(szam)
        if r:
            talalatok.append({"telepules": "Budapest", "kerulet": r, "pozicio": m.start()})
    talalatok.sort(key=lambda x: x["pozicio"])
    # ha van kerületes budapesti találat, az felülírja a puszta "Budapest"-et
    return talalatok


def fo_telepules(szoveg: str, elsodleges: str = ""):
    """A legvalószínűbb település. Az `elsodleges` (pl. cím/hirdetés fejléce) előnyt élvez."""
    for forras, biz in ((elsodleges, "közepes"), (szoveg, "alacsony")):
        if not forras:
            continue
        t = felismer(forras)
        if not t:
            continue
        # leggyakoribb település; Budapestnél a kerület
        szamlalo = {}
        for x in t:
            kulcs = x["telepules"]
            szamlalo.setdefault(kulcs, []).append(x)
        legjobb = max(szamlalo.items(), key=lambda kv: (len(kv[1]), -kv[1][0]["pozicio"]))
        telep = legjobb[0]
        kerulet = next((x["kerulet"] for x in legjobb[1] if x.get("kerulet")), None)
        return {"telepules": telep, "kerulet": kerulet, "bizonyossag": biz}
    return None


def azonos_telepules(a: str, b: str) -> bool:
    return norm(a).strip().lower() == norm(b).strip().lower()
