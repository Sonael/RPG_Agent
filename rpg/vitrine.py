"""
vitrine.py: o que o menu mostra de cada campanha.

A lista do menu só dizia "Cap. 1 · 9 personagens · 15 eventos", que não lembra
ninguém de onde a história parou. Aqui sai o resumo que o jogador reconhece:
o gênero (que escolhe a peça do tabuleiro), o lugar, a hora do mundo, o grupo
com a vida de cada um, a missão em andamento e o último acontecimento.

Só leitura, e tolerante: a campanha pode ser antiga, importada ou escrita à
mão, e um campo torto não pode derrubar o menu inteiro.
"""
from rpg import memory, rapida

MAX_NO_GRUPO = 8
MAX_ULTIMO = 320


def _texto(valor) -> str:
    return " ".join(valor.split()) if isinstance(valor, str) else ""


def _inteiro(valor, padrao=None):
    try:
        return int(valor)
    except (TypeError, ValueError):
        return padrao


def _lista(valor) -> list:
    return valor if isinstance(valor, list) else []


def _cortar(texto: str, limite: int) -> str:
    """Corta no fim de uma palavra, com reticências."""
    if len(texto) <= limite:
        return texto
    return texto[:limite].rsplit(" ", 1)[0].rstrip(" ,;:.") + "..."


def _grupo(dados: dict, com_regras: bool) -> list[dict]:
    personagens = dados.get("characters")
    personagens = personagens if isinstance(personagens, dict) else {}
    por_nome = {str(k).strip().lower(): v for k, v in personagens.items() if isinstance(v, dict)}

    membros = [m for m in _lista(dados.get("party")) if isinstance(m, dict) and _texto(m.get("name"))]
    protagonista = _texto(dados.get("protagonist"))
    if protagonista and not any(_texto(m["name"]).lower() == protagonista.lower() for m in membros):
        membros.insert(0, {"name": protagonista})

    saida = []
    for m in membros[:MAX_NO_GRUPO]:
        nome = _texto(m["name"])
        item = {"nome": nome, "papel": _texto(m.get("role"))}
        ficha = por_nome.get(nome.lower(), {}).get("sheet")
        if com_regras and isinstance(ficha, dict):
            item["papel"] = item["papel"] or _texto(ficha.get("classe"))
            vida, teto = _inteiro(ficha.get("vida_atual")), _inteiro(ficha.get("vida_max"))
            if vida is not None and teto:
                item["vida"], item["vida_max"] = max(0, vida), teto
        saida.append(item)
    return saida


def _missao(dados: dict) -> dict | None:
    """A missão ativa mais recente, com quantos objetivos já foram."""
    quests = dados.get("quests")
    ativas = [q for q in (quests.values() if isinstance(quests, dict) else [])
              if isinstance(q, dict) and q.get("status") == "ativa" and _texto(q.get("titulo"))]
    if not ativas:
        return None
    ultima = ativas[-1]
    objetivos = [o for o in _lista(ultima.get("objetivos")) if isinstance(o, dict)]
    return {"titulo": _texto(ultima["titulo"]), "total": len(objetivos),
            "feitos": sum(1 for o in objetivos if o.get("feito")), "outras": len(ativas) - 1}


def _ultimo(dados: dict) -> str:
    """O último acontecimento; sem nenhum, o começo da história."""
    for evento in reversed(_lista(dados.get("events"))):
        resumo = _texto(evento.get("summary")) if isinstance(evento, dict) else ""
        if resumo:
            return _cortar(resumo, MAX_ULTIMO)
    return _cortar(_texto(dados.get("story_summary")) or _texto(dados.get("current_scene")), MAX_ULTIMO)


def resumo(dados: dict) -> dict:
    """O que o menu desenha de uma campanha, a partir do `data` guardado."""
    dados = dados if isinstance(dados, dict) else {}
    genero, com_regras = memory.regras_e_genero(dados.get("campaign_type"), dados.get("dnd_mode"))
    relogio = dados.get("relogio")
    relogio = relogio if isinstance(relogio, dict) else {}
    return {
        "genero": genero,
        "dnd": com_regras,
        "dia": _inteiro(relogio.get("dia")),
        "hora": _inteiro(relogio.get("hora")),
        "minutos": _inteiro(relogio.get("minutos"), 0),
        "grupo": _grupo(dados, com_regras),
        "missao": _missao(dados),
        "ultimo": _ultimo(dados),
        # {"etapa", "total", "fim"} na missão rápida; None na campanha comum.
        "rapida": rapida.para_a_barra(dados),
    }
