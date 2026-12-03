"""Portálok e-mail-értesítőinek feldolgozása egy Gmail-fiókból (IMAP, csak olvasás).

Csak a felhasználó saját postafiókjába érkezett leveleket olvassuk; a portálok
weboldalát nem töltjük le. Átirányító (követő) linkeknél legfeljebb a
követőszerver válaszának „Location” fejlécét kérdezzük le, magát a
hirdetésoldalt nem.
"""
import datetime as dt
import email
import email.policy
import hashlib
import imaplib
import re
from urllib.parse import parse_qs, unquote, urlparse

from .. import settlements, textparse as tp

URL_RE = re.compile(r"https?://[^\s<>\"')\]]+")
NEM_HIRDETES = re.compile(r"unsubscribe|leiratkoz|beallitas|settings|profil|login|bejelentkez|kereses|search|"
                          r"lista\?|/szukites|adatvedelem|privacy|aszf|help|sugo|facebook|instagram|apps\.apple|play\.google|"
                          r"\.(png|jpe?g|gif|svg|css)(\?|$)|mentett|favorites|kedvenc", re.I)


def _domain(url):
    h = urlparse(url).netloc.lower().split(":")[0]
    return h[4:] if h.startswith("www.") else h


def portal_domain(url, domainek):
    h = _domain(url)
    for d in domainek:
        if h == d or h.endswith("." + d):
            return d
    return None


def beagyazott_url(url):
    """Követő linkekben gyakran a cél URL paraméterként szerepel."""
    try:
        q = parse_qs(urlparse(url).query)
    except ValueError:
        return None
    for k in ("url", "u", "target", "redirect", "redirect_url", "r", "link", "dest", "destination", "to"):
        for v in q.get(k, []):
            v = unquote(v)
            if v.startswith("http"):
                return v
    return None


def hirdetes_url(url, domainek):
    """Kanonikus hirdetés-URL, ha az URL egy portál hirdetésére mutat; különben None."""
    d = portal_domain(url, domainek)
    if not d:
        return None
    p = urlparse(url)
    ut = p.path
    if NEM_HIRDETES.search(ut + "?" + p.query):
        return None
    if d == "ingatlan.com":
        m = re.search(r"/(\d{7,9})(?:[/?#]|$)", ut)
        return f"https://ingatlan.com/{m.group(1)}" if m else None
    if d == "jofogas.hu":
        m = re.search(r"_(\d{6,})\.htm", ut)
        return f"https://{p.netloc}{ut}" if m else None
    # általános szabály: legalább 5 számjegyű azonosító az útvonalban
    if re.search(r"\d{5,}", ut):
        return f"https://{p.netloc.lower()}{ut.rstrip('/')}"
    return None


def kivonat_elemzes(szoveg):
    """Egy értesítőlevélben a hirdetéshez tartozó rövid szövegből strukturált adatok."""
    s = tp.norm(szoveg)
    st = {"cim_sor": s[:300]}
    ar = tp.ar_kinyeres(s)
    if ar:
        st["ar"] = ar
    ter = tp.teruletek(s)
    telek = [t for t in ter if t["kat"] == "telek"]
    haz = [t for t in ter if t["kat"] != "telek" and 20 <= t["ertek"] <= 1000]
    if telek:
        st["telek"] = telek[0]["ertek"]
    if haz:
        st["alapterulet"] = haz[0]["ertek"]
    elif len(ter) >= 2 and not telek:
        # „120 m² · 800 m²” típusú felsorolás: az első a ház, a második a telek
        st["alapterulet"], st["telek"] = ter[0]["ertek"], ter[1]["ertek"]
    h = settlements.fo_telepules(s, s)
    if h:
        st["telepules"] = h["telepules"] + (f" {h['kerulet']}. kerület" if h.get("kerulet") else "")
    if re.search(r"\bház\b|családi|házat|haz\b", s, re.I):
        st["tipus"] = "ház"
    m = re.search(r"\b(tégla|vályog|könnyűszerkezet\w*|panel|vegyes falazat\w*)\b", s, re.I)
    if m:
        st["falazat"] = m.group(1)
    return st


def _blokk_szoveg(a_elem, hirdetes_urlek, domainek):
    """A linkhez tartozó, csak ezt az egy hirdetést tartalmazó legnagyobb blokk szövege."""
    legjobb = a_elem.get_text(" ", strip=True)
    elem = a_elem
    for _ in range(8):
        szulo = elem.parent
        if szulo is None or szulo.name in ("body", "html", "[document]"):
            break
        urlek = set()
        for a in szulo.find_all("a", href=True):
            u = hirdetes_url(beagyazott_url(a["href"]) or a["href"], domainek) or a["href"]
            if u in hirdetes_urlek:
                urlek.add(u)
        if len(urlek) > 1:
            break
        szoveg = szulo.get_text(" ", strip=True)
        if len(szoveg) > 900:
            break
        legjobb = szoveg
        elem = szulo
    kep = None
    kep_elem = elem.find("img") if hasattr(elem, "find") else None
    if kep_elem is not None and kep_elem.get("src", "").startswith("http"):
        kep = kep_elem["src"]
    return legjobb, kep


def level_feldolgozas(msg, domainek, feloldo=None):
    """Egy e-mail-üzenetből nyers hirdetések listája."""
    from bs4 import BeautifulSoup

    targy = str(msg.get("Subject", ""))
    felado = str(msg.get("From", ""))
    datum = msg.get("Date")
    try:
        eszlelve = email.utils.parsedate_to_datetime(datum).isoformat() if datum else None
    except (TypeError, ValueError):
        eszlelve = None
    html, szoveg = None, None
    for resz in msg.walk():
        ct = resz.get_content_type()
        if ct == "text/html" and html is None:
            html = resz.get_content()
        elif ct == "text/plain" and szoveg is None:
            szoveg = resz.get_content()

    # Saját, kézi beküldés: „IngatlanRadar” a tárgyban
    if "ingatlanradar" in targy.lower():
        torzs = szoveg or (BeautifulSoup(html, "lxml").get_text("\n") if html else "")
        urlek = URL_RE.findall(torzs)
        url = urlek[0].rstrip(".,;") if urlek else None
        leiras = URL_RE.sub(" ", torzs).strip()
        if not leiras and not url:
            return []
        return [{"forras": "kezi", "portal": _domain(url) if url else "kézi",
                 "url": url or ("kezi-email:" + hashlib.sha1(leiras.encode()).hexdigest()[:12]),
                 "cim_sor": targy.replace("IngatlanRadar", "").replace("ingatlanradar", "").strip(" :-"),
                 "leiras": leiras, "strukturalt": {}, "kep": None, "eszlelve": eszlelve}]

    eredmeny = {}
    if html:
        soup = BeautifulSoup(html, "lxml")
        linkek = []
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            cel = beagyazott_url(href) or href
            u = hirdetes_url(cel, domainek)
            if not u and feloldo and not portal_domain(cel, domainek):
                # követő link: csak ha a környezete hirdetésre utal
                kor = (a.parent.get_text(" ", strip=True) if a.parent else "")[:400]
                if re.search(r"(m2|m²|nm)\b", kor, re.I) and re.search(r"(ft|millió|m ft)", kor, re.I):
                    feloldott = feloldo(href)
                    u = hirdetes_url(feloldott, domainek) if feloldott else None
                    if u:
                        a["href"] = u
            if u:
                linkek.append((a, u))
        urlek = {u for _, u in linkek}
        for a, u in linkek:
            blokk, kep = _blokk_szoveg(a, urlek, domainek)
            reg = eredmeny.get(u)
            if reg is None or len(blokk) > len(reg["cim_sor"]):
                eredmeny[u] = {"cim_sor": blokk, "kep": kep or (reg or {}).get("kep")}
    elif szoveg:
        for m in URL_RE.finditer(szoveg):
            u = hirdetes_url(beagyazott_url(m.group(0)) or m.group(0), domainek)
            if u and u not in eredmeny:
                elotte = szoveg[max(0, m.start() - 350):m.start()]
                elotte = elotte.split("\n\n")[-1] if "\n\n" in elotte else elotte
                eredmeny[u] = {"cim_sor": " ".join(elotte.split()), "kep": None}
    ki = []
    for u, x in eredmeny.items():
        st = kivonat_elemzes(x["cim_sor"])
        ki.append({"forras": "email", "portal": portal_domain(u, domainek), "url": u, "cim_sor": st.pop("cim_sor"),
                   "leiras": "", "strukturalt": st, "kep": x["kep"], "eszlelve": eszlelve,
                   "level_targy": targy[:150], "level_felado": felado[:120]})
    return ki


def _all_mail(imap):
    try:
        typ, lista = imap.list()
        for sor in lista or []:
            s = sor.decode("utf-8", "replace")
            if "\\All" in s:
                m = re.search(r'"([^"]+)"\s*$', s) or re.search(r"\s(\S+)$", s)
                if m:
                    return m.group(1)
    except Exception:
        pass
    return "INBOX"


def gyujt(cim, jelszo, domainek, mar_feldolgozott, visszatekintes_nap=14, utolso_futas=None, feloldo=None):
    """Visszaad: (nyers_hirdetesek, uj_feldolgozott_azonositok, napló)"""
    naplo = {"levelek": 0, "portal_levelek": 0}
    imap = imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=60)
    try:
        imap.login(cim, jelszo)
        doboz = _all_mail(imap)
        imap.select(f'"{doboz}"' if " " in doboz and not doboz.startswith('"') else doboz, readonly=True)
        kezdet = dt.date.today() - dt.timedelta(days=visszatekintes_nap)
        if utolso_futas:
            try:
                kezdet = max(kezdet, dt.date.fromisoformat(utolso_futas[:10]) - dt.timedelta(days=2))
            except ValueError:
                pass
        honapok = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        since = f"{kezdet.day:02d}-{honapok[kezdet.month - 1]}-{kezdet.year}"
        typ, adat = imap.uid("search", None, "SINCE", since)
        uidok = (adat[0] or b"").split()
        hirdetesek, uj_id = [], []
        for uid in uidok[-400:]:
            typ, fej = imap.uid("fetch", uid, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT MESSAGE-ID)])")
            if not fej or not fej[0] or not isinstance(fej[0], tuple):
                continue
            fm = email.message_from_bytes(fej[0][1], policy=email.policy.default)
            felado = str(fm.get("From", "")).lower()
            targy = str(fm.get("Subject", "")).lower()
            mid = str(fm.get("Message-ID", "")) or uid.decode()
            azon = hashlib.sha1(mid.encode()).hexdigest()[:16]
            naplo["levelek"] += 1
            if azon in mar_feldolgozott:
                continue
            felado_domain = felado.split("@")[-1].strip("> ")
            portalos = any(felado_domain == d or felado_domain.endswith("." + d) for d in domainek)
            if not portalos and "ingatlanradar" not in targy:
                continue
            naplo["portal_levelek"] += 1
            typ, teljes = imap.uid("fetch", uid, "(BODY.PEEK[])")
            if not teljes or not isinstance(teljes[0], tuple):
                continue
            msg = email.message_from_bytes(teljes[0][1], policy=email.policy.default)
            try:
                hirdetesek.extend(level_feldolgozas(msg, domainek, feloldo))
            except Exception as e:  # egy hibás levél ne állítsa le a feldolgozást
                naplo.setdefault("hibak", []).append(f"Levél feldolgozási hiba: {e}")
            uj_id.append(azon)
        return hirdetesek, uj_id, naplo
    finally:
        try:
            imap.logout()
        except Exception:
            pass


def kovetolink_feloldo():
    """Követő (tracking) linkek feloldása: csak a „Location” fejlécet olvassuk,
    és megállunk, amint az egy ismert portálra mutat (azt már nem kérjük le)."""
    import requests
    cache = {}

    def felold(url):
        if url in cache:
            return cache[url]
        jelen = url
        try:
            for _ in range(4):
                r = requests.head(jelen, allow_redirects=False, timeout=10,
                                  headers={"User-Agent": "IngatlanRadar/1.0 (szemelyes e-mail feldolgozo)"})
                loc = r.headers.get("Location")
                if not loc:
                    break
                if loc.startswith("/"):
                    p = urlparse(jelen)
                    loc = f"{p.scheme}://{p.netloc}{loc}"
                jelen = loc
                if any(x in _domain(loc) for x in ("ingatlan", "jofogas", "otthon", "zenga", "dh.hu", "otpip", "oc.hu", "remax", "gdn")):
                    break
        except Exception:
            jelen = None
        cache[url] = jelen
        return jelen

    return felold
