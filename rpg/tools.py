"""
tools.py
Todas as ferramentas expostas ao agente de RPG.
Inclui as ferramentas base de narrativa e as ferramentas D&D (tools_dnd.py).
"""

from rpg import locais, memory
from rpg.tools_dnd import DND_TOOLS


# ---------------------------------------------------------------------------
# Personagens
# ---------------------------------------------------------------------------

def save_character(
    name: str,
    description: str,
    traits: str = "",
    status: str = "vivo",
    notes: str = "",
    local: str = "",
) -> str:
    """
    Salva ou atualiza um personagem (NPC ou membro do grupo) na memória.

    Args:
        name:        Nome do personagem.
        description: Aparência, origem ou papel na história.
        traits:      Personalidade, maneirismos, falas típicas.
        status:      Estado atual (ex: vivo, morto, desaparecido, aliado, inimigo).
        notes:       Seu caderno sobre o personagem: planos, segredos, o que o
                     grupo ainda não descobriu. Não aparece na ficha do jogador
                     (o que o grupo já sabe vai em add_character_knowledge).
        local:       Onde o personagem está (ex: 'Forja de Cliviate'). Vazio
                     mantém o que já estava gravado.
    """
    key = memory.char_key(name)
    existing = memory.campaign["characters"].get(key, {})
    # Parte do que já existia. Antes o personagem era recriado só com os
    # campos daqui e perdia o resto — a atitude (set_npc_attitude), a marca
    # de grupo e agora o "onde está".
    novo = dict(existing)
    novo.update({
        "name":        existing.get("name", name),  # preserva capitalização original
        "description": description,
        "traits":      traits,
        "status":      status,
        "notes":       notes,
        # Preserva campos D&D se já existirem (evita sobrescrever ficha com save_character)
        "sheet":       existing.get("sheet"),
        "inventario":  existing.get("inventario", []),
        "habilidades": existing.get("habilidades", []),
    })
    if local:
        novo["local"] = locais.nome_canonico(local)
    memory.campaign["characters"][key] = novo
    memory.save_campaign()
    return f"Personagem '{name}' salvo na memória."


def add_character_knowledge(name: str, fato: str) -> str:
    """
    Registra algo que o GRUPO descobriu sobre um personagem: um fato dito em
    cena, um segredo revelado, um detalhe observado. Aparece na ficha do
    personagem em "O que o grupo sabe".

    Use para o que o jogador já sabe. O que só você sabe (planos, segredos
    ainda não revelados) fica em `notes`, que não aparece na ficha.

    Args:
        name: Nome do personagem (já salvo com save_character).
        fato: Uma frase curta (ex: 'O filho dele está entre os desaparecidos').
    """
    ch = memory.campaign["characters"].get(memory.char_key(name))
    if not ch:
        return f"Erro: Personagem '{name}' não encontrado. Use save_character primeiro."
    texto = " ".join((fato or "").split())
    if not texto:
        return "Aviso: informe o fato que o grupo descobriu."
    lista = ch.setdefault("conhecido", [])
    if any(locais.norm(f) == locais.norm(texto) for f in lista):
        return f"Nota: o grupo já sabia disso sobre {ch.get('name', name)}."
    lista.append(texto)
    del lista[:-30]
    memory.save_campaign()
    return f"Registrado sobre {ch.get('name', name)}: {texto}"


def set_character_location(name: str, local: str) -> str:
    """
    Diz onde um personagem está agora — o ferreiro na Forja de Cliviate, a
    capitã no Quartel. Chame quando um NPC aparecer num lugar ou mudar de
    lugar. É o que a ficha do local mostra em "Quem está aqui".

    Args:
        name:  Nome do personagem (já salvo com save_character).
        local: Nome do lugar. Vazio apaga o paradeiro (ninguém sabe onde está).
    """
    ch = memory.campaign["characters"].get(memory.char_key(name))
    if not ch:
        return f"Erro: Personagem '{name}' não encontrado. Use save_character primeiro."
    if memory.is_party_member(ch):
        return (f"Aviso: {ch.get('name', name)} é do grupo — o grupo está no local "
                f"atual. Mude com update_world_state(current_location=...).")
    if local:
        ch["local"] = locais.nome_canonico(local)
        msg = f"{ch.get('name', name)} está em {ch['local']}."
    else:
        ch.pop("local", None)
        msg = f"Paradeiro de {ch.get('name', name)} apagado."
    memory.save_campaign()
    return msg


def get_character(name: str) -> str:
    """
    Recupera os detalhes de um personagem pelo nome.
    Se o personagem tiver ficha D&D, exibe também os atributos e recursos.

    Args:
        name: Nome do personagem a consultar.
    """
    data = memory.campaign["characters"].get(memory.char_key(name))
    if not data:
        return f"Nenhum personagem chamado '{name}' encontrado na memória."

    base = (
        f"[{data['name']}]\n"
        f"Descrição: {data.get('description', '')}\n"
        f"Traços: {data.get('traits', '')}\n"
        f"Status: {data.get('status', '')}\n"
        f"Notas: {data.get('notes', '')}"
    )
    # Enfeitiçado ou dominado: o mestre precisa saber ao narrar a cena — é o
    # que faz o guarda enfeitiçado tratar o clérigo como amigo.
    from rpg import encantos
    encantos.expirar()
    _enc = encantos.nota(data)
    if _enc:
        base += f"\nENCANTO: {_enc}"

    sheet = data.get("sheet")
    if not sheet:
        return base

    # Resumo compacto da ficha D&D para consulta rápida durante o jogo
    s = sheet
    def _mod(v): return (v - 10) // 2
    def _ms(v):
        m = _mod(v)
        return f"{v}({'+' if m >= 0 else ''}{m})"

    sheet_summary = (
        f"\n── Ficha D&D ──────────────────────\n"
        f"  {s['classe']} {s['raca']} Nível {s['nivel']} | XP {s['xp']}/{s.get('xp_proximo', '?')}\n"
        f"  PV {s['vida_atual']}/{s['vida_max']}  Mana {s['mana_atual']}/{s['mana_max']}  CA {s['ca']}\n"
        f"  FOR {_ms(s['forca'])}  DES {_ms(s['destreza'])}  CON {_ms(s['constituicao'])}\n"
        f"  INT {_ms(s['inteligencia'])}  SAB {_ms(s['sabedoria'])}  CAR {_ms(s['carisma'])}\n"
        f"  Prof: +{s['proficiencia']}"
    )
    habs = data.get("habilidades", [])
    if habs:
        sheet_summary += "\n  Habilidades: " + ", ".join(h["nome"] for h in habs)
    inv = data.get("inventario", [])
    if inv:
        sheet_summary += "\n  Inventário: " + ", ".join(f"{i['nome']} x{i['qtd']}" for i in inv)

    return base + sheet_summary


def list_characters() -> str:
    """Lista todos os personagens registrados na memória da campanha."""
    chars = memory.campaign["characters"]
    if not chars:
        return "Nenhum personagem registrado ainda."
    return "\n".join(
        f"- {c['name']} ({c['status']}): {c['description'][:70]}..."
        for c in chars.values()
    )


def update_character_status(name: str, new_status: str, notes: str = "") -> str:
    """
    Atualiza o status e/ou notas de um personagem existente.

    Args:
        name:       Nome do personagem.
        new_status: Novo estado (ex: ferido, morto, aliado confirmado). Prisioneiro
                    ou inimigo caído que o grupo executa: "morto".
        notes:      Notas adicionais a acrescentar (acumula, não substitui).
    """
    data = memory.campaign["characters"].get(memory.char_key(name))
    if not data:
        # "Goblin Batedor" por "Goblin Batedor 1", quando só pode ser ele.
        from rpg import epilogo
        data = epilogo.so_pode_ser(name)
        name = data["name"] if data else name
    if not data:
        return f"Personagem '{name}' não encontrado. Use save_character primeiro."
    data["status"] = new_status
    if notes:
        data["notes"] = (data["notes"] + " | " + notes).strip(" | ")
    memory.save_campaign()
    return f"Status de '{name}' atualizado para '{new_status}'."


# ---------------------------------------------------------------------------
# Grupo (party)
# ---------------------------------------------------------------------------

def add_party_member(name: str, role: str = "", notes: str = "") -> str:
    """
    Adiciona um personagem ao grupo ativo do jogador.

    Args:
        name:  Nome do personagem.
        role:  Função no grupo (ex: guerreira, mago, ladino).
        notes: Detalhes adicionais sobre o membro.
    """
    party    = memory.campaign["party"]
    name_key = memory.char_key(name)
    if any(memory.char_key(m["name"]) == name_key for m in party):
        return f"'{name}' já está no grupo."
    party.append({"name": name, "role": role, "notes": notes})
    memory.save_campaign()
    return f"'{name}' adicionado ao grupo."


def remove_party_member(name: str) -> str:
    """
    Remove um personagem do grupo ativo.

    Args:
        name: Nome do personagem a remover.
    """
    party    = memory.campaign["party"]
    name_key = memory.char_key(name)
    original = len(party)
    memory.campaign["party"] = [m for m in party if memory.char_key(m["name"]) != name_key]
    if len(memory.campaign["party"]) < original:
        memory.save_campaign()
        return f"'{name}' removido do grupo."
    return f"'{name}' não está no grupo."


def list_party() -> str:
    """Lista os membros atuais do grupo."""
    party = memory.campaign["party"]
    if not party:
        return "Nenhum membro no grupo ainda."
    return "\n".join(
        f"- {m['name']} ({m['role']}): {m['notes']}" for m in party
    )


# ---------------------------------------------------------------------------
# Locais
# ---------------------------------------------------------------------------

def save_location(
    name: str,
    description: str,
    details: str = "",
    notes: str = "",
    dentro_de: str = "",
) -> str:
    """
    Salva ou atualiza um local na memória da campanha.

    Args:
        name:        Nome do local (ex: Taverna do Corvo, Floresta de Mirwen).
        description: Descrição sensorial e atmosférica do ambiente.
        details:     Detalhes: NPCs presentes, objetos notáveis, saídas.
        notes:       Eventos passados ou segredos ligados ao local.
        dentro_de:   Lugar maior onde este fica (a taverna dentro da cidade,
                     a sala dentro do castelo). Vazio mantém o que já estava.
    """
    # O modelo às vezes copia o texto de ajuda da própria ferramenta para o
    # campo: a Enciclopédia mostrava "Cliviate — Salva ou atualiza um local
    # na memória da campanha.". Descrição assim não é descrição.
    if _copia_da_ajuda(description, save_location):
        if details and not _copia_da_ajuda(details, save_location):
            description, details = details, ""
        else:
            return (f"Erro: a descrição de '{name}' é o texto de ajuda da ferramenta, "
                    f"não o local. Chame save_location de novo com description "
                    f"descrevendo o ambiente de {name}.")
    # "Forja do Torbin (loja)" e "Cartório (Ravenclown)" são lugares que já
    # estão no mapa; gravar com o parêntese criava o segundo.
    name, pai_no_nome = locais.separar_nome(name)
    dentro_de = dentro_de or pai_no_nome
    # O contrário também: gravado com o enfeite, e agora chega só o nome. É o
    # mesmo lugar, e fica com o nome curto.
    outro = locais.gemeo(name)
    if outro:
        antigo = outro["name"]
        memory.campaign["locations"] = {
            (name.lower() if v is outro else k): v for k, v in memory.campaign["locations"].items()}
        outro["name"] = name
        locais.renomear_referencias(antigo, name)
    existing = memory.campaign["locations"].get(name.lower(), {})
    pai = (existing.get("dentro_de", "") or "") if not dentro_de else locais.nome_canonico(dentro_de)
    if pai and (locais.norm(pai) == locais.norm(name) or locais.esta_dentro(pai, name)):
        return (f"Erro: '{name}' não pode ficar dentro de '{pai}' — "
                f"'{pai}' já fica dentro de '{name}'.")
    novo = dict(existing)
    novo.update({
        "name":        name,
        "description": description,
        "details":     details,
        "notes":       notes,
    })
    if pai:
        novo["dentro_de"] = pai
    memory.campaign["locations"][name.lower()] = novo
    memory.save_campaign()
    return f"Local '{name}' salvo na memória." + (f" Fica em {pai}." if pai else "")


def _copia_da_ajuda(texto: str, funcao) -> bool:
    """O texto é uma linha (ou a ajuda de um argumento) da docstring da ferramenta?"""
    import unicodedata

    def norm(t: str) -> str:
        t = unicodedata.normalize("NFD", (t or "").lower())
        t = "".join(c for c in t if unicodedata.category(c) != "Mn")
        return " ".join(t.replace(".", " ").split())

    alvo = norm(texto)
    if len(alvo) < 12:
        return False
    for linha in (funcao.__doc__ or "").splitlines():
        ajuda = norm(linha.split(":", 1)[1] if ":" in linha else linha)
        if ajuda and alvo == ajuda:
            return True
    return False


def get_location(name: str) -> str:
    """
    Recupera os detalhes de um local pelo nome.

    Args:
        name: Nome do local a consultar.
    """
    data = memory.campaign["locations"].get(name.lower())
    if not data:
        return f"Nenhum local chamado '{name}' encontrado na memória."
    return (
        f"[{data['name']}]\n"
        f"Descrição: {data['description']}\n"
        f"Detalhes: {data['details']}\n"
        f"Notas: {data['notes']}"
    )


def list_locations() -> str:
    """Lista todos os locais registrados na memória da campanha."""
    locs = memory.campaign["locations"]
    if not locs:
        return "Nenhum local registrado ainda."
    return "\n".join(
        f"- {loc['name']}: {loc['description'][:70]}..."
        for loc in locs.values()
    )


# ---------------------------------------------------------------------------
# Eventos
# ---------------------------------------------------------------------------

def _mesmo_evento(a: str, b: str) -> bool:
    """
    Dois resumos que contam a mesma coisa. Compara sem caixa, acento e
    pontuação — o mestre reescreve "Emboscada de goblins derrotada." como
    "emboscada de goblins derrotada" e é a mesma cena.
    """
    def _limpo(texto: str) -> str:
        import unicodedata
        t = unicodedata.normalize("NFD", (texto or "").lower())
        t = "".join(c for c in t if unicodedata.category(c) != "Mn")
        return " ".join("".join(c if c.isalnum() or c.isspace() else " " for c in t).split())

    x, y = _limpo(a), _limpo(b)
    return bool(x) and x == y


def save_event(
    summary: str,
    characters_involved: str = "",
    location: str = "",
    consequence: str = "",
) -> str:
    """
    Registra um acontecimento importante na linha do tempo.

    Args:
        summary:             Resumo do que aconteceu.
        characters_involved: Personagens envolvidos (nomes separados por vírgula).
        location:            Local onde ocorreu.
        consequence:         Consequência ou mudança no mundo.
    """
    events = memory.campaign["events"]

    # Mesma cena, duas vezes. O mestre narra a emboscada, chama save_event, e
    # no turno seguinte chama de novo com o mesmo resumo e outra consequência:
    # a ficha do local e a do personagem passavam a mostrar o acontecimento
    # duplicado, com dois textos que se contradizem. Aqui o segundo COMPLETA
    # o primeiro em vez de virar linha nova.
    igual = next((e for e in events
                  if isinstance(e, dict) and _mesmo_evento(e.get("summary", ""), summary)), None)
    if igual:
        completados = []
        for campo, valor in (("characters_involved", characters_involved),
                             ("location", location), ("consequence", consequence)):
            if valor and not (igual.get(campo) or "").strip():
                igual[campo] = valor
                completados.append(campo)
        memory.save_campaign()
        recado = (f"Nota: o evento #{igual.get('index', '?')} já registra isso "
                  f"(\"{(igual.get('summary') or '')[:60]}\").")
        if completados:
            return recado + " Os campos vazios dele foram preenchidos com o que veio agora."
        return (recado + " Nada foi gravado duas vezes. Se é OUTRO acontecimento, "
                "escreva um resumo que diga o que mudou.")

    event = {
        "index":               len(events) + 1,
        "summary":             summary,
        "characters_involved": characters_involved,
        "location":            location,
        "consequence":         consequence,
        # O capítulo em que aconteceu: o diário (rpg/diario.py) mostra os
        # eventos na página do capítulo. Antes não era gravado.
        "chapter":             memory.campaign.get("chapter", 1),
    }
    events.append(event)
    memory.save_campaign()
    return f"Evento #{event['index']} registrado: {summary[:60]}"


def remover_evento(evento: dict) -> bool:
    """Tira este acontecimento da linha do tempo; os de depois fecham a numeração."""
    eventos = memory.campaign.get("events") or []
    onde = next((i for i, e in enumerate(eventos) if e is evento), None)
    if onde is None:
        return False
    del eventos[onde]
    for e in eventos[onde:]:
        if isinstance(e, dict) and isinstance(e.get("index"), int):
            e["index"] -= 1
    return True


def juntar_evento(novo: dict, antigo: dict) -> bool:
    """
    `novo` conta o que `antigo` já registra: sai da linha do tempo, e o antigo
    fica com o que lhe faltava (o campo vazio e quem mais esteve na cena).
    """
    if not remover_evento(novo):
        return False
    for campo in ("location", "consequence"):
        if novo.get(campo) and not (antigo.get(campo) or "").strip():
            antigo[campo] = novo[campo]
    nomes = []
    for e in (antigo, novo):
        for n in (e.get("characters_involved") or "").split(","):
            if n.strip() and n.strip() not in nomes:
                nomes.append(n.strip())
    if nomes:
        antigo["characters_involved"] = ", ".join(nomes)
    memory.save_campaign()
    return True


def get_recent_events(count: int = 5) -> str:
    """
    Retorna os eventos mais recentes da campanha.

    Args:
        count: Quantidade de eventos a retornar (padrão: 5).
    """
    events = memory.campaign["events"]
    if not events:
        return "Nenhum evento registrado ainda."
    lines = []
    for e in events[-count:]:
        lines.append(
            f"[Evento #{e['index']}] {e['summary']}\n"
            f"  Personagens: {e['characters_involved']}\n"
            f"  Local: {e['location']}\n"
            f"  Consequência: {e['consequence']}"
        )
    return "\n\n".join(lines)


# ---------------------------------------------------------------------------
# Estado do mundo
# ---------------------------------------------------------------------------

def update_world_state(
    current_scene: str = "",
    current_location: str = "",
    chapter: int = 0,
) -> str:
    """
    Atualiza o estado atual do mundo: cena, local e capítulo.
    Passe apenas os campos que mudaram.

    Args:
        current_scene:    Descrição breve da cena em curso.
        current_location: Nome do local onde o grupo está agora.
        chapter:          Número do capítulo atual (0 = não alterar).
    """
    if current_scene:
        memory.campaign["current_scene"] = current_scene
    if current_location:
        memory.campaign["current_location"] = locais.nome_canonico(current_location)
    if chapter > 0:
        memory.campaign["chapter"] = chapter
    if current_location or current_scene:
        memory.marcar_upkeep("mundo")
    memory.save_campaign()
    return (
        f"Estado do mundo atualizado — "
        f"Capítulo: {memory.campaign['chapter']}, "
        f"Local: {memory.campaign['current_location']}, "
        f"Cena: {memory.campaign['current_scene']}"
    )


def update_story_summary(summary: str) -> str:
    """
    Substitui o resumo vivo da história por uma versão atualizada.
    Mantenha o resumo conciso (10–20 linhas), cobrindo os pontos
    mais importantes da narrativa até agora.

    Args:
        summary: Novo resumo da história.
    """
    memory.campaign["story_summary"] = summary
    memory.marcar_upkeep("resumo")
    memory.save_campaign()
    return "Resumo da história atualizado."


# ---------------------------------------------------------------------------
# Flags / variáveis de estado
# ---------------------------------------------------------------------------

def set_flag(name: str, value: str) -> str:
    """
    Define ou atualiza uma flag de estado da campanha.
    Flags marcam decisões importantes que influenciam eventos futuros.

    Exemplos: set_flag('ajudou_elara', 'sim'), set_flag('portão_aberto', 'não')

    Args:
        name:  Nome da flag (sem espaços, use underscore).
        value: Valor da flag (string).
    """
    memory.campaign["quest_flags"][name] = value
    memory.save_campaign()
    return f"Flag '{name}' definida como '{value}'."


def get_flag(name: str) -> str:
    """
    Retorna o valor de uma flag de estado.

    Args:
        name: Nome da flag.
    """
    value = memory.campaign["quest_flags"].get(name)
    if value is None:
        return f"Flag '{name}' não definida."
    return f"{name} = {value}"


def list_flags() -> str:
    """Lista todas as flags de estado da campanha."""
    flags = memory.campaign["quest_flags"]
    if not flags:
        return "Nenhuma flag definida ainda."
    return "\n".join(f"  {k} = {v}" for k, v in flags.items())


def clear_flag(name: str) -> str:
    """
    Remove uma flag de estado.

    Args:
        name: Nome da flag a remover.
    """
    if name in memory.campaign["quest_flags"]:
        del memory.campaign["quest_flags"][name]
        memory.save_campaign()
        return f"Flag '{name}' removida."
    return f"Flag '{name}' não encontrada."


# ---------------------------------------------------------------------------
# Diário de campanha
# ---------------------------------------------------------------------------

# Uma página por CENA, não por resposta. Numa campanha de teste, poucos
# minutos de jogo deram 21 páginas: "Emboscada na Trilha", "A Queda do
# Batedouro", "O Espólio da Trilha" — três páginas para uma luta de três
# turnos — e "A Queda dos Guardiões" duas vezes, palavra por palavra. O
# fechamento pede uma página por resposta e o mestre obedece; o diário, que é
# o que o jogador abre para lembrar a história, virou o log do chat.
#
# Agora o que chega poucos turnos depois da página aberta, no mesmo capítulo,
# CONTINUA a página em vez de abrir outra; e o que já está no diário não entra
# de novo.
TURNOS_POR_PAGINA = 4
TAMANHO_DA_PAGINA = 900


def _texto_de_comparar(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFD", str(s or "").lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return " ".join("".join(c if c.isalnum() else " " for c in s).split())


def registrar_pagina(title: str, content: str) -> tuple[str, dict | None]:
    """
    Grava no diário pela regra da página por cena. Devolve ("nova" |
    "continuou" | "repetida", a entrada tocada).
    """
    diario = memory.campaign.setdefault("diary", [])
    capitulo = memory.campaign.get("chapter", 1)
    turno = memory.turno_atual()
    t_tit, t_con = _texto_de_comparar(title), _texto_de_comparar(content)
    for e in diario[-6:]:
        if not isinstance(e, dict):
            continue
        tit, con = _texto_de_comparar(e.get("title", "")), _texto_de_comparar(e.get("content", ""))
        if (t_tit and t_tit == tit) or (t_con and (t_con == con or t_con in con)):
            return "repetida", e
    ultima = diario[-1] if diario and isinstance(diario[-1], dict) else None
    if (ultima is not None and ultima.get("chapter") == capitulo
            and ultima.get("turno") is not None
            and turno - int(ultima["turno"]) < TURNOS_POR_PAGINA
            and len(ultima.get("content", "")) + len(content) <= TAMANHO_DA_PAGINA):
        ultima["content"] = (ultima.get("content", "").rstrip() + " " + content.strip()).strip()
        memory.marcar_upkeep("diario")
        memory.save_campaign()
        return "continuou", ultima
    entry = {
        "chapter": capitulo,
        "title":   title,
        "content": content,
        # O turno em que a página abriu: é o que decide se a próxima
        # anotação ainda é a mesma cena.
        "turno":   turno,
    }
    diario.append(entry)
    memory.marcar_upkeep("diario")
    memory.save_campaign()
    return "nova", entry


def add_diary_entry(title: str, content: str) -> str:
    """
    Adiciona uma entrada ao diário da campanha.
    Use para registrar acontecimentos importantes, decisões dos jogadores
    e mudanças significativas no mundo — uma página por CENA, não por
    resposta: o que vier logo depois na mesma cena continua a página aberta.

    Args:
        title:   Título da entrada (ex: 'O encontro na taverna').
        content: Texto detalhado do acontecimento (narrado em terceira pessoa).
    """
    como, entry = registrar_pagina(title, content)
    if como == "repetida":
        return (f"Nota: o diário já tem isso (\"{(entry or {}).get('title', '')}\"). "
                f"Nada foi gravado duas vezes.")
    if como == "continuou":
        return (f"A cena continua: o texto entrou na página '{entry.get('title', '')}' "
                f"(Capítulo {entry.get('chapter')}).")
    return f"Entrada '{title}' adicionada ao diário (Capítulo {entry['chapter']})."


def get_diary(last: int = 5) -> str:
    """
    Retorna as últimas entradas do diário de campanha.

    Args:
        last: Número de entradas a retornar (padrão: 5).
    """
    diary = memory.campaign["diary"]
    if not diary:
        return "O diário está vazio."
    lines = []
    for entry in diary[-last:]:
        lines.append(
            f"[Cap. {entry.get('chapter', '?')}] {entry.get('title', '')}\n"
            f"{entry.get('content', '')}"
        )
    return "\n\n---\n\n".join(lines)


# ---------------------------------------------------------------------------
# Missões como objetos
# ---------------------------------------------------------------------------
#
# Missão era `quest_flags`: um dicionário plano de string para string. Cabia
# "escoltar_princesa = aceito" e mais nada — sem objetivos, sem quem mandou,
# sem recompensa combinada, sem saber o que já foi feito. Na prática o jogador
# perguntava "o que a gente tinha que fazer mesmo?" e a resposta dependia do
# LLM lembrar de uma conversa de vinte cenas atrás.
#
# As flags CONTINUAM existindo e não foram tocadas: elas são boas no que
# fazem, que é guardar um fato do mundo ("a ponte caiu"). Missão é outra
# coisa — tem estado, partes e um fim.

_STATUS_MISSAO = ("ativa", "concluida", "falhou", "abandonada")


def _missoes() -> dict:
    return memory.campaign.setdefault("quests", {})


def _chave_missao(titulo: str) -> str:
    return (titulo or "").lower().strip().replace("_", " ")


def _achar_missao(titulo: str) -> tuple[str, dict] | tuple[None, None]:
    """
    (chave, missão) pela chave e, se não bater, pelo título sem caixa nem
    acento. Campanha antiga ou editada à mão tem chave "a divida de torbin"
    para o título "A dívida de Torbin": procurar só pela chave exata fazia
    update_quest_objective e complete_quest dizerem que a missão não existe.
    """
    todas = _missoes()
    chave = _chave_missao(titulo)
    if isinstance(todas.get(chave), dict):
        return chave, todas[chave]
    alvo = locais.norm(titulo)
    return next(((k, m) for k, m in todas.items() if isinstance(m, dict)
                 and (locais.norm(m.get("titulo", "")) == alvo or locais.norm(k) == alvo)),
                (None, None))


def add_quest(title: str, description: str, objectives: str = "",
              giver: str = "", reward: str = "") -> str:
    """
    Registra uma missão. Chame no momento em que o grupo ACEITA a tarefa —
    não quando alguém apenas menciona um problema no mundo.

    Args:
        title:       Nome curto e reconhecível ('Escoltar a Princesa Elara').
        description: O que é a missão, em uma ou duas frases.
        objectives:  Passos separados por ';'. Ex: "Chegar a Luminas; Entregar
                     a carta ao regente". Deixe vazio se for um passo só.
        giver:       Quem encomendou (nome do NPC).
        reward:      O que foi combinado ('200 po e a espada do pai dela').
    """
    titulo = (title or "").strip()
    if not titulo:
        return "A missão precisa de um título."
    from rpg import rapida
    if rapida.ativa():
        return ("[[llm]]Aviso: Esta é uma missão rápida: só existe a missão dela. Não abra outras; "
                "trate isto dentro da história.[[/llm]]")

    chave = _chave_missao(titulo)
    if chave in _missoes():
        # Só para o mestre: ao jogador, a missão que ele já tem não é notícia.
        return (f"[[llm]]Aviso: Já existe a missão '{titulo}'. Use update_quest_objective() "
                f"para marcar progresso ou complete_quest() para encerrá-la.[[/llm]]")

    passos = [o.strip() for o in (objectives or "").split(";") if o.strip()]
    _missoes()[chave] = {
        "titulo":     titulo,
        "descricao":  description,
        "status":     "ativa",
        "objetivos":  [{"texto": o, "feito": False} for o in passos],
        "quem_deu":   giver,
        "recompensa": reward,
        "cap_inicio": memory.campaign.get("chapter", 1),
    }
    memory.save_campaign()

    linhas = [f"Missão aceita: **{titulo}**"]
    if giver:
        linhas.append(f"   De: {giver}")
    for o in passos:
        linhas.append(f"   [ ] {o}")
    if reward:
        linhas.append(f"   Recompensa combinada: {reward}")
    return "\n".join(linhas)


def update_quest_objective(title: str, objective: str, done: bool = True) -> str:
    """
    Marca (ou desmarca) um objetivo de uma missão.

    Args:
        title:     Título da missão.
        objective: Texto do objetivo, ou parte dele — casa por trecho.
        done:      True para concluir, False para reabrir.
    """
    _, missao = _achar_missao(title)
    if not missao:
        return f"Aviso: Missão '{title}' não encontrada. Veja list_quests()."
    if missao.get("rapida"):
        from rpg import rapida
        return rapida.marcar(objective, done)

    alvo = (objective or "").lower().strip()
    achou = None
    for o in missao["objetivos"]:
        if alvo and alvo in o["texto"].lower():
            achou = o
            break
    if not achou:
        # Objetivo novo descoberto no meio da missão: registra em vez de
        # recusar. Missão que só aceita o plano original não sobrevive à mesa.
        achou = {"texto": objective, "feito": False}
        missao["objetivos"].append(achou)

    achou["feito"] = bool(done)
    if done:
        locais.anotar_na_missao(missao)
    memory.save_campaign()

    feitos = sum(1 for o in missao["objetivos"] if o["feito"])
    total  = len(missao["objetivos"])
    marca  = "[x]" if done else "[ ]"
    fim = ""
    if feitos == total and total > 0 and missao["status"] == "ativa":
        fim = ("\n   Todos os objetivos concluídos — encerre com "
               "complete_quest() e entregue a recompensa.")
    return (f"{marca} {missao['titulo']}: {achou['texto']}  "
            f"({feitos}/{total}){fim}")


def complete_quest(title: str, outcome: str = "concluida", notes: str = "") -> str:
    """
    Encerra uma missão.

    Args:
        title:   Título da missão.
        outcome: 'concluida', 'falhou' ou 'abandonada'.
        notes:   Como terminou (uma linha) — fica no registro.
    """
    _, missao = _achar_missao(title)
    if not missao:
        return f"Aviso: Missão '{title}' não encontrada. Veja list_quests()."
    if missao.get("rapida"):
        from rpg import rapida
        return rapida.encerrar_pelo_mestre(outcome, notes)

    fim = (outcome or "concluida").lower().strip()
    if fim not in _STATUS_MISSAO or fim == "ativa":
        return (f"Aviso: Desfecho '{outcome}' inválido. Use: concluida, falhou "
                f"ou abandonada.")

    missao["status"]   = fim
    missao["cap_fim"]  = memory.campaign.get("chapter", 1)
    if notes:
        missao["desfecho"] = notes
    memory.save_campaign()

    linha = f"Missão **{missao['titulo']}** — {fim}."
    if fim == "concluida" and missao.get("recompensa"):
        linha += (f"\n   Recompensa combinada: {missao['recompensa']} "
                  f"— entregue com add_item()/modify_currency().")
    if notes:
        linha += f"\n   {notes}"
    return linha


def list_quests(include_closed: bool = False) -> str:
    """
    Lista as missões. Por padrão só as ativas — é o que o jogador quer saber
    quando pergunta "o que a gente tinha que fazer mesmo?".

    Args:
        include_closed: True para incluir concluídas, falhadas e abandonadas.
    """
    todas = _missoes()
    if not todas:
        return "Nenhuma missão registrada."

    ativas  = [m for m in todas.values() if m["status"] == "ativa"]
    fechadas = [m for m in todas.values() if m["status"] != "ativa"]

    linhas = []
    if ativas:
        linhas.append("Missões ativas:")
        for m in ativas:
            feitos = sum(1 for o in m["objetivos"] if o["feito"])
            total  = len(m["objetivos"])
            cabeca = f"  • **{m['titulo']}**"
            if total:
                cabeca += f"  ({feitos}/{total})"
            if m.get("quem_deu"):
                cabeca += f" — de {m['quem_deu']}"
            linhas.append(cabeca)
            for o in m["objetivos"]:
                linhas.append(f"      {_marca(o)} {o['texto']}")
    else:
        linhas.append("Nenhuma missão ativa.")

    if include_closed and fechadas:
        linhas.append("\nEncerradas:")
        for m in fechadas:
            linhas.append(f"  - {m['titulo']} — {m['status']}")
    elif fechadas:
        linhas.append(f"\n({len(fechadas)} encerrada(s) — "
                      f"list_quests(include_closed=True) para ver)")
    return "\n".join(linhas)


def _marca(o: dict) -> str:
    """"falhou" só existe na missão rápida (rpg/rapida.py)."""
    return "[x]" if o.get("feito") else "[não cumprido]" if o.get("falhou") else "[ ]"


def get_quest(title: str) -> str:
    """
    Detalhe de uma missão: objetivos, quem encomendou, recompensa, desfecho.

    Args:
        title: Título da missão.
    """
    _, missao = _achar_missao(title)
    if not missao:
        return f"Aviso: Missão '{title}' não encontrada. Veja list_quests()."
    linhas = [f"**{missao['titulo']}** ({missao['status']})",
              f"   {missao.get('descricao', '')}"]
    if missao.get("quem_deu"):
        linhas.append(f"   Encomendada por: {missao['quem_deu']}")
    for o in missao["objetivos"]:
        linhas.append(f"   {_marca(o)} {o['texto']}")
    if missao.get("recompensa"):
        linhas.append(f"   Recompensa: {missao['recompensa']}")
    if missao.get("desfecho"):
        linhas.append(f"   Desfecho: {missao['desfecho']}")
    linhas.append(f"   Começou no capítulo {missao.get('cap_inicio', '?')}"
                  + (f", terminou no {missao['cap_fim']}" if missao.get("cap_fim") else ""))
    return "\n".join(linhas)


# ---------------------------------------------------------------------------
# Atitude de NPC — a memória social da campanha
# ---------------------------------------------------------------------------
#
# O que um NPC achava do grupo não existia em lugar nenhum. Ficava no texto
# livre de `notes` (se o mestre escrevesse) ou na cabeça dele — ou seja, na
# prática se perdia. Salvar o ferreiro depois virava um "obrigado" e nada mais;
# roubar dele também não custava nada dez cenas depois.
#
# Aqui vira NÚMERO, de -100 a +100, com um rótulo derivado. O número é o que
# sobrevive à conversa; o rótulo é o que o mestre lê.
#
# Vale em QUALQUER campanha, não só D&D: atitude é matéria de romance, de
# mistério e de faroeste tanto quanto de masmorra.

_FAIXAS_ATITUDE = (
    (-100, -60, "hostil",       "Ataca, denuncia ou sabota se puder"),
    ( -59, -20, "desconfiado",  "Recusa favores, cobra caro, vigia"),
    ( -19,  19, "neutro",       "Trata como estranho"),
    (  20,  59, "amistoso",     "Ajuda quando é barato, dá desconto"),
    (  60, 100, "leal",         "Arrisca-se pelo grupo"),
)


def _faixa_atitude(valor: int):
    for baixo, alto, rotulo, conduta in _FAIXAS_ATITUDE:
        if baixo <= valor <= alto:
            return rotulo, conduta
    return "neutro", "Trata como estranho"


def atitude_de(char: dict) -> int:
    """Atitude atual de um personagem (0 quando nunca foi mexida)."""
    try:
        return max(-100, min(100, int(char.get("atitude", 0) or 0)))
    except (TypeError, ValueError):
        return 0


def adjust_attitude(name: str, delta: int, reason: str = "") -> str:
    """
    Move a atitude de um NPC em relação ao grupo. Chame quando o grupo fizer
    algo que um NPC notaria: cumprir a palavra, trair, salvar, roubar, humilhar.

    A escala vai de -100 (hostil) a +100 (leal). Sugestão de peso:
      ±5   cortesia, uma piada boa, uma grosseria
      ±15  um favor pequeno cumprido, uma promessa quebrada
      ±30  salvar a vida, roubar, entregar às autoridades
      ±50  traição grave ou sacrifício pelo NPC

    Args:
        name:   Nome do NPC.
        delta:  Quanto somar (negativo para piorar).
        reason: O que causou a mudança — fica registrado na ficha.
    """
    key  = memory.char_key(name)
    char = memory.campaign["characters"].get(key)
    if not char:
        return (f"Personagem '{name}' não encontrado. "
                f"Use save_character primeiro — atitude é memória, e memória "
                f"precisa de alguém para lembrar.")
    try:
        d = int(delta)
    except (TypeError, ValueError):
        return "Informe delta como número inteiro (ex: -15, 30)."

    antes  = atitude_de(char)
    depois = max(-100, min(100, antes + d))
    char["atitude"] = depois

    # Histórico curto: o mestre precisa saber POR QUE alguém odeia o grupo,
    # não só que odeia. Cinco entradas bastam para a cena; mais que isso é
    # peso morto no contexto.
    if reason:
        hist = char.setdefault("atitude_historico", [])
        hist.append({"delta": d, "motivo": reason,
                     "cap": memory.campaign.get("chapter", 1)})
        del hist[:-5]
    # No romance a atitude é o afeto da tela de Relações: a mudança entra no
    # histórico dela também, e não só no da ficha.
    if (memory.campaign.get("campaign_type") or "") == "romance":
        from rpg import relacoes
        relacoes.registrar(char, "afeto", depois - antes, reason)

    r_antes, _        = _faixa_atitude(antes)
    r_depois, conduta = _faixa_atitude(depois)
    motivo = f" — {reason}" if reason else ""
    linha  = (f"{char['name']}: atitude {antes:+d} → **{depois:+d}** "
              f"({r_depois}){motivo}")
    if r_antes != r_depois:
        linha += f"\n   Mudou de faixa: {r_antes} → **{r_depois}**. {conduta}."
    memory.save_campaign()
    return linha


def ajustar_relacao(nome: str, afeto: int = 0, confianca: int = 0,
                    motivo: str = "", vinculo: str = "") -> str:
    """
    Muda a relação de alguém com o protagonista. Chame sempre que algo mudar
    entre os dois: um gesto, uma promessa cumprida ou quebrada, um segredo
    contado, uma declaração, uma traição. O jogador vê isso na tela de Relações,
    com o motivo.

    Afeto e confiança são eixos SEPARADOS: dá para amar quem não se confia, e
    confiar em quem não se ama. Mexa só no que a cena mexeu.
    Pesos (-100 a +100 em cada eixo):
      ±5   um gesto pequeno, uma palavra atravessada
      ±15  promessa cumprida ou quebrada, um segredo contado ou escondido
      ±30  declaração, traição, sacrifício, uma mentira grande descoberta

    Args:
        nome:      Nome da pessoa.
        afeto:     Quanto somar ao afeto (negativo para esfriar).
        confianca: Quanto somar à confiança (negativo para abalar).
        motivo:    O que aconteceu — aparece para o jogador.
        vinculo:   A nova natureza da relação, só quando ela mudar
                   ("interesse romântico", "namoro", "ex", "amizade", "rival").
    """
    from rpg import relacoes
    return relacoes.ajustar(nome, afeto, confianca, motivo, vinculo)


def mudar_estagio(nome: str, estagio: str, motivo: str = "") -> str:
    """
    Muda o estágio da relação com alguém, quando a história der o passo: viraram
    amigos, começou o flerte, começaram a namorar, assumiram um compromisso,
    romperam, se reconciliaram. Vira um momento marcante sozinho.

    A escada é conhecidos → amizade → flerte → namoro → compromisso, e
    "rompimento" fica fora dela (voltar de lá é reconciliação). Nem toda
    relação sobe a escada: uma amizade pode ficar na amizade. ver_relacoes()
    diz quando afeto e confiança já sustentam o próximo passo, mas quem decide
    é a cena.

    Args:
        nome:    Nome da pessoa.
        estagio: conhecidos, amizade, flerte, namoro, compromisso ou rompimento.
        motivo:  O que aconteceu — fica no momento.
    """
    from rpg import relacoes
    return relacoes.mudar_estagio(nome, estagio, motivo)


def marcar_momento(nome: str, titulo: str, descricao: str = "") -> str:
    """
    Guarda um momento marcante com alguém: o primeiro beijo, a briga na chuva, a
    noite em que ela contou do pai, o presente inesperado. É a memória da
    relação: o jogador vê a linha do tempo, e ela volta para você a cada turno
    para as pessoas LEMBRAREM. Marque só o que marcaria — não cada conversa.

    Args:
        nome:      Nome da pessoa.
        titulo:    O momento em poucas palavras ("O guarda-chuva dividido").
        descricao: Uma frase do que aconteceu.
    """
    from rpg import relacoes
    return relacoes.marcar_momento(nome, titulo, descricao)


def guardar_segredo(dono: str, titulo: str, descricao: str = "",
                    escondido_de: str = "", sabem: str = "") -> str:
    """
    Guarda um segredo. Pode ser do PROTAGONISTA (dono="" ou o nome dele): o que
    ele esconde, de quem esconde (escondido_de) e quem já sabe (sabem). Ou de
    OUTRA PESSOA (dono="Lucas"): o que ela esconde do protagonista — o jogador
    NÃO vê esse até ele ser revelado com revelar_segredo, então registre sem
    medo de estragar a surpresa.

    Args:
        dono:         De quem é o segredo ("" para o protagonista).
        titulo:       O segredo em poucas palavras ("A bolsa em Lisboa").
        descricao:    Uma frase do que é.
        escondido_de: Só nos segredos do protagonista: de quem ele esconde,
                      separado por vírgula.
        sabem:        Quem já sabe, separado por vírgula.
    """
    from rpg import segredos
    return segredos.guardar(dono, titulo, descricao, escondido_de, sabem)


def revelar_segredo(titulo: str, a_quem: str = "", como: str = "contou") -> str:
    """
    Um segredo chega a alguém. Mexe na confiança sozinho e vira momento:
      • do protagonista, contado a quem ele escondia: +10 (honestidade);
        contado a outro: +5; descoberto por quem ele escondia: -25;
      • de outra pessoa, contado por ela ao protagonista: +10 na confiança
        dela; descoberto pelo protagonista: fica "ela não sabe que você sabe".
    Não chame ajustar_relacao para o mesmo efeito: já está feito.

    Args:
        titulo: O título do segredo, como foi guardado.
        a_quem: Quem fica sabendo. Segredo de outra pessoa: deixe vazio (é o
                protagonista quem fica sabendo).
        como:   "contou" (alguém contou) ou "descobriu" (descobriu sozinho).
    """
    from rpg import segredos
    return segredos.revelar(titulo, a_quem, como)


def marcar_encontro(com: str, dia: int, hora: int, onde: str = "", o_que: str = "") -> str:
    """
    Marca um encontro combinado na cena: "jantar na sexta às 20h no Aurora". O
    dia é o do relógio do mundo (get_world_time diz o de hoje). O jogador vê o
    próximo encontro na barra, com quanto falta, e o bloco de cena avisa você
    quando chegar a hora.

    Args:
        com:   Com quem.
        dia:   O dia no relógio do mundo (o de hoje, ou um à frente).
        hora:  A hora, de 0 a 23.
        onde:  Onde vão se encontrar.
        o_que: O que vão fazer ("jantar", "cinema", "conversar").
    """
    from rpg import encontros
    return encontros.marcar(com, dia, hora, onde, o_que)


def resolver_encontro(com: str, estado: str, motivo: str = "") -> str:
    """
    Fecha o próximo encontro marcado com alguém, depois de narrado:
      aconteceu  — vira momento na linha do tempo;
      faltou     — o protagonista não foi: -15 de confiança e -5 de afeto,
                   e vira momento (não repita com ajustar_relacao);
      cancelado  — desmarcado avisando: sem efeito.

    Args:
        com:    Com quem era o encontro.
        estado: aconteceu, faltou ou cancelado.
        motivo: Uma frase do que aconteceu.
    """
    from rpg import encontros
    return encontros.resolver(com, estado, motivo)


def ajustar_tensao(pessoa_a: str, pessoa_b: str, delta: int = 0, motivo: str = "",
                   tipo: str = "", percebida: bool = True) -> str:
    """
    Muda a tensão entre duas OUTRAS pessoas (não o protagonista): a ex que não
    suporta o novo namoro, a amiga e o pretendente que se estranham, dois
    pretendentes que se medem. Cria a tensão se ela ainda não existir.

    Intensidade de 0 a 100 (latente, incômodo, tensão aberta, à beira da
    ruptura); voltando a 0, está resolvida. Pesos: ±10 uma farpa, um olhar;
    ±25 uma discussão, uma cena de ciúme; ±40 uma humilhação, uma traição.

    Args:
        pessoa_a:  Uma das pessoas.
        pessoa_b:  A outra.
        delta:     Quanto somar (negativo para acalmar).
        motivo:    O que aconteceu.
        tipo:      ciúme, rivalidade, mágoa ou desconfiança (só ao criar ou mudar).
        percebida: False se o protagonista ainda não percebeu — o jogador não
                   vê até você chamar de novo com percebida=True.
    """
    from rpg import tensoes
    return tensoes.ajustar(pessoa_a, pessoa_b, delta, motivo, tipo, percebida)


def ajustar_renome(delta: int, motivo: str = "") -> str:
    """
    Muda o renome do grupo (0 a 100: desconhecidos, falados na região,
    conhecidos no reino, famosos, lendários). Chame quando um feito se
    espalharia: salvar uma cidade, matar um dragão, uma vergonha pública.
    ±5 um feito local · ±15 um feito que corre o reino · ±30 algo que vira canção.

    Args:
        delta:  Quanto somar (negativo para cair no esquecimento ou na vergonha).
        motivo: O feito.
    """
    from rpg import faccoes
    return faccoes.ajustar_renome(delta, motivo)


def ajustar_reputacao(faccao: str, delta: int = 0, motivo: str = "", tipo: str = "",
                      descricao: str = "", conhecida: bool = True) -> str:
    """
    Muda a reputação do grupo com uma facção — reino, guilda, ordem, cidade,
    culto, clã. Cria a facção se ela ainda não existir. Vai de -100 (inimigos
    declarados) a +100 (heróis da causa). ±10 um favor ou afronta · ±25 algo
    que a facção não esquece · ±50 salvar ou trair a facção.

    Args:
        faccao:    Nome da facção.
        delta:     Quanto somar (negativo para piorar).
        motivo:    O que o grupo fez.
        tipo:      reino, guilda, ordem, cidade, culto... (ao criar).
        descricao: Uma frase sobre a facção (ao criar).
        conhecida: False se o grupo ainda não sabe que ela existe (o jogador não vê).
    """
    from rpg import faccoes
    return faccoes.ajustar_reputacao(faccao, delta, motivo, tipo, descricao, conhecida)


def conceder_titulo(quem: str, titulo: str, motivo: str = "", efeito: str = "") -> str:
    """
    O mundo passa a chamar alguém (ou o grupo) por um título: "Matadora do Wyrm
    de Cinza", "Os Sem-Bandeira". Dê títulos raros, por feitos que as pessoas
    comentariam. Use o título na narração: é como os outros os chamam.

    Args:
        quem:   Nome do personagem, ou "o grupo".
        titulo: O título.
        motivo: O feito que o originou.
        efeito: O que ele muda ("abre as portas da nobreza", "atrai caçadores de recompensa").
    """
    from rpg import faccoes
    return faccoes.conceder_titulo(quem, titulo, motivo, efeito)


def registrar_mudanca(local: str, mudanca: str, causa: str = "") -> str:
    """
    Registra como um lugar mudou pelo que o grupo fez (ou deixou de fazer): "a
    ponte foi reconstruída", "a vila prosperou", "o templo virou ruína". O
    jogador vê na ficha do local e no mapa, e você recebe ao voltar lá.

    Args:
        local:   O lugar.
        mudanca: O que mudou.
        causa:   Por quê (o que o grupo fez).
    """
    from rpg import mudancas
    return mudancas.registrar(local, mudanca, causa)


def ajustar_lealdade(nome: str, delta: int, motivo: str = "") -> str:
    """
    Muda a lealdade de um companheiro (-100 à beira de partir, +100 até o fim).
    Não é o quanto ele gosta do grupo (isso é a atitude): é se ele fica quando
    custar caro. Sobe quando o grupo honra o que ele valoriza, cai quando o
    trai ou o ignora. ±10 um gesto · ±25 uma escolha que o toca · ±40 trair ou
    salvar o que ele mais ama. Lealdade muito baixa pode virar abandono.

    Args:
        nome:   O companheiro.
        delta:  Quanto somar.
        motivo: O que aconteceu.
    """
    from rpg import lacos
    return lacos.ajustar_lealdade(nome, delta, motivo)


def definir_arco(nome: str, objetivo: str = "", arco: str = "") -> str:
    """
    Dá a um companheiro um objetivo pessoal e um arco — a história DELE:
    redenção, vingança, uma dívida, um amor perdido. Defina cedo; o arco é o
    que faz o companheiro ser gente.

    Args:
        nome:     O companheiro.
        objetivo: O que ele quer ("limpar o nome do pai").
        arco:     O arco em poucas palavras ("A redenção de Kael").
    """
    from rpg import lacos
    return lacos.definir_arco(nome, objetivo, arco)


def avancar_arco(nome: str, passo: str, estado: str = "") -> str:
    """
    Avança o arco de um companheiro com o que aconteceu na história, e fecha
    quando acabar.

    Args:
        nome:   O companheiro.
        passo:  O que aconteceu no arco ("Encontrou o irmão vivo").
        estado: Só ao fechar: cumprido, falhou ou abandonado.
    """
    from rpg import lacos
    return lacos.avancar_arco(nome, passo, estado)


def registrar_lenda(titulo: str, tipo: str = "lenda", verdade: str = "", conhecida: bool = False) -> str:
    """
    Registra uma lenda, profecia, artefato perdido, mistério ou ruína do mundo,
    com a VERDADE que só você sabe. O grupo não vê enquanto não ouvir falar
    dela; depois, junta fragmentos. Registre cedo, para plantar pistas.

    Args:
        titulo:    O nome ("A Coroa Afogada").
        tipo:      lenda, profecia, artefato perdido, mistério ou ruína.
        verdade:   O que ela é de fato — só para você.
        conhecida: True se o grupo já ouviu falar dela.
    """
    from rpg import lendas
    return lendas.registrar(titulo, tipo, verdade, conhecida)


def revelar_fragmento(titulo: str, fragmento: str, fonte: str = "") -> str:
    """
    O grupo descobre um pedaço de uma lenda: o que um bardo cantou, o que diz
    uma inscrição, o que viram numa ruína. Revele em pedaços, pela boca do
    mundo, e nunca a verdade inteira de uma vez.

    Args:
        titulo:    A lenda.
        fragmento: O que o grupo ficou sabendo.
        fonte:     De onde ("um velho pescador", "a inscrição do altar").
    """
    from rpg import lendas
    return lendas.revelar_fragmento(titulo, fragmento, fonte)


def resolver_lenda(titulo: str, desfecho: str) -> str:
    """
    Fecha uma lenda quando a história a resolve: o artefato achado, a profecia
    cumprida (ou quebrada), o mistério explicado.

    Args:
        titulo:   A lenda.
        desfecho: O que a história revelou.
    """
    from rpg import lendas
    return lendas.resolver(titulo, desfecho)


def registrar_criatura(nome: str, descricao: str = "", tipo: str = "",
                       encontro: bool = True, derrotada: bool = False) -> str:
    """
    Põe uma criatura no bestiário do grupo, ou completa a página dela. Chame
    na primeira vez que o grupo encontrar cada espécie, mesmo comum, com uma
    frase de descrição. As lutas com fichas o motor já conta sozinho (encontros
    e derrotas); fora delas, use derrotada=True quando a vencerem.

    Args:
        nome:      A criatura.
        descricao: Como ela é.
        tipo:      fera, morto-vivo, dragão, fada...
        encontro:  Conta mais um encontro.
        derrotada: Conta mais uma derrotada.
    """
    from rpg import bestiario
    return bestiario.registrar(nome, descricao, tipo, encontro, derrotada)


def anotar_criatura(nome: str, nota: str, tipo: str = "fato") -> str:
    """
    O grupo descobre algo sobre uma criatura: um hábito, uma lenda, uma
    FRAQUEZA (tipo="fraqueza"). Só o que eles descobriram de fato.

    Args:
        nome: A criatura.
        nota: O que descobriram.
        tipo: "fato" ou "fraqueza".
    """
    from rpg import bestiario
    return bestiario.anotar(nome, nota, tipo)


def ver_mundo() -> str:
    """Renome, facções, títulos, laços, lendas (com a verdade) e o bestiário, para você se situar."""
    from rpg import mundo
    return mundo.bloco_de_cena().strip() or "Nada registrado ainda."


def ver_segredos() -> str:
    """Todos os segredos, inclusive os que o protagonista ainda não sabe."""
    from rpg import segredos
    return segredos.resumo_para_o_mestre()


def ver_relacoes() -> str:
    """Todas as relações com o protagonista: vínculo, estágio, afeto, confiança e momentos."""
    from rpg import relacoes
    return relacoes.resumo_para_o_mestre()


def get_attitude(name: str) -> str:
    """
    Mostra a atitude de um NPC e o que a construiu.

    Args:
        name: Nome do NPC.
    """
    char = memory.campaign["characters"].get(memory.char_key(name))
    if not char:
        return f"Personagem '{name}' não encontrado."
    valor           = atitude_de(char)
    rotulo, conduta = _faixa_atitude(valor)
    linhas = [f"{char['name']}: **{valor:+d}** ({rotulo}) — {conduta}."]
    hist = char.get("atitude_historico") or []
    if hist:
        linhas.append("   Como chegou aí:")
        for h in hist:
            linhas.append(f"     {h.get('delta', 0):+d}  {h.get('motivo', '')} "
                          f"(cap. {h.get('cap', '?')})")
    return "\n".join(linhas)


def list_attitudes() -> str:
    """Todos os NPCs que já formaram opinião sobre o grupo, do pior ao melhor."""
    com_opiniao = [
        (atitude_de(c), c) for c in memory.campaign["characters"].values()
        if c.get("atitude") not in (None, 0)
    ]
    if not com_opiniao:
        return "Nenhum NPC formou opinião sobre o grupo ainda."
    com_opiniao.sort(key=lambda par: par[0])
    linhas = []
    for valor, c in com_opiniao:
        rotulo, _ = _faixa_atitude(valor)
        linhas.append(f"  {valor:+4d}  {c['name']} ({rotulo})")
    return "Atitude dos NPCs em relação ao grupo:\n" + "\n".join(linhas)


# ---------------------------------------------------------------------------
# Contexto dinâmico por cena (mais barato que get_full_context)
# ---------------------------------------------------------------------------

def get_scene_context(extra_characters: str = "", extra_locations: str = "") -> str:
    """
    Retorna apenas o contexto relevante para a cena atual:
    estado do mundo, grupo, personagens e local presentes agora,
    flags ativas e os 3 eventos mais recentes.

    Use este em vez de get_full_context() durante o jogo normal.
    Reserve get_full_context() apenas para reancoragem após retomada.

    Args:
        extra_characters: Nomes adicionais (vírgula) a incluir além do local atual.
        extra_locations:  Nomes adicionais de locais a incluir.
    """
    c    = memory.campaign
    parts = []
    # Encanto vencido acaba antes de a cena ser contada ao mestre.
    from rpg import encantos as _encantos_cena
    _fim_enc = _encantos_cena.expirar()

    # Estado do mundo
    parts.append(
        f"[Cap.{c['chapter']} | {c['current_location'] or 'local desconhecido'}]\n"
        f"Cena: {c['current_scene'] or 'não definida'}"
    )

    # Relógio: sem ele na cena o agente não tem como saber que anoiteceu nem
    # há quanto tempo ninguém dorme — e voltaria a tratar descanso como grátis.
    # Sempre, mesmo antes do primeiro advance_time: sem a linha, o mestre não
    # via que o mundo estava parado às 8h do dia 1.
    from rpg.tools_dnd import _periodo, hora_do_relogio
    rel = c.get("relogio")
    if rel:
        h = hora_do_relogio(rel)
        parts.append(f"Tempo: Dia {rel.get('dia', 1)}, {h:02d}h ({_periodo(h)})")
    else:
        parts.append("Tempo: Dia 1, 08h (manhã) — o relógio ainda não andou nesta campanha; "
                     "use advance_time() quando a história consumir tempo")

    if _fim_enc:
        parts.append("Encanto que acabou agora (narre a reação): " + " ".join(_fim_enc))

    # Resumo (só as primeiras 3 linhas para economizar tokens)
    summary = c.get("story_summary", "")
    if summary:
        short = "\n".join(summary.splitlines()[:3])
        parts.append(f"Resumo: {short}")

    # Grupo
    if c["party"]:
        party_str = ", ".join(f"{m['name']} ({m['role']})" for m in c["party"])
        parts.append(f"Grupo: {party_str}")

    # Personagens relevantes: os do local atual + extras solicitados
    current_loc_norm = (c.get("current_location") or "").lower()
    extra_names = {n.strip().lower() for n in extra_characters.split(",") if n.strip()}

    # ATENÇÃO ao que esta lista é e ao que ela NÃO é. Não existe registro de
    # quem está fisicamente na cena. O que dá para inferir é "é do grupo"
    # (confiável) e "o local atual aparece na descrição/notas do personagem"
    # (indício fraco: o texto de um NPC menciona o lugar para sempre, mesmo
    # depois de ele ter saído dali).
    #
    # O bloco era rotulado só "Personagens:" e a instrução mandava confiar nele
    # para saber QUEM ESTÁ PRESENTE. O agente então tratava a lista como elenco
    # da cena — e chegou a rolar iniciativa para NPC que estava em outro ponto
    # da história. O rótulo agora diz exatamente o que a lista significa.
    no_grupo = set()
    relevant_chars = []
    for key, ch in c["characters"].items():
        # O "onde está" gravado é indício forte; o local citado no texto do
        # personagem continua valendo para campanhas sem ele.
        in_location = current_loc_norm and (
            locais.norm(ch.get("local", "")) == locais.norm(current_loc_norm)
            or current_loc_norm in (ch.get("notes", "") + ch.get("description", "")).lower())
        explicitly_requested = key in extra_names or ch["name"].lower() in extra_names
        in_party = any(m["name"].lower().strip() == key for m in c["party"])
        if in_location or explicitly_requested or in_party:
            relevant_chars.append(ch)
            if in_party:
                no_grupo.add(id(ch))

    # Sem ninguém selecionado, cai na campanha inteira — útil no começo, quando
    # ainda não há grupo nem local. Mas aí a lista é ainda MENOS um elenco de
    # cena, e o rótulo tem de avisar.
    campanha_inteira = False
    if not relevant_chars:
        relevant_chars = list(c["characters"].values())
        campanha_inteira = True

    if relevant_chars:
        lines = []
        for ch in relevant_chars:
            marca = " [grupo]" if id(ch) in no_grupo else ""
            lines.append(f"• {ch['name']}{marca} ({ch['status']}): {ch['description'][:80]}")
            if ch.get("traits"):
                lines.append(f"  Traços: {ch['traits'][:60]}")
            # O que o jogador já viu na ficha: o mestre não conta de novo como
            # novidade nem registra em dobro.
            sabido = [f for f in (ch.get("conhecido") or []) if isinstance(f, str)]
            if sabido:
                lines.append("  Grupo sabe: " + "; ".join(s[:60] for s in sabido[-3:]))
            # O que ele sente por OUTRAS pessoas da cena (rpg/entre.py). Sem
            # isto, o mestre escreve a relação no fechamento do turno e no
            # turno seguinte não sabe mais que ela existe — e a companheira
            # que odeia a outra volta a tratá-la com carinho.
            if ch.get("entre"):
                from rpg import entre as _entre
                linha = _entre.para_o_mestre(ch.get("name", ""))
                if linha:
                    lines.append("  " + linha)
            # Enfeitiçado: o mestre narra o guarda tratando o clérigo como
            # amigo — e sabe até quando (rpg/encantos.py).
            from rpg import encantos as _encantos
            _enc = _encantos.nota(ch)
            if _enc:
                lines.append("  ENCANTO: " + _enc)
        titulo = (
            "Personagens conhecidos (a campanha INTEIRA — ainda não há grupo "
            "nem local para filtrar; quem está na cena quem decide é você)"
            if campanha_inteira else
            "Personagens conhecidos — os marcados [grupo] estão com o jogador; "
            "os demais apenas têm LIGAÇÃO com este local e podem não estar "
            "presentes agora"
        )
        parts.append(titulo + ":\n" + "\n".join(lines))

    # Local atual
    loc_data = c["locations"].get(current_loc_norm)
    extra_loc_names = {n.strip().lower() for n in extra_locations.split(",") if n.strip()}

    locs_to_show = []
    if loc_data:
        locs_to_show.append(loc_data)
    for key, loc in c["locations"].items():
        if key in extra_loc_names and loc not in locs_to_show:
            locs_to_show.append(loc)

    if locs_to_show:
        lines = []
        for loc in locs_to_show:
            lines.append(f"• {loc['name']}: {loc['description'][:100]}")
            if loc.get("details"):
                lines.append(f"  Detalhes: {loc['details'][:80]}")
        parts.append("Locais:\n" + "\n".join(lines))

    # O que fica em volta do local atual: o jogador vê isto na ficha do local
    # e pode clicar em "Ir até lá" — o mestre precisa enxergar o mesmo mapa.
    if c.get("current_location"):
        atual = c["current_location"]
        mapa = []
        trilha = locais.caminho(atual)
        if len(trilha) > 1:
            mapa.append("Fica em: " + " › ".join(trilha[:-1]))
        dentro = locais.filhos(atual)
        if dentro:
            mapa.append("Dentro daqui: " + ", ".join(
                f"{f['nome']}{' (loja)' if f['tipo'] == 'loja' else ''}" for f in dentro))
        gente = locais.pessoas_em(atual)
        if gente:
            mapa.append("Estão aqui: " + ", ".join(p.get("name", "") for p in gente))
        if mapa:
            parts.append("Mapa do local atual:\n" + "\n".join(f"• {m}" for m in mapa))

    # Missões ativas — o jogador pergunta "o que a gente tinha que fazer?" e a
    # resposta não pode depender de o agente lembrar de vinte cenas atrás.
    ativas = [m for m in (c.get("quests") or {}).values()
              if m.get("status") == "ativa"]
    if ativas:
        linhas = []
        for m in ativas[:5]:
            feitos = sum(1 for o in m.get("objetivos", []) if o.get("feito"))
            total  = len(m.get("objetivos", []))
            passo  = next((o["texto"] for o in m.get("objetivos", [])
                           if not o.get("feito") and not o.get("falhou")), "")
            linhas.append(f"• {m['titulo']} ({feitos}/{total})"
                          + (f" → falta: {passo}" if passo else ""))
        parts.append("Missões ativas:\n" + "\n".join(linhas))

    # Quem já formou opinião sobre o grupo. Só os que saíram do neutro — o
    # resto seria ruído.
    opinioes = [
        (atitude_de(ch), ch) for ch in c["characters"].values()
        if ch.get("atitude") not in (None, 0)
    ]
    if opinioes:
        opinioes.sort(key=lambda par: par[0])
        parts.append("Atitude dos NPCs: " + " | ".join(
            f"{ch['name']} {valor:+d} ({_faixa_atitude(valor)[0]})"
            for valor, ch in opinioes[:8]))

    # Flags ativas
    if c["quest_flags"]:
        flags_str = " | ".join(f"{k}={v}" for k, v in c["quest_flags"].items())
        parts.append(f"Flags: {flags_str}")

    # Últimos 3 eventos
    if c["events"]:
        recent = c["events"][-3:]
        lines  = [f"• #{e['index']}: {e['summary']} → {e['consequence']}" for e in recent]
        parts.append("Eventos recentes:\n" + "\n".join(lines))

    # ── Status D&D e combate ────────────────────────────────────────────
    party_names   = {m["name"].lower() for m in c["party"]}
    cs            = c.get("combat_state", {})
    combat_active = cs.get("is_active", False)

    def _bar(cur, mx, w=8):
        pct    = cur / mx if mx > 0 else 0
        filled = int(pct * w)
        return "▓" * filled + "░" * (w - filled)

    def _warn(ch, s):
        st = (ch.get("status") or "").lower()
        if st == "morto":                          return ""
        if s["vida_atual"] == 0:                   return " INCONSCIENTE"
        if s["vida_atual"] <= s["vida_max"] // 4:  return " CRÍTICO"
        return ""

    def _conds(ch):
        cds = [cd.get("nome", "") for cd in (ch.get("sheet") or {}).get("condicoes", []) if cd.get("nome")]
        return "  [" + ", ".join(cds) + "]" if cds else ""

    if combat_active:
        # COMBATE: mostra TODOS os combatentes (grupo E inimigos) com HP/CA/
        # condições — é a informação que o agente precisa para narrar e decidir.
        order   = cs.get("initiative_order", [])
        idx     = cs.get("current_turn_index", 0)
        round_n = cs.get("round", 1)
        current = order[idx] if order and 0 <= idx < len(order) else "?"
        lines = []
        for i, nome in enumerate(order):
            mark = "->" if i == idx else "  "
            ch   = c["characters"].get(memory.char_key(nome))
            if not ch or not ch.get("sheet"):
                lines.append(f"  {mark} {nome}")
                continue
            s    = ch["sheet"]
            icon = "" if memory.is_party_member(ch) else "[inimigo] "
            mana = f"  Mana {s['mana_atual']}/{s['mana_max']}" if s.get("mana_max", 0) else ""
            lines.append(
                f"  {mark} {icon}{ch['name']} Nv.{s['nivel']} {s['classe']}"
                f"  PV[{_bar(s['vida_atual'], s['vida_max'])}]{s['vida_atual']}/{s['vida_max']}"
                f"{mana}  CA {s['ca']}{_warn(ch, s)}{_conds(ch)}"
            )
        order_str = " → ".join(f"[{n}]" if i == idx else n for i, n in enumerate(order))
        parts.append(
            f"COMBATE ATIVO — Rodada {round_n} | Vez de: {current}\n"
            + "\n".join(lines)
            + f"\n   Ordem: {order_str}"
        )
    else:
        # FORA DE COMBATE: status do grupo (membros com ficha).
        dnd_chars = [
            ch for key, ch in c["characters"].items()
            if ch.get("sheet") and (key in party_names or ch["name"] == c.get("protagonist", ""))
        ]
        if dnd_chars:
            status_lines = []
            for ch in dnd_chars:
                s = ch["sheet"]
                status_lines.append(
                    f"  {ch['name']} Nv.{s['nivel']} {s['classe']}{_warn(ch, s)}"
                    f"  PV[{_bar(s['vida_atual'], s['vida_max'])}]{s['vida_atual']}/{s['vida_max']}"
                    f"  Mana {s['mana_atual']}/{s['mana_max']}  CA {s['ca']}{_conds(ch)}"
                )
            parts.append("Status D&D:\n" + "\n".join(status_lines))

    return "\n\n".join(parts)


# ---------------------------------------------------------------------------
# Contexto geral
# ---------------------------------------------------------------------------

def get_full_context() -> str:
    """
    Retorna um dump completo da memória da campanha: estado do mundo,
    grupo, personagens, locais, flags, eventos e resumo da história.
    Útil para reancoragem narrativa.
    """
    c = memory.campaign
    parts = []

    parts.append("=== ESTADO DO MUNDO ===")
    parts.append(
        f"Capítulo: {c['chapter']}  |  "
        f"Local atual: {c['current_location'] or 'desconhecido'}  |  "
        f"Cena atual: {c['current_scene'] or 'não definida'}"
    )

    parts.append("\n=== RESUMO DA HISTÓRIA ===")
    parts.append(c["story_summary"] or "Nenhum resumo registrado ainda.")

    parts.append("\n=== GRUPO ===")
    if c["party"]:
        parts.append("\n".join(f"• {m['name']} ({m['role']}): {m['notes']}" for m in c["party"]))
    else:
        parts.append("Nenhum membro no grupo.")

    parts.append("\n=== PERSONAGENS ===")
    if c["characters"]:
        for ch in c["characters"].values():
            parts.append(
                f"• {ch['name']} ({ch['status']})\n"
                f"  {ch['description']}\n"
                f"  Traços: {ch['traits']}\n"
                f"  Notas: {ch['notes']}"
            )
    else:
        parts.append("Nenhum.")

    parts.append("\n=== LOCAIS ===")
    if c["locations"]:
        for loc in c["locations"].values():
            parts.append(
                f"• {loc['name']}\n"
                f"  {loc['description']}\n"
                f"  Detalhes: {loc['details']}\n"
                f"  Notas: {loc['notes']}"
            )
    else:
        parts.append("Nenhum.")

    parts.append("\n=== FLAGS ===")
    if c["quest_flags"]:
        parts.append("\n".join(f"  {k} = {v}" for k, v in c["quest_flags"].items()))
    else:
        parts.append("Nenhuma.")

    parts.append("\n=== LINHA DO TEMPO ===")
    if c["events"]:
        for e in c["events"]:
            parts.append(
                f"#{e['index']}: {e['summary']} "
                f"(Local: {e['location']}, "
                f"Personagens: {e['characters_involved']}, "
                f"Consequência: {e['consequence']})"
            )
    else:
        parts.append("Nenhum evento registrado.")

    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Lista exportável de todas as ferramentas
# ---------------------------------------------------------------------------

ALL_TOOLS = [
    # Personagens
    save_character,
    set_character_location,
    add_character_knowledge,
    get_character,
    list_characters,
    update_character_status,
    # Grupo
    add_party_member,
    remove_party_member,
    list_party,
    # Locais
    save_location,
    get_location,
    list_locations,
    # Eventos
    save_event,
    get_recent_events,
    # Estado do mundo
    update_world_state,
    update_story_summary,
    # Flags
    set_flag,
    get_flag,
    list_flags,
    clear_flag,
    # Diário
    add_diary_entry,
    get_diary,
    # Onda 4 — missões como objetos (qualquer estilo de campanha)
    add_quest,
    update_quest_objective,
    complete_quest,
    list_quests,
    get_quest,
    # Onda 4 — atitude de NPC (idem)
    adjust_attitude,
    get_attitude,
    list_attitudes,
    # Relações do romance (afeto e confiança; só entram no romance)
    ajustar_relacao,
    mudar_estagio,
    marcar_momento,
    ver_relacoes,
    guardar_segredo,
    revelar_segredo,
    ver_segredos,
    marcar_encontro,
    resolver_encontro,
    ajustar_tensao,
    # O mundo da fantasia (só fantasia e dark fantasy)
    ajustar_renome,
    ajustar_reputacao,
    conceder_titulo,
    registrar_mudanca,
    ajustar_lealdade,
    definir_arco,
    avancar_arco,
    registrar_lenda,
    revelar_fragmento,
    resolver_lenda,
    registrar_criatura,
    anotar_criatura,
    ver_mundo,
    # Contexto (dinâmico e completo)
    get_scene_context,
    get_full_context,
    # Ferramentas D&D (motor de regras)
    *DND_TOOLS,
]