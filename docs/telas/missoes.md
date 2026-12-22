[Documentação](../README.md)

# Missões

## Missões como objetos

Missão era `quest_flags`: um dicionário plano de string para string. Cabia
`escoltar_princesa = aceito` e mais nada — sem objetivos, sem quem mandou, sem
recompensa combinada, sem saber o que já foi feito. Na prática o jogador
perguntava "o que a gente tinha que fazer mesmo?" e a resposta dependia de o
LLM lembrar de uma conversa de vinte cenas atrás.

`add_quest`, `update_quest_objective`, `complete_quest`, `list_quests`,
`get_quest`. Um objetivo é casado por **trecho** do texto, e um objetivo que
não existe é **registrado** em vez de recusado: missão que só aceita o plano
original não sobrevive à mesa.

As flags continuam intactas e não foram tocadas — elas são boas no que fazem,
que é guardar um fato do mundo ("a ponte caiu"). Missão é outra coisa: tem
estado, partes e um fim.

As missões ativas entram no bloco de cena que o agente recebe todo turno, com
o próximo passo pendente, e aparecem na barra lateral do jogo.

## Tela de missões ("O Livro de Missões")

As missões apareciam só na barra lateral, e só as ativas: sem recompensa, sem
desfecho e sem o histórico do que o grupo já fez ou deixou de fazer.

### Quem decide o quê

O que aconteceu na história continua sendo decisão do mestre:

- **Marcar objetivo** é a lista de tarefas do jogador. Cada marcação fica
  anotada, marcar e desmarcar o mesmo objetivo se cancelam, e ao **fechar** a
  tela o mestre recebe **um** aviso `[MISSÕES ATUALIZADAS NA TELA]` com o que
  mudou. A instrução dele diz para confirmar na narração ou desfazer com
  `update_quest_objective(..., done=False)`, e para não concluir missão nem
  entregar recompensa por causa do aviso.
- **Abandonar** é decisão do grupo e fica na tela (com dois cliques, porque
  não tem volta por ela). **Concluir** e **falhar** ficam com o mestre, que é
  quem entrega ou não a recompensa.
- Com todos os objetivos feitos, a missão aparece como **pronta para
  entregar** e ganha **Falar com <quem deu>**, que manda ao mestre a fala do
  jogador ("Quero falar com Kaelen sobre a missão ..."), como a ficha do local.
  Se havia marcações, o aviso vai antes da fala.

### Motor (`rpg/missoes.py`)

- `quest_snapshot()`: todas as missões ordenadas por situação, com os
  objetivos, quem deu (e se é uma ficha, para virar link), recompensa,
  capítulos, desfecho e `pronta_para_entregar`; a contagem por situação e
  quantas mudanças esperam o aviso.
- `quest_action`: `marcar` e `desmarcar` pelo **índice** do objetivo (o
  `update_quest_objective` casa por trecho de texto, e "Chegar" marcaria
  "Chegar a Luminas" e "Chegar ao porto"), `abandonar` (por `complete_quest`) e
  `fechar` (devolve o aviso e limpa as anotações).
- **Chave sem acento.** Missão gravada com a chave `a divida de torbin` e o
  título "A dívida de Torbin" não era encontrada pela tela nem pelas
  ferramentas do mestre, que procuravam pela chave exata. `_achar_missao`
  (`rpg/tools.py`) procura pela chave e, se não bater, pelo título sem caixa
  nem acento; `update_quest_objective`, `complete_quest`, `get_quest` e a tela
  usam a mesma busca.

### A tela (`static/js/missoes.js`)

- Abre pelo atalho **Missões** da barra lateral (com a contagem das ativas)
  e pela missão principal do relance (aberta na aba dela e destacada).
- Mesma moldura das fichas. Abas: **Ativas**, **Concluídas** e **Falhadas e
  abandonadas**, com a contagem. Cada missão: título, progresso, capítulos,
  descrição, **Encomendada por** (link para a ficha do personagem quando ele
  existe), **Recompensa**, objetivos com caixa de marcar (travadas nas
  encerradas) e o **Desfecho**.
- As telas que abrem sozinhas esperam a de missões fechar.

### Testes

`test_missoes.py` (12) cobre o snapshot, marcar pelo índice, pronta para
entregar sem concluir, o aviso único ao fechar com marcações que se cancelam,
fechar sem mudanças, abandonar, encerrada que não se mexe, chave sem acento
(na tela e nas ferramentas do mestre), recusas e rotas.
`test_missoes_navegador.py` (7) confere Ver todas com as abas, a missão da
barra lateral abrindo a tela nela, a encerrada na aba certa, marcar com a
barra lateral acompanhando e o aviso ao fechar (e nenhum aviso sem mudanças),
Falar com quem deu, o link para a ficha do personagem e o abandono com
confirmação. Capturas novas (`scripts/capturar_telas.py`): `missoes-ativas` e
`missoes-encerradas`.
