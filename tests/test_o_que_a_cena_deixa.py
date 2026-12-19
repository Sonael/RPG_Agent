"""
test_o_que_a_cena_deixa.py

Quatro perguntas ao Gemini Decision sobre o que o turno deixa na campanha:
item ou dinheiro que mudou de mão, lugar registrado errado, quem está na cena
e acontecimento repetido.

Nas campanhas reais, o broche e os frascos que o grupo ganhou nunca chegaram à
mochila; o grupo foi registrado em Oakhaven porque o jogador pediu o nome da
aldeia no mapa; Torbin e Faelar constavam diante do mural da guilda porque o
menu de opções falava deles; e o mural foi examinado três vezes na linha do
tempo. As medições estão em rpg/decisao.py, junto de cada pergunta.

Aqui não se chama o Google: a resposta é inventada, e o que se testa é quando
se pergunta, o que se cobra e o que muda na campanha.
"""
import io
import json

import pytest

from conftest import criar_ficha
from rpg import decisao, epilogo, memory, tools


class _Resposta(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _responder(monkeypatch, probs=None, erro=None):
    """Responde pela pergunta, e não pela posição: `probs` é {trecho da
    instrução ou id: probabilidade}; o resto, 0,02."""
    pedidos = []

    def urlopen(req, timeout=None):
        corpo = json.loads(req.data)
        pedidos.append(corpo)
        if erro:
            raise erro

        def nota(k, v):
            for trecho, p in (probs or {}).items():
                if trecho == k or (len(trecho) > 8 and trecho in v["instructions"]):
                    return p
            return 0.02
        return _Resposta(json.dumps({"answers": {
            k: {"type": "noul", "noul": nota(k, v), "confidence": 0.9}
            for k, v in corpo["questions"].items()}}).encode())

    monkeypatch.setattr(decisao.urllib.request, "urlopen", urlopen)
    return pedidos


def _perguntas(pedidos):
    return {k: v["instructions"] for p in pedidos for k, v in p["questions"].items()}


@pytest.fixture
def decision_ligado(monkeypatch):
    monkeypatch.delenv("DECISION_DESLIGADO", raising=False)


@pytest.fixture
def mesa(campanha):
    criar_ficha("Sonael", grupo=True)
    memory.campaign["dnd_mode"] = True
    for nome in ("Salão da Guilda", "Floresta Sussurrante", "Oakhaven"):
        tools.save_location(nome, "um lugar da história")
    memory.campaign["current_location"] = "Salão da Guilda"
    return memory.campaign


def _verificar(texto, ferramentas=(), chave="chave-x", jogador="aceito", luta=False, juizo=None,
               lugar_antes="Salão da Guilda"):
    import server
    return server._verify_agent_response(
        texto, set(ferramentas), combat_was_active=luta, dead_before=set(), chave_google=chave,
        mensagem_jogador=jogador, juizo=juizo, lugar_antes=lugar_antes)


BROCHE = "Barnaby prende na capa de Sonael um broche de prata, o prêmio do festival."


# ── item ou dinheiro que mudou de mão ────────────────────────────────────

def test_item_ganho_sem_ferramenta_e_cobrado(mesa, monkeypatch, decision_ligado):
    _responder(monkeypatch, {"troca": 0.9})
    v = [x for x in _verificar(BROCHE) if "mudando de mão" in x]
    assert len(v) == 1
    for f in ("add_item(", "modify_currency(", "give_item(", "remove_item(", "siga sem chamar"):
        assert f in v[0]


def test_item_so_prometido_passa(mesa, monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch, {"troca": 0.12})
    assert not [x for x in _verificar("O prêmio é um broche, anuncia Barnaby.") if "mudando de mão" in x]
    assert "troca" in _perguntas(pedidos)


@pytest.mark.parametrize("como", [
    {"ferramentas": {"add_item"}}, {"ferramentas": {"modify_currency"}},
    {"ferramentas": {"offer_loot"}}, {"luta": True},
    {"jogador": "[SAQUE RESOLVIDO NA TELA]\nSonael ficou com o broche."},
    {"jogador": "[COMPRAS RESOLVIDAS NA TELA]\nSonael comprou corda."},
    {"jogador": "[MISSÕES ATUALIZADAS NA TELA]"}, {"chave": ""},
])
def test_quando_nao_se_pergunta_do_item(mesa, monkeypatch, decision_ligado, como):
    pedidos = _responder(monkeypatch, {"troca": 0.99})
    assert not [x for x in _verificar(BROCHE, **como) if "mudando de mão" in x]
    assert "troca" not in _perguntas(pedidos)


def test_campanha_sem_fichas_nao_tem_mochila(campanha, monkeypatch, decision_ligado):
    memory.campaign["dnd_mode"] = False
    pedidos = _responder(monkeypatch, {"troca": 0.99})
    _verificar(BROCHE)
    assert "troca" not in _perguntas(pedidos)


# ── o lugar registrado ───────────────────────────────────────────────────

CENA = "Sonael aponta a aldeia no mapa. A névoa fecha a trilha entre as árvores."


def _de_lugar(v):
    return [x for x in v if "update_world_state(" in x]


def test_o_lugar_registrado_no_mapa_nao_leva_o_grupo(mesa, monkeypatch, decision_ligado):
    # O caso de Oakhaven: o registro mudou, e a história não saiu da floresta.
    mesa["current_location"] = "Oakhaven"
    pedidos = _responder(monkeypatch)
    v = _de_lugar(_verificar(CENA, {"update_world_state"}, lugar_antes="Floresta Sussurrante"))
    assert len(v) == 1 and "current_location='Floresta Sussurrante'" in v[0]
    assert "Oakhaven" in v[0] and "siga sem chamar" in v[0]
    perguntas = _perguntas(pedidos)
    assert '"Oakhaven"' in perguntas["fora_agora"]
    assert '"Floresta Sussurrante"' in perguntas["fora_antes"]


@pytest.mark.parametrize("probs", [{"fora_antes": 0.9}, {"lugar": 0.9}])
def test_mudanca_que_a_narracao_mostra_passa(mesa, monkeypatch, decision_ligado, probs):
    mesa["current_location"] = "Oakhaven"
    _responder(monkeypatch, probs)
    assert _de_lugar(_verificar(CENA, {"update_world_state"}, lugar_antes="Floresta Sussurrante")) == []


def test_narracao_em_outro_lugar_que_o_registrado(mesa, monkeypatch, decision_ligado):
    _responder(monkeypatch, {"fora_agora": 0.9})
    v = _de_lugar(_verificar(CENA))
    assert len(v) == 1 and "'Salão da Guilda'" in v[0] and "outro lugar" in v[0]


def test_uma_cobranca_de_lugar_so(mesa, monkeypatch, decision_ligado):
    # A troca sem registro e o lugar errado são o mesmo erro visto de dois lados.
    _responder(monkeypatch, {"fora_agora": 0.9, "lugar": 0.9})
    assert len(_de_lugar(_verificar(CENA))) == 1


def test_lugar_errado_depois_de_mudar_pede_o_certo(mesa, monkeypatch, decision_ligado):
    mesa["current_location"] = "Oakhaven"
    _responder(monkeypatch, {"fora_agora": 0.9, "fora_antes": 0.9})
    v = _de_lugar(_verificar(CENA, lugar_antes="Floresta Sussurrante"))
    assert len(v) == 1 and "nome do lugar onde o grupo está" in v[0]


def test_um_dentro_do_outro_nao_conta_como_saida(mesa, monkeypatch, decision_ligado):
    # Da floresta para o corredor dela: a narração não teria como mostrar o
    # grupo "fora" da floresta.
    tools.save_location("Corredor dos Sussurros", "uma garganta", dentro_de="Floresta Sussurrante")
    mesa["current_location"] = "Corredor dos Sussurros"
    pedidos = _responder(monkeypatch)
    assert _de_lugar(_verificar(CENA, lugar_antes="Floresta Sussurrante")) == []
    perguntas = _perguntas(pedidos)
    assert "fora_antes" not in perguntas
    assert '"Corredor dos Sussurros" (que fica em Floresta Sussurrante)' in perguntas["fora_agora"]


def test_decision_mudo_nao_cobra_nada(mesa, monkeypatch, decision_ligado):
    mesa["current_location"] = "Oakhaven"
    _responder(monkeypatch, erro=TimeoutError("lento"))
    v = _verificar(BROCHE, lugar_antes="Floresta Sussurrante")
    assert not _de_lugar(v) and not [x for x in v if "mudando de mão" in x]


# ── quem está na cena ────────────────────────────────────────────────────

MURAL = ("Barnaby aponta o mural. Vocês podem levar a encomenda à forja de Torbin ou perguntar "
         "por Faelar na botica.")


@pytest.fixture
def mural(mesa):
    for nome in ("Barnaby", "Torbin", "Faelar"):
        tools.save_character(nome, "gente de Valenport")
    return mesa


def _fechar(texto, cena="O grupo examina o mural de missões."):
    return epilogo.processar(f"{texto}\n\n[[registro]]\ncena: {cena}\n[[/registro]]")


def test_o_verificador_pergunta_dos_de_fora_do_grupo(mural, monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch, {"Barnaby está PRESENTE": 0.97})
    juizo = {}
    _verificar("Sonael lê. " + MURAL, juizo=juizo)
    assert juizo["presentes"] == {"Barnaby": True, "Torbin": False, "Faelar": False}
    assert not any("Sonael está PRESENTE" in i for i in _perguntas(pedidos).values())


@pytest.mark.parametrize("como", [
    {"jogador": "[COMBATE RESOLVIDO NA TELA TÁTICA]\nlog"}, {"chave": ""}])
def test_na_luta_nao_se_pergunta_quem_esta(mural, monkeypatch, decision_ligado, como):
    pedidos = _responder(monkeypatch)
    _verificar(MURAL, **como)
    assert not any(k.startswith("presente") for k in _perguntas(pedidos))


def test_so_citado_sai_do_acontecimento(mural):
    import server
    texto, registro = _fechar(MURAL)
    assert "Torbin" in mural["events"][-1]["characters_involved"]
    server._registrar_presentes(registro, texto, {"Barnaby": True, "Torbin": False, "Faelar": False},
                                set(), "Salão da Guilda")
    assert mural["events"][-1]["characters_involved"] == "Barnaby"


def test_quem_morre_no_turno_fica_no_acontecimento(mural):
    import server
    tools.save_character("Nyx", "a batedora", status="morto")
    texto, registro = _fechar("Nyx cai sem um som na lama.", "Nyx morre na emboscada.")
    server._registrar_presentes(registro, texto, {"Nyx": False}, set(), "Salão da Guilda")
    assert "Nyx" in mural["events"][-1]["characters_involved"]
    # Quem já estava morto antes do turno e só é lembrado sai.
    server._registrar_presentes(registro, texto, {"Nyx": False}, {"nyx"}, "Salão da Guilda")
    assert "Nyx" not in mural["events"][-1]["characters_involved"]


def _local(nome):
    return memory.campaign["characters"][memory.char_key(nome)].get("local") or ""


def test_quem_esta_com_o_grupo_ganha_o_paradeiro(mural):
    import server
    server._registrar_presentes({}, MURAL, {"Barnaby": True, "Torbin": False}, set(), "Salão da Guilda")
    assert _local("Barnaby") == "Salão da Guilda" and _local("Torbin") == ""


def test_no_turno_da_viagem_ninguem_muda_de_paradeiro(mural):
    import server
    mural["current_location"] = "Floresta Sussurrante"
    server._registrar_presentes({}, "Barnaby acena do portão.", {"Barnaby": True}, set(), "Salão da Guilda")
    assert _local("Barnaby") == ""


def test_dono_de_loja_continua_no_balcao(mural):
    import server
    mural["lojas"] = {"forja": {"nome": "Forja", "dono": "Torbin", "local": "Oakhaven"}}
    server._registrar_presentes({}, MURAL, {"Torbin": True}, set(), "Salão da Guilda")
    assert _local("Torbin") == ""


# ── acontecimento repetido ───────────────────────────────────────────────

A = "O grupo examina o mural de missões da guilda."
B = "O trio lê as opções de trabalho no quadro de avisos."


def test_so_repete_quando_as_duas_formulacoes_concordam(monkeypatch, decision_ligado):
    _responder(monkeypatch, {"completa_0": 0.9, "curta_0": 0.8})
    assert decisao.repetido(B, "k", [A]) == 0
    _responder(monkeypatch, {"completa_0": 0.2, "curta_0": 0.75})    # a segunda emboscada
    assert decisao.repetido(B, "k", [A]) == -1
    _responder(monkeypatch, {"completa_0": 0.6, "curta_0": 0.1})
    assert decisao.repetido(B, "k", [A]) == -1


def test_compara_com_os_cinco_ultimos(monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch, {"completa_6": 0.9, "curta_6": 0.9})
    assert decisao.repetido(B, "k", [f"cena {i}" for i in range(7)]) == 6
    assert sorted(_perguntas(pedidos)) == sorted(f"{f}_{i}" for f in ("completa", "curta") for i in range(2, 7))


def test_sem_resposta_o_acontecimento_fica(monkeypatch, decision_ligado):
    _responder(monkeypatch, erro=TimeoutError("lento"))
    assert decisao.repetido(B, "k", [A]) is None
    assert decisao.repetido(B, "k", []) == -1


def test_o_repetido_se_junta_ao_antigo(mesa, monkeypatch, decision_ligado):
    import server
    tools.save_event(A, "Sonael", "", "")
    tools.save_event("Sonael come um pão.", "Sonael", "", "")
    antes = len(mesa["events"])
    tools.save_event(B, "Sonael, Helena", "Salão da Guilda", "Escolhem o comboio.")
    tools.save_event("Helena sai.", "Helena", "", "")
    _responder(monkeypatch, {"completa_0": 0.9, "curta_0": 0.9})
    registro = {"avisos": [f"Na linha do tempo: {B}", "Outro aviso"]}
    pedidos = server._perguntar_repetidos(antes, "k")
    assert len(pedidos) == 2
    server._juntar_repetidos(pedidos[:1], registro)
    assert [e["summary"] for e in mesa["events"]] == [A, "Sonael come um pão.", "Helena sai."]
    indices = [e["index"] for e in mesa["events"]]
    assert indices == list(range(indices[0], indices[0] + 3))
    junto = mesa["events"][0]
    assert junto["location"] == "Salão da Guilda" and junto["consequence"] == "Escolhem o comboio."
    assert junto["characters_involved"] == "Sonael, Helena"
    assert registro["avisos"] == ["Outro aviso"]


def test_sem_chave_ou_sem_anteriores_nao_pergunta(mesa):
    import server
    tools.save_event(A, "Sonael", "", "")
    assert server._perguntar_repetidos(0, "k") == []
    tools.save_event(B, "Sonael", "", "")
    assert server._perguntar_repetidos(1, "") == []


# ── o turno inteiro, pelo chat ───────────────────────────────────────────

def _rodar_turno(monkeypatch, respostas, verificar=None):
    import server
    from flask import g
    from google.genai import types

    class _Evento:
        usage_metadata = None

        def __init__(self, texto):
            self.content = types.Content(role="model", parts=[types.Part(text=texto)])

        def is_final_response(self):
            return True

    fila = list(respostas)

    class _Runner:
        async def run_async(self, user_id, session_id, new_message):
            yield _Evento(fila.pop(0))

    if verificar:
        monkeypatch.setattr(server, "_verify_agent_response", verificar)
    server.get_loop()
    usuario = "u-cena"
    server._sessions[usuario] = {"runner": _Runner(), "is_ollama": False, "model_id": "x",
                                 "adk_user": usuario, "adk_session": "s", "chave_google": "k"}
    try:
        with server.app.test_request_context("/api/chat", method="POST", json={"message": "olho o mural"}):
            g.user_id = usuario
            return "".join(server.chat.__wrapped__().response)
    finally:
        server._sessions.pop(usuario, None)


@pytest.fixture
def no_chat(monkeypatch, decision_ligado):
    memory.bind("u-cena", "Cena")
    c = memory.campaign
    c["name"], c["dnd_mode"], c["characters"], c["events"], c["locations"] = "Cena", False, {}, [], {}
    tools.save_location("Salão da Guilda", "o salão")
    c["current_location"] = "Salão da Guilda"
    for nome in ("Barnaby", "Torbin"):
        tools.save_character(nome, "gente de Valenport")
    tools.save_event(A, "Barnaby", "", "")
    return c


TURNO = ("Barnaby aponta o mural; a forja de Torbin também paga bem.\n\n[[registro]]\n"
         "cena: {cena}\n[[/registro]]")


def test_o_chat_tira_o_ausente_e_junta_o_repetido(no_chat, monkeypatch):
    _responder(monkeypatch, {"Barnaby está PRESENTE": 0.95, "completa_0": 0.9, "curta_0": 0.9})
    _rodar_turno(monkeypatch, [TURNO.format(cena=B)])
    assert [e["summary"] for e in no_chat["events"]] == [A]
    assert no_chat["events"][0]["characters_involved"] == "Barnaby"
    assert _local("Barnaby") == "Salão da Guilda" and _local("Torbin") == ""


def test_o_chat_confere_a_resposta_corrigida(no_chat, monkeypatch):
    vezes = []

    def verificar(text, *a, juizo=None, **k):
        vezes.append(text)
        juizo.update(texto=text, presentes={"Barnaby": True, "Torbin": True})
        return ["cobrança qualquer"]
    pedidos = _responder(monkeypatch, {"Barnaby está PRESENTE": 0.95})
    _rodar_turno(monkeypatch, [TURNO.format(cena=B), TURNO.format(cena="O grupo aceita o comboio.").replace(
        "também paga", "ainda paga")], verificar)
    assert len(vezes) == 1
    assert any("Torbin está PRESENTE" in i for i in _perguntas(pedidos).values())
    assert [e["summary"] for e in no_chat["events"]] == [A, "O grupo aceita o comboio."]
    assert no_chat["events"][-1]["characters_involved"] == "Barnaby"


def test_o_chat_segue_quando_o_decision_cai(no_chat, monkeypatch):
    _responder(monkeypatch, erro=TimeoutError("lento"))
    corpo = _rodar_turno(monkeypatch, [TURNO.format(cena=B)])
    assert "Barnaby aponta o mural" in corpo
    assert [e["summary"] for e in no_chat["events"]] == [A, B]
