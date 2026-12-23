"""
test_campo_de_batalha.py
O campo de batalha como mapa: caminhos, tipos de lugar e os campos prontos
(rpg/campo.py).

O que não pode quebrar: uma luta sem caminhos é a fila de sempre, e nada que o
motor recusa gasta o turno do jogador.
"""
import inspect

import pytest

from rpg import campo, memory, tools_dnd as td

from conftest import criar_ficha, iniciar_combate

TAVERNA = dict(zones="Entrada, Salão, Mezanino, Cozinha, Balcão",
               links="Entrada-Salão, Salão-Mezanino, Salão-Balcão, Balcão-Cozinha, Mezanino-Cozinha",
               features="Mezanino: alto")
PONTE = dict(zones="Estrada, Ponte, Rio, Margem", links="Estrada-Ponte, Estrada-Rio, Ponte-Margem, Rio-Margem",
             features="Ponte: estreito; Rio: difícil")


@pytest.fixture
def luta(povoar):
    def montar(campo_=None, onde=None, vez="Aria"):
        povoar(criar_ficha("Aria", grupo=True, vida=40, ca=12, arma="espada longa"),
               criar_ficha("Bran", grupo=True, vida=40, ca=12, arma="arco curto"),
               criar_ficha("Goblin", vida=40, ca=12, arma="cimitarra"),
               criar_ficha("Arqueiro", vida=40, ca=12, arma="arco curto"))
        ordem = ["Aria", "Bran", "Goblin", "Arqueiro"]
        iniciar_combate(ordem, indice=ordem.index(vez))
        if campo_:
            td.set_battlefield(**campo_)
        for nome, zona in (onde or {}).items():
            td._por_zona(nome, zona)
        cs = memory.campaign["combat_state"]
        cs.pop("veio_de", None)
        cs["turn_economy"] = {"acao_usada": False, "bonus_usada": False, "movimento_usado": False}
        return cs
    return montar


# ── Os caminhos ─────────────────────────────────────────────────────────────

def test_sem_caminhos_e_a_fila_de_sempre(luta):
    luta(dict(zones="Portão, Pátio, Sacada"))
    assert campo.vizinhas("Pátio") == ["Portão", "Sacada"]
    assert td._distancia("Aria", "Goblin") == 2
    assert campo.para_longe("Pátio") == "Sacada" and campo.para_longe("Sacada") == "Pátio"
    assert campo.para_longe("Pátio", "Sacada") == "Portão"


def test_a_distancia_e_o_menor_caminho(luta):
    luta(TAVERNA)
    assert campo.passos("Entrada", "Balcão") == 2 and campo.passos("Entrada", "Cozinha") == 3
    assert campo.vizinhas("Mezanino") == ["Salão", "Cozinha"]
    assert campo.ate("Entrada", 1) == ["Salão"]


@pytest.mark.parametrize("texto", [
    "Entrada-Salão, Salão-Mezanino-Cozinha", "Entrada - Salão; Salão -> Mezanino; Mezanino: Cozinha",
    "Salão: Entrada, Mezanino; Cozinha: Mezanino", "entrada–salao, mezanino–salao, cozinha com mezanino",
])
def test_le_os_caminhos_como_o_mestre_escrever(texto):
    zonas = ["Entrada", "Salão", "Mezanino", "Cozinha"]
    pares, avisos = campo.ler_ligas(texto, zonas)
    assert {frozenset(p) for p in pares} == {frozenset(p) for p in
                                            [("Entrada", "Salão"), ("Salão", "Mezanino"), ("Mezanino", "Cozinha")]}
    assert not avisos


def test_lugar_solto_ganha_caminho_e_o_mestre_e_avisado(luta):
    luta()
    r = td.set_battlefield("Entrada, Salão, Porão", links="Entrada-Salão")
    assert "Porão estava sem caminho" in r
    assert campo.passos("Entrada", "Porão") == 2


def test_nome_dentro_de_outro_nome_nao_se_confunde():
    pares, _ = campo.ler_ligas("Torre-Torre velha", ["Torre", "Torre velha"])
    assert pares == [("Torre", "Torre velha")]


# ── O tipo do lugar ─────────────────────────────────────────────────────────

def test_sair_de_terreno_dificil_custa_mais(luta):
    luta(PONTE, {"Aria": "Rio", "Goblin": "Margem", "Arqueiro": "Margem"})
    assert campo.custo("Aria", "Estrada") == 2 and campo.custo("Bran", "Rio") == 1
    r = td.combat_action("move", "Aria", "Estrada")
    assert not r["ok"] and "terreno difícil" in r["message"]
    assert not memory.campaign["combat_state"]["turn_economy"]["movimento_usado"]
    r = td.combat_action("move", "Aria", "Estrada", weapon="dash")
    assert r["ok"] and td._zona_de("Aria") == "Estrada"
    assert memory.campaign["combat_state"]["turn_economy"]["acao_usada"]


def test_o_inimigo_fecha_a_passagem_estreita(luta):
    luta(PONTE, {"Aria": "Estrada", "Goblin": "Ponte", "Arqueiro": "Margem"})
    rotas = campo.rotas("Aria")
    assert rotas["Ponte"]["custo"] == 1
    assert rotas["Margem"]["custo"] == 3, "pela ponte não passa; pelo rio, sim"
    td._por_zona("Aria", "Ponte")
    rotas = campo.rotas("Aria")
    assert rotas["Margem"]["fechado"] and "Goblin fecha a passagem" in rotas["Margem"]["motivo"]
    assert rotas["Estrada"]["custo"] == 1, "voltar por onde veio, sempre"
    r = td.combat_action("move", "Aria", "Margem", weapon="dash")
    assert not r["ok"] and "Goblin fecha a passagem" in r["message"] and td._zona_de("Aria") == "Ponte"
    # Quem entrou pelo outro lado volta pelo outro lado.
    td._por_zona("Bran", "Margem")
    td._por_zona("Bran", "Ponte")
    assert campo.rotas("Bran")["Margem"]["custo"] == 1 and campo.rotas("Bran")["Estrada"]["fechado"]


def test_inimigo_caido_nao_fecha_nada(luta):
    luta(PONTE, {"Aria": "Ponte", "Goblin": "Ponte"})
    g = memory.campaign["characters"]["goblin"]
    g["status"], g["sheet"]["vida_atual"] = "morto", 0
    assert campo.custo("Aria", "Margem") == 1


def test_do_alto_se_atira_com_vantagem(luta):
    luta(TAVERNA, {"Bran": "Mezanino", "Goblin": "Salão", "Arqueiro": "Cozinha"}, vez="Bran")
    assert "do alto (Mezanino)" in td.attack_roll("Bran", "Goblin", "arco curto", 6)
    td._por_zona("Bran", "Entrada")
    assert "do alto" not in td.attack_roll("Bran", "Goblin", "arco curto", 6, _skip_turn_check=True)
    # Alto contra alto não vale.
    td._por_zona("Bran", "Mezanino"), td._por_zona("Goblin", "Mezanino")
    assert not campo.do_alto("Bran", "Goblin")


def test_quem_comeca_escondido_esta_escondido(luta):
    luta(dict(zones="Trilha, Mata, Clareira", links="Trilha-Clareira, Trilha-Mata", features="Mata: escondido",
              positions="Arqueiro: Mata"))
    conds = lambda n: [c["nome"] for c in memory.campaign["characters"][n]["sheet"]["condicoes"]]
    assert "Escondido" in conds("arqueiro") and "Escondido" not in conds("goblin")


def test_posicoes_dos_dois_jeitos():
    zonas, gente = ["Trilha", "Mata"], ["Goblin 1", "Goblin 2", "Aria"]
    assert campo.ler_posicoes("Goblin 1: Mata; Mata: Goblin 2, Fulano", zonas, gente) == {"Goblin 1": "Mata", "Goblin 2": "Mata"}


# ── O inimigo no mapa ───────────────────────────────────────────────────────

def test_o_inimigo_vem_pelo_caminho_mais_curto(luta):
    luta(TAVERNA, {"Aria": "Mezanino", "Bran": "Mezanino", "Goblin": "Entrada", "Arqueiro": "Balcão"}, vez="Goblin")
    td.execute_npc_turn("Goblin")
    assert td._zona_de("Goblin") == "Mezanino", "Entrada, Salão, Mezanino: dois passos, na Disparada"


def test_o_inimigo_sem_caminho_passa_a_vez_e_a_luta_anda(luta):
    luta(dict(zones="Sala, Corredor, Cofre", links="Sala-Corredor, Corredor-Cofre", features="Corredor: estreito"),
         {"Aria": "Cofre", "Bran": "Corredor", "Goblin": "Sala", "Arqueiro": "Sala"}, vez="Goblin")
    memory.campaign["characters"]["bran"]["status"] = "vivo"
    td.execute_npc_turn("Goblin")
    assert memory.campaign["combat_state"]["current_turn_index"] != 2


# ── O campo que o Mestre não descreveu ──────────────────────────────────────

@pytest.mark.parametrize("lugar,cena", [
    ("Taverna do Javali", "taverna"), ("Ponte de Corvomonte", "ponte"), ("Mata das Sombras", "floresta"),
    ("Cripta de Vhar", "masmorra"), ("Estação Orbital Kepler", "nave"), ("Vila de Oakhaven", "rua"),
    ("Pântano Negro", "pantano"), ("Convés do Albatroz", "navio"),
])
def test_o_campo_pronto_combina_com_o_lugar(luta, lugar, cena):
    cs = luta()
    memory.campaign["current_location"] = lugar
    assert td.dividir_o_campo_se_faltou()
    assert cs["cena"] == cena and len(cs["zonas"]) >= 5
    assert td._zona_de("Aria") == cs["zonas"][0] and td._zona_de("Goblin") == cs["zonas"][-1]
    assert campo.tipo_de(td._zona_de("Arqueiro")) == "alto", "quem atira começa no alto"
    assert not td.dividir_o_campo_se_faltou(), "uma vez só"


def test_so_os_nomes_e_o_motor_completa(luta):
    cs = luta(dict(zones="Rua, Salão, Sacada, Porão", description="calçada; mesas e um lustre; ; barris"))
    assert td.dividir_o_campo_se_faltou()
    assert cs["tipos"] == {"Sacada": "alto"}
    assert ["Salão", "Porão"] in cs["ligas"], "quatro em fila ganham um atalho"


def test_o_que_o_mestre_disse_fica(luta):
    cs = luta(TAVERNA)
    antes = (cs["ligas"], cs["tipos"])
    td.dividir_o_campo_se_faltou()
    assert antes == (cs["ligas"], cs["tipos"])


def test_no_meio_da_luta_o_campo_nao_muda(luta):
    cs = luta(dict(zones="A sala, O corredor, O pátio, A torre"))
    cs["agiram"] = ["Aria"]
    assert not td.dividir_o_campo_se_faltou() and "ligas" not in cs


def test_uma_luta_nao_herda_o_campo_da_outra(luta):
    cs = luta(TAVERNA)
    cs["is_active"] = False
    td.roll_initiative("Aria, Goblin")
    cs = memory.campaign["combat_state"]
    assert not any(cs.get(k) for k in campo.CHAVES)


def test_campo_dito_antes_da_iniciativa_vale_inteiro(luta):
    cs = luta()
    cs["is_active"] = False
    td.set_battlefield(**TAVERNA, positions="Goblin: Cozinha")
    td.roll_initiative("Aria, Goblin")
    cs = memory.campaign["combat_state"]
    assert len(cs["ligas"]) == 5 and cs["tipos"] == {"Mezanino": "alto"} and td._zona_de("Goblin") == "Cozinha"


@pytest.mark.parametrize("cena", list(campo.PRONTOS))
def test_todo_campo_pronto_esta_inteiro(cena):
    _, zonas, descs, links, tipos, atirador = campo.PRONTOS[cena]
    zs = [z.strip() for z in zonas.split(",")]
    pares, avisos = campo.ler_ligas(links, zs)
    assert not avisos and len(descs.split(";")) == len(zs) <= 6
    assert campo._distancias(zs, pares, zs[0])[zs[-1]] == 2, "nem colado, nem três turnos andando"
    assert campo.ler_tipos(tipos, zs).get(atirador) == "alto"
    assert cena in campo._ORDEM


def test_o_campo_nao_tem_objetos(luta):
    """Mesa, lustre e fogueira para usar no mapa saíram a pedido do jogador. Uma
    luta aberta antes disso ainda traz a lista gravada, e segue sem ela."""
    cs = luta(TAVERNA)
    cs["objetos"] = [{"id": "lustre", "nome": "Lustre", "tipo": "derruba", "zona": "Salão"}]
    assert "objects" not in inspect.signature(td.set_battlefield).parameters
    assert "objetos" not in td.combat_snapshot()["campo"] and "Lustre" not in td.describe_battlefield()
    r = td.combat_action("objeto", "Aria", item="lustre")
    assert not r["ok"] and not cs["turn_economy"]["acao_usada"]


# ── A tela ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("cena", list(campo.PRONTOS))
def test_quem_se_liga_fica_vizinho_no_mapa(cena):
    _, zonas, _, links, *_ = campo.PRONTOS[cena]
    zs = [z.strip() for z in zonas.split(",")]
    pares = [(zs.index(a), zs.index(b)) for a, b in campo.ler_ligas(links, zs)[0]]
    lugar = campo._dispor(len(zs), tuple(pares))
    assert all(abs(lugar[a][0] - lugar[b][0]) <= 1 for a, b in pares)
    assert lugar[0][0] == 0 and len({(c, l) for c, l, _ in lugar}) == len(zs) and max(n for *_, n in lugar) <= 3


def test_seis_lugares_todos_ligados_nao_travam():
    import itertools, time
    t = time.perf_counter()
    campo._dispor(6, tuple(itertools.combinations(range(6), 2)))
    assert time.perf_counter() - t < 2


def test_o_retrato_do_fim_traz_o_mapa(luta):
    luta(TAVERNA)["result"] = {"outcome": "vitoria"}
    td.end_combat()
    quadro = memory.campaign["combat_state"]["result"]["quadro"]
    assert len(quadro["campo"]["lugares"]) == 5 and len(quadro["campo"]["ligas"]) == 5


def test_sem_lugares_nao_ha_mapa(luta):
    luta()
    assert td.combat_snapshot()["campo"] == {}


# ── A narração ajuda a escolher o campo ─────────────────────────────────────

def test_vale_o_que_foi_narrado_neste_lugar(campanha):
    import server
    memory.campaign["current_location"] = "Taverna"
    fala = lambda t, onde: {"role": "assistant", "text": t, "bastidores": {"lugar": onde} if onde else {}}
    memory.campaign["conversation_history"] = [
        fala("Uma carroça na estrada.", "Estrada"), fala("Há uma mesa aqui.", "Taverna"),
        {"role": "user", "text": "viro o lustre"}, fala("O lustre balança.", "taverna")]
    assert server._narracao_daqui("Eles atacam!").split("\n") == ["Eles atacam!", "O lustre balança.", "Há uma mesa aqui."]
    memory.campaign["conversation_history"].append(fala("Conversa antiga, sem lugar gravado.", ""))
    assert server._narracao_daqui("Eles atacam!") == "Eles atacam!"
    assert server._fala_do_mestre("x", set(), [])["bastidores"]["lugar"] == "Taverna"


def test_a_resposta_do_mestre_escolhe_o_campo(luta):
    import server
    cs = luta()
    memory.campaign["current_location"] = "Refúgio de Elara"
    sess = {"montando": True}
    server._campo_pronto(sess, "Os goblins saltam de dentro da caverna.")
    assert cs["cena"] == "caverna" and sess["montando"] is False
