"""
test_mochila_navegador.py

`test_mochila.py` prova as regras de equipamento no motor. Isto aqui prova o
que só o navegador vê: que a Mochila abre pelo atalho do cartão (e não
sozinha), que o botão de vestir mostra a prévia de CA e a CA do cabeçalho
muda de verdade, que tirar e largar liberam o slot, que identificar some com
o botão, e que com a Mochila aberta nenhuma outra tela se empilha por cima.

Depende do Playwright, que não está em requirements-dev.txt. Sem ele o arquivo
é pulado:

    pip install playwright && playwright install chromium
"""
import copy
import json
import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent

pytest.importorskip("playwright.sync_api",
                    reason="Playwright não instalado — veja o docstring")

sys.path.insert(0, str(RAIZ / "scripts"))

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def app_no_ar():
    import capturar_telas as cap

    campanha = json.loads((RAIZ / "scripts" / "temp.json").read_text(encoding="utf-8"))
    nome = campanha.get("name") or "Crônicas de Oakhaven"
    campanha["name"] = nome
    url, parar = cap._subir_servidor(campanha, nome)
    try:
        yield url, nome, cap
    finally:
        parar()


def _semear(url, estado):
    import requests
    requests.post(f"{url}/__estado", json=estado, timeout=10)


@pytest.fixture
def navegador(app_no_ar):
    from playwright.sync_api import sync_playwright

    url, nome, cap = app_no_ar
    with sync_playwright() as pw:
        nav = pw.chromium.launch()

        def abrir(estado, viewport=None, abrir_mochila=True):
            _semear(url, estado)
            ctx = nav.new_context(viewport=viewport or {"width": 1440, "height": 980})
            ctx.add_init_script(cap._script_de_semente(
                nome, "pergaminho", cap.HISTORICO, limpar_memoria_de_telas=False))
            pg = ctx.new_page()
            erros = []
            pg.on("pageerror", lambda e: erros.append(str(e)))
            pg.on("console", lambda m: erros.append(m.text) if m.type == "error" else None)
            pg.goto(f"{url}/game.html", wait_until="networkidle")
            cap._sanear(pg)
            pg.wait_for_timeout(800)
            if abrir_mochila:
                pg.evaluate("window.Inventory._abrir('Stelar')")
                pg.wait_for_selector(".inv-item", timeout=10000)
            pg.url_base = url
            return pg, erros

        yield abrir
        nav.close()


@pytest.fixture
def pagina(navegador):
    import capturar_telas as cap
    return navegador(cap.MOCHILA)


def _item(nome):
    return f".inv-item[data-nome='{nome}']"


def _slot(slot):
    return f".inv-slot[data-slot='{slot}']"


def _abrir_item(pg, nome):
    """Os botões e o texto de um item ficam no painel dele: é preciso escolhê-lo."""
    if not pg.locator(f"{_item(nome)}.inv-item-on").count():
        pg.click(f"{_item(nome)} .inv-item-frente")


def _clicar(pg, seletor, espera=900):
    dono = re.match(r"\.inv-item\[data-nome='([^']+)'\] ", seletor)
    if dono:
        _abrir_item(pg, dono[1])
    pg.click(seletor)
    pg.wait_for_timeout(espera)


def _ca(pg):
    return int(pg.inner_text("#inv-ca-num"))


def _estado(pg, nome="Stelar"):
    return pg.evaluate(
        "async (n) => (await (await authFetch((window.API || '') + "
        "'/api/inventory/state?personagem=' + encodeURIComponent(n))).json())", nome)


# ---- abrir -----------------------------------------------------------------

def test_nao_abre_sozinha(navegador):
    import capturar_telas as cap
    pg, _ = navegador(cap.MOCHILA, abrir_mochila=False)
    pg.wait_for_timeout(800)
    assert not pg.is_visible("#inventory-overlay")


def test_atalho_da_visao_geral_abre_sem_o_modal(navegador):
    import capturar_telas as cap
    pg, _ = navegador(cap.MOCHILA, abrir_mochila=False)
    _clicar(pg, "#sb-atalho-grupo", 400)
    atalho = "#grupo-overlay .grp-cartao[data-nome='Stelar'] button:has-text('Mochila')"
    pg.wait_for_selector(atalho, state="visible", timeout=5000)
    _clicar(pg, atalho, 1000)
    assert pg.is_visible("#inventory-overlay")
    assert "Stelar" in pg.inner_text(".inv-title")
    assert not pg.is_visible("#edit-overlay"), "o clique abriu também o modal de edição"


# ---- vestir e tirar --------------------------------------------------------

def test_botao_mostra_a_previa_de_ca(pagina):
    pg, _ = pagina
    botao = f"{_item('Cota de Malha')} .inv-btn-equipar[data-slot='armadura']"
    assert "CA 14 → 16" in pg.inner_text(botao)


def test_vestir_a_cota_troca_a_armadura_e_sobe_a_ca(pagina):
    pg, _ = pagina
    assert _ca(pg) == 14
    _clicar(pg, f"{_item('Cota de Malha')} .inv-btn-equipar[data-slot='armadura']")

    assert _ca(pg) == 16
    assert "Cota de Malha" in pg.inner_text(_slot("armadura"))
    assert "CA: 14 → 16" in pg.inner_text("#inv-msg")
    armadura = next(e for e in _estado(pg)["personagem"]["equipados"] if e["slot"] == "armadura")
    assert armadura["item"] == "Cota de Malha", "a tela mudou e a ficha não"
    # O camisão voltou para a mochila e ganhou o botão de vestir de novo.
    _abrir_item(pg, "Camisão de Malha")
    assert pg.is_visible(f"{_item('Camisão de Malha')} .inv-btn-equipar[data-slot='armadura']")


def test_tirar_a_armadura(pagina):
    pg, _ = pagina
    _clicar(pg, f"{_slot('armadura')} .inv-btn-tirar")
    assert _ca(pg) == 11          # 10 + DES 12
    assert "vazio" in pg.inner_text(_slot("armadura"))


def test_escudo_soma_dois(pagina):
    pg, _ = pagina
    _clicar(pg, f"{_item('Escudo')} .inv-btn-equipar[data-slot='escudo']")
    assert _ca(pg) == 16


def test_adaga_unica_nao_oferece_a_segunda_mao(pagina):
    pg, _ = pagina
    _clicar(pg, f"{_item('Adaga')} .inv-btn-equipar[data-slot='arma_secundaria']")
    assert "Adaga" in pg.inner_text(_slot("arma_secundaria"))
    assert pg.locator(f"{_item('Adaga')} .inv-btn-equipar").count() == 0, \
        "uma adaga só e o botão de pô-la na outra mão continua lá"


# ---- largar e identificar --------------------------------------------------

def test_largar_a_espada_empunhada_esvazia_a_mao(pagina):
    pg, _ = pagina
    _clicar(pg, f"{_item('Espada Longa')} .inv-btn-largar")
    assert "vazio" in pg.inner_text(_slot("arma_principal"))
    assert pg.locator(_item("Espada Longa")).count() == 0


def test_largar_uma_tocha_de_cinco(pagina):
    pg, _ = pagina
    _clicar(pg, f"{_item('Tocha')} .inv-btn-largar")
    assert "×4" in pg.inner_text(f"{_item('Tocha')} .inv-item-nome")


def _identificar_devagar(monkeypatch, atraso):
    """O servidor roda neste processo: atrasar identify_item aqui atrasa a tela."""
    import time
    from rpg import tools_dnd as td
    real = td.identify_item

    def devagar(*a, **k):
        time.sleep(atraso)
        return real(*a, **k)

    monkeypatch.setattr(td, "identify_item", devagar)


def test_identificar_mostra_que_esta_consultando(pagina, monkeypatch):
    """O defeito relatado: o clique não dava sinal nenhum até a resposta."""
    _identificar_devagar(monkeypatch, 0.6)
    pg, _ = pagina
    botao = f"{_item('Manto Élfico')} .inv-btn-identificar"
    _abrir_item(pg, "Manto Élfico")

    pg.click(botao)

    pg.wait_for_selector(f"{botao}.inv-btn-consultando", timeout=2000)
    assert "Consultando" in pg.inner_text(botao)
    assert "Consultando o SRD" in pg.inner_text("#inv-msg")
    assert pg.is_disabled(f"{_item('Tocha')} .inv-btn-largar"), "os outros botões seguiam clicáveis"
    pg.wait_for_selector(botao, state="detached", timeout=15000)
    assert pg.is_enabled(f"{_item('Tocha')} .inv-btn-largar")


def test_identificar_diz_o_que_achou_e_quanto_custou(pagina):
    pg, _ = pagina

    _clicar(pg, f"{_item('Manto Élfico')} .inv-btn-identificar", 1200)

    assert pg.locator(f"{_item('Manto Élfico')} .inv-btn-identificar").count() == 0
    assert "a identificar" not in pg.inner_text(_item("Manto Élfico"))
    msg = pg.inner_text("#inv-msg")
    # Estudar o item é uma hora no relógio, e a mensagem diz isso.
    assert "Stelar estudou o item por uma hora." in msg
    assert "Manto Élfico está no SRD" in msg
    assert "item maravilhoso, incomum, requer sintonização" in msg
    assert "inv-msg-erro" not in (pg.get_attribute("#inv-msg", "class") or "")


def test_identificar_fora_do_srd_marca_como_proprio(pagina, monkeypatch):
    from rpg import tools_dnd as td
    monkeypatch.setattr(td, "_item_magico_do_srd", lambda nome: None)
    pg, _ = pagina
    _clicar(pg, f"{_item('Manto Élfico')} .inv-btn-identificar", 1200)
    assert pg.locator(f"{_item('Manto Élfico')} .inv-btn-identificar").count() == 0
    assert "próprio da campanha" in pg.inner_text(_item("Manto Élfico"))
    assert "não está no SRD" in pg.inner_text("#inv-msg")


def test_item_comum_nao_tem_identificar(pagina):
    pg, _ = pagina
    assert pg.locator(f"{_item('Corda de Cânhamo')} .inv-btn-identificar").count() == 0


# ---- usar fora do combate ----------------------------------------------------

def _mochila_com_consumiveis():
    import copy
    import capturar_telas as cap
    estado = copy.deepcopy(cap.MOCHILA)
    estado["characters"]["stelar"]["inventario"] += [
        {"nome": "Frasco de Ácido", "qtd": 1, "descricao": ""},
        {"nome": "Poção do Lago Escuro", "qtd": 1, "descricao": ""},
    ]
    estado["characters"]["helena"] = {"sheet": {"vida_atual": 5}, "status": "vivo"}
    estado["combat_state"] = {"is_active": False, "initiative_order": []}
    return estado


def test_pocao_tem_beber_e_dar_a_cada_um_do_grupo(navegador):
    pg, _ = navegador(_mochila_com_consumiveis())
    _abrir_item(pg, "Poção de Cura")
    acoes = pg.inner_text(f"{_item('Poção de Cura')} .inv-item-acoes")
    assert "Beber" in acoes and "Dar a Helena" in acoes and "Dar a Natasha" in acoes


def test_dar_a_pocao_cura_quem_recebe_e_gasta_uma(navegador):
    pg, erros = navegador(_mochila_com_consumiveis())
    _clicar(pg, f"{_item('Poção de Cura')} .inv-btn-dar:has-text('Helena')", 1200)

    assert "Stelar deu a Helena Poção de Cura" in pg.inner_text("#inv-msg")
    assert "×" not in pg.inner_text(f"{_item('Poção de Cura')} .inv-item-nome"), "a poção não foi gasta"
    helena = pg.evaluate(
        "async () => (await (await authFetch((window.API || '') + "
        "'/api/heroes/sheet?personagem=Helena')).json()).personagem")
    assert helena["vida"]["atual"] > 5
    assert not erros, erros[:3]


def test_o_que_nao_da_para_usar_fica_travado_com_o_motivo_escrito(navegador):
    pg, _ = navegador(_mochila_com_consumiveis())
    acido = _item("Frasco de Ácido")
    _abrir_item(pg, "Frasco de Ácido")
    assert pg.is_disabled(f"{acido} .inv-btn-usar")
    assert "só em combate" in pg.inner_text(f"{acido} .inv-uso-motivo")
    _abrir_item(pg, "Poção do Lago Escuro")
    assert "mestre" in pg.inner_text(f"{_item('Poção do Lago Escuro')} .inv-uso-motivo")
    # Outra ação na tela reabilita os botões ao terminar; o travado não pode voltar.
    _clicar(pg, f"{_item('Tocha')} .inv-btn-largar")
    assert pg.is_disabled(f"{acido} .inv-btn-usar"), "o botão travado voltou a funcionar"


def test_em_combate_a_mochila_manda_para_a_tela_tatica(navegador):
    estado = _mochila_com_consumiveis()
    estado["combat_state"] = {"is_active": True, "initiative_order": ["Stelar"],
                              "current_turn_index": 0, "round": 1}
    pg, _ = navegador(estado)
    pocao = _item("Poção de Cura")
    _abrir_item(pg, "Poção de Cura")
    assert pg.is_disabled(f"{pocao} .inv-btn-usar")
    assert "tela tática" in pg.inner_text(f"{pocao} .inv-uso-motivo")


# ---- carga, grupo, outras telas --------------------------------------------

def test_no_corpo_mostra_os_doze_espacos(navegador):
    """Os de item mágico (anel, capa, botas...) aparecem vazios também."""
    import capturar_telas as cap
    pg, erros = navegador(cap.MOCHILA_MAGICA)
    assert pg.locator("#inv-slots .inv-slot").count() == 12
    assert "Anel de Proteção" in pg.inner_text("#inv-slots .inv-slot[data-slot='anel_1']")
    assert "vazio" in pg.inner_text("#inv-slots .inv-slot[data-slot='botas']")
    assert not erros, erros[:3]


def test_a_ficha_do_heroi_mostra_os_doze_espacos(navegador):
    import capturar_telas as cap
    pg, erros = navegador(cap.MOCHILA_MAGICA, abrir_mochila=False)
    pg.evaluate("() => window.Herois._abrir('Stelar')")
    pg.wait_for_selector("#hro-equipamento .hro-slot", timeout=5000)
    assert pg.locator("#hro-equipamento .hro-slot").count() == 12
    texto = pg.inner_text("#hro-equipamento").lower()      # o rótulo sai em versal
    assert "anel de proteção" in texto and "cintura" in texto
    assert not erros, erros[:3]


def test_sobrecarregada_pinta_a_barra(navegador):
    import capturar_telas as cap
    pg, _ = navegador(cap.MOCHILA_PESADA)
    assert pg.is_visible(".inv-carga-cheia")
    # FOR 8 com a cota: acima de 2/3. A chave do motor não vaza para a tela.
    topo = pg.inner_text(".inv-carga-topo")
    assert "muito sobrecarregado" in topo and "_" not in topo


def test_trocar_de_personagem(pagina):
    pg, _ = pagina
    pg.click(".inv-quem-sel[data-nome='Helena']")
    pg.wait_for_timeout(900)
    assert "Helena" in pg.inner_text(".inv-title")


def test_com_a_mochila_aberta_o_descanso_espera(pagina):
    """Nenhuma tela se empilha sobre outra aberta — a Mochila entrou na lista."""
    pg, _ = pagina
    import capturar_telas as cap
    _semear(pg.url_base, cap.DESCANSO_CURTO)
    pg.evaluate("window.sincronizarTelas()")
    pg.wait_for_timeout(1200)
    assert not pg.is_visible("#rest-overlay"), "o descanso abriu por cima da Mochila"

    _clicar(pg, ".inv-close", 300)
    pg.wait_for_selector("#rest-overlay:not(.hidden)", timeout=5000)


def test_sem_erro_no_console(pagina):
    pg, erros = pagina
    _clicar(pg, f"{_item('Escudo')} .inv-btn-equipar[data-slot='escudo']")
    _clicar(pg, f"{_slot('escudo')} .inv-btn-tirar")
    _clicar(pg, f"{_item('Tocha')} .inv-btn-largar")
    pg.click(".inv-quem-sel[data-nome='Helena']")
    pg.wait_for_timeout(700)
    assert not erros, f"erros no console: {erros[:3]}"


def test_mobile_fechar_fica_na_tela(navegador):
    import capturar_telas as cap
    pg, _ = navegador(cap.MOCHILA, viewport={"width": 375, "height": 812})
    caixa = pg.locator(".inv-close").bounding_box()
    assert caixa and caixa["y"] >= 0 and caixa["y"] + caixa["height"] <= pg.evaluate("window.innerHeight")


# ---- sintonia --------------------------------------------------------------

def test_sintonizar_marca_o_item_e_conta_a_vaga(pagina):
    pg, _ = pagina
    manto = _item('Manto Élfico')
    _abrir_item(pg, 'Manto Élfico')
    assert 'pede sintonia' in pg.inner_text(manto)
    # Os doze espaços aparecem, os de item mágico vazios também.
    assert pg.locator(_slot('botas')).count() == 1 and pg.locator(_slot('armadura')).count() == 1
    assert "cabe aqui" in pg.inner_text(_slot('capa'))     # o espaço do item escolhido
    assert "vazio" in pg.inner_text(_slot('botas'))
    _clicar(pg, f"{manto} .inv-btn-sintonizar", 1200)
    assert 'sintonizado' in pg.inner_text(manto)
    assert pg.locator(f"{manto} .inv-btn-dessintonizar").count() == 1
    assert 'Sintonia: 1/3' in pg.inner_text('#inv-sintonia')
    # Sintonizar identifica: o efeito aparece no cartão.
    assert 'Vantagem em Furtividade.' in pg.inner_text(manto)


def test_desfazer_a_sintonia(pagina):
    pg, _ = pagina
    manto = _item('Manto Élfico')
    _clicar(pg, f"{manto} .inv-btn-sintonizar", 1200)
    _clicar(pg, f"{manto} .inv-btn-dessintonizar", 1000)
    assert 'pede sintonia' in pg.inner_text(manto)
    assert 'Sintonia: 0/3' in pg.inner_text('#inv-sintonia')


# ---- dar a… ----------------------------------------------------------------

def test_dar_a_tocha_a_alguem_do_grupo(pagina):
    pg, _ = pagina
    sel = f"{_item('Tocha')} .inv-dar"
    _abrir_item(pg, 'Tocha')
    quem = pg.eval_on_selector(sel, "s => s.options[1].value")
    pg.select_option(sel, quem)
    pg.wait_for_timeout(1000)
    assert f'deu 1x Tocha a {quem}' in pg.inner_text('#inv-msg')
    assert '×4' in pg.inner_text(f"{_item('Tocha')} .inv-item-nome")


# ---- bolsa de contenção ----------------------------------------------------

def test_guardar_na_bolsa_tira_o_peso(navegador):
    import copy
    import capturar_telas as cap
    estado = copy.deepcopy(cap.MOCHILA)
    estado["characters"]["stelar"]["inventario"].append(
        {"nome": "Bolsa de Contenção", "qtd": 1, "descricao": ""})
    pg, _ = navegador(estado)
    cota = _item('Cota de Malha')
    _abrir_item(pg, 'Cota de Malha')
    assert pg.is_visible(f"{cota} .inv-btn-guardar")
    _clicar(pg, f"{cota} .inv-btn-guardar", 1000)
    assert 'deixa de pesar' in pg.inner_text('#inv-msg')
    assert 'na Bolsa de Contenção' in pg.inner_text(cota)
    assert pg.is_visible(f"{cota} .inv-btn-tirar-bolsa")


# ── Os poderes dos itens (rpg/itens_em_uso.py) ────────────────────────────

def _com_itens(*itens, sintonizados=(), viewport=None):
    import capturar_telas as cap
    estado = copy.deepcopy(cap.MOCHILA)
    stelar = estado["characters"]["stelar"]
    stelar["inventario"] = [{"nome": n, "qtd": 1, "descricao": "", "identificado": True} for n in itens]
    stelar.setdefault("sheet", {})["sintonizados"] = list(sintonizados)
    estado["combat_state"] = {"is_active": False, "initiative_order": []}
    return estado


def test_poder_de_cena_vai_escrito_para_a_conversa(navegador):
    pg, erros = navegador(_com_itens("Cubo de Força", sintonizados=["Cubo de Força"]))
    _abrir_item(pg, "Cubo de Força")
    poder = pg.locator(f"{_item('Cubo de Força')} .inv-poder", has_text="Barreira contra Magia")
    assert "na cena" in poder.inner_text()
    poder.click()
    pg.wait_for_selector("#inventory-overlay.hidden", state="attached", timeout=5000)
    assert pg.input_value("#chat-input") == "Stelar usa Cubo de Força: barreira contra magia."
    assert not erros, erros


def test_poder_que_o_motor_resolve_age_na_mochila(navegador):
    pg, erros = navegador(_com_itens("Unguento Restaurador"))
    _abrir_item(pg, "Unguento Restaurador")
    poderes = pg.locator(f"{_item('Unguento Restaurador')} .inv-poder:not(.inv-btn-cena):not(:disabled)")
    assert poderes.count()
    poderes.first.click()
    pg.wait_for_function("document.getElementById('inv-msg').textContent.trim() !== ''", timeout=5000)
    msg = pg.inner_text("#inv-msg")
    assert "Unguento" in msg and not msg.startswith(("Erro:", "Aviso:")), msg
    assert pg.input_value("#chat-input") == ""
    assert not erros, erros


def test_sem_sintonia_o_poder_aparece_travado_e_diz_por_que(navegador):
    pg, _ = navegador(_com_itens("Cubo de Força"))
    _abrir_item(pg, "Cubo de Força")
    caixa = pg.locator(f"{_item('Cubo de Força')} .inv-poderes")
    assert caixa.locator(".inv-poder").count() == caixa.locator(".inv-poder:disabled").count() > 0
    assert "sintonizado" in caixa.inner_text()


def test_no_celular_os_poderes_cabem_na_largura(navegador):
    pg, _ = navegador(_com_itens("Cajado do Mago", sintonizados=["Cajado do Mago"]),
                      viewport={"width": 360, "height": 723})
    _abrir_item(pg, "Cajado do Mago")
    fora = pg.evaluate("""[...document.querySelectorAll('.inv-item-on .inv-poder')].filter(b => {
        const r = b.getBoundingClientRect(); return r.left < 0 || r.right > innerWidth || r.height < 40; }).length""")
    assert pg.locator(".inv-item-on .inv-poder").count() > 5 and fora == 0
