"""
validator.py
Validação determinística de consistência narrativa.

Roda APÓS a resposta do agente, sem custo de tokens adicional.
Detecta contradições entre o texto gerado e a memória estruturada.
"""

import re
from dataclasses import dataclass, field

from rpg import memory


# ---------------------------------------------------------------------------
# Tipos
# ---------------------------------------------------------------------------

@dataclass
class Violation:
    """
    Uma inconsistência achada na resposta do mestre.

    Há DOIS textos de propósito. `message` é para o mestre (vai nas
    pendências da instrução do turno seguinte) e pode falar de ferramentas:
    "chame save_character". `jogador` é o que aparece no painel do jogo, e
    fala da história, não do motor — o jogador não chama ferramenta nenhuma,
    e ler "o agente deveria ter chamado save_character automaticamente" só
    mostra a engrenagem. Sem `jogador`, o aviso é só do mestre.
    """
    severity: str          # "erro" | "aviso"
    rule:     str          # identificador da regra
    message:  str          # o que o mestre lê (pode citar ferramentas)
    detail:   str = ""     # trecho da narração, para os dois
    titulo:   str = ""     # rótulo curto para o painel do jogo
    jogador:  str = ""     # o que o jogador lê; vazio = não aparece para ele


@dataclass
class ValidationResult:
    violations: list[Violation] = field(default_factory=list)

    @property
    def has_errors(self) -> bool:
        return any(v.severity == "erro" for v in self.violations)

    @property
    def has_warnings(self) -> bool:
        return bool(self.violations)

    def summary(self) -> str:
        if not self.violations:
            return ""
        lines = []
        for v in self.violations:
            prefix = "ERRO" if v.severity == "erro" else "AVISO"
            lines.append(f"[{prefix}] {v.message}")
            if v.detail:
                lines.append(f"         ↳ {v.detail}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Utilitários de texto
# ---------------------------------------------------------------------------

# Status que indicam que o personagem não deve mais interagir normalmente.
# São RADICAIS, sem a vogal final: o mestre escreve "morta", "desaparecida",
# "presa", e procurar "morto" deixava passar metade dos personagens.
_DEAD_STATUSES = {"mort", "falecid", "assassinad", "eliminad", "destruid"}
_GONE_STATUSES = {"desaparecid", "pres", "capturad", "exilad", "partid"}

def _status_comeca_com(status: str, radicais: set) -> bool:
    """
    O status bate com algum radical, palavra por palavra.

    Palavra inteira, e não pedaço: "morto em combate" e "morta" contam, e um
    status como "impressionado" não vira "preso".
    """
    return any(palavra.startswith(r)
               for palavra in _normalize(status).split()
               for r in radicais)


def morto(status) -> bool:
    """O status diz que o personagem morreu ("morto", "morta em combate",
    "assassinado"...). É o mesmo critério para o servidor e para o aviso."""
    return _status_comeca_com(status or "", _DEAD_STATUSES)


def _normalize(text) -> str:
    """Lowercase sem acentos para comparação fuzzy simples.
    Aceita não-string (ex: flag importada como bool/número) sem quebrar."""
    if not isinstance(text, str):
        text = "" if text is None else str(text)
    replacements = str.maketrans(
    "áàãâäéèêëíìîïóòõôöúùûüçñ",
    "aaaaaeeeeiiiiooooouuuucn"
    )
    return text.lower().translate(replacements)


def _name_in_text(name: str, text: str) -> bool:
    """Verifica se o nome do personagem aparece no texto (palavra inteira)."""
    pattern = r'\b' + re.escape(name) + r'\b'
    return bool(re.search(pattern, text, re.IGNORECASE))


def _snippet(text: str, name: str, window: int = 60) -> str:
    """Extrai trecho ao redor do nome para contexto do erro."""
    idx = text.lower().find(name.lower())
    if idx == -1:
        return ""
    start = max(0, idx - window)
    end   = min(len(text), idx + len(name) + window)
    snippet = text[start:end].replace("\n", " ").strip()
    return f"\"...{snippet}...\""


# ---------------------------------------------------------------------------
# Regras de validação
# ---------------------------------------------------------------------------

def _check_dead_characters(response: str, c: dict, mortos: dict | None = None) -> list[Violation]:
    """
    Personagens mortos não devem falar, agir ou aparecer como ativos.
    Exceções: flashbacks explícitos, fantasmas, ressurreições narrativas.

    `mortos` é o que o servidor sabe do turno:
      • "antes": os nomes de quem já estava morto antes dele. Quem morreu NO
        turno fica de fora: a narração da morte cita o nome ("O corpo de Nyx
        cai na lama"), e o status já mudou quando este aviso roda.
      • "julgados": {nome: age como vivo?}, a resposta do Gemini Decision
        para os mortos citados (server._verify_agent_response). Quem ele
        julgou, ele decide; o resto, a heurística abaixo.
    Sem `mortos` (quem chama sem o turno), só a heurística, como antes.
    """
    violations = []
    chars = c.get("characters", {})
    antes = julgados = None
    if mortos is not None:
        antes = {(n or "").lower().strip() for n in (mortos.get("antes") or ())}
        julgados = {(n or "").lower().strip(): bool(v)
                    for n, v in (mortos.get("julgados") or {}).items()}

    for data in chars.values():
        if not morto(data.get("status", "")):
            continue
        chave = (data.get("name") or "").lower().strip()
        if antes is not None and chave not in antes:
            continue
        if julgados and chave in julgados:
            if not julgados[chave]:
                continue
        else:
            if not _name_in_text(data["name"], response):
                continue

            # Heurística: se o texto mencionar "espírito", "fantasma", "memória",
            # "lembrança", "visão" perto do nome, provavelmente é intencional.
            ctx = _snippet(response, data["name"], 100).lower()
            ghost_keywords = {"espírito", "fantasma", "memória", "lembrança",
                              "visão", "sonho", "passado", "era", "havia", "fora"}
            if any(kw in ctx for kw in ghost_keywords):
                continue

        violations.append(Violation(
            severity="erro",
            rule="dead_character_active",
            message=f"'{data['name']}' está marcado como '{data['status']}' mas aparece ativo na narrativa.",
            detail=_snippet(response, data["name"]),
            titulo="Alguém que já morreu aparece em cena",
            jogador=(f"A campanha registra {data['name']} como {data['status']}, "
                     f"mas a cena mostra {data['name']} agindo agora. "
                     "Se for lembrança, visão ou fantasma, é só seguir."),
        ))

    return violations


def _check_gone_characters(response: str, c: dict) -> list[Violation]:
    """
    Personagens desaparecidos/presos não devem interagir presencialmente
    sem evento de retorno registrado.
    """
    violations = []
    chars = c.get("characters", {})

    # Verbos de presença física
    presence_verbs = {
        "diz", "fala", "responde", "grita", "sussurra", "ataca", "entra",
        "sai", "olha", "sorri", "franze", "aproxima", "entrega", "pega"
    }

    for data in chars.values():
        if not _status_comeca_com(data.get("status", ""), _GONE_STATUSES):
            continue
        if not _name_in_text(data["name"], response):
            continue

        ctx = _snippet(response, data["name"], 120).lower()
        if any(v in ctx for v in presence_verbs):
            violations.append(Violation(
                severity="aviso",
                rule="gone_character_present",
                message=f"'{data['name']}' ({data['status']}) parece interagir presencialmente.",
                detail=_snippet(response, data["name"]),
                titulo="Alguém que não deveria estar aqui",
                jogador=(f"A campanha registra {data['name']} como {data['status']}, "
                         "mas a cena mostra essa pessoa aqui, em carne e osso."),
            ))

    return violations


# ---------------------------------------------------------------------------
# Só cobra o que VOLTA
# ---------------------------------------------------------------------------
# As duas regras de heurística sobre a prosa — lugar novo e gente nova — eram
# as que mais erravam: qualquer nome próprio numa preposição de lugar virava
# "lugar não registrado", e o prompt precisava avisar o mestre de que elas
# "ERRAM MUITO". Aviso em que ninguém confia é ruído com custo.
#
# O que separa o nome de passagem do lugar de verdade não é a frase: é a
# REPETIÇÃO. A taverna que aparece em três turnos e continua fora do mapa é um
# esquecimento; a que apareceu uma vez é cenário. Agora cada nome é contado por
# turno, e só vira aviso quando volta.
#
# Isto também conversa com o fechamento do turno: o bloco [[registro]] roda
# ANTES do verificador, então o que o mestre acabou de registrar já está na
# memória e nem chega aqui.
MENCOES_PARA_COBRAR = 2
_MAX_MENCOES_GUARDADAS = 60


def _voltou(c: dict, chave: str) -> bool:
    """
    Conta em quantos TURNOS diferentes este nome apareceu. True quando já
    apareceu o bastante para valer um aviso.
    """
    turno = c.get("_turno", 0) or 0
    mapa = c.setdefault("_mencoes", {})
    if not isinstance(mapa, dict):
        mapa = {}
        c["_mencoes"] = mapa
    vezes, ultimo = (mapa.get(chave) or [0, -1])[:2]
    if ultimo != turno:
        vezes, ultimo = vezes + 1, turno
        mapa[chave] = [vezes, ultimo]
    if len(mapa) > _MAX_MENCOES_GUARDADAS:
        # Descarta os mais antigos: a memória de menções é um rascunho, não
        # um registro.
        for k in sorted(mapa, key=lambda k: mapa[k][1])[:len(mapa) - _MAX_MENCOES_GUARDADAS]:
            mapa.pop(k, None)
    return vezes >= MENCOES_PARA_COBRAR


def _palavras_do_nome(nome: str) -> frozenset:
    """As palavras que contam num nome: "Salão da Guilda" → {salao, guilda}."""
    return frozenset(p for p in re.findall(r"\w+", _normalize(nome).replace("_", " "))
                     if p not in ("da", "de", "do", "das", "dos", "o", "a", "os", "as", "e"))


def _nomes_da_campanha(c: dict, *colecoes: str) -> list[frozenset]:
    nomes = []
    for colecao in colecoes:
        for chave, item in (c.get(colecao) or {}).items():
            item = item if isinstance(item, dict) else {}
            nomes += [_palavras_do_nome(chave),
                      _palavras_do_nome(item.get("name") or item.get("nome") or "")]
    return [n for n in nomes if n]


def _e_conhecido(nome: str, conhecidos: list[frozenset], com_titulo: bool = False) -> bool:
    """
    O nome da narração é a forma curta de um dos gravados? "Barnaby" é o
    "Mestre Barnaby", e "Portão Leste" é o "Portão Leste de Valenport". Com
    `com_titulo` (gente), vale também a comprida: "Ferreiro Torbin" é o
    "Torbin". Em lugar não vale: "Floresta Sombria" não é a "Floresta".
    Sobrenome em comum não basta: "Corvus Vane" não é o "Kaelen Vane". Medido em 155 turnos reais: dos 33
    avisos de gente sem ficha, 27 eram de quem já tinha.
    """
    partes = _palavras_do_nome(nome)
    return bool(partes) and any(partes <= n or (com_titulo and n <= partes) for n in conhecidos)


def _check_unknown_locations(response: str, c: dict) -> list[Violation]:
    """
    Detecta menções a locais que parecem ser novos mas não foram salvos.
    Usa heurística: frases como "na [Local]", "o [Local]", etc.
    """
    # Esta regra é um aviso leve — falsos positivos são comuns em narrativa
    violations = []
    lugares = _nomes_da_campanha(c, "locations", "lojas")
    pessoas = _nomes_da_campanha(c, "characters")

    # Padrão: "na Taverna do Corvo", "rumo ao Castelo de Ferro".
    # Só com preposição de lugar: com o artigo solto ("o", "a") qualquer nome
    # próprio virava lugar — "o Mestre de Guilda Brom" entrava como lugar novo.
    pattern = re.compile(
        r'(?:\b(?:n[ao]|ao|à|em|pel[ao]|para [ao]|até [ao]|rumo a[o]?|dentro d[ao]'
        r'|sa(?:i|iu|íram|iram) d[ao]|chega(?:m|ram)? a[o]?))\s+'
        r'([A-ZÁÀÃÂÉÈÊÍÌÎÓÒÕÔÚÙÛÇ][a-záàãâéèêíìîóòõôúùûç]+'
        r'(?:\s+d[aeo]\s+[A-ZÁÀÃÂÉÈÊÍÌÎÓÒÕÔÚÙÛÇ][a-záàãâéèêíìîóòõôúùûç]+)?'
        r'(?:\s+[A-ZÁÀÃÂÉÈÊÍÌÎÓÒÕÔÚÙÛÇ][a-záàãâéèêíìîóòõôúùûç]+)*)'
    )

    found = set()
    for m in pattern.finditer(response):
        candidate = m.group(1).strip()

        # "(Foco em Espionagem)" é o rótulo das opções que o mestre oferece no
        # fim da cena, não um lugar: eram 20 dos 51 avisos em 155 turnos reais.
        if re.search(r"\bfoco\s*$", response[:m.start()], re.IGNORECASE):
            continue
        # Ignora se já conhecido, se é nome de personagem, ou muito curto
        if _e_conhecido(candidate, lugares) or _e_conhecido(candidate, pessoas):
            continue
        if len(candidate.split()) > 5 or len(candidate) < 4:
            continue
        # Ignora palavras comuns que não são locais, incluindo as exceções da campanha
        skip = {"você", "ele", "ela", "eles", "elas", "isso", "este", "esta",
                "neste", "nesta", "aquele", "aquela", "grupo", "party",
                "duelo", "lâmina carmesim", "cidade branca", "érebo"}
        if candidate.lower() in skip:
            continue

        found.add(candidate)

    for loc_name in sorted(found):
        if not _voltou(c, f"lugar:{_normalize(loc_name)}"):
            continue      # apareceu uma vez só: é cenário, não esquecimento
        violations.append(Violation(
            severity="aviso",
            rule="unknown_location",
            message=(f"Local '{loc_name}' já apareceu em {MENCOES_PARA_COBRAR} turnos "
                     "e continua fora do mapa. Registre com save_location — ou com "
                     "a linha 'lugar:' do fechamento do turno."),
            detail=_snippet(response, loc_name),
            titulo="Lugar que voltou e ainda não está no mapa",
            jogador=(f"“{loc_name}” já apareceu mais de uma vez na história e ainda "
                     "não está no mapa da campanha."),
        ))

    return violations


def _check_flag_contradictions(response: str, c: dict) -> list[Violation]:
    """
    Verifica contradições simples com flags booleanas.
    Ex: flag 'portao_aberto = fechado' mas texto descreve o portão como aberto.
    """
    violations = []
    flags = c.get("quest_flags", {})

    for key, value in flags.items():
        val_norm = _normalize(value)

        # Pares de contradição: {flag_value: [palavras_contraditórias]}
        contradictions = {
            "fechado":    ["aberto", "destrancado", "acessível"],
            "aberto":     ["fechado", "trancado", "bloqueado"],
            "destruído":  ["intacto", "inteiro", "de pé", "erguido"],
            "vivo":       ["morto", "falecido", "caiu"],
            "morto":      ["vivo", "acordado", "em pé", "falando"],
            "aliado":     ["inimigo", "atacou", "ameaçou"],
            "inimigo":    ["aliado", "ajudou", "protegeu"],
        }

        if val_norm not in contradictions:
            continue

        # Normaliza o nome da flag para procurar no texto
        key_words = key.replace("_", " ").replace("-", " ")
        if not _name_in_text(key_words, response) and key_words not in response.lower():
            continue

        for contra in contradictions[val_norm]:
            ctx = _snippet(response, key_words, 80).lower()
            if contra in ctx:
                violations.append(Violation(
                    severity="aviso",
                    rule="flag_contradiction",
                    message=f"Flag '{key}={value}' pode estar sendo contradita.",
                    detail=_snippet(response, key_words),
                    titulo="A cena contradiz o que está anotado",
                    jogador=(f"A campanha anota “{key.replace('_', ' ')}: {value}”, "
                             "e a cena parece dizer o contrário."),
                ))
                break

    return violations


# Palavras que abrem frase com maiúscula e vírgula, no lugar onde a regra
# espera um nome: "Contudo, a pressão é avassaladora" virava gente sem ficha.
_ABRE_FRASE = frozenset("""
    contudo entretanto porem todavia portanto assim agora entao depois antes logo enfim hoje ontem
    amanha aqui ali la afinal alem embora mas talvez claro certo tambem sim nao bem ora enquanto
    nisso isso ainda aos apos diante dentro fora adiante acima abaixo atras
""".split())


def _check_new_characters_unsaved(response: str, c: dict) -> list[Violation]:
    """
    Detecta NPCs que parecem ser introduzidos (com nome próprio + papel)
    mas não foram salvos ainda.
    Heurística conservadora para evitar falsos positivos.
    """
    violations = []
    pessoas = _nomes_da_campanha(c, "characters")
    lugares = _nomes_da_campanha(c, "locations", "lojas")

    # Padrão: "Aldric, o ferreiro" / "a maga Seraphina" / "Sir Tormund"
    patterns = [
        re.compile(r'\b([A-ZÁÀÃÂÉÈÊÍÌÎÓÒÕÔÚÙÛÇ][a-záàãâéèêíìîóòõôúùûç]{2,})'
                   r',\s+o\s+\w+'),
        re.compile(r'\b([A-ZÁÀÃÂÉÈÊÍÌÎÓÒÕÔÚÙÛÇ][a-záàãâéèêíìîóòõôúùûç]{2,})'
                   r',\s+a\s+\w+'),
        re.compile(r'\b(?:Sir|Dom|Lady|Lorde|Mestre|Maga?|Capitão)\s+'
                   # O nome inteiro: "Mestre Alquimista Faelar" é o Faelar,
                   # e não alguém chamado "Alquimista".
                   r'([A-ZÁÀÃÂÉÈÊÍÌÎÓÒÕÔÚÙÛÇ][a-záàãâéèêíìîóòõôúùûç]{2,}'
                   r'(?:\s+[A-ZÁÀÃÂÉÈÊÍÌÎÓÒÕÔÚÙÛÇ][a-záàãâéèêíìîóòõôúùûç]{2,})*)'),
    ]

    found = set()
    for pat in patterns:
        for m in pat.finditer(response):
            name  = m.group(1)
            norma = _normalize(name)
            if norma in _ABRE_FRASE or (" " not in norma and norma.endswith("mente")):
                continue
            # Fim de um nome maior: "Pela Deusa da Sorte, o jovem...".
            if re.search(r"[A-ZÁÉÍÓÚÂÊÔÃÕÇ]\w+\s+d[aeo]s?\s+$", response[:m.start(1)]):
                continue
            if not (_e_conhecido(name, pessoas, com_titulo=True) or _e_conhecido(name, lugares)):
                found.add(name)

    for name in sorted(found):
        if not _voltou(c, f"gente:{_normalize(name)}"):
            continue      # figurante de uma cena só não vira ficha
        violations.append(Violation(
            severity="aviso",
            rule="unsaved_character",
            message=(f"'{name}' já apareceu em {MENCOES_PARA_COBRAR} turnos e "
                     "continua sem ficha. Registre com save_character — ou com a "
                     "linha 'gente:' do fechamento do turno."),
            detail=_snippet(response, name),
            titulo="Gente que voltou e ainda não tem ficha",
            jogador=(f"“{name}” já apareceu mais de uma vez na história e ainda não "
                     "tem ficha na campanha."),
        ))

    return violations


# ---------------------------------------------------------------------------
# Ponto de entrada
# ---------------------------------------------------------------------------

# Frases de narração em que o tempo PASSOU (no passado ou no presente
# narrativo). De propósito fica de fora o que costuma ser plano ou fala sobre
# o futuro ("ao anoitecer", "amanhã"): o aviso é para o mestre, e um aviso
# falso a cada turno ensinaria a ignorá-lo.
_NUMERO = r"(?:uma?|duas|dois|tres|quatro|cinco|seis|sete|oito|nove|dez|doze|algumas|varias|muitas|\d+)"
_TEMPO_PASSOU = re.compile(
    r"\b(?:no dia seguinte|na (?:manha|tarde|noite|madrugada) seguinte"
    r"|(?:horas|dias|semanas|meses) (?:depois|mais tarde|se passa\w*|passa\w*)"
    rf"|{_NUMERO} (?:horas?|dias?|semanas?) (?:depois|mais tarde|de (?:viagem|caminhada|marcha|estrada|cavalgada|espera))"
    r"|amanheceu|anoiteceu|o sol (?:nasceu|se pos)|a noite (?:caiu|passou)|caiu a noite"
    r"|passa(?:m|ram) a noite|dorm(?:em|iram) ate)\b"
)


def _check_time_passed(response: str, c: dict) -> list[Violation]:
    """
    A narração fez o tempo passar e o relógio não andou neste turno.

    O relógio só anda por advance_time(); se o mestre narra "no dia seguinte"
    e não chama, o mundo fica parado: o encontro marcado não chega, o descanso
    longo não volta a valer. Vai para o mestre no turno seguinte (pendências),
    não para o jogador.
    """
    if memory.turnos_sem("relogio") == 0:      # andou neste turno
        return []
    achado = _TEMPO_PASSOU.search(_normalize(response))
    if not achado:
        return []
    return [Violation(
        severity="aviso",
        rule="time_not_advanced",
        message=(f"A narração fez o tempo passar (\"{achado.group(0)}\") e o relógio não andou. "
                 "Se o tempo passou mesmo, chame advance_time(horas, motivo)."),
    )]


# Avisos que o jogador não tem como resolver nem conferir: o relógio só anda
# por ferramenta do mestre.
SO_PARA_O_MESTRE = ("time_not_advanced",)


def para_o_jogador(violations: list[dict]) -> list[dict]:
    """
    O que o painel do jogo recebe, a partir dos avisos já em dicionário.

    Regra única: aparece quem tem texto de jogador. É o que mantém o relógio
    parado (e qualquer outro recado de motor) fora da tela, sem depender de
    uma segunda lista de exceções.

    Fica aqui, e não na rota, para poder ser testado sem subir o servidor: é
    esta função que garante que o texto de mestre ("chame save_character")
    não vaza para a tela do jogador.
    """
    return [
        {"severity": v["severity"], "rule": v["rule"], "titulo": v.get("titulo", ""),
         "message": v.get("jogador", ""), "detail": v.get("detail", "")}
        for v in violations
        if v.get("jogador")
    ]


def validate(response: str, mortos: dict | None = None) -> ValidationResult:
    """
    Valida a resposta do agente contra a memória atual.
    Retorna um ValidationResult com todas as violações encontradas.

    Args:
        response: Texto gerado pelo agente.
        mortos:   quem já estava morto antes do turno e o que o Gemini
                  Decision julgou deles (ver _check_dead_characters).
    """
    c      = memory.campaign
    result = ValidationResult()

    result.violations.extend(_check_dead_characters(response, c, mortos))
    result.violations.extend(_check_gone_characters(response, c))
    result.violations.extend(_check_unknown_locations(response, c))
    result.violations.extend(_check_flag_contradictions(response, c))
    result.violations.extend(_check_new_characters_unsaved(response, c))
    result.violations.extend(_check_time_passed(response, c))

    return result