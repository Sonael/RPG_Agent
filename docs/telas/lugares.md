[Documentação](../README.md)

# Ficha do local

Os locais eram uma lista plana: Cliviate, a Forja de Cliviate e o Boticário
não se conheciam, e personagem nenhum tinha paradeiro. Só o grupo tinha
(`current_location`). O jogador sabia que estava numa cidade, mas não tinha
como ver o que havia nela nem quem encontrar.

## Dados

- **Local dentro de local.** `save_location(..., dentro_de="Cliviate")` grava
  onde o lugar fica. Chamar de novo sem `dentro_de` mantém o que estava, e um
  local não pode ficar dentro de si nem de um lugar que já fica dentro dele.
- **Lojas entram sozinhas.** `open_shop` já grava a cidade da loja
  (`lojas[...]["local"]`); `rpg/locais.py` trata a loja como um lugar dentro
  dela, sem registro duplicado.
- **Onde o personagem está.** `save_character(..., local="Forja de Cliviate")`
  e a ferramenta nova `set_character_location(nome, local)`, para quando o
  NPC muda de lugar. O grupo não tem `local`: ele está no local atual.
- `save_character` agora parte do que já existia. Antes o personagem era
  recriado só com os campos da ferramenta, e perdia o resto (a atitude, por
  exemplo).
- Nomes casam sem caixa nem acento e são gravados como o lugar está salvo.
  Renomear um local no editor leva junto os lugares de dentro, os
  personagens, as lojas e o local atual (`_renomear_referencias_de_local`).

## Alcance

`locais.alcance(destino)` responde se dá para ir até lá **com um passo** a
partir de onde o grupo está:

| alcance | quando |
|---|---|
| `aqui` | é o local atual |
| `dentro` | fica dentro do local atual (a forja, estando na cidade) |
| `acima` | é onde o local atual fica (a cidade, estando na forja) |
| `vizinho` | fica dentro do mesmo lugar (o boticário, estando na forja) |
| vazio | longe: viagem continua sendo com o mestre |

## A tela

Abre ao clicar num lugar do mapa, no local do relance da barra lateral, ou em
qualquer tela que cite o lugar (`static/js/locais.js`,
`GET /api/locations/state?local=`). Mostra:

- o caminho até o lugar ("Cliviate ›"), com cada trecho clicável;
- se o grupo está ali, ao lado ou longe;
- **Quem está aqui**: o grupo em destaque, quando é o local atual, e os
  personagens com `local` ali;
- **Aqui dentro**: os lugares e as lojas, com quantas pessoas há em cada um.

"Ir até lá" (lugar ao alcance) e "Falar com" (personagem ao alcance e vivo)
mandam ao mestre uma fala comum do jogador: "Vamos até Forja de Cliviate." ou
"Quero falar com Brom.". A fala aparece no chat como se o jogador a tivesse
digitado, e quem narra a ida e muda o local atual é o mestre. Com o mestre
ainda respondendo, a tela avisa e não manda nada. "Editar local" abre o editor
de sempre, que ganhou "Fica dentro de"; o de personagem ganhou "Onde está".

## O mestre vê o mesmo mapa

O bloco de cena (`get_scene_context`) ganhou "Mapa do local atual": onde o
local fica, o que há dentro e quem está ali. O "onde está" gravado também
passa a contar para escolher os personagens relevantes da cena. A instrução
ganhou a seção MAPA: `dentro_de` para lugar dentro de lugar, `local` e
`set_character_location` para personagens, e `update_world_state` ao narrar
um "Vamos até ..." para um lugar ao alcance.

## No editor da campanha (menu)

O personagem ganhou "Onde está" e o local ganhou "Fica dentro de", com as
mesmas sugestões que servem ao "Local Atual" do passo 1: os locais do passo
3 e as lojas da campanha.

O salvamento desse editor apagava o que ele não conhecia. O
`PUT /api/campaigns/<nome>` recebia personagens e locais remontados só com os
campos do editor, e salvar pelo menu apagava a atitude, a marca de XP por
derrota, o "onde está" e o "fica dentro de". Além disso, a chave do local ia
com sublinhado ("praça_de_cliviate"), e o mestre depois criava
"praça de cliviate" ao lado. Agora `locais.normalizar_campanha_editada`, no
servidor:

- grava a chave do local pelo nome em minúsculas, como `save_location`;
- preserva, no local e no personagem, todo campo que o editor não mandou;
- grava `dentro_de` e `local` com o nome do lugar salvo (loja inclusive), e
  vazio apaga;
- recusa ciclo com 400 e a mensagem aparece no editor.

A marca `party_member` antiga não sobrevive a um "membro do grupo" desmarcado:
quem manda é a lista `party` enviada. `test_editor_campanha_lugares.py` cobre
a normalização e a rota; `test_editor_campanha_lugares_navegador.py` abre o
editor, confere os campos e as sugestões, muda o paradeiro de um personagem e
o "fica dentro de" de um local, salva e confere o que chegou ao servidor
(inclusive a atitude preservada).

## No wizard de criação

Os mesmos dois campos, com sugestões dos locais digitados no próprio wizard
(também no "Local Atual"). O wizard gravava a chave do local com sublinhado,
como o editor; agora usa o nome em minúsculas.

A criação (`POST /api/campaigns`) e a importação de arquivo
(`POST /api/campaigns/import`) passam por `_payload_de_campanha`, que agora
aplica `normalizar_campanha_editada` antes de gravar: chave pelo nome, nomes
canônicos em `dentro_de` e `local`, e ciclo devolvido como 400.

"Gerar com IA" pede ao modelo `dentro_de` em cada local ("preencha com o nome
exato desse outro") e `local` em cada NPC ("o nome exato do local gerado onde
ele está"). A campanha gerada já nasce com o mapa, e o wizard mostra esses
valores para revisão.

### O que "Gerar com IA" preenche, conferido

Uma verificação do botão, com a resposta de IA no formato exato que o prompt
pede, encontrou:

- **Resposta com texto em volta falhava.** A rota só tirava as cercas de
  markdown do começo e do fim. Uma frase antes do JSON ("Aqui está o mundo da
  sua campanha:"), comum em modelo que conversa, virava erro 500.
  `_extrair_json_da_ia` tenta o texto inteiro, o bloco entre cercas e do
  primeiro "{" ao último "}".
- **Resposta cortada chegava crua ao jogador** ("Unterminated string starting
  at: line 1 column 111"). Agora a rota responde 502 com "A IA devolveu uma
  resposta incompleta (cortada antes do fim). Tente gerar de novo." (ou "não
  devolveu o mundo no formato esperado"), e o texto recebido fica no log de
  depuração.
- **O DeepSeek limitava a resposta a 1500 tokens.** Locais, eventos e até 4
  personagens passam disso, e no deepseek-reasoner o raciocínio conta no mesmo
  limite. Subiu para 8000.
- **"Personagens envolvidos" dos eventos era descartado.** A criação gravava
  o grupo inteiro em todos os eventos. O cartão de evento do wizard ganhou o
  campo, a IA o preenche, e vazio continua sendo o grupo.
- **As notas dos locais não apareciam.** A IA gera notas (segredos, história
  do lugar) e elas iam para a campanha sem ter onde revisar. O cartão de local
  ganhou o campo.
- "4 personagems" virou "4 personagens".

O resto já estava ligado: resumo, cena, local atual, os locais (com "fica
dentro de" e detalhes), os eventos (local e consequência) e os personagens
(função, grupo, descrição, traços, notas, "onde está", classe e raça). Com o
SRD no ar, os NPCs recebem a ficha do monstro (um `commoner` com CR 0 e 4 PV,
um `dire-wolf` com CR 1 e 37 PV).

### Um modelo melhor só para criar o mundo

No "Deixe o Oráculo Criar", a caixa **"Usar um modelo melhor para criar o
mundo"** (desmarcada) gera o mundo com o `gemini-4-hydrogen`. Criar o mundo é
uma chamada por campanha, e o que ela gera (locais, NPCs, facções, a verdade
das lendas) entra nas instruções do Mestre em todo turno: é o único ponto em
que a cota grátis do Hydrogen (uns 20 pedidos por dia) cabe. Num teste com a
mesma ideia, o Flash-Lite mandou o vilão sem nome e com uma raça fora da lista;
o Hydrogen amarrou lendas, facções e vilão num mistério com solução.

Só a sobrecarga (503) é repetida, depois de 5, 10 e 20 s, num prazo de 60 s (o
gunicorn derruba o pedido em 120). Cota esgotada, falta de acesso ou resposta
sem JSON aproveitável não se repetem. Em qualquer falha o mundo sai pelo modelo
escolhido, e a tela mostra a nota ("o modelo melhor estava sobrecarregado; o
mundo foi criado com o modelo de sempre"). A resposta diz qual modelo foi
usado (`modelo_usado`). Testes: `test_mundo_pelo_modelo_melhor.py` e
`test_gerar_lore_navegador.py`.

`test_gerar_lore.py` simula o cliente do Gemini e o DeepSeek (os testes não
têm chave de API): texto em volta, cortada, sem JSON, os campos pedidos no
prompt e o limite do DeepSeek. `test_gerar_lore_navegador.py` clica em
"Gerar com IA" no wizard com a rota interceptada, confere cada campo dos dois
passos e o que segue para a criação, e confere que um erro da IA aparece sem
apagar o que o jogador já tinha escrito.

`test_wizard_lugares.py` cobre a criação, o ciclo, a importação, o prompt e o
que o wizard monta; `test_wizard_lugares_navegador.py` preenche locais e um
personagem, confere as sugestões e intercepta o POST de criação para conferir
o que foi enviado.

O harness de captura (`_subir_servidor`) passou a registrar a rota
`/__estado` mesmo depois de um teste com `app.test_client()` ter feito o
Flask atender a primeira requisição. Sem isso, rodar os testes de rota antes
dos de navegador na mesma sessão quebrava a subida do servidor.

## A loja com hierarquia

- Dentro da própria loja (o grupo foi "até a Forja de Cliviate"), ela é a loja
  daqui; na cidade, as duas lojas são.
- `open_shop(..., location="Cliviate")` com o grupo dentro da forja não o
  tira da loja: estar dentro do local informado é estar lá.
- Voltar da forja para a rua da cidade não é visita nova: `shop_snapshot`
  manda `filhos_chaves`, e a tela troca a marca da visita para a cidade sem
  reabrir. Entrar de novo numa loja é chegada nova.

## Testes

`test_locais.py` cobre dados, ciclo, preservação no `save_character`, alcance
a partir da cidade e da forja, a ficha, o bloco do mestre, a loja com
hierarquia e a renomeação. `test_locais_navegador.py` abre a ficha pela
Enciclopédia, pela barra lateral e pelo cartão do personagem; "Ir até lá" e
"Falar com" mandam a fala; lugar longe não tem botão; mestre ocupado não
manda nada. Capturas: `local-cidade`, `local-onde-o-grupo-esta` e
`local-loja`.

A fixture `campanha` dos testes passou a zerar também `locations`,
`current_location` e `negocios`: um local salvo num teste aparecia como lugar
"dentro" de outro no teste seguinte.

## O passado do lugar

A ficha dizia quem está lá AGORA, o que fica dentro e o caminho até lá. Tudo
o que o lugar já viu — a emboscada na estrada, o acordo na taverna — estava
gravado nos eventos e não aparecia em tela nenhuma; e a missão que o ferreiro
daquela cidade encomendou só se via na ficha dele.

- **O que aconteceu aqui** (`locais.acontecimentos`): os eventos do lugar, do
  mais recente para trás, com o capítulo e a consequência que `save_event`
  grava. Conta também o que aconteceu nos lugares de dentro — a história da
  cidade inclui a briga na forja dela —, e cada linha diz onde foi quando não
  é o lugar da ficha. Cinco na tela, com o total ao lado.
- **Missões daqui** (`locais.missoes_daqui`): missão não guarda local, então a
  ligação é achada e a ficha diz por quê — *encomendada* por quem está no
  lugar, ou *citada*, quando o nome do lugar aparece no título, na descrição
  ou num objetivo. Melhor uma ligação explicada do que um campo novo que o
  mestre teria de lembrar de preencher em toda missão. As encerradas
  continuam na lista com o status: o que já foi feito ali é parte da história
  do lugar. O botão abre a tela de missões nela.

## Lugar que o mestre citou e não registrou

O mestre narra "a trilha da montanha", o grupo vai até lá e o `current_location`
passa a ser um nome que não existe em `locations`: a ficha abre dizendo que o
lugar não foi registrado, sem descrição, sem nada dentro e sem "Editar local"
— não há o que editar. O jogador ficava com o buraco na mão.

O rodapé ganhou **"Pedir ao mestre para registrar"**, que aparece só nesse
caso e manda a fala do jogador pedindo o registro com descrição e onde o lugar
fica. Como toda fala da tela, ela entra na crônica, fecha a ficha e respeita o
mestre ocupado.

`test_historia_do_local.py` (11) e seis casos novos em
`test_locais_navegador.py`. A fixture `campanha` passou a zerar `events`:
agora que duas fichas mostram o que aconteceu, um `save_event` de um teste
aparecia na ficha do teste seguinte.
