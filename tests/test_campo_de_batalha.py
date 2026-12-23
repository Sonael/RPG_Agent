"""
test_campo_de_batalha.py
O campo de batalha como mapa: caminhos, tipos de lugar, objetos que se usam e os
campos prontos (rpg/campo.py).

O que não pode quebrar: uma luta sem caminhos é a fila de sempre, e nada que o
motor recusa gasta o turno do jogador.
"""
import re
from pathlib import Path

import pytest

from rpg import campo, memory, tools_dnd as td

from conftest import criar_ficha, iniciar_combate

RAIZ = Path(__file__).resolve().parent.parent
TAVERNA = dict(zones="Entrada, Salão, Mezanino, Cozinha, Balcão",
               links="Entrada-Salão, Salão-Mezanino, Salão-Balcão, Balcão-Cozinha, Mezanino-Cozinha",
               features="Mezanino: alto",
               objects="Salão: lustre, mesa; Balcão: garrafas; Cozinha: fogão")
PONTE = dict(zones="Estrada, Ponte, Rio, Margem", links="Estrada-Ponte, Estrada-Rio, Ponte-Margem, Rio-Margem",
             features="Ponte: estreito; Rio: difícil", objects="Ponte: parapeito quebrado > Rio")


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


def _vida(nome):
    return memory.campaign["characters"][memory.char_key(nome)]["sheet"]["vida_atual"]


def _salva(monkeypatch, passa):
    monkeypatch.setattr(td, "_rolar_salvaguarda", lambda *a, **k: (passa, "teste"))


def _disputa(monkeypatch, vence):
    from rpg import manobras
    monkeypatch.setattr(manobras, "_disputa", lambda a, b: (vence, "disputa"))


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


# ── Os objetos ──────────────────────────────────────────────────────────────

def test_a_mesa_protege_e_custa_o_movimento(luta):
    cs = luta(TAVERNA, {"Aria": "Salão"})
    r = td.combat_action("objeto", "Aria", item="mesa")
    assert r["ok"] and "vira a mesa" in r["message"]
    assert cs["turn_economy"]["movimento_usado"] and not cs["turn_economy"]["acao_usada"]
    assert td._cobertura_contra(memory.campaign["characters"]["arqueiro"], memory.campaign["characters"]["aria"], True)[1] == 2
    r = td.combat_action("objeto", "Aria", item="mesa")
    assert not r["ok"], "já se moveu"
    td._por_zona("Aria", "Entrada")
    assert not td._cobertura_de(memory.campaign["characters"]["aria"]), "saiu de trás dela"


def test_o_lustre_cai_uma_vez_e_em_todo_mundo_la(luta, monkeypatch):
    cs = luta(TAVERNA, {"Aria": "Mezanino", "Bran": "Salão", "Goblin": "Salão", "Arqueiro": "Cozinha"})
    _salva(monkeypatch, False)
    o = next(x for x in campo.para_a_tela("Aria")["objetos"] if x["id"] == "lustre")
    assert o["pode"] and o["lugares"] == ["Salão"] and o["aliados"] == ["Bran"], "a tela avisa do aliado"
    r = td.combat_action("objeto", "Aria", item="lustre")
    assert r["ok"] and _vida("Goblin") < 40 and _vida("Bran") < 40 and _vida("Arqueiro") == 40 and _vida("Aria") == 40
    assert cs["turn_economy"]["acao_usada"]
    cs["turn_economy"]["acao_usada"] = False
    r = td.combat_action("objeto", "Aria", item="lustre")
    assert not r["ok"] and "Já caiu" in r["message"] and not cs["turn_economy"]["acao_usada"]


def test_quem_passa_na_salvaguarda_escapa(luta, monkeypatch):
    luta(TAVERNA, {"Aria": "Mezanino", "Goblin": "Salão"})
    _salva(monkeypatch, True)
    td.combat_action("objeto", "Aria", item="lustre")
    assert _vida("Goblin") == 40


def test_de_longe_nao_da_e_nada_se_gasta(luta):
    cs = luta(TAVERNA, {"Goblin": "Salão"})
    r = td.combat_action("objeto", "Aria", item="lustre")
    assert not r["ok"] and "Só de Salão ou Mezanino" in r["message"]
    assert not cs["turn_economy"]["acao_usada"] and not cs["objetos"][0]["usado"]


def test_o_balcao_pega_fogo_ate_o_fim(luta, monkeypatch):
    cs = luta(TAVERNA, {"Aria": "Salão", "Goblin": "Balcão", "Arqueiro": "Cozinha"})
    _salva(monkeypatch, False)
    assert td.combat_action("objeto", "Aria", item="garrafas")["ok"]
    antes = _vida("Goblin")
    assert antes < 40 and td._efeitos_de_zona("Balcão")[0]["nome"] == "Fogo"
    from rpg import sustentadas
    td._por_zona("Arqueiro", "Balcão")
    sustentadas.ao_mudar_de_zona(memory.campaign["characters"]["arqueiro"])
    assert _vida("Arqueiro") < 40, "quem entra se queima"
    assert "Fogo" in td.combat_snapshot()["zonas_efeito"]["Balcão"]
    assert cs["efeitos_de_zona"][0]["ate_rodada"] > 1000


@pytest.mark.parametrize("vence", [True, False])
def test_empurrar_no_fogao(luta, monkeypatch, vence):
    cs = luta(TAVERNA, {"Aria": "Cozinha", "Goblin": "Cozinha"})
    _disputa(monkeypatch, vence)
    assert td.combat_action("objeto", "Aria", item="fogao")["ok"]
    assert (_vida("Goblin") < 40) is vence and _vida("Aria") == 40
    assert cs["turn_economy"]["acao_usada"], "tentar também gasta"
    assert not next(o for o in cs["objetos"] if o["id"] == "fogao")["usado"], "o fogão continua lá"


def test_dois_inimigos_pedem_a_escolha(luta):
    cs = luta(TAVERNA, {"Aria": "Cozinha", "Goblin": "Cozinha", "Arqueiro": "Cozinha"})
    r = td.combat_action("objeto", "Aria", item="fogao")
    assert not r["ok"] and "escolha quem" in r["message"] and not cs["turn_economy"]["acao_usada"]
    assert td.combat_action("objeto", "Aria", "Arqueiro", item="fogao")["ok"]


@pytest.mark.parametrize("vence,cai", [(True, "Goblin"), (False, "Aria")])
def test_na_beirada_quem_perde_cai(luta, monkeypatch, vence, cai):
    luta(PONTE, {"Aria": "Ponte", "Goblin": "Ponte"})
    _disputa(monkeypatch, vence)
    td.combat_action("objeto", "Aria", item="parapeito quebrado")
    assert td._zona_de(cai) == "Rio" and _vida(cai) < 40
    outro = "Aria" if cai == "Goblin" else "Goblin"
    assert td._zona_de(outro) == "Ponte" and _vida(outro) == 40


def test_fora_da_vez_ninguem_usa(luta):
    luta(TAVERNA, {"Bran": "Mezanino", "Goblin": "Salão"})
    assert not td.combat_action("objeto", "Bran", item="lustre")["ok"] and _vida("Goblin") == 40


def test_o_inimigo_tambem_derruba_o_lustre(luta, monkeypatch):
    luta(TAVERNA, {"Aria": "Salão", "Bran": "Salão", "Goblin": "Mezanino", "Arqueiro": "Balcão"}, vez="Goblin")
    _salva(monkeypatch, False)
    npc = memory.campaign["characters"]["goblin"]
    assert campo.jogada_do_inimigo(npc) == ("lustre", "Salão")
    r = td.execute_npc_turn("Goblin")
    assert "derruba: Lustre" in r and _vida("Aria") < 40 and _vida("Bran") < 40
    td._por_zona("Arqueiro", "Salão")
    assert campo.jogada_do_inimigo(npc) is None


def test_o_inimigo_nao_acerta_os_seus_e_bicho_nao_corta_corda(luta):
    luta(TAVERNA, {"Aria": "Salão", "Bran": "Salão", "Goblin": "Mezanino", "Arqueiro": "Salão"})
    npc = memory.campaign["characters"]["goblin"]
    assert campo.jogada_do_inimigo(npc) is None
    td._por_zona("Arqueiro", "Balcão")
    npc["sheet"]["tipo_criatura"] = npc["sheet"]["tipo"] = npc["sheet"]["raca"] = "beast"
    assert campo.jogada_do_inimigo(npc) is None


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
    assert {(o["desenho"], o["zona"]) for o in cs["objetos"]} >= {("lustre", "Salão"), ("mesa", "Salão"), ("barril", "Porão")}


def test_o_que_o_mestre_disse_fica(luta):
    cs = luta(TAVERNA)
    antes = (cs["ligas"], cs["tipos"], [o["id"] for o in cs["objetos"]])
    td.dividir_o_campo_se_faltou()
    assert antes == (cs["ligas"], cs["tipos"], [o["id"] for o in cs["objetos"]])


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
    assert len(cs["ligas"]) == 5 and len(cs["objetos"]) == 4 and td._zona_de("Goblin") == "Cozinha"


@pytest.mark.parametrize("cena", list(campo.PRONTOS))
def test_todo_campo_pronto_esta_inteiro(cena):
    _, zonas, descs, links, tipos, objs, atirador = campo.PRONTOS[cena]
    zs = [z.strip() for z in zonas.split(",")]
    pares, avisos = campo.ler_ligas(links, zs)
    objetos, avisos_o = campo.ler_objetos(objs, zs)
    assert not avisos and not avisos_o and len(descs.split(";")) == len(zs) <= 6
    assert campo._distancias(zs, pares, zs[0])[zs[-1]] == 2, "nem colado, nem três turnos andando"
    assert campo.ler_tipos(tipos, zs).get(atirador) == "alto"
    assert len({o["tipo"] for o in objetos}) >= 3 and any(o["tipo"] == "protege" for o in objetos)
    assert cena in campo._ORDEM and cena in campo._ABRIGO


def test_todo_objeto_tem_desenho():
    js = (RAIZ / "static/js/campo.js").read_text(encoding="utf-8")
    desenhos = set(re.findall(r"^    (\w+): \(", js[js.index("const OBJ = {"):js.index("const PEQUENO")], re.M))
    assert {l[3] for l in campo._OBJ} | {"virada"} <= desenhos
    for nome in [l[1] for l in campo._OBJ] + list(campo._ABRIGO.values()):
        assert campo._ficha_do_objeto(nome, "X"), nome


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
    assert len(quadro["campo"]["lugares"]) == 5 and len(quadro["campo"]["objetos"]) == 4


def test_sem_lugares_nao_ha_mapa(luta):
    luta()
    assert td.combat_snapshot()["campo"] == {}


# ── O que a narração citou ──────────────────────────────────────────────────

def _objs():
    return {o["desenho"]: o for o in memory.campaign["combat_state"]["objetos"]}


def test_a_mesa_narrada_e_esquecida_aparece(luta):
    luta(dict(TAVERNA, objects="Balcão: garrafas"))
    td.dividir_o_campo_se_faltou("Vocês largam as canecas sobre a mesa de carvalho. No salão, um lustre range no teto.")
    o = _objs()
    assert o["mesa"]["nome"] == "Mesa" and o["lustre"]["zona"] == "Salão" and o["garrafas"]["zona"] == "Balcão"
    r = td.combat_action("objeto", "Aria", item="mesa") if td._zona_de("Aria") == o["mesa"]["zona"] else None
    td._por_zona("Aria", o["mesa"]["zona"])
    assert r or td.combat_action("objeto", "Aria", item="mesa")["ok"], "entra valendo, não só desenhada"


def test_a_frase_diz_o_lugar(luta):
    luta(dict(TAVERNA, objects="Balcão: garrafas"))
    td.dividir_o_campo_se_faltou("Na cozinha, uma mesa coberta de farinha. A lareira crepita na entrada.")
    assert _objs()["mesa"]["zona"] == "Cozinha" and _objs()["fogao"]["zona"] == "Entrada"
    assert _objs()["fogao"]["nome"] == "Lareira"


def test_o_que_ja_esta_no_campo_nao_dobra(luta):
    cs = luta(TAVERNA)
    antes = [(o["id"], o["zona"]) for o in cs["objetos"]]
    td.dividir_o_campo_se_faltou("As mesas viradas, o lustre, as garrafas e o fogão: tudo no lugar. Ele se apoia no balcão.")
    assert [(o["id"], o["zona"]) for o in cs["objetos"]] == antes


def test_o_do_mestre_nunca_sai_e_o_limite_vale(luta):
    cs = luta(dict(TAVERNA, objects="Salão: lustre, mesa; Balcão: garrafas; Cozinha: fogão; Entrada: barris; Mezanino: parapeito"))
    antes = [o["id"] for o in cs["objetos"]]
    assert len(antes) == campo.MAX_OBJETOS
    td.dividir_o_campo_se_faltou("Um sino, um braseiro e uma estátua enfeitam o salão.")
    assert [o["id"] for o in cs["objetos"]] == antes


def test_no_campo_pronto_o_narrado_toma_a_vaga(luta):
    luta()
    memory.campaign["current_location"] = "Taverna do Javali"
    td.dividir_o_campo_se_faltou("Uma estátua de bronze, um sino e um braseiro dividem o salão com as mesas.")
    o = _objs()
    assert {"estatua", "sino", "braseiro", "mesa"} <= set(o) and len(o) <= campo.MAX_OBJETOS
    zonas = [x["zona"] for x in o.values()]
    assert max(zonas.count(z) for z in zonas) <= 2, "cabe no desenho"


@pytest.mark.parametrize("texto", [
    "Não há mesas, nem lustre algum.", "O salão está sem mesas.", "Ele cai como uma estátua.",
    "Um corredor de pedra e uma ponte de rochas.", "O ilustre barão falta no instante restante.",
    "“Vou virar essa mesa!”, ele grita.", "— Eu quebro a mesa na sua cabeça.", "A mesa em pedaços fuma no chão.",
    "Vocês andam por cerca de vinte minutos.", "A fonte da corrupção pulsa.", "Uma cortina de neblina cobre tudo.",
    "Uma coluna de fumaça sobe da fenda na rocha.", "Ele segura uma das caixas.", "A estação é enorme.", "", None,
])
def test_o_que_a_prosa_nao_poe_no_campo(texto):
    assert campo._citados(texto or "") == []


@pytest.mark.parametrize("texto,nomes", [
    ("Não há saída, só mesas viradas.", ["mesas viradas"]), ("Um porão cheio de barris.", ["barris"]),
    ("Atrás do balcão, o taverneiro.", ["balcão"]), ("Ele se apoia na cerca de madeira.", ["cerca"]),
    ("Pedras soltas no alto do barranco; uma carroça tombada.", ["Pedras soltas", "carroça"]),
    ("**Lareira** acesa e *tapeçarias* gastas.", ["Lareira", "tapeçarias"]),
])
def test_o_que_ela_poe(texto, nomes):
    assert [n for n, _ in campo._citados(texto)] == nomes
    assert all(campo._ficha_do_objeto(n, "X") for n in nomes)


def test_a_narracao_nao_mexe_na_luta_em_andamento(luta):
    cs = luta(dict(TAVERNA, objects="Balcão: garrafas"))
    cs["agiram"] = ["Aria"]
    td.dividir_o_campo_se_faltou("Uma mesa no salão.")
    assert [o["id"] for o in cs["objetos"]] == ["garrafas"]
    cs["agiram"] = []
    td.dividir_o_campo_se_faltou("Uma mesa no salão.")
    td.dividir_o_campo_se_faltou("Um sino no salão.")
    assert [o["id"] for o in cs["objetos"]] == ["garrafas", "mesa"], "uma vez só"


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


def test_a_resposta_do_mestre_chega_ao_campo(luta):
    import server
    luta(dict(TAVERNA, objects="Balcão: garrafas"))
    sess = {"montando": True}
    server._campo_pronto(sess, "Uma mesa pesada ocupa o salão.")
    assert _objs()["mesa"]["zona"] == "Salão" and sess["montando"] is False
