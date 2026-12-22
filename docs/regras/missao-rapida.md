[Documentação](../README.md)

# Missão rápida

A campanha comum só acaba quando o jogador quer. A missão rápida é uma história
com começo, meio e fim: a IA escreve o roteiro antes. Cumprida a missão, o jogador
ainda conversa com quem a pediu, e encerra quando quiser.

## Da escolha ao jogo

1. **Sortear** (`POST /api/rapida/sortear`): três missões, cada uma só com
   título, gancho, perigo e quantos heróis pede. É o pedido pequeno, para sortear de novo ser rápido.
   Dá para guardar uma e trocar as outras, trocar só uma, pedir "mais leve" ou
   "mais mistério", escrever uma ideia e trazer de volta uma já vista. O pedido
   leva os títulos já vistos, para a IA não os repetir. A missão jogada sai da
   mesa e deixa o lugar vago à vista, com "Sortear mais uma"; "Sortear outras"
   também o preenche. São de 1 a 5 heróis, conforme a história (de 2 a 5 com
   regras de D&D). A ideia e as marcas seguem com a missão: o roteiro e o Mestre
   também as leem, e mudar o pedido depois não muda uma missão já sorteada.
2. **Preparar** (`/preparar`): o roteiro inteiro e o grupo, só da missão
   escolhida. O roteiro fica na memória do servidor; ao navegador vai o que
   `rapida.publico` deixa (apresentação, objetivo, nome da primeira etapa,
   grupo). Se o servidor reinicia, a rota responde 410 e a tela pede outro.
3. **Grupo** (`/grupo`): outro grupo, ou um herói só. O jogador escolhe com quem
   joga. A missão não é editada, para não estragar a surpresa.
4. **Magias** (`/magias`, com regras de D&D): os heróis vêm com um kit pronto, e
   trocar é opcional. A rota não usa a IA.
5. **Começar** (`/comecar`): cria a campanha. Com regras de D&D, as fichas saem de
   `create_character_sheet`, no nível da missão, e `rapida_kits.terminar_ficha` as
   deixa sem nada por escolher.

## O nível do grupo

Todas as missões eram do nível 3. Com regras de D&D, cada missão da mesa tem agora
o seu, de 1 a 5, sorteado sem repetir enquanto houver outro (`rapida.dar_niveis`). O
jogador também pode escolher um, e aí todas vêm nele. O nível vai ao pedido do
roteiro, às fichas, à cota de magias e à ficha do vilão. Acima do 5 a lista de
magias prontas não chega. Missão já começada fica no nível em que nasceu.

## O molde de cada gênero (`rpg/rapida_generos.py`)

A IA recebia só o nome do gênero, e o resto do pedido era o de uma aventura: todo
romance tinha perigo, vilão e um confronto no fim. O molde diz o que a história
é, o que "baixo, médio e alto" medem, como ela pode acabar, quem vai nela e o
que cada marca quer dizer. As palavras da tela ficam em `FALAS`, no `rapida.js`.

| | medida | marcas | como pode acabar |
|---|---|---|---|
| fantasia, dark fantasy, ficção científica | perigo | | impedir, salvar, descobrir, convencer, escolher, escapar, confronto |
| faroeste | perigo | | acerto de contas, salvar, escapar, convencer, escolher, impedir |
| horror | tensão | mais assustadora | escapar, sobreviver, salvar, descobrir, impedir, escolher |
| mistério | dificuldade do caso | mais difícil, mais reviravoltas | provar, descobrir, convencer, impedir, escolher, salvar |
| romance | drama | mais intensa, mais doce | declarar, reconciliar, escolher, convencer, criar, descobrir |

- **O fim é escolhido no sorteio**, um diferente para cada missão da mesa, e o
  jogador não o vê. Batalha é um fim entre vários, e "Menos combate" a tira da
  lista. O Mestre recebe como a história se decide e, se não for uma luta, a
  ordem de não a terminar numa.
- **Não precisa haver um culpado.** Se as coisas apenas estão acontecendo, os
  campos do antagonista ficam vazios, e o Mestre é avisado para não inventar um.
  O que torna tudo difícil vai em `obstaculo`, haja alguém ou não.
- Texto que a IA escreve comprido demais para na última frase que coube
  (`_prosa`), e não no meio de uma.

## O herói pronto (`rpg/rapida_kits.py`)

Nem o jogador nem a IA montam o grupo: o jogador leria dezenas de magias antes
da primeira cena, e a IA daria magia de outra classe ou acima do nível. O kit de
cada classe preenche a cota exata de truques e magias do nível do grupo, escolhe o
caminho (Domínio da Vida, Colégio do Saber...) no nível em que a classe o ganha, gasta
o aumento de atributo do nível 4 no atributo principal, resolve as outras opções
pendentes e tira da mochila o que sobrecarregaria o herói. O Mestre recebe a cada turno o
que cada um sabe.

As listas por classe estão escritas no arquivo, com uma frase em português por
magia: o campo `classes` do compêndio mistura as magias de subclasse e deixa o
paladino sem nenhuma. Nas campanhas comuns nada muda: lá quem escolhe é o
jogador.

## Quem decide que acabou (`rpg/rapida.py`)

O sistema, e não o modelo. O Mestre recebe a cada turno a verdade da história e
a etapa de agora (`bloco_de_cena`), e só marca o objetivo com
`update_quest_objective`. Daí:

- marcar o objetivo da etapa abre a seguinte; marcar o da última abre o desfecho;
- o objetivo seguinte só entra na lista quando a etapa começa: a lista inteira
  contaria a história;
- objetivo que se perde com a história ainda viva é marcado com `done=False`:
  fica "não cumprido", a etapa seguinte entra e o melhor final passa a ser
  vitória com custo. Na última etapa, é derrota;
- `complete_quest` com "concluida" antes da hora é recusado, e com "falhou"
  encerra em derrota, em qualquer etapa. O grupo inteiro morto também;
- `add_quest` sai do conjunto de ferramentas, e o livro de missões fica só de
  leitura;
- cada etapa tem uma cota de turnos (curta: 3 etapas, cerca de 18 turnos; média:
  5 etapas, cerca de 35). Perto da cota o bloco manda fechar a cena; uma vez e
  meia depois, manda resolver naquela resposta;
- se a narração encerra a missão e nada foi marcado, o verificador cobra
  `update_quest_objective` com o texto do objetivo;
- o contrário também: o objetivo marcado no turno é conferido com a cena pelo
  Gemini Decision (`decisao.marcados_cedo`). Se ela o desmente, a marca é
  desfeita, a etapa volta (`desmarcar`) e o Mestre reescreve a resposta. Na
  primeira partida, "Libertar o Arquivista" foi marcado quando o grupo só disse
  que ia atacar. O corte é baixo (0,3): na dúvida, ou sem resposta, a marca
  vale. Na resposta refeita, a nova marca é aceita sem outra conferência. Em 17
  casos dessa partida, a pergunta acertou os 17 (0,01 ou 0,98, nada no meio).

### O desfecho

A aranha morreu, e a partida se fechou no mesmo golpe: não deu para falar com quem
tinha pedido ajuda. Cumprida a última etapa, a missão fica concluída e a história
continua (`rapida.no_desfecho`):

- o roteiro diz quem pediu ajuda e onde está (`quem_pede`), e o Mestre é avisado
  para voltar a essa pessoa, sem ameaça nem gancho novo. Depois de quatro turnos, é
  orientado a levar a cena à despedida;
- acima do campo de escrever aparece "Missão cumprida", com **Encerrar a missão**.
  Só o jogador encerra (`/acao` com `encerrar`), e não no meio de uma luta;
- o objetivo opcional que se cumpre na volta ainda conta. Se o grupo inteiro morre
  no desfecho, o resultado é vitória com custo;
- a derrota continua encerrando na hora.

### A missão que não acabava

Numa partida curta, o primeiro objetivo era "Entrar no celeiro sem alertar o gado
mutado". O gado se alertou, o grupo matou as três feras numa luta só, e a missão
ficou 22 turnos na primeira etapa: ninguém podia cumprir aquele objetivo, e a marca
do Mestre era desfeita com razão. São quatro consertos:

- **o objetivo é o resultado, e não o jeito.** O pedido do roteiro diz isso, e
  `_sem_condicao` tira o "sem alertar o gado" que escapar: ele vai para o que
  acontece na etapa ("O melhor é sem alertar o gado");
- **o objetivo que se perdeu é visto.** `decisao.etapa` pergunta, a cada turno sem
  marca, se o objetivo da etapa já se cumpriu (mesmo antes de a etapa abrir) ou se
  não dá mais para cumprir. Os dois viram cobrança. Quando o Mestre marcou, a marca
  foi desfeita e a cena mostra que a chance passou, o objetivo fica como não
  cumprido na hora, sem refazer a cena (`nao_cumprido`). Medido com os turnos dessa
  partida, com a pergunta de quem morreu: 23 de 23 (o não até 0,07, o sim de 0,89
  para cima, com cortes de 0,7 e 0,8);
- **a etapa não dura para sempre.** Passada uma vez e meia a cota, o verificador
  cobra a decisão, turno sim, turno não (`cobranca_do_ritmo`). Três turnos depois,
  o sistema fecha a etapa como não cumprida. A última não se fecha sozinha: seria a
  derrota decidida pelo relógio;
- **o Mestre lê o que já passou** (`_o_que_ja_passou`): os objetivos resolvidos e
  quem morreu. As feras mortas tinham voltado vivas no fim.

## Quem está por trás

Quando há alguém. Com D&D, o roteiro diz como o antagonista luta (força, agilidade, magia ou não
luta), o golpe, o tipo de dano e o poder, e até três inimigos do caminho. A
IA escreve só isso; os números são da tabela (`ficha_do_roteiro`). O Mestre não
consegue trocar essa ficha com `spawn_monster` nem `create_character_sheet`, e
ela só aparece na lista de personagens depois que o vilão aparece na história.

O desfecho é vitória, vitória com custo (algum objetivo, opcional ou não,
ficou para trás, ou alguém do grupo morreu) ou derrota.

## O resultado

Encerrada a missão, ou perdida (o SSE manda `missao_rapida`), o campo de escrever dá lugar a
"Ver o resultado": a tela não cobre a última narração. `POST
/api/rapida/resultado` escreve o epílogo uma vez (título, texto, três momentos,
o destino de cada um, quais segredos foram descobertos) e o grava. Sem a IA, o
resultado sai sem epílogo, com o motivo e um botão para tentar de novo.

`POST /api/rapida/acao`: `encerrar`, no desfecho; `revelar` os segredos que faltaram; `etapa`, só na
derrota, volta ao começo da etapa em que a missão se perdeu, com o grupo curado
(na primeira, só há o recomeço); `inicio` recomeça;
`continuar` vira campanha comum. Voltar usa pontos guardados na própria campanha
(`guardar_ponto`) e `database.regravar_campanha`, que troca também a conversa.

## Testes

`test_condicao_fora_da_luta.py` cobre o que a segunda partida mostrou fora da
missão: a condição que acaba com o tempo da cena e a desvantagem no dado do jogador.
`test_rapida.py` cobre as rotas, as etapas, o fim, os pontos e o que não pode
vazar, com a IA simulada. `test_rapida_navegador.py` joga as telas no computador
e no celular. A qualidade do que a IA escreve não é medida por eles.
