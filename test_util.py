import subprocess

import pytest

import util


def test_versiunea_clientului_e_commitul_din_git(monkeypatch):
    monkeypatch.setattr(util.subprocess, "check_output", lambda *args, **kwargs: b"ce63c9c-dirty\n")

    assert util.client_version() == "ce63c9c-dirty"


def test_versiunea_clientului_fara_git_e_necunoscuta(monkeypatch):
    def fara_git(*args, **kwargs):
        raise FileNotFoundError("git")

    monkeypatch.setattr(util.subprocess, "check_output", fara_git)

    assert util.client_version() == "necunoscuta"


def test_versiunea_clientului_in_afara_unui_repo_e_necunoscuta(monkeypatch):
    def nu_e_repo(*args, **kwargs):
        raise subprocess.CalledProcessError(128, "git")

    monkeypatch.setattr(util.subprocess, "check_output", nu_e_repo)

    assert util.client_version() == "necunoscuta"


def test_cererile_spre_gesto_poarta_varianta_si_versiunea_in_user_agent():
    assert util.SESSION.headers["User-Agent"] == "gestoClient-Enterprise/{}".format(util.CLIENT_VERSION)


@pytest.fixture
def gesto_http(monkeypatch):
    """Un server HTTP local care raspunde cu statusurile date, pe rand; ultimul se repeta."""
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    asteptari = []
    monkeypatch.setattr("urllib3.util.retry.time.sleep", asteptari.append)

    statusuri, cereri = [], []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            cereri.append(self.rfile.read(int(self.headers["Content-Length"])))
            status = statusuri.pop(0) if len(statusuri) > 1 else statusuri[0]
            if status is None:
                # operatia a ajuns la server, dar raspunsul se pierde
                self.close_connection = True
                return
            self.send_response(status)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def trimite(*raspunsuri):
        statusuri[:] = raspunsuri
        url = "http://127.0.0.1:{}/importOperation/".format(server.server_port)
        return util.SESSION.post(url, data="aviz", timeout=5).status_code

    yield trimite, cereri, asteptari

    server.shutdown()
    server.server_close()


def test_429_asteapta_si_retrimite_aceeasi_operatie(gesto_http):
    trimite, cereri, asteptari = gesto_http

    assert trimite(429, 429, 200) == 200
    assert cereri == [b"aviz"] * 3
    assert sum(asteptari) > 0


def test_429_repetat_se_opreste_dupa_plafon(gesto_http):
    trimite, cereri, asteptari = gesto_http

    # raspunsul 429 ajunge la apelant, care il trateaza ca pe orice raspuns diferit de 200
    assert trimite(429) == 429
    assert len(cereri) == 1 + util.RATE_LIMIT_RETRIES
    assert 30 < sum(asteptari) < 60


@pytest.mark.parametrize("status", [500, 502, 503, 504])
def test_erorile_de_server_nu_se_retrimit(gesto_http, status):
    # operatia poate fi deja inregistrata in Gesto, deci o retrimitere ar putea-o dubla
    trimite, cereri, _ = gesto_http

    assert trimite(status) == status
    assert len(cereri) == 1


def test_raspunsul_pierdut_dupa_trimitere_nu_se_retrimite(gesto_http):
    trimite, cereri, _ = gesto_http

    with pytest.raises(util.requests.exceptions.ConnectionError):
        trimite(None)

    assert len(cereri) == 1
