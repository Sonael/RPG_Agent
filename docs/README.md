# Documentação do RPG Agent

O [README](../README.md) apresenta o projeto. Aqui está o detalhe: o que cada
parte faz e por que ficou assim. Texto novo entra no arquivo do assunto, e
arquivo novo entra neste índice.

## Agente

Como a IA conduz a partida e como o jogo a mantém honesta.

- [Como a IA conduz a partida](agente/como-funciona.md): a pilha, o loop de uma mensagem, a instrução e os modelos
- [Verificador pós-resposta](agente/verificador.md): o que é conferido em cada resposta
- [Gemini Decision](agente/decision.md): o juiz de sim ou não por trás do verificador
- [Ferramentas](agente/ferramentas.md): o catálogo, o conjunto de cada turno e as falhas
- [Memória da campanha](agente/memoria.md): o estado, o esquema e a API

## Regras

O que o motor decide.

- [Gênero e regras](regras/generos.md): os gêneros, o D&D ligado ou não e o mundo da fantasia
- [Romance](regras/romance.md): relações, segredos, encontros e ciúme
- [Missão rápida](regras/missao-rapida.md): da escolha ao resultado
- [Personagem em D&D](regras/personagem.md): criação, classes, nível, quem tem ficha e NPCs
- [Itens e equipamento](regras/itens.md): armas, compêndio, itens mágicos, consumíveis e moedas
- [Itens, um a um](regras/itens-um-a-um.md): os 486 itens do SRD, na luta e fora dela
- [Carga e loja](regras/carga-e-loja.md): peso, preço e compra
- [Dados e testes](regras/dados-e-testes.md): quem rola o quê
- [Combate](regras/combate.md): ações, dano, condições, reações, zonas e chefes
- [Magias, uma a uma](regras/magias.md): as 319 magias, na luta e fora dela
- [Habilidades de classe, uma a uma](regras/habilidades.md): classes, subclasses, escolhas e o que muda na tela
- [Condições](regras/condicoes.md): o que cada uma faz, quanto dura e como sai
- [Descanso, relógio e exaustão](regras/descanso.md)

## Telas

O que o jogador vê, com o motor por trás de cada uma.

- [Frontend](telas/visual.md): páginas, scripts, temas, animações e espaçamento
- [Barra lateral](telas/barra-lateral.md)
- [A conversa](telas/conversa.md): reescrever o texto, ideias do que fazer e recarregar a página
- [Combate](telas/combate.md)
- [Nível ("A Ascensão")](telas/nivel.md)
- [Magias ("O Grimório")](telas/grimorio.md)
- [Equipamento ("A Mochila")](telas/mochila.md)
- [Loja ("O Balcão")](telas/loja.md)
- [Saque ("O Espólio")](telas/saque.md)
- [Descanso ("A Fogueira")](telas/descanso.md)
- [Missões](telas/missoes.md)
- [Ficha do herói](telas/heroi.md)
- [Grupo](telas/grupo.md)
- [Personagens](telas/personagens.md)
- [Lugares](telas/lugares.md)
- [Mapa do mundo](telas/mapa.md)
- [Diário](telas/diario.md)
- [Wizard e editores](telas/editores.md)

## Projeto

- [Configuração e execução](projeto/instalacao.md): requisitos, variáveis e deploy
- [Estrutura de arquivos](projeto/estrutura.md)
- [Testes](projeto/testes.md)
- [Endpoints HTTP](projeto/api.md)
- [Persistência e autenticação](projeto/persistencia.md)
- [PWA e instalação](projeto/pwa.md)
- [Limitações conhecidas](projeto/limitacoes.md)
