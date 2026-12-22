"""
Os documentos que passam por todas as magias, habilidades e condições
(docs/regras/). O que entra no jogo sem linha no documento quebra aqui: a
pergunta "como isto funciona na luta e fora dela?" tem de ter sido feita.
"""
import re
from pathlib import Path

import pytest

from rpg import compendio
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
