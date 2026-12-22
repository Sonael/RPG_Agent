[Documentação](../README.md)

# Ficha do herói

Clicar no cartão de um membro do grupo abria o editor da ficha: um formulário
de campos travados (as telas controlam nível, atributos, itens e magias) que
não respondia a pergunta que o jogador faz na mesa, "quanto eu somo nisso?".
O bônus de perícia, a salvaguarda e o acerto com a arma não apareciam em
lugar nenhum; o `/ficha` do chat mostrava só atributos, CA e equipamento.

## Motor

`tools_dnd.hero_snapshot(nome)` monta a ficha de leitura com as mesmas funções
que resolvem as jogadas, para o número mostrado ser o número usado:

- vida (com PV temporários e o teto da exaustão), mana, CA, iniciativa,
  proficiência, percepção passiva e dados de vida;
- **CD de magia e ataque mágico** de quem conjura: 8 + proficiência + o
  atributo de conjuração da classe, e proficiência + o mesmo atributo. O
  motor não tinha nenhum dos dois — o mestre pedia "role Destreza CD 14" de
  cabeça e o jogador não sabia a CD das próprias magias. Os números também
  entram em `get_character_sheet`, que é onde o mestre lê a ficha, e a
  instrução dele manda usar a do conjurador em vez de chutar;
- **deslocamento** em metros: 9 m, ou 7,5 m para anão, halfling e gnomo; mais
  o Movimento Sem Armadura do monge (que cai com armadura ou escudo) e o
  Movimento Rápido do bárbaro (que cai com armadura pesada); menos o que o
  motor já modela — exaustão de nível 2 corta pela metade e a de 5 zera,
  sobrecarga tira 3 m e carga acima do limite prende no lugar. As notas do
  que somou ou cortou aparecem ao lado do número;
- atributos com modificador e salvaguarda, que soma a proficiência só nas
  salvaguardas da classe (`CLASS_DATA["saves"]`);
- perícias com o bônus e a marca de proficiente;
- ataques das armas equipadas com as contas de `attack_roll`: atributo pela
  arma (distância usa DES, acuidade usa o maior), proficiência, Arquearia no
  acerto, Duelo no dano, a nota da Grande Arma e o crítico aprimorado. O dado
  vem do SRD; arma que não está lá mostra "dado do mestre", como no combate;
- estado: condições com duração, exaustão, concentração, testes de morte (com
  0 PV) e carga, além de resistências, imunidades e vulnerabilidades;
- habilidades, equipamento, moedas, XP e se pode subir de nível.

Não grava nada.

## Um desencontro que a ficha expôs

A lista de perícias de cada classe vivia dentro do `social_check`, e só ele
somava a proficiência. O `make_skill_check(..., skill="percepção")` rolava
só o atributo: a mesma perícia dava totais diferentes conforme a ferramenta
que o mestre chamava. A tabela virou `PERICIAS_DA_CLASSE`, no módulo, lida
pelas duas ferramentas e pela ficha; `make_skill_check` com perícia da classe
soma a proficiência e mostra "+2(prof)" no resultado. Sem `skill`, continua
sendo teste de atributo puro.

## A tela

`test_conjuracao_e_deslocamento.py` (10) cobre as duas contas por classe e
raça, o que a armadura tira do monge e do bárbaro, exaustão e carga, e as
linhas na ficha que o mestre lê.

`static/js/herois.js`, `GET /api/heroes/sheet?personagem=`. Mesma moldura das
fichas do local e do personagem, mais larga. Cabeçalho com seletor de herói,
classe, raça, nível, barra de XP e as marcas de estado; a faixa de recursos;
à esquerda atributos e salvaguardas e as perícias; à direita ataques,
habilidades (a descrição abre no clique), equipamento e quem é.

Os botões levam às telas que mudam a ficha: "Subir de nível" (ou "Escolhas
de nível", com escolha pendente), "Grimório" para quem conjura, "Mochila" e
"Corrigir ficha", que abre o editor de antes. Aberta, a fila de telas a
redesenha quando o mestre muda algo no chat. No celular a ficha rola inteira
com o rodapé preso embaixo.

O cartão do grupo com ficha D&D abre a ficha do herói; membro sem ficha D&D
continua no editor.

## Testes

`test_ficha_heroi.py` (11) cobre quem entra, recursos, salvaguardas, perícias
e percepção passiva, o bônus igual ao do `make_skill_check`, o ataque com as
contas do `attack_roll`, Arquearia e crítico aprimorado, estado e defesas,
"pode subir", que a ficha não muda nada e a rota.
`test_ficha_heroi_navegador.py` (7) abre pelo cartão (e não o editor), confere
os números da tela contra o motor, condições e habilidades, troca de herói,
os botões para Mochila e tela de nível, "Corrigir ficha" e o redesenho.
Capturas: `heroi-ficha` e `heroi-conjuradora`.
