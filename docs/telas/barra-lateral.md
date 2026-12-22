[Documentação](../README.md)

# A barra lateral do jogo

A barra era um livro de listas em três abas (Mundo, Enciclopédia e Diário),
numa coluna de 320 px com rolagem própria. O cabeçalho (título em duas linhas,
local, "Uso do modelo" e as abas) ocupava quase metade da altura, e "Menu
Principal" e "Sair do Sistema" ficavam fixos embaixo. Ela também tinha
envelhecido: grupo, missões, mapa, diário e fichas viraram telas, e a barra
repetia, em miniatura, o que elas mostram melhor. Validação, Observações e
Uso do modelo não são do jogador.

## O que ela mostra (`static/js/barra.js`)

**O relance**, sempre à vista e sem rolagem:

- local atual, capítulo e hora do mundo numa linha só, cada um clicável (ficha
  do local, página do capítulo no diário, visão geral do grupo);
- uma linha por herói: nome (abre a ficha), barra e números de vida e as marcas
  que pedem atenção: condição (com as outras na dica), caído ou morto,
  sobrecarregado ou imóvel e **nível**, o mesmo selo de antes, que abre o aviso
  de subir de nível (ou a tela de nível, se é escolha pendente). Os números vêm
  do motor, por `/api/party/overview`. Sem as regras aparecem o nome, o papel
  e, se a pessoa não está bem, o estado dela ("ferido", "desaparecido"). No
  romance o cartão mostra o estágio da relação, o afeto e a confiança;
- a missão principal com o progresso ("2/3"), que abre a tela de missões nela.
  A principal é a ativa do capítulo mais recente; no empate, a mais adiantada.
  Não dá para usar a ordem da lista: o banco guarda as missões num objeto, e a
  ordem das chaves não é a de criação. O rótulo fala a língua do gênero (Trama,
  Caso, Contrato) e, embaixo do título, vai o próximo objetivo por cumprir;
- **Aqui na cena**: os vivos que estão no mesmo lugar e não são do grupo
  (`lugar.pessoas` em `/api/memory`), cada um abrindo a sua ficha;
- os avisos do verificador, só quando há algum: um botão discreto com a
  contagem (em vermelho se há erro) que abre a lista, com dispensar e
  "Limpar todos". Antes era uma seção fixa da aba Mundo, e um erro trocava a
  aba.

As duas colunas são **painéis encaixados no tampo**, da altura da folha: sem
eles, o grupo e os botões pareciam soltos sobre o desenho do tema. A cor sai da
estante de cada tema. No da direita, o nome de cada tela fica embaixo do disco
(dentro dele, "Sobreviventes" e "Companhia" passavam da borda), o botão que
sobra na última fila fica no centro, e o pé leva o emblema do gênero. Quando
falta altura, `caber()` tira do painel da esquerda primeiro quem está na cena,
depois o próximo passo, e por fim encolhe os cartões; só então ele rola.

**Os atalhos**, logo abaixo: Grupo, Missões, Mapa, Diário, Personagens e
Mochila (só em campanha D&D; em campanha sem regras, Grupo leva ao índice de
personagens filtrado no grupo). Contador quando diz algo: heróis que pedem
atenção (nível pendente ou caído), missões ativas e personagens fora do grupo.

## Para onde foi o resto

| Antes, na barra | Agora |
|---|---|
| Uso do modelo, Status do sistema | engrenagem, seção "Esta campanha" |
| Menu Principal, Sair do Sistema | engrenagem, seção "Esta campanha" |
| Resumo (e "editar" do estado) | página "Até aqui" do diário |
| Observações | editor da campanha, no menu |
| Validação | aviso discreto no relance |
| Grupo (cartões) e "+ Membro" | relance, visão geral do grupo e índice de personagens |
| Personagens e "+ Personagem" | índice de personagens |
| Locais e "+ Local" | mapa ("Novo local" no rodapé) |
| Entradas do diário, "+ Entrada", exportar | diário |
| Missões ativas | missão principal no relance e tela de missões |

## Desktop e celular

- **Recolher** (as setas no alto): a barra vira uma coluna de 76 px só com os
  ícones dos atalhos, com o contador sobre o ícone. A escolha fica em
  `localStorage` (`rpg_barra_recolhida`) e volta ao recarregar.
- **Celular**: o botão de menu saiu. Sob o título fica uma faixa com o local, a
  hora e a vida do grupo (inicial e barra de cada herói); tocar nela abre o
  painel. Embaixo, uma barra fixa com Grupo, Missões, Mapa, Diário e **Mais**,
  que abre a gaveta com o relance inteiro e os seis atalhos. Um atalho tocado
  na gaveta fecha a gaveta antes de abrir a tela.

O guia "Como Jogar" descreve a barra nova, e as capturas do jogo ganharam
`jogo-barra-recolhida`, `jogo-avisos` e `jogo-painel-mobile` no lugar das
abas antigas. A semente das capturas apaga `rpg_barra_recolhida` junto com a
memória das telas: o `localStorage` sobrevive entre as capturas do mesmo
navegador, e sem apagar a captura da barra recolhida deixava recolhidas todas
as capturas de desktop seguintes.

## Barras do navegador e do sistema

No celular, `100vh` é a altura com as barras do navegador escondidas. Quando
a barra de endereço aparece (ou a de sistema encolhe a área), tudo que mede
`100vh` passa do fim da área visível. Por isso a altura do jogo vem de
`--app-height`, que `utils.js` mantém igual a `visualViewport.height`:

- `body.game-page` usa `--app-height` com `min-height: 0` (o
  `body { min-height: 100vh }` geral vencia e empurrava o campo de texto e a
  barra de baixo para trás das barras);
- as telas cheias do celular (combate, loja, nível, descanso, Mochila,
  grimório, saque, local, personagem, herói, missões, mapa, grupo, diário,
  índice) e o painel da engrenagem usam `var(--app-height, 100vh)`;
- a gaveta do "Mais" é presa pelo topo e mede 85% de `--app-height`;
- a barra de baixo soma `env(safe-area-inset-bottom)` ao padding, para os
  botões ficarem acima da barra de gestos quando o navegador desenha por baixo
  dela.

Com o teclado aberto a barra de baixo sai (classe `teclado-aberto` no
`<html>`): campo de texto com foco e a área visível mais de 150 px menor que
a altura cheia nessa largura. A barra de endereço sozinha não passa do limite,
e o foco que o jogo dá ao campo ao abrir, sem teclado, também não.

## O botão de voltar do aparelho

Toda tela do jogo (mapa, Mochila, combate, avisos) é uma camada por cima da
mesma página. O navegador não sabia delas, e o "voltar" do Android, ou o gesto
do iPhone, saía da partida para o menu quando a pessoa só queria fechar o mapa.

`static/js/voltar.js` dá uma entrada do histórico a cada camada aberta e fecha
a de cima quando alguém volta, pelo mesmo caminho do ✕ dela. As telas não
precisam avisar nada: ele observa quais `#*-overlay` estão sem a classe
`hidden`, mais a gaveta, a engrenagem, o aviso de nível e o bilhete de
habilidade.

- Fechar pelo ✕ tira a entrada: o próximo voltar não fica sem efeito.
- Sem nada aberto, voltar continua saindo da partida.
- Numa pergunta, voltar é desistir (o mesmo que Cancelar).
- No combate, voltar desiste primeiro da escolha de alvo ou de magia; depois
  fecha a tela, e a luta fica pausada, como no ✕.
- Em Nova campanha e Editar campanha, voltar recua um passo por vez.

Tela nova com id terminado em `-overlay` já entra sozinha, desde que o ✕ dela
use uma das classes da lista `XIS` ou tenha função em `FECHAR`.
`test_voltar_navegador.py` abre cada tela das duas páginas e reprova a que não
fechar.

## Testes

`test_barra_navegador.py` (20) confere a linha de onde, capítulo e hora (lado
a lado, sem sobrepor e sem cortar), cada um abrindo a sua tela; uma linha por
herói com a vida do motor e as marcas; o nome abrindo a ficha e o selo abrindo
o aviso de nível; carga pesada como marca; a missão principal e o bloco sumindo
sem missão ativa; os seis atalhos abrindo as telas; os contadores; os avisos só
quando há algum; a engrenagem com a seção da campanha; que nada da
barra antiga ficou na página e que a barra não precisa de rolagem nem corta
rótulo; recolher e lembrar depois de recarregar; a campanha sem regras; e, no
celular, a faixa, a barra de baixo, o "Mais" com a gaveta e o toque na faixa.
As barras do celular são simuladas, porque o Playwright não as desenha: a margem
segura de 34 px emulada pelo Chromium (os botões da barra de baixo ficam acima
dela) e a área visível 90 px menor que a janela (barra de baixo, campo de
texto, rodapés de Grupo, Missões, Mapa e Diário, a gaveta, o Sair da
engrenagem e a altura de todas as telas cheias dentro dela), além do teclado
escondendo a barra de baixo só quando a área encolhe muito. Um teste a mais
segura a pílula de tela reaberta acima do campo de texto, com e sem a barra de
baixo. Os testes das telas que entravam pelas abas (nível, grimório, Mochila, ficha
do local, do personagem e do herói, missões, mapa, grupo, diário) passaram a
entrar pelos caminhos novos. Regressões injetadas (missão principal pela ordem
da lista, contador sem nível pendente, avisos que não chegam, engrenagem
vazia, recolhida esquecida, tudo tratado como D&D, gaveta aberta atrás da
tela, sem barra de baixo, linha de onde sobreposta, herói abrindo a ficha de
NPC) foram todas pegas, e também as da área visível: sem o `min-height: 0`,
gaveta em `85vh`, diário, loja ou engrenagem em `100vh`, teclado que não
esconde a barra, teclado detectado só pelo foco, barra sem a margem segura e pílula sem
acompanhar a barra de baixo.

## A mesma bandeja nas outras telas

As colunas das telas (filtros, lugares a um passo, grupo, mochila, relações)
tinham título e aviso escritos direto no tampo, e na taverna o texto sumia no
meio dos veios. Cada coluna agora pousa numa bandeja encaixada, a mesma da tela
principal; as largas usam um tom mais leve, para o painel não pesar mais que o
conteúdo. O texto que fica nela tem contraste de pelo menos 4,5 nos onze temas.

- **O Mundo**: cada assunto na sua bandeja. O renome vai de ponta a ponta no
  alto, com facções e títulos embaixo, e as três enchem a mesa.
- **O que cada um sente** (ficha do herói): era um parágrafo por pessoa, com
  nome, faixa, número e motivo na mesma frase. Virou uma linha por pessoa: o
  rosto, a faixa, o número na cor dela, a barra de -100 a 100 e o motivo
  embaixo, em até duas linhas. Mostra quatro; o botão abre o resto.
- **Como se dá com os outros** (ficha do personagem): um cartão por pessoa. O
  motivo não se repete quando já é a última linha do histórico.

Testes: `tests/test_bandejas_navegador.py`. A regra está em "A bandeja", no fim
de `static/css/tabuleiro-telas.css`.
