[Documentação](../README.md)

# Gênero e regras

Uma campanha tem dois campos independentes:

- **Gênero** (`campaign_type`) — o tom do mundo: `fantasia`, `dark_fantasy`,
  `romance`, `horror`, `misterio`, `scifi`, `faroeste`.
- **Regras** (`dnd_mode`) — com D&D 5e ligado, a campanha tem fichas, combate
  tático, loja, grimório e as demais telas de regra; sem, a narrativa é livre,
  com memória estruturada.

As regras de D&D valem em fantasia, dark fantasy, horror e mistério
(`memory.GENEROS_COM_REGRAS`). O D&D 5e não é um sistema genérico: o catálogo
é de fantasia medieval (espada longa, bola de fogo, peça de ouro, guerreiro e
mago), e serve ao horror gótico e ao mistério num mundo de fantasia. Romance,
sci-fi e faroeste são sempre narrativos: numa nave ou num saloon a loja de
espadas e o grimório não fecham, e num romance o combate tático atrapalha.
`regras_e_genero` desliga as regras nesses gêneros em toda campanha criada,
editada ou carregada; no menu, o seletor de regras trava em "Narrativa livre"
com uma dica do porquê, e a caixa da importação também. O romance dentro de
uma aventura continua possível: fantasia ou dark fantasy com D&D, e as cenas
românticas narradas no registro do gênero (abaixo).

Antes, `dnd` era um valor de `campaign_type`, no mesmo seletor dos gêneros.
Quem escolhia D&D ganhava uma instrução quase toda mecânica, sem direção de
atmosfera nenhuma; quem escolhia um gênero perdia o motor. `memory.regras_e_genero`
converte o formato antigo (`campaign_type: "dnd"` vira `fantasia` com as
regras ligadas) e roda em toda campanha carregada, em toda campanha criada ou
editada pelo menu e na geração de lore.

## A instrução do mestre é composta

`agent.instrucao_da_campanha(genero, dnd_mode)` junta quatro blocos:

1. **O gênero** — o tom, de `_STYLE_INSTRUCTIONS`.
2. **O tom vale para toda cena** — combate, romance, investigação, viagem,
   descanso. Uma cena íntima numa campanha sombria é íntima *e* sombria: o
   afeto acontece apesar do mundo, e o mundo continua lá. Sem isto, cada
   gênero só sabia narrar o próprio tipo de cena.
3. **Como narrar cada tipo de cena neste gênero** — `_CENAS_POR_GENERO`:
   combate, romance e intimidade, investigação, viagem e exploração, conversa
   e negociação, descanso e pausa, perda e luto, cada um com uma orientação
   própria do gênero. O mestre identifica o tipo da cena (às vezes mais de
   um: um romance durante uma viagem) e combina as orientações. O romance no
   horror não é o romance do gênero romance com um monstro ao lado: "amor
   sob ameaça", o afeto é o que se tem a perder. Só a tabela do gênero da
   campanha entra na instrução.
4. **As regras de D&D**, quando ligadas — e elas avisam que não mudam o tom:
   as regras dizem o que acontece, o gênero diz como isso é contado.

`create_agent` recebe os dois campos. Ele fazia `dnd_mode = (campaign_type ==
"dnd")`, o que desligaria o motor de uma campanha de horror com fichas assim
que ela fosse aberta.

| Gênero | Rótulo do grupo | Foco da instrução |
|---|---|---|
| `fantasia` | Grupo de Aventureiros | Aventura ampla, mundo rico, magia narrativa |
| `dark_fantasy` | Companhia | Mundo que fere, poder com custo, moral cinzenta, violência com peso |
| `romance` | Pessoas Próximas | Emoções, diálogo, subtexto, relações (afeto e confiança) |
| `horror` | Sobreviventes | Tensão, ritmo lento, vulnerabilidade real, trauma |
| `misterio` | Aliados | Pistas, dedução, suspeitos com álibis |
| `scifi` | Tripulação | Tech consistente, dilemas morais, facções |
| `faroeste` | Comparsas | Reputação, duelo, lei frágil |

Com as regras ligadas, o rótulo de papel vira "Classe" e o nome ganha "· D&D"
(`get_campaign_config(genero, dnd_mode)`).

No menu, o wizard e o editor têm os dois seletores, e a importação tem as
abas de gênero e uma caixa de regras. Os campos de um personagem seguem a
REGRA: com D&D, ficha; sem, os campos do gênero (o dark fantasy usa os do
fantasia, com outro nome — o que muda é o tom, e o tom é do mestre).

## Cada gênero dá nome às telas

A barra lateral dizia "Grupo" e "Missões" num romance. `CAMPAIGN_CONFIGS[g]["telas"]`
tem o nome do grupo, das missões e do mapa em cada gênero, e a barra (atalhos
e barra inferior do celular), os títulos das telas de missões e do mapa e o
filtro do grupo no índice de personagens usam esses nomes (`nomeDaTela` em
`utils.js`). `/api/memory` passou a mandar a configuração com as regras
(`server._config_da_campanha`); antes o rótulo perdia o "· D&D".

| Gênero | Grupo | Missões | Mapa |
|---|---|---|---|
| `fantasia` | Grupo | Missões | Mapa |
| `dark_fantasy` | Companhia | Missões | Mapa |
| `romance` | **Relações** (abre a tela de relações) | Tramas | Lugares |
| `horror` | Sobreviventes | Objetivos | Mapa |
| `misterio` | Aliados | Casos | Mapa |
| `scifi` | Tripulação | Contratos | Mapa |
| `faroeste` | Comparsas | Serviços | Mapa |

## O mundo da fantasia (`rpg/mundo.py` e vizinhos, `GET /api/mundo`)

Antes a fantasia era o D&D: sem as regras, sobravam o tom e as telas
genéricas; com elas, o jogo media muito bem o herói e quase nada do mundo em
volta dele. Agora a fantasia e o dark fantasy, com e sem D&D, têm a tela
**"O Mundo"** (atalho "Mundo" na barra), com cinco abas:

- **Renome** (`faccoes.py`): a fama do grupo (0 a 100: desconhecidos, falados
  na região, conhecidos no reino, famosos, lendários); as **facções** —
  reinos, guildas, ordens, cidades, cultos — com reputação de -100 a +100
  (inimigos declarados até heróis da causa) e o porquê; e os **títulos**
  ("O Juramentado"), com o feito e o que mudam. Facção que o grupo não
  conhece fica só com o mestre.
- **Companheiros** (`lacos.py`): a **lealdade** de cada um (-100 à beira de
  partir, +100 até o fim; diferente da atitude: é se ele fica quando custar
  caro), o **objetivo** e o **arco** pessoal em passos, que o mestre avança e
  fecha (cumprido, falhou, abandonado). A lealdade mais baixa vem primeiro.
- **Lendas** (`lendas.py`): profecias, artefatos perdidos, mistérios e ruínas,
  com a **verdade** só para o mestre; o grupo junta **fragmentos** (o que
  ouviu, leu, viu, e de quem) até a história resolver. Lenda nunca ouvida não
  aparece.
- **Bestiário** (`bestiario.py`): cada criatura com encontros, derrotas, o que
  se sabe e as **fraquezas** descobertas. A luta escreve a página sozinha: antes
  dependia de o Mestre chamar `registrar_criatura`, e uma partida inteira contra
  goblins o deixou vazio. `comecou_a_luta` conta um encontro por espécie ("Goblin
  Batedor 1" e "2" são a mesma) e `acabou_a_luta` conta os derrotados e anota com o
  que lutam, a que resistem e o que dói mais, só do que o grupo viu. O Mestre
  completa a descrição e não conta de novo. Gente da história (humanoide com nome
  próprio, o vilão do roteiro) não vira página. Campanha antiga ganha as páginas das
  lutas já feitas (`das_lutas_antigas`).
- **Mudanças** (`mudancas.py`): como os lugares mudaram pelo que o grupo fez
  ("a vila prosperou, porque os bandidos foram expulsos"). Aparecem também na
  ficha do local ("Como este lugar mudou") e no mapa (selo "mudou").

A ficha do companheiro mostra o laço (lealdade, objetivo, arco) e os títulos
dele. O mestre tem 13 ferramentas (`ajustar_renome`, `ajustar_reputacao`,
`conceder_titulo`, `registrar_mudanca`, `ajustar_lealdade`, `definir_arco`,
`avancar_arco`, `registrar_lenda`, `revelar_fragmento`, `resolver_lenda`,
`registrar_criatura`, `anotar_criatura`, `ver_mundo`), só na fantasia e no
dark fantasy (`toolsets.FERRAMENTAS_SO_DA_FANTASIA`); a instrução ensina
quando usá-las, e o bloco de cena de cada turno traz o renome, as facções
(inclusive as desconhecidas), os títulos, as mudanças do lugar atual, os
laços, as lendas em aberto com a verdade e as fraquezas conhecidas. A
importação guarda renome, facções, títulos, lendas e bestiário.

`test_mundo.py` (20) e `test_mundo_navegador.py` (4).

`test_genero_e_regras.py` (27), `test_genero_e_regras_navegador.py` (10),
`test_segredos.py` (18),
`test_relacoes.py` (28) e `test_relacoes_navegador.py` (21).
