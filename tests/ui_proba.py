"""Böngészős felülettesztelés (fejlesztői eszköz, nem kell a használathoz).

Helyi webszerveren megnyitja az index.html-t, a GitHub API-t egy memóriabeli
utánzattal helyettesíti, és végigkattintja a fő funkciókat.
Futtatás: python tests/ui_proba.py   (playwright szükséges)
"""
import base64
import json
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

GYOKER = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(GYOKER))
from radar import crypto, pipeline  # noqa: E402

JELSZO = "Teszt-jelszo-2026"
KOORD = {"Diósd": (47.4097, 18.9489, 11.2), "Érd": (47.3769, 18.9136, 14.8), "Törökbálint": (47.4352, 18.9136, 12.9),
         "Ercsi": (47.2496, 18.8975, 31.0), "Tárnok": (47.3597, 18.8597, 19.5), "Budapest": (47.4290, 19.0350, 6.0),
         "Biatorbágy": (47.4700, 18.8200, 22.4), "Gyál": (47.3842, 19.2214, 24.0), "Szigetszentmiklós": (47.3436, 19.0442, 12.1),
         "Martonvásár": (47.3160, 18.7900, 36.4)}


class DemoGeo:
    hibak = []

    def helymeghatarozas(self, hely, cim=None):
        la, lo, km = KOORD.get(hely["telepules"], (47.35, 19.0, 25.0))
        p = "cím" if cim and cim.get("hazszam") else "település"
        return {"lat": la + (0.004 if p == "cím" else 0), "lon": lo, "pontossag": p, "leiras": f"{hely['telepules']} (teszt)", "km": km}

    def kozuti_tavolsag(self, honnan, hova):
        for la, lo, km in KOORD.values():
            if abs(hova[1] - lo) < 1e-6:
                return {"km": km, "perc": round(km * 1.4), "szolgaltato": "teszt"}
        return {"km": 25.0, "perc": 30, "szolgaltato": "teszt"}


MINTAK = [
    ("Diósd", "Eladó családi ház Diósdon, a Rózsa utca 12. szám alatt. Téglából épült, 2005-ben. Lakóterülete 132 m², a telek 850 m². 4 szoba, gázcirkó fűtés. Felújított, jó állapotú. Per- és tehermentes, 1/1 tulajdon. Hitelezhető, CSOK igénybe vehető. Irányár: 54,9 M Ft.", "https://ingatlan.com/31111111"),
    ("Érd", "Érden eladó 118 m²-es családi ház 812 m² telken. B30 téglából épült, a tető 2019-ben felújítva. Tehermentes. Ár: 48,5 millió Ft. Alkuképes.", "https://ingatlan.com/32222222"),
    ("Érd", "Érd, Parkváros: 118 m² családi ház 812 m² telken, téglaépítésű, tehermentes. 49,9 M Ft.", "https://dh.hu/elado-haz/erd/7654321"),
    ("Törökbálint", "Törökbálinton erősen felújítandó családi ház, vizes falak, palatető. Kisméretű tégla. 95 m², 1100 m² telek. Csak készpénzes vevőknek! 29 000 000 Ft.", "https://jofogas.hu/pest/haz_123456789.htm"),
    ("Tárnok", "Tárnok csendes utcájában 140 m² lakóterületű ház 920 m² telken. 61 M Ft, irányár, sürgősen eladó. Tégla, per- és tehermentes, hitelre is megvásárolható.", "https://ingatlan.com/33333333"),
    ("Ercsi", "Ercsiben eladó tégla családi ház 120 m², 700 m² telek, tehermentes, 39 M Ft.", "https://ingatlan.com/34444444"),
    ("Biatorbágy", "Biatorbágyon családi ház, 105 m² ebből 25 m² garázs, 650 m² telek, tégla, 45 M Ft.", "https://ingatlan.com/35555555"),
    ("Gyál", "Gyálon eladó családi ház 100 m², 600 m² telek, holtig tartó haszonélvezeti jog terheli, tégla, 38 M Ft.", "https://ingatlan.com/36666666"),
    ("Szigetszentmiklós", "Eladó családi ház Szigetszentmiklós. 112 m², 540 m² telek. 52 M Ft.", "https://zenga.hu/hirdetes/9988776"),
    ("Budapest", "Budapest XXII. kerület, Budafok: 125 m² családi ház, téglából, 560 m² telek, tehermentes, 1/1, kivett lakóház udvar, 55,5 M Ft. Nedves pince.", "https://oc.hu/ingatlanok/H123456"),
]


def demo_adatok():
    radar = pipeline.ures_radar()
    felh = {"beallitasok": {"ertesitesi_email": "teszt@pelda.hu"}, "kedvencek": [], "megjegyzesek": {}, "elutasitott": [],
            "megtekintett": [], "kiegeszito_szovegek": {}, "osszevonasok": [], "szetvalasztasok": [], "inaktiv_jelolesek": {},
            "kezi_hirdetesek": [{"id": f"d{i}", "url": u, "leiras": s, "telepules": t, "hozzaadva": "2026-11-20T07:00:00+00:00"}
                                for i, (t, s, u) in enumerate(MINTAK)]}
    pipeline.futtat(radar, felh, DemoGeo(), {}, "2026-11-20T07:00:00+00:00")
    felh["kezi_hirdetesek"][1]["leiras"] = felh["kezi_hirdetesek"][1]["leiras"].replace("48,5", "46,9")
    pipeline.futtat(radar, felh, DemoGeo(), {}, "2026-12-01T17:00:00+00:00")
    return radar, felh


def main():
    from playwright.sync_api import sync_playwright
    radar, felh = demo_adatok()
    fajlok = {"data/felhasznalo.enc": crypto.titkosit(felh, JELSZO), "data/radar.enc": crypto.titkosit(radar, JELSZO),
              "data/allapot.json": "{}"}
    shak = {k: "sha0" for k in fajlok}
    irasok, dispatch = [], []

    srv = ThreadingHTTPServer(("127.0.0.1", 8765), partial(SimpleHTTPRequestHandler, directory=str(GYOKER)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def api(route):
        req = route.request
        url = req.url.split("api.github.com")[1]
        ut = url.split("?")[0]
        if ut == "/repos/teszt/ingatlanradar":
            return route.fulfill(json={"default_branch": "main"})
        if "/actions/workflows/radar.yml/runs" in ut:
            return route.fulfill(json={"workflow_runs": [{"status": "completed", "conclusion": "success", "event": "workflow_dispatch", "html_url": "x"}]})
        if ut.endswith("/dispatches"):
            dispatch.append(json.loads(req.post_data))
            return route.fulfill(status=204, body="")
        if "/contents/" in ut:
            fajl = ut.split("/contents/")[1]
            if req.method == "PUT":
                d = json.loads(req.post_data)
                fajlok[fajl] = base64.b64decode(d["content"]).decode()
                shak[fajl] = "sha" + str(len(irasok) + 1)
                irasok.append(fajl)
                return route.fulfill(json={"content": {"sha": shak[fajl]}})
            if fajl not in fajlok:
                return route.fulfill(status=404, json={"message": "Not Found"})
            if "raw" in (req.headers.get("accept") or ""):
                return route.fulfill(body=fajlok[fajl])
            return route.fulfill(json={"sha": shak[fajl], "content": base64.b64encode(fajlok[fajl].encode()).decode()})
        return route.fulfill(status=404, json={"message": "?"})

    hibak = []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        for meret, nev in (((1280, 900), "asztali"), ((390, 844), "telefon")):
            ctx = b.new_context(viewport={"width": meret[0], "height": meret[1]}, locale="hu-HU")
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: hibak.append(str(e)))
            pg.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text and hibak.append(m.text))
            pg.route("https://api.github.com/**", api)
            pg.route("https://fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css"))
            pg.route("https://cdnjs.cloudflare.com/**", lambda r: r.fulfill(body="", content_type="text/plain"))
            pg.route("https://*.tile.openstreetmap.org/**", lambda r: r.abort())
            pg.goto("http://127.0.0.1:8765/index.html")
            pg.fill("#j", JELSZO)
            pg.fill("#t", "github_pat_teszt")
            pg.fill("#r", "teszt/ingatlanradar")
            pg.click("button.btn.fo")
            pg.wait_for_selector("h1:has-text('Áttekintés')", timeout=15000)
            pg.screenshot(path=f"/tmp/ui_{nev}_attekintes.png", full_page=True)
            pg.goto("http://127.0.0.1:8765/index.html#lista")
            pg.wait_for_selector(".kartya")
            print(nev, "kártyák:", pg.locator(".kartya").count(), pg.inner_text("#talalatszam"))
            pg.screenshot(path=f"/tmp/ui_{nev}_lista.png", full_page=True)
            pg.locator(".kartya").first.click()
            pg.wait_for_selector(".reteg h1")
            pg.screenshot(path=f"/tmp/ui_{nev}_adatlap.png", full_page=False)
            if nev == "asztali":
                pg.click("#a-kedv")
                pg.wait_for_timeout(1500)
                print("írások kedvenc után:", irasok)
                pg.click("#bezar")
                for n in ("terkep", "kedvencek", "kizart", "forrasok", "beallitasok", "hozzaadas", "sugo"):
                    pg.goto(f"http://127.0.0.1:8765/index.html#{n}")
                    pg.wait_for_timeout(400)
                    pg.screenshot(path=f"/tmp/ui_{nev}_{n}.png", full_page=True)
                pg.goto("http://127.0.0.1:8765/index.html#beallitasok")
                pg.fill("#b-min_lakoterulet", "95")
                pg.click("#bf button.btn.fo")
                pg.wait_for_timeout(1500)
                uj = crypto.visszafejt(fajlok["data/felhasznalo.enc"], JELSZO)
                print("mentett min_lakoterulet:", uj["beallitasok"]["min_lakoterulet"], "kedvencek:", uj["kedvencek"])
                pg.goto("http://127.0.0.1:8765/index.html#attekintes")
                pg.click("#most")
                pg.wait_for_timeout(800)
                print("dispatch:", dispatch)
            ctx.close()
        b.close()
    srv.shutdown()
    print("JS-hibák:", hibak or "nincs")


if __name__ == "__main__":
    main()
