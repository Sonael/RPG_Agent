"""
test_campo_navegador.py
O mapa do campo de batalha na tela: os lugares, os objetos e a montagem do
cenário, no computador e no celular.

Depende do Playwright, que não está em requirements-dev.txt. Sem ele o arquivo
é pulado:

    pip install playwright && playwright install chromium
"""
import copy
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent

pytest.importorskip("playwright.sync_api",
                    reason="Playwright não instalado — veja o docstring")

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
def abrir(app_no_ar):
    from playwright.sync_api import sync_playwright
    import requests

    url, nome, cap = app_no_ar
    with sync_playwright() as pw:
        nav = pw.chromium.launch()

        def _abrir(posicoes=None, celular=False, animado=False, estado=None):
            estado = copy.deepcopy(estado or cap.COMBATE_TAVERNA)
            estado["combat_state"]["posicoes"].update(posicoes or {})
            requests.post(f"{url}/__estado", json=estado, timeout=10)
            ctx = nav.new_context(viewport={"width": 375, "height": 812} if celular else {"width": 1440, "height": 900},
                                  is_mobile=celular, has_touch=celular)
            ctx.add_init_script(cap._script_de_semente(nome, "pergaminho", cap.HISTORICO))
            ctx.add_init_script(f"localStorage.setItem('rpg_animacoes', '{'ligadas' if animado else 'desligadas'}')")
            pg = ctx.new_page()
            pg.erros = []
            pg.on("pageerror", lambda e: pg.erros.append(str(e)))
            pg.goto(f"{url}/game.html", wait_until="domcontentloaded" if animado else "networkidle")
            pg.wait_for_selector("#combat-overlay:not(.hidden) .cbt-zona", timeout=8000)
            return pg

        yield _abrir
        nav.close()


def _estado(pg):
    return pg.evaluate("async () => (await authFetch((window.API || '') + '/api/combat/state')).json()")


@pytest.mark.parametrize("celular", [False, True])
def test_o_mapa_cabe_e_ninguem_sai_dele(abrir, celular):
    pg = abrir(celular=celular)
    fora = pg.evaluate("""() => {
      const c = document.getElementById('cbt-campo').getBoundingClientRect(), saiu = [];
      document.querySelectorAll('.cbt-zona, .cbt-ficha, .cbt-obj').forEach(el => {
        const r = el.getBoundingClientRect();
        if (r.width < 8 || r.left < c.left - 8 || r.right > c.right + 8 || r.top < c.top - 8 || r.bottom > c.bottom + 8) saiu.push(el.className);
      });
      const fichas = [...document.querySelectorAll('.cbt-ficha')].map(f => f.getBoundingClientRect());
      fichas.forEach((a, i) => fichas.slice(i + 1).forEach(b => {
        if (Math.hypot(a.x - b.x, a.y - b.y) < a.width * .7) saiu.push('fichas em cima uma da outra');
      }));
      return saiu;
    }""")
    # A etiqueta do lugar ("Estreito", "Alto") não fica embaixo de ninguém.
    fora += pg.evaluate("""() => { const f = [...document.querySelectorAll('.cbt-ficha')].map(e => e.getBoundingClientRect());
      return [...document.querySelectorAll('.cbt-zona-selo')].filter(e => { const s = e.getBoundingClientRect();
        return f.some(r => s.right > r.left + 6 && s.left < r.right - 6 && s.bottom > r.top + 6 && s.top < r.bottom - 6); }).map(e => 'etiqueta coberta: ' + e.textContent); }""")
    assert not fora, fora
    assert pg.locator(".cbt-zona").count() == 5 and pg.locator("#cbt-cenario [data-liga]").count() == 5
    assert pg.evaluate("document.getElementById('cbt-frame').scrollWidth <= innerWidth")
    assert not pg.erros, pg.erros[:3]


def test_no_celular_a_barra_nao_corta_o_painel_nem_o_mapa(abrir):
    pg = abrir(celular=True)
    m = pg.evaluate("""() => {
      const r = (s) => document.querySelector(s).getBoundingClientRect(), p = document.getElementById('cbt-actionbar');
      return { rola: p.scrollHeight - p.clientHeight, barra: r('#cbt-actionbar').top, mapa: r('#cbt-campo').bottom, usar: document.querySelectorAll('.cbt-usar').length };
    }""")
    assert m["usar"] == 2, "o parapeito e o lustre, os dois à vista"
    assert m["rola"] <= 1 and m["mapa"] <= m["barra"] + 2, m


@pytest.mark.parametrize("celular", [False, True])
def test_derrubar_o_lustre(abrir, celular):
    pg = abrir(celular=celular)
    toque = pg.tap if celular else pg.click
    toque(".cbt-usar:has-text('Cortar a corda')")
    pg.wait_for_selector(".cbt-obj-usado[data-obj='lustre']", timeout=5000)
    s = _estado(pg)
    assert s["turn_economy"]["acao_usada"] and not s["turn_economy"]["movimento_usado"]
    assert "derruba: Lustre" in pg.evaluate("document.getElementById('cbt-log').textContent")
    assert not pg.erros, pg.erros[:3]


def test_com_aliado_embaixo_pergunta_antes(abrir):
    pg = abrir({"natasha": "Salão"})
    pg.click(".cbt-usar:has-text('Cortar a corda')")
    assert "Natasha" in pg.inner_text(".cbt-area-aviso")
    assert not _estado(pg)["turn_economy"]["acao_usada"]
    pg.click("#cbt-targets .cbt-cancel")
    assert pg.locator(".cbt-obj-usado").count() == 0
    pg.click(".cbt-usar:has-text('Cortar a corda')")
    pg.click("#cbt-targets .cbt-perigo")
    pg.wait_for_selector(".cbt-obj-usado[data-obj='lustre']", timeout=5000)


def test_escolher_quem_empurrar_tocando_na_ficha(abrir):
    pg = abrir({"stelar": "Cozinha", "helena": "Cozinha", "victoria": "Cozinha", "cultista": "Cozinha"})
    pg.click(".cbt-usar:has-text('Empurrar')")
    assert pg.locator(".cbt-alvejavel").count() == pg.locator("#cbt-targets .cbt-alvo-inimigo").count() >= 2
    pg.click(".cbt-card[data-nome='Victoria']")
    pg.wait_for_function("() => /Victoria/.test(document.getElementById('cbt-faixa').textContent)", timeout=5000)
    assert _estado(pg)["turn_economy"]["acao_usada"]


def test_tocar_num_lugar_mostra_o_que_ha_la(abrir):
    pg = abrir()
    pg.click(".cbt-zona[data-zona='Cozinha'] .cbt-zona-nome")
    assert pg.inner_text(".cbt-lugar-nome").lower() == "cozinha" and "Só de Cozinha" in pg.inner_text("#cbt-lugar")
    assert pg.locator("#cbt-lugar .cbt-usar").count() == 0
    pg.click(".cbt-obj[data-obj='lustre']")
    assert pg.inner_text(".cbt-lugar-nome").lower() == "salão"
    pg.click("#cbt-lugar .cbt-troca")
    assert pg.is_visible("#cbt-log") and not pg.is_visible("#cbt-lugar")
    pg.click(".cbt-log-title .cbt-troca")
    assert pg.is_visible("#cbt-lugar")


def test_a_passagem_fechada_aparece_ao_mover(abrir, app_no_ar):
    pg = abrir(estado=app_no_ar[2].COMBATE_PONTE)
    pg.click("#cbt-buttons button:has-text('Mover')")
    assert pg.get_attribute(".cbt-zona-fechada", "data-zona") == "Outra margem"
    assert "fecha a passagem" in pg.inner_text("#cbt-targets")
    pg.click(".cbt-zona[data-zona='Estrada']")
    pg.wait_for_function("() => document.querySelector('.cbt-zona-aqui').dataset.zona === 'Estrada'", timeout=5000)


# ── O cenário se monta ──────────────────────────────────────────────────────

@pytest.mark.parametrize("celular", [False, True])
def test_o_cenario_se_monta_e_termina_inteiro(abrir, celular):
    pg = abrir(celular=celular, animado=True)
    assert pg.evaluate("""() => new Promise(ok => { const t0 = performance.now(); const ver = () => {
      const n = [...document.querySelectorAll('#cbt-cenario .cen-parte[data-parte="lugar"]')].filter(e => e.getAnimations().length).length;
      if (n) return ok(n); if (performance.now() - t0 > 2500) return ok(0); requestAnimationFrame(ver); }; ver(); })"""), "o chão devia estar caindo"
    # Só os laços (chama, água, brilho) continuam; e tudo está à vista.
    pg.wait_for_function("""() => ![...document.querySelectorAll('#cbt-campo *')].some(e => e.getAnimations()
      .some(a => a.playState === 'running' && a.effect.getTiming().iterations !== Infinity))""", timeout=9000)
    sumidos = pg.evaluate("""() => [...document.querySelectorAll('#cbt-cenario .cen-parte, .cbt-zona, .cbt-obj, .cbt-ficha, .cbt-ficha-nome')]
      .filter(e => getComputedStyle(e).opacity !== '1').map(e => e.getAttribute('class'))""")
    assert not sumidos and not pg.erros, (sumidos, pg.erros[:3])


def test_com_as_animacoes_desligadas_ele_ja_esta_montado(abrir):
    pg = abrir()
    assert pg.evaluate("[...document.querySelectorAll('#cbt-campo *')].every(e => !e.getAnimations().length)")


def test_da_para_jogar_antes_de_ele_terminar(abrir):
    pg = abrir(animado=True)
    pg.wait_for_function("() => /O que fará/.test(document.getElementById('cbt-action-title').textContent)")
    pg.evaluate("document.querySelector('.cbt-usar').click()")
    pg.wait_for_function("async () => (await (await authFetch((window.API || '') + '/api/combat/state')).json()).turn_economy.movimento_usado", timeout=5000)
    assert not pg.erros, pg.erros[:3]
