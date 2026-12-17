"""
test_mundo_pelo_modelo_melhor.py

A caixa "Usar um modelo melhor para criar o mundo" do assistente: com ela
marcada, a rota de "Gerar com IA" tenta o Gemini 4 Hydrogen e, se ele não
gerar, cria o mundo com o modelo escolhido e avisa o jogador.

O que isto cobre:
  • sem a caixa, nada muda: só o modelo escolhido é chamado;
  • com a caixa, o mundo vem do Hydrogen e o modelo escolhido nem é chamado;
  • "503 alta demanda" (visto duas vezes no teste real) é tentado de novo
    depois de esperas curtas, e esgotadas as tentativas o mundo sai pelo
    modelo de sempre, com a nota explicando;
  • cota esgotada e falta de acesso não são repetidas: repetir só atrasaria;
  • resposta do Hydrogen que não é JSON aproveitável também cai no de sempre;
  • o prazo do modelo melhor não deixa o pedido passar do limite do gunicorn.
"""
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent

LORE = {
    "story_summary": "Porto-Bruma perde pescadores.",
    "current_scene": "O cais, diante de um barco vazio.",
    "current_location": "Porto-Bruma",
    "locations": [{"name": "Porto-Bruma", "description": "Vila.", "details": "", "notes": "", "dentro_de": ""}],
    "events": [],
    "characters": [{"name": "Irmã Morwen", "description": "Guardiã do farol.", "traits": "", "notes": "",
                    "role": "", "tipo": "aliado", "classe": "npc", "raca": "priest", "local": "Porto-Bruma"}],
}
TXT = json.dumps(LORE, ensure_ascii=False)
HYDROGEN = "gemini-4-hydrogen"
ESCOLHIDO = "gemini-3.5-flash-lite"

SOBRECARGA = ("503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently "
              "experiencing high demand.', 'status': 'UNAVAILABLE'}}")
COTA = ("429 RESOURCE_EXHAUSTED. Quota exceeded for metric: generate_content_free_tier_requests, "
        "limit: 20, model: gemini-4-hydrogen")
SEM_ACESSO = "404 NOT_FOUND. models/gemini-4-hydrogen is not found for API version v1beta"


@pytest.fixture
def rota(monkeypatch):
    sys.path.insert(0, str(RAIZ / "scripts"))
    import capturar_telas as cap
    import server
    from google import genai

    # O que cada modelo faz, na ordem das chamadas: um texto para devolver ou
    # uma exceção para levantar. A última entrada se repete.
    roteiro = {HYDROGEN: [TXT], ESCOLHIDO: [TXT]}
    chamadas = []
    esperas = []

    class _Resp:
        def __init__(self, texto):
            self.text = texto

    class _Modelos:
        def generate_content(self, model, contents, **kw):
            n = sum(1 for m in chamadas if m == model)
            chamadas.append(model)
            passos = roteiro[model]
            passo = passos[min(n, len(passos) - 1)]
            if isinstance(passo, Exception):
                raise passo
            return _Resp(passo)

    class _Cliente:
        def __init__(self, api_key=None):
            self.models = _Modelos()

    cap._instalar_dubles({"name": "Base"}, "Base")
    monkeypatch.setattr(genai, "Client", _Cliente)
    # Relógio de mentira: dormir não demora, mas o tempo passa para o prazo.
    relogio = [0.0]

    def dormir(s):
        esperas.append(s)
        relogio[0] += s

    monkeypatch.setattr(server.time, "sleep", dormir)
    monkeypatch.setattr(server.time, "monotonic", lambda: relogio[0])
    server._rate_buckets.clear()
    cliente = server.app.test_client()

    def gerar(**extra):
        corpo = {"prompt": "Barcos voltam vazios", "model": ESCOLHIDO, "campaign_type": "fantasia",
                 "dnd_mode": True, "google_api_key": "chave-de-teste", **extra}
        r = cliente.post("/api/campaigns/generate-lore", json=corpo,
                         headers={"Authorization": f"Bearer {cap.TOKEN}"})
        return r.status_code, r.get_json()

    try:
        yield gerar, roteiro, chamadas, esperas
    finally:
        cap._remover_dubles()


def test_sem_a_caixa_so_o_modelo_escolhido_e_chamado(rota):
    gerar, _, chamadas, _ = rota
    status, corpo = gerar()
    assert status == 200 and corpo["ok"]
    assert chamadas == [ESCOLHIDO]
    assert corpo["modelo_usado"] == ESCOLHIDO
    assert "aviso" not in corpo


def test_com_a_caixa_o_mundo_vem_do_hydrogen(rota):
    gerar, _, chamadas, esperas = rota
    status, corpo = gerar(modelo_melhor=True)
    assert status == 200 and corpo["ok"]
    assert chamadas == [HYDROGEN]
    assert corpo["modelo_usado"] == HYDROGEN
    assert corpo["lore"]["characters"][0]["name"] == "Irmã Morwen"
    assert "aviso" not in corpo and esperas == []


def test_sobrecarga_passageira_espera_e_tenta_de_novo(rota):
    gerar, roteiro, chamadas, esperas = rota
    roteiro[HYDROGEN] = [Exception(SOBRECARGA), Exception(SOBRECARGA), TXT]
    status, corpo = gerar(modelo_melhor=True)
    assert status == 200 and corpo["modelo_usado"] == HYDROGEN
    assert chamadas == [HYDROGEN] * 3
    assert esperas == [5, 10]


def test_sobrecarga_que_nao_passa_cai_no_modelo_de_sempre_e_avisa(rota):
    gerar, roteiro, chamadas, esperas = rota
    roteiro[HYDROGEN] = [Exception(SOBRECARGA)]
    status, corpo = gerar(modelo_melhor=True)
    assert status == 200 and corpo["ok"]
    assert chamadas == [HYDROGEN] * 4 + [ESCOLHIDO]
    assert esperas == [5, 10, 20]
    assert corpo["modelo_usado"] == ESCOLHIDO
    assert corpo["aviso"] == ("Nota: o modelo melhor estava sobrecarregado; "
                              "o mundo foi criado com o modelo de sempre.")


@pytest.mark.parametrize("erro, motivo", [
    (COTA, "a cota do modelo melhor acabou por hoje"),
    (SEM_ACESSO, "a sua chave não tem acesso ao modelo melhor"),
])
def test_cota_e_acesso_nao_sao_repetidos(rota, erro, motivo):
    gerar, roteiro, chamadas, esperas = rota
    roteiro[HYDROGEN] = [Exception(erro)]
    status, corpo = gerar(modelo_melhor=True)
    assert status == 200
    assert chamadas == [HYDROGEN, ESCOLHIDO]
    assert esperas == []
    assert corpo["aviso"].startswith(f"Nota: {motivo};")


def test_resposta_nao_aproveitavel_do_hydrogen_cai_no_de_sempre(rota):
    gerar, roteiro, chamadas, _ = rota
    roteiro[HYDROGEN] = ['{"story_summary": "cortado no meio']
    status, corpo = gerar(modelo_melhor=True)
    assert status == 200
    assert chamadas == [HYDROGEN, ESCOLHIDO]
    assert corpo["modelo_usado"] == ESCOLHIDO
    assert "resposta incompleta" in corpo["aviso"]


def test_o_prazo_corta_as_esperas(rota, monkeypatch):
    """Com o prazo quase vencido, não espera mais: cai logo no de sempre."""
    import server
    gerar, roteiro, chamadas, esperas = rota
    roteiro[HYDROGEN] = [Exception(SOBRECARGA)]
    monkeypatch.setattr(server, "PRAZO_DO_MODELO_DO_MUNDO", 12)
    status, corpo = gerar(modelo_melhor=True)
    assert status == 200
    assert esperas == [5]                  # a segunda espera (10) passaria dos 12 s
    assert chamadas == [HYDROGEN, HYDROGEN, ESCOLHIDO]
    assert "sobrecarregado" in corpo["aviso"]


def test_as_esperas_cabem_no_limite_do_gunicorn():
    """O pior caso do modelo melhor, mais o de sempre, tem que caber nos 120 s."""
    import server
    assert sum(server.ESPERAS_DO_MODELO_DO_MUNDO) <= server.PRAZO_DO_MODELO_DO_MUNDO <= 60
    render = (RAIZ / "render.yaml").read_text(encoding="utf-8")
    assert "--timeout 120" in render
