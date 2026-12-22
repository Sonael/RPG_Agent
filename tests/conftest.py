"""
conftest.py
Configuração compartilhada do pytest.

DUAS RESPONSABILIDADES
──────────────────────
1. Isolar a suíte de rede e de banco. `tools_dnd` importa `memory`, que fala
   com o Supabase; e o motor consulta o SRD em api.open5e.com. Nenhum teste
   deve depender de nenhum dos dois: aqui o `database` vira um stub e a
   camada SRD entra em modo offline.

2. Expor os dois scripts de teste legados (tests.py e tests_combat_fuzz.py)
   ao pytest. Eles não eram coletados por ninguém — e o tests.py chegou a
   acumular 5 checks falhando enquanto saía com código 0. Em vez de reescrever
   ~50 mil caracteres de asserts, rodamos cada script uma vez por sessão e
   transformamos CADA check num caso de teste do pytest, com nome próprio.
"""

import json
import os
import subprocess
import sys
import types
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).parent          # <raiz>/tests
ROOT      = TESTS_DIR.parent               # raiz do repositório
LEGACY    = TESTS_DIR / "legacy"
sys.path.insert(0, str(ROOT))


# ---------------------------------------------------------------------------
# Isolamento: sem Supabase, sem rede
# ---------------------------------------------------------------------------

def _stub_database() -> None:
    """
    `rpg.memory` importa `rpg.database` (Supabase). Nos testes, ele não existe.

    Precisa entrar como dublê do PACOTE (registrar_duble faz sys.modules e o
    atributo em rpg): `from rpg import database` resolve pelo atributo, então
    mexer só em sys.modules não teria efeito.
    """
    import rpg
    if getattr(rpg, "database", None) is not None:
        return
    db = types.ModuleType("rpg.database")
    db.get_campaign    = lambda *a, **k: None
    # Devolve a versão gravada, como o módulo de verdade (ver database.py).
    db.save_campaign   = lambda *a, **k: 1
    db.regravar_campanha = lambda *a, **k: 1
    db.list_campaigns  = lambda *a, **k: []
    db.delete_campaign = lambda *a, **k: None
    db.rename_campaign = lambda *a, **k: None
    db.campaign_exists = lambda *a, **k: False
    db.versao_de       = lambda data: (data or {}).get("_version")
    db.CAMPO_VERSAO    = "_version"
    # O histórico em tabela própria (paginação e busca). No dublê a campanha
    # não tem passado: a janela é tudo o que existe.
    db.total_de_mensagens = lambda *a, **k: 0
    db.historico_pagina   = lambda *a, **k: {"mensagens": [], "tem_mais": False,
                                             "primeira_ordem": None}
    db.historico_busca    = lambda *a, **k: []
    db.trocar_ultima_fala = lambda *a, **k: None
    db.JANELA_HISTORICO   = 200

    # O dublê precisa expor a MESMA superfície do módulo real: memory captura
    # esta exceção ao gravar, e um dublê sem ela quebra todo teste que salva.
    class ConflitoDeGravacao(Exception):
        def __init__(self, esperada=None, encontrada=None):
            super().__init__(f"versão esperada {esperada}, encontrada {encontrada}")
            self.esperada, self.encontrada = esperada, encontrada

    db.ConflitoDeGravacao = ConflitoDeGravacao
    rpg.registrar_duble("database", db)


def _stub_chaves() -> None:
    """
    `rpg.chaves` guarda a chave de API do jogador no Supabase. Nos testes não
    há banco: sem o dublê, todo pedido que consulta a chave percorreria o
    caminho até um cliente Postgrest que não existe e sairia por um `except`
    com aviso no log — ruído que esconde falha de verdade.

    O dublê responde "ninguém tem chave guardada", que é justamente o cenário
    em que o caminho antigo (a chave vinda no corpo do pedido) tem de
    continuar atendendo. Quem mede o módulo de verdade é
    test_chave_no_servidor.py, que o carrega do arquivo com um Postgrest de
    bancada.
    """
    import rpg
    if getattr(rpg, "chaves", None) is not None:
        return
    mod = types.ModuleType("rpg.chaves")
    mod.CAMPOS = {"google": "google_api_key"}
    mod.ler    = lambda *a, **k: {"google": ""}
    mod.salvar = lambda *a, **k: True
    mod.apagar = lambda *a, **k: None
    mod.resumo = lambda *a, **k: {
        nome: {"definida": False, "fim": ""} for nome in mod.CAMPOS}
    rpg.registrar_duble("chaves", mod)


_stub_database()
_stub_chaves()

import navegador_compartilhado  # noqa: E402  (tests/, ao lado deste arquivo)
navegador_compartilhado.instalar()


@pytest.fixture(scope="module", autouse=True)
def _navegador_do_arquivo():
    """O Playwright emprestado aos testes de tela desliga no fim do arquivo."""
    yield
    navegador_compartilhado.desligar()


@pytest.fixture(autouse=True)
def _navegador_daqui(request):
    navegador_compartilhado.so_daqui = bool(request.node.get_closest_marker("navegador_daqui"))


def pytest_xdist_make_scheduler(config, log):
    """Com `--dist loadfile`, um arquivo de tela grande prendia um processo por
    minutos enquanto os outros já tinham acabado. Aqui ele vai em pedaços; os
    do motor continuam inteiros, na ordem em que foram escritos."""
    if config.getvalue("dist") != "loadfile":
        return None
    from pedacos import PorPedaco
    return PorPedaco(config, log)


# Modo offline por padrão: nenhum teste sai para a rede sem pedir.
os.environ.setdefault("RPG_SRD_OFFLINE", "1")
os.environ.setdefault("RPG_SRD_CACHE_DISABLED", "1")
# A medição fica desligada na suíte. Os testes de navegador sobem um servidor
# DE VERDADE, e cada turno deles escrevia uma linha em campanhas/medicao.jsonl
# — o arquivo de quem joga. O número que deveria dizer "o mestre esqueceu?"
# vinha com 11 linhas de teste em 17. Quem mede a medição liga de volta
# (monkeypatch.delenv), apontando o arquivo para um tmp_path.
os.environ.setdefault("MEDICAO_DESLIGADA", "1")
# O Gemini Decision (rpg/decisao.py) também: a suíte não chama o Google. Os
# testes do verificador com o Decision trocam decisao.julgar por um falso, e
# os do próprio módulo ligam de volta com monkeypatch.delenv.
os.environ.setdefault("DECISION_DESLIGADO", "1")


@pytest.fixture(autouse=True)
def _srd_offline():
    """Garante offline mesmo se um teste anterior tiver ligado a rede."""
    from rpg import open5e
    open5e.set_offline(True)
    open5e.clear_cache()
    open5e.reset_stats()
    yield


# ---------------------------------------------------------------------------
# Fábrica de personagens para os testes do motor
# ---------------------------------------------------------------------------

def criar_ficha(nome, *, grupo=False, vida=30, vida_max=None, ca=12, nivel=3,
                forca=16, destreza=12, constituicao=14, inteligencia=10,
                sabedoria=10, carisma=10, mana=20, arma="espada longa",
                habilidades=None, **extras):
    """
    Personagem completo, com todos os campos que o motor espera.
    `extras` cai direto na ficha — é por onde os testes injetam resistências,
    imunidades, PV temporários, concentração, ataques de monstro, etc.
    """
    sheet = {
        "classe": "guerreiro" if grupo else "npc", "raca": "humano",
        "nivel": nivel, "xp": 0, "xp_proximo": 900,
        "forca": forca, "destreza": destreza, "constituicao": constituicao,
        "inteligencia": inteligencia, "sabedoria": sabedoria, "carisma": carisma,
        "vida_atual": vida, "vida_max": vida_max if vida_max is not None else vida,
        "mana_atual": mana, "mana_max": mana, "ca": ca,
        "proficiencia": 2, "hit_die": 10, "ouro": 0, "prata": 0, "cobre": 0,
        "equipamentos": {"armadura": None, "escudo": None,
                         "arma_principal": arma, "amuleto": None},
        "condicoes": [], "death_saves_sucessos": 0, "death_saves_falhas": 0,
        "vida_temp": 0, "concentracao": None,
        "resistencias": [], "imunidades": [], "vulnerabilidades": [],
    }
    sheet.update(extras)
    return {
        "name": nome, "status": "vivo" if grupo else "inimigo",
        "party_member": grupo, "description": "", "traits": "", "notes": "",
        "habilidades": habilidades or [], "inventario": [], "sheet": sheet,
    }


@pytest.fixture
def campanha():
    """Campanha zerada, com combat_state íntegro. Devolve o dict da campanha."""
    from rpg import memory
    memory.campaign["characters"] = {}
    memory.campaign["party"] = []
    memory.campaign["protagonist"] = ""
    # GÊNERO E REGRAS, pelos padrões de memory._defaults().
    #
    # Sem isto, um arquivo que ligasse o romance deixava `campaign_type` em
    # "romance" para todos os arquivos que rodassem depois dele no mesmo
    # processo — e como o gênero muda o que a ficha mostra (a atitude some no
    # romance), a falha saía num teste de fantasia que não tinha nada a ver.
    # Em série a ordem era estável e ninguém via; com os arquivos em paralelo,
    # a vizinhança mudou e o problema apareceu, intermitente.
    padroes = memory._defaults()
    # Marcas internas de turno (`_sem_fechamento`, `_ultimo_turno`...) também
    # vazavam: um arquivo deixava "_sem_fechamento" e o teste de pendências de
    # outro, no mesmo processo, via a cobrança de um registro que não faltou.
    for _k in [k for k in memory.campaign if str(k).startswith("_")]:
        memory.campaign.pop(_k, None)
    memory.campaign["campaign_type"] = padroes["campaign_type"]
    memory.campaign["dnd_mode"] = padroes["dnd_mode"]
    # O modo de combate também: um teste no modo narrado deixava o seguinte
    # esperando o dado do jogador onde a tela tática rola sozinha.
    memory.campaign.pop("combat_mode", None)
    memory.campaign["combat_state"] = {
        "is_active": False, "initiative_order": [], "current_turn_index": 0,
        "round": 1, "turn_resolved": False, "npc_strategies": {},
        "turn_auto_advanced": False, "turn_token": 0, "log": [], "result": None,
        "turn_economy": {"acao_usada": False, "bonus_usada": False,
                         "movimento_usado": False},
    }
    # Estado de mundo da onda 4. Sem zerar aqui, uma missão criada num teste
    # aparecia no seguinte — e a falha saía no teste errado, longe da causa.
    memory.campaign["quests"] = {}
    memory.campaign["rapida"] = {}       # a missão rápida trava o livro de missões
    memory.campaign["lojas"]  = {}
    # Locais e local atual também: um local salvo num teste aparecia como
    # lugar "dentro" de outro no teste seguinte.
    memory.campaign["locations"] = {}
    memory.campaign["current_location"] = ""
    # Eventos pela mesma razão: agora que a ficha do local e a do personagem
    # mostram o que aconteceu, um save_event de um teste aparecia na ficha do
    # teste seguinte.
    memory.campaign["events"] = []
    memory.campaign.pop("negocios", None)
    # Encantos também: o orc enfeitiçado num teste chegava enfeitiçado no seguinte.
    memory.campaign.pop("encantos", None)
    memory.campaign.pop("relogio", None)
    memory.campaign.pop("descanso_proposto", None)
    memory.campaign.pop("saque_proposto", None)
    memory.campaign.pop("descansos_oferecidos", None)
    return memory.campaign


@pytest.fixture
def povoar(campanha):
    """Insere personagens na campanha e devolve o dict deles por nome."""
    from rpg import memory

    def _povoar(*chars):
        criados = {}
        for ch in chars:
            memory.campaign["characters"][memory.char_key(ch["name"])] = ch
            if ch.get("party_member"):
                memory.campaign["party"].append(
                    {"name": ch["name"], "role": "", "notes": ""})
            criados[ch["name"]] = ch
        return criados

    return _povoar


def iniciar_combate(ordem, indice=0, rodada=1):
    """Liga o combate com a ordem de iniciativa dada."""
    from rpg import memory
    cs = memory.campaign["combat_state"]
    cs.update({"is_active": True, "initiative_order": list(ordem),
               "current_turn_index": indice, "round": rodada,
               "turn_resolved": False, "turn_auto_advanced": False})
    return cs


# ---------------------------------------------------------------------------
# Ponte para as suítes legadas
# ---------------------------------------------------------------------------

_legacy_cache: list[dict] | None = None


def _run_legacy_suite() -> list[dict]:
    """
    Roda tests.py uma vez (em subprocesso, para não contaminar o pytest com o
    módulo `memory` falso que ele instala) e devolve a lista de checks.
    """
    global _legacy_cache
    if _legacy_cache is not None:
        return _legacy_cache

    saida = ROOT / ".pytest_cache" / "legacy_results.json"
    saida.parent.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}

    try:
        proc = subprocess.run(
            [sys.executable, str(LEGACY / "tests.py"), f"--json={saida}"],
            cwd=ROOT, capture_output=True, text=True, timeout=600, env=env,
        )
    except Exception as exc:                                   # pragma: no cover
        _legacy_cache = [{
            "section": "harness", "label": f"tests.py não executou: {exc}",
            "passed": False, "got": "", "expected": "",
        }]
        return _legacy_cache

    try:
        _legacy_cache = json.loads(saida.read_text(encoding="utf-8"))
    except Exception:
        cauda = (proc.stdout or "")[-2000:] + (proc.stderr or "")[-2000:]
        _legacy_cache = [{
            "section": "harness",
            "label": f"tests.py não produziu resultados (exit {proc.returncode})",
            "passed": False, "got": cauda, "expected": "JSON de resultados",
        }]
    return _legacy_cache


def _id_do_check(c: dict) -> str:
    """Id legível e estável para o caso de teste."""
    secao = (c.get("section") or "geral").split("—")[0].strip().replace(" ", "_")
    rotulo = (c.get("label") or "check")[:70].replace(" ", "_")
    return f"{secao}::{rotulo}"


def pytest_generate_tests(metafunc):
    if "legacy_check" in metafunc.fixturenames:
        checks = _run_legacy_suite()
        metafunc.parametrize(
            "legacy_check", checks, ids=[_id_do_check(c) for c in checks],
        )


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "slow: teste demorado (fuzzer); pule com -m 'not slow'",
    )
    config.addinivalue_line(
        "markers", "navegador_daqui: lê um arquivo que o navegador baixou",
    )

