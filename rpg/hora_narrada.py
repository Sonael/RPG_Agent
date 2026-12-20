"""
hora_narrada.py

A hora do dia que a narração MOSTRA, para o relógio do mundo não a contradizer.

O relógio só andava por duração: o mestre escrevia `tempo: 2h — viagem` e o
motor somava. Quando ele narrava "O amanhecer rompe na floresta" tendo
começado às 20h, a conta de horas era dele, e ele errava: a barra mostrava
"Dia 1, 22h" embaixo de um sol a pino. A duração continua valendo; aqui a
narração dá o ponto de chegada, e o relógio anda até ele.

Três forças de menção, medidas nas narrações de uma campanha real:

  • ACONTECIMENTO ("o sol nasce", "na manhã seguinte", "a noite cai"): move o
    relógio sozinho, até 24 horas;
  • CÉU ("o sol da manhã banha as ruas", "ao anoitecer"): também move sozinho,
    mas até 14 horas — mais que isso é descuido de narração, e não um dia;
  • MENÇÃO ("a tarde quente", "a noite"): só acerta o relógio quando o tempo
    já andou neste turno, e até 12 horas.

Fica de fora o que não é agora: fala de personagem, pergunta ao jogador ("o
que fazem ao amanhecer?"), plano ("antes do amanhecer"), lembrança ("a noite
passada") e comparação ("escuro como a noite").
"""
from __future__ import annotations

import re
import unicodedata

# nome → (começo, fim, hora em que se chega). A noite dá a volta na meia-noite.
FAIXAS = {
    "madrugada":  (0, 6, 2),
    "amanhecer":  (5, 8, 6),
    "manha":      (6, 12, 8),
    "meio-dia":   (11, 14, 12),
    "tarde":      (12, 18, 15),
    "entardecer": (16, 20, 18),
    "anoitecer":  (18, 24, 20),
    "noite":      (18, 30, 20),
    "meia-noite": (23, 26, 24),
    "dia seguinte": (6, 12, 8),
}
# Quanto o relógio pode estar DEPOIS da faixa sem ser contradição: às 9h,
# "o sol nasce" é folga de narração, e não o amanhecer do dia seguinte.
FOLGA = 2
ACONTECIMENTO, CEU, MENCAO = 3, 2, 1
LIMITE = {ACONTECIMENTO: 24, CEU: 14, MENCAO: 12}

# O que, na mesma frase, diz que a hora citada não é a de agora.
_NAO_E_AGORA = re.compile(
    r"\b(?:amanha|ontem|anteontem|antes d[aeo]s?|ate (?:o|a|ao|que)|desde|durante"
    r"|passad[ao]s?|anterior(?:es)?|ultima noite|outrora|costuma\w*|sempre que|toda (?:noite|manha|tarde)"
    r"|todas as|cada (?:noite|manha|tarde|amanhecer)|lembr\w+|record\w+|memoria|sonh\w+|pesadelo"
    r"|como (?:a|o|se|uma?)|parec\w+|quando (?:o|a) (?:sol|noite|lua|dia) \w+r(?:em)?\b|se (?:o|a) (?:sol|noite)"
    r"|promet\w+|plane\w+|pretend\w+|espera(?:r|ndo|m)? (?:o|a|pel[ao])|aguard\w+|falta\w*|logo sera|em breve"
    r"|restam|proxim[ao]s?|pront[ao]s? para|para (?:o|a) (?:amanhecer|noite|manha|anoitecer)"
    r"|uma? (?:noite|manha|tarde) de (?:sono|descanso)|(?:manha|tarde|noite) de hoje|so \w+ a noite)\b")
# Futuro do presente, com acento ("partirão", "chegará"): é plano.
_FUTURO = re.compile(r"\b\w+(?:ará|erá|irá|arei|erei|irei|arão|erão|irão|aremos|eremos|iremos)\b", re.IGNORECASE)

_FORTES = [(nome, re.compile(r"\b(?:" + er + r")\b")) for nome, er in (
    ("amanhecer",
     r"amanhec(?:e|eu|ia|endo)|(?:o|novo) (?:amanhecer|alvorecer) \w+|(?:a )?alvorada (?:rompe|chega|encontra|tinge|surge)\w*"
     r"|(?:no|ao|com o) (?:raiar|nascer|romper) d[oa] (?:sol|dia|aurora|manha)|(?:no|ao|com o) (?:amanhecer|alvorecer)"
     r"|primeir[oa]s? (?:raios?|luz|luzes|claridade) d[oae] (?:sol|dia|manha|amanhecer|alvorada|aurora)"
     r"|(?:o )?sol (?:\w+ )?(?:nasce|nasceu|desponta|despontou|raia|raiou)|o dia (?:nasce|nasceu|clareia|clareou|raia|raiou)"),
    ("manha", r"a manha (?:chega|chegou|nasce|encontra)|manha alta|ja e (?:de )?manha"),
    ("dia seguinte", r"no (?:dia|outro dia) seguinte|no outro dia|(?:na|da) manha seguinte"),
    ("meio-dia", r"(?:e|ja e) meio-?\s?dia|sol a pino|ao zenite|no zenite|sol do meio-?\s?dia"),
    ("tarde", r"na tarde seguinte|a tarde (?:chega|chegou|avanca|avancou|cai)|ja e (?:de )?tarde|meio da tarde"),
    ("entardecer",
     r"entardec(?:e|eu|ia|endo)|fim d[ae] tarde|final d[ae] tarde|crepusculo"
     r"|por do sol|(?:o )?sol (?:\w+ )?(?:se poe|se pos|se punha|mergulha|comeca a se por|comeca a descer)"),
    ("anoitecer", r"anoitec(?:e|eu|ia|endo)|com o anoitecer|(?:a )?noite (?:cai|caiu|chega|chegou|desce|desceu|se instala|se fecha)"
                  r"|ca(?:i|iu) a noite|noite caindo|noite (?:ja )?domina|na noite seguinte|ja e noite"),
    ("meia-noite", r"(?:a|e|ja e|por volta da|perto da) meia-?\s?noite"),
    ("madrugada", r"(?:na|e|de|em plena|alta) madrugada|altas horas da noite"),
)]
_CEU = [(nome, re.compile(r"\b(?:" + er + r")\b")) for nome, er in (
    ("manha", r"sol (?:matinal|da manha)|sol d[ea]sta manha"),
    ("meio-dia", r"(?:ao|por volta d[eo]|perto d[eo]) meio-?\s?dia"),
    ("tarde", r"sol (?:d[ea]sta|da) tarde"),
    ("entardecer", r"(?:o|ao|no) entardecer"),
    ("anoitecer", r"(?:ao|no) anoitecer|escuridao da noite"),
)]
_MENCOES = [(nome, re.compile(r"\b(?:" + er + r")\b")) for nome, er in (
    ("manha", r"(?:a|da|na|de|desta|nesta) manha|matinal|matinais"),
    ("tarde", r"(?:a|da|na|de|desta|nesta) tarde|vespertin[oa]"),
    ("noite", r"(?:a|da|na|de|desta|nesta|sob a|em plena) noite|noturn[oa]s?|luar|lua cheia"),
)]

# Fala de personagem: entre aspas, ou a linha que abre com travessão.
_FALA = re.compile(r"\"[^\"\n]*\"|“[^”]*”|«[^»]*»|^\s*[—–]\s.*$", re.MULTILINE)
_FRASE = re.compile(r"(?<=[.!?…;])\s+|\n+")


def _norm(texto: str) -> str:
    sem = unicodedata.normalize("NFD", str(texto or ""))
    return "".join(c for c in sem if unicodedata.category(c) != "Mn").lower()


def horas_citadas(narracao: str) -> list[tuple[str, int]]:
    """As horas do dia que a narração mostra, na ordem: (nome, força)."""
    achados = []
    for frase in _FRASE.split(_FALA.sub(" ", narracao or "").replace("*", "").replace("_", " ")):
        limpa = " ".join(_norm(frase).split())
        if not limpa or _FUTURO.search(frase) or _NAO_E_AGORA.search(limpa):
            continue
        if limpa.endswith("?") and not re.search(r"\bagora que\b", limpa):
            continue
        da_frase = []
        for forte, tabela in ((ACONTECIMENTO, _FORTES), (CEU, _CEU), (MENCAO, _MENCOES)):
            for nome, er in tabela:
                for m in er.finditer(limpa):
                    # "fim da tarde" é entardecer, e não também uma tarde.
                    if any(m.start() < f and i < m.end() for i, f, _, _ in da_frase):
                        continue
                    da_frase.append((m.start(), m.end(), nome, forte))
        achados += [(nome, forte) for _, _, nome, forte in sorted(da_frase)]
    return achados


def _falta(agora: int, nome: str, dia_virou: bool = False) -> int:
    """Quantas horas até a próxima vez que o relógio mostra `nome`; 0 se já mostra."""
    ini, fim, alvo = FAIXAS[nome]
    hora = agora % 24
    if nome == "dia seguinte":
        # Atravessa a meia-noite. Se já atravessou, ou se é cedo, está certo.
        return 0 if dia_virou or 5 <= hora <= 9 else (alvo - hora) % 24
    if any(ini <= h < fim + FOLGA for h in (hora, hora + 24)):
        return 0
    # Pouco antes da faixa: entra nela pelo começo da hora de chegada.
    return (alvo - hora) % 24


def ate(agora: int, nome: str) -> int:
    """Horas de `agora` até a hora do dia pedida, para "tempo: até o amanhecer"."""
    return (FAIXAS[nome][2] - agora) % 24


def acerto(narracao: str, antes: int, depois: int) -> tuple[int, str]:
    """
    Quantas horas o relógio ainda precisa andar para não contradizer a
    narração, e o nome da hora narrada. (0, "") quando está de acordo.

    antes, depois: o relógio no começo do turno e agora, em horas absolutas
    (dia * 24 + hora).
    """
    citadas = horas_citadas(narracao)
    claras = [c for c in citadas if c[1] > MENCAO]
    # "O sol da manhã inunda a sala, após a noite de sono": quem diz a hora é
    # o sol, e não a noite citada depois dele.
    if claras or depois <= antes:
        citadas = claras
    if not citadas:
        return 0, ""
    nome, forca = citadas[-1]
    virou = depois // 24 > antes // 24

    def chegar(de: int) -> int:
        # Quem amanheceu na cena passou a noite, mesmo que ela termine à
        # noite: das 22h, "o sol nasce... a noite cai" são 22 horas, não zero.
        for manha in ("amanhecer", "dia seguinte"):
            if nome != manha and (manha, ACONTECIMENTO) in citadas:
                de += _falta(de, manha, virou)
                break
        return de + _falta(de, nome, virou)

    chegada = chegar(antes)
    if chegada <= depois:
        # O mestre passou um pouco da hora narrada: não vale um dia inteiro.
        if depois - chegada < 6:
            return 0, ""
        chegada = depois + _falta(depois, nome, virou)
    andar = chegada - depois
    # Um salto maior que o limite é mais provavelmente leitura errada do que
    # tempo esquecido.
    if andar <= 0 or andar > LIMITE[forca]:
        return 0, ""
    return andar, nome
