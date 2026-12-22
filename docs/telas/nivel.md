[Documentação](../README.md)

# Tela de nível ("A Ascensão")

A terceira tela, e a primeira construída por um motivo que **não** é o das
outras duas. Combate e loja são laços: muitas decisões pequenas em sequência,
e a tela tira a LLM de dentro do laço. Subir de nível acontece umas dez vezes
numa campanha inteira — não há laço nenhum, e não há round-trip a economizar.

O que há é um punhado de escolhas que valem o resto da campanha e que o modelo
inventaria de bom grado: estilo de combate, arquétipo, para onde vão os pontos
de atributo. **Aqui a tela não economiza tempo, ela impede invenção.**

## O custo estava no motor, não no front

O motor sempre soube **subir** de nível (`grant_xp` dá PV, proficiência, mana e
as features automáticas) e sempre soube **aplicar** uma escolha
(`set_feature_choice`, `choose_feat`, `set_stat`). Faltava o meio: saber que o
personagem **deve** uma escolha.

Sem isso, "escolha um Estilo de Combate" era uma frase no fim do texto de
level-up. Se ninguém escolhesse, nada acontecia e nada cobrava — e um
guerreiro atravessava a campanha inteira sem o estilo a que tinha direito
desde o nível 1.

`_escolhas_pendentes(char)` é **calculada, não gravada**, a mesma disciplina do
teto de PV da exaustão: o personagem tem a habilidade na ficha e não tem
entrada em `feature_choices`, logo deve a escolha. Vale para fichas salvas
antes desta mudança, sem migração nenhuma, e é a mesma pergunta que
`set_feature_choice` já respondia para validar — só que feita de fora.

## O Incremento de Atributo precisou de contador

É a exceção, porque não deixa rastro: um +2 em Força é indistinguível de uma
força alta na criação. `asi_pontos_gastos` conta os pontos, e a chave AUSENTE
significa ficha anterior ao contador — nesse caso a resposta é **zero
pendente**. Cobrar retroativamente os cinco incrementos de um personagem de
nível 19 daria +10 de atributo de presente, e não há como saber se o mestre já
os aplicou à mão.

`grant_xp` carimba o contador no próximo level-up, ancorando-o no presente:
o passado não é cobrado, o futuro é. `test_o_proximo_nivel_passa_a_ser_cobrado`
é o que garante que a âncora não virou "desligar a conta para sempre".

`apply_asi` é função nova em vez de reuso do `set_stat` porque ASI tem regra:
sai de um pool que o nível concede e para no 20. `set_stat` é ajuste livre do
mestre, sem teto e sem pool — usá-lo para ASI deixava o atributo subir sem
limite e sem gastar nada. Guerreiro ganha incrementos extras no 6 e no 14,
Ladino no 10; está em `_NIVEIS_ASI_EXTRA`.

**Talento sai do mesmo pool.** Um talento é trocado por um incremento inteiro,
então `choose_feat` desconta os 2 pontos. A primeira versão desta tela não
descontava: quem escolhia talento ficava com o talento **e** com os 2 pontos
pendentes. A checagem antiga, por nível exato (4, 8, 12, 16, 19), também
barrava quem subiu ao 5 ainda devendo o incremento do 4; em ficha com contador
agora vale o pool, e em ficha sem contador continua valendo o nível — com os
extras do Guerreiro e do Ladino. O bônus de atributo que alguns talentos dão
parava em 30; agora para no mesmo teto de 20 do `apply_asi`.

## A tela

Abre sozinha quando a **assinatura** das pendências muda — ou seja, quando um
nível novo criou escolha. Abrir sempre que houvesse pendência prenderia numa
tela que reabre a cada turno quem decidiu deixar para depois.

A assinatura é calculada **no servidor, sobre o grupo inteiro**
(`_assinatura_pendencias`), e lembrada no `localStorage` por campanha — fechar
no ✕ e dar F5 não reabre. Quando ninguém deve nada, a memória é apagada: sem
isso uma pendência que voltasse igual à anterior (o incremento de 2 pontos do
nível 8, com a mesma assinatura do nível 4) nunca mais abria a tela.

## A fila das telas

Combate, nível e loja decidem sozinhos se aparecem, e antes não sabiam uns dos
outros: os três `sync()` rodavam em paralelo, e quem carregava a página parado
numa forja com escolha de nível pendente via as duas telas abrirem juntas, uma
empilhada na outra.

`sincronizarTelas()` em `game.js` roda os três **em série e nesta ordem**:
combate, nível, loja. Nível vem antes da loja porque a escolha muda a compra —
um ponto em Força muda a carga que cabe na mochila. Cada tela também se recusa
a abrir sozinha por cima de outra já aberta e, nesse caso, **não** marca que
abriu; quando uma tela fecha, ela dispara `rpg:tela-fechou` e a fila roda de
novo, dando a vez para quem esperava. A série também resolve outra corrida:
`refreshMemory()` costuma ser chamado duas vezes seguidas (resultado de
ferramenta e fim do turno).

## O selo "Subir de nível"

O selo na linha do herói, no relance da barra lateral, aparece quando o XP já passa
do limite e o nível não subiu — XP ajustado à mão, por exemplo. Ele gravava o
nível direto pela rota de edição, com PV calculados no navegador pela média do
dado, e pulava tudo o que o `grant_xp` faz: habilidades da classe, mana,
contador de incremento. Depois abria o modal de edição.

Agora o popup só confirma, e não promete número que não controla ("1d10 + CON,
rolado na confirmação"). A confirmação chama `levelup_action('subir')`, que é
`grant_xp` com 0 de XP — o laço de subida roda com o XP que a ficha já tem — e
a tela de nível abre no personagem. Magia nova continua em "Editar Ficha
Completa": a tela de nível não trata escolha de magias.

O popup usava `background: var(--page-bg)`, variável que não existe no CSS: o
cartão sempre saiu transparente, com o texto da página atravessando o conteúdo.
Agora usa `--page-right`, como os outros diálogos, e há teste medindo a cor.

O botão do rodapé muda de **função**, não só de rótulo: desabilitado enquanto
este personagem deve algo (sair devendo é o que a tela existe para impedir; o
✕ continua fechando), atalho para o próximo do grupo quando outro deve, e
"Concluir" só quando ninguém deve. Um botão escrito "Agora Helena →" que
concluísse a cena seria mentira.

O incremento de atributo usa o **mesmo stepper `− valor +` do wizard de
criação**, e pelo mesmo modelo: um rascunho local. `+` e `−` não vão ao
servidor; só "Confirmar incremento" grava. A diferença para o wizard é o piso:
lá o `−` desce até o mínimo da criação, aqui ele só retira os pontos postos
**agora** — o valor que a ficha já tinha não é negociável, incremento não é
redistribuição. O `+` trava quando o pool acaba ou o atributo chega a 20.
Confirmar exige todos os pontos distribuídos, porque um ponto esquecido
viraria pendência que o jogador não entenderia; a exceção é não haver mais
onde pôr. Talento fica bloqueado enquanto há ponto no rascunho.

Rascunho local foi a escolha em vez de "gravar a cada clique e desfazer no
`−`" porque desfazer um ponto de CON exigiria desfazer os PV que ele deu, um
de DES a CA, e o atributo de conjuração a mana. Com o rascunho, o servidor
nunca precisa desfazer nada.

A confirmação chama `apply_asi_distribution`, que é **atômica**: valida o lote
inteiro antes de aplicar o primeiro ponto. Aplicar ponto a ponto e parar no
erro deixaria meio incremento gravado — +1 em Força aceito, +1 em Carisma
recusado — e uma ficha que não é nem a de antes nem a escolhida. Depois de
validar, cada ponto passa por `apply_asi`, então pool, teto e derivados
continuam num lugar só.

O rascunho é descartado sempre que não há incremento pendente. Sem isso,
depois de confirmar o bloco sumia com o rascunho ainda guardado, e no PRÓXIMO
incremento do mesmo personagem — também de 2 pontos — os pontos antigos
voltavam já postos. `test_o_rascunho_nao_reaparece_no_proximo_incremento`
guarda esse caso.

No mobile a régua de atributos usa a sigla de três letras da mesa (FOR, DES,
CON…). Com o nome inteiro ela quebrava em 4+2 e comia 280px dos 812 da tela —
um terço do espaço, justamente na tela em que o conteúdo que importa são as
escolhas.

`levelup_action` é só despacho, igual à loja: chama `set_feature_choice`,
`apply_asi` e `choose_feat`, as mesmas do mestre.
`test_a_tela_passa_pelas_MESMAS_funcoes_do_mestre` guarda isso.

## Um efeito colateral nos testes de navegador

Com o segundo arquivo de teste de navegador, os dois passavam sozinhos e
**erravam juntos**: `_subir_servidor` registrava `/__estado` via
`@app.route`, e o Flask recusa registrar rota depois que o app atendeu a
primeira requisição.

A primeira tentativa de conserto foi contar referências do servidor — e não
resolveu, porque o primeiro módulo solta o servidor antes de o segundo pedir.
O que precisava de guarda era **a rota**, não o servidor: são coisas
separadas, e reusar o servidor ficou como otimização.
