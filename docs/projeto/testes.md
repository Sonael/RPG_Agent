[Documentação](../README.md)

# Testes

## Rodar testes

```bash
pytest                    # suíte completa, em 8 processos (pytest.ini)
pytest -n 3               # com menos memória
pytest -n 0 tests/test_mundo_navegador.py   # um arquivo só, em série
pytest -m "not slow"      # sem o fuzzer
pytest tests/test_monster_attacks.py -v

python tests/legacy/tests.py   # suíte funcional isolada (sai != 0 se falhar)
python tests/legacy/tests_combat_fuzz.py both 10000        # fuzz completo, antes de publicar
python tests/legacy/tests_combat_fuzz.py engine 5000 1234  # só motor
python tests/legacy/tests_combat_fuzz.py screen 5000 1234  # só caminho da tela
```

Os testes de tela são quase todo o tempo. Os arquivos deles vão em pedaços para
os processos (`tests/pedacos.py`), e o preparo é feito uma vez só
(`tests/navegador_compartilhado.py`); o porquê está em
`tests/test_suite_em_paralelo.py`. No WSL1, onde o Chromium leva o dobro do
tempo, `RPG_TESTES_NAVEGADOR=http://127.0.0.1:9377` usa os que já estiverem
abertos no Windows com `--remote-debugging-port`, um por processo, em portas
seguidas.

O `pytest` roda o fuzzer com um N modesto para a suíte continuar rápida; o
fuzz cheio (10k combates) fica como passo manual antes de publicar.

## Testes e garantias

A suíte roda com **pytest** (3.571 casos em dezembro de 2026, contando os parametrizados). O `tests/conftest.py` isola tudo de rede
e de banco: o `database` (Supabase) vira stub e a camada SRD entra em modo
offline, então nenhum teste depende da internet. Ele também expõe a fábrica
`criar_ficha()` e as fixtures `campanha`/`povoar`, para um teste de motor
montar um combate em três linhas.

**Como substituir um submódulo por um dublê.** Com o código dentro do pacote
`rpg/`, mexer só em `sys.modules` não basta: `from rpg import memory` resolve
pelo **atributo** do pacote quando ele já existe. Use
`rpg.registrar_duble(nome, modulo)`, que faz as duas coisas. É por isso que
`rpg/__init__.py` é deliberadamente vazio de imports — se ele importasse os
submódulos na carga, os verdadeiros venceriam a corrida e a substituição não
teria efeito.

O `conftest.campanha` zera também `quests`, `lojas` e `relogio`. Sem isso uma
missão criada num teste vazava para o seguinte, e a falha saía no teste
errado, longe da causa — foi assim que apareceu escrevendo a onda 4.

**Verificação de JS.** `tests/js/authfetch_refresh.mjs` carrega o bloco de
auth real do `static/js/utils.js` num contexto isolado e o submete a um
Supabase simulado que gira o refresh token como o de verdade. A ponte
`tests/test_js_auth.py` transforma cada check num caso do pytest; sem `node`
no PATH os casos são **pulados**, não falham. O script é escrito para Node
antigo (o do apt no Ubuntu 22.04 é o 12): sem top-level await, sem
`import.meta.dirname`, e com uma `Response` própria em vez da global do
fetch — o alvo do teste é o utils.js, não o runtime.

As duas suítes legadas forçam `RPG_SRD_OFFLINE=1` por padrão. Sem isso,
rodá-las à mão sai para a api.open5e.com e elas travam quando a API está
lenta — o que já aconteceu de verdade, e nunca aparecia sob o pytest porque o
conftest já forçava offline. Para exercitar a rede de propósito:
`RPG_SRD_OFFLINE=0 python tests/legacy/tests.py`.

```bash
pip install -r requirements-dev.txt
pytest                  # tudo
pytest -m "not slow"    # sem o fuzzer
```

### `tests/legacy/tests.py`, suíte funcional

13 blocos cobrindo:
- Funções matemáticas base (modifier, proficiência, parse_dice).
- Criação de personagem em vários níveis.
- Combate simulado (Kael + Ignis vs Goblins) com initiative, ataques,
  habilidades e KOs.
- XP / level-up.
- Equipamento, condições, descansos, moedas.

Continua rodável à mão (`python tests/legacy/tests.py`) e agora **sai com código != 0**
quando algum check falha. Isso não era verdade antes: o script só imprimia
`✗` e saía com 0, e tinha 5 checks falhando havia tempos sem ninguém ver —
higiene de fixture, o Goblin morria num bloco e os seguintes testavam um
cadáver. Resolvido com o helper `revive()`; hoje são 70/70.

`--json=<caminho>` despeja os resultados. É o que o `tests/conftest.py` usa para
transformar **cada check num caso de pytest com nome próprio**, em vez de
tudo virar um único "o script falhou" — sem reescrever ~50 mil caracteres
de asserts.

### `test_monster_attacks.py` / `test_open5e_cache.py`

Testes nativos das garantias mais recentes:

- O monstro rola o dado do stat block, nunca o 1d6 do fallback (a asserção
  conta as faces roladas: `[(1,8), (1,8)]` para as garras 2d8).
- A ação Multiattack não vira arma; arma principal nunca fica sem dado.
- Multiattack executa N golpes, alterna entre os ataques e avança o turno
  uma vez só — inclusive quando o alvo cai no primeiro golpe.
- Cache do SRD: acerto e 404 são cacheados, erro de rede não é, `get()`
  nunca levanta exceção.

### `test_damage_types.py` / `test_concentration.py` / `test_reactions.py`

- Imunidade zera, resistência corta pela metade (mas **nunca zera um acerto**),
  vulnerabilidade dobra, resistência e vulnerabilidade se cancelam, imunidade
  vence as duas, e dano sem tipo nunca é modificado.
- Arma mágica e material especial furam a resistência qualificada; arma
  mágica **não** fura resistência incondicional.
- PV temporários absorvem antes dos PV reais, entram depois do modificador de
  tipo, e não se acumulam.
- Só uma concentração por vez; CD do teste = `max(10, dano/2)`; cair a 0 PV
  derruba sem teste; dano absorvido ou anulado por imunidade não ameaça.
- Reação recarrega por rodada; aliado não bate em aliado que foge; quem já
  gastou a reação não reage; o bote para quando o fugitivo cai.

### `tests/legacy/tests_combat_fuzz.py`, fuzzer de invariantes

Dois modos:

- **engine**: chama `attack_roll`/`next_turn`/`death_save` diretamente em
  milhares de combates aleatórios, com mortes no meio, ações fora de
  ordem, `next_turn` repetido.
- **screen**: dirige tudo via `combat_action`/`combat_snapshot`, o exato
  caminho que o frontend usa.

Em cada passo, verifica:
- `turn_token` monotônico, passo 0 ou 1.
- Rodada nunca regride; sobe no máximo 1 por avanço real.
- Ator atual nunca está fora de combate (exceção legítima: transição
  terminal `end_combat()` resetando `round=1`).
- Sem estado mudando "sem avanço de token".
- Snapshots sempre JSON-serializáveis.
- Log com cap respeitado (≤ 300).
- Combate **sempre termina** (sem loop infinito).
- Ações de jogador fora de ordem são recusadas sem aplicar dano nem
  avançar.

**Métrica atual** (8000 combates motor + 4000 combates tela, seeds variados):
~307k chamadas de tool, **0 violações** em todos os invariantes.

### Validador narrativo (`rpg/validator.py`)

Roda em toda resposta do agente; emite avisos (não interrompe) para:
- Personagem morto narrado como ativo (com o julgamento do Gemini Decision
  quando há chave; quem morreu no próprio turno fica de fora).
- Personagem desaparecido/preso interagindo presencialmente.
- Local mencionado mas não salvo.
- Contradições com flags ("portao_aberto=fechado" + texto descreve aberto).
- NPC novo introduzido sem `save_character`.

Os avisos aparecem no relance da barra lateral, num botão discreto que só existe quando há algum.

### Verificador mecânico (`server.py:_verify_agent_response`)

Força correção quando a IA narra mecânica sem ferramenta
(ver [a tabela](../agente/verificador.md) e [o Decision](../agente/decision.md)). Os testes do Decision
(`test_decisao.py`, `test_morto_agindo.py`, `test_missao_cobrada.py`,
`test_teste_pelo_decision.py`, `test_lugar_pelo_decision.py`,
`test_aviso_de_morto.py`, `test_o_que_a_cena_deixa.py`) conferem
o pedido por fora e inventam a resposta: o formato que o Google aceita, a
volta aos padrões de texto quando ele falha, e que a ficha e as missões lidas
depois das ferramentas do turno é que decidem se algo está faltando.
