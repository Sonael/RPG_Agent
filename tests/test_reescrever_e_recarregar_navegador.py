"""
test_reescrever_e_recarregar_navegador.py

Três coisas da conversa que uma partida de verdade pediu:

  • reescrever a última fala do Mestre sem rolar nada de novo;
  • recarregar a página no meio da história, e até no meio de uma resposta, sem
    o jogo começar outra vez;
  • a tela de combate não abrir antes de o Mestre terminar de montar a luta.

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


def _chat(pg):
    return pg.locator("#chat-history").inner_text()


def test_recarregar_no_meio_da_historia_nao_recomeca(jogo):
    pg = jogo
    pg.goto(pg.jogo, wait_until="networkidle")
    assert "Oto" in _chat(pg) and "Abro a porta." in _chat(pg)
    assert pg.mestre.ouvidas == [], "nenhuma abertura foi mandada"
    assert pg.locator("#chat-input").is_enabled()


def test_recarregar_no_meio_da_resposta_espera_por_ela(jogo):
    pg = jogo
    pg.goto(pg.jogo, wait_until="networkidle")
    pg.fill("#chat-input", "Quem é você?")
    pg.locator("#send-btn").click()
    pg.wait_for_selector(".peoes-pensando")
    for _ in range(100):
        if pg.mestre.ouvidas:
            break
        pg.wait_for_timeout(50)
    pg.goto(pg.jogo, wait_until="domcontentloaded")
    pg.wait_for_selector(".peoes-pensando")
    assert pg.locator("#chat-input").is_disabled()
    pg.mestre.solto.set()
    pg.wait_for_function("() => document.getElementById('chat-history').innerText.includes('Oto abaixa a lamparina')", timeout=10000)
    assert _chat(pg).count("Quem é você?") == 1 and not pg.locator(".peoes-pensando").count()
    assert len(pg.mestre.ouvidas) == 1 and pg.locator("#chat-input").is_enabled()


def test_o_servidor_reiniciou_e_a_partida_abre_de_novo(jogo):
    pg = jogo
    pg.server._sessions.pop(pg.cap.USER_ID)
    falas = []
    pg.route("**/api/session/start", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({
        "ok": True, "campaign": pg.nome, "model_label": "x", "model_id": "gemini-3-flash", "has_history": True, "opening": "Estamos retomando.",
        "conversation_history": [{"role": "assistant", "text": CENA}]})))
    pg.route("**/api/chat", lambda r: (falas.append(r.request.post_data_json["message"]),
                                       r.fulfill(status=200, content_type="text/event-stream", body='data: {"type": "done"}\n\n')))
    pg.goto(pg.jogo, wait_until="networkidle")
    assert falas == ["Estamos retomando."] and "Oto" in _chat(pg)


def test_reescrever_e_voltar(jogo, monkeypatch):
    pg = jogo
    pedidos = []
    monkeypatch.setattr(pg.server, "_texto_do_modelo", lambda m, p, k: pedidos.append(p) or "Do outro lado da porta, **Oto**.")
    monkeypatch.setattr(pg.server, "_chave_do_usuario", lambda data=None: "k")
    pg.goto(pg.jogo, wait_until="networkidle")
    pg.locator("#fala-refazer").click()
    assert "Muda só o jeito de contar" in pg.locator(".fala-acoes").inner_text()
    pg.get_by_role("button", name="Mais curto").click()
    pg.fill("#fala-pedido", "com suspense")
    assert pg.evaluate("() => { const c = document.getElementById('chat-history'); return c.scrollWidth - c.clientWidth; }") <= 1
    pg.locator("#fala-pedir").click()
    pg.wait_for_selector("#fala-voltar")
    assert "Do outro lado da porta" in _chat(pg) and "range" not in _chat(pg)
    assert "mais curto; com suspense" in pedidos[0] and pg.mestre.ouvidas == []
    pg.locator("#fala-voltar").click()
    pg.wait_for_function("() => document.getElementById('chat-history').innerText.includes('porta range')")
    assert not pg.locator("#fala-voltar").count() and len(pedidos) == 1

    # A fala seguinte leva o botão com ela.
    pg.mestre.solto.set()
    pg.fill("#chat-input", "Entro.")
    pg.locator("#send-btn").click()
    pg.wait_for_function("() => [...document.querySelectorAll('.msg-row.master')].pop()?.querySelector('#fala-refazer')")
    assert pg.locator("#fala-refazer").count() == 1


def test_reescrever_que_falha_diz_por_que(jogo, monkeypatch):
    pg = jogo
    def cair(*a, **k):
        raise RuntimeError("503 UNAVAILABLE")
    monkeypatch.setattr(pg.server, "_texto_do_modelo", cair)
    monkeypatch.setattr(pg.server, "_chave_do_usuario", lambda data=None: "k")
    pg.goto(pg.jogo, wait_until="networkidle")
    pg.locator("#fala-refazer").click()
    pg.locator("#fala-pedir").click()
    pg.wait_for_selector(".fala-recado")
    assert "sobrecarregado" in pg.locator(".fala-recado").inner_text() and "porta range" in _chat(pg)
    assert pg.locator("#fala-refazer").is_visible() and pg.locator("#chat-input").is_enabled()


def test_a_luta_so_abre_quando_o_mestre_termina(jogo):
    pg = jogo
    from rpg import memory, tools_dnd as td
    pg.goto(pg.jogo, wait_until="networkidle")
    memory.bind(pg.cap.USER_ID, pg.nome)
    heroi = next(p["name"] for p in memory.campaign["party"] if memory.campaign["characters"].get(memory.char_key(p["name"]), {}).get("sheet"))
    td.roll_initiative(f"{heroi}, Lobo Cinzento")
    pg.sess.update(em_turno=time.time(), montando=True)
    pg.evaluate("() => refreshMemory()")
    pg.wait_for_timeout(1200)
    assert not pg.evaluate("() => document.body.classList.contains('combat-on')")
    antes = len(memory.campaign["combat_state"]["log"])
    pg.sess.update(em_turno=0, montando=False)
    pg.evaluate("() => refreshMemory()")
    pg.wait_for_function("() => document.body.classList.contains('combat-on')", timeout=5000)
    assert antes == 1, "nenhum golpe antes da hora"
