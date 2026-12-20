"""
Magia como ação bônus: no mesmo turno, com a Ação, só truque (SRD). Sem a
regra o clérigo curava com Palavra Curativa e ainda conjurava uma magia com
círculo na mesma rodada.
"""

import pytest

from rpg import memory, tools_dnd as td

from conftest import criar_ficha, iniciar_combate

_PALAVRA = {"nome": "Palavra Curativa", "nome_srd": "Healing Word", "descricao": "[Evocação]",
            "custo_mana": 2, "dado": "1d4", "nivel_magia": 1}
_FERIR = {"nome": "Infligir Ferimentos", "nome_srd": "Inflict Wounds", "descricao": "[Necromancia]",
          "custo_mana": 2, "dado": "3d10", "nivel_magia": 1}
_CHAMA = {"nome": "Chama Sagrada", "nome_srd": "Sacred Flame", "descricao": "[Evocação]",
          "custo_mana": 0, "dado": "1d8", "nivel_magia": 0}
_ESPIRITUAL = {"nome": "Arma Espiritual", "nome_srd": "Spiritual Weapon", "descricao": "[Evocação]",
               "custo_mana": 3, "dado": "1d8", "nivel_magia": 2}


@pytest.fixture
def luta(campanha, povoar):
    povoar(criar_ficha("Bren", grupo=True, classe="clérigo", nivel=5, sabedoria=16, mana=27, arma=None,
                       habilidades=[dict(h) for h in (_PALAVRA, _FERIR, _CHAMA, _ESPIRITUAL)]),
           criar_ficha("Ogro", vida=200, ca=5))
    iniciar_combate(["Bren", "Ogro"])
    bren = memory.campaign["characters"]["bren"]
    bren["inventario"] = [{"nome": "Pergaminho de Infligir Ferimentos", "qtd": 1, "descricao": ""}]
    _vez()
    return memory.campaign["characters"]


def _vez():
    cs = memory.campaign["combat_state"]
    cs["initiative_order"] = ["Bren", "Ogro"]
    cs["current_turn_index"] = 0
    td._reset_turn_economy(cs)


def _usar(nome, alvo):
    return td.combat_action("ability", actor="Bren", target=alvo, ability=nome)


def _mana():
    return memory.campaign["characters"]["bren"]["sheet"]["mana_atual"]


def _eco():
    return memory.campaign["combat_state"]["turn_economy"]


def test_depois_da_magia_bonus_a_acao_so_faz_truque(luta):
    assert _usar("Palavra Curativa", "Bren")["ok"]
    mana = _mana()
    r = _usar("Infligir Ferimentos", "Ogro")
    assert not r["ok"]
    assert "Palavra Curativa" in r["message"] and "só truque" in r["message"]
    assert _mana() == mana and not _eco()["acao_usada"], "a recusa não gasta nada"
    assert _usar("Chama Sagrada", "Ogro")["ok"]


def test_vale_na_ordem_contraria(luta):
    assert _usar("Infligir Ferimentos", "Ogro")["ok"]
    r = _usar("Palavra Curativa", "Bren")
    assert not r["ok"] and "Infligir Ferimentos" in r["message"]
    assert not _eco()["bonus_usada"]


def test_truque_com_a_acao_nao_fecha_a_bonus(luta):
    assert _usar("Chama Sagrada", "Ogro")["ok"]
    assert _usar("Palavra Curativa", "Bren")["ok"]


def test_atacar_continua_valendo(luta):
    assert _usar("Palavra Curativa", "Bren")["ok"]
    assert td.combat_action("attack", actor="Bren", target="Ogro", weapon="Ataque desarmado")["ok"]


def test_arma_espiritual_em_campo_nao_e_conjurar_de_novo(luta):
    assert _usar("Arma Espiritual", "Ogro")["ok"]
    assert not _usar("Infligir Ferimentos", "Ogro")["ok"], "no turno em que conjura, vale a regra"
    _vez()
    assert _usar("Arma Espiritual", "Ogro")["ok"]
    r = _usar("Infligir Ferimentos", "Ogro")
    assert r["ok"], r["message"]


def test_pergaminho_tambem_e_conjurar(luta):
    assert _usar("Palavra Curativa", "Bren")["ok"]
    r = _usar("Infligir Ferimentos [Pergaminho de Infligir Ferimentos]", "Ogro")
    assert not r["ok"] and "só truque" in r["message"]
    assert luta["bren"]["inventario"], "o pergaminho continua inteiro"


def test_preparar_magia_tambem_e_conjurar(luta):
    assert _usar("Palavra Curativa", "Bren")["ok"]
    r = td.combat_action("ready", actor="Bren", target="Ogro", weapon="magia:Infligir Ferimentos")
    assert not r["ok"] and "só truque" in r["message"]
    assert not _eco()["acao_usada"]


def test_a_regra_zera_no_turno_seguinte(luta):
    assert _usar("Palavra Curativa", "Bren")["ok"]
    _vez()
    assert _usar("Infligir Ferimentos", "Ogro")["ok"]


def test_caracteristica_de_classe_nao_e_magia():
    assert td._magia_conjurada({"nome": "Fúria", "custo_mana": 0, "descricao": "bônus de dano"}, {}) is None
    assert td._magia_conjurada({"nome": "Segundo Fôlego", "custo_mana": 0, "descricao": ""}, {}) is None


def test_o_botao_diz_por_que_esta_travado(luta):
    assert _usar("Palavra Curativa", "Bren")["ok"]
    from rpg import habilidade
    ch = luta["bren"]
    cartoes = {h["nome"]: td._cartao_de_habilidade(h, ch, habilidade.resolver(h, ch)) for h in ch["habilidades"]}
    assert "só truque" in cartoes["Infligir Ferimentos"]["trava"]
    assert cartoes["Chama Sagrada"]["trava"] == ""
    assert "só truque" in td._magias_de_itens(ch)[0]["trava"]
