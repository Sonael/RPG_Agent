[Documentação](../README.md)

# Mapa do mundo

A hierarquia de locais ("dentro de") e o paradeiro de cada personagem já
existiam, mas só se viam um lugar por vez, na ficha do local. O mapa mostra o
mundo inteiro de uma vez: onde o grupo está, o que está a um passo e quem está
em cada lugar.

Não é um mapa desenhado. O motor não tem distância nem direção, e pôr os
lugares num plano inventaria uma geografia que a campanha não tem. É uma
árvore.

## Motor (`rpg/mapa.py`)

`mapa_snapshot()` devolve:

- `local_atual`, `caminho_atual` (da raiz até onde o grupo está) e `grupo`.
- `arvore`: cada nó com `nome`, `tipo` (`local`, `loja` ou `sem_registro`),
  `descricao`, `alcance` (o mesmo de `rpg/locais.py`: aqui, dentro, vizinho,
  acima), `grupo_aqui`, `no_caminho_do_grupo`, `pessoas` (com `fora` para
  mortos e desaparecidos), `pessoas_total` (o ramo inteiro), `filhos` e
  `profundidade`. As lojas entram dentro do local delas.
- Lugar **citado mas nunca registrado** (o local atual ou o `local` de um
  personagem) entra como `sem_registro`, em vez de sumir com quem está lá.
- A raiz de onde o grupo está vem primeiro. Um "dentro de" circular não trava
  a árvore: o que sobra vira raiz.
- `ao_alcance`: os lugares a um passo, na ordem dentro, ao lado e saída.
- `sem_paradeiro`: personagens sem local.

## A tela (`static/js/mapa.js`, `GET /api/map/state`)

- Abre pelo atalho **Mapa** da barra lateral e pelo **Ver
  no mapa** da ficha do local, que abre a árvore até aquele lugar e o destaca.
- Mesma moldura das fichas. À esquerda, a árvore: o caminho até o grupo
  começa aberto, o resto abre e fecha pela seta; cada lugar mostra as marcas
  (grupo aqui, aqui dentro, ao lado, saída, loja, sem registro), quantas
  pessoas há no ramo e **Ir até lá** quando está a um passo. À direita, **A um
  passo** e **Paradeiro desconhecido**.
- **Busca** por lugar ou pessoa, sem caixa nem acento: fica só o que casa (e
  os ramos até lá), aberto e destacado.
- O nome do lugar abre a ficha do local; o nome da pessoa, a ficha do
  personagem. **Ir até lá** manda ao mestre a fala do jogador "Vamos até X.",
  como na ficha do local; com o mestre respondendo, avisa e não manda.
- As telas que abrem sozinhas (nível, grimório, saque, descanso, loja) esperam
  o mapa fechar.

## Testes

`test_mapa.py` (9) cobre a árvore com as lojas dentro da cidade, o caminho do
grupo, a ordem do que está a um passo, pessoas e o total do ramo, sem paradeiro
e sem registro, local atual não registrado, ciclo, campanha vazia e a rota.
`test_mapa_navegador.py` (8) confere o Ver o mapa com o caminho aberto, abrir e
fechar um ramo, a busca por pessoa e por lugar sem acento, Ir até lá, o mestre
ocupado, lugar e pessoa levando às fichas (e o Ver no mapa voltando com foco),
o foco num lugar fora do caminho e o saque esperando o mapa fechar. Regressões
injetadas (caminho fechado, saque por cima, mestre ocupado ignorado, busca com
acento, foco sem abrir os ancestrais, Ver no mapa sem foco, fala errada, tudo
aberto) foram todas pegas. Capturas novas (`scripts/capturar_telas.py`): `mapa-mundo` e
`mapa-busca`.
