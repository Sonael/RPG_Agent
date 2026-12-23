"""
figuras.py
Com que corpo cada combatente aparece nas cenas de palco da luta.

POR QUE EXISTE
──────────────
O Mestre inventa personagem e monstro à vontade, e não há desenho para todos. A
tela tem um conjunto fechado de figuras (static/js/cenas.js), e aqui se decide
qual delas é a de cada um: pela classe, pelo nome, pelo tipo da criatura, pela
arma. Aqui também se decide quem é o CHEFE da luta, que ganha uma entrada, e o
que ele disse, quando a narração trouxe a fala dele.

Nada disto muda regra nenhuma: é só o que a tela mostra.
"""
from __future__ import annotations

import re

from rpg import memory


def _n(texto) -> str:
    from rpg.tools_dnd import _norm_txt
    return " ".join(_norm_txt(str(texto or "")).split())


# As figuras que a tela sabe desenhar. tests/test_figuras.py confere com o JS.
PESSOAS = ("guerreiro", "paladino", "barbaro", "arqueiro", "clerigo", "mago", "bardo", "monge",
           "ladino", "bandido", "capitao", "cultista", "viajante")
CRIATURAS = ("goblin", "bruto", "esqueleto", "zumbi", "fantasma", "vampiro", "fera", "aranha", "serpente",
             "dragao", "gosma", "planta", "golem", "elemental", "demonio", "alado", "aberracao")

_PELA_CLASSE = {
    "barbaro": "barbaro", "guerreiro": "guerreiro", "paladino": "paladino", "patrulheiro": "arqueiro",
    "bardo": "bardo", "clerigo": "clerigo", "druida": "clerigo", "monge": "monge", "ladino": "ladino",
    "mago": "mago", "feiticeiro": "mago", "bruxo": "mago", "arcanista": "mago",
}

# O que o nome (ou a raça da ficha) já diz. A ordem importa: "aranha gigante" é
# aranha, e "esqueleto de dragão" é esqueleto.
_PELO_NOME = [
    ("esqueleto", r"esquelet|caveira|\blich|\bossad|skeleton"),
    ("zumbi", r"zumbi|carnical|carnicais|\bghoul|\bmumia|cadaver|morto[- ]vivo|putrefat|necrotic|zombie|infectad"),
    ("fantasma", r"fantasma|espectr|aparic|assombrac|poltergeist|\balma penada|espirito|\bwraith|banshee|sombra viva|ghost|specter"),
    ("vampiro", r"vampir|\bstrahd"),
    ("aranha", r"aranha|escorpi|inset|besour|centopei|formig|louva|escaravelh|aracnid|spider|scorpion|centipede|beetle"),
    ("serpente", r"serpente|cobra|vibora|\bnaga\b|\bhidra|\bverme|minhoca|enguia|jiboia|snake|worm"),
    ("dragao", r"drag[ao]o|dragoes|draco\b|dragonet|wyvern|\bdrake|dragon"),
    ("alado", r"harpia|gargul|morcego|corvo|\baguia|\babutre|\bcoruja|\bestirge|\bgrifo|hipogrifo|\bfada|\bbat\b|raven|eagle|\bowl\b"),
    ("gosma", r"gosma|\blimo\b|geleia|\bcubo gelatin|\blama viva|ooze|slime|pudim"),
    ("planta", r"planta|arvore|\btreant|\bente\b|cipo|fungo|cogumel|espinheir|trepadeira|\braiz\b|\braizes\b|videira|\bvine|shrieker"),
    ("golem", r"golem|constructo|automato|armadura animada|estatua|boneco|espantalho|animad[ao]|marionete|robo\b|android|sentinela de|guardi\w+ de (?:pedra|ferro|aco|bronze|barro)"),
    ("elemental", r"elemental|\bsalamandra|\bigneo|chama viva|\bmephit|\bgenio\b|\befreet|\bazer"),
    ("demonio", r"demoni|diabo|\bdiabret|\bimp\b|infernal|\bquasit|\bsucubo|\bincubo|\bbalor|tinhoso|capeta|devil|demon"),
    ("aberracao", r"\bobservador\b(?! d)|devorador de mente|tentacul|aberra|\baboleth|horror|\bmimico|\baberto|beholder|estranho ser|coisa"),
    ("goblin", r"goblin|kobold|gnoll|diabrete|\bimpe\b|hobgob|bugbear"),
    ("fera", r"lobo|\burs[oa]|javali|\brat[oa]|ratazana|felin|pantera|\bleao|leoa|tigre|\bcao\b|\bcaes\b|cachorr|mastim|hiena|raposa|"
             r"\bfera|\bbesta\b|\bboi\b|\bvaca|touro|cavalo|\balce|cervo|crocodil|lagart|\bsapo|wolf|bear|boar|hound|\brat\b"),
    ("bruto", r"\bogr[oe]|\btroll|\borcs?\b|meio-orc|gigante\b|ciclope|ettin|minotaur|giant|brutamont"),
]
_PELO_TIPO = [
    ("fera", r"beast|\bfera|\bbesta|monstros|monstruos"), ("dragao", r"dragon|dragao"), ("esqueleto", r"undead|morto-vivo|morto vivo"),
    ("gosma", r"ooze|limo|gosma"), ("planta", r"plant"), ("demonio", r"fiend|demonio|diabo|infernal|corruptor"),
    ("elemental", r"elemental"), ("golem", r"construct"), ("bruto", r"giant|gigante"), ("aberracao", r"aberra"),
    ("alado", r"\bfey\b|fada"), ("clerigo", r"celestial"),
]
_PELO_OFICIO = [
    ("capitao", r"\bcapita|pirata|corsari|almirante|contramestre"),
    ("arqueiro", r"arqueir|besteir|cacador|batedor|patrulh|atirador|\bscout|archer"),
    ("cultista", r"cultist|\bseita|sectari|fanatic|adorador|ocultist|encapuz"),
    ("mago", r"\bmag[oa]s?\b|\bbrux|feiticei|necromant|arcan|ilusionist|conjurador|xama|mage\b"),
    ("clerigo", r"sacerdot|clerig|acolit|\bpadre|\bfreira|\bmonja|curandeir|druid|priest"),
    ("guerreiro", r"\bguard|soldad|cavaleir|vigia\b|sentinela|legionari|veteran|gladiador|espadachi|\blanceir|patrulheiro da cidade|knight|guard"),
    ("barbaro", r"barbar|berserk|\bselvagem|tribal"),
    ("bardo", r"\bbard|menestrel|trovador"),
    ("monge", r"\bmonge|lutador|pugilist"),
    ("ladino", r"assassin|espi[ao]\b|ladrao|ladra\b|ladino|gatun"),
    ("bandido", r"bandid|salteador|mercenari|capanga|brigao|criminos|contraband|saqueador|bandit|thug"),
    ("viajante", r"prefeit|\bnobre|mercador|taverneir|estalajad|aldea|campones|ferreir|cozinheir|escriba|conselheir|commoner|noble"),
]
_PELA_ARMA = [
    ("arqueiro", r"\barco|besta|\bfunda"), ("mago", r"cajado|varinha|grimorio|orbe"), ("barbaro", r"machado grande|montante|clava grande"),
    ("clerigo", r"\bmaca\b|\bmaça\b|martelo de guerra"), ("guerreiro", r"espada longa|espada larga|lanca|alabarda|machado|martelo"),
]

# (as cores que a descrição do personagem pode trazer, de _norm_txt)
_CABELO = [
    ("#b5532a", r"ruiv|cabelos? (?:\w+ ){0,2}(?:vermelh|acobread|cor de fogo)"),
    ("#d9b35a", r"loir|cabelos? (?:\w+ ){0,2}(?:dourad|cor de palha|amarel)"),
    ("#cfd0d8", r"grisalh|cabelos? (?:\w+ ){0,2}(?:branc|pratead|cinz)|barba branca"),
    ("#2f2a33", r"cabelos? (?:\w+ ){0,2}(?:negr|pret|escur)"),
    ("#6d4a28", r"cabelos? (?:\w+ ){0,2}castanh|morena de"),
]
_PELE_DA_RACA = [
    ("#8fae6b", r"meio-orc|\borc"), ("#c7706a", r"tiefling|meio-demonio"), ("#b5683f", r"draconat|dragonborn"),
    ("#7d7a9c", r"\bdrow|elfo negro|elfa negra|elfo da escuridao"),
]
_PELE = [
    ("#8a5a3c", r"pele (?:\w+ ){0,2}(?:negr|escur|ebano)"), ("#b98055", r"pele (?:\w+ ){0,2}(?:moren|parda|bronze|marrom|cobre)"),
    ("#f3d9c2", r"pele (?:\w+ ){0,2}(?:palid|clar|branc|alv)"),
]


# Sem nenhuma pista no nome, só vira pessoa quem tem raça de pessoa. O resto é a
# ficha redonda (tipo ""), que serve para qualquer coisa.
_GENTE = r"human|\belf|meio-elf|\bana[os]?\b|\banoes|halfling|gnom|tiefling|draconat|dragonborn|meio-orc|\bdrow|genasi|aasimar"


def _achar(tabela, texto: str) -> str:
    return next((v for v, exp in tabela if re.search(exp, texto)), "")


def figura_de(ch: dict) -> dict:
    """{"tipo", "pele", "cabelo"}: o tipo vazio é a ficha redonda; pele e cabelo
    vazios, quando ninguém os descreveu."""
    ch = ch or {}
    s = ch.get("sheet") or {}
    classe, raca = _n(s.get("classe")), _n(s.get("raca"))
    nome, desc = _n(ch.get("name")), _n(f"{ch.get('description') or ''} {ch.get('traits') or ''}")
    arma = _n((s.get("equipamentos") or {}).get("arma_principal"))
    da_classe = next((v for k, v in _PELA_CLASSE.items() if classe.startswith(k)), "")
    if s.get("_forma_selvagem"):
        tipo = _achar(_PELO_NOME, _n(str(s.get("_forma_selvagem")))) or "fera"
    elif da_classe:
        tipo = "arqueiro" if da_classe in ("guerreiro", "ladino") and _achar(_PELA_ARMA[:1], arma) else da_classe
    else:
        # A raça de um monstro do compêndio é o nome dele; a de gente, "humano".
        tipo = (_achar(_PELO_NOME, f"{nome} {raca}") or _achar(_PELO_OFICIO, f"{nome} {raca}")
                or _achar(_PELO_TIPO, _n(s.get("tipo"))) or _achar(_PELO_OFICIO, desc) or _achar(_PELA_ARMA, arma)
                or ("" if not re.search(_GENTE, raca) else "bandido" if memory.lado_no_combate(ch) == "inimigo" else "viajante"))
    return {"tipo": tipo, "pele": _achar(_PELE_DA_RACA, raca) or _achar(_PELE, desc), "cabelo": _achar(_CABELO, desc)}


# ═══ O chefe ═════════════════════════════════════════════════════════════════

_CARGO = (r"\bchefe|\bcapita|\brei\b|\brainha\b|\blorde?\b|\bsenhor[a]? d|\bgeneral\b|comandante|\blider\b|matriarca|patriarca|"
          r"\balfa\b|\banciao|\barqui|\bmestre d|\bbarao|\bbaronesa|\bconde\b|\bcondessa|\bduque|imperador|imperatriz|principe|princesa|supremo|suprema")


def _ficha(c: dict) -> dict:
    return (memory.campaign["characters"].get(memory.char_key(c.get("name", ""))) or {}).get("sheet") or {}


def chefe(combatentes: list[dict]) -> str:
    """
    O nome do chefe inimigo desta luta, ou "". São os combatentes de
    combat_snapshot(). É um só: quem está por trás da missão rápida, quem tem
    ação lendária, quem tem cargo no nome, ou quem é muito maior que os outros.
    """
    from rpg import rapida
    maus = [c for c in combatentes if c.get("lado") == "inimigo"]
    if not maus:
        return ""
    vida = lambda c: int(c.get("hp_max") or 0)
    maus = sorted(maus, key=vida, reverse=True)
    for prova in (
        lambda c: bool(rapida.e_o_vilao(c.get("name", ""))),
        lambda c: any(_ficha(c).get(k) for k in ("lendarias", "resistencia_lendaria", "covil")),
        lambda c: bool(re.search(_CARGO, _n(c.get("name")))),
    ):
        achado = next((c for c in maus if prova(c)), None)
        if achado:
            return achado["name"]
    maior = maus[0]
    if len(maus) > 1:
        return maior["name"] if vida(maior) >= 2 * vida(maus[1]) and vida(maior) >= 20 else ""
    grupo = sum(vida(c) for c in combatentes if c.get("lado") != "inimigo")
    return maior["name"] if grupo and vida(maior) >= .8 * grupo else ""


# ═══ A fala ══════════════════════════════════════════════════════════════════

_DIZER = (r"(?:diz|disse|fala|falou|grit\w+|berr\w+|brad\w+|rosn\w+|rug\w+|ri|riu|sibil\w+|sussurr\w+|murmur\w+|respond\w+|"
          r"orden\w+|ameac\w+|zomb\w+|exclam\w+|anunci\w+|avis\w+|pergunt\w+|retruc\w+|provoc\w+|declar\w+|debocha\w*|coment\w+|gaguej\w+|gargalh\w+|sentenci\w+|resmung\w+|cochich\w+|troveja\w*|cospe|cuspiu)")
LONGA = 96
_SEM_VALOR = ("dos", "das", "com", "sem", "que", "uma", "seu", "sua", "para", "pelo", "pela", "npc")


def fala_de(nome: str, narracao: str) -> str:
    """
    O que `nome` disse nesta narração, ou "". Só vale a fala com dono escrito
    logo depois dela ("— Peguem todos! — rosna o Capitão."): a frase solta pode
    ser de qualquer um, e pôr na boca do chefe o que ele não disse é pior que
    deixá-lo calado.
    """
    partes = [p for p in re.findall(r"\w+", _n(nome)) if len(p) >= 3 and p not in _SEM_VALOR]
    if not partes or not narracao:
        return ""
    dono = re.compile(rf"^{_DIZER}(?: \w+)?,? (?:o |a |os |as )?(?:\w+ )?(?:{'|'.join(map(re.escape, partes))})\b")
    achada = ""
    for linha in str(narracao).splitlines():
        linha = re.sub(r"[*_>`]+", "", linha).strip()
        trechos = []
        if re.match(r"^[—–-]", linha):
            pedacos = [p.strip() for p in re.split(r"(?:^|\s)[—–-]+\s*", linha) if p.strip()]
            trechos = list(zip(pedacos[0::2], pedacos[1::2]))
        else:
            trechos = [(m.group(1), linha[m.end():].lstrip(" ,.—–-")) for m in re.finditer(r"[\"“«]([^\"”»]{3,})[\"”»]", linha)]
        for fala, resto in trechos:
            if dono.match(_n(resto)):
                achada = fala.strip()
    if len(achada) > LONGA:
        curta = re.match(r".{8,}?[.!?…](?=\s|$)", achada)
        achada = curta.group(0) if curta and len(curta.group(0)) <= LONGA else ""
    return achada


def guardar_falas(narracao: str) -> None:
    """A resposta do Mestre acabou com uma luta aberta: guarda o que cada inimigo
    disse nela, para a entrada do chefe."""
    cs = memory.campaign.get("combat_state") or {}
    if not cs.get("is_active") or not narracao:
        return
    for nome in cs.get("initiative_order") or []:
        ch = memory.campaign["characters"].get(memory.char_key(nome)) or {}
        if memory.lado_no_combate(ch) == "inimigo":
            fala = fala_de(ch.get("name", nome), narracao)
            if fala:
                cs.setdefault("falas", {})[ch.get("name", nome)] = fala


def vestir(combatentes: list[dict]) -> None:
    """Põe em cada combatente da tela a figura; no chefe, a marca e a fala."""
    quem = chefe(combatentes)
    falas = (memory.campaign.get("combat_state") or {}).get("falas") or {}
    for c in combatentes:
        c["figura"] = figura_de(memory.campaign["characters"].get(memory.char_key(c["name"])) or {})
        c["chefe"] = c["name"] == quem
        c["fala"] = falas.get(c["name"], "") if c["chefe"] else ""
