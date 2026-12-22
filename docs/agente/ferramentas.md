[Documentação](../README.md)

# Tools, o catálogo do agente

A lista completa exposta ao agente (`tools.py:ALL_TOOLS` = narrativas +
`tools_dnd.DND_TOOLS`):

## Conjunto resolvido por turno (`rpg/toolsets.py`)

As 84 ferramentas custam **~10.500 tokens de schema em toda requisição**. Como
cada chamada de ferramenta é um novo round-trip, um turno de combate com três
chamadas manda ~31 mil tokens só de definição. As ondas 3 e 4 acrescentaram 23
ferramentas, e é justamente por isso que o filtro importa mais agora, não
menos.

| Cenário | Ferramentas | |
|---|---|---|
| D&D, combate narrado | 84 | base |
| D&D, combate na tela | 76 | −8 |
| Romance / horror / mistério… | 33 | **−51 (−61%)** |

O corte para campanhas sem regras encolheu em proporção porque missões,
atitude e relógio de mundo **não são regras de D&D** e ficam em toda campanha
— um mistério precisa que o prazo corra e que o suspeito guarde rancor tanto
quanto uma masmorra precisa do descanso longo.

São dois filtros, com motivações diferentes.

**1. Modo de combate `tela` — o motivo é correção, não custo.** A luta é
resolvida pela interface via `combat_action()`, e a instrução já proibia a LLM
de chamar `attack_roll`, `use_ability`, `next_turn`, `execute_npc_turn`,
`roll_death_save` e `resolve_saving_throw`. Proibir por prompt é esperança;
**retirar a ferramenta do conjunto é garantia** — o mesmo princípio já
aplicado ao snapshot de cena. Uma LLM que resolvesse chamar `attack_roll` no
meio de um combate da tela produziria turno duplicado: o motor avançaria por
fora da economia que a tela controla.

Ficam de fora do filtro de propósito: `roll_initiative` (é o gatilho que faz a
tela assumir), `end_combat` (escape barato se a tela não concluir),
`spawn_monster`/`set_npc_strategy` (usadas antes da luta) e
`modify_hp`/`apply_condition` (dano e condições fora de combate seguem na
narração).

**2. Campanha não-D&D — o motivo é custo, e é o maior dos dois.** Fantasia,
romance, horror, mistério, scifi e faroeste não têm regras: a contagem de
menções a `attack_roll`, `create_character_sheet`, `roll_initiative` e afins
nas instruções desses seis estilos é **zero**, e quase toda ferramenta do
motor exige `char["sheet"]`, que nem existe ali. São 51 ferramentas de peso
morto.

Exceções deliberadas, três: **`roll_dice`**, o único primitivo de
aleatoriedade do sistema, que não depende de ficha e é genérico de gênero; e
**`advance_time` / `get_world_time`**, porque relógio de mundo não é regra de
D&D — um horror precisa que anoiteça e um mistério precisa que o prazo corra,
e nenhum dos dois toca em ficha.

O `test_toolsets.py` escreve esse carve-out **à mão**, em vez de importar a
constante: importar tornaria o teste tautológico, e a graça dele é obrigar
quem mexer no carve-out a passar por ali e justificar a exceção. Foi o que
aconteceu quando o relógio saiu do filtro — o teste ficou vermelho na hora.

Salvaguarda que importa: além da flag `dnd_mode`, o filtro checa se **algum
personagem tem ficha**. Uma campanha importada de JSON sem a flag, mas com
fichas salvas, mantém o motor — perder as ferramentas no meio de uma campanha
em andamento seria bem pior que carregar schema a mais.

**Por que por MODO/TIPO e não por turno.** Os schemas ficam no início da
requisição — o bloco mais cacheável que existe. O tipo de campanha nunca muda,
e o modo de combate muda poucas vezes por sessão, então o prefixo continua
válido dentro de uma mesma fase. Filtrar com
sinais de granularidade fina destruiria o cache e sairia mais caro do que não
filtrar. Pelo mesmo motivo os `FunctionTool` são construídos uma vez e
reusados: schema idêntico entre turnos é o que mantém o prefixo cacheável.

O mecanismo é o `BaseToolset` do ADK, cujo `get_tools()` é chamado a cada
invocação — o conjunto é reavaliado por turno **sem recriar o Agent nem o
Runner**, e portanto sem perder o histórico da conversa. Falha de forma
segura: sem contexto de campanha, entrega tudo, porque uma ferramenta
faltando faz a LLM narrar a mecânica sozinha.

## Quando uma chamada de ferramenta falha (`rpg/erros_de_ferramenta.py`)

Numa campanha nova o turno inteiro caía com "O RPG AGENT silenciou" em dois
casos: a LLM chamou uma ferramenta que não existe (`modify_amount`) e uma
ferramenta levantou exceção por dentro (`'NoneType' object has no attribute
'get'`). O ADK trata os dois como fatais e desiste do turno, deixando sem
narração o que o mestre já tinha feito.

O `Agent` agora tem `on_tool_error_callback`, e a falha vira o **resultado**
da chamada, que o mestre lê como leria uma recusa do motor:

- **Nome inventado:** `Erro: a ferramenta modify_amount não existe. Talvez
  você queira: modify_mana, modify_currency, modify_hp.`
- **Ferramenta que saiu do conjunto:** `attack_roll` no combate da tela diz
  para esperar o `[COMBATE RESOLVIDO NA TELA TÁTICA]`; ferramenta de D&D numa
  campanha sem regras diz para resolver pela narração.
- **Exceção dentro da ferramenta:** `Erro: X falhou por um problema interno
  (TipoDoErro: ...)`, com a orientação de não repetir a chamada e conferir o
  estado. O traceback completo vai para o log do servidor.

A causa do `NoneType` era um NPC salvo só com `save_character`, que fica com
`"sheet": None`: `recruit_character` e `add_item` faziam
`char.get("sheet", {}).get(...)`, e o `{}` padrão não vale quando a chave
existe com `None`. Esses pontos passaram a usar `or {}`. Campos gravados como
`null` numa ficha (inventário, habilidades, equipamentos, condições, recargas)
quebravam outras 14 ferramentas e agora viram o padrão na carga da campanha e
quando um editor grava o personagem.

`test_varredura_de_ferramentas.py` chama **todas** as ferramentas em sete
estados de campanha nova (NPC sem ficha, membro do grupo sem ficha, personagem
inexistente, campos `null`, com e sem combate), refazendo a campanha antes de
cada chamada, e exige que nenhuma levante exceção. Refazer importa:
`roll_initiative` dá ficha padrão a quem não tem e escondia a quebra do
`recruit_character` que viesse depois. `test_erros_de_ferramenta.py` roda um
turno de verdade pelo `Runner` do ADK com um modelo de mentira que chama
`modify_amount` e depois uma ferramenta que levanta, e confere que o turno
termina.

## Contador de cache de prompt

`/api/chat` passou a expor `cached_tokens`, `cache_hit_ratio` e
`thoughts_tokens` junto do `quota_update`, e o log de debug mostra a fração
do prompt servida do cache:

```
[TOKENS] prompt=14320 resposta=812 total=15132 | cache=11020 (77% do prompt)
```

É o número que diz se aqueles ~11 mil tokens de schema estão custando integral
ou uma fração — e portanto se vale a pena mexer em mais alguma coisa. Com
`cache=0` o aviso é explícito.

## Narrativas (`rpg/tools.py`)

| Função | Função no jogo |
|---|---|
| `save_character` | Cria/atualiza NPC ou personagem do grupo (com `local` opcional) |
| `set_character_location` | Onde um NPC está agora (aparece na ficha do local) |
| `add_character_knowledge` | O que o grupo descobriu sobre alguém (aparece na ficha do personagem) |
| `get_character` / `list_characters` | Lê personagem(ns) |
| `update_character_status` | Muda status (vivo, ferido, morto, aliado…) |
| `add_party_member` / `remove_party_member` / `list_party` | Gerencia o grupo |
| `save_location` / `get_location` / `list_locations` | Locais (com `dentro_de` opcional) |
| `save_event` / `get_recent_events` | Eventos importantes |
| `update_world_state` / `update_story_summary` | Estado do mundo, resumo |
| `set_flag` / `get_flag` / `list_flags` / `clear_flag` | Variáveis de quest |
| `add_diary_entry` / `get_diary` | Diário da campanha |
| `get_scene_context` | Contexto da cena (uso a cada turno) |
| `get_full_context` | Dump completo (reancoragem após retomar) |
| `add_quest` / `update_quest_objective` / `complete_quest` | Missões como objetos |
| `list_quests` / `get_quest` | Lê missões |
| `adjust_attitude` / `get_attitude` / `list_attitudes` | Memória social dos NPCs |

As seis últimas valem em **qualquer estilo de campanha**, não só D&D: missão e
atitude são matéria de romance e de mistério tanto quanto de masmorra.

## D&D (`tools_dnd.py`)

| Função | O que faz |
|---|---|
| `roll_dice(sides, count, modifier)` | Rola dados genéricos |
| `create_character_sheet(...)` | Cria ficha D&D completa (nível 1–20) |
| `get_character_sheet` / `get_combat_status` | Lê ficha / status do combate |
| `modify_hp(char, amount, reason, damage_type)` | Aplica HP (positivo cura, negativo dano com tipo) |
| `modify_mana(char, amount, reason)` | Aplica mana |
| `grant_temp_hp(char, amount, source)` | PV temporários (não acumulam: vale o maior) |
| `make_skill_check(char, atr, dc, adv/dis, skill, player_roll)` | Teste de atributo (PC informa o d20; NPC o sistema rola) |
| `social_check(char, skill, dc, player_roll)` | Jogador informa o d20 |
| `attack_roll(atacante, alvo, arma, dado)` | Ataque completo: d20 → dano → KO |
| `learn_ability(char, nome, desc, mana, dado)` | Adiciona habilidade |
| `learn_spell(char, nome)` | Busca magia no Open5e, valida classe/nível |
| `use_ability(char, hab, alvo, save_*)` | Magia/skill, com saving throw opcional, suporta pool e condição |
| `apply_condition` / `remove_condition` | Condições com efeitos automáticos |
| `equip_item` / `unequip_item` | Equipamento, recalcula CA |
| `add_item` / `remove_item` / `list_inventory` | Inventário |
| `identify_item(char, nome)` | Valida item mágico contra o SRD |
| `modify_currency(char, "ouro"\|"prata"\|"cobre", amount)` | Moedas |
| `roll_death_save(char, player_roll)` | Teste de morte (PC informa o d20; NPC o sistema rola) |
| `short_rest` / `use_hit_die` / `long_rest` | Descansos (a reserva de dados de vida é uma só) |
| `offer_rest` | Abre a tela de descanso para o jogador |
| `offer_loot` | Põe o saque no chão e abre a tela de saque para o jogador dividir |
| `grant_xp(char, amount, reason)` | XP + level up automático |
| `set_stat(char, stat, value)` | ASI manual; recalcula derivados |
| `choose_feat(char, feat_name)` | Talento via SRD, valida pré-requisitos |
| `set_feature_choice(char, feature, escolha)` | Subescolha de habilidade/arquétipo (Estilo de Combate, domínio, etc.) |
| `roll_initiative(nomes)` | Inicia combate |
| `next_turn` / `end_combat` | Controle de turno |
| `recruit_character(npc, role)` | NPC vira aliado (com guarda de nível) |
| `spawn_monster(slug, display, quantity)` | Cria monstro com stats reais |
| `set_npc_strategy` / `execute_npc_turn` | Turno de NPC automático |
| `resolve_saving_throw(target, atr, dc, roll, dmg, damage_type)` | Macro-tool de save interativo |
| `suggest_encounter(level, size, difficulty)` | Sugere encontro balanceado |

Cada função tem **docstring detalhada**, a ADK gera o schema JSON
automaticamente a partir dela, que vira a descrição que o LLM enxerga.
