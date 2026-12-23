// ═══════════════════════════════════════
//  rapida.js: a missão rápida
// ═══════════════════════════════════════
//
// Uma missão com começo, meio e fim. No menu: três missões na mesa, sortear de
// novo até agradar, conferir o grupo e jogar (#rapida-overlay). No jogo: o fim
// da missão e o que fazer depois dele (#rapida-fim-overlay).
//
// O roteiro fica no servidor (rpg/rapida.py). Daqui só se vê o que o jogador
// pode ver, então não há o que esconder nesta página.
//
// O estilo é o rapida.css, com o prefixo mr-.
window.Rapida = (() => {
  const esc = (s) => escapeHtml(s == null ? '' : String(s));
  const ic = (id, tam = 18) => window.Mesa.icone(id, tam);
  const el = (id) => document.getElementById(id);
  const traco = (d, t = 20, w = 1.8) => `<svg class="ms-icone" width="${t}" height="${t}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
  const DADO = traco('<path d="M12 2.5l8 4.700v9.600l-8 4.700-8-4.700V7.200zM12 8l5 8H7zM12 2.500V8M4 7.200L7 16M20 7.200L17 16M7 16l5 5.500L17 16"/>');
  const GIRO = traco('<path d="M19 8a8 8 0 1 0 1 6M20 3v5.500h-5.500"/>', 20, 2);
  const PINO = traco('<path d="M9 3h6M10 3v6l-4 4v2h12v-2l-4-4V3M12 15v6"/>', 16, 2);
  const ESTRELA = traco('<path d="M12 3l2.700 5.700 6.300.800-4.600 4.300 1.200 6.200L12 17l-5.600 3 1.200-6.200L3 9.500l6.300-.8z"/>', 15);
  const rolando = (texto) => `<span class="dado-gerando">${window.Pecas.d20()}<span>${texto}</span></span>`;

  async function pedir(rota, corpo = {}) {
    let res, dados;
    try {
      res = await authFetch(`${API}/api/rapida/${rota}`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo),
      });
      dados = await res.json();
    } catch (_) {
      throw new Error('O servidor não respondeu. Tente de novo.');
    }
    if (!res.ok || dados.error) throw Object.assign(new Error(dados.error || 'Algo deu errado. Tente de novo.'), dados);
    return dados;
  }

  // ═══ NO MENU ═════════════════════════════════════════════════════════════
  // As palavras de cada gênero: um romance não tem perigo nem heróis. O que elas
  // querem dizer para a IA está em rpg/rapida_generos.py.
  const FALAS = {
    padrao: {
      medida: { baixo: 'Perigo baixo', medio: 'Perigo médio', alto: 'Perigo alto' }, icone: 'raio',
      gente: ['herói', 'heróis'], um: 'O herói', varios: 'O grupo', outro: 'outro herói', outros: 'outro grupo',
      confira: ['Confira o herói e comece', 'Confira o grupo e comece'], fim: 'Vitória ou derrota',
      faixas: { vitoria: 'Vitória', custo: 'Vitória com custo', derrota: 'Missão perdida' }, ajustes: {},
      cumprida: ['Missão cumprida', 'Volte a quem pediu ajuda, converse, receba o que prometeram.'],
    },
    romance: {
      medida: { baixo: 'Drama leve', medio: 'Drama médio', alto: 'Drama intenso' }, icone: 'coracao',
      gente: ['pessoa', 'pessoas'], um: 'Você', varios: 'As pessoas', outro: 'outra pessoa', outros: 'outras',
      confira: ['Confira quem você vai viver', 'Escolha quem você vai viver'], fim: 'Só vivendo para saber',
      faixas: { vitoria: 'Final feliz', custo: 'Final agridoce', derrota: 'Não foi desta vez' },
      ajustes: { mais_perigosa: 'Mais intensa', menos_combate: 'Mais doce' },
      cumprida: ['Tudo se resolveu', 'Aproveite o que ainda falta dizer.'],
    },
    misterio: {
      medida: { baixo: 'Caso simples', medio: 'Caso difícil', alto: 'Caso intrincado' }, icone: 'lupa',
      ajustes: { mais_perigosa: 'Mais difícil', mais_misterio: 'Mais reviravoltas' },
      cumprida: ['Caso resolvido', 'Conte a quem precisava saber e veja o que muda.'],
    },
    horror: {
      medida: { baixo: 'Tensão baixa', medio: 'Tensão média', alto: 'Tensão alta' }, icone: 'lua',
      ajustes: { mais_perigosa: 'Mais assustadora' },
    },
  };
  const fala = (genero) => ({ ...FALAS.padrao, ...FALAS[genero] });
  const TAMANHOS = [['curta', 'Curta', '3 etapas'], ['media', 'Média', '5 etapas']];
  const AJUSTES = [['mais_leve', 'Mais leve'], ['mais_perigosa', 'Mais perigosa'], ['mais_misterio', 'Mais mistério'],
                   ['menos_combate', 'Menos combate'], ['outro_cenario', 'Outro cenário']];
  const NIVEIS = [0, 1, 2, 3, 4, 5];   // 0: cada missão sorteia o seu
  const GUARDA = 'rpg_rapida', MAX_VISTAS = 12;

  // O que está na mesa sobrevive a fechar a tela e a recarregar a página: quem
  // guardou uma missão e foi ver outra coisa a encontra onde deixou.
  let m = { genero: 'fantasia', dnd: true, tamanho: 'curta', nivel: 0, ideia: '', ajustes: [], mesa: [], vistas: [] };
  let prontos = {};          // título → a missão preparada (o servidor guarda as últimas)
  let aberta = null;         // a preparada que está na tela; null: a escolha
  let eu = 0;                // quem o jogador vai jogar
  let livro = null;          // trocando as magias de um herói: { i, cota, sugeridas, catalogo, tem }
  let ocupado = '';          // o que se espera da IA agora
  let girando = [];          // posições da mesa sendo trocadas
  let recado = null;         // { texto, chave }
  let pedindo = false;       // no celular, o painel do pedido aberto
  let verVistas = false;

  const guardar = () => { try { localStorage.setItem(GUARDA, JSON.stringify(m)); } catch (_) {} };
  function lembrar() {
    try {
      const g = JSON.parse(localStorage.getItem(GUARDA) || 'null');
      if (g && Array.isArray(g.mesa) && Array.isArray(g.vistas)) m = { ...m, ...g };
    } catch (_) {}
  }
  const modelo = () => el('model-select')?.value || '';
  const comRegras = () => m.dnd && generoTemRegras(m.genero);
  // Os lugares que um sorteio preenche: o que não foi guardado e o que está
  // vago. A missão jogada sai da mesa, e contar só as que ficaram a deixava
  // com duas para sempre.
  const NA_MESA = 3;
  const vagos = () => Math.max(0, NA_MESA - m.mesa.length);
  const livres = () => Array.from({ length: Math.max(NA_MESA, m.mesa.length) }, (_, i) => i).filter(i => !m.mesa[i]?.fica);

  function abrir() {
    if (!m.mesa.length) lembrar();
    recado = null; aberta = null; livro = null; pedindo = !m.mesa.length;
    el('rapida-overlay').classList.remove('hidden');
    desenhar();
  }
  function fechar() { el('rapida-overlay').classList.add('hidden'); }
  function voltar() {
    if (ocupado) return;
    if (!aberta) { fechar(); return; }
    if (livro) { livro = null; recado = null; desenhar(); chegar('.mr-missaozona, .mr-heroi', -1); return; }
    aberta = null; recado = null;
    desenhar();
    chegar('.mr-missao, .mr-lugar, .mr-denovo', -1);
  }
  const chegar = (pecas, lado) => window.Anim?.trazer(el('rapida-corpo'), pecas, lado);

  function falhou(e) {
    recado = { texto: e.message, chave: !!e.falta_chave };
  }
  function mostrarRecado() {
    return recado ? `<div class="mr-recado" role="alert"><span>${esc(recado.texto)}</span>${recado.chave
      ? '<button type="button" class="mr-mini" onclick="abrirMestre()">Ajustes do Mestre</button>' : ''}</div>` : '';
  }

  // ── Sortear ──
  async function sortear(quais) {
    if (ocupado) return;
    // Sem dizer quais: as que não foram guardadas, ou a mesa inteira.
    const alvo = quais || livres();
    if (!alvo.length) return;
    if (_chaveQueFalta()) { falhou({ message: 'O Mestre precisa de uma chave de IA para criar missões.', falta_chave: true }); desenhar(); return; }
    ocupado = 'sortear'; girando = alvo; recado = null; pedindo = false; verVistas = false;
    desenhar();
    try {
      const d = await pedir('sortear', {
        genero: m.genero, dnd_mode: comRegras(), tamanho: m.tamanho, ideia: m.ideia, ajustes: m.ajustes,
        quantas: alvo.length, vistas: [...m.vistas, ...m.mesa].map(x => x.titulo).slice(-20), model: modelo(),
        // Como acabam as que ficam: a nova acaba de outro jeito.
        finais: m.mesa.filter((x, i) => !alvo.includes(i) && x.final).map(x => x.final),
        nivel: m.nivel, niveis: m.mesa.filter((x, i) => !alvo.includes(i) && x.nivel).map(x => x.nivel),
      });
      m.mesa.forEach(x => { x.nova = false; });
      const jaTinha = m.mesa.length > 0;
      d.missoes.forEach((nova, i) => {
        const antes = m.mesa[alvo[i]];
        if (antes) guardarNasVistas(antes);
        const vizinhas = m.mesa.filter((x, j) => x && j !== alvo[i] && !alvo.slice(i + 1).includes(j));
        m.mesa[alvo[i]] = { ...nova, nova: jaTinha, semente: outraPaisagem(nova, vizinhas) };
      });
      // Vieram menos do que o pedido na primeira vez: sem buracos na mesa.
      m.mesa = m.mesa.filter(Boolean);
      guardar();
    } catch (e) { falhou(e); }
    const viradas = girando;
    ocupado = ''; girando = [];
    desenhar();
    if (window.Anim && !recado) viradas.forEach(i => { const p = document.querySelectorAll('#rapida-corpo .mr-missao > .peca')[i]; if (p) window.Anim.virarPeca(p); });
  }
  // Três missões na mesa, três paisagens: o nome escolhe a peça, e nomes
  // diferentes caíam na mesma. A campanha leva a semente junto.
  function outraPaisagem(nova, vizinhas) {
    const usadas = new Set(vizinhas.filter(x => x.genero === nova.genero).map(x => window.Pecas.cena(x.genero, x.semente || x.titulo)));
    for (let n = 0; n < 40; n++) {
      const semente = nova.titulo + (n ? ` ${n}` : '');
      if (!usadas.has(window.Pecas.cena(nova.genero, semente))) return semente;
    }
    return nova.titulo;
  }
  function guardarNasVistas(x) {
    m.vistas = [{ ...x, nova: false, fica: false }, ...m.vistas.filter(v => v.titulo !== x.titulo)].slice(0, MAX_VISTAS);
  }
  function trazer(i) {
    if (ocupado) return;
    // Entra no lugar da última que não foi guardada.
    const lugar = vagos() ? m.mesa.length : livres().pop();
    if (lugar === undefined) { recado = { texto: 'As três estão guardadas. Solte uma para trazer outra de volta.' }; desenhar(); return; }
    const volta = m.vistas.splice(i, 1)[0];
    if (m.mesa[lugar]) guardarNasVistas(m.mesa[lugar]);
    m.mesa[lugar] = { ...volta, nova: false };
    recado = null; verVistas = false;
    guardar(); desenhar();
    window.Anim?.virarPeca(document.querySelectorAll('#rapida-corpo .mr-missao > .peca')[lugar]);
  }
  function prender(i) {
    m.mesa[i].fica = !m.mesa[i].fica; recado = null; guardar(); desenhar();
    if (m.mesa[i].fica) window.Anim?.carimbou(document.querySelectorAll('#rapida-corpo .mr-missao')[i]?.querySelector('.mr-guardar svg'));
  }

  // ── O pedido ──
  function mudar(campo, valor) {
    if (ocupado) return;
    if (campo === 'ajuste') m.ajustes = m.ajustes.includes(valor) ? m.ajustes.filter(a => a !== valor) : [...m.ajustes, valor];
    else m[campo] = valor;
    guardar();
    if (campo !== 'ideia') desenhar();
  }

  // ── Preparar, o grupo e jogar ──
  async function ver(i) {
    if (ocupado) return;
    const x = m.mesa[i];
    if (prontos[x.titulo]) { mostrar(prontos[x.titulo]); return; }
    ocupado = `ver:${i}`; recado = null;
    desenhar();
    let pronta = null;
    try {
      pronta = (await pedir('preparar', { missao: x, genero: x.genero, dnd_mode: x.dnd, tamanho: x.tamanho,
        // O pedido que a gerou, e não o que está na tela agora.
        ideia: x.ideia ?? m.ideia, ajustes: x.ajustes ?? m.ajustes, model: modelo() })).rascunho;
      pronta.semente = x.semente || x.titulo;
      prontos[x.titulo] = pronta;
    } catch (e) { falhou(e); }
    ocupado = '';
    if (pronta) mostrar(pronta); else desenhar();
  }
  function mostrar(r) {
    aberta = r; eu = 0; recado = null; livro = null;
    desenhar();
    el('rapida-corpo').scrollTop = 0;
    chegar('.mr-missaozona, .mr-casa, .mr-heroi', 1);
  }
  // O servidor reiniciou e o roteiro se foi: escreve outro, sem o jogador ter
  // de entender por quê.
  async function perdeu(e) {
    if (!e.perdido || !aberta) return false;
    const i = m.mesa.findIndex(x => x.titulo === aberta.titulo);
    delete prontos[aberta.titulo];
    aberta = null; livro = null; ocupado = '';
    if (i < 0) return false;
    await ver(i);
    if (aberta) { recado = { texto: 'A missão foi escrita de novo. Confira quem vai e comece.' }; desenhar(); }
    return true;
  }
  async function outroGrupo(trocar) {
    if (ocupado) return;
    ocupado = trocar === undefined ? 'grupo' : `heroi:${trocar}`; recado = null;
    desenhar();
    try {
      const r = (await pedir('grupo', { id: aberta.id, model: modelo(), ...(trocar === undefined ? {} : { trocar }) })).rascunho;
      aberta = prontos[r.titulo] = { ...r, semente: aberta.semente };
      if (trocar === undefined) eu = 0;
    } catch (e) { if (await perdeu(e)) return; falhou(e); }
    ocupado = '';
    desenhar();
    // Quem chegou agora vira, como uma peça nova.
    if (!recado) document.querySelectorAll('#rapida-corpo .mr-heroi .ms-rosto').forEach((r, i) => {
      if (trocar === undefined || trocar === i) window.Anim?.virarPeca(r);
    });
  }
  // As magias vêm prontas; trocar é para quem quer. Não gasta pedido da IA.
  async function abrirMagias(i) {
    if (ocupado) return;
    ocupado = `magias:${i}`; recado = null;
    desenhar();
    try {
      const d = await pedir('magias', { id: aberta.id, heroi: i });
      livro = { i, cota: d.cota, sugeridas: d.sugeridas, catalogo: d.catalogo, tem: new Set(d.escolhidas) };
    } catch (e) { if (await perdeu(e)) return; falhou(e); }
    ocupado = '';
    desenhar();
    if (livro) { el('rapida-corpo').scrollTop = 0; chegar('.mr-livro header, .mr-magia', 1); }
  }
  const contar = (truque) => livro.catalogo.filter(x => (x.circulo === 0) === truque && livro.tem.has(x.id)).length;
  function marcarMagia(id) {
    if (ocupado) return;
    const truque = livro.catalogo.find(x => x.id === id).circulo === 0;
    recado = null;
    if (livro.tem.has(id)) livro.tem.delete(id);
    else if (contar(truque) < livro.cota[truque ? 'truques' : 'magias']) livro.tem.add(id);
    else recado = { texto: truque ? 'Os truques já estão completos. Tire um para pôr outro.' : 'As magias já estão completas. Tire uma para pôr outra.' };
    desenhar();
    if (livro.tem.has(id) && !recado) window.Anim?.carimbou(document.querySelector(`#mg-${CSS.escape(id)} > i`));
    else if (recado) window.Anim?.tremer(document.querySelector('#rapida-corpo .mr-recado'), 7);
  }
  function magiasSugeridas() { livro.tem = new Set(livro.sugeridas); recado = null; desenhar(); }
  async function guardarMagias() {
    if (ocupado) return;
    ocupado = 'guardar'; recado = null;
    desenhar();
    try {
      const r = (await pedir('magias', { id: aberta.id, heroi: livro.i, magias: [...livro.tem] })).rascunho;
      aberta = prontos[r.titulo] = { ...r, semente: aberta.semente };
      livro = null;
    } catch (e) { if (await perdeu(e)) return; falhou(e); }
    ocupado = '';
    desenhar();
    if (!livro) chegar('.mr-missaozona, .mr-heroi', -1);
  }
  function jogarCom(i) {
    if (ocupado) return;
    eu = i; desenhar();
    window.Anim?.carimbou(document.querySelector('#rapida-corpo .of-selo.voce'));
  }
  async function jogar() {
    if (ocupado) return;
    ocupado = 'jogar'; recado = null;
    desenhar();
    try {
      // Criada, mas a partida não abriu: a segunda tentativa só abre.
      const name = aberta.criada || (await pedir('comecar', { id: aberta.id, protagonista: eu, semente: aberta.semente })).name;
      aberta.criada = name;
      await abrirSessao(name, modelo());
      // A jogada sai da mesa; da próxima vez, ela está entre as vistas.
      const i = m.mesa.findIndex(x => x.titulo === aberta.titulo);
      if (i >= 0) guardarNasVistas(m.mesa.splice(i, 1)[0]);
      delete prontos[aberta.titulo];
      guardar();
      if (window.Anim && animacoesLigadas()) await window.Anim.mergulhar(document.querySelector('#rapida-corpo .mr-cab .peca'), name);
      window.location.href = '/game.html';
    } catch (e) {
      if (await perdeu(e)) return;
      falhou(e); ocupado = '';
      desenhar();
    }
  }

  // ── O desenho da escolha ──
  const op = (campo, valor, nome, texto, ligada, apagada) => `<button type="button" class="mr-op" aria-pressed="${!!ligada}"${apagada ? ' disabled' : ''} onclick="Rapida.mudar('${campo}',${JSON.stringify(valor).replace(/"/g, '&quot;')})"><b>${nome}</b><small>${texto}</small></button>`;
  function pedido() {
    const regras = generoTemRegras(m.genero);
    return `<section class="of-painel mr-pedir"><p class="mr-rot">O gênero</p><div class="of-colmeia">${Oficina.colmeia(g => `Rapida.mudar('genero','${g}')`)}</div>
      <p class="mr-rot">O tamanho</p><div class="mr-duas">${TAMANHOS.map(([v, nome, t]) => op('tamanho', v, nome, t, m.tamanho === v)).join('')}</div>
      <p class="mr-rot">As regras</p><div class="mr-duas">${op('dnd', true, 'D&amp;D 5e', 'Fichas e dados', comRegras(), !regras)}${op('dnd', false, 'Livre', 'Só a história', !comRegras())}</div>
      ${comRegras() ? `<p class="mr-rot">O nível do grupo</p><div class="mr-niveis" role="group" aria-label="O nível do grupo">${NIVEIS.map(n => `<button type="button" class="mr-chip" aria-pressed="${(m.nivel || 0) === n}"${n ? ` aria-label="Nível ${n}"` : ''} onclick="Rapida.mudar('nivel',${n})">${n || 'Sorteado'}</button>`).join('')}</div>` : ''}
      <label class="mr-campo"><span>Uma ideia, se quiser</span><textarea id="rapida-ideia" rows="2" maxlength="400" placeholder="Ex: um assalto num trem, um casamento amaldiçoado..." oninput="Rapida.mudar('ideia', this.value)">${esc(m.ideia)}</textarea></label></section>`;
  }
  function cartao(x, i) {
    const gira = girando.includes(i), escreve = ocupado === `ver:${i}`, f = fala(x.genero);
    return `<article class="mr-missao${gira ? ' girando' : ''}">${window.Pecas.svg(x.genero, x.semente || x.titulo)}${x.nova ? '<span class="mr-nova">Nova</span>' : ''}
      <button type="button" class="mr-guardar" aria-pressed="${!!x.fica}" aria-label="${x.fica ? 'Guardada. Soltar' : 'Guardar'} ${esc(x.titulo)}" onclick="Rapida.prender(${i})">${PINO}<span>${x.fica ? 'Guardada' : 'Guardar'}</span></button>
      <div class="of-painel mr-ficha"><h3 class="mr-tit">${esc(x.titulo)}</h3><p>${esc(x.gancho)}</p>
      <div class="mr-dados"><span>${ic(f.icone, 15)}${f.medida[x.perigo] || f.medida.medio}</span><span>${ic('peao', 15)}${x.herois || 3} ${f.gente[x.herois === 1 ? 0 : 1]}</span>${x.dnd ? `<span>${ESTRELA}Nível ${x.nivel || 3}</span>` : ''}</div>
      <div class="mr-acoes"><button type="button" class="tb-botao cheio"${ocupado ? ' disabled' : ''} onclick="Rapida.ver(${i})">${gira ? rolando('Sorteando...') : escreve ? rolando('Escrevendo...') : 'Ver missão'}</button>
      <button type="button" class="mr-redondo"${ocupado ? ' disabled' : ''} aria-label="Trocar só ${esc(x.titulo)}" title="Trocar só esta" onclick="Rapida.sortear([${i}])">${GIRO}</button></div></div></article>`;
  }
  function lugarVago(i) {
    const gira = girando.includes(i);
    return `<div class="mr-lugar${gira ? ' girando' : ''}">${window.Pecas.vazio('<path d="M12 5v14M5 12h14"/>')}<p>${gira ? 'O Mestre está pensando em outra história.' : 'Cabe mais uma missão aqui.'}</p>
      <button type="button" class="tb-botao"${ocupado ? ' disabled' : ''} onclick="Rapida.sortear([${i}])">${gira ? rolando('Sorteando...') : `${DADO}Sortear mais uma`}</button></div>`;
  }
  function escolha() {
    const tem = m.mesa.length > 0, soltas = livres().length, espera = ocupado === 'sortear';
    const presas = m.mesa.filter(x => x.fica).length;
    const texto = !tem ? 'Diga o que quer jogar, ou só sorteie.'
      : presas ? `${presas === 1 ? 'A missão guardada fica' : 'As missões guardadas ficam'}. O resto é trocado.`
        : 'Sorteie outras, ou diga o que mudar.';
    const botao = espera ? rolando('Sorteando...') : !tem ? `${DADO}Sortear missões`
      : !soltas ? 'Todas guardadas' : presas ? `${DADO}${presas === m.mesa.length ? 'Completar a mesa' : soltas === 1 ? 'Trocar a outra' : 'Trocar as outras'}` : `${DADO}Sortear outras`;
    const genero = Oficina.nomeDoGenero(m.genero), tam = TAMANHOS.find(t => t[0] === m.tamanho)[1].toLowerCase();
    return `<div class="mr-escolha${pedindo ? ' pedindo' : ''}${verVistas ? ' vendo-vistas' : ''}">
      <div class="mr-cresumo">${window.Pecas.svg(m.genero)}<span><b>${genero}, ${tam}</b>${comRegras() ? 'Regras de D&amp;D 5e' : 'Narrativa livre'}</span><button type="button" class="mr-mini" aria-expanded="${pedindo}" onclick="Rapida.abrirPedido()">${pedindo ? 'Pronto' : 'Mudar'}</button></div>
      ${pedido()}
      <div class="mr-direita">${mostrarRecado()}
        <div class="mr-tres">${tem ? m.mesa.map(cartao).join('') + Array.from({ length: vagos() }, (_, i) => lugarVago(m.mesa.length + i)).join('')
          : `<div class="of-painel mr-mesa-vazia">${[0, 1, 2].map(i => `<span class="${espera ? 'girando' : ''}" style="--i:${i}">${window.Pecas.svg(m.genero, `vazia${i}`)}</span>`).join('')}<p>${espera ? 'O Mestre está pensando em três histórias.' : 'Três missões entram aqui, cada uma com começo, meio e fim. Se nenhuma agradar, sorteie de novo quantas vezes quiser.'}</p></div>`}</div>
        <section class="of-painel mr-denovo">${window.Pecas.d20()}<div><h3 class="mr-tit">${tem ? 'Nada agradou?' : 'O que vai ser hoje?'}</h3><small>${texto}</small>
          <div class="mr-chips">${AJUSTES.map(([v, nome]) => `<button type="button" class="mr-chip" aria-pressed="${m.ajustes.includes(v)}" onclick="Rapida.mudar('ajuste','${v}')">${fala(m.genero).ajustes[v] || nome}</button>`).join('')}</div></div>
          <button type="button" id="rapida-sortear" class="tb-botao tb-ouro"${ocupado || (tem && !soltas) ? ' disabled' : ''} onclick="Rapida.sortear()">${botao}</button>
          <button type="button" class="tb-botao mr-ver-vistas"${m.vistas.length ? '' : ' disabled'} aria-expanded="${verVistas}" onclick="Rapida.abrirVistas()">Já vistas (${m.vistas.length})</button></section>
        <section class="of-painel mr-vistas"><p class="mr-rot">Já vistas</p>${m.vistas.length
          ? `<div class="mr-fila">${m.vistas.map((v, i) => `<button type="button" class="mr-vista" title="${esc(v.gancho)}" onclick="Rapida.trazer(${i})">${window.Pecas.svg(v.genero, v.semente || v.titulo)}<span>${esc(v.titulo)}<small>Trazer de volta</small></span></button>`).join('')}</div>`
          : '<span class="mr-vazio">As missões que você trocar ficam aqui, para o caso de mudar de ideia.</span>'}</section></div></div>`;
  }

  // ── O desenho da missão aberta ──
  const casa = (classe, dentro, nome, texto) => `<div class="mr-casa ${classe}"><i>${dentro}</i><span><b>${nome}</b>${texto}</span></div>`;
  function heroi(h, i) {
    const voce = i === eu, troca = ocupado === `heroi:${i}` || ocupado === 'grupo';
    return `<div class="mr-heroi${voce ? ' voce' : ''}${troca ? ' girando' : ''}">${window.Mesa.rosto(h.nome)}<div><b class="nome">${esc(h.nome)}</b>${h.papel ? ` <span class="cl">${esc(h.papel)}</span>` : ''}<p>${esc(h.vinculo)}</p></div>
      ${h.magias ? `<div class="mr-sabe"><p>${h.caminho ? `<b>${esc(h.caminho)}</b>` : ''}${h.magias.length ? `${esc(h.magias.slice(0, 4).join(', '))}${h.magias.length > 4 ? ` e mais&nbsp;${h.magias.length - 4}` : ''}` : 'Luta sem magias'}</p>${h.magias.length
        ? `<button type="button" class="mr-mini"${ocupado ? ' disabled' : ''} aria-label="Ver ou mudar as magias de ${esc(h.nome)}" onclick="Rapida.abrirMagias(${i})">${ocupado === `magias:${i}` ? 'Abrindo...' : 'Magias'}</button>` : ''}</div>` : ''}
      <div class="acs">${voce ? '<span class="of-selo voce">Você joga</span>' : `<button type="button" class="mr-mini" aria-label="Jogar com ${esc(h.nome)}" onclick="Rapida.jogarCom(${i})">Jogar com</button>`}${aberta.grupo.length === 1 ? '' : `<button type="button" class="mr-mini" aria-label="Trocar ${esc(h.nome)}"${ocupado ? ' disabled' : ''} onclick="Rapida.outroGrupo(${i})">${ocupado === `heroi:${i}` ? rolando('') : 'Trocar'}</button>`}</div></div>`;
  }
  function magia(x) {
    const tem = livro.tem.has(x.id), marca = (texto, tom) => Oficina.marca(texto, tom);
    return `<button type="button" id="mg-${x.id}" class="mr-magia" aria-pressed="${tem}" onclick="Rapida.marcarMagia('${x.id}')"><i>${tem ? ic('certo', 16) : ''}</i><span><b>${esc(x.nome)}</b>${x.dado ? marca(esc(x.dado)) : ''}${x.concentracao ? marca('concentração') : ''}<small>${esc(x.texto)}</small></span></button>`;
  }
  function trocandoMagias() {
    const h = aberta.grupo[livro.i], t = contar(true), n = contar(false), falta = livro.cota.truques - t + livro.cota.magias - n;
    const grupos = [...new Set(livro.catalogo.map(x => x.circulo))].map(c => `<h4 class="of-grupo">${c ? `Magias de ${c}º círculo` : 'Truques, que não gastam mana'}</h4><div class="mr-magias">${livro.catalogo.filter(x => x.circulo === c).map(magia).join('')}</div>`).join('');
    return `<div class="mr-aberta mr-livro"><section class="of-painel"><header>${window.Mesa.rosto(h.nome)}<div><h3 class="mr-tit">As magias de ${esc(h.nome)}</h3>
      <p>Já vêm escolhidas. Toque numa marcada para tirar, e em outra para pôr no lugar.</p></div>
      <span class="of-cotas">${livro.cota.truques ? `<span class="of-cota">Truques <b>${t} de ${livro.cota.truques}</b></span>` : ''}<span class="of-cota">Magias <b>${n} de ${livro.cota.magias}</b></span></span></header>${grupos}</section>
      <footer class="mr-pe">${mostrarRecado()}<button type="button" class="tb-botao"${ocupado ? ' disabled' : ''} onclick="Rapida.magiasSugeridas()">Voltar às sugeridas</button><button type="button" class="tb-botao tb-ouro"${ocupado || falta ? ' disabled' : ''} onclick="Rapida.guardarMagias()">${ocupado === 'guardar' ? rolando('Guardando...') : falta ? `${falta === 1 ? 'Falta 1' : `Faltam ${falta}`}` : 'Pronto'}</button></footer></div>`;
  }
  function missaoAberta() {
    const r = aberta, n = r.etapas, so = r.grupo.length === 1, f = fala(r.genero);
    window.Mesa.grupo(r.grupo.map(h => h.nome));
    const casas = Array.from({ length: n }, (_, i) => i === 0 ? casa('on', '1', esc(r.primeira), 'Você começa aqui')
      : i === n - 1 ? casa('', ic('bau', 22), 'O final', f.fim) : casa('', '?', `Etapa ${i + 1}`, 'Descubra jogando')).join('');
    return `<div class="mr-aberta"><section class="of-painel mr-missaozona"><div class="mr-cab">${window.Pecas.svg(r.genero, r.semente)}<div><p class="mr-rot">${Oficina.nomeDoGenero(r.genero)}, ${r.tamanho === 'media' ? 'média' : 'curta'}${r.nivel ? `, nível ${r.nivel}` : ''}</p><h3 class="mr-tit">${esc(r.titulo)}</h3></div></div>
      <p class="txt">${esc(r.apresentacao)}</p>
      <div class="mr-objetivo">${ic('alfinete', 26)}<span><small>O objetivo</small>${esc(r.objetivo)}</span></div>
      <div class="mr-trilha" style="--n:${n}">${casas}</div></section>
      <section class="of-painel mr-grupo${so ? ' so' : r.grupo.length > 3 ? ' muitos' : ''}"><header><h3 class="mr-tit">${so ? f.um : f.varios}</h3><button type="button" class="tb-botao"${ocupado ? ' disabled' : ''} onclick="Rapida.outroGrupo()">${ocupado === 'grupo' ? rolando('Sorteando...') : `${DADO}Sortear ${so ? f.outro : f.outros}`}</button></header>
      ${r.grupo.map(heroi).join('')}</section>
      <footer class="mr-pe">${mostrarRecado()}<button type="button" id="rapida-jogar" class="tb-botao tb-ouro"${ocupado ? ' disabled' : ''} onclick="Rapida.jogar()">${ocupado === 'jogar' ? rolando('Arrumando a mesa...') : 'Jogar agora'}</button></footer></div>`;
  }

  function desenhar() {
    const corpo = el('rapida-corpo');
    if (!corpo) return;
    const foco = document.activeElement?.id, rolagem = corpo.scrollTop;
    const fila = corpo.querySelector('.mr-fila')?.scrollLeft || 0, lista = corpo.querySelector('.mr-livro > section')?.scrollTop || 0, gente = corpo.querySelector('.mr-grupo')?.scrollTop || 0;
    el('rapida-titulo').textContent = livro ? 'As magias' : aberta ? 'A missão' : 'Missão rápida';
    el('rapida-sub').textContent = livro ? aberta.titulo : aberta ? fala(aberta.genero).confira[aberta.grupo.length === 1 ? 0 : 1] : 'Uma história com começo, meio e fim';
    const botao = el('rapida-voltar');
    const para = livro ? 'Voltar ao grupo' : aberta ? 'Outras missões' : 'Voltar ao menu';
    botao.querySelector('span').textContent = para;
    botao.setAttribute('aria-label', para);
    Oficina.placaDoGenero('rapida-disco', aberta ? aberta.genero : m.genero);
    corpo.setAttribute('aria-busy', String(!!ocupado));
    // As classes também avisam o voltar.js de que há um passo a mais.
    el('rapida-overlay').classList.toggle('na-missao', !!aberta);
    el('rapida-overlay').classList.toggle('no-livro', !!livro);
    corpo.innerHTML = livro ? trocandoMagias() : aberta ? missaoAberta() : escolha();
    corpo.querySelectorAll('.of-hex').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.genero === m.genero)));
    corpo.scrollTop = rolagem;
    const f = corpo.querySelector('.mr-fila'); if (f) f.scrollLeft = fila;
    const l = corpo.querySelector('.mr-livro > section'); if (l) l.scrollTop = lista;
    const g = corpo.querySelector('.mr-grupo'); if (g) g.scrollTop = gente;
    if (foco && corpo.querySelector(`#${foco}`)) el(foco).focus({ preventScroll: true });
  }

  // ═══ NO JOGO ═════════════════════════════════════════════════════════════
  let acabou = false, primeira = true, resultado = null, buscando = null, aviso = '', revelados = null, indo = '', festejou = false;

  // Chamado a cada estado novo (game.js). A tela do resultado não pula na
  // frente da última narração: o campo de escrever dá lugar ao botão. Só quem
  // abre uma missão já terminada cai direto no resultado.
  function estado(r, genero) {
    const chegando = primeira;
    primeira = false;
    // A missão se cumpriu e a história segue: quem a encerra é o jogador.
    const faixa = document.querySelector('.mr-desfecho');
    if (!r || !r.desfecho) faixa?.remove();
    else if (!faixa) el('input-area').insertAdjacentHTML('afterbegin', `<div class="mr-desfecho" role="status"><span><b>${fala(genero).cumprida[0]}</b>${fala(genero).cumprida[1]}</span>
      <button type="button" id="rapida-encerrar" class="tb-botao" onclick="Rapida.encerrar()">Encerrar a missão</button></div>`);
    if (!r || !r.fim || acabou) return;
    acabou = true;
    document.body.classList.add('missao-acabou');
    el('input-area').insertAdjacentHTML('beforeend', `<div class="mr-acabou" role="status"><span><b>${fala(genero).faixas[r.fim] || 'Fim da missão'}</b>A história chegou ao fim.</span>
      <button type="button" class="tb-botao tb-ouro" onclick="Rapida.abrirFim()">Ver o resultado</button></div>`);
    buscar();
    if (chegando) abrirFim();
  }
  async function encerrar() {
    if (typeof waiting !== 'undefined' && waiting) { showToast('O Mestre ainda está respondendo.'); return; }
    if (!(await showConfirm('Encerrar a missão?', 'A história termina aqui, e você vê como tudo ficou.', 'info', 'Encerrar', { cancelar: 'Ainda não' }))) return;
    try { await pedir('acao', { acao: 'encerrar' }); } catch (e) { showToast(e.message); return; }
    await refreshMemory();
    if (acabou) abrirFim();
  }
  // O modelo vai junto: se o servidor reiniciou, ele não lembra qual era.
  function modeloDaPartida() {
    try { const s = JSON.parse(localStorage.getItem('rpg_session') || '{}'); return s.model_id || s.model || ''; } catch (_) { return ''; }
  }
  function buscar() {
    if (buscando) return buscando;
    aviso = '';
    buscando = pedir('resultado', { model: modeloDaPartida() }).then(d => { resultado = d.resultado; aviso = d.aviso; })
      .catch(e => { aviso = e.message; }).finally(() => { buscando = null; desenharFim(); });
    return buscando;
  }
  function tentarEpilogo() { buscar(); desenharFim(); }
  function abrirFim() {
    el('rapida-fim-overlay').classList.remove('hidden');
    if (!resultado && !buscando) buscar();
    festejou = false;
    desenharFim();
  }
  function fecharFim() { el('rapida-fim-overlay').classList.add('hidden'); }

  async function revelar() {
    try { revelados = (await pedir('acao', { acao: 'revelar' })).segredos; } catch (e) { aviso = e.message; }
    desenharFim();
    if (revelados) window.Anim?.revelou(document.querySelectorAll('#rapida-fim-corpo .mr-revelados li'));
  }
  async function acao(qual) {
    if (indo) return;
    if (qual === 'inicio' && !(await showConfirm('Jogar de novo desde o começo?', 'A conversa e o resultado desta partida saem. A missão e o grupo são os mesmos.', 'warning', 'Recomeçar'))) return;
    indo = qual; desenharFim();
    try {
      const { name } = await pedir('acao', { acao: qual });
      await abrirSessao(name, modeloDaPartida());
      window.location.reload();
    } catch (e) { aviso = e.message; indo = ''; desenharFim(); }
  }
  function outra() { window.location.href = '/menu.html#rapida'; }

  const sinal = (feito) => `<span class="mr-sinal${feito ? '' : ' nao'}">${feito ? ic('certo', 16) : ic('xis', 13)}</span>`;
  const linha = (marca, texto, miudo) => `<li>${marca}<span>${esc(texto)}${miudo ? `<small>${esc(miudo)}</small>` : ''}</span></li>`;
  const painel = (titulo, corpo, classe = '', extra = '') => `<section class="of-painel ${classe}"><header><h3 class="mr-tit">${titulo}</h3>${extra}</header>${corpo}</section>`;

  function desenharFim() {
    const corpo = el('rapida-fim-corpo');
    if (!corpo || el('rapida-fim-overlay').classList.contains('hidden')) return;
    const r = resultado;
    if (!r) {
      corpo.innerHTML = `<div class="mr-esperando"><section class="of-painel">${aviso
        ? `<p>${esc(aviso)}</p><button type="button" class="tb-botao cheio" onclick="Rapida.tentarEpilogo()">Tentar de novo</button>`
        : `${window.Pecas.d20()}<p>O Mestre está escrevendo como esta história termina.</p>`}</section></div>`;
      return;
    }
    const perdeu = r.resultado === 'derrota', ep = r.epilogo, total = r.total_de_etapas;
    el('rapida-fim-sub').textContent = r.titulo;
    Oficina.placaDoGenero('rapida-fim-disco', r.genero);
    window.Mesa.grupo(r.grupo.map(h => h.nome));
    const nomeDaEtapa = (n) => !n ? '' : n === total ? 'O final' : `Etapa ${n}`;
    const faltam = r.segredos.total - r.segredos.achados.length;
    const feitos = r.objetivos.filter(o => o.feito).length;
    const momentos = ep?.momentos?.length
      ? `<ul class="mr-lista">${ep.momentos.map((x, i) => linha(`<span class="mr-sinal num">${i + 1}</span>`, x.texto, nomeDaEtapa(x.etapa))).join('')}</ul>`
      : '<p class="mr-vazio">O Mestre ainda não escreveu os momentos desta partida.</p>';
    const segredos = `${r.segredos.achados.length ? `<ul class="mr-lista">${r.segredos.achados.map(s => linha(sinal(true), s)).join('')}</ul>` : ''}${
      revelados ? `<ul class="mr-lista mr-revelados">${revelados.map(s => linha('<span class="mr-sinal num">?</span>', s)).join('')}</ul>`
        : faltam > 0 ? `<div class="mr-segredo"><span>${faltam === 1 ? 'Um segredo ficou' : `${faltam} segredos ficaram`} sem descobrir.${perdeu ? ' Vale guardar para a próxima tentativa.' : ''}</span><button type="button" class="mr-mini" onclick="Rapida.revelar()">Revelar</button></div>` : ''}`;
    const ir = (qual, texto, ouro) => `<button type="button" class="tb-botao${ouro ? ' tb-ouro' : ''}"${indo ? ' disabled' : ''} onclick="Rapida.${qual === 'outra' ? 'outra()' : `acao('${qual}')`}">${indo === qual ? rolando('Arrumando a mesa...') : texto}</button>`;
    const botoes = perdeu
      ? (r.pode_tentar_daqui ? [ir('inicio', `${GIRO}Recomeçar a missão`), ir('etapa', 'Tentar de novo daqui', 1), ir('outra', `${DADO}Outra missão`)]
        : [ir('inicio', `${GIRO}Recomeçar a missão`, 1), ir('outra', `${DADO}Outra missão`)])
      : [ir('inicio', `${GIRO}Jogar de novo`), ir('outra', `${DADO}Outra missão`, 1), ir('continuar', `${ic('livro', 19)}Continuar como campanha`)];
    const peca = window.Pecas.svg(r.genero, r.semente, { grupo: r.grupo.map((h, i) => ({ ...h, cor: i })).filter(h => !h.caiu) });
    corpo.innerHTML = `<div class="mr-fim${perdeu ? ' perdeu' : ''}">
      <section class="of-painel mr-centro">${peca}<div class="mr-faixa">${fala(r.genero).faixas[r.resultado]}</div>
        <h3 class="mr-tit">${esc(ep?.titulo || r.titulo)}</h3>
        ${ep ? `<p>${esc(ep.texto)}</p>` : `<p>${esc(r.notas || 'A missão terminou.')}</p>`}
        ${aviso || !ep ? `<div class="mr-recado"><span>${esc(aviso || 'O epílogo ainda não foi escrito.')}</span>${ep ? '' : `<button type="button" class="mr-mini"${buscando ? ' disabled' : ''} onclick="Rapida.tentarEpilogo()">${buscando ? 'Escrevendo...' : 'Escrever o epílogo'}</button>`}</div>` : ''}
        ${perdeu ? `<div class="mr-trilha" style="--n:${r.etapas.length}">${r.etapas.map(e => casa(e.feita ? 'on' : 'mal', ic(e.feita ? 'certo' : 'xis', 20), esc(e.titulo), e.parou ? 'parou aqui' : e.feita ? 'cumprida' : 'não cumprida')).join('')}</div>` : ''}
        <div class="mr-nums">${[[r.numeros.turnos, r.numeros.turnos === 1 ? 'turno' : 'turnos'], [r.numeros.combates, r.numeros.combates === 1 ? 'combate' : 'combates'], [`${feitos} de ${r.objetivos.length}`, 'objetivos'], [`${r.segredos.achados.length} de ${r.segredos.total}`, 'segredos']].map(([n, t]) => `<div><b>${n}</b><small>${t}</small></div>`).join('')}</div></section>
      <div class="mr-col esq">${painel('Os objetivos', `<ul class="mr-lista">${r.objetivos.map(o => linha(sinal(o.feito), o.texto, o.opcional ? 'Opcional' : '')).join('')}</ul>`)}
        ${painel(perdeu ? 'Onde virou' : 'Os momentos', momentos, 'cresce', '<button type="button" class="mr-mini" onclick="Rapida.fecharFim()">Reler a conversa</button>')}</div>
      <div class="mr-col dir">${painel('O destino de cada um', `<div class="mr-lista">${r.grupo.map(h => `<div class="mr-quem${h.caiu ? ' caiu' : ''}">${window.Mesa.rosto(h.nome)}<div><b>${esc(h.nome)}</b><span>${esc(h.destino || (h.caiu ? 'Não voltou desta missão.' : 'Voltou desta missão.'))}</span></div></div>`).join('')}</div>`)}
        ${r.segredos.total ? painel('Os segredos', segredos, 'cresce') : ''}</div>
      <footer class="mr-botoes">${botoes.join('')}</footer></div>`;
    // Uma vez por abertura, quando o resultado aparece: ele pode chegar depois
    // de a tela abrir, enquanto o Mestre escreve o epílogo.
    if (!festejou) { festejou = true; window.Anim?.missaoAcabou(corpo, r.resultado); }
  }

  // "Outra missão", no fim do jogo, volta ao menu com esta tela já aberta.
  if (location.hash === '#rapida') document.addEventListener('DOMContentLoaded', () => {
    if (!el('rapida-overlay')) return;
    history.replaceState(history.state, '', location.pathname);
    abrir();
  });

  return {
    abrir, fechar, voltar, sortear, trazer, prender, mudar, ver, outroGrupo, jogarCom, jogar,
    abrirMagias, marcarMagia, magiasSugeridas, guardarMagias,
    abrirPedido: () => { pedindo = !pedindo; desenhar(); },
    abrirVistas: () => { verVistas = !verVistas; desenhar(); },
    passo: () => (livro ? 3 : aberta ? 2 : 1),
    estado, encerrar, abrirFim, fecharFim, tentarEpilogo, revelar, acao, outra,
  };
})();
window.voltarDaMissaoRapida = () => window.Rapida.voltar();
