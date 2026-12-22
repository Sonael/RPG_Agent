"""
modelos.py
Quais modelos do Google servem para narrar, e o que o jogo sabe de cada um.

A lista do menu vem da própria chave do jogador (POST /api/gemini/models), e
por isso não envelhece. Mas a listagem do Google traz TUDO que atende
`generateContent`: voz, imagem, transcrição, robótica, decisão, apelidos
("gemini-flash-latest"), cópias datadas e modelos já aposentados, que o Google
desvia para outro. O jogo barrava alguns por palavra ("image", "live"), e cada
especialidade nova que o Google lançava passava direto para o menu.

Aqui a regra é ao contrário: entra só o que tem a FORMA de um modelo de texto.

    gemini-3.5-flash-lite      gemini-<versão>-<nome>
    gemini-3.1-pro-preview     o mesmo, em teste
    gemini-4-hydrogen          a geração 4 usa nomes no lugar de flash e pro
    gemini-helium              e um deles veio sem a versão

Um modelo de texto novo aparece sozinho; "gemini-3.8-flash-tts" ou
"gemini-embedding-2" não têm essa forma. As poucas especialidades que têm
("gemini-4-live") estão em _NAO_NARRAM.

Fonte dos fatos: ai.google.dev/gemini-api/docs, páginas models, pricing e
deprecations, lidas em 2026-12-22. `scripts/listar_modelos.py` mostra o que a
sua chave enxerga e o que o menu faz com cada um.
"""

from __future__ import annotations

import re

# O narrador de quem não escolheu nenhum (menu.js tem o mesmo, pelo nome).
PADRAO = "gemini-3.5-flash-lite"

# Pedidos por minuto e por dia na cota grátis. A API de listagem NÃO informa, e
# a documentação manda olhar no AI Studio, na página de limites do projeto. Um
# modelo fora daqui aparece sem número, em vez de um palpite.
MODEL_LIMITS = {
    # Leituras de terceiros de nov/dez de 2026. É o modelo da caixa "modelo
    # melhor para criar o mundo" (server.MODELO_DO_MUNDO); para narrar, 20
    # pedidos rendem uns 6 turnos por dia.
    "gemini-4-hydrogen":      {"rpd": 20,  "rpm": 5},
    "gemini-3.1-flash-lite":  {"rpd": 500, "rpm": 15},
    "gemini-3-flash-preview": {"rpd": 20,  "rpm": 5},
    "gemini-2.5-flash-lite":  {"rpd": 20,  "rpm": 10},

    "default":                {"rpd": 500, "rpm": 15},
}

# Não têm cota grátis: com uma chave sem faturamento, o primeiro turno falha.
SO_PAGOS = frozenset({
    "gemini-4-carbon", "gemini-4-neon", "gemini-3.1-pro-preview",
})

# O Google desligou, ou desvia o pedido para outro modelo (e cobra o preço do
# outro). Fora do menu; quem chegar com um deles vai para o substituto.
APOSENTADOS = {
    "gemini-4-argon":                "gemini-4-carbon",
    "gemini-3.7-flash":              "gemini-3.8-flash",
    "gemini-3.5-flash":              "gemini-3.6-flash",
    "gemini-3.1-flash-lite-preview": "gemini-3.1-flash-lite",
    "gemini-3-pro-preview":          "gemini-3.1-pro-preview",
    "gemini-2.5-pro":                "gemini-3.8-flash",
    "gemini-2.5-flash":              "gemini-3.5-flash-lite",
    "gemini-2.0-flash":              "gemini-3.6-flash",
    "gemini-2.0-flash-lite":         "gemini-3.1-flash-lite",
}

_FORMA = re.compile(r"gemini-(?:(\d+)(?:\.\d+)?-)?(flash-lite|[a-z]+)(?:-preview)?")

# Têm a forma de um modelo de texto e não são.
_NAO_NARRAM = frozenset({
    "live", "transcribe", "tts", "audio", "image", "video", "omni", "embedding",
    "decision", "robotics", "translate", "latest", "exp", "preview",
})

# A geração de um nome sem versão ("gemini-helium" é da família 4).
_GERACAO_SEM_VERSAO = 4


def narra(model_id: str) -> bool:
    """Se o modelo é de texto, do Gemini, e o Google ainda o mantém."""
    m = _FORMA.fullmatch(model_id or "")
    return bool(m) and m[2] not in _NAO_NARRAM and model_id not in APOSENTADOS


def _geracao(model_id: str) -> int:
    m = _FORMA.fullmatch(model_id)
    return int(m[1]) if m and m[1] else _GERACAO_SEM_VERSAO


def familia(model_id: str) -> str:
    """O título do grupo no menu."""
    return f"Google Gemini {_geracao(model_id)}"


def _versao(model_id: str) -> float:
    m = re.match(r"gemini-(\d+(?:\.\d+)?)-", model_id)
    return float(m[1]) if m else float(_GERACAO_SEM_VERSAO)


def para_o_menu(listados) -> list[dict]:
    """
    Do que o Google listou, só o que narra, do mais novo para o mais antigo.
    `listados` são os itens de `models` da API (name, displayName,
    supportedGenerationMethods).
    """
    saida = {}
    for m in listados:
        mid = (m.get("name") or "").removeprefix("models/")
        if not narra(mid) or "generateContent" not in (m.get("supportedGenerationMethods") or []):
            continue
        limites = MODEL_LIMITS.get(mid)
        saida[mid] = {
            "id":      mid,
            "label":   m.get("displayName") or mid,
            "familia": familia(mid),
            "rpm":     limites["rpm"] if limites else None,
            "rpd":     limites["rpd"] if limites else None,
            "pago":    mid in SO_PAGOS,
        }
    return sorted(saida.values(), key=lambda x: (-_geracao(x["id"]), -_versao(x["id"]), x["label"]))


def do_pedido(model_id: str) -> str:
    """
    O modelo que vai mesmo narrar. Quem tinha guardado um que saiu do jogo (o
    DeepSeek, o Gemma, um Gemini aposentado) cai no substituto ou no padrão, em
    vez de num erro do Google no meio do turno.
    """
    model_id = (model_id or "").strip()
    if model_id in APOSENTADOS:
        return APOSENTADOS[model_id]
    return model_id if model_id.startswith("gemini-") else PADRAO
