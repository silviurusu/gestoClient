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

    def SetDocsData(self, linii):
        self.documente.append(linii)

    def TransferuriValide(self):
        return 0 if self.erori else 1

    def ImportaTransferuri(self):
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
    wm.gestiuni = {"SHOP_CITY": "Shop City", "PER": "Perisabile"}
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
        "branch": "Shop City",
        "simbolWinMentorDeliveryNote": "SHOP_CITY",
        "simbolWinMentorReception": "7",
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


def test_rebutul_andalusia_pleaca_ca_transfer_din_magazin_in_PER(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)

    assert wm.addNotaDiminuareStoc(operatie()) is True

    doc = document(server)
    assert doc["SimbolCarnet"] == "NTR_G"
    assert doc["GestDest"] == "PER"
    assert doc["Item_1"].startswith("EXT1;BUC;3;4.5;SHOP_CITY")


def test_rebutul_are_numarul_deplasat_cu_5_milioane_fata_de_retur(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)

    wm.addNotaDiminuareStoc(operatie(documentNo=1000005))

    assert document(server)["NrDoc"] == str(7 * 10000000 + 5000000 + 1000005)


def test_rebut_si_retur_cu_acelasi_numar_nu_se_ciocnesc(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)

    wm.addWorkOrderFromOperation(operatie(tip="return", documentNo=101703))
    wm.addNotaDiminuareStoc(operatie(tip="scrap", documentNo=101703))

    retur, rebut = (dict(l.split("=", 1) for l in doc if "=" in l) for doc in server.documente)
    assert retur["NrDoc"] == str(7 * 10000000 + 101703)
    assert rebut["NrDoc"] != retur["NrDoc"]


def test_rebutul_deja_in_mentor_nu_se_mai_trimite_si_e_dat_ca_exportat(monkeypatch):
    server = FakeDocImpServer()
    nr = 7 * 10000000 + 5000000 + 1000005
    wm = andalusia(monkeypatch, server, transferuri_existente=[nr])

    assert wm.addNotaDiminuareStoc(operatie(documentNo=1000005)) is True

    assert server.documente == []


def test_rebutul_respins_cu_203_documentul_exista_deja_e_dat_ca_exportat(monkeypatch):
    server = FakeDocImpServer(erori=("203;Documentul exista deja in baza de date",))
    wm = andalusia(monkeypatch, server)

    assert wm.addNotaDiminuareStoc(operatie()) is True


def test_rebutul_respins_de_mentor_intoarce_False_fara_exceptie(monkeypatch):
    server = FakeDocImpServer(erori=("118;Cod articol inexistent",))
    wm = andalusia(monkeypatch, server)

    assert wm.addNotaDiminuareStoc(operatie()) is False


def test_rebut_cu_produs_fara_cod_in_mentor_intoarce_False(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)
    monkeypatch.setattr(wm, "productsAreOK", lambda *args, **kwargs: False)

    assert wm.addNotaDiminuareStoc(operatie()) is False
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

    assert document(server)["Item_1"].startswith("EXT2;KG;1;8.000000")


def test_cantitatea_rebutului_se_trimite_pozitiva(monkeypatch):
    server = FakeDocImpServer()
    wm = andalusia(monkeypatch, server)
    item = {"code": "1", "winMentorCode": "P1", "qty": -3, "listPrice": 5.0}

    wm.addNotaDiminuareStoc(operatie(items=[item]))

    assert document(server)["Item_1"].startswith("EXT1;BUC;3;")
