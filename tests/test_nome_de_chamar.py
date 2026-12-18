"""
test_nome_de_chamar.py

Quem a narração cita (server._citados_no_texto), para as condições e para o
morto agindo como vivo.

A regra antiga era "nome inteiro, ou a primeira palavra se tiver 4 letras ou
mais". Errava dos dois lados:
  • "Capitão Varn": "o capitão" contava como o Varn, e "Varn" não contava;
  • "Nyx Sombria": "Nyx" (3 letras) não contava.
Agora conta o nome de chamar: a primeira palavra que não é título nem
artigo. Com 3 letras, só escrito como nome (com maiúscula); com 2 ou menos,
não conta.
"""
import pytest

import server


def _citados(texto, *nomes):
    return [c["name"] for c in server._citados_no_texto(texto, [{"name": n} for n in nomes])]


@pytest.mark.parametrize("nome, chamar", [
    ("Capitão Varn", "Varn"),
    ("Lady Selene", "Selene"),
    ("O Velho Tom", "Tom"),
    ("Irmã Mirela da Luz", "Mirela"),
    ("Dr. Halvard", "Halvard"),
    ("Kaelen Vane", "Kaelen"),
    ("Nyx", "Nyx"),
    ("O Velho", None),
    ("A Rainha", None),
])
def test_nome_de_chamar(nome, chamar):
    assert server._nome_de_chamar(nome) == chamar


def test_titulo_sozinho_nao_cita():
    assert _citados("O capitão ergue a espada.", "Capitão Varn") == []
    assert _citados("Varn ergue a espada.", "Capitão Varn") == ["Capitão Varn"]
    assert _citados("O Capitão Varn ergue a espada.", "Capitão Varn") == ["Capitão Varn"]


def test_nome_de_tres_letras_conta_com_maiuscula():
    assert _citados("Nyx desliza até a fogueira.", "Nyx Sombria") == ["Nyx Sombria"]
    assert _citados("— Fujam! — grita Nyx.", "Nyx Sombria") == ["Nyx Sombria"]
    # Em minúscula é palavra, não nome: "sol" não é a Sol Dourada.
    assert _citados("O sol nasce sobre a estrada.", "Sol Dourada") == []
    assert _citados("Sol acena da carroça.", "Sol Dourada") == ["Sol Dourada"]


def test_nome_de_duas_letras_nao_conta_sozinho():
    assert _citados("Bo ri alto.", "Bo Ferreiro") == []
    assert _citados("Bo Ferreiro ri alto.", "Bo Ferreiro") == ["Bo Ferreiro"]


def test_nome_de_quatro_letras_como_antes():
    assert _citados("kaelen sorri; os kaelens do norte...", "Kaelen Vane") == ["Kaelen Vane"]
    assert _citados("Kaelen sorri.", "Kaelen Vane") == ["Kaelen Vane"]


def test_titulo_nao_confunde_dois_capitaes():
    nomes = ("Capitão Varn", "Capitão Oryn")
    assert _citados("Oryn grita ordens; o capitão do porto observa.", *nomes) == ["Capitão Oryn"]
