[Documentação](../README.md)

# Tela de equipamento ("A Mochila")

A sexta tela junta o que estava espalhado em três ferramentas e no editor
livre da ficha: **o que está no corpo** (e a CA que isso dá), **o que está na
mochila** (e quanto pesa) e **o que ainda não foi conferido no SRD**.

**Não abre sozinha.** Nada no mundo pede "agora arrume a mochila"; ela abre
pelo atalho **Mochila** no cartão de cada personagem do grupo (ao lado do
Grimório, para quem conjura). Fechar não manda nada ao mestre — vestir uma
armadura não é cena. Com ela aberta, as outras telas esperam, e a fila só a
redesenha com o que mudar no chat (saque, compra, venda).

**O que mostra.** No cabeçalho, os três números que mudam a cada clique: a
CA, a barra de carga com as marcas de 1/3 e 2/3 (acima da segunda,
desvantagem) e as moedas. À esquerda os doze slots, sempre na mesma ordem —
armadura, escudo, mão principal, mão secundária, pescoço, dois anéis, capa,
pés, mãos, cabeça e cintura —, com o botão **Tirar** nos ocupados. À direita os
itens, cada um com peso, onde está equipado, a marca "próprio da campanha" e
os botões:

- **vestir/empunhar** num slot possível, com a **prévia de CA** ("Armadura
  CA 14 → 16") antes de vestir — é o que faz a troca ser decisão;
- **Identificar**, só para item que parece mágico e nunca passou pelo SRD
  (`add_item` confere na entrada; item vindo do editor ou de saque antigo não
  passou);
- **Largar 1**.

A regra de onde cada item pode ir, a prévia e o peso vêm do motor
(`inventory_snapshot`); os botões chamam `equip_item`, `unequip_item`,
`remove_item` e `identify_item` (`inventory_action`, só despacho).

## O que a Mochila expôs

Construí-la passou por `equip_item`, `remove_item` e `sell_item`, e os três
tinham defeitos que nenhum teste via. Medidos no commit anterior, guerreira
de DES 10:

```
vestiu Cota de Malha                       CA 16
vendeu a Cota de Malha na loja             CA 16, inventário vazio, slot armadura: "Cota de Malha"
equip_item("Corda de Cânhamo") sem slot    foi para [armadura], tirou a cota, CA 10
1 Adaga em arma_principal e arma_secundaria  aceitou
equip_item de item que não existe          "'Espada Inexistente' não está..." (sem prefixo)
```

- **O que sai da mochila sai do corpo.** `remove_item` e `sell_item` agora
  chamam `_desequipar_o_que_saiu`: se sobram menos unidades do que slots
  ocupados, o slot solta (a mão secundária primeiro) e a CA é recalculada — o
  texto da ferramenta diz "CA 16 → 10". Item equipado que nunca esteve no
  inventário (ficha antiga, editor) não é tocado; a tela o marca como "fora
  da mochila".
- **Item desconhecido não tem slot.** Sem slot, `equip_item` usa o que sabe
  (`_slots_para_item`: armadura e escudo pela tabela, arma pelo nome, amuleto
  por palavra); o resto é recusado pedindo o slot. Armadura e escudo, mesmo
  com slot explícito, só entram se o motor souber a CA; armadura não entra em
  slot de arma.
- **Uma unidade, um slot.** Duas adagas vão nas duas mãos; uma não.
- **Recusas com prefixo** (`Erro:`/`Nota:`) em `equip_item`, `unequip_item`,
  `remove_item` e `identify_item`, que também passou a usar `_get_char`.
- `arma_secundaria` virou slot de primeira classe no `equip_item` (antes só
  existia se o editor a tivesse criado na ficha).
- `identify_item` marca o item como conferido (`identificado`, e `custom`
  quando não está no SRD), para a Mochila não oferecer "Identificar" de novo.

## Identificar: nome em português, casamento exato e retorno na tela

Três defeitos no botão, e mais um na conferência que vinha junto:

- **O SRD é em inglês.** "Manto Élfico" não achava "Cloak of Elvenkind" e saía
  como item da campanha. Hoje o nome em português está no compêndio de itens,
  com os apelidos; `_candidatos_srd` ainda compõe "cabeça de complemento"
  (`_ITEM_CABECA_PT_TO_EN` × `_ITEM_COMPLEMENTO_PT_TO_EN`: "Anel da Proteção"
  → Ring of Protection) para a variação que ninguém cadastrou.
- **A busca aceitava qualquer resultado.** A busca textual do Open5e procurava
  também nas descrições ("longsword" devolvia a Excalibur's Scabbard), e o
  código gravava a descrição de outro item. Hoje o nome só casa **exatamente**
  com um item do compêndio (`_mesmo_item` ainda aceita o parêntese de "Stone of
  Good Luck (Luckstone)"). Uma tradução errada só deixa de achar; nunca troca o
  item por outro.
- **Sem conexão não era homebrew.** Com o Open5e fora do ar, o item era
  marcado como "próprio da campanha" e o botão sumia para sempre. Com o
  compêndio local a pergunta deixou de existir: não há rede no caminho.
- **O clique não dava sinal.** A consulta leva de meio a um segundo e pouco,
  e nesse tempo a tela não mudava. Agora o botão vira "Consultando…" com um
  indicador girando, o rodapé diz "Consultando o SRD de D&D 5e para Manto
  Élfico…", e os outros botões ficam desabilitados até a resposta. No fim, o
  rodapé diz o resultado em português ("Aria estudou o item por uma hora.
  Anel de prata é Anel de Proteção no SRD (anel, raro, requer sintonização)"),
  o item ganha a marca com o nome oficial em português e fica destacado.

A tela continua passando por `identify_item`. O resultado em dados
(`resultado` na resposta de `inventory_action`) sai do item gravado (`nome_srd`
e `srd`, com tipo e raridade em português), não do texto do mestre.

## Usar fora do combate

A Mochila só equipava, tirava, largava e identificava: beber uma poção depois
da luta exigia pedir ao mestre. Cada item consumível agora traz `uso` no
snapshot, calculado por `_uso_na_mochila` a partir da mesma ficha da tela
tática (`_efeito_de_item`), e `inventory_action("usar", char, item, alvo)`
aplica.

- **Poção de Cura**: "Beber" em si, e "Dar a …" para cada um do grupo que não
  esteja morto (fora do combate não há zonas). Rola a cura, respeita o teto da
  exaustão e levanta quem está caído. Quem está inconsciente ou dormindo não
  bebe sozinho: o botão dele fica travado e outro precisa dar a poção.
- **Poção de Resistência** e **Antitoxina**: duram **1 hora no relógio do
  mundo** (`ate_hora`). `_efeitos` descarta o que passou da hora, então
  `advance_time` encerra o efeito sem nenhum passo extra, e um combate no meio
  não o apaga. Os mesmos itens tomados na tela tática duram o combate.
- **Arremessos** (ácido, fogo alquímico, água benta) e **itens sem efeito
  conhecido** aparecem com o botão travado e o motivo **escrito** embaixo
  (no celular não há hover). O motor recusa com "Aviso:" e não gasta nada.
- **Em combate**, o uso é travado na Mochila com "use pela tela tática": lá ele
  custa Ação ou Ação Bônus, e a Mochila não pode ser um atalho para pular a
  economia do turno.
- O botão travado continua travado depois de outra ação na tela (`ocupar`
  respeita `data-travado`).
- Como o resto da Mochila, usar não manda nada ao mestre: a vida e os efeitos
  ficam na ficha, que ele lê.

- **Poder de item**: cada poder da Trompa, do Cubo de Força ou da Pérola do Poder
  é um botão, com o que ele faz e quantos usos restam. O que o motor resolve,
  resolve ali. O que é de cena, ou mira alguém de fora do grupo, fecha a Mochila e
  deixa "Stelar usa Cubo de Força: barreira contra magia." escrito na conversa, para
  o jogador completar e enviar: é o Mestre quem gasta o uso, por `use_magic_item`.
  O que só existe na luta aparece travado, com o motivo.

`test_mochila_usar.py` (10) cobre o que dá para usar e por quê, beber, dar a
outro e levantar caído, caído que não bebe, teto da exaustão, alvo inválido,
arremesso e desconhecido sem gastar, combate, resistência de 1 hora (sobrevive
a um combate e acaba com `advance_time`) e antitoxina. `test_mochila_navegador.py`
ganhou os botões Beber e Dar a, a cura em outro do grupo, o travado com o
motivo e o combate.
