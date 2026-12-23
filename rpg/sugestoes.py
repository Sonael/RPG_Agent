"""
O que fazer agora: ideias para quem não sabe como continuar a cena.

O pedido leva só o que quem joga já tem na tela: a conversa, o lugar, as
pessoas, os objetivos em aberto e o que o personagem sabe fazer. O roteiro da
missão rápida, os segredos e as notas do Mestre ficam de fora: uma sugestão que
os usasse entregaria a história.
"""
import re

from rpg import memory, rapida_kits

QUANTAS = 4
MAIOR = 240            # letras de uma sugestão


def _nomes(lista) -> list[str]:
    return [p["name"] for p in lista or [] if isinstance(p, dict) and p.get("name")]


def _mochila(char: dict) -> list[str]:
    itens = []
    for i in char.get("inventario") or []:
        nome = i.get("nome") if isinstance(i, dict) else i
        if nome:
            itens.append(str(nome))
    return itens[:12]


def pedido(genero: str, conversa: list[dict], lugar: str, pessoas: list[str], missoes: list[dict],
           vistas: list[str]) -> str:
    """`conversa`: as últimas falas de quem joga e do Mestre, a mais nova no fim."""
    c = memory.campaign
    chars = c.get("characters") or {}
    grupo = _nomes(c.get("party"))
    eu = (c.get("protagonist") or "").strip() or (grupo[0] if grupo else "")
    companheiros = [n for n in grupo if memory.char_key(n) != memory.char_key(eu)]
    ficha = chars.get(memory.char_key(eu)) or {}
    sabe = rapida_kits.resumo_para_o_mestre(ficha) if c.get("dnd_mode") and ficha else ""
    mochila = _mochila(ficha)
    objetivos = [f"{m['titulo']}: {'; '.join(m['abertos'])}" if m.get("abertos") else m["titulo"] for m in missoes[:4]]
    *antes, agora = conversa
    linhas = [
        f"Você ajuda quem joga um RPG de mesa em português do Brasil ({genero}) e não sabe o que fazer agora. "
        f"Sugira {QUANTAS} coisas que o personagem pode fazer ou dizer NESTA cena.",
        "",
        "COMO SUGERIR:",
        "- Cada sugestão é a mensagem pronta que a pessoa mandaria ao Mestre: uma frase, no máximo duas, até 160 letras. "
        "Escreva como a pessoa escreve nas mensagens dela; sem exemplo, na primeira pessoa ('Pergunto a...').",
        "- As quatro bem diferentes entre si: por exemplo conversar com alguém, examinar algo, agir de vez, e uma saída "
        "esperta ou cuidadosa. Use nomes e coisas que estão na cena, e nada genérico como 'explorar o lugar'.",
        "- Diga a tentativa, nunca o resultado: não conte o que acontece depois, nem se deu certo.",
        "- Use só o que está escrito aqui embaixo. Não invente pessoa, objeto, passagem nem informação, e não diga o que "
        "o personagem não tem como saber.",
        "- Se o Mestre fez uma pergunta, responda a ela. Decida só pelo personagem de quem joga.",
        "- Não fale de regras, dados, CD nem números. Sem emoji.",
        "",
    ]
    if eu:
        linhas.append(f"O PERSONAGEM DE QUEM JOGA: {sabe or eu}")
    if mochila:
        linhas.append(f"ELE CARREGA: {', '.join(mochila)}")
    if companheiros:
        linhas.append(f"COM ELE: {', '.join(companheiros)}")
    if lugar:
        linhas.append(f"LUGAR: {lugar}")
    if pessoas:
        linhas.append(f"QUEM COSTUMA ESTAR AQUI (só vale se a cena mostrar): {', '.join(pessoas[:8])}")
    if objetivos:
        linhas.append("O QUE ELE QUER RESOLVER: " + " | ".join(objetivos))
    if antes:
        linhas += ["", "ANTES:"]
        linhas += [f"{'Mestre' if m.get('role') == 'assistant' else 'Quem joga'}: {(m.get('text') or '')[-700:]}" for m in antes]
    linhas += ["", "A CENA AGORA:", (agora.get("text") or "")[-4000:]]
    if vistas:
        linhas += ["", "JÁ SUGERIDAS (traga outras ideias): " + " | ".join(vistas)]
    return "\n".join(linhas + ["", 'Responda só com JSON: {"sugestoes": ["...", "...", "...", "..."]}'])


def limpar(dados: dict) -> list[str]:
    """As sugestões prontas para o campo de escrever. ValueError se não sobrou lista."""
    saida: list[str] = []
    for s in dados.get("sugestoes") or []:
        if isinstance(s, dict):
            s = s.get("texto") or s.get("text") or ""
        if not isinstance(s, str):
            continue
        s = re.sub(r"^\s*(?:\d+[.)]|[-\u2022*])\s+", "", " ".join(s.split())).replace("*", "")
        if len(s) > 1 and s[0] in "\"\u201c" and s[-1] in "\"\u201d":
            s = s[1:-1].strip()
        # Uma barra no começo viraria comando; texto comprido não cabe no campo.
        if not s or s[0] in "/[" or len(s) > MAIOR or s.lower() in (x.lower() for x in saida):
            continue
        saida.append(s)
    if len(saida) < 2:
        raise ValueError("As sugestões não saíram como deviam. Tente de novo.")
    return saida[:QUANTAS]
