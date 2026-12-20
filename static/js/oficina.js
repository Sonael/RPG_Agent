// ═══════════════════════════════════════
//  oficina.js: as peças das telas de criar e editar
// ═══════════════════════════════════════
//
// Nova campanha, Editar campanha, Importar (menu.js), o Editar de dentro do
// jogo (game.js) e o guia são a mesma mesa vista da oficina. Aqui ficam os
// desenhos que elas repetem: os gêneros em hexágono, a trilha dos passos, o
// elenco ao lado da ficha, as listas de magias. Nenhuma regra do jogo mora
// aqui; quem grava continua sendo o menu.js e o game.js.
//
// O estilo é o tabuleiro-editores.css, com o prefixo of-.
window.Oficina = (() => {
  const esc = (s) => escapeHtml(s == null ? '' : String(s));
  const ic = (id, tam = 20) => window.Mesa.icone(id, tam);

  // ── Os gêneros ─────────────────────────────────────────────────────────
  // Na mesma arrumação do mundo do login: 2, 3 e 2 peças. A posição é em
  // larguras de peça, a partir do centro.
  const GENEROS = [
    ['dark_fantasy', 'Dark fantasy', -.5, 0], ['scifi', 'Sci-fi', .5, 0],
    ['romance', 'Romance', -1, 1], ['fantasia', 'Fantasia', 0, 1], ['faroeste', 'Faroeste', 1, 1],
    ['horror', 'Horror', -.5, 2], ['misterio', 'Mistério', .5, 2],
  ];
  const nomeDoGenero = (g) => (GENEROS.find(x => x[0] === g) || GENEROS[3])[1];

  // `classe` entra em cada peça (a importação usa .import-tab).
  function colmeia(chamada, classe = '') {
    return GENEROS.map(([g, nome, x, y], i) => `
      <button type="button" class="of-hex ${classe}" data-genero="${g}"${classe ? ` data-theme="${g}"` : ''} data-i="${i}" aria-pressed="false"
              style="--x:${x};--y:${y};--i:${i}" onclick="${chamada(g)}">
        ${window.Pecas.svg(g, undefined, { anel: true })}<span>${nome}</span></button>`).join('');
  }

  // Os dois <select> continuam guardando a escolha (é deles que a criação e o
  // salvar leem); quem se vê são as peças e os cartões das regras.
  const REGRAS = [
    ['dnd', 'D&D 5e', 'Fichas, dados, combate e lojas', 'escudo'],
    ['livre', 'Narrativa livre', 'Só a história, sem fichas', 'livro'],
  ];
  function montarEscolhas(pre) {
    const caixa = document.getElementById(`${pre}-generos`);
    if (!caixa || caixa.childElementCount) return;
    caixa.innerHTML = colmeia(g => `Oficina.escolher('${pre}-type','${g}')`);
    document.getElementById(`${pre}-cartoes-regras`).innerHTML = REGRAS.map(([v, nome, texto, icone]) => `
      <button type="button" class="of-regra" data-regra="${v}" aria-pressed="false" onclick="Oficina.escolher('${pre}-regras','${v}')">
        <span class="of-medalha">${ic(icone, 20)}</span><span><b>${nome}</b><small>${texto}</small></span></button>`).join('');
  }
  function escolher(idSelect, valor) {
    const sel = document.getElementById(idSelect);
    if (!sel || sel.disabled || sel.value === valor) return;
    sel.value = valor;
    sel.dispatchEvent(new Event('change', { bubbles: true }));
  }

  // Põe as peças de acordo com os <select>, venha a mudança de onde vier.
  function mostrarEscolhas(pre) {
    montarEscolhas(pre);
    const genero = document.getElementById(`${pre}-type`).value;
    const regras = document.getElementById(`${pre}-regras`);
    document.querySelectorAll(`#${pre}-generos .of-hex`).forEach(b => b.setAttribute('aria-pressed', String(b.dataset.genero === genero)));
    document.querySelectorAll(`#${pre}-cartoes-regras .of-regra`).forEach(b => {
      b.setAttribute('aria-pressed', String(b.dataset.regra === regras.value));
      b.disabled = regras.disabled && b.dataset.regra !== regras.value;
    });
    placaDoGenero(`${pre}-disco`, genero);
  }

  // A peça do gênero na placa do alto. Trocou de gênero: a peça vira.
  function placaDoGenero(id, genero) {
    const disco = document.getElementById(id);
    if (!disco || disco.dataset.genero === genero) return;
    const trocou = !!disco.dataset.genero;
    disco.dataset.genero = genero;
    disco.innerHTML = window.Pecas.svg(genero);
    disco.title = nomeDoGenero(genero);
    if (trocou && window.Anim) window.Anim.virarPeca(disco);
  }

  // ── A trilha dos passos ────────────────────────────────────────────────
  // O peão fica na casa do passo atual e pula para a próxima.
  function trilha(raiz) {
    if (!raiz) return;
    let peao = raiz.querySelector('.of-peao');
    if (!peao) {
      raiz.insertAdjacentHTML('beforeend', '<span class="of-peao" aria-hidden="true"><svg viewBox="0 0 40 58"><ellipse cx="20" cy="53" rx="17" ry="4.500" fill="#2b3042" fill-opacity=".28"/>'
        + '<path d="M6 50c0-8 6-9 7-22h14c1 13 7 14 7 22-6 4-22 4-28 0z" fill="#6f58a8" stroke="#2b3042" stroke-width="2"/><path d="M9 47c6 3 16 3 22 0" fill="none" stroke="#c9a64a" stroke-width="2.5"/>'
        + '<circle cx="20" cy="16" r="13" fill="#8a74c0" stroke="#2b3042" stroke-width="2"/><ellipse cx="16" cy="11" rx="6" ry="4.500" fill="#fff" fill-opacity=".45"/></svg></span>');
      peao = raiz.querySelector('.of-peao');
      raiz.querySelectorAll('.wz-step-dot').forEach(c => larguras.observe(c));
    }
    const atual = raiz.querySelector('.wz-step-dot.active span:first-child');
    if (!atual || !atual.getClientRects().length) { peao.style.opacity = 0; return; }
    // offsetLeft, e não getBoundingClientRect: a janela pode estar no meio da
    // animação de abrir, e a medida sairia encolhida.
    const x = Math.round(atual.offsetLeft + atual.offsetWidth / 2);
    const antes = peao.style.getPropertyValue('--px');
    peao.style.opacity = 1;
    peao.style.setProperty('--px', `${x}px`);
    if (antes && antes !== `${x}px` && window.Anim) window.Anim.pularCasa(peao, parseFloat(antes) - x);
  }
  // Mudou a largura da janela ou a letra do tema: a casa saiu do lugar e o peão
  // vai junto, sem saltar.
  const larguras = new ResizeObserver(casas => new Set(casas.map(c => c.target.parentElement)).forEach(t => {
    const peao = t.querySelector('.of-peao');
    if (!peao || !t.getClientRects().length) return;
    peao.style.removeProperty('--px');
    trilha(t);
  }));

  // ── Pedaços de tela ────────────────────────────────────────────────────
  function painel(icone, titulo, corpo, { classe = '', extra = '', dados = '' } = {}) {
    return `<section class="of-painel ${classe}" ${dados}>
      <div class="of-painel-topo"><span class="of-medalha">${ic(icone)}</span><h3>${titulo}</h3>${extra}</div>${corpo}</section>`;
  }
  const campo = (rotulo, controle, classe = '') => `<label class="of-campo ${classe}"><span class="cwc-label">${rotulo}</span>${controle}</label>`;
  const nota = (texto) => `<p class="of-nota">${texto}</p>`;
  const xis = (chamada, rotulo = 'Remover', classe = '') =>
    `<button type="button" class="of-x ${classe}" onclick="${chamada}" aria-label="${rotulo}" title="${rotulo}">${ic('xis', 15)}</button>`;

  // A lista vazia é uma vaga na mesa: clicar nela põe a primeira peça.
  function vaga(icone, titulo, texto, chamada) {
    return `<button type="button" class="of-vaga" onclick="${chamada}"><span class="of-medalha">${ic(icone, 24)}</span><b>${titulo}</b><small>${texto}</small></button>`;
  }

  // O desenho do lugar acompanha o nome enquanto se digita.
  function lugarMudou(campo) {
    const selo = campo.closest('.wz-loc-card').querySelector('.of-selo-lugar');
    const id = window.Mesa.doLugar(campo.value);
    if (selo.dataset.icone === id) return;
    selo.dataset.icone = id;
    selo.innerHTML = ic(id, 26);
    if (window.Anim) window.Anim.virarPeca(selo);
  }
  function seloDoLugar(nome) {
    const id = window.Mesa.doLugar(nome);
    return `<span class="of-selo-lugar" data-icone="${id}" aria-hidden="true">${ic(id, 26)}</span>`;
  }

  // ── O elenco ───────────────────────────────────────────────────────────
  // Uma peça por personagem; a escolhida tem a ficha aberta ao lado. `itens`
  // é [{nome, sobre, selo, voce}].
  function elenco(itens, atual, chamada) {
    return itens.map((p, i) => `
      <button type="button" class="of-quem${i === atual ? ' on' : ''}" data-i="${i}" aria-pressed="${i === atual}" onclick="${chamada(i)}">
        ${window.Mesa.rosto(p.nome || '?')}<span><b>${esc(p.nome || `Personagem ${i + 1}`)}</b>${p.sobre ? `<small>${esc(p.sobre)}</small>` : ''}</span>
        ${p.selo ? `<i class="of-selo${p.voce ? ' voce' : ''}">${esc(p.selo)}</i>` : ''}</button>`).join('');
  }

  // Só uma ficha aberta por vez. `_open` é a marca de quem deve ficar à
  // mostra; com duas marcas, vale a que não era a atual.
  function umAberto(lista, atual) {
    if (!lista.length) return null;
    const marcados = lista.filter(p => p._open);
    const alvo = marcados.find(p => p !== atual) || marcados[0] || (lista.includes(atual) ? atual : lista[0]);
    lista.forEach(p => { p._open = p === alvo; });
    return alvo;
  }

  // ── Magias e habilidades ───────────────────────────────────────────────
  // A busca de magias e de habilidades de classe existe na Nova campanha, no
  // Editar campanha e no Editar do jogo. `ver` é o índice da ação "Adicionar"
  // no bilhete (utils.js, showHabInfo).
  const marca = (texto, tom = '') => `<i class="of-marca ${tom}">${texto}</i>`;
  function _linha({ dado, nivel, marcas, ja, args }) {
    const texto = dado.descricao || '';
    return `<button type="button" class="ed-search-result of-achado${ja ? ' ed-search-result-added' : ''}" onclick="showHabInfo(event,${JSON.stringify(dado).replace(/&/g, '&amp;').replace(/"/g, '&quot;')},${args})">
      <span class="of-nivel">${nivel}</span><span class="of-achado-texto"><span class="of-achado-nome"><b>${esc(dado.nome)}</b>${marcas.filter(Boolean).join('')}</span>
      ${texto ? `<small>${esc(texto.slice(0, 120))}${texto.length > 120 ? '…' : ''}</small>` : ''}</span></button>`;
  }
  function linhaDeMagia(sp, { ja, limite, ver }) {
    return _linha({ dado: sp, nivel: sp.nivel_magia === 0 ? 'T' : sp.nivel_magia, ja, args: `${ver},${!!ja},${!!limite}`, marcas: [
      sp.dado && marca(esc(sp.dado)), sp.custo_mana > 0 && marca(`${sp.custo_mana} mana`, 'mana'),
      sp.concentracao && marca('concentração'), sp.ritual && marca('ritual'),
      ja && marca('na ficha', 'tem'), limite && !ja && marca('limite', 'limite')] });
  }
  function linhaDeHabilidade(f, { ja, ver }) {
    return _linha({ dado: f, nivel: f.nivel, ja, args: ver, marcas: [ja && marca('na ficha', 'tem')] });
  }
  function listaDeMagias(achadas, linha, { carregando, agrupar }) {
    if (carregando) return nota('Carregando magias...');
    if (!achadas.length) return nota('Nenhuma magia encontrada. Tente o nome em inglês (por exemplo "fireball" ou "shield").');
    if (!agrupar) return achadas.map(linha).join('');
    const grupos = {};
    achadas.forEach(sp => (grupos[sp.nivel_magia] = grupos[sp.nivel_magia] || []).push(sp));
    return Object.keys(grupos).sort((a, b) => a - b).map(n =>
      `<h5 class="of-grupo">${n === '0' ? 'Truques' : `${n}º círculo`}</h5>${grupos[n].map(linha).join('')}`).join('')
      + (achadas.length >= 100 ? nota(`Mostrando ${achadas.length} magias. Filtre por círculo ou pesquise para ver mais.`) : '');
  }
  // Os filtros de círculo: todos, truques e de 1 até o máximo.
  function filtrosDeCirculo(atual, maximo, chamada) {
    const b = (valor, rotulo, dica) => `<button type="button" aria-pressed="${atual === valor}" title="${dica}" onclick="${chamada(valor)}">${rotulo}</button>`;
    let saida = b(null, 'Todos', 'Todos os círculos') + b(0, 'Truques', 'Só truques');
    for (let n = 1; n <= maximo; n++) saida += b(n, n, `${n}º círculo`);
    return `<div class="of-filtros" role="group" aria-label="Círculo">${saida}</div>`;
  }
  // Truques e magias já escolhidos, contra o limite da classe.
  function cota(limite, truques, magias) {
    if (!limite) return '';
    const um = (rotulo, n, max) => `<span class="of-cota${n > max ? ' passou' : ''}">${rotulo} <b>${n}/${max}</b></span>`;
    return `<span class="of-cotas">${um('Truques', truques, limite.maxCantrips)}${um('Magias', magias, limite.maxSpells)}</span>`;
  }
  function abas(lista, atual) {
    return `<div class="of-abas" role="tablist">${lista.map(([id, rotulo, chamada, idHtml]) =>
      `<button type="button" role="tab"${idHtml ? ` id="${idHtml}"` : ''} aria-selected="${id === atual}" onclick="${chamada}">${rotulo}</button>`).join('')}</div>`;
  }
  function buscaDeMagias(o) {
    return `<p class="of-escopo">${o.escopo}${o.cota || ''}</p>${o.filtros}
      <div class="of-busca"><input type="search" id="${o.id}" value="${esc(o.consulta)}" placeholder="Buscar pelo nome (em inglês: fireball)" aria-label="Buscar magia" oninput="${o.digitar}">
        <button type="button" class="clean-button" onclick="${o.buscar}">Buscar</button></div>
      <div class="ed-search-results-list"${o.idLista ? ` id="${o.idLista}"` : ''}>${o.lista}</div>${o.depois || ''}`;
  }
  // As já escolhidas, em fichas que se tiram com um toque.
  function escolhidas(itens, chamada) {
    if (!itens.length) return '';
    return `<div class="of-escolhidas"><b>Escolhidas</b>${itens.map(h =>
      `<span class="of-ficha-tirar">${esc(h.nome)}${xis(chamada(`'${esc(String(h.nome).replace(/\\/g, '\\\\').replace(/'/g, "\\'"))}'`), `Tirar ${esc(h.nome)}`)}</span>`).join('')}</div>`;
  }
  function monstros(estado, chamada) {
    if (estado._monsterLoading) return nota('Buscando...');
    return (estado._monsterResults || []).map(m => `
      <button type="button" class="ed-search-result of-achado" onclick="${chamada(JSON.stringify(m).replace(/&/g, '&amp;').replace(/"/g, '&quot;'))}">
        <span class="of-nivel" title="Nível de desafio">${esc(m.cr)}</span><span class="of-achado-texto"><span class="of-achado-nome"><b>${esc(m.nome)}</b>${marca(esc(m.tipo))}</span>
        <small>FOR ${m.forca} DES ${m.destreza} CON ${m.constituicao} INT ${m.inteligencia} SAB ${m.sabedoria} CAR ${m.carisma}, CA ${m.ca}, vida ${m.vida}${m.arma_principal ? `, ${esc(m.arma_principal)}` : ''}</small></span></button>`).join('');
  }

  // ── O relógio do mundo ─────────────────────────────────────────────────
  // O mostrador do Editar campanha: o ponteiro vai para a hora digitada e o
  // céu clareia ou escurece.
  function relogio(dia, hora) {
    const caixa = document.getElementById('ed-mostrador');
    if (!caixa) return;
    const semDia = String(dia ?? '').trim() === '';
    const h = Number.isFinite(parseInt(hora)) ? Math.max(0, Math.min(23, parseInt(hora))) : 8;
    const noite = h < 6 || h >= 18;
    if (!caixa.childElementCount) {
      const marcas = Array.from({ length: 24 }, (_, i) => {
        const a = (i * 15 - 90) * Math.PI / 180, longa = i % 6 === 0, r = longa ? 45 : 48;
        return `<path d="M${(60 + Math.cos(a) * r).toFixed(1)} ${(60 + Math.sin(a) * r).toFixed(1)}L${(60 + Math.cos(a) * 52).toFixed(1)} ${(60 + Math.sin(a) * 52).toFixed(1)}" stroke-width="${longa ? 3 : 1.4}"/>`;
      }).join('');
      caixa.innerHTML = `<svg viewBox="0 0 120 120"><circle class="of-ceu" cx="60" cy="60" r="56"/><g class="of-marcas">${marcas}</g>`
        + '<g class="of-astro"><circle class="of-sol" cx="60" cy="27" r="9"/><path class="of-lua" d="M66 19a10 10 0 1 0 2 14 8.500 8.500 0 0 1-2-14z"/></g>'
        + '<path class="of-ponteiro" d="M60 60L57 24L60 15L63 24z"/><circle class="of-eixo" cx="60" cy="60" r="5"/></svg><b></b>';
    }
    caixa.classList.toggle('noite', noite);
    caixa.classList.toggle('parado', semDia);
    caixa.style.setProperty('--hora', `${h * 15}deg`);
    caixa.querySelector('b').textContent = semDia ? 'Ainda não começou' : `Dia ${parseInt(dia) || 1}, ${String(h).padStart(2, '0')}h`;
  }

  return { escolher, mostrarEscolhas, montarEscolhas, colmeia, placaDoGenero, nomeDoGenero, trilha, painel, campo, nota, xis, vaga, seloDoLugar, lugarMudou,
           elenco, umAberto, linhaDeMagia, linhaDeHabilidade, listaDeMagias, filtrosDeCirculo, buscaDeMagias, cota, abas, escolhidas, monstros, marca, relogio, icone: ic };
})();
