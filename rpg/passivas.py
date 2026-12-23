"""
passivas.py
As características que valem sozinhas na luta: ninguém as "usa", e por isso
ninguém percebia que elas não faziam nada.

POR QUE EXISTE
──────────────
A ficha dizia "Aura de Proteção: você e aliados ganham +CAR em todos os saves"
e o motor nunca somou esse bônus. Evasão, Senso de Perigo, Elusivo, Fúria
Implacável, Discípulo da Vida, Esculpir Magias: o cartão respondia "Passiva:
vale sozinha", e ela não valia. Aqui cada uma tem o seu gancho, chamado de um
lugar só do motor (salvaguarda, dano, cura, começo do turno, iniciativa).

O texto de cada característica fica em tools_dnd (CLASS_FEATURE_DESCS e
ARCHETYPE_FEATURES); o que o motor faz com ela, em TEXTOS, que a ficha mostra.
"""
from __future__ import annotations

from rpg import memory


# O que o motor aplica, na voz do jogo (rpg/resolucao.py junta isto a
# PASSIVAS_NO_MOTOR: é o texto que o cartão da habilidade mostra).
TEXTOS = {
    "senso de perigo": "vantagem nas salvaguardas de DES, menos cego, surdo ou incapacitado",
    "instinto selvagem": "vantagem na iniciativa",
    "resistencia brutal": "uma vez por rodada, o dano físico que você leva cai em 3 + nível",
    "furia implacavel": "na Fúria, o golpe que o derrubaria deixa você com 1 PV (uma vez por descanso longo)",
    "furia devastadora": "o crítico corpo a corpo rola mais um dado da arma",
    "sobrevivente": "no começo do turno, com metade da vida ou menos, recupera 5 + CON",
    "campeao sagrado": "no começo do turno, de pé, recupera 10 PV",
    "furioso implacavel": "na Fúria, imune a Enfeitiçado e a Amedrontado",
    "aura de protecao": "você e os aliados na sua zona somam o seu CAR em toda salvaguarda",
    "aura de coragem": "você e os aliados na sua zona são imunes a Amedrontado",
    "aura de devocao": "você e os aliados na sua zona são imunes a Enfeitiçado",
    "aura de combate": "você e os aliados na sua zona levam metade do dano de magia",
    "aura aprimorada": "as suas auras alcançam também a zona vizinha",
    "pureza do espirito": "infernais, mortos-vivos, feéricos e afins atacam você com desvantagem",
    "pureza de espirito": "infernais, mortos-vivos, feéricos e afins atacam você com desvantagem",
    "implacavel": "imune a Amedrontado",
    "inalteravel": "metade do dano de veneno e vantagem contra Envenenado",
    "evasao": "nas magias de DES que dão metade do dano, passou não leva nada e falhou leva metade",
    "golpes ki aprimorados": "os golpes desarmados contam como mágicos",
    "pureza de corpo": "imune a veneno (o dano e a condição)",
    "ser perfeito": "ao rolar iniciativa sem ki, volta com 4",
    "elusivo": "ninguém ataca você com vantagem enquanto você puder agir",
    "mente escorregadia": "proficiência nas salvaguardas de SAB",
    "visao as cegas": "o invisível e o escuro não escondem ninguém que esteja na sua zona",
    "inspiracao superior": "ao rolar iniciativa sem Inspiração de Bardo, volta com 1",
    "destruicao de mortos vivos": "o morto-vivo fraco que falha contra Expulsar é destruído",
    "discipulo da vida": "a magia de cura cura mais 2 + o círculo dela",
    "bencao do cura": "quem você cura com magia ganha PV temporários (o dobro do seu nível)",
    "renovacao suprema": "a sua magia de cura rola sempre o máximo",
    "resposta tatica": "vantagem na iniciativa",
    "manobra suprema": "ao rolar iniciativa sem Dados de Superioridade, volta com 1",
    "vinculo aprimorado": "o crítico rola mais um dado da arma",
    "resistencia da tempestade": "metade do dano elétrico e de trovão",
    "avatar da batalha": "metade do dano físico de arma que não é mágica",
    "refugio da natureza": "imune a veneno (o dano e a condição)",
    "servidor da natureza": "vantagem nas salvaguardas contra encantamento",
    "mago encantador": "vantagem nas salvaguardas contra encantamento",
    "visao feerica": "imune a Enfeitiçado",
    "pensamento inquebrantavel": "imune a Enfeitiçado e a Amedrontado",
    "resistencia a magia": "vantagem nas salvaguardas contra magia",
    "salvaguarda do abjurador": "ao conjurar Abjuração de 1º círculo ou mais, ganha PV temporários "
                                "(2 por círculo + INT)",
    "esculpir magias": "nas suas magias de Evocação em área, os aliados não levam dano (até 1 + o círculo)",
    "truque potente": "quem passa contra o seu truque de Evocação ainda leva metade",
    "truque empoderado": "soma INT ao dano dos truques de Evocação",
    "sobrecarga": "uma vez por descanso longo, a magia de Evocação de 1º a 5º círculo causa o dano máximo",
    "colhedor de ceifa": "matar com magia de Necromancia dá PV temporários (2 por círculo + INT)",
    "resiliencia insidiosa": "metade do dano necrótico",
    "ancestral draconico": "metade do dano do tipo do seu ancestral",
    "magia elemental afim": "a magia do tipo do seu ancestral causa mais CAR de dano",
    "resistencia sombria": "derrubar um inimigo dá PV temporários (nível + CAR)",
    "dano potencializado": "o truque de dano causa mais 1d8 (2d8 no 14º), uma vez por turno",
    "ataque vindouro": "depois de um crítico com arma, o próximo ataque tem vantagem",
    "forma selvagem primal": "os golpes da fera contam como mágicos",
    "golpes elementais": "os golpes da fera causam mais 1d6 de fogo",
    "trovao estrondoso": "no crítico com arma, o dano elétrico e de trovão sai no máximo",
    "versatilidade": "soma metade da proficiência nos testes de perícia em que não é proficiente",
    "defesa superior do cacador": "vantagem nas salvaguardas contra Amedrontado",
    "recuperacao magica": "depois de um Surto de Magia Selvagem, voltam 2d4 pontos de feitiçaria",
    "intervencao divina superior": "a Intervenção Divina não precisa de rolagem",
    "arquidruida": "a Forma Selvagem não gasta uso",
    "destruicao de mortos vivos": "Expulsar destrói o morto-vivo fraco que falha (ND até 1/2)",
    "destruicao de mortos vivos aprimorada": "Expulsar destrói mortos-vivos de ND maior (1 no 8º, 2 no 11º, 3 no 14º, 4 no 17º)",
    "talento confiavel": "com proficiência, o d20 abaixo de 10 vale 10 nos testes de perícia",
    "recuperacao arcana": "uma vez por dia, no descanso curto, a mana volta em parte",
    "recuperacao natural": "uma vez por dia, no descanso curto, a mana volta em parte",
}

_FISICO = ("bludgeoning", "piercing", "slashing")


def _td():
    from rpg import tools_dnd
    return tools_dnd


def _n(texto) -> str:
    return _td()._norm_txt(str(texto or "")).replace("-", " ")


def tem(ch: dict | None, *nomes: str) -> bool:
    """A ficha tem a característica? Aceita o nome com o subtítulo entre parênteses."""
    alvo = {_n(x) for x in nomes}
    for h in (ch or {}).get("habilidades") or []:
        if not isinstance(h, dict):
            continue
        nome = _n(h.get("nome", ""))
        if nome in alvo or nome.split(" (")[0] in alvo:
            return True
    return False


def nivel(ch: dict) -> int:
    return int(((ch.get("sheet") or {}).get("nivel", 1)) or 1)


def _mod(ch: dict, atributo: str) -> int:
    return _td()._modifier(int(((ch.get("sheet") or {}).get(atributo, 10)) or 10))


def em_furia(ch: dict) -> bool:
    return any(_n(e.get("nome", "")) == "furia" for e in _td()._efeitos_de(ch))


def consciente(ch: dict) -> bool:
    td = _td()
    s = ch.get("sheet") or {}
    return ((ch.get("status") or "").lower() not in td.OUT_OF_COMBAT_STATUSES
            and int(s.get("vida_atual", 0) or 0) > 0
            and not (condicoes(ch) & {"inconsciente", "petrificado", "dormindo"}))


def condicoes(ch: dict) -> set[str]:
    return {_n(c.get("nome", "") if isinstance(c, dict) else c)
            for c in ((ch.get("sheet") or {}).get("condicoes") or [])}


# ---------------------------------------------------------------------------
# Auras do paladino
# ---------------------------------------------------------------------------

def quem_da_aura(alvo: dict, nome: str) -> list[dict]:
    """
    Quem, consciente e do lado de `alvo`, tem a aura e está perto: na mesma
    zona (na vizinha, com a Aura Aprimorada). Sem zonas, todos estão perto;
    fora da luta, vale para o grupo.
    """
    td = _td()
    cs = memory.campaign.get("combat_state") or {}
    todos = memory.campaign.get("characters") or {}
    if cs.get("is_active"):
        chaves = [memory.char_key(n) for n in cs.get("initiative_order") or []]
    elif memory.is_party_member(alvo):
        chaves = [k for k, c in todos.items() if isinstance(c, dict) and memory.is_party_member(c)]
    else:
        chaves = []
    saida = []
    for c in [alvo] + [todos.get(k) for k in chaves]:
        if not c or not c.get("sheet") or any(c is x for x in saida) or not tem(c, nome):
            continue
        if not consciente(c) or memory.luta_com_o_grupo(c) != memory.luta_com_o_grupo(alvo):
            continue
        d = td._distancia(c.get("name", ""), alvo.get("name", "")) if c is not alvo else 0
        if d is not None and d > (1 if tem(c, "aura aprimorada") else 0):
            continue
        saida.append(c)
    return saida


# ---------------------------------------------------------------------------
# Salvaguardas e condições
# ---------------------------------------------------------------------------

def gastar_mares(ch: dict) -> bool:
    """Marés do Caos: a vantagem guardada sai no próximo ataque, teste ou salvaguarda."""
    s = (ch or {}).get("sheet") or {}
    achado = next((e for e in _td()._efeitos(s) if e.get("mares")), None)
    if achado is None:
        return False
    s["efeitos"] = [e for e in s.get("efeitos") or [] if e is not achado]
    return True


def talento_confiavel(ch: dict, d20: int, proficiente: bool) -> int:
    """Ladino 11: com proficiência, d20 abaixo de 10 vale 10."""
    return 10 if proficiente and d20 < 10 and tem(ch, "talento confiavel") else d20


def meia_proficiencia(ch: dict) -> int:
    """Versatilidade (bardo 2) e Atleta Notável: metade da proficiência no teste em que não é proficiente."""
    if not tem(ch, "versatilidade"):
        return 0
    return int(((ch.get("sheet") or {}).get("proficiencia", 2)) or 2) // 2


def na_salvaguarda(alvo: dict, atributo: str, contra: str = "") -> tuple[int, bool, list[str]]:
    """(bônus, vantagem, notas) das passivas do alvo e das auras em volta dele."""
    bonus, vantagem, notas = 0, False, []
    contra = _n(contra)
    conds = condicoes(alvo)
    if atributo == "destreza" and tem(alvo, "senso de perigo") and not conds & {"cego", "surdo", "incapacitado"}:
        vantagem = True
        notas.append("vantagem: Senso de Perigo")
    if contra == "envenenado" and tem(alvo, "inalteravel"):
        vantagem = True
        notas.append("vantagem: Inalterável")
    if contra in ("enfeiticado", "dominado") and tem(alvo, "servidor da natureza", "mago encantador"):
        vantagem = True
        notas.append("vantagem contra encantamento")
    raca = _n((alvo.get("sheet") or {}).get("raca", ""))
    if contra == "envenenado" and raca.startswith("anao"):
        vantagem = True
        notas.append("vantagem: resistência dos anões")
    if contra in ("enfeiticado", "dominado") and (raca.startswith("elfo") or raca == "meio elfo"):
        vantagem = True
        notas.append("vantagem: ancestralidade feérica")
    if contra == "amedrontado" and raca.startswith("halfling"):
        vantagem = True
        notas.append("vantagem: bravura dos halflings")
    from rpg import tracos
    if tracos._magias_em_curso > 0:
        if raca.startswith("gnomo") and atributo in ("inteligencia", "sabedoria", "carisma"):
            vantagem = True
            notas.append("vantagem: astúcia dos gnomos")
        if tem(alvo, "resistencia a magia"):
            vantagem = True
            notas.append("vantagem: Resistência a Magia")
        for e in _td()._efeitos_de(alvo):
            if e.get("vantagem_save_magia"):
                vantagem = True
                notas.append(f"vantagem contra magia: {e.get('nome', 'efeito')}")
        from rpg import itens_em_uso
        aura = itens_em_uso.aura_contra_magia(alvo)
        if aura:
            vantagem = True
            notas.append(f"vantagem contra magia: {aura}")
    from rpg import escolhidas
    if contra == "amedrontado" and escolhidas.escolheu(alvo, "Tática Defensiva", "Vontade de Aço"):
        vantagem = True
        notas.append("vantagem: Vontade de Aço")
    if contra == "amedrontado" and tem(alvo, "defesa superior do cacador"):
        vantagem = True
        notas.append("vantagem: Defesa Superior do Caçador")
    if gastar_mares(alvo):
        vantagem = True
        notas.append("vantagem: Marés do Caos")
    donos = quem_da_aura(alvo, "aura de protecao")
    if donos:
        melhor = max(donos, key=lambda c: _mod(c, "carisma"))
        bonus = max(1, _mod(melhor, "carisma"))
        notas.append(f"Aura de Proteção de {melhor.get('name')}: +{bonus}")
    return bonus, vantagem, notas


_IMUNES = {
    "pureza de corpo": ("envenenado",),
    "passos da terra": ("lentidao",),
    "saude divina": ("doente", "doenca", "contagio", "contaminado"),
    "refugio da natureza": ("envenenado",),
    "visao feerica": ("enfeiticado", "dominado"),
    "pensamento inquebrantavel": ("enfeiticado", "dominado", "amedrontado"),
    "implacavel": ("amedrontado",),
}


def imune_a(ch: dict, condicao: str) -> bool:
    c = _n(condicao)
    if c == "assustado":
        c = "amedrontado"
    for nome, conds in _IMUNES.items():
        if c in conds and tem(ch, nome):
            return True
    if c in ("enfeiticado", "dominado", "amedrontado") and tem(ch, "furioso implacavel") and em_furia(ch):
        return True
    if c == "amedrontado" and quem_da_aura(ch, "aura de coragem"):
        return True
    return c in ("enfeiticado", "dominado") and bool(quem_da_aura(ch, "aura de devocao"))


def desvantagem_de_extraplanar(alvo: dict) -> bool:
    """Pureza do Espírito: a Proteção contra o Mal e o Bem, sem acabar."""
    return tem(alvo, "pureza do espirito", "pureza de espirito")


# ---------------------------------------------------------------------------
# Dano recebido
# ---------------------------------------------------------------------------

_DO_ANCESTRAL = {"vermelho": "fire", "ouro": "fire", "dourado": "fire", "latao": "fire",
                 "azul": "lightning", "bronze": "lightning", "verde": "poison",
                 "branco": "cold", "prata": "cold", "preto": "acid", "negro": "acid", "cobre": "acid"}


def tipo_do_ancestral(ch: dict) -> str:
    """O tipo de dano da Linhagem Dracônica, ou '' se a cor não foi escolhida."""
    td = _td()
    escolha = _n(td._get_feature_choice(ch, "Ancestral Dracônico") or "")
    for h in ch.get("habilidades") or []:
        if isinstance(h, dict) and _n(h.get("nome", "")).startswith("ancestral draconico"):
            escolha += " " + _n(h.get("nome", ""))
    for cor, tipo in _DO_ANCESTRAL.items():
        if cor in escolha.split() or f"({cor})" in escolha:
            return tipo
    return ""


def fator_de_dano(alvo: dict, tipo: str, arma_magica: bool) -> tuple[float, str]:
    """(multiplicador, nota) das características do alvo contra este tipo de dano."""
    from rpg import tracos
    if tipo == "poison" and tem(alvo, "pureza de corpo", "refugio da natureza"):
        return 0.0, "imune a veneno (característica)"
    if "petrificado" in condicoes(alvo):
        return 0.5, "Petrificado: resistência a todo dano"
    if tipo == "poison" and tem(alvo, "inalteravel"):
        return 0.5, "Inalterável: metade do veneno"
    if tipo in ("lightning", "thunder") and tem(alvo, "resistencia da tempestade"):
        return 0.5, "Resistência da Tempestade: metade"
    if tipo == "necrotic" and tem(alvo, "resiliencia insidiosa"):
        return 0.5, "Resiliência Insidiosa: metade"
    if tipo in _FISICO and not arma_magica and tem(alvo, "avatar da batalha"):
        return 0.5, "Avatar da Batalha: metade"
    from rpg import escolhidas
    if tipo and tipo != "psychic" and escolhidas.totem(alvo, "Urso"):
        return 0.5, "Totem do Urso: metade"
    if tipo and any(escolhidas._TIPO[n] == tipo and escolhidas.escolheu(alvo, "Resistência Aprimorada", n)
                    for n in escolhidas._TIPO):
        return 0.5, "Resistência Aprimorada: metade"
    if tipo and tem(alvo, "ancestral draconico") and tipo == tipo_do_ancestral(alvo):
        return 0.5, "Ancestral Dracônico: metade"
    if tracos._magias_em_curso > 0 and quem_da_aura(alvo, "aura de combate"):
        return 0.5, "Aura de Combate: metade do dano de magia"
    from rpg import itens_em_uso
    return itens_em_uso.fator_de_dano(alvo, tipo, arma_magica)


def resistencia_brutal(alvo: dict, fisico: int) -> tuple[int, str]:
    """Quanto do dano físico o bárbaro corta agora (uma vez por rodada)."""
    if fisico <= 0 or not tem(alvo, "resistencia brutal") or not consciente(alvo):
        return 0, ""
    cs = memory.campaign.get("combat_state") or {}
    s = alvo["sheet"]
    if cs.get("is_active"):
        marca = [int(cs.get("round", 1) or 1), len(cs.get("initiative_order") or [])]
        if s.get("_brutal_rodada") == marca:
            return 0, ""
        s["_brutal_rodada"] = marca
    corte = min(fisico - 1, 3 + nivel(alvo))
    return (corte, f"Resistência Brutal: -{corte} no dano físico") if corte > 0 else (0, "")


def furia_implacavel(alvo: dict) -> str:
    """O golpe derrubaria: na Fúria, o bárbaro fica com 1 PV e gasta o uso."""
    td = _td()
    if (not tem(alvo, "furia implacavel") or not em_furia(alvo)
            or (td.usos_restantes(alvo, "Fúria Implacável") or 0) <= 0):
        return ""
    td._gastar_uso(alvo, "Fúria Implacável")
    return f"Fúria Implacável: {alvo.get('name')} se recusa a cair e fica com 1 PV"


def evasao(alvo: dict, atributo: str, passou: bool, da_metade: bool, dano: int) -> tuple[int, str]:
    """(dano, nota). Só onde passar daria metade, e só quem pode agir."""
    if (atributo != "destreza" or not da_metade or not tem(alvo, "evasao")
            or _td()._impedido_de_agir(alvo) or not consciente(alvo)):
        return dano, ""
    if passou:
        return 0, "Evasão: nenhum dano"
    return dano // 2, "Evasão: metade do dano"


# ---------------------------------------------------------------------------
# Começo do turno e iniciativa
# ---------------------------------------------------------------------------

def no_inicio_do_turno(ch: dict) -> list[str]:
    td = _td()
    s = ch.get("sheet") or {}
    vida, maximo = int(s.get("vida_atual", 0) or 0), int(s.get("vida_max", 0) or 0)
    if vida <= 0 or (ch.get("status") or "").lower() in td.OUT_OF_COMBAT_STATUSES:
        return []
    fontes = []
    if tem(ch, "sobrevivente") and vida <= maximo // 2:
        fontes.append(("Sobrevivente", max(1, 5 + _mod(ch, "constituicao"))))
    if tem(ch, "campeao sagrado"):
        fontes.append(("Campeão Sagrado", 10))
    for e in td._efeitos(s):
        if int(e.get("cura_por_turno", 0) or 0) > 0:
            fontes.append((e.get("nome", "efeito"), int(e["cura_por_turno"])))
    linhas = []
    if td.sem_cura(ch):
        fontes = []
    for nome, quanto in fontes:
        antes = int(s.get("vida_atual", 0) or 0)
        depois = max(antes, min(td._hp_max_efetivo(s), antes + quanto))
        if depois == antes:
            continue
        s["vida_atual"] = depois
        linha = f"{ch.get('name')} recupera {depois - antes} PV ({nome}): {antes} → {depois}/{maximo}"
        td._log_combat_event("regen", ch.get("name", ""), ch.get("name", ""), msg=linha, hp=depois, hp_max=maximo)
        linhas.append(linha)
    # Heroísmo: os PV temporários voltam a cada turno.
    for e in td._efeitos(s):
        quanto = int(e.get("pv_temp_por_turno", 0) or 0)
        if quanto > int(s.get("vida_temp", 0) or 0):
            s["vida_temp"] = quanto
            linhas.append(f"{ch.get('name')} volta a ter {quanto} PV temporários ({e.get('nome', 'efeito')})")
    return linhas


def vantagem_na_iniciativa(ch: dict) -> str:
    for nome, rotulo in (("instinto selvagem", "Instinto Selvagem"), ("resposta tatica", "Resposta Tática")):
        if tem(ch, nome):
            return rotulo
    return next((e["nome"] for e in _td()._efeitos_de(ch) if e.get("vantagem_iniciativa")), "")


def ao_rolar_iniciativa(ch: dict) -> list[str]:
    """Ser Perfeito, Inspiração Superior, Manobra Suprema: o recurso zerado volta em parte."""
    td = _td()
    linhas = []
    for nome, recurso, quantos in (("ser perfeito", "Ki", 4),
                                   ("inspiracao superior", "Inspiração de Bardo", 1),
                                   ("manobra suprema", "Dados de Superioridade", 1)):
        if tem(ch, nome) and td.usos_restantes(ch, recurso) == 0:
            maximo = td.usos_maximos(ch, recurso) or quantos
            ch["sheet"].setdefault("usos", {})[td._chave_de_uso(recurso)] = min(quantos, maximo)
            linhas.append(f"{ch.get('name')} recupera {min(quantos, maximo)} de {recurso}")
    from rpg import escolhidas
    return linhas + escolhidas.ao_rolar_iniciativa(ch)


# ---------------------------------------------------------------------------
# Magia: dano, cura e o que sobra para quem conjurou
# ---------------------------------------------------------------------------

def _escola(m: dict) -> str:
    return _n((m or {}).get("escola", ""))


def _e_da_escola(m: dict, *nomes: str) -> bool:
    e = _escola(m)
    return bool(e) and any(e.startswith(_n(n)) for n in nomes)


def no_dano_da_magia(char: dict, m: dict, tipo: str, dados: int, faces: int, bonus: int,
                     circulo: int) -> tuple[int, int, list[str]]:
    """
    (soma fixa, total máximo ou 0, notas) que as características põem no dano
    de UMA magia: Truque Empoderado, Magia Elemental Afim, Dano
    Potencializado e Sobrecarga (esta troca o dado pelo máximo).
    """
    td = _td()
    import random
    soma, maximo, notas = 0, 0, []
    truque = int((m or {}).get("nivel", 0) or 0) == 0
    if truque and tem(char, "truque empoderado") and _e_da_escola(m, "evoc"):
        v = max(0, _mod(char, "inteligencia"))
        soma += v
        notas.append(f"Truque Empoderado: +{v}")
    if tipo and tem(char, "magia elemental afim") and tipo == tipo_do_ancestral(char):
        v = max(0, _mod(char, "carisma"))
        soma += v
        notas.append(f"Magia Elemental Afim: +{v}")
    if truque and tem(char, "dano potencializado"):
        token = (memory.campaign.get("combat_state") or {}).get("turn_token")
        if char["sheet"].get("_potencializado_token") != token or token is None:
            char["sheet"]["_potencializado_token"] = token
            n = 2 if nivel(char) >= 14 else 1
            v = sum(random.randint(1, 8) for _ in range(n))
            soma += v
            notas.append(f"Dano Potencializado: {n}d8 = +{v}")
    if (not truque and 1 <= circulo <= 5 and dados and tem(char, "sobrecarga") and _e_da_escola(m, "evoc")
            and (td.usos_restantes(char, "Sobrecarga") or 0) > 0):
        td._gastar_uso(char, "Sobrecarga")
        maximo = dados * faces + bonus
        notas.append(f"Sobrecarga: dano máximo ({maximo})")
    return soma, maximo, notas


def meio_dano_do_truque(char: dict, m: dict) -> bool:
    """Truque Potente: quem passa contra o truque de Evocação ainda leva metade."""
    return (int((m or {}).get("nivel", 0) or 0) == 0 and _e_da_escola(m, "evoc")
            and tem(char, "truque potente"))


def esculpidos(char: dict, m: dict, alvos: list[dict], circulo: int) -> list[dict]:
    """Esculpir Magias: os aliados que a área de Evocação poupa."""
    if not tem(char, "esculpir magias") or not _e_da_escola(m, "evoc"):
        return []
    lado = memory.luta_com_o_grupo(char)
    return [a for a in alvos if memory.luta_com_o_grupo(a) == lado][:1 + max(0, circulo)]


def na_cura(char: dict, m: dict, dados: int, faces: int, bonus: int, total: int,
            circulo: int) -> tuple[int, list[str]]:
    """(total, notas) da cura com o Domínio da Vida."""
    notas = []
    if not m or int(m.get("nivel", 0) or 0) < 1:
        return total, notas
    if faces and tem(char, "renovacao suprema"):
        total = dados * faces + bonus
        notas.append(f"Renovação Suprema: cura máxima ({total})")
    if tem(char, "discipulo da vida"):
        total += 2 + circulo
        notas.append(f"Discípulo da Vida: +{2 + circulo}")
    return total, notas


def depois_da_cura(char: dict, m: dict, alvo: dict) -> str:
    if not m or int(m.get("nivel", 0) or 0) < 1 or not tem(char, "bencao do cura"):
        return ""
    s = alvo.setdefault("sheet", {})
    v = 2 * nivel(char)
    if v <= int(s.get("vida_temp", 0) or 0):
        return ""
    s["vida_temp"] = v
    return f"Bênção do Cura: {alvo.get('name')} ganha {v} PV temporários"


def _temporarios(ch: dict, quanto: int, nome: str) -> str:
    s = ch.setdefault("sheet", {})
    if quanto <= int(s.get("vida_temp", 0) or 0):
        return ""
    s["vida_temp"] = quanto
    return f"{nome}: {ch.get('name')} ganha {quanto} PV temporários"


def ao_conjurar(char: dict, m: dict, circulo: int) -> str:
    """Salvaguarda do Abjurador."""
    if circulo < 1 or not _e_da_escola(m, "abju") or not tem(char, "salvaguarda do abjurador"):
        return ""
    return _temporarios(char, 2 * circulo + max(0, _mod(char, "inteligencia")), "Salvaguarda do Abjurador")


def ao_derrubar(quem: dict, alvo: dict, m: dict | None = None, circulo: int = 0) -> list[str]:
    """Resistência Sombria (bruxo) e Colhedor de Ceifa (necromante)."""
    if not quem or memory.luta_com_o_grupo(quem) == memory.luta_com_o_grupo(alvo) or not consciente(quem):
        return []
    linhas = []
    if tem(quem, "resistencia sombria"):
        linhas.append(_temporarios(quem, max(1, nivel(quem) + _mod(quem, "carisma")), "Resistência Sombria"))
    if m and circulo >= 1 and _e_da_escola(m, "necro") and tem(quem, "colhedor de ceifa"):
        linhas.append(_temporarios(quem, 2 * circulo + max(0, _mod(quem, "inteligencia")), "Colhedor de Ceifa"))
    return [l for l in linhas if l]


# ---------------------------------------------------------------------------
# Descanso
# ---------------------------------------------------------------------------

def recuperacao_no_descanso_curto(ch: dict) -> str:
    """
    Recuperação Arcana (mago) e Natural (druida da Terra): uma vez por dia, no
    descanso curto, a mana de espaços que somam metade do nível, nenhum acima
    do 5º círculo.
    """
    td = _td()
    nome = next((x for x in ("recuperacao arcana", "recuperacao natural")
                 if any(isinstance(h, dict) and _n(h.get("nome", "")) == x
                        for h in ch.get("habilidades") or [])), "")
    if not nome:
        return ""
    s = ch["sheet"]
    atual, maximo = int(s.get("mana_atual", 0) or 0), int(s.get("mana_max", 0) or 0)
    if atual >= maximo or (td.usos_restantes(ch, nome) or 0) <= 0:
        return ""
    resto, mana = (nivel(ch) + 1) // 2, 0
    while resto > 0:
        circulo = min(5, resto)
        mana += td.SPELL_MANA_COST[circulo]
        resto -= circulo
    td._gastar_uso(ch, nome)
    s["mana_atual"] = min(maximo, atual + mana)
    rotulo = "Recuperação Arcana" if nome.endswith("arcana") else "Recuperação Natural"
    return f"{rotulo}: +{s['mana_atual'] - atual} de mana ({atual} → {s['mana_atual']}/{maximo})"
