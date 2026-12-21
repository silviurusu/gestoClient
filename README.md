# gestoClient

## Rulare ca serviciu Windows (scheduler.py)

`scheduler.py` (APScheduler) ruleaza `main.py` dupa un orar, ca serviciu Windows cu
[NSSM](https://nssm.cc/download). Inlocuieste task-urile programate, cu o exceptie: watchdog-ul
(`main.py --verify-last-run-finished`) ramane in Task Scheduler, ca supervizor extern.

Orarul sta **versionat**, un fisier per firma, langa XML-urile pe care le inlocuieste:
`task_schedule/<firma>/scheduler.ini`. `config_local.ini` nu e in git, deci un orar tinut acolo
s-ar pierde odata cu serverul; in `config_local.ini` raman doar caile si trimiterea catre orar.

`config_local.ini` pe server:

```ini
[scheduler]
python = C:\Users\Vectron\AppData\Local\Programs\Python\Python312\python.exe
working_dir = C:\Users\Vectron\gestoClientWME
schedule_file = task_schedule\andalusia\scheduler.ini
```

`task_schedule/andalusia/scheduler.ini`, versionat — fiecare `[scheduler:<nume>]` e un job:
argumentele date lui `main.py` plus orarul, in sintaxa cron APScheduler (`minute`, `hour`, `day`,
`month`, `day_of_week`).

Instalare:

1. `<python.exe> -m pip install apscheduler` — cu **acelasi** interpretor ca cel din
   `[scheduler] python`, altfel serviciul porneste dar lanseaza `main.py` cu alt Python.
2. Copiaza `nssm.exe` in folderul aplicatiei (e in `.gitignore`, nu se comite).
3. Contul care ruleaza serviciul are nevoie de dreptul **Log on as a service**:
   `secpol.msc` > Local Policies > User Rights Assignment > Log on as a service > adauga utilizatorul
   (sau `secedit /export /cfg secpol.txt`, editeaza `SeServiceLogonRight`, `secedit /configure /db secedit.sdb /cfg secpol.txt`;
   fisierele `secedit.*` / `secpol*.txt` rezultate sunt in `.gitignore`).
4. Instalare si pornire:
   ```
   nssm install GestoScheduler "<python.exe>" "<working_dir>\scheduler.py"
   nssm set GestoScheduler AppDirectory "<working_dir>"
   nssm set GestoScheduler ObjectName "<masina>\<utilizator>" "<parola>"
   nssm set GestoScheduler AppExit Default Restart
   nssm start GestoScheduler
   ```
   `ObjectName` nu e optional: fara el serviciul porneste ca LocalSystem, care are alta hiva HKCU
   si alt profil decat contul sub care e inregistrat COM-ul WinMentor si sub care e instalat Python.
   Acelasi cont ca task-urile din `task_schedule/`.
5. Dezactiveaza task-urile vechi din Task Scheduler, altfel importurile ruleaza de doua ori.

Serviciul isi scrie jurnalul in `scheduler.log`, cu rotatie — nu in folderul de trace, unde
`--verify-last-run-finished` citeste fiecare fisier ca pe o rulare `main.py`. `config_local.ini`
trebuie sa aiba si `[winmentor] loginUser`, `loginPassword`, `[gesto] trace_folder`.

## Exportul din Gesto: pre-verificare si curatarea jurnalelor

O rulare `main.py` care nu face decat exportul din Gesto (`--markedForWinMentorExport=1` si/sau
`--exportWinMentorData=1`, fara alte actiuni) intreaba intai Gesto daca are ceva de exportat, numai
pentru ce cere rularea:
- operatiile marcate: `/operations/?&markedForWinMentorExport=1...`, cu tokenul sucursalei;
- rapoartele: `GET /report/exportWinMentorData/count/`, cu tokenul firmei, raspuns `{"count": N}`.
  Gesto numara randurile firmei din coada de export: cele neexportate si fara probleme, plus cele
  esuate la care au trecut 30 de minute de la ultima incercare si ziua raportului e din ultimele 7 zile.
  Nu construieste rapoartele si nu scrie nimic. Clientul nu trimite `?branches=`, ca exportul propriu-zis.

Daca niciuna nu are nimic, rularea iese cu `TASK_FINISHED` fara sa porneasca WinMentor (DocImpServer);
Python, Django si cererile spre Gesto (tokenurile si pre-verificarea) tot se fac. Numai `count == 0` opreste
exportul: la orice indoiala - cerere esuata, raspuns neasteptat (eroare, pagina de login, fara `count`),
timeout de 30 s pe cerere, Gesto vechi care raspunde 404 - rularea e completa. Handler-ul
`/report/exportWinMentorData/` nu se foloseste la pre-verificare: isi construieste datele si poate marca
raportul cu probleme chiar la GET.

Pe Andalusia, `task_schedule/andalusia/scheduler.ini` foloseste asta: `export_operatii` ruleaza la
cel mult 2 minute, iar rapoartele (`export`, `export_avize`) la cel mult 5. Cele trei joburi care
pornesc DocImpServer au minute disjuncte (`test_scheduler_andalusia.py`).

Fiecare rulare care n-are ce exporta lasa un jurnal in folderul de trace: cea fara nimic marcat in
Gesto si cea retrasa fiindca DocImpServer face un import in curs. `main.py --delete-empty-trace-files=1
[--minutes-ago=15]` sterge jurnalele lor mai vechi de prag; le recunoaste dupa
`settings.NOTHING_TO_EXPORT` (operatii) sau `settings.NO_REPORTS_TO_EXPORT` (rapoarte), respectiv
`settings.DOC_IMP_SERVER_BUSY`, in ultimii 4 KB. O rulare scrie cate un marcaj pentru fiecare fel de export
pe care l-a cerut. Cele recente
raman, ca watchdog-ul de mai jos sa gaseasca o rulare incheiata proaspata. Jobul `empty_trace_files`
il ruleaza din ora in ora, la minutul 58, cu `--hours-back=24`: se uita doar la jurnalele din ultima
zi, ca sa nu deschida tot folderul de fiecare data. Jobul zilnic `trace_files` (20:43) cere si el
`--delete-empty-trace-files=1`, fara `--hours-back`, dupa curatarea pe vechime: trece prin tot folderul,
ca plasa pentru ce a scapat jobului orar.

Fiecare rulare `main.py` care exporta din Gesto (`--markedForWinMentorExport`, `--exportWinMentorData`)
si se incheie fara eroare isi scrie, inainte de inchidere, o singura linie de rezultat:
`Rezultat rulare: GOL - nicio operatie si niciun raport de exportat` sau
`Rezultat rulare: NU E GOL - au fost operatii sau rapoarte de exportat`. Linia vorbeste doar despre
operatiile si rapoartele din Gesto: o rulare ca `export_avize` poate face importuri chiar daca scrie GOL.
O rulare retrasa fiindca DocImpServer era ocupat scrie GOL, iar una la care cererea spre Gesto a esuat tot
GOL, fiindca n-a preluat nimic; esecul se vede in jurnal ca eroare. Rularile terminate cu eroare nu scriu
linia. Ea e doar pentru citit; curatarea foloseste in continuare marcajele de mai sus.

Dupa o schimbare de orar: `git pull` pe server si `nssm restart GestoScheduler` - `scheduler.py`
citeste orarul doar la pornire.

## Verificarea ca importul nu s-a blocat

`main.py --verify-last-run-finished=1` cauta cel mai recent log al unui run incheiat cu succes si, daca
nu gaseste unul mai nou de fereastra data de orar, trimite push ([ntfy.sh](https://ntfy.sh), canalul
`gesto-push-general`) si mail. Ruleaza din Task Scheduler, nu din `scheduler.py`, ca sa prinda si cazul
in care serviciul `GestoScheduler` a murit: `task_schedule/andalusia/WinMentor_verify_running.xml`,
la 15 minute intre 06:15 si 21:15 (:00, :15, :30, :45, deci cade peste `export` si `export_avize`;
nu porneste DocImpServer, deci nu conteaza).

Fereastra o calculeaza `util.run_cutoff` din orar: cel mai mare pas dintre ultimele trei porniri, plus
`RUN_MARGIN` (5 minute). Cu `export_operatii` la 2 minute iese in jur de 7 minute, nu 20 ca la un orar de
15. Un efect: fiecare rulare goala sau retrasa scrie `TASK_FINISHED`, deci un export de rapoarte care
se blocheaza si e oprit de scheduler dupa `timeout` nu mai lasa watchdog-ul fara o rulare incheiata
recenta, cum l-ar fi lasat un orar la 15 minute. Rularile oprite se vad in `scheduler.log` ("oprit dupa
N s"); nu am verificat daca vreo alta ramura din `main.py` alarmeaza in acel caz.

Un run e considerat incheiat cu succes daca ultima linie din log e marcajul `TASK_FINISHED`. Log-urile de
maintenance (sufix `__maintenance`), cel in curs de scriere si cele in care `DocImpServer.exe` rula deja
sunt ignorate.

**La prima instalare**, porneste `main.py` o data si asigura-te ca a scris marcajul, inainte sa activezi
task-ul de verificare - log-urile mai vechi nu contin marcajul si ar declansa o alarma falsa.

## Generarea wrapper-ului COM (gen_py) din tlb

`winmentor.py` incarca direct `tlb/WMDocImpServer.tlb` prin `pythoncom.LoadTypeLib`, deci in mod normal
nu e nevoie de nimic. Wrapper-ul generat (`gen_py`) e util doar cand vrei sa vezi semnaturile metodelor
expuse de DocImpServer:

```
python -m win32com.client.makepy tlb/WMDocImpServer.tlb
```

Rezultatul ajunge in `site-packages/win32com/gen_py`.
