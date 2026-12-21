"""
pedacos.py
Quem roda o quê, com a suíte em paralelo (ver conftest.py).

O `loadfile` do pytest-xdist dá cada arquivo inteiro a um processo. Nos testes
de tela, que são quase todo o tempo da suíte, isso deixava três processos
parados esperando o do arquivo maior. Os testes de tela abrem cada um a sua
página, e por isso o arquivo pode ser dividido; o servidor de cada um sobe de
novo no processo que receber o pedaço.
"""
from collections import Counter

from xdist.scheduler import LoadFileScheduling

POR_PEDACO = 8


def dividir(testes, por_pedaco=POR_PEDACO):
    """{teste: pedaço}. Vizinhos ficam juntos."""
    vistos, onde = Counter(), {}
    for t in testes:
        arquivo = t.split("::", 1)[0]
        if arquivo.endswith("_navegador.py"):
            onde[t] = f"{arquivo}#{vistos[arquivo] // por_pedaco}"
            vistos[arquivo] += 1
        else:
            onde[t] = arquivo
    return onde


class PorPedaco(LoadFileScheduling):
    _onde: dict = {}

    def add_node_collection(self, node, collection):
        if not self._onde:
            self._onde = dividir(collection)
        super().add_node_collection(node, collection)

    def _split_scope(self, nodeid):
        return self._onde.get(nodeid) or super()._split_scope(nodeid)
