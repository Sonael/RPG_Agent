// ═══════════════════════════════════════════════════════════════════
//  mapa.js — Mapa do mundo ("O Mapa")
//
//  A árvore de lugares da campanha: o que fica dentro de quê, onde o grupo
//  está (com o caminho até lá aberto), quem está em cada lugar e o que está a
//  um passo, com "Ir até lá". Busca por lugar ou pessoa.
//
//  O desenho mostra o que fica dentro de quê: um círculo é um lugar e as peças
//  dentro dele são os lugares de dentro. Não há distância nem direção, porque o
//  motor não tem (e inventar uma geografia seria mentir); por isso a nota ao
//  lado. Quem tem muitos lugares abre a lista, que é a árvore inteira.
//
//  REGRA DE OURO, a mesma das outras telas: nenhuma regra de jogo aqui. A
//  árvore, o alcance e quem está onde vêm do motor (rpg/mapa.py via
//  /api/map/state). Clicar num lugar abre a ficha do local; numa pessoa, a
//  ficha do personagem. "Ir até lá" manda a fala do jogador ao mestre.
// ═══════════════════════════════════════════════════════════════════
(function () {
  'use strict';

  let _open = false;
  let _last = {};
  let _abertos = new Set();
  let _busca = '';
  let _foco = '';
  let _modo = 'desenho';      // 'desenho' | 'lista' (o celular só tem a lista)
  let _regiao = null;         // o círculo grande: nome de um lugar, ou '' para o mundo
  let _sel = '';              // o lugar no painel da direita

  const esc = (s) => (window.escapeHtml ? window.escapeHtml(s) : String(s == null ? '' : s));
  const q = (id) => document.getElementById(id);
  const aspas = (s) => esc(s).replace(/'/g, "\\'");
  const norm = (s) => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().trim();

  const ALCANCE = { aqui: 'grupo aqui', dentro: 'aqui dentro', vizinho: 'ao lado', acima: 'saída' };

  function ensureDom() {
    if (q('mapa-overlay')) return;
    const o = document.createElement('div');
    o.id = 'mapa-overlay';
    o.className = 'hidden';
    o.innerHTML = `
      <div id="map-frame" role="dialog" aria-modal="true" aria-labelledby="map-titulo">
        <header class="lcl-header">
          <button class="lcl-close" onclick="window.Mapa._fechar()" aria-label="Fechar" title="Fechar">✕</button>
          <h1 class="lcl-title"><b id="map-titulo">O Mapa</b>
            <span id="map-onde" class="lcl-tipo map-onde"></span></h1>
        </header>
        <div class="map-corpo" data-modo="desenho">
          <aside class="map-esq">
            <input id="map-busca" class="map-busca" type="search" autocomplete="off"
                   placeholder="Buscar lugar ou pessoa" aria-label="Buscar lugar ou pessoa"
                   oninput="window.Mapa._buscar(this.value)">
            <div class="map-modos" role="group" aria-label="Como ver">
              <button type="button" id="map-modo-desenho" onclick="window.Mapa._modo('desenho')">Desenho</button>
              <button type="button" id="map-modo-lista" onclick="window.Mapa._modo('lista')">Lista</button>
            </div>
            <div class="map-esq-rola">
              <h2 class="lcl-secao">A um passo</h2>
              <div id="map-alcance" class="lcl-lista"></div>
              <div id="map-sem-bloco">
                <h2 class="lcl-secao map-secao-sem">Paradeiro desconhecido</h2>
                <div id="map-sem" class="map-pessoas"></div>
              </div>
              <button id="map-novo" class="lcl-btn map-novo" onclick="window.Mapa._novo()"
                      title="Registrar um lugar novo">Novo local</button>
              <p class="map-nota">As peças mostram o que fica dentro de quê, não a distância.</p>
            </div>
          </aside>
          <div id="map-mesa" class="map-mesa" aria-label="Desenho do mapa"></div>
          <section class="map-arvore-secao" aria-label="Todos os lugares">
            <h2 class="lcl-secao">Lugares</h2>
            <div id="map-arvore" class="map-arvore" role="tree"></div>
          </section>
          <aside id="map-painel" class="map-painel" aria-live="polite"></aside>
        </div>
        <div class="lcl-rodape">
          <div id="map-msg" class="lcl-msg" aria-live="polite"></div>
          <button class="lcl-fechar" onclick="window.Mapa._fechar()">Fechar</button>
        </div>
      </div>`;
    o.addEventListener('click', (e) => { if (e.target === o) fechar(); });
    window.addEventListener('resize', () => { if (_open) desenhar(); });
    document.body.appendChild(o);
  }

  async function getState() {
    const f = (window.authFetch || fetch);
    const r = await f(`${window.API || ''}/api/map/state`);
    return r.json();
  }

  // ---- Busca -------------------------------------------------------
  // Um nó aparece se ele, uma pessoa dele ou algum descendente casa com a
  // busca. Com busca, tudo que casa fica aberto.
  function casa(no) {
    if (!_busca) return true;
    if (norm(no.nome).includes(_busca)) return true;
    if ((no.pessoas || []).some(p => norm(p.nome).includes(_busca))) return true;
    return (no.filhos || []).some(casa);
  }

  // ---- Render ------------------------------------------------------
  function pessoa(p) {
    return `<button class="map-pessoa${p.fora ? ' map-pessoa-fora' : ''}${
      _busca && norm(p.nome).includes(_busca) ? ' map-casou' : ''}"
      title="${p.fora ? esc(p.status) + ' · ' : ''}Ver a ficha de ${esc(p.nome)}"
      onclick="window.Mapa._verPessoa('${aspas(p.nome)}')">${esc(p.nome)}${
      p.fora ? ` <small>${esc(p.status)}</small>` : ''}</button>`;
  }

  function no(n) {
    if (!casa(n)) return '';
    const temFilhos = (n.filhos || []).length > 0;
    const temPessoas = (n.pessoas || []).length > 0;
    const expansivel = temFilhos || temPessoas;
    const aberto = expansivel && (_busca ? true : _abertos.has(n.nome));
    const marcas = [
      n.grupo_aqui ? `<span class="lcl-marca lcl-marca-grupo">${esc(window.frase('grupo_aqui', 'grupo aqui'))}</span>` : '',
      !n.grupo_aqui && ALCANCE[n.alcance] ? `<span class="lcl-marca map-marca-alcance">${ALCANCE[n.alcance]}</span>` : '',
      n.tipo === 'loja' ? '<span class="lcl-marca lcl-marca-loja">loja</span>' : '',
      n.mudancas ? `<span class="lcl-marca map-marca-mudou" title="Mudou pelo que o grupo fez">mudou</span>` : '',
      n.tipo === 'sem_registro' ? '<span class="lcl-marca map-marca-sem" title="Citado na campanha, mas nunca registrado como local">sem registro</span>' : '',
      n.pessoas_total ? `<span class="map-contagem" title="Pessoas aqui e nos lugares de dentro">${n.pessoas_total} ${n.pessoas_total === 1 ? 'pessoa' : 'pessoas'}</span>` : '',
    ].join('');
    const ir = n.alcance && n.alcance !== 'aqui'
      ? `<button class="lcl-btn lcl-btn-ir map-ir" onclick="window.Mapa._ir('${aspas(n.nome)}')"
           title="Manda ao mestre: Vamos até ${esc(n.nome)}.">Ir até lá</button>` : '';
    const casou = _busca && norm(n.nome).includes(_busca);
    return `
      <div class="map-no${n.grupo_aqui ? ' map-no-grupo' : ''}${n.no_caminho_do_grupo ? ' map-no-caminho' : ''}${
        _foco === n.nome ? ' map-foco' : ''}" role="treeitem" aria-expanded="${aberto}"
           data-nome="${esc(n.nome)}">
        <div class="map-linha">
          ${expansivel
            ? `<button class="map-seta${aberto ? ' map-seta-aberta' : ''}" aria-label="${aberto ? 'Fechar' : 'Abrir'} ${esc(n.nome)}"
                 onclick="window.Mapa._alternar('${aspas(n.nome)}')"></button>`
            : '<span class="map-seta-vazia"></span>'}
          <button class="map-nome${casou ? ' map-casou' : ''}" title="Ver a ficha do local"
                  onclick="window.Mapa._verLocal('${aspas(n.nome)}')">${esc(n.nome)}</button>
          <span class="map-marcas">${marcas}</span>
          ${ir}
        </div>
        ${aberto ? `
          ${temPessoas ? `<div class="map-pessoas">${n.pessoas.filter(p => !_busca || casa({ nome: n.nome, pessoas: [p], filhos: [] }) || norm(n.nome).includes(_busca)).map(pessoa).join('')}</div>` : ''}
          ${temFilhos ? `<div class="map-filhos" role="group">${n.filhos.map(no).join('')}</div>` : ''}` : ''}
      </div>`;
  }

  // ---- O desenho ---------------------------------------------------
  const estreita = () => !!(window.matchMedia && window.matchMedia('(max-width: 1000px)').matches);

  // Todos os nós por nome, cada um sabendo quem é o pai.
  function indice() {
    const saida = new Map();
    const anda = (lista, pai) => (lista || []).forEach(n => {
      if (!saida.has(n.nome)) saida.set(n.nome, { ...n, pai });
      anda(n.filhos, n.nome);
    });
    anda(_last.arvore, '');
    return saida;
  }

  // O círculo em que o grupo está: o próprio lugar, se ele tem outros dentro;
  // senão o lugar que o contém.
  function regiaoDe(nome, todos) {
    const n = todos.get(nome);
    if (!n) return '';
    return (n.filhos || []).length ? n.nome : n.pai;
  }

  const ONDE = { aqui: 'o grupo está aqui', dentro: 'dentro de onde o grupo está', vizinho: 'ao lado do grupo', acima: 'a saída daqui' };
  const gente = (k) => `${k} ${k === 1 ? 'pessoa' : 'pessoas'}`;

  function peoes() {
    const nomes = ((window._lastMem || {}).party || []).map(p => p.name).filter(Boolean).slice(0, 6);
    return nomes.length ? `<span class="map-peoes" aria-hidden="true">${nomes.map(n => window.Mesa.rosto(n)).join('')}</span>` : '';
  }

  function peca(n, x, y, cls, medidas) {
    const oGrupo = n.grupo_aqui || n.no_caminho_do_grupo;
    return `<button type="button" class="map-peca ${cls || ''}${_sel === n.nome ? ' on' : ''}${n.grupo_aqui ? ' map-peca-grupo' : ''}${
      n.tipo === 'sem_registro' ? ' map-peca-sem' : ''}${(n.filhos || []).length ? ' map-peca-funda' : ''}" data-nome="${esc(n.nome)}" style="left:${Math.round(x)}px;top:${Math.round(y)}px${medidas || ''}"
      title="${esc(n.nome)}" aria-pressed="${_sel === n.nome}" onclick="window.Mapa._escolher('${aspas(n.nome)}')">
      <span class="map-disco">${window.Mesa.icone(window.Mesa.doLugar(n.nome), 30)}${n.pessoas_total ? `<i title="${gente(n.pessoas_total)}">${n.pessoas_total}</i>` : ''}</span>
      <span class="map-rotulo">${esc(n.nome)}</span>${oGrupo ? peoes() : ''}</button>`;
  }

  // Uma peça e o nome dela (duas linhas) dentro de um círculo pequeno, de lado s.
  // Devolve onde a peça começa, contado do centro, e as medidas para o CSS.
  function noCirculo(s) {
    const r = s / 2 - 7;                        // por dentro do aro
    const letra = s < 130 ? 12 : (s < 155 ? 13 : 14);
    const disco = Math.round(s * 0.33);
    const vao = s < 130 ? 4 : 6;
    const alto = disco + vao + 2.5 * letra;
    const fim = Math.max(alto - r + 6, alto / 2 - s * 0.07);
    const nome = Math.floor(2 * Math.sqrt(Math.max(0, r * r - fim * fim)));
    return { topo: fim - alto, medidas: `;--lado:${Math.round(s)}px;--disco:${disco}px;--vao:${vao}px;--letra:${letra}px;--nome:${nome}px` };
  }

  let _viajando = false;
  let _abrindo = false;       // a primeira vez que a mesa é desenhada ao abrir
  function desenhar() {
    const mesa = q('map-mesa');
    const corpo = document.querySelector('#map-frame .map-corpo');
    const modo = estreita() || _busca ? 'lista' : _modo;
    corpo.dataset.modo = modo;
    ['desenho', 'lista'].forEach(m => q(`map-modo-${m}`).setAttribute('aria-pressed', String(m === modo)));
    if (modo !== 'desenho') { mesa.innerHTML = ''; return; }
    const todos = indice();
    const W = mesa.clientWidth;
    const H = mesa.clientHeight;
    if (!W || !H) return;
    if (!todos.size) { mesa.innerHTML = '<p class="map-mesa-vazia">Nenhum lugar registrado ainda.</p>'; return; }
    const reg = todos.get(_regiao || '');
    const raizes = (_last.arvore || []).map(n => todos.get(n.nome));
    const importa = (a, b) => (b.no_caminho_do_grupo - a.no_caminho_do_grupo)
      || (!!b.alcance - !!a.alcance) || (b.pessoas_total - a.pessoas_total);
    const filhos = reg ? (reg.filhos || []).map(f => todos.get(f.nome)) : raizes;
    const irmaos = reg ? (reg.pai ? (todos.get(reg.pai).filhos || []).map(f => todos.get(f.nome)) : raizes).filter(n => n.nome !== reg.nome) : [];
    const fora = [];
    if (reg && reg.pai) fora.push({ ...todos.get(reg.pai), sair: true });
    irmaos.sort(importa).slice(0, (H < 480 ? 3 : 4) - fora.length).forEach(n => fora.push(n));
    const sobra = irmaos.length - fora.filter(n => !n.sair).length;

    const faixa = fora.length ? Math.min(205, W * 0.28) : 0;
    const D = Math.min(H - 12, W - faixa - 14, 600);
    // Num círculo pequeno as peças encolhem e cabem menos; o resto fica na lista.
    const doLugar = reg ? (reg.filhos || []).length : raizes.length;
    const curta = D < 430 || (D < 540 && doLugar > 6);
    mesa.classList.toggle('map-curta', curta);
    const cabem = D < 430 ? 5 : 8;
    const dentro = [...filhos].sort(importa).slice(0, filhos.length > cabem ? cabem - 1 : cabem);
    const cx = faixa + (W - faixa) / 2;
    const cy = H / 2;
    const LARGO = curta ? 104 : (H < 560 ? 120 : 136);          // a largura de uma peça, com o nome
    const R = Math.min(D * 0.355, (W - faixa - LARGO) / 2 - 4);
    const n = dentro.length + (filhos.length > dentro.length ? 1 : 0);
    const ponto = (i) => {
      const a = n === 1 ? Math.PI / 2 : (n === 2 ? Math.PI * (1 - i) : -Math.PI / 2 + (2 * Math.PI * i) / n);
      // O nome fica embaixo do disco, e nas diagonais o círculo é estreito ali:
      // a peça chega mais para o centro até o nome ter lugar.
      const baixa = window.matchMedia('(max-height: 760px)').matches;
      const [de, ate, quer] = curta ? [26, 58, 92] : baixa ? [33, 66, 104] : [41, 77, 118];
      const r = D / 2 - 12;
      for (let k = 1; ; k -= 0.04) {
        const x = Math.cos(a) * R * k;
        const y = Math.sin(a) * R * k - 10;
        const longe = Math.max(Math.abs(y + de), Math.abs(y + ate));
        const cabe = longe < r ? 2 * (Math.sqrt(r * r - longe * longe) - Math.abs(x)) : 0;
        if (cabe >= quer || k < 0.7) return [cx + x, cy + y, '', `;--nome:${Math.round(Math.max(70, Math.min(LARGO, cabe)))}px`];
      }
    };
    const alto = H - (sobra > 0 ? 40 : 0);      // o aviso dos que não couberam
    const s = fora.length ? Math.min(faixa - 24, (alto - 6) / fora.length - 5, 176) : 0;
    const menor = noCirculo(s);
    const menores = fora.map((f, i) => {
      const x = s / 2 + 4 + (i % 2 ? Math.max(0, faixa - s - 20) : 0);
      const y = (alto / fora.length) * (i + 0.5);
      return `<span class="map-volta map-volta-menor" data-tipo="${window.Mesa.doLugar(f.nome)}" style="width:${s}px;height:${s}px;left:${x}px;top:${y}px"></span>`
        + peca(f, x, y + menor.topo, 'map-peca-fora', menor.medidas);
    }).join('');
    const titulo = reg ? reg.nome : 'O mundo';
    mesa.innerHTML = `${menores}
      <span class="map-volta" data-tipo="${reg ? window.Mesa.doLugar(reg.nome) : 'mundo'}" style="width:${D}px;height:${D}px;left:${cx}px;top:${cy}px"></span>
      <button type="button" class="map-centro${reg && _sel === reg.nome ? ' on' : ''}" style="left:${cx}px;top:${cy}px;max-width:${Math.max(140, 2 * R - 118)}px"
        ${reg ? `data-nome="${esc(reg.nome)}" onclick="window.Mapa._escolher('${aspas(reg.nome)}')"` : 'disabled'}>
        <b>${esc(titulo)}</b><small>${reg ? (reg.pessoas_total ? gente(reg.pessoas_total) : 'ninguém conhecido') : `${raizes.length} ${raizes.length === 1 ? 'lugar' : 'lugares'}`}</small>
        ${reg && reg.grupo_aqui ? peoes() : ''}</button>
      ${dentro.map((f, i) => peca(f, ...ponto(i))).join('')}
      ${filhos.length > dentro.length ? `<button type="button" class="map-peca map-peca-mais" style="left:${ponto(n - 1)[0]}px;top:${ponto(n - 1)[1]}px" onclick="window.Mapa._modo('lista')"><span class="map-disco">+${filhos.length - dentro.length}</span><span class="map-rotulo">ver na lista</span></button>` : ''}
      ${sobra > 0 ? `<button type="button" class="map-sobra" onclick="window.Mapa._modo('lista')">e mais ${sobra} ${sobra === 1 ? 'lugar' : 'lugares'}</button>` : ''}
      ${reg && !reg.pai && raizes.length > 1 ? `<button type="button" class="map-sobra map-mundo" onclick="window.Mapa._entrar('')">Ver o mundo todo</button>` : ''}`;
    if (window.Anim) window.Anim.mapa(mesa, _regiao || '', _abrindo);
    _abrindo = false;
  }

  // O lugar escolhido, por extenso.
  function painel() {
    const el = q('map-painel');
    const todos = indice();
    const n = todos.get(_sel);
    if (!n) { el.innerHTML = ''; el.classList.add('vazio'); return; }
    el.classList.remove('vazio');
    const desde = [n.pai ? `em ${esc(n.pai)}` : '', ONDE[n.alcance] || (n.no_caminho_do_grupo ? 'o grupo está lá dentro' : '')].filter(Boolean).join(', ');
    const pessoas = n.pessoas || [];
    el.innerHTML = `
      <span class="map-painel-disco">${window.Mesa.icone(window.Mesa.doLugar(n.nome), 40)}</span>
      <h2 class="map-painel-nome">${esc(n.nome)}</h2>
      <p class="map-painel-onde">${desde || 'longe do grupo'}</p>
      <div class="map-painel-miolo">
        ${n.tipo === 'loja' || n.mudancas || n.tipo === 'sem_registro' ? `<p class="map-marcas">
          ${n.tipo === 'loja' ? '<span class="lcl-marca lcl-marca-loja">loja</span>' : ''}
          ${n.mudancas ? '<span class="lcl-marca map-marca-mudou">mudou pelo que o grupo fez</span>' : ''}
          ${n.tipo === 'sem_registro' ? '<span class="lcl-marca map-marca-sem">citado, mas sem registro</span>' : ''}</p>` : ''}
        ${n.descricao ? `<p class="map-painel-desc">${esc(n.descricao)}${n.descricao.length >= 140 ? '…' : ''}</p>` : ''}
        ${pessoas.length ? `<h3 class="lcl-secao">Quem está lá</h3>${pessoas.map(p => `
          <button type="button" class="map-painel-pessoa${p.fora ? ' map-pessoa-fora' : ''}" onclick="window.Mapa._verPessoa('${aspas(p.nome)}')">
            ${window.Mesa.rosto(p.nome)}<span>${esc(p.nome)}${p.fora ? `<small>${esc(p.status)}</small>` : ''}</span></button>`).join('')}`
          : '<p class="map-painel-ninguem">Ninguém conhecido por lá.</p>'}
      </div>
      <div class="map-painel-acoes">
        ${n.alcance && n.alcance !== 'aqui' ? `<button class="shp-painel-btn map-painel-ir" onclick="window.Mapa._ir('${aspas(n.nome)}')" title="Manda ao mestre: Vamos até ${esc(n.nome)}.">Ir até lá</button>` : ''}
        ${(n.filhos || []).length && _regiao !== n.nome && _modo === 'desenho' ? `<button class="lcl-btn lcl-btn-sec" onclick="window.Mapa._entrar('${aspas(n.nome)}')">Ver por dentro</button>` : ''}
        <button class="lcl-btn lcl-btn-sec" onclick="window.Mapa._verLocal('${aspas(n.nome)}')">Ficha do lugar</button>
      </div>`;
  }

  function render(snap) {
    _last = snap || {};
    ensureDom();
    const caminho = _last.caminho_atual || [];
    q('map-onde').innerHTML = _last.local_atual
      ? `<span class="map-onde-rotulo">${esc(window.frase('esta_em', 'O grupo está em'))}</span> ${caminho.map(esc).join('<span class="lcl-sep">›</span>')}`
      : '<span class="map-onde-rotulo">Local atual não definido</span>';

    const arvore = _last.arvore || [];
    const html = arvore.map(no).join('');
    q('map-arvore').innerHTML = arvore.length
      ? (html || '<div class="lcl-vazio">Nada encontrado.</div>')
      : '<div class="lcl-vazio">Nenhum lugar registrado ainda.</div>';

    const alcance = _last.ao_alcance || [];
    q('map-alcance').innerHTML = alcance.length
      ? alcance.map(a => `
          <div class="lcl-item map-passo${_sel === a.nome ? ' on' : ''}" data-nome="${esc(a.nome)}">
            <button type="button" class="map-passo-ver" onclick="window.Mapa._escolher('${aspas(a.nome)}')">
              <span class="shp-item-icone">${window.Mesa.icone(window.Mesa.doLugar(a.nome), 22)}</span>
              <span><b class="lcl-item-nome">${esc(a.nome)}</b>
              <small>${ALCANCE[a.alcance] || ''}${a.tipo === 'loja' ? ' · loja' : ''}</small></span></button>
            <button class="lcl-btn lcl-btn-ir" onclick="window.Mapa._ir('${aspas(a.nome)}')">Ir até lá</button>
          </div>`).join('')
      : '<div class="lcl-vazio">Nenhum lugar registrado a um passo daqui.</div>';

    const sem = _last.sem_paradeiro || [];
    q('map-sem-bloco').classList.toggle('hidden', !sem.length);
    q('map-sem').innerHTML = sem.map(p => pessoa({ ...p, fora: false })).join('');
    desenhar();
    painel();
  }

  function mensagem(txt, erro) {
    const el = q('map-msg');
    if (!el) return;
    el.textContent = txt || '';
    el.classList.toggle('lcl-msg-erro', !!erro);
  }

  // ---- Abrir / fechar ----------------------------------------------
  function abrirCaminhoPadrao(arvore) {
    const visitar = (n) => {
      if (n.no_caminho_do_grupo || n.profundidade === 0) _abertos.add(n.nome);
      (n.filhos || []).forEach(visitar);
    };
    (arvore || []).forEach(visitar);
  }

  async function abrir(foco) {
    ensureDom();
    q('map-titulo').textContent = window.nomeDaTela('titulo_mapa', 'O Mapa');
    _foco = foco || '';
    if (!_open) {
      q('mapa-overlay').classList.remove('hidden');
      document.body.classList.add('mapa-on');
      _open = true;
      _abrindo = true;
      _busca = '';
      const busca = q('map-busca');
      if (busca) busca.value = '';
    }
    mensagem('Carregando…');
    try {
      const snap = await getState();
      _abertos = new Set();
      abrirCaminhoPadrao(snap.arvore);
      if (_foco) abrirAte(snap.arvore, _foco);
      _last = snap;
      const todos = indice();
      _sel = todos.has(_foco) ? _foco : (todos.has(snap.local_atual) ? snap.local_atual : ((snap.arvore || [])[0] || {}).nome || '');
      _regiao = regiaoDe(_sel, todos);
      render(snap);
      mensagem('');
      if (_foco) {
        const el = [...document.querySelectorAll('#map-arvore .map-no')].find(x => x.dataset.nome === _foco);
        if (el) try { el.scrollIntoView({ block: 'nearest' }); } catch (_) { /* sem rolagem */ }
      }
    } catch (_) {
      mensagem('Falha de conexão.', true);
    }
  }

  // Abre os ancestrais de um lugar para ele aparecer na árvore.
  function abrirAte(arvore, nome) {
    const achar = (lista, trilha) => {
      for (const n of lista || []) {
        if (n.nome === nome) { trilha.forEach(t => _abertos.add(t)); return true; }
        if (achar(n.filhos, [...trilha, n.nome])) return true;
      }
      return false;
    };
    achar(arvore, []);
  }

  function fechar() {
    const el = q('mapa-overlay');
    if (el) el.classList.add('hidden');
    document.body.classList.remove('mapa-on');
    _open = false;
    window.dispatchEvent(new Event('rpg:tela-fechou'));
  }

  function enviar(texto) {
    if (typeof waiting !== 'undefined' && waiting) {
      mensagem('Aguarde o mestre terminar de responder.', true);
      return;
    }
    if (typeof window.sendToAgent !== 'function' || typeof window.appendUser !== 'function') return;
    fechar();
    window.appendUser(texto);
    window.sendToAgent(texto, true);
  }

  window.Mapa = {
    _abrir: abrir,
    _fechar: fechar,
    _alternar: (nome) => {
      if (_abertos.has(nome)) _abertos.delete(nome); else _abertos.add(nome);
      render(_last);
    },
    _modo: (modo) => {
      _modo = modo;
      if (_busca) { _busca = ''; q('map-busca').value = ''; }
      render(_last);
    },
    // Tocar numa peça mostra o lugar no painel; no celular, que não tem
    // painel, abre logo a ficha dele.
    _escolher: (nome) => {
      if (estreita()) { window.Mapa._verLocal(nome); return; }
      _sel = nome;
      const todos = indice();
      if (_modo === 'desenho' && !document.querySelector(`#map-mesa [data-nome="${CSS.escape(nome)}"]`)) _regiao = regiaoDe(nome, todos);
      render(_last);
    },
    _entrar: (nome) => { _regiao = nome; if (nome) _sel = nome; render(_last); },
    _buscar: (texto) => { _busca = norm(texto); render(_last); },
    // Os peões vão na frente; a mensagem segue quando eles chegam.
    _ir: async (nome) => {
      if (_viajando) return;
      if (window.Anim && !(typeof waiting !== 'undefined' && waiting)) {
        _viajando = true;
        try { await window.Anim.viagem(nome); } finally { _viajando = false; }
      }
      if (_open) enviar(`Vamos até ${nome}.`);
    },
    _verLocal: (nome) => { fechar(); if (window.Locais) window.Locais._abrir(nome); },
    // A lista de locais saiu da barra lateral; criar um lugar é aqui.
    _novo: () => { fechar(); if (typeof window.addNewLocation === 'function') window.addNewLocation(); },
    _verPessoa: (nome) => { fechar(); if (window.Personagens) window.Personagens._abrir(nome); },
    _estado: () => _last,
  };

  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && _open) fechar(); });
  document.addEventListener('DOMContentLoaded', () => { ensureDom(); });
})();
