[Documentação](../README.md)

# Tela de descanso ("A Fogueira")

A quarta tela. Ela não existe por ser um laço (como combate e loja) nem para
impedir invenção de regra (como a de nível): existe porque, no 5e, **quem gasta
os dados de vida é o jogador**, um de cada vez, olhando quanto curou. Guardar
dado para amanhã é a decisão que dá peso à reserva — e no chat ninguém tomava
essa decisão: o motor rolava tudo de uma vez.

**Quem abre é o mestre.** A tela não tem botão de "descansar agora": é a ficção
que diz se o acampamento é seguro. A IA chama `offer_rest("curto")` ou
`offer_rest("longo", "na estalagem do Passo de Vhar")`, a proposta fica gravada
na campanha (é estado do mundo, vale em qualquer aba) e a tela abre sozinha,
uma vez por proposta. Cada proposta tem um id tirado de um contador que
sobrevive a ela — se o id viesse da própria proposta, apagada ao concluir, o
próximo descanso nasceria com o mesmo número e a tela acharia que já tinha
aberto.

## Descanso curto

Um cartão por personagem do grupo, lado a lado: descansar é uma decisão
coletiva, e só dá para decidir quem gasta e quem guarda vendo todos. Cada
cartão mostra a vida, **um marcador por dado da reserva** (cheio = disponível,
vazio = gasto), a regra do dado (`1d10 +3 por dado`) e o botão **Gastar 1
dado**. Quando o botão trava, ele diz por quê — *Vida cheia*, *Reserva vazia*,
*Morto* — em vez de só apagar.

**Não descansar** trava depois do primeiro dado. A cura já aconteceu, e
cancelar apagaria a hora de descanso que pagou por ela: seria a cura infinita
de volta, pela tela. O motor recusa também; o botão travado só evita oferecer
o clique. **Concluir descanso** passa a hora (uma vez para o grupo) sem gastar
mais nenhum dado.

## Descanso longo

Não há decisão por personagem, então o cartão mostra o que a noite vai fazer
(vida e mana cheias, quantos dados de vida voltam — metade da reserva, conta
feita no motor —, exaustão menos um) e, principalmente,
**quem não pode dormir ainda e quanto falta** para as 24 horas. Quem pode dormir
é decidido *antes* de alguém dormir: o primeiro `long_rest` avança o relógio 8
horas, e decidir dentro do laço fazia o resultado depender da ordem do grupo —
quem descansou há 20 horas era recusado se viesse primeiro e aceito se viesse
depois de outro ter passado a noite. Se ninguém pode, **Dormir 8 horas** trava.

A noite tira as condições com duração e mantém as indefinidas. Doença e
maldição **não** saem com o descanso: o código dizia isso no comentário e fazia
o contrário, removendo justamente as duas (coberto por
`test_duracao_das_condicoes.py`).

## O que fecha a tela

- **Concluir** manda `[DESCANSO RESOLVIDO NA TELA]` com o resumo (dados
  gastos, hora nova) para a IA narrar; **Não descansar** manda
  `[DESCANSO CANCELADO NA TELA]`.
- **Emboscada:** `roll_initiative` apaga a proposta. A tela aberta se fecha no
  próximo sincronismo, em vez de oferecer depois da luta uma hora de sossego
  que não houve.
- O **✕** só fecha: a proposta continua, e fica a pílula "Descanso curto
  aberto". Recarregar a página não reabre.

Na fila de telas o descanso vem depois do nível e antes da loja: é o mestre
que abre o descanso no meio da cena, e a loja é só um lugar onde o grupo por
acaso está parado.

## Mesmo contrato das outras telas

`rest_action` é **só despacho**: `dado` chama `use_hit_die`, `concluir` chama
`short_rest(nome, hit_dice=0)` ou `long_rest` para cada um, `cancelar` apaga a
proposta. `test_a_tela_passa_pelas_MESMAS_funcoes_do_mestre` espia as três.

## Quatro pílulas no mesmo canto

O empilhamento das pílulas de voltar era CSS de irmão — uma regra por
combinação de pílulas visíveis. Com três eram três regras; com a quarta seriam
sete. Agora `empilharPilulas()` (em `game.js`) dá a cada pílula visível a sua
posição na pilha (`--pilula-ordem`), um `MutationObserver` na classe `hidden`
refaz a conta, e o CSS só multiplica por 56px. As telas continuam sem saber
umas das outras. `test_pilulas_de_loja_e_descanso_nao_se_sobrepoem` mede as
duas caixas.
