"""O ícone do app: cada PNG tem o tamanho que o manifest e as páginas prometem."""
import json
import os
import re
import struct

import pytest

RAIZ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static")


def _tamanho(caminho):
    with open(caminho, "rb") as f:
        cabeca = f.read(24)
    assert cabeca[:8] == b"\x89PNG\r\n\x1a\n", caminho
    return struct.unpack(">II", cabeca[16:24])


def _arquivo(url):
    assert url.startswith("/static/")
    return os.path.join(RAIZ, *url.split("?")[0].split("/")[2:])


def _manifest():
    with open(os.path.join(RAIZ, "manifest.webmanifest"), encoding="utf-8") as f:
        return json.load(f)


def test_os_icones_do_manifest_existem_no_tamanho_que_ele_diz():
    icones = _manifest()["icons"]
    for i in icones:
        assert "%dx%d" % _tamanho(_arquivo(i["src"])) == i["sizes"], i["src"]
        assert "?v=" in i["src"], "sem versão, o app instalado fica com o ícone velho"
    assert {(i["sizes"], i["purpose"]) for i in icones} == {
        (t, p) for t in ("192x192", "512x512") for p in ("any", "maskable")}


@pytest.mark.parametrize("pagina", ["login.html", "menu.html", "game.html"])
def test_a_pagina_aponta_os_icones_com_versao(pagina):
    with open(os.path.join(RAIZ, pagina), encoding="utf-8") as f:
        html = f.read()
    urls = dict(re.findall(r"/static/icons/([\w-]+\.png)\?v=(\w+)", html))
    assert set(urls) == {"apple-touch-icon.png", "favicon-32.png"}
    assert _tamanho(os.path.join(RAIZ, "icons", "apple-touch-icon.png")) == (180, 180)
    assert _tamanho(os.path.join(RAIZ, "icons", "favicon-32.png")) == (32, 32)
