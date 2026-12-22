[Documentação](../README.md)

# Carga e loja

O inventário era uma lista sem peso e sem preço: dava para carregar oito
armaduras de placas e uma bigorna, e "comprar" era o mestre digitar um número
de ouro de cabeça. Duas consequências chatas — saque nunca era **escolha**
(leva tudo), e o preço do mesmo item variava conforme o humor da cena.

Peso e preço saem do [compêndio de itens](itens.md#o-compêndio-de-itens-rpgitenspy), em quilos e em **peças de
cobre**. Fora dele, uma tabela curta de aproximação só do que aparece numa mesa
("Poção Estranha"); e 0,5 kg como último recurso. Nada disso vai à rede.

O preço era em ouro inteiro: tudo abaixo de 1 po custava 1 po (a tocha de
1 pc, a ração de 5 pp, a clava de 1 pp), e 20 tochas saíam por 20 po. Hoje a
loja guarda `preco_pc` (loja salva com `preco` em ouro é convertida na
primeira leitura), o mestre escreve o preço em ouro ou com a moeda ("5 pp",
"2 pc"), e a venda paga nas moedas certas (metade de uma clava são 5 pc).
Tesouro (gema, obra de arte, mercadoria) vende pelo valor cheio; o valor vem
do item (`valor_po`), do SRD ou do nome ("Rubi (50 po)"). A poção achada no
saque também vende, pela metade da tabela.

A tabela era local, e não o Open5e, por dois motivos concretos, os dois medidos:

- **O SRD é em inglês.** As consultas iam com o nome em português, então
  `open_shop("Forja do Torbin", "Espada Longa; Cota de Malha; Escudo")`
  respondia *"Nenhum item com preço. O SRD não conhece: Espada Longa, …"* e
  recusava o estoque inteiro. Hoje o nome em português é procurado no
  compêndio, e a loja não depende de a API estar no ar — um `HTTP 0` da
  Open5e não pode fechar o comércio da campanha.
- **`/v1/armor/` não tem peso.** O campo `weight` volta vazio nas 13
  armaduras; conferido uma a uma. Não existe fonte remota para isso.

Enquanto `_peso_do_srd` não era chamado por ninguém — código morto, com um
docstring que prometia o contrário —, uma Cota de Malha pesava os 0,5 kg do
último recurso em vez de 25 kg. O sistema de carga inteiro foi construído
para que armadura pesada seja uma escolha, e armadura era exatamente o que
ele não enxergava.

## Os nomes de armadura

Ligar `ARMOR_TABLE` ao SRD expôs que três nomes estavam com a estatística de
**outra** armadura. Em pt-BR "Cota de Malha" é *chain mail* — CA 16, pesada,
75 po, 25 kg —, e a tabela dava a ela CA 14 média com bônus de DES, que é
brunea. Quem tinha os números certos era `armadura de cota de malha`, um nome
que ninguém digita. O `menu.js` já mostrava "Cota de Malha — CA 16. Armadura
pesada" no wizard: o motor era o lado errado.

| nome | antes | agora | por quê |
|---|---|---|---|
| `cota de malha` | CA 14, média | CA 16, pesada | é *chain mail* |
| `cota de placas` | CA 16 | CA 18 | é o que o wizard já prometia |
| `gibão de peles` | CA 11, leve | CA 12, média | é *hide* |

Nenhuma chave antiga foi removida — todas continuam como apelido, então nenhum
personagem salvo perde a armadura na atualização; ele passa a receber a
estatística certa. A CA só é recalculada ao equipar, importar ou salvar pelo
editor, nunca ao abrir a campanha, então a mudança não acontece no meio de uma
cena. Faltavam ainda os nomes oficiais de metade da tabela (*camisão de malha*,
*peitoral*, *brunea*, *armadura de talas*, *acolchoada*, *cota de anéis*): foram
acrescentados, e agora as 13 armaduras do SRD têm nome em português.

Dois efeitos colaterais que só apareceram na conferência cruzada:

- `escudo sagrado` é o escudo que o preset de **paladino** do wizard equipa, e
  não estava na `ARMOR_TABLE`. Todo paladino criado pelo wizard saía com 2 de
  CA a menos, calado.
- Os três call sites faziam `ARMOR_TABLE.get(nome.lower())` — casamento exato.
  Quem escrevesse `cota de aneis` sem acento ficava sem armadura nenhuma.
  Agora passam por `_armadura_na_tabela`, que ignora caixa e acento.

`wzArmorCA` em `static/js/menu.js` é o **espelho** dessa tabela: é o número que
o jogador vê no wizard, contra o número que ele recebe em jogo. Duas tabelas
independentes é o que gerou o problema, então
`test_o_wizard_promete_a_ca_que_o_motor_entrega` lê o `menu.js` de dentro do
pytest e compara entrada por entrada.

Capacidade = **FOR × 15 lb (FOR × 6,8 kg)**, com a regra variante de carga do
Livro do Jogador: acima de 1/3 o personagem fica **sobrecarregado** (-3 m);
acima de 2/3, **muito sobrecarregado** (-6 m e desvantagem em ataques, testes e
salvaguardas de FOR, DES e CON — não em INT, SAB ou CAR, porque a mochila
atrapalha o corpo, não o raciocínio); acima do total, não anda. Antes era uma
mistura das duas regras: a partir da metade, -3 m e a desvantagem de uma vez.
As telas mostram as duas marcas (1/3 e 2/3) na barra de carga.

O que vai dentro de uma **Bolsa de Contenção** (226 kg), **Mochila Prática** (54
kg) ou **Buraco Portátil** não pesa: "Guardar na bolsa" e "Tirar" na Mochila
(o equipado não entra; sem a bolsa, tudo volta a pesar). `check_encumbrance` mostra a conta e os itens mais
pesados.

Lojas: `open_shop`, `list_shop`, `buy_item`, `sell_item`. A compra desconta da
bolsa **trocando ouro/prata/cobre sozinha** (50 pp pagam 5 po) e uma compra
recusada por falta de dinheiro não tira nada do estoque. A venda paga
**metade** da tabela: sem isso, comprar e revender pelo mesmo preço seria uma
torneira de ouro.

`open_shop` na mesma loja **acrescenta** ao estoque — item repetido tem preço
e quantidade atualizados, o resto fica. Antes ela substituía, então a segunda
chamada para pôr um item a mais apagava a loja, e o que o grupo já tinha
esgotado voltava cheio.

Cada item aceita uma **descrição** depois de `|`
(`"Amuleto do Corvo:75:1|dá vantagem em Furtividade"`), e ela viaja com o item
até o inventário de quem comprar. Sem isso a loja era desvio da conferência de
item inventado: `buy_item` chamava `add_item` sem descrição, `_tem_efeito_mecanico`
não tinha o que ler, e uma "Lâmina Rúnica de Vhar" de 200 po era arquivada como
"só sabor" — o verificador não dizia nada.

Fechar só isso não bastava, porque o mestre pode simplesmente não descrever.
Nome mágico fora do SRD **sem descrição nenhuma** agora é uma terceira
categoria (`efeito_desconhecido`), e ela é cobrada: não dá para saber se é
lembrança de família ou espada +3, e "não faz nada, é sentimental" é resposta
válida que encerra o assunto. `buy_item` entrou em `_ITEM_TOOLS` para que a
conferência rode no turno da compra, e em `stateful` para que a rodada de
correção não cobre o ouro do jogador duas vezes pelo mesmo item.

**Loja gerada pelo tipo e pelo porte.** `open_shop(..., kind="forja",
size="cidade")` monta o estoque do SRD sozinho (`_gerar_estoque`): a forja tem
as armas e as armaduras que cabem no porte (no vilarejo, só armas simples e
armadura leve; placas, só na metrópole) e munição; o armazém, o equipamento de
aventura; o boticário, poções e antitoxina; o templo, água benta e pergaminhos
de magia de clérigo; a loja arcana, focos, grimórios, pergaminhos de mago e
itens mágicos; o joalheiro, anéis e amuletos. O porte (vilarejo, vila, cidade,
metrópole) decide a raridade máxima à venda (comum, comum, incomum, raro),
quantos itens mágicos há (de 0-1 a 4-7) e quanto o lojista tem para comprar
do grupo (50, 200, 1.000 e 5.000 po). O sorteio é repetível pela semente (o
nome da loja e a semana): a mesma forja, na mesma semana, tem as mesmas
espadas. `items` continua valendo, para o que o mestre quiser a mais.

- **Preço de item mágico pela raridade** (`_preco_de_raridade_pc`, faixas do
  Guia do Mestre: 75, 300, 2.500, 25.000 e 100.000 po), metade para
  consumível; o pergaminho pela raridade do círculo; a arma e a armadura +N
  somam o preço da base. A loja passou a vender e a comprar item mágico.
- **Bolsa do lojista** (só na loja com porte): comprar enche, vender esvazia,
  e o que ele não tem para pagar ele recusa. A tela mostra quanto ele tem e
  trava o botão de vender o que passa disso.
- **Reposição** (`_repor_se_passou_a_semana`, a cada 7 dias do relógio, na
  próxima leitura das lojas): a loja gerada sorteia o estoque da semana; a
  montada à mão volta às quantidades de quando foi aberta; a bolsa volta a
  pelo menos a de base. O esgotado fica na prateleira com zero (e some da tela)
  até lá.
- **Recompra:** o que o grupo vende fica na prateleira, pelo preço de tabela.
- **Só onde o grupo está** (`_loja_daqui`): `buy_item`, `sell_item` e
  `haggle` recusam a loja de outra cidade; dentro da mesma cidade (a taverna
  que fica nela) vale.

**Sem `kind`, o motor não confere o estoque.** Uma forja vendendo poção passa
sem aviso: `open_shop` só cuida de preço, estoque e bolsa. Quem mantém a coerência
é o mestre, e a instrução dele diz isso explicitamente. O SRD traz `category`
(`Martial Melee Weapons`, `Medium Armor`), então dá para conferir um dia —
`test_forja_pode_vender_pocao` existe para avisar quando esse limite mudar.
