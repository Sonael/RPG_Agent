"""
test_missao_cobrada.py

O Gemini Decision cobra missão nova, objetivo cumprido e missão terminada
que a campanha não registrou.

Na Teste Inicio, com a medição de ferramentas casada aos turnos (17/12/2026),
o Mestre deixou três objetivos sem update_quest_objective (o portão leste, a
Encruzilhada e o Corredor dos Sussurros) e só encerrou o Comboio três turnos
depois da aliança, quando o jogador pediu "atualize a minha missão". O
Decision pegou os três objetivos no turno certo. Com a mensagem do jogador
junto da narração, o aceite do comboio foi de 0,09 para 0,89.

Aqui não se chama o Google: o pedido é conferido por fora e a resposta é
inventada. O que se testa é o contrato:
  • só as missões ATIVAS e os objetivos ABERTOS entram nas perguntas, lidos
    depois das ferramentas do turno;
  • o pedido leva a mensagem do jogador e a narração;
  • missão terminada vira uma cobrança só, com os objetivos do turno;
  • missão nova é perguntada com a lista das que o grupo já tem, e só se o
    Mestre não chamou add_quest no turno. Nos 154 turnos reais, pegou as 4
    (a aliança com a Nyx, 0,70, que o Mestre só registrou três turnos
    depois) e não passou do corte em nenhum dos outros 146;
  • sem chave, sem missão ativa ou com o Decision mudo, nada é cobrado.
"""
import io
import json

import pytest

from rpg import decisao, memory

from conftest import criar_ficha


class _Resposta(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _responder(monkeypatch, probs=None, erro=None):
    """O Decision responde `probs` ({id da pergunta: probabilidade}); o resto, 0,02."""
    pedidos = []

    def urlopen(req, timeout=None):
        corpo = json.loads(req.data)
        # O verificador também pergunta das condições, no mesmo urlopen e em
        # paralelo: só os pedidos de missão entram na lista.
        if any(k.startswith(("fim_", "obj_", "nova")) for k in corpo["questions"]):
            pedidos.append(corpo)
        if erro:
            raise erro
        respostas = {k: {"type": "noul", "noul": (probs or {}).get(k, 0.02), "confidence": 0.9}
                     for k in corpo["questions"]}
        return _Resposta(json.dumps({"answers": respostas}).encode())

    monkeypatch.setattr(decisao.urllib.request, "urlopen", urlopen)
    return pedidos


@pytest.fixture
def decision_ligado(monkeypatch):
    monkeypatch.delenv("DECISION_DESLIGADO", raising=False)


def _missao(titulo, objetivos, feitos=(), status="ativa", descricao="Um trabalho."):
    return {"titulo": titulo, "descricao": descricao, "status": status,
            "objetivos": [{"texto": o, "feito": o in feitos} for o in objetivos]}


@pytest.fixture
def mesa(campanha, povoar):
    memory.campaign["dnd_mode"] = True
    povoar(criar_ficha("Sonael", grupo=True))
    memory.campaign["quests"] = {
        "o comboio desaparecido": _missao(
            "O Comboio Desaparecido",
            ["Ir até o portão leste", "Viajar até a Encruzilhada", "Investigar o paradeiro"],
            feitos=["Ir até o portão leste"]),
        "a mina do corvo": _missao("A Mina do Corvo", ["Eliminar a fonte"], status="concluida"),
    }
    return memory.campaign


def _cobrancas(texto, jogador="vamos seguir", ferramentas=(), chave="chave-x"):
    import server
    return [v for v in server._verify_agent_response(
        texto, set(ferramentas), combat_was_active=False, dead_before=set(),
        chave_google=chave, mensagem_jogador=jogador) if "miss" in v.lower()]


# ── o módulo ─────────────────────────────────────────────────────────────

def test_o_pedido_leva_o_jogador_a_narracao_e_so_o_que_esta_aberto(monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch)
    ativas = [{"titulo": "O Comboio", "descricao": "Achar a carga.",
               "abertos": ["Viajar até a Encruzilhada", "Investigar o paradeiro"]}]
    assert decisao.missoes("aceito a aliança", "Nyx sorri.", "k", ativas) == \
        {"terminadas": [], "cumpridos": {}, "nova": False, "teste": False, "lugar": False}
    corpo = pedidos[0]
    assert corpo["model"] == decisao.MODELO
    assert corpo["input"].startswith("MENSAGEM DO JOGADOR:\naceito a aliança")
    assert "NARRAÇÃO DO MESTRE:\nNyx sorri." in corpo["input"]
    assert set(corpo["questions"]) == {"nova", "fim_0", "obj_0_0", "obj_0_1"}
    assert 'Missões que o grupo já tem: "O Comboio"' in corpo["questions"]["nova"]["instructions"]
    assert "companheiro" in corpo["questions"]["nova"]["instructions"]
    assert "Viajar até a Encruzilhada" in corpo["questions"]["obj_0_0"]["instructions"]
    assert "Achar a carga." in corpo["questions"]["fim_0"]["instructions"]
    assert "capturado" in corpo["questions"]["fim_0"]["instructions"]


def test_mensagem_interna_longa_e_cortada(monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch)
    ativas = [{"titulo": "O Comboio", "abertos": []}]
    decisao.missoes("[COMBATE RESOLVIDO NA TELA] " + "x" * 5000, "Vitória.", "k", ativas)
    assert len(pedidos[0]["input"]) < decisao.MAX_JOGADOR + 200


def test_o_que_passa_do_corte_volta_pelo_titulo(monkeypatch, decision_ligado):
    _responder(monkeypatch, {"fim_1": 0.8, "obj_0_1": 0.91, "obj_0_0": 0.49})
    ativas = [{"titulo": "A", "abertos": ["a1", "a2"]}, {"titulo": "B", "abertos": []}]
    assert decisao.missoes("j", "n", "k", ativas) == \
        {"terminadas": ["B"], "cumpridos": {"A": ["a2"]}, "nova": False, "teste": False, "lugar": False}


def test_sem_missao_ativa_so_pergunta_a_nova(monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch, {"nova": 0.7})
    assert decisao.missoes("aceito", "n", "k", []) == {"terminadas": [], "cumpridos": {}, "nova": True, "teste": False, "lugar": False}
    assert set(pedidos[0]["questions"]) == {"nova"}
    assert "Missões que o grupo já tem: nenhuma" in pedidos[0]["questions"]["nova"]["instructions"]


def test_sem_missao_ativa_e_sem_a_nova_nao_pergunta(monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch, {"nova": 0.99})
    assert decisao.missoes("j", "n", "k", [], nova=False) == \
        {"terminadas": [], "cumpridos": {}, "nova": False, "teste": False, "lugar": False}
    assert pedidos == []


def test_falha_do_decision_devolve_none(monkeypatch, decision_ligado):
    _responder(monkeypatch, erro=TimeoutError("lento"))
    assert decisao.missoes("j", "n", "k", [{"titulo": "A", "abertos": ["a1"]}]) is None


# ── o verificador ────────────────────────────────────────────────────────

def test_so_missao_ativa_e_objetivo_aberto_entram(mesa, monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch)
    assert _cobrancas("Vocês seguem pela estrada.") == []
    perguntas = " ".join(q["instructions"] for q in pedidos[0]["questions"].values())
    assert "Viajar até a Encruzilhada" in perguntas and "Investigar o paradeiro" in perguntas
    assert "portão leste" not in perguntas          # já feito
    assert "Mina do Corvo" not in perguntas          # já concluída


def test_objetivo_cumprido_e_esquecido_e_cobrado(mesa, monkeypatch, decision_ligado):
    _responder(monkeypatch, {"obj_0_0": 0.83})
    v = _cobrancas("Ao fim do segundo dia, chegam à Encruzilhada dos Sussurros.")
    assert len(v) == 1
    assert "update_quest_objective('O Comboio Desaparecido', 'Viajar até a Encruzilhada')" in v[0]


def test_objetivo_marcado_neste_turno_nao_e_cobrado(mesa, monkeypatch, decision_ligado):
    # O Mestre marcou: a campanha já tem o objetivo feito, e ele nem é perguntado.
    q = mesa["quests"]["o comboio desaparecido"]
    q["objetivos"][1]["feito"] = True
    pedidos = _responder(monkeypatch)
    assert _cobrancas("Chegam à Encruzilhada.", ferramentas={"update_quest_objective"}) == []
    perguntas = pedidos[0]["questions"]
    assert set(perguntas) == {"nova", "fim_0", "obj_0_0", "teste", "troca"}   # mesa D&D: o teste e o item vão junto
    assert "Investigar o paradeiro" in perguntas["obj_0_0"]["instructions"]


def test_missao_terminada_e_uma_cobranca_so(mesa, monkeypatch, decision_ligado):
    _responder(monkeypatch, {"fim_0": 0.8, "obj_0_1": 0.9})
    v = _cobrancas("O contrato com a Casa Vane está encerrado.", jogador="atualize a minha missão")
    assert len(v) == 1
    assert "complete_quest('O Comboio Desaparecido'" in v[0]
    assert "'Investigar o paradeiro'" in v[0]


def test_missao_encerrada_neste_turno_nao_e_perguntada(mesa, monkeypatch, decision_ligado):
    mesa["quests"]["o comboio desaparecido"]["status"] = "concluida"
    pedidos = _responder(monkeypatch, {"fim_0": 0.99})
    assert _cobrancas("A carga é entregue.", ferramentas={"complete_quest"}) == []
    assert set(pedidos[0]["questions"]) == {"nova", "teste", "troca"}   # sobram as da mesa D&D


def test_missao_nova_sem_add_quest_e_cobrada(mesa, monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch, {"nova": 0.7})
    v = _cobrancas("Nyx aperta a sua mão: a partir de agora, a Casa Vane é o alvo de vocês.",
                   jogador="eu acredito em nyx, aceito uma aliança com ela")
    assert len(v) == 1 and "add_quest(" in v[0] and "siga sem chamar" in v[0]
    nova = pedidos[0]["questions"]["nova"]["instructions"]
    assert '"O Comboio Desaparecido"' in nova and "Mina do Corvo" not in nova


def test_com_add_quest_no_turno_a_nova_nao_e_perguntada(mesa, monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch, {"nova": 0.99})
    assert _cobrancas("Vocês aceitam o contrato.", ferramentas={"add_quest"}) == []
    assert "nova" not in pedidos[0]["questions"]


def test_sem_missao_nenhuma_a_nova_ainda_e_perguntada(campanha, monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch, {"nova": 0.98})
    v = _cobrancas("Helena concorda: vocês vão atrás do herbologista.",
                   jogador="digo que o desaparecimento do herbologista parece mais seguro")
    assert len(v) == 1 and "add_quest(" in v[0]
    assert set(pedidos[0]["questions"]) == {"nova"}


def test_sem_chave_nao_pergunta(mesa, monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch, {"obj_0_0": 0.99})
    assert _cobrancas("Chegam à Encruzilhada.", chave="") == []
    assert pedidos == []


def test_decision_mudo_nao_cobra(mesa, monkeypatch, decision_ligado):
    _responder(monkeypatch, erro=TimeoutError("lento"))
    assert _cobrancas("Chegam à Encruzilhada.") == []


def test_vale_fora_do_modo_dnd(mesa, monkeypatch, decision_ligado):
    mesa["dnd_mode"] = False
    _responder(monkeypatch, {"obj_0_0": 0.9})
    assert len(_cobrancas("Chegam à Encruzilhada.")) == 1


def test_o_chat_passa_a_mensagem_do_jogador():
    import inspect
    import server
    fonte = inspect.getsource(server)
    assert "mensagem_jogador=texto," in fonte
