"""
A documentação saiu de um README de 5.200 linhas para docs/. Dividida, ela quebra
de um jeito novo: o arquivo muda de nome, o título muda e o link fica apontando
para nada, sem que ninguém veja.
"""
import re
import subprocess
from collections import Counter
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
DOCS = sorted((RAIZ / "docs").rglob("*.md"))
TODOS = [RAIZ / "README.md", *DOCS]


def _sem_codigo(texto: str) -> str:
    return re.sub(r"^```.*?^```", "", texto, flags=re.M | re.S)


def _ancoras(arquivo: Path) -> set[str]:
    """Os títulos como o GitHub os transforma em âncora."""
    vistos, saida = Counter(), set()
    for titulo in re.findall(r"^#{1,6} (.+)$", _sem_codigo(arquivo.read_text(encoding="utf-8")), re.M):
        titulo = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", titulo).strip().lower()
        base = re.sub(r"[^\w\- ]", "", titulo).replace(" ", "-")
        saida.add(base if not vistos[base] else f"{base}-{vistos[base]}")
        vistos[base] += 1
    return saida


def _links(arquivo: Path) -> list[str]:
    texto = re.sub(r"`[^`\n]*`", "", _sem_codigo(arquivo.read_text(encoding="utf-8")))
    return [a for a in re.findall(r"\]\(([^)\s]+)\)", texto) if not re.match(r"[a-z]+:", a)]


@pytest.mark.parametrize("arquivo", TODOS, ids=lambda a: a.relative_to(RAIZ).as_posix())
def test_todo_link_leva_a_algum_lugar(arquivo):
    quebrados = []
    for link in _links(arquivo):
        caminho, _, ancora = link.partition("#")
        alvo = (arquivo.parent / caminho).resolve() if caminho else arquivo
        if not alvo.exists() or (ancora and alvo.suffix == ".md" and ancora not in _ancoras(alvo)):
            quebrados.append(link)
    assert not quebrados


def test_todo_documento_esta_no_indice():
    indice = RAIZ / "docs" / "README.md"
    citados = {(indice.parent / a.partition("#")[0]).resolve() for a in _links(indice)}
    assert [d.name for d in DOCS if d != indice and d.resolve() not in citados] == []


def test_o_readme_continua_curto():
    """O detalhe vai para docs/. Foi acrescentando "só mais uma seção" que ele chegou a 5.200 linhas."""
    assert len((RAIZ / "README.md").read_text(encoding="utf-8").splitlines()) <= 200


def test_o_git_nao_ignora_os_documentos():
    """`*.md` está no .gitignore: sem a exceção, docs/ não entraria no commit."""
    try:
        r = subprocess.run(["git", "check-ignore", "--no-index", *map(str, DOCS)],
                           cwd=RAIZ, capture_output=True, text=True, timeout=20)
    except FileNotFoundError:
        pytest.skip("sem git")
    assert r.returncode in (0, 1), r.stderr
    assert r.stdout.split() == []
