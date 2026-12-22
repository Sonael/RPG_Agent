[Documentação](../README.md)

# O diário como livro

O diário era uma lista de entradas na barra lateral que abria um modal de
edição, e os eventos da linha do tempo não apareciam em lugar nenhum da tela
(só na ficha do personagem). Para reler a campanha o jogador exportava um .md.

## Motor (`rpg/diario.py`, `GET /api/diary/book`)

`diary_snapshot()` devolve os capítulos em ordem (os do diário, os dos
eventos e o atual, mesmo vazio). Cada capítulo traz:

- `entradas` do diário daquele capítulo, com o `indice` na lista (para o
  editor) e o título da primeira como título do capítulo;
- `eventos` registrados nele, cada um com local, consequência e os
  personagens separados (`tem_ficha` diz se vira link);
- `personagens` ligados: os dos eventos mais os citados no texto das
  entradas, casados como palavra inteira, sem caixa nem acento ("Ana" não
  casa em "banana"), os mais citados primeiro;
- `locais`: os dos eventos mais os locais e lojas citados no texto;
- `missoes` que começaram (`cap_inicio`) ou terminaram (`cap_fim`) ali.

Capítulo gravado como `"2"` (JSON importado) vale como 2.

**Eventos e capítulo.** `save_event` não guardava o capítulo; agora guarda.
Evento gravado antes não tem como ser datado e aparece em
`eventos_sem_capitulo`. `mover_evento` (`POST /api/diary/move-event`) põe um
evento no capítulo que o jogador escolher.

Dois defeitos antigos corrigidos no caminho:

- **"+ Entrada" não gravava.** O editor manda a entrada nova para a posição
  logo depois da última, e o servidor respondia "Não encontrado". Agora essa
  posição cria a entrada.
- **Evento com número gravado como texto** (`"index": "3"`, de JSON
  importado) não era achado pela edição, que comparava com o número 3.

## A tela (`static/js/diario.js`)

- Abre pelo atalho **Diário** e pelo **Capítulo** do relance (no capítulo
  atual), na barra lateral; `Diario._abrir(capítulo, entrada)` abre numa
  entrada, em destaque.
- Índice à esquerda com cada capítulo (título, entradas, eventos, o atual
  marcado) e "Sem capítulo" quando há eventos antigos. À direita, a página:
  as entradas como texto corrido, com capitular, e o **Neste capítulo** com os
  eventos, os personagens (fichas), os locais (fichas dos locais) e as
  missões (tela de missões). **Capítulo anterior** e **Próximo capítulo**
  viram as páginas.
- A escrita continua no editor de sempre: **Editar** em cada entrada e **Nova
  entrada**, já com o capítulo da página.
- Na página "Sem capítulo", cada evento tem um seletor (sugere o capítulo
  atual) e **Pôr no capítulo**.
- Aberto, a fila de telas o redesenha: a entrada que o mestre acabou de
  escrever aparece na página. As telas que abrem sozinhas esperam ele fechar.

## Até aqui e exportar

- A primeira página do livro é **Até aqui**: o resumo da história (que morava
  na barra lateral), o capítulo atual, o local e a cena, com **Editar resumo e
  estado do mundo**. `diary_snapshot()` traz `ate_aqui` com o resumo, a cena e
  o local. As páginas seguem a ordem Até aqui, capítulos, Sem capítulo, e os
  botões do rodapé viraram **Página anterior** e **Próxima página**.
- **Exportar (.md)** no rodapé baixa o diário. O botão da barra lateral nunca
  funcionou: a rota devolve o próprio arquivo, e o `exportDiary` lia a
  resposta como JSON e quebrava antes de baixar. A rota também usava
  `memory.CAMPAIGN_NAME`, que não é o nome da campanha, e agora monta o nome
  do arquivo só com letras, números, espaço, hífen e sublinhado.

## Testes

`test_diario.py` (14) cobre os capítulos em ordem com as entradas, o capítulo
gravado no evento, personagens com e sem ficha, os mais citados primeiro,
nome só como palavra inteira, locais do evento e do texto, missão que começou
e terminou, capítulo gravado como texto, evento sem capítulo e o mover,
capítulo atual vazio, diário vazio, as rotas, o "+ Entrada" e o evento com
número em texto. `test_diario_navegador.py` (10) confere a abertura pelo "Ler
o diário", pelo capítulo da aba Mundo e pela entrada da barra lateral, virar
as páginas, os links do "Neste capítulo", Editar, Nova entrada gravando de
verdade, pôr evento no capítulo, o redesenho com o livro aberto e o saque
esperando ele fechar. Regressões injetadas (entrada abrindo o editor, entrada
nova com 404, sem destaque, sem nomes do texto, evento sem capítulo, mover
quebrado, sem redesenho, saque por cima, eventos de todos os capítulos, nome
dentro de palavra, número do evento em texto) foram todas pegas. Capturas
novas (`scripts/capturar_telas.py`): `diario-capitulo` e `diario-sem-capitulo`.

A página Até aqui e o exportar somam dois testes de motor (o `ate_aqui` e o
nome de arquivo seguro) e três de navegador (o resumo com o local e a volta ao
capítulo, o editor do mundo e o download com o conteúdo em Markdown).
Regressões injetadas (exportar lendo JSON, virar sem a página Até aqui,
resumo vazio) foram pegas.
