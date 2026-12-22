import datetime
import json
import logging
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import django
import pytest

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "settings")
django.setup()

import main
import settings
import util
from test_winmentor import FakeDocImpServer, andalusia, aviz

OPERATII_MARCATE = "/operations/?&markedForWinMentorExport=1&onlyKeepStockProducts=1"
RAPOARTE_DE_EXPORTAT = "/report/exportWinMentorData/count/"


class Gesto:
    """Gesto real pe localhost: raspunde cu ce i s-a cerut si tine minte cererile primite."""

    def __init__(self):
        self.status = 200
        self.body = json.dumps({"range": {"totalRecords": 0}, "data": []}).encode()
        self.inchide_conexiunea = False
        self.intarziere = 0
        self.operatii_succesive = []
        self.raport = json.dumps({"report_id": None, "report_data": None, "remaining_reports": 0}).encode()
        # None = Gesto vechi, fara endpoint-ul de numarare (raspunde 404)
        self.numar_rapoarte = None
        self.cereri = []
        self.puturi = []


@pytest.fixture
def gesto():
    comportament = Gesto()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            comportament.cereri.append((self.path, self.headers.get("GESTOTOKEN")))
            time.sleep(comportament.intarziere)

            if comportament.inchide_conexiunea:
                self.close_connection = True
                return

            if self.path == RAPOARTE_DE_EXPORTAT:
                if comportament.numar_rapoarte is None:
                    self.send_error(404)
                    return

                body = json.dumps({"count": comportament.numar_rapoarte}).encode()
            elif self.path.startswith("/report/exportWinMentorData/"):
                body = comportament.raport
            elif comportament.operatii_succesive:
                body = comportament.operatii_succesive.pop(0)
            else:
                body = comportament.body

            self.send_response(comportament.status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_PUT(self):
            comportament.puturi.append(self.path)
            body = b"{}"
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    comportament.url = "http://127.0.0.1:{}".format(server.server_port)

    yield comportament

    server.shutdown()
    server.server_close()


def raspunde_cu(gesto, total_records):
    gesto.body = json.dumps({"range": {"totalRecords": total_records}, "data": []}).encode()


def test_nicio_operatie_marcata_pentru_export_nu_cere_rulare(gesto):
    raspunde_cu(gesto, 0)

    assert main.has_operations_marked_for_export(gesto.url, "tokenFirma") is False


def test_operatii_marcate_pentru_export_cer_rulare(gesto):
    raspunde_cu(gesto, 3)

    assert main.has_operations_marked_for_export(gesto.url, "tokenFirma") is True


def test_raspuns_respins_de_gesto_cere_rulare(gesto, caplog):
    gesto.status = 500

    assert main.has_operations_marked_for_export(gesto.url, "tokenFirma") is True
    assert "Gesto a raspuns 500, rulez complet" in caplog.text


def test_raspuns_fara_numar_de_inregistrari_cere_rulare(gesto, caplog):
    gesto.body = json.dumps({"data": []}).encode()

    assert main.has_operations_marked_for_export(gesto.url, "tokenFirma") is True
    assert "Pre-verificarea operatiilor marcate a esuat, rulez complet" in caplog.text


def test_raspuns_care_nu_e_json_cere_rulare(gesto, caplog):
    gesto.body = b"<html>Bad gateway</html>"

    assert main.has_operations_marked_for_export(gesto.url, "tokenFirma") is True
    assert "Pre-verificarea operatiilor marcate a esuat, rulez complet" in caplog.text


def test_conexiune_inchisa_de_gesto_cere_rulare(gesto, caplog):
    gesto.inchide_conexiunea = True

    assert main.has_operations_marked_for_export(gesto.url, "tokenFirma") is True
    assert "Pre-verificarea operatiilor marcate a esuat, rulez complet" in caplog.text


def test_gesto_care_nu_raspunde_la_timp_cere_rulare(gesto, monkeypatch, caplog):
    monkeypatch.setattr(main, "PRECHECK_TIMEOUT", 0.2)
    gesto.intarziere = 1

    assert main.has_operations_marked_for_export(gesto.url, "tokenFirma") is True
    assert "Pre-verificarea operatiilor marcate a esuat, rulez complet" in caplog.text


def test_pre_verificarea_trimite_tokenul_dat(gesto):
    main.has_operations_marked_for_export(gesto.url, "tokenFirma")

    assert [token for _, token in gesto.cereri] == ["tokenFirma"]


def test_niciun_raport_de_exportat_nu_cere_rulare(gesto):
    gesto.numar_rapoarte = 0

    assert main.has_reports_to_export(gesto.url, "tokenFirma") is False


def test_rapoarte_de_exportat_cer_rulare(gesto):
    gesto.numar_rapoarte = 3

    assert main.has_reports_to_export(gesto.url, "tokenFirma") is True


def test_pre_verificarea_rapoartelor_trimite_tokenul_dat_la_adresa_de_numarare(gesto):
    gesto.numar_rapoarte = 0

    main.has_reports_to_export(gesto.url, "tokenFirma")

    assert gesto.cereri == [(RAPOARTE_DE_EXPORTAT, "tokenFirma")]


def test_gesto_fara_endpointul_de_numarare_cere_rulare(gesto, caplog):
    # Gesto vechi: 404
    assert main.has_reports_to_export(gesto.url, "tokenFirma") is True
    assert "Pre-verificarea rapoartelor de exportat: Gesto a raspuns 404, rulez complet" in caplog.text


def test_raspuns_respins_la_numararea_rapoartelor_cere_rulare(gesto, caplog):
    gesto.numar_rapoarte = 0
    gesto.status = 500

    assert main.has_reports_to_export(gesto.url, "tokenFirma") is True
    assert "Gesto a raspuns 500, rulez complet" in caplog.text


def test_conexiune_inchisa_la_numararea_rapoartelor_cere_rulare(gesto, caplog):
    gesto.inchide_conexiunea = True

    assert main.has_reports_to_export(gesto.url, "tokenFirma") is True
    assert "Pre-verificarea rapoartelor de exportat a esuat, rulez complet" in caplog.text


def test_gesto_care_nu_numara_rapoartele_la_timp_cere_rulare(gesto, monkeypatch, caplog):
    monkeypatch.setattr(main, "PRECHECK_TIMEOUT", 0.2)
    gesto.numar_rapoarte = 0
    gesto.intarziere = 1

    assert main.has_reports_to_export(gesto.url, "tokenFirma") is True
    assert "Pre-verificarea rapoartelor de exportat a esuat, rulez complet" in caplog.text


def test_pre_verificarea_intreaba_Gesto_exact_ca_preluarea_operatiilor(gesto, monkeypatch):
    monkeypatch.setattr(main, "tokens", {"Andalusia": "tokenFirma"}, raising=False)
    monkeypatch.setattr(main, "logger", logging.getLogger("test_main"), raising=False)

    main.has_operations_marked_for_export(gesto.url, "tokenFirma")
    main.getGestoDocumentsMarkedForWinMentorExport(gesto.url, "Andalusia")

    pre_verificare, preluare = gesto.cereri

    assert pre_verificare == preluare


def test_doar_operatiile_marcate_cer_pre_verificare():
    opts = [("--markedForWinMentorExport", "1")]

    assert main.only_gesto_export_requested(opts) is True


def test_doar_rapoartele_de_exportat_cer_pre_verificare():
    opts = [("--exportWinMentorData", "1")]

    assert main.only_gesto_export_requested(opts) is True


def test_optiunile_care_nu_sunt_actiuni_nu_scot_rularea_din_pre_verificare():
    opts = [
        ("--markedForWinMentorExport", "1"),
        ("--branches", "Andalusia"),
        ("--verify", "0"),
        ("--workDate", "2026-12-21"),
        ("--days-ago", "100"),
    ]

    assert main.only_gesto_export_requested(opts) is True


@pytest.mark.parametrize("alta_actiune", [
    "--importAvize",
    "--importFacturiIntrare",
    "--exportReceptions",
    "--exportComenziGest",
])
def test_rularea_cu_alta_actiune_nu_se_pre_verifica(alta_actiune):
    opts = [("--markedForWinMentorExport", "1"), ("--exportWinMentorData", "1"), (alta_actiune, "1")]

    assert main.only_gesto_export_requested(opts) is False


def test_alta_actiune_oprita_cu_0_nu_scoate_rularea_din_pre_verificare():
    opts = [("--markedForWinMentorExport", "1"), ("--importAvize", "0")]

    assert main.only_gesto_export_requested(opts) is True


def test_operatiile_marcate_oprite_cu_0_nu_se_pre_verifica():
    opts = [("--markedForWinMentorExport", "0")]

    assert main.only_gesto_export_requested(opts) is False


class WinMentorPornit(Exception):
    pass


def ruleaza_main(monkeypatch, gesto, argv, docimpserver_pornit_la=None, construieste=False):
    """Ruleaza main() pe Gesto-ul local, cu tot ce atinge masina (COM, procese, config) inlocuit.

    Intoarce codul de iesire si cate WinMentor a incercat main() sa porneasca; un WinMentor
    nu se construieste de-adevarat, ci ridica WinMentorPornit, pe care main() il inghite."""
    config = {("gesto", "branches"): ["Andalusia"],
              ("gesto", "branches_monetare"): ["Andalusia"],
              ("gesto", "url"): gesto.url,
              ("winmentor", "companyName"): "Andalusia",
              ("winmentor", "firma"): "Andalusia",
              ("winmentor", "companyToken"): "tokenFirma",
              ("gesto", "daysDelta"): 7}
    porniri = []

    class WinMentorFals:
        def __init__(self, **kwargs):
            porniri.append(kwargs)

            if not construieste:
                raise WinMentorPornit()

        def sendNewProductsMail(self):
            pass

        sendPartnersMail = sendIncorrectWinMentorProductsMail = sendComenziWithProblemsMail = sendNewProductsMail

        def addProductSummary(self, report_data):
            return True

        def close(self):
            pass

        @staticmethod
        def killOrphanDocImpServers():
            pass

        @staticmethod
        def docImpServerStartedAt():
            return docimpserver_pornit_la

    monkeypatch.setattr(sys, "argv", ["main.py"] + argv)
    monkeypatch.setattr(util, "getCfgVal", lambda section, name, ret_type=None: config[(section, name)])
    monkeypatch.setattr(util, "getTokens", lambda: {"Andalusia": "tokenFirma"})
    monkeypatch.setattr(util, "setup_logging", lambda *args, **kwargs: None)
    monkeypatch.setattr(util, "newException", lambda e: None)
    monkeypatch.setattr(util, "run_timeout", lambda: 600)
    monkeypatch.setattr(main, "WinMentor", WinMentorFals)

    return main.main(), porniri


def test_fara_operatii_marcate_rularea_se_incheie_fara_sa_porneasca_WinMentor(gesto, monkeypatch):
    raspunde_cu(gesto, 0)

    exit_code, porniri = ruleaza_main(monkeypatch, gesto, ["--markedForWinMentorExport=1"])

    assert exit_code == settings.EXIT_OK
    assert porniri == []
    assert [path for path, _ in gesto.cereri] == [OPERATII_MARCATE]


def test_cu_operatii_marcate_rularea_porneste_WinMentor(gesto, monkeypatch):
    raspunde_cu(gesto, 2)

    exit_code, porniri = ruleaza_main(monkeypatch, gesto, ["--markedForWinMentorExport=1"])

    assert len(porniri) == 1


def test_fara_operatii_si_fara_rapoarte_rularea_se_incheie_fara_sa_porneasca_WinMentor(gesto, monkeypatch, caplog):
    raspunde_cu(gesto, 0)
    gesto.numar_rapoarte = 0

    with caplog.at_level(logging.INFO):
        exit_code, porniri = ruleaza_main(monkeypatch, gesto, ["--markedForWinMentorExport=1", "--exportWinMentorData=1"])

    assert exit_code == settings.EXIT_OK
    assert porniri == []
    assert [path for path, _ in gesto.cereri] == [OPERATII_MARCATE, RAPOARTE_DE_EXPORTAT]
    assert settings.NOTHING_TO_EXPORT in caplog.text
    assert settings.RUN_RESULT_EMPTY in caplog.text


def test_fara_operatii_dar_cu_rapoarte_rularea_porneste_WinMentor(gesto, monkeypatch):
    raspunde_cu(gesto, 0)
    gesto.numar_rapoarte = 2

    exit_code, porniri = ruleaza_main(monkeypatch, gesto, ["--markedForWinMentorExport=1", "--exportWinMentorData=1"])

    assert len(porniri) == 1


def test_cu_operatii_dar_fara_rapoarte_rularea_porneste_WinMentor_fara_sa_numere_rapoartele(gesto, monkeypatch):
    raspunde_cu(gesto, 2)
    gesto.numar_rapoarte = 0

    exit_code, porniri = ruleaza_main(monkeypatch, gesto, ["--markedForWinMentorExport=1", "--exportWinMentorData=1"])

    assert len(porniri) == 1
    assert [path for path, _ in gesto.cereri] == [OPERATII_MARCATE]


def test_fara_operatii_si_cu_gesto_fara_endpointul_de_numarare_rularea_porneste_WinMentor(gesto, monkeypatch):
    raspunde_cu(gesto, 0)

    exit_code, porniri = ruleaza_main(monkeypatch, gesto, ["--markedForWinMentorExport=1", "--exportWinMentorData=1"])

    assert len(porniri) == 1


def test_doar_rapoarte_fara_niciunul_de_exportat_se_incheie_fara_sa_porneasca_WinMentor(gesto, monkeypatch):
    gesto.numar_rapoarte = 0

    exit_code, porniri = ruleaza_main(monkeypatch, gesto, ["--exportWinMentorData=1"])

    assert exit_code == settings.EXIT_OK
    assert porniri == []
    assert [path for path, _ in gesto.cereri] == [RAPOARTE_DE_EXPORTAT]


def test_rapoartele_se_numara_cu_tokenul_firmei(gesto, monkeypatch):
    gesto.numar_rapoarte = 0

    ruleaza_main(monkeypatch, gesto, ["--exportWinMentorData=1"])

    assert gesto.cereri == [(RAPOARTE_DE_EXPORTAT, "tokenFirma")]


def test_rularea_cu_alta_actiune_porneste_WinMentor_fara_pre_verificare(gesto, monkeypatch):
    raspunde_cu(gesto, 0)
    gesto.numar_rapoarte = 0

    exit_code, porniri = ruleaza_main(
        monkeypatch, gesto, ["--markedForWinMentorExport=1", "--exportWinMentorData=1", "--importAvize=1"])

    assert len(porniri) == 1
    assert gesto.cereri == []


def jurnal_de_rulare_goala(folder, nume, de_cate_minute):
    cale = folder / nume
    cale.write_text("START\n{}\nEND\n{}\n".format(settings.NOTHING_TO_EXPORT, settings.TASK_FINISHED), encoding="utf-8")

    moment = (datetime.datetime.now() - datetime.timedelta(minutes=de_cate_minute)).timestamp()
    os.utime(cale, (moment, moment))

    return cale


def ruleaza_main_de_intretinere(monkeypatch, tmp_path, argv):
    config = {("gesto", "branches"): ["Andalusia"],
              ("gesto", "branches_monetare"): ["Andalusia"],
              ("gesto", "trace_folder"): str(tmp_path),
              ("winmentor", "companyName"): "Andalusia"}

    monkeypatch.setattr(sys, "argv", ["main.py"] + argv)
    monkeypatch.setattr(util, "getCfgVal", lambda section, name, ret_type=None: config[(section, name)])
    monkeypatch.setattr(util, "setup_logging", lambda *args, **kwargs: None)

    return main.main()


def test_intretinerea_sterge_rularile_goale_mai_vechi_de_pragul_dat(tmp_path, monkeypatch):
    veche = jurnal_de_rulare_goala(tmp_path, "2026_12_21__08_02.log", de_cate_minute=45)
    recenta = jurnal_de_rulare_goala(tmp_path, "2026_12_21__08_40.log", de_cate_minute=10)

    exit_code = ruleaza_main_de_intretinere(monkeypatch, tmp_path, ["--delete-empty-trace-files=1", "--minutes-ago=30"])

    assert exit_code == settings.EXIT_OK
    assert not veche.exists()
    assert recenta.exists()


def test_intretinerea_fara_prag_sterge_rularile_goale_mai_vechi_de_un_sfert_de_ora(tmp_path, monkeypatch):
    veche = jurnal_de_rulare_goala(tmp_path, "2026_12_21__08_02.log", de_cate_minute=30)
    recenta = jurnal_de_rulare_goala(tmp_path, "2026_12_21__08_40.log", de_cate_minute=10)

    exit_code = ruleaza_main_de_intretinere(monkeypatch, tmp_path, ["--delete-empty-trace-files=1"])

    assert exit_code == settings.EXIT_OK
    assert not veche.exists()
    assert recenta.exists()


def test_intretinerea_isi_scrie_jurnalul_cu_sufix_de_intretinere(tmp_path, monkeypatch):
    jurnale = []
    monkeypatch.setattr(sys, "argv", ["main.py", "--delete-empty-trace-files=1"])
    monkeypatch.setattr(util, "getCfgVal", lambda section, name, ret_type=None: {
        ("gesto", "branches"): ["Andalusia"],
        ("gesto", "branches_monetare"): ["Andalusia"],
        ("gesto", "trace_folder"): str(tmp_path),
        ("winmentor", "companyName"): "Andalusia"}[(section, name)])
    monkeypatch.setattr(util, "setup_logging", lambda *args, **kwargs: jurnale.append(kwargs.get("log_details")))

    main.main()

    # sufixul scoate jurnalul din cautarea watchdog-ului de rulari incheiate
    assert jurnale == [settings.MAINTENANCE_LOG_DETAILS]


def test_rularea_care_se_retrage_pentru_ca_DocImpServer_e_ocupat_isi_noteaza_marcajul(gesto, monkeypatch, caplog):
    pornit_acum_o_minute = datetime.datetime.now() - datetime.timedelta(minutes=1)

    with caplog.at_level(logging.INFO):
        exit_code, porniri = ruleaza_main(monkeypatch, gesto, ["--markedForWinMentorExport=1"],
                                          docimpserver_pornit_la=pornit_acum_o_minute)

    assert exit_code == settings.EXIT_OK
    assert porniri == []
    assert settings.DOC_IMP_SERVER_BUSY in caplog.text
    assert settings.DOC_IMP_SERVER_RUNNING not in caplog.text


def test_jobul_zilnic_de_intretinere_sterge_si_jurnalele_vechi_si_rularile_goale_ramase(tmp_path, monkeypatch):
    # un jurnal cu export, vechi de peste cele 100 de zile ale curatarii pe vechime
    veche_cu_export = tmp_path / "2026_08_01__10_00.log"
    veche_cu_export.write_text("START\nEND\n{}\n".format(settings.TASK_FINISHED), encoding="utf-8")
    acum_200_de_zile = (datetime.datetime.now() - datetime.timedelta(days=200)).timestamp()
    os.utime(veche_cu_export, (acum_200_de_zile, acum_200_de_zile))

    goala_ramasa = jurnal_de_rulare_goala(tmp_path, "2026_12_20__08_02.log", de_cate_minute=60 * 24)
    goala_recenta = jurnal_de_rulare_goala(tmp_path, "2026_12_21__17_50.log", de_cate_minute=10)
    cu_export_recenta = tmp_path / "2026_12_20__09_00.log"
    cu_export_recenta.write_text("START\n3 operations\nEND\n{}\n".format(settings.TASK_FINISHED), encoding="utf-8")

    exit_code = ruleaza_main_de_intretinere(monkeypatch, tmp_path,
                                            ["--delete-old-trace-files=1", "--delete-empty-trace-files=1"])

    assert exit_code == settings.EXIT_OK
    assert not veche_cu_export.exists()
    assert not goala_ramasa.exists()
    assert goala_recenta.exists()
    assert cu_export_recenta.exists()


def test_intretinerea_cu_fereastra_de_ore_ramane_la_ultima_zi(tmp_path, monkeypatch):
    din_ultima_zi = jurnal_de_rulare_goala(tmp_path, "2026_12_21__08_02.log", de_cate_minute=60 * 5)
    mai_veche = jurnal_de_rulare_goala(tmp_path, "2026_12_18__08_02.log", de_cate_minute=60 * 24 * 3)

    exit_code = ruleaza_main_de_intretinere(monkeypatch, tmp_path,
                                            ["--delete-empty-trace-files=1", "--hours-back=24"])

    assert exit_code == settings.EXIT_OK
    assert not din_ultima_zi.exists()
    assert mai_veche.exists()


def ruleaza_export_complet(monkeypatch, gesto, argv):
    return ruleaza_main(monkeypatch, gesto, argv, construieste=True)


def raport_gasit(gesto):
    gesto.raport = json.dumps({"report_id": 7, "report_data": {"data": "bonuri_de_consum"},
                               "remaining_reports": 0}).encode()


def test_pre_verificarea_fara_nimic_marcat_scrie_marcajul_de_rulare_goala(gesto, monkeypatch, caplog):
    raspunde_cu(gesto, 0)

    with caplog.at_level(logging.INFO):
        ruleaza_main(monkeypatch, gesto, ["--markedForWinMentorExport=1"])

    assert settings.NOTHING_TO_EXPORT in caplog.text


def test_rularea_completa_fara_operatii_si_fara_rapoarte_scrie_marcajul(gesto, monkeypatch, caplog):
    raspunde_cu(gesto, 0)

    with caplog.at_level(logging.INFO):
        exit_code, porniri = ruleaza_export_complet(
            monkeypatch, gesto, ["--markedForWinMentorExport=1", "--exportWinMentorData=1"])

    assert exit_code == settings.EXIT_OK
    assert len(porniri) == 1
    assert settings.NOTHING_TO_EXPORT in caplog.text


def test_operatia_marcata_dintre_pre_verificare_si_preluare_nu_mai_e_gasita_si_rularea_e_marcata(gesto, monkeypatch, caplog):
    # pre-verificarea vede o operatie, iar cand rularea o cere, ea a fost deja exportata
    gesto.operatii_succesive = [
        json.dumps({"range": {"totalRecords": 1}, "data": []}).encode(),
        json.dumps({"range": {"totalRecords": 0}, "data": []}).encode(),
    ]

    with caplog.at_level(logging.INFO):
        exit_code, porniri = ruleaza_export_complet(monkeypatch, gesto, ["--markedForWinMentorExport=1"])

    assert exit_code == settings.EXIT_OK
    assert len(porniri) == 1
    assert settings.NOTHING_TO_EXPORT in caplog.text


def test_rularea_cu_operatii_gasite_nu_e_marcata(gesto, monkeypatch, caplog):
    raspunde_cu(gesto, 2)

    with caplog.at_level(logging.INFO):
        ruleaza_export_complet(monkeypatch, gesto, ["--markedForWinMentorExport=1", "--exportWinMentorData=1"])

    assert settings.NOTHING_TO_EXPORT not in caplog.text


def test_rularea_cu_raport_gasit_nu_e_marcata(gesto, monkeypatch, caplog):
    raspunde_cu(gesto, 0)
    raport_gasit(gesto)

    with caplog.at_level(logging.INFO):
        exit_code, porniri = ruleaza_export_complet(
            monkeypatch, gesto, ["--markedForWinMentorExport=1", "--exportWinMentorData=1"])

    # rularea s-a terminat bine si raportul a fost exportat; fara asta, lipsa marcajului ar putea
    # veni dintr-o eroare, nu din faptul ca rularea a exportat ceva
    assert exit_code == settings.EXIT_OK
    assert "ret: True" in caplog.text
    assert settings.NOTHING_TO_EXPORT not in caplog.text


def test_rularea_la_care_gesto_a_respins_cererea_nu_e_marcata(gesto, monkeypatch, caplog):
    gesto.status = 500

    with caplog.at_level(logging.INFO):
        ruleaza_export_complet(monkeypatch, gesto, ["--markedForWinMentorExport=1", "--exportWinMentorData=1"])

    assert settings.NOTHING_TO_EXPORT not in caplog.text


def test_doar_exportul_din_Gesto_se_marcheaza_ca_rulare_goala():
    assert main.only_gesto_export_requested([("--markedForWinMentorExport", "1")]) is True
    assert main.only_gesto_export_requested([("--exportWinMentorData", "1")]) is True
    assert main.only_gesto_export_requested(
        [("--markedForWinMentorExport", "1"), ("--exportWinMentorData", "1"), ("--branches", "Andalusia")]) is True
    assert main.only_gesto_export_requested(
        [("--markedForWinMentorExport", "1"), ("--importAvize", "1")]) is False
    assert main.only_gesto_export_requested([("--branches", "Andalusia")]) is False


@pytest.mark.parametrize("rezultate_gesto, asteptat", [
    ([True], settings.RUN_RESULT_EMPTY),
    ([True, True], settings.RUN_RESULT_EMPTY),
    ([True, False], settings.RUN_RESULT_NOT_EMPTY),
    ([False, True], settings.RUN_RESULT_NOT_EMPTY),
    ([False], settings.RUN_RESULT_NOT_EMPTY),
    ([None, False], settings.RUN_RESULT_NOT_EMPTY),
    ([True, None], settings.RUN_RESULT_EMPTY),
    ([], None),
])
def test_rezultatul_rularii_e_gol_sau_nu_dupa_ce_a_gasit_in_Gesto(rezultate_gesto, asteptat):
    assert main.run_result(rezultate_gesto) == asteptat


def rezultat_scris(caplog):
    return [rezultat for rezultat in (settings.RUN_RESULT_EMPTY, settings.RUN_RESULT_NOT_EMPTY)
            for _ in range(caplog.text.count(rezultat))]


def test_pre_verificarea_fara_nimic_scrie_la_final_ca_rularea_e_goala(gesto, monkeypatch, caplog):
    raspunde_cu(gesto, 0)

    with caplog.at_level(logging.INFO):
        ruleaza_main(monkeypatch, gesto, ["--markedForWinMentorExport=1"])

    assert rezultat_scris(caplog) == [settings.RUN_RESULT_EMPTY]


def test_rularea_completa_fara_nimic_scrie_la_final_ca_e_goala(gesto, monkeypatch, caplog):
    raspunde_cu(gesto, 0)

    with caplog.at_level(logging.INFO):
        ruleaza_export_complet(monkeypatch, gesto, ["--markedForWinMentorExport=1", "--exportWinMentorData=1"])

    assert rezultat_scris(caplog) == [settings.RUN_RESULT_EMPTY]


def test_rularea_cu_raport_gasit_scrie_la_final_ca_nu_e_goala(gesto, monkeypatch, caplog):
    raspunde_cu(gesto, 0)
    raport_gasit(gesto)

    with caplog.at_level(logging.INFO):
        ruleaza_export_complet(monkeypatch, gesto, ["--markedForWinMentorExport=1", "--exportWinMentorData=1"])

    assert rezultat_scris(caplog) == [settings.RUN_RESULT_NOT_EMPTY]


def test_rularea_cu_operatii_gasite_scrie_la_final_ca_nu_e_goala(gesto, monkeypatch, caplog):
    raspunde_cu(gesto, 2)

    with caplog.at_level(logging.INFO):
        ruleaza_export_complet(monkeypatch, gesto, ["--markedForWinMentorExport=1", "--exportWinMentorData=1"])

    assert rezultat_scris(caplog) == [settings.RUN_RESULT_NOT_EMPTY]


def test_rularea_retrasa_pentru_DocImpServer_ocupat_scrie_ca_e_goala(gesto, monkeypatch, caplog):
    pornit_acum_o_minute = datetime.datetime.now() - datetime.timedelta(minutes=1)

    with caplog.at_level(logging.INFO):
        ruleaza_main(monkeypatch, gesto, ["--markedForWinMentorExport=1"],
                     docimpserver_pornit_la=pornit_acum_o_minute)

    assert rezultat_scris(caplog) == [settings.RUN_RESULT_EMPTY]


def test_rezultatul_e_ultimul_rand_de_substanta_inainte_de_inchiderea_rularii(gesto, monkeypatch, caplog):
    raspunde_cu(gesto, 0)

    with caplog.at_level(logging.INFO):
        ruleaza_export_complet(monkeypatch, gesto, ["--markedForWinMentorExport=1", "--exportWinMentorData=1"])

    mesaje = [record.getMessage() for record in caplog.records if record.name == "main"]

    # dupa rezultat vin doar liniile de inchidere din finally: END si durata
    assert mesaje[-3] == settings.RUN_RESULT_EMPTY
    assert mesaje[-2] == "END"
    assert mesaje[-1].startswith("<<< main() - duration")


def test_pre_verificarea_fara_operatii_si_fara_rapoarte_scrie_cate_un_marcaj_pentru_fiecare(gesto, monkeypatch, caplog):
    raspunde_cu(gesto, 0)
    gesto.numar_rapoarte = 0

    with caplog.at_level(logging.INFO):
        ruleaza_main(monkeypatch, gesto, ["--markedForWinMentorExport=1", "--exportWinMentorData=1"])

    assert settings.NOTHING_TO_EXPORT in caplog.text
    assert settings.NO_REPORTS_TO_EXPORT in caplog.text


def test_pre_verificarea_doar_a_rapoartelor_scrie_doar_marcajul_rapoartelor(gesto, monkeypatch, caplog):
    gesto.numar_rapoarte = 0

    with caplog.at_level(logging.INFO):
        ruleaza_main(monkeypatch, gesto, ["--exportWinMentorData=1"])

    assert settings.NO_REPORTS_TO_EXPORT in caplog.text
    assert settings.NOTHING_TO_EXPORT not in caplog.text


def test_pre_verificarea_doar_a_operatiilor_nu_scrie_marcajul_rapoartelor(gesto, monkeypatch, caplog):
    raspunde_cu(gesto, 0)

    with caplog.at_level(logging.INFO):
        ruleaza_main(monkeypatch, gesto, ["--markedForWinMentorExport=1"])

    assert settings.NOTHING_TO_EXPORT in caplog.text
    assert settings.NO_REPORTS_TO_EXPORT not in caplog.text


def test_rularea_completa_fara_operatii_si_fara_rapoarte_scrie_si_marcajul_rapoartelor(gesto, monkeypatch, caplog):
    raspunde_cu(gesto, 0)

    with caplog.at_level(logging.INFO):
        ruleaza_export_complet(monkeypatch, gesto, ["--markedForWinMentorExport=1", "--exportWinMentorData=1"])

    assert settings.NOTHING_TO_EXPORT in caplog.text
    assert settings.NO_REPORTS_TO_EXPORT in caplog.text


def test_rularea_cu_raport_gasit_nu_scrie_marcajul_rapoartelor(gesto, monkeypatch, caplog):
    raspunde_cu(gesto, 0)
    raport_gasit(gesto)

    with caplog.at_level(logging.INFO):
        ruleaza_export_complet(monkeypatch, gesto, ["--markedForWinMentorExport=1", "--exportWinMentorData=1"])

    assert settings.NO_REPORTS_TO_EXPORT not in caplog.text


def preia_operatiile(gesto, monkeypatch, operatii, server=None, firma="Andalusia"):
    """Ruleaza preluarea operatiilor marcate cu un WinMentor Andalusia real, cu Mentor simulat."""
    gesto.body = json.dumps({"range": {"totalRecords": len(operatii)}, "data": operatii}).encode()
    server = server or FakeDocImpServer()
    monkeypatch.setattr(main, "tokens", {"Andalusia": "tokenFirma"}, raising=False)
    monkeypatch.setattr(main, "logger", logging.getLogger("test_main"), raising=False)
    wm = andalusia(monkeypatch, server)
    wm.companyName = firma
    monkeypatch.setattr(main, "winmentor", wm, raising=False)

    main.getGestoDocumentsMarkedForWinMentorExport(gesto.url, "Andalusia")

    return server


def test_avizul_trimis_in_Mentor_e_confirmat_in_Gesto(gesto, monkeypatch):
    server = preia_operatiile(gesto, monkeypatch, [aviz(id=11)])

    assert len(server.documente) == 1
    assert gesto.puturi == ["/operations/11/exportedWinMentor/"]


def test_avizul_respins_de_Mentor_nu_e_confirmat_in_Gesto(gesto, monkeypatch):
    server = FakeDocImpServer(erori=("118;Cod articol inexistent",))

    preia_operatiile(gesto, monkeypatch, [aviz(id=11)], server)

    assert gesto.puturi == []


def test_tipul_necunoscut_nu_e_confirmat_si_nu_opreste_restul_rularii(gesto, monkeypatch, caplog):
    with caplog.at_level(logging.WARNING, logger="test_main"):
        preia_operatiile(gesto, monkeypatch, [{"id": 21, "type": "ceva_nou"}, aviz(id=22)])

    assert gesto.puturi == ["/operations/22/exportedWinMentor/"]
    assert "ceva_nou" in caplog.text


def test_avizul_la_alta_firma_nu_se_trimite_si_ramane_confirmat_ca_inainte(gesto, monkeypatch):
    server = preia_operatiile(gesto, monkeypatch, [aviz(id=11)], firma="Panemar morarit si panificatie SRL")

    assert server.documente == []
    assert gesto.puturi == ["/operations/11/exportedWinMentor/"]
