[Documentação](../README.md)

# Personagens

## Ficha do personagem

Quase tudo o que o jogo sabe sobre um NPC já estava gravado e não aparecia em
lugar nenhum: a atitude (-100 a +100) e o motivo de cada mudança
(`adjust_attitude` guarda as últimas cinco), as missões que ele encomendou
(`quests[...]["quem_deu"]`), os eventos em que aparece
(`events[...]["characters_involved"]`) e onde ele está. O cartão da
Enciclopédia abria direto o editor e mostrava as `notes`, campo que o editor
sugeria para "objetivos secretos": spoiler na frente do jogador.

### Dados

- `rpg/personagens.py`, `ficha(nome)`: quem é (descrição, traços, status),
  onde está e o alcance (o do grupo é o local atual), a atitude com a faixa e a
  conduta de `_faixa_atitude` e o histórico do mais recente para o mais antigo,
  o que o grupo sabe, as missões que deu, os eventos em que aparece (os
  últimos oito), a loja onde trabalha (quando o `local` é uma loja) e se dá
  para falar com ele agora (perto, vivo, não preso nem desaparecido).
- Nomes casam sem caixa nem acento. Nos eventos, o nome precisa ser um item da
  lista ("Brom, Lyra" ou "Guarda Tiel; Brom") ou uma palavra inteira do texto:
  "Bromwell" não conta como Brom.
- **O que o grupo sabe** é campo novo, `conhecido`: uma lista de fatos, sem
  repetidos, no máximo trinta (`limpar_conhecido`). O mestre registra com a
  ferramenta nova `add_character_knowledge(nome, fato)` quando o grupo
  descobre algo. Fato repetido volta com "Nota:", vazio com "Aviso:".
- **As `notes` continuam do mestre** e não entram na ficha. A instrução do
  agente explica a diferença: segredo ainda não revelado vai em `notes`, o que
  o jogador já descobriu vai em `add_character_knowledge`.
- O bloco de cena mostra ao mestre, em cada personagem relevante, "Grupo sabe:"
  com os três fatos mais recentes, para ele não contar de novo nem contradizer.

### A tela

`static/js/personagens.js`, `GET /api/characters/sheet?nome=`. Usa a moldura e
as classes da ficha do local, para as duas lerem igual. Abre pelo cartão do
personagem na Enciclopédia (o do grupo continua abrindo o editor) e pelo "Ver
ficha" em "Quem está aqui" na ficha do local. Mostra:

- nome, status, "Em Forja de Cliviate" (abre a ficha do local), descrição e
  traços;
- **Relação com o grupo**: a barra de hostil a leal com o meio marcado, a
  faixa, a conduta e cada mudança com o sinal, o motivo e o capítulo;
- **O que o grupo sabe**;
- **Ligações**: a loja onde trabalha, as missões que deu e os eventos.

"Falar com" e "Ir até onde está" mandam ao mestre a mesma fala comum da ficha
do local ("Quero falar com Brom.", "Vamos até Forja de Cliviate."). Longe do
grupo, "Falar com" fica travado e diz por quê. "Editar personagem" abre o
editor de sempre.

### Nos editores

O editor do jogo e o da campanha (menu) ganharam "O que o grupo sabe (um fato
por linha; aparece na ficha)", e "Notas" virou "Notas do mestre (segredos; não
aparecem na ficha)". O `PUT /api/memory/characters/<nome>` aceita `conhecido`
mesmo em personagem que ainda não tinha o campo, e
`normalizar_campanha_editada` limpa a lista e a preserva quando o editor não a
manda.

### Testes

`test_personagens.py` cobre a ficha (notas fora, alcance, morto perto, membro do
grupo), a atitude e o histórico, as missões, os eventos sem confundir nomes
parecidos, `add_character_knowledge` (repetido, vazio, desconhecido, limite),
o bloco de cena, a rota e os dois editores no servidor.
`test_personagens_navegador.py` abre a ficha pela Enciclopédia e pela ficha do
local, confere cada seção e que as notas não aparecem nem no cartão, clica em
"Falar com" e "Ir até onde está", confere o personagem longe e sem histórico e
grava pelo editor o que o grupo sabe. `test_editor_campanha_lugares_navegador.py`
ganhou o campo no menu, salvando sem perder o histórico da atitude. Capturas:
`personagem-ficha` e `personagem-longe`.

## Índice de personagens

A Enciclopédia da barra lateral era o único lugar que listava todos os
personagens, numa coluna estreita e sem busca. O índice é uma tela.

### Motor (`rpg/personagens.py`, `indice`; `GET /api/characters/index`)

- Cada personagem com a **categoria** (grupo, conhecido, inimigo, morto; um
  membro do grupo morto vai para os mortos), se está **aqui** (no mesmo lugar
  que o grupo, pela mesma regra de alcance da ficha do local; morto não conta),
  onde está, a descrição curta e a relação com o grupo, só para quem o mestre
  já mexeu na atitude.
- Ordem: o grupo, quem está aqui, depois conhecidos, inimigos e mortos, por
  nome.
- A contagem por filtro: todos, aqui, grupo, conhecidos, inimigos, mortos.

### A tela (`static/js/elenco.js`)

- Busca sem caixa nem acento pelo nome, pelo lugar, pela descrição e pela
  situação; filtros com a contagem do motor.
- Clicar abre a ficha que já existe: a do herói para quem é do grupo e tem
  ficha, a do personagem para os demais.
- **Novo personagem** e **Novo membro do grupo** abrem o editor de sempre.
- Aberta, a fila de telas a redesenha; as telas que abrem sozinhas esperam
  ela fechar.

### Testes

`test_indice_personagens.py` (9) cobre a ordem, as categorias, quem está aqui,
a contagem, a atitude só quando mexida, a descrição curta, membro do grupo
morto e a rota. `test_elenco_navegador.py` (7) confere a lista com a contagem,
os filtros, a busca sem acento por nome, lugar e descrição, a ficha certa ao
clicar, o editor para novo personagem e novo membro, o redesenho com a tela
aberta e o saque esperando. Regressões injetadas (sem redesenho, saque por
cima, busca só no nome, herói abrindo a ficha de NPC, filtro "aqui" ignorado,
morto contado como presente, membro morto no grupo) foram todas pegas.
Capturas novas (`scripts/capturar_telas.py`): `personagens-indice` e
`personagens-aqui`.
