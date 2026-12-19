"""
test_aviso_de_morto.py

O aviso "Alguém que já morreu aparece em cena", na barra lateral do jogador.

Ele vinha de uma heurística à parte (rpg/validator.py): nome do morto no
texto, sem "fantasma", "lembrança"... por perto, e o aviso aparecia. Duas
coisas saíam erradas:
  • "O corpo de Nyx jaz na lama" virava aviso: citar um morto não é fazê-lo
    agir;
  • quem morria NO turno também: o aviso roda depois do turno, com o status
    já "morto", e a narração da morte cita o nome.

Agora o servidor passa ao aviso quem já estava morto antes do turno e o que
o Gemini Decision julgou dos mortos citados (o verificador já pergunta isso
para cobrar o Mestre; o aviso usa a mesma resposta, sem pedido a mais).
Sem julgamento (sem chave, Decision fora do ar, resposta corrigida), a
heurística de antes.
"""
import io
import json

import pytest

from rpg import decisao, memory, validator

from conftest import criar_ficha


@pytest.fixture
def mesa(campanha, povoar):
    povoar(criar_ficha("Sonael", grupo=True), criar_ficha("Nyx"))
    memory.campaign["characters"][memory.char_key("Nyx")]["status"] = "morta"
    return memory.campaign


def _avisos(texto, mortos=None):
    return [v for v in validator.validate(texto, mortos=mortos).violations
            if v.rule == "dead_character_active"]


CORPO = "Sonael se ajoelha ao lado do corpo de Nyx, que jaz na lama."
AGE = "Das sombras, Nyx desliza até a fogueira e sorri."


# ── o validador ──────────────────────────────────────────────────────────

def test_sem_o_turno_vale_a_heuristica_de_antes(mesa):
    assert len(_avisos(CORPO)) == 1                 # o falso positivo de antes
    assert len(_avisos(AGE)) == 1


def test_o_decision_decide_quem_julgou(mesa):
    antes = {"nyx"}
    assert _avisos(CORPO, {"antes": antes, "julgados": {"Nyx": False}}) == []
    v = _avisos(AGE, {"antes": antes, "julgados": {"Nyx": True}})
    assert len(v) == 1 and "Nyx" in v[0].jogador


def test_sem_julgamento_vale_a_heuristica(mesa):
    assert len(_avisos(CORPO, {"antes": {"nyx"}, "julgados": {}})) == 1


def test_quem_morreu_neste_turno_nao_e_aviso(mesa):
    # Nyx morreu agora: o status já é "morta", mas ela não estava em "antes".
    texto = "A lâmina encontra o peito de Nyx, que cai sem vida."
    assert len(_avisos(texto)) == 1                 # o que acontecia
    assert _avisos(texto, {"antes": set(), "julgados": {}}) == []


def test_morto_e_o_mesmo_criterio_no_servidor_e_no_aviso():
    for status in ("morto", "Morta", "morto em combate", "assassinado", "falecida"):
        assert validator.morto(status), status
    for status in ("vivo", "imortal", "ferido", "", None):
        assert not validator.morto(status), status


# ── o verificador guarda o julgamento ────────────────────────────────────

class _Resposta(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _responder(monkeypatch, vivos=(), erro=None):
    def urlopen(req, timeout=None):
        corpo = json.loads(req.data)
        if erro and any(k.startswith("morto__") for k in corpo["questions"]):
            raise erro
        respostas = {k: {"type": "noul", "confidence": 0.9,
                         "noul": 0.95 if any(n + " já estava" in q["instructions"] for n in vivos)
                         else 0.02}
                     for k, q in corpo["questions"].items()}
        return _Resposta(json.dumps({"answers": respostas}).encode())

    monkeypatch.setattr(decisao.urllib.request, "urlopen", urlopen)


@pytest.fixture
def decision_ligado(monkeypatch):
    monkeypatch.delenv("DECISION_DESLIGADO", raising=False)


def _verificar(texto, juizo, chave="chave-x"):
    import server
    return server._verify_agent_response(texto, set(), combat_was_active=False,
                                         dead_before={"nyx"}, chave_google=chave,
                                         juizo=juizo)


def test_o_verificador_guarda_o_julgamento(mesa, monkeypatch, decision_ligado):
    _responder(monkeypatch, vivos=["Nyx"])
    juizo = {}
    _verificar(AGE, juizo)
    assert juizo["texto"] == AGE and juizo["mortos_julgados"] == {"Nyx": True}
    _responder(monkeypatch)
    _verificar(CORPO, juizo)
    assert juizo["texto"] == CORPO and juizo["mortos_julgados"] == {"Nyx": False}


def test_morta_com_a_minuscula_entra_no_verificador(mesa, monkeypatch, decision_ligado):
    # Antes o servidor só via status "morto" exato: a Nyx "morta" passava.
    _responder(monkeypatch, vivos=["Nyx"])
    assert any("MORTO" in v for v in _verificar(AGE, {}))


def test_sem_resposta_o_julgamento_fica_vazio(mesa, monkeypatch, decision_ligado):
    _responder(monkeypatch, erro=TimeoutError("lento"))
    juizo = {}
    _verificar(AGE, juizo)
    assert juizo["mortos_julgados"] == {}


# ── pela rota, do turno à barra ──────────────────────────────────────────

def _turno(monkeypatch, texto, nyx="morta", durante=None, julgados=None):
    """Roda /api/chat numa mesa com a Nyx no status `nyx`; `durante` roda no
    meio do turno (como uma ferramenta); `julgados` é o que o verificador
    falso põe no juízo."""
    import server
    from flask import g
    from google.genai import types

    # bind cria o espaço da campanha, e ele sobrevive entre testes: a mesa é
    # montada depois dele, do zero.
    memory._STORE.pop(memory._session_key("u-aviso-morto", "AvisoMorto"), None)
    memory.bind("u-aviso-morto", "AvisoMorto")
    for ficha in (criar_ficha("Sonael", grupo=True), criar_ficha("Nyx")):
        memory.campaign["characters"][memory.char_key(ficha["name"])] = ficha
    memory.campaign["characters"][memory.char_key("Nyx")]["status"] = nyx

    class _Evento:
        def __init__(self, parte):
            self.content = types.Content(role="model", parts=[parte])
            self.usage_metadata = None

        def is_final_response(self):
            return True

    class _Runner:
        async def run_async(self, user_id, session_id, new_message):
            if durante:
                durante()
            yield _Evento(types.Part(text=texto))

    def verificar(text, tools_called, combat_was_active, dead_before=None, **k):
        if julgados is not None and k.get("juizo") is not None:
            k["juizo"].update({"texto": text, "mortos_julgados": julgados})
        return []

    monkeypatch.setattr(server, "_verify_agent_response", verificar)
    server.get_loop()
    server._sessions["u-aviso-morto"] = {"runner": _Runner(), "is_ollama": False,
                                         "model_id": "x", "adk_user": "u-aviso-morto",
                                         "adk_session": "s"}
    try:
        with server.app.test_request_context("/api/chat", method="POST",
                                             json={"message": "ataco"}):
            g.user_id = "u-aviso-morto"
            return "".join(server.chat.__wrapped__().response)
    finally:
        server._sessions.pop("u-aviso-morto", None)


def test_rota_morte_no_turno_nao_avisa(campanha, monkeypatch):
    def matar():
        memory.campaign["characters"][memory.char_key("Nyx")]["status"] = "morta"

    corpo = _turno(monkeypatch, "A lâmina encontra o peito de Nyx, que cai sem vida.",
                   nyx="viva", durante=matar)
    assert "encontra o peito de Nyx" in corpo
    assert "dead_character_active" not in corpo


def test_rota_usa_o_julgamento_do_verificador(campanha, monkeypatch):
    assert "dead_character_active" not in _turno(monkeypatch, CORPO, julgados={"Nyx": False})
    assert "dead_character_active" in _turno(monkeypatch, CORPO)     # sem julgamento, a heurística
    assert "dead_character_active" in _turno(monkeypatch, AGE, julgados={"Nyx": True})
