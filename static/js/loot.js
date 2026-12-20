// ═══════════════════════════════════════════════════════════════════
//  loot.js — Tela de saque ("O Espólio")
//
//  REGRA DE OURO, a mesma das outras telas: nenhuma regra de jogo mora aqui.
//  O que caiu, quanto pesa, a carga prevista de cada um, como as moedas se
//  dividem: tudo vem do motor (rpg/saque.py via /api/loot/*).
//
//  A tela existe porque o peso só faz o saque virar escolha se quem escolhe
//  é o jogador: levar a cota de malha deixa o guerreiro sobrecarregado na
//  próxima luta. Antes, o mestre punha tudo direto na ficha de alguém.
//
//  Quem ABRE o saque é o mestre (offer_loot), como no descanso. A tela abre
//  sozinha pela fila; fechada no ✕, vira pílula. Concluir põe os itens nos
//  inventários e manda [SAQUE RESOLVIDO NA TELA] ao mestre.
// ═══════════════════════════════════════════════════════════════════
(function () {
  'use strict';

  let _open = false;
  let _busy = false;
  let _last = {};
  let _quantos = {};   // quantas unidades de cada pilha vão no próximo toque
  let _tocado = null;  // o botão que pediu a ação, para ele mostrar a espera

  const esc = (s) => (window.escapeHtml ? window.escapeHtml(s) : String(s == null ? '' : s));
  const q = (id) => document.getElementById(id);
  const aspas = (s) => esc(s).replace(/'/g, "\\'");

  // ---- Memória de "já abri por este saque" -----------------------------
  function campanhaAtual() {
    try { return (JSON.parse(localStorage.getItem('rpg_session') || '{}').campaign) || ''; }
    catch (_) { return ''; }
  }
  const CHAVE_MEMORIA = () => `rpg_telas::${campanhaAtual()}::saque_visto`;
  function idVisto() {
    try { return localStorage.getItem(CHAVE_MEMORIA()) || ''; } catch (_) { return ''; }
  }
  function marcarVisto(id) {
    try { localStorage.setItem(CHAVE_MEMORIA(), String(id)); } catch (_) { /* sem storage */ }
  }

  // Nenhuma tela abre sozinha por cima de outra.
  const OUTRAS_TELAS = ['combat-on', 'levelup-on', 'grimoire-on', 'rest-on', 'shop-on',
                        'inventory-on', 'local-on', 'pessoa-on', 'heroi-on', 'missoes-on', 'mapa-on', 'grupo-on', 'diario-on', 'elenco-on', 'relacoes-on', 'mundo-on'];
  const outraTelaAberta = () => OUTRAS_TELAS.some(c => document.body.classList.contains(c));

  // ---- DOM ---------------------------------------------------------
  function ensureDom() {
    if (q('loot-overlay')) return;
    const o = document.createElement('div');
    o.id = 'loot-overlay';
    o.className = 'hidden';
    o.innerHTML = `
      <div id="lot-frame" role="dialog" aria-modal="true" aria-labelledby="lot-titulo">
        <header class="lot-header">
          <button class="lot-close" onclick="window.Loot._close()"
                  aria-label="Fechar" title="Fechar — o saque continua no chão">✕</button>
          <h1 class="lot-title" id="lot-titulo">O Espólio <span id="lot-origem"></span></h1>
          <div id="lot-sub" class="lot-sub"></div>
        </header>

        <div class="lot-corpo">
          <section class="lot-chao" aria-label="No chão">
            <h2 class="lot-secao lcl-secao">No chão</h2>
            <div id="lot-lote" class="lot-lote hidden"></div>
            <div id="lot-itens" class="lot-itens"></div>
            <div id="lot-moedas" class="lot-moedas"></div>
          </section>
          <section class="lot-grupo" aria-label="Quem leva">
            <h2 class="lot-secao lcl-secao">Quem leva</h2>
            <div id="lot-cartoes" class="lot-cartoes"></div>
          </section>
        </div>

        <div class="lot-rodape">
          <div id="lot-msg" class="lot-msg" aria-live="polite"></div>
          <button id="lot-deixar" class="lot-deixar"
                  onclick="window.Loot._deixar()">Deixar tudo para trás</button>
          <button id="lot-concluir" class="lot-concluir"
                  onclick="window.Loot._concluir()">Concluir divisão</button>
        </div>
      </div>`;
    document.body.appendChild(o);
    o.addEventListener('click', (ev) => { _tocado = ev.target.closest('button'); }, true);

    if (!q('lot-reopen')) {
      const pill = document.createElement('button');
      pill.id = 'lot-reopen';
      pill.className = 'hidden';
      pill.textContent = 'Saque para dividir';
      pill.onclick = () => window.Loot._abrir();
      (document.getElementById('neste-lugar') || document.body).appendChild(pill);
    }
  }

  // ---- Rede --------------------------------------------------------
  async function api(path, opts) {
    const f = (window.authFetch || fetch);
    const r = await f(`${window.API || ''}${path}`, opts || {});
    return r.json();
  }
  const getState = () => api('/api/loot/state');
  function doAction(p) {
    return api('/api/loot/action', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(p),
    });
  }

  // ---- Render ------------------------------------------------------
  const kg = (n) => `${Number(n).toFixed(n % 1 ? 2 : 0).replace(/\.?0+$/, '') || 0} kg`;
  const ROTULO_CARGA = { livre: 'livre', sobrecarregado: 'sobrecarregado',
                         muito_sobrecarregado: 'muito sobrecarregado', imovel: 'imóvel' };

  // A pilha vai inteira, a não ser que alguém diga quantas: dar dez flechas
  // eram dez toques, com a espera do servidor em cada um.
  const quantos = (it) => Math.max(1, Math.min(it.sobra, _quantos[it.id] || it.sobra));
  const pessoa = (p, chamada, dica) => `<button class="lot-btn lot-btn-dar" data-para="${esc(p.nome)}" title="${esc(dica)}"
                          onclick="${chamada}">${window.Mesa.rosto(p.nome)}<span>${esc(p.nome)}</span></button>`;

  function itemNoChao(it, grupo) {
    const vivos = grupo.filter(p => !p.morto);
    const n = quantos(it);
    const passo = it.sobra > 1 ? `
      <span class="lot-quantos" role="group" aria-label="Quantas unidades de ${esc(it.nome)}">
        <button class="lot-passo" data-d="-1" aria-label="Menos uma" ${n <= 1 ? 'disabled' : ''}
                onclick="window.Loot._quanto('${aspas(it.id)}',-1)">−</button>
        <b class="lot-quantos-n" aria-live="polite">${n}</b>
        <button class="lot-passo" data-d="1" aria-label="Mais uma" ${n >= it.sobra ? 'disabled' : ''}
                onclick="window.Loot._quanto('${aspas(it.id)}',1)">+</button>
      </span>` : '';
    const botoes = it.sobra > 0
      ? vivos.map(p => pessoa(p, `window.Loot._darPilha('${aspas(it.id)}','${aspas(p.nome)}')`, `Dar para ${p.nome}`)).join('')
        + (it.sobra > 1 && vivos.length > 1
          ? `<button class="lot-btn lot-repartir" title="Dividir o que resta por igual"
                     onclick="window.Loot._repartir('${aspas(it.id)}')">Repartir</button>` : '')
      : '<span class="lot-tudo-dado">tudo distribuído</span>';
    return `
      <div class="lot-item${it.sobra > 0 ? '' : ' lot-item-dado'}" data-id="${esc(it.id)}" data-nome="${esc(it.nome)}">
        <div class="lot-item-cabeca">
          <span class="shp-item-icone">${window.Mesa.icone(window.Mesa.doItem(it.nome, it.tipo))}</span>
          <span class="lot-item-nome">${esc(it.nome)}</span>
          <span class="lot-item-qtd"><span data-num="lot:chao:${esc(it.id)}">${it.sobra}</span> de ${it.qtd} no chão</span>
          <span class="lot-item-peso">${kg(it.peso)} cada</span>
        </div>
        ${it.custom ? '<span class="lot-marca" title="Fora do SRD — item próprio da campanha">próprio da campanha</span>' : ''}
        ${it.descricao ? `<p class="lot-item-desc">${esc(it.descricao)}</p>` : ''}
        <div class="lot-item-acoes">${it.sobra > 0 ? `<span class="lot-para">${passo ? `Dar ${passo} para:` : 'Dar para:'}</span>` : ''}${botoes}</div>
      </div>`;
  }

  // O monte inteiro de uma vez: tudo para alguém, ou repartido.
  function lote(s, grupo) {
    const vivos = grupo.filter(p => !p.morto);
    if (s.sobrando < 2 || !vivos.length) return '';
    return `<span class="lot-lote-rotulo">Levar tudo o que está no chão:</span>
      ${vivos.map(p => pessoa(p, `window.Loot._tudoPara('${aspas(p.nome)}')`, `${p.nome} leva os ${s.sobrando} itens do chão`)).join('')}
      ${vivos.length > 1 ? `<button class="lot-btn lot-repartir lot-repartir-tudo" title="Cada pilha por igual; o que sobra vai para quem está mais leve"
              onclick="window.Loot._repartir('')">Repartir entre todos</button>` : ''}`;
  }

  // Da maior para a menor; platina e electro só aparecem quando há.
  const MOEDAS = [['platina', 'pl'], ['ouro', 'po'], ['electro', 'pe'], ['prata', 'pp'], ['cobre', 'pc']];

  function moedas(s, grupo) {
    const m = s.moedas || {};
    const total = MOEDAS
      .filter(([k]) => m[k]).map(([k, a]) => `<b>${m[k]}</b> ${a}`).join(' · ');
    if (!total) return '';
    const vivos = grupo.filter(p => !p.morto);
    const opcoes = [`<option value="igual" ${s.moedas_para === 'igual' ? 'selected' : ''}>Dividir por igual</option>`]
      .concat(vivos.map(p => `<option value="${esc(p.nome)}" ${s.moedas_para === p.nome ? 'selected' : ''}>Tudo para ${esc(p.nome)}</option>`))
      .join('');
    return `
      <div class="lot-moedas-linha">
        <span class="lot-moedas-total"><i class="shp-moeda shp-moeda-g" aria-hidden="true"></i><span>Moedas: ${total}</span></span>
        <select id="lot-moedas-sel" class="lot-moedas-sel" aria-label="Como dividir as moedas"
                onchange="window.Loot._moedas(this.value)">${opcoes}</select>
      </div>`;
  }

  function cartao(p) {
    const c = p.carga;
    const pct = (v) => (c.capacidade > 0 ? Math.max(0, Math.min(100, (v / c.capacidade) * 100)) : 0);
    const muda = c.kg_previsto !== c.kg;
    const cls = c.estado_previsto === 'imovel' ? ' lot-carga-imovel'
              : (/sobrecarregado/.test(c.estado_previsto) ? ' lot-carga-cheia' : '');
    const piora = c.estado_previsto !== c.estado;
    const moedasTxt = MOEDAS
      .filter(([k]) => (p.moedas_recebe || {})[k]).map(([k, a]) => `${p.moedas_recebe[k]} ${a}`).join(' ');
    const recebe = p.recebe.map(r => `
        <li><span>${r.qtd > 1 ? `${r.qtd}x ` : ''}${esc(r.nome)}</span>
          <button class="lot-btn lot-btn-devolver" title="${r.qtd > 1 ? `Devolver as ${r.qtd} ao chão` : 'Devolver ao chão'}"
                  onclick="window.Loot._devolver('${aspas(r.id)}','${aspas(p.nome)}',${r.qtd})">Devolver</button></li>`).join('');
    return `
      <div class="lot-cartao${p.morto ? ' lot-cartao-fora' : ''}" data-nome="${esc(p.nome)}"
           data-num="lot:leva:${esc(p.nome)}" data-valor="${(p.recebe || []).reduce((s, r) => s + (Number(r.qtd) || 1), 0)}">
        <div class="lot-cartao-cabeca">
          ${window.Mesa.rosto(p.nome)}
          <span class="lot-nome">${esc(p.nome)}</span>
          <span class="lot-classe">${esc(p.classe)} · FOR ${p.forca}</span>
        </div>
        ${p.morto ? '<div class="lot-fora">Morto</div>' : `
        <div class="lot-carga">
          <div class="lot-carga-topo">
            <span>Carga</span>
            <span class="lot-num">${muda ? `${kg(c.kg)} → <b>${kg(c.kg_previsto)}</b>` : kg(c.kg)} / ${kg(c.capacidade)}</span>
          </div>
          <div class="lot-carga-barra">
            <div class="lot-carga-atual" style="width:${pct(c.kg)}%"></div>
            <div class="lot-carga-prevista${cls}" data-barra="lot:${esc(p.nome)}:previsto" style="left:${pct(c.kg)}%;width:${Math.max(0, pct(c.kg_previsto) - pct(c.kg))}%"></div>
            <div class="lot-carga-meio" style="left:33.3%" title="1/3 da capacidade (${kg(c.leve)}): acima daqui, -3 m"></div>
            <div class="lot-carga-meio" style="left:66.7%" title="2/3 da capacidade (${kg(c.pesado)}): acima daqui, -6 m e desvantagem"></div>
          </div>
          <div class="lot-estado${piora ? ' lot-estado-piora' : ''}">${piora
            ? `${ROTULO_CARGA[c.estado]} → ${ROTULO_CARGA[c.estado_previsto]}`
            : ROTULO_CARGA[c.estado]}</div>
        </div>
        ${recebe ? `<ul class="lot-recebe">${recebe}</ul>` : '<div class="lot-nada">Não leva nada ainda.</div>'}
        ${moedasTxt ? `<div class="lot-moedas-recebe">+ ${esc(moedasTxt)}</div>` : ''}`}
      </div>`;
  }

  function render(snap) {
    _last = snap || {};
    ensureDom();
    const s = _last.saque;
    const grupo = _last.grupo || [];
    if (!s) {
      q('lot-origem').textContent = '';
      q('lot-sub').textContent = '';
      q('lot-itens').innerHTML = '<div class="lot-vazio">Nenhum saque aberto.</div>';
      q('lot-moedas').innerHTML = '';
      q('lot-lote').classList.add('hidden');
      q('lot-cartoes').innerHTML = '';
      q('lot-concluir').disabled = true;
      q('lot-deixar').disabled = true;
      return;
    }
    q('lot-origem').textContent = s.origem || '';
    q('lot-sub').textContent = s.sobrando
      ? `${s.sobrando} ${s.sobrando === 1 ? 'item ainda no chão' : 'itens ainda no chão'}`
      : 'Tudo distribuído';
    const monte = lote(s, grupo);
    q('lot-lote').innerHTML = monte;
    q('lot-lote').classList.toggle('hidden', !monte);
    q('lot-itens').innerHTML = s.itens.length
      ? s.itens.map(it => itemNoChao(it, grupo)).join('')
      : '<div class="lot-vazio">Nenhum item, só moedas.</div>';
    q('lot-moedas').innerHTML = moedas(s, grupo);
    q('lot-cartoes').innerHTML = grupo.map(cartao).join('');
    const concluir = q('lot-concluir');
    concluir.disabled = _busy || !!_last.em_combate;
    concluir.textContent = s.sobrando
      ? `Concluir (${s.sobrando} ${s.sobrando === 1 ? 'fica' : 'ficam'} para trás)`
      : 'Concluir divisão';
    q('lot-deixar').disabled = _busy;
    // Dar um item: o cartão de quem leva pulsa, o que sobra no chão conta.
    if (window.animarNumeros) window.animarNumeros(q('loot-overlay'));
  }

  // ---- Sincronia ---------------------------------------------------
  async function sync() {
    try {
      const snap = await getState();
      if (!snap) return;
      const s = snap.saque;
      if (!s) {
        if (_open) fechar();
        _last = snap;
        atualizarPilula(snap);
        return;
      }
      if (String(s.id) !== idVisto() && !_open && !outraTelaAberta() && !snap.em_combate) {
        marcarVisto(s.id);
        abrir();
        return;
      }
      atualizarPilula(snap);
      if (_open) render(snap); else _last = snap;
    } catch (_) { /* a tela de saque nunca derruba o turno */ }
  }

  function atualizarPilula(snap) {
    const pill = q('lot-reopen');
    if (!pill) return;
    pill.classList.toggle('hidden', !(snap.saque && !_open));
  }

  // ---- Abrir / fechar ----------------------------------------------
  function abrir() {
    ensureDom();
    q('loot-overlay').classList.remove('hidden');
    document.body.classList.add('loot-on');
    _open = true;
    _quantos = {};
    const pill = q('lot-reopen');
    if (pill) pill.classList.add('hidden');
    mensagem('', true);
    getState().then(render).catch(() => mensagem('Falha de conexão.', false));
  }

  function fechar() {
    const el = q('loot-overlay');
    if (el) el.classList.add('hidden');
    document.body.classList.remove('loot-on');
    _open = false;
    atualizarPilula(_last || {});
    window.dispatchEvent(new Event('rpg:tela-fechou'));
  }

  function mensagem(txt, ok) {
    const el = q('lot-msg');
    if (!el) return;
    el.textContent = txt || '';
    el.classList.toggle('lot-msg-erro', !ok);
  }

  // ---- Ações --------------------------------------------------------
  const levaDe = (snap) => Object.fromEntries((snap.grupo || []).map(p =>
    [p.nome, Object.fromEntries((p.recebe || []).map(r => [r.id, r.qtd]))]));

  // Cada peça voa do chão para quem a ganhou, uma atrás da outra.
  function voarOsGanhos(fotos, antes) {
    if (!window.Anim) return;
    let i = 0;
    (_last.grupo || []).forEach(p => (p.recebe || []).forEach(r => {
      const ganhou = r.qtd - (((antes[p.nome] || {})[r.id]) || 0);
      for (let k = 0; k < Math.min(3, ganhou) && i < 16; k++) {
        const foto = fotos[r.id];
        setTimeout(() => window.Anim.deu(foto, p.nome), 70 * i++);
      }
    }));
  }

  // `fim`: concluir e deixar mostram a própria espera e fecham a tela; a
  // resposta (sem saque nenhum) não é desenhada por cima do que sai.
  async function agir(payload, fim) {
    if (_busy) return null;
    _busy = true;
    const quadro = q('lot-frame');
    const botao = _tocado;
    quadro.setAttribute('aria-busy', 'true');
    if (botao && !fim) botao.classList.add('lot-indo');
    const antes = levaDe(_last);
    const fotos = {};
    if (window.Anim) ((_last.saque || {}).itens || []).forEach(it => {
      fotos[it.id] = window.Anim.fotoDoItem('#loot-overlay', '.lot-item', String(it.id), 'id');
    });
    try {
      const res = await doAction(payload);
      _busy = false;
      if (res) {
        mensagem((res.message || '').split('\n')[0], res.ok !== false);
        if (res.snapshot && !(fim && res.ok !== false)) render(res.snapshot);
        if (!fim && res.ok !== false) voarOsGanhos(fotos, antes);
      }
      return res;
    } catch (_) {
      _busy = false;
      mensagem('Falha de conexão.', false);
      return null;
    } finally {
      quadro.removeAttribute('aria-busy');
      if (botao) botao.classList.remove('lot-indo');
    }
  }

  // Trocar o número não fala com o servidor: só a entrega fala.
  function quanto(id, d) {
    const it = ((_last.saque || {}).itens || []).find(i => String(i.id) === String(id));
    const el = it && [...document.querySelectorAll('#lot-itens .lot-item')].find(e => e.dataset.id === String(id));
    if (!el) return;
    const n = Math.max(1, Math.min(it.sobra, quantos(it) + d));
    _quantos[it.id] = n;
    el.querySelector('.lot-quantos-n').textContent = n;
    el.querySelector('.lot-passo[data-d="-1"]').disabled = n <= 1;
    el.querySelector('.lot-passo[data-d="1"]').disabled = n >= it.sobra;
  }

  function darPilha(id, char) {
    const it = ((_last.saque || {}).itens || []).find(i => String(i.id) === String(id));
    if (!it) return null;
    const n = quantos(it);
    delete _quantos[it.id];      // o que ficar no chão volta a ir inteiro
    return agir({ action: 'dar', item: id, char, quantity: n });
  }

  async function avisarMestre(txt) {
    try {
      if (typeof window.sendToAgent === 'function') await window.sendToAgent(txt, true, 'tela');
    } catch (_) { /* fechar já é o essencial */ }
  }

  // O dado gira no botão enquanto grava; depois cada um guarda o que ganhou, e
  // só então a tela sai.
  async function encerrar(action, idDoBotao, texto, gesto) {
    if (_busy) return null;
    const quadro = q('lot-frame');
    const pronto = window.guardando(q(idDoBotao), texto);
    quadro.classList.add('lot-guardando');
    mensagem(texto, true);
    const res = await agir({ action }, true);
    const ok = !!res && res.ok !== false;
    if (ok && window.Anim) { try { await window.Anim[gesto](); } catch (_) { /* a tela fecha do mesmo jeito */ } }
    if (ok) {
      _last = res.snapshot || {};
      fechar();
      setTimeout(() => { pronto(); quadro.classList.remove('lot-guardando'); }, 60);   // a cópia que sai ainda mostra o dado
    } else {
      pronto();
      quadro.classList.remove('lot-guardando');
      if (_last.saque) render(_last);
    }
    return ok ? res : null;
  }

  async function concluir() {
    const res = await encerrar('concluir', 'lot-concluir', 'Guardando nas mochilas…', 'guardou');
    if (!res) return;
    if (typeof window.refreshMemory === 'function') window.refreshMemory();
    await avisarMestre(
      `[SAQUE RESOLVIDO NA TELA] ${res.message} Os itens e as moedas JÁ ESTÃO nas `
      + `fichas: narre em uma ou duas frases o grupo recolhendo o espólio, sem `
      + `chamar add_item, modify_currency nem offer_loot de novo.`);
  }

  async function deixar() {
    const res = await encerrar('deixar', 'lot-deixar', 'Deixando para trás…', 'deixou');
    if (!res) return;
    await avisarMestre(
      '[SAQUE DEIXADO NA TELA] O grupo deixou o saque para trás, sem levar nada. '
      + 'Siga a cena sem dar esses itens a ninguém.');
  }

  window.Loot = {
    sync,
    _abrir: abrir,
    _close: fechar,
    _concluir: concluir,
    _deixar: deixar,
    _dar: (item, char) => agir({ action: 'dar', item, char }),
    _darPilha: darPilha,
    _quanto: quanto,
    _tudoPara: (char) => agir({ action: 'dar_tudo', char }),
    _repartir: (item) => agir({ action: 'repartir', item }),
    _devolver: (item, char, quantity = 1) => agir({ action: 'devolver', item, char, quantity }),
    _moedas: (para) => agir({ action: 'moedas', coins_to: para }),
    _estado: () => _last,
  };

  document.addEventListener('DOMContentLoaded', () => { ensureDom(); });
})();
