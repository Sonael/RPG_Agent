[Documentação](../README.md)

# Frontend

4 páginas estáticas, um script por tela e os assets do PWA:

## Páginas

- **`static/login.html`**, login/cadastro no visual de tabuleiro (uma peça por
  gênero), confirma e-mail via hash do Supabase.
- **`static/menu.html`**, a prateleira de campanhas (cada uma é uma peça, a
  última jogada já vem escolhida, com o resumo de `rpg/vitrine.py`), wizard de
  criação (mundo + personagens), edição, importação por prompt e a janela
  **Ajustes do Mestre** (modelo e chaves de API).
- **`static/game.html`**, a mesa do jogo: o grupo de um lado, a cena no meio e
  os atalhos do outro (`barra.js`), com a bandeja de dados e a tela de combate
  (`combat.js`). No celular, a faixa do alto e a barra de baixo.
- O visual de todas elas é o **tabuleiro** (veja [Tema](#tema)): claro, com
  moldura azul-noite, filete dourado e peças redondas no lugar de retratos.
- **`static/offline.html`**, tela "Acordando o servidor…" do PWA (CSS/JS
  inline, autossuficiente), exibida pelo service worker durante o cold
  start do Render; faz polling em `/healthz` e recarrega sozinha quando o
  servidor responde.

## Scripts

- **`utils.js`**, `authFetch` com refresh silencioso, sistema de toast/
  dialog, os 11 temas (veja [Tema](#tema)), fontes
  configuráveis, painel de configurações unificado, guia de ajuda "Como
  Jogar" (com a seção **"Instalar como aplicativo"**, que aciona o
  instalador nativo no Android e mostra instruções do Safari no iOS).
- **`animacoes.js`**, tudo o que se move (veja [Animações](#animações)).
- **`auth.js`**, login/registro/refresh, processamento do link de
  confirmação Supabase.
- **`menu.js`** (~4290 linhas), wizard de campanha (etapa 1 mundo, etapa
  2 personagens com seleção D&D), edição completa de campanha, busca de
  monstros/magias/features na hora.
- **`game.js`** (~2040 linhas), chat com SSE, parser de eventos do
  agente, comandos `/` (autocompletar `/ficha`, `/inventário`,
  `/habilidades`, `/status`, `/condicoes`, `/combate`, `/rolar`,
  `/personagens`, …), modal de edição rica (ficha D&D inline, level up,
  busca de spells/feats), turn tracker, dice tray do jogador.
- **`combat.js`** (~580 linhas), overlay "Pergaminho Épico", action bar com
  economia 5e, submenus de arma/habilidade/item, picker de variantes,
  modal de fim, botão de fechar + pílula de retomar, toggle de modo.
  **Zero regra de jogo no cliente**, só renderiza snapshot e envia intents.
- **`levelup.js`**, **`grimoire.js`**, **`inventory.js`**, **`shop.js`** e
  **`rest.js`**, as telas de nível, magias, equipamento, loja e descanso.
- **`locais.js`**, a ficha do local (o que fica dentro, quem está lá, "Ir até
  lá" e "Falar com").
- **`personagens.js`**, a ficha do personagem (relação com o grupo e o porquê,
  o que o grupo sabe, ligações, "Falar com" e "Ir até onde está").
- **`herois.js`**, a ficha de leitura do herói (atributos, salvaguardas,
  perícias, ataques, estado e os atalhos para as telas que mudam a ficha).
- **`loot.js`**, a tela de saque (quem leva o quê, com a carga prevista).
- **`missoes.js`**, o livro de missões (abas por situação, objetivos marcáveis,
  quem deu e desfecho).
- **`barra.js`**, a barra lateral do jogo (relance, atalhos com contador,
  avisos, recolher, faixa e barra de baixo no celular, e a seção "Esta
  campanha" da engrenagem).
- **`elenco.js`**, o índice de personagens (busca, filtros e a ficha de cada
  um).
- **`diario.js`**, o diário como livro (capítulos, entradas em texto
  corrido, eventos, personagens, locais e missões ligados).
- **`grupo.js`**, a visão geral do grupo (heróis lado a lado, resumo de
  descanso e carga, pedir descanso).
- **`mapa.js`**, o mapa do mundo em dois modos: **Desenho** (a região como um
  disco, com cada lugar numa peça; clicar escolhe, "Ver por dentro" entra) e
  **Lista** (a árvore de lugares, com busca). O celular e a busca usam a lista.
- **`rapida.js`**, a missão rápida nas duas páginas: a escolha no menu e o resultado no jogo.
- **`oficina.js`**, as peças das telas de criar e editar (Nova campanha, Editar
  campanha, Importar e o Editar do jogo): os hexágonos de gênero, o elenco com
  uma ficha aberta por vez, a trilha dos passos, a busca de magias e o relógio
  do mundo. O que é da campanha continua em `menu.js` e `game.js`.
- **`mesa.js`**, as peças comuns às telas: o rosto redondo de cada personagem,
  os desenhos de lugar e de item. **`pecas.js`**, as peças do login e do menu.
  Mesma regra: renderizam o snapshot do motor e despacham intenções. A fila
  que decide qual abre primeiro (combate, nível, grimório, saque, descanso,
  loja; a Mochila, as fichas, as missões, o mapa, a visão geral do grupo, o diário e o índice de personagens só abrem pelo clique) e o empilhamento das
  pílulas ficam em `game.js`.

## Tema

O visual é o **tabuleiro**, em folhas carregadas por cima de
`static/css/style.css` (que guarda a estrutura e o celular):

| Folha | O que veste |
| --- | --- |
| `tabuleiro.css` | os tokens `--tb-*`, login, menu e configurações |
| `rapida.css` | a missão rápida: a escolha e o grupo (menu) e o resultado (jogo) |
| `tabuleiro-editores.css` | criar, editar e importar campanha, o Editar do jogo e o guia (nas duas páginas) |
| `tabuleiro-jogo.css` | a tela principal: grupo, cena, atalhos, celular |
| `tabuleiro-telas.css` | combate, loja, mochila, mapa, missões, fichas, nível, grimório, descanso, saque, diário e as demais |
| `temas.css` | as outras dez mesas. **Gerada** por `scripts/gerar_temas.py`: não edite à mão |
| `animacoes.css` | o que se move só com CSS |

As telas só usam os tokens `--tb-*`. Cor fixa em cima de cor de tema é o
defeito mais fácil de criar aqui: `tests/test_temas_das_telas_navegador.py` mede
o contraste de cada texto em todos os temas.

**Um tema é uma mesa diferente, não uma paleta.** Além das cores, cada um troca
o material da moldura, o desenho do tampo, a ferragem dos cantos, a letra dos
títulos, o que se move em volta e o jeito de chegar quando é escolhido:

| Tema | A mesa | O que se move | Como chega |
| --- | --- | --- | --- |
| Tabuleiro (padrão) | moldura azul e filete de ouro | | uma casa sextavada que cresce |
| Mesa da Taverna | tábuas de carvalho, ferro | a luz da lareira | tábua por tábua |
| Clareira Antiga | casca de árvore e folhas | vaga-lumes | a copa abrindo |
| Festival das Cerejeiras | laca vermelha, asanoha | pétalas caindo | uma flor de cinco pétalas |
| Carta Náutica | corda e rosa dos ventos | | a maré sobe |
| Caravana do Deserto | azulejos, sóis e dunas | areia no vento | a areia varre |
| Reino do Gelo | prata e cristais | neve | o gelo racha em estrela |
| Observatório (escuro) | latão e constelações | estrelas piscando | a noite desce em arco |
| Covil do Dragão (escuro) | escamas, garras, lava | brasas | as labaredas sobem |
| Vitral da Catedral (escuro) | vidro e chumbo | feixes de luz | a rosácea gira |
| Estação Orbital (escuro) | casco e painéis | sinais de radar | a tela liga |

Para criar outro: um item em `TEMAS` no gerador (ele recusa contraste abaixo de
4,5), o mesmo `id` em `THEMES` (`utils.js`), em `MATERIA` e `CHEGADA_DO_TEMA`
(`animacoes.js`) e em `capturar_telas.py`. `tests/test_temas.py` falha se um
dos lugares ficar para trás. Os ids são os antigos (`pergaminho`, `ardosia`…)
para a escolha guardada de cada jogador continuar valendo.

**Os avisos e janelas** ("Pausar a aventura?", confirmar, escrever) são uma
placa só (`showConfirm`, `showAlert`, `showPrompt` em `utils.js`), com um selo
no alto que diz do que se trata. Sair da campanha mostra onde a partida parou.

## Animações

`static/js/animacoes.js` (`window.Anim`) e `static/css/animacoes.css`. A ideia é
uma só: tudo é **peça em cima de uma mesa**. As coisas caem, pulam, rolam e
tombam, e o que voa pelo ar é o material do tema (pétala, brasa, floco, moeda).

| Onde | O que acontece |
| --- | --- |
| Login | as peças caem na mesa, o d20 rola até o 20 (clicar rola de novo), a recusa balança o painel; trocar entre entrar e criar conta traz os campos do lado da aba, e a carta do e-mail chega voando |
| Menu | a peça escolhida bate na mesa e os peões pulam nela; iniciar mergulha na peça |
| Jogo | a mesa é posta; o dado rola de verdade até o número; os peões pulam enquanto o Mestre escreve; o capítulo novo chega numa casa do tabuleiro; a placa vira quando o lugar muda; o sol ou a lua cruza a mesa quando amanhece, anoitece ou passa um dia |
| Acontecimentos | o que muda no meio do turno é encenado na peça: pode subir de nível, XP, condição que chega ou passa, queda, morte, quem entra ou sai do grupo, item, ouro, missão, objetivo, lugar, pessoa e diário |
| Combate | as espadas se cruzam e as fichas são postas; cada evento do log é encenado (golpe, flecha, magia na cor do elemento, cura, defesa, queda); também o que não tira vida: concentração perdida, resistência lendária, condição que passa, quem acorda, se levanta, monta, chega ou perde a vez; vitória com confete do tema |
| Mapa | as peças saem do centro; "Ir até lá" leva os peões até o lugar, e a mensagem segue quando eles chegam |
| Missão rápida | a missão, os heróis e as magias chegam ao abrir; o herói trocado vira; no fim, a faixa é carimbada (na derrota, a peça tomba e cai cinza) e cada segredo revelado vira |
| Criar e editar | o tabuleiro se desdobra e os hexágonos caem; o peão pula de casa a cada passo; a peça da placa vira quando o gênero muda; a ficha desliza do lado de quem foi escolhido; o dado do Oráculo gira enquanto a IA escreve; o JSON que serve ganha um carimbo; o guia vira a página |
| Outras telas | cada uma abre do seu jeito (o mapa desenrola, o grimório abre com o círculo mágico, o saque estoura em moedas); comprar, pechinchar, vestir, tirar, dar, largar, identificar, sintonizar, aprender, subir de nível e cumprir objetivo têm a sua cena; no espólio concluído cada um recolhe o que ganhou, e o que fica para trás cai no pó |

**Trocar de aba ou de filtro** traz a lista do lado da aba tocada. As telas não
avisam: `TROCAS`, em `animacoes.js`, diz o que se toca, que lista muda e quais são
as peças dela. Tela nova com abas entra com uma linha ali. Digitar na busca não
anima. O cartão que guarda um painel aberto (o da missão, o do item) fica parado:
movê-lo levaria o painel junto para dentro da lista.

**Os acontecimentos** moram em `static/js/acontecimentos.js`. A barra, depois de
desenhar, chama `Acontecimentos.ver(mem, grupo)`; `comparar` acha o que mudou
desde o estado anterior e cada tipo tem a sua entrada em `CENAS` (o recado, o
desenho do selo e o gesto). Notícia importante também vira um recado curto com
selo, que aparece mesmo com as animações desligadas. Com uma tela aberta por
cima, o gesto espera ela fechar. Para avisar de algo novo: compare em
`comparar`, dê um peso na ordem e escreva a cena.

As regras da casa, que `tests/test_animacoes_navegador.py` cobra:

- **O estado certo aparece na hora.** A animação é só o caminho até ele; cortada
  no meio, nada fica fora do lugar nem escondido.
- **O combate é encenado a partir do log do motor** (`eventosNovos` acha o
  trecho novo). Evento desconhecido não quebra: só não tem cena.
- **Desligadas, nada roda.** Vale a escolha em Configurações ou, em "Seguir o
  sistema", o *reduzir movimento* do aparelho. `html.anim-on` é posto no
  `<head>`, antes do primeiro desenho.
- **Nada recebe clique, foco nem leitor de tela.**

## Espaço, altura e emoji

A altura no celular vem de `--app-height` (a área visível), nunca de `100dvh`:
com o teclado aberto, `100dvh` deixa o campo de texto atrás dele.

**Escala de espaçamento.** Havia 34 valores distintos de padding/margin/gap em
428 declarações e nenhuma variável de espaçamento: 10, 11 e 12px faziam o
mesmo trabalho, assim como 14, 15 e 16, e 24, 25 e 26. Cada elemento tinha
sido espaçado no olho, isolado dos outros. Sem ritmo comum tudo fica "quase
certo", e o olho lê a tela como apertada.

Hoje é uma grade de 4px em `:root`, e **o número do nome é o multiplicador**:
`--esp-3` = 12px. Use sempre um degrau; se nenhum servir, o problema
provavelmente é outro (alinhamento, hierarquia, tamanho de fonte) e não meio
pixel de padding.

Ficam fora da escala, de propósito:

- **1px e 2px** — fio de cabelo, abaixo da grade;
- **espaço reservado para elemento fixo ou absoluto** (a folga da barra de
  rodapé, o padding que abre lugar para o botão do olho). Ali o número casa
  com o tamanho de *outra coisa*, não com o ritmo da página;
- **margens negativas de sangria**, que são pares — mexer num lado só descola
  os dois.

Ainda há ~114 espaçamentos escritos direto no `style=` do HTML, fora do
alcance da grade. Puxá-los para classes é o passo que fecha o sistema.

**Sem emoji.** O projeto não usa emoji em lugar nenhum: interface, mensagens
do motor, instrução da IA, logs do servidor e esta documentação. Emoji muda de
desenho em cada sistema operacional, some em fontes sem suporte e dá à tela um
ar de chat, não de livro. Onde havia um, hoje há:

- **texto**, nos rótulos de botão, abas, títulos e pílulas ("Retomar
  combate", "Loja: Forja do Torbin", "Subir de nível");
- **SVG em linha**, onde o ícone é o elemento inteiro (botão de dado,
  ilustrações do login) — herda a cor do tema via `currentColor`;
- **CSS**, nos indicadores (ponto de vida do `/status`, caixa de objetivo de
  missão).

O emoji também era **sinal**: o servidor e as telas decidiam sucesso ou recusa
pelo primeiro caractere da mensagem da ferramenta. O contrato agora é em texto
— a ferramenta que recusa começa com **`Erro:`** ou **`Aviso:`**, e **`Nota:`**
indica que nada mudou (a magia já era conhecida, a opção já estava marcada).
Personagem inexistente, que antes voltava sem prefixo nenhum e passava por
sucesso nas telas, também é `Erro:`. O front reconhece linhas de rolagem pela
notação (`d20=`, `2d6:`), não por um ícone de dado. `tests/test_sem_emoji.py`
varre todos os arquivos versionados e falha se um emoji voltar; ficam
permitidos só sinais tipográficos (✕ ✓ ★ ☰ e setas simples).
