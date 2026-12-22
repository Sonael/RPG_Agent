"""
rapida_kits.py
O herói da missão rápida já pronto, do nível 1 ao 5: magias, caminho da classe,
incremento de atributo e as outras escolhas, para ninguém ler uma lista de magias antes da primeira
cena. O jogador troca as magias se quiser, na tela do grupo.

POR QUE NÃO É A IA QUE ESCOLHE
──────────────────────────────
Ela dava magia de outra classe, acima do nível ou em número errado, e cada
grupo sorteado custaria mais um pedido da chave do jogador. Aqui o kit é fixo,
não erra e não depende de rede.

POR QUE AS LISTAS ESTÃO ESCRITAS AQUI
─────────────────────────────────────
O campo `classes` do compêndio (rpg/dados/srd_magias.json) veio do Open5e v2,
que junta as magias de subclasse com as da classe: o paladino não tem nenhuma e
o clérigo tem as do domínio da Luz. Estas são as listas do livro, até o 3º
círculo. Ficaram de fora as que não têm uso numa história de uma noite
(Escrita Ilusória, Disco Flutuante, Boca Encantada...). O resto de cada magia
(nome, dado, alcance, teste) sai do compêndio.
"""

from __future__ import annotations

from rpg import compendio
from rpg.compendio import norm

_B, _C, _D, _F, _X, _M, _P, _R = ("bardo", "clérigo", "druida", "feiticeiro", "bruxo", "mago", "paladino", "patrulheiro")

# chave do compêndio → (classes, o que ela faz)
MAGIAS: dict[str, tuple[tuple, str]] = {
    # Truques
    "acid-splash":      ((_F, _M), "Bolha de ácido que atinge um alvo ou dois que estejam juntos."),
    "chill-touch":      ((_F, _X, _M), "Mão espectral que fere de longe e impede o alvo de se curar."),
    "dancing-lights":   ((_B, _F, _M), "Até quatro luzes flutuantes que você move pelo lugar."),
    "druidcraft":       ((_D,), "Pequenos efeitos da natureza: abrir uma flor, prever o tempo."),
    "eldritch-blast":   ((_X,), "Raio de energia contra um alvo distante. O ataque principal do bruxo."),
    "fire-bolt":        ((_F, _M), "Dardo de fogo contra um alvo distante. Incendeia objetos."),
    "guidance":         ((_C, _D), "Um aliado tocado soma 1d4 no próximo teste de atributo."),
    "light":            ((_B, _C, _F, _M), "Um objeto brilha como uma tocha por uma hora."),
    "mage-hand":        ((_B, _F, _X, _M), "Mão invisível que pega, empurra ou abre coisas a 9 metros."),
    "mending":          ((_B, _C, _D, _F, _M), "Conserta uma quebra ou um rasgo pequeno."),
    "message":          ((_B, _F, _M), "Sussurra para alguém a até 36 metros e ouve a resposta."),
    "minor-illusion":   ((_B, _F, _X, _M), "Cria um som ou a imagem parada de um objeto."),
    "poison-spray":     ((_D, _F, _X, _M), "Nuvem de veneno em quem está bem perto. Dano alto, alcance curto."),
    "prestidigitation": ((_B, _F, _X, _M), "Truques menores: acender velas, limpar, dar gosto ou cheiro."),
    "produce-flame":    ((_D,), "Chama na palma da mão, que ilumina ou é arremessada."),
    "ray-of-frost":     ((_F, _M), "Raio gelado que fere e deixa o alvo mais lento."),
    "resistance":       ((_C, _D), "Um aliado tocado soma 1d4 na próxima salvaguarda."),
    "sacred-flame":     ((_C,), "Luz sagrada que desce sobre o alvo e ignora cobertura."),
    "shillelagh":       ((_D,), "O bordão vira arma mágica e usa a Sabedoria no ataque."),
    "shocking-grasp":   ((_F, _M), "Choque pelo toque. O alvo não pode reagir quando você se afasta."),
    "spare-the-dying":  ((_C,), "Estabiliza com um toque quem está à beira da morte."),
    "thaumaturgy":      ((_C,), "Sinais do divino: voz trovejante, chão que treme, portas que batem."),
    "true-strike":      ((_B, _F, _X, _M), "Estuda a defesa do alvo e ataca com vantagem no turno seguinte."),
    "vicious-mockery":  ((_B,), "Um insulto que fere a mente e atrapalha o próximo ataque do alvo."),
    # 1º círculo
    "alarm":                       ((_M, _R), "Avisa você quando alguém entra no lugar protegido."),
    "animal-friendship":           ((_B, _D, _R), "Convence um animal de que você não quer lhe fazer mal."),
    "bane":                        ((_B, _C), "Até três inimigos subtraem 1d4 de ataques e salvaguardas."),
    "bless":                       ((_C, _P), "Até três aliados somam 1d4 em ataques e salvaguardas."),
    "burning-hands":               ((_F, _M), "Leque de fogo que atinge todos à sua frente."),
    "charm-person":                ((_B, _D, _F, _X, _M), "Uma pessoa passa a ver você como um amigo por uma hora."),
    "color-spray":                 ((_F, _M), "Clarão de cores que cega os inimigos mais fracos."),
    "command":                     ((_C, _P), "Uma ordem de uma palavra que o alvo cumpre: caia, fuja, largue."),
    "comprehend-languages":        ((_B, _F, _X, _M), "Entende qualquer idioma, falado ou escrito, por uma hora."),
    "create-or-destroy-water":     ((_C, _D), "Cria água limpa, ou faz sumir a água e a névoa de uma área."),
    "cure-wounds":                 ((_B, _C, _D, _P, _R), "Cura uma criatura com um toque."),
    "detect-evil-and-good":        ((_C, _P), "Sente mortos-vivos, demônios, fadas e celestiais por perto."),
    "detect-magic":                ((_B, _C, _D, _F, _M, _P, _R), "Sente e enxerga a magia que existe a 9 metros."),
    "detect-poison-and-disease":   ((_C, _D, _P, _R), "Sente venenos e doenças por perto e diz quais são."),
    "disguise-self":               ((_B, _F, _M), "Muda a própria aparência, com as roupas, por uma hora."),
    "divine-favor":                ((_P,), "Sua arma causa 1d4 de dano radiante a mais."),
    "entangle":                    ((_D,), "Raízes e trepadeiras prendem quem está numa área."),
    "expeditious-retreat":         ((_F, _X, _M), "Corre de novo em todo turno, como ação bônus."),
    "faerie-fire":                 ((_B, _D), "Contorna os inimigos de luz: os ataques contra eles têm vantagem."),
    "false-life":                  ((_F, _M), "Ganha pontos de vida temporários."),
    "feather-fall":                ((_B, _F, _M), "Até cinco pessoas caem devagar e não se ferem. Usada na hora da queda."),
    "find-familiar":               ((_M,), "Chama um espírito em forma de animal que obedece e espia por você."),
    "fog-cloud":                   ((_D, _F, _M, _R), "Névoa espessa que esconde todos dentro dela."),
    "goodberry":                   ((_D, _R), "Dez frutos que curam 1 ponto de vida cada um e alimentam."),
    "grease":                      ((_M,), "O chão fica escorregadio e derruba quem passa."),
    "guiding-bolt":                ((_C,), "Raio de luz com dano alto. O próximo ataque no alvo tem vantagem."),
    "healing-word":                ((_B, _C, _D), "Cura um aliado de longe, sem gastar a ação."),
    "hellish-rebuke":              ((_X,), "Envolve em chamas quem acabou de ferir você."),
    "heroism":                     ((_B, _P), "Um aliado não sente medo e ganha vida temporária a cada turno."),
    "hideous-laughter":            ((_B, _M), "O alvo cai no chão rindo e não consegue se levantar."),
    "hunters-mark":                ((_R,), "Marca uma presa: você a rastreia melhor e causa 1d6 a mais nela."),
    "identify":                    ((_B, _M), "Descobre o que um objeto mágico faz e como se usa."),
    "inflict-wounds":              ((_C,), "Um toque que causa muito dano necrótico."),
    "jump":                        ((_D, _F, _M, _R), "Quem você toca salta três vezes mais longe."),
    "longstrider":                 ((_B, _D, _M, _R), "Quem você toca anda 3 metros a mais por uma hora."),
    "mage-armor":                  ((_F, _M), "Proteção invisível para quem não usa armadura: CA 13 mais Destreza."),
    "magic-missile":               ((_F, _M), "Três dardos de energia que nunca erram."),
    "protection-from-evil-and-good": ((_C, _X, _M, _P), "Protege alguém de mortos-vivos, demônios, fadas e outros seres assim."),
    "purify-food-and-drink":       ((_C, _D, _P), "Tira veneno e doença da comida e da bebida."),
    "sanctuary":                   ((_C,), "Os inimigos têm dificuldade de atacar quem você protege."),
    "shield":                      ((_F, _M), "Escudo instantâneo: CA +5 até o seu próximo turno."),
    "shield-of-faith":             ((_C, _P), "Um aliado ganha CA +2 por até dez minutos."),
    "silent-image":                ((_B, _F, _M), "Uma imagem que se mexe, sem som nem cheiro."),
    "sleep":                       ((_B, _F, _M), "Faz dormir os mais fracos de uma área, sem teste."),
    "speak-with-animals":          ((_B, _D, _R), "Conversa com os animais por dez minutos."),
    "thunderwave":                 ((_B, _D, _F, _M), "Onda de trovão que fere e empurra quem está perto. Faz barulho."),
    "unseen-servant":              ((_B, _X, _M), "Um ajudante invisível que faz tarefas simples."),
    # 2º círculo
    "acid-arrow":                ((_M,), "Flecha de ácido que fere agora e de novo no turno seguinte."),
    "aid":                       ((_C, _P), "Três aliados ganham 5 pontos de vida a mais por oito horas."),
    "alter-self":                ((_F, _M), "Muda o próprio corpo: guelras, outro rosto ou garras."),
    "animal-messenger":          ((_B, _D, _R), "Um animal pequeno leva um recado seu para alguém."),
    "augury":                    ((_C,), "Pergunta aos deuses se uma ação próxima vai dar bem ou mal."),
    "barkskin":                  ((_D, _R), "A pele vira casca: a CA de quem você toca não fica abaixo de 16."),
    "blindnessdeafness":         ((_B, _C, _F, _M), "Deixa um inimigo cego ou surdo."),
    "blur":                      ((_F, _M), "Seu corpo fica borrado e os ataques contra você têm desvantagem."),
    "calm-emotions":             ((_B, _C), "Acalma uma multidão, ou tira o medo e o encanto de aliados."),
    "darkness":                  ((_F, _X, _M), "Escuridão mágica que nem quem vê no escuro atravessa."),
    "darkvision":                ((_D, _F, _M, _R), "Quem você toca enxerga no escuro por oito horas."),
    "detect-thoughts":           ((_B, _F, _M), "Lê os pensamentos de quem está por perto."),
    "enhance-ability":           ((_B, _C, _D, _F), "Um aliado tem vantagem nos testes de um atributo."),
    "enlargereduce":             ((_F, _M), "Dobra ou reduz à metade o tamanho de alguém ou de algo."),
    "enthrall":                  ((_B, _X), "Prende a atenção de todos na sua fala, e não no resto."),
    "find-traps":                ((_C, _D, _R), "Sente se há armadilhas à vista, mas não onde estão."),
    "flame-blade":               ((_D,), "Uma lâmina de fogo na mão, que ataca todo turno."),
    "flaming-sphere":            ((_D, _M), "Bola de fogo que você rola pelo campo a cada turno."),
    "gust-of-wind":              ((_D, _F, _M), "Vento forte em linha que empurra e apaga chamas."),
    "heat-metal":                ((_B, _D), "Deixa em brasa a arma ou a armadura do inimigo."),
    "hold-person":               ((_B, _C, _D, _F, _X, _M), "Paralisa uma pessoa. Golpes de perto viram críticos."),
    "invisibility":              ((_B, _F, _X, _M), "Alguém fica invisível até atacar ou conjurar."),
    "knock":                     ((_B, _F, _M), "Abre qualquer porta ou baú trancado. Faz barulho."),
    "lesser-restoration":        ((_B, _C, _D, _P, _R), "Cura doença, veneno, cegueira, surdez ou paralisia."),
    "levitate":                  ((_F, _M), "Ergue alguém ou algo no ar, a até 6 metros."),
    "locate-animals-or-plants":  ((_B, _D, _R), "Sabe onde está o animal ou a planta que você procura."),
    "locate-object":             ((_B, _C, _D, _M, _P, _R), "Sente a direção de um objeto que você conhece."),
    "magic-weapon":              ((_M, _P), "Uma arma comum fica mágica, com +1 no ataque e no dano."),
    "mirror-image":              ((_F, _X, _M), "Três cópias suas confundem os ataques."),
    "misty-step":                ((_F, _X, _M), "Some e aparece a até 9 metros, sem gastar a ação."),
    "moonbeam":                  ((_D,), "Um feixe de luz da lua que queima quem está nele. Você o move."),
    "pass-without-trace":        ((_D, _R), "O grupo inteiro soma 10 em Furtividade e não deixa rastro."),
    "prayer-of-healing":         ((_C,), "Cura até seis aliados depois da luta. Leva dez minutos."),
    "protection-from-poison":    ((_C, _D, _P, _R), "Corta um veneno e protege contra os próximos."),
    "ray-of-enfeeblement":       ((_X, _M), "O alvo causa metade do dano com armas de Força."),
    "rope-trick":                ((_M,), "Uma corda leva a um esconderijo fora do mundo por uma hora."),
    "scorching-ray":             ((_F, _M), "Três raios de fogo, no mesmo alvo ou em alvos diferentes."),
    "see-invisibility":          ((_B, _F, _M), "Enxerga o que está invisível por uma hora."),
    "shatter":                   ((_B, _F, _X, _M), "Estrondo que fere uma área e quebra pedra e vidro."),
    "silence":                   ((_B, _C, _R), "Uma área sem som nenhum. Ali não se conjura com palavras."),
    "spider-climb":              ((_F, _X, _M), "Quem você toca anda por paredes e tetos."),
    "spike-growth":              ((_D, _R), "O chão se enche de espinhos que ferem a cada passo."),
    "spiritual-weapon":          ((_C,), "Uma arma de luz que luta ao seu lado sem gastar a sua ação."),
    "suggestion":                ((_B, _F, _X, _M), "Convence alguém a fazer algo que pareça razoável."),
    "warding-bond":              ((_C,), "Protege um aliado e divide com ele o dano que ele sofrer."),
    "web":                       ((_F, _M), "Teias que prendem quem está numa área."),
    "zone-of-truth":             ((_B, _C, _P), "Ninguém consegue mentir dentro do círculo."),
    # 3º círculo
    "animate-dead":              ((_C, _M), "Ergue um cadáver ou um esqueleto que obedece a você."),
    "beacon-of-hope":            ((_C,), "Os aliados recebem sempre o máximo de cada cura."),
    "bestow-curse":              ((_B, _C, _M), "Amaldiçoa com um toque: o alvo fica pior no que você escolher."),
    "blink":                     ((_F, _M), "Você some do mundo em alguns turnos e volta no seguinte."),
    "call-lightning":            ((_D,), "Uma nuvem de tempestade de onde você puxa um raio por turno."),
    "clairvoyance":              ((_B, _C, _F, _M), "Vê ou ouve um lugar distante que você conhece."),
    "conjure-animals":           ((_D,), "Chama espíritos em forma de animais, que lutam ao seu lado."),
    "counterspell":              ((_F, _X, _M), "Interrompe a magia de outra pessoa enquanto ela conjura."),
    "daylight":                  ((_C, _D, _F), "Luz forte como a do dia numa área grande."),
    "dispel-magic":              ((_B, _C, _D, _F, _X, _M), "Desfaz a magia que está sobre alguém, um objeto ou um lugar."),
    "fear":                      ((_B, _F, _X, _M), "Quem está à sua frente larga o que tem nas mãos e foge."),
    "fireball":                  ((_F, _M), "Explosão de fogo com dano alto em todos de uma área."),
    "fly":                       ((_F, _X, _M), "Quem você toca voa por dez minutos."),
    "gaseous-form":              ((_F, _X, _M), "Quem você toca vira névoa e passa por qualquer fresta."),
    "haste":                     ((_F, _M), "Um aliado age mais: velocidade em dobro, CA +2 e uma ação a mais."),
    "hypnotic-pattern":          ((_B, _F, _X, _M), "Um desenho de cores que deixa um grupo inteiro parado, olhando."),
    "lightning-bolt":            ((_F, _M), "Raio em linha com dano alto em todos no caminho."),
    "magic-circle":              ((_C, _X, _M), "Um círculo que mortos-vivos, demônios e fadas não atravessam."),
    "major-image":               ((_B, _F, _X, _M), "Uma ilusão grande, com som, cheiro e temperatura."),
    "mass-healing-word":         ((_C,), "Cura até seis aliados de longe, sem gastar a ação."),
    "nondetection":              ((_B, _M), "Esconde alguém ou algo de toda magia de adivinhação."),
    "plant-growth":              ((_B, _D), "As plantas crescem de repente e quase ninguém passa por elas."),
    "protection-from-energy":    ((_C, _D, _F, _M), "Alguém resiste a um tipo de dano: fogo, frio, raio, ácido ou trovão."),
    "remove-curse":              ((_C, _X, _M), "Acaba com as maldições de uma pessoa ou de um objeto."),
    "revivify":                  ((_C,), "Traz de volta à vida quem morreu há menos de um minuto."),
    "sending":                   ((_B, _C, _M), "Manda um recado curto a qualquer distância e ouve a resposta."),
    "sleet-storm":               ((_D, _F, _M), "Granizo que cega, derruba e atrapalha quem conjura numa área."),
    "slow":                      ((_F, _M), "Até seis inimigos ficam lentos e fazem menos em cada turno."),
    "speak-with-dead":           ((_B, _C), "Faz cinco perguntas a um cadáver."),
    "speak-with-plants":         ((_B, _D), "Conversa com as plantas e pede que abram ou fechem caminho."),
    "spirit-guardians":          ((_C,), "Espíritos giram à sua volta e ferem quem chega perto."),
    "stinking-cloud":            ((_B, _F, _M), "Gás que faz quem está na área perder a ação, de tão enjoado."),
    "tongues":                   ((_B, _C, _F, _X, _M), "Alguém entende e fala qualquer idioma por uma hora."),
    "vampiric-touch":            ((_X, _M), "Um toque que fere e cura você com metade do dano."),
    "water-breathing":           ((_D, _F, _M), "Até dez pessoas respiram debaixo d'água por um dia."),
    "water-walk":                ((_C, _D, _F), "Até dez pessoas andam sobre a água como se fosse chão."),
    "wind-wall":                 ((_D,), "Uma parede de vento que desvia flechas e segura gases."),
}

# Um pouco de cada coisa: ataque, proteção ou cura, e algo para usar fora da luta.
KIT: dict[str, tuple] = {
    "mago":        ("fire-bolt", "light", "mage-hand",
                    "magic-missile", "shield", "mage-armor", "sleep", "burning-hands", "detect-magic",
                    "misty-step", "scorching-ray", "web", "invisibility"),
    "feiticeiro":  ("fire-bolt", "ray-of-frost", "light", "minor-illusion",
                    "magic-missile", "shield", "scorching-ray", "misty-step"),
    "bruxo":       ("eldritch-blast", "minor-illusion", "hellish-rebuke", "charm-person", "hold-person", "misty-step"),
    "clérigo":     ("sacred-flame", "guidance", "light",
                    "cure-wounds", "healing-word", "guiding-bolt", "bless", "spiritual-weapon"),
    "druida":      ("produce-flame", "guidance", "cure-wounds", "entangle", "faerie-fire", "moonbeam", "pass-without-trace"),
    "bardo":       ("vicious-mockery", "minor-illusion",
                    "healing-word", "sleep", "faerie-fire", "hideous-laughter", "shatter", "invisibility"),
    "paladino":    ("cure-wounds", "bless", "shield-of-faith"),
    "patrulheiro": ("hunters-mark", "cure-wounds", "fog-cloud"),
}

# O kit acima é o do nível 3. Acima dele, as do círculo novo entram primeiro
# (ALTAS); onde ainda falta, em qualquer nível, completa-se por aqui (RESERVA).
ALTAS: dict[str, tuple] = {
    "mago": ("fireball", "counterspell"), "feiticeiro": ("fireball", "haste"), "bruxo": ("hypnotic-pattern", "fly"),
    "clérigo": ("spirit-guardians", "revivify"), "druida": ("call-lightning", "conjure-animals"),
    "bardo": ("hypnotic-pattern", "dispel-magic"), "paladino": ("aid",), "patrulheiro": ("pass-without-trace",),
}
RESERVA: dict[str, tuple] = {
    "mago":        ("minor-illusion", "grease", "find-familiar", "mirror-image", "suggestion"),
    "feiticeiro":  ("mage-hand", "sleep", "mirror-image"),
    "bruxo":       ("mage-hand", "expeditious-retreat", "invisibility"),
    "clérigo":     ("thaumaturgy", "hold-person", "shield-of-faith"),
    "druida":      ("resistance", "goodberry", "barkskin"),
    "bardo":       ("light", "charm-person", "suggestion"),
    "paladino":    ("command",),
    "patrulheiro": ("goodberry",),
}

# O caminho da classe e as outras escolhas. O que não está aqui, e aparecer
# pendente na ficha, recebe a primeira opção da lista (terminar_ficha).
ESCOLHAS: dict[str, tuple] = {
    "Caminho Primitivo": ("Berserker",),
    "Arquétipo Marcial": ("Campeão",),
    "Juramento Sagrado": ("Devoção",),
    "Arquétipo do Patrulheiro": ("Caçador",),
    "Colégio Bárdico": ("Saber",),
    "Domínio Divino": ("Vida",),
    "Círculo Druídico": ("Lua",),
    "Tradição Monástica": ("Mão Aberta",),
    "Arquétipo de Ladrão": ("Ladrão",),
    "Tradição Arcana": ("Evocação",),
    "Origem de Feiticeiro": ("Linhagem Dracônica",),
    "Patrono Sobrenatural": ("Senhor Lich",),
    "Bênção do Pacto": ("Pacto do Tomo",),
    "Especialização": ("Furtividade", "Prestidigitação", "Persuasão", "Atuação", "Percepção"),
    "Especialização Adicional": ("Percepção", "Investigação", "Persuasão", "Acrobacia"),
    "Saber Estudante (Bardo)": ("Percepção", "Furtividade", "Investigação", "Arcana"),
    "Espírito Selvagem (Totem)": ("Urso",),
    "Presa do Caçador": ("Matador de Colossos",),
    "Tática Defensiva": ("Defesa contra Múltiplos Ataques",),
    "Ataque Múltiplo": ("Saraivada",),
    "Estilo de Combate Adicional": ("Defesa", "Duelo"),
    "Invocações Sobrenaturais": ("Agonizing Blast", "Devil's Sight"),
    "Metamagia": ("Gêmea", "Empoderada"),
    "Metamagia Adicional": ("Acelerada",),
    "Inimigo Favorecido": ("Humanoides",),
    "Explorador Natural": ("Floresta",),
}
# O estilo segue as armas que o kit da classe põe nas mãos.
ESTILO = {"guerreiro": "Duelo", "patrulheiro": "Combate com Duas Armas"}

CAMINHO = {
    "bárbaro": "Caminho do Berserker", "guerreiro": "Campeão", "paladino": "Juramento da Devoção",
    "patrulheiro": "Caçador", "bardo": "Colégio do Saber", "clérigo": "Domínio da Vida",
    "druida": "Círculo da Lua", "monge": "Caminho da Mão Aberta", "ladino": "Ladrão",
    "mago": "Escola de Evocação", "feiticeiro": "Linhagem Dracônica", "bruxo": "Pacto do Tomo",
}
# Em que nível a classe toma o caminho; as outras, no 3.
_NIVEL_DO_CAMINHO = {"clérigo": 1, "feiticeiro": 1, "druida": 2, "mago": 2}


def caminho(classe: str, nivel: int) -> str:
    """O caminho da classe neste nível, ou "" se ela ainda não o tomou."""
    nome = next((k for k in CAMINHO if norm(k) == norm(classe)), "")
    if nome == "bruxo" and nivel < 3:
        return "Patrono: Senhor Lich"
    return CAMINHO[nome] if nome and nivel >= _NIVEL_DO_CAMINHO.get(nome, 3) else ""


# ---------------------------------------------------------------------------
# As magias do herói, antes de a ficha existir
# ---------------------------------------------------------------------------

def limite(classe: str, nivel: int) -> dict:
    """{"truques": n, "magias": n}; zeros para quem não conjura."""
    from rpg import tools_dnd
    return tools_dnd._limite_de_magias({"classe": classe, "nivel": nivel}) or {"truques": 0, "magias": 0}


def _circulo(chave: str) -> int:
    return compendio.magias()[chave]["nivel"]


def catalogo(classe: str, nivel: int) -> list[str]:
    """As chaves que a classe pode ter neste nível, dos truques para cima."""
    from rpg import tools_dnd
    teto = tools_dnd._nivel_maximo_de_magia({"classe": classe, "nivel": nivel})
    alvo = norm(classe)
    return sorted((k for k, (classes, _) in MAGIAS.items()
                   if any(norm(c) == alvo for c in classes) and _circulo(k) <= teto),
                  key=lambda k: (_circulo(k), norm(compendio.magias()[k]["nome"])))


def padrao(classe: str, nivel: int) -> list[str]:
    """As magias que o herói já traz: a cota exata do nível, dos truques para cima."""
    dela = next((k for k in KIT if norm(k) == norm(classe)), "")
    if not dela:
        return []
    pode, cota = catalogo(dela, nivel), limite(dela, nivel)
    fila = [k for k in dict.fromkeys(ALTAS[dela] + KIT[dela] + RESERVA[dela] + tuple(pode)) if k in set(pode)]
    return ([k for k in fila if _circulo(k) == 0][:cota["truques"]]
            + sorted([k for k in fila if _circulo(k) > 0][:cota["magias"]], key=_circulo))


def conferir(classe: str, nivel: int, chaves) -> str:
    """"" se a escolha serve; senão, o que está errado, para o jogador ler."""
    pode, cota = set(catalogo(classe, nivel)), limite(classe, nivel)
    if not isinstance(chaves, list) or any(not isinstance(k, str) or k not in pode for k in chaves):
        return f"Há uma magia que não é de {classe} neste nível."
    if len(set(chaves)) != len(chaves):
        return "A mesma magia foi escolhida duas vezes."
    for nome, n, total in (("truques", sum(1 for k in chaves if _circulo(k) == 0), cota["truques"]),
                           ("magias", sum(1 for k in chaves if _circulo(k) > 0), cota["magias"])):
        if n != total:
            return f"Escolha {total} {nome}: agora são {n}."
    return ""


def para_a_tela(chave: str) -> dict:
    m = compendio.magias()[chave]
    return {"id": chave, "nome": m["nome"], "circulo": m["nivel"], "texto": MAGIAS[chave][1],
            "dado": m.get("dado") or "", "concentracao": bool(m.get("concentracao"))}


# ---------------------------------------------------------------------------
# Na ficha
# ---------------------------------------------------------------------------

def _entrada(chave: str) -> dict:
    """A magia no formato que learn_spell grava na ficha."""
    from rpg import tools_dnd
    m = compendio.magias()[chave]
    marcas = (" (ritual)" if m.get("ritual") else "") + (" (concentração)" if m.get("concentracao") else "")
    return {"nome": m["nome"], "descricao": f"[{m['escola'].capitalize()}{marcas}] {MAGIAS[chave][1]}",
            "custo_mana": tools_dnd.SPELL_MANA_COST[m["nivel"]], "dado": m.get("dado") or "",
            "alcance": m.get("alcance") or "", "nivel_magia": m["nivel"], "nome_srd": m["nome_srd"],
            "concentracao": bool(m.get("concentracao")),
            **({"salvaguarda": m["salvaguarda"]} if m.get("salvaguarda") else {})}


def terminar_ficha(char: dict, chaves: list[str] | None = None) -> None:
    """
    Deixa a ficha recém-criada sem nada por escolher: troca as magias iniciais
    (as de nível 1) pelas do kit, faz as escolhas da classe, aplica o incremento
    de atributo do nível 4 no principal da classe e alivia a mochila.
    """
    from rpg import rapida, tools_dnd as td
    classe = char["sheet"].get("classe", "")
    chaves = padrao(classe, int(char["sheet"].get("nivel", 1) or 1)) if chaves is None else chaves
    iniciais = {h["nome"] for h in next((v for k, v in td.DEFAULT_SPELLS_BY_CLASS.items() if norm(k) == norm(classe)), [])}
    # Sem magia nenhuma também: o paladino do nível 1 ainda não conjura.
    if iniciais:
        char["habilidades"] = [h for h in char["habilidades"] if h.get("nome") not in iniciais] + [_entrada(k) for k in chaves]
    char["sheet"].setdefault("asi_pontos_gastos", 0)
    for atributo in next((v for k, v in rapida._PRIORIDADE.items() if norm(k) == norm(classe)), ()):
        for _ in range(td._asi_pontos_pendentes(char["sheet"])):
            if td.apply_asi(char["name"], atributo, 1).startswith("Erro"):
                break
    # Uma escolha pode abrir outra (o arquétipo que dá manobras).
    for _ in range(12):
        pendente = next((p for p in td._escolhas_pendentes(char) if p["tipo"] != "asi"), None)
        if not pendente:
            break
        opcoes = [o["nome"] for o in pendente["opcoes"]]
        quero = ESCOLHAS.get(pendente["feature"], ())
        if pendente["feature"] == "Estilo de Combate":
            quero = (next((v for k, v in ESTILO.items() if norm(k) == norm(classe)), ""),)
        escolha = next((o for o in quero if o in opcoes), opcoes[0] if opcoes else None)
        if escolha is None or td.set_feature_choice(char["name"], pendente["feature"], escolha).startswith("Erro"):
            break
    _aliviar(char)


def _aliviar(char: dict) -> None:
    """
    Tira da mochila o que a missão curta dispensa, até o herói não estar mais
    sobrecarregado: primeiro os pacotes de viagem, depois o mais pesado, uma
    unidade por vez. O que ele veste, as poções e o foco ficam.
    """
    from rpg import tools_dnd as td
    vestido = {norm(v) for v in (char["sheet"].get("equipamentos") or {}).values() if v}
    while td._estado_de_carga(char)[0] != "livre":
        soltos = [i for i in char["inventario"] if norm(i["nome"]) not in vestido and td._peso_do_item(i)
                  and not any(p in norm(i["nome"]) for p in ("pocao", "simbolo", "componentes", "grimorio"))]
        if not soltos:
            return
        sai = max(soltos, key=lambda i: ("pacote" in norm(i["nome"]), td._peso_do_item(i)))
        sai["qtd"] = int(sai.get("qtd", 1) or 1) - 1
        if sai["qtd"] > 0:
            continue
        char["inventario"].remove(sai)
        # Virotes sem besta não servem a ninguém.
        municao = "virote" if "besta" in norm(sai["nome"]) else "flecha" if "arco" in norm(sai["nome"]) else ""
        if municao:
            char["inventario"] = [i for i in char["inventario"] if municao not in norm(i["nome"])]


def resumo_para_o_mestre(char: dict) -> str:
    """Uma linha por herói: o que ele sabe fazer, para a narração não inventar."""
    from rpg import tools_dnd as td
    s = char.get("sheet") or {}
    if not s:
        return ""
    magias = td._magias_da_ficha(char)
    truques = [h["nome"] for h in magias if td._nivel_da_magia(h) == 0]
    outras = [h["nome"] for h in magias if td._nivel_da_magia(h) > 0]
    dele = caminho(s.get("classe", ""), int(s.get("nivel", 1) or 1))
    equip = s.get("equipamentos") or {}
    empunha = ", ".join(str(equip[k]) for k in ("arma_principal", "arma_secundaria", "escudo") if equip.get(k))
    return (f"{char['name']} ({s.get('classe', '')} nível {s.get('nivel', 1)}{', ' + dele if dele else ''})"
            + (f"; empunha {empunha}" if empunha else "")
            + (f"; truques: {', '.join(truques)}" if truques else "")
            + (f"; magias: {', '.join(outras)}" if outras else "" if truques else "; não conjura"))
