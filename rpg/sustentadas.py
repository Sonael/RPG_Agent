"""
Magias que continuam depois de conjuradas.

Duas famílias que o motor tratava como um golpe só:

SUSTENTADAS — enquanto a concentração dura, usar de novo não é conjurar de
novo: Convocar Relâmpago chama outro raio, a Lâmina Flamejante ataca outra
vez, o Toque Vampírico drena de novo. Cada uso cobrava a mana inteira, e
concentrar-se nelas não servia para nada.

PERSISTENTES — a área fica no campo (Espíritos Guardiões, Névoa Mortal,
Muralha de Fogo). Feria uma vez, ao ser conjurada, e sumia. Agora fere quem
entra nela e quem começa o turno dentro. Quem já foi pego na conjuração não
leva outra vez no começo do primeiro turno: a conta por rodada é a do SRD, só
que o primeiro dano aparece na hora em vez de esperar.
"""
import random

from rpg import memory

# nome_srd → (o que gasta ao repetir, o que a tela diz)
SUSTENTADAS = {
    "Call Lightning": ("acao", "a nuvem ainda está lá: outro raio, sem gastar mana"),
    "Moonbeam": ("acao", "mover o raio de luar para outro lugar, sem gastar mana"),
    "Flaming Sphere": ("bonus", "rolar a esfera contra alguém, sem gastar mana"),
    "Flame Blade": ("acao", "atacar com a lâmina, sem gastar mana"),
    "Vampiric Touch": ("acao", "tocar de novo, sem gastar mana"),
    "Heat Metal": ("bonus", "o metal queima de novo, sem gastar mana"),
    "Sunbeam": ("acao", "outro raio de sol, sem gastar mana"),
    "Arcane Hand": ("bonus", "a mão golpeia de novo, sem gastar mana"),
    "Eyebite": ("acao", "outro alvo para o olhar, sem gastar mana"),
    "Telekinesis": ("acao", "mover de novo, sem gastar mana"),
    "Arcane Sword": ("bonus", "a espada de força golpeia de novo, sem gastar mana"),
}
MARCAS = ("Hunter's Mark", "Hex")

# nome_srd → como a área fica no campo
#   segue: anda com quem conjurou; so_inimigos: poupa o lado de quem conjurou;
#   condicao: o que a falha deixa; rodadas: sem concentração, dura isto
#   encobre: ali ninguém vê nem é visto; tipo: o dano de depois difere do primeiro
PERSISTENTES = {
    "Spirit Guardians": {"segue": True, "so_inimigos": True},
    "Moonbeam": {}, "Flaming Sphere": {}, "Cloudkill": {"encobre": True}, "Insect Plague": {}, "Blade Barrier": {},
    "Wall of Fire": {}, "Wall of Thorns": {"tipo": "slashing"}, "Incendiary Cloud": {"encobre": True},
    "Black Tentacles": {"condicao": "Contido"},
    "Web": {"condicao": "Contido"},
    "Stinking Cloud": {"condicao": "Enjoado", "encobre": True},
    "Sleet Storm": {"condicao": "Caído", "encobre": True},
    "Grease": {"condicao": "Caído", "rodadas": 10},
    # O guardião some depois de causar 60 de dano ao todo.
    "Guardian of Faith": {"so_inimigos": True, "rodadas": 4800, "limite": 60},
}


def _td():
    from rpg import tools_dnd
    return tools_dnd


def _srd(hab: dict) -> dict:
    from rpg import resolucao
    return resolucao._magia_srd(hab) or {}


def em_curso(char: dict | None, hab: dict) -> dict | None:
    """A concentração de `char`, quando é nesta mesma magia."""
    td = _td()
    atual = ((char or {}).get("sheet") or {}).get("concentracao") or {}
    return atual if atual and td._norm_txt(atual.get("magia", "")) == td._norm_txt(hab.get("nome", "")) else None


def _marcado_caiu(char: dict, hab: dict) -> bool:
    """A Marca do Caçador (ou a Maldição) está sobre alguém que já caiu: passa a outro sem mana."""
    td = _td()
    for e in td._efeitos_de(char):
        if e.get("contra") and td._norm_txt(e.get("magia", "")) == td._norm_txt(hab.get("nome", "")):
            alvo = memory.campaign.get("characters", {}).get(e["contra"]) or {}
            return (int((alvo.get("sheet") or {}).get("vida_atual", 0) or 0) <= 0
                    or (alvo.get("status") or "").lower() in td.DEFEATED_STATUSES)
    return False


def de_graca(char: dict | None, hab: dict) -> str:
    """O texto do uso sem mana desta magia agora; '' quando conjurar custa."""
    nome = _srd(hab).get("nome_srd", "")
    if not char or not nome or not em_curso(char, hab):
        return ""
    if nome in MARCAS:
        return "o marcado caiu: passa a marca para outro, sem gastar mana" if _marcado_caiu(char, hab) else ""
    return SUSTENTADAS[nome][1] if nome in SUSTENTADAS else ""


def slot(char: dict | None, hab: dict) -> str:
    """O que gasta repetir a magia em curso; '' quando ela não está em curso."""
    nome = _srd(hab).get("nome_srd", "")
    return SUSTENTADAS[nome][0] if nome in SUSTENTADAS and de_graca(char, hab) else ""


# ---------------------------------------------------------------------------
# As áreas que ficam
# ---------------------------------------------------------------------------

def abrir(char: dict, hab: dict, zona: str, pegos: list[dict], dado: str, tipo: str, cd: int) -> str:
    """Deixa a área no campo depois da conjuração. '' quando a magia não fica."""
    m = _srd(hab)
    cfg = PERSISTENTES.get(m.get("nome_srd", ""))
    cs = memory.campaign.get("combat_state") or {}
    if cfg is None or not cs.get("is_active"):
        return ""
    td = _td()
    eu = memory.char_key(char.get("name", ""))
    lista = [z for z in cs.get("efeitos_de_zona") or []
             if not (isinstance(z, dict) and z.get("de") == eu
                     and td._norm_txt(z.get("magia", "")) == td._norm_txt(hab.get("nome", "")))]
    e = {"tipo": "dano" if dado else "condicao", "nome": m.get("nome") or hab.get("nome", ""),
         "magia": hab.get("nome", ""), "de": eu, "dado": dado, "tipo_dano": cfg.get("tipo") or tipo,
         "save": m.get("salvaguarda", ""), "cd": int(cd or 0), "metade": bool(m.get("metade_se_passar")),
         "condicao": cfg.get("condicao", ""), "so_inimigos": bool(cfg.get("so_inimigos")),
         "ja_pegou": [memory.char_key(c.get("name", "")) for c in pegos]}
    if cfg.get("encobre"):
        e["encobre"] = True
    if cfg.get("limite"):
        e["resta"] = max(0, int(cfg["limite"]) - 20 * len(pegos))
    if m.get("concentracao"):
        e["concentracao_de"] = eu
    else:
        e["ate_rodada"] = int(cs.get("round", 1) or 1) + int(cfg.get("rodadas", 10))
    if td._zonas_ativas():
        if cfg.get("segue"):
            e["segue"] = eu
        else:
            e["zona"] = zona or (td._zona_de(pegos[0]["name"]) if pegos else td._zona_de(char["name"]))
    else:
        # Sem zonas ninguém sabe quem está perto: a área cobre quem ela pegou.
        e["criaturas"] = list(e["ja_pegou"])
    lista.append(e)
    cs["efeitos_de_zona"] = lista
    return (f"\n   {e['nome']} continua no campo: quem começar o turno"
            + (" dentro dela" if not e.get("criaturas") else "") + " ou entrar nela sofre de novo.")


def _vale(e: dict) -> bool:
    if "resta" in e and int(e.get("resta") or 0) <= 0:
        return False
    if e.get("concentracao_de"):
        return _td()._concentracao_segue(e)
    cs = memory.campaign.get("combat_state") or {}
    return int(e.get("ate_rodada", 0) or 0) >= int(cs.get("round", 1) or 1)


def _cobre(e: dict, chave: str, zona: str) -> bool:
    if e.get("criaturas") is not None:
        return chave in e["criaturas"]
    td = _td()
    onde = td._zona_de(e["segue"]) if e.get("segue") else e.get("zona")
    return bool(onde) and onde == zona


def sofrer(ch: dict, entrando: bool = False) -> list[str]:
    """
    O que as áreas em volta de `ch` fazem com ele agora: no começo do turno
    dele, ou ao entrar na zona. Devolve as linhas para o registro.
    """
    td = _td()
    cs = memory.campaign.get("combat_state") or {}
    if not cs.get("is_active") or not ch or not ch.get("sheet"):
        return []
    chave, zona = memory.char_key(ch.get("name", "")), td._zona_de(ch.get("name", ""))
    linhas = []
    for e in list(cs.get("efeitos_de_zona") or []):
        if not isinstance(e, dict) or e.get("tipo") not in ("dano", "condicao", "espinhos") or not _vale(e):
            continue
        if not _cobre(e, chave, zona):
            continue
        if (e["tipo"] == "espinhos" or e.get("so_entrando")) and not entrando:
            continue                       # Crescer Espinhos e os estrepes só ferem quem anda
        if chave in (e.get("ja_pegou") or []) and not entrando:
            e["ja_pegou"].remove(chave)
            continue
        quem = memory.campaign["characters"].get(e.get("de") or "") or {}
        if e["tipo"] != "espinhos" and chave == e.get("de"):
            continue                       # como na conjuração: a área poupa quem a pôs
        if e.get("so_inimigos") and memory.luta_com_o_grupo(quem) == memory.luta_com_o_grupo(ch):
            continue
        if (ch.get("status") or "").lower() in td.DEFEATED_STATUSES or int(ch["sheet"].get("vida_atual", 0) or 0) <= 0:
            break
        linhas.append(_ferir(ch, e, quem))
    return linhas


def _ferir(ch: dict, e: dict, quem: dict) -> str:
    td = _td()
    from rpg import passivas
    passou, linha = False, ""
    if e.get("save"):
        passou, linha = td._rolar_salvaguarda(ch, e["save"], int(e.get("cd") or 10), contra=e.get("condicao", ""))
        linha = f" ({linha} — {'passou' if passou else 'falhou'})"
    texto = f"{e['nome']} pega {ch['name']}{linha}"
    dano = 0
    if e.get("dado"):
        n, faces, bonus = td._parse_dice(e["dado"])
        dano = sum(random.randint(1, faces) for _ in range(n)) + bonus
        if passou:
            dano = dano // 2 if e.get("metade") else 0
        dano, nota = passivas.evasao(ch, e.get("save", ""), passou, bool(e.get("metade")), dano)
        if nota:
            texto += f" [{nota}]"
    if "resta" in e:
        dano = min(dano, int(e["resta"]))
        e["resta"] = int(e["resta"]) - dano
    if dano > 0:
        res = td._apply_damage(ch, dano, e.get("tipo_dano", ""), source_name=quem.get("name", e["nome"]),
                               arma_magica=True)
        texto += (f": {res['dano']} de dano"
                  + (f" [{'; '.join(res['notas'])}]" if res["notas"] else "")
                  + f" • HP {res['hp_antes']}→{res['hp_depois']}")
        if res["hp_depois"] == 0 and res["hp_antes"] > 0:
            texto += td._mark_at_zero_hp(ch, quem.get("name", e["nome"]))
    elif e.get("dado"):
        texto += ": nenhum dano"
    if e.get("condicao") and e.get("save") and not passou and int(ch["sheet"].get("vida_atual", 0) or 0) > 0:
        texto += por_condicao(ch, e["condicao"], e, quem)
    cs = memory.campaign.get("combat_state") or {}
    if e.get("para") and not passou:
        texto += " — para de andar neste turno"
        eco = cs.get("turn_economy") or {}
        eco.update(movimento_usado=True, movimento_extra=0)
    if e.get("uma_vez") and not passou:
        cs["efeitos_de_zona"] = [x for x in cs.get("efeitos_de_zona") or [] if x is not e]
    td._log_combat_event("area_dano", quem.get("name", ""), ch["name"], msg=texto, dano=dano,
                         hp=ch["sheet"].get("vida_atual"))
    return texto


def por_condicao(ch: dict, nome: str, e: dict, quem: dict) -> str:
    td = _td()
    if td._imune_a_condicao(ch, nome):
        return f" — imune a {nome}"
    conds = ch["sheet"].setdefault("condicoes", [])
    if any(td._norm_txt(c.get("nome", "") if isinstance(c, dict) else str(c)) == td._norm_txt(nome) for c in conds):
        return ""
    c = {"nome": nome, "duracao": None, "por": quem.get("name", ""), "magia": e.get("magia", "")}
    if e.get("escapa_cd"):
        c.update(da_rede=True, escapa_cd=int(e["escapa_cd"]), preso_em=e.get("magia", ""))
    if nome == "Enjoado":
        c["duracao"] = 1                   # perde a ação deste turno; no próximo, outro teste
    if e.get("concentracao_de") and nome != "Caído":
        c["concentracao_de"] = e["concentracao_de"]
    conds.append(c)
    return f" — {nome.upper()}"


def ao_mudar_de_zona(ch: dict, saindo_de: str = "") -> list[str]:
    """Entrou numa zona com área de magia. Crescer Espinhos fere também ao sair."""
    linhas = []
    cs = memory.campaign.get("combat_state") or {}
    for e in list(cs.get("efeitos_de_zona") or []):
        if (isinstance(e, dict) and e.get("tipo") == "espinhos" and saindo_de
                and e.get("zona") == saindo_de and _vale(e)):
            linhas.append(_ferir(ch, e, memory.campaign["characters"].get(e.get("de") or "") or {}))
    if int((ch.get("sheet") or {}).get("vida_atual", 0) or 0) > 0:
        linhas += sofrer(ch, entrando=True)
    return linhas


def soltar_em_vao(char: dict, hab: dict) -> str:
    """
    A magia de concentração não pegou em ninguém (todos resistiram, o ataque
    errou): a concentração não fica presa a nada. Antes o clérigo seguia
    "concentrado em Imobilizar Pessoa" sem ninguém imobilizado, e perdia a
    Bênção seguinte por isso.
    """
    srd = _srd(hab).get("nome_srd")
    if not em_curso(char, hab) or srd in PERSISTENTES or srd in SUSTENTADAS:
        return ""
    td = _td()
    eu, magia = memory.char_key(char.get("name", "")), td._norm_txt(hab.get("nome", ""))

    def _e_desta(x):
        return (isinstance(x, dict) and x.get("concentracao_de") == eu
                and td._norm_txt(x.get("magia", "")) == magia)

    from rpg import encantos
    for ch in (memory.campaign.get("characters") or {}).values():
        if not isinstance(ch, dict):
            continue
        s = ch.get("sheet") or {}
        if any(_e_desta(x) for x in list(s.get("efeitos") or []) + list(s.get("condicoes") or [])):
            return ""
        if _e_desta(s.get("_forma_selvagem")):
            return ""                      # a Polimorfia que pegou
        enc = encantos.ativo(ch)
        if enc and enc.get("concentracao_de") == eu:
            return ""
    char["sheet"]["concentracao"] = None
    return f"\n   A magia não pegou em ninguém: {char.get('name')} não fica concentrado."
