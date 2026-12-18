"""
test_morto_agindo.py

Personagem que já estava morto antes do turno agindo como vivo na narração.

O verificador antigo procura o nome seguido, em até duas palavras, de um
verbo da lista. Num teste com 18 textos marcados à mão (17/12/2026, a Nyx
morta antes da cena), ele acertou 11: perdeu 7 dos 8 casos em que ela age
("grita Nyx", "Nyx desliza até a fogueira", "Nyx avança com a alma em
fúria"). O gemini-decision-2 acertou os 18.

Aqui não se chama o Google: o pedido é conferido por fora e a resposta é
inventada. O que se testa:
  • só quem estava morto ANTES do turno e é citado entra na pergunta;
  • com a resposta do Decision, é ele quem decide; sem ela, o padrão de
    texto de antes, sem mudança;
  • quem é citado segue _citados_no_texto, a mesma regra das condições
    (nome inteiro ou nome de chamar: "Varn" sim, "o capitão" não; ver
    test_nome_de_chamar.py).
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


def _responder(monkeypatch, vivos=(), erro=None):
    """O Decision diz que os nomes em `vivos` agem como vivos (0,95); o resto,
    0,02. Devolve só os pedidos do morto (o das condições corre junto)."""
    pedidos = []

    def prob(pergunta):
        return 0.95 if any(pergunta.startswith(f"O texto é a narração de um turno de RPG. {n} já")
                           for n in vivos) else 0.02

    def urlopen(req, timeout=None):
        corpo = json.loads(req.data)
        if any(k.startswith("morto__") for k in corpo["questions"]):
            pedidos.append(corpo)
            if erro:
                raise erro
        respostas = {k: {"type": "noul", "noul": prob(q["instructions"]), "confidence": 0.9}
                     for k, q in corpo["questions"].items()}
        return _Resposta(json.dumps({"answers": respostas}).encode())

    monkeypatch.setattr(decisao.urllib.request, "urlopen", urlopen)
    return pedidos


@pytest.fixture
def decision_ligado(monkeypatch):
    monkeypatch.delenv("DECISION_DESLIGADO", raising=False)


@pytest.fixture
def mesa(campanha, povoar):
    povoar(criar_ficha("Sonael", grupo=True),
           criar_ficha("Nyx"),
           criar_ficha("Capitão Varn"))
    for nome in ("Nyx", "Capitão Varn"):
        memory.campaign["characters"][memory.char_key(nome)]["status"] = "morto"
    return memory.campaign


MORTOS = {"nyx", "capitão varn"}


def _cobrancas(texto, chave="chave-x", dead_before=MORTOS):
    import server
    return [v for v in server._verify_agent_response(
        texto, set(), combat_was_active=False, dead_before=set(dead_before),
        chave_google=chave) if "MORTO" in v]


# ── o módulo ─────────────────────────────────────────────────────────────

def test_o_pedido_tem_uma_pergunta_por_morto(monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch, vivos=["Varn"])
    assert decisao.mortos_vivos("Nyx sorri.", "k", ["Nyx", "Varn", "Nyx"]) == ["Varn"]
    perguntas = pedidos[0]["questions"]
    assert set(perguntas) == {"morto__0", "morto__1"}          # o repetido sai
    assert "Nyx já estava MORTO" in perguntas["morto__0"]["instructions"]
    assert pedidos[0]["input"] == "Nyx sorri."


def test_sem_nomes_nao_pergunta(monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch)
    assert decisao.mortos_vivos("Nyx sorri.", "k", []) == []
    assert pedidos == []


def test_falha_devolve_none(monkeypatch, decision_ligado):
    _responder(monkeypatch, erro=TimeoutError("lento"))
    assert decisao.mortos_vivos("Nyx sorri.", "k", ["Nyx"]) is None


# ── o verificador ────────────────────────────────────────────────────────

@pytest.mark.parametrize("texto", [
    "— Fujam! — grita Nyx, sacando as adagas.",                       # verbo antes do nome
    "Das sombras do acampamento, Nyx desliza até a fogueira.",        # verbo fora da lista
    "Nyx avança com a alma em fúria e crava a adaga no capitão.",     # "alma" desligava tudo
])
def test_o_que_o_padrao_perdia_e_cobrado(mesa, monkeypatch, decision_ligado, texto):
    _responder(monkeypatch, vivos=["Nyx"])
    v = _cobrancas(texto)
    assert len(v) == 1 and "'Nyx'" in v[0]


def test_o_que_o_padrao_cobrava_errado_passa(mesa, monkeypatch, decision_ligado):
    # "Nyx sorri" na lembrança: o padrão cobraria se não houvesse a palavra
    # "lembra"; com o Decision dizendo que não, não cobra.
    _responder(monkeypatch)
    assert _cobrancas("Sonael pensa em Nyx; Nyx sorri para ele, distante, e some.") == []


def test_so_os_mortos_citados_entram(mesa, monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch)
    _cobrancas("Nyx olha para o norte.")
    assert len(pedidos) == 1
    instrucoes = json.dumps(pedidos[0]["questions"], ensure_ascii=False)
    assert "Nyx já estava" in instrucoes and "Varn" not in instrucoes


def test_quem_morreu_neste_turno_nao_entra(mesa, monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch, vivos=["Nyx"])
    assert _cobrancas("Nyx ergue a adaga uma última vez e cai.", dead_before={"capitão varn"}) == []
    assert pedidos == []


def test_quem_ressuscitou_no_turno_nao_entra(mesa, monkeypatch, decision_ligado):
    memory.campaign["characters"][memory.char_key("Nyx")]["status"] = "vivo"
    pedidos = _responder(monkeypatch, vivos=["Nyx"])
    assert _cobrancas("Nyx abre os olhos e respira fundo.") == []
    assert pedidos == []


def test_decision_mudo_volta_ao_padrao_de_texto(mesa, monkeypatch, decision_ligado):
    _responder(monkeypatch, erro=TimeoutError("lento"))
    assert len(_cobrancas("Nyx sorri para Sonael.")) == 1              # o padrão pega
    assert _cobrancas("Das sombras, Nyx desliza até a fogueira.") == []  # e perde, como antes


def test_sem_chave_vale_o_padrao_e_nao_pergunta(mesa, monkeypatch, decision_ligado):
    pedidos = _responder(monkeypatch, vivos=["Nyx"])
    assert len(_cobrancas("Nyx sorri para Sonael.", chave="")) == 1
    assert _cobrancas("Das sombras, Nyx desliza até a fogueira.", chave="") == []
    assert pedidos == []


def test_vale_fora_do_modo_dnd(mesa, monkeypatch, decision_ligado):
    memory.campaign["dnd_mode"] = False
    _responder(monkeypatch, vivos=["Nyx"])
    assert len(_cobrancas("Das sombras, Nyx desliza até a fogueira.")) == 1


def test_a_cobranca_vem_antes_das_outras(mesa, monkeypatch, decision_ligado):
    import server
    memory.campaign["dnd_mode"] = True
    _responder(monkeypatch, vivos=["Nyx"])
    v = server._verify_agent_response(
        "Nyx desliza até a fogueira. Sonael perdeu 6 PV.", set(), combat_was_active=False,
        dead_before=set(MORTOS), chave_google="chave-x")
    assert v and "MORTO" in v[0]


def test_o_titulo_sozinho_nao_poe_o_morto_na_pergunta(mesa, monkeypatch, decision_ligado):
    # "crava a adaga no capitão" citava o Capitão Varn pela regra antiga.
    pedidos = _responder(monkeypatch, vivos=["Nyx"])
    _cobrancas("Nyx avança e crava a adaga no capitão.")
    instrucoes = json.dumps(pedidos[0]["questions"], ensure_ascii=False)
    assert "Nyx já estava" in instrucoes and "Varn" not in instrucoes
