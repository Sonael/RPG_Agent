"""
test_suite_em_paralelo.py

Quase todo o tempo da suíte é de teste de tela: cada um abre uma página num
Chromium e espera a rede sossegar. O que a faz andar:

1. EM PARALELO: `-n 8 --dist loadfile` (pytest.ini).

2. OS ARQUIVOS DE TELA VÃO EM PEDAÇOS (pedacos.py). O loadfile dá cada arquivo
   inteiro a um processo. Medido com quatro arquivos: três processos acabaram
   em 34 s e o do arquivo maior seguiu sozinho até os 107 s. Os arquivos do
   motor continuam inteiros: neles a ordem conta.

3. O PREPARO É FEITO UMA VEZ (navegador_compartilhado.py): o controlador do
   Playwright liga uma vez por arquivo, as letras e bibliotecas de fora ficam
   guardadas em disco, e o service worker, que baixaria o app inteiro de novo a
   cada página, fica desligado.

O CUIDADO: o Playwright síncrono roda o próprio laço de eventos na thread
principal, e quem o deixa de pé quebra `asyncio.run()` em todo teste que vier
depois no mesmo processo. Uma tentativa antiga de compartilhá-lo na sessão
inteira derrubou três testes assim, a arquivos de distância da causa. Por isso
ele desliga no fim de cada arquivo, e há um teste para isso aqui embaixo.

`-n 8` e não `auto`: cada worker carrega um Chromium e um Flask, e `auto` abre
um por núcleo — numa máquina de 20 núcleos são 20 navegadores disputando 8 GB.
"""
import configparser
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def _addopts():
    cfg = configparser.ConfigParser()
    cfg.read(RAIZ / "pytest.ini", encoding="utf-8")
    return cfg["pytest"]["addopts"]


def test_a_suite_continua_configurada_para_rodar_em_paralelo():
    addopts = _addopts()
    assert "--dist loadfile" in addopts, (
        "sem loadfile, os testes de um mesmo arquivo se espalham entre workers "
        "e a fixture de módulo (o servidor Flask) sobe várias vezes"
    )
    assert "-n " in addopts, "sem -n a suíte volta a rodar em série"


def test_o_plugin_esta_declarado_para_quem_for_instalar():
    """`-n` no pytest.ini sem o xdist instalado quebra a suíte inteira no
    primeiro comando: o pytest não entende a opção e nem coleta."""
    dev = (RAIZ / "requirements-dev.txt").read_text(encoding="utf-8")
    assert "pytest-xdist" in dev


def test_o_controlador_desligado_devolve_o_asyncio():
    """Ver o cabeçalho: de pé, ele quebra o asyncio.run() dos outros arquivos."""
    import asyncio

    import navegador_compartilhado as nc
    from playwright.sync_api import sync_playwright

    async def nada():
        return 1

    with sync_playwright() as um:
        pass
    with sync_playwright() as outro:
        assert outro is um, "o controlador ligou de novo no mesmo arquivo"
    nc.desligar()
    assert asyncio.run(nada()) == 1
    nc.desligar()       # desligar duas vezes não faz mal


def test_so_os_arquivos_de_tela_vao_em_pedacos():
    from pedacos import POR_PEDACO, dividir
    tela = [f"tests/test_x_navegador.py::test_{i}" for i in range(POR_PEDACO * 2 + 1)]
    motor = [f"tests/test_motor.py::test_{i}" for i in range(50)]
    onde = dividir(motor + tela)
    assert {onde[t] for t in motor} == {"tests/test_motor.py"}
    assert len({onde[t] for t in tela}) == 3
    assert len({onde[t] for t in tela[:POR_PEDACO]}) == 1, "vizinhos ficam juntos"
