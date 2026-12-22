[Documentação](../README.md)

# Tela de loja ("O Balcão")

A segunda tela do jogo, e a primeira construída depois de perguntar **por que**
o combate ganhou uma. A resposta não foi "combate é importante": foi que
combate é um **laço** — dezenas de decisões pequenas por sessão, em sequência,
cada uma com consequência mecânica — e pagar uma ida-e-volta de LLM por ataque
era o custo real. A tela existe para tirar o modelo de dentro de um laço
apertado.

Comprar é o único outro laço do jogo: olhar preço → conferir bolsa → conferir
peso → comprar → repetir. É também o único lugar onde ouro, peso e estoque
precisam ser vistos ao mesmo tempo — e sem isso o peso de armadura, que o
motor passou a calcular direito, não vira escolha nenhuma. Missões, atitudes e
relógio **não** ganharam tela: são listas, e lista se resolve com um cartão no
chat, como `/ficha` e `/inventario` já fazem.

A tela abre **sozinha uma vez por visita** a um local que tem loja
(`open_shop(..., location=...)`). Loja é estado que persiste, e reabrir a tela
em toda cena por causa de uma ferraria visitada no capítulo 2 seria
intromissão. Recarregar a página parado na forja não reabre; sair da cidade e
voltar é uma visita nova e reabre. A memória da visita fica no `localStorage`,
por campanha: é conveniência de quem joga naquele navegador, não estado do
mundo. Antes ela vivia numa variável, e um F5 bastava para a loja pular na
cara de novo.

**Chegar a outra cidade e entrar na loja.** O grupo seguiu da Clareira das
Brumas Eternas para Cliviate e entrou na forja. O mestre salvou o local e
abriu a loja com `location="Cliviate"`, mas não chamou `update_world_state`.
O local atual do grupo continuou na Clareira; como a tela só mostra lojas do
local atual, ela não abriu e nem a pílula apareceu. A instrução do mestre já
dizia que `location` é **onde o grupo está**, e agora o motor honra isso: se
difere do local atual, `open_shop` passa a ser o local atual do grupo (com o
nome do local salvo, se houver) e avisa com `Nota:`. Para reabastecer uma
loja de outro lugar sem mover o grupo, omite-se `location`.
`test_loja_ao_chegar.py` cobre a chegada, o mesmo local escrito diferente e
o reabastecimento.

Junto veio o cartão de Cliviate na Enciclopédia, que mostrava "Salva ou
atualiza um local na memória da campanha.": o modelo copiou o texto de ajuda
da ferramenta para `description`. `save_location` agora reconhece a cópia
(`_copia_da_ajuda`). Se `details` for texto de verdade, ele vira a descrição;
senão, a resposta é `Erro:` pedindo a descrição do ambiente.

Com mais de uma loja no mesmo local, o cabeçalho ganha um seletor e a pílula
diz "2 lojas em Oakhaven". Antes a tela só conhecia a primeira loja do
local — o boticário ao lado da forja era inalcançável. Fechada, fica a pílula
no canto para voltar.

No mobile a pílula (e as de combate e nível, que dividem o canto) fica **acima
do bloco de entrada**, não na borda da tela. O `#input-area` tem
`padding-bottom` largo de propósito, para a barra do sistema — gestos, 3
botões, home indicator —, e a pílula caía por cima da dica "Digite / para ver
os comandos". A posição é medida por `posicionarPilulas()` em `game.js` e vai
para `--pilula-base`: um valor fixo no CSS não serviria, porque o bloco cresce
para cima quando a bandeja de dados abre, e o menu de comandos flutua acima
dele sem entrar na sua altura. A barra de baixo do celular entra na mesma
conta: ela nasce vazia e ganha altura quando a barra lateral desenha os botões,
e some quando o teclado abre, e das duas vezes o bloco de entrada muda de lugar
sem mudar de tamanho. Um `ResizeObserver` nos três reposiciona. No
desktop a variável não é definida e vale o padrão de 20px da borda. "Encerrar as compras" manda
`[COMPRAS RESOLVIDAS NA TELA]` para a IA narrar a saída — o mesmo desenho do
recap de combate: a tela resolve os números, a narração continua sendo dela.

**O resumo diz o que foi negociado.** O texto ao encerrar era sempre "O grupo
terminou de negociar em X. Narre a saída da loja". O grupo saiu do boticário
sem comprar nada, e o mestre narrou "guardam os novos suprimentos em suas
mochilas". Agora `buy_item` e `sell_item` (da tela ou do mestre) registram
cada negócio com um número de sequência (`campaign["negocios"]`, os últimos
50). A tela guarda o número de quando a visita começou (`negocios_seq` do
snapshot, no `localStorage`, então vale também depois de fechar no ✕,
reabrir pela pílula ou recarregar a página). Ao encerrar, pede o texto a
`GET /api/shop/recap?desde=N` (`shop_recap_payload`), que lista "Alden
comprou 2x Poção de Cura; Lyra vendeu 1x Adaga" e avisa que os itens já
estão nas fichas. Sem negócio, diz que o grupo saiu SEM comprar nem vender
nada. Compra recusada não conta.

## Um cliente novo do motor, sem regra nova

`shop_action` é **só despacho**: ela chama `buy_item`/`sell_item`, as mesmas
funções que o mestre usa. O combate precisou de um dispatcher próprio
(`combat_action`) porque a economia de turno não tem equivalente nas
ferramentas do agente; comprar não tem nada disso.

Isso é deliberado, e a razão está no histórico deste motor: todo caminho
paralelo até uma regra é uma chance de os dois discordarem, e já aconteceu
duas vezes — o braço da IA de NPC cobrava a recarga do chefe e o do mestre
não; a loja marcava item inventado e o verificador não enxergava.
`test_a_tela_passa_pela_MESMA_funcao_do_mestre` existe para ficar vermelho no
dia em que alguém reimplementar a compra "para a tela ficar mais rápida".

## O primeiro teste de navegador do projeto

As capturas provam que a tela **desenha**; `test_tela_de_loja.py` prova que o
motor por trás dela funciona. Nenhum dos dois prova que **clicar** funciona —
e a tela existe inteira por causa do clique. Um `onclick` com nome errado
passaria pelos dois: o print sairia idêntico e a suíte continuaria verde.

`test_tela_de_loja_navegador.py` abre o Chromium, clica nos botões reais e
confere bolsa e carga. Verificado por injeção de regressão: trocar
`_comprar` por `_comprarr` derruba 3 testes que só ele pega. Depende do
Playwright, que não está em `requirements-dev.txt` — sem ele o teste é pulado
em vez de quebrar a suíte de quem instalou só o básico.

Um detalhe que só o navegador pega: `opacity: 0.55` no item caro é
**cosmética**. O que impede a compra é o atributo `disabled`, e o teste força
um clique no botão apagado para confirmar que a bolsa não se mexe.
