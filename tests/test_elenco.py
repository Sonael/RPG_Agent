"""
test_elenco.py

O jogador pede "crie 3 personagens" ao gerar a campanha com IA e quer três heróis
com ficha. A IA fazia um, e os outros nasciam NPC, fora do grupo. Aqui se prova o
pedido (rpg/elenco.py) e o conserto do que ela devolve.
"""
import pytest

from rpg import elenco


@pytest.mark.parametrize("ideia, n", [
    ("Crie 3 personagens que investigam um farol", 3),
    ("quero três heróis numa floresta amaldiçoada", 3),
    ("um grupo de 4, todos órfãos", 4),
    ("grupo com quatro pessoas", 4),
    ("eu e mais 2 companheiros caçamos um dragão", 3),
    ("Ael viaja com dois companheiros", 3),
    ("Ael e mais dois personagens", 3),
    ("Três jovens aventureiros", 3),
    ("um mago com 2 amigos", 3),
    ("crie 9 personagens", 6),
    # Sem número, ou o número é de outra coisa.
    ("Um grupo de mercenários protege um farol", 0),
    ("um grupo de 4 goblins ataca a vila", 0),
    ("3 dias para salvar a cidade", 0),
    ("crie 2 personagens secundários na taverna", 0),
    ("Desaparecimentos em Cliviate", 0), ("", 0), (None, 0),
])
def test_quantos_o_jogador_pediu(ideia, n):
    assert elenco.quantos(ideia) == n


def _p(nome, tipo="aliado", **mais):
    return {"name": nome, "tipo": tipo, "description": "", "role": "", "classe": "npc", "raca": "commoner", **mais}


def _resumo(lore):
    return {c["name"]: (c["tipo"], c.get("grupo"), c["classe"], c["raca"]) for c in lore["characters"]}


def test_os_tres_pedidos_nascem_com_classe():
    """O caso relatado: só o protagonista veio com ficha."""
    lore = {"characters": [
        _p("Ael", "jogador", protagonista=True, grupo=True, classe="mago", raca="humano"),
        _p("Lyra", role="Sacerdotisa da aurora", raca="acolyte", grupo=False),
        _p("Valéria", description="Uma guerreira elfa que protege a sacerdotisa.", raca="veteran"),
        _p("Morg", "inimigo", raca="orc", grupo=True)]}
    assert elenco.arrumar(lore, "crie 3 personagens contra um orc", True) == ""
    assert _resumo(lore) == {
        "Ael": ("jogador", True, "mago", "humano"), "Lyra": ("jogador", True, "clérigo", "humano"),
        "Valéria": ("jogador", True, "guerreiro", "elfo"), "Morg": ("inimigo", False, "npc", "orc")}


def test_quem_viaja_com_voce_tem_classe_mesmo_sem_numero_na_ideia():
    lore = {"characters": [_p("Ael", "jogador", protagonista=True, classe="Maga", raca="Elfa"),
                           _p("Pip", grupo=True, role="ladra"), _p("Brom", role="ferreiro")]}
    elenco.arrumar(lore, "Uma maga e sua amiga ladra", True)
    r = _resumo(lore)
    assert r["Ael"][2:] == ("mago", "elfo") and r["Pip"] == ("jogador", True, "ladino", "humano")
    assert r["Brom"] == ("aliado", None, "npc", "commoner"), "quem não viaja continua NPC"


def test_o_taverneiro_nao_completa_o_grupo_e_a_tela_avisa():
    lore = {"characters": [_p("Ael", "jogador", protagonista=True, classe="mago"), _p("Olga", role="Taverneira")]}
    aviso = elenco.arrumar(lore, "crie 3 personagens", True)
    assert _resumo(lore)["Olga"][0] == "aliado"
    assert aviso.startswith("Nota: você pediu 3 personagens e a IA criou 1")


def test_sem_pista_as_classes_nao_se_repetem():
    lore = {"characters": [_p(n, "jogador", classe="", raca="") for n in ("Ada", "Beto", "Caio", "Duda")]}
    elenco.arrumar(lore, "4 personagens", True)
    classes = [c["classe"] for c in lore["characters"]]
    assert len(set(classes)) == 4 and set(classes) <= set(elenco.CLASSES)


@pytest.mark.parametrize("veio, certa", [("Clériga", "clérigo"), ("clerigo", "clérigo"), ("GUERREIRA", "guerreiro"),
                                         ("feiticeira", "feiticeiro"), ("Bruxa", "bruxo"), ("monja", "monge"), ("druida", "druida")])
def test_a_classe_no_feminino_ou_sem_acento_vale(veio, certa):
    assert elenco.classe_de({"classe": veio}) == certa


@pytest.mark.parametrize("veio, certa", [("anã", "anão"), ("Anão", "anão"), ("meio-elfa", "meio-elfo"), ("Tiefling", "tiferino"),
                                         ("humana", "humano"), ("bandit-captain", "humano")])
def test_a_raca_tambem(veio, certa):
    assert elenco.raca_de({"raca": veio}) == certa


def test_ana_nao_e_uma_ana():
    assert elenco.raca_de({"name": "Ana", "description": "Ana é órfã.", "raca": ""}) == "humano"


def test_as_classes_e_racas_sao_as_do_jogo():
    from rpg import rapida
    assert set(elenco.CLASSES) == set(rapida.CLASSES) and set(elenco.RACAS) == set(rapida.RACAS)


def test_sem_regras_nao_se_inventa_classe_e_no_romance_nada_muda():
    lore = {"characters": [{"name": "Ana", "tipo": "jogador", "protagonista": True}, {"name": "Leo", "tipo": "aliado"}]}
    elenco.arrumar(lore, "2 personagens", False)
    assert lore["characters"][1] == {"name": "Leo", "tipo": "jogador", "grupo": True}
    lore = {"characters": [{"name": "Clara", "tipo": "jogador"}, {"name": "Lucas", "tipo": "aliado", "grupo": False}]}
    assert elenco.arrumar(lore, "2 personagens", False, romance=True) == "" and lore["characters"][1]["tipo"] == "aliado"


@pytest.mark.parametrize("lore", [{}, {"characters": None}, {"characters": ["texto", 3]}])
def test_resposta_torta_nao_derruba(lore):
    assert elenco.arrumar(lore, "", True) == ""
