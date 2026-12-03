# IngatlanRadar – telepítési és használati útmutató

Az IngatlanRadar naponta kétszer (08:00 és 18:00, budapesti idő) automatikusan átnézi a hozzá beérkező ingatlanhirdetéseket, elemzi őket, és e-mailt küld, ha a feltételeinek megfelelő családi házat talál. A számítógépének ehhez nem kell bekapcsolva lennie, és havi költsége 0 Ft.

**Mire lesz szüksége:** egy ingyenes GitHub-fiókra, egy Gmail-fiókra és nagyjából 30–40 percre. Programozni nem kell.

---

## Hogyan működik? (röviden, szakszavak nélkül)

- **GitHub:** ingyenes szolgáltatás, ahol a program „lakik”. Naponta kétszer magától elindítja a keresést (ezt hívják *GitHub Actions*-nek), és itt van a weboldal is, amin a találatokat nézi (*GitHub Pages*).
- **Titkosítás:** a tároló (*repository*, magyarul kb. „projektmappa”) nyilvános, mert csak így ingyenes a weboldal. **Minden adata titkosítva kerül bele** a jelszavával; jelszó nélkül senki sem tudja elolvasni.
- **Honnan jönnek a hirdetések?** Az ingatlanportálok (ingatlan.com, Jófogás stb.) tiltják vagy nem engedélyezik, hogy egy program közvetlenül letöltse a hirdetéseiket. Ezért az IngatlanRadar a portálok **saját e-mail-értesítőit** olvassa ki a Gmail-fiókjából, illetve feldolgozza azokat a hirdetéseket, amelyeket ön kézzel bemásol.

---

## 1. GitHub-fiók létrehozása

1. Nyissa meg: **https://github.com/signup**
2. Adja meg az e-mail-címét, válasszon jelszót és felhasználónevet (pl. `kovacsjanos`). A felhasználónevet jegyezze fel.
3. Erősítse meg az e-mail-címét a kapott levélben.
4. **Ellenőrzés:** a https://github.com oldalon jobb felül megjelenik a profilképe.

## 2. Tároló létrehozása

1. Nyissa meg: **https://github.com/new**
2. **Repository name:** `ingatlanradar`
3. Válassza a **Public** lehetőséget. (Az adatai titkosítva lesznek.)
4. Pipálja be: **Add a README file**.
5. Kattintson a **Create repository** gombra.
6. **Ellenőrzés:** megnyílik a tároló oldala, címe `github.com/FELHASZNÁLÓNÉV/ingatlanradar`.

## 3. A program fájljainak feltöltése

1. Csomagolja ki a kapott `IngatlanRadar.zip` fájlt (jobb kattintás → *Összes kibontása*). Lesz egy `ingatlanradar` mappa.
2. A tároló oldalán kattintson: **Add file** → **Upload files**.
3. Nyissa meg a kibontott `ingatlanradar` mappát, jelölje ki **a benne lévő összes fájlt és mappát** (Ctrl+A, Macen Cmd+A), és húzza be a böngészőablakba.
4. Várja meg, amíg minden betöltődik, majd lent kattintson a **Commit changes** gombra.
5. **Ellenőrzés:** a tároló főoldalán látszik az `index.html`, a `radar`, `data`, `telepites` és `tests` mappa.

## 4. A weboldal bekapcsolása

1. A tárolóban kattintson felül a **Settings** (Beállítások) fülre, majd balra a **Pages** menüpontra.
2. A **Source** alatt válassza: **Deploy from a branch**.
3. A **Branch** alatt válassza: **main** és **/ (root)**, majd **Save**.
4. Várjon 1–3 percet, és frissítse az oldalt. Felül megjelenik: *Your site is live at* `https://FELHASZNÁLÓNÉV.github.io/ingatlanradar/`
5. **Ezt a címet mentse el a böngésző könyvjelzői közé** – ez lesz az alkalmazása.

## 5. Gmail-alkalmazásjelszó készítése

Az alkalmazásjelszó egy külön, 16 betűs jelszó, amellyel a program olvashatja a leveleit és küldhet értesítést – a rendes Gmail-jelszavát nem kell megadnia.

1. Nyissa meg: **https://myaccount.google.com/security**
2. Kapcsolja be a **Kétlépcsős azonosítást** (ha még nincs bekapcsolva), és kövesse a lépéseket.
3. Nyissa meg: **https://myaccount.google.com/apppasswords**
4. Az alkalmazás neve legyen: `IngatlanRadar`, majd **Létrehozás**.
5. Megjelenik egy 16 betűs kód (pl. `abcd efgh ijkl mnop`). **Másolja ki** és tegye félre – csak most látható.

Tipp: ha nem szeretné, hogy a program a fő postafiókját olvassa, hozzon létre egy külön Gmail-címet csak erre a célra, és a portálok értesítőit erre kérje.

## 6. GitHub-hozzáférési kulcs (token) készítése

Ezzel a kulccsal tud a weboldal menteni (kedvencek, beállítások) és keresést indítani.

1. Nyissa meg: **https://github.com/settings/personal-access-tokens/new**
2. **Token name:** `IngatlanRadar`
3. **Expiration:** válasszon hosszú időt (pl. *Custom* → egy év múlva). Lejárat után újat kell készíteni.
4. **Repository access:** *Only select repositories* → válassza ki az `ingatlanradar` tárolót.
5. **Permissions** → **Repository permissions** alatt állítsa be:
   - **Actions:** Read and write
   - **Contents:** Read and write
   - **Workflows:** Read and write
6. Lent kattintson a **Generate token** gombra, és **másolja ki** a `github_pat_…` kezdetű kulcsot.

## 7. Első belépés és beállítás

1. Nyissa meg a 4. lépésben kapott címet (`https://FELHASZNÁLÓNÉV.github.io/ingatlanradar/`).
2. **Jelszó:** találjon ki egy legalább 10 karakteres jelszót. **Írja fel biztonságos helyre** – ezzel titkosítjuk az adatait, és elvesztése esetén nem állíthatók vissza.
3. **GitHub-hozzáférési kulcs:** illessze be a 6. lépésben kapott kulcsot.
4. A tároló neve magától kitöltődik. Pipálja be az *Emlékezzen rám* négyzetet, ha ez a saját gépe.
5. Kattintson a **Megnyitás** gombra. Megjelenik az *Első beállítás*: írja be újra a jelszót és az értesítési e-mail-címet, majd **Beállítás indítása**.
6. **Ellenőrzés:** a program a Súgó oldalra visz, és kiírja: „Kész!”

## 8. A három titok megadása a GitHubon

1. Nyissa meg: `https://github.com/FELHASZNÁLÓNÉV/ingatlanradar/settings/secrets/actions/new` (a Súgó oldalon kattintható link van rá).
2. Hozza létre egyenként az alábbi hármat (**Name** = név, **Secret** = érték, majd **Add secret**):

| Name | Secret (érték) |
|---|---|
| `RADAR_JELSZO` | pontosan az a jelszó, amellyel a weboldalra belép |
| `GMAIL_CIM` | a Gmail-címe |
| `GMAIL_ALKALMAZAS_JELSZO` | az 5. lépésben kapott 16 betűs kód |

3. **Ellenőrzés:** a *Repository secrets* listában mindhárom név szerepel.

## 9. Kipróbálás

1. Az alkalmazásban: **Beállítások** → **Tesztértesítés küldése**. 1–2 perc múlva levelet kap „[TESZT] IngatlanRadar…” tárggyal.
2. **Áttekintés** → **Keresés indítása most**. 1–4 perc múlva az *Állapot* „Kész, sikeres” lesz.
3. **Források** oldal: a „Portálok e-mail-értesítői” sor állapota **Aktív**.

Ha valami hibás, a **Források → Keresési napló** és az Áttekintés „Figyelmeztetések” része megírja, mi a gond.

## 10. A portálok értesítőinek beállítása (a hirdetések forrása)

Ezt portálonként egyszer kell megcsinálni.

1. Regisztráljon a portálon **ugyanazzal a Gmail-címmel**, amelyet a `GMAIL_CIM` titokban megadott (vagy a portál értesítőit ide kérje).
2. Állítson be egy keresést, például: *Eladó ház*, Budapest XI., XXII. kerület + Pest megye környező települései, ár legfeljebb 65 millió Ft, alapterület legalább 90 m², telek legalább 500 m².
3. Mentse el a keresést, és kapcsolja be az **e-mail-értesítést** (legalább napi gyakorisággal).
4. Ismételje meg a többi portálon (Jófogás, OtthonTérkép, Zenga stb.), ha kínálnak ilyet.

Tippek:
- Ne állítson be olyan Gmail-szűrőt, amely ezeket a leveleket törli. (Archiválni szabad.)
- Több kisebb, területenként mentett keresés pontosabb, mint egy nagy.
- Az értesítő csak rövid kivonatot ad (ár, méret, település), ezért az ilyen találatok általában **Ellenőrizendő** kategóriába kerülnek. Ez szándékos: a program nem talál ki hiányzó adatot. Ha egy ház érdekli, az adatlapon a **Teljes szöveg hozzáadása** gombbal másolja be a hirdetés leírását, és a rendszer teljes elemzést készít.

---

## Használat

| Menüpont | Mire való |
|---|---|
| Áttekintés | Számok, keresés állapota, kiemelt ajánlatok, „Keresés indítása most” |
| Ingatlanok | Kártyák szűrőkkel (ár, méret, település, távolság, hitelezhetőség stb.), CSV-export |
| Térkép | A találatok a Campona körül; színek: zöld = megfelelő, sárga = ellenőrizendő, kék = alku. Szaggatott keret = becsült hely |
| Kedvencek | Kedvencek és összehasonlító táblázat |
| Hozzáadás | Bármely hirdetés kézi beküldése teljes elemzésre |
| Kizárt | A kizárt ingatlanok és a kizárás oka |
| Források | A források valós állapota, keresési és értesítési napló |
| Beállítások | Minden feltétel, időpontok, e-mail, pontozási súlyok, mentés/visszaállítás |
| Súgó | Ez az útmutató röviden |

Kézi beküldés e-mailben: küldjön a figyelt Gmail-címre levelet **„IngatlanRadar”** tárggyal, benne a hirdetés linkjével és szövegével.

---

## Mit ellenőriz a program?

Kötelező feltételek (bármelyik bizonyítottan nem teljesül → *Kizárt*; bizonytalan → *Ellenőrizendő*): önálló családi ház; legfeljebb 35 km közúton a Camponától; nem Ercsi, Pomáz vagy Monor; téglafalazat; legalább 90 m² tényleges lakóterület (a garázs, pince stb. levonásával); legalább 500 m² önálló telek; 1/1 tulajdon, tehermentesség, haszonélvezet és osztatlan közös tulajdon kizárása; ár legfeljebb 56 millió Ft (56–65 millió: *Alkulehetőség*); 30 millió Ft felett banki hitelezhetőség.

A nem kizárt ingatlanok 0–100 pontot kapnak (ár-érték 25, elhelyezkedés 20, házméret 15, telek 15, műszaki állapot 15, adatminőség 10), indoklással.

**Fontos:** az elemzés a hirdetés szövegén alapuló automatikus becslés. A hitelezhetőséget a bank, a jogi helyzetet a tulajdoni lap és ügyvéd, a műszaki állapotot szakember igazolhatja.

---

## Ismert korlátozások

- A portálokról közvetlenül nem töltünk le hirdetést (az ingatlan.com feltételei tiltják az üzleti célú felhasználást; a többi portálnak nincs nyilvános programozói hozzáférése). A figyelés a saját e-mail-értesítőiken és a kézi beküldésen alapul.
- Hogy egy hirdetés eltűnt-e, a program magától nem tudja ellenőrizni; ezt ön jelölheti a „Már nem elérhető” gombbal. A visszatérést és az újrahirdetést viszont felismeri.
- A GitHub ütemezett futásai 5–30 percet késhetnek. 60 napnyi teljes tétlenség után a GitHub felfüggesztheti az ütemezést; mivel a program minden futáskor ment, ez normál használatnál nem fordul elő. Ha mégis, az *Actions* fülön egy gombbal újra engedélyezhető.
- A közúti távolságot az ingyenes OpenStreetMap-alapú útvonaltervező (OSRM) számolja, a lehetséges útvonalak közül a legrövidebbet véve. Ha csak a település ismert, a távolság becsült: ilyenkor 6 km biztonsági ráhagyással döntünk, és bizonytalan esetben *Ellenőrizendő* lesz.
- A fényképek automatikus elemzése nincs bekapcsolva (nincs ingyenes, jogtiszta megoldás). A képeket nem töltjük le és nem tároljuk; ha az értesítőben van képlink, azt az eredeti helyéről mutatjuk.
- A Gmail napi küldési korlátja kb. 500 levél – ez bőven elég, mert futásonként legfeljebb egy összesítő levél megy ki.
- Az alkulehetőség csak becslés; nem jelenti, hogy az eladó biztosan elfogadna alacsonyabb ajánlatot.

## Biztonság

- Adatai (találatok, beállítások, kedvencek, megjegyzések, e-mail-cím) AES-256 titkosítással vannak tárolva; a kulcs a jelszavából készül, és csak az ön böngészőjében, illetve a GitHub titkos tárolójában létezik.
- Jelszó, Gmail-kód és GitHub-kulcs nincs a programkódban, és a naplóba sem kerül.
- Minden mentés verziózva van a tárolóban; a Beállítások oldalon titkosított biztonsági mentést is letölthet.

## Jelszócsere, kulcscsere

- **GitHub-kulcs lejárt:** készítsen újat (6. lépés), lépjen ki az alkalmazásból, és lépjen be az új kulccsal.
- **Gmail-alkalmazásjelszó változott:** a GitHubon írja felül a `GMAIL_ALKALMAZAS_JELSZO` titkot.

## Későbbi fejlesztési lehetőségek

- Ha egy portál hivatalos programozói hozzáférést (API-t) vagy írásos engedélyt ad, új forrásként beköthető (`radar/sources/` mappa).
- Fényképelemzés, ha elérhetővé válik ingyenes, jogtiszta képfelismerő.
- Tulajdonilap-adatok kézi rögzítése az adatlapon.
