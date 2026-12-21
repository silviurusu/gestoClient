import datetime
import itertools
import os
from configparser import ConfigParser

from apscheduler.triggers.cron import CronTrigger

import util

ORAR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "task_schedule", "andalusia", "scheduler.ini")

# joburile care pornesc DocImpServer; un al doilea pornit in acelasi minut l-ar gasi activ si s-ar opri
JOBURI_CU_DOCIMPSERVER = ["export", "export_avize", "export_operatii"]


def joburile_orarului():
    schedule = ConfigParser()
    schedule.read(ORAR, encoding="utf-8")

    return {job["name"]: job for job in util.parse_scheduler_jobs(schedule)}


def minutele_din_ora_10(job):
    """Minutele din ora 10 la care pornește jobul; ora 10 e în intervalul 6-21 al tuturor."""
    trigger = CronTrigger(timezone=util.TIMEZONE, **job["cron"])
    inceput = datetime.datetime(2026, 12, 21, 10, 0, tzinfo=trigger.timezone)
    sfarsit = inceput + datetime.timedelta(hours=1)

    minute = []
    moment = trigger.get_next_fire_time(None, inceput - datetime.timedelta(seconds=1))

    while moment is not None and moment < sfarsit:
        minute.append(moment.minute)
        moment = trigger.get_next_fire_time(moment, moment)

    return minute


def minutele_din_ziua(job):
    """(ora, minutul) la care porneste jobul intr-o zi."""
    trigger = CronTrigger(timezone=util.TIMEZONE, **job["cron"])
    inceput = datetime.datetime(2026, 12, 21, 0, 0, tzinfo=trigger.timezone)
    sfarsit = inceput + datetime.timedelta(days=1)

    porniri = []
    moment = trigger.get_next_fire_time(None, inceput - datetime.timedelta(seconds=1))

    while moment is not None and moment < sfarsit:
        porniri.append((moment.hour, moment.minute))
        moment = trigger.get_next_fire_time(moment, moment)

    return porniri


def pasul_cel_mai_mare(minute):
    """Cel mai lung interval dintre doua porniri, cu ora urmatoare tratata ca reluare a celei de acum."""
    minute = sorted(minute)

    return max(b - a for a, b in zip(minute, minute[1:] + [minute[0] + 60]))


def test_orarul_Andalusia_se_citeste_si_are_joburile_asteptate():
    assert set(joburile_orarului()) >= {"export", "export_avize", "export_operatii", "empty_trace_files"}


def test_exportul_operatiilor_e_un_job_separat_doar_cu_operatiile_marcate():
    joburi = joburile_orarului()

    assert joburi["export_operatii"]["args"] == ["--markedForWinMentorExport=1"]


def test_rapoartele_se_exporta_cel_mult_la_5_minute():
    joburi = joburile_orarului()
    minute = minutele_din_ora_10(joburi["export"]) + minutele_din_ora_10(joburi["export_avize"])

    assert pasul_cel_mai_mare(minute) <= 5
    assert "--exportWinMentorData=1" in joburi["export"]["args"]
    assert "--exportWinMentorData=1" in joburi["export_avize"]["args"]


def test_operatiile_marcate_se_preiau_cel_mult_la_2_minute():
    joburi = joburile_orarului()
    minute = [m for nume in JOBURI_CU_DOCIMPSERVER for m in minutele_din_ora_10(joburi[nume])]

    assert pasul_cel_mai_mare(minute) <= 2


def test_doua_joburi_care_pornesc_DocImpServer_nu_cad_in_acelasi_minut():
    joburi = joburile_orarului()
    minute = {nume: set(minutele_din_ora_10(joburi[nume])) for nume in JOBURI_CU_DOCIMPSERVER}

    for a, b in itertools.combinations(JOBURI_CU_DOCIMPSERVER, 2):
        assert minute[a] & minute[b] == set(), "{} si {} pornesc in acelasi minut".format(a, b)


def test_jurnalele_rularilor_fara_nimic_de_exportat_se_curata_o_data_pe_ora_la_minutul_58():
    job = joburile_orarului()["empty_trace_files"]

    assert job["args"] == ["--delete-empty-trace-files=1", "--hours-back=24"]
    assert minutele_din_ora_10(job) == [58]


def test_jobul_zilnic_de_curatenie_trece_si_prin_rularile_goale_ramase():
    job = joburile_orarului()["trace_files"]

    assert "--delete-old-trace-files=1" in job["args"]
    assert "--delete-empty-trace-files=1" in job["args"]
    assert minutele_din_ziua(job) == [(20, 43)]


def test_jobul_orar_de_curatenie_se_uita_la_ultima_zi_iar_cel_zilnic_la_tot_folderul():
    joburi = joburile_orarului()

    assert "--hours-back=24" in joburi["empty_trace_files"]["args"]
    assert not any(arg.startswith("--hours-back") for arg in joburi["trace_files"]["args"])
