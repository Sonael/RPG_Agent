[Documentação](../README.md)

# O Gemini Decision como juiz (`rpg/decisao.py`)

O `gemini-decision-2` não escreve texto: recebe um texto e um punhado de
perguntas de sim ou não, e devolve a probabilidade de "sim" de cada uma, todas
no mesmo pedido (`POST /v1beta/decisions`, uns 0,5 s). A biblioteca
`google-genai` ainda não o tem (nem a 2.33), e subir de versão puxaria o ADK
que roda o narrador; a chamada é um POST simples por `urllib`. A cota é
separada da do narrador (10 mil pedidos por dia no plano grátis).

**Por que.** Os padrões de texto só reconhecem as frases que alguém previu, e
cobram as que não deviam. Medido em dezembro de 2026, com textos marcados à mão
e com as narrações reais de duas campanhas:

| Verificador | Padrões de texto | Decision |
|---|---|---|
| Condição narrada (43 textos) | 23 certos: nenhuma paráfrase, cobrança em negação, sonho e lenda | 43 certos |
| Morto agindo como vivo (18 textos) | 11 certos: perdeu 7 dos 8 casos verdadeiros ("grita Nyx", "Nyx desliza até a fogueira", "alma" em outro sentido desligava tudo) | 18 certos |
| Missões (155 turnos reais) | não existia | os três objetivos que o Mestre esqueceu, no turno certo |
| Missão nova (154 turnos reais) | não existia | as 4 missões assumidas, nenhuma cobrança à toa nos outros 146 |
| Teste de habilidade sem dado (154 turnos reais) | dispararam 3 vezes em 129 narrações, 1 certa | os 13 testes marcados à mão, nenhuma cobrança à toa |
| Troca de lugar (154 turnos reais) | não existia | as 33 trocas marcadas à mão; os 2 "sim" a mais eram troca de verdade, marcada errado |
| Item ou dinheiro que mudou de mão (122 turnos reais) | não existia | os 17 marcados à mão, nenhum engano nos outros 105 |
| Lugar registrado errado | não existia | 105 de 135 lugares errados (nos outros, o texto não diz onde o grupo está); nenhum engano nos 146 certos |
| Quem está na cena | todo nome citado contava como presente | 91 de 93 presentes; nenhum engano nos 21 só citados |
| Acontecimento repetido (119 pares) | só o texto idêntico | 5 das 6 repetições, nenhum engano em 113 |

Nas 129 narrações reais, o Decision achou 4 condições, todas verdadeiras
(entre elas o Sono do arquimago na Lyra, que o Mestre narrou e não aplicou), e
nenhuma cobrança falsa.

**Como cada verificador o usa**
- **Condições.** Uma pergunta por condição, com a definição de cada uma
  (`CONDICOES`). Duas foram afinadas na medição: *Agarrado* é ser seguro por
  uma criatura, não por correntes ou raízes; *Paralisado* é o corpo travado
  por dentro, não estar preso. Quem vem "de carona" com uma condição maior sai
  (`_INCLUI`: Petrificado inclui Paralisado, Contido e Atordoado). Uma segunda
  pergunta diz **quem** ficou com a condição, entre os citados; a ficha
  continua decidindo se está faltando.
- **Morto agindo como vivo.** Uma pergunta por personagem morto antes do turno
  e citado na narração: "ele aparece vivo nesta cena? Não, se for corpo,
  lembrança, sonho, relato ou fantasma." O aviso da barra lateral
  (`rpg/validator.py`, "Alguém que já morreu aparece em cena") usa a mesma
  resposta, sem pedido a mais: "O corpo de Nyx jaz na lama" deixou de virar
  aviso. Com ou sem o Decision, quem morreu **no** turno não é aviso (a
  narração da morte cita o nome, e o status já mudou quando o aviso roda).
  "Morto" é o mesmo critério nos dois lugares (`validator.morto`: "morta",
  "morto em combate", "assassinado"); o verificador só via "morto" exato.

**Quem a narração cita** (`server._citados_no_texto`, para as condições e o
morto): o nome inteiro ou o **nome de chamar**, a primeira palavra que não é
título nem artigo ("Varn" em "Capitão Varn", "Tom" em "O Velho Tom"). Título
sozinho não cita ninguém: "crava a adaga no capitão" punha o Capitão Varn na
pergunta. Nome de chamar com 3 letras ("Nyx") só conta escrito com
maiúscula; com 2 ou menos, só o nome inteiro.
- **Missões.** Uma pergunta por missão ativa ("terminou neste turno?") e por
  objetivo aberto ("foi cumprido neste turno?"), lidos depois das ferramentas
  do turno. O texto vai com a **mensagem do jogador** junto da narração: sem
  ela, o aceite do comboio ("devemos nos preocupar com o comboio") deu 0,09;
  com ela, 0,89. A derrota com captura é "não terminou" (0,50 virou 0,15).
  Se o Mestre não chamou `add_quest` no turno, vai também a pergunta da
  **missão nova**: o grupo assumiu um trabalho, pedido ou aliança, ou decidiu
  perseguir um objetivo de várias cenas, fora das missões que já tem? A
  missão ainda não existe, então a pergunta leva a lista das registradas. A
  aliança com a Nyx, que o Mestre só registrou três turnos depois, deu 0,67;
  a Selene entrando no grupo dava 0,35 a 0,56, e por ela a pergunta diz que
  um companheiro que não traz um objetivo novo não é missão (0,04). A
  cobrança é branda: se não for uma missão, o Mestre segue sem chamar.

- **Teste de habilidade.** Só nas regras de D&D e só se nenhuma ferramenta de
  dado rodou no turno, no mesmo pedido das missões: a narração decidiu se deu
  certo ou errado uma ação incerta que pediria d20 (procurar, forçar,
  competir, convencer ou pechinchar com quem podia recusar)? No festival da
  Teste Inicio o jogador pediu "role um teste de força" quatro vezes, e o
  Mestre narrou os resultados sem dado nenhum; os padrões de texto não
  pegaram nenhum. A primeira formulação marcava conversa entre companheiros e
  convencer uma aliada; a pergunta exclui isso, pedido a quem não tem motivo
  para recusar, resultado ainda em aberto e resultado que o próprio jogador
  narrou. Oferecer "rolar ou narrar" continua com o padrão de texto.

- **Troca de lugar.** Em qualquer gênero, no mesmo pedido das missões, e só
  se o `current_location` depois do turno é o mesmo de antes (sem contar
  caixa e acento): se o Mestre chamou `update_world_state`, abriu loja em
  outro lugar ou escreveu `local:` no fechamento, já está registrado. A
  pergunta: a narração mostra o grupo chegando a um lugar diferente, ou já a
  caminho numa viagem que começou? Não conta planejar ir, mudar de cômodo,
  mesa ou barraca no mesmo lugar, só um membro sair, nem lembrança, sonho ou
  relato de viagem passada. Nos turnos reais o lugar ficava preso no velho: o
  jogador pediu "troque o local para Salão da Guilda" e "veja que o grupo
  está no local errado", e o botão da loja continuava na tela depois de o
  grupo sair para a rua. Das três formulações medidas, ficou a mais estrita:
  a que contava "sair para a rua sem destino" à parte marcava a barraca de
  comida na mesma praça (0,83). A menor troca pega deu 0,59. A cobrança
  nomeia o lugar de antes e é branda: se o grupo continua nele, o Mestre
  segue sem chamar.

- **Lugar registrado errado.** A pergunta inversa: a campanha diz que o grupo
  está em X; a narração mostra com clareza que ele está **fora** de X? Vai com
  o lugar registrado e, se ele mudou no turno, também com o **de antes**. O
  segundo caso é o de Oakhaven: o jogador pediu para registrar o nome da
  aldeia no mapa, o Mestre mudou o grupo para lá, e a cena seguia na floresta.
  Perguntar só do registrado não pegava (0,05), porque o texto não dizia onde
  o grupo estava; o que denuncia é a história não ter saído do lugar velho nem
  chegado a outro. Nas 34 trocas reais, essa regra cobraria uma à toa. Um
  lugar dentro do outro (a floresta e o corredor dela) não conta como saída.
  Sai uma cobrança de lugar por turno, no máximo.

- **Item ou dinheiro que mudou de mão.** Só em campanha com fichas, fora da
  luta, e só se nenhuma ferramenta de mochila ou bolsa rodou no turno. Não se
  pergunta nas mensagens de tela (saque, compras, descanso, combate): lá o
  motor já moveu os itens. O broche do festival, os frascos do Faelar e os
  suprimentos do Corvus nunca tinham chegado à mochila. Oferta, promessa e
  preço combinado não contam.

- **Quem está na cena.** Uma pergunta por personagem de fora do grupo citado
  na narração (até 8): está ali, ou só foi citado? Não cobra nada do Mestre.
  Serve a duas coisas, em `server._registrar_presentes`: o acontecimento do
  turno guarda só quem estava (Torbin e Faelar constavam diante do mural da
  guilda porque o menu de opções falava deles), e quem está com o grupo passa
  a ter o paradeiro do grupo. Quem **morreu no turno** fica no acontecimento
  de qualquer jeito. O paradeiro não muda no turno em que o grupo troca de
  lugar (quem se despede no portão não viajou) nem para dono de loja.

- **Quem morreu sem ser chamado pelo nome.** O grupo executou o goblin que tinha
  prendido; a narração disse "o batedor", a ficha era "Goblin Batedor 1", e ele
  continuou vivo. `epilogo.citados_sem_nome` acha, pela espécie, quem está nas mãos
  do grupo ou é o único vivo dela, e a pergunta de quem morreu diz como a cena o
  chama. O irmão já morto não é cobrado por agir quando há um vivo da mesma espécie
  (`_morto_confundido`): três turnos tinham sido refeitos por isso. A pergunta com
  essa dica ainda não foi medida com o modelo de verdade.

- **Acontecimento repetido.** Cada acontecimento registrado no turno (pelo
  `cena:` do fechamento ou por `save_event`) é comparado com os cinco últimos
  de antes, num pedido à parte. Se repete um deles, os dois se juntam: fica o
  antigo, com o local, a consequência e as pessoas que lhe faltavam. Como
  juntar dois diferentes apagaria um acontecimento real, são **duas**
  formulações, e só vale quando concordam: cada uma sozinha se enganava (a
  segunda emboscada de goblins dava 0,75 numa e passava na outra). Seis casos
  verdadeiros é pouco; é a mais incerta das medições.

**Quando ele não responde.** Sem chave do Google, com erro do Google ou mais
de 2,5 s, a função devolve `None` e cada verificador volta ao que era: os
padrões de texto nas condições, no morto e no teste de habilidade, e
nenhuma cobrança nas missões, no lugar nem nos itens. Os acontecimentos entram
com todos os citados e sem juntar repetidos, como antes. Os
pedidos correm em paralelo com o resto da verificação. A chave é a do jogador,
guardada cifrada no Supabase e mantida só na memória da sessão.
`DECISION_DESLIGADO=1` desliga tudo (o `conftest.py` faz isso; os testes que
o exercitam simulam a resposta e nunca chamam o Google). O log do servidor
mostra cada decisão em linhas `[DECISION]`.

**Os limites da medição.** Os casos verdadeiros são poucos: 4 missões novas
(a aliança com a Nyx ficou em 0,67) e 13 testes de habilidade, 9 deles do
mesmo festival. As 33 trocas de lugar são de duas campanhas, quase todas
dentro de uma cidade; os casos de fronteira (de barraca em barraca na mesma
praça, galerias dentro da mina, levados presos para lugar sem nome) ficaram
fora da conta. O que confirma as perguntas daqui para a frente são as linhas
`[DECISION]` do log em jogo de verdade.
