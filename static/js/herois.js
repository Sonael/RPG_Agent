// ═══════════════════════════════════════════════════════════════════
//  herois.js — Ficha do herói (leitura)
//
//  Abre ao clicar no cartão de um membro do grupo. Mostra tudo o que o
//  jogador precisa para decidir e rolar: vida, CA, iniciativa, atributos e
//  salvaguardas, perícias, ataques, habilidades, equipamento e estado.
//
//  REGRA DE OURO, a mesma das outras telas: nenhuma regra de jogo aqui. Todo
//  bônus vem pronto do motor (tools_dnd.hero_snapshot via /api/heroes/sheet),
//  com as mesmas contas de attack_roll e make_skill_check. A tela não soma nem
//  grava nada: nível e escolhas mudam na tela de nível, itens na Mochila,
//  magias no Grimório, e erro de ficha no editor ("Corrigir ficha").
//
//  Como a Mochila, não abre sozinha; aberta, a fila de telas a redesenha.
// ═══════════════════════════════════════════════════════════════════
(function () {
  'use strict';

  let _open = false;
  let _quem = '';
  let _last = {};

  const esc = (s) => (window.escapeHtml ? window.escapeHtml(s) : String(s == null ? '' : s));
  const q = (id) => document.getElementById(id);
  const aspas = (s) => esc(s).replace(/'/g, "\\'");
  const maiuscula = (s) => { s = String(s || ''); return s.charAt(0).toUpperCase() + s.slice(1); };

  function ensureDom() {
    if (q('heroi-overlay')) return;
    const o = document.createElement('div');
    o.id = 'heroi-overlay';
    o.className = 'hidden';
    o.innerHTML = `
      <div id="hro-frame" role="dialog" aria-modal="true" aria-labelledby="hro-nome">
        <header class="lcl-header">
          <button class="lcl-close" onclick="window.Herois._fechar()"
                  aria-label="Fechar" title="Fechar">✕</button>
          <h1 class="lcl-title"><b id="hro-nome">—</b>
            <span id="hro-sub" class="lcl-tipo hro-sub"></span></h1>
        </header>

        <div class="hro-corpo">
          <aside class="hro-esq" aria-label="Grupo">
            <div id="hro-grupo-bloco">
              <h2 class="lcl-secao">Grupo</h2>
              <div id="hro-grupo" class="hro-grupo"></div>
            </div>
            <div id="hro-quem-bloco" class="hro-cartao">
              <h2 class="lcl-secao">Quem é</h2>
              <div id="hro-quem"></div>
            </div>
            <div id="hro-relacao-bloco" class="hro-cartao hidden">
              <h2 class="lcl-secao" id="hro-relacao-titulo">Relações</h2>
              <div id="hro-relacao"></div>
            </div>
          </aside>

          <section class="hro-meio" aria-label="Atributos, combate e equipamento">
            <div class="hro-topo">
              <div class="hro-retrato">
                <div id="hro-rosto" class="hro-rosto"></div>
                <div id="hro-vida" class="hro-vida"></div>
                <div id="hro-xp" class="hro-xp"></div>
              </div>
              <div id="hro-atributos" class="hro-atributos"></div>
            </div>
            <div id="hro-estado" class="hro-estado"></div>
            <div id="hro-recursos" class="hro-recursos" aria-label="Recursos"></div>
            <div class="hro-pares">
              <div>
                <h2 class="lcl-secao">Ataques</h2>
                <div id="hro-ataques" class="lcl-lista"></div>
              </div>
              <div>
                <h2 class="lcl-secao">Habilidades</h2>
                <div id="hro-habilidades" class="lcl-lista"></div>
              </div>
            </div>
            <h2 class="lcl-secao">Equipamento</h2>
            <div id="hro-equipamento"></div>
          </section>

          <aside class="hro-dir" aria-label="Perícias">
            <h2 class="hro-dir-titulo">Perícias</h2>
            <div id="hro-pericias" class="hro-pericias"></div>
          </aside>
        </div>

        <div class="lcl-rodape">
          <div id="hro-msg" class="lcl-msg" aria-live="polite"></div>
          <button id="hro-nivel" class="lcl-btn lcl-btn-ir hidden"
                  onclick="window.Herois._tela('nivel')">Subir de nível</button>
          <button id="hro-grimorio" class="lcl-btn lcl-btn-sec hidden"
                  onclick="window.Herois._tela('grimorio')">Grimório</button>
          <button id="hro-corrigir" class="lcl-btn lcl-btn-sec"
                  onclick="window.Herois._corrigir()"
                  title="Abre o editor da ficha, para corrigir um erro">Corrigir a ficha</button>
          <button id="hro-mochila" class="lcl-btn lcl-btn-ir"
                  onclick="window.Herois._tela('mochila')">Abrir a mochila</button>
        </div>
      </div>`;
    o.addEventListener('click', (e) => { if (e.target === o) fechar(); });
    document.body.appendChild(o);
  }

  async function getState() {
    const f = (window.authFetch || fetch);
    const r = await f(`${window.API || ''}/api/heroes/sheet?personagem=${encodeURIComponent(_quem || '')}`);
    return r.json();
  }

  // ---- Render ------------------------------------------------------
  function estado(p) {
    const marcas = [];
    if (p.testes_de_morte) {
      marcas.push(`<span class="hro-marca hro-marca-perigo">Caído: ${p.testes_de_morte.sucessos} sucesso(s),`
        + ` ${p.testes_de_morte.falhas} falha(s) nos testes de morte</span>`);
    }
    (p.condicoes || []).forEach(c => marcas.push(
      `<span class="hro-marca hro-marca-perigo">${esc(maiuscula(c.nome))}${c.duracao ? ` (${c.duracao} turno${c.duracao === 1 ? '' : 's'})` : ''}</span>`));
    if (p.exaustao) marcas.push(`<span class="hro-marca hro-marca-perigo">Exaustão ${p.exaustao}</span>`);
    if (p.concentracao) marcas.push(`<span class="hro-marca">Concentrado em ${esc(p.concentracao)}</span>`);
    (p.efeitos || []).forEach(e => marcas.push(
      `<span class="hro-marca hro-marca-efeito" title="Efeito de item até o fim do combate">${esc(e)}</span>`));
    if (p.carga && p.carga.estado !== 'livre') {
      marcas.push(`<span class="hro-marca hro-marca-perigo">${p.carga.estado === 'imovel' ? 'Imóvel' : (p.carga.estado === 'muito_sobrecarregado' ? 'Muito sobrecarregado' : 'Sobrecarregado')}</span>`);
    }
    return marcas.join('');
  }

  // 9 → "9 m"; 7.5 → "7,5 m", que é como a mesa fala.
  function metros(v) {
    return String(Math.round(Number(v) * 10) / 10).replace('.', ',') + ' m';
  }

  function recurso(rotulo, valor, detalhe, cls) {
    return `<div class="hro-recurso ${cls || ''}">
      <span class="hro-recurso-rotulo">${rotulo}</span>
      <span class="hro-recurso-valor">${valor}</span>
      ${detalhe ? `<span class="hro-recurso-detalhe">${detalhe}</span>` : ''}
    </div>`;
  }

  // O rosto grande com o nível e a defesa, e a vida logo embaixo.
  function rosto(p) {
    return window.Mesa.rosto(p.nome, `<span class="hro-nivel-selo" title="Nível"><i>${p.nivel}</i></span>
      <span class="hro-ca" title="Classe de Armadura"><small>CA</small>${p.ca}</span>`, 'hro-rosto-grande');
  }
  function vida(p) {
    const v = p.vida;
    const pct = (a, b) => (b > 0 ? Math.max(0, Math.min(100, (a / b) * 100)) : 0);
    const notas = [
      v.temp ? `+${v.temp} temporários` : '',
      v.teto < v.max ? `teto ${v.teto} pela exaustão` : '',
    ].filter(Boolean).join(' · ');
    const tom = pct(v.atual, v.max) <= 25 ? ' critica' : (pct(v.atual, v.max) <= 50 ? ' baixa' : '');
    return `<div class="hro-barra${tom}"><span style="width:${pct(v.atual, v.max)}%"></span><b>Vida ${v.atual}/${v.max}</b></div>
      ${notas ? `<p class="hro-vida-nota">${esc(notas)}</p>` : ''}
      ${p.mana.max ? `<div class="hro-barra hro-barra-mana"><span style="width:${pct(p.mana.atual, p.mana.max)}%"></span><b>Mana ${p.mana.atual}/${p.mana.max}</b></div>` : ''}`;
  }

  function grupo(d, p) {
    const todos = d.vidas || [];
    const barra = (nome, a, b, cls) => (b ? `<span class="hro-mini-linha"><i>${nome}</i><span class="hro-mini-trilho ${cls}"><span style="width:${Math.max(0, Math.min(100, a / b * 100))}%"></span></span><em>${a}/${b}</em></span>` : '');
    return todos.map(x => `
      <button type="button" class="hro-quem-sel${x.nome === p.nome ? ' on' : ''}" aria-pressed="${x.nome === p.nome}"
              data-nome="${esc(x.nome)}" onclick="window.Herois._trocar(this.dataset.nome)">
        ${window.Mesa.rosto(x.nome)}
        <span class="hro-quem-nome">${esc(x.nome)}</span>
        ${barra('Vida', x.vida, x.vida_max, '')}${barra('Mana', x.mana, x.mana_max, 'mana')}
      </button>`).join('');
  }

  function recursos(p) {
    return [
      recurso('Iniciativa', p.iniciativa),
      recurso('Proficiência', p.proficiencia),
      recurso('Percepção passiva', p.percepcao_passiva),
      // Quem conjura precisa dos dois números em toda magia com salvaguarda
      // ou ataque; quem não conjura não vê linha vazia.
      p.conjuracao ? recurso('CD de magia', p.conjuracao.cd, p.conjuracao.sigla) : '',
      p.conjuracao ? recurso('Ataque mágico', esc(p.conjuracao.ataque), p.conjuracao.sigla) : '',
      recurso('Deslocamento', esc(metros(p.deslocamento.metros)),
              esc((p.deslocamento.notas || []).join(' · '))),
      recurso('Dados de vida', `${p.dados_de_vida.restantes}/${p.dados_de_vida.max}`, p.dados_de_vida.dado),
    ].join('');
  }

  function atributos(p) {
    return p.atributos.map(a => `
      <div class="hro-atributo" data-sigla="${esc(a.sigla)}">
        <span class="hro-atributo-mod">${esc(a.mod)}</span>
        <span class="hro-atributo-sigla">${esc(a.nome)}</span>
        <span class="hro-atributo-valor">valor ${a.valor}</span>
        <span class="hro-atributo-save ${a.salvaguarda_proficiente ? 'hro-prof' : ''}"
              title="${a.salvaguarda_proficiente ? 'Salvaguarda da classe: soma a proficiência' : 'Salvaguarda'}"><i></i>salv. ${esc(a.salvaguarda)}</span>
      </div>`).join('');
  }

  // As treinadas primeiro, da maior para a menor: é nelas que o jogador aposta.
  function pericias(p) {
    const valor = (x) => parseInt(String(x.bonus).replace('−', '-'), 10) || 0;
    const linha = (x) => `
      <div class="hro-pericia ${x.proficiente ? 'hro-prof' : ''}" data-pericia="${esc(x.nome)}">
        <span class="hro-pericia-bonus">${esc(x.bonus)}</span>
        <span class="hro-pericia-nome">${esc(maiuscula(x.nome))}</span>
        <span class="hro-pericia-sigla">${esc(x.sigla)}</span>
      </div>`;
    const ordem = [...p.pericias].sort((a, b) => valor(b) - valor(a));
    const parte = (titulo, dica, l) => (l.length
      ? `<h3 class="lcl-secao" title="${dica}">${titulo}</h3>${l.map(linha).join('')}` : '');
    return parte('Treinadas', 'Somam a proficiência', ordem.filter(x => x.proficiente))
      + parte('As outras', 'Só o atributo', ordem.filter(x => !x.proficiente));
  }

  function ataques(p) {
    if (!p.ataques.length) return '<div class="lcl-vazio">Nenhuma arma equipada.</div>';
    return p.ataques.map(a => `
      <div class="lcl-item hro-ataque">
        <span class="shp-item-icone">${window.Mesa.icone(window.Mesa.doItem(a.arma, 'arma'), 25)}</span>
        <span class="lcl-item-nome">${esc(maiuscula(a.arma))}</span>
        <span class="hro-ataque-alcance">${esc(a.alcance)}</span>
        <div class="hro-ataque-numeros">
          <span><small>acerto</small> <b>${esc(a.acerto)}</b></span>
          <span><small>dano</small> ${a.dano ? `<b>${esc(a.dano)}</b>${a.tipo ? ` ${esc(a.tipo)}` : ''}`
            : `${a.tipo ? esc(a.tipo) : '—'} <small title="O dado desta arma não está no SRD: o mestre informa na hora">(dado do mestre)</small>`}</span>
          <span><small>atributo</small> ${esc(a.atributo)}</span>
        </div>
        ${a.notas.length ? `<p class="lcl-item-desc">${a.notas.map(esc).join(' · ')}</p>` : ''}
      </div>`).join('');
  }

  function habilidades(p) {
    if (!p.habilidades.length) return '<div class="lcl-vazio">Nenhuma habilidade.</div>';
    return p.habilidades.map(h => `
      <details class="lcl-item hro-habilidade">
        <summary class="lcl-item-cabeca">
          <span class="lcl-item-nome">${esc(h.nome)}</span>
          ${h.custo_mana ? `<span class="lcl-marca">${h.custo_mana} mana</span>` : ''}
          ${h.dado ? `<span class="lcl-marca">${esc(h.dado)}</span>` : ''}
        </summary>
        ${h.descricao ? `<p class="lcl-item-desc">${esc(h.descricao)}</p>` : ''}
      </details>`).join('');
  }

  function equipamento(p) {
    const slots = p.equipados.map(e => `
      <div class="hro-slot"><span class="hro-slot-rotulo">${esc(e.rotulo)}</span>
        <span class="hro-slot-item">${e.item ? esc(maiuscula(e.item)) : '<i>vazio</i>'}</span></div>`).join('');
    const m = p.moedas;
    const d = p.defesas;
    const defesas = [
      d.resistencias.length ? `Resistência: ${d.resistencias.map(esc).join(', ')}` : '',
      d.imunidades.length ? `Imunidade: ${d.imunidades.map(esc).join(', ')}` : '',
      d.vulnerabilidades.length ? `Vulnerabilidade: ${d.vulnerabilidades.map(esc).join(', ')}` : '',
    ].filter(Boolean);
    return `<div class="hro-slots">${slots}</div>
      <p class="hro-linha">${m.platina ? `${m.platina} pl · ` : ''}${m.ouro} po${m.electro ? ` · ${m.electro} pe` : ''} · ${m.prata} pp · ${m.cobre} pc
        · ${p.itens} ${p.itens === 1 ? 'item' : 'itens'} na mochila
        · carga ${p.carga.kg}/${p.carga.capacidade} kg</p>
      ${defesas.length ? `<p class="hro-linha">${defesas.join(' · ')}</p>` : ''}`;
  }

  function render(d) {
    _last = d || {};
    ensureDom();
    const p = _last.personagem;
    if (!p) {
      q('hro-nome').textContent = _quem || 'Herói';
      window.Mesa.placa(document.querySelector('#hro-frame .lcl-title'), '');
      ['hro-sub', 'hro-grupo', 'hro-rosto', 'hro-vida', 'hro-xp', 'hro-estado', 'hro-recursos', 'hro-atributos', 'hro-pericias',
       'hro-ataques', 'hro-habilidades', 'hro-equipamento', 'hro-quem'].forEach(id => { q(id).innerHTML = ''; });
      mensagem('Este personagem não é do grupo ou não tem ficha.', true);
      return;
    }
    _quem = p.nome;
    const nomes = _last.grupo || [];
    window.Mesa.grupo(nomes);
    window.Mesa.placa(document.querySelector('#hro-frame .lcl-title'), p.nome);
    q('hro-nome').textContent = p.nome;
    q('hro-sub').textContent = `${maiuscula(p.raca)} · ${maiuscula(p.classe)} · nível ${p.nivel}`;
    q('hro-grupo-bloco').classList.toggle('so-um', nomes.length < 2);
    q('hro-grupo').classList.toggle('cheio', nomes.length > 3);
    q('hro-grupo').innerHTML = grupo(_last, p); window.Mesa.mostrarEscolhido(q('hro-grupo'));
    q('hro-rosto').innerHTML = rosto(p);
    q('hro-vida').innerHTML = vida(p);
    q('hro-xp').innerHTML = `
      <div class="hro-xp-trilho"><div class="hro-xp-fill" style="width:${p.xp_pct}%"></div></div>
      <span>${p.nivel >= 20 ? `${p.xp} XP · nível máximo` : `${p.xp} de ${p.xp_proximo} XP para o nível ${p.nivel + 1}`}</span>`;
    q('hro-estado').innerHTML = estado(p);
    q('hro-recursos').innerHTML = recursos(p);
    q('hro-atributos').innerHTML = atributos(p);
    q('hro-pericias').innerHTML = pericias(p);
    q('hro-ataques').innerHTML = ataques(p);
    q('hro-habilidades').innerHTML = habilidades(p);
    q('hro-equipamento').innerHTML = equipamento(p);
    const quem = [p.descricao, p.tracos ? `Traços: ${p.tracos}` : ''].filter(Boolean);
    q('hro-quem-bloco').classList.toggle('hidden', !quem.length);
    q('hro-quem').innerHTML = quem.map(t => `<p class="lcl-desc">${esc(t)}</p>`).join('');

    const nivel = q('hro-nivel');
    nivel.classList.toggle('hidden', !(p.pode_subir || p.escolhas_pendentes));
    nivel.textContent = p.pode_subir ? 'Subir de nível' : 'Escolhas de nível';
    q('hro-grimorio').classList.toggle('hidden', !p.conjura);
    mensagem('');
  }

  function mensagem(txt, erro) {
    const el = q('hro-msg');
    if (!el) return;
    el.textContent = txt || '';
    el.classList.toggle('lcl-msg-erro', !!erro);
  }

  // ---- Abrir / fechar ----------------------------------------------
  async function abrir(nome) {
    ensureDom();
    if (nome) _quem = nome;
    if (!_open) {
      q('heroi-overlay').classList.remove('hidden');
      document.body.classList.add('heroi-on');
      _open = true;
    }
    mensagem('Carregando…');
    try {
      render(await getState());
      relacoes();
    } catch (_) {
      mensagem('Falha de conexão.', true);
    }
  }

  // Uma linha do resumo: quem, a faixa, o número e a barra de -100 a 100. O
  // motivo fica embaixo, em duas linhas no máximo: inteiro, ele era um bloco
  // de texto em que não se achava o número.
  function laco(figura, quem, faixa, valor, motivo) {
    const pos = Math.max(0, Math.min(100, (valor + 100) / 2));
    return `
      <div class="hro-laco" data-tom="${window.Mesa.tom(valor)}">
        ${figura}
        <span class="hro-laco-quem">${esc(quem)}</span>
        <span class="hro-laco-valor">${valor >= 0 ? '+' : ''}${valor}</span>
        <span class="hro-laco-faixa">${esc(faixa)}</span>
        <div class="psn-barra" role="img" aria-label="${esc(quem)}: ${valor} de -100 a 100">
          <div class="psn-barra-meio"></div>
          <div class="psn-barra-marca" style="left:${pos}%"></div>
        </div>
        ${motivo ? `<p class="hro-laco-motivo" title="${esc(motivo)}">${esc(motivo)}</p>` : ''}
      </div>`;
  }

  // A ficha do companheiro é ESTA tela (o índice manda quem tem ficha para
  // cá), e ela não dizia nada sobre a relação: o jogador só via isso na tela
  // do Mundo. Aqui vai o resumo — atitude com o grupo, lealdade e o que ele
  // sente por cada um — e o botão que leva ao lugar onde se ajusta.
  async function relacoes() {
    const bloco = q('hro-relacao-bloco');
    if (!bloco) return;
    bloco.classList.add('hidden');
    try {
      const f = (window.authFetch || fetch);
      const r = await f(`${window.API || ''}/api/characters/sheet?nome=${encodeURIComponent(_quem)}`);
      const d = await r.json();
      if (!d || !d.existe) return;

      const partes = [];
      const disco = (id) => `<span class="hro-laco-disco">${window.Mesa.icone(id, 20)}</span>`;
      if (d.atitude) {
        partes.push(laco(disco('peao'), 'Pelo grupo', d.atitude.rotulo, d.atitude.valor));
      }
      if (d.laco && d.laco.lealdade) {
        partes.push(laco(disco('coracao'), 'Lealdade', d.laco.lealdade.faixa, d.laco.lealdade.valor));
      }
      const todos = d.entre || [];
      todos.slice(0, 4).forEach(rel => {
        partes.push(laco(window.Mesa.rosto(rel.nome), `Por ${rel.nome}`, rel.rotulo, rel.valor, rel.motivo));
      });
      if (!partes.length) return;
      const resto = todos.length - 4;
      if (resto > 0) partes.push(`<p class="hro-laco-mais">E por mais ${resto} ${resto === 1 ? 'pessoa' : 'pessoas'}.</p>`);
      q('hro-relacao-titulo').textContent = `O que ${_quem} sente`;

      partes.push(`<button class="lcl-btn lcl-btn-sec" onclick="window.Herois._relacoes()"
                    title="Abrir a ficha de relação, onde dá para ajustar">Relações de ${esc(_quem)}</button>`);
      q('hro-relacao').innerHTML = partes.join('');
      bloco.classList.remove('hidden');
    } catch (_) {
      // Relação é informação extra: se não veio, a ficha continua inteira.
    }
  }

  function fechar() {
    const el = q('heroi-overlay');
    if (el) el.classList.add('hidden');
    document.body.classList.remove('heroi-on');
    _open = false;
    window.dispatchEvent(new Event('rpg:tela-fechou'));
  }

  // Aberta, redesenha com o que o mestre mudou no chat (dano, XP, item).
  async function sync() {
    if (!_open) return;
    try { render(await getState()); } catch (_) { /* nunca derruba o turno */ }
  }

  function tela(qual) {
    const nome = _quem;
    fechar();
    if (qual === 'mochila' && window.Inventory) window.Inventory._abrir(nome);
    if (qual === 'grimorio' && window.Grimoire) window.Grimoire._abrir(nome);
    if (qual === 'nivel' && window.LevelUp) { window.LevelUp._trocar(nome); window.LevelUp._abrir(); }
  }

  function corrigir() {
    const mem = window._lastMem || {};
    const alvo = (_quem || '').toLowerCase();
    const lista = mem.party || [];
    const i = lista.findIndex(c => (c.name || '').toLowerCase() === alvo);
    if (i < 0 || typeof window.openEditModal !== 'function') return;
    fechar();
    window.openEditModal('character', alvo, lista[i]);
  }

  window.Herois = {
    sync,
    _abrir: abrir,
    _fechar: fechar,
    _trocar: (n) => { _quem = n; getState().then(render).then(relacoes).catch(() => {}); },
    _relacoes: () => { const quem = _quem; fechar(); if (window.Personagens) window.Personagens._abrir(quem); },
    _tela: tela,
    _corrigir: corrigir,
    _estado: () => _last,
  };

  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && _open) fechar(); });
  document.addEventListener('DOMContentLoaded', () => { ensureDom(); });
})();
