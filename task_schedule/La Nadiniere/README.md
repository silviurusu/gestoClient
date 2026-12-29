# La Nadiniere (mentorserver)

Firma `NDR` (SC La Nadiniere SRL), magazinele Hub, Izei, Mosoiu, Napoca. Exportul ruleaza din
serviciul `GestoScheduler` (NSSM), sub contul `mentorserver\mentor2`, care **nu** e
administrator. Watchdog-ul `WinMentor_verify_running` ramane in Task Scheduler.

| Ce | Unde |
|---|---|
| Python | `C:\Users\mentor2\AppData\Local\Programs\Python\Python314\python.exe` |
| NSSM | `C:\nssm\nssm.exe` |
| DocImpServer | `D:\WinMENT\1DOCIMPSERVER\DocImpServer.exe` (32 biti) |
| Date WinMentor | `D:\WinMENT\DATA\NDR\` |
| Orar | [scheduler.ini](scheduler.ini): export la 5 minute, 07:00-20:55 |
| Detalii serviciu | [nssm.txt](nssm.txt) |

## Instalare

Scripturile sunt generale, in [task_schedule/](..), si se ruleaza dintr-un PowerShell
ridicat (Run as administrator), cu
`powershell -ExecutionPolicy Bypass -File "<script>" -Account "mentorserver\mentor2"`.
Ordinea conteaza:

1. [install_scheduler.ps1](../install_scheduler.ps1) instaleaza serviciul si importa
   watchdog-ul. Cere parola contului la prompt. Pe langa `-Account` mai are nevoie de
   `-Python` (`C:\Users\mentor2\AppData\Local\Programs\Python\Python314\python.exe`) si
   `-TaskXml` ([WinMentor_verify_running.xml](WinMentor_verify_running.xml)).
2. [grant_batch_logon.ps1](../grant_batch_logon.ps1) da lui `mentor2` dreptul "Log on as a
   batch job". Fara el, watchdog-ul (task cu LogonType = Password) nu porneste deloc.
3. [register_docimpserver_dcom.ps1](../register_docimpserver_dcom.ps1) da lui `mentor2`
   dreptul DCOM sa porneasca DocImpServer. Fara el, fiecare export pica cu
   `Access is denied` (vezi mai jos).

Dupa o reinstalare WinMentor sau un `DocImpServer.exe /unregserver`, pasul 3 se reia:
cheia CLSID se poate sterge si odata cu ea legatura catre AppID. Scriptul se poate rula de
oricate ori.

## Verificare

- `C:\nssm\nssm.exe status GestoScheduler` trebuie sa raspunda `SERVICE_RUNNING`.
- `scheduler.log`: o linie `export: cod 0` la fiecare 5 minute.
- `debug\<data>.log`: dupa `Before Dispatch()` trebuie sa urmeze `After Dispatch()`.

## Probleme intalnite

### `com_error(-2147024891, 'Access is denied.')` la `Dispatch()`

Aparut pe 2026-11-10, imediat dupa mutarea exportului din Task Scheduler in serviciu.
Subiectul alertei era "Exceptie la firma necunoscuta".

Cauza: DocImpServer e inregistrat fara AppID, deci foloseste permisiunea DCOM implicita a
masinii (`HKLM\SOFTWARE\Microsoft\Ole\DefaultLaunchPermission`). Aceasta permite lansarea
doar pentru Administrators, INTERACTIVE si SYSTEM. Cand e pornit manual, `mentor2` are
INTERACTIVE, deci merge. Dintr-un logon de serviciu nu are acest grup si nici nu e admin,
asa ca `CoCreateInstance` intoarce `E_ACCESSDENIED`.

`DocImpServer.exe /regserver` nu ajuta, nici rulat ca admin: scrie doar CLSID,
`LocalServer32`, ProgID si TypeLib, care erau deja corecte, nu si permisiunile.

Rezolvare: [register_docimpserver_dcom.ps1](../register_docimpserver_dcom.ps1) creeaza
AppID-ul `{9FCBA6AD-F7A3-440D-BDD1-E7CC6C427282}` cu `LaunchPermission` propriu. Cele trei
grupuri implicite raman cu drepturi complete, iar `mentor2` primeste lansare si activare
locala. Verificare:

```
reg query "HKLM\SOFTWARE\Classes\WOW6432Node\CLSID\{9FCBA6AD-F7A3-440D-BDD1-E7CC6C427282}" /v AppID
```

De retinut: din serviciu, `DocImpServer.exe` ruleaza in sesiunea 0, unde nu se vede niciun
ecran. Un dialog deschis de WinMentor nu il vede nimeni si procesul ramane blocat. Ar
trebui sa-l prinda alerta "DocImpServer ruleaza".

### `Too many open tables` in `ImportaTransferuri()`

Aparut o data, pe 2026-11-10 la 12:05, la prima rulare reusita dupa fixul DCOM. Rularea
avea de importat tot ce se adunase de la 11:48 si a cazut dupa 3 minute:

```
Too many open tables. Table: D:\WinMENT\DATA\NDR\2026_11\IOArt.DB
```

Eroarea vine din DocImpServer: a atins limita de tabele deschise a motorului de baze de date
WinMentor. Ipoteza e ca apare doar la loturi mari; rularile urmatoare au mers. Daca apare
si la rulari obisnuite, trebuie ridicata la WinMentor.

### `JSONDecodeError` dupa `429 Too Many Requests` de la Gesto

Aparut pe 2026-11-10 la 12:10. `util.report_problem` face `r.json()` fara sa verifice
statusul raspunsului. La o pagina HTML de 429 crapa, iar exceptia opreste tot exportul,
desi problema era doar la raportare. **Nerezolvat inca.**
