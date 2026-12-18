"""
test_teste_pelo_decision.py

Teste de habilidade decidido pela narração sem dado, com o Gemini Decision.

Os padrões de texto (_check_teste_narrado) só pegam quando o Mestre escreve
"teste de Força" ou "CD 15". Nas 129 narrações reais dispararam 3 vezes, 1
certa; no festival da Teste Inicio o jogador pediu "role um teste de força"
e o Mestre narrou a Helena falhando no martelo sem dado nenhum. Medida nos
154 turnos reais (17/12/2026), a pergunta pegou os 13 testes marcados à mão
e não passou do corte em nenhum outro turno.

Aqui não se chama o Google: o pedido é conferido por fora e a resposta é
inventada. O que se testa:
  • a pergunta do teste vai no mesmo pedido das missões, só nas regras de D&D
    e só se nenhuma ferramenta de dado rodou no turno;
  • com a resposta, é o Decision quem decide se houve teste narrado; sem
    ela, o padrão de texto de antes;
  • oferecer "rolar ou narrar" continua com o padrão de texto.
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
        if any(k.startswith(("teste", "nova", "fim_", "obj_")) for k in corpo["questions"]):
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
    memory.campaign["dnd_mode"] = True
    return memory.campaign


MARTELO = ("Helena ergue o martelo e desce com toda a força, mas o pino mal sobe metade da haste. "
           "A multidão solta um 'ahhh'; ela larga o martelo, frustrada.")
JOGADOR = "helena pede para tentar novamente, role um teste de força"


def _verificar(texto, ferramentas=(), chave="chave-x", jogador=JOGADOR):
    import server
    return server._verify_agent_response(
        texto, set(ferramentas), combat_was_active=False, dead_before=set(),
        chave_google=chave, mensagem_jogador=jogador)


def _de_teste(v):
    return [x for x in v if "sem dado" in x or "não rolou nada" in x]


# ── o módulo ─────────────────────────────────────────────────────────────

def test_a_pergunta_do_teste_vai_no_pedido_das_missoes(monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch, {"teste": 0.91})
    r = decisao.missoes(JOGADOR, MARTELO, "k", [], nova=False, teste=True)
    assert r == {"terminadas": [], "cumpridos": {}, "nova": False, "teste": True, "lugar": False}
    assert set(pedidos[0]["questions"]) == {"teste"}
    instrucao = pedidos[0]["questions"]["teste"]["instructions"]
    assert "companheiros do grupo" in instrucao and "pede o dado" in instrucao
    assert pedidos[0]["input"].startswith("MENSAGEM DO JOGADOR:\nhelena pede")


def test_sem_o_teste_a_resposta_diz_que_nao(monkeypatch, decision_ligado):
    _responder(monkeypatch, {"teste": 0.99})
    assert decisao.missoes("j", "n", "k", [], nova=True, teste=False)["teste"] is False


# ── o verificador ────────────────────────────────────────────────────────

def test_teste_narrado_sem_o_nome_do_teste_e_cobrado(mesa, monkeypatch, decision_ligado):
    # Os padrões não pegam: a narração não diz "teste de Força".
    assert _de_teste(_verificar(MARTELO, chave="")) == []
    _responder(monkeypatch, {"teste": 0.96})
    v = _de_teste(_verificar(MARTELO))
    assert len(v) == 1 and "PEÇA o d20" in v[0] and "make_skill_check" in v[0]


def test_o_que_o_decision_diz_que_nao_e_teste_passa(mesa, monkeypatch, decision_ligado):
    # Os padrões cobravam o cardápio de jogos com "(Teste de Força)", que é
    # só a lista de opções; o Decision decide que não houve teste resolvido.
    cardapio = ("1. O Desafio do Martelo de Aço (Teste de Força): um feirante desafia quem "
                "consegue tocar o sino. Qual jogo vocês querem tentar?")
    assert _de_teste(_verificar(cardapio, chave=""))           # o padrão cobra
    _responder(monkeypatch)
    assert _de_teste(_verificar(cardapio)) == []


def test_com_ferramenta_de_dado_nao_pergunta(mesa, monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch, {"teste": 0.99})
    assert _de_teste(_verificar(MARTELO, ferramentas={"make_skill_check"})) == []
    assert all("teste" not in p["questions"] for p in pedidos)


def test_fora_do_modo_dnd_nao_pergunta(mesa, monkeypatch, decision_ligado):
    mesa["dnd_mode"] = False
    pedidos = _responder(monkeypatch, {"teste": 0.99})
    assert _de_teste(_verificar(MARTELO)) == []
    assert all("teste" not in p["questions"] for p in pedidos)


def test_decision_mudo_volta_ao_padrao_de_texto(mesa, monkeypatch, decision_ligado):
    _responder(monkeypatch, erro=TimeoutError("lento"))
    citado = "Helena faz um Teste de Força e falha: o pino nem chega ao sino."
    v = _de_teste(_verificar(citado))
    assert len(v) == 1 and "não rolou nada" in v[0]          # a cobrança do padrão
    assert _de_teste(_verificar(MARTELO)) == []              # e o que ele perde, como antes


def test_rolar_ou_narrar_continua_cobrado(mesa, monkeypatch, decision_ligado):
    _responder(monkeypatch)
    texto = "Como Helena se sai no teste de pontaria? Deseja rolar para ela ou narrar o resultado?"
    assert any("narrar o resultado" in x for x in _verificar(texto))


def test_uma_cobranca_so_com_o_decision(mesa, monkeypatch, decision_ligado):
    # O Decision diz que sim e o texto também cita o teste: sai só a cobrança
    # do Decision, não as duas.
    _responder(monkeypatch, {"teste": 0.95})
    v = _de_teste(_verificar("Helena faz um Teste de Força e falha: o pino nem chega ao sino."))
    assert len(v) == 1 and "sem dado" in v[0]
