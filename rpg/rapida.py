"""
rapida.py
Missão rápida: o modo com começo, meio e fim.

A campanha comum só acaba quando o jogador quer. Aqui a IA escreve, antes de
jogar, o roteiro de UMA missão em etapas, e a partida termina quando ela
termina.

QUEM MANDA EM QUÊ
─────────────────
  • O roteiro fica guardado na campanha (chave "rapida") e o jogador não o vê.
    O Mestre recebe, a cada turno, a verdade da história e a etapa de agora
    (bloco_de_cena).
  • Quem passa de etapa e quem declara o fim é ESTE arquivo, não o modelo. O
    Mestre só marca o objetivo da etapa (update_quest_objective); daqui sai a
    etapa seguinte ou o fim. Deixar o fim com o modelo é o que já dava errado
    nas missões comuns: terminavam fora de hora ou não terminavam.
  • O objetivo da etapa seguinte só entra na lista quando ela começa. A lista
    inteira contaria a história antes da hora.
  • Objetivo que falha não acaba com a missão se a história ainda tem para
    onde ir: ele fica "falhou", a etapa seguinte entra, e o melhor final
    possível passa a ser "custo". Sem saída, é "derrota", e o jogador pode
    voltar ao começo da etapa em que a missão se perdeu.
  • Cumprida a última etapa, a missão NÃO acaba na hora: abre o desfecho, uma
    conversa sem perigo novo (voltar a quem pediu ajuda, a recompensa, a
    despedida), e quem a encerra é o jogador, no botão. Antes a partida se
    fechava no mesmo golpe que derrubava a aranha.
  • O resultado é um de três: "vitoria", "custo" (algum objetivo ficou para
    trás, ou alguém do grupo morreu) e "derrota".

A rede fica no server.py: aqui moram os pedidos à IA (em texto), a limpeza do
que ela devolve e o estado.
"""
import copy
import math
import random
import re

from rpg import fichas, locais, memory, rapida_generos, rapida_kits

# Turno é uma fala do jogador com a resposta do Mestre.
TAMANHOS = {"curta": {"nome": "Curta", "etapas": 3, "turnos": 18},
            "media": {"nome": "Média", "etapas": 5, "turnos": 35}}
PERIGOS = {"baixo": "Perigo baixo", "medio": "Perigo médio", "alto": "Perigo alto"}
NO_GRUPO = 3       # quando a IA não diz quantos heróis a missão pede
MAX_HEROIS = 5
NIVEIS = {1: "novatos, na primeira aventura", 2: "com pouca estrada", 3: "já conhecidos por onde passam",
          4: "experientes", 5: "veteranos, com o nome feito"}
NIVEL = 3          # o das missões sorteadas antes de cada uma ter o seu
NA_MESA = 3

AJUSTES = {
    "mais_leve":     "mais leves: menos sombrias, com espaço para humor e esperança",
    "mais_perigosa": "mais perigosas: o risco é de vida e o tempo aperta",
    "mais_misterio": "com mais mistério: há algo a descobrir, e nada é o que parece",
    "menos_combate": "com pouco ou nenhum combate: resolvidas com conversa, astúcia e investigação",
    "outro_cenario": "em cenários bem diferentes dos das missões já mostradas",
}

# O mesmo, para o roteiro e para o Mestre: o sorteio só escreve o gancho, e o
# que o jogador marcou se perdia dali em diante.
_TOM = {
    "mais_leve":     "mais leve: menos sombria, com espaço para humor e esperança",
    "mais_perigosa": "mais perigosa: o risco é de vida e o tempo aperta",
    "mais_misterio": "com mais mistério: há algo a descobrir em cada etapa, e nada é o que parece",
    "menos_combate": "com pouco ou nenhum combate: todo obstáculo, até o último, se resolve com conversa, astúcia "
                     "ou investigação, e lutar é só a pior das saídas",
}

CLASSES = ("bárbaro", "guerreiro", "paladino", "patrulheiro", "bardo", "clérigo",
           "druida", "monge", "ladino", "mago", "feiticeiro", "bruxo")
RACAS = ("humano", "elfo", "anão", "halfling", "draconato", "gnomo", "meio-elfo",
         "meio-orc", "tiferino")

# O valor de cada atributo por classe, do mais importante ao menos: a matriz
# padrão do D&D 5e, na mesma ordem do assistente do menu (CLASS_DEFAULT_STATS).
_MATRIZ = (15, 14, 13, 12, 10, 8)
_FOR, _DES, _CON, _INT, _SAB, _CAR = (
    "forca", "destreza", "constituicao", "inteligencia", "sabedoria", "carisma")
_PRIORIDADE = {
    "bárbaro":     (_FOR, _CON, _DES, _SAB, _CAR, _INT),
    "guerreiro":   (_FOR, _CON, _DES, _SAB, _INT, _CAR),
    "paladino":    (_FOR, _CAR, _CON, _SAB, _DES, _INT),
    "patrulheiro": (_DES, _SAB, _CON, _FOR, _INT, _CAR),
    "monge":       (_DES, _SAB, _CON, _FOR, _INT, _CAR),
    "ladino":      (_DES, _INT, _CON, _SAB, _CAR, _FOR),
    "mago":        (_INT, _DES, _CON, _SAB, _CAR, _FOR),
    "feiticeiro":  (_CAR, _DES, _CON, _INT, _SAB, _FOR),
    "bruxo":       (_CAR, _DES, _CON, _INT, _SAB, _FOR),
    "bardo":       (_CAR, _DES, _CON, _INT, _SAB, _FOR),
    # A Força em segundo: com menos, a cota de malha do kit já o sobrecarrega.
    "clérigo":     (_SAB, _FOR, _CON, _CAR, _DES, _INT),
    "druida":      (_SAB, _CON, _DES, _INT, _CAR, _FOR),
}


def atributos_da_classe(classe: str) -> dict:
    return dict(zip(_PRIORIDADE[classe], _MATRIZ))


# ---------------------------------------------------------------------------
# Limpeza do que a IA (ou um arquivo importado) manda
# ---------------------------------------------------------------------------

def _texto(valor, limite: int = 400) -> str:
    texto = " ".join(str(valor).split()) if isinstance(valor, (str, int, float)) else ""
    if len(texto) <= limite:
        return texto
    return texto[:limite].rsplit(" ", 1)[0].rstrip(" ,;:.") + "..."


def _prosa(valor, limite: int) -> str:
    """O texto que o jogador lê. Comprido demais, para na última frase que
    coube: "os endereços parecem pertencer a pessoas que..." parecia defeito."""
    texto = _texto(valor, 5000)
    if len(texto) <= limite:
        return texto
    fim = max((m.end() for m in re.finditer(r"[.!?…]+[\"”»')]*(?=\s)", texto[:limite + 1])), default=0)
    return texto[:fim] if fim >= limite * .4 else _texto(texto, limite)


def _sem_marca(texto: str) -> str:
    """O pedido marca o que é só do mestre com "(mestre)", e a IA às vezes
    devolve a marca junto: ela aparecia na tela final, em cada segredo."""
    return re.sub(r"^\s*[(\[]\s*(?:s[óo]\s+)?(?:[od]o?\s+)?mestre\s*[)\]]\s*[:–-]?\s*", "", texto, flags=re.I)


def _nome_de_lugar(valor) -> str:
    """Sem o enfeite entre parênteses: "Interior do grimório (margens de
    pergaminho)" vira um segundo lugar no mapa assim que o Mestre o encurta."""
    nome = _texto(valor, 80)
    return re.sub(r"\s*\([^)]*\)?\s*$", "", nome).strip() or nome


def _dic(valor) -> dict:
    return valor if isinstance(valor, dict) else {}


def _lista(valor) -> list:
    return valor if isinstance(valor, list) else []


def tamanho_valido(valor) -> str:
    return valor if valor in TAMANHOS else "curta"


def ajustes_validos(valor) -> list[str]:
    return [a for a in _lista(valor) if a in AJUSTES]


def herois_da_missao(valor, dnd: bool) -> int:
    """Quantos heróis. Com fichas, ninguém vai só: caiu, acabou a missão."""
    try:
        n = int(valor)
    except (TypeError, ValueError):
        return NO_GRUPO
    return max(2 if dnd else 1, min(MAX_HEROIS, n))


def nivel_valido(valor) -> int:
    """De 1 a 5, ou 0 quando não veio nenhum (o jogador deixou sortear)."""
    try:
        n = int(valor)
    except (TypeError, ValueError):
        return 0
    return n if n in NIVEIS else 0


def nivel_da_missao(missao: dict) -> int:
    return nivel_valido(_dic(missao).get("nivel")) or NIVEL


def dar_niveis(missoes: list[dict], escolhido: int = 0, na_mesa: list | None = None) -> None:
    """O nível do grupo de cada missão sorteada: o que o jogador pediu, ou um
    diferente para cada uma da mesa. Eram todas do nível 3."""
    livres = [n for n in NIVEIS if n not in {nivel_valido(x) for x in na_mesa or []}]
    random.shuffle(livres)
    for m in missoes:
        m["nivel"] = nivel_valido(escolhido) or (livres.pop() if livres else random.choice(list(NIVEIS)))


def _perigo(valor) -> str:
    chave = locais.norm(str(valor or "")).replace("perigo", "").strip()
    return chave if chave in PERIGOS else "medio"


def _mais_parecido(valor, opcoes: tuple, padrao: str) -> str:
    alvo = locais.norm(str(valor or ""))
    return next((o for o in opcoes if locais.norm(o) == alvo), padrao)


# ---------------------------------------------------------------------------
# 1. O sorteio: só título, gancho e perigo
# ---------------------------------------------------------------------------
# O roteiro inteiro só é escrito para a missão que o jogador escolher: sortear
# de novo tem de ser rápido e barato.

def pedido_do_sorteio(genero: str, dnd: bool, tamanho: str, ideia: str = "",
                      ajustes: list | None = None, quantas: int = NA_MESA,
                      vistas: list | None = None, finais: list | None = None) -> str:
    """`finais`: como acabam as missões que ficam na mesa, para esta ser outra."""
    molde = rapida_generos.molde(genero)
    minimo = 2 if dnd else 1
    muitas = quantas > 1
    plural = f"{quantas} ideias de missão, bem diferentes entre si" if muitas else "1 ideia de missão"
    da_mesa = [f for f in (rapida_generos.final_valido(genero, f) for f in finais or []) if f]
    partes = [
        molde["escreve"],
        f"Crie {plural}. Cada uma é uma história COMPLETA, com "
        f"começo, meio e fim, jogada em cerca de {TAMANHOS[tamanho]['turnos']} turnos.",
        f"Gênero: {molde['nome']}. {molde['essencia']}",
        f"Regras: {'D&D 5e' if dnd else 'narrativa livre, sem fichas'}.",
    ]
    if ideia:
        partes.append(f"O jogador pediu: \"{_texto(ideia, 400)}\". Todas partem dessa ideia, contadas como {molde['nome']}.")
    if ajustes:
        partes.append("Desta vez ele quer missões " + "; ".join(molde["ajustes"].get(a, AJUSTES[a]) for a in ajustes) + ".")
    if vistas:
        partes.append("Ele já viu estas e quer algo DIFERENTE (outro lugar, outro problema, outro "
                      "tipo de gente): " + "; ".join(_texto(v, 80) for v in vistas[-15:]) + ".")
    partes.append(
        "Para cada missão:\n"
        "• titulo: até 6 palavras, concreto, de um lugar ou acontecimento desta história;\n"
        "• final: como a história se decide. É só para você, o jogador não vê. Escolha o que a história pede:\n"
        + rapida_generos.lista_de_finais(genero, ajustes) + "\n"
        + ("   Cada missão tem um final diferente das outras.\n" if muitas else "")
        + (f"   As que ficam na mesa já acabam assim: {', '.join(da_mesa)}. Escolha outro.\n" if da_mesa else "")
        + "   Nem toda história tem um culpado: às vezes as coisas apenas estão acontecendo (o tempo, uma doença, um "
          "lugar, um engano, um sentimento), e é com isso que se lida;\n"
        "• gancho: 2 ou 3 frases curtas e inteiras (até 220 letras) com a situação estranha e o que está em "
        "jogo HOJE. Nunca entregue o que está por trás, a reviravolta nem a solução;\n"
        f"• perigo: baixo, medio ou alto. {molde['medida'][0].upper() + molde['medida'][1:]};\n"
        f"• herois: quantas pessoas do jogador esta história pede, de {minimo} a {MAX_HEROIS}. "
        + rapida_generos.quantos(genero, minimo) + ". Não ponha 3 por costume"
        + (", e não dê o mesmo número a todas" if muitas else "") + "."
        + (" Se o jogador disse quantos vão, ou quem vai, vale o que ele disse." if ideia else "") + "\n"
        "Evite o batido: nada de taverna com um velho encapuzado, nada de 'mal antigo que desperta'.\n"
        'Responda APENAS com JSON válido: {"missoes":[{"titulo":"","final":"","gancho":"","perigo":"","herois":0}]}')
    return "\n".join(partes)


def limpar_sorteio(dados: dict, quantas: int = NA_MESA, vistas: list | None = None,
                   dnd: bool = False, genero: str = "fantasia", ajustes: list | None = None) -> list[dict]:
    """As missões aproveitáveis do sorteio. ValueError quando nenhuma serve."""
    ja = {locais.norm(v) for v in (vistas or [])}
    saida, repetidas = [], []
    for m in _lista(_dic(dados).get("missoes")):
        m = _dic(m)
        missao = {"titulo": _texto(m.get("titulo"), 70).strip('"'), "gancho": _prosa(m.get("gancho"), 340),
                  "final": rapida_generos.final_valido(genero, m.get("final"), ajustes),
                  "perigo": _perigo(m.get("perigo")), "herois": herois_da_missao(m.get("herois"), dnd),
                  **({"nivel": nivel_da_missao(m)} if dnd else {})}
        if not missao["titulo"] or not missao["gancho"]:
            continue
        chave = locais.norm(missao["titulo"])
        # Repetir uma que ele já viu é ruim, mas menos do que devolver vazio.
        (repetidas if chave in ja else saida).append(missao)
        ja.add(chave)
    saida = (saida or repetidas)[:quantas]
    if not saida:
        raise ValueError("A IA não devolveu nenhuma missão aproveitável. Tente sortear de novo.")
    return saida


# ---------------------------------------------------------------------------
# 2. O roteiro da missão escolhida, com o grupo
# ---------------------------------------------------------------------------

def _forma_do_heroi(dnd: bool) -> str:
    if dnd:
        return ('{"nome":"","classe":"<' + "|".join(CLASSES) + '>","raca":"<' + "|".join(RACAS)
                + '>","descricao":"<aparência e jeito, 1 ou 2 frases>","vinculo":"<1 frase: o que a '
                  'pessoa tem a ver com ESTA missão>"}')
    return ('{"nome":"","papel":"<o que a pessoa é, até 3 palavras>","descricao":"<aparência e jeito, '
            '1 ou 2 frases>","vinculo":"<1 frase: o que a pessoa tem a ver com ESTA missão>"}')


# Como um inimigo luta: só o que o motor precisa para montar a ficha dele
# (rpg/fichas.py). Vida, defesa e dano saem da tabela, na medida do grupo.
_COMO_LUTA = (
    '"jeito":"<forca|agilidade|magia|nao_luta>","golpe":"<como ataca, até 3 palavras>",'
    '"dano":"<cortante|perfurante|concussão|fogo|frio|elétrico|ácido|veneno|necrótico|radiante|psíquico|energia>",'
    '"tipo":"<humanoide|construto|morto-vivo|fera|monstruosidade|corruptor|fada|elemental|planta|dragão>"')

_VINCULO = "O vínculo é o que se sabe ANTES de começar: não pode entregar o segredo da história."


def _regras_do_grupo(herois: int, genero: str) -> str:
    dele = rapida_generos.molde(genero)["grupo"]
    if herois == 1:
        return ("No grupo vai uma pessoa só: tem nome próprio curto e um motivo pessoal para ser ela, e mais ninguém, a "
                "estar nesta história. " + dele + _VINCULO)
    return (f"No grupo, as {herois} pessoas são quem faria sentido encontrar NESTA história"
            + (", e juntas sabem fazer o que ela pede" if not dele else "")
            + ". Têm nomes próprios curtos e diferentes entre si, jeitos que se chocam um pouco, e cada uma tem um "
            "motivo pessoal para estar aqui. " + dele + _VINCULO)


def _tom(ajustes, genero: str) -> list[str]:
    """O que o jogador marcou, dito de UMA missão. "Outro cenário" compara com
    as já vistas: só faz sentido no sorteio."""
    dele = rapida_generos.molde(genero)["ajustes"]
    return [dele.get(a, _TOM[a]) for a in ajustes_validos(ajustes) if a in _TOM]


def pedido_do_roteiro(missao: dict, genero: str, dnd: bool, tamanho: str, ideia: str = "",
                      ajustes: list | None = None) -> str:
    n = TAMANHOS[tamanho]["etapas"]
    molde = rapida_generos.molde(genero)
    herois, nivel = herois_da_missao(missao.get("herois"), dnd), nivel_da_missao(missao)
    final = rapida_generos.final_valido(genero, missao.get("final"), ajustes)
    tom, sem_luta = _tom(ajustes, genero), "menos_combate" in (ajustes or [])
    return (
        molde["escreve"] + " Escreva o roteiro "
        "completo desta missão. Só o mestre lê o que estiver marcado como (mestre).\n"
        f"Título: {_texto(missao.get('titulo'), 80)}\nGancho: {_texto(missao.get('gancho'), 360)}\n"
        f"Gênero: {molde['nome']}. {molde['essencia']}\n"
        f"Regras: {f'D&D 5e, grupo de nível {nivel} ({NIVEIS[nivel]})' if dnd else 'narrativa livre, sem fichas'}. "
        f"Perigo: {_perigo(missao.get('perigo'))} ({molde['medida'].split(': ', 1)[1]}).\n"
        + (f"O jogador tinha pedido: \"{_texto(ideia, 400)}\". Respeite esse mundo e quem ele citou.\n" if ideia else "")
        + (f"Ele quer missões {'; '.join(tom)}.\n" if tom else "")
        + f"São EXATAMENTE {n} etapas, jogadas em cerca de {TAMANHOS[tamanho]['turnos']} turnos ao todo. "
          "Cada etapa tem UM objetivo que dá para ver cumprido na cena (chegar, descobrir, convencer, "
          "impedir...), nunca algo vago como 'investigar'. O objetivo da primeira etapa não pode "
          "revelar a verdade. O mesmo problema sempre aceita mais de uma solução. O objetivo é o RESULTADO, e "
          "nunca o jeito de fazer: 'Entrar no celeiro', e não 'Entrar no celeiro sem alertar o gado'. Se o "
          "grupo for visto, a história continua.\n"
        + (f"A última etapa é onde a história se decide: {rapida_generos.FINAIS[final]}. O objetivo dela resolve a missão.\n"
           if final else
           "A última etapa é onde a história se decide, e o objetivo dela resolve a missão. Escolha em 'final' o que "
           "esta história pede:\n" + rapida_generos.lista_de_finais(genero, ajustes) + "\n")
        + ("" if final in rapida_generos.DE_LUTA else
           "Esta missão não acaba numa batalha. Se couber uma luta, é no caminho, em etapa anterior.\n" if final else
           "Só acaba numa batalha se o final for uma luta. Nos outros, se couber uma, é no caminho.\n")
        + "Em 'antagonista', só alguém que AGE contra o grupo, com um motivo que se entende. Se as coisas apenas estão "
          "acontecendo (o tempo, uma doença, um lugar, um engano, o que alguém sente), deixe os campos dele vazios: não "
          "invente um culpado. Em 'obstaculo', diga o que torna tudo difícil, haja alguém ou não.\n"
          "O opcional é algo bom que o grupo pode fazer além da missão, e que custa tempo ou risco.\n"
        + ("Em 'luta' do antagonista, diga como a pessoa ou criatura luta; se é alguém que não luta, "
           f"'nao_luta'. Em 'inimigos', {'no máximo 1 tipo' if sem_luta else 'até 3 tipos'} que podem barrar o "
           "caminho antes do fim, com o nome no singular; vazio, se nada ali partiria para a luta. O 'tipo' é "
           "'morto-vivo' para tudo o que a morte ou a energia necrótica anima ou transforma, mesmo que tenha "
           "sido bicho ou gente.\n" if dnd else "")
        + _regras_do_grupo(herois, genero) + "\n"
        "Responda APENAS com JSON válido, neste formato:\n"
        '{"apresentacao":"<3 ou 4 frases para o jogador: a situação e a urgência, sem entregar nada>",'
        '"objetivo":"<1 frase, até 70 letras: o que o grupo precisa conseguir>",'
        '"local":{"nome":"<onde começa>","descricao":"<2 frases>"},'
        '"cena":"<a cena de abertura, 2 ou 3 frases, com o grupo já nela>",'
        '"verdade":"<(mestre) o que está mesmo acontecendo, 2 a 4 frases>",'
        f'"final":"<{"|".join(rapida_generos.finais(genero, ajustes))}>",'
        '"obstaculo":"<(mestre) o que torna difícil resolver, 1 frase>",'
        '"quem_pede":"<(mestre) quem precisa disto e o que dá em troca, 1 frase; é a quem o grupo volta no fim. '
        'Vazio, se ninguém pediu>",'
        '"antagonista":{"nome":"","quem_e":"","quer":""'
        + (f',"luta":{{{_COMO_LUTA},"poder":"<o ataque mais forte, até 4 palavras>"}}}},'
           f'"inimigos":[{{"nome":"",{_COMO_LUTA},"forca":"<fraca|media|forte>"}}],' if dnd else '},') +
        '"etapas":[{"titulo":"<o lugar ou momento, até 3 palavras>","lugar":"<onde acontece>",'
        '"objetivo":"<até 70 letras, começando por verbo>","acontece":"<(mestre) o que acontece e o '
        'obstáculo, 2 ou 3 frases>","pista":"<(mestre) o que leva à etapa seguinte>"}],'
        '"segredos":["<(mestre) 3 segredos da história, uma frase curta cada>"],'
        f'"opcional":{{"objetivo":"<até 70 letras>","etapa":<de 2 a {n}: quando aparece>}},'
        '"se_vencer":"<(mestre) como termina se o grupo conseguir>",'
        '"se_perder":"<(mestre) como termina se não conseguir>",'
        f'"grupo":[{_forma_do_heroi(dnd)}]}}\n'
        + ("O grupo é UMA pessoa só." if herois == 1 else f"O grupo tem EXATAMENTE {herois} pessoas"
           + (", de classes diferentes." if dnd else ".")))


def limpar_heroi(dados, dnd: bool, nivel: int = NIVEL) -> dict | None:
    dados = _dic(dados)
    nome = _texto(dados.get("nome"), 40)
    if not nome:
        return None
    heroi = {"nome": nome, "descricao": _texto(dados.get("descricao"), 320),
             "vinculo": _prosa(dados.get("vinculo"), 200)}
    if dnd:
        heroi["classe"] = _mais_parecido(dados.get("classe"), CLASSES, "guerreiro")
        heroi["raca"] = _mais_parecido(dados.get("raca"), RACAS, "humano")
        heroi["papel"] = f"{heroi['raca'].capitalize()}, {heroi['classe']}"
        heroi["magias"] = rapida_kits.padrao(heroi["classe"], nivel)
    else:
        heroi["papel"] = _texto(dados.get("papel"), 40)
    return heroi


def _limpar_grupo(dados, dnd: bool, fora: list | None = None, nivel: int = NIVEL) -> list[dict]:
    """Heróis com nome, sem repetir nome nem os de `fora`."""
    vistos = {locais.norm(n) for n in (fora or [])}
    saida = []
    for h in _lista(dados):
        heroi = limpar_heroi(h, dnd, nivel)
        if heroi and locais.norm(heroi["nome"]) not in vistos:
            vistos.add(locais.norm(heroi["nome"]))
            saida.append(heroi)
    return saida


# "Entrar no celeiro sem alertar o gado": na primeira cena o gado se alertou, o
# objetivo ficou impossível de cumprir ao pé da letra, e a missão parou nele até
# o fim. O jeito de fazer não é o objetivo: vai para o que acontece na etapa.
_CONDICAO = re.compile(r",?\s+(sem\s+(?:que\b|\w+(?:ar|er|ir|or)\b).*)$", re.I)


def _sem_condicao(objetivo: str) -> tuple[str, str]:
    """("Entrar no celeiro", "sem alertar o gado"); o segundo vazio, se não há."""
    m = _CONDICAO.search(objetivo)
    if not m or len(objetivo[:m.start()].split()) < 2:
        return objetivo, ""
    return objetivo[:m.start()].rstrip(" ,"), m.group(1).strip()


def limpar_roteiro(dados: dict, tamanho: str, dnd: bool, herois: int = NO_GRUPO,
                   genero: str = "fantasia", final: str = "", nivel: int = NIVEL) -> dict:
    """
    O roteiro pronto para jogar. ValueError quando falta o que a partida não
    dispensa: as etapas com objetivo e o grupo.
    """
    dados = _dic(dados)
    etapas = []
    for e in _lista(dados.get("etapas"))[:TAMANHOS[tamanho]["etapas"]]:
        e = _dic(e)
        objetivo, condicao = _sem_condicao(_texto(e.get("objetivo"), 120).rstrip("."))
        if not objetivo:
            continue
        etapas.append({"titulo": _texto(e.get("titulo"), 40) or f"Etapa {len(etapas) + 1}",
                       "lugar": _nome_de_lugar(e.get("lugar")), "objetivo": objetivo,
                       "acontece": _sem_marca(" ".join(p for p in (
                           _texto(e.get("acontece"), 700), f"O melhor é {condicao}." if condicao else "") if p)),
                       "pista": _sem_marca(_texto(e.get("pista"), 300))})
    grupo = _limpar_grupo(dados.get("grupo"), dnd, nivel=nivel)[:herois]
    # Duas etapas ainda são uma história; uma só, não.
    if len(etapas) < 2 or not grupo:
        raise ValueError("A IA devolveu um roteiro incompleto. Tente de novo.")
    opcional = _dic(dados.get("opcional"))
    texto_opcional = _texto(opcional.get("objetivo"), 120).rstrip(".")
    try:
        quando = int(opcional.get("etapa"))
    except (TypeError, ValueError):
        quando = 2
    local, vilao = _dic(dados.get("local")), _dic(dados.get("antagonista"))
    antagonista = {k: _sem_marca(_texto(vilao.get(k), 240)) for k in ("nome", "quem_e", "quer")}
    inimigos = []
    if dnd:
        antagonista["luta"] = fichas.limpar_luta(vilao.get("luta"), chefe=True,
                                                 nome=f"{antagonista['nome']} {antagonista['quem_e']}")
        for i in map(_dic, _lista(dados.get("inimigos"))[:3]):
            nome = _sem_marca(_texto(i.get("nome"), 40)).replace(",", "")
            if nome and locais.norm(nome) != locais.norm(antagonista["nome"]):
                inimigos.append({"nome": nome, "luta": fichas.limpar_luta(i, chefe=False, nome=nome)})
    return {
        "apresentacao": _prosa(dados.get("apresentacao"), 700),
        "objetivo":     _texto(dados.get("objetivo"), 140) or etapas[-1]["objetivo"],
        "local":        {"nome": _nome_de_lugar(local.get("nome")) or etapas[0]["lugar"] or etapas[0]["titulo"],
                         "descricao": _texto(local.get("descricao"), 400)},
        "cena":         _prosa(dados.get("cena"), 600),
        "verdade":      _sem_marca(_texto(dados.get("verdade"), 900)),
        # O do sorteio vale mais: o gancho foi escrito para ele.
        "final":        final or rapida_generos.final_valido(genero, dados.get("final")),
        "obstaculo":    _sem_marca(_texto(dados.get("obstaculo"), 300)),
        "quem_pede":    _sem_marca(_texto(dados.get("quem_pede"), 300)),
        "antagonista":  antagonista,
        "inimigos":     inimigos,
        "etapas":       etapas,
        "segredos":     [t for t in (_sem_marca(_texto(s, 160)).rstrip(".") for s in _lista(dados.get("segredos"))[:4]) if t],
        "opcional":     ({"objetivo": texto_opcional, "etapa": max(2, min(len(etapas), quando))}
                         if texto_opcional else {}),
        "se_vencer":    _sem_marca(_texto(dados.get("se_vencer"), 500)),
        "se_perder":    _sem_marca(_texto(dados.get("se_perder"), 500)),
        "grupo":        grupo,
    }


def pedido_do_grupo(rascunho: dict, trocar: int | None = None) -> str:
    """Outro grupo para a mesma missão; com `trocar`, só um herói novo."""
    r, dnd = rascunho["roteiro"], rascunho["dnd"]
    ficam = [h for i, h in enumerate(r["grupo"]) if trocar is not None and i != trocar]
    herois = herois_da_missao(rascunho["missao"].get("herois"), dnd)
    quantos = herois if trocar is None else 1
    s = "s" if quantos > 1 else ""
    saem = rascunho.get("nomes_vistos") or [h["nome"] for h in r["grupo"]]
    return (
        "Você monta o grupo de uma história curta de RPG, em português do Brasil.\n"
        f"Missão: {rascunho['missao']['titulo']}. {r['apresentacao']}\nGênero: {rascunho['genero_nome']}.\n"
        + (f"Continuam no grupo: " + "; ".join(f"{h['nome']} ({h['papel']})" for h in ficam) + ".\n" if ficam else "")
        + f"Crie {quantos} pessoa{s} nova{s}, "
          f"diferente{s} das que o jogador já viu e não quis: {', '.join(saem[-12:])}."
        + (" Use classes que o grupo ainda não tem." if dnd else "") + "\n"
        + _regras_do_grupo(herois, rascunho["genero"]) + "\n"
        f'Responda APENAS com JSON válido: {{"grupo":[{_forma_do_heroi(dnd)}]}}')


def aplicar_grupo(rascunho: dict, dados: dict, trocar: int | None = None) -> None:
    """Põe no rascunho o grupo (ou o herói) novo. ValueError se não veio nenhum."""
    grupo, nivel = rascunho["roteiro"]["grupo"], nivel_da_missao(rascunho["missao"])
    if trocar is None:
        herois = herois_da_missao(rascunho["missao"].get("herois"), rascunho["dnd"])
        novos = _limpar_grupo(_dic(dados).get("grupo"), rascunho["dnd"], nivel=nivel)[:herois]
    else:
        ficam = [h["nome"] for i, h in enumerate(grupo) if i != trocar]
        novos = _limpar_grupo(_dic(dados).get("grupo"), rascunho["dnd"], fora=ficam, nivel=nivel)[:1]
    if not novos:
        raise ValueError("A IA não devolveu nenhum herói. Tente de novo.")
    rascunho["nomes_vistos"] = (rascunho.get("nomes_vistos") or [h["nome"] for h in grupo]) + [h["nome"] for h in novos]
    if trocar is None:
        rascunho["roteiro"]["grupo"] = novos
    else:
        grupo[trocar] = novos[0]


def magias_do_heroi(rascunho: dict, i: int) -> dict:
    """O que a tela de trocar magias mostra: tudo o que o herói pode saber."""
    h, nivel = rascunho["roteiro"]["grupo"][i], nivel_da_missao(rascunho["missao"])
    return {"cota": rapida_kits.limite(h["classe"], nivel), "escolhidas": h["magias"],
            "sugeridas": rapida_kits.padrao(h["classe"], nivel),
            "catalogo": [rapida_kits.para_a_tela(k) for k in rapida_kits.catalogo(h["classe"], nivel)]}


def trocar_magias(rascunho: dict, i: int, chaves) -> str:
    """Grava a escolha do jogador. "" ou o que está errado nela."""
    h, nivel = rascunho["roteiro"]["grupo"][i], nivel_da_missao(rascunho["missao"])
    erro = rapida_kits.conferir(h["classe"], nivel, chaves)
    if not erro:
        # Na ordem do livro, e não na dos cliques.
        h["magias"] = [k for k in rapida_kits.catalogo(h["classe"], nivel) if k in set(chaves)]
    return erro


def _heroi_publico(h: dict, nivel: int) -> dict:
    saida = {k: h.get(k, "") for k in ("nome", "papel", "vinculo")}
    if h.get("classe"):
        saida["caminho"] = rapida_kits.caminho(h["classe"], nivel)
        saida["magias"] = [rapida_kits.para_a_tela(k)["nome"] for k in h["magias"]]
    return saida


def publico(rascunho: dict) -> dict:
    """O que o jogador pode ver antes de começar: nada da verdade, das etapas
    seguintes nem de quem está por trás."""
    r, nivel = rascunho["roteiro"], nivel_da_missao(rascunho["missao"])
    return {"id": rascunho["id"], "titulo": rascunho["missao"]["titulo"], "genero": rascunho["genero"],
            "tamanho": rascunho["tamanho"], "dnd": rascunho["dnd"], "perigo": rascunho["missao"]["perigo"],
            "apresentacao": r["apresentacao"] or rascunho["missao"]["gancho"], "objetivo": r["objetivo"],
            "etapas": len(r["etapas"]), "primeira": r["etapas"][0]["titulo"],
            "nivel": nivel if rascunho["dnd"] else 0, "grupo": [_heroi_publico(h, nivel) for h in r["grupo"]]}


# ---------------------------------------------------------------------------
# 3. A campanha que nasce da missão
# ---------------------------------------------------------------------------

def montar_campanha(rascunho: dict, protagonista: int = 0, semente: str = "") -> dict:
    """
    O dict de campanha, ainda sem as fichas de D&D (criar_fichas) e sem o
    ponto de recomeço (guardar_ponto).
    """
    r, missao = rascunho["roteiro"], rascunho["missao"]
    grupo = r["grupo"]
    eu = grupo[protagonista if 0 <= protagonista < len(grupo) else 0]
    onde = r["local"]
    roteiro = {k: copy.deepcopy(v) for k, v in r.items() if k != "grupo"}
    return {
        "campaign_type": rascunho["genero"], "dnd_mode": rascunho["dnd"],
        "protagonist": eu["nome"], "chapter": 1,
        "story_summary": r["apresentacao"] or missao["gancho"],
        "current_location": onde["nome"], "current_scene": r["cena"],
        "characters": {memory.char_key(h["nome"]): {
            "name": h["nome"], "description": h["descricao"], "traits": "", "status": "vivo",
            "notes": h["vinculo"], "sheet": None, "inventario": [], "habilidades": [],
            **({"role": h["papel"]} if h["papel"] else {})} for h in grupo},
        "party": [{"name": h["nome"], "role": h["papel"], "notes": h["vinculo"]} for h in grupo],
        "locations": {onde["nome"].lower().strip(): {"name": onde["nome"], "description": onde["descricao"],
                                                  "details": "", "notes": ""}},
        "quests": {missao["titulo"].lower().strip(): {
            "titulo": missao["titulo"], "descricao": r["objetivo"], "status": "ativa",
            "objetivos": [{"texto": r["etapas"][0]["objetivo"], "feito": False}],
            "quem_deu": "", "recompensa": "", "cap_inicio": 1, "rapida": True}},
        "rapida": {"titulo": missao["titulo"], "gancho": missao["gancho"], "perigo": missao["perigo"],
                   "tamanho": rascunho["tamanho"], "roteiro": roteiro,
                   "ajustes": ajustes_validos(rascunho.get("ajustes")),
                   # Qual desenho a peça dela usa nas telas (pecas.js).
                   "semente": _texto(semente, 90) or missao["titulo"],
                   "etapa": 0, "turno_da_etapa": 0, "combates": 0, "fim": {}, "anteriores": [], "pontos": {}},
    }


def criar_fichas(grupo: list[dict], nivel: int = NIVEL) -> None:
    """As fichas de D&D do grupo, na campanha ativa, pelo motor do jogo, sem
    nada por escolher (rpg/rapida_kits.py)."""
    from rpg import tools_dnd
    for h in grupo:
        tools_dnd.create_character_sheet(h["nome"], h["classe"], h["raca"], nivel=nivel,
                                         description=h["descricao"], **atributos_da_classe(h["classe"]))
        rapida_kits.terminar_ficha(memory.campaign["characters"][memory.char_key(h["nome"])], h.get("magias"))


def importar(valor) -> dict:
    """A chave "rapida" de um arquivo de campanha. Sem roteiro, não há missão."""
    valor = _dic(valor)
    etapas = _lista(_dic(valor.get("roteiro")).get("etapas"))
    if not valor.get("titulo") or not etapas or not all(isinstance(e, dict) and e.get("objetivo") for e in etapas):
        return {}
    return copy.deepcopy(valor)


# ---------------------------------------------------------------------------
# 4. A partida: as etapas e o fim
# ---------------------------------------------------------------------------

def estado(camp=None) -> dict:
    """A missão rápida da campanha, ou {} nas campanhas comuns."""
    r = (camp if camp is not None else memory.campaign).get("rapida")
    return r if isinstance(r, dict) and _lista(_dic(r.get("roteiro")).get("etapas")) else {}


def acabou(camp=None) -> bool:
    return bool(_dic(estado(camp).get("fim")).get("resultado"))


def ativa(camp=None) -> bool:
    return bool(estado(camp)) and not acabou(camp)


def no_desfecho(camp=None) -> bool:
    """A última etapa se cumpriu e o jogador ainda não encerrou a missão."""
    return ativa(camp) and bool(estado(camp).get("desfecho"))


def missao(camp=None) -> dict:
    """A missão do livro de missões que esta partida joga."""
    camp = camp if camp is not None else memory.campaign
    return next((q for q in _dic(camp.get("quests")).values() if isinstance(q, dict) and q.get("rapida")), {})


def _aberto() -> dict | None:
    """O objetivo obrigatório da etapa de agora."""
    return next((o for o in missao().get("objetivos") or [] if _em_aberto(o) and not o.get("opcional")), None)


def _em_aberto(o: dict) -> bool:
    return not o.get("feito") and not o.get("falhou")


# ---- quem luta contra o grupo ------------------------------------------------

def _com_fichas() -> bool:
    return ativa() and bool(memory.campaign.get("dnd_mode"))


def e_o_vilao(nome: str) -> str:
    """O nome completo de quem está por trás, se `nome` é dele ("Zix" por "Zix,
    o Rabiscador"); "" se não é, ou fora da missão rápida com D&D."""
    vilao = _dic(_dic(estado().get("roteiro")).get("antagonista")).get("nome") or "" if _com_fichas() else ""
    if not vilao or not nome or locais.norm(fichas.nome_de_quem_luta(nome)) != locais.norm(vilao):
        return ""
    char = (memory.campaign.get("characters") or {}).get(memory.char_key(vilao))
    return "" if char and memory.is_party_member(char) else vilao


def inimigos_do_roteiro() -> list[str]:
    if not _com_fichas():
        return []
    r = estado()["roteiro"]
    return [n for n in [_dic(r.get("antagonista")).get("nome")] + [i.get("nome") for i in _lista(r.get("inimigos"))] if n]


def _inimigo_previsto(nome: str) -> dict:
    if not _com_fichas():
        return {}
    tipo = fichas.chave_do_tipo(nome)
    return next((i for i in _lista(estado()["roteiro"].get("inimigos"))
                 if i.get("nome") and fichas.chave_do_tipo(i["nome"]) == tipo), {})


def quem_e(nome: str) -> str:
    """O que se vê de quem está por trás, para a ficha que nasce na luta."""
    return _dic(estado()["roteiro"].get("antagonista")).get("quem_e", "") if e_o_vilao(nome) else ""


def ficha_do_roteiro(nome: str) -> tuple[dict, list[dict]] | None:
    """(a ficha, as habilidades) do vilão ou de um inimigo que o roteiro prevê,
    na medida do grupo; None para os outros."""
    if e_o_vilao(nome):
        luta = fichas.limpar_luta(_dic(estado()["roteiro"]["antagonista"]).get("luta"), chefe=True)
        if luta["jeito"] == "nao_luta":
            return fichas.montar(0.125, **luta)
        # Perigo baixo, médio e alto: luta média, difícil e mortal para o grupo.
        peso = {"baixo": 1, "alto": 3}.get(estado().get("perigo"), 2)
        return fichas.montar(fichas.nd_para_o_grupo(peso), chefe=True, **luta)
    previsto = _inimigo_previsto(nome)
    if not previsto:
        return None
    luta = fichas.limpar_luta(previsto.get("luta"), chefe=False)
    nd = fichas.FORCAS[luta.pop("forca")]
    return fichas.montar(min(nd, fichas.nd_para_o_grupo(1)), **luta)


def _ficha_do_vilao_na_historia() -> None:
    """Quem está por trás já apareceu e foi registrado sem ficha: ganha a dele.
    Antes de aparecer, não: a lista de personagens é do jogador."""
    char = (memory.campaign.get("characters") or {}).get(
        memory.char_key((inimigos_do_roteiro() or [""])[0]))
    if char and not char.get("sheet") and e_o_vilao(char.get("name", "")):
        fichas.dar(char)


# ---- os objetivos marcados no turno ------------------------------------------

def comecar_turno() -> None:
    estado().pop("marcados", None)


def marcados_no_turno() -> list[str]:
    return [m["texto"] for m in _lista(estado().get("marcados"))]


def desmarcar(texto: str) -> bool:
    """A cena não mostrou o objetivo cumprido: tudo volta ao que era antes de
    ele ser marcado (a etapa, a missão e o fim)."""
    r = estado()
    marcados = _lista(r.get("marcados"))
    i = next((i for i, m in enumerate(marcados) if m["texto"] == texto), None)
    if i is None:
        return False
    antes = marcados[i]["antes"]
    m = missao()
    m.clear()
    m.update(copy.deepcopy(antes["missao"]))
    r.update(etapa=antes["etapa"], turno_da_etapa=antes["turno_da_etapa"], fim=copy.deepcopy(antes["fim"]),
             marcados=marcados[:i])
    # Só o objetivo da última etapa abre o desfecho, e é ele que se desfaz.
    if not antes.get("desfecho"):
        r.pop("desfecho", None)
    if not i:
        comecar_turno()
    memory.save_campaign()
    return True


def nao_cumprido(texto: str) -> bool:
    """
    O que o objetivo da etapa pedia se perdeu na cena: ele fica como não
    cumprido e a etapa seguinte abre. Na última, não: aí é a derrota, e quem a
    narra é o Mestre.
    """
    aberto = _aberto() if ativa() else None
    if not aberto or aberto["texto"] != texto or estado()["etapa"] + 1 >= len(estado()["roteiro"]["etapas"]):
        return False
    marcar(texto, feito=False)
    return True


def _entrar_na_etapa(n: int) -> None:
    r = estado()
    r["etapa"], r["turno_da_etapa"] = n, memory.turno_atual()
    objetivos = missao().setdefault("objetivos", [])
    objetivos.append({"texto": r["roteiro"]["etapas"][n]["objetivo"], "feito": False})
    opcional = r["roteiro"].get("opcional") or {}
    if opcional.get("objetivo") and opcional.get("etapa") == n + 1:
        objetivos.append({"texto": opcional["objetivo"], "feito": False, "opcional": True})


def marcar(objetivo: str, feito: bool = True) -> str:
    """
    update_quest_objective na missão rápida. Cumprido o da etapa, entra a
    etapa seguinte; cumprido o da última, abre o desfecho. Com `feito` falso, o
    da etapa não se cumpriu: a história segue sem ele, e na última é derrota.
    """
    r, m = estado(), missao()
    if not ativa():
        return "Aviso: A missão rápida já terminou."
    alvo = locais.norm(objetivo)
    obj = next((o for o in sorted(m["objetivos"], key=lambda o: not _em_aberto(o))
                if alvo and (alvo in locais.norm(o["texto"]) or locais.norm(o["texto"]) in alvo)), None)
    if not obj:
        abertos = "; ".join(f"'{o['texto']}'" for o in m["objetivos"] if _em_aberto(o))
        return (f"[[llm]]Aviso: Na missão rápida os objetivos são os do roteiro, e não se criam outros. "
                f"Em aberto agora: {abertos}.[[/llm]]")
    # Só para o Mestre: o jogador é avisado no fim do turno (depois_do_turno),
    # quando a marca já foi conferida com a cena.
    linha = f"[[llm]]{'[x]' if feito else '[ ]'} {m['titulo']}: {obj['texto']}[[/llm]]"
    if feito and _em_aberto(obj):
        # O verificador do turno confere com a cena, e pode desfazer.
        r.setdefault("marcados", []).append({"texto": obj["texto"], "antes": {
            "etapa": r["etapa"], "turno_da_etapa": r["turno_da_etapa"], "fim": copy.deepcopy(r["fim"]),
            "desfecho": bool(r.get("desfecho")), "missao": copy.deepcopy(m)}})
    if obj.get("opcional"):
        obj["feito"] = bool(feito)
        memory.save_campaign()
        return linha
    if not _em_aberto(obj):
        return "[[llm]]Aviso: essa etapa já passou; não dá para voltar atrás.[[/llm]]"
    obj["feito"], obj["falhou"] = bool(feito), not feito
    n = r["etapa"] + 1
    if n >= len(r["roteiro"]["etapas"]):
        if not feito:
            return encerrar_pelo_mestre("falhou")
        r["desfecho"] = {"turno": memory.turno_atual()}
        m["status"], m["cap_fim"] = "concluida", memory.campaign.get("chapter", 1)
        memory.save_campaign()
        return (linha + "\n[[llm]]O GRUPO CONSEGUIU, e a história ainda NÃO acabou: agora vem o desfecho, jogado em "
                "poucos turnos. Nesta resposta, narre só o momento em que se resolveu e o que se vê logo depois, e "
                "devolva a palavra ao jogador. Não conte de uma vez a volta, a recompensa nem o que foi de cada um: "
                f"isso é dele. {r['roteiro'].get('se_vencer', '')}[[/llm]]")
    _entrar_na_etapa(n)
    memory.save_campaign()
    return (linha + (f"\n[[llm]]Etapa {n} de {len(r['roteiro']['etapas'])} concluída. " if feito else
                     "\n[[llm]]O objetivo ficou sem cumprir, e a história segue com o peso disso: adapte o que "
                     "vem ao que aconteceu. ")
            + f"Conduza a história para a próxima:\n{_texto_da_etapa(n)}\nSe o que JÁ aconteceu na história "
              "também cumpre este, marque-o agora: não faça o grupo repetir o que já fez.[[/llm]]")


def encerrar_pelo_mestre(desfecho: str, notas: str = "") -> str:
    """complete_quest na missão rápida: só o fracasso encerra antes da hora."""
    if not ativa():
        return "Aviso: A missão rápida já terminou."
    r = estado()
    if no_desfecho():
        return ("[[llm]]Aviso: A missão já está cumprida, e a história está no desfecho. Quem a encerra é o jogador, "
                "no botão da tela: siga a cena.[[/llm]]")
    if (desfecho or "").lower().strip() == "concluida":
        if r["etapa"] == len(r["roteiro"]["etapas"]) - 1:
            return marcar(_aberto()["texto"])
        return (f"[[llm]]Aviso: A missão ainda está na etapa {r['etapa'] + 1} de {len(r['roteiro']['etapas'])}. "
                f"Ela termina sozinha quando a última etapa é cumprida. Se a história já resolveu a de "
                f"agora, marque com update_quest_objective: '{(_aberto() or {}).get('texto', '')}'.[[/llm]]")
    _encerrar("derrota", notas)
    return (f"Missão **{missao()['titulo']}**: perdida.\n[[llm]]A MISSÃO TERMINOU: o grupo não conseguiu. "
            f"Nesta mesma resposta, narre o desfecho e feche a história, sem abrir nada novo. "
            f"{r['roteiro'].get('se_perder', '')}[[/llm]]")


def encerrar_pelo_jogador() -> str:
    """O botão "Encerrar a missão", no desfecho. "" ou por que ainda não dá."""
    if not no_desfecho():
        return "A missão ainda não chegou ao desfecho."
    if _dic(memory.campaign.get("combat_state")).get("is_active"):
        return "Há uma luta acontecendo. Termine-a antes de encerrar a missão."
    comecar_turno()
    _encerrar("vitoria")
    # Quem encerrou foi ele: não há o que avisar no fim do próximo turno.
    estado()["fim"]["avisado"] = True
    memory.save_campaign()
    return ""


def fala_trocada(antes: dict, depois: dict) -> None:
    """O jogador pediu outro texto para a última fala: o ponto de onde tentar de
    novo acha a conversa por ela."""
    for ponto in _dic(estado().get("pontos")).values():
        fala = _dic(ponto).get("ultima_fala")
        if fala and (fala.get("role"), fala.get("text")) == (antes.get("role"), antes.get("text")):
            ponto["ultima_fala"] = copy.deepcopy(depois)


def _mortos_do_grupo() -> list[str]:
    from rpg.validator import morto
    chars = memory.campaign.get("characters") or {}
    return [m["name"] for m in memory.campaign.get("party") or [] if isinstance(m, dict) and m.get("name")
            and morto((chars.get(memory.char_key(m["name"])) or {}).get("status"))]


def _encerrar(resultado: str, notas: str = "") -> None:
    r, m = estado(), missao()
    if resultado == "vitoria":
        ficou = any(not o.get("feito") for o in m["objetivos"])
        if ficou or _mortos_do_grupo():
            resultado = "custo"
    r["fim"] = {"resultado": resultado, "turno": memory.turno_atual(), "notas": _texto(notas, 300)}
    m["status"] = "falhou" if resultado == "derrota" else "concluida"
    m["cap_fim"] = memory.campaign.get("chapter", 1)
    if notas:
        m["desfecho"] = _texto(notas, 300)
    memory.save_campaign()


def comecou_a_luta() -> None:
    """Conta a luta quando ela começa. Contava quando o resumo dela chegava ao
    Mestre, e a missão que terminava antes disso mostrava "0 combates"."""
    r = estado()
    if r:
        r["combates"] = int(r.get("combates") or 0) + 1


def depois_do_turno(mensagem: str = "") -> dict | None:
    """
    Fecha o turno da missão rápida: vê se o grupo caiu inteiro e
    guarda o ponto de onde tentar de novo. Devolve o que a tela precisa saber
    ({"tipo": "objetivo" | "etapa" | "desfecho" | "fim", ...}), ou None.
    """
    r, feitos = estado(), marcados_no_turno()
    comecar_turno()
    if not r or _dic(r.get("fim")).get("avisado"):
        return None
    _ficha_do_vilao_na_historia()
    grupo = [m for m in memory.campaign.get("party") or [] if isinstance(m, dict) and m.get("name")]
    # A missão é a partida: por onde o grupo passa, ela passou.
    locais.anotar_na_missao(missao())
    if ativa() and grupo and len(_mortos_do_grupo()) == len(grupo):
        # No desfecho a missão já estava cumprida: vale o que fizeram.
        _encerrar("vitoria" if no_desfecho() else "derrota", "O grupo inteiro caiu.")
    lutando = _dic(memory.campaign.get("combat_state")).get("is_active")
    if ativa() and not lutando and _aberto() and _atraso() >= _FOLGA:
        # O Mestre teve o aviso e a cobrança, e não decidiu: uma partida ficou 22
        # turnos na primeira etapa de uma missão de 18.
        nao_cumprido(_aberto()["texto"])
    if acabou():
        r["fim"]["avisado"] = True
        # O último turno conta: o jogador jogou.
        r["fim"]["turno"] = memory.turno_atual()
        return {"tipo": "fim", "resultado": r["fim"]["resultado"], "titulo": r["titulo"]}
    if no_desfecho() and not r["desfecho"].get("avisado"):
        r["desfecho"]["avisado"], r["etapa_vista"] = True, r["etapa"]
        return {"tipo": "desfecho", "titulo": r["titulo"], "feitos": feitos}
    if r["etapa"] == int(r.get("etapa_vista") or 0):
        return {"tipo": "objetivo", "feitos": feitos} if feitos else None
    r["etapa_vista"] = r["etapa"]
    total = len(r["roteiro"]["etapas"])
    # No fim do turno, e não quando o objetivo é marcado: aqui a narração já
    # levou o grupo para o lugar certo.
    guardar_ponto("etapa")
    passada = [o for o in missao().get("objetivos") or [] if not o.get("opcional")][r["etapa"] - 1]
    return {"tipo": "etapa", "etapa": r["etapa"] + 1, "total": total, "falhou": bool(passada.get("falhou")),
            "feitos": feitos}


# ---------------------------------------------------------------------------
# 5. O que o Mestre lê a cada turno
# ---------------------------------------------------------------------------

def _texto_da_etapa(n: int) -> str:
    e = estado()["roteiro"]["etapas"][n]
    linhas = [f"ETAPA {n + 1} de {len(estado()['roteiro']['etapas'])}: {e['titulo']}"
              + (f" (em {e['lugar']})" if e.get("lugar") else "")]
    for rotulo, campo in (("O que acontece", "acontece"), ("Objetivo", "objetivo"),
                          ("O que leva à próxima", "pista")):
        if e.get(campo) and not (campo == "pista" and n == len(estado()["roteiro"]["etapas"]) - 1):
            linhas.append(f"• {rotulo}: {e[campo]}")
    return "\n".join(linhas)


_FOLGA = 3   # turnos entre o "passou do tempo" e a etapa se fechar sozinha


def _cota() -> float:
    r = estado()
    return TAMANHOS[tamanho_valido(r.get("tamanho"))]["turnos"] / len(r["roteiro"]["etapas"])


def _gastos() -> int:
    return memory.turno_atual() - int(estado().get("turno_da_etapa") or 0)


def _atraso() -> int:
    """Turnos além do "passou do tempo" (uma vez e meia a cota); negativo antes."""
    return _gastos() - math.ceil(_cota() * 1.5)


def _ultima() -> bool:
    return estado()["etapa"] + 1 >= len(estado()["roteiro"]["etapas"])


def cobranca_do_ritmo() -> str:
    """
    O que o verificador cobra quando a etapa passou do tempo e a resposta não
    a decidiu; "" se não é hora. Turno sim, turno não: a cobrança refaz a cena.
    """
    if not ativa() or marcados_no_turno() or not _aberto() or _atraso() < 0 or _atraso() % 2:
        return ""
    t, texto = estado()["titulo"], _aberto()["texto"]
    return (f"A etapa já dura {_gastos()} turnos, e a missão '{t}' é curta. Decida agora o objetivo '{texto}': se a "
            f"história já o cumpriu, mesmo de outro jeito, chame update_quest_objective('{t}', '{texto}'); se ele se "
            "perdeu ou não cabe mais no que aconteceu, "
            + (f"chame complete_quest('{t}', 'falhou', como)" if _ultima() else "chame a mesma ferramenta com done=False")
            + ". E reescreva a cena levando a história adiante.")


def _ritmo() -> str:
    """Quanto falta, em turnos, e o que fazer quando a etapa passa do tempo."""
    cota, gastos = _cota(), _gastos()
    linha = f"Esta etapa deve durar cerca de {round(cota)} turnos; já foram {gastos}."
    if _atraso() >= 0:
        return (linha + " PASSOU DO TEMPO: resolva-a NESTA resposta. Se o grupo fez por merecer, o "
                "objetivo se cumpre (marque-o). Se não, ele se perde: use done=False se a história ainda "
                "tem para onde ir, ou complete_quest com 'falhou' se a missão acabou aí."
                + ("" if _ultima() else " Se você não decidir, o sistema fecha a etapa como não cumprida."))
    if gastos >= cota:
        return linha + " Está na hora de fechar: ponha na cena o que decide o objetivo."
    return linha


_DESFECHO = 4   # turnos de desfecho até o Mestre levar a história à despedida


def _texto_do_desfecho() -> list[str]:
    r = estado()
    turnos = memory.turno_atual() - int(r["desfecho"].get("turno") or 0)
    quem = r["roteiro"].get("quem_pede")
    return [
        "", "O DESFECHO: a missão está CUMPRIDA, e o jogador ainda está na história. Ele quer ver o que mudou.",
        f"• Como fica: {r['roteiro'].get('se_vencer', '')}",
        "• Leve o grupo de volta a quem precisava disto" + (f" ({quem})" if quem else "") + ", assim que o jogador "
        "quiser ir: a pessoa reage ao que ELES fizeram, responde ao que perguntarem, cumpre o que prometeu e entrega "
        "a recompensa. Se alguém ficou para trás ou morreu, isso pesa na conversa.",
        "• Um ou dois momentos por resposta, e o jogador fala no meio: não resolva tudo numa narração só.",
        "• Nenhuma ameaça nova, nenhum mistério novo, nenhuma emboscada na volta. O que ficou em aberto pode se "
        "explicar agora.",
        "• Os objetivos já foram: não marque nem cobre nada, a não ser o opcional, se ele se cumprir agora.",
        (f"• Já são {turnos} turnos de desfecho: leve a cena à despedida, com uma última imagem, e termine sem "
         "pergunta nova." if turnos >= _DESFECHO else
         "• Quando não houver mais nada a dizer, feche com uma última imagem. Quem encerra a missão é o jogador."),
    ]


def _o_que_ja_passou() -> list[str]:
    """Os objetivos resolvidos e quem morreu. As feras do celeiro caíram todas
    numa luta, e o Mestre as pôs vivas de novo no fim."""
    from rpg.validator import morto
    linhas = [f"• {'Cumprido' if o.get('feito') else 'NÃO cumprido, e isso pesa'}: {o['texto']}"
              for o in missao().get("objetivos") or [] if not _em_aberto(o)]
    mortos = [c["name"] for c in (memory.campaign.get("characters") or {}).values()
              if isinstance(c, dict) and c.get("name") and morto(c.get("status"))][-12:]
    if mortos:
        linhas.append("• Já morreram, e não voltam: " + "; ".join(mortos) + ". Se a etapa ou o fim contavam com "
                      "um deles vivo, a morte já resolveu essa parte: adapte e siga, sem trazer outro igual para "
                      "repetir a luta.")
    return ["", "O QUE JÁ PASSOU:"] + linhas if linhas else []


def bloco_de_cena() -> str:
    """O roteiro para a instrução do Mestre (rpg/agent.py). "" fora do modo."""
    if not ativa():
        return ""
    r = estado()
    rot, vilao = r["roteiro"], r["roteiro"].get("antagonista") or {}
    faixa = "━" * 40
    linhas = [
        "", "", faixa, "MISSÃO RÁPIDA: UMA HISTÓRIA COM COMEÇO, MEIO E FIM", faixa,
        f"Esta partida é só a missão '{r['titulo']}'. Ela se decide na última etapa. "
        "Você conduz; as etapas e o fim são do sistema.",
        f"Objetivo da missão: {rot['objetivo']}",
        "SÓ VOCÊ SABE (nunca diga, nem insinue que existe um roteiro ou uma etapa):",
        f"• A verdade: {rot['verdade']}",
    ]
    genero = memory.campaign.get("campaign_type") or "fantasia"
    if _tom(r.get("ajustes"), genero):
        linhas.insert(-2, f"O jogador pediu missões {'; '.join(_tom(r['ajustes'], genero))}. Conduza assim do começo ao fim.")
    if rot.get("final") in rapida_generos.FINAIS:
        linhas.append(f"• Como a história se decide: {rapida_generos.FINAIS[rot['final']]}."
                      + ("" if rot["final"] in rapida_generos.DE_LUTA else
                         " Não a termine numa batalha: só há luta se o jogador a começar."))
    if vilao.get("nome") or vilao.get("quem_e"):
        linhas.append(f"• Quem está por trás: {vilao.get('nome', '')} ({vilao.get('quem_e', '')}). "
                      f"Quer: {vilao.get('quer', '')}")
    # Roteiro de antes deste campo não diz nada sobre isso.
    elif "obstaculo" in rot:
        linhas.append("• Não há ninguém por trás: as coisas estão acontecendo. Não invente vilão, culpado nem chefe.")
    if rot.get("obstaculo"):
        linhas.append(f"• O que torna difícil: {rot['obstaculo']}")
    if rot.get("quem_pede"):
        linhas.append(f"• Quem precisa disto: {rot['quem_pede']} Deixe que apareça cedo: é a quem o grupo volta no fim.")
    if _com_fichas() and inimigos_do_roteiro():
        n = len([p for p in memory.campaign.get("party") or [] if isinstance(p, dict) and p.get("name")])
        fracos = "no máximo um dos fracos" if n <= 2 else "no máximo um ou dois dos fracos" if n == 3 else "no máximo dois ou três dos fracos"
        linhas.append("• Estes já têm ficha, na medida do grupo, e ela entra sozinha na luta: "
                      + "; ".join(inimigos_do_roteiro()) + ". Chame roll_initiative com esse nome exato (com número, "
                      "se são vários: 'Nome 1, Nome 2'), sem spawn_monster nem create_character_sheet para eles. "
                      f"No grupo {'há 1 herói' if n == 1 else f'são {n} heróis'}"
                      + (f": com quem está por trás, {fracos}." if vilao.get("nome") else "."))
    if rot.get("segredos"):
        linhas.append("• Segredos que o grupo pode descobrir: " + "; ".join(rot["segredos"]))
    chars = memory.campaign.get("characters") or {}
    herois = [t for t in (rapida_kits.resumo_para_o_mestre(chars.get(memory.char_key(p["name"])) or {})
                          for p in memory.campaign.get("party") or [] if isinstance(p, dict) and p.get("name")) if t]
    if herois:
        linhas += ["", "O GRUPO, com as fichas já prontas (não peça ao jogador que escolha magias nem caminho):"]
        linhas += [f"• {t}" for t in herois]
        linhas.append("Cada um só conjura o que está na linha dele. Ao narrar um companheiro conjurando, use essas "
                      "magias, pelo nome, e as ferramentas de sempre.")
    linhas += _o_que_ja_passou()
    if no_desfecho():
        return "\n".join(linhas + _texto_do_desfecho())
    linhas += ["", _texto_da_etapa(r["etapa"]), _ritmo(), ""]
    opcional = next((o for o in missao().get("objetivos") or [] if o.get("opcional") and not o.get("feito")), None)
    if opcional:
        linhas.append(f"Opcional em aberto (custa tempo ou risco; não empurre): {opcional['texto']}")
    linhas += [
        "COMO CONDUZIR:",
        "• Assim que a cena mostrar o objetivo da etapa cumprido, chame "
        f"update_quest_objective('{r['titulo']}', '{(_aberto() or {}).get('texto', '')}'). É isso que abre a "
        "etapa seguinte; sem essa chamada a história não anda. Solução diferente da prevista vale igual. Só "
        "marque DEPOIS de acontecer: o grupo partir para a luta ainda não é ter vencido, e a marca adiantada "
        "é desfeita.",
        "• Se o objetivo da etapa se perder, mas a história ainda tiver para onde ir (quem era para salvar foi "
        "levado para outro lugar; era para entrar em silêncio, e o grupo arrombou a porta), chame a mesma ferramenta com done=False: ele fica como não cumprido e a "
        "etapa seguinte começa, adaptada ao que aconteceu. NUNCA marque como cumprido o que não foi.",
        "• Se a missão perder o sentido (quem era para salvar morreu, o que era para impedir aconteceu), chame "
        f"complete_quest('{r['titulo']}', 'falhou', como). Fracassar é um fim legítimo: não salve o grupo por "
        "pena, o jogador pode tentar de novo.",
        "• Não abra outras missões, não crie tramas paralelas e não encha de cenas de passagem: cada "
        "resposta aproxima o grupo do objetivo ou complica o caminho até ele.",
        "• Termine as respostas com algo a decidir agora.",
    ]
    if r.get("anteriores"):
        ultimo = r["anteriores"][-1]
        linhas.append(f"• O jogador já jogou esta missão {len(r['anteriores'])} vez(es); da última, terminou em "
                      f"{ultimo.get('resultado', '')}: {ultimo.get('titulo', '')}. Os personagens NÃO sabem disso. "
                      "Varie as cenas e as falas.")
    return "\n".join(linhas)


# ---------------------------------------------------------------------------
# 6. O fim: o epílogo e o que fazer depois
# ---------------------------------------------------------------------------

RESULTADOS = {"vitoria": "vitória", "custo": "vitória com custo", "derrota": "derrota"}


def _conversa(limite: int = 26000) -> str:
    falas = []
    for m in memory.campaign.get("conversation_history") or []:
        if isinstance(m, dict) and m.get("text"):
            quem = "JOGADOR" if m.get("role") == "user" else "MESTRE"
            falas.append(f"{quem}: {_texto(m['text'], 1600)}")
    texto = "\n".join(falas)
    return texto if len(texto) <= limite else "(...)\n" + texto[-limite:]


def pedido_do_epilogo() -> str:
    r, m = estado(), missao()
    rot = r["roteiro"]
    feitos = "\n".join(f"- {'cumprido' if o.get('feito') else 'NÃO cumprido'}: {o['texto']}"
                       + (" (opcional)" if o.get("opcional") else "") for o in m["objetivos"])
    segredos = "\n".join(f"{i}. {s}" for i, s in enumerate(rot.get("segredos") or []))
    mortos = _mortos_do_grupo()
    nomes = [p["name"] for p in memory.campaign.get("party") or []]
    return (
        "Uma aventura curta de RPG acabou. Escreva o epílogo dela em português do Brasil, só com o que "
        "a conversa abaixo mostra ou dá a entender.\n"
        f"Missão: {r['titulo']}. Desfecho: {RESULTADOS[r['fim']['resultado']].upper()}.\n"
        f"A verdade por trás: {rot['verdade']}\nObjetivos:\n{feitos}\nEtapas: "
        + "; ".join(f"{i + 1}. {e['titulo']}" for i, e in enumerate(rot["etapas"][:r["etapa"] + 1]))
        + f"\nSegredos:\n{segredos}\nGrupo: {', '.join(nomes)}."
        + (f" Morreram: {', '.join(mortos)}." if mortos else "")
        + f"\n\nA CONVERSA:\n{_conversa()}\n\n"
        "Responda APENAS com JSON válido:\n"
        '{"titulo":"<até 7 palavras: o que ficou desta história>","texto":"<3 ou 4 frases: como terminou e o '
        'que mudou no lugar>","momentos":[{"texto":"<até 60 letras: algo que um herói FEZ, com o nome '
        'dele>","etapa":<número>}],"destinos":[{"nome":"","texto":"<até 70 letras: o que foi da '
        'pessoa depois>"}],"segredos":[<números dos segredos que o grupo descobriu de verdade na '
        "conversa>]}\n"
        "São 3 momentos, na ordem em que aconteceram, e um destino para cada pessoa do grupo.")


def guardar_epilogo(dados: dict) -> None:
    """O epílogo que a IA escreveu, dentro do fim. ValueError se não serve."""
    dados, r = _dic(dados), estado()
    texto = _prosa(dados.get("texto"), 700)
    if not texto:
        raise ValueError("A IA não devolveu o epílogo. Tente de novo.")
    total = len(r["roteiro"]["etapas"])

    def etapa(v):
        try:
            return max(1, min(total, int(v)))
        except (TypeError, ValueError):
            return 0

    por_nome = {locais.norm(_dic(d).get("nome", "")): _texto(_dic(d).get("texto"), 120)
                for d in _lista(dados.get("destinos"))}
    segredos = r["roteiro"].get("segredos") or []
    r["fim"]["epilogo"] = {
        "titulo": _texto(dados.get("titulo"), 70), "texto": texto,
        "momentos": [{"texto": _texto(m.get("texto"), 110), "etapa": etapa(m.get("etapa"))}
                     for m in map(_dic, _lista(dados.get("momentos"))[:3]) if _texto(m.get("texto"))],
        "destinos": {p["name"]: por_nome[locais.norm(p["name"])]
                     for p in memory.campaign.get("party") or [] if por_nome.get(locais.norm(p.get("name", "")))},
        "segredos": sorted({i for i in _lista(dados.get("segredos"))
                            if isinstance(i, int) and not isinstance(i, bool) and 0 <= i < len(segredos)}),
    }
    memory.save_campaign()


def resultado() -> dict:
    """Tudo o que a tela de resultado desenha. O segredo que ninguém descobriu
    vai só na contagem; o texto dele sai por revelar()."""
    r, m = estado(), missao()
    if not acabou():
        return {}
    fim, etapas = r["fim"], r["roteiro"]["etapas"]
    epilogo = _dic(fim.get("epilogo"))
    mortos = set(_mortos_do_grupo())
    segredos = r["roteiro"].get("segredos") or []
    achados = epilogo.get("segredos") or []
    objetivos = [{"texto": o["texto"], "feito": bool(o.get("feito")), "opcional": bool(o.get("opcional"))}
                 for o in m.get("objetivos") or []]
    das_etapas = [o for o in objetivos if not o["opcional"]]
    perdeu = fim["resultado"] == "derrota"
    return {
        "titulo": r["titulo"], "resultado": fim["resultado"], "genero": memory.campaign.get("campaign_type"),
        "semente": r.get("semente") or r["titulo"], "notas": fim.get("notas", ""),
        "epilogo": {k: epilogo.get(k) for k in ("titulo", "texto", "momentos")} if epilogo else None,
        "objetivos": objetivos,
        "etapas": [{"titulo": e["titulo"], "feita": i < len(das_etapas) and das_etapas[i]["feito"],
                    "parou": perdeu and i == r["etapa"]}
                   for i, e in enumerate(etapas[:r["etapa"] + 1])],
        "total_de_etapas": len(etapas),
        "grupo": [{"nome": p["name"], "caiu": p["name"] in mortos,
                   "destino": _dic(epilogo.get("destinos")).get(p["name"], "")}
                  for p in memory.campaign.get("party") or []],
        "segredos": {"achados": [_sem_marca(segredos[i]) for i in achados if i < len(segredos)], "total": len(segredos)},
        "numeros": {"turnos": fim.get("turno", 0), "combates": int(r.get("combates") or 0)},
        "pode_tentar_daqui": perdeu and "etapa" in _dic(r.get("pontos")),
        "pode_recomecar": "inicio" in _dic(r.get("pontos")),
    }


def revelar() -> list[str]:
    """Os segredos que ficaram sem descobrir, a pedido do jogador."""
    r = estado()
    achados = _dic(_dic(r.get("fim")).get("epilogo")).get("segredos") or []
    return [_sem_marca(s) for i, s in enumerate(r["roteiro"].get("segredos") or []) if i not in achados] if acabou() else []


# O que não entra no ponto de recomeço: a conversa volta pela marca, e a
# contabilidade do banco é dele.
_FORA_DO_PONTO = {"conversation_history", "_version", "_n_historico", "rapida", "name"}


def guardar_ponto(nome: str) -> None:
    """Fotografa a campanha, para "Recomeçar" ("inicio") ou "Tentar de novo
    daqui" ("etapa": o começo da etapa atual, um só, que cada etapa renova)."""
    r = estado()
    conversa = memory.campaign.get("conversation_history") or []
    r["pontos"][nome] = {
        "campanha": {k: copy.deepcopy(v) for k, v in memory.campaign.items() if k not in _FORA_DO_PONTO},
        "rapida": {k: copy.deepcopy(v) for k, v in r.items() if k not in ("pontos", "anteriores", "fim")},
        # A janela da conversa anda (só as últimas 200): a posição de hoje não
        # vale amanhã, a última fala vale.
        "ultima_fala": copy.deepcopy(conversa[-1]) if conversa else None,
    }


def voltar_ao_ponto(nome: str) -> dict | None:
    """O dict da campanha como estava no ponto, com a conversa até ali. Não
    grava nada: quem troca a campanha no banco é a rota."""
    r = estado()
    ponto = _dic(_dic(r.get("pontos")).get(nome))
    if not ponto or not acabou():
        return None
    camp = copy.deepcopy(ponto["campanha"])
    camp["name"] = memory.campaign.get("name", "")
    conversa = memory.campaign.get("conversation_history") or []
    corte = 0
    if ponto.get("ultima_fala"):
        corte = next((i + 1 for i in range(len(conversa) - 1, -1, -1)
                      if (conversa[i].get("role"), conversa[i].get("text"))
                      == (ponto["ultima_fala"].get("role"), ponto["ultima_fala"].get("text"))), 0)
    camp["conversation_history"] = copy.deepcopy(conversa[:corte])
    pontos = copy.deepcopy(r["pontos"])
    if nome == "inicio":
        pontos.pop("etapa", None)
    camp["rapida"] = {
        **copy.deepcopy(ponto["rapida"]), "fim": {}, "pontos": pontos,
        "anteriores": copy.deepcopy(r.get("anteriores") or []) + [{
            "resultado": RESULTADOS[r["fim"]["resultado"]], "turnos": r["fim"].get("turno", 0),
            "titulo": _dic(r["fim"].get("epilogo")).get("titulo", "")}]}
    if nome == "etapa":
        from rpg.validator import morto
        # Recomeçar a etapa quase sem vida tornaria a nova tentativa inútil.
        # Quem morreu antes dela continua morto.
        for ch in camp.get("characters", {}).values():
            ficha = ch.get("sheet") if isinstance(ch, dict) else None
            if isinstance(ficha, dict) and not morto(ch.get("status")) and any(p.get("name") == ch.get("name") for p in camp.get("party", [])):
                ficha.update({"vida_atual": ficha.get("vida_max", 1), "mana_atual": ficha.get("mana_max", 0),
                              "condicoes": [], "death_saves_sucessos": 0, "death_saves_falhas": 0})
    return camp


def virar_campanha() -> None:
    """"Continuar como campanha": o fim entra no resumo e o modo se desliga."""
    r = estado()
    epilogo = _dic(_dic(r.get("fim")).get("epilogo"))
    if epilogo.get("texto"):
        memory.campaign["story_summary"] = (
            (memory.campaign.get("story_summary") or "").rstrip()
            + f"\nComo terminou '{r['titulo']}': {epilogo['texto']}").strip()
    missao().pop("rapida", None)
    memory.campaign["rapida"] = {}
    memory.save_campaign()


def para_a_barra(camp=None) -> dict | None:
    """O mínimo para a lista do menu e para a barra do jogo."""
    r = estado(camp)
    if not r:
        return None
    return {"etapa": r["etapa"] + 1, "total": len(r["roteiro"]["etapas"]), "semente": r.get("semente") or r["titulo"],
            "fim": _dic(r.get("fim")).get("resultado", ""), "desfecho": no_desfecho(camp)}
