"""As magias que continuam depois de conjuradas: a repetição sem mana e as áreas que ferem com o tempo."""
import random

import pytest

from conftest import criar_ficha, iniciar_combate
from rpg import memory
from rpg import resolucao as R
from rpg import sustentadas
from rpg import tools_dnd as td


@pytest.fixture
def dados(monkeypatch):
    def fixar(d20=10, resto=3):
        monkeypatch.setattr(random, "randint", lambda a, b: d20 if b == 20 else max(a, min(b, resto)))
    return fixar


def H(nome, custo=0):
    m = R._magia_srd({"nome": nome}) or {}
    return {"nome": nome, "custo_mana": custo, "dado": "", "nivel_magia": m.get("nivel", 0),
            "descricao": "[Magia] " + m.get("resumo", "")}


def ch(nome):
    return memory.campaign["characters"][memory.char_key(nome)]


def st(nome):
    return ch(nome)["sheet"]


def vez(nome):
    cs = memory.campaign["combat_state"]
    cs["current_turn_index"] = cs["initiative_order"].index(nome)
    cs["turn_token"] = int(cs.get("turn_token", 0) or 0) + 1
    td._reset_turn_economy(cs)


def poe(**onde):
    """Quem está em qual zona, direto no campo."""
    pos = memory.campaign["combat_state"].setdefault("posicoes", {})
    for nome, zona in onde.items():
        pos[memory.char_key(nome)] = zona


def usar(quem, hab, alvo="", modo=""):
    return td.combat_action("ability", actor=quem, ability=hab, target=alvo, weapon=modo)


@pytest.fixture
def campo(campanha, povoar):
    """Mira no Salão; os orcs na Porta. Duas zonas ligadas."""
    def montar(*habs, classe="druida"):
        povoar(criar_ficha("Mira", grupo=True, vida=80, nivel=13, classe=classe, mana=100, sabedoria=18,
                           inteligencia=18, carisma=18, proficiencia=5, habilidades=list(habs)),
               criar_ficha("Ana", grupo=True, vida=80), criar_ficha("Orc", vida=100), criar_ficha("Lobo", vida=100))
        iniciar_combate(["Mira", "Ana", "Orc", "Lobo"])
        td.set_battlefield("Salão, Porta")
        poe(Mira="Salão", Ana="Salão", Orc="Porta", Lobo="Porta")
        vez("Mira")
    return montar


REPETE = [m for m in sustentadas.SUSTENTADAS]


@pytest.mark.parametrize("srd", REPETE)
def test_a_magia_sustentada_repete_sem_mana_enquanto_dura_a_concentracao(campo, dados, srd):
    nome = next(m["nome"] for m in __import__("rpg.compendio", fromlist=["x"]).magias().values()
                if m["nome_srd"] == srd)
    campo(H(nome, 5))
    ch("Mira")["inventario"] = [{"nome": "Miniatura de espada de platina (250 po)", "qtd": 1}]
    poe(Orc="Salão", Lobo="Salão")
    dados(d20=10, resto=2)
    modo = next(iter(R.como_resolve(ch("Mira")["habilidades"][0], ch("Mira")).get("modos") or [""]), "")
    r = usar("Mira", nome, "Orc", modo)
    if not r["ok"]:
        r = usar("Mira", nome, "Orc", "Salão")
    assert r["ok"], r["message"]
    mana = st("Mira")["mana_atual"]
    assert mana == 95
    if not st("Mira").get("concentracao") and srd not in ("Flame Blade",):
        pytest.skip("esta magia não pede concentração")
    vez("Mira")
    r = usar("Mira", nome, "Lobo", modo)
    if not r["ok"]:
        r = usar("Mira", nome, "Lobo", "Salão")
    assert r["ok"], r["message"]
    assert st("Mira")["mana_atual"] == mana, "a repetição cobrou mana"


def test_guardioes_espirituais_ferem_no_comeco_do_turno_do_inimigo_e_poupam_o_grupo(campo, dados):
    campo(H("Guardiões Espirituais", 5), classe="clerigo")
    poe(Orc="Salão")
    dados(d20=2, resto=4)
    r = usar("Mira", "Guardiões Espirituais", "Mira")
    assert r["ok"], r["message"]
    antes = {n: st(n)["vida_atual"] for n in ("Ana", "Orc", "Lobo")}
    vez("Orc")
    linhas = sustentadas.sofrer(ch("Orc"), False) + sustentadas.sofrer(ch("Ana"), False) \
        + sustentadas.sofrer(ch("Lobo"), False)
    assert linhas
    assert st("Orc")["vida_atual"] == antes["Orc"] - 12
    assert st("Ana")["vida_atual"] == antes["Ana"] and st("Lobo")["vida_atual"] == antes["Lobo"]


def test_crescimento_de_espinhos_fere_quem_entra_e_quem_sai(campo, dados):
    campo(H("Crescer Espinhos", 3))
    dados(d20=2, resto=3)
    r = usar("Mira", "Crescer Espinhos", "Orc", "Porta")
    assert r["ok"], r["message"]
    vez("Orc")
    td.move_combatant("Orc", "Salão")
    assert st("Orc")["vida_atual"] == 94
    vez("Ana")
    td.move_combatant("Ana", "Porta")
    assert st("Ana")["vida_atual"] == 74


def test_a_area_acaba_com_a_concentracao(campo, dados):
    campo(H("Névoa Mortal", 7), classe="mago")
    dados(d20=2, resto=4)
    r = usar("Mira", "Névoa Mortal", "Orc")
    assert r["ok"], r["message"]
    antes = st("Orc")["vida_atual"]
    st("Mira")["concentracao"] = None
    assert sustentadas.sofrer(ch("Orc"), False) == []
    assert st("Orc")["vida_atual"] == antes


def test_teia_prende_quem_entra(campo, dados):
    campo(H("Teia", 3), classe="mago")
    dados(d20=2)
    r = usar("Mira", "Teia", "Orc")
    assert r["ok"], r["message"]
    nomes = lambda n: {td._norm_txt(c["nome"]) for c in st(n)["condicoes"]}  # noqa: E731
    assert "contido" in nomes("Orc") and "contido" in nomes("Lobo")
    vez("Ana")
    td.move_combatant("Ana", "Porta")
    assert "contido" in nomes("Ana")


@pytest.mark.parametrize("nome, srd", [("Guardiões Espirituais", "Spirit Guardians"), ("Convocar Relâmpagos", "Call Lightning"),
                                       ("Crescimento de Espinhos", "Spike Growth"), ("Aceleração", "Haste"),
                                       ("Palavra de Poder Atordoar", "Power Word Stun")])
def test_a_magia_com_outra_traducao_ainda_e_a_magia(nome, srd):
    """Sem o apelido, "Guardiões Espirituais" virava um traço que "vale sozinho" e o motor recusava o uso."""
    assert R._magia_srd({"nome": nome})["nome_srd"] == srd
