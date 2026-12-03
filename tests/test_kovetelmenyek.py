"""A specifikáció 20. fejezetében előírt tesztesetek + további ellenőrzések.
Futtatás: python -m pytest -q
"""
import copy
import datetime as dt

import pytest

from radar import config, crypto, pipeline, textparse as tp
from radar.main import TZ, esedekes_idopont
from radar.sources import email_alerts


class HamisGeo:
    """Teszt-útvonaltervező: a település -> km táblából dolgozik, hálózat nélkül."""
    TAVOLSAG = {"Diósd": 11.0, "Érd": 14.5, "Törökbálint": 13.0, "Ercsi": 30.0, "Pomáz": 33.0, "Monor": 34.0,
                "Biatorbágy": 22.0, "Budapest": 12.0, "Tárnok": 20.0, "Gyúró": 34.0, "Martonvásár": 36.0,
                "Tököl": 15.0, "Dabas": 55.0}

    def __init__(self):
        self.hibak = []

    def helymeghatarozas(self, hely, cim=None):
        km = self.TAVOLSAG.get(hely["telepules"], 25.0)
        return {"lat": km, "lon": 0.0, "pontossag": "cím" if cim and cim.get("hazszam") else "település", "leiras": "teszt"}

    def kozuti_tavolsag(self, honnan, hova):
        return {"km": hova[0], "perc": round(hova[0] * 1.3), "szolgaltato": "teszt"}


def hirdetes(telep="Diósd", ar="45 M Ft", lt=120, telek=800, fal="Téglából épült.", jog="Per- és tehermentes, 1/1 tulajdon.",
             hitel="Hitelre is megvásárolható.", extra="", utca="Rózsa utca 12."):
    return (f"Eladó családi ház {telep}, {utca} {fal} A ház lakóterülete {lt} m², a telek {telek} m². "
            f"{jog} {hitel} {extra} Irányár: {ar}.")


def futtat_egy(szoveg, url="https://pelda.hu/hirdetes/1234567", beall=None, ido="2026-12-01T07:00:00+00:00"):
    radar = pipeline.ures_radar()
    felh = {"kezi_hirdetesek": [{"id": "t1", "url": url, "leiras": szoveg, "hozzaadva": ido}]}
    if beall:
        felh["beallitasok"] = beall
    pipeline.futtat(radar, felh, HamisGeo(), {}, ido)
    assert len(radar["ingatlanok"]) == 1
    return next(iter(radar["ingatlanok"].values()))


def stat(ing, kulcs):
    return next(f["statusz"] for f in ing["ertekeles"]["feltetelek"] if f["kulcs"] == kulcs)


# ---------------------------------------------------------- árak és hitel
def test_29m_nem_hitelezheto_teglahaz_megfelelo():
    ing = futtat_egy(hirdetes(ar="29 000 000 Ft", hitel="Nem hitelezhető, csak készpénzes vevőknek."))
    assert ing["ertekeles"]["hitel_statusz"] == "Hitelezhetőség nem feltétel"
    assert ing["ertekeles"]["kategoria"] == "megfelelo"


def test_35m_nem_hitelezheto_kizart():
    ing = futtat_egy(hirdetes(ar="35 M Ft", hitel="Nem hitelezhető."))
    assert ing["ertekeles"]["hitel_statusz"] == "Nem hitelezhető"
    assert ing["ertekeles"]["kategoria"] == "kizart"
    assert stat(ing, "hitel") == "nem teljesül"


def test_45m_hitelezheto_megfelelo():
    ing = futtat_egy(hirdetes(ar="45 M Ft", hitel="Hitelezhető, CSOK igénybe vehető."))
    assert ing["ertekeles"]["hitel_statusz"] == "Valószínűleg hitelezhető"
    assert ing["ertekeles"]["kategoria"] == "megfelelo"
    assert 0 <= ing["pontozas"]["pont"] <= 100


def test_55m_ismeretlen_hitel_ellenorizendo():
    ing = futtat_egy(hirdetes(ar="55 M Ft", hitel=""))
    assert ing["ertekeles"]["hitel_statusz"] == "Hitelezhetőség ellenőrizendő"
    assert ing["ertekeles"]["kategoria"] == "ellenorizendo"


def test_60m_alkulehetoseg():
    ing = futtat_egy(hirdetes(ar="60 M Ft", extra="Az ár alkuképes, sürgősen eladó."))
    assert ing["ertekeles"]["kategoria"] == "alku"
    assert ing["alku"]["figyelmeztetes"].startswith("Ez csak becslés")
    assert ing["alku"]["tenyezok"]


def test_66m_alku_hatar_felett_kizart():
    ing = futtat_egy(hirdetes(ar="66 M Ft"))
    assert ing["ertekeles"]["kategoria"] == "kizart"


def test_keszpenzes_pelda_42_es_28():
    s = "Az ingatlan csak készpénzes vevőknek eladó."
    assert futtat_egy(hirdetes(ar="42 M Ft", hitel=s))["ertekeles"]["kategoria"] == "kizart"
    assert futtat_egy(hirdetes(ar="28 M Ft", hitel=s))["ertekeles"]["kategoria"] == "megfelelo"


# ------------------------------------------------------------- méretek
def test_85m2_kizart():
    ing = futtat_egy(hirdetes(lt=85))
    assert stat(ing, "lakoterulet") == "nem teljesül"
    assert ing["ertekeles"]["kategoria"] == "kizart"


def test_95m2_megfelelo():
    ing = futtat_egy(hirdetes(lt=95))
    assert stat(ing, "lakoterulet") == "teljesül"


def test_garazs_levonas():
    a = tp.elemez("Eladó családi ház. A ház 120 m², ebből 35 m² garázs. Telek 700 m².")
    assert a["lakoterulet"]["ertek"] == 85
    a = tp.elemez("Az épület 110 m², de ebből 30 m² garázs.")
    assert a["lakoterulet"]["ertek"] == 80


def test_kulon_garazs_nem_vonodik_le():
    a = tp.elemez("A 120 m² lakóterületű ház mellett külön 30 m²-es garázs is van.")
    assert a["lakoterulet"]["ertek"] == 120


def test_450_telek_kizart():
    ing = futtat_egy(hirdetes(telek=450))
    assert stat(ing, "telek") == "nem teljesül"
    assert ing["ertekeles"]["kategoria"] == "kizart"


def test_600_telek_megfelelo():
    ing = futtat_egy(hirdetes(telek=600))
    assert stat(ing, "telek") == "teljesül"


def test_negyszogol_atvaltas():
    a = tp.elemez("Családi ház 200 négyszögöl telken.")
    assert a["telek"]["ertek"] == pytest.approx(719, abs=1)


# ------------------------------------------------------------ falazat
def test_vegyes_falazat_kizart():
    ing = futtat_egy(hirdetes(fal="Vegyes falazatú épület."))
    assert stat(ing, "falazat") == "nem teljesül"
    assert ing["ertekeles"]["kategoria"] == "kizart"


def test_tegla_es_valyog_ellentmondas():
    ing = futtat_egy(hirdetes(fal="A ház téglából épült, de a hozzáépítés vályog."))
    assert stat(ing, "falazat") == "ellenőrizendő"
    assert ing["adat"]["falazat"]["ellentmondas"]


def test_ismeretlen_falazat_ellenorizendo():
    ing = futtat_egy(hirdetes(fal=""))
    assert stat(ing, "falazat") == "ellenőrizendő"


def test_tegla_kerites_nem_falazat():
    assert tp.elemez("Könnyűszerkezetes ház, tégla kerítéssel.")["falazat"]["ertek"] == "könnyűszerkezet"


# --------------------------------------------------------- jogi helyzet
def test_osztatlan_kozos_kizart():
    ing = futtat_egy(hirdetes(jog="Osztatlan közös tulajdonban lévő ingatlan."))
    assert stat(ing, "osztatlan") == "nem teljesül"
    assert ing["ertekeles"]["kategoria"] == "kizart"


def test_haszonelvezet_kizart():
    ing = futtat_egy(hirdetes(jog="Holtig tartó haszonélvezeti jog terheli."))
    assert stat(ing, "haszonelvezet") == "nem teljesül"
    assert ing["ertekeles"]["kategoria"] == "kizart"


def test_haszonelvezettol_mentes_rendben():
    ing = futtat_egy(hirdetes(jog="Per- és tehermentes, haszonélvezettől mentes."))
    assert stat(ing, "haszonelvezet") == "teljesül"


def test_ismeretlen_tulajdoni_helyzet_ellenorizendo():
    ing = futtat_egy(hirdetes(jog=""))
    assert stat(ing, "tehermentes") == "ellenőrizendő"
    assert ing["ertekeles"]["kategoria"] == "ellenorizendo"
    assert ing["ertekeles"]["jogi_statusz"] == "Ellenőrizendő"


def test_hasznalati_megosztas_telek():
    ing = futtat_egy(hirdetes(jog="A telek 600 m², ügyvédi használati megosztással."))
    assert ing["ertekeles"]["kategoria"] == "kizart"


def test_ket_tulajdonos_teljes_ingatlan_rendben():
    a = tp.jogi("A két tulajdonos 1/2-1/2 arányban, együtt a teljes ingatlant értékesíti. Tehermentes.")
    assert a["statusz"] != "Kizáró feltétel azonosítható"


def test_csak_tulajdoni_hanyad_kizart():
    a = tp.jogi("Eladó a családi ház 1/2 tulajdoni hányada.")
    assert a["statusz"] == "Kizáró feltétel azonosítható"


def test_jelzalog_torolheto():
    a = tp.jogi("Jelzálog terheli, amely a vételárból kiváltható. Egyebekben tehermentes.")
    assert a["statusz"] == "Megfelelőnek tűnik"


# ------------------------------------------------------------- távolság
def test_34_km_cim_alapjan_megfelelo():
    ing = futtat_egy(hirdetes(telep="Gyúró"))
    assert ing["geo"]["km"] == 34.0
    assert stat(ing, "tavolsag") == "teljesül"


def test_36_km_kizart():
    ing = futtat_egy(hirdetes(telep="Martonvásár"))
    assert stat(ing, "tavolsag") == "nem teljesül"
    assert ing["ertekeles"]["kategoria"] == "kizart"


def test_telepulesszintu_hatar_kozelben_ellenorizendo():
    ing = futtat_egy(hirdetes(telep="Gyúró", utca=""))
    assert ing["geo"]["pontossag"] == "település"
    assert stat(ing, "tavolsag") == "ellenőrizendő"


def test_telepulesszintu_biztosan_belul():
    ing = futtat_egy(hirdetes(telep="Diósd", utca=""))
    assert stat(ing, "tavolsag") == "teljesül"


@pytest.mark.parametrize("telep", ["Ercsi", "Pomáz", "Monor"])
def test_kizart_telepulesek(telep):
    ing = futtat_egy(hirdetes(telep=telep))
    assert stat(ing, "telepules") == "nem teljesül"
    assert ing["ertekeles"]["kategoria"] == "kizart"


def test_kizart_telepules_szerkesztheto():
    ing = futtat_egy(hirdetes(telep="Ercsi"), beall={"kizart_telepulesek": ["Pomáz"]})
    assert stat(ing, "telepules") == "teljesül"


# ---------------------------------------------------------- duplikáció
def test_tobb_oldalon_azonos_ingatlan_osszevonva():
    ido = "2026-12-01T07:00:00+00:00"
    radar = pipeline.ures_radar()
    s1 = hirdetes(telep="Érd", lt=118, telek=812, ar="49,9 M Ft")
    s2 = hirdetes(telep="Érd", lt=118, telek=812, ar="48,5 M Ft", extra="Kérje irodánk segítségét!")
    felh = {"kezi_hirdetesek": [{"id": "a", "url": "https://ingatlan.com/31234567", "leiras": s1, "hozzaadva": ido},
                                {"id": "b", "url": "https://dh.hu/elado-haz/erd/123456", "leiras": s2, "hozzaadva": ido}]}
    pipeline.futtat(radar, felh, HamisGeo(), {}, ido)
    assert len(radar["ingatlanok"]) == 1
    ing = next(iter(radar["ingatlanok"].values()))
    assert len(ing["forrasok"]) == 2
    assert {f["ar"] for f in ing["forrasok"]} == {49_900_000, 48_500_000}
    assert any(e["mezo"] == "Ár" for e in ing["elteresek"])


def test_bizonytalan_egyezes_nem_vonodik_ossze():
    ido = "2026-12-01T07:00:00+00:00"
    radar = pipeline.ures_radar()
    felh = {"kezi_hirdetesek": [
        {"id": "a", "url": "https://x.hu/1111111", "leiras": hirdetes(telep="Érd", lt=118, telek=812), "hozzaadva": ido},
        {"id": "b", "url": "https://y.hu/2222222", "leiras": hirdetes(telep="Érd", lt=150, telek=812, utca="Fő utca 3."), "hozzaadva": ido}]}
    pipeline.futtat(radar, felh, HamisGeo(), {}, ido)
    assert len(radar["ingatlanok"]) == 2


def test_kezi_szetvalasztas_es_osszevonas():
    ido = "2026-12-01T07:00:00+00:00"
    radar = pipeline.ures_radar()
    s = hirdetes(telep="Érd", lt=118, telek=812)
    felh = {"kezi_hirdetesek": [{"id": "a", "url": "https://x.hu/1111111", "leiras": s, "hozzaadva": ido},
                                {"id": "b", "url": "https://y.hu/2222222", "leiras": s, "hozzaadva": ido}]}
    pipeline.futtat(radar, felh, HamisGeo(), {}, ido)
    assert len(radar["ingatlanok"]) == 1
    lid_b = pipeline.lid_of("https://y.hu/2222222")
    felh["szetvalasztasok"] = [lid_b]
    pipeline.futtat(radar, felh, HamisGeo(), {}, ido)
    assert len(radar["ingatlanok"]) == 2
    felh["szetvalasztasok"] = []
    felh["osszevonasok"] = [[pipeline.lid_of("https://x.hu/1111111"), lid_b]]
    pipeline.futtat(radar, felh, HamisGeo(), {}, ido)
    assert len(radar["ingatlanok"]) == 1


# ------------------------------------- ártörténet, újrahirdetés, értesítés
class Forras:
    def __init__(self):
        self.lista = []
        self.hiba = None

    def __call__(self, radar, b):
        if self.hiba:
            raise RuntimeError(self.hiba)
        return copy.deepcopy(self.lista), {}


def email_hird(url, ar, telep="Törökbálint", lt=130, telek=900):
    return {"forras": "email", "portal": "ingatlan.com", "url": url, "cim_sor": f"Eladó családi ház, {telep}",
            "leiras": hirdetes(telep=telep, lt=lt, telek=telek, ar=f"{ar} M Ft"), "strukturalt": {"ar": ar * 1_000_000},
            "kep": None, "eszlelve": None}


def test_arcsokkenes_es_ertesites_egyszer():
    f = Forras()
    kuldott = []
    kuldo = lambda c, t, s, h: kuldott.append((c, t, s))
    radar, felh = pipeline.ures_radar(), {"beallitasok": {"ertesitesi_email": "teszt@pelda.hu"}}
    f.lista = [email_hird("https://ingatlan.com/30000001", 52)]
    pipeline.futtat(radar, felh, HamisGeo(), {"email": f}, "2026-12-01T07:00:00+00:00", kuldo)
    assert len(kuldott) == 1 and "megfelel" in kuldott[0][2].lower()
    f.lista = [email_hird("https://ingatlan.com/30000001", 49)]
    pipeline.futtat(radar, felh, HamisGeo(), {"email": f}, "2026-12-02T07:00:00+00:00", kuldo)
    ing = next(iter(radar["ingatlanok"].values()))
    assert ing["ar"]["elso_ar"] == 52_000_000 and ing["ar"]["aktualis_ar"] == 49_000_000
    assert ing["ar"]["legalacsonyabb_ar"] == 49_000_000 and ing["ar"]["valtozas_ft"] == -3_000_000
    assert len(kuldott) == 2 and "Árcsökkenés" in kuldott[1][2]
    # változatlan ingatlanról nem megy újra értesítés
    pipeline.futtat(radar, felh, HamisGeo(), {"email": f}, "2026-12-03T07:00:00+00:00", kuldo)
    assert len(kuldott) == 2


def test_keretbe_kerult():
    f = Forras()
    kuldott = []
    radar, felh = pipeline.ures_radar(), {"beallitasok": {"ertesitesi_email": "teszt@pelda.hu"}}
    f.lista = [email_hird("https://ingatlan.com/30000002", 59)]
    pipeline.futtat(radar, felh, HamisGeo(), {"email": f}, "2026-12-01T07:00:00+00:00", lambda *a: kuldott.append(a))
    assert next(iter(radar["ingatlanok"].values()))["ertekeles"]["kategoria"] == "alku"
    f.lista = [email_hird("https://ingatlan.com/30000002", 55)]
    pipeline.futtat(radar, felh, HamisGeo(), {"email": f}, "2026-12-02T07:00:00+00:00", lambda *a: kuldott.append(a))
    assert "keretbe került" in kuldott[-1][2]


def test_ujrahirdetes_es_visszateres():
    f = Forras()
    radar, felh = pipeline.ures_radar(), {}
    f.lista = [email_hird("https://ingatlan.com/30000003", 50)]
    pipeline.futtat(radar, felh, HamisGeo(), {"email": f}, "2026-10-01T07:00:00+00:00")
    lid_a = pipeline.lid_of("https://ingatlan.com/30000003")
    felh["inaktiv_jelolesek"] = {lid_a: "2026-10-05T07:00:00+00:00"}
    f.lista = []
    pipeline.futtat(radar, felh, HamisGeo(), {"email": f}, "2026-10-06T07:00:00+00:00")
    ing = next(iter(radar["ingatlanok"].values()))
    assert ing["aktiv"] is False  # a korábbi ingatlan nem veszett el
    # ugyanaz a ház új hirdetéssel (új azonosító, másik portál)
    uj = email_hird("https://jofogas.hu/budapest/haz_40000003.htm", 48)
    uj["portal"] = "jofogas.hu"
    f.lista = [uj]
    pipeline.futtat(radar, felh, HamisGeo(), {"email": f}, "2026-11-20T07:00:00+00:00")
    assert len(radar["ingatlanok"]) == 1
    ing = next(iter(radar["ingatlanok"].values()))
    assert any(e["tipus"] == "ujrahirdetes" for e in ing["esemenyek"])
    # az eltűntnek jelölt eredeti hirdetés is visszatér
    f.lista = [email_hird("https://ingatlan.com/30000003", 48)]
    pipeline.futtat(radar, felh, HamisGeo(), {"email": f}, "2026-11-21T07:00:00+00:00")
    ing = next(iter(radar["ingatlanok"].values()))
    assert any(e["tipus"] == "visszatert" for e in ing["esemenyek"])


def test_sikertelen_forraslekeres_nem_torol():
    f = Forras()
    radar, felh = pipeline.ures_radar(), {}
    f.lista = [email_hird("https://ingatlan.com/30000004", 50)]
    pipeline.futtat(radar, felh, HamisGeo(), {"email": f}, "2026-12-01T07:00:00+00:00")
    f.hiba = "Időtúllépés"
    naplo = pipeline.futtat(radar, felh, HamisGeo(), {"email": f}, "2026-12-01T17:00:00+00:00")
    assert naplo["forrasok"]["email"]["ok"] is False
    assert radar["forras_statusz"]["email"]["hiba"] == "Időtúllépés"
    assert len(radar["ingatlanok"]) == 1 and next(iter(radar["ingatlanok"].values()))["aktiv"]


def test_sikertelen_email_kuldes_ujraprobalas():
    f = Forras()
    radar, felh = pipeline.ures_radar(), {"beallitasok": {"ertesitesi_email": "teszt@pelda.hu"}}
    f.lista = [email_hird("https://ingatlan.com/30000005", 50)]

    def hibas(*a):
        raise OSError("SMTP kapcsolat megszakadt")
    naplo = pipeline.futtat(radar, felh, HamisGeo(), {"email": f}, "2026-12-01T07:00:00+00:00", hibas)
    assert naplo["ertesitesek"]["hiba"]
    assert len(radar["ertesitesek"]["fuggo"]) == 1
    kuldott = []
    pipeline.futtat(radar, felh, HamisGeo(), {"email": f}, "2026-12-01T17:00:00+00:00", lambda *a: kuldott.append(a))
    assert len(kuldott) == 1 and radar["ertesitesek"]["fuggo"] == []


# ------------------------------------------------------ e-mail elemzés
ERTESITO_HTML = """<html><body><table>
<tr><td><a href="https://ingatlan.com/szukites/elado+haz">Keresés módosítása</a></td></tr>
<tr><td class="card"><a href="https://ingatlan.com/34567890?utm_source=alert"><img src="https://img.example/1.jpg"></a>
<div>Eladó családi ház</div><div>Diósd, Rózsa utca</div><div>54,9 M Ft</div><div>124 m² · 3 szoba · 812 m² telek</div></td></tr>
<tr><td class="card"><a href="https://ingatlan.com/34567891">Részletek</a><div>Eladó ház Ercsi</div><div>39,5 M Ft</div>
<div>98 m² 620 m² telek</div></td></tr>
<tr><td><a href="https://ingatlan.com/leiratkozas?x=1">Leiratkozás</a></td></tr></table></body></html>"""


def test_ertesito_level_feldolgozasa():
    from email.message import EmailMessage
    m = EmailMessage()
    m["From"] = "ingatlan.com <ertesito@ingatlan.com>"
    m["Subject"] = "Új hirdetések a mentett keresésedhez"
    m["Date"] = "Tue, 01 Dec 2026 06:00:00 +0100"
    m.set_content("lásd HTML")
    m.add_alternative(ERTESITO_HTML, subtype="html")
    ki = email_alerts.level_feldolgozas(m, config.ALAP_BEALLITASOK["email_forras"]["portal_domainek"])
    urlek = {x["url"]: x for x in ki}
    assert set(urlek) == {"https://ingatlan.com/34567890", "https://ingatlan.com/34567891"}
    a = urlek["https://ingatlan.com/34567890"]["strukturalt"]
    assert a["ar"] == 54_900_000 and a["alapterulet"] == 124 and a["telek"] == 812 and a["telepules"] == "Diósd"
    assert urlek["https://ingatlan.com/34567890"]["kep"] == "https://img.example/1.jpg"
    assert urlek["https://ingatlan.com/34567891"]["strukturalt"]["telepules"] == "Ercsi"


def test_ertesitobol_szarmazo_adat_ellenorizendo_nem_kitalalt():
    """Csak kivonat áll rendelkezésre: a lakóterület felső határ, a falazat ismeretlen -> ellenőrizendő."""
    f = Forras()
    f.lista = [{"forras": "email", "portal": "ingatlan.com", "url": "https://ingatlan.com/35555555",
                "cim_sor": "Eladó családi ház Diósd 54,9 M Ft 124 m² 812 m² telek", "leiras": "",
                "strukturalt": {"ar": 54_900_000, "alapterulet": 124, "telek": 812, "telepules": "Diósd", "tipus": "ház"},
                "kep": None, "eszlelve": None}]
    radar = pipeline.ures_radar()
    pipeline.futtat(radar, {}, HamisGeo(), {"email": f}, "2026-12-01T07:00:00+00:00")
    ing = next(iter(radar["ingatlanok"].values()))
    assert ing["ertekeles"]["kategoria"] == "ellenorizendo"
    assert ing["adat"]["falazat"]["ertek"] is None
    assert stat(ing, "lakoterulet") == "ellenőrizendő"


def test_sajat_kuldes_ingatlanradar_targgyal():
    from email.message import EmailMessage
    m = EmailMessage()
    m["From"] = "en@gmail.com"
    m["Subject"] = "IngatlanRadar"
    m.set_content("https://www.otthonterkep.hu/hirdetes/987654\n" + hirdetes())
    ki = email_alerts.level_feldolgozas(m, ["otthonterkep.hu"])
    assert ki[0]["forras"] == "kezi" and "Téglából" in ki[0]["leiras"]


# ---------------------------------------------------- tárolás, ütemezés
def test_titkositas_oda_vissza_es_rossz_jelszo():
    adat = {"ékezet": "árvíztűrő tükörfúrógép", "szam": [1, 2, 3]}
    s = crypto.titkosit(adat, "Jelszó-123")
    assert "árvíz" not in s
    assert crypto.visszafejt(s, "Jelszó-123") == adat
    with pytest.raises(crypto.RosszJelszo):
        crypto.visszafejt(s, "rossz")


def test_utemezes_napi_ketszer():
    t = ["08:00", "18:00"]
    h = lambda s: dt.datetime.fromisoformat(s).replace(tzinfo=TZ)
    assert esedekes_idopont(h("2026-12-02T07:30"), t, h("2026-12-01T18:00").isoformat()) is None
    s = esedekes_idopont(h("2026-12-02T08:07"), t, h("2026-12-01T18:00").isoformat())
    assert s.hour == 8
    assert esedekes_idopont(h("2026-12-02T09:07"), t, s.isoformat()) is None
    # késve érkező futás is pótolja a kimaradt időpontot
    assert esedekes_idopont(h("2026-12-03T00:07"), t, h("2026-12-02T08:00").isoformat()).hour == 18


def test_beallitasok_mentese_ervenyesul():
    ing = futtat_egy(hirdetes(lt=95), beall={"min_lakoterulet": 100})
    assert stat(ing, "lakoterulet") == "nem teljesül"


def test_pontozas_magyarazat():
    ing = futtat_egy(hirdetes())
    p = ing["pontozas"]
    assert len(p["miert"]) == 6 and isinstance(p["elonyok"], list) and "hianyzik" in p
