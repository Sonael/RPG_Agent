"""
test_itens_um_a_um.py

Cada poder e cada magia de cada item do compêndio, usados de verdade: pela tela
tática (com e sem zonas) e pela Mochila. Um item novo nos dados entra aqui
sozinho. Os testes seguintes conferem a regra dos que têm conta própria.
"""
import random
import re

import pytest

from rpg import criaturas, itens, itens_em_uso as iu, memory, tools_dnd as td

from conftest import criar_ficha, iniciar_combate


def _variantes(nome, efeito):
    """O nome do item e um nome para cada variante dele."""
    return [nome] + [f"{nome} {trecho.split('|')[0]}" for trecho in (efeito or {}).get("por_nome") or {}]


def _com_uso():
    saida = []
    for m in itens.magicos().values():
        for nome in _variantes(m["nome"], m.get("efeito")):
            uso = (td._magico_por_nome(nome) or {}).get("uso") or {}
            if uso.get("poderes") or uso.get("magias"):
                saida.append(nome)
    saida += [c["nome"] for c in itens.comuns().values() if c.get("uso")]
    return saida


COM_USO = _com_uso()


def _mesa(item=None, zonas=False, luta=True, qtd=1, **extras):
    memory.campaign["characters"].clear()
    memory.campaign["party"] = []
    ficha = dict(forca=16, destreza=14, inteligencia=16, nivel=20, vida=150, vida_max=200, mana=10, arma=None)
    chars = [criar_ficha("Aria", grupo=True, **{**ficha, **extras}), criar_ficha("Bram", grupo=True, vida=20, vida_max=60),
             criar_ficha("Orc", vida=400, ca=5, destreza=10), criar_ficha("Ogro", vida=400, ca=5),
             criar_ficha("Lobo", vida=400, ca=5, destreza=10, tipo="beast", raca="lobo")]
    chars[0]["sheet"].update(classe="mago", mana_max=99)
    chars[0]["habilidades"] = [{"nome": "Armaduras Pesadas", "descricao": "Treinamento em armaduras pesadas, armaduras "
                                "medias, escudo e armas marciais.", "custo_mana": 0, "dado": ""}]
    for ch in chars:
        memory.campaign["characters"][memory.char_key(ch["name"])] = ch
        if ch["party_member"]:
            memory.campaign["party"].append({"name": ch["name"], "role": "", "notes": ""})
    aria = chars[0]
    if item:
        aria["inventario"].append({"nome": item, "qtd": qtd, "descricao": "", "identificado": True})
        aria["sheet"]["sintonizados"] = [item]
        for slot in td._slots_para_item(item)[:1]:
            aria["sheet"]["equipamentos"][slot] = item
        if not td._itens.arma(item):
            aria["sheet"]["equipamentos"]["arma_principal"] = "Adaga"     # o que recebe o veneno
        td._recalculate_ca(aria)
    if luta:
        iniciar_combate(["Aria", "Bram", "Orc", "Ogro", "Lobo"])
        _nova_vez()
        if zonas:
            td.set_battlefield("Portão, Pátio, Torre")
            pos = memory.campaign["combat_state"]["posicoes"]
            pos.update({memory.char_key(n): "Portão" for n in ("Aria", "Bram", "Orc", "Ogro", "Lobo")})
    return aria


def _nova_vez():
    memory.campaign["combat_state"]["turn_economy"] = {"acao_usada": False, "bonus_usada": False, "movimento_usado": False}


def _ch(nome):
    return memory.campaign["characters"][memory.char_key(nome)]


def _condicoes(nome):
    return {c["nome"] if isinstance(c, dict) else c for c in _ch(nome)["sheet"].get("condicoes") or []}


def _cartoes():
    return next(c for c in td.combat_snapshot()["combatants"] if c["name"] == "Aria")["habilidades"]


def _usa(poder, item, alvo="", modo=""):
    return td.combat_action("ability", actor="Aria", target=alvo, weapon=modo, ability=f"{poder} [{item}]")


def _alvo_da_tela(c, zonas):
    """O alvo que a tela mandaria para este cartão."""
    if c["alvo_modo"] == "nenhum":
        return ""
    if c["alvo_modo"] == "zona" or c["nome"].startswith("Porta Dimensional"):
        return "Pátio" if zonas else ""
    if c["alvo_modo"] == "si" or (c["target_mode"] == "self" and c["alvo_modo"] != "aliado"):
        return "Aria"
    if re.match("Amizade Animal|Dominar Besta", c["nome"]):
        return "Lobo"
    return "Bram" if c["alvo_modo"] == "aliado" else "Orc"


def _sai(monkeypatch, d20=None):
    """Força todo d20 (o resto dos dados segue ao acaso)."""
    real = random.randint
    monkeypatch.setattr(random, "randint", lambda a, b: d20 if (a, b) == (1, 20) and d20 else real(a, b))


# ---------------------------------------------------------------------------
# Todos, um a um
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("zonas", [False, True])
def test_todo_poder_funciona_na_luta(campanha, zonas):
    """Cada cartão que a tela oferece sai: sem exceção, sem recusa, e gastando o que promete."""
    erros = []
    for nome in COM_USO:
        aria = _mesa(nome, zonas, qtd=3)
        cartoes = [c for c in _cartoes() if c.get("de_item") == nome]
        for c in cartoes:
            _mesa(nome, zonas, qtd=3)
            if td._uso_do_item(nome).get("poderes") and any(p.get("so_indefeso") for p in td._uso_do_item(nome)["poderes"]):
                _ch("Orc")["sheet"]["condicoes"] = [{"nome": "Atordoado", "duracao": None}]
            agora = next(x for x in _cartoes() if x["nome"] == c["nome"])
            if agora["trava"].startswith("leva "):
                continue                   # Conjurar Elemental: um minuto, fora da luta
            if agora["trava"]:
                erros.append(f"{c['nome']}: travado ({agora['trava']})")
                continue
            modo = agora["modos"][0]["id"] if agora["modos"] else ""
            alvo = _alvo_da_tela(agora, zonas)
            r = td.combat_action("ability", actor="Aria", target=alvo, weapon=modo, ability=c["nome"])
            if not r["ok"]:
                erros.append(f"{c['nome']} em {alvo or 'ninguém'}: {r['message'][:160]}")
    assert not erros, "\n".join(erros)


def test_todo_botao_da_mochila_funciona(campanha):
    """Fora da luta, cada botão aceso da Mochila faz algo; o de cena só escreve no chat."""
    erros = []
    for nome in COM_USO:
        _mesa(nome, luta=False, qtd=3)
        for p in (td._uso_na_mochila(_ch("Aria"), _ch("Aria")["inventario"][0]) or {}).get("poderes") or []:
            _mesa(nome, luta=False, qtd=3)
            if p["cena"]:
                # O Mestre diz em quem e, se o poder pede, qual opção.
                for alvo in ("", "Orc", "Lobo", "Bram"):
                    msg = td.use_magic_item("Aria", nome, p["id"], alvo)
                    if "pede uma escolha: " in msg:
                        opcao = msg.split("pede uma escolha: ")[1].split(";")[0].split(". Nada")[0]
                        msg = td.use_magic_item("Aria", nome, p["id"], alvo, choice=opcao)
                    elif "escolha a forma" in msg:
                        msg = td.use_magic_item("Aria", nome, p["id"], alvo, choice="Lobo")
                    if not msg.lstrip().startswith(("Erro:", "Aviso:")):
                        break
            else:
                modo = f"|{p['modos'][0]['id']}" if p.get("modos") else ""
                msg = td.inventory_action("usar", "Aria", nome, p["id"] + modo, "Bram" if p["alvos"] else "")["message"]
            if p["pode"] and msg.lstrip().startswith(("Erro:", "Aviso:")):
                erros.append(f"{nome} / {p['id']}: {msg[:160]}")
    assert not erros, "\n".join(erros)


def test_o_mestre_usa_o_que_so_acontece_fora_da_luta(campanha):
    """Veneno na comida, algemas num preso: use_magic_item."""
    erros = []
    for nome in COM_USO:
        for p in iu.poderes(td._uso_do_item(nome)):
            if p.get("quando") == "luta" or p.get("cena"):
                continue
            _mesa(nome, luta=False, qtd=3)
            _ch("Orc")["sheet"]["condicoes"] = [{"nome": "Atordoado", "duracao": None}]
            if p.get("especial") == "cobrir":
                _ch("Aria")["sheet"]["equipamentos"]["arma_principal"] = nome if p.get("propria") else "Adaga"
            msg = td.use_magic_item("Aria", nome, p["nome"], "Bram" if p.get("mira") == "aliado" else "Orc")
            if msg.lstrip().startswith(("Erro:", "Aviso:")):
                erros.append(f"{nome} / {p['nome']}: {msg[:160]}")
    assert not erros, "\n".join(erros)


# ---------------------------------------------------------------------------
# Limites: cargas, vez do dia, dias de espera, reserva
# ---------------------------------------------------------------------------

def _item():
    return next((i for i in _ch("Aria")["inventario"]), None)


def test_carga_vez_do_dia_e_amanhecer(campanha):
    _mesa("Trompa de Valhalla (Prata)", luta=False)
    assert "dias" in td.use_magic_item("Aria", "Trompa de Valhalla (Prata)", "Chamar os Espíritos")
    td.avancar_minutos(24 * 60)
    assert td.use_magic_item("Aria", "Trompa de Valhalla (Prata)", "Chamar os Espíritos").startswith("Aviso:")
    td.avancar_minutos(6 * 24 * 60)
    assert "Berserker" in td.use_magic_item("Aria", "Trompa de Valhalla (Prata)", "Chamar os Espíritos")

    _mesa("Pérola do Poder", luta=False)
    assert "recupera 5 de mana" in td.inventory_action("usar", "Aria", "Pérola do Poder", "Recuperar Mana")["message"]
    assert not td._uso_na_mochila(_ch("Aria"), _item())["pode"]
    td.avancar_minutos(24 * 60)
    assert td._uso_na_mochila(_ch("Aria"), _item())["pode"]


def test_reserva_que_nao_volta(campanha):
    _mesa("Anel dos Três Desejos", luta=False)
    for _ in range(3):
        assert not td.use_magic_item("Aria", "Anel dos Três Desejos", "Desejo").startswith(("Erro:", "Aviso:"))
    td.avancar_minutos(48 * 60)
    assert td.use_magic_item("Aria", "Anel dos Três Desejos", "Desejo").startswith("Aviso:")


def test_recusa_nao_gasta_nada(campanha):
    _mesa("Anel do Carneiro")
    r = _usa("Carneiro de Força", "Anel do Carneiro", "")
    assert not r["ok"] and _item()["cargas"] == 3
    assert not memory.campaign["combat_state"]["turn_economy"]["acao_usada"]


def test_cargas_a_mais_somam_dados(campanha, monkeypatch):
    _mesa("Anel do Carneiro")
    _sai(monkeypatch, 15)
    r = _usa("Carneiro de Força", "Anel do Carneiro", "Orc", "n3")
    assert r["ok"] and _item()["cargas"] == 0
    assert 6 <= 400 - _ch("Orc")["sheet"]["vida_atual"] <= 60


def test_bolsa_de_feijoes_acaba_de_uma_vez(campanha):
    nome = itens.magicos()["bag-of-beans"]["nome"]
    _mesa(nome)
    assert _usa("Despejar Tudo", nome, "Orc")["ok"]
    assert _item() is None


# ---------------------------------------------------------------------------
# Armas
# ---------------------------------------------------------------------------

def _golpe(arma, d20, monkeypatch, alvo="Orc", **mesa):
    _mesa(arma, **mesa)
    _sai(monkeypatch, d20)
    return td.combat_action("attack", actor="Aria", target=alvo, weapon=arma)["message"]


@pytest.mark.parametrize("arma, trecho", [
    ("Espada Vorpal", "corta a cabeça"), ("Espada Afiada", "+4d6"), ("Espada Roubadora de Vida", "PV temporários"),
    ("Maça da Punição", "+2d6")])
def test_vinte_natural(campanha, monkeypatch, arma, trecho):
    assert trecho in _golpe(arma, 20, monkeypatch)
    assert trecho not in _golpe(arma, 12, monkeypatch)


def test_vorpal_mata_e_no_lendario_so_fere(campanha, monkeypatch):
    _golpe("Espada Vorpal", 20, monkeypatch)
    assert _ch("Orc")["sheet"]["vida_atual"] == 0
    _mesa("Espada Vorpal")
    _ch("Orc")["sheet"]["lendarias"] = {"restantes": 3, "max": 3}
    td.combat_action("attack", actor="Aria", target="Orc", weapon="Espada Vorpal")
    assert _ch("Orc")["sheet"]["vida_atual"] > 0


def test_sem_sintonia_a_arma_e_comum(campanha, monkeypatch):
    _mesa("Espada Afiada")
    _ch("Aria")["sheet"]["sintonizados"] = []
    _sai(monkeypatch, 20)
    assert "+4d6" not in td.combat_action("attack", actor="Aria", target="Orc", weapon="Espada Afiada")["message"]


def test_matadora_de_gigantes_derruba(campanha, monkeypatch):
    _mesa("Espada Longa Matadora de Gigantes")
    _ch("Ogro")["sheet"].update(tipo="giant", forca=1)
    _sai(monkeypatch, 10)
    msg = td.combat_action("attack", actor="Aria", target="Ogro", weapon="Espada Longa Matadora de Gigantes")["message"]
    assert "Caído" in _condicoes("Ogro"), msg


def test_maca_da_ruptura_destroi_o_morto_vivo_fraco(campanha, monkeypatch):
    _mesa("Maça da Ruptura")
    _ch("Orc")["sheet"].update(tipo="undead", vida_atual=45, sabedoria=1)
    _sai(monkeypatch, 10)
    msg = td.combat_action("attack", actor="Aria", target="Orc", weapon="Maça da Ruptura")["message"]
    assert _ch("Orc")["sheet"]["vida_atual"] == 0 or _ch("Orc")["sheet"]["vida_atual"] > 25, msg


def test_ferida_sangra_no_comeco_do_turno(campanha, monkeypatch):
    msg = _golpe("Espada do Ferimento", 12, monkeypatch)
    assert "sangra" in msg
    antes = _ch("Orc")["sheet"]["vida_atual"]
    monkeypatch.undo()
    _sai(monkeypatch, 1)
    assert iu.no_inicio_do_turno(_ch("Orc")) and _ch("Orc")["sheet"]["vida_atual"] < antes


def test_defensora_troca_ataque_por_ca(campanha):
    aria = _mesa("Defensora")
    ca = td._ca_efetiva(aria)
    assert _usa("Defender", "Defensora", "Aria", "m2")["ok"]
    assert td._ca_efetiva(aria) == ca + 2
    assert not memory.campaign["combat_state"]["turn_economy"]["acao_usada"]
    assert td._mods_de_ataque(aria, _ch("Orc"), True, arma="Defensora")["bonus"] == -2
    assert td._mods_de_ataque(aria, _ch("Orc"), True, arma="Adaga")["bonus"] == 0


def test_arco_do_juramento(campanha):
    aria = _mesa("Arco do Juramento")
    assert _usa("Jurar Inimigo", "Arco do Juramento", "Orc")["ok"]
    assert td._mods_de_ataque(aria, _ch("Orc"), False, arma="Arco do Juramento")["vantagem"]
    assert not td._mods_de_ataque(aria, _ch("Ogro"), False, arma="Arco do Juramento")["vantagem"]
    assert td._dano_de_efeitos(aria, _ch("Orc"), False, False, "Arco do Juramento")
    assert not td._dano_de_efeitos(aria, _ch("Ogro"), False, False, "Arco do Juramento")


@pytest.mark.parametrize("arma, poder, trecho", [
    ("Cajado do Trovão e Relâmpago", "Relâmpago", "2d6"), ("Cajado do Golpe", "Golpe Carregado", "1d6"),
    ("Cajado do Definhamento", "Definhar", "2d10"), ("Cetro do Poder Senhorial", "Drenar Vida", "Drenar Vida")])
def test_golpe_carregado_so_gasta_no_acerto(campanha, monkeypatch, arma, poder, trecho):
    _mesa(arma)
    assert _usa(poder, arma, "")["ok"]
    _sai(monkeypatch, 1)
    td.combat_action("attack", actor="Aria", target="Orc", weapon=arma)
    assert not _item().get("gastos") and _item().get("cargas") in (None, td._uso_do_item(arma).get("cargas"))
    monkeypatch.undo()
    _nova_vez()
    _sai(monkeypatch, 14)
    msg = td.combat_action("attack", actor="Aria", target="Orc", weapon=arma)["message"]
    assert trecho in msg
    assert _item().get("gastos") or _item()["cargas"] < td._uso_do_item(arma)["cargas"]


def test_espada_dancante_alcanca_a_zona_vizinha(campanha, monkeypatch):
    _mesa("Espada Dançante", zonas=True)
    pos = memory.campaign["combat_state"]["posicoes"]
    pos["orc"] = "Pátio"
    _sai(monkeypatch, 15)
    r = _usa("Dançar", "Espada Dançante", "Orc")
    assert r["ok"] and _ch("Orc")["sheet"]["vida_atual"] < 400
    assert pos["aria"] == "Portão" and memory.campaign["combat_state"]["turn_economy"]["bonus_usada"]


def test_arremessador_anao_voa_e_volta(campanha, monkeypatch):
    _mesa("Arremessador Anão", zonas=True)
    memory.campaign["combat_state"]["posicoes"]["orc"] = "Pátio"
    _ch("Orc")["sheet"]["tipo"] = "giant"
    _sai(monkeypatch, 15)
    msg = td.combat_action("attack", actor="Aria", target="Orc", weapon="Arremessador Anão")["message"]
    assert "2d8" in msg and _item()["qtd"] == 1


def test_lamina_solar_e_radiante(campanha):
    assert itens.arma("Lâmina Solar")["tipo_dano"] == "radiant"


def test_flecha_assassina_so_no_tipo_do_nome(campanha, monkeypatch):
    aria = _mesa("Arco Longo")
    aria["inventario"].append({"nome": "Flecha Assassina de Gigantes", "qtd": 5, "descricao": "", "identificado": True})
    _ch("Ogro")["sheet"].update(tipo="giant")
    _sai(monkeypatch, 15)
    arma = "Arco Longo (Flecha Assassina de Gigantes)"
    assert "6d10" in td.combat_action("attack", actor="Aria", target="Ogro", weapon=arma)["message"]
    _nova_vez()
    assert "6d10" not in td.combat_action("attack", actor="Aria", target="Orc", weapon=arma)["message"]


def test_garras_da_armadura_demoniaca(campanha, monkeypatch):
    aria = _mesa("Armadura Demoníaca")
    _sai(monkeypatch, 15)
    assert "slashing" in td.combat_action("attack", actor="Aria", target="Orc", weapon="Ataque desarmado")["message"]
    assert 400 - _ch("Orc")["sheet"]["vida_atual"] >= 1 + 3 + 1
    assert td._maldito(aria, "Armadura Demoníaca")


# ---------------------------------------------------------------------------
# Venenos e apetrechos
# ---------------------------------------------------------------------------

def test_veneno_na_lamina_sai_no_proximo_acerto(campanha, monkeypatch):
    aria = _mesa("Veneno de Serpe")
    assert _usa("Passar na Lâmina", "Veneno de Serpe", "")["ok"] and _item() is None
    _sai(monkeypatch, 10)
    _nova_vez()
    assert "7d6" in td.combat_action("attack", actor="Aria", target="Orc", weapon="Adaga")["message"]
    _nova_vez()
    assert "7d6" not in td.combat_action("attack", actor="Aria", target="Orc", weapon="Adaga")["message"]
    assert not [e for e in aria["sheet"]["efeitos"] if e.get("golpe_item")]


def test_veneno_basico_dura_um_minuto(campanha, monkeypatch):
    _mesa("Veneno Básico (frasco)")
    _usa("Passar na Lâmina", "Veneno Básico (frasco)", "")
    _sai(monkeypatch, 7)
    for _ in range(2):
        _nova_vez()
        assert "Veneno Básico" in td.combat_action("attack", actor="Aria", target="Orc", weapon="Adaga")["message"]


def test_veneno_drow_desmaia_quem_falha_por_cinco(campanha):
    linha = "salvaguarda de CON: 5+3 = 8 vs CD 13"
    cond = td._uso_do_item("Veneno Drow")["poderes"][0]["condicao"]
    assert iu._se_por_5(cond, linha, 13)["junto"] and not iu._se_por_5(cond, linha.replace("= 8", "= 9"), 13).get("junto")
    _mesa()
    iu.por_condicao(_ch("Orc"), iu._se_por_5(cond, linha, 13), _ch("Aria"), "Veneno Drow", {"atributo": "constituicao", "cd": 13})
    assert _condicoes("Orc") == {"Envenenado", "Inconsciente"}
    td._apply_damage(_ch("Orc"), 3, "slashing", source_name="Aria")
    assert _condicoes("Orc") == {"Envenenado"}


def test_quem_e_imune_nao_se_envenena(campanha, monkeypatch):
    _mesa("Malícia")
    _ch("Orc")["sheet"]["imunidades_condicao"] = ["Envenenado"]
    _sai(monkeypatch, 1)
    _usa("Lançar no Rosto", "Malícia", "Orc")
    assert "Envenenado" not in _condicoes("Orc")


def test_othur_queima_ate_passar_tres_vezes(campanha, monkeypatch):
    _mesa("Fumaça de Othur Queimado")
    _sai(monkeypatch, 1)
    assert _usa("Lançar no Rosto", "Fumaça de Othur Queimado", "Orc")["ok"]
    antes = _ch("Orc")["sheet"]["vida_atual"]
    iu.no_inicio_do_turno(_ch("Orc"))
    assert _ch("Orc")["sheet"]["vida_atual"] < antes
    monkeypatch.undo()
    _sai(monkeypatch, 20)
    for _ in range(3):
        iu.no_inicio_do_turno(_ch("Orc"))
    assert not iu.no_inicio_do_turno(_ch("Orc"))


@pytest.mark.parametrize("item, poder, marca", [
    ("Estrepes (saco com 20)", "Espalhar", None), ("Rolamentos (saco com 1.000)", "Espalhar", "Caído"),
    ("Armadilha de Caça", "Armar", "Contido")])
def test_o_que_fica_no_chao_pega_quem_entra(campanha, monkeypatch, item, poder, marca):
    from rpg import sustentadas
    _mesa(item, zonas=True)
    pos = memory.campaign["combat_state"]["posicoes"]
    pos.update(orc="Pátio", ogro="Pátio")
    r = _usa(poder, item, "")
    assert r["ok"], r["message"]
    _sai(monkeypatch, 1)
    pos["orc"] = "Portão"
    linhas = sustentadas.ao_mudar_de_zona(_ch("Orc"), "Pátio")
    assert linhas and (marca is None or marca in _condicoes("Orc")), linhas
    if marca == "Contido":
        assert next(c for c in _ch("Orc")["sheet"]["condicoes"])["escapa_cd"] == 13
        pos["ogro"] = "Portão"
        assert not [l for l in sustentadas.ao_mudar_de_zona(_ch("Ogro"), "Pátio") if item in l or poder in l]


@pytest.mark.parametrize("item, poder", [
    ("Estrepes (saco com 20)", "Espalhar"), ("Rolamentos (saco com 1.000)", "Espalhar"), ("Armadilha de Caça", "Armar")])
def test_o_que_fica_no_chao_vale_numa_zona_vazia(campanha, monkeypatch, item, poder):
    """É assim que se usa: antes de alguém chegar. Era recusado com "não pega ninguém"."""
    from rpg import sustentadas
    _mesa(item, zonas=True)
    pos = memory.campaign["combat_state"]["posicoes"]
    pos.update({memory.char_key(n): "Pátio" for n in ("Bram", "Orc", "Ogro", "Lobo")})
    vida = _ch("Aria")["sheet"]["vida_atual"]
    r = _usa(poder, item, "")
    assert r["ok"], r["message"]
    assert _ch("Aria")["sheet"]["vida_atual"] == vida and not _condicoes("Aria")
    _sai(monkeypatch, 1)
    pos["orc"] = "Portão"
    assert sustentadas.ao_mudar_de_zona(_ch("Orc"), "Pátio")


def test_algemas_so_em_quem_nao_se_defende(campanha):
    _mesa("Algemas")
    assert "ainda se defende" in _usa("Algemar", "Algemas", "Orc")["message"] and _item()
    _ch("Orc")["sheet"]["condicoes"] = [{"nome": "Inconsciente", "duracao": None}]
    assert _usa("Algemar", "Algemas", "Orc")["ok"]
    assert "Contido" in _condicoes("Orc")
    td.end_combat()
    assert "Contido" in _condicoes("Orc")
    # Fora da luta, quem se entregou é a cena que diz.
    _mesa("Algemas", luta=False)
    assert "Contido" not in _condicoes("Ogro")
    td.use_magic_item("Aria", "Algemas", "Algemar", "Ogro")
    assert "Contido" in _condicoes("Ogro")


# ---------------------------------------------------------------------------
# O que vale vestido
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("item, campo, valor", [
    ("Pedra Ioun de Força", "forca", 18), ("Pedra Ioun de Fortitude", "constituicao", 16),
    ("Pedra Ioun de Intelecto", "inteligencia", 18), ("Pedra Ioun da Maestria", "proficiencia", 3)])
def test_pedra_ioun_pelo_nome(campanha, item, campo, valor):
    aria = _mesa(item, luta=False)
    assert aria["sheet"][campo] == valor
    aria["sheet"]["sintonizados"] = []
    td._recalculate_ca(aria)
    assert aria["sheet"][campo] == valor - (1 if campo == "proficiencia" else 2)


def test_regeneracao_pelo_relogio(campanha):
    aria = _mesa("Anel de Regeneração", luta=False)
    td.avancar_minutos(10)
    assert 151 <= aria["sheet"]["vida_atual"] <= 156
    aria = _mesa("Pedra Ioun da Regeneração", luta=False)
    td.avancar_minutos(60)
    assert aria["sheet"]["vida_atual"] == 165


def test_tunica_do_arquimago(campanha):
    sem = td._conjuracao(_mesa(luta=False)["sheet"])["cd"]
    aria = _mesa("Túnica do Arquimago", luta=False)
    assert aria["sheet"]["ca"] == 15 + 2 and td._conjuracao(aria["sheet"])["cd"] == sem + 2


@pytest.mark.parametrize("nome, bonus", [("Varinha do Mago de Guerra", 1), ("Varinha do Mago de Guerra +3", 3)])
def test_varinha_do_mago_de_guerra(campanha, nome, bonus):
    base = int(td._conjuracao(_mesa(luta=False)["sheet"])["ataque"])
    assert int(td._conjuracao(_mesa(nome, luta=False)["sheet"])["ataque"]) == base + bonus


def test_manto_do_deslocamento_apaga_com_o_dano(campanha):
    aria = _mesa("Manto do Deslocamento")
    assert td._mods_de_ataque(_ch("Orc"), aria, True)["desvantagem"]
    td._apply_damage(aria, 5, "slashing", source_name="Orc")
    assert not td._mods_de_ataque(_ch("Orc"), aria, True)["desvantagem"]
    iu.no_inicio_do_turno(aria)
    assert td._mods_de_ataque(_ch("Orc"), aria, True)["desvantagem"]


def test_acao_livre_barra_a_magia_e_nao_a_corda(campanha):
    aria = _mesa("Anel da Ação Livre")
    with iu._como_magia(True):
        assert td._imune_a_condicao(aria, "Contido") and td._imune_a_condicao(aria, "Paralisado")
    assert not td._imune_a_condicao(aria, "Contido")


def test_anel_de_evasao_gasta_carga_na_falha(campanha, monkeypatch):
    aria = _mesa("Anel de Evasão")
    _sai(monkeypatch, 1)
    passou, linha = td._rolar_salvaguarda(aria, "destreza", 15)
    assert passou and "SUCESSO" in linha and _item()["cargas"] == 2
    assert not td._rolar_salvaguarda(aria, "destreza", 15)[0]            # a reação já foi


def test_armadura_amaldicoada_so_sai_com_remover_maldicao(campanha):
    aria = _mesa("Armadura da Vulnerabilidade", luta=False)
    assert "amaldiçoada" in td.unequip_item("Aria", "armadura")
    assert "amaldiçoada" in td.end_attunement("Aria", "Armadura da Vulnerabilidade")
    aria["habilidades"].append({"nome": "Remover Maldição", "descricao": "", "custo_mana": 0, "dado": ""})
    msg = td.use_ability("Aria", "Remover Maldição", "Aria", end_turn=False)
    assert "se quebrou" in msg, msg
    assert "amaldiçoada" not in td.unequip_item("Aria", "armadura")


@pytest.mark.parametrize("nome, tipo", [("Cota de Escamas de Dragão Vermelho", "fire"), ("Cota de Escamas de Dragão Azul", "lightning")])
def test_cor_do_dragao(campanha, nome, tipo):
    aria = _mesa(nome, luta=False)
    antes = aria["sheet"]["vida_atual"]
    td._apply_damage(aria, 20, tipo, source_name="Dragão")
    assert aria["sheet"]["vida_atual"] == antes - 10


def test_anel_elemental_do_fogo(campanha):
    nome = f"{itens.magicos()['ring-of-elemental-command']['nome']} (Fogo)"
    aria = _mesa(nome)
    _ch("Orc")["sheet"]["tipo"] = "elemental"
    antes = aria["sheet"]["vida_atual"]
    td._apply_damage(aria, 20, "fire", source_name="Orc")
    assert aria["sheet"]["vida_atual"] == antes
    assert td._mods_de_ataque(aria, _ch("Orc"), True)["vantagem"] and td._mods_de_ataque(_ch("Orc"), aria, True)["desvantagem"]
    assert any(c["nome"].startswith("Bola de Fogo") for c in _cartoes())


def test_escudo_animado_solta_a_mao_e_volta(campanha):
    aria = _mesa("Escudo Animado")
    ca = td._ca_efetiva(aria)
    r = _usa("Animar", "Escudo Animado", "Aria")
    assert r["ok"], r["message"]
    assert not aria["sheet"]["equipamentos"]["escudo"] and td._ca_efetiva(aria) == ca
    td.end_combat()
    assert aria["sheet"]["equipamentos"]["escudo"] == "Escudo Animado" and td._ca_efetiva(aria) == ca


def test_aura_do_cetro_do_alerta_pega_o_grupo(campanha):
    _mesa("Cetro do Alerta")
    ca = td._ca_efetiva(_ch("Bram"))
    assert _usa("Aura Protetora", "Cetro do Alerta", "Aria")["ok"]
    assert td._ca_efetiva(_ch("Bram")) == ca + 1 and not _ch("Orc")["sheet"].get("efeitos")


def test_tomo_soma_no_atributo_e_no_teto(campanha):
    nome = itens.magicos()["tome-of-clear-thought"]["nome"]
    aria = _mesa(nome, luta=False, inteligencia=20)
    hora = td._agora_em_horas()
    assert "20 → 22" in td.inventory_action("usar", "Aria", nome, "Estudar por Seis Dias")["message"]
    assert aria["sheet"]["inteligencia"] == 22 and td._agora_em_horas() - hora == 144 and not aria["inventario"]


def test_cetro_do_dominio_segura_a_mao(campanha, monkeypatch):
    from rpg import encantos
    _mesa("Cetro do Domínio")
    _sai(monkeypatch, 1)
    assert _usa("Dominar a Cena", "Cetro do Domínio", "")["ok"]
    assert encantos.pode_atacar(_ch("Orc"), _ch("Aria"))


# ---------------------------------------------------------------------------
# Trocar o que se veste no meio da luta; invocados; Mochila
# ---------------------------------------------------------------------------

def test_trocar_de_roupa_na_luta(campanha):
    aria = _mesa()
    for n in ("Cota de Malha", "Escudo", "Espada Longa"):
        aria["inventario"].append({"nome": n, "qtd": 1, "descricao": ""})
    assert "minutos" in td.equip_item("Aria", "Cota de Malha")
    assert not td.equip_item("Aria", "Escudo").startswith("Aviso:")
    assert memory.campaign["combat_state"]["turn_economy"]["acao_usada"]
    assert not td.equip_item("Aria", "Espada Longa").startswith("Aviso:")


@pytest.mark.parametrize("chave", sorted(k for k, f in criaturas.FICHAS.items() if f.get("de_item")))
def test_criatura_de_item_nao_entra_nas_listas_de_magia(campanha, chave):
    aria = _mesa()
    nomes = criaturas.invocar(aria, chave, 1, "teste", concentracao=False, persistente=True)
    assert _ch(nomes[0])["sheet"]["vida_max"] == criaturas.FICHAS[chave]["pv"]
    assert chave not in criaturas.formas_permitidas(20, True)


def test_todo_item_invocado_existe(campanha):
    for nome in COM_USO:
        for p in iu.poderes(td._uso_do_item(nome)):
            inv = p.get("invocar") or {}
            for chave in inv.get("sorteio") or ([inv["chave"]] if inv else []):
                assert chave in criaturas.FICHAS, (nome, chave)


def test_botao_de_cena_nao_gasta_pela_mochila(campanha):
    _mesa("Cubo de Força", luta=False)
    p = td._uso_na_mochila(_ch("Aria"), _item())["poderes"][0]
    assert p["cena"] and "peça ao Mestre" in td.inventory_action("usar", "Aria", "Cubo de Força", p["id"])["message"]
    assert _item()["cargas"] == 36
    assert "O Mestre narra" in td.use_magic_item("Aria", "Cubo de Força", p["id"]) and _item()["cargas"] == 35


def test_dois_itens_iguais_e_o_consumivel_no_botao_item(campanha):
    _mesa("Malícia", qtd=2)
    eu = next(c for c in td.combat_snapshot()["combatants"] if c["name"] == "Aria")
    linha = next(i for i in eu["itens_combate"] if i["nome"] == "Malícia")
    assert linha["kind"] == "poder" and linha["poder"] == "Lançar no Rosto [Malícia]" and linha["usavel"]
    assert _usa("Lançar no Rosto", "Malícia", "Orc")["ok"] and _item()["qtd"] == 1


def test_varinha_de_metamorfose_pergunta_a_forma(campanha):
    _mesa("Varinha de Metamorfose")
    cartao = next(c for c in _cartoes() if c.get("de_item"))
    assert any(m["id"] == "lobo" for m in cartao["modos"])
    assert _usa("Metamorfose", "Varinha de Metamorfose", "Aria", "lobo")["ok"]
    assert _ch("Aria")["sheet"]["_forma_selvagem"]["chave"] == "lobo" and _item()["cargas"] == 6


@pytest.mark.parametrize("arma", ["Adaga", "Machadinha", "Lança", "Martelo Leve", "Tridente"])
def test_arma_de_arremesso_chega_na_zona_vizinha(campanha, monkeypatch, arma):
    """Só a azagaia chegava: o motor recusava a adaga arremessada como corpo a corpo."""
    _mesa(arma, zonas=True)
    pos = memory.campaign["combat_state"]["posicoes"]
    pos["orc"] = "Pátio"
    _sai(monkeypatch, 15)
    r = td.combat_action("attack", actor="Aria", target="Orc", weapon=arma)
    assert r["ok"] and "arremessada" in r["message"] and _item() is None
    _mesa(arma, zonas=True)
    memory.campaign["combat_state"]["posicoes"]["orc"] = "Torre"
    assert not td.combat_action("attack", actor="Aria", target="Orc", weapon=arma)["ok"]


def test_arma_cruel_em_qualquer_arma(campanha, monkeypatch):
    assert itens.arma("Machado Grande (Arma Cruel)")["item_magico"] == "vicious-weapon"
    assert "+2d6" in _golpe("Machado Grande, Arma Cruel", 20, monkeypatch)


def test_cajados_completos(campanha, monkeypatch):
    """O Cajado do Fogo só conjurava; o do Poder não somava no ataque mágico nem golpeava."""
    base = int(td._conjuracao(_mesa(luta=False)["sheet"])["ataque"])
    for nome in ("Cajado do Poder", "Cajado do Mago", "Cajado da Floresta"):
        assert int(td._conjuracao(_mesa(nome, luta=False)["sheet"])["ataque"]) == base + 2, nome
    for nome, tipo in (("Cajado do Fogo", "fire"), ("Cajado do Gelo", "cold")):
        aria = _mesa(nome, luta=False)
        antes = aria["sheet"]["vida_atual"]
        td._apply_damage(aria, 20, tipo, source_name="Dragão")
        assert aria["sheet"]["vida_atual"] == antes - 10, nome
    _mesa("Cajado do Poder")
    assert _usa("Golpe de Poder", "Cajado do Poder", "")["ok"]
    _sai(monkeypatch, 12)
    assert "Golpe de Poder" in td.combat_action("attack", actor="Aria", target="Orc", weapon="Cajado do Poder")["message"]
    assert _item()["cargas"] == 19


def test_broche_absorve_os_misseis(campanha):
    aria = _mesa("Broche Protetor")
    orc = _ch("Orc")
    orc.setdefault("habilidades", []).append({"nome": "Mísseis Mágicos", "descricao": "", "custo_mana": 0, "dado": ""})
    antes = aria["sheet"]["vida_atual"]
    memory.campaign["combat_state"]["current_turn_index"] = memory.campaign["combat_state"]["initiative_order"].index("Orc")
    assert "absorve" in td.use_ability("Orc", "Mísseis Mágicos", "Aria", end_turn=False)
    assert aria["sheet"]["vida_atual"] == antes


def test_periapto_e_pocoes_com_prazo(campanha):
    assert td._imune_a_condicao(_mesa("Periapto contra Veneno", luta=False), "Envenenado")
    aria = _mesa("Poção de Forma Gasosa", luta=False)
    assert td.inventory_action("usar", "Aria", "Poção de Forma Gasosa")["ok"]
    assert "Forma Gasosa" in _condicoes("Aria")
    td.avancar_minutos(120)
    assert not td._get_conditions(_ch("Aria"))


def test_besta_recarrega_uma_vez_por_acao(campanha):
    """O guerreiro de nível 5 atirava duas vezes de besta na mesma ação."""
    aria = _mesa("Besta Leve")
    aria["sheet"].update(classe="Guerreiro", nivel=5)
    aria["inventario"] += [{"nome": "Virote", "qtd": 10, "descricao": ""}, {"nome": "Adaga", "qtd": 1, "descricao": ""}]
    assert td.combat_action("attack", actor="Aria", target="Orc", weapon="Besta Leve")["ok"]
    r = td.combat_action("attack", actor="Aria", target="Orc", weapon="Besta Leve")
    assert not r["ok"] and "recarregar" in r["message"]
    assert memory.campaign["combat_state"]["turn_economy"]["ataques_restantes"] == 1
    assert td.combat_action("attack", actor="Aria", target="Orc", weapon="Adaga")["ok"]


def test_arma_pesada_e_lanca_de_montaria(campanha):
    aria = _mesa()
    aria["sheet"]["raca"] = "Humano"
    assert not td._arma_grande_demais(aria, "Machado Grande") and not td._arma_grande_demais(aria, "Lança de Montaria")
    aria["sheet"]["raca"] = "Halfling Pés-Leves"
    assert "pesada demais" in td._arma_grande_demais(aria, "Arco Longo")
    assert not td._arma_grande_demais(aria, "Arco Curto")
    aria["sheet"]["equipamentos"]["escudo"] = "Escudo"
    assert "duas mãos" in td._arma_grande_demais(aria, "Lança de Montaria")
    td.combat_action("attack", actor="Aria", target="Orc", weapon="Machado Grande")
    orc = _ch("Orc")
    orc["sheet"]["raca"] = "Gnomo"
    assert not td._arma_grande_demais(orc, "Machado Grande")


@pytest.mark.parametrize("arma, zonas, alcanca", [("Rede", 1, True), ("Rede", 2, False), ("Dardo", 2, True),
                                                  ("Dardo", 3, False), ("Arco Longo", 3, True)])
def test_arma_de_longe_tem_alcance_maximo(campanha, monkeypatch, arma, zonas, alcanca):
    _mesa(arma, zonas=True)
    monkeypatch.setattr(td, "_distancia", lambda a, b: zonas)
    recusa, _ = td._checar_alcance("Aria", "Orc", arma)
    assert bool(recusa) is not alcanca
    if not alcanca:
        r = td.combat_action("attack", actor="Aria", target="Orc", weapon=arma)
        assert not r["ok"] and "chega a" in r["message"]
        assert not memory.campaign["combat_state"]["turn_economy"]["acao_usada"]


def test_aljava_eficiente_tira_o_peso(campanha):
    aria = _mesa("Aljava Eficiente", luta=False)
    so_ela = td._carga_atual(aria)
    aria["inventario"] += [{"nome": "Azagaia", "qtd": 20, "descricao": ""}, {"nome": "Flecha", "qtd": 60, "descricao": ""}]
    uma = td._peso_do_item(aria["inventario"][1])
    assert uma > 0 and td._carga_atual(aria) == pytest.approx(so_ela + 2 * uma, abs=0.02)


@pytest.mark.parametrize("nome", ["Veneno de Serpe", "Estrepes (saco com 20)", "Algemas", "Armadilha de Caça"])
def test_o_que_ganhou_uso_se_compra_e_se_vende(campanha, nome):
    aria = _mesa(luta=False)
    aria["sheet"]["ouro"] = aria["ouro"] = 5000
    assert not td.open_shop("Boticário", nome).startswith("Erro:")
    msg = td.buy_item("Aria", "Boticário", nome)
    assert not msg.startswith(("Erro:", "Aviso:")), msg
    assert _item()["nome"] == nome and td._uso_na_mochila(aria, _item())
    assert not td.sell_item("Aria", "Boticário", nome).startswith(("Erro:", "Aviso:"))


def test_o_mestre_escolhe_a_opcao_do_poder(campanha):
    _mesa("Cajado dos Insetos", luta=False)
    assert "pede uma escolha" in td.use_magic_item("Aria", "Cajado dos Insetos", "Inseto Gigante")
    assert "pede uma escolha" in td.use_magic_item("Aria", "Cajado dos Insetos", "Inseto Gigante", choice="dragões")
    assert "aranha" in td.use_magic_item("Aria", "Cajado dos Insetos", "Inseto Gigante", choice="aranhas gigantes").lower()


def test_poder_so_da_luta_aparece_travado_na_mochila(campanha):
    """Travado e com o motivo, em vez de sumir: o jogador sabe que o item tem o poder."""
    travados = 0
    for nome in COM_USO:
        _mesa(nome, luta=False)
        for p in (td._uso_na_mochila(_ch("Aria"), _ch("Aria")["inventario"][0]) or {}).get("poderes") or []:
            if not p["pode"]:
                assert p["motivo"], (nome, p["id"])
                travados += "combate" in p["motivo"]
    assert travados
