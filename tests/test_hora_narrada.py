"""
test_hora_narrada.py

O relógio não contradiz a narração.

O jogador escreveu "no raiar do sol vamos para Oakhaven"; o mestre narrou o
amanhecer e o sol subindo ao zênite, e a barra mostrou "Dia 1, 22h": o relógio
só anda por duração, e a conta de horas do mestre estava errada. Agora a hora
que a narração MOSTRA é o ponto de chegada do relógio (rpg/hora_narrada.py), e
a linha `tempo:` aceita "até o amanhecer".
"""
import pytest

from rpg import epilogo, hora_narrada, memory
from rpg import tools_dnd as td

from conftest import criar_ficha

DO_JOGADOR = (
    "Os olhares se cruzam, firmes. **O amanhecer rompe na Floresta Sussurrante** com uma luz pálida. "
    "Conforme as horas avançam e o sol sobe ao zênite, a estrada se abre para Oakhaven.")


@pytest.fixture
def mesa(campanha, povoar):
    povoar(criar_ficha("Aelin", grupo=True))
    memory.campaign["dnd_mode"] = True
    memory.campaign["relogio"] = {"dia": 1, "hora": 20}
    memory.campaign["combat_state"] = {"is_active": False}
    return memory.campaign


def _turno(texto, tempo="", antes=None, **kw):
    antes = td._agora_em_horas() if antes is None else antes
    bloco = f"\n\n[[registro]]\ntempo: {tempo}\n[[/registro]]" if tempo else ""
    return epilogo.processar(texto + bloco, relogio_antes=antes, **kw)


def _hora():
    r = memory.campaign["relogio"]
    return r["dia"], r["hora"]


def test_o_caso_do_jogador(mesa):
    """20h + "2h de viagem" dava 22h embaixo do sol a pino."""
    _, r = _turno(DO_JOGADOR, "2h — viagem até Oakhaven")
    assert _hora() == (2, 12)
    assert any("a narração chegou a" in f for f in r["feitos"])


def test_sem_a_linha_de_tempo_o_acontecimento_basta(mesa):
    _turno("O sol nasce sobre a estrada, e vocês partem.")
    assert _hora() == (2, 6)


@pytest.mark.parametrize("texto, dia, hora", [
    ("No raiar do sol, vocês partem para Oakhaven.", 2, 6),
    ("Na manhã seguinte, a caravana parte.", 2, 8),
    ("O sol da manhã banha a sala.", 2, 8),
    ("A meia-noite chega, e já é meia-noite quando o sino toca.", 2, 0),
    ("O sol nasce. Vocês andam o dia todo, e a noite cai sobre a vila.", 2, 20),
])
def test_anda_ate_a_hora_narrada(mesa, texto, dia, hora):
    _turno(texto)
    assert _hora() == (dia, hora)


@pytest.mark.parametrize("texto", [
    '"O sol nasce cedo aqui", diz a estalajadeira.',
    "— O sol nasce cedo aqui — diz a estalajadeira.",
    "Ao amanhecer, vocês partirão para a torre.",
    "Antes do amanhecer, o plano precisa estar pronto.",
    "O que o grupo deseja fazer ao amanhecer?",
    "A batalha da manhã passada ainda dói.",
    "Ela promete voltar quando o sol nascer.",
    "Os olhos dela brilham como o sol da manhã.",
    "A flor só floresce à noite, sob o sol nenhum.",
    "Mais tarde, ninguém saberia dizer quem falou primeiro.",
])
def test_o_que_nao_e_agora_nao_mexe_no_relogio(mesa, texto):
    _turno(texto)
    assert _hora() == (1, 20)


def test_mencao_solta_so_vale_se_o_tempo_andou(mesa):
    memory.campaign["relogio"] = {"dia": 1, "hora": 10}
    _turno("A tarde quente pesa sobre a praça.")
    assert _hora() == (1, 10)
    _turno("A tarde quente pesa sobre a praça.", "1h — a feira")
    assert _hora() == (1, 15)


def test_relogio_de_acordo_fica_como_esta(mesa):
    _turno("A noite cai sobre Valenport.", "1h — o jantar")
    assert _hora() == (1, 21)


def test_o_mestre_que_passou_um_pouco_da_hora_nao_perde_um_dia(mesa):
    _turno("O amanhecer rompe na mata.", "14h — a vigília e a marcha")
    assert _hora() == (2, 10)


def test_o_descanso_da_tela_nao_conta_duas_noites(mesa):
    """A tela já levou o relógio às 6h; o mestre narra a noite que passou."""
    memory.campaign["relogio"] = {"dia": 2, "hora": 6}
    _turno("A noite cai, e o sono vem. Na manhã seguinte, o sol nasce dourado.",
           antes=td._agora_em_horas() - 8)
    assert _hora() == (2, 6)


def test_a_correcao_do_verificador_nao_anda_outro_dia(mesa):
    antes = td._agora_em_horas()
    _, primeiro = _turno(DO_JOGADOR, "2h — viagem", antes=antes)
    _turno(DO_JOGADOR, "2h — viagem", antes=antes, anterior=primeiro)
    assert _hora() == (2, 12)


def test_em_combate_e_sem_a_hora_de_antes_nao_confere(mesa):
    epilogo.processar("O sol nasce sobre a estrada.")
    assert _hora() == (1, 20)
    memory.campaign["combat_state"] = {"is_active": True}
    _turno("O sol nasce sobre a estrada.")
    assert _hora() == (1, 20)


@pytest.mark.parametrize("linha, dia, hora", [
    ("até o amanhecer — a vigília", 2, 6), ("até o raiar do sol", 2, 6),
    ("até as 6h — a marcha", 2, 6), ("até às 23h", 1, 23),
    ("até o meio-dia — a estrada", 2, 12), ("até a meia-noite", 2, 0),
    ("até a manhã seguinte", 2, 8),
])
def test_a_linha_de_tempo_aceita_a_hora_de_chegada(mesa, linha, dia, hora):
    r = epilogo.aplicar({"tempo": [linha]}, "A cena segue.")
    assert _hora() == (dia, hora), r


def test_ate_sem_hora_do_dia_continua_recusado(mesa):
    r = epilogo.aplicar({"tempo": ["até a ponte"]}, "A cena segue.")
    assert _hora() == (1, 20) and r["recusados"]


def test_a_pergunta_com_agora_que_vale(mesa):
    assert hora_narrada.horas_citadas("O que fazem agora que o dia amanheceu?") == [("amanhecer", 3)]


def test_o_servidor_passa_a_hora_de_antes():
    from pathlib import Path
    fonte = (Path(__file__).resolve().parent.parent / "server.py").read_text(encoding="utf-8")
    assert "relogio_antes=_relogio_antes" in fonte
    assert fonte.index("_relogio_antes = _agora_em_horas()") < fonte.index("relogio_antes=_relogio_antes")


def test_missao_repetida_e_recado_so_do_mestre(mesa):
    from rpg.tools import add_quest
    add_quest("Jornada até Oakhaven", "Ir até a cidade.")
    assert add_quest("Jornada até Oakhaven", "Ir até a cidade.").startswith("[[llm]]Aviso: Já existe")
