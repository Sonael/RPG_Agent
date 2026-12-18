"""
test_bastidores_do_turno.py

A fala do Mestre entra no histórico com os bastidores do turno.

Para medir os verificadores com as campanhas reais, faltava saber o que o
Mestre fez por trás de cada narração: rolou o dado? chamou add_quest? O
histórico só guardava o texto, e o medicao.jsonl, que guarda as ferramentas,
fica na máquina de quem roda o servidor. Agora a fala do Mestre leva
`bastidores`: as ferramentas chamadas no turno (as da correção também) e o
que o verificador cobrou. O banco grava (rpg/database.py, coluna
`bastidores`); a tela e o recap do Mestre não recebem.
"""
import json

import pytest

from rpg import memory


def _rodar_turno(monkeypatch, respostas, cobrancas=()):
    """
    Roda /api/chat com um runner falso. Cada item de `respostas` é uma
    chamada do agente: (ferramentas, texto). `cobrancas` é o que o
    verificador devolve na primeira resposta.
    """
    import server
    from flask import g
    from google.genai import types

    memory.bind("u-bastidores", "Bastidores")
    memory.campaign["name"] = "Bastidores"

    class _Evento:
        def __init__(self, partes):
            self.content = types.Content(role="model", parts=partes)
            self.usage_metadata = None

        def is_final_response(self):
            return True

    fila = list(respostas)

    class _Runner:
        async def run_async(self, user_id, session_id, new_message):
            ferramentas, texto = fila.pop(0)
            partes = [types.Part(function_call=types.FunctionCall(name=f, args={}))
                      for f in ferramentas]
            yield _Evento(partes + [types.Part(text=texto)])

    chamadas = []

    def verificar(text, tools_called, *a, **k):
        chamadas.append(set(tools_called))
        return list(cobrancas) if len(chamadas) == 1 else []

    monkeypatch.setattr(server, "_verify_agent_response", verificar)
    server.get_loop()
    server._sessions["u-bastidores"] = {"runner": _Runner(), "is_ollama": False,
                                        "model_id": "x", "adk_user": "u-bastidores",
                                        "adk_session": "s"}
    try:
        with server.app.test_request_context("/api/chat", method="POST",
                                             json={"message": "procuro o rastro"}):
            g.user_id = "u-bastidores"
            corpo = "".join(server.chat.__wrapped__().response)
    finally:
        server._sessions.pop("u-bastidores", None)
    return corpo


def test_a_fala_do_mestre_leva_as_ferramentas(campanha, monkeypatch):
    _rodar_turno(monkeypatch, [(["roll_dice", "get_full_context"],
                                "Você se abaixa e examina a lama.")])
    fala = memory.campaign["conversation_history"][-1]
    assert fala["role"] == "assistant" and fala["text"] == "Você se abaixa e examina a lama."
    assert fala["bastidores"] == {"ferramentas": ["get_full_context", "roll_dice"]}


def test_turno_sem_ferramenta_grava_a_lista_vazia(campanha, monkeypatch):
    # Lista vazia é informação: o Mestre não chamou nada. Sem a chave não se
    # saberia se foi isso ou se a fala é de antes dos bastidores.
    _rodar_turno(monkeypatch, [([], "A estrada segue em silêncio.")])
    assert memory.campaign["conversation_history"][-1]["bastidores"] == {"ferramentas": []}


def test_a_correcao_soma_ferramentas_e_guarda_a_cobranca(campanha, monkeypatch):
    cobranca = "Narrou um teste de habilidade (ou citou uma CD) e não rolou nada"
    _rodar_turno(monkeypatch, [
        (["get_full_context"], "Você encontra o rastro sem esforço."),
        (["make_skill_check"], "Role um d20 de Sobrevivência para mim."),
    ], cobrancas=[cobranca])
    # Do turno, só sai uma fala do Mestre: a corrigida, depois da do jogador.
    jogador, mestre = memory.campaign["conversation_history"][-2:]
    assert jogador == {"role": "user", "text": "procuro o rastro"}
    falas = [mestre]
    assert falas[0]["text"] == "Role um d20 de Sobrevivência para mim."
    assert falas[0]["bastidores"] == {"ferramentas": ["get_full_context", "make_skill_check"],
                                      "cobrancas": [cobranca]}


def test_a_tela_e_o_recap_nao_recebem_os_bastidores(campanha):
    import server
    historico = [{"role": "user", "text": "oi"},
                 {"role": "assistant", "text": "Olá.", "bastidores": {"ferramentas": ["roll_dice"]}}]
    tela = server._historico_para_a_tela(historico)
    assert tela == [{"role": "user", "text": "oi"}, {"role": "assistant", "text": "Olá."}]
    assert "bastidores" in historico[1]           # o original não muda
    assert "roll_dice" not in json.dumps(tela)
