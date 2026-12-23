[Documentação](../README.md)

# Estrutura de arquivos

A raiz guarda só o ponto de entrada e a configuração. O código da aplicação
vive no pacote `rpg/`, os testes em `tests/`, os utilitários em `scripts/`.

O pacote se chama `rpg` e não `app` de propósito: `server.py` precisa expor
uma variável chamada `app` (a instância do Flask que o Render sobe com
`gunicorn server:app`), e ter as duas coisas com o mesmo nome no mesmo
arquivo é armadilha de leitura garantida.

**Nada no Render precisa mudar.** `server.py` continua na raiz, então
`gunicorn server:app` e `pip install -r requirements.txt` seguem idênticos —
`server:app` aponta para a variável Flask dentro de `server.py`, nunca para
o nome do pacote. Também não há variável de ambiente nova.

```
.
├── server.py              Flask + SSE + endpoints + segurança (~2500 linhas)
│                          Entrypoint do Render: `gunicorn server:app`
├── pytest.ini             Configuração do pytest (testpaths, pythonpath)
├── requirements.txt       Dependências fixadas (é o que o Render instala)
├── requirements-dev.txt   Dependências de teste (pytest)
├── render.yaml            Deploy no Render (gunicorn + envs Supabase)
│
├── rpg/                   Código da aplicação
│   ├── __init__.py        Vazio de imports de propósito + registrar_duble()
│   ├── agent.py           Instruções de estilo + create_agent
│   ├── tools.py           Tools narrativas + ALL_TOOLS
│   ├── locais.py          Hierarquia de locais, paradeiro e ficha do local
│   ├── personagens.py     Ficha do personagem: relação, o que o grupo sabe, ligações
│   ├── saque.py           Tela de saque: offer_loot, divisão e carga prevista
│   ├── elenco.py          Quem a IA cria com a campanha: quantos são do grupo, com que classe
│   ├── fichas.py          Quem tem ficha, qual, e a leitura de listas de nomes
│   ├── dado.py            De quem é o d20: o pedido, a conta e a ferramenta
│   ├── modelos.py         Quais modelos do Google narram, cota e aposentados
│   ├── rapida.py          Missão rápida: pedidos à IA, etapas, fim, recomeço
│   ├── rapida_generos.py  O molde de cada gênero: medida, fins, grupo, marcas
│   ├── rapida_kits.py     Os heróis prontos da missão rápida: magias e caminho
│   ├── missoes.py         Tela de missões: snapshot, marcar, abandonar, aviso ao mestre
│   ├── mapa.py            Mapa do mundo: árvore de lugares, alcance e paradeiro
│   ├── grupo.py           Visão geral do grupo: descanso, carga e nível lado a lado
│   ├── diario.py          O diário como livro: capítulos com eventos, personagens e missões
│   ├── tools_dnd.py       Motor D&D 5e + combate (~7900 linhas, 38 tools)
│   ├── resolucao.py       Como cada magia e habilidade se resolve: efeito, alcance, modo, recusa
│   ├── sugestoes.py       Ideias do que fazer na cena, só com o que o jogador sabe
│   ├── subclasses.py      Ações de arquétipo e metamagia
│   ├── passivas.py        O que vale sozinho: resistências, dano a mais, começo do turno
│   ├── escolhidas.py      O que o jogador marca no nível: totem, técnica, especialização, invocações
│   ├── reacoes.py         Reações que o motor usa sozinho
│   ├── sustentadas.py     Magias que voltam a agir sem mana, e áreas que ficam no chão
│   ├── campo.py           O campo de batalha: caminhos, tipos de lugar e campos prontos
│   ├── figuras.py         Com que desenho cada combatente entra nas cenas, e quem é o chefe
│   ├── itens_em_uso.py    O que cada item faz ao ser usado, ao golpear e ao ser vestido
│   ├── criaturas.py       Formas de fera, polimorfia e invocações
│   ├── tracos.py          Em que tipo de criatura a magia pega
│   ├── memory.py          Estado por sessão, proxy, persistência
│   ├── database.py        Camada Supabase
│   ├── auth.py            Supabase Auth + @require_auth
│   ├── session.py         Runner ADK
│   ├── validator.py       Validador narrativo pós-resposta
│   ├── decisao.py         Gemini Decision: juiz de condições, mortos, missões, lugar, itens, presença e repetição
│   ├── open5e.py          Acesso ao SRD: sessão, retry, cache, offline
│   ├── toolsets.py        Conjunto de ferramentas resolvido por turno
│   └── erros_de_ferramenta.py  Falha de ferramenta vira "Erro:" em vez de derrubar o turno
│
├── docs/                  Esta documentação, por assunto (índice em docs/README.md)
│
├── tests/                 Suíte pytest
│   ├── conftest.py        Isolamento + fábrica criar_ficha + ponte legada
│   ├── test_docs.py       Links da documentação e tamanho do README
│   ├── test_docs_das_habilidades.py  Toda magia, habilidade e condição tem linha no documento
│   ├── test_revisao_do_combate.py    A revisão regra por regra: ataque, magia, condição, alcance
│   ├── test_itens_um_a_um.py         Todo poder de todo item, na luta e fora, e a regra de cada um
│   ├── test_sustentadas.py           Magias sustentadas e áreas
│   ├── test_consequencias_das_magias.py  O que a magia deixa depois
│   ├── test_escolhas_de_classe.py    Totem, técnica do caçador, especialização
│   ├── test_legacy_dnd.py     Portão: um caso por check do tests.py
│   ├── test_fuzz_invariants.py  Portão: roda o fuzzer na suíte
│   ├── test_monster_attacks.py  Dado de dano de monstro + Multiattack
│   ├── test_open5e_cache.py     Comportamento do cache do SRD
│   ├── test_damage_types.py     Tipos de dano, resistências, PV temporários
│   ├── test_concentration.py    Concentração em magias
│   ├── test_reactions.py        Reação e ataque de oportunidade
│   ├── test_toolsets.py         Filtro de ferramentas por modo e por estilo
│   ├── test_varredura_de_ferramentas.py  Nenhuma ferramenta levanta exceção
│   ├── test_kit_inicial.py      Ficha criada pelo mestre vem com o kit da classe
│   ├── test_combate_repetido.py A mesma emboscada não reinicia a luta
│   ├── test_atributo_da_arma.py Acuidade e distância em português e em inglês
│   ├── test_decisao.py          Decision nas condições: pedido, falha, quem ficou com ela
│   ├── test_morto_agindo.py     Morto agindo como vivo, com e sem o Decision
│   ├── test_aviso_de_morto.py   O aviso de morto da barra com o julgamento do turno
│   ├── test_nome_de_chamar.py   Quem a narração cita: título não é nome
│   ├── test_bastidores_do_turno.py  Ferramentas e cobranças gravadas com a fala do Mestre
│   ├── test_missao_cobrada.py   Missão nova, objetivo cumprido e missão terminada sem registro
│   ├── test_teste_pelo_decision.py  Teste de habilidade decidido sem dado
│   ├── test_lugar_pelo_decision.py  Troca de lugar que a campanha não registrou
│   ├── test_o_que_a_cena_deixa.py   Item que mudou de mão, lugar errado, quem está na cena, evento repetido
│   ├── test_itens_proprios.py   Arma e consumível inventados, lidos da descrição
│   ├── test_magia_bonus.py      Uma magia por turno, com exceção do truque
│   ├── test_registro_sem_repeticao.py  Turno corrigido, lugar com parêntese e nome conhecido entram uma vez só
│   ├── test_erros_de_ferramenta.py       Turno segue após ferramenta inventada ou quebrada
│   └── legacy/            Suítes em formato de script (não coletadas)
│       ├── tests.py             Suíte funcional (13 blocos, 70 checks)
│       └── tests_combat_fuzz.py Fuzzer de invariantes de combate
│
├── scripts/               Utilitários fora do runtime
│   ├── capturar_telas.py  Captura screenshots de todas as telas
│   ├── listar_modelos.py  Modelos da sua chave do Google ao lado da cota do jogo
│   └── temp.json          Campanha de exemplo usada nas capturas
│
└── static/
    ├── login.html
    ├── menu.html
    ├── game.html
    ├── offline.html       Tela "Acordando o servidor…" (PWA cold start)
    ├── manifest.webmanifest  Manifesto do PWA
    ├── sw.js              Service worker (servido em /sw.js)
    ├── icons/             Ícones do PWA (192/512/maskable/apple-touch)
    ├── css/style.css      A base: estrutura das telas, formulários e combate
    ├── css/tabuleiro*.css  O visual de mesa de tabuleiro, por cima da base
    ├── css/temas.css      Os outros temas (gerado); animacoes.css, as animações
    ├── css/cenas.css      As cenas de palco da luta
    └── js/
        ├── utils.js       authFetch, toast, dialog, temas, fontes, guia/PWA
        ├── auth.js        Login / cadastro / confirmação
        ├── menu.js        Wizard, edição, importação, modelos
        ├── game.js        Chat, comandos, sidebar, dice tray
        ├── reescrever.js  Outro texto para a última fala do Mestre
        ├── sugestoes.js   "O que posso fazer?", em cima do campo de escrever
        ├── campo.js       Desenho do campo de batalha (window.Campo)
        ├── cenas.js       As cenas de palco da luta (window.Cenas)
        └── combat.js      Tela tática "Pergaminho Épico"
```
