"""
dado.py: de quem é o dado.

A regra é uma só: o d20 de um personagem do grupo é do JOGADOR, na bandeja; o
dos NPCs é do sistema. Na luta, a tela tática rola tudo. A regra estava só na
instrução do Mestre, e numa partida de 17 turnos ele a quebrou dos dois lados:
rolou sozinho o teste de uma heroína (duas vezes) e, com o dado do jogador na
mão, narrou o fracasso de um 9 sem somar os +5 dela.

Aqui ela vira código:
  • ler_pedido: do texto em que o Mestre pede o d20, quem testa, em quê e a CD.
    Vai para a bandeja ("Lyra: Arcana, CD 14, seu bônus é +5").
  • resolver: chegou o dado desse pedido, o motor faz a conta na hora, antes
    de o Mestre falar. Conversa não: a CD depende da atitude de quem ouve, e
    quem diz com quem se fala é o Mestre (social_check).
  • antes_da_ferramenta: o teste de um herói sem o dado do jogador é recusado,
    e com o dado na mesa a ferramenta usa o número que caiu.
"""
import contextvars
import re

from rpg import memory
from rpg.locais import norm

_DADO_RE = re.compile(r"^\s*\[DADO DO JOGADOR[^\]]*\]\s*1d20\b[^:]*:\s*rolei\s+(\d{1,2}),\s*total\s+(-?\d+)", re.I)
_CD_RE = re.compile(r"\bCD\s*(?:de\s+)?(\d{1,2})\b", re.I)
_ATRIBUTOS = ("forca", "destreza", "constituicao", "inteligencia", "sabedoria", "carisma")
_SOCIAIS = {"enganacao", "intimidacao", "atuacao", "persuasao"}
# O que não é teste comum: a conta é outra, e a ferramenta também.
_OUTRA_CONTA = re.compile(r"\b(salvaguardas?|resistencia|teste de morte|iniciativa|ataque|acertar)\b")

# O campo com o nome de quem testa, por ferramenta.
_DONO = {"make_skill_check": "char_name", "social_check": "char_name",
         "roll_death_save": "char_name", "resolve_saving_throw": "target_name"}
RESOLVEM = set(_DONO)

_turno: contextvars.ContextVar = contextvars.ContextVar("rpg_dado", default=None)


def rolado(mensagem: str) -> tuple[int, int] | None:
    """(o número do d20, o total com o ajuste que o jogador digitou), se a
    mensagem é a rolagem da bandeja."""
    m = _DADO_RE.match(mensagem or "")
    if not m or not 1 <= int(m.group(1)) <= 20:
        return None
    return int(m.group(1)), int(m.group(2))


# ---------------------------------------------------------------------------
# O pedido
# ---------------------------------------------------------------------------

def _herois() -> list[dict]:
    return [c for c in (memory.campaign.get("characters") or {}).values()
            if isinstance(c, dict) and memory.is_party_member(c) and c.get("sheet")]


def _cita(texto: str, nome: str) -> bool:
    """O nome inteiro ou o primeiro nome, como palavra."""
    partes = norm(nome).split()
    return any(re.search(rf"\b{re.escape(p)}\b", texto) for p in {norm(nome), *partes[:1]} if len(p) > 1)


def _quem(texto: str) -> dict | None:
    herois = _herois()
    citados = [c for c in herois if _cita(texto, c.get("name", ""))]
    if len(citados) == 1:
        return citados[0]
    if citados:
        return None
    if len(herois) == 1:
        return herois[0]
    # "Role um d20": o Mestre fala com o jogador pelo protagonista.
    return next((c for c in herois if memory.char_key(c.get("name", ""))
                 == memory.char_key(memory.campaign.get("protagonist") or "")), None)


def bonus(char: dict, pericia: str, atributo: str) -> int:
    """O que o motor soma ao d20 deste teste (sem os efeitos de ocasião)."""
    from rpg import tools_dnd as td
    s = char["sheet"]
    soma = td._modifier(int(s.get(atributo, 10) or 10))
    if pericia and td._proficiente_na_pericia(s, pericia):
        soma += int(s.get("proficiencia", td._proficiency_bonus(int(s.get("nivel", 1) or 1))) or 2)
    return soma


def ler_pedido(texto: str, onde: int) -> dict:
    """
    O teste que o Mestre pediu: {"cd", "quem", "teste", "bonus", "pericia",
    "atributo", "resolve"}. `onde` é a posição do pedido no texto. O que não
    der para saber fica vazio, e aí vale o de antes: a bandeja abre e o Mestre
    resolve.
    """
    from rpg import tools_dnd as td
    inicio = texto.rfind("\n", 0, onde) + 1
    fim = texto.find("\n", onde)
    trecho = texto[inicio:fim if fim >= 0 else len(texto)]
    cd = _CD_RE.search(trecho) or _CD_RE.search(texto)
    pedido = {"cd": int(cd.group(1)) if cd else 0, "quem": "", "teste": "", "bonus": 0,
              "pericia": "", "atributo": "", "resolve": False, "desvantagem": ""}
    limpo = norm(trecho)
    pericias = [p for p in td.SKILL_ATTR_MAP if re.search(rf"\b{re.escape(norm(p))}\b", limpo)]
    atributos = [a for a in _ATRIBUTOS if re.search(rf"\b{a}\b", limpo)]
    opcoes = [(p, td.SKILL_ATTR_MAP[p]) for p in pericias] or [("", a) for a in atributos]
    # "Arcana ou Investigação" é escolha; duas perícias sem "ou" são dois testes.
    if not opcoes or (len(opcoes) > 1 and " ou " not in limpo) or len(opcoes) > 3:
        return pedido
    # O nome pode estar só na frase anterior; no trecho do pedido é mais certo.
    char = _quem(limpo)
    if not any(_cita(limpo, c.get("name", "")) for c in _herois()) and inicio:
        antes = norm(texto[:inicio].rstrip().rsplit("\n", 1)[-1])
        if any(_cita(antes, c.get("name", "")) for c in _herois()):
            char = _quem(antes)
    if not char:
        return pedido
    # Na escolha, a que o herói faz melhor: é a que o jogador escolheria.
    pericia, atributo = max(opcoes, key=lambda o: bonus(char, *o))
    outra = bool(_OUTRA_CONTA.search(limpo))
    soma = bonus(char, pericia, atributo)
    pedido.update(quem=char["name"], teste=pericia.capitalize() or atributo.capitalize(), bonus=soma,
                  pericia=pericia, atributo=atributo,
                  desvantagem="" if outra else td.motivo_da_desvantagem(char, atributo, pericia),
                  resolve=bool(pedido["cd"]) and not outra and norm(pericia) not in _SOCIAIS)
    if outra:
        pedido.update(teste="", bonus=0)
    return pedido


def resolver(mensagem: str, pedido: dict | None) -> str:
    """O resultado do teste pedido, com o dado que acabou de cair; "" se quem
    resolve é o Mestre."""
    caiu = rolado(mensagem)
    if not caiu or not (pedido or {}).get("resolve"):
        return ""
    from rpg import tools_dnd as td
    texto = td.make_skill_check(pedido["quem"], pedido["atributo"], pedido["cd"],
                                skill=pedido["pericia"], player_roll=caiu[0])
    return texto if texto.startswith("Teste de") else ""


def recado(resultado: str, pedido: dict | None) -> str:
    """O que vai junto com o dado do jogador para o Mestre."""
    if resultado:
        return ("\n\n[TESTE JÁ RESOLVIDO PELO SISTEMA, com os modificadores da ficha]\n" + resultado
                + "\nNarre a consequência deste resultado. Não role de novo e não peça outro dado para isto.")
    alvo = f" do teste de {pedido['teste']} de {pedido['quem']}" if (pedido or {}).get("teste") else ""
    return (f"\n\n[SISTEMA] Este é o d20 puro{alvo}, sem os modificadores. Antes de narrar, chame "
            "make_skill_check (ou social_check, se for conversa; resolve_saving_throw, se for "
            "salvaguarda) com player_roll=<o número rolado>: o sistema soma os modificadores e diz se passou.")


# ---------------------------------------------------------------------------
# A ferramenta
# ---------------------------------------------------------------------------

def ligar(mensagem: str, resolvido: str = "", pedido: dict | None = None) -> None:
    """Liga o dado deste turno às ferramentas que o Mestre chamar nele."""
    usado = {}
    if resolvido and pedido:
        usado[memory.char_key(pedido["quem"])] = _qual({"skill": pedido["pericia"],
                                                        "attribute": pedido["atributo"]})
    _turno.set({"mensagem": mensagem or "", "dado": rolado(mensagem), "usado": usado, "resolvido": resolvido})


def _qual(args: dict) -> str:
    from rpg import tools_dnd as td
    pericia = norm(str(args.get("skill") or ""))
    if pericia in {norm(p) for p in td.SKILL_ATTR_MAP}:
        return pericia
    return norm(str(args.get("attribute") or ""))


def antes_da_ferramenta(tool, args, tool_context):
    """
    before_tool_callback do Agent. Só olha o teste de um personagem do grupo:
    com o dado do jogador na mesa, põe nele o número que caiu; sem, recusa e
    manda pedir. Devolve None para a ferramenta seguir.
    """
    nome, t = getattr(tool, "name", ""), _turno.get()
    if nome not in _DONO or t is None or not isinstance(args, dict):
        return None
    chave = memory.char_key(str(args.get(_DONO[nome]) or ""))
    char = (memory.campaign.get("characters") or {}).get(chave)
    if not char or not memory.is_party_member(char) or not char.get("sheet"):
        return None
    if not t["dado"]:
        # O jogador pode ter escrito o número na conversa ("tirei 14").
        try:
            dito = int(args.get("player_roll") or 0)
        except (TypeError, ValueError):
            dito = 0
        if dito and re.search(rf"\b{dito}\b", t["mensagem"]):
            return None
        return {"result": (
            f"[[llm]]Aviso: {char['name']} é do grupo, e o d20 do grupo é do jogador. Nada foi rolado. "
            f"Termine a resposta pedindo o dado, nesta forma: \"{char['name']}, role um d20 de "
            f"<perícia>, CD <número>\". Não conte o resultado: ele chega na próxima mensagem.[[/llm]]")}
    qual = _qual(args)
    if chave in t["usado"] and t["usado"][chave] != qual:
        return {"result": (
            f"[[llm]]Aviso: o dado do jogador já foi usado no outro teste de {char['name']}. Se este também "
            f"precisa de dado, peça outro d20 no fim da resposta.[[/llm]]")}
    if chave in t["usado"] and t["resolvido"]:
        return {"result": f"[[llm]]Este teste já foi resolvido pelo sistema:\n{t['resolvido']}[[/llm]]"}
    if t["usado"] and chave not in t["usado"]:
        # Teste do grupo inteiro: o dado do jogador é de um; os outros, do sistema.
        if nome == "make_skill_check":
            args["player_roll"] = 0
            return None
        return {"result": (
            f"[[llm]]Aviso: o dado do jogador já foi usado em outro teste. Peça outro d20 para "
            f"{char['name']} no fim da resposta.[[/llm]]")}
    t["usado"][chave] = qual
    puro, total = t["dado"]
    args["player_roll"] = puro
    if nome == "resolve_saving_throw":
        args["player_roll"] = total if total != puro else puro + _bonus_da_salvaguarda(char, qual)
    return None


def _bonus_da_salvaguarda(char: dict, atributo: str) -> int:
    """Modificador, proficiência da classe e os efeitos (Bênção): a ferramenta
    recebe o total, e o Mestre passava o d20 puro."""
    from rpg import tools_dnd as td
    s = char["sheet"]
    soma = td._modifier(int(s.get(atributo, 10) or 10))
    if (atributo in td.CLASS_DATA.get((s.get("classe") or "").lower(), {}).get("saves", [])
            or td._tem_habilidade(char, "alma do diamante", "diamond soul")):
        soma += int(s.get("proficiencia", 2) or 2)
    return soma + td._bonus_de_salvaguarda(char)[0]
