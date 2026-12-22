[Documentação](../README.md)

# Romance

## Relações do romance (`rpg/relacoes.py`, `GET /api/relacoes`)

No romance o coração do jogo é a relação, e ela só existia como flag solta
(`confianca_lucas=alta`) e como a atitude das fichas, pensada para a loja e os
testes sociais do D&D. Agora cada pessoa tem:

- **Afeto** (-100 a +100): o quanto gosta do protagonista. É o mesmo campo
  `atitude` das fichas, então o que o mestre já registrou com
  `adjust_attitude` continua valendo (e, no romance, entra no histórico da
  relação também). Faixas: aversão, atrito, neutro, afeição, devoção.
- **Confiança** (-100 a +100), separada do afeto porque o drama mora na
  diferença: dá para amar quem não se confia. Faixas: desconfia de você, com
  um pé atrás, ainda não sabe, confia em você, confia de olhos fechados.
- **Vínculo**: a natureza da relação ("interesse romântico", "namoro", "ex",
  "rival"), que começa pelo papel da pessoa no grupo.
- **O porquê**: as últimas 12 mudanças, com o eixo, o motivo e o capítulo.

- **Estágio**: onde a relação está numa escada — conhecidos, amizade, flerte,
  namoro, compromisso — ou fora dela, no rompimento, que guarda até onde ela
  chegou ("rompimento, chegaram a namoro"). Sem registro, quem é próximo está
  na amizade e o resto em conhecidos. Uma amizade pode ficar na amizade: a
  escada não obriga ninguém a virar romance. Afeto e confiança dizem ao
  MESTRE quando o próximo degrau está maduro (flerte pede afeto +35; namoro,
  +55 e confiança +20; compromisso, +75 e +50); a tela não mostra isso, para
  não virar placar. Passo cedo demais não é recusado, só avisado: amor à
  primeira vista existe.
- **Momentos marcantes**: a memória da relação — o primeiro beijo, a briga na
  chuva, o segredo contado —, uma linha do tempo por pessoa (até 20), com
  título, descrição e capítulo. Toda mudança de estágio vira um momento
  sozinha ("Começaram a namorar", "Reconciliação: viraram amigos").

O mestre usa `ajustar_relacao(nome, afeto, confianca, motivo, vinculo)`,
`mudar_estagio(nome, estagio, motivo)`, `marcar_momento(nome, titulo,
descricao)` e `ver_relacoes()`; as quatro só entram no conjunto de
ferramentas do romance (`toolsets.FERRAMENTAS_SO_DO_ROMANCE`). A instrução do
romance manda usá-las, e deixa as flags para fatos, não para sentimentos.

No romance, o bloco de cena de cada turno ganha as RELAÇÕES
(`relacoes.bloco_de_cena`): estágio, afeto e confiança de cada pessoa, se o
próximo passo está maduro e os dois momentos mais recentes. Sem isso o
mestre só sabia deles chamando `ver_relacoes()`, e não chamava: o primeiro
beijo do capítulo 2 não voltava na conversa do capítulo 5.

No romance o atalho do grupo abre a tela de Relações (`static/js/relacoes.js`):
um cartão por pessoa, as próximas primeiro e do afeto maior para o menor, com
o estágio (cinco segmentos, cheios até onde a relação está), os dois
medidores, o vínculo, o último momento e as últimas mudanças; o nome abre a
ficha do personagem, que no romance mostra "Relação com você" (o estágio, os
dois eixos e a linha do tempo inteira, para todos, inclusive quem é do grupo)
no lugar da atitude. Fora do D&D a ficha
também deixou de prometer os efeitos da atitude na CD e no preço da loja, que
são regras de D&D.

## Segredos do romance (`rpg/segredos.py`)

A tensão do romance mora no que não se diz. Um segredo era uma flag ou uma
nota do mestre, e contar ou ser descoberto não mudava nada entre as pessoas.
Agora há dois tipos:

- **Os seus**: o que o protagonista esconde, de quem esconde e quem já sabe.
  Contar a quem se escondia é honestidade (+10 de confiança); contar a outro
  é cumplicidade (+5); quem descobre sozinho o que você escondia dele perde
  confiança (-25). Contar ou ser descoberto por quem estava no escuro vira
  momento na linha do tempo da pessoa.
- **Os dos outros**: o mestre registra desde o começo, mas o jogador só os vê
  depois de revelados (`segredos.visiveis` não os manda antes). Quem conta
  confia (+10); o que o protagonista descobre sozinho fica marcado como "não
  sabe que você sabe".

O mestre usa `guardar_segredo(dono, titulo, descricao, escondido_de, sabem)`,
`revelar_segredo(titulo, a_quem, como)` e `ver_segredos()`, só no romance. O
bloco de RELAÇÕES do turno ganha os SEGREDOS, todos, com o aviso de não
revelar os que o protagonista ainda não sabe. A tela de Relações ganha a aba
"Segredos" (os seus, com de quem esconde, quem sabe e como cada um ficou
sabendo; e os dos outros que você já sabe), e o cartão e a ficha de cada
pessoa mostram o que você esconde dela, o que ela sabe do seu e o que você
sabe dela.

## Gestos e encontros do romance (`rpg/encontros.py`)

A ficha de cada pessoa, no romance, tem **gestos**: convidar para sair, marcar
um encontro, dar um presente, pedir desculpas, declarar-se e, para cada
segredo que você esconde dela, "Contar: ...". São atalhos de fala, como o
"Falar com": mandam "Quero convidar Lucas para sair." ao mestre, que decide a
reação (a instrução avisa que nem todo convite é aceito). Só com a pessoa por
perto — do grupo ou alcançável — e viva; longe, ficam desativados com o
porquê.

Os **encontros marcados** usam o relógio do mundo: `marcar_encontro(com, dia,
hora, onde, o_que)` e `resolver_encontro(com, estado, motivo)` — aconteceu
(vira momento), faltou (o protagonista não foi: -15 de confiança, -5 de
afeto e um momento) ou cancelado (sem efeito). A barra lateral mostra o
próximo encontro, com quanto falta, em vermelho quando faltam 6 horas ou
menos ou já passou da hora, e abre a ficha da pessoa; o cartão e a ficha
mostram os encontros dela; o bloco de cena do mestre traz a agenda e cobra
o encontro que passou da hora sem ser resolvido.

`test_encontros.py` (12).

## Ciúme e triângulos do romance (`rpg/tensoes.py`)

Toda relação era entre o protagonista e alguém; o que acontece entre os
outros — a ex que não suporta o novo namoro, dois pretendentes que se medem —
não existia. `ajustar_tensao(pessoa_a, pessoa_b, delta, motivo, tipo,
percebida)` registra uma tensão entre duas outras pessoas: um tipo (ciúme,
rivalidade, mágoa, desconfiança), uma intensidade de 0 a 100 (latente,
incômodo, tensão aberta, à beira da ruptura; em 0, resolvida) e o porquê.
Como os segredos, a tensão pode estar escondida (`percebida=False`): o
jogador só a vê quando a história mostrar.

O **triângulo** é detectado sozinho: duas pessoas ao mesmo tempo em flerte
ou mais com o protagonista. O jogador vê (ele sabe com quem flerta), e o
mestre é avisado no bloco de cena de que o ciúme vai aparecer.

As Relações ganham a aba "Tensões" (os triângulos e as tensões percebidas,
com a intensidade e o porquê), e o cartão e a ficha de cada pessoa mostram
com quem ela está em tensão.

`test_tensoes.py` (13).
