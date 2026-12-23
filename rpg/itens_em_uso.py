"""
O que os itens fazem quando alguém os usa, golpeia com eles ou os veste.

POR QUE EXISTE
──────────────
O motor conhecia poção, pergaminho e varinha que conjura. O resto do compêndio
(a Trompa da Explosão, a Espada Dançante, o Anel do Aríete, os venenos, os
estrepes) era nome e raridade: o jogador achava o item, vestia, e nada mudava.

COMO SE DESCREVE UM ITEM
────────────────────────
Tudo sai dos dados (scripts/srd_itens_pt.json), nos dois campos de sempre:

  efeito   o que vale enquanto o item está vestido, empunhado ou sintonizado.
           Os campos comuns viram efeitos de combate (tools_dnd._efeitos); os
           da arma (no_20, decapita, ferida, golpe...) são lidos aqui, no golpe.
  uso      o que se faz com ele de propósito:
             tipo "cargas"      gasta de uma reserva que volta ao amanhecer
             tipo "poderes"     cada poder tem o seu limite, ou nenhum
             tipo "consumivel"  usar gasta a unidade
           `magias` são magias do compêndio; `poderes`, tudo que não é magia.

Um PODER:
  nome, texto     o nome no cartão e a regra em uma linha
  acao            "acao" (padrão), "bonus" ou "livre"
  mira            "inimigo", "aliado", "si", "grupo" (o lado de quem usa, por perto), "nenhum", "area" (a zona do alvo) ou
                  "area_em_si" (a zona de quem usa)
  passos          a quantas zonas chega; max: quantos pega sem zonas; todos: aliados
                  também entram na área
  cargas, por_dia, a_cada_dias, estoque    o limite (ver restam)
  modos           {id: {texto, ...campos que trocam}}, as escolhas
  ataque          bônus fixo do ataque, ou "des" (Destreza + proficiência)
  save            {atributo, cd}
  dano            {dado, tipo, metade}
  condicao        {nome, turnos, repete, horas, ate_proximo, escapa_cd, acaba_com_dano, junto}
  efeito, dura    efeito de combate em quem é mirado, e por quanto tempo
  cura, tira, invocar, empurra, golpe, zona, especial
  quando          "luta" ou "fora"; cena: quem resolve é o Mestre
"""
from __future__ import annotations

import copy
import random
import re

from rpg import memory

TIPOS = ("cargas", "poderes", "consumivel", "pergaminho")


def _td():
    from rpg import tools_dnd
    return tools_dnd


def _n(t) -> str:
    return _td()._norm_txt(str(t or ""))


# ── A variante que está no nome ──────────────────────────────────────────────

def do_nome(nome: str, magico: dict | None) -> dict | None:
    """
    "Cota de Escamas de Dragão Vermelho" resiste a fogo; a "Pedra Ioun de
    Intelecto" soma na Inteligência. O item é um só no compêndio, e a variante
    vem escrita no nome: efeito["por_nome"] = {trecho: {"efeito", "uso"}}.
    """
    ef0 = (magico or {}).get("efeito") or {}
    variantes = ef0.get("por_nome")
    if not variantes and ef0.get("ataque_magico") != "bonus":
        return magico
    m = copy.deepcopy(magico)
    if ef0.get("ataque_magico") == "bonus":     # Varinha do Mago de Guerra +1, +2, +3
        achado = re.search(r"\+\s*([123])", str(nome or ""))
        m["efeito"]["ataque_magico"] = int(achado.group(1)) if achado else 1
    m["efeito"].pop("por_nome", None)
    texto = _n(nome)
    for trecho, troca in (variantes or {}).items():
        if any(re.search(rf"\b{re.escape(_n(p))}", texto) for p in trecho.split("|")):
            m["efeito"].update(copy.deepcopy(troca.get("efeito") or {}))
            if troca.get("uso"):
                m["uso"] = {**(m.get("uso") or {}), **copy.deepcopy(troca["uso"])}
            break
    return m


# ── Limites: cargas, vezes por dia, reserva que não volta ────────────────────

def _chave(entrada: dict) -> str:
    return str(entrada.get("nome") or entrada.get("magia") or "")


def _se_por_5(cfg: dict, linha: str, cd: int) -> dict:
    """O Veneno Drow: quem falha por 5 ou mais também desmaia (a condição com o `junto` a mais)."""
    if not cfg.get("se_por_5"):
        return cfg
    total = re.search(r"= (-?\d+) vs CD", linha or "")
    if not total or int(total.group(1)) > int(cd) - 5:
        return cfg
    return {**cfg, "junto": [*(cfg.get("junto") or []), *cfg["se_por_5"]]}


def _marcar(efeito: dict, item_nome: str, alvos: list) -> dict:
    """Os dados não sabem o nome da arma nem de quem foi mirado: "@arma" e "@alvo" viram os dois aqui."""
    trocas = {"@arma": _n(item_nome), "@alvo": memory.char_key(alvos[0].get("name", "")) if alvos else ""}
    return {k: trocas.get(v, v) if isinstance(v, str) else v for k, v in efeito.items()}


def restam(item: dict, uso: dict, entrada: dict) -> tuple[int, int] | None:
    """
    (quantos usos restam, o máximo) desta entrada do item, ou None quando ela
    não tem limite. `entrada` é um poder ou uma magia do `uso`.
    """
    td, chave = _td(), _chave(entrada)
    if entrada.get("por_dia"):
        total = int(entrada["por_dia"])
        return max(0, total - int((item.get("gastos") or {}).get(chave, 0) or 0)), total
    if entrada.get("a_cada_dias"):
        pronto = (item.get("pronto_em") or {}).get(chave)
        return (0 if pronto is not None and td._agora_em_horas() < int(pronto) else 1), 1
    if entrada.get("estoque"):
        reserva = item.setdefault("estoque", {})
        if chave not in reserva:
            reserva[chave] = max(1, td._rolar_expr(entrada["estoque"])[0])
            item.setdefault("estoque_max", {})[chave] = reserva[chave]
        return int(reserva[chave]), int((item.get("estoque_max") or {}).get(chave, reserva[chave]))
    if uso.get("tipo") == "cargas" and int(entrada.get("cargas", 1 if entrada.get("magia") else 0) or 0) > 0:
        return td._cargas_do_item(item, uso), td._cargas_maximas(item, uso)
    if uso.get("tipo") == "consumivel":
        return max(0, int(item.get("qtd", 1) or 1)), max(1, int(item.get("qtd", 1) or 1))
    return None


def pagar(char: dict, item: dict, uso: dict, entrada: dict, custo: int) -> str:
    """Gasta o uso. Devolve a linha que diz o que restou."""
    td, chave = _td(), _chave(entrada)
    if entrada.get("por_dia"):
        gastos = item.setdefault("gastos", {})
        gastos[chave] = int(gastos.get(chave, 0) or 0) + 1
        falta = restam(item, uso, entrada)[0]
        return f"\n   {item['nome']}: " + (f"mais {falta} hoje." if falta else "de novo só ao amanhecer.")
    if entrada.get("a_cada_dias"):
        dias = int(entrada["a_cada_dias"])
        item.setdefault("pronto_em", {})[chave] = td._agora_em_horas() + 24 * dias
        return f"\n   {item['nome']}: de novo só em {dias} dias."
    if entrada.get("estoque"):
        item["estoque"][chave] = restam(item, uso, entrada)[0] - 1
        return f"\n   {item['nome']}: restam {item['estoque'][chave]}."
    if uso.get("tipo") == "consumivel":
        td._gastar_unidade(char, item)
        return f"\n   {item['nome']}: " + (f"restam {item['qtd']}." if int(item.get("qtd", 0) or 0) > 0 else "era a última.")
    if uso.get("tipo") == "cargas" and custo:
        item["cargas"] = max(0, td._cargas_do_item(item, uso) - custo)
        if item["cargas"] <= 0 and uso.get("acaba"):
            td._gastar_unidade(char, item)
            return f"\n   {item['nome']} acabou."
        if item["cargas"] <= 0 and uso.get("se_desfaz") and random.randint(1, 20) == 1:
            td._gastar_unidade(char, item)
            return f"\n   A última carga de {item['nome']} se foi, e o item se desfaz em pó."
        return f"\n   {item['nome']}: {item['cargas']}/{td._cargas_maximas(item, uso)} {uso.get('unidade', 'cargas')}."
    return ""


def ao_amanhecer(char: dict, item: dict) -> str:
    """Os poderes de uma vez por dia voltam com o sol."""
    if not item.get("gastos"):
        return ""
    voltou = ", ".join(item["gastos"])
    item.pop("gastos")
    return f"{item['nome']} de {char.get('name')} volta a ter {voltou}"


# ── Os poderes do item ───────────────────────────────────────────────────────

def poderes(uso: dict | None) -> list[dict]:
    return list((uso or {}).get("poderes") or [])


def achar(uso: dict | None, nome: str) -> dict | None:
    return next((p for p in poderes(uso) if _n(p.get("nome")) == _n(nome)), None)


def _armas_na_mao(char: dict) -> list[str]:
    td = _td()
    eq = (char.get("sheet") or {}).get("equipamentos") or {}
    return [eq[s] for s in ("arma_principal", "arma_secundaria") if eq.get(s) and td._itens.arma(eq[s])]


def modos_do_poder(char: dict, item: dict, uso: dict, p: dict) -> dict:
    """{id: {texto, ...}} das escolhas do poder agora: cargas a mais, a arma que recebe o veneno."""
    if p.get("modos"):
        return p["modos"]
    if p.get("ate_cargas"):
        ha = min(int(p["ate_cargas"]), restam(item, uso, p)[0])
        base = p.get("dano") or p.get("golpe") or {}
        n, faces, _b = _td()._parse_dice(base.get("dado", "1d1"))
        return {f"n{i}": {"texto": f"{i} carga{'s' if i > 1 else ''}: {n * i}d{faces}"} for i in range(1, ha + 1)}
    if p.get("especial") == "cobrir" and not p.get("propria"):
        armas = _armas_na_mao(char)
        return {f"arma{i}": {"texto": a} for i, a in enumerate(armas)} if len(armas) > 1 else {}
    return {}


def _com_modo(char: dict, item: dict, uso: dict, p: dict, modo: str) -> tuple[dict, int]:
    """(o poder com a escolha aplicada, as cargas que custa)."""
    p = copy.deepcopy(p)
    custo = int(p.get("cargas", 0) or 0)
    modos = modos_do_poder(char, item, uso, p)
    if modos:
        modo = modo if modo in modos else next(iter(modos))
        p.update({k: v for k, v in modos[modo].items() if k != "texto"})
        p["modo"], p["modo_texto"] = modo, modos[modo].get("texto", "")
        custo = int(p.get("cargas", custo) or 0)
    if p.get("ate_cargas"):
        vezes = int((p.get("modo") or "n1")[1:] or 1)
        custo = vezes
        for campo in ("dano", "golpe"):
            if p.get(campo) and p[campo].get("dado"):
                n, faces, b = _td()._parse_dice(p[campo]["dado"])
                p[campo]["dado"] = f"{n * vezes}d{faces}" + (f"+{b}" if b else "")
        p["vezes"] = vezes
    return p, custo


def _resumo(p: dict) -> str:
    td = _td()
    partes = []
    if p.get("dano"):
        t = p["dano"].get("tipo", "")
        partes.append(f"{p['dano']['dado']} {td._TIPO_DANO_ITEM_PT.get(t, t)}".strip())
    if p.get("golpe", {}).get("dado"):
        partes.append(f"no próximo acerto, +{p['golpe']['dado']}")
    if p.get("condicao"):
        partes.append(p["condicao"]["nome"])
    if p.get("cura"):
        partes.append(f"cura {p['cura']}")
    if p.get("save"):
        partes.append(f"{td._ATRIBUTO_SIGLA.get(p['save']['atributo'], '')} CD {p['save']['cd']}")
    return " · ".join(partes) or p.get("texto", "")


def _rotulo(p: dict) -> str:
    if p.get("dano") or p.get("golpe"):
        return "Dano"
    if p.get("cura") or p.get("tira"):
        return "Cura"
    if p.get("invocar"):
        return "Invocação"
    if p.get("condicao") or p.get("zona"):
        return "Controle"
    return "Reforço" if p.get("efeito") else "Utilidade"


def cartoes(ch: dict, item: dict, uso: dict) -> list[dict]:
    """Os poderes do item como cartões de habilidade da tela tática."""
    td = _td()
    saida = []
    com_zonas = td._zonas_ativas()
    for p in poderes(uso):
        if p.get("quando") == "fora" or p.get("cena"):
            continue
        limite = restam(item, uso, p)
        mira = p.get("mira", "nenhum")
        area = mira in ("area", "area_em_si")
        modos = modos_do_poder(ch, item, uso, p)
        save, dano = p.get("save") or {}, p.get("dano") or {}
        saida.append({
            "nome": f"{p['nome']} [{item['nome']}]", "nome_exibido": f"{p['nome']} ({item['nome']})",
            "custo_mana": 0, "em_curso": "", "dado": dano.get("dado", ""), "descricao": p.get("texto", ""),
            "resumo": _resumo(p), "efeito": "", "rotulo": _rotulo(p), "tipo_dano": dano.get("tipo", ""),
            "salvaguarda": f"{td._ATRIBUTO_SIGLA.get(save['atributo'], '')} CD {save['cd']}" if save else "",
            "area": ("a zona inteira" if com_zonas else f"até {int(p.get('max', 4))} criaturas") if area else "",
            "alvos": "todos" if area and p.get("todos") else ("hostis" if area else "um"),
            "alcance": "", "alcance_zonas": int(p.get("passos", 0 if mira == "aliado" else 1)) if com_zonas else None,
            "concentracao": False, "reacao": False, "tipo_acao": p.get("acao", "acao"),
            "trava": _trava(ch, item, uso, p), "resolucao": "motor", "resolucao_texto": "o motor resolve pela regra do item",
            "modos": [{"id": k, "texto": v["texto"], "alvo": ""} for k, v in modos.items()],
            "alvo_modo": {"grupo": "si", "area": "inimigo", "area_em_si": "nenhum" if com_zonas and not p.get("todos") else "inimigo"}.get(mira, mira),
            "exige_ataque": False,
            "target_mode": {"si": "self", "grupo": "self", "nenhum": "self", "area": "area", "area_em_si": "area_self"}.get(mira, "single"),
            "alvos_por_modo": {}, "projeteis": False, "projetil": "",
            "max_alvos": int(p.get("max", 4)) if area and not com_zonas else 1,
            "usos": limite[0] if limite else None, "usos_max": limite[1] if limite else None,
            "de_item": item["nome"],
            # A tela põe o consumível no botão Item, e não entre as habilidades.
            "consumivel": uso.get("tipo") == "consumivel",
        })
    return saida


def _trava(ch: dict, item: dict, uso: dict, p: dict) -> str:
    """Por que o poder não sai agora, em poucas palavras ('' quando sai)."""
    limite = restam(item, uso, p)
    if limite and limite[0] < max(1, int(p.get("cargas", 1) or 1)):
        return "sem cargas" if uso.get("tipo") == "cargas" and not p.get("por_dia") else "já usado"
    if p.get("empunhada") and not _empunha(ch, item["nome"]):
        return "precisa estar na mão"
    if p.get("vestido") and not _veste(ch, item["nome"]):
        return "precisa estar vestido"
    if p.get("especial") == "cobrir" and not p.get("propria") and not _armas_na_mao(ch):
        return "nenhuma arma na mão"
    if p.get("quando") == "luta" and not _td()._em_combate():
        return "só na luta"
    return ""


def _empunha(ch: dict, nome: str) -> bool:
    eq = (ch.get("sheet") or {}).get("equipamentos") or {}
    return any(_n(eq.get(s)) == _n(nome) for s in ("arma_principal", "arma_secundaria"))


def _veste(ch: dict, nome: str) -> bool:
    return any(_n(v) == _n(nome) for v in ((ch.get("sheet") or {}).get("equipamentos") or {}).values() if v)


# ── Quem o poder pega ────────────────────────────────────────────────────────

def _vivo(ch: dict | None) -> bool:
    td = _td()
    return bool(ch and ch.get("sheet") and (ch.get("status") or "").lower() not in ("morto", "fugiu"))


def _de_pe(ch: dict) -> bool:
    td = _td()
    return ((ch.get("status") or "").lower() not in td.OUT_OF_COMBAT_STATUSES
            and int((ch.get("sheet") or {}).get("vida_atual", 0) or 0) > 0)


def alvos_do_poder(char: dict, p: dict, alvo_nome: str) -> tuple[list[dict], str]:
    """(quem é pego, a recusa). A recusa não gasta nada."""
    from rpg import resolucao
    td = _td()
    mira = p.get("mira", "nenhum")
    if mira == "nenhum":
        return [], ""
    if mira == "si":
        return [char], ""
    if mira == "grupo":
        meus = resolucao._combatentes_vivos() if td._em_combate() else [c for c in td._grupo_com_ficha() if _vivo(c)]
        lado = memory.luta_com_o_grupo(char)
        return [char] + [c for c in meus if c is not char and memory.luta_com_o_grupo(c) == lado
                         and resolucao._perto(char, c, int(p.get("passos", 0)))], ""
    chars = memory.campaign.get("characters") or {}
    nomeados = [c for c in (chars.get(memory.char_key(n)) for n in td._fichas.lista_de_nomes(alvo_nome or "")) if _vivo(c)]
    if mira == "aliado":
        alvo = nomeados[0] if nomeados else char
        if alvo is not char and not resolucao._perto(char, alvo, int(p.get("passos", 0))):
            return [], f"Erro: {alvo['name']} está em outra zona."
        return [alvo], ""
    if mira == "inimigo":
        if not nomeados or nomeados[0] is char:
            return [], f"Aviso: escolha em quem usar {p['nome']}."
        if not resolucao._perto(char, nomeados[0], int(p.get("passos", 1))):
            return [], f"Erro: FORA DE ALCANCE: {nomeados[0]['name']} está em **{td._zona_de(nomeados[0]['name'])}**."
        return [nomeados[0]], ""
    # Área: a zona do alvo, ou a de quem usa. Sem zonas, quem a tela escolheu.
    meu_lado = memory.luta_com_o_grupo(char)
    if td._zonas_ativas():
        if mira == "area":
            if not nomeados:
                return [], f"Aviso: escolha onde usar {p['nome']}."
            if not resolucao._perto(char, nomeados[0], int(p.get("passos", 1))):
                return [], f"Erro: FORA DE ALCANCE: {nomeados[0]['name']} está longe demais."
            centro = nomeados[0]
            pegos = [c for c in resolucao._combatentes_vivos() if resolucao._perto(centro, c)]
        else:
            pegos = [c for c in resolucao._combatentes_vivos() if resolucao._perto(char, c, int(p.get("passos", 0)))]
    else:
        pegos = nomeados or ([c for c in resolucao._combatentes_vivos() if memory.luta_com_o_grupo(c) != meu_lado]
                             if mira == "area_em_si" else [])
        pegos = pegos[:int(p.get("max", 4))]
    pegos = [c for c in pegos if (c is not char or p.get("inclui_a_si")) and _de_pe(c)
             and (p.get("todos") or memory.luta_com_o_grupo(c) != meu_lado)]
    if not pegos and p.get("zona") and td._zonas_ativas():
        return [char], ""              # estrepes na porta vazia: valem para quem entrar
    return pegos, "" if pegos else f"Aviso: {p['nome']} não pega ninguém."


# ── Condição, efeito, dano e cura ────────────────────────────────────────────

def por_condicao(alvo: dict, cfg: dict, de: dict, item_nome: str, save: dict | None = None) -> str:
    """Põe a condição que o item causa. Devolve o trecho de texto."""
    td = _td()
    nome = cfg["nome"]
    if td._imune_a_condicao(alvo, nome):
        return f" — imune a {nome}"
    if nome == "Enfeitiçado":
        # O registro de encantos é que segura a mão de quem foi enfeitiçado.
        from rpg import encantos
        return " — " + encantos.encantar(de, alvo, "Rod of Rulership", item_nome, item_nome)
    s = alvo.setdefault("sheet", {})
    c = {"nome": nome, "duracao": int(cfg["turnos"]) if cfg.get("turnos") else None, "por": de.get("name", "")}
    fim = ""
    if cfg.get("horas"):
        horas = td._rolar_expr(cfg["horas"])[0]
        c["ate_hora"] = td._agora_em_horas() + max(1, horas)
        fim = f" por {horas} hora{'s' if horas > 1 else ''}"
    elif cfg.get("ate_proximo"):
        c["ate_fim_turno_de"] = memory.char_key(de.get("name", ""))
        c["desde_token"] = int((memory.campaign.get("combat_state") or {}).get("turn_token", 0) or 0)
        fim = f" até o fim do próximo turno de {de.get('name')}"
    elif cfg.get("escapa_cd"):
        c.update({"da_rede": True, "escapa_cd": int(cfg["escapa_cd"]), "preso_em": item_nome})
        fim = f" (escapa com uma ação, FOR CD {cfg['escapa_cd']})"
    elif not cfg.get("turnos"):
        # `magia`: acaba com a luta, como a condição de uma magia de um minuto.
        c["magia"] = item_nome
    if cfg.get("repete") and save:
        c["salvaguarda_fim"] = {"atributo": save["atributo"], "cd": int(save["cd"])}
        fim += " (repete a salvaguarda no fim do turno)"
    for marca in ("acaba_com_dano", "some_ao_atacar", "fica"):
        if cfg.get(marca):
            c[marca] = True
    s["condicoes"] = [x for x in s.get("condicoes") or []
                      if _n(x.get("nome") if isinstance(x, dict) else x) != _n(nome)] + [c]
    for outra in cfg.get("junto") or []:
        outra = outra if isinstance(outra, dict) else {"nome": outra}
        por_condicao(alvo, {**{k: v for k, v in cfg.items() if k not in ("junto", "se_por_5")}, **outra}, de, item_nome, save)
        fim = f" e {outra['nome'].upper()}" + fim
    td._log_combat_event("condition", de.get("name", ""), alvo.get("name", ""),
                         msg=f"{alvo.get('name')} ficou {nome} ({item_nome})", condicao=nome)
    return f" — **{nome.upper()}**{fim}"


def dar_efeito(alvo: dict, efeito: dict, nome: str, dura: str = "") -> None:
    """dura: "turno" (até o próximo turno), "proximo" (até o fim do próximo), "8h", ou a luta."""
    td = _td()
    e = {"nome": nome, "origem": nome, **efeito}
    eu = memory.char_key(alvo.get("name", ""))
    if dura == "turno":
        e["ate_turno_de"] = eu
    elif dura == "proximo":
        e["ate_fim_turno_de"] = eu
        e["desde_token"] = int((memory.campaign.get("combat_state") or {}).get("turn_token", 0) or 0)
    elif re.fullmatch(r"\d+h", dura or ""):
        e["ate_hora"] = td._agora_em_horas() + int(dura[:-1])
    else:
        e["ate"] = "fim_do_combate"
    td._dar_efeito(alvo.setdefault("sheet", {}), e)
    if efeito.get("atributo"):
        td._recalculate_ca(alvo)


def ferir(alvo: dict, componentes: list, de: dict, critico: bool = False) -> str:
    """Aplica o dano e devolve ': N de dano • HP a→b' (com a queda, se houver)."""
    td = _td()
    res = td._apply_damage(alvo, components=componentes, source_name=de.get("name", ""), arma_magica=True, critico=critico)
    s = alvo["sheet"]
    texto = f": {res['dano']} de dano" + (f" [{'; '.join(res['notas'])}]" if res["notas"] else "") \
            + f" • HP {res['hp_antes']}→{res['hp_depois']}/{int(s.get('vida_max', 0) or 0)}"
    if res["hp_depois"] == 0 and res["hp_antes"] > 0:
        texto += td._mark_at_zero_hp(alvo, de.get("name", ""))
    return texto


def curar(alvo: dict, dado: str) -> str:
    td = _td()
    if td.sem_cura(alvo):
        return f"{alvo['name']} está sob {td.sem_cura(alvo)}: a cura não pega"
    valor, _t = td._rolar_expr(dado)
    s = alvo["sheet"]
    antes = int(s.get("vida_atual", 0) or 0)
    s["vida_atual"] = max(antes, min(td._hp_max_efetivo(s), antes + valor))
    if antes == 0 and s["vida_atual"] > 0 and (alvo.get("status") or "").lower() in ("inconsciente", "estabilizado"):
        alvo["status"] = "vivo"
        s["death_saves_sucessos"] = s["death_saves_falhas"] = 0
    return f"{alvo['name']} recupera {s['vida_atual'] - antes} PV ({dado}={valor}): {antes}→{s['vida_atual']}/{s.get('vida_max')}"


def matar(alvo: dict, de: dict) -> str:
    td = _td()
    s = alvo["sheet"]
    s["vida_atual"] = 0
    if memory.is_party_member(alvo):
        s["_morte_macica"] = True              # morre na hora, sem teste de morte
    return td._mark_at_zero_hp(alvo, de.get("name", ""))


def _vale_contra(alvo: dict, contra=None, exceto=None) -> bool:
    from rpg import tracos
    tipo = tracos.tipo_de_criatura(alvo)
    return (not contra or tipo in contra) and not (exceto and tipo in exceto)


class _como_magia:
    """A Resistência à Magia vale contra o poder do item mágico."""
    def __init__(self, sim: bool):
        self.sim = sim

    def __enter__(self):
        from rpg import tracos
        tracos._magias_em_curso += 1 if self.sim else 0

    def __exit__(self, *exc):
        from rpg import tracos
        tracos._magias_em_curso -= 1 if self.sim else 0
        return False


def _em(char: dict, alvo: dict, p: dict, item: dict, bruto: int) -> str:
    """O poder em UM alvo. `bruto` é o dano já rolado (um dado só para a área inteira)."""
    from rpg import passivas, resolucao
    td = _td()
    nome = alvo["name"]
    if not _vale_contra(alvo, p.get("contra"), p.get("exceto")):
        return f"\n   {nome}: sem efeito nesta criatura."
    texto, critico = f"\n   {nome}", False
    if p.get("ataque") is not None:
        s = char["sheet"]
        bonus = (td._modifier(int(s.get("destreza", 10) or 10)) + int(s.get("proficiencia", 2) or 2)
                 if p["ataque"] == "des" else int(p["ataque"]))
        with td._conjurando_pelo_item(s, None, bonus):
            acertou, critico, linha = td._rolar_ataque_magico(char, alvo, {"nome": p["nome"]})
        texto += linha.replace("Ataque mágico", "ataque")
        if not acertou:
            return texto
        if critico and p.get("dano"):
            bruto += td._rolar_expr(p["dano"]["dado"])[0]
    passou, save = False, p.get("save")
    if save:
        passou, linha = td._rolar_salvaguarda(alvo, save["atributo"], int(save["cd"]),
                                              contra=(p.get("condicao") or {}).get("nome", ""))
        texto += f": {linha} — {'passou' if passou else 'falhou'}"
    if p.get("dano"):
        metade = bool(p["dano"].get("metade"))
        dano = bruto if not passou else (bruto // 2 if metade else 0)
        if save:
            dano, nota = passivas.evasao(alvo, save["atributo"], passou, metade, dano)
            texto += f" [{nota}]" if nota else ""
        texto += ferir(alvo, [(dano, p["dano"].get("tipo", ""))], char, critico) if dano > 0 else ", sem dano"
    if passou:
        return texto
    de_pe = int(alvo["sheet"].get("vida_atual", 0) or 0) > 0
    if p.get("mata") and de_pe:
        return texto + " — destruído" + matar(alvo, char)
    if p.get("condicao") and de_pe:
        cond = _se_por_5(p["condicao"], texto, save["cd"]) if save else p["condicao"]
        texto += por_condicao(alvo, cond, char, item["nome"], save)
    if p.get("empurra") and de_pe:
        para = resolucao._empurrar_para_longe(alvo, char)
        texto += f" — empurrado para {para}" if para else " — empurrado"
    if p.get("efeito"):
        dar_efeito(alvo, _marcar(p["efeito"], item["nome"], [alvo]), p.get("nome_do_efeito") or item["nome"], p.get("dura", ""))
    if p.get("cura"):
        texto += ": " + curar(alvo, p["cura"])
    if p.get("tira"):
        tirou = resolucao._tirar_condicoes(alvo, p["tira"])
        texto += f" — livre de {', '.join(tirou)}" if tirou else ""
    if p.get("pv_temp"):
        valor = td._rolar_expr(p["pv_temp"])[0]
        alvo["sheet"]["vida_temp"] = max(int(alvo["sheet"].get("vida_temp", 0) or 0), valor)
        texto += f" — {valor} PV temporários"
    return texto


def usar(char: dict, item: dict, uso: dict, poder: dict, alvo_nome: str = "", modo: str = "") -> str:
    """
    Usa um poder do item. O texto começa com "Erro:" ou "Aviso:" na recusa, e
    a recusa não gasta carga, unidade nem vez do dia.
    """
    td = _td()
    na_luta = td._em_combate()
    p, custo = _com_modo(char, item, uso, poder, modo)
    limite = restam(item, uso, poder)
    if p.get("tudo"):
        custo = limite[0]                  # a Bolsa de Feijões se despeja inteira
    if limite and limite[0] < max(1, custo):
        return f"Aviso: {item['nome']}: {p['nome']} não tem mais uso agora. Nada foi gasto."
    if p.get("quando") == "luta" and not na_luta:
        return f"Aviso: {p['nome']} ({item['nome']}) só faz diferença na luta. Nada foi gasto."
    if p.get("quando") == "fora" and na_luta:
        return f"Aviso: {p['nome']} ({item['nome']}) não dá para fazer no meio da luta. Nada foi gasto."
    trava = _trava(char, item, uso, poder)
    if trava:
        return f"Aviso: {item['nome']}: {trava}. Nada foi gasto."
    alvos, recusa = alvos_do_poder(char, p, alvo_nome)
    if recusa:
        return recusa + ("" if recusa.endswith("gasto.") else " Nada foi gasto.")
    # Fora da luta é a cena que diz se a pessoa se entregou, e quem chama é o Mestre.
    if p.get("so_indefeso") and na_luta and not _entregue(alvos[0]):
        return f"Aviso: {alvos[0]['name']} ainda se defende: {item['nome']} só em quem está preso, rendido ou incapaz. Nada foi gasto."

    magico = td._magico_por_nome(item["nome"]) is not None and not p.get("sem_magia")
    texto = f"{char['name']} usa {item['nome']}" + (f" ({p['nome']})" if _n(p["nome"]) != _n(item["nome"]) else "") + ":"
    if p.get("texto") and not (p.get("dano") or p.get("save")):
        texto += f" {p['texto']}"
    with _como_magia(magico):
        if p.get("especial"):
            feito = _ESPECIAIS[p["especial"]](char, item, uso, p, alvos)
            if feito.lstrip().startswith(("Erro:", "Aviso:")):
                return feito
            texto += feito
        elif p.get("golpe"):
            texto += _armar(char, item, uso, poder, p, custo)
        elif p.get("zona"):
            texto += _por_no_chao(char, item, p, alvos)
        elif alvos:
            bruto = td._rolar_expr(p["dano"]["dado"])[0] if p.get("dano") else 0
            for alvo in alvos:
                texto += _em(char, alvo, p, item, bruto)
        if p.get("invocar"):
            texto += _invocar(char, item, p["invocar"])
        if p.get("em_si"):
            dar_efeito(char, _marcar(p["em_si"], item["nome"], alvos), item["nome"], p.get("dura", ""))
        if p.get("movimento_agora") and na_luta:
            eco = (memory.campaign.get("combat_state") or {}).setdefault("turn_economy", {})
            eco["movimento_extra"] = int(eco.get("movimento_extra", 0) or 0) + 1
        if p.get("solto"):
            # O Escudo Animado sai do braço e flutua; volta ao braço no fim da luta.
            eq = char["sheet"].get("equipamentos") or {}
            if _n(eq.get("escudo")) == _n(item["nome"]):
                eq["escudo"] = None
                next(e for e in char["sheet"]["efeitos"] if e.get("nome") == item["nome"])["volta_ao_braco"] = item["nome"]
    if p.get("explode") and random.randint(1, 100) <= int(p["explode"]["chance"]):
        texto += f"\n   {item['nome']} explode nas mãos de {char['name']}" \
                 + ferir(char, [(td._rolar_expr(p["explode"]["dado"])[0], p["explode"]["tipo"])], char)
        td._gastar_unidade(char, item)
    elif not p.get("golpe"):
        # O golpe armado paga quando acerta.
        texto += pagar(char, item, uso, poder, custo)
    if na_luta:
        td._log_combat_event("item_buff", char["name"], alvos[0]["name"] if alvos else char["name"],
                             msg=texto.replace("\n   ", " • "), item=item["nome"])
    td._recalculate_ca(char) if memory.is_party_member(char) else None
    memory.save_campaign()
    return texto


def _entregue(alvo: dict) -> bool:
    td = _td()
    conds = {_n(c.get("nome") if isinstance(c, dict) else c) for c in (alvo.get("sheet") or {}).get("condicoes") or []}
    return bool(conds & {"contido", "agarrado", "paralisado", "atordoado", "inconsciente", "incapacitado", "dormindo"}
                or td.poupado(alvo) or (alvo.get("status") or "").lower() in ("inconsciente", "estabilizado", "dormindo", "rendido"))


def _invocar(char: dict, item: dict, cfg: dict) -> str:
    from rpg import criaturas
    td = _td()
    quantos = max(1, min(int(cfg.get("max", 6)), td._rolar_expr(cfg.get("quantos", 1))[0]))
    chave = random.choice(cfg["sorteio"]) if cfg.get("sorteio") else cfg["chave"]
    eu = memory.char_key(char["name"])
    if cfg.get("um_so"):
        criaturas.dispensar_de(eu, item["nome"], "substituído")
    nomes = criaturas.invocar(char, chave, quantos, item["nome"], concentracao=bool(cfg.get("concentracao")),
                              persistente=True, ate_hora=td._agora_em_horas() + int(cfg.get("horas", 1)))
    if cfg.get("concentracao"):
        td._start_concentration(char, item["nome"])
    return f"\n   {', '.join(nomes)}: ao lado de {char['name']} por {int(cfg.get('horas', 1))}h."


# ── O golpe que o item prepara (veneno na lâmina, carga do cajado) ───────────

def _armar(char: dict, item: dict, uso: dict, poder: dict, p: dict, custo: int) -> str:
    """O próximo acerto com o item leva o golpe; a carga só sai quando acerta."""
    dar_efeito(char, {"so_com_arma": _n(item["nome"]),
                      "golpe_item": {**p["golpe"], "nome": p["nome"], "save": p.get("save"), "condicao": p.get("condicao"),
                                     "paga": {"item": item["nome"], "poder": poder["nome"], "custo": custo}}},
               f"{item['nome']}: {p['nome']}")
    return " o próximo acerto com ela leva isto; a carga só é gasta se acertar."


def _cobrir(char: dict, item: dict, uso: dict, p: dict, alvos: list) -> str:
    """Veneno na lâmina: sai no próximo acerto, ou fica um minuto (Veneno Básico)."""
    armas = [item["nome"]] if p.get("propria") else _armas_na_mao(char)
    arma = armas[int((p.get("modo") or "arma0")[4:] or 0) if len(armas) > 1 else 0]
    dar_efeito(char, {"so_com_arma": _n(arma),
                      "golpe_item": {"nome": item["nome"], "fica": bool(p.get("fica")), "save": p.get("save"),
                                     "condicao": p.get("condicao"), **(p.get("veneno") or {})}},
               f"{arma} com {p.get('rotulo', item['nome'])}", "" if p.get("fica") and _td()._em_combate() else "1h" if p.get("fica") else "24h")
    return f" {arma} está coberta."


def _do_mesmo(arma: str, marca: str) -> bool:
    return not marca or _n(arma) == _n(marca)


def arma_viva(char: dict, arma: str) -> dict:
    """O `efeito` da arma mágica, ou {} (comum, ou sem a sintonia que ela pede)."""
    td = _td()
    m = td._magico_por_nome(arma or "")
    if not m or (m.get("sintonizacao") and not td._esta_sintonizado((char or {}).get("sheet") or {}, arma)):
        return {}
    return m.get("efeito") or {}


def bonus_contra(char: dict, alvo: dict, arma: str) -> int:
    """A Maça da Punição é +3 contra constructos."""
    b = arma_viva(char, arma).get("bonus_contra") or {}
    return int(b.get("mais", 0) or 0) if b and _vale_contra(alvo, b.get("tipos")) else 0


def municao_magica(nome: str) -> dict:
    """O efeito da munição mágica sem +N (Flecha Assassina), ou {}."""
    m = _td()._magico_por_nome(nome or "")
    ef = (m or {}).get("efeito") or {}
    return ef if ef.get("municao") else {}


_TIPO_NO_NOME = {"drag": "dragao", "gigant": "gigante", "morto": "morto-vivo", "corruptor": "corruptor", "demoni": "corruptor",
                 "diabo": "corruptor", "elementa": "elemental", "fada": "fada", "feeri": "fada", "aberra": "aberracao",
                 "celestia": "celestial", "constructo": "constructo", "fera": "fera", "limo": "limo", "planta": "planta",
                 "monstruosidade": "monstruosidade", "humano": "humanoide", "elfo": "humanoide", "orc": "humanoide",
                 "goblin": "humanoide"}


def no_golpe(char: dict, alvo: dict, arma: str, municao: str, d20: int, critico: bool, longe: bool) -> tuple[list, list, list]:
    """
    O que o item soma a um golpe que ACERTOU: (componentes de dano, linhas,
    condições a pôr depois do dano).
    """
    td = _td()
    comps, linhas, conds = [], [], []
    ef = arma_viva(char, arma)
    dobra = 2 if critico else 1

    def _rolar(dado: str, vezes: int) -> int:
        n, faces, b = td._parse_dice(dado)
        return sum(random.randint(1, faces) for _ in range(n * vezes)) + b

    if d20 == 20:
        for cfg in ef.get("no_20") or []:
            if not _vale_contra(alvo, cfg.get("contra"), cfg.get("exceto")):
                continue
            v = _rolar(cfg["dado"], 1)
            comps.append((v, cfg.get("tipo", "")))
            linhas.append(f"{arma}, 20 natural: +{cfg['dado']} = {v}")
            if cfg.get("pv_temp"):
                char["sheet"]["vida_temp"] = max(int(char["sheet"].get("vida_temp", 0) or 0), v)
                linhas.append(f"{char['name']} ganha {v} PV temporários")
            break
        if ef.get("decapita"):
            if _perde_a_cabeca(alvo):
                v = int(alvo["sheet"].get("vida_atual", 0) or 0) + int(alvo["sheet"].get("vida_temp", 0) or 0)
                comps.append((v, ""))
                linhas.append(f"20 natural: {arma} corta a cabeça de {alvo['name']}")
            else:
                v = _rolar("6d8", 1)
                comps.append((v, "slashing"))
                linhas.append(f"20 natural: {arma} faz +6d8 = {v} (esta criatura não perde a cabeça)")
        if ef.get("mata_no_20") and _vale_contra(alvo, ef["mata_no_20"]["contra"]) and _tem_os_itens(char, ef):
            passou, l = td._rolar_salvaguarda(alvo, "constituicao", int(ef["mata_no_20"]["cd"]))
            linhas.append(f"20 natural: {alvo['name']}: {l}" + (" — resiste" if passou else " — morre com o golpe"))
            if not passou:
                comps.append((int(alvo["sheet"].get("vida_atual", 0) or 0), ""))
    if longe and ef.get("arremessado"):
        cfg = ef["arremessado"]
        dado = cfg["contra"][1] if cfg.get("contra") and _vale_contra(alvo, cfg["contra"][0]) else cfg["dado"]
        v = _rolar(dado, dobra)
        comps.append((v, ""))
        linhas.append(f"{arma} arremessada: +{dado} = {v}")

    # O que estava preparado (veneno, carga) e a flecha que carrega algo.
    prontos = [(e, e["golpe_item"]) for e in td._efeitos(char.get("sheet") or {})
               if e.get("golpe_item") and _do_mesmo(arma, e.get("so_com_arma", ""))]
    ef_mun = municao_magica(municao) if municao else {}
    if ef_mun.get("golpe"):
        no_nome = next((t for p, t in _TIPO_NO_NOME.items() if p in _n(municao).split(" ", 2)[-1]), "")
        if not no_nome or _vale_contra(alvo, [no_nome]):
            prontos.append((None, {"nome": municao, **ef_mun["golpe"]}))
        else:
            linhas.append(f"{municao}: não foi feita para esta criatura, vale como flecha comum")
    for e, g in prontos:
        if not _vale_contra(alvo, g.get("contra"), g.get("exceto")):
            continue
        if g.get("paga"):
            nota = _pagar_golpe(char, g["paga"])
            if nota is None:
                char["sheet"]["efeitos"] = [x for x in char["sheet"].get("efeitos") or [] if x is not e]
                continue
        passou, save = False, g.get("save")
        linha = g["nome"]
        if save:
            passou, l = td._rolar_salvaguarda(alvo, save["atributo"], int(save["cd"]), contra=(g.get("condicao") or {}).get("nome", ""))
            linha += f": {l} — {'passou' if passou else 'falhou'}"
        if g.get("dado"):
            # O dano que vem de uma salvaguarda não dobra no crítico; o que vem do golpe, sim.
            v = _rolar(g["dado"], 1 if save else dobra)
            if g.get("so_no_save") and passou:
                v = v // 2 if g.get("metade") else 0
            if v:
                comps.append((v, g.get("tipo", "")))
                linha += f" • {g['dado']} = {v} de {td._TIPO_DANO_ITEM_PT.get(g.get('tipo', ''), 'dano')}"
                if g.get("cura_metade"):
                    linha += " • " + curar(char, str(v // 2))
        linhas.append(linha)
        if not passou:
            if g.get("condicao"):
                conds.append((_se_por_5(g["condicao"], linha, save["cd"]) if save else g["condicao"], g["nome"], save))
            if g.get("efeito_no_alvo"):
                conds.append(({"_efeito": g["efeito_no_alvo"]}, g["nome"], None))
            if g.get("em_volta"):
                conds.append(({"_em_volta": g["em_volta"]}, g["nome"], save))
        if e is not None and not g.get("fica"):
            char["sheet"]["efeitos"] = [x for x in char["sheet"].get("efeitos") or [] if x is not e]
    return comps, linhas, conds


def _pagar_golpe(char: dict, cfg: dict) -> str | None:
    """Gasta a carga do golpe armado; None quando ela não existe mais."""
    td = _td()
    item = td._item_do_inventario(char, cfg["item"])
    uso = td._uso_do_item(item["nome"]) if item else None
    poder = achar(uso, cfg["poder"])
    if not poder:
        return None
    limite = restam(item, uso, poder)
    if limite and limite[0] < max(1, int(cfg.get("custo", 0) or 0)):
        return None
    return pagar(char, item, uso, poder, int(cfg.get("custo", 0) or 0))


def _perde_a_cabeca(alvo: dict) -> bool:
    from rpg import tracos
    td = _td()
    s = alvo.get("sheet") or {}
    if memory.is_party_member(alvo) or isinstance(s.get("lendarias"), dict) or s.get("resistencia_lendaria"):
        return False
    if td._damage_multiplier(s, "slashing", True)[0] == 0 or re.search(r"\b(huge|gargantuan|enorme|colossal)\b", _n(alvo.get("description"))):
        return False
    return tracos.tipo_de_criatura(alvo) not in ("limo", "planta", "elemental")


def _tem_os_itens(char: dict, ef: dict) -> bool:
    """O Martelo dos Raios só mostra tudo com o cinto de gigante e as manoplas."""
    td = _td()
    ativos = {m["chave"] for _n_i, m in td._itens_ativos(char.get("sheet") or {})}
    return all(any(re.fullmatch(padrao, a) for a in ativos) for padrao in ef.get("exige_itens") or [])


def depois_do_golpe(char: dict, alvo: dict, arma: str, d20: int, critico: bool, hp_antes: int, conds: list) -> list[str]:
    """Depois do dano, com o alvo ainda de pé: condições, feridas e mortes que a arma causa."""
    from rpg import resolucao
    td = _td()
    linhas = []
    de_pe = lambda: int(alvo["sheet"].get("vida_atual", 0) or 0) > 0  # noqa: E731
    ef = arma_viva(char, arma)
    for cfg, nome, save in conds:
        if not de_pe():
            return linhas
        if cfg.get("_efeito"):
            dar_efeito(alvo, cfg["_efeito"]["efeito"], nome, cfg["_efeito"].get("dura", ""))
            linhas.append(f"{alvo['name']}: {cfg['_efeito']['texto']}")
        elif cfg.get("_em_volta"):
            v = cfg["_em_volta"]
            for c in resolucao._combatentes_vivos():
                if c is char or not resolucao._perto(alvo, c) or (not td._zonas_ativas() and c is not alvo):
                    continue
                ok, l = td._rolar_salvaguarda(c, v["save"]["atributo"], int(v["save"]["cd"]), contra=v["condicao"]["nome"])
                linhas.append(f"{c['name']}: {l}" + (" — resiste" if ok else por_condicao(c, v["condicao"], char, nome, v["save"])))
        else:
            linhas.append(f"{alvo['name']}{por_condicao(alvo, cfg, char, nome, save)}")
    if not ef or not de_pe():
        return linhas
    if ef.get("derruba_contra") and _vale_contra(alvo, ef["derruba_contra"]["tipos"]):
        cfg = ef["derruba_contra"]
        ok, l = td._rolar_salvaguarda(alvo, cfg["atributo"], int(cfg["cd"]), contra="Caído")
        linhas.append(f"{alvo['name']}: {l}" + (" — fica de pé" if ok else por_condicao(alvo, {"nome": "Caído"}, char, arma)))
    if ef.get("destroi_ate"):
        cfg = ef["destroi_ate"]
        if _vale_contra(alvo, cfg["tipos"]) and int(alvo["sheet"]["vida_atual"]) <= int(cfg["pv"]) and (not cfg.get("so_no_20") or d20 == 20):
            ok, l = (False, "") if not cfg.get("save") else td._rolar_salvaguarda(alvo, cfg["save"]["atributo"], int(cfg["save"]["cd"]))
            if not ok:
                linhas.append(f"{alvo['name']}{': ' + l if l else ''} — destruído por {arma}{matar(alvo, char)}")
                return linhas
            linhas.append(f"{alvo['name']}: {l} — resiste{por_condicao(alvo, cfg['senao'], char, arma) if cfg.get('senao') else ''}")
    if ef.get("rouba_vidas") and critico and hp_antes < 100 and _vale_contra(alvo, None, ("constructo", "morto-vivo")):
        item = td._item_do_inventario(char, arma)
        if item is not None:
            item.setdefault("vidas", random.randint(1, 8) + 1)
            if item["vidas"] > 0:
                ok, l = td._rolar_salvaguarda(alvo, "constituicao", 15)
                if ok:
                    linhas.append(f"{alvo['name']}: {l} — segura a própria vida")
                else:
                    item["vidas"] -= 1
                    linhas.append(f"{alvo['name']}: {l} — {arma} leva a vida dele{matar(alvo, char)} (restam {item['vidas']})")
                    return linhas
    if ef.get("ferida"):
        token = int((memory.campaign.get("combat_state") or {}).get("turn_token", 0) or 0)
        if char["sheet"].get("_ferida_token") != token or not td._em_combate():
            char["sheet"]["_ferida_token"] = token
            atual = next((e for e in alvo["sheet"].get("efeitos") or [] if e.get("feridas")), None)
            if atual:
                atual["feridas"] = int(atual["feridas"]) + 1
            else:
                dar_efeito(alvo, {"feridas": 1, "ferida_por": char["name"]}, "Ferida aberta")
            linhas.append(f"{alvo['name']} sangra: 1d4 necrótico por ferida no começo do turno (CON CD 15 fecha)")
    return linhas


# ── Defesa ───────────────────────────────────────────────────────────────────

def ca_contra(alvo: dict, a_distancia: bool) -> tuple[int, str]:
    """O Escudo Apanha-Flechas: +2 na CA contra ataques à distância."""
    if not a_distancia:
        return 0, ""
    for e in _td()._efeitos_de(alvo):
        if e.get("ca_distancia"):
            return int(e["ca_distancia"]), f"{e['nome']}: +{e['ca_distancia']} de CA contra ataques à distância"
    return 0, ""


def amortecer(alvo: dict, comps: list, a_distancia: bool, com_arma: bool) -> tuple[list, list[str]]:
    """A resistência a armas à distância do Escudo da Atração de Projéteis."""
    if not (a_distancia and com_arma):
        return comps, []
    for e in _td()._efeitos_de(alvo):
        if e.get("resiste_distancia"):
            return [(int(v or 0) // 2, t) for v, t in comps], [f"{e['nome']}: metade do dano de armas à distância"]
    return comps, []


def fator_de_dano(alvo: dict, tipo: str, arma_magica: bool) -> tuple[float, str]:
    """A Armadura da Invulnerabilidade contra o dano que não é mágico."""
    if arma_magica or not tipo:
        return 1.0, ""
    for e in _td()._efeitos_de(alvo):
        if e.get("imune_nao_magico"):
            return 0.0, f"{e['nome']}: imune a dano não mágico"
    for e in _td()._efeitos_de(alvo):
        if e.get("resiste_nao_magico"):
            return 0.5, f"{e['nome']}: metade do dano não mágico"
    return 1.0, ""


def aura_contra_magia(alvo: dict) -> str:
    """Quem está perto da Vingadora Sagrada resiste melhor à magia."""
    from rpg import resolucao
    td = _td()
    lado = memory.luta_com_o_grupo(alvo)
    perto = resolucao._combatentes_vivos() if td._em_combate() else [alvo]
    for c in perto:
        if (c is alvo or (memory.luta_com_o_grupo(c) == lado and resolucao._perto(alvo, c))):
            for e in td._efeitos_dos_itens(c.get("sheet") or {}):
                if e.get("aura_contra_magia"):
                    return f"{e['nome']} de {c.get('name')}"
    return ""


def depois_de_falhar(alvo: dict, atributo: str, linha: str, rolar) -> tuple[bool, str] | None:
    """
    O Anel de Evasão troca a falha de DES por sucesso (uma carga, e a reação);
    a Lâmina da Sorte rola de novo, uma vez por dia. None: nada a fazer.
    """
    td = _td()
    for nome, magico in td._itens_ativos((alvo or {}).get("sheet") or {}):
        ef = magico.get("efeito") or {}
        item = td._item_do_inventario(alvo, nome)
        if item is None:
            continue
        if ef.get("evasao_por_carga") and atributo == "destreza" and td._reaction_available(alvo):
            uso = magico.get("uso") or {}
            if td._cargas_do_item(item, uso) > 0:
                item["cargas"] -= 1
                if td._em_combate():
                    td._consume_reaction(alvo)
                return True, f"{linha}; {nome}: a falha vira SUCESSO (restam {item['cargas']} cargas)"
        if ef.get("rerrola_falha"):
            entrada = {"nome": "sorte", "por_dia": 1}
            if restam(item, {}, entrada)[0] > 0:
                pagar(alvo, item, {}, entrada, 0)
                passou, linha2 = rolar()
                return passou, f"{linha}; {nome}, de novo (uma vez por dia): {linha2}"
    return None


def apanhar(alvo: dict) -> dict | None:
    """As Luvas de Apanhar Projéteis dão a reação, com a mão livre."""
    for e in _td()._efeitos_dos_itens((alvo or {}).get("sheet") or {}):
        if e.get("apanha_projeteis"):
            return {"nome": e["nome"]}
    return None


def punhos(char: dict, arma: str) -> dict | None:
    """As garras da Armadura Demoníaca: o golpe desarmado vira 1d8+1 cortante e mágico."""
    if not any(p in _n(arma) for p in ("desarmad", "unarmed", "soco", "chute")):
        return None
    return next((e["punhos"] for e in _td()._efeitos_dos_itens((char or {}).get("sheet") or {}) if e.get("punhos")), None)


def voltar_ao_braco(ch: dict) -> None:
    """Acabou a luta: o Escudo Animado volta para o braço, se ele estiver livre."""
    s = ch.get("sheet") or {}
    for e in s.get("efeitos") or []:
        if isinstance(e, dict) and e.get("volta_ao_braco"):
            eq = s.get("equipamentos") or {}
            if not eq.get("escudo") and _td()._item_do_inventario(ch, e["volta_ao_braco"]):
                eq["escudo"] = e["volta_ao_braco"]


# ── O tempo: começo do turno e o relógio ─────────────────────────────────────

def no_inicio_do_turno(ch: dict) -> list[str]:
    td = _td()
    s = ch.get("sheet") or {}
    s.pop("_manto_apagado", None)
    linhas = []
    vida = int(s.get("vida_atual", 0) or 0)
    if vida <= 0:
        if (ch.get("status") or "").lower() == "inconsciente" and any(e.get("estabiliza") for e in td._efeitos_dos_itens(s)):
            ch["status"] = "estabilizado"
            s["death_saves_sucessos"] = s["death_saves_falhas"] = 0
            linhas.append(f"{ch['name']} está estável: o periapto fechou as feridas")
        return linhas
    for e in list(s.get("efeitos") or []):
        if not isinstance(e, dict) or int(s.get("vida_atual", 0) or 0) <= 0:
            continue
        if e.get("feridas"):
            v = sum(random.randint(1, 4) for _ in range(int(e["feridas"])))
            texto = f"{ch['name']} sangra ({e['feridas']} ferida{'s' if e['feridas'] > 1 else ''})" \
                    + ferir(ch, [(v, "necrotic")], {"name": e.get("ferida_por", "")})
            if int(s.get("vida_atual", 0) or 0) > 0:
                ok, l = td._rolar_salvaguarda(ch, "constituicao", 15)
                texto += f" • {l}" + (" — as feridas fecham" if ok else "")
                if ok:
                    s["efeitos"] = [x for x in s["efeitos"] if x is not e]
            linhas.append(texto)
        elif e.get("veneno_por_turno"):
            cfg = e["veneno_por_turno"]
            ok, l = td._rolar_salvaguarda(ch, "constituicao", int(cfg["cd"]), contra="Envenenado")
            if ok:
                e["sucessos"] = int(e.get("sucessos", 0) or 0) + 1
                fim = e["sucessos"] >= int(cfg.get("sucessos", 3))
                linhas.append(f"{ch['name']} resiste a {e['nome']} ({l})" + (": o veneno passou" if fim else f": {e['sucessos']} de 3"))
                if fim:
                    s["efeitos"] = [x for x in s["efeitos"] if x is not e]
            else:
                linhas.append(f"{e['nome']} em {ch['name']} ({l})"
                              + ferir(ch, [(td._rolar_expr(cfg["dado"])[0], "poison")], {"name": e.get("de", "")}))
    for l in linhas:
        td._log_combat_event("area_dano", "", ch.get("name", ""), msg=l, hp=s.get("vida_atual"))
    return linhas


def no_relogio(minutos: int) -> list[str]:
    """O Anel de Regeneração devolve 1d6 PV a cada 10 minutos."""
    td = _td()
    linhas = []
    vezes = int(minutos) // 10
    if vezes <= 0:
        return linhas
    for ch in list((memory.campaign.get("characters") or {}).values()):
        s = (ch or {}).get("sheet") if isinstance(ch, dict) else None
        if not s or int(s.get("vida_atual", 0) or 0) <= 0:
            continue
        for e in td._efeitos_dos_itens(s):
            if not e.get("regenera"):
                continue
            antes, teto = int(s["vida_atual"]), td._hp_max_efetivo(s)
            if antes < teto:
                # Depois de 60 rolagens a conta já passou de qualquer vida máxima.
                ganho = (int(e["regenera"]["por_hora"]) * int(minutos) // 60 if isinstance(e["regenera"], dict)
                         else sum(random.randint(1, 6) for _ in range(min(vezes, 60))))
                if ganho <= 0:
                    continue
                s["vida_atual"] = min(teto, antes + ganho)
                linhas.append(f"{ch.get('name')} recupera {s['vida_atual'] - antes} PV ({e['nome']})")
    return linhas


# ── Poderes que não cabem na descrição por dados ─────────────────────────────

def _atacar(char, item, uso, p, alvos) -> str:
    """Espada Dançante e Cimitarra da Velocidade: um ataque com ela na ação bônus."""
    td = _td()
    alvo, eu = alvos[0], memory.char_key(char["name"])
    cs = memory.campaign.get("combat_state") or {}
    posicoes = cs.get("posicoes") or {}
    onde, la = posicoes.get(eu), td._zona_de(alvo["name"])
    voa = p.get("voa") and td._zonas_ativas() and la and la != onde
    if voa:
        # A espada voa até o alvo: o golpe sai de lá, e quem a lançou não se mexe.
        posicoes[eu] = la
    try:
        msg = td.attack_roll(char["name"], alvo["name"], item["nome"], 6, end_turn=False, _skip_turn_check=True)
    finally:
        if voa:
            posicoes[eu] = onde
    return msg if msg.startswith(("Erro:", "Aviso:")) else "\n" + msg


def _azagaia(char, item, uso, p, alvos) -> str:
    """Azagaia do Relâmpago: o raio fere quem está na linha, e a azagaia acerta com +4d6."""
    from rpg import resolucao
    td = _td()
    alvo = alvos[0]
    texto = ""
    v = td._rolar_expr("4d6")[0]
    for c in resolucao._combatentes_vivos():
        if (td._zonas_ativas() and c is not char and c is not alvo and resolucao._perto(alvo, c)
                and memory.luta_com_o_grupo(c) != memory.luta_com_o_grupo(char)):
            ok, l = td._rolar_salvaguarda(c, "destreza", 13)
            texto += f"\n   {c['name']}: {l}" + ferir(c, [(v // 2 if ok else v, "lightning")], char)
    dar_efeito(char, {"so_com_arma": _n(item["nome"]), "golpe_item": {"nome": "Relâmpago", "dado": "4d6", "tipo": "lightning"}},
               "Relâmpago na azagaia", "turno")
    msg = td.attack_roll(char["name"], alvo["name"], item["nome"], 6, end_turn=False, _skip_turn_check=True)
    char["sheet"]["efeitos"] = [e for e in char["sheet"].get("efeitos") or [] if e.get("nome") != "Relâmpago na azagaia"]
    return msg if msg.startswith(("Erro:", "Aviso:")) else texto + "\n" + msg


def _estudar(char, item, uso, p, alvos) -> str:
    """Manuais e tomos: +2 no atributo e no teto dele, depois de 48 horas de leitura em seis dias."""
    td = _td()
    s, attr = char["sheet"], p["atributo"]
    registro = (s.get("_atributos_dos_itens") or {}).get(attr)
    base = int(registro["base"]) if registro else int(s.get(attr, 10) or 10)
    s.setdefault("teto_atributos", {})[attr] = int((s.get("teto_atributos") or {}).get(attr, 20)) + 2
    novo = min(base + 2, s["teto_atributos"][attr])
    antes = td._modifier(int(s.get(attr, 10) or 10))
    if registro:
        registro["base"] = novo
        s[attr] = max(int(s.get(attr, 10) or 10), novo)
        registro["aplicado"] = s[attr]
    else:
        s[attr] = novo
    if attr == "constituicao":
        ganho = (td._modifier(int(s[attr])) - antes) * int(s.get("nivel", 1) or 1)
        s["vida_max"] = int(s.get("vida_max", 1) or 1) + ganho
        s["vida_atual"] = int(s.get("vida_atual", 1) or 1) + ganho
    td.avancar_minutos(6 * 24 * 60, f"{char['name']} estuda {item['nome']}")
    return f"\n   {td._ATRIBUTO_SIGLA[attr]}: {base} → {novo}, e o máximo dela passa a {s['teto_atributos'][attr]}. Passaram-se seis dias."


def _perola(char, item, uso, p, alvos) -> str:
    """Pérola do Poder: devolve um espaço de até o 3º círculo, em mana."""
    td = _td()
    s = char["sheet"]
    atual, teto = int(s.get("mana_atual", 0) or 0), int(s.get("mana_max", 0) or 0)
    if teto <= 0:
        return f"Aviso: {char['name']} não usa mana. Nada foi gasto."
    if atual >= teto:
        return f"Aviso: {char['name']} já está com a mana cheia. Nada foi gasto."
    circulo = max(1, min(3, td._nivel_maximo_de_magia(s)))
    ganho = td.SPELL_MANA_COST[circulo]
    s["mana_atual"] = min(teto, atual + ganho)
    return f"\n   {char['name']} recupera {s['mana_atual'] - atual} de mana ({circulo}º círculo): {atual}→{s['mana_atual']}/{teto}"


def _transformar(char, item, uso, p, alvos) -> str:
    from rpg import criaturas
    if criaturas.em_forma_selvagem(char):
        return f"Aviso: {char['name']} já está transformado. Nada foi gasto."
    return "\n   " + criaturas.transformar(char, p["forma"], origem=item["nome"])


_ESPECIAIS = {"atacar": _atacar, "azagaia": _azagaia, "cobrir": _cobrir, "estudar": _estudar, "perola": _perola,
              "transformar": _transformar}


# ── O que fica no chão ───────────────────────────────────────────────────────

def _por_no_chao(char: dict, item: dict, p: dict, alvos: list) -> str:
    """
    Estrepes, rolamentos, armadilha: quem ENTRA na zona testa. Sem zonas não
    há entrada, e quem foi escolhido testa na hora.
    """
    td = _td()
    z = p["zona"]
    cs = memory.campaign.get("combat_state") or {}
    if not td._zonas_ativas():
        texto = ""
        for alvo in alvos:
            texto += _em(char, alvo, {"nome": p["nome"], "save": z["save"], "dano": z.get("dano"), "condicao": z.get("condicao")},
                         item, td._rolar_expr(z["dano"]["dado"])[0] if z.get("dano") else 0)
        return texto
    onde = td._zona_de(alvos[0]["name"]) if alvos else td._zona_de(char["name"])
    cond = z.get("condicao") or {}
    cs.setdefault("efeitos_de_zona", []).append({
        "tipo": "dano" if z.get("dano") else "condicao", "nome": p["nome"], "magia": item["nome"],
        "de": memory.char_key(char["name"]), "zona": onde, "dado": (z.get("dano") or {}).get("dado", ""),
        "tipo_dano": (z.get("dano") or {}).get("tipo", ""), "save": z["save"]["atributo"], "cd": int(z["save"]["cd"]),
        "metade": False, "condicao": cond.get("nome", ""), "escapa_cd": cond.get("escapa_cd"), "ja_pegou": [],
        "so_entrando": True, "uma_vez": bool(z.get("uma_vez")), "para": bool(z.get("para")),
        "ate_rodada": int(cs.get("round", 1) or 1) + 4800})
    return f" fica no chão de **{onde}**: quem entrar ali testa."


# ── Fora da luta: os botões da Mochila ───────────────────────────────────────

def _do_grupo(char: dict) -> list[str]:
    """Quem do grupo pode receber, com o dono primeiro."""
    outros = [c.get("name", "") for c in _td()._grupo_com_ficha() if (c.get("status") or "").lower() != "morto" and c is not char]
    return [char.get("name", "")] + outros


def na_mochila(char: dict, item: dict, uso: dict) -> list[dict]:
    """
    O que dá para fazer com o item fora da luta: [{id, rotulo, pode, motivo,
    detalhe, alvos, cena}]. `cena`: o botão escreve no chat, e o Mestre resolve.
    """
    from rpg import compendio, habilidade
    td = _td()
    magico = td._magico_por_nome(item["nome"])
    sem_sintonia = bool(magico and magico.get("sintonizacao") and not td._esta_sintonizado(char.get("sheet") or {}, item["nome"]))
    lista = []

    def _linha(ident, rotulo, detalhe, limite, custo=1, **mais):
        falta = bool(limite and limite[0] < max(1, custo))
        conta = f" ({limite[0]}/{limite[1]})" if limite and uso.get("tipo") != "consumivel" else ""
        lista.append({"id": ident, "rotulo": rotulo, "detalhe": detalhe + conta, "pode": not (falta or sem_sintonia),
                      "motivo": "Só funciona sintonizado." if sem_sintonia else ("Sem uso por hoje." if falta else ""),
                      "alvos": [], "cena": False, **mais})

    for p in poderes(uso):
        limite = restam(item, uso, p)
        custo = int(p.get("cargas", 1) or 1)
        if p.get("cena"):
            _linha(p["nome"], p["nome"], p.get("texto", ""), limite, custo, cena=True)
        elif p.get("quando") == "luta":
            _linha(p["nome"], p["nome"], p.get("texto", ""), limite, custo, pode=False, motivo="Só em combate, pela tela tática.")
        elif p.get("mira") in ("inimigo", "area", "area_em_si"):
            # Fora da luta quem é o alvo sai da conversa: o Mestre chama use_magic_item.
            _linha(p["nome"], p["nome"], p.get("texto", ""), limite, custo, cena=True)
        else:
            trava = _trava(char, item, uso, p)
            _linha(p["nome"], p.get("botao") or p["nome"], p.get("texto", ""), limite, custo,
                   alvos=_do_grupo(char) if p.get("mira") == "aliado" else [],
                   modos=[{"id": k, "texto": v["texto"]} for k, v in modos_do_poder(char, item, uso, p).items()])
            if trava and lista[-1]["pode"]:
                lista[-1].update(pode=False, motivo=trava[0].upper() + trava[1:] + ".")
    for entrada in uso.get("magias") or []:
        m = compendio.magia(entrada["magia"])
        if not m or uso.get("tipo") == "pergaminho":
            continue
        r = habilidade.resolver({"nome": m["nome"], "descricao": m.get("resumo", ""), "custo_mana": 0, "dado": ""}, char)
        limite, custo = restam(item, uso, entrada), int(entrada.get("cargas", 1) or 0)
        if r["resolucao"] == "narrativa" or r["passiva"]:
            _linha(m["nome"], m["nome"], m.get("resumo", ""), limite, custo, cena=True)
        elif r["rotulo"] not in ("Cura", "Reforço"):
            _linha(m["nome"], m["nome"], m.get("resumo", ""), limite, custo, cena=True)
        else:
            _linha(m["nome"], m["nome"], r["resumo"], limite, custo, alvos=_do_grupo(char),
                   modos=[{"id": e["id"], "texto": e["texto"]} for e in td._escolhas_da_magia(r)])
    return lista
