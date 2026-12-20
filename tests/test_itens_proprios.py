"""
A arma e o consumível que a história inventou (rpg/itens_proprios.py).

A "Lâmina do Crepúsculo" causava 1d6 sem tipo, e a "Bomba de Estilhaços" ficava
travada na tela. O dado, as propriedades e o efeito saem da descrição que o
mestre já escreve no add_item, na loja e no saque.
"""

import random

import pytest

from rpg import itens, itens_proprios as ip, memory, tools_dnd as td

from conftest import criar_ficha, iniciar_combate


@pytest.fixture
def luta(campanha, povoar):
    povoar(criar_ficha("Lyra", grupo=True, classe="guerreiro", arma=None),
           criar_ficha("Ogro", vida=60, destreza=10, ca=5))
    iniciar_combate(["Lyra", "Ogro"])
    td._reset_turn_economy(memory.campaign["combat_state"])
    return memory.campaign["characters"]


def _dar(quem, nome, descricao="", qtd=1):
    memory.campaign["characters"][quem]["inventario"].append({"nome": nome, "qtd": qtd, "descricao": descricao})


# ── A leitura ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("nome, descricao, dado, tipo", [
    ("Lâmina do Crepúsculo", "1d10 cortante", "1d10", "slashing"),
    ("Lâmina do Crepúsculo", "Forjada na noite. Dano: 1d12 perfurante.", "1d12", "piercing"),
    ("Excalibur", "causa 2d6 de dano cortante, duas mãos", "2d6", "slashing"),
    ("Presa do Wyrm", "conta como uma rapieira", "1d8", "piercing"),
    ("Katana", "", "1d8", "slashing"),
    ("Velha Katana do Avô", "herança de família", "1d8", "slashing"),
    ("Estilete Veneziano", "", "1d4", "piercing"),
    ("Mosquete", "", "1d12", "piercing"),
])
def test_a_arma_inventada_tem_o_proprio_dado(nome, descricao, dado, tipo):
    a = ip.ler_arma(nome, descricao)
    assert (a["dado"], a["tipo_dano"]) == (dado, tipo)


@pytest.mark.parametrize("nome, descricao", [
    ("Poção Rubra", "causa 1d8 perfurante no estômago"),
    ("Bomba de Estilhaços", "explode: 2d6 perfurante, CD 13 DES"),
    ("Pedra Estranha", "explode em 2d6 perfurante"),
    ("Anel de Espinhos", "1d4 perfurante"),
    ("Carta do Rei", ""),
    ("Bússola de Osso", "aponta para a pessoa amada"),
])
def test_o_que_nao_e_arma_continua_nao_sendo(nome, descricao):
    assert ip.ler_arma(nome, descricao) is None


def test_o_dado_extra_nao_vira_o_golpe():
    a = ip.ler_arma("Lâmina Solar", "+1d6 de dano de fogo")
    assert a["dado"] == "1d8" and a["estimada"]
    assert ip.ler_arma("Lâmina Solar", "1d10 cortante, mais 1d6 de fogo")["dado"] == "1d10"
    assert ip.ler_arma("Crepúsculo", "+1d6 cortante contra mortos-vivos") is None


def test_o_teto_segura_a_espada_de_5d10():
    a = ip.ler_arma("Lâmina do Fim", "5d10 cortante")
    assert a["dado"] == "2d6" and a["limitada"]


def test_propriedades_da_descricao():
    a = ip.ler_arma("Crepúsculo", "1d8 cortante, acuidade, versátil")
    assert "acuidade" in a["propriedades"] and a["versatil"] == "1d10"
    g = ip.ler_arma("Crepúsculo", "2d6 cortante, pesada, duas mãos")
    assert {"pesada", "duas_maos"} <= set(g["propriedades"]) and not g.get("versatil")
    assert "leve" not in ip.ler_arma("Crepúsculo", "1d8 cortante, leve brilho azul")["propriedades"]
    assert ip.ler_arma("Trovoada", "arma à distância, 1d10 perfurante")["distancia"]


def test_dado_nas_duas_maos_e_versatil(luta):
    texto = "causa 1d8 cortante (1d10 com as duas mãos)"
    a = ip.ler_arma("Crepúsculo", texto)
    assert (a["dado"], a["versatil"]) == ("1d8", "1d10") and "duas_maos" not in a["propriedades"]
    _dar("lyra", "Machado Rubro", texto)
    b = itens.arma("Machado Rubro")
    assert (b["dado"], b["versatil"]) == ("1d8", "1d10") and "versatil" in b["propriedades"]


def test_o_srd_nao_muda(luta):
    """Nome exato do SRD: nem a descrição mexe. Nome que CONTÉM a arma: a descrição pode."""
    _dar("lyra", "Espada Longa", "2d6 cortante")
    _dar("lyra", "Espada Longa de Vhar", "1d10 cortante")
    _dar("lyra", "Adaga de Sombra", "fria ao toque")
    assert itens.arma("Espada Longa")["dado"] == "1d8"
    vhar = itens.arma("Espada Longa de Vhar")
    assert (vhar["dado"], vhar["versatil"], vhar["chave"]) == ("1d10", "1d12", "longsword")
    assert itens.arma("Adaga de Sombra") == itens.arma_do_srd("Adaga de Sombra")


# ── No jogo ─────────────────────────────────────────────────────────────────

def test_o_golpe_rola_o_dado_da_descricao(luta, monkeypatch):
    _dar("lyra", "Lâmina do Crepúsculo", "1d10 cortante")
    td.equip_item("Lyra", "Lâmina do Crepúsculo")
    assert td._fetch_weapon_data("Lâmina do Crepúsculo") == (1, 10)
    faces = []
    real = random.randint
    monkeypatch.setattr(random, "randint", lambda a, b: faces.append(b) or (19 if b == 20 else real(a, b)))
    r = td.combat_action("attack", actor="Lyra", target="Ogro", weapon="Lâmina do Crepúsculo")
    assert r["ok"], r["message"]
    assert 10 in faces and 6 not in faces


def test_arma_so_com_nome_aparece_na_tela(luta):
    _dar("lyra", "Katana")
    _dar("lyra", "Crepúsculo", "conta como espada longa")
    nomes = [w["nome"] for w in td._combatant_weapons(luta["lyra"])]
    assert {"Katana", "Crepúsculo"} <= set(nomes)


def test_proficiencia_so_quando_a_descricao_diz_que_arma_e(luta):
    luta["lyra"]["sheet"]["classe"] = "mago"
    _dar("lyra", "Katana")
    _dar("lyra", "Crepúsculo", "conta como espada longa")
    assert td._proficiente_com_arma(luta["lyra"], "Katana")
    assert not td._proficiente_com_arma(luta["lyra"], "Crepúsculo")


def test_a_arma_da_loja_e_do_saque_tambem_tem_dado(luta):
    memory.campaign["lojas"] = {"f": {"nome": "Forja", "estoque": [
        {"nome": "Garra Rubra", "qtd": 1, "descricao": "1d8 perfurante"}]}}
    memory.campaign["saque"] = {"itens": [{"id": 1, "nome": "Dente de Gelo", "qtd": 1,
                                          "descricao": "1d6 cortante, leve"}]}
    assert itens.arma("Garra Rubra")["dado"] == "1d8"
    assert "leve" in itens.arma("Dente de Gelo")["propriedades"]


def test_add_item_conta_o_que_entendeu(luta):
    saida = td.add_item("Lyra", "Katana")
    assert "1d8 cortante" in saida and "palpite" in saida
    saida = td.add_item("Lyra", "Garra da Noite", 1, "1d10 cortante, versátil")
    assert "1d10 cortante" in saida and "efeito mecânico" not in saida
    assert not next(i for i in luta["lyra"]["inventario"] if i["nome"] == "Garra da Noite").get("efeito_mecanico")
    saida = td.add_item("Lyra", "Garra do Dia", 1, "1d8 cortante, +3 no ataque")
    assert "efeito mecânico" in saida, "o que passa do golpe comum continua cobrado"


# ── O consumível ────────────────────────────────────────────────────────────

def test_bomba_inventada_fere_e_e_gasta(luta, monkeypatch):
    _dar("lyra", "Bomba de Estilhaços", "Explode: 3d6 perfurante, CD 14 DES, metade no sucesso", 2)
    monkeypatch.setattr(random, "randint", lambda a, b: 1 if b == 20 else 4)
    r = td.combat_action("item", actor="Lyra", target="Ogro", item="Bomba de Estilhaços")
    assert r["ok"], r["message"]
    assert luta["ogro"]["sheet"]["vida_atual"] == 48
    assert luta["lyra"]["inventario"][0]["qtd"] == 1


def test_metade_no_sucesso(luta, monkeypatch):
    _dar("lyra", "Bomba de Estilhaços", "Explode: 3d6 perfurante, CD 14 DES, metade no sucesso")
    monkeypatch.setattr(random, "randint", lambda a, b: 20 if b == 20 else 4)
    td.combat_action("item", actor="Lyra", target="Ogro", item="Bomba de Estilhaços")
    assert luta["ogro"]["sheet"]["vida_atual"] == 54


def test_bomba_de_fumaca_cega_pelo_prazo_escrito(luta, monkeypatch):
    _dar("lyra", "Bomba de Fumaça", "Quem falha na CD 13 CON fica Cego por 2 turnos")
    ficha = td._efeito_de_item("Bomba de Fumaça")
    assert (ficha["salvaguarda"], ficha["cd"]) == ("constituicao", 13)
    monkeypatch.setattr(random, "randint", lambda a, b: 1)
    r = td.combat_action("item", actor="Lyra", target="Ogro", item="Bomba de Fumaça")
    assert r["ok"], r["message"]
    cond = luta["ogro"]["sheet"]["condicoes"][0]
    assert cond["nome"] == "Cego" and cond["duracao"] in (1, 2)
    assert luta["ogro"]["sheet"]["vida_atual"] == 60


def test_elixir_inventado_cura_na_luta_e_fora(luta):
    luta["lyra"]["sheet"].update(vida_atual=1, vida_max=30)
    _dar("lyra", "Elixir da Aurora", "Restaura 2d4+2 de vida", 2)
    r = td.combat_action("item", actor="Lyra", target="Lyra", item="Elixir da Aurora")
    assert r["ok"], r["message"]
    assert 5 <= luta["lyra"]["sheet"]["vida_atual"] <= 11
    td.end_combat()
    luta["lyra"]["sheet"]["vida_atual"] = 1
    assert "PV" in td._usar_na_mochila("Lyra", "Elixir da Aurora")
    assert not luta["lyra"]["inventario"]


def test_cura_fixa_sem_dado(luta):
    luta["lyra"]["sheet"].update(vida_atual=1, vida_max=30)
    _dar("lyra", "Chá de Raiz Negra", "Recupera 5 PV")
    r = td.combat_action("item", actor="Lyra", target="Lyra", item="Chá de Raiz Negra")
    assert r["ok"] and luta["lyra"]["sheet"]["vida_atual"] == 6
    assert "0d" not in r["message"]


def test_tetos_do_consumivel():
    f = ip.ler_consumivel("Bomba do Fim", "20d12 de fogo, CD 30 DES")
    assert f["dado"] == (4, 8, 0) and f["cd"] == 19


@pytest.mark.parametrize("nome, descricao", [
    ("Amuleto da Vida", "cura 2d4 por dia"),
    ("Varinha de Gelo", "explode 2d6 de frio"),
    ("Estátua de Sal", "dizem que cura 2d4+2 de quem reza"),
    ("Espada que Explode", "explode em 2d6 de fogo"),
    ("Frasco Azul", "cheira a menta"),
    ("Corda Élfica", ""),
])
def test_nao_gasta_o_que_nao_e_consumivel(nome, descricao):
    assert ip.ler_consumivel(nome, descricao) is None


def test_consumivel_sem_regra_continua_travado(luta):
    _dar("lyra", "Frasco Azul", "cheira a menta")
    r = td.combat_action("item", actor="Lyra", target="Ogro", item="Frasco Azul")
    assert not r["ok"] and "não foi gasto" in r["message"]
    assert "ainda não sabe" in td.add_item("Lyra", "Frasco Verde", 1, "cheira a limo")


def test_os_consumiveis_do_srd_nao_mudam(luta):
    _dar("lyra", "Poção de Cura", "cura 9d8")
    assert td._efeito_de_item("Poção de Cura")["dado"] == (2, 4, 2)
    assert td._efeito_de_item("Ácido")["dado"] == (2, 6, 0)
