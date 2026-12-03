# Tesztelési eredmények

Futtatva: 2026-12-02, Python 3.13, `python -m pytest -v`

```
tests/test_kovetelmenyek.py::test_29m_nem_hitelezheto_teglahaz_megfelelo PASSED [  2%]
tests/test_kovetelmenyek.py::test_35m_nem_hitelezheto_kizart PASSED      [  4%]
tests/test_kovetelmenyek.py::test_45m_hitelezheto_megfelelo PASSED       [  6%]
tests/test_kovetelmenyek.py::test_55m_ismeretlen_hitel_ellenorizendo PASSED [  8%]
tests/test_kovetelmenyek.py::test_60m_alkulehetoseg PASSED               [ 10%]
tests/test_kovetelmenyek.py::test_66m_alku_hatar_felett_kizart PASSED    [ 12%]
tests/test_kovetelmenyek.py::test_keszpenzes_pelda_42_es_28 PASSED       [ 14%]
tests/test_kovetelmenyek.py::test_85m2_kizart PASSED                     [ 16%]
tests/test_kovetelmenyek.py::test_95m2_megfelelo PASSED                  [ 18%]
tests/test_kovetelmenyek.py::test_garazs_levonas PASSED                  [ 20%]
tests/test_kovetelmenyek.py::test_kulon_garazs_nem_vonodik_le PASSED     [ 22%]
tests/test_kovetelmenyek.py::test_450_telek_kizart PASSED                [ 24%]
tests/test_kovetelmenyek.py::test_600_telek_megfelelo PASSED             [ 26%]
tests/test_kovetelmenyek.py::test_negyszogol_atvaltas PASSED             [ 28%]
tests/test_kovetelmenyek.py::test_vegyes_falazat_kizart PASSED           [ 30%]
tests/test_kovetelmenyek.py::test_tegla_es_valyog_ellentmondas PASSED    [ 32%]
tests/test_kovetelmenyek.py::test_ismeretlen_falazat_ellenorizendo PASSED [ 34%]
tests/test_kovetelmenyek.py::test_tegla_kerites_nem_falazat PASSED       [ 36%]
tests/test_kovetelmenyek.py::test_osztatlan_kozos_kizart PASSED          [ 38%]
tests/test_kovetelmenyek.py::test_haszonelvezet_kizart PASSED            [ 40%]
tests/test_kovetelmenyek.py::test_haszonelvezettol_mentes_rendben PASSED [ 42%]
tests/test_kovetelmenyek.py::test_ismeretlen_tulajdoni_helyzet_ellenorizendo PASSED [ 44%]
tests/test_kovetelmenyek.py::test_hasznalati_megosztas_telek PASSED      [ 46%]
tests/test_kovetelmenyek.py::test_ket_tulajdonos_teljes_ingatlan_rendben PASSED [ 48%]
tests/test_kovetelmenyek.py::test_csak_tulajdoni_hanyad_kizart PASSED    [ 51%]
tests/test_kovetelmenyek.py::test_jelzalog_torolheto PASSED              [ 53%]
tests/test_kovetelmenyek.py::test_34_km_cim_alapjan_megfelelo PASSED     [ 55%]
tests/test_kovetelmenyek.py::test_36_km_kizart PASSED                    [ 57%]
tests/test_kovetelmenyek.py::test_telepulesszintu_hatar_kozelben_ellenorizendo PASSED [ 59%]
tests/test_kovetelmenyek.py::test_telepulesszintu_biztosan_belul PASSED  [ 61%]
tests/test_kovetelmenyek.py::test_kizart_telepulesek[Ercsi] PASSED       [ 63%]
tests/test_kovetelmenyek.py::test_kizart_telepulesek[Pom\xe1z] PASSED    [ 65%]
tests/test_kovetelmenyek.py::test_kizart_telepulesek[Monor] PASSED       [ 67%]
tests/test_kovetelmenyek.py::test_kizart_telepules_szerkesztheto PASSED  [ 69%]
tests/test_kovetelmenyek.py::test_tobb_oldalon_azonos_ingatlan_osszevonva PASSED [ 71%]
tests/test_kovetelmenyek.py::test_bizonytalan_egyezes_nem_vonodik_ossze PASSED [ 73%]
tests/test_kovetelmenyek.py::test_kezi_szetvalasztas_es_osszevonas PASSED [ 75%]
tests/test_kovetelmenyek.py::test_arcsokkenes_es_ertesites_egyszer PASSED [ 77%]
tests/test_kovetelmenyek.py::test_keretbe_kerult PASSED                  [ 79%]
tests/test_kovetelmenyek.py::test_ujrahirdetes_es_visszateres PASSED     [ 81%]
tests/test_kovetelmenyek.py::test_sikertelen_forraslekeres_nem_torol PASSED [ 83%]
tests/test_kovetelmenyek.py::test_sikertelen_email_kuldes_ujraprobalas PASSED [ 85%]
tests/test_kovetelmenyek.py::test_ertesito_level_feldolgozasa PASSED     [ 87%]
tests/test_kovetelmenyek.py::test_ertesitobol_szarmazo_adat_ellenorizendo_nem_kitalalt PASSED [ 89%]
tests/test_kovetelmenyek.py::test_sajat_kuldes_ingatlanradar_targgyal PASSED [ 91%]
tests/test_kovetelmenyek.py::test_titkositas_oda_vissza_es_rossz_jelszo PASSED [ 93%]
tests/test_kovetelmenyek.py::test_utemezes_napi_ketszer PASSED           [ 95%]
tests/test_kovetelmenyek.py::test_beallitasok_mentese_ervenyesul PASSED  [ 97%]
tests/test_kovetelmenyek.py::test_pontozas_magyarazat PASSED             [100%]
============================== 49 passed in 0.40s ==============================
```

Böngészős felületteszt (tests/ui_proba.py, Chrome, asztali 1280 px és telefon 390 px): belépés + visszafejtés, áttekintés, lista, adatlap, kedvenc mentése (titkosítva visszaírva és Pythonnal visszafejtve), beállítás mentése (min. lakóterület 95), „Keresés indítása most” → GitHub-indítókérés, minden menüpont – JavaScript-hiba nélkül.

Végponttól végpontig próba (python -m radar.main): titkosított beállítás beolvasása, kézi hirdetés elemzése, hiányzó Gmail-hozzáférés és elérhetetlen útvonaltervező esetén a futás nem áll le, a hibát naplózza; rossz jelszónál érthető hibaüzenettel leáll.

Nem tesztelhető itt (élő szolgáltatás kell): Gmail IMAP/SMTP, OpenStreetMap-helymeghatározás és útvonaltervezés, GitHub Actions ütemezés. Ezeket a 9. lépés (Kipróbálás) ellenőrzi az első futáskor.
