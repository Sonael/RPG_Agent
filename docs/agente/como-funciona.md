[Documentação](../README.md)

# Como a IA conduz a partida

## Por que a IA é um agente

O foco do projeto é a IA atuando como um **agente de verdade**: não um
gerador de texto passivo, mas uma entidade que **percebe**, **delibera** e
**age** sobre um ambiente, sob supervisão.

Mapeando o projeto para o vocabulário de agentes:

- **Ambiente**, o estado do mundo do jogo (personagens, locais, combate,
  inventário, flags), estruturado e persistente (`rpg/memory.py` + Supabase).
- **Percepção**, a cada turno o agente *lê* o ambiente por ferramentas de
  consulta (`get_scene_context`, `get_character_sheet`, `get_combat_status`…).
  Ele não age "às cegas": primeiro observa o estado atual.
- **Ação**, o agente *altera* o ambiente **exclusivamente por ferramentas**
  (`attack_roll`, `save_character`, `apply_condition`, `grant_xp`…). Ele não
  pode mudar um número apenas "narrando", só chamando a ferramenta. A
  narrativa vem **depois** da ação, descrevendo o que as ferramentas decidiram.
- **Deliberação**, o LLM decide *quais* ferramentas chamar e *em que ordem*,
  encadeando múltiplas `function_call` num único turno até produzir a
  resposta final (o loop está detalhado na próxima seção).
- **Autonomia supervisionada**, um **verificador determinístico** valida
  cada resposta e **força o agente a se corrigir** quando ele narra uma
  mecânica sem executar a ação correspondente. O agente é livre para narrar,
  mas não para burlar as regras do ambiente.
- **Múltiplos agentes no ambiente**, NPCs e inimigos têm comportamento
  próprio (`execute_npc_turn` com estratégias: agressivo, tático, covarde,
  suporte, aleatório), tomando turnos de combate **sem o LLM no meio**.
- **Isolamento de agentes**, cada usuário tem seu próprio runner ADK e seu
  próprio estado por sessão; agentes de jogadores diferentes não se enxergam.

A seção [Como a IA é usada como agente](#como-a-ia-é-usada-como-agente)
abre o loop **percepção → deliberação → ação → verificação** em detalhe.

## Como a IA é usada como agente

### A pilha

```
┌─────────────────────────────────────────────────────────────┐
│  Browser (login.html → menu.html → game.html)               │
│  game.js (chat) + combat.js (tela tática) + utils.js (UI)   │
└─────────────────────────────────────────────────────────────┘
                    │  HTTP + SSE
┌─────────────────────────────────────────────────────────────┐
│  server.py, Flask + SSE                                    │
│  • /api/auth/*    → Supabase Auth (auth.py)                 │
│  • /api/session/* → cria runner ADK por usuário/campanha    │
│  • /api/chat      → streaming da resposta da IA + tools     │
│  • /api/combat/*  → motor de combate sem-LLM (modo tela)    │
│  • /api/memory/*  → CRUD do estado para a sidebar           │
└─────────────────────────────────────────────────────────────┘
                    │
┌─────────────────────────────────────────────────────────────┐
│  Google ADK Runner (1 por usuário/campanha)                 │
│   ├─ Agent(instruction, model, tools=ALL_TOOLS)             │
│   ├─ InMemorySessionService                                 │
│   └─ Loop: LLM → function_call → tool_response → texto…     │
└─────────────────────────────────────────────────────────────┘
                    │
┌─────────────────────────────────────────────────────────────┐
│  tools.py + tools_dnd.py  (84 ferramentas expostas)         │
│  Operam sobre memory.campaign (proxy resolvido por contexto)│
└─────────────────────────────────────────────────────────────┘
                    │
┌─────────────────────────────────────────────────────────────┐
│  memory.py  →  ContextVar → _STORE[user::campanha] → dict   │
│         │                                                    │
│  database.py  →  Supabase Postgres (upsert/load por (user,  │
│                  campaign))                                  │
└─────────────────────────────────────────────────────────────┘
```

### O loop do agente em uma requisição de chat

1. O usuário envia uma mensagem em `/api/chat`.
2. `require_auth` valida o JWT da Supabase e **vincula o contexto de memória**
   (`memory.bind_request(user_id)`) à campanha desse usuário.
3. `server.py` invoca o `runner.run_async` da ADK. A coroutine roda numa loop
   assíncrona dedicada e **re-vincula o contexto na própria Task** (porque
   `ContextVar` não propaga automaticamente do thread Flask para a Task
   asyncio em outro thread).
4. A ADK envia ao LLM:
   - a **instrução** (estilo da campanha + regras de memória + regras D&D);
   - o histórico da conversa (compactado a 200 turnos);
   - a lista de **tools** (cada função Python vira um schema JSON Schema);
   - a nova mensagem.
5. O modelo responde com:
   - texto narrativo, **ou**
   - chamadas de função (`function_call`) com argumentos JSON.
6. Para cada `function_call`, a ADK executa a função Python correspondente
   (`attack_roll`, `save_character`, etc.), recebe o retorno, e devolve o
   `function_response` ao modelo. O modelo continua até produzir o texto
   final.
7. Tudo isso é **streamado por SSE** ao navegador (`tool_call`, `tool_result`,
   `text`, `quota`, `done`).

### A instrução do agente

`agent.py:create_agent` monta a instrução combinando:

- **Estilo da campanha** (fantasia, romance, horror, dnd, etc.), define tom,
  ritmo, foco temático;
- **Regras de memória** (quando chamar `save_character`/`save_location`/
  `update_world_state`/`add_diary_entry`, regras de consistência);
- **Regras D&D** (somente em modo dnd): fluxo de combate, autoridade de turno,
  saving throws, XP obrigatório, modos de combate, ASI, recrutamento;
- **Diretiva de combate em tela** (se `combat_mode == "tela"`): "monte a cena +
  `roll_initiative()` e PARE; não narre turnos; vou te chamar com o log no
  fim".

### Modelos suportados

Selecionados no menu (a chave de API é do jogador, guardada cifrada na conta
dele, `rpg/chaves.py`):

- **Só modelos Gemini de texto.** A lista vem da conta do jogador (a mesma
  chamada que lista os modelos no Google) e passa por `rpg/modelos.py`: entra o
  que tem a forma `gemini-<versão>-<nome>`, e ficam fora voz, imagem,
  transcrição, decisão, robótica, apelidos ("latest"), cópias datadas e os
  aposentados. Um modelo de texto novo aparece sozinho, sem mexer no código.
- **Em ordem,** do mais novo para o mais antigo, em grupos por geração.
- **A cota grátis** vem de `MODEL_LIMITS`, no mesmo arquivo, porque a API de
  listagem não informa. Quem não está na tabela aparece sem número, em vez de
  um palpite. O Gemini 4 Hydrogen tem uns 20 pedidos por dia (uns 6 turnos).
- **Os que só funcionam pagando** (`SO_PAGOS`: Carbon, Neon e o 3.1 Pro) vêm
  com o aviso "só com plano pago no Google".
- **O padrão** é o `gemini-3.5-flash-lite`.
- **Quem tinha escolhido um modelo que saiu** cai no substituto que o Google
  indica (`APOSENTADOS`) ou no padrão, em vez de num erro no meio do turno.

`scripts/listar_modelos.py` lista tudo o que a sua chave enxerga e diz o que
aparece no menu (a chave é pedida sem aparecer na tela). É o jeito de conferir
as tabelas quando o Google lança, cobra ou desliga um modelo.

O jogo já aceitou DeepSeek, Gemma e modelos locais pelo Ollama. Saíram em
dezembro de 2026, para manter um caminho só, testado.
