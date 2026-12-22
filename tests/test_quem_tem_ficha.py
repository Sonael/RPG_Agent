"""
test_quem_tem_ficha.py

Quem tem ficha (rpg/fichas.py) e quando um objetivo da missão rápida vale.

Da primeira missão jogada: o vilão "Zix, o Rabiscador" lutou como dois
genéricos de 12 de vida ("Zix" e "o Rabiscador"), e o objetivo "Libertar o
Arquivista" foi marcado quando o grupo só disse que ia atacar.
"""
import copy
import json

import pytest

from rpg import decisao, epilogo, fichas, memory, rapida, tools_dnd as td

from conftest import criar_ficha
from test_rapida import ROTEIRO

VILAO = "Zix, o Rabiscador"


def _roteiro(**luta):
    r = copy.deepcopy(ROTEIRO)
    r["antagonista"] = {"nome": VILAO, "quem_e": "Um diabrete de tinta", "quer": "o livro", "luta": {
        "jeito": "magia", "golpe": "Jorro de tinta", "dano": "ácido", "tipo": "corruptor",
        "poder": "Página em Branco", **luta}}
    r["inimigos"] = [{"nome": "Construto de Pergaminho", "jeito": "forca", "golpe": "Corte de papel",
                      "dano": "cortante", "tipo": "construto", "forca": "fraca"}]
    return r


def _missao(perigo="medio", dnd=True, **luta):
    rascunho = {"missao": {"titulo": "A Biblioteca", "gancho": "g", "perigo": perigo}, "genero": "fantasia",
                "tamanho": "curta", "dnd": dnd, "roteiro": rapida.limpar_roteiro(_roteiro(**luta), "curta", dnd)}
    nova = rapida.montar_campanha(rascunho)
    camp = memory._active_campaign()
    camp.update({k: v for k, v in nova.items() if k != "characters"})
    for nome, ch in nova["characters"].items():
        camp["characters"][nome] = {**ch, **criar_ficha(ch["name"], grupo=True, nivel=3), "name": ch["name"]}
    return camp


def _ficha(nome):
    return memory.campaign["characters"][memory.char_key(nome)]


# ── Os nomes ──────────────────────────────────────────────────────────────

def test_a_virgula_do_nome_nao_separa(campanha):
    _missao()
    assert fichas.lista_de_nomes(f"Iara, Bento, {VILAO}, Dalva") == ["Iara", "Bento", VILAO, "Dalva"]
    assert fichas.lista_de_nomes("Zix,o Rabiscador") == ["Zix, o Rabiscador"]
    assert fichas.lista_de_nomes(["A", " B ", ""]) == ["A", "B"]
    assert fichas.lista_de_nomes("Ana, Beto") == ["Ana", "Beto"]


def test_o_apelido_e_a_mesma_pessoa(campanha, povoar):
    povoar(criar_ficha("Orlan, o Velho"), criar_ficha("Guarda da Ponte"), criar_ficha("Guarda da Torre"))
    assert fichas.nome_de_quem_luta("Orlan") == fichas.nome_de_quem_luta("o velho") == "Orlan, o Velho"
    assert fichas.nome_de_quem_luta("Guarda") == "Guarda", "entre dois, não adivinha"
    _ficha("Orlan, o Velho")["status"] = "morto"
    assert fichas.nome_de_quem_luta("Orlan") == "Orlan"


# ── O vilão ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("chamada", [f"Iara, Bento, Dalva, {VILAO}", "Iara, Bento, Dalva, Zix"])
def test_o_vilao_entra_inteiro_e_com_a_ficha_dele(campanha, chamada):
    _missao()
    saida = td.roll_initiative(chamada)
    ordem = memory.campaign["combat_state"]["initiative_order"]
    assert sorted(ordem) == ["Bento", "Dalva", "Iara", VILAO], saida
    v = _ficha(VILAO)
    s = v["sheet"]
    assert s["vida_max"] >= 60 and s["multiattack"] == 2 and s["cr"] == "3"
    assert s["ataques"][0]["nome"] == "Jorro de tinta" and s["ataques"][0]["tipo"] == "acid"
    assert v["habilidades"][0]["nome"] == "Página em Branco"
    assert memory.lado_no_combate(v) == "inimigo"
    assert f"{s['vida_max']} PV" in saida


def test_o_vilao_que_ja_conversou_tambem(campanha):
    _missao()
    memory.campaign["characters"]["zix, o rabiscador"] = {"name": VILAO, "status": "vivo", "sheet": None}
    rapida.depois_do_turno("oi")
    assert _ficha(VILAO)["sheet"]["vida_max"] >= 60, "apareceu: ganha a ficha dele"
    td.roll_initiative(f"Iara, {VILAO}", allies="Iara")
    assert memory.lado_no_combate(_ficha(VILAO)) == "inimigo"


def test_antes_de_aparecer_ninguem_o_ve(campanha):
    _missao()
    rapida.depois_do_turno("oi")
    assert memory.char_key(VILAO) not in memory.campaign["characters"]


def test_o_goblin_nao_toma_o_lugar_do_vilao(campanha):
    _missao()
    assert "já tem a ficha" in td.spawn_monster("goblin", display_name="Zix")
    vida = _ficha(VILAO)["sheet"]["vida_max"]
    assert "já tem a ficha" in td.create_character_sheet(VILAO, "mago", "gnomo", 8, 14, 12, 16, 10, 10)
    assert _ficha(VILAO)["sheet"]["vida_max"] == vida >= 60
    assert len([n for n in memory.campaign["characters"] if "zix" in n]) == 1


def test_o_perigo_da_missao_pesa(campanha):
    vidas = []
    for perigo in ("baixo", "medio", "alto"):
        _missao(perigo)
        vidas.append(rapida.ficha_do_roteiro("Zix")[0]["vida_max"])
    assert vidas == sorted(vidas) and len(set(vidas)) == 3


def test_vilao_que_nao_luta_e_so_uma_pessoa(campanha):
    _missao(jeito="nao_luta")
    s, habilidades = rapida.ficha_do_roteiro("Zix")
    assert s["vida_max"] < 15 and s["multiattack"] == 1 and not habilidades


def test_roteiro_antigo_sem_luta_e_sem_dnd(campanha):
    camp = _missao()
    camp["rapida"]["roteiro"].pop("inimigos")
    camp["rapida"]["roteiro"]["antagonista"].pop("luta")
    assert rapida.ficha_do_roteiro("Zix")[0]["vida_max"] >= 60
    assert "já têm ficha" in rapida.bloco_de_cena()
    camp["dnd_mode"] = False
    assert rapida.inimigos_do_roteiro() == [] and not rapida.e_o_vilao("Zix")
    assert "já têm ficha" not in rapida.bloco_de_cena()


def test_o_pedido_so_fala_de_luta_com_dnd():
    m = {"titulo": "T", "gancho": "g", "perigo": "medio"}
    assert '"luta"' in rapida.pedido_do_roteiro(m, "fantasia", True, "curta")
    sem = rapida.pedido_do_roteiro(m, "romance", False, "curta")
    assert '"luta"' not in sem and '"quer":""},"etapas"' in sem
    assert "luta" not in rapida.limpar_roteiro(_roteiro(), "curta", False)["antagonista"]


def test_o_golpe_do_vilao_mago_usa_a_inteligencia_e_vai_longe(campanha):
    _missao()
    td.roll_initiative(f"Iara, {VILAO}")
    td.dividir_o_campo_se_faltou()
    s = _ficha(VILAO)["sheet"]
    assert td._distancia(VILAO, "Iara") == 2 and s["inteligencia"] > s["forca"]
    saida = td.attack_roll("Zix", "Iara", "Jorro de tinta", 6, attack_attribute="forca", _skip_turn_check=True)
    assert "FORA DE ALCANCE" not in saida and "DESVANTAGEM" not in saida
    assert f"{td._modifier(s['inteligencia']):+d}(mod)" in saida


def test_o_poder_de_recarga_do_inimigo_sai(campanha):
    """Era marcado como gasto ANTES de ser usado, e o motor o recusava: nenhum
    inimigo conseguia usar o seu."""
    _missao()
    td.roll_initiative(f"Iara, {VILAO}")
    cs = memory.campaign["combat_state"]
    cs["current_turn_index"] = cs["initiative_order"].index(VILAO)
    v = _ficha(VILAO)
    v["sheet"]["recargas"]["Página em Branco"]["pronto"] = True
    antes = _ficha("Iara")["sheet"]["vida_atual"]
    saida = td.execute_npc_turn(VILAO)
    assert "descarrega **Página em Branco**" in saida and "GASTO" not in saida
    assert _ficha("Iara")["sheet"]["vida_atual"] < antes
    assert not v["sheet"]["recargas"]["Página em Branco"]["pronto"]


@pytest.mark.parametrize("nome", ["Bola de Fogo", "Sono", "Cura Sombria", ""])
def test_nome_de_poder_que_o_motor_le_de_outro_jeito(campanha, nome):
    _s, habilidades = fichas.montar(3, "magia", True, poder=nome)
    assert habilidades[0]["nome"] == "Golpe terrível" and td.efeito_do_dado(habilidades[0]) == "dano"


# ── Os outros ─────────────────────────────────────────────────────────────

def test_os_inimigos_do_roteiro_tem_a_ficha_deles(campanha):
    _missao()
    td.roll_initiative("Iara, Construto de Pergaminho 1, Construtos de pergaminho 2")
    for n in ("Construto de Pergaminho 1", "Construtos de pergaminho 2"):
        s = _ficha(n)["sheet"]
        assert s["ataques"][0]["nome"] == "Corte de papel" and s["tipo"] == "construct" and s["cr"] == "1/8"


@pytest.mark.parametrize("nome, descricao, menor, maior", [
    ("Barnaby", "Taverneiro, antigo soldado que conhece todos", 1, 5),
    ("Guarda do Portão", "", 11, 20),
    ("Orsina", "Capitã da guarda de Valenport", 25, 200),
    ("Chefe dos Bandidos", "", 60, 200),
    ("Tobias", "Pescador que viu o chefe dos bandidos", 1, 5),
    ("Coisa no Escuro", "Algo que rasteja", 12, 12)])
def test_a_ficha_sai_na_hora_conforme_quem_e(campanha, povoar, nome, descricao, menor, maior):
    povoar(*[criar_ficha(n, grupo=True, nivel=3) for n in ("Ana", "Beto", "Caio")])
    memory.campaign["characters"][memory.char_key(nome)] = {
        "name": nome, "description": descricao, "status": "vivo", "sheet": None}
    assert not _ficha(nome)["sheet"], "quem só conversa não tem ficha"
    td.roll_initiative(f"Ana, Beto, Caio, {nome}")
    assert menor <= _ficha(nome)["sheet"]["vida_max"] <= maior


@pytest.mark.parametrize("nivel", [1, 3, 9, 20])
@pytest.mark.parametrize("jeito", fichas.JEITOS)
def test_toda_ficha_se_monta(campanha, povoar, nivel, jeito):
    povoar(*[criar_ficha(n, grupo=True, nivel=nivel) for n in ("Ana", "Beto", "Caio", "Duda")])
    s, _ = fichas.montar(fichas.nd_para_o_grupo(3), jeito, chefe=True)
    n, faces, _b = td._parse_dice(s["ataques"][0]["dado"])
    assert n >= 1 and faces >= 4 and s["vida_max"] > 0


def test_gente_da_mesma_linha_sao_duas(campanha, povoar):
    povoar(criar_ficha("Besta de Papel 1"))
    narracao = "Os construtos de pergaminho e as bestas de papel guardam o salão."
    epilogo.aplicar({"gente": ["construtos de pergaminho; bestas de papel — guardam o salão"]}, narracao)
    nomes = {c["name"].lower() for c in memory.campaign["characters"].values()}
    assert "construtos de pergaminho" in nomes
    assert not [n for n in nomes if ";" in n] and "bestas de papel" not in nomes


# ── O objetivo marcado cedo ───────────────────────────────────────────────

def _verificar(monkeypatch, notas, texto="Zix ergue a pena, e a luta vai começar."):
    import server
    vistos = []

    def perguntar(entrada, chave, instrucoes, prazo):
        if any(k.startswith("marcado_") for k in instrucoes):
            vistos.append((entrada, instrucoes))
            return notas and {f"marcado_{i}": n for i, n in enumerate(notas)}
        return {k: (1.0 if k.startswith("fim_") else 0.0) for k in instrucoes}
    monkeypatch.setattr(decisao, "_perguntar", perguntar)
    v = server._verify_agent_response(texto, {"update_quest_objective"}, combat_was_active=False,
                                      chave_google="k", mensagem_jogador="vamos atacar zix")
    return [x for x in v if "DESFEITA" in x], v, vistos


def test_objetivo_marcado_cedo_e_desfeito(campanha, monkeypatch):
    camp = _missao()
    camp["conversation_history"] = [{"role": "user", "text": "a"}, {"role": "model", "text": "A tinta escorre."}]
    rapida.comecar_turno()
    antes = copy.deepcopy(rapida.missao())
    rapida.marcar("Achar um jeito de atravessar")
    assert rapida.estado()["etapa"] == 1
    cobrado, todas, vistos = _verificar(monkeypatch, [0.05])
    assert len(cobrado) == 1 and not [v for v in todas if "parece encerrar" in v]
    assert "A tinta escorre." in vistos[0][0]
    assert rapida.estado()["etapa"] == 0 and rapida.missao() == antes and not rapida.marcados_no_turno()
    # Na correção ele marca de novo, e vale.
    rapida.marcar("Achar um jeito de atravessar")
    aviso = rapida.depois_do_turno("x")
    assert aviso["etapa"] == 2 and aviso["feitos"] == ["Achar um jeito de atravessar"]
    assert "marcados" not in rapida.estado()
    # O opcional não muda a etapa, e o jogador também fica sabendo.
    saida = rapida.marcar("Salvar os outros desaparecidos")
    assert saida.startswith("[[llm]]") and saida.endswith("[[/llm]]")
    assert rapida.depois_do_turno("x") == {"tipo": "objetivo", "feitos": ["Salvar os outros desaparecidos"]}


@pytest.mark.parametrize("notas", [[0.9], [0.4], None], ids=["sim", "talvez", "sem resposta"])
def test_na_duvida_a_marca_vale(campanha, monkeypatch, notas):
    _missao()
    rapida.marcar("Achar um jeito de atravessar")
    assert not _verificar(monkeypatch, notas)[0] and rapida.estado()["etapa"] == 1


def test_a_vitoria_marcada_cedo_tambem_volta(campanha, monkeypatch):
    _missao()
    for o in ("Achar um jeito de atravessar", "Entrar no farol antes da maré"):
        rapida.marcar(o)
        rapida.depois_do_turno("x")
    rapida.marcar("Apagar a chama")
    assert rapida.no_desfecho() and rapida.missao()["status"] != "ativa"
    assert _verificar(monkeypatch, [0.0])[0]
    assert not rapida.no_desfecho() and rapida.missao()["status"] == "ativa" and rapida.estado()["etapa"] == 2


def test_desfaz_so_do_que_foi_cedo_em_diante(campanha, monkeypatch):
    _missao()
    rapida.marcar("Achar um jeito de atravessar")
    rapida.marcar("Entrar no farol antes da maré")
    assert rapida.estado()["etapa"] == 2
    _verificar(monkeypatch, [0.9, 0.1])
    assert rapida.estado()["etapa"] == 1 and rapida.marcados_no_turno() == ["Achar um jeito de atravessar"]


def test_objetivo_perdido_nao_se_confere(campanha):
    _missao()
    rapida.marcar("Achar um jeito de atravessar", False)
    assert rapida.marcados_no_turno() == []
    assert json.dumps(memory._active_campaign()["rapida"])
