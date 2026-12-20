"""
test_mapa_navegador.py

O mapa do mundo no navegador: abre pelo atalho Mapa da barra lateral e pela
ficha do local, mostra o caminho até o grupo aberto, abre e fecha ramos,
busca por lugar e por pessoa, manda "Vamos até X." ao mestre e leva às
fichas do local e do personagem. As telas que abrem sozinhas esperam o mapa
fechar.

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
def pagina(app_no_ar):
    from playwright.sync_api import sync_playwright
    import requests

    url, nome, cap = app_no_ar
    estado = copy.deepcopy(cap.MAPA)
    estado["saque_proposto"] = None
    requests.post(f"{url}/__estado", json=estado, timeout=10)
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        ctx = nav.new_context(viewport={"width": 1440, "height": 980})
        ctx.add_init_script(cap._script_de_semente(nome, "pergaminho", cap.HISTORICO))
        pg = ctx.new_page()
        erros = []
        pg.on("pageerror", lambda e: erros.append(str(e)))
        pg.on("console", lambda m: erros.append(m.text) if m.type == "error" else None)
        pg.goto(f"{url}/game.html", wait_until="networkidle")
        cap._sanear(pg)
        pg.wait_for_timeout(800)
        pg.evaluate("() => { window.__enviados = [];"
                    " window.sendToAgent = async (t) => { window.__enviados.push(t); }; }")
        yield pg, erros, url
        nav.close()


def _no(nome):
    return f"#map-arvore {_so_no(nome)}"


def _so_no(nome):
    return f".map-no[data-nome='{nome}']"


def _abrir(pg):
    pg.evaluate("() => { window.Mapa._abrir(''); window.Mapa._modo('lista'); }")
    pg.wait_for_selector("#mapa-overlay:not(.hidden) .map-no-grupo", timeout=5000)


def test_ver_o_mapa_abre_com_o_caminho_do_grupo_aberto(pagina):
    pg, erros, _ = pagina
    pg.click("#sb-atalho-mapa")
    pg.wait_for_selector("#mapa-overlay:not(.hidden) .map-peca-grupo", timeout=5000)
    pg.click("#map-modo-lista")
    pg.wait_for_selector("#mapa-overlay:not(.hidden) .map-no-grupo", timeout=5000)
    assert pg.get_attribute(".map-no-grupo", "data-nome") == "Praça de Cliviate"
    assert "Cliviate" in pg.inner_text("#map-onde") and "Praça de Cliviate" in pg.inner_text("#map-onde")
    # Cliviate aberta: os lugares de dentro aparecem, com as lojas.
    assert pg.locator(f"{_no('Cliviate')} > .map-filhos > .map-no").count() == 4
    assert "loja" in pg.inner_text(f"{_no('Forja de Cliviate')} > .map-linha")
    # Quem está na praça, e o grupo marcado.
    praca = pg.inner_text(f"{_no('Praça de Cliviate')}")
    assert "grupo aqui" in praca.lower() and "Guarda Tiel" in praca and "Velha Nana" in praca
    # A um passo: lojas e taverna ao lado, a cidade como saída.
    alcance = [el.get_attribute("data-nome") for el in
               pg.query_selector_all("#map-alcance .lcl-item")]
    assert set(alcance) == {"Forja de Cliviate", "Boticário da Mira", "Taverna do Caldeirão", "Cliviate"}
    assert pg.locator(f"{_no('Floresta das Brumas')} .map-ir").count() == 0, "longe não tem Ir até lá"
    # Paradeiro desconhecido e lugar citado sem registro.
    assert "Andarilho" in pg.inner_text("#map-sem")
    assert "sem registro" in pg.inner_text(f"{_no('Porto de Vhar')} > .map-linha").lower()
    assert not erros, erros[:3]


# ---------------------------------------------------------------------------
# O desenho: cada lugar é uma peça, dentro do disco da região dele
# ---------------------------------------------------------------------------

def _abrir_desenho(pg):
    pg.evaluate("() => window.Mapa._abrir('')")
    pg.wait_for_selector("#mapa-overlay:not(.hidden) .map-peca-grupo", timeout=5000)


def test_desenho_mostra_a_regiao_do_grupo_e_o_lugar_escolhido(pagina):
    pg, erros, _ = pagina
    _abrir_desenho(pg)
    assert pg.get_attribute("#map-modo-desenho", "aria-pressed") == "true"
    assert "Cliviate" in pg.inner_text(".map-centro")
    assert pg.get_attribute(".map-peca-grupo", "data-nome") == "Praça de Cliviate"
    dentro = pg.eval_on_selector_all(".map-peca:not(.map-peca-fora)", "els => els.map(e => e.dataset.nome)")
    assert set(dentro) == {"Praça de Cliviate", "Forja de Cliviate", "Boticário da Mira", "Taverna do Caldeirão"}
    # Abre no lugar do grupo: o painel diz quem está lá.
    painel = pg.inner_text("#map-painel")
    assert "Praça de Cliviate" in painel and "Guarda Tiel" in painel
    assert not erros, erros[:3]


def test_desenho_peca_escolhe_e_o_painel_leva_ate_la(pagina):
    pg, erros, _ = pagina
    _abrir_desenho(pg)
    pg.click(".map-peca[data-nome='Forja de Cliviate']")
    pg.wait_for_selector(".map-peca.on[data-nome='Forja de Cliviate']", timeout=3000)
    assert "Brom" in pg.inner_text("#map-painel")
    assert pg.is_visible("#mapa-overlay"), "escolher não pode fechar o mapa"
    pg.click("#map-painel button:has-text('Ir até lá')")
    pg.wait_for_function("() => window.__enviados.length === 1", timeout=3000)
    assert pg.evaluate("() => window.__enviados[0]") == "Vamos até Forja de Cliviate."
    assert not erros, erros[:3]


def test_desenho_do_mundo_todo_e_de_volta_para_dentro(pagina):
    pg, erros, _ = pagina
    _abrir_desenho(pg)
    pg.click(".map-mundo")
    pg.wait_for_selector(".map-peca[data-nome='Floresta das Brumas']", timeout=3000)
    pg.click(".map-peca[data-nome='Cliviate']")
    pg.click("#map-painel button:has-text('Ver por dentro')")
    pg.wait_for_selector(".map-peca[data-nome='Forja de Cliviate']", timeout=3000)
    assert "Cliviate" in pg.inner_text(".map-centro")
    assert not erros, erros[:3]


def test_desenho_as_pecas_nao_saem_da_mesa(pagina):
    pg, _, _ = pagina
    for largura, altura in ((1440, 900), (1366, 650), (1100, 800)):
        pg.set_viewport_size({"width": largura, "height": altura})
        _abrir_desenho(pg)
        pg.wait_for_timeout(400)
        fora = pg.evaluate("""() => {
          const m = document.getElementById('map-mesa').getBoundingClientRect();
          return [...document.querySelectorAll('#map-mesa .map-peca')].map(p => [p.dataset.nome, p.getBoundingClientRect()])
            .filter(([, r]) => r.left < m.left - 4 || r.right > m.right + 4 || r.top < m.top - 4 || r.bottom > m.bottom + 4)
            .map(([n]) => n);
        }""")
        assert not fora, (largura, altura, fora)


# O texto de cada nome (linha por linha) tem de caber no círculo em que a peça está.
NOME_FORA_DO_CIRCULO = """() => {
  const mesa = document.getElementById('map-mesa'), menores = [...mesa.querySelectorAll('.map-volta-menor')];
  const grande = mesa.querySelector('.map-volta:not(.map-volta-menor)'), ruins = [];
  mesa.querySelectorAll('.map-peca').forEach(p => {
    const volta = p.classList.contains('map-peca-fora') ? menores.shift() : grande;
    const v = volta.getBoundingClientRect(), cx = v.left + v.width / 2, cy = v.top + v.height / 2;
    const rot = p.querySelector('.map-rotulo'), caixa = rot.getBoundingClientRect(), faixa = document.createRange();
    faixa.selectNodeContents(rot);
    for (const l of faixa.getClientRects()) {
      if (l.top > caixa.bottom - 4) continue;              // a linha que as reticências escondem
      const x = Math.max(Math.abs(l.left - cx), Math.abs(l.right - cx)), y = Math.max(Math.abs(l.top + 2 - cy), Math.abs(l.bottom - 2 - cy));
      const passou = Math.hypot(x, y) - (v.width / 2 - 5);
      if (passou > 0) { ruins.push(`${rot.textContent}: ${Math.round(passou)}px`); break; }
    }
  });
  return ruins; }"""


def _campanha_de_nomes_longos():
    import capturar_telas as cap
    estado = copy.deepcopy(cap.MAPA)
    estado["saque_proposto"] = None
    lugar = lambda n, pai="": {"name": n, "dentro_de": pai, "details": "", "notes": "", "description": "."}
    cidade = "Ravenclown"
    nomes = [lugar(cidade), lugar("Cartório do Magistrado da Coroa"), lugar("Floresta Sussurrante"),
             lugar("Forja do Torbin (loja)"), lugar("Portões de Ravenclown")]
    nomes += [lugar(n, cidade) for n in ("Forja do Torbin", "Cartório do Magistrado", "Botica do Alquimista Cauteloso",
                                         "Taverna do Javali Trôpego", "Biblioteca dos Sussurros", "Catedral da Luz Eterna",
                                         "Mercado das Especiarias", "Quartel da Guarda Escarlate")]
    estado["locations"] = {n["name"].lower(): n for n in nomes}
    estado["current_location"] = "Forja do Torbin"
    # Três pessoas em cada região vizinha: são elas que o desenho põe na faixa.
    for i, n in enumerate(nomes[1:5] * 3):
        estado["characters"][f"vizinho {i}"] = {"name": f"Vizinho {i}", "local": n["name"], "description": "", "status": "vivo",
                                                  "traits": "", "notes": "", "sheet": None, "inventario": [], "habilidades": []}
    return estado


@pytest.mark.parametrize("quantos", [4, 6, 8])
def test_desenho_os_nomes_cabem_nos_circulos(pagina, quantos):
    import requests
    pg, _, url = pagina
    estado = _campanha_de_nomes_longos()
    dentro = [k for k, v in estado["locations"].items() if v["dentro_de"]]
    for k in dentro[quantos:]:
        del estado["locations"][k]
    requests.post(f"{url}/__estado", json=estado, timeout=10)
    for largura, altura in ((1836, 916), (1440, 900), (1366, 650), (1100, 800)):
        pg.set_viewport_size({"width": largura, "height": altura})
        _abrir_desenho(pg)
        pg.wait_for_selector(".map-centro[data-nome='Ravenclown']", timeout=5000)
        pg.wait_for_timeout(400)
        assert pg.locator(".map-peca-fora[data-nome='Cartório do Magistrado da Coroa']").count() == 1
        pecas = pg.locator(".map-peca:not(.map-peca-fora)").count()
        assert pecas == quantos or (largura == 1100 and pecas == 5)
        assert pg.evaluate(NOME_FORA_DO_CIRCULO) == [], (largura, altura)
        # E nenhuma peça cobre outra, nem o nome da região.
        assert pg.evaluate('''() => {
          const r = [...document.querySelectorAll('#map-mesa .map-peca:not(.map-peca-fora) :is(.map-disco, .map-rotulo), #map-mesa .map-centro b')]
            .map(e => { const f = document.createRange(); f.selectNodeContents(e); return [e, e.matches('.map-disco') ? e.getBoundingClientRect() : f.getBoundingClientRect()]; });
          const ruins = [];
          r.forEach(([a, x], i) => r.slice(i + 1).forEach(([b, y]) => {
            if (a.parentElement !== b.parentElement && x.left < y.right - 3 && y.left < x.right - 3 && x.top < y.bottom - 3 && y.top < x.bottom - 3) ruins.push(a.parentElement.innerText + ' x ' + b.parentElement.innerText);
          }));
          return ruins; }''') == [], (largura, altura)


def test_celular_so_tem_a_lista(pagina):
    pg, _, _ = pagina
    pg.set_viewport_size({"width": 390, "height": 844})
    pg.evaluate("() => window.Mapa._abrir('')")
    pg.wait_for_selector("#map-arvore .map-no-grupo", timeout=5000)
    assert pg.is_hidden("#map-mesa") and pg.is_hidden("#map-modo-desenho")


def test_abrir_e_fechar_um_ramo(pagina):
    pg, _, _ = pagina
    _abrir(pg)
    taverna = _no("Taverna do Caldeirão")
    assert pg.locator(f"{taverna} > .map-filhos").count() == 0, "fora do caminho do grupo começa fechada"
    pg.click(f"{taverna} > .map-linha .map-seta")
    pg.wait_for_selector(f"{taverna} > .map-filhos {_so_no('Porão da Taverna')}", timeout=3000)
    # O porão tem gente, mas só abre com o próprio clique.
    assert "Velho Osric" not in pg.inner_text(_no("Porão da Taverna"))
    assert "1 pessoa" in pg.inner_text(f"{_no('Porão da Taverna')} > .map-linha")
    pg.click(f"{taverna} > .map-linha .map-seta")
    pg.wait_for_function(
        f"() => !document.querySelector(\"{taverna} > .map-filhos\")", timeout=3000)


def test_busca_por_pessoa_mostra_so_o_ramo_dela(pagina):
    pg, _, _ = pagina
    _abrir(pg)
    pg.fill("#map-busca", "osric")
    pg.wait_for_selector(".map-pessoa.map-casou", timeout=3000)
    assert "Velho Osric" in pg.inner_text(".map-pessoa.map-casou")
    # O porão aparece aberto dentro da taverna; a floresta some.
    assert pg.locator(f"{_no('Taverna do Caldeirão')} {_so_no('Porão da Taverna')}").count() == 1
    assert pg.locator(_no("Floresta das Brumas")).count() == 0
    # Busca por lugar, sem acento.
    pg.fill("#map-busca", "boticario")
    pg.wait_for_selector(f"{_no('Boticário da Mira')} .map-nome.map-casou", timeout=3000)
    pg.fill("#map-busca", "nada disso existe")
    pg.wait_for_function("() => document.getElementById('map-arvore').textContent.includes('Nada encontrado')",
                         timeout=3000)


def test_ir_ate_la_manda_a_fala_do_jogador(pagina):
    pg, erros, _ = pagina
    _abrir(pg)
    pg.click(f"{_no('Taverna do Caldeirão')} > .map-linha .map-ir")
    pg.wait_for_function("() => window.__enviados.length === 1", timeout=3000)
    assert pg.evaluate("() => window.__enviados[0]") == "Vamos até Taverna do Caldeirão."
    assert pg.is_hidden("#mapa-overlay")
    assert not erros, erros[:3]


def test_mestre_ocupado_nao_manda_nada(pagina):
    pg, _, _ = pagina
    _abrir(pg)
    pg.evaluate("() => { waiting = true; }")
    pg.click("#map-arvore .map-no[data-nome='Forja de Cliviate'] > .map-linha .map-ir")
    pg.wait_for_timeout(300)
    assert pg.evaluate("() => window.__enviados.length") == 0
    assert "Aguarde" in pg.inner_text("#map-msg")
    pg.evaluate("() => { waiting = false; }")


def test_lugar_abre_a_ficha_do_local_e_pessoa_a_do_personagem(pagina):
    pg, _, _ = pagina
    _abrir(pg)
    pg.click(f"{_no('Forja de Cliviate')} > .map-linha .map-nome")
    pg.wait_for_function("() => document.getElementById('lcl-nome').textContent === 'Forja de Cliviate'",
                         timeout=5000)
    assert pg.is_hidden("#mapa-overlay")

    # E a ficha do local volta ao mapa, com o lugar em foco.
    pg.click("#lcl-mapa")
    pg.wait_for_selector(f"#mapa-overlay:not(.hidden) {_no('Forja de Cliviate')}.map-foco", timeout=5000)
    assert pg.is_hidden("#local-overlay")

    pg.click(f"{_no('Praça de Cliviate')} .map-pessoa:has-text('Guarda Tiel')")
    pg.wait_for_function("() => document.getElementById('psn-nome').textContent === 'Guarda Tiel'",
                         timeout=5000)
    assert pg.is_visible("#pessoa-overlay")
    assert pg.is_hidden("#mapa-overlay")


def test_ver_no_mapa_de_um_lugar_fechado_abre_ate_ele(pagina):
    pg, _, _ = pagina
    pg.evaluate("() => window.Locais._abrir('Porão da Taverna')")
    pg.wait_for_function("() => document.getElementById('lcl-nome').textContent === 'Porão da Taverna'",
                         timeout=5000)
    pg.click("#lcl-mapa")
    # No desenho, o mapa entra na região do lugar e já o traz escolhido.
    pg.wait_for_selector("#mapa-overlay:not(.hidden) .map-peca.on[data-nome='Porão da Taverna']", timeout=5000)
    assert "Porão da Taverna" in pg.inner_text("#map-painel")
    pg.click("#map-modo-lista")
    pg.wait_for_selector(f"#mapa-overlay:not(.hidden) {_no('Porão da Taverna')}.map-foco", timeout=5000)


def test_saque_nao_abre_por_cima_do_mapa(pagina):
    import capturar_telas as cap
    import requests
    pg, _, url = pagina
    _abrir(pg)
    requests.post(f"{url}/__estado", json=copy.deepcopy(cap.SAQUE), timeout=10)
    pg.evaluate("() => window.sincronizarTelas()")
    pg.wait_for_timeout(1000)
    assert pg.is_hidden("#loot-overlay"), "o saque abriu por cima do mapa"
    pg.evaluate("() => window.Mapa._fechar()")
    pg.wait_for_selector("#loot-overlay:not(.hidden)", timeout=5000)


def test_novo_local_abre_o_editor(pagina):
    pg, _, _ = pagina
    _abrir(pg)
    pg.click("#map-novo")
    pg.wait_for_selector("#edit-overlay:not(.hidden)", timeout=5000)
    assert "Local" in pg.text_content("#edit-type")
    assert pg.is_hidden("#mapa-overlay")
