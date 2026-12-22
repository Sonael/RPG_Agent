[Documentação](../README.md)

# O verificador pós-resposta

`server.py:_verify_agent_response` roda no `done` da resposta da IA. Ele
detecta **mecânica narrada sem ferramenta** e força uma re-execução do
agente com prompt corretivo. A maior parte dos checks é regex sobre o texto;
sete deles têm como juiz o **Gemini Decision** quando o jogador usa uma
chave do Google (ver [o Decision](decision.md)). Os checks:

| # | Detecta | Quando | Juiz |
|---|---|---|---|
| 1 | Início de combate sem `roll_initiative()` | "Rodada 1", "iniciativa rolada" | regex |
| 1b | Combatente de fora do grupo que a narração nunca mencionou | combate ativo | ficha |
| 1c | Item inventado que promete efeito mecânico ("+3 em tudo") | item fora do SRD ganho ou comprado no turno | ficha |
| 2 | HP modificado narrativamente | "perdeu 6 PV", "12 → 7" | regex |
| 3 | Resultado de ataque sem `attack_roll()` | "acertou", "errou o golpe" (em combate) | regex |
| 3b | Ação incerta decidida pela narração sem nenhuma ferramenta de dado | "Helena desce o martelo e o pino mal sobe" | Decision; regex ("teste de Força", "CD 15") se ele faltar |
| 3c | Teste devolvido ao jogador | "Deseja rolar ou narrar o resultado?" | regex |
| 4 | Mana modificada narrativamente | "Mana: 8 → 4" | regex |
| 5 | Magia/habilidade "aprendida" sem `learn_spell()` | "Kael aprendeu Bola de Fogo" | regex |
| 6 | Condição narrada que não chegou à ficha de quem a recebeu | "ficou envenenado", "ela já não enxerga nada" | Decision; regex se ele faltar |
| 7 | `end_combat()` numa **vitória** sem `grant_xp()` | derrota/fuga não exige XP | ferramentas |
| 8 | Combate ativo com todos os inimigos derrotados | sem `end_combat()` | ficha |
| — | Personagem morto **antes** do turno agindo como vivo | qualquer gênero | Decision; regex se ele faltar |
| — | Missão nova, objetivo cumprido ou missão terminada que a campanha não registrou | qualquer gênero | só Decision |
| — | Grupo levado para outro lugar com o `current_location` igual ao de antes do turno | qualquer gênero | só Decision |
| — | Lugar registrado que a narração desmente: o grupo está fora dele, ou o registro mudou sem o grupo ter saído do de antes | qualquer gênero | só Decision |
| — | Gente de fora do grupo que morreu na cena e continua viva na ficha | qualquer gênero, fora da luta | o Mestre anota em `morreu:`; se esquece, o Decision (corte 0,8) registra, sem refazer a cena |
| — | Objetivo da etapa que já se cumpriu, se perdeu ou passou do tempo | missão rápida | Decision; o tempo, pela cota de turnos |
| — | Item ou dinheiro que mudou de mão sem ferramenta | campanha com fichas de D&D, fora da luta e das telas | só Decision |

Se houver violação, o sistema **reenvia ao modelo** uma mensagem de correção
explicando o que faltou e **quais ferramentas já foram chamadas** (pra evitar
duplo-dano por re-execução). Só uma rodada de correção por turno.

Além disso, `_check_all_level_ups()` roda no fim de cada resposta: se algum
membro do grupo tem `xp >= xp_proximo` mas a IA esqueceu de aplicar o level
up, o sistema **aplica programaticamente** (PHB + class features + proficiência)
e notifica o frontend.
