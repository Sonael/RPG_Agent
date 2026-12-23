"""
test_cenas_navegador.py
As cenas de palco da luta: quando abrem, quando não abrem, e que elas não
atrapalham o jogo (static/js/cenas.js).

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


def _novo(cap, chefe=False):
    """A taverna no primeiro instante da luta, na vez de um herói. Sem chefe, a
    Victoria (a mais forte dos inimigos) tem a vida dos outros."""
    e = copy.deepcopy(cap.COMBATE_TAVERNA)
    cs = e["combat_state"]
    cs.update(round=1, log=[], current_turn_index=cs["initiative_order"].index("Stelar"))
    for k in ("victoria", "cultista", "lobo sombrio", "acólito"):
        e["characters"].setdefault(k, {}).setdefault("sheet", {}).update(vida_max=30, vida_atual=30)
    if chefe:
        e["characters"]["victoria"]["sheet"].update(vida_max=90, vida_atual=90)
        cs["falas"] = {"Victoria": "Ninguém sai daqui sem pagar a conta."}
    return e


@pytest.fixture
def abrir(app_no_ar):
    from playwright.sync_api import sync_playwright
    import requests

    url, nome, cap = app_no_ar
    with sync_playwright() as pw:
        nav = pw.chromium.launch()

        def _abrir(estado, cenas=None, animado=True, tela=(1440, 900)):
            requests.post(f"{url}/__estado", json=estado, timeout=10)
            celular = tela[0] < 700
            ctx = nav.new_context(viewport={"width": tela[0], "height": tela[1]}, is_mobile=celular, has_touch=celular)
            ctx.add_init_script(cap._script_de_semente(nome, "pergaminho", cap.HISTORICO))
            ctx.add_init_script(f"localStorage.setItem('rpg_animacoes', '{'ligadas' if animado else 'desligadas'}');"
                                + (f"localStorage.setItem('rpg_cenas', '{cenas}');" if cenas else "")
                                # As cenas que passaram pela tela, mesmo as que já saíram.
                                + "window.__cenas = []; new MutationObserver(ms => ms.forEach(m => m.addedNodes.forEach(n => {"
                                " if (n.dataset && n.dataset.cena) window.__cenas.push(n.dataset.cena); }))).observe(document, {childList: true, subtree: true});")
            pg = ctx.new_page()
            pg.erros = []
            pg.on("pageerror", lambda e: pg.erros.append(str(e)))
            pg.goto(f"{url}/game.html", wait_until="domcontentloaded")
            pg.wait_for_selector("#combat-overlay:not(.hidden) .cbt-card", state="attached", timeout=8000)

            def mudar(novo):
                requests.post(f"{url}/__estado", json=novo, timeout=10)
                pg.evaluate("() => window.Combat.sync()")
            pg.mudar = mudar
            pg.cenas = lambda: pg.evaluate("window.__cenas")
            return pg

        yield _abrir
        nav.close()


ABERTA = ".cn-cena:not(.cn-saindo)"


def _sem_abertura(pg):
    """Pula a abertura e espera o mapa terminar de se montar."""
    pg.wait_for_selector(ABERTA, timeout=4000)
    pg.click(".cn-pular")
    pg.wait_for_selector(".cn-cena", state="detached", timeout=2000)
    pg.wait_for_timeout(3600)
    pg.evaluate("window.__cenas = []")


def _golpe(estado, tipo, de, em, dano, arma="Espada Longa", **extra):
    novo = copy.deepcopy(estado)
    novo["combat_state"]["log"] = novo["combat_state"]["log"] + [
        dict(round=1, type=tipo, actor=de, target=em, msg=f"{de} em {em}", weapon=arma, dmg=dano)]
    f = novo["characters"][em.lower()]["sheet"]
    f["vida_atual"] = max(0, f.get("vida_atual", 30) - dano)
    novo["characters"][em.lower()].update(extra)
    return novo


@pytest.mark.parametrize("tela", [(1440, 900), (375, 812), (812, 375)])
def test_a_abertura_mostra_os_dois_lados_e_sai(abrir, app_no_ar, tela):
    pg = abrir(_novo(app_no_ar[2]), tela=tela)
    pg.wait_for_selector(ABERTA + "[data-cena='abertura']", timeout=4000)
    assert pg.locator(".cn-cena [data-quem]").count() == len(_novo(app_no_ar[2])["combat_state"]["initiative_order"])
    pg.wait_for_timeout(1500)
    fora = pg.evaluate("""() => { const c = document.querySelector('.cn-cena').getBoundingClientRect(), f = [];
      if (c.left < 0 || c.right > innerWidth + 1 || c.top < 0 || c.bottom > innerHeight + 1) f.push('a cena');
      document.querySelectorAll('.cn-faixa b, .cn-faixa small, .cn-pular').forEach(e => { const r = e.getBoundingClientRect();
        if (r.left < c.left || r.right > c.right + 1 || r.top < c.top || r.bottom > c.bottom + 1) f.push(e.className || e.tagName); });
      const b = document.querySelector('.cn-faixa small').getBoundingClientRect(), p = document.querySelector('.cn-pular').getBoundingClientRect();
      if (b.right > p.left) f.push('texto embaixo do botão');
      const barra = document.querySelector('.cbt-action-panel').getBoundingClientRect();
      if (innerWidth < 700 && c.bottom > barra.top + 1) f.push('cobre os botões');
      return f; }""")
    assert not fora, fora
    pg.wait_for_selector(".cn-cena", state="detached", timeout=5000)
    # Depois dela, o mapa se monta e termina inteiro, com todas as fichas.
    pg.wait_for_function("""() => [...document.querySelectorAll('.cbt-ficha')].length && ![...document.querySelectorAll('#cbt-campo *')].some(e => e.getAnimations()
      .some(a => a.playState === 'running' && a.effect.getTiming().iterations !== Infinity))""", timeout=9000)
    assert pg.cenas() == ["abertura"] and not pg.erros, pg.erros[:3]


def test_o_chefe_na_abertura_entra_com_a_fala(abrir, app_no_ar):
    pg = abrir(_novo(app_no_ar[2], chefe=True))
    pg.wait_for_selector(ABERTA + "[data-cena='chefe']", timeout=4000)
    assert "Ninguém sai daqui" in pg.inner_text(".cn-fala") and "Victoria" in pg.inner_text(".cn-faixa")
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".cn-cena", state="detached", timeout=2000)
    assert pg.is_visible("#combat-overlay") and pg.cenas() == ["chefe"], "o Esc só pula a cena"


def test_critico_abre_cena_e_golpe_comum_nao(abrir, app_no_ar):
    base = _novo(app_no_ar[2])
    pg = abrir(base)
    _sem_abertura(pg)
    um = _golpe(base, "attack_hit", "Stelar", "Cultista", 5)
    pg.mudar(um)
    pg.wait_for_timeout(500)
    assert pg.cenas() == []
    dois = _golpe(um, "attack_crit", "Stelar", "Victoria", 14)
    pg.mudar(dois)
    pg.wait_for_selector(ABERTA + "[data-cena='critico']", timeout=2000)
    assert pg.inner_text(".cn-numero") == "-14"
    # O estado certo já está embaixo dela, e os botões continuam valendo.
    assert "16" in pg.evaluate("document.querySelector(\".cbt-card[data-nome='Victoria']\").textContent")
    assert pg.is_enabled("#cbt-buttons button >> nth=0")
    # Outra leitura sem novidade não a derruba; um lance novo, sim.
    pg.evaluate("() => window.Combat.sync()")
    assert pg.locator(ABERTA).count() == 1
    pg.mudar(_golpe(dois, "attack_hit", "Stelar", "Cultista", 3))
    pg.wait_for_selector(".cn-cena", state="detached", timeout=2000)
    assert pg.cenas() == ["critico"] and not pg.erros, pg.erros[:3]


def test_o_heroi_que_cai_ganha_cena(abrir, app_no_ar):
    base = _novo(app_no_ar[2])
    pg = abrir(base, tela=(375, 812))
    _sem_abertura(pg)
    pg.mudar(_golpe(base, "attack_crit", "Victoria", "Natasha", 99, status="inconsciente"))
    pg.wait_for_selector(ABERTA + "[data-cena='queda']", timeout=2000)
    assert "Natasha caiu" in pg.inner_text(".cn-faixa") and pg.locator(".cn-sombra [data-quem='Victoria']").count() == 1
    pg.tap(".cn-pular")
    pg.wait_for_selector(".cn-cena", state="detached", timeout=2000)
    assert not pg.erros, pg.erros[:3]


@pytest.mark.parametrize("cenas,vistas", [("essenciais", ["abertura"]), ("nenhuma", [])])
def test_a_escolha_nas_configuracoes(abrir, app_no_ar, cenas, vistas):
    base = _novo(app_no_ar[2])
    pg = abrir(base, cenas=cenas)
    pg.wait_for_timeout(700)
    if vistas:
        pg.click(".cn-pular")
    pg.wait_for_timeout(3800)
    pg.mudar(_golpe(base, "attack_crit", "Stelar", "Victoria", 14))
    pg.wait_for_timeout(500)
    assert pg.cenas() == vistas and not pg.erros, pg.erros[:3]


def test_sem_animacoes_nao_ha_cena(abrir, app_no_ar):
    pg = abrir(_novo(app_no_ar[2]), animado=False)
    pg.wait_for_timeout(700)
    assert pg.cenas() == []


def test_quem_volta_no_meio_da_luta_nao_ve_a_abertura(abrir, app_no_ar):
    e = _novo(app_no_ar[2])
    e["combat_state"]["round"] = 3
    pg = abrir(e)
    pg.wait_for_timeout(700)
    assert pg.cenas() == [] and not pg.erros


def test_o_inimigo_espera_a_cena(abrir, app_no_ar):
    e = _novo(app_no_ar[2])
    e["combat_state"]["current_turn_index"] = e["combat_state"]["initiative_order"].index("Victoria")
    pg = abrir(e)
    pedidos = []
    pg.on("request", lambda r: "/api/combat/action" in r.url and pedidos.append(r.url))
    pg.wait_for_selector(ABERTA, timeout=4000)
    pg.wait_for_timeout(1500)
    assert pg.locator(ABERTA).count() == 1 and not pedidos, "o inimigo agiu embaixo da cena"
    pg.click(".cn-pular")
    for _ in range(80):
        if pedidos:
            break
        pg.wait_for_timeout(100)
    assert pedidos, "pulada a cena, o inimigo tem de jogar"


def test_o_golpe_final_vem_antes_do_resultado(abrir, app_no_ar, monkeypatch):
    monkeypatch.setattr("random.randint", lambda a, b: b)
    e = _novo(app_no_ar[2])
    ordem = e["combat_state"]["initiative_order"] = ["Stelar", "Victoria"]
    e["combat_state"]["posicoes"].update({"stelar": "Salão", "victoria": "Salão"})
    e["characters"]["victoria"]["sheet"].update(vida_atual=1, ca=1)
    pg = abrir(e)
    _sem_abertura(pg)
    pg.evaluate("() => { window.Combat._act({action: 'attack', actor: 'Stelar', target: 'Victoria'}); }")
    pg.wait_for_selector(ABERTA + "[data-cena='final']", timeout=5000)
    texto = pg.inner_text(".cn-faixa")
    assert all(n in texto for n in ordem) and not pg.is_visible("#cbt-end-overlay")
    pg.wait_for_selector(".cn-cena", state="detached", timeout=5000)
    assert not pg.is_visible("#cbt-end-overlay"), "o mapa ainda mostra a queda"
    pg.wait_for_selector("#cbt-end-overlay:not(.hidden)", timeout=6000)
    assert pg.cenas() == ["final"] and not pg.erros, pg.erros[:3]


def test_fechar_a_tela_leva_a_cena_junto(abrir, app_no_ar):
    pg = abrir(_novo(app_no_ar[2]))
    pg.wait_for_selector(ABERTA, timeout=4000)
    pg.evaluate("() => window.Combat._dismiss()")
    pg.wait_for_timeout(400)
    assert pg.locator(".cn-cena").count() == 0 and not pg.erros


def test_a_escolha_esta_no_painel_e_fica_guardada(abrir, app_no_ar):
    pg = abrir(_novo(app_no_ar[2]), animado=False)
    assert pg.evaluate("""() => { toggleSettingsPanel(); const o = [...document.querySelectorAll('.settings-cena-option')];
      o[1].click(); return [o.length, o[1].classList.contains('active'), o[0].classList.contains('active'), localStorage.getItem('rpg_cenas')]; }""") == [3, True, False, "essenciais"]
