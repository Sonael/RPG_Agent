"""
bestiario.py
Bestiário: as criaturas que o grupo enfrentou ou das quais ouviu falar.

O que o grupo aprende sobre um monstro — que teme fogo, que só caça à noite,
que a prata o fere — se perdia entre uma luta e outra. Agora cada criatura
tem uma página com o que se sabe dela, separado em fatos e fraquezas, quantas
vezes foi encontrada e quantas derrotada. Só entra o que o grupo descobriu.

QUEM ESCREVE
────────────
Antes, só o Mestre, com registrar_criatura. Ele quase nunca chamava: numa
partida com dois goblins, a luta inteira passou e o bestiário ficou vazio. Com
regras de D&D quem abre a página é o motor: a luta começou, a criatura está lá
(comecou_a_luta); acabou, contam-se os vencidos e entra o que se viu dela em
campo, as armas e as defesas descobertas (acabou_a_luta). Ao Mestre ficam a
descrição e o que o grupo descobre fora da luta.
"""
import re

from rpg import locais, memory

MAX_CRIATURAS = 80
MAX_NOTAS = 12
TIPOS_DE_NOTA = ("fato", "fraqueza")


def _texto(s) -> str:
    return " ".join(str(s or "").split())


def _todas() -> dict:
    return memory.campaign.setdefault("bestiario", {})


def _criatura(nome: str):
    """A página de `nome`. "Goblins Batedores" e "Goblin Batedor 2" são a do Goblin Batedor."""
    from rpg.fichas import chave_do_tipo
    achada = _todas().get(locais.norm(nome or ""))
    if achada or not _texto(nome):
        return achada
    tipo = chave_do_tipo(nome)
    return next((c for c in _todas().values() if isinstance(c, dict) and chave_do_tipo(c.get("nome", "")) == tipo), None)


def _nova(nome: str, tipo: str = "", descricao: str = "") -> dict | None:
    """Uma página em branco, ou None se o bestiário está cheio."""
    if len(_todas()) >= MAX_CRIATURAS:
        return None
    c = _todas()[locais.norm(nome)] = {"nome": nome, "tipo": _texto(tipo), "descricao": _texto(descricao),
                                      "fatos": [], "fraquezas": [], "encontros": 0, "derrotadas": 0,
                                      "cap": memory.campaign.get("chapter", 1)}
    return c


# ---------------------------------------------------------------------------
# O que a luta ensina
# ---------------------------------------------------------------------------

def _da_ultima_luta(c: dict) -> bool:
    """O motor contou uma luta com ela neste turno ou no anterior (a luta é
    jogada na tela, e o Mestre só a narra no turno seguinte)."""
    return c.get("luta") is not None and memory.turno_atual() - int(c["luta"]) <= 1


def _e_criatura(char) -> bool:
    """Entra no bestiário: quem luta contra o grupo e é um bicho, um monstro ou
    um tipo de gente ("Bandido 2"). Pessoa da história, como o barão, não."""
    from rpg import rapida, tracos
    if not isinstance(char, dict) or not _texto(char.get("name")) or memory.luta_com_o_grupo(char):
        return False
    tipo = tracos.tipo_de_criatura(char)
    if tipo and tipo != "humanoide":
        return True
    if rapida.e_o_vilao(char["name"]):
        return False
    return bool(re.search(r"\s\d+$", char["name"].strip()) or (char.get("sheet") or {}).get("cr"))


def _especie(nome: str) -> str:
    return re.sub(r"\s+\d+$", "", _texto(nome))


def _pagina(char: dict) -> tuple[dict | None, bool]:
    """(a página da espécie dele, se é nova)."""
    from rpg import tracos
    especie = _especie(char["name"])
    c = _criatura(especie)
    if c:
        return c, False
    # "Small humanoid — CR 1/4." e "NPC, registrado ao iniciar o combate." são da ficha, e não do jogador.
    desc = _texto(char.get("description"))
    if re.search(r"\bCR \S+\.?$|^NPC, registrado", desc):
        desc = ""
    return _nova(especie, tracos.tipo_de_criatura(char), desc), True


def _da_luta(nomes) -> list[dict]:
    chars = memory.campaign.get("characters") or {}
    return [c for c in (chars.get(memory.char_key(n)) for n in nomes or []) if _e_criatura(c)]


def comecou_a_luta(nomes) -> None:
    """Quem entra na luta ganha página e um encontro a mais: um por espécie e
    por luta, mesmo que sejam cinco, ou que cheguem reforços."""
    cs = memory.campaign.setdefault("combat_state", {})
    vistas = cs.setdefault("bestiario", {"contadas": [], "novas": []})
    for char in _da_luta(nomes):
        c, nova = _pagina(char)
        if not c or c["nome"] in vistas["contadas"]:
            continue
        vistas["contadas"].append(c["nome"])
        if nova:
            vistas["novas"].append(c["nome"])
        c["encontros"] = int(c.get("encontros", 0) or 0) + 1
        c["luta"] = memory.turno_atual()


def _aprender(c: dict, campo: str, inicio: str, itens: list[str]) -> None:
    """Uma linha por assunto ("Luta com: Cimitarra"), que cresce com o que se vê."""
    if not itens:
        return
    linha = next((n for n in c[campo] if isinstance(n, dict) and str(n.get("texto", "")).startswith(inicio)), None)
    if not linha:
        c[campo].append({"texto": inicio + ", ".join(itens), "cap": memory.campaign.get("chapter", 1)})
        del c[campo][:-MAX_NOTAS]
        return
    ja = [p.strip() for p in linha["texto"][len(inicio):].split(",")]
    linha["texto"] = inicio + ", ".join(ja + [i for i in itens if locais.norm(i) not in {locais.norm(j) for j in ja}])


_DEFESAS = (("vulnerabilidades", "fraquezas", "Sofre mais com: "), ("resistencias", "fatos", "Resiste a: "),
            ("imunidades", "fatos", "Imune a: "))


def acabou_a_luta(nomes, log) -> None:
    """Conta os vencidos e anota o que se viu em campo. Antes de a ordem ser apagada."""
    from rpg import itens
    from rpg.tools_dnd import DEFEATED_STATUSES, _TIPO_DANO_ITEM_PT
    vencido = DEFEATED_STATUSES - {"fugiu", "exilado"}
    for char in _da_luta(nomes):
        c = _criatura(_especie(char["name"]))
        if not c:
            continue
        if (char.get("status") or "").lower() in vencido:
            c["derrotadas"] = int(c.get("derrotadas", 0) or 0) + 1
        c["luta"] = memory.turno_atual()
        armas = []
        for e in log or []:
            golpe = (re.search(r"\(([^()]+)\): d20", str(e.get("msg") or ""))
                     if isinstance(e, dict) and e.get("actor") == char["name"] else None)
            arma = itens.arma(golpe.group(1)) if golpe else None
            if arma and arma["nome"] not in armas:
                armas.append(arma["nome"])
        _aprender(c, "fatos", "Luta com: ", armas)
        vistas = (char.get("sheet") or {}).get("descobertas")
        for defesa, campo, inicio in _DEFESAS:
            tipos = (vistas.get(defesa) if isinstance(vistas, dict) else None) or []
            _aprender(c, campo, inicio, [_TIPO_DANO_ITEM_PT.get(t, t) for t in tipos])


def paginas_novas() -> list[str]:
    """As páginas que a luta abriu, para avisar uma vez no chat."""
    vistas = (memory.campaign.get("combat_state") or {}).get("bestiario")
    novas = list(vistas.get("novas") or []) if isinstance(vistas, dict) else []
    if novas:
        vistas["novas"] = []
        memory.save_campaign()
    return novas


def das_lutas_antigas() -> None:
    """As campanhas de antes: quem já caiu diante do grupo ganha a página que faltou."""
    por_especie: dict = {}
    for char in list((memory.campaign.get("characters") or {}).values()):
        if (_e_criatura(char) and (char.get("status") or "").lower() in ("morto", "inconsciente", "estabilizado", "rendido")
                and not _criatura(_especie(char["name"]))):
            por_especie.setdefault(_especie(char["name"]), []).append(char)
    for caidos in por_especie.values():
        c, _ = _pagina(caidos[0])
        if c:
            c["encontros"], c["derrotadas"] = 1, len(caidos)


def registrar(nome: str, descricao: str = "", tipo: str = "", encontro: bool = True, derrotada: bool = False) -> str:
    nome = _texto(nome)
    if not nome:
        return "Informe o nome da criatura."
    c = _criatura(nome)
    if c and _da_ultima_luta(c):
        # O motor já contou este encontro e quem caiu nele.
        encontro = derrotada = False
    if not c:
        c = _nova(nome, tipo, descricao)
        if not c:
            return f"Já são {MAX_CRIATURAS} criaturas no bestiário."
        novo = True
    else:
        novo = False
        if _texto(descricao):
            c["descricao"] = _texto(descricao)
        if _texto(tipo):
            c["tipo"] = _texto(tipo)
    if encontro:
        c["encontros"] = int(c.get("encontros", 0) or 0) + 1
    if derrotada:
        c["derrotadas"] = int(c.get("derrotadas", 0) or 0) + 1
    memory.save_campaign()
    return (f"{'Nova página no bestiário' if novo else 'Bestiário atualizado'}: **{c['nome']}**"
            f" (encontrada {c['encontros']}x, derrotada {c['derrotadas']}x).")


def anotar(nome: str, nota: str, tipo: str = "fato") -> str:
    c = _criatura(nome)
    if not c:
        return f"'{nome}' não está no bestiário. Use registrar_criatura primeiro."
    nota = _texto(nota)
    if not nota:
        return "Escreva o que o grupo descobriu."
    tipo = locais.norm(tipo or "fato")
    if tipo not in TIPOS_DE_NOTA:
        return "Use tipo=\"fato\" ou tipo=\"fraqueza\"."
    campo = "fatos" if tipo == "fato" else "fraquezas"
    if any(locais.norm(n.get("texto", "")) == locais.norm(nota) for n in c[campo]):
        return "O grupo já sabe disso."
    c[campo].append({"texto": nota, "cap": memory.campaign.get("chapter", 1)})
    del c[campo][:-MAX_NOTAS]
    memory.save_campaign()
    return f"{c['nome']}: agora o grupo sabe — {nota}" + (" (fraqueza)" if campo == "fraquezas" else "")


def visiveis() -> list[dict]:
    lista = [{"nome": c["nome"], "tipo": c.get("tipo", ""), "descricao": c.get("descricao", ""),
              "fatos": [n.get("texto", "") for n in c.get("fatos") or [] if isinstance(n, dict)],
              "fraquezas": [n.get("texto", "") for n in c.get("fraquezas") or [] if isinstance(n, dict)],
              "encontros": int(c.get("encontros", 0) or 0), "derrotadas": int(c.get("derrotadas", 0) or 0)}
             for c in _todas().values() if isinstance(c, dict)]
    return sorted(lista, key=lambda c: locais.norm(c["nome"]))


def resumo_para_o_mestre() -> str:
    linhas = []
    sem = [c["nome"] for c in _todas().values()
           if isinstance(c, dict) and c.get("luta") is not None and not c.get("descricao")][:4]
    if sem:
        linhas.append("• Página aberta pela luta, ainda SEM descrição: " + ", ".join(sem) + ". Chame "
                      "registrar_criatura(nome, descricao, tipo) com uma frase do que o grupo viu.")
    for c in visiveis():
        if c["fraquezas"]:
            linhas.append(f"• {c['nome']}: o grupo sabe das fraquezas — {'; '.join(c['fraquezas'])}")
    return "\n".join(linhas)


def importar(valor) -> dict:
    """O bestiário de um JSON importado: lista ou dicionário, chave pelo nome, notas em texto ou lista."""
    def notas(lista):
        # Um texto solto (outra IA mandou "fatos": "caça à noite") é um fato só.
        if isinstance(lista, str):
            lista = [lista]
        saida = []
        for n in lista or []:
            texto = n.get("texto") if isinstance(n, dict) else n
            if _texto(texto) and locais.norm(texto) not in {locais.norm(x["texto"]) for x in saida}:
                saida.append({"texto": _texto(texto), "cap": (n.get("cap") if isinstance(n, dict) else None) or 1})
        return saida[-MAX_NOTAS:]

    def inteiro(v):
        try:
            return max(0, int(v or 0))
        except (TypeError, ValueError):
            return 0

    itens = valor.values() if isinstance(valor, dict) else (valor or [])
    saida = {}
    for c in itens:
        if not isinstance(c, dict) or not _texto(c.get("nome")) or locais.norm(c["nome"]) in saida:
            continue
        saida[locais.norm(c["nome"])] = {
            "nome": _texto(c["nome"]), "tipo": _texto(c.get("tipo")), "descricao": _texto(c.get("descricao")),
            "fatos": notas(c.get("fatos")), "fraquezas": notas(c.get("fraquezas")),
            "encontros": inteiro(c.get("encontros")), "derrotadas": inteiro(c.get("derrotadas")),
            "cap": c.get("cap") or 1,
        }
        if len(saida) >= MAX_CRIATURAS:
            break
    return saida
