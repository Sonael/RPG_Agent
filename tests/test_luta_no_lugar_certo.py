"""
test_luta_no_lugar_certo.py

Uma partida num bosque: o jogador escreveu "aparecem 2 goblins" e a luta abriu
dentro de uma taverna, com as duas companheiras de viagem do lado dos goblins e
um terceiro goblin que ninguém narrou. Três defeitos do motor:

  - o Mestre copiou o exemplo das instruções (salão, mezanino, cozinha, balcão)
    e o motor aceitou uma cozinha no meio da floresta;
  - personagem da história de quem ninguém disse o lado entrava como inimigo;
  - o fecho do turno registrou "Goblin 1, Goblin 2" como uma pessoa só, e a
    chamada seguinte da iniciativa pôs essa pessoa na luta.
"""
import pytest

import server
from conftest import criar_ficha
from rpg import agent, campo, epilogo, fichas, memory, tools_dnd as td

TAVERNA = "Entrada, Salão, Mezanino, Cozinha, Balcão"


def _da_historia(nome):
    c = criar_ficha(nome, grupo=False, vida=20, ca=14)
    c["status"] = "vivo"
    c.pop("lado", None)
    return c


def _goblin(nome):
    return criar_ficha(nome, grupo=False, vida=7, ca=15) | {"status": "inimigo"}


@pytest.fixture
def bosque(povoar):
    chars = povoar(criar_ficha("Ael", grupo=True), _da_historia("Lyra"), _da_historia("Valéria"),
                   _goblin("Goblin 1"), _goblin("Goblin 2"))
    c = memory.campaign
    c["current_location"] = "Clareira das Brumas"
    c["locations"] = {"clareira das brumas": {"name": "Clareira das Brumas", "description": "Pedras com musgo.",
                                              "dentro_de": "Bosque dos Suspiros"}}
    return chars


def _em(lugar, descricao="", dentro_de=""):
    memory.campaign["current_location"] = lugar
    memory.campaign["locations"] = {lugar.lower(): {"name": lugar, "description": descricao, "dentro_de": dentro_de}}


# ── O cenário ───────────────────────────────────────────────────────────────

def test_a_taverna_no_bosque_e_recusada_e_o_campo_certo_fica(bosque):
    td.roll_initiative("Ael, Goblin 1, Goblin 2")
    td.set_battlefield("Clareira, Mata, Riacho, Barranco")
    r = td.set_battlefield(TAVERNA)
    assert r.startswith("Erro:") and "Clareira das Brumas" in r and "Riacho" in r, r
    assert memory.campaign["combat_state"]["zonas"] == ["Clareira", "Mata", "Riacho", "Barranco"]


def test_recusado_antes_de_rolar_nao_fica_guardado(bosque):
    assert td.set_battlefield(TAVERNA).startswith("Erro:")
    td.roll_initiative("Ael, Goblin 1, Goblin 2")
    assert not memory.campaign["combat_state"].get("zonas")
    td.dividir_o_campo_se_faltou("Dois goblins saltam das raízes.")
    cs = memory.campaign["combat_state"]
    assert cs["cena"] == "floresta" and "Clareira" in cs["zonas"]


def test_o_campo_errado_que_ja_estava_la_da_lugar_ao_pronto(bosque):
    """O Mestre montou a taverna e só depois registrou que o grupo estava no bosque."""
    td.roll_initiative("Ael, Goblin 1, Goblin 2")
    _em("Taverna do Javali")
    td.set_battlefield(TAVERNA)
    _em("Bosque dos Suspiros")
    td.dividir_o_campo_se_faltou("A luta é entre as árvores.")
    assert "Cozinha" not in memory.campaign["combat_state"]["zonas"]


@pytest.mark.parametrize("lugar, dentro_de, zonas", [
    ("Taverna do Javali", "Floresta Velha", TAVERNA),
    ("Cabana do Lenhador", "Floresta Velha", "Varanda, Sala, Cozinha, Sótão"),
    ("Salão dos Ecos", "Bosque dos Suspiros", TAVERNA),
    ("Refúgio de Elara", "", TAVERNA),                       # não dá para saber: vale o Mestre
    ("Vila de Oakhaven", "", TAVERNA),
    ("Clareira das Brumas", "Bosque", "Trilha, Mata, Cozinha de campanha, Riacho"),
])
def test_o_que_cabe_no_lugar_passa(bosque, lugar, dentro_de, zonas):
    _em(lugar, dentro_de=dentro_de)
    assert campo.fora_do_lugar([z.strip() for z in zonas.split(",")]) == ""


def test_as_instrucoes_nao_trazem_um_campo_para_copiar():
    for texto in (td.set_battlefield.__doc__, agent.instrucao_da_campanha("fantasia", True)):
        assert "set_battlefield" in texto or "CAMPO DE BATALHA" in texto
        assert "Entrada, Salão, Mezanino" not in texto


@pytest.mark.parametrize("cena", campo._ERMO)
def test_o_exemplo_da_recusa_nunca_e_recusado(bosque, cena):
    _em({"floresta": "Bosque", "neve": "Tundra", "pantano": "Brejo", "deserto": "Dunas", "ponte": "Ponte Velha"}[cena])
    assert campo.fora_do_lugar([z.strip() for z in campo.PRONTOS[cena][1].split(",")]) == ""


# ── De que lado ─────────────────────────────────────────────────────────────

TODOS = "Ael, Lyra, Valéria, Goblin 1, Goblin 2"


def test_sem_lado_dito_a_iniciativa_pergunta_antes_de_rolar(bosque):
    r = td.roll_initiative(TODOS)
    assert r.startswith("Erro:") and "Lyra, Valéria" in r and "allies=" in r and "enemies=" in r, r
    assert not (memory.campaign.get("combat_state") or {}).get("is_active")


def test_declaradas_elas_lutam_com_o_grupo(bosque):
    td.roll_initiative(TODOS)
    r = td.roll_initiative(TODOS, allies="Lyra, Valéria")
    assert "aliados: " in r and memory.lado_no_combate(bosque["Lyra"]) == "aliado"


def test_o_capitao_declarado_luta_contra(bosque):
    r = td.roll_initiative("Ael, Lyra, Valéria, Goblin 1", allies="Lyra", enemies="Valéria")
    assert not r.startswith("Erro:")
    assert memory.lado_no_combate(bosque["Valéria"]) == "inimigo"


def test_perguntado_e_mudo_o_personagem_fica_com_o_grupo(bosque):
    td.roll_initiative(TODOS)
    r = td.roll_initiative(TODOS)
    assert not r.startswith("Erro:"), r
    assert {memory.lado_no_combate(bosque[n]) for n in ("Lyra", "Valéria")} == {"aliado"}
    assert memory.lado_no_combate(bosque["Goblin 1"]) == "inimigo"


def test_o_inimigo_que_o_motor_deduziu_antes_nao_vale_para_sempre(bosque):
    """Na partida, Lyra já ficou gravada como inimiga."""
    bosque["Lyra"]["lado"] = "inimigo"
    assert "Lyra" in td.roll_initiative("Ael, Lyra, Goblin 1")


def test_quem_o_mestre_pos_contra_nao_e_perguntado_de_novo(bosque):
    td.set_combat_side("Lyra", "inimigo")
    assert not td.roll_initiative("Ael, Lyra, Goblin 1").startswith("Erro:")
    assert memory.lado_no_combate(bosque["Lyra"]) == "inimigo"


def test_no_duelo_nao_se_pergunta(bosque):
    assert not td.roll_initiative("Ael, Valéria").startswith("Erro:")
    assert memory.lado_no_combate(bosque["Valéria"]) == "inimigo"


def test_o_reforco_sem_lado_tambem_e_perguntado(bosque):
    td.roll_initiative("Ael, Goblin 1")
    r = td.roll_initiative("Lyra")
    assert r.startswith("Erro:") and "Lyra" in r
    assert "Lyra" not in memory.campaign["combat_state"]["initiative_order"]


# ── O goblin que ninguém narrou ─────────────────────────────────────────────

@pytest.mark.parametrize("texto, nomes", [
    ("Goblin 1, Goblin 2", ["Goblin 1", "Goblin 2"]),
    ("Lyra Vento-solar (sacerdotisa), Valéria de Ferro (guerreira)", ["Lyra Vento-solar", "Valéria de Ferro"]),
    ("Zix, o Rabiscador", ["Zix, o Rabiscador"]),
    ("Valen, Senhor das Cinzas, Marta", ["Valen, Senhor das Cinzas", "Marta"]),
    ("construtos de pergaminho; bestas de papel", ["construtos de pergaminho", "bestas de papel"]),
    ("Aldric", ["Aldric"]), ("", []),
])
def test_cada_um_com_o_seu_nome(texto, nomes):
    assert fichas.separar_gente(texto) == nomes


def test_o_fecho_do_turno_nao_junta_dois_goblins(bosque):
    narracao = "Goblin 1 e Goblin 2 saltam do mato; Marta grita."
    epilogo.aplicar({"gente": ["Goblin 1, Goblin 2 — goblins do bosque", "Marta (lenhadora) — vive ali"]}, narracao)
    nomes = {c["name"] for c in memory.campaign["characters"].values()}
    assert not any("," in n for n in nomes) and "Marta" in nomes, nomes


def test_a_dupla_ja_gravada_numa_campanha_nao_entra_na_luta(bosque):
    memory.campaign["characters"]["goblin 1, goblin 2"] = _da_historia("Goblin 1, Goblin 2")
    td.roll_initiative("Ael, Goblin 1, Goblin 2")
    assert sorted(memory.campaign["combat_state"]["initiative_order"]) == ["Ael", "Goblin 1", "Goblin 2"]


def test_dois_goblins_narrados_nao_sao_cobrados_pelo_nome(bosque):
    """A cobrança errada fez o Mestre refazer a luta, e foi aí que o campo mudou."""
    assert server._mencionado("Goblin Batedouro 1", "Dois goblins batedores irrompem da mata.")
    assert not server._mencionado("Goblin Batedouro 1", "O vento corta a clareira.")
    assert not server._mencionado("Capitão Dren", "Um capitão qualquer passa ao longe.")
