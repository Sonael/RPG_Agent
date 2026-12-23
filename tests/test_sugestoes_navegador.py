"""
test_sugestoes_navegador.py

O botão "O que posso fazer?" em cima do campo de escrever: nasce fechado, só
fala com a IA quando se abre, e escolher preenche o campo sem enviar.

O servidor é o de verdade, com um Mestre de mentira. Depende do Playwright.
"""
import asyncio
import json
import sys
import threading
import time
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
pytest.importorskip("playwright.sync_api", reason="Playwright não instalado")
sys.path.insert(0, str(RAIZ / "scripts"))
pytestmark = pytest.mark.slow

CENA = "A porta range. **Oto** espera do outro lado."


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


@pytest.fixture(params=[(1440, 900), (375, 812)], ids=["computador", "celular"])
def jogo(app_no_ar, monkeypatch, request):
    import requests
    import server
    from google.genai import types
    from playwright.sync_api import sync_playwright
    from rpg import decisao, memory

    url, nome, cap = app_no_ar
    requests.post(f"{url}/__estado", json={}, timeout=10)
    memory.bind(cap.USER_ID, nome)
    memory.campaign["conversation_history"] = [{"role": "user", "text": "Abro a porta."}, {"role": "assistant", "text": CENA}]
    monkeypatch.setattr(server, "_verify_agent_response", lambda *a, **k: [])
    monkeypatch.setattr(decisao, "missoes", lambda *a, **k: None)
    server._rate_buckets.clear()

    class _Evento:
        usage_metadata = None

        def __init__(self, texto):
            self.content = types.Content(role="model", parts=[types.Part(text=texto)])

        def is_final_response(self):
            return True

    class Mestre:
        ouvidas, solto = [], threading.Event()

        async def run_async(self, user_id, session_id, new_message):
            self.ouvidas.append(new_message.parts[0].text)
            while not self.solto.is_set():
                await asyncio.sleep(.05)
            yield _Evento("Oto abaixa a lamparina.")

    mestre = Mestre()
    mestre.ouvidas = []
    mestre.solto = threading.Event()
    server.get_loop()
    server._sessions[cap.USER_ID] = {"runner": mestre, "model_id": "gemini-3-flash", "adk_user": "u", "adk_session": "s",
                                     "campanha": nome, "chave_google": "", "abriu": True}
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        larg, alt = request.param
        ctx = nav.new_context(viewport={"width": larg, "height": alt})
        ctx.add_init_script(cap._script_de_semente(nome, "pergaminho", []))
        # Como fica depois da primeira carga: a abertura ainda guardada.
        ctx.add_init_script("""() => {}; try { const s = JSON.parse(localStorage.getItem('rpg_session'));
            localStorage.setItem('rpg_session', JSON.stringify({ ...s, recem_aberta: false, opening: 'COMECE a campanha NOVA.', model_id: 'gemini-3-flash' })); } catch (_) {}""")
        pg = ctx.new_page()
        pg.erros = []
        pg.on("pageerror", lambda e: pg.erros.append(str(e)))
        pg.mestre, pg.server, pg.sess, pg.cap, pg.nome = mestre, server, server._sessions[cap.USER_ID], cap, nome
        pg.jogo = f"{url}/game.html"
        try:
            yield pg
        finally:
            mestre.solto.set()
            nav.close()
            for _ in range(100):
                if not server._em_turno(pg.sess):
                    break
                time.sleep(.05)
            server._sessions.pop(cap.USER_ID, None)
        assert not pg.erros, pg.erros[:3]


QUATRO = ["Pergunto a Oto quem o mandou até aqui e o que ele quer de nós.", "Examino o batente em busca de marcas.",
          "Avanço e tomo a lamparina da mão dele.", "Recuo um passo e fecho a porta."]


@pytest.fixture
def ideias(jogo, monkeypatch):
    pg = jogo
    pg.pedidos, pg.respostas = [], [json.dumps({"sugestoes": QUATRO})]
    monkeypatch.setattr(pg.server, "_texto_do_modelo", lambda m, p, k: pg.pedidos.append(p) or pg.respostas.pop(0))
    monkeypatch.setattr(pg.server, "_chave_do_usuario", lambda data=None: "k")
    pg.goto(pg.jogo, wait_until="networkidle")
    return pg


def _dentro(pg, seletor):
    c = pg.locator(seletor).bounding_box()
    tela = pg.viewport_size
    return c["x"] >= 0 and c["y"] >= 0 and c["x"] + c["width"] <= tela["width"] + 1 and c["y"] + c["height"] <= tela["height"] + 1


def test_nasce_fechado_e_escolher_so_preenche(ideias):
    pg = ideias
    assert pg.locator("#sug-abrir").is_visible() and not pg.locator("#sug-painel").is_visible() and not pg.pedidos
    antes = pg.locator("#chat-input").bounding_box()
    b = pg.locator("#sug-abrir").bounding_box()
    assert b["y"] + b["height"] <= antes["y"], "em cima do campo"
    pg.locator("#sug-abrir").click()
    pg.wait_for_selector(".sug-item")
    assert pg.locator(".sug-item").all_inner_texts() == QUATRO and _dentro(pg, "#sug-painel")
    assert pg.evaluate("() => { const p = document.getElementById('sug-painel'); return p.scrollHeight <= p.clientHeight + 1; }"), "cabe sem rolar"
    faixa = pg.locator("#mobile-header")
    if faixa.is_visible():
        assert pg.locator("#sug-painel").bounding_box()["y"] >= faixa.bounding_box()["y"] + faixa.bounding_box()["height"]
    assert pg.locator("#chat-input").bounding_box() == antes, "abrir não empurra a tela"
    pg.locator(".sug-item").nth(1).click()
    assert pg.input_value("#chat-input") == QUATRO[1] and not pg.locator("#sug-painel").is_visible()
    assert pg.mestre.ouvidas == [], "quem envia é o jogador"

    # Outra sugestão toma o lugar da primeira; o que o jogador escreveu fica.
    pg.locator("#sug-abrir").click()
    pg.locator(".sug-item").nth(3).click()
    assert pg.input_value("#chat-input") == QUATRO[3] and len(pg.pedidos) == 1
    pg.fill("#chat-input", "Boran, comigo!")
    pg.locator("#sug-abrir").click()
    pg.locator(".sug-item").nth(2).click()
    assert pg.input_value("#chat-input") == f"Boran, comigo! {QUATRO[2]}"

    # Enviada, a cena muda, e a lista velha não serve mais.
    pg.mestre.solto.set()
    pg.locator("#send-btn").click()
    pg.wait_for_function("() => document.getElementById('chat-history').innerText.includes('Oto abaixa a lamparina') && !document.getElementById('sug-abrir').disabled")
    assert QUATRO[2] in pg.mestre.ouvidas[0]
    pg.respostas.append(json.dumps({"sugestoes": ["Pego a lamparina do chão.", "Agradeço a Oto."]}))
    pg.locator("#sug-abrir").click()
    pg.wait_for_selector(".sug-item")
    assert pg.locator(".sug-item").first.inner_text() == "Pego a lamparina do chão."


def test_outras_ideias_erro_e_fechar(ideias):
    pg = ideias
    pg.locator("#sug-abrir").click()
    pg.wait_for_selector(".sug-item")
    pg.respostas.append("nada")
    pg.get_by_role("button", name="Outras ideias").click()
    pg.wait_for_selector("#sug-painel [role=alert]")
    assert "sugestões" in pg.locator("#sug-painel [role=alert]").inner_text() and pg.locator(".sug-item").count() == 4
    pg.keyboard.press("Escape")
    assert not pg.locator("#sug-painel").is_visible()
    pg.locator("#sug-abrir").click()
    # O voltar do aparelho fecha a lista, e não o jogo.
    pg.wait_for_function("() => history.state && history.state.camada === 1")
    pg.go_back()
    pg.wait_for_selector("#sug-painel", state="hidden")
    assert "game.html" in pg.url
    pg.locator("#sug-abrir").click()
    pg.locator("#chat-history").click(position={"x": 20, "y": 8})
    assert not pg.locator("#sug-painel").is_visible()


def test_dado_pedido_e_sessao_ocupada(ideias):
    pg = ideias
    from rpg import memory
    memory.campaign["conversation_history"][-1]["text"] = "Role um teste de Percepção com o d20."
    pg.locator("#sug-abrir").click()
    pg.wait_for_selector("#sug-painel .sug-nota >> text=esperando um dado")
    assert not pg.pedidos
    pg.locator(".sug-fechar").click()
    pg.fill("#chat-input", "Olho em volta.")
    pg.locator("#send-btn").click()
    pg.wait_for_selector(".peoes-pensando")
    assert pg.locator("#sug-abrir").is_disabled()
