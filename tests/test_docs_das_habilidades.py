"""
Os documentos que passam por todas as magias, habilidades e condições
(docs/regras/). O que entra no jogo sem linha no documento quebra aqui: a
pergunta "como isto funciona na luta e fora dela?" tem de ter sido feita.
"""
import re
from pathlib import Path

import pytest

from rpg import compendio, itens
from rpg import itens_em_uso
from rpg import tools_dnd as td

REGRAS = Path(__file__).resolve().parent.parent / "docs" / "regras"


def _texto(nome):
    return (REGRAS / nome).read_text(encoding="utf-8")


def _linhas(nome, colunas):
    """As linhas de tabela com `colunas` células, sem os cabeçalhos."""
    saida = []
    for linha in _texto(nome).splitlines():
        partes = [p.strip() for p in linha.strip("|").split("|")]
        if linha.startswith("| ") and len(partes) == colunas:
            saida.append(partes)
    return saida


def test_toda_magia_tem_a_sua_linha_na_luta_e_fora():
    linhas = {p[0]: p for p in _linhas("magias.md", 5)}
    faltam = sorted(m["nome"] for m in compendio.magias().values() if m["nome"] not in linhas)
    assert not faltam, faltam
    vazias = [n for n, p in linhas.items() if not all(p)]
    assert not vazias, vazias
    assert {p[4] for p in linhas.values()} == {"motor", "em parte", "Mestre", "Quem resolve"}


def test_a_magia_longa_diz_que_nao_cabe_na_luta():
    linhas = {p[0]: p for p in _linhas("magias.md", 5)}
    for m in compendio.magias().values():
        if m["acao"] == "longa":
            assert linhas[m["nome"]][2].startswith("Não dá"), m["nome"]


def _habilidades():
    nome = lambda h: h if isinstance(h, str) else h["nome"]  # noqa: E731
    for niveis in td.CLASS_LEVEL_FEATURES.values():
        for feats in niveis.values():
            yield from map(nome, feats)
    for subclasses in td.ARCHETYPE_FEATURES.values():
        for sub in subclasses.values():
            for feats in sub["features"].values():
                yield from map(nome, feats)


def test_toda_habilidade_de_classe_esta_no_documento():
    texto = _texto("habilidades.md")
    faltam = sorted({h for h in _habilidades() if h not in texto})
    assert not faltam, faltam


@pytest.mark.parametrize("escolha", ["Estilo de Combate", "Manobras de Combate", "Metamagia",
                                     "Invocações Sobrenaturais"])
def test_toda_opcao_de_escolha_esta_no_documento(escolha):
    nomes = {p[0] for p in _linhas("habilidades.md", 2)}
    assert set(td._get_variants(escolha)["options"]) <= nomes


def test_toda_condicao_esta_no_documento():
    texto = td._norm_txt(re.sub(r"\s+", " ", _texto("condicoes.md")))
    faltam = [c for c in td.CONDITION_EFFECTS if td._norm_txt(c) not in texto]
    assert not faltam, faltam


# ---------------------------------------------------------------------------
# Itens (docs/regras/itens-um-a-um.md)
# ---------------------------------------------------------------------------

def _itens_do_documento():
    """Nome → a linha dele. Uma linha pode falar de vários ("Lupa; Luneta; ...")."""
    saida = {}
    for p in _linhas("itens-um-a-um.md", 5):
        for nome in p[0].split("; "):
            assert nome == "Item" or nome not in saida, f"{nome} tem duas linhas"
            saida[nome] = p
    return saida


def test_todo_item_tem_a_sua_linha_na_luta_e_fora():
    linhas = _itens_do_documento()
    todos = {e["nome"]: e for e in (*itens.comuns().values(), *itens.magicos().values())}
    assert not sorted(set(todos) - set(linhas))
    assert not sorted(set(linhas) - set(todos) - {"Item"})
    assert not [n for n, p in linhas.items() if not all(p)]
    assert {p[4] for n, p in linhas.items() if n != "Item"} == {"motor", "em parte", "Mestre"}


def test_o_documento_dos_itens_bate_com_o_motor():
    linhas = _itens_do_documento()
    conta = {"motor": 0, "em parte": 0, "Mestre": 0}
    for nome, p in linhas.items():
        if nome != "Item":
            conta[p[4]] += 1
    texto = _texto("itens-um-a-um.md")
    assert (f"**motor** ({conta['motor']} itens)" in texto and f"**em parte** ({conta['em parte']})" in texto
            and f"**Mestre** ({conta['Mestre']})" in texto), conta
    for e in itens.magicos().values():
        assert ("sintonia" in linhas[e["nome"]][1]) is bool(e.get("sintonizacao")), e["nome"]
    for e in (*itens.comuns().values(), *itens.magicos().values()):
        poderes = itens_em_uso.poderes(e.get("uso") or {})
        so_cena = poderes and all(p.get("cena") for p in poderes) and not (e.get("uso") or {}).get("magias")
        if so_cena and not (e.get("efeito") or {}).keys() - {"nota"}:
            assert linhas[e["nome"]][4] != "motor", f"{e['nome']}: todo poder é de cena, e o documento diz motor"
        if any(p.get("quando") == "fora" for p in poderes):
            assert linhas[e["nome"]][2].startswith("Não dá"), e["nome"]
