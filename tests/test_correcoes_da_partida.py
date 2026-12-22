"""
test_correcoes_da_partida.py

O que uma partida de verdade mostrou, uma falha por bloco:

  • o bestiário ficou vazio depois de uma luta inteira contra goblins;
  • a luta começou a ser jogada antes de o campo ser dividido, e o goblin deu o
    primeiro golpe de perto para só depois ir parar longe;
  • o grupo executou o goblin que tinha prendido, e ele continuou vivo;
  • recarregar a página no meio da história mandava a abertura de novo;
  • não havia como pedir outro texto sem rolar o dado de novo.
"""
import json

import pytest

from rpg import bestiario, decisao, epilogo, fichas, memory, tools, tools_dnd as td

USUARIO = "u-partida"


@pytest.fixture
def mesa(monkeypatch):
    memory.bind(USUARIO, "Partida")
    memory.reset_campaign()
    c = memory.campaign
    c.update(name="Partida", campaign_type="fantasia", dnd_mode=True, protagonist="Valéria", current_location="Clareira")
    td.create_character_sheet("Valéria", "guerreiro", "humano", 16, 14, 14, 10, 12, 10)
    c["party"] = [{"name": "Valéria", "role": "guerreira"}]
    yield c
    memory.unbind(USUARIO)


def _goblins(n=2):
    nomes = [f"Goblin Batedor {i + 1}" for i in range(n)]
    for nome in nomes:
        tools.save_character(nome, "Small humanoid (goblinoid) — CR 1/4.")
        fichas.dar(_char(nome))
    return nomes


def _char(nome):
    return memory.campaign["characters"][memory.char_key(nome)]


# ── o bestiário ───────────────────────────────────────────────────────────

def test_a_luta_escreve_no_bestiario_sozinha(mesa):
    nomes = _goblins()
    td.roll_initiative(", ".join(["Valéria", *nomes]))
    p = bestiario.visiveis()
    assert [(c["nome"], c["encontros"], c["derrotadas"]) for c in p] == [("Goblin Batedor", 1, 0)]
    assert p[0]["tipo"] == "humanoide" and "CR" not in p[0]["descricao"]
    assert bestiario.paginas_novas() == ["Goblin Batedor"] and bestiario.paginas_novas() == []

    td._log_combat_event("attack_miss", nomes[0], "Valéria", msg=f"{nomes[0]} → Valéria (scimitar): d20=2 +4 = 6 vs CA 19 • ERROU")
    td._marcar_descoberta(_char(nomes[0])["sheet"], "vulnerabilidades", "fire")
    for n in nomes:
        td.modify_hp(n, -99)
    td.end_combat()
    p = bestiario.visiveis()[0]
    assert (p["encontros"], p["derrotadas"]) == (1, 2)
    assert "Luta com: Cimitarra" in json.dumps(p, ensure_ascii=False)
    assert "Sofre mais com: fogo" in json.dumps(p, ensure_ascii=False)


def test_o_mestre_completa_a_pagina_sem_contar_de_novo(mesa):
    nomes = _goblins()
    td.roll_initiative(", ".join(["Valéria", *nomes]))
    tools.registrar_criatura("Goblins Batedores", "Pequenos, verdes e covardes.", derrotada=True)
    p = bestiario.visiveis()
    assert len(p) == 1 and p[0]["descricao"] == "Pequenos, verdes e covardes."
    assert (p[0]["encontros"], p[0]["derrotadas"]) == (1, 0)
    # Sem luta por perto, ele volta a contar.
    memory.campaign["bestiario"][next(iter(memory.campaign["bestiario"]))]["luta"] = -5
    tools.registrar_criatura("Goblin Batedor", derrotada=True)
    assert bestiario.visiveis()[0]["encontros"] == 2 and bestiario.visiveis()[0]["derrotadas"] == 1


def test_gente_da_historia_nao_vira_bicho(mesa):
    tools.save_character("Barão Vael", "Senhor de Vaelmoor.")
    td.roll_initiative("Valéria, Barão Vael")
    assert bestiario.visiveis() == []


def test_a_campanha_de_antes_ganha_as_paginas_que_faltaram(mesa):
    from rpg import mundo
    nomes = _goblins()
    _char(nomes[0])["status"], _char(nomes[1])["status"] = "estabilizado", "morto"
    mundo.estado()
    mundo.estado()
    assert [(c["nome"], c["encontros"], c["derrotadas"]) for c in bestiario.visiveis()] == [("Goblin Batedor", 1, 2)]


# ── o campo antes do primeiro golpe ───────────────────────────────────────

def test_o_campo_descrito_antes_de_rolar_vale_na_luta(mesa):
    nomes = _goblins()
    assert "Agora chame roll_initiative" in td.set_battlefield("Clareira, Moita, Nevoeiro")
    td.roll_initiative(", ".join(["Valéria", *nomes]))
    cs = memory.campaign["combat_state"]
    assert cs["zonas"] == ["Clareira", "Moita", "Nevoeiro"] and "campo_preparado" not in cs
    assert td._zona_de("Valéria") == "Clareira" and td._zona_de(nomes[0]) == "Nevoeiro"


def test_o_campo_de_outra_luta_nao_sobra_nesta(mesa):
    nomes = _goblins()
    td.roll_initiative(", ".join(["Valéria", *nomes]))
    td.set_battlefield("Ponte, Rio")
    td.end_combat()
    td.set_battlefield("Beco, Telhado")
    memory.avancar_turno()                       # era de uma luta que não veio
    td.roll_initiative(", ".join(["Valéria", *nomes]))
    assert not memory.campaign["combat_state"].get("zonas")


def _sessao(runner=None, **extra):
    import server
    server.get_loop()
    server._sessions[USUARIO] = {"runner": runner, "model_id": "gemini-3-flash", "adk_user": USUARIO, "adk_session": "s",
                                 "campanha": "Partida", "chave_google": "k", **extra}
    return server._sessions[USUARIO]


def _rota(funcao, corpo=None, caminho="/x"):
    import server
    from flask import g
    with server.app.test_request_context(caminho, method="POST", json=corpo or {}):
        g.user_id = USUARIO
        r = funcao.__wrapped__()
        r, codigo = r if isinstance(r, tuple) else (r, 200)
        return r.get_json(), codigo


class _Evento:
    usage_metadata = None

    def __init__(self, texto):
        from google.genai import types
        self.content = types.Content(role="model", parts=[types.Part(text=texto)])

    def is_final_response(self):
        return True


@pytest.fixture
def servidor(mesa, monkeypatch):
    import server
    monkeypatch.setattr(server, "_verify_agent_response", lambda *a, **k: [])
    monkeypatch.setattr(decisao, "missoes", lambda *a, **k: None)
    server._rate_buckets.clear()
    yield server
    server._sessions.pop(USUARIO, None)


def test_a_luta_so_e_jogada_quando_o_mestre_termina_de_falar(servidor, mesa):
    """A tela lê o estado a cada ferramenta: no meio da resposta que abriu a
    luta, o inimigo já atacava."""
    nomes = _goblins()
    vistos = []

    class _Runner:
        async def run_async(self, user_id, session_id, new_message):
            td.roll_initiative(", ".join(["Valéria", *nomes]))
            vistos.append(_rota(servidor.combat_state_route)[0]["montando"])
            vistos.append(_rota(servidor.combat_action_route, {"action": "enemy"})[0])
            yield _Evento("Os goblins saltam da moita.")

    _sessao(_Runner())
    corpo = _conversar(servidor, "avanço")
    assert vistos, corpo[-600:]
    assert vistos[0] is True and vistos[1]["ok"] is False and "arrumando o campo" in vistos[1]["message"]
    cs = memory.campaign["combat_state"]
    assert cs["is_active"] and len(cs["zonas"]) >= 2 and not any(e["type"].startswith("attack") for e in cs["log"])
    assert _rota(servidor.combat_state_route)[0]["montando"] is False
    avisos = [json.loads(l[6:]).get("content") for l in corpo.splitlines() if l.startswith("data: ")]
    assert "Nova página no bestiário: Goblin Batedor." in avisos


def _conversar(server, mensagem, **corpo):
    from flask import g
    with server.app.test_request_context("/api/chat", method="POST", json={"message": mensagem, **corpo}):
        g.user_id = USUARIO
        r = server.chat.__wrapped__()
        return r if isinstance(r, tuple) else "".join(r.response)


# ── o goblin executado ────────────────────────────────────────────────────

def _um_preso():
    """O 1 nocauteado e amarrado, o 2 morto: a partida de verdade."""
    nomes = _goblins()
    _char(nomes[0])["status"] = "estabilizado"
    _char(nomes[0])["sheet"]["vida_atual"] = 0
    _char(nomes[1])["status"] = "morto"
    _char(nomes[1])["sheet"]["vida_atual"] = 0
    return nomes


CENA = "Valéria ergue a lâmina e, num golpe limpo, encerra a vida do batedor."


def test_o_preso_citado_pela_especie_entra_na_pergunta(servidor, mesa, monkeypatch):
    um, dois = _um_preso()
    pedidos = {}

    def perguntar(texto, chave, perguntas, prazo):
        pedidos.update(perguntas)
        return {k: (0.97 if k.startswith("morreu") else 0.02) for k in perguntas}
    monkeypatch.undo()
    monkeypatch.setattr(decisao, "_perguntar", perguntar)
    sem_nome = servidor._sem_nome_a_conferir(CENA, "faça isso, Valéria, acabe com ele")
    assert list(sem_nome) == [um] and 'como "o batedor"' in sem_nome[um] and "único dessa espécie" in sem_nome[um]
    r = decisao.missoes("acabe com ele", CENA, "k", [], nova=False, pessoas=[], vivos=servidor._vivos_a_conferir([], sem_nome), como=sem_nome)
    assert r["morreram"] == [um]
    assert any('como "o batedor"' in str(p) for p in pedidos.values())
    assert epilogo.registrar_morte(um) and _char(um)["status"] == "morto"


def test_o_morto_nao_leva_a_culpa_do_irmao_vivo(servidor, mesa):
    """Três turnos foram refeitos porque "o Goblin Batedor 2 está morto", e quem
    falava era o 1."""
    um, dois = _um_preso()
    assert servidor._morto_confundido(dois, "O batedor cospe sangue e ri.")
    assert not servidor._morto_confundido(dois, "O Goblin Batedor 2 se levanta.")
    _char(um)["status"] = "morto"
    assert not servidor._morto_confundido(dois, "O batedor cospe sangue e ri.")


def test_na_luta_e_no_grupo_nao_se_pergunta(servidor, mesa):
    um, _ = _um_preso()
    assert servidor._sem_nome_a_conferir(CENA, "[COMBATE RESOLVIDO] ...") == {}
    memory.campaign["combat_state"] = {"is_active": True}
    assert servidor._sem_nome_a_conferir(CENA, "x") == {}


def test_varios_vivos_e_soltos_nao_entram(mesa):
    _goblins(3)
    assert epilogo.citados_sem_nome(CENA) == {}


def test_o_mestre_chama_o_preso_pela_especie(mesa):
    um, _ = _um_preso()
    assert "não encontrado" not in tools.update_character_status("Goblin Batedor", "morto")
    assert _char(um)["status"] == "morto"


# ── recarregar a página ───────────────────────────────────────────────────

def test_recarregar_nao_abre_a_historia_de_novo(servidor, mesa):
    import server

    class _Runner:
        async def run_async(self, user_id, session_id, new_message):
            yield _Evento("A neblina cobre a clareira.")

    def atual():
        with server.app.test_request_context("/api/session/atual?campanha=Partida"):
            from flask import g
            g.user_id = USUARIO
            return server.session_atual.__wrapped__().get_json()

    assert atual() == {"aberta": False}
    _sessao(_Runner())
    assert atual()["aberta"] and not atual()["abriu"]
    corpo = _conversar(server, "Esta é uma campanha NOVA. Comece narrando.", registrar=False)
    d = atual()
    assert d["abriu"] and not d["em_turno"]
    # A abertura entrou na conversa: é a primeira cena da história.
    assert [(m["role"], m["text"]) for m in d["conversation_history"]] == [("assistant", "A neblina cobre a clareira.")]
    assert '"reescrever": true' in corpo
    # A saudação de quem retoma a campanha, não.
    corpo = _conversar(server, "Estamos retomando.", registrar=False)
    assert len(atual()["conversation_history"]) == 1
    server._sessions[USUARIO]["campanha"] = "Outra"
    assert atual() == {"aberta": False}


def test_a_resposta_termina_mesmo_que_a_pagina_feche(servidor, mesa):
    import server
    from flask import g

    class _Runner:
        async def run_async(self, user_id, session_id, new_message):
            tools.save_event("A ponte caiu", "", "", "")
            yield _Evento("A ponte desaba atrás de vocês.")

    sess = _sessao(_Runner())
    with server.app.test_request_context("/api/chat", method="POST", json={"message": "corro"}):
        g.user_id = USUARIO
        fluxo = iter(server.chat.__wrapped__().response)
        next(fluxo)
        assert server._em_turno(sess)
        # Enquanto isso, um segundo pedido não atropela o primeiro.
        assert _rota(server.chat, {"message": "e eu?"})[1] == 409
        fluxo.close()                            # o navegador foi embora
    assert not server._em_turno(sess)
    assert [m["text"] for m in memory.campaign["conversation_history"]] == ["corro", "A ponte desaba atrás de vocês."]


# ── reescrever só o texto ─────────────────────────────────────────────────

@pytest.fixture
def falada(servidor, mesa, monkeypatch):
    memory.campaign["conversation_history"] = [
        {"role": "assistant", "text": "A vila dorme."}, {"role": "user", "text": "Abro a porta."},
        {"role": "assistant", "text": "A porta range. **Oto** espera, com 3 facas.", "ferramentas": ["x"]}]
    pedidos, respostas, trocas = [], [], []
    monkeypatch.setattr(servidor, "_texto_do_modelo", lambda m, p, k: pedidos.append(p) or respostas.pop(0))
    monkeypatch.setattr(servidor.database, "trocar_ultima_fala", lambda u, n, a, d: trocas.append((a["text"], d["text"])), raising=False)
    sess = _sessao()
    return servidor, sess, pedidos, respostas, trocas


def test_reescrever_troca_so_o_texto(falada):
    server, sess, pedidos, respostas, trocas = falada
    antes = {k: v for k, v in json.loads(json.dumps(dict(memory.campaign))).items() if k != "conversation_history"}
    respostas.append("Range a porta; três facas, e **Oto** atrás delas.")
    d, codigo = _rota(server.reescrever_fala, {"pedido": "mais curto"})
    assert codigo == 200 and d["texto"].startswith("Range a porta")
    conversa = memory.campaign["conversation_history"]
    assert len(conversa) == 3 and conversa[-1] == {"role": "assistant", "text": d["texto"], "ferramentas": ["x"]}
    depois = {k: v for k, v in json.loads(json.dumps(dict(memory.campaign))).items() if k != "conversation_history"}
    assert depois == antes, "nada além do texto mudou"
    p = pedidos[0]
    assert "mais curto" in p and "Abro a porta." in p and "3 facas" in p and "O QUE NÃO PODE MUDAR" in p
    assert trocas == [("A porta range. **Oto** espera, com 3 facas.", d["texto"])]

    volta, _ = _rota(server.reescrever_fala, {"voltar": True})
    assert volta["texto"] == "A porta range. **Oto** espera, com 3 facas." and len(pedidos) == 1


def test_o_mestre_fica_sabendo_do_texto_novo(falada):
    server, sess, _, respostas, _ = falada
    respostas.append("Outra porta, o mesmo Oto.")
    _rota(server.reescrever_fala)
    ouvidas = []

    class _Runner:
        async def run_async(self, user_id, session_id, new_message):
            ouvidas.append(new_message.parts[0].text)
            yield _Evento("Oto sorri.")
    sess["runner"] = _Runner()
    _conversar(server, "Falo com ele.")
    _conversar(server, "Repito.")
    assert "Outra porta, o mesmo Oto." in ouvidas[0] and "REESCRITA" in ouvidas[0] and "REESCRITA" not in ouvidas[1]
    assert memory.campaign["conversation_history"][-4]["text"] == "Falo com ele."


def test_reescrever_nao_tira_nem_poe_o_pedido_de_dado(falada):
    server, _, _, respostas, _ = falada
    respostas += ["A porta geme. Role um teste de Percepção, CD 12.", "", "```\nA porta geme.\n```"]
    for _ in range(2):
        d, codigo = _rota(server.reescrever_fala)
        assert codigo == 502 and "ficou" in d["error"]
    assert _rota(server.reescrever_fala)[0]["texto"] == "A porta geme."


def test_quando_nao_da_para_reescrever(falada):
    import time
    server, sess, pedidos, respostas, _ = falada
    sess["em_turno"] = time.time()
    assert _rota(server.reescrever_fala)[1] == 409
    sess["em_turno"] = 0
    assert _rota(server.reescrever_fala, {"voltar": True})[1] == 409
    memory.campaign["conversation_history"].append({"role": "user", "text": "Saio."})
    assert _rota(server.reescrever_fala)[1] == 409
    memory.campaign["conversation_history"] = []
    assert _rota(server.reescrever_fala)[1] == 409 and not pedidos


# ── o que ia para o Mestre e aparecia para quem joga ──────────────────────

def test_consulta_do_mestre_nao_vai_para_a_conversa(servidor, mesa):
    """A ficha inteira, com a mochila, apareceu no meio da cena."""
    ficha = td.get_character_sheet("Valéria")
    assert "Inventário" in ficha
    for nome in ("get_character_sheet", "list_inventory", "ver_segredos", "ver_mundo", "get_scene_context"):
        assert servidor._resultado_para_a_tela(nome, ficha) == ""
    assert servidor._resultado_para_a_tela("make_skill_check", "Sucesso!") == "Sucesso!"


def test_o_recado_ao_mestre_nao_aparece_no_cartao(servidor, mesa):
    from rpg import eco
    cru = ("Lyra usa Detectar Magia!\n   Custo: 0 mana | Mana restante: 14/14\n   Lyra mantém a concentração em Detectar Magia."
           "\n   Sem regra no motor para Detectar Magia: o Mestre narra o efeito.\n   Maga (CD 13): falhou."
           "\n   (Mestre: decida o efeito pela descrição, pelo resultado do teste (se houve) e pelo que o jogador pediu.)\nDia 1, 08h10")
    assert servidor._resultado_para_a_tela("use_ability", cru) == (
        "Lyra usa Detectar Magia!\n   Custo: 0 mana | Mana restante: 14/14\n   Lyra mantém a concentração em Detectar Magia."
        "\n   Maga (CD 13): falhou.\nDia 1, 08h10")
    assert eco.para_o_jogador("O Mestre (de armas) chegou.") == "O Mestre (de armas) chegou."


def test_o_registro_da_luta_tambem_sai_limpo(mesa):
    nomes = _goblins()
    td.roll_initiative(", ".join(["Valéria", *nomes]))
    td._log_combat_event("ability", "Valéria", msg="Valéria usa Luz! (Mestre: narre a luz da aura.)")
    assert td.combat_snapshot()["log"][-1]["msg"] == "Valéria usa Luz!"
    assert "(Mestre:" in memory.campaign["combat_state"]["log"][-1]["msg"], "o Mestre continua a ler"


def test_a_luta_da_missao_conta_quando_comeca(mesa, monkeypatch):
    """O resultado dizia "0 combates" depois da luta com a Matriarca."""
    from rpg import rapida
    lutas = []
    monkeypatch.setattr(rapida, "comecou_a_luta", lambda: lutas.append(1))
    nomes = _goblins()
    td.roll_initiative(", ".join(["Valéria", *nomes]))
    td.roll_initiative(", ".join(["Valéria", *nomes]))      # a mesma luta
    assert lutas == [1]
