"""Alapértelmezett keresési feltételek és beállítások."""
import copy

ALAP_BEALLITASOK = {
    "max_ar": 56_000_000,
    "alku_max_ar": 65_000_000,
    "hitel_kivetel_max_ar": 30_000_000,
    "min_lakoterulet": 90,
    "min_telek": 500,
    "elfogadott_falazat": ["tégla"],
    "max_kozuti_km": 35,
    "kiindulopont": {
        "nev": "Campona bevásárlóközpont, 1222 Budapest, Nagytétényi út 37–43.",
        "kereses": "Campona, Nagytétényi út 37, 1222 Budapest",
        "lat": 47.4075, "lon": 19.0185,
    },
    "kizart_telepulesek": ["Ercsi", "Pomáz", "Monor"],
    "keresesi_idopontok": ["08:00", "18:00"],
    "ertesitesi_email": "",
    "ertesitesek": {
        "uj_megfelelo": True,
        "uj_igeretes": True,
        "arcsokkenes": True,
        "keretbe_kerult": True,
        "ujrahirdetes": True,
        "visszatert": True,
    },
    "igeretes_min_pont": 55,
    "sulyok": {
        "ar_ertek": 25, "elhelyezkedes": 20, "hazmeret": 15,
        "telekmeret": 15, "muszaki": 15, "adatminoseg": 10,
    },
    "kepek_megjelenitese": True,
    "fenykep_elemzes": False,
    "email_forras": {
        "aktiv": True,
        "visszatekintes_nap": 14,
        "portal_domainek": [
            "ingatlan.com", "jofogas.hu", "otthonterkep.hu", "zenga.hu", "ingatlanbazar.hu",
            "dh.hu", "otpip.hu", "oc.hu", "gdn-ingatlan.hu", "remax.hu", "openhouse.hu",
            "cbh.hu", "ingatlanok.hu", "koltozzbe.hu", "startlak.hu",
        ],
    },
}

FALAZAT_OPCIOK = ["tégla", "vegyes falazat", "vályog", "könnyűszerkezet", "fa", "panel",
                  "egyéb (pórusbeton / zsalukő / kő)"]

ERTESITES_NEVEK = {
    "uj_megfelelo": "Új, megfelelő ingatlan",
    "uj_igeretes": "Új, ellenőrizendő, de ígéretes ingatlan",
    "arcsokkenes": "Megfelelő ingatlan árcsökkenése",
    "keretbe_kerult": "Az ár a keretbe került",
    "ujrahirdetes": "Újrahirdetés",
    "visszatert": "Korábban eltűnt hirdetés visszatért",
}


def beallitasok(felhasznalo_allapot):
    """Az alapértelmezésekre ráírja a felhasználó által mentett beállításokat."""
    b = copy.deepcopy(ALAP_BEALLITASOK)
    mentett = (felhasznalo_allapot or {}).get("beallitasok") or {}
    for k, v in mentett.items():
        if isinstance(v, dict) and isinstance(b.get(k), dict):
            b[k].update(v)
        elif v is not None:
            b[k] = v
    return b
