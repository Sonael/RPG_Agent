"""
test_cota_dos_modelos.py

A lista de modelos do menu (POST /api/gemini/models, rpg/modelos.py): os IDs
vêm do Google, mas ele lista tudo o que tem, e só parte narra. A cota grátis
vem da tabela MODEL_LIMITS, porque a listagem não informa.

Defeitos que isto cobre:
  • o menu oferecia modelo de voz, de transcrição, de decisão, de robótica,
    apelido e modelo aposentado, porque o filtro só conhecia algumas palavras;
  • o Gemini 4 Hydrogen não estava na tabela e aparecia sem cota, num grupo
    "Outros modelos Google";
  • quem só tem a cota grátis escolhia um modelo pago sem saber.
"""
import io
import json
import re
import sys
import urllib.request
from pathlib import Path

import pytest

from rpg import modelos as catalogo

RAIZ = Path(__file__).resolve().parent.parent

# Os IDs das páginas models, pricing e deprecations do Google em 2026-12-22.
NARRAM = [
    "gemini-4-carbon", "gemini-4-neon", "gemini-4-hydrogen", "gemini-helium",
    "gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite",
    "gemini-3.1-pro-preview", "gemini-3-flash-preview", "gemini-2.5-flash-lite",
]
NAO_NARRAM = [
    # voz, tradução e transcrição
    "gemini-4-live", "gemini-4-live-translate", "gemini-live-1", "gemini-live-duplex-1", "gemini-3.8-live",
    "gemini-3.8-live-extended-thinking", "gemini-3.5-live-translate-preview", "gemini-3.1-flash-live-preview",
    "gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts", "gemini-3.1-flash-tts-preview",
    "gemini-2.5-pro-preview-tts", "gemini-2.5-flash-native-audio-preview-12-2025",
    "gemini-transcribe-1", "gemini-transcribe-live-1", "gemini-3.5-transcribe", "gemini-3.5-transcribe-live",
    # imagem, vídeo, música, mundo
    "gemini-3-pro-image", "gemini-3.1-flash-image", "gemini-3.1-flash-lite-image", "gemini-2.5-flash-image",
    "gemini-nano-banana-3", "gemini-nano-banana-2.1", "gemini-omni-1.2-flash", "lyria-4", "genie-4",
    # outros usos
    "gemini-decision-2", "gemini-embedding-2", "gemini-embedding-001", "gemini-robotics-er-2-preview",
    "gemini-2.5-computer-use-preview-10-2025", "gemini-3.1-pro-preview-customtools",
    # apelidos, cópias datadas e aposentados
    "gemini-flash-latest", "gemini-flash-lite-latest", "gemini-pro-latest", "gemini-2.0-flash-001",
    "gemini-2.5-flash-preview-09-2025", "gemini-4-argon", "gemini-3.7-flash", "gemini-3.5-flash",
    "gemini-2.5-pro", "gemini-2.5-flash", "gemini-2.0-flash", "gemini-3.1-flash-lite-preview",
    # não são Gemini
    "gemma-4-31b-it", "gemma-3-27b-it", "deepseek:deepseek-chat", "aqa", "",
]

LISTA_DO_GOOGLE = {"models": [
    {"name": f"models/{mid}", "displayName": mid.replace("-", " ").title(),
     "supportedGenerationMethods": ["generateContent", "countTokens"]}
    for mid in NAO_NARRAM + NARRAM[::-1]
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
        yield corpo["models"]
    finally:
        cap._remover_dubles()


def _um(modelos, mid):
    return next(m for m in modelos if m["id"] == mid)


def test_o_menu_so_recebe_quem_narra(modelos):
    assert sorted(m["id"] for m in modelos) == sorted(NARRAM)


def test_os_mais_novos_vem_primeiro_e_a_familia_nao_se_parte(modelos):
    familias = [m["familia"] for m in modelos]
    assert list(dict.fromkeys(familias)) == ["Google Gemini 4", "Google Gemini 3", "Google Gemini 2"]
    assert familias == sorted(familias, reverse=True)
    assert _um(modelos, "gemini-helium")["familia"] == "Google Gemini 4"        # o nome não traz a versão


def test_o_hydrogen_aparece_com_a_cota(modelos):
    h = _um(modelos, "gemini-4-hydrogen")
    assert (h["rpm"], h["rpd"], h["pago"]) == (5, 20, False)


def test_modelo_pago_vem_marcado_e_sem_numero(modelos):
    """O Neon não tem cota grátis: sem número, em vez de um palpite."""
    n = _um(modelos, "gemini-4-neon")
    assert n["rpm"] is None and n["rpd"] is None and n["pago"] is True
    assert {m["id"] for m in modelos if m["pago"]} == catalogo.SO_PAGOS


@pytest.mark.parametrize("novo", ["gemini-5-flash", "gemini-4.2-xenon", "gemini-3.9-flash-lite", "gemini-5-pro-preview"])
def test_modelo_de_texto_novo_entra_sozinho(novo):
    """A lista não pode voltar a envelhecer: a regra é a forma do nome."""
    assert catalogo.narra(novo)


def test_quem_nao_gera_texto_fica_fora_mesmo_com_nome_bom():
    assert catalogo.para_o_menu([{"name": "models/gemini-3.8-flash", "supportedGenerationMethods": ["countTokens"]}]) == []


def test_modelo_que_saiu_vai_para_um_que_existe():
    assert catalogo.narra(catalogo.PADRAO)
    assert all(catalogo.narra(novo) for novo in catalogo.APOSENTADOS.values())
    for antigo in ("deepseek:deepseek-reasoner", "ollama:llama3", "gemma-4-31b-it", "", None):
        assert catalogo.do_pedido(antigo) == catalogo.PADRAO
    assert catalogo.do_pedido("gemini-2.5-pro") == "gemini-3.8-flash"
    assert catalogo.do_pedido("gemini-helium") == "gemini-helium"


def test_a_tabela_so_tem_modelo_que_o_menu_mostra():
    import server
    assert server.MODELO_DO_MUNDO in catalogo.MODEL_LIMITS
    assert all(catalogo.narra(m) for m in catalogo.MODEL_LIMITS if m != "default")
    assert all(catalogo.narra(m) for m in catalogo.SO_PAGOS)


def test_a_lista_de_reserva_do_menu_nao_envelheceu():
    """Sem chave, o menu usa a lista do HTML. Ela já ofereceu modelo desligado."""
    html = (RAIZ / "static" / "menu.html").read_text(encoding="utf-8")
    ids = re.findall(r'<option value="([^"]+)"', html[html.index('id="model-select"'):html.index('id="modelos"')])
    assert catalogo.PADRAO in ids
    assert [i for i in ids if not catalogo.narra(i) or i in catalogo.SO_PAGOS] == []
