"""
Escolhas de classe que mudam a luta (rpg/escolhidas.py): cada opção que a tela
oferece tem que fazer alguma coisa no motor.
"""
import random

import pytest

from rpg import escolhidas, memory, passivas, resolucao as R, tools_dnd as td
from conftest import criar_ficha, iniciar_combate

H = lambda n, **k: {"nome": n, "descricao": k.pop("descricao", ""), "custo_mana": 0, "dado": "", **k}  # noqa: E731


def _dado(monkeypatch, *valores):
    """Os primeiros dados saem como pedido; o resto, sorteio."""
    fila, real = list(valores), random.Random(7)
    monkeypatch.setattr(random, "randint", lambda a, b: max(a, min(b, fila.pop(0))) if fila else real.randint(a, b))


def _heroi(nome="Her", classe="guerreiro", nivel=10, escolhas=None, habs=(), **k):
    k.setdefault("proficiencia", 4)
    return criar_ficha(nome, grupo=True, classe=classe, nivel=nivel, feature_choices=dict(escolhas or {}),
                       habilidades=[H(h) if isinstance(h, str) else h for h in habs], vida=60, **k)


def _luta(povoar, *chars, zonas=None):
    povoar(*chars)
    iniciar_combate([c["name"] for c in chars])
    if zonas:
        td.set_battlefield(", ".join(dict.fromkeys(zonas.values())))
        for nome, z in zonas.items():
            memory.campaign["combat_state"].setdefault("posicoes", {})[memory.char_key(nome)] = z


# ── Toda opção oferecida existe e tem texto ─────────────────────────────────

@pytest.mark.parametrize("feature", sorted(escolhidas.OPCOES))
def test_toda_caracteristica_com_escolha_diz_o_que_faz(feature):
    meta = td._get_variants(feature)
    assert meta["options"] and all(o["descricao"] for o in meta["options"].values())
    if feature == "Ataque Múltiplo":
        assert R.acao_de_classe(feature, "patrulheiro")[0]
        return
    tipo, texto = R.tipo_de_caracteristica(feature)
    assert tipo == "passiva" and "vale sozinha, sem gastar" not in texto


# ── Perícias ────────────────────────────────────────────────────────────────

def test_especializacao_dobra_so_o_que_ele_ja_sabe(campanha, povoar):
    c = _heroi(classe="ladino", habs=["Especialização"], destreza=10)
    povoar(c)
    antes = td._bonus_de_proficiencia(c["sheet"], "furtividade")
    assert td.set_feature_choice("Her", "Especialização", "Arcana").startswith("Erro")
    td.set_feature_choice("Her", "Especialização", "Furtividade")
    assert (antes, td._bonus_de_proficiencia(c["sheet"], "furtividade")) == (4, 8)
    assert td._bonus_de_proficiencia(c["sheet"], "percepção") == 4
    pend = next(p for p in td._escolhas_pendentes(c) if p["feature"] == "Especialização")
    nomes = {o["nome"] for o in pend["opcoes"]}
    assert pend["faltam"] == 1 and "Percepção" in nomes and "Arcana" not in nomes and "Furtividade" not in nomes


def test_saber_estudante_da_a_proficiencia(campanha, povoar):
    c = _heroi(habs=["Saber Estudante"])
    povoar(c)
    assert td._bonus_de_proficiencia(c["sheet"], "arcana") == 0
    td.set_feature_choice("Her", "Saber Estudante", "Arcana")
    assert td._bonus_de_proficiencia(c["sheet"], "arcana") == 4


def test_forca_indomita_nunca_abaixo_do_atributo(campanha, povoar, monkeypatch):
    povoar(_heroi(classe="bárbaro", forca=20, habs=["Força Indômita"]))
    _dado(monkeypatch, 2)
    assert "**20**" in td.make_skill_check("Her", "forca", 20)


def test_o_segundo_estilo_vale_junto_com_o_primeiro(campanha, povoar):
    c = _heroi(escolhas={"Estilo de Combate": "Arquearia"}, habs=["Estilo de Combate", "Estilo de Combate Adicional"])
    povoar(c)
    assert td.set_feature_choice("Her", "Estilo de Combate Adicional", "Arquearia").startswith("Erro")
    td.set_feature_choice("Her", "Estilo de Combate Adicional", "Defesa")
    assert td._has_combat_style(c, "Arquearia") and td._has_combat_style(c, "Defesa")


# ── Totem ───────────────────────────────────────────────────────────────────

def _totem(qual, *mais):
    c = _heroi("Barb", "bárbaro", 14, {"Espírito Selvagem (Totem)": qual},
               ["Espírito Selvagem (Totem)", *mais], forca=20)
    return c


def test_urso_corta_todo_dano_na_furia_menos_psiquico(campanha, povoar):
    c = _totem("Urso")
    _luta(povoar, c, criar_ficha("Orc"))
    assert passivas.fator_de_dano(c, "fire", False)[0] == 1.0
    td.dar_efeito_de_combate(c, {"nome": "Fúria"})
    assert passivas.fator_de_dano(c, "fire", False)[0] == 0.5
    assert passivas.fator_de_dano(c, "psychic", False)[0] == 1.0


def test_lobo_abre_a_guarda_so_para_o_corpo_a_corpo_dos_aliados(campanha, povoar):
    c, a, o = _totem("Lobo"), _heroi("Ana"), criar_ficha("Orc", vida=200)
    _luta(povoar, a, c, o)
    assert "Lobo" not in td.attack_roll("Ana", "Orc", "espada longa", 8, end_turn=False)
    td.dar_efeito_de_combate(c, {"nome": "Fúria"})
    assert "totem do Lobo de Barb" in td.attack_roll("Ana", "Orc", "espada longa", 8, end_turn=False)
    assert "Lobo" not in td.attack_roll("Barb", "Orc", "espada longa", 8, end_turn=False, _skip_turn_check=True)


def test_aguia_anda_mais_e_escapa_da_oportunidade(campanha, povoar):
    c = _totem("Águia", "Sintonia Totem")
    _luta(povoar, c, criar_ficha("Orc"))
    td.dar_efeito_de_combate(c, {"nome": "Fúria"})
    td._reset_turn_economy(memory.campaign["combat_state"])
    assert memory.campaign["combat_state"]["turn_economy"]["movimento_extra"] == 2
    assert "desvantagem" in td._provoke_opportunity_attacks("Barb").lower()


# ── Caçador ─────────────────────────────────────────────────────────────────

def test_matador_de_colossos_so_no_ferido_e_uma_vez_por_turno(campanha, povoar, monkeypatch):
    c = _heroi("Cac", "patrulheiro", escolhas={"Presa do Caçador": "Matador de Colossos"}, habs=["Presa do Caçador"])
    o = criar_ficha("Orc", vida=200, ca=1)
    _luta(povoar, c, o)
    monkeypatch.setattr(random, "randint", lambda a, b: min(b, 10))
    golpes = [td.attack_roll("Cac", "Orc", "espada longa", 8, end_turn=False) for _ in range(3)]
    assert ["Matador de Colossos" in g for g in golpes] == [False, True, False]


def test_destruidor_de_hordas_pega_outro_na_mesma_zona(campanha, povoar, monkeypatch):
    # O golpe tem de acertar: com o dado solto, um d20 baixo derrubava o teste.
    monkeypatch.setattr(random, "randint", lambda a, b: min(b, 15))
    c = _heroi("Cac", "patrulheiro", escolhas={"Presa do Caçador": "Destruidor de Hordas"}, habs=["Presa do Caçador"])
    a, b, longe = (criar_ficha(n, vida=300) for n in ("Orc A", "Orc B", "Orc C"))
    _luta(povoar, c, a, b, longe, zonas={"Cac": "Salão", "Orc A": "Salão", "Orc B": "Salão", "Orc C": "Porta"})
    saida = td.attack_roll("Cac", "Orc A", "espada longa", 8, end_turn=False)
    assert "Destruidor de Hordas" in saida and "Cac ataca Orc B" in saida and "Orc C" not in saida
    assert "Destruidor de Hordas" not in td.attack_roll("Cac", "Orc A", "espada longa", 8, end_turn=False)


def test_defesa_contra_multiplos_ataques(campanha, povoar, monkeypatch):
    c = _heroi("Cac", "patrulheiro", escolhas={"Tática Defensiva": "Defesa contra Múltiplos Ataques"},
               habs=["Tática Defensiva"], ca=12)
    o = criar_ficha("Orc")
    _luta(povoar, o, c)
    monkeypatch.setattr(random, "randint", lambda a, b: min(b, 15))
    um = td.attack_roll("Orc", "Cac", "espada longa", 8, end_turn=False)
    dois = td.attack_roll("Orc", "Cac", "espada longa", 8, end_turn=False)
    assert "vs CA 12" in um and "vs CA 16" in dois


def test_ataque_giratorio_fere_todos_na_zona(campanha, povoar):
    c = _heroi("Cac", "patrulheiro", 11, {"Ataque Múltiplo": "Ataque Giratório"}, ["Ataque Múltiplo"])
    a, b, longe = (criar_ficha(n, vida=300) for n in ("Orc A", "Orc B", "Orc C"))
    _luta(povoar, c, a, b, longe, zonas={"Cac": "Salão", "Orc A": "Salão", "Orc B": "Salão", "Orc C": "Porta"})
    saida = td.combat_action("ability", "Cac", "Orc A", ability="Ataque Múltiplo")["message"]
    assert "ataca Orc A" in saida and "ataca Orc B" in saida and "Orc C" not in saida
    assert memory.campaign["combat_state"]["turn_economy"]["acao_usada"]


def test_ataque_multiplo_sem_escolha_ou_arma_errada_nao_gasta(campanha, povoar):
    c = _heroi("Cac", "patrulheiro", 11, {}, ["Ataque Múltiplo"])
    _luta(povoar, c, criar_ficha("Orc"))
    assert "Nada foi gasto" in td.use_ability("Cac", "Ataque Múltiplo", "Orc", end_turn=False)
    c["sheet"]["feature_choices"]["Ataque Múltiplo"] = "Saraivada"
    assert "arma de tiro" in td.use_ability("Cac", "Ataque Múltiplo", "Orc", end_turn=False)
    assert not memory.campaign["combat_state"]["turn_economy"].get("acao_usada")


def test_o_ataque_multiplo_do_monstro_segue_traco():
    assert R.acao_de_classe("Ataque Múltiplo", "npc") == (None, None)


# ── Mão Aberta ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("modo,prova", [
    ("derrubar", lambda o: any(td._norm_txt(c["nome"]) == "caido" for c in o["sheet"]["condicoes"])),
    ("empurrar", lambda o: td._zona_de("Orc") == "Porta"),
    ("sem_reacao", lambda o: not td._reaction_available(o)),
])
def test_rajada_da_mao_aberta(campanha, povoar, monkeypatch, modo, prova):
    c = _heroi("Mon", "monge", 5, {}, ["Rajada de Golpes", "Técnicas da Mão Aberta"], destreza=20, sabedoria=20)
    o = criar_ficha("Orc", vida=300, ca=1, destreza=1, forca=1)
    _luta(povoar, c, o, zonas={"Mon": "Salão", "Orc": "Salão", "x": "Porta"})
    memory.campaign["combat_state"]["turn_economy"] = {"acao_usada": True, "atacou": True}
    monkeypatch.setattr(random, "randint", lambda a, b: min(b, 9))
    saida = td.use_ability("Mon", "Rajada de Golpes", "Orc", modo=modo, end_turn=False)
    assert "Mão Aberta" in saida and prova(o), saida


def test_rajada_de_quem_nao_e_da_mao_aberta_nao_pede_modo(campanha, povoar):
    c = _heroi("Mon", "monge", 5, {}, ["Rajada de Golpes"])
    _luta(povoar, c, criar_ficha("Orc", vida=300))
    memory.campaign["combat_state"]["turn_economy"] = {"acao_usada": True, "atacou": True}
    saida = td.use_ability("Mon", "Rajada de Golpes", "Orc", end_turn=False)
    assert saida.count("Mon ataca Orc") == 2 and "Mão Aberta" not in saida


# ── Bardo ───────────────────────────────────────────────────────────────────

def test_palavras_cortantes_tiram_o_acerto_por_pouco(campanha, povoar, monkeypatch):
    b = _heroi("Bar", "bardo", 5, {}, ["Especialização Cortês", "Inspiração Bárdica"], carisma=18)
    a, o = _heroi("Ana", ca=16), criar_ficha("Orc", forca=16)
    _luta(povoar, o, a, b)
    antes = td.usos_restantes(b, "Inspiração de Bardo")
    monkeypatch.setattr(random, "randint", lambda x, y: 12 if y == 20 else y)
    saida = td.attack_roll("Orc", "Ana", "espada longa", 8, end_turn=False)
    assert "Palavras Cortantes" in saida and "ERROU" in saida
    assert td.usos_restantes(b, "Inspiração de Bardo") == antes - 1 and not td._reaction_available(b)


def test_inspiracao_de_combate_entra_na_ca(campanha, povoar, monkeypatch):
    b = _heroi("Bar", "bardo", 5, {}, ["Inspiração de Combate"])
    a, o = _heroi("Ana", ca=16), criar_ficha("Orc", forca=16)
    _luta(povoar, o, a, b)
    R.dar_inspiracao(b, a)
    monkeypatch.setattr(random, "randint", lambda x, y: 12 if y == 20 else y)
    assert "gasta a Inspiração na defesa" in td.attack_roll("Orc", "Ana", "espada longa", 8, end_turn=False)
    assert not any(e["nome"] == "Inspiração de Bardo" for e in a["sheet"]["efeitos"])


def test_batalha_inspiradora_no_comeco_da_luta(campanha, povoar):
    b, a, o = _heroi("Bar", "bardo", 14, {}, ["Batalha Inspiradora"]), _heroi("Ana"), criar_ficha("Orc")
    povoar(b, a, o)
    td.roll_initiative("Bar, Ana, Orc")
    assert any(e["nome"] == "Inspiração de Bardo" for e in a["sheet"].get("efeitos") or [])
    assert not any(e["nome"] == "Inspiração de Bardo" for e in o["sheet"].get("efeitos") or [])


# ── Outras ──────────────────────────────────────────────────────────────────

def test_bandeira_aprimorada_cobre_o_aliado(campanha, povoar):
    c = _heroi("Cle", "clérigo", 6, {}, ["Bandeira de Aviso", "Bandeira de Aviso Aprimorada"], sabedoria=16)
    _luta(povoar, criar_ficha("Orc"), _heroi("Ana"), c)
    assert "Cle usa Bandeira de Aviso" in td.attack_roll("Orc", "Ana", "espada longa", 8, end_turn=False)
    assert td.usos_restantes(c, "Bandeira de Aviso") == 2


def test_santuario_da_natureza_so_contra_fera_e_planta(campanha, povoar, monkeypatch):
    d = _heroi("Dru", "druida", 14, {}, ["Santuário da Natureza"], sabedoria=20)
    lobo, orc = criar_ficha("Lobo", tipo="beast", sabedoria=1), criar_ficha("Orc", tipo="humanoid", sabedoria=1)
    _luta(povoar, lobo, orc, d)
    monkeypatch.setattr(random, "randint", lambda a, b: min(b, 10))
    assert "perde o ataque" in td.attack_roll("Lobo", "Dru", "mordida", 6, end_turn=False)
    assert "perde o ataque" not in td.attack_roll("Orc", "Dru", "espada longa", 8, end_turn=False, _skip_turn_check=True)


def test_tranquilidade_deixa_santuario_que_sobrevive_a_luta(campanha, povoar):
    c = _heroi("Mon", "monge", 11, {}, ["Tranquilidade"], sabedoria=16)
    povoar(c, criar_ficha("Orc"))
    assert "Tranquilidade" in td.long_rest("Mon")
    iniciar_combate(["Mon", "Orc"])
    td.end_combat()
    assert any(e.get("santuario") for e in c["sheet"]["efeitos"])


def test_reflexos_do_ladrao_dois_turnos_so_na_primeira_rodada(campanha, povoar):
    c = _heroi("Lad", "ladino", 17, {}, ["Reflexos do Ladrão"])
    _luta(povoar, c, criar_ficha("Orc"))
    cs = memory.campaign["combat_state"]
    assert "mais um turno" in td.next_turn() and cs["current_turn_index"] == 0
    td.next_turn()
    assert cs["current_turn_index"] == 1
    td.next_turn(); td.next_turn()
    assert cs["current_turn_index"] == 1 and cs["round"] == 2


def test_resistencia_aprimorada_e_arma_do_pacto(campanha, povoar):
    c = _heroi("Bru", "bruxo", 10, {"Resistência Aprimorada": "Frio", "Bênção do Pacto": "Pacto da Lâmina"},
               ["Resistência Aprimorada", "Arma do Pacto"], carisma=20)
    povoar(c)
    assert passivas.fator_de_dano(c, "cold", False)[0] == 0.5 and passivas.fator_de_dano(c, "fire", False)[0] == 1.0
    assert td._weapon_attr("espada longa", c["sheet"]) == ("carisma", 5)


def test_maldicao_do_patrono_faz_o_proximo_golpe_errar_uma_vez(campanha, povoar, monkeypatch):
    c, o = _heroi("Bru", "bruxo", 10, {}, ["Maldição do Patrono Sombrio"], ca=1), criar_ficha("Orc", ca=30, vida=100)
    _luta(povoar, c, o)
    monkeypatch.setattr(random, "randint", lambda a, b: min(b, 10))
    assert "o próximo ataque de Orc" in td.attack_roll("Bru", "Orc", "espada longa", 8, end_turn=False)
    golpes = [td.attack_roll("Orc", "Bru", "espada longa", 8, end_turn=False, _skip_turn_check=True) for _ in range(2)]
    assert "ERROU" in golpes[0] and "ACERTO" in golpes[1]


def test_os_atributos_do_vigesimo_nivel_sobem_uma_vez(campanha, povoar):
    c = _heroi("Barb", "bárbaro", 20, forca=20, constituicao=20)
    povoar(c)
    vida = c["sheet"]["vida_max"]
    td._apply_class_features(c, c["sheet"], 20)
    td._apply_class_features(c, c["sheet"], 20)
    assert (c["sheet"]["forca"], c["sheet"]["constituicao"]) == (24, 24)
    assert c["sheet"]["vida_max"] == vida + 2 * 20


def test_sentido_divino_diz_quem_e_morto_vivo(campanha, povoar):
    p = _heroi("Pal", "paladino", 3, {}, ["Sentido Divino"], carisma=14)
    _luta(povoar, p, criar_ficha("Zumbi", tipo="undead"), criar_ficha("Orc", tipo="humanoid"))
    saida = td.use_ability("Pal", "Sentido Divino", "Pal", end_turn=False)
    assert "Zumbi (morto-vivo)" in saida and "Orc" not in saida
    assert td.usos_restantes(p, "Sentido Divino") == 2


def test_senhor_dos_mortos_vivos_e_aliado_convocado(campanha, povoar):
    from rpg import criaturas
    mortos = next(k for k, f in criaturas.FICHAS.items() if f["tipo"] == "undead" and f.get("ataques"))
    vivos = next(k for k, f in criaturas.FICHAS.items() if f["tipo"] == "beast")
    m = _heroi("Mago", "mago", 14, {}, ["Senhor dos Mortos-Vivos", "Aliado Convocado Aprimorado"])
    povoar(m)
    base = criaturas.montar_sheet(mortos)
    a, b = (criaturas.invocar(m, k, 1, "X", concentracao=False, persistente=True)[0] for k in (mortos, vivos))
    s = memory.campaign["characters"][memory.char_key(a)]["sheet"]
    assert s["vida_max"] == base["vida_max"] + 14
    assert sum(x["valor"] for x in td._dano_de_efeitos({"sheet": s}, criar_ficha("Orc"), False, False)) == 4
    assert memory.campaign["characters"][memory.char_key(b)]["sheet"]["vida_temp"] == 30


def test_companheiro_animal_segue_o_patrulheiro_e_so_se_chama_fora_da_luta(campanha, povoar):
    c = _heroi("Pat", "patrulheiro", 11, {}, ["Companheiro Animal", "Comunicação Exemplar", "Defesa de Mestre"])
    povoar(c, criar_ficha("Orc", vida=200))
    saida = td.use_ability("Pat", "Companheiro Animal", modo="lobo")
    f = escolhidas.meu_companheiro(c)
    assert "Lobo de Pat" in saida and f["sheet"]["vida_max"] == 44 and f["sheet"]["multiattack"] == 2
    assert td._ca_efetiva(f) == 13 + 4
    td.use_ability("Pat", "Companheiro Animal", modo="pantera")
    assert escolhidas.meu_companheiro(c)["name"] == "Pantera de Pat"
    assert "Lobo de Pat" not in [x["name"] for x in memory.campaign["characters"].values()]
    iniciar_combate(["Pat", "Orc"])
    assert "no meio da luta" in td.use_ability("Pat", "Companheiro Animal", modo="lobo", end_turn=False)
    td.end_combat()
    assert escolhidas.meu_companheiro(c)


def test_artes_sombrias_gastam_ki_e_poem_a_area(campanha, povoar):
    c = _heroi("Mon", "monge", 5, {}, ["Artes Sombrias"])
    _luta(povoar, c, criar_ficha("Orc"), zonas={"Mon": "Salão", "Orc": "Porta"})
    td.use_ability("Mon", "Artes Sombrias", modo="escuridao:Porta", end_turn=False)
    assert td._zona_obscurecida("Orc") and not td._zona_obscurecida("Mon")
    assert td.usos_restantes(c, "Ki") == 3
    assert td._norm_txt((c["sheet"].get("concentracao") or {}).get("magia", "")) == "escuridao"


def test_vinculo_superior_faz_dois_ataques(campanha, povoar):
    c = _heroi("Cav", "guerreiro", 18, {}, ["Disparo Mágico", "Vínculo Superior"])
    _luta(povoar, c, criar_ficha("Orc", vida=300))
    memory.campaign["combat_state"]["turn_economy"] = {"acao_usada": True, "conjurou": True}
    assert td.use_ability("Cav", "Disparo Mágico", "Orc", end_turn=False).count("Cav ataca Orc") == 2


def test_nenhuma_passiva_diz_que_vale_sozinha_sem_valer():
    """O texto que a tela mostra de cada passiva diz o que o motor faz, ou diz que é do Mestre."""
    for nome in td.CLASS_FEATURE_DESCS:
        assert "vale sozinha, sem gastar" not in R.tipo_de_caracteristica(nome)[1], nome


# ── O que dizia "de história" e o motor agora cumpre ────────────────────────

def test_assassino_reflexivo_refaz_um_erro_por_turno(campanha, povoar, monkeypatch):
    a = criar_ficha("Rui", grupo=True, classe="ladino", nivel=20, habilidades=[H("Assassino Reflexivo")])
    povoar(a, criar_ficha("Orc", vida=200, ca=15))
    iniciar_combate(["Rui", "Orc"])
    dados = iter([2, 18])
    monkeypatch.setattr(td.random, "randint", lambda i, f: next(dados, 2) if f == 20 else 1)
    assert "Assassino Reflexivo" in td.attack_roll("Rui", "Orc", "espada longa", 8, end_turn=False)
    assert "Assassino Reflexivo" not in td.attack_roll("Rui", "Orc", "espada longa", 8, end_turn=False)
    memory.campaign["combat_state"]["turn_token"] = 99
    assert "Assassino Reflexivo" in td._rolar_salvaguarda(a, "sabedoria", 30)[1]


def test_maos_rapidas_usa_item_com_a_acao_bonus(campanha, povoar):
    a = criar_ficha("Rui", grupo=True, classe="ladino", nivel=3, habilidades=[H("Mãos Rápidas")])
    a["inventario"] = [{"nome": "Frasco de Ácido", "qtd": 3}]
    povoar(a, criar_ficha("Orc", vida=200))
    iniciar_combate(["Rui", "Orc"])
    eco = memory.campaign["combat_state"]["turn_economy"] = {"acao_usada": False, "bonus_usada": False}
    assert td.combat_action("item", "Rui", "Orc", item="Frasco de Ácido")["ok"]
    assert (eco["bonus_usada"], eco["acao_usada"]) == (True, False)
    assert td.combat_action("item", "Rui", "Orc", item="Frasco de Ácido")["ok"]


@pytest.mark.parametrize("nivel,recusa", [(17, True), (18, False)])
def test_druida_do_18_conjura_na_forma_de_fera(campanha, povoar, nivel, recusa):
    habs = [H("Forma Selvagem"), H("Curar Ferimentos")] + ([] if recusa else [H("Forma Selvagem do Druida de Besta")])
    a = criar_ficha("Dara", grupo=True, classe="druida", nivel=nivel, habilidades=habs)
    povoar(a, criar_ficha("Orc"))
    iniciar_combate(["Dara", "Orc"])
    td.use_ability("Dara", "Forma Selvagem", modo="lobo", end_turn=False)
    assert a["sheet"].get("_forma_selvagem")
    assert ("não conjura" in td.use_ability("Dara", "Curar Ferimentos", "Dara", end_turn=False)) == recusa
    assert bool(td._trava_de_magia(a, H("Curar Ferimentos"), "acao")) == recusa


@pytest.mark.parametrize("nome,trecho", [
    ("Surto de Ação Adicional", "2 usos"), ("Ira Persistente", "até o fim do combate"),
    ("Forma Selvagem Aprimorada", "ND 1"), ("Queda Lenta", "De história"),
    ("Treinamento em Armadura Pesada e Marciais (Tempestade)", "marciais")])
def test_o_texto_da_passiva_diz_o_que_o_motor_faz(nome, trecho):
    r = R.como_resolve(H(nome), None)
    assert r["tipo"] == "passiva" and trecho in r["texto"]
