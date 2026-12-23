// ═══════════════════════════════════════════════════════════════════
//  shop.js — Tela de loja ("O Balcão")
//
//  REGRA DE OURO, a mesma do combat.js: este módulo NÃO tem nenhuma regra
//  de jogo. Preço, troco, estoque, peso e a marca de item inventado vivem
//  no motor (tools_dnd via /api/shop/*). Aqui só: (1) renderiza o
//  snapshot, (2) envia intenções, (3) abre e fecha.
//
//  A tela existe porque comprar é um LAÇO — olhar preço, conferir bolsa,
//  conferir peso, comprar, repetir — e no chat cada volta desse laço custa
//  uma ida à LLM. Também é o único lugar onde dá para ver ouro, peso e
//  estoque ao mesmo tempo, que é o que torna a compra uma escolha.
// ═══════════════════════════════════════════════════════════════════
(function () {
  'use strict';

  let _open   = false;
  let _busy   = false;
  let _last   = {};
  let _loja   = '';      // chave da loja aberta na tela
  let _quem   = '';      // comprador selecionado
  let _aba    = 'comprar';
  let _filtro = 'tudo';  // aba da prateleira (só em Comprar)
  let _item   = '';      // item aberto no painel
  let _qtd    = 1;

  const esc = (s) => (window.escapeHtml ? window.escapeHtml(s) : String(s == null ? '' : s));

  // ---- Memória de "já abriu nesta visita" --------------------------------
  // A tela abre sozinha UMA vez por visita a um local: recarregar a página
  // parado na forja não reabre, mas sair da cidade e voltar reabre. Antes isso
  // vivia numa variável, e um F5 bastava para a loja pular na cara de novo.
  //
  // Fica no localStorage, por campanha. É conveniência de quem está jogando
  // neste navegador, não estado do mundo — não precisa ir ao servidor.
  function campanhaAtual() {
    try { return (JSON.parse(localStorage.getItem('rpg_session') || '{}').campaign) || ''; }
    catch (_) { return ''; }
  }
  const CHAVE_MEMORIA = () => `rpg_telas::${campanhaAtual()}::loja_visita`;
  function visitaVista() {
    try { return localStorage.getItem(CHAVE_MEMORIA()) || ''; } catch (_) { return ''; }
  }
  function marcarVisita(local) {
    try {
      if (local) localStorage.setItem(CHAVE_MEMORIA(), local);
      else localStorage.removeItem(CHAVE_MEMORIA());
    } catch (_) { /* sem storage, a tela só perde a memória entre recargas */ }
  }

  // Número do último negócio registrado quando a visita começou. Ao encerrar,
  // o motor resume só o que veio depois dele — ou diz que nada foi negociado.
  // Sobrevive a fechar no ✕ e reabrir pela pílula (é a mesma visita) e a
  // recarregar a página; some ao encerrar ou ao sair do local.
  const CHAVE_DESDE = () => `rpg_telas::${campanhaAtual()}::loja_desde`;
  let _desde = null;          // cópia em memória, para quando não há storage
  function desdeDaVisita() {
    try {
      const v = localStorage.getItem(CHAVE_DESDE());
      if (v !== null) return parseInt(v, 10) || 0;
    } catch (_) { /* cai na cópia em memória */ }
    return _desde;
  }
  function marcarDesde(seq) {
    _desde = seq;
    try {
      if (seq === null) localStorage.removeItem(CHAVE_DESDE());
      else localStorage.setItem(CHAVE_DESDE(), String(seq));
    } catch (_) { /* sem storage, vale a cópia em memória */ }
  }

  // Nenhuma tela abre sozinha por cima de outra. A fila em game.js já roda
  // combate → nível → grimório → descanso → loja nessa ordem; esta checagem é o que faz
  // a loja ESPERAR em vez de se empilhar sobre as outras.
  const OUTRAS_TELAS = ['combat-on', 'levelup-on', 'rest-on', 'grimoire-on', 'inventory-on',
                        'loot-on', 'local-on', 'pessoa-on', 'heroi-on', 'missoes-on', 'mapa-on', 'grupo-on', 'diario-on', 'elenco-on', 'relacoes-on', 'mundo-on'];
  const outraTelaAberta = () => OUTRAS_TELAS.some(c => document.body.classList.contains(c));

  // ---- DOM ---------------------------------------------------------
  function ensureDom() {
    if (document.getElementById('shop-overlay')) return;
    const o = document.createElement('div');
    o.id = 'shop-overlay';
    o.className = 'hidden';
    o.innerHTML = `
      <div id="shp-frame">
        <header class="shp-header">
          <button class="shp-close" onclick="window.Shop._close()"
                  aria-label="Fechar a loja"
                  title="Fechar — a loja continua aberta e pode ser revisitada">✕</button>
          <h1 class="shp-title" data-lugar="balanca"><b id="shp-titulo">O Balcão</b>
            <span id="shp-nome">—</span></h1>
          <div id="shp-lojas" class="shp-lojas"></div>
        </header>

        <aside class="shp-esq">
          <h2 id="shp-quem-titulo" class="sb-rotulo">Quem compra</h2>
          <div id="shp-bolsa" class="shp-bolsa"></div>
          <div class="shp-trato">
            <button id="shp-pechinchar" class="shp-pechinchar"
                    onclick="window.Shop._pechinchar()">Pechinchar</button>
            <div id="shp-trato-nota" class="shp-trato-nota"></div>
            <div id="shp-atitude" class="shp-atitude hidden"></div>
          </div>
          <div id="shp-lojista" class="shp-lojista hidden"></div>
        </aside>

        <section class="shp-meio">
          <div class="shp-abas" role="tablist">
            <button id="shp-aba-comprar" class="shp-aba" role="tab"
                    onclick="window.Shop._aba('comprar')">Comprar</button>
            <button id="shp-aba-vender" class="shp-aba" role="tab"
                    onclick="window.Shop._aba('vender')">Vender</button>
            <span id="shp-conta" class="shp-conta"></span>
          </div>
          <div id="shp-filtros" class="shp-filtros"></div>
          <div id="shp-lista" class="shp-lista"></div>
        </section>

        <aside id="shp-painel" class="shp-painel" aria-live="polite"></aside>

        <div class="shp-rodape">
          <div id="shp-msg" class="shp-msg"></div>
          <button class="shp-sair" onclick="window.Shop._sair()">
            Encerrar as compras
          </button>
        </div>
      </div>`;
    document.body.appendChild(o);

    if (!document.getElementById('shp-reopen')) {
      const pill = document.createElement('button');
      pill.id = 'shp-reopen';
      pill.className = 'hidden';
      pill.onclick = () => window.Shop._reabrir();
      (document.getElementById('neste-lugar') || document.body).appendChild(pill);
    }
  }

  // ---- Rede --------------------------------------------------------
  async function api(path, opts) {
    const f = (window.authFetch || fetch);
    const r = await f(`${window.API || ''}${path}`, opts || {});
    return r.json();
  }
  function getState() {
    const q = new URLSearchParams();
    if (_loja) q.set('loja', _loja);
    if (_quem) q.set('comprador', _quem);
    const s = q.toString();
    return api('/api/shop/state' + (s ? '?' + s : ''));
  }
  function doAction(p) {
    return api('/api/shop/action', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(p),
    });
  }

  // ---- Render ------------------------------------------------------
  // `dono` marca cada moeda para contar quando muda (utils.js, animarNumeros).
  function moedas(c, dono = '') {
    const b = (k, v) => `<b${dono ? ` data-num="${esc(dono)}:${k}"` : ''}>${v}</b>`;
    const p = [];
    if (c.platina) p.push(`${b('platina', c.platina)} pl`);
    if (c.ouro)  p.push(`${b('ouro', c.ouro)} po`);
    if (c.electro) p.push(`${b('electro', c.electro)} pe`);
    if (c.prata) p.push(`${b('prata', c.prata)} pp`);
    if (c.cobre) p.push(`${b('cobre', c.cobre)} pc`);
    return p.length ? p.join(' · ') : `${b('ouro', 0)} po`;
  }

  const ROTULO_DA_CARGA = { muito_sobrecarregado: 'muito sobrecarregado', imovel: 'imóvel' };
  const rotuloDaCarga = (e) => ROTULO_DA_CARGA[e] || String(e || '');
  const classeDaCarga = (e) => (e === 'imovel' ? ' shp-carga-imovel'
                              : (/sobrecarregado/.test(e || '') ? ' shp-carga-cheia' : ''));
  const pctDaCarga = (kg, cap) => (cap > 0 ? Math.max(0, Math.min(100, (kg / cap) * 100)) : 0);
  const numero = (n) => String(Math.round(n * 100) / 100).replace('.', ',');
  const moeda = '<i class="shp-moeda" aria-hidden="true"></i>';
  const aspas = (s) => esc(s).replace(/'/g, "\\'");

  // As faixas são as do motor (carga_leve, carga_pesada, capacidade).
  function estadoCom(c, kg) {
    if (Math.abs(kg - c.carga) < 0.005) return c.estado_carga;
    if (kg > c.capacidade) return 'imovel';
    if (kg > c.carga_pesada) return 'muito_sobrecarregado';
    return kg > c.carga_leve ? 'sobrecarregado' : 'livre';
  }
  function trilho(c, kg, id = '') {
    return `<span class="shp-carga-barra">
        <span class="shp-carga-fill${classeDaCarga(estadoCom(c, kg))}"${id ? ` data-barra="${esc(id)}"` : ''} style="width:${pctDaCarga(kg, c.capacidade)}%"></span>
        <span class="shp-carga-meio" style="left:33.3%"
             title="1/3 da capacidade (${c.carga_leve} kg): acima daqui, -3 m"></span>
        <span class="shp-carga-meio" style="left:66.7%"
             title="2/3 da capacidade (${c.carga_pesada} kg): acima daqui, -6 m e desvantagem"></span>
      </span>`;
  }

  // Um cartão por pessoa do grupo: as moedas e o peso de cada uma, lado a
  // lado, dizem quem deve comprar. Só o de quem compra leva as marcas que
  // animam.
  function bolsa(snap) {
    const c = snap.comprador;
    const el = document.getElementById('shp-bolsa');
    document.getElementById('shp-quem-titulo').textContent = _aba === 'vender' ? 'Quem vende' : 'Quem compra';
    if (!c) { el.innerHTML = '<span class="shp-vazio">Nenhum personagem no grupo.</span>'; return; }
    window.Mesa.grupo(snap.grupo || []);
    const todos = (snap.bolsas && snap.bolsas.length) ? snap.bolsas : [c];
    el.classList.toggle('cheia', todos.length > 3);
    el.innerHTML = todos.map(p => {
      const eu = p.nome === c.nome;
      const id = eu ? `shp:${p.nome}` : '';
      return `<button type="button" class="shp-quem${eu ? ' shp-quem-on' : ''}" aria-pressed="${eu}"
                data-nome="${esc(p.nome)}" onclick="window.Shop._quem(this.dataset.nome)">
          ${window.Mesa.rosto(p.nome)}
          <span class="shp-quem-nome">${esc(p.nome)}</span>
          <span class="shp-quem-marca">${_aba === 'vender' ? 'vendendo' : 'comprando'}</span>
          <span class="${eu ? 'shp-bolsa-moedas' : 'shp-moedas'}">${moedas(p, id)}</span>
          <span class="shp-carga">
            <span class="shp-carga-topo"><span>Carga</span>
              <span class="${eu ? 'shp-carga-num' : ''}"><span${id ? ` data-num="${esc(id)}:kg"` : ''}>${p.carga}</span> / ${p.capacidade} kg · <em class="shp-estado${classeDaCarga(p.estado_carga)}">${esc(rotuloDaCarga(p.estado_carga))}</em></span>
            </span>
            ${trilho(p, p.carga, id ? `${id}:carga` : '')}
          </span>
        </button>`;
    }).join('');
    window.Mesa.mostrarEscolhido(el);
    // Comprar e vender: as moedas contam, a carga desliza.
    if (window.animarNumeros) window.animarNumeros(el);
  }

  const FILTROS = [['tudo', 'Tudo'], ['corpo', 'Corpo a corpo'], ['distancia', 'À distância'],
                   ['armaduras', 'Armaduras'], ['municao', 'Munição'], ['pocoes', 'Poções'],
                   ['magicos', 'Mágicos'], ['outros', 'Outros']];
  const doFiltro = (i, f) => f === 'tudo' || (i.ficha || {}).grupo === f
                             || (f === 'magicos' && (i.ficha || {}).magico);

  function filtros(itens) {
    const el = document.getElementById('shp-filtros');
    const tem = FILTROS.filter(([id]) => id === 'tudo' || itens.some(i => doFiltro(i, id)));
    // Com um grupo só, escolher não escolhe nada.
    const mostra = _aba === 'comprar' && tem.length > 2;
    if (!mostra || !tem.some(([id]) => id === _filtro)) _filtro = 'tudo';
    el.classList.toggle('hidden', !mostra);
    el.innerHTML = !mostra ? '' : tem.map(([id, nome]) =>
      `<button type="button" class="shp-filtro${id === _filtro ? ' on' : ''}" aria-pressed="${id === _filtro}"
               onclick="window.Shop._filtrar('${id}')">${nome}</button>`).join('');
  }

  const numeros = (i) => [(i.ficha || {}).dano || (i.ficha || {}).defesa, `${numero(i.peso)} kg`]
    .filter(Boolean).join(' · ');
  const selos = (i) => ((i.ficha || {}).propriedades || []).slice(0, 3)
    .map(p => `<span class="shp-selo">${esc(p.replace(/ \(.*/, ''))}</span>`).join('')
    + (i.custom ? '<span class="shp-selo shp-selo-custom" title="Fora do SRD: item próprio da campanha">próprio da campanha</span>' : '');
  const faltam = (i, c) => Math.max(0, i.preco_pc - ((c || {}).bolsa_em_cobre || 0));
  // "faltam 4 po 4 pp", na mesma escrita do motor (_fmt_pc).
  function emMoedas(pc) {
    const po = Math.floor(pc / 100), pp = Math.floor((pc % 100) / 10), r = pc % 10;
    return [po ? `${po} po` : '', pp ? `${pp} pp` : '', r ? `${r} pc` : ''].filter(Boolean).join(' ') || '0 pc';
  }

  function cartao(i, dados) {
    const on = i.nome === _item;
    const f = i.ficha || {};
    return `
      <div class="shp-item${dados.classe || ''}${on ? ' shp-item-on' : ''}${f.magico ? ' shp-item-magico' : ''}"
           data-item="${esc(i.nome)}" onclick="window.Shop._escolher(this.dataset.item)">
        <div class="shp-item-cabeca">
          <span class="shp-item-icone">${window.Mesa.icone(window.Mesa.doItem(i.nome, f.tipo), 24)}</span>
          <span class="shp-item-nome" role="button" tabindex="0" aria-pressed="${on}"
                onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();window.Shop._escolher(this.closest('.shp-item').dataset.item)}">${esc(i.nome)}</span>
        </div>
        <div class="shp-peso">${esc(dados.numeros)}</div>
        <div class="shp-selos">${selos(i)}</div>
        ${i.descricao ? `<div class="shp-desc">${esc(i.descricao)}</div>` : ''}
        <div class="shp-item-linha">
          <span class="shp-preco">${moeda}${dados.preco}</span>
          <span class="shp-resta">${esc(dados.resta)}</span>
          ${dados.botao}
        </div>
      </div>`;
  }

  function cartaoCompra(i, c) {
    const caro = c ? (c.bolsa_em_cobre < i.preco_pc) : true;
    return cartao(i, {
      classe: caro ? ' shp-item-caro' : '',
      numeros: numeros(i),
      preco: `${esc(i.preco_texto)}${i.tabela_pc && i.tabela_pc !== i.preco_pc
        ? ` <small title="Tabela ${esc(i.tabela_texto)}: o resto é a relação com o lojista">de ${esc(i.tabela_texto)}</small>` : ''}`,
      resta: caro ? `faltam ${emMoedas(faltam(i, c))}` : (i.ilimitado ? '' : `restam ${i.qtd}`),
      botao: `<button class="shp-btn" ${caro ? 'disabled' : ''}
                  title="${caro ? 'Dinheiro insuficiente' : 'Comprar 1'}"
                  onclick="event.stopPropagation();window.Shop._comprar('${aspas(i.nome)}', 1)">Comprar</button>`,
    });
  }

  function semDinheiro(i, snap) {
    const cofre = snap && snap.bolsa_loja_pc;
    return cofre !== null && cofre !== undefined && i.ganho_pc > cofre;
  }

  function cartaoVenda(i, snap) {
    const sobra = i.qtd - (i.no_corpo || 0);
    const sem = semDinheiro(i, snap);
    return cartao(i, {
      classe: sem ? ' shp-item-caro' : '',
      numeros: `${numero(i.peso)} kg${i.qtd > 1 ? ' cada' : ''} · tabela ${i.tabela_texto}`,
      preco: `+${esc(i.ganho_texto)}`,
      resta: i.tesouro ? 'tesouro' : (sobra <= 0 ? 'em uso' : (i.no_corpo ? `${sobra} sobrando` : `você tem ${i.qtd}`)),
      botao: `<button class="shp-btn shp-btn-vender" ${sem ? 'disabled' : ''}
                  title="${sem ? 'O lojista não tem dinheiro para pagar isso' : 'Vender 1'}"
                  onclick="event.stopPropagation();window.Shop._vender('${aspas(i.nome)}', 1)">Vender</button>`,
    });
  }

  // O que a aba mostra agora, na ordem em que aparece.
  const noCorpo = (i) => i.qtd <= (i.no_corpo || 0);
  function visiveis(snap) {
    if (_aba === 'comprar') return (snap.estoque || []).filter(i => doFiltro(i, _filtro));
    const inv = snap.inventario || [];
    return [...inv.filter(i => !noCorpo(i)), ...inv.filter(noCorpo)];
  }
  const quantos = (n, resto) => (n ? `${n} ${n === 1 ? 'item' : 'itens'} ${resto}` : '');

  function lista(snap) {
    const el = document.getElementById('shp-lista');
    const c  = snap.comprador;
    const conta = document.getElementById('shp-conta');
    filtros(snap.estoque || []);
    const itens = visiveis(snap);
    if (!itens.some(i => i.nome === _item)) {
      const podeSer = itens.find(i => _aba === 'vender' || !c || c.bolsa_em_cobre >= i.preco_pc);
      _item = (podeSer || itens[0] || {}).nome || '';
      _qtd = 1;
    }
    const topo = el.scrollTop;

    if (_aba === 'comprar') {
      conta.textContent = quantos((snap.estoque || []).length, 'na prateleira');
      el.innerHTML = itens.length
        ? `<div class="shp-grade">${itens.map(i => cartaoCompra(i, c)).join('')}</div>`
        : '<div class="shp-vazio">A prateleira está vazia.</div>';
    } else {
      conta.textContent = quantos(itens.length, `que ${snap.dono || 'o lojista'} compraria`);
      const parte = (titulo, nota, l) => (l.length
        ? `<h3 class="shp-parte"><span class="sb-rotulo">${titulo}</span> ${nota}</h3>
           <div class="shp-grade">${l.map(i => cartaoVenda(i, snap)).join('')}</div>` : '');
      el.innerHTML = itens.length
        ? parte('Sobrando', 'Dá para vender sem tirar nada do corpo.', itens.filter(i => !noCorpo(i)))
          + parte('No corpo', 'Vender tira do corpo: a defesa ou a arma vai junto.', itens.filter(noCorpo))
        : `<div class="shp-vazio">Nada aqui tem preço de tabela.<br>
             <small>A loja só compra o que sabe avaliar: peça ao mestre para
             pôr o item à venda com um preço.</small></div>`;
    }
    el.scrollTop = topo;
  }

  // O lojista: quanto ele tem para pagar e o que não sabe avaliar.
  function lojista(snap) {
    const el = document.getElementById('shp-lojista');
    const sem = snap.sem_avaliacao || [];
    const linhas = [];
    if (snap.bolsa_loja_texto) {
      linhas.push(`<p class="shp-cofre"><i class="shp-moeda shp-moeda-g" aria-hidden="true"></i>
        <span>${esc(snap.dono || 'O lojista')} tem <b>${esc(snap.bolsa_loja_texto)}</b> para comprar${_aba === 'comprar' ? ' o que vocês venderem' : ''}.</span></p>`);
    }
    if (_aba === 'vender') {
      linhas.push('<p>A loja paga metade da tabela. Gema, obra de arte e mercadoria valem o preço cheio.</p>');
      if (sem.length) {
        linhas.push(`<p><b>Sem preço aqui:</b> ${esc(sem.slice(0, 6).join(', '))}${sem.length > 6 ? ` e mais ${sem.length - 6}` : ''}. Para vender, combine um valor com o mestre.</p>`);
      }
    }
    el.innerHTML = linhas.join('');
    el.classList.toggle('hidden', !linhas.length);
  }

  // O painel do item aberto: o que ele é, o que faz com a carga e o que sobra
  // na bolsa. Some no celular, onde cada cartão tem o próprio botão.
  function painel(snap) {
    const el = document.getElementById('shp-painel');
    const c = snap.comprador;
    const i = visiveis(snap).find(x => x.nome === _item);
    el.classList.toggle('shp-painel-vazio', !i || !c);
    if (!i || !c) { el.innerHTML = '<p>Escolha um item para ver de perto.</p>'; return; }

    const f = i.ficha || {};
    const compra = _aba === 'comprar';
    const unit = Math.max(1, compra ? i.preco_pc : i.ganho_pc);
    const cofre = snap.bolsa_loja_pc;
    let max = compra ? Math.min(i.qtd, Math.floor(c.bolsa_em_cobre / unit)) : i.qtd;
    if (!compra && cofre !== null && cofre !== undefined) max = Math.min(max, Math.floor(cofre / unit));
    const pode = max >= 1;
    _qtd = Math.max(1, Math.min(_qtd, Math.max(1, max)));

    const kg = Math.max(0, c.carga + (compra ? 1 : -1) * i.peso * _qtd);
    const depois = estadoCom(c, kg);
    const ruim = depois !== 'livre';
    const frase = `${c.estado_carga === depois ? 'Continua' : `${c.nome} passa a`.replace(/ a$/, ' a ficar')} ${rotuloDaCarga(depois)}.`;
    const total = c.bolsa_em_cobre + (compra ? -1 : 1) * unit * _qtd;
    const par = (k, v, cls = '') => (v ? `<dt>${k}</dt><dd class="${cls}">${esc(v)}</dd>` : '');
    const props = f.propriedades || [];
    const tipo = compra
      ? (f.tipo || (i.custom ? 'próprio da campanha' : ''))
      : `${c.nome} tem ${i.qtd}${i.no_corpo ? `, ${i.no_corpo} em uso` : ''}`;
    const nota = pode
      ? `Depois da ${compra ? 'compra' : 'venda'}, ${esc(c.nome)} fica com <b>${emMoedas(total)}</b>.`
      : (compra ? `Faltam <b>${emMoedas(faltam(i, c))}</b> para ${esc(c.nome)} levar.`
                : `${esc(snap.dono || 'O lojista')} não tem dinheiro para pagar isso.`);

    el.innerHTML = `
      <span class="shp-painel-disco">${window.Mesa.icone(window.Mesa.doItem(i.nome, f.tipo), 42)}</span>
      <h2 class="shp-painel-nome">${esc(i.nome)}</h2>
      <p class="shp-painel-tipo">${esc(tipo)}</p>
      <div class="shp-painel-miolo">
        <dl class="shp-dados">
          ${par('Dano', f.dano, 'forte')}${par('Defesa', f.defesa, 'forte')}${par('Alcance', f.alcance)}
          ${par(props.length > 1 ? 'Propriedades' : 'Propriedade', props.join(', '))}
          ${par('Peso', `${numero(i.peso)} kg`)}
          ${compra ? par('Na prateleira', i.ilimitado ? 'à vontade' : `restam ${i.qtd}`) : ''}
          ${!compra || i.tabela_pc !== i.preco_pc ? par('Tabela', i.tabela_texto) : ''}
          ${compra ? '' : par('A loja paga', i.ganho_texto, 'ganho')}
        </dl>
        ${i.descricao ? `<p class="shp-painel-desc">${esc(i.descricao)}</p>` : ''}
        ${max > 1 ? `<div class="shp-quantas"><span>Quantas</span>
          <button type="button" aria-label="Uma a menos" ${_qtd <= 1 ? 'disabled' : ''} onclick="window.Shop._quantas(-1)">−</button>
          <b>${_qtd}</b>
          <button type="button" aria-label="Uma a mais" ${_qtd >= max ? 'disabled' : ''} onclick="window.Shop._quantas(1)">+</button></div>` : ''}
        <div class="shp-previa">
          <span class="shp-carga-topo"><span>Carga de ${esc(c.nome)}</span><b>${numero(c.carga)} → ${numero(kg)} kg</b></span>
          ${trilho(c, kg)}
          <p class="${ruim ? 'ruim' : 'bom'}">${esc(frase)}</p>
        </div>
        <p class="shp-depois">${nota}</p>
      </div>
      <button type="button" class="shp-painel-btn" ${pode ? '' : 'disabled'}
              onclick="window.Shop._${compra ? 'comprar' : 'vender'}('${aspas(i.nome)}', ${_qtd})">${compra ? 'Comprar' : 'Vender'} por ${emMoedas(unit * _qtd)}</button>`;
  }

  function render(snap) {
    _last = snap || {};
    ensureDom();

    const loja = _last.loja || {};
    const dono = _last.dono || '';
    // "O Balcão do Torbin" quando o nome da loja já diz "do Torbin".
    const nomeLoja = loja.nome || '';
    const de = ['do', 'da', 'de'].find(x => dono && nomeLoja.toLowerCase().includes(` ${x} ${dono.toLowerCase()}`));
    document.getElementById('shp-titulo').textContent = de ? `O Balcão ${de} ${dono}` : 'O Balcão';
    document.getElementById('shp-nome').textContent = [nomeLoja, loja.local].filter(Boolean).join(' · ');
    document.querySelector('#shp-frame .shp-title').dataset.lugar = window.Mesa.doLugar(nomeLoja);

    // Por que o preço não é o da tabela. Sem isto, o desconto (ou o ágio)
    // parecia erro do motor.
    const at = _last.atitude;
    const aviso = document.getElementById('shp-atitude');
    if (aviso) {
      aviso.textContent = at
        ? `${at.dono} está ${at.rotulo} com o grupo: ${at.pct > 0 ? '+' : ''}${at.pct}% no preço.`
        : '';
      aviso.classList.toggle('hidden', !at);
      aviso.classList.toggle('shp-atitude-cara', !!at && at.pct > 0);
    }

    // Mais de uma loja neste local: seletor. Sem ele a segunda loja da cidade
    // era inalcançável pela tela.
    const aqui = _last.lojas_aqui || [];
    document.getElementById('shp-lojas').innerHTML = aqui.length > 1
      ? `<select class="shp-loja-sel" aria-label="Loja"
                 onchange="window.Shop._trocarLoja(this.value)">`
        + aqui.map(l => `<option value="${esc(l.chave)}" ${l.chave === loja.chave ? 'selected' : ''}>`
                       + `${esc(l.nome)}</option>`).join('')
        + `</select>`
      : '';

    // Pechincha: uma por visita ao local. Feita, o botão vira o resultado.
    const pech = _last.pechincha;
    const btn = document.getElementById('shp-pechinchar');
    if (btn) {
      const quem = (_last.comprador || {}).nome || '';
      btn.disabled = !!pech || !quem || !loja.nome;
      btn.textContent = pech
        ? (pech.pct < 0 ? `Desconto de ${Math.abs(pech.pct)}% nesta visita`
           : (pech.pct > 0 ? `O lojista se ofendeu: +${pech.pct}%` : 'O lojista não cedeu'))
        : 'Pechinchar';
      btn.title = pech
        ? 'Só uma pechincha por visita ao local'
        : (quem ? `${quem} tenta um desconto num teste de Persuasão` : '');
      document.getElementById('shp-trato-nota').textContent = pech
        ? 'Só uma pechincha por visita ao local.'
        : (quem ? `${quem} tenta um desconto num teste de Persuasão. Uma vez por visita.` : '');
    }

    document.getElementById('shp-aba-comprar')
      .classList.toggle('shp-aba-on', _aba === 'comprar');
    document.getElementById('shp-aba-vender')
      .classList.toggle('shp-aba-on', _aba === 'vender');

    bolsa(_last);
    lista(_last);
    lojista(_last);
    painel(_last);
  }

  // ---- Sincronia ---------------------------------------------------
  async function sync() {
    try {
      let snap = await getState();
      if (!snap) return;

      // A loja escolhida no seletor pertence ao local ANTERIOR: esquece e
      // pergunta de novo, senão a tela abriria mostrando a forja da outra
      // cidade.
      const aqui = snap.lojas_aqui || [];
      if (_loja && !aqui.some(l => l.chave === _loja)) {
        _loja = '';
        snap = await getState();
        if (!snap) return;
      }

      if (!snap.loja_aqui) {
        // Saiu do local: a próxima chegada é uma visita nova.
        if (visitaVista()) marcarVisita('');
        marcarDesde(null);
      } else if (snap.local_chave && snap.local_chave !== visitaVista()
                 && (snap.filhos_chaves || []).includes(visitaVista())) {
        // Voltou de dentro da loja para a rua da cidade: é a mesma visita.
        // Troca a marca para a cidade sem reabrir — entrar de novo numa loja
        // daqui é que é chegada nova.
        marcarVisita(snap.local_chave);
      } else if (snap.local_chave && snap.local_chave !== visitaVista()
                 && !_open && !outraTelaAberta()) {
        // Abre SOZINHA na chegada. Loja é estado que persiste; o gatilho é a
        // VISITA a um local que tem loja, uma vez. Se outra tela estiver
        // aberta, NÃO marca a visita — a fila tenta de novo quando ela fechar.
        marcarVisita(snap.local_chave);
        abrir();
        atualizarPilula(snap);
        return;
      }

      atualizarPilula(snap);
      if (_open) render(snap); else _last = snap;
    } catch (_) { /* a tela de loja nunca derruba o turno */ }
  }

  function atualizarPilula(snap) {
    const pill = document.getElementById('shp-reopen');
    if (!pill) return;
    const loja = (snap.loja || {});
    const aqui = snap.lojas_aqui || [];
    if (snap.loja_aqui && loja.nome && !_open) {
      pill.textContent = aqui.length > 1
        ? `${aqui.length} lojas em ${snap.local_atual || loja.local}`
        : `Loja: ${loja.nome}`;
      pill.classList.remove('hidden');
    } else {
      pill.classList.add('hidden');
    }
  }

  // ---- Abrir / fechar ----------------------------------------------
  function abrir() {
    ensureDom();
    document.getElementById('shop-overlay').classList.remove('hidden');
    document.body.classList.add('shop-on');
    const pill = document.getElementById('shp-reopen');
    if (pill) pill.classList.add('hidden');
    _open = true;
    getState().then(snap => {
      if (snap && desdeDaVisita() === null) marcarDesde(snap.negocios_seq || 0);
      render(snap);
    }).catch(() => {});
  }

  function fechar() {
    const el = document.getElementById('shop-overlay');
    if (el) el.classList.add('hidden');
    document.body.classList.remove('shop-on');
    _open = false;
    atualizarPilula(_last || {});
    // Avisa a fila: se alguma tela esperava esta fechar, é a vez dela.
    window.dispatchEvent(new Event('rpg:tela-fechou'));
  }

  function mensagem(txt, ok) {
    const el = document.getElementById('shp-msg');
    if (!el) return;
    el.textContent = txt || '';
    el.classList.toggle('shp-msg-erro', !ok);
  }

  // ---- Ações --------------------------------------------------------
  async function agir(action, item, qtd) {
    if (_busy) return;
    const c = (_last.comprador || {});
    const loja = (_last.loja || {});
    if (!c.nome || !loja.nome) return;

    _busy = true;
    try {
      const res = await doAction({
        action, shop: loja.nome, char: c.nome, item, quantity: qtd,
      });
      _busy = false;
      if (res) {
        const linhas = String(res.message || '').replace(/\*\*/g, '').split('\n');
        mensagem(action === 'pechinchar'
                   ? linhas.map(l => l.trim()).filter(Boolean).join(' — ')
                   : linhas[0],
                 res.ok !== false);
        if (res.snapshot) render(res.snapshot);
        if (window.Anim && res.ok !== false) {
          if (action !== 'pechinchar') window.Anim.negocio(action === 'buy');
          else if (_last.pechincha) window.Anim.pechinchou(_last.pechincha.pct);
        }
      }
    } catch (_) {
      _busy = false;
      mensagem('Falha de conexão com a loja.', false);
    }
  }

  // Encerrar manda o resumo para a LLM narrar a cena da compra — o mesmo
  // desenho do recap de combate: a tela resolve os números, a narração
  // continua sendo da IA.
  // O texto vem do motor (shop_recap_payload), com o que foi de fato comprado
  // e vendido nesta visita. Antes era sempre "terminou de negociar", e o
  // mestre narrava compras que não aconteceram.
  async function sair() {
    const loja = (_last.loja || {}).nome || '';
    const desde = desdeDaVisita();
    fechar();
    marcarDesde(null);
    let txt = '';
    try {
      // Sem marcador nenhum (não deveria acontecer: abrir() sempre marca),
      // resume desde o começo em vez de afirmar que nada foi comprado.
      const r = await api(`/api/shop/recap?desde=${desde === null ? 0 : desde}`
                          + `&loja=${encodeURIComponent(loja)}`);
      txt = (r && r.text) || '';
    } catch (_) { /* sem o resumo, não se manda nada que possa inventar compra */ }
    if (!txt) return;
    try {
      if (typeof window.sendToAgent === 'function') await window.sendToAgent(txt, true, 'tela');
    } catch (_) { /* fechar a tela já é o essencial */ }
  }

  // ---- API pública ---------------------------------------------------
  window.Shop = {
    sync,
    _abrir: abrir,
    _close: fechar,
    _reabrir: abrir,
    _sair: sair,
    _aba: (a) => { _aba = a; _item = ''; document.getElementById('shp-lista').scrollTop = 0; render(_last); },
    _filtrar: (f) => { _filtro = f; document.getElementById('shp-lista').scrollTop = 0; render(_last); },
    _escolher: (n) => { if (n !== _item) _qtd = 1; _item = n; lista(_last); painel(_last); },
    _quantas: (d) => { _qtd += d; painel(_last); },
    _trocarLoja: (chave) => { _loja = chave; getState().then(render).catch(() => {}); },
    _quem: (n) => { _quem = n; getState().then(render).catch(() => {}); },
    // Pechinchar não é sobre um item: é a conversa com o lojista. A rolagem
    // e a regra são do motor; aqui só o clique.
    _pechinchar: () => agir('pechinchar', '', 1),
    _comprar: (item, q) => agir('buy', item, q),
    _vender:  (item, q) => agir('sell', item, q),
  };

  // Só monta o DOM. Quem chama sync() é a fila de telas do game.js, na ordem
  // combate → nível → loja: um sync() próprio aqui corria em paralelo com o
  // da tela de nível e as duas podiam abrir juntas no carregamento.
  document.addEventListener('DOMContentLoaded', () => { ensureDom(); });
})();
