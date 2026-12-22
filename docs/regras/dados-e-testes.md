[Documentação](../README.md)

# Dados e testes

## Testes e dados

- `roll_dice(sides, count, modifier)`.
- `make_skill_check(char, atributo, dificuldade, advantage, disadvantage, skill, player_roll)`
  resolve o atributo automaticamente pela perícia (Atletismo → FOR,
  Furtividade → DES, etc.). Para personagem **jogável**, passe `player_roll`
  com o d20 que o jogador rolou; para NPC, o mestre/sistema rola.
- `social_check(char, skill, dc, player_roll, target)`, **o jogador informa
  o d20**, o sistema aplica modificador + proficiência. Usado em
  Persuasão/Intimidação/Enganação/Recrutamento.

> **Regra única de rolagem:** todo teste de d20 de um personagem jogável
> honra o dado REAL do jogador. `make_skill_check`, `social_check`,
> `resolve_saving_throw` e `roll_death_save` aceitam `player_roll`; a
> ferramenta nunca inventa o número quando o jogador rolou.

## De quem é o dado (`rpg/dado.py`)

O d20 de um personagem do grupo é do jogador, na bandeja. O dos NPCs é do
sistema. Na luta, a tela tática rola tudo. A regra estava só na instrução do
Mestre, e numa partida real ele a quebrou dos dois lados: rolou sozinho o teste
de uma heroína e, com o dado dela na mão, narrou o fracasso de um 9 sem somar o
bônus da ficha. Agora é código:

- **O pedido** (`ler_pedido`): de "Lyra, role um d20 de Arcana, CD 14" saem
  quem, o quê e a CD. A bandeja abre dizendo isso e quanto o sistema vai somar.
- **A conta** (`resolver`): quando o dado desse pedido chega, o servidor chama
  `make_skill_check` antes de o Mestre falar. O jogador vê o cartão na hora, e o
  Mestre só narra. Teste de conversa fica com o Mestre, porque a CD depende da
  atitude de quem ouve (`social_check`).
- **A ferramenta** (`antes_da_ferramenta`, o `before_tool_callback` do agente):
  teste de herói sem o dado do jogador é recusado; com o dado na mesa, vale o
  número que caiu. A salvaguarda recebe o total: antes ia o d20 puro.
- Se o jogador rolou e a resposta saiu sem conta nenhuma, o verificador cobra
  (`_check_dado_ignorado`).
- **A desvantagem vale com o dado do jogador** (envenenado, exausto, carga,
  armadura). Ele rola um d20, o sistema rola o segundo e vale o menor; o cartão
  mostra os dois, e a bandeja avisa antes (`motivo_da_desvantagem`). Antes ela era
  ignorada, e o veneno não fazia nada fora da luta.
- **Um teste, um cartão.** Na correção da resposta, o dado que já caiu não é rolado
  de novo, e o mesmo resultado não aparece duas vezes no chat.

A cena reescrita pelo verificador não é mais anunciada: o jogador não viu a
primeira versão, e "o mestre refaz a cena" só o fazia procurar um erro. Também
deixaram de refazer a cena por engano os inimigos que caíram na luta que está
sendo narrada e o item inventado que já tinha sido cobrado.
