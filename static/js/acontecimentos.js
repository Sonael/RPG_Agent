// ═══════════════════════════════════════
//  Os acontecimentos da mesa
// ═══════════════════════════════════════
// Muita coisa muda no meio de um turno sem que ninguém tenha aberto tela
// nenhuma: um herói junta experiência para subir, ganha uma condição, cai;
// alguém entra no grupo; um objetivo se cumpre; um item vai para a mochila.
// Antes, a margem só amanhecia diferente. Aqui se compara o estado de antes com
// o de agora e cada mudança é encenada na peça dela, com um recado curto quando
// a notícia importa.
//
// Quem chama é a barra (barra.js), depois de desenhar: as peças já estão no
// lugar. O primeiro estado só é guardado. Com uma tela aberta por cima (a loja,
// o combate), ela mesma já mostra o que houve com os heróis e os itens, e aqui
// ficam só os recados de missão, nível e grupo. Sem animações, o recado
// continua: ele é informação.
const Acontecimentos = (() => {
  const A = () => window.Anim;
  const ligadas = () => !!(A() && A().ligadas());
  const visivel = (el) => !!(el && el.getClientRects().length);
  const telaAberta = () => [...document.body.classList].some(c => /^[a-z]+-on$/.test(c));
  const chave = (s) => String(s || '').toLowerCase().trim();
  const icone = (id, tam) => window.Mesa.icone(id, tam);

  let _antes = null;

  // ── O retrato ─────────────────────────────────────────────────────────
  function retrato(mem, grupo) {
    const daVisao = new Map(((grupo && grupo.herois) || []).map(h => [chave(h.nome), h]));
    const herois = new Map();
    (mem.party || []).forEach(p => {
      const s = p.sheet || null, v = daVisao.get(chave(p.name));
      const itens = new Map();
      (p.inventario || []).forEach(i => { if (i && i.nome) itens.set(i.nome, (itens.get(i.nome) || 0) + (Number(i.qtd) || 1)); });
      herois.set(chave(p.name), {
        nome: p.name || '', ficha: !!s, itens,
        vida: s ? Number(s.vida_atual) || 0 : null,
        morto: chave(p.status) === 'morto',
        nivel: s ? Number(s.nivel) || 1 : 0,
        xp: s ? Number(s.xp) || 0 : 0,
        cobre: s ? ['platina', 'ouro', 'electro', 'prata', 'cobre'].reduce((t, m, i) => t + (Number(s[m]) || 0) * [1000, 100, 50, 10, 1][i], 0) : 0,
        conds: new Set(((s && s.condicoes) || []).map(c => (c && c.nome) || c).filter(c => typeof c === 'string' && c)),
        // Sem a visão do grupo ainda não se sabe: null não vira notícia.
        sobe: v ? !!v.nivel_pendente : null,
      });
    });
    const missoes = new Map();
    (mem.quests || []).filter(Boolean).forEach(m => missoes.set(chave(m.titulo), {
      titulo: m.titulo || '', status: m.status, feitos: new Set((m.objetivos || []).filter(o => o.feito).map(o => o.texto)),
    }));
    return {
      herois, missoes,
      gente: new Map((mem.characters || []).map(c => [chave(c.name), c.name])),
      lugares: new Map((mem.locations || []).map(l => [chave(l.name), l.name])),
      diario: (mem.diary || []).length,
      aqui: chave(mem.current_location),
    };
  }

  // ── O que mudou ───────────────────────────────────────────────────────
  // Uma lista de { tipo, ... }, na ordem em que se conta: primeiro o que pesa.
  function comparar(a, b) {
    const l = [];
    b.herois.forEach((h, k) => {
      const v = a.herois.get(k);
      if (!v) { l.push({ tipo: 'entrou', nome: h.nome }); return; }
      if (h.morto && !v.morto) l.push({ tipo: 'morreu', nome: h.nome });
      else if (!h.morto && v.morto) l.push({ tipo: 'levantou', nome: h.nome });
      else if (h.ficha && v.ficha && !h.morto) {
        if (h.vida === 0 && v.vida > 0) l.push({ tipo: 'caiu', nome: h.nome });
        else if (h.vida > 0 && v.vida === 0) l.push({ tipo: 'levantou', nome: h.nome });
      }
      if (v.ficha && h.ficha) {
        if (h.nivel > v.nivel) l.push({ tipo: 'nivel', nome: h.nome, nivel: h.nivel });
        else if (h.sobe && v.sobe === false) l.push({ tipo: 'podeSubir', nome: h.nome });
        if (h.xp > v.xp) l.push({ tipo: 'xp', nome: h.nome, n: h.xp - v.xp });
        h.conds.forEach(c => { if (!v.conds.has(c)) l.push({ tipo: 'condicao', nome: h.nome, cond: c }); });
        v.conds.forEach(c => { if (!h.conds.has(c)) l.push({ tipo: 'livre', nome: h.nome, cond: c }); });
      }
      const novos = [];
      h.itens.forEach((q, n) => { if (q > (v.itens.get(n) || 0)) novos.push(n); });
      // Um item que só passou de uma mochila para a outra também é notícia de
      // quem recebeu; o ouro, só quando entra.
      if (novos.length) l.push({ tipo: 'item', nome: h.nome, itens: novos });
      if (h.cobre > v.cobre) l.push({ tipo: 'ouro', nome: h.nome, cobre: h.cobre - v.cobre });
    });
    a.herois.forEach((h, k) => { if (!b.herois.has(k)) l.push({ tipo: 'saiu', nome: h.nome }); });
    b.missoes.forEach((m, k) => {
      const v = a.missoes.get(k);
      if (!v) { if (m.status === 'ativa') l.push({ tipo: 'missaoNova', titulo: m.titulo }); return; }
      if (m.status !== v.status && m.status !== 'ativa') { l.push({ tipo: 'missaoFim', titulo: m.titulo, status: m.status }); return; }
      const feito = [...m.feitos].find(o => !v.feitos.has(o));
      if (feito) l.push({ tipo: 'objetivo', titulo: m.titulo, texto: feito });
    });
    const novosLugares = [...b.lugares].filter(([k]) => !a.lugares.has(k) && k !== b.aqui).map(([, n]) => n);
    if (novosLugares.length) l.push({ tipo: 'lugar', nomes: novosLugares });
    // Quem saiu do grupo volta para a lista de personagens: não é gente nova.
    const gente = [...b.gente].filter(([k]) => !a.gente.has(k) && !a.herois.has(k)).map(([, n]) => n);
    if (gente.length) l.push({ tipo: 'gente', nomes: gente });
    if (b.diario > a.diario) l.push({ tipo: 'diario' });
    const peso = ['morreu', 'caiu', 'levantou', 'nivel', 'podeSubir', 'missaoFim', 'missaoNova', 'objetivo', 'entrou', 'saiu', 'condicao', 'livre', 'xp', 'item', 'ouro', 'lugar', 'gente', 'diario'];
    return l.sort((x, y) => peso.indexOf(x.tipo) - peso.indexOf(y.tipo));
  }

  // ── As peças ──────────────────────────────────────────────────────────
  // O cartão na margem; no celular, o herói da faixa do alto.
  const cartao = (nome) => [...document.querySelectorAll('.sb-heroi[data-nome], .faixa-heroi[data-nome]')]
    .find(e => chave(e.dataset.nome) === chave(nome) && naMesa(e));
  // Está mesmo à vista: a gaveta fechada do celular fica fora da tela.
  function naMesa(el) {
    if (!visivel(el)) return false;
    const r = el.getBoundingClientRect();
    return r.right > 0 && r.left < window.innerWidth && r.bottom > 0 && r.top < window.innerHeight;
  }
  const rostoDe = (c) => c.querySelector('.ms-rosto, .faixa-inicial') || c;
  const atalho = (tela) => [`#sb-atalho-${tela}`, `.bi-botao[data-tela="${tela}"]`, '#bi-mais'].map(s => document.querySelector(s)).find(naMesa);
  const meio = () => ({ x: window.innerWidth / 2, y: window.innerHeight * .46 });
  const PULAR = [{ transform: 'none' }, { transform: 'translateY(-12px) scale(1.12)', offset: .35 }, { transform: 'translateY(3px) scale(.95)', offset: .7 }, { transform: 'none' }];
  const lista = (n) => n.length < 2 ? n.join('') : `${n.slice(0, -1).join(', ')} e ${n[n.length - 1]}`;
  const curta = (n) => n.length > 3 ? `${n.slice(0, 2).join(', ')} e mais ${n.length - 2}` : lista(n);

  // Um disco com o desenho sai do meio da mesa e entra no atalho da tela.
  function paraOAtalho(desenho, tela, de) {
    const alvo = atalho(tela);
    if (!alvo || !ligadas()) return;
    const c = A().centro(alvo);
    A().voar(de || meio(), c, `<span class="fx-item">${icone(desenho, 26)}</span>`, () => {
      if (!alvo.isConnected) return;
      A().mover(alvo, PULAR, { duration: 480 });
      A().onda(c.x, c.y, c.r * 1.5, '#d9b04c', { dur: 520 });
    });
  }
  const DOURADO = { formas: ['estrela', 'ponto'], cores: ['#ffd66e', '#fff3cf', '#c9a64a'] };
  // A experiência: pontos de luz sobem do cartão.
  function brilhar(c, n = 16) { A().explodir(c.x, c.y, { ...DOURADO, n, forca: 210, g: -70, angulo: -Math.PI / 2, abre: 2.4, vida: 1.2, tam: 10, raio: 14 }); }

  // Cada cena: o recado (texto e desenho) e o gesto na peça. `heroi` diz que a
  // tela aberta por cima já conta isso sozinha.
  const CENAS = {
    morreu: { heroi: true, tom: 'ruim', desenho: 'caveira', texto: e => `${e.nome} morreu.`, gesto(e, c, r) {
      A().mover(rostoDe(c), [{ transform: 'none', filter: 'none' }, { transform: 'rotate(-14deg) translateY(-4px)', filter: 'none', offset: .25 }, { transform: 'rotate(88deg) translate(8px, 6px) scale(.9)', filter: 'grayscale(1)', offset: .7 }, { transform: 'none', filter: 'grayscale(1)' }], { duration: 1300 });
      A().poeira(r.x, r.y + r.r * .8, 90, 16);
    } },
    caiu: { heroi: true, tom: 'ruim', desenho: 'caveira', texto: e => `${e.nome} caiu!`, gesto(e, c, r) {
      A().mover(rostoDe(c), [{ transform: 'none' }, { transform: 'rotate(84deg) translateX(6px)', offset: .34 }, { transform: 'rotate(68deg)', offset: .5 }, { transform: 'rotate(84deg) translateX(6px)', offset: .7 }, { transform: 'none' }], { duration: 1200 });
      A().poeira(r.x, r.y + r.r * .8, 80, 12);
      A().onda(r.x, r.y, r.r * 2.2, '#b3261e', { dur: 700 });
    } },
    levantou: { heroi: true, tom: 'bom', desenho: 'sol', texto: e => `${e.nome} está de pé de novo.`, gesto(e, c, r) {
      A().raios(r.x, r.y, 130, 'rgba(255,230,150,.75)', 1100);
      A().mover(rostoDe(c), [{ transform: 'rotate(84deg) scale(.9)' }, { transform: 'rotate(-9deg) scale(1.12)', offset: .55 }, { transform: 'none' }], { duration: 760 });
    } },
    nivel: { tom: 'ouro', desenho: 'mais', texto: e => `${e.nome} chegou ao nível ${e.nivel}!`, gesto(e, c, r) {
      const k = A().centro(c);
      A().raios(r.x, r.y, 210, 'rgba(255,214,110,.8)', 1500);
      A().explodir(r.x, r.y, { ...DOURADO, n: 34, forca: 380, vida: 1.3, tam: 12 });
      A().mover(c, PULAR, { duration: 620 });
      A().palavra(k.x, k.y - k.a * .4, `Nível ${e.nivel}`, 'ouro');
    } },
    podeSubir: { tom: 'ouro', desenho: 'mais', texto: e => `${e.nome} já pode subir de nível.`, gesto(e, c, r) {
      const selo = c.querySelector('.sb-marca-nivel');
      A().raios(r.x, r.y, 120, 'rgba(255,214,110,.7)', 1200);
      brilhar(r, 22);
      A().mover(rostoDe(c), PULAR, { duration: 620 });
      if (visivel(selo)) {
        A().mover(selo, [{ opacity: 0, transform: 'scale(3) rotate(-24deg)' }, { opacity: 1, transform: 'scale(.86) rotate(3deg)', offset: .6 }, { opacity: 1, transform: 'none' }], { duration: 460, delay: 340 });
        setTimeout(() => { if (ligadas() && visivel(selo)) { const s = A().centro(selo); A().onda(s.x, s.y, 46, '#d9b04c'); } }, 620);
      }
    } },
    missaoFim: { tom: e => e.status === 'concluida' ? 'ouro' : 'ruim', desenho: 'rolo',
      texto: e => `${e.status === 'concluida' ? 'Missão concluída' : e.status === 'falhou' ? 'Missão fracassada' : 'Missão abandonada'}: ${e.titulo}`, gesto(e) {
        const alvo = atalho('missoes');
        if (!alvo) return;
        const c = A().centro(alvo);
        if (e.status !== 'concluida') { A().tremer(alvo, 7, 420); A().explodir(c.x, c.y, { n: 12, forca: 200, formas: ['caco'], cores: ['#8a8578', '#6b6458'], tam: 8 }); return; }
        A().raios(c.x, c.y, 190, 'rgba(255,214,110,.8)', 1400);
        A().explodir(c.x, c.y, { n: 36, forca: 400, vida: 1.3, tam: 11 });
        A().mover(alvo, PULAR, { duration: 620 });
      } },
    missaoNova: { tom: 'roxo', desenho: 'rolo', texto: e => `Missão nova: ${e.titulo}`, gesto() { paraOAtalho('rolo', 'missoes'); } },
    objetivo: { tom: 'bom', desenho: 'certo', texto: e => `Objetivo cumprido: ${e.texto}`, gesto(e) {
      // O ponto da missão na margem já salta sozinho (Anim.mudou); no celular,
      // o atalho é quem comemora.
      const m = document.getElementById('sb-missao');
      if (naMesa(m) && chave(m.dataset.titulo) === chave(e.titulo)) {
        const p = [...m.querySelectorAll('.sb-missao-pontos .feito')].pop();
        if (p) A().mover(p, [{ transform: 'scale(0) rotate(-90deg)' }, { transform: 'scale(1.7)', offset: .6 }, { transform: 'none' }], { duration: 520 });
      } else paraOAtalho('certo', 'missoes');
    } },
    entrou: { tom: 'bom', desenho: 'passos', texto: e => `${e.nome} entrou no grupo.`, gesto(e, c, r) {
      A().mover(c, [{ opacity: 0, transform: 'translateX(-130%) rotate(-5deg)' }, { opacity: 1, transform: 'translateX(5%) rotate(1deg)', offset: .7 }, { opacity: 1, transform: 'none' }], { duration: 620 });
      A().mover(rostoDe(c), [{ transform: 'translateY(-70px) scale(1.4)' }, { transform: 'translateY(0) scale(1.1, .86)', offset: .62 }, { transform: 'none' }], { duration: 560, delay: 420 });
      setTimeout(() => { if (ligadas() && visivel(c)) A().poeira(r.x, r.y + r.r * .8, 84, 14); }, 780);
    } },
    saiu: { tom: 'neutro', desenho: 'passos', texto: e => `${e.nome} deixou o grupo.`, gesto(e) {
      const onde = document.getElementById('sb-herois');
      if (!naMesa(onde)) return;
      const c = A().centro(onde);
      const de = { x: c.x - c.l * .3, y: c.y + c.a * .4 };
      A().voar(de, { x: -60, y: de.y + 30 }, `<span class="fx-peao">${window.Mesa.rosto(e.nome)}</span>`);
    } },
    condicao: { heroi: true, gesto(e, c) {
      const marca = [...c.querySelectorAll('.sb-marca-perigo')].find(m => chave(m.title || m.textContent).includes(chave(e.cond)));
      const k = A().centro(visivel(marca) ? marca : c);
      if (visivel(marca)) A().mover(marca, [{ opacity: 0, transform: 'scale(2.8) rotate(18deg)' }, { opacity: 1, transform: 'scale(.86) rotate(-4deg)', offset: .6 }, { opacity: 1, transform: 'none' }], { duration: 440 });
      A().tremer(c, 5, 360);
      A().explodir(k.x, k.y, { n: 14, forca: 150, g: -40, formas: ['nevoa', 'ponto'], cores: ['#8a5fc0', '#b3261e', '#5c3a78'], vida: 1.1, tam: 12 });
      A().palavra(k.x, k.y - 22, e.cond.charAt(0).toUpperCase() + e.cond.slice(1), 'dano miudo');
    } },
    livre: { heroi: true, gesto(e, c, r) {
      A().onda(r.x, r.y, r.r * 1.9, '#58b368', { dur: 620 });
      A().explodir(r.x, r.y, { n: 12, forca: 220, formas: ['caco'], cores: ['#b9a7cf', '#e6dff0'], tam: 8 });
      A().palavra(r.x + r.r, r.y - r.r, 'Livre', 'cura miudo');
    } },
    xp: { heroi: true, gesto(e, c, r) { brilhar(r); const k = A().centro(c); A().palavra(k.x + k.l * .2, k.y, `+${e.n} XP`, 'ouro xp'); } },
    item: { heroi: true, tom: 'neutro', desenho: e => window.Mesa.doItem(e.itens[0]), texto: e => `${e.nome} recebeu ${curta(e.itens)}.`, gesto(e) {
      e.itens.slice(0, 3).forEach((n, i) => setTimeout(() => paraOAtalho(window.Mesa.doItem(n), 'mochila'), i * 170));
    } },
    ouro: { heroi: true, gesto(e) {
      const alvo = atalho('mochila');
      if (!alvo) return;
      const c = A().centro(alvo), m = meio();
      for (let i = 0; i < 6; i++) setTimeout(() => { if (ligadas()) A().voar({ x: m.x + (i % 3 - 1) * 34, y: m.y + (i % 2) * 20 }, c, '<span class="fx-moeda"></span>'); }, i * 70);
      setTimeout(() => {
        if (!ligadas() || !alvo.isConnected) return;
        A().mover(alvo, PULAR, { duration: 480 });
        const po = e.cobre / 100;
        A().palavra(c.x, c.y - c.r, e.cobre % 100 === 0 ? `+${po} po` : e.cobre < 10 ? `+${e.cobre} pc` : `+${po.toLocaleString('pt-BR', { maximumFractionDigits: 2 })} po`, 'ouro xp');
      }, 760);
    } },
    lugar: { tom: 'neutro', desenho: e => window.Mesa.doLugar(e.nomes[0]), texto: e => `${e.nomes.length > 1 ? 'Lugares novos' : 'Lugar novo'} no mapa: ${curta(e.nomes)}`, gesto(e) { paraOAtalho(window.Mesa.doLugar(e.nomes[0]), 'mapa'); } },
    gente: { gesto(e) { paraOAtalho('fala', 'personagens'); } },
    diario: { gesto() { paraOAtalho('livro', 'diario'); } },
  };

  const valor = (v, e) => typeof v === 'function' ? v(e) : v;
  const PASSO = 420;        // entre uma cena e a seguinte
  const MAX = 8;            // um turno cheio não vira um desfile

  function encenar(fatos) {
    const coberto = telaAberta();
    fatos.filter(e => !(coberto && CENAS[e.tipo].heroi)).slice(0, MAX).forEach((e, i) => setTimeout(() => {
      const cena = CENAS[e.tipo];
      if (cena.texto && window.showToast) window.showToast(cena.texto(e), { desenho: valor(cena.desenho, e), tom: valor(cena.tom, e) });
      if (telaAberta()) _guardados.push(e); else gesticular(e);
    }, i * PASSO));
  }
  function gesticular(e) {
    if (!ligadas()) return;
    const cena = CENAS[e.tipo], c = e.nome ? cartao(e.nome) : null;
    if (cena.gesto.length < 2) cena.gesto(e);
    else if (c) cena.gesto(e, c, A().centro(rostoDe(c)));
  }

  // O que aconteceu por baixo de uma tela espera ela fechar para ser encenado:
  // quem entrou no grupo com o grimório aberto chega quando a mesa reaparece.
  let _guardados = [];
  window.addEventListener('rpg:tela-fechou', () => setTimeout(() => {
    if (telaAberta()) return;
    const fila = _guardados.slice(-4); _guardados = [];
    fila.forEach((e, i) => setTimeout(() => { if (!telaAberta()) gesticular(e); }, i * PASSO));
  }, 350));

  // Chamado pela barra a cada estado novo, com as peças já desenhadas.
  function ver(mem, grupo) {
    if (!mem || !mem.party) return [];
    const agora = retrato(mem, grupo), antes = _antes;
    // A visão do grupo pode faltar num turno (rede): vale a última que se soube.
    if (antes) agora.herois.forEach((h, k) => { if (h.sobe === null && antes.herois.has(k)) h.sobe = antes.herois.get(k).sobe; });
    _antes = agora;
    if (!antes) return [];
    const fatos = comparar(antes, agora);
    if (fatos.length) encenar(fatos);
    return fatos;
  }

  return { ver, retrato, comparar };
})();
window.Acontecimentos = Acontecimentos;
