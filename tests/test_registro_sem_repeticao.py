"""
test_registro_sem_repeticao.py

O mesmo lugar, a mesma pessoa e o mesmo turno entram na campanha uma vez só.

Os casos são das campanhas Teste Inicio e Teste3 (18/12/2026): o local atual
gravado como "Floresta Sussurrante (dentro de", a "Forja do Torbin (loja)" ao
lado da "Forja do Torbin", "Barnaby" cobrado como gente sem ficha com o
"Mestre Barnaby" salvo, e a rodada de correção aplicando o fechamento outra
vez (o relógio em dobro e a mesma cena em dois acontecimentos).
"""
import inspect

import pytest

from rpg import epilogo, locais, memory, tools, tools_dnd as td, validator

from conftest import criar_ficha


@pytest.fixture
def mesa(campanha, povoar):
    povoar(criar_ficha("Sonael", grupo=True), criar_ficha("Helena", grupo=True))
    memory.campaign["dnd_mode"] = True
    memory.campaign["current_location"] = "Valenport"
    memory.campaign["locations"] = {
        "valenport": {"name": "Valenport", "description": "A cidade."},
        "floresta sussurrante": {"name": "Floresta Sussurrante", "description": "Névoa.",
                                 "dentro_de": "Valenport"},
        "ravenclown": {"name": "Ravenclown", "description": "Outra cidade."},
        "forja do torbin": {"name": "Forja do Torbin", "description": "Brasa.",
                            "dentro_de": "Ravenclown"},
        "cartório do magistrado": {"name": "Cartório do Magistrado", "description": "Papéis.",
                                   "dentro_de": "Ravenclown"},
    }
    memory.campaign["events"] = []
    memory.campaign["diary"] = []
    memory.campaign["relogio"] = {"dia": 1, "hora": 8}
    return memory.campaign


def bloco(*linhas, cena="O grupo anda pela Floresta Sussurrante; Sonael e Helena calam."):
    return cena + "\n\n[[registro]]\n" + "\n".join(linhas) + "\n[[/registro]]"


# ── 1. O nome do lugar ──────────────────────────────────────────────────

@pytest.mark.parametrize("escrito, nome, pai", [
    ("Corredor dos Sussurros (dentro de: Floresta Sussurrante)", "Corredor dos Sussurros", "Floresta Sussurrante"),
    ("Floresta Sussurrante (dentro de", "Floresta Sussurrante", ""),      # o cortado, já gravado
    ("Forja do Torbin (loja)", "Forja do Torbin", ""),
    ("Cartório do Magistrado (Ravenclown)", "Cartório do Magistrado", "Ravenclown"),
    ("Beco do Sal (em Valenport)", "Beco do Sal", "Valenport"),
    ("Torre Velha (em ruínas)", "Torre Velha (em ruínas)", ""),
    ("Torre Velha (abandonada)", "Torre Velha (abandonada)", ""),
    ("Valenport", "Valenport", ""),
])
def test_separar_nome(mesa, escrito, nome, pai):
    assert locais.separar_nome(escrito) == (nome, pai)


def test_o_parentese_que_separa_dois_lugares_fica(mesa):
    """Já há um Cartório em Ravenclown; o de Valenport é outro."""
    nome = "Cartório do Magistrado (Valenport)"
    assert locais.separar_nome(nome) == (nome, "")


@pytest.mark.parametrize("linha", [
    "local: Floresta Sussurrante (dentro de: Valenport)",
    "local: Floresta Sussurrante (dentro de: Valenport) — escura",
    "local: floresta sussurrante",
])
def test_a_linha_local_grava_o_lugar_do_mapa(mesa, linha):
    epilogo.processar(bloco(linha))
    assert mesa["current_location"] == "Floresta Sussurrante"


def test_o_lugar_de_dentro_nao_serve_de_evidencia(mesa):
    """Oakhaven não está na cena; só o lugar de fora, entre parênteses, está."""
    _, r = epilogo.processar(bloco("local: Oakhaven (dentro de: Floresta Sussurrante)"))
    assert mesa["current_location"] == "Valenport"
    assert any("Oakhaven" in x for x in r["recusados"])


def test_o_lugar_marcado_nao_entra_duas_vezes(mesa):
    tools.save_location("Forja do Torbin (loja)", "Uma forja quente.")
    tools.save_location("Cartório do Magistrado (Ravenclown)", "Gabinete de pedra.")
    assert len(mesa["locations"]) == 5
    assert mesa["locations"]["forja do torbin"]["dentro_de"] == "Ravenclown"
    tools.update_world_state(current_location="Forja do Torbin (loja)")
    assert mesa["current_location"] == "Forja do Torbin"


def test_a_loja_aberta_usa_o_lugar_do_mapa(mesa):
    td.open_shop("Banca da Forja", "Tocha", location="Forja do Torbin (loja)")
    assert mesa["current_location"] == "Forja do Torbin"
    assert td._lojas()["banca da forja"]["local"] == "Forja do Torbin"


# ── 2 e 3. Os avisos de gente e de lugar ────────────────────────────────

def avisos(regra, frase, c):
    """O que a regra diz na segunda vez que a frase aparece."""
    c.pop("_mencoes", None)
    c["_turno"] = 1
    regra(frase, c)
    c["_turno"] = 2
    return [v.message for v in regra(frase, c)]


@pytest.mark.parametrize("frase", [
    "Atrás do balcão, Mestre Barnaby ergue o tapa-olho.",
    "O velho Mestre Alquimista Faelar ajusta os óculos.",
    "Barnaby, o anão, resmunga.",
    "Contudo, a pressão é avassaladora.",
    "Então, o oficial suspira.",
    "Finalmente, o portão cede.",
    "Pela Deusa da Sorte, o jovem laçou o frasco!",
])
def test_quem_ja_tem_ficha_nao_e_cobrado(mesa, frase):
    for nome in ("Mestre Barnaby", "Faelar"):
        tools.save_character(nome, "Gente da cidade.")
    assert avisos(validator._check_new_characters_unsaved, frase, mesa) == []


def test_gente_nova_continua_cobrada(mesa):
    tools.save_character("Kaelen Vane", "Mercenário.")
    achou = avisos(validator._check_new_characters_unsaved, "Mestre Corvus Vane acena. Aldric, o ferreiro, ri.", mesa)
    assert len(achou) == 2 and any("Corvus Vane" in a for a in achou) and any("Aldric" in a for a in achou)


@pytest.mark.parametrize("frase, cobra", [
    ("1. **Investigação Furtiva (Foco em Espionagem):** avançar.", False),
    ("Eles voltam ao Cartório antes da noite.", False),
    ("O grupo entra na Floresta Sombria.", True),
    ("O grupo entra na Ponte Quebrada.", True),
])
def test_aviso_de_lugar(mesa, frase, cobra):
    assert bool(avisos(validator._check_unknown_locations, frase, mesa)) is cobra


# ── 4. O turno corrigido registra uma vez ───────────────────────────────

PRIMEIRA = ("tempo: 2h — a marcha", "relação: Helena → Sonael +5 — o silêncio",
            "cena: Três goblins batedores emergem das moitas — cerco",
            "diário: A emboscada — Os goblins saíram das moitas e fecharam a trilha.")
SEGUNDA = ("tempo: 2h — a marcha", "relação: Helena → Sonael +5 — o silêncio",
           "cena: O grupo é cercado por três goblins na trilha — cerco",
           "diário: O cerco — Três goblins cercaram o grupo no meio da trilha escura.")


def test_a_correcao_nao_conta_o_turno_duas_vezes(mesa):
    from rpg import entre
    _, antes = epilogo.processar(bloco(*PRIMEIRA))
    _, depois = epilogo.processar(bloco(*SEGUNDA), anterior=antes)
    assert mesa["relogio"]["hora"] == 10
    assert entre.valor_entre("Helena", "Sonael") == 5
    assert [e["summary"] for e in mesa["events"]] == ["O grupo é cercado por três goblins na trilha"]
    assert len(mesa["diary"]) == 1
    assert "cercaram" in mesa["diary"][0]["content"] and "moitas" not in mesa["diary"][0]["content"]
    assert depois["recusados"] == []
    textos = "\n".join(depois["avisos"])
    assert "Helena e Sonael" in textos and "cercado" in textos and "moitas" not in textos


def test_a_correcao_sem_bloco_mantem_o_que_ja_entrou(mesa):
    _, antes = epilogo.processar(bloco(*PRIMEIRA))
    _, depois = epilogo.processar("O grupo para na trilha.", anterior=antes)
    assert len(mesa["events"]) == 1 and len(mesa["diary"]) == 1
    assert depois["tinha_bloco"] and any("linha do tempo" in a for a in depois["avisos"])


def test_a_correcao_tira_so_o_trecho_dela_do_diario(mesa):
    tools.add_diary_entry("A trilha", "O grupo entrou na mata ao amanhecer, sem falar.")
    _, antes = epilogo.processar(bloco(PRIMEIRA[3]))
    epilogo.processar(bloco(SEGUNDA[3]), anterior=antes)
    assert len(mesa["diary"]) == 1
    texto = mesa["diary"][0]["content"]
    assert "amanhecer" in texto and "cercaram" in texto and "moitas" not in texto


def test_evento_da_ferramenta_na_correcao_substitui_o_do_bloco(mesa):
    _, antes = epilogo.processar(bloco(PRIMEIRA[2]))
    tools.save_event("O grupo é cercado por três goblins na trilha")
    epilogo.processar(bloco(SEGUNDA[2]), ja_chamadas={"save_event"}, anterior=antes)
    assert [(e["index"], e["summary"]) for e in mesa["events"]] == [
        (1, "O grupo é cercado por três goblins na trilha")]


@pytest.mark.parametrize("ferramenta", ["advance_time", "long_rest", "short_rest"])
def test_o_relogio_que_ja_andou_nao_anda_de_novo(mesa, ferramenta):
    epilogo.processar(bloco("tempo: 8h — a noite"), ja_chamadas={ferramenta})
    assert mesa["relogio"]["hora"] == 8


def test_sem_ferramenta_o_bloco_vale(mesa):
    epilogo.processar(bloco("tempo: 2h — a marcha"), ja_chamadas={"get_scene_context"})
    assert mesa["relogio"]["hora"] == 10


def test_o_servidor_passa_as_chamadas_e_o_registro_anterior():
    import server
    fonte = inspect.getsource(server.chat)
    assert "response_text, chamadas_do_turno, registro_anterior)" in fonte
    assert "[DESCANSO RESOLVIDO" in fonte


# ── 5. A correção não manda repetir o que soma ──────────────────────────

def test_a_correcao_nao_repete_moeda_nem_presente():
    import server
    prompt = server._build_correction_prompt(
        ["teste narrado sem dado"], already_called={"modify_currency", "give_item", "offer_loot", "add_item"})
    proibidas = prompt.split("NÃO devem ser chamadas novamente:")[-1].splitlines()[0]
    assert all(f in proibidas for f in ("modify_currency", "give_item", "offer_loot"))
    assert "add_item" not in proibidas
    assert "[[registro]]" in prompt


def test_trocar_o_item_inventado_do_saque_continua_possivel():
    import server
    prompt = server._build_correction_prompt(
        ["Criou item que NÃO existe no SRD de D&D 5e"], already_called={"offer_loot"})
    assert "NÃO devem ser chamadas novamente" not in prompt
