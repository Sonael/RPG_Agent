[Documentação](../README.md)

# O Grimório

## Tela de magias ("O Grimório")

A quinta tela, e a irmã da de nível: existe porque **escolher magia é escolha do
jogador**, e no chat quem acabava escolhendo era o modelo — "Lyra aprende Bola
de Fogo" saía na narração do level up sem ninguém ter perguntado. O Grimório
mostra a lista da classe, as vagas que sobram e o que cada magia faz, e o
botão **Aprender** chama `learn_spell`, a mesma função do mestre.

**Quando abre.** Sozinho, quando surge **vaga nova** — na prática, um
conjurador que subiu de nível (na fila de telas ele vem logo depois da de
nível, porque é o nível novo que abre a vaga). A assinatura do motor é a
lista "Nome:nível" de quem tem vaga, e o navegador guarda o conjunto de
entradas já vistas:

- entrada que **aparece** ("Helena:4") abre a tela;
- entrada que **some** ou vaga que só diminui (o mestre ensinou uma magia pelo
  chat) não abre nada — com a quantidade de vagas na assinatura, cada magia
  aprendida reabria a tela;
- a **primeira visita** de um navegador a uma campanha não abre: marca o que
  existe como visto e deixa só a pílula. Quase todo conjurador de campanha
  antiga tem vaga sobrando, e o Grimório pularia no primeiro carregamento de
  todo mundo por uma vaga que ninguém acabou de ganhar.

Fechado, fica a pílula "Helena: magias a aprender"; e todo conjurador ganha um
atalho **Grimório** no cartão do grupo, numa linha própria embaixo das barras
(no cabeçalho ele espremia a CA em duas linhas). Com a tela fechada, a fila
pede só o resumo (`?resumo=1`): vagas e assinatura, sem ir ao SRD buscar a
lista a cada turno.

**O que mostra.** No cabeçalho, as vagas ("Truques 2/3 · 1 a aprender",
"Magias 3/5 · 2 a aprender") e até que círculo a classe chega — fora do corpo
que rola, porque é o número conferido a cada magia olhada. À esquerda a lista
da classe, com busca pelo nome e filtro por círculo; à direita as conhecidas,
agrupadas por círculo. Cada cartão diz círculo, escola, concentração, ritual,
custo em mana, dado e alcance, e o botão trava dizendo o motivo: *Já conhece*,
*Sem vaga de truque*, *Sem vaga de magia*. Concluir depois de aprender manda
`[GRIMÓRIO RESOLVIDO NA TELA]` com a lista para a IA narrar; sem nada
aprendido, só fecha.

### A regra que vivia no navegador

A tabela de truques e magias conhecidas por nível existia **só no JavaScript
do modal de edição**. O `learn_spell` não a conhecia: o mestre dava a décima
magia a um clérigo de nível 3 e nada reclamava. Agora `_limite_de_magias` mora
no motor, o `learn_spell` recusa acima dela, e o Grimório marca o botão pelo
mesmo número. Junto vieram outras correções no `learn_spell`, todas do mesmo
feitio (a regra existia num caminho e não no outro):

- **Nível de magia por tipo de conjurador.** A exigência era nível 2L−1 para
  toda classe — a tabela do conjurador pleno. Paladino e patrulheiro são
  meio-conjuradores (1º círculo no nível 2, 2º no 5, 3º no 9): com a regra
  antiga um paladino de nível 3 aprendia magia de 2º círculo.
- **Sem conexão, qualquer nome entrava.** Com o SRD fora do ar a magia ia
  para a ficha sem checagem de classe nem de nível, com custo 4 fixo — o único
  caminho do motor em que uma magia inventada passava. Agora só entra o que o
  motor conhece localmente (as magias padrão das classes e a tabela de
  níveis), com as mesmas checagens.
- **A busca aproximada escolhia qualquer uma.** Sem nenhuma palavra em comum
  com o nome pedido, "a mais próxima" era a primeira da lista — a busca
  textual casa também na descrição, e um nome inventado voltava com os dados
  de outra magia.
- **Sim e não do Open5e são texto.** Os campos `ritual` e `concentration` vêm
  como `"yes"`/`"no"`, e `bool("no")` é verdadeiro: toda magia saía marcada
  como ritual e concentração — no modal, no texto do `learn_spell` e na ficha.
- **A lista da classe misturava livros de terceiros.** O Open5e junta o SRD
  com outros livros; a lista do clérigo vinha com "Black Goat's Blessing" ao
  lado de "Bless". O catálogo pede `document__slug=wotc-srd`.
- **A ficha grava `nivel_magia` e `nome_srd`.** Sem o nível, a contagem
  adivinhava pelo custo de mana; sem o nome do SRD, "Bola de Fogo" e
  "Fireball" eram duas magias. Ficha antiga continua funcionando: o nível sai
  da tabela do SRD pelo nome (inclusive o nome em português), senão do custo.

O corpo da rota `/api/dnd/class-spells` virou `class_spell_catalog` no motor:
agora ela tem dois clientes (o modal e o Grimório) e a tela precisa das marcas
de limite, que são regra.

### Dois defeitos que já existiam

**O harness de capturas não devolvia os dublês.** `capturar_telas.py` troca o
banco e o `memory.save_campaign` por versões que não gravam — e nunca os
devolvia. Dentro do pytest, depois de qualquer teste de navegador o processo
seguia com um `save_campaign` mudo, e `test_o_ciclo_completo_preserva_missao_e_relogio`
via "a missão sumiu". Ficou escondido enquanto os testes de navegador rodavam
por último na ordem alfabética; `test_grimorio_navegador.py` é o primeiro que
vem antes de `test_persistencia_estado.py`. Agora os dublês são registrados e
devolvidos quando o servidor de captura para.

**A tela de nível reabria ao fechar.**

Carregava isso desde o começo: só a assinatura que **abriu** a tela ficava
marcada como vista.
Escolher o estilo de combate muda a assinatura das pendências; fechar dispara
a fila; a fila via uma assinatura "nova" e reabria a tela na cara do jogador.
As duas telas agora marcam como vista a assinatura que está na tela enquanto
ela está aberta. `test_escolher_e_fechar_nao_reabre_sozinha` falha com o
`levelup.js` anterior e passa com o corrigido.

### Lista vazia não é falha de rede

A tela dizia "A lista da classe não respondeu. Tente de novo em instantes."
para qualquer lista vazia. Um patrulheiro ou paladino de nível 1 ainda não
tem truque nem magia: a lista dele vem vazia por regra, com o SRD respondendo,
e a mensagem ficava lá para sempre.

`grimoire_snapshot` agora devolve `catalogo_motivo`, e a tela só o exibe:

- quem ainda não aprende magias nem consulta o SRD: "Patrulheiro ainda não
  aprende magias no nível 1. As primeiras chegam no nível 2."
  (`_primeiro_nivel_com_magia`);
- busca sem resultado e filtro de círculo vazio têm mensagens próprias;
- "não respondeu" só quando `class_spell_catalog` informa que o SRD não
  respondeu (`_status`).

Junto, um defeito de classe: `_CLASS_SLUG_MAP.get(classe)` casava só com o
acento. "clerigo" (ficha antiga, editor) não achava a classe, o filtro caía e
a lista trazia magias de todas as classes (73 contra 31 no nível 1). As três
consultas passam por `_classe_en`, que ignora caixa e acento, e uma classe
informada que não conjura não consulta o SRD sem filtro.

## Grimório: o SRD fala inglês

O catálogo vem do Open5e: "Cure Wounds", "Evocation" e a descrição em inglês.
A mesa é em português, e o jogador escolhia a magia por um nome que não é o
que ele lê na ficha depois de aprendê-la.

Traduz o que dá sem inventar: o **nome**, pela mesma tabela que o
`learn_spell` usa para achar a magia no SRD (`SPELL_PT_TO_EN`, invertida), e a
**escola**, que é um conjunto fechado de oito. A **descrição** fica como veio
e o cartão a identifica como do SRD — menos a das magias que o motor já
descreve em português (`DEFAULT_SPELLS_BY_CLASS`). O nome do SRD vai junto no
snapshot e aparece pequeno ao lado, porque é por ele que se procura a magia em
qualquer livro.

## A mana era diferente em cada tela

A mesma clériga aparecia com 28 de mana na ficha do herói e 14 no Grimório.
O motor corrige o pool pela tabela oficial de Pontos de Magia ao carregar a
campanha (`_migrate_mana_pool`), mas quem semeia estado por outro caminho — o
harness de capturas e os testes de tela — pulava a correção, e a tela mostrava
um número que o jogo nunca mostraria.

As correções de carga viraram `memory.normalizar_campanha()`, chamada pelo
`load_campaign` e por quem semeia estado. `test_mana_e_nomes_do_grimorio.py`
(6) cobre o pool corrigido, as duas telas dizendo o mesmo, o NPC que não é
mexido, e a tradução de nome, escola e descrição.
