"""
test_rapida_navegador.py

As telas da missão rápida (static/js/rapida.js): sortear, guardar uma e trocar
as outras, trazer de volta, trocar um herói, começar a jogar; e, no jogo, o fim
da missão e o resultado. Só a IA e o banco são de mentira.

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

from test_rapida import EPILOGO, ROTEIRO, SORTEIO  # noqa: E402

pytestmark = pytest.mark.slow

OUTRAS = {"missoes": [{"titulo": "O Sino Debaixo do Lago", "gancho": "O sino chama vocês.", "perigo": "medio"},
                      {"titulo": "Três Dias Até a Coroação", "gancho": "A coroa sumiu.", "perigo": "baixo"}]}


@pytest.fixture(scope="module")
def app_no_ar():
    import capturar_telas as cap
    campanha = json.loads((RAIZ / "scripts" / "temp.json").read_text(encoding="utf-8"))
    nome = campanha.get("name") or "Crônicas de Oakhaven"
    campanha["name"] = nome
    url, parar = cap._subir_servidor(campanha, nome)
    try:
        yield url, nome, cap, campanha
    finally:
        parar()


@pytest.fixture(params=[(1440, 900), (375, 812)], ids=["computador", "celular"])
def mesa(app_no_ar, monkeypatch, request):
    import server
    from playwright.sync_api import sync_playwright
    from rpg import database

    url, nome, cap, base = app_no_ar
    ia, banco = [], {nome: base}
    monkeypatch.setattr(server, "_chave_do_usuario", lambda data=None: "chave-de-teste")

    def modelo(*a, **k):
        r = ia.pop(0)
        if isinstance(r, Exception):
            raise r
        return json.dumps(r, ensure_ascii=False)
    monkeypatch.setattr(server, "_texto_do_modelo", modelo)
    monkeypatch.setattr(database, "campaign_exists", lambda u, n: n in banco)
    monkeypatch.setattr(database, "get_campaign", lambda u, n: copy.deepcopy(banco.get(n)))
    monkeypatch.setattr(database, "save_campaign", lambda u, n, d, *a: banco.__setitem__(n, copy.deepcopy(d)) or 1)
    monkeypatch.setattr(database, "regravar_campanha", lambda u, n, d: banco.__setitem__(n, copy.deepcopy(d)) or 1)
    server._rate_buckets.clear()
    server._rascunhos_rapida.clear()

    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        larg, alt = request.param
        ctx = nav.new_context(viewport={"width": larg, "height": alt})
        ctx.add_init_script(cap._script_de_semente(nome, "pergaminho", cap.HISTORICO))
        pg = ctx.new_page()
        pg.erros = []
        pg.on("pageerror", lambda e: pg.erros.append(str(e)))
        pg.ia, pg.banco, pg.url_base, pg.nome, pg.celular = ia, banco, url, nome, larg < 761
        yield pg
        nav.close()
        assert not pg.erros, pg.erros[:3]


def _menu(pg):
    pg.goto(f"{pg.url_base}/menu.html", wait_until="networkidle")
    pg.evaluate("() => { window._chaveQueFalta = () => null; }")
    pg.locator(".tb-nova", has_text="Missão rápida").click()
    pg.wait_for_selector("#rapida-overlay:not(.hidden)")


def _titulos(pg):
    return pg.locator(".mr-missao .mr-tit").all_inner_texts()


def _sortear(pg, resposta, espera):
    pg.ia.append(resposta)
    pg.locator("#rapida-sortear").click()
    pg.wait_for_function("t => document.querySelector('#rapida-corpo').innerText.toLowerCase().includes(t.toLowerCase())", arg=espera, timeout=8000)


def _nada_sai_da_tela(pg, id_):
    assert pg.evaluate("i => { const c = document.getElementById(i); return c.scrollWidth - c.clientWidth; }", id_) <= 1


def test_sortear_guardar_e_trocar_as_outras(mesa):
    pg = mesa
    _menu(pg)
    _nada_sai_da_tela(pg, "rapida-corpo")
    _sortear(pg, SORTEIO, "A Última Safra")
    assert len(_titulos(pg)) == 3
    # Três missões, três paisagens.
    artes = pg.evaluate("() => [...document.querySelectorAll('.mr-missao > .peca')].map(p => p.querySelector('path').getAttribute('fill') + p.querySelector('g[clip-path] > g').innerHTML.length)")
    assert len(set(artes)) == 3, artes
    pg.locator(".mr-guardar").first.click()
    assert pg.locator(".mr-guardar[aria-pressed=true]").count() == 1
    _sortear(pg, OUTRAS, "O Sino Debaixo do Lago")
    nomes = [t.lower() for t in _titulos(pg)]
    assert nomes == ["o farol que acende sozinho", "o sino debaixo do lago", "três dias até a coroação"]
    assert pg.locator(".mr-nova").count() == 2
    _nada_sai_da_tela(pg, "rapida-corpo")

    if pg.celular:
        pg.locator(".mr-ver-vistas").click()
    pg.locator(".mr-vista", has_text="A Última Safra").click()
    assert "a última safra" in [t.lower() for t in _titulos(pg)]
    assert "três dias até a coroação" not in [t.lower() for t in _titulos(pg)]

    # Recarregar não joga fora o que estava na mesa.
    antes = _titulos(pg)
    _menu(pg)
    assert _titulos(pg) == antes


def test_da_para_descer_ate_o_fim_em_todas_as_telas(mesa):
    """Numa janela baixa, o que não cabe tem de rolar: a escolha ficou presa
    quando a regra do grupo grande pegou também o botão "Ver missão"."""
    pg = mesa
    pg.set_viewport_size({"width": 375 if pg.celular else 1440, "height": 640})
    _menu(pg)
    _sortear(pg, SORTEIO, "A Última Safra")
    chega = """s => { const e = [...document.querySelectorAll(s)].pop(); e.scrollIntoView({ block: 'end' });
        const r = e.getBoundingClientRect(), y = r.bottom - 4;
        let c = e.parentElement, dentro = true;
        for (; c; c = c.parentElement) if (getComputedStyle(c).overflowY !== 'visible') {
            const k = c.getBoundingClientRect(); if (y > k.bottom + 1 || y < k.top) dentro = false; }
        // scrollIntoView move até o que o jogador não consegue rolar. O menu, atrás, não conta.
        for (c = e.parentElement; c && c !== document.body; c = c.parentElement) if (getComputedStyle(c).overflowY === 'hidden' && c.scrollTop > 0) dentro = false;
        return dentro && y <= innerHeight; }"""
    assert pg.evaluate(chega, ".mr-denovo"), "não chega ao fim da escolha"
    assert pg.celular or pg.evaluate(chega, ".mr-vistas"), "não chega às já vistas"
    pg.ia.append(ROTEIRO)
    pg.locator(".mr-acoes .tb-botao").first.click()
    pg.wait_for_selector(".mr-aberta")
    assert pg.evaluate(chega, ".mr-heroi"), "não chega ao último herói"
    assert pg.evaluate(chega, "#rapida-jogar"), "não chega ao botão de jogar"


def test_a_mesa_volta_a_ter_tres_depois_de_uma_jogada(mesa):
    """A jogada sai da mesa, e o sorteio só trocava as duas que ficaram."""
    pg = mesa
    _menu(pg)
    _sortear(pg, SORTEIO, "A Última Safra")
    jogada = pg.evaluate("""() => { const g = JSON.parse(localStorage.rpg_rapida); g.vistas = [g.mesa.pop()];
        localStorage.rpg_rapida = JSON.stringify(g); return g.vistas[0].titulo; }""")
    _menu(pg)
    assert len(_titulos(pg)) == 2 and pg.locator(".mr-lugar").count() == 1
    _nada_sai_da_tela(pg, "rapida-corpo")
    # Só o lugar vago: as duas da mesa ficam.
    ficam = _titulos(pg)
    pg.ia.append({"missoes": [OUTRAS["missoes"][0]]})
    pg.locator(".mr-lugar button").click()
    pg.wait_for_function("() => document.querySelectorAll('.mr-missao').length === 3", timeout=8000)
    assert _titulos(pg)[:2] == ficam and pg.locator(".mr-lugar").count() == 0

    # Com o lugar vago, "Sortear outras" pede e recebe três.
    pg.evaluate("""() => { const g = JSON.parse(localStorage.rpg_rapida); g.mesa.pop(); localStorage.rpg_rapida = JSON.stringify(g); }""")
    _menu(pg)
    novas = {"missoes": [{"titulo": f"Missão {n}", "gancho": "Algo mudou na vila.", "perigo": "baixo"} for n in ("Azul", "Verde", "Rubra")]}
    _sortear(pg, novas, "Missão Rubra")
    assert len(_titulos(pg)) == 3

    # A vista volta para o lugar vago, sem tirar nenhuma.
    pg.evaluate("""() => { const g = JSON.parse(localStorage.rpg_rapida); g.mesa.pop(); localStorage.rpg_rapida = JSON.stringify(g); }""")
    _menu(pg)
    ficam = _titulos(pg)
    if pg.celular:
        pg.locator(".mr-ver-vistas").click()
    pg.locator(".mr-vista", has_text=jogada).click()
    assert _titulos(pg)[:2] == ficam and _titulos(pg)[2].lower() == jogada.lower()


def test_falha_da_ia_mantem_a_mesa_e_diz_por_que(mesa):
    pg = mesa
    _menu(pg)
    _sortear(pg, SORTEIO, "A Última Safra")
    _sortear(pg, RuntimeError("503 UNAVAILABLE"), "sobrecarregado")
    assert len(_titulos(pg)) == 3 and pg.locator("#rapida-sortear").is_enabled()


def test_ver_a_missao_trocar_um_heroi_e_jogar(mesa):
    pg = mesa
    _menu(pg)
    _sortear(pg, SORTEIO, "A Última Safra")
    # Cada missão da mesa tem um nível, e ele aparece no cartão.
    niveis = [int(t.split("Nível ")[1][0]) for t in pg.locator(".mr-missao .mr-dados").all_inner_texts()]
    assert len(set(niveis)) == 3
    nivel = niveis[0]
    pg.ia.append(ROTEIRO)
    pg.locator(".mr-acoes .tb-botao").first.click()
    pg.wait_for_selector(".mr-aberta")
    tela = pg.locator("#rapida-corpo").inner_text()
    assert f"nível {nivel}" in tela.lower()
    assert "Anselmo" not in tela and "travessia" not in tela.lower() and "Achar um jeito" not in tela
    _nada_sai_da_tela(pg, "rapida-corpo")

    pg.ia.append({"grupo": [{"nome": "Caio", "classe": "guerreiro", "raca": "humano", "vinculo": "Forjou o sino."}]})
    pg.locator(".mr-heroi").nth(2).get_by_role("button", name="Trocar").click()
    pg.wait_for_selector(".mr-heroi:has-text('Caio')")
    pg.locator(".mr-heroi", has_text="Caio").get_by_role("button", name="Jogar com").click()
    assert "Caio" in pg.locator(".mr-heroi.voce").inner_text()

    # Voltar do aparelho: desta tela para as missões, e de lá para o menu.
    pg.wait_for_timeout(300)
    pg.evaluate("() => { history.back(); }")
    pg.wait_for_selector(".mr-missao")
    pg.locator(".mr-acoes .tb-botao").first.click()      # já escrita: não gasta outro pedido
    pg.wait_for_selector(".mr-aberta")
    pg.locator(".mr-heroi", has_text="Caio").get_by_role("button", name="Jogar com").click()

    pg.route("**/api/chat", lambda r: r.fulfill(status=200, content_type="text/event-stream", body='data: {"type": "done"}\n\n'))
    pg.locator("#rapida-jogar").click()
    pg.wait_for_url("**/game.html", timeout=15000)
    c = pg.banco["O Farol que Acende Sozinho"]
    assert c["protagonist"] == "Caio" and c["characters"]["caio"]["sheet"]["nivel"] == nivel
    assert c["rapida"]["pontos"]["inicio"] and c["rapida"]["etapa"] == 0


@pytest.mark.parametrize("herois", [1, 5])
def test_a_tela_do_grupo_com_um_e_com_cinco(mesa, herois):
    pg = mesa
    _menu(pg)
    _sortear(pg, {"missoes": [{**m, "herois": herois} for m in SORTEIO["missoes"]]}, "A Última Safra")
    if herois == 1:       # o caso comum do menu é com fichas, e aí são dois no mínimo
        assert "2 heróis" in pg.locator(".mr-missao").first.inner_text()
        pg.evaluate("() => { Rapida.mudar('dnd', false); }")
        _sortear(pg, {"missoes": [{**m, "herois": 1} for m in OUTRAS["missoes"]]}, "O Sino Debaixo do Lago")
    assert ("1 herói" if herois == 1 else "5 heróis") in pg.locator(".mr-missao").first.inner_text()
    gente = [{"nome": n, "classe": c, "raca": "meio-elfo", "papel": "Pescadora", "descricao": "Alta.",
              "vinculo": "Perdeu alguém na última maré e jurou nunca mais dormir longe do farol."} for n, c in
             (("Iara", "patrulheiro"), ("Bento", "clérigo"), ("Dalva", "ladino"), ("Corina", "feiticeiro"), ("Teodoro", "bardo"))]
    pg.ia.append({**ROTEIRO, "grupo": gente})
    pg.locator(".mr-acoes .tb-botao").first.click()
    pg.wait_for_selector(".mr-aberta")
    assert pg.locator(".mr-heroi").count() == herois
    assert pg.get_by_role("button", name="Sortear outro herói" if herois == 1 else "Sortear outro grupo").count() == 1
    _nada_sai_da_tela(pg, "rapida-corpo")
    # Com muita gente, o botão de jogar continua na tela, e a lista não pula ao
    # escolher quem está no fim dela.
    assert pg.evaluate("() => { const b = document.getElementById('rapida-jogar').getBoundingClientRect(); return b.bottom <= innerHeight && b.top > 0; }")
    if herois == 5:
        rolagem = "() => document.querySelector('.mr-grupo').scrollTop + document.getElementById('rapida-corpo').scrollTop"
        pg.locator(".mr-heroi").last.get_by_role("button", name="Jogar com").scroll_into_view_if_needed()
        antes = pg.evaluate(rolagem)
        pg.locator(".mr-heroi").last.get_by_role("button", name="Jogar com").click()
        assert "Teodoro" in pg.locator(".mr-heroi.voce").inner_text() and antes > 0
        assert abs(pg.evaluate(rolagem) - antes) < 60


def test_o_romance_fala_de_romance(mesa):
    pg = mesa
    _menu(pg)
    pg.evaluate("() => Rapida.mudar('genero', 'romance')")
    amor = {"missoes": [{**m, "herois": 2, "final": "declarar"} for m in SORTEIO["missoes"]]}
    _sortear(pg, amor, "A Última Safra")
    tela = pg.locator("#rapida-corpo").inner_text()
    assert "Drama médio" in tela and "2 pessoas" in tela and "Mais intensa" in tela and "Mais doce" in tela
    assert "Perigo" not in tela and "heróis" not in tela and "combate" not in tela
    artes = pg.evaluate("() => [...document.querySelectorAll('.mr-missao > .peca')].map(p => p.querySelector('g[clip-path] > g').innerHTML.length)")
    assert len(set(artes)) == 3, "três missões, três paisagens"
    pg.ia.append(ROTEIRO)
    pg.locator(".mr-acoes .tb-botao").first.click()
    pg.wait_for_selector(".mr-aberta")
    tela = pg.locator("#rapida-overlay").inner_text().lower()
    assert "as pessoas" in tela and "sortear outras" in tela and "vitória" not in tela
    # No celular um título comprido quebrava no meio da palavra, ao lado do botão.
    assert pg.evaluate("() => { const h = document.querySelector('.mr-grupo h3'); return h.offsetHeight / parseFloat(getComputedStyle(h).fontSize); }") < 1.8
    _nada_sai_da_tela(pg, "rapida-corpo")


def test_trocar_uma_magia_antes_de_jogar(mesa):
    pg = mesa
    _menu(pg)
    # O jogador também escolhe o nível, e todas vêm nele.
    if pg.celular and not pg.locator(".mr-niveis").is_visible():
        pg.locator(".mr-cresumo .mr-mini").click()
    pg.get_by_role("button", name="Nível 3").click()
    _sortear(pg, SORTEIO, "A Última Safra")
    pg.ia.append(ROTEIRO)
    pg.locator(".mr-acoes .tb-botao").first.click()
    pg.wait_for_selector(".mr-aberta")
    bento = pg.locator(".mr-heroi", has_text="Bento")
    assert "Domínio da Vida" in bento.inner_text() and "Chama Sagrada" in bento.inner_text()
    assert not pg.locator(".mr-heroi", has_text="Dalva").get_by_role("button", name="magias").count()
    bento.get_by_role("button", name="magias").click()
    pg.wait_for_selector(".mr-livro")
    _nada_sai_da_tela(pg, "rapida-corpo")

    # Cheio: pôr outra explica o que fazer, em vez de não reagir.
    pg.locator("#mg-silence").click()
    assert "Tire uma" in pg.locator(".mr-recado").inner_text()
    pg.locator("#mg-bless").click()
    pronto = pg.locator(".mr-livro .tb-ouro")
    assert "Falta 1" in pronto.inner_text() and pronto.is_disabled()
    pg.locator("#mg-silence").click()
    pronto.click()
    pg.wait_for_selector(".mr-grupo")

    # Voltar do aparelho sai da lista sem guardar, e fica no grupo.
    pg.locator(".mr-heroi", has_text="Bento").get_by_role("button", name="magias").click()
    pg.wait_for_selector(".mr-livro")
    assert pg.locator("#mg-silence").get_attribute("aria-pressed") == "true"
    assert pg.locator("#mg-bless").get_attribute("aria-pressed") == "false"
    pg.wait_for_timeout(300)
    pg.evaluate("() => { history.back(); }")
    pg.wait_for_selector(".mr-grupo")


def _partida(pg, derrota=False):
    """Uma missão na última etapa, terminada ou não, como a campanha aberta."""
    from rpg import rapida
    r = {"id": "x", "genero": "fantasia", "dnd": True, "tamanho": "curta",
         "missao": rapida.limpar_sorteio(SORTEIO)[0], "roteiro": rapida.limpar_roteiro(ROTEIRO, "curta", True)}
    c = rapida.montar_campanha(r)
    q = next(iter(c["quests"].values()))
    q["objetivos"] = [{"texto": e["objetivo"], "feito": i < 2} for i, e in enumerate(ROTEIRO["etapas"])]
    c["rapida"]["etapa"] = 2
    for ponto in ("inicio", "etapa"):
        c["rapida"]["pontos"][ponto] = {"campanha": {k: copy.deepcopy(v) for k, v in c.items() if k != "rapida"}, "rapida": {
            k: copy.deepcopy(v) for k, v in c["rapida"].items() if k not in ("pontos", "fim")}, "ultima_fala": None}
    if derrota:
        c["rapida"]["fim"] = {"resultado": "derrota", "turno": 12, "notas": "", "avisado": True}
        q["status"] = "falhou"
    return c


def _entrar(pg, campanha):
    import requests
    from rpg import memory
    import capturar_telas as cap
    requests.post(f"{pg.url_base}/__estado", json={}, timeout=10)
    memory.bind(cap.USER_ID, pg.nome)
    memory.campaign.update(copy.deepcopy(campanha))
    pg.goto(f"{pg.url_base}/game.html", wait_until="networkidle")


def test_o_fim_nao_cobre_a_ultima_narracao(mesa):
    """Cumprida a última etapa, a conversa segue; quem encerra é o jogador, e só
    então o campo dá lugar ao resultado."""
    pg = mesa
    from rpg import memory, rapida
    import capturar_telas as cap
    _entrar(pg, _partida(pg))
    pg.evaluate("() => { window.__fins = []; window.Anim.missaoAcabou = (corpo, d) => window.__fins.push(corpo.querySelector('.mr-faixa') ? d : 'cedo'); }")
    assert not pg.locator(".mr-acabou").count() and pg.locator("#chat-input").is_visible()
    if not pg.celular:
        assert "etapa 3" in pg.locator("#sb-missao").inner_text().lower()

    def ultimo_turno(rota):
        memory.bind(cap.USER_ID, pg.nome)
        rapida.marcar("Apagar a chama")
        rapida.depois_do_turno("x")
        rota.fulfill(status=200, content_type="text/event-stream", body=
                     'data: {"type": "text", "content": "A chama se apaga."}\n\ndata: {"type": "missao_rapida", "tipo": "desfecho", "feitos": ["Apagar a chama"]}\n\ndata: {"type": "done"}\n\n')
    pg.route("**/api/chat", ultimo_turno)
    pg.ia.append(EPILOGO)
    pg.fill("#chat-input", "Apago a chama.")
    pg.locator("#send-btn").click()
    pg.wait_for_selector(".mr-desfecho", timeout=8000)
    assert pg.locator("#rapida-fim-overlay").evaluate("e => e.classList.contains('hidden')")
    assert not pg.locator(".mr-acabou").count() and pg.locator("#chat-input").is_enabled(), "ainda dá para falar"
    assert "Missão cumprida" in pg.locator("#chat-history").inner_text()

    pg.locator("#rapida-encerrar").click()
    pg.get_by_role("button", name="Ainda não").click()
    assert pg.locator(".mr-desfecho").is_visible()
    pg.locator("#rapida-encerrar").click()
    pg.get_by_role("button", name="Encerrar", exact=True).click()
    pg.wait_for_selector(".mr-fim", timeout=8000)
    assert not pg.locator(".mr-desfecho").count() and not pg.locator("#chat-input").is_visible()
    # O epílogo chegou depois de a tela abrir, e o carimbo esperou por ele.
    assert pg.evaluate("() => window.__fins") == ["vitoria"]
    tela = pg.locator("#rapida-fim-corpo").inner_text()
    assert "Tomé voltou" in tela and "prefeito" not in tela
    _nada_sai_da_tela(pg, "rapida-fim-corpo")
    pg.get_by_role("button", name="Revelar").click()
    pg.wait_for_selector(".mr-revelados")
    assert "O prefeito sabia" in pg.locator(".mr-revelados").inner_text()

    # Voltar do aparelho relê a conversa, sem sair da partida.
    pg.wait_for_timeout(300)
    pg.evaluate("() => { history.back(); }")
    pg.wait_for_function("() => document.getElementById('rapida-fim-overlay').classList.contains('hidden')")
    assert pg.url.endswith("/game.html")


def test_abrir_a_missao_perdida_cai_no_resultado_e_deixa_tentar(mesa):
    pg = mesa
    pg.ia.append(RuntimeError("503 UNAVAILABLE"))
    _entrar(pg, _partida(pg, derrota=True))
    pg.wait_for_selector(".mr-fim", timeout=8000)
    tela = pg.locator("#rapida-fim-corpo").inner_text()
    assert "sobrecarregado" in tela and "parou aqui" in tela
    pg.ia.append(EPILOGO)
    pg.get_by_role("button", name="Escrever o epílogo").click()
    pg.wait_for_function("() => document.querySelector('.mr-centro').innerText.includes('Tomé voltou')", timeout=8000)

    pg.route("**/api/chat", lambda r: r.fulfill(status=200, content_type="text/event-stream", body='data: {"type": "done"}\n\n'))
    with pg.expect_navigation(timeout=15000):
        pg.get_by_role("button", name="Tentar de novo daqui").click()
    pg.wait_for_load_state("networkidle")
    assert pg.banco[pg.nome]["rapida"]["fim"] == {} and len(pg.banco[pg.nome]["rapida"]["anteriores"]) == 1
    assert not pg.locator(".mr-acabou").count() and pg.locator("#chat-input").is_visible()


def test_outra_missao_abre_a_escolha_no_menu(mesa):
    pg = mesa
    pg.ia.append(EPILOGO)
    _entrar(pg, _partida(pg, derrota=True))
    pg.wait_for_selector(".mr-fim", timeout=8000)
    pg.get_by_role("button", name="Outra missão").click()
    pg.wait_for_selector("#rapida-overlay:not(.hidden)", timeout=10000)


def test_o_livro_de_missoes_e_so_leitura(mesa):
    pg = mesa
    _entrar(pg, _partida(pg))
    pg.evaluate("() => window.Missoes._abrir()")
    pg.wait_for_selector(".msn-cartao")
    assert pg.locator(".msn-objetivo input:not([disabled])").count() == 0
    assert not pg.locator("#msn-nova-btn").is_visible() and not pg.locator(".msn-editar, .msn-abandonar").count()
