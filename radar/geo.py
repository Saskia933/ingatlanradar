"""Helymeghatározás (OpenStreetMap Nominatim) és közúti távolság (OSRM útvonaltervező).

Mindkét szolgáltatás ingyenes; a felhasználási szabályaik szerint legfeljebb
1 kérés/másodperc, azonosító User-Agent, és az eredményeket gyorsítótárazzuk.
"""
import math
import time

USER_AGENT = "IngatlanRadar/1.0 (szemelyes ingatlanfigyelo; github.com)"
NOMINATIM = "https://nominatim.openstreetmap.org/search"
OSRM_SZERVEREK = [
    "https://routing.openstreetmap.de/routed-car/route/v1/driving/",
    "https://router.project-osrm.org/route/v1/driving/",
]


class GeoHiba(Exception):
    pass


def legvonal_km(a, b):
    r = 6371.0
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    d = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(d))


class Geo:
    def __init__(self, cache, http_get=None, varakozas=1.1):
        self.cache = cache  # {"geokod": {...}, "utvonal": {...}}
        self.cache.setdefault("geokod", {})
        self.cache.setdefault("utvonal", {})
        self._get = http_get
        self.varakozas = varakozas
        self._utolso = 0.0
        self.hibak = []

    def _http(self, url, params):
        if self._get is None:
            import requests
            sess = requests.Session()
            sess.headers["User-Agent"] = USER_AGENT
            self._get = lambda u, p: sess.get(u, params=p, timeout=25)
        tav = time.time() - self._utolso
        if tav < self.varakozas:
            time.sleep(self.varakozas - tav)
        self._utolso = time.time()
        for probalkozas in range(3):
            try:
                r = self._get(url, params)
                if r.status_code == 200:
                    return r.json()
                if r.status_code in (429, 502, 503, 504):
                    time.sleep(3 * (probalkozas + 1))
                    continue
                raise GeoHiba(f"HTTP {r.status_code}")
            except GeoHiba:
                raise
            except Exception as e:  # hálózati hiba, időtúllépés
                if probalkozas == 2:
                    raise GeoHiba(str(e))
                time.sleep(3 * (probalkozas + 1))
        raise GeoHiba("A szolgáltatás nem válaszolt")

    # ------------------------------------------------------ geokódolás
    def _keres(self, q):
        if q in self.cache["geokod"]:
            return self.cache["geokod"][q]
        adat = self._http(NOMINATIM, {"q": q, "format": "jsonv2", "countrycodes": "hu", "limit": 1,
                                      "addressdetails": 1, "accept-language": "hu"})
        ered = None
        if adat:
            x = adat[0]
            ered = {"lat": float(x["lat"]), "lon": float(x["lon"]), "tipus": x.get("addresstype") or x.get("type"),
                    "cim": x.get("address", {}), "nev": x.get("display_name")}
        self.cache["geokod"][q] = ered
        return ered

    def helymeghatarozas(self, hely, cim=None):
        """Visszaad: {lat, lon, pontossag: 'cím'|'utca'|'település', leiras} vagy None"""
        if not hely or not hely.get("telepules"):
            return None
        telep = hely["telepules"]
        if telep == "Budapest" and hely.get("kerulet"):
            telep_q = f"Budapest {hely['kerulet']}. kerület"
        else:
            telep_q = telep
        try:
            if cim and cim.get("utca"):
                q = f"{cim['utca']} {cim.get('hazszam') or ''}, {telep if telep != 'Budapest' else 'Budapest'}, Magyarország".replace("  ", " ")
                r = self._keres(q)
                if r and self._telepulesben(r, telep):
                    pont = "cím" if cim.get("hazszam") and r["tipus"] in ("building", "house", "place") else "utca"
                    if r["tipus"] in ("city", "town", "village", "municipality", "suburb", "city_district"):
                        pont = None
                    if pont:
                        return {"lat": r["lat"], "lon": r["lon"], "pontossag": pont, "leiras": r["nev"]}
            r = self._keres(telep_q + ", Magyarország")
            if r:
                return {"lat": r["lat"], "lon": r["lon"], "pontossag": "település",
                        "leiras": (r["nev"] or telep_q) + " (a település/kerület közepe – becsült hely)"}
        except GeoHiba as e:
            self.hibak.append(f"Helymeghatározás sikertelen ({telep_q}): {e}")
        return None

    @staticmethod
    def _telepulesben(r, telep):
        c = r.get("cim") or {}
        nevek = " ".join(str(c.get(k, "")) for k in ("city", "town", "village", "municipality", "city_district", "suburb"))
        return telep.lower() in nevek.lower() or not nevek.strip()

    # --------------------------------------------------------- útvonal
    def kozuti_tavolsag(self, honnan, hova):
        kulcs = f"{honnan[0]:.5f},{honnan[1]:.5f};{hova[0]:.5f},{hova[1]:.5f}"
        if kulcs in self.cache["utvonal"]:
            return self.cache["utvonal"][kulcs]
        utolso_hiba = None
        for szerver in OSRM_SZERVEREK:
            try:
                url = f"{szerver}{honnan[1]:.6f},{honnan[0]:.6f};{hova[1]:.6f},{hova[0]:.6f}"
                adat = self._http(url, {"overview": "false", "alternatives": "true"})
                if adat.get("code") != "Ok" or not adat.get("routes"):
                    raise GeoHiba(adat.get("message") or adat.get("code") or "nincs útvonal")
                legrovidebb = min(adat["routes"], key=lambda r: r["distance"])
                ered = {"km": round(legrovidebb["distance"] / 1000, 1), "perc": round(legrovidebb["duration"] / 60),
                        "szolgaltato": szerver.split("/")[2]}
                self.cache["utvonal"][kulcs] = ered
                return ered
            except GeoHiba as e:
                utolso_hiba = e
        self.hibak.append(f"Útvonaltervezés sikertelen: {utolso_hiba}")
        return None
