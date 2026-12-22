# Rebuturile și retururile Andalusia ca diminuare de stoc (GW-2706)

## De ce

La Andalusia, marfa rebutată sau returnată iese din stocul magazinului. Acum pleacă în WinMentor ca transfer `NTR_G` în gestiunea `PER`, deci stocul se mută, nu scade. Silviu a decis: și rebutul (`scrap`), și returul (`return`) intră în Mentor ca **diminuare de stoc** din gestiunea magazinului.

## Ce rămâne neschimbat

Panemar, `notaConstatareDiferente`, avizele (`deliveryNote`) și recepțiile. Retururile trimise deja ca transfer rămân în Mentor; nu se marchează din nou în Gesto (ar intra a doua oară, ca diminuare).

## Abordări

| Abordare | Pentru | Contra |
|---|---|---|
| **Ramura Andalusia în `addNotaDiminuareStoc`, lângă Panemar (aleasă)** | refolosește `importaReglareInventar` și finalul funcției; un singur loc pentru diminuări | funcția capătă încă o ramură pe firmă |
| Funcție nouă doar pentru Andalusia | ramuri pe firmă mai puține | dublează verificările, articolele și importul |
| Rutare pe firmă în `main.py` | — | Silviu a cerut fără condiții pe firmă în `main.py` |

## Designul aprobat

- **Rebutul** ajunge deja în `addNotaDiminuareStoc`. Dispare trimiterea Andalusia spre `addWorkOrderFromOperation`.
- **Returul Andalusia** e trimis din `addWorkOrderFromOperation` spre `addNotaDiminuareStoc`.
- **Gestiunea** e `matchGestiune(simbolWinMentorDeliveryNote)`, adică magazinul (ex. `SHOP_CITY`). Ea apare pe fiecare articol.
- **Articolul și prețul:**
  - articolul e `CodExternIntern`;
  - prețul e `PretReferinta`, iar dacă lipsește, `listPrice` din Gesto.
- **Cantitatea** e `abs(qty)`, pentru că rebuturile vin cu cantitate negativă.
- **Numărul:**
  - de bază, `int(simbolWinMentorReception) * 10000000 + documentNo`;
  - la rebut se adaugă `SCRAP_NRDOC_OFFSET`, pentru că rebutul și returul au numerotări care se suprapun pe același carnet `DS_G`;
  - formula e aceeași ca la transferuri și stă într-o funcție comună.
- **Carnetul** e `DS_G`, cu `operat = "D"`.
- **Observațiile:** „Rebut” sau „Retur”, `details` și numele gestiunii magazinului. Valorile `nil` sau goale sunt sărite.
- **Dublurile:**
  - DocImpServer nu are funcție care listează diminuările, deci nu se poate căuta înainte de trimitere;
  - eroarea Mentor `203;` (documentul există deja) înseamnă trimitere reușită;
  - verificarea e în finalul comun al funcției, deci se aplică și la Panemar, unde o diminuare deja importată nu mai rămâne marcată.
- **Orice altă eroare** întoarce `False`, fără excepție.
- **Ramurile moarte** din `addWorkOrderFromOperation` se scot: `PER` pentru Andalusia, `abs` la rebut și prețul pentru `return`/`scrap`.
- **Testele:**
  - cele 11 teste care fixează „rebut = transfer în PER” se înlocuiesc cu aceleași cazuri pe diminuare;
  - testul „deja în Mentor” (`transferExists`) nu mai are echivalent și e acoperit de testul cu 203.

## De verificat la client, înainte de instalare

- Carnetul `DS_G` există și e legat de gestiunile magazinelor.
- Fiecare articol are setat contul pentru „Diminuare stoc”. Altfel Mentor dă „Cont debitor necunoscut”, iar diminuarea rămâne marcată.
- Transferul 35100270 e șters din Mentor. Rebutul 100270 se marchează din nou după instalare.
- Același rebut trimis de două ori dă eroarea 203 pe `DS_G`. Protecția la dubluri se bazează pe ea; dacă Mentor acceptă numărul a doua oară, diminuarea s-ar dubla la o retrimitere.
- La Andalusia nu se rulează manual `--exportReturns=1` pe o perioadă cu retururi trimise deja ca transfer: le-ar retrimite ca diminuări, pe alt carnet, deci fără 203. Orarul Andalusia folosește doar `--markedForWinMentorExport`.
