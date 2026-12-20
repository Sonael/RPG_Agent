"""
test_combate_alcance_navegador.py

`test_combate_alcance_na_tela.py` prova no motor. Isto prova o que só a tela
tática mostra:

  • o inimigo corpo-a-corpo que começa duas zonas longe, na vez dele, não
    deixa a tela presa em "Turno do Inimigo" — ela anda sozinha até a vez
    de alguém do grupo;
  • ao escolher uma arma de corpo-a-corpo, o alvo de outra zona aparece
    desabilitado e marcado "fora de alcance".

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
def abrir_jogo(app_no_ar):
    from playwright.sync_api import sync_playwright
    import requests

    url, nome, cap = app_no_ar
    with sync_playwright() as pw:
        nav = pw.chromium.launch()

        def abrir(estado):
            requests.post(f"{url}/__estado", json=estado, timeout=10)
            ctx = nav.new_context(viewport={"width": 1440, "height": 980})
            ctx.add_init_script(cap._script_de_semente(nome, "pergaminho", cap.HISTORICO))
            pg = ctx.new_page()
            erros = []
            pg.on("pageerror", lambda e: erros.append(str(e)))
            pg.goto(f"{url}/game.html", wait_until="networkidle")
            pg.wait_for_selector("#combat-overlay:not(.hidden)", timeout=8000)
            return pg, erros

        yield abrir, cap
        nav.close()


def test_inimigo_longe_nao_prende_a_tela_no_turno_dele(abrir_jogo):
    abrir, cap = abrir_jogo
    estado = copy.deepcopy(cap.COMBATE_ZONAS)
    cs = estado["combat_state"]
    # A vez é da Victoria, sozinha na Sacada; o grupo inteiro no Portão.
    cs["current_turn_index"] = cs["initiative_order"].index("Victoria")
    cs["posicoes"] = {"stelar": "Portão", "helena": "Portão",
                      "natasha": "Portão", "victoria": "Sacada"}

    pg, erros = abrir(estado)

    pg.wait_for_function(
        "() => !/Turno do Inimigo/.test(document.getElementById('cbt-action-title').textContent)",
        timeout=10000)
    assert "O que fará" in pg.inner_text("#cbt-action-title")
    assert not erros, erros[:3]


def test_alvo_de_outra_zona_aparece_fora_de_alcance(abrir_jogo):
    abrir, cap = abrir_jogo
    pg, erros = abrir(copy.deepcopy(cap.COMBATE_ZONAS))   # Stelar no Pátio, Victoria na Sacada

    pg.evaluate("() => window.Combat._sel('attack')")
    pg.wait_for_selector("#cbt-targets:not(.hidden)")
    armas = pg.locator("#cbt-targets .cbt-btn").all_inner_texts()
    corpo_a_corpo = next(i for i, t in enumerate(armas)
                         if "arco" not in t.lower() and "besta" not in t.lower())
    pg.locator("#cbt-targets .cbt-btn").nth(corpo_a_corpo).click()

    victoria = pg.locator("#cbt-targets .cbt-btn", has_text="Victoria")
    assert victoria.is_disabled()
    assert "fora de alcance" in victoria.inner_text()
    assert not erros, erros[:3]


def _zona_de(pg, nome):
    return pg.evaluate("""async (n) => { const s = await (await authFetch((window.API || '')
        + '/api/combat/state')).json(); return (s.combatants || []).find(c => c.name === n).zona; }""", nome)


def test_mover_tocando_na_zona_do_mapa(abrir_jogo):
    """Como no ataque: o alvo está no mapa, e é nele que se toca."""
    abrir, cap = abrir_jogo
    pg, erros = abrir(copy.deepcopy(cap.COMBATE_ZONAS))   # Stelar no Pátio
    assert pg.locator(".cbt-zona-ir").count() == 0, "fora do Mover a zona não é botão"

    pg.evaluate("() => window.Combat._sel('move')")
    assert pg.locator(".cbt-zona-ir").count() == 2
    assert "cbt-zona-ir" not in pg.get_attribute(".cbt-zona-aqui", "class")
    assert "Victoria" in pg.get_attribute(".cbt-zona[data-zona='Sacada']", "aria-label")

    pg.evaluate("() => window.Combat._cancel()")
    assert pg.locator(".cbt-zona-ir, .cbt-zona-convite, .cbt-movendo").count() == 0

    # O toque vale mesmo em cima de quem já está lá (a Helena, no Portão).
    pg.evaluate("() => window.Combat._sel('move')")
    c = pg.locator(".cbt-card[data-nome='Helena'] .cbt-ficha").bounding_box()
    pg.mouse.click(c["x"] + c["width"] / 2, c["y"] + c["height"] / 2)
    pg.wait_for_function("() => /Portão/.test(document.querySelector('.cbt-zona-aqui')?.dataset.zona || '')",
                         timeout=8000)
    assert _zona_de(pg, "Stelar") == "Portão"
    assert pg.locator(".cbt-zona-ir").count() == 0
    assert not erros, erros[:3]


def test_mover_pela_zona_com_o_teclado(abrir_jogo):
    abrir, cap = abrir_jogo
    pg, erros = abrir(copy.deepcopy(cap.COMBATE_ZONAS))
    pg.evaluate("() => window.Combat._sel('move')")
    pg.focus(".cbt-zona[data-zona='Sacada']")
    pg.keyboard.press("Enter")
    pg.wait_for_function("() => document.querySelector('.cbt-zona-aqui')?.dataset.zona === 'Sacada'",
                         timeout=8000)
    assert _zona_de(pg, "Stelar") == "Sacada"
    assert not erros, erros[:3]


def test_mover_tocando_na_zona_no_celular(abrir_jogo):
    abrir, cap = abrir_jogo
    pg, _ = abrir(copy.deepcopy(cap.COMBATE_ZONAS))
    pg.set_viewport_size({"width": 390, "height": 844})
    pg.evaluate("() => window.Combat._sel('move')")
    pg.click(".cbt-zona[data-zona='Portão']")
    pg.wait_for_function("() => document.querySelector('.cbt-zona-aqui')?.dataset.zona === 'Portão'",
                         timeout=8000)


def test_seletor_aberto_nao_corta_o_titulo_do_turno(abrir_jogo):
    """
    O seletor não cabe no painel de ação e ele rola por dentro. O título
    "O que fará Helena?" saía de vista cortado ao meio; agora fica grudado no
    topo do painel, inteiro e por cima dos cartões.

    Com as linhas compactas da tela nova, o seletor de alvo da espada cabe
    sem rolar; quem rola é a folha de habilidades de uma conjuradora, e no
    celular: no desktop ela abre numa grade, ao lado do título.
    """
    abrir, cap = abrir_jogo
    pg, erros = abrir(copy.deepcopy(cap.COMBATE_MAGIAS))
    pg.set_viewport_size({"width": 390, "height": 740})

    pg.evaluate("() => window.Combat._sel('ability')")
    pg.wait_for_selector("#cbt-targets .cbt-hab")
    pg.evaluate("() => { const p = document.getElementById('cbt-actionbar');"
                " p.scrollTop = p.scrollHeight; }")
    pg.wait_for_timeout(300)

    medidas = pg.evaluate("""() => {
        const painel = document.getElementById('cbt-actionbar');
        const titulo = document.getElementById('cbt-action-title');
        const p = painel.getBoundingClientRect(), t = titulo.getBoundingClientRect();
        const noMeio = document.elementFromPoint(t.left + 20, t.top + t.height / 2);
        return {rolou: painel.scrollTop, painelTopo: p.top, tituloTopo: t.top,
                tituloBase: t.bottom, painelBase: p.bottom,
                visivel: titulo.contains(noMeio), sombra: painel.classList.contains('cbt-rolado')};
    }""")
    assert medidas["rolou"] > 0, f"o painel não rolou: o teste não exercita o corte ({medidas})"
    assert medidas["tituloTopo"] >= medidas["painelTopo"] - 1, medidas
    assert medidas["tituloBase"] <= medidas["painelBase"], medidas
    assert medidas["visivel"], f"o título ficou coberto ({medidas})"
    assert medidas["sombra"], medidas
    assert "O que fará Helena?" in pg.inner_text("#cbt-action-title")
    assert not erros, erros[:3]


def test_card_mostra_os_turnos_restantes_da_condicao(abrir_jogo):
    abrir, cap = abrir_jogo
    estado = copy.deepcopy(cap.COMBATE_ZONAS)
    estado["characters"]["victoria"] = {"sheet": {"condicoes": [
        {"nome": "Envenenado", "duracao": 2}, {"nome": "Cego", "duracao": None}]}}
    pg, erros = abrir(estado)

    card = pg.locator(".cbt-card", has_text="Victoria").first
    envenenado = card.locator(".cbt-cond", has_text="Envenenado")
    # text_content e não inner_text: o selo é em maiúsculas por CSS.
    assert "2t" in envenenado.text_content()
    assert "2 turnos restantes" in envenenado.get_attribute("title")
    assert card.locator(".cbt-cond", has_text="Cego").text_content().strip() == "Cego"
    assert not erros, erros[:3]


def test_diario_do_estado_de_exemplo_cita_a_arma_equipada():
    """O diário das capturas dizia "Espada Longa" com o Montante Rúnico na mão."""
    import capturar_telas as cap
    campanha = json.loads((RAIZ / "scripts" / "temp.json").read_text(encoding="utf-8"))
    arma = campanha["characters"]["stelar"]["sheet"]["equipamentos"]["arma_principal"]
    ataques = [e["msg"] for e in cap.COMBATE_ATIVO["combat_state"]["log"]
               if e.get("actor") == "Stelar" and e.get("type") == "attack"]
    assert ataques and all(arma in m for m in ataques), ataques


def _golpe_final(cap):
    """Stelar ao lado da Victoria, que está por um fio."""
    estado = copy.deepcopy(cap.COMBATE_ZONAS)
    estado["combat_state"]["posicoes"].update({"stelar": "Sacada", "victoria": "Sacada"})
    estado["characters"].setdefault("victoria", {}).setdefault("sheet", {}).update(vida_atual=1, ca=1)
    return estado


VIGIA = """() => {
  window.__fim = []; const ini = performance.now();
  const olhar = () => {
    const painel = document.getElementById('cbt-end-overlay');
    window.__fim.push({ t: performance.now() - ini, aberto: !painel.classList.contains('hidden'),
      pecas: document.querySelectorAll('#combat-overlay .cbt-card[data-nome]').length,
      caida: !!document.querySelector(".cbt-card[data-nome='Victoria'].cbt-out"),
      decidida: /decidida/.test(document.getElementById('cbt-action-title').textContent),
      faixa: document.getElementById('cbt-faixa').textContent });
    if (window.__fim.length < 400) setTimeout(olhar, 40);
  };
  olhar();
}"""


@pytest.mark.parametrize("animacoes", ["ligadas", "desligadas"])
def test_o_golpe_final_aparece_antes_do_resultado(abrir_jogo, animacoes, monkeypatch):
    # O servidor roda neste processo: com o dado no máximo, o golpe acerta. No
    # 1 natural ele errava, a vez passava adiante e o teste esperava à toa.
    monkeypatch.setattr("random.randint", lambda a, b: b)
    abrir, cap = abrir_jogo
    pg, erros = abrir(_golpe_final(cap))
    pg.evaluate("(v) => localStorage.setItem('rpg_animacoes', v)", animacoes)
    pg.reload(wait_until="networkidle")
    pg.wait_for_selector("#combat-overlay:not(.hidden) #cbt-buttons button", timeout=8000)
    pg.wait_for_timeout(2600)               # a abertura do combate
    pg.evaluate(VIGIA)
    pg.evaluate("() => window.Combat._act({action: 'attack', actor: 'Stelar', target: 'Victoria'})")
    pg.wait_for_selector("#cbt-end-overlay:not(.hidden)", timeout=15000)
    quadros = pg.evaluate("() => window.__fim")
    vendo = [q for q in quadros if q["decidida"] and not q["aberto"]]
    assert vendo, "o resultado abriu junto com o golpe"
    assert vendo[-1]["t"] - vendo[0]["t"] > 1200, "não deu tempo de ver"
    assert all(q["pecas"] == 4 for q in vendo), "o campo esvaziou antes do resultado"
    assert vendo[-1]["caida"], "a queda não apareceu"
    assert "encerrado" not in vendo[-1]["faixa"] and "decidido" not in vendo[-1]["faixa"]
    assert not erros, erros[:3]

    # Outra leitura do mesmo fim não pisca nem refaz o painel aberto.
    pg.evaluate("() => { window.__modal = document.querySelector('.cbt-end-modal'); return window.Combat.sync(); }")
    assert pg.is_visible("#cbt-end-overlay")
    assert pg.evaluate("() => window.__modal === document.querySelector('.cbt-end-modal')")


def test_quem_recarrega_com_a_luta_acabada_segue_o_jogo(abrir_jogo):
    abrir, cap = abrir_jogo
    pg, erros = abrir(copy.deepcopy(cap.COMBATE_ZONAS))
    pg.evaluate("() => window.Combat._act({action: 'end', actor: 'Stelar'})")
    pg.wait_for_selector("#cbt-end-overlay:not(.hidden)", timeout=3000)   # encerrou no botão: sem espera
    pg.evaluate("() => window.Combat._closeOnly()")
    assert pg.is_hidden("#combat-overlay")
    assert not erros, erros[:3]
