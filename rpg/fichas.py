"""
fichas.py: quem tem ficha, e qual.

A regra, para qualquer campanha de D&D: ficha é de quem luta.
  • o grupo, sempre;
  • o vilão da missão rápida, sempre: ela nasce pronta com o roteiro, e os
    inimigos que o roteiro prevê também (rpg/rapida.py);
  • o resto (o taverneiro, quem dá a missão, o informante) não tem. Se a luta
    chega neles, a ficha sai NA HORA e combina com quem eles são: a do guarda é
    de guarda, a do chefe dos bandidos é de chefe, na medida do grupo.

Antes, quem entrava na luta sem ficha ganhava sempre a mesma, de 12 de vida. Na
primeira missão jogada, o vilão era "Zix, o Rabiscador": a vírgula do nome o
partiu em dois genéricos ("Zix" e "o Rabiscador"), e a última luta foi contra
eles. Por isso também mora aqui a leitura de uma lista de nomes.
"""
import re

from rpg import memory
from rpg.locais import norm

JEITOS = ("forca", "agilidade", "magia", "nao_luta")
FORCAS = {"fraca": 0.125, "media": 0.25, "forte": 1}
_FACIL, _MEDIO, _DIFICIL = 0, 1, 2
# O dado de CADA golpe do chefe: ele dá dois por turno. Um golpe só, por maior
# que fosse, deixava o vilão sozinho sem ameaçar três heróis.
_GOLPE_DO_CHEFE = ((1, "1d6"), (2, "1d8"), (3, "1d10"), (5, "2d6"), (7, "2d8"), (9, "2d10"),
                   (12, "3d8"), (16, "4d8"), (20, "5d8"))
_GOLPE_PADRAO = {"forca": "Pancada", "agilidade": "Lâmina", "magia": "Rajada arcana", "nao_luta": "Punhal"}
_TIPO = {"humanoide": "humanoid", "construto": "construct", "morto-vivo": "undead", "fera": "beast", "besta": "beast",
         "monstruosidade": "monstrosity", "diabrete": "fiend", "demonio": "fiend", "corruptor": "fiend", "fada": "fey",
         "elemental": "elemental", "aberracao": "aberration", "dragao": "dragon", "gigante": "giant", "planta": "plant",
         "gosma": "ooze", "celestial": "celestial"}

# Quem a pessoa é, pelo nome e pelo papel dela: (palavras, dificuldade, jeito, é chefe).
_OFICIOS = (
    (r"vila[oa]|antagonista|chefes?|chefao|lider|lorde|tirano|arqui-?inimig[oa]", _DIFICIL, "forca", True),
    (r"capita[oa]?|comandante|general|campea[oa]?|veteran[oa]|cavaleir[oa]|mestre de armas", _MEDIO, "forca", False),
    (r"mag[oa]|feiticeir[oa]|brux[oa]|necromante|clerig[oa]|druid[oa]|xama|conjurador[a]?", _FACIL, "magia", False),
    (r"guardas?|soldad[oa]s?|milician[oa]s?|mercenari[oa]s?|bandid[oa]s?|capangas?|piratas?|cultistas?|batedor(?:es)?|"
     r"assaltantes?|salteador(?:es)?|sentinelas?|vigias?", None, "forca", False),
    # Quem não é de briga, se a briga chega nele, cai em um ou dois golpes.
    (r"tavern\w+|estalajadeir[oa]|mercador\w*|comerciante|vendedor[a]?|lojista|campon\w+|alde(?:ao|a)|criancas?|"
     r"menin[oa]|pescador[a]?|padeir[oa]|moleir[oa]|escriba|bibliotecari[oa]|arquivista|servical|"
     r"cozinheir[oa]|plebeu|plebeia|estudante|curandeir[oa]|parteira|anci(?:ao|a)", -1, "nao_luta", False),
    (r"ladr(?:ao|oes|a)|assassin[oa]s?|arqueir[oa]s?|cacador(?:es|a)?", None, "agilidade", False),
)


# ---------------------------------------------------------------------------
# Os nomes
# ---------------------------------------------------------------------------

def _conhecidos() -> list[str]:
    from rpg import rapida
    return ([c["name"] for c in (memory.campaign.get("characters") or {}).values()
             if isinstance(c, dict) and c.get("name")] + rapida.inimigos_do_roteiro())


def lista_de_nomes(texto) -> list[str]:
    """"Aria, Zix, o Rabiscador, Pip" → ["Aria", "Zix, o Rabiscador", "Pip"]:
    a vírgula de um nome que a campanha conhece não separa."""
    if isinstance(texto, (list, tuple)):
        return [str(n).strip() for n in texto if str(n).strip()]
    partes = [p.strip() for p in str(texto or "").split(",") if p.strip()]
    # "Goblin 1, Goblin 2" gravado como uma pessoa só não é o nome de ninguém:
    # os dois já existem, cada um por si.
    todos = {norm(n) for n in _conhecidos()} if len(partes) > 1 else set()
    com_virgula = {n for n in todos if "," in n and not all(p.strip() in todos for p in n.split(","))}
    nomes, i = [], 0
    while i < len(partes):
        fim = next((j for j in range(len(partes), i + 1, -1)
                    if com_virgula and norm(", ".join(partes[i:j])) in com_virgula), i + 1)
        nomes.append(", ".join(partes[i:fim]))
        i = fim
    return nomes


# "Valen, Senhor das Cinzas" e "Zix, o Rabiscador" são um só; "Marta, Joana" são duas.
_TITULO = re.compile(r"(?:o|a|os|as|um|uma|de|do|da|dos|das|filh[oa]|senhora?|lorde|lady|dama|re[iy]|rainha|princip\w*|"
                     r"princes\w*|mestre|mestra|capita\w*|guardi\w*|cavaleir[oa]|herdeir[oa]|duque\w*|conde\w*|barao)\b")


def separar_gente(texto: str) -> list[str]:
    """Os nomes de uma linha do fecho do turno: "Lyra (sacerdotisa), Valéria (guerreira)"
    → ["Lyra", "Valéria"]. O parêntese diz quem é, e não faz parte do nome."""
    limpo = re.sub(r"\s*\([^()]*\)", "", str(texto or ""))
    nomes = []
    for bloco in limpo.split(";"):
        for parte in filter(None, (p.strip() for p in bloco.split(","))):
            if nomes and not nomes[-1].endswith(";") and _TITULO.match(norm(parte)):
                nomes[-1] += f", {parte}"
            else:
                nomes.append(re.sub(r"^e\s+(?=[A-ZÀ-Ý])", "", parte))
        if nomes:
            nomes[-1] += ";"
    return [n.rstrip(";") for n in nomes]


def primeiro_nome(texto) -> str:
    """O primeiro alvo da lista, ou ""."""
    return (lista_de_nomes(texto) or [""])[0]


def nome_de_quem_luta(nome: str) -> str:
    """"Zix" é "Zix, o Rabiscador", se só há um assim."""
    chars = memory.campaign.get("characters") or {}
    if memory.char_key(nome) in chars:
        return nome
    alvo = norm(nome)
    if not alvo:
        return nome
    apelido = re.compile(rf"^{re.escape(alvo)}(?:,| (?:o|a|os|as|de|do|da|dos|das) )")
    # O morto não responde pelo apelido: "Guarda" é outro guarda, e não o que caiu.
    fora = {norm(c.get("name", "")) for c in chars.values()
            if isinstance(c, dict) and str(c.get("status") or "").lower() in ("morto", "fugiu")}
    achados = {norm(n): n for n in _conhecidos() if norm(n) not in fora
               and (norm(n) == alvo or apelido.match(norm(n)) or norm(n).endswith(f", {alvo}"))}
    return next(iter(achados.values())) if len(achados) == 1 else nome


def chave_do_tipo(nome: str) -> str:
    """"Construtos de Pergaminho 2" e "Construto de pergaminho" são o mesmo
    tipo, e "Goblins Batedores" e "Goblin Batedor 1" também."""
    sem_numero = re.sub(r"\s*\d+$", "", norm(nome))
    return " ".join(re.sub(r"(?<=[rz])es$", "", re.sub(r"(?:oes|aes)$", "ao", p)).rstrip("s") for p in sem_numero.split())


# ---------------------------------------------------------------------------
# A ficha
# ---------------------------------------------------------------------------

def nd_para_o_grupo(dificuldade: int) -> float:
    """O nível de desafio de UM inimigo que dá ao grupo uma luta fácil (0),
    média (1) ou difícil (2), pela tabela de encontros."""
    from rpg import tools_dnd as td
    grupo = [c for c in (memory.campaign.get("characters") or {}).values()
             if isinstance(c, dict) and memory.is_party_member(c) and c.get("sheet")]
    niveis = [int(c["sheet"].get("nivel", 1) or 1) for c in grupo] or [1]
    nivel = max(1, min(20, round(sum(niveis) / len(niveis))))
    return td._xp_to_cr(td._XP_THRESHOLDS[nivel][dificuldade] * len(niveis))


def montar(nd: float, jeito: str = "forca", chefe: bool = False, golpe: str = "", poder: str = "",
           dano: str = "", tipo: str = "") -> tuple[dict, list[dict]]:
    """(a ficha, as habilidades) de um inimigo deste nível de desafio."""
    from rpg import resolucao, tools_dnd as td
    st = td._CR_STATS[nd]
    jeito = jeito if jeito in JEITOS else "forca"
    s = td._default_npc_sheet()
    principal = {"agilidade": "destreza", "magia": "inteligencia"}.get(jeito, "forca")
    s.update(forca=st["f"], destreza=st["d"], constituicao=st["c"], inteligencia=st["i"], sabedoria=st["w"],
             carisma=st["ch"])
    if principal != "forca":
        s["forca"], s[principal] = min(10, st["f"]), max(st["f"], s[principal])
    tipo_de_dano = td._norm_damage_type(dano) or ("force" if jeito == "magia" else "")
    dado = (next((d for teto, d in _GOLPE_DO_CHEFE if nd <= teto), _GOLPE_DO_CHEFE[-1][1]) if chefe
            else re.sub(r"\+\d+$", "", st["dmg"]))
    nome_do_golpe = golpe or _GOLPE_PADRAO[jeito]
    s.update(
        nivel=max(1, int(nd)), vida_atual=st["hp"], vida_max=st["hp"], ca=st["ca"],
        proficiencia=2 + max(0, int((nd - 1) // 4)), cr=td._cr_label(nd), tipo=_TIPO.get(norm(tipo), "humanoid"),
        ataques=[{"nome": nome_do_golpe, "dado": dado, "ranged": jeito == "magia", "longo": jeito == "magia", "atributo": principal,
                  "tipo": tipo_de_dano or td._weapon_damage_type(nome_do_golpe) or "bludgeoning"}],
        arma_dado=dado, multiattack=2 if chefe else 1)
    if jeito == "magia":
        s["estrategia"] = "atirador"      # recua em vez de conjurar com o inimigo colado
        # Bate de qualquer lugar do campo enquanto o grupo corre até ele: com a
        # mesma vida do brutamontes, ganhava bem mais lutas.
        s["vida_max"] = s["vida_atual"] = max(1, round(st["hp"] * 0.8))
    s["equipamentos"]["arma_principal"] = nome_do_golpe
    habilidades = []
    if chefe and jeito != "nao_luta":
        em_ingles = tipo_de_dano or s["ataques"][0]["tipo"]
        dados = f"{min(12, int(nd) + 1) if nd >= 1 else 1}d6"
        hab = {"nome": poder, "custo_mana": 0, "dado": dados, "tipo_dano": em_ingles, "metade": True,
               "salvaguarda": "sabedoria" if em_ingles == "psychic" else "destreza",
               "cd": 8 + s["proficiencia"] + td._modifier(s[principal]),
               "descricao": f"Recarga 5–6. O ataque mais forte dele, contra um alvo: {dados} de dano; quem "
                            f"passa na salvaguarda leva metade."}
        # O nome é da IA: "Bola de Fogo" é a do livro (8d6, em área) e "Sono"
        # não fere. O que o motor lê de outro jeito fica com o nome de sempre.
        if not poder or td._srd(hab) or td.efeito_do_dado(hab) != "dano" or \
                resolucao.como_resolve(hab)["tipo"] != "motor":
            hab["nome"] = "Golpe terrível"
        nome = hab["nome"]
        habilidades.append(hab)
        # Começa descarregado: abrir a luta com ele derrubava um herói antes
        # de o jogador fazer qualquer coisa.
        s["recargas"] = {nome: {"min": 5, "pronto": False}}
    return s, habilidades


def _pelo_oficio(nome: str, char: dict | None) -> tuple | None:
    """Pelo nome e pelo papel; da descrição, só o começo, que diz quem é
    ("Capitã da guarda, ..."), e não com quem anda."""
    texto = norm(" ; ".join([nome, str((char or {}).get("role") or ""),
                             re.split(r"[.,;:]| que | do | da | dos | das ", str((char or {}).get("description") or ""))[0]]))
    return next((o for o in _OFICIOS if re.search(rf"\b(?:{o[0]})\b", texto)), None)


def para_a_luta(nome: str, char: dict | None = None) -> tuple[dict, list[dict]] | None:
    """A ficha de quem entra na luta sem ter uma, ou None (vale a genérica)."""
    from rpg import rapida
    do_roteiro = rapida.ficha_do_roteiro(nome)
    if do_roteiro:
        return do_roteiro
    oficio = None if memory.is_party_member(char or {}) else _pelo_oficio(nome, char)
    if not oficio:
        return None
    _, dificuldade, jeito, chefe = oficio
    if dificuldade == -1:
        return montar(0, jeito)
    nd = nd_para_o_grupo(_FACIL if dificuldade is None else dificuldade)
    if dificuldade is None:
        nd = min(nd, 0.25)
    return montar(nd, jeito, chefe)


def dar(char: dict) -> None:
    """Põe em `char`, que não tem ficha, a que combina com ele."""
    from rpg import tools_dnd as td
    ficha, habilidades = para_a_luta(char.get("name", ""), char) or (td._default_npc_sheet(), [])
    char["sheet"] = ficha
    char["inventario"] = char.get("inventario") or []
    char["habilidades"] = (char.get("habilidades") or []) + habilidades


def resumo(char: dict) -> str:
    s = char.get("sheet") or {}
    return f"{s.get('vida_max', 0)} PV, CA {s.get('ca', 10)}"


# A "Vaca Necrótica" veio do roteiro como monstruosidade, e o clérigo não pôde
# expulsá-la: o nome e o golpe dizem o que a IA não disse no tipo.
_E_MORTO_VIVO = re.compile(r"\b(?:necrot|morto-? ?viv|mortos-? ?viv|zumbi|esquelet|espectr|espectra|fantasma|carnical|"
                           r"vampir|mumia|lich\b|cadaver|putref|putrid|ossad|reanimad|assombrac|alma penada)")


def limpar_luta(dados, chefe: bool, nome: str = "") -> dict:
    """Como um inimigo do roteiro luta, do jeito que a IA escreveu. `nome`: quem
    ele é, para o tipo que a IA errou ou não disse."""
    d = dados if isinstance(dados, dict) else {}

    def texto(campo, limite=40):
        v = d.get(campo)
        return " ".join(v.split())[:limite].strip() if isinstance(v, str) else ""
    jeito = norm(texto("jeito")).replace(" ", "_")
    saida = {"jeito": jeito if jeito in JEITOS else "forca", "golpe": texto("golpe").replace(",", ""),
             "dano": texto("dano", 20), "tipo": texto("tipo", 20)}
    if (norm(saida["tipo"]) in ("", "monstruosidade", "fera", "besta", "aberracao")
            and _E_MORTO_VIVO.search(norm(f"{nome} {saida['golpe']}"))):
        saida["tipo"] = "morto-vivo"
    if chefe:
        saida["poder"] = texto("poder").replace(",", "")
    else:
        forca = norm(texto("forca"))
        saida["forca"] = forca if forca in FORCAS else "media"
    return saida
