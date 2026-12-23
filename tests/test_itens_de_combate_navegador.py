"""
test_itens_de_combate_navegador.py

Itens na tela tática, no navegador: o item que o motor não conhece aparece
travado com o motivo, a poção só oferece quem está na mesma zona, o
arremesso oferece a zona vizinha (aliados inclusive) e marca "sem efeito"
onde não faria nada, e usar de verdade muda a vida e o diário.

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
def pagina(app_no_ar, request):
    """`request.param`: itens a mais na mochila de Stelar, de quem é a vez."""
    from playwright.sync_api import sync_playwright
    import requests

    url, nome, cap = app_no_ar
    estado = copy.deepcopy(cap.COMBATE_ITENS)
    estado["characters"]["stelar"]["inventario"] += [
        {"nome": n, "qtd": 1, "descricao": "", "identificado": True} for n in getattr(request, "param", ())]
    requests.post(f"{url}/__estado", json=estado, timeout=10)
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        ctx = nav.new_context(viewport={"width": 1440, "height": 980})
        ctx.add_init_script(cap._script_de_semente(nome, "pergaminho", cap.HISTORICO))
        pg = ctx.new_page()
        erros = []
        pg.on("pageerror", lambda e: erros.append(str(e)))
        pg.goto(f"{url}/game.html", wait_until="networkidle")
        pg.wait_for_selector("#combat-overlay:not(.hidden)", timeout=8000)
        yield pg, erros
        nav.close()


def _botao(pg, texto):
    return pg.locator("#cbt-targets .cbt-btn", has_text=texto).first


def _abrir_itens(pg):
    pg.click("#cbt-buttons .cbt-btn:has-text('Item')")
    pg.wait_for_selector("#cbt-targets:not(.hidden)")


def test_item_desconhecido_fica_travado_com_o_motivo(pagina):
    pg, erros = pagina
    _abrir_itens(pg)
    forca = _botao(pg, "Poção do Lago Escuro")
    assert forca.is_disabled()
    assert "efeito desconhecido" in forca.inner_text()
    assert "Ação Livre" in forca.get_attribute("title")
    assert not _botao(pg, "Frasco de Ácido").is_disabled()
    assert not erros, erros[:3]


def test_pocao_so_alcanca_a_mesma_zona_e_cura_de_verdade(pagina):
    pg, erros = pagina
    _abrir_itens(pg)
    _botao(pg, "Poção de Cura").click()
    pg.wait_for_selector("#cbt-targets .cbt-tgt-title:has-text('Curar quem')")

    helena = _botao(pg, "Helena")
    assert helena.is_disabled() and "fora de alcance" in helena.inner_text()
    stelar = _botao(pg, "Stelar")
    assert "(em si)" in stelar.inner_text()

    stelar.click()
    pg.wait_for_function(
        "() => [...document.querySelectorAll('#cbt-log .cbt-logline')]"
        ".some(l => /usou Poção de Cura em Stelar/.test(l.textContent))", timeout=5000)
    assert not erros, erros[:3]


def test_acido_alcanca_a_zona_vizinha_aliados_inclusive(pagina):
    pg, _ = pagina
    _abrir_itens(pg)
    _botao(pg, "Frasco de Ácido").click()
    pg.wait_for_selector("#cbt-targets .cbt-tgt-title:has-text('Alvo de Frasco de Ácido')")
    for nome in ("Victoria", "Helena", "Natasha"):
        assert not _botao(pg, nome).is_disabled(), f"{nome} está na zona vizinha"

    _botao(pg, "Victoria").click()
    pg.wait_for_function(
        "() => [...document.querySelectorAll('#cbt-log .cbt-logline')]"
        ".some(l => /arremessou Frasco de Ácido em Victoria/.test(l.textContent))", timeout=5000)


def test_agua_benta_sem_efeito_em_quem_nao_e_morto_vivo(pagina):
    pg, _ = pagina
    _abrir_itens(pg)
    _botao(pg, "Água Benta").click()
    pg.wait_for_selector("#cbt-targets .cbt-tgt-title:has-text('Alvo de Água Benta')")
    victoria = _botao(pg, "Victoria")
    assert victoria.is_disabled() and "sem efeito" in victoria.inner_text()


@pytest.mark.parametrize("pagina", [("Malícia", "Estrepes (saco com 20)", "Trompa da Explosão")], indirect=True)
def test_consumivel_com_poder_fica_no_item_e_nao_na_habilidade(pagina):
    pg, erros = pagina
    _abrir_itens(pg)
    texto = pg.inner_text("#cbt-targets")
    assert "Malícia" in texto and "Estrepes" in texto and "Trompa" not in texto
    pg.evaluate("window.Combat._sel('ability')")
    texto = pg.inner_text("#cbt-targets").lower()
    assert "trompa da explosão" in texto and "malícia" not in texto and "estrepes" not in texto
    assert not erros, erros


@pytest.mark.parametrize("pagina", [("Malícia", "Estrepes (saco com 20)")], indirect=True)
def test_usar_o_consumivel_pelo_botao_item(pagina):
    pg, erros = pagina
    _abrir_itens(pg)
    antes = pg.locator("#cbt-log .cbt-logline").count()
    _botao(pg, "Estrepes").click()
    pg.wait_for_function(f"document.querySelectorAll('#cbt-log .cbt-logline').length > {antes}", timeout=8000)
    assert "strepes" in pg.text_content("#cbt-log")
    assert not erros, erros


def test_a_recusa_do_motor_se_le_inteira(pagina):
    """Saía espremida em 56 px, na coluna do peão, e cortada no fim."""
    pg, _ = pagina
    pg.evaluate("""() => { const e = document.getElementById('cbt-recusa');
        e.textContent = 'Aviso: Victoria ainda se defende: Algemas só em quem está preso, rendido ou incapaz.';
        e.classList.remove('hidden'); }""")
    pg.wait_for_timeout(600)          # a caixa se acomoda com transição
    m = pg.evaluate("""() => { const e = document.getElementById('cbt-recusa'), r = e.getBoundingClientRect(),
        c = e.parentElement.getBoundingClientRect();
        return [r.width, c.bottom - r.bottom, e.scrollHeight - e.clientHeight]; }""")
    assert m[0] > 200 and m[1] >= 0 and m[2] <= 1, m
