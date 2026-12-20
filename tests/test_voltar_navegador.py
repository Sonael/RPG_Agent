"""
test_voltar_navegador.py

O botão de voltar do Android (static/js/voltar.js). Quem abria o mapa e
tocava em voltar ia parar no menu, porque toda tela do jogo é uma camada na
mesma página e o navegador não sabia dela. Voltar fecha a tela de cima.

Depende do Playwright, que não está em requirements-dev.txt. Sem ele o arquivo
é pulado.
"""
import copy
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent

pytest.importorskip("playwright.sync_api", reason="Playwright não instalado")

sys.path.insert(0, str(RAIZ / "scripts"))

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def app_no_ar():
    import capturar_telas as cap

    campanha = json.loads((RAIZ / "scripts" / "temp.json").read_text(encoding="utf-8"))
    nome = campanha.get("name") or "Crônicas de Oakhaven"
    campanha["name"] = nome
    url, parar = cap._subir_servidor(campanha, nome)
    try:
        yield url, nome, cap
    finally:
        parar()


@pytest.fixture
def celular(app_no_ar):
    from playwright.sync_api import sync_playwright
    import requests

    url, nome, cap = app_no_ar
    with sync_playwright() as pw:
        nav = pw.chromium.launch()

        def abrir(pagina="game.html", estado=None):
            requests.post(f"{url}/__estado", json=copy.deepcopy(estado or {}), timeout=10)
            ctx = nav.new_context(viewport={"width": 375, "height": 812}, is_mobile=True, has_touch=True)
            ctx.add_init_script(cap._script_de_semente(nome, "pergaminho", cap.HISTORICO))
            pg = ctx.new_page()
            pg.erros = []
            pg.on("pageerror", lambda e: pg.erros.append(str(e)))
            # O menu antes: é para lá que o voltar levava.
            pg.goto(f"{url}/menu.html", wait_until="networkidle")
            if pagina != "menu.html":
                pg.goto(f"{url}/{pagina}", wait_until="networkidle")
            pg.wait_for_timeout(300)
            return pg

        yield abrir
        nav.close()


def _voltar(pg):
    """O botão do aparelho: history.back(), sem esperar carregar página."""
    pg.wait_for_timeout(250)
    pg.evaluate("() => { history.back(); }")
    pg.wait_for_timeout(450)


def _camada(pg):
    return pg.evaluate("() => (history.state && history.state.camada) || 0")


def _aberta(pg, id_):
    return pg.evaluate("(i) => { const e = document.getElementById(i); return !!e && !e.classList.contains('hidden'); }", id_)


def _abrir(pg, chamada, id_):
    pg.evaluate(f"() => {{ {chamada}; }}")
    pg.wait_for_function("(i) => { const e = document.getElementById(i); return e && !e.classList.contains('hidden'); }",
                         arg=id_, timeout=8000)


TELAS = [
    ("window.Mapa._abrir()", "mapa-overlay"),
    ("window.Inventory._abrir()", "inventory-overlay"),
    ("window.Missoes._abrir()", "missoes-overlay"),
    ("window.Diario._abrir()", "diario-overlay"),
    ("window.Elenco._abrir()", "elenco-overlay"),
    ("window.Grupo._abrir()", "grupo-overlay"),
    ("window.Herois._abrir()", "heroi-overlay"),
    ("window.Grimoire._abrir()", "grimoire-overlay"),
    ("window.Mundo._abrir()", "mundo-overlay"),
    ("openGuide()", "guide-overlay"),
]


@pytest.mark.parametrize("chamada, id_", TELAS, ids=[t[1] for t in TELAS])
def test_voltar_fecha_a_tela_e_fica_na_conversa(celular, chamada, id_):
    pg = celular()
    _abrir(pg, chamada, id_)
    _voltar(pg)
    assert pg.url.endswith("/game.html"), "voltar saiu da partida"
    assert not _aberta(pg, id_)
    assert pg.locator("#chat-input").is_visible()
    assert not pg.erros, pg.erros[:3]


def test_fechar_no_x_nao_deixa_um_voltar_morto(celular):
    pg = celular()
    for _ in range(3):
        _abrir(pg, "window.Mapa._abrir()", "mapa-overlay")
        pg.wait_for_timeout(250)
        assert _camada(pg) == 1
        pg.locator("#mapa-overlay .lcl-close").click()
        pg.wait_for_timeout(400)
        assert _camada(pg) == 0
    assert pg.url.endswith("/game.html")
    # Sem nada aberto, voltar continua saindo da partida.
    _voltar(pg)
    pg.wait_for_url("**/menu.html", timeout=8000)


def test_uma_tela_de_cada_vez(celular):
    pg = celular()
    _abrir(pg, "window.Mapa._abrir()", "mapa-overlay")
    pg.wait_for_timeout(250)
    pg.evaluate("() => { window._resposta = null; showConfirm('Apagar?', 'x').then(v => { window._resposta = v; }); }")
    pg.wait_for_timeout(250)
    _voltar(pg)
    assert not _aberta(pg, "dialog-overlay") and _aberta(pg, "mapa-overlay")
    assert pg.evaluate("() => window._resposta") is False, "voltar numa pergunta é desistir"
    _voltar(pg)
    assert not _aberta(pg, "mapa-overlay") and pg.url.endswith("/game.html")


def test_painel_lateral_e_configuracoes(celular):
    pg = celular()
    pg.evaluate("() => toggleSidebar()")
    _voltar(pg)
    assert not pg.evaluate("() => document.getElementById('sidebar').classList.contains('active')")
    pg.evaluate("() => toggleSettingsPanel()")
    pg.wait_for_selector("#settings-panel.open", timeout=8000)
    _voltar(pg)
    assert not pg.evaluate("() => document.getElementById('settings-panel').classList.contains('open')")
    assert pg.url.endswith("/game.html")


def test_no_combate_desiste_da_escolha_e_depois_pausa(celular, app_no_ar):
    pg = celular(estado=app_no_ar[2].COMBATE_MAGIAS)
    pg.wait_for_selector("#combat-overlay:not(.hidden) .cbt-card", timeout=8000)
    pg.click("#cbt-buttons button:has-text('Habilidade')")
    _voltar(pg)
    assert not _aberta(pg, "cbt-targets") and _aberta(pg, "combat-overlay")
    _voltar(pg)
    assert not _aberta(pg, "combat-overlay") and pg.url.endswith("/game.html")
    assert not pg.erros, pg.erros[:3]


def test_recarregar_com_a_tela_aberta(celular):
    pg = celular()
    _abrir(pg, "window.Mapa._abrir()", "mapa-overlay")
    pg.wait_for_timeout(250)
    pg.reload(wait_until="networkidle")
    pg.wait_for_timeout(500)
    assert _camada(pg) == 0 and pg.url.endswith("/game.html")


def test_voltar_logo_depois_de_abrir(celular):
    """A entrada no histórico não pode esperar temporizador: o toque vem logo."""
    pg = celular()
    pg.evaluate("() => { toggleSidebar(); return new Promise(r => setTimeout(() => { history.back(); r(); }, 0)); }")
    pg.wait_for_timeout(500)
    assert pg.url.endswith("/game.html")
    assert not pg.evaluate("() => document.getElementById('sidebar').classList.contains('active')")


@pytest.mark.parametrize("pagina", ["game.html", "menu.html"])
def test_toda_tela_da_pagina_fecha_com_o_voltar(celular, pagina):
    """Tela nova sem um ✕ que o voltar.js conheça reprova aqui. As telas são
    abertas pela classe, sem o servidor: o que se confere é o caminho de volta."""
    pg = celular(pagina)
    ids = pg.evaluate("""() => [...document.querySelectorAll('[id$="-overlay"]')].map(e => e.id)
        .filter(i => !['loading-overlay', 'sidebar-overlay', 'cbt-end-overlay'].includes(i))""")
    assert len(ids) >= (18 if pagina == "game.html" else 5), ids
    presas = []
    for id_ in ids:
        pg.evaluate("(i) => document.getElementById(i).classList.remove('hidden')", id_)
        _voltar(pg)
        assert pg.url.endswith(f"/{pagina}"), f"{id_}: voltar saiu da página"
        if _aberta(pg, id_):
            presas.append(id_)
            pg.evaluate("(i) => document.getElementById(i).classList.add('hidden')", id_)
            pg.wait_for_timeout(300)
    assert not presas
    assert not pg.erros, pg.erros[:3]


def test_com_as_animacoes_ligadas(celular):
    """A cópia da tela que sai tem o mesmo id e não pode contar como aberta."""
    pg = celular()
    pg.evaluate("() => applyAnimacoes('ligadas')")
    assert pg.evaluate("() => animacoesLigadas()")
    for _ in range(2):
        _abrir(pg, "window.Mapa._abrir()", "mapa-overlay")
        pg.wait_for_timeout(250)
        assert _camada(pg) == 1
        pg.evaluate("() => { history.back(); }")
        pg.wait_for_function("() => document.getElementById('mapa-overlay').classList.contains('hidden')", timeout=8000)
    pg.wait_for_timeout(500)
    assert _camada(pg) == 0 and pg.url.endswith("/game.html")


def test_uma_tela_no_lugar_da_outra_nao_soma_entradas(celular):
    pg = celular()
    _abrir(pg, "window.Mapa._abrir()", "mapa-overlay")
    pg.evaluate("() => { window.Mapa._fechar(); }")
    _abrir(pg, "window.Diario._abrir()", "diario-overlay")
    pg.wait_for_timeout(400)
    assert _camada(pg) == 1
    _voltar(pg)
    assert not _aberta(pg, "diario-overlay") and pg.url.endswith("/game.html")


def test_no_assistente_volta_um_passo_por_vez(celular):
    pg = celular("menu.html")
    _abrir(pg, "openWizard()", "wizard-overlay")
    pg.wait_for_timeout(250)
    pg.evaluate("() => wzPassoVirando(2)")
    pg.wait_for_timeout(600)
    _voltar(pg)
    assert _aberta(pg, "wizard-overlay") and pg.evaluate("() => wzStep") == 1
    _voltar(pg)
    assert not _aberta(pg, "wizard-overlay") and pg.url.endswith("/menu.html")
    assert not pg.erros, pg.erros[:3]


def test_sair_da_partida_chega_ao_menu(celular):
    """A confirmação fecha (e mexe no histórico) logo antes de a página ir embora."""
    pg = celular()
    pg.evaluate("() => { customBackToMenu(); }")
    pg.wait_for_function("() => !document.getElementById('dialog-overlay').classList.contains('hidden')", timeout=8000)
    pg.wait_for_timeout(250)
    pg.locator("#dialog-buttons button").last.click()
    pg.wait_for_url("**/menu.html", timeout=15000)
