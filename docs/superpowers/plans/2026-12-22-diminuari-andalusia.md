# Rebuturile și retururile Andalusia ca diminuare de stoc — plan de implementare

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** La Andalusia, rebutul și returul pleacă în WinMentor ca diminuare de stoc `DS_G` din gestiunea magazinului, nu ca transfer `NTR_G` în `PER`.

**Architecture:**
- `addNotaDiminuareStoc` primește o ramură Andalusia lângă Panemar și refolosește `importaReglareInventar`.
- `addWorkOrderFromOperation` trimite returul Andalusia spre ea.
- Numărul documentului Andalusia se calculează într-o singură funcție, folosită de transferuri și de diminuări.

**Tech Stack:** Python, pytest, WinMentor `DocImpServer` simulat în `test_winmentor.py`.

**Spec:** `docs/superpowers/specs/2026-12-22-diminuari-andalusia-design.md`

## Global Constraints

- **Fișierele** `.py` au CRLF. Editările păstrează CRLF.
- **Mentor simulat:** testele rulează cu `FakeDocImpServer`, fără Mentor real.
- **Nu se schimbă:** Panemar, `notaConstatareDiferente`, `deliveryNote`, `reception` și `main.py`.
- **Carnetul** e `DS_G`, cu `operat = "D"`.
- **Deplasarea rebutului** e `SCRAP_NRDOC_OFFSET` (5000000).
- **Eroarea Mentor `203;`** înseamnă trimitere reușită (`True`).

## Review Focus

- **Gestiunea magazinului:** retur cu `simbolWinMentorDeliveryNote` necunoscut întoarce `False`, fără document trimis. E acoperit la rebut, iar drumul e același.
- **Lista de erori goală:** `getListaErori()` goală după o respingere. Codul existent face `errors[0]` la fel ca `importaTransfer`, deci riscul e preexistent și nu se schimbă.
- **Panemar:** rebutul Panemar trece prin același final. Singura schimbare e că 203 devine `True`. Nu există test Panemar pentru asta (`getTipGest` cere date Panemar).

---

### Task 1: Rebutul Andalusia ca diminuare `DS_G`

**Files:**
- Modify: `winmentor.py`:
  - `addNotaDiminuareStoc` (~3209);
  - `addWorkOrderFromOperation`, la calculul `nrDoc` (~3434–3444).
- Test: `test_winmentor.py`:
  - `FakeDocImpServer`;
  - `operatie()`;
  - cele 11 teste de rebut (liniile 82–181).

**Interfaces:**
- Produces:
  - `WinMentor.nrDocMagazin(gestoData: dict) -> int`: `int(simbolWinMentorReception) * 10000000 + documentNo`, plus `SCRAP_NRDOC_OFFSET` la `scrap` și `AVIZ_NRDOC_OFFSET` la `deliveryNote`;
  - `FakeDocImpServer.reglari`: lista argumentelor primite de `ImportaReglareInventar` (`0` = diminuare).

- [ ] **Step 1: Pregătește Mentorul simulat și operația**

Pune în `FakeDocImpServer`:
- `self.reglari = []`;
- `ReglareInventarValida(self, tip)` → `0 if self.erori else 1`;
- `ImportaReglareInventar(self, tip)` → adaugă `tip` în `self.reglari` și întoarce `1`.

În `operatie()` adaugă `"category": "nil"` și `"details": "nil"`, cum le trimite Gesto.

- [ ] **Step 2: Înlocuiește cele 11 teste de rebut cu testele pe diminuare**

```python
NR_REBUT = 7 * 10000000 + 5000000 + 1000005

def test_rebutul_andalusia_pleaca_ca_diminuare_DS_G_din_gestiunea_magazinului(monkeypatch):
    server = FakeDocImpServer(); wm = andalusia(monkeypatch, server)
    assert wm.addNotaDiminuareStoc(operatie()) is True
    doc = document(server)
    assert doc["Tipdocument"] == "DIMINUARE DE STOC"
    assert doc["SimbolCarnet"] == "DS_G"
    assert doc["Operat"] == "D"
    assert doc["Item_1"] == "EXT1;BUC;3;SHOP_CITY;4.5;4.5"
    assert server.reglari == [0]

def test_rebutul_are_numarul_deplasat_cu_5_milioane(monkeypatch):            # NrDoc == str(NR_REBUT)
def test_rebutul_respins_cu_203_documentul_exista_deja_e_dat_ca_exportat(monkeypatch):  # erori=("203;Documentul exista deja in baza de date",) -> True
def test_rebutul_respins_de_mentor_intoarce_False_fara_exceptie(monkeypatch):  # erori=("118;Cod articol inexistent",) -> False
def test_rebut_cu_produs_fara_cod_in_mentor_intoarce_False(monkeypatch):     # item winMentorCode "NEEXISTENT", fara monkeypatch pe productsAreOK -> False, documente == []
def test_rebut_pe_magazin_fara_gestiune_in_mentor_intoarce_False(monkeypatch):  # simbolWinMentorDeliveryNote="NECUNOSCUT" -> False, documente == []
def test_rebutul_fara_produse_nu_trimite_nimic(monkeypatch):                 # items=[] -> True, documente == []
def test_pretul_de_lista_din_gesto_tine_locul_pretului_de_referinta_lipsa(monkeypatch):  # P2 -> Item_1 startswith "EXT2;KG;1;SHOP_CITY;8.000000"
def test_cantitatea_rebutului_se_trimite_pozitiva(monkeypatch):              # qty -3 -> Item_1 startswith "EXT1;BUC;3;"
def test_observatiile_rebutului_spun_tipul_detaliile_si_magazinul(monkeypatch):  # details="Expirat" -> Observatii == "Rebut, Expirat, Shop City"
```

Testul „deja în Mentor” (`transferExists`) se scoate fără înlocuitor dedicat: diminuările nu se pot căuta, iar cazul e acoperit de testul cu 203. Testul rebut + retur se mută în Task 2.

- [ ] **Step 3: Rulează testele și verifică eșecul**

Run: `pytest test_winmentor.py -k rebut -q`
Expected: FAIL. Rebutul pleacă încă drept transfer `NTR_G`, deci nu are `Tipdocument=DIMINUARE DE STOC` și `server.reglari == []`.

- [ ] **Step 4: Implementează**

- `nrDocMagazin` și folosirea ei în `addWorkOrderFromOperation`, pe ramura non-Panemar.
- În `addNotaDiminuareStoc`:
  - scoate trimiterea Andalusia spre `addWorkOrderFromOperation`;
  - adaugă `elif self.companyName == "Andalusia":`, cu `branch_code = gestoData["simbolWinMentorDeliveryNote"]` și `simbGest` = gestiunea găsită;
  - articolele iau `CodExternIntern`, `abs(qty)` și `PretReferinta` (cu `listPrice` dacă e `""`);
  - observațiile: `"Rebut"` sau `"Retur"`, `details` și `self.gestiuni[wmGestiune]`, fără valorile `None`, `""` și `"nil"`;
  - `nrDoc = self.nrDocMagazin(gestoData)`;
  - finalul: la eroare, `errors = self.getListaErori()`, logat; `"203;" in errors[0]` → `True`, altfel `False`.

- [ ] **Step 5: Rulează testele**

Run: `pytest -q`
Expected: toate trec.

- [ ] **Step 6: Commit**

```bash
git add winmentor.py test_winmentor.py docs/superpowers
git commit -m "feat: rebutul Andalusia pleaca in WinMentor ca diminuare de stoc DS_G (GW-2706)"
```

### Task 2: Returul Andalusia ca diminuare și scoaterea ramurilor moarte

**Files:**
- Modify: `winmentor.py`, în `addWorkOrderFromOperation`:
  - începutul funcției;
  - `PER` (~3498);
  - prețul (~3543);
  - cantitatea (~3570).
- Test: `test_winmentor.py`

**Interfaces:**
- Consumes: `nrDocMagazin`, `FakeDocImpServer.reglari` din Task 1.

- [ ] **Step 1: Scrie testele**

```python
def test_returul_andalusia_pleaca_ca_diminuare_DS_G_din_gestiunea_magazinului(monkeypatch):
    server = FakeDocImpServer(); wm = andalusia(monkeypatch, server)
    assert wm.addWorkOrderFromOperation(operatie(tip="return")) is True
    doc = document(server)
    assert doc["SimbolCarnet"] == "DS_G"
    assert doc["NrDoc"] == str(7 * 10000000 + 1000005)
    assert doc["Item_1"] == "EXT1;BUC;3;SHOP_CITY;4.5;4.5"
    assert doc["Observatii"] == "Retur, Shop City"
    assert server.reglari == [0]

def test_rebut_si_retur_cu_acelasi_numar_nu_se_ciocnesc(monkeypatch):
    # retur prin addWorkOrderFromOperation, rebut prin addNotaDiminuareStoc, documentNo=101703:
    # ambele DS_G, retur NrDoc == str(7*10000000+101703), rebut NrDoc diferit
```

- [ ] **Step 2: Rulează și verifică eșecul**

Run: `pytest test_winmentor.py -k retur -q`
Expected: FAIL. Returul pleacă drept transfer `NTR_G` în `PER`.

- [ ] **Step 3: Implementează**

- La începutul `addWorkOrderFromOperation`: `if self.companyName == "Andalusia" and gestoData["type"] == "return": return self.addNotaDiminuareStoc(gestoData)`.
- Scoate:
  - `elif self.companyName == "Andalusia": wmGestiune = "PER"`;
  - `abs(...) if scrap` la cantitate (devine `item["qty"]`);
  - `"return"` și `"scrap"` din alegerea prețului non-Panemar (rămâne doar `deliveryNote` → `PretReferinta`).

- [ ] **Step 4: Rulează testele**

Run: `pytest -q`
Expected: toate trec, inclusiv testele de aviz și `test_main.py`.

- [ ] **Step 5: Commit**

```bash
git add winmentor.py test_winmentor.py
git commit -m "feat: returul Andalusia pleaca in WinMentor ca diminuare de stoc DS_G (GW-2706)"
```
