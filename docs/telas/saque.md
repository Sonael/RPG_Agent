[Documentação](../README.md)

# Tela de saque ("O Espólio")

No fim do combate o mestre chamava `add_item` e `modify_currency` direto na
ficha de quem ele achasse melhor. O sistema de carga existe para o saque virar
escolha (levar a cota de malha deixa o guerreiro sobrecarregado na próxima
luta), e essa escolha era do mestre, não do jogador.

## Motor (`rpg/saque.py`)

- **`offer_loot(items, gold, silver, copper, source)`** põe o saque no chão:
  `"Espada Curta; Poção de Cura:2; Anel de Osso:1:lembrança, não faz nada"`
  (quantidade e descrição opcionais). Chamar de novo com o saque aberto
  acrescenta. Recusa em combate e sem grupo.
- A **conferência de item inventado** do `add_item` foi extraída para
  `_conferir_item_novo` e roda no `offer_loot`: o aviso de item fora do SRD com
  efeito mecânico volta para o mestre na hora de pôr no chão. O verificador do
  servidor (`_check_itens_inventados`) passou a olhar também o saque aberto, e
  `justify_custom_item` aceita o item que ainda está no chão.
- O peso de cada item é gravado no saque (`_peso_do_item`), sem ir à rede de
  novo a cada redesenho.
- `loot_snapshot()`: os itens com quanto sobra no chão, e cada um do grupo com
  o que vai levar, a **carga atual e a prevista** (com o estado: livre,
  sobrecarregado, imóvel) e as moedas que recebe.
- `loot_action`:
  - `dar` / `devolver` (item por id ou nome, na quantidade pedida; morto e
    quem não é do grupo não levam);
  - `dar_tudo` (o que resta de um item, ou do chão inteiro, para uma pessoa) e
    `repartir` (por igual entre os vivos; a unidade que sobra vai para quem
    está com a menor fração da carga ocupada);
  - `moedas` (`igual`, com o resto de cada moeda uma unidade para cada um dos
    primeiros; ou tudo para uma pessoa);
  - `concluir` (os itens entram nos inventários, empilhando como o
    `add_item`, e o que ninguém pegou fica para trás);
  - `deixar` (ninguém leva nada).
- O resumo do combate vencido (`combat_recap_payload`) e a instrução do mestre
  mandam usar `offer_loot` para o saque, e não `add_item`/`modify_currency`,
  que ficam para o que é dado a uma pessoa.

## A tela (`static/js/loot.js`)

- Abre **sozinha pela fila**, depois do nível e do grimório (a Força nova muda
  a carga) e antes do descanso. Fechada no ✕ vira a pílula "Saque para
  dividir"; o saque continua no chão.
- À esquerda o que está **no chão**, com um botão por pessoa ("Dar para:") e as
  moedas com a escolha de divisão. À direita **quem leva**: a barra de carga
  com o peso atual, a parte que o saque acrescenta em cor mais forte, a marca
  da metade e o estado que piora em vermelho ("livre → sobrecarregado"), além
  do que cada um leva com "Devolver" (a pilha inteira).
- **Em lote.** Dar dez flechas eram dez toques, cada um esperando o servidor.
  A pilha agora vai inteira, com − e + para dar só parte; o alto da lista
  entrega **tudo o que está no chão** a uma pessoa ou reparte entre todos.
- **A espera aparece.** O rosto tocado pulsa até a resposta; no Concluir o dado
  gira com "Guardando nas mochilas…" (`window.guardando`, em `utils.js`, que a
  Fogueira também usa), cada um guarda o que ganhou, e só então a tela sai. Se
  a gravação falha, o botão volta.
- **Concluir** diz quantos itens ficam para trás, põe tudo nas fichas e manda
  `[SAQUE RESOLVIDO NA TELA]` com quem ficou com o quê; **Deixar tudo para
  trás** manda `[SAQUE DEIXADO NA TELA]`. As duas são mensagens internas: não
  aparecem no chat ao reabrir a campanha.

## Nenhuma tela abre por cima das fichas

As telas que abrem sozinhas (nível, grimório, descanso, loja e saque) só
conheciam umas às outras e a Mochila. As fichas do local, do personagem e do
herói ficaram de fora da lista, e o descanso ou a loja podiam abrir por cima
delas. Agora todas esperam a ficha fechar.

## Testes

`test_saque.py` (13) cobre o saque no chão sem tocar nas fichas, acrescentar,
recusas, dar e devolver com a carga prevista, unidades divididas, morto e nome
inválido, moedas por igual com resto e tudo para um, concluir com empilhamento
e o que fica para trás, deixar, combate, item inventado cobrado no chão (e a
justificativa), a ferramenta e o resumo do combate, e as rotas.
`test_saque_navegador.py` (6) confere a abertura sozinha, dar e devolver com a
carga prevista, moedas para uma pessoa, concluir com a mensagem ao mestre e o
item na mochila, a pílula, e que o saque espera a ficha do herói fechar.
`test_ficha_heroi_navegador.py` confere o mesmo para o descanso. Capturas
novas (`scripts/capturar_telas.py`): `saque-no-chao` e `saque-divisao`.
