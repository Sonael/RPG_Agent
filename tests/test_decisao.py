"""
test_decisao.py

O Gemini Decision como juiz do verificador de condições narradas.

Num teste com 43 textos marcados à mão (17/12/2026), os padrões de texto
acertaram 23: nenhuma paráfrase ("ela já não enxerga nada") e cobrança em
negação, sonho e lenda ("Alden não foi enfeitiçado"). O gemini-decision-2
acertou os 43. Aqui não se chama o Google: o pedido é conferido por fora e a
resposta é inventada. O que se testa é o contrato:
  • o pedido vai no formato que o Decision aceita (IDs sem acento);
  • qualquer falha devolve None, e o verificador volta aos padrões de texto;
  • quando ele responde, é ele quem decide SE houve condição; a ficha
    continua decidindo se está faltando.
"""
import io
import json
import re
import urllib.error

import pytest

from rpg import decisao, memory

from conftest import criar_ficha


# ── o módulo ─────────────────────────────────────────────────────────────

class _Resposta(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


@pytest.fixture
def decision_ligado(monkeypatch):
    monkeypatch.delenv("DECISION_DESLIGADO", raising=False)


def _responder(monkeypatch, probs=None, erro=None):
    pedidos = []

    def urlopen(req, timeout=None):
        pedidos.append({"url": req.full_url, "headers": dict(req.header_items()),
                        "corpo": json.loads(req.data), "timeout": timeout})
        if erro:
            raise erro
        respostas = {decisao._id(n): {"type": "noul", "noul": p, "confidence": max(p, 1 - p)}
                     for n, p in (probs or {}).items()}
        return _Resposta(json.dumps({"answers": respostas}).encode())

    monkeypatch.setattr(decisao.urllib.request, "urlopen", urlopen)
    return pedidos


def test_o_pedido_vai_no_formato_do_decision(monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch, {"Cego": 0.98})
    decisao.probabilidades("Lyra já não enxerga nada.", "chave-x")

    p = pedidos[0]
    assert p["url"] == "https://generativelanguage.googleapis.com/v1beta/decisions"
    assert p["headers"].get("X-goog-api-key") == "chave-x"
    assert p["corpo"]["model"] == "gemini-decision-2"
    assert p["corpo"]["input"] == "Lyra já não enxerga nada."
    assert p["timeout"] == decisao.PRAZO
    perguntas = p["corpo"]["questions"]
    assert len(perguntas) == 14
    # O primeiro pedido de verdade voltou 400 por "Enfeitiçado" e "Invisível".
    assert all(re.fullmatch(r"[A-Za-z0-9_-]{1,64}", k) for k in perguntas)
    assert all(q["type"] == "noul" for q in perguntas.values())


def test_a_resposta_volta_com_os_nomes_do_jogo(monkeypatch, decision_ligado):
    _responder(monkeypatch, {"Enfeitiçado": 0.97, "Invisível": 0.1})
    probs = decisao.probabilidades("texto", "chave-x")
    assert probs == {"Enfeitiçado": 0.97, "Invisível": 0.1}


@pytest.mark.parametrize("erro", [
    urllib.error.HTTPError("u", 503, "UNAVAILABLE", {}, io.BytesIO(b"{}")),
    urllib.error.HTTPError("u", 429, "RESOURCE_EXHAUSTED", {}, io.BytesIO(b"{}")),
    TimeoutError("demorou"),
    urllib.error.URLError("sem rede"),
])
def test_falha_do_decision_devolve_none(monkeypatch, decision_ligado, erro):
    _responder(monkeypatch, erro=erro)
    assert decisao.probabilidades("texto", "chave-x") is None
    assert decisao.julgar("texto", "chave-x")[0] is None


def test_sem_chave_ou_desligado_nem_chama(monkeypatch):
    pedidos = _responder(monkeypatch, {"Cego": 0.9})
    monkeypatch.delenv("DECISION_DESLIGADO", raising=False)
    assert decisao.probabilidades("texto", "") is None
    monkeypatch.setenv("DECISION_DESLIGADO", "1")
    assert decisao.probabilidades("texto", "chave-x") is None
    assert pedidos == []


def test_incapacitado_so_conta_sozinho():
    # Vem embutido em Paralisado, Inconsciente etc.: no teste de 17/12 o
    # Decision o marcava junto quase sempre.
    assert decisao.narradas({"Paralisado": 0.91, "Incapacitado": 0.96, "Cego": 0.1}) == ["Paralisado"]
    assert decisao.narradas({"Incapacitado": 0.51, "Inconsciente": 0.1}) == ["Incapacitado"]
    assert decisao.narradas({"Cego": 0.3}) == []
    # O corte é 0,5: com 0,7 o teste perdia "o mago some" (0,55).
    assert decisao.narradas({"Invisível": 0.55}) == ["Invisível"]


@pytest.mark.parametrize("probs, sai", [
    # As respostas de verdade do Decision em 17/12/2026, com as definições novas.
    ({"Paralisado": 0.93, "Atordoado": 0.77, "Contido": 0.77, "Agarrado": 0.04}, ["Paralisado"]),
    ({"Paralisado": 0.97, "Atordoado": 0.8, "Amedrontado": 0.6, "Contido": 0.51}, ["Paralisado", "Amedrontado"]),
    ({"Paralisado": 0.99, "Envenenado": 0.97, "Atordoado": 0.7, "Contido": 0.68}, ["Paralisado", "Envenenado"]),
    # O Sono da Lyra.
    ({"Inconsciente": 0.99, "Incapacitado": 0.99, "Paralisado": 0.6, "Atordoado": 0.3}, ["Inconsciente"]),
    ({"Petrificado": 0.99, "Paralisado": 0.97, "Contido": 0.97, "Incapacitado": 0.99}, ["Petrificado"]),
    ({"Atordoado": 0.99, "Incapacitado": 0.97}, ["Atordoado"]),
    # Sem a condição forte, as outras ficam: preso por correntes é Contido.
    ({"Contido": 0.99, "Paralisado": 0.01, "Agarrado": 0.01}, ["Contido"]),
    # A serpente que se enrola agarra e contém, como no D&D.
    ({"Agarrado": 0.92, "Contido": 0.87}, ["Agarrado", "Contido"]),
    # Cego e Surdo não vêm embutidos em nada.
    ({"Surdo": 0.92, "Atordoado": 0.88, "Incapacitado": 0.33}, ["Surdo", "Atordoado"]),
])
def test_condicoes_de_carona_saem(probs, sai):
    assert decisao.narradas(probs) == sai


def test_paralisado_aplicado_nao_cobra_as_de_carona(mesa, monkeypatch):
    # Antes, com o Paralisado na ficha, o verificador ainda cobrava Atordoado
    # e Contido, que o Decision marcava de carona.
    import server
    monkeypatch.setattr(server.decisao, "probabilidades",
                        lambda *a, **k: {"Paralisado": 0.93, "Atordoado": 0.77, "Contido": 0.77})
    mesa["characters"][memory.char_key("Lyra")]["sheet"]["condicoes"] = [{"nome": "Paralisado"}]
    assert _condicoes("Com um gesto, Lyra ficou paralisada no meio do passo.", {"apply_condition"}) == []


# ── o verificador com o Decision ─────────────────────────────────────────

@pytest.fixture
def mesa(campanha, povoar):
    memory.campaign["dnd_mode"] = True
    povoar(criar_ficha("Lyra", grupo=True, classe="mago"),
           criar_ficha("Alden", grupo=True),
           criar_ficha("Snaga"))
    return memory.campaign


def _decision_diz(monkeypatch, condicoes):
    import server
    chamadas = []

    def julgar(texto, chave, prazo=decisao.PRAZO):
        chamadas.append((texto, chave))
        return condicoes, 0.5

    monkeypatch.setattr(server.decisao, "julgar", julgar)
    return chamadas


def _condicoes(texto, ferramentas=(), chave="chave-x"):
    import server
    return [v for v in server._verify_agent_response(
        texto, set(ferramentas), combat_was_active=False, dead_before=set(),
        chave_google=chave) if "condição" in v.lower()]


def test_parafrase_que_os_padroes_perdem_e_cobrada(mesa, monkeypatch):
    texto = "O sopro do dragão queima os olhos de Lyra, e ela já não enxerga nada."
    _decision_diz(monkeypatch, None)
    assert _condicoes(texto) == []                 # os padrões de texto não pegam
    _decision_diz(monkeypatch, ["Cego"])
    v = _condicoes(texto)
    assert len(v) == 1 and "Cego" in v[0] and "Lyra" in v[0]


def test_negacao_que_os_padroes_cobram_passa(mesa, monkeypatch):
    texto = "O feitiço falha: Alden não foi enfeitiçado e ri da tentativa do bruxo."
    _decision_diz(monkeypatch, None)
    assert _condicoes(texto)                       # os padrões de texto cobram
    _decision_diz(monkeypatch, [])
    assert _condicoes(texto) == []


def test_com_a_condicao_na_ficha_nao_cobra(mesa, monkeypatch):
    mesa["characters"][memory.char_key("Lyra")]["sheet"]["condicoes"] = [{"nome": "Cego"}]
    _decision_diz(monkeypatch, ["Cego"])
    assert _condicoes("Lyra já não enxerga nada.") == []


def test_alvo_sem_nome_da_ficha_vale_o_apply_condition(mesa, monkeypatch):
    # A ficha do goblin se chama Snaga, e a narração diz "o goblin". O
    # Decision não diz quem ficou paralisado: basta que o Mestre tenha chamado
    # apply_condition e alguém da campanha tenha a condição.
    snaga = mesa["characters"][memory.char_key("Snaga")]["sheet"]
    snaga["condicoes"] = [{"nome": "Paralisado"}]
    _decision_diz(monkeypatch, ["Paralisado"])
    texto = "Lyra ergue a mão, e o goblin trava no meio do salto."
    assert _condicoes(texto, {"apply_condition"}) == []
    # Sem o apply neste turno, a condição de outro turno não serve: cobra da Lyra.
    v = _condicoes(texto)
    assert len(v) == 1 and "Paralisado" in v[0] and "Lyra" in v[0]
    # Aplicou, mas não pegou em ninguém.
    snaga["condicoes"] = []
    assert _condicoes(texto, {"apply_condition"})


def test_ninguem_citado_cobra_sem_nome(mesa, monkeypatch):
    _decision_diz(monkeypatch, ["Envenenado"])
    v = _condicoes("O veneno da seta começa a queimar nas veias do mercenário.")
    assert len(v) == 1 and "apply_condition" in v[0]


def test_sono_do_descanso_nao_conta(mesa, monkeypatch):
    _decision_diz(monkeypatch, ["Inconsciente"])
    assert _condicoes("Alden e Lyra adormecem no Javali Trôpego.", {"long_rest"}) == []


def test_sem_chave_nao_chama_o_decision(mesa, monkeypatch):
    chamadas = _decision_diz(monkeypatch, ["Cego"])
    assert _condicoes("Lyra já não enxerga nada.", chave="") == []
    assert chamadas == []


def test_fora_do_dnd_nao_chama_o_decision(mesa, monkeypatch):
    mesa["dnd_mode"] = False
    chamadas = _decision_diz(monkeypatch, ["Cego"])
    assert _condicoes("Lyra já não enxerga nada.") == []
    assert chamadas == []


def test_a_sessao_guarda_a_chave_e_o_chat_a_passa():
    # O verificador roda dentro do chat, que só tem a sessão: a chave do
    # Google precisa estar nela. Conferido no código, que montar uma sessão
    # inteira aqui exigiria o ADK e o Supabase.
    from pathlib import Path
    fonte = Path(__file__).resolve().parent.parent.joinpath("server.py").read_text(encoding="utf-8")
    assert '"chave_google":    google_key or ""' in fonte
    assert 'chave_google=sess.get("chave_google", "")' in fonte


# ── quem ficou com a condição ────────────────────────────────────────────

def test_quem_pergunta_por_condicao_e_personagem(monkeypatch, decision_ligado):
    pedidos = []

    def urlopen(req, timeout=None):
        corpo = json.loads(req.data)
        pedidos.append(corpo)
        # Lyra (índice 0) envenenada e paralisada; Alden (1) só envenenado.
        sim = {"Envenenado__0", "Envenenado__1", "Paralisado__0"}
        return _Resposta(json.dumps({"answers": {
            k: {"type": "noul", "noul": 0.97 if k in sim else 0.02} for k in corpo["questions"]}}).encode())

    monkeypatch.setattr(decisao.urllib.request, "urlopen", urlopen)
    alvos = decisao.quem("texto", "chave-x", ["Envenenado", "Paralisado"], ["Lyra", "Alden", "Lyra"])
    assert alvos == {"Envenenado": ["Lyra", "Alden"], "Paralisado": ["Lyra"]}
    perguntas = pedidos[0]["questions"]
    assert len(perguntas) == 4                         # nome repetido conta uma vez
    assert all(re.fullmatch(r"[A-Za-z0-9_-]{1,64}", k) for k in perguntas)
    assert "Alden" in perguntas["Paralisado__1"]["instructions"]


def test_quem_sem_citados_nem_chama(monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch, {})
    assert decisao.quem("texto", "chave-x", ["Cego"], []) == {"Cego": []}
    assert decisao.quem("texto", "chave-x", [], ["Lyra"]) == {}
    assert pedidos == []


def test_quem_que_falha_devolve_none(monkeypatch, decision_ligado):
    _responder(monkeypatch, erro=TimeoutError("demorou"))
    assert decisao.quem("texto", "chave-x", ["Cego"], ["Lyra"]) is None


def _quem_diz(monkeypatch, alvos):
    import server
    chamadas = []

    def quem(texto, chave, condicoes, nomes, prazo=decisao.PRAZO):
        chamadas.append((condicoes, nomes))
        return alvos

    monkeypatch.setattr(server.decisao, "quem", quem)
    return chamadas


TEXTO_DOIS = "Com um gesto do vampiro, Lyra fica paralisada, enquanto Alden corre para protegê-la."


def test_condicao_no_personagem_errado_e_cobrada(mesa, monkeypatch):
    # Antes, o Paralisado no Alden passava: ele também é citado.
    mesa["characters"][memory.char_key("Alden")]["sheet"]["condicoes"] = [{"nome": "Paralisado"}]
    _decision_diz(monkeypatch, ["Paralisado"])
    chamadas = _quem_diz(monkeypatch, {"Paralisado": ["Lyra"]})
    v = _condicoes(TEXTO_DOIS, {"apply_condition"})
    assert len(v) == 1 and "(Lyra)" in v[0]
    assert chamadas == [(["Paralisado"], ["Lyra", "Alden"])]


def test_condicao_no_personagem_certo_passa(mesa, monkeypatch):
    mesa["characters"][memory.char_key("Lyra")]["sheet"]["condicoes"] = [{"nome": "Paralisado"}]
    _decision_diz(monkeypatch, ["Paralisado"])
    _quem_diz(monkeypatch, {"Paralisado": ["Lyra"]})
    assert _condicoes(TEXTO_DOIS, {"apply_condition"}) == []


def test_dois_alvos_cobram_so_quem_falta(mesa, monkeypatch):
    mesa["characters"][memory.char_key("Lyra")]["sheet"]["condicoes"] = [{"nome": "Envenenado"}]
    _decision_diz(monkeypatch, ["Envenenado"])
    _quem_diz(monkeypatch, {"Envenenado": ["Alden", "Lyra"]})
    v = _condicoes("Os dardos acertam e Alden e Lyra foram envenenados.", {"apply_condition"})
    assert len(v) == 1 and "(Alden)" in v[0]
    mesa["characters"][memory.char_key("Lyra")]["sheet"]["condicoes"] = []
    v = _condicoes("Os dardos acertam e Alden e Lyra foram envenenados.")
    assert len(v) == 1 and "(Alden e Lyra)" in v[0]


def test_nenhum_dos_citados_vale_o_apply_condition(mesa, monkeypatch):
    texto = "Lyra ergue a mão, e o goblin trava no meio do salto."
    _decision_diz(monkeypatch, ["Paralisado"])
    _quem_diz(monkeypatch, {"Paralisado": []})
    # O Mestre aplicou no Snaga, que o texto chama de "o goblin".
    mesa["characters"][memory.char_key("Snaga")]["sheet"]["condicoes"] = [{"nome": "Paralisado"}]
    assert _condicoes(texto, {"apply_condition"}) == []
    # Sem aplicar em ninguém: a cobrança sem nome, não a da Lyra.
    mesa["characters"][memory.char_key("Snaga")]["sheet"]["condicoes"] = []
    v = _condicoes(texto)
    assert len(v) == 1 and "Lyra" not in v[0] and "apply_condition" in v[0]


def test_quem_que_falha_volta_a_aceitar_qualquer_citado(mesa, monkeypatch):
    mesa["characters"][memory.char_key("Alden")]["sheet"]["condicoes"] = [{"nome": "Paralisado"}]
    _decision_diz(monkeypatch, ["Paralisado"])
    _quem_diz(monkeypatch, None)
    assert _condicoes(TEXTO_DOIS, {"apply_condition"}) == []


def test_sem_condicao_nao_pergunta_quem(mesa, monkeypatch):
    _decision_diz(monkeypatch, [])
    chamadas = _quem_diz(monkeypatch, {})
    assert _condicoes(TEXTO_DOIS) == []
    assert chamadas == []


def test_descanso_nao_pergunta_quem_dormiu(mesa, monkeypatch):
    _decision_diz(monkeypatch, ["Inconsciente"])
    chamadas = _quem_diz(monkeypatch, {})
    assert _condicoes("Alden e Lyra adormecem no Javali Trôpego.", {"long_rest"}) == []
    assert chamadas == []
