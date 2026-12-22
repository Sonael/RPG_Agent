[Documentação](../README.md)

# A conversa

## Reescrever o texto

Embaixo da última fala do Mestre há "Reescrever o texto" (`static/js/reescrever.js`,
`POST /api/chat/reescrever`). O jogador escolhe um jeito (mais curto, mais detalhado,
mais direto, mais diálogo) ou escreve o dele, e pode voltar ao texto anterior.

Só o texto muda. O pedido vai à IA sem ferramenta nenhuma, com a cena original e a
ordem de não mudar o que aconteceu, quem estava, os números e as falas que decidem
algo. Não serve para rolar o dado de novo:

- nada da campanha é tocado além da última fala, na memória e na tabela do histórico
  (`database.trocar_ultima_fala`);
- se o texto novo põe ou tira um pedido de dado ou um teste, ele é recusado;
- o Mestre fica sabendo, no turno seguinte, qual texto está valendo;
- só a última fala pode ser reescrita, e não enquanto o Mestre responde.

Um fato que a IA mude sem mexer em dado nenhum não é detectado: a ordem do pedido é a
única defesa, e o texto anterior está a um toque.

## Recarregar a página

A abertura da campanha fica guardada no navegador, e cada recarga a mandava de novo: o
Mestre recomeçava a história. Agora a página pergunta ao servidor como está a partida
(`GET /api/session/atual`):

- **aberta**: mostra a conversa e segue, sem falar com a IA;
- **o Mestre está respondendo**: a página espera e mostra a resposta quando ela chega.
  O turno termina no servidor mesmo com a página fechada;
- **o servidor reiniciou**: a sessão é aberta de novo e a campanha é retomada.

A narração de abertura entra no histórico; antes, sumia ao recarregar. Um segundo
pedido durante uma resposta recebe 409.

## No celular

- **Enviar no primeiro toque.** Com o teclado aberto, a tela muda de tamanho entre
  encostar e soltar o dedo, o botão sai do lugar, e o toque não vira clique. Vale onde
  o dedo encostou (`enviarNoPrimeiroToque`, `game.js`). A barra de baixo também só
  volta quando o teclado desceu de fato (`teclado-aberto`, `utils.js`).
- **O teclado não corta a tela.** As páginas pedem `interactive-widget=resizes-content`:
  o Android encolhe a página, em vez de deixar metade atrás do teclado. No iPhone, que
  não tem isso, as telas usam `--app-height` e `--app-topo`.
- **Acabada a resposta, o campo não toma o foco**, para o teclado não subir por cima
  do texto novo. No computador, toma.
- **A barra de rolagem desenhada é só para o mouse** (`pointer: fine`). No celular ela
  tomava largura, e no combate eram duas lado a lado.

## O que não aparece na conversa

`_resultado_para_a_tela` decide o que do resultado de uma ferramenta vira cartão. As
consultas do Mestre (`get_`, `list_`, `ver_`...) não viram: a ficha inteira, com a
mochila, aparecia no meio da cena. O recado ao Mestre que vem dentro de um resultado
("(Mestre: decida o efeito...)") sai antes (`eco.para_o_jogador`), também no combate.

## Testes

`test_correcoes_da_partida.py` (as rotas e o motor) e
`test_reescrever_e_recarregar_navegador.py` (as telas). `test_celular_navegador.py` usa
360 px, toque e um teclado imitado: o de verdade só se vê num aparelho.
