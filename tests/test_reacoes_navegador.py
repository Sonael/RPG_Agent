"""
test_reacoes_navegador.py

As reações (Escudo Arcano, Indomável...) acontecem no turno do inimigo. A
tela de combate mostra quais o personagem tem e, num toque cada, troca o
modo: automática (o motor usa) → pergunta (o turno para e o jogador decide) →
desligada — o Indomável também. Aqui se prova que a linha aparece, que o
toque muda o modo no motor e que o botão mostra o novo.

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


def _estado(cap):
    estado = copy.deepcopy(cap.COMBATE_ZONAS)
    estado["characters"]["stelar"]["habilidades"] = [
        {"nome": "Shield", "custo_mana": 2, "dado": "", "descricao": "", "nivel_magia": 1},
        {"nome": "Indomável", "custo_mana": 0, "dado": "", "descricao": ""},
    ]
    return estado


@pytest.fixture
def pagina(app_no_ar):
    from playwright.sync_api import sync_playwright
    import requests

    url, nome, cap = app_no_ar
    requests.post(f"{url}/__estado", json=_estado(cap), timeout=10)
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        ctx = nav.new_context(viewport={"width": 1440, "height": 980})
        ctx.add_init_script(cap._script_de_semente(nome, "pergaminho", cap.HISTORICO))
        pg = ctx.new_page()
        erros = []
        pg.on("pageerror", lambda e: erros.append(str(e)))
        pg.goto(f"{url}/game.html", wait_until="networkidle")
        pg.wait_for_selector("#combat-overlay:not(.hidden)", timeout=8000)
        pg.wait_for_selector(".cbt-reacoes", timeout=8000)
        yield pg, erros
        nav.close()


def _estado_no_motor(pg):
    return pg.evaluate("""async () => {
      const s = await (await authFetch((window.API || '') + '/api/combat/state')).json();
      const c = s.combatants.find(x => x.name === 'Stelar');
      return Object.fromEntries((c.reacoes || []).map(r => [r.chave, r.modo]));
    }""")


def test_linha_de_reacoes_aparece_ligada(pagina):
    pg, erros = pagina
    texto = pg.inner_text(".cbt-reacoes")
    assert "Escudo Arcano" in texto and "Indomável" in texto
    assert pg.locator(".cbt-reacao-chip.ligada").count() == 2
    assert not erros, erros[:3]


def test_tocar_troca_o_modo_no_motor_e_na_tela(pagina):
    pg, _ = pagina
    chip = ".cbt-reacao-chip:has-text('Escudo Arcano')"
    pg.click(chip)
    pg.wait_for_selector(".cbt-reacao-chip.pergunta:has-text('Escudo Arcano')", timeout=5000)
    assert "pergunta" in pg.inner_text(chip)
    assert _estado_no_motor(pg)["escudo arcano"] == "perguntar"
    pg.click(chip)
    pg.wait_for_selector(".cbt-reacao-chip.desligada:has-text('Escudo Arcano')", timeout=5000)
    assert _estado_no_motor(pg)["escudo arcano"] == "desligada"
    pg.click(chip)
    pg.wait_for_selector(".cbt-reacao-chip.ligada:has-text('Escudo Arcano')", timeout=5000)
    assert _estado_no_motor(pg)["escudo arcano"] == "auto"


def test_recurso_tambem_pergunta(pagina):
    pg, _ = pagina
    pg.click(".cbt-reacao-chip:has-text('Indomável')")
    pg.wait_for_selector(".cbt-reacao-chip.pergunta:has-text('Indomável')", timeout=5000)
    assert _estado_no_motor(pg)["indomavel"] == "perguntar"


@pytest.mark.parametrize("largura, altura", [(1494, 742), (1440, 900), (1024, 700)])
def test_as_reacoes_cabem_na_tela(pagina, largura, altura):
    """Em janela baixa elas saíam por baixo da mesa, e mal se viam."""
    pg, erros = pagina
    pg.set_viewport_size({"width": largura, "height": altura})
    caixas = pg.evaluate("""() => { const r = s => document.querySelector(s).getBoundingClientRect();
      return ['.cbt-lower', '.cbt-reacoes', '.cbt-primary'].map(s => { const b = r(s); return [b.left, b.top, b.right, b.bottom]; }); }""")
    baixo, reacoes, encerrar = caixas
    assert reacoes[3] <= baixo[3] + 1 and encerrar[3] <= baixo[3] + 1, caixas
    assert reacoes[2] <= encerrar[0], "as reações e o Encerrar Turno se sobrepõem"
    assert not erros, erros[:3]
