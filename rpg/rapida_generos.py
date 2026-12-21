"""
rapida_generos.py
O molde da missão rápida em cada gênero.

A IA recebia só o nome do gênero, e o resto do pedido era o de uma aventura:
todo romance tinha perigo, vilão e um confronto no fim. Aqui fica o que muda:

  • o que a história é, em uma ou duas frases;
  • o que "baixo, médio e alto" medem (perigo, drama, dificuldade do caso);
  • como ela pode terminar;
  • quem vai nela, e quantos;
  • o que as marcas do jogador ("Mais perigosa") querem dizer.

O FIM é escolhido já no sorteio, e não só no roteiro: é lá que três missões
são pensadas juntas, e dá para pedir que não acabem todas do mesmo jeito.
Batalha é um fim entre vários, e ninguém por trás é uma resposta válida: há
histórias em que as coisas apenas estão acontecendo.

As palavras que a tela mostra (Drama leve, Mais intensa) ficam no rapida.js.
"""
from rpg import locais

# Como uma história se decide.
FINAIS = {
    "confronto":   "enfrentar quem ou o que está no caminho, numa luta de verdade",
    "duelo":       "o acerto de contas, cara a cara: a arma, ou a palavra que pesa mais do que ela",
    "impedir":     "impedir a tempo algo que já está acontecendo (uma enchente, uma magia que saiu do controle, uma "
                   "partida, um engano)",
    "salvar":      "tirar alguém ou algo de onde está e levar até onde precisa chegar",
    "escapar":     "sair de um lugar ou de uma situação que se fecha",
    "sobreviver":  "aguentar até passar (o amanhecer, o socorro, a maré), sem poder vencer aquilo",
    "descobrir":   "entender o que está acontecendo: a resposta, dita ou usada na hora certa, resolve tudo",
    "provar":      "juntar as provas e apontar a resposta diante de quem precisa ouvi-la",
    "convencer":   "fazer alguém mudar de ideia: um acordo, um julgamento, um perdão, uma confissão",
    "escolher":    "uma escolha difícil, em que algo bom se perde de qualquer lado",
    "criar":       "conseguir terminar, consertar ou celebrar algo que parecia impossível",
    "declarar":    "dizer o que se sente, ou enfim ouvir, e a resposta muda a relação",
    "reconciliar": "duas pessoas que se perderam uma da outra se encontram de novo, ou aceitam que não dá",
}
# Os que são, por natureza, uma luta: "Menos combate" os tira da lista.
DE_LUTA = ("confronto", "duelo")

_AVENTURA = {
    "escreve": "Você escreve aventuras curtas de RPG de mesa, em português do Brasil.",
    "medida": "perigo: o risco que o grupo corre",
    "gente": ("herói", "heróis"),
    "quantos": {
        1: "1 quando estar só é a graça",
        2: "2 para uma dupla que depende uma da outra, uma infiltração, uma investigação discreta",
        3: "3 quando há tarefas diferentes ao mesmo tempo",
        4: "4 ou 5 para um assalto com papéis, uma expedição, defender um lugar",
    },
    "grupo": "",
    "ajustes": {},
}

MOLDES = {
    "fantasia": {
        **_AVENTURA, "nome": "Fantasia",
        "essencia": "Maravilha e descoberta: magia, criaturas e lugares com regras próprias, e gente comum no meio delas.",
        "finais": ("impedir", "salvar", "descobrir", "convencer", "escolher", "criar", "escapar", "confronto"),
    },
    "dark_fantasy": {
        **_AVENTURA, "nome": "Dark fantasy",
        "essencia": "Um mundo cruel, em que o poder tem preço e toda vitória custa alguma coisa.",
        "finais": ("escolher", "salvar", "escapar", "impedir", "descobrir", "convencer", "confronto"),
    },
    "scifi": {
        **_AVENTURA, "nome": "Ficção científica",
        "essencia": "Uma tecnologia, um lugar ou um encontro que muda o que as pessoas são. O problema tem uma lógica que "
                    "se pode entender.",
        "finais": ("impedir", "descobrir", "escapar", "salvar", "convencer", "escolher", "criar", "confronto"),
    },
    "faroeste": {
        **_AVENTURA, "nome": "Faroeste",
        "essencia": "Terra grande e lei pequena: honra, dívida, poeira e sede. A violência é rara, rápida e tem consequência.",
        "finais": ("duelo", "salvar", "escapar", "convencer", "escolher", "impedir"),
    },
    "horror": {
        **_AVENTURA, "nome": "Horror",
        "essencia": "O medo do que não se entende por inteiro. O grupo é frágil, e a coisa não se vence na força.",
        "medida": "perigo: o tamanho da tensão, do incômodo (baixo) ao desespero (alto)",
        "finais": ("escapar", "sobreviver", "salvar", "descobrir", "impedir", "escolher"),
        "quantos": {**_AVENTURA["quantos"], 1: "1 quando estar só é o que dá medo",
                    3: "3 ou mais quando alguém pode faltar na hora de contar as cabeças", 4: ""},
        "ajustes": {"mais_perigosa": "mais assustadoras: o medo cresce a cada cena e quase não há onde descansar"},
    },
    "misterio": {
        **_AVENTURA, "nome": "Mistério",
        "essencia": "Uma pergunta, pistas concretas e gente que esconde alguma coisa. Quem joga tem de poder chegar à "
                    "resposta sozinho, com o que viu. Nem todo mistério é um crime.",
        "medida": "perigo: a dificuldade do caso, do simples (baixo) ao intrincado (alto)",
        "finais": ("provar", "descobrir", "convencer", "impedir", "escolher", "salvar"),
        "quantos": {**_AVENTURA["quantos"], 1: "1 para quem investiga por conta própria",
                    2: "2 para uma dupla que pensa diferente", 4: "4 para uma equipe"},
        "ajustes": {"mais_perigosa": "mais difíceis: pistas que parecem se contradizer e mais de uma resposta possível",
                    "mais_misterio": "com mais reviravoltas: a primeira resposta que se encaixa está errada"},
    },
    "romance": {
        **_AVENTURA, "nome": "Romance",
        "escreve": "Você escreve histórias de amor curtas, jogadas como RPG de mesa, em português do Brasil.",
        "essencia": "O centro é o que duas pessoas sentem: o que uma não diz, o que as aproxima e o que as separa. O "
                    "problema de fora só serve para mexer com isso. Não há missão a cumprir contra um inimigo.",
        "medida": "perigo: aqui não é risco de vida, é o drama, ou seja, o quanto dói: do leve (baixo) ao intenso (alto)",
        "finais": ("declarar", "reconciliar", "escolher", "convencer", "criar", "descobrir"),
        "gente": ("pessoa", "pessoas"),
        "quantos": {1: "1 quando o par é alguém que ainda vai aparecer na história",
                    2: "2 para um casal, ou quase",
                    3: "3 ou 4 quando há um triângulo, ou amigos que torcem e atrapalham", 4: ""},
        "grupo": "Quem o jogador pode viver tem alguém de quem gosta, ou de quem poderia gostar: do grupo ou de fora dele. ",
        "ajustes": {"mais_perigosa": "mais intensas: há muito a perder, e o que se sente machuca",
                    "menos_combate": "mais doces: ternura, gestos pequenos, e ninguém é cruel com ninguém",
                    "mais_misterio": "com mais mistério: alguém guarda um segredo que muda o que se sente"},
    },
}


def molde(genero: str) -> dict:
    return MOLDES.get(genero, MOLDES["fantasia"])


def gente(genero: str, n: int) -> str:
    return molde(genero)["gente"][0 if n == 1 else 1]


def finais(genero: str, ajustes: list | None = None) -> tuple:
    """Como uma história deste gênero pode acabar."""
    sem_luta = "menos_combate" in (ajustes or [])
    return tuple(f for f in molde(genero)["finais"] if not (sem_luta and f in DE_LUTA))


def final_valido(genero: str, valor, ajustes: list | None = None) -> str:
    alvo = locais.norm(str(valor or ""))
    return next((f for f in finais(genero, ajustes) if f == alvo), "")


def lista_de_finais(genero: str, ajustes: list | None = None) -> str:
    return "\n".join(f"   - {f}: {FINAIS[f]};" for f in finais(genero, ajustes))


def quantos(genero: str, minimo: int) -> str:
    """O critério do tamanho do grupo, em texto."""
    return "; ".join(t for n, t in molde(genero)["quantos"].items() if n >= minimo and t)
