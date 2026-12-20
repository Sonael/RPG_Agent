"""
test_bandejas_navegador.py

As colunas das telas do jogo pousam em bandejas, como as da tela principal:
título de seção e aviso direto na madeira somem no meio dos veios. Aqui: o
fundo existe em cada coluna, o texto que fica nele tem contraste nos onze
temas, e nenhuma coluna corta o que tem dentro nas larguras de mesa.

Depende do Playwright (ver test_mundo_navegador.py).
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

TEMAS = ["pergaminho", "noite-tinta", "ardosia", "floresta", "oceano", "sangue-dragao",
         "poeira-ouro", "cerejeiras", "orbita", "vitral", "taverna"]

# cena de scripts/capturar_telas.py -> as colunas que têm de ter bandeja
TELAS = {
    "mapa-mundo": ["#map-frame .map-esq"],
    "mundo-renome": ["#mnd-frame .tl-esq", "#mnd-frame .rel-segredos-grupo"],
    "mundo-companheiros": ["#mnd-frame .rel-segredos-grupo"],
    "romance-relacoes": ["#rel-frame .tl-esq", "#rel-frame .rel-corpo"],
    "romance-segredos": ["#rel-frame .rel-segredos-grupo"],
    "personagem-relacoes": ["#psn-frame .lcl-corpo-pessoas", "#psn-frame .lcl-corpo-dentro"],
    "heroi-relacoes": ["#hro-frame .hro-esq", "#hro-frame .hro-meio"],
    "missoes-ativas": ["#msn-frame .msn-esq"],
    "local-cidade": ["#lcl-frame .lcl-corpo-pessoas", "#lcl-frame .lcl-corpo-dentro"],
    "mochila": [".inv-esq", ".inv-corpo-itens"],
    "loja-balcao": [".shp-esq", ".shp-meio"],
}

MEDE = """(sels) => {
  const tela = document.createElement('canvas'); tela.width = tela.height = 1;
  const ctx = tela.getContext('2d', { willReadFrequently: true });
  const cor = (c) => { ctx.clearRect(0, 0, 1, 1); ctx.fillStyle = c; ctx.fillRect(0, 0, 1, 1); return [...ctx.getImageData(0, 0, 1, 1).data]; };
  const luz = (c) => { const [r, g, b] = cor(c).map(v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return .2126 * r + .7152 * g + .0722 * b; };
  const razao = (a, b) => { const x = luz(a), y = luz(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
  const saida = [];
  for (const s of sels) for (const col of document.querySelectorAll(s)) {
    const fundo = getComputedStyle(col).backgroundColor;
    const dono = (e) => { while (e && cor(getComputedStyle(e).backgroundColor)[3] < 250) e = e.parentElement; return e; };
    const soltos = [...col.querySelectorAll('.lcl-secao, .inv-secao, .sb-rotulo, .tl-nota, .map-nota, .msn-nota, .lcl-vazio')]
      .filter(e => e.getClientRects().length && dono(e) === col)
      .map(e => [e.textContent.trim().slice(0, 30), +razao(getComputedStyle(e).color, fundo).toFixed(2)]);
    saida.push({ s, opaco: cor(fundo)[3] === 255, sobra: col.scrollWidth - col.clientWidth, soltos });
  }
  return saida;
}"""


@pytest.fixture(scope="module")
def mesa():
    import capturar_telas as cap
    import requests
    from playwright.sync_api import sync_playwright

    campanha = json.loads((RAIZ / "scripts" / "temp.json").read_text(encoding="utf-8"))
    nome = campanha.get("name") or "Crônicas de Oakhaven"
    campanha["name"] = nome
    url, parar = cap._subir_servidor(campanha, nome)
    cenas = {t["nome"]: t for t in cap.TELAS}
    with sync_playwright() as pw:
        nav = pw.chromium.launch()

        def abrir(cena, largura=1440, altura=860):
            t = cenas[cena]
            requests.post(f"{url}/__estado", json=copy.deepcopy(t["estado"]), timeout=10)
            ctx = nav.new_context(viewport={"width": largura, "height": altura})
            ctx.add_init_script(cap._script_de_semente(nome, "pergaminho", cap.HISTORICO))
            pg = ctx.new_page()
            pg.goto(f"{url}/game.html", wait_until="networkidle")
            cap._sanear(pg)
            pg.wait_for_timeout(t.get("espera", 500))
            if t.get("js"):
                pg.evaluate(t["js"])
            pg.wait_for_selector(t["exigir"], timeout=8000, state="attached")
            pg.wait_for_timeout(400)
            return pg

        yield abrir
        nav.close()
    parar()


@pytest.mark.parametrize("cena", TELAS)
def test_as_colunas_pousam_em_bandejas(mesa, cena):
    pg = mesa(cena)
    for largura in (1600, 1366, 1024):
        pg.set_viewport_size({"width": largura, "height": 760})
        pg.wait_for_timeout(300)
        colunas = pg.evaluate(MEDE, TELAS[cena])
        assert len(colunas) >= len(TELAS[cena]), colunas
        assert all(c["opaco"] for c in colunas), (largura, colunas)
        assert all(c["sobra"] <= 1 for c in colunas), (largura, colunas)
    pg.context.close()


@pytest.mark.parametrize("cena", ["mapa-mundo", "mundo-renome", "personagem-relacoes", "missoes-ativas"])
def test_o_texto_da_bandeja_se_le_em_todo_tema(mesa, cena):
    pg = mesa(cena)
    for tema in TEMAS:
        pg.evaluate("(t) => { document.documentElement.dataset.theme = t; }", tema)
        pg.wait_for_timeout(250)
        for col in pg.evaluate(MEDE, TELAS[cena]):
            fracos = [x for x in col["soltos"] if x[1] < 4.5]
            assert not fracos, (tema, col["s"], fracos)
    pg.context.close()


def test_o_renome_vai_de_ponta_a_ponta(mesa):
    """A fama em cima, facções e títulos embaixo, e as três enchem a mesa."""
    pg = mesa("mundo-renome")
    a, b, c = pg.evaluate("""() => [...document.querySelectorAll('#mnd-frame .rel-segredos-grupo')]
        .map(e => { const r = e.getBoundingClientRect(); return { x: r.left, d: r.right, y: r.top, f: r.bottom }; })""")
    fim = pg.evaluate("() => document.querySelector('#mnd-frame .tl-esq').getBoundingClientRect().bottom")
    assert a["f"] < b["y"] and abs(b["y"] - c["y"]) < 1
    assert abs(a["x"] - b["x"]) < 1 and abs(a["d"] - c["d"]) < 1 and b["d"] < c["x"]
    assert abs(b["f"] - fim) < 8, (b, fim)
    pg.context.close()


def test_o_motivo_nao_aparece_duas_vezes(mesa):
    """O motivo da relação já é a última linha do histórico."""
    pg = mesa("personagem-relacoes")
    item = "#psn-entre .psn-entre-item[data-com='Stelar']"
    assert pg.inner_text(item).count("tomou a decisão sozinho") == 1
    botoes = pg.evaluate("""(s) => [...document.querySelectorAll(s + ' .psn-entre-acoes .lcl-btn')]
        .map(b => { const r = b.getBoundingClientRect(); return [Math.round(r.top), Math.round(r.height)]; })""", item)
    assert len(botoes) == 2 and botoes[0] == botoes[1], botoes
    pg.context.close()
