"""
A revisão das regras do combate: condições, dano, quedas a 0 PV, magias que
se repetem e poderes de classe que o motor lia como um dado solto.

Cada teste guarda um erro que existia. Os dados são fixos: `dados(d20, resto)`
devolve sempre o mesmo d20 e o mesmo valor nos outros dados.
"""
import random

import pytest

from conftest import criar_ficha, iniciar_combate
from rpg import memory
from rpg import passivas
from rpg import resolucao as R
from rpg import tools_dnd as td


@pytest.fixture
def dados(monkeypatch):
    def fixar(d20=10, resto=3):
        monkeypatch.setattr(random, "randint", lambda a, b: d20 if b == 20 else max(a, min(b, resto)))
    return fixar


def H(nome, custo=0):
    m = R._magia_srd({"nome": nome}) or {}
    return {"nome": nome, "custo_mana": custo, "dado": "", "nivel_magia": m.get("nivel", 0),
            "descricao": ("[Magia] " + m.get("resumo", "")) if m else ""}


def mago(nome="Mira", *habs, **k):
    k.setdefault("classe", "mago")
    k.setdefault("nivel", 9)
    k.setdefault("vida", 60)
    return criar_ficha(nome, grupo=True, mana=100, inteligencia=18, sabedoria=18, carisma=18,
                       proficiencia=4, habilidades=[h if isinstance(h, dict) else H(h) for h in habs], **k)


def orc(nome="Orc", **k):
    k.setdefault("vida", 80)
    k.setdefault("ca", 10)
    return criar_ficha(nome, **k)


def ch(nome):
    return memory.campaign["characters"][memory.char_key(nome)]


def st(nome):
    return ch(nome)["sheet"]


def conds(nome):
    return {td._norm_txt(c["nome"] if isinstance(c, dict) else c) for c in st(nome).get("condicoes") or []}


def vez(nome):
    cs = memory.campaign["combat_state"]
    cs["current_turn_index"] = cs["initiative_order"].index(nome)
    cs["turn_token"] = int(cs.get("turn_token", 0) or 0) + 1
    td._reset_turn_economy(cs)


def usar(quem, hab, alvo="", modo=""):
    return td.combat_action("ability", actor=quem, ability=hab, target=alvo, weapon=modo)


@pytest.fixture
def luta(campanha, povoar):
    def montar(*fichas):
        povoar(*fichas)
        iniciar_combate([f["name"] for f in fichas])
        vez(fichas[0]["name"])
    return montar


# ── Condições no ataque ─────────────────────────────────────────────────────

@pytest.mark.parametrize("arma", ["espada longa", "arco longo"])
def test_paralisado_da_vantagem_mas_o_golpe_ainda_pode_errar(luta, dados, arma):
    luta(criar_ficha("Ana", grupo=True, arma=arma), orc(ca=25))
    td.apply_condition("Orc", "Paralisado")
    dados(d20=2)
    assert "ERROU" in td.combat_action("attack", actor="Ana", target="Orc", weapon=arma)["message"]


def test_paralisado_so_da_critico_automatico_de_perto(luta, dados):
    luta(criar_ficha("Ana", grupo=True, arma="espada longa"), orc())
    td.apply_condition("Orc", "Paralisado")
    dados(d20=15)
    assert "CRÍTICO" in td.combat_action("attack", actor="Ana", target="Orc")["message"]
    vez("Ana")
    assert "CRÍTICO" not in td.combat_action("attack", actor="Ana", target="Orc", weapon="arco longo")["message"]


def test_caido_atrapalha_o_arco_e_levanta_no_proprio_turno(luta, dados):
    luta(criar_ficha("Ana", grupo=True), orc())
    td.apply_condition("Orc", "Caído")
    dados(d20=12)
    assert "DESVANTAGEM" in td.combat_action("attack", actor="Ana", target="Orc", weapon="arco longo")["message"]
    vez("Orc")
    assert "levanta" in td.combat_action("enemy")["message"]
    assert "caido" not in conds("Orc")


def test_jogador_caido_levanta_e_gasta_o_movimento(luta):
    luta(criar_ficha("Ana", grupo=True), orc())
    td.apply_condition("Ana", "Caído")
    assert td.combat_action("stand", actor="Ana")["ok"]
    assert "caido" not in conds("Ana")


def test_paralisado_falha_sozinho_em_forca_e_perde_a_concentracao(luta, dados):
    luta(mago("Mira", "Bênção"), orc())
    usar("Mira", "Bênção", "Mira")
    assert st("Mira")["concentracao"]
    td.apply_condition("Mira", "Paralisado")
    td._soltar_concentracao_dos_incapazes()
    assert not st("Mira").get("concentracao")
    dados(d20=20)
    assert td._rolar_salvaguarda(ch("Mira"), "destreza", 5)[0] is False
    assert td._rolar_salvaguarda(ch("Mira"), "sabedoria", 5)[0] is True


# ── A queda ─────────────────────────────────────────────────────────────────

def test_golpe_em_quem_caiu_vale_falha_contra_a_morte(luta, dados):
    luta(orc(), criar_ficha("Ana", grupo=True, vida=0, vida_max=30))
    ch("Ana")["status"] = "inconsciente"
    dados(d20=15)
    td._apply_damage(ch("Ana"), 4, "slashing")
    assert st("Ana").get("death_saves_falhas") == 1
    td._apply_damage(ch("Ana"), 4, "slashing", critico=True)
    assert ch("Ana")["status"] == "morto"


def test_dano_macico_mata_na_hora(luta):
    luta(orc(), criar_ficha("Ana", grupo=True, vida=10, vida_max=30))
    td._apply_damage(ch("Ana"), 40, "slashing", source_name="Orc")
    td._mark_at_zero_hp(ch("Ana"), "Orc")
    assert ch("Ana")["status"] == "morto"


# ── Magias: cura e dano ─────────────────────────────────────────────────────

def test_cura_completa_devolve_setenta(luta):
    luta(mago("Mira", "Cura Completa", classe="clerigo", nivel=11),
         criar_ficha("Ana", grupo=True, vida=5, vida_max=100), orc())
    usar("Mira", "Cura Completa", "Ana")
    assert st("Ana")["vida_atual"] == 75


def test_cura_nao_levanta_quem_morreu_e_nao_cobra(luta):
    luta(mago("Mira", H("Curar Ferimentos", 2), classe="clerigo"),
         criar_ficha("Ana", grupo=True, vida=0, vida_max=30), orc())
    ch("Ana")["status"] = "morto"
    r = usar("Mira", "Curar Ferimentos", "Ana")
    assert not r["ok"] and "morto" in r["message"]
    assert st("Mira")["mana_atual"] == 100


def test_rajada_mistica_tem_mais_raios_e_agonizante_soma_carisma(luta, dados):
    luta(mago("Zed", "Rajada Mística", classe="bruxo", nivel=11), orc())
    dados(d20=15, resto=5)
    usar("Zed", "Rajada Mística", "Orc")
    assert st("Orc")["vida_atual"] == 80 - 15


def test_toque_vampirico_cura_metade(luta, dados):
    luta(mago("Mira", "Toque Vampírico", vida=20, vida_max=60), orc())
    dados(d20=15, resto=4)
    usar("Mira", "Toque Vampírico", "Orc")
    assert st("Orc")["vida_atual"] == 68 and st("Mira")["vida_atual"] == 26


def test_area_que_nao_diz_metade_nao_fere_quem_passa(luta, dados):
    luta(mago("Mira", "Tentáculos Negros"), orc())
    dados(d20=19)
    usar("Mira", "Tentáculos Negros", "Orc")
    assert st("Orc")["vida_atual"] == 80


def test_evasao_zera_o_dano_da_bola_de_fogo(luta, dados):
    luta(mago("Mira", "Bola de Fogo"), orc(habilidades=[H("Evasão")]))
    dados(d20=20)
    usar("Mira", "Bola de Fogo", "Orc")
    assert st("Orc")["vida_atual"] == 80


def test_quem_ja_agiu_nao_conjura_o_que_demora(luta):
    luta(mago("Mira", H("Alarme", 2)), orc())
    r = usar("Mira", "Alarme", "Mira")
    assert not r["ok"] and st("Mira")["mana_atual"] == 100


def test_furia_impede_a_conjuracao(luta):
    luta(mago("Bar", "Fúria", H("Curar Ferimentos", 2), classe="barbaro"), orc())
    assert usar("Bar", "Fúria")["ok"]
    vez("Bar")
    assert not usar("Bar", "Curar Ferimentos", "Bar")["ok"]


# ── Magias: efeitos que ficam ───────────────────────────────────────────────

def test_velocidade_da_uma_acao_a_mais_e_cobra_no_fim(luta, dados):
    luta(mago("Mira", "Velocidade"), criar_ficha("Ana", grupo=True), orc())
    usar("Mira", "Velocidade", "Ana")
    ca = td._ca_efetiva(ch("Ana"))
    assert ca == 14
    vez("Ana")
    dados(d20=15)
    assert td.combat_action("attack", actor="Ana", target="Orc")["ok"]
    assert td.combat_action("attack", actor="Ana", target="Orc")["ok"], "a ação da Velocidade"
    vez("Ana")
    td._end_concentration(ch("Mira")) if hasattr(td, "_end_concentration") else st("Mira").update(concentracao=None)
    assert td._ca_efetiva(ch("Ana")) == 12


def test_armadura_arcana_e_ca_base_e_recusa_quem_veste_armadura(luta):
    luta(mago("Mira", H("Armadura Arcana", 2), "Escudo da Fé", destreza=14), criar_ficha("Ana", grupo=True), orc())
    usar("Mira", "Armadura Arcana", "Mira")
    assert td._ca_efetiva(ch("Mira")) == 15
    vez("Mira")
    usar("Mira", "Escudo da Fé", "Mira")
    assert td._ca_efetiva(ch("Mira")) == 17
    st("Ana")["equipamentos"] = {"armadura": "Cota de Malha"}
    vez("Mira")
    antes = st("Mira")["mana_atual"]
    assert not usar("Mira", "Armadura Arcana", "Ana")["ok"]
    assert st("Mira")["mana_atual"] == antes


def test_invisibilidade_acaba_ao_atacar_e_a_maior_nao(luta, dados):
    luta(mago("Mira", "Invisibilidade", "Invisibilidade Maior"), orc())
    dados(d20=15)
    usar("Mira", "Invisibilidade", "Mira")
    assert "invisivel" in conds("Mira")
    vez("Mira")
    td.combat_action("attack", actor="Mira", target="Orc")
    assert "invisivel" not in conds("Mira")
    vez("Mira")
    usar("Mira", "Invisibilidade Maior", "Mira")
    vez("Mira")
    td.combat_action("attack", actor="Mira", target="Orc")
    assert "invisivel" in conds("Mira")


def test_auxilio_sobe_o_teto_da_vida(luta):
    luta(mago("Mira", "Auxílio", classe="clerigo"), criar_ficha("Ana", grupo=True, vida=30), orc())
    usar("Mira", "Auxílio", "Mira, Ana")
    assert st("Ana")["vida_atual"] == 35 and td._hp_max_efetivo(st("Ana")) == 35


def test_heroismo_nao_deixa_amedrontar(luta):
    luta(mago("Mira", "Heroísmo", classe="bardo"), orc())
    usar("Mira", "Heroísmo", "Mira")
    assert td._imune_a_condicao(ch("Mira"), "Amedrontado")


def test_medo_pega_a_area_inteira(luta, dados):
    luta(mago("Mira", "Medo"), orc("Orc A"), orc("Orc B"))
    dados(d20=2)
    usar("Mira", "Medo", "Orc A, Orc B")
    assert "amedrontado" in conds("Orc A") and "amedrontado" in conds("Orc B")


def test_sono_acaba_com_dano_e_tem_duracao(luta, dados):
    luta(mago("Mira", "Sono", "Raio de Fogo"), orc("Orc", vida=10))
    dados(d20=15, resto=8)
    usar("Mira", "Sono", "Orc")
    assert ch("Orc")["status"] == "dormindo"
    dormindo = next(c for c in st("Orc")["condicoes"] if c["nome"] == "Dormindo")
    assert dormindo["duracao"] == 10
    dados(d20=15, resto=1)
    vez("Mira")
    usar("Mira", "Raio de Fogo", "Orc")
    assert ch("Orc")["status"] != "dormindo"


# ── Magias que continuam ────────────────────────────────────────────────────

def test_convocar_relampagos_repete_sem_mana(luta, dados):
    luta(mago("Dru", H("Convocar Relâmpagos", 5), classe="druida"), orc())
    dados(d20=2, resto=5)
    assert usar("Dru", "Convocar Relâmpagos", "Orc")["ok"]
    assert st("Dru")["mana_atual"] == 95 and st("Orc")["vida_atual"] == 65
    vez("Dru")
    assert usar("Dru", "Convocar Relâmpagos", "Orc")["ok"]
    assert st("Dru")["mana_atual"] == 95 and st("Orc")["vida_atual"] == 50


# ── Poderes de classe ───────────────────────────────────────────────────────

@pytest.mark.parametrize("nome, classe", [
    ("Fúria", "barbaro"), ("Surto de Ação", "guerreiro"), ("Ataque Imprudente", "barbaro"),
    ("Canalizar Divindade (Arma Sagrada)", "paladino"), ("Canalizar Divindade (Trovão Destrutivo)", "clerigo"),
])
def test_poder_so_de_luta_nao_se_perde_fora_dela(campanha, povoar, nome, classe):
    povoar(mago("Ana", nome, classe=classe))
    antes = td.usos_restantes(ch("Ana"), nome)
    assert td.use_ability("Ana", nome, "Ana").startswith("Aviso:")
    assert td.usos_restantes(ch("Ana"), nome) == antes


def test_furia_de_armadura_pesada_e_recusada(luta):
    luta(mago("Bar", "Fúria", classe="barbaro", equipamentos={"armadura": "Cota de Malha"}), orc())
    r = usar("Bar", "Fúria")
    assert not r["ok"] and "pesada" in r["message"]


@pytest.mark.parametrize("nome, total", [("Trovão Destrutivo", 3 * 2 + 9), ("Radiância do Amanhecer", 3 * 2 + 9)])
def test_explosao_do_dominio_pega_todos_e_soma_o_nivel(luta, dados, nome, total):
    luta(mago("Cle", f"Canalizar Divindade ({nome})", classe="clerigo"), orc("Orc A"), orc("Orc B"))
    dados(d20=2, resto=3)
    assert usar("Cle", f"Canalizar Divindade ({nome})")["ok"]
    assert st("Orc A")["vida_atual"] == st("Orc B")["vida_atual"] == 80 - total
    vez("Cle")
    dados(d20=20, resto=3)
    usar("Cle", f"Canalizar Divindade ({nome})")
    assert st("Orc A")["vida_atual"] == 80 - total - total // 2


def test_campeao_da_natureza_cura_e_soma_radiante(luta, dados):
    luta(mago("Pal", "Campeão da Natureza", classe="paladino", nivel=20, vida=20, vida_max=60), orc())
    assert usar("Pal", "Campeão da Natureza")["ok"]
    passivas.no_inicio_do_turno(ch("Pal"))
    assert st("Pal")["vida_atual"] == 30
    vez("Pal")
    dados(d20=15, resto=4)
    assert "Campeão da Natureza: [4]" in td.combat_action("attack", actor="Pal", target="Orc")["message"]


def test_hurl_through_hell_so_gasta_no_acerto(luta, dados):
    luta(mago("Zed", "Hurl Through Hell", classe="bruxo", nivel=14), orc(vida=200, ca=15))
    dados(d20=2)
    usar("Zed", "Hurl Through Hell")
    td.combat_action("attack", actor="Zed", target="Orc")
    assert td.usos_restantes(ch("Zed"), "Hurl Through Hell") == 1
    vez("Zed")
    dados(d20=15, resto=5)
    usar("Zed", "Hurl Through Hell")
    td.combat_action("attack", actor="Zed", target="Orc")
    assert td.usos_restantes(ch("Zed"), "Hurl Through Hell") == 0
    assert st("Orc")["vida_atual"] <= 200 - 50 and "incapacitado" in conds("Orc")


def test_expulsar_destroi_o_morto_vivo_fraco(luta, dados):
    luta(mago("Cle", "Canalizar Divindade", classe="clerigo", nivel=5),
         orc("Esqueleto", vida=13, tipo="undead", cr="1/4"), orc("Carniçal", vida=40, tipo="undead", cr="5"))
    dados(d20=2)
    assert usar("Cle", "Canalizar Divindade")["ok"]
    assert st("Esqueleto")["vida_atual"] == 0
    assert st("Carniçal")["vida_atual"] == 40 and "amedrontado" in conds("Carniçal")


def test_cura_pelas_maos_gasta_so_o_que_se_escolhe(luta):
    luta(mago("Pal", "Cura pelas Mãos", classe="paladino"), criar_ficha("Ana", grupo=True, vida=5, vida_max=60), orc())
    usar("Pal", "Cura pelas Mãos", "Ana", "10")
    assert st("Ana")["vida_atual"] == 15 and td.usos_restantes(ch("Pal"), "cura pelas maos") == 35
    td.apply_condition("Ana", "Envenenado")
    vez("Pal")
    assert usar("Pal", "Cura pelas Mãos", "Ana", "veneno")["ok"]
    assert "envenenado" not in conds("Ana") and td.usos_restantes(ch("Pal"), "cura pelas maos") == 30


def test_colera_temporal_responde_ao_golpe(luta, dados):
    luta(orc(), mago("Cle", "Cólera Temporal", classe="clerigo"))
    dados(d20=18, resto=6)
    td.attack_roll("Orc", "Cle", "machado grande", 12, end_turn=False, _skip_turn_check=True)
    assert st("Orc")["vida_atual"] == 80 - 12
    assert td.usos_restantes(ch("Cle"), "Cólera Temporal") == 3


def test_talento_confiavel_e_versatilidade(campanha, povoar):
    povoar(mago("Lad", "Talento Confiável", classe="ladino", nivel=11, proficiencias=["Furtividade"]),
           mago("Bardo", "Versatilidade", classe="bardo"), mago("Ana"))
    assert td._proficiente_na_pericia(st("Lad"), "furtividade")
    assert "Talento Confiável" in td.make_skill_check("Lad", "destreza", 15, skill="furtividade", player_roll=3)
    assert "FALHA" not in td.make_skill_check("Lad", "destreza", 10, skill="furtividade", player_roll=3)
    assert passivas.meia_proficiencia(ch("Bardo")) == 2 and passivas.meia_proficiencia(ch("Ana")) == 0


def test_mares_do_caos_vale_uma_vez(luta, dados):
    luta(mago("Fei", "Marés do Caos", classe="feiticeiro"), orc())
    assert usar("Fei", "Marés do Caos")["ok"]
    dados(d20=15)
    assert "VANTAGEM" in td.combat_action("attack", actor="Fei", target="Orc")["message"]
    vez("Fei")
    assert "VANTAGEM" not in td.combat_action("attack", actor="Fei", target="Orc")["message"]
    assert not usar("Fei", "Marés do Caos")["ok"]


def test_ataque_desarmado_causa_um_mais_forca(luta, dados):
    luta(criar_ficha("Ana", grupo=True, forca=16), orc())
    dados(d20=15, resto=6)
    td.combat_action("attack", actor="Ana", target="Orc", weapon="ataque desarmado")
    assert st("Orc")["vida_atual"] == 80 - 4


# ── Cura barrada, condição imune, atributo do golpe do monstro ──────────────

def test_toque_arrepiante_barra_toda_cura(campanha, povoar):
    from rpg import passivas
    c = criar_ficha("Ana", grupo=True, vida=10, vida_max=40, classe="guerreiro", nivel=18, constituicao=16,
                    habilidades=[{"nome": "Segundo Fôlego", "descricao": "", "custo_mana": 0, "dado": "1d10"},
                                 {"nome": "Sobrevivente", "descricao": "", "custo_mana": 0, "dado": ""}])
    c["inventario"] = [{"nome": "Poção de Cura", "qtd": 1, "descricao": ""}]
    povoar(c, criar_ficha("Orc"))
    iniciar_combate(["Ana", "Orc"])
    td.dar_efeito_de_combate(c, {"nome": "Toque Arrepiante", "sem_cura": True})
    td.modify_hp("Ana", 10)
    r = td.combat_action("item", "Ana", "Ana", item="Poção de Cura")
    assert not r["ok"] and "Nada foi gasto" in r["message"] and c["inventario"][0]["qtd"] == 1
    td.use_ability("Ana", "Segundo Fôlego", "Ana", end_turn=False)
    passivas.no_inicio_do_turno(c)
    assert c["sheet"]["vida_atual"] == 10


def test_apply_condition_respeita_a_imunidade_e_derruba_a_concentracao(campanha, povoar):
    z = criar_ficha("Zumbi", imunidades_condicao=["envenenado"])
    m = criar_ficha("Mago", grupo=True, concentracao={"magia": "Voo", "rodada": 1})
    povoar(z, m)
    assert "imune" in td.apply_condition("Zumbi", "Envenenado") and not z["sheet"].get("condicoes")
    td.apply_condition("Mago", "Paralisado", 2)
    assert m["sheet"]["concentracao"] is None


@pytest.mark.parametrize("forca,des,acerto,desc,esperado", [
    (14, 15, 4, "melee weapon attack: +4 to hit", "forca"),
    (8, 14, 4, "melee weapon attack: +4 to hit", "destreza"),
    (18, 18, 6, "ranged weapon attack: +6 to hit", "destreza"),
    (10, 10, 9, "melee weapon attack: +9 to hit", ""),
])
def test_o_monstro_ataca_com_o_atributo_do_bloco(forca, des, acerto, desc, esperado):
    m = {"strength": forca, "dexterity": des, "challenge_rating": "1/4"}
    assert td._atributo_do_golpe(m, desc) == esperado


@pytest.mark.parametrize("nome", ["Segunda Fôlego", "Segundo Fôlego", "Second Wind"])
def test_segundo_folego_cura_e_tem_um_uso_em_qualquer_nome(campanha, povoar, dados, nome):
    """Com o nome certo em português ele não tinha limite de usos e, sem descrição, feria quem usava."""
    dados(resto=6)
    c = criar_ficha("Ana", grupo=True, vida=10, vida_max=40, classe="guerreiro", nivel=5,
                    habilidades=[{"nome": nome, "descricao": "", "custo_mana": 0, "dado": ""}])
    povoar(c)
    td.use_ability("Ana", nome, "Ana")
    assert c["sheet"]["vida_atual"] == 21 and td.usos_restantes(c, nome) == 0
    td.use_ability("Ana", nome, "Ana")
    assert c["sheet"]["vida_atual"] == 21


# ── Teste de morte na luta, jogador Confuso, Esquiva ────────────────────────

def _caida(povoar, **extras):
    a = criar_ficha("Ana", grupo=True, vida=0, vida_max=20, **extras)
    a["status"] = "inconsciente"
    povoar(a, criar_ficha("Bruno", grupo=True), criar_ficha("Orc"))
    iniciar_combate(["Bruno", "Ana", "Orc"])
    return a


@pytest.mark.parametrize("d20,sucessos,falhas,status", [
    (12, 1, 0, "inconsciente"), (5, 0, 1, "inconsciente"), (1, 0, 2, "inconsciente"), (20, 0, 0, "vivo")])
def test_quem_caiu_rola_o_teste_de_morte_na_vez_dele(campanha, povoar, dados, d20, sucessos, falhas, status):
    """A tela pulava o caído e ninguém rolava nada: ele não morria nem se levantava."""
    a = _caida(povoar)
    dados(d20)
    r = td.combat_action("end_turn", "Bruno")
    s = a["sheet"]
    assert (s["death_saves_sucessos"], s["death_saves_falhas"], a["status"]) == (sucessos, falhas, status)
    assert any("Teste de morte de Ana" in e["msg"] for e in r["snapshot"]["log"])
    assert r["snapshot"]["current"] == ("Ana" if d20 == 20 else "Orc")


def test_terceira_falha_mata_e_terceiro_sucesso_estabiliza(campanha, povoar, dados):
    a = _caida(povoar, death_saves_falhas=2, death_saves_sucessos=2)
    dados(4)
    td.combat_action("end_turn", "Bruno")
    assert a["status"] == "morto"
    memory.campaign["combat_state"]["current_turn_index"] = 0
    a["status"], a["sheet"]["death_saves_sucessos"] = "inconsciente", 2
    dados(15)
    td.combat_action("end_turn", "Bruno")
    assert a["status"] == "estabilizado"


@pytest.mark.parametrize("d10,impedido,bateu", [(4, True, False), (8, True, True), (10, False, False)])
def test_o_heroi_confuso_sorteia_o_turno(campanha, povoar, monkeypatch, d10, impedido, bateu):
    a = criar_ficha("Ana", grupo=True, condicoes=[{"nome": "Confuso", "duracao": 5}])
    b = criar_ficha("Bruno", grupo=True, vida=30, ca=5)
    povoar(a, b)
    monkeypatch.setattr(random, "randint", lambda x, y: d10 if y == 10 else y // 2 + 1)
    iniciar_combate(["Bruno", "Ana"])
    snap = td.combat_action("end_turn", "Bruno")["snapshot"]
    eu = next(c for c in snap["combatants"] if c["name"] == "Ana")
    assert bool(eu["impedido"]) is impedido and (b["sheet"]["vida_atual"] < 30) is bateu
    assert td.combat_action("defend", "Ana")["ok"] is not impedido


def test_esquiva_da_vantagem_em_destreza_e_some_com_quem_esta_preso(campanha, povoar):
    a = criar_ficha("Ana", grupo=True)
    povoar(a, criar_ficha("Orc"))
    iniciar_combate(["Ana", "Orc"])
    td.combat_action("defend", "Ana")
    assert "vantagem: Esquiva" in td._rolar_salvaguarda(a, "destreza", 10)[1]
    orc = memory.campaign["characters"]["orc"]
    assert td._mods_de_ataque(orc, a, False)["desvantagem"]
    a["sheet"]["condicoes"] = [{"nome": "Paralisado", "duracao": 1}]
    assert not td._mods_de_ataque(orc, a, False)["desvantagem"]


# ── O que a tela recebe ─────────────────────────────────────────────────────

def test_a_tela_sabe_do_turno_a_mais_de_quem_dorme_e_do_que_a_condicao_faz(campanha, povoar):
    a = criar_ficha("Ana", grupo=True, classe="ladino", nivel=17, condicoes=[{"nome": "Caído", "duracao": None}],
                    habilidades=[{"nome": "Reflexos do Ladrão", "descricao": "", "custo_mana": 0, "dado": ""}])
    b = criar_ficha("Bruno", grupo=True, condicoes=[{"nome": "Dormindo", "duracao": 5}])
    b["status"] = "dormindo"
    povoar(a, b, criar_ficha("Orc"))
    iniciar_combate(["Ana", "Orc", "Bruno"])
    snap = td.combat_snapshot()
    eu = snap["combatants"][0]
    assert snap["turno_extra"]["curto"] == "Turno +1" and eu["caido"] and eu["pode_acordar"] == ["Bruno"]
    assert "desvantagem" in eu["condicoes_texto"]["Caído"]
    assert td.combat_action("wake", "Ana", "Bruno")["ok"] and b["status"] != "dormindo"
    assert td.combat_action("stand", "Ana")["ok"] and not td.combat_snapshot()["combatants"][0]["caido"]
    td.combat_action("end_turn", "Ana")
    assert td.combat_snapshot()["turno_extra"]["curto"] == "Turno extra"


@pytest.mark.parametrize("magia,quem,modo,pegos", [
    ("Bênção", "Eva, Duda", "c1", {"Eva", "Duda", "Ana"}),
    ("Bênção", "Eva, Duda, Caio, Bruno", "c2", {"Eva", "Duda", "Caio", "Bruno"}),
    ("Auxílio", "Eva, Duda, Caio", "c2", {"Eva", "Duda", "Caio"}),
])
def test_o_jogador_escolhe_quem_recebe_a_magia_de_varios(campanha, povoar, magia, quem, modo, pegos):
    ana = criar_ficha("Ana", grupo=True, classe="clerigo", nivel=9, mana=40,
                      habilidades=[{"nome": magia, "descricao": "", "custo_mana": 2, "dado": ""}])
    povoar(ana, *[criar_ficha(n, grupo=True) for n in ("Bruno", "Caio", "Duda", "Eva")], criar_ficha("Orc"))
    iniciar_combate(["Ana", "Bruno", "Caio", "Duda", "Eva", "Orc"])
    carta = next(h for h in td.combat_snapshot()["combatants"][0]["habilidades"])
    assert carta["alvos_por_modo"][modo] == len(pegos)
    assert td.combat_action("ability", "Ana", quem, ability=magia, weapon=modo)["ok"]
    assert {c["name"] for c in memory.campaign["characters"].values() if c["sheet"].get("efeitos")} == pegos


def test_o_auxilio_que_vence_leva_os_pv_que_deu(campanha, povoar):
    c = criar_ficha("Ana", grupo=True, vida=30, classe="clerigo", nivel=5,
                    habilidades=[{"nome": "Auxílio", "descricao": "", "custo_mana": 3, "dado": ""}])
    povoar(c)
    td.use_ability("Ana", "Auxílio", "Ana")
    assert c["sheet"]["vida_atual"] == 35
    td.advance_time(9)
    assert c["sheet"]["vida_atual"] == td._hp_max_efetivo(c["sheet"]) == 30


def test_bardo_da_coragem_usa_armadura_media_e_escudo(campanha, povoar):
    desc = "Ganha proficiência em armaduras médias, escudo e armas marciais."
    com = criar_ficha("A", grupo=True, classe="bardo",
                      habilidades=[{"nome": "Estilo de Combate (Bardo)", "descricao": desc, "custo_mana": 0, "dado": ""}])
    sem = criar_ficha("B", grupo=True, classe="bardo")
    for peca in ("Brunea", "Escudo"):
        assert td._proficiente_com_armadura(com, peca) and not td._proficiente_com_armadura(sem, peca)
    assert not td._proficiente_com_armadura(com, "Armadura de Placas")


def test_preservar_a_vida_levanta_quem_caiu_e_nao_gasta_a_toa(campanha, povoar):
    nome = "Canalizar Divindade (Preservar Vida)"
    c = criar_ficha("Clara", grupo=True, classe="clerigo", nivel=6,
                    habilidades=[{"nome": nome, "descricao": "", "custo_mana": 0, "dado": ""}])
    b = criar_ficha("Bruno", grupo=True, vida=0, vida_max=30)
    povoar(c, b, criar_ficha("Orc"))
    b["status"] = "inconsciente"
    iniciar_combate(["Clara", "Bruno", "Orc"])
    antes = td.usos_restantes(c, nome)
    td.use_ability("Clara", nome, end_turn=False)
    assert b["sheet"]["vida_atual"] == 15 and b["status"] == "vivo" and td.usos_restantes(c, nome) == antes - 1
    assert "não foi gasto" in td.use_ability("Clara", nome, end_turn=False)
    assert td.usos_restantes(c, nome) == antes - 1


@pytest.mark.parametrize("classe,nome", [
    ("clerigo", "Canalizar Divindade (Encantar Animais e Plantas)"), ("bruxo", "Presença Feérica"),
    ("feiticeiro", "Presença Dracônica")])
def test_presenca_sem_ninguem_por_perto_nao_gasta(campanha, povoar, classe, nome):
    c = criar_ficha("Ana", grupo=True, classe=classe, nivel=18,
                    habilidades=[{"nome": nome, "descricao": "", "custo_mana": 0, "dado": ""}])
    povoar(c)
    antes = td.usos_restantes(c, nome)
    assert "gasto" in td.use_ability("Ana", nome, modo="amedrontar" if classe != "clerigo" else "")
    assert td.usos_restantes(c, nome) == antes and not c["sheet"].get("concentracao")


@pytest.mark.parametrize("classe,tipo", [("mago", "condicao"), ("monge", "passiva")])
def test_mente_vazia_e_magia_no_mago_e_traco_no_monge(campanha, povoar, classe, tipo):
    c = criar_ficha("Ana", grupo=True, classe=classe, nivel=15, mana=60,
                    habilidades=[{"nome": "Mente Vazia", "descricao": "", "custo_mana": 0, "dado": ""}])
    povoar(c)
    r = td.use_ability("Ana", "Mente Vazia", "Ana")
    assert ("é um traço" in r) == (tipo == "passiva")
    assert any(e["nome"] == "Mente Vazia" for e in td._efeitos_de(c)) == (tipo != "passiva")


# ── Alcance das magias, em zonas ────────────────────────────────────────────

def _campo(povoar, magia, zona_do_orc, classe="mago", **k):
    a = criar_ficha("Ana", grupo=True, classe=classe, nivel=11, mana=200,
                    habilidades=[{"nome": magia, "descricao": "", "custo_mana": 0, "dado": ""}], **k)
    povoar(a, criar_ficha("Bia", grupo=True, vida=10, vida_max=60), criar_ficha("Orc", vida=300))
    iniciar_combate(["Ana", "Bia", "Orc"])
    cs = memory.campaign["combat_state"]
    cs["zonas"], cs["turn_economy"] = ["A", "B", "C", "D"], {}
    cs["posicoes"] = {"ana": "A", "bia": zona_do_orc, "orc": zona_do_orc}
    return a


@pytest.mark.parametrize("magia,zonas", [
    ("Toque Chocante", 0), ("Curar Ferimentos", 0), ("Borrifo Venenoso", 0), ("Toque Vampírico", 0),
    ("Mãos Flamejantes", 0), ("Medo", 1), ("Bênção", 1), ("Palavra Curativa", 2), ("Imobilizar Pessoa", 2),
    ("Cone de Frio", 2), ("Mau-Olhado", 2), ("Relâmpago", 3), ("Raio de Fogo", 4), ("Nublar", None),
    ("Inspiração Bárdica", 2), ("Imposição de Mãos", 0)])
def test_quantas_zonas_cada_uma_alcanca(campanha, magia, zonas):
    assert R.zonas_de_alcance({"nome": magia}, criar_ficha("Ana", classe="bardo")) == zonas


@pytest.mark.parametrize("magia,alvo,zona,ok", [
    ("Toque Chocante", "Orc", "A", True), ("Toque Chocante", "Orc", "B", False),
    ("Curar Ferimentos", "Bia", "B", False), ("Imobilizar Pessoa", "Orc", "C", True),
    ("Imobilizar Pessoa", "Orc", "D", False), ("Raio de Fogo", "Orc", "D", True)])
def test_a_magia_longe_demais_e_recusada_sem_gastar(campanha, povoar, magia, alvo, zona, ok):
    a = _campo(povoar, magia, zona)
    a["habilidades"][0]["custo_mana"] = 2
    r = td.combat_action("ability", "Ana", alvo, ability=magia)
    assert r["ok"] == ok and (ok or "FORA DE ALCANCE" in r["message"])
    if not ok:
        assert a["sheet"]["mana_atual"] == 200
        assert not memory.campaign["combat_state"]["turn_economy"].get("acao_usada")
    td.end_combat()
    assert "FORA DE ALCANCE" not in td.use_ability("Ana", magia, alvo)


def test_o_relampago_escolhe_a_zona_e_o_cartao_diz_o_alcance(campanha, povoar):
    _campo(povoar, "Relâmpago", "C")
    memory.campaign["combat_state"]["posicoes"]["bia"] = "A"
    cartao = next(h for c in td.combat_snapshot()["combatants"] if c["name"] == "Ana" for h in c["habilidades"])
    assert (cartao["target_mode"], cartao["alcance_zonas"]) == ("area", 3)
    assert td.combat_action("ability", "Ana", "Orc", ability="Relâmpago")["ok"]
    chs = memory.campaign["characters"]
    assert chs["orc"]["sheet"]["vida_atual"] < 300 and chs["bia"]["sheet"]["vida_atual"] == 10


def test_magia_distante_leva_o_toque_a_zona_vizinha(campanha, povoar):
    a = _campo(povoar, "Toque Chocante", "B", classe="feiticeiro")
    a["sheet"]["efeitos"] = [{"nome": "Magia Distante", "metamagia": "distante", "ate": "fim_do_combate"}]
    assert R.zonas_de_alcance({"nome": "Toque Chocante"}, a) == 1


# ── O que a revisão magia por magia achou ───────────────────────────────────

class Dado:
    """O d20 e os outros dados com valor certo enquanto durar o bloco."""
    def __init__(self, d20=1, outros=3):
        self.d20, self.outros = d20, outros

    def __enter__(self):
        self.antes = random.randint
        random.randint = lambda a, b: self.d20 if b == 20 else max(a, min(b, self.outros))

    def __exit__(self, *_):
        random.randint = self.antes


def _duelo(povoar, magia, modo="", d20=1, alvos="Orc", orc=None, **k):
    a = criar_ficha("Ana", grupo=True, classe="mago", nivel=20, inteligencia=20, mana=300, vida=100,
                    habilidades=[{"nome": magia, "descricao": "", "custo_mana": 0, "dado": ""}], **k)
    a["inventario"] = [{"nome": n, "qtd": 1} for n in ("Pérola negra", "Tiara de jade", "Pó de rubi")]
    povoar(a, criar_ficha("Orc", **{"vida": 300, **(orc or {})}), criar_ficha("Ogro", vida=300))
    iniciar_combate(["Ana", "Orc", "Ogro"])
    memory.campaign["combat_state"]["turn_economy"] = {}
    with Dado(d20=d20, outros=3):
        return td.combat_action("ability", "Ana", alvos, ability=magia, weapon=modo)


def _conds(nome):
    return [c["nome"] for c in memory.campaign["characters"][nome.lower()]["sheet"].get("condicoes") or []]


@pytest.mark.parametrize("magia,dano", [("Relâmpago em Cadeia", 30), ("Respingo Ácido", 12)])
def test_magia_que_salta_pega_o_segundo_alvo(campanha, povoar, magia, dano):
    _duelo(povoar, magia, alvos="Orc, Ogro")
    for n in ("orc", "ogro"):
        assert memory.campaign["characters"][n]["sheet"]["vida_atual"] == 300 - dano


def test_o_respingo_so_pega_quem_esta_colado(campanha, povoar):
    _campo(povoar, "Respingo Ácido", "B")
    memory.campaign["combat_state"]["posicoes"]["bia"] = "A"
    r = td.combat_action("ability", "Ana", "Orc, Bia", ability="Respingo Ácido")
    assert not r["ok"] and "salta de Orc" in r["message"]


@pytest.mark.parametrize("magia,modo,cond", [
    ("Cegueira/Surdez", "", "Cego"), ("Cegueira/Surdez", "surdo@c2", "Surdo"),
    ("Mau-Olhado", "", "Dormindo"), ("Mau-Olhado", "amedrontado", "Amedrontado"),
    ("Mau-Olhado", "adoentado", "Adoentado")])
def test_a_condicao_que_o_jogador_escolhe(campanha, povoar, magia, modo, cond):
    _duelo(povoar, magia, modo)
    assert _conds("Orc") == [cond]
    c = memory.campaign["characters"]["orc"]["sheet"]["condicoes"][0]
    assert bool(c.get("acaba_com_dano")) == (cond == "Dormindo")
    assert bool(c.get("salvaguarda_fim")) == (cond in ("Cego", "Surdo", "Adoentado"))


def test_o_mau_olhado_em_curso_ainda_pergunta_a_condicao(campanha, povoar):
    _duelo(povoar, "Mau-Olhado", "amedrontado")
    h = td.combat_snapshot()["combatants"][0]["habilidades"][0]
    assert h["em_curso"] and [m["id"] for m in h["modos"]] == ["dormindo", "amedrontado", "adoentado"]


def test_sinistro_fere_a_cada_teste_que_falha(campanha, povoar):
    _duelo(povoar, "Sinistro")
    c = memory.campaign["characters"]["orc"]["sheet"]["condicoes"][0]
    assert c["salvaguarda_fim"]["dano"] == "4d10"


def test_a_muralha_de_espinhos_fere_uma_vez_ao_surgir_e_corta_depois(campanha, povoar):
    _duelo(povoar, "Muralha de Espinhos")
    assert memory.campaign["characters"]["orc"]["sheet"]["vida_atual"] == 300 - 21
    e = memory.campaign["combat_state"]["efeitos_de_zona"][0]
    assert (e["dado"], e["tipo_dano"]) == ("7d8", "slashing")


@pytest.mark.parametrize("magia,encobre", [("Tempestade de Granizo", True), ("Névoa Mortal", True),
                                           ("Névoa Fétida", True), ("Raio Lunar", False)])
def test_a_nuvem_encobre_quem_esta_nela(campanha, povoar, magia, encobre):
    _duelo(povoar, magia)
    assert bool(td._zona_obscurecida("Orc")) == encobre


def test_o_metal_atrai_o_toque_chocante(campanha, povoar):
    assert "veste metal" in _duelo(povoar, "Toque Chocante", d20=10,
                                   orc={"equipamentos": {"armadura": "Cota de Malha"}})["message"]
    assert "veste metal" not in _duelo(povoar, "Toque Chocante", d20=10,
                                       orc={"equipamentos": {"armadura": "Armadura de Couro"}})["message"]


@pytest.mark.parametrize("magia,tipo,pior", [("Explosão Solar", "undead", True), ("Explosão Solar", "", False),
                                             ("Praga", "plant", True), ("Bola de Fogo", "undead", False)])
def test_quem_faz_a_salvaguarda_com_desvantagem_pelo_tipo(campanha, povoar, monkeypatch, magia, tipo, pior):
    vistos, de_verdade = [], td._rolar_salvaguarda
    monkeypatch.setattr(td, "_rolar_salvaguarda",
                        lambda *a, **k: vistos.append(k.get("desvantagem")) or de_verdade(*a, **k))
    _duelo(povoar, magia, orc={"tipo": tipo})
    assert bool(vistos[0]) == pior


def test_cobertura_nao_ajuda_contra_a_chama_sagrada(campanha, povoar):
    for magia, ajuda in (("Chama Sagrada", False), ("Respingo Ácido", True)):
        a = criar_ficha("Ana", grupo=True, classe="mago",
                        habilidades=[{"nome": magia, "descricao": "", "custo_mana": 0, "dado": ""}])
        povoar(a, criar_ficha("Orc", vida=90))
        iniciar_combate(["Ana", "Orc"])
        cs = memory.campaign["combat_state"]
        cs["turn_economy"], cs["cobertura"] = {}, {"orc": next(iter(td._COBERTURA))}
        msg = td.combat_action("ability", "Ana", "Orc", ability=magia)["message"]
        assert (td._COBERTURA_NOME[cs["cobertura"]["orc"]] in msg) == ajuda, msg


def test_o_onix_e_o_unguento_tambem_sao_cobrados():
    for magia, custo in (("Criar Mortos-Vivos", 150), ("Visão da Verdade", 25), ("Conhecimento Lendário", 250),
                         ("Círculo de Teletransporte", 50), ("Símbolo", 1000)):
        assert td.componente_caro({"nome": magia})["custo"] == custo


def test_metamorfose_completa_muda_o_corpo_e_guarda_a_mente(campanha, povoar):
    r = _duelo(povoar, "Metamorfose Completa", "lobo atroz", alvos="Ana")
    s = memory.campaign["characters"]["ana"]["sheet"]
    assert r["ok"] and s["_forma_selvagem"]["forma"] == "Lobo Atroz" and s["inteligencia"] == 20
    formas = R._modos_da_polimorfia(R.EFEITOS_DE_MAGIA["Shapechange"])
    assert "objeto" not in formas and "zumbi" not in formas and "elemental do fogo" in formas


def test_a_jaula_de_forca_nao_deixa_resistir(campanha, povoar):
    r = _duelo(povoar, "Jaula de Força", d20=20)
    assert _conds("Orc") == ["Aprisionado"] and "salvaguarda" not in r["message"].split("Orc:")[-1]


def test_teletransporte_pequeno_fora_da_luta_e_narrado(campanha, povoar):
    a = criar_ficha("Ana", grupo=True, classe="mago", nivel=10,
                    habilidades=[{"nome": "Teletransporte Pequeno", "descricao": "", "custo_mana": 0, "dado": ""}])
    povoar(a)
    assert td.conjurar_fora_de_combate("Ana", "Teletransporte Pequeno")["ok"]


def test_resistencia_draconica_da_um_pv_por_nivel(campanha, povoar, monkeypatch):
    a = criar_ficha("Ana", grupo=True, classe="feiticeiro", nivel=3, vida=20)
    povoar(a)
    s = a["sheet"]
    s["feature_choices"] = {"Origem de Feiticeiro": "Linhagem Dracônica"}
    assert "Resistência Dracônica" in td._apply_archetype_features(a, "Origem de Feiticeiro")
    assert (s["vida_max"], s["vida_atual"]) == (23, 23)
    td._apply_archetype_features(a, "Origem de Feiticeiro")
    assert s["vida_max"] == 23                       # não soma de novo
    monkeypatch.setattr(random, "randint", lambda x, y: 4)
    s["xp"] = td.XP_THRESHOLDS[3] - 1
    td.grant_xp("Ana", 1, "teste")
    assert s["nivel"] == 4 and s["vida_max"] == 23 + 4 + td._modifier(s["constituicao"]) + 1


def test_invocacao_a_vontade_vira_magia_sem_mana_na_ficha(campanha, povoar):
    a = criar_ficha("Ana", grupo=True, classe="bruxo", nivel=5, mana=10,
                    habilidades=[{"nome": "Invocações Sobrenaturais", "descricao": "", "custo_mana": 0, "dado": ""}])
    povoar(a)
    vagas = td._vagas_de_magia(a)
    for inv in ("Fiendish Vigor", "Devil's Sight", "Armor of Shadows"):      # três no 5º nível
        assert "aprendeu" in td.set_feature_choice("Ana", "Invocações Sobrenaturais", inv)
    assert "já escolheu 3/3" in td.set_feature_choice("Ana", "Invocações Sobrenaturais", "Beast Speech")
    assert td._vagas_de_magia(a) == vagas            # não ocupa a vaga de magia conhecida
    r = td.conjurar_fora_de_combate("Ana", "Fiendish Vigor (Vitalidade Falsa)", "Ana")
    assert r["ok"] and a["sheet"]["mana_atual"] == 10 and a["sheet"]["vida_temp"] > 0
    td.reconcile_character_archetypes(a)
    nomes = [h["nome"] for h in a["habilidades"]]
    assert nomes.count("Armor of Shadows (Armadura Arcana)") == 1
    td.set_feature_choice("Ana", "Invocações Sobrenaturais", "remove:Armor of Shadows")
    assert "Armor of Shadows (Armadura Arcana)" not in [h["nome"] for h in a["habilidades"]]


@pytest.mark.parametrize("tipo,ve,esperado", [
    ("escuridao", "ana", (True, False)), ("escuridao", "orc", (False, True)),
    ("escuridao", "", (True, True)), ("nevoa", "ana", (True, True))])
def test_quem_ve_na_escuridao_ataca_com_vantagem(campanha, povoar, tipo, ve, esperado):
    _campo(povoar, "Raio de Fogo", "A")
    memory.campaign["combat_state"]["efeitos_de_zona"] = [{"tipo": tipo, "nome": "Escuridão", "zona": "A"}]
    chs = memory.campaign["characters"]
    if ve:
        chs[ve]["sheet"]["feature_choices"] = {"Invocações Sobrenaturais": ["Devil's Sight"]}
    assert td._sem_ver_pela_area(chs["ana"], chs["orc"])[1:] == esperado
    td.attack_roll("Ana", "Orc", "espada longa", 8, end_turn=False)


def test_maestria_de_feitico_sai_na_luta_sem_mana_nenhuma(campanha, povoar):
    a = criar_ficha("Ana", grupo=True, classe="mago", nivel=18, inteligencia=20, mana=0, habilidades=[
        {"nome": "Maestria de Feitiço", "descricao": "", "custo_mana": 0, "dado": ""},
        {"nome": "Mãos Flamejantes", "descricao": "", "custo_mana": 2, "dado": "3d6"}])
    a["sheet"]["feature_choices"] = {"Maestria de Feitiço": ["Mãos Flamejantes"]}
    povoar(a, criar_ficha("Orc", vida=80))
    iniciar_combate(["Ana", "Orc"])
    r = td.combat_action("ability", actor="Ana", ability="Mãos Flamejantes", target="Orc")
    assert r["ok"], r["message"]


def test_a_linha_de_usos_conta_o_uso_que_acabou_de_sair(campanha, povoar):
    a = criar_ficha("Ana", grupo=True, classe="druida", nivel=8,
                    habilidades=[{"nome": "Forma Selvagem", "descricao": "", "custo_mana": 0, "dado": ""}])
    povoar(a, criar_ficha("Orc"))
    iniciar_combate(["Ana", "Orc"])
    r = td.combat_action("ability", actor="Ana", ability="Forma Selvagem", target="Ana", weapon="lobo")
    assert "Usos: 1/2" in r["message"], r["message"]


def test_bruxo_antigo_ganha_a_magia_da_invocacao_ao_carregar(campanha, povoar):
    a = criar_ficha("Ana", grupo=True, classe="bruxo", nivel=3)
    a["sheet"]["feature_choices"] = {"Invocações Sobrenaturais": ["Beast Speech"]}
    povoar(a)
    memory.normalizar_campanha()
    memory.normalizar_campanha()
    assert [h["nome"] for h in a["habilidades"]].count("Beast Speech (Falar com Animais)") == 1


@pytest.mark.parametrize("cond", ["Paralisado", "Dormindo", "Inconsciente", "Petrificado", "Forma Gasosa", ""])
def test_quem_nao_age_tambem_nao_conjura_fora_da_luta(campanha, povoar, cond):
    a = criar_ficha("Ana", grupo=True, classe="clérigo", mana=10,
                    habilidades=[{"nome": "Curar Ferimentos", "descricao": "", "custo_mana": 2, "dado": "1d8"}])
    povoar(a)
    a["sheet"]["condicoes"] = [{"nome": cond, "duracao": 5}] if cond else []
    if not cond:
        a["sheet"]["vida_atual"] = 0                 # caído
    r = td.conjurar_fora_de_combate("Ana", "Curar Ferimentos", "Ana")
    assert not r["ok"] and "não consegue agir" in r["message"]
    assert a["sheet"]["mana_atual"] == 10


def test_silenciado_nao_diz_magia_com_palavra(campanha, povoar):
    a = criar_ficha("Ana", grupo=True, classe="clérigo", mana=10,
                    habilidades=[{"nome": "Curar Ferimentos", "descricao": "", "custo_mana": 2, "dado": "1d8"}])
    povoar(a)
    a["sheet"]["condicoes"] = [{"nome": "Silenciado", "duracao": 5}]
    r = td.conjurar_fora_de_combate("Ana", "Curar Ferimentos", "Ana")
    assert not r["ok"] and "silenciado" in r["message"] and a["sheet"]["mana_atual"] == 10


def test_a_chama_arremessada_vai_ate_a_zona_vizinha():
    assert R.zonas_de_alcance({"nome": "Criar Chamas"}) == 1
