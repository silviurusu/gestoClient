import datetime
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "settings")
django.setup()

import maintenance
import settings
import util

RULARE_GOALA = (
    "2026-12-21 10:02:01 INFO main START\n"
    "2026-12-21 10:02:01 INFO main {nimic}\n"
    "2026-12-21 10:02:01 INFO main END\n"
    "2026-12-21 10:02:01 INFO main <<< main() - duration = 0:00:00.4\n"
    "{terminat}\n"
).format(nimic=settings.NOTHING_TO_EXPORT, terminat=settings.TASK_FINISHED)

RULARE_FARA_RAPOARTE = RULARE_GOALA.replace(settings.NOTHING_TO_EXPORT, settings.NO_REPORTS_TO_EXPORT)

RULARE_RETRASA = (
    "2026-12-21 10:03:01 INFO main START\n"
    "2026-12-21 10:03:02 INFO main {ocupat}87 s, sub pragul de 600 s\n"
    "2026-12-21 10:03:02 INFO main END\n"
    "2026-12-21 10:03:02 INFO main <<< main() - duration = 0:00:01.2\n"
    "{terminat}\n"
).format(ocupat=settings.DOC_IMP_SERVER_BUSY, terminat=settings.TASK_FINISHED)

RULARE_CU_EXPORT = (
    "2026-12-21 10:00:01 INFO main START\n"
    "2026-12-21 10:00:09 INFO main 3 operations\n"
    "2026-12-21 10:01:40 INFO main END\n"
    "{terminat}\n"
).format(terminat=settings.TASK_FINISHED)


def jurnal(folder, nume, continut, de_cate_minute):
    """Scrie un fisier de jurnal modificat acum `de_cate_minute` minute."""
    cale = folder / nume
    cale.write_text(continut, encoding="utf-8")

    moment = (datetime.datetime.now() - datetime.timedelta(minutes=de_cate_minute)).timestamp()
    os.utime(cale, (moment, moment))

    return cale


def cu_folderul_de_jurnale(monkeypatch, folder):
    monkeypatch.setattr(util, "getCfgVal", lambda section, name, ret_type=None: str(folder))


def test_rularea_goala_veche_se_sterge(tmp_path, monkeypatch):
    cu_folderul_de_jurnale(monkeypatch, tmp_path)
    veche = jurnal(tmp_path, "2026_12_21__10_02.log", RULARE_GOALA, de_cate_minute=90)

    maintenance.delete_empty_trace_files(minutes_ago=60)

    assert not veche.exists()


def test_rularea_fara_rapoarte_de_exportat_veche_se_sterge(tmp_path, monkeypatch):
    cu_folderul_de_jurnale(monkeypatch, tmp_path)
    veche = jurnal(tmp_path, "2026_12_21__10_02.log", RULARE_FARA_RAPOARTE, de_cate_minute=90)

    maintenance.delete_empty_trace_files(minutes_ago=60)

    assert not veche.exists()


def test_rularea_goala_recenta_ramane_ca_watchdog_ul_sa_gaseasca_o_rulare_incheiata(tmp_path, monkeypatch):
    cu_folderul_de_jurnale(monkeypatch, tmp_path)
    recenta = jurnal(tmp_path, "2026_12_21__11_30.log", RULARE_GOALA, de_cate_minute=10)

    maintenance.delete_empty_trace_files(minutes_ago=60)

    assert recenta.exists()


def test_rularea_care_a_exportat_ceva_ramane_oricat_de_veche(tmp_path, monkeypatch):
    cu_folderul_de_jurnale(monkeypatch, tmp_path)
    cu_export = jurnal(tmp_path, "2026_12_21__10_00.log", RULARE_CU_EXPORT, de_cate_minute=300)

    maintenance.delete_empty_trace_files(minutes_ago=60)

    assert cu_export.exists()


def test_marcajul_de_rulare_goala_conteaza_doar_la_sfarsitul_jurnalului(tmp_path, monkeypatch):
    cu_folderul_de_jurnale(monkeypatch, tmp_path)
    # marcajul apare devreme, urmat de mult export: nu e o rulare goala
    continut = settings.NOTHING_TO_EXPORT + "\n" + "2026-12-21 10:00:09 INFO main un rand de export\n" * 500 \
        + settings.TASK_FINISHED + "\n"
    cu_export = jurnal(tmp_path, "2026_12_21__10_00.log", continut, de_cate_minute=300)

    maintenance.delete_empty_trace_files(minutes_ago=60)

    assert cu_export.exists()


def test_stergerea_rularilor_goale_nu_atinge_celelalte_fisiere_din_folder(tmp_path, monkeypatch):
    cu_folderul_de_jurnale(monkeypatch, tmp_path)
    goala_veche = jurnal(tmp_path, "2026_12_21__08_02.log", RULARE_GOALA, de_cate_minute=200)
    goala_recenta = jurnal(tmp_path, "2026_12_21__11_52.log", RULARE_GOALA, de_cate_minute=5)
    cu_export = jurnal(tmp_path, "2026_12_21__08_05.log", RULARE_CU_EXPORT, de_cate_minute=200)
    de_intretinere = jurnal(tmp_path, "2026_12_21__08_58__maintenance.log", "START\nEND\n", de_cate_minute=200)

    maintenance.delete_empty_trace_files(minutes_ago=60)

    assert sorted(os.listdir(tmp_path)) == sorted([goala_recenta.name, cu_export.name, de_intretinere.name])
    assert not goala_veche.exists()


def test_rularea_retrasa_pentru_ca_DocImpServer_era_ocupat_veche_se_sterge(tmp_path, monkeypatch):
    cu_folderul_de_jurnale(monkeypatch, tmp_path)
    veche = jurnal(tmp_path, "2026_12_21__10_03.log", RULARE_RETRASA, de_cate_minute=90)

    maintenance.delete_empty_trace_files(minutes_ago=60)

    assert not veche.exists()


def test_rularea_retrasa_recenta_ramane(tmp_path, monkeypatch):
    cu_folderul_de_jurnale(monkeypatch, tmp_path)
    recenta = jurnal(tmp_path, "2026_12_21__11_30.log", RULARE_RETRASA, de_cate_minute=10)

    maintenance.delete_empty_trace_files(minutes_ago=60)

    assert recenta.exists()


def test_alarma_de_DocImpServer_blocat_nu_se_confunde_cu_retragerea(tmp_path, monkeypatch):
    cu_folderul_de_jurnale(monkeypatch, tmp_path)
    alarma = jurnal(tmp_path, "2026_12_21__10_04.log", settings.DOC_IMP_SERVER_RUNNING + "\n", de_cate_minute=300)

    maintenance.delete_empty_trace_files(minutes_ago=60)

    assert alarma.exists()
    assert settings.DOC_IMP_SERVER_BUSY not in settings.DOC_IMP_SERVER_RUNNING
    assert settings.DOC_IMP_SERVER_RUNNING not in settings.DOC_IMP_SERVER_BUSY


def test_curatarea_cu_fereastra_nu_atinge_rularile_goale_mai_vechi_de_fereastra(tmp_path, monkeypatch):
    cu_folderul_de_jurnale(monkeypatch, tmp_path)
    ieri = jurnal(tmp_path, "2026_12_20__10_02.log", RULARE_GOALA, de_cate_minute=60 * 20)
    alaltaieri = jurnal(tmp_path, "2026_12_19__10_02.log", RULARE_GOALA, de_cate_minute=60 * 30)

    maintenance.delete_empty_trace_files(minutes_ago=60, hours_back=24)

    assert not ieri.exists()
    assert alaltaieri.exists()


def test_curatarea_fara_fereastra_trece_prin_tot_folderul(tmp_path, monkeypatch):
    cu_folderul_de_jurnale(monkeypatch, tmp_path)
    veche = jurnal(tmp_path, "2026_10_01__10_02.log", RULARE_GOALA, de_cate_minute=60 * 24 * 60)

    maintenance.delete_empty_trace_files(minutes_ago=60)

    assert not veche.exists()


def test_un_subfolder_in_folderul_de_jurnale_nu_opreste_curatarea(tmp_path, monkeypatch):
    cu_folderul_de_jurnale(monkeypatch, tmp_path)
    arhiva = tmp_path / "arhiva"
    arhiva.mkdir()
    acum_o_luna = (datetime.datetime.now() - datetime.timedelta(days=30)).timestamp()
    os.utime(arhiva, (acum_o_luna, acum_o_luna))
    veche = jurnal(tmp_path, "2026_12_21__10_02.log", RULARE_GOALA, de_cate_minute=90)

    maintenance.delete_empty_trace_files(minutes_ago=60)

    assert not veche.exists()
    assert (tmp_path / "arhiva").is_dir()


def test_un_fisier_care_nu_se_poate_sterge_nu_opreste_curatarea_celorlalte(tmp_path, monkeypatch, caplog):
    cu_folderul_de_jurnale(monkeypatch, tmp_path)
    blocat = jurnal(tmp_path, "2026_12_21__10_02.log", RULARE_GOALA, de_cate_minute=90)
    altul = jurnal(tmp_path, "2026_12_21__10_04.log", RULARE_GOALA, de_cate_minute=88)
    sterge = os.remove

    def sterge_fara_cel_blocat(cale):
        if os.path.basename(cale) == blocat.name:
            raise PermissionError(13, "folosit de alt proces", cale)

        sterge(cale)

    monkeypatch.setattr(maintenance.os, "remove", sterge_fara_cel_blocat)

    maintenance.delete_empty_trace_files(minutes_ago=60)

    assert blocat.exists()
    assert not altul.exists()
    assert "nu pot sterge {}".format(blocat.name) in caplog.text
