"""
test_celular_navegador.py

O que só aparece com o dedo e o teclado do celular (360 px de largura, toque):
Enviar no primeiro toque, o teclado que não deixa vão nem esconde o campo, uma
barra de rolagem só, e o painel dos dardos sem cobrir o título.

O teclado é imitado encolhendo a janela, que é o que o Android faz com
`interactive-widget=resizes-content`. Depende do Playwright.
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

LARGURA, ALTURA, COM_TECLADO = 360, 723, 430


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
    import requests
    from playwright.sync_api import sync_playwright
    url, nome, cap = app_no_ar
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        ctx = nav.new_context(viewport={"width": LARGURA, "height": ALTURA}, device_scale_factor=2.5, is_mobile=True, has_touch=True)
        ctx.add_init_script(cap._script_de_semente(nome, "taverna", cap.HISTORICO))
        pg = ctx.new_page()
        pg.erros = []
        pg.on("pageerror", lambda e: pg.erros.append(str(e)))
        pg.url_base, pg.cap = url, cap
        pg.dedo = ctx.new_cdp_session(pg)

        def jogo(estado=None):
            requests.post(f"{url}/__estado", json=estado or {}, timeout=10)
            pg.goto(f"{url}/game.html", wait_until="networkidle")
        pg.jogo = jogo
        yield pg
        nav.close()
        assert not pg.erros, pg.erros[:3]


def _teclado(pg, aberto):
    pg.set_viewport_size({"width": LARGURA, "height": COM_TECLADO if aberto else ALTURA})
    pg.wait_for_function("h => innerHeight === h", arg=COM_TECLADO if aberto else ALTURA)


def _caixa(pg, sel):
    return pg.evaluate("s => { const r = document.querySelector(s).getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height, fim: r.bottom }; }", sel)


def test_enviar_vale_no_primeiro_toque(celular):
    """O teclado desce entre encostar e soltar o dedo, o botão sai do lugar, e o
    toque não virava clique: era preciso tocar outra vez."""
    pg = celular
    falas = []
    pg.route("**/api/chat", lambda r: (falas.append(r.request.post_data_json["message"]),
                                       r.fulfill(status=200, content_type="text/event-stream", body='data: {"type": "done"}\n\n')))
    pg.jogo()
    pg.locator("#chat-input").tap()
    _teclado(pg, True)
    pg.wait_for_function("() => document.documentElement.classList.contains('teclado-aberto')")
    campo = _caixa(pg, "#input-area")
    assert COM_TECLADO - 40 < campo["fim"] <= COM_TECLADO + 1, "o campo fica colado no teclado"
    pg.fill("#chat-input", "Abro a porta.")
    b = _caixa(pg, "#send-btn")
    ponto = {"x": b["x"] + b["w"] / 2, "y": b["y"] + b["h"] / 2}
    pg.dedo.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [ponto]})
    _teclado(pg, False)
    pg.wait_for_function("y => document.getElementById('send-btn').getBoundingClientRect().y > y", arg=b["fim"], timeout=4000)   # saiu do lugar
    pg.dedo.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    pg.wait_for_function("() => document.getElementById('chat-input').value === ''", timeout=4000)
    pg.wait_for_timeout(300)
    assert falas == ["Abro a porta."], "uma vez, e só uma"
    # Acabada a resposta, o teclado não volta por cima dela.
    assert pg.evaluate("() => document.activeElement.id") != "chat-input"

    # O toque comum também manda uma vez só; arrastar o dedo para fora, nenhuma.
    pg.fill("#chat-input", "Entro.")
    pg.locator("#send-btn").tap()
    pg.wait_for_timeout(400)
    assert falas == ["Abro a porta.", "Entro."]
    pg.fill("#chat-input", "Saio.")
    b = _caixa(pg, "#send-btn")
    pg.dedo.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": b["x"] + 20, "y": b["y"] + 20}]})
    pg.dedo.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": b["x"] - 120, "y": b["y"] - 90}]})
    pg.dedo.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    pg.wait_for_timeout(300)
    assert len(falas) == 2


def test_a_barra_de_baixo_nao_volta_antes_de_o_teclado_descer(celular):
    pg = celular
    pg.jogo()
    pg.locator("#chat-input").tap()
    _teclado(pg, True)
    pg.wait_for_function("() => document.documentElement.classList.contains('teclado-aberto')")
    antes = _caixa(pg, "#send-btn")
    pg.evaluate("() => document.activeElement.blur()")
    pg.wait_for_timeout(80)
    assert _caixa(pg, "#send-btn") == antes
    _teclado(pg, False)
    pg.wait_for_function("() => !document.documentElement.classList.contains('teclado-aberto')")
    assert pg.locator(".barra-inferior").is_visible()


def test_a_missao_rapida_nao_deixa_vao_com_o_teclado_aberto(celular):
    pg = celular
    pg.goto(f"{pg.url_base}/menu.html", wait_until="networkidle")
    pg.evaluate("() => { window._chaveQueFalta = () => null; Rapida.abrir(); }")
    ideia = pg.locator(".mr-pedir textarea")
    ideia.scroll_into_view_if_needed()
    ideia.tap()
    _teclado(pg, True)
    ideia.scroll_into_view_if_needed()
    assert _caixa(pg, "#rapida-overlay .of-mesa")["y"] == 0
    assert _caixa(pg, "#rapida-overlay .of-mesa")["fim"] <= COM_TECLADO + 1
    c = _caixa(pg, ".mr-pedir textarea")
    assert c["y"] > 0 and c["fim"] <= COM_TECLADO
    assert pg.evaluate("([x, y]) => document.elementFromPoint(x, y)?.tagName", [c["x"] + 30, c["fim"] - 8]) == "TEXTAREA", "nada por cima do campo"
    # Mesmo onde só a área visível encolhe (iPhone), a janela fica presa no alto.
    _teclado(pg, False)
    pg.evaluate("() => document.documentElement.style.setProperty('--app-height', '430px')")
    assert _caixa(pg, "#rapida-overlay .of-mesa")["y"] == 0


def _barras(pg):
    """Quem rola na vertical dentro da tela de combate, e quanto cada barra toma."""
    return pg.evaluate("""() => [...document.querySelectorAll('html, body, #combat-overlay, #combat-overlay *')].filter(e => {
        const o = getComputedStyle(e).overflowY; return (o === 'auto' || o === 'scroll') && e.scrollHeight > e.clientHeight + 1 && e.clientHeight; })
        .map(e => [e.id || e.className || e.tagName, e.offsetWidth - e.clientWidth])""")


def test_o_combate_ocupa_a_largura_toda(celular):
    pg = celular
    pg.jogo(copy.deepcopy(pg.cap.COMBATE_ZONAS))
    pg.wait_for_selector("#combat-overlay:not(.hidden) .cbt-card")
    pg.wait_for_selector("#cbt-buttons button")
    rolam = _barras(pg)
    assert "combat-overlay" not in [n for n, _ in rolam], rolam
    assert all(larg <= 4 for _, larg in rolam), rolam
    assert _caixa(pg, "#cbt-frame")["w"] == LARGURA and _caixa(pg, "#cbt-frame")["fim"] <= ALTURA + 1
    # O texto dos botões e da economia do turno cabe dentro deles.
    aperto = pg.evaluate("""() => [...document.querySelectorAll('#cbt-buttons button, .cbt-slot')].filter(b => b.offsetWidth).map(b => {
        const r = document.createRange(); r.selectNodeContents(b); const t = r.getBoundingClientRect(), c = b.getBoundingClientRect();
        return [b.innerText, Math.round(t.left - c.left), Math.round(c.right - t.right), getComputedStyle(b).backgroundColor]; })""")
    botoes = [a for a in aperto if a[0] in ("Atacar", "Habilidade", "Item", "Mover", "Manobras", "Ação Livre")]
    assert botoes and all(e >= 3 and d >= 3 for _, e, d, _ in botoes), botoes
    assert all(fundo == "rgba(0, 0, 0, 0)" for n, _, _, fundo in aperto if n in ("Ação", "Bônus", "Movimento", "Reação")), aperto


def test_os_dardos_nao_cobrem_o_titulo_nem_os_alvos(celular):
    pg = celular
    estado = copy.deepcopy(pg.cap.COMBATE_MAGIAS)
    estado["characters"]["helena"]["habilidades"].append(
        {"nome": "Magic Missile", "dado": "", "custo_mana": 2, "descricao": "", "nivel_magia": 1})
    pg.jogo(estado)
    pg.wait_for_selector("#cbt-buttons button")
    pg.locator("#cbt-buttons button", has_text="Habilidade").click()
    pg.locator("#cbt-targets .cbt-hab", has_text="Mísseis Mágicos").first.locator(".cbt-hab-usar").click()
    pg.wait_for_selector(".cbt-raios")
    pg.locator("#cbt-targets button.cbt-btn", has_text="Cultista").first.click()
    pg.wait_for_selector(".cbt-raio-posto")
    painel = "document.getElementById('cbt-actionbar')"
    for onde in ("0", f"{painel}.scrollHeight"):
        pg.evaluate(f"() => {{ {painel}.scrollTop = {onde}; }}")
        pg.wait_for_timeout(50)
        ok = pg.locator(".cbt-raios-acoes button", has_text="Confirmar")
        c = ok.bounding_box()
        assert c["y"] + c["height"] <= ALTURA + 1, "Confirmar fica à mão"
        # Nada por cima do título do painel nem do Confirmar.
        assert pg.evaluate("""() => { const t = document.getElementById('cbt-action-title').getBoundingClientRect(), d = document.elementFromPoint(t.x + 24, t.y + t.height / 2);
            return !!d && !!d.closest('#cbt-action-title'); }""")
        assert pg.evaluate("([x, y]) => !!document.elementFromPoint(x, y)?.closest('.cbt-raios-acoes')", [c["x"] + 20, c["y"] + c["height"] / 2])
    assert _barras(pg) and "combat-overlay" not in [n for n, _ in _barras(pg)]


def test_os_algarismos_ficam_na_linha(celular):
    """A letra escolhida para os títulos tem algarismos antigos: o 18 do dado saía
    baixo e miúdo."""
    pg = celular
    pg.jogo()
    pg.evaluate("() => appendDiceResultLog('make_skill_check', 'Teste de Furtividade\\nd20= 18 + 1 = 19')")
    n = pg.locator(".sys-number").first
    assert n.evaluate("e => getComputedStyle(e).fontVariantNumeric") == "lining-nums"
    assert n.evaluate("e => getComputedStyle(e).fontFamily").startswith("Literata"), "a letra do texto, e não a do título"
