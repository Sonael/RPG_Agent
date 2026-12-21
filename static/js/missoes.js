// ═══════════════════════════════════════════════════════════════════
//  missoes.js — Tela de missões ("O Livro de Missões")
//
//  Abre pelo clique nas missões da barra lateral. Mostra todas: as ativas
//  com objetivos marcáveis, quem encomendou (com a ficha do personagem a um
//  clique) e a recompensa; as concluídas, falhadas e abandonadas com o
//  desfecho.
//
//  REGRA DE OURO, a mesma das outras telas: nenhuma regra de jogo aqui. O que
//  conta como pronta para entregar, o que foi mudado e o aviso ao mestre vêm
//  do motor (rpg/missoes.py via /api/quests/*).
//
//  Marcar objetivo é a lista de tarefas do jogador; quem decide o que aconteceu
//  na história é o mestre. Por isso, ao fechar, se algo mudou, a tela manda UM
//  aviso [MISSÕES ATUALIZADAS NA TELA]. Concluir e falhar ficam com o mestre;
//  abandonar é decisão do grupo e fica aqui.
// ═══════════════════════════════════════════════════════════════════
(function () {
  'use strict';

  let _open = false;
  let _busy = false;
  let _last = {};
  let _aba = 'ativa';
  let _confirmandoAbandono = '';
  // O caderno do jogador: qual missão está aberta para edição e se o
  // formulário de missão nova está na tela.
  let _editando = '';
  let _criando = false;
  // O que está digitado na missão em edição. Acrescentar, remover e mover um
  // objetivo redesenham o cartão: sem o rascunho, o título e a descrição que
  // o jogador acabou de escrever se perderiam.
  let _rascunho = null;
  // A missão aberta na estrada. As outras ficam só com o cartão na lista.
  let _sel = '';

  const esc = (s) => (window.escapeHtml ? window.escapeHtml(s) : String(s == null ? '' : s));
  const q = (id) => document.getElementById(id);
  const aspas = (s) => esc(s).replace(/'/g, "\\'");

  const ABAS = [
    ['ativa', 'Ativas', ['ativa']],
    ['concluida', 'Concluídas', ['concluida']],
    ['encerrada', 'Falhadas e abandonadas', ['falhou', 'abandonada']],
  ];
  const ROTULO_STATUS = { ativa: 'ativa', concluida: 'concluída', falhou: 'falhou', abandonada: 'abandonada' };

  function ensureDom() {
    if (q('missoes-overlay')) return;
    const o = document.createElement('div');
    o.id = 'missoes-overlay';
    o.className = 'hidden';
    o.innerHTML = `
      <div id="msn-frame" role="dialog" aria-modal="true" aria-labelledby="msn-titulo">
        <header class="lcl-header">
          <button class="lcl-close" onclick="window.Missoes._fechar()"
                  aria-label="Fechar" title="Fechar">✕</button>
          <h1 class="lcl-title"><b id="msn-titulo">O Livro de Missões</b>
            <span id="msn-sub" class="lcl-tipo"></span></h1>
        </header>
        <div class="msn-corpo">
          <div class="msn-esq">
            <div id="msn-abas" class="msn-abas" role="tablist"></div>
            <h2 id="msn-aba-titulo" class="lcl-secao">Ativas</h2>
            <div id="msn-lista" class="msn-lista"></div>
            <button id="msn-nova-btn" class="lcl-btn msn-nova-btn" type="button"
                    onclick="window.Missoes._nova()"><span class="msn-mais" aria-hidden="true"></span><span id="msn-nova-txt">Nova missão</span></button><!-- o rótulo do gênero entra em abrir() -->
            <p class="msn-nota">Anote o que o grupo decidir perseguir. O mestre recebe um aviso só, quando o livro fecha.</p>
          </div>
        </div>
        <div class="lcl-rodape">
          <div id="msn-msg" class="lcl-msg" aria-live="polite"></div>
          <button class="lcl-fechar" onclick="window.Missoes._fechar()">Fechar</button>
        </div>
      </div>`;
    o.addEventListener('click', (e) => { if (e.target === o) fechar(); });
    document.body.appendChild(o);
  }

  async function api(path, opts) {
    const f = (window.authFetch || fetch);
    const r = await f(`${window.API || ''}${path}`, opts || {});
    return r.json();
  }
  const getState = () => api('/api/quests/state');
  const doAction = (p) => api('/api/quests/action', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(p),
  });

  // ---- Render ------------------------------------------------------
  function abas() {
    const c = _last.contagem || {};
    return ABAS.map(([id, rotulo, status]) => {
      const n = status.reduce((s, k) => s + (c[k] || 0), 0);
      return `<button class="msn-aba${_aba === id ? ' msn-aba-on' : ''}" role="tab"
                      aria-selected="${_aba === id}" data-aba="${id}"
                      onclick="window.Missoes._aba('${id}')">${rotulo} <span class="msn-aba-n">${n}</span></button>`;
    }).join('');
  }

  function quemDeu(m) {
    const quem = m.quem_deu;
    if (!quem) return '';
    const nome = quem.existe && window.Personagens
      ? `<a href="#" class="lcl-migalha msn-pessoa" title="Ver a ficha" onclick="event.preventDefault();window.Missoes._verPessoa('${aspas(quem.nome)}')">${window.Mesa.rosto(quem.nome)}<span>${esc(quem.nome)}</span></a>`
      : `<span class="msn-pessoa">${window.Mesa.rosto(quem.nome)}<span>${esc(quem.nome)}</span></span>`;
    return `<div class="msn-linha msn-quem"><h3 class="lcl-secao msn-rotulo">Encomendada por</h3> ${nome}</div>`;
  }

  // ---- Edição (o caderno do jogador) -------------------------------
  const campo = (rotulo, id, valor, tag) => `
    <label class="msn-campo"><span>${rotulo}</span>
      ${tag === 'textarea'
        ? `<textarea id="${id}" rows="2">${esc(valor || '')}</textarea>`
        : `<input id="${id}" type="text" value="${esc(valor || '')}">`}
    </label>`;

  function objetivosEditaveis(m) {
    const t = aspas(m.titulo);
    const linhas = m.objetivos.map(o => `
      <li class="msn-objetivo msn-objetivo-edit">
        <input class="msn-obj-texto" data-indice="${o.indice}" type="text" value="${esc(o.texto)}"
               aria-label="Objetivo ${o.indice + 1}">
        <button class="msn-obj-btn" type="button" title="Subir" aria-label="Subir objetivo"
                onclick="window.Missoes._objMover('${t}',${o.indice},'cima')">↑</button>
        <button class="msn-obj-btn" type="button" title="Descer" aria-label="Descer objetivo"
                onclick="window.Missoes._objMover('${t}',${o.indice},'baixo')">↓</button>
        <button class="msn-obj-btn msn-obj-tirar" type="button" title="Remover" aria-label="Remover objetivo"
                onclick="window.Missoes._objRemover('${t}',${o.indice})">✕</button>
      </li>`).join('');
    return `
      <ul class="msn-objetivos msn-objetivos-edit">${linhas}</ul>
      <div class="msn-obj-novo">
        <input id="msn-obj-novo" type="text" placeholder="Novo objetivo" aria-label="Novo objetivo"
               onkeydown="if(event.key==='Enter'){event.preventDefault();window.Missoes._objNovo('${t}');}">
        <button class="lcl-btn lcl-btn-sec" type="button"
                onclick="window.Missoes._objNovo('${t}')">Acrescentar</button>
      </div>`;
  }

  function cartaoEditando(m) {
    const r = _rascunho || {};
    return `
      <article class="msn-cartao msn-editando msn-sel" data-titulo="${esc(m.titulo)}">
        ${frente(m)}<div class="msn-dentro msn-form"><div class="msn-form-miolo">
        <h2 class="msn-form-titulo">Editar a ${uma()}</h2>
        ${campo('Título', 'msn-ed-titulo', r.titulo)}
        ${campo('Descrição', 'msn-ed-descricao', r.descricao, 'textarea')}
        <div class="msn-campos-lado">
          ${campo('Recompensa', 'msn-ed-recompensa', r.recompensa)}
          ${campo('Encomendada por', 'msn-ed-quem', r.quem_deu)}
        </div>
        ${objetivosEditaveis(m)}
        <div class="lcl-item-acoes">
          <button class="lcl-btn lcl-btn-ir" type="button"
                  onclick="window.Missoes._salvar('${aspas(m.titulo)}')">Salvar</button>
          <button class="lcl-btn lcl-btn-sec" type="button"
                  onclick="window.Missoes._cancelar()">Cancelar</button>
        </div>
        <p class="msn-aviso-edicao">O mestre recebe o que você mudou quando a tela fechar.</p>
        </div></div>
      </article>`;
  }

  // O nome desta coisa no gênero da campanha: "missão" na fantasia, "trama"
  // no romance, "caso" no mistério. A tela já trocava o TÍTULO, mas os botões
  // e os rótulos continuavam falando de missão — no romance, uma tela chamada
  // Tramas com o botão "Nova missão".
  const uma = () => (window.nomeDaTela ? window.nomeDaTela('uma_missao', 'missão') : 'missão');
  const Uma = () => { const n = uma(); return n.charAt(0).toUpperCase() + n.slice(1); };

  function formularioNova() {
    return `
      <article class="msn-cartao msn-editando msn-nova msn-sel">
        <div class="msn-frente"><span class="msn-nome">${Uma()} nova</span></div>
        <div class="msn-dentro msn-form"><div class="msn-form-miolo">
        <h2 class="msn-form-titulo">${Uma()} sua</h2>
        ${campo('Título', 'msn-nv-titulo', '')}
        ${campo('Descrição', 'msn-nv-descricao', '', 'textarea')}
        ${campo('Objetivos (um por linha ou separados por ;)', 'msn-nv-objetivos', '', 'textarea')}
        <div class="msn-campos-lado">
          ${campo('Recompensa', 'msn-nv-recompensa', '')}
          ${campo('Encomendada por', 'msn-nv-quem', '')}
        </div>
        <div class="lcl-item-acoes">
          <button class="lcl-btn lcl-btn-ir" type="button" onclick="window.Missoes._criar()">Criar ${uma()}</button>
          <button class="lcl-btn lcl-btn-sec" type="button" onclick="window.Missoes._cancelar()">Cancelar</button>
        </div>
        </div></div>
      </article>`;
  }

  // A estrada: quem pediu, um marco por objetivo e a recompensa no fim. Ela
  // serpenteia em fileiras de dois (ou três, quando a missão é comprida); no
  // celular os mesmos marcos viram uma coluna.
  const FILEIRA = 178;
  function estrada(m) {
    const ativa = m.status === 'ativa';
    const proximo = ativa ? (m.objetivos.find(o => !o.feito && !o.falhou) || {}).indice : -1;
    const total = m.objetivos.length + 2;
    const por = total <= 6 ? 2 : 3;
    const colunas = por === 2 ? [22, 62] : [15, 45, 74];
    const onde = (i) => {
      const f = Math.floor(i / por);
      const c = colunas[i % por];
      return { x: f % 2 ? 100 - c : c, y: 52 + f * FILEIRA };
    };
    const fileiras = Math.ceil(total / por);
    let caminho = `M${onde(0).x} 52`;
    for (let f = 0; f < fileiras - 1; f++) {
      const y = 52 + f * FILEIRA;
      caminho += f % 2
        ? ` L16 ${y} A12 ${FILEIRA / 2} 0 0 0 16 ${y + FILEIRA}`
        : ` L84 ${y} A12 ${FILEIRA / 2} 0 0 1 84 ${y + FILEIRA}`;
    }
    const ultimo = onde(total - 1);
    caminho += ` L${ultimo.x} ${ultimo.y}`;
    const alto = 52 + (fileiras - 1) * FILEIRA + 128;
    const lugar = (i) => { const p = onde(i); return `style="--x:${p.x}%;--y:${p.y}px"`; };
    const traco = (cls) => `<path class="${cls}" d="${caminho}" vector-effect="non-scaling-stroke"/>`;
    const quem = (m.quem_deu || {}).nome;

    return `<ul class="msn-objetivos msn-por-${por}" style="--alto:${alto}px">
      <li class="msn-caminho" aria-hidden="true"><svg viewBox="0 0 100 ${alto}" preserveAspectRatio="none">${traco('msn-c1')}${traco('msn-c2')}${traco('msn-c3')}</svg></li>
      <li class="msn-parada msn-inicio" ${lugar(0)}>
        ${quem ? window.Mesa.rosto(quem) : `<span class="msn-marco">${window.Mesa.icone('rolo', 34)}</span>`}
        <span class="msn-texto">${quem ? `Aceita de ${esc(quem)}` : 'Anotada pelo grupo'}</span>
      </li>
      ${m.objetivos.map((o, i) => `
      <li class="msn-objetivo${o.feito ? ' msn-feito' : ''}${o.indice === proximo ? ' msn-proximo' : ''}" ${lugar(i + 1)}>
        <label>
          <input type="checkbox" ${o.feito ? 'checked' : ''} ${ativa && !m.rapida ? '' : 'disabled'}
                 onchange="window.Missoes._marcar('${aspas(m.titulo)}', ${o.indice}, this.checked)">
          <i class="msn-marco" aria-hidden="true">${o.feito ? window.Mesa.icone('certo', 34) : o.falhou ? window.Mesa.icone('xis', 26) : i + 1}</i>
          <span class="msn-texto">${esc(o.texto)}${o.falhou ? ' (não cumprido)' : ''}</span>
        </label>
      </li>`).join('')}
      <li class="msn-parada msn-fim${m.status === 'concluida' ? ' msn-ganho' : ''}" ${lugar(total - 1)}>
        <span class="msn-marco">${window.Mesa.icone(m.recompensa ? 'bau' : 'certo', 44)}</span>
        <span class="msn-texto">${m.recompensa ? `<small>Recompensa</small> ${esc(m.recompensa)}` : 'Sem recompensa combinada'}</span>
      </li>
    </ul>`;
  }

  // O cartão da lista: o nome e uma conta por objetivo.
  function frente(m) {
    const contas = m.total <= 8
      ? Array.from({ length: m.total }, (_, i) => `<i class="msn-conta${i < m.feitos ? ' feita' : ''}"></i>`).join('') : '';
    return `<button type="button" class="msn-frente" aria-expanded="${_sel === m.titulo}"
              onclick="window.Missoes._escolher('${aspas(m.titulo)}')">
        <span class="msn-nome">${esc(m.titulo)}</span>
        <span class="msn-contas">${contas}${m.total ? `<em>${m.feitos}/${m.total}</em>` : ''}
          ${m.pronta_para_entregar ? '<span class="lcl-marca lcl-marca-grupo">pronta para entregar</span>' : ''}
          ${m.status === 'ativa' ? '' : `<span class="lcl-marca msn-status">${esc(ROTULO_STATUS[m.status] || m.status)}</span>`}</span>
      </button>`;
  }

  function cartao(m) {
    if (_editando === m.titulo) return cartaoEditando(m);
    const ativa = m.status === 'ativa';
    const acoes = [];
    if (ativa && m.pronta_para_entregar && m.quem_deu) {
      acoes.push(`<button class="lcl-btn lcl-btn-ir"
        title="Manda ao mestre: Quero falar com ${esc(m.quem_deu.nome)} sobre a ${uma()}."
        onclick="window.Missoes._entregar('${aspas(m.titulo)}','${aspas(m.quem_deu.nome)}')">Falar com ${esc(m.quem_deu.nome)}</button>`);
    }
    if (ativa && !m.rapida) {
      acoes.push(`<button class="lcl-btn lcl-btn-sec msn-editar" type="button"
        title="Editar esta ${uma()}" onclick="window.Missoes._editar('${aspas(m.titulo)}')">Editar</button>`);
      const confirmando = _confirmandoAbandono === m.titulo;
      acoes.push(`<button class="lcl-btn lcl-btn-sec msn-abandonar${confirmando ? ' msn-confirmar' : ''}"
        onclick="window.Missoes._abandonar('${aspas(m.titulo)}')">${confirmando ? 'Confirmar abandono' : 'Abandonar'}</button>`);
    }
    return `
      <article class="msn-cartao msn-${esc(m.status)}${_sel === m.titulo ? ' msn-sel' : ''}" data-titulo="${esc(m.titulo)}">
        ${frente(m)}
        <div class="msn-dentro">
          <div class="msn-estrada">
            <h2 class="msn-estrada-titulo">${esc(m.titulo)}</h2>
            <p class="msn-estrada-sub">${!m.total ? 'sem objetivos anotados'
              : (m.feitos === 0 ? (m.total === 1 ? 'o objetivo ainda não foi cumprido' : `nenhum dos ${m.total} objetivos cumprido ainda`)
                : (m.feitos === m.total ? 'todos os objetivos cumpridos' : `${m.feitos} de ${m.total} objetivos cumpridos`))}</p>
            ${estrada(m)}
          </div>
          <aside class="msn-lado">
            <div class="msn-lado-miolo">
              ${m.descricao ? `<h3 class="lcl-secao">O pedido</h3><p class="lcl-item-desc">${esc(m.descricao)}</p>` : ''}
              ${quemDeu(m)}
              <dl class="msn-dados">
                ${m.cap_inicio ? `<dt>Começou no</dt><dd>capítulo ${esc(m.cap_inicio)}</dd>` : ''}
                ${m.cap_fim ? `<dt>Acabou no</dt><dd>capítulo ${esc(m.cap_fim)}</dd>` : ''}
                <dt>Situação</dt><dd>${esc(ROTULO_STATUS[m.status] || m.status)}</dd>
              </dl>
              ${m.desfecho ? `<div class="msn-linha msn-desfecho"><h3 class="lcl-secao msn-rotulo">Desfecho</h3> ${esc(m.desfecho)}</div>` : ''}
              ${m.rapida ? (ativa ? '<p class="msn-lembrete">Os objetivos desta missão vão aparecendo com a história, e é ela que os marca.</p>' : '')
                : ativa ? `<p class="msn-lembrete">Marcar um objetivo é a sua anotação. Quem decide se a ${uma()} terminou é a história.</p>` : ''}
            </div>
            ${acoes.length ? `<div class="lcl-item-acoes">${acoes.join('')}</div>` : ''}
          </aside>
        </div>
      </article>`;
  }

  function render(snap) {
    _last = snap || {};
    ensureDom();
    q('msn-abas').innerHTML = abas();
    const status = (ABAS.find(a => a[0] === _aba) || ABAS[0])[2];
    const lista = (_last.missoes || []).filter(m => status.includes(m.status));
    if (!lista.some(m => m.titulo === _sel)) _sel = (lista[0] || {}).titulo || '';
    if (_criando) _sel = '';
    q('msn-aba-titulo').textContent = (ABAS.find(a => a[0] === _aba) || ABAS[0])[1];
    const ativas = ((_last.contagem || {}).ativa) || 0;
    q('msn-sub').textContent = `${ativas || 'nenhuma'} ${ativas === 1 || !ativas ? 'ativa' : 'ativas'} · ${(_last.missoes || []).length} no total`;
    const vazio = { ativa: 'Nenhuma missão ativa.', concluida: 'Nenhuma missão concluída ainda.',
                    encerrada: 'Nenhuma missão falhada ou abandonada.' }[_aba];
    q('msn-lista').innerHTML = (_criando ? formularioNova() : '')
      + (lista.length
        ? lista.map(cartao).join('')
        : (_criando ? '' : `<div class="msn-vazio"><span>${vazio}</span></div>`));
    const nova = q('msn-nova-btn');
    if (nova) nova.classList.toggle('hidden', _criando || !!_editando || !!_last.so_uma);
    // Na missão rápida o livro é só de leitura: nada a anotar.
    document.querySelector('#missoes-overlay .msn-nota')?.classList.toggle('hidden', !!_last.so_uma);
    const foco = q('msn-nv-titulo') || (_editando ? q('msn-ed-titulo') : null);
    if (foco && document.activeElement !== foco) foco.focus();
  }

  function mensagem(txt, erro) {
    const el = q('msn-msg');
    if (!el) return;
    el.textContent = txt || '';
    el.classList.toggle('lcl-msg-erro', !!erro);
  }

  // ---- Abrir / fechar ----------------------------------------------
  async function abrir(titulo) {
    ensureDom();
    q('msn-titulo').textContent = window.nomeDaTela('titulo_missoes', 'O Livro de Missões');
    // A cada abertura, e não na montagem: a tela é montada uma vez só, e o
    // gênero da campanha pode não ter chegado ainda naquele instante.
    const botaoNova = q('msn-nova-btn');
    if (botaoNova) q('msn-nova-txt').textContent = `Nova ${uma()}`;
    _confirmandoAbandono = '';
    _editando = '';
    _criando = false;
    if (!_open) {
      q('missoes-overlay').classList.remove('hidden');
      document.body.classList.add('missoes-on');
      _open = true;
    }
    mensagem('Carregando…');
    try {
      const snap = await getState();
      if (titulo) {
        const m = (snap.missoes || []).find(x => x.titulo === titulo);
        if (m) _aba = (ABAS.find(a => a[2].includes(m.status)) || ABAS[0])[0];
      }
      render(snap);
      mensagem('');
      if (titulo) destacar(titulo);
    } catch (_) {
      mensagem('Falha de conexão.', true);
    }
  }

  function destacar(titulo) {
    if (_sel !== titulo) { _sel = titulo; render(_last); }
    const el = [...document.querySelectorAll('#msn-lista .msn-cartao')].find(x => x.dataset.titulo === titulo);
    if (!el) return;
    el.classList.add('msn-destaque');
    try { el.scrollIntoView({ block: 'nearest' }); } catch (_) { /* sem rolagem */ }
    setTimeout(() => el.classList.remove('msn-destaque'), 2400);
  }

  // Fechar manda ao mestre o que o jogador mudou, se mudou, numa mensagem só.
  async function fechar(semAviso) {
    const el = q('missoes-overlay');
    if (el) el.classList.add('hidden');
    document.body.classList.remove('missoes-on');
    const estavaAberta = _open;
    _open = false;
    window.dispatchEvent(new Event('rpg:tela-fechou'));
    if (!estavaAberta || !(_last.mudancas_pendentes > 0)) return;
    try {
      const res = await doAction({ action: 'fechar' });
      if (typeof window.refreshMemory === 'function') window.refreshMemory();
      if (!semAviso && res && res.recap && typeof window.sendToAgent === 'function') {
        await window.sendToAgent(res.recap, true, 'tela');
      }
    } catch (_) { /* fechar já é o essencial */ }
  }

  // ---- Ações --------------------------------------------------------
  async function agir(payload) {
    if (_busy) return null;
    _busy = true;
    try {
      const res = await doAction(payload);
      _busy = false;
      if (res) {
        mensagem(res.message || '', res.ok === false);
        // Recusa não redesenha: o que o jogador digitou continua na tela
        // para ele corrigir (título repetido, objetivo vazio).
        if (res.snapshot && res.ok !== false) render(res.snapshot);
      }
      return res;
    } catch (_) {
      _busy = false;
      mensagem('Falha de conexão.', true);
      return null;
    }
  }

  async function marcar(titulo, indice, feito) {
    const res = await agir({ action: feito ? 'marcar' : 'desmarcar', quest: titulo, objective: indice });
    if (feito && window.Anim && res && res.ok !== false) window.Anim.cumpriu(titulo, indice);
    if (res && res.ok !== false && typeof window.refreshMemory === 'function') window.refreshMemory();
  }

  // ---- O caderno do jogador ----------------------------------------
  const valor = (id) => (q(id) ? q(id).value : '');

  function editar(titulo) {
    const m = (_last.missoes || []).find(x => x.titulo === titulo);
    if (!m) return;
    _sel = titulo;
    _editando = titulo;
    _criando = false;
    _confirmandoAbandono = '';
    _rascunho = { titulo: m.titulo, descricao: m.descricao || '',
                  recompensa: m.recompensa || '', quem_deu: (m.quem_deu || {}).nome || '' };
    render(_last);
    mensagem('');
  }

  // O que está na tela agora vira rascunho: chamado antes de tudo o que
  // redesenha o cartão.
  function lerCampos() {
    if (!_editando || !q('msn-ed-titulo')) return;
    _rascunho = {
      titulo: valor('msn-ed-titulo'), descricao: valor('msn-ed-descricao'),
      recompensa: valor('msn-ed-recompensa'), quem_deu: valor('msn-ed-quem'),
    };
  }

  function nova() {
    _criando = true;
    _editando = '';
    render(_last);
    mensagem('');
  }

  function cancelar() {
    _editando = '';
    _criando = false;
    _rascunho = null;
    render(_last);
    mensagem('');
  }

  // O texto digitado nos objetivos é gravado antes de qualquer mudança de
  // estrutura: mover, remover e acrescentar redesenham o cartão, e o que
  // estivesse digitado se perderia.
  async function gravarTextos(titulo) {
    lerCampos();
    const m = (_last.missoes || []).find(x => x.titulo === titulo);
    if (!m) return true;
    for (const campo of [...document.querySelectorAll('.msn-obj-texto')]) {
      const i = Number(campo.dataset.indice);
      const o = m.objetivos.find(x => x.indice === i);
      const texto = campo.value.trim();
      if (!o || !texto || texto === o.texto) continue;
      const res = await agir({ action: 'objetivo_texto', quest: titulo, objective: i, text: texto });
      if (!res || res.ok === false) return false;
    }
    return true;
  }

  async function objNovo(titulo) {
    const texto = valor('msn-obj-novo').trim();
    if (!texto) { mensagem('Escreva o objetivo antes.', true); return; }
    if (!(await gravarTextos(titulo))) return;
    const res = await agir({ action: 'objetivo_novo', quest: titulo, text: texto });
    if (res && res.ok !== false && typeof window.refreshMemory === 'function') window.refreshMemory();
  }

  async function objRemover(titulo, indice) {
    if (!(await gravarTextos(titulo))) return;
    const res = await agir({ action: 'objetivo_remover', quest: titulo, objective: indice });
    if (res && res.ok !== false && typeof window.refreshMemory === 'function') window.refreshMemory();
  }

  async function objMover(titulo, indice, direcao) {
    if (!(await gravarTextos(titulo))) return;
    await agir({ action: 'objetivo_mover', quest: titulo, objective: indice, text: direcao });
  }

  async function salvar(titulo) {
    if (!(await gravarTextos(titulo))) return;
    const r = _rascunho || {};
    const campos = {
      titulo: (r.titulo || '').trim(), descricao: (r.descricao || '').trim(),
      recompensa: (r.recompensa || '').trim(), quem_deu: (r.quem_deu || '').trim(),
    };
    const res = await agir({ action: 'editar', quest: titulo, fields: campos });
    if (!res || res.ok === false) return;
    _editando = '';
    _rascunho = null;
    _sel = campos.titulo || titulo;
    render(res.snapshot || _last);
    mensagem('Missão atualizada.');
    if (typeof window.refreshMemory === 'function') window.refreshMemory();
  }

  async function criar() {
    const campos = {
      titulo: valor('msn-nv-titulo').trim(),
      descricao: valor('msn-nv-descricao').trim(),
      // Uma por linha ou separadas por ';': o motor aceita ';'.
      objetivos: valor('msn-nv-objetivos').split('\n').join(';'),
      recompensa: valor('msn-nv-recompensa').trim(),
      quem_deu: valor('msn-nv-quem').trim(),
    };
    if (!campos.titulo) { mensagem('A missão precisa de um título.', true); return; }
    const res = await agir({ action: 'nova', fields: campos });
    if (!res || res.ok === false) return;
    _criando = false;
    _aba = 'ativa';
    render(res.snapshot || _last);
    mensagem(`Missão "${campos.titulo}" criada.`);
    if (typeof window.refreshMemory === 'function') window.refreshMemory();
    destacar(campos.titulo);
  }

  async function abandonar(titulo) {
    // Dois cliques: abandonar não tem volta pela tela.
    if (_confirmandoAbandono !== titulo) {
      _confirmandoAbandono = titulo;
      render(_last);
      mensagem(`Clique de novo para abandonar "${titulo}".`);
      return;
    }
    _confirmandoAbandono = '';
    const res = await agir({ action: 'abandonar', quest: titulo });
    if (res && res.ok !== false && typeof window.refreshMemory === 'function') window.refreshMemory();
  }

  // A fala vai ao mestre como a da ficha do local: quem decide é ele.
  async function entregar(titulo, quem) {
    if (typeof waiting !== 'undefined' && waiting) {
      mensagem('Aguarde o mestre terminar de responder.', true);
      return;
    }
    if (typeof window.sendToAgent !== 'function' || typeof window.appendUser !== 'function') return;
    // O aviso das marcações vai antes da fala, para o mestre saber o que o
    // jogador considera feito quando ele chegar para entregar.
    const texto = `Quero falar com ${quem} sobre a missão "${titulo}".`;
    let recap = '';
    if (_last.mudancas_pendentes > 0) {
      try {
        const res = await doAction({ action: 'fechar' });
        recap = (res && res.recap) || '';
        _last.mudancas_pendentes = 0;       // já recolhido: fechar não pede de novo
      } catch (_) { /* segue para a fala */ }
    }
    await fechar(true);
    if (recap) await window.sendToAgent(recap, true, 'tela');
    window.appendUser(texto);
    window.sendToAgent(texto, true);
  }

  window.Missoes = {
    _abrir: abrir,
    _fechar: () => fechar(false),
    _aba: (id) => {
      _aba = id; _confirmandoAbandono = ''; _editando = ''; _criando = false;
      render(_last); mensagem('');
    },
    // No celular tocar no que já está aberto fecha.
    _escolher: (titulo) => {
      if (_editando || _criando) { _editando = ''; _criando = false; _rascunho = null; }
      const estreita = window.matchMedia && window.matchMedia('(max-width: 1000px)').matches;
      const el = [...document.querySelectorAll('#msn-lista .msn-cartao')].find(x => x.dataset.titulo === titulo);
      if (estreita && el && el.classList.contains('msn-sel') && !el.classList.contains('msn-editando')) { el.classList.remove('msn-sel'); return; }
      _sel = titulo; _confirmandoAbandono = '';
      render(_last); mensagem('');
    },
    _marcar: marcar,
    _editar: editar,
    _nova: nova,
    _cancelar: cancelar,
    _salvar: salvar,
    _criar: criar,
    _objNovo: objNovo,
    _objRemover: objRemover,
    _objMover: objMover,
    _abandonar: abandonar,
    _entregar: entregar,
    _verPessoa: (nome) => { fechar(false); if (window.Personagens) window.Personagens._abrir(nome); },
    _estado: () => _last,
  };

  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && _open) fechar(false); });
  document.addEventListener('DOMContentLoaded', () => { ensureDom(); });
})();
