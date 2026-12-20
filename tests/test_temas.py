"""
test_temas.py

As mesas do jogo (scripts/gerar_temas.py -> static/css/temas.css).

Um tema mora em quatro lugares: o gerador, a lista das configurações
(THEMES, utils.js), o jeito de chegar e o material dele (animacoes.js) e a
galeria de capturas. Aqui se prova que os quatro falam dos mesmos temas, que o
CSS é o que o gerador escreve, e que todo texto se lê em cima de todo fundo.

Como cada tela fica em cada tema é com tests/test_temas_das_telas_navegador.py.
"""
import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))

import gerar_temas as g  # noqa: E402

PADRAO = "pergaminho"          # o Tabuleiro: mora em tabuleiro.css, não é gerado
GERADOS = [t["id"] for t in g.TEMAS]


def _ler(caminho):
    return (RAIZ / caminho).read_text(encoding="utf-8")


def _trecho(texto, abre, fecha):
    i = texto.index(abre)
    return texto[i:texto.index(fecha, i)]


def _ids_das_configuracoes():
    return re.findall(r"\{ id: '([^']+)'", _trecho(_ler("static/js/utils.js"), "const THEMES = [", "];"))


def test_o_css_e_o_que_o_gerador_escreve(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "argv", ["gerar_temas.py", "--conferir"])
    assert g.principal() == 0, "rode python scripts/gerar_temas.py"
    # E a conferência percebe um arquivo mexido à mão.
    velho = tmp_path / "temas.css"
    velho.write_text(g.gerar() + "\n.x { color: red; }\n", encoding="utf-8")
    monkeypatch.setattr(g, "SAIDA", velho)
    assert g.principal() == 1


def test_todos_os_lugares_conhecem_os_mesmos_temas():
    todos = {PADRAO, *GERADOS}
    assert len(GERADOS) == len(set(GERADOS)) == len(todos) - 1
    lista = _ids_das_configuracoes()
    assert lista[0] == PADRAO and set(lista) == todos and len(lista) == len(todos)

    anim = _ler("static/js/animacoes.js")
    chegada = re.findall(r"^    '([a-z-]+)':", _trecho(anim, "const CHEGADA_DO_TEMA = {", "\n  };"), re.M)
    materia = re.findall(r"^    '([a-z-]+)':", _trecho(anim, "const MATERIA = {", "\n  };"), re.M)
    assert set(chegada) == todos, "tema sem jeito próprio de chegar"
    assert set(materia) == todos, "tema sem material (as partículas)"

    galeria = re.findall(r'"([a-z-]+)"', _trecho(_ler("scripts/capturar_telas.py"), "\nTEMAS = [", "]"))
    assert set(galeria) == todos


def test_os_nomes_nas_configuracoes_nao_se_repetem():
    bloco = _trecho(_ler("static/js/utils.js"), "const THEMES = [", "];")
    for campo in ("label", "desc"):
        nomes = re.findall(campo + r":\s*'([^']+)'", bloco)
        assert len(nomes) == len(set(nomes)) == len(GERADOS) + 1


@pytest.mark.parametrize("tema", g.TEMAS, ids=GERADOS)
def test_todo_texto_se_le_em_todo_fundo(tema):
    assert g.conferir_contraste(tema) == []


def test_o_contraste_reprova_cor_ruim():
    ruim = {**g.TEMAS[0], "tinta": g.TEMAS[0]["papel"]}
    assert any(par.startswith("tinta sobre papel") for par, _ in g.conferir_contraste(ruim))


def test_todo_tema_troca_os_mesmos_tokens():
    css = g.gerar()
    tokens = {}
    for t in GERADOS:
        regra = re.search(r':root\[data-theme="' + t + r'"\][^{]*\{(.*?)\}', css, re.S) \
            or re.search(r'\[data-theme="' + t + r'"\][^{]*\{(.*?)\}', css, re.S)
        assert regra, t
        tokens[t] = set(re.findall(r"(--tb-[a-z0-9-]+)\s*:", regra.group(1)))
    completo = set.union(*tokens.values())
    assert len(completo) > 12
    assert {t: sorted(completo - v) for t, v in tokens.items() if completo - v} == {}


@pytest.mark.parametrize("pagina", ["login.html", "menu.html", "game.html"])
def test_as_paginas_carregam_os_temas_depois_do_tabuleiro(pagina):
    html = _ler(f"static/{pagina}")
    folhas = re.findall(r'href="[^"]*/css/([a-z-]+)\.css', html)
    assert folhas.index("temas") > folhas.index("tabuleiro")
    assert "/js/animacoes.js" in html and "animacoes" in folhas
