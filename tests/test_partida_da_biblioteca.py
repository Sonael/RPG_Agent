"""
test_partida_da_biblioteca.py

O que uma missão rápida de verdade ("A Biblioteca que Engoliu o Arquivista",
17 turnos) mostrou de errado:

  1. dois lugares iguais no mapa, e a missão fora da ficha do lugar;
  2. a cena refeita por engano depois de cada luta;
  3. o d20 do jogador rolado pelo sistema, ou usado sem os modificadores;
  4. luta sem áreas no campo;
  5. recado do Mestre no chat do jogador;
  6. Surto de Ação usado antes de atacar não dava nada, Segunda Fôlego curava
     sem o nível e a Canção de Repouso era um botão de cura no meio da luta.
"""
import copy
import json
from types import SimpleNamespace

import pytest

from rpg import dado, locais, memory, rapida, tools, tools_dnd as td

from conftest import criar_ficha, iniciar_combate


def _hab(nome):
    """Como a ficha que o jogo cria a guarda."""
    return {"nome": nome, **td.CLASS_FEATURE_DESCS[nome]}


@pytest.fixture
def luta(povoar):
    povoar(criar_ficha("Bram", grupo=True, nivel=3, vida=10, vida_max=40,
                       habilidades=[_hab("Surto de Ação"), _hab("Segunda Fôlego")]),
           criar_ficha("Lyra", grupo=True, nivel=3, classe="bardo", carisma=16, inteligencia=14,
                       habilidades=[_hab("Canção de Repouso")]),
           criar_ficha("Zix", vida=200, ca=1))
    memory.campaign["dnd_mode"] = True
    iniciar_combate(["Bram", "Lyra", "Zix"])
    memory.campaign["combat_state"]["turn_economy"] = {
        "acao_usada": False, "bonus_usada": False, "movimento_usado": False}
    return memory.campaign


def _eco():
    return memory.campaign["combat_state"]["turn_economy"]


# ── Habilidades ───────────────────────────────────────────────────────────

def test_surto_antes_de_atacar_da_duas_acoes(luta):
    r = td.combat_action("ability", "Bram", ability="Surto de Ação")
    assert r["ok"] and "duas Ações" in r["message"] and _eco()["acao_extra"]
    assert td.combat_action("attack", "Bram", "Zix")["ok"]
    assert not _eco()["acao_usada"], "a segunda Ação tinha de entrar"
    assert td.combat_action("attack", "Bram", "Zix")["ok"]
    assert _eco()["acao_usada"]
    assert not td.combat_action("attack", "Bram", "Zix")["ok"]


def test_o_turno_espera_o_surto_de_quem_ja_gastou_tudo(luta):
    _eco()["bonus_usada"] = True
    td.combat_action("attack", "Bram", "Zix")
    cs = memory.campaign["combat_state"]
    assert cs["initiative_order"][cs["current_turn_index"]] == "Bram"
    assert td.combat_action("ability", "Bram", ability="Surto de Ação")["ok"]
    td.combat_action("attack", "Bram", "Zix")
    assert cs["initiative_order"][cs["current_turn_index"]] != "Bram", "sem mais nada a usar, a vez passa"


def test_segunda_folego_soma_o_nivel(luta, monkeypatch):
    monkeypatch.setattr(td.random, "randint", lambda a, b: 4)
    td.combat_action("ability", "Bram", ability="Segunda Fôlego")
    assert memory.campaign["characters"]["bram"]["sheet"]["vida_atual"] == 10 + 4 + 3


def test_cancao_de_repouso_e_do_descanso(luta, monkeypatch):
    assert not td.combat_action("ability", "Lyra", ability="Canção de Repouso")["ok"]
    memory.campaign["combat_state"]["is_active"] = False
    monkeypatch.setattr(td.random, "randint", lambda a, b: 4)
    s = memory.campaign["characters"]["bram"]["sheet"]
    r = td.use_hit_die("Bram", 1)
    assert "Canção de Repouso de Lyra" in r and s["vida_atual"] == 10 + (4 + 2) + 4
    # Uma vez por descanso: o segundo dado vem sem ela.
    assert "Canção" not in td.use_hit_die("Bram", 1) and s["vida_atual"] == 26


# ── Lugares ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("ordem", [(0, 1), (1, 0)])
def test_o_enfeite_entre_parenteses_nao_vira_outro_lugar(campanha, ordem):
    nomes = ["Interior do grimório", "Interior do grimório (margens de pergaminho)"]
    tools.save_location(nomes[ordem[0]], "Páginas vivas.")
    tools.update_world_state(current_location=nomes[ordem[0]])
    tools.save_location(nomes[ordem[1]], "Páginas vivas.")
    assert [v["name"] for v in memory.campaign["locations"].values()] == [nomes[0]]
    tools.update_world_state(current_location=nomes[ordem[1]])
    assert memory.campaign["current_location"] == nomes[0]


def test_comodo_entre_parenteses_fica_dentro(campanha):
    tools.save_location("Torre do Relógio", "Alta.")
    tools.save_location("Torre do Relógio (porão)", "Úmido.")
    porao = memory.campaign["locations"]["torre do relógio (porão)"]
    assert porao["dentro_de"] == "Torre do Relógio"


def test_a_missao_aparece_no_lugar_em_que_andou(campanha):
    for nome in ("Cais", "Farol"):
        tools.save_location(nome, "x")
    tools.update_world_state(current_location="Cais")
    tools.add_quest("Resgate", "Achar Tomé", "Falar com o credor; Trazer Tomé")
    tools.update_world_state(current_location="Farol")
    assert locais.missoes_daqui("Farol") == []
    tools.update_quest_objective("Resgate", "Trazer Tomé")
    assert [m["motivo"] for m in locais.missoes_daqui("Farol")] == ["andou"]
    assert locais.missoes_daqui("Cais") == [], "só aceita ali: não é de lá"


def test_missao_rapida_esta_onde_o_grupo_esta(campanha):
    for nome in ("Biblioteca", "Grimório"):
        tools.save_location(nome, "x")
    memory.campaign["quests"] = {"x": {"titulo": "X", "status": "ativa", "objetivos": [], "rapida": True}}
    tools.update_world_state(current_location="Grimório")
    assert locais.missoes_daqui("Grimório")[0]["motivo"] == "agora"
    assert locais.missoes_daqui("Biblioteca") == []


# ── A cena refeita por engano ─────────────────────────────────────────────

RECAP = ("[COMBATE RESOLVIDO NA TELA TÁTICA]\nDesfecho: VITÓRIA.\n\n— Eventos —\n[R1] Bram ataca Zix (10)\n\n"
         "— Estado final —\nBram [grupo]: vivo (10/40 HP)\nZix [inimigo]: morto (0/12 HP)")


def test_quem_caiu_na_luta_narrada_nao_e_morto_de_antes():
    import server
    assert server._mortos_da_luta_narrada(RECAP) == {"zix"}
    assert server._mortos_da_luta_narrada("Olho o corpo.\n— Estado final —\nZix [inimigo]: morto (0/12 HP)") == set()


def test_item_de_outro_turno_nao_e_cobrado_de_novo(campanha, povoar):
    import server
    povoar(criar_ficha("Lyra", grupo=True))
    td.add_item("Lyra", "Lâmina Rúnica de Vhar", 1, "+3 em ataque e dano")
    antes = server._itens_custom()
    td.add_item("Lyra", "Tocha", 1)
    assert server._check_itens_inventados({"add_item"}, antes) == []
    td.add_item("Lyra", "Broche Rúnico de Vhar", 1, "+3 em ataque e dano")
    (cobranca,) = server._check_itens_inventados({"add_item"}, antes)
    assert "Broche" in cobranca and "Lâmina" not in cobranca


# ── O dado ────────────────────────────────────────────────────────────────

PEDIDO = ("Com os olhos prateados, ela lê os fluxos de magia do portal.\n\n**Role um teste de Arcana (Inteligência) ou "
          "Investigação (Inteligência) — CD 14.** Diga-me o resultado do d20 de Lyra!")


def _ler(texto):
    import server
    return dado.ler_pedido(texto, server._PEDIU_O_DADO_RE.search(texto).start())


def _d20(n, total=None):
    return f"[DADO DO JOGADOR — rolado pelo sistema, não editável] 1d20: rolei {n}, total {total or n}"


def test_o_pedido_de_teste_abre_a_bandeja():
    import server
    for fala in (PEDIDO, "Role um teste de Furtividade, CD 12.", "Teste de Força. Diga-me o resultado."):
        assert server._PEDIU_O_DADO_RE.search(fala), fala


def test_o_pedido_diz_quem_o_que_e_quanto_soma(luta):
    p = _ler(PEDIDO)
    # Bardo tem Investigação e não Arcana, ou o contrário: vale a melhor.
    assert (p["quem"], p["cd"], p["resolve"]) == ("Lyra", 14, True)
    assert p["bonus"] == max(dado.bonus(memory.campaign["characters"]["lyra"], x, "inteligencia")
                             for x in ("arcana", "investigação"))


@pytest.mark.parametrize("texto, quem, resolve", [
    ("Bram, role um d20 de Atletismo, CD 12.", "Bram", True),
    ("Lyra, role o d20 de Persuasão, CD 12.", "Lyra", False),          # conversa: social_check
    ("Bram, role um d20 de salvaguarda de Destreza, CD 12.", "Bram", False),
    ("Bram e Lyra, role um d20 de Atletismo, CD 12.", "", False),      # de quem é?
    ("Role um d20 de Atletismo com Bram, depois Furtividade, CD 12.", "", False),   # dois testes
    ("Role o d20, Bram!", "", False),                                   # sem perícia nem CD
])
def test_pedido_que_o_motor_nao_resolve_fica_com_o_mestre(luta, texto, quem, resolve):
    p = _ler(texto)
    assert (p["quem"], p["resolve"]) == (quem, resolve)


def test_o_dado_do_jogador_recebe_os_modificadores(luta):
    p = _ler("Lyra, role um d20 de Investigação, CD 11.")
    r = dado.resolver(_d20(9), p)
    assert "d20=9 (rolado pelo jogador)" in r and f"**{9 + p['bonus']}**" in r and "SUCESSO" in r
    assert "JÁ RESOLVIDO" in dado.recado(r, p) and "make_skill_check" in dado.recado("", p)
    assert dado.resolver("Sigo em frente.", p) == "" and dado.resolver(_d20(9), None) == ""


def _chamar(nome, mensagem, **args):
    dado.ligar(mensagem)
    return dado.antes_da_ferramenta(SimpleNamespace(name=nome), args, None), args


def test_teste_de_heroi_sem_dado_e_recusado(luta):
    r, _ = _chamar("make_skill_check", "Leio o portal.", char_name="Lyra", attribute="inteligencia", difficulty=14)
    assert r["result"].startswith("[[llm]]") and "role um d20" in r["result"]
    # Número que o jogador não disse é inventado; o que ele disse, vale.
    assert _chamar("social_check", "Convenço ele.", char_name="Lyra", skill="persuasão", dc=12, player_roll=17)[0]
    assert _chamar("social_check", "tirei 17", char_name="Lyra", skill="persuasão", dc=12, player_roll=17)[0] is None
    # NPC é do sistema.
    assert _chamar("make_skill_check", "Leio.", char_name="Zix", attribute="destreza", difficulty=10)[0] is None


def test_o_dado_da_mesa_entra_na_ferramenta(luta):
    r, args = _chamar("make_skill_check", _d20(7), char_name="Lyra", attribute="inteligencia", difficulty=14)
    assert r is None and args["player_roll"] == 7
    # O mesmo teste de novo (correção) usa o mesmo dado; outro teste pede outro.
    outro = {"char_name": "Lyra", "attribute": "destreza", "difficulty": 10}
    ferramenta = SimpleNamespace(name="make_skill_check")
    assert dado.antes_da_ferramenta(ferramenta, args, None) is None
    assert "peça outro d20" in dado.antes_da_ferramenta(ferramenta, outro, None)["result"]
    # A salvaguarda recebe o total: o Mestre passava o d20 puro.
    r, args = _chamar("resolve_saving_throw", _d20(7), target_name="Lyra", attribute="carisma", dc=13,
                      player_roll=7, damage_if_fail=4)
    assert r is None and args["player_roll"] == 7 + 3 + 2


def test_dado_rolado_e_ignorado_e_cobrado(luta):
    import server
    p = _ler("Lyra, role o d20 de Persuasão, CD 12.")
    assert "player_roll=9" in server._check_dado_ignorado(_d20(9), p, {"save_event"})[0]
    assert server._check_dado_ignorado(_d20(9), p, {"social_check"}) == []
    assert server._check_dado_ignorado("Sigo.", p, set()) == []


def test_o_turno_do_dado_ja_chega_resolvido(luta, monkeypatch):
    """O chat inteiro: o pedido vai para a bandeja, e o dado volta com a conta
    feita, no cartão do jogador e na mensagem do Mestre."""
    import server
    from flask import g
    from google.genai import types
    mesa = {k: copy.deepcopy(luta[k]) for k in ("characters", "party", "dnd_mode")}
    memory.bind("u-dado", "Dado")
    memory.campaign.update(mesa, name="Dado")
    falas, recebidas = ["Lyra, role um d20 de Investigação, CD 11.", "Ela entende as runas."], []

    class _Runner:
        async def run_async(self, user_id, session_id, new_message):
            recebidas.append(new_message.parts[0].text)
            yield SimpleNamespace(usage_metadata=None, is_final_response=lambda: True,
                                  content=types.Content(role="model", parts=[types.Part(text=falas.pop(0))]))

    monkeypatch.setattr(server, "_verify_agent_response", lambda *a, **k: [])
    server.get_loop()
    server._sessions["u-dado"] = {"runner": _Runner(), "model_id": "x",
                                  "adk_user": "u-dado", "adk_session": "s"}

    def falar(texto):
        with server.app.test_request_context("/api/chat", method="POST", json={"message": texto}):
            g.user_id = "u-dado"
            corpo = "".join(server.chat.__wrapped__().response)
        return [json.loads(x[6:]) for x in corpo.split("\n\n") if x.startswith("data: ")]

    try:
        (pedido,) = [e for e in falar("Leio as runas.") if e["type"] == "pede_dado"]
        assert pedido["quem"] == "Lyra" and pedido["teste"] == "Investigação" and pedido["cd"] == 11
        (cartao,) = [e for e in falar(_d20(9)) if e["type"] == "tool_result"]
        assert cartao["tool_name"] == "make_skill_check" and "SUCESSO" in cartao["content"]
        assert "JÁ RESOLVIDO" in recebidas[1]
        # O histórico guarda só o que o jogador mandou.
        assert "RESOLVIDO" not in memory.campaign["conversation_history"][-2]["text"]
    finally:
        server._sessions.pop("u-dado", None)


# ── O campo de batalha ────────────────────────────────────────────────────

def test_luta_sem_areas_ganha_as_de_sempre(luta):
    cs = memory.campaign["combat_state"]
    cs.update(zonas=[], round=1, agiram=[])
    assert td.dividir_o_campo_se_faltou()
    assert len(cs["zonas"]) >= 4 and cs["ligas"] and cs["objetos"] and td._zona_de("Bram") != td._zona_de("Zix")
    assert not td.dividir_o_campo_se_faltou(), "as do Mestre (ou estas) ficam"
    cs.update(zonas=[], campo_completo=False, round=2)
    assert not td.dividir_o_campo_se_faltou(), "no meio da luta, não"


# ── Recado de Mestre no chat ──────────────────────────────────────────────

def test_o_jogador_nao_le_a_conferencia_do_saque(campanha, povoar):
    import server
    from rpg import saque
    povoar(criar_ficha("Lyra", grupo=True))
    r = saque.offer_loot("Lâmina Rúnica de Vhar:1:+3 em ataque e dano", source="Zix")
    visto = server._resultado_para_a_tela("offer_loot", r)
    for jargao in ("add_item", "SAQUE RESOLVIDO", "motor", "SRD"):
        assert jargao not in visto, visto
    assert "Lâmina Rúnica" in visto and "add_item" in r
    r = td.add_item("Lyra", "Broche Rúnico de Vhar", 1, "+3 em ataque e dano")
    visto = server._resultado_para_a_tela("add_item", r)
    assert "Broche" in visto and "SRD" not in visto and "[[" not in visto


# ── O roteiro e o fim da missão rápida ────────────────────────────────────

def test_o_roteiro_chega_limpo():
    r = rapida.limpar_roteiro({
        "local": {"nome": "Grande Biblioteca (ala norte)"}, "verdade": "(mestre) O livro tem fome.",
        "etapas": [{"objetivo": "Entrar", "lugar": "Interior do grimório (margens de pergaminho)",
                    "acontece": "(mestre) Zix foge."}, {"objetivo": "Sair", "lugar": "Saguão"}],
        "segredos": ["(mestre) O diabrete era bibliotecário.", "Mestre Aldo mentiu."],
        "grupo": [{"nome": "Lyra"}]}, "curta", False)
    assert r["local"]["nome"] == "Grande Biblioteca" and r["etapas"][0]["lugar"] == "Interior do grimório"
    assert r["verdade"] == "O livro tem fome." and r["etapas"][0]["acontece"] == "Zix foge."
    assert r["segredos"] == ["O diabrete era bibliotecário", "Mestre Aldo mentiu"]
