"""
epilogo.py
O que mudou na cena, anotado DEPOIS de narrar.

POR QUE EXISTE
──────────────
O mestre chamava as ferramentas ANTES de escrever a narração. Para registrar
um lugar novo ele precisava prever o que estava prestes a narrar — e no
momento da chamada o fato ainda não existe. Resultado medido numa campanha de
91 turnos: 10 das 72 mensagens digitadas pelo jogador foram para cobrar
registro ("adicione Ravenrust ao mapa", "salve o personagem torbin",
"atualize a hora"). Um de cada sete turnos dele.

Agora a resposta termina com um bloco escondido, que o jogador não vê:

    [[registro]]
    local: Ponte Quebrada
    tempo: 2h — viagem pela trilha
    lugar: Ponte Quebrada (dentro de: Vale de Oakhaven) — tábuas podres
    gente: Aldric — ferreiro da vila
    fato: ponte_atravessada=sim
    [[/registro]]

Escrever isso é continuar escrevendo texto, na ordem natural (narra, depois
anota), e são CINCO nomes de campo para lembrar em vez de 117 ferramentas.
Quem chama a ferramenta é o servidor, aqui, com regras que dão para testar.

O QUE O SERVIDOR NÃO ACEITA
  • Nome que não aparece na narração do turno — a mesma trava dos avisos:
    sem evidência no texto, não vira registro.
  • Mais do que o teto por turno (3 lugares, 3 pessoas, 2 fatos).
  • O que já está igual na memória: não regrava.
  • Dado, vida, XP e combate NÃO passam por aqui. Isso continua sendo
    ferramenta antes da narração, porque o resultado muda o que se narra.
"""

from __future__ import annotations

import re
import unicodedata

from rpg import memory

ABRE = "[[registro]]"
FECHA = "[[/registro]]"

# Tolerante: cerca de markdown em volta, espaço sobrando, caixa trocada.
#
# E tolerante ao fechamento QUE NÃO VEIO. O bloco é a última coisa que o
# mestre escreve, então é o primeiro pedaço a morrer quando a resposta bate no
# teto de tokens: o que chega termina em "[[/registro" ou no meio de uma
# linha. Exigindo o marcador exato, nada casava — e a resposta INTEIRA, com o
# bloco à mostra, ia para a tela e para o histórico, onde reaparecia a cada
# vez que o jogador abria a campanha. Aconteceu numa partida de verdade.
#
# Agora o fecho é opcional: sem ele, o bloco vai do "[[registro]]" até o fim
# do texto. É sempre o certo a fazer — depois do marcador de abertura não há
# mais narração, só campos, e os que chegaram continuam valendo.
_BLOCO_RE = re.compile(
    r"`{0,3}\s*\[\[\s*registro\s*\]\]\s*(.*?)"
    r"(?:\s*\[\[\s*/\s*registro\s*\]?\]?\s*`{0,3}|\s*$)",
    re.IGNORECASE | re.DOTALL,
)


def sem_bloco(texto: str) -> str:
    """
    O texto sem nenhum bloco de fechamento.

    Rede de segurança para o histórico: mensagem gravada ANTES desta tolerância
    existir carrega o bloco dentro dela, e sem isto continuaria aparecendo na
    tela a cada reabertura da campanha — e voltando ao mestre no recap.
    """
    return _BLOCO_RE.sub("", texto or "").strip()

CAMPOS = ("local", "tempo", "lugar", "gente", "morreu", "fato", "relacao", "cena",
          "capitulo", "diario", "sabe")
# Como o campo aparece ESCRITO no bloco: a leitura tira o acento, o prompt não.
ESCRITO = {"relacao": "relação", "capitulo": "capítulo", "diario": "diário"}
TETO = {"lugar": 3, "gente": 3, "morreu": 4, "fato": 2, "local": 1, "tempo": 1, "relacao": 2,
        "cena": 1, "capitulo": 1, "diario": 1, "sabe": 2}

# "Helena → Selene -20 — odiou o controle velado"
# "Selene ↔ Sonael +30 — amigos de infância"
# O sinal é opcional porque "Selene → Helena 0 — não notou nada" é uma linha
# legítima: ela declara que ESTE lado não mudou, e é assim que o mestre faz um
# sentimento valer só de um lado.
_RELACAO_RE = re.compile(
    r"^\s*(?P<a>[^→↔<>-]+?)\s*(?P<seta>→|↔|->|<->|<-->)\s*(?P<b>.+?)\s*"
    r"(?P<delta>[+-]?\s*\d{1,3})\s*(?:[—–:]|\s-\s)?\s*(?P<motivo>.*)$"
)
# Uma cena não vira ódio em amor: o passo de um turno tem teto.
PASSO_MAXIMO = 30

# ---------------------------------------------------------------------------
# O mesmo par não muda de novo tão cedo
# ---------------------------------------------------------------------------
# Aconteceu numa partida: o jogador pediu ao mestre OPÇÕES do que fazer. A
# resposta resumiu a sessão ("a reaproximação sincera entre Helena e Selene") e
# fechou o turno registrando a relação de novo — por um acontecimento de dois
# turnos antes. Ao reabrir a campanha, o recap contou a mesma história e ela
# subiu uma terceira vez.
#
# A causa é a natureza do fechamento: o mestre anota o que a resposta DIZ, e
# uma resposta que recapitula diz coisas antigas. Não há como distinguir isso
# pelo texto com honestidade.
#
# A trava é por par: uma relação entre duas pessoas só torna a mudar depois de
# alguns turnos. Resumo e recap caem nela; a cena seguinte de verdade, não —
# um turno é uma troca inteira entre jogador e mestre, e três deles são uma
# cena. Quem edita pela ficha não passa por aqui.
TURNOS_ENTRE_MUDANCAS = 3


def _mudou_ha_pouco(a: str, b: str) -> int:
    """Quantos turnos faltam para este par poder mudar de novo (0 = pode)."""
    marcas = memory.campaign.get("_relacao_turno") or {}
    ultimo = marcas.get(f"{_norm(a)}|{_norm(b)}")
    if ultimo is None:
        return 0
    faltam = TURNOS_ENTRE_MUDANCAS - (memory.turno_atual() - int(ultimo))
    return max(0, faltam)


def _marcar_mudanca(a: str, b: str) -> None:
    marcas = memory.campaign.setdefault("_relacao_turno", {})
    if not isinstance(marcas, dict):
        marcas = {}
        memory.campaign["_relacao_turno"] = marcas
    marcas[f"{_norm(a)}|{_norm(b)}"] = memory.turno_atual()
    # Sem teto, o dicionário cresceria com o número de pares da campanha.
    if len(marcas) > 80:
        for k in sorted(marcas, key=marcas.get)[:len(marcas) - 80]:
            marcas.pop(k, None)

# O nome do campo aceita acento: "relação:" é o que o mestre escreve, e
# [a-z] deixava a linha inteira de fora sem dizer por quê.
_LINHA_RE = re.compile(r"^\s*[-*•]?\s*([A-Za-zÀ-ÿ]+)\s*:\s*(.+?)\s*$")
# "2h — viagem", "2 horas: viagem", "3h de caminhada", "1h30 — subida",
# "30m — o debate diante do mural", "45 min de conversa"
#
# MINUTOS ENTRARAM DEPOIS, e por medição. Numa campanha de 34 turnos o mestre
# escreveu "30m" duas vezes e levou "não dá para ler as horas" — enquanto o
# jogador cobrava o relógio no chat SEIS vezes. O mestre estava tentando fazer
# o tempo andar e o motor recusava; o relógio congelava; o jogador perguntava
# que horas eram. Era o problema original do bloco, invertido.
_TEMPO_RE = re.compile(
    r"^\s*(?:(?P<h>\d{1,3})\s*(?:h|hs|horas?)(?:\s*(?P<hm>\d{1,2})\s*(?:m|min|minutos?)?)?"
    r"|(?P<m>\d{1,3})\s*(?:m|min|minutos?)\b"
    r"|(?P<so_numero>\d{1,3}))"
    r"\s*[—–:-]?\s*(?P<motivo>.*)$", re.IGNORECASE)


# "até o amanhecer — viagem", "até as 6h — vigília": a hora de chegada, para o
# mestre não ter de fazer a conta de horas (ver rpg/hora_narrada.py).
_ATE_RE = re.compile(
    r"^\s*ate (?:o |a |as |ao )?(?:(?P<hora>\d{1,2})\s*(?:h|hs|horas?)\b"
    r"|(?P<nome>amanhecer|alvorecer|alvorada|raiar do (?:sol|dia)|nascer do (?:sol|dia)|manha(?: seguinte)?"
    r"|dia seguinte|meio-?\s?dia|tarde|entardecer|crepusculo|por do sol|anoitecer|noite|meia-?\s?noite|madrugada)\b)")
_NOME_DA_HORA = {"alvorecer": "amanhecer", "alvorada": "amanhecer", "manha seguinte": "manha",
                 "dia seguinte": "manha", "crepusculo": "entardecer", "por do sol": "entardecer"}


def _horas_ate(valor: str) -> int | None:
    """Quantas horas faltam para a hora que a linha pede; None se ela não pede hora."""
    from rpg import hora_narrada, tools_dnd as td
    m = _ATE_RE.match(_norm(valor))
    if not m:
        return None
    agora = td._agora_em_horas()
    if m.group("hora"):
        return (int(m.group("hora")) - agora) % 24 if int(m.group("hora")) <= 24 else None
    nome = re.sub(r"(meio|meia)-?\s?(dia|noite)", r"\1-\2", m.group("nome"))
    if nome.startswith(("raiar", "nascer")):
        nome = "amanhecer"
    return hora_narrada.ate(agora, _NOME_DA_HORA.get(nome, nome))


def _acertar_o_relogio(narracao: str, antes: int | None) -> str:
    """
    Anda o relógio até a hora que a narração mostra, quando ele a contradiz.
    Devolve o registro do que fez ("" quando já estavam de acordo).
    """
    from rpg import hora_narrada, tools_dnd as td
    if antes is None or td._em_combate():
        return ""
    horas, nome = hora_narrada.acerto(narracao, antes, td._agora_em_horas())
    if not horas:
        return ""
    motivo = f"a narração chegou a: {nome}"
    td.advance_time(horas, motivo)
    memory.campaign["relogio"]["minutos"] = 0
    return f"advance_time({horas}, {motivo!r})"


def _minutos_da_linha(m) -> int:
    """Quantos minutos a linha pede, somando horas e minutos escritos juntos."""
    if m.group("m") is not None:
        return int(m.group("m"))
    horas = m.group("h") or m.group("so_numero") or "0"
    minutos = int(m.group("hm") or 0)
    return int(horas) * 60 + minutos
# "Ponte Quebrada (dentro de: Vale) — tábuas podres"
_DENTRO_RE = re.compile(r"\((?:dentro\s+de|em)\b\s*:?\s*(.+?)\)", re.IGNORECASE)
_FATO_RE = re.compile(r"^\s*([\w ]+?)\s*=\s*(.+?)\s*$")


def _norm(texto: str) -> str:
    sem = unicodedata.normalize("NFD", str(texto or ""))
    sem = "".join(c for c in sem if unicodedata.category(c) != "Mn")
    return " ".join(sem.lower().split())


def extrair(texto: str) -> tuple[str, dict[str, list[str]]]:
    """
    Devolve (narração sem o bloco, campos). Sem bloco, campos vem vazio.

    O bloco sai do texto ANTES de qualquer coisa: ele não vai para a tela nem
    para o histórico da conversa.
    """
    campos: dict[str, list[str]] = {}
    achado = _BLOCO_RE.search(texto or "")
    if not achado:
        return (texto or "").strip(), campos

    for linha in achado.group(1).splitlines():
        m = _LINHA_RE.match(linha)
        if not m:
            continue
        campo, valor = _norm(m.group(1)), m.group(2).strip()
        campo = {"lugares": "lugar", "pessoas": "gente", "pessoa": "gente",
                 "npc": "gente", "hora": "tempo", "fatos": "fato",
                 "relacoes": "relacao", "relacionamento": "relacao",
                 "evento": "cena", "acontecimento": "cena",
                 "cap": "capitulo"}.get(campo, campo)
        if campo not in CAMPOS or not valor or valor in ("-", "—", "nenhum", "nada"):
            continue
        campos.setdefault(campo, []).append(valor)

    limpo = (texto[:achado.start()] + texto[achado.end():]).strip()
    return limpo, campos


def _tem_evidencia(nome: str, narracao: str) -> bool:
    """
    O nome precisa aparecer na narração do turno. Sem isso, não registra — é
    o que impede o bloco de virar porta para inventar gente e lugar que a
    história não teve.

    "APARECER" NÃO É "COINCIDIR". A primeira medição real mostrou o custo de
    exigir o nome inteiro: três dos cinco registros recusados eram o nome
    completo do bloco contra a forma curta da cena —

        bloco:    gente: Mestre Alquimista Faelar
        narração: "Atrás do balcão, o velho Faelar ergue os olhos."

    Perder esse registro é pior do que aceitar um nome um pouco inflado: o
    mestre está batizando o que ACABOU de narrar. Basta uma palavra distinta
    do nome aparecer na cena.
    """
    n = _norm(nome)
    if not n:
        return False
    texto = _norm(narracao)

    palavras = [p for p in n.split() if len(p) >= 4]
    if not palavras:
        # Nome curto ("Pip", "Bo"): só vale inteiro e como palavra, senão
        # "Pip" se daria por citado numa cena que falou de uma pipa.
        return bool(re.search(rf"\b{re.escape(n)}\b", texto))

    if n in texto:
        return True
    # As palavras de peso primeiro: "Torre do Mago Sombrio" não se dá por
    # citada só porque a cena tinha um mago.
    grandes = [p for p in palavras if len(p) >= 5]
    return any(re.search(rf"\b{re.escape(p)}", texto)
               for p in (grandes or palavras))


# AQUI EU TENTEI AFROUXAR E DESISTI, e o registro vale mais que a mudança.
#
# A medição trouxe quatro recusas que pareciam injustas —
#     local='Salão da Guilda dos Aventureiros': não aparece na narração
#     local='Floresta Sussurrante': não aparece na narração
# — e eu escrevi uma regra de maioria para salvá-las. Ela não derrubou
# injeção nenhuma: as narrações que MONTEI para o teste já passavam pela
# regra de cima. Ou seja, eu não sabia o que as narrações REAIS tinham; só
# sabia que não tinham o nome.
#
# Afrouxar a trava que impede inventar lugar sem um caso que falhe é trocar
# a fechadura porque a chave sumiu. Quando a próxima medição trouxer a
# narração junto da recusa, dá para decidir com dado em vez de palpite.


MAX_NA_CENA = 6


def _quem_aparece(narracao: str, limite: int = MAX_NA_CENA) -> list[str]:
    """
    Os personagens conhecidos citados nesta narração. É o que faz o
    acontecimento aparecer na ficha de cada um deles ("últimas cenas com…").
    """
    # Para lembrar QUEM esteve na cena, uma palavra só vale se for só deste
    # nome. Numa campanha, "os goblins" citava todo Goblin Batedor já criado
    # — inclusive os mortos de lutas anteriores — e, com o limite de seis, os
    # heróis da cena ficavam de fora. O grupo vem primeiro na lista.
    chars = [c for c in (memory.campaign.get("characters") or {}).values()
             if isinstance(c, dict) and c.get("name")]
    contagem: dict[str, int] = {}
    for c in chars:
        for p in set(_norm(c["name"]).split()):
            contagem[p] = contagem.get(p, 0) + 1
    texto = _norm(narracao)
    chars.sort(key=lambda c: 0 if memory.is_party_member(c) else 1)
    achados = []
    for c in chars:
        nome = c["name"]
        n = _norm(nome)
        unicas = [p for p in n.split() if len(p) >= 4 and contagem.get(p, 0) == 1]
        citado = (bool(re.search(rf"\b{re.escape(n)}\b", texto))
                  or any(re.search(rf"\b{re.escape(p)}", texto) for p in unicas))
        if citado:
            achados.append(nome)
        if len(achados) >= limite:
            break
    return achados


def pessoas_citadas(narracao: str) -> list[str]:
    """Quem a narração cita e não é do grupo: estar na cena ou só ser lembrado
    é pergunta para o Decision (server._verify_agent_response)."""
    chars = {c["name"]: c for c in (memory.campaign.get("characters") or {}).values()
             if isinstance(c, dict) and c.get("name")}
    return [n for n in _quem_aparece(narracao, limite=99) if not memory.is_party_member(chars[n])]


_CAIDOS = {"inconsciente", "estabilizado", "rendido", "dormindo", "capturado", "capturada", "preso", "presa",
           "prisioneiro", "prisioneira", "amarrado", "amarrada"}
_COND_DE_CATIVO = ("agarrad", "contid", "inconscient", "paralisad", "impedid")


def _nas_maos_do_grupo(char: dict) -> bool:
    """Caído, rendido ou preso: quem uma cena sem luta pode executar."""
    ficha = char.get("sheet") if isinstance(char.get("sheet"), dict) else {}
    if (str(char.get("status") or "").lower().split() or [""])[0] in _CAIDOS:
        return True
    if ficha and int(ficha.get("vida_atual", 1) or 0) <= 0:
        return True
    return any(_norm(c.get("nome", "") if isinstance(c, dict) else c).startswith(_COND_DE_CATIVO)
               for c in ficha.get("condicoes") or [])


def _vivos_da_especie(tipo: str) -> list[dict]:
    from rpg.fichas import chave_do_tipo
    from rpg.validator import morto
    return [c for c in (memory.campaign.get("characters") or {}).values()
            if isinstance(c, dict) and c.get("name") and not memory.is_party_member(c)
            and not morto(c.get("status")) and _norm(c.get("status") or "") not in ("fugiu", "exilado")
            and chave_do_tipo(c["name"]) == tipo]


def so_pode_ser(nome: str) -> dict | None:
    """
    Quem é "Goblin Batedor", "Goblin Batedor 1" ou "o goblin batedor" quando só
    há um possível: o único vivo da espécie, ou o único que está nas mãos do
    grupo. None na dúvida.
    """
    from rpg.fichas import chave_do_tipo
    vivos = _vivos_da_especie(chave_do_tipo(nome or ""))
    presos = [c for c in vivos if _nas_maos_do_grupo(c)]
    achados = presos or vivos
    return achados[0] if len(achados) == 1 else None


def citados_sem_nome(narracao: str, mensagem: str = "") -> dict[str, str]:
    """
    {nome da ficha: como a narração o chama}: as criaturas numeradas ou presas
    que a cena cita só pela espécie. O grupo executou o Goblin Batedor 1, a
    narração disse "encerra a vida do batedor", e ninguém perguntou por ele:
    "batedor" é palavra de dois goblins, e só o nome inteiro contava.
    """
    from rpg.fichas import chave_do_tipo
    texto = _norm(f"{narracao}\n{mensagem}")
    ja = set(_quem_aparece(narracao, limite=99))
    especies: dict[str, list[dict]] = {}
    for c in (memory.campaign.get("characters") or {}).values():
        if isinstance(c, dict) and c.get("name") and c["name"] not in ja:
            especies.setdefault(chave_do_tipo(c["name"]), []).append(c)
    saida: dict[str, str] = {}
    for tipo, todos in especies.items():
        palavras = [p for p in _norm(todos[0]["name"]).split() if len(p) >= 4 and not p.isdigit()]
        ditas = [p for p in palavras if re.search(rf"\b{re.escape(p)}(?:e?s)?\b", texto)]
        if not ditas:
            continue
        vivos = _vivos_da_especie(tipo)
        presos = [c for c in vivos if _nas_maos_do_grupo(c)]
        numerados = [c for c in vivos if re.search(r"\s\d+$", c["name"].strip())]
        alvos = presos or (numerados if len(numerados) == 1 else [])
        for c in alvos:
            saida[c["name"]] = (
                f' Na cena, {c["name"]} pode aparecer só como "o {ditas[-1]}" ou outro jeito de dizer '
                f'"{re.sub(r"[ ]*[0-9]+$", "", c["name"])}". '
                + ("É o único dessa espécie que ainda está vivo: os outros já tinham morrido antes, e o corpo "
                   "deles não conta." if len(vivos) == 1 else
                   f"Ele é um dos {len(alvos)} que o grupo tem nas mãos: responda SIM só se a narração mostra a "
                   "morte de todos, ou deixa claro que é a dele." if len(alvos) > 1 else
                   "É o que o grupo tem nas mãos, e é dele que a cena fala."))
    return saida


def registrar_morte(nome: str, como: str = "") -> bool:
    """
    Quem a narração matou passa a "morto". Só gente de fora do grupo: herói
    morre pelas regras (a vida e os testes de morte), e não por uma frase.
    """
    from rpg import tools as tl
    from rpg.validator import morto
    char = (memory.campaign.get("characters") or {}).get(memory.char_key(nome)) or so_pode_ser(nome)
    if not char or memory.is_party_member(char) or morto(char.get("status")):
        return False
    tl.update_character_status(char["name"], "morto", como)
    if char.get("sheet"):
        char["sheet"]["vida_atual"] = 0
    return True


def tirar_ausentes(criados: list[tuple], narracao: str, ausentes: set[str]) -> None:
    """Refaz quem esteve nos acontecimentos deste turno, sem os só citados. A
    lista é refeita, e não só cortada: o limite de nomes podia ter deixado de
    fora alguém que estava lá."""
    nomes = [n for n in _quem_aparece(narracao, limite=99) if n not in ausentes][:MAX_NA_CENA]
    for qual, evento, _ in criados or []:
        if qual == "cena":
            evento["characters_involved"] = ", ".join(nomes)


def _ja_existe(colecao: str, nome: str) -> bool:
    alvo = _norm(nome)
    for chave, item in (memory.campaign.get(colecao) or {}).items():
        if alvo == _norm(chave) or alvo == _norm((item or {}).get("name", "")):
            return True
    return False


def _partes(valor: str) -> tuple[str, str]:
    """
    "Aldric — ferreiro da vila" → ("Aldric", "ferreiro da vila").

    O separador DENTRO de parêntese não separa: "Floresta Sussurrante (dentro
    de: Valenport)" era cortado no ":" e o local da campanha virava "Floresta
    Sussurrante (dentro de".
    """
    fora = re.sub(r"\([^()]*\)", lambda m: "\0" * len(m.group(0)), valor)
    for sep in ("—", "–", " - ", ":"):
        corte = fora.find(sep)
        if corte >= 0:
            return valor[:corte].strip(" -—–:"), valor[corte + len(sep):].strip()
    return valor.strip(), ""


def aplicar(campos: dict[str, list[str]], narracao: str) -> dict:
    """
    Chama as ferramentas que o bloco pediu, com as travas.

    Devolve o que foi feito e o que foi recusado, para o log de medição e
    para os testes — nada aqui levanta exceção: epílogo torto não derruba o
    turno, no máximo não registra.
    """
    from rpg import locais as _locais
    from rpg import tools as tl
    from rpg import tools_dnd as td

    feitos: list[str] = []
    # O que a rodada de correção precisa tirar antes de registrar de novo
    # (ver `processar`): os eventos e os trechos de diário criados aqui.
    criados: list[tuple] = []
    recusados: list[str] = []
    # O que o JOGADOR precisa ver no chat. `feitos` é log de motor
    # ("relacao('Helena'→'Selene',+25)"); aqui vai a frase dele.
    avisos: list[str] = []

    def recusa(campo, valor, porque):
        recusados.append(f"{campo}={valor!r}: {porque}")

    # ---- local atual ------------------------------------------------------
    for valor in campos.get("local", [])[:TETO["local"]]:
        nome = _locais.nome_canonico(_partes(valor)[0])
        if not _tem_evidencia(nome, narracao):
            recusa("local", nome, "não aparece na narração")
            continue
        if _norm(nome) == _norm(memory.campaign.get("current_location", "")):
            continue
        try:
            tl.update_world_state(current_location=nome)
            feitos.append(f"update_world_state(current_location={nome!r})")
        except Exception as e:                                   # nunca derruba o turno
            recusa("local", nome, f"falhou: {e}")

    # ---- tempo ------------------------------------------------------------
    for valor in campos.get("tempo", [])[:TETO["tempo"]]:
        m = _TEMPO_RE.match(valor)
        horas_ate = None if m else _horas_ate(valor)
        if not m and horas_ate is None:
            recusa("tempo", valor, "não dá para ler as horas")
            continue
        minutos = _minutos_da_linha(m) if m else horas_ate * 60
        # "0h — ajuste de laços" é o mestre dizendo que a cena não gastou
        # tempo. Isso não é erro: é a resposta certa para uma conversa de dois
        # minutos. Era recusado e entrava na conta de registro falhado.
        if minutos <= 0:
            continue
        if minutos > 24 * 60:
            recusa("tempo", valor, "mais de 24 horas num turno só")
            continue
        motivo = ((m.group("motivo") or "").strip() if m else valor.strip()) or "o tempo da cena"

        # O relógio do mundo conta HORAS. Os minutos que sobram ficam guardados
        # e viram hora quando se somam: duas cenas de 30m fazem o relógio andar
        # uma vez, em vez de duas cenas jogadas fora.
        relogio = memory.campaign.setdefault("relogio", {})
        guardados = int(relogio.get("minutos", 0) or 0) + minutos
        horas, relogio["minutos"] = divmod(guardados, 60)
        if not horas:
            feitos.append(f"minutos(+{minutos}, acumulado {relogio['minutos']}min)")
            continue
        try:
            td.advance_time(horas, motivo)
            feitos.append(f"advance_time({horas}, {motivo!r})")
        except Exception as e:
            recusa("tempo", valor, f"falhou: {e}")

    # ---- lugar novo -------------------------------------------------------
    for valor in campos.get("lugar", [])[:TETO["lugar"]]:
        dentro = ""
        m = _DENTRO_RE.search(valor)
        if m:
            dentro = m.group(1).strip()
            valor = _DENTRO_RE.sub("", valor)
        nome, desc = _partes(valor)
        nome, pai_no_nome = _locais.separar_nome(nome)
        dentro = dentro or pai_no_nome
        if not _tem_evidencia(nome, narracao):
            recusa("lugar", nome, "não aparece na narração")
            continue
        if _ja_existe("locations", nome):
            continue
        try:
            tl.save_location(nome, desc or "Descrito em cena.", dentro_de=dentro)
            feitos.append(f"save_location({nome!r})")
            avisos.append(f"{nome} entrou no mapa.")
        except Exception as e:
            recusa("lugar", nome, f"falhou: {e}")

    # ---- gente nova -------------------------------------------------------
    # "construtos de pergaminho; bestas de papel — guardam o salão" são dois: a
    # linha inteira virava um personagem só, com esse nome.
    from rpg import fichas as _fichas
    # Com vírgula também: "Goblin 1, Goblin 2" virou um terceiro goblin na luta.
    gente = [(n, desc) for nomes, desc in map(_partes, campos.get("gente", [])[:TETO["gente"]])
             for n in _fichas.separar_gente(nomes)]
    tipos = {_fichas.chave_do_tipo(c.get("name", "")) for c in (memory.campaign.get("characters") or {}).values()}
    for nome, desc in gente:
        if _fichas.chave_do_tipo(nome) in tipos and not _ja_existe("characters", nome):
            continue          # o "Goblin 2" da luta já é o "goblin" da cena
        if not _tem_evidencia(nome, narracao):
            recusa("gente", nome, "não aparece na narração")
            continue
        if _ja_existe("characters", nome):
            continue
        try:
            tl.save_character(nome, desc or "Apareceu em cena.",
                              local=memory.campaign.get("current_location", ""))
            feitos.append(f"save_character({nome!r})")
            avisos.append(f"{nome} ganhou ficha.")
        except Exception as e:
            recusa("gente", nome, f"falhou: {e}")

    # ---- quem morreu na cena ----------------------------------------------
    for nomes, como in map(_partes, campos.get("morreu", [])[:TETO["morreu"]]):
        for nome in filter(None, (n.strip() for n in re.split(r"[;,]", nomes))):
            if not _tem_evidencia(nome, narracao):
                recusa("morreu", nome, "não aparece na narração")
            elif registrar_morte(nome, como):
                feitos.append(f"update_character_status({nome!r}, 'morto')")
                avisos.append(f"{nome} morreu.")

    # ---- relação entre duas pessoas ---------------------------------------
    # Sem ferramenta nova para o mestre, de propósito: a mesa dele já tem 117
    # e a lição medida é que ferramenta a mais é ferramenta esquecida. Aqui a
    # relação é uma linha de texto, como o resto do fechamento.
    from rpg import entre as _entre

    # Uma relação é DAS DUAS pessoas: o que muda entre elas muda para as duas.
    # Antes, "Selene → Helena +25" deixava a ficha de Helena vazia, e o jogador
    # que fez as duas se elogiarem via a relação só de um lado — parecia bug,
    # e era. Cada linha passa a mexer nos dois sentidos.
    #
    # O lado avesso continua possível, e é o que explica o caso que deu origem
    # a tudo isto ("Helena odiou a sugestão de Selene", sem Selene notar):
    # basta o mestre escrever a OUTRA direção na mesma lista, com o número
    # dela. Uma direção escrita à mão nunca é sobrescrita pelo espelho.
    romance = (memory.campaign.get("campaign_type") or "") == "romance"
    protagonista = _norm(memory.campaign.get("protagonist", "") or "")

    def _na_cena(nome: str) -> bool:
        # O protagonista está SEMPRE na cena, e o mestre escreve "você" no
        # lugar do nome dele metade do tempo. Cobrar o nome dele na narração
        # recusaria a relação mais importante do jogo.
        return (protagonista and _norm(nome) == protagonista) or _tem_evidencia(nome, narracao)

    linhas = []
    for valor in campos.get("relacao", [])[:TETO["relacao"]]:
        m = _RELACAO_RE.match(valor)
        if not m:
            recusa("relacao", valor, "use 'Fulano → Beltrano ±N — motivo'")
            continue
        a, b = _partes(m.group("a"))[0], _partes(m.group("b"))[0]
        delta = int(m.group("delta").replace(" ", ""))
        if not (_na_cena(a) and _na_cena(b)):
            recusa("relacao", f"{a} → {b}", "os dois nomes precisam aparecer na narração")
            continue
        if abs(delta) > PASSO_MAXIMO:
            recusa("relacao", f"{a} → {b}", f"passo maior que {PASSO_MAXIMO} num turno só")
            continue
        faltam = _mudou_ha_pouco(a, b)
        if faltam:
            recusa("relacao", f"{a} → {b}",
                   f"esta relação mudou há menos de {TURNOS_ENTRE_MUDANCAS} "
                   f"turnos; ela volta a aceitar em {faltam}. Se você está "
                   f"resumindo o que já aconteceu, não registre de novo")
            continue
        linhas.append((a, b, delta, (m.group("motivo") or "").strip(" —–:-")))

    escritas = {(_norm(a), _norm(b)) for a, b, _, _ in linhas}

    for a, b, delta, motivo in linhas:
        # No ROMANCE, a relação com o protagonista tem casa própria: afeto e
        # confiança (rpg/relacoes.py), que é o que a tela de Relações mostra.
        # Escrever isso em entre.py criaria dois números para a mesma coisa,
        # em dois lugares, nenhum sabendo do outro. O fechamento entrega na
        # casa certa; o mestre não precisa escolher.
        if romance and protagonista and protagonista in (_norm(a), _norm(b)):
            outro = b if _norm(a) == protagonista else a
            if not delta:
                continue
            try:
                from rpg import relacoes as _relacoes
                resposta = _relacoes.ajustar(outro, afeto=delta, motivo=motivo)
            except Exception as e:
                recusa("relacao", f"{a} → {b}", f"falhou: {e}")
                continue
            if "não encontrado" in resposta or resposta.startswith(("Informe", "Nada")):
                recusa("relacao", outro, resposta)
            else:
                feitos.append(f"ajustar_relacao({outro!r},afeto={delta:+d})")
                avisos.append(resposta)
                _marcar_mudanca(a, b)
                _marcar_mudanca(b, a)
            continue

        # O espelho só entra quando o mestre NÃO escreveu a volta.
        espelhar = (_norm(b), _norm(a)) not in escritas
        try:
            antes = _entre.valor_entre(a, b)
            resposta = _entre.ajustar(a, b, delta, motivo)
            if str(resposta).startswith("Erro:"):
                recusa("relacao", f"{a} → {b}", resposta[6:].strip())
                continue
            feitos.append(f"relacao({a!r}→{b!r},{delta:+d})")
            _marcar_mudanca(a, b)

            if espelhar:
                volta = _entre.ajustar(b, a, delta, motivo)
                if not str(volta).startswith("Erro:"):
                    feitos.append(f"relacao({b!r}→{a!r},{delta:+d})")
                    _marcar_mudanca(b, a)

            # A relação é a única coisa do fechamento que o jogador PROVOCA de
            # propósito ("fiz as duas se elogiarem"). Ela mudava em silêncio, e
            # a mudança de atitude sempre avisou — parecia que nada aconteceu.
            depois = _entre.valor_entre(a, b)
            entre_os_dois = f"{a} e {b}" if espelhar else f"{a} → {b}"
            avisos.append(f"{entre_os_dois}: {antes:+d} → {depois:+d} "
                          f"({_entre.faixa(depois)})" + (f" — {motivo}" if motivo else ""))
        except Exception as e:
            recusa("relacao", f"{a} → {b}", f"falhou: {e}")

    # ---- a cena que virou acontecimento -----------------------------------
    # Medido na campanha de 91 turnos: 3 eventos e 4 entradas de diário. A
    # linha do tempo é o que a ficha do personagem, a do local e o bloco de
    # cena leem para lembrar o que já houve — vazia, o mestre repete encontros
    # e esquece consequências.
    for valor in campos.get("cena", [])[:TETO["cena"]]:
        resumo, consequencia = _partes(valor)
        if len(resumo) < 12:
            recusa("cena", valor, "resumo curto demais para virar acontecimento")
            continue
        try:
            quantos = len(memory.campaign.get("events") or [])
            tl.save_event(resumo,
                          characters_involved=", ".join(_quem_aparece(narracao)),
                          location=memory.campaign.get("current_location", ""),
                          consequence=consequencia)
            criados += [("cena", e, "") for e in memory.campaign["events"][quantos:]]
            feitos.append(f"save_event({resumo[:40]!r})")
            avisos.append(f"Na linha do tempo: {resumo}")
        except Exception as e:
            recusa("cena", resumo, f"falhou: {e}")

    # ---- a página do diário -----------------------------------------------
    # Medido: 4 entradas em 91 turnos. O diário é o que o jogador abre para
    # lembrar a própria história, e ele nascia vazio porque add_diary_entry
    # era mais uma ferramenta para lembrar no meio da cena.
    for valor in campos.get("diario", [])[:TETO["diario"]]:
        titulo, conteudo = _partes(valor)
        if not conteudo:
            titulo, conteudo = (titulo[:60], titulo) if len(titulo) >= 25 else (titulo, "")
        if len(conteudo) < 25:
            recusa("diario", valor, "página curta demais: escreva 'Título — o que aconteceu'")
            continue
        try:
            # Uma página por cena (tools.registrar_pagina): logo depois da
            # página aberta, o texto a continua; o que já está lá não entra.
            como, pagina = tl.registrar_pagina(titulo or conteudo[:50], conteudo)
            if como == "repetida":
                recusa("diario", titulo, "o diário já tem esta página")
                continue
            criados.append(("diario", pagina, conteudo))
            feitos.append(f"add_diary_entry({(titulo or conteudo)[:40]!r}, {como})")
            if como == "nova":
                avisos.append(f"Nova página no diário: {titulo or conteudo[:50]}")
        except Exception as e:
            recusa("diario", titulo, f"falhou: {e}")

    # ---- virada de capítulo -----------------------------------------------
    # O capítulo ficou em 1 durante 91 turnos. Só o passo seguinte é aceito:
    # capítulo é numeração de história, não campo livre.
    for valor in campos.get("capitulo", [])[:TETO["capitulo"]]:
        m = re.search(r"\d{1,3}", valor)
        if not m:
            recusa("capitulo", valor, "escreva só o número do capítulo novo")
            continue
        novo = int(m.group(0))
        atual = int(memory.campaign.get("chapter", 1) or 1)
        if novo == atual:
            continue
        if novo != atual + 1:
            recusa("capitulo", valor, f"o capítulo vai de {atual} para {atual + 1}, um de cada vez")
            continue
        try:
            tl.update_world_state(chapter=novo)
            feitos.append(f"update_world_state(chapter={novo})")
            avisos.append(f"Começou o capítulo {novo}.")
        except Exception as e:
            recusa("capitulo", valor, f"falhou: {e}")

    # ---- fato do mundo ----------------------------------------------------
    # ---- o que o grupo DESCOBRIU sobre alguém ------------------------------
    # Medido: 5 das 15 recusas de um mês eram `fato:` escrito em prosa, e três
    # delas eram fatos sobre uma PESSOA ("Nyx possui cicatrizes de queimadura
    # química", "Nyx quer interceptar o contrabando"). O mestre tinha razão em
    # querer guardá-las e não tinha onde: `fato:` só aceita bandeira, e
    # add_character_knowledge era uma das ferramentas que ele precisava
    # lembrar sozinho — e esquecia.
    for valor in campos.get("sabe", [])[:TETO["sabe"]]:
        nome, fato = _partes(valor)
        if not fato:
            recusa("sabe", valor, "escreva 'Nome — o que o grupo descobriu'")
            continue
        if not _tem_evidencia(nome, narracao):
            recusa("sabe", nome, "não aparece na narração")
            continue
        try:
            resposta = tl.add_character_knowledge(nome, fato)
            if str(resposta).lower().startswith(("erro", "personagem")):
                recusa("sabe", nome, str(resposta))
                continue
            feitos.append(f"add_character_knowledge({nome!r})")
            avisos.append(f"O grupo agora sabe: {nome} — {fato}")
        except Exception as e:
            recusa("sabe", nome, f"falhou: {e}")

    for valor in campos.get("fato", [])[:TETO["fato"]]:
        m = _FATO_RE.match(valor)
        if not m:
            # A recusa diz PARA ONDE ir. Medido: o mestre repetiu a mesma
            # prosa em cinco turnos, porque nada nunca lhe disse que o campo
            # não era esse — e porque a recusa não voltava para ele.
            recusa("fato", valor,
                   "este campo é só bandeira (chave=valor). Fato sobre uma "
                   "PESSOA vai em 'sabe:'; acontecimento vai em 'cena:'")
            continue
        chave = "_".join(_norm(m.group(1)).split())
        try:
            tl.set_flag(chave, m.group(2).strip())
            feitos.append(f"set_flag({chave!r})")
        except Exception as e:
            recusa("fato", valor, f"falhou: {e}")

    if feitos:
        memory.save_campaign()
    return {"feitos": feitos, "recusados": recusados, "avisos": avisos,
            "criados": criados}


# ---------------------------------------------------------------------------
# O mesmo turno, registrado uma vez só
# ---------------------------------------------------------------------------
# Quando o verificador reprova a resposta, o mestre a reescreve inteira, com o
# bloco junto, e o bloco era aplicado outra vez: o relógio andava em dobro e a
# mesma cena virava dois acontecimentos com palavras diferentes ("Três goblins
# batedores emergem..." ao lado de "O grupo é cercado por três goblins..."). O
# mesmo acontecia quando ele chamava advance_time no meio da cena E escrevia
# `tempo:` no fim, como a instrução permite; e na cena que narra o descanso da
# tela, que já tinha feito o relógio andar (dia 2, 6h virou 14h).

# A linha do bloco que a ferramenta já registrou neste turno.
_JA_REGISTRA = {
    "tempo":  {"advance_time", "short_rest", "long_rest"},
    "cena":   {"save_event"},
    "diario": {"add_diary_entry"},
}


def _desfazer(criados: list[tuple], campo: str) -> None:
    """Tira da campanha o que a resposta REPROVADA tinha registrado em `campo`."""
    for qual, item, texto in criados or []:
        if qual != campo:
            continue
        if campo == "cena":
            from rpg.tools import remover_evento
            remover_evento(item)
        elif isinstance(item, dict):
            resto = re.sub(r" {2,}", " ", (item.get("content") or "").replace(texto.strip(), "", 1)).strip()
            if resto:
                item["content"] = resto
            else:
                memory.campaign["diary"] = [e for e in memory.campaign.get("diary") or []
                                            if e is not item]


def processar(texto: str, ja_chamadas=(), anterior: dict | None = None,
              relogio_antes: int | None = None) -> tuple[str, dict]:
    """
    O caminho inteiro: tira o bloco do texto, aplica o que ele pediu e devolve
    (narração limpa, relatório). Usado pelo servidor a cada turno.

    ja_chamadas: ferramentas que o mestre chamou DE VERDADE neste turno; o que
                 elas registraram não entra de novo pelo bloco.
    anterior:    o relatório da resposta reprovada, quando esta é a correção
                 dela. O tempo e a relação já contados não contam outra vez; a
                 cena e o diário da resposta nova SUBSTITUEM os da velha.
    relogio_antes: o relógio no começo do turno, em horas absolutas. Com ele, a
                 hora que a narração mostra acerta o relógio no fim; None não
                 confere.
    """
    limpo, campos = extrair(texto)
    relatorio = {"tinha_bloco": bool(campos) or ABRE.strip("[]") in (texto or "").lower(),
                 "campos": campos, "feitos": [], "recusados": [], "avisos": [], "criados": []}
    for campo, ferramentas in _JA_REGISTRA.items():
        if ferramentas.intersection(ja_chamadas):
            campos.pop(campo, None)
    mantidos = []
    if anterior:
        feito = " ".join(anterior.get("feitos") or [])
        if "minutos(" in feito or "advance_time(" in feito:
            campos.pop("tempo", None)
        if "relacao(" in feito:
            campos.pop("relacao", None)
        antigos = list(anterior.get("criados") or [])
        trocados = set()
        for campo, aviso in (("cena", "Na linha do tempo: "), ("diario", "Nova página no diário: ")):
            # A ferramenta chamada na própria correção também substitui.
            if campos.get(campo) or _JA_REGISTRA[campo].intersection(ja_chamadas):
                _desfazer(antigos, campo)
                trocados.add(campo)
                mantidos.append(aviso)
        # O que a primeira resposta registrou e continua valendo ainda precisa
        # aparecer para o jogador: só o relatório desta é mostrado.
        avisos_velhos = [a for a in anterior.get("avisos") or [] if not a.startswith(tuple(mantidos) or ("\0",))]
        criados_velhos = [c for c in antigos if c[0] not in trocados]
        relatorio["tinha_bloco"] = relatorio["tinha_bloco"] or bool(anterior.get("tinha_bloco"))
    if campos:
        relatorio.update(aplicar(campos, limpo))
    try:
        acerto = _acertar_o_relogio(limpo, relogio_antes)
        if acerto:
            relatorio["feitos"] = list(relatorio["feitos"]) + [acerto]
    except Exception as e:                                       # nunca derruba o turno
        relatorio["recusados"] = list(relatorio["recusados"]) + [f"hora narrada: falhou: {e}"]
    if anterior:
        relatorio["avisos"] = avisos_velhos + [a for a in relatorio["avisos"] if a not in avisos_velhos]
        relatorio["criados"] = criados_velhos + relatorio["criados"]
    return limpo, relatorio
