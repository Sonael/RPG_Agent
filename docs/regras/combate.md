[Documentação](../README.md)

# Combate

## Em resumo

- `roll_initiative(nomes)`, d20+DEX, ordena, ativa combate.
- `attack_roll(atacante, alvo, arma, dano)`, d20+mod+prof vs CA, aplica
  dano, KO em 0 HP. Suporta vantagem/desvantagem e condições.
- `use_ability(char, habilidade, alvo, saving_throw_*)`, gasta mana,
  rola dado, aplica efeito. Suporta **magias de pool** (Sleep, Color Spray),
  **magias de condição** (Hold Person, Charm Person…), cura, dano.
- `roll_death_save(char, player_roll)`, d20: 20=acorda 1 HP, 1=2 falhas, 3
  sucessos estabiliza, 3 falhas mata. Na luta, o motor rola sozinho no começo
  do turno do herói caído.
- `apply_condition` / `remove_condition`, busca descrição no SRD.
- `next_turn`, `end_combat`.

> **XP só por vitória.** `end_combat()` numa derrota (grupo todo caído ou
> fuga) **não** concede XP: perder a luta não dá recompensa. O verificador
> do servidor só cobra `grant_xp()` quando alguém do grupo ficou de pé.

O que cada coisa faz, uma por uma, na luta e fora dela, está em
[Magias](magias.md), [Habilidades](habilidades.md) e [Condições](condicoes.md).

## Encontros

- `suggest_encounter(party_level, party_size, difficulty)`, calcula
  budget de XP por DMG p.82, sugere combinações de monstros via Open5e.

## Sistema de combate

### Engine determinístico (fundação fuzzada)

O motor de turnos vive em `tools_dnd.py` e tem **garantias formais
demonstradas por fuzz** (`tests/legacy/tests_combat_fuzz.py`, 8k+ combates aleatórios,
0 violações de invariantes):

| Garantia | Mecanismo |
|---|---|
| **Avanço sempre +1 por ação** | `turn_token` monotônico, base de idempotência |
| **Não há "ataque fora de ordem"** | `_combat_turn_violation` recusa antes de rolar dado |
| **Ponteiro nunca preso em morto** | `_heal_current_turn` em toda entrada de tool |
| **Sem duplo-avanço** | `turn_auto_advanced` + token; `next_turn` é idempotente |
| **Avanço ancorado no ator** | `_auto_advance_turn(actor_name)`, não no ponteiro stale |
| **Fim automático** | Quando um lado é DERROTADO (morto / 0 HP / fugiu). Um inimigo apenas DORMINDO não encerra a luta |

Cada ferramenta de combate (attack_roll, use_ability, roll_death_save,
execute_npc_turn) chama `_combat_turn_violation` no início. Se for ação fora
de ordem, recusa com mensagem clara, **nada muda, nenhum dado rolado**. O
agente é instruído a obedecer ("se a ferramenta retornar FORA DE ORDEM, não
repita; use execute_npc_turn ou avise 'ainda não é sua vez'").

### Economia de ações (5e: PHB 2014 + revisão 2024)

Cada turno tem:

- **1 Ação**, Atacar, magia de Ação, Esquivar, Disengajar
- **1 Ação Bônus**, só se algo permitir (Healing Word, Misty Step, Second
  Wind, Action Surge, Cunning Action, Bardic Inspiration, Spiritual Weapon,
  Shillelagh, Healing Spirit, Hex, **Poção de Cura (regra 2024)**)
- **1 Reação**, fora do próprio turno (ver "Reação e ataque de oportunidade")
- Movimento

O turno **só avança** quando:
- ambos os slots foram gastos, ou
- o jogador clica **Encerrar Turno**, ou
- o jogador foge (consome Ação + sai), ou
- o sistema detecta que um lado foi todo derrotado.

**Uma magia por turno, com exceção do truque.** Quem conjura com a ação bônus
(Palavra Curativa, Passo Nebuloso, uma magia Acelerada) só pode usar a Ação
para um truque, e quem conjurou uma magia de círculo com a Ação não conjura
mais com a bônus. Atacar, usar item e as características de classe continuam
livres; reatacar com a Arma Espiritual que já está em campo não é conjurar.
Pergaminho, varinha e a magia preparada contam. A recusa vem antes de gastar
mana, e o botão aparece travado com o motivo (`_segunda_magia_do_turno`, campo
`trava` do cartão). Testes em `test_magia_bonus.py`.

A magia do SRD e a característica de classe dizem se custam Ação ou Bônus
(`_slot_da_habilidade`); o resto, `_ability_action_type` detecta pelo nome, com
Ação como padrão. O custo de um item vem da ficha dele (`_efeito_de_item`, ver
[Submenu Item](../telas/combate.md#submenu-item-itens-com-efeito)).

### Habilidade na luta e fora dela

Toda habilidade passa pelas mesmas perguntas, nesta ordem, e **a recusa vem
antes do gasto**:

1. **Dá para usar aqui?** Magia de um minuto não cabe na luta; Fúria, Ataque
   Imprudente e manobras não cabem fora dela (`SO_NA_LUTA`). Quem está
   paralisado, dormindo ou a 0 de vida não conjura em lugar nenhum.
2. **O alvo serve e está ao alcance?** O tipo de criatura (`rpg/tracos.py`) e a
   distância em zonas (`zonas_de_alcance`): toque só na própria zona, e uma zona
   a cada 9 metros.
3. **Falta escolher algo?** Círculo, condição, forma, criatura: a tela pergunta.
4. **Quem resolve?** `como_resolve` diz se é o motor, se vale sozinha
   (`rpg/passivas.py`), se é reação (`rpg/reacoes.py`) ou se é do Mestre.

A magia que se sustenta (`rpg/sustentadas.py`) volta a agir sem gastar mana,
enquanto durar a concentração. As opções que o jogador marca na tela de nível
(totem, técnica do caçador, especialização, invocações) estão em
`rpg/escolhidas.py`.

`test_revisao_do_combate.py`, `test_sustentadas.py`,
`test_consequencias_das_magias.py` e `test_escolhas_de_classe.py` cobrem as
regras, e `test_docs_das_habilidades.py` quebra quando entra magia, habilidade
ou condição sem linha no documento.

### Tipos de dano, resistência, imunidade e vulnerabilidade

Todo dano do jogo passa por `_apply_damage()`, na ordem do PHB:

```
modificador de tipo → PV temporários absorvem → PV reais → teste de concentração
```

Antes, o dano era subtraído cru do HP (`vida_atual -= dmg`). Sem tipo não
existe resistência: o esqueleto morria de veneno, o elemental do fogo se
queimava, e escolher a arma certa contra um alvo não mudava nada.

De onde vem o tipo, em ordem de confiança:

1. campo `tipo_dano` da habilidade, se houver;
2. descrição da habilidade em PT ("3d6 dano de fogo");
3. `ataques` do stat block do monstro ("slashing damage");
4. nome da arma (espada → cortante, maça → concussão).

Sem tipo identificado, o dano é aplicado **sem modificador** — o
comportamento seguro.

`spawn_monster` importa `damage_resistances`, `damage_immunities` e
`damage_vulnerabilities` do Open5e, que antes eram descartados. Verificado
contra a API real:

| Monstro | Efeito |
|---|---|
| Esqueleto | resiste a veneno, **vulnerável a concussão** (dano dobrado) |
| Elemental do Fogo | **imune a fogo** — bola de fogo causa 0 |
| Lobisomem | imune a corte/perfuração/concussão **de armas não-mágicas** |

**A armadilha da qualificação.** O SRD escreve *"bludgeoning, piercing, and
slashing from nonmagical attacks"*. Aplicar isso sem modelar armas mágicas
deixaria o lobisomem praticamente imune ao grupo. Então a qualificação é
preservada em `requer_magica`, e a resistência é ignorada quando o golpe vem
de arma mágica **ou de material especial** — "espada prateada", "adaga de
prata", "machado adamantino". A espada de prata existe justamente para caçar
lobisomem; sem reconhecer o material ela faria zero dano igual a um pau.

Medido ao vivo contra o lobisomem: espada longa comum → **0 de dano**;
Espada Longa +1 → **8**.

### PV temporários

`grant_temp_hp(char, amount, source)`. Absorvem dano antes dos PV reais, não
podem ser curados e expiram no descanso longo. **Não se acumulam**: ao
receber uma nova quantia o alvo fica com a maior das duas, nunca com a soma
— e a ferramenta avisa quando descarta a menor.

Aplicados **depois** do modificador de tipo, como manda o PHB: 10 de fogo
contra um alvo resistente com 10 PV temporários consome 5, não 10.

### Concentração

"Concentração" era só texto decorativo nas descrições. Hoje
`sheet["concentracao"]` guarda a magia ativa, e:

- só **uma** magia de concentração por vez — conjurar outra derruba a
  anterior, com aviso (antes, um clérigo sustentava Bênção + Escudo da Fé +
  Arma Espiritual ao mesmo tempo);
- sofrer dano exige teste de Constituição, CD = maior entre 10 e metade do
  dano;
- cair a 0 PV derruba sem teste;
- dano totalmente absorvido por PV temporários, ou zerado por imunidade, não
  ameaça a concentração;
- descanso longo e fim de combate limpam — a concentração nunca vaza para a
  luta seguinte.

O d20 desse teste é rolado pelo sistema, inclusive para personagens
jogáveis: ele dispara no meio do turno do inimigo, e parar tudo para pedir um
dado quebraria o fluxo do combate. O resultado é sempre mostrado.

### Duração das condições

`apply_condition(..., duration_turns=N)` gravava `{"duracao": N}` e nada no
motor contava: "Envenenado (2 turnos)" ficava para sempre no card, na ficha
do herói e na barra lateral, até o mestre lembrar de remover.

- A duração é em **turnos do próprio afetado** e desconta no **fim** de cada
  turno dele (`_fim_do_turno`, chamado por `next_turn` e `_auto_advance_turn`
  antes de mover o ponteiro). Chegou a zero, a condição sai, o diário registra
  `condition_end` e o texto do avanço diz "Envenenado de Goblin acabou".
- Aplicada **na vez do próprio afetado**, aquele turno não conta
  (`token_aplicacao`): "Envenenado por 1 turno" dura sempre um turno inteiro
  dele.
- Quem está fora de combate (inconsciente, dormindo) não tem turno e não
  desconta.
- Condições com duração **acabam com o combate**; as indefinidas ficam.
- **Fora da luta não há turno**, e a condição que pegou numa cena ficava na ficha
  para sempre. No fim de cada resposta do Mestre, `passar_condicoes_fora_da_luta`
  gasta o tempo que a cena durou no relógio: 10 turnos por minuto, e no mínimo um
  minuto. A condição que pegou nessa mesma cena só começa a contar na seguinte.
- O selo do combate mostra os turnos ("Envenenado 2t"). A ficha do herói e a barra
  lateral dizem o que a condição faz e quando passa: "Envenenado: ataca e faz
  testes com desvantagem, na luta e fora dela; passa em cerca de 1 minuto"
  (`_condicao_na_tela` e `window.explicarCondicao`).
- O texto do avanço de turno pela ferramenta de ação (`_auto_advance_turn`)
  passou a incluir também o que acontece na virada (ações lendárias, chamas
  do Fogo Alquímico), que antes só `next_turn` mostrava.

`test_duracao_das_condicoes.py` (9) cobre a contagem, o turno de aplicação, a
indefinida, a tela tática, quem está fora de combate, o fim do combate e o
texto das telas. `test_combate_alcance_navegador.py` confere o selo com os
turnos no card.

### Reação e ataque de oportunidade

A economia rastreava só Ação e Bônus. A **Reação** — a única coisa que
acontece fora do próprio turno — agora existe: uma só, guardada em
`sheet["reacao_rodada"]`, que volta no começo do turno de quem a gastou.

Na onda 2, sem posicionamento no jogo, o único gatilho honesto era a
**fuga**: sair do combate deixou de ser grátis, que é exatamente o que a
regra existe para impedir. Cada inimigo consciente que ainda tem a reação da
rodada faz um ataque corpo-a-corpo contra quem foge — valendo para os dois
caminhos, o NPC covarde e o jogador clicando "Fugir" na tela.

O motor redireciona: se o fugitivo cai no primeiro bote, os demais não
desperdiçam a reação num corpo no chão.

Com as zonas da onda 3 a regra ganhou o gatilho de verdade: **sair de uma
zona onde há inimigo consciente também provoca**, e só reage quem está
naquela zona — senão o arqueiro do outro lado do pátio daria bote em quem
nunca esteve ao alcance dele.

### Zonas: posicionamento sem grid

O combate não tinha lugar nenhum. Todos alcançavam todos, corpo a corpo
acertava o arqueiro do outro lado do salão, e o ataque de oportunidade só
existia na fuga porque não havia movimento que ele pudesse punir.

Grid quadriculado seria pior que o problema: exigiria coordenadas do LLM a
cada turno e uma tela de tabuleiro. Zonas dão o que importa — perto/longe,
quem está trancado com quem, terreno com nome — ao custo de uma palavra por
combatente.

Os lugares formam um **mapa**: `links` diz quem se liga a quem, e a distância é
o menor caminho entre dois lugares (`rpg/campo.py`). Sem `links`, vale a fila
antiga (`["Portão", "Pátio", "Sacada"]`, vizinhos na lista), que é como seguem as
lutas abertas antes desta versão.

| distância | regra |
|---|---|
| mesma zona | corpo a corpo vale; tiro sai com **desvantagem** (inimigo colado) |
| adjacente | só à distância, sem penalidade |
| 2 ou mais | só à distância, com desvantagem (alcance longo) |

Ferramentas: `set_battlefield` (2 a 6 lugares, com `links`, `features`, `objects`
e `positions`; grupo no primeiro, inimigos no último), `describe_battlefield`,
`move_combatant` (um passo; `dash=True` para dois, gastando a Ação).

**O tipo do lugar** (`features`):

| tipo | regra |
|---|---|
| alto | atirar de lá em quem não está no alto tem vantagem |
| difícil | sair custa dois passos: só com a Disparada |
| estreito | um inimigo de pé lá fecha a passagem; dá para voltar por onde se veio |
| escondido | quem começa a luta lá começa escondido |

**Os objetos** (`objects`), que o jogador usa pela tela (`combat_action`
`"objeto"`) e o inimigo também:

| tipo | exemplos | custo | o que faz |
|---|---|---|---|
| protege | mesa, barris, caixas, rochas | Movimento | +2 na CA contra tiros, até sair do lugar |
| protege mais | balcão, coluna, carroça | Movimento | +5 na CA contra tiros, até sair do lugar |
| cai | lustre, pedras soltas, sino | Ação | dano em todos os que estão embaixo; DES evita; uma vez só |
| queima | garrafas, feno, óleo | Ação | dano na hora, e o lugar pega fogo até o fim da luta |
| fere | fogão, braseiro, espinhos | Ação | disputa de força para empurrar alguém nele |
| beirada | parapeito quebrado, amurada | Ação | disputa de força: quem perde cai no lugar de baixo |

O dano do objeto pega aliado também: a resposta traz `aliados`, e a tela pergunta
antes. Recusa (longe, já usado, fora da vez) não gasta nada. O inimigo só derruba
ou queima se não atingir os dele, e bicho não corta corda (`jogada_do_inimigo`).

Três decisões que valem registro:

- **Distância desconhecida devolve `None`, não "longe".** Quem nunca foi
  posicionado não sofre penalidade inventada: o motor não pode cobrar uma
  regra a partir de dado que não tem.
- **A recusa de alcance vem antes de qualquer rolagem.** Recusar depois já
  teria mudado o estado.
- **Ninguém golpeia antes de o campo existir.** A tela lia o estado no meio da
  resposta do Mestre: o goblin atacava de perto e, depois, o campo era dividido e ele
  ia parar longe. Enquanto o Mestre fala, `/api/combat/state` diz `montando`, a tela
  de combate não abre e nenhum golpe é aceito; o campo se divide antes de a luta ser
  liberada (`_campo_pronto`). `set_battlefield` chamado antes de `roll_initiative`, no
  mesmo turno, fica guardado e vale na luta. As áreas da luta anterior são apagadas:
  sobravam para a seguinte.
- **O motor completa o que o Mestre não disse.** Luta aberta sem `set_battlefield`
  ganha um dos 14 campos prontos (`campo.PRONTOS`: taverna, ponte, caverna, nave,
  rua...), escolhido pelo nome do lugar e pela cena; se vieram só os nomes, ele tira
  os caminhos, os tipos e os objetos da descrição (`campo.completar`). Só na
  primeira rodada, antes de alguém agir.
- **O que foi narrado entra no campo.** A mesa em que o grupo estava sentado e que
  o Mestre esqueceu em `objects` é posta por `campo._da_narracao`: ele lê a resposta
  que abriu a luta e até três falas anteriores no mesmo lugar (`bastidores.lugar`).
  Fala de personagem, negação ("não há mesas"), comparação ("como uma estátua") e
  material ("ponte de pedra") não contam. O que o Mestre pôs nunca sai; os objetos
  do campo pronto cedem a vaga. No máximo seis, dois por lugar. Combate já em andamento
  sem zonas segue sem elas e não muda de regra no meio do caminho.

#### Dois defeitos que as zonas criaram na tela tática

**O inimigo de corpo-a-corpo travava a luta.** `set_battlefield` põe os
inimigos na última zona, e `execute_npc_turn` atacava de onde estava. O motor
recusava por alcance, o turno não avançava, e a tela tática ficava presa em
"Turno do Inimigo" depois de repetir a chamada 80 vezes. Agora:

- o NPC que só luta corpo a corpo escolhe entre os alvos mais próximos e
  anda até o alvo (`_npc_aproximar`). A uma zona de distância, move e ataca no
  mesmo turno; a duas ou mais, usa a Disparada, que gasta a Ação, e o golpe
  fica para o turno seguinte;
- o NPC que tem golpe à distância atira de onde está;
- no Ataque Múltiplo, o golpe só é redirecionado para um alvo que ele
  alcança;
- `execute_npc_turn` envolve o turno com uma garantia: se, ao final, a vez
  ainda é do mesmo NPC e o turno não andou, ele passa a vez e isso vai para o
  log. Uma recusa que sobrar nunca mais prende a luta.

**O jogador perdia a Ação num ataque recusado.** `combat_action` marcava a
Ação como gasta antes de chamar `attack_roll`, e a recusa de alcance voltava
com `ok: true`. O jogador não via aviso nenhum e só podia encerrar o turno.
Agora o alcance é checado antes de gastar a Ação, e qualquer recusa de
`attack_roll` ou `use_ability` devolve a Ação e responde com `ok: false` e uma
mensagem que a tela mostra ("A Ação não foi gasta").

O snapshot ganhou `alcance`: para o combatente do grupo que está na vez, cada
arma contra cada outro combatente, `ok`, `desvantagem` ou `fora`, calculado
por `_checar_alcance`. O seletor de alvo da tela desabilita quem está `fora` e
marca a desvantagem, sem ter regra própria.
`test_combate_alcance_na_tela.py` cobre o motor e
`test_combate_alcance_navegador.py` abre a tela com o inimigo duas zonas
longe na vez dele.

### Chefes: recarga e ações lendárias

Duas coisas que separam um chefe de um saco de PV.

**Recarga** (`set_recharge_ability`) é o "Recharge 5–6" do 5e: o sopro do
dragão não é usável todo turno nem uma vez por luta — no início de cada turno
dele rola-se 1d6 e o poder volta se der 5 ou 6. É o que faz o grupo jogar
contra um relógio que ninguém controla. `execute_npc_turn` usa o poder assim
que ele estiver carregado: é a jogada mais forte que a criatura tem.

Por um tempo isso valia **só** para `execute_npc_turn`. `_recarga_pronta`
existia e não era chamada por ninguém, e `_gastar_recarga` só aparecia no
braço da IA de NPC — quando o mestre conduzia o chefe por `use_ability`, que é
o caminho normal deste app, nada era gasto nem conferido e o dragão soprava
toda rodada. Hoje `use_ability` recusa o poder gasto e o marca ao usar. A
conferência vem **antes** do desconto de mana: recusar depois deixaria o custo
pago por uma ação que não aconteceu.

Essa recusa quebrou o outro lado: `_npc_usar_poder` marcava o poder como gasto
antes de chamar `use_ability`, que então o recusava. O inimigo "descarregava" o
sopro, nada acontecia e ele perdia a vez. Agora quem gasta é quem usa, e o poder
que não sai vira ataque comum.

A busca aceita os dois nomes do poder — a habilidade fica na ficha em inglês
(`Fire Breath`) e o mestre registra a recarga com o nome que narra (`Sopro de
Fogo`). Procurar só por um deixava a recarga solta, sem erro nenhum.

**Ações lendárias** (`set_legendary_actions`, `legendary_action`): um único
inimigo contra quatro jogadores age 1 vez a cada 5 turnos, e a luta vira
execução. O chefe passa a agir **fora do próprio turno**, no fim do turno dos
outros; o contador volta ao cheio no início do turno dele. Agir no próprio
turno é recusado — lá ele já tem ação, bônus e ataque múltiplo, e permitir
seria dar-lhe um turno duplo.

O motor gasta as ações **sozinho, uma por virada**. Isso não é conveniência:
no modo tela a luta corre sem LLM nenhum, então uma ação lendária que
dependesse de alguém lembrar de chamá-la nunca seria usada ali. Uma por
virada também é como um mestre humano joga — espalha as três pela rodada. Só
NPCs: um personagem lendário do grupo continua sendo jogado pelo jogador.

Os dois efeitos caem no mesmo gancho, `_inicio_de_turno()`, pendurado em
`_reset_turn_economy` — o único ponto por onde os três avanços de turno
passam (`next_turn`, `_auto_advance_turn` e a auto-cura do ponteiro).

### Status "dormindo" (Sleep)

`Sleep` aplica o status **`dormindo`**, distinto de `inconsciente` (caído a
0 HP). Uma criatura dormindo pula a vez (incapacitada), mas continua **viva
e no combate**; derrotá-la ainda exige dano. Por isso `dormindo` entra em
`OUT_OF_COMBAT_STATUSES` (pula turno) mas **não** em `DEFEATED_STATUSES`
(encerra a luta). Sofrer dano acorda a criatura (regra 5e); `end_combat()` e
`roll_initiative()` acordam/normalizam para o status nunca vazar entre lutas.

### O combate é só na tela tática

`combat_mode` é sempre `"tela"` (`memory.PADRAO_COMBATE`): a luta abre a
[tela tática](../telas/combate.md). A IA monta a cena, chama
`roll_initiative` e **para**. O combate inteiro é resolvido por chamadas
determinísticas a `/api/combat/*` (sem LLM no meio). No fim, o servidor monta
um log estruturado e a IA é chamada **uma vez** para narrar a luta inteira e
gerar o saque.

Existia um modo `"narrado"`, em que a IA narrava cada turno no chat e aplicava
as regras de cabeça — justamente onde ela erra. Ele foi aposentado: as
ferramentas de turno (`attack_roll`, `use_ability`, `next_turn`,
`execute_npc_turn`, `move_combatant`, `legendary_action`, `responder_reacao`)
saíram do conjunto do Mestre, `normalizar_campanha` grava `"tela"` em toda
campanha ao carregar (inclusive as antigas com `"narrado"`), a importação
chega na tela, e `POST /api/combat/mode` só aceita `"tela"`. A salvaguarda do
personagem do grupo é rolada pelo motor, como na área: a pausa esperando o
dado do jogador ficava parada, porque a tela não tinha como resolvê-la.

### A mesma luta não recomeça

Numa campanha o mestre, num único turno, chamou `spawn_monster`,
`roll_initiative`, `set_battlefield`, `roll_initiative`, `spawn_monster`,
`roll_initiative` e `set_battlefield` para os mesmos dois goblins, e a tela
mostrou três ordens de iniciativa diferentes. Cada chamada repetida desfazia
algo:

- **`roll_initiative`** com o combate ativo zerava ordem, rodada e log. Agora
  quem já está na ordem fica como está; se todos os nomes já lutam, a resposta
  é `Nota: o combate já está em andamento` e nada muda. Nomes novos são
  reforços: rolam e entram no lugar do total deles (os totais ficam em
  `combat_state["iniciativas"]`), a vez de quem está agindo não muda, e quem
  entra antes dela age a partir da próxima rodada. Combate antigo, sem os
  totais guardados, põe o reforço no fim.
- **`spawn_monster`** com o combate ativo trocava o goblin ferido por um novo,
  de vida cheia. Agora recusa se algum nome gerado já está na ordem; reforço
  de verdade usa outro `display_name`. Fora de combate nada mudou.
- **`set_battlefield`** com as mesmas zonas repunha todo mundo na posição
  inicial, desfazendo os movimentos. Agora mantém as posições e só posiciona
  quem ainda não tem zona. Zonas diferentes redefinem o campo, como antes.

O servidor também deixou de reenviar a fala do jogador quando o modelo cai no
meio do turno (503, sobrecarga) **depois** de já ter chamado ferramentas que
mexem no jogo. A nova tentativa recebe `[TURNO INTERROMPIDO]` com a lista do
que já foi feito e a instrução de não refazer; ferramentas de consulta
(`get_`, `list_`, `describe_`, `check_`, `suggest_`) não entram na lista.
`test_combate_repetido.py` refaz a sequência da campanha e testa a retomada
pela rota `/api/chat`, com um runner que chama `roll_initiative` e cai com 503.

### Tokens por minuto (`rpg/ritmo.py`)

Numa partida longa o Gemini do plano gratuito (250 mil tokens de entrada por
minuto no Flash, 125 mil no Pro) respondia "limite de tokens por minuto" no
meio do turno. Cada chamada ao modelo leva uns 35 mil tokens fixos (as
instruções do Mestre, ~14 mil, e o esquema das ferramentas), um turno são
várias chamadas (uma por ida e volta de ferramenta), e a sessão do ADK
reenviava a partida inteira, com toda chamada e resposta de ferramenta, em
cada uma delas. O retry esperava 2, 4, 8 e 16 segundos, menos que o minuto da
janela, e cada tentativa gastava o prompt inteiro de novo.

- **Histórico enxuto** (`before_model_callback`): o turno em andamento vai
  inteiro; dos 10 anteriores, só a fala e a narração; antes deles, nada. O
  estado do jogo já vai atualizado nas instruções de cada chamada (cena,
  relações, mundo, pendências), e o resumo e o diário cobrem o que saiu.
- **Ritmo**: os tokens enviados no último minuto, por chave de API (um
  resumo dela). Antes de uma chamada que passaria de 90% do limite, o Mestre
  espera o necessário e a tela diz "Aguardando o limite de tokens por
  minuto do modelo". O número de cada chamada é corrigido pelo que o
  provedor informa (`after_model_callback`).
- **Erro 429**: espera o que o Gemini pede (`retryDelay`, "retry in 23s")
  em vez de 2 segundos; aprende o limite que o erro informa ("limit:
  250000"), o que vale também para o plano pago; e a cota **diária** para na
  hora, com a explicação, porque ela não volta em segundos.

`test_ritmo.py` testa o histórico enxuto, a janela, a leitura do erro, o
Mestre esperando de ponta a ponta pelo ADK (modelo falso) e o retry pela rota
`/api/chat`.

### Log estruturado

Cada evento mecânico do combate vira uma entrada em `combat_state["log"]`
(cap 300). Inclui os **dados rolados**:

```
[R1] Combate iniciado
[R1] Valerius → Goblin 4 (Espada Longa): d20=20 +3+2 = 25 vs CA 5
     • CRÍTICO ACERTO • dano [6 + 6] +3(mod) = 15 → HP 7→0/7
[R1] Goblin 4 caiu inconsciente
[R1] Combate decidido, inimigos fora de ação
[R1] Combate encerrado
```

Eventos: `combat_start`, `attack_hit`, `attack_crit`, `attack_miss`,
`attack_fumble`, `ability` (com dados), `item_heal` (com dados),
`item_use`, `down`, `stabilize` (com d20), `death` (com d20), `flee`,
`side_wiped`, `combat_end`. Cada evento traz campos estruturados (`d20`,
`atk_total`, `ca`, `dmg`, `dmg_dice`, `crit`, `rolls`, `total`,
`hp`/`hp_max`), úteis para a narração final da IA.
