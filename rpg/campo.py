"""
campo.py
O campo de batalha: lugares ligados por caminhos, com propriedades e objetos.

POR QUE EXISTE
──────────────
O campo eram três faixas numa fila (Frente, Meio, Fundo): mover era sempre "a
próxima", e o cenário que o Mestre descrevia não servia para nada. Aqui ficam:

  • as LIGAÇÕES: quais lugares se tocam. A distância é o menor caminho;
  • o TIPO do lugar: alto, difícil, estreito, escondido, cada um com uma regra;
  • os OBJETOS que se usam: o que protege, o que se derruba, o que queima, a
    beirada de onde alguém cai;
  • os CAMPOS PRONTOS, para quando o Mestre abre a luta sem descrever o lugar;
  • a DISPOSIÇÃO: em que coluna e linha do mapa cada lugar fica.

Tudo é somado ao que já existia: `cs["zonas"]` continua sendo a lista de nomes.
Uma luta sem `cs["ligas"]` (a de antes desta regra, ou a de dois lugares) é a
fila de sempre, em que os vizinhos são os da lista.
"""
from __future__ import annotations

import itertools
import random
import re
from functools import lru_cache

from rpg import memory


def _td():
    from rpg import tools_dnd
    return tools_dnd


def _n(texto) -> str:
    return " ".join(_td()._norm_txt(str(texto or "")).split())


def _cs() -> dict:
    return memory.campaign.get("combat_state") or {}


# ═══ Os lugares ══════════════════════════════════════════════════════════════

TIPOS = {
    "alto":      {"nome": "Lugar alto", "curto": "Alto", "regra": "Vantagem para atirar em quem está embaixo."},
    "dificil":   {"nome": "Terreno difícil", "curto": "Difícil", "regra": "Sair daqui custa um passo a mais."},
    "estreito":  {"nome": "Passagem estreita", "curto": "Estreito", "regra": "Com inimigo aqui, só se volta por onde veio."},
    "escondido": {"nome": "Escondido", "curto": "Oculto", "regra": "Quem começa a luta aqui começa escondido."},
}
_APELIDO_DO_TIPO = [
    ("alto", r"\balt[oa]s?\b|elevad|\btopo\b|em cima"),
    ("dificil", r"dificil|\bagua\b|\blama\b|escombro|entulho|\bneve\b|areia movedica|lento"),
    ("estreito", r"estreit|gargalo|apertad"),
    ("escondido", r"escond|sombr|emboscada|oculto|folhagem"),
]
# O que o nome do lugar já diz. A descrição só vale para o alto e o escuro: "a
# estrada passa perto do rio" não faz da estrada um terreno difícil.
_TIPO_PELO_NOME = [
    ("alto", r"mezanin|sacada|\btorre\b|telhad|muralha|varanda|passarela|plataforma|barranco|colina|rochedo|"
             r"galeria superior|andar de cima|segundo andar|\bcamarote|castelo de popa|penhasco|guarita|andaime|"
             r"escadaria acima|\balto d[aoe]\b|\btopo\b|parapeito|terraco|campanario"),
    ("estreito", r"\bponte\b|\bponta?o\b|corredor|\bfenda\b|\bbeco\b|passagem|prancha|tunel|desfiladeiro|\bviela\b|garganta"),
    ("dificil", r"\brio\b|riacho|corrego|\blago\b|lagoa|pantano|brejo|lamacal|\blama\b|escombros|entulho|atoleiro|"
                r"\bneve\b|charco|\bmar\b|fosso|areia movedica|esgoto"),
    ("escondido", r"\bmata\b|moita|arbusto|matagal|juncal|folhagem|bosque denso|\bsombras?\b|esconderijo|nevoeiro"),
]
_TIPO_PELA_DESCRICAO = [
    ("alto", r"\bno alto\b|do alto|la de cima|\belevad|em cima d"),
    ("dificil", r"agua ate|correnteza|lama ate|coberto de lama|escombros por"),
]


def _tipo_do_texto(texto: str, tabela) -> str:
    t = _n(texto)
    return next((tipo for tipo, padrao in tabela if t and re.search(padrao, t)), "")


def tipo_de(zona: str) -> str:
    """"alto" | "dificil" | "estreito" | "escondido" | "" (lugar comum)."""
    tipo = (_cs().get("tipos") or {}).get(zona, "")
    return tipo if tipo in TIPOS else ""


# ═══ Os caminhos ═════════════════════════════════════════════════════════════

def ligas() -> list[tuple[str, str]]:
    """As ligações do campo; sem elas, a fila de sempre."""
    zonas = _td()._zonas()
    dadas = [(a, b) for a, b in (_cs().get("ligas") or []) if a in zonas and b in zonas and a != b]
    return dadas or list(zip(zonas, zonas[1:]))


def _mapa(zonas: list[str], pares) -> dict[str, list[str]]:
    viz = {z: [] for z in zonas}
    for a, b in pares:
        if b not in viz[a]:
            viz[a].append(b)
        if a not in viz[b]:
            viz[b].append(a)
    return {z: sorted(v, key=zonas.index) for z, v in viz.items()}


def vizinhas(zona: str) -> list[str]:
    """Os lugares ligados a `zona`, na ordem da lista."""
    zonas = _td()._zonas()
    return _mapa(zonas, ligas()).get(zona, [])


def _distancias(zonas: list[str], pares, de: str) -> dict[str, int]:
    viz, dist, fila = _mapa(zonas, pares), {de: 0}, [de]
    while fila:
        z = fila.pop(0)
        for v in viz.get(z, []):
            if v not in dist:
                dist[v] = dist[z] + 1
                fila.append(v)
    return dist


def passos(a: str, b: str) -> int | None:
    """Quantos lugares separam `a` de `b` (0 no mesmo). None se um deles não existe."""
    zonas = _td()._zonas()
    if a not in zonas or b not in zonas:
        return None
    # As ligações são completadas na montagem: sempre há caminho. Se um dado
    # antigo vier partido, longe é longe.
    return _distancias(zonas, ligas(), a).get(b, len(zonas))


def ate(zona: str, limite: int) -> list[str]:
    """Os lugares a no máximo `limite` passos de `zona`, sem ela."""
    zonas = _td()._zonas()
    if zona not in zonas:
        return []
    dist = _distancias(zonas, ligas(), zona)
    return [z for z in zonas if 0 < dist.get(z, 99) <= limite]


def para_longe(zona: str, de: str = "") -> str:
    """
    Para onde vai quem é empurrado de `zona` por quem está em `de`: o vizinho
    mais longe de quem empurra. Do mesmo lugar (ou sem saber de onde), o mais
    longe da entrada do grupo. "" quando não há vizinho.
    """
    zonas = _td()._zonas()
    if zona not in zonas:
        return ""
    ref = de if de in zonas and de != zona else zonas[0]
    dist = _distancias(zonas, ligas(), ref)
    return max(vizinhas(zona), key=lambda z: (dist.get(z, 0), zonas.index(z)), default="")


def _ignora_o_terreno(ch: dict | None) -> bool:
    td = _td()
    return bool(ch) and any(td._tem_habilidade(ch, h) for h in ("passagem pela terra", "passos da terra"))


def anotar_de_onde_veio(nome: str, zona: str) -> None:
    """Quem entra numa passagem estreita só volta por onde veio: guarda de onde foi."""
    antes = _td()._zona_de(nome)
    if antes and antes != zona:
        _cs().setdefault("veio_de", {})[memory.char_key(nome)] = antes


def _saidas(nome: str, zona: str) -> tuple[list[str], str]:
    """(por onde dá para sair daqui, quem fecha o resto)."""
    td, viz = _td(), vizinhas(zona)
    if tipo_de(zona) != "estreito":
        return viz, ""
    fecham = td._inimigos_na_zona(nome, zona)
    if not fecham:
        return viz, ""
    veio = (_cs().get("veio_de") or {}).get(memory.char_key(nome), "")
    if veio in viz:
        return [veio], fecham[0]
    # Começou a luta aqui, ou foi posto aqui: volta para o lado do seu time.
    zonas = td._zonas()
    ch = memory.campaign["characters"].get(memory.char_key(nome)) or {}
    casa = zonas[0] if memory.luta_com_o_grupo(ch) else zonas[-1]
    if casa == zona:
        return viz, ""
    dist = _distancias(zonas, ligas(), casa)
    return [z for z in viz if dist.get(z, 99) < dist.get(zona, 99)], fecham[0]


def rotas(nome: str) -> dict[str, dict]:
    """
    Aonde `nome` chega andando: {lugar: {custo, caminho, motivo, fechado}}. O
    custo é em passos de movimento (sair de terreno difícil custa 2). Sem
    caminho, custo None e o motivo. `fechado` é o vizinho que alguém tranca,
    mesmo que se chegue lá dando a volta.
    """
    td = _td()
    zonas, aqui = td._zonas(), td._zona_de(nome)
    if aqui not in zonas:
        return {}
    ch = memory.campaign["characters"].get(memory.char_key(nome)) or {}
    leve = _ignora_o_terreno(ch)
    melhor, abertos, fechado = {aqui: (0, [])}, [aqui], ""
    while abertos:
        z = min(abertos, key=lambda x: (melhor[x][0], zonas.index(x)))
        abertos.remove(z)
        saidas, quem = _saidas(nome, z)
        if z != aqui and quem:
            fechado = fechado or f"{quem} fecha a passagem em {z}"
            continue                       # por uma passagem fechada não se atravessa
        if quem and len(saidas) < len(vizinhas(z)):
            fechado = f"{quem} fecha a passagem"
        passo = 2 if tipo_de(z) == "dificil" and not leve else 1
        for v in saidas:
            custo = melhor[z][0] + passo
            if v not in melhor or custo < melhor[v][0]:
                melhor[v] = (custo, melhor[z][1] + [v])
                if v not in abertos:
                    abertos.append(v)
    saidas, quem = _saidas(nome, aqui)
    trancados = [z for z in vizinhas(aqui) if z not in saidas]
    return {z: {"custo": melhor[z][0] if z in melhor else None, "caminho": melhor[z][1] if z in melhor else [],
                "fechado": z in trancados,
                "motivo": (f"{quem} fecha a passagem" if z in trancados
                           else "" if z in melhor else fechado or "sem caminho")}
            for z in zonas if z != aqui}


def custo(nome: str, destino: str) -> int | None:
    """Passos de movimento até `destino`; None quando não há caminho aberto."""
    return (rotas(nome).get(destino) or {}).get("custo")


def motivo_fechado(nome: str, destino: str) -> str:
    return (rotas(nome).get(destino) or {}).get("motivo", "")


def ao_lado(nome: str) -> list[str]:
    """Os lugares a que `nome` chega com um movimento só."""
    return [z for z, r in rotas(nome).items() if r["custo"] == 1]


def em_direcao_a(nome: str, destino: str, folego: int) -> str:
    """
    O lugar mais avançado no caminho de `nome` até `destino` gastando no máximo
    `folego` passos. Com o caminho fechado, o mais perto dele a que se chega.
    "" quando não dá para sair do lugar.
    """
    todas = rotas(nome)
    alvo = todas.get(destino) or {}
    alcance = {z: r for z, r in todas.items() if r["custo"] is not None and r["custo"] <= folego}
    if alvo.get("custo") is not None:
        return next((z for z in reversed(alvo["caminho"]) if z in alcance), "")
    zonas, aqui = _td()._zonas(), _td()._zona_de(nome)
    dist = _distancias(zonas, ligas(), destino)
    perto = min(alcance, key=lambda z: (dist.get(z, 99), zonas.index(z)), default="")
    return perto if perto and dist.get(perto, 99) < dist.get(aqui, 99) else ""


def do_alto(atacante: str, alvo: str) -> str:
    """De um lugar alto contra quem está embaixo: o nome do lugar, ou ""."""
    td = _td()
    if not td._zonas_ativas():
        return ""
    de, em = td._zona_de(atacante), td._zona_de(alvo)
    return de if de and em and tipo_de(de) == "alto" and tipo_de(em) != "alto" else ""


# ═══ Os objetos ══════════════════════════════════════════════════════════════
#
#   protege    gasta o movimento: meia cobertura (ou três quartos)
#   derruba    gasta a Ação, uma vez: cai em todos os outros do lugar
#   perigo     gasta a Ação: empurra alguém contra ele (disputa de força)
#   incendeia  gasta a Ação, uma vez: o lugar pega fogo até o fim da luta
#   queda      gasta a Ação: disputa na beirada, e quem perde cai

_OBJ = [
    # (padrão, nome quando é o sistema que põe, tipo, desenho, verbo, o resto)
    (r"parapeito (quebrad|part|solt|rachad)|amurada|beirada|\bborda\b|precipicio|abismo|janela|vidraca|grade solta|"
     r"guarda corpo|\bpoco\b|alcapao|buraco", "Beirada", "queda", "beirada", "Empurrar", {}),
    (r"lustre|candelabro", "Lustre", "derruba", "lustre", "Cortar a corda", {"dado": "2d6", "cd": 12}),
    (r"\bsino\b", "Sino", "derruba", "sino", "Soltar o sino", {"dado": "2d8", "cd": 13}),
    (r"estalactite", "Estalactites", "derruba", "estalactite", "Derrubar", {"dado": "2d8", "cd": 13}),
    (r"(pedra|rocha|telha|lenha|tora|tronco|barri|viga)s? (solt|empilhad|equilibrad|no alto)|pilha de|deslizamento|"
     r"desmoron", "Pedras soltas", "derruba", "monte", "Derrubar", {"dado": "2d8", "cd": 13}),
    (r"estatua|gargula|\bidolo", "Estátua", "derruba", "estatua", "Tombar", {"dado": "2d6", "cd": 12}),
    (r"andaime|carga suspensa|guindaste|\bverga\b|vela solta|\brede\b|galho", "Carga suspensa", "derruba", "carga",
     "Soltar", {"dado": "2d6", "cd": 12}),
    (r"garrafa|bebida|oleo|lampia|lamparina|feno|\bpalha\b|combustivel|tanque|polvora|querosene|cortina|tapecaria",
     "Garrafas", "incendeia", "garrafas", "Atear fogo", {"dado": "1d6", "cd": 12}),
    (r"braseiro", "Braseiro", "perigo", "braseiro", "Empurrar", {"dado": "1d6", "dano": "fire"}),
    (r"fogao|\bforno|lareira|\bforja\b|fornalha|caldeir", "Fogão", "perigo", "fogao", "Empurrar",
     {"dado": "1d8", "dano": "fire"}),
    (r"fogueira|chamas|\btochas?\b", "Fogueira", "perigo", "fogueira", "Empurrar", {"dado": "1d6", "dano": "fire"}),
    (r"painel|eletric|\bcabos?\b|\bfios\b|gerador|\breator", "Painel elétrico", "perigo", "painel", "Empurrar",
     {"dado": "1d8", "dano": "lightning"}),
    (r"espinho|estaca|\blancas\b|cacto|arame", "Espinhos", "perigo", "espinhos", "Empurrar",
     {"dado": "1d6", "dano": "piercing"}),
    (r"\bacido\b|alquimi|frascos", "Frascos de ácido", "perigo", "garrafas", "Empurrar", {"dado": "1d8", "dano": "acid"}),
    (r"mesa virada", "Mesa virada", "protege", "virada", "Abrigar-se", {"nivel": "meia"}),
    (r"\bmesas?\b", "Mesa", "protege", "mesa", "Virar a mesa", {"nivel": "meia"}),
    (r"balcao", "Balcão", "protege", "balcao", "Abrigar-se", {"nivel": "tres_quartos"}),
    (r"coluna|pilar|pilastra", "Coluna", "protege", "coluna", "Abrigar-se", {"nivel": "tres_quartos"}),
    (r"carroca|carruagem|\bcarro\b|veiculo|vagao|\bbarco\b|\bbote\b|\bnave\b", "Carroça", "protege", "carroca",
     "Abrigar-se", {"nivel": "tres_quartos"}),
    (r"barri[ls]", "Barris", "protege", "barril", "Abrigar-se", {"nivel": "meia"}),
    (r"caix|bau\b|fardo|\bsacos?\b|engradado|conteiner|container", "Caixas", "protege", "caixa", "Abrigar-se",
     {"nivel": "meia"}),
    (r"tronco|\btoras?\b", "Tronco caído", "protege", "tronco", "Abrigar-se", {"nivel": "meia"}),
    (r"arvore|carvalho|pinheiro", "Árvore", "protege", "arvore", "Abrigar-se", {"nivel": "meia"}),
    (r"moita|arbusto|\bcerca\b", "Moita", "protege", "moita", "Abrigar-se", {"nivel": "meia"}),
    (r"parapeito|mureta|\bmuro\b|ameia|barricada|parede baixa|trincheira", "Mureta", "protege", "mureta", "Abrigar-se",
     {"nivel": "meia"}),
    (r"\baltar\b|sarcofago|tumulo|lapide|\bfonte\b|estante|armario|banco|console|maquina|escrivaninha|\bcama\b|sofa",
     "Altar", "protege", "altar", "Abrigar-se", {"nivel": "meia"}),
    (r"pedra|rocha|rochedo", "Rochas", "protege", "pedra", "Abrigar-se", {"nivel": "meia"}),
]
MAX_OBJETOS = 6
# O que é desta luta e sai com ela (roll_initiative e um campo novo apagam).
CHAVES = ("ligas", "tipos", "objetos", "cena", "campo_completo", "veio_de")
_CUSTO = {"protege": "movimento", "derruba": "acao", "perigo": "acao", "incendeia": "acao", "queda": "acao"}
_FOGO = "fire"
_TIPO_PT = {"fire": "fogo", "lightning": "elétrico", "piercing": "perfurante", "acid": "ácido"}


def _ficha_do_objeto(nome: str, zona: str, alvo: str = "") -> dict | None:
    """O objeto que o motor sabe usar, a partir do nome; None quando não sabe."""
    t = _n(nome)
    linha = next((l for l in _OBJ if re.search(l[0], t)), None)
    if not linha:
        return None
    _, _, tipo, desenho, verbo, resto = linha
    o = {"nome": nome.strip()[:1].upper() + nome.strip()[1:40], "tipo": tipo, "zona": zona, "alvo": alvo,
         "desenho": desenho, "verbo": verbo, "usado": False, **resto}
    if tipo == "queda" and not alvo:
        o["dado"] = "2d6"
    elif tipo == "queda":
        o["dado"] = "1d6"
    return o


def objetos() -> list[dict]:
    zonas = _td()._zonas()
    return [o for o in _cs().get("objetos") or [] if isinstance(o, dict) and o.get("zona") in zonas]


def _por_id(ident: str) -> dict | None:
    return next((o for o in objetos() if o.get("id") == ident or _n(o.get("nome")) == _n(ident)), None)


def _numerar(lista: list[dict]) -> list[dict]:
    vistos: dict[str, int] = {}
    for o in lista:
        base = _n(o["nome"]).replace(" ", "-") or "objeto"
        vistos[base] = vistos.get(base, 0) + 1
        o["id"] = base if vistos[base] == 1 else f"{base}-{vistos[base]}"
    return lista


def _de_pe(ch: dict | None) -> bool:
    td = _td()
    return bool(ch and (ch.get("status", "vivo") or "").lower() not in td.OUT_OF_COMBAT_STATUSES
                and int((ch.get("sheet") or {}).get("vida_atual", 0) or 0) > 0)


def _gente_em(zona: str, menos: str = "") -> list[dict]:
    td, saida = _td(), []
    for n in _cs().get("initiative_order") or []:
        ch = memory.campaign["characters"].get(memory.char_key(n))
        if ch and _de_pe(ch) and td._zona_de(ch["name"]) == zona and memory.char_key(n) != memory.char_key(menos):
            saida.append(ch)
    return saida


def _onde_cai(o: dict) -> list[str]:
    """Os lugares em que o objeto derrubado pode cair."""
    if o.get("alvo"):
        return [o["alvo"]]
    if tipo_de(o["zona"]) == "alto":
        return [z for z in vizinhas(o["zona"]) if tipo_de(z) != "alto"] or [o["zona"]]
    return [o["zona"]]


def de_onde_se_usa(o: dict) -> list[str]:
    """
    Os lugares de onde dá para usar o objeto. O lustre também se derruba do alto
    ao lado; as garrafas pegam fogo com uma tocha atirada do lugar vizinho.
    """
    aqui = o["zona"]
    if o["tipo"] == "derruba" and tipo_de(aqui) != "alto":
        return [aqui] + [z for z in vizinhas(aqui) if tipo_de(z) == "alto"]
    if o["tipo"] == "incendeia":
        return [aqui] + vizinhas(aqui)
    return [aqui]


def _lista(nomes: list[str], juntar: str = " ou ") -> str:
    return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + juntar + nomes[-1] if nomes else ""


def regra_do_objeto(o: dict) -> str:
    td = _td()
    if o["tipo"] == "protege":
        return f"+{td._COBERTURA[o['nivel']]} na CA contra tiros"
    if o["tipo"] == "derruba":
        onde = _onde_cai(o)
        quem = "todos" if onde == [o["zona"]] else f"quem está em {_lista(onde)}"
        return f"{o['dado']} em {quem}, DES {o['cd']} evita"
    if o["tipo"] == "perigo":
        return f"{o['dado']} de {_TIPO_PT.get(o.get('dano'), 'dano')} em quem for empurrado"
    if o["tipo"] == "incendeia":
        return f"{o['dado']} de fogo em todos lá, até o fim da luta"
    return f"Força contra força: quem perde cai{' (' + o['alvo'] + ')' if o.get('alvo') else ''}, {o['dado']}"


def uso(ch: dict | None, o: dict) -> dict:
    """
    O que `ch` pode fazer com o objeto agora, sem olhar o que já gastou no turno:
    {pode, motivo, alvos, lugares, aliados}. `alvos` são os nomes a escolher
    (perigo, queda); `lugares`, onde pode cair (derruba); `aliados`, quem do lado
    dele seria atingido.
    """
    td = _td()
    r = {"pode": False, "motivo": "", "alvos": [], "lugares": [], "aliados": []}
    if not ch:
        return r
    nome, aqui = ch.get("name", ""), td._zona_de(ch.get("name", ""))
    if o.get("usado"):
        r["motivo"] = "Em chamas" if o["tipo"] == "incendeia" else "Já caiu"
        return r
    onde = de_onde_se_usa(o)
    if aqui not in onde:
        r["motivo"] = f"Só de {_lista(onde)}"
        return r
    if o["tipo"] == "protege":
        if td._COBERTURA.get(td._cobertura_de(ch), 0) >= td._COBERTURA[o["nivel"]] or td._cobertura_de(ch) == "total":
            r["motivo"] = "Já está abrigado"
            return r
    elif o["tipo"] == "derruba":
        r["lugares"] = [z for z in _onde_cai(o) if _gente_em(z, nome)]
        if not r["lugares"]:
            r["motivo"] = f"Ninguém em {_lista(_onde_cai(o))}"
            return r
    elif o["tipo"] == "incendeia":
        if not _gente_em(o["zona"], nome):
            r["motivo"] = f"Ninguém em {o['zona']}"
            return r
        r["lugares"] = [o["zona"]]
    else:
        r["alvos"] = td._inimigos_na_zona(nome, aqui)
        if not r["alvos"]:
            r["motivo"] = "Nenhum inimigo aqui"
            return r
    meu = memory.luta_com_o_grupo(ch)
    r["aliados"] = sorted({c["name"] for z in r["lugares"] for c in _gente_em(z, nome)
                           if memory.luta_com_o_grupo(c) == meu})
    r["pode"] = True
    return r


def _dano(ch: dict, dado: str, tipo: str, fonte: str) -> str:
    """Tira os PV e diz o que houve; quem chega a 0 cai pela regra de sempre."""
    td = _td()
    n, faces, bonus = td._parse_dice(dado)
    total = sum(random.randint(1, faces) for _ in range(n)) + bonus
    res = td._apply_damage(ch, total, tipo, source_name=fonte, arma_magica=True)
    texto = f"{res['dano']} de dano"
    if res["notas"]:
        texto += f" [{'; '.join(res['notas'])}]"
    texto += f" • HP {res['hp_antes']}→{res['hp_depois']}"
    if res["hp_depois"] == 0 and res["hp_antes"] > 0:
        texto += td._mark_at_zero_hp(ch, fonte)
    return texto


def _caido(ch: dict) -> str:
    td = _td()
    if not _de_pe(ch) or td._imune_a_condicao(ch, "Caído"):
        return ""
    conds = ch["sheet"].setdefault("condicoes", [])
    if not any(_n(c.get("nome", "") if isinstance(c, dict) else c) == "caido" for c in conds):
        conds.append({"nome": "Caído", "duracao": None})
    return ", e fica Caído"


def usar(ator: str, ident: str, alvo: str = "") -> str:
    """
    Usa o objeto `ident`. `alvo` é quem se empurra (perigo, queda) ou o lugar em
    que ele cai (derruba com mais de um). "Erro:" quando não dá, sem gastar nada.
    """
    td = _td()
    ch = memory.campaign["characters"].get(memory.char_key(ator))
    o = _por_id(ident)
    if not ch or not o:
        return "Erro: esse objeto não está no campo."
    nome = ch.get("name", ator)
    r = uso(ch, o)
    if not r["pode"]:
        return f"Erro: {o['nome']}: {r['motivo'] or 'não dá para usar agora'}. Nada foi gasto."

    if o["tipo"] == "protege":
        _cs().setdefault("cobertura", {})[memory.char_key(nome)] = o["nivel"]
        if o["verbo"].startswith("Virar"):
            o.update(verbo="Abrigar-se", desenho="virada", nome="Mesa virada")
            abre = f"{nome} vira a mesa e se abriga atrás dela"
        else:
            abre = f"{nome} se abriga ({o['nome']})"
        msg = f"{abre}: +{td._COBERTURA[o['nivel']]} na CA contra quem ataca de longe, até sair daqui."
        td._log_combat_event("cover", nome, "", msg=msg)
        return msg

    if o["tipo"] in ("derruba", "incendeia"):
        lugar = td._zona_canonica(alvo) if alvo else ""
        lugar = lugar if lugar in r["lugares"] else r["lugares"][0]
        fogo = o["tipo"] == "incendeia"
        tipo = _FOGO if fogo else "bludgeoning"
        abre = (f"{nome} ateia fogo: {o['nome']}. {lugar} está em chamas até o fim da luta" if fogo
                else f"{nome} derruba: {o['nome']}. Cai em {lugar}")
        td._log_combat_event("objeto", nome, "", msg=abre, objeto=o["nome"], zona=lugar)
        o["usado"] = True
        linhas, pegos = [], _gente_em(lugar, "" if fogo else nome)
        for c in pegos:
            passou, linha = td._rolar_salvaguarda(c, "destreza", int(o["cd"]))
            texto = f"{o['nome']} em {c['name']}: {linha} — " + ("escapa" if passou else _dano(c, o["dado"], tipo, nome))
            td._log_combat_event("area_dano", nome, c["name"], msg=texto, objeto=o["nome"],
                                 hp=c["sheet"].get("vida_atual"))
            linhas.append(texto)
        if fogo:
            _cs().setdefault("efeitos_de_zona", []).append({
                "tipo": "dano", "nome": "Fogo", "de": "", "zona": lugar, "dado": o["dado"], "tipo_dano": _FOGO,
                "save": "destreza", "cd": int(o["cd"]), "ate_rodada": 9999, "objeto": o["id"],
                "ja_pegou": [memory.char_key(c["name"]) for c in pegos]})
        return abre + ".\n   " + "\n   ".join(linhas)

    # Empurrar alguém contra o objeto, ou da beirada.
    quem = next((n for n in r["alvos"] if memory.char_key(n) == memory.char_key(alvo)), "")
    if not quem:
        if len(r["alvos"]) > 1 or alvo:
            return f"Erro: escolha quem empurrar: {', '.join(r['alvos'])}. Nada foi gasto."
        quem = r["alvos"][0]
    b = memory.campaign["characters"][memory.char_key(quem)]
    from rpg import manobras
    venceu, linha = manobras._disputa(ch, b)
    if o["tipo"] == "perigo":
        if not venceu:
            msg = f"{nome} tenta empurrar {b['name']} ({o['nome']}): {linha} — não sai do lugar."
        else:
            msg = (f"{nome} empurra {b['name']} ({o['nome']}): {linha} — "
                   + _dano(b, o["dado"], o.get("dano") or "bludgeoning", nome))
        td._log_combat_event("area_dano" if venceu else "objeto", nome, b["name"], msg=msg,
                             hp=b["sheet"].get("vida_atual"), objeto=o["nome"])
        return msg
    # Na beirada os dois se arriscam: quem perde a disputa cai.
    cai = b if venceu else ch
    destino = o.get("alvo") or ""
    msg = f"{nome} e {b['name']} disputam ({o['nome']}): {linha} — {cai['name']} cai"
    if destino:
        msg += f" em {destino}"
        td._por_zona(cai["name"], destino)
    msg += ": " + _dano(cai, o["dado"], "bludgeoning", (nome if cai is b else b["name"]))
    if tipo_de(destino) != "dificil":
        msg += _caido(cai)                 # na água não se cai de bruços
    td._log_combat_event("area_dano", nome if cai is b else b["name"], cai["name"], msg=msg,
                         hp=cai["sheet"].get("vida_atual"), objeto=o["nome"])
    if destino:
        soltos = manobras.soltar_quem_agarrou(cai["name"])
        if soltos:
            msg += "\n   " + "; ".join(soltos)
        if _de_pe(cai):
            from rpg import sustentadas
            msg += "".join(f"\n   {l}" for l in sustentadas.ao_mudar_de_zona(cai))
    return msg


def jogada_do_inimigo(npc: dict) -> tuple[str, str] | None:
    """
    (objeto, lugar) que vale a Ação do inimigo: derrubar algo em dois ou mais do
    grupo sem acertar os seus. Bicho não corta corda.
    """
    from rpg import tracos
    if tracos.tipo_de_criatura(npc) in ("fera", "besta", "limo", "planta", "enxame"):
        return None
    meu = memory.luta_com_o_grupo(npc)
    for o in objetos():
        if o["tipo"] not in ("derruba", "incendeia"):
            continue
        r = uso(npc, o)
        for z in r["lugares"] if r["pode"] else []:
            pegos = _gente_em(z, "" if o["tipo"] == "incendeia" else npc.get("name", ""))
            if len(pegos) >= 2 and all(memory.luta_com_o_grupo(c) != meu for c in pegos):
                return o["id"], z
    return None


# ═══ Ler o que o Mestre escreveu ═════════════════════════════════════════════

def _achar_zonas(texto: str, zonas: list[str]) -> tuple[list[str], str]:
    """Os lugares citados, na ordem em que aparecem, e o que sobrou do texto."""
    t, achados = _n(texto), []
    for z in sorted(zonas, key=lambda z: -len(_n(z))):
        for m in re.finditer(r"(?<!\w)" + re.escape(_n(z)) + r"(?!\w)", t):
            achados.append((m.start(), z))
            t = t[:m.start()] + "\x00" * (m.end() - m.start()) + t[m.end():]
    resto = re.sub(r"[\x00\W_]+", " ", t).strip()
    return [z for _, z in sorted(achados)], resto


def ler_ligas(texto: str, zonas: list[str]) -> tuple[list[tuple[str, str]], list[str]]:
    """
    "Entrada-Salão, Salão-Mezanino-Cozinha" ou "Salão: Entrada, Mezanino".
    Devolve (pares, avisos). O lugar que ficou solto é ligado ao vizinho da lista.
    """
    pares, avisos = [], []

    def por(a, b):
        if a != b and (a, b) not in pares and (b, a) not in pares:
            pares.append((a, b))

    for grupo in re.split(r"[;\n]", texto or ""):
        if ":" in grupo:
            centro, resto = grupo.split(":", 1)
            c, _ = _achar_zonas(centro, zonas)
            for z in _achar_zonas(resto, zonas)[0] if c else []:
                por(c[0], z)
            continue
        for trecho in grupo.split(","):
            nomes, resto = _achar_zonas(trecho, zonas)
            for a, b in zip(nomes, nomes[1:]):
                por(a, b)
            if len(nomes) < 2 and trecho.strip():
                avisos.append(f"ligação ignorada: {trecho.strip()}")
    if not pares:
        return [], avisos
    for _ in zonas:
        dist = _distancias(zonas, pares, zonas[0])
        solto = next((z for z in zonas if z not in dist), None)
        if solto is None:
            break
        i = zonas.index(solto)
        par = next((z for z in reversed(zonas[:i]) if z in dist), zonas[0])
        por(par, solto)
        avisos.append(f"{solto} estava sem caminho: ligado a {par}")
    return pares, avisos


def _por_lugar(texto: str, zonas: list[str]) -> list[tuple[str, str]]:
    """"Lugar: coisa; Lugar: coisa" em pares."""
    saida = []
    for grupo in re.split(r"[;\n]", texto or ""):
        if ":" not in grupo:
            continue
        lugar, resto = grupo.split(":", 1)
        achados, _ = _achar_zonas(lugar, zonas)
        if achados and resto.strip():
            saida.append((achados[0], resto.strip()))
    return saida


def ler_tipos(texto: str, zonas: list[str]) -> dict[str, str]:
    saida = {}
    for z, t in _por_lugar(texto, zonas):
        tipo = _tipo_do_texto(t, _APELIDO_DO_TIPO)
        if tipo:
            saida[z] = tipo
    return saida


def ler_objetos(texto: str, zonas: list[str]) -> tuple[list[dict], list[str]]:
    """"Salão: lustre, mesa virada; Ponte: parapeito quebrado > Rio"."""
    lista, avisos = [], []
    for z, coisas in _por_lugar(texto, zonas):
        for coisa in coisas.split(","):
            nome, _, para = coisa.partition(">")
            if not nome.strip():
                continue
            alvo = (_achar_zonas(para, zonas)[0] or [""])[0]
            o = _ficha_do_objeto(nome.strip(), z, alvo if alvo != z else "")
            if not o:
                avisos.append(f"o motor não sabe usar: {nome.strip()} (só cenário)")
            elif len(lista) < MAX_OBJETOS:
                lista.append(o)
    return _numerar(lista), avisos


def ler_posicoes(texto: str, zonas: list[str], gente: list[str]) -> dict[str, str]:
    """"Goblin: Mata; Torre: Arqueiro 1, Arqueiro 2" em {nome: lugar}."""
    saida = {}
    por_nome = {_n(g): g for g in gente}
    for grupo in re.split(r"[;\n]", texto or ""):
        if ":" not in grupo:
            continue
        a, b = grupo.split(":", 1)
        nomes = [por_nome[_n(x)] for x in a.split(",") if _n(x) in por_nome]
        if nomes:
            lugar = (_achar_zonas(b, zonas)[0] or [""])[0]
        else:
            lugar = (_achar_zonas(a, zonas)[0] or [""])[0]
            nomes = [por_nome[_n(x)] for x in b.split(",") if _n(x) in por_nome]
        for n in nomes if lugar else []:
            saida[n] = lugar
    return saida


def aplicar(cs: dict, links: str = "", features: str = "", objects: str = "") -> list[str]:
    """Grava no combate o que o Mestre disse do campo. Devolve os avisos."""
    zonas, avisos = cs.get("zonas") or [], []
    if (links or "").strip():
        pares, a = ler_ligas(links, zonas)
        avisos += a
        if pares:
            cs["ligas"] = [list(p) for p in pares]
    if (features or "").strip():
        cs["tipos"] = ler_tipos(features, zonas)
    if (objects or "").strip():
        cs["objetos"], a = ler_objetos(objects, zonas)
        avisos += a
        _dizer_a_cobertura(cs)
    return avisos


def _dizer_a_cobertura(cs: dict) -> None:
    """Buscar cobertura (a manobra) usa o melhor abrigo do lugar."""
    td = _td()
    for o in cs.get("objetos") or []:
        if o["tipo"] == "protege":
            atual = (cs.get("cobertura_zona") or {}).get(o["zona"], "")
            if atual != "total" and td._COBERTURA[o["nivel"]] > td._COBERTURA.get(atual, 0):
                cs.setdefault("cobertura_zona", {})[o["zona"]] = o["nivel"]


def esconder_quem_comeca(cs: dict) -> list[str]:
    """Quem começa a luta num lugar escondido começa Escondido."""
    td, nomes = _td(), []
    for n in cs.get("initiative_order") or []:
        ch = memory.campaign["characters"].get(memory.char_key(n))
        if not ch or not _de_pe(ch) or tipo_de(td._zona_de(ch["name"])) != "escondido":
            continue
        conds = ch.setdefault("sheet", {}).setdefault("condicoes", [])
        if not any(_n(c.get("nome", "") if isinstance(c, dict) else c) == "escondido" for c in conds):
            conds.append({"nome": "Escondido", "duracao": None})
            nomes.append(ch["name"])
    return nomes


# ═══ O que o Mestre deixou de dizer ══════════════════════════════════════════

# Cena → (o que o lugar diz, os lugares, descrições, ligações, tipos, objetos, onde ficam os atiradores).
# O primeiro lugar é por onde o grupo chega; o último, de onde vêm os inimigos, a dois passos.
PRONTOS = {
    "taverna": (r"tavern|estalag|hosped|pousada|saloon|\bbar\b|cantina|restaurante|cervej|albergue",
        "Entrada, Salão, Mezanino, Cozinha, Balcão",
        "a porta da rua; o meio da briga; de cima se vê o salão inteiro; apertada, com o fogão aceso; entre garrafas",
        "Entrada-Salão, Salão-Mezanino, Salão-Balcão, Balcão-Cozinha, Mezanino-Cozinha", "Mezanino: alto",
        "Salão: lustre, mesa; Mezanino: parapeito; Balcão: garrafas; Cozinha: fogão", "Mezanino"),
    "ponte": (r"\bpontes?\b|\brios?\b|travessia|\bvau\b|margem",
        "Estrada, Mata, Ponte, Rio, Rochedo, Outra margem",
        "terra batida; árvores fechadas; pedra velha sobre a água; a correnteza segura quem entra; "
        "de cima se vê a ponte; onde o caminho continua",
        "Estrada-Mata, Estrada-Ponte, Estrada-Rio, Ponte-Outra margem, Rio-Outra margem, Outra margem-Rochedo",
        "Mata: escondido; Ponte: estreito; Rio: difícil; Rochedo: alto",
        "Estrada: carroça; Ponte: parapeito quebrado > Rio; Rochedo: pedras soltas > Outra margem; "
        "Outra margem: fogueira", "Rochedo"),
    "navio": (r"navio|barco|convés|conves|galeao|\bnau\b|veleiro|embarcac",
        "Proa, Convés, Porão, Castelo de popa, Popa",
        "a ponta do navio; cordas e velas; escuro, cheio de carga; o leme e a vista de tudo; os fundos do navio",
        "Proa-Convés, Convés-Porão, Convés-Castelo de popa, Convés-Popa, Porão-Popa, Castelo de popa-Popa",
        "Castelo de popa: alto", "Proa: amurada quebrada; Convés: verga solta; Porão: lampião a óleo; Popa: barris, caixas",
        "Castelo de popa"),
    "caverna": (r"caverna|gruta|\bminas?\b|covil|subterr|\bfurna|esgoto|\btoca\b",
        "Boca da caverna, Galeria, Fenda, Saliência, Lago, Fundo",
        "a luz acaba aqui; o teto cheio de pontas; um de cada vez; pedra a dois metros do chão; "
        "água gelada e escura; onde o ar para",
        "Boca da caverna-Galeria, Boca da caverna-Fenda, Fenda-Fundo, Galeria-Fundo, Galeria-Saliência, Galeria-Lago, "
        "Lago-Fundo", "Fenda: estreito; Saliência: alto; Lago: difícil",
        "Galeria: estalactites, rochas; Saliência: beirada > Lago; Fundo: fogueira", "Saliência"),
    "masmorra": (r"masmorra|cripta|ruina|tumba|catacumb|cemiterio|calabouco|prisao|\bcela|labirinto|mausoleu|necropole",
        "Entrada, Câmara, Corredor, Passarela, Cripta",
        "degraus gastos; colunas e pó; parede dos dois lados; tábuas velhas lá no alto; onde ninguém devia entrar",
        "Entrada-Câmara, Entrada-Corredor, Corredor-Cripta, Câmara-Cripta, Câmara-Passarela, Passarela-Cripta",
        "Corredor: estreito; Passarela: alto",
        "Câmara: coluna, lustre de ferro; Passarela: grade solta > Câmara; Cripta: estátua, braseiro", "Passarela"),
    "templo": (r"templo|capela|igreja|santuario|catedral|mosteiro|convento|\baltar\b",
        "Portal, Nave, Capela, Galeria, Altar",
        "a porta pesada; fileiras de bancos; velas acesas; os vitrais de perto; onde se reza",
        "Portal-Nave, Portal-Capela, Capela-Altar, Nave-Altar, Nave-Galeria, Galeria-Altar", "Galeria: alto",
        "Nave: bancos, sino; Capela: cortinas; Galeria: parapeito; Altar: altar, braseiro", "Galeria"),
    "castelo": (r"castelo|palacio|fortale|muralha|portao|quartel|\bforte\b|cidadela|\btorre\b",
        "Portão, Pátio, Estábulo, Muralha, Salão",
        "ferro e madeira; pedra aberta ao céu; feno e cavalos; ameias e vento; o coração do lugar",
        "Portão-Pátio, Portão-Estábulo, Estábulo-Salão, Pátio-Salão, Pátio-Muralha, Muralha-Salão", "Muralha: alto",
        "Pátio: carroça; Estábulo: feno; Muralha: pedras soltas > Pátio; Salão: mesa, lareira", "Muralha"),
    "nave": (r"\bnaves?\b|estacao|orbita|hangar|colonia|cargueiro|modulo|laborator|\bbase\b|espacial|complexo",
        "Eclusa, Hangar, Duto, Passarela, Controle",
        "a porta de pressão; carga por todo lado; um de cada vez; grade de metal lá no alto; telas e alavancas",
        "Eclusa-Hangar, Eclusa-Duto, Duto-Controle, Hangar-Controle, Hangar-Passarela, Passarela-Controle",
        "Duto: estreito; Passarela: alto",
        "Hangar: caixas, guindaste; Passarela: grade solta > Hangar; Controle: painel elétrico, console", "Passarela"),
    "casa": (r"\bcasas?\b|mansao|casarao|solar|apartament|escola|hospital|bibliotec|escritorio|orfanato|sotao|quarto",
        "Vestíbulo, Sala, Corredor, Andar de cima, Cozinha",
        "casacos e um espelho; poltronas e cortinas; quadros dos dois lados; a escada range; o fogão ainda quente",
        "Vestíbulo-Sala, Vestíbulo-Corredor, Corredor-Cozinha, Sala-Cozinha, Sala-Andar de cima, Andar de cima-Cozinha",
        "Corredor: estreito; Andar de cima: alto",
        "Sala: sofá, lustre; Andar de cima: parapeito; Cozinha: fogão, mesa", "Andar de cima"),
    "rua": (r"\bvilas?\b|vilarejo|cidade|aldeia|povoado|\bpraca|bairro|\brua\b|beco|avenida|mercad|feira|porto|\bcais\b|"
            r"\bdocas?\b|rancho|fazenda|loja|forja",
        "Rua, Praça, Beco, Telhado, Mercado",
        "o caminho de quem chega; aberta para todos os lados; sombra e lixo; telhas que escorregam; barracas e gente correndo",
        "Rua-Praça, Rua-Beco, Beco-Mercado, Praça-Mercado, Praça-Telhado, Telhado-Mercado", "Beco: estreito; Telhado: alto",
        "Praça: fonte; Beco: caixas; Telhado: telhas soltas > Praça; Mercado: carroça, braseiro", "Telhado"),
    "neve": (r"\bneve\b|gelo|glacial|geleira|tundra|congelad|inverno",
        "Trilha, Clareira, Pinheiros, Neve funda, Penhasco, Passo",
        "neve pisada; aberta ao vento; galhos baixos; até a cintura; pedra e gelo; entre duas encostas",
        "Trilha-Clareira, Trilha-Pinheiros, Pinheiros-Passo, Clareira-Neve funda, Neve funda-Passo, Clareira-Passo, "
        "Clareira-Penhasco", "Pinheiros: escondido; Neve funda: difícil; Penhasco: alto",
        "Clareira: tronco, fogueira; Penhasco: rochas soltas; Passo: pedras", "Penhasco"),
    "pantano": (r"pantan|brejo|charco|mangue|\blodo",
        "Trilha seca, Ilhota, Juncal, Brejo, Raízes, Cabana",
        "o único chão firme; um pedaço de terra; mais alto que um homem; água parada até o joelho; "
        "uma árvore enorme; tábuas podres sobre estacas",
        "Trilha seca-Ilhota, Trilha seca-Juncal, Juncal-Cabana, Ilhota-Brejo, Brejo-Cabana, Ilhota-Raízes, Raízes-Cabana",
        "Juncal: escondido; Brejo: difícil; Raízes: alto",
        "Ilhota: tronco caído; Raízes: galho podre no alto; Cabana: barris, lamparina", "Raízes"),
    "deserto": (r"desert|\bdunas?\b|oasis|canion|canyon|savana",
        "Trilha, Areal, Desfiladeiro, Duna, Ruína",
        "marcas de cascos; sol a pino; parede dos dois lados; areia que cede; pedras de outro tempo",
        "Trilha-Areal, Trilha-Desfiladeiro, Desfiladeiro-Ruína, Areal-Ruína, Areal-Duna, Duna-Ruína",
        "Desfiladeiro: estreito; Duna: alto",
        "Areal: carroça; Desfiladeiro: pedras soltas; Ruína: coluna, espinhos", "Duna"),
    "floresta": (r"florest|bosque|\bmata\b|selva|clareira|jardim|parque|estrada|trilha|caminho|encruzilh|campo|colina|"
                 r"montanha|\bserra\b|\bvale\b|acampamento|ermo",
        "Trilha, Clareira, Mata, Barranco, Riacho, Fundo do bosque",
        "terra batida; aberta, com um tronco no meio; folhagem fechada; de cima se vê tudo; água fria e pedras lisas; "
        "onde a luz não chega",
        "Trilha-Clareira, Trilha-Mata, Mata-Fundo do bosque, Clareira-Riacho, Riacho-Fundo do bosque, "
        "Clareira-Fundo do bosque, Clareira-Barranco", "Mata: escondido; Barranco: alto; Riacho: difícil",
        "Clareira: tronco caído, fogueira; Barranco: pedras soltas; Fundo do bosque: árvore", "Barranco"),
}
_ORDEM = ("ponte", "navio", "nave", "taverna", "templo", "masmorra", "caverna", "castelo", "neve", "pantano", "deserto",
          "casa", "floresta", "rua")
_POR_GENERO = {"scifi": "nave", "faroeste": "rua", "horror": "casa", "misterio": "casa", "romance": "casa"}
# O abrigo que cabe em qualquer lugar da cena, quando o Mestre não disse nenhum.
_ABRIGO = {"taverna": "mesa", "ponte": "rochas", "navio": "barris", "caverna": "rochas", "masmorra": "coluna",
           "templo": "bancos", "castelo": "barris", "nave": "caixas", "casa": "mesa", "rua": "caixas", "neve": "rochas",
           "pantano": "tronco caído", "deserto": "rochas", "floresta": "tronco caído"}


def cena_de(*textos: str) -> str:
    """A cena pronta que o texto sugere (o primeiro que disser alguma coisa); "" se nenhum."""
    for t in textos:
        achada = next((c for c in _ORDEM if _n(t) and re.search(PRONTOS[c][0], _n(t))), "")
        if achada:
            return achada
    return ""


def _cena_do_momento(zonas=(), descs=()) -> str:
    c = memory.campaign
    aqui = c.get("current_location") or ""
    ficha = next((l for k, l in (c.get("locations") or {}).items()
                  if isinstance(l, dict) and _n(l.get("name") or k) == _n(aqui)), {})
    return (cena_de(" ".join(zonas), aqui, " ".join(descs), ficha.get("description", ""))
            or _POR_GENERO.get(c.get("campaign_type") or "", "") or "floresta")


def _atira(ch: dict) -> bool:
    td = _td()
    s = ch.get("sheet") or {}
    ataques = [a for a in s.get("ataques") or [] if isinstance(a, dict) and a.get("nome")]
    if ataques:
        return any(a.get("ranged") or td._weapon_is_ranged(a["nome"]) for a in ataques)
    return td._weapon_is_ranged(((s.get("equipamentos") or {}).get("arma_principal")) or "")


def completar(narracao: str = "") -> bool:
    """
    A luta abriu e a resposta do Mestre acabou. Se ele não descreveu o campo, vale
    o pronto que combina com o lugar; se descreveu só os nomes, o motor lê neles
    (e nas descrições) o que é alto, estreito ou dá para usar. Só antes da
    primeira jogada: no meio da luta, a regra mudaria debaixo do jogador.
    O que a narração cita e o campo não tem entra por último (_da_narracao).
    """
    td, cs = _td(), _cs()
    if not cs.get("is_active") or int(cs.get("round") or 1) > 1 or cs.get("agiram") or cs.get("campo_completo"):
        return False
    pronto = not cs.get("zonas")
    if pronto:
        cena = _cena_do_momento()
        _, zonas, descs, links, tipos, objs, atirador = PRONTOS[cena]
        gente = {n: memory.campaign["characters"].get(memory.char_key(n)) or {} for n in cs.get("initiative_order") or []}
        postos = "; ".join(f"{n}: {atirador}" for n, c in gente.items()
                           if c and not memory.luta_com_o_grupo(c) and _atira(c))
        td.set_battlefield(zonas, descs, links, tipos, objs, postos)
        cs["cena"] = cena
    else:
        zonas, descs = cs["zonas"], cs.get("zona_desc") or {}
        cs["cena"] = _cena_do_momento(zonas, descs.values())
        if len(zonas) >= 4 and not cs.get("ligas"):
            # Quatro lugares em fila eram três turnos só de andar: um atalho no meio.
            cs["ligas"] = [list(p) for p in zip(zonas, zonas[1:])] + [[zonas[1], zonas[3]]]
        if not cs.get("tipos"):
            cs["tipos"] = {z: t for z in zonas if (t := _tipo_do_texto(z, _TIPO_PELO_NOME)
                                                   or _tipo_do_texto(descs.get(z, ""), _TIPO_PELA_DESCRICAO))}
            esconder_quem_comeca(cs)
        if not cs.get("objetos"):
            cs["objetos"] = _objetos_das_descricoes(zonas, descs, cs["cena"])
            _dizer_a_cobertura(cs)
    if (narracao or "").strip():
        _da_narracao(cs, narracao, pronto)
    cs["campo_completo"] = True
    memory.save_campaign()
    return True


def _objetos_das_descricoes(zonas: list[str], descs: dict, cena: str) -> list[dict]:
    lista = []
    for z in zonas:
        t, daqui = _n(descs.get(z, "")), 0
        for padrao, nome, *_ in _OBJ:
            if daqui >= 2 or len(lista) >= MAX_OBJETOS or not t:
                break
            m = re.search(padrao, t)
            if m and not any(o["zona"] == z and o["desenho"] == _ficha_do_objeto(nome, z)["desenho"] for o in lista):
                lista.append(_ficha_do_objeto(nome, z))
                daqui += 1
                t = t[:m.start()] + " " + t[m.end():]
    if not any(o["tipo"] == "protege" for o in lista):
        meio = zonas[len(zonas) // 2]
        lista.append(_ficha_do_objeto(_ABRIGO.get(cena, "caixas"), meio))
    return _numerar(lista)


# ── O que a narração citou ──────────────────────────────────────────────────
# Mais rígido que o _OBJ: ali o texto já é uma lista de objetos; aqui é prosa, e
# "chão de pedra", "ilustre" e "tronco nu" não são cenário. Palavras inteiras.
_CITADO = re.compile(
    r"\b(?:lustres?|sinos?|estalactites?|estatuas?|gargulas?|idolos?|andaimes?|guindastes?|cargas? suspensas?"
    r"|(?:pedras|rochas|telhas|toras|vigas|barris) (?:soltas|soltos|empilhad[ao]s|equilibrad[ao]s)|pilhas? de (?:lenha|toras|pedras)"
    r"|(?:barris|toneis|tanques?|tambores) de (?:oleo|polvora|combustivel|querosene)|garrafas|lampioes|lamparinas|feno|palha"
    r"|cortinas?(?! de (?:neblina|nevoa|fumaca|chuva|fogo|poeira|luz))|tapecarias?|braseiros?|fogao|fogoes|fornos?|lareiras?|fornalhas?|caldeir(?:ao|oes|as?)|fogueiras?"
    r"|(?:painel|paineis) (?:eletricos?|de controle)|gerador(?:es)?|reator(?:es)?|espinhos|estacas|cactos?"
    r"|frascos de acido|mesas?(?: viradas?)?|balcao|balcoes|colunas?|pilar(?:es)?|pilastras?|carrocas?|carruagens?|vagao|vagoes"
    r"|barril|barris|caixas|caixotes?|baus?|fardos|engradados?|conteiner(?:es)?|troncos? (?:caidos?|tombados?|de arvores?)"
    r"|arvores?|moitas?|arbustos?|cercas?(?! de (?!madeira|arame|ferro|pedra|estacas))|muretas?|muros?|barricadas?|altar|altares|sarcofagos?|tumulos?|lapides?|fontes?(?! d[aeo]s? (?!agua|pedra|marmore|praca|bronze))"
    r"|estantes?|armarios?|bancos?|escrivaninhas?|camas?|sofas?|consoles?|rochas|(?<=uma )rocha|rochedos?|precipicio|abismo|pocos?|alcapao"
    r"|(?:parapeitos?|amuradas?|grades?)(?: (?:quebrad|solt|partid|rachad)[ao]s?)?)\b")
# O que tira o objeto da cena: a negação, a comparação, a mão de alguém ou a ruína dele.
_NAO_ESTA = re.compile(r"\b(?:nao|nem|sem|nenhum|nenhuma|jamais|nunca|como|feito|parecem?|lembram?|tal qual|igual a|"
                       r"segur\w+|empunh\w+|brand\w+|carreg\w+|lembranca|sonh\w+|imagin\w+)(?: \w+){0,4} $")
_JA_ERA = re.compile(r"^(?: \w+){0,2} (?:em pedacos|em cinzas|destruid|despedacad|reduzid|consumid|carbonizad)|"
                     r"^ (?:de (?:fumaca|fogo|luz|agua|poeira|soldados?|som|renda|poder|inspiracao|informac)|vertebral)")
_CHEIO_DE = re.compile(r"\b(?:chei[ao]s?|replet[ao]s?|cercad[ao]s?|cobert[ao]s?|rodead[ao]s?|pilhas?|fileiras?|filas?|monte|"
                       r"montes|amontoado|par|dezenas?|duzia|atras|perto|entre|fila|centenas?|conjunto) de $")
# Onde o objeto costuma ficar, quando a frase não diz o lugar.
_COSTUMA = [
    (r"fogao|fogoes|forno|caldeir", r"cozinha"), (r"garrafa|balcao|balcoes", r"balcao|\bbar\b|adega|cozinha"),
    (r"feno|palha|fardos", r"estabulo|celeiro|curral"), (r"altar", r"altar|santuario|capela"),
    (r"arvore|moita|arbusto|tronco|cerca", r"mata|bosque|floresta|clareira|jardim|pinheiros"),
    (r"cama|armario|escrivaninha", r"quarto|andar|dormitorio"), (r"painel|paineis|console|reator", r"controle|ponte de comando"),
    (r"sarcofago|tumulo|lapide", r"cripta|tumba|cemiterio"), (r"barri[ls]|caix|engradad", r"porao|adega|deposito|despensa"),
    (r"parapeito|amurada|grade", r"mezanin|sacada|ponte|muralha|passarela|galeria|proa|varanda"),
    (r"lustre|mesa|coluna|pilar", r"salao|\bsala\b|camara|\bnave\b|taverna"),
]


def _dobrar(texto: str) -> str:
    """Sem acento e em minúsculas, com o MESMO tamanho: a posição vale no original."""
    import unicodedata
    return "".join((unicodedata.normalize("NFD", ch)[0].lower() or ch)[:1] for ch in texto)


def _citados(narracao: str) -> list[tuple[str, str]]:
    """[(objeto como foi escrito, frase dele)], sem falas, negações e comparações."""
    # A fala de um personagem não descreve o lugar: "pago a mesa quando voltar".
    texto = re.sub(r"[\"“”«»][^\"“”«»\n]{0,400}[\"“”«»]", " ", narracao)
    texto = re.sub(r"(?m)^\s*[—–-]\s*[^—–\n]*", " ", texto)
    saida, vistos = [], set()
    for frase in re.split(r"[.!?;:\n]+", re.sub(r"[*_`#]", "", texto)):
        plano = re.sub(r"\s", " ", _dobrar(frase))
        for m in _CITADO.finditer(plano):
            # A negação não passa da vírgula: "não há saída, só mesas viradas".
            antes, depois = re.split(r"[,()]", plano[:m.start()])[-1], plano[m.end():]
            if _NAO_ESTA.search(" " + antes) or _JA_ERA.search(depois):
                continue
            if re.search(r"\bde $", antes) and not _CHEIO_DE.search(antes):
                continue                       # "ponte de pedra", "caixa de madeira de barris"
            if m.group() not in vistos:
                vistos.add(m.group())
                saida.append((frase[m.start():m.end()], frase))
    return saida


def _lugar_do_citado(nome: str, frase: str, zonas: list[str], lista: list[dict]) -> str:
    """O lugar que a frase diz; senão o que combina; senão o mais vazio no meio."""
    quantos = lambda z: sum(o["zona"] == z for o in lista)
    cabem = [z for z in zonas if quantos(z) < 2]
    ditos = [z for z in _achar_zonas(frase, zonas)[0] if z in cabem]
    if ditos:
        return ditos[0]
    for objeto, lugar in _COSTUMA:
        if re.search(objeto, _n(nome)):
            certo = next((z for z in cabem if re.search(lugar, _n(z))), "")
            if certo:
                return certo
            break
    meio = (len(zonas) - 1) / 2
    return min(cabem, key=lambda z: (tipo_de(z) in ("dificil", "estreito", "alto"), quantos(z),
                                     abs(zonas.index(z) - meio)), default="")


def _da_narracao(cs: dict, narracao: str, pronto: bool) -> None:
    """
    Põe no campo o que a narração citou e ele não tem, até MAX_OBJETOS. O que o
    Mestre pôs nunca sai; o do campo pronto cede a vaga para o que foi narrado.
    """
    zonas, lista = cs["zonas"], [dict(o) for o in cs.get("objetos") or []]
    nomes = {p for z in zonas for p in _n(z).split()}
    citados = [(n, f, o) for n, f in _citados(narracao)
               if _n(n) not in nomes and (o := _ficha_do_objeto(n, ""))]
    ditos = {o["desenho"] for _, _, o in citados}
    novos = 0
    for nome, frase, ficha in citados:
        if any(o["desenho"] == ficha["desenho"] for o in lista):
            continue
        if len(lista) >= MAX_OBJETOS:
            sobra = next((o for o in reversed(lista) if pronto and o["desenho"] not in ditos), None)
            if not sobra:
                break
            lista.remove(sobra)
        zona = _lugar_do_citado(nome, frase, zonas, lista)
        if not zona:
            break
        lista.append(_ficha_do_objeto(nome, zona))
        novos += 1
    if novos:
        cs["objetos"] = _numerar(lista)
        cs.pop("cobertura_zona", None) if pronto else None
        _dizer_a_cobertura(cs)


# ═══ A tela ══════════════════════════════════════════════════════════════════

@lru_cache(maxsize=256)
def _dispor(n: int, pares: tuple) -> tuple:
    """
    Em que coluna e em que linha fica cada um dos `n` lugares: ((col, lin, quantos
    na coluna), ...). O primeiro fica na ponta de onde o grupo chega; quem se liga
    fica na mesma coluna ou na do lado, e as ligações se cruzam o mínimo.
    """
    viz = {i: set() for i in range(n)}
    for a, b in pares:
        viz[a].add(b)
        viz[b].add(a)
    melhor = None
    for colunas in range(2, min(n, 5) + 1):
        for resto in itertools.product(range(colunas), repeat=n - 1):
            col = (0,) + resto
            if set(col) != set(range(colunas)) or any(abs(col[a] - col[b]) > 1 for a, b in pares):
                continue
            grupos = [[i for i in range(n) if col[i] == c] for c in range(colunas)]
            if max(map(len, grupos)) > 3:
                continue
            base = (abs(colunas - (3 if n > 3 else n)) * 3 + len(grupos[0]) * 1.5
                    + sum(max(0, len(g) - 2) * 2.5 for g in grupos) - (2 if col[n - 1] == colunas - 1 else 0))
            if melhor and base >= melhor[0]:
                continue
            for ordem in itertools.product(*(itertools.permutations(g) for g in grupos)):
                y = {i: (k + 0.5) / len(g) for g in ordem for k, i in enumerate(g)}
                lin = {i: k for g in ordem for k, i in enumerate(g)}
                nota = base
                for a, b in pares:
                    if col[a] == col[b]:
                        nota += 0.3 + (abs(lin[a] - lin[b]) - 1) * 6
                    else:
                        nota += abs(y[a] - y[b])
                entre = [(a, b) if col[a] < col[b] else (b, a) for a, b in pares if col[a] != col[b]]
                for (a, b), (c, d) in itertools.combinations(entre, 2):
                    if col[a] == col[c] and (y[a] - y[c]) * (y[b] - y[d]) < 0:
                        nota += 5
                if melhor is None or nota < melhor[0] - 1e-9:
                    melhor = (nota, tuple((col[i], lin[i], len(ordem[col[i]])) for i in range(n)), colunas)
    if melhor is None:                     # uma estrela grande demais: a fila de sempre
        return tuple((i, 0, 1) for i in range(n))
    return melhor[1]


# O chão de cada lugar, pelo nome; a cena decide o resto.
_CHAO = [
    ("agua", r"\brio\b|riacho|\blago\b|lagoa|\bmar\b|brejo|pantano|corrego|fosso|charco|esgoto"),
    ("neve", r"\bneve\b|gelo|geleira"),
    ("areia", r"\bduna|areal|praia|desert"),
    ("mata", r"\bmata\b|moita|pinheiros|juncal|bosque|floresta|selva|raizes|arbusto"),
    ("terra", r"estrada|trilha|caminho|\brua\b|beco|estabulo|curral|barranco|acampamento|toca"),
    ("grama", r"clareira|campo|jardim|colina|ilhota|margem|parque|encosta"),
    ("telhado", r"telhado"),
    ("metal", r"eclusa|hangar|duto|controle|modulo|reator|laborator"),
    ("lajota", r"cozinha|banheiro|\bnave\b|\baltar\b|capela|portal|salao real|galeria"),
    ("madeira", r"salao|mezanino|balcao|\bsala\b|quarto|vestibulo|convés|conves|\bproa|popa|porao|cabana|andar|taverna|"
                r"corredor|palco|sacada|varanda|escada"),
    ("pedra", r"\bponte\b|portao|patio|torre|muralha|praca|cripta|camara|caverna|fenda|rochedo|saliencia|penhasco|cela|"
              r"tumulo|ruina|entrada|passo|fundo|mercado|passarela|cais"),
]
_CHAO_DA_CENA = {"taverna": "madeira", "navio": "madeira", "casa": "madeira", "ponte": "grama", "floresta": "grama",
                 "pantano": "grama", "neve": "neve", "deserto": "areia", "nave": "metal", "templo": "lajota"}
# Dentro de uma construção as salas têm parede; fora, o campo é aberto.
_DENTRO = ("taverna", "casa", "navio", "nave", "templo", "masmorra", "caverna")
_FUNDO = {"taverna": "rua", "casa": "rua", "navio": "mar", "nave": "espaco", "templo": "rua", "masmorra": "rocha",
          "caverna": "rocha", "castelo": "calcada", "rua": "calcada", "neve": "neve", "deserto": "areia"}


def _chao_de(zona: str, cena: str) -> str:
    if cena in ("masmorra", "caverna", "nave", "navio"):
        proprio = _tipo_do_texto(zona, _CHAO[:1])
        return proprio or {"nave": "metal", "navio": "madeira"}.get(cena, "pedra")
    if cena in ("neve", "deserto") and tipo_de(zona) == "dificil":
        return _CHAO_DA_CENA[cena]
    return _tipo_do_texto(zona, _CHAO) or _CHAO_DA_CENA.get(cena, "pedra")


def para_a_tela(vez: str = "") -> dict:
    """
    O campo como a tela o desenha. {} sem zonas. As regras já vêm resolvidas: o
    que `vez` pode usar e por que não, aonde chega e quanto custa.
    """
    td, cs = _td(), _cs()
    if not td._zonas_ativas():
        return {}
    zonas = td._zonas()
    pares = ligas()
    cena = cs.get("cena") or cena_de(" ".join(zonas))
    lugar = _dispor(len(zonas), tuple((zonas.index(a), zonas.index(b)) for a, b in pares))
    ch = memory.campaign["characters"].get(memory.char_key(vez)) if vez and cs.get("is_active") else None
    descs = cs.get("zona_desc") or {}
    lista = []
    for o in objetos():
        r = uso(ch, o)
        lista.append({"id": o["id"], "nome": o["nome"], "tipo": o["tipo"], "zona": o["zona"], "para": o.get("alvo", ""),
                      "desenho": o["desenho"], "verbo": o["verbo"], "custo": _CUSTO[o["tipo"]],
                      "usado": bool(o.get("usado")), "regra": regra_do_objeto(o), "usa_de": de_onde_se_usa(o), **r})
    return {
        "cena": cena, "dentro": cena in _DENTRO, "fundo": _FUNDO.get(cena, "grama"),
        "lugares": [{"nome": z, "tipo": tipo_de(z), "selo": TIPOS.get(tipo_de(z), {}).get("nome", ""),
                     "selo_curto": TIPOS.get(tipo_de(z), {}).get("curto", ""),
                     "regra": TIPOS.get(tipo_de(z), {}).get("regra", ""), "desc": descs.get(z, ""),
                     "chao": _chao_de(z, cena), "col": lugar[i][0], "lin": lugar[i][1], "na_coluna": lugar[i][2]}
                    for i, z in enumerate(zonas)],
        "ligas": [list(p) for p in pares],
        "objetos": lista,
        "rotas": rotas(ch["name"]) if ch else {},
        "passos": {a: _distancias(zonas, pares, a) for a in zonas},
    }


def em_texto() -> list[str]:
    """As linhas de describe_battlefield sobre caminhos, tipos e objetos."""
    cs, linhas = _cs(), []
    if cs.get("ligas"):
        linhas.append("  Caminhos: " + ", ".join(f"{a}–{b}" for a, b in ligas()))
    zonas = _td()._zonas()
    com_tipo = [f"{z} ({TIPOS[tipo_de(z)]['nome'].lower()})" for z in zonas if tipo_de(z)]
    if com_tipo:
        linhas.append("  Lugares: " + ", ".join(com_tipo))
    objs = [f"{o['nome']} em {o['zona']}" + (" (já usado)" if o.get("usado") else "") for o in objetos()]
    if objs:
        linhas.append("  Dá para usar: " + "; ".join(objs))
    return linhas
