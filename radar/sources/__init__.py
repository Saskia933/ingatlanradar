"""Hirdetési források nyilvántartása.

Új forrás hozzáadása: új modul ebben a mappában, amely `gyujt(...)` függvénnyel
nyers hirdetéseket ad vissza (lásd email_alerts.py), majd felvétel a
FORRAS_KATALOGUS-ba és a pipeline.py-ba.
"""

# Minden forráshoz rögzítjük, milyen módon figyelhető. Közvetlen, automatizált
# letöltést csak hivatalos API vagy kifejezett engedély esetén végzünk.
FORRAS_KATALOGUS = [
    {"id": "email", "nev": "Portálok e-mail-értesítői (Gmail-fiók)", "web": "https://mail.google.com",
     "mod": "Az ön Gmail-fiókjába érkező, portálokon elmentett keresésekről szóló értesítő levelek automatikus feldolgozása (IMAP).",
     "integralt": True},
    {"id": "kezi", "nev": "Kézi hozzáadás (felületen vagy „IngatlanRadar” tárgyú e-mailben)", "web": "",
     "mod": "Ön által bemásolt hirdetés-link és -szöveg teljes elemzése.", "integralt": True},
]

PORTALOK = [
    ("ingatlan.com", "ingatlan.com", "https://ingatlan.com",
     "Az Általános szolgáltatási feltételek tiltják a tartalom üzleti célú felhasználását és engedély nélküli másolását; nyilvános API nincs. Figyelés: mentett keresés + e-mail-értesítő."),
    ("jofogas.hu", "Jófogás", "https://ingatlan.jofogas.hu",
     "Nyilvános API nincs; automatizált lekérés nem ellenőrzötten engedélyezett. Figyelés: mentett keresés + e-mail-értesítő."),
    ("otthonterkep.hu", "OtthonTérkép", "https://otthonterkep.hu",
     "Nyilvános API nincs. Ha a portál kínál e-mail-értesítőt mentett kereséshez, azt dolgozzuk fel."),
    ("zenga.hu", "Zenga", "https://zenga.hu",
     "Nyilvános API nincs. Ha a portál kínál e-mail-értesítőt, azt dolgozzuk fel."),
    ("ingatlanbazar.hu", "Ingatlanbazár", "https://ingatlanbazar.hu",
     "Nyilvános API nincs. Ha a portál kínál e-mail-értesítőt, azt dolgozzuk fel."),
    ("dh.hu", "Duna House", "https://dh.hu",
     "Irodahálózati oldal, nyilvános API nincs. E-mail-értesítő vagy kézi hozzáadás."),
    ("otpip.hu", "OTP Ingatlanpont", "https://www.otpip.hu",
     "Irodahálózati oldal, nyilvános API nincs. E-mail-értesítő vagy kézi hozzáadás."),
    ("oc.hu", "Otthon Centrum", "https://oc.hu",
     "Irodahálózati oldal, nyilvános API nincs. E-mail-értesítő vagy kézi hozzáadás."),
    ("gdn-ingatlan.hu", "GDN Ingatlanhálózat", "https://www.gdn-ingatlan.hu",
     "Irodahálózati oldal, nyilvános API nincs. E-mail-értesítő vagy kézi hozzáadás."),
    ("remax.hu", "RE/MAX Magyarország", "https://www.remax.hu",
     "Irodahálózati oldal, nyilvános API nincs. E-mail-értesítő vagy kézi hozzáadás."),
]


def portal_nev(domain):
    for d, nev, _web, _ok in PORTALOK:
        if domain == d or domain.endswith("." + d):
            return nev
    return domain
