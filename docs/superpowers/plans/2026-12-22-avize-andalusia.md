# Avizele între magazinele Andalusia în WinMentor — plan de implementare

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Un `deliveryNote` Andalusia, marcat pentru export, ajunge în WinMentor ca transfer `NTA_G` din gestiunea magazinului sursă în gestiunea magazinului destinație, iar un tip fără ramură în buclă nu se mai confirmă în Gesto.

**Architecture:** `addWorkOrderFromOperation` (`winmentor.py`) primește o ramură pe `type == "deliveryNote"` care reutilizează `transferExists`, tratarea erorii 203, prețurile și `importaTransfer`; `main.py` primește ramura `deliveryNote` și `is_exported_OK = False` pentru tipurile necunoscute. Gesto trimite deja `destination.simbolWinMentorDeliveryNote`, deci nu se schimbă nimic în Gesto.

**Tech Stack:** Python 3, Django (doar `settings`/templates), pytest; Mentor simulat prin `FakeDocImpServer` din `test_winmentor.py`.

**Spec:** `docs/superpowers/specs/2026-12-22-avize-andalusia-design.md`

## Global Constraints

- Lucrul se face în worktree-ul `C:\Work\WinMentorClient\gestoClient\Enterprise\gestoClient-GW-2705-avize`, ramura `GW-2705-avize-andalusia`, din `origin/master` (`13194ae`).
- Fișierele au CRLF: păstrează-l; după fiecare editare `git diff --stat` arată doar liniile schimbate, nu fișierul întreg.
- Panemar, retururile, rebuturile și `notaConstatareDiferente` rămân neschimbate (testele existente rămân verzi).
- Carnet `NTA_G`; `AVIZ_NRDOC_OFFSET = 2000000` (alegerea mea: avizele reale au documentNo 100038–1000011, deci `nrDoc` rămâne între retururi, sub 2.000.000, și rebuturi, de la 5.000.000, și încape pe 8 cifre cu simbolul magazinului).
- O eroare la un aviz întoarce `False`, nu aruncă excepție; avizul rămâne marcat în Gesto.
- Mesajele de log și comentariile în română, ca în restul fișierelor; comentariile spun CE și DE CE.
- Mesajele de commit: `feat: ... (GW-2705)`, terminate cu `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`.

## Review Focus

- Aviz fără `destination` în JSON: `False`, nu `KeyError` (Task 1).
- Destinație `"nil"` (firmă care nu e locație): `False`, fără mail „nu am găsit gestiunea” (Task 1).
- Sursă = destinație (același magazin): `False`, nu transfer către sine (Task 1).
- Aviz fără produse: `True`, nu se trimite nimic (Task 1).
- Tip necunoscut într-o rulare cu mai multe operații: nu se confirmă, dar celelalte operații din aceeași rulare tot pleacă (Task 2).

---

### Task 1: Ramura `deliveryNote` în `addWorkOrderFromOperation`

**Files:**
- Modify: `winmentor.py:24` (constanta), `winmentor.py:3425-3435` (nrDoc), `winmentor.py:3474-3495` (gestiuni), `winmentor.py:3559-3566` (carnet)
- Test: `test_winmentor.py`

**Interfaces:**
- Consumes: `FakeDocImpServer`, `andalusia(monkeypatch, server, transferuri_existente)`, `operatie(tip, documentNo, items, **campuri)`, `document(server)` din `test_winmentor.py`.
- Produces: `winmentor.AVIZ_NRDOC_OFFSET = 2000000`; `WinMentor.addWorkOrderFromOperation(gestoData)` acceptă `gestoData["type"] == "deliveryNote"` cu `gestoData["destination"]["simbolWinMentorDeliveryNote"]` și întoarce `bool` ca până acum.

- [ ] **Step 1: Pregătește fixture-ul.** În `andalusia(...)` din `test_winmentor.py` adaugă gestiunea `"IULIUS": "Iulius Mall"` în `wm.gestiuni`. Adaugă helperul `aviz(documentNo=1000011, destinatie="IULIUS", **campuri)` care întoarce `operatie(tip="deliveryNote", documentNo=documentNo, destination={"type": "company", "name": "Iulius Mall", "simbolWinMentorDeliveryNote": destinatie}, **campuri)`.

- [ ] **Step 2: Scrie testele care pică** în `test_winmentor.py`, toate pe `andalusia(...)` și `FakeDocImpServer`:
  - `test_avizul_pleaca_ca_transfer_NTA_G_din_magazinul_sursa_in_magazinul_destinatie`: `addWorkOrderFromOperation(aviz())` este `True`; `document(server)["SimbolCarnet"] == "NTA_G"`, `["GestDest"] == "IULIUS"`, `["Item_1"].startswith("EXT1;BUC;3;4.5;SHOP_CITY")`.
  - `test_avizul_are_numarul_deplasat_cu_2_milioane`: `document(server)["NrDoc"] == str(7 * 10000000 + 2000000 + 1000011)`.
  - `test_aviz_retur_si_rebut_cu_acelasi_numar_nu_se_ciocnesc`: trei operații cu `documentNo=101703` (aviz, retur, rebut); cele trei `NrDoc` sunt distincte.
  - `test_avizul_deja_in_mentor_nu_se_mai_trimite_si_e_dat_ca_exportat`: `transferuri_existente=[7 * 10000000 + 2000000 + 1000011]` → `True`, `server.documente == []`.
  - `test_avizul_respins_cu_203_e_dat_ca_exportat` (erori `("203;Documentul exista deja in baza de date",)` → `True`) și `test_avizul_respins_de_mentor_intoarce_False_fara_exceptie` (erori `("118;Cod articol inexistent",)` → `False`).
  - `test_aviz_spre_o_firma_care_nu_e_locatie_intoarce_False_fara_mail`: `destinatie="nil"` → `False`, `server.documente == []`, iar `winmentor.util.send_email` nu e chemat (înlocuiește-l în test cu un colector).
  - `test_aviz_fara_destinatie_in_JSON_intoarce_False`: `operatie(tip="deliveryNote")` fără cheia `destination` → `False`.
  - `test_aviz_spre_gestiune_negasita_in_mentor_intoarce_False`: `destinatie="NECUNOSCUT"` → `False`, nimic trimis.
  - `test_aviz_catre_acelasi_magazin_intoarce_False`: `destinatie="SHOP_CITY"` (sursa) → `False`, nimic trimis.
  - `test_avizul_fara_produse_nu_trimite_nimic`: `items=[]` → `True`, `server.documente == []`.
  - `test_aviz_cu_produs_fara_cod_in_mentor_intoarce_False`: `productsAreOK` → `False`.

- [ ] **Step 3: Rulează testele, confirmă că pică**

Run: `python -m pytest test_winmentor.py -v -k "aviz"`
Expected: FAIL (destinația `PER` și carnet `NTR_G`, fără deplasare proprie), iar cazurile `nil`/lipsă/aceeași gestiune pică cu `KeyError` sau trimit documentul.

- [ ] **Step 4: Implementează.** În `winmentor.py`:
  - lângă `SCRAP_NRDOC_OFFSET` adaugă `AVIZ_NRDOC_OFFSET = 2000000`, cu comentariul de mai sus (între retururi și rebuturi, sub 10.000.000);
  - în ramura non-Panemar a lui `nrDoc`, `elif gestoData["type"] == "deliveryNote": nrDoc += AVIZ_NRDOC_OFFSET`, alături de `scrap`;
  - la începutul funcției, după `len(items) == 0`, pentru `Andalusia` și `deliveryNote`: citește `destination.get("simbolWinMentorDeliveryNote")` cu `gestoData.get("destination", {})`; dacă lipsește sau e `"nil"` → log și `return False` **înainte** de orice `matchGestiune` (ca să nu plece mailul `missingInventory`);
  - după `matchGestiune` pentru sursă (`simbGest`): `wmGestiune = self.matchGestiune(<simbolul destinației>, tipGest, gestoData["id"])` pentru `deliveryNote`, `None` → `return False`; dacă `wmGestiune == simbGest` → log și `return False`;
  - `simbolCarnet = "NTA_G"` pentru `deliveryNote`: `deliveryNote` nu intră în `type in ["return", "scrap"]` de la `wmGestiune`/carnet; are ramura lui, iar `wmGestiune` se calculează ca mai sus.
  - Prețul: `deliveryNote` se adaugă la `type in ["return", "scrap"]` de la `cheie_pret`, deci `PretReferinta`, apoi `listPrice` când e gol (fixture-ul are `PretReferinta="4.5"`, testul cere `4.5`). Cantitatea rămâne `item["qty"]`.

- [ ] **Step 5: Rulează testele, confirmă că trec**

Run: `python -m pytest test_winmentor.py -v`
Expected: PASS, inclusiv toate testele de rebut existente.

- [ ] **Step 6: Commit**

```bash
git add winmentor.py test_winmentor.py
git commit -m "feat: avizul intre magazinele Andalusia pleaca in WinMentor ca transfer NTA_G (GW-2705)"
```

---

### Task 2: Ramura `deliveryNote` și tipurile necunoscute în bucla din `main.py`

**Files:**
- Modify: `main.py:1414-1449` (`getGestoDocumentsMarkedForWinMentorExport`)
- Test: `test_main.py`

**Interfaces:**
- Consumes: `WinMentor.addWorkOrderFromOperation(gestoData) -> bool` din Task 1; `andalusia`, `operatie`, `aviz`, `FakeDocImpServer` din `test_winmentor.py` (importate în `test_main.py`).
- Produces: bucla întoarce în continuare `False` când a găsit operații; `PUT /operations/<id>/exportedWinMentor/` pleacă doar pentru operațiile trimise cu succes sau fără ramură intenționată.

- [ ] **Step 1: Pregătește fixture-ul `gesto`.** În `Handler` din `test_main.py` adaugă `do_PUT` care înregistrează calea în `comportament.puturi` (listă nouă, inițial `[]`) și răspunde `200` cu corp gol JSON.

- [ ] **Step 2: Scrie testele care pică.** Fiecare pune în `gesto.body` un răspuns cu operațiile (`range.totalRecords`, `data`), setează `main.tokens`, `main.logger` și `main.winmentor` (un `WinMentor` real din `andalusia(monkeypatch, server)`), apoi cheamă `main.getGestoDocumentsMarkedForWinMentorExport(gesto.url, "Andalusia")`:
  - `test_avizul_trimis_in_Mentor_e_confirmat_in_Gesto`: un `aviz()` cu `id=11` → `gesto.puturi == ["/operations/11/exportedWinMentor/"]` și `server.documente` are un document.
  - `test_avizul_respins_de_Mentor_nu_e_confirmat_in_Gesto`: `FakeDocImpServer(erori=("118;Cod articol inexistent",))` → `gesto.puturi == []`.
  - `test_tipul_necunoscut_nu_e_confirmat_si_nu_opreste_restul_rularii`: două operații în aceeași rulare, prima de tip `"ceva_nou"` (`id=21`), a doua `aviz()` (`id=22`) → `gesto.puturi == ["/operations/22/exportedWinMentor/"]`, iar `caplog` conține mesajul pentru tipul `ceva_nou`.

- [ ] **Step 3: Rulează testele, confirmă că pică**

Run: `python -m pytest test_main.py -v -k "aviz or necunoscut"`
Expected: FAIL (avizul se confirmă fără trimitere; tipul necunoscut se confirmă).

- [ ] **Step 4: Implementează.** În bucla din `main.py` adaugă ramura `elif op["type"] == "deliveryNote": is_exported_OK = winmentor.addWorkOrderFromOperation(op)` lângă cea de `return`/`notaConstatareDiferente`, apoi un `else:` final care loghează cu `logger.warning` tipul și id-ul operației și pune `is_exported_OK = False`. Ramura `supplyOrder` rămâne cum e (confirmă intenționat).

- [ ] **Step 5: Rulează toată suita, confirmă că trece**

Run: `python -m pytest -v`
Expected: PASS, fără avertismente noi în ieșire.

- [ ] **Step 6: Commit**

```bash
git add main.py test_main.py
git commit -m "feat: avizul marcat se trimite in WinMentor, tipul necunoscut nu se mai confirma (GW-2705)"
```

---

## După merge (în afara PR-ului)

1. La client (`C:\Users\Vectron\gestoClientWME`): citește `[deliveryNote] sources/destinations` din `config_local.ini` și confirmă că transferurile dintre magazine nu trec prin `importAvize`, altfel avizul trimis revine în Gesto ca recepție.
2. Confirmă că `NTA_G` există în Mentorul Andalusia.
3. Instalare, un singur aviz din butonul operației. Log: `SUCCESS: Adaugare transfer` și `PUT /operations/<id>/exportedWinMentor/` 200; în Mentor: transferul cu gestiunea destinație corectă; după importul orar de avize, nicio recepție nouă în Gesto.
4. Apoi, în Gesto (PR separat pe ambele ramuri): `deliveryNote` în `web/views.py` și `reports/views/operation_actions/flags.py`, excepția din `set_operation_to_export_to_erp`, `deliveryNote` în `settings.send` (id 16).
