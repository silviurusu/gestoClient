# Avizele între magazinele Andalusia ajung în WinMentor (GW-2705)

Design scurt, aprobat de Silviu pe 22.12.2026. Doar gestoClient; Gesto trimite deja tot ce trebuie.

## Intenție

Un aviz (`deliveryNote`) făcut în Gesto de la un magazin la altul trebuie să ajungă în WinMentor ca transfer între cele două gestiuni. Trimiterea pornește doar la acțiunea userului (butonul din operație sau exportul în bloc), ca la retururi și rebuturi.

Acum bucla din `main.py` (`getGestoDocumentsMarkedForWinMentorExport`) n-are ramură pentru `deliveryNote`, iar `is_exported_OK` pornește pe `True`: un aviz marcat e confirmat în Gesto fără să fie trimis (cazul avizului 100039, 21.12).

## Obiective

- Aviz între două locații Andalusia -> transfer în Mentor, din gestiunea magazinului sursă în gestiunea magazinului destinație.
- Un aviz care nu poate fi trimis (destinație care nu e locație, gestiune negăsită, produs fără cod, eroare Mentor) rămâne marcat, fără excepție.
- Retrimiterea aceluiași aviz nu dublează transferul.
- Un tip de operație fără ramură în buclă nu se mai confirmă implicit.

## Non-obiective

- Butonul din operație și `settings.send` din Gesto (PR separat, după instalarea versiunii noi).
- Cele 4 avize rămase din 15–21.12, inclusiv 100039 (decizia lui Silviu: doar codul nou).
- Avize spre firme care nu sunt locații (ex. „Sediu”): Gesto trimite `"nil"` pentru ele, deci rămân marcate.
- Recepția de la destinație din Gesto.

## Anti-obiectiv

Un aviz trimis greșit sau dublat în Mentor, sau un aviz confirmat în Gesto fără să existe în Mentor.

## Constrângeri

- Gesto (`gesto_aws`, `charts/serializers.py`, commit `4a7e74f7f`) trimite `destination.simbolWinMentorDeliveryNote` pe avizele între locații, potrivit după numele locației; `"nil"` când destinația nu e locație.
- `transferExists` compară doar numărul, deci numărul avizului trebuie să nu se suprapună cu al retururilor și rebuturilor din același magazin.
- Fișierele au CRLF; se păstrează.
- Panemar, retururile, rebuturile și `notaConstatareDiferente` rămân neschimbate.
- Jobul orar `importAvize` poate readuce transferul în Gesto ca recepție dacă filtrul `[deliveryNote] sources/destinations` din `config_local.ini` de la client lasă să treacă transferurile între magazine. Se verifică la client înainte de instalare, nu în cod.

## Abordări

1. **Extinderea `addWorkOrderFromOperation` (aleasă).** `transferExists`, tratarea erorii 203, prețurile și numerotarea sunt deja acolo; avizul adaugă o ramură pe tip. Cea mai mică modificare.
2. Funcție nouă `addDeliveryNote`. Duplică `transferExists`, 203, prețurile și numerele; respinsă.

## Decizii

- `main.py`: ramură `elif op["type"] == "deliveryNote"` care apelează `addWorkOrderFromOperation`; orice alt tip necunoscut: `is_exported_OK = False` și mesaj în log.
- `winmentor.py`, `addWorkOrderFromOperation`, pentru Andalusia și `deliveryNote`:
  - `simbGest` (gestiunea de pe linii) = `matchGestiune(simbolWinMentorDeliveryNote)` al operației, ca la retur;
  - `wmGestiune` (`GestDest`) = `matchGestiune(destination.simbolWinMentorDeliveryNote)`; `"nil"` sau negăsită -> `False`;
  - carnet `NTA_G`;
  - `nrDoc` cu o deplasare proprie `AVIZ_NRDOC_OFFSET`, lângă `SCRAP_NRDOC_OFFSET`.
- Preț, UM și cod articol: ca la retur (`PretReferinta`, apoi `listPrice`; `CodExternIntern`).
- Teste cu Mentor simulat în `test_winmentor.py`, pe modelul testelor de rebut.

## Rămâne pentru cine construiește

- Valoarea lui `AVIZ_NRDOC_OFFSET`: alege-o după intervalele reale de `documentNo` (rebutul are +5.000.000; avizele reale au 100038–1000011), astfel încât `simbol * 10000000 + documentNo + offset` să nu se suprapună cu retururile și rebuturile.
- Existența carnetului `NTA_G` în Mentorul Andalusia: de confirmat; dacă lipsește, se întoarce la Silviu.
- Dacă `destination` lipsește cu totul din JSON (aviz fără `winMentor` în `includeFields`): tratat ca `"nil"`.
