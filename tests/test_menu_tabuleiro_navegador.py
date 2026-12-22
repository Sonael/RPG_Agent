"""
test_menu_tabuleiro_navegador.py

O login e o menu no visual de tabuleiro. A aparência se confere nas capturas;
aqui ficam as regras: a última campanha já vem escolhida, a escolha sobrevive a
recarregar, nome com HTML não vira HTML, nada vaza para o lado, e o modelo
escolhido nos Ajustes do Mestre fica guardado e chega ao servidor.

Depende do Playwright, que não está em requirements-dev.txt. Sem ele o arquivo
é pulado:

    pip install playwright && playwright install chromium
"""
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent

pytest.importorskip("playwright.sync_api",
                    reason="Playwright não instalado — veja o docstring")

sys.path.insert(0, str(RAIZ / "scripts"))

pytestmark = pytest.mark.slow

GRUPO = [{"nome": n, "papel": "guerreiro", "vida": 5, "vida_max": 10}
         for n in ("Alden", "Brom", "Isolde", "Finn", "Sarya", "Tavo")]


def _campanha(nome, **extra):
    return {"name": nome, "chapter": 4, "location": "Forja do Torbin", "characters": 3, "events": 2,
            "has_history": True, "genero": "fantasia", "dnd": True, "dia": 3, "hora": 9, "minutos": 5,
            "grupo": GRUPO[:2], "missao": {"titulo": "A Sombra", "total": 3, "feitos": 1, "outras": 0},
            "ultimo": "O retorno à forja.", **extra}


DUAS = [_campanha("Teste3"), _campanha("Outra", genero="scifi", dnd=False, has_history=False)]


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
    """abrir(caminho, campanhas, chave, tela) -> (pg, erros, pedidos)"""
    from playwright.sync_api import sync_playwright

    url, nome, cap = app_no_ar
    pw = sync_playwright().start()
    nav = pw.chromium.launch()

    def _abrir(caminho="/menu.html", campanhas=DUAS, chave=True, tela=(1440, 900), status=200, modelos=None):
        ctx = nav.new_context(viewport={"width": tela[0], "height": tela[1]})
        if caminho != "/login.html":
            ctx.add_init_script(cap._script_de_semente(nome, "pergaminho", cap.HISTORICO))
        estado = {"campanhas": list(campanhas), "status": status}
        pedidos = []

        def lista(rota):
            rota.fulfill(status=estado["status"], content_type="application/json",
                         body=json.dumps(estado["campanhas"] if estado["status"] == 200 else {"error": "caiu"}))

        def iniciar(rota):
            pedidos.append(rota.request.post_data_json)
            rota.fulfill(status=500, content_type="application/json", body=json.dumps({"error": "parou aqui"}))

        ctx.route("**/api/campaigns", lista)
        ctx.route("**/api/session/start", iniciar)
        ctx.route("**/api/user/keys", lambda rota: rota.fulfill(
            status=200, content_type="application/json",
            body=json.dumps({"ok": True, "chaves": {"google": {"definida": chave, "fim": "abcd"}}})))
        if modelos is not None:
            ctx.route("**/api/gemini/models", lambda rota: rota.fulfill(
                status=200, content_type="application/json",
                body=json.dumps({"ok": True, "models": modelos, "error": ""})))
        pg = ctx.new_page()
        erros = []
        pg.on("pageerror", lambda e: erros.append(str(e)))
        pg.goto(f"{url}{caminho}", wait_until="networkidle")
        pg.estado = estado
        return pg, erros, pedidos

    try:
        yield _abrir
    finally:
        nav.close()
        pw.stop()


def _titulo(pg):
    return pg.locator("#palco h2").inner_text()


# --- A campanha escolhida -----------------------------------------------------

def test_a_ultima_jogada_ja_vem_escolhida(abrir):
    pg, erros, _ = abrir()
    assert _titulo(pg) == "Teste3"
    palco = pg.locator("#palco").inner_text()
    for trecho in ("Forja do Torbin", "Dia 3, 9h05", "Capítulo IV", "regras de D&D", "O retorno à forja.", "1 de 3"):
        assert trecho in palco, (trecho, palco)
    assert pg.locator("#start-btn").inner_text() == "Continuar"
    assert pg.locator("#campaign-list .campaign-item.selected").count() == 1
    assert not erros, erros[:3]


def test_escolher_outra_troca_o_palco_e_sobrevive_a_recarregar(abrir):
    pg, erros, _ = abrir()
    pg.locator("#campaign-list .campaign-item").nth(1).click()
    assert _titulo(pg) == "Outra"
    assert "narrativa livre" in pg.locator("#palco").inner_text()
    assert pg.locator("#start-btn").inner_text() == "Começar"       # ainda não tem história
    pg.evaluate("() => loadCampaigns()")
    assert _titulo(pg) == "Outra"
    pg.estado["campanhas"] = DUAS[:1]                               # apagada
    pg.evaluate("() => loadCampaigns()")
    assert _titulo(pg) == "Teste3"
    assert not erros, erros[:3]


def test_nome_com_html_e_aspas_nao_vira_html(abrir):
    nome = """<img src=x onerror="window.__furo=1"> 'aspas' & "duplas\""""
    pg, erros, _ = abrir(campanhas=[DUAS[0], _campanha(
        nome, location=nome, ultimo=nome, grupo=[{"nome": nome, "papel": nome}],
        missao={"titulo": nome, "total": 0, "feitos": 0, "outras": 0})])
    pg.locator("#campaign-list .campaign-item").nth(1).click()
    assert _titulo(pg) == nome
    pg.locator("#palco .perigo").click()                            # o aviso de apagar também mostra o nome
    pg.wait_for_selector("#dialog-overlay:not(.hidden)", timeout=3000)
    assert pg.locator("#palco img, #campaign-list img, #dialog-overlay img").count() == 0
    assert pg.evaluate("() => window.__furo") is None
    assert not erros, erros[:3]


def test_lista_antiga_sem_o_resumo_ainda_abre(abrir):
    pg, erros, _ = abrir(campanhas=[{"name": "Antiga", "chapter": 1, "location": "", "characters": 0, "events": 0}])
    assert _titulo(pg) == "Antiga"
    assert not erros, erros[:3]


def test_sem_campanhas_convida_a_criar(abrir):
    pg, erros, _ = abrir(campanhas=[])
    assert "A mesa está pronta" in pg.locator("#palco").inner_text()
    pg.locator("#palco .tb-ouro").click()
    assert pg.locator("#wizard-overlay:not(.hidden)").count() == 1
    assert not erros, erros[:3]


def test_servidor_fora_do_ar_oferece_tentar_de_novo(abrir):
    pg, erros, _ = abrir(status=500)
    assert "Não deu para buscar" in pg.locator("#palco").inner_text()
    pg.estado["status"] = 200
    pg.locator("#palco button").click()
    pg.wait_for_selector("#start-btn", timeout=5000)
    assert _titulo(pg) == "Teste3"
    assert not erros, erros[:3]


# --- Cabe na tela -------------------------------------------------------------

@pytest.mark.parametrize("tela", [(1440, 900), (1366, 650), (1024, 768), (820, 1180), (390, 844), (340, 640)])
@pytest.mark.parametrize("caminho", ["/menu.html", "/login.html"])
def test_nada_vaza_para_o_lado(abrir, caminho, tela):
    cheias = [_campanha(f"Campanha de nome comprido {i}", grupo=GRUPO,
                        location="Um lugar de nome muito comprido mesmo, no fim do mundo") for i in range(9)]
    pg, erros, _ = abrir(caminho, campanhas=cheias, tela=tela)
    largura, tela_larg = pg.evaluate("() => [document.documentElement.scrollWidth, innerWidth]")
    assert largura <= tela_larg, (largura, tela_larg)
    if caminho == "/menu.html":
        for alvo in ("#start-btn", "#mestre-btn", "#settings-fixed-wrapper button", "#guide-fixed-wrapper button"):
            caixa = pg.locator(alvo).bounding_box()
            assert caixa["x"] >= 0 and caixa["x"] + caixa["width"] <= tela_larg, (alvo, caixa)
    assert not erros, erros[:3]


# --- Ajustes do Mestre ---------------------------------------------------------

def test_modelo_escolhido_fica_guardado_e_vai_para_o_servidor(abrir):
    pg, erros, pedidos = abrir()
    pg.locator("#mestre-btn").click()
    assert pg.locator("#modelos input:checked").count() == 1
    cartao = pg.locator("#modelos .tb-modelo", has_text="Gemini 3.8 Flash").first
    nome = cartao.locator("b").inner_text()
    cartao.click()
    valor = pg.evaluate("() => document.getElementById('model-select').value")
    assert valor == "gemini-3.8-flash"
    pg.keyboard.press("Escape")
    assert pg.locator("#mestre-overlay.hidden").count() == 1
    pg.locator("#start-btn").click()
    pg.wait_for_function("() => document.getElementById('start-btn').textContent === 'Continuar'")
    assert pedidos and pedidos[0]["model"] == valor, pedidos
    pg.reload(wait_until="networkidle")
    assert pg.evaluate("() => document.getElementById('model-select').value") == valor
    assert nome in pg.locator("#mestre-btn").inner_text()
    assert not erros, erros[:3]


def test_so_tem_gemini_e_o_pago_vem_avisado(abrir):
    from rpg import modelos
    def do_google(mid, nome):
        return {"name": f"models/{mid}", "displayName": nome, "supportedGenerationMethods": ["generateContent"]}
    lista = modelos.para_o_menu([
        do_google("gemini-3.5-flash-lite", "Gemini 3.5 Flash-Lite"), do_google("gemini-4-neon", "Gemini 4 Neon"),
        do_google("gemini-3.8-flash-tts", "Gemini 3.8 Flash TTS"), do_google("gemma-4-31b-it", "Gemma 4 31B")])
    pg, erros, _ = abrir(modelos=lista)
    pg.evaluate("() => localStorage.setItem('rpg_modelo', 'deepseek:deepseek-chat')")      # a escolha de antes
    pg.reload(wait_until="networkidle")
    pg.locator("#mestre-btn").click()
    cartoes = pg.locator("#modelos .tb-modelo")
    assert cartoes.locator("b").all_inner_texts() == ["Gemini 4 Neon", "Gemini 3.5 Flash-Lite"]
    assert "plano pago" in cartoes.nth(0).inner_text()
    assert cartoes.nth(1).locator("input").is_checked() and "sugerido" in cartoes.nth(1).inner_text().lower()
    janela = pg.locator("#mestre-overlay").inner_text()
    assert "DeepSeek" not in janela and "Gemma" not in janela
    assert pg.locator("#mestre-overlay input[type=password]").count() == 1
    assert not erros, erros[:3]


def test_sem_chave_avisa_mas_nao_tranca(abrir):
    pg, erros, _ = abrir(chave=False)
    assert pg.locator("#nota-chave").is_visible()
    assert pg.locator("#start-btn").is_enabled()                    # o servidor pode ter a chave dele
    pg.locator("#nota-chave button").click()
    assert pg.evaluate("() => document.activeElement.id") == "google-api-key-input"
    assert pg.locator("#selo-google").inner_text() == "sem chave"
    assert not erros, erros[:3]


def test_com_chave_nao_avisa(abrir):
    pg, erros, _ = abrir()
    assert not pg.locator("#nota-chave").is_visible()
    assert pg.locator("#mestre-btn").inner_text().startswith("Mestre: ")
    assert not erros, erros[:3]


# --- Login ---------------------------------------------------------------------

def test_login_envia_uma_vez_so_com_o_enter(abrir):
    pg, erros, _ = abrir("/login.html")
    pedidos = []
    pg.route("**/api/auth/login", lambda rota: (pedidos.append(rota.request.post_data_json), rota.fulfill(
        status=401, content_type="application/json", body=json.dumps({"error": "E-mail ou senha incorretos."}))))
    pg.fill("#auth-email", "teste@exemplo.test")
    pg.press("#auth-email", "Enter")
    assert pg.evaluate("() => document.activeElement.id") == "auth-password"
    pg.fill("#auth-password", "senha-de-teste")
    pg.press("#auth-password", "Enter")
    pg.wait_for_function("() => document.getElementById('auth-error').textContent.trim() !== ''")
    pg.wait_for_timeout(200)
    assert len(pedidos) == 1, pedidos
    assert not erros, erros[:3]


def test_criar_conta_muda_o_botao_e_a_confirmacao_escapa_o_email(abrir):
    pg, erros, _ = abrir("/login.html")
    pg.locator("#tab-register").click()
    assert pg.locator("#auth-submit-btn").inner_text() == "Criar conta"
    assert pg.get_attribute("#auth-password", "autocomplete") == "new-password"
    pg.evaluate("() => showPendingConfirmation('<img src=x>@a.test')")
    assert "<img src=x>@a.test" in pg.locator("#auth-painel").inner_text()
    assert pg.locator("#auth-painel img").count() == 0
    assert not erros, erros[:3]
