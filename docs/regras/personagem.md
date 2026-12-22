[Documentação](../README.md)

# Personagem em D&D

## Modo D&D, mecânicas

`tools_dnd.py` (~7900 linhas, 38 ferramentas + helpers) é o motor de regras D&D 5e
(usa a variante oficial de Pontos de Magia do DMG p.288 no lugar de spell
slots; casos comuns cobertos). Resumo:

## Criação de personagem

`create_character_sheet(name, classe, raca, força, destreza, …, nivel=1)`:

- Calcula HP correto **nível-a-nível** (max no nível 1 + roll por nível).
- Aplica **bônus raciais** do Open5e (`_apply_race_bonuses`), ajusta HP pelo
  delta de CON corretamente (não mais reseta nível 1).
- Aplica **habilidades de classe** de todos os níveis até o informado
  (`_apply_class_features` + `CLASS_LEVEL_FEATURES`).
- Aplica **magias iniciais** da classe (`_apply_initial_spells`, com fallback
  ao Open5e).
- Calcula proficiência por nível (`_proficiency_bonus`).
- Sheet completa: 6 atributos, HP/MP/CA, equipamentos, condições, moedas, etc.
- Entrega o **kit inicial** da classe (`KIT_INICIAL`): armadura, escudo e
  arma vestidos por `equip_item` (a CA sai da mesma `ARMOR_TABLE` do resto do
  jogo), poções, pacote e 10 po e 5 pp, as mesmas moedas do wizard. Antes a
  ficha nascia de mãos vazias (CA 10, sem arma, 0 de ouro) e dependia de o
  mestre lembrar de `add_item`; uma clériga recrutada no meio da campanha
  entrou na luta sem armadura. O kit é o padrão de cada classe no wizard (a
  primeira opção de cada escolha), com duas diferenças: a peça vestida
  também vai para a mochila, porque `equip_item` só veste o que está nela, e
  mago e feiticeiro não levam armadura. Classe fora da tabela ganha adaga,
  pacote e poção; `npc` não ganha nada.
- Quem já carregava itens fica com eles (sem kit), e um NPC que já existia
  sem ficha mantém local, atitude, o que o grupo sabe e se é do grupo. Antes
  o personagem inteiro era trocado por um dict novo e isso sumia.

## Raças / classes (Open5e)

- Classes suportadas em `CLASS_DATA`: bárbaro, guerreiro, paladino,
  patrulheiro, bardo, clérigo, druida, monge, ladino, mago, feiticeiro,
  bruxo, arcanista.
- Cada classe tem hit_die, mana_per_level, mana_stat, saving throws
  proficientes.
- Raças resolvidas via Open5e (`_fetch_race_data`); fallback offline em
  `_RACE_BONUS_FALLBACK`.

## XP / Level-up

- `grant_xp(char, amount, reason)`, aplica e dispara level up automático
  (HP, proficiência, mana, class features, threshold). Loop interno até
  consumir todo o XP excedente.
- Safety net (`_check_all_level_ups`) roda no servidor, se a IA esqueceu de
  conceder XP, aplica o level up de qualquer forma.
- **XP por derrota é uma vez por personagem.** Ao reabrir uma campanha, o
  grupo ganhava de novo o XP de um monstro já derrotado e já pago: o mestre
  relia o recap da tela tática ("conceda XP a cada membro do grupo") e
  obedecia. `grant_xp` agora procura no motivo os inimigos fora de combate
  que ele cita (`_derrotados_citados`: nome inteiro ou a primeira palavra do
  nome, então "vitória sobre o espreitador" cita o Espreitador das Sombras).
  Cada inimigo guarda em `xp_concedido_a` quem já recebeu por ele. Se todos
  os citados já pagaram aquele personagem, a resposta é `Aviso:` e nada é
  somado. Motivo sem inimigo citado (missão, marco narrativo) não tem trava.
  A outra metade da correção está na retomada: veja
  ["O recap não é fala do jogador"](../telas/combate.md#o-recap-não-é-fala-do-jogador).

## Talentos / ASI

- `choose_feat(char, feat_name)`, busca no SRD, valida pré-requisitos
  (ability score mínimo), aplica.
- `set_stat(char, stat, value)`, usado para ASI (+1/+1 ou +2). Recalcula
  derivados automaticamente: HP por CON, mana pelo atributo de conjuração e
  a CA por DES — e também por CON ou SAB, que entram nela pela Defesa Sem
  Armadura. O mesmo vale para `apply_asi`.

## Subescolhas de habilidade e arquétipos

Muitas habilidades de classe são "escolha 1 de N". Duas tabelas em
`tools_dnd.py` cobrem isso:

- **`FEATURE_VARIANTS`**, features com variante direta: Estilo de Combate
  (Arquearia, Defesa, Duelo, Grande Arma…), Inimigo Favorecido, Explorador
  Natural, Metamagia, Invocações Sobrenaturais.
- **`ARCHETYPE_FEATURES`**, 13 arquétipos de classe (Campeão, Mestre de
  Batalha, Berserker, os 8 domínios de clérigo, as 8 tradições de mago,
  etc.) com **sub-features que escalam por nível** (~200 entradas).

`set_feature_choice(char, feature, escolha)` grava a escolha em
`sheet.feature_choices`; ao escolher um arquétipo, concede automaticamente
as sub-features liberadas no nível atual. Em level-up, `_apply_class_features`
materializa as novas sub-features do arquétipo.

**Efeitos ligados ao motor de combate** (não só descrição):

- Estilo de Combate, Arquearia (+2 atk à distância), Defesa (+1 CA),
  Duelo (+2 dano), Grande Arma (re-rola 1s/2s no dado de dano).
- Inimigo Favorecido, +2 dano contra o tipo de criatura escolhido.
- Crítico Aprimorado / Superior (Campeão), faixa de crítico vai a 19-20 / 18-20.
- Golpe Divino (domínio de clérigo), +1d8 (2d8 no nv. 14) 1×/turno.
- Resistência Dracônica (feiticeiro), CA sem armadura = 13 + DES.
- Defesa Sem Armadura (bárbaro e monge), CA sem armadura = 10 + DES + CON
  (bárbaro, pode usar escudo) ou 10 + DES + SAB (monge, que perde a
  habilidade se pegar um escudo).

O **modo de alvo** de cada habilidade (`self` / `pool` / `single`) é
derivado do campo `alcance` que vem do Open5e, não de listas hardcoded.
O picker de variante aparece no editor de campanha e no wizard.

## Descrições de habilidade de classe

`CLASS_FEATURE_DESCS` cobre as **126 habilidades** de classe do SRD com
descrição mecânica real (cada feature de `CLASS_LEVEL_FEATURES` tem entrada,
sem cair num texto de fallback genérico).

## Quem tem ficha (`rpg/fichas.py`)

Ficha é de quem luta. O grupo sempre tem. O vilão da missão rápida também, e ela
nasce com o roteiro. O resto (o taverneiro, quem dá a missão) não tem, até o dia
em que a luta chega nele: aí `roll_initiative` cria uma na hora, conforme quem
ele é.

| Quem entra na luta sem ficha | O que ganha |
|---|---|
| está por trás da missão rápida | ficha de chefe, pelo perigo da missão: dois golpes por turno e um poder de recarga |
| inimigo que o roteiro prevê | a que o roteiro descreve (fraca, média ou forte) |
| chefe, líder, lorde | luta difícil para o grupo, com dois golpes e um poder |
| capitão, cavaleiro | luta média |
| guarda, bandido, soldado | no máximo nível de desafio 1/4 |
| taverneiro, camponês, criança | 4 de vida |
| o nome não diz nada | a genérica de antes, com 12 de vida |

O nome e o papel da pessoa decidem; da descrição, só o começo, que diz quem ela é
e não com quem anda. Vida, defesa e dano saem da tabela de nível de desafio.

O módulo também lê as listas de nomes. "Zix, o Rabiscador" era partido na vírgula
em dois inimigos genéricos, e a ficha verdadeira ficava fora da luta. Agora o
nome que a campanha conhece não se parte, e "Zix" é a mesma pessoa.

## NPCs

- `spawn_monster(slug, display_name, quantity)`, stats reais Open5e.
  `_extract_monster_attacks` lê o bloco de ações e grava na ficha **todos os
  ataques com seus dados** (`ataques`) e quantos golpes o **Multiattack**
  concede. A ação "Multiattack" em si é descartada como golpe: a descrição
  dela contém "melee attacks:" (Bandit Captain: *"makes three melee attacks:
  two with its scimitar…"*), e sem essa guarda ela virava a arma principal
  sem dado, de volta ao 1d6. O filtro confiável é o `+X to hit`, presente em
  todo ataque real do SRD e ausente em descrições que só citam ataques.
- `recruit_character(npc, role)`, bloqueia recrutamento de NPCs com 10+
  níveis acima do grupo (narrativamente impossível); aviso a partir de 5.
- `set_npc_strategy` / `execute_npc_turn`, turno automático de NPC com
  estratégias (agressivo, tático, covarde, aleatório, suporte, **atirador**).
  Covarde foge quando HP<25%; atirador recua uma zona quando o corpo a corpo
  o alcança, e leva o ataque de oportunidade por isso.
- **Suporte cura de verdade.** A estratégia estava documentada como "cura
  aliados com HP < 50%" desde sempre e nunca curou ninguém: caía no `else` e
  atacava. Agora procura a magia de cura na ficha, confere mana e trata o
  aliado mais ferido.
- **O inimigo abre a própria mochila.** Com metade da vida ou menos, bebe a
  poção de cura que estiver com ele (`_npc_beber_pocao`) antes da jogada do
  turno. Beber é Ação Bônus, então o ataque continua acontecendo, e a poção
  passa pelo mesmo `combat_action` da tela do jogador: mesmo dado, mesmo teto
  de exaustão, mesma baixa na unidade. Antes o turno do NPC nunca olhava o
  inventário — um bandido morria com a poção no cinto.
- **A atitude no balcão.** `open_shop(..., owner="Torbin")` guarda quem
  atende, e o preço passa pela relação dele com o grupo: a mesma escala do
  teste social, 5% a cada 20 pontos, teto de 25% para os dois lados. Desconto
  na compra, ágio na venda; `buy_item` e `sell_item` cobram e pagam por ela, e
  a tela do balcão mostra o preço pedido com a tabela ao lado e diz de onde
  vem a diferença. Sem dono, a loja cobra a tabela para todo mundo.
  A ficha do personagem ganhou o estoque de quem atende (evita a viagem até a
  tela da loja, que só abre no local dela) e a lista do que a atitude vale em
  número — antes ela dizia "leal" e o jogador não sabia o que ganhava com
  isso. `test_atitude_no_preco.py` (14) e
  `test_atitude_no_preco_navegador.py` (5).
- **As últimas cenas com ele**, bloco próprio na ficha do personagem. Os
  eventos em que ele aparece já entravam na lista de Ligações, oito de uma
  vez, das mais antigas para a frente e só com resumo e local: quem tinha
  acabado de falar com o ferreiro lia primeiro o encontro de três capítulos
  atrás. Agora são as cinco mais recentes, da última para trás, com o
  capítulo e a consequência que `save_event` grava — e a ficha diz quantas
  existem ao todo. É o que o jogador quer lembrar antes de falar com alguém
  de novo.
- **Pechincha** (`haggle`, botão na tela do balcão): um teste de Persuasão
  contra o lojista, UMA vez por visita ao local. Passando, a loja cobra 10%
  menos até o grupo sair dali; falhando, o preço fica como está; tirando 1 no
  dado, o lojista se ofende, cobra 5% a mais e perde 5 de atitude. A CD (13)
  sobe ou desce com a relação, como em qualquer teste social, e a
  proficiência da classe em Persuasão entra na rolagem. Antes barganhar era
  conversa solta: o jogador pedia desconto no chat e o mestre decidia de
  cabeça, sem a perícia do personagem entrar na conta.
- **Atitude** (`adjust_attitude`, `get_attitude`, `list_attitudes`): o que
  cada NPC sente pelo grupo, de -100 (hostil) a +100 (leal), com histórico
  curto do motivo de cada mudança. Antes isso não existia em lugar nenhum —
  ficava no texto livre de `notes`, se o mestre escrevesse. E tem peso
  mecânico: cada 20 pontos valem 1 de CD nos testes sociais contra aquele
  NPC, com teto de ±5. Vive em `rpg/tools.py`, fora do filtro do motor:
  atitude é matéria de romance e de mistério tanto quanto de masmorra.
