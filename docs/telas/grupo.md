[Documentação](../README.md)

# Visão geral do grupo

Para decidir descanso e divisão de itens o jogador abria a ficha de cada
herói, uma por vez, e fazia a conta de cabeça: quem está ferido, quem ainda
tem dado de vida, quem já pode dormir, quem aguenta carregar a cota de malha.

## Motor (`rpg/grupo.py`, `GET /api/party/overview`)

Nenhuma regra nova: cada número sai da mesma conta do resto do jogo (a ficha
do herói, a tela de descanso e a carga). `group_snapshot()` devolve:

- `herois`: um por membro do grupo com ficha, com vida (e o teto da
  exaustão), mana, CA, dados de vida (e quantos o descanso longo devolve),
  exaustão, testes de morte, concentração, condições, efeitos, moedas, itens,
  nível pendente (`pode_subir` ou escolhas por fazer) e se conjura.
- Por herói, `descanso`: `pode_longo` e `faltam_horas` (as 24 horas do
  `long_rest`) e `curto_ajuda`, que só é verdade para quem está ferido e ainda
  tem dado de vida. Vida no teto da exaustão conta como cheia.
- Por herói, `carga`: kg, capacidade, `limite_sobrecarga` (metade da
  capacidade), `folga_kg` antes de ficar sobrecarregado e `perto_do_limite`
  (80% dessa metade).
- `precisa`: o que falta a ele (caído, vida, mana, exaustão).
- `resumo`: a frase do descanso ("O descanso curto ajuda Stelar. Helena sem
  dado de vida: só o longo cura. Descanso longo: Helena e Natasha já podem;
  Stelar só daqui a 14h."), a da carga ("Mais folga para carregar: ...
  Perto do limite: Natasha."), quem tem nível pendente e o que os botões
  precisam saber. Morto aparece no cartão e fica fora das contas.

## A tela (`static/js/grupo.js`)

- Abre pelo atalho **Grupo** e pela hora do relance, na barra lateral. Mesma
  moldura das fichas.
- No alto, o resumo e **Pedir descanso curto** / **Pedir descanso longo**, que
  mandam ao mestre a fala do jogador ("Vamos fazer um descanso curto."); ele
  decide se a ficção permite e abre a tela de descanso. Os botões travam em
  combate, sem ninguém ferido, ou quando ninguém ganha com aquele descanso;
  com o mestre respondendo, avisam e não mandam.
- Um cartão por herói: nome (abre a ficha), classe, nível e CA, selo **Subir
  de nível** / **Escolha de nível** (abre a tela de nível), marcas de estado,
  barras de vida e mana, dados de vida, situação do descanso, barra de carga
  com o traço onde começa a sobrecarga, itens e moedas, o que precisa, e os
  atalhos para a Mochila e o Grimório.
- Aberta, a fila de telas a redesenha: dano ou item dado pelo mestre aparece
  na hora. As telas que abrem sozinhas esperam ela fechar.

## Testes

`test_grupo.py` (13) cobre o cartão por membro com ficha, vida, mana e dados
de vida, o teto da exaustão, o descanso de cada um e o resumo, sem feridos e
em combate, a carga com folga e perto do limite, sobrecarregado, nível
pendente, condições e caído, morto fora das contas, grupo vazio e a rota.
`test_grupo_navegador.py` (9) confere a abertura pela barra lateral, os
números do motor nos cartões, o resumo, pedir descanso, o mestre ocupado, os
botões travados sem ferido, os atalhos para ficha, Mochila e nível, o
redesenho com a tela aberta e o saque esperando ela fechar. Regressões
injetadas (saque por cima, mestre ocupado, sem redesenho, botão livre sem
ferido, nível abrindo a ficha, curto sem dado de vida, sem aviso de limite,
morto nas contas, teto da exaustão ignorado) foram todas pegas. Captura nova
(`scripts/capturar_telas.py`): `grupo-visao-geral`.

## Companheiro sem ficha de regras

`group_snapshot` só conhecia quem tem ficha, e a barra lateral desenhava a
mesma lista. Numa campanha D&D, o companheiro que o mestre recrutou pela
narrativa e nunca recebeu atributos **sumia das duas telas** — estava no
grupo para o motor (`is_party_member`), mas não aparecia em lugar nenhum
onde o jogador olha o grupo.

O snapshot passa a devolver `sem_ficha`: nome, papel (da lista `party` ou do
próprio personagem), descrição e se está morto. A barra lista essas pessoas
depois dos heróis, sem números — não há de onde tirá-los —, e a visão geral
dá a elas um cartão de borda tracejada com o papel, a descrição e um botão
para a ficha do personagem, que é onde vivem a história e o que o grupo sabe
delas. Elas não entram no resumo de descanso nem na conta de carga, que
falam de vida, dados de vida e quilos que elas não têm.

`test_grupo.py` ganhou três casos (a lista própria, o resumo intocado e quem
tem ficha nunca caindo nela, com um NPC sem ficha fora do grupo para provar
que a porta não abriu demais) e `test_grupo_navegador.py` mais dois (o cartão
levando à ficha do personagem e a volta à barra lateral).
