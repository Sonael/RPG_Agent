"""
test_cota_dos_modelos.py

A lista de modelos do menu (POST /api/gemini/models): os IDs vêm do Google,
mas a cota grátis (pedidos por minuto e por dia) vem da tabela MODEL_LIMITS,
porque a API de listagem não informa. Modelo fora da tabela aparece sem
números.

Defeito que isto cobre: o Gemini 4 Hydrogen, o modelo da caixa "modelo
melhor para criar o mundo", não estava na tabela. No menu de narrador ele
aparecia sem cota, num grupo "Outros modelos Google", e quem o escolhesse
para narrar não via que são uns 20 pedidos por dia (uns 6 turnos).
"""
import io
import json
import sys
import urllib.request
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent

LISTA_DO_GOOGLE = {"models": [
    {"name": "models/gemini-4-hydrogen", "displayName": "Gemini 4 Hydrogen",
     "supportedGenerationMethods": ["generateContent", "countTokens"]},
    {"name": "models/gemini-4-neon", "displayName": "Gemini 4 Neon",
     "supportedGenerationMethods": ["generateContent"]},
    {"name": "models/gemma-4-31b-it", "displayName": "Gemma 4 31B",
     "supportedGenerationMethods": ["generateContent"]},
]}


@pytest.fixture
def modelos(monkeypatch):
    sys.path.insert(0, str(RAIZ / "scripts"))
    import capturar_telas as cap
    import server

    class _Resposta(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(urllib.request, "urlopen",
                        lambda req, timeout=None: _Resposta(json.dumps(LISTA_DO_GOOGLE).encode()))
    cap._instalar_dubles({"name": "Base"}, "Base")
    server._rate_buckets.clear()
    try:
        r = server.app.test_client().post(
            "/api/gemini/models", json={"google_api_key": "chave-de-teste"},
            headers={"Authorization": f"Bearer {cap.TOKEN}"})
        corpo = r.get_json()
        assert corpo["ok"], corpo
        yield {m["id"]: m for m in corpo["models"]}
    finally:
        cap._remover_dubles()


def test_o_hydrogen_aparece_com_a_cota_e_no_grupo_do_gemini_4(modelos):
    h = modelos["gemini-4-hydrogen"]
    assert (h["rpm"], h["rpd"]) == (5, 20)
    assert h["familia"] == "Google Gemini 4"


def test_modelo_pago_fica_sem_numero_de_cota_gratis(modelos):
    """O Neon não tem cota grátis: sem número, em vez de um palpite."""
    n = modelos["gemini-4-neon"]
    assert n["rpm"] is None and n["rpd"] is None
    assert n["familia"] == "Google Gemini 4"


def test_o_modelo_do_mundo_esta_na_tabela():
    import server
    assert server.MODELO_DO_MUNDO in server.MODEL_LIMITS
