"""
test_animacoes_navegador.py

As animações do jogo (static/js/animacoes.js e static/css/animacoes.css) e a
escolha de animações.

A aparência se confere nas capturas; aqui se prova o que não pode quebrar:
  • a escolha nas configurações ("Seguir o sistema", "Ligadas", "Desligadas")
    fica guardada, e "Seguir o sistema" obedece ao reduzir movimento do
    aparelho;
  • o estado certo aparece na hora: a animação é só o caminho até ele, e no
    fim não sobra nada fora do lugar, escondido ou por cima da tela;
  • desligadas, nada disto roda: nem partícula, nem cópia, nem espera;
  • cada acontecimento chama a sua cena (o golpe, a viagem, a compra, o dia
    que vira), e só quando ele acontece.

As capturas e os outros testes rodam com as animações desligadas
(capturar_telas._script_de_semente); aqui elas são ligadas de propósito.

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
    import requests

    campanha = json.loads((RAIZ / "scripts" / "temp.json").read_text(encoding="utf-8"))
    nome = campanha.get("name") or "Crônicas de Oakhaven"
    campanha["name"] = nome
    url, parar = cap._subir_servidor(campanha, nome)
    try:
        requests.post(f"{url}/__estado", json=copy.deepcopy(cap.DIARIO), timeout=10)
        yield url, nome, cap
    finally:
        parar()


@pytest.fixture
def abrir(app_no_ar):
    """abrir(caminho, animacoes='ligadas', movimento='no-preference') -> (pg, erros)"""
    from playwright.sync_api import sync_playwright

    url, nome, cap = app_no_ar
    pw = sync_playwright().start()
    nav = pw.chromium.launch()

    def _abrir(caminho, animacoes="ligadas", movimento="no-preference"):
        ctx = nav.new_context(viewport={"width": 1440, "height": 900}, reduced_motion=movimento)
        ctx.add_init_script(cap._script_de_semente(nome, "pergaminho", cap.HISTORICO))
        ctx.add_init_script(f"localStorage.setItem('rpg_animacoes', {json.dumps(animacoes)});")
        ctx.add_init_script(CONTA_CAPITULOS)
        pg = ctx.new_page()
        erros = []
        pg.on("pageerror", lambda e: erros.append(str(e)))
        pg.goto(f"{url}{caminho}", wait_until="networkidle")
        return pg, erros

    try:
        yield _abrir
    finally:
        nav.close()
        pw.stop()


# Conta os cartões de capítulo criados desde a carga: sem animações ele dura
# um centésimo de milissegundo e sumiria antes de qualquer verificação.
CONTA_CAPITULOS = """
  window.__capitulos = 0;
  new MutationObserver(ms => ms.forEach(m => m.addedNodes.forEach(n => {
    if (n.classList && n.classList.contains('capitulo-novo')) window.__capitulos++;
  }))).observe(document, {childList: true, subtree: true});
"""


# Anota cada chamada a uma cena (Anim.x) sem mudar o que ela faz.
def _espiar(pg, *nomes):
    pg.evaluate("""(nomes) => { window.__cenas = [];
        nomes.forEach(n => { const de_verdade = window.Anim[n];
            window.Anim[n] = (...a) => { window.__cenas.push([n, ...a.map(x => typeof x === 'object' || typeof x === 'function' ? !!x : x)]);
                                         return de_verdade(...a); }; }); }""", list(nomes))


def _cenas(pg):
    return pg.evaluate("() => window.__cenas")


def _terminar(pg):
    pg.evaluate("() => document.getAnimations().forEach(a => { try { a.finish(); } catch (_) {} })")


# --- A escolha ---------------------------------------------------------------

@pytest.mark.parametrize("escolha, movimento, ligadas", [
    ("sistema", "no-preference", True),
    ("sistema", "reduce", False),
    ("ligadas", "reduce", True),                  # quem escolheu vence o aparelho
    ("desligadas", "no-preference", False),
])
def test_escolha_e_o_reduzir_movimento_do_aparelho(abrir, escolha, movimento, ligadas):
    pg, erros = abrir("/game.html", escolha, movimento)
    assert pg.evaluate("() => animacoesLigadas()") is ligadas
    assert pg.evaluate("() => document.documentElement.classList.contains('anim-on')") is ligadas
    pg.evaluate("() => { Anim.explodir(200, 200); Anim.palavra(200, 200, 'Oi'); }")
    assert (pg.locator(".fx-palavra").count() == 1) is ligadas
    assert (pg.locator("#fx-tela").count() == 1) is ligadas
    assert not erros, erros[:3]


def test_escolha_fica_guardada(abrir):
    pg, erros = abrir("/menu.html", "sistema")
    opcoes = pg.locator("#settings-panel .settings-anim-option")
    assert opcoes.count() == 3
    assert pg.evaluate("() => document.querySelector('.settings-anim-option.active').dataset.anim") == "sistema"
    pg.evaluate("() => applyAnimacoes('desligadas')")
    assert pg.evaluate("() => [document.documentElement.dataset.animacoes, localStorage.getItem('rpg_animacoes')]") \
        == ["desligadas", "desligadas"]
    assert pg.evaluate("() => document.querySelector('.settings-anim-option.active').dataset.anim") == "desligadas"
    # Uma página nova lê a escolha guardada (aqui sem a semente, que a
    # sobrescreveria na carga).
    pg.evaluate("() => { document.documentElement.dataset.animacoes = ''; loadAnimacoes(); }")
    assert pg.evaluate("() => [document.documentElement.dataset.animacoes, animacoesLigadas()]") \
        == ["desligadas", False]
    assert not erros, erros[:3]


# --- Trocar de página dentro de uma tela --------------------------------------

def _diario(pg):
    _terminar(pg)
    pg.evaluate("() => window.Diario._abrir(1)")
    pg.wait_for_selector("#diario-overlay:not(.hidden) #dia-pagina", timeout=8000)
    pg.wait_for_timeout(300)
    _terminar(pg)


@pytest.mark.parametrize("animacoes", ["ligadas", "desligadas"])
def test_diario_desliza_e_o_conteudo_troca_na_hora(abrir, animacoes):
    pg, erros = abrir("/game.html", animacoes)
    _diario(pg)
    antes = pg.inner_text("#dia-pagina")
    virar = """(passo) => { window.Diario._virar(passo);
        return new Promise(r => setTimeout(() => r(document.getElementById('dia-pagina').getAnimations().length > 0), 20)); }"""
    assert pg.evaluate(virar, 1) is (animacoes == "ligadas")
    assert pg.inner_text("#dia-pagina") != antes, "o conteúdo esperou a animação para trocar"
    _terminar(pg)
    pg.evaluate(virar, -1)
    assert pg.inner_text("#dia-pagina") == antes
    assert pg.evaluate("() => document.querySelectorAll('#dia-pagina').length") == 1
    assert not erros, erros[:3]


def test_passos_do_wizard_deslizam_e_o_protagonista_continua_marcado(abrir):
    pg, erros = abrir("/menu.html")
    _terminar(pg)
    pg.evaluate("() => { openWizard(); document.getElementById('wz-name').value = 'Teste'; wizardGoTo(2); }")
    pg.evaluate("() => { addWzChar(); addWzChar(); wzMarcarProtagonista(1); }")
    _espiar(pg, "deslizar")
    pg.evaluate("() => wizardGoTo(1)")
    assert pg.evaluate("() => wzStep") == 1, "o passo esperou a animação"
    assert [c[2] for c in _cenas(pg)] == [-1], "para trás, chega pela esquerda"
    pg.evaluate("() => wizardGoTo(2)")
    assert pg.evaluate("() => wzStep") == 2
    assert [c[2] for c in _cenas(pg)] == [-1, 1]
    assert pg.evaluate("() => [...document.querySelectorAll('#wz-panel-2 .wz-protagonista')].map(r => r.checked)") \
        == [False, True]
    assert pg.evaluate("() => wzChars.map(c => c.protagonista)") == [False, True]
    assert not erros, erros[:3]


# --- De uma página a outra ------------------------------------------------------

def test_do_menu_para_o_jogo_a_camera_mergulha_na_peca(abrir):
    pg, erros = abrir("/menu.html")
    _terminar(pg)
    veu = pg.evaluate("""() => { selectedCampaign = 'Crônicas de Oakhaven'; irParaOJogo();
        return [document.querySelectorAll('.fx-veu .fx-folha').length, document.querySelector('.fx-veu h1').textContent]; }""")
    assert veu == [3, "Crônicas de Oakhaven"]
    # Só abrir a página do jogo leva de 4 a 6 s num navegador de processo único.
    pg.wait_for_url("**/game.html", timeout=20000)
    # No jogo a mesa é posta e o véu sai da frente.
    pg.wait_for_selector("#tb-chegada", state="detached", timeout=8000)
    assert pg.locator("#sb-herois .sb-heroi").first.is_visible()
    assert not erros, erros[:3]


def test_sem_animacoes_o_jogo_abre_direto(abrir):
    pg, erros = abrir("/game.html", "desligadas")
    assert pg.locator("#tb-chegada").count() == 0
    assert not erros, erros[:3]


def test_sair_da_campanha_cobre_a_mesa_e_chega_ao_menu_limpo(app_no_ar, abrir):
    import requests
    pg, erros = abrir("/game.html")
    try:
        pg.wait_for_selector("#tb-chegada", state="detached", timeout=8000)
        pg.evaluate("() => { exitGame(false); }")
        pg.click("#dialog-overlay:not(.hidden) #dialog-buttons button:has-text('Ir para o menu')")
        pg.wait_for_selector(".fx-veu h1:has-text('Guardando a partida')", state="attached", timeout=3000)
        pg.wait_for_url("**/menu.html", timeout=8000)
        pg.wait_for_load_state("networkidle")
        assert pg.locator(".fx-veu").count() == 0
        assert not erros, erros[:3]
    finally:                                       # encerrar a sessão esvazia o estado do servidor
        requests.post(f"{app_no_ar[0]}/__estado", json=copy.deepcopy(app_no_ar[2].DIARIO), timeout=10)


def test_voltar_pelo_navegador_nao_deixa_o_veu_na_frente(abrir):
    pg, erros = abrir("/menu.html")
    _terminar(pg)
    pg.evaluate("async () => { await Anim.mergulhar(document.querySelector('#palco .peca'), 'X'); }")
    assert pg.locator(".fx-veu").count() == 1
    pg.evaluate("() => window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))")
    assert pg.locator(".fx-veu").count() == 0
    assert pg.evaluate("() => getComputedStyle(document.querySelector('.tb-mesa')).transform") == "none"
    assert not erros, erros[:3]


def test_login_o_dado_rola_e_a_recusa_balanca_o_painel(abrir):
    pg, erros = abrir("/login.html")
    pg.wait_for_function("() => { const d = document.querySelector('#marca-d20');"
                         " return d.querySelector('text').textContent === '20' && !d.dataset.rolando; }", timeout=6000)
    _terminar(pg)
    assert pg.evaluate("() => { Anim.negado(); return document.getElementById('auth-painel').getAnimations().length > 0; }")
    assert not erros, erros[:3]


# --- A troca de tema --------------------------------------------------------------

def test_cada_tema_chega_do_seu_jeito_e_nada_sobra(abrir):
    pg, erros = abrir("/game.html")
    pg.wait_for_selector("#tb-chegada", state="detached", timeout=8000)
    temas = pg.evaluate("() => THEMES.map(t => t.id)")
    assert sorted(temas) == sorted(pg.evaluate("() => Anim.TEMAS")), "há tema sem chegada própria"
    for tema in temas[1:] + temas[:1]:
        pg.evaluate("(t) => { trocarTema(t); }", tema)
        pg.wait_for_function("(t) => document.documentElement.dataset.theme === t"
                             " && !document.documentElement.classList.contains('fx-trocando')", arg=tema, timeout=8000)
        assert pg.evaluate("() => localStorage.getItem('rpg_theme')") == tema
    assert not erros, erros[:3]


def test_sem_animacoes_o_tema_troca_na_hora(abrir):
    pg, erros = abrir("/game.html", "desligadas")
    assert pg.evaluate("() => { trocarTema('oceano'); return [document.documentElement.dataset.theme,"
                       " document.documentElement.classList.contains('fx-trocando')]; }") == ["oceano", False]
    assert not erros, erros[:3]


# --- Capítulo novo ------------------------------------------------------------

def test_capitulo_novo_chega_numa_casa_do_tabuleiro_e_some(abrir):
    pg, erros = abrir("/game.html")
    _terminar(pg)
    assert pg.evaluate("() => window.__capitulos") == 0, "anunciou o capítulo na primeira carga"
    pg.evaluate("""() => renderMemory({...window._lastMem, chapter: (window._lastMem.chapter || 1) + 2,
                  diary: [...(window._lastMem.diary || []), {chapter: (window._lastMem.chapter || 1) + 2,
                          title: 'A Ponte Caída', content: ''}]})""")
    cartao = pg.locator("#chat-area .capitulo-novo")
    assert cartao.count() == 1
    texto = cartao.text_content()
    assert "A Ponte Caída" in texto and "Capítulo" in texto
    assert pg.evaluate("() => document.querySelector('.capitulo-novo-num').textContent") == "IV"
    pg.wait_for_function("() => !document.querySelector('.capitulo-novo')", timeout=6000)
    # O mesmo capítulo de novo não anuncia.
    pg.evaluate("() => renderMemory({...window._lastMem})")
    assert pg.locator(".capitulo-novo").count() == 0
    assert not erros, erros[:3]


def test_capitulo_novo_sem_animacoes_nao_cobre_a_narracao(abrir):
    pg, erros = abrir("/game.html", "desligadas")
    pg.evaluate("() => renderMemory({...window._lastMem, chapter: (window._lastMem.chapter || 1) + 1})")
    pg.wait_for_timeout(200)
    assert pg.evaluate("() => window.__capitulos") == 0
    assert not erros, erros[:3]


# --- Telas por cima: abrir e fechar ------------------------------------------
# Cada tela chega do seu jeito (TELAS, em animacoes.js). Fechar: a de verdade
# some na hora e uma cópia inerte sai por cima.

@pytest.mark.parametrize("pagina", ["/game.html", "/menu.html"])
def test_toda_tela_por_cima_chega_animada_e_termina_no_lugar(abrir, pagina):
    pg, erros = abrir(pagina)
    _terminar(pg)
    r = pg.evaluate("""async () => {
        const saida = {}, pausa = (ms) => new Promise(r => setTimeout(r, ms));
        const telas = [...document.querySelectorAll('[id$="-overlay"].hidden')].filter(e => e.firstElementChild);
        for (const el of telas) {
            el.classList.remove('hidden'); await pausa(0);
            const f = el.firstElementChild, anima = f.getAnimations();
            const chega = anima.length > 0;
            anima.concat(el.getAnimations()).forEach(a => a.finish());
            const s = getComputedStyle(f);
            const inteira = s.opacity === '1' && s.clipPath === 'none';
            el.classList.add('hidden'); await pausa(0);
            const copia = document.querySelector('.tela-saindo');
            saida[el.id] = [chega, inteira, !!copia && copia.inert && getComputedStyle(copia).pointerEvents === 'none'];
            document.querySelectorAll('.tela-saindo').forEach(c => c.remove());
        }
        return saida;
    }""")
    minimo = {"/game.html": {"mapa-overlay", "inventory-overlay", "dialog-overlay", "missoes-overlay", "heroi-overlay",
                             "diario-overlay", "rest-overlay", "loot-overlay", "guide-overlay"},
              "/menu.html": {"dialog-overlay", "wizard-overlay", "edit-overlay", "import-overlay"}}[pagina]
    assert minimo <= set(r), sorted(minimo - set(r))
    assert {k: v for k, v in r.items() if v != [True, True, True]} == {}
    assert not erros, erros[:3]


def test_fechar_some_na_hora_e_a_copia_sai_por_cima(abrir):
    pg, erros = abrir("/game.html")
    _terminar(pg)
    pg.evaluate("() => window.Mapa._abrir('')")
    pg.wait_for_selector("#mapa-overlay:not(.hidden)", timeout=8000)
    _terminar(pg)
    estado = pg.evaluate("""async () => {
        window.Mapa._fechar();
        await new Promise(r => setTimeout(r, 30));
        const todas = [...document.querySelectorAll('#mapa-overlay')];
        const copia = todas.find(e => e.classList.contains('tela-saindo'));
        return { de_verdade_escondida: todas[0].classList.contains('hidden'),
                 copias: todas.length - 1,
                 clicavel: copia ? getComputedStyle(copia).pointerEvents : null };
    }""")
    assert estado == {"de_verdade_escondida": True, "copias": 1, "clicavel": "none"}, estado
    pg.wait_for_function("() => !document.querySelector('.tela-saindo')", timeout=3000)
    # Reabrir logo depois abre a de verdade.
    pg.evaluate("() => window.Mapa._abrir('')")
    pg.wait_for_selector("#mapa-overlay:not(.hidden):not(.tela-saindo)", timeout=8000)
    assert not erros, erros[:3]


def test_a_copia_guarda_a_rolagem(abrir):
    pg, erros = abrir("/game.html")
    pg.set_viewport_size({"width": 1100, "height": 420})    # baixa, para a página ter o que rolar
    _terminar(pg)
    pg.evaluate("() => window.Diario._abrir(1)")
    pg.wait_for_selector("#diario-overlay:not(.hidden) #dia-pagina", timeout=8000)
    _terminar(pg)
    rolado = pg.evaluate("""async () => {
        const p = document.querySelector('#dia-pagina .dia-entradas');
        p.scrollTop = 120; p.dispatchEvent(new Event('scroll'));
        await new Promise(r => setTimeout(r, 30));
        return p.scrollTop;
    }""")
    assert rolado > 0, "a página do diário não rola nesta campanha"
    na_copia = pg.evaluate("""async () => {
        window.Diario._fechar();
        await new Promise(r => setTimeout(r, 30));
        const c = document.querySelector('.tela-saindo #dia-pagina .dia-entradas');
        return c ? c.scrollTop : null;
    }""")
    assert na_copia == rolado, "a cópia saiu pulando para o topo"
    assert not erros, erros[:3]


def test_sem_animacoes_fecha_sem_copia(abrir):
    pg, erros = abrir("/game.html", "desligadas")
    pg.evaluate("() => window.Mapa._abrir('')")
    pg.wait_for_selector("#mapa-overlay:not(.hidden)", timeout=8000)
    assert pg.evaluate("""async () => { window.Mapa._fechar(); await new Promise(r => setTimeout(r, 30));
                           return document.querySelectorAll('.tela-saindo').length; }""") == 0
    assert not erros, erros[:3]


@pytest.mark.parametrize("escolha, movimento", [("desligadas", "no-preference"), ("sistema", "reduce")])
def test_sem_animacoes_a_tela_aparece_ja_no_lugar(abrir, escolha, movimento):
    """
    Encurtar a duração não bastava: no quadro em que a tela aparece, a
    animação de entrada ainda está no começo, e a pílula da loja era medida
    16px abaixo do lugar. Sem animações, as de entrada não existem.
    """
    pg, erros = abrir("/game.html", escolha, movimento)
    assert not pg.evaluate("() => document.documentElement.classList.contains('anim-on')")
    estado = pg.evaluate("""() => { window.Mapa._abrir('');
        const f = document.querySelector('#map-frame');
        return [f.getAnimations().length, getComputedStyle(f).transform]; }""")
    assert estado == [0, "none"], estado
    assert not erros, erros[:3]


def test_escolher_ligadas_liga_as_de_entrada_na_hora(abrir):
    pg, erros = abrir("/game.html", "desligadas")
    pg.evaluate("() => applyAnimacoes('ligadas')")
    assert pg.evaluate("() => document.documentElement.classList.contains('anim-on')")
    pg.evaluate("() => applyAnimacoes('desligadas')")
    assert not pg.evaluate("() => document.documentElement.classList.contains('anim-on')")
    assert not erros, erros[:3]


# --- Chat e dados ----------------------------------------------------------------
# Só o que chega agora anima; o histórico carregado ao abrir, não.

def test_resposta_do_mestre_chega_paragrafo_a_paragrafo(abrir):
    pg, erros = abrir("/game.html")
    _terminar(pg)
    r = pg.evaluate("""() => { const row = appendMaster(['Primeiro.', 'Segundo.', 'Terceiro.'].join(String.fromCharCode(10, 10)));
        const b = row.querySelector('.msg-bubble');
        return [b.classList.contains('fala-nova'), [...b.children].map(c => c.style.getPropertyValue('--i')),
                getComputedStyle(b.children[2]).animationName]; }""")
    assert r == [True, ["0", "1", "2"], "falaPousa"], r
    assert not erros, erros[:3]


def test_lance_do_jogador_entra_e_o_historico_nao_anima(abrir):
    pg, erros = abrir("/game.html")
    _terminar(pg)
    assert pg.evaluate("() => appendUser('Pergunto o preço.').querySelector('.msg-bubble').classList.contains('lance-novo')")
    antigas = pg.evaluate("""() => { const h = document.getElementById('chat-history');
        const antes = h.children.length;
        renderHistory([{role: 'user', text: 'antiga'}, {role: 'assistant', text: 'Resposta antiga.'},
                       {role: 'user', interno: 'dado', text: '[DADO] rolei 5'}]);
        return [...h.children].slice(antes).map(r => !!r.querySelector('.lance-novo, .fala-nova')
                                                   || r.classList.contains('msg-nova')); }""")
    assert antigas == [False, False, False], antigas
    assert not erros, erros[:3]


def test_os_peoes_pulam_enquanto_o_mestre_escreve(abrir):
    pg, erros = abrir("/game.html")
    _terminar(pg)
    r = pg.evaluate("""() => { const id = appendTyping(); const el = document.getElementById(id);
        const antes = [el.querySelectorAll('.peoes-pensando svg').length, el.querySelector('.peoes-pensando').getAttribute('role'),
                       el.getAnimations({subtree: true}).length > 0];
        updateTyping(id, 'rolando dado');
        const depois = [el.querySelectorAll('.peoes-pensando svg').length, el.querySelector('.peoes-msg')?.textContent];
        removeTyping(id); return [antes, depois, !!document.getElementById(id)]; }""")
    assert r == [[3, "status", True], [3, "rolando dado"], False], r
    assert not erros, erros[:3]


def _rolar(pg, aleatorio):
    pg.evaluate(f"() => {{ window.sendToAgent = () => {{}}; Math.random = () => {aleatorio}; rollPlayerDie(20); }}")
    return pg.locator("#chat-history .msg-row.system .sys-card").last


def test_dado_rola_e_cai_no_critico(abrir):
    pg, erros = abrir("/game.html")
    _terminar(pg)
    cartao = _rolar(pg, 0.999)                     # 20 natural
    assert "dado-rolando" in cartao.get_attribute("class")
    assert not cartao.locator(".dado-resto").is_visible(), "o total apareceu antes de o dado cair"
    pg.wait_for_function("() => [...document.querySelectorAll('.sys-card')].pop().classList.contains('dado-caiu')",
                         timeout=3000)
    classes = cartao.get_attribute("class")
    assert "dado-critico" in classes and "dado-rolando" not in classes
    assert cartao.locator(".dado-numero").inner_text() == "20"
    assert cartao.locator(".dado-resto").is_visible()
    assert not erros, erros[:3]


def test_dado_treme_na_falha(abrir):
    pg, erros = abrir("/game.html")
    _terminar(pg)
    cartao = _rolar(pg, 0.0)                       # 1 natural
    pg.wait_for_function("() => [...document.querySelectorAll('.sys-card')].pop().classList.contains('dado-caiu')",
                         timeout=3000)
    assert "dado-falha" in cartao.get_attribute("class")
    assert cartao.locator(".dado-numero").inner_text() == "1"
    assert not erros, erros[:3]


def test_sem_animacoes_o_chat_aparece_direto(abrir):
    pg, erros = abrir("/game.html", "desligadas")
    r = pg.evaluate("""() => { window.sendToAgent = () => {}; Math.random = () => 0.5;
        const m = appendMaster('Texto.').querySelector('.msg-bubble');
        const u = appendUser('Oi').querySelector('.msg-bubble');
        const s = appendSystem('<p>Aviso.</p>');
        rollPlayerDie(20);
        const d = [...document.querySelectorAll('.sys-card')].pop();
        return [m.classList.contains('fala-nova'), u.classList.contains('lance-novo'),
                s.classList.contains('msg-nova'), d.classList.contains('dado-rolando'),
                d.classList.contains('dado-caiu'), d.querySelector('.dado-numero').textContent]; }""")
    assert r == [False, False, False, False, True, "11"], r
    assert not erros, erros[:3]


# --- Combate ---------------------------------------------------------------------
# O render redesenha os cartões já com o resultado; o que houve desde o anterior
# é encenado por cima (combat.js, encenar; animacoes.js, lutar). O estado muda
# no servidor (/__estado) e a tela relê (Combat.sync).

# Guarda tudo o que passou por cima da tela: as palavras duram um segundo.
GUARDA_SOLTOS = """() => { window.__soltos = [];
  const guarda = (n) => setTimeout(() => window.__soltos.push([n.className, n.textContent.trim()]));
  new MutationObserver(ms => ms.forEach(m => m.addedNodes.forEach(n => {
    if (n.id === 'fx-camada') [...n.children].forEach(guarda);
    else if (n.parentNode && n.parentNode.id === 'fx-camada') guarda(n);
  }))).observe(document.body, {childList: true, subtree: true}); }"""


@pytest.fixture
def combate(app_no_ar, abrir):
    """combate(animacoes) -> (pg, erros, mudar), já passada a abertura. No fim o servidor volta ao diário."""
    import requests
    url, _, cap = app_no_ar

    def _abrir(animacoes="ligadas"):
        requests.post(f"{url}/__estado", json=copy.deepcopy(cap.COMBATE_ATIVO), timeout=10)
        pg, erros = abrir("/game.html", animacoes)
        pg.wait_for_selector("#combat-overlay:not(.hidden) .cbt-card[data-nome='Stelar']", timeout=10000)
        if animacoes == "ligadas":
            pg.wait_for_timeout(2400)
        pg.evaluate(GUARDA_SOLTOS)
        return pg, erros, lambda personagens=None, turno=None: _mudar_combate(url, cap, pg, personagens, turno)

    yield _abrir
    requests.post(f"{url}/__estado", json=copy.deepcopy(cap.DIARIO), timeout=10)


def _solto(pg, classe, texto):
    pg.wait_for_function("([c, t]) => window.__soltos.some(([a, b]) => a.includes(c) && b === t)",
                         arg=[classe, texto], timeout=5000)


def _mudar_combate(url, cap, pg, personagens=None, turno=None):
    import requests
    estado = copy.deepcopy(cap.COMBATE_ATIVO)
    for nome, vida in (personagens or {}).items():
        estado["characters"][nome] = {"sheet": {"vida_atual": vida}}
    if turno is not None:
        estado["combat_state"]["current_turn_index"] = turno
    requests.post(f"{url}/__estado", json=estado, timeout=10)
    pg.evaluate("() => window.Combat.sync()")
    pg.wait_for_timeout(250)


def test_dano_e_cura_saltam_da_ficha_e_somem(combate):
    pg, erros, mudar = combate()
    mudar({"stelar": 12})
    _solto(pg, "dano", "-7")
    mudar({"stelar": 19})
    _solto(pg, "cura", "+7")
    pg.wait_for_function("() => !document.querySelector('.fx-palavra')", timeout=5000)
    assert not erros, erros[:3]


def test_o_combate_abre_com_as_espadas_e_redesenhar_nao_encena_nada(combate):
    pg, erros, mudar = combate()
    mudar()                                        # o mesmo estado de novo
    pg.wait_for_timeout(300)
    assert pg.evaluate("() => window.__soltos") == []
    pg.evaluate("() => { const c = [...document.querySelectorAll('.cbt-card[data-nome]')];"
                " Anim.comecoDoCombate(c.map(el => ({el, grupo: true}))); }")
    _solto(pg, "fx-combate", "Combate!")
    pg.wait_for_function("() => !document.querySelector('.fx-combate')", timeout=5000)
    assert not erros, erros[:3]


def test_as_fichas_nascem_na_casa_certa(combate):
    """
    Uma transição em left/top fazia toda ficha redesenhada nascer no meio do
    campo e escorregar até o lugar, e o golpe caía onde ela ainda estava.
    """
    pg, erros, _ = combate()
    fora = pg.evaluate("""async () => {
        await window.Combat.sync();
        const cartoes = [...document.querySelectorAll('.cbt-card[data-nome]')];
        const logo = cartoes.map(el => [el.offsetLeft, el.offsetTop]);
        await new Promise(r => setTimeout(r, 700));
        return cartoes.filter((el, i) => Math.abs(el.offsetLeft - logo[i][0]) > 2 || Math.abs(el.offsetTop - logo[i][1]) > 2)
                      .map(el => el.dataset.nome);
    }""")
    assert fora == [], f"escorregaram depois de desenhadas: {fora}"
    assert not erros, erros[:3]


def test_a_vez_de_alguem_do_grupo_se_anuncia(combate):
    pg, erros, mudar = combate()
    mudar(turno=2)                                 # Helena
    _solto(pg, "fx-vez", "Vez de Helena")
    assert not erros, erros[:3]


# O log do combate é uma janela: o começo cai quando ele enche.
CASOS_DO_LOG = [
    ([], [], []),
    ([], ["a"], ["a"]),
    (["a", "b"], ["a", "b", "c"], ["c"]),
    (["a", "b", "c"], ["b", "c", "d", "e"], ["d", "e"]),
    (["a", "b"], ["a", "b"], []),
    (["a", "b"], ["x", "y"], ["x", "y"]),          # outro combate
    (["a", "a"], ["a", "a", "a"], ["a"]),          # o mesmo golpe repetido
]


def test_o_que_ha_de_novo_no_log(abrir):
    pg, erros = abrir("/menu.html", "desligadas")
    for antes, agora, novos in CASOS_DO_LOG:
        r = pg.evaluate("""([antes, agora]) => { const ev = (m) => ({round: 1, type: 't', actor: 'A', target: 'B', msg: m});
            return Anim.eventosNovos(antes.map(ev), agora.map(ev)).map(e => e.msg); }""", [antes, agora])
        assert r == novos, (antes, agora)
    assert not erros, erros[:3]


EVENTOS = ["attack_hit", "attack_crit", "attack_miss", "attack_fumble", "ability", "item_attack", "item_buff", "temp_hp",
           "defend", "cover", "stabilize", "condition", "burning", "legendary", "reaction", "surrender", "flee", "death",
           "down", "combat_join", "concentration_break", "legendary_resistance", "condition_end", "wake", "stand", "recharge",
           "mount", "dismount", "pass", "ready_lost", "area_dano", "item_heal", "um_tipo_que_nao_existe"]


def test_todo_evento_do_motor_e_encenado_sem_quebrar(combate):
    """Com arma de perto e de longe, com e sem alvo, e com nome que não está na mesa."""
    pg, erros, _ = combate()
    r = pg.evaluate("""async (tipos) => {
        const cartaoDe = (n) => [...document.querySelectorAll('.cbt-card[data-nome]')].find(e => e.dataset.nome === n);
        const vida = (v) => ({Stelar: {hp: v, max: 31, fora: false}, Victoria: {hp: v, max: 30, fora: v === 0}});
        const dura = {};
        for (const type of tipos) for (const extra of [{weapon: 'Espada'}, {weapon: 'Arco longo'}, {ability: 'Raio Elétrico'}, {target: ''}, {actor: 'Ninguém'}]) {
            const ev = {type, actor: 'Stelar', target: 'Victoria', msg: type, round: 1, condicao: 'Envenenado', names: ['Victoria', 'Ninguém'], ...extra};
            dura[type] = Math.max(dura[type] || 0, Anim.lutar({antes: vida(20), agora: vida(0), eventos: [ev], moveu: {Stelar: [40, 0]},
                cartaoDe, quadro: document.getElementById('cbt-campo'), vez: 'Stelar', vezAntes: 'Victoria', doGrupo: () => true}));
            await new Promise(r => setTimeout(r, 30));
        }
        await new Promise(r => setTimeout(r, 3000));
        return [dura, [...document.querySelectorAll('.cbt-card, .cbt-ficha')].map(e => getComputedStyle(e).transform),
                document.querySelectorAll('#fx-camada > *').length];
    }""", EVENTOS)
    assert all(0 < ms < 4000 for ms in r[0].values()), r[0]
    assert set(r[1]) == {"none"} and r[2] == 0, r[1:]
    assert not erros, erros[:3]


def test_o_que_muda_na_luta_sem_golpe_tambem_se_ve(combate):
    """A concentração perdida, a condição que passa, quem se levanta, quem chega:
    sem vida perdida, a mesa ficava parada e só o diário contava."""
    pg, erros, _ = combate()
    encena = """(ev) => { const cartaoDe = (n) => [...document.querySelectorAll('.cbt-card[data-nome]')].find(e => e.dataset.nome === n);
        const vida = {Stelar: {hp: 9, max: 31, fora: false}, Victoria: {hp: 9, max: 30, fora: false}};
        return Anim.lutar({antes: vida, agora: vida, eventos: [{round: 1, msg: '', ...ev}], moveu: {}, cartaoDe,
                           quadro: document.getElementById('cbt-campo'), vez: 'Stelar', vezAntes: 'Stelar', doGrupo: () => true}); }"""
    for ev, dito in [({"type": "concentration_break", "actor": "Stelar"}, "Perdeu a concentração"),
                     ({"type": "legendary_resistance", "actor": "Stelar"}, "Resistiu!"),
                     ({"type": "condition_end", "target": "Victoria", "condicao": "Envenenado"}, "Envenenado passou"),
                     ({"type": "wake", "actor": "Stelar", "target": "Victoria"}, "Acordou!"),
                     ({"type": "recharge", "actor": "Stelar"}, "Recarregou"),
                     ({"type": "pass", "actor": "Stelar"}, "Não age"),
                     ({"type": "ready_lost", "actor": "Stelar"}, "A magia se perdeu")]:
        assert pg.evaluate(encena, ev) > 0, ev
        _solto(pg, "fx-palavra", dito)
    # Sem palavra: é a ficha que se move.
    for ev in ({"type": "combat_join", "names": ["Victoria"]}, {"type": "stand", "actor": "Victoria"},
               {"type": "mount", "actor": "Victoria", "target": "Stelar"}, {"type": "area_dano", "target": "Victoria"}):
        pg.wait_for_function("() => !document.querySelector('.cbt-card[data-nome=Victoria]').getAnimations({subtree: true}).some(a => a.effect.getTiming().iterations === 1)", timeout=6000)
        assert pg.evaluate(encena, ev) > 0, ev
        pg.wait_for_function("() => document.querySelector('.cbt-card[data-nome=Victoria]').getAnimations({subtree: true}).some(a => a.effect.getTiming().iterations === 1)", timeout=3000)
    assert not erros, erros[:3]


def test_deslocar_girar_e_escalar_soltos_se_movem_e_voltam(abrir):
    """`mover` jogava fora translate, rotate e scale: o carimbo e a queda dos itens
    só esmaeciam."""
    pg, erros = abrir("/game.html")
    r = pg.evaluate("""() => { const d = document.createElement('div');
        d.style.cssText = 'position:fixed;left:300px;top:300px;width:100px;height:100px;translate:-50% 0;';
        document.body.appendChild(d);
        const caixa = () => { const b = d.getBoundingClientRect(); return [b.left, b.top, b.width].map(Math.round); };
        const parada = caixa();
        Anim.mover(d, [{ translate: '40px -30px', scale: 2 }, { translate: '0 0', scale: 1 }], { duration: 1000, easing: 'linear' });
        const as = d.getAnimations(); as.forEach(a => { a.pause(); a.currentTime = 0; });
        const saida = caixa(); as.forEach(a => { a.currentTime = 999.9; });
        const chegada = caixa(); as.forEach(a => a.finish());
        return [parada, saida, chegada, caixa()]; }""")
    assert r[0] == [250, 300, 100] and r[1] == [240, 220, 200], r
    assert r[2] == r[0] == r[3], r
    assert not erros, erros[:3]


@pytest.mark.parametrize("desfecho", ["vitoria", "derrota", "fuga"])
def test_o_fim_do_combate_termina_com_o_resultado_a_mostra(abrir, desfecho):
    pg, erros = abrir("/game.html")
    r = pg.evaluate("""(desfecho) => { const ov = document.createElement('div');
        ov.className = 'cbt-end-overlay';
        ov.innerHTML = '<div class="cbt-end-modal"><svg class="cbt-crista"></svg><ul class="cbt-end-list"><li>A</li></ul></div>';
        document.body.appendChild(ov);
        Anim.fimDoCombate(ov, desfecho);
        const alvos = [ov, ov.querySelector('.cbt-end-modal'), ov.querySelector('li')];
        const animam = alvos.map(e => e.getAnimations().length > 0);
        ov.getAnimations({subtree: true}).forEach(a => { try { a.finish(); } catch (_) { a.cancel(); } });
        return [animam, alvos.map(e => getComputedStyle(e).opacity)]; }""", desfecho)
    assert r == [[True] * 3, ["1"] * 3], r
    assert not erros, erros[:3]


def test_sem_animacoes_o_combate_so_redesenha(combate):
    pg, erros, mudar = combate("desligadas")
    mudar({"stelar": 12}, turno=2)
    assert pg.evaluate("() => window.__soltos") == []
    assert pg.locator("#fx-tela, #fx-camada").count() == 0
    assert pg.locator("#combat-overlay .cbt-card[data-nome='Stelar'] .cbt-bar-num").first.text_content().startswith("12/")
    assert not erros, erros[:3]


def test_os_efeitos_nao_recebem_clique_nem_leitor_de_tela(abrir):
    pg, erros = abrir("/game.html")
    pg.evaluate("() => { Anim.explodir(300, 300); Anim.palavra(300, 300, 'Oi'); }")
    for seletor in ("#fx-tela", "#fx-camada"):
        assert pg.get_attribute(seletor, "aria-hidden") == "true"
        assert pg.evaluate("(s) => getComputedStyle(document.querySelector(s)).pointerEvents", seletor) == "none"
    assert not erros, erros[:3]


# --- O mapa ------------------------------------------------------------------------

def _mapa(app_no_ar, abrir, animacoes):
    import requests
    url, _, cap = app_no_ar
    requests.post(f"{url}/__estado", json=copy.deepcopy(cap.CIDADE), timeout=10)
    pg, erros = abrir("/game.html", animacoes)
    pg.evaluate("() => { window.__enviadas = []; window.sendToAgent = (t) => { window.__enviadas.push(t); }; }")
    return pg, erros, lambda: requests.post(f"{url}/__estado", json=copy.deepcopy(cap.DIARIO), timeout=10)


def test_mapa_as_pecas_saem_do_centro_so_quando_a_regiao_muda(app_no_ar, abrir):
    pg, erros, voltar = _mapa(app_no_ar, abrir, "ligadas")
    try:
        # A entrada dura pouco: anota as peças que animaram, em vez de olhar depois.
        pg.evaluate("""() => { window.__animou = 0; const de_verdade = Element.prototype.animate;
            Element.prototype.animate = function (...a) { if (this.classList.contains('map-peca')) window.__animou++;
                                                          return de_verdade.apply(this, a); }; }""")
        pg.evaluate("() => window.Mapa._abrir('')")
        pg.wait_for_selector("#map-mesa .map-peca", timeout=8000)
        pg.wait_for_function("() => window.__animou > 0", timeout=4000)
        pg.wait_for_timeout(500)                   # o estado do servidor já chegou
        nome = pg.get_attribute("#map-mesa .map-peca >> nth=1", "data-nome")
        pg.evaluate("(n) => { window.__animou = 0; window.Mapa._escolher(n); }", nome)
        assert pg.evaluate("() => window.__animou") == 0, "escolher um lugar repetiu a entrada das peças"
        assert not erros, erros[:3]
    finally:
        voltar()


@pytest.mark.parametrize("animacoes", ["ligadas", "desligadas"])
def test_viagem_os_peoes_vao_na_frente_e_a_mensagem_segue_uma_vez(app_no_ar, abrir, animacoes):
    pg, erros, voltar = _mapa(app_no_ar, abrir, animacoes)
    try:
        pg.evaluate("() => window.Mapa._abrir('')")
        pg.wait_for_selector("#mapa-overlay:not(.hidden) .map-passo .lcl-btn-ir", state="attached", timeout=8000)
        pg.wait_for_timeout(400)
        _terminar(pg)
        # Dois cliques seguidos: um pedido só.
        r = pg.evaluate("""() => { const b = document.querySelector('.map-passo .lcl-btn-ir'); b.click(); b.click();
            return [document.querySelectorAll('.fx-peao').length, window.__enviadas.length]; }""")
        if animacoes == "ligadas":
            assert r[0] >= 1 and r[1] == 0, r
        else:
            assert r[0] == 0, r
        pg.wait_for_function("() => window.__enviadas.length > 0", timeout=5000)
        pg.wait_for_timeout(300)
        enviadas = pg.evaluate("() => window.__enviadas")
        assert len(enviadas) == 1 and enviadas[0].startswith("Vamos até "), enviadas
        assert pg.evaluate("() => document.getElementById('mapa-overlay').classList.contains('hidden')")
        assert not erros, erros[:3]
    finally:
        voltar()


# --- Progressão e recompensas -------------------------------------------------
# utils.js, animarNumeros: o que mudou entre dois desenhos conta e pulsa, e a
# barra desliza. Cada tela marca os seus números; aqui, a ação de verdade.

def test_numero_conta_pulsa_e_a_barra_desliza(abrir):
    pg, erros = abrir("/game.html")
    r = pg.evaluate("""async () => {
        const d = document.createElement('div');
        d.innerHTML = '<span data-num="t:ca">10</span><div data-barra="t:carga" style="width:20%"></div>';
        document.body.appendChild(d);
        animarNumeros(d);
        d.innerHTML = '<span data-num="t:ca">15</span><div data-barra="t:carga" style="width:60%"></div>';
        animarNumeros(d);
        const num = d.querySelector('[data-num]'), barra = d.querySelector('[data-barra]');
        const logo = [num.classList.contains('num-subiu'), barra.style.width];
        // No caminho, o texto passa pelos números entre um e outro.
        const vistos = new Set();
        const fim = performance.now() + 900;
        while (performance.now() < fim) {
            vistos.add(num.textContent);
            await new Promise(r => requestAnimationFrame(r));
        }
        const meio = [...vistos].some(v => Number(v) > 10 && Number(v) < 15);
        return [...logo, meio, num.textContent, barra.style.width];
    }""")
    assert r == [True, "20%", True, "15", "60%"], r
    assert not erros, erros[:3]


def test_outra_chave_nao_conta_e_sem_animacoes_so_guarda(abrir):
    pg, erros = abrir("/game.html", "desligadas")
    r = pg.evaluate("""() => {
        const d = document.createElement('div'); document.body.appendChild(d);
        d.innerHTML = '<span data-num="t:a">10</span><div data-barra="t:b" style="width:20%"></div>';
        animarNumeros(d);
        d.innerHTML = '<span data-num="t:a">15</span><div data-barra="t:b" style="width:60%"></div>';
        animarNumeros(d);
        destacar(d.querySelector('div'), 'brilho-teste');
        const sem = [d.querySelector('span').className, d.querySelector('div').style.width,
                     d.querySelector('div').className];
        applyAnimacoes('ligadas');
        d.innerHTML = '<span data-num="t:outra">99</span>';
        animarNumeros(d);
        return [...sem, d.querySelector('span').className];
    }""")
    assert r == ["", "60%", "", ""], r
    assert not erros, erros[:3]


def _na_tela(app_no_ar, abrir, estado):
    import requests
    url, _, cap = app_no_ar
    requests.post(f"{url}/__estado", json=copy.deepcopy(getattr(cap, estado)), timeout=10)
    pg, erros = abrir("/game.html")
    return pg, erros, lambda: requests.post(f"{url}/__estado", json=copy.deepcopy(cap.DIARIO), timeout=10)


def test_mochila_a_ca_conta_ao_vestir(app_no_ar, abrir):
    pg, erros, voltar = _na_tela(app_no_ar, abrir, "MOCHILA")
    try:
        pg.evaluate("() => window.Inventory._abrir('Stelar')")
        pg.wait_for_selector("#inventory-overlay:not(.hidden) .inv-item", timeout=8000)
        pg.evaluate("() => window.Inventory._equipar('Cota de Malha', 'armadura')")
        pg.wait_for_selector("#inv-msg:not(:empty)", timeout=8000)
        assert "num-subiu" in pg.get_attribute("#inv-ca-num", "class")
        assert not erros, erros[:3]
    finally:
        voltar()


def test_descanso_a_vida_sobe_e_o_dado_se_esvazia(app_no_ar, abrir):
    pg, erros, voltar = _na_tela(app_no_ar, abrir, "DESCANSO_CURTO")
    try:
        pg.wait_for_selector("#rest-overlay:not(.hidden) .rst-card[data-nome='Helena']", timeout=8000)
        # As brasas da fogueira sobem enquanto a tela está aberta.
        pg.wait_for_selector("#fx-tela", state="attached", timeout=4000)
        # As classes de animação são TRANSITÓRIAS: elas entram, o quadro
        # roda e elas saem. Lê-las depois do fato é uma corrida — com a
        # máquina carregada (a suíte roda os arquivos em paralelo), o teste
        # chegava tarde e acusava uma animação que tinha acontecido. Quem
        # não perde o instante é o observador, como no resto do arquivo.
        pg.evaluate("""() => {
          window.__vistas = new Set();
          new MutationObserver(ms => ms.forEach(m => {
            const alvo = m.target;
            if (!alvo.classList) return;
            if (alvo.classList.contains('rst-pips') && alvo.classList.contains('num-desceu'))
              window.__vistas.add('pips-desceu');
            if (alvo.dataset && /:vida$/.test(alvo.dataset.num || '')
                && alvo.classList.contains('num-subiu'))
              window.__vistas.add('vida-subiu');
          })).observe(document, {attributes: true, attributeFilter: ['class'], subtree: true});
        }""")
        pg.evaluate("() => window.Rest._dado('Helena')")
        pg.wait_for_selector(".rst-card[data-nome='Helena'] .rst-gastos:not(:empty)", timeout=8000)
        cartao = pg.locator(".rst-card[data-nome='Helena']")

        def animou(marca, seletor, classe):
            if pg.evaluate(f"() => window.__vistas.has('{marca}')"):
                return True
            return classe in (cartao.locator(seletor).get_attribute("class") or "")

        assert animou("vida-subiu", "[data-num$=':vida']", "num-subiu")
        assert animou("pips-desceu", ".rst-pips", "num-desceu")
        assert not erros, erros[:3]
    finally:
        voltar()


def test_saque_o_cartao_de_quem_leva_pulsa(app_no_ar, abrir):
    pg, erros, voltar = _na_tela(app_no_ar, abrir, "SAQUE")
    try:
        pg.wait_for_selector("#loot-overlay:not(.hidden) .lot-item:not(.lot-item-dado)", timeout=8000)
        item = pg.get_attribute("#loot-overlay .lot-item:not(.lot-item-dado)", "data-id")
        pg.evaluate("(i) => window.Loot._dar(i, 'Natasha')", item)
        pg.wait_for_function("() => document.querySelector(\".lot-cartao[data-nome='Natasha'] .lot-recebe\")",
                             timeout=8000)
        assert "num-subiu" in pg.get_attribute(".lot-cartao[data-nome='Natasha']", "class")
        assert not erros, erros[:3]
    finally:
        voltar()


def test_nivel_a_escolha_feita_e_comemorada(app_no_ar, abrir):
    pg, erros, voltar = _na_tela(app_no_ar, abrir, "NIVEL")
    try:
        pg.wait_for_selector("#levelup-overlay:not(.hidden) .lvl-opcao", timeout=8000)
        _espiar(pg, "escolheu")
        pg.click("#levelup-overlay .lvl-opcao >> nth=0")
        pg.wait_for_function("() => window.__cenas.length === 1", timeout=5000)
        assert not erros, erros[:3]
    finally:
        voltar()


def test_grimorio_a_magia_aprendida_acende(app_no_ar, abrir):
    pg, erros, voltar = _na_tela(app_no_ar, abrir, "GRIMORIO")
    try:
        pg.evaluate("() => window.Grimoire._abrir()")
        pg.wait_for_selector("#grimoire-overlay .grm-aprender-btn:not([disabled])", timeout=8000)
        _espiar(pg, "aprendeu")
        pg.click("#grimoire-overlay .grm-aprender-btn:not([disabled]) >> nth=0")
        pg.wait_for_function("() => window.__cenas.length === 1", timeout=5000)
        assert not erros, erros[:3]
    finally:
        voltar()


def test_missao_o_objetivo_cumprido_e_carimbado_e_desmarcar_nao(app_no_ar, abrir):
    pg, erros, voltar = _na_tela(app_no_ar, abrir, "MISSOES")
    try:
        pg.evaluate("() => window.Missoes._abrir()")
        pg.wait_for_selector("#missoes-overlay:not(.hidden) .msn-objetivo", timeout=8000)
        _espiar(pg, "cumpriu")
        titulo = pg.get_attribute("#missoes-overlay .msn-cartao", "data-titulo")
        for feito in (True, False):
            pg.evaluate("([t, f]) => window.Missoes._marcar(t, 0, f)", [titulo, feito])
            pg.wait_for_timeout(500)
            assert _cenas(pg) == [["cumpriu", titulo, 0]]
        assert not erros, erros[:3]
    finally:
        voltar()


def test_loja_as_moedas_descem_ao_comprar(app_no_ar, abrir):
    pg, erros, voltar = _na_tela(app_no_ar, abrir, "LOJA")
    try:
        # O cartão só escolhe; quem compra é o botão do painel.
        pg.wait_for_selector("#shop-overlay:not(.hidden) .shp-item", timeout=8000)
        pg.click(".shp-item[data-item='Espada Longa']")
        pg.click(".shp-painel-btn:not([disabled])")
        pg.wait_for_selector(".fx-moeda", state="attached", timeout=5000)      # correm da bolsa para o balcão
        pg.wait_for_function("() => document.querySelector('#shp-bolsa [data-num].num-desceu')", timeout=5000)
        assert not erros, erros[:3]
    finally:
        voltar()


@pytest.mark.parametrize("acao, chama", [
    ("Inventory._desequipar('arma_principal')", "desequipar"), ("Inventory._largar('Espada Longa')", "largar"),
])
def test_mochila_o_que_se_faz_com_o_item_se_ve(app_no_ar, abrir, acao, chama):
    pg, erros, voltar = _na_tela(app_no_ar, abrir, "MOCHILA")
    try:
        pg.evaluate("() => window.Inventory._abrir('Stelar')")
        pg.wait_for_selector("#inventory-overlay:not(.hidden) .inv-item", timeout=8000)
        pg.evaluate(GUARDA_SOLTOS)
        _espiar(pg, "mexeu")
        pg.evaluate(f"() => window.{acao}")
        pg.wait_for_function("() => window.__cenas.length || document.querySelector('.inv-msg-erro')", timeout=8000)
        assert [c[:3] for c in _cenas(pg)] == [["mexeu", chama, True]], pg.inner_text("#inv-msg")
        pg.wait_for_function("() => window.__soltos.some(([c]) => c.includes('fx-voo'))", timeout=3000)
        assert not erros, erros[:3]
    finally:
        voltar()


def test_pechinchar_mostra_a_resposta_do_lojista(abrir):
    pg, erros = abrir("/game.html")
    pg.evaluate("() => { document.getElementById('shop-overlay').classList.remove('hidden'); }")
    pg.evaluate(GUARDA_SOLTOS)
    for pct, dito in ((-10, "10% a menos"), (0, "Não cedeu"), (5, "Ofendeu-se")):
        pg.evaluate("p => Anim.pechinchou(p)", pct)
        _solto(pg, "fx-palavra", dito)
    assert not erros, erros[:3]


# Toca em cada aba e diz, para as que têm o que mostrar, se as peças chegaram
# andando, e de que lado.
TOCAR_ABAS = """async ([abas, pecas]) => { const saida = [];
    const n = document.querySelectorAll(abas).length;
    const ligada = () => [...document.querySelectorAll(abas)].findIndex(b => b.matches('[aria-selected=true], [aria-pressed=true], .shp-aba-on, .grm-filtro-on'));
    for (const i of [...Array(n).keys(), 0]) {
        const antes = ligada();
        if (i === antes) continue;
        document.querySelectorAll(abas)[i].click();
        let p = null;
        for (let k = 0; k < 20 && !p; k++) {
            await new Promise(r => setTimeout(r, k ? 25 : 0));
            p = [...document.querySelectorAll(pecas)].filter(e => e.getClientRects().length)[0];
        }
        if (!p) continue;
        const a = p.getAnimations().find(a => a.effect.getKeyframes().some(k => k.translate));
        const x = a ? parseFloat(a.effect.getKeyframes()[0].translate) : 0;
        saida.push(Math.sign(x) === Math.sign(i - antes));
    } return saida; }"""


@pytest.mark.parametrize("estado, abrir_tela, abas, pecas", [
    ("MUNDO_FANTASIA", "Mundo._abrir()", "#mnd-abas .elc-filtro", "#mnd-lista .lcl-item"),
    ("RELACOES", "Relacoes._abrir()", "#rel-abas .elc-filtro", "#rel-lista .lcl-item"),
    ("MISSOES", "Missoes._abrir()", "#msn-abas .msn-aba", "#msn-lista .msn-frente"),
    ("DIARIO", "Elenco._abrir()", "#elc-filtros .elc-filtro", "#elc-lista .elc-cartao"),
    ("LOJA", "Shop._abrir()", "#shop-overlay .shp-aba", "#shp-lista .shp-item"),
    ("LOJA", "Shop._abrir()", "#shp-filtros .shp-filtro", "#shp-lista .shp-item"),
    ("GRIMORIO", "Grimoire._abrir()", "#grm-filtros .grm-filtro", "#grm-lista .grm-magia"),
])
def test_trocar_de_aba_traz_a_lista_do_lado_tocado(app_no_ar, abrir, estado, abrir_tela, abas, pecas):
    pg, erros, voltar = _na_tela(app_no_ar, abrir, estado)
    try:
        pg.evaluate(f"() => {{ window.{abrir_tela}; }}")
        pg.wait_for_selector(pecas, timeout=8000)
        pg.wait_for_timeout(2300)                 # a entrada da tela já passou
        r = pg.evaluate(TOCAR_ABAS, [abas, pecas])
        assert r and all(r), r
        # Desligadas, a lista só troca.
        pg.evaluate("() => applyAnimacoes('desligadas')")
        assert not any(pg.evaluate(TOCAR_ABAS, [abas, pecas]))
        assert not erros, erros[:3]
    finally:
        voltar()


def test_buscar_nao_faz_a_lista_dancar(app_no_ar, abrir):
    pg, erros, voltar = _na_tela(app_no_ar, abrir, "DIARIO")
    try:
        pg.evaluate("() => { window.Elenco._abrir(); }")
        pg.wait_for_selector("#elc-lista .elc-cartao", timeout=8000)
        pg.wait_for_timeout(2300)                 # a entrada da tela já passou
        _espiar(pg, "trazer")
        assert pg.evaluate("""() => { window.Elenco._buscar('a');
            return [...document.querySelectorAll('#elc-lista .elc-cartao')].flatMap(e => e.getAnimations()).length; }""") == 0
        assert not erros, erros[:3]
    finally:
        voltar()


def test_login_a_aba_traz_os_campos_e_o_recado_do_email_chega(abrir):
    pg, erros = abrir("/login.html")
    lado = """(m) => { switchTab(m); const a = document.querySelector('#auth-form > *').getAnimations().filter(a => a.effect.getKeyframes().some(k => k.translate)).pop();
                      return a ? parseFloat(a.effect.getKeyframes()[0].translate) : 0; }"""
    assert pg.evaluate(lado, "register") > 0 and pg.evaluate(lado, "login") < 0
    assert pg.evaluate("() => { showPendingConfirmation('x@y.z'); return document.querySelector('.tb-aviso-auth svg').getAnimations().length > 0; }")
    _terminar(pg)
    assert pg.locator(".tb-aviso-auth h2").is_visible()
    assert not erros, erros[:3]


# --- Romance e fantasia -------------------------------------------------------
# utils.js, marcarNovos: o que chegou desde o último desenho de uma lista ganha
# item-novo (o segredo vira, o título e o fragmento da lenda caem no lugar). Relações e Mundo marcam; aqui, a mudança de verdade entre dois turnos.

def test_novos_so_depois_do_primeiro_desenho_e_sem_animacoes_nada(abrir):
    pg, erros = abrir("/game.html")
    r = pg.evaluate("""() => {
        const d = document.createElement('div'); document.body.appendChild(d);
        const lista = (...k) => { d.innerHTML = k.map(x => `<p data-novo="${x}">${x}</p>`).join(''); };
        lista();
        marcarNovos(d, 't:vazia');
        lista('a');
        marcarNovos(d, 't:vazia');
        const primeiro = d.querySelector('p').className;
        lista('a', 'b');
        marcarNovos(d, 't:vazia');
        const segundo = [...d.querySelectorAll('p')].map(p => p.className);
        lista('x');
        marcarNovos(d, 't:outra');
        const outra = d.querySelector('p').className;
        applyAnimacoes('desligadas');
        lista('a', 'b', 'c');
        marcarNovos(d, 't:vazia');
        return [primeiro, ...segundo, outra, d.querySelector('p:last-child').className];
    }""")
    assert r == ["item-novo", "", "item-novo", "", ""], r
    assert not erros, erros[:3]


def _romance(app_no_ar, abrir, estado, pagina="/game.html"):
    import requests
    url, _, cap = app_no_ar
    requests.post(f"{url}/__estado", json=copy.deepcopy(estado), timeout=10)
    pg, erros = abrir(pagina)

    def trocar(novo):
        requests.post(f"{url}/__estado", json=copy.deepcopy(novo), timeout=10)

    return pg, erros, trocar, lambda: trocar(cap.DIARIO)


def _romance_depois():
    from test_relacoes_navegador import ROMANCE
    antes = copy.deepcopy(ROMANCE)
    depois = copy.deepcopy(ROMANCE)
    lucas = depois["characters"]["lucas"]
    lucas["atitude"] = 65
    lucas["confianca"] = -40
    lucas["estagio"] = "namoro"
    lucas["momentos"].append({"titulo": "O primeiro beijo", "descricao": "Na escada", "tipo": "momento", "cap": 3})
    depois["segredos"]["o anel guardado"].update(revelado=True, como="descobriu", dono_sabe=False, cap_revelado=3)
    return antes, depois


def test_relacao_afeto_desliza_estagio_acende_e_momento_novo(app_no_ar, abrir):
    antes, depois = _romance_depois()
    pg, erros, trocar, voltar = _romance(app_no_ar, abrir, antes)
    try:
        pg.evaluate("() => window.Relacoes._abrir('pessoas')")
        pg.wait_for_selector("#relacoes-overlay .rel-cartao[data-nome='Lucas']", timeout=8000)
        trocar(depois)
        marca = pg.evaluate("""async () => {
            await window.Relacoes.sync();
            const c = document.querySelector(".rel-cartao[data-nome='Lucas']");
            const m = c.querySelector('.rel-afeto .psn-barra-marca');
            return [m.style.left, c.querySelector('.rel-afeto .rel-valor').className,
                    c.querySelector('.rel-confianca .rel-valor').className,
                    c.querySelector('.rel-segmentos').className,
                    !!c.querySelector('.rel-segmento-atual'),
                    c.querySelector('.rel-ultimo .rel-momento').className];
        }""")
        # A marca parte de onde estava (45 -> 72,5%) e desliza até 82,5%.
        assert marca[0] == "72.5%", marca
        assert "num-subiu" in marca[1] and "num-desceu" in marca[2], marca
        assert "num-subiu" in marca[3] and marca[4], marca
        assert "item-novo" in marca[5], marca
        # Conta com o sinal, a partir do valor de antes (+45), e termina no
        # texto de verdade.
        vistos = pg.evaluate("""async () => {
            const el = document.querySelector(".rel-cartao[data-nome='Lucas'] .rel-afeto .rel-valor");
            const v = new Set(); const fim = performance.now() + 900;
            while (performance.now() < fim) { v.add(el.textContent.trim()); await new Promise(r => requestAnimationFrame(r)); }
            return [...v];
        }""")
        assert all(t.startswith("+") and 45 <= int(t) <= 65 for t in vistos), vistos
        pg.wait_for_function("""() => document.querySelector(".rel-cartao[data-nome='Lucas'] .rel-afeto .psn-barra-marca")
                                   .style.left === '82.5%'""", timeout=3000)
        pg.wait_for_function("""() => document.querySelector(".rel-cartao[data-nome='Lucas'] .rel-afeto .rel-valor")
                                   .textContent.trim() === '+65'""", timeout=3000)
        assert not erros, erros[:3]
    finally:
        voltar()


def test_segredo_revelado_vira_e_a_aba_pulsa(app_no_ar, abrir):
    antes, depois = _romance_depois()
    pg, erros, trocar, voltar = _romance(app_no_ar, abrir, antes)
    try:
        pg.evaluate("() => window.Relacoes._abrir('segredos')")
        pg.wait_for_selector("#relacoes-overlay .rel-segredo", timeout=8000)
        trocar(depois)
        r = pg.evaluate("""async () => {
            await window.Relacoes.sync();
            const novos = [...document.querySelectorAll('#rel-lista .rel-segredo.item-novo')].map(e => e.dataset.titulo);
            const velhos = [...document.querySelectorAll('#rel-lista .rel-segredo:not(.item-novo)')].map(e => e.dataset.titulo);
            const aba = document.querySelector("#rel-abas [data-aba='segredos'] .elc-filtro-conta").className;
            const selo = document.querySelector('#rel-lista .rel-segredo.item-novo');
            const anims = [selo, ...selo.querySelectorAll('*')].map(e => getComputedStyle(e).animationName);
            return [novos, velhos, aba, anims];
        }""")
        assert r[0] == ["O anel guardado"], r
        assert "O irmão na prisão" in r[1], r
        assert "num-subiu" in r[2], r
        assert "pecaRevela" in r[3], r
        assert not erros, erros[:3]
    finally:
        voltar()


def test_encontro_proximo_faz_a_barra_pulsar(app_no_ar, abrir):
    from test_relacoes_navegador import ROMANCE
    longe = copy.deepcopy(ROMANCE)
    longe["relogio"] = {"dia": 2, "hora": 8}
    perto = copy.deepcopy(ROMANCE)
    perto["relogio"] = {"dia": 3, "hora": 17}
    pg, erros, trocar, voltar = _romance(app_no_ar, abrir, longe)
    try:
        pg.wait_for_selector("#sb-encontro:not(.hidden)", timeout=8000)
        assert "sb-encontro-chegando" not in pg.get_attribute("#sb-encontro", "class")
        trocar(perto)
        pg.evaluate("() => refreshMemory()")
        pg.wait_for_function("() => document.getElementById('sb-encontro').classList.contains('sb-encontro-chegando')",
                             timeout=5000)
        assert not erros, erros[:3]
    finally:
        voltar()


def _fantasia_depois():
    from test_mundo_navegador import FANTASIA
    antes = copy.deepcopy(FANTASIA)
    depois = copy.deepcopy(FANTASIA)
    depois["renome"] = {"valor": 50, "historico": depois["renome"]["historico"]
                        + [{"delta": 15, "motivo": "Salvaram a caravana", "cap": 4}]}
    depois["faccoes"]["casa vael"]["reputacao"] = 20
    depois["titulos"].append({"titulo": "Matadora de Wyrms", "quem": "Aria", "motivo": "O wyrm de Cinza", "cap": 4})
    depois["lendas"]["a coroa afogada"]["fragmentos"].append(
        {"texto": "A coroa brilha nas noites sem lua", "fonte": "uma criança", "cap": 4})
    return antes, depois


def test_renome_sobe_reputacao_desce_e_o_titulo_chega(app_no_ar, abrir):
    antes, depois = _fantasia_depois()
    pg, erros, trocar, voltar = _romance(app_no_ar, abrir, antes)
    try:
        pg.evaluate("() => window.Mundo._abrir('renome')")
        pg.wait_for_selector("#mundo-overlay .mnd-renome", timeout=8000)
        trocar(depois)
        r = pg.evaluate("""async () => {
            await window.Mundo.sync();
            const fac = document.querySelector(".mnd-faccao[data-nome='Casa Vael']");
            return [document.querySelector('.mnd-renome .rel-valor').className,
                    document.querySelector('.mnd-fama > span').style.width,
                    fac.querySelector('.rel-valor').className,
                    fac.querySelector('.psn-barra-marca').style.left,
                    [...document.querySelectorAll('.mnd-titulo-item.item-novo')].map(e => e.dataset.titulo)];
        }""")
        assert "num-subiu" in r[0] and r[1] == "35%", r
        assert "num-desceu" in r[2] and r[3] == "70%", r
        assert r[4] == ["Matadora de Wyrms"], r
        assert not erros, erros[:3]
    finally:
        voltar()


def test_fragmento_novo_de_lenda_se_encaixa(app_no_ar, abrir):
    antes, depois = _fantasia_depois()
    pg, erros, trocar, voltar = _romance(app_no_ar, abrir, antes)
    try:
        pg.evaluate("() => window.Mundo._abrir('lendas')")
        pg.wait_for_selector("#mundo-overlay .mnd-lenda", timeout=8000)
        pg.wait_for_timeout(400)      # deixa a leitura da abertura terminar antes de trocar o estado
        trocar(depois)
        r = pg.evaluate("""async () => {
            await window.Mundo.sync();
            return [...document.querySelectorAll('.mnd-lenda .rel-momento')].map(e => e.classList.contains('item-novo'));
        }""")
        assert r == [False, True], r
        assert not erros, erros[:3]
    finally:
        voltar()


# --- Barra lateral e menu -----------------------------------------------------
# barra.js: o lugar novo vira a placa; quando vira o dia, o sol ou a lua cruza a
# mesa. menu.js: as casas do tabuleiro caem em sequência; "Gerar com IA" rola o
# dado enquanto espera, e os campos preenchidos aparecem um a um.

def _com_relogio(cap, dia, hora, local="Villa Ravenhurst"):
    e = copy.deepcopy(cap.DIARIO)
    e["relogio"] = {"dia": dia, "hora": hora}
    e["current_location"] = local
    return e


# acontecimentos.js: o que muda no meio do turno é encenado na peça dele.
def _mesa(cap, **mudar):
    """Um estado da campanha de captura, com as fichas do grupo de verdade."""
    e = copy.deepcopy(cap._BASE)
    e["quests"] = {"a audiencia real": {
        "titulo": "A audiência real", "status": "ativa", "descricao": "", "quem_deu": "", "recompensa": "", "cap_inicio": 1,
        "objetivos": [{"texto": "Chegar ao palácio", "feito": False}, {"texto": "Falar com Elara", "feito": False}]}}
    s = e["characters"]["natasha"]["sheet"]
    s["xp"] = s["xp_proximo"] - 10
    return e


def _depois(antes):
    d = copy.deepcopy(antes)
    n, s, h = (d["characters"][k] for k in ("natasha", "stelar", "helena"))
    n["sheet"]["xp"] += 15
    s["sheet"]["condicoes"] = [{"nome": "envenenado", "duracao": 3}]
    h["sheet"]["vida_atual"] = 0
    h["sheet"]["ouro"] = h["sheet"].get("ouro", 0) + 35
    h["inventario"].append({"nome": "Corda de Seda", "qtd": 1})
    d["quests"]["a audiencia real"]["objetivos"][0]["feito"] = True
    d["quests"]["o ladrao"] = {"titulo": "O ladrão de relíquias", "status": "ativa", "descricao": "", "objetivos": [],
                              "quem_deu": "", "recompensa": "", "cap_inicio": 1}
    d["characters"]["brann"] = {"name": "Brann", "status": "vivo"}
    d["party"].append({"name": "Brann", "role": "Guia", "notes": ""})
    d["locations"]["torre do farol"] = {"name": "Torre do Farol", "description": "No alto do penhasco."}
    return d


ESPIAR_FATOS = """() => { window.__fatos = []; const v = Acontecimentos.ver;
    Acontecimentos.ver = (...a) => { const f = v(...a); window.__fatos.push(...f.map(e => e.tipo)); return f; }; }"""


def test_o_que_acontece_no_turno_e_encenado_uma_vez(app_no_ar, abrir):
    _, _, cap = app_no_ar
    antes = _mesa(cap)
    pg, erros, trocar, voltar = _romance(app_no_ar, abrir, antes)
    try:
        pg.wait_for_selector(".sb-heroi[data-nome='Natasha'] .sb-heroi-num", timeout=8000)
        pg.wait_for_selector("#tb-chegada", state="detached", timeout=8000)
        assert pg.locator(".toast").count() == 0              # o primeiro estado não é notícia
        pg.evaluate(ESPIAR_FATOS)
        trocar(_depois(antes))
        pg.evaluate("() => refreshMemory()")
        pg.wait_for_function("() => window.__fatos.length", timeout=8000)
        fatos = pg.evaluate("() => window.__fatos")
        assert fatos == ["caiu", "podeSubir", "missaoNova", "objetivo", "entrou", "condicao",
                         "xp", "item", "ouro", "lugar"], fatos
        # Os recados com selo, na ordem, sem empurrar os que ainda se leem.
        pg.wait_for_function("() => document.querySelectorAll('.toast-fato .toast-selo svg').length === 3", timeout=8000)
        assert pg.locator(".toast").first.inner_text().strip() == "Helena caiu!"
        assert pg.locator(".toast").count() == 3
        pg.wait_for_function("() => [...document.querySelectorAll('.toast')].some(t => t.textContent.includes('Brann entrou no grupo'))", timeout=12000)
        # O mesmo estado de novo não repete nada.
        pg.evaluate("async () => { window.__fatos.length = 0; await refreshMemory(); await Barra.render(window._lastMem); }")
        pg.wait_for_timeout(900)
        assert pg.evaluate("() => window.__fatos") == []
        assert not erros, erros[:3]
    finally:
        voltar()


def test_o_gesto_espera_a_tela_fechar_e_o_heroi_conta_na_tela_dela(app_no_ar, abrir):
    _, _, cap = app_no_ar
    antes = _mesa(cap)
    pg, erros, trocar, voltar = _romance(app_no_ar, abrir, antes)
    try:
        pg.wait_for_selector(".sb-heroi[data-nome='Natasha'] .sb-heroi-num", timeout=8000)
        pg.wait_for_selector("#tb-chegada", state="detached", timeout=8000)
        pg.evaluate("() => window.Diario._abrir()")
        pg.wait_for_function("() => document.body.classList.contains('diario-on')", timeout=8000)
        _espiar(pg, "voar", "tremer")
        depois = copy.deepcopy(antes)
        depois["characters"]["helena"]["inventario"].append({"nome": "Corda de Seda", "qtd": 1})
        depois["quests"]["o ladrao"] = {"titulo": "O ladrão de relíquias", "status": "ativa", "descricao": "", "objetivos": [],
                                       "quem_deu": "", "recompensa": "", "cap_inicio": 1}
        trocar(depois)
        pg.evaluate("() => refreshMemory()")
        pg.wait_for_selector(".toast-fato", timeout=8000)
        pg.wait_for_timeout(900)
        assert pg.locator(".toast-fato").all_inner_texts() == ["Missão nova: O ladrão de relíquias"]
        assert _cenas(pg) == []
        pg.evaluate("() => window.Diario._fechar()")
        pg.wait_for_function("() => window.__cenas.some(c => c[0] === 'voar')", timeout=5000)
        assert not erros, erros[:3]
    finally:
        voltar()


def test_sem_animacoes_o_recado_fica_e_nada_voa(app_no_ar, abrir):
    import requests
    url, _, cap = app_no_ar
    antes = _mesa(cap)
    requests.post(f"{url}/__estado", json=copy.deepcopy(antes), timeout=10)
    pg, erros = abrir("/game.html", animacoes="desligadas")
    try:
        pg.wait_for_selector(".sb-heroi[data-nome='Natasha'] .sb-heroi-num", timeout=8000)
        pg.wait_for_timeout(300)
        requests.post(f"{url}/__estado", json=_depois(antes), timeout=10)
        pg.evaluate("() => refreshMemory()")
        pg.wait_for_function("() => document.querySelectorAll('.toast-fato').length === 3", timeout=8000)
        assert pg.locator("#fx-camada > *").count() == 0
        assert not erros, erros[:3]
    finally:
        requests.post(f"{url}/__estado", json=copy.deepcopy(cap.DIARIO), timeout=10)


def test_uma_animacao_que_para_de_andar_e_solta(abrir):
    """O navegador engasgado não deixa a peça presa no quadro invisível."""
    pg, erros = abrir("/game.html")
    r = pg.evaluate("""async () => {
        const d = document.createElement('div'); d.textContent = 'x'; document.body.appendChild(d);
        const a = Anim.mover(d, [{ opacity: 0 }, { opacity: 1 }], { duration: 100 });
        a.pause(); a.currentTime = 0;
        const preso = getComputedStyle(d).opacity;
        await new Promise(r => setTimeout(r, 1900));
        return [preso, getComputedStyle(d).opacity];
    }""")
    assert r == ["0", "1"], r
    assert not erros, erros[:3]


def test_o_dia_que_vira_traz_o_sol_ou_a_lua_e_a_hora_sozinha_nao(app_no_ar, abrir):
    _, _, cap = app_no_ar
    pg, erros, trocar, voltar = _romance(app_no_ar, abrir, _com_relogio(cap, 4, 10))
    try:
        pg.wait_for_selector("#sb-tempo:not(.hidden)", timeout=8000)
        pg.wait_for_selector("#tb-chegada", state="detached", timeout=8000)
        _espiar(pg, "passarODia", "virarPlaca", "virarOCeu")

        def andar(dia, hora, **lugar):
            trocar(_com_relogio(cap, dia, hora, **lugar))
            return pg.evaluate("async () => { window.__cenas.length = 0; await refreshMemory(); return window.__cenas; }")

        assert andar(4, 12) == []                              # só a hora
        assert andar(4, 16) == [["virarOCeu"]]                 # o sol se põe na placa
        assert pg.get_attribute("#sb-ceu", "data-ceu") == "poente"
        assert andar(4, 20) == [["passarODia", True], ["virarOCeu"]]     # anoiteceu
        assert pg.locator(".fx-ceu.noite b").inner_text() == "Anoitece"
        # Outro pedido durante a cena não empilha um céu por cima do outro.
        assert andar(5, 7) == [["passarODia", False], ["virarOCeu"]]
        assert pg.locator(".fx-ceu").count() == 1
        pg.wait_for_function("() => !document.querySelector('.fx-ceu')", timeout=6000)
        assert andar(5, 22) == [["passarODia", True], ["virarOCeu"]]
        pg.wait_for_function("() => !document.querySelector('.fx-ceu')", timeout=6000)
        assert andar(6, 7) == [["passarODia", False], ["virarOCeu"]]
        assert pg.locator(".fx-ceu.dia b").inner_text() == "Amanhece"
        pg.wait_for_function("() => !document.querySelector('.fx-ceu')", timeout=6000)
        assert andar(6, 22) == [["passarODia", True], ["virarOCeu"]]
        assert pg.locator(".fx-ceu.noite").count() == 1
        assert andar(6, 23, local="Avenida dos Mil Sóis") == [["virarPlaca"]]
        pg.wait_for_function("() => !document.querySelector('.fx-ceu')", timeout=6000)
        assert not erros, erros[:3]
    finally:
        voltar()


def test_lista_de_campanhas_cai_em_sequencia_uma_vez_so(abrir):
    pg, erros = abrir("/menu.html")
    pg.wait_for_selector("#campaign-list .campaign-item", timeout=8000)
    r = pg.evaluate("""() => [...document.querySelectorAll('#campaign-list .campaign-item')].map(e =>
        [e.style.getPropertyValue('--i'), getComputedStyle(e).animationName])""")
    # O nome da animação, e não getAnimations(): ela dura meio segundo e, com a
    # máquina ocupada, já acabou quando o teste olha.
    assert r and r == [[str(n), "casaChega"] for n in range(len(r))], r
    # Recarregar a lista (depois de apagar ou salvar) não repete a entrada.
    pg.evaluate("async () => { await loadCampaigns(); }")
    assert pg.evaluate("""() => getComputedStyle(document.querySelector('#campaign-list .campaign-item'))
                              .animationName""") == "none"
    assert not erros, erros[:3]


def test_gerar_com_ia_rola_o_dado_e_os_campos_chegam_um_a_um(abrir):
    pg, erros = abrir("/menu.html")
    _terminar(pg)
    liberar = []
    pg.route("**/api/campaigns/generate-lore", lambda rota: liberar.append(rota))
    pg.evaluate("""() => { openWizard(); document.getElementById('wz-name').value = 'Teste';
        document.getElementById('wz-ai-prompt').value = 'um farol assombrado';
        window.__gerando = generateLore(); }""")
    pg.wait_for_function("() => document.querySelector('#wz-ai-btn .dado-gerando')", timeout=3000)
    assert pg.is_disabled("#wz-ai-btn")
    pg.wait_for_timeout(200)
    assert liberar, "o pedido não saiu"
    liberar[0].fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "lore": {
        "story_summary": "Um farol que acende sozinho.", "current_scene": "A tempestade chega.",
        "current_location": "O Farol", "locations": [{"name": "O Farol", "description": "Na ponta"}]}}))
    pg.evaluate("async () => { await window.__gerando; }")
    r = pg.evaluate("""() => ['wz-summary', 'wz-scene', 'wz-location'].map(id => {
        const el = document.getElementById(id);
        return [el.value, el.classList.contains('campo-preenchido'), el.style.getPropertyValue('--i')]; })""")
    assert [x[1] for x in r] == [True, True, True], r
    assert [x[2] for x in r] == ["0", "1", "2"], r
    assert pg.text_content("#wz-ai-btn").strip() == "Gerar com IA"
    assert pg.locator("#wz-ai-btn .dado-gerando").count() == 0
    assert not erros, erros[:3]


def test_barra_a_contagem_do_atalho_pulsa_e_o_progresso_da_missao_desliza(app_no_ar, abrir):
    _, _, cap = app_no_ar
    antes = _com_relogio(cap, 4, 16)
    antes["quests"]["a audiencia real"]["objetivos"] = [
        {"texto": "Chegar ao palácio", "feito": False}, {"texto": "Falar com Elara", "feito": False}]
    depois = copy.deepcopy(antes)
    depois["quests"]["a audiencia real"]["objetivos"][0]["feito"] = True
    depois["quests"]["o ladrao de reliquias"] = {
        "titulo": "O ladrão de relíquias", "status": "ativa", "descricao": "", "objetivos": [],
        "quem_deu": "", "recompensa": "", "cap_inicio": 1}
    pg, erros, trocar, voltar = _romance(app_no_ar, abrir, antes)
    try:
        pg.wait_for_selector("#sb-atalho-missoes .sb-atalho-conta", timeout=8000)
        trocar(depois)
        r = pg.evaluate("""async () => {
            await refreshMemory();
            const conta = document.querySelector('#sb-atalho-missoes .sb-atalho-conta');
            const trilho = document.querySelector('#sb-missao .sb-missao-trilho > span');
            return [conta.className, trilho.style.width,
                    document.querySelector('#sb-missao .sb-missao-conta').className];
        }""")
        assert "num-subiu" in r[0], r
        assert r[1] == "0%", r              # parte de onde estava...
        assert "num-subiu" in r[2], r
        pg.wait_for_function("() => document.querySelector('#sb-missao .sb-missao-trilho > span').style.width === '50%'",
                             timeout=3000)       # ...e chega à metade
        assert not erros, erros[:3]
    finally:
        voltar()


# ---------------------------------------------------------------------------
# O painel do item aberto mora na coluna da direita. Ele é filho do cartão: um
# `transform` no cartão (o mouse em cima, a entrada da tela) o arrastaria para
# dentro da lista.
# ---------------------------------------------------------------------------

PAINEL_FORA = """() => {
  const p = document.querySelector('.inv-item-on > .inv-item-dentro'), f = document.querySelector('.inv-painel-fundo');
  if (!p || !f) return 'sem painel';
  const a = p.getBoundingClientRect(), b = f.getBoundingClientRect();
  const longe = Math.max(Math.abs(a.left - b.left), Math.abs(a.right - b.right), Math.abs(a.top - b.top), Math.abs(a.bottom - b.bottom));
  return longe > 6 ? `a ${Math.round(longe)}px` : ''; }"""


def test_o_painel_do_item_fica_na_coluna_com_o_mouse_em_cima(app_no_ar, abrir):
    import requests
    url, _, cap = app_no_ar
    requests.post(f"{url}/__estado", json=copy.deepcopy(cap.MOCHILA), timeout=10)
    try:
        pg, erros = abrir("/game.html")
        # A entrada: cada quadro desde a abertura, até tudo pousar.
        pg.evaluate("""() => { window.__fora = []; const ver = (%s);
            const olhar = () => { const r = ver(); if (r && r !== 'sem painel') window.__fora.push(r); if (!window.__chega) requestAnimationFrame(olhar); };
            olhar(); window.Inventory._abrir('Stelar'); }""" % PAINEL_FORA)
        pg.wait_for_selector(".inv-item-on", timeout=10000)
        pg.wait_for_timeout(2600)
        assert pg.evaluate("() => { window.__chega = 1; return window.__fora; }") == []
        assert pg.evaluate(PAINEL_FORA) == ""
        for item in pg.locator(".inv-item .inv-item-frente").all()[:4]:
            item.hover()
            pg.wait_for_timeout(260)
            assert pg.evaluate(PAINEL_FORA) == "", "o mouse por cima soltou o painel"
            item.click()
            for _ in range(4):
                assert pg.evaluate(PAINEL_FORA) == "", "o clique soltou o painel"
                pg.wait_for_timeout(90)
        # Nenhum nome sai do cartão nem parte uma palavra no meio.
        partidas = pg.evaluate('''() => [...document.querySelectorAll('.inv-item-nome')].flatMap(n => {
            const t = n.firstChild, r = document.createRange(), ruins = [];
            for (const m of t.textContent.matchAll(/\\S+/g)) { r.setStart(t, m.index); r.setEnd(t, m.index + m[0].length);
              if (new Set([...r.getClientRects()].map(c => Math.round(c.top))).size > 1) ruins.push(m[0]); }
            return ruins; })''')
        assert partidas == []
        # E os fechados continuam subindo sob o mouse.
        pg.locator(".inv-item:not(.inv-item-on) .inv-item-frente").first.hover()
        pg.wait_for_timeout(400)
        assert pg.evaluate("() => getComputedStyle(document.querySelector('.inv-item:hover')).transform") != "none"
        assert not erros, erros[:3]
    finally:
        requests.post(f"{url}/__estado", json=copy.deepcopy(cap.DIARIO), timeout=10)
