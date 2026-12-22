import datetime
import logging
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "settings")
django.setup()

import winmentor
from winmentor import WinMentor

ZI = datetime.datetime(2026, 12, 10, tzinfo=datetime.UTC)


class FakeDocImpServer:
    """DocImpServer-ul Andalusia: pastreaza documentele trimise si raspunde cu `erori` cand respinge."""

    def __init__(self, erori=None):
        self.erori = erori
        self.documente = []
        self.reglari = []

    def SetDocsData(self, linii):
        self.documente.append(linii)

    def TransferuriValide(self):
        return 0 if self.erori else 1

    def ImportaTransferuri(self):
        return 1

    def ReglareInventarValida(self, tip):
        return 0 if self.erori is not None else 1

    def ImportaReglareInventar(self, tip):
        self.reglari.append(tip)
        return 1

    def GetListaErori(self):
        return self.erori


def andalusia(monkeypatch, server=None, transferuri_existente=()):
    """WinMentor-ul real al Andalusia, cu luna deschisa, gestiunile si articolele din Mentor."""
    wm = object.__new__(WinMentor)
    wm.logger = logging.getLogger("test")
    wm.companyName = "Andalusia"
    wm._stat = server or FakeDocImpServer()
    wm.an, wm.luna = ZI.year, ZI.month
    wm.gestiuni = {"SHOP_CITY": "Shop City", "PER": "Perisabile", "IULIUS": "Iulius Mall"}
    wm.products = {
        "P1": {"CodExternIntern": "EXT1", "DenUM": "BUC", "PretReferinta": "4.5", "GestImplicita": "SHOP_CITY"},
        "P2": {"CodExternIntern": "EXT2", "DenUM": "KG", "PretReferinta": "", "GestImplicita": "SHOP_CITY"},
    }
    wm.transfers = {"10.12.2026": [str(nr) for nr in transferuri_existente]}
    wm.missingCodes = {}
    wm.allowMissingDefaultGest = []
    monkeypatch.setattr(winmentor.util, "getNextDocumentNumber", lambda tip: 1)
    monkeypatch.setattr(winmentor.settings, "HOME_URL", "", raising=False)
    monkeypatch.setattr(winmentor.util, "getCfgVal", lambda *args: "")
    monkeypatch.setattr(winmentor.util, "send_email", lambda *args, **kwargs: None)
    return wm


def operatie(tip="scrap", documentNo=1000005, items=None, **campuri):
    op = {
        "id": 1,
        "type": tip,
        "documentNo": documentNo,
        "documentDate": ZI.timestamp(),
        "operationDateHuman": "10/12/2026 00:00:00",
        "branch": "Shop City",
        "simbolWinMentorDeliveryNote": "SHOP_CITY",
        "simbolWinMentorReception": "7",
        "category": "nil",
        "details": "nil",
        "items": items if items is not None else [
            {"code": "1", "winMentorCode": "P1", "qty": 3, "listPrice": 5.0},
        ],
    }
    op.update(campuri)
    return op


def document(server):
    """Documentul trimis spre Mentor, ca dictionar cheie=valoare."""
    assert len(server.documente) == 1
    return dict(linie.split("=", 1) for linie in server.documente[0] if "=" in linie)


NR_REBUT = 7 * 10000000 + 5000000 + 1000005


def test_rebutul_andalusia_pleaca_ca_diminuare_DS_G_din_gestiunea_magazinului(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)

    assert wm.addNotaDiminuareStoc(operatie()) is True

    doc = document(server)
    assert doc["Tipdocument"] == "DIMINUARE DE STOC"
    assert doc["SimbolCarnet"] == "DS_G"
    assert doc["Operat"] == "D"
    assert doc["Item_1"] == "EXT1;BUC;3;SHOP_CITY;4.5;4.5"
    assert server.reglari == [0]


def test_rebutul_are_numarul_deplasat_cu_5_milioane(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)

    wm.addNotaDiminuareStoc(operatie(documentNo=1000005))

    doc = document(server)
    assert doc["SimbolCarnet"] == "DS_G"
    assert doc["NrDoc"] == str(NR_REBUT)


def test_rebutul_respins_cu_203_documentul_exista_deja_e_dat_ca_exportat(monkeypatch):
    server = FakeDocImpServer(erori=("203;Documentul exista deja in baza de date",))
    wm = andalusia(monkeypatch, server)

    assert wm.addNotaDiminuareStoc(operatie()) is True
    assert document(server)["SimbolCarnet"] == "DS_G"


def test_rebutul_respins_de_mentor_intoarce_False_fara_exceptie(monkeypatch):
    server = FakeDocImpServer(erori=("118;Cod articol inexistent",))
    wm = andalusia(monkeypatch, server)

    assert wm.addNotaDiminuareStoc(operatie()) is False
    assert document(server)["SimbolCarnet"] == "DS_G"


def test_rebutul_respins_fara_lista_de_erori_intoarce_False_fara_exceptie(monkeypatch):
    server = FakeDocImpServer(erori=())
    wm = andalusia(monkeypatch, server)

    assert wm.addNotaDiminuareStoc(operatie()) is False


def test_rebutul_respins_cu_o_eroare_care_doar_contine_203_intoarce_False(monkeypatch):
    server = FakeDocImpServer(erori=("1203;Alta eroare",))
    wm = andalusia(monkeypatch, server)

    assert wm.addNotaDiminuareStoc(operatie()) is False


def test_rebut_cu_produs_fara_cod_in_mentor_intoarce_False(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)
    item = {"code": "9", "winMentorCode": "NEEXISTENT", "qty": 1, "listPrice": 5.0}

    assert wm.addNotaDiminuareStoc(operatie(items=[item])) is False
    assert server.documente == []


def test_rebut_pe_magazin_fara_gestiune_in_mentor_intoarce_False(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)

    assert wm.addNotaDiminuareStoc(operatie(simbolWinMentorDeliveryNote="NECUNOSCUT")) is False
    assert server.documente == []


def test_rebutul_fara_produse_nu_trimite_nimic(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)

    assert wm.addNotaDiminuareStoc(operatie(items=[])) is True
    assert server.documente == []


def test_pretul_de_lista_din_gesto_tine_locul_pretului_de_referinta_lipsa(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)
    item = {"code": "2", "winMentorCode": "P2", "qty": 1, "listPrice": 8.0}

    wm.addNotaDiminuareStoc(operatie(items=[item]))

    assert document(server)["Item_1"].startswith("EXT2;KG;1;SHOP_CITY;8.000000")


def test_cantitatea_rebutului_se_trimite_pozitiva(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)
    item = {"code": "1", "winMentorCode": "P1", "qty": -3, "listPrice": 5.0}

    wm.addNotaDiminuareStoc(operatie(items=[item]))

    assert document(server)["Item_1"].startswith("EXT1;BUC;3;SHOP_CITY;")


def test_observatiile_rebutului_spun_tipul_detaliile_si_magazinul(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)

    wm.addNotaDiminuareStoc(operatie(details="Expirat"))

    assert document(server)["Observatii"] == "Rebut, Expirat, Shop City"


def test_returul_andalusia_pleaca_ca_diminuare_DS_G_din_gestiunea_magazinului(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)

    assert wm.addWorkOrderFromOperation(operatie(tip="return")) is True

    doc = document(server)
    assert doc["SimbolCarnet"] == "DS_G"
    assert doc["NrDoc"] == str(7 * 10000000 + 1000005)
    assert doc["Item_1"] == "EXT1;BUC;3;SHOP_CITY;4.5;4.5"
    assert doc["Observatii"] == "Retur, Shop City"
    assert server.reglari == [0]


def test_rebut_si_retur_cu_acelasi_numar_nu_se_ciocnesc(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)

    wm.addWorkOrderFromOperation(operatie(tip="return", documentNo=101703))
    wm.addNotaDiminuareStoc(operatie(tip="scrap", documentNo=101703))

    retur, rebut = (dict(l.split("=", 1) for l in doc if "=" in l) for doc in server.documente)
    assert retur["SimbolCarnet"] == rebut["SimbolCarnet"] == "DS_G"
    assert retur["NrDoc"] == str(7 * 10000000 + 101703)
    assert rebut["NrDoc"] != retur["NrDoc"]


def aviz(documentNo=1000011, destinatie="IULIUS", **campuri):
    """Aviz intre doua magazine: Gesto trimite simbolul WinMentor al magazinului destinatie."""
    return operatie(
        tip="deliveryNote",
        documentNo=documentNo,
        destination={"type": "company", "name": "Iulius Mall", "simbolWinMentorDeliveryNote": destinatie},
        **campuri,
    )


NR_AVIZ = 7 * 10000000 + 2000000 + 1000011


def test_avizul_pleaca_ca_transfer_NTA_G_din_magazinul_sursa_in_magazinul_destinatie(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)

    assert wm.addWorkOrderFromOperation(aviz()) is True

    doc = document(server)
    assert doc["SimbolCarnet"] == "NTA_G"
    assert doc["GestDest"] == "IULIUS"
    assert doc["Item_1"].startswith("EXT1;BUC;3;4.5;SHOP_CITY")


def test_avizul_are_numarul_deplasat_cu_2_milioane(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)

    wm.addWorkOrderFromOperation(aviz())

    assert document(server)["NrDoc"] == str(NR_AVIZ)


def test_aviz_retur_si_rebut_cu_acelasi_numar_nu_se_ciocnesc(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)

    wm.addWorkOrderFromOperation(aviz(documentNo=101703))
    wm.addWorkOrderFromOperation(operatie(tip="return", documentNo=101703))
    wm.addNotaDiminuareStoc(operatie(tip="scrap", documentNo=101703))

    numere = [dict(l.split("=", 1) for l in doc if "=" in l)["NrDoc"] for doc in server.documente]
    assert len(set(numere)) == 3


def test_avizul_deja_in_mentor_nu_se_mai_trimite_si_e_dat_ca_exportat(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server, transferuri_existente=[NR_AVIZ])

    assert wm.addWorkOrderFromOperation(aviz()) is True

    assert server.documente == []


def test_avizul_respins_cu_203_e_dat_ca_exportat(monkeypatch):
    server = FakeDocImpServer(erori=("203;Documentul exista deja in baza de date",))
    wm = andalusia(monkeypatch, server)

    assert wm.addWorkOrderFromOperation(aviz()) is True


def test_avizul_respins_de_mentor_intoarce_False_fara_exceptie(monkeypatch):
    server = FakeDocImpServer(erori=("118;Cod articol inexistent",))
    wm = andalusia(monkeypatch, server)

    assert wm.addWorkOrderFromOperation(aviz()) is False


def test_aviz_spre_o_firma_care_nu_e_locatie_intoarce_False_fara_mail(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)
    mailuri = []
    monkeypatch.setattr(winmentor.util, "send_email", lambda *args, **kwargs: mailuri.append(args))

    assert wm.addWorkOrderFromOperation(aviz(destinatie="nil")) is False

    assert server.documente == []
    assert mailuri == []


def test_aviz_fara_destinatie_in_JSON_intoarce_False(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)

    assert wm.addWorkOrderFromOperation(operatie(tip="deliveryNote")) is False
    assert server.documente == []


def test_aviz_spre_gestiune_negasita_in_mentor_intoarce_False(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)

    assert wm.addWorkOrderFromOperation(aviz(destinatie="NECUNOSCUT")) is False
    assert server.documente == []


def test_aviz_catre_acelasi_magazin_intoarce_False(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)

    assert wm.addWorkOrderFromOperation(aviz(destinatie="SHOP_CITY")) is False
    assert server.documente == []


def test_avizul_fara_produse_nu_trimite_nimic(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)

    assert wm.addWorkOrderFromOperation(aviz(items=[])) is True
    assert server.documente == []


def test_aviz_cu_produs_fara_cod_in_mentor_intoarce_False(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)
    item = {"code": "9", "winMentorCode": "NEEXISTENT", "qty": 1, "listPrice": 5.0}

    assert wm.addWorkOrderFromOperation(aviz(items=[item])) is False
    assert server.documente == []
