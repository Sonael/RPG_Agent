"""
Escolhas de classe que mudam a luta: totem do bárbaro, técnicas do Caçador,
perícias da Especialização, tipo da Resistência Aprimorada.

O jogador escolhe na ficha (sheet["feature_choices"]) e o motor lê daqui.
As opções estão em OPCOES e entram em tools_dnd.FEATURE_VARIANTS, que é de onde
a tela de escolhas e a de edição as tiram.
"""
from __future__ import annotations

import random

from rpg import memory

PERICIAS = ("acrobacia", "arcana", "atletismo", "atuação", "enganação", "furtividade", "história",
            "intimidação", "intuição", "investigação", "manusear animais", "medicina", "natureza",
            "percepção", "persuasão", "prestidigitação", "religião", "sobrevivência")


def _p(descricao: str, nomes=PERICIAS) -> dict:
    return {n.capitalize(): {"descricao": descricao, "narrative_hint": "passive"} for n in nomes}


_DOBRA = "Dobra a proficiência nesta perícia."
_GANHA = "Ganha proficiência nesta perícia."

OPCOES: dict[str, dict] = {
    "Especialização": {"pick": 2, "pick_label": "perícias", "so_proficiente": True, "options": _p(_DOBRA)},
    "Especialização Adicional": {"pick": 2, "pick_label": "perícias", "so_proficiente": True,
                                 "options": "ref:Especialização"},
    "Saber Estudante": {"pick": 1, "pick_label": "perícia", "options": _p(_GANHA)},
    "Saber Estudante (Bardo)": {"pick": 3, "pick_label": "perícias", "options": _p(_GANHA)},
    "Acólito da Natureza": {"pick": 1, "pick_label": "perícia",
                            "options": _p(_GANHA, ("manusear animais", "natureza", "sobrevivência"))},
    "Bênção do Conhecimento": {"pick": 2, "pick_label": "perícias",
                               "options": _p("Ganha proficiência nesta perícia, em dobro.",
                                             ("arcana", "história", "natureza", "religião"))},
    "Estilo de Combate Adicional": {"pick": 1, "pick_label": "estilo", "options": "ref:Estilo de Combate"},
    "Espírito Selvagem (Totem)": {
        "pick": 1, "pick_label": "totem",
        "options": {
            "Urso": {"descricao": "Na Fúria, metade de todo dano, menos o psíquico.", "narrative_hint": "passive"},
            "Águia": {"descricao": "Na Fúria, anda uma zona a mais por turno e os ataques de oportunidade contra "
                                   "você têm desvantagem.", "narrative_hint": "passive"},
            "Lobo": {"descricao": "Na Fúria, os aliados têm vantagem nos ataques corpo a corpo contra os inimigos "
                                  "na sua zona.", "narrative_hint": "passive"},
        },
    },
    "Presa do Caçador": {
        "pick": 1, "pick_label": "técnica",
        "options": {
            "Matador de Colossos": {"descricao": "Uma vez por turno, +1d8 de dano com arma contra quem já está ferido.",
                                    "narrative_hint": "passive"},
            "Destruidor de Hordas": {"descricao": "Uma vez por turno, depois de atacar, um ataque de graça contra "
                                                  "outro inimigo na mesma zona do alvo.", "narrative_hint": "passive"},
        },
    },
    "Tática Defensiva": {
        "pick": 1, "pick_label": "tática",
        "options": {
            "Escapar da Horda": {"descricao": "Os ataques de oportunidade contra você têm desvantagem.",
                                 "narrative_hint": "passive"},
            "Defesa contra Múltiplos Ataques": {"descricao": "Quem acerta você ataca contra +4 de CA até o fim do "
                                                             "turno dele.", "narrative_hint": "passive"},
            "Vontade de Aço": {"descricao": "Vantagem nas salvaguardas contra Amedrontado.", "narrative_hint": "passive"},
        },
    },
    "Ataque Múltiplo": {
        "pick": 1, "pick_label": "técnica",
        "options": {
            "Saraivada": {"descricao": "Ação: um ataque à distância contra cada inimigo na zona do alvo.",
                          "narrative_hint": "active"},
            "Ataque Giratório": {"descricao": "Ação: um ataque corpo a corpo contra cada inimigo na sua zona.",
                                 "narrative_hint": "active"},
        },
    },
    "Resistência Aprimorada": {
        "pick": 1, "pick_label": "tipo de dano",
        "options": {n: {"descricao": f"Metade do dano {d}.", "narrative_hint": "passive"}
                    for n, d in (("Fogo", "de fogo"), ("Frio", "de frio"), ("Elétrico", "elétrico"),
                                 ("Necrótico", "necrótico"))},
    },
}

_TIPO = {"Fogo": "fire", "Frio": "cold", "Elétrico": "lightning", "Necrótico": "necrotic"}
_DOBRAM = ("Especialização", "Especialização Adicional", "Bênção do Conhecimento")
_DAO = ("Saber Estudante", "Saber Estudante (Bardo)", "Acólito da Natureza", "Bênção do Conhecimento")

TEXTOS = {
    "especializacao": "dobra a proficiência nas perícias que você escolher",
    "especializacao adicional": "dobra a proficiência em mais duas perícias",
    "saber estudante": "proficiência na perícia que você escolher",
    "bencao do conhecimento": "proficiência em dobro nas duas perícias que você escolher",
    "acolito da natureza": "proficiência na perícia que você escolher",
    "estilo de combate adicional": "um segundo Estilo de Combate, que vale junto com o primeiro",
    "espirito selvagem": "o totem que você escolher vale enquanto durar a Fúria",
    "aspecto do totem": "vantagem fora da luta pelo seu totem: Urso em Atletismo, Águia em Percepção, Lobo em Sobrevivência",
    "sintonia totem": "na Fúria: Urso dá aos aliados na sua zona vantagem nas salvaguardas; Lobo derruba quem você "
                      "acerta corpo a corpo (FOR); Águia dá mais uma zona de movimento",
    "presa do cacador": "a técnica que você escolher entra sozinha nos ataques",
    "tatica defensiva": "a tática que você escolher vale sozinha",
    "resistencia aprimorada": "metade do dano do tipo que você escolher",
    "forca indomita": "o teste de FOR nunca dá menos que o seu valor de FOR",
    "guerreiro primordial": "+4 em FOR e em CON (até 24), já somados na ficha",
    "campeao eterno": "+4 em FOR ou CON, a maior (até 24), já somados na ficha",
    "sapiencia": "+4 em CAR (até 24), já somados na ficha",
    "saude divina": "imune a doença",
    "batalha inspiradora": "ao rolar iniciativa, cada aliado do grupo ganha um dado de Inspiração sem gastar uso",
    "inspiracao de combate": "o dado que você dá também entra na CA: se o golpe acertaria por pouco, o motor o gasta",
    "inspiracao cortes": "o dado de Inspiração que você dá vale duas vezes",
    "bandeira de aviso aprimorada": "a sua Bandeira de Aviso também protege os aliados na sua zona e nas vizinhas",
    "alma de vinganca": "a Marca da Vingança faz dois ataques em vez de um",
    "santuario da natureza": "feras e plantas precisam passar em SAB para atacar você",
    "trinta anos de tranquilidade": "o descanso longo termina com um Santuário sobre você, até atacar ou dormir de novo",
    "tranquilidade": "o descanso longo termina com um Santuário sobre você, até atacar ou dormir de novo",
    "tecnicas da mao aberta": "cada golpe da Rajada que acerta também derruba (DES), empurra (FOR) ou tira a reação, "
                              "como você escolher ao usar a Rajada",
    "reflexos do ladrao": "na primeira rodada você joga dois turnos seguidos",
    "quebra de magia aprimorada": "soma a proficiência no teste de Dissipar Magia e de Contramágica",
    "senhor dos mortos vivos": "os mortos-vivos que você anima têm mais PV (o seu nível) e mais dano (a sua proficiência)",
    "aliado convocado aprimorado": "as criaturas que você invoca chegam com 30 PV temporários",
    "maldicao do patrono sombrio": "quando você erra um ataque, o próximo ataque do alvo contra você erra",
    "assassinato": "vantagem contra quem ainda não agiu na luta, e todo acerto em quem está Surpreso é crítico",
    "golpe da morte": "o acerto em quem está Surpreso pede CON; se falhar, o dano dobra",
    "comunicacao exemplar": "o seu Companheiro Animal ataca duas vezes por turno (vale para a próxima fera que você chamar)",
    "defesa de mestre": "o seu Companheiro Animal soma a sua proficiência na CA e no dano (vale para a próxima fera que você chamar)",
    "vinculo superior": "o Disparo Mágico faz dois ataques em vez de um",
    "treinamento em armadura pesada": "proficiência em armadura pesada",
    "treinamento em armadura pesada e marciais": "proficiência em armadura pesada e em armas marciais",
    "surto de acao adicional": "o Surto de Ação passa a ter 2 usos por descanso curto (um por turno)",
    "ira persistente": "a Fúria vai até o fim do combate mesmo sem atacar nem levar dano",
    "forma selvagem aprimorada": "a lista de feras cresce com o nível: ND 1/2 no 4º, ND 1 no 8º",
    "forma selvagem do druida de besta": "conjura magias na forma de fera",
    "maos rapidas": "usar um item que custaria a Ação (o frasco de ácido, o fogo alquímico) custa a ação bônus",
    "assassino reflexivo": "uma vez por turno, o motor rola de novo o ataque que errou ou a salvaguarda que falhou",
    "uso magico de itens": "lê pergaminho de magia de qualquer classe, sem teste",
    "passos da terra": "imune a Lentidão",
    "disciplina elemental adicional": "as disciplinas que o motor resolve ficam em Conjuração Elemental",
    "disciplina elemental avancada": "as disciplinas que o motor resolve ficam em Conjuração Elemental",
    "discipulo dos elementos": "as disciplinas que o motor resolve ficam em Conjuração Elemental",
    "mestre dos elementos": "as disciplinas que o motor resolve ficam em Conjuração Elemental",
    "arma do pacto": "o ataque com arma usa CAR, quando é melhor",
}


# O que só abre uma porta: o que ela dá aparece na ficha com nome próprio.
CONCEDEM = ("caminho primitivo", "arquetipo", "juramento sagrado", "colegio bardico", "dominio divino",
            "circulo druidico", "tradicao", "feitico de tradicao", "habilidade de tradicao", "origem de feiticeiro",
            "habilidade de origem", "patrono sobrenatural", "habilidade do patrono", "invocacoes sobrenaturais",
            "bencao do pacto", "conjuracao", "magia do pacto", "magia mistica", "segredo", "pontos de feiticaria",
            "metamagia", "magias do circulo", "explorador natural", "inimigo favorecido", "livro das sombras")
DE_FICHA = "Já está na ficha: o que ela dá aparece com nome próprio nas escolhas, nas magias ou nos recursos."
DE_HISTORIA = ("De história: não muda conta nenhuma do motor; o Mestre leva em conta na narração e nos testes que "
               "pedir.")


def texto_sem_regra(nome: str) -> str:
    """O que a tela diz de uma passiva que o motor não calcula. Dizia "vale sozinha", e não valia nada."""
    n = _td()._norm_txt(nome)
    return DE_FICHA if any(n.startswith(c) for c in CONCEDEM) else DE_HISTORIA


def _td():
    from rpg import tools_dnd
    return tools_dnd


def _tem(ch: dict | None, *nomes: str) -> bool:
    from rpg import passivas
    return bool(ch) and passivas.tem(ch, *nomes)


def _lista(sheet: dict, feature: str) -> list[str]:
    v = ((sheet or {}).get("feature_choices") or {}).get(feature)
    return [v] if isinstance(v, str) and v else [x for x in v or [] if isinstance(x, str)]


def escolheu(ch: dict | None, feature: str, opcao: str) -> bool:
    """A ficha TEM a característica e escolheu esta opção (a escolha sozinha não vale)."""
    return (bool(ch) and opcao in _lista(ch.get("sheet") or {}, feature)
            and _td()._tem_habilidade(ch, feature))


# ── Perícias ────────────────────────────────────────────────────────────────

def _tem_pericia(sheet: dict, features, pericia: str) -> bool:
    n = _td()._norm_txt(pericia)
    return any(n == _td()._norm_txt(x) for f in features for x in _lista(sheet, f))


def da_proficiencia(sheet: dict, pericia: str) -> bool:
    return _tem_pericia(sheet, _DAO, pericia)


def dobra(sheet: dict, pericia: str) -> bool:
    return _tem_pericia(sheet, _DOBRAM, pericia)


def vantagem_do_totem(ch: dict, pericia: str) -> bool:
    """Aspecto do Totem: a vantagem que vale fora da luta."""
    if not _tem(ch, "aspecto do totem"):
        return False
    dono = {"atletismo": "Urso", "percepcao": "Águia", "sobrevivencia": "Lobo"}.get(_td()._norm_txt(pericia))
    return bool(dono) and escolheu(ch, "Espírito Selvagem (Totem)", dono)


# ── Totem e Caçador ─────────────────────────────────────────────────────────

def totem(ch: dict | None, qual: str) -> bool:
    """O totem está valendo: escolhido e em Fúria."""
    from rpg import passivas
    return escolheu(ch, "Espírito Selvagem (Totem)", qual) and passivas.em_furia(ch)


def zonas_do_totem(ch: dict | None) -> int:
    return (1 + int(_tem(ch, "sintonia totem"))) if totem(ch, "Águia") else 0


def refaz_a_rolagem(ch: dict | None) -> bool:
    """Assassino Reflexivo (ladino 20): uma vez por turno, o que falhou é rolado de novo. Chamar já gasta."""
    if not _tem(ch, "assassino reflexivo"):
        return False
    cs = memory.campaign.get("combat_state") or {}
    turno = [cs.get("round", 0), cs.get("turn_token", 0)] if cs.get("is_active") else None
    s = ch["sheet"]
    if turno and s.get("_reflexivo") == turno:
        return False
    s["_reflexivo"] = turno
    return True


def slot_do_item(ch: dict | None, slot: str, eco: dict | None) -> str:
    """Mãos Rápidas (Ladrão 3): o item que custaria a Ação sai na ação bônus, enquanto ela estiver livre."""
    livre = slot == "acao" and _tem(ch, "maos rapidas") and not (eco or {}).get("bonus_usada")
    return "bonus" if livre else slot


def _perto(a: dict, b: dict) -> bool:
    return not _td()._distancia(a.get("name", ""), b.get("name", ""))


def _em_campo() -> list[dict]:
    td = _td()
    chars = memory.campaign.get("characters") or {}
    cs = memory.campaign.get("combat_state") or {}
    saida = []
    for nome in cs.get("initiative_order") or []:
        c = chars.get(memory.char_key(nome))
        if (c and (c.get("status") or "").lower() not in td.OUT_OF_COMBAT_STATUSES
                and int((c.get("sheet") or {}).get("vida_atual", 0) or 0) > 0):
            saida.append(c)
    return saida


def lobo_ao_lado(atacante: dict, alvo: dict) -> str:
    """O nome do bárbaro do Lobo que abre a guarda do alvo para o aliado, ou ''."""
    lado = memory.luta_com_o_grupo(atacante)
    if lado == memory.luta_com_o_grupo(alvo):
        return ""
    for c in _em_campo():
        if c is not atacante and memory.luta_com_o_grupo(c) == lado and totem(c, "Lobo") and _perto(c, alvo):
            return c.get("name", "")
    return ""


def urso_ao_lado(alvo: dict) -> str:
    """Sintonia do Urso: quem protege as salvaguardas do aliado, ou ''."""
    if not (memory.campaign.get("combat_state") or {}).get("is_active"):
        return ""
    for c in _em_campo():
        if (c is not alvo and memory.luta_com_o_grupo(c) == memory.luta_com_o_grupo(alvo)
                and totem(c, "Urso") and _tem(c, "sintonia totem") and _perto(c, alvo)):
            return c.get("name", "")
    return ""


def foge_da_oportunidade(ch: dict) -> str:
    """Por que o ataque de oportunidade contra este personagem tem desvantagem, ou ''."""
    if escolheu(ch, "Tática Defensiva", "Escapar da Horda"):
        return "Escapar da Horda"
    return "totem da Águia" if totem(ch, "Águia") else ""


def _token():
    return (memory.campaign.get("combat_state") or {}).get("turn_token")


def dano_extra(atacante: dict, alvo: dict, critico: bool) -> tuple[int, str]:
    """Matador de Colossos: +1d8 uma vez por turno contra quem já está ferido."""
    st, sa = alvo.get("sheet") or {}, atacante.get("sheet") or {}
    if (not escolheu(atacante, "Presa do Caçador", "Matador de Colossos")
            or int(st.get("vida_atual", 0) or 0) >= int(st.get("vida_max", 0) or 0)):
        return 0, ""
    em_luta = (memory.campaign.get("combat_state") or {}).get("is_active")
    if em_luta and sa.get("_colossos_token") == _token():
        return 0, ""
    sa["_colossos_token"] = _token()
    rolos = [random.randint(1, 8) for _ in range(2 if critico else 1)]
    return sum(rolos), f"Matador de Colossos: {len(rolos)}d8 [{' + '.join(map(str, rolos))}] = {sum(rolos)}"


def depois_do_acerto(atacante: dict, alvo: dict, a_distancia: bool) -> list[str]:
    """Sintonia do Lobo (derruba) e Defesa contra Múltiplos Ataques (+4 de CA contra quem acertou)."""
    td = _td()
    linhas = []
    if int((alvo.get("sheet") or {}).get("vida_atual", 0) or 0) <= 0:
        return linhas
    if (not a_distancia and totem(atacante, "Lobo") and _tem(atacante, "sintonia totem")
            and not td._imune_a_condicao(alvo, "caído")):
        s = atacante["sheet"]
        cd = 8 + int(s.get("proficiencia", 2) or 2) + td._modifier(int(s.get("forca", 10) or 10))
        linhas.append(derrubar(alvo, "forca", cd, "Sintonia do Lobo"))
    if (escolheu(alvo, "Tática Defensiva", "Defesa contra Múltiplos Ataques")
            and memory.luta_com_o_grupo(atacante) != memory.luta_com_o_grupo(alvo)):
        alvo["sheet"]["_multiplos"] = {"de": memory.char_key(atacante.get("name", "")), "token": _token()}
    return linhas


def ca_contra_repetidos(atacante: dict, alvo: dict) -> int:
    m = (alvo.get("sheet") or {}).get("_multiplos") or {}
    vale = (m.get("de") == memory.char_key(atacante.get("name", "")) and m.get("token") == _token()
            and (memory.campaign.get("combat_state") or {}).get("is_active"))
    return 4 if vale else 0


def derrubar(alvo: dict, atributo: str, cd: int, rotulo: str) -> str:
    td = _td()
    conds = alvo["sheet"].setdefault("condicoes", [])
    if any(td._norm_txt(c.get("nome", "") if isinstance(c, dict) else c) == "caido" for c in conds):
        return f"{rotulo}: {alvo['name']} já está Caído."
    passou, linha = td._rolar_salvaguarda(alvo, atributo, cd)
    if passou:
        return f"{rotulo}: {alvo['name']}: {linha} — fica de pé."
    conds.append({"nome": "Caído", "duracao": None})
    td._log_combat_event("condition", "", alvo["name"], msg=f"{alvo['name']} cai ({rotulo})")
    return f"{rotulo}: {alvo['name']}: {linha} — fica **Caído**."


def _limpar_golpe(texto: str) -> str:
    return texto.replace(_td()._BONUS_ACTION_HINT, "")


_dentro_da_horda = False


def horda(atacante: dict, alvo: dict, arma: str) -> list[str]:
    """Destruidor de Hordas: o ataque de graça contra outro inimigo na zona do alvo."""
    global _dentro_da_horda
    td = _td()
    cs = memory.campaign.get("combat_state") or {}
    sa = atacante.get("sheet") or {}
    ordem, i = cs.get("initiative_order") or [], cs.get("current_turn_index", 0)
    da_vez = isinstance(i, int) and 0 <= i < len(ordem) and memory.char_key(ordem[i]) == memory.char_key(atacante["name"])
    if (_dentro_da_horda or not cs.get("is_active") or not da_vez or sa.get("_horda_token") == _token()
            or not escolheu(atacante, "Presa do Caçador", "Destruidor de Hordas")):
        return []
    outros = [c for c in _em_campo() if c is not alvo and _perto(c, alvo)
              and memory.luta_com_o_grupo(c) != memory.luta_com_o_grupo(atacante) and not td.poupado(c)]
    if not outros:
        return []
    sa["_horda_token"] = _token()
    outro = min(outros, key=lambda c: int(c["sheet"].get("vida_atual", 0) or 0))
    _dentro_da_horda = True
    try:
        golpe = td.attack_roll(atacante["name"], outro["name"], arma, 6, end_turn=False, _skip_turn_check=True)
    finally:
        _dentro_da_horda = False
    return ["Destruidor de Hordas:\n" + _limpar_golpe(golpe)]


# ── Ação do Caçador: Saraivada e Ataque Giratório ──────────────────────────

def alvos_do_ataque_multiplo(char: dict, alvo: dict | None) -> tuple[list[dict], str]:
    """(quem é atacado, recusa)."""
    td = _td()
    sa = char.get("sheet") or {}
    saraivada = escolheu(char, "Ataque Múltiplo", "Saraivada")
    if not saraivada and not escolheu(char, "Ataque Múltiplo", "Ataque Giratório"):
        return [], "escolha antes a técnica (Saraivada ou Ataque Giratório) na ficha"
    arma = (sa.get("equipamentos") or {}).get("arma_principal") or ""
    if saraivada and not td._arma_de_tiro(arma):
        return [], "a Saraivada pede uma arma de tiro na mão"
    if not saraivada and td._arma_de_tiro(arma):
        return [], "o Ataque Giratório pede uma arma corpo a corpo na mão"
    centro = (alvo or char) if saraivada else char
    alvos = [c for c in _em_campo() if memory.luta_com_o_grupo(c) != memory.luta_com_o_grupo(char)
             and _perto(c, centro) and not td.poupado(c)]
    return alvos, "" if alvos else "nenhum inimigo ao alcance"


def ataque_multiplo(char: dict, alvo: dict | None) -> str:
    td = _td()
    alvos, _ = alvos_do_ataque_multiplo(char, alvo)
    arma = (char["sheet"].get("equipamentos") or {}).get("arma_principal") or "ataque desarmado"
    saida = ""
    for c in alvos:
        if int(char["sheet"].get("vida_atual", 0) or 0) <= 0:
            break
        saida += "\n" + _limpar_golpe(td.attack_roll(char["name"], c["name"], arma, 6, end_turn=False,
                                                     _skip_turn_check=True))
    return saida


# ── Monge da Mão Aberta ─────────────────────────────────────────────────────

MODOS_DA_MAO_ABERTA = {
    "derrubar": "Derrubar: DES ou fica Caído",
    "empurrar": "Empurrar: FOR ou vai para a zona vizinha",
    "sem_reacao": "Sem reação: o alvo não reage até o fim do seu próximo turno",
}


def mao_aberta(char: dict, alvo: dict, modo: str) -> str:
    td = _td()
    if not _tem(char, "tecnicas da mao aberta") or int(alvo["sheet"].get("vida_atual", 0) or 0) <= 0:
        return ""
    s = char["sheet"]
    cd = 8 + int(s.get("proficiencia", 2) or 2) + td._modifier(int(s.get("sabedoria", 10) or 10))
    if modo == "sem_reacao":
        td.dar_efeito_de_combate(alvo, {"nome": "Mão Aberta", "sem_reacao": True,
                                        "ate_fim_turno_de": memory.char_key(char["name"]), "desde_token": _token()})
        return f"\n   Mão Aberta: {alvo['name']} não reage até o fim do próximo turno de {char['name']}."
    if modo == "empurrar":
        passou, linha = td._rolar_salvaguarda(alvo, "forca", cd)
        if passou:
            return f"\n   Mão Aberta: {alvo['name']}: {linha} — não sai do lugar."
        return f"\n   Mão Aberta: {alvo['name']}: {linha} — {empurrar(alvo)}."
    return "\n   " + derrubar(alvo, "destreza", cd, "Mão Aberta")


def empurrar(alvo: dict) -> str:
    td = _td()
    if not td._zonas_ativas():
        return "empurrado para longe (sem zonas, o Mestre narra onde)"
    zonas, aqui = td._zonas(), td._zona_de(alvo["name"])
    i = zonas.index(aqui) if aqui in zonas else 0
    if len(zonas) < 2:
        return "empurrado, mas não há para onde ir"
    destino = zonas[i + 1] if i + 1 < len(zonas) else zonas[i - 1]
    memory.campaign["combat_state"].setdefault("posicoes", {})[memory.char_key(alvo["name"])] = destino
    return f"empurrado para {destino}"


# ── Começo da luta, descanso e nível ────────────────────────────────────────

def ao_rolar_iniciativa(ch: dict) -> list[str]:
    """Batalha Inspiradora: todo o grupo começa com um dado de Inspiração."""
    if not _tem(ch, "batalha inspiradora") or not memory.is_party_member(ch):
        return []
    from rpg import resolucao
    ganhou = []
    for c in list((memory.campaign.get("characters") or {}).values()):
        if (c is not ch and memory.is_party_member(c) and c.get("sheet")
                and int(c["sheet"].get("vida_atual", 0) or 0) > 0):
            resolucao.dar_inspiracao(ch, c)
            ganhou.append(c.get("name", ""))
    return [f"Batalha Inspiradora: {', '.join(ganhou)} com um dado de Inspiração"] if ganhou else []


def ao_acordar(ch: dict) -> str:
    """Tranquilidade: o Santuário que o descanso longo deixa."""
    if not _tem(ch, "tranquilidade", "trinta anos de tranquilidade"):
        return ""
    td = _td()
    s = ch["sheet"]
    cd = 8 + int(s.get("proficiencia", 2) or 2) + td._modifier(int(s.get("sabedoria", 10) or 10))
    td._dar_efeito(s, {"nome": "Santuário (Tranquilidade)", "santuario": cd, "ate": "descanso longo"})
    return f"Tranquilidade: Santuário sobre {ch.get('name')} (SAB CD {cd} para atacá-lo), até atacar."


def santuario_natural(atacante: dict, alvo: dict) -> dict | None:
    """Santuário da Natureza: feras e plantas hesitam diante do druida da Terra."""
    from rpg import tracos
    if (not _tem(alvo, "santuario da natureza")
            or tracos.tipo_de_criatura(atacante) not in ("fera", "planta")):
        return None
    s = alvo["sheet"]
    return {"nome": "Santuário da Natureza",
            "santuario": 8 + int(s.get("proficiencia", 2) or 2) + _td()._modifier(int(s.get("sabedoria", 10) or 10))}


_ATRIBUTOS_DO_NIVEL = {"guerreiro primordial": ("forca", "constituicao"), "sapiencia": ("carisma",)}


def ao_ganhar(ch: dict, sheet: dict, feature: str) -> str:
    """Guerreiro Primordial, Campeão Eterno e Sapiência: +4 no atributo, uma vez."""
    td = _td()
    n = td._norm_txt(feature)
    quais = _ATRIBUTOS_DO_NIVEL.get(n)
    if n == "campeao eterno":
        quais = ("forca",) if int(sheet.get("forca", 10) or 10) >= int(sheet.get("constituicao", 10) or 10) \
            else ("constituicao",)
    if not quais or n in (sheet.get("_ganhos_de_atributo") or []):
        return ""
    sheet.setdefault("_ganhos_de_atributo", []).append(n)
    partes = []
    for a in quais:
        antes = int(sheet.get(a, 10) or 10)
        depois = max(antes, min(24, antes + 4))
        sheet[a] = depois
        partes.append(f"{td._ATRIBUTO_PT[a]} {antes} → {depois}")
        if a == "constituicao":
            ganho = (td._modifier(depois) - td._modifier(antes)) * int(sheet.get("nivel", 1) or 1)
            for k in ("vida_max", "vida_atual"):
                sheet[k] = int(sheet.get(k, 0) or 0) + ganho
    return "; ".join(partes)


def reforcar_invocacao(conjurador: dict, sheet: dict) -> None:
    """Senhor dos Mortos-Vivos e Aliado Convocado Aprimorado."""
    td = _td()
    s = conjurador.get("sheet") or {}
    from rpg import tracos
    morto = tracos.tipo_de_criatura({"sheet": sheet}) == "morto-vivo"
    if morto and _tem(conjurador, "senhor dos mortos vivos"):
        mais, prof = int(s.get("nivel", 1) or 1), int(s.get("proficiencia", 2) or 2)
        sheet["vida_max"] += mais
        sheet["vida_atual"] += mais
        td._dar_efeito(sheet, {"nome": "Senhor dos Mortos-Vivos", "dano_fixo": prof, "ate": "sempre"})
    elif not morto and _tem(conjurador, "aliado convocado aprimorado"):
        sheet["vida_temp"] = max(30, int(sheet.get("vida_temp", 0) or 0))


# ── Companheiro Animal ──────────────────────────────────────────────────────

COMPANHEIRO = "Companheiro Animal"


def modos_companheiro(char: dict) -> dict:
    from rpg import criaturas
    return {k: f"{f['nome']}: {f['pv']} PV, CA {f['ca']}" for k, f in criaturas.FICHAS.items()
            if f["tipo"] == "beast" and not f.get("nao_ataca") and not f.get("de_item")
            and criaturas.nd_valor(f["nd"]) <= 0.25}


def meu_companheiro(char: dict) -> dict | None:
    from rpg import criaturas
    dono = memory.char_key(char.get("name", ""))
    return next((c for c in criaturas._invocadas() if c["invocacao"].get("por") == dono
                 and c["invocacao"].get("magia") == COMPANHEIRO), None)


def companheiro_animal(char, hab, alvo, modo):
    """A fera que segue o Senhor das Feras; chamar outra dispensa a que está com ele."""
    from rpg import criaturas
    td = _td()
    antiga = meu_companheiro(char)
    linhas = [criaturas.dispensar(antiga, "dá lugar à nova")] if antiga else []
    nome = criaturas.invocar(char, modo, 1, COMPANHEIRO, concentracao=False, persistente=True, acompanha=True)[0]
    s, meu = memory.campaign["characters"][memory.char_key(nome)]["sheet"], char["sheet"]
    nivel, prof = int(meu.get("nivel", 1) or 1), int(meu.get("proficiencia", 2) or 2)
    s["vida_max"] = max(int(s["vida_max"]), 4 * nivel)
    s["vida_atual"] = s["vida_max"]
    if _tem(char, "comunicacao exemplar"):
        s["multiattack"] = max(2, int(s.get("multiattack", 1) or 1))
    if _tem(char, "defesa de mestre"):
        td._dar_efeito(s, {"nome": "Defesa de Mestre", "ca": prof, "dano_fixo": prof, "ate": "sempre"})
    linhas.append(f"{nome} passa a acompanhar {char['name']}: {s['vida_max']} PV, luta do lado do grupo e na "
                  f"iniciativa dele")
    return "".join(f"\n   {l}" for l in linhas) + "."


# ── Artes Sombrias ──────────────────────────────────────────────────────────

def modos_artes_sombrias(char: dict) -> dict:
    td = _td()
    modos = {"rastro": "Passos sem Pegadas: +10 em Furtividade para o grupo", "visao": "Visão no Escuro em você"}
    if td._zonas_ativas():
        for z in td._zonas():
            modos[f"escuridao:{z}"] = f"Escuridão em {z}"
            modos[f"silencio:{z}"] = f"Silêncio em {z}"
    else:
        modos.update(escuridao="Escuridão à sua volta", silencio="Silêncio à sua volta")
    return modos


def artes_sombrias(char, hab, alvo, modo):
    from rpg import resolucao
    qual, _, zona = modo.partition(":")
    nome, srd = {"rastro": ("Passos sem Pegadas", "Pass without Trace"), "visao": ("Visão no Escuro", "Darkvision"),
                 "escuridao": ("Escuridão", "Darkness"), "silencio": ("Silêncio", "Silence")}[qual]
    if qual == "visao":
        s = char["sheet"]
        s["visao_no_escuro"] = max(18, int(s.get("visao_no_escuro", 0) or 0))
        return f"\n   {char['name']} enxerga no escuro (18 m)."
    td = _td()
    magia = {"nome": nome, "nome_srd": srd, "custo_mana": 0, "descricao": "", "dado": ""}
    queda = td._start_concentration(char, nome, 2)
    return (f"\n   {queda}" if queda else "") + resolucao.aplicar_magia(char, magia, alvo or char["name"], zona)


# ── Sentido Divino e Consciência Primitiva ─────────────────────────────────

_NOMES_DOS_TIPOS = {"celestial": "celestial", "corruptor": "infernal", "morto-vivo": "morto-vivo", "fada": "feérico",
                    "elemental": "elemental", "aberracao": "aberração", "dragao": "dragão"}


def farejar(tipos) -> list[str]:
    """Quem, entre os que estão em cena, é de um destes tipos: ['Lich (morto-vivo)']."""
    from rpg import tracos
    cs = memory.campaign.get("combat_state") or {}
    chars = memory.campaign.get("characters") or {}
    if cs.get("is_active"):
        perto = _em_campo()
    else:
        aqui = _td()._norm_txt(memory.campaign.get("current_location") or "")
        perto = [c for c in chars.values()
                 if isinstance(c, dict) and aqui and _td()._norm_txt(c.get("local") or "") == aqui
                 and (c.get("status") or "").lower() not in ("morto", "morta")]
    achados = []
    for c in perto:
        t = tracos.tipo_de_criatura(c)
        if t in tipos and not memory.is_party_member(c):
            achados.append(f"{c.get('name')} ({_NOMES_DOS_TIPOS.get(t, t)})")
    return achados


# ---------------------------------------------------------------------------
# Invocações do bruxo que dão uma magia à vontade
# ---------------------------------------------------------------------------
# A magia entra na ficha com o nome da invocação e custo zero. Era só texto: o
# bruxo escolhia Armor of Shadows e não ganhava nada para usar.
INVOCACOES_A_VONTADE = {
    "Armor of Shadows": "Armadura Arcana", "Eldritch Sight": "Detectar Magia",
    "Fiendish Vigor": "Vitalidade Falsa", "Mask of Many Faces": "Disfarçar-se",
    "Misty Visions": "Imagem Silenciosa", "Beast Speech": "Falar com Animais",
}


def invocacoes_na_ficha(char: dict) -> list[str]:
    """Põe na ficha as magias das invocações escolhidas e tira as das que saíram. Pode repetir."""
    feitas = _td()._get_feature_choice(char, "Invocações Sobrenaturais") or []
    nomes = {inv: f"{inv} ({magia})" for inv, magia in INVOCACOES_A_VONTADE.items()}
    habs = char.get("habilidades") or []
    novas = [n for inv, n in nomes.items()
             if inv in feitas and not any(isinstance(h, dict) and h.get("nome") == n for h in habs)]
    saem = {n for inv, n in nomes.items() if inv not in feitas}
    if novas or any(isinstance(h, dict) and h.get("nome") in saem for h in habs):
        char["habilidades"] = ([h for h in habs if not (isinstance(h, dict) and h.get("nome") in saem)]
                               + [{"nome": n, "descricao": "À vontade, sem gastar mana.", "custo_mana": 0, "dado": ""}
                                  for n in novas])
    return novas
