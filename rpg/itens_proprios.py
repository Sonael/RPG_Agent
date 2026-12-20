"""
itens_proprios.py
A arma e o consumível que a história inventou, lidos do que está ESCRITO neles.

POR QUE EXISTE
──────────────
O compêndio (rpg/itens.py) só conhece o SRD. A "Lâmina do Crepúsculo" que o
ferreiro forjou no capítulo 3 causava 1d6 sem tipo, como uma clava, e a "Bomba
de Estilhaços" ficava travada na tela com "o motor não conhece o efeito". O
mestre já escreve a descrição no add_item, na loja e no saque: escrever passa a
bastar, como já era com o veneno na lâmina (efeito_extra_da_arma). Nenhuma
ferramenta nova, porque ferramenta a mais é ferramenta esquecida.

A ARMA, do que manda mais para o que manda menos
────────────────────────────────────────────────
  1. nome EXATO do SRD: o SRD decide, e a descrição não mexe;
  2. o dado na descrição: "1d10 cortante, versátil (1d12)";
  3. a arma que a descrição aponta: "conta como uma espada longa";
  4. a família do nome: lâmina e katana são espada longa, estilete é adaga.
     É um palpite (`estimada`), e perde para o dado que o mestre passar.
Sem nada disso não é arma conhecida, e o golpe segue em 1d6.

O CONSUMÍVEL
────────────
Poção que cura ("recupera 2d4+2 PV"), que dá resistência, e o que se arremessa
ou se lê: dano com tipo, condição, CD e metade no sucesso.

OS TETOS existem porque texto livre é a porta da "espada de 5d10": arma vai até
2d6 ou 1d12 (as maiores do SRD), e consumível até 4d8.
"""

from __future__ import annotations

import re
import sys
import unicodedata

from rpg import itens


def _t(texto: str) -> str:
    """Minúsculo e sem acento, com a pontuação no lugar (a descrição depende dela)."""
    cru = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in cru if not unicodedata.combining(c)).lower()


# ---------------------------------------------------------------------------
# O item na campanha
# ---------------------------------------------------------------------------

def _linhas_de_item():
    """Todo item escrito na campanha aberta: mochilas, saque no chão e lojas."""
    # O compêndio também é usado fora do jogo (scripts): sem a memória carregada,
    # não há campanha. `memory.campaign` é um intermediário por usuário, não um dict.
    memory = sys.modules.get("rpg.memory")
    campanha = getattr(memory, "campaign", None)
    if campanha is None:
        return
    for ch in (campanha.get("characters") or {}).values():
        if isinstance(ch, dict):
            yield from (ch.get("inventario") or [])
    yield from ((campanha.get("saque") or {}).get("itens") or [])
    for loja in (campanha.get("lojas") or {}).values():
        if isinstance(loja, dict):
            yield from (loja.get("estoque") or [])


def descricao_na_campanha(nome: str) -> str:
    """A descrição do item com este nome, de quem quer que o tenha; '' se não há."""
    alvo = _t(nome).strip()
    if not alvo:
        return ""
    for it in _linhas_de_item():
        if isinstance(it, dict) and it.get("descricao") and _t(it.get("nome", "")).strip() == alvo:
            return str(it["descricao"])
    return ""


# ---------------------------------------------------------------------------
# A arma
# ---------------------------------------------------------------------------

# Família do nome → a arma do SRD que ela lembra. Só o que o compêndio não
# conhece: "punhal", "montante" e "florete" já são apelidos lá.
_FAMILIAS = {
    "lamina": "Espada Longa", "espada": "Espada Longa", "katana": "Espada Longa",
    "espadao": "Espada Grande", "gladio": "Espada Curta", "wakizashi": "Espada Curta",
    "sabre": "Cimitarra", "alfanje": "Cimitarra", "falcione": "Cimitarra",
    "estilete": "Adaga", "kunai": "Adaga", "kris": "Adaga", "navalha": "Adaga",
    "cutelo": "Machadinha", "martelo": "Martelo de Guerra", "marreta": "Malho",
    "arpao": "Lança", "picareta": "Picareta de Guerra", "shuriken": "Dardo",
}
# Arma de fogo não é do SRD, mas aparece em horror e mistério. Sem munição
# cobrada: ninguém registra cartucho na ficha.
_DE_FOGO = {
    **dict.fromkeys(("pistola", "revolver", "garrucha"), ("1d10", [], [9, 27])),
    **dict.fromkeys(("mosquete", "arcabuz", "rifle", "carabina", "espingarda", "escopeta"),
                    ("1d12", ["duas_maos"], [12, 36])),
}
_ADJETIVOS_ANTES = {"a", "o", "velha", "velho", "antiga", "antigo", "grande", "pequena", "pequeno",
                    "nova", "novo", "boa", "bom", "grandiosa", "lendaria", "sagrada", "maldita"}
# Começa assim, não é arma, mesmo que a descrição fale de dano.
_NAO_E_ARMA = {
    "pocao", "elixir", "pergaminho", "frasco", "ampola", "oleo", "veneno", "bomba", "granada",
    "explosivo", "flecha", "virote", "bala", "municao", "cartucho", "armadilha", "anel", "amuleto",
    "colar", "armadura", "escudo", "cota", "gibao", "elmo", "manto", "capa", "bota", "luva", "cinto",
    "livro", "tomo", "grimorio", "mapa", "carta", "bainha", "cabo", "fragmento", "molde", "estojo",
    "varinha", "orbe", "runa", "gema", "pedra", "kit", "receita", "retrato", "chave",
}

_TIPOS = {"cort": "slashing", "perf": "piercing", "conc": "bludgeoning",
          "cont": "bludgeoning", "esma": "bludgeoning", "impa": "bludgeoning"}
_DADO = r"(?<![\d+])(?P<n>\d{0,2})\s*d\s*(?P<f>\d{1,3})\b(?:\s*\+\s*\d+)?"
_ELEMENTO = (r"(?:fogo|gelo|frio|gelido|acido|veneno|eletric|relampago|radiante|necrotic|psiquic|"
             r"trovejante|trovao|forca|sagrad)")
_RE_DADO_FISICO = re.compile(
    _DADO + r"\s*\(?\s*(?:pontos?\s+)?(?:de\s+)?(?:dano\s+)?(?:de\s+)?"
    r"(?P<tipo>cortante|corte|perfurante|perfuracao|concussao|concussivo|contundente|esmagamento|impacto)")
# "Dano: 1d10", "causa 1d8", "1d8 de dano" — sem tipo, e sem ser de um elemento.
_RE_DADO_SEM_TIPO = re.compile(
    r"(?:\bdano\s*(?:base\s*)?:?\s*(?:de\s+)?|\bcausa\s+)" + _DADO
    + r"(?!\s*\(?\s*(?:de\s+)?(?:dano\s+)?(?:de\s+)?" + _ELEMENTO + ")"
    + "|" + _DADO.replace("<n>", "<n2>").replace("<f>", "<f2>")
    + r"\s+de\s+dano\b(?!\s+(?:de\s+)?" + _ELEMENTO + ")")
_RE_CONTA_COMO = re.compile(
    r"\b(?:conta como|serve como|vale como|funciona como|equivale a|usa(?:da|do)? como|igual a|trate como)\s+"
    r"(?:um |uma )?(?P<arma>[^.;,()]+)")
# "versátil (1d10)", "versátil", "1d10 com as duas mãos".
_RE_VERSATIL = re.compile(r"\bversatil\b(?:\s*\(?\s*(\d?d\d+))?"
                          r"|\b(\d?d\d+)\s*(?:se usad[ao]\s*)?(?:com|nas|a|em)\s+(?:as\s+)?duas maos")
_EXTRA_ANTES = re.compile(r"(?:\+|\bmais|\bextra|\badicional(?:is)?)\s*(?:de\s+)?$")
_EXTRA_DEPOIS = re.compile(r"^\W{0,2}(?:de dano )?(?:extra|adiciona|a mais|contra )")
_SO_UMA_PROPRIEDADE = r"(?:^|[,;(:]|\barma|\be)\s*{0}s?\s*(?:$|[,;.)]|\be\b|\bque\b)"
_MAIOR = {4: 6, 6: 8, 8: 10, 10: 12}
_RE_EXPLODE = re.compile(r"\b(?:explod|explos|detona|estour)|\bcada criatura\b|\btodos (?:em|na|no)\b")
_RE_MAGICA = re.compile(r"(?<!nao e )(?<!nao )(?<!sem )\b(?:arma magica|magica|encantada|encantado)\b"
                        r"|\+\s*[123]\s*(?:em|de|no|nos|para)?\s*(?:ataque|dano|acerto)")


def _limitar_dado(n: int, faces: int) -> tuple[str, bool]:
    """O dado dentro do que uma arma do SRD causa: até 1d12 ou 2d6."""
    if (n == 1 and faces in (4, 6, 8, 10, 12)) or (n == 2 and faces in (4, 6)):
        return f"{n}d{faces}", False
    return ("2d6" if n * (faces + 1) / 2 > 6.5 else "1d6"), True


def _dado_da_descricao(texto: str) -> tuple[str, str, bool, str] | None:
    """(dado, tipo, limitado, trecho) do golpe comum descrito; o dado extra não conta."""
    for rx in (_RE_DADO_FISICO, _RE_DADO_SEM_TIPO):
        for m in rx.finditer(texto):
            if _EXTRA_ANTES.search(texto[:m.start()]) or _EXTRA_DEPOIS.match(texto[m.end():]):
                continue
            g = m.groupdict()
            n, faces = (g["n"], g["f"]) if g.get("f") else (g.get("n2"), g.get("f2"))
            dado, limitado = _limitar_dado(int(n or 1), int(faces))
            tipo = _TIPOS.get((g.get("tipo") or "")[:4], "")
            return dado, tipo, limitado, m.group(0)
    return None


def _dado_versatil(texto: str, dado: str) -> str:
    """O dado nas duas mãos, se o texto diz que a arma é versátil: o escrito, ou o degrau acima."""
    m = _RE_VERSATIL.search(texto)
    if not m:
        return ""
    escrito = m.group(1) or m.group(2)
    if escrito:
        n, _d, faces = escrito.partition("d")
        return _limitar_dado(int(n or 1), int(faces))[0]
    n, _d, faces = dado.partition("d")
    return f"1d{_MAIOR[int(faces)]}" if n == "1" and int(faces) in _MAIOR else ""


def _familia(nome: str) -> dict | None:
    """A arma que o nome lembra, pela palavra que o abre ("Velha Katana", "Lâmina do X")."""
    palavras = [itens._singular(p) for p in re.findall(r"[a-z]+", _t(nome))]
    while len(palavras) > 1 and palavras[0] in _ADJETIVOS_ANTES:
        palavras.pop(0)
    if not palavras:
        return None
    if palavras[0] in _FAMILIAS:
        return itens.arma_do_srd(_FAMILIAS[palavras[0]])
    if palavras[0] in _DE_FOGO:
        dado, props, alcance = _DE_FOGO[palavras[0]]
        return {"nome": palavras[0].capitalize(), "dado": dado, "tipo_dano": "piercing", "grupo": "marcial",
                "distancia": True, "propriedades": list(props), "alcance_m": list(alcance)}
    return None


def _nao_e_arma(nome: str) -> bool:
    palavras = [itens._singular(p) for p in re.findall(r"[a-z]+", _t(nome))]
    return not palavras or palavras[0] in _NAO_E_ARMA


def ler_arma(nome: str, descricao: str = "") -> dict | None:
    """
    A arma própria da campanha, no formato de itens.arma, mais:
      propria    True (não é do SRD);
      estimada   True quando só o nome disse o que ela é;
      parecida   a arma do SRD de que veio o resto ("" se nenhuma);
      limitada   True quando o dado escrito passava do teto.
    None quando nada indica uma arma.
    """
    base_nome, bonus = itens.separar_bonus(nome or "")
    if _nao_e_arma(base_nome):
        return None
    texto = _t(descricao)
    escrito = _dado_da_descricao(texto)
    apontada = None
    m = _RE_CONTA_COMO.search(texto)
    if m:
        apontada = itens.arma_do_srd(m.group("arma").strip())
    modelo = apontada or _familia(base_nome)
    if not modelo and not escrito:
        return None
    if escrito and not modelo and _RE_EXPLODE.search(texto):
        return None                        # explode: é consumível, não golpe

    props = list((modelo or {}).get("propriedades") or [])
    dado = (modelo or {}).get("dado") or "1d6"
    versatil = (modelo or {}).get("versatil") or ""
    if escrito and escrito[0] != dado:
        dado, versatil = escrito[0], ""
        props = [p for p in props if p != "versatil"]
    nas_duas = _dado_versatil(texto, dado)
    if nas_duas:
        versatil = nas_duas
        props = [p for p in props if p not in ("versatil", "duas_maos")] + ["versatil"]
    elif re.search(r"\b(?:duas maos|a duas maos)\b", texto) and "duas_maos" not in props:
        props = [p for p in props if p not in ("versatil", "leve")] + ["duas_maos"]
        versatil = ""
    if re.search(r"\b(?:acuidade|finesse)\b", texto) and "acuidade" not in props:
        props.append("acuidade")
    for p in ("leve", "pesada", "arremesso", "alcance"):
        if p not in props and re.search(_SO_UMA_PROPRIEDADE.format(p), texto):
            props.append(p)

    distancia = bool((modelo or {}).get("distancia")) or bool(
        re.search(r"\b(?:arma|ataque)s? (?:de|a) distancia\b|\bdispara\b", texto))
    saida = {
        "dado": dado, "tipo_dano": (escrito[1] if escrito else "") or (modelo or {}).get("tipo_dano", ""),
        "grupo": (modelo or {}).get("grupo", "marcial"), "distancia": distancia,
        "propriedades": props,
        # Quem a descrição diz que ela é conta na proficiência; palpite, não.
        "chave": (apontada or {}).get("chave", "propria"), "nome": nome.strip(), "nome_srd": "",
        "preco_pc": 0, "peso_kg": 0, "bonus": bonus, "item_magico": "",
        "magica": bool(bonus or _RE_MAGICA.search(texto)),
        "propria": True, "estimada": not (escrito or apontada),
        "parecida": (modelo or {}).get("nome", ""), "limitada": bool(escrito and escrito[2]),
    }
    if versatil and "versatil" in props:
        saida["versatil"] = versatil
    if (modelo or {}).get("alcance_m"):
        saida["alcance_m"] = list(modelo["alcance_m"])
    if distancia and (modelo or {}).get("municao"):
        saida["municao"] = modelo["municao"]
    return saida


def arma(nome: str, do_srd: dict | None) -> dict | None:
    """
    O que itens.arma responde, com a campanha aberta na conta. `do_srd` é a
    resposta do compêndio (None quando ele não conhece a arma).
    """
    if not nome or itens._exato(itens.separar_bonus(nome)[0]):
        return do_srd                      # nome exato: o SRD decide, arma ou não
    descricao = descricao_na_campanha(nome)
    if not do_srd:
        return ler_arma(nome, descricao)
    # "Espada Longa de Vhar": espada longa, a menos que a descrição diga o dado.
    escrito = _dado_da_descricao(_t(descricao)) if descricao and not do_srd.get("item_magico") else None
    if not escrito or escrito[0] == do_srd.get("dado"):
        return do_srd
    saida = {**do_srd, "dado": escrito[0], "tipo_dano": escrito[1] or do_srd.get("tipo_dano", ""),
             "limitada": escrito[2]}
    nas_duas = _dado_versatil(_t(descricao), saida["dado"])
    if not nas_duas and "versatil" in saida["propriedades"]:
        nas_duas = _dado_versatil("versatil", saida["dado"]) or saida["dado"]
    if nas_duas:
        saida["versatil"] = nas_duas
        saida["propriedades"] = [p for p in saida["propriedades"] if p != "versatil"] + ["versatil"]
    return saida


def sem_o_golpe(descricao: str) -> str:
    """
    A descrição sem o que faz dela uma arma comum (dado, tipo, propriedades),
    para ver se sobra regra inventada: "1d8 cortante, versátil" não é efeito a
    balancear; "1d8 cortante, +3 no ataque" é.
    """
    texto = _t(descricao)
    escrito = _dado_da_descricao(texto)
    if escrito:
        texto = texto.replace(escrito[3], " ", 1)
    texto = _RE_VERSATIL.sub(" ", texto)
    return re.sub(r"\bdano\s*:?\s*(?=$|[,;.)])", " ", texto)


# ---------------------------------------------------------------------------
# O consumível
# ---------------------------------------------------------------------------

_MAX_DADOS, _MAX_FACES = 4, 8
_RE_DADO_ELEMENTAL = re.compile(
    _DADO + r"\s*\(?\s*(?:pontos?\s+)?(?:de\s+)?(?:dano\s+)?(?:de\s+)?(?P<tipo>[a-z]+)")
_RE_CURA = re.compile(r"\b(?:cura|curar|recupera|restaura|devolve|regenera)\w*\s+(?:ate\s+)?"
                      r"(\d{1,2})\s*d\s*(\d{1,2})(?:\s*\+\s*(\d{1,2}))?")
_RE_CURA_FIXA = re.compile(r"\b(?:cura|recupera|restaura|devolve)\w*\s+(\d{1,2})\s*(?:pv|pontos? de vida|de vida)")
_RE_RESISTENCIA = re.compile(r"\bresistencia\s+(?:a|ao|contra)\s+(?:dano\s+(?:de\s+)?)?(?P<tipo>[a-z]+)")
_RE_LANCA = re.compile(r"\b(?:arremess|explod|explos|detona|estour|estilhac|atir[ae]|jog(?:a|ue)|quebr)")
_ATRIBUTOS = (("forca", r"\bfor(?:ca)?\b"), ("destreza", r"\bdes(?:treza)?\b"),
              ("constituicao", r"\bcon(?:stituicao)?\b"), ("inteligencia", r"\bint(?:eligencia)?\b"),
              ("sabedoria", r"\bsab(?:edoria)?\b"), ("carisma", r"\bcar(?:isma)?\b"))
_PALAVRAS_QUE_SE_LANCAM = ("bomba", "granada", "explosivo", "frasco", "ampola", "acido", "fogo")
# O que se bebe, come ou passa: pelo nome, ou porque a descrição diz.
_SE_CONSOME = {"pocao", "elixir", "tonico", "frasco", "ampola", "remedio", "unguento", "pomada", "balsamo",
               "cha", "erva", "fruto", "fruta", "baga", "raiz", "po", "xarope", "vinho", "caldo", "pao",
               "bolo", "comprimido", "seringa", "bandagem", "curativo", "oleo", "kit", "hidromel", "seiva"}
_RE_CONSOME = re.compile(r"\b(?:beb[aeio]\w*|ingeri\w*|consum\w*|com(?:a|er|ido|ida)\b|masti\w+|inal\w+|"
                         r"uso unico|usa(?:r|do)? uma vez|se desfaz)")
# Continua na mão depois de usado: quem gasta isto é a história, não a mochila.
_PERMANENTE = {"varinha", "cajado", "bastao", "cetro", "anel", "amuleto", "colar", "medalhao", "broche",
               "manto", "capa", "bota", "luva", "manopla", "elmo", "coroa", "tiara", "cinto", "livro", "tomo",
               "grimorio", "orbe", "armadura", "escudo", "cota", "peitoral", "instrumento", "flauta", "harpa",
               "estatua", "altar", "ferramenta", "corda", "tocha", "mochila", "bolsa"}
_RE_RECARREGA = re.compile(r"\bpor (?:dia|descanso)\b|\brecarga|\brecarrega|\bcargas?\b|\bsempre que\b|"
                           r"\benquanto (?:vestid|usad|equipad)")
_CONDICAO_QUE_FICA = {"Queimando", "Caído"}      # acaba por outra regra, não por tempo


def _tipo_de_dano(palavra: str) -> str:
    from rpg import tools_dnd as td
    return _TIPOS.get(palavra[:4], "") or td._norm_damage_type(palavra) or ""


def _atributo_da_salvaguarda(texto: str) -> str:
    """O atributo escrito perto da CD ("CD 13 CON", "teste de Destreza CD 12"); DES se calado."""
    m = re.search(r"\bcd\s*:?\s*\d{1,2}", texto)
    if not m:
        return "destreza"
    perto = texto[max(0, m.start() - 34):m.end() + 34]
    achados = [(abs(x.start() - (m.start() - max(0, m.start() - 34))), nome)
               for nome, rx in _ATRIBUTOS for x in re.finditer(rx, perto)]
    return min(achados)[1] if achados else "destreza"


def _turnos(texto: str) -> int:
    """Quantos turnos a condição dura: o que está escrito, até 10 (um minuto); 1 se calado."""
    m = re.search(r"\b(\d{1,2})\s*(?:turno|rodada)", texto)
    if m:
        return max(1, min(int(m.group(1)), 10))
    return 10 if re.search(r"\b(?:um|1)\s*min", texto) else 1


def ler_consumivel(nome: str, descricao: str) -> dict | None:
    """
    A ficha de combate de um consumível próprio, no formato de
    tools_dnd._efeito_de_item, ou None quando a descrição não diz o que ele faz.
    """
    from rpg import tools_dnd as td
    texto, n = _t(descricao), _t(nome)
    if not texto.strip():
        return None
    palavras = [itens._singular(p) for p in re.findall(r"[a-z]+", n)]
    if not palavras or palavras[0] in _PERMANENTE or _RE_RECARREGA.search(texto) or itens.arma(nome):
        return None
    le_se = palavras[0] in ("pergaminho", "scroll")
    consome = bool(palavras[0] in _SE_CONSOME or _RE_CONSOME.search(texto))

    m = _RE_CURA.search(texto) if consome else None
    if m:
        dados, faces, mais = int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)
        dados, faces, mais = max(1, min(dados, 10)), max(1, min(faces, 8)), min(mais, 20)
        return {"efeito": "cura", "slot": "bonus", "dado": (dados, faces, mais), "proprio": True,
                "rotulo": f"{dados}d{faces}" + (f"+{mais}" if mais else "") + " PV"}
    m = _RE_CURA_FIXA.search(texto) if consome else None
    if m:
        pv = min(int(m.group(1)), 45)
        return {"efeito": "cura", "slot": "bonus", "dado": (0, 1, pv), "proprio": True, "rotulo": f"{pv} PV"}
    m = _RE_RESISTENCIA.search(texto) if consome else None
    if m and _tipo_de_dano(m.group("tipo")) and not _RE_LANCA.search(texto):
        tipo = _tipo_de_dano(m.group("tipo"))
        return {"efeito": "resistencia", "slot": "bonus", "tipo_dano": tipo, "proprio": True,
                "rotulo": f"resistência a {td._TIPO_DANO_ITEM_PT.get(tipo, tipo)}"}

    if not (le_se or _RE_LANCA.search(texto) or any(p in n.split() for p in _PALAVRAS_QUE_SE_LANCAM)):
        return None
    dano, tipo, limitado = (0, 1, 0), "", False
    for m in _RE_DADO_ELEMENTAL.finditer(texto):
        achado = _tipo_de_dano(m.group("tipo"))
        if achado:
            q, f = int(m.group("n") or 1), int(m.group("f"))
            limitado = q > _MAX_DADOS or f > _MAX_FACES
            dano, tipo = (max(1, min(q, _MAX_DADOS)), max(2, min(f, _MAX_FACES)), 0), achado
            break
    condicao = ""
    m = td._RIDER_CONDICAO.search(descricao or "")
    if m:
        bruto = _t(m.group(1))
        condicao = next((pt for raiz, pt in td._RIDER_CONDICAO_PT.items() if bruto.startswith(raiz)), "")
    if not tipo and not condicao:
        return None

    cd = re.search(r"\bcd\s*:?\s*(\d{1,2})", texto)
    rotulo = []
    if tipo:
        rotulo.append(f"{dano[0]}d{dano[1]} {td._TIPO_DANO_ITEM_PT.get(tipo, tipo)}"
                      + (" (no teto)" if limitado else ""))
    if condicao:
        rotulo.append(condicao.lower())
    ficha = {"efeito": "arremesso", "slot": "acao", "dado": dano, "tipo_dano": tipo, "proprio": True,
             "salvaguarda": _atributo_da_salvaguarda(texto),
             "metade": bool(tipo and re.search(r"\bmetade\b", texto)),
             "condicao": condicao, "rotulo": " · ".join(rotulo),
             "duracao": None if condicao in _CONDICAO_QUE_FICA else _turnos(texto)}
    if cd:
        ficha["cd"] = max(8, min(int(cd.group(1)), 19))
    if le_se:
        ficha["leitura"] = True
    return ficha
