"""
navegador_compartilhado.py
O preparo dos testes de tela, feito uma vez só.

Cada teste de tela gastava uns 6 s, e quase nada disso era o teste:
  • 1,5 s ligando e desligando o controlador do Playwright (um processo node);
  • 0,5 s e mais, por página, buscando as letras e duas bibliotecas na
    internet. Quando a rede engasgava, o teste passava do tempo e a falha não
    tinha nada a ver com o jogo.

Aqui o controlador liga uma vez por ARQUIVO de teste, e o que vem de fora é
buscado uma vez e guardado. Os testes continuam escrevendo `with
sync_playwright() as pw:` e cada um continua com um navegador só seu.

Por arquivo, e não por sessão: o Playwright síncrono deixa um loop de asyncio
de pé na thread, e com ele vivo todo asyncio.run() dos arquivos seguintes, no
mesmo processo, quebra (ver test_suite_em_paralelo.py).

RPG_TESTES_NAVEGADOR=http://127.0.0.1:9377 faz os testes usarem um Chromium que
já está aberto (com --remote-debugging-port), cada teste num contexto só seu.
Em paralelo, cada processo da suíte usa o dele: o gw0 na porta dada, o gw1 na
seguinte, e assim por diante (um navegador para dois processos dá erro). Teste
que lê um arquivo baixado leva @pytest.mark.navegador_daqui: o arquivo ficaria
do lado do Windows.
Serve para o WSL1, onde o Chromium de dentro só funciona num processo só e leva
o dobro do tempo: o do Windows atende na mesma porta.
"""
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

DE_FORA = re.compile(r"^https?://(?!127\.0\.0\.1|localhost)")
GUARDADO = Path(tempfile.gettempdir()) / "rpg_testes_de_fora"

_dono = None       # o gerente do Playwright que está ligado
_pw = None
so_daqui = False   # este teste precisa do navegador desta máquina (conftest.py)
_abertos = []      # os navegadores abertos desde o último `with`


def _responder(rota):
    """Um pedido para fora: do que já foi guardado, ou da internet."""
    pedido = rota.request
    if pedido.method != "GET":
        rota.abort()
        return
    base = GUARDADO / hashlib.sha1(pedido.url.encode()).hexdigest()
    corpo, cabeca = base.with_suffix(".corpo"), base.with_suffix(".json")
    if not cabeca.exists():
        try:
            r = rota.fetch(timeout=15000)
            if r.ok:
                fora = ("content-encoding", "content-length", "transfer-encoding")
                GUARDADO.mkdir(parents=True, exist_ok=True)
                # O cabeçalho por último, e de uma vez: outro processo da
                # suíte pode estar lendo.
                _gravar(corpo, r.body())
                _gravar(cabeca, json.dumps({k: v for k, v in r.headers.items() if k not in fora}).encode())
            rota.fulfill(response=r)
        except Exception:
            rota.abort()
        return
    rota.fulfill(status=200, headers=json.loads(cabeca.read_text()), body=corpo.read_bytes())


def _gravar(destino: Path, dados: bytes) -> None:
    with tempfile.NamedTemporaryFile(dir=GUARDADO, delete=False) as f:
        f.write(dados)
    Path(f.name).replace(destino)


class _Emprestado:
    """O que `sync_playwright()` devolve nos testes."""

    def __enter__(self):
        global _dono, _pw
        if _pw is None:
            _dono = _original()
            _pw = _dono.__enter__()
            _pw.stop = self._soltar
        return _pw

    start = __enter__

    def __exit__(self, *_):
        self._soltar()

    @staticmethod
    def _soltar():
        # Quem falhou no meio não fechou o seu: o controlador fica, o
        # navegador não.
        while _abertos:
            nav = _abertos.pop()
            try:
                if nav.is_connected():
                    nav.close()
            except Exception:
                pass


def desligar() -> None:
    global _dono, _pw
    _Emprestado._soltar()
    dono, _dono, _pw = _dono, None, None
    if dono is not None:
        try:
            dono.__exit__(None, None, None)
        except Exception:
            pass        # já tinha morrido


def _ja_aberto() -> str:
    """O endereço do navegador deste processo, se foi dado um."""
    endereco = os.environ.get("RPG_TESTES_NAVEGADOR", "")
    if not endereco or so_daqui:
        return ""
    base, porta = endereco.rstrip("/").rsplit(":", 1)
    n = re.sub(r"\D", "", os.environ.get("PYTEST_XDIST_WORKER", "")) or 0
    return f"{base}:{int(porta) + int(n)}"


def instalar() -> None:
    """Põe o empréstimo no lugar do sync_playwright. Sem Playwright, nada."""
    global _original
    try:
        import playwright.sync_api as api
    except ImportError:
        return
    if api.sync_playwright is _Emprestado:
        return          # conftest importado por dois nomes: emprestar de si mesmo não tem fim
    _original = api.sync_playwright
    api.sync_playwright = _Emprestado

    abrir, contexto = api.BrowserType.launch, api.Browser.new_context

    def launch(self, *a, **kw):
        de_fora = _ja_aberto()
        try:
            nav = self.connect_over_cdp(de_fora) if de_fora else abrir(self, *a, **kw)
        except Exception:
            # O controlador pode ter morrido junto: emprestá-lo de novo
            # deixaria o próximo teste esperando para sempre.
            desligar()
            raise
        _abertos.append(nav)
        return nav

    def new_context(self, *a, **kw):
        # O service worker baixaria o app inteiro de novo a cada página. Quem
        # testa o próprio pede service_workers="allow".
        kw.setdefault("service_workers", "block")
        ctx = contexto(self, *a, **kw)
        ctx.route(DE_FORA, _responder)
        return ctx

    def new_page(self, *a, **kw):
        # O atalho do Playwright cria o contexto por dentro, sem passar pelo de cima.
        return self.new_context(*a, **kw).new_page()

    api.BrowserType.launch, api.Browser.new_context, api.Browser.new_page = launch, new_context, new_page
