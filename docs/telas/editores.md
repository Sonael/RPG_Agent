[Documentação](../README.md)

# Wizard e editores de ficha

O wizard de criação de campanha e os dois editores de ficha (o da campanha, no
menu, e o "Editar Ficha Completa", no jogo) são mais antigos que as telas. Cada
um tinha as suas tabelas de regra, copiadas do motor à mão, e gravava por cima
do que as telas controlam. As cópias já discordavam do motor:

| Regra | No navegador | No motor |
|---|---|---|
| Círculo máximo de magia | `ceil(nível / 2)` para toda classe: paladino de nível 3 recebia 2º círculo | meio conjurador só chega ao 1º círculo no nível 3 |
| Incremento de atributo | só nos níveis 4, 8, 12, 16 e 19 | guerreiro também no 6 e no 14, ladino no 10 |
| Nível da magia inicial | `Math.round(custo_mana / 4)`: 3º círculo (custo 5) virava 1º | `SPELL_MANA_COST` e `SPELL_LEVEL_OVERRIDE` |

## As regras saem de um lugar só

`rules_catalog()` (em `tools_dnd.py`, rota `GET /api/dnd/regras`) monta as
tabelas chamando as mesmas funções que o jogo usa: `_limite_de_magias`,
`_nivel_maximo_de_magia`, `_niveis_asi`, `_max_mana_for`, `_proficiency_bonus`,
`XP_THRESHOLDS`, `SPELL_MANA_COST`. No navegador, o módulo `Regras` (em
`utils.js`) carrega o catálogo uma vez e oferece leitores síncronos
(`limiteDeMagias`, `circuloMaximo`, `incrementos`, `mana`, `dadoDeVida`,
`xpProximo`, `proficiencia`, `nivelPorCusto`). O wizard e os editores esperam
`Regras.carregar()` antes de abrir; `menu.js` e `game.js` ficaram só com os
rótulos das classes.

`test_js_nao_define_tabela_de_regra` falha se uma das tabelas antigas voltar a
ser declarada em `menu.js` ou `game.js`, e
`test_magias_iniciais_do_wizard_tem_nivel_e_custo_do_motor` confere o nível e o
custo de cada magia inicial do wizard contra o motor.

## O editor para de competir com as telas

Numa ficha **já salva e jogável** (classe diferente de `npc`), os editores
mostram nível, XP, atributos, CA, vida e mana máximas, dado de vida,
equipamento e habilidades **só para leitura**, dentro de um
`<fieldset class="ed-trava" disabled>`, com o aviso de qual tela cuida de cada
coisa. O "Editar Ficha Completa" traz atalhos para a Mochila, o Grimório e a
tela de nível. Continua livre o estado do momento: nome, descrição, notas,
vida e mana atuais, moedas, inventário.

Personagem novo e NPC não são travados. Para consertar uma ficha que o mestre
estragou, há o **Modo de correção** ("passa por cima das regras"): destrava
tudo e o salvamento vai com `correcao_manual: true`.

A trava do navegador é conforto; a garantia está no servidor.
`normalize_edited_character(novo, antigo, correcao_manual)` roda no
`PUT /api/campaigns/<name>`, no `PUT /api/memory/characters/<name>` e na
criação:

- sem correção, cada campo de construção que mudou volta ao valor gravado, e
  as habilidades também. Isso cobre um cliente antigo em cache ou um campo
  forçado por script. Os campos mantidos voltam na resposta (`mantidos`) e o
  editor avisa;
- sempre, com ou sem correção, ajusta o que não pode ficar incoerente: reserva
  de dados de vida entre 0 e o nível, vida e mana atuais abaixo do máximo,
  `nivel_magia` gravado em cada magia, e item tirado da mochila sai do corpo. A
  CA só é recalculada quando algo sai do corpo, para não apagar uma CA posta
  pelo mestre (Armadura Arcana, anel);
- a flag `correcao_manual` não é gravada na ficha.

## Observações do mestre no editor da campanha

As observações (`quest_flags`, fatos do mundo como "ponte_caiu = sim") saíram
da barra lateral do jogo e ficam no primeiro passo do editor da campanha, no
menu: uma linha por observação, com nome e valor, **+ Observação** e remover.
O salvar descarta linha sem nome e tira espaço das pontas. O
`PUT /api/campaigns/<name>` grava `quest_flags` e, se um cliente antigo não
mandar o campo, mantém as que existem.

No caminho, o salvar do editor parou de apagar o capítulo de cada evento: os
eventos eram remontados só com resumo, personagens, local e consequência, e o
diário mandava todos para "Sem capítulo".

`test_editor_observacoes_navegador.py` (3) confere as observações no primeiro
passo, adicionar, mudar e remover gravando, e o capítulo dos eventos mantido;
`test_rota_grava_observacoes_e_cliente_antigo_nao_apaga` cobre a rota.

## A mesma moldura das telas

Os três modais (wizard, editor da campanha e editor de registro do jogo)
tinham a caixa branca genérica, com letra cursiva e botão preto, e pareciam
de outro aplicativo ao lado da Ascensão e da Mochila. A classe `.moldura-tela`
no overlay traz a moldura das telas: papel creme, borda dourada, título
vermelho centrado, faixa de rodapé, botão principal vermelho, campos em Lora
e atributos nas células da régua da Ascensão. No mobile os três viram tela
cheia, como as outras.

As telas não seguem o tema das configurações, e a moldura também não: ela
redefine as variáveis de tema (`--page-edge`, `--ink-user`, `--text-main`...)
dentro do overlay. Assim os estilos inline que o `menu.js` e o `game.js` já
usavam passam a desenhar na paleta das telas sem precisarem ser reescritos.
`test_wizard_usa_a_moldura_das_telas_mesmo_com_tema_escuro` liga o tema
"noite-tinta" e mede as cores calculadas.

`test_regras_e_editores.py` cobre o catálogo e a normalização;
`test_editores_navegador.py` (Playwright) abre os dois editores, confirma a
trava, força o nível por JS e verifica que ele não é gravado enquanto a vida
atual é, liga o Modo de correção e grava a CA.
