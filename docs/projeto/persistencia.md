[Documentação](../README.md)

# Persistência (Supabase) e autenticação

`rpg/database.py`, camada fina sobre Postgrest:

- `list_campaigns(user_id)`, `get_campaign`, `save_campaign` (upsert),
  `delete_campaign`, `rename_campaign`, `campaign_exists`.
- Schema mínimo: tabela `campaigns(user_id, name, data jsonb, updated_at)`.
- A conversa inteira, uma linha por mensagem, em `historico_mensagens` (o
  SQL está no cabeçalho de `rpg/database.py`). A fala do Mestre leva em
  `bastidores` (jsonb) as ferramentas chamadas no turno, as da correção
  também, e o que o verificador cobrou: é o que permite medir um verificador
  com a campanha real sabendo se o Mestre rolou o dado ou chamou `add_quest`
  naquele turno. A tela e o resumo de retomada não recebem esse campo. Numa
  tabela que já existe:

  ```sql
  alter table historico_mensagens add column if not exists bastidores jsonb;
  ```

  Enquanto isso não roda, o servidor avisa uma vez no log e grava e lê a
  conversa sem a coluna.

`auth.py`, sessão de usuário via Supabase Auth (gotrue):

- `register(email, password)` / `login(email, password)` / `refresh_session(rt)`.
- `@require_auth` decora os endpoints autenticados, valida o JWT, popula
  `g.user_id` e chama **`memory.bind_request(g.user_id)`**, isso é o que
  garante que cada request opere no estado do próprio usuário.
- Confirmação de e-mail é obrigatória (HTTP 403 se `email_confirmed_at` for
  null).

Tokens (`access_token` + `refresh_token`) vivem no `localStorage` do
navegador. `static/js/utils.js:authFetch` tenta refresh silencioso em 401.

## Endurecimento de segurança

- **Rate limiting** (sliding-window in-memory) em `/api/auth/*` (anti
  brute-force / credential stuffing) e nos endpoints de LLM `/api/chat` e
  `/api/campaigns/generate-lore` (anti abuso de custo).
- **CORS por allowlist** (`ALLOWED_ORIGINS`), sem `Access-Control-Allow-Origin: *`.
- **Anti-enumeração**: registro não revela se um e-mail já existe; erros de
  auth são genéricos (exceções internas só no log).
- **Política de senha** no servidor (mínimo 8 caracteres, letra + número).
- **`/api/auth/confirm`** valida o token contra o Supabase de verdade.
- **XSS**: a narração da IA passa por DOMPurify antes de ir ao DOM
  (`renderMarkdown`); `marked` sozinho deixaria passar `<script>`.
- **Escopo de usuário estrutural**: `rpg/database.py` só acessa a tabela
  `campaigns` por helpers que exigem `user_id` válido e embutem o filtro,
  tornando impossível montar uma query sem escopo. Complementado por RLS no Supabase.
- Headers: HSTS, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`.
- `MAX_CONTENT_LENGTH` de 4 MB contra payloads gigantes.
