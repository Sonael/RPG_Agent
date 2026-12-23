"""
test_sugestoes.py

"O que posso fazer?": as ideias para a cena de agora. O que se confere aqui é o
pedido (só o que quem joga já sabe), a limpeza da resposta e quando a IA nem é
chamada.
"""
import json

import pytest

from rpg import memory, sugestoes, tools, tools_dnd as td

USUARIO = "u-sugestoes"
QUATRO = ["Pergunto a Oto quem o mandou.", "Examino as três facas.", "Avanço e tomo a lamparina.", "Recuo e fecho a porta."]


@pytest.fixture
def cena(monkeypatch):
    import server
    memory.bind(USUARIO, "Ideias")
    memory.reset_campaign()
    c = memory.campaign
    c.update(name="Ideias", campaign_type="fantasia", dnd_mode=True, protagonist="Valéria", current_location="Taverna",
             segredos=[{"titulo": "O TRAIDOR", "texto": "Oto é o TRAIDOR"}])
    td.create_character_sheet("Valéria", "guerreiro", "humano", 16, 14, 14, 10, 12, 10)
    c["party"] = [{"name": "Valéria", "role": "guerreira"}, {"name": "Boran", "role": "clérigo"}]
    tools.add_quest("Achar a chave", "Ela sumiu.", "Falar com Oto", "", "")
    c["conversation_history"] = [
        {"role": "assistant", "text": "A vila dorme."},
        {"role": "user", "text": "[COMBATE RESOLVIDO NA TELA] log enorme"},
        {"role": "user", "text": "Abro a porta devagar."},
        {"role": "assistant", "text": "A porta range. **Oto** espera, com três facas. O que você faz?"}]
    pedidos, respostas = [], []
    monkeypatch.setattr(server, "_texto_do_modelo", lambda m, p, k: pedidos.append(p) or respostas.pop(0))
    monkeypatch.setattr(server, "_chave_do_usuario", lambda data=None: "k")
    server._rate_buckets.clear()
    server.get_loop()
    server._sessions[USUARIO] = {"runner": None, "model_id": "gemini-3-flash", "campanha": "Ideias"}

    def pedir(corpo=None):
        from flask import g
        with server.app.test_request_context("/api/chat/sugestoes", method="POST", json=corpo or {}):
            g.user_id = USUARIO
            r = server.sugerir_acoes.__wrapped__()
            r, codigo = r if isinstance(r, tuple) else (r, 200)
            return r.get_json(), codigo
    yield pedir, pedidos, respostas, server._sessions[USUARIO]
    server._sessions.pop(USUARIO, None)
    memory.unbind(USUARIO)


def _json(lista):
    return json.dumps({"sugestoes": lista}, ensure_ascii=False)


def test_o_pedido_leva_a_cena_e_nao_os_segredos(cena):
    pedir, pedidos, respostas, _ = cena
    respostas.append(_json(QUATRO))
    antes = json.dumps(dict(memory.campaign), default=str, sort_keys=True)
    d, codigo = pedir()
    assert codigo == 200 and d["sugestoes"] == QUATRO
    assert json.dumps(dict(memory.campaign), default=str, sort_keys=True) == antes, "sugerir não muda o jogo"
    p = pedidos[0]
    for x in ("três facas", "Abro a porta devagar.", "Valéria", "Boran", "Taverna", "Achar a chave"):
        assert x in p, x
    assert "TRAIDOR" not in p and "COMBATE RESOLVIDO" not in p


def test_o_roteiro_da_missao_rapida_fica_de_fora(cena):
    pedir, pedidos, respostas, _ = cena
    from rpg import rapida
    from test_rapida import ROTEIRO, SORTEIO
    conversa = memory.campaign["conversation_history"]
    rasc = {"roteiro": rapida.limpar_roteiro(ROTEIRO, "curta", False), "missao": rapida.limpar_sorteio(SORTEIO)[0],
            "genero": "fantasia", "dnd": False, "tamanho": "curta", "ajustes": []}
    memory.campaign.update(rapida.montar_campanha(rasc), conversation_history=conversa)
    respostas.append(_json(QUATRO))
    assert pedir()[1] == 200
    rot = memory.campaign["rapida"]["roteiro"]
    assert rot["verdade"] and rot["verdade"] not in pedidos[0]
    assert rot["segredos"] and not any(s in pedidos[0] for s in rot["segredos"])


def test_uma_chamada_por_cena_e_outras_ideias(cena):
    pedir, pedidos, respostas, _ = cena
    respostas += [_json(QUATRO), _json(["Grito por Boran.", "Ofereço uma moeda a Oto."]), _json(QUATRO)]
    pedir()
    assert pedir()[0]["sugestoes"] == QUATRO and len(pedidos) == 1
    d, _ = pedir({"outras": True})
    assert d["sugestoes"][0] == "Grito por Boran." and "JÁ SUGERIDAS" in pedidos[1] and QUATRO[0] in pedidos[1]
    assert pedir()[0]["sugestoes"][0] == "Grito por Boran." and len(pedidos) == 2
    memory.campaign["conversation_history"] += [{"role": "user", "text": "Entro."}, {"role": "assistant", "text": "Oto sorri."}]
    pedir()
    assert len(pedidos) == 3 and "JÁ SUGERIDAS" not in pedidos[2]


def test_quando_a_ia_nem_e_chamada(cena):
    pedir, pedidos, _, sess = cena
    conversa = memory.campaign["conversation_history"]
    conversa[-1]["text"] = "Role um teste de Percepção (d20)."
    assert "dado" in pedir()[0]["aviso"]
    memory.campaign["combat_state"] = {"is_active": True}
    assert "tela de combate" in pedir()[0]["aviso"]
    memory.campaign["combat_state"] = {}
    conversa.append({"role": "user", "text": "Olho."})
    assert "aviso" in pedir()[0]
    import time
    sess["em_turno"] = time.time()
    assert pedir()[1] == 409 and not pedidos


def test_resposta_ruim_vira_um_erro_que_se_entende(cena):
    pedir, _, respostas, sess = cena
    respostas += ["não sei", _json(["Só uma."])]
    for _ in range(2):
        d, codigo = pedir()
        assert codigo == 502 and "sugestões" in d["error"], d
    assert not sess.get("sugestoes")


def test_limpar():
    sujas = ["1. Pergunto a **Oto** quem o mandou.", '"Examino as facas."', "/ficha", "examino as facas.", "x" * 300, 7, "",
             {"texto": "- Fecho a porta."}, "Corro.", "Espero.", "Sobra."]
    assert sugestoes.limpar({"sugestoes": sujas}) == ["Pergunto a Oto quem o mandou.", "Examino as facas.", "Fecho a porta.", "Corro."]
