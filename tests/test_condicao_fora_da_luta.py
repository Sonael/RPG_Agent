"""
test_condicao_fora_da_luta.py

O que o jogador viu numa missão jogada até o fim (2026-12-21):
  • "fui envenenado, mas o que isso faz fora do combate?": nada. O dado do
    jogador ignorava a desvantagem, e os turnos do veneno nunca passavam;
  • "3 raios = 10", sem dizer quem levou quanto nem quem escapou;
  • Expulsar Mortos-Vivos "não fazia nada": a recusa passava num aviso curto;
  • "Movimento Imprudente", que não é movimento;
  • o prefeito morto na cena, e vivo na ficha.
"""
import random

import pytest

from conftest import criar_ficha, iniciar_combate

from rpg import dado, epilogo, memory, resolucao, tools, tools_dnd as td


def _ch(nome):
    return memory.campaign["characters"][memory.char_key(nome)]


def _envenenar(nome, turnos=10):
    _ch(nome)["sheet"]["condicoes"] = [{"nome": "Envenenado", "duracao": turnos}]


@pytest.fixture
def grupo(campanha, povoar):
    memory.campaign["dnd_mode"] = True
    memory.campaign["relogio"] = {"dia": 1, "hora": 20}
    povoar(criar_ficha("Kael", grupo=True, classe="clerigo", nivel=3, vida=20, mana=20,
                       habilidades=[{"nome": "Expulsar Mortos-Vivos", "custo_mana": 0, "dado": "", "descricao": ""}]),
           criar_ficha("Prefeito"))
    return campanha


# ── O que o veneno faz ────────────────────────────────────────────────────

def test_o_dado_do_jogador_sai_com_desvantagem(grupo, monkeypatch):
    monkeypatch.setattr(random, "randint", lambda a, b: 3)
    limpo = td.make_skill_check("Kael", "sabedoria", 12, player_roll=18)
    assert "d20=18" in limpo and "segundo" not in limpo
    _envenenar("Kael")
    com = td.make_skill_check("Kael", "sabedoria", 12, player_roll=18)
    assert "desvantagem (envenenado): segundo d20 = 3, vale 3" in com and "FALHA" in com
    social = td.social_check("Kael", "intimidação", 12, 18)
    assert "Desvantagem (envenenado): segundo d20 = 3, vale 3" in social and "d20=3" in social


def test_vantagem_e_desvantagem_se_anulam(grupo, monkeypatch):
    monkeypatch.setattr(td, "_efeitos_no_teste", lambda *a: (0, True, ["Orientação"]))
    _envenenar("Kael")
    r = td.make_skill_check("Kael", "sabedoria", 12, player_roll=14)
    assert "segundo d20" not in r and "d20=14" in r
    assert "segundo d20" not in td.social_check("Kael", "persuasão", 12, 14)


def test_a_bandeja_avisa_da_desvantagem(grupo):
    texto = "Kael, role um d20 de Percepção (CD 12)."
    assert dado.ler_pedido(texto, 6)["desvantagem"] == ""
    _envenenar("Kael")
    assert dado.ler_pedido(texto, 6)["desvantagem"] == "envenenado"


# ── Quando ele passa ──────────────────────────────────────────────────────

def test_fora_da_luta_o_tempo_da_cena_gasta_a_condicao(grupo):
    _envenenar("Kael", 30)
    antes = td.condicoes_com_prazo()
    assert td.passar_condicoes_fora_da_luta(antes, 0) == []           # cena sem relógio: um minuto
    assert _ch("Kael")["sheet"]["condicoes"][0]["duracao"] == 20
    assert td.passar_condicoes_fora_da_luta(antes, 5) == ["Kael: Envenenado passou."]
    assert _ch("Kael")["sheet"]["condicoes"] == []


def test_a_condicao_desta_cena_e_a_sem_prazo_ficam(grupo):
    antes = td.condicoes_com_prazo()
    _envenenar("Kael")
    _ch("Prefeito")["sheet"]["condicoes"] = [{"nome": "Amaldiçoado", "duracao": None}]
    assert td.passar_condicoes_fora_da_luta(antes, 60) == []
    assert td.condicoes_com_prazo() == {"kael": {"Envenenado"}}
    td.passar_condicoes_fora_da_luta(td.condicoes_com_prazo(), 60)
    assert _ch("Prefeito")["sheet"]["condicoes"]


def test_na_luta_quem_desconta_e_o_turno(grupo):
    _envenenar("Kael")
    iniciar_combate(["Kael", "Prefeito"])
    assert td.passar_condicoes_fora_da_luta(td.condicoes_com_prazo(), 60) == []
    assert _ch("Kael")["sheet"]["condicoes"][0]["duracao"] == 10


@pytest.mark.parametrize("turnos, prazo", [(10, "cerca de 1 minuto"), (25, "cerca de 3 minutos"),
                                           (600, "cerca de 1 hora"), (0, "até ser curada")])
def test_a_tela_diz_o_que_faz_e_quando_passa(grupo, turnos, prazo):
    c = td._condicao_na_tela("Envenenado", turnos)
    assert c["prazo"] == prazo and "testes com desvantagem" in c["faz"]


# ── A linha do combate ────────────────────────────────────────────────────

def test_cada_raio_diz_quem_levou_quanto(grupo, povoar, monkeypatch):
    raio = {"nome": "Raio Ardente", "custo_mana": 3, "dado": "2d6", "descricao": "", "nivel_magia": 2}
    povoar(criar_ficha("Varis", grupo=True, classe="mago", nivel=3, inteligencia=16, mana=20, habilidades=[raio]),
           criar_ficha("Vaca", vida=45), criar_ficha("Boi", vida=18))
    iniciar_combate(["Varis", "Vaca", "Boi"])
    acertos = iter([True, False, False])
    monkeypatch.setattr(td, "_rolar_ataque_magico", lambda *a: (next(acertos), False, "\n   ataque"))
    td.use_ability("Varis", "Raio Ardente", "Vaca, Boi", end_turn=False)
    e = next(e for e in memory.campaign["combat_state"]["log"] if e["type"] == "ability")
    hp = _ch("Vaca")["sheet"]["vida_atual"]
    assert f"Vaca: 2 raios, 1 acertou, {e['total']} de dano, HP 45→{hp}/45" in e["msg"], e["msg"]
    assert e["msg"].endswith("Boi: 1 raio, errou") and " em Vaca" not in e["msg"]


def test_a_cura_diz_a_vida_de_quem_recebeu(grupo, povoar):
    _ch("Kael")["habilidades"].append({"nome": "Curar Ferimentos", "custo_mana": 2, "dado": "1d8", "descricao": ""})
    povoar(criar_ficha("Bram", grupo=True, vida=26))
    _ch("Bram")["sheet"]["vida_atual"] = 10
    iniciar_combate(["Kael", "Bram", "Prefeito"])
    td.use_ability("Kael", "Curar Ferimentos", "Bram", end_turn=False)
    msg = next(e["msg"] for e in memory.campaign["combat_state"]["log"] if e["type"] == "ability")
    assert f"Bram: HP 10→{_ch('Bram')['sheet']['vida_atual']}/26" in msg


# ── Expulsar Mortos-Vivos e Ataque Imprudente ─────────────────────────────

def _trava(nome="Kael"):
    ch = _ch(nome)
    return resolucao.sem_quem_expulsar(ch, ch["habilidades"][0])


def test_expulsar_diz_no_cartao_por_que_nao_da(grupo, povoar):
    iniciar_combate(["Kael", "Prefeito"])
    assert _trava() == "nenhum inimigo aqui é morto-vivo"
    r = td.combat_action("ability", "Kael", ability="Expulsar Mortos-Vivos")
    assert not r["ok"] and "nenhum inimigo aqui é morto-vivo" in r["message"]
    # Energia necrótica no nome basta, mesmo com o tipo errado na ficha.
    povoar(criar_ficha("Vaca Necrótica", tipo="monstrosity"))
    iniciar_combate(["Kael", "Vaca Necrótica"])
    assert _trava() == ""


def test_movimento_imprudente_vira_ataque_imprudente():
    from rpg.memory import _migrate_sheet_fields
    ch = {"name": "Bram", "habilidades": [{"nome": "Movimento Imprudente", "descricao": "x", "custo_mana": 0}]}
    _migrate_sheet_fields(ch)
    assert ch["habilidades"][0]["nome"] == "Ataque Imprudente"
    assert "não é um movimento" in ch["habilidades"][0]["descricao"]
    assert "Movimento Imprudente" not in str(td.CLASS_FEATURE_DESCS)


# ── Quem morre na cena ────────────────────────────────────────────────────

def test_o_fechamento_registra_quem_morreu(grupo):
    texto = "Kael ergue a maça, e o Prefeito cai sem vida.\n[[registro]]\nmorreu: Prefeito — executado; Kael\n[[/registro]]"
    limpo, r = epilogo.processar(texto)
    assert _ch("Prefeito")["status"] == "morto" and _ch("Prefeito")["sheet"]["vida_atual"] == 0
    assert "Prefeito morreu." in r["avisos"] and "registro" not in limpo
    assert not epilogo.registrar_morte("Kael") and _ch("Kael")["status"] != "morto"     # herói morre pelas regras
    assert not epilogo.registrar_morte("Prefeito")                                      # uma vez só


def test_o_decision_diz_quem_morreu(grupo, monkeypatch):
    from rpg import decisao
    import server
    feitas = {}

    def _perguntar(texto, chave, perguntas, prazo):
        feitas.update(perguntas)
        return {k: 0.79 if k == "morreu_1" else 0.95 for k in perguntas}
    monkeypatch.setattr(decisao, "_perguntar", _perguntar)
    r = decisao.missoes("j", "n", "k", [], nova=False, vivos=["Prefeito", "Odo"])
    assert r["morreram"] == ["Prefeito"] and "Prefeito está MORTO" in feitas["morreu_0"]
    tools.save_character("Odo", "o moleiro", status="morto")
    assert server._vivos_a_conferir(["Prefeito", "Odo"]) == ["Prefeito"]
    registro = {"avisos": []}
    server._registrar_mortes(registro, r["morreram"])
    assert registro["avisos"] == ["Prefeito morreu."] and _ch("Prefeito")["status"] == "morto"


def test_a_correcao_nao_rola_o_dado_de_novo():
    import server
    pedido = server._build_correction_prompt(["Narrou uma condição"], {"social_check"})
    assert "NÃO devem ser chamadas novamente: social_check" in pedido
