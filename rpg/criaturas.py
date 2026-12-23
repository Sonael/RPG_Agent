"""
criaturas.py
As feras e servos que um personagem do grupo traz para a luta: a Forma
Selvagem do druida e as invocações (Conjurar Animais, Convocar Familiar,
Encontrar Montaria, Animar Mortos).

POR QUE EXISTE
──────────────
Os monstros do jogo vêm do Open5e (spawn_monster), pela rede. A Forma
Selvagem e as invocações não podem depender disso: o druida vira lobo no meio
da luta, e a luta não espera a rede. Aqui ficam as fichas do SRD 5.1 das
criaturas que essas regras usam, no mesmo formato que spawn_monster grava.

`ataques` segue o formato de _extract_monster_attacks: o dado sem o bônus,
porque attack_roll soma o modificador do atributo.
"""
from __future__ import annotations

import copy

from rpg.itens import equipamentos_vazios

# nd: o nível de desafio, como fração ("1/4") ou inteiro.
# voa/nada: a Forma Selvagem só libera essas formas em níveis maiores.
FICHAS: dict[str, dict] = {
    # ── Feras de Forma Selvagem e de Conjurar Animais ────────────────────
    "lobo": {"nome": "Lobo", "nd": "1/4", "tipo": "beast", "ca": 13, "pv": 11,
             "atr": (12, 15, 12, 3, 12, 6),
             "ataques": [{"nome": "mordida", "dado": "2d4", "tipo": "piercing",
                          "derruba": {"salvaguarda": "forca", "cd": 11}}],
             "tracos": ["matilha"],
             "nota": "Táticas de Matilha: vantagem com um aliado ao lado do alvo."},
    "pantera": {"nome": "Pantera", "nd": "1/4", "tipo": "beast", "ca": 12, "pv": 13,
                "atr": (14, 15, 10, 3, 14, 7),
                "ataques": [{"nome": "mordida", "dado": "1d6", "tipo": "piercing"},
                            {"nome": "garra", "dado": "1d4", "tipo": "slashing",
                             "investida": {"derruba": {"salvaguarda": "forca", "cd": 12}}}],
                "nota": "Bote: depois de andar no turno, a garra derruba (FOR CD 12)."},
    "urso negro": {"nome": "Urso-Negro", "nd": "1/2", "tipo": "beast", "ca": 11, "pv": 19,
                   "atr": (15, 10, 14, 2, 12, 7), "multiataque": 2,
                   "ataques": [{"nome": "mordida", "dado": "1d6", "tipo": "piercing"},
                               {"nome": "garras", "dado": "2d4", "tipo": "slashing"}]},
    "macaco": {"nome": "Macaco", "nd": "1/2", "tipo": "beast", "ca": 12, "pv": 19,
               "atr": (16, 14, 14, 6, 12, 7), "multiataque": 2,
               "ataques": [{"nome": "punho", "dado": "1d6", "tipo": "bludgeoning"}]},
    "urso pardo": {"nome": "Urso-Pardo", "nd": "1", "tipo": "beast", "ca": 11, "pv": 34,
                   "atr": (19, 10, 16, 2, 13, 7), "multiataque": 2,
                   "ataques": [{"nome": "mordida", "dado": "1d8", "tipo": "piercing"},
                               {"nome": "garras", "dado": "2d6", "tipo": "slashing"}]},
    "lobo atroz": {"nome": "Lobo Atroz", "nd": "1", "tipo": "beast", "ca": 14, "pv": 37,
                   "atr": (17, 15, 15, 3, 12, 7),
                   "ataques": [{"nome": "mordida", "dado": "2d6", "tipo": "piercing",
                                "derruba": {"salvaguarda": "forca", "cd": 13}}],
                   "tracos": ["matilha"],
                   "nota": "Táticas de Matilha: vantagem com um aliado ao lado do alvo."},
    "aranha gigante": {"nome": "Aranha Gigante", "nd": "1", "tipo": "beast", "ca": 14, "pv": 26,
                       "atr": (14, 16, 12, 2, 11, 4),
                       "ataques": [{"nome": "mordida", "dado": "1d8", "tipo": "piercing",
                                    "rider": {"salvaguarda": "constituicao", "cd": 11, "dado": "2d8", "tipo": "poison", "metade": True}}]},
    "urso polar": {"nome": "Urso-Polar", "nd": "2", "tipo": "beast", "ca": 12, "pv": 42,
                   "atr": (20, 10, 16, 2, 13, 7), "multiataque": 2,
                   "ataques": [{"nome": "mordida", "dado": "1d8", "tipo": "piercing"},
                               {"nome": "garras", "dado": "2d6", "tipo": "slashing"}]},
    "aguia gigante": {"nome": "Águia Gigante", "nd": "1", "tipo": "beast", "ca": 13, "pv": 26,
                      "atr": (16, 17, 13, 8, 14, 10), "multiataque": 2, "voa": True,
                      "ataques": [{"nome": "bico", "dado": "1d6", "tipo": "piercing"},
                                  {"nome": "garras", "dado": "2d6", "tipo": "slashing"}]},
    "crocodilo": {"nome": "Crocodilo", "nd": "1/2", "tipo": "beast", "ca": 12, "pv": 19,
                  "atr": (15, 10, 13, 2, 10, 5), "nada": True,
                  "ataques": [{"nome": "mordida", "dado": "1d10", "tipo": "piercing",
                               "agarra": {"cd": 12, "contido": True}}]},

    # ── Familiares (Convocar Familiar): não atacam ──────────────────────
    "coruja": {"nome": "Coruja", "nd": "0", "tipo": "beast", "ca": 11, "pv": 1,
               "atr": (3, 13, 8, 2, 12, 7), "voa": True, "nao_ataca": True, "ataques": [{"nome": "garras", "dado": "1d1", "tipo": "slashing"}]},
    "gato": {"nome": "Gato", "nd": "0", "tipo": "beast", "ca": 12, "pv": 2,
             "atr": (3, 15, 10, 3, 12, 7), "nao_ataca": True, "ataques": [{"nome": "garras", "dado": "1d1", "tipo": "slashing"}]},
    "corvo": {"nome": "Corvo", "nd": "0", "tipo": "beast", "ca": 12, "pv": 1,
              "atr": (2, 14, 8, 2, 12, 6), "voa": True, "nao_ataca": True, "ataques": [{"nome": "bico", "dado": "1d1", "tipo": "piercing"}]},
    "morcego": {"nome": "Morcego", "nd": "0", "tipo": "beast", "ca": 12, "pv": 1,
                "atr": (2, 15, 8, 2, 12, 4), "voa": True, "nao_ataca": True, "ataques": [{"nome": "mordida", "dado": "1d1", "tipo": "piercing"}]},
    "rato": {"nome": "Rato", "nd": "0", "tipo": "beast", "ca": 10, "pv": 1,
             "atr": (2, 11, 9, 2, 10, 4), "nao_ataca": True, "ataques": [{"nome": "mordida", "dado": "1d1", "tipo": "piercing"}]},
    "aranha": {"nome": "Aranha", "nd": "0", "tipo": "beast", "ca": 12, "pv": 1,
               "atr": (2, 14, 8, 1, 10, 2), "nao_ataca": True, "ataques": [{"nome": "mordida", "dado": "1d1", "tipo": "piercing"}]},

    # ── Pacto da Corrente (Encontrar Familiar Aprimorado) ───────────────
    "diabrete": {"nome": "Diabrete", "nd": "1", "tipo": "fiend", "ca": 13, "pv": 10,
                 "atr": (6, 17, 13, 11, 12, 14), "voa": True,
                 "ataques": [{"nome": "ferrão", "dado": "1d4", "tipo": "piercing",
                              "rider": {"salvaguarda": "constituicao", "cd": 11, "dado": "3d6", "tipo": "poison", "metade": True}}],
                 "tracos": ["resistencia magica"], "imune_a": ["Envenenado"],
                 "resistencias": ["cold"], "imunidades": ["fire", "poison"]},
    "pseudodragao": {"nome": "Pseudodragão", "nd": "1/4", "tipo": "dragon", "ca": 13, "pv": 7,
                     "atr": (6, 15, 13, 10, 12, 10), "voa": True,
                     "ataques": [{"nome": "mordida", "dado": "1d4", "tipo": "piercing"},
                                 {"nome": "ferrão", "dado": "1d4", "tipo": "piercing",
                                  "rider": {"salvaguarda": "constituicao", "cd": 11, "condicao": "Envenenado"}}],
                     "tracos": ["resistencia magica"]},
    "quasit": {"nome": "Quasit", "nd": "1", "tipo": "fiend", "ca": 13, "pv": 7,
               "atr": (5, 17, 10, 7, 10, 10),
               "ataques": [{"nome": "garras", "dado": "1d4", "tipo": "slashing",
                            "rider": {"salvaguarda": "constituicao", "cd": 10, "dado": "2d4", "tipo": "poison",
                                      "metade": False, "condicao": "Envenenado", "duracao": 10,
                                      "repete": True}}],
               "tracos": ["resistencia magica"], "imune_a": ["Envenenado"],
               "resistencias": ["cold", "fire", "lightning"], "imunidades": ["poison"]},

    # ── Montarias (Encontrar Montaria) ──────────────────────────────────
    "cavalo de guerra": {"nome": "Cavalo de Guerra", "nd": "1/2", "tipo": "celestial", "ca": 11, "pv": 19,
                         "atr": (18, 12, 13, 6, 12, 7),
                         "ataques": [{"nome": "cascos", "dado": "2d6", "tipo": "bludgeoning",
                                      "investida": {"derruba": {"salvaguarda": "forca", "cd": 14}}}]},
    "ponei": {"nome": "Pônei", "nd": "1/8", "tipo": "celestial", "ca": 10, "pv": 11,
              "atr": (15, 10, 13, 6, 11, 7),
              "ataques": [{"nome": "cascos", "dado": "2d4", "tipo": "bludgeoning"}]},

    # ── Elementais (Conjurar Elemental), ND 5 ───────────────────────────
    "elemental do ar": {"nome": "Elemental do Ar", "nd": "5", "tipo": "elemental", "ca": 15, "pv": 90,
                        "atr": (14, 20, 14, 6, 10, 6), "multiataque": 2, "voa": True,
                        "ataques": [{"nome": "pancada", "dado": "2d8", "tipo": "bludgeoning"}],
                        "imune_a": ["Exausto", "Agarrado", "Paralisado", "Petrificado", "Envenenado", "Caído", "Contido", "Inconsciente"],
                        "poderes": [{"nome": "Redemoinho", "dado": "3d8+2", "tipo_dano": "bludgeoning",
                                     "salvaguarda": "forca", "cd": 13, "metade": True,
                                     "condicao_se_falhar": "Caído", "recarga": 4,
                                     "descricao": "Recarga 4–6. O redemoinho varre as criaturas hostis num "
                                                  "cubo de 3 m ao seu redor: salvaguarda de Força CD 13; "
                                                  "falha: 3d8+2 de dano de concussão, arremessada e Caída; "
                                                  "sucesso: metade."}],
                        "resistencias": ["lightning", "thunder"],
                        "resistencias_nao_magicas": ["bludgeoning", "piercing", "slashing"],
                        "imunidades": ["poison"]},
    "elemental da terra": {"nome": "Elemental da Terra", "nd": "5", "tipo": "elemental", "ca": 17, "pv": 126,
                           "atr": (20, 8, 20, 5, 10, 5), "multiataque": 2,
                           "ataques": [{"nome": "pancada", "dado": "2d8", "tipo": "bludgeoning"}],
                           "vulnerabilidades": ["thunder"],
                           "imune_a": ["Exausto", "Paralisado", "Petrificado", "Envenenado", "Inconsciente"],
                           "resistencias_nao_magicas": ["bludgeoning", "piercing", "slashing"],
                           "imunidades": ["poison"]},
    "elemental do fogo": {"nome": "Elemental do Fogo", "nd": "5", "tipo": "elemental", "ca": 13, "pv": 102,
                          "atr": (10, 17, 16, 6, 10, 7), "multiataque": 2,
                          "ataques": [{"nome": "toque", "dado": "2d6", "tipo": "fire",
                                       "incendeia": {"dado": "1d10"}}],
                          "tracos": ["forma de fogo"], "imune_a": ["Exausto", "Agarrado", "Paralisado", "Petrificado", "Envenenado", "Caído", "Contido", "Inconsciente"],
                          "nota": "Forma de Fogo: quem o acerta de perto leva 1d10 de fogo; o toque incendeia.",
                          "resistencias_nao_magicas": ["bludgeoning", "piercing", "slashing"],
                          "imunidades": ["fire", "poison"]},
    "elemental da agua": {"nome": "Elemental da Água", "nd": "5", "tipo": "elemental", "ca": 14, "pv": 114,
                          "atr": (18, 14, 18, 5, 10, 8), "multiataque": 2, "nada": True,
                          "ataques": [{"nome": "pancada", "dado": "2d8", "tipo": "bludgeoning"}],
                          "imune_a": ["Exausto", "Agarrado", "Paralisado", "Petrificado", "Envenenado", "Caído", "Contido", "Inconsciente"],
                          "poderes": [{"nome": "Engolfar", "dado": "2d8+4", "tipo_dano": "bludgeoning",
                                       "salvaguarda": "forca", "cd": 15, "metade": False,
                                       "condicao_se_falhar": "Contido", "recarga": 4,
                                       "descricao": "Recarga 4–6. O elemental engolfa as criaturas hostis "
                                                    "num cubo de 3 m ao seu redor: salvaguarda de Força CD 15; "
                                                    "falha: 2d8+4 de dano de concussão e fica Contida dentro "
                                                    "dele."}],
                          "resistencias": ["acid"],
                          "resistencias_nao_magicas": ["bludgeoning", "piercing", "slashing"],
                          "imunidades": ["poison"]},
    # Conjurar Elemental no 6º círculo ou acima (ND 6).
    "perseguidor invisivel": {"nome": "Perseguidor Invisível", "nd": "6", "tipo": "elemental", "ca": 14,
                              "pv": 104, "atr": (16, 19, 14, 10, 15, 11), "multiataque": 2, "voa": True,
                              "invisivel": True, "imune_a": ["Exausto", "Agarrado", "Paralisado", "Petrificado", "Envenenado", "Caído", "Contido", "Inconsciente"],
                              "ataques": [{"nome": "pancada", "dado": "2d6", "tipo": "bludgeoning"}],
                              "resistencias_nao_magicas": ["bludgeoning", "piercing", "slashing"],
                              "imunidades": ["poison"]},

    # ── Conjurar Elementais Menores ─────────────────────────────────────
    "mefita de vapor": {"nome": "Mefita de Vapor", "nd": "1/4", "tipo": "elemental", "ca": 10, "pv": 21,
                        "atr": (5, 11, 10, 11, 10, 12), "voa": True,
                        "ataques": [{"nome": "garras", "dado": "1d4", "tipo": "slashing"}],
                        "imune_a": ["Envenenado"],
                        "poderes": [{"nome": "Sopro de Vapor", "dado": "4d6", "tipo_dano": "fire",
                                     "salvaguarda": "destreza", "cd": 10, "metade": True, "recarga": 6,
                                     "descricao": "Recarga 6. Cone de 4,5 m de vapor fervente: salvaguarda "
                                                  "de Destreza CD 10; 4d6 de dano de fogo, metade se passar."}],
                        "imunidades": ["fire", "poison"]},
    "mefita de magma": {"nome": "Mefita de Magma", "nd": "1/2", "tipo": "elemental", "ca": 11, "pv": 22,
                        "atr": (8, 12, 12, 7, 10, 10), "voa": True,
                        "ataques": [{"nome": "garras", "dado": "1d4", "tipo": "slashing"}],
                        "imune_a": ["Envenenado"],
                        "poderes": [{"nome": "Sopro de Fogo", "dado": "2d6", "tipo_dano": "fire",
                                     "salvaguarda": "destreza", "cd": 11, "metade": True, "recarga": 6,
                                     "descricao": "Recarga 6. Cone de 4,5 m de fogo: salvaguarda de Destreza "
                                                  "CD 11; 2d6 de dano de fogo, metade se passar."}],
                        "imunidades": ["fire", "poison"], "vulnerabilidades": ["cold"]},
    "gargula": {"nome": "Gárgula", "nd": "2", "tipo": "elemental", "ca": 15, "pv": 52,
                "atr": (15, 11, 16, 6, 11, 7), "multiataque": 2, "voa": True,
                "ataques": [{"nome": "mordida", "dado": "1d6", "tipo": "piercing"},
                            {"nome": "garras", "dado": "1d6", "tipo": "slashing"}],
                "imune_a": ["Exausto", "Petrificado", "Envenenado"],
                "resistencias_nao_magicas": ["bludgeoning", "piercing", "slashing"], "imunidades": ["poison"]},
    # ── Conjurar Seres da Floresta ──────────────────────────────────────
    "driade": {"nome": "Dríade", "nd": "1", "tipo": "fey", "ca": 16, "pv": 22,
               "atr": (10, 12, 11, 14, 15, 18),
               "ataques": [{"nome": "clava", "dado": "1d8", "tipo": "bludgeoning"}],
               "tracos": ["resistencia magica"]},
    "satiro": {"nome": "Sátiro", "nd": "1/2", "tipo": "fey", "ca": 14, "pv": 31,
               "atr": (12, 16, 11, 12, 10, 14),
               "ataques": [{"nome": "cabeçada", "dado": "2d4", "tipo": "bludgeoning"},
                           {"nome": "espada curta", "dado": "1d6", "tipo": "piercing"}],
               "tracos": ["resistencia magica"]},
    "sprite": {"nome": "Sprite", "nd": "1/4", "tipo": "fey", "ca": 15, "pv": 2,
               "atr": (3, 18, 10, 14, 13, 11), "voa": True,
               "ataques": [{"nome": "espada longa", "dado": "1d1", "tipo": "slashing"},
                           {"nome": "arco curto", "dado": "1d1", "tipo": "piercing", "ranged": True,
                            "rider": {"salvaguarda": "constituicao", "cd": 10, "condicao": "Envenenado",
                                      "duracao": 10}}]},
    # ── Conjurar Fada (espírito feérico em forma de fera, ND até 6) ─────
    "mamute": {"nome": "Mamute", "nd": "6", "tipo": "beast", "ca": 13, "pv": 126,
               "atr": (24, 9, 21, 3, 11, 6),
               "ataques": [{"nome": "chifrada", "dado": "4d8", "tipo": "piercing",
                            "investida": {"derruba": {"salvaguarda": "forca", "cd": 18}}},
                           {"nome": "pisoteio", "dado": "4d10", "tipo": "bludgeoning"}]},
    "gorila gigante": {"nome": "Gorila Gigante", "nd": "7", "tipo": "beast", "ca": 12, "pv": 157,
                       "atr": (23, 14, 18, 7, 12, 7), "multiataque": 2,
                       "ataques": [{"nome": "punho", "dado": "3d10", "tipo": "bludgeoning"},
                                   {"nome": "rocha", "dado": "7d6", "tipo": "bludgeoning", "ranged": True}]},
    "tiranossauro": {"nome": "Tiranossauro", "nd": "8", "tipo": "beast", "ca": 13, "pv": 136,
                     "atr": (25, 10, 19, 2, 12, 9), "multiataque": 2,
                     "ataques": [{"nome": "mordida", "dado": "4d12", "tipo": "piercing",
                                  "agarra": {"cd": 17, "contido": True}},
                                 {"nome": "cauda", "dado": "3d8", "tipo": "bludgeoning"}]},
    # ── Conjurar Celestial ─────────────────────────────────────────────
    "couatl": {"nome": "Couatl", "nd": "4", "tipo": "celestial", "ca": 19, "pv": 97,
               "atr": (16, 20, 17, 18, 20, 18), "voa": True,
               "ataques": [{"nome": "mordida", "dado": "1d6", "tipo": "piercing",
                            "rider": {"salvaguarda": "constituicao", "cd": 13, "condicao": "Envenenado"}},
                           {"nome": "constrição", "dado": "2d6", "tipo": "bludgeoning",
                            "agarra": {"cd": 15, "contido": True}}],
               "tracos": ["armas magicas"],
               "resistencias": ["radiant"], "resistencias_nao_magicas": ["bludgeoning", "piercing", "slashing"],
               "imunidades": ["psychic"]},
    "unicornio": {"nome": "Unicórnio", "nd": "5", "tipo": "celestial", "ca": 12, "pv": 67,
                  "atr": (18, 14, 15, 11, 17, 16), "multiataque": 2,
                  "ataques": [{"nome": "cascos", "dado": "2d6", "tipo": "bludgeoning"},
                              {"nome": "chifre", "dado": "1d8", "tipo": "piercing",
                               "investida": {"dado": "2d8", "tipo": "piercing",
                                             "derruba": {"salvaguarda": "forca", "cd": 15}}}],
                  "tracos": ["resistencia magica", "armas magicas"],
                  "imune_a": ["Enfeitiçado", "Paralisado", "Envenenado"], "imunidades": ["poison"],
                  "poderes": [{"nome": "Toque Curativo", "dado": "2d8+2", "usos_dia": 3,
                               "descricao": "Toca outra criatura com o chifre: ela recupera 2d8+2 pontos "
                                            "de vida (cura). Três vezes por dia."}]},
    # ── Inseto Gigante ─────────────────────────────────────────────────
    "centopeia gigante": {"nome": "Centopeia Gigante", "nd": "1/4", "tipo": "beast", "ca": 13, "pv": 4,
                          "atr": (5, 14, 12, 1, 7, 3),
                          "ataques": [{"nome": "mordida", "dado": "1d4", "tipo": "piercing",
                                       "rider": {"salvaguarda": "constituicao", "cd": 11, "dado": "3d6", "tipo": "poison", "metade": False}}]},
    "vespa gigante": {"nome": "Vespa Gigante", "nd": "1/2", "tipo": "beast", "ca": 12, "pv": 13,
                      "atr": (10, 14, 10, 1, 10, 3), "voa": True,
                      "ataques": [{"nome": "ferrão", "dado": "1d6", "tipo": "piercing",
                                   "rider": {"salvaguarda": "constituicao", "cd": 11, "dado": "3d6", "tipo": "poison", "metade": True}}]},
    "escorpiao gigante": {"nome": "Escorpião Gigante", "nd": "3", "tipo": "beast", "ca": 15, "pv": 52,
                          "atr": (15, 13, 15, 1, 9, 3), "multiataque": 3,
                          "ataques": [{"nome": "garra", "dado": "1d8", "tipo": "bludgeoning",
                                       "agarra": {"cd": 12}},
                                      {"nome": "ferrão", "dado": "1d10", "tipo": "piercing",
                                       "rider": {"salvaguarda": "constituicao", "cd": 12, "dado": "4d10", "tipo": "poison", "metade": True}}]},
    # ── Animar Objetos ─────────────────────────────────────────────────
    "objeto miudo": {"nome": "Objeto Animado Miúdo", "nd": "0", "tipo": "construct", "ca": 18, "pv": 20,
                     "atr": (4, 18, 10, 3, 3, 1),
                     "ataques": [{"nome": "pancada", "dado": "1d4", "tipo": "bludgeoning"}],
                     "imune_a": ["Cego", "Enfeitiçado", "Surdo", "Exausto", "Amedrontado", "Paralisado", "Petrificado", "Envenenado"]},
    "objeto pequeno": {"nome": "Objeto Animado Pequeno", "nd": "0", "tipo": "construct", "ca": 16, "pv": 25,
                       "atr": (6, 14, 10, 3, 3, 1),
                       "ataques": [{"nome": "pancada", "dado": "1d8", "tipo": "bludgeoning"}],
                     "imune_a": ["Cego", "Enfeitiçado", "Surdo", "Exausto", "Amedrontado", "Paralisado", "Petrificado", "Envenenado"]},
    "objeto medio": {"nome": "Objeto Animado Médio", "nd": "0", "tipo": "construct", "ca": 13, "pv": 40,
                     "atr": (10, 12, 10, 3, 3, 1),
                     "ataques": [{"nome": "pancada", "dado": "2d6", "tipo": "bludgeoning"}],
                     "imune_a": ["Cego", "Enfeitiçado", "Surdo", "Exausto", "Amedrontado", "Paralisado", "Petrificado", "Envenenado"]},
    "objeto grande": {"nome": "Objeto Animado Grande", "nd": "0", "tipo": "construct", "ca": 10, "pv": 50,
                      "atr": (14, 10, 10, 3, 3, 1),
                      "ataques": [{"nome": "pancada", "dado": "2d10", "tipo": "bludgeoning"}],
                     "imune_a": ["Cego", "Enfeitiçado", "Surdo", "Exausto", "Amedrontado", "Paralisado", "Petrificado", "Envenenado"]},
    "objeto enorme": {"nome": "Objeto Animado Enorme", "nd": "0", "tipo": "construct", "ca": 10, "pv": 80,
                      "atr": (18, 6, 10, 3, 3, 1),
                      "ataques": [{"nome": "pancada", "dado": "2d12", "tipo": "bludgeoning"}],
                     "imune_a": ["Cego", "Enfeitiçado", "Surdo", "Exausto", "Amedrontado", "Paralisado", "Petrificado", "Envenenado"]},
    # ── Criar Mortos-Vivos ─────────────────────────────────────────────
    "carnical": {"nome": "Carniçal", "nd": "1", "tipo": "undead", "ca": 12, "pv": 22,
                 "atr": (13, 15, 10, 7, 10, 6), "multiataque": 2,
                 "ataques": [{"nome": "mordida", "dado": "2d6", "tipo": "piercing"},
                             {"nome": "garras", "dado": "2d4", "tipo": "slashing",
                              "rider": {"salvaguarda": "constituicao", "cd": 10, "condicao": "Paralisado",
                                        "duracao": 10, "repete": True, "exceto_tipos": ["morto-vivo"],
                                        "exceto_elfos": True}}],
                 "imune_a": ["Enfeitiçado", "Exausto", "Envenenado"],
                 "imunidades": ["poison"]},

    # ── Mortos-vivos (Animar Mortos) ────────────────────────────────────
    "esqueleto": {"nome": "Esqueleto", "nd": "1/4", "tipo": "undead", "ca": 13, "pv": 13,
                  "atr": (10, 14, 15, 6, 8, 5),
                  "ataques": [{"nome": "espada curta", "dado": "1d6", "tipo": "piercing"},
                              {"nome": "arco curto", "dado": "1d6", "tipo": "piercing", "ranged": True}],
                  "vulnerabilidades": ["bludgeoning"], "imunidades": ["poison"],
                  "imune_a": ["Exausto", "Envenenado"]},
    "zumbi": {"nome": "Zumbi", "nd": "1/4", "tipo": "undead", "ca": 8, "pv": 22,
              "atr": (13, 6, 16, 3, 6, 5),
              "ataques": [{"nome": "pancada", "dado": "1d6", "tipo": "bludgeoning"}],
              "tracos": ["fortitude"], "imune_a": ["Envenenado"],
              "nota": "Fortitude Morta-Viva: o golpe que o derrubaria pede CON 5 + dano (não vale radiante nem crítico).",
              "imunidades": ["poison"]},

    # ── As que saem de um item (rpg/itens_em_uso.py) ─────────────────────
    # `de_item`: não entram nas listas da Forma Selvagem, da Polimorfia nem do
    # Companheiro Animal. Quem as traz é a Bolsa de Truques, a estatueta, a
    # trompa ou o cajado.
    "berserker": {"nome": "Berserker", "nd": "2", "tipo": "humanoid", "ca": 13, "pv": 67, "de_item": True,
                  "atr": (16, 12, 17, 9, 11, 9),
                  "ataques": [{"nome": "machado grande", "dado": "1d12", "tipo": "slashing"}]},
    "djinni": {"nome": "Djinni", "nd": "11", "tipo": "elemental", "ca": 17, "pv": 161, "de_item": True,
               "atr": (21, 15, 22, 15, 16, 20), "multiataque": 3, "voa": True,
               "ataques": [{"nome": "cimitarra", "dado": "2d6", "tipo": "slashing"}],
               "imunidades": ["lightning", "thunder"], "visao_no_escuro": 36},
    "serpente constritora gigante": {
        "nome": "Serpente Constritora Gigante", "nd": "2", "tipo": "beast", "ca": 12, "pv": 60, "de_item": True,
        "atr": (19, 14, 12, 1, 10, 3), "nada": True,
        "ataques": [{"nome": "constrição", "dado": "2d8", "tipo": "bludgeoning", "agarra": {"cd": 16, "contido": True}},
                    {"nome": "mordida", "dado": "2d6", "tipo": "piercing"}]},
    "grifo": {"nome": "Grifo", "nd": "2", "tipo": "monstrosity", "ca": 12, "pv": 59, "de_item": True,
              "atr": (18, 15, 16, 2, 13, 8), "multiataque": 2, "voa": True, "montaria": True, "visao_no_escuro": 18,
              "ataques": [{"nome": "garras", "dado": "2d6", "tipo": "slashing"},
                          {"nome": "bico", "dado": "1d8", "tipo": "piercing"}]},
    "mosca gigante": {"nome": "Mosca Gigante", "nd": "0", "tipo": "beast", "ca": 11, "pv": 19, "de_item": True,
                      "atr": (14, 13, 13, 2, 10, 3), "voa": True, "montaria": True, "nao_ataca": True,
                      "ataques": []},
    "leao": {"nome": "Leão", "nd": "1", "tipo": "beast", "ca": 12, "pv": 26, "de_item": True,
             "atr": (17, 15, 13, 3, 12, 8),
             "ataques": [{"nome": "mordida", "dado": "1d8", "tipo": "piercing"},
                         {"nome": "garra", "dado": "1d6", "tipo": "slashing",
                          "investida": {"derruba": {"salvaguarda": "forca", "cd": 13}}}],
             "tracos": ["matilha"]},
    "tigre": {"nome": "Tigre", "nd": "1", "tipo": "beast", "ca": 12, "pv": 37, "de_item": True,
              "atr": (17, 15, 14, 3, 12, 8), "visao_no_escuro": 18,
              "ataques": [{"nome": "mordida", "dado": "1d10", "tipo": "piercing"},
                          {"nome": "garra", "dado": "1d8", "tipo": "slashing",
                           "investida": {"derruba": {"salvaguarda": "forca", "cd": 13}}}]},
    "elefante": {"nome": "Elefante", "nd": "4", "tipo": "beast", "ca": 12, "pv": 76, "de_item": True,
                 "atr": (22, 9, 17, 3, 11, 6), "montaria": True,
                 "ataques": [{"nome": "chifrada", "dado": "3d8", "tipo": "piercing",
                              "investida": {"derruba": {"salvaguarda": "forca", "cd": 12}}},
                             {"nome": "pisoteio", "dado": "3d10", "tipo": "bludgeoning"}]},
    "pesadelo": {"nome": "Pesadelo", "nd": "3", "tipo": "fiend", "ca": 13, "pv": 68, "de_item": True,
                 "atr": (18, 15, 16, 10, 13, 15), "voa": True, "montaria": True,
                 "ataques": [{"nome": "cascos", "dado": "2d8", "tipo": "bludgeoning"}], "imunidades": ["fire"]},
    "mastim": {"nome": "Mastim", "nd": "1/8", "tipo": "beast", "ca": 12, "pv": 5, "de_item": True,
               "atr": (13, 14, 12, 3, 12, 7),
               "ataques": [{"nome": "mordida", "dado": "1d6", "tipo": "piercing",
                            "derruba": {"salvaguarda": "forca", "cd": 11}}]},
    "coruja gigante": {"nome": "Coruja Gigante", "nd": "1/4", "tipo": "beast", "ca": 12, "pv": 19, "de_item": True,
                       "atr": (13, 15, 12, 8, 13, 10), "voa": True, "montaria": True, "visao_no_escuro": 36,
                       "ataques": [{"nome": "garras", "dado": "2d6", "tipo": "slashing"}]},
    "javali": {"nome": "Javali", "nd": "1/4", "tipo": "beast", "ca": 11, "pv": 11, "de_item": True,
               "atr": (13, 11, 12, 2, 9, 5),
               "ataques": [{"nome": "presas", "dado": "1d6", "tipo": "slashing",
                            "investida": {"derruba": {"salvaguarda": "forca", "cd": 11}}}]},
    "cabra": {"nome": "Cabra", "nd": "0", "tipo": "beast", "ca": 10, "pv": 4, "de_item": True,
              "atr": (12, 10, 11, 2, 10, 5),
              "ataques": [{"nome": "chifres", "dado": "1d4", "tipo": "bludgeoning"}]},
    "cabra gigante": {"nome": "Cabra Gigante", "nd": "1/2", "tipo": "beast", "ca": 11, "pv": 19, "de_item": True,
                      "atr": (17, 11, 12, 3, 12, 6), "montaria": True,
                      "ataques": [{"nome": "chifres", "dado": "2d4", "tipo": "bludgeoning",
                                   "investida": {"derruba": {"salvaguarda": "forca", "cd": 13}}}]},
}


def nd_valor(nd: str) -> float:
    s = str(nd or "0")
    if "/" in s:
        a, b = s.split("/", 1)
        return int(a) / int(b)
    return float(s)


# Montarias (grandes o bastante para levar um cavaleiro) e quem vê no escuro (m).
for _k in ("cavalo de guerra", "ponei", "lobo atroz", "urso pardo", "urso polar", "aguia gigante", "mamute",
           "unicornio", "tiranossauro"):
    if _k in FICHAS:
        FICHAS[_k]["montaria"] = True
VISAO_NO_ESCURO = {
    "elemental do ar": 18, "elemental da terra": 18, "elemental do fogo": 18, "elemental da agua": 18,
    "perseguidor invisivel": 18, "mefita de vapor": 18, "mefita de magma": 18, "gargula": 18,
    "diabrete": 36, "quasit": 36, "pseudodragao": 18, "driade": 18, "carnical": 18, "esqueleto": 18,
    "zumbi": 18, "unicornio": 18, "coruja": 36, "rato": 9, "aranha": 9, "aranha gigante": 18,
}


def ficha(chave: str) -> dict | None:
    return FICHAS.get(chave)


def montar_sheet(chave: str) -> dict:
    """A ficha no formato de spawn_monster (o motor lê igual a de um monstro)."""
    f = FICHAS[chave]
    nd = nd_valor(f["nd"])
    prof = 3 if nd >= 5 else 2
    forca, des, con, intel, sab, car = f["atr"]
    # O golpe leva o que carrega: derrubar, veneno, agarrar, fogo, investida.
    ataques = [{**copy.deepcopy(a), "tipo": a.get("tipo", ""), "ranged": bool(a.get("ranged"))}
               for a in f.get("ataques") or []]
    return {
        "classe": "npc", "raca": f["nome"].lower(), "tipo": f["tipo"],
        "nivel": max(1, int(nd)), "xp": 0, "xp_proximo": 100,
        "forca": forca, "destreza": des, "constituicao": con,
        "inteligencia": intel, "sabedoria": sab, "carisma": car,
        "vida_atual": f["pv"], "vida_max": f["pv"], "mana_atual": 0, "mana_max": 0,
        "ca": f["ca"], "proficiencia": prof, "hit_die": 8,
        "ouro": 0, "prata": 0, "cobre": 0,
        "equipamentos": equipamentos_vazios(arma_principal=ataques[0]["nome"] if ataques else None),
        "ataques": ataques,
        "arma_dado": ataques[0]["dado"] if ataques else "",
        "multiattack": int(f.get("multiataque", 1)),
        "resistencias": ([{"tipos": [t]} for t in f.get("resistencias", [])]
                         + ([{"tipos": list(f["resistencias_nao_magicas"]), "requer_magica": True}]
                            if f.get("resistencias_nao_magicas") else [])),
        "imunidades": [{"tipos": [t]} for t in f.get("imunidades", [])],
        "vulnerabilidades": [{"tipos": [t]} for t in f.get("vulnerabilidades", [])],
        "vida_temp": 0, "concentracao": None,
        "tracos": list(f.get("tracos") or []),
        "montaria": bool(f.get("montaria")),
        "visao_no_escuro": int(f.get("visao_no_escuro", VISAO_NO_ESCURO.get(chave, 0)) or 0),
        "imunidades_condicao": list(f.get("imune_a") or []),
        "condicoes": [{"nome": "Invisível", "duracao": None}] if f.get("invisivel") else [],
        "death_saves_sucessos": 0, "death_saves_falhas": 0, "cr": f["nd"],
    }


# ===========================================================================
# FORMA SELVAGEM
# ===========================================================================
# O druida vira a fera: a ficha passa a ter a vida, a CA, FOR/DES/CON e os
# ataques dela. INT, SAB, CAR, a proficiência e a concentração continuam do
# druida. Quando a vida da fera chega a 0, ele volta à forma normal e o dano
# que sobrou passa para ele (_apply_damage chama `quando_a_fera_cai`).

_CAMPOS_DA_FERA = ("forca", "destreza", "constituicao", "ca", "vida_atual", "vida_max",
                   "ataques", "arma_dado", "multiattack", "equipamentos",
                   "resistencias", "imunidades", "vulnerabilidades", "tracos", "imunidades_condicao")
# Polimorfia troca também a mente (SRD): INT, SAB, CAR e a proficiência.
_CAMPOS_DA_MENTE = ("inteligencia", "sabedoria", "carisma", "proficiencia")


def nd_maximo(nivel: int, circulo_da_lua: bool) -> float:
    if circulo_da_lua:
        return max(1.0, nivel // 3) if nivel >= 6 else 1.0
    return 1.0 if nivel >= 8 else 0.5 if nivel >= 4 else 0.25


def formas_permitidas(nivel: int, circulo_da_lua: bool = False) -> list[str]:
    """As feras que este druida pode adotar (ND e, no começo, sem voar/nadar)."""
    teto = nd_maximo(nivel, circulo_da_lua)
    saida = []
    for chave, f in FICHAS.items():
        if f["tipo"] != "beast" or f.get("nao_ataca") or f.get("de_item"):
            continue
        if nd_valor(f["nd"]) > teto:
            continue
        if f.get("voa") and nivel < 8:
            continue
        if f.get("nada") and nivel < 4:
            continue
        saida.append(chave)
    return saida


def em_forma_selvagem(char: dict) -> dict | None:
    return ((char or {}).get("sheet") or {}).get("_forma_selvagem")


def transformar(char: dict, chave: str, origem: str = "Forma Selvagem", concentracao_de: str = "",
                magia: str = "", mental: bool = False, permanente_em: int | None = None) -> str:
    """
    A ficha vira a da fera. Forma Selvagem mantém a mente do druida;
    Polimorfia (`mental`) troca tudo e acaba com a concentração de quem conjurou.
    """
    s = char.setdefault("sheet", {})
    if s.get("_forma_selvagem"):
        voltar(char, "")
    fera = montar_sheet(chave)
    campos = _CAMPOS_DA_FERA + (_CAMPOS_DA_MENTE if mental else ())
    s["_forma_selvagem"] = {"forma": FICHAS[chave]["nome"], "chave": chave, "origem": origem,
                            "concentracao_de": concentracao_de, "magia": magia,
                            "permanente_em": permanente_em,
                            "original": {k: copy.deepcopy(s.get(k)) for k in campos}}
    for k in campos:
        s[k] = copy.deepcopy(fera.get(k))
    return (f"{char['name']} assume a forma de {FICHAS[chave]['nome']}"
            + (f" ({origem})" if origem != "Forma Selvagem" else "") + ": "
            f"{s['vida_atual']} PV, CA {s['ca']}, ataques: "
            f"{', '.join(a['nome'] for a in s['ataques']) or 'nenhum'}."
            + (f" {FICHAS[chave]['nota']}" if FICHAS[chave].get("nota") else ""))


def voltar(char: dict, motivo: str = "") -> str:
    s = (char or {}).get("sheet") or {}
    fs = s.pop("_forma_selvagem", None)
    if not fs:
        return ""
    for k, v in (fs.get("original") or {}).items():
        s[k] = v
    return (f"{char.get('name')} volta à forma normal"
            + (f" ({motivo})" if motivo else "") + f": {s.get('vida_atual')}/{s.get('vida_max')} PV.")


# ===========================================================================
# INVOCAÇÕES
# ===========================================================================
# A criatura invocada entra na história como personagem do lado "aliado". O
# turno dela é do JOGADOR quando quem invocou é do grupo: as feras do Conjurar
# Animais obedecem às ordens de quem as chamou, e o motor jogava por elas como
# se fossem aliados quaisquer. Na tela, o turno da invocação tem a barra de
# ação inteira (os ataques dela, Manobras, Encerrar) e um botão para deixar o
# motor jogar aquela vez.
# `invocacao` guarda de onde ela veio e o que a faz sumir:
#   por          chave de quem invocou
#   magia        o nome da magia na ficha
#   concentracao some quando quem invocou perde a concentração nesta magia
#   persistente  fica depois do combate (familiar, montaria, mortos animados)
#   ate_hora     some quando o relógio do mundo chega lá (Animar Mortos: 24 h)

def controlada_pelo_jogador(c: dict | None) -> bool:
    """A invocação de alguém do grupo, que ainda obedece: o jogador decide o turno dela."""
    from rpg import memory
    inv = (c or {}).get("invocacao")
    if not isinstance(inv, dict) or (c.get("lado") or "") == "inimigo":
        return False
    dono = (memory.campaign.get("characters") or {}).get(inv.get("por", ""))
    return bool(dono and memory.is_party_member(dono))


def _invocadas() -> list[dict]:
    from rpg import memory
    return [c for c in (memory.campaign.get("characters") or {}).values()
            if isinstance(c, dict) and isinstance(c.get("invocacao"), dict)]


def _corrente(conjurador: dict) -> bool:
    """Pacto da Corrente: o familiar do bruxo ataca."""
    from rpg import tools_dnd as td
    return td._tem_habilidade(conjurador, "encontrar familiar aprimorado", "pact of the chain")


def invocar(conjurador: dict, chave: str, quantos: int, magia: str, *,
            concentracao: bool, persistente: bool, ate_hora: int | None = None,
            acompanha: bool | None = None, hostil_ao_perder: bool = False) -> list[str]:
    """Cria as criaturas e, com combate em andamento, põe na iniciativa e na zona de quem invocou."""
    from rpg import memory, tools_dnd as td
    f = FICHAS[chave]
    dono = conjurador.get("name", "")
    nomes = []
    for i in range(quantos):
        nome = f"{f['nome']} de {dono}" + (f" {i + 1}" if quantos > 1 else "")
        sheet = montar_sheet(chave)
        from rpg import escolhidas
        escolhidas.reforcar_invocacao(conjurador, sheet)
        if f.get("nao_ataca") and not _corrente(conjurador):
            sheet["nao_ataca"] = True
        poderes = [{k: v for k, v in p.items() if k not in ("recarga", "usos_dia")} | {"custo_mana": 0}
                   for p in f.get("poderes") or []]
        for p in f.get("poderes") or []:
            if p.get("recarga"):
                sheet.setdefault("recargas", {})[p["nome"]] = {"min": int(p["recarga"]), "pronto": True}
        memory.campaign["characters"][memory.char_key(nome)] = {
            "name": nome, "description": f"{f['nome']} invocado por {dono} ({magia}).",
            "traits": "", "notes": f.get("nota", ""), "status": "vivo", "lado": "aliado",
            "sheet": sheet, "inventario": [], "habilidades": poderes,
            "invocacao": {"por": memory.char_key(dono), "magia": magia, "concentracao": concentracao,
                          "persistente": persistente, "ate_hora": ate_hora,
                          "acompanha": persistente if acompanha is None else acompanha,
                          "hostil_ao_perder": hostil_ao_perder},
        }
        nomes.append(nome)
    cs = memory.campaign.get("combat_state") or {}
    if cs.get("is_active") and nomes:
        td._entrar_no_combate_em_andamento(nomes, cs)
        zona = td._zona_de(dono)
        if zona:
            for n in nomes:
                cs.setdefault("posicoes", {})[memory.char_key(n)] = zona
    return nomes


def dispensar(criatura: dict, motivo: str) -> str:
    from rpg import memory
    nome = criatura.get("name", "")
    chave = memory.char_key(nome)
    cs = memory.campaign.get("combat_state") or {}
    ordem = cs.get("initiative_order") or []
    idx = next((i for i, n in enumerate(ordem) if memory.char_key(n) == chave), None)
    if idx is not None:
        ordem.pop(idx)
        atual = cs.get("current_turn_index", 0)
        if isinstance(atual, int) and idx < atual:
            cs["current_turn_index"] = atual - 1
        elif isinstance(atual, int) and atual >= len(ordem):
            cs["current_turn_index"] = 0
        (cs.get("posicoes") or {}).pop(chave, None)
    memory.campaign["characters"].pop(chave, None)
    return f"{nome} desaparece ({motivo})."


def dispensar_de(dono_chave: str, magia: str, motivo: str) -> list[str]:
    from rpg import resolucao
    return [dispensar(c, motivo) for c in _invocadas()
            if c["invocacao"].get("por") == dono_chave
            and resolucao.norm(c["invocacao"].get("magia", "")) == resolucao.norm(magia)]


def limpar(fim_do_combate: bool = False) -> list[str]:
    """
    Tira as invocações que acabaram: concentração perdida, prazo do relógio
    vencido, quem invocou morto, ou (no fim do combate) as que só duram a luta.
    """
    from rpg import memory, resolucao, tools_dnd as td
    linhas = []
    for c in list((memory.campaign.get("characters") or {}).values()):
        s_c = ((c or {}).get("sheet") or {}) if isinstance(c, dict) else {}
        # Polimorfia Verdadeira com uma hora de concentração: fica para sempre.
        for marca in [s_c.get("_forma_selvagem")] + [x for x in s_c.get("condicoes") or []
                                                     if isinstance(x, dict) and x.get("permanente_em") is not None]:
            if not marca or not marca.get("concentracao_de") or marca.get("permanente_em") is None:
                continue
            conj = memory.campaign["characters"].get(marca["concentracao_de"]) or {}
            atual = ((conj.get("sheet") or {}).get("concentracao") or {})
            segue = resolucao.norm(atual.get("magia", "")) == resolucao.norm(marca.get("magia", ""))
            if segue and td._agora_em_horas() >= int(marca["permanente_em"]):
                marca.update(concentracao_de="", permanente=True)
                marca.pop("ate_min", None)
                if marca is not s_c.get("_forma_selvagem"):
                    # A condição sem "magia" sobrevive ao fim do combate.
                    marca.pop("magia", None)
                linhas.append(f"A {marca.get('origem', 'Polimorfia Verdadeira')} sobre {c.get('name')} "
                              f"agora é permanente.")
        fs = s_c.get("_forma_selvagem")
        if not fs or not fs.get("concentracao_de"):
            continue
        conj = memory.campaign["characters"].get(fs["concentracao_de"]) or {}
        atual = ((conj.get("sheet") or {}).get("concentracao") or {})
        if resolucao.norm(atual.get("magia", "")) != resolucao.norm(fs.get("magia", "")):
            linhas.append(voltar(c, "a concentração caiu"))
    for c in _invocadas():
        inv = c["invocacao"]
        dono = memory.campaign["characters"].get(inv.get("por", ""))
        motivo = ""
        if not dono or (dono.get("status") or "").lower() == "morto":
            motivo = "quem a invocou se foi"
        elif inv.get("concentracao"):
            atual = ((dono.get("sheet") or {}).get("concentracao") or {})
            if resolucao.norm(atual.get("magia", "")) != resolucao.norm(inv.get("magia", "")):
                motivo = "a concentração caiu"
        if not motivo and inv.get("ate_hora") is not None and td._agora_em_horas() >= int(inv["ate_hora"]):
            motivo = "o tempo da magia acabou"
        if not motivo and fim_do_combate and not inv.get("persistente"):
            motivo = "fim do combate"
        if not motivo and (c.get("status") or "").lower() == "morto":
            motivo = "caiu em combate"
        # Conjurar Elemental: perdida a concentração, o elemental não some —
        # vira inimigo de quem o chamou, até o prazo da magia acabar.
        if motivo == "a concentração caiu" and inv.get("hostil_ao_perder"):
            inv.update(concentracao=False, hostil_ao_perder=False, acompanha=False, persistente=False)
            c["lado"] = "inimigo"
            c["status"] = "inimigo"
            linhas.append(f"{c.get('name')} se liberta do controle de {dono.get('name')} e se volta "
                          f"contra o grupo!")
            continue
        if motivo:
            linhas.append(dispensar(c, motivo))
    return linhas


def companheiros_de(nomes: list[str]) -> list[str]:
    """Os companheiros persistentes (familiar, montaria, mortos animados) destes personagens."""
    from rpg import memory
    donos = {memory.char_key(n) for n in nomes}
    return [c["name"] for c in _invocadas()
            if c["invocacao"].get("acompanha", c["invocacao"].get("persistente"))
            and c["invocacao"].get("por") in donos
            and (c.get("status") or "").lower() not in ("morto", "fugiu")]


def quando_a_fera_cai(char: dict, sobra: int) -> str:
    """A fera chegou a 0 PV: o druida volta e o dano que sobrou passa a ele."""
    linha = voltar(char, "a fera caiu")
    s = char.get("sheet") or {}
    if sobra > 0:
        antes = int(s.get("vida_atual", 0) or 0)
        s["vida_atual"] = max(0, antes - sobra)
        linha += f" O dano que sobrou ({sobra}) passa para ele: {antes} → {s['vida_atual']}."
    return linha
