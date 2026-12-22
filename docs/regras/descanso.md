[Documentação](../README.md)

# Descanso, relógio e exaustão

- `short_rest` (1 hora; gasta dados de vida **da reserva**), `use_hit_die`,
  `long_rest` (full HP/MP + metade da reserva de dados + condições; bloqueado em
  combate), `offer_rest` (abre a [tela de descanso](../telas/descanso.md)
  para o jogador decidir).
- **Uma reserva de dados de vida, um caminho de gasto.** `short_rest` rolava
  nível/2 dados e curava sem tirar nada da reserva que `use_hit_die`
  controlava — e sem passar hora nenhuma. Era a cura infinita. Medido no commit
  anterior à correção, guerreira de nível 5 com 5 dados, dados rolando o
  máximo:

  ```
  descanso curto 1   vida  5 → 29   reserva 5/5   0 horas
  descanso curto 2   vida 29 → 53   reserva 5/5   0 horas
  descanso curto 3   vida 53 → 60   reserva 5/5   0 horas
  ```

  Hoje as duas ferramentas passam por `_gastar_dados_de_vida`: um dado de cada
  vez, parando quando a vida enche (dado rolado com vida cheia é dado jogado
  fora). Esvaziou a reserva, o descanso curto ainda passa a hora, mas não cura
  — e só o descanso longo, que é um por dia, devolve dados: **até metade da
  reserva** (mínimo 1), como no PHB. Devolver a reserva inteira fazia um dia
  ruim sumir numa noite de sono; com metade, quem torrou os dados numa
  masmorra sente o custo no dia seguinte. Subir de nível
  soma um dado à reserva; morto não descansa; em combate nenhum dos dois roda.
- **Um descanso longo por 24 horas do relógio**, e ele consome 8 delas. Antes
  disso `long_rest` era um botão de vida cheia: bastava chamá-lo depois de
  cada luta, infinitas vezes por "dia", porque não havia dia. O *dia de
  aventura* do 5e — o que faz mana e poderes diários serem recurso — não tinha
  como existir. Quando o grupo inteiro dorme, o relógio anda uma vez só, não
  8 horas por personagem.
- `advance_time(horas, motivo)` / `get_world_time`. O relógio é grosso de
  propósito: **dia e hora, sem minutos**. Numa mesa narrativa o que importa é
  "amanheceu" e "vocês estão acordados há 20 horas".
- **A hora que a narração mostra acerta o relógio** (`rpg/hora_narrada.py`, no
  fechamento do turno). Só com duração, a conta era do mestre, e ele errava:
  narrava o amanhecer e o sol a pino, escrevia "2h de viagem" e a barra ficava
  em "Dia 1, 22h". Agora "o sol nasce", "na manhã seguinte" ou "a noite cai"
  são o ponto de chegada, e o relógio anda até lá com tudo o que
  `advance_time` faz. Fala de personagem, pergunta ao jogador, plano
  ("antes do amanhecer"), lembrança e comparação não contam; uma menção solta
  ("a tarde quente") só vale se o tempo já andou no turno; em combate não
  confere. A linha `tempo:` também aceita a chegada: "até o amanhecer", "até
  as 18h".
- `add_exhaustion` / `remove_exhaustion`, os seis níveis do 5e com só os
  efeitos que o motor consegue cobrar:

  | nível | efeito | onde é aplicado |
  |---|---|---|
  | 1 | desvantagem em testes | `make_skill_check` |
  | 2 | deslocamento pela metade | sem Disparada |
  | 3 | desvantagem em ataques e saves | `attack_roll`, `_concentration_save` |
  | 4 | PV máximo pela metade | `_hp_max_efetivo` |
  | 5 | deslocamento zero | não sai da zona |
  | 6 | morte | `status = "morto"` |

  O nível 4 é **calculado, nunca gravado** em `vida_max`: gravar destruiria o
  valor real da ficha e não teria como voltar quando a exaustão baixasse.
  O nível 3 vale no teste de concentração porque ali o motor é quem rola —
  nos demais saves o d20 chega já rolado pelo jogador, então não há o que
  aplicar, e cobrar seria mentira. Descanso longo remove um nível.

  Ser calculado só resolve metade do problema: alguém precisa **consultar** o
  cálculo. Por um tempo `_hp_max_efetivo` era chamada num lugar só, dentro do
  próprio `add_exhaustion`, como um corte de uma vez. Todo caminho de cura
  fechava em `vida_max` cru, então o corte durava até a primeira poção:

  ```
  depois de exaustão 4   vida 20/40  | teto 20
  depois da cura         vida 40/40  | teto 20   ← o teto virou enfeite
  ```

  Hoje os cinco caminhos de cura fecham no teto efetivo: `modify_hp`,
  `short_rest`, `use_hit_die`, a cura automática de `use_ability` e o
  `long_rest`. Quando o teto morde, o texto diz por quê — sem isso a ficha
  mostra `20/40` e ninguém entende onde a cura foi parar.

  No `long_rest` a **ordem** também estava errada: ele restaurava a vida e só
  então baixava a exaustão. Quem dorme com exaustão 4 acorda com 3, e em 3 não
  há corte — acordava com metade da vida por uma exaustão que já não tinha.
