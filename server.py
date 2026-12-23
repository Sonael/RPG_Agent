"""
server.py
Backend Flask do RPG Agent.
Execute com: python server.py
Acesse em:  http://localhost:5000
"""

import asyncio
import collections
import copy
import json
import queue
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
import os

from flask import Flask, Response, g, jsonify, request, send_from_directory, stream_with_context
from google.genai import types as gtypes

# O pacote da aplicação se chama `rpg` — e não `app` — justamente para não
# disputar o nome com `app = Flask(...)` mais abaixo, que precisa ser `app`
# porque o Render sobe com `gunicorn server:app`. Neste arquivo, `app` é
# sempre o Flask; o código da aplicação vem sempre de `rpg.*`.
from rpg import memory
from rpg import database
from rpg import dado
from rpg import ritmo as _ritmo
from rpg import decisao
from rpg import eco
from rpg import elenco
from rpg import epilogo
from rpg import chaves
from rpg import medicao
from rpg import modelos
from rpg import rapida
from rpg import sugestoes
from rpg.auth import require_auth, register as auth_register, login as auth_login, refresh_session
from rpg.agent import create_agent, get_campaign_config
from rpg.session import APP_NAME, create_runner
from rpg.toolsets import _campanha_usa_dnd
from rpg.validator import SO_PARA_O_MESTRE, validate, morto as _esta_morto
from rpg.validator import para_o_jogador as validator_para_o_jogador


# ---------------------------------------------------------------------------
# Debug do loop do agente (para demonstração ao vivo)
# Imprime no terminal cada passo do ciclo ReAct do agente: percepção,
# chamada de ferramenta (ação), resultado observado e resposta final.
# DESLIGADO por padrão. Para ver o debug ao vivo, rode com RPG_DEBUG=1
# (ex.: RPG_DEBUG=1 python server.py). Aceita: 1/true/yes/on.
# ---------------------------------------------------------------------------

DEBUG_AGENT = os.environ.get("RPG_DEBUG", "0").strip().lower() in ("1", "true", "yes", "on")


def _dbg(msg: str = "") -> None:
    """Imprime uma linha de debug do agente se RPG_DEBUG estiver ligado."""
    if DEBUG_AGENT:
        print(msg, flush=True)


def _short(value, limit: int = 220) -> str:
    """Encolhe um valor para caber numa linha de log sem poluir o terminal."""
    text = str(value).replace("\n", " ⏎ ").strip()
    return text if len(text) <= limit else text[:limit] + " …"


def _dbg_block(value, title: str = "") -> None:
    """Imprime um texto multi-linha emoldurado (para inspecionar o que é
    injetado no agente: contexto do mundo, recap, percepção da cena)."""
    if not DEBUG_AGENT:
        return
    if title:
        print(f"  ┌─ {title} " + "─" * max(0, 64 - len(title)), flush=True)
    else:
        print("  ┌" + "─" * 66, flush=True)
    for line in str(value).splitlines() or [""]:
        print("  │ " + line, flush=True)
    print("  └" + "─" * 66, flush=True)


# Ferramentas de PERCEPÇÃO: o que informa o agente sobre personagens, local,
# eventos e flags. No log mostramos o resultado COMPLETO (não truncado), pois
# é exatamente "como o agente sabe o que está acontecendo".
_CONTEXT_TOOLS = {"get_scene_context", "get_full_context"}


def _resultado_para_a_tela(nome: str, conteudo) -> str:
    """
    O que do resultado da ferramenta chega ao chat do jogador.

    As ferramentas de CONTEXTO não chegam: a saída delas é o retrato do mundo
    que o mestre lê para se situar ("[Cap.1 | Colinas Cinzentas] / Cena: … /
    Status D&D: …"), e o jogador estava recebendo esse retrato inteiro a cada
    turno em que o mestre se reancorava. Ele já vê tudo isso na barra lateral,
    escrito para gente.

    Das demais sai o que está marcado como instrução interna ao modelo
    ([[llm]]…[[/llm]]) — a LLM já consumiu o conteúdo completo pela
    function_response; este caminho é só o eco visual.
    """
    # Nem as outras consultas: a ficha inteira, com a mochila, ia para o meio da
    # conversa a cada vez que o Mestre a lia, e ver_segredos é só para ele.
    if nome in _CONTEXT_TOOLS or _so_le(nome) or nome.startswith("ver_"):
        return ""
    # O recado ao Mestre vem dentro do texto de várias ferramentas.
    return eco.para_o_jogador(re.sub(r'\s*\[\[llm\]\][\s\S]*?\[\[/llm\]\]\s*', '\n', str(conteudo)))


# ---------------------------------------------------------------------------
# Loop de verificação pós-resposta (D&D mode)
# Detecta quando o agente narrou ações mecânicas sem chamar as ferramentas.
# ---------------------------------------------------------------------------

# Ferramentas que resolvem cada categoria mecânica
# use_ability está em _HP_TOOLS e _ATCK_TOOLS porque habilidades de dano (ex: Punho Sagrado)
# modificam HP sem passar por attack_roll. Isso cria um falso negativo teórico: se
# use_ability for chamada para habilidade não-danosa E o agente narrar mudança de HP,
# a violação não é detectada. Aceito como trade-off — o cenário é muito improvável e
# a alternativa (remover use_ability) causa dano duplo, que é pior.
_HP_TOOLS    = {"modify_hp", "attack_roll", "use_ability"}
_MANA_TOOLS  = {"use_ability", "modify_mana"}
_INIT_TOOLS  = {"roll_initiative"}
_ATCK_TOOLS  = {"attack_roll", "use_ability"}
_LEARN_TOOLS = {"learn_spell", "learn_ability"}  # Ferramentas que ensinam magias/habilidades
_CONDITION_TOOLS = {"apply_condition"}
_XP_TOOLS        = {"grant_xp"}
# Condição narrada como NOVA: cada grupo é (condição para o apply_condition,
# radicais que a ficha pode ter com esse sentido, padrão da narração).
#
# Antes era um padrão só, no masculino singular ("ficou paralisado"), e sem o
# sono: "Lyra é atingida pelo feitiço Sono de Estradivarius e adormece
# profundamente" passou, e a Lyra continuou acordada na ficha (campanha
# Teste3, 04/10/2026). Agora o padrão aceita feminino e plural, a voz
# passiva ("é paralisada") e o sono e o desmaio, e a cobrança olha a FICHA de
# quem foi citado, não só se apply_condition foi chamado.
#
# "está" e "fica" ficam de fora: descrevem estado que já existe ("está
# envenenado desde ontem"). "caído" também: descreve quem desmaiou, não a
# condição Caído.
_MUDOU = (r'(?:ficou|ficaram|foi|foram|torna-se|tornam-se|tornou-se|tornaram-se|'
          r'recebeu|receberam|sofreu|sofreram|acabou|acabaram|cai|caem|caiu|caíram)')
# "é"/"são" só com particípio: "é paralisada" é a magia pegando; "é cego"
# descreve o NPC cego de nascença.
_MUDOU_OU_PASSIVA = _MUDOU[:-1] + r'|é|são)'
_SONO = ("inconsc", "adormec", "dormind", "sono", "desmai", "desacord")
# (condição, radicais que a ficha pode ter, padrão, aceita a voz passiva)
_COND_NARRAVEIS = [
    ("Paralisado",   ("paralis",),         r"paralisad[oa]s?",                True),
    ("Envenenado",   ("envenen",),         r"envenenad[oa]s?",                True),
    ("Atordoado",    ("atordo",),          r"atordoad[oa]s?",                 True),
    ("Amedrontado",  ("amedront", "apavor", "medo"), r"(?:amedrontad|apavorad)[oa]s?", True),
    ("Petrificado",  ("petrific",),        r"petrificad[oa]s?",               True),
    ("Incapacitado", ("incapacit",),       r"incapacitad[oa]s?",              True),
    ("Agarrado",     ("agarr",),           r"agarrad[oa]s?",                  True),
    ("Contido",      ("contid", "imobiliz", "impedid", "preso", "presa"),
                                           r"(?:contid|imobilizad)[oa]s?",    True),
    # "encantado" fica de fora: "ficou encantada com a joia" é admiração.
    ("Enfeitiçado",  ("enfeiti", "encant"), r"enfeitiçad[oa]s?",              True),
    ("Cego",         ("ceg",),             r"cegad[oa]s?",                    True),
    ("Cego",         ("ceg",),             r"ceg[oa]s?",                      False),
    ("Surdo",        ("surd", "ensurdec"), r"ensurdecid[oa]s?",               True),
    ("Surdo",        ("surd", "ensurdec"), r"surd[oa]s?",                     False),
    ("Exausto",      ("exaust",),          r"exaust[oa]s?",                   False),
    ("Invisível",    ("invisi", "invisí"), r"invisíve(?:l|is)",               False),
    ("Inconsciente", _SONO,                r"(?:adormecid|desacordad)[oa]s?", True),
    ("Inconsciente", _SONO,                r"inconscientes?",                 False),
]
_CONDICAO_NARRADA = [
    (nome, radicais, re.compile(
        r"\b" + (_MUDOU_OU_PASSIVA if passiva else _MUDOU)
        + r"\s+(?:a\s+condição\s+(?:de\s+)?)?" + padrao + r"\b", re.IGNORECASE))
    for nome, radicais, padrao, passiva in _COND_NARRAVEIS
]
# Frase sem ninguém citado ("ela fica paralisada") só cobra as condições sem
# outro sentido comum: "o incêndio foi contido", "a cidade adormece".
_SEM_NOME_COBRA = {"Cego", "Enfeitiçado", "Paralisado", "Envenenado", "Atordoado", "Amedrontado",
                   "Petrificado", "Invisível", "Incapacitado", "Surdo", "Exausto", "Agarrado"}
# O sono e o desmaio têm verbo próprio: "adormece", "cai no sono", "desmaia".
_SONO_NARRADO = re.compile(
    r"\b(?:adormece|adormecem|adormeceu|adormeceram|desmaia|desmaiam|desmaiou|desmaiaram"
    r"|ca(?:i|em|iu|íram)\s+(?:num|no|em|em\s+um)\s+(?:sono|torpor|transe)"
    r"|perde(?:|m|u|ram)\s+(?:os\s+sentidos|a\s+consciência))\b",
    re.IGNORECASE)
_RADICAIS_DO_SONO = _SONO
# Dormir no descanso não é a condição.
_REST_TOOLS = {"long_rest", "short_rest", "offer_rest", "advance_time"}
_FRASES_RE = re.compile(r"(?<=[.!?…])\s+|\n+")

# Padrões que indicam que o agente narrou mecânicas sem ferramentas
_COMBAT_START_RE = re.compile(
    r'\b(rodada\s+1|iniciativa\s+(?:foi\s+)?rolada?|o\s+combate\s+come[çc]a|'
    r'ordem\s+de\s+combate|combate\s+iniciado)\b',
    re.IGNORECASE,
)
_HP_CHANGE_RE = re.compile(
    # Seta com contexto HP explícito: "vida: 15 → 9", "HP 12 → 7"
    r'(?:(?:vida|hp|pv)\b.{0,20}\d+\s*[→▶]\s*-?\d+)'
    # Seta com max HP: "15 → 9/12" — formato das ferramentas copiado na narrativa
    r'|(?:\d+\s*[→▶]\s*-?\d+\s*/\s*\d+)'
    # Forma narrativa explícita: "perdeu 6 PV", "tomou 4 pontos de vida"
    r'|(?:(?:perdeu|sofreu|tomou|curou)\s+\d+\s*(?:pontos?\s+de\s+vida|pv\b))',
    re.IGNORECASE,
)
_ATTACK_RESULT_RE = re.compile(
    r'(?:\bacerto!|\berrou!'
    r'|o\s+(?:ataque|golpe|disparo|virote|flecha)\s+(?:acerta|erra|conecta|atinge|perfura)'
    r'|\bacertou?\b|\berrou?\b\s+o\s+ataque)',
    re.IGNORECASE,
)
_MANA_CHANGE_RE = re.compile(
    r'mana[:\s]+\d+\s*[→]\s*\d+',
    re.IGNORECASE,
)

# ── Teste de habilidade ────────────────────────────────────────────────────
# Numa campanha real de 91 turnos, o mestre mencionou teste três vezes e não
# rolou nenhuma: descreveu "O Desafio do Martelo de Aço (Teste de Força)" como
# ficção e, quando o teste era inevitável, devolveu a decisão ao jogador —
# "Deseja rolar para ela ou narrar o resultado?". Quem rola é o mestre.
_CHECK_TOOLS = {"make_skill_check", "social_check", "attack_roll",
                "resolve_saving_throw", "roll_dice", "use_ability"}
_CHECK_NARRADO_RE = re.compile(
    r'\b(?:teste\s+de\s+(?:for[çc]a|destreza|constitui[çc][ãa]o|intelig[êe]ncia|'
    r'sabedoria|carisma|atletismo|acrobacia|furtividade|percep[çc][ãa]o|'
    r'investiga[çc][ãa]o|persuas[ãa]o|intimida[çc][ãa]o|engana[çc][ãa]o|'
    r'sobreviv[êe]ncia|arcanismo|medicina|pontaria|prestidigita[çc][ãa]o)'
    r'|\bCD\s*\d+'
    r'|\brolagem\s+de\s+d20\b)',
    re.IGNORECASE,
)
# PEDIR o dado ao jogador é o fluxo certo para personagem jogável: o mestre
# narra o teste e espera o "[DADO DO JOGADOR …] rolei X". Isso NÃO é violação.
_PEDIU_O_DADO_RE = re.compile(
    r'\brol(?:e|em|a|ar)\b(?:[^.!?]{0,40}\b(?:d20|dado|dados)\b)'
    r'|\bd20\b[^.!?]{0,30}\brol'
    r'|\bbandeja\s+de\s+dados\b'
    r'|\bqual\s+(?:foi\s+)?o\s+(?:resultado|n[úu]mero)\b'
    r'|\bme\s+(?:diga|dê|de)\s+o\s+(?:resultado|n[úu]mero)\b'
    # "Role um teste de Arcana, CD 14. Diga-me o resultado": a bandeja ficava
    # fechada, e quem jogava tinha de adivinhar que era com ela.
    r'|\bdiga-me\s+o\s+(?:resultado|n[úu]mero)\b'
    r'|\brol(?:e|em)\s+(?:um|o|seu)\s+teste\b',
    re.IGNORECASE,
)
# Oferecer NARRAR no lugar de rolar é abrir mão do dado — aí é violação, mesmo
# que ele tenha pedido a rolagem na mesma frase ("rolar ou narrar?").
_CHECK_DEVOLVIDO_RE = re.compile(
    r'\bnarrar\s+o\s+resultado\b'
    r'|(?:prefere|quer|deseja|gostaria\s+de)\s+que\s+eu\s+(?:apenas\s+)?narre'
    r'|\bou\s+(?:prefere|quer|deseja)\s+(?:que\s+eu\s+)?narr',
    re.IGNORECASE,
)
# Detecta quando o agente narra que um personagem aprendeu uma magia/habilidade
# sem ter chamado learn_spell() ou learn_ability()
_SPELL_LEARNED_RE = re.compile(
    r'\b(?:'
    r'aprendeu?\s+(?:a\s+magia|o\s+feitiço|a\s+habilidade|o\s+poder)\b'
    r'|(?:a\s+magia|o\s+feitiço|a\s+habilidade)\s+.{2,40}\s+(?:foi\s+)?aprendid[ao]'
    r'|agora\s+(?:conhece|sabe\s+usar|domina)\s+a\s+magia'
    r'|adicionad[ao]\s+(?:à|ao|as)\s+(?:sua\s+)?(?:lista\s+de\s+)?(?:magias|habilidades|feitiços)'
    r')',
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Trava de coerência de verdade: personagem MORTO não pode agir como vivo.
# Vale para QUALQUER estilo de campanha (não só D&D).
# ---------------------------------------------------------------------------

# Verbos de ação/fala que indicam um personagem agindo como ser vivo.
_LIVING_VERBS = (
    "diz|disse|fala|falou|responde|respondeu|pergunta|perguntou|grita|gritou|"
    "sussurra|sussurrou|murmura|murmurou|exclama|exclamou|ri|riu|sorri|sorriu|"
    "ataca|atacou|golpeia|golpeou|avança|avançou|corre|correu|caminha|caminhou|"
    "anda|andou|ergue|ergueu|levanta|levantou|senta|sentou|pega|pegou|puxa|puxou|"
    "saca|sacou|empunha|empunhou|olha|olhou|encara|encarou|vira|virou|acena|acenou|"
    "aproxima|aproximou|afasta|afastou|aponta|apontou|salta|saltou|lança|lançou|"
    "respira|respirou|pisca|piscou|assente|assentiu|balança|balançou|"
    "investe|investiu|recua|recuou|esquiva|esquivou|defende|defendeu"
)

# Indícios de exceção legítima (a narração deixa claro que é sobrenatural/onírico).
# Nesses casos um personagem morto PODE aparecer — não é incoerência.
_UNDEAD_CONTEXT_RE = re.compile(
    r"\b(flashback|sonh[oa]|pesadelo|lembran[çc]a[s]?|mem[óo]ria[s]?|vis[ãa]o|"
    r"fantasma|esp[íi]rito|esp[ée]ctro|alma|apari[çc][ãa]o|al[ée]m-?t[úu]mulo|"
    r"reviv\w*|ressuscit\w*|necroman\w*|morto-?vivo|zumbi|esqueleto)\b",
    re.IGNORECASE,
)


def _mortos_de_antes(dead_before: set) -> list[dict]:
    """As fichas de quem JÁ estava morto ANTES deste turno (dead_before) e
    continua morto: quem ressuscitou legitimamente durante o turno sai."""
    if not dead_before:
        return []
    return [ch for ch in memory.campaign.get("characters", {}).values()
            if (ch.get("name") or "").strip()
            and ch["name"].lower().strip() in dead_before
            and _esta_morto(ch.get("status"))]


def _mortos_da_luta_narrada(mensagem: str) -> set:
    """Os mortos do "Estado final" que a tela tática manda (combat_result_payload)."""
    if not (mensagem or "").lstrip().startswith("[COMBATE RESOLVIDO"):
        return set()
    final = mensagem.split("— Estado final —", 1)[-1]
    return {m.group(1).lower().strip() for m in re.finditer(r"^(.+?) \[[^\]]*\]: (.+?) \(", final, re.M)
            if _esta_morto(m.group(2))}


def _violacao_de_morto(name: str) -> str:
    return (
        f"Coerência quebrada: '{name}' está MORTO na memória, mas a "
        f"narração o faz agir ou falar como vivo. Personagens mortos não "
        f"agem nem falam (exceto em flashback, sonho ou como fantasma — e "
        f"nesse caso deixe explícito no texto). Reescreva sem ressuscitar "
        f"'{name}'; trate-o como corpo/lembrança, ou — se ele realmente "
        f"voltou — registre com update_character_status antes de narrar."
    )


def _check_dead_characters_alive(text: str, dead_before: set,
                                 decididos: list[str] | None = None) -> list[str]:
    """
    Detecta quando a narração faz um personagem MORTO agir/falar como vivo.

    Só considera personagens que JÁ estavam mortos ANTES deste turno
    (dead_before) — assim o turno em que o inimigo morre, descrevendo sua
    última ação, não gera falso-positivo.

    `decididos` é quem o Gemini Decision viu agindo como vivo, entre os
    mortos citados (rpg/decisao.py, mortos_vivos). Com ela, é ele quem decide:
    o padrão de texto abaixo perdeu 7 dos 8 casos verdadeiros num teste de 18
    (verbo antes do nome, verbo fora da lista, "alma" em outro sentido). Sem
    ela (sem chave, Decision fora do ar), vale o padrão: nome seguido de um
    verbo de ação, e nada se o texto tiver flashback, sonho, fantasma...
    """
    if not text:
        return []
    mortos = _mortos_de_antes(dead_before)
    if decididos is not None:
        vistos = set(decididos)
        return [_violacao_de_morto(ch["name"].strip()) for ch in mortos
                if ch["name"].strip() in vistos]
    if not mortos or _UNDEAD_CONTEXT_RE.search(text):
        return []

    violations = []
    for ch in mortos:
        name = ch["name"].strip()
        # Nome seguido (até 2 palavras depois) de um verbo de ação/fala.
        pat = re.compile(
            r"\b" + re.escape(name) + r"\b(?:\s+\w+){0,2}\s+(?:" + _LIVING_VERBS + r")\b",
            re.IGNORECASE,
        )
        if pat.search(text):
            violations.append(_violacao_de_morto(name))
    return violations


# Sufixo de mob numerado: spawn_monster cria "Goblin 1", "Goblin 2"… e a
# narração fala "três goblins". Compara-se pela raiz do nome.
_NUMERO_FINAL_RE = re.compile(r"\s+\d+$")


def _mencionado(nome: str, texto: str) -> bool:
    """
    O nome (ou sua raiz, ou o plural dela) aparece no texto?
    Sem acentos e sem caixa, com fronteira de palavra e plural opcional —
    'Bandido' casa com 'bandidos', 'Acólito' com 'acolitos'.
    """
    def _sem_acento(t: str) -> str:
        return t.lower().translate(str.maketrans(
            "áàãâäéèêëíìîïóòõôöúùûüçñ", "aaaaaeeeeiiiiooooouuuucn"))

    alvo = _sem_acento(texto)
    raiz = _NUMERO_FINAL_RE.sub("", nome).strip()
    # "Goblin Batedouro 1" é um dos "dois goblins" da cena: do genérico numerado
    # basta a espécie. A cobrança errada fazia o Mestre refazer a luta inteira.
    especie = raiz.split()[0] if raiz and raiz != nome.strip() and len(raiz.split()[0]) > 3 else ""
    for termo in {nome.strip(), raiz, especie}:
        if not termo:
            continue
        # Casa a expressão inteira e aceita plural na última palavra.
        pat = r"\b" + r"\s+".join(re.escape(p) for p in _sem_acento(termo).split()) \
              + r"(?:e?s)?\b"
        if re.search(pat, alvo):
            return True
    return False


def _check_combatants_offscene(text: str) -> list[str]:
    """
    Combatentes fora do grupo cujo nome não aparece na narração do encontro.

    Só olha quem NÃO é do grupo: o grupo está presente por definição, e a
    narração costuma tratá-lo por "vocês" em vez de nomear cada um.
    """
    cs = memory.campaign.get("combat_state", {}) or {}
    if not cs.get("is_active"):
        return []

    chars = memory.campaign.get("characters", {})
    fora  = []
    for nome in cs.get("initiative_order", []) or []:
        ch = chars.get(memory.char_key(nome))
        if ch and memory.is_party_member(ch):
            continue
        if not _mencionado(nome, text):
            fora.append(nome)

    if not fora:
        return []
    return [
        "Rolou iniciativa para " + ", ".join(f"'{n}'" for n in fora)
        + ", mas a narração não põe " + ("esse NPC" if len(fora) == 1 else "esses NPCs")
        + " na cena. Só entra em combate quem você narrou como presente — "
        "a lista de personagens conhecidos NÃO é o elenco da cena. "
        "Reescreva: ou descreva a chegada " + ("dele" if len(fora) == 1 else "deles")
        + " no encontro, ou refaça roll_initiative() apenas com quem está ali."
    ]


# buy_item entra porque ele chama add_item por dentro: sem isso, comprar
# numa loja era desvio da conferência — a marca ia para a ficha e
# ninguém olhava naquele turno.
_ITEM_TOOLS = {"add_item", "buy_item", "offer_loot"}


def _itens_custom() -> set:
    """(dono, item) de cada item inventado que já está na mesa."""
    from rpg.saque import pile_items_with_flags
    donos = [(ch.get("name", "?"), ch.get("inventario") or [])
             for ch in memory.campaign.get("characters", {}).values()]
    return {(dono, it.get("nome")) for dono, itens in [*donos, ("saque", pile_items_with_flags())]
            for it in itens if isinstance(it, dict) and it.get("custom")}


def _check_itens_inventados(tools_called: set, ja_havia: set | None = None) -> list[str]:
    """
    Item que NÃO existe no SRD e ainda por cima promete efeito mecânico.

    Um item de sabor inventado é bom: é assim que uma campanha ganha cara
    própria. O problema é o inventado que mexe na CONTA — "+3 em tudo", "cura
    5d8 por dia" — porque desequilibra a mesa sem ninguém perceber, e o
    jogador só descobre quando o combate já não oferece risco.

    A marca vem do add_item, que a grava na ficha. Aqui ela vira cobrança:
    ou o mestre troca por um item real do SRD, ou declara por que o dele é
    equilibrado.

    `ja_havia` (_itens_custom antes do turno) não é cobrado outra vez: o item
    do turno 3 refazia a cena de todo turno em que outro item entrasse.
    """
    if not _ITEM_TOOLS.intersection(tools_called):
        return []

    achados, sem_descricao = [], []
    from rpg.saque import pile_items_with_flags
    # O saque aberto conta como um dono: o item inventado é cobrado quando o
    # mestre o põe no chão, não quando o jogador já o pôs na mochila.
    donos = [(ch.get("name", "?"), ch.get("inventario") or [])
             for ch in memory.campaign.get("characters", {}).values()]
    donos.append(("saque", pile_items_with_flags()))
    for nome_dono, inventario in donos:
        for it in inventario:
            if not isinstance(it, dict) or not it.get("custom"):
                continue
            if it.get("balanco_justificado") or (nome_dono, it.get("nome")) in (ja_havia or ()):
                continue
            if it.get("efeito_mecanico"):
                achados.append((nome_dono, it))
            elif it.get("efeito_desconhecido"):
                sem_descricao.append((nome_dono, it))

    if not achados and not sem_descricao:
        return []

    nivel = max((int(((c.get("sheet") or {}).get("nivel", 1)) or 1)
                 for c in memory.campaign.get("characters", {}).values()
                 if memory.is_party_member(c)), default=1)

    violacoes = []
    if sem_descricao:
        soltos = ", ".join(f"'{it.get('nome')}' ({dono})"
                           for dono, it in sem_descricao[:4])
        violacoes.append(
            f"Deu item de nome mágico que não existe no SRD e não disse o que "
            f"ele FAZ: {soltos}. Sem descrição não dá para saber se é "
            f"lembrança de família ou espada +3, e é assim que um item entra "
            f"na campanha sem ninguém pesar. Narre de novo declarando o "
            f"efeito — inclusive 'não faz nada, é sentimental', que é resposta "
            f"válida e encerra o assunto."
        )

    if not achados:
        return violacoes

    nomes = ", ".join(f"'{it.get('nome')}' ({dono})" for dono, it in achados[:4])
    return violacoes + [
        f"Criou item que NÃO existe no SRD de D&D 5e e promete efeito "
        f"mecânico: {nomes}. Item inventado com regra desequilibra a mesa em "
        f"silêncio. Faça UMA das duas coisas e narre de novo: (a) troque por "
        f"um item real do SRD com efeito equivalente, ou (b) mantenha o item "
        f"e declare no texto por que ele é equilibrado para o nível "
        f"{nivel} — efeitos pequenos (+1, 1d4, uma vez por descanso longo) "
        f"em vez de números grandes e sempre ativos."
    ]


def _tem_condicao(ch: dict, radicais: tuple) -> bool:
    """A ficha (ou o status) do personagem já diz isso?"""
    def _norm(t):
        return (t or "").lower()
    s = ch.get("sheet") or {}
    nomes = [_norm(c.get("nome") if isinstance(c, dict) else c) for c in s.get("condicoes") or []]
    nomes.append(_norm(ch.get("status")))
    return any(r in n for n in nomes for r in radicais)


def _fichas() -> list[dict]:
    return [c for c in memory.campaign.get("characters", {}).values()
            if isinstance(c, dict) and c.get("name") and isinstance(c.get("sheet"), dict)]


# Títulos, tratamentos e artigos que vêm antes do nome ("Capitão Varn",
# "Lady Selene", "Irmã Mirela", "O Velho Tom"). Não são o nome: "o capitão"
# na narração pode ser qualquer capitão, e contava como o Varn.
_ANTES_DO_NOME = frozenset("""
    o a os as um uma de da do dos das
    capitao capita sargento tenente comandante general coronel major cabo soldado
    almirante marechal guarda cavaleiro escudeiro
    sir lady lorde lord dama senhor senhora sr sra srta dom dona
    rei rainha principe princesa duque duquesa conde condessa barao baronesa
    marques marquesa imperador imperatriz chefe lider
    mestre mestra irmao irma padre frei madre sacerdote sacerdotisa bispo
    doutor doutora dr dra professor professora sabio sabia
    velho velha jovem tio tia vovo vo avo
""".split())


def _sem_acento_min(t: str) -> str:
    return t.lower().translate(str.maketrans(
        "áàãâäéèêëíìîïóòõôöúùûüçñ", "aaaaaeeeeiiiiooooouuuucn"))


def _nome_de_chamar(nome: str) -> str | None:
    """
    O nome pelo qual a narração chama o personagem: a primeira palavra que
    não é título nem artigo ("Varn" em "Capitão Varn", "Tom" em "O Velho
    Tom"). None quando o nome é só título ("O Velho", "A Rainha").
    """
    for palavra in (nome or "").split():
        p = palavra.strip(".,;:")
        if p and _sem_acento_min(p) not in _ANTES_DO_NOME:
            return p
    return None


def _citado_pelo_nome_de_chamar(nome: str, text: str) -> bool:
    """
    O nome de chamar aparece no texto? Com 4 letras ou mais, como o nome
    inteiro (sem caixa, sem acento, plural). Com 3 ("Nyx", "Kai", "Bel"),
    só escrito como nome: com a mesma maiúscula, palavra inteira. Com 2 ou
    menos, não conta: "Al", "Bo" e "Eu" são palavras demais.
    """
    curto = _nome_de_chamar(nome)
    if not curto or curto == nome.strip():
        return False
    if len(curto) >= 4:
        return _mencionado(curto, text)
    if len(curto) == 3 and curto[0].isupper():
        return bool(re.search(r"\b" + re.escape(curto) + r"\b", text))
    return False


def _citados_no_texto(text: str, chars: list[dict]) -> list[dict]:
    """Quem a narração cita: pelo nome inteiro, ou pelo nome de chamar
    ("Kaelen" por "Kaelen Vane", "Varn" por "Capitão Varn", "Nyx" por "Nyx
    Sombria"). Título sozinho ("o capitão") não cita ninguém."""
    return [c for c in chars if _mencionado(c["name"], text)
            or _citado_pelo_nome_de_chamar(c["name"], text)]


def _check_condicoes_narradas(text: str, tools_called: set,
                              decididas: list[str] | None = None,
                              alvos: dict[str, list[str]] | None = None) -> list[str]:
    """
    Condição narrada como nova ("Lyra adormece", "o guarda fica paralisado")
    que não chegou à ficha.

    `decididas` é o que o Gemini Decision achou na narração (rpg/decisao.py).
    Com ela, quem decide SE houve condição é o Decision, e os padrões de texto
    abaixo nem rodam: eles não pegam paráfrase ("ela já não enxerga nada") e
    cobram negação, sonho e lenda ("Alden não foi enfeitiçado"). Sem ela
    (Decision fora do ar, sem chave do Google, campanha de outro modelo sem
    chave), vale o padrão de texto, como antes.

    `alvos` é a segunda resposta do Decision: quem ficou com cada condição,
    entre os citados (decisao.quem). Sem ela, vale qualquer citado.

    Frase por frase: em cada uma que narra uma condição, olha a ficha dos
    personagens citados nela. Se algum deles já tem a condição (o Mestre
    chamou apply_condition, ou o motor aplicou pela magia), está certo. Se
    nenhum tem, cobra, dizendo quem foi citado; quem recebeu o efeito, o
    Mestre sabe (pode ser a Lyra, não o Estradivarius que conjurou). Frase
    com condição e sem ninguém citado ("ela adormece") cobra só se
    apply_condition não foi chamado no turno.
    """
    if not text:
        return []
    chars = [c for c in _fichas() if not _esta_morto(c.get("status"))]
    descansou = bool(_REST_TOOLS.intersection(tools_called))
    if decididas is not None:
        return _condicoes_decididas(text, tools_called, decididas, chars, descansou, alvos)
    faltando: list[tuple[str, list[str]]] = []
    sem_nome = False
    for frase in _FRASES_RE.split(text):
        achadas = [(nome, radicais) for nome, radicais, padrao in _CONDICAO_NARRADA
                   if padrao.search(frase)]
        if _SONO_NARRADO.search(frase) and not descansou:
            achadas.append(("Inconsciente", _RADICAIS_DO_SONO))
        if descansou:
            achadas = [(n, r) for n, r in achadas if n != "Inconsciente"]
        if not achadas:
            continue
        citados = _citados_no_texto(frase, chars)
        for nome, radicais in dict(achadas).items():
            if not citados:
                sem_nome = sem_nome or nome in _SEM_NOME_COBRA
            elif not any(_tem_condicao(c, radicais) for c in citados):
                faltando.append((nome, " ou ".join(c["name"] for c in citados)))

    return _violacoes_de_condicao(faltando, sem_nome, tools_called)


# Radicais da ficha por condição, para a conferência do Decision.
_RADICAIS_DA_CONDICAO: dict[str, tuple] = {}
for _nome, _radicais, _p, _v in _COND_NARRAVEIS:
    _RADICAIS_DA_CONDICAO.setdefault(_nome, _radicais)


def _condicoes_decididas(text: str, tools_called: set, decididas: list[str],
                         chars: list[dict], descansou: bool,
                         alvos: dict[str, list[str]] | None = None) -> list[str]:
    """
    A conferência com o que o Decision achou.

    Com  (quem ficou com cada condição), a cobrança é de quem ficou:
    com Lyra paralisada e Alden só olhando, o Paralisado no Alden não serve.
    Se o Decision disse que não foi nenhum dos citados ("o goblin", sem o
    nome da ficha no texto), vale o apply_condition do turno em alguém da
    campanha.

    Sem  (a segunda pergunta falhou), conta como certo se alguém
    citado já tem a condição, ou se o Mestre chamou apply_condition neste
    turno e alguém da campanha a tem.
    """
    if descansou:
        decididas = [n for n in decididas if n != "Inconsciente"]
    if not decididas:
        return []
    citados = _citados_no_texto(text, chars)
    por_nome = {c["name"]: c for c in chars}
    aplicou = bool(_CONDITION_TOOLS.intersection(tools_called))
    faltando: list[tuple[str, str]] = []
    sem_nome = False
    for nome in decididas:
        radicais = _RADICAIS_DA_CONDICAO.get(nome, (nome.lower()[:5],))
        quem_ficou = [n for n in (alvos or {}).get(nome) or [] if n in por_nome]
        if quem_ficou:
            sem = [n for n in quem_ficou if not _tem_condicao(por_nome[n], radicais)]
            if sem:
                faltando.append((nome, " e ".join(sem)))
            continue
        if aplicou and any(_tem_condicao(c, radicais) for c in chars):
            continue
        if alvos is not None and nome in alvos:
            sem_nome = True            # o Decision disse: nenhum dos citados
        elif not citados:
            sem_nome = True
        elif not any(_tem_condicao(c, radicais) for c in citados):
            faltando.append((nome, " ou ".join(c["name"] for c in citados)))
    return _violacoes_de_condicao(faltando, sem_nome, tools_called)


def _violacoes_de_condicao(faltando: list[tuple[str, str]], sem_nome: bool,
                           tools_called: set) -> list[str]:
    violacoes = []
    vistos = set()
    for nome, quem in faltando:
        chave = (nome, quem)
        if chave in vistos:
            continue
        vistos.add(chave)
        violacoes.append(
            f"Narrou a condição {nome} ({quem}) e ela NÃO está na ficha: "
            f"para o jogo, ninguém ficou {nome.lower()}. Chame apply_condition(char_name, "
            f"'{nome}', duration_turns) para quem recebeu o efeito (a duração em rodadas: "
            f"1 minuto = 10), ou reescreva sem a condição se ela não pegou."
        )
    if sem_nome and not faltando and not _CONDITION_TOOLS.intersection(tools_called):
        violacoes.append(
            "Narrou aplicação de condição (cego, paralisado, adormecido, etc.) sem chamar "
            "apply_condition(). A condição NÃO foi salva na ficha. Chame "
            "apply_condition(char_name, 'condição') para registrar o efeito mecânico."
        )
    return violacoes


# A pergunta das missões vai num pedido próprio ao Decision, em paralelo com o
# resto da verificação (e com o pedido das condições): não soma tempo ao turno.
_DECISION_EM_PARALELO = ThreadPoolExecutor(max_workers=4, thread_name_prefix="decision")


def _missoes_ativas() -> list[dict]:
    """As missões ativas e os objetivos ainda abertos, DEPOIS das ferramentas do
    turno: o que o Mestre já marcou ou encerrou neste turno nem entra."""
    ativas = []
    for m in (memory.campaign.get("quests") or {}).values():
        if not isinstance(m, dict) or m.get("status", "ativa") != "ativa" or not m.get("titulo"):
            continue
        abertos = [o.get("texto") for o in m.get("objetivos") or []
                   if isinstance(o, dict) and o.get("texto") and not o.get("feito") and not o.get("falhou")]
        ativas.append({"titulo": m["titulo"], "descricao": m.get("descricao") or "",
                       "abertos": abertos})
    return ativas


def _cobrancas_de_missao(resposta: dict | None) -> list[str]:
    """
    O turno mostrou missão nova, objetivo cumprido ou missão terminada, e a
    campanha não registrou (rpg/decisao.py, missoes). Se a missão terminou,
    uma cobrança só, com os objetivos que o turno cumpriu.
    """
    if not resposta:
        return []
    cobrancas = []
    if resposta.get("nova"):
        cobrancas.append(
            "O turno mostra o grupo assumindo uma missão NOVA (aceitou um trabalho, pedido ou "
            "aliança, ou decidiu perseguir um objetivo de várias cenas) que não está entre as "
            "missões registradas. Se for isso, chame add_quest(title, description, objectives, "
            "giver, reward) agora. Se não for uma missão (só uma ação da cena, uma proposta ainda "
            "em discussão, alguém entrando para o grupo), siga sem chamar.")
    terminadas = set(resposta.get("terminadas") or [])
    for titulo in resposta.get("terminadas") or []:
        if rapida.ativa():
            cobrancas.append(
                f"O turno parece encerrar a missão '{titulo}', e para o sistema ela continua. Se o "
                f"objetivo da etapa de agora se cumpriu, chame update_quest_objective('{titulo}', "
                f"'{(rapida._aberto() or {}).get('texto', '')}') (com done=False se ele se perdeu, mas a "
                f"história ainda segue); se o grupo perdeu de vez, "
                f"complete_quest('{titulo}', 'falhou', como). Se nada disso aconteceu, deixe claro na "
                f"narração que a missão continua.")
            continue
        feitos = (resposta.get("cumpridos") or {}).get(titulo) or []
        extra = (f" Marque também os objetivos que o turno cumpriu: "
                 + "; ".join(f"'{o}'" for o in feitos) + ".") if feitos else ""
        cobrancas.append(
            f"O turno mostra que a missão '{titulo}' TERMINOU, e ela continua ativa na campanha. "
            f"Chame complete_quest('{titulo}', outcome, notes) com 'concluida', 'falhou' ou "
            f"'abandonada' e, se concluída, entregue a recompensa combinada.{extra} Se a missão "
            f"não terminou, deixe isso claro na narração.")
    for titulo, feitos in (resposta.get("cumpridos") or {}).items():
        if titulo in terminadas:
            continue
        for objetivo in feitos:
            cobrancas.append(
                f"O turno mostra cumprido o objetivo '{objetivo}', da missão '{titulo}', e ele "
                f"continua aberto. Chame update_quest_objective('{titulo}', '{objetivo}'), ou deixe "
                f"claro na narração que ele ainda não foi cumprido.")
    return cobrancas


# O que mexe na mochila ou na bolsa. Se alguma rodou no turno, o Mestre está
# registrando, e não se pergunta se algo mudou de mão.
_FERRAMENTAS_DA_BOLSA = {"add_item", "give_item", "remove_item", "modify_currency", "buy_item",
                         "sell_item", "offer_loot", "use_magic_item"}
# As telas em que o motor já moveu os itens antes de o Mestre narrar.
_TELAS_QUE_RESOLVEM = ("[SAQUE", "[COMPRAS", "[COMBATE", "[DESCANSO", "[MISSÕES", "[NÍVEL")

_COBRANCA_TROCA = (
    "A narração mostra um item ou dinheiro mudando de mão, e nada mudou na mochila nem na bolsa "
    "de ninguém. Registre agora, com o nome que a narração usa: add_item(quem, item, quantidade, "
    "descrição) para o que o grupo recebeu; modify_currency(quem, moeda, valor) para o que recebeu "
    "(positivo) ou pagou (negativo); give_item(de, para, item) entre companheiros; remove_item(quem, "
    "item) para o que entregou a alguém de fora. Objeto de enfeite ou lembrança também entra: diga na "
    "descrição que não tem efeito. Se nada mudou de dono neste turno, siga sem chamar."
)


def _perguntas_de_lugar(lugar_antes: str | None) -> dict:
    """
    Os lugares a conferir com a narração: o registrado agora e, se ele mudou no
    turno, o de antes. Um dentro do outro (a floresta e o corredor dela) não
    entra: a narração não tem como mostrar o grupo "fora" do lugar maior.
    """
    from rpg import locais as _locais
    agora = _locais.nome_canonico(memory.campaign.get("current_location") or "")
    antes = _locais.nome_canonico(lugar_antes or "")
    onde = {"agora": (agora, _locais.pai_de(agora))} if agora else {}
    if (agora and antes and _lugar_mudou(lugar_antes)
            and not _locais.esta_dentro(agora, antes) and not _locais.esta_dentro(antes, agora)):
        onde["antes"] = (antes, _locais.pai_de(antes))
    return onde


def _cobranca_do_lugar(resposta: dict, lugar_antes: str) -> str:
    """A cobrança de lugar deste turno, ou "". Uma só: as três dizem o mesmo
    conserto, e duas juntas mandariam o Mestre para lados opostos."""
    agora = memory.campaign.get("current_location") or ""
    fora = resposta.get("fora") or {}
    if not _lugar_mudou(lugar_antes):
        if resposta.get("lugar"):
            return _cobranca_de_lugar(lugar_antes)
    elif not fora.get("agora") and "antes" in fora and not fora["antes"] and not resposta.get("lugar"):
        return (
            f"O lugar atual da campanha passou de '{lugar_antes}' para '{agora}' neste turno, e a "
            f"narração não mostra o grupo saindo de '{lugar_antes}'. Se '{agora}' só foi citado ou "
            f"registrado no mapa, chame update_world_state(current_location='{lugar_antes}'). Se o grupo "
            f"foi mesmo para '{agora}', siga sem chamar e deixe a chegada clara na narração."
        )
    if fora.get("agora"):
        return (
            f"A campanha registra o grupo em '{agora}', e a narração mostra o grupo em outro lugar. "
            f"Chame update_world_state(current_location=...) com o nome do lugar onde o grupo está "
            f"agora (e save_location, se ele ainda não estiver registrado). Se o grupo está em "
            f"'{agora}', siga sem chamar."
        )
    return ""


def _pessoas_a_conferir(text: str, mensagem_jogador: str) -> list[str]:
    """Os de fora do grupo citados na narração. Na luta não se pergunta: quem
    o relato do combate cita estava nele."""
    if ((mensagem_jogador or "").lstrip().startswith("[COMBATE")
            or (memory.campaign.get("combat_state") or {}).get("is_active")):
        return []
    return epilogo.pessoas_citadas(text or "")


def _vivos_a_conferir(pessoas: list[str], sem_nome: dict | None = None) -> list[str]:
    """Quem pode ter morrido na cena: os caídos que ela cita só pela espécie
    (_sem_nome_a_conferir) e, dos citados, os que a campanha tem como vivos."""
    chars = memory.campaign.get("characters") or {}
    return list(sem_nome or {}) + [
        n for n in pessoas if not _esta_morto((chars.get(memory.char_key(n)) or {}).get("status"))]


def _sem_nome_a_conferir(text: str, mensagem_jogador: str) -> dict:
    """{nome: como a cena o chama}, fora da luta: "o batedor" é o Goblin
    Batedor 1, preso, e foi executado sem que a narração dissesse o nome."""
    if ((mensagem_jogador or "").lstrip().startswith("[COMBATE")
            or (memory.campaign.get("combat_state") or {}).get("is_active")):
        return {}
    return epilogo.citados_sem_nome(text or "", mensagem_jogador or "")


def _morto_confundido(nome: str, text: str) -> bool:
    """"O batedor" fala, e o Goblin Batedor 2 está morto: quem fala é o 1, que
    está vivo. Só pelo nome inteiro o morto numerado é cobrado."""
    if not _NUMERO_FINAL_RE.search(nome.strip()) or re.search(rf"\b{re.escape(nome.strip())}\b", text, re.I):
        return False
    from rpg.fichas import chave_do_tipo
    return bool(epilogo._vivos_da_especie(chave_do_tipo(nome)))


def _registrar_mortes(registro: dict, nomes: list[str]) -> None:
    """Quem a narração matou e o Mestre não registrou."""
    for nome in nomes:
        if epilogo.registrar_morte(nome):
            _dbg(f"  [DECISION] {nome} morreu na cena: status 'morto'")
            registro["avisos"] = list(registro.get("avisos") or []) + [f"{nome} morreu."]


def _registrar_presentes(registro: dict, text: str, presentes: dict, mortos_antes: set,
                         lugar_antes: str | None) -> None:
    """
    O que fazer com quem está na cena e quem só foi citado:
      • o acontecimento do turno fica só com quem estava (quem morreu neste
        turno estava, mesmo que a narração já o mostre calado);
      • quem está com o grupo passa a ter o paradeiro do grupo: o jogador
        teve de pedir "nyx não está aqui, traga ela para cá". Só se o grupo
        não mudou de lugar no turno (o intendente que se despede no portão não
        foi para a floresta), e nunca o dono de loja, que volta ao balcão.
    """
    from rpg import locais as _locais
    fichas = {c["name"]: c for c in memory.campaign.get("characters", {}).values()
              if isinstance(c, dict) and c.get("name")}
    morreu_agora = {n for n, c in fichas.items()
                    if _esta_morto(c.get("status")) and n.lower().strip() not in (mortos_antes or set())}
    ausentes = {n for n, esta in presentes.items() if not esta} - morreu_agora
    if ausentes:
        epilogo.tirar_ausentes(registro.get("criados") or [], text, ausentes)

    aqui = _locais.nome_canonico(memory.campaign.get("current_location") or "")
    if not aqui or lugar_antes is None or _lugar_mudou(lugar_antes):
        return
    donos = {_locais.norm(l.get("dono")) for l in (memory.campaign.get("lojas") or {}).values()
             if isinstance(l, dict) and l.get("dono")}
    for nome, esta in presentes.items():
        ch = fichas.get(nome)
        if not (esta and ch) or _esta_morto(ch.get("status")):
            continue
        if any(d in _locais.norm(nome) for d in donos):
            continue
        dele = ch.get("local") or ""
        if dele and (_locais.esta_dentro(dele, aqui) or _locais.esta_dentro(aqui, dele)):
            continue
        ch["local"] = aqui
        _dbg(f"  [DECISION] {nome} está com o grupo: paradeiro '{dele or '—'}' → '{aqui}'")


def _perguntar_repetidos(quantos_antes: int, chave_google: str) -> list[tuple]:
    """Dispara, sem esperar, a pergunta de cada acontecimento registrado neste
    turno: [(novo, os anteriores, futuro)]."""
    eventos = memory.campaign.get("events") or []
    antigos = [e for e in eventos[:quantos_antes] if isinstance(e, dict) and e.get("summary")]
    if not (chave_google and antigos):
        return []
    return [(novo, antigos, _DECISION_EM_PARALELO.submit(
                decisao.repetido, novo["summary"], chave_google, [e["summary"] for e in antigos]))
            for novo in eventos[quantos_antes:][:2] if isinstance(novo, dict) and novo.get("summary")]


def _juntar_repetidos(pedidos: list[tuple], registro: dict) -> None:
    """O acontecimento que repete um já registrado se junta a ele, e o aviso
    "Na linha do tempo" dele não vai para o chat."""
    from rpg.tools import juntar_evento
    for novo, antigos, futuro in pedidos:
        try:
            qual = futuro.result(timeout=decisao.PRAZO + 1)
        except Exception:
            qual = None
        if qual is None or qual < 0:
            continue
        if juntar_evento(novo, antigos[qual]):
            _dbg(f"  [DECISION] acontecimento repetido: '{_short(novo['summary'], 80)}' já é o "
                 f"#{antigos[qual].get('index', '?')}")
            registro["avisos"] = [a for a in registro.get("avisos") or []
                                  if a != f"Na linha do tempo: {novo['summary']}"]


def _ultima_fala_do_mestre() -> str:
    """A narração do turno anterior: a deste ainda não entrou na conversa."""
    return next((m.get("text") or "" for m in reversed(memory.campaign.get("conversation_history") or [])
                 if isinstance(m, dict) and m.get("role") != "user"), "")


def _desfazer_marcados(futuro) -> list[str]:
    """Desfaz os objetivos da missão rápida que a cena desmente e os devolve."""
    try:
        cedo = futuro.result(timeout=decisao.PRAZO + 1)
    except Exception:
        cedo = None
    _dbg("  [DECISION] objetivo marcado: " + ("sem resposta; a marca vale" if cedo is None
                                               else f"cedo demais: {cedo or 'nenhum'}"))
    return [o for o in cedo or [] if rapida.desmarcar(o)]


def _perdidos(desfeitos: list[str], mensagem_jogador: str, text: str, chave_google: str) -> list[str]:
    """
    Dos objetivos que a cena desmente, os que ela mostra PERDIDOS: ficam como
    não cumpridos e a etapa seguinte abre, sem refazer a cena. "Entrar sem
    alertar o gado", com o gado já em cima deles: desfazer a marca era certo, e
    deixava a missão parada num objetivo impossível.
    """
    achados = []
    for objetivo in desfeitos:
        r = decisao.etapa(mensagem_jogador, text, _ultima_fala_do_mestre(), chave_google,
                          rapida.estado().get("titulo", ""), objetivo)
        if r and r["perdido"] and rapida.nao_cumprido(objetivo):
            achados.append(objetivo)
    if achados:
        _dbg(f"  [DECISION] objetivo perdido, a etapa seguinte abriu: {achados}")
    return achados


def _cobranca_do_perdido(objetivo: str) -> str:
    t = rapida.estado()["titulo"]
    return (
        f"A cena mostra que o objetivo '{objetivo}' não dá mais para cumprir como está escrito: o momento dele "
        f"passou. Chame update_quest_objective('{t}', '{objetivo}', done=False), e a história segue para a etapa "
        f"seguinte com o peso disso (ou complete_quest('{t}', 'falhou', como), se a missão acabou aí). Se ainda "
        f"dá para cumprir, deixe claro na narração como.")


def _cobranca_do_marcado(objetivo: str) -> str:
    return (
        f"Você marcou o objetivo '{objetivo}' como cumprido, e a cena não mostra isso acontecendo. A marca foi "
        f"DESFEITA e a etapa continua a mesma. Reescreva a resposta com o objetivo ainda em aberto, sem "
        f"adiantar a etapa seguinte. Se ele se cumpriu mesmo nesta cena, mostre isso com clareza na narração e "
        f"chame update_quest_objective de novo. Se ele não dá mais para cumprir, chame-a com done=False: a "
        f"história segue para a etapa seguinte.")


def _verify_agent_response(
    text: str,
    tools_called: set,
    combat_was_active: bool,
    dead_before: set | None = None,
    chave_google: str = "",
    mensagem_jogador: str = "",
    juizo: dict | None = None,
    lugar_antes: str | None = None,
    itens_antes: set | None = None,
) -> list[str]:
    """
    As verificações da resposta do agente. As que valem em qualquer gênero
    ficam aqui, com o Gemini Decision quando há chave do Google:
      • morto agindo como vivo (_check_dead_characters_alive); se o Decision
        não responder, vale o padrão de texto;
      • missão nova, objetivo cumprido ou missão terminada que a campanha
        não registrou; se o Decision não responder, não há cobrança de
        missão (não existe padrão de texto para isso);
      • troca de lugar que a campanha não registrou: o grupo foi para outro
        lugar e o current_location é o mesmo de antes do turno
        (`lugar_antes`; None não pergunta). Também só com o Decision;
      • lugar registrado que a narração desmente, nos dois sentidos: o grupo
        está fora dele, ou ele mudou sem o grupo ter saído do de antes;
      • item ou dinheiro que mudou de mão sem ferramenta (só nas campanhas
        com fichas de D&D, que são as que têm mochila e bolsa).
    E, nas regras de D&D, o teste de habilidade decidido pela narração sem
    dado, no mesmo pedido das missões; sem resposta, vale o padrão de texto
    (_check_teste_narrado).
    As demais estão em _verificacoes_da_resposta. Os pedidos ao Decision
    correm em paralelo com elas e entre si.

    Em `juizo` fica o que o Decision julgou dos mortos citados ({"texto",
    "mortos_julgados": {nome: age como vivo?}}): o aviso da barra lateral
    (validator) usa o mesmo julgamento em vez de perguntar de novo. E
    "presentes" ({nome: está na cena?}), para _registrar_presentes.
    """
    # Só os pedidos HTTP vão para outras threads; a campanha é lida aqui.
    futuro = futuro_mortos = futuro_marcados = futuro_etapa = None
    # Missão rápida: o objetivo marcado neste turno aconteceu mesmo na cena?
    marcados = rapida.marcados_no_turno() if chave_google else []
    if marcados:
        futuro_marcados = _DECISION_EM_PARALELO.submit(
            decisao.marcados_cedo, mensagem_jogador, text, _ultima_fala_do_mestre(), chave_google,
            rapida.estado()["titulo"], marcados)
    # Nada marcado: o objetivo já se cumpriu, ou se perdeu?
    da_etapa = ((rapida._aberto() or {}).get("texto", "")
                if chave_google and rapida.ativa() and not marcados else "")
    if da_etapa:
        futuro_etapa = _DECISION_EM_PARALELO.submit(
            decisao.etapa, mensagem_jogador, text, _ultima_fala_do_mestre(), chave_google,
            rapida.estado()["titulo"], da_etapa)
    mortos = ([c for c in _citados_no_texto(text or "", _mortos_de_antes(dead_before or set()))
               if not _morto_confundido(c["name"], text or "")]
              if chave_google else [])
    if mortos:
        futuro_mortos = _DECISION_EM_PARALELO.submit(
            decisao.mortos_vivos, text, chave_google, [c["name"].strip() for c in mortos])
    # Missão nova só é perguntada se o Mestre não chamou add_quest no turno:
    # se chamou, ela já está na lista e não há o que cobrar. O teste de
    # habilidade, só nas regras de D&D e se nenhuma ferramenta de dado rodou.
    ativas = _missoes_ativas() if chave_google else []
    nova = bool(chave_google) and "add_quest" not in tools_called and not rapida.ativa()
    teste = (bool(chave_google) and memory.campaign.get("dnd_mode", False)
             and not _CHECK_TOOLS.intersection(tools_called))
    # Se o grupo foi para outro lugar. Com o lugar igual ao de antes, "sim" é a
    # troca que faltou registrar; com ele mudado, "não" é o sinal de que o
    # registro andou sem a história.
    onde = _perguntas_de_lugar(lugar_antes) if chave_google and lugar_antes is not None else {}
    lugar = (bool(chave_google) and lugar_antes is not None
             and (not _lugar_mudou(lugar_antes) or "antes" in onde))
    troca = (bool(chave_google) and _campanha_usa_dnd(memory.campaign)
             and not _FERRAMENTAS_DA_BOLSA.intersection(tools_called)
             and not combat_was_active
             and not (memory.campaign.get("combat_state") or {}).get("is_active")
             and not (mensagem_jogador or "").lstrip().startswith(_TELAS_QUE_RESOLVEM))
    pessoas = _pessoas_a_conferir(text, mensagem_jogador) if chave_google else []
    sem_nome = _sem_nome_a_conferir(text, mensagem_jogador) if chave_google else {}
    if ativas or nova or teste or lugar or troca or onde or pessoas or sem_nome:
        futuro = _DECISION_EM_PARALELO.submit(
            decisao.missoes, mensagem_jogador, text, chave_google, ativas,
            nova=nova, teste=teste, lugar=lugar, troca=troca, onde=onde, pessoas=pessoas,
            vivos=_vivos_a_conferir(pessoas, sem_nome), como=sem_nome)
    violations = _verificacoes_da_resposta(text, tools_called, combat_was_active,
                                           dead_before, chave_google,
                                           teste_pelo_decision=teste, itens_antes=itens_antes)

    decididos = None
    if futuro_mortos is not None:
        try:
            decididos = futuro_mortos.result(timeout=decisao.PRAZO + 1)
        except Exception:
            decididos = None
        _dbg(f"  [DECISION] mortos agindo: {decididos}" if decididos is not None
             else "  [DECISION] mortos agindo: sem resposta; vale o padrão de texto")
    if juizo is not None:
        vistos = set(decididos or ())
        juizo["texto"] = text
        juizo["mortos_julgados"] = (
            {c["name"].strip(): c["name"].strip() in vistos for c in mortos}
            if decididos is not None else {})
    violations[:0] = _check_dead_characters_alive(text, dead_before or set(), decididos)
    desfeitos = _desfazer_marcados(futuro_marcados) if futuro_marcados is not None else []
    perdidos = _perdidos(desfeitos, mensagem_jogador, text, chave_google) if desfeitos else []
    violations.extend(_cobranca_do_marcado(o) for o in desfeitos if o not in perdidos)
    resposta = None
    if futuro is not None:
        inicio = time.monotonic()
        try:
            resposta = futuro.result(timeout=decisao.PRAZO + 1)
        except Exception:
            resposta = None
        dur = time.monotonic() - inicio
        if resposta is None:
            _dbg(f"  [DECISION] turno: sem resposta (esperou mais {dur:.2f} s); sem cobrança de "
                 f"missão" + (", de item nem de lugar" if lugar or onde or troca else "")
                 + ("; teste pelo padrão de texto" if teste else ""))
            if teste:
                violations.extend(_check_teste_narrado(text))
        else:
            _dbg(f"  [DECISION] turno: {resposta}")
            if resposta.get("teste"):
                violations.append(_COBRANCA_TESTE_DECIDIDO)
            if resposta.get("troca"):
                violations.append(_COBRANCA_TROCA)
            do_lugar = _cobranca_do_lugar(resposta, lugar_antes) if lugar_antes is not None else ""
            if do_lugar:
                violations.append(do_lugar)
            if juizo is not None:
                juizo["presentes"] = resposta.get("presentes") or {}
                juizo["morreram"] = resposta.get("morreram") or []
        # Com a marca desfeita, o que se perguntou da missão foi com a etapa errada.
        if not desfeitos:
            violations.extend(_cobrancas_de_missao(resposta))
    if rapida.ativa() and not desfeitos:
        violations.extend(_cobranca_da_etapa(futuro_etapa, da_etapa, resposta))
    return violations


def _cobranca_da_etapa(futuro, objetivo: str, resposta: dict | None) -> list[str]:
    """A cobrança da etapa de agora da missão rápida: cumprida, perdida ou
    passada do tempo. Uma só, e nenhuma se a pergunta geral já cobrou a missão."""
    da_etapa = None
    if futuro is not None:
        try:
            da_etapa = futuro.result(timeout=decisao.PRAZO + 1)
        except Exception:
            da_etapa = None
        _dbg(f"  [DECISION] etapa da missão ('{_short(objetivo, 60)}'): {da_etapa or 'sem resposta'}")
    if resposta and (resposta.get("cumpridos") or resposta.get("terminadas")):
        return []
    if (da_etapa or {}).get("cumprido"):
        return _cobrancas_de_missao({"cumpridos": {rapida.estado()["titulo"]: [objetivo]}})
    if (da_etapa or {}).get("perdido"):
        return [_cobranca_do_perdido(objetivo)]
    if (memory.campaign.get("combat_state") or {}).get("is_active"):
        return []
    atraso = rapida.cobranca_do_ritmo()
    return [atraso] if atraso else []


def _lugar_mudou(lugar_antes: str) -> bool:
    """O current_location de agora é outro que o de antes do turno (sem contar
    caixa, acento e espaço)."""
    from rpg import locais as _locais
    return _locais.norm(memory.campaign.get("current_location") or "") != _locais.norm(lugar_antes)


def _cobranca_de_lugar(lugar_antes: str) -> str:
    """A narração levou o grupo para outro lugar e o lugar da campanha ficou o
    de antes. Branda: se o grupo não saiu, o Mestre segue sem chamar."""
    atual = f"'{lugar_antes}'" if lugar_antes.strip() else "nenhum lugar"
    return (
        f"A narração levou o grupo para outro lugar (chegou a um lugar novo, saiu para a rua ou "
        f"partiu em viagem), e o lugar atual da campanha continua {atual}. Chame "
        f"update_world_state(current_location=...) com o nome do lugar onde o grupo está agora, "
        f"o mesmo nome que a narração usa (e save_location, se o lugar ainda não estiver "
        f"registrado). Se o grupo continua em {atual}, siga sem chamar."
    )


def _check_dado_ignorado(mensagem: str, pedido: dict | None, tools_called: set) -> list[str]:
    """O Mestre pediu o d20, o jogador rolou, e a resposta saiu sem a conta: um
    9 com +5 na ficha foi narrado como fracasso contra CD 14."""
    if not pedido or not dado.rolado(mensagem) or _CHECK_TOOLS.union(dado.RESOLVEM) & set(tools_called):
        return []
    puro = dado.rolado(mensagem)[0]
    return [f"Você pediu o d20, o jogador rolou {puro}, e a resposta decidiu sem fazer a conta: faltam os "
            f"modificadores da ficha. Chame make_skill_check (ou social_check, se for conversa) com "
            f"player_roll={puro} e reescreva a cena com o que a ferramenta disser."]


def _check_teste_narrado(text: str) -> list[str]:
    """O padrão de texto do teste narrado sem dado: o Mestre cita o teste ("teste
    de Força", "CD 15") e não pede o d20. Só pega quando ele escreve o nome do
    teste; é o que vale quando o Gemini Decision não responde."""
    if _CHECK_NARRADO_RE.search(text) and not _PEDIU_O_DADO_RE.search(text):
        return [
            "Narrou um teste de habilidade (ou citou uma CD) e não rolou nada: "
            "chame make_skill_check(char_name, attribute, difficulty) — ou "
            "social_check() quando for conversa. Se o teste é de um personagem "
            "do jogador, PEÇA o d20 a ele e espere a resposta. O dado decide o "
            "resultado, nunca a narração."
        ]
    return []


_COBRANCA_TESTE_DECIDIDO = (
    "A narração decidiu, sem dado, se deu certo ou errado uma ação de resultado incerto "
    "(procurar, forçar, escalar, esconder-se, competir, convencer ou pechinchar com quem "
    "podia recusar...), e nenhuma ferramenta de teste foi chamada. Se o teste é de um "
    "personagem do jogador, PEÇA o d20 a ele e pare a narração antes do resultado; se é "
    "de um NPC, chame make_skill_check (ou social_check numa conversa) e narre o que o "
    "dado der. Se a ação não tinha chance real de falhar, deixe isso claro e siga."
)


def _verificacoes_da_resposta(
    text: str,
    tools_called: set,
    combat_was_active: bool,
    dead_before: set | None = None,
    chave_google: str = "",
    teste_pelo_decision: bool = False,
    itens_antes: set | None = None,
) -> list[str]:
    """
    Verifica violações na resposta do agente e retorna uma lista de descrições.

    Checagens mecânicas (HP, dados, combate, XP): só em dnd_mode=True. A
    coerência de verdade (morto agindo como vivo) e as missões valem em
    qualquer estilo e ficam em _verify_agent_response.
    """
    violations = []

    if not memory.campaign.get("dnd_mode", False):
        return violations

    # 1. Início de combate sem roll_initiative
    if (not combat_was_active
            and not _INIT_TOOLS.intersection(tools_called)
            and _COMBAT_START_RE.search(text)):
        violations.append(
            "Narrou início de combate ('rodada 1', 'iniciativa rolada', etc.) "
            "sem chamar roll_initiative(). Chame a ferramenta com TODOS os participantes."
        )

    # 1b. Combatente que a narração nunca mencionou.
    #     Não existe registro de quem está fisicamente na cena, então o único
    #     sinal disponível é a própria narração: se o mestre pôs alguém na
    #     iniciativa sem tê-lo colocado na cena, ele veio da lista de
    #     personagens conhecidos, não do encontro. Foi assim que NPCs de outros
    #     pontos da história apareceram no meio da luta.
    if _INIT_TOOLS.intersection(tools_called):
        violations.extend(_check_combatants_offscene(text))

    # 1c. Item inventado que mexe na regra.
    violations.extend(_check_itens_inventados(tools_called, itens_antes))

    # 2. HP modificado narrativamente
    if (not _HP_TOOLS.intersection(tools_called)
            and _HP_CHANGE_RE.search(text)):
        violations.append(
            "Modificou HP narrativamente (ex: '15 → 9', 'perdeu 6 PV') "
            "sem chamar modify_hp(). "
            "NUNCA escreva variações de HP — deixe a ferramenta calcular."
        )

    # 3. Resultado de ataque com a luta em andamento (só durante combate ativo).
    # O combate é jogado na tela tática: o Mestre não narra golpe antes de
    # [COMBATE RESOLVIDO NA TELA TÁTICA]. Fora de combate, "acertou" pode
    # descrever ações não-mecânicas (ex: abrir fechadura).
    if (combat_was_active
            and not _ATCK_TOOLS.intersection(tools_called)
            and _ATTACK_RESULT_RE.search(text)):
        violations.append(
            "Narrou resultado de ataque ('acertou', 'errou o golpe') com a luta em andamento. "
            "O combate é jogado na tela tática: não narre golpes até chegar "
            "[COMBATE RESOLVIDO NA TELA TÁTICA]. O dado decide — não a narrativa."
        )

    # 3b. Teste narrado e nunca rolado; e teste devolvido ao jogador.
    #     Pedir o d20 ao jogador e esperar é o fluxo certo (ele responde com
    #     "[DADO DO JOGADOR …] rolei X"): só conta como violação quando o
    #     mestre cita o teste, não rola NADA e nem pede o dado. Com a pergunta
    #     do teste feita ao Gemini Decision, o "narrou sem rolar" fica com ele
    #     (_verify_agent_response) e o padrão de texto só volta se ele não
    #     responder.
    if not _CHECK_TOOLS.intersection(tools_called):
        if not teste_pelo_decision:
            violations.extend(_check_teste_narrado(text))
        if _CHECK_DEVOLVIDO_RE.search(text):
            violations.append(
                "Ofereceu ao jogador narrar o resultado em vez de rolar. Essa "
                "escolha não existe: o teste é resolvido no dado. Peça o d20 (ou "
                "chame make_skill_check para um NPC) e narre o que a ferramenta "
                "devolver."
            )

    # 4. Mana modificada narrativamente
    if (not _MANA_TOOLS.intersection(tools_called)
            and _MANA_CHANGE_RE.search(text)):
        violations.append(
            "Modificou mana narrativamente sem chamar modify_mana()."
        )

    # 5. Magia/habilidade narrada como aprendida sem learn_spell() ou learn_ability()
    if (not _LEARN_TOOLS.intersection(tools_called)
            and _SPELL_LEARNED_RE.search(text)):
        violations.append(
            "Narrou que um personagem aprendeu uma magia ou habilidade "
            "sem chamar learn_spell() ou learn_ability(). "
            "A magia NÃO foi adicionada à ficha. "
            "Chame learn_spell(char_name, spell_name) agora para registrar corretamente."
        )

    # 6. Condição narrada que não está na ficha de ninguém citado. O Gemini
    #    Decision decide se a narração pôs condição em alguém; se ele não
    #    responder a tempo, valem os padrões de texto (rpg/decisao.py).
    #    Quando ele acha alguma, uma segunda pergunta diz QUEM, entre os
    #    personagens citados (decisao.quem).
    decididas, alvos = None, None
    if chave_google:
        decididas, dur = decisao.julgar(text, chave_google)
        if decididas is None:
            _dbg(f"  [DECISION] sem resposta em {dur:.2f} s; condições pelos padrões de texto")
        else:
            _dbg(f"  [DECISION] {dur:.2f} s; condições narradas: {decididas or 'nenhuma'}")
        if decididas:
            para_quem = [n for n in decididas
                         if not (n == "Inconsciente" and _REST_TOOLS.intersection(tools_called))]
            nomes = [c["name"] for c in _citados_no_texto(text, _fichas()) if not _esta_morto(c.get("status"))]
            if para_quem:
                inicio = time.monotonic()
                alvos = decisao.quem(text, chave_google, para_quem, nomes)
                dur = time.monotonic() - inicio
                if alvos is None:
                    _dbg(f"  [DECISION] quem: sem resposta em {dur:.2f} s; vale qualquer citado")
                else:
                    _dbg(f"  [DECISION] quem: {dur:.2f} s; {alvos}")
    violations.extend(_check_condicoes_narradas(text, tools_called, decididas, alvos))

    # 7. end_combat() sem grant_xp() — SÓ é violação numa VITÓRIA.
    #    Numa DERROTA (grupo todo caído/inconsciente/fugiu) não há XP a
    #    conceder — perder uma luta não dá XP. Vitória = alguém do grupo
    #    ainda de pé quando o combate terminou.
    if ("end_combat" in tools_called and not _XP_TOOLS.intersection(tools_called)):
        _DOWNED = {"morto", "inconsciente", "estabilizado", "fugiu",
                   "exilado", "dormindo"}
        party_members = [
            c for c in memory.campaign.get("characters", {}).values()
            if memory.is_party_member(c)
        ]
        party_standing = [
            c["name"] for c in party_members
            if (c.get("status") or "").lower() not in _DOWNED
        ]
        if party_standing:
            # Vitória: cobra XP para todo o grupo que não morreu/fugiu.
            recv = [
                c["name"] for c in party_members
                if (c.get("status") or "").lower() not in ("morto", "fugiu")
            ]
            names = ", ".join(recv or party_standing)
            violations.append(
                f"Encerrou o combate (vitória) com end_combat() mas não chamou "
                f"grant_xp() para o grupo. "
                f"Chame grant_xp() para CADA personagem jogável: {names}. "
                f"Use o XP adequado ao inimigo derrotado (25–2000 XP conforme a tabela)."
            )

    # 8. Vitória não encerrada: combate ATIVO, nenhum inimigo vivo restante,
    #    mas o agente não chamou end_combat() neste turno.
    if "end_combat" not in tools_called:
        cs = memory.campaign.get("combat_state", {})
        if cs.get("is_active") and cs.get("initiative_order"):
            _DEFEATED = {"morto", "inconsciente", "estabilizado", "fugiu", "exilado"}
            chars = memory.campaign.get("characters", {})
            enemies_alive, allies_alive = [], []
            for nome in cs.get("initiative_order", []):
                ch = chars.get(memory.char_key(nome))
                if not ch:
                    continue
                status = (ch.get("status") or "").lower()
                if status in _DEFEATED:
                    continue
                if memory.is_party_member(ch):
                    allies_alive.append(ch.get("name", nome))
                else:
                    enemies_alive.append(ch.get("name", nome))
            # Vitória = nenhum inimigo vivo, mas o grupo ainda de pé.
            if not enemies_alive and allies_alive:
                violations.append(
                    "O combate ainda está ATIVO, mas TODOS os inimigos foram "
                    "derrotados. Encerre a luta agora: chame end_combat() e, em "
                    "seguida, grant_xp() para CADA personagem do grupo "
                    f"({', '.join(allies_alive)}) com o XP do(s) inimigo(s) vencido(s)."
                )

    return violations


def _check_all_level_ups() -> list[str]:
    """
    Safety net: verifica TODOS os personagens do grupo após cada resposta.
    Se algum tiver XP >= threshold mas o LLM não chamou grant_xp,
    aplica o level up programaticamente e retorna lista de nomes que subiram.

    Chamado no handler 'done' do SSE loop, antes de salvar.
    Não duplica work — grant_xp() já aplica level up internamente.
    Esta função garante que nenhum level up seja perdido por falha do LLM.
    """
    from rpg.tools_dnd import XP_THRESHOLDS, _proficiency_bonus, _apply_class_features, CLASS_DATA, _max_mana_for
    import random

    if not memory.campaign.get("dnd_mode", False):
        return []

    leveled = []

    for key, char in memory.campaign.get("characters", {}).items():
        # Definição canônica de grupo (memory.is_party_member): party_member,
        # protagonista ou em campaign["party"]. Antes dependia só de
        # campaign["party"] e PULAVA o protagonista criado via ficha D&D.
        if not memory.is_party_member(char):
            continue
        sheet = char.get("sheet")
        if not sheet:
            continue

        nivel_atual = sheet.get("nivel", 1)
        xp_atual    = sheet.get("xp", 0)

        if nivel_atual >= 20:
            continue
        if xp_atual < XP_THRESHOLDS[nivel_atual]:
            continue

        # XP suficiente mas o nível não foi incrementado — aplica agora
        while sheet.get("nivel", 1) < 20 and sheet.get("xp", 0) >= XP_THRESHOLDS[sheet.get("nivel", 1)]:
            sheet["nivel"]       += 1
            sheet["proficiencia"] = _proficiency_bonus(sheet["nivel"])

            info    = CLASS_DATA.get(sheet.get("classe", "").lower(), {"hit_die": 8, "mana_per_level": 0, "mana_stat": None})
            con_mod = (sheet.get("constituicao", 10) - 10) // 2
            hp_gain = max(1, random.randint(1, info["hit_die"]) + con_mod)
            sheet["vida_max"]   += hp_gain
            sheet["vida_atual"] += hp_gain

            # Mana pela tabela Spell Points do DMG (igual ao grant_xp e ao
            # wizard de criação) — NÃO usar mana_per_level (fórmula legada).
            novo_mana_max = _max_mana_for(sheet.get("classe", ""), sheet["nivel"])
            if novo_mana_max != sheet.get("mana_max", 0):
                sheet["mana_max"]   = novo_mana_max
                sheet["mana_atual"] = novo_mana_max

            sheet["xp_proximo"] = XP_THRESHOLDS[sheet["nivel"]] if sheet["nivel"] < 20 else sheet["xp"]
            _apply_class_features(char, sheet, sheet["nivel"])
            leveled.append(f"{char.get('name', key)} → Nível {sheet['nivel']}")

    if leveled:
        memory.save_campaign()
        print(f"[LEVEL UP AUTO] {', '.join(leveled)}")

    return leveled


def _build_correction_prompt(violations: list[str], already_called: set | None = None) -> str:
    """Monta a mensagem de correção re-injetada no agente."""
    lines = [
        "[VERIFICAÇÃO AUTOMÁTICA DO SISTEMA — RESPOSTA ANTERIOR REJEITADA]\n",
        f"Detectei {len(violations)} violação(ões) das regras obrigatórias:\n",
    ]
    for i, v in enumerate(violations, 1):
        lines.append(f"  {i}. {v}")

    # Ferramentas que modificam estado e JÁ foram executadas neste turno.
    # Re-chamá-las causaria efeitos duplicados (dano duplo, mana dupla, etc.).
    # roll_initiative NÃO entra aqui: ela SUBSTITUI o estado de combate inteiro
    # (ordem, rodada, log, turno) em vez de somar efeito, então re-chamá-la no
    # mesmo turno não duplica nada — e é justamente o conserto quando a
    # iniciativa saiu com gente que não estava na cena.
    # add_item fica de fora: quando a correção é sobre um item inventado, o
    # conserto passa por remove_item + add_item com o item certo.
    # buy_item e sell_item ENTRAM: mexem na bolsa e no estoque, e agora
    # disparam a conferência de item inventado — sem isso, a rodada de
    # correção cobraria o ouro do jogador uma segunda vez pelo mesmo item.
    # Os descansos ENTRAM pelo mesmo motivo: repetir short_rest/use_hit_die
    # gastaria dados de vida duas vezes, e repetir offer_rest reabriria a tela.
    # E tudo o que SOMA: moeda, presente que muda de mochila, relógio, atitude,
    # renome, saque no chão (offer_loot acrescenta ao que já está lá).
    stateful = {"attack_roll", "modify_hp", "use_ability", "modify_mana",
                "apply_condition", "learn_spell", "learn_ability",
                "grant_xp", "set_flag", "clear_flag",
                "buy_item", "sell_item", "modify_currency", "give_item",
                "use_magic_item", "spawn_monster", "offer_loot",
                "advance_time", "save_event", "add_diary_entry",
                "adjust_attitude", "ajustar_relacao", "ajustar_renome",
                "ajustar_reputacao", "ajustar_lealdade", "ajustar_tensao",
                "short_rest", "use_hit_die", "long_rest", "offer_rest",
                # O dado já caiu: rolar de novo na correção é outra sorte, e o
                # cartão do teste aparecia duas vezes no chat.
                "make_skill_check", "social_check", "resolve_saving_throw", "roll_death_save"}
    # Trocar o item inventado que está no chão passa por oferecer o certo.
    if any("SRD" in v for v in violations):
        stateful.discard("offer_loot")
    already_stateful = (already_called or set()) & stateful

    lines += [
        "\nCORRIJA AGORA — reescreva a resposta do zero:",
        "• Use os números EXATOS retornados pelas ferramentas",
        "• A narrativa imersiva vem DEPOIS dos resultados das ferramentas, nunca antes",
        "• Termine com o bloco [[registro]], como em toda resposta: ele substitui o da "
        "resposta rejeitada, e o tempo e as relações já contados não contam de novo",
    ]

    if already_stateful:
        tools_str = ", ".join(sorted(already_stateful))
        lines += [
            f"\nATENÇÃO: as seguintes ferramentas JÁ foram chamadas neste turno e NÃO devem ser chamadas novamente: {tools_str}",
            "   Re-chamá-las causaria efeitos duplicados (dano duplo, mana dupla, etc.).",
            "   Apenas narre o resultado já obtido, corrigindo o formato.",
        ]
    else:
        lines.append("• NÃO repita a resposta rejeitada — comece do início com as ferramentas corretas")

    return "\n".join(lines)

app = Flask(__name__, static_folder="static")
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0   # desativa cache de arquivos estáticos
# Teto de tamanho de payload — bloqueia POSTs gigantes (DoS de memória).
# 4 MB cobre com folga a maior campanha legítima (histórico limitado a 200 falas).
app.config["MAX_CONTENT_LENGTH"] = 4 * 1024 * 1024

# ---------------------------------------------------------------------------
# Segurança — rate limiting, CORS allowlist e política de senha
# ---------------------------------------------------------------------------

# Origens permitidas para CORS. O app serve o frontend SAME-ORIGIN (login.html,
# menu.html… vêm deste mesmo Flask), então em produção CORS nem é necessário.
# A allowlist cobre dev local e é configurável via env ALLOWED_ORIGINS
# (separado por vírgula). NUNCA mais usar "*".
_ALLOWED_ORIGINS = {
    o.strip() for o in os.environ.get(
        "ALLOWED_ORIGINS",
        "http://localhost:5000,http://127.0.0.1:5000,http://localhost:3000",
    ).split(",") if o.strip()
}

# Rate limiting in-memory (sliding window). Suficiente para o porte do app;
# para multi-worker robusto, migrar o storage para Redis. Cada chave guarda
# os timestamps dos hits recentes.
_rate_buckets: dict = collections.defaultdict(list)
_rate_lock = threading.Lock()
_rate_sweep = 0


def _client_ip() -> str:
    """IP real do cliente atrás de Cloudflare/Render."""
    cf = request.headers.get("CF-Connecting-IP")
    if cf:
        return cf.strip()
    xff = request.headers.get("X-Forwarded-For", "")
    if xff:
        return xff.split(",")[0].strip()
    return request.remote_addr or "unknown"


def _rate_hit(key: str, max_hits: int, window_s: int) -> int:
    """
    Registra um hit em `key` numa janela deslizante. Retorna 0 se permitido,
    ou os segundos de espera (Retry-After) se o limite foi estourado.
    """
    global _rate_sweep
    now = time.time()
    with _rate_lock:
        hits = _rate_buckets[key]
        cutoff = now - window_s
        hits[:] = [t for t in hits if t > cutoff]
        if len(hits) >= max_hits:
            wait = int(window_s - (now - hits[0])) + 1
        else:
            hits.append(now)
            wait = 0
        # Sweep periódico: remove chaves antigas para não vazar memória.
        _rate_sweep += 1
        if _rate_sweep % 500 == 0:
            for k in list(_rate_buckets.keys()):
                _rate_buckets[k][:] = [t for t in _rate_buckets[k] if t > now - 3600]
                if not _rate_buckets[k]:
                    del _rate_buckets[k]
        return wait


def _enforce_rate(scope: str, email: str, ip_max: int, email_max: int,
                  window_s: int = 900):
    """
    Aplica rate limit por IP e (se email informado) por email. Retorna uma
    Response 429 pronta se o limite estourou, ou None se liberado.
    """
    wait = _rate_hit(f"{scope}:ip:{_client_ip()}", ip_max, window_s)
    if not wait and email:
        wait = _rate_hit(f"{scope}:em:{email.lower()}", email_max, window_s)
    if wait:
        resp = jsonify({"error": "Muitas tentativas. Aguarde alguns "
                                 "minutos e tente novamente."})
        resp.status_code = 429
        resp.headers["Retry-After"] = str(wait)
        return resp
    return None


def _rate_guard(key: str, max_hits: int, window_s: int):
    """
    Rate limit genérico por chave arbitrária (ex.: por user_id em endpoints
    caros de LLM). Retorna Response 429 pronta ou None se liberado.
    """
    wait = _rate_hit(key, max_hits, window_s)
    if wait:
        resp = jsonify({"error": "Muitas requisições em pouco tempo. "
                                 "Aguarde um momento e tente novamente."})
        resp.status_code = 429
        resp.headers["Retry-After"] = str(wait)
        return resp
    return None


def _validate_password(password: str) -> str | None:
    """Retorna mensagem de erro se a senha for fraca; None se aceitável."""
    if len(password) < 8:
        return "A senha deve ter ao menos 8 caracteres."
    if len(password) > 128:
        return "A senha é longa demais (máximo 128 caracteres)."
    if not any(c.isalpha() for c in password):
        return "A senha deve conter ao menos uma letra."
    if not any(c.isdigit() for c in password):
        return "A senha deve conter ao menos um número."
    if password.lower() in (
        "password", "12345678", "123456789", "senha123", "11111111",
        "qwertyui", "password1", "senha1234",
    ):
        return "Essa senha é comum demais. Escolha uma senha mais forte."
    return None

# ---------------------------------------------------------------------------
# Asyncio bridge — loop dedicado rodando em thread daemon
# ---------------------------------------------------------------------------

_loop = None

def _start_background_loop(loop):
    asyncio.set_event_loop(loop)
    loop.run_forever()

def get_loop():
    global _loop
    if _loop is None:
        _loop = asyncio.new_event_loop()
        t = threading.Thread(target=_start_background_loop, args=(_loop,), daemon=True, name="adk-loop")
        t.start()
    return _loop

def run_async(coro):
    """Submete coroutine ao loop dedicado e aguarda resultado (bloqueante)."""
    loop = get_loop()
    return asyncio.run_coroutine_threadsafe(coro, loop).result(timeout=120)

# ---------------------------------------------------------------------------
# Estado global — isolado por user_id
# ---------------------------------------------------------------------------

# {user_id: {"runner": ..., "session_service": ..., "model_id": str}}
_sessions: dict = {}

# ---------------------------------------------------------------------------
# CORS (allowlist) + headers de segurança
# ---------------------------------------------------------------------------

def _apply_cors(resp):
    """Reflete a origem SOMENTE se estiver na allowlist (_ALLOWED_ORIGINS)."""
    origin = request.headers.get("Origin", "")
    if origin and origin in _ALLOWED_ORIGINS:
        resp.headers["Access-Control-Allow-Origin"]  = origin
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        resp.headers["Access-Control-Allow-Methods"] = "GET,POST,PUT,DELETE,OPTIONS"
        # Vary: Origin evita cache servir a resposta de uma origem para outra.
        existing_vary = resp.headers.get("Vary", "")
        resp.headers["Vary"] = (existing_vary + ", Origin").lstrip(", ") \
            if "origin" not in existing_vary.lower() else existing_vary
    return resp


@app.before_request
def handle_preflight():
    if request.method == "OPTIONS":
        return _apply_cors(app.make_default_options_response())


@app.after_request
def add_security_headers(resp):
    _apply_cors(resp)
    # Defense-in-depth para todas as respostas.
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"]        = "DENY"
    resp.headers["Referrer-Policy"]        = "strict-origin-when-cross-origin"
    # HSTS — TLS é terminado no Cloudflare/Render; força HTTPS no browser.
    resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return resp

# ---------------------------------------------------------------------------
# Static
# ---------------------------------------------------------------------------

# ── Versão dos arquivos estáticos pelo conteúdo ─────────────────────────────
# As páginas carregam "/static/js/shop.js?v=18", e o service worker (sw.js)
# responde /static/* do cache pela URL inteira. O ?v= era subido à mão a cada
# mudança, e o esquecimento já aconteceu várias vezes: depois de uma
# atualização da loja, a primeira carga servia o shop.js velho, que lia um
# campo que o servidor não mandava mais, e todo preço saía "undefined po".
# Aqui o número vira um resumo do conteúdo do arquivo: mudou o arquivo, mudou
# a URL, e cópia velha nenhuma volta. O ?v= do HTML continua lá; é o servidor
# que o troca ao servir a página.
import hashlib as _hashlib

_STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
_VERSAO_RE = re.compile(r'(/static/([\w./\-]+\.(?:js|css|png)))\?v=[\w.\-]+')
_versoes_lidas: dict[str, tuple[float, int, str]] = {}


def _versao_do_arquivo(rel: str) -> str:
    """Os 10 primeiros caracteres do SHA-1 do arquivo (em cache por mtime e tamanho); '' se não existe."""
    caminho = os.path.normpath(os.path.join(_STATIC_DIR, rel))
    if not caminho.startswith(_STATIC_DIR) or not os.path.isfile(caminho):
        return ""
    st = os.stat(caminho)
    lido = _versoes_lidas.get(caminho)
    if lido and lido[0] == st.st_mtime and lido[1] == st.st_size:
        return lido[2]
    with open(caminho, "rb") as f:
        versao = _hashlib.sha1(f.read()).hexdigest()[:10]
    _versoes_lidas[caminho] = (st.st_mtime, st.st_size, versao)
    return versao


def _com_versoes(html: str) -> str:
    def trocar(m):
        versao = _versao_do_arquivo(m.group(2))
        return f"{m.group(1)}?v={versao}" if versao else m.group(0)
    return _VERSAO_RE.sub(trocar, html)


def _pagina(nome: str, cache: str = "no-cache") -> Response:
    with open(os.path.join(_STATIC_DIR, nome), encoding="utf-8") as f:
        html = _com_versoes(f.read())
    resp = Response(html, mimetype="text/html")
    resp.headers["Cache-Control"] = cache
    return resp


@app.route("/")
def index():
    return _pagina("login.html")

@app.route("/login.html")
def login_page():
    return _pagina("login.html")

@app.route("/menu.html")
def menu_page():
    resp = _pagina("menu.html", "no-store, no-cache, must-revalidate")
    resp.headers["Pragma"] = "no-cache"
    return resp

@app.route("/game.html")
def game_page():
    return _pagina("game.html")

# --- PWA ---------------------------------------------------------------------
# O service worker precisa ser servido a partir da raiz para o seu escopo
# cobrir /menu.html e /game.html (um SW só controla páginas no seu path ou
# abaixo). Por isso /sw.js em vez de /static/sw.js.
@app.route("/sw.js")
def service_worker():
    resp = send_from_directory("static", "sw.js", mimetype="application/javascript")
    resp.headers["Cache-Control"] = "no-cache"  # garante atualização do SW
    resp.headers["Service-Worker-Allowed"] = "/"
    return resp

@app.route("/manifest.webmanifest")
def web_manifest():
    return send_from_directory(
        "static", "manifest.webmanifest", mimetype="application/manifest+json"
    )

@app.route("/offline.html")
def offline_page():
    # Tela "A despertar…" servida pelo service worker durante o cold start.
    return send_from_directory("static", "offline.html")

@app.route("/healthz")
def healthz():
    # Endpoint propositadamente trivial: o app já está totalmente importado
    # (gunicorn --preload) quando qualquer rota responde, então um 200 aqui
    # significa "servidor acordado". Usado pela tela de despertar para saber
    # quando recarregar. Sem cache e sem auth.
    resp = jsonify({"status": "ok"})
    resp.headers["Cache-Control"] = "no-store"
    return resp

# ---------------------------------------------------------------------------
# Autenticação
# ---------------------------------------------------------------------------

@app.route("/api/auth/register", methods=["POST"])
def register():
    data = request.json or {}
    email    = data.get("email", "").strip()
    password = data.get("password", "")
    if not email or not password:
        return jsonify({"error": "Email e senha são obrigatórios."}), 400

    # Política de senha no servidor (não confia só no front nem no Supabase).
    pw_err = _validate_password(password)
    if pw_err:
        return jsonify({"error": pw_err}), 400

    # Rate limit — registro é raro; limites mais apertados.
    limited = _enforce_rate("register", email, ip_max=15, email_max=5)
    if limited:
        return limited

    try:
        result = auth_register(email, password)

        # Token presente → conta criada e já confirmada (confirmação desligada).
        if result.get("access_token"):
            return jsonify({"ok": True, "needs_confirmation": False, **result})

        # Sem token: conta nova aguardando confirmação OU email já cadastrado.
        # NÃO distinguimos os dois casos — resposta idêntica para não permitir
        # enumeração de emails. (O Supabase com confirmação de email ligada já
        # devolve um usuário ofuscado para emails existentes.)
        return jsonify({"ok": True, "needs_confirmation": True, "email": email})

    except Exception as e:
        # Erro real (rede, email malformado, etc.) — log interno, mensagem
        # genérica ao cliente. Não revela se o email existe nem detalhes.
        app.logger.warning("Falha no registro (%s): %s", email, e)
        return jsonify({"error": "Não foi possível concluir o registro. "
                                 "Verifique o email e tente novamente."}), 400


@app.route("/api/auth/confirm", methods=["POST"])
def confirm_email():
    """
    Recebe o access_token que o Supabase coloca no hash da URL de confirmação
    e devolve ok=True para o frontend salvar a sessão.

    O token é VALIDADO contra o Supabase aqui — não confiamos cegamente no
    que o cliente envia.
    """
    from rpg.auth import get_user_id

    data         = request.json or {}
    access_token = data.get("access_token", "")
    if not access_token:
        return jsonify({"error": "Token ausente."}), 400

    # Valida de verdade: get_user_id retorna None se o token for inválido.
    user_id = get_user_id(access_token)
    if not user_id:
        return jsonify({"error": "Token inválido ou expirado."}), 401

    return jsonify({"ok": True, "access_token": access_token})


@app.route("/api/auth/login", methods=["POST"])
def login():
    data = request.json or {}
    email    = data.get("email", "").strip()
    password = data.get("password", "")
    if not email or not password:
        return jsonify({"error": "Email e senha são obrigatórios."}), 400

    # Rate limit — barra brute-force / credential stuffing.
    limited = _enforce_rate("login", email, ip_max=30, email_max=8)
    if limited:
        return limited

    try:
        result = auth_login(email, password)
        return jsonify({"ok": True, **result})
    except Exception as e:
        # Log interno detalhado; resposta genérica ao cliente.
        app.logger.warning("Falha no login (%s): %s", email, e)
        msg = str(e).lower()
        # O aviso de "email não confirmado" NÃO é vetor de enumeração: o
        # Supabase só o emite quando a senha está correta — ou seja, o
        # atacante já precisaria da senha. Mantemos por UX.
        if any(w in msg for w in ("confirm", "not confirmed", "verified")):
            return jsonify({"error": "Confirme seu email antes de entrar.",
                            "reason": "unconfirmed"}), 401
        return jsonify({"error": "Email ou senha incorretos."}), 401


@app.route("/api/auth/refresh", methods=["POST"])
def refresh_token():
    """
    Rota chamada silenciosamente pelo frontend para renovar o JWT expirado.
    """
    data = request.json or {}
    token = data.get("refresh_token")

    if not token:
        return jsonify({"error": "Refresh token ausente."}), 400

    # Rate limit frouxo por IP — o refresh legítimo é raro (~1×/hora), mas
    # ainda assim limitamos para não virar oráculo de tokens.
    limited = _enforce_rate("refresh", "", ip_max=60, email_max=0)
    if limited:
        return limited

    try:
        result = refresh_session(token)
        return jsonify({"ok": True, **result})
    except Exception as e:
        # 401 sinaliza ao frontend que a renovação falhou de vez.
        app.logger.warning("Falha no refresh: %s", e)
        return jsonify({"error": "Sessão expirada. Faça login novamente."}), 401

# ---------------------------------------------------------------------------
# Campanhas
# ---------------------------------------------------------------------------

@app.route("/api/campaigns")
@require_auth
def list_campaigns():
    try:
        result = database.list_campaigns(g.user_id)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


def _payload_de_campanha(name: str, dados: dict, personagens: dict) -> dict:
    """
    Monta o dict que vai para o banco, a partir de um JSON de campanha vindo
    de fora (wizard de criação ou importação de arquivo).

    UM lugar só, de propósito. Antes as duas rotas repetiam a mesma lista
    branca de chaves, e foi assim que a onda 4 passou: missões, relógio e
    lojas eram gravados pelo jogo e sumiam ao importar, porque as duas listas
    não sabiam deles. Chave nova entra AQUI e as duas rotas ganham junto.

    A lista de chaves espelha memory._defaults() — se você acrescentar uma
    coisa lá, acrescente aqui também, ou ela não sobrevive à importação.

    Lugares passam pelas mesmas regras do editor da campanha: chave do local
    pelo nome, "fica dentro de" e "onde está" com o nome do lugar. Ciclo em
    "fica dentro de" levanta ValueError, que as rotas devolvem como 400.
    """
    from rpg import bestiario as _bestiario, encontros as _encontros, faccoes as _faccoes, lendas as _lendas
    from rpg import locais as _locais, segredos as _segredos, tensoes as _tensoes
    locations, erro = _locais.normalizar_campanha_editada(
        dados.get("locations", {}), {}, personagens, {}, dados.get("lojas", {}))
    if erro:
        raise ValueError(erro)
    return {
        "name":                 name,
        # Gênero e regras separados; JSON antigo com campaign_type "dnd" vira
        # fantasia com as regras ligadas (memory.regras_e_genero).
        "campaign_type":        memory.regras_e_genero(dados.get("campaign_type"), dados.get("dnd_mode"))[0],
        "dnd_mode":             memory.regras_e_genero(dados.get("campaign_type"), dados.get("dnd_mode"))[1],
        # O combate é sempre na tela tática: a campanha exportada no antigo
        # modo narrado chega na tela.
        "combat_mode":          memory.PADRAO_COMBATE,
        "_padrao_combate_migrado": dados.get("_padrao_combate_migrado", True),
        "protagonist":          dados.get("protagonist", ""),
        "chapter":              dados.get("chapter", 1),
        "current_location":     dados.get("current_location", ""),
        "current_scene":        dados.get("current_scene", ""),
        "story_summary":        dados.get("story_summary", ""),
        "quest_flags":          dados.get("quest_flags", {}),
        "party":                dados.get("party", []),
        "characters":           personagens,
        "locations":            locations,
        "events":               dados.get("events", []),
        "diary":                dados.get("diary", []),
        "conversation_history": [],
        "combat_state":         dados.get("combat_state", {
            "is_active": False, "initiative_order": [],
            "current_turn_index": 0, "round": 1,
        }),
        # Onda 4 — mundo, missões e economia. Sem estas linhas, exportar e
        # reimportar uma campanha jogava fora tudo o que o grupo construiu:
        # o diário de missões, a hora do mundo, as lojas abertas.
        # Sem relógio no arquivo, a campanha começa na manhã do dia 1: a hora
        # do mundo existe desde o primeiro turno (memory.RELOGIO_INICIAL).
        "relogio":              dados.get("relogio") or dict(memory.RELOGIO_INICIAL),
        "quests":               dados.get("quests", {}),
        "lojas":                dados.get("lojas", {}),
        # A missão rápida em andamento ou terminada (rpg/rapida.py).
        "rapida":               rapida.importar(dados.get("rapida")),
        # O romance no nível da campanha: segredos, encontros marcados e as
        # tensões entre os outros. O que fica em cada personagem (confiança,
        # vínculo, estágio, momentos) já vinha junto com ele; isto não vinha,
        # e importar ou criar uma campanha jogava fora.
        "segredos":             _segredos.importar(dados.get("segredos"), dados.get("protagonist", "")),
        "encontros":            _encontros.importar(dados.get("encontros")),
        "tensoes":              _tensoes.importar(dados.get("tensoes")),
        # O mundo da fantasia: renome, facções e títulos; lendas e bestiário.
        # (Laços ficam em cada personagem; mudanças, em cada lugar.)
        **_faccoes.importar(dados),
        "lendas":               _lendas.importar(dados.get("lendas")),
        "bestiario":            _bestiario.importar(dados.get("bestiario")),
        "_turno":               dados.get("_turno", 0),
        "_upkeep":              dados.get("_upkeep", {}),
        # A trava de "esta relação mudou há pouco" (epilogo). Vem junto para
        # que a lista branca daqui continue espelhando memory._defaults() —
        # é a divergência entre as duas que fez a onda 4 perder missões.
        "_relacao_turno":       dados.get("_relacao_turno", {}),
    }


@app.route("/api/campaigns", methods=["POST"])
@require_auth
def create_campaign():
    """
    Cria uma campanha nova a partir do wizard do menu.
    Payload: { name: str, campaign: dict }
    Mesmo formato do /api/campaigns/import, mas destinado ao wizard de criação.
    """
    data          = request.get_json(force=True) or {}
    name          = "".join(c for c in data.get("name", "") if c.isalnum() or c in " _-").strip()
    campaign_data = data.get("campaign", {})

    if not name:
        return jsonify({"error": "Nome inválido"}), 400
    if not campaign_data:
        return jsonify({"error": "Dados da campanha ausentes"}), 400
    if database.campaign_exists(g.user_id, name):
        return jsonify({"error": f"Já existe uma campanha com o nome '{name}'"}), 409

    # O jogador trocou, no wizard, nomes que a IA tinha inventado. O mundo
    # inteiro já tinha sido escrito com os antigos: os eventos do diário
    # contavam a história de alguém que não existe mais. A troca vale para
    # TODO texto da campanha que está nascendo (ver rpg/renomear.py).
    from rpg import renomear
    campaign_data = renomear.aplicar(campaign_data, data.get("renomes"))

    # Normaliza chaves de personagens para lowercase + normaliza sheet.classe
    from rpg.tools_dnd import reconcile_character_archetypes, normalize_edited_character
    raw_chars = campaign_data.get("characters", {})
    normalized_chars = {}
    for k, v in raw_chars.items():
        char = dict(v)
        if char.get("sheet") and isinstance(char["sheet"].get("classe"), str):
            char["sheet"] = dict(char["sheet"])
            char["sheet"]["classe"] = char["sheet"]["classe"].lower()
        # Personagem novo: nada a proteger, só a coerência (nível das magias,
        # vida e mana atuais abaixo do máximo).
        normalize_edited_character(char, None)
        # Materializa sub-features de arquétipos escolhidos no editor/wizard.
        reconcile_character_archetypes(char)
        normalized_chars[k.lower().strip().replace("_", " ")] = char

    try:
        payload = _payload_de_campanha(name, campaign_data, normalized_chars)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    try:
        database.save_campaign(g.user_id, name, payload)
        return jsonify({"ok": True, "name": name})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/campaigns/<name>", methods=["GET"])
@require_auth
def get_campaign(name):
    try:
        data = database.get_campaign(g.user_id, name)
        if data is None:
            return jsonify({"error": "Campanha não encontrada"}), 404
        # O editor do menu lê a campanha daqui, sem passar pelo carregamento
        # do jogo: as fichas recebem a mesma migração (os doze espaços de
        # equipamento, o anel que o editor antigo punha no Amuleto...).
        for ch in (data.get("characters") or {}).values():
            if isinstance(ch, dict) and isinstance(ch.get("sheet"), dict):
                memory._migrate_sheet_fields(ch)
        # O roteiro da missão em andamento não sai do servidor.
        if rapida.ativa(data):
            data["rapida"] = {}
        return jsonify({"ok": True, "campaign": data})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


def _mundo_editado(dados: dict, existente: dict, protagonista: str) -> dict:
    """As coleções do mundo do gênero que o editor mandou, no formato do jogo."""
    from rpg import bestiario as _bestiario, encontros as _encontros, faccoes as _faccoes, lendas as _lendas
    from rpg import segredos as _segredos, tensoes as _tensoes
    saida = {}
    if "segredos" in dados:
        saida["segredos"] = _segredos.importar(dados["segredos"], protagonista)
    if "tensoes" in dados:
        saida["tensoes"] = _tensoes.importar(dados["tensoes"])
    if "encontros" in dados:
        saida["encontros"] = _encontros.importar(dados["encontros"])
    if "lendas" in dados:
        saida["lendas"] = _lendas.importar(dados["lendas"])
    if "bestiario" in dados:
        saida["bestiario"] = _bestiario.importar(dados["bestiario"])
    # Renome, facções e títulos saem juntos de faccoes.importar: o que não
    # veio entra como estava, para não voltar ao padrão.
    trio = ("renome", "faccoes", "titulos")
    if any(k in dados for k in trio):
        juntos = {k: dados[k] if k in dados else existente.get(k) for k in trio}
        saida.update({k: v for k, v in _faccoes.importar(juntos).items() if k in trio})
    return saida


@app.route("/api/campaigns/<name>", methods=["PUT"])
@require_auth
def update_campaign(name):
    """Atualiza os dados de uma campanha existente (sem sobrescrever conversation_history)."""
    data = request.get_json(force=True) or {}
    campaign_data = data.get("campaign", {})

    existing = database.get_campaign(g.user_id, name)
    if existing is None:
        return jsonify({"error": "Campanha não encontrada"}), 404
    if rapida.estado(existing):
        return jsonify({"error": "A missão rápida não é editada: mudar a história estragaria o final."}), 409

    new_name = campaign_data.get("name", name)
    new_name = "".join(c for c in new_name if c.isalnum() or c in " _-").strip()
    if not new_name:
        return jsonify({"error": "Nome inválido"}), 400

    # Materializa sub-features de arquétipos escolhidos no editor antes de
    # persistir (o picker do editor só grava a escolha em feature_choices).
    # Antes disso, as regras: sem "Modo de correção", o que as telas controlam
    # (nível, atributos, CA, equipamento, magias) fica como estava gravado.
    from rpg.tools_dnd import reconcile_character_archetypes, normalize_edited_character
    edited_chars = campaign_data.get("characters", existing.get("characters", {}))
    antigos = existing.get("characters", {}) or {}
    mantidos_por_personagem = {}
    if isinstance(edited_chars, dict):
        for _key, _ch in edited_chars.items():
            if isinstance(_ch, dict):
                correcao = bool(_ch.get("correcao_manual"))
                antigo = antigos.get(_key) or antigos.get(str(_ch.get("name", "")).lower().strip())
                # Ficha, mochila e habilidades que o editor não mandou (ele só
                # as manda com as regras de D&D) ficam como estavam. Sem isto
                # a normalização logo abaixo punha listas vazias no lugar, e
                # salvar uma campanha narrativa apagava a mochila de todos.
                if isinstance(antigo, dict):
                    for _campo in ("sheet", "inventario", "habilidades"):
                        if _campo not in _ch and _campo in antigo:
                            _ch[_campo] = copy.deepcopy(antigo[_campo])
                mantidos = normalize_edited_character(_ch, antigo, correcao)
                if mantidos:
                    mantidos_por_personagem[_ch.get("name", _key)] = mantidos
                reconcile_character_archetypes(_ch)

    # Lugares: chave pelo nome, campos que o editor não manda preservados,
    # "fica dentro de" e "onde está" com o nome gravado, e sem ciclo.
    from rpg import locais as _locais
    locations_editadas, erro_de_lugar = _locais.normalizar_campanha_editada(
        campaign_data.get("locations", existing.get("locations", {})),
        existing.get("locations", {}),
        edited_chars if isinstance(edited_chars, dict) else {},
        antigos,
        existing.get("lojas", {}),
    )
    if erro_de_lugar:
        return jsonify({"error": erro_de_lugar}), 400
    # A marca antiga de grupo não pode sobreviver a um "membro do grupo"
    # desmarcado no editor: quem manda é a lista `party` que ele envia.
    if isinstance(edited_chars, dict) and "party" in campaign_data:
        do_grupo = {str(p.get("name", "")).lower().strip()
                    for p in (campaign_data.get("party") or []) if isinstance(p, dict)}
        for _ch in edited_chars.values():
            if isinstance(_ch, dict) and "party_member" in _ch:
                _ch["party_member"] = str(_ch.get("name", "")).lower().strip() in do_grupo

    # Preserve fields that should not be overwritten by the editor
    payload = dict(existing)
    payload.update({
        "name":             new_name,
        "campaign_type":    memory.regras_e_genero(
            campaign_data.get("campaign_type", existing.get("campaign_type")),
            campaign_data.get("dnd_mode", existing.get("dnd_mode", False)))[0],
        "dnd_mode":         memory.regras_e_genero(
            campaign_data.get("campaign_type", existing.get("campaign_type")),
            campaign_data.get("dnd_mode", existing.get("dnd_mode", False)))[1],
        "protagonist":      campaign_data.get("protagonist", existing.get("protagonist", "")),
        "story_summary":    campaign_data.get("story_summary", existing.get("story_summary", "")),
        "current_scene":    campaign_data.get("current_scene", existing.get("current_scene", "")),
        "current_location": campaign_data.get("current_location", existing.get("current_location", "")),
        "characters":       edited_chars,
        "locations":        locations_editadas,
        "events":           campaign_data.get("events", existing.get("events", [])),
        "party":            campaign_data.get("party", existing.get("party", [])),
        # Observações do mestre: editadas no passo 1 do editor. Cliente antigo
        # que não manda o campo não apaga as que existem.
        "quest_flags":      campaign_data.get("quest_flags", existing.get("quest_flags", {})),
    })
    # O mundo do gênero, editado no passo 4 do editor: segredos, tensões e
    # encontros no romance; renome, facções, títulos, lendas e bestiário na
    # fantasia. Passa pelas mesmas funções da importação (formato do jogo,
    # faixas, repetidos de fora). Só o que veio: o resto fica como estava.
    payload.update(_mundo_editado(campaign_data, existing, payload.get("protagonist", "")))
    # O relógio do mundo, acertado no passo 1. Inválido fica como estava.
    rel = campaign_data.get("relogio")
    if isinstance(rel, dict):
        try:
            dia, hora = int(rel.get("dia")), int(rel.get("hora"))
        except (TypeError, ValueError):
            dia, hora = 0, -1
        if dia >= 1 and 0 <= hora <= 23:
            payload["relogio"] = {**(existing.get("relogio") or {}), "dia": dia, "hora": hora}

    try:
        if new_name != name:
            if database.campaign_exists(g.user_id, new_name):
                return jsonify({"error": f"Já existe uma campanha com o nome '{new_name}'"}), 409
            database.delete_campaign(g.user_id, name)
        database.save_campaign(g.user_id, new_name, payload)
        return jsonify({"ok": True, "name": new_name, "mantidos": mantidos_por_personagem})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/dnd/class-spells")
@require_auth
def get_class_spells():
    """Magias de uma classe até um nível (Open5e + reserva local).

    O corpo foi para tools_dnd.class_spell_catalog: o Grimório usa a mesma
    lista e precisa dela no motor, onde estão as marcas de limite."""
    from rpg.tools_dnd import class_spell_catalog

    nivel_exato = request.args.get("spell_level")
    try:
        nivel_exato = int(nivel_exato) if nivel_exato is not None else None
    except (TypeError, ValueError):
        nivel_exato = None
    spells = class_spell_catalog(
        request.args.get("class", ""),
        min(int(request.args.get("max_level", 9) or 9), 9),
        request.args.get("q", ""),
        nivel_exato,
    )
    return jsonify({"ok": True, "spells": spells})


@app.route("/api/dnd/items/search")
@require_auth
def search_dnd_items():
    """
    Busca itens do SRD no compêndio local (rpg/itens.py): armas, armaduras,
    equipamento e itens mágicos, com nome e resumo em português. Antes ia ao
    Open5e e devolvia o nome e a descrição em inglês para a ficha.
    """
    from rpg import itens

    q         = request.args.get("q", "").strip()
    item_type = request.args.get("type", "all")
    rotulo = {"arma": "arma", "armadura": "armadura", "escudo": "armadura"}
    results = []
    for e in itens.buscar(q, item_type):
        tipo = ("mágico" if "raridade" in e else rotulo.get(e.get("categoria", ""), "item"))
        results.append({"nome": e["nome"], "tipo": tipo, "descricao": itens.resumo(e), "qtd": 1})
    return jsonify({"ok": True, "items": results})


@app.route("/api/dnd/monsters/search")
@require_auth
def search_dnd_monsters():
    """Busca monstros D&D no Open5e e retorna atributos prontos para a ficha."""
    from rpg.open5e import http as _req   # SRD com cache, sessão e retry

    q = request.args.get("q", "").strip()
    if not q or len(q) < 2:
        return jsonify({"ok": True, "monsters": []})

    def parse_monster(m):
        ac_raw = m.get("armor_class", 10)
        if isinstance(ac_raw, list):
            ca = ac_raw[0].get("value", 10) if ac_raw else 10
        else:
            ca = int(ac_raw or 10)

        # Ataques do stat block — mesma extração usada por spawn_monster, para
        # que a ficha montada pela UI e a criada pelo motor não divirjam.
        from rpg.tools_dnd import _extract_monster_attacks
        atk = _extract_monster_attacks(m)

        return {
            "nome":           m.get("name", ""),
            "tipo":           m.get("type", ""),
            "tamanho":        m.get("size", ""),
            "cr":             str(m.get("challenge_rating", "?")),
            "forca":          int(m.get("strength",     10) or 10),
            "destreza":       int(m.get("dexterity",    10) or 10),
            "constituicao":   int(m.get("constitution", 10) or 10),
            "inteligencia":   int(m.get("intelligence", 10) or 10),
            "sabedoria":      int(m.get("wisdom",       10) or 10),
            "carisma":        int(m.get("charisma",     10) or 10),
            "ca":             ca,
            "vida":           int(m.get("hit_points",   10) or 10),
            "hit_dice":       m.get("hit_dice", ""),
            "arma_principal": atk["arma_principal"],
            "arma_secundaria":atk["arma_secundaria"],
            "arma_dado":      atk["arma_dado"],
            "arma_dado_secundaria": atk["arma_dado_secundaria"],
            "ataques":        atk["ataques"],
            "multiattack":    atk["multiattack"],
        }

    try:
        # 1. Tenta busca direta pelo slug (ex: "goblin" → /v1/monsters/goblin/)
        slug = q.lower().strip().replace(" ", "-")
        direct = _req.get(f"https://api.open5e.com/v1/monsters/{slug}/", timeout=5)
        if direct.ok:
            data = direct.json()
            if data.get("name"):
                return jsonify({"ok": True, "monsters": [parse_monster(data)]})

        # 2. Fallback: busca textual, mas ordena por similaridade de nome
        r = _req.get(
            "https://api.open5e.com/v1/monsters/",
            params={"search": q, "limit": 20},
            timeout=6,
        )
        if not r.ok:
            return jsonify({"ok": True, "monsters": []})

        q_lower = q.lower()
        results = r.json().get("results", [])

        # Ordena: nome exato > começa com query > contém query > resto
        def sort_key(m):
            name = m.get("name", "").lower()
            if name == q_lower:            return 0
            if name.startswith(q_lower):   return 1
            if q_lower in name:            return 2
            return 3

        results.sort(key=sort_key)
        monsters = [parse_monster(m) for m in results[:10]]
        return jsonify({"ok": True, "monsters": monsters})

    except Exception as e:
        return jsonify({"ok": False, "error": str(e), "monsters": []})


@app.route("/api/dnd/class-features")
@require_auth
def get_class_features():
    """Retorna habilidades de classe disponíveis até o nível informado."""
    from rpg.tools_dnd import CLASS_LEVEL_FEATURES, CLASS_FEATURE_DESCS

    classe = request.args.get("class", "").lower().strip()
    nivel  = int(request.args.get("level", 1) or 1)

    features_by_level = CLASS_LEVEL_FEATURES.get(classe, {})
    result = []
    for lvl in sorted(features_by_level.keys()):
        if lvl > nivel:
            break
        for feat_name in features_by_level[lvl]:
            desc_data = CLASS_FEATURE_DESCS.get(feat_name, {})
            result.append({
                "nome":       feat_name,
                "nivel":      lvl,
                "descricao":  desc_data.get("descricao", f"Habilidade de classe — {feat_name}."),
                "custo_mana": desc_data.get("custo_mana", 0),
                "dado":       desc_data.get("dado", ""),
            })
    return jsonify({"ok": True, "features": result})


@app.route("/api/dnd/feature_variants", methods=["GET"])
@require_auth
def get_feature_variants():
    """
    Retorna metadata de features com subescolha (Estilo de Combate, Inimigo
    Favorecido, Metamagia, etc.). A UI usa para renderizar o picker em vez
    do card descritivo padrão.

    Sem query → devolve TODAS as features e suas opções.
    Com ?feature=<nome> → só essa feature, com options resolvido (ex.:
    "Inimigo Favorecido Adicional" herda options de "Inimigo Favorecido").
    """
    from rpg.tools_dnd import FEATURE_VARIANTS, PERICIAS_DA_CLASSE, _get_variants

    feat = request.args.get("feature", "").strip()
    if feat:
        meta = _get_variants(feat)
        if not meta:
            return jsonify({"ok": False, "error": "feature sem variantes"}), 404
        return jsonify({"ok": True, "feature": feat, "variants": meta})

    # Lista completa — útil para o frontend cachear de uma vez.
    out = {}
    for name in FEATURE_VARIANTS.keys():
        out[name] = _get_variants(name)
    # A Especialização só dobra perícia em que a classe já é proficiente: o
    # editor trava as outras em vez de guardar uma escolha que não vale nada.
    return jsonify({"ok": True, "variants": out,
                    "pericias_da_classe": {c: sorted(p) for c, p in PERICIAS_DA_CLASSE.items()}})


@app.route("/api/dnd/feature_choice", methods=["POST"])
@require_auth
def set_feature_choice_route():
    """
    Aplica/remove uma subescolha de feature. Body JSON:
      { "char": "<nome>", "feature": "<feature>", "choice": "<opção>" }
    Para remover: "choice": "remove:<opção>".

    Despacha para tools_dnd.set_feature_choice — a função aplica a regra
    de validação (pick limit, opção existir, etc.) e recalcula CA quando
    necessário (Defesa).
    """
    from rpg.tools_dnd import set_feature_choice
    from rpg import memory as _mem

    data    = request.get_json() or {}
    char    = (data.get("char") or "").strip()
    feature = (data.get("feature") or "").strip()
    choice  = (data.get("choice") or "").strip()
    campaign = (data.get("campaign") or "").strip()

    if not char or not feature or not choice:
        return jsonify({"ok": False, "error": "char, feature e choice obrigatórios"}), 400

    # Bind à campanha do usuário e carrega — set_feature_choice opera sobre
    # memory.campaign (em sessão). Mesmo padrão de outros endpoints que
    # mutam a ficha do personagem em jogo.
    if campaign:
        _mem.bind(g.user_id, campaign)
        _mem.load_campaign()

    msg = set_feature_choice(char, feature, choice)
    ok = not msg.lstrip().startswith(("Erro:", "Aviso:", "Nota:"))
    return jsonify({"ok": ok, "message": msg})


@app.route("/api/campaigns/<name>", methods=["DELETE"])
@require_auth
def delete_campaign(name):
    try:
        database.delete_campaign(g.user_id, name)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


def _chave_do_usuario(data: dict | None = None) -> str:
    """
    As chaves de API deste usuário, na ordem: o que está guardado no servidor,
    o que veio no corpo do pedido, e por fim as do ambiente.

    O corpo continua sendo aceito por UM motivo: o navegador de quem ainda tem
    o JS antigo em cache manda a chave por lá. Quando isso acontece, ela é
    GRAVADA — a campanha migra sozinha e da próxima vez já vem do servidor.
    Sem isso, todo mundo teria uma sessão quebrada entre o deploy e o F5.
    """
    guardadas = {}
    try:
        guardadas = chaves.ler(g.user_id)
    except Exception as e:                                   # pragma: no cover
        app.logger.warning("Não deu para ler as chaves guardadas: %s", e)

    data = data or {}
    do_corpo = (data.get("google_api_key") or "").strip()

    # Chegou pelo caminho antigo e não havia nada guardado: guarda agora.
    if do_corpo and not guardadas.get("google"):
        try:
            chaves.salvar(g.user_id, google=do_corpo)
        except Exception as e:                               # pragma: no cover
            app.logger.warning("Não deu para guardar a chave migrada: %s", e)

    return guardadas.get("google") or do_corpo or os.environ.get("GOOGLE_API_KEY", "")


@app.route("/api/user/keys", methods=["GET"])
@require_auth
def ler_chaves_do_usuario():
    """
    O que a tela pode saber: se existe e os quatro últimos caracteres.
    A chave inteira NUNCA volta ao navegador — é o ponto da mudança.
    """
    try:
        return jsonify({"ok": True, "chaves": chaves.resumo(g.user_id)})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/user/keys", methods=["POST"])
@require_auth
def gravar_chaves_do_usuario():
    """
    Grava ou apaga: `google: ""` apaga a chave guardada.
    """
    data = request.get_json(silent=True) or {}
    novas = {nome: data[nome] for nome in chaves.CAMPOS
             if nome in data and isinstance(data[nome], str)}
    if not novas:
        return jsonify({"ok": False, "error": "nada a gravar"}), 400
    try:
        gravou = chaves.salvar(g.user_id, **novas)
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500
    if not gravou:
        return jsonify({"ok": False, "error": "sem_tabela",
                        "detalhe": "A tabela usuario_chaves ainda não existe "
                                   "no banco."}), 503
    return jsonify({"ok": True, "chaves": chaves.resumo(g.user_id)})


@app.route("/api/campaigns/<name>/historico", methods=["GET"])
@require_auth
def historico_da_campanha(name):
    """
    O que ficou para trás da janela de conversa.

    A sessão carrega as últimas 200 mensagens — é o que o mestre lê e o que a
    tela desenha. O resto da campanha fica na tabela `historico_mensagens` e
    se alcança por aqui: `?antes=<ordem>` traz a página anterior,
    `?q=<termo>` procura em toda a conversa.

    Sem a tabela criada, devolve vazio: a tela some com o botão e ninguém vê
    erro por uma DDL que ainda não rodou.
    """
    try:
        termo = (request.args.get("q") or "").strip()
        if termo:
            achados = database.historico_busca(g.user_id, name, termo)
            return jsonify({"mensagens": _historico_para_a_tela(achados),
                            "busca": termo})
        antes = request.args.get("antes")
        pagina = database.historico_pagina(
            g.user_id, name,
            antes_de=int(antes) if (antes or "").lstrip("-").isdigit() else None,
            limite=int(request.args.get("limite") or 50),
        )
        pagina["mensagens"] = _historico_para_a_tela(pagina["mensagens"])
        return jsonify(pagina)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/campaigns/<name>/rename", methods=["POST"])
@require_auth
def rename_campaign(name):
    new_name = "".join(
        c for c in request.json.get("name", "")
        if c.isalnum() or c in " _-"
    ).strip()
    if not new_name:
        return jsonify({"error": "Nome inválido"}), 400
    if database.campaign_exists(g.user_id, new_name):
        return jsonify({"error": "Já existe uma campanha com esse nome"}), 409
    try:
        database.rename_campaign(g.user_id, name, new_name)
        return jsonify({"name": new_name})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ---------------------------------------------------------------------------
# Início de sessão
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Catálogo de modelos
#
# A lista do menu é montada a partir do que a CHAVE DO USUÁRIO enxerga, e
# rpg/modelos.py separa o que narra do resto (voz, imagem, aposentados).
# ---------------------------------------------------------------------------

@app.route("/api/gemini/models", methods=["POST"])
@require_auth
def gemini_models():
    """
    Lista os modelos que narram, entre os que a chave Google do usuário enxerga.

    A chave chega no CORPO (nunca na URL) e é repassada ao Google no cabeçalho
    x-goog-api-key — assim ela não aparece em log de acesso nem no histórico.
    Nada é guardado no servidor.

    Devolve sempre 200 com {ok, models, error}: sem chave ou com a API fora do
    ar, o menu simplesmente mantém a lista fixa de reserva do HTML.
    """
    import urllib.error
    import urllib.request

    limited = _rate_guard(f"models:user:{g.user_id}", 20, 300)
    if limited:
        return limited

    data = request.get_json(silent=True) or {}
    api_key = _chave_do_usuario(data)
    if not api_key:
        return jsonify({"ok": False, "error": "sem_chave", "models": []})

    listados, pagina, token = [], 0, ""
    try:
        while pagina < 5:                       # teto de segurança na paginação
            url = "https://generativelanguage.googleapis.com/v1beta/models?pageSize=200"
            if token:
                url += f"&pageToken={token}"
            req = urllib.request.Request(url, headers={"x-goog-api-key": api_key})
            with urllib.request.urlopen(req, timeout=8) as r:
                corpo = json.loads(r.read())

            listados += corpo.get("models", [])
            token = corpo.get("nextPageToken") or ""
            pagina += 1
            if not token:
                break
    except urllib.error.HTTPError as e:
        motivo = "chave_invalida" if e.code in (400, 401, 403) else f"http_{e.code}"
        return jsonify({"ok": False, "error": motivo, "models": []})
    except Exception:
        # Log interno; para o cliente basta saber que deve usar a reserva.
        app.logger.warning("Falha ao listar modelos Gemini", exc_info=True)
        return jsonify({"ok": False, "error": "indisponivel", "models": []})

    return jsonify({"ok": True, "models": modelos.para_o_menu(listados), "error": ""})


@app.route("/api/session/start", methods=["POST"])
@require_auth
def start_session():
    user_id = g.user_id

    data          = request.json
    campaign_name = data.get("campaign")
    model_id      = modelos.do_pedido(data.get("model"))
    campaign_type = data.get("campaign_type", "fantasia")
    story_mode    = data.get("story_mode", "ask")
    story_input   = data.get("story_input", "")
    genre         = data.get("genre", "")

    # A chave do usuário vem do SERVIDOR (rpg/chaves.py), onde ela mora presa
    # à conta. O corpo do pedido ainda é aceito para quem tem o JS antigo em
    # cache, e nesse caso a chave é guardada de passagem.
    google_key = _chave_do_usuario(data)

    # Vincula o contexto à campanha DESTE usuário (estado por sessão).
    memory.bind(user_id, campaign_name)
    has_history = memory.load_campaign()

    memory.campaign["name"] = campaign_name

    if not has_history:
        genero, dnd = memory.regras_e_genero(
            memory.campaign.get("campaign_type") or campaign_type,
            memory.campaign.get("dnd_mode", data.get("dnd_mode", False)))
        memory.campaign["campaign_type"] = genero
        memory.campaign["dnd_mode"] = dnd
        memory.save_campaign()
    campaign_type = memory.campaign.get("campaign_type", campaign_type)
    dnd_mode = bool(memory.campaign.get("dnd_mode", False))

    if not google_key:
        return jsonify({"error": "Chave de API do Google não configurada. Adicione-a nas configurações."}), 400
    os.environ["GOOGLE_API_KEY"] = google_key
    model_label = f"Gemini — {model_id}"

    _dbg("\n" + "▓" * 70)
    _dbg("[MENU] Iniciando sessão de jogo — montando o agente")
    _dbg(f"   • Usuário ............ {user_id}")
    _dbg(f"   • Campanha ........... {campaign_name}")
    _dbg(f"   • Gênero (tom) ....... {campaign_type}  |  Regras D&D: {'sim' if dnd_mode else 'não'}")
    _dbg(f"   • Modelo (LLM) ....... {model_label}")
    _dbg(f"   • Histórico salvo? ... {'sim — vai gerar recap' if has_history else 'não — campanha nova'}")

    agent = create_agent(model_id, campaign_type, dnd_mode)
    runner, session_service = create_runner(agent)
    _n_tools = len(getattr(agent, "tools", []) or [])
    _dbg(f"   Agente '{getattr(agent, 'name', 'rpg_master_agent')}' criado "
         f"com {_n_tools} ferramentas (ações disponíveis).")
    _dbg("▓" * 70 + "\n")

    # Identidade ADK POR USUÁRIO/CAMPANHA (antes era fixa "jogador1"/"sessao1"
    # → o histórico de conversa do LLM vazava entre todos os usuários).
    adk_user    = str(user_id)
    adk_session = f"{user_id}::{campaign_name}"
    run_async(session_service.create_session(
        app_name=APP_NAME, user_id=adk_user, session_id=adk_session
    ))

    # A cota de tokens por minuto é da CHAVE de API (do projeto no Google),
    # então a janela do rpg/ritmo.py é por chave: um resumo dela, nunca ela.
    import hashlib as _h
    cota = _h.sha256(f"{model_id}|{google_key}".encode()).hexdigest()[:16]

    _sessions[user_id] = {
    "runner":          runner,
    "session_service": session_service,
    "model_id":        model_id,
    "cota":            cota,
    "adk_user":        adk_user,
    "adk_session":     adk_session,
    # Para o Gemini Decision do verificador (rpg/decisao.py). Fica só na
    # memória do servidor, como o runner; nunca volta ao navegador.
    "chave_google":    google_key or "",
    "campanha":        campaign_name,
    }

    # Distingue "campanha com histórico de conversa de verdade" de "campanha
    # recém-criada pelo wizard que já tem setup (resumo, cena, personagens)
    # mas nunca foi jogada". A flag `has_history` retornada por
    # memory.load_campaign() é True em ambos os casos — precisamos olhar
    # diretamente para conversation_history aqui.
    real_history = len(memory.campaign.get("conversation_history", [])) > 0
    has_setup    = (
        bool((memory.campaign.get("story_summary")    or "").strip()) or
        bool((memory.campaign.get("current_scene")    or "").strip()) or
        bool((memory.campaign.get("current_location") or "").strip()) or
        bool(memory.campaign.get("characters") or {}) or
        bool(memory.campaign.get("locations")  or {}) or
        bool(memory.campaign.get("party")      or []) or
        bool(memory.campaign.get("events")     or [])
    )

    if rapida.acabou():
        # Missão rápida terminada: abre no resultado, sem chamar o Mestre.
        opening      = ""
        opening_type = "fim"
    elif real_history:
        opening      = _build_recap()
        opening_type = "recap"
    elif has_setup:
        # Campanha criada pelo wizard: já temos resumo/cena/personagens.
        # NÃO perguntar ao jogador o tema — ele já preencheu tudo.
        opening      = _build_fresh_start_opening()
        opening_type = "new"
    elif story_mode == "custom" and story_input:
        opening = (
            f"O jogador quer começar uma campanha com o seguinte cenário:\n\n"
            f"{story_input}\n\n"
            "Use essa descrição como ponto de partida. Apresente o mundo, "
            "introduza o personagem do jogador e inicie a narrativa."
        )
        opening_type = "new"
    elif story_mode == "random":
        opening = (
            f"Crie uma campanha aleatória de {genre if genre else 'fantasia'}. "
            "Apresente o mundo, o personagem do jogador e a situação inicial "
            "de forma imersiva, sem perguntar nada — comece narrando."
        )
        opening_type = "new"
    else:
        opening      = "Olá! Pergunte ao jogador o tema ou cenário da campanha."
        opening_type = "ask"

    # Debug: este é o PRIMEIRO contexto que o agente recebe sobre o mundo.
    # Para recap/campanha nova, embute o get_full_context() (personagens,
    # local, eventos, flags, resumo) — é "como o agente sabe o que existe".
    _dbg(f"\n[CONTEXTO INICIAL] Mensagem de abertura injetada no agente "
         f"(tipo: {opening_type}):")
    _dbg_block(opening, title="CONTEXTO INJETADO NO AGENTE")
    _dbg("")

    limits = modelos.MODEL_LIMITS.get(model_id) or modelos.MODEL_LIMITS["default"]

    return jsonify({
        "ok":                   True,
        "has_history":          has_history,
        "opening":              opening,
        "opening_type":         opening_type,
        "model_label":          model_label,
        "model_id":             model_id,
        "rapida":               rapida.para_a_barra(),
        "campaign":             campaign_name,
        "campaign_type":        campaign_type,
        "dnd_mode":             dnd_mode,
        "campaign_config":      get_campaign_config(campaign_type, dnd_mode),
        "model_limits": limits,
        "conversation_history": _historico_para_a_tela(
            memory.campaign.get("conversation_history", [])),
        # Onde a janela começa dentro da conversa inteira. > 0 significa que
        # há campanha atrás dela, e é o que acende o "ver mensagens
        # anteriores". 0 quando a tabela de mensagens ainda não existe.
        "historico_comeca_em": _inicio_da_janela(campaign_name),
    })


# Mais que isto e o turno morreu sem avisar: não prende mais a sessão.
_TURNO_LONGO = 600


def _em_turno(sess: dict | None) -> bool:
    """O Mestre está respondendo agora nesta sessão."""
    return bool(sess) and time.time() - float(sess.get("em_turno") or 0) < _TURNO_LONGO


def _montando_a_luta(sess: dict | None) -> bool:
    """
    O Mestre abriu a luta e ainda não terminou a resposta. A tela lê o estado a
    cada ferramenta, e o inimigo que vencia a iniciativa já atacava, de perto,
    antes de o campo ser dividido e de ele ir parar do outro lado.
    """
    return (_em_turno(sess) and bool(sess.get("montando"))
            and bool((memory.campaign.get("combat_state") or {}).get("is_active")))


@app.route("/api/session/atual", methods=["GET"])
@require_auth
def session_atual():
    """
    A partida que já está aberta, para quem recarregou a página. A tela tinha
    só o que guardou ao entrar, com a mensagem de abertura junto, e a mandava de
    novo: o Mestre recebia "campanha nova, comece narrando" no meio da história.

    "aberta" falso: o servidor não tem esta partida (reiniciou, ou a sessão é de
    outra campanha), e a tela a abre de novo. "abriu" falso: ninguém ainda
    recebeu a abertura.
    """
    sess = _sessions.get(g.user_id)
    nome = request.args.get("campanha") or ""
    if not sess or sess.get("campanha") != nome or memory.current_campaign_name() != nome:
        return jsonify({"aberta": False})
    return jsonify({
        "aberta": True, "em_turno": _em_turno(sess), "abriu": bool(sess.get("abriu")),
        "conversation_history": _historico_para_a_tela(memory.campaign.get("conversation_history", [])),
        "historico_comeca_em": _inicio_da_janela(nome),
    })


def _inicio_da_janela(campaign_name: str) -> int:
    """
    A `ordem` da primeira mensagem que a sessão carregou.

    A janela são as últimas MAX_HISTORY_SAVED mensagens; o que veio antes
    delas está na tabela e é alcançado por /historico?antes=.
    """
    try:
        total = database.total_de_mensagens(g.user_id, campaign_name)
    except Exception:
        return 0
    janela = len(memory.campaign.get("conversation_history", []) or [])
    return max(0, total - janela)


def _build_fresh_start_opening() -> str:
    """
    Prompt de abertura para campanhas recém-criadas pelo wizard: já existe
    resumo, cena inicial, local, personagens e/ou eventos preenchidos pelo
    jogador, mas ainda não há nenhuma conversa. O mestre deve começar
    narrando a partir desse setup, sem perguntar nada que já foi informado.
    """
    from rpg.tools import get_full_context
    contexto = get_full_context()
    protagonist = (memory.campaign.get("protagonist") or "").strip()
    proto_line  = (
        f"O protagonista do jogador é {protagonist}. " if protagonist else ""
    )

    # Se o wizard já gerou fichas D&D, o agente NÃO deve recriá-las (recriar
    # zera CA/atributos/equipamento e duplica itens). Aviso explícito.
    chars_com_ficha = [
        c.get("name", "")
        for c in memory.campaign.get("characters", {}).values()
        if c.get("sheet")
    ]
    ficha_line = ""
    if chars_com_ficha:
        ficha_line = (
            "• Os personagens a seguir JÁ possuem ficha D&D pronta (criada "
            f"pelo wizard): {', '.join(chars_com_ficha)}. NÃO chame "
            "create_character_sheet para eles — as fichas já existem com "
            "atributos, vida, CA e equipamento corretos. Recriar destruiria "
            "esses dados. Apenas comece a narrar.\n"
        )

    return (
        "Esta é uma campanha NOVA que o jogador acabou de criar pelo "
        "wizard. Os dados abaixo (resumo, cena inicial, local, personagens, "
        "eventos) foram preenchidos por ele — trate-os como verdade do "
        "mundo e ponto de partida da narrativa.\n\n"
        f"{contexto}\n\n"
        "INSTRUÇÕES DE ABERTURA:\n"
        f"{ficha_line}"
        "• NÃO pergunte ao jogador qual é o tema, cenário, gênero, "
        "personagem ou local — ele já forneceu tudo isso.\n"
        "• NÃO peça para o jogador escolher entre estilos de campanha.\n"
        "• COMECE narrando imediatamente a cena inicial descrita acima de "
        "forma imersiva e sensorial (no mínimo 3–5 parágrafos), "
        "estabelecendo atmosfera, local e personagens presentes.\n"
        f"• {proto_line}Use segunda pessoa (\"você...\").\n"
        "• Termine a abertura entregando a vez ao jogador com uma situação "
        "concreta para ele reagir (uma escolha, um estímulo, alguém "
        "falando com ele, um som, uma decisão a tomar)."
    )


# Mensagens que o jogo manda ao mestre no lugar do jogador: o fechamento de
# uma tela ("[COMBATE RESOLVIDO NA TELA TÁTICA]" com o log inteiro), a
# rolagem de dado e os pedidos dos comandos /local, /personagem e /evento.
# Ficam no histórico — o mestre precisa delas como contexto —, mas não são
# fala do jogador: ao reabrir a campanha, o chat não pode mostrá-las.
_TIPOS_INTERNOS = ("tela", "dado", "comando")
_PREFIXOS_INTERNOS = (
    ("[COMBATE RESOLVIDO NA TELA", "tela"), ("[COMPRAS RESOLVIDAS NA TELA", "tela"),
    ("[DESCANSO RESOLVIDO NA TELA", "tela"), ("[NÍVEL RESOLVIDO NA TELA", "tela"),
    ("[GRIMÓRIO RESOLVIDO NA TELA", "tela"), ("[DADO DO JOGADOR", "dado"),
    ("[SAQUE RESOLVIDO NA TELA", "tela"), ("[SAQUE DEIXADO NA TELA", "tela"),
    ("[MISSÕES ATUALIZADAS NA TELA", "tela"),
    # A mensagem de retomada é o mundo inteiro escrito para o mestre. Ela vai
    # sem registrar hoje, mas campanhas antigas a têm gravada no histórico e
    # ela reaparecia na tela como se o jogador a tivesse digitado.
    ("Estamos retomando uma aventura em andamento", "comando"),
)


# Ferramentas que só consultam. O WRITE_TOOLS do turno é o ícone da interface
# e lista só as narrativas; roll_initiative e spawn_monster ficam fora dele.
_PREFIXOS_DE_LEITURA = ("get_", "list_", "describe_", "check_", "suggest_")


def _so_le(ferramenta: str) -> bool:
    return ferramenta.startswith(_PREFIXOS_DE_LEITURA)


def _mensagem_de_retomada(texto_original: str, escritas: set) -> str:
    """
    O que o mestre recebe quando a resposta dele caiu (modelo sobrecarregado)
    DEPOIS de já ter mexido no jogo. O que as ferramentas fizeram está salvo;
    reenviar a fala do jogador fazia o mestre fazer tudo de novo.
    """
    return (
        "[TURNO INTERROMPIDO] A sua resposta anterior caiu no meio por "
        "instabilidade do modelo, depois de já ter chamado: "
        f"{', '.join(sorted(escritas))}. Isso JÁ aconteceu no jogo e está salvo. "
        "NÃO chame essas ferramentas de novo para a mesma coisa: confira o estado "
        "se precisar e termine a resposta a partir dali.\n\n"
        f"A fala do jogador era: {texto_original}"
    )


def _tipo_de_mensagem_interna(texto: str, declarado=None) -> str:
    """
    "tela" | "dado" | "comando" | "". O cliente declara o tipo; o prefixo
    cobre cliente antigo em cache e as campanhas gravadas antes da marca.
    """
    if declarado in _TIPOS_INTERNOS:
        return declarado
    inicio = (texto or "").lstrip()
    return next((tipo for prefixo, tipo in _PREFIXOS_INTERNOS if inicio.startswith(prefixo)), "")


def _fala_do_mestre(texto: str, ferramentas: set, cobrancas: list) -> dict:
    """
    A fala do Mestre como entra no histórico: o texto e, em `bastidores`, as
    ferramentas chamadas no turno (as da correção também), o que o verificador
    cobrou e onde o grupo estava (_narracao_daqui). A tela e o Mestre leem só o texto.
    """
    bastidores = {"ferramentas": sorted(f for f in ferramentas if f)}
    if cobrancas:
        bastidores["cobrancas"] = list(cobrancas)
    if memory.campaign.get("current_location"):
        bastidores["lugar"] = memory.campaign["current_location"]
    return {"role": "assistant", "text": texto, "bastidores": bastidores}


def _historico_para_a_tela(historico: list) -> list:
    """O histórico com as mensagens internas marcadas, inclusive as antigas."""
    saida = []
    for e in historico or []:
        if isinstance(e, dict) and e.get("role") == "user" and not e.get("interno"):
            tipo = _tipo_de_mensagem_interna(e.get("text", ""))
            if tipo:
                e = {**e, "interno": tipo}
        # Rede de segurança: mensagem gravada antes de o epílogo tolerar
        # fechamento truncado carrega o bloco DENTRO dela, e reapareceria na
        # tela a cada reabertura da campanha (e voltaria ao mestre no recap,
        # que passa por aqui). O bloco nunca é assunto do jogador.
        if isinstance(e, dict) and epilogo.ABRE in (e.get("text") or "").lower():
            e = {**e, "text": epilogo.sem_bloco(e.get("text") or "")}
        # Os bastidores (ferramentas e cobranças do turno) ficam no banco, para
        # medir; a tela e o recap do Mestre não precisam deles.
        if isinstance(e, dict) and "bastidores" in e:
            e = {k: v for k, v in e.items() if k != "bastidores"}
        saida.append(e)
    return saida


def _build_recap() -> str:
    from rpg.tools import get_full_context
    contexto = get_full_context()
    hist = _historico_para_a_tela(memory.campaign["conversation_history"][-40:])
    lines = [_linha_do_recap(e) for e in hist]

    # Injeta estado de combate explicitamente para evitar que o agente
    # re-execute turnos já processados ao retomar a sessão.
    cs = memory.campaign.get("combat_state", {})
    combat_block = ""
    if cs.get("is_active"):
        order   = cs.get("initiative_order", [])
        idx     = cs.get("current_turn_index", 0)
        round_n = cs.get("round", 1)
        current = order[idx] if order and idx < len(order) else "?"
        vez_msg = (
            f"Aguarde a ação do jogador — é a vez de {current}."
            if not _is_npc(current)
            else f"Anuncie que é a vez de {current} e aguarde o jogador digitar 'continuar'. NÃO execute o ataque ainda."
        )
        combat_block = (
            f"\n\nCOMBATE ATIVO — ESTADO ATUAL (NÃO RE-EXECUTE TURNOS ANTERIORES):\n"
            f"   Rodada: {round_n}\n"
            f"   Ordem: {' → '.join(f'[{n}]' if i == idx else n for i, n in enumerate(order))}\n"
            f"   Turno atual: {current}\n"
            f"   INSTRUÇÃO CRÍTICA: o histórico acima já contém ações processadas. {vez_msg}"
        )

    return (
        "Estamos retomando uma aventura em andamento. "
        "Abaixo está o estado completo do mundo e o histórico recente.\n\n"
        f"{contexto}\n\n"
        f"--- HISTÓRICO RECENTE ---\n{chr(10).join(lines)}\n"
        f"{combat_block}\n\n"
        "Faça um breve recap ao jogador do ponto em que estávamos "
        "e aguarde a próxima ação dele para continuar a narrativa. "
        "NÃO tome nenhuma ação de combate por conta própria ao retomar. "
        "As linhas [Sistema] são registros do que JÁ foi resolvido: NÃO conceda "
        "XP, saque, itens ou moedas de novo por causa delas — a ficha acima já "
        "tem o resultado."
    )


def _narracao_daqui(resposta: str) -> str:
    """O que o Mestre narrou no lugar em que o grupo está: esta resposta e até
    três falas antes dela, enquanto o lugar é o mesmo. A mais nova vem primeiro."""
    from rpg import locais as _locais
    aqui, falas = _locais.norm(memory.campaign.get("current_location") or ""), []
    for e in reversed(memory.campaign.get("conversation_history") or []):
        if not isinstance(e, dict) or e.get("role") != "assistant":
            continue
        onde = (e.get("bastidores") or {}).get("lugar")
        if len(falas) >= 3 or not aqui or not onde or _locais.norm(onde) != aqui:
            break
        falas.append(e.get("text") or "")
    return "\n".join(f for f in [resposta or "", *falas] if f)


def _campo_pronto(sess: dict, resposta: str = "") -> None:
    """A resposta do Mestre acabou: a luta que ele abriu ganha áreas, se ele não
    as deu, e a tela pode jogá-la."""
    from rpg import figuras
    from rpg.tools_dnd import dividir_o_campo_se_faltou
    try:
        dividir_o_campo_se_faltou(_narracao_daqui(resposta))
        figuras.guardar_falas(resposta)
    finally:
        sess["montando"] = False


def _linha_do_recap(e: dict) -> str:
    """
    Uma entrada do histórico no resumo de retomada.

    Mensagem interna vai só como registro, sem o corpo. O recap da tela
    tática traz "conceda XP a cada membro do grupo com grant_xp()"; repassado
    inteiro ao retomar, o mestre obedecia de novo e o grupo ganhava o XP do
    mesmo monstro duas vezes.
    """
    texto = e.get("text", "") or ""
    tipo = e.get("interno")
    if tipo:
        primeira = texto.strip().split("\n", 1)[0][:160]
        if tipo == "tela":
            desfecho = next((l.strip() for l in texto.split("\n")
                             if l.strip().lower().startswith("desfecho:")), "")
            desfecho = desfecho.split(".")[0] if desfecho else ""
            primeira = primeira.split("]")[0] + "]" if "]" in primeira else primeira
            corpo = f"{primeira}{' ' + desfecho + '.' if desfecho else ''} (já resolvido e narrado)"
        else:
            corpo = f"{primeira} (já resolvido)"
        return f"[Sistema]: {corpo}"
    quem = "Jogador" if e.get("role") == "user" else "Mestre"
    return f"[{quem}]: {texto}"


def _is_npc(name: str) -> bool:
    """Retorna True se o personagem não é membro do grupo (é NPC/inimigo)."""
    party_names = {
        m.get("name", "").lower().strip()
        for m in memory.campaign.get("party", [])
    }
    return name.lower().strip() not in party_names

# ---------------------------------------------------------------------------
# Chat com SSE
# ---------------------------------------------------------------------------

@app.route("/api/chat", methods=["POST"])
@require_auth
def chat():
    user_id = g.user_id

    # Rate limit por usuário — /api/chat aciona a LLM (custo/token). Barra
    # abuso e contém o dano de um token roubado. 40 mensagens / 5 min.
    limited = _rate_guard(f"chat:user:{user_id}", 40, 300)
    if limited:
        return limited

    sess    = _sessions.get(user_id)
    if not sess:
        return jsonify({"error": "Sessão não iniciada"}), 400

    if rapida.acabou():
        return jsonify({"error": "A missão terminou. Veja o resultado dela.", "fim": True}), 409

    if _em_turno(sess):
        return jsonify({"error": "O Mestre ainda está respondendo. Espere a resposta chegar."}), 409

    runner    = sess["runner"]
    model_id  = sess.get("model_id", "")

    texto     = request.json.get("message", "").strip()
    registrar = request.json.get("registrar", True)
    interno   = _tipo_de_mensagem_interna(texto, request.json.get("interno"))
    if not texto:
        return jsonify({"error": "Mensagem vazia"}), 400

    texto_agente = texto
    # O dado que o Mestre pediu: se o pedido dizia quem, o quê e a CD, o motor
    # faz a conta agora e o Mestre já recebe o resultado (rpg/dado.py).
    pedido_do_dado = sess.pop("pedido_do_dado", None)
    teste_resolvido = dado.resolver(texto, pedido_do_dado)
    if dado.rolado(texto) and memory.campaign.get("dnd_mode", False):
        texto_agente += dado.recado(teste_resolvido, pedido_do_dado)
    # O jogador pediu outro texto para a última cena: a conversa do Mestre ainda
    # tem o antigo.
    reescrita = sess.pop("fala_nova", None)
    if reescrita:
        texto_agente = ("[A SUA ÚLTIMA FALA FOI REESCRITA A PEDIDO DO JOGADOR. Os fatos são os mesmos; as palavras "
                        f"que valem são estas:]\n{reescrita}\n[FIM DA FALA REESCRITA]\n\n{texto_agente}")

    if registrar:
        entrada = {"role": "user", "text": texto}
        if interno:
            entrada["interno"] = interno
        memory.campaign["conversation_history"].append(entrada)

    result_q = queue.Queue()
    MAX_RETRIES = 3

    WRITE_TOOLS = {
        "save_character", "offer_loot", "set_character_location", "add_character_knowledge", "save_location", "save_event", "set_flag",
        "add_diary_entry", "update_character_status", "update_story_summary",
        "update_world_state", "add_party_member", "remove_party_member", "clear_flag",
    }

    # Estado de combate ANTES desta resposta (para comparação na verificação)
    _combat_was_active = (memory.campaign.get("combat_state") or {}).get("is_active", False)

    # Personagens já MORTOS antes deste turno — usado pela trava de coerência.
    # Capturado aqui (antes do agente rodar) para não acusar falso-positivo no
    # próprio turno em que um inimigo morre (sua última ação pode ser narrada).
    # O mesmo critério do aviso da barra (validator.morto): "morta",
    # "morto em combate" e "assassinado" também contam. Antes era só "morto"
    # exato, e a Selene "morta" passava pelo verificador sem ser vista.
    _dead_before = {
        (c.get("name") or "").lower().strip()
        for c in memory.campaign.get("characters", {}).values()
        if _esta_morto(c.get("status")) and c.get("name")
    }
    # Quem caiu na luta que este turno narra estava vivo nela: contar os golpes
    # dele não é morto agindo como vivo. Cada fim de combate refazia a cena e
    # ainda deixava um aviso na barra.
    _dead_before -= _mortos_da_luta_narrada(texto)
    # O lugar ANTES deste turno: se a narração levou o grupo para outro lugar e
    # ele continua o mesmo depois das ferramentas e do fechamento do turno, o
    # verificador cobra (_cobranca_de_lugar).
    _lugar_antes = memory.campaign.get("current_location") or ""
    _itens_antes = _itens_custom()
    rapida.comecar_turno()
    # A hora ANTES deste turno, para a hora que a narração mostra acertar o
    # relógio (rpg/hora_narrada.py). O descanso da tela já o fez andar: a cena
    # que o narra começa na hora em que o grupo deitou.
    from rpg.tools_dnd import _agora_em_horas, condicoes_com_prazo, minutos_do_mundo
    _condicoes_antes, _minutos_antes = condicoes_com_prazo(), minutos_do_mundo()
    _relogio_antes = _agora_em_horas()
    if texto.lstrip().startswith("[DESCANSO RESOLVIDO"):
        _relogio_antes -= 8 if "longo" in texto.lower() else 1
    # Os acontecimentos que já havia: os de depois são os deste turno
    # (_perguntar_repetidos).
    _quantos_eventos = len(memory.campaign.get("events") or [])

    adk_user    = sess.get("adk_user", str(user_id))
    adk_session = sess.get("adk_session", f"{user_id}::sessao")

    # run_agent recebe outro texto na correção; o dado é o da mensagem original.
    mensagem_do_jogador = texto

    async def run_agent(texto: str):
        import random
        # Re-vincula o contexto de memória DENTRO da corrotina do agente.
        # O ContextVar definido na thread Flask (via require_auth) NÃO
        # propaga para a Task no loop de fundo — então fixamos aqui, no
        # contexto desta Task, garantindo que as tools operem na campanha
        # do usuário correto.
        memory.bind_request(user_id)
        # O ritmo das chamadas deste turno (rpg/ritmo.py): a janela de tokens
        # por minuto da chave e o aviso na tela quando o Mestre precisa esperar.
        _ritmo.vincular(sess.get("cota", ""), model_id,
                        avisar=lambda texto_aviso: result_q.put(("retrying", texto_aviso)))
        dado.ligar(mensagem_do_jogador, teste_resolvido, pedido_do_dado)
        msg          = gtypes.Content(role="user", parts=[gtypes.Part(text=texto)])
        MAX_RETRIES  = 5

        _dbg("\n" + "═" * 70)
        _dbg(f"[AGENTE] Novo turno  |  usuário={adk_user}  campanha={memory.campaign.get('name', '?')}")
        _dbg(f"   ▶ Entrada: {_short(texto, 300)}")
        _dbg("─" * 70)

        # Ferramentas que JÁ mexeram no jogo em tentativas que caíram. Reenviar
        # a fala do jogador depois disso convida o mestre a refazer tudo
        # (criar os goblins e rolar a iniciativa de novo).
        escritas_feitas: set = set()

        for attempt in range(MAX_RETRIES):
            full         = ""
            tools_called = set()
            if attempt > 0:
                _dbg(f"[AGENTE] Tentativa {attempt + 1}/{MAX_RETRIES} (retry após erro recuperável)")
            try:
                async for event in runner.run_async(
                    user_id=adk_user, session_id=adk_session, new_message=msg
                ):
                    if event.content and event.content.parts:
                        for part in event.content.parts:
                            fc = getattr(part, "function_call", None)
                            if fc and getattr(fc, "name", None):
                                name = fc.name
                                args = dict(fc.args) if fc.args else {}
                                kind = "write" if name in WRITE_TOOLS else "read"
                                tools_called.add(name)
                                # Debug: o agente DECIDIU agir sobre o ambiente.
                                icon     = "WRITE" if kind == "write" else "READ "
                                args_str = ", ".join(f"{k}={_short(v, 60)}" for k, v in args.items())
                                _dbg(f"  [AÇÃO ] {icon} → {name}({args_str})")
                                result_q.put(("tool_call", {"name": name, "args": args, "kind": kind}))

                            fr = getattr(part, "function_response", None)
                            if fr and getattr(fr, "name", None):
                                resp_dict = dict(fr.response) if fr.response else {}
                                conteudo  = resp_dict.get("result", "")
                                # Debug: o ambiente RESPONDEU à ação (observação).
                                if fr.name in _CONTEXT_TOOLS:
                                    # Percepção: é exatamente o que informa o agente
                                    # sobre personagens, local, eventos e flags.
                                    # Mostra o bloco COMPLETO (não truncado).
                                    _dbg(f"  [OBSERV] {fr.name} → PERCEPÇÃO DA CENA (contexto que o agente lê):")
                                    _dbg_block(conteudo)
                                else:
                                    # Limite maior aqui para não esconder marcações
                                    # importantes que vêm no fim do texto (ex.: morte,
                                    # "INCONSCIENTE", XP concedido, level up).
                                    _dbg(f"  [OBSERV] {fr.name} → {_short(conteudo, 600)}")
                                if conteudo:
                                    visible = _resultado_para_a_tela(fr.name, conteudo)
                                    if visible:
                                        result_q.put(("tool_result", {"tool_name": fr.name, "content": visible}))

                    if event.usage_metadata:
                        um = event.usage_metadata
                        # cached_content_token_count: parte do prompt servida
                        # do cache do provedor. Os ~11k tokens de schema das
                        # ferramentas ficam no INÍCIO da requisição, então são
                        # o bloco mais cacheável que existe — este contador é
                        # o que diz se eles estão custando 100% ou uma fração.
                        cached = int(getattr(um, "cached_content_token_count", 0) or 0)
                        prompt = int(um.prompt_token_count or 0)
                        usage = {
                            "prompt_tokens":     prompt,
                            "candidates_tokens": um.candidates_token_count,
                            "total_tokens":      um.total_token_count,
                            "cached_tokens":     cached,
                            # Fração do prompt que veio do cache, em [0,1].
                            "cache_hit_ratio":   round(cached / prompt, 3) if prompt else 0.0,
                            # Tokens de raciocínio (modelos com thinking).
                            "thoughts_tokens":   int(getattr(um, "thoughts_token_count", 0) or 0),
                        }
                        _cache_str = (
                            f" | cache={cached} ({usage['cache_hit_ratio']:.0%} do prompt)"
                            if cached else " | cache=0 nada aproveitado"
                        )
                        _dbg(
                            f"  [TOKENS] prompt={usage['prompt_tokens']} "
                            f"resposta={usage['candidates_tokens']} "
                            f"total={usage['total_tokens']}{_cache_str}"
                        )
                        result_q.put(("quota_update", usage))

                    if event.is_final_response() and event.content and event.content.parts:
                        for part in event.content.parts:
                            if part.text and not getattr(part, "thought", False):
                                full += part.text

                if not full.strip():
                    full = "*(O Mestre observa os registros em silêncio por um momento, parecendo organizar as memórias da aventura...)*"

                _dbg("─" * 70)
                _dbg(f"[AGENTE] Resposta final ({len(tools_called)} ferramenta(s) usada(s): "
                     f"{', '.join(sorted(tools_called)) or 'nenhuma'})")
                _dbg(f"   {_short(full, 400)}")
                _dbg("═" * 70 + "\n")

                result_q.put(("done", {
                    "text":              full,
                    "tools_called":      tools_called,
                    "combat_was_active": _combat_was_active,
                    "dead_before":       _dead_before,
                    "lugar_antes":       _lugar_antes,
                }))
                return

            except Exception as exc:
                err          = str(exc).lower()
                is_retryable = any(k in err for k in (
                    "overloaded", "429", "503", "500", "504",
                    "rate limit", "quota", "resource exhausted", "deadline",
                ))
                # O tempo certo para tentar de novo (rpg/ritmo.py): o que o
                # Gemini pede no erro, ou o que falta para o minuto passar no
                # limite de tokens por minuto. Antes era 2, 4, 8, 16 s para
                # tudo, e o limite por minuto não passa em 2 segundos.
                wait = (_ritmo.espera_para_tentar_de_novo(str(exc), attempt, sess.get("cota", ""), model_id)
                        if is_retryable else None)
                if is_retryable and wait is None:
                    result_q.put(("error", "O limite DIÁRIO de uso do modelo acabou para esta chave de "
                                           "API. Ele volta amanhã; até lá, dá para trocar de modelo no menu."))
                    return
                if is_retryable and attempt < MAX_RETRIES - 1:
                    escritas_feitas |= {t for t in tools_called if not _so_le(t)}
                    if escritas_feitas:
                        msg = gtypes.Content(role="user", parts=[gtypes.Part(
                            text=_mensagem_de_retomada(texto, escritas_feitas))])
                    wait += random.uniform(0, 1)
                    motivo = ("Limite de tokens por minuto do modelo" if _ritmo.e_limite_por_minuto(str(exc))
                              else "Mestre ocupado")
                    result_q.put(("retrying", f"{motivo} (Tentativa {attempt + 1}/{MAX_RETRIES}). Retomando em {wait:.0f}s..."))
                    await asyncio.sleep(wait)
                else:
                    result_q.put(("error", f"O RPG AGENT silenciou: {str(exc)}"))
                    return

    if teste_resolvido:
        result_q.put(("tool_result", {"tool_name": "make_skill_check", "content": teste_resolvido}))

    # Inicia a thread e atrela um "capturador de desastres" a ela
    future = asyncio.run_coroutine_threadsafe(run_agent(texto_agente), _loop)

    def on_thread_done(fut):
        try:
            fut.result()
        except Exception as e:
            result_q.put(("error", f"Erro fatal interno na thread da IA: {e}"))

    future.add_done_callback(on_thread_done)

    def generate():
        # Uma gravação por turno. Cada ferramenta do motor chama
        # save_campaign() ao terminar, e um turno com cinco ações gravava sete
        # vezes o documento inteiro (169 KB cada), lendo o banco antes de cada
        # uma. Aqui as gravações do turno viram uma só, no fim — e o `finally`
        # do escopo grava mesmo se o turno morrer no meio ou o jogador fechar
        # a aba.
        sess["em_turno"], sess["montando"] = time.time(), not _combat_was_active
        turno = _turno()
        try:
            with memory.gravacao_adiada():
                try:
                    for pedaco in turno:
                        yield pedaco
                except GeneratorExit:
                    # Quem jogava recarregou ou fechou a página. O Mestre já está
                    # respondendo: o turno vai até o fim e entra na conversa, e
                    # quem volta o encontra pronto (/api/session/atual).
                    for _ in turno:
                        pass
                    raise
                finally:
                    # O turno que caiu no meio também pode ter aberto uma luta.
                    _campo_pronto(sess)
        finally:
            sess["em_turno"] = 0

    def _turno():
        correction_attempted = False   # Máximo de 1 correção por resposta
        # O que fica gravado com a fala do Mestre (rpg/database.py, coluna
        # `bastidores`): as ferramentas da resposta E da correção, e o que o
        # verificador cobrou. Sem isso, medir um verificador com campanha real
        # esbarrava em não saber se o Mestre rolou o dado naquele turno.
        ferramentas_do_turno: set = set()
        cobrancas_do_turno: list = []
        # As ferramentas que o Mestre chamou de verdade (sem as do fechamento)
        # e o fechamento da resposta reprovada: com os dois, o bloco da
        # correção não registra o mesmo turno outra vez (rpg/epilogo.py). O
        # descanso resolvido na tela já fez o relógio andar.
        chamadas_do_turno: set = ({"long_rest"} if texto.lstrip().startswith("[DESCANSO RESOLVIDO")
                                  else set())
        registro_anterior = None
        # O julgamento dos mortos (Gemini Decision) feito pelo verificador,
        # para o aviso da barra lateral; e quem já estava morto antes da
        # PRIMEIRA resposta (a correção roda depois de mortes do turno).
        juizo_do_turno: dict = {}
        mortos_antes_do_turno = None
        cartoes: set = set()   # o mesmo resultado, na resposta e na correção, é um cartão só

        while True:
            try:
                kind, content = result_q.get(timeout=120)

                if kind == "retrying":
                    yield f"data: {json.dumps({'type': 'retrying', 'content': content})}\n\n"

                elif kind == "tool_call":
                    yield f"data: {json.dumps({'type': 'tool_call', 'tool': content})}\n\n"

                elif kind == "tool_result":
                    if correction_attempted and content["content"] in cartoes:
                        continue
                    cartoes.add(content["content"])
                    yield f"data: {json.dumps({'type': 'tool_result', 'tool_name': content['tool_name'], 'content': content['content']})}\n\n"

                elif kind == "quota_update":
                    yield f"data: {json.dumps({'type': 'quota', 'content': content})}\n\n"

                elif kind == "error":
                    yield f"data: {json.dumps({'type': 'error', 'content': content})}\n\n"
                    return

                elif kind == "done":
                    response_text      = content["text"]
                    tools_called       = set(content.get("tools_called", set()))
                    if teste_resolvido:
                        tools_called.add("make_skill_check")
                    combat_was_active  = content.get("combat_was_active", False)
                    dead_before        = content.get("dead_before", set())
                    lugar_antes        = content.get("lugar_antes")
                    if mortos_antes_do_turno is None:
                        mortos_antes_do_turno = set(dead_before)

                    # ── Eco do motor ──────────────────────────────────────
                    # O mestre às vezes copia para dentro da narração o bloco
                    # que acabou de ler ("COMBATE ATIVO — ESTADO ATUAL",
                    # "INSTRUÇÃO CRÍTICA", o retrato da cena). Pedir para não
                    # fazer isso não basta — a instrução já pede. Aqui o eco
                    # sai antes de o texto chegar à tela E ao histórico.
                    response_text, ecos = eco.tirar_ecos(response_text)
                    if ecos:
                        _dbg(f"  [ECO] cortado do texto do mestre: {ecos}")

                    # ── Fechamento do turno ───────────────────────────────
                    # O mestre anota no fim o que mudou na cena; aqui o bloco
                    # sai do texto (o jogador não vê) e vira chamada de
                    # ferramenta. É o conserto do esquecimento medido: ele
                    # registra DEPOIS de narrar, não prevendo o que vai narrar.
                    chamadas_do_turno |= set(tools_called)
                    response_text, registro = epilogo.processar(
                        response_text, chamadas_do_turno, registro_anterior,
                        relogio_antes=_relogio_antes)
                    registro_anterior = registro
                    tools_called = set(tools_called) | {
                        c.split("(")[0] for c in registro["feitos"]}
                    if registro["feitos"] or registro["recusados"]:
                        _dbg(f"  [FECHAMENTO] feitos: {registro['feitos']}"
                             + (f" | recusados: {registro['recusados']}"
                                if registro["recusados"] else ""))
                    medicao.registrar_turno(texto, tools_called, registro)
                    ferramentas_do_turno |= set(tools_called)
                    # Corre junto com o verificador; na correção, a cena nova
                    # substitui a velha e a pergunta é refeita.
                    repetidos = _perguntar_repetidos(_quantos_eventos, sess.get("chave_google", ""))

                    # ── Loop de verificação pós-resposta ──────────────────
                    if not correction_attempted:
                        mech_violations = _verify_agent_response(
                            response_text, tools_called, combat_was_active, dead_before,
                            chave_google=sess.get("chave_google", ""),
                            mensagem_jogador=texto,
                            juizo=juizo_do_turno,
                            lugar_antes=lugar_antes,
                            itens_antes=_itens_antes,
                        ) + _check_dado_ignorado(texto, pedido_do_dado, tools_called)
                        if mech_violations:
                            correction_attempted = True
                            correction_prompt    = _build_correction_prompt(mech_violations, tools_called)
                            cobrancas_do_turno   = [_short(v, 200) for v in mech_violations]

                            _dbg("\n" + "=" * 70)
                            _dbg(f"[VERIFICADOR] {len(mech_violations)} violação(ões) detectada(s) "
                                 f"— a resposta do agente quebrou regras mecânicas:")
                            for v in mech_violations:
                                _dbg(f"     • {_short(v, 160)}")
                            _dbg("[VERIFICADOR] Re-injetando o seguinte prompt de correção no agente:")
                            _dbg("┌" + "─" * 68)
                            for line in correction_prompt.splitlines():
                                _dbg("│ " + line)
                            _dbg("└" + "─" * 68)
                            _dbg("=" * 70 + "\n")

                            # Notifica o frontend que está corrigindo
                            yield f"data: {json.dumps({'type': 'correction', 'violations': mech_violations})}\n\n"

                            # Re-executa o agente com a mensagem de correção
                            corr_future = asyncio.run_coroutine_threadsafe(
                                run_agent(correction_prompt), _loop
                            )
                            corr_future.add_done_callback(on_thread_done)
                            continue   # Continua lendo da fila — a correção vai colocar novo "done"

                    # ── O que a cena deixa na campanha ─────────────────────
                    # Quem estava nela e se ela já estava na linha do tempo.
                    # A resposta corrigida não passou pelo verificador: quem
                    # está na cena dela é perguntado aqui.
                    da_cena = juizo_do_turno if juizo_do_turno.get("texto") == response_text else None
                    if da_cena is None and sess.get("chave_google"):
                        pessoas = _pessoas_a_conferir(response_text, texto)
                        sem_nome = _sem_nome_a_conferir(response_text, texto)
                        da_cena = (decisao.missoes(texto, response_text, sess["chave_google"], [],
                                                   nova=False, pessoas=pessoas,
                                                   vivos=_vivos_a_conferir(pessoas, sem_nome), como=sem_nome)
                                   if pessoas or sem_nome else None)
                    presentes = (da_cena or {}).get("presentes") or {}
                    _registrar_mortes(registro, (da_cena or {}).get("morreram") or [])
                    if presentes:
                        _registrar_presentes(registro, response_text, presentes,
                                             mortos_antes_do_turno or set(), lugar_antes)
                    _juntar_repetidos(repetidos, registro)

                    # Fora da luta, o tempo da cena gasta a duração das condições.
                    from rpg.tools_dnd import passar_condicoes_fora_da_luta
                    passou = passar_condicoes_fora_da_luta(
                        _condicoes_antes, minutos_do_mundo() - _minutos_antes)
                    if passou:
                        registro["avisos"] = list(registro.get("avisos") or []) + passou

                    # Luta aberta sem áreas no campo: o motor divide. Daqui em
                    # diante ela pode ser jogada.
                    _campo_pronto(sess, response_text)
                    from rpg import bestiario, mundo
                    novas = bestiario.paginas_novas() if mundo.e_do_genero() else []
                    if novas:
                        registro["avisos"] = list(registro.get("avisos") or []) + [
                            f"{'Nova página' if len(novas) == 1 else 'Novas páginas'} no bestiário: {', '.join(novas)}."]

                    # ── Conclusão normal ───────────────────────────────────
                    if registrar and response_text:
                        memory.campaign["conversation_history"].append(
                            _fala_do_mestre(response_text, ferramentas_do_turno,
                                            cobrancas_do_turno)
                        )
                        memory.save_campaign()
                    elif (response_text and not response_text.startswith("*(O Mestre observa os registros")
                          and not memory.campaign.get("conversation_history")):
                        # A abertura não é registrada como turno, mas a cena é a
                        # primeira da história: fora da conversa, quem recarregava a
                        # página via o jogo começar de novo, com outra cena.
                        memory.campaign.setdefault("conversation_history", []).append(
                            _fala_do_mestre(response_text, ferramentas_do_turno, cobrancas_do_turno))
                        memory.save_campaign()
                    sess["abriu"] = True

                    # O julgamento só vale para o texto que foi julgado: a
                    # resposta corrigida não passa de novo pelo verificador.
                    julgados = (juizo_do_turno.get("mortos_julgados") or {}
                                if juizo_do_turno.get("texto") == response_text else {})
                    result = validate(response_text, mortos={
                        "antes": mortos_antes_do_turno or set(), "julgados": julgados})
                    violations = [
                        {"severity": v.severity, "rule": v.rule, "message": v.message,
                         "detail": v.detail, "titulo": v.titulo, "jogador": v.jogador}
                        for v in result.violations
                    ]
                    # Só para o mestre (validator.SO_PARA_O_MESTRE): o jogador
                    # não tem como fazer o relógio andar.
                    # Fecha o ciclo da manutenção de memória.
                    #
                    # Estes avisos ("Fulano parece novo mas não foi salvo",
                    # "local X não registrado") só chegavam ao JOGADOR, que não
                    # pode fazer nada com eles — quem esqueceu foi o mestre.
                    # Guardados aqui, o provedor de instrução os devolve ao
                    # agente no turno seguinte, junto com há quantos turnos o
                    # resumo, o diário e o local não são atualizados. Custa
                    # zero chamada de API: a instrução é recomputada de todo
                    # jeito a cada turno.
                    if registrar:
                        memory.avancar_turno()
                        # As RECUSAS do fechamento entram aqui também, e essa
                        # é a parte que faltava: o mestre escreveu a mesma
                        # prosa em `fato:` durante CINCO turnos porque nada
                        # nunca lhe disse que o campo não era aquele. A recusa
                        # ia para o log e para a medição, e morria ali.
                        memory.campaign["_pendencias"] = (
                            [f"O fechamento do turno anterior recusou: {r}"
                             for r in (registro.get("recusados") or [])[:3]]
                            + [v["message"] for v in violations
                               if v["rule"] in ("unsaved_character", "unknown_location")
                               + SO_PARA_O_MESTRE]
                        )[:6]
                        # O fechamento do turno só conserta o esquecimento se
                        # ele VIER. Na primeira medição real ele veio em 3 de
                        # 6 respostas, então a conta de quantas vezes seguidas
                        # ele faltou volta ao mestre no turno seguinte — é
                        # fato contado, não suspeita de heurística.
                        memory.campaign["_sem_fechamento"] = (
                            0 if registro.get("tinha_bloco")
                            else int(memory.campaign.get("_sem_fechamento") or 0) + 1)
                        memory.save_campaign()

                    # Missão rápida: passou de etapa, ou acabou.
                    da_missao = rapida.depois_do_turno(texto)
                    if da_missao:
                        memory.save_campaign()

                    yield f"data: {json.dumps({'type': 'text', 'content': response_text})}\n\n"

                    # O que o fechamento do turno registrou vai para o chat,
                    # DEPOIS da cena, num cartão só.
                    #
                    # Antes só a relação avisava, com o argumento de que o
                    # resto "aparece sozinho na barra e no mapa". Não aparece:
                    # o jogador viu a Nyx entrar na campanha e nada acontecer
                    # no chat. O que CRIA alguma coisa que ele pode ir olhar
                    # — ficha, lugar no mapa, acontecimento na linha do tempo,
                    # página de diário, capítulo novo — avisa.
                    #
                    # Continuam calados local, tempo e fato: o primeiro e o
                    # segundo a barra já mostra o tempo todo, e o terceiro é
                    # bandeira de motor, que não é assunto do jogador.
                    if registro.get("avisos"):
                        pacote = json.dumps({"type": "tool_result",
                                             "tool_name": "fechamento",
                                             "content": "\n".join(registro["avisos"])})
                        yield f"data: {pacote}\n\n"

                    # O mestre pediu o dado ao jogador: abre a bandeja. Ela
                    # existe desde sempre atrás de um ícone ao lado do campo
                    # de texto, e foi usada ZERO vezes numa campanha de 91
                    # turnos. Agora que a regra obriga o mestre a pedir o d20
                    # em vez de inventar o resultado, esconder a bandeja
                    # seria trocar um problema por um atrito.
                    pediu = _PEDIU_O_DADO_RE.search(response_text or "")
                    if pediu:
                        pedido = dado.ler_pedido(response_text, pediu.start())
                        if memory.campaign.get("dnd_mode", False):
                            sess["pedido_do_dado"] = pedido
                        pacote = json.dumps({"type": "pede_dado",
                                             **{k: pedido[k] for k in ("cd", "quem", "teste", "bonus", "desvantagem")}})
                        yield f"data: {pacote}\n\n"

                    # Para a tela vai o texto do JOGADOR: o painel dele falava
                    # de ferramentas ("o agente deveria ter chamado
                    # save_character"), que é recado de mestre. Aviso sem
                    # texto de jogador fica só nas pendências.
                    do_jogador = validator_para_o_jogador(violations)
                    if do_jogador:
                        yield f"data: {json.dumps({'type': 'violations', 'violations': do_jogador})}\n\n"

                    # Safety net: verifica level ups que o LLM pode ter perdido
                    leveled_up = _check_all_level_ups()
                    if leveled_up:
                        yield f"data: {json.dumps({'type': 'level_up', 'characters': leveled_up})}\n\n"

                    if da_missao:
                        yield f"data: {json.dumps({'type': 'missao_rapida', **da_missao})}\n\n"

                    # Só a última fala da conversa pode ser reescrita: a saudação de
                    # quem retoma a campanha não entra nela.
                    falas = memory.campaign.get("conversation_history") or []
                    da_vez = bool(falas and response_text and falas[-1].get("role") == "assistant"
                                  and falas[-1].get("text") == response_text)
                    yield f"data: {json.dumps({'type': 'done', 'reescrever': da_vez})}\n\n"
                    return

            except queue.Empty:
                yield f"data: {json.dumps({'type': 'error', 'content': 'Timeout: A API da IA não respondeu em 120s. Verifique sua conexão ou se o serviço está operante.'})}\n\n"
                return

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )

# ---------------------------------------------------------------------------
# Reescrever a última fala do Mestre: só o texto
# ---------------------------------------------------------------------------

def _pedido_de_reescrita(fala: str, mensagem: str, anterior: str, pedido: str) -> str:
    genero = get_campaign_config(memory.campaign.get("campaign_type") or "fantasia",
                                 bool(memory.campaign.get("dnd_mode")))["label"]
    return (
        f"Você é o Mestre de uma campanha de RPG ({genero}), em português do Brasil. Quem joga não gostou de como a "
        "última cena foi ESCRITA e quer outro texto para a MESMA cena.\n\n"
        "O QUE NÃO PODE MUDAR: tudo o que aconteceu e o resultado de cada coisa (quem acertou, errou, se feriu, morreu, "
        "ganhou ou perdeu algo), quem está presente, o lugar, a hora, os nomes, os números, o que cada um disse de "
        "importante, as pistas e onde a cena termina. Não resolva nada que estava em aberto, não acrescente "
        "acontecimento, item, pessoa nem informação, e não decida pelo jogador. Se o texto pede um teste ou um dado, "
        "peça o mesmo, com as mesmas palavras e a mesma CD.\n"
        "O QUE MUDA: as palavras, as imagens, o ritmo, por onde a cena começa. Não repita frases do texto atual, e use "
        "a mesma formatação (negrito nos nomes, itálico, parágrafos).\n"
        + (f"O QUE O JOGADOR PEDIU PARA O TEXTO: \"{pedido}\". Vale só para o jeito de escrever: se pedir para mudar "
           "o que aconteceu, ignore essa parte.\n" if pedido else "")
        + (f"\nA CENA DE ANTES (só para o tom, não reescreva):\n{anterior[-900:]}\n" if anterior else "")
        + (f"\nO QUE O JOGADOR FEZ:\n{mensagem[:3000]}\n" if mensagem else "")
        + f"\nO TEXTO A REESCREVER:\n{fala}\n\nResponda só com o texto novo, sem comentário nem título.")


def _trocar_a_ultima_fala(sess: dict, nova: str) -> None:
    """Põe `nova` no lugar da última fala do Mestre, na memória e no banco."""
    conversa = memory.campaign["conversation_history"]
    antes = conversa[-1]
    depois = {**antes, "text": nova}
    database.trocar_ultima_fala(g.user_id, memory.current_campaign_name(), antes, depois)
    conversa[-1] = depois
    rapida.fala_trocada(antes, depois)
    sess["fala_nova"] = nova
    memory.save_campaign()


@app.route("/api/chat/reescrever", methods=["POST"])
@require_auth
def reescrever_fala():
    """
    Outro texto para a última fala do Mestre. Só o texto: o pedido vai sem
    ferramentas e fora da conversa do Mestre, então nenhum dado rola de novo e
    nada muda nas fichas, no mapa ou nas missões. {"voltar": true} desfaz.
    """
    data = request.get_json(silent=True) or {}
    sess = _sessions.get(g.user_id)
    if not sess:
        return jsonify({"error": "Sessão não iniciada"}), 400
    if _em_turno(sess):
        return jsonify({"error": "O Mestre ainda está respondendo. Espere a resposta chegar."}), 409
    conversa = memory.campaign.get("conversation_history") or []
    if not conversa or conversa[-1].get("role") != "assistant" or not (conversa[-1].get("text") or "").strip():
        return jsonify({"error": "Não há uma fala do Mestre para reescrever agora."}), 409
    atual = conversa[-1]["text"]

    if data.get("voltar"):
        antiga = sess.get("fala_antiga") or {}
        if antiga.get("no_lugar") != atual:
            return jsonify({"error": "O texto anterior não está mais guardado."}), 409
        nova = antiga["texto"]
    else:
        limited = _rate_guard(f"reescrever:{g.user_id}", 20, 900)
        if limited:
            return limited
        model = modelos.do_pedido(data.get("model") or sess.get("model_id"))
        api_key = sess.get("chave_google") or _chave_do_usuario(data)
        if not api_key:
            return jsonify({"error": SEM_CHAVE, "falta_chave": True}), 400
        mensagem = conversa[-2].get("text", "") if len(conversa) > 1 and conversa[-2].get("role") == "user" else ""
        anterior = next((m.get("text", "") for m in reversed(conversa[:-1]) if m.get("role") == "assistant"), "")
        pedido = " ".join(str(data.get("pedido") or "").split())[:200]
        try:
            nova = _texto_do_modelo(model, _pedido_de_reescrita(atual, mensagem, anterior, pedido), api_key)
        except Exception as e:
            _dbg(f"[REESCREVER] {_short(str(e), 300)}")
            return jsonify({"error": _motivo_da_falha_da_ia(str(e))}), 502
        # A história andou enquanto o texto era escrito: não é mais desta fala.
        conversa = memory.campaign.get("conversation_history") or []
        if _em_turno(sess) or not conversa or conversa[-1].get("text") != atual:
            return jsonify({"error": "A história já seguiu adiante, e o texto ficou como estava."}), 409
        nova = eco.tirar_ecos(epilogo.sem_bloco(re.sub(r"^```\w*\n|\n```$", "", nova.strip())))[0].strip()
        # Pedir (ou deixar de pedir) o dado é regra, e não texto.
        if not nova or any(bool(p.search(nova)) != bool(p.search(atual)) for p in (_PEDIU_O_DADO_RE, _CHECK_NARRADO_RE)):
            return jsonify({"error": "O texto novo não saiu como devia, e o de antes ficou. Tente de novo."}), 502
    try:
        _trocar_a_ultima_fala(sess, nova)
    except Exception as e:
        _dbg(f"[REESCREVER] gravar: {_short(str(e), 300)}")
        return jsonify({"error": "Não deu para gravar o texto novo. O de antes ficou."}), 500
    sess["fala_antiga"] = {"texto": atual, "no_lugar": nova}
    return jsonify({"ok": True, "texto": nova})


# ---------------------------------------------------------------------------
# O que fazer agora: sugestões para quem joga
# ---------------------------------------------------------------------------

@app.route("/api/chat/sugestoes", methods=["POST"])
@require_auth
def sugerir_acoes():
    """
    Ideias do que fazer nesta cena, para pôr no campo de escrever. Só lê: não
    entra na conversa do Mestre nem muda o jogo. A lista fica guardada enquanto
    a cena é a mesma; {"outras": true} pede uma nova.
    """
    data = request.get_json(silent=True) or {}
    sess = _sessions.get(g.user_id)
    if not sess:
        return jsonify({"error": "Sessão não iniciada"}), 400
    if _em_turno(sess):
        return jsonify({"error": "O Mestre ainda está respondendo. Espere a resposta chegar."}), 409
    if (memory.campaign.get("combat_state") or {}).get("is_active"):
        return jsonify({"aviso": "A luta está acontecendo: escolha a sua ação na tela de combate."})
    conversa = [m for m in (memory.campaign.get("conversation_history") or [])[-12:]
                if (m.get("text") or "").strip() and not (
                    m.get("role") == "user" and _tipo_de_mensagem_interna(m["text"], m.get("interno")))]
    if not conversa or conversa[-1].get("role") != "assistant":
        return jsonify({"aviso": "As sugestões aparecem depois que o Mestre falar."})
    cena = conversa[-1]["text"]
    if _PEDIU_O_DADO_RE.search(cena):
        return jsonify({"aviso": "O Mestre está esperando um dado: role no botão ao lado de onde você escreve."})

    guardadas = sess.get("sugestoes") or {}
    vistas = guardadas.get("vistas", []) if guardadas.get("cena") == cena else []
    if vistas and not data.get("outras"):
        return jsonify({"ok": True, "sugestoes": guardadas["lista"]})
    aqui = _lugar_da_cena(memory.campaign)
    genero = get_campaign_config(memory.campaign.get("campaign_type") or "fantasia",
                                 bool(memory.campaign.get("dnd_mode")))["label"]
    prompt = sugestoes.pedido(genero, conversa[-5:], memory.campaign.get("current_location") or "",
                              aqui["pessoas"], _missoes_ativas(), vistas[-12:])
    lista, erro = _json_da_ia(prompt, data, "sugestoes", 30, sugestoes.limpar, "as sugestões")
    if erro:
        return erro
    sess["sugestoes"] = {"cena": cena, "lista": lista, "vistas": vistas + lista}
    return jsonify({"ok": True, "sugestoes": lista})


# ---------------------------------------------------------------------------
# Memória
# ---------------------------------------------------------------------------

def _encontro_da_barra(c: dict):
    """O próximo encontro marcado, para a barra lateral (só no romance)."""
    if (c.get("campaign_type") or "") != "romance":
        return None
    from rpg import encontros
    return encontros.proximo()


def _lugar_da_cena(c: dict) -> dict:
    """
    O que a tela principal diz do lugar além do nome: onde ele fica e quem
    está nele (os vivos, fora do grupo; no romance, sem você).
    """
    from rpg import locais
    aqui = c.get("current_location", "") or ""
    if not aqui:
        return {"dentro_de": "", "pessoas": []}
    eu = locais.norm(c.get("protagonist", "") or "")
    return {"dentro_de": locais.pai_de(aqui),
            "pessoas": [ch["name"] for ch in locais.pessoas_em(aqui)
                        if ch.get("name") and locais.norm(ch["name"]) != eu
                        and (ch.get("status") or "vivo").lower() not in ("morto", "morta")]}


def _config_da_campanha(c: dict) -> dict:
    """
    A configuração de tela da campanha: gênero E regras. /api/memory mandava
    só o gênero, e o rótulo perdia o "· D&D" a cada atualização da barra.
    """
    return get_campaign_config(c.get("campaign_type", "fantasia"), c.get("dnd_mode", False))


@app.route("/api/memory")
@require_auth
def get_memory_state():
    c  = memory.campaign
    ct = c.get("campaign_type", "fantasia")

    all_chars_map = c.get("characters", {})

    # Enriquece cada membro do party com dados completos (sheet, inventario, habilidades)
    # vindos de characters — o array party só guarda {name, role, notes}
    enriched_party = []
    for member in c.get("party", []):
        key  = member.get("name", "").lower().strip().replace("_", " ")
        full = all_chars_map.get(key, {})
        pessoa = {**full, **member}
        if ct == "romance":
            from rpg import relacoes
            pessoa["relacao"] = relacoes.na_barra({**full, "name": member.get("name", "")})
        enriched_party.append(pessoa)

    # NPCs/personagens que já estão no party não aparecem de novo em "Personagens"
    party_keys = {m.get("name", "").lower().strip() for m in c.get("party", [])}
    chars_only = [
        v for k, v in all_chars_map.items()
        if v.get("name", "").lower().strip() not in party_keys
    ]

    return jsonify({
        "campaign_type":    ct,
        "dnd_mode":         c.get("dnd_mode", False),
        "campaign_config":  _config_da_campanha(c),
        "chapter":          c.get("chapter", 1),
        "current_location": c.get("current_location", ""),
        "current_scene":    c.get("current_scene", ""),
        "story_summary":    c.get("story_summary", ""),
        "quest_flags":      c.get("quest_flags", {}),
        "party":            enriched_party,
        "characters":       chars_only,
        "locations":        list(c.get("locations", {}).values()),
        "events":           c.get("events", []),
        "diary":            c.get("diary", []),
        "combat_state":     c.get("combat_state", {
            "is_active":          False,
            "initiative_order":   [],
            "current_turn_index": 0,
            "round":              1,
        }),
        "conversation_history": _historico_para_a_tela(c.get("conversation_history", [])),
        # Onda 4 — o que a tela precisa para mostrar mundo e missões.
        # Campanha antiga não tem essas chaves; o default mantém o front
        # funcionando sem migração nenhuma.
        "relogio":          c.get("relogio", {}),
        "encontro":         _encontro_da_barra(c),
        "lugar":            _lugar_da_cena(c),
        # Quem é "você": a ficha do local, no romance, não lista o protagonista
        # em "Com você".
        "protagonist":      c.get("protagonist", "") or "",
        "quests":           list((c.get("quests") or {}).values()),
        "rapida":           rapida.para_a_barra(),
    })


@app.route("/api/diary/book", methods=["GET"])
@require_auth
def diary_book_route():
    """O diário como livro, capítulo a capítulo (ver rpg/diario.py)."""
    from rpg import diario
    return jsonify(diario.diary_snapshot())


@app.route("/api/diary/move-event", methods=["POST"])
@require_auth
def diary_move_event_route():
    """Põe um evento sem capítulo (ou no capítulo errado) no capítulo certo."""
    from rpg import diario
    d = request.json or {}
    r = diario.mover_evento(d.get("index"), d.get("chapter"))
    return jsonify({**r, "book": diario.diary_snapshot()}), (200 if r["ok"] else 400)


@app.route("/api/diary/export", methods=["POST"])
@require_auth
def export_diary():
    content  = memory.export_diary_md()
    nome     = memory.campaign.get("name") or "campanha"
    # Só letras, números, espaço, hífen e sublinhado: o nome vai num cabeçalho.
    seguro   = "".join(c for c in nome if c.isalnum() or c in " _-").strip() or "campanha"
    filename = f"{seguro}.diario.md"
    return Response(
        content,
        mimetype="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _extrair_json_da_ia(raw: str) -> dict:
    """
    O objeto JSON de uma resposta de modelo, mesmo com texto em volta.

    Só tirar as cercas do começo e do fim não bastava: "Aqui está o mundo da
    sua campanha:" antes do JSON, comum em modelo que conversa, virava erro
    500 e a geração inteira se perdia. Tenta, nesta ordem: o texto inteiro, o
    bloco entre cercas de markdown, e do primeiro "{" ao último "}".
    Levanta ValueError com uma mensagem para o jogador quando nada serve.
    """
    texto = (raw or "").strip()
    candidatos = [texto]
    cerca = re.search(r"```(?:json)?\s*(.*?)```", texto, re.S)
    if cerca:
        candidatos.append(cerca.group(1).strip())
    ini, fim = texto.find("{"), texto.rfind("}")
    if ini != -1 and fim > ini:
        candidatos.append(texto[ini:fim + 1])
    for c in candidatos:
        try:
            dados = json.loads(c)
        except (json.JSONDecodeError, ValueError):
            continue
        if isinstance(dados, dict):
            return dados
    cortada = ini != -1 and (fim == -1 or texto.count("{") > texto.count("}"))
    raise ValueError(
        "A IA devolveu uma resposta incompleta (cortada antes do fim). Tente gerar de novo."
        if cortada else
        "A IA não devolveu o mundo no formato esperado. Tente gerar de novo."
    )


def _campos_do_genero(valor) -> list[dict]:
    """
    Os campos de personagem do gênero (THEME_CHAR_FIELDS do wizard), como o
    menu os manda: só o que o prompt usa, com tamanho limitado. A lista mora no
    menu, que é quem desenha os campos; aqui ela só vira texto do prompt.
    """
    saida = []
    for c in (valor if isinstance(valor, list) else [])[:8]:
        if not isinstance(c, dict) or not re.fullmatch(r"[a-z_]{1,30}", str(c.get("id") or "")):
            continue
        campo = {"id": c["id"], "tipo": c.get("type") if c.get("type") in ("select", "text", "textarea", "number") else "text",
                 "rotulo": " ".join(str(c.get("label") or "").split())[:60],
                 "dica": " ".join(str(c.get("hint") or "").split())[:120],
                 "opcoes": [" ".join(str(o).split())[:40] for o in (c.get("options") or [])
                            if isinstance(o, str) and o.strip()][:15]}
        for k in ("min", "max"):
            if isinstance(c.get(k), (int, float)) and not isinstance(c.get(k), bool):
                campo[k] = c[k]
        saida.append(campo)
    return saida


def _campo_no_schema(c: dict) -> str:
    """Um campo de 'extras' no JSON pedido à IA: opções, faixa ou o que ele é."""
    if c["tipo"] == "select" and c["opcoes"]:
        return json.dumps(c["id"]) + ":" + json.dumps("<" + "|".join(c["opcoes"]) + ">", ensure_ascii=False)
    if c["tipo"] == "number":
        faixa = f'{c.get("min", 0)} a {c["max"]}' if "max" in c else f'número, mínimo {c.get("min", 0)}'
        return f'{json.dumps(c["id"])}:<{faixa}: {c["rotulo"]}>'
    texto = c["rotulo"] + (f" ({c['dica']})" if c["dica"] else "")
    return json.dumps(c["id"]) + ":" + json.dumps(f"<{texto}>", ensure_ascii=False)


# ---------------------------------------------------------------------------
# O modelo melhor para criar o mundo
#
# Criar o mundo é UMA chamada por campanha, e o que ela gera (locais, NPCs,
# facções, a verdade das lendas) entra nas instruções do Mestre em todos os
# turnos depois. É onde um modelo maior rende mais — e o único lugar em que a
# cota grátis dele cabe: o Gemini 4 Hydrogen tem uns 20 pedidos por dia,
# contra uns 500 do Flash-Lite, e um turno de narração gasta 2 a 4 pedidos.
#
# Num teste com a mesma ideia, o Flash-Lite mandou o vilão sem nome e com uma
# raça fora da lista (um aboleth, desafio 10, para um grupo iniciante); o
# Hydrogen amarrou lendas, facções e o vilão num mistério com solução. Mas ele
# respondeu "503 alta demanda" duas vezes antes de gerar: por isso as esperas
# curtas e, se não vier, o mundo sai pelo modelo de sempre.
#
# É opcional (uma caixa no assistente): demora mais, até perto de um minuto.
# ---------------------------------------------------------------------------

MODELO_DO_MUNDO = "gemini-4-hydrogen"
ESPERAS_DO_MODELO_DO_MUNDO = (5, 10, 20)   # segundos, só quando ele está sobrecarregado
PRAZO_DO_MODELO_DO_MUNDO = 60              # o gunicorn derruba o pedido em 120 s


def _motivo_da_falha_do_modelo_do_mundo(texto: str) -> str:
    """Em palavras, por que o modelo melhor não gerou o mundo."""
    if "503" in texto or "UNAVAILABLE" in texto:
        return "o modelo melhor estava sobrecarregado"
    if "429" in texto or "RESOURCE_EXHAUSTED" in texto:
        return "a cota do modelo melhor acabou por hoje"
    if "403" in texto or "404" in texto or "PERMISSION_DENIED" in texto or "NOT_FOUND" in texto:
        return "a sua chave não tem acesso ao modelo melhor"
    return "o modelo melhor não respondeu"


def _mundo_pelo_modelo_melhor(api_key: str, prompt: str):
    """
    (lore, None) quando o modelo melhor gerou um mundo aproveitável;
    (None, motivo) quando não — e aí quem chamou usa o modelo de sempre.

    Só a sobrecarga (503) é tentada de novo: cota esgotada e falta de acesso
    não passam em segundos, e repetir só atrasaria o jogador.
    """
    from google import genai as _genai
    client = _genai.Client(api_key=api_key)
    inicio = time.monotonic()
    for tentativa in range(len(ESPERAS_DO_MODELO_DO_MUNDO) + 1):
        try:
            resposta = client.models.generate_content(model=MODELO_DO_MUNDO, contents=prompt)
            raw = (resposta.text or "").strip()
        except Exception as e:
            motivo = _motivo_da_falha_do_modelo_do_mundo(str(e))
            _dbg(f"[MENU/LORE] {MODELO_DO_MUNDO}, tentativa {tentativa + 1}: {_short(str(e), 200)}")
            if "sobrecarregado" not in motivo or tentativa == len(ESPERAS_DO_MODELO_DO_MUNDO):
                return None, motivo
            espera = ESPERAS_DO_MODELO_DO_MUNDO[tentativa]
            if time.monotonic() - inicio + espera > PRAZO_DO_MODELO_DO_MUNDO:
                return None, motivo
            time.sleep(espera)
            continue
        try:
            return _extrair_json_da_ia(raw), None
        except ValueError:
            _dbg(f"[MENU/LORE] {MODELO_DO_MUNDO} mandou algo não aproveitável: {_short(raw, 300)}")
            return None, "o modelo melhor mandou uma resposta incompleta"
    return None, "o modelo melhor não respondeu"                    # pragma: no cover


def _texto_do_modelo(model: str, prompt: str, api_key: str) -> str:
    """Um pedido avulso (sem ferramentas nem histórico) ao modelo escolhido."""
    from google import genai as _genai
    client = _genai.Client(api_key=api_key)
    return (client.models.generate_content(model=model, contents=prompt).text or "").strip()


SEM_CHAVE = "Chave Google API não encontrada. Salve-a nas configurações."


@app.route("/api/campaigns/generate-lore", methods=["POST"])
@require_auth
def generate_lore():
    """
    Gera resumo, cena, locais E personagens a partir de uma ideia básica. Quem é
    do grupo, e com que classe, é conferido depois (rpg/elenco.py).
    """
    # Rate limit por usuário — geração de lore aciona a LLM (custo alto).
    # 12 gerações / 15 min é folgado para uso legítimo e barra abuso.
    limited = _rate_guard(f"lore:user:{g.user_id}", 12, 900)
    if limited:
        return limited

    data            = request.get_json()
    user_prompt     = data.get("prompt", "").strip()
    model           = modelos.do_pedido(data.get("model"))
    campaign_type, is_dnd = memory.regras_e_genero(data.get("campaign_type"), data.get("dnd_mode"))
    api_key         = _chave_do_usuario(data)

    if not user_prompt:
        return jsonify({"error": "Prompt vazio."}), 400

    if not api_key:
        return jsonify({"error": SEM_CHAVE}), 400

    # Lista curada de slugs SRD (Open5e) — usada como enum mecânico de "raca"
    # para NPCs/inimigos. O nome do personagem ("name") continua livre em
    # português; o "raca" é só a referência ao bloco de stats.
    SRD_MONSTER_SLUGS = (
        # Humanoides civilizados / mercenários
        "bandit, bandit-captain, guard, thug, scout, spy, veteran, knight, "
        "noble, commoner, acolyte, priest, cultist, cult-fanatic, "
        "mage, archmage, assassin, berserker, druid, tribal-warrior, "
        # Humanoides monstruosos
        "goblin, hobgoblin, bugbear, orc, kobold, gnoll, lizardfolk, drow, "
        # Mortos-vivos
        "skeleton, zombie, ghoul, ghost, wight, wraith, specter, mummy, "
        "vampire-spawn, banshee, "
        # Bestas
        "wolf, dire-wolf, brown-bear, giant-spider, giant-eagle, panther, "
        # Plantas e natureza (criaturas feitas de raízes/madeira/pedra viva)
        "treant, awakened-tree, awakened-shrub, shambling-mound, vine-blight, "
        "dryad, "
        # Elementais
        "fire-elemental, water-elemental, earth-elemental, air-elemental, "
        "magma-mephit, dust-mephit, mud-mephit, "
        # Gigantes
        "ogre, troll, ettin, hill-giant, frost-giant, fire-giant, "
        # Constructos
        "animated-armor, flying-sword, gargoyle, scarecrow, "
        "clay-golem, stone-golem, iron-golem, "
        # Demônios / diabos
        "imp, quasit, dretch, succubus, vrock, hezrou, "
        # Aberrações
        "mimic, gibbering-mouther, intellect-devourer, "
        # Feras monstruosas
        "owlbear, basilisk, manticore, displacer-beast, griffon, hippogriff, "
        "harpy, minotaur, centaur, "
        # Dragões
        "young-red-dragon, young-blue-dragon, young-green-dragon, "
        "young-white-dragon, young-black-dragon, wyvern, pseudodragon, "
        # Fey
        "satyr, sprite, pixie, blink-dog"
    )

    # O gênero decide o que mais o mundo precisa nascer tendo: o romance tem a
    # relação de cada pessoa com o protagonista, segredos e tensões; a
    # fantasia, o laço dos companheiros, renome, facções e lendas. Sem isso as
    # telas dessas mecânicas começavam vazias e o grupo do romance, sem
    # ninguém (só "jogador" entrava no grupo).
    cfg_genero = get_campaign_config(campaign_type, is_dnd)
    romance    = campaign_type == "romance"
    mundo      = campaign_type in ("fantasia", "dark_fantasy")
    campos     = [] if is_dnd else _campos_do_genero(data.get("campos"))

    # Schema D&D: inclui tipo (jogador/aliado/inimigo) e classe apenas para PCs.
    # O campo "raca" tem semântica DIFERENTE conforme o tipo:
    #   • PC          → raça D&D em PT (humano, elfo, …)
    #   • aliado/inim → slug SRD em INGLÊS (resolve no Open5e p/ CR/HP/CA reais)
    char_schema = (
        '{"name":"","description":"","traits":"","notes":"","role":"",'
        '"tipo":"<jogador|aliado|inimigo>","protagonista":<true|false>,"grupo":<true|false>,'
        '"classe":"<bárbaro|guerreiro|paladino|patrulheiro|bardo|clérigo|druida|monge|ladino|mago|feiticeiro|bruxo|npc>",'
        '"raca":"<PC: humano|elfo|anão|halfling|draconato|gnomo|meio-elfo|meio-orc|tiferino · '
                'NPC: slug SRD em INGLÊS da lista fornecida no texto>",'
        if is_dnd else
        '{"name":"","description":"","traits":"","notes":"","role":"","tipo":"<jogador|aliado|inimigo>",'
        '"protagonista":<true|false>,"grupo":<true|false>,'
    )
    if campos:
        char_schema += '"extras":{' + ",".join(_campo_no_schema(c) for c in campos) + '},'
    if romance:
        char_schema += ('"afeto":<-100 a 100>,"confianca":<-100 a 100>,'
                        '"estagio":"<conhecidos|amizade|flerte|namoro|compromisso|rompimento>",')
    if mundo:
        char_schema += '"lealdade":<-100 a 100>,"objetivo":"","arco":"",'
    char_schema += '"local":"<nome de um dos locais gerados, ou vazio>"}'

    mundo_schema = ""
    if romance:
        mundo_schema = (
            ',"segredos":[{"titulo":"","descricao":"",'
            '"dono":"<vazio se é do protagonista; senão, o nome de quem o guarda>",'
            '"escondido_de":["<de quem se esconde>"],"sabem":["<quem já sabe>"]}],'
            '"tensoes":[{"a":"","b":"","tipo":"<ciume|rivalidade|magoa|desconfianca>",'
            '"intensidade":<0 a 100>,"percebida":<true|false>}]'
        )
    if mundo:
        mundo_schema = (
            ',"renome":<0 a 100>,'
            '"faccoes":[{"nome":"","tipo":"<reino|guilda|ordem|cidade|culto|casa nobre|...>","descricao":"",'
            '"reputacao":<-100 a 100>,"conhecida":<true|false>}],'
            '"lendas":[{"titulo":"","tipo":"<lenda|profecia|artefato perdido|mistério|ruína>",'
            '"verdade":"","fragmentos":[{"texto":"","fonte":""}]}]'
        )

    genero_tip = (
        f"Gênero: {cfg_genero['label']}. O campo 'role' é '{cfg_genero['role_label']}' "
        f"(ex.: {cfg_genero['role_examples']}). "
        "Marque 'protagonista': true em EXATAMENTE um personagem, quem o jogador vai viver "
        "(se a ideia não disser quem é, crie um); os outros ficam com false. "
    )
    genero_tip += (
        f"'grupo' é true para quem está com o protagonista ({cfg_genero['party_label']}), "
        "o protagonista inclusive, e false para os outros. "
    )
    if campos:
        genero_tip += ("Preencha todos os campos de 'extras' de cada personagem; nos que mostram "
                       "opções separadas por |, use EXATAMENTE uma delas. ")
    if romance:
        genero_tip += (
            "Em cada personagem que não é o protagonista: 'afeto' é o quanto ele gosta do "
            "protagonista (-100 aversão, 100 devoção) e 'confianca' o quanto acredita nele, os dois "
            "perto de 0 se mal se conhecem; 'estagio' é onde a relação está agora. No protagonista, "
            "deixe os três de fora. Gere 1 a 3 segredos, pelo menos um de outra pessoa que o "
            "protagonista ainda não sabe, e 0 a 2 tensões entre os outros ('a' e 'b' nunca são o "
            "protagonista; 'percebida' false se ele ainda não notou). "
        )
    if mundo:
        genero_tip += (
            "Só nos companheiros do grupo que não são o protagonista: 'lealdade' (se ele fica "
            "quando custar caro), 'objetivo' (o que ele quer da vida) e 'arco' (a história pessoal "
            "dele em poucas palavras: uma redenção, uma vingança, uma dívida); nos outros, deixe "
            "de fora. 'renome' é o quanto o grupo já é conhecido (0 a 20 para quem está começando). "
            "Gere 2 a 3 facções, podendo haver uma que o grupo ainda não conhece (conhecida false), "
            "e 1 a 2 lendas com a 'verdade' (só o mestre vê) e, se o grupo já ouviu algo, um fragmento. "
        )
    char_tip = (
        'Para D&D use o campo "tipo" para classificar cada personagem: '
        '"jogador" = herói/aventureiro com classe PC (bárbaro, guerreiro, mago, etc.); '
        '"aliado" = NPC amigável que NÃO viaja com o protagonista, sem classe PC (use classe "npc"); '
        '"inimigo" = monstro/antagonista sem classe PC (use classe "npc"). '
        "Apenas personagens do tipo jogador devem ter classes de PC. "
        "Os companheiros de aventura do protagonista (a sacerdotisa e a guerreira que viajam com ele) "
        "são do tipo jogador, com 'grupo' true e uma classe de PC. "
        "REGRA CRÍTICA para o campo 'raca' de NPCs (tipo=aliado ou inimigo, classe=npc): "
        "escolha OBRIGATORIAMENTE um slug de monstro SRD em INGLÊS desta lista, "
        "pegando o que melhor representa MECANICAMENTE a criatura — o campo "
        "'name' continua sendo livre/criativo em português e é o que o jogador "
        "verá. O 'raca' é só a referência ao stat block. Lista permitida: "
        f"{SRD_MONSTER_SLUGS}. "
        "Exemplos de mapeamento name→raca: "
        "'Guardião da Floresta' (criatura de raízes e pedras) → raca: 'treant'; "
        "'Capitão dos Bandidos' → raca: 'bandit-captain'; "
        "'Servo Esquelético' → raca: 'skeleton'; "
        "'Senhor do Fogo' (elemental) → raca: 'fire-elemental'; "
        "'Lobo Negro' → raca: 'dire-wolf'; "
        "'Bruxa do Pântano' → raca: 'hag' não está na lista, use 'mage' ou 'druid' como aproximação. "
        "JAMAIS use 'humanoide', 'monstro', 'outro' nem termos genéricos em "
        "português para o 'raca' de NPCs — se nenhuma opção da lista couber "
        "perfeitamente, escolha a APROXIMAÇÃO mais próxima (NUNCA deixe vazio "
        "nem invente um slug fora da lista). "
        if is_dnd else
        'Use "tipo" para classificar: "jogador", "aliado" ou "inimigo". Não inclua classe ou raça. '
    )

    system = (
        "Você é um Mestre de RPG criativo. Dado uma ideia básica, gere um JSON com EXATAMENTE esta estrutura:\n"
        '{"story_summary":"<resumo de 5-8 linhas>","current_scene":"<cena inicial vívida>",'
        '"current_location":"<nome do local inicial>",'
        '"locations":[{"name":"","description":"","details":"","notes":"","dentro_de":""}],'
        '"events":[{"summary":"","location":"","characters_involved":"","consequence":""}],'
        f'"characters":[' + char_schema + ']' + mundo_schema + '}\n'
        "Gere 2-3 locais relevantes. "
        "Se um local fica DENTRO de outro gerado (a taverna dentro da cidade), preencha "
        "'dentro_de' com o nome exato desse outro; senão deixe vazio. "
        "Para NPCs (aliado ou inimigo), preencha 'local' com o nome exato do local gerado "
        "onde ele está; jogadores ficam com 'local' vazio. "
        "Gere 2-3 eventos iniciais importantes na array 'events'. "
        f"{elenco.pedido(user_prompt, is_dnd, romance)}"
        "Preencha obrigatoriamente o campo 'notes' dos personagens com o seu histórico ou motivação. "
        f"{char_tip}"
        f"{genero_tip}"
        "IMPORTANTE: Nos campos dos personagens (description, traits, notes) NÃO mencione nomes de magias, "
        "habilidades mecânicas, equipamentos ou atributos numéricos — apenas narrativa pura, personalidade e história. "
        + ("Magias, habilidades e equipamentos serão aplicados automaticamente pelo sistema com base na classe escolhida. "
           if is_dnd else "") +
        "Responda APENAS com JSON válido, sem markdown, sem comentários."
    )
    
    full_prompt = (f"{system}\n\nIdeia: {user_prompt}\n\nGênero (tom do mundo): {cfg_genero['label']}"
                   f"\nRegras: {'D&D 5e' if is_dnd else 'narrativa livre'}")

    # A caixa "usar um modelo melhor para criar o mundo". Se ele não gerar, o
    # mundo sai pelo modelo escolhido, como sempre, e o jogador fica sabendo.
    aviso = None
    if data.get("modelo_melhor"):
        _dbg(f"\n[MENU/LORE] Gerando mundo com o modelo melhor ({MODELO_DO_MUNDO})")
        lore, motivo = _mundo_pelo_modelo_melhor(api_key, full_prompt)
        if lore is not None:
            falta = elenco.arrumar(lore, user_prompt, is_dnd, romance)
            return jsonify({"ok": True, "lore": lore, "modelo_usado": MODELO_DO_MUNDO,
                            **({"aviso": falta} if falta else {})})
        aviso = f"Nota: {motivo}; o mundo foi criado com o modelo de sempre."

    _dbg("\n" + "=" * 70)
    _dbg(f"[MENU/LORE] Gerando mundo da campanha ({model})")
    _dbg(f"   • Tipo: {campaign_type}  |  Ideia do jogador: {_short(user_prompt, 200)}")
    _dbg("=" * 70 + "\n")

    raw = ""
    try:
        raw = _texto_do_modelo(model, full_prompt, api_key)
        lore = _extrair_json_da_ia(raw)
        aviso = " ".join(a for a in (aviso, elenco.arrumar(lore, user_prompt, is_dnd, romance)) if a)
        resposta = {"ok": True, "lore": lore, "modelo_usado": model}
        if aviso:
            resposta["aviso"] = aviso
        return jsonify(resposta)

    except ValueError as e:
        _dbg(f"[MENU/LORE] Resposta não aproveitável: {_short(raw, 300)}")
        return jsonify({"error": str(e)}), 502
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ---------------------------------------------------------------------------
# Missão rápida (rpg/rapida.py)
#
# sortear → preparar → (grupo, magias) → comecar, no menu; resultado e acao, no jogo.
# O roteiro preparado espera AQUI, e não no navegador: ele tem o vilão e o
# final. Reiniciar o servidor o perde, e a tela pede outro sozinha (410).
# ---------------------------------------------------------------------------

_rascunhos_rapida: dict[str, "collections.OrderedDict"] = {}
MAX_RASCUNHOS = 6          # por jogador: voltar e abrir outra missão não refaz a primeira


def _rascunho(id_: str) -> dict | None:
    return _rascunhos_rapida.get(g.user_id, {}).get(id_)


def _json_da_ia(prompt: str, data: dict, escopo: str, maximo: int, aproveitar, coisa: str = "a missão"):
    """
    Pede um JSON ao modelo do jogador e o passa por `aproveitar(dados)`.
    (resultado, None) ou (None, resposta de erro pronta).
    """
    limited = _rate_guard(f"rapida:{escopo}:{g.user_id}", maximo, 900)
    if limited:
        return None, limited
    model = (data.get("model") or _sessions.get(g.user_id, {}).get("model_id") or "").strip()
    api_key = _chave_do_usuario(data)
    falta = "" if model and api_key else SEM_CHAVE if model else "Escolha quem narra nos Ajustes do Mestre."
    if falta:
        return None, (jsonify({"error": falta, "falta_chave": True}), 400)
    model = modelos.do_pedido(model)
    try:
        return aproveitar(_extrair_json_da_ia(_texto_do_modelo(model, prompt, api_key))), None
    except ValueError as e:
        return None, (jsonify({"error": str(e).replace("o mundo", coisa)}), 502)
    except Exception as e:
        _dbg(f"[RAPIDA] {escopo}: {_short(str(e), 300)}")
        return None, (jsonify({"error": _motivo_da_falha_da_ia(str(e))}), 502)


def _motivo_da_falha_da_ia(texto: str) -> str:
    if "429" in texto or "RESOURCE_EXHAUSTED" in texto:
        return "O limite de uso do modelo foi atingido. Espere um minuto e tente de novo."
    if "503" in texto or "UNAVAILABLE" in texto:
        return "O modelo está sobrecarregado. Tente de novo em instantes."
    if "timed out" in texto.lower():
        return "O modelo demorou demais para responder. Tente de novo."
    return f"O modelo não respondeu: {_short(texto, 160)}"


def _pedido_de_missao(data: dict) -> dict:
    genero, dnd = memory.regras_e_genero(data.get("genero"), data.get("dnd_mode"))
    return {"genero": genero, "dnd": dnd, "tamanho": rapida.tamanho_valido(data.get("tamanho")),
            "ideia": " ".join(str(data.get("ideia") or "").split())[:400],
            "ajustes": rapida.ajustes_validos(data.get("ajustes")), "nivel": rapida.nivel_valido(data.get("nivel")),
            "genero_nome": get_campaign_config(genero, dnd)["label"]}


@app.route("/api/rapida/sortear", methods=["POST"])
@require_auth
def rapida_sortear():
    """De 1 a 3 missões novas: só título, gancho e perigo."""
    data = request.get_json(silent=True) or {}
    p = _pedido_de_missao(data)
    try:
        quantas = max(1, min(rapida.NA_MESA, int(data.get("quantas") or rapida.NA_MESA)))
    except (TypeError, ValueError):
        quantas = rapida.NA_MESA
    vistas = [str(v) for v in (data.get("vistas") or []) if isinstance(v, str)][-30:]
    finais = [str(f) for f in (data.get("finais") or []) if isinstance(f, str)][:rapida.NA_MESA]
    prompt = rapida.pedido_do_sorteio(p["genero"], p["dnd"], p["tamanho"], p["ideia"],
                                      p["ajustes"], quantas, vistas, finais)
    missoes, erro = _json_da_ia(prompt, data, "sortear", 25,
                                lambda d: rapida.limpar_sorteio(d, quantas, vistas, p["dnd"], p["genero"], p["ajustes"]))
    if missoes and p["dnd"]:
        rapida.dar_niveis(missoes, p["nivel"], data.get("niveis") if isinstance(data.get("niveis"), list) else [])
    # O pedido vai junto de cada missão: entre sortear e escrever o roteiro, o
    # jogador pode já ter mudado a ideia e as marcas para o próximo sorteio.
    dela = {k: p[k] for k in ("genero", "dnd", "tamanho", "ideia", "ajustes")}
    return erro or jsonify({"ok": True, "missoes": [{**m, **dela} for m in missoes]})


@app.route("/api/rapida/preparar", methods=["POST"])
@require_auth
def rapida_preparar():
    """Escreve o roteiro da missão escolhida. Devolve só o que o jogador pode ver."""
    data = request.get_json(silent=True) or {}
    missao = data.get("missao") if isinstance(data.get("missao"), dict) else {}
    p = _pedido_de_missao(data)
    limpa = (rapida.limpar_sorteio({"missoes": [missao]}, 1, dnd=p["dnd"], genero=p["genero"], ajustes=p["ajustes"])
             if missao.get("titulo") and missao.get("gancho") else [])
    if not limpa:
        return jsonify({"error": "Escolha uma missão."}), 400
    roteiro, erro = _json_da_ia(
        rapida.pedido_do_roteiro(limpa[0], p["genero"], p["dnd"], p["tamanho"], p["ideia"], p["ajustes"]),
        data, "preparar", 12, lambda d: rapida.limpar_roteiro(
            d, p["tamanho"], p["dnd"], limpa[0]["herois"], p["genero"], limpa[0]["final"],
            rapida.nivel_da_missao(limpa[0])))
    if erro:
        return erro
    import uuid
    rascunho = {**p, "id": uuid.uuid4().hex, "missao": limpa[0], "roteiro": roteiro}
    meus = _rascunhos_rapida.setdefault(g.user_id, collections.OrderedDict())
    meus[rascunho["id"]] = rascunho
    while len(meus) > MAX_RASCUNHOS:
        meus.popitem(last=False)
    return jsonify({"ok": True, "rascunho": rapida.publico(rascunho)})


_RASCUNHO_PERDIDO = {"error": "O roteiro desta missão se perdeu. Vamos escrever outro.", "perdido": True}


@app.route("/api/rapida/grupo", methods=["POST"])
@require_auth
def rapida_grupo():
    """Outro grupo para a mesma missão; com `trocar` (posição), só um herói."""
    data = request.get_json(silent=True) or {}
    rascunho = _rascunho(data.get("id"))
    if not rascunho:
        return jsonify(_RASCUNHO_PERDIDO), 410
    trocar = data.get("trocar")
    if trocar is not None and not (isinstance(trocar, int) and 0 <= trocar < len(rascunho["roteiro"]["grupo"])):
        return jsonify({"error": "Herói inválido."}), 400
    _, erro = _json_da_ia(rapida.pedido_do_grupo(rascunho, trocar), data, "grupo", 20,
                          lambda d: rapida.aplicar_grupo(rascunho, d, trocar))
    return erro or jsonify({"ok": True, "rascunho": rapida.publico(rascunho)})


@app.route("/api/rapida/magias", methods=["POST"])
@require_auth
def rapida_magias():
    """As magias de um herói do rascunho. Com `magias` (chaves), grava a troca.
    Não passa pela IA."""
    data = request.get_json(silent=True) or {}
    rascunho = _rascunho(data.get("id"))
    if not rascunho:
        return jsonify(_RASCUNHO_PERDIDO), 410
    i, grupo = data.get("heroi"), rascunho["roteiro"]["grupo"]
    if not isinstance(i, int) or not 0 <= i < len(grupo) or not grupo[i].get("magias"):
        return jsonify({"error": "Este herói não tem magias."}), 400
    if "magias" not in data:
        return jsonify({"ok": True, **rapida.magias_do_heroi(rascunho, i)})
    erro = rapida.trocar_magias(rascunho, i, data["magias"])
    if erro:
        return jsonify({"error": erro}), 400
    return jsonify({"ok": True, "rascunho": rapida.publico(rascunho)})


def _nome_livre(titulo: str) -> str:
    """O título como nome de campanha; se já existe, "Título 2", "Título 3"..."""
    base = "".join(c for c in titulo if c.isalnum() or c in " _-").strip() or "Missão rápida"
    nome, n = base, 1
    while database.campaign_exists(g.user_id, nome):
        n += 1
        nome = f"{base} {n}"
        if n > 60:
            raise RuntimeError("campanhas demais com este nome")
    return nome


@app.route("/api/rapida/comecar", methods=["POST"])
@require_auth
def rapida_comecar():
    """Cria a campanha da missão, com o grupo pronto. O jogo abre por /api/session/start."""
    data = request.get_json(silent=True) or {}
    rascunho = _rascunho(data.get("id"))
    if not rascunho:
        return jsonify(_RASCUNHO_PERDIDO), 410
    try:
        eu = int(data.get("protagonista") or 0)
    except (TypeError, ValueError):
        eu = 0
    campanha = rapida.montar_campanha(rascunho, eu, data.get("semente"))
    try:
        nome = _nome_livre(campanha["rapida"]["titulo"])
        payload = _payload_de_campanha(nome, campanha, campanha["characters"])
        memory.bind(g.user_id, nome)
        memory.reset_campaign()
        # As fichas saem do motor, que grava a cada passo; aqui vale uma só.
        chave = memory._active_key.get()
        memory._ADIADAS.add(chave)
        try:
            memory.campaign.update(payload)
            memory.normalizar_campanha()
            if rascunho["dnd"]:
                rapida.criar_fichas(rascunho["roteiro"]["grupo"], rapida.nivel_da_missao(rascunho["missao"]))
            rapida.guardar_ponto("inicio")
            database.save_campaign(g.user_id, nome, dict(memory._active_campaign()))
        finally:
            memory._ADIADAS.discard(chave)
            memory._SUJAS.discard(chave)
    except Exception as e:
        _dbg(f"[RAPIDA] comecar: {e!r}")
        return jsonify({"error": f"Não deu para criar a missão: {_short(str(e), 160)}"}), 500
    _rascunhos_rapida.get(g.user_id, {}).pop(rascunho["id"], None)
    return jsonify({"ok": True, "name": nome})


@app.route("/api/rapida/resultado", methods=["POST"])
@require_auth
def rapida_resultado():
    """
    O fim da missão aberta. O epílogo é escrito na primeira vez e fica
    gravado; se a IA falhar, o resultado sai sem ele, com o motivo.
    """
    if not rapida.acabou():
        return jsonify({"error": "Esta missão ainda não terminou."}), 409
    aviso = ""
    if not rapida.estado()["fim"].get("epilogo"):
        _, erro = _json_da_ia(rapida.pedido_do_epilogo(), request.get_json(silent=True) or {},
                              "epilogo", 15, rapida.guardar_epilogo)
        if erro:
            corpo = erro[0] if isinstance(erro, tuple) else erro
            aviso = (corpo.get_json(silent=True) or {}).get("error", "") or "Não deu para escrever o epílogo."
    return jsonify({"ok": True, "resultado": rapida.resultado(), "aviso": aviso})


@app.route("/api/rapida/acao", methods=["POST"])
@require_auth
def rapida_acao():
    """No desfecho: encerrar. Depois do fim: revelar | etapa | inicio | continuar."""
    acao = ((request.get_json(silent=True) or {}).get("acao") or "").strip()
    if acao == "encerrar":
        if _em_turno(_sessions.get(g.user_id)):
            return jsonify({"error": "O Mestre ainda está respondendo. Espere a resposta chegar."}), 409
        erro = rapida.encerrar_pelo_jogador()
        return (jsonify({"error": erro}), 409) if erro else jsonify({"ok": True, "name": memory.current_campaign_name()})
    if not rapida.acabou():
        return jsonify({"error": "Esta missão ainda não terminou."}), 409
    if acao == "revelar":
        return jsonify({"ok": True, "segredos": rapida.revelar()})
    if acao == "continuar":
        rapida.virar_campanha()
    elif acao in ("etapa", "inicio"):
        nova = rapida.voltar_ao_ponto(acao)
        if nova is None:
            return jsonify({"error": "Não há ponto guardado para voltar."}), 409
        try:
            database.regravar_campanha(g.user_id, memory.current_campaign_name(), nova)
            # A memória ainda tem a partida terminada: sem reler, o próximo
            # salvamento a gravaria por cima.
            memory.load_campaign()
        except Exception as e:
            return jsonify({"error": f"Não deu para voltar: {_short(str(e), 160)}"}), 500
    else:
        return jsonify({"error": "Ação desconhecida."}), 400
    # O Mestre desta sessão ainda lembra do fim: a tela abre outra.
    return jsonify({"ok": True, "name": memory.current_campaign_name()})


@app.route("/api/campaigns/import", methods=["POST"])
@require_auth
def import_campaign():
    data         = request.json
    name         = "".join(c for c in data.get("name", "") if c.isalnum() or c in " _-").strip()
    campaign_data = data.get("campaign", {})

    if not name:
        return jsonify({"error": "Nome inválido"}), 400
    if not campaign_data:
        return jsonify({"error": "JSON de campanha vazio"}), 400
    if database.campaign_exists(g.user_id, name):
        return jsonify({"error": f"Já existe uma campanha com o nome '{name}'"}), 409

    # Normaliza chaves do dict characters para lowercase (padrão char_key).
    # Sem isso, uma campanha importada com "Sonael" e o backend buscando "sonael"
    # cria entradas duplicadas a cada chamada de ferramenta.
    raw_chars = campaign_data.get("characters", {})
    normalized_chars = {}
    for k, v in raw_chars.items():
        char = dict(v)
        # Normaliza sheet.classe para lowercase — o sistema usa "bárbaro", não "Bárbaro"
        if char.get("sheet") and isinstance(char["sheet"].get("classe"), str):
            char["sheet"] = dict(char["sheet"])
            char["sheet"]["classe"] = char["sheet"]["classe"].lower()
        normalized_chars[k.lower().strip().replace("_", " ")] = char

    try:
        payload = _payload_de_campanha(name, campaign_data, normalized_chars)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    database.save_campaign(g.user_id, name, payload)
    return jsonify({"ok": True, "name": name})


@app.route("/api/session/end", methods=["POST"])
@require_auth
def end_session():
    user_id = g.user_id

    if memory.campaign and memory.campaign.get("name"):
        try:
            print(f"Salvando estado final de '{memory.campaign['name']}' antes de encerrar...")
            memory.save_campaign()
        except Exception as e:
            print(f"Falha ao salvar durante o encerramento: {e}")
            return jsonify({"ok": False, "error": "Falha ao persistir dados"}), 500

    _sessions.pop(user_id, None)
    memory.unbind(user_id)
    return jsonify({"ok": True})


@app.route("/api/memory/characters/<name>", methods=["PUT"])
@require_auth
def update_character(name):
    data = request.json
    key  = name.lower()
    if key not in memory.campaign["characters"]:
        return jsonify({"error": "Não encontrado"}), 404
    ch = memory.campaign["characters"][key]
    # "Editar Ficha Completa": as mesmas regras do editor da campanha. Aplicadas
    # numa cópia com os valores novos, comparando com o personagem gravado.
    import copy as _copy
    from rpg.tools_dnd import normalize_edited_character
    novo = _copy.deepcopy(ch)
    # "local" e "conhecido" entram mesmo em personagem que ainda não os tinha.
    novo.update({k: v for k, v in data.items() if k in ch or k in ("local", "conhecido")})
    if "conhecido" in data:
        from rpg import personagens
        novo["conhecido"] = personagens.limpar_conhecido(data.get("conhecido"))
    if "local" in data:
        from rpg import locais
        if (data.get("local") or "").strip():
            novo["local"] = locais.nome_canonico(data["local"])
        else:
            novo.pop("local", None)
    mantidos = normalize_edited_character(novo, ch, bool(data.get("correcao_manual")))
    ch.clear()
    ch.update(novo)
    # Se o nome mudou, remigra a chave
    new_name = data.get("name", "").strip()
    if new_name and new_name.lower() != key:
        memory.campaign["characters"][new_name.lower()] = ch
        del memory.campaign["characters"][key]
    memory.save_campaign()
    return jsonify({"ok": True, "mantidos": mantidos})


@app.route("/api/dnd/regras", methods=["GET"])
@require_auth
def dnd_rules_route():
    """Tabelas de regra do motor para o wizard e os editores (ver rules_catalog)."""
    from rpg.tools_dnd import rules_catalog
    return jsonify(rules_catalog())


@app.route("/api/memory/characters/<name>", methods=["DELETE"])
@require_auth
def delete_character(name):
    key = name.lower()
    if key not in memory.campaign["characters"]:
        return jsonify({"error": "Não encontrado"}), 404
    del memory.campaign["characters"][key]
    memory.save_campaign()
    return jsonify({"ok": True})


@app.route("/api/memory/locations/<name>", methods=["PUT"])
@require_auth
def update_location(name):
    data = request.json
    key  = name.lower()
    if key not in memory.campaign["locations"]:
        return jsonify({"error": "Não encontrado"}), 404
    loc = memory.campaign["locations"][key]
    loc.update({k: v for k, v in data.items() if k in loc and k != "dentro_de"})
    if "dentro_de" in data:
        from rpg import locais
        pai = (data.get("dentro_de") or "").strip()
        nome = (data.get("name") or loc.get("name", "")).strip()
        if not pai:
            loc.pop("dentro_de", None)
        elif locais.norm(pai) == locais.norm(nome) or locais.esta_dentro(pai, nome):
            return jsonify({"error": f"'{nome}' não pode ficar dentro de '{pai}': "
                                     f"'{pai}' já fica dentro de '{nome}'."}), 400
        else:
            loc["dentro_de"] = locais.nome_canonico(pai)
    new_name = data.get("name", "").strip()
    if new_name and new_name.lower() != key:
        memory.campaign["locations"][new_name.lower()] = loc
        del memory.campaign["locations"][key]
        _renomear_referencias_de_local(name, new_name)
    memory.save_campaign()
    return jsonify({"ok": True})


def _renomear_referencias_de_local(antigo: str, novo: str) -> None:
    from rpg import locais
    locais.renomear_referencias(antigo, novo)


@app.route("/api/memory/locations/<name>", methods=["DELETE"])
@require_auth
def delete_location(name):
    key = name.lower()
    if key not in memory.campaign["locations"]:
        return jsonify({"error": "Não encontrado"}), 404
    del memory.campaign["locations"][key]
    memory.save_campaign()
    return jsonify({"ok": True})


@app.route("/api/memory/flags/<name>", methods=["PUT"])
@require_auth
def update_flag(name):
    value = request.json.get("value", "")
    memory.campaign["quest_flags"][name] = value
    memory.save_campaign()
    return jsonify({"ok": True})


@app.route("/api/memory/flags/<name>", methods=["DELETE"])
@require_auth
def delete_flag(name):
    memory.campaign["quest_flags"].pop(name, None)
    memory.save_campaign()
    return jsonify({"ok": True})


@app.route("/api/memory/party/<name>", methods=["PUT"])
@require_auth
def update_party_member(name):
    data  = request.json
    party = memory.campaign["party"]
    for m in party:
        if m["name"].lower() == name.lower():
            m.update({k: v for k, v in data.items() if k in m})
            memory.save_campaign()
            return jsonify({"ok": True})
    return jsonify({"error": "Não encontrado"}), 404


@app.route("/api/memory/party/<name>", methods=["DELETE"])
@require_auth
def delete_party_member(name):
    before = len(memory.campaign["party"])
    memory.campaign["party"] = [m for m in memory.campaign["party"] if m["name"].lower() != name.lower()]
    if len(memory.campaign["party"]) == before:
        return jsonify({"error": "Não encontrado"}), 404
    memory.save_campaign()
    return jsonify({"ok": True})


@app.route("/api/memory/events/<int:index>", methods=["PUT"])
@require_auth
def update_event(index):
    data   = request.json
    events = memory.campaign["events"]
    for e in events:
        # O número vem como 3 ou "3" (campanha importada de JSON): comparar
        # como texto deixava o evento "3" impossível de editar.
        if str(e.get("index")) == str(index):
            e.update({k: v for k, v in data.items() if k in e})
            memory.save_campaign()
            return jsonify({"ok": True})
    return jsonify({"error": "Não encontrado"}), 404


@app.route("/api/memory/events/<int:index>", methods=["DELETE"])
@require_auth
def delete_event(index):
    before = len(memory.campaign["events"])
    memory.campaign["events"] = [e for e in memory.campaign["events"] if e["index"] != index]
    if len(memory.campaign["events"]) == before:
        return jsonify({"error": "Não encontrado"}), 404
    memory.save_campaign()
    return jsonify({"ok": True})


@app.route("/api/memory/diary/<int:index>", methods=["PUT"])
@require_auth
def update_diary(index):
    data  = request.json
    diary = memory.campaign["diary"]
    # "+ Entrada" grava na posição logo depois da última. Antes essa posição
    # dava "Não encontrado", e criar entrada pelo diário não funcionava.
    if index == len(diary):
        diary.append({"chapter": memory.campaign.get("chapter", 1), "title": "", "content": ""})
    if index < 0 or index >= len(diary):
        return jsonify({"error": "Não encontrado"}), 404
    diary[index].update({k: v for k, v in data.items() if k in diary[index]})
    memory.save_campaign()
    return jsonify({"ok": True})


@app.route("/api/memory/diary/<int:index>", methods=["DELETE"])
@require_auth
def delete_diary(index):
    diary = memory.campaign["diary"]
    if index < 0 or index >= len(diary):
        return jsonify({"error": "Não encontrado"}), 404
    diary.pop(index)
    memory.save_campaign()
    return jsonify({"ok": True})


@app.route("/api/memory/world", methods=["PUT"])
@require_auth
def update_world():
    data = request.json
    for field in ("chapter", "current_location", "current_scene", "story_summary"):
        if field in data:
            memory.campaign[field] = data[field]
    memory.save_campaign()
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# COMBATE NA TELA (sem LLM) — wrappers finos sobre tools_dnd (motor fuzzado).
# require_auth já faz memory.bind_request(g.user_id) → isolado por usuário.
# ---------------------------------------------------------------------------

@app.route("/api/combat/state", methods=["GET"])
@require_auth
def combat_state_route():
    from rpg import tools_dnd
    return jsonify({**tools_dnd.combat_snapshot(), "montando": _montando_a_luta(_sessions.get(g.user_id))})


@app.route("/api/combat/action", methods=["POST"])
@require_auth
def combat_action_route():
    from rpg import tools_dnd
    d = request.json or {}
    action = (d.get("action") or "").strip()
    if not action:
        return jsonify({"ok": False, "message": "Ação ausente."}), 400
    if _montando_a_luta(_sessions.get(g.user_id)):
        return jsonify({"ok": False, "message": "Aviso: O Mestre ainda está arrumando o campo. A luta já começa.",
                        "snapshot": {**tools_dnd.combat_snapshot(), "montando": True}})
    res = tools_dnd.combat_action(
        action,
        actor=(d.get("actor") or "").strip(),
        target=(d.get("target") or "").strip(),
        weapon=(d.get("weapon") or "").strip(),
        ability=(d.get("ability") or "").strip(),
        item=(d.get("item") or "").strip(),
    )
    if isinstance(res, dict) and res.get("message"):
        res["message"] = eco.para_o_jogador(res["message"])
    return jsonify(res)


@app.route("/api/combat/reacao", methods=["POST"])
@require_auth
def combat_reacao_route():
    """
    Liga ou desliga uma reação que o motor usa sozinho (Escudo Arcano,
    Esquiva Sobrenatural, Indomável...). O turno do inimigo não para para
    perguntar; quem não quer que o motor use, desliga aqui.
    """
    from rpg import reacoes, tools_dnd
    d = request.json or {}
    msg = reacoes.alternar((d.get("actor") or "").strip(), (d.get("reacao") or "").strip(),
                           bool(d.get("ligada")), (d.get("modo") or "").strip())
    return jsonify({"ok": not msg.startswith("Erro:"), "message": msg,
                    "snapshot": tools_dnd.combat_snapshot()})


@app.route("/api/combat/preview", methods=["POST"])
@require_auth
def combat_preview_route():
    """
    Quem a habilidade VAI atingir, sem gastar nada — para a tela pedir
    confirmação antes de uma magia em área.

    O fogo amigo é regra e continua. O que não pode é acontecer sem aviso: na
    partida relatada, o jogador conjurou uma magia sem descrição visível e
    atingiu os companheiros sem saber que eles estavam na área.
    """
    from rpg import tools_dnd
    d = request.json or {}
    return jsonify(tools_dnd.prever_area(
        (d.get("actor") or "").strip(),
        (d.get("ability") or "").strip(),
        (d.get("target") or "").strip(),
    ))


@app.route("/api/levelup/state", methods=["GET"])
@require_auth
def levelup_state_route():
    from rpg import tools_dnd
    return jsonify(tools_dnd.levelup_snapshot(
        (request.args.get("personagem") or "").strip()))


@app.route("/api/levelup/action", methods=["POST"])
@require_auth
def levelup_action_route():
    from rpg import tools_dnd
    d = request.json or {}
    action = (d.get("action") or "").strip()
    if not action:
        return jsonify({"ok": False, "message": "Ação ausente."}), 400
    return jsonify(tools_dnd.levelup_action(
        action,
        char=(d.get("char") or "").strip(),
        feature=(d.get("feature") or "").strip(),
        choice=(d.get("choice") or "").strip(),
        points=d.get("points", 1),
        distribution=d.get("distribution") if isinstance(d.get("distribution"), dict) else None,
    ))


@app.route("/api/party/overview", methods=["GET"])
@require_auth
def party_overview_route():
    """Os heróis lado a lado, com o resumo de descanso e carga (ver rpg/grupo.py)."""
    from rpg import grupo
    return jsonify(grupo.group_snapshot())


@app.route("/api/heroes/sheet", methods=["GET"])
@require_auth
def hero_sheet_route():
    """Ficha de leitura de um membro do grupo (ver tools_dnd.hero_snapshot)."""
    from rpg import tools_dnd
    return jsonify(tools_dnd.hero_snapshot(
        (request.args.get("personagem") or "").strip()))


@app.route("/api/inventory/state", methods=["GET"])
@require_auth
def inventory_state_route():
    from rpg import tools_dnd
    return jsonify(tools_dnd.inventory_snapshot(
        (request.args.get("personagem") or "").strip()))


@app.route("/api/inventory/action", methods=["POST"])
@require_auth
def inventory_action_route():
    from rpg import tools_dnd
    d = request.json or {}
    action = (d.get("action") or "").strip()
    if not action:
        return jsonify({"ok": False, "message": "Ação ausente."}), 400
    return jsonify(tools_dnd.inventory_action(
        action,
        char=(d.get("char") or "").strip(),
        item=(d.get("item") or "").strip(),
        slot=(d.get("slot") or "").strip(),
        alvo=(d.get("alvo") or "").strip(),
    ))


@app.route("/api/characters/index", methods=["GET"])
@require_auth
def characters_index_route():
    """Todos os personagens, com a categoria e se estão aqui (ver rpg/personagens.py)."""
    from rpg import personagens
    return jsonify(personagens.indice())


@app.route("/api/mundo", methods=["GET"])
@require_auth
def mundo_route():
    """O Mundo da fantasia: renome, facções, títulos, laços, lendas, bestiário e mudanças (rpg/mundo.py)."""
    from rpg import mundo
    return jsonify(mundo.estado())


@app.route("/api/relacoes", methods=["GET"])
@require_auth
def relacoes_route():
    """As relações do romance: afeto, confiança e vínculo de cada pessoa (rpg/relacoes.py)."""
    from rpg import relacoes
    return jsonify(relacoes.lista())


@app.route("/api/characters/sheet", methods=["GET"])
@require_auth
def character_sheet_route():
    """Ficha do personagem: relação com o grupo, ligações, o que o grupo sabe."""
    from rpg import personagens
    return jsonify(personagens.ficha((request.args.get("nome") or "").strip()))


@app.route("/api/characters/relacao", methods=["POST"])
@require_auth
def character_relation_route():
    """
    O jogador corrigindo a relação pela ficha: atitude com o grupo, lealdade
    do companheiro ou o que ele sente por outra pessoa (ver
    personagens.editar_relacao). Devolve a ficha já atualizada, para a tela
    redesenhar sem uma segunda ida ao servidor.
    """
    from rpg import personagens
    dados = request.json or {}
    resultado = personagens.editar_relacao((dados.get("nome") or "").strip(), dados)
    if resultado.get("erro"):
        return jsonify(resultado), 400
    memory.save_campaign()
    return jsonify(resultado)


@app.route("/api/locations/state", methods=["GET"])
@require_auth
def location_state_route():
    """Ficha do local: o que fica dentro, quem está lá e o alcance de cada um."""
    from rpg import locais
    return jsonify(locais.ficha((request.args.get("local") or "").strip()))


@app.route("/api/grimoire/state", methods=["GET"])
@require_auth
def grimoire_state_route():
    from rpg import tools_dnd
    nivel = request.args.get("nivel")
    try:
        nivel = int(nivel) if nivel not in (None, "") else None
    except (TypeError, ValueError):
        nivel = None
    return jsonify(tools_dnd.grimoire_snapshot(
        (request.args.get("personagem") or "").strip(),
        (request.args.get("q") or "").strip(),
        nivel,
        com_catalogo=request.args.get("resumo") not in ("1", "true"),
    ))


@app.route("/api/grimoire/action", methods=["POST"])
@require_auth
def grimoire_action_route():
    from rpg import tools_dnd
    d = request.json or {}
    action = (d.get("action") or "").strip()
    if not action:
        return jsonify({"ok": False, "message": "Ação ausente."}), 400
    nivel = d.get("spell_level")
    try:
        nivel = int(nivel) if nivel not in (None, "") else None
    except (TypeError, ValueError):
        nivel = None
    return jsonify(tools_dnd.grimoire_action(
        action,
        char=(d.get("char") or "").strip(),
        spell=(d.get("spell") or "").strip(),
        query=(d.get("q") or "").strip(),
        spell_level=nivel,
    ))


@app.route("/api/magia/alvos", methods=["GET"])
@require_auth
def magia_alvos_route():
    """Quem pode ser alvo de uma magia conjurada fora do combate."""
    from rpg import tools_dnd
    return jsonify(tools_dnd.alvos_fora_de_combate((request.args.get("actor") or "").strip()))


@app.route("/api/magia/conjurar", methods=["POST"])
@require_auth
def magia_conjurar_route():
    """
    Conjurar fora do combate pela tela. Antes o único caminho era o chat, e o
    Mestre podia narrar a magia sem chamar a ferramenta: nem a mana era gasta.
    """
    from rpg import tools_dnd
    d = request.json or {}
    return jsonify(tools_dnd.conjurar_fora_de_combate(
        (d.get("actor") or "").strip(),
        (d.get("ability") or "").strip(),
        (d.get("target") or "").strip(),
        modo=(d.get("modo") or "").strip(),
        ritual=bool(d.get("ritual")),
    ))


@app.route("/api/map/state", methods=["GET"])
@require_auth
def map_state_route():
    from rpg import mapa
    return jsonify(mapa.mapa_snapshot())


@app.route("/api/quests/state", methods=["GET"])
@require_auth
def quests_state_route():
    from rpg import missoes
    return jsonify(missoes.quest_snapshot())


@app.route("/api/quests/action", methods=["POST"])
@require_auth
def quests_action_route():
    from rpg import missoes
    d = request.json or {}
    action = (d.get("action") or "").strip()
    if not action:
        return jsonify({"ok": False, "message": "Ação ausente."}), 400
    try:
        objetivo = int(d.get("objective", -1))
    except (TypeError, ValueError):
        objetivo = -1
    campos = d.get("fields")
    return jsonify(missoes.quest_action(action, quest=(d.get("quest") or "").strip(),
                                        objective=objetivo,
                                        text=(d.get("text") or ""),
                                        fields=campos if isinstance(campos, dict) else None))


@app.route("/api/loot/state", methods=["GET"])
@require_auth
def loot_state_route():
    from rpg import saque
    return jsonify(saque.loot_snapshot())


@app.route("/api/loot/action", methods=["POST"])
@require_auth
def loot_action_route():
    from rpg import saque
    d = request.json or {}
    action = (d.get("action") or "").strip()
    if not action:
        return jsonify({"ok": False, "message": "Ação ausente."}), 400
    try:
        quantidade = int(d.get("quantity") or 1)
    except (TypeError, ValueError):
        quantidade = 1
    return jsonify(saque.loot_action(
        action,
        item=str(d.get("item") or "").strip(),
        char=(d.get("char") or "").strip(),
        quantity=quantidade,
        coins_to=(d.get("coins_to") or "").strip(),
    ))


@app.route("/api/rest/state", methods=["GET"])
@require_auth
def rest_state_route():
    from rpg import tools_dnd
    return jsonify(tools_dnd.rest_snapshot())


@app.route("/api/rest/action", methods=["POST"])
@require_auth
def rest_action_route():
    from rpg import tools_dnd
    d = request.json or {}
    action = (d.get("action") or "").strip()
    if not action:
        return jsonify({"ok": False, "message": "Ação ausente."}), 400
    return jsonify(tools_dnd.rest_action(action, char=(d.get("char") or "").strip()))


@app.route("/api/shop/state", methods=["GET"])
@require_auth
def shop_state_route():
    from rpg import tools_dnd
    return jsonify(tools_dnd.shop_snapshot(
        (request.args.get("loja") or "").strip(),
        (request.args.get("comprador") or "").strip(),
    ))


@app.route("/api/shop/recap", methods=["GET"])
@require_auth
def shop_recap_route():
    from rpg import tools_dnd
    return jsonify({"text": tools_dnd.shop_recap_payload(
        request.args.get("desde", 0),
        (request.args.get("loja") or "").strip(),
    )})


@app.route("/api/shop/action", methods=["POST"])
@require_auth
def shop_action_route():
    from rpg import tools_dnd
    d = request.json or {}
    action = (d.get("action") or "").strip()
    if not action:
        return jsonify({"ok": False, "message": "Ação ausente."}), 400
    return jsonify(tools_dnd.shop_action(
        action,
        shop=(d.get("shop") or "").strip(),
        char=(d.get("char") or "").strip(),
        item=(d.get("item") or "").strip(),
        quantity=d.get("quantity", 1),
    ))


@app.route("/api/combat/recap", methods=["GET"])
@require_auth
def combat_recap_route():
    from rpg import tools_dnd
    return jsonify({"text": tools_dnd.combat_recap_payload()})


@app.route("/api/combat/mode", methods=["GET", "POST"])
@require_auth
def combat_mode_route():
    if request.method == "GET":
        return jsonify({"mode": memory.campaign.get("combat_mode", memory.PADRAO_COMBATE)})
    mode = ((request.json or {}).get("mode") or "").strip().lower()
    # Só existe a tela tática: o modo narrado foi aposentado.
    if mode != "tela":
        return jsonify({"ok": False, "error": "o combate é sempre na tela tática"}), 400
    memory.campaign["combat_mode"] = mode
    memory.save_campaign()
    return jsonify({"ok": True, "mode": mode})

# ---------------------------------------------------------------------------
# Inicialização
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("=" * 50)
    print("   RPG Agent — Interface Web")
    # Agora o print reflete que ele está aberto para a rede
    print("   Acesse: http://0.0.0.0:7777") 
    print("=" * 50)
    
    # O segredo está no host='0.0.0.0'
    app.run(host='0.0.0.0', debug=False, port=7777, threaded=True)