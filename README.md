# RPG Agent

> Um RPG narrado por uma IA que age como Mestre, com memória persistente, regras
> de D&D 5e mecanicamente fiéis e uma tela de combate tática.

**Jogue agora: [rpg-agent.onrender.com](https://rpg-agent.onrender.com)**

> A aplicação está hospedada no plano gratuito do Render; a primeira
> requisição após um período ocioso pode levar alguns segundos enquanto o
> serviço acorda. O app é um **PWA instalável** (Android/iOS) e exibe uma
> tela "Acordando o servidor…" com retry automático durante esse cold start,
> em vez de travar. Veja [PWA e instalação](docs/projeto/pwa.md).

A IA não é só um chatbot que escreve narrativa: ela é um **agente** com
ferramentas (function calling) que **lê e altera o estado do mundo**:
personagens, locais, fichas D&D, inventário, condições, combate. Um verificador
**confere cada resposta** e pede a correção quando a IA narra uma mecânica sem
chamar a ferramenta correspondente.

O resultado é um RPG onde:
- a narrativa é livre e criativa (a IA conduz),
- mas os números são **decididos por dados**, não pela vontade do modelo,
- e o estado do mundo **persiste corretamente** entre sessões.

## Motivação, o "esquecimento" das LLMs

Quando alguém usa uma LLM crua (ChatGPT, Gemini, etc.) para jogar RPG, surge
sempre o mesmo problema: **a IA esquece**. Conforme a aventura cresce, ela
troca nomes de NPCs, esquece locais já visitados, ignora itens do inventário e
"reinventa" a ficha do personagem. Tudo o que importa numa campanha vive apenas
na **janela de contexto** do modelo, e some quando ela enche ou quando a sessão
recomeça do zero.

A ideia central deste projeto é **tirar o estado do jogo de dentro do texto da
conversa** e tratá-lo como **dados estruturados e persistentes**, gravados em
banco e **reinjetados** a cada sessão. A IA não precisa "lembrar" de nada: ela
**consulta e atualiza** esse estado por ferramentas. O contexto da conversa pode
encher e ser resumido; a memória da campanha **não se perde**.

## O que tem no jogo

- **Dois jeitos de jogar:** a campanha, que segue até você querer parar, e a
  [missão rápida](docs/regras/missao-rapida.md), com começo, meio e fim.
- **Sete gêneros**, de fantasia a romance, com as
  [regras de D&D ligadas ou não](docs/regras/generos.md).
- **[Combate tático](docs/telas/combate.md)** em zonas, com magias, reações,
  condições e chefes, resolvido pelo motor e não pelo texto da IA.
- **Telas próprias** para ficha, grupo, mapa, diário, missões, loja, saque,
  descanso, magias e nível.
- **Narrado pelo Gemini,** com a chave de cada jogador e o modelo que ele
  escolher ([quais e por quê](docs/agente/como-funciona.md#modelos-suportados)).

## Como funciona

O sistema é uma aplicação web Flask (`server.py`) que orquestra um agente LLM
para conduzir sessões de RPG. Tudo o que importa do mundo vive num estado
central que tanto a IA quanto a interface enxergam.

- **Agente com ferramentas**, não chatbot. A IA chama funções Python para
  ler e escrever o mundo. A narrativa vem **depois** dos números.
- **Determinismo onde importa**. Dados, HP e ordem de turno são decididos por
  código fuzzado, nunca pelo texto do modelo.
- **Verificação pós-resposta**. Se a IA narra "Goblin morreu" sem chamar
  `attack_roll`, o sistema **detecta e força uma correção**.
- **Memória persistente**. Cada campanha é um estado JSON gravado em Supabase,
  reinjetado quando você volta à sessão.
- **Isolamento multiusuário**. Cada usuário tem seu próprio estado por sessão;
  nada vaza entre contas.

O detalhe está em [Como a IA conduz a partida](docs/agente/como-funciona.md).

## Rodar local

Precisa de Python 3.10+ e de um projeto Supabase
([tabelas, variáveis e deploy](docs/projeto/instalacao.md)).

```bash
pip install -r requirements.txt
export SUPABASE_URL="https://xxxx.supabase.co"
export SUPABASE_ANON_KEY="..."
export SUPABASE_SERVICE_KEY="..."
python server.py          # http://localhost:7777
```

Para os testes ([como eles funcionam](docs/projeto/testes.md)):

```bash
pip install -r requirements-dev.txt
pytest
```

## Documentação

O índice completo está em **[docs/](docs/README.md)**. Por onde começar:

| Quero entender | Leia |
|---|---|
| como a IA joga e quem a confere | [Como funciona](docs/agente/como-funciona.md), [Verificador](docs/agente/verificador.md) |
| as regras do jogo | [Combate](docs/regras/combate.md), [Personagem](docs/regras/personagem.md), [Itens](docs/regras/itens.md) |
| as telas | [Visual](docs/telas/visual.md), [Tela de combate](docs/telas/combate.md) |
| o código | [Estrutura de arquivos](docs/projeto/estrutura.md), [Endpoints](docs/projeto/api.md), [Testes](docs/projeto/testes.md) |
| o que ainda falta | [Limitações conhecidas](docs/projeto/limitacoes.md) |

## Sobre o projeto

Construído com Python (Flask + Google ADK), Supabase (Auth + Postgres),
e o SRD da Open5e como fonte de verdade para raças/classes/itens/magias/
monstros. O foco é **mecânica fiel + narrativa imersiva**, com a IA tratada
como **agente que age sobre o estado**, não como gerador de texto solto.

A confiança nas garantias de combate vem de **fuzzing real**: o motor
foi exercitado com centenas de milhares de combates aleatórios e
invariantes verificados a cada passo. O resto se apoia em testes
funcionais, validadores determinísticos e o princípio de que **a IA pode
narrar livremente, mas não decide números**.
