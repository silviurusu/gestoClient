import subprocess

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
