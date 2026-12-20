"""
As telas de criar e editar (Nova campanha, Editar campanha, Importar, o Editar
do jogo e o guia) são a mesma mesa das outras telas: oficina.js e
tabuleiro-editores.css.

Servidor de capturar_telas.py com o motor verdadeiro, num navegador.
"""
import json
from pathlib import Path

import pytest

from tests.test_animacoes_navegador import CONTA_CAPITULOS, _cenas, _espiar, _terminar, abrir, app_no_ar  # noqa: F401

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture()
def celular(app_no_ar):  # noqa: F811
    from playwright.sync_api import sync_playwright

    url, nome, cap = app_no_ar
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        ctx = nav.new_context(viewport={"width": 390, "height": 844})
        ctx.add_init_script(cap._script_de_semente(nome, "pergaminho", cap.HISTORICO))
        pg = ctx.new_page()
        erros = []
        pg.on("pageerror", lambda e: erros.append(str(e)))
        yield pg, erros, url, nome
        nav.close()


def _preenchido(pg):
    pg.evaluate("() => { openWizard(); document.getElementById('wz-name').value = 'A Coroa Partida'; }")


# --- O gênero e as regras ----------------------------------------------------

def test_o_genero_se_escolhe_na_peca_e_a_placa_vira(abrir):  # noqa: F811
    pg, erros = abrir("/menu.html")
    _preenchido(pg)
    assert pg.locator("#wz-generos .of-hex").count() == 7
    assert pg.locator("#wz-generos .of-hex[aria-pressed='true']").count() == 1
    _espiar(pg, "virarPeca")
    _terminar(pg)
    pg.click("#wz-generos .of-hex[data-genero='horror']")
    assert pg.input_value("#wz-type") == "horror"
    assert pg.get_attribute("#wz-disco", "data-genero") == "horror"
    assert pg.get_attribute("#wz-generos .of-hex[data-genero='horror']", "aria-pressed") == "true"
    assert len(_cenas(pg)) == 1, "a peça da placa não virou"
    # A escolha das regras fica no select que o resto do código lê.
    pg.click("#wz-cartoes-regras .of-regra >> nth=1")
    assert pg.input_value("#wz-regras") != "dnd"
    assert not erros, erros[:3]


def test_o_peao_vai_para_a_casa_do_passo(abrir):  # noqa: F811
    pg, erros = abrir("/menu.html")
    _preenchido(pg)
    _espiar(pg, "pularCasa")
    pg.click("#wz-next-btn")
    _terminar(pg)
    assert pg.evaluate("() => wzStep") == 2
    assert len(_cenas(pg)) == 1
    peao, casa = pg.evaluate("""() => ['.of-peao', '.wz-step-dot.active span'].map(s => {
        const r = document.querySelector('#wizard-box ' + s).getBoundingClientRect(); return r.left + r.width / 2; })""")
    assert abs(peao - casa) < 2, (peao, casa)
    # Trocar a letra do tema muda a largura das casas: o peão acompanha.
    pg.evaluate("() => applyTheme('taverna')")
    pg.wait_for_timeout(900)
    peao, casa = pg.evaluate("""() => ['.of-peao', '.wz-step-dot.active span'].map(s => {
        const r = document.querySelector('#wizard-box ' + s).getBoundingClientRect(); return r.left + r.width / 2; })""")
    assert abs(peao - casa) < 2, (peao, casa)
    assert not erros, erros[:3]


def test_o_peao_acerta_a_casa_com_a_janela_ainda_abrindo(abrir):  # noqa: F811
    pg, erros = abrir("/menu.html")
    _preenchido(pg)
    pg.evaluate("() => wizardGoTo(3)")        # no meio do desdobrar
    pg.wait_for_timeout(50)
    _terminar(pg)
    peao, casa = pg.evaluate("""() => ['.of-peao', '.wz-step-dot.active span'].map(s => {
        const r = document.querySelector('#wizard-box ' + s).getBoundingClientRect(); return r.left + r.width / 2; })""")
    assert abs(peao - casa) < 2, (peao, casa)
    assert not erros, erros[:3]


# --- O elenco ----------------------------------------------------------------

def test_uma_ficha_aberta_por_vez_e_trocar_nao_perde_o_digitado(abrir):  # noqa: F811
    pg, erros = abrir("/menu.html", "desligadas")
    _preenchido(pg)
    pg.evaluate("() => wizardGoTo(2)")
    pg.click("#wz-chars-empty .of-vaga")          # a vaga vazia põe a primeira peça
    pg.locator("#cwc-body-0 input").first.fill("Torbin")
    pg.locator("#cwc-body-0 input").first.press("Tab")
    assert pg.inner_text("#wz-elenco .of-quem >> nth=0").startswith("T\nTorbin") or "Torbin" in pg.inner_text("#wz-elenco")
    pg.click(".of-elenco .of-mais")
    assert [pg.is_visible(f"#cwc-{i}") for i in range(2)] == [False, True]
    pg.click("#wz-elenco .of-quem >> nth=0")
    assert [pg.is_visible(f"#cwc-{i}") for i in range(2)] == [True, False]
    assert pg.locator("#cwc-body-0 input").first.input_value() == "Torbin"
    assert not erros, erros[:3]


# --- Importar ----------------------------------------------------------------

def test_importar_confere_o_json_antes_do_nome(abrir):  # noqa: F811
    pg, erros = abrir("/menu.html")
    pg.evaluate("() => openImportModal()")
    assert pg.is_disabled("#import-confirm-btn")
    assert "valido" not in pg.get_attribute("#import-conferido", "class")
    campo = pg.locator(".of-casa[data-casa='2'] textarea")
    campo.fill(json.dumps({"story_summary": "x", "characters": {"a": {"name": "A"}, "b": {"name": "B"}},
                           "locations": {"c": {"name": "C"}}, "events": [1, 2, 3]}))
    pg.wait_for_selector("#import-conferido.valido", timeout=3000)
    assert pg.locator("#import-conferido b").all_inner_texts() == ["2", "1", "3"]
    campo.fill("isto não é json")
    pg.wait_for_selector("#import-conferido:not(.valido)", timeout=3000)
    assert pg.is_disabled("#import-confirm-btn")
    assert not erros, erros[:3]


# --- O Editar do jogo --------------------------------------------------------

def test_o_editor_do_jogo_tem_o_tamanho_do_que_edita(abrir):  # noqa: F811
    pg, erros = abrir("/game.html", "desligadas")
    pg.wait_for_function("() => window._lastMem && window._lastMem.locations", timeout=15000)
    pg.evaluate("() => openEditModal('location', 'oakhaven', window._lastMem.locations[0])")
    caixa = pg.locator("#edit-overlay .edit-box").bounding_box()
    assert caixa["width"] < 1000 and caixa["height"] < 860, caixa
    # O desenho da placa acompanha o nome do lugar.
    antes = pg.inner_html("#edit-disco")
    pg.fill("#ef-name", "Forja de Cliviate")
    assert pg.inner_html("#edit-disco") != antes
    # Clicar fora fecha o pequeno...
    pg.mouse.click(8, 8)
    assert not pg.is_visible("#edit-overlay")
    # ... mas não a ficha em tela cheia, que perderia o que foi digitado.
    pg.evaluate("async () => { await openEditModal('character', 'helena', window._lastMem.characters.concat(window._lastMem.party).find(c => c.name === 'Helena')); }")
    caixa = pg.locator("#edit-overlay .edit-box").bounding_box()
    assert caixa["width"] > 1300, caixa
    pg.mouse.click(4, 4)
    assert pg.is_visible("#edit-overlay")
    assert not erros, erros[:3]


def test_registro_novo_nao_oferece_apagar_nem_mostra_chave(abrir):  # noqa: F811
    pg, erros = abrir("/game.html", "desligadas")
    for chamada, titulo in (("addNewLocation()", "Novo local"), ("addNewFlag()", "Nova observação"),
                            ("addNewCharacter()", "Novo personagem"), ("addNewDiaryEntry()", "Nova página")):
        pg.evaluate(f"async () => {{ await {chamada}; }}")
        pg.wait_for_selector("#edit-overlay:not(.hidden)", timeout=5000)
        assert pg.text_content("#edit-name") == titulo
        assert not pg.is_visible("#edit-del-btn"), titulo
        pg.evaluate("() => closeEditModal()")
    assert not erros, erros[:3]


# --- O guia ------------------------------------------------------------------

def test_guia_mostra_uma_secao_por_vez_com_indice(abrir):  # noqa: F811
    pg, erros = abrir("/game.html")
    pg.evaluate("() => openGuide()")
    _terminar(pg)
    casas = pg.locator("#guide-indice .guide-casa")
    assert casas.count() == pg.locator(".guide-sec").count() == 10
    assert pg.locator(".guide-sec:visible").count() == 1
    _espiar(pg, "virarPagina")
    pg.click("#guide-indice .guide-casa:has-text('Modo D&D')")
    assert pg.evaluate("() => document.querySelector('.guide-sec[open]').id") == "guide-dnd-sec"
    assert pg.locator(".guide-sec:visible").count() == 1
    assert [c[2] for c in _cenas(pg)] == [1]
    assert pg.locator(".guide-casa[aria-current]").count() == 1
    assert not erros, erros[:3]


def test_guia_no_celular_e_uma_sanfona(celular):
    pg, erros, url, _ = celular
    pg.goto(f"{url}/game.html", wait_until="networkidle")
    pg.evaluate("() => openGuide()")
    assert not pg.is_visible("#guide-indice")
    assert pg.locator(".guide-sec > summary:visible").count() == 10
    pg.click(".guide-sec > summary:has-text('Dicas rápidas')")
    pg.wait_for_function("() => document.querySelectorAll('.guide-sec[open]').length === 1"
                         " && document.querySelector('.guide-sec[open] summary').textContent.includes('Dicas')", timeout=3000)
    assert not erros, erros[:3]


# --- A barra de rolagem ------------------------------------------------------

def test_a_barra_de_rolagem_aparece_e_e_uma_so(app_no_ar):  # noqa: F811
    """
    A barra já foi da cor das linhas finas, e ninguém a via. O navegador de
    testes esconde as barras por padrão: por isso elas são ligadas aqui.
    """
    from playwright.sync_api import sync_playwright

    css = "".join(p.read_text(encoding="utf-8") for p in (RAIZ / "static" / "css").glob("*.css"))
    assert "scrollbar-color: var(--tb-linha)" not in css, "use a barra comum, de tabuleiro.css"
    assert "::-webkit-scrollbar-thumb { min-height: 48px; border: 2px solid transparent; border-radius: 5px; background: var(--tb-naval)" in css

    url, nome, cap = app_no_ar
    with sync_playwright() as pw:
        nav = pw.chromium.launch(ignore_default_args=["--hide-scrollbars"])
        ctx = nav.new_context(viewport={"width": 1366, "height": 700})
        ctx.add_init_script(cap._script_de_semente(nome, "pergaminho", cap.HISTORICO))
        pg = ctx.new_page()
        pg.goto(f"{url}/menu.html", wait_until="networkidle")
        pg.evaluate("() => openWizard()")
        assert pg.evaluate("() => { const c = document.querySelector('#wizard-box .of-corpo'); return c.scrollHeight > c.clientHeight; }")
        assert pg.evaluate("() => getComputedStyle(document.documentElement).overflowY") == "hidden", "a página de baixo rolaria"
        pg.evaluate("() => closeWizard()")
        assert pg.evaluate("() => getComputedStyle(document.documentElement).overflowY") != "hidden", "o menu ficou sem rolar"
        nav.close()


# --- O celular ---------------------------------------------------------------

def test_no_celular_nada_passa_da_largura(celular):
    """Os quatro passos do Editar campanha já estouraram a faixa de baixo."""
    pg, erros, url, nome = celular
    pg.goto(f"{url}/menu.html", wait_until="networkidle")
    sobra = """(raiz) => [...document.querySelectorAll(raiz + ' *')].filter(e => {
        const r = e.getBoundingClientRect();
        return r.width > 2 && !e.closest('.of-quens, .tb-so-leitor, svg') && (r.right > innerWidth + 1 || r.left < -1);
    }).slice(0, 5).map(e => e.className + ' ' + Math.round(e.getBoundingClientRect().right))"""
    pg.evaluate("(n) => openEditCampaign({stopPropagation(){}}, n)", nome)
    pg.wait_for_function("() => typeof edChars !== 'undefined' && edChars.length > 0", timeout=8000)
    for passo in (1, 2, 3, 4):
        pg.evaluate("(p) => editGoTo(p)", passo)
        pg.wait_for_timeout(120)
        assert pg.evaluate(sobra, "#edit-overlay") == [], f"passo {passo}"
    pg.evaluate("() => { closeEditOverlay(); openImportModal(); }")
    pg.wait_for_timeout(120)
    assert pg.evaluate(sobra, "#import-overlay") == []
    assert not erros, erros[:3]
