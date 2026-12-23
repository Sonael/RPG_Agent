// ═══════════════════════════════════════════════════════════════════
//  inventory.js — Tela de equipamento ("A Mochila")
//
//  REGRA DE OURO, a mesma das outras telas: nenhuma regra de jogo mora
//  aqui. Onde cada item pode ir, que CA ele daria, quanto pesa, o que está a
//  identificar — tudo vem do motor (tools_dnd via /api/inventory/*). Os
//  botões chamam equip_item, unequip_item, remove_item e identify_item, e
//  "Beber"/"Usar" aplica um consumível fora do combate com a mesma ficha de
//  item da tela tática (o que dá para usar e em quem vem em `uso`).
//
//  Diferente das outras, esta tela NÃO abre sozinha: nada no mundo pede
//  "agora arrume a mochila". Ela abre pelo atalho no cartão do personagem.
//  E fechar não manda nada ao mestre: vestir uma armadura não é cena.
// ═══════════════════════════════════════════════════════════════════
(function () {
  'use strict';

  let _open = false;
  let _busy = false;
  let _last = {};
  let _quem = '';
  let _item = '';      // o item aberto no painel

  const esc = (s) => (window.escapeHtml ? window.escapeHtml(s) : String(s == null ? '' : s));
  const q   = (id) => document.getElementById(id);
  const aspas = (s) => esc(s).replace(/'/g, "\\'");
  const ROTULO_CARGA = { livre: 'livre', sobrecarregado: 'sobrecarregado',
                         muito_sobrecarregado: 'muito sobrecarregado', imovel: 'imóvel' };

  // ---- DOM ---------------------------------------------------------
  function ensureDom() {
    if (q('inventory-overlay')) return;
    const o = document.createElement('div');
    o.id = 'inventory-overlay';
    o.className = 'hidden';
    o.innerHTML = `
      <div id="inv-frame">
        <header class="inv-header">
          <button class="inv-close" onclick="window.Inventory._close()"
                  aria-label="Fechar" title="Fechar">✕</button>
          <h1 class="inv-title"><b id="inv-titulo">Mochila de <i id="inv-quem"></i></b>
            <span id="inv-sub" class="inv-sub"></span></h1>
        </header>

        <div class="inv-corpo">
          <aside class="inv-esq" aria-label="Grupo">
            <h2 class="inv-secao">De quem</h2>
            <div id="inv-bolsas" class="shp-bolsa inv-bolsas"></div>
            <div id="inv-alerta" class="inv-alerta hidden"></div>
            <div id="inv-sintonia" class="inv-sintonia"></div>
          </aside>
          <section class="inv-corpo-equip" aria-label="Equipado">
            <h2 class="inv-secao">No corpo</h2>
            <div id="inv-slots" class="inv-slots"></div>
          </section>
          <section class="inv-corpo-itens" aria-label="Mochila">
            <h2 class="inv-secao">Na mochila <span id="inv-conta"></span></h2>
            <div id="inv-itens" class="inv-itens"></div>
          </section>
          <div class="inv-painel-fundo" aria-hidden="true"></div>
        </div>

        <div class="inv-rodape">
          <div id="inv-msg" class="inv-msg" aria-live="polite"></div>
          <button class="inv-ficha" onclick="window.Inventory._ficha()">Abrir a ficha</button>
        </div>
      </div>`;
    document.body.appendChild(o);
  }

  // ---- Rede --------------------------------------------------------
  async function api(path, opts) {
    const f = (window.authFetch || fetch);
    const r = await f(`${window.API || ''}${path}`, opts || {});
    return r.json();
  }
  const getState = () =>
    api('/api/inventory/state' + (_quem ? `?personagem=${encodeURIComponent(_quem)}` : ''));
  function doAction(p) {
    return api('/api/inventory/action', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(p),
    });
  }

  // ---- Render ------------------------------------------------------
  // `dono` marca cada moeda para contar quando muda (utils.js, animarNumeros).
  function moedas(m, dono = '') {
    const b = (k, v) => `<b${dono ? ` data-num="${esc(dono)}:${k}"` : ''}>${v}</b>`;
    const p = [];
    if (m.platina) p.push(`${b('platina', m.platina)} pl`);
    if (m.ouro)  p.push(`${b('ouro', m.ouro)} po`);
    if (m.electro) p.push(`${b('electro', m.electro)} pe`);
    if (m.prata) p.push(`${b('prata', m.prata)} pp`);
    if (m.cobre) p.push(`${b('cobre', m.cobre)} pc`);
    return p.length ? p.join(' · ') : `${b('ouro', 0)} po`;
  }

  // Sem a coluna do painel, o item abre dentro do cartão: nenhum vem aberto.
  const estreita = () => window.matchMedia('(max-width: 1000px)').matches;
  const numero = (n) => String(Math.round(n * 100) / 100).replace('.', ',');

  // Um cartão por pessoa do grupo, como na loja: as marcas de 1/3 e 2/3 da
  // barra são onde o peso começa a custar, e é isso que faz dele escolha.
  function bolsas(snap, p) {
    const todos = (snap.bolsas || []);
    q('inv-bolsas').classList.toggle('cheia', todos.length > 3);
    q('inv-bolsas').innerHTML = todos.map(b => {
      const eu = b.nome === p.nome;
      const id = eu ? `inv:${esc(b.nome)}` : '';
      const pct = b.capacidade > 0 ? Math.max(0, Math.min(100, (b.carga / b.capacidade) * 100)) : 0;
      const cls = b.estado_carga === 'imovel' ? ' inv-carga-imovel shp-carga-imovel'
                : (/sobrecarregado/.test(b.estado_carga) ? ' inv-carga-cheia shp-carga-cheia' : '');
      // O motor manda a chave ("muito_sobrecarregado"); a tela escreve a palavra.
      const rotulo = ROTULO_CARGA[b.estado_carga] || b.estado_carga;
      return `<button type="button" class="shp-quem inv-quem-sel${eu ? ' shp-quem-on' : ''}" aria-pressed="${eu}"
                data-nome="${esc(b.nome)}" onclick="window.Inventory._trocar(this.dataset.nome)">
          ${window.Mesa.rosto(b.nome)}
          <span class="shp-quem-nome">${esc(b.nome)}</span>
          <span class="shp-quem-marca">aberta</span>
          <span class="shp-moedas${eu ? ' inv-moedas' : ''}">${moedas(b, id)}</span>
          <span class="shp-carga">
            <span class="shp-carga-topo${eu ? ' inv-carga-topo' : ''}"><span>Carga</span>
              <span class="inv-num"><span${id ? ` data-num="${id}:kg"` : ''}>${b.carga}</span> / ${b.capacidade} kg · <em class="shp-estado${cls.replace(/inv-carga-\w+/, '')}">${esc(rotulo)}</em></span></span>
            <span class="shp-carga-barra">
              <span class="shp-carga-fill${cls}"${id ? ` data-barra="${id}:carga"` : ''} style="width:${pct}%"></span>
              <span class="shp-carga-meio" style="left:33.3%" title="1/3 da capacidade (${b.carga_leve} kg): acima daqui, -3 m"></span>
              <span class="shp-carga-meio" style="left:66.7%" title="2/3 da capacidade (${b.carga_pesada} kg): acima daqui, -6 m e desvantagem"></span>
            </span>
          </span>
        </button>`;
    }).join('');
    window.Mesa.mostrarEscolhido(q('inv-bolsas'));
  }

  // O que o peso está custando agora, e quanto tirar para parar de custar.
  function alerta(p) {
    const c = p.carga, el = q('inv-alerta');
    const passou = (lim) => numero(Math.max(0.1, Math.round((c.kg - lim) * 10) / 10));
    const txt = c.estado === 'imovel'
      ? `${p.nome} não sai do lugar: ${passou(c.capacidade)} kg acima do que aguenta.`
      : (c.estado === 'muito_sobrecarregado'
          ? `${p.nome} está ${passou(c.pesado)} kg acima de 2/3 do limite: anda 6 m a menos por turno e luta com desvantagem.`
          : (c.estado === 'sobrecarregado'
              ? `${p.nome} passou ${passou(c.leve)} kg de 1/3 do limite e anda 3 m a menos por turno.` : ''));
    el.textContent = txt;
    el.classList.toggle('hidden', !txt);
  }

  const ICONE_DO_SLOT = { armadura: 'armadura', escudo: 'escudo', arma_principal: 'espada', arma_secundaria: 'espada',
                          amuleto: 'amuleto', anel_1: 'anel', anel_2: 'anel', capa: 'capa', botas: 'botas',
                          luvas: 'luvas', cabeca: 'cabeca', cinto: 'cinto' };

  // `cabe`: o item aberto entra neste espaço (a opção veio do motor).
  function slot(e, cabe) {
    const ocupado = !!e.item;
    const desenho = ocupado ? window.Mesa.doItem(e.item) : '';
    const icone = window.Mesa.icone(ocupado && desenho !== 'saco' ? desenho : (ICONE_DO_SLOT[e.slot] || 'saco'), 25);
    const disco = cabe
      ? `<button type="button" class="inv-slot-disco inv-slot-por" title="Pôr ${esc(_item)} aqui${cabe.substitui ? `, no lugar de ${esc(cabe.substitui)}` : ''}"
                 onclick="window.Inventory._equipar('${aspas(_item)}','${aspas(e.slot)}')">${icone}</button>`
      : `<span class="inv-slot-disco">${icone}</span>`;
    return `
      <div class="inv-slot${ocupado ? '' : ' inv-slot-vazio'}${cabe ? ' inv-slot-cabe' : ''}" data-slot="${esc(e.slot)}">
        ${disco}
        <span class="inv-slot-rotulo">${esc(e.rotulo)}</span>
        <span class="inv-slot-item">${ocupado ? esc(e.item) : (cabe ? 'cabe aqui' : 'vazio')}</span>
        ${e.detalhe ? `<span class="inv-slot-detalhe">${esc(e.detalhe)}</span>` : ''}
        ${e.fora_da_mochila ? '<span class="inv-slot-aviso" title="Equipado na ficha, mas não está no inventário">fora da mochila</span>' : ''}
        ${ocupado ? `<button class="inv-btn inv-btn-tirar" aria-label="Tirar ${esc(e.item)}" title="Tirar"
                            onclick="window.Inventory._desequipar('${aspas(e.slot)}')">Tirar</button>` : ''}
      </div>`;
  }

  // Botões de usar. Fora do combate: beber em si, dar a outro do grupo. O que
  // não dá para usar aqui (arremesso, efeito desconhecido, em combate) aparece
  // travado com o motivo escrito, e não só no title: no celular não há hover.
  function usos(i) {
    const u = i.uso;
    if (!u) return '';
    const dica = u.detalhe ? ` title="${esc(u.detalhe)}"` : '';
    if ((u.poderes || []).length) return '';      // moram no miolo: poderes()
    if (!u.pode) {
      return `<button class="inv-btn inv-btn-usar" disabled data-travado="1"${dica}>${esc(u.rotulo)}</button>`
        + `<small class="inv-uso-motivo">${esc(u.motivo)}</small>`;
    }
    if (u.efeito !== 'cura' || (u.alvos || []).length <= 1) {
      return `<button class="inv-btn inv-btn-usar"${dica}
                      onclick="window.Inventory._usar('${aspas(i.nome)}','')">${esc(u.rotulo)}</button>`;
    }
    const [eu, ...outros] = u.alvos;
    return `<button class="inv-btn inv-btn-usar"${dica}
                    onclick="window.Inventory._usar('${aspas(i.nome)}','${aspas(eu)}')">${esc(u.rotulo)}</button>`
      + outros.map(n => `<button class="inv-btn inv-btn-dar"${dica}
                    onclick="window.Inventory._usar('${aspas(i.nome)}','${aspas(n)}')">Dar a ${esc(n)}</button>`).join('');
  }

  function poderes(i) {
    const lista = (i.uso || {}).poderes || [];
    return lista.length ? `<div class="inv-poderes">${lista.map(p => poder(i, p)).join('')}</div>` : '';
  }

  // Uma linha por poder do item (rpg/itens_em_uso.py), com o que ele faz: no
  // celular não há `title` para ler. O que o motor resolve age aqui; o que muda
  // a cena vira uma frase no chat, para o Mestre narrar.
  function poder(i, p) {
    const linha = (rotulo, texto, resto, classe = '') =>
      `<button class="inv-btn inv-btn-usar inv-poder ${classe}" ${resto}><b>${esc(rotulo)}</b>`
      + `${classe ? '<em>na cena</em>' : ''}${texto ? `<small>${esc(texto)}</small>` : ''}</button>`;
    if (!p.pode) {
      return linha(p.rotulo, p.detalhe, 'disabled data-travado="1"')
        + `<small class="inv-uso-motivo">${esc(p.motivo)}</small>`;
    }
    if (p.cena) {
      return linha(p.rotulo, p.detalhe,
                   `onclick="window.Inventory._naCena('${aspas(i.nome)}','${aspas(p.rotulo)}')"`, 'inv-btn-cena');
    }
    const clique = (id, alvo) => `onclick="window.Inventory._usar('${aspas(i.nome)}','${aspas(alvo)}','${aspas(id)}')"`;
    const [eu, ...outros] = p.alvos || [];
    const jeitos = (p.modos || []).length ? p.modos.map(m => [m.texto, `${p.id}|${m.id}`]) : [[p.detalhe, p.id]];
    return jeitos.map(([texto, id]) => linha(p.rotulo, texto, clique(id, eu || ''))
      + (outros.length ? `<div class="inv-poder-em">${outros.map(n =>
          `<button class="inv-btn inv-btn-dar" ${clique(id, n)}>em ${esc(n)}</button>`).join('')}</div>` : '')).join('');
  }

  // Escreve a intenção no campo da conversa; quem envia é o jogador.
  function naCena(item, rotulo) {
    const campo = document.getElementById('chat-input');
    if (!campo) return;
    fechar();
    const dele = campo.value.trim();
    const quem = ((_last || {}).grupo || []).length > 1 ? `${_quem} usa` : 'Uso';
    campo.value = `${dele ? dele + ' ' : ''}${quem} ${item}: ${rotulo.toLowerCase()}.`;
    if (typeof autoResize === 'function') autoResize(campo);
    if (typeof focarNoCampo === 'function') focarNoCampo();
    campo.setSelectionRange(campo.value.length, campo.value.length);
  }

  // Sintonizar é um descanso curto (uma hora) com o item; desfazer é de graça.
  function sintonia(i) {
    const s = i.sintonia;
    if (!s) return '';
    if (s.sintonizado) {
      return `<button class="inv-btn inv-btn-dessintonizar" title="Libera uma das vagas de sintonia"
                      onclick="window.Inventory._dessintonizar('${aspas(i.nome)}')">Desfazer sintonia</button>`;
    }
    const dica = s.pode ? 'Uma hora de descanso com o item' : s.motivo;
    return `<button class="inv-btn inv-btn-sintonizar" title="${esc(dica)}" ${s.pode ? '' : 'disabled'}
                    onclick="window.Inventory._sintonizar('${aspas(i.nome)}')">Sintonizar</button>`;
  }

  function item(i, ca) {
    const marcas = [
      i.equipado_em.length ? `<span class="inv-marca inv-marca-equip">${i.equipado_em.map(esc).join(', ')}</span>` : '',
      i.custom ? '<span class="inv-marca" title="Fora do SRD — item próprio da campanha">próprio da campanha</span>' : '',
      i.nome_srd && i.nome_srd.toLowerCase() !== i.nome.toLowerCase()
        ? `<span class="inv-marca inv-marca-srd" title="Nome deste item no SRD de D&amp;D 5e">SRD: ${esc(i.nome_srd)}</span>` : '',
      i.a_identificar ? '<span class="inv-marca inv-marca-identificar">a identificar</span>' : '',
      // Nome mágico, nenhuma descrição: nem o jogador nem o motor sabem o que
      // o item faz. Identificar não resolve (ele não está no SRD) — quem
      // resolve é o mestre, perguntado em cena.
      i.efeito_desconhecido
        ? '<span class="inv-marca inv-marca-sem-efeito" title="Ninguém declarou o que este item faz. Pergunte ao mestre em cena.">efeito não declarado</span>' : '',
      i.sintonia && i.sintonia.sintonizado ? '<span class="inv-marca inv-marca-sintonia">sintonizado</span>' : '',
      i.bolsa && i.bolsa.na_bolsa ? `<span class="inv-marca" title="Dentro da bolsa mágica: não pesa">na ${esc(i.bolsa.bolsa)}</span>` : '',
      i.sintonia && !i.sintonia.sintonizado
        ? '<span class="inv-marca inv-marca-sem-sintonia" title="Este item só faz efeito depois de sintonizado">pede sintonia</span>' : '',
    ].join('');
    const botoes = i.opcoes_de_equipar.map(o => {
      // A prévia é o que torna a troca uma decisão: "CA 12 → 16" ao lado do
      // botão, antes de vestir.
      const previa = o.ca_previa != null && o.ca_previa !== ca
        ? ` <small class="inv-previa">CA ${ca} → ${o.ca_previa}</small>` : '';
      const troca = o.substitui ? ` title="Substitui ${esc(o.substitui)}"` : '';
      return `<button class="inv-btn inv-btn-equipar" data-slot="${esc(o.slot)}"${troca}
                      onclick="window.Inventory._equipar('${aspas(i.nome)}','${aspas(o.slot)}')">`
           + `${esc(o.rotulo)}${previa}</button>`;
    }).join('');
    const on = i.nome === _item;
    const f = i.ficha || {};
    const par = (k, v) => (v ? `<dt>${k}</dt><dd>${esc(v)}</dd>` : '');
    const desenho = window.Mesa.doItem(i.nome, f.tipo);
    // O cartão e o painel são o mesmo elemento: no computador, o miolo do item
    // aberto ocupa a coluna da direita; no celular, abre embaixo do nome.
    return `
      <div class="inv-item${on ? ' inv-item-on' : ''}${i.a_identificar || f.magico ? ' inv-item-magico' : ''}" data-nome="${esc(i.nome)}">
        <div class="inv-item-frente" role="button" tabindex="0" aria-expanded="${on}"
             onclick="window.Inventory._escolher(this.parentNode.dataset.nome)"
             onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();window.Inventory._escolher(this.parentNode.dataset.nome)}">
          <div class="inv-item-cabeca">
            <span class="inv-item-icone">${window.Mesa.icone(desenho, 23)}</span>
            <span class="inv-item-nome">${esc(i.nome)}${i.qtd > 1 ? ` <small>×${i.qtd}</small>` : ''}</span>
          </div>
          <div class="inv-item-pe">
            <span class="inv-item-peso">${numero(i.peso_total)} kg</span>
            ${i.a_identificar ? '<span class="inv-selo inv-selo-roxo">a identificar</span>'
              : (i.equipado_em.length ? '<span class="inv-selo inv-selo-corpo">no corpo</span>'
                : (i.efeito_desconhecido ? '<span class="inv-selo inv-selo-aviso">sem descrição</span>' : ''))}
          </div>
        </div>
        <div class="inv-item-dentro">
          <span class="shp-painel-disco">${window.Mesa.icone(desenho, 42)}</span>
          <h3 class="shp-painel-nome">${esc(i.nome)}</h3>
          ${f.tipo ? `<p class="inv-item-tipo">${esc(f.tipo)}</p>` : ''}
          ${marcas ? `<div class="inv-marcas">${marcas}</div>` : ''}
          <div class="inv-item-miolo">
            ${i.descricao ? `<p class="inv-item-desc">${esc(i.descricao)}</p>` : ''}
            ${i.sintonia && i.sintonia.efeito ? `<p class="inv-item-efeito">${esc(i.sintonia.efeito)}</p>` : ''}
            <dl class="shp-dados">
              ${par('Dano', f.dano)}${par('Defesa', f.defesa)}${par('Alcance', f.alcance)}
              ${par((f.propriedades || []).length > 1 ? 'Propriedades' : 'Propriedade', (f.propriedades || []).join(', '))}
              ${i.qtd > 1 ? par('Quantidade', String(i.qtd)) + par('Peso', `${numero(i.peso)} kg cada`) : ''}
            </dl>
            ${poderes(i)}
          </div>
        <div class="inv-item-acoes">
          ${usos(i)}
          ${botoes}
          ${sintonia(i)}
          ${i.bolsa ? (i.bolsa.na_bolsa
              ? `<button class="inv-btn inv-btn-tirar-bolsa" onclick="window.Inventory._tirar('${aspas(i.nome)}')">Tirar da ${esc(i.bolsa.bolsa)}</button>`
              : `<button class="inv-btn inv-btn-guardar" ${i.bolsa.pode ? '' : 'disabled'} title="${esc(i.bolsa.motivo || 'O que vai dentro não pesa')}"
                         onclick="window.Inventory._guardar('${aspas(i.nome)}')">Guardar na ${esc(i.bolsa.bolsa)}</button>`)
            : ''}
          ${(i.dar_a || []).length ? `<select class="inv-dar" aria-label="Dar a alguém do grupo"
                  onchange="if (this.value) window.Inventory._dar('${aspas(i.nome)}', this.value)">
              <option value="">Dar a…</option>
              ${i.dar_a.map(n => `<option value="${esc(n)}">${esc(n)}</option>`).join('')}
            </select>` : ''}
          ${i.a_identificar ? `<button class="inv-btn inv-btn-identificar"
                                       title="Confere o item no SRD de D&amp;D 5e"
                                       onclick="window.Inventory._identificar('${aspas(i.nome)}', this)">Identificar</button>` : ''}
          <button class="inv-btn inv-btn-largar" title="Largar uma unidade"
                  onclick="window.Inventory._largar('${aspas(i.nome)}')">Largar 1</button>
        </div>
        </div>
      </div>`;
  }

  function render(snap) {
    _last = snap || {};
    ensureDom();
    const p = _last.personagem;
    if (!p) {
      q('inv-titulo').firstChild.textContent = 'A Mochila';
      ['inv-quem', 'inv-sub', 'inv-conta', 'inv-alerta'].forEach(id => { q(id).textContent = ''; });
      ['inv-bolsas', 'inv-slots', 'inv-sintonia'].forEach(id => { q(id).innerHTML = ''; });
      window.Mesa.placa(document.querySelector('#inv-frame .inv-title'), '');
      q('inv-itens').innerHTML = '<div class="inv-vazio">Nenhum personagem com ficha no grupo.</div>';
      return;
    }
    window.Mesa.grupo(_last.grupo || []);
    window.Mesa.placa(document.querySelector('#inv-frame .inv-title'), p.nome);
    q('inv-titulo').firstChild.textContent = 'Mochila de ';
    q('inv-quem').textContent = p.nome;
    q('inv-sub').innerHTML = `<span class="inv-classe">${esc(p.classe)}</span> · nível ${p.nivel} · FOR ${p.forca}`;
    bolsas(_last, p);
    alerta(p);

    if (!p.itens.some(i => i.nome === _item)) _item = estreita() ? '' : (p.itens[0] || {}).nome || '';
    const aberto = p.itens.find(i => i.nome === _item);
    const cabe = (nome) => ((aberto || {}).opcoes_de_equipar || []).find(o => o.slot === nome);
    const s = p.sintonizados || { usados: 0, limite: 3 };
    // Os doze espaços, vazios inclusive: escondidos, o jogador não sabia que
    // tinha onde pôr o anel ou as botas.
    q('inv-slots').innerHTML = `<div class="inv-peao">${window.Mesa.peao(p.nome)}
        <div class="inv-ca" title="Classe de Armadura"><span class="inv-ca-rotulo">CA</span><span class="inv-ca-num" id="inv-ca-num" data-num="inv:${esc(p.nome)}:ca">${p.ca}</span></div></div>`
      + p.equipados.map(e => slot(e, cabe(e.slot))).join('');
    q('inv-sintonia').innerHTML = `<h3 class="inv-secao">Sintonia</h3>
      <div class="inv-sintonia-conta" title="Itens mágicos sintonizados (no máximo ${s.limite})">${
        Array.from({ length: s.limite }, (_, k) => `<i class="${k < s.usados ? 'cheia' : ''}"></i>`).join('')
      }<span>Sintonia: ${s.usados}/${s.limite}</span></div>
      <p>Alguns itens mágicos só funcionam sintonizados, até ${s.limite} por herói.</p>`;
    const n = p.itens.length;
    q('inv-conta').textContent = n ? `${n} ${n === 1 ? 'item' : 'itens'} · ${numero(p.carga.kg)} kg` : '';
    const topo = q('inv-itens').scrollTop;
    q('inv-itens').innerHTML = n
      ? p.itens.map(i => item(i, p.ca)).join('')
      : '<div class="inv-vazio">Mochila vazia.</div>';
    q('inv-itens').scrollTop = topo;
    // Um redesenho vindo da fila (o mestre mexeu no inventário) no meio de
    // uma ação não pode reabilitar os botões antes da resposta chegar.
    ocupar(_busy);
    // A CA, a carga e as moedas contam até o valor novo ao equipar, usar, dar.
    if (window.animarNumeros) window.animarNumeros(q('inventory-overlay'));
  }

  // ---- Sincronia ---------------------------------------------------
  // Não abre sozinha. A fila só a redesenha enquanto aberta, para o que o
  // mestre mudar no chat (saque, compra) aparecer na hora.
  async function sync() {
    if (!_open) return;
    try { render(await getState()); } catch (_) { /* nunca derruba o turno */ }
  }

  function abrir(nome) {
    ensureDom();
    if (nome) _quem = nome;
    q('inventory-overlay').classList.remove('hidden');
    document.body.classList.add('inventory-on');
    _open = true;
    mensagem('', true);
    getState().then(render).catch(() => mensagem('Falha de conexão.', false));
  }

  function fechar() {
    const el = q('inventory-overlay');
    if (el) el.classList.add('hidden');
    document.body.classList.remove('inventory-on');
    _open = false;
    window.dispatchEvent(new Event('rpg:tela-fechou'));
  }

  function mensagem(txt, ok, carregando) {
    const el = q('inv-msg');
    if (!el) return;
    el.textContent = txt || '';
    el.classList.toggle('inv-msg-erro', !ok);
    el.classList.toggle('inv-msg-carregando', !!carregando);
  }

  function escolher(nome) {
    // No celular, tocar de novo fecha.
    _item = (estreita() && _item === nome) ? '' : nome;
    if (!_busy) render(_last);
  }

  // Enquanto uma ação está no ar, a tela inteira espera. Antes o clique extra
  // era só ignorado em silêncio (_busy), e na identificação — que vai ao
  // Open5e e pode levar segundos — o botão parecia não fazer nada.
  function ocupar(ligado) {
    const frame = q('inv-frame');
    if (!frame) return;
    frame.classList.toggle('inv-ocupado', ligado);
    frame.setAttribute('aria-busy', ligado ? 'true' : 'false');
    // O que o motor travou (data-travado) continua travado depois da espera.
    frame.querySelectorAll('.inv-btn, .inv-quem-sel').forEach(b => {
      b.disabled = ligado || b.dataset.travado === '1';
    });
  }

  function destacarItem(nome) {
    const el = [...document.querySelectorAll('#inv-itens .inv-item')]
      .find(x => x.dataset.nome === nome);
    if (!el) return;
    el.classList.add('inv-item-destaque');
    try { el.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); } catch (_) { el.scrollIntoView(false); }
    setTimeout(() => el.classList.remove('inv-item-destaque'), 2600);
  }

  // A frase do resultado sai dos dados (`resultado`), não do texto do mestre.
  function fraseDaIdentificacao(r) {
    if (!r.encontrado) {
      return `${r.como ? r.como + ' ' : ''}${r.item} não está no SRD de D&D 5e: ficou marcado como item próprio da campanha.`;
    }
    const detalhes = [r.tipo, r.raridade, r.sintonizacao ? 'requer sintonização' : '']
      .filter(Boolean).join(', ');
    const nome = r.revelado_de
      ? `${r.revelado_de} é, na verdade, ${r.item}`
      : (r.nome_srd && r.nome_srd.toLowerCase() !== r.item.toLowerCase()
          ? `${r.item} é ${r.nome_srd} no SRD` : `${r.item} está no SRD`);
    return `${r.como ? r.como + ' ' : ''}${nome}${detalhes ? ` (${detalhes})` : ''}.`;
  }

  async function agir(payload, opts) {
    if (_busy) return;
    const p = _last.personagem || {};
    if (!p.nome) return;
    opts = opts || {};
    _busy = true;
    ocupar(true);
    if (opts.aoComecar) opts.aoComecar();
    // De onde o item sai: do corpo, ao tirar; da lista, no resto.
    const vestido = payload.action === 'desequipar' && (p.equipados || []).find(e => e.slot === payload.slot);
    const foto = !window.Anim ? null : vestido ? window.Anim.fotoDoItem('#inventory-overlay', '.inv-slot', payload.slot, 'slot')
      : window.Anim.fotoDoItem('#inventory-overlay', '.inv-item', payload.item);
    try {
      const res = await doAction({ char: p.nome, ...payload });
      _busy = false;
      if (!res) { ocupar(false); return; }
      const texto = (res.message || '').replace(/\*\*/g, '').split('\n').filter(Boolean);
      if (res.resultado && res.ok !== false) {
        mensagem(fraseDaIdentificacao(res.resultado), true);
      } else {
        // A primeira linha diz o que aconteceu; a da CA, quando houver, é a
        // que o jogador quer ver.
        const linhaCa = texto.find(l => /CA:?\s*\d+\s*→/.test(l));
        mensagem([texto[0], linhaCa && linhaCa !== texto[0] ? linhaCa.trim() : ''].filter(Boolean).join(' '),
                 res.ok !== false);
      }
      if (res.snapshot) render(res.snapshot); else ocupar(false);
      if (payload.item && payload.action === 'identificar') destacarItem(payload.item);
      if (window.Anim && res.ok !== false) {
        if (payload.action === 'equipar') window.Anim.vestiu(foto, payload.item);
        else if (payload.action === 'usar' && /cura|recuper|vida|PV/i.test(texto[0] || '')) window.Anim.bebeu();
        else window.Anim.mexeu(payload.action, foto, vestido ? vestido.item : payload.item, payload.alvo);
      }
      if (res.ok !== false && typeof window.refreshMemory === 'function') window.refreshMemory();
    } catch (_) {
      _busy = false;
      ocupar(false);
      if (opts.aoFalhar) opts.aoFalhar();
      mensagem('Falha de conexão.', false);
    }
  }

  function identificar(item, botao) {
    agir({ action: 'identificar', item }, {
      aoComecar: () => {
        if (botao) {
          botao.dataset.rotulo = botao.textContent;
          botao.textContent = 'Consultando…';
          botao.classList.add('inv-btn-consultando');
          const card = botao.closest('.inv-item');
          if (card) card.classList.add('inv-item-consultando');
        }
        mensagem(`Consultando o SRD de D&D 5e para ${item}…`, true, true);
      },
      aoFalhar: () => {
        if (!botao) return;
        botao.textContent = botao.dataset.rotulo || 'Identificar';
        botao.classList.remove('inv-btn-consultando');
        const card = botao.closest('.inv-item');
        if (card) card.classList.remove('inv-item-consultando');
      },
    });
  }

  window.Inventory = {
    sync,
    _abrir: abrir,
    _close: fechar,
    _escolher: escolher,
    _ficha: () => {
      const nome = (_last.personagem || {}).nome;
      if (!nome || !window.Herois) return;
      fechar();
      window.Herois._abrir(nome);
    },
    _trocar: (n) => { _quem = n; _item = ''; getState().then(render).catch(() => {}); },
    _equipar: (item, slot) => agir({ action: 'equipar', item, slot }),
    _desequipar: (slot) => agir({ action: 'desequipar', slot }),
    _largar: (item) => agir({ action: 'largar', item }),
    _usar: (item, alvo, poder) => agir({ action: 'usar', item, alvo, slot: poder || '' }),
    _naCena: naCena,
    _identificar: identificar,
    _sintonizar: (item) => agir({ action: 'sintonizar', item }),
    _dar: (item, alvo) => agir({ action: 'dar', item, alvo }),
    _guardar: (item) => agir({ action: 'guardar', item }),
    _tirar: (item) => agir({ action: 'tirar', item }),
    _dessintonizar: (item) => agir({ action: 'dessintonizar', item }),
  };

  document.addEventListener('DOMContentLoaded', () => { ensureDom(); });
})();
