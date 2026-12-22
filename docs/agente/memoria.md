[Documentação](../README.md)

# Memória da campanha

## Sistema de memória (estado por sessão)

`rpg/memory.py` é o coração do estado. Foi redesenhado para ser **multiusuário-safe**.

### Modelo

```
_STORE[ "user_id::campanha" ] = {dict da campanha}

_active_key (ContextVar) → escolhe qual entrada do _STORE responde a
                            memory.campaign no contexto atual

memory.campaign  (proxy)  → resolve em tempo de acesso
```

`memory.campaign` é um **proxy de dict**: cada `campaign["characters"]` resolve
para a campanha **da request atual**. Threads Flask diferentes (usuários
diferentes) e Tasks asyncio diferentes têm contextos isolados.

### API principal

```python
memory.bind(user_id, nome)        # start_session, cria/ativa o slot
memory.bind_request(user_id)      # require_auth, reativa por request
memory.unbind(user_id)            # end_session, descarta o slot
memory.current_user_id()          # do contexto
memory.current_campaign_name()    # do contexto
memory.char_key(name)             # normaliza nome → chave do dict
memory.is_party_member(char)      # definição CANÔNICA de "grupo"
memory.load_campaign() / memory.save_campaign()
```

`memory.is_party_member` é a definição única de "está no grupo do jogador":
`party_member=True` **OU** `name == protagonist` **OU** está em
`campaign["party"]`. Usado por server (level-up, XP), tools_dnd
(recrutamento, turno de NPC), sem mais definições divergentes pelo código.

### O dict da campanha (esquema)

```python
{
  "name":                 str,
  "campaign_type":        "fantasia" | "dark_fantasy" | ...,   # gênero
  "dnd_mode":             bool,                             # regras
  "combat_mode":          "tela",              # o único modo de combate
  "protagonist":          str,
  "characters":           {char_key: {...}},
  "locations":            {loc_key:  {...}},
  "events":               [ {index, summary, location, ...} ],
  "conversation_history": [ {role, text} ],          # cap 200
  "story_summary":        str,
  "current_scene":        str,
  "current_location":     str,
  "chapter":              int,
  "quest_flags":          {name: value},
  "party":                [ {name, role, notes} ],
  "diary":                [ {chapter, title, content} ],
  "combat_state":         {
    "is_active": bool, "initiative_order": [...],
    "current_turn_index": int, "round": int,
    "turn_resolved": bool, "turn_auto_advanced": bool,
    "turn_token": int,                # +1 por avanço REAL (idempotência)
    "turn_economy": {"acao_usada": bool, "bonus_usada": bool},
    "log": [...],                     # eventos estruturados (até 300)
    "result": {...} | None,           # painel de fim na tela
    "npc_strategies": {npc: estrategia},
    # Onda 3 — posicionamento. Ausentes = combate sem zonas.
    "zonas":      [str],              # trilha; vizinhas são adjacentes
    "zona_desc":  {zona: str},
    "posicoes":   {char_key: zona},
  },
  # ── Onda 4 ───────────────────────────────────────────────────────────
  "relogio":  {"dia": int, "hora": int},   # {} = campanha nunca usou relógio
  "quests":   {chave: {titulo, descricao, status, objetivos,
                       quem_deu, recompensa, cap_inicio}},
  "lojas":    {chave: {nome, local, estoque: [{nome, preco, qtd}]}},
  "_turno":   int,                          # contador de turnos concluídos
  "_upkeep":  {tarefa: turno},              # quando cada manutenção foi feita
}
```

**Toda chave nova precisa entrar em `memory._defaults()`.** Não é organização:
`load_campaign` percorre `_defaults()` e copia só o que encontra nele. O que
ficar de fora é gravado no banco e **descartado na leitura seguinte** — foi
exatamente o que aconteceu com missões, relógio e lojas entre a onda 4 e a
correção que veio depois dela. O mesmo vale para
`server._payload_de_campanha`, a lista branca por onde passa toda campanha
criada pelo wizard ou importada de arquivo.

Migrações automáticas em `_migrate_*` rodam no `load_campaign` para
preencher campos novos em campanhas antigas.

### Personagem D&D, esquema

```python
{
  "name", "description", "traits", "status", "notes",
  "party_member": bool,
  "sheet": {
    "classe", "raca", "nivel", "xp", "xp_proximo",
    "forca", "destreza", "constituicao",
    "inteligencia", "sabedoria", "carisma",
    "vida_atual", "vida_max", "mana_atual", "mana_max", "ca",
    "proficiencia", "hit_die",
    "ouro", "prata", "cobre",
    "equipamentos": {"armadura", "escudo", "arma_principal", ...},
    "condicoes":    [ {"nome": "Envenenado", "duracao": 3} ],
    "death_saves_sucessos", "death_saves_falhas",
  },
  "habilidades": [ {"nome", "descricao", "custo_mana", "dado"} ],
  "inventario":  [ {"nome", "qtd", "descricao", "custom"} ],
}
```

## O mesmo acontecimento, duas vezes

`save_event` aceitava qualquer resumo, quantas vezes viesse. O mestre narrava
a emboscada, registrava, e no turno seguinte registrava de novo com outra
consequência: a ficha do local e a do personagem, que agora mostram o que
aconteceu, exibiam a cena em dobro, com dois textos que se contradiziam.

Resumo igual — sem caixa, acento nem pontuação — passa a COMPLETAR o evento
que já existe: os campos vazios dele recebem o que veio agora, o que já
estava escrito não é trocado, e a ferramenta responde com uma Nota dizendo
qual evento já registra aquilo. Acontecimento diferente continua entrando
normalmente. `test_evento_duplicado.py` (6).
