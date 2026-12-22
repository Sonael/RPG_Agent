"""
test_rapida.py

A missão rápida (rpg/rapida.py e as rotas /api/rapida/*): sortear, sortear de
novo, preparar, trocar o grupo, jogar por etapas, acabar, e voltar a jogar. O
modelo é simulado e o banco é um dicionário.

O que não pode acontecer:
  • o roteiro chegar ao jogador antes da hora (verdade, vilão, etapas);
  • a missão acabar porque o modelo achou que acabou, ou não acabar;
  • "Tentar de novo daqui" perder a campanha ou repetir a conversa do fim.
"""
import copy
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent

SORTEIO = {"missoes": [
    {"titulo": "O Farol que Acende Sozinho", "gancho": "Toda noite o farol brilha. Hoje faltou Tomé.", "perigo": "Médio"},
    {"titulo": "A Última Safra", "gancho": "O vinho faz dizer a verdade.", "perigo": "baixo"},
    {"titulo": "O Pedágio do Gigante", "gancho": "Um gigante cobra em memórias.", "perigo": "altíssimo"}]}
ROTEIRO = {
    "apresentacao": "Pedra Alta perde alguém por noite.", "objetivo": "Trazer Tomé de volta",
    "local": {"nome": "Pedra Alta", "descricao": "Vila de pescadores."}, "cena": "A maré começa a baixar.",
    "verdade": "O faroleiro troca vidas pela própria.",
    "antagonista": {"nome": "Anselmo", "quem_e": "o faroleiro", "quer": "não morrer"},
    "etapas": [
        {"titulo": "A vila", "lugar": "Pedra Alta", "objetivo": "Achar um jeito de atravessar", "acontece": "Ninguém ajuda.", "pista": "O barco do credor."},
        {"titulo": "A travessia", "lugar": "O istmo", "objetivo": "Entrar no farol antes da maré", "acontece": "A água sobe.", "pista": "A porta."},
        {"titulo": "A chama", "lugar": "O farol", "objetivo": "Apagar a chama", "acontece": "Anselmo resiste.", "pista": ""}],
    "segredos": ["O caixão estava vazio", "A chama come nomes", "O prefeito sabia"],
    "opcional": {"objetivo": "Salvar os outros desaparecidos", "etapa": 2},
    "se_vencer": "A luz se apaga.", "se_perder": "A luz fica.",
    "grupo": [
        {"nome": "Iara", "classe": "Patrulheiro", "raca": "humano", "papel": "Pescadora", "descricao": "Alta.", "vinculo": "Conhece a maré."},
        {"nome": "Bento", "classe": "clerigo", "raca": "anao", "papel": "Coveiro", "descricao": "Baixo.", "vinculo": "Enterrou o faroleiro."},
        {"nome": "Dalva", "classe": "ladino", "raca": "halfling", "papel": "Ladra", "descricao": "Rápida.", "vinculo": "Deve dinheiro."}]}
EPILOGO = {"titulo": "A luz se apagou", "texto": "Tomé voltou nos braços do pai.",
           "momentos": [{"texto": "Dalva roubou o barco", "etapa": 1}, {"texto": "Iara apagou a chama", "etapa": 9}],
           "destinos": [{"nome": "iara", "texto": "Cuida do farol."}, {"nome": "Ninguém", "texto": "x"}],
           "segredos": [0, 7, True]}


@pytest.fixture
def jogo(monkeypatch):
    sys.path.insert(0, str(RAIZ / "scripts"))
    import capturar_telas as cap
    import server
    from google import genai
    from rpg import database, memory

    banco, pedidos, respostas = {}, [], []

    class _Modelos:
        def generate_content(self, **kw):
            pedidos.append(kw["contents"])
            r = respostas.pop(0)
            if isinstance(r, Exception):
                raise r
            return type("R", (), {"text": r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)})()

    class _Cliente:
        def __init__(self, api_key=None):
            self.models = _Modelos()

    cap._instalar_dubles({"name": "Base"}, "Base")
    monkeypatch.setattr(genai, "Client", _Cliente)
    monkeypatch.setattr(database, "campaign_exists", lambda u, n: n in banco)
    monkeypatch.setattr(database, "get_campaign", lambda u, n: copy.deepcopy(banco.get(n)))
    monkeypatch.setattr(database, "save_campaign", lambda u, n, d, *a: banco.__setitem__(n, copy.deepcopy(d)) or 1)
    monkeypatch.setattr(database, "regravar_campanha", lambda u, n, d: banco.__setitem__(n, copy.deepcopy(d)) or 1)
    # O harness de captura desliga a gravação; aqui ela é o que se confere.
    monkeypatch.setattr(memory, "save_campaign", lambda: banco.__setitem__(
        memory.current_campaign_name(), copy.deepcopy(dict(memory._active_campaign()))))
    server._rate_buckets.clear()
    server._rascunhos_rapida.clear()
    cliente = server.app.test_client()

    class Jogo:
        pass

    j = Jogo()
    j.usuario = cap.USER_ID
    j.banco, j.pedidos, j.respostas, j.memory, j.server = banco, pedidos, respostas, memory, server

    def post(rota, resposta=None, **corpo):
        if resposta is not None:
            respostas.append(resposta)
        return cliente.post(rota, json={"model": "gemini-3-flash", "google_api_key": "chave-de-teste", **corpo},
                            headers={"Authorization": f"Bearer {cap.TOKEN}"})

    j.post = post
    j.get = lambda rota: cliente.get(rota, headers={"Authorization": f"Bearer {cap.TOKEN}"})

    def comecar(dnd=False, genero="fantasia", roteiro=ROTEIRO, **extra):
        r = post("/api/rapida/preparar", roteiro, missao=SORTEIO["missoes"][0], genero=genero, dnd_mode=dnd)
        assert r.status_code == 200, r.get_json()
        r = post("/api/rapida/comecar", id=r.get_json()["rascunho"]["id"], **extra)
        assert r.status_code == 200, r.get_json()
        nome = r.get_json()["name"]
        memory.bind(cap.USER_ID, nome)
        memory.load_campaign()
        return nome

    j.comecar = comecar
    try:
        yield j
    finally:
        # Antes dos dublês: desfeito depois, o monkeypatch poria de volta os
        # dublês, e os testes seguintes ficariam sem gravar.
        monkeypatch.undo()
        cap._remover_dubles()
        memory.reset_campaign()


def _turno(j, fala="Sigo em frente.", resposta="A história anda."):
    """O que o servidor faz no fim de um turno."""
    from rpg import rapida
    j.memory.campaign["conversation_history"] += [{"role": "user", "text": fala}, {"role": "assistant", "text": resposta}]
    j.memory.avancar_turno()
    return rapida.depois_do_turno(fala)


def _vencer(j, opcional=True, encerrar=True):
    """Joga até o fim; com `encerrar`, aperta o botão do desfecho."""
    from rpg import rapida, tools
    eventos = []
    for e in ROTEIRO["etapas"]:
        if opcional and e["titulo"] == "A chama":
            tools.update_quest_objective("O Farol que Acende Sozinho", "Salvar os outros")
        tools.update_quest_objective("O Farol que Acende Sozinho", e["objetivo"])
        eventos.append(_turno(j, resposta=f"Fim de {e['titulo']}."))
    if encerrar:
        assert rapida.encerrar_pelo_jogador() == ""
    return eventos


# ── Sortear ───────────────────────────────────────────────────────────────

def test_sorteio_traz_tres_missoes_com_perigo_valido(jogo):
    r = jogo.post("/api/rapida/sortear", SORTEIO, genero="fantasia", dnd_mode=True, tamanho="curta")
    missoes = r.get_json()["missoes"]
    assert [m["perigo"] for m in missoes] == ["medio", "baixo", "medio"]
    assert all(m["dnd"] and m["genero"] == "fantasia" and m["tamanho"] == "curta" for m in missoes)


def test_sortear_de_novo_diz_o_que_ja_foi_visto_e_o_que_mudar(jogo):
    jogo.post("/api/rapida/sortear", SORTEIO, genero="horror", quantas=2, ideia="um casamento",
              ajustes=["mais_misterio", "inventado"], vistas=["A Coroa Sumida"])
    pedido = jogo.pedidos[-1]
    assert "A Coroa Sumida" in pedido and "mais mistério" in pedido and "um casamento" in pedido
    assert "2 ideias" in pedido and "inventado" not in pedido


def test_missao_ja_vista_nao_volta_se_ha_outra(jogo):
    r = jogo.post("/api/rapida/sortear", SORTEIO, quantas=3, vistas=["a ultima safra"])
    assert [m["titulo"] for m in r.get_json()["missoes"]] == ["O Farol que Acende Sozinho", "O Pedágio do Gigante"]


@pytest.mark.parametrize("resposta, codigo, trecho", [
    ("sem json", 502, "missão"), ({"missoes": []}, 502, "sortear de novo"),
    (RuntimeError("503 UNAVAILABLE"), 502, "sobrecarregado"), (RuntimeError("429 quota"), 502, "Espere"),
])
def test_falha_da_ia_vira_recado_que_se_entende(jogo, resposta, codigo, trecho):
    r = jogo.post("/api/rapida/sortear", resposta)
    assert r.status_code == codigo and trecho in r.get_json()["error"]


def test_cada_missao_diz_quantos_herois_pede(jogo):
    ideias = {"missoes": [{**m, "herois": n} for m, n in zip(SORTEIO["missoes"], (1, "5", None))]}
    r = jogo.post("/api/rapida/sortear", ideias, genero="fantasia", dnd_mode=True).get_json()["missoes"]
    assert [m["herois"] for m in r] == [2, 5, 3]        # com fichas, ninguém vai só
    assert "de 2 a 5" in jogo.pedidos[-1] and "não dê o mesmo número" in jogo.pedidos[-1]
    r = jogo.post("/api/rapida/sortear", ideias, genero="romance", dnd_mode=False).get_json()["missoes"]
    assert [m["herois"] for m in r] == [1, 5, 3] and "de 1 a 5" in jogo.pedidos[-1]


def test_o_pedido_do_sorteio_segue_com_a_missao(jogo):
    """O "mais leve" e a ideia valiam só para o gancho: o roteiro não os lia."""
    m = jogo.post("/api/rapida/sortear", SORTEIO, genero="fantasia", ideia="um circo", quantas=3,
                  ajustes=["mais_leve", "menos_combate", "outro_cenario"]).get_json()["missoes"][0]
    assert m["ideia"] == "um circo" and m["ajustes"] == ["mais_leve", "menos_combate", "outro_cenario"]
    r = jogo.post("/api/rapida/preparar", ROTEIRO, missao=m, genero="fantasia", dnd_mode=True, ideia=m["ideia"], ajustes=m["ajustes"])
    pedido = jogo.pedidos[-1]
    assert "um circo" in pedido and "mais leve" in pedido and "pouco ou nenhum combate" in pedido
    assert "no máximo 1 tipo" in pedido and "já mostradas" not in pedido
    jogo.post("/api/rapida/comecar", id=r.get_json()["rascunho"]["id"])
    from rpg import rapida
    jogo.memory.bind(jogo.usuario, "O Farol que Acende Sozinho")
    jogo.memory.load_campaign()
    assert "mais leve" in rapida.bloco_de_cena()


@pytest.mark.parametrize("herois, dnd", [(1, False), (2, True), (5, True)])
def test_o_grupo_tem_o_tamanho_da_missao(jogo, herois, dnd):
    from rpg import rapida
    cinco = [{"nome": n, "classe": c, "raca": "humano", "papel": "x", "descricao": "Alto.", "vinculo": "Mora ali."} for n, c in
             (("Ana", "mago"), ("Rui", "ladino"), ("Eva", "bardo"), ("Ivo", "druida"), ("Lia", "monge"))]
    r = jogo.post("/api/rapida/preparar", {**ROTEIRO, "grupo": cinco}, missao={**SORTEIO["missoes"][0], "herois": herois},
                  genero="fantasia", dnd_mode=dnd).get_json()["rascunho"]
    assert len(r["grupo"]) == herois
    assert ("UMA pessoa só" if herois == 1 else f"EXATAMENTE {herois} pessoas") in jogo.pedidos[-1]
    r = jogo.post("/api/rapida/grupo", {"grupo": cinco}, id=r["id"]).get_json()["rascunho"]
    assert len(r["grupo"]) == herois and f"Crie {herois} pessoa" in jogo.pedidos[-1]
    if herois > 1:
        r = jogo.post("/api/rapida/grupo", {"grupo": [{"nome": "Teo", "classe": "guerreiro"}]}, id=r["id"], trocar=1).get_json()["rascunho"]
        assert [h["nome"] for h in r["grupo"]][:2] == ["Ana", "Teo"] and "Crie 1 pessoa nova," in jogo.pedidos[-1]
    assert jogo.post("/api/rapida/comecar", id=r["id"]).status_code == 200
    jogo.memory.bind(jogo.usuario, "O Farol que Acende Sozinho")
    jogo.memory.load_campaign()
    assert len(jogo.memory.campaign["party"]) == herois
    if dnd:
        assert f"são {herois} heróis" in rapida.bloco_de_cena()


# ── O molde de cada gênero (rpg/rapida_generos.py) ────────────────────────

def test_todo_genero_tem_molde_e_mais_de_um_jeito_de_acabar():
    from rpg import memory, rapida, rapida_generos as g
    assert set(g.MOLDES) == set(memory.GENEROS)
    for genero, molde in g.MOLDES.items():
        assert set(molde["finais"]) <= set(g.FINAIS) and set(molde["ajustes"]) <= set(rapida.AJUSTES)
        # Lutar é um fim entre vários, e nunca o que sobra quando se pede menos combate.
        assert sum(f in g.DE_LUTA for f in molde["finais"]) <= 1 and len(molde["finais"]) >= 5
        assert not set(g.finais(genero, ["menos_combate"])) & set(g.DE_LUTA)


def test_o_romance_nao_e_pedido_como_aventura(jogo):
    ideias = {"missoes": [{**m, "final": f} for m, f in zip(SORTEIO["missoes"], ("Declarar", "confronto", "escolher"))]}
    ms = jogo.post("/api/rapida/sortear", ideias, genero="romance", ajustes=["mais_perigosa", "menos_combate"]).get_json()["missoes"]
    pedido = jogo.pedidos[-1]
    assert "histórias de amor" in pedido and "drama" in pedido and "mais intensas" in pedido and "mais doces" in pedido
    assert "confronto" not in pedido and "aventuras" not in pedido and "combate" not in pedido
    assert [m["final"] for m in ms] == ["declarar", "", "escolher"]       # romance não acaba em luta
    jogo.post("/api/rapida/preparar", ROTEIRO, missao=ms[0], genero="romance")
    assert "dizer o que se sente" in jogo.pedidos[-1] and "deixe os campos dele vazios" in jogo.pedidos[-1]
    assert "não acaba numa batalha" in jogo.pedidos[-1]


def test_a_missao_nova_acaba_de_outro_jeito_que_as_da_mesa(jogo):
    jogo.post("/api/rapida/sortear", SORTEIO, genero="fantasia", quantas=1, finais=["impedir", "inventado", 3])
    assert "já acabam assim: impedir." in jogo.pedidos[-1]
    jogo.post("/api/rapida/sortear", SORTEIO, genero="fantasia", quantas=3)
    assert "final diferente das outras" in jogo.pedidos[-1] and "já acabam assim" not in jogo.pedidos[-1]


@pytest.mark.parametrize("nome, final, tem, nao_tem", [
    ("", "impedir", ["Não há ninguém por trás", "Não a termine numa batalha", "A água sobe rápido"], ["Quem está por trás:", "com quem está por trás"]),
    ("Anselmo", "confronto", ["Quem está por trás: Anselmo", "numa luta de verdade"], ["Não a termine numa batalha", "Não há ninguém"]),
    ("Anselmo", "convencer", ["Quem está por trás: Anselmo", "Não a termine numa batalha"], ["Não há ninguém"]),
])
def test_o_mestre_sabe_se_ha_culpado_e_como_acaba(jogo, nome, final, tem, nao_tem):
    from rpg import rapida
    r = {**ROTEIRO, "antagonista": {**ROTEIRO["antagonista"], "nome": nome, **({} if nome else {"quem_e": ""})}, "final": final,
         "obstaculo": "A água sobe rápido", "inimigos": [{"nome": "Caranguejo", "jeito": "forca"}]}
    jogo.comecar(dnd=True, roteiro=r)
    bloco = rapida.bloco_de_cena()
    assert all(x in bloco for x in tem), bloco
    assert not any(x in bloco for x in nao_tem), bloco
    assert "Caranguejo" in bloco


def test_texto_comprido_para_no_fim_de_uma_frase():
    from rpg import rapida
    g = "Vocês acham uma mala de cartas. O trem passa hoje. " + "Os endereços parecem ser de pessoas que " * 12
    m = rapida.limpar_sorteio({"missoes": [{"titulo": "X", "gancho": "Uma frase que ocupa bem mais do que a metade do cartão inteiro. " * 4 + g}]})[0]
    assert m["gancho"].endswith("O trem passa hoje.") and len(m["gancho"]) <= 340
    assert rapida._prosa("curta e sem ponto", 340) == "curta e sem ponto"
    assert rapida._prosa("palavra " * 90, 340).endswith("...")


# ── Preparar e o grupo ────────────────────────────────────────────────────

def test_o_jogador_nao_recebe_o_roteiro(jogo):
    r = jogo.post("/api/rapida/preparar", ROTEIRO, missao=SORTEIO["missoes"][0], genero="fantasia")
    texto = json.dumps(r.get_json(), ensure_ascii=False)
    for segredo in ("Anselmo", "troca vidas", "A travessia", "Apagar a chama", "caixão", "Salvar os outros"):
        assert segredo not in texto, segredo
    assert r.get_json()["rascunho"]["primeira"] == "A vila" and r.get_json()["rascunho"]["etapas"] == 3


def test_roteiro_incompleto_e_recusado(jogo):
    r = jogo.post("/api/rapida/preparar", {**ROTEIRO, "etapas": ROTEIRO["etapas"][:1]}, missao=SORTEIO["missoes"][0])
    assert r.status_code == 502 and "incompleto" in r.get_json()["error"]


def test_trocar_um_heroi_mantem_os_outros(jogo):
    id_ = jogo.post("/api/rapida/preparar", ROTEIRO, missao=SORTEIO["missoes"][0]).get_json()["rascunho"]["id"]
    # A IA repete um que ficou: ele não pode entrar duas vezes.
    r = jogo.post("/api/rapida/grupo", {"grupo": [{"nome": "Bento"}, {"nome": "Caio", "papel": "Ferreiro"}]}, id=id_, trocar=0)
    assert [h["nome"] for h in r.get_json()["rascunho"]["grupo"]] == ["Caio", "Bento", "Dalva"]
    assert "Iara" in jogo.pedidos[-1]
    r = jogo.post("/api/rapida/grupo", {"grupo": [{"nome": "Ana"}, {"nome": "Rui"}, {"nome": "Eva"}]}, id=id_)
    assert [h["nome"] for h in r.get_json()["rascunho"]["grupo"]] == ["Ana", "Rui", "Eva"]
    assert "Caio" in jogo.pedidos[-1] and "Iara" in jogo.pedidos[-1]
    assert jogo.post("/api/rapida/grupo", id=id_, trocar=8).status_code == 400


def test_rascunho_perdido_e_dito_a_tela(jogo):
    for rota in ("grupo", "comecar"):
        r = jogo.post(f"/api/rapida/{rota}", id="sumiu")
        assert r.status_code == 410 and r.get_json()["perdido"]


# ── A campanha ────────────────────────────────────────────────────────────

def test_a_campanha_nasce_com_uma_etapa_so_a_vista(jogo):
    from rpg import missoes
    nome = jogo.comecar(protagonista=1)
    c = jogo.memory.campaign
    assert nome == "O Farol que Acende Sozinho" and c["protagonist"] == "Bento" and len(c["party"]) == 3
    assert c["current_location"] == "Pedra Alta" and not c["dnd_mode"]
    snap = missoes.quest_snapshot()
    assert [o["texto"] for o in snap["missoes"][0]["objetivos"]] == ["Achar um jeito de atravessar"]
    assert snap["so_uma"] and snap["missoes"][0]["rapida"]
    assert jogo.comecar() == "O Farol que Acende Sozinho 2"


def test_com_dnd_o_grupo_tem_ficha_pronta(jogo):
    jogo.comecar(dnd=True)
    chars = jogo.memory.campaign["characters"]
    for nome, classe, principal in (("iara", "patrulheiro", "destreza"), ("bento", "clérigo", "sabedoria"), ("dalva", "ladino", "destreza")):
        ficha = chars[nome]["sheet"]
        assert ficha["classe"] == classe and ficha["nivel"] == 3 and ficha["vida_atual"] == ficha["vida_max"] > 8
        assert ficha[principal] >= 15 and ficha["equipamentos"]["arma_principal"], nome
    assert chars["bento"]["sheet"]["raca"] == "anão"


def test_memoria_e_lista_nao_entregam_o_roteiro(jogo):
    jogo.comecar()
    assert "Anselmo" not in jogo.get("/api/memory").get_data(as_text=True)
    lida = jogo.get("/api/campaigns/O Farol que Acende Sozinho").get_json()
    assert "Anselmo" not in json.dumps(lida, ensure_ascii=False)
    from rpg import vitrine
    assert vitrine.resumo(jogo.banco["O Farol que Acende Sozinho"])["rapida"] == {
        "etapa": 1, "total": 3, "fim": "", "semente": "O Farol que Acende Sozinho", "desfecho": False}
    assert vitrine.resumo({})["rapida"] is None


# ── As etapas e o fim ─────────────────────────────────────────────────────

def test_cada_objetivo_abre_a_etapa_seguinte_e_o_ultimo_abre_o_desfecho(jogo):
    from rpg import rapida
    jogo.comecar()
    eventos = _vencer(jogo, encerrar=False)
    assert eventos == [{"tipo": "etapa", "etapa": 2, "total": 3, "falhou": False, "feitos": ["Achar um jeito de atravessar"]}, {"tipo": "etapa", "etapa": 3, "total": 3, "falhou": False, "feitos": ["Entrar no farol antes da maré"]},
                       {"tipo": "desfecho", "titulo": "O Farol que Acende Sozinho", "feitos": ["Salvar os outros desaparecidos", "Apagar a chama"]}]
    assert not rapida.acabou() and rapida.no_desfecho() and rapida.missao()["status"] == "concluida"
    assert _turno(jogo) is None, "o desfecho só é avisado uma vez"


# ── O desfecho: a missão cumprida, e a história ainda jogável ─────────────

def test_no_desfecho_o_mestre_volta_a_quem_pediu_e_nao_abre_nada(jogo):
    """A aranha morreu e a partida se fechou no mesmo golpe, sem falar com quem
    tinha dado a missão."""
    from rpg import rapida, tools
    jogo.comecar(roteiro={**ROTEIRO, "quem_pede": "O pai de Tomé, que promete o barco dele."})
    assert "a quem o grupo volta no fim" in rapida.bloco_de_cena()
    t = "O Farol que Acende Sozinho"
    for e in ROTEIRO["etapas"]:
        saida = tools.update_quest_objective(t, e["objetivo"])
        _turno(jogo)
    assert "ainda NÃO acabou" in saida and "A luz se apaga." in saida
    bloco = rapida.bloco_de_cena()
    assert "O DESFECHO" in bloco and "O pai de Tomé" in bloco and "Nenhuma ameaça nova" in bloco
    assert "ETAPA" not in bloco and "PASSOU DO TEMPO" not in bloco and "despedida" not in bloco
    for _ in range(12):
        assert _turno(jogo) is None
    assert "leve a cena à despedida" in rapida.bloco_de_cena() and not rapida.acabou(), "quem encerra é o jogador"
    # O Mestre não encerra, nem cobra, nem é cobrado.
    assert "Quem a encerra é o jogador" in tools.complete_quest(t, "falhou") + tools.complete_quest(t, "concluida")
    assert rapida.cobranca_do_ritmo() == "" and jogo.server._missoes_ativas() == []
    # O opcional que se cumpre na volta ainda vale.
    tools.update_quest_objective(t, "Salvar os outros")
    assert _turno(jogo)["tipo"] == "objetivo"
    assert jogo.post("/api/rapida/acao", acao="encerrar").get_json()["ok"]
    assert rapida.estado()["fim"]["resultado"] == "vitoria" and rapida.estado()["fim"]["turno"] == 16


def test_o_resultado_conta_a_luta_que_decidiu_a_missao(jogo):
    from rpg import rapida
    rapida.comecou_a_luta()                      # campanha comum: não faz nada
    jogo.comecar()
    rapida.comecou_a_luta()
    _vencer(jogo)
    assert rapida.resultado()["numeros"]["combates"] == 1


def test_encerrar_so_no_desfecho_e_fora_da_luta(jogo):
    from rpg import rapida
    jogo.comecar()
    assert jogo.post("/api/rapida/acao", acao="encerrar").status_code == 409
    _vencer(jogo, encerrar=False)
    jogo.memory.campaign["combat_state"] = {"is_active": True}
    r = jogo.post("/api/rapida/acao", acao="encerrar")
    assert r.status_code == 409 and "luta" in r.get_json()["error"] and not rapida.acabou()
    jogo.memory.campaign["combat_state"] = {}
    assert jogo.post("/api/rapida/acao", acao="encerrar").get_json()["ok"] and rapida.acabou()
    assert jogo.post("/api/rapida/acao", acao="encerrar").status_code == 409


def test_a_marca_desfeita_fecha_o_desfecho(jogo):
    from rpg import rapida, tools
    jogo.comecar()
    for e in ROTEIRO["etapas"][:2]:
        tools.update_quest_objective("O Farol que Acende Sozinho", e["objetivo"])
        _turno(jogo)
    rapida.comecar_turno()
    tools.update_quest_objective("O Farol que Acende Sozinho", "Apagar a chama")
    assert rapida.no_desfecho() and rapida.desmarcar("Apagar a chama")
    assert not rapida.no_desfecho() and rapida.missao()["status"] == "ativa" and "ETAPA 3 de 3" in rapida.bloco_de_cena()


def test_todos_mortos_no_desfecho_nao_apaga_a_vitoria(jogo):
    from rpg import rapida
    jogo.comecar()
    _vencer(jogo, encerrar=False)
    for c in jogo.memory.campaign["characters"].values():
        c["status"] = "morto"
    assert _turno(jogo)["resultado"] == "custo" and rapida.acabou()


def test_vitoria_com_custo(jogo):
    from rpg import rapida
    jogo.comecar()
    _vencer(jogo, opcional=False)
    assert rapida.estado()["fim"]["resultado"] == "custo"


def test_morte_no_grupo_custa_e_todos_mortos_e_derrota(jogo):
    from rpg import rapida
    jogo.comecar()
    chars = jogo.memory.campaign["characters"]
    chars["dalva"]["status"] = "morta em combate"
    assert _turno(jogo) is None
    chars["iara"]["status"] = chars["bento"]["status"] = "morto"
    assert _turno(jogo)["resultado"] == "derrota"
    assert rapida.missao()["status"] == "falhou"


def test_o_modelo_nao_encerra_antes_da_hora(jogo):
    from rpg import rapida, tools
    jogo.comecar()
    t = "O Farol que Acende Sozinho"
    assert "etapa 1 de 3" in tools.complete_quest(t, "concluida") and rapida.ativa()
    assert "não se criam outros" in tools.update_quest_objective(t, "Comprar pão")
    assert "só existe a missão dela" in tools.add_quest("Outra", "x")
    assert len(rapida.missao()["objetivos"]) == 1 and len(jogo.memory.campaign["quests"]) == 1
    assert "perdida" in tools.complete_quest(t, "falhou", "A maré subiu")
    assert rapida.estado()["fim"]["resultado"] == "derrota"


def test_concluir_na_ultima_etapa_vale(jogo):
    from rpg import rapida, tools
    jogo.comecar()
    for e in ROTEIRO["etapas"][:2]:
        tools.update_quest_objective("O Farol que Acende Sozinho", e["objetivo"])
    tools.complete_quest("O Farol que Acende Sozinho", "concluida")
    assert rapida.no_desfecho()


def test_a_tela_de_missoes_nao_mexe_na_missao_rapida(jogo):
    from rpg import missoes, rapida
    jogo.comecar()
    for acao in ("marcar", "editar", "abandonar", "nova", "objetivo_novo"):
        r = missoes.quest_action(acao, "O Farol que Acende Sozinho", 0, "x", {"titulo": "y"})
        assert not r["ok"] and "história" in r["message"], acao
    assert missoes.quest_action("fechar")["ok"] and rapida.ativa()


def test_o_mestre_le_so_a_etapa_de_agora_e_a_cobranca_de_tempo(jogo):
    from rpg import rapida, tools
    jogo.comecar()
    bloco = rapida.bloco_de_cena()
    assert "Anselmo" in bloco and "ETAPA 1 de 3" in bloco and "Apagar a chama" not in bloco
    assert "já foram 0" in bloco and "PASSOU" not in bloco
    for _ in range(6):
        _turno(jogo)
    assert "Está na hora de fechar" in rapida.bloco_de_cena()
    for _ in range(3):
        _turno(jogo)
    assert "PASSOU DO TEMPO" in rapida.bloco_de_cena()
    tools.update_quest_objective("O Farol que Acende Sozinho", "Achar um jeito de atravessar")
    bloco = rapida.bloco_de_cena()
    assert "ETAPA 2 de 3" in bloco and "já foram 0" in bloco and "Salvar os outros" in bloco


def test_campanha_comum_nao_muda(campanha):
    from rpg import rapida, tools
    assert rapida.bloco_de_cena() == "" and not rapida.ativa() and rapida.depois_do_turno("x") is None
    tools.add_quest("Comum", "x", "A; B")
    assert "(1/2)" in tools.update_quest_objective("Comum", "A")
    assert "concluida" in tools.complete_quest("Comum")


def test_a_ferramenta_de_abrir_missao_sai_do_conjunto(jogo):
    import asyncio
    from rpg import tools
    from rpg.toolsets import FerramentasDoTurno
    ts = FerramentasDoTurno([tools.add_quest, tools.update_quest_objective])
    nomes = lambda: {t.name for t in asyncio.run(ts.get_tools())}
    assert "add_quest" in nomes()
    jogo.comecar()
    assert nomes() == {"update_quest_objective"}


def test_missao_terminada_na_narracao_cobra_o_objetivo_da_etapa(jogo):
    jogo.comecar()
    c = jogo.server._cobrancas_de_missao({"terminadas": ["O Farol que Acende Sozinho"], "cumpridos": {}})
    assert len(c) == 1 and "update_quest_objective" in c[0] and "Achar um jeito de atravessar" in c[0]


def test_o_chat_avisa_a_tela_da_etapa_e_do_fim(jogo, monkeypatch):
    """Pela rota /api/chat de verdade, com o Mestre de mentira."""
    import capturar_telas as cap
    from google.genai import types
    from rpg import tools
    server = jogo.server
    jogo.comecar()
    passos = [e["objetivo"] for e in ROTEIRO["etapas"]]

    class _Evento:
        usage_metadata = None
        content = types.Content(role="model", parts=[types.Part(text="A história anda.")])

        def is_final_response(self):
            return True

    class _Runner:
        async def run_async(self, user_id, session_id, new_message):
            tools.update_quest_objective("O Farol que Acende Sozinho", passos.pop(0))
            yield _Evento()

    monkeypatch.setattr(server, "_verify_agent_response", lambda *a, **k: [])
    server.get_loop()
    server._sessions[cap.USER_ID] = {"runner": _Runner(), "model_id": "x",
                                     "adk_user": "u", "adk_session": "s"}
    try:
        eventos = []
        for _ in range(3):
            corpo = jogo.post("/api/chat", message="sigo", registrar=True).get_data(as_text=True)
            eventos += [json.loads(l[6:]) for l in corpo.splitlines() if l.startswith("data: ") and "missao_rapida" in l]
            # O aviso vem antes do "done", que é quando a tela relê o estado.
            assert corpo.index("missao_rapida") < corpo.index('"done"')
    finally:
        server._sessions.pop(cap.USER_ID, None)
    assert [(e["tipo"], e.get("etapa"), e.get("resultado")) for e in eventos] == [
        ("etapa", 2, None), ("etapa", 3, None), ("desfecho", None, None)]
    guardada = jogo.banco["O Farol que Acende Sozinho"]["rapida"]
    assert guardada["fim"] == {} and guardada["pontos"]["etapa"]["ultima_fala"]["role"] == "assistant"


def test_marca_adiantada_some_do_turno_e_da_tela(jogo, monkeypatch):
    """Pela rota /api/chat: o Mestre marca cedo, o Decision nega, a resposta é
    refeita, e o jogador não vê nem a marca nem a etapa."""
    import capturar_telas as cap
    from google.genai import types
    from rpg import decisao, rapida, tools
    server = jogo.server
    jogo.comecar()
    mensagens = []

    class _Evento:
        usage_metadata = None

        def __init__(self, texto):
            self.content = types.Content(role="model", parts=[types.Part(text=texto)])

        def is_final_response(self):
            return True

    class _Runner:
        async def run_async(self, user_id, session_id, new_message):
            mensagens.append(new_message.parts[0].text)
            if len(mensagens) == 1:
                tools.update_quest_objective("O Farol que Acende Sozinho", "Achar um jeito de atravessar")
            yield _Evento("Vocês correm até o cais." if len(mensagens) == 1 else "O cais ainda está longe.")

    monkeypatch.setattr(decisao, "_perguntar", lambda texto, chave, perguntas, prazo: {k: 0.0 for k in perguntas})
    server.get_loop()
    server._sessions[cap.USER_ID] = {"runner": _Runner(), "model_id": "x", "adk_user": "u",
                                     "adk_session": "s", "chave_google": "chave-de-teste"}
    try:
        corpo = jogo.post("/api/chat", message="vamos ao cais", registrar=True).get_data(as_text=True)
    finally:
        server._sessions.pop(cap.USER_ID, None)
    assert len(mensagens) == 2 and "DESFEITA" in mensagens[1]
    assert "missao_rapida" not in corpo and "O cais ainda" in corpo and "Vocês correm" not in corpo
    guardada = jogo.banco["O Farol que Acende Sozinho"]
    assert guardada["rapida"]["etapa"] == 0 and "marcados" not in guardada["rapida"]
    assert [o["feito"] for o in next(iter(guardada["quests"].values()))["objetivos"]] == [False]


def test_sessao_de_missao_terminada_nao_manda_abertura(jogo, monkeypatch):
    monkeypatch.setattr(jogo.server, "_chave_do_usuario", lambda data=None: "chave-de-teste")
    nome = jogo.comecar()
    d = jogo.post("/api/session/start", campaign=nome, model="gemini-3-flash").get_json()
    assert d["opening"] and d["model_id"] == "gemini-3-flash" and d["rapida"]["fim"] == ""
    _vencer(jogo)
    d = jogo.post("/api/session/start", campaign=nome, model="gemini-3-flash").get_json()
    assert d["opening"] == "" and d["rapida"]["fim"] == "vitoria" and d["conversation_history"]


def test_missao_rapida_nao_e_editada_pelo_menu(jogo):
    import capturar_telas as cap
    nome = jogo.comecar()
    r = jogo.server.app.test_client().put(f"/api/campaigns/{nome}", json={"campaign": {"name": nome}},
                                          headers={"Authorization": f"Bearer {cap.TOKEN}"})
    assert r.status_code == 409 and jogo.banco[nome]["rapida"]["roteiro"]


# ── O resultado e depois dele ─────────────────────────────────────────────

def test_resultado_escreve_o_epilogo_uma_vez(jogo):
    jogo.comecar()
    assert jogo.post("/api/rapida/resultado").status_code == 409
    _vencer(jogo)
    d = jogo.post("/api/rapida/resultado", EPILOGO).get_json()
    r = d["resultado"]
    assert d["aviso"] == "" and r["epilogo"]["texto"].startswith("Tomé") and r["numeros"]["turnos"] == 3
    assert r["epilogo"]["momentos"][1]["etapa"] == 3, "etapa fora do roteiro é aparada"
    assert [h["destino"] for h in r["grupo"]] == ["Cuida do farol.", "", ""]
    assert r["segredos"] == {"achados": ["O caixão estava vazio"], "total": 3}
    assert "prefeito" not in json.dumps(r, ensure_ascii=False)
    quantos = len(jogo.pedidos)
    jogo.post("/api/rapida/resultado")
    assert len(jogo.pedidos) == quantos
    assert jogo.post("/api/rapida/acao", acao="revelar").get_json()["segredos"] == ["A chama come nomes", "O prefeito sabia"]


def test_resultado_sai_mesmo_sem_a_ia(jogo):
    jogo.comecar()
    _vencer(jogo)
    d = jogo.post("/api/rapida/resultado", RuntimeError("503 UNAVAILABLE")).get_json()
    assert d["ok"] and "sobrecarregado" in d["aviso"] and d["resultado"]["epilogo"] is None
    assert all(o["feito"] for o in d["resultado"]["objetivos"])


def test_depois_do_fim_o_chat_nao_chama_o_mestre(jogo):
    jogo.comecar()
    _vencer(jogo)
    import capturar_telas as cap
    jogo.server._sessions[cap.USER_ID] = {"runner": None}
    try:
        r = jogo.post("/api/chat", message="E agora?")
        assert r.status_code == 409 and r.get_json()["fim"]
    finally:
        jogo.server._sessions.pop(cap.USER_ID, None)


def test_tentar_de_novo_no_final_volta_ao_comeco_da_ultima_etapa(jogo):
    from rpg import rapida, tools
    nome = jogo.comecar(dnd=True)
    t = "O Farol que Acende Sozinho"
    for e in ROTEIRO["etapas"][:2]:
        tools.update_quest_objective(t, e["objetivo"])
        _turno(jogo, resposta=f"Fim de {e['titulo']}.")
    jogo.memory.campaign["characters"]["iara"]["sheet"]["vida_atual"] = 1
    jogo.memory.campaign["characters"]["iara"]["status"] = "morta"
    tools.complete_quest(t, "falhou", "A chama venceu")
    _turno(jogo, resposta="A luz brilhou mais forte.")
    assert rapida.resultado()["pode_tentar_daqui"]
    assert jogo.post("/api/rapida/acao", acao="etapa").get_json() == {"ok": True, "name": nome}

    c = jogo.banco[nome]
    assert [m["text"] for m in c["conversation_history"]][-1] == "Fim de A travessia."
    assert c["rapida"]["etapa"] == 2 and c["rapida"]["fim"] == {}
    assert c["rapida"]["anteriores"][0]["resultado"] == "derrota"
    iara = c["characters"]["iara"]
    assert iara["status"] == "vivo" and iara["sheet"]["vida_atual"] == iara["sheet"]["vida_max"]
    assert rapida.ativa(), "a memória também voltou"
    # E dá para vencer agora, e para perder e tentar outra vez.
    tools.update_quest_objective(t, "Apagar a chama")
    assert _turno(jogo)["tipo"] == "desfecho" and rapida.encerrar_pelo_jogador() == ""
    assert jogo.post("/api/rapida/acao", acao="etapa").get_json()["ok"]
    assert len(jogo.banco[nome]["rapida"]["anteriores"]) == 2


# ── O herói pronto (rpg/rapida_kits.py) ───────────────────────────────────

def _os_doze(jogo, raca, nivel, problemas):
    from rpg import rapida, rapida_kits, tools_dnd as td
    jogo.memory.bind("teste-kit", f"{raca} {nivel}")
    jogo.memory.reset_campaign()
    jogo.memory.campaign["dnd_mode"] = True
    grupo = [rapida.limpar_heroi({"nome": f"H{i}", "classe": c, "raca": raca}, True, nivel) for i, c in enumerate(rapida.CLASSES)]
    jogo.memory.campaign["party"] = [{"name": h["nome"]} for h in grupo]
    rapida.criar_fichas(grupo, nivel)
    for h in grupo:
        ch = jogo.memory.campaign["characters"][jogo.memory.char_key(h["nome"])]
        vagas = td._vagas_de_magia(ch) or {"truques_usados": 0, "truques_max": 0, "magias_usadas": 0, "magias_max": 0}
        magias = td._magias_da_ficha(ch)
        certo = (ch["sheet"]["nivel"] == nivel and not td._escolhas_pendentes(ch)
                 and rapida_kits.conferir(h["classe"], nivel, h["magias"]) == ""
                 and len(magias) == vagas["truques_max"] + vagas["magias_max"]
                 and vagas["truques_usados"] == vagas["truques_max"] and vagas["magias_usadas"] == vagas["magias_max"]
                 and all(td._nivel_da_magia(m) <= td._nivel_maximo_de_magia(ch["sheet"]) for m in magias)
                 and max(ch["sheet"][a] for a in td._ATRIBUTOS) <= 20 and td._estado_de_carga(ch)[0] == "livre"
                 and any("Poção" in i["nome"] for i in ch["inventario"]))
        if not certo:
            problemas.append((raca, nivel, h["classe"], vagas, td._estado_de_carga(ch)[0], td._escolhas_pendentes(ch)))
    assert not td.grimoire_snapshot(com_catalogo=False).get("devendo")


@pytest.mark.parametrize("nivel", [1, 2, 4, 5])
def test_o_heroi_vem_pronto_em_todos_os_niveis(jogo, nivel):
    problemas = []
    for raca in ("humano", "halfling"):
        _os_doze(jogo, raca, nivel, problemas)
    assert not problemas, problemas[:4]


def test_no_nivel_4_o_atributo_principal_sobe_e_no_5_vem_o_terceiro_circulo(jogo):
    from rpg import rapida_kits as kits
    _os_doze(jogo, "humano", 3, []); antes = jogo.memory.campaign["characters"]["h1"]["sheet"]["forca"]
    _os_doze(jogo, "humano", 4, [])
    assert jogo.memory.campaign["characters"]["h1"]["sheet"]["forca"] == antes + 2
    assert "fireball" in kits.padrao("mago", 5) and "fireball" not in kits.padrao("mago", 4)
    assert kits.padrao("paladino", 1) == [] and len(kits.padrao("paladino", 2)) == 3
    assert [kits.caminho("guerreiro", n) for n in (2, 3)] == ["", "Campeão"] and kits.caminho("clérigo", 1) == "Domínio da Vida"


def test_cada_missao_da_mesa_tem_o_seu_nivel(jogo):
    """Eram todas do nível 3."""
    r = jogo.post("/api/rapida/sortear", SORTEIO, genero="fantasia", dnd_mode=True, niveis=[2, 4]).get_json()["missoes"]
    assert sorted(m["nivel"] for m in r) == [1, 3, 5]
    r = jogo.post("/api/rapida/sortear", SORTEIO, genero="fantasia", dnd_mode=True, nivel=2).get_json()["missoes"]
    assert [m["nivel"] for m in r] == [2, 2, 2]
    assert all("nivel" not in m for m in jogo.post("/api/rapida/sortear", SORTEIO, genero="romance").get_json()["missoes"])

    r = jogo.post("/api/rapida/preparar", ROTEIRO, missao={**SORTEIO["missoes"][0], "nivel": 5}, genero="fantasia", dnd_mode=True).get_json()["rascunho"]
    assert "grupo de nível 5 (veteranos" in jogo.pedidos[-1] and r["nivel"] == 5
    assert jogo.post("/api/rapida/magias", id=r["id"], heroi=1).get_json()["cota"] == {"truques": 4, "magias": 7}
    # O herói trocado também vem no nível da missão.
    jogo.post("/api/rapida/grupo", {"grupo": [{"nome": "Caio", "classe": "mago", "raca": "elfo"}]}, id=r["id"], trocar=2)
    nome = jogo.post("/api/rapida/comecar", id=r["id"]).get_json()["name"]
    fichas = {k: c["sheet"] for k, c in jogo.banco[nome]["characters"].items()}
    assert {s["nivel"] for s in fichas.values()} == {5} and "caio" in fichas
    assert "Bola de Fogo" in {h["nome"] for h in jogo.banco[nome]["characters"]["caio"]["habilidades"]}


def test_todo_heroi_comeca_pronto_leve_e_dentro_da_regra(jogo):
    """As 12 classes, em todas as raças: nada por escolher, magias no número
    certo, nenhuma acima do círculo da classe e ninguém sobrecarregado."""
    from rpg import rapida
    problemas = []
    for raca in rapida.RACAS:
        _os_doze(jogo, raca, 3, problemas)
    assert not problemas, problemas[:4]


def test_trocar_as_magias_de_um_heroi(jogo):
    r = jogo.post("/api/rapida/preparar", ROTEIRO, missao=SORTEIO["missoes"][0], genero="fantasia", dnd_mode=True).get_json()["rascunho"]
    bento, dalva = r["grupo"][1], r["grupo"][2]
    assert bento["caminho"] == "Domínio da Vida" and "Bênção" in bento["magias"] and dalva["magias"] == []
    pedidos = len(jogo.pedidos)
    d = jogo.post("/api/rapida/magias", id=r["id"], heroi=1).get_json()
    assert d["cota"] == {"truques": 3, "magias": 5} and d["escolhidas"] == d["sugeridas"]
    assert all(m["texto"] and m["nome"] and m["circulo"] <= 2 for m in d["catalogo"])

    nova = [m for m in d["escolhidas"] if m != "bless"] + ["silence"]
    assert "Silêncio" in jogo.post("/api/rapida/magias", id=r["id"], heroi=1, magias=nova).get_json()["rascunho"]["grupo"][1]["magias"]
    for ruim in (nova[:-1], nova + ["aid"], nova[:-1] + ["shield"], nova[:-1] + [nova[-2]], nova[:-1] + ["fireball"], "bless", [1]):
        assert jogo.post("/api/rapida/magias", id=r["id"], heroi=1, magias=ruim).status_code == 400, ruim
    assert jogo.post("/api/rapida/magias", id=r["id"], heroi=2).status_code == 400
    assert jogo.post("/api/rapida/magias", id="outro", heroi=1).status_code == 410
    assert len(jogo.pedidos) == pedidos           # nada disso gasta a chave do jogador

    nome = jogo.post("/api/rapida/comecar", id=r["id"]).get_json()["name"]
    habs = {h["nome"] for h in jogo.banco[nome]["characters"]["bento"]["habilidades"]}
    assert "Silêncio" in habs and "Bênção" not in habs and "Cura Ferimentos" not in habs


def test_o_mestre_recebe_o_que_cada_um_sabe(jogo):
    from rpg import rapida
    jogo.comecar(dnd=True)
    bloco = rapida.bloco_de_cena()
    assert "Bento (clérigo nível 3, Domínio da Vida); empunha " in bloco and "; truques: Chama Sagrada" in bloco
    assert "Dalva (ladino nível 3, Ladrão); empunha " in bloco and bloco.count("; não conjura") == 1
    jogo.comecar()
    assert "O GRUPO, com as fichas" not in rapida.bloco_de_cena()


def test_falhar_no_meio_volta_ao_comeco_daquela_etapa(jogo):
    """O pescador morreu na segunda de três etapas: tenta-se dali, e não do
    zero, e o ponto não é o da etapa anterior nem o da seguinte."""
    from rpg import rapida, tools
    nome = jogo.comecar(dnd=True)
    t = "O Farol que Acende Sozinho"
    tools.update_quest_objective(t, "Achar um jeito de atravessar")
    _turno(jogo, resposta="A maré baixou.")
    _turno(jogo, resposta="Vocês correm.")
    jogo.memory.campaign["characters"]["bento"]["sheet"]["vida_atual"] = 1
    tools.complete_quest(t, "falhou", "Tomé se afogou")
    assert _turno(jogo)["resultado"] == "derrota"
    r = rapida.resultado()
    assert r["pode_tentar_daqui"] and [(e["feita"], e["parou"]) for e in r["etapas"]] == [(True, False), (False, True)]
    assert jogo.post("/api/rapida/acao", acao="etapa").get_json()["ok"]
    c = jogo.banco[nome]
    assert c["rapida"]["etapa"] == 1 and c["conversation_history"][-1]["text"] == "A maré baixou."
    assert c["characters"]["bento"]["sheet"]["vida_atual"] > 1
    assert "ETAPA 2 de 3" in rapida.bloco_de_cena()
    _vence = [tools.update_quest_objective(t, o) for o in ("Entrar no farol", "Salvar os outros", "Apagar a chama")]
    assert rapida.encerrar_pelo_jogador() == ""
    assert rapida.estado()["fim"]["resultado"] == "vitoria", _vence


def test_falhar_na_primeira_etapa_so_recomeca(jogo):
    from rpg import rapida, tools
    jogo.comecar()
    tools.complete_quest("O Farol que Acende Sozinho", "falhou")
    _turno(jogo)
    r = rapida.resultado()
    assert not r["pode_tentar_daqui"] and r["pode_recomecar"]
    assert jogo.post("/api/rapida/acao", acao="etapa").status_code == 409


def test_quem_morreu_antes_da_etapa_nao_volta(jogo):
    from rpg import tools
    nome = jogo.comecar(dnd=True)
    t = "O Farol que Acende Sozinho"
    dalva = jogo.memory.campaign["characters"]["dalva"]
    dalva["status"], dalva["sheet"]["vida_atual"] = "morta", 0
    tools.update_quest_objective(t, "Achar um jeito de atravessar")
    _turno(jogo)
    tools.complete_quest(t, "falhou")
    _turno(jogo)
    jogo.post("/api/rapida/acao", acao="etapa")
    dalva = jogo.banco[nome]["characters"]["dalva"]
    assert dalva["status"] == "morta" and dalva["sheet"]["vida_atual"] == 0


def test_objetivo_perdido_com_a_historia_viva_segue_e_custa(jogo):
    from rpg import missoes, rapida, tools
    jogo.comecar()
    t = "O Farol que Acende Sozinho"
    tools.update_quest_objective(t, "Achar um jeito de atravessar")
    _turno(jogo)
    r = tools.update_quest_objective(t, "Entrar no farol antes da maré", False)
    assert "ficou sem cumprir" in r and "ETAPA 3 de 3" in r
    assert _turno(jogo)["falhou"] is True
    obj = missoes.quest_snapshot()["missoes"][0]["objetivos"][1]
    assert obj["falhou"] and not obj["feito"]
    # O perdido não é mais cobrado, nem pode virar cumprido depois.
    assert "Entrar no farol antes da maré" not in jogo.server._missoes_ativas()[0]["abertos"]
    assert "já passou" in tools.update_quest_objective(t, "Entrar no farol antes da maré")
    tools.update_quest_objective(t, "Salvar os outros")
    tools.update_quest_objective(t, "Apagar a chama")
    assert _turno(jogo)["tipo"] == "desfecho" and rapida.encerrar_pelo_jogador() == ""
    assert rapida.estado()["fim"]["resultado"] == "custo"
    assert [e["feita"] for e in rapida.resultado()["etapas"]] == [True, False, True]


def _conferir(jogo, monkeypatch, sim=(), ferramentas=(), fala="abrimos a porta", texto="O gado avança sobre vocês."):
    """O verificador do turno, com o Decision respondendo "sim" às perguntas de `sim`."""
    from rpg import decisao
    monkeypatch.setattr(decisao, "_perguntar", lambda texto, chave, perguntas, prazo:
                        {k: 1.0 if k in sim else 0.0 for k in perguntas})
    return jogo.server._verify_agent_response(text=texto, tools_called=set(ferramentas), combat_was_active=False,
                                              dead_before=set(), chave_google="k", mensagem_jogador=fala)


def test_marca_desfeita_porque_a_chance_passou_abre_a_etapa_seguinte(jogo, monkeypatch):
    """O celeiro: era para entrar sem alertar o gado, o gado se alertou, e o
    objetivo ficou impossível. A missão parou nele por 22 turnos."""
    from rpg import rapida, tools
    jogo.comecar()
    t, texto = "O Farol que Acende Sozinho", "Achar um jeito de atravessar"
    tools.update_quest_objective(t, texto)
    cobrancas = _conferir(jogo, monkeypatch, sim={"perdido"}, ferramentas={"update_quest_objective"})
    assert not any("DESFEITA" in c for c in cobrancas), cobrancas
    assert rapida.estado()["etapa"] == 1
    assert _turno(jogo)["falhou"] is True


def test_objetivo_perdido_ou_ja_cumprido_e_cobrado_sem_ninguem_marcar(jogo, monkeypatch):
    jogo.comecar()
    perdido = " ".join(_conferir(jogo, monkeypatch, sim={"perdido"}))
    assert "done=False" in perdido and "Achar um jeito de atravessar" in perdido
    # Cumprido numa cena de antes de a etapa abrir: a pergunta geral, que é "agora, neste turno", diz não.
    cumprido = " ".join(_conferir(jogo, monkeypatch, sim={"cumprido"}))
    assert "O turno mostra cumprido o objetivo 'Achar um jeito de atravessar'" in cumprido
    assert _conferir(jogo, monkeypatch) == []


def test_etapa_que_passa_do_tempo_e_cobrada_e_depois_se_fecha(jogo, monkeypatch):
    from rpg import rapida, tools
    jogo.comecar()
    eventos, cobrados = [], []
    for n in range(1, 20):
        if _conferir(jogo, monkeypatch):
            cobrados.append(n)
        eventos.append(_turno(jogo))
        if eventos[-1]:
            break
    assert eventos[-1]["tipo"] == "etapa" and eventos[-1]["falhou"] is True
    assert cobrados == [n - 2, n], (n, cobrados)
    # A última não se fecha sozinha: seria a derrota decidida pelo relógio.
    tools.update_quest_objective("O Farol que Acende Sozinho", "Entrar no farol antes da maré")
    _turno(jogo)
    for _ in range(25):
        assert _turno(jogo) is None
    assert rapida.ativa() and "complete_quest" in " ".join(_conferir(jogo, monkeypatch) + [rapida._ritmo()])


def test_o_objetivo_nao_leva_o_jeito_de_fazer(jogo):
    from rpg import rapida
    roteiro = copy.deepcopy(ROTEIRO)
    roteiro["etapas"][0].update(objetivo="Entrar no celeiro sem alertar o gado mutado.", acontece="O gelo estala.")
    roteiro["etapas"][1]["objetivo"] = "Voltar sem o amuleto"
    jogo.comecar(roteiro=roteiro)
    e = rapida.estado()["roteiro"]["etapas"]
    assert e[0]["objetivo"] == "Entrar no celeiro"
    assert e[0]["acontece"] == "O gelo estala. O melhor é sem alertar o gado mutado."
    assert e[1]["objetivo"] == "Voltar sem o amuleto"


def test_o_mestre_le_o_que_ja_passou_e_quem_morreu(jogo):
    from rpg import rapida, tools
    jogo.comecar()
    assert "O QUE JÁ PASSOU" not in rapida.bloco_de_cena()
    tools.save_character("Vaca Necrótica", "a maior das reses", status="morto")
    tools.update_quest_objective("O Farol que Acende Sozinho", "Achar um jeito de atravessar", False)
    bloco = rapida.bloco_de_cena()
    assert "NÃO cumprido, e isso pesa: Achar um jeito de atravessar" in bloco
    assert "Já morreram, e não voltam: Vaca Necrótica" in bloco


def test_fera_necrotica_do_roteiro_e_morto_vivo():
    from rpg import fichas
    luta = lambda nome, tipo, golpe="chifrada": fichas.limpar_luta({"tipo": tipo, "golpe": golpe}, False, nome)["tipo"]
    assert luta("Vaca Necrótica", "monstruosidade") == "morto-vivo"
    assert luta("Boi Sombrio", "monstruosidade", "chifrada espectral") == "morto-vivo"
    assert luta("Lobo Cinzento", "fera") == "fera"
    assert luta("Armadura Putrefata", "construto") == "construto"      # o que a IA disse e faz sentido fica


def test_objetivo_perdido_na_ultima_etapa_e_derrota(jogo):
    from rpg import rapida, tools
    jogo.comecar()
    t = "O Farol que Acende Sozinho"
    for e in ROTEIRO["etapas"][:2]:
        tools.update_quest_objective(t, e["objetivo"])
    assert "MISSÃO TERMINOU" in tools.update_quest_objective(t, "Apagar a chama", False)
    assert rapida.estado()["fim"]["resultado"] == "derrota"


def test_recomecar_volta_ao_inicio(jogo):
    nome = jogo.comecar()
    _vencer(jogo)
    jogo.post("/api/rapida/acao", acao="inicio")
    c = jogo.banco[nome]
    assert c["conversation_history"] == [] and c["rapida"]["etapa"] == 0 and "etapa" not in c["rapida"]["pontos"]
    assert [o["feito"] for q in c["quests"].values() for o in q["objetivos"]] == [False]


def test_continuar_como_campanha_desliga_o_modo(jogo):
    from rpg import rapida, tools
    jogo.comecar()
    _vencer(jogo)
    jogo.post("/api/rapida/resultado", EPILOGO)
    jogo.post("/api/rapida/acao", acao="continuar")
    assert not rapida.estado() and "Tomé voltou" in jogo.memory.campaign["story_summary"]
    assert "Missão aceita" in tools.add_quest("Os outros desaparecidos", "x")


def test_missao_em_andamento_nao_volta_nem_vira_campanha(jogo):
    jogo.comecar()
    for acao in ("etapa", "inicio", "continuar", "revelar"):
        assert jogo.post("/api/rapida/acao", acao=acao).status_code == 409


def test_a_missao_sobrevive_a_exportar_e_importar(jogo):
    from rpg import rapida
    nome = jogo.comecar()
    c = jogo.banco[nome]
    payload = jogo.server._payload_de_campanha("Copia", copy.deepcopy(c), c["characters"])
    assert rapida.ativa(payload) and payload["rapida"] == c["rapida"]
    assert rapida.importar({"titulo": "x", "roteiro": {"etapas": ["torto"]}}) == {} == rapida.importar("x")


def test_regravar_troca_a_conversa_no_banco():
    """O módulo de verdade: a conversa antiga sai e os caches não lembram dela."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("database_de_verdade", RAIZ / "rpg" / "database.py")
    db = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(db)
    passos = []
    db._apagar_historico = lambda u, n: passos.append("apagou")
    db.save_campaign = lambda u, n, d: passos.append("gravou") or 1
    db._TOTAL_GRAVADO[("u", "n")] = 9
    db._ULTIMA_GRAVADA[("u", "n")] = {"ordem": 8}
    db.regravar_campanha("u", "n", {})
    assert passos == ["apagou", "gravou"] and not db._TOTAL_GRAVADO and not db._ULTIMA_GRAVADA
