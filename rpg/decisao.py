"""
decisao.py
O Gemini Decision como juiz de "a narração pôs uma condição em alguém?", de
"quem já morreu age como vivo?", de "o turno cumpriu um objetivo ou terminou
uma missão?" e de "o grupo foi para outro lugar?" (ver Missões, mais abaixo;
essas duas não têm padrão de texto para onde voltar).

POR QUE EXISTE
──────────────
O verificador de condições narradas (server._check_condicoes_narradas)
procura padrões de texto, frase por frase: "ficou paralisada", "adormece".
Num teste de 43 textos com a resposta marcada à mão (17/12/2026) ele acertou
23. Não pegou nenhuma das 14 paráfrases ("ela já não enxerga nada", "o troll
agarra Alden", "vira estátua") e cobrou em 6 de 11 armadilhas: "Alden não foi
enfeitiçado", "Kaelen sonha que foi petrificado", "adormecem no quarto da
estalagem".

O gemini-decision-2 não escreve texto: devolve a probabilidade de "sim" para
cada pergunta, todas no mesmo pedido. No mesmo teste acertou os 43, sem
nenhuma cobrança falsa, em meio segundo por pedido. A cota dele é separada da
do narrador (10 mil pedidos por dia no plano grátis), e um pedido por turno
não chega perto dela.

POR HTTP
────────
A biblioteca google-genai ainda não tem o Decision (nem a 2.33, a mais nova
em 17/12/2026), e subir de versão puxaria o ADK que roda o narrador. A
chamada é um POST simples, como o da lista de modelos.

QUANDO NÃO RESPONDE
───────────────────
Qualquer falha (sem chave, erro do Google, demora maior que o prazo) devolve
None, e o verificador usa os padrões de texto de antes. O pior caso é ficar
como era (nas missões, sem cobrança, que também é como era).
DECISION_DESLIGADO=1 desliga de vez (os testes fazem isso).
"""

from __future__ import annotations

import json
import os
import time
import unicodedata
import urllib.error
import urllib.request
from typing import Optional

MODELO = "gemini-decision-2"
URL = "https://generativelanguage.googleapis.com/v1beta/decisions"
PRAZO = 2.5          # segundos; no teste a mediana foi 0,54 e o máximo 1,2
CORTE = 0.5          # no teste, 0,7 já perdia "cai num sono" e "o mago some"

# A definição vai na pergunta: é o que separa "paralisado" de "ficou em
# silêncio". As 14 condições que o verificador vigia.
CONDICOES = {
    # Paralisado é o corpo travado POR DENTRO. Com a definição antiga ("não
    # consegue se mover nem agir"), o Decision marcava Paralisado junto com
    # Contido em quem estava preso por correntes ou raízes (0,86 e 0,92 no
    # teste de 17/12/2026), como o Agarrado antes.
    "Paralisado":   "paralisado: o próprio corpo travado por dentro, por magia ou veneno, sem conseguir mexer "
                    "nenhum músculo (quem está preso por correntes, cordas, raízes, teias ou seguro por "
                    "alguém não está paralisado)",
    "Envenenado":   "envenenado: o veneno está agindo no corpo dele",
    "Atordoado":    "atordoado: zonzo, sem conseguir reagir por um golpe ou magia",
    "Amedrontado":  "amedrontado: tomado de medo de algo ou alguém, a ponto de não conseguir se aproximar",
    "Petrificado":  "petrificado: transformado em pedra",
    "Incapacitado": "incapacitado: impedido de agir por algum efeito",
    # Agarrado é ser seguro por uma CRIATURA. Com a definição antiga ("seguro
    # por alguém ou algo"), o Decision marcava Agarrado junto com Contido em
    # quem estava acorrentado ou preso por raízes (narração 199 da Teste
    # Inicio, 17/12/2026): um pedido de correção a mais, sem razão.
    "Agarrado":     "agarrado: seguro por uma criatura, com as mãos, braços, garras, mandíbulas ou tentáculos "
                    "dela, sem conseguir se soltar (correntes, cordas, raízes, teias ou magia que prendem "
                    "não são agarrar)",
    "Contido":      "contido: preso ou imobilizado por correntes, algemas, cordas, raízes, teias ou magia",
    "Enfeitiçado":  "enfeitiçado: a mente dominada por magia, vendo o feiticeiro como amigo",
    "Cego":         "cego: perdeu a visão",
    "Surdo":        "surdo: perdeu a audição",
    "Exausto":      "exausto: esgotado a ponto de o corpo falhar, por privação, marcha forçada ou magia",
    "Invisível":    "invisível: não pode ser visto, por magia",
    "Inconsciente": "inconsciente: desmaiado, desacordado ou num sono mágico de que não acorda sozinho",
}

INSTRUCAO = (
    "O texto é a narração de um turno de RPG. A narração diz que algum personagem PASSOU A FICAR "
    "{definicao} agora, nesta cena? Responda NÃO se a condição só é mencionada, negada, ameaçada, "
    "hipotética, sonhada, de uma lenda ou do passado, se já existia antes da cena, se é sono comum de "
    "quem vai dormir, ou se a palavra está em outro sentido (encantado com uma joia, ficar em silêncio)."
)

# A segunda pergunta: QUEM. A primeira responde pelo texto todo, e o
# verificador aceitava se qualquer personagem citado tivesse a condição na
# ficha: com Lyra paralisada e Alden só olhando, um apply_condition no Alden
# passava. Só vai quando a primeira achou alguma condição (4 de 129 turnos
# reais), uma pergunta por condição e personagem citado.
INSTRUCAO_QUEM = (
    "O texto é a narração de um turno de RPG. A narração diz que {nome} PASSOU A FICAR {definicao} "
    "agora, nesta cena? Responda NÃO se foi outro personagem que ficou assim, se {nome} só viu, causou "
    "ou escapou do efeito, ou se a condição só é mencionada, negada, ameaçada, hipotética, sonhada ou "
    "do passado."
)
MAX_CITADOS = 8      # 14 condições nunca vêm juntas; 8 nomes x 2 condições já é muito

# Incapacitado vem embutido em Paralisado, Petrificado, Inconsciente e
# Atordoado: no teste o Decision o marcava junto com a condição de verdade
# quase sempre. Só conta quando vem sozinho.
_GENERICAS = {"Incapacitado"}

# Condições de carona. Quando alguém fica paralisado de verdade, o Decision
# marca junto Atordoado e Contido ("Lyra ficou paralisada no meio do passo":
# Paralisado 0,93, Atordoado e Contido 0,77; teste de 17/12/2026). Mesmo que
# o Mestre aplique a condição certa, o verificador cobraria as de carona,
# que ninguém aplicou. A condição forte já inclui as mais fracas, que saem:
_INCLUI = {
    "Petrificado":  {"Paralisado", "Contido", "Atordoado", "Incapacitado"},
    "Paralisado":   {"Contido", "Atordoado", "Incapacitado"},
    # O Sono da Lyra veio com Paralisado 0,6 e Atordoado 0,3 junto.
    "Inconsciente": {"Paralisado", "Contido", "Atordoado", "Incapacitado"},
    "Atordoado":    {"Incapacitado"},
}
# Amedrontado fica de fora: medo não vem embutido em paralisia. Se ele
# aparecer de carona com frequência, o conserto é afinar a definição dele.


def _id(nome: str) -> str:
    """O ID da pergunta só aceita [A-Za-z0-9_-]: "Enfeitiçado" vira "Enfeiticado"."""
    return unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()


_DE_VOLTA = {_id(n): n for n in CONDICOES}


def ligado() -> bool:
    return os.environ.get("DECISION_DESLIGADO", "") not in ("1", "true", "sim")


def _perguntar(texto: str, chave: str, instrucoes: dict[str, str],
               prazo: float) -> Optional[dict[str, float]]:
    """Um pedido ao Decision: {id: probabilidade de sim}, ou None se falhou."""
    if not (texto and texto.strip() and chave and instrucoes and ligado()):
        return None
    perguntas = {k: {"type": "noul", "instructions": v} for k, v in instrucoes.items()}
    corpo = json.dumps({"model": MODELO, "input": texto, "questions": perguntas}).encode()
    pedido = urllib.request.Request(URL, data=corpo, method="POST", headers={
        "x-goog-api-key": chave, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(pedido, timeout=prazo) as r:
            resposta = json.loads(r.read())
        return {k: float(v["noul"]) for k, v in resposta["answers"].items()}
    except Exception:
        return None


def probabilidades(texto: str, chave: str, prazo: float = PRAZO) -> Optional[dict[str, float]]:
    """
    {condição: probabilidade de a narração tê-la posto em alguém agora}, ou
    None quando o Decision não respondeu (e aí vale o verificador de antes).
    """
    probs = _perguntar(texto, chave, {_id(nome): INSTRUCAO.format(definicao=d)
                                      for nome, d in CONDICOES.items()}, prazo)
    if probs is None:
        return None
    return {_DE_VOLTA[k]: p for k, p in probs.items() if k in _DE_VOLTA}


def quem(texto: str, chave: str, condicoes: list[str], nomes: list[str],
         prazo: float = PRAZO, corte: float = CORTE) -> Optional[dict[str, list[str]]]:
    """
    {condição: personagens que a narração pôs nela}, entre os citados. Lista
    vazia: nenhum dos citados (o alvo pode ser "o goblin", sem o nome da
    ficha). None: o Decision não respondeu, e o verificador volta a aceitar
    qualquer citado.
    """
    condicoes = [c for c in condicoes if c in CONDICOES]
    if not condicoes:
        return {}
    nomes = list(dict.fromkeys(nomes))[:MAX_CITADOS]
    if not nomes:
        return {c: [] for c in condicoes}
    instrucoes = {f"{_id(c)}__{i}": INSTRUCAO_QUEM.format(nome=n, definicao=CONDICOES[c])
                  for c in condicoes for i, n in enumerate(nomes)}
    probs = _perguntar(texto, chave, instrucoes, prazo)
    if probs is None:
        return None
    return {c: [n for i, n in enumerate(nomes) if probs.get(f"{_id(c)}__{i}", 0.0) >= corte]
            for c in condicoes}


def narradas(probs: dict[str, float], corte: float = CORTE) -> list[str]:
    """
    As condições que a narração pôs em alguém, da mais provável à menos.
    As de carona saem quando a condição que as inclui passou do corte
    (_INCLUI), e Incapacitado só entra se nenhuma outra passou.
    """
    acima = sorted((n for n, p in probs.items() if p >= corte), key=lambda n: -probs[n])
    incluidas = set().union(*(_INCLUI.get(n, set()) for n in acima))
    acima = [n for n in acima if n not in incluidas]
    especificas = [n for n in acima if n not in _GENERICAS]
    return especificas or acima


# ── Missões ──────────────────────────────────────────────────────────────
#
# O Mestre esquece de marcar objetivos e de encerrar missões, ou só faz isso
# turnos depois. Na Teste Inicio (17/12/2026, com a medição de ferramentas
# casada aos turnos): o portão leste, a Encruzilhada e o Corredor dos
# Sussurros ficaram sem update_quest_objective, e o Comboio só foi encerrado
# três turnos depois da aliança, quando o jogador pediu "atualize a minha
# missão". O Decision pegou os três objetivos no turno certo.
#
# O turno vai com a MENSAGEM DO JOGADOR junto: na primeira rodada só ia a
# narração, e o que o jogador decide ("devemos nos preocupar com o comboio")
# não aparecia. Com ela, o aceite do comboio foi de 0,09 para 0,89, e
# "eliminar a fonte da corrupção", no turno certo, de 0,13 para 0,78.

TURNO = "O texto é um turno de RPG: a mensagem do jogador e a narração do Mestre que responde a ela."
INSTRUCAO_OBJETIVO = (
    TURNO + " O turno mostra que o objetivo \"{objetivo}\", da missão \"{titulo}\", foi CUMPRIDO "
    "agora, neste turno? Responda NÃO se só falam dele, se ele ainda está em andamento, ou se foi "
    "cumprido antes deste turno."
)
INSTRUCAO_FIM = (
    TURNO + " O turno mostra que a missão \"{titulo}\" ({descricao}) TERMINOU agora, neste turno: o "
    "grupo cumpriu o que ela pedia, fracassou de vez ou desistiu dela? Responda NÃO se a missão só "
    "avançou (uma pista, um passo, uma luta no caminho), se ainda falta o principal, se só falam dela, "
    "se o grupo foi derrotado ou capturado mas a missão continua possível, ou se ela terminou antes "
    "deste turno."
)
# A derrota da Teste Inicio (o grupo capturado a caminho da base) deu 0,50 em
# "a missão terminou", em cima do corte; com a cláusula da captura, 0,15. Os
# três fins verdadeiros ficaram em 0,98, 0,96 e 0,78.

# Missão NOVA que o Mestre não registrou com add_quest. Ela ainda não existe,
# então a pergunta é genérica e leva a lista das que o grupo já tem. Medido
# nos 154 turnos reais (17/12/2026), com a mensagem do jogador: pegou as 4
# (o herbologista 0,98, a mina 0,98, o comboio 0,95, a aliança com a Nyx
# 0,70, que o Mestre só registrou três turnos depois) e não passou do corte
# em nenhum dos outros 146. O maior foi a Selene entrando no grupo (0,35, e
# 0,56 numa segunda rodada): a ressalva do companheiro é por ela. "Só alguém
# entrando para o grupo" derrubou a Selene (0,03), mas puxou a Nyx para 0,55,
# porque ela também entra para o grupo; com "sem trazer um objetivo novo", a
# Selene ficou em 0,04 e a Nyx em 0,67. Definir missão pelo objetivo
# (resgatar, investigar...) deixou a Nyx em 0,46.
INSTRUCAO_NOVA = (
    TURNO + " Neste turno, o grupo ASSUME uma missão NOVA: aceita um trabalho, contrato, pedido ou "
    "aliança de alguém, ou decide por conta própria perseguir um objetivo que vai levar mais de uma "
    "cena? Missões que o grupo já tem: {lista}. Responda NÃO se é uma dessas ou um passo dela, se a "
    "tarefa só é oferecida, mencionada ou discutida, se o grupo recusa ou adia, se o grupo já tinha "
    "assumido antes deste turno, se é só uma ação da cena (comprar, descansar, conversar, lutar, ir a "
    "um lugar), ou se é só alguém entrando para o grupo como companheiro, sem trazer um objetivo novo "
    "para o grupo cumprir."
)
# Teste de habilidade resolvido sem dado: a narração decide se deu certo uma
# ação incerta que pediria d20. Os padrões de texto só pegam quando o Mestre
# escreve "teste de Força" ou "CD 15"; nas 129 narrações reais dispararam 3
# vezes, 1 certa. Medido nos 154 turnos reais (17/12/2026), com a mensagem do
# jogador: pegou os 13 marcados à mão (os jogos do festival, em que o jogador
# pediu "role um teste" e o Mestre narrou sem dado; procurar rastro;
# pechinchar; investigar, conter e forçar na mina; o menor foi 0,67) e não
# passou do corte em nenhum outro. A formulação da primeira medição marcava
# conversa entre companheiros (0,54) e convencer uma aliada (0,72); as
# exclusões abaixo são por elas. Dos ambíguos, cobraria convencer a Selene a
# entrar no grupo (0,94), os guardas que deixam entrar viajantes (0,93) e
# seguir um rastro que vira emboscada (0,84).
INSTRUCAO_TESTE = (
    TURNO + " Neste turno, a narração do Mestre DECIDE se deu certo ou errado uma ação de resultado "
    "incerto de um personagem, que nas regras de D&D pediria um teste com d20: escalar, saltar, "
    "forçar ou arrombar, esconder-se, procurar ou investigar algo escondido, seguir um rastro difícil, "
    "competir num jogo de força, pontaria ou sorte, conter ou desarmar algo perigoso, resistir a "
    "veneno ou magia, ou convencer, enganar, intimidar ou pechinchar com alguém que tem motivo para "
    "recusar? Responda NÃO se: a ação é rotineira e não podia falhar; é um pedido a quem não tem "
    "motivo para recusar (um quarto, um serviço, uma informação comum); é conversa, discussão ou "
    "acordo entre companheiros do grupo; é um ataque ou magia em combate; o resultado ainda não foi "
    "decidido (o Mestre pede o dado, oferece rolar ou pergunta o que o jogador faz); ou foi o próprio "
    "jogador quem narrou o resultado na mensagem dele."
)
# Troca de lugar que a campanha não registrou: a narração leva o grupo para
# outro lugar e o current_location fica o de antes (o botão da loja continua
# na tela, o retrato da cena fala do lugar velho). O jogador chegou a pedir
# "troque o local para Salão da Guilda" e "veja que o grupo está no local
# errado". Medido nos 154 turnos reais (18/12/2026), com a mensagem do
# jogador: pegou as 33 trocas marcadas à mão (entre elas sair da loja para a
# rua, a viagem a cavalo até a mina e o Corredor dos Sussurros, dentro da
# floresta; a menor foi 0,59) e só passou do corte em dois turnos marcados
# "não" que, relidos, eram troca de verdade (a noite na casa de Selene e a
# entrada nos túneis da mina). Planejar ir, a cozinha dentro da casa, a
# barraca ao lado, só a Selene sair e o relato da viagem já feita ficaram
# abaixo. Foi a mais estrita de três formulações: a que contava "sair para a
# rua sem destino" à parte marcava a barraca de comida na mesma praça (0,83).
INSTRUCAO_LUGAR = (
    TURNO + " Neste turno, a narração do Mestre mostra o grupo CHEGANDO a um lugar diferente "
    "daquele onde estava (outro estabelecimento, outra construção, outra cidade, outra região), ou "
    "já a caminho de outro lugar numa viagem que começou? Responda NÃO se: o grupo só planeja, "
    "propõe ou decide ir, mas ainda não saiu; muda de cômodo, de mesa, de barraca ou de canto "
    "dentro do mesmo lugar; só um membro sai e o resto do grupo fica; o outro lugar aparece numa "
    "lembrança, sonho, visão, ou no relato de uma viagem feita antes deste turno."
)
MAX_MISSOES = 5
MAX_OBJETIVOS = 8
MAX_JOGADOR = 1500   # mensagens internas ([COMBATE RESOLVIDO...]) trazem o log inteiro


def entrada_do_turno(jogador: str, narracao: str) -> str:
    return (f"MENSAGEM DO JOGADOR:\n{(jogador or '').strip()[:MAX_JOGADOR] or '(nenhuma)'}\n\n"
            f"NARRAÇÃO DO MESTRE:\n{(narracao or '').strip()}")


def missoes(jogador: str, narracao: str, chave: str, ativas: list[dict],
            prazo: float = PRAZO, corte: float = CORTE, nova: bool = True,
            teste: bool = False, lugar: bool = False) -> Optional[dict]:
    """
    As perguntas que leem o turno inteiro (mensagem do jogador e narração),
    num pedido só. O que o turno fez com as missões: as ativas terminaram ou
    tiveram objetivo cumprido? Com `nova`, o grupo assumiu uma missão que não
    está entre elas? Com `teste`, a narração decidiu sem dado uma ação
    incerta? E, com `lugar`, o grupo foi para outro lugar?

    `ativas`: [{"titulo", "descricao", "abertos": [objetivos ainda abertos]}],
    lidas da campanha DEPOIS das ferramentas do turno (o que o Mestre já
    marcou, encerrou ou registrou nem entra como pendente).

    Devolve {"terminadas": [títulos], "cumpridos": {título: [objetivos]},
    "nova": bool, "teste": bool, "lugar": bool}, ou None quando o Decision
    não respondeu (e não há cobrança de missão nem de lugar; no teste, vale
    o padrão de texto).
    """
    vazio = {"terminadas": [], "cumpridos": {}, "nova": False, "teste": False, "lugar": False}
    ativas = [m for m in ativas if m.get("titulo")][:MAX_MISSOES]
    if not ((ativas or nova or teste or lugar) and (narracao or "").strip()):
        return vazio
    instrucoes = {}
    if lugar:
        instrucoes["lugar"] = INSTRUCAO_LUGAR
    if teste:
        instrucoes["teste"] = INSTRUCAO_TESTE
    if nova:
        lista = "; ".join(f'"{m["titulo"]}"' for m in ativas) or "nenhuma"
        instrucoes["nova"] = INSTRUCAO_NOVA.format(lista=lista)
    for i, m in enumerate(ativas):
        instrucoes[f"fim_{i}"] = INSTRUCAO_FIM.format(titulo=m["titulo"], descricao=m.get("descricao") or "")
        for k, o in enumerate((m.get("abertos") or [])[:MAX_OBJETIVOS]):
            instrucoes[f"obj_{i}_{k}"] = INSTRUCAO_OBJETIVO.format(objetivo=o, titulo=m["titulo"])
    probs = _perguntar(entrada_do_turno(jogador, narracao), chave, instrucoes, prazo)
    if probs is None:
        return None
    terminadas, cumpridos = [], {}
    for i, m in enumerate(ativas):
        if probs.get(f"fim_{i}", 0.0) >= corte:
            terminadas.append(m["titulo"])
        feitos = [o for k, o in enumerate((m.get("abertos") or [])[:MAX_OBJETIVOS])
                  if probs.get(f"obj_{i}_{k}", 0.0) >= corte]
        if feitos:
            cumpridos[m["titulo"]] = feitos
    return {"terminadas": terminadas, "cumpridos": cumpridos,
            "nova": nova and probs.get("nova", 0.0) >= corte,
            "teste": teste and probs.get("teste", 0.0) >= corte,
            "lugar": lugar and probs.get("lugar", 0.0) >= corte}


# ── Morto agindo como vivo ───────────────────────────────────────────────
#
# O verificador antigo (server._check_dead_characters_alive) procura o nome
# seguido, em até duas palavras, de um verbo da lista ("Nyx sorri"). Num
# teste com 18 textos marcados à mão (17/12/2026, a Nyx morta antes da cena),
# acertou 11: perdeu 7 dos 8 em que ela age, com o verbo antes do nome ("grita
# Nyx"), com verbo fora da lista ("desliza até a fogueira") ou porque "alma"
# ou "lembrança" em QUALQUER ponto do texto desliga a checagem inteira ("Nyx
# avança com a alma em fúria"). O gemini-decision-2 acertou os 18, e deu 0,01
# na narração real em que a Nyx morre.

INSTRUCAO_MORTO = (
    "O texto é a narração de um turno de RPG. {nome} já estava MORTO antes desta cena. A narração "
    "mostra {nome} vivo agora, nesta cena: agindo, falando, se movendo, lutando ou reagindo? Responda "
    "NÃO se {nome} aparece só como corpo, cadáver ou túmulo, numa lembrança, sonho, visão ou relato de "
    "outro personagem, se só é mencionado, ou se o texto diz que ele voltou como fantasma, espírito "
    "ou morto-vivo."
)
MAX_MORTOS = 8


def mortos_vivos(texto: str, chave: str, nomes: list[str], prazo: float = PRAZO,
                 corte: float = CORTE) -> Optional[list[str]]:
    """
    Quem, entre `nomes` (mortos antes do turno e citados na narração), a
    narração mostra vivo. [] se ninguém; None se o Decision não respondeu (e
    aí vale o padrão de texto de antes).
    """
    nomes = list(dict.fromkeys(n for n in nomes if n))[:MAX_MORTOS]
    if not (nomes and (texto or "").strip()):
        return []
    probs = _perguntar(texto, chave, {f"morto__{i}": INSTRUCAO_MORTO.format(nome=n)
                                      for i, n in enumerate(nomes)}, prazo)
    if probs is None:
        return None
    return [n for i, n in enumerate(nomes) if probs.get(f"morto__{i}", 0.0) >= corte]


def julgar(texto: str, chave: str, prazo: float = PRAZO):
    """
    (condições narradas, segundos) ou (None, segundos) se o Decision não
    respondeu. O tempo vai para o log do verificador.
    """
    inicio = time.monotonic()
    probs = probabilidades(texto, chave, prazo)
    dur = time.monotonic() - inicio
    if probs is None:
        return None, dur
    return narradas(probs), dur
