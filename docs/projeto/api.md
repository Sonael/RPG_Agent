[Documentação](../README.md)

# Endpoints HTTP

`server.py` (~2500 linhas, todas as rotas atrás de `@require_auth` quando
acessam memória):

## Autenticação

- `POST /api/auth/register` `{email, password}` → cria conta (precisa
  confirmar e-mail).
- `POST /api/auth/login` → `{access_token, refresh_token}`.
- `POST /api/auth/refresh` `{refresh_token}`.
- `POST /api/auth/confirm`, pós-confirmação de e-mail Supabase.

## Campanhas

- `GET /api/campaigns`, lista.
- `POST /api/campaigns`, cria (com payload do wizard).
- `GET /api/campaigns/<name>` / `PUT` / `DELETE` / `POST /rename`.
- `POST /api/campaigns/generate-lore`, IA gera mundo a partir de uma ideia.
  Se a ideia diz quantas pessoas são ("crie 3 personagens"), são todas do grupo, com
  classe de jogador (`rpg/elenco.py` pede e confere); se vierem menos, a resposta traz `aviso`.
- `POST /api/campaigns/import`, importa JSON gerado por outra IA.

## Missão rápida

- `POST /api/rapida/sortear`, `/preparar`, `/grupo`, `/comecar`, no menu.
- `POST /api/rapida/resultado`, `/acao` (encerrar, revelar, etapa, inicio, continuar), no jogo.

## Sessão

- `POST /api/session/start` `{campaign, model, campaign_type, story_mode,
  story_input, genre, google_api_key}` → cria runner,
  retorna recap se for retomada.
- `GET /api/session/atual?campanha=` → se a partida ainda está aberta no servidor, se
  o Mestre está respondendo e a conversa. A página recarregada continua daí, em vez de
  pedir a abertura outra vez. Veja [A conversa](../telas/conversa.md).
- `POST /api/session/end` → salva, descarta sessão.

## Chat (streaming SSE)

- `POST /api/chat` `{message, registrar}` → stream de eventos:
  - `tool_call`, `tool_result`, `text`, `correction`, `violations`,
    `level_up`, `retrying`, `quota`, `error`, `done`. Com outra resposta em
    andamento, 409.
- `POST /api/chat/reescrever` `{pedido}` ou `{voltar: true}` → outro texto para a
  última fala do Mestre, sem mudar o jogo.
- `POST /api/chat/sugestoes` `{outras}` → `{sugestoes: [...]}`, ideias do que fazer na
  cena, ou `{aviso}` quando não é hora (dado pedido, luta em andamento).

## Memória (CRUD para a sidebar)

- `GET /api/memory`, dump consolidado.
- `PUT/DELETE /api/memory/characters/<name>`,
  `/locations/<name>`, `/flags/<name>`, `/party/<name>`,
  `/events/<index>`, `/diary/<index>`, `/world`.
- `GET /api/locations/state?local=` → ficha do local (caminho, alcance, o que
  fica dentro, quem está lá). O `PUT` de local aceita `dentro_de` (e recusa
  ciclo); o de personagem aceita `local`. Veja [Ficha do local](../telas/lugares.md).
- `GET /api/characters/sheet?nome=` → ficha do personagem (onde está, atitude e
  histórico, o que o grupo sabe, missões, eventos, loja). O `PUT` de personagem
  aceita `conhecido`. Veja [Ficha do personagem](../telas/personagens.md#ficha-do-personagem).
- `GET /api/heroes/sheet?personagem=` → ficha de leitura de um membro do grupo
  (bônus de salvaguarda, perícia e ataque calculados pelo motor). Veja
  [Ficha do herói](../telas/heroi.md).
- O `PUT` de personagem (e o `PUT /api/campaigns/<name>`) passa por
  `normalize_edited_character`; aceita `correcao_manual` e devolve `mantidos`.
  Veja [Wizard e editores de ficha](../telas/editores.md).

## Diário

- `POST /api/diary/export`, devolve um `.md`.

## D&D auxiliares

- `GET /api/dnd/regras`, tabelas de regra geradas pelo motor (limites de
  magia, círculo máximo, incrementos, mana, XP, proficiência, dado de vida),
  lidas pelo wizard e pelos editores.
- `GET /api/dnd/class-spells?classe=mago&level=3`, magias do SRD.
- `GET /api/dnd/items/search?q=...`, busca item.
- `GET /api/dnd/monsters/search?q=...`, busca monstro.
- `GET /api/dnd/class-features?classe=guerreiro&nivel=5`, features.
- `GET /api/dnd/feature_variants`, catálogo de subescolhas (variantes/arquétipos).
- `POST /api/dnd/feature_choice`, aplica/remove uma subescolha de habilidade.

## Combate em tela

- `GET /api/combat/state` → snapshot completo (inclui `alcance` por arma e
  alvo e o mapa em `campo` quando o combate tem lugares; cada combatente traz a
  `figura` das cenas, se é o `chefe` e a `fala` dele).
- `POST /api/combat/action` `{action, actor, target, weapon, ability, item}`
  → executa intenção, retorna `{ok, message, snapshot}`.
- `GET /api/combat/recap` → texto para a IA narrar a luta + limpa
  `result`.
- `GET/POST /api/combat/mode` → lê/grava `combat_mode`.

## Telas de nível, loja e descanso

Todas devolvem `{ok, message, snapshot}` na ação, e a ação só despacha para as
ferramentas do mestre.

- `GET /api/levelup/state?personagem=` / `POST /api/levelup/action`
  `{action: variante|asi|asi_lote|talento|subir, char, feature, choice, points, distribution}`.
- `GET /api/shop/state?loja=&comprador=` / `POST /api/shop/action`
  `{action: buy|sell, shop, char, item, quantity}` /
  `GET /api/shop/recap?desde=&loja=` → `{text}` com o que foi negociado na visita.
- `GET /api/rest/state` / `POST /api/rest/action`
  `{action: dado|concluir|cancelar, char}`.
- `GET /api/characters/index` → todos os personagens com a categoria, se estão
  aqui e a contagem por filtro. Veja [Índice de personagens](../telas/personagens.md#índice-de-personagens).
- `GET /api/diary/book` → o diário por capítulo, com eventos, personagens,
  locais e missões / `POST /api/diary/move-event` `{index, chapter}`. Veja
  [O diário como livro](../telas/diario.md).
- `GET /api/party/overview` → os heróis lado a lado com o resumo de descanso e
  carga. Veja [Visão geral do grupo](../telas/grupo.md).
- `GET /api/map/state` → a árvore de lugares, onde o grupo está, o que está a
  um passo e quem está onde. Veja [Mapa do mundo](../telas/mapa.md).
- `GET /api/quests/state` / `POST /api/quests/action`
  `{action: marcar|desmarcar|abandonar|fechar, quest, objective}`; `fechar`
  devolve `recap`. Veja [Tela de missões](../telas/missoes.md#tela-de-missões-o-livro-de-missões).
- `GET /api/loot/state` / `POST /api/loot/action`
  `{action: dar|devolver|moedas|concluir|deixar, item, char, quantity, coins_to}`.
  Veja [Tela de saque](../telas/saque.md).
- `GET /api/inventory/state?personagem=` / `POST /api/inventory/action`
  `{action: equipar|desequipar|largar|identificar|usar, char, item, slot, alvo}`.
- `GET /api/grimoire/state?personagem=&q=&nivel=&resumo=1` /
  `POST /api/grimoire/action` `{action: aprender, char, spell, q, spell_level}`.

## Outros

- `POST /api/gemini/models` → `{ok, models: [{id, label, familia, rpm, rpd,
  pago}], error}`, os modelos que narram, entre os que a chave enxerga.

## PWA (sem autenticação)

- `GET /healthz` → `{status: "ok"}`, health check trivial usado pela tela de
  cold start para saber quando o servidor acordou.
- `GET /manifest.webmanifest`, manifesto do app (nome, ícones, tema).
- `GET /sw.js`, service worker, servido da raiz (escopo `/`) com header
  `Service-Worker-Allowed: /`.
- `GET /offline.html`, tela "Acordando o servidor…" servida pelo service
  worker durante o cold start.
