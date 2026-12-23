[Documentação](../README.md)

# Tela de combate tática (Pergaminho Épico)

Quando `combat_mode == "tela"`:

- A IA monta a cena → chama `roll_initiative` → `is_active` vira true.
- O cliente (`combat.js`) detecta via `Combat.sync()` (chamado em
  `renderMemory` após qualquer tool de estado).
- Um overlay full-screen abre no tema **"Pergaminho Épico"** (paleta
  creme/dourado/vermelho, Playfair Display + Lora): cabeçalho com título e
  a ordem de iniciativa em pílulas; campo de batalha **heróis × Vs ×
  inimigos** com cards de HP/MP; painel inferior dividido em **ações** +
  **Diário de Combate**; modal sobreposto no fim da luta. Responsivo,
  em telas estreitas vira coluna única.

## O que o jogador vê

```
┌── Rodada 3 │ Valerius › Goblin 2 › Elara ▶ ──────────────┐
│                                                            │
│           Goblin 2          Goblin 3                       │
│           HP 4/7            HP 7/7                         │
│                                                            │
│                                                            │
│   Valerius           Elara ▶                               │
│   HP 18/24 MP 7/7    HP 8/11 MP 10/10                      │
│                                                            │
│ ┌── Log ────────────────────────────────────────────────┐  │
│ │ [R3] Valerius → Goblin 2 (Espada Longa): d20=15 +3+2 │  │
│ │      = 20 vs CA 14 • ACERTO • dano [5]+3 = 8 → HP 12→4│  │
│ │ [R3] Goblin 2 → Elara: d20=8 +1 = 9 vs CA 16 • ERROU │  │
│ └──────────────────────────────────────────────────────┘  │
│                                                            │
│ Sua vez: Elara , Ação ● Bônus ● Movimento ● Reação ●      │
│ [Atacar] [Habilidade] [Item] [Mover]                       │
│ [Defender] [Fugir] [Ação Livre] [Encerrar]                 │
└────────────────────────────────────────────────────────────┘
```

Quando a luta tem lugares, o campo vira um **mapa**: cada lugar com o seu chão,
ligado aos outros por caminhos pontilhados, com as fichas em cima. No celular o mesmo mapa fica em pé. O motor manda tudo pronto em
`snapshot.campo` (`campo.para_a_tela`: coluna e linha de cada lugar, caminhos
e aonde quem está na vez chega); `static/js/campo.js` só desenha, e
`posicionarNoMapa`, em `combat.js`, põe as fichas.

Embaixo, o painel **O lugar** mostra a regra de onde está quem joga, quem está lá e
aonde se vai dali. Tocar noutro lugar troca o painel; no computador ele divide o espaço com o Diário.

**O cenário se monta** na abertura (`Anim.montarCenario`): o chão entra lugar por
lugar, os caminhos se desenham e as fichas chegam por último. Dá
para jogar antes de terminar, e com as animações desligadas ele já aparece inteiro.

## As cenas de palco

A luta acontece no mapa. Em cinco momentos um palco abre por cima dele, por uns três
segundos, com os personagens de corpo inteiro (`static/js/cenas.js`):

| Cena | Quando |
|---|---|
| Abertura | A luta começa: os dois lados frente a frente, no cenário do lugar |
| Chefe | O chefe está na luta desde o começo (no lugar da abertura) ou chega no meio dela |
| Acerto crítico | De qualquer lado, com o dano |
| Herói que cai | Um personagem do grupo chega a 0 de vida |
| Golpe final | O último inimigo tomba, antes da tela de resultado |

- **Uma por lance**, a mais importante: golpe final, queda, chefe, crítico. Acerto
  comum nunca abre cena.
- **Nada espera por ela.** O mapa já está com o resultado certo embaixo, os botões
  continuam valendo, e uma ação nova tira a cena da frente. O turno do inimigo e a tela
  de fim é que esperam ela acabar (`depoisDaCena`, em `combat.js`). Toque, Pular ou Esc
  a encerram, e o mapa mostra o lance em seguida.
- **Escolha em Configurações → Cenas de luta**: todas, só abertura e chefe, ou nenhuma
  (`rpg_cenas`, guardada no aparelho). Sem animações, não há cena. Quem volta no meio
  de uma luta não vê a abertura.

**De quem é cada figura** (`rpg/figuras.py`): são 30 desenhos. O herói usa o da classe
(com arco ou besta na mão, o arqueiro) e a cor que ele já tem no jogo; cabelo e pele vêm
da descrição, quando ela diz. O inimigo usa o do nome ("Lobo Sombrio" é fera), depois o
do tipo no compêndio, a descrição e a arma. Quem não combina com nada entra como uma
ficha redonda com a inicial.

**Quem é o chefe**: o vilão da missão rápida; quem tem ação ou resistência lendária ou
covil; quem tem cargo no nome (capitão, rei, líder); ou quem tem o dobro da vida do
segundo inimigo mais forte. Se está sozinho, quem tem perto da vida do grupo inteiro.

**A fala do chefe** só aparece quando a narração que abriu a luta diz de quem ela é
("— Peguem todos! — rosna o Capitão"). Na dúvida ele entra calado.

Para uma figura nova: o desenho em `FIGURAS` (`cenas.js`), o nome em `PESSOAS` ou
`CRIATURAS` e as palavras que levam a ela (`figuras.py`). `tests/test_figuras.py`
confere que os dois lados batem, e que todo cenário do campo tem o seu telão.

## Como se joga

**Mover é tocar na zona**, como atacar é tocar no alvo: escolhido o Mover, as
zonas ao alcance acendem com "Ir para…" e valem por inteiro, mesmo em cima de
quem já está lá (roxa, quando custa a Ação da Disparada). O teclado chega
nelas com Tab, e a lista de botões continua ao lado. Passagem que um inimigo
fecha aparece riscada, com o motivo. A zona que custa a Ação
pergunta antes: dá para parar na do meio e ainda atacar.

**Raios e dardos, um por um.** No Raio Ardente e nos Mísseis Mágicos, cada toque no
alvo é um raio, e a lista diz para onde vai cada um ("Raio 3: toque num alvo"). O
diário da luta mostra o que aconteceu com cada alvo, e não só a soma: "Vaca
Necrótica: 2 raios, 1 acertou, 10 de dano, HP 45→35/45 • Boi Sombrio: 1 raio, errou"
(`_o_que_mudou`, que vale para toda habilidade que mexe na vida de alguém).

**A pastilha do turno muda com a habilidade.** Depois do Surto de Ação ela diz "2
Ações". A Velocidade põe mais uma, "Ação veloz", que só ataca, corre, desengaja ou
esconde. Quem ganhou outro turno (Parar o Tempo, Reflexos do Ladrão) vê "Turno +1".
O herói caído mostra as marcas do teste contra a morte.

**Alvo longe demais fica apagado.** Na escolha do alvo, quem está fora do alcance em
zonas não acende, e o motivo aparece ao passar o mouse. Magia de vários alvos abre a
marcação, um toque por alvo.

**Levantar-se e Acordar** só aparecem quando servem: você está Caído, ou há um aliado
dormindo na sua zona.

**A recusa fica escrita.** Quando o motor recusa uma ação, a razão fica no painel
até a próxima, além do aviso que some. Expulsar Mortos-Vivos sem ninguém para
expulsar já aparece travado, com o motivo no cartão.

**O golpe final é visto antes do resultado.** `end_combat` apagava a ordem de
iniciativa antes de responder, e a tela recebia o último lance com o campo
vazio: sem peça para animar, o painel de vitória abria na hora, por cima de
tudo. Agora o fim leva o último retrato do campo (`result.quadro`, que o
`combat_snapshot` devolve até o mestre receber o resumo), a cena corre inteira
e o painel espera um respiro depois dela, com as animações ligadas ou não.

## Submenu Atacar, escolha de arma

- Lista armas **equipadas** (principal + secundária) + **armas do inventário**
  (espada, arco, besta, adaga, lança, machado, martelo, cajado, etc.) +
  "Ataque desarmado".
- Depois mostra o picker de alvo. A intenção `{action:'attack', actor,
  target, weapon}` vai para `/api/combat/action`.

## Submenu Habilidade, só ativas, etiquetadas

- **Filtra passivas** (Proficiência: Atletismo, Estilo de Combate,
  Resistência a X, Idioma…), vão pra `passivas` (só info, sem botão).
- Cada ativa traz etiqueta `[Ação]` (azul) ou `[Bônus]` (verde).
- Desabilitada se o slot já foi gasto.

## Submenu Item, itens com efeito

Antes só a Poção de Cura fazia alguma coisa. Todo o resto que parecia
consumível pelo nome (ácido, fogo alquímico, antídoto, poção de resistência)
gastava a Ação e a unidade sem efeito nenhum, e a própria poção chegava a
aliado em outra zona e curava acima do teto da exaustão.

`_efeito_de_item` dá a cada item uma ficha com o efeito do SRD (regras de
2024):

| Item | Custo | Alvo | Efeito |
|---|---|---|---|
| Poção de Cura (básica, maior, superior, suprema) | Bônus | em si ou aliado da **mesma zona** | 2d4+2 / 4d4+4 / 8d4+8 / 10d4+20 PV, até o teto da exaustão; levanta quem está caído |
| Poção de Resistência a X | Bônus | em si | resistência a dano X até o fim do combate |
| Antitoxina / Antídoto | Bônus | em si | vantagem em salvaguardas contra Envenenado até o fim do combate |
| Frasco de Ácido | Ação | qualquer outro na zona ou na vizinha | salvaguarda de DES (CD 8 + DES + proficiência) ou 2d6 ácido |
| Fogo Alquímico | Ação | idem | idem, 1d4 fogo, e o alvo fica **Queimando** |
| Água Benta | Ação | idem, só mortos-vivos e infernais | idem, 2d8 radiante |

- O arremesso vale para aliados também (fogo amigo), e o dano passa pelas
  resistências e imunidades do alvo como qualquer outro.
- **Queimando**: 1d4 de fogo no início de cada turno de quem está em chamas
  (gancho `_inicio_de_turno`), seguido do teste de DES CD 10 para apagar.
  No livro o teste gasta a Ação da criatura; aqui ele é automático, porque a
  vez do inimigo corre sem escolha. Cair a 0 PV ou o combate acabar apaga.
- Os efeitos de 1 hora (resistência, antitoxina) tomados **em combate** ficam
  em `sheet["efeitos"]` e acabam com o combate, porque o combate não avança o
  relógio do mundo. Tomados fora dele, pela Mochila, duram 1 hora no relógio
  (ver [Usar fora do combate](mochila.md#usar-fora-do-combate)). A resistência entra no cálculo de dano por `_traits_lookup`; a
  antitoxina aparece no card e na ficha do herói, e `apply_condition` lembra o
  mestre dela quando ele aplica Envenenado.
- **Item que o motor não conhece** (Poção de Força de Gigante, pergaminhos,
  óleos) continua na lista, **travado**, com o motivo ("descreva o uso em
  Ação Livre para o mestre resolver"). Chamado mesmo assim, o motor recusa com
  "Aviso:" e o item não é gasto.
- Alvo, alcance e "sem efeito" são validados **antes** de gastar a economia e
  a unidade: uma recusa não custa o turno nem o item. O snapshot traz, para
  cada item, quem ele alcança (`alvos`: ok, fora, sem_efeito), e a tela só
  trava o que o motor recusaria.
- Consome 1 unidade; remove do inventário quando qtd zera.

`test_itens_de_combate.py` (19) cobre as fichas, o item desconhecido, alcance
e teto da poção, arremessos (salvaguarda, dano, alcance, fogo amigo,
resistência, água benta, derrubar), Queimando e os efeitos em si.
`test_itens_de_combate_navegador.py` (4) confere na tela o item travado, a
poção só oferecendo a mesma zona, o ácido alcançando a zona vizinha e a água
benta "sem efeito". Capturas: `combate-itens`, `combate-pocao-alcance` e
`combate-agua-benta`.

## Defesas do inimigo como informação conquistada

Resistência, imunidade e vulnerabilidade apareciam no card desde o primeiro
round: o jogador abria a luta contra o zumbi já sabendo que ele resiste a
corte e queima com radiante, sem nada no jogo ter pago por isso.

Agora a ficha guarda o que o grupo já viu (`sheet["descobertas"]`, por campo)
e `_defesas_visiveis` filtra o snapshot: dos inimigos, só o descoberto; dos
personagens do grupo, tudo — a ficha é do jogador.

Descobre-se de duas formas:

- **Batendo.** `_apply_damage` anota o tipo quando o multiplicador aparece:
  zero vira imunidade, metade vira resistência, dobro vira vulnerabilidade, e
  o caso em que as duas se cancelam anota as duas. O texto da rolagem já dizia
  "Resistente a dano necrotic — dano pela metade": esconder no card depois
  disso seria mentira.
- **`reveal_defenses(char_name, damage_types)`.** O mestre chama depois de um
  teste de conhecimento bem-sucedido, quando alguém do grupo já enfrentou a
  criatura, ou quando a cena entrega a dica. Sem tipos, revela todas; com
  tipos, só os pedidos. Diz o que já era sabido e, quando não há defesa
  daquele tipo, devolve Nota pedindo que o mestre conte isso ao grupo —
  descobrir que não há fraqueza também é informação.

`test_defesas_descobertas.py` (14) e `test_defesas_descobertas_navegador.py`
(3) cobrem o card mudo no começo, cada tipo de golpe revelando a sua defesa e
só ela, o que fica anotado, o grupo continuando aberto, a ferramenta com e sem
tipos, e o selo aparecendo na tela com o marcador certo.

## Outros botões

- **Defender**, Esquivar (Dodge), Ação.
- **Fugir**, Ação + encerra turno (sai do combate, status "fugiu").
- **Ação Livre**, no próprio painel: um campo de texto embaixo dos botões, o
  pedido vai ao mestre e a arbitragem volta ali mesmo, formatada, sem fechar
  a tela. Enter envia, Shift+Enter quebra linha, Esc fecha; o painel divide o
  espaço com o seletor de alvo, então abrir um fecha o outro. Antes o botão
  fechava o overlay e devolvia o foco ao chat: para pedir a manobra que o
  motor não tem botão — empurrar a mesa, cortar a corda do lustre —, o
  jogador perdia o campo de batalha de vista.
  O pedido e a resposta continuam indo para o chat (`appendUser` e
  `appendMaster`), que é onde a crônica mora; `sendToAgent` ganhou um
  parâmetro `aoTexto` para entregar a fala também a quem pediu. Terminada a
  arbitragem, a tela é relida do motor, porque o mestre pode ter aplicado
  dano, condição ou mudança de zona.
  `test_combate_acao_livre_navegador.py` (6) cobre o pedido e a resposta com
  a tela aberta, Enter e Esc, o pedido vazio, o seletor de alvo fechando o
  painel, a releitura do motor e o caminho inteiro pelo SSE de verdade.
- **Encerrar Turno**, força avanço sem gastar slot.

O título "O que fará Stelar?" fica grudado no topo do painel de ação, também
no desktop. Abrir o seletor de arma, alvo ou item faz o painel rolar por
dentro, e o título saía de vista cortado ao meio; agora os selos e botões
passam por baixo dele, com uma sombra que só aparece com o painel rolado.

## Fechar a tela durante o combate

O botão **✕** no cabeçalho fecha a tela **sem encerrar o combate**: o
jogador pode acessar o menu e sair do jogo no meio da luta. O combate fica
pausado e o `combat_state` é persistido; ao voltar, retoma de onde parou.
Uma pílula flutuante **"Retomar combate"** reabre a tela. A flag
`_userClosed` impede a reabertura automática no `sync()` enquanto o jogador
mantém a tela fechada.

## Turno de inimigo

`execute_npc_turn()` roda **sem LLM**. O cliente detecta `current_is_party
== false` e chama automaticamente após ~650ms (com teto de segurança de 80
turnos NPC consecutivos para evitar loop). O motor:

- Aplica a estratégia (`agressivo`/`tático`/`covarde`/`aleatório`/`suporte`).
- Covarde foge se HP < 25%.
- Escolhe o alvo e executa **quantos golpes o Multiattack conceder**,
  alternando entre os ataques do stat block: o urso-coruja faz *"um com o
  bico e um com as garras"* (1d10 e 2d8), não o mesmo golpe duas vezes.
- Se o alvo cai no meio da investida, os golpes restantes **redirecionam**
  para outro alvo de pé; não sobrando ninguém, a investida é interrompida.
- Avança o turno **uma vez**, no último golpe (nunca uma vez por golpe).

## Painel de fim (não fecha bruscamente)

Quando um lado é derrotado, o servidor **captura o resultado** (vitória/
derrota, sobreviventes, caídos) antes de `end_combat()` limpar a ordem. O
cliente renderiza um painel com:

- **Vitória!** / **Derrota…**
- Duas colunas: **De pé** vs **Caídos**, com status e HP.
- Botões: **Continuar a história ▶** (chama `/api/combat/recap`, envia o
  texto ao chat → a IA narra a luta inteira + saque) e **Apenas fechar**.

## Recap

`combat_recap_payload()` monta um texto com:

```
[COMBATE RESOLVIDO NA TELA TÁTICA]
Desfecho: vitoria.
Narre a luta INTEIRA de forma cinematográfica e contínua (não turno a
turno) com base no log abaixo, e gere o SAQUE dos inimigos derrotados
(use add_item/modify_currency se houver). Depois siga a história.

- Eventos
[R1] Valerius → Goblin 4 (Espada Longa): d20=20 +3+2 = 25 vs CA 5 ...
[R1] Goblin 4 caiu inconsciente
…

- Estado final
Valerius [grupo]: vivo (24/24 HP)
Goblin 4 [inimigo]: inconsciente (0/7 HP)
```

O `result` é limpo no servidor após a busca, não reaparece. O agente em
modo tela tem instrução específica pra reconhecer esse marcador e narrar a
luta inteira de uma vez. O texto do recap é **ciente do desfecho**: numa
vitória instrui saque (`add_item`/`modify_currency`) + `grant_xp()`; numa
derrota instrui explicitamente **não** gerar saque nem XP.

### O recap não é fala do jogador

O recap vai ao mestre pelo mesmo `/api/chat` do jogador, com `registrar` ligado
(a narração precisa entrar no histórico e o turno precisa contar). Por isso
ele era gravado no histórico como mensagem do jogador, e ao reabrir a campanha
o chat mostrava o log inteiro, instruções ao mestre incluídas. O mesmo valia
para o fechamento das outras telas (loja, descanso, nível, Grimório), para a
rolagem de dado e para os pedidos que /local, /personagem e /evento mandam.

Agora essas mensagens vão marcadas: `sendToAgent(texto, true, interno)`, com
`interno` sendo `tela`, `dado` ou `comando`. O servidor grava a marca na
entrada do histórico e continua guardando o texto, que o mestre usa como
contexto. No resumo de retomada (`_build_recap`) elas entram só como registro
(`_linha_do_recap`): "[Sistema]: [COMBATE RESOLVIDO NA TELA TÁTICA] Desfecho:
VITÓRIA. (já resolvido e narrado)", sem o corpo. Com o corpo inteiro, o
mestre relia "conceda XP a cada membro do grupo com grant_xp()" ao retomar e
dava o XP do mesmo monstro de novo. O resumo também diz que as linhas
`[Sistema]` já foram resolvidas e que XP, saque, itens e moedas não devem ser
concedidos de novo por causa delas. As campanhas gravadas antes da marca são
reconhecidas pelo prefixo (`_tipo_de_mensagem_interna`), e as rotas que
entregam o histórico passam por `_historico_para_a_tela`. Ao reabrir,
`renderHistory` não desenha fechamento de tela nem pedido de comando, e a
rolagem volta como uma linha curta ("Sua rolagem: 1d20: rolei 14, total 14").

## As reações

No computador, as reações dividem a última linha da caixa de ações com o "Encerrar
Turno" (`.cbt-fim`, em `combat.js`): numa linha só delas, em janela baixa, saíam por
baixo da tela. Com três ou mais, o nome quebra em duas linhas. No celular a linha
continua abaixo do botão, porque a folha rola.
