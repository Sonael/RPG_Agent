"""
test_figuras.py
Com que corpo cada combatente entra nas cenas da luta, quem é o chefe e o que
ele disse (rpg/figuras.py).
"""
import re
from pathlib import Path

import pytest

from rpg import figuras, memory
from rpg import tools_dnd as td

RAIZ = Path(__file__).resolve().parent.parent


def _ch(nome, classe="", raca="", status="inimigo", desc="", arma="", **ficha):
    return {"name": nome, "status": status, "description": desc,
            "sheet": {"classe": classe, "raca": raca, "equipamentos": {"arma_principal": arma}, **ficha}}


@pytest.mark.parametrize("classe,arma,tipo", [
    ("guerreiro", "Espada Longa", "guerreiro"), ("Guerreiro", "Arco Longo", "arqueiro"), ("patrulheiro", "Espada Curta", "arqueiro"),
    ("ladino", "Adaga", "ladino"), ("ladino", "Besta Leve", "arqueiro"), ("clérigo", "", "clerigo"), ("mago", "", "mago"),
    ("bruxo", "", "mago"), ("bárbaro", "", "barbaro"), ("bardo", "", "bardo"), ("monge", "", "monge"), ("paladino", "", "paladino"), ("druida", "", "clerigo")])
def test_a_classe_do_heroi(classe, arma, tipo):
    assert figuras.figura_de(_ch("Lyra", classe, "elfo", "vivo", arma=arma))["tipo"] == tipo


@pytest.mark.parametrize("nome,tipo", [
    ("Goblin 2", "goblin"), ("Aranha Gigante", "aranha"), ("Ratazana Gigante", "fera"), ("Lobo Sombrio", "fera"), ("Boi Sombrio", "fera"),
    ("Vaca Necrótica", "zumbi"), ("Ghoul", "zumbi"), ("Esqueleto de Dragão", "esqueleto"), ("Dragão Verde", "dragao"), ("Ogro", "bruto"),
    ("Troll das Neves", "bruto"), ("Capitão da Guarda", "capitao"), ("Guarda Real", "guerreiro"), ("Arqueiro Bandido", "arqueiro"),
    ("Bruxa do Pântano", "mago"), ("Acólito", "clerigo"), ("Cultista", "cultista"), ("Limo Cinzento", "gosma"), ("Harpia", "alado"),
    ("Gárgula", "alado"), ("Guardião de Pedra", "golem"), ("Espantalho Vivo", "golem"), ("Espírito da Água", "fantasma"),
    ("Elemental do Fogo", "elemental"), ("Prefeito Aldous", "viajante"), ("Bandido 1", "bandido"), ("Imp", "demonio")])
def test_o_nome_diz_o_corpo(nome, tipo):
    assert figuras.figura_de(_ch(nome, "npc", "humano"))["tipo"] == tipo


def test_o_nome_inventado_usa_o_tipo_do_compendio():
    assert figuras.figura_de(_ch("Vharax", raca="Vharax", tipo="Dragon"))["tipo"] == "dragao"
    assert figuras.figura_de(_ch("Bulho", raca="Bulho", tipo="undead"))["tipo"] == "esqueleto"


def test_sem_pista_nenhuma_vira_a_ficha_redonda():
    assert figuras.figura_de(_ch("Prisma", raca="Prisma"))["tipo"] == ""
    assert figuras.figura_de(_ch("Zix", raca="humano"))["tipo"] == "bandido"
    assert figuras.figura_de(_ch("Zix", raca="humano", status="vivo"))["tipo"] in ("viajante", "bandido")
    assert figuras.figura_de({}) and figuras.figura_de(None)


def test_as_cores_que_a_descricao_traz():
    f = figuras.figura_de(_ch("Lyra", "mago", "elfa", "vivo", "Uma elfa de cabelos longos e prateados e pele muito escura."))
    assert f["cabelo"] == "#cfd0d8" and f["pele"] == "#8a5a3c"
    assert figuras.figura_de(_ch("Bram", "guerreiro", "humano", "vivo", "Ruivo e alto."))["cabelo"] == "#b5532a"
    assert figuras.figura_de(_ch("Bram", "guerreiro", "humano", "vivo"))["cabelo"] == ""


def test_a_tela_desenha_todos_os_tipos():
    js = (RAIZ / "static" / "js" / "cenas.js").read_text(encoding="utf-8")
    desenhos = set(re.findall(r"^    (\w+): \(q\) =>", js, re.M))
    assert desenhos == set(figuras.PESSOAS + figuras.CRIATURAS)
    tabelas = (figuras._PELO_NOME, figuras._PELO_TIPO, figuras._PELO_OFICIO, figuras._PELA_ARMA)
    assert {t for tab in tabelas for t, _ in tab} | set(figuras._PELA_CLASSE.values()) <= desenhos


def test_a_tela_pinta_todos_os_cenarios():
    from rpg import campo
    js = (RAIZ / "static" / "js" / "cenas.js").read_text(encoding="utf-8")
    bloco = js[js.index("const CENARIOS"):js.index("function telao")]
    pintados = set(re.findall(r"^    (\w+): \{ alto", bloco, re.M))
    assert set(campo.PRONTOS) <= pintados, set(campo.PRONTOS) - pintados


# ── O chefe ─────────────────────────────────────────────────────────────────

def _c(nome, vida, lado="inimigo"):
    return {"name": nome, "hp_max": vida, "lado": lado}


GRUPO = [_c("Lyra", 20, "grupo"), _c("Bram", 30, "grupo")]


@pytest.fixture(autouse=True)
def _limpa():
    guarda = dict(memory.campaign)
    memory.campaign["characters"] = {}
    memory.campaign["combat_state"] = {}
    yield
    memory.campaign.clear()
    memory.campaign.update(guarda)


def test_o_chefe_pelo_cargo_e_pela_vida():
    assert figuras.chefe(GRUPO + [_c("Bandido 1", 11), _c("Capitão Varg", 18)]) == "Capitão Varg"
    assert figuras.chefe(GRUPO + [_c("Goblin 1", 7), _c("Goblin 2", 7)]) == ""
    assert figuras.chefe(GRUPO + [_c("Goblin 1", 7), _c("Ogro", 59)]) == "Ogro"
    assert figuras.chefe(GRUPO + [_c("Lobo", 11), _c("Lobo Velho", 15)]) == ""
    assert figuras.chefe(GRUPO + [_c("Ogro", 59)]) == "Ogro" and figuras.chefe(GRUPO + [_c("Rato", 3)]) == ""
    assert figuras.chefe(GRUPO) == "" and figuras.chefe([]) == ""


def test_o_chefe_pela_acao_lendaria_e_pelo_vilao_da_missao(monkeypatch):
    memory.campaign["characters"] = {"sussurro": _ch("Sussurro", resistencia_lendaria={"max": 3})}
    assert figuras.chefe(GRUPO + [_c("Capitão Varg", 60), _c("Sussurro", 20)]) == "Sussurro"
    from rpg import rapida
    monkeypatch.setattr(rapida, "e_o_vilao", lambda n: n == "Zix")
    assert figuras.chefe(GRUPO + [_c("Sussurro", 20), _c("Zix", 5)]) == "Zix"


def test_o_aliado_forte_nao_e_chefe():
    assert figuras.chefe([_c("Rei Aldo", 90, "grupo"), _c("Goblin 1", 7), _c("Goblin 2", 7)]) == ""


# ── A fala ──────────────────────────────────────────────────────────────────

NARRACAO = ("A porta cai.\n\n— Ninguém sai daqui sem pagar a conta! — rosna o Capitão, puxando o sabre.\n"
            "— Corram! — grita Lyra.\n\"Vocês chegaram tarde\", diz Zix com um sorriso.\n— Que barulho foi esse?\n")


@pytest.mark.parametrize("nome,fala", [
    ("Capitão Varg", "Ninguém sai daqui sem pagar a conta!"), ("Zix, o Rabiscador", "Vocês chegaram tarde"), ("Lyra", "Corram!"),
    ("Helena", ""), ("", "")])
def test_a_fala_e_de_quem_o_texto_diz(nome, fala):
    assert figuras.fala_de(nome, NARRACAO) == fala


def test_fala_sem_dono_ou_so_citando_o_nome_nao_conta():
    assert figuras.fala_de("Capitão Varg", "— Cuidado com o Capitão!\nO Capitão Varg avança.") == ""
    assert figuras.fala_de("Capitão Varg", "— Rendam-se! — grita Lyra para o Capitão.") == ""


@pytest.mark.parametrize("verbo", ["resmunga", "comenta", "gagueja", "sibila", "ordena", "gargalhou"])
def test_os_verbos_de_dizer(verbo):
    assert figuras.fala_de("Varg", f"— Peguem todos! — {verbo} o velho Varg, de pé.") == "Peguem todos!"


def test_a_fala_longa_fica_na_primeira_frase():
    longa = "— Eu avisei vocês. " + "E avisei de novo, e de novo, e ninguém escutou uma só palavra " * 3 + "— diz Varg."
    assert figuras.fala_de("Varg", longa) == "Eu avisei vocês."
    assert figuras.fala_de("Varg", "— " + "sem ponto nenhum aqui " * 10 + "— diz Varg.") == ""


def test_guarda_a_fala_so_dos_inimigos_e_so_com_luta(monkeypatch):
    memory.campaign["characters"] = {"varg": _ch("Capitão Varg"), "lyra": _ch("Lyra", "mago", status="vivo")}
    memory.campaign["characters"] = {memory.char_key(c["name"]): c for c in memory.campaign["characters"].values()}
    memory.campaign["party"] = ["Lyra"]
    monkeypatch.setattr(memory, "lado_no_combate", lambda ch: "inimigo" if ch.get("name") == "Capitão Varg" else "grupo")
    memory.campaign["combat_state"] = {"is_active": False, "initiative_order": ["Capitão Varg", "Lyra"]}
    figuras.guardar_falas(NARRACAO)
    assert "falas" not in memory.campaign["combat_state"]
    memory.campaign["combat_state"]["is_active"] = True
    figuras.guardar_falas(NARRACAO)
    assert memory.campaign["combat_state"]["falas"] == {"Capitão Varg": "Ninguém sai daqui sem pagar a conta!"}
    time = [dict(_c("Capitão Varg", 40)), dict(_c("Lyra", 20, "grupo"))]
    figuras.vestir(time)
    assert time[0]["chefe"] and time[0]["fala"].startswith("Ninguém") and time[0]["figura"]["tipo"] == "capitao"
    assert not time[1]["chefe"] and time[1]["fala"] == "" and time[1]["figura"]["tipo"] == "mago"


def test_o_quadro_final_guarda_a_figura_e_o_chefe():
    assert {"figura", "chefe"} <= set(td._NO_QUADRO_FINAL)
