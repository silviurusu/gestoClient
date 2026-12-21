import os
import datetime
import logging
import settings
import util
import winmentor
import decorators


@decorators.time_log
def delete_old_trace_files(days_ago):
    start_time = datetime.datetime.now()
    logging.info(f"Start: {start_time}")

    cutoff_date = start_time - datetime.timedelta(days=days_ago)
    logging.info(f"Cutoff date: {cutoff_date}.")

    trace_folders = [util.getCfgVal("gesto", "trace_folder")]

    for folder_path in trace_folders:
        files = os.listdir(folder_path)
        tot = len(files)
        logging.info(f"{tot} files in folder")

        for ctr, file_name in enumerate(files, start=1):
            file_path = os.path.join(folder_path, file_name)
            creation_time = os.path.getmtime(file_path)
            creation_datetime = datetime.datetime.fromtimestamp(creation_time)
            if creation_datetime < cutoff_date:
                os.remove(file_path)
                logging.info(f"{ctr}, delete file {file_path} created on {creation_datetime}")

    end_time = datetime.datetime.now()
    logging.info(f"End: {end_time}")
    logging.info(f"Duration: {end_time-start_time}")


# marcajul unei rulari goale sta in ultimele randuri ale jurnalului; citim doar coada, ca
# sa nu deschidem integral jurnalele mari ale rularilor care chiar au exportat ceva
TRACE_TAIL_BYTES = 4096


def is_empty_run_log(file_path):
    with open(file_path, 'rb') as file:
        file.seek(0, 2)
        file.seek(max(0, file.tell() - TRACE_TAIL_BYTES))

        tail = file.read().decode('utf-8', errors='replace')

        return any(marker in tail for marker in (settings.NOTHING_TO_EXPORT, settings.NO_REPORTS_TO_EXPORT,
                                                 settings.DOC_IMP_SERVER_BUSY))


@decorators.time_log
def delete_empty_trace_files(minutes_ago, hours_back=None):
    """Sterge jurnalele rularilor care n-au gasit nimic de exportat si sunt mai vechi de `minutes_ago`.

    Cele recente raman: watchdog-ul cauta un jurnal incheiat cu succes mai nou de fereastra lui.
    Cu `hours_back` se uita doar la ce s-a scris in ultimele ore, ca jobul orar sa nu deschida de
    fiecare data tot folderul; fara el trece prin tot, ca plasa zilnica."""
    start_time = datetime.datetime.now()
    cutoff_date = start_time - datetime.timedelta(minutes=minutes_ago)
    oldest_date = None if hours_back is None else start_time - datetime.timedelta(hours=hours_back)
    logging.info(f"Cutoff date: {cutoff_date}, oldest date: {oldest_date}.")

    folder_path = util.getCfgVal("gesto", "trace_folder")
    deleted = 0

    for file_name in os.listdir(folder_path):
        file_path = os.path.join(folder_path, file_name)

        # un subfolder de arhiva nu e jurnal, iar un fisier blocat de alt proces nu trebuie sa
        # opreasca curatarea celorlalte
        if not os.path.isfile(file_path):
            continue

        try:
            modified = datetime.datetime.fromtimestamp(os.path.getmtime(file_path))

            if modified < cutoff_date \
            and (oldest_date is None or modified >= oldest_date) \
            and is_empty_run_log(file_path):
                os.remove(file_path)
                deleted += 1
        except OSError as e:
            logging.warning(f"nu pot sterge {file_name}: {e}")

    logging.info(f"{deleted} jurnale de rulari goale sterse")


def read_last_line(filepath, block_size=1024):
    logging.info(f"{filepath=}")

    with open(filepath, 'rb') as file:
        file.seek(0, 2)  # Move to the end of the file
        file_size = file.tell()
        buffer = b''
        position = file_size
        while position >= 0:
            offset = max(0, position - block_size)
            file.seek(offset)
            chunk = file.read(position - offset)
            buffer = chunk + buffer
            lines = buffer.split(b'\n')
            if len(lines) > 1:
                return lines[-2].decode('utf-8')
            position -= block_size
        return buffer.decode('utf-8') if buffer else None


@decorators.time_log
def verify_last_run_finished(log_details=settings.MAINTENANCE_LOG_DETAILS):
    now = datetime.datetime.now()

    # fereastra o da orarul, nu un numar scris aici: trebuie sa treaca peste pasul dintre
    # doua porniri, fiindca pana se termina rularea de acum cea mai recenta incheiata e
    # cea dinaintea ei. Watchdog-ul e pornit de Task Scheduler non-stop, orarul insa nu
    # tine toata ziua, iar in afara lui lipsa unei rulari incheiate e programul, nu blocaj
    cutoff_date = util.run_cutoff(now)

    if cutoff_date is None:
        logging.info("Orarul nu astepta nicio rulare incheiata acum")

        return

    logging.info(f"{cutoff_date=}")

    trace_folders = [util.getCfgVal("gesto", "trace_folder")]

    found = False

    for folder_path in trace_folders:
        files = os.listdir(folder_path)
        tot = len(files)
        logging.info(f"{tot} files in folder")

        current_prefix = now.strftime('%Y_%m_%d__%H_%M')
        logging.info(f"{current_prefix=}")

        files_sorted = sorted(files, reverse=True)

        # cel mai recent log al unui run incheiat cu succes; log-urile de maintenance,
        # cel in curs de scriere si cele in care DocImpServer rula nu sunt run-uri valide
        last_run_log = None

        for file in files_sorted:
            if log_details in file:
                continue

            if file.startswith(current_prefix):
                continue

            file_path = os.path.join(folder_path, file)

            with open(file_path, 'r', encoding='utf-8') as f:
                if settings.DOC_IMP_SERVER_RUNNING in f.read():
                    logging.info(f"{settings.DOC_IMP_SERVER_RUNNING}, mesajul e in log")
                    continue

            last_line = read_last_line(file_path)
            logging.info(last_line)

            if last_line is None or settings.TASK_FINISHED not in last_line:
                logging.info("Taskul NU s-a terminat cu succes")
                continue

            last_run_log = file_path
            break

        if last_run_log is None:
            logging.info("Niciun log de run incheiat cu succes in folder")
            continue

        logging.info(last_run_log)

        creation_time = os.path.getmtime(last_run_log)
        creation_datetime = datetime.datetime.fromtimestamp(creation_time)
        if creation_datetime > cutoff_date:
            found = True

            logging.info(f"Log file found, {last_run_log} created on {creation_datetime}")

    if not found:
        # subiectul spune ca ceva e blocat; corpul spune de cat timp, ca sa se vada
        # din notificare daca e o rulare in curs sau un import intepenit de ore
        started_at = winmentor.WinMentor.docImpServerStartedAt()
        body = util.doc_imp_server_status(started_at, now)
        logging.info(body)

        # cat timp DocImpServer sta in bugetul rularii, lipsa unui run incheiat inseamna
        # doar ca unul e in curs; alarma o dam abia cand trece de prag, ca si main.py
        if started_at is not None:
            timeout = util.run_timeout()
            running_for = (now - started_at).total_seconds()

            if running_for <= timeout:
                logging.info("Sub pragul de {} s, e o rulare in curs".format(timeout))

                return

        company = util.getCfgVal("winmentor", "companyName")
        subject = f"WinMentor blocat la - {company}"

        util.send_push_notification(subject, body, True)
