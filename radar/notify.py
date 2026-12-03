"""E-mail-értesítések (Gmail SMTP, ingyenes, alkalmazásjelszóval)."""
import datetime as dt
import html
import smtplib
import ssl
from email.message import EmailMessage

from .config import ERTESITES_NEVEK


def _ft(x):
    return "ismeretlen" if x is None else f"{x:,.0f} Ft".replace(",", " ")


def _m2(x):
    return "ismeretlen" if x is None else f"{x:g} m²"


def tetel_adatok(ing):
    a = ing["adat"]
    g = ing.get("geo") or {}
    hely = a.get("hely") or {}
    telep = hely.get("telepules", "ismeretlen")
    if hely.get("kerulet"):
        telep += f" {hely['kerulet']}. kerület"
    tav = "ismeretlen"
    if g.get("km") is not None:
        tav = f"{g['km']:g} km" + (f" (kb. {g['perc']} perc)" if g.get("perc") else "")
        if g.get("pontossag") == "település":
            tav += " – becsült, a település közepéig"
    return {
        "megnevezes": ing.get("megnevezes") or "Családi ház",
        "telepules": telep,
        "ar": _ft(a["ar"]["ertek"]),
        "hazmeret": _m2(a["lakoterulet"]["ertek"]),
        "telek": _m2(a["telek"]["ertek"]),
        "falazat": a["falazat"]["ertek"] or "ismeretlen",
        "tavolsag": tav,
        "hitel": ing["ertekeles"]["hitel_statusz"],
        "jogi": ing["ertekeles"]["jogi_statusz"],
        "pont": ing.get("pontozas", {}).get("pont"),
        "kategoria": ing["ertekeles"]["kategoria_nev"],
        "elonyok": (ing.get("pontozas", {}).get("elonyok") or [])[:4],
        "kockazatok": (ing.get("pontozas", {}).get("kockazatok") or [])[:4] + ing["ertekeles"]["ellenorizendo"][:2],
        "linkek": ing.get("linkek") or [],
    }


def level_osszeallitas(tetelek, alkalmazas_url=""):
    """tetelek: [{'esemeny': kulcs, 'reszlet': str, 'ingatlan': ing}]"""
    targy_db = len(tetelek)
    targy = f"IngatlanRadar: {targy_db} új értesítés" if targy_db != 1 else \
        f"IngatlanRadar: {ERTESITES_NEVEK.get(tetelek[0]['esemeny'], 'értesítés')} – {tetel_adatok(tetelek[0]['ingatlan'])['telepules']}"
    sorok, h = [], []
    h.append("<div style='font-family:Arial,sans-serif;max-width:680px;color:#1b1b1b'>")
    h.append("<h2 style='margin:0 0 12px'>IngatlanRadar értesítés</h2>")
    for t in tetelek:
        d = tetel_adatok(t["ingatlan"])
        esem = ERTESITES_NEVEK.get(t["esemeny"], t["esemeny"])
        sorok.append(f"== {esem}: {d['megnevezes']} ({d['telepules']}) ==")
        if t.get("reszlet"):
            sorok.append(t["reszlet"])
        mezok = [("Település", d["telepules"]), ("Ár", d["ar"]), ("Házméret (lakóterület)", d["hazmeret"]),
                 ("Telekméret", d["telek"]), ("Falazat", d["falazat"]), ("Közúti távolság a kiindulóponttól", d["tavolsag"]),
                 ("Hitelezhetőség", d["hitel"]), ("Tulajdonjogi státusz", d["jogi"]),
                 ("Pontszám", f"{d['pont']} / 100" if d["pont"] is not None else "–"), ("Kategória", d["kategoria"])]
        for k, v in mezok:
            sorok.append(f"{k}: {v}")
        if d["elonyok"]:
            sorok.append("Előnyök: " + "; ".join(d["elonyok"]))
        if d["kockazatok"]:
            sorok.append("Kockázatok / ellenőrizendő: " + "; ".join(d["kockazatok"]))
        for l in d["linkek"]:
            sorok.append("Eredeti hirdetés: " + l)
        sorok.append("")
        h.append("<div style='border:1px solid #ddd;border-radius:10px;padding:14px 16px;margin:0 0 14px'>")
        h.append(f"<div style='font-size:13px;color:#a33;font-weight:bold'>{html.escape(esem)}</div>")
        h.append(f"<div style='font-size:18px;font-weight:bold;margin:4px 0'>{html.escape(d['megnevezes'])} – {html.escape(d['telepules'])}</div>")
        if t.get("reszlet"):
            h.append(f"<div style='margin:0 0 8px'>{html.escape(t['reszlet'])}</div>")
        h.append("<table style='border-collapse:collapse;font-size:14px'>")
        for k, v in mezok:
            h.append(f"<tr><td style='padding:2px 12px 2px 0;color:#666'>{html.escape(k)}</td><td style='padding:2px 0'><b>{html.escape(str(v))}</b></td></tr>")
        h.append("</table>")
        if d["elonyok"]:
            h.append("<p style='margin:8px 0 0'><b>Előnyök:</b> " + html.escape("; ".join(d["elonyok"])) + "</p>")
        if d["kockazatok"]:
            h.append("<p style='margin:4px 0 0'><b>Kockázatok / ellenőrizendő:</b> " + html.escape("; ".join(d["kockazatok"])) + "</p>")
        for l in d["linkek"]:
            h.append(f"<p style='margin:6px 0 0'><a href='{html.escape(l)}'>Eredeti hirdetés megnyitása</a></p>")
        h.append("</div>")
    if alkalmazas_url:
        sorok.append("Az összes találat: " + alkalmazas_url)
        h.append(f"<p><a href='{html.escape(alkalmazas_url)}'>Összes találat megnyitása az IngatlanRadarban</a></p>")
    h.append("<p style='color:#777;font-size:12px'>Az elemzés a hirdetés szövegén alapuló automatikus becslés. "
             "A hitelezhetőséget a bank, a jogi helyzetet a tulajdoni lap és ügyvéd, a műszaki állapotot szakember igazolhatja.</p></div>")
    return targy, "\n".join(sorok), "".join(h)


def kuld(felado, jelszo, cimzett, targy, szoveg, html_torzs, smtp_factory=None):
    msg = EmailMessage()
    msg["Subject"] = targy
    msg["From"] = f"IngatlanRadar <{felado}>"
    msg["To"] = cimzett
    msg.set_content(szoveg)
    msg.add_alternative(html_torzs, subtype="html")
    if smtp_factory:
        s = smtp_factory()
    else:
        s = smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context(), timeout=60)
    try:
        s.login(felado, jelszo)
        s.send_message(msg)
    finally:
        try:
            s.quit()
        except Exception:
            pass


def most():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
