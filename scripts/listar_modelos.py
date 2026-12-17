"""
listar_modelos.py
Os modelos do Google que a SUA chave enxerga, do jeito que o menu do jogo
os vê, e a cota diária que o jogo mostra para cada um.

A chave é pedida no terminal, sem eco, e não fica gravada em lugar nenhum.

Uso (no WSL):
    /home/sonael/rpg/env/bin/python scripts/listar_modelos.py

O QUE A API RESPONDE E O QUE NÃO RESPONDE
─────────────────────────────────────────
A listagem do Gemini (models.list) traz o ID, o nome, os métodos e os limites
de tokens de cada modelo. Ela NÃO traz pedidos por dia nem por minuto: essa
informação não existe na API. Por isso o jogo guarda os números numa tabela
própria (MODEL_LIMITS, em server.py), e um modelo que não está nela cai no
"default". A coluna "fonte" mostra de onde veio cada número.
"""

from __future__ import annotations

import ast
import getpass
from pathlib import Path

from google import genai

SERVER = Path(__file__).resolve().parent.parent / "server.py"


def _constante(nome: str):
    """Lê uma constante literal de server.py sem importar o servidor."""
    arvore = ast.parse(SERVER.read_text(encoding="utf-8"))
    for no in arvore.body:
        if isinstance(no, ast.Assign) and any(getattr(a, "id", None) == nome for a in no.targets):
            return ast.literal_eval(no.value)
    raise KeyError(nome)


def main() -> None:
    limites = _constante("MODEL_LIMITS")
    ignorados = _constante("_MODELOS_IGNORADOS")

    chave = getpass.getpass("Chave do Google (não aparece na tela): ").strip()
    if not chave:
        print("Erro: nenhuma chave informada.")
        return

    cliente = genai.Client(api_key=chave)
    linhas = []
    for m in cliente.models.list():
        metodos = getattr(m, "supported_actions", None) or []
        if "generateContent" not in metodos:
            continue
        mid = m.name.removeprefix("models/")
        no_menu = not any(p in mid.lower() for p in ignorados)
        if mid in limites:
            cota, fonte = limites[mid], "tabela do jogo"
        else:
            cota, fonte = limites["default"], "default (palpite)"
        linhas.append((mid, m.display_name or "", m.input_token_limit or 0,
                       m.output_token_limit or 0, cota["rpm"], cota["rpd"], fonte, no_menu))

    linhas.sort(key=lambda l: (not l[7], l[0]))
    cab = f"{'ID':40} {'nome':34} {'entrada':>9} {'saída':>7} {'RPM':>4} {'RPD':>6}  fonte              menu"
    print()
    print(cab)
    print("-" * len(cab))
    for mid, nome, ent, sai, rpm, rpd, fonte, menu in linhas:
        print(f"{mid:40} {nome[:34]:34} {ent:>9} {sai:>7} {rpm:>4} {rpd:>6}  {fonte:18} {'sim' if menu else 'não'}")
    print()
    print(f"{len(linhas)} modelos de texto; {sum(l[7] for l in linhas)} aparecem no menu do jogo.")
    print("RPM e RPD NÃO vêm da API. Os números reais do seu projeto estão no AI Studio,")
    print("na página de limites (Rate limit), e valem por projeto, não por chave.")


if __name__ == "__main__":
    main()
