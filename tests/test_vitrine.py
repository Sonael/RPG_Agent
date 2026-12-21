"""
test_vitrine.py

O resumo que o menu mostra de cada campanha (rpg/vitrine.py): o que ele tira da
campanha e, principalmente, que um campo torto não derruba a lista inteira.
"""
import pytest

from rpg import database, vitrine


def _campanha(**extra):
    return {
        "campaign_type": "fantasia", "dnd_mode": True, "protagonist": "Alden",
        "party": [{"name": "Lyra", "role": "mago"}],
        "characters": {
            "Alden": {"sheet": {"classe": "guerreiro", "vida_atual": 10, "vida_max": 12}},
            "Lyra": {"sheet": {"classe": "Mago", "vida_atual": -2, "vida_max": 7}},
        },
        "relogio": {"dia": 3, "hora": 9, "minutos": 50},
        "quests": {
            "a": {"titulo": "Velha", "status": "concluida", "objetivos": []},
            "b": {"titulo": "Primeira", "status": "ativa", "objetivos": []},
            "c": {"titulo": "A Sombra", "status": "ativa",
                  "objetivos": [{"texto": "x", "feito": True}, {"texto": "y", "feito": False}]},
        },
        "events": [{"summary": "Chegaram."}, {"summary": "Voltaram  à forja."}, {"summary": ""}],
        **extra,
    }


def test_resumo_de_uma_campanha_com_regras():
    r = vitrine.resumo(_campanha())
    assert (r["genero"], r["dnd"], r["dia"], r["hora"], r["minutos"]) == ("fantasia", True, 3, 9, 50)
    assert r["ultimo"] == "Voltaram à forja."
    assert r["missao"] == {"titulo": "A Sombra", "total": 2, "feitos": 1, "outras": 1}


def test_o_protagonista_entra_no_grupo_e_a_vida_nao_fica_negativa():
    alden, lyra = vitrine.resumo(_campanha())["grupo"]
    assert alden == {"nome": "Alden", "papel": "guerreiro", "vida": 10, "vida_max": 12}
    assert lyra == {"nome": "Lyra", "papel": "mago", "vida": 0, "vida_max": 7}


def test_narrativa_livre_nao_mostra_vida():
    r = vitrine.resumo(_campanha(dnd_mode=False))
    assert r["dnd"] is False
    assert all("vida" not in m for m in r["grupo"])


def test_grupo_grande_e_texto_comprido_sao_cortados():
    muitos = [{"name": f"Membro {i}"} for i in range(20)]
    r = vitrine.resumo(_campanha(party=muitos, events=[{"summary": "palavra " * 200}]))
    assert len(r["grupo"]) == vitrine.MAX_NO_GRUPO and r["grupo"][0]["nome"] == "Alden"
    assert len(r["ultimo"]) <= vitrine.MAX_ULTIMO + 3 and r["ultimo"].endswith("palavra...")


def test_sem_eventos_usa_o_comeco_da_historia():
    assert vitrine.resumo({"story_summary": "Um farol."})["ultimo"] == "Um farol."
    assert vitrine.resumo({"current_scene": "A praia."})["ultimo"] == "A praia."


@pytest.mark.parametrize("torto", [
    None, [], "texto", {},
    {"party": 5, "characters": [1], "quests": "x", "events": 7, "relogio": [], "protagonist": 3},
    {"party": [None, "Lyra", {"name": None}], "characters": {"Lyra": None}, "events": [None, {"summary": 4}],
     "quests": {"a": None, "b": {"status": "ativa"}, "c": {"titulo": "T", "status": "ativa", "objetivos": 3}},
     "relogio": {"dia": "ontem"}},
])
def test_campo_torto_nao_derruba_o_menu(torto):
    r = vitrine.resumo(torto)
    assert set(r) == {"genero", "dnd", "dia", "hora", "minutos", "grupo", "missao", "ultimo", "rapida"}
    assert r["dia"] is None
    assert r["rapida"] is None
