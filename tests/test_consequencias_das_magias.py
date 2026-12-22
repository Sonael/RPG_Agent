"""
O que a magia deixa além do dano, e por quanto tempo: a falha que empurra ou
cega, o medo que fere a cada turno, o ácido que fica, o tempo parado — e o
relógio, que encerra fora da luta o que antes ficava na ficha para sempre.
"""
import random

import pytest

from conftest import criar_ficha, iniciar_combate
from rpg import memory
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


def fim(nome):
    """O turno de `nome` acaba."""
    vez(nome)
    return td.next_turn()


def nome_pt(srd):
    from rpg import compendio
    return compendio.magia(srd)["nome"]


# ── Toda condição que o motor aplica tem texto (sem ele, a magia virava narração) ──

def test_toda_condicao_do_motor_tem_explicacao():
    from rpg import resolucao
    sem = [c for c in td.CONDITION_EFFECTS if not resolucao.texto_da_condicao(c)]
    assert not sem, f"a tela não explica: {sem}"
    aplicadas = {v["condition"].lower() for k, v in td.CONTROL_SPELL_EFFECTS.items()} - {
        "morto", "transformado", "silenciado", "enfeitiçado", "dominado"}
    fora = [c for c in aplicadas if resolucao.norm(c) not in {resolucao.norm(k) for k in resolucao.TEXTO_DA_CONDICAO}]
    assert not fora, f"a magia destas cai em 'o Mestre decide': {fora}"


@pytest.mark.parametrize("srd,condicao", [
    ("Stinking Cloud", "enjoado"), ("Eyebite", "dormindo"), ("Hideous Laughter", "gargalhando"),
    ("Command", "sob comando"), ("Reverse Gravity", "levitando"), ("Phantasmal Killer", "amedrontado"),
    ("Weird", "amedrontado"),
])
def test_a_magia_aplica_a_condicao(luta, dados, srd, condicao):
    nome = nome_pt(srd)
    luta(mago("Mira", nome, nivel=20), orc(vida=200))
    dados(1)
    r = usar("Mira", nome, "Orc")
    assert r["ok"], r["message"]
    assert condicao in conds("Orc"), r["message"]
    assert st("Orc")["vida_atual"] == 200            # nenhuma delas fere ao ser conjurada


# ── Riso Histérico e Comando ─────────────────────────────────────────────────

def test_riso_histerico_derruba_e_tira_o_turno(luta, dados):
    nome = nome_pt("Hideous Laughter")
    luta(mago("Mira", nome), orc())
    dados(1)
    usar("Mira", nome, "Orc")
    assert {"gargalhando", "caido"} <= conds("Orc")
    assert td._has_condition_effect(ch("Orc"), "no_actions")
    dados(20)
    fim("Orc")                                       # passou na salvaguarda do fim do turno
    assert "gargalhando" not in conds("Orc")


def test_quem_se_fere_rindo_testa_de_novo_com_vantagem(luta, dados):
    nome = nome_pt("Hideous Laughter")
    luta(mago("Mira", nome), orc())
    dados(1)
    usar("Mira", nome, "Orc")
    dados(20)
    r = td._apply_damage(ch("Orc"), 5, "slashing", source_name="Mira")
    assert "gargalhando" not in conds("Orc"), r["notas"]


def test_comando_custa_um_turno_e_acaba(luta, dados):
    nome = nome_pt("Command")
    luta(mago("Mira", nome), orc())
    dados(1)
    usar("Mira", nome, "Orc")
    assert td._has_condition_effect(ch("Orc"), "no_actions")
    fim("Orc")
    assert "sob comando" not in conds("Orc")


def test_comando_nao_afeta_morto_vivo(luta, dados):
    nome = nome_pt("Command")
    luta(mago("Mira", nome), orc("Zumbi", tipo="morto-vivo"))
    dados(1)
    antes = st("Mira")["mana_atual"]
    r = usar("Mira", nome, "Zumbi")
    assert not r["ok"] and st("Mira")["mana_atual"] == antes


# ── Dano que continua ────────────────────────────────────────────────────────

def test_assassino_fantasmagorico_fere_a_cada_falha(luta, dados):
    nome = nome_pt("Phantasmal Killer")
    luta(mago("Mira", nome), orc())
    dados(1, 5)
    usar("Mira", nome, "Orc")
    fim("Orc")
    assert st("Orc")["vida_atual"] == 80 - 20        # 4d10, todos 5
    dados(20)
    fim("Orc")
    assert st("Orc")["vida_atual"] == 60 and "amedrontado" not in conds("Orc")


def test_flecha_acida_queima_no_fim_do_turno_e_respinga_ao_errar(luta, dados):
    nome = nome_pt("Acid Arrow")
    luta(mago("Mira", nome), orc())
    dados(15, 3)
    usar("Mira", nome, "Orc")
    assert st("Orc")["vida_atual"] == 80 - 12        # 4d4
    fim("Orc")
    assert st("Orc")["vida_atual"] == 68 - 6         # mais 2d4 no fim do turno dele
    fim("Orc")
    assert st("Orc")["vida_atual"] == 62             # uma vez só
    vez("Mira")
    dados(1, 3)
    usar("Mira", nome, "Orc")
    assert st("Orc")["vida_atual"] == 62 - 6         # errou: metade, sem o ácido que fica
    fim("Orc")
    assert st("Orc")["vida_atual"] == 56


def test_carne_para_pedra_pede_tres_falhas(luta, dados):
    nome = nome_pt("Flesh to Stone")
    luta(mago("Mira", nome, nivel=20), orc())
    dados(1)
    usar("Mira", nome, "Orc")
    assert "contido" in conds("Orc")
    fim("Orc"), fim("Orc")
    assert "petrificado" not in conds("Orc")
    fim("Orc")
    assert "petrificado" in conds("Orc") and "contido" not in conds("Orc")
    td.end_combat()
    assert "petrificado" in conds("Orc")             # pedra não passa com o fim da luta


def test_carne_para_pedra_solta_com_tres_sucessos(luta, dados):
    nome = nome_pt("Flesh to Stone")
    luta(mago("Mira", nome, nivel=20), orc())
    dados(1)
    usar("Mira", nome, "Orc")
    dados(20)
    fim("Orc"), fim("Orc")
    assert "contido" in conds("Orc")
    fim("Orc")
    assert "contido" not in conds("Orc")


# ── A falha que traz mais que o dano ─────────────────────────────────────────

@pytest.mark.parametrize("srd,condicao", [
    ("Sunbeam", "cego"), ("Sunburst", "cego"), ("Earthquake", "caido"), ("Storm of Vengeance", "surdo")])
def test_falhar_traz_a_condicao(luta, dados, srd, condicao):
    nome = nome_pt(srd)
    luta(mago("Mira", nome, nivel=20), orc(vida=300))
    dados(1)
    r = usar("Mira", nome, "Orc")
    assert condicao in conds("Orc"), r["message"]
    assert st("Orc")["vida_atual"] < 300


def test_passar_na_salvaguarda_nao_cega(luta, dados):
    nome = nome_pt("Sunburst")
    luta(mago("Mira", nome, nivel=20), orc(vida=300, constituicao=30))
    dados(20)
    usar("Mira", nome, "Orc")
    assert "cego" not in conds("Orc")


def test_onda_trovejante_empurra_para_a_zona_vizinha(luta, dados):
    nome = nome_pt("Thunderwave")
    luta(mago("Mira", nome), orc())
    td.set_battlefield("Salão, Pátio")
    memory.campaign["combat_state"]["posicoes"] = {"mira": "Salão", "orc": "Salão"}
    vez("Mira")
    dados(1)
    r = usar("Mira", nome, "Orc")
    assert td._zona_de("Orc") == "Pátio", r["message"]


def test_toque_arrepiante_impede_a_cura_ate_o_proximo_turno(luta, dados):
    luta(mago("Mira", nome_pt("Chill Touch"), nome_pt("Cure Wounds")), orc())
    dados(15)
    usar("Mira", nome_pt("Chill Touch"), "Orc")
    vida = st("Orc")["vida_atual"]
    assert "não pega" in td._curar_um(ch("Mira"), ch("Orc"), {}, 10, 1, 8, 0, 1)
    assert st("Orc")["vida_atual"] == vida
    vez("Mira")
    assert not td.sem_cura(ch("Orc"))


def test_ferir_nao_mata(luta, dados):
    nome = nome_pt("Harm")
    luta(mago("Mira", nome, nivel=20), orc(vida=20))
    dados(1, 6)
    usar("Mira", nome, "Orc")
    assert st("Orc")["vida_atual"] == 1 and ch("Orc")["status"] != "morto"


def test_guardiao_da_fe_fica_e_some_depois_de_sessenta(luta, dados):
    nome = nome_pt("Guardian of Faith")
    luta(mago("Mira", nome), orc(vida=300))
    dados(1)
    usar("Mira", nome, "Orc")
    for _ in range(6):
        vez("Orc")
    assert st("Orc")["vida_atual"] == 300 - 60


def test_bola_de_fogo_controlavel_explode_sem_prender_a_concentracao(luta, dados):
    nome = nome_pt("Delayed Blast Fireball")
    luta(mago("Mira", nome, nivel=20), orc())
    dados(1)
    usar("Mira", nome, "Orc")
    assert not st("Mira").get("concentracao")


# ── Parar o Tempo ────────────────────────────────────────────────────────────

def test_parar_o_tempo_da_turnos_seguidos(luta, dados):
    nome = nome_pt("Time Stop")
    luta(mago("Mira", nome, nivel=20), orc())
    dados(10, 2)
    r = usar("Mira", nome)
    assert "3 turnos" in r["message"], r["message"]
    cs = memory.campaign["combat_state"]
    for resta in (2, 1, 0):
        cs["turn_auto_advanced"] = False
        td.next_turn()
        assert td._combat_current_actor() == "Mira"
        assert not cs["turn_economy"]["acao_usada"] and cs["tempo_parado"]["restam"] == resta
    td.next_turn()
    assert td._combat_current_actor() == "Orc" and "tempo_parado" not in cs


def test_afetar_outro_faz_o_tempo_voltar(luta, dados):
    parar, raio = nome_pt("Time Stop"), nome_pt("Fire Bolt")
    luta(mago("Mira", parar, raio, nivel=20), orc(vida=300))
    dados(10, 2)
    usar("Mira", parar)
    memory.campaign["combat_state"]["turn_auto_advanced"] = False
    td.next_turn()
    dados(15, 2)
    r = usar("Mira", raio, "Orc")
    assert r["ok"], r["message"]
    assert "tempo_parado" not in memory.campaign["combat_state"]


# ── Magias de quem conjura para si, e as armadilhas ──────────────────────────

def test_contato_extraplanar_testa_quem_conjura(campanha, povoar, dados):
    nome = nome_pt("Contact Other Plane")
    povoar(mago("Mira", nome, vida=60), orc())
    dados(1, 3)
    r = td.conjurar_fora_de_combate("Mira", nome, "Orc")
    assert r["ok"], r["message"]
    assert st("Mira")["vida_atual"] == 60 - 18 and "mente quebrada" in conds("Mira")
    assert st("Orc")["vida_atual"] == 80
    td.advance_time(24)
    td.long_rest("Mira")
    assert "mente quebrada" not in conds("Mira")


def test_glifo_nao_pede_teste_ao_ser_posto(campanha, povoar, dados):
    nome = nome_pt("Glyph of Warding")
    povoar(mago("Mira", nome, inventario=[{"nome": "Diamante", "qtd": 3}]), orc())
    dados(1)
    assert "INT" not in td.conjurar_fora_de_combate("Mira", nome, "Orc")["message"].split("Dia ")[0]


# ── O relógio fora da luta ───────────────────────────────────────────────────

def test_os_minutos_do_relogio_contam(campanha, povoar):
    povoar(mago())
    antes = td.minutos_do_mundo()
    td.avancar_minutos(10, "ritual")
    assert td.minutos_do_mundo() - antes == 10


def test_a_magia_lancada_fora_da_luta_acaba_com_o_tempo(campanha, povoar, dados):
    curta, longa = nome_pt("Blindness/Deafness"), nome_pt("Barkskin")
    povoar(mago("Mira", curta, longa), orc())
    dados(1)
    assert td.conjurar_fora_de_combate("Mira", curta, "Orc")["ok"]
    assert td.conjurar_fora_de_combate("Mira", longa, "Mira")["ok"]
    assert "cego" in conds("Orc") and st("Mira")["concentracao"]
    antes = td.condicoes_com_prazo()
    acabou = td.passar_condicoes_fora_da_luta(antes, 0)      # uma cena sem relógio: um minuto
    assert "cego" not in conds("Orc") and any("Orc" in x for x in acabou)
    assert st("Mira")["concentracao"]                        # Pele de Árvore dura uma hora
    texto = td.advance_time(1)
    assert not st("Mira")["concentracao"] and "concentração" in texto
    assert not td._efeitos_de(ch("Mira"))


def test_a_bencao_lancada_antes_da_luta_vale_nela(campanha, povoar, dados):
    nome = nome_pt("Bless")
    povoar(mago("Mira", nome), orc())
    assert td.conjurar_fora_de_combate("Mira", nome, "Mira")["ok"]
    antes = td.condicoes_com_prazo()
    iniciar_combate(["Mira", "Orc"])
    assert td.passar_condicoes_fora_da_luta(antes, 0) == []
    assert any(e["nome"] == nome for e in td._efeitos_de(ch("Mira")))


def test_a_tela_diz_quando_a_condicao_acaba(luta, dados):
    nome = nome_pt("Hold Person")
    luta(mago("Mira", nome), orc())
    dados(1)
    usar("Mira", nome, "Orc")
    prazo = td._prazo_da_condicao(next(x for x in st("Orc")["condicoes"] if isinstance(x, dict)))
    assert "SAB" in prazo and "Mira se concentrar" in prazo
