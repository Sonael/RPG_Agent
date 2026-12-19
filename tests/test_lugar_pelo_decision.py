"""
test_lugar_pelo_decision.py

Troca de lugar que a campanha não registrou, com o Gemini Decision.

O Mestre narra o grupo saindo da guilda e chegando ao estábulo, e o
current_location continua "Salão da Guilda": o botão da loja e o retrato da
cena ficam presos no lugar velho, e o jogador tem de pedir "troque o local".
Medida nos 154 turnos reais (18/12/2026), a pergunta pegou as 33 trocas
marcadas à mão e só passou do corte em dois turnos que, relidos, também eram
troca.

Aqui não se chama o Google: o pedido é conferido por fora e a resposta é
inventada. O que se testa:
  • a pergunta do lugar vai no mesmo pedido das missões e do teste, com a
    mensagem do jogador, em qualquer gênero;
  • só se cobra quando o lugar não mudou no turno (ferramenta ou linha
    "local:" do fechamento) e quando o lugar de antes é conhecido;
  • com "sim", sai uma cobrança que nomeia o lugar de antes; com "não" ou
    sem resposta, nenhuma (não há padrão de texto para onde voltar).
"""
import io
import json

import pytest

from rpg import decisao, memory


class _Resposta(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _responder(monkeypatch, probs=None, erro=None):
    """Responde `probs` ({id: probabilidade}); o resto, 0,02. Devolve só os
    pedidos que leem o turno (o das condições corre junto)."""
    pedidos = []

    def urlopen(req, timeout=None):
        corpo = json.loads(req.data)
        if any(k.startswith(("lugar", "teste", "nova", "fim_", "obj_")) for k in corpo["questions"]):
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


@pytest.fixture
def mesa(campanha):
    memory.campaign["current_location"] = "Salão da Guilda dos Aventureiros"
    return memory.campaign


ESTABULO = ("O trio despede-se de Mestre Barnaby e deixa o Salão da Guilda, atravessando as ruas "
            "de Valenport até o Estábulo do Portão Norte, onde o cheiro de feno toma conta do ar.")
JOGADOR = "vamos verificar qual o preço dos cavalos no estabulo"


def _verificar(texto, lugar_antes="Salão da Guilda dos Aventureiros", ferramentas=(),
               chave="chave-x", jogador=JOGADOR):
    import server
    return server._verify_agent_response(
        texto, set(ferramentas), combat_was_active=False, dead_before=set(),
        chave_google=chave, mensagem_jogador=jogador, lugar_antes=lugar_antes)


def _de_lugar(v):
    return [x for x in v if "outro lugar" in x]


# ── o módulo ─────────────────────────────────────────────────────────────

def test_a_pergunta_do_lugar_vai_no_pedido_do_turno(monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch, {"lugar": 0.97})
    r = decisao.missoes(JOGADOR, ESTABULO, "k", [], nova=False, lugar=True)
    assert r == {"terminadas": [], "cumpridos": {}, "nova": False, "teste": False, "lugar": True}
    assert set(pedidos[0]["questions"]) == {"lugar"}
    instrucao = pedidos[0]["questions"]["lugar"]["instructions"]
    assert "CHEGANDO" in instrucao and "só planeja" in instrucao and "só um membro sai" in instrucao
    assert pedidos[0]["input"].startswith("MENSAGEM DO JOGADOR:\nvamos verificar")


def test_sem_o_lugar_a_resposta_diz_que_nao(monkeypatch, decision_ligado):
    _responder(monkeypatch, {"lugar": 0.99})
    assert decisao.missoes("j", "n", "k", [], nova=True)["lugar"] is False


# ── o verificador ────────────────────────────────────────────────────────

def test_troca_sem_registro_e_cobrada(mesa, monkeypatch, decision_ligado):
    _responder(monkeypatch, {"lugar": 0.95})
    v = _de_lugar(_verificar(ESTABULO))
    assert len(v) == 1
    assert "update_world_state(current_location=" in v[0]
    assert "'Salão da Guilda dos Aventureiros'" in v[0]
    assert "siga sem chamar" in v[0]


def test_vale_fora_das_regras_de_dnd(mesa, monkeypatch, decision_ligado):
    mesa["dnd_mode"] = False
    _responder(monkeypatch, {"lugar": 0.95})
    assert len(_de_lugar(_verificar(ESTABULO))) == 1


def test_o_que_o_decision_diz_que_nao_e_troca_passa(mesa, monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch, {"lugar": 0.1})
    plano = "Helena sugere irem ao estábulo antes de partir. O que Sonael decide?"
    assert _de_lugar(_verificar(plano, jogador="e se alugarmos cavalos?")) == []
    assert "lugar" in pedidos[0]["questions"]


def test_lugar_trocado_no_turno_nao_cobra(mesa, monkeypatch, decision_ligado):
    # O Mestre já registrou: update_world_state, create_shop em outro lugar ou
    # a linha "local:" do fechamento mudaram o current_location. A pergunta vai
    # mesmo assim: com "não", denuncia o registro que andou sem a história
    # (test_o_que_a_cena_deixa.py).
    from rpg import tools
    tools.update_world_state(current_location="Estábulo do Portão Norte")
    pedidos = _responder(monkeypatch, {"lugar": 0.99})
    assert _de_lugar(_verificar(ESTABULO, ferramentas={"update_world_state"})) == []
    assert "lugar" in pedidos[0]["questions"]


def test_mesmo_lugar_com_outra_grafia_ainda_pergunta(mesa, monkeypatch, decision_ligado):
    # Caixa e acento trocados não são lugar novo.
    mesa["current_location"] = "salao da guilda dos aventureiros"
    _responder(monkeypatch, {"lugar": 0.9})
    assert len(_de_lugar(_verificar(ESTABULO))) == 1


def test_sem_o_lugar_de_antes_nao_pergunta(mesa, monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch, {"lugar": 0.99})
    assert _de_lugar(_verificar(ESTABULO, lugar_antes=None)) == []
    assert all("lugar" not in p["questions"] for p in pedidos)


def test_campanha_sem_lugar_cobra_sem_nome(mesa, monkeypatch, decision_ligado):
    mesa["current_location"] = ""
    _responder(monkeypatch, {"lugar": 0.9})
    v = _de_lugar(_verificar(ESTABULO, lugar_antes=""))
    assert len(v) == 1 and "continua nenhum lugar" in v[0]


def test_sem_chave_nao_pergunta(mesa, monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch, {"lugar": 0.99})
    assert _de_lugar(_verificar(ESTABULO, chave="")) == []
    assert pedidos == []


def test_decision_mudo_nao_cobra(mesa, monkeypatch, decision_ligado):
    _responder(monkeypatch, erro=TimeoutError("lento"))
    assert _de_lugar(_verificar(ESTABULO)) == []
