# -*- coding: utf-8 -*-
"""
rpg.itens.ficha: o que a loja e a mochila mostram de um item (aba, tipo, dano,
defesa, propriedades). Sai do SRD; o que não está lá volta vazio, porque a
tela não inventa número.
"""
import pytest

from rpg import itens, memory, tools_dnd as td

from conftest import criar_ficha


@pytest.mark.parametrize("nome, grupo, tipo, dano, defesa", [
    ("Espada Longa", "corpo", "arma marcial · corpo a corpo", "1d8 cortante", ""),
    ("Arco Longo", "distancia", "arma marcial · à distância", "1d8 perfurante", ""),
    ("Adaga +1", "corpo", "arma simples · corpo a corpo", "1d4+1 perfurante", ""),
    ("Cota de Malha", "armaduras", "armadura pesada", "", "CA 16"),
    ("Couro Batido", "armaduras", "armadura leve", "", "CA 12 + DES"),
    ("Escudo", "armaduras", "escudo", "", "+2 CA"),
    ("Poção de Cura", "pocoes", "poção · comum", "", ""),
    ("Flechas", "municao", "munição", "", ""),
    ("Tocha", "outros", "equipamento", "", ""),
])
def test_aba_tipo_e_numeros(nome, grupo, tipo, dano, defesa):
    f = itens.ficha(nome)
    assert (f["grupo"], f["tipo"], f["dano"], f["defesa"]) == (grupo, tipo, dano, defesa)


def test_propriedades_em_portugues_e_alcance_em_metros():
    assert itens.ficha("Espada Longa")["propriedades"] == ["versátil (1d10)"]
    arco = itens.ficha("Arco Longo")
    assert arco["alcance"] == "45/180 m" and "duas mãos" in arco["propriedades"]
    assert itens.ficha("Cota de Malha")["propriedades"] == ["Força 13", "furtividade pior"]


def test_magico_so_o_que_e_magico():
    assert itens.ficha("Adaga +1")["magico"] and itens.ficha("Poção de Cura")["magico"]
    assert not itens.ficha("Espada Longa")["magico"]


@pytest.mark.parametrize("nome", ["", "Amuleto Torto da Vovó"])
def test_fora_do_srd_sai_vazio(nome):
    f = itens.ficha(nome)
    assert f["grupo"] == "outros"
    assert not any(v for k, v in f.items() if k != "grupo"), f


# ---------------------------------------------------------------------------
# Onde ela chega: a loja e a mochila, com a bolsa de cada um do grupo
# ---------------------------------------------------------------------------

@pytest.fixture
def forja(campanha, povoar):
    povoar(criar_ficha("Helena", grupo=True, forca=12),
           criar_ficha("Stelar", grupo=True, forca=16))
    memory.campaign["current_location"] = "Oakhaven"
    h = memory.campaign["characters"]["helena"]
    h["sheet"].update({"ouro": 96, "prata": 8, "cobre": 0})
    h["inventario"] = [{"nome": "Espada Curta", "qtd": 2, "descricao": ""},
                       {"nome": "Carta do Barão", "qtd": 1, "descricao": "lacrada"}]
    td.open_shop("Forja do Torbin", "Espada Longa; Escudo:10:2", location="Oakhaven")
    return h


def test_loja_manda_a_ficha_e_a_bolsa_de_cada_um(forja):
    snap = td.shop_snapshot(buyer="Helena")
    espada = next(i for i in snap["estoque"] if i["nome"] == "Espada Longa")
    assert espada["ficha"] == itens.ficha("Espada Longa")
    assert next(i for i in snap["inventario"] if i["nome"] == "Espada Curta")["ficha"]["dano"]
    bolsas = {b["nome"]: b for b in snap["bolsas"]}
    assert list(bolsas) == ["Helena", "Stelar"]
    assert (bolsas["Helena"]["ouro"], bolsas["Helena"]["prata"]) == (96, 8)
    # O comprador é a mesma linha, não uma segunda conta.
    assert snap["comprador"] == bolsas["Helena"]


def test_loja_diz_o_que_nao_sabe_avaliar_e_o_que_esta_no_corpo(forja):
    forja["sheet"].setdefault("equipamentos", {})["arma_principal"] = "Espada Curta"
    snap = td.shop_snapshot(buyer="Helena")
    assert snap["sem_avaliacao"] == ["Carta do Barão"]
    curta = next(i for i in snap["inventario"] if i["nome"] == "Espada Curta")
    assert curta["no_corpo"] == 1, "uma das duas está na mão"


def test_mochila_manda_a_bolsa_do_grupo(forja):
    snap = td.inventory_snapshot("Helena")
    assert [b["nome"] for b in snap["bolsas"]] == ["Helena", "Stelar"]
    stelar = snap["bolsas"][1]
    assert stelar["carga"] <= stelar["capacidade"] and stelar["estado_carga"]
