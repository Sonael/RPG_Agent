"""
elenco.py: quem a IA cria com a campanha, e quem dali é do grupo.

O jogador escreve "crie 3 personagens" no criador de campanha. A IA fazia um com
classe e ficha, e punha os outros dois como aliados, que nascem com o bloco de uma
criatura e fora do grupo. Consertar isso era mexer em cada ficha à mão, e a ideia
de gerar com IA é justamente não precisar.

Pedir melhor (`pedido`) resolve quase sempre; `arrumar` garante o resto:
  • quem viaja com o protagonista é jogador, com classe e raça de jogador;
  • se a ideia diz quantos são e a IA marcou menos, os aliados completam o grupo.
"""
import re
import unicodedata

MAX_HEROIS = 6
_NUM = {"um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6}
_N = r"(?P<n>[1-9]|" + "|".join(_NUM) + r")"
_HEROI = r"(?:personage(?:m|ns)|hero[ií]?(?:na)?s?|aventureir[oa]s?|jogador(?:es|as|a)?|protagonistas?|integrantes?|membros?)"
_COMPANHEIRO = r"(?:companheir[oa]s?|parceir[oa]s?|aliad[oa]s?|companhias?)"
# "3 personagens secundários" e "2 aliados inimigos do rei" não são o grupo.
_NAO_E_GRUPO = r"(?! (?:npcs?|secundari|coadjuvant|inimig|vil(?:ao|a|oes)|que (?:morre|sumi|desaparec)|mort[oa]s|desaparecid))"
_QUANTOS = [
    # (padrão, se o protagonista ainda não está na conta)
    (rf"\b(?:mais|outr[oa]s|eu e|eu com) (?:outr[oa]s )?{_N} (?:\w+ )?(?:{_HEROI}|{_COMPANHEIRO}|amig[oa]s?|pessoas?)\b{_NAO_E_GRUPO}", True),
    (rf"\b(?:com|e|meus|minhas|seus|suas) {_N} (?:amig[oa]s?)\b", True),
    (rf"\b{_N} (?:outr[oa]s )?(?:\w+ )?{_COMPANHEIRO}\b{_NAO_E_GRUPO}", True),
    (rf"\b{_N} (?:\w+ )?{_HEROI}\b{_NAO_E_GRUPO}", False),
    (rf"\b(?:grupo|equipe|time|party) (?:de|com) {_N}(?= pessoas?\b| amig|\s*(?:$|[,.;:!?)]))", False),
]


def _plano(texto) -> str:
    t = unicodedata.normalize("NFD", str(texto or "").lower())
    return re.sub(r"\s+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()


def quantos(ideia: str) -> int:
    """Quantas pessoas o jogador pediu para o grupo, com o protagonista; 0 se não disse."""
    t = _plano(ideia)
    for padrao, falta_o_protagonista in _QUANTOS:
        m = re.search(padrao, t)
        if m:
            n = m.group("n")
            return min(MAX_HEROIS, int(_NUM.get(n) or n) + falta_o_protagonista)
    return 0


def pedido(ideia: str, dnd: bool, romance: bool = False) -> str:
    """O trecho do pedido à IA que diz quantas pessoas criar, e quem é do grupo."""
    n = quantos(ideia)
    if romance:
        return ((f"O jogador pediu {n} personagens: crie EXATAMENTE {n}, com o protagonista entre eles. " if n else "")
                + "Gere TODOS os personagens mencionados na ideia (máximo 6), um por pessoa citada. ")
    return (
        (f"O jogador pediu {n} {'personagens' if n > 1 else 'personagem'}: são EXATAMENTE {n} no grupo dele, com o "
         f"protagonista entre eles. " if n else "")
        + "Quem a ideia chama de personagens, heróis, aventureiros, companheiros, amigos ou 'nós' é do GRUPO: "
          "'tipo' \"jogador\" e 'grupo' true"
        + (", com uma classe de PC que combine com a história da pessoa, de preferência diferente das outras" if dnd else "")
        + ". NUNCA transforme um companheiro em aliado ou NPC. Fora do grupo, crie só quem a ideia citar (o vilão, quem "
          "dá a missão), no máximo 3. "
    )


# ── A classe e a raça ───────────────────────────────────────────────────────

_CLASSE = [
    ("bárbaro", r"barbar|berserk"),
    ("paladino", r"paladin"),
    ("patrulheiro", r"patrulheir|arqueir|cacador|batedor|rastread|\branger|\bscout"),
    ("bardo", r"\bbard|menestrel|trovador"),
    ("clérigo", r"clerig|sacerdot|acolit|acolyt|curandeir|\bpadre\b|\bfreira|cleric|priest"),
    ("druida", r"druid|\bxama"),
    ("monge", r"\bmonge|\bmonja|\bmonk\b"),
    ("ladino", r"\bladin|\bladra\b|\bladrao|assassin|\bespia\b|\bespiao|gatun|trapaceir|\brogue|\bspy\b"),
    ("feiticeiro", r"feiticeir|sorcer"),
    ("bruxo", r"\bbrux[oa]|warlock"),
    ("mago", r"\bmag[oa]\b|arcanist|necromante|ilusionist|wizard|\bmage\b|archmage"),
    ("guerreiro", r"guerreir|soldad|mercenari|cavaleir|espadachi|veteran|gladiador|escudeir|fighter|knight|\bguarda\b|\bguard\b"),
]
CLASSES = tuple(c for c, _ in _CLASSE)
_SEM_PISTA = ("guerreiro", "clérigo", "ladino", "mago", "patrulheiro", "bardo")
_RACA = [
    ("meio-elfo", r"\bmei[oa][- ]elf"), ("meio-orc", r"\bmei[oa][- ]orc|\borc\b|\borquisa"), ("elfo", r"\belf[oa]\b|\bdrow\b"),
    ("halfling", r"halfling|\bhobbit"), ("draconato", r"draconat|dragonborn"), ("gnomo", r"\bgnom[oa]\b"),
    ("tiferino", r"tiferin|tiefling"), ("anão", r"\banao\b|\bdwarf"), ("humano", r"\bhuman[oa]?\b"),
]
RACAS = tuple(r for r, _ in _RACA)
# Quem tem ofício e casa não larga tudo para completar um grupo.
_FICA = re.compile(r"tavern|estalajad|mercador|comerciante|lojist|ferreir|prefeit|burgomestre|\brei\b|\brainha|\bnobre|"
                   r"campones|aldea|\banciao\b|\bancia\b|bibliotecari|commoner|noble|\bnpc\b")


def _primeira(texto: str, tabela) -> str:
    """O valor cuja pista aparece antes no texto: a guerreira que protege a sacerdotisa é guerreira."""
    achados = [(m.start(), v) for v, padrao in tabela if (m := re.search(padrao, texto))]
    return min(achados)[1] if achados else ""


def _pista(c: dict, tabela, *campos) -> str:
    return next((v for campo in campos if (v := _primeira(_plano(c.get(campo)), tabela))), "")


def classe_de(c: dict, usadas=()) -> str:
    """A classe de jogador: a que a IA deu (sem ligar para gênero e acento), ou a que a história diz."""
    return (_pista(c, _CLASSE, "classe", "role", "name", "description", "raca", "traits", "notes")
            or next((x for x in _SEM_PISTA if x not in usadas), "guerreiro"))


def raca_de(c: dict) -> str:
    # "anã" sem acento é "Ana": só vale no campo da raça.
    if _plano(c.get("raca")) == "ana":
        return "anão"
    return _pista(c, _RACA, "raca", "role", "description") or "humano"


# ── O que a IA devolveu ─────────────────────────────────────────────────────

def arrumar(lore: dict, ideia: str, dnd: bool, romance: bool = False) -> str:
    """
    Acerta `lore["characters"]` no lugar: o grupo inteiro é jogador e, com D&D, cada
    um tem classe e raça de jogador. Devolve o aviso para a tela, ou "".
    """
    gente = [c for c in (lore.get("characters") if isinstance(lore, dict) else None) or [] if isinstance(c, dict)]
    n = quantos(ideia)
    if romance or not gente:
        return _faltou(n, len(gente)) if romance else ""
    tipo = lambda c: _plano(c.get("tipo"))
    herois = [c for c in gente if c.get("protagonista") is True or tipo(c) == "jogador"
              or (c.get("grupo") is True and tipo(c) != "inimigo")]
    for c in gente:
        if len(herois) >= n:
            break
        quem = " ".join(_plano(c.get(k)) for k in ("name", "role", "description"))
        if c not in herois and tipo(c) != "inimigo" and not _FICA.search(quem):
            herois.append(c)
    usadas = []
    for c in gente:
        if c not in herois:
            if c.get("grupo") is True:
                c["grupo"] = False                 # o inimigo não viaja com você
            continue
        c["tipo"], c["grupo"] = "jogador", True
        if dnd:
            c["classe"], c["raca"] = classe_de(c, usadas), raca_de(c)
            usadas.append(c["classe"])
    return _faltou(n, len(herois))


def _faltou(pediu: int, veio: int) -> str:
    if veio >= pediu:
        return ""
    return (f"Nota: você pediu {pediu} personagens e a IA criou {veio}. Gere de novo ou adicione "
            f"quem faltou no próximo passo.")
