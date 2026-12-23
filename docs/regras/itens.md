[Documentação](../README.md)

# Itens e equipamento

## Armas

- `_npc_attack_dice` resolve primeiro os **ataques naturais de monstro**
  ("bite", "claw", "slam") pelo stat block gravado na ficha. Só depois cai
  para a busca de arma no SRD. Sem esse passo, esses nomes não existem em
  `/weapons/`, tomam 404 e o motor usava o fallback genérico de 1d6, o que
  achatava o dano de **todo** inimigo do jogo.
- `_fetch_weapon_data` lê o dano da arma no compêndio local de itens (ver
  abaixo), sem rede: "Espada Longa +1" é a espada longa (1d8) com +1.
- Arma **versátil** (espada longa, lança, bordão, machado de batalha) usa o
  dado maior quando a outra mão está livre: sem escudo e sem outra arma
  equipada (`_versatil_a_duas_maos`). Com o Estilo Duelo o motor mantém uma
  mão só, porque o +2 rende mais que o dado. Nas duas mãos ela também conta
  para a Grande Arma.
- `_weapon_attr` decide DEX×STR (ranged→DEX, finesse→max, melee→STR) pelas
  propriedades do SRD no compêndio. Para nome fora do SRD, as listas
  `RANGED_WEAPONS` e `FINESSE_WEAPONS` têm os nomes em português **e**
  em inglês: a arma do monstro chega do stat block como "scimitar" ou
  "shortbow", e só com os nomes em português o goblin (FOR 8, DES 14) atacava
  de cimitarra e de arco com a Força, acertando com +1 em vez do +4 do livro.
  "Rapieira" também faltava (a lista tinha "rapier"), e a rapieira do ladino e
  do bardo usava a Força. `test_atributo_da_arma.py` trava os dois idiomas.
- `ARMOR_TABLE` (nome em português → CA base e regra de DES) é derivada do
  compêndio. `_armadura_na_tabela` aceita o nome em inglês, o bônus mágico
  ("Cota de Malha +1", "Escudo +2") e o item mágico feito de armadura
  ("Placas Anãs"); `_recalculate_ca` soma o +N da armadura e do escudo.

### A arma que a história inventou (`rpg/itens_proprios.py`)

A "Lâmina do Crepúsculo" causava 1d6 sem tipo, qualquer que fosse a
descrição. Agora `itens.arma` procura o item na campanha aberta (mochilas,
saque no chão, lojas) e lê dele o golpe. O que manda mais vem primeiro:

1. **nome exato do SRD**: o SRD decide, e a descrição não mexe;
2. **o dado na descrição**: "1d10 cortante, versátil (1d12)". O dado extra
   ("+1d6 de fogo") continua sendo extra;
3. **a arma que ela diz ser**: "conta como espada longa", com as propriedades
   e a proficiência da original;
4. **a família do nome**: lâmina e katana são espada longa, estilete é adaga,
   mosquete é 1d12 à distância. É um palpite, e o `add_item` avisa o Mestre.

"Espada Longa de Vhar" é espada longa até a descrição dar outro dado. O teto é
1d12 ou 2d6, o das maiores armas do SRD. "1d8 cortante, versátil" não é mais
cobrado como efeito a balancear; "+3 no ataque" continua sendo. Nenhuma
ferramenta nova: o Mestre escreve a descrição que já escrevia, e o `add_item`
responde com o que o motor entendeu. `itens.arma_do_srd` é a consulta pura ao
compêndio. Testes em `test_itens_proprios.py`.

## O compêndio de itens (`rpg/itens.py`)

Os itens do SRD 5.1 em tabela local, como as magias: 37 armas, 12 armaduras e o
escudo, o equipamento de aventura, as ferramentas, as mercadorias, os venenos
e 255 itens mágicos. Os dados ficam em `rpg/dados/srd_itens.json`, gerado por
`scripts/gerar_itens.py` a partir do Open5e v2 (`scripts/srd_bruto/`) e de
`scripts/srd_itens_pt.json` (nomes em português, apelidos, as bases das armas
e armaduras mágicas e cada correção com o seu porquê). Toda correção vai para
`scripts/srd_itens_relatorio.txt`, e `test_o_gerador_reproduz_o_compendio`
confere que o JSON versionado é o que o gerador produz.

Antes, o motor sabia de itens por umas quinze tabelas feitas à mão, cada uma
com um pedaço, e completava o resto perguntando ao Open5e v1 em tempo de jogo,
com nome em português. Medido antes da troca:

- sem rede, **toda** arma causava 1d6 (a tabela local tinha o preço, não o
  dano); com rede, "Espada Longa +1" também causava 1d6 + 1, porque o "+1"
  quebrava a busca, e a arma mágica batia menos que a comum;
- Mangual, Maça-Estrela, Azagaia, Machadinha e Rede não tinham tradução;
- "Lança" e "Lança Curta" contavam como armas de duas mãos (perdiam o Duelo
  e ganhavam a Grande Arma);
- armadura e escudo mágicos não equipavam, e "Chain Mail" equipava como
  CA 10 + DES inteira (a busca aceitava o primeiro resultado sem conferir);
- tocha, corda, ração e a Poção de Cura não tinham preço;
- a Mochila e a Loja faziam até duas consultas de 4 s por item desconhecido.

O Open5e v2 também erra: o chicote vinha sem Acuidade, a machadinha sem
Arremesso, a besta pesada sem Munição, a besta leve sem Duas Mãos, o tridente
com Duas Mãos e a espada curta como cortante. As correções estão no arquivo de
revisões, conferidas contra a tabela de armas do SRD 5.1.

Como um nome vira item: o bônus sai do nome primeiro ("+1", "(+2)"); depois
o nome exato (português, inglês, apelido, sem acento, plural ou singular, com
ou sem o parêntese: "Rações", "Ração (1 dia)", "Flechas (20)"); para arma e
armadura, o item mágico feito delas (a Defensora é uma espada longa +3); por
fim a arma ou armadura **dentro** do nome, a mais longa primeiro ("Espada Curta
de Prata", "Cota de Malha de Mithral"). Item conhecido que não é arma (o
Bastão Imóvel) não vira arma por ter "bastão" no nome.

O editor de ficha busca itens no compêndio (`/api/dnd/items/search`), com
nome e resumo em português.

## Equipamento mágico, sintonização e proficiência

O Anel de Proteção, o Manto Élfico e as Manoplas de Força de Ogro eram nomes na
mochila: o motor sabia a raridade e não aplicava nada. O mago vestia placas e
brandia um machado grande com a proficiência inteira, e um espadão dividia as
mãos com um escudo.

- **Slots.** Além dos cinco de sempre, `anel_1`, `anel_2`, `capa`, `botas`,
  `luvas`, `cabeca` e `cinto`. O slot de cada item mágico vem do compêndio
  (`SLOT_POR_NOME` em `gerar_itens.py`); item fora do SRD vai pela primeira
  palavra ("Capa de Viagem"). A lista é uma só: `SLOTS` em `rpg/itens.py` e
  `SLOTS_DE_EQUIPAMENTO` em `utils.js` (`test_espacos_de_equipamento` confere
  que batem). A Mochila, a ficha do herói, o "Editar Ficha Completa", o
  editor da campanha, o assistente e a importação mostram os doze, vazios
  inclusive; toda ficha nova (personagem, NPC, monstro, criatura) nasce com
  eles, e a ficha gravada antes ganha os que faltam ao carregar. Na proteção
  da ficha em jogo, espaço ausente, `None` e vazio contam igual: só vestir
  pelo editor (sem o Modo de correção) é barrado.
- **Mãos.** Duas, não três (`_conflito_de_maos`): arma de duas mãos não divide
  a mão com escudo nem com outra arma, e duas armas não cabem com um escudo.
- **Sintonização.** `attune_item` / `end_attunement`, e os botões na Mochila
  (sintonizar custa uma hora no relógio, como identificar; não dá no meio da
  luta). No máximo três itens; o que o SRD pede ("by a cleric", "by a
  spellcaster") é cobrado. Sintonizar também identifica. Largar o item desfaz a
  sintonia. Sem sintonia o item não faz nada: a Defensora é uma espada longa e
  a Armadura Demoníaca, uma armadura de placas.
- **Efeitos.** Os itens têm o efeito no compêndio (`efeito` em
  `srd_itens_pt.json`), no mesmo formato dos efeitos de combate, e por isso valem
  nos mesmos lugares: `_efeitos` acrescenta os dos itens vestidos e
  sintonizados (`_efeitos_dos_itens`), sem gravá-los na ficha. CA (Anel e Manto
  de Proteção, Braçadeiras de Defesa sem armadura), salvaguarda e teste (Pedra
  da Sorte), atributo (Manoplas, Cintos de Gigante, Amuleto da Saúde, que mexe
  na vida máxima; o valor de antes volta quando o item sai), resistência
  (Anel e Armadura de Resistência pelo tipo do nome), imunidade (Periapto
  contra Veneno), vantagem em perícia (Manto e Botas Élficas, Olhos da Águia),
  visão no escuro (Óculos da Noite), deslocamento mínimo (Botas de Passos
  Largos), Resistência à Magia (Manto), dano de arco (Braçadeiras de
  Arquearia), crítico que vira acerto (Adamante) e o dano extra das armas
  (Língua de Fogo; Matadora de Dragões só contra dragão). Dois itens iguais
  não somam.
- **Proficiência** (só o grupo; NPC e monstro usam o stat block). Armadura
  sem proficiência: desvantagem em ataque, teste e salvaguarda de FOR e DES,
  e nada de conjurar. Arma sem proficiência: o ataque não soma o bônus. As
  tabelas são as da classe e da raça (elfo e anão), mais "Treinamento em
  Armadura Pesada" e "armas marciais" nas habilidades da ficha; a Cota Élfica
  é proficiente para qualquer um.
- **Armadura que pesa.** Desvantagem em Furtividade, e -3 m sem a FOR pedida
  (o anão não sente). A de mithral não tem nenhum dos dois.

## O que cada item faz (`rpg/itens_em_uso.py`)

O motor conhecia poção, pergaminho e varinha que conjura; a Trompa da Explosão,
a Espada Dançante, os venenos e os estrepes eram nome e raridade. Hoje cada item
do SRD tem a sua regra, ou a decisão de ser do Mestre, em
[Itens, um a um](itens-um-a-um.md). A regra vem dos dados
(`scripts/srd_itens_pt.json`), em dois campos:

- `efeito`: o que vale com o item vestido, empunhado ou sintonizado;
- `uso`: o que se faz com ele de propósito. `magias` são do compêndio, e
  `poderes`, tudo o que não é magia. O formato está no começo do módulo.

Pontos do motor que leem esses campos: o ataque (`no_golpe`, `depois_do_golpe`,
`bonus_contra`), a CA (`ca_contra`), o dano (`amortecer`, `fator_de_dano`), a
salvaguarda (`depois_de_falhar`, `aura_contra_magia`), o começo do turno, o
relógio e o amanhecer. Item novo com campo que já existe não pede código.

O que a revisão achou de errado no que já existia:

- A adaga, a machadinha e a lança não podiam ser arremessadas na zona vizinha: o
  motor as recusava como corpo a corpo.
- A besta atirava de novo na mesma ação com Ataque Extra. Agora é um tiro por
  ação, e o outro ataque pode ser com outra arma.
- Halfling e gnomo brandiam arma pesada sem desvantagem; a lança de montaria, a
  pé, dividia a mão com o escudo.
- A rede e o dardo alcançavam qualquer zona. Vale o alcance máximo da arma, uma
  zona a cada 9 m.
- Magia de item que pede uma escolha (Metamorfose, Telecinésia) não saía pela
  tela de combate.
- O Cajado do Fogo e o do Gelo não davam resistência; os cajados do Poder, do
  Mago e da Floresta não somavam +2 no ataque mágico; Mísseis Mágicos feriam
  quem usa o Broche Protetor.
- Vestia-se armadura no meio da luta, de graça.

## Consumíveis: poções, pergaminhos, varinhas e cajados

Antes só a Poção de Cura (e a de resistência) fazia alguma coisa. A Poção de
Força do Gigante, o pergaminho de Bola de Fogo e a Varinha de Mísseis Mágicos
eram "efeito desconhecido — descreva em Ação Livre".

- **Poções do SRD** (campo `uso` em `srd_itens_pt.json`): Força do Gigante (a
  FOR do gigante por uma hora, pela mesma conta dos atributos de item, e volta
  quando a hora passa), Velocidade (Pressa até o fim da luta; fora dela não se
  bebe), Heroísmo (10 PV temporários e Bênção), Invisibilidade, Crescimento e
  Diminuição, Voo, Escalada, Forma Gasosa, e a Poção de Veneno, que parece de
  cura. As narrativas (Clarividência, Respirar na Água) gravam o efeito com a
  nota para o Mestre. Bebe-se pela Mochila ou pela tela (`_beber_pocao`).
- **Varinhas e cajados com cargas** (16 itens): as magias deles aparecem no
  botão Habilidade da tela tática como "Bola de Fogo (Varinha de Bolas de
  Fogo)", com o contador de cargas e os círculos acima (cada carga a mais),
  e passam pelo mesmo seletor de alvo das magias da ficha. O nome que viaja é
  "Magia [Item]", e `combat_action` manda para `_conjurar_do_item`, que
  chama o mesmo `use_ability` dentro de `_conjurando_pelo_item`: a CD e o
  ataque passam a ser os do item quando ele tem (Varinha de Bolas de Fogo: CD
  15), quem não conjura usa o melhor atributo mental, e o círculo é pago com
  cargas, não com mana. Item que pede sintonia só aparece sintonizado. A última
  carga, num 1 no d20, desfaz a varinha. As cargas voltam ao amanhecer (6h,
  `_recarregar_itens` em `advance_time`), até o máximo.
- **Pergaminhos de magia** ("Pergaminho de Bola de Fogo", "Pergaminho de
  Magia: Teia"): CD e ataque pelo círculo (13/+5 a 19/+11). Só lê quem tem a
  magia na lista da classe (ou o ladino com Uso Mágico de Itens); acima do
  círculo que alcança, teste de Arcanismo CD 10 + círculo, e na falha o
  pergaminho se desfaz à toa.
- Fora da luta, o Mestre usa `use_magic_item` (o Cajado da Cura depois da
  briga, a Varinha de Detectar Magia).
- **Equipamento de aventura:** o Kit de Curandeiro estabiliza quem está caído,
  sem teste (10 usos); o Frasco de Óleo aceso é arremesso de 5 de fogo. Item
  comum do SRD sem uso no motor (o pergaminho em branco) deixou de aparecer como
  consumível desconhecido.
- **Consumível inventado** (`itens_proprios.ler_consumivel`): a descrição
  também vale aqui. "Explode: 3d6 perfurante, CD 14 DES, metade no sucesso"
  rola a salvaguarda e o dano; "quem falha fica Cego por 2 turnos" aplica a
  condição pelo prazo; "restaura 2d4+2" cura, na luta e na mochila. Tetos: 4d8,
  CD 19, dez turnos. O que fica na mão depois de usado (amuleto, varinha, "por
  dia") nunca é gasto por esse caminho, e o que não diz nada segue travado.
- **Munição e arremesso:** depois da luta volta metade das flechas, virotes,
  balas e agulhas gastas; a arma de arremesso jogada de longe (a azagaia na
  zona vizinha) sai da mão e é recolhida no fim da luta. `end_combat` diz quem
  recolheu o quê.
- **Saque sugerido pelo motor** (`saque.sugerir_saque`): o que os inimigos
  caídos carregavam — as armas do stat block, a armadura (o `armor_desc` do
  Open5e, que `spawn_monster` passou a gravar), o inventário, um punhado da
  munição — e moedas pelo ND, numa escala própria do jogo, só para quem vive
  como gente (fera, limo, planta, constructo e elemental não carregam moeda).
  Vai no resumo da vitória como uma chamada pronta de `offer_loot`, que o
  Mestre ajusta; fora da luta, `suggest_loot`.
- **Item mágico disfarçado:** "o que se vê = o que é" em `offer_loot` e
  `add_item` ("Anel de prata com runas = Anel de Proteção"). O grupo leva o
  anel de prata; nada na Mochila, no saque ou na ficha mostra o nome
  verdadeiro. Identificar ou sintonizar revela (`_revelar`): o item ganha o
  nome no inventário, nos slots e na sintonia. Até lá ele é o que parece — o
  anel não protege, a poção não se bebe pelo efeito (prova-se um gole para
  saber).
- **Dar a…:** `give_item` (ferramenta do Mestre) e o seletor na Mochila passam
  um item entre o grupo, com tudo o que ele tem (cargas, usos); sai do corpo
  de quem deu, e quem recebe vê o aviso da carga. Fora da luta.
- **Platina e electro:** `offer_loot(platinum=, electrum=)`, `modify_currency`
  ("platina", "electro"), a divisão do saque e as telas. A compra paga com
  ouro, prata e cobre; a platina só se quebra (e vira troco) quando eles não
  bastam.
- **Rede:** o acerto não fere, prende (Contido, "Preso na rede" na tela); o
  botão Escapar vale para ela (FOR CD 10, uma ação), e o inimigo preso tenta
  escapar sozinho.
- **Munição mágica:** a Flecha +1 vira uma opção da arma na tela ("Arco Longo
  (Flecha +1)"): soma +1 no ataque e no dano e é a que se gasta; sem escolha,
  sai a flecha comum.
- **Óleos:** Afiação (a arma fica +3 por uma hora), Escorregadio (oito horas
  sem ficar Contido, Agarrado ou Imobilizado, e solta quem já estava) e
  Etereidade (narrado). A Mochila oferece "Aplicar".
- **Cajado do Poder** (Bola de Fogo e Relâmpago no 5º círculo, +2 na CA e nas
  salvaguardas), **Cajado do Mago** (Bola de Fogo e Relâmpago no 7º; Luz,
  Detectar Magia e outras à vontade; vantagem contra magia), **Colar de Bolas
  de Fogo** (1d6+3 contas que não voltam nem desfazem o colar) e **Varinha das
  Maravilhas** (um d100 nas faixas da tabela do SRD, com as palavras do jogo:
  às vezes uma magia pelo motor, às vezes só a cena para o Mestre narrar).
- **Rações:** o descanso longo come uma ração. A conta só começa quando o
  personagem come a primeira (mesa que não anda com ração não é cobrada);
  daí em diante, sem ração, conta os dias, e passado o limite do 5e (3 + mod.
  de CON) cada dia dá um nível de exaustão.
- **Defeito do lote 2 corrigido aqui:** `end_combat` regravava a lista de
  efeitos a partir de `_efeitos`, que inclui os efeitos dos itens vestidos; o
  Anel de Proteção ficava gravado na ficha e valia sem o anel.

## Camada de acesso ao SRD (`rpg/open5e.py`)

Todas as consultas ao Open5e passam por um módulo único, em vez de
`requests.get` soltos espalhados pelo motor:

- **Sessão reaproveitada** com pool de conexões e retry/backoff em
  transitórios (429/5xx), em vez de um handshake TLS novo por consulta.
- **Cache em memória + disco** (`.cache/open5e.json`). O SRD é estático: um
  goblin é o mesmo goblin para sempre. Quatro spawns repetidos caem de
  ~2,8 s para ~1 ms, e isso acontece **dentro** do tempo de resposta do chat.
- **Cache negativo curto**: "bite" não é arma do SRD e nunca será. Sem ele,
  todo ataque de monstro repetiria o mesmo 404 no caminho quente. Erro de
  *rede*, ao contrário, não é cacheado: um timeout é transitório e a próxima
  chamada tenta de novo.
- **Modo offline** (`open5e.offline()`, env `RPG_SRD_OFFLINE=1`) para testes
  e para rodar sem rede.
- **`open5e.stats()`** expõe hits/misses/erros. Antes, quando a API caía, o
  motor degradava em silêncio para 1d6 e CA 12 e ninguém ficava sabendo.

Os call sites usam `from open5e import http as _req`: a resposta expõe
`.ok` e `.json()`, então trocar a camada não mexeu na lógica de ninguém.

## Inventário e moedas

- `add_item`, `remove_item`, `list_inventory`.
- `equip_item` recalcula CA via `_recalculate_ca`.
- Sem armadura, a CA é a maior entre 10 + DES e o que as habilidades põem no
  lugar dela: Defesa Sem Armadura (bárbaro 10 + DES + CON; monge 10 + DES +
  SAB, e nenhuma delas com armadura vestida) e Resistência Dracônica
  (13 + DES). O escudo soma +2 depois, e é justamente ele que desliga a do
  monge. `learn_ability` recalcula quando concede uma dessas duas: antes a CA
  só mudaria quando o personagem vestisse ou tirasse alguma coisa.
- `modify_currency(char, "ouro"|"prata"|"cobre", amount)`.
- `add_item` confere **todo** item no compêndio (antes, só o de nome mágico,
  porque a consulta custava rede: a Bolsa de Contenção passava direto). Item
  mágico do SRD entra com tipo e raridade e **por identificar**, menos o comum
  (a Poção de Cura); o que sai da loja já vem identificado. A pilha é pelo
  nome sem caixa e sem acento ("Pocao de cura" e "Poção de Cura" eram duas),
  e quantidade negativa é recusada; com 0, só se troca a descrição de um item
  que o personagem já tem (o ferreiro que tempera a lâmina).
- `identify_item` devolve ao Mestre o nome no SRD, tipo, raridade e o texto do
  SRD em inglês, para ele narrar em português. A Mochila nunca grava esse
  texto: a descrição do item é a do mestre, ou uma linha em português
  ("Anel — raro, requer sintonização."). Pela Mochila, identificar custa o que
  custa no 5e: a poção, um gole; o resto, uma hora estudando o item (o relógio
  anda), e não dá no meio da luta.
