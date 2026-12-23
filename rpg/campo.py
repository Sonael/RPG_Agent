"""
campo.py
O campo de batalha: lugares ligados por caminhos, com propriedades.

POR QUE EXISTE
──────────────
O campo eram três faixas numa fila (Frente, Meio, Fundo): mover era sempre "a
próxima", e o cenário que o Mestre descrevia não servia para nada. Aqui ficam:

  • as LIGAÇÕES: quais lugares se tocam. A distância é o menor caminho;
  • o TIPO do lugar: alto, difícil, estreito, escondido, cada um com uma regra;
  • os CAMPOS PRONTOS, para quando o Mestre abre a luta sem descrever o lugar;
  • a DISPOSIÇÃO: em que coluna e linha do mapa cada lugar fica.

Tudo é somado ao que já existia: `cs["zonas"]` continua sendo a lista de nomes.
Uma luta sem `cs["ligas"]` (a de antes desta regra, ou a de dois lugares) é a
fila de sempre, em que os vizinhos são os da lista.
"""
from __future__ import annotations

import itertools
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


# O que é desta luta e sai com ela (roll_initiative e um campo novo apagam).
CHAVES = ("ligas", "tipos", "cena", "campo_completo", "veio_de")


def _de_pe(ch: dict | None) -> bool:
    td = _td()
    return bool(ch and (ch.get("status", "vivo") or "").lower() not in td.OUT_OF_COMBAT_STATUSES
                and int((ch.get("sheet") or {}).get("vida_atual", 0) or 0) > 0)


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


def aplicar(cs: dict, links: str = "", features: str = "") -> list[str]:
    """Grava no combate o que o Mestre disse do campo. Devolve os avisos."""
    zonas, avisos = cs.get("zonas") or [], []
    if (links or "").strip():
        pares, a = ler_ligas(links, zonas)
        avisos += a
        if pares:
            cs["ligas"] = [list(p) for p in pares]
    if (features or "").strip():
        cs["tipos"] = ler_tipos(features, zonas)
    return avisos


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

# Cena → (o que o lugar diz, os lugares, descrições, ligações, tipos, onde ficam os atiradores).
# O primeiro lugar é por onde o grupo chega; o último, de onde vêm os inimigos, a dois passos.
PRONTOS = {
    "taverna": (r"tavern|estalag|hosped|pousada|saloon|\bbar\b|cantina|restaurante|cervej|albergue",
        "Entrada, Salão, Mezanino, Cozinha, Balcão",
        "a porta da rua; o meio da briga; de cima se vê o salão inteiro; apertada e quente; de onde o dono vê tudo",
        "Entrada-Salão, Salão-Mezanino, Salão-Balcão, Balcão-Cozinha, Mezanino-Cozinha", "Mezanino: alto", "Mezanino"),
    "ponte": (r"\bpontes?\b|\brios?\b|travessia|\bvau\b|margem",
        "Estrada, Mata, Ponte, Rio, Rochedo, Outra margem",
        "terra batida; árvores fechadas; pedra velha sobre a água; a correnteza segura quem entra; "
        "de cima se vê a ponte; onde o caminho continua",
        "Estrada-Mata, Estrada-Ponte, Estrada-Rio, Ponte-Outra margem, Rio-Outra margem, Outra margem-Rochedo",
        "Mata: escondido; Ponte: estreito; Rio: difícil; Rochedo: alto", "Rochedo"),
    "navio": (r"navio|barco|convés|conves|galeao|\bnau\b|veleiro|embarcac",
        "Proa, Convés, Porão, Castelo de popa, Popa",
        "a ponta do navio; aberto ao vento; escuro e abafado; o leme e a vista de tudo; os fundos do navio",
        "Proa-Convés, Convés-Porão, Convés-Castelo de popa, Convés-Popa, Porão-Popa, Castelo de popa-Popa",
        "Castelo de popa: alto", "Castelo de popa"),
    "caverna": (r"caverna|gruta|\bminas?\b|covil|subterr|\bfurna|esgoto|\btoca\b",
        "Boca da caverna, Galeria, Fenda, Saliência, Lago, Fundo",
        "a luz acaba aqui; o teto cheio de pontas; um de cada vez; pedra a dois metros do chão; "
        "água gelada e escura; onde o ar para",
        "Boca da caverna-Galeria, Boca da caverna-Fenda, Fenda-Fundo, Galeria-Fundo, Galeria-Saliência, Galeria-Lago, "
        "Lago-Fundo", "Fenda: estreito; Saliência: alto; Lago: difícil", "Saliência"),
    "masmorra": (r"masmorra|cripta|ruina|tumba|catacumb|cemiterio|calabouco|prisao|\bcela|labirinto|mausoleu|necropole",
        "Entrada, Câmara, Corredor, Passarela, Cripta",
        "degraus gastos; teto alto e pó; parede dos dois lados; tábuas velhas lá no alto; onde ninguém devia entrar",
        "Entrada-Câmara, Entrada-Corredor, Corredor-Cripta, Câmara-Cripta, Câmara-Passarela, Passarela-Cripta",
        "Corredor: estreito; Passarela: alto", "Passarela"),
    "templo": (r"templo|capela|igreja|santuario|catedral|mosteiro|convento|\baltar\b",
        "Portal, Nave, Capela, Galeria, Altar",
        "a porta pesada; onde os fiéis se juntam; silêncio e incenso; os vitrais de perto; onde se reza",
        "Portal-Nave, Portal-Capela, Capela-Altar, Nave-Altar, Nave-Galeria, Galeria-Altar", "Galeria: alto", "Galeria"),
    "castelo": (r"castelo|palacio|fortale|muralha|portao|quartel|\bforte\b|cidadela|\btorre\b",
        "Portão, Pátio, Estábulo, Muralha, Salão",
        "ferro e madeira; pedra aberta ao céu; cheiro de cavalo; ameias e vento; o coração do lugar",
        "Portão-Pátio, Portão-Estábulo, Estábulo-Salão, Pátio-Salão, Pátio-Muralha, Muralha-Salão", "Muralha: alto", "Muralha"),
    "nave": (r"\bnaves?\b|estacao|orbita|hangar|colonia|cargueiro|modulo|laborator|\bbase\b|espacial|complexo",
        "Eclusa, Hangar, Duto, Passarela, Controle",
        "a porta de pressão; amplo e vazio; um de cada vez; grade de metal lá no alto; telas e alavancas",
        "Eclusa-Hangar, Eclusa-Duto, Duto-Controle, Hangar-Controle, Hangar-Passarela, Passarela-Controle",
        "Duto: estreito; Passarela: alto", "Passarela"),
    "casa": (r"\bcasas?\b|\bcabana\b|choupana|\bchale\b|casebre|celeiro|moinho|mansao|casarao|solar|apartament|escola|hospital|bibliotec|escritorio|orfanato|sotao|quarto",
        "Vestíbulo, Sala, Corredor, Andar de cima, Cozinha",
        "o piso range; o coração da casa; parede dos dois lados; a escada estala; ainda cheira a comida",
        "Vestíbulo-Sala, Vestíbulo-Corredor, Corredor-Cozinha, Sala-Cozinha, Sala-Andar de cima, Andar de cima-Cozinha",
        "Corredor: estreito; Andar de cima: alto", "Andar de cima"),
    "rua": (r"\bvilas?\b|vilarejo|cidade|aldeia|povoado|\bpraca|bairro|\brua\b|beco|avenida|mercad|feira|porto|\bcais\b|"
            r"\bdocas?\b|rancho|fazenda|loja|forja",
        "Rua, Praça, Beco, Telhado, Mercado",
        "o caminho de quem chega; aberta para todos os lados; sombra e lixo; telhas que escorregam; gente correndo",
        "Rua-Praça, Rua-Beco, Beco-Mercado, Praça-Mercado, Praça-Telhado, Telhado-Mercado", "Beco: estreito; Telhado: alto", "Telhado"),
    "neve": (r"\bneve\b|gelo|glacial|geleira|tundra|congelad|inverno",
        "Trilha, Clareira, Pinheiros, Neve funda, Penhasco, Passo",
        "neve pisada; aberta ao vento; galhos baixos; até a cintura; pedra e gelo; entre duas encostas",
        "Trilha-Clareira, Trilha-Pinheiros, Pinheiros-Passo, Clareira-Neve funda, Neve funda-Passo, Clareira-Passo, "
        "Clareira-Penhasco", "Pinheiros: escondido; Neve funda: difícil; Penhasco: alto", "Penhasco"),
    "pantano": (r"pantan|brejo|charco|mangue|\blodo",
        "Trilha seca, Ilhota, Juncal, Brejo, Raízes, Cabana",
        "o único chão firme; um pedaço de terra; mais alto que um homem; água parada até o joelho; "
        "uma árvore enorme; tábuas podres sobre estacas",
        "Trilha seca-Ilhota, Trilha seca-Juncal, Juncal-Cabana, Ilhota-Brejo, Brejo-Cabana, Ilhota-Raízes, Raízes-Cabana",
        "Juncal: escondido; Brejo: difícil; Raízes: alto", "Raízes"),
    "deserto": (r"desert|\bdunas?\b|oasis|canion|canyon|savana",
        "Trilha, Areal, Desfiladeiro, Duna, Ruína",
        "marcas de cascos; sol a pino; parede dos dois lados; areia que cede; pedras de outro tempo",
        "Trilha-Areal, Trilha-Desfiladeiro, Desfiladeiro-Ruína, Areal-Ruína, Areal-Duna, Duna-Ruína",
        "Desfiladeiro: estreito; Duna: alto", "Duna"),
    "floresta": (r"florest|bosque|\bmata\b|selva|clareira|jardim|parque|estrada|trilha|caminho|encruzilh|campo|colina|"
                 r"montanha|\bserra\b|\bvale\b|acampamento|ermo",
        "Trilha, Clareira, Mata, Barranco, Riacho, Fundo do bosque",
        "terra batida; aberta, de capim baixo; folhagem fechada; de cima se vê tudo; água fria e pedras lisas; "
        "onde a luz não chega",
        "Trilha-Clareira, Trilha-Mata, Mata-Fundo do bosque, Clareira-Riacho, Riacho-Fundo do bosque, "
        "Clareira-Fundo do bosque, Clareira-Barranco", "Mata: escondido; Barranco: alto; Riacho: difícil", "Barranco"),
}
_ORDEM = ("ponte", "navio", "nave", "taverna", "templo", "masmorra", "caverna", "castelo", "neve", "pantano", "deserto",
          "casa", "floresta", "rua")
_POR_GENERO = {"scifi": "nave", "faroeste": "rua", "horror": "casa", "misterio": "casa", "romance": "casa"}
def cena_de(*textos: str) -> str:
    """A cena pronta que o texto sugere (o primeiro que disser alguma coisa); "" se nenhum."""
    for t in textos:
        achada = next((c for c in _ORDEM if _n(t) and re.search(PRONTOS[c][0], _n(t))), "")
        if achada:
            return achada
    return ""


def _lugar_de_agora() -> tuple[str, str, str]:
    """(o nome do lugar, o do lugar maior em que ele fica, a descrição)."""
    c = memory.campaign
    aqui = c.get("current_location") or ""
    ficha = next((l for k, l in (c.get("locations") or {}).items()
                  if isinstance(l, dict) and _n(l.get("name") or k) == _n(aqui)), {})
    return aqui, ficha.get("dentro_de") or "", ficha.get("description") or ""


def _cena_do_momento(zonas=(), descs=(), narracao: str = "") -> str:
    aqui, dentro_de, desc = _lugar_de_agora()
    return (cena_de(" ".join(zonas), aqui, " ".join(descs), desc, dentro_de,
                    memory.campaign.get("current_scene") or "", narracao)
            or _POR_GENERO.get(memory.campaign.get("campaign_type") or "", "") or "floresta")


# Cenas ao ar livre, longe de casa: ali uma cozinha e um balcão não existem.
_ERMO = ("floresta", "neve", "pantano", "deserto", "ponte")
_COMODO = re.compile(r"\b(?:cozinha|balcao|salao|mezanino|salas?|quartos?|vestibulo|sotao|despensa|adega|escritorio|"
                     r"andar de cima|hangar|eclusa)\b")


def fora_do_lugar(zonas: list[str]) -> str:
    """
    A cena do lugar de agora, quando os lugares do campo não cabem nela; "" se
    cabem ou se não dá para saber. Numa partida o grupo estava numa clareira e o
    Mestre copiou o exemplo da ferramenta (salão, mezanino, cozinha, balcão): a
    luta no bosque aconteceu dentro de uma taverna. Dois cômodos bastam; um só
    pode ser a cabana no meio da mata.
    """
    aqui, dentro_de, desc = _lugar_de_agora()
    if sum(bool(_COMODO.search(_n(z))) for z in zonas) < 2 or _COMODO.search(_n(aqui)):
        return ""
    cena = cena_de(aqui, dentro_de, desc)
    return cena if cena in _ERMO else ""


def recusa_do_campo(zonas: list[str]) -> str:
    """O que dizer ao Mestre quando o campo não combina com o lugar; "" se combina."""
    cena = fora_do_lugar(zonas)
    if not cena:
        return ""
    return (f"Erro: a luta é em {memory.campaign.get('current_location')}, ao ar livre, e {', '.join(zonas)} são lugares de "
            f"dentro de uma construção. Os nomes das instruções são só exemplo: não copie. Descreva o lugar que você "
            f"narrou (algo como {PRONTOS[cena][1]}) e chame set_battlefield de novo. Se o grupo entrou numa "
            f"construção, registre antes com update_world_state(current_location=...).")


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
    (e nas descrições) o que é alto ou estreito. Só antes da primeira jogada: no
    meio da luta, a regra mudaria debaixo do jogador. A narração só ajuda a
    escolher o campo pronto, quando o nome do lugar não diz nada.
    """
    td, cs = _td(), _cs()
    if not cs.get("is_active") or int(cs.get("round") or 1) > 1 or cs.get("agiram") or cs.get("campo_completo"):
        return False
    # O campo que ficou de outro lugar (o Mestre só registrou a mudança depois)
    # também dá a vez ao pronto.
    if not cs.get("zonas") or fora_do_lugar(cs["zonas"]):
        cena = _cena_do_momento(narracao=narracao)
        _, zonas, descs, links, tipos, atirador = PRONTOS[cena]
        gente = {n: memory.campaign["characters"].get(memory.char_key(n)) or {} for n in cs.get("initiative_order") or []}
        postos = "; ".join(f"{n}: {atirador}" for n, c in gente.items()
                           if c and not memory.luta_com_o_grupo(c) and _atira(c))
        td.set_battlefield(zonas, descs, links, tipos, postos)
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
    cs["campo_completo"] = True
    memory.save_campaign()
    return True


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
    O campo como a tela o desenha. {} sem zonas. As regras já vêm resolvidas:
    aonde `vez` chega e quanto custa.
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
    return {
        "cena": cena, "dentro": cena in _DENTRO, "fundo": _FUNDO.get(cena, "grama"),
        "lugares": [{"nome": z, "tipo": tipo_de(z), "selo": TIPOS.get(tipo_de(z), {}).get("nome", ""),
                     "selo_curto": TIPOS.get(tipo_de(z), {}).get("curto", ""),
                     "regra": TIPOS.get(tipo_de(z), {}).get("regra", ""), "desc": descs.get(z, ""),
                     "chao": _chao_de(z, cena), "col": lugar[i][0], "lin": lugar[i][1], "na_coluna": lugar[i][2]}
                    for i, z in enumerate(zonas)],
        "ligas": [list(p) for p in pares],
        "rotas": rotas(ch["name"]) if ch else {},
        "passos": {a: _distancias(zonas, pares, a) for a in zonas},
    }


def em_texto() -> list[str]:
    """As linhas de describe_battlefield sobre caminhos e tipos de lugar."""
    cs, linhas = _cs(), []
    if cs.get("ligas"):
        linhas.append("  Caminhos: " + ", ".join(f"{a}–{b}" for a, b in ligas()))
    zonas = _td()._zonas()
    com_tipo = [f"{z} ({TIPOS[tipo_de(z)]['nome'].lower()})" for z in zonas if tipo_de(z)]
    if com_tipo:
        linhas.append("  Lugares: " + ", ".join(com_tipo))
    return linhas
