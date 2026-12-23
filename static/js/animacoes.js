// ═══════════════════════════════════════
//  animacoes.js: o que se move no jogo
// ═══════════════════════════════════════
//
// Uma ideia só: tudo aqui é peça em cima de uma mesa. As coisas caem, pulam,
// deslizam, rolam e tombam, e o que voa pelo ar (pétala, brasa, floco, moeda)
// é o material do tema escolhido.
//
// Regras da casa:
//  - O estado certo aparece na hora. A animação é só o caminho até ele: se
//    ela for cortada no meio, nada fica fora do lugar nem escondido.
//  - Com as animações desligadas (ou a aba escondida) nada disto roda.
//  - Nada aqui recebe clique nem foco.
//
// As animações que o CSS resolve sozinho (laços, entradas simples) moram em
// animacoes.css, ligadas por html.anim-on.
const Anim = (() => {
  const ligadas = () => typeof animacoesLigadas === 'function' && animacoesLigadas() && !document.hidden;
  const q = (id) => document.getElementById(id);
  const sorte = (a, b) => a + Math.random() * (b - a);
  const umDe = (lista) => lista[Math.floor(Math.random() * lista.length) % lista.length];
  const espera = (ms) => new Promise(r => setTimeout(r, ms));
  const tema = () => document.documentElement.dataset.theme || 'pergaminho';
  const aVista = (el) => !!(el && el.getClientRects().length);
  const PULO = 'cubic-bezier(.2,1.5,.4,1)', POUSO = 'cubic-bezier(.2,.8,.25,1)', SAIDA = 'cubic-bezier(.5,0,.9,.4)';

  function centro(el) {
    const r = el.getBoundingClientRect();
    return { x: r.left + r.width / 2, y: r.top + r.height / 2, r: Math.min(r.width, r.height) / 2, l: r.width, a: r.height };
  }

  // Anima sem apagar o transform que o CSS já dá à peça: o movimento é somado
  // por cima (composite: add) e some sozinho no fim.
  function mover(el, quadros, op) {
    if (!el || !el.animate) return null;
    op = { duration: 400, easing: POUSO, fill: 'backwards', ...op };
    const parte = (nomes) => quadros.map(k => {
      const o = {};
      for (const n of [...nomes, 'offset', 'easing']) if (k[n] !== undefined) o[n] = k[n];
      return o;
    });
    const tem = (n) => quadros.some(k => k[n] !== undefined);
    const feitas = [];
    if (tem('transform')) feitas.push(el.animate(parte(['transform']), { ...op, composite: 'add' }));
    // Soltos, somam-se ao que o CSS já dá (a ficha centrada no lugar dela).
    const soltas = ['translate', 'rotate', 'scale'].filter(tem);
    if (soltas.length) feitas.push(el.animate(parte(soltas), { ...op, composite: 'add' }));
    const resto = ['opacity', 'filter', 'clipPath'].filter(tem);
    if (resto.length) feitas.push(el.animate(parte(resto), op));
    feitas.forEach(a => vigiar(a, -1, (op.delay || 0) + op.duration + 600));
    return feitas[0] || null;
  }
  // Se o navegador engasgar e a animação parar de andar, ela é solta: ninguém
  // fica preso no primeiro quadro, que costuma ser invisível. Atrasada, mas
  // andando, ela segue.
  function vigiar(a, antes, ms) {
    setTimeout(() => {
      if (a.playState === 'finished' || a.playState === 'idle') return;
      const t = Number(a.currentTime) || 0;
      if (t <= antes) a.cancel(); else vigiar(a, t, 700);
    }, ms);
  }
  // Chama `fn` quando a própria animação chega a `ms`. Um relógio à parte se
  // adianta quando o primeiro quadro demora, e a poeira subia antes da queda.
  function quando(a, ms, fn) {
    if (!a) return;
    const olhar = () => {
      if (a.playState === 'idle') return;
      if (a.playState === 'finished' || Number(a.currentTime) >= ms) fn(); else requestAnimationFrame(olhar);
    };
    requestAnimationFrame(olhar);
  }

  // Chama `fn` quando a animação de CSS `nome` do elemento passa da fração `f`:
  // é a hora em que a peça bate na mesa, mesmo num aparelho lento.
  function aoPousar(el, nome, f, fn) {
    const olhar = () => {
      if (!el.isConnected) return;
      const a = el.getAnimations().find(x => x.animationName === nome);
      const k = a && a.effect.getComputedTiming().progress;
      if (!a || k >= f) { if (ligadas() && aVista(el)) fn(); } else requestAnimationFrame(olhar);
    };
    requestAnimationFrame(olhar);
  }

  // ── As partículas ──────────────────────────────────────────────────────
  // Uma tela só por cima de tudo, que existe enquanto houver o que desenhar.
  const MATERIA = {
    'pergaminho':    { formas: ['quadro', 'moeda'],     cores: ['#c9a64a', '#6f58a8', '#f3e6bd', '#5f8fb4'] },
    'taverna':       { formas: ['brasa', 'ponto'],      cores: ['#ffb054', '#e2822f', '#f5d9a8'] },
    'floresta':      { formas: ['folha'],               cores: ['#7ba354', '#3f6b34', '#c9b04a', '#a8c87f'] },
    'cerejeiras':    { formas: ['petala'],              cores: ['#f7a9bd', '#ee86a3', '#fde0e7'] },
    'oceano':        { formas: ['bolha', 'ponto'],      cores: ['#3f87a8', '#8cc6da', '#ffffff'] },
    'poeira-ouro':   { formas: ['ponto', 'estrela'],    cores: ['#d79a45', '#f1cf8c', '#b9722f'] },
    'ardosia':       { formas: ['floco', 'ponto'],      cores: ['#7fb0d6', '#bcdcf2', '#ffffff'] },
    'noite-tinta':   { formas: ['estrela', 'ponto'],    cores: ['#fff3cf', '#e6cf7c', '#b9c6ff'] },
    'sangue-dragao': { formas: ['brasa'],               cores: ['#ffb054', '#ff7a2e', '#d8361e'] },
    'vitral':        { formas: ['caco'],                cores: ['#d8952e', '#3f7fcf', '#b8396a', '#3f9a68', '#8a5fc0'] },
    'orbita':        { formas: ['quadro', 'ponto'],     cores: ['#54e3d4', '#f2b04a', '#d7fff9'] },
  };
  const materia = () => MATERIA[tema()] || MATERIA.pergaminho;

  let tela = null, ctx = null, rodando = false, ultimo = 0, escala = 1;
  let graos = [], tracos = [];
  const MAX = 700;

  function abrirTela() {
    if (!tela) {
      tela = document.createElement('canvas');
      tela.id = 'fx-tela';
      tela.setAttribute('aria-hidden', 'true');
      document.body.appendChild(tela);
      ctx = tela.getContext('2d');
      window.addEventListener('resize', medir);
    }
    if (!rodando) { medir(); rodando = true; ultimo = performance.now(); requestAnimationFrame(quadro); }
  }
  function medir() {
    if (!tela) return;
    escala = Math.min(2, window.devicePixelRatio || 1);
    tela.width = Math.round(window.innerWidth * escala);
    tela.height = Math.round(window.innerHeight * escala);
  }

  const FORMAS = {
    ponto(c, t) { c.beginPath(); c.arc(0, 0, t / 2, 0, 7); c.fill(); },
    quadro(c, t) { c.fillRect(-t / 2, -t / 2, t, t); },
    moeda(c, t, g) {
      c.scale(Math.max(.15, Math.abs(Math.cos(g.giro * 2))), 1);
      c.beginPath(); c.arc(0, 0, t * .62, 0, 7); c.fill();
      c.strokeStyle = 'rgba(90,60,10,.55)'; c.lineWidth = t * .12; c.stroke();
    },
    petala(c, t) { c.beginPath(); c.moveTo(0, t * .7); c.bezierCurveTo(-t * .8, 0, -t * .4, -t * .7, 0, -t * .45); c.bezierCurveTo(t * .4, -t * .7, t * .8, 0, 0, t * .7); c.fill(); },
    folha(c, t) {
      c.beginPath(); c.moveTo(0, t * .9); c.quadraticCurveTo(-t * .7, 0, 0, -t * .9); c.quadraticCurveTo(t * .7, 0, 0, t * .9); c.fill();
      c.strokeStyle = 'rgba(30,45,15,.4)'; c.lineWidth = t * .08; c.beginPath(); c.moveTo(0, t * .9); c.lineTo(0, -t * .6); c.stroke();
    },
    floco(c, t, g) {
      c.strokeStyle = g.cor; c.lineWidth = Math.max(1, t * .13); c.lineCap = 'round'; c.beginPath();
      for (let i = 0; i < 3; i++) {
        const x = Math.cos(i * Math.PI / 3) * t * .7, y = Math.sin(i * Math.PI / 3) * t * .7;
        c.moveTo(-x, -y); c.lineTo(x, y);
      }
      c.stroke();
    },
    estrela(c, t) {
      c.beginPath();
      for (let i = 0; i < 8; i++) { const r = i % 2 ? t * .2 : t * .8, a = i * Math.PI / 4; c.lineTo(Math.cos(a) * r, Math.sin(a) * r); }
      c.fill();
    },
    caco(c, t) { c.beginPath(); c.moveTo(-t * .6, t * .5); c.lineTo(t * .1, -t * .7); c.lineTo(t * .7, t * .35); c.fill(); },
    bolha(c, t, g) { c.strokeStyle = g.cor; c.lineWidth = Math.max(1, t * .14); c.beginPath(); c.arc(0, 0, t * .5, 0, 7); c.stroke(); },
    brasa(c, t) { c.shadowColor = c.fillStyle; c.shadowBlur = t * 1.4 * escala; c.beginPath(); c.arc(0, 0, t * .4, 0, 7); c.fill(); },
    cruz(c, t) { c.fillRect(-t * .16, -t / 2, t * .32, t); c.fillRect(-t / 2, -t * .16, t, t * .32); },
    risco(c, t, g) {
      c.rotate(Math.atan2(g.vy, g.vx) - g.giro); c.fillRect(-t * 1.6, -t * .14, t * 1.8, t * .28);
    },
    nevoa(c, t) {
      const gr = c.createRadialGradient(0, 0, 0, 0, 0, t);
      gr.addColorStop(0, c.fillStyle); gr.addColorStop(1, 'rgba(255,255,255,0)');
      c.globalAlpha *= .35; c.fillStyle = gr; c.beginPath(); c.arc(0, 0, t, 0, 7); c.fill();
    },
  };

  function quadro(agora) {
    const dt = Math.min(.05, Math.max(0, (agora - ultimo) / 1000)); ultimo = agora;
    ctx.setTransform(escala, 0, 0, escala, 0, 0);
    ctx.clearRect(0, 0, window.innerWidth, window.innerHeight);
    tracos = tracos.filter(t => {
      const k = (agora - t.nasce) / t.dur;
      if (k < 0) return true;
      if (k >= 1) return false;
      ctx.save(); t.fn(ctx, k); ctx.restore();
      return true;
    });
    graos = graos.filter(g => {
      g.idade += dt;
      if (g.idade < 0) return true;
      if (g.idade > g.vida || g.y > window.innerHeight + 60) return false;
      g.vx *= 1 - g.arr * dt; g.vy = g.vy * (1 - g.arr * dt) + g.g * dt;
      g.x += (g.vx + Math.sin(g.idade * 3 + g.fase) * g.vento) * dt;
      g.y += g.vy * dt;
      if (g.chao !== undefined && g.y > g.chao && g.vy > 0) { g.y = g.chao; g.vy *= -.45; g.vx *= .6; g.vg *= .5; }
      g.giro += g.vg * dt;
      const k = g.idade / g.vida;
      ctx.save();
      ctx.globalAlpha = k < .08 ? k / .08 : 1 - Math.pow(Math.max(0, (k - .55) / .45), 1.5);
      ctx.translate(g.x, g.y); ctx.rotate(g.giro);
      ctx.fillStyle = g.cor;
      (FORMAS[g.forma] || FORMAS.ponto)(ctx, g.tam * (g.encolhe ? 1 - k * .8 : 1), g);
      ctx.restore();
      return true;
    });
    if (graos.length || tracos.length) requestAnimationFrame(quadro);
    else { rodando = false; ctx.clearRect(0, 0, window.innerWidth, window.innerHeight); }
  }

  function soltar(g) {
    if (graos.length >= MAX) return;
    graos.push({ vx: 0, vy: 0, g: 500, arr: .8, vida: 1, idade: 0, tam: 8, giro: sorte(0, 6.28), vg: sorte(-7, 7), vento: 0,
                 fase: sorte(0, 6.28), forma: 'ponto', cor: '#fff', ...g });
  }

  // Uma explosão a partir de um ponto. `abre` é o leque, em radianos.
  function explodir(x, y, op = {}) {
    if (!ligadas()) return;
    const m = materia();
    const o = { n: 18, forca: 260, g: 520, vida: .9, tam: 9, angulo: -Math.PI / 2, abre: Math.PI * 2, formas: m.formas, cores: m.cores, ...op };
    for (let i = 0; i < o.n; i++) {
      const a = o.angulo + sorte(-o.abre / 2, o.abre / 2), v = o.forca * sorte(.35, 1);
      soltar({ x: x + Math.cos(a) * (o.raio || 0), y: y + Math.sin(a) * (o.raio || 0), vx: Math.cos(a) * v, vy: Math.sin(a) * v, g: o.g, vida: o.vida * sorte(.6, 1.2), tam: o.tam * sorte(.6, 1.2),
               forma: umDe(o.formas), cor: umDe(o.cores), vento: o.vento || 0, encolhe: o.encolhe, idade: -(o.atraso || 0) / 1000, chao: o.chao, arr: o.arr === undefined ? .9 : o.arr });
    }
    abrirTela();
  }

  // Chuva do alto: confete do tema, cinza da derrota.
  function chover(op = {}) {
    if (!ligadas()) return;
    const m = materia();
    const o = { n: 90, formas: m.formas, cores: m.cores, tam: 12, g: 70, vida: 4.2, vento: 60, espalha: 1.5, ...op };
    for (let i = 0; i < o.n; i++) {
      soltar({ x: sorte(0, window.innerWidth), y: -20, vx: sorte(-30, 30), vy: sorte(90, 230) * (o.lento ? .4 : 1), g: o.g, arr: .25, vento: o.vento,
               vida: o.vida * sorte(.7, 1.1), tam: o.tam * sorte(.6, 1.2), forma: umDe(o.formas), cor: umDe(o.cores), idade: -sorte(0, o.espalha), vg: sorte(-5, 5) });
    }
    abrirTela();
  }

  // A poeira que sobe quando uma peça bate na mesa.
  function poeira(x, y, larg = 80, n = 12) {
    if (!ligadas()) return;
    for (let i = 0; i < n; i++) {
      const lado = i % 2 ? 1 : -1;
      soltar({ x: x + lado * sorte(larg * .25, larg * .5), y, vx: lado * sorte(40, 170), vy: sorte(-55, -5), g: 40, arr: 2.6, vida: sorte(.4, .8), tam: sorte(8, 20), forma: 'nevoa', cor: getComputedStyle(document.documentElement).getPropertyValue('--tb-tinta-2').trim() || '#998', vg: 0 });
    }
    abrirTela();
  }

  function traco(dur, fn, atraso = 0) { tracos.push({ nasce: performance.now() + atraso, dur, fn }); abrirTela(); }

  function onda(x, y, raio, cor, op = {}) {
    if (!ligadas()) return;
    const { dur = 520, grosso = 7, de = .2, atraso = 0 } = op;
    traco(dur, (c, k) => {
      const s = 1 - Math.pow(1 - k, 3);
      c.globalAlpha = (1 - k) * .9; c.strokeStyle = cor; c.lineWidth = grosso * (1 - k) + .5;
      c.beginPath(); c.arc(x, y, raio * (de + (1 - de) * s), 0, 7); c.stroke();
    }, atraso);
  }

  function clarao(x, y, raio, cor, dur = 380) {
    if (!ligadas()) return;
    traco(dur, (c, k) => {
      const g = c.createRadialGradient(x, y, 0, x, y, raio * (.5 + k * .5));
      g.addColorStop(0, cor); g.addColorStop(1, 'rgba(255,255,255,0)');
      c.globalAlpha = (1 - k) * .85; c.fillStyle = g; c.beginPath(); c.arc(x, y, raio, 0, 7); c.fill();
    });
  }

  // Raios de luz girando atrás de algo (subir de nível, crítico).
  function raios(x, y, raio, cor, dur = 1600) {
    if (!ligadas()) return;
    traco(dur, (c, k) => {
      c.translate(x, y); c.rotate(k * 1.1);
      const a = Math.sin(Math.PI * Math.min(1, k * 1.15)) * .5;
      for (let i = 0; i < 14; i++) {
        c.rotate(Math.PI / 7);
        const g = c.createLinearGradient(0, 0, 0, -raio);
        g.addColorStop(0, cor); g.addColorStop(1, 'rgba(255,255,255,0)');
        c.globalAlpha = Math.max(0, a) * (i % 2 ? .55 : 1); c.fillStyle = g;
        c.beginPath(); c.moveTo(-raio * .03, 0); c.lineTo(-raio * .1, -raio); c.lineTo(raio * .1, -raio); c.lineTo(raio * .03, 0); c.fill();
      }
    });
  }

  // Um elemento solto por cima da tela (peça voando, palavra, número).
  function camada() {
    let c = q('fx-camada');
    if (!c) { c = document.createElement('div'); c.id = 'fx-camada'; c.setAttribute('aria-hidden', 'true'); document.body.appendChild(c); }
    return c;
  }
  function solto(classe, x, y, html) {
    const el = document.createElement('div');
    el.className = classe;
    el.style.left = `${x}px`; el.style.top = `${y}px`;
    el.innerHTML = html || '';
    camada().appendChild(el);
    return el;
  }
  function eSome(el, anim, ms) {
    const tirar = () => el.remove();
    if (anim) anim.finished.then(tirar, tirar);
    setTimeout(tirar, ms);
  }
  function palavra(x, y, texto, classe = '') {
    if (!ligadas()) return;
    const el = solto(`fx-palavra ${classe}`, x, y);
    el.textContent = texto;
    // Inteira na tela: na ponta do celular, "+15 XP" saía cortado.
    const meia = el.offsetWidth / 2 * 1.15 + 6;
    el.style.left = `${Math.max(meia, Math.min(window.innerWidth - meia, x))}px`;
    const a = el.animate([
      { opacity: 0, transform: 'translate(-50%,-50%) scale(.4)' },
      { opacity: 1, transform: 'translate(-50%,-70%) scale(1.15)', offset: .18 },
      { opacity: 1, transform: 'translate(-50%,-90%) scale(1)', offset: .65 },
      { opacity: 0, transform: 'translate(-50%,-160%) scale(.95)' },
    ], { duration: 1050, easing: 'ease-out', fill: 'both' });
    eSome(el, a, 1400);
  }

  function tremer(el, forca = 8, ms = 380) {
    if (!ligadas() || !el) return;
    const f = [0, -1, .8, -.55, .35, -.15, 0].map((k, i) => ({ transform: `translate(${k * forca}px, ${(i % 2 ? 1 : -1) * k * forca * .35}px) rotate(${k * forca * .04}deg)` }));
    mover(el, f, { duration: ms, easing: 'linear' });
  }

  // ── A troca de tema ────────────────────────────────────────────────────
  // A mesa nova aparece por cima da velha, numa forma que é do tema: o gelo
  // racha em estrela, a maré sobe, o fogo lambe de baixo para cima.
  const PONTOS = 96;
  const ruido = (i) => { const s = Math.sin(i * 127.1 + 11.7) * 43758.5453; return s - Math.floor(s); };

  function radial(x, y, raio) {
    return (k, W, H) => {
      const longe = Math.hypot(Math.max(x, W - x), Math.max(y, H - y)) * 1.08;
      const p = [];
      for (let i = 0; i < PONTOS; i++) {
        const a = (i / PONTOS) * Math.PI * 2;
        const r = longe * k * raio(a, k, i);
        p.push([x + Math.cos(a) * r, y + Math.sin(a) * r]);
      }
      return p;
    };
  }
  // A frente avança de um lado: 'baixo', 'cima' ou 'esquerda'. `perfil(u, k)`
  // diz quanto cada ponto da frente passa na frente dos outros, em pixels.
  function frente(lado, folga, perfil) {
    return (k, W, H) => {
      const L = lado === 'esquerda' ? W : H, A = lado === 'esquerda' ? H : W, p = [];
      for (let i = 0; i < PONTOS - 2; i++) {
        const u = i / (PONTOS - 3);
        const d = k * (L + 2 * folga) - folga + perfil(u, k, i);
        p.push(lado === 'baixo' ? [u * A, H - d] : lado === 'cima' ? [u * A, d] : [d, u * A]);
      }
      if (lado === 'baixo') p.push([W, H + 50], [0, H + 50]);
      else if (lado === 'cima') p.push([W, -50], [0, -50]);
      else p.push([-50, H], [-50, 0]);
      return p;
    };
  }
  const seg = Math.PI / 3;
  const CHEGADA_DO_TEMA = {
    // Uma casa do tabuleiro que cresce até ser a mesa inteira.
    'pergaminho': (x, y) => radial(x, y, (a) => 1 / Math.cos(((a + seg / 2) % seg) - seg / 2)),
    // Cristais abrindo em estrela.
    'ardosia': (x, y) => radial(x, y, (a, k, i) => 1 + (i % 4 === 0 ? .55 + ruido(i) * .7 : i % 4 === 2 ? .12 : .02) * (1.2 - k * .4)),
    // A copa crescendo, com recortes de folha.
    'floresta': (x, y) => radial(x, y, (a, k) => 1.05 + .16 * Math.abs(Math.sin(a * 7 + k * 2)) + .05 * Math.sin(a * 19)),
    // Uma flor de cinco pétalas.
    'cerejeiras': (x, y) => radial(x, y, (a, k) => 1.02 + .5 * Math.abs(Math.sin((a + k * 1.2) * 2.5))),
    // A rosácea girando.
    'vitral': (x, y) => radial(x, y, (a, k) => 1.02 + .26 * Math.abs(Math.cos((a + k * 2.4) * 6))),
    // A maré sobe.
    'oceano': () => frente('baixo', 90, (u, k) => Math.sin(u * 9 + k * 16) * 34 + Math.sin(u * 21 - k * 22) * 14),
    // O fogo sobe em labaredas.
    'sangue-dragao': () => frente('baixo', 230, (u, k) => {
      const lingua = (n, f) => Math.pow(1 - Math.abs(Math.sin(u * Math.PI * n + f)), 1.7);
      return -90 + lingua(7, k * 5) * 210 + lingua(11, 1 - k * 8) * 110 + Math.sin(u * 5 + k * 9) * 30;
    }),
    // A areia varre da esquerda.
    'poeira-ouro': () => frente('esquerda', 120, (u, k, i) => Math.sin(u * 7 + k * 5) * 60 + ruido(i + Math.floor(k * 20) * 17) * 46),
    // A noite desce em arco.
    'noite-tinta': () => frente('cima', 190, (u) => Math.sin(u * Math.PI) * 190 - 95),
    // As tábuas deslizam uma a uma.
    'taverna': () => (k, W, H) => {
      const n = 9, p = [[-50, -50]];
      for (let j = 0; j < n; j++) {
        const d = Math.max(0, Math.min(1, k * 1.9 - (j % 2 ? j : n - j) * .1)), x = -50 + (W + 100) * (1 - Math.pow(1 - d, 2));
        p.push([x, (j * H) / n - (j ? 0 : 50)], [x, ((j + 1) * H) / n + (j === n - 1 ? 50 : 0)]);
      }
      p.push([-50, H + 50]);
      return p;
    },
    // A imagem liga: uma linha no meio que se abre.
    'orbita': () => (k, W, H) => {
      const l = Math.min(1, k / .38), a = k < .38 ? .004 : .004 + Math.pow((k - .38) / .62, 2) * .62;
      return [[W * (.5 - l / 2), H * (.5 - a)], [W * (.5 + l / 2), H * (.5 - a)], [W * (.5 + l / 2), H * (.5 + a)], [W * (.5 - l / 2), H * (.5 + a)]];
    },
  };
  const _suave = (t) => (t < .5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2);

  function trocarTema(id, de) {
    const raiz = document.documentElement;
    if (id === tema() || !ligadas() || !document.startViewTransition) { applyTheme(id); return; }
    const c = de && aVista(de) ? centro(de) : { x: window.innerWidth / 2, y: window.innerHeight / 2 };
    raiz.classList.add('fx-trocando');
    const troca = document.startViewTransition(() => applyTheme(id));
    const DUR = 950;
    troca.ready.then(() => {
      const W = window.innerWidth, H = window.innerHeight;
      const forma = (CHEGADA_DO_TEMA[id] || CHEGADA_DO_TEMA.pergaminho)(c.x, c.y);
      const passos = 26;
      const quadros = Array.from({ length: passos + 1 }, (_, i) => ({
        clipPath: `polygon(${forma(_suave(i / passos), W, H).map(([x, y]) => `${x.toFixed(1)}px ${y.toFixed(1)}px`).join(',')})`,
      }));
      raiz.animate({ clipPath: quadros.map(k => k.clipPath) }, { duration: DUR, pseudoElement: '::view-transition-new(root)' });
      // O material do tema sai da borda que avança.
      const m = materia(), inicio = performance.now();
      const pulso = setInterval(() => {
        const t = (performance.now() - inicio) / DUR;
        if (t >= 1) { clearInterval(pulso); return; }
        const pts = forma(_suave(t), W, H);
        for (let i = 0; i < 7; i++) {
          const [x, y] = umDe(pts);
          if (x < -20 || y < -20 || x > W + 20 || y > H + 20) continue;
          soltar({ x, y, vx: sorte(-120, 120), vy: sorte(-190, 40), g: 130, vento: 50, vida: sorte(.7, 1.5), tam: sorte(8, 19), forma: umDe(m.formas), cor: umDe(m.cores) });
        }
        abrirTela();
      }, 33);
    }).catch(() => {});
    troca.finished.catch(() => {}).then(() => raiz.classList.remove('fx-trocando'));
  }

  // ── As telas que abrem por cima ────────────────────────────────────────
  // Cada uma chega do seu jeito, e os itens dela entram um a um. `itens` são
  // as peças que caem em sequência; `festa` é o efeito de quando ela abre.
  const inteira = 'inset(-70px -70px -70px -70px)';
  const GESTO = {
    bandeja:  { ms: 480, q: [{ opacity: 0, transform: 'perspective(1600px) translateY(-90px) rotateX(26deg)' }, { opacity: 1, transform: 'perspective(1600px) translateY(5px) rotateX(-2deg)', offset: .66 }, { opacity: 1, transform: 'perspective(1600px)' }] },
    lado:     { ms: 440, q: [{ opacity: 0, transform: 'translateX(-130px) rotate(-1.4deg)' }, { opacity: 1, transform: 'translateX(8px) rotate(.2deg)', offset: .7 }, { opacity: 1, transform: 'none' }] },
    mural:    { ms: 560, q: [{ opacity: 0, transform: 'perspective(2000px) rotateY(-58deg) translateX(-160px)' }, { opacity: 1, transform: 'perspective(2000px) rotateY(5deg)', offset: .7 }, { opacity: 1, transform: 'perspective(2000px)' }] },
    ergue:    { ms: 560, q: [{ opacity: 0, transform: 'translateY(46vh) rotate(-3deg)' }, { opacity: 1, transform: 'translateY(-14px) rotate(.7deg)', offset: .62 }, { opacity: 1, transform: 'translateY(4px) rotate(-.2deg)', offset: .82 }, { opacity: 1, transform: 'none' }] },
    surge:    { ms: 520, q: [{ opacity: 0, transform: 'translateY(26vh) scale(.34)' }, { opacity: 1, transform: 'scale(1.03)', offset: .68 }, { opacity: 1, transform: 'none' }] },
    brasao:   { ms: 620, q: [{ opacity: 0, transform: 'perspective(1800px) rotateY(96deg) scale(.7)' }, { opacity: 1, transform: 'perspective(1800px) rotateY(-9deg) scale(1.02)', offset: .72 }, { opacity: 1, transform: 'perspective(1800px)' }] },
    carimbo:  { ms: 360, q: [{ opacity: 0, transform: 'translateY(-46px) scale(1.16) rotate(-1.6deg)' }, { opacity: 1, transform: 'scale(.975)', offset: .6 }, { opacity: 1, transform: 'none' }] },
    desenrola:{ ms: 620, q: [{ clipPath: 'inset(-70px 49% -70px 49%)' }, { clipPath: inteira }] },
    cortina:  { ms: 600, q: [{ clipPath: 'inset(-70px -70px 100% -70px)' }, { clipPath: inteira }] },
    iris:     { ms: 700, q: [{ clipPath: 'circle(0px at 50% 42%)' }, { clipPath: 'circle(120vmax at 50% 42%)' }] },
    corte:    { ms: 520, q: [
      { clipPath: 'polygon(-10% 108%, -10% 108%, 110% -8%, 110% -8%)' },
      { clipPath: 'polygon(-10% 104%, -6% 112%, 110% -4%, 106% -12%)', offset: .3 },
      { clipPath: 'polygon(-160% 20%, 40% 260%, 260% 80%, 60% -160%)' }] },
    // O tabuleiro vem dobrado ao meio e se abre na mesa.
    desdobra: { ms: 620, q: [
      { clipPath: 'inset(49% -70px 49% -70px)', transform: 'perspective(1900px) rotateX(42deg) scale(.94)' },
      { clipPath: inteira, transform: 'perspective(1900px) rotateX(-4deg) scale(1.005)', offset: .74 },
      { clipPath: inteira, transform: 'perspective(1900px)' }] },
    amanhece: { ms: 900, q: [{ opacity: 0, transform: 'translateY(16px)' }, { opacity: 1, transform: 'none' }] },
  };
  const TELAS = {
    'mapa-overlay':       { gesto: 'desenrola', itens: '.map-passo' },
    // O item aberto fica parado e só a frente dele cai: o painel da direita é
    // filho do cartão, e animar o cartão o prenderia dentro da lista.
    'inventory-overlay':  { gesto: 'ergue', itens: '.inv-slot, .inv-item:not(.inv-item-on), .inv-item-on > .inv-item-frente' },
    'shop-overlay':       { gesto: 'cortina', itens: '.shp-quem, .shp-item' },
    'grimoire-overlay':   { gesto: 'iris', itens: '.grm-vaga, .grm-conhecida, .grm-magia', festa: circuloMagico },
    'rest-overlay':       { gesto: 'amanhece', itens: '.rst-card', festa: fogueira },
    'levelup-overlay':    { gesto: 'brasao', itens: '.lvl-attr, .lvl-bloco', festa: gloria },
    'loot-overlay':       { gesto: 'surge', itens: '.lot-item, .lot-cartao', festa: bauAberto },
    'missoes-overlay':    { gesto: 'mural', itens: '.msn-frente, .msn-parada, .msn-objetivo' },
    'heroi-overlay':      { gesto: 'bandeja', itens: '.hro-atributo, .hro-recurso, .hro-cartao' },
    'pessoa-overlay':     { gesto: 'bandeja', itens: '.lcl-item, .psn-atitude' },
    'local-overlay':      { gesto: 'bandeja', itens: '.lcl-item' },
    'grupo-overlay':      { gesto: 'lado', itens: '.grp-cartao' },
    'elenco-overlay':     { gesto: 'lado', itens: '.elc-cartao' },
    'diario-overlay':     { gesto: 'mural', itens: '.dia-cap-item' },
    'relacoes-overlay':   { gesto: 'bandeja', itens: '.lcl-item' },
    'mundo-overlay':      { gesto: 'bandeja', itens: '.lcl-item' },
    'combat-overlay':     { gesto: 'corte', itens: '' },
    'wizard-overlay':     { gesto: 'desdobra', itens: '.of-hex, .of-regra, .wz-loc-card, .wz-evt-card', festa: dadoNaMesa },
    'edit-overlay':       { gesto: 'ergue', itens: '.of-hex, .of-regra, .of-fileira > .of-painel, .of-col > .of-painel, .of-relogio' },
    'import-overlay':     { gesto: 'desenrola', itens: '.of-hex, .of-casa' },
    'mestre-overlay':     { gesto: 'ergue', itens: '' },
    'rapida-overlay':     { gesto: 'ergue', itens: '.mr-missao, .mr-mini' },
    'rapida-fim-overlay': { gesto: 'mural', itens: '.mr-nums > *, .mr-quem' },
    'guide-overlay':      { gesto: 'mural', itens: '.guide-casa, .guide-sec' },
    'dialog-overlay':     { gesto: 'carimbo', itens: '', festa: avisoCaiu },
  };
  const NOMES = Object.keys(TELAS);

  // Os itens caem um depois do outro. A tela pode se redesenhar no meio (o
  // estado novo chega do servidor): as peças novas continuam de onde as
  // velhas estavam, em vez de cair de novo. Um clique encerra a entrada.
  function escalonar(raiz, seletor, { passo = 34, cada = 380, teto = 1900 } = {}) {
    if (!seletor) return;
    let t0 = 0;
    const abriu = performance.now();
    const feitas = new WeakSet();
    const rodada = () => {
      const agora = performance.now();
      const peças = [...raiz.querySelectorAll(seletor)].filter(aVista).slice(0, 36);
      if (!peças.length) return;
      if (!t0) t0 = agora;
      peças.forEach((el, i) => {
        if (feitas.has(el)) return;
        feitas.add(el);
        const atraso = i * passo - (agora - t0);
        if (atraso < -cada) return;
        // Propriedades soltas, e não transform: a peça que já tem um (o
        // gênero escolhido, maior que os outros) cai sem perder o dela.
        mover(el, [{ opacity: 0, translate: '0 -30px', rotate: `${i % 2 ? 2.5 : -2.5}deg`, scale: 1.06 },
                   { opacity: 1, translate: '0 3px', rotate: '0deg', scale: .985, offset: .62 }, { opacity: 1, translate: '0 0', rotate: '0deg', scale: 1 }],
              { duration: cada, delay: atraso });
      });
    };
    rodada();
    const olho = new MutationObserver(() => {
      if (!ligadas() || performance.now() - abriu > teto || (t0 && performance.now() - t0 > 36 * passo + cada)) { olho.disconnect(); return; }
      rodada();
    });
    olho.observe(raiz, { childList: true, subtree: true });
    setTimeout(() => olho.disconnect(), teto);
    raiz.addEventListener('pointerdown', () => olho.disconnect(), { once: true, capture: true });
  }

  function abriu(el) {
    const cfg = TELAS[el.id];
    const frame = el.firstElementChild;
    if (!cfg || !frame) return;
    mover(el, [{ opacity: 0 }, { opacity: 1 }], { duration: 200, easing: 'ease-out' });
    const g = GESTO[cfg.gesto];
    mover(frame, g.q, { duration: g.ms, easing: 'cubic-bezier(.25,.7,.3,1)' });
    escalonar(frame, cfg.itens);
    if (cfg.festa) cfg.festa(el, frame);
  }

  // Fechar: a tela de verdade some na hora (quem pergunta se está aberta ouve
  // a verdade) e uma cópia dela é levantada da mesa e levada embora.
  const _rolagens = new WeakMap();
  document.addEventListener('scroll', (e) => {
    if (e.target instanceof Element) _rolagens.set(e.target, e.target.scrollTop);
  }, true);
  function fechou(el) {
    const copia = el.cloneNode(true);
    copia.classList.remove('hidden');
    copia.classList.add('tela-saindo');
    copia.setAttribute('aria-hidden', 'true');
    copia.inert = true;
    copia.querySelectorAll('input[type=radio]').forEach(r => { r.name = `${r.name || 'r'}-saindo`; });
    el.after(copia);
    const orig = el.querySelectorAll('*'), dup = copia.querySelectorAll('*');
    orig.forEach((o, i) => { if (_rolagens.has(o) && dup[i]) dup[i].scrollTop = _rolagens.get(o); });
    const dialogo = el.id === 'dialog-overlay';
    const op = { duration: dialogo ? 170 : 250, easing: SAIDA, fill: 'forwards' };
    const a = copia.animate([{ opacity: 1 }, { opacity: 0 }], op);
    copia.firstElementChild?.animate([{ transform: 'none' }, { transform: dialogo ? 'translateY(-26px) scale(.94)' : 'perspective(1600px) translateY(-110px) rotateX(16deg) scale(.97)' }], op);
    eSome(copia, a, 700);
  }

  function vigiarTelas() {
    const seletor = NOMES.map(n => `#${n}`).join(',');
    new MutationObserver((mudancas) => {
      if (!ligadas()) return;
      const vistas = new Set();
      for (const m of mudancas) {
        const el = m.target;
        if (!(el instanceof Element) || vistas.has(el) || el.classList.contains('tela-saindo') || !el.matches(seletor)) continue;
        vistas.add(el);
        const antes = (m.oldValue || '').split(/\s+/).includes('hidden'), agora = el.classList.contains('hidden');
        if (antes && !agora) abriu(el);
        else if (!antes && agora) fechou(el);
      }
    }).observe(document.body, { attributes: true, attributeFilter: ['class'], attributeOldValue: true, subtree: true });
  }

  function avisoCaiu(el) {
    const caixa = el.firstElementChild;
    const selo = caixa.querySelector('.aviso-selo');
    mover(selo, [{ opacity: 0, transform: 'scale(2.1) rotate(-24deg)' }, { opacity: 1, transform: 'scale(.92) rotate(3deg)', offset: .7 }, { opacity: 1, transform: 'none' }], { duration: 380, delay: 170 });
    const caiu = setTimeout(() => {
      if (!aVista(selo)) return;
      const c = centro(selo);
      if (caixa.classList.contains('aviso-danger')) {
        tremer(caixa, 7, 340);
        explodir(c.x, c.y, { n: 12, forca: 220, formas: ['caco'], cores: ['#b3261e', '#e2735a', '#5c1a14'], tam: 9 });
      } else if (caixa.classList.contains('aviso-success')) explodir(c.x, c.y, { n: 18, forca: 300 });
      else poeira(c.x, c.y + c.r * .7, c.l, 8);
    }, 420);
    el.addEventListener('pointerdown', () => clearTimeout(caiu), { once: true });
  }

  function circuloMagico(el) {
    const x = window.innerWidth / 2, y = window.innerHeight * .42, R = Math.min(420, window.innerWidth * .42);
    traco(1500, (c, k) => {
      const a = Math.sin(Math.PI * k);
      c.translate(x, y); c.rotate(k * 1.4); c.globalAlpha = a * .75; c.strokeStyle = '#a98be0'; c.lineWidth = 2.5;
      c.shadowColor = '#8a5fe0'; c.shadowBlur = 14 * escala;
      const s = .5 + .5 * Math.min(1, k * 2);
      c.beginPath(); c.arc(0, 0, R * s, 0, 7); c.stroke();
      c.beginPath(); c.arc(0, 0, R * s * .82, 0, 7); c.stroke();
      for (const g of [0, Math.PI]) {
        c.beginPath();
        for (let i = 0; i < 4; i++) c.lineTo(Math.cos(g + i * 2.0944) * R * s * .82, Math.sin(g + i * 2.0944) * R * s * .82);
        c.stroke();
      }
      for (let i = 0; i < 12; i++) { const b = i * .5236; c.save(); c.translate(Math.cos(b) * R * s * .91, Math.sin(b) * R * s * .91); c.rotate(b); c.strokeRect(-5, -5, 10, 10); c.restore(); }
    });
  }

  function gloria() {
    const x = window.innerWidth / 2, y = window.innerHeight * .4;
    raios(x, y, Math.max(window.innerWidth, 900) * .6, 'rgba(255,214,110,.85)', 1900);
    setTimeout(() => { if (ligadas()) { explodir(x, y, { n: 46, forca: 620, g: 420, vida: 1.5, tam: 12, formas: ['estrela', 'moeda'], cores: ['#ffd66e', '#c9a64a', '#fff3cf'] }); } }, 380);
  }

  function bauAberto() {
    const x = window.innerWidth / 2, y = window.innerHeight * .62;
    setTimeout(() => {
      if (!ligadas()) return;
      clarao(x, y, 340, 'rgba(255,220,130,.9)', 700);
      explodir(x, y, { n: 34, forca: 760, g: 1150, vida: 1.5, tam: 13, abre: 1.5, formas: ['moeda'], cores: ['#e2b04c', '#ffd66e', '#c9a64a'], arr: .3 });
    }, 260);
  }

  // As brasas da fogueira sobem enquanto a tela do descanso está aberta.
  function fogueira(el) {
    const sobe = setInterval(() => {
      const fogo = el.querySelector('.rst-fogo');
      if (el.classList.contains('hidden') || !el.isConnected || !aVista(fogo)) { clearInterval(sobe); return; }
      if (!ligadas()) return;
      const c = centro(fogo);
      for (let i = 0; i < 2; i++) soltar({ x: c.x + sorte(-c.l * .3, c.l * .3), y: c.y - c.a * .1, vx: sorte(-18, 18), vy: sorte(-130, -60), g: -22, arr: .3, vento: 28, vida: sorte(1, 2.2), tam: sorte(4, 9), forma: 'brasa', cor: umDe(['#ffb054', '#ff7a2e', '#ffd98a']), encolhe: true });
      abrirTela();
    }, 130);
  }

  // Trocar de página dentro de uma tela (diário, passos de criar e editar):
  // o conteúdo muda na hora e chega deslizando do lado de onde vem.
  async function deslizar(el, direcao, trocar) {
    if (trocar) await trocar();
    if (!el || !ligadas()) return;
    mover(el, [{ opacity: 0, transform: `translateX(${direcao > 0 ? 90 : -90}px) rotate(${direcao > 0 ? 1 : -1}deg)` },
               { opacity: 1, transform: `translateX(${direcao > 0 ? -7 : 7}px)`, offset: .7 }, { opacity: 1, transform: 'none' }], { duration: 380 });
  }

  // ── As telas de criar e editar ─────────────────────────────────────────
  // A peça do disco vira e mostra a outra face.
  function virarPeca(el) {
    mover(el, [{ transform: 'perspective(500px) rotateY(-100deg) scale(.86)' }, { transform: 'perspective(500px) rotateY(16deg) scale(1.08)', offset: .62 }, { transform: 'perspective(500px)' }], { duration: 460 });
  }

  // O peão já está na casa nova; a animação o traz da antiga num salto.
  function pularCasa(el, dx) {
    mover(el, [{ translate: `${dx}px 0`, scale: '1 1' }, { translate: `${dx}px 0`, scale: '1.14 .84', offset: .14 },
               { translate: `${dx / 2}px -46px`, scale: '.95 1.08', offset: .52 },
               { translate: '0 0', scale: '1.12 .86', offset: .84 }, { translate: '0 0', scale: '1 1' }], { duration: 520, easing: 'ease-in-out' });
    poeiraDaqui(el, 430, 7);
  }
  function poeiraDaqui(el, quando, quantas) {
    setTimeout(() => {
      if (!ligadas() || !aVista(el)) return;
      const c = centro(el);
      poeira(c.x, c.y + c.a / 2, Math.min(c.l * 1.2, 320), quantas);
    }, quando);
  }

  // Uma página do guia: gira pela lombada, do lado de onde ela vem.
  function virarPagina(el, direcao) {
    if (!el || !ligadas()) return;
    el.style.transformOrigin = direcao > 0 ? '0 50%' : '100% 50%';
    mover(el, [{ opacity: 0, transform: `perspective(1800px) rotateY(${direcao > 0 ? 68 : -68}deg)` }, { opacity: 1, transform: `perspective(1800px) rotateY(${direcao > 0 ? -5 : 5}deg)`, offset: .7 }, { opacity: 1, transform: 'perspective(1800px)' }], { duration: 460 });
  }

  // Outra pessoa do elenco: a ficha desliza do lado dela, painel por painel.
  function fichaChega(el, direcao) {
    if (!el || !ligadas()) return;
    const dx = direcao > 0 ? 44 : -44;
    [...el.querySelectorAll('.cwc-header, .of-fileira > .of-painel, .of-correcao, .of-col > .of-painel')].filter(aVista).slice(0, 9).forEach((p, i) =>
      mover(p, [{ opacity: 0, translate: `${dx}px 0`, rotate: `${direcao > 0 ? .8 : -.8}deg` }, { opacity: 1, translate: `${-dx / 12}px 0`, rotate: '0deg', offset: .7 }, { opacity: 1, translate: '0 0', rotate: '0deg' }],
            { duration: 360, delay: i * 45 }));
  }

  // Algo novo entra na mesa: cai de cima e levanta poeira.
  function pecaNova(el) {
    if (!el || !ligadas()) return;
    mover(el, [{ opacity: 0, translate: '0 -70px', rotate: '-5deg', scale: 1.12 }, { opacity: 1, translate: '0 4px', rotate: '.6deg', scale: .975, offset: .6 }, { opacity: 1, translate: '0 0', rotate: '0deg', scale: 1 }], { duration: 430 });
    poeiraDaqui(el, 250, 10);
  }

  // O carimbo de "feito" na casa de um passo.
  function carimbou(el, atraso = 0) {
    if (!el || !ligadas()) return;
    mover(el, [{ scale: 2.3, rotate: '-22deg', opacity: .2 }, { scale: .88, rotate: '3deg', opacity: 1, offset: .62 }, { scale: 1, rotate: '0deg', opacity: 1 }], { duration: 360, delay: atraso });
    setTimeout(() => { if (!ligadas() || !aVista(el)) return; const c = centro(el); explodir(c.x, c.y, { n: 14, forca: 240, tam: 8 }); }, 220 + atraso);
  }

  // Uma lista (ou um painel) que trocou de conteúdo: entra curta, do lado de
  // onde veio (-1 esquerda, 1 direita, 0 de baixo).
  function trazer(raiz, seletor, lado = 0) {
    if (!raiz || !ligadas()) return;
    const pecas = (seletor ? [...raiz.querySelectorAll(seletor)] : [raiz]).filter(aVista).slice(0, 18);
    pecas.forEach((el, i) => mover(el, [{ opacity: 0, translate: lado ? `${lado * 36}px 0` : '0 16px' }, { opacity: 1, translate: '0 0' }], { duration: 250, delay: i * 24 }));
  }

  // Trocar de aba ou de filtro e escolher na lista: [o que se toca, o que se
  // redesenha, as peças dele]. Nas abas, o lado é o da aba tocada; tocar na que
  // já está aberta não anima. As telas não precisam avisar. O cartão que guarda
  // o painel aberto fica parado (o da missão, o do item): movê-lo levaria o
  // painel para dentro da lista.
  const TROCAS = [
    ['#shop-overlay :is(.shp-aba, .shp-filtro, .shp-quem)', '#shp-lista', '.shp-item', true],
    ['#shp-lista .shp-item', '#shp-painel', ':scope > *'],
    ['#msn-abas .msn-aba', '#msn-lista', '.msn-frente', true],
    ['#msn-lista .msn-frente', '#msn-lista', '.msn-sel .msn-dentro'],
    ['#rel-abas .elc-filtro', '#rel-lista', '.lcl-item', true],
    ['#mnd-abas .elc-filtro', '#mnd-lista', '.lcl-item', true],
    ['#elc-filtros .elc-filtro', '#elc-lista', '.elc-cartao', true],
    ['#grm-filtros .grm-filtro', '#grm-lista', '.grm-magia', true],
    ['#map-modo-lista', '#map-arvore', '.map-linha', true],
    ['#map-modo-desenho', '#map-mesa', '.map-peca', true],
    ['#map-mesa .map-peca', '#map-painel', ':scope > *'],
    ['#inv-bolsas .inv-quem-sel', '#inv-itens', '.inv-item:not(.inv-item-on), .inv-item-on > .inv-item-frente', true],
  ];
  const LIGADA = '[aria-selected="true"], [aria-pressed="true"], .shp-aba-on, .shp-quem-on, .grm-filtro-on';
  let _olhoDaTroca = null;
  function vigiarTrocas() {
    // Antes do clique: depois dele a aba tocada já é a ligada, e a velha sumiu.
    document.addEventListener('click', (ev) => {
      if (_olhoDaTroca) { _olhoDaTroca.disconnect(); _olhoDaTroca = null; }
      if (!ligadas() || !ev.target.closest) return;
      for (const [quem, onde, pecas, abas] of TROCAS) {
        const tocado = ev.target.closest(quem);
        if (!tocado) continue;
        const raiz = document.querySelector(onde);
        if (!raiz) return;
        const irmas = [...tocado.parentElement.children], ligada = irmas.findIndex(b => b.matches(LIGADA));
        const lado = abas ? Math.sign(irmas.indexOf(tocado) - ligada) : 0;
        if (abas && !lado) return;
        // A lista muda na hora ou quando o servidor responde; "carregando" não conta.
        const olho = _olhoDaTroca = new MutationObserver(() => { if (!raiz.querySelector(pecas)) return; olho.disconnect(); if (_olhoDaTroca === olho) _olhoDaTroca = null; trazer(raiz, pecas, abas ? lado : 0); });
        olho.observe(raiz, { childList: true });
        setTimeout(() => olho.disconnect(), 2500);
        return;
      }
    }, true);
  }

  // ── A missão rápida ────────────────────────────────────────────────────
  // O fim: a faixa é carimbada; na derrota, a peça tomba e chove cinza.
  function missaoAcabou(corpo, desfecho) {
    if (!corpo || !ligadas()) return;
    const peca = corpo.querySelector('.mr-centro > .peca'), faixa = corpo.querySelector('.mr-faixa');
    if (desfecho === 'derrota') {
      mover(peca, [{ transform: 'none' }, { transform: 'rotate(-9deg)', offset: .22 }, { transform: 'translateY(12px) rotate(19deg)', offset: .55 }, { transform: 'translateY(4px) rotate(11deg)', offset: .75 }, { transform: 'none' }], { duration: 1300, easing: 'ease-in-out' });
      mover(faixa, [{ opacity: 0, translate: '0 -46px', rotate: '-7deg' }, { opacity: 1, translate: '0 6px', rotate: '4deg', offset: .6 }, { opacity: 1, translate: '0 0', rotate: '0deg' }], { duration: 760, delay: 420 });
      if (aVista(peca)) setTimeout(() => { if (ligadas() && aVista(peca)) { const c = centro(peca); poeira(c.x, c.y + c.a * .4, c.l, 18); } }, 700);
      chover({ n: 60, formas: ['ponto', 'caco'], cores: ['#8d8f99', '#5b5d68', '#c9cbd3'], tam: 7, lento: true, g: 12, vida: 5, vento: 30 });
      corpo.querySelectorAll('.mr-trilha .mal').forEach((c, i) => mover(c, [0, -5, 5, -3, 0].map(v => ({ transform: `translateX(${v}px)` })), { duration: 360, delay: 900 + i * 120, easing: 'linear' }));
      return;
    }
    // A tela ainda está chegando (o gesto dela leva meio segundo): espera pousar.
    const quadro = corpo.closest('#rapida-fim-overlay')?.firstElementChild, em = quadro && quadro.getAnimations().length ? 520 : 0;
    carimbou(faixa, em);
    setTimeout(() => { if (ligadas() && aVista(peca)) { const c = centro(peca); raios(c.x, c.y, c.l * .95, 'rgba(255,214,110,.8)', desfecho === 'custo' ? 1100 : 2000); } }, em + 160);
    mover(peca, [{ transform: 'none' }, { transform: 'translateY(-22px) scale(1.05)', offset: .4 }, { transform: 'none' }], { duration: 620, delay: em + 160 });
    if (desfecho !== 'custo') chover({ n: 90 });
  }
  // Os segredos que ficaram: cada um vira, como uma ficha de costas.
  function revelou(linhas) {
    if (!ligadas()) return;
    [...linhas].forEach((li, i) => {
      mover(li, [{ opacity: 0, transform: 'perspective(700px) rotateX(-95deg)' }, { opacity: 1, transform: 'perspective(700px) rotateX(14deg)', offset: .65 }, { opacity: 1, transform: 'perspective(700px)' }], { duration: 480, delay: i * 170 });
      setTimeout(() => { const s = li.querySelector('.mr-sinal'); if (ligadas() && aVista(s)) { const c = centro(s); onda(c.x, c.y, 34, '#8a70b8'); explodir(c.x, c.y, { n: 10, forca: 150, formas: ['estrela'], cores: ['#b58ae0', '#e6d9ff', '#ffd66e'], tam: 9 }); } }, 260 + i * 170);
    });
  }

  // O dado do Oráculo rola para dentro da mesa quando ela se abre.
  function dadoNaMesa(el) {
    const dado = el.querySelector('.of-oraculo-dado');
    if (aVista(dado)) mover(dado, [{ opacity: 0, translate: '260px -60px', rotate: '620deg' }, { opacity: 1, translate: '-14px 0', rotate: '-24deg', offset: .74 }, { opacity: 1, translate: '0 0', rotate: '0deg' }], { duration: 1000, delay: 260 });
  }

  // ── Entre as páginas: menu, jogo, login ────────────────────────────────
  const hexagono = (x, y, r) => `polygon(${Array.from({ length: 6 }, (_, i) => {
    const a = i * seg - Math.PI / 2; return `${(x + Math.cos(a) * r).toFixed(1)}px ${(y + Math.sin(a) * r).toFixed(1)}px`; }).join(',')})`;

  // O véu de uma mesa a outra é uma casa do tabuleiro, com o aro naval e o
  // filete de ouro: três folhas sextavadas, uma um pouco menor que a outra.
  function casaGigante(veu) {
    const folhas = ['fx-folha aro', 'fx-folha filete', 'fx-folha mesa'].map(c => { const i = document.createElement('i'); i.className = c; return i; });
    veu.prepend(...folhas);
    return (x, y, quadros, op) => folhas.map((f, n) => f.animate(
      quadros.map(({ r, ...k }) => ({ ...k, clipPath: hexagono(x, y, r ? r + [22, 10, 5][n] : 0) })), { fill: 'forwards', ...op }))[0].finished;
  }

  // A câmera mergulha numa peça: o sextavado dela cresce até cobrir a tela,
  // já com a cara da mesa que vem a seguir.
  function mergulhar(peca, titulo) {
    if (!ligadas()) return Promise.resolve();
    const c = aVista(peca) ? centro(peca) : { x: window.innerWidth / 2, y: window.innerHeight / 2, r: 60 };
    const veu = document.createElement('div');
    veu.className = 'fx-veu';
    veu.innerHTML = '<h1></h1>';
    veu.firstChild.textContent = titulo || '';
    document.body.appendChild(veu);
    const longe = Math.hypot(window.innerWidth, window.innerHeight) * 1.2;
    const mesa = document.querySelector('.tb-mesa');
    if (mesa) {
      const m = mesa.getBoundingClientRect();
      mesa.style.transformOrigin = `${c.x - m.left}px ${c.y - m.top}px`;
      mesa.animate([{ transform: 'none' }, { transform: 'scale(2.6)' }], { duration: 620, easing: 'cubic-bezier(.6,0,.9,.5)', fill: 'forwards' });
    }
    mover(veu.firstChild, [{ opacity: 0, transform: 'translateY(26px) scale(.9)' }, { opacity: 1, transform: 'none' }], { duration: 300, delay: 340 });
    return casaGigante(veu)(c.x, c.y, [{ r: 0 }, { r: c.r * .85, offset: .35, easing: 'cubic-bezier(.7,0,.8,.4)' }, { r: longe }], { duration: 620 })
      .then(() => espera(60), () => {});
  }

  // Sair do jogo: a mesa é coberta de cima para baixo.
  function cobrirMesa(texto) {
    if (!ligadas()) return Promise.resolve();
    const veu = document.createElement('div');
    veu.className = 'fx-veu';
    veu.innerHTML = '<h1></h1>';
    veu.firstChild.textContent = texto || '';
    document.body.appendChild(veu);
    mover(veu.firstChild, [{ opacity: 0, transform: 'translateY(-30px)' }, { opacity: 1, transform: 'none' }], { duration: 320, delay: 260 });
    return veu.animate([{ clipPath: 'inset(0 0 100% 0)' }, { clipPath: 'inset(0 0 0 0)' }], { duration: 480, easing: 'cubic-bezier(.5,0,.2,1)', fill: 'forwards' }).finished.then(() => espera(180), () => {});
  }

  // A página voltou do cache do navegador no meio de uma saída.
  function limpar() {
    document.querySelectorAll('.fx-veu, #fx-camada > *').forEach(e => e.remove());
    const mesa = document.querySelector('.tb-mesa');
    if (mesa) { mesa.getAnimations().forEach(a => a.cancel()); mesa.style.transformOrigin = ''; }
  }

  // Chegar ao jogo: o véu encolhe numa peça, que some com um estalo, e a mesa
  // é posta: a placa cai, os heróis entram, os atalhos pulam.
  function chegarNaMesa() {
    const veu = q('tb-chegada');
    if (!veu) return;
    if (!ligadas()) { veu.remove(); return; }
    const r = veu.getBoundingClientRect();
    const x = r.width / 2, y = r.height * .46, longe = Math.hypot(r.width, r.height);
    const abrir = casaGigante(veu);
    veu.classList.add('aberta');
    veu.querySelector('h1').animate([{ opacity: 0, transform: 'scale(.9)' }, { opacity: 1, transform: 'none', offset: .2 }, { opacity: 1, transform: 'none', offset: .62 }, { opacity: 0, transform: 'scale(.6)' }], { duration: 800, fill: 'both' });
    if (window.Pecas) {
      const d = document.createElement('span');
      d.className = 'chegada-dado';
      d.style.left = `${x}px`; d.style.top = `${y}px`;
      d.innerHTML = window.Pecas.d20();
      veu.appendChild(d);
      d.animate([{ opacity: 0, transform: 'translate(-50%,-50%) scale(.3) rotate(-260deg)' }, { opacity: 1, transform: 'translate(-50%,-50%) scale(1)', offset: .6 }, { opacity: 1, transform: 'translate(-50%,-50%)', offset: .75 }, { opacity: 0, transform: 'translate(-50%,-50%) scale(.1) rotate(120deg)' }], { duration: 700, delay: 560, fill: 'both' });
    }
    abrir(x, y, [{ r: longe }, { r: longe, offset: .42 }, { r: 120, offset: .78, easing: SAIDA }, { r: 0 }], { duration: 1250, easing: 'cubic-bezier(.5,0,.3,1)' }).catch(() => {}).then(() => {
      veu.remove();
      explodir(r.left + x, r.top + y, { n: 26, forca: 420, g: 300, vida: 1.2, tam: 12, vento: 40 });
    });
    const t = 640;
    mover(document.querySelector('.sb-onde'), [{ opacity: 0, transform: 'translateY(-120px)' }, { opacity: 1, transform: 'translateY(8px)', offset: .6 }, { opacity: 1, transform: 'none' }], { duration: 560, delay: t });
    mover(q('input-area'), [{ opacity: 0, transform: 'translateY(110px)' }, { opacity: 1, transform: 'translateY(-6px)', offset: .65 }, { opacity: 1, transform: 'none' }], { duration: 520, delay: t + 120 });
    mover(q('chat-history'), [{ opacity: 0, transform: 'translateY(24px)' }, { opacity: 1, transform: 'none' }], { duration: 460, delay: t + 60 });
    emFila(q('sb-herois'), '.sb-heroi', t + 140, (i) => [{ opacity: 0, transform: 'translateX(-130px) rotate(-4deg)' }, { opacity: 1, transform: 'translateX(8px)', offset: .68 }, { opacity: 1, transform: 'none' }]);
    emFila(q('sb-atalhos'), '.sb-atalho', t + 200, () => [{ opacity: 0, transform: 'scale(.2) rotate(-80deg)' }, { opacity: 1, transform: 'scale(1.12) rotate(6deg)', offset: .7 }, { opacity: 1, transform: 'none' }], 55);
  }
  // Como escalonar, mas com hora marcada: os cartões da margem só chegam
  // quando a memória carrega.
  function emFila(raiz, seletor, quando, quadros, passo = 80) {
    if (!raiz) return;
    const t0 = performance.now() + quando, feitas = new WeakSet();
    const rodada = () => [...raiz.querySelectorAll(seletor)].forEach((el, i) => {
      if (feitas.has(el)) return;
      feitas.add(el);
      const atraso = t0 + i * passo - performance.now();
      if (atraso > -300) mover(el, quadros(i), { duration: 440, delay: atraso });
    });
    rodada();
    const olho = new MutationObserver(rodada);
    olho.observe(raiz, { childList: true, subtree: true });
    setTimeout(() => olho.disconnect(), quando + 900);
  }

  // ── O login ────────────────────────────────────────────────────────────
  function entrada() {
    const mundo = document.querySelector('#mundo .mundo');
    if (!mundo) return;
    const d20 = document.querySelector('#marca-d20');
    if (d20) d20.addEventListener('click', () => rolarMarca(d20));
    if (!ligadas()) return;
    // Cada peça levanta poeira quando bate na mesa.
    mundo.querySelectorAll('.peca-cai').forEach((p, i) => {
      if (i < 7) aoPousar(p, 'pecaCai', .5, () => { const c = centro(p); poeira(c.x, c.y + c.a * .42, c.l, 9); });
    });
    if (d20) setTimeout(() => rolarMarca(d20, 20), 900);
    // A mesa inclina de leve atrás do mouse.
    if (window.matchMedia('(hover: hover) and (min-width: 901px)').matches) {
      let pedido = 0;
      window.addEventListener('pointermove', (e) => {
        if (pedido || !ligadas()) return;
        pedido = requestAnimationFrame(() => {
          pedido = 0;
          mundo.style.transform = `perspective(1400px) rotateY(${((e.clientX / window.innerWidth) - .5) * 9}deg) rotateX(${(.5 - e.clientY / window.innerHeight) * 7}deg)`;
        });
      });
    }
  }
  function rolarMarca(el, valor) {
    if (!ligadas()) return;
    const svg = el.querySelector('svg'), num = svg && svg.querySelector('text');
    if (!num || !aVista(svg) || el.dataset.rolando) return;
    el.dataset.rolando = '1';
    const fim = valor || 1 + Math.floor(Math.random() * 20);
    const troca = setInterval(() => { num.textContent = 1 + Math.floor(Math.random() * 20); }, 70);
    mover(el, [{ transform: 'translateX(-190px) rotate(-900deg)' }, { transform: 'translate(-70px,-58px) rotate(-420deg)', offset: .45 }, { transform: 'translate(-22px,0) rotate(-120deg)', offset: .7 }, { transform: 'translate(-8px,-14px) rotate(-40deg)', offset: .85 }, { transform: 'none' }], { duration: 1000, easing: 'ease-out' });
    setTimeout(() => {
      clearInterval(troca); num.textContent = fim; delete el.dataset.rolando;
      const c = centro(el);
      if (fim === 20) { raios(c.x, c.y, 150, 'rgba(255,214,110,.9)', 1100); explodir(c.x, c.y, { n: 26, forca: 320, formas: ['estrela'], cores: ['#ffd66e', '#c9a64a', '#8a70b8'], tam: 12, vida: 1.1 }); }
      else if (fim === 1) { tremer(el, 9); explodir(c.x, c.y, { n: 10, forca: 180, formas: ['caco'], cores: ['#6f58a8', '#4b3c78'] }); }
      else poeira(c.x, c.y + c.r, c.l, 8);
    }, 1000);
  }
  // Senha errada: o painel nega com a cabeça. Entrou: as peças comemoram.
  function negado() { tremer(q('auth-painel'), 12, 460); }
  // Entrar ou criar conta: os campos chegam do lado da aba tocada.
  function trocouDeAba(lado) { trazer(q('auth-form'), ':scope > *', lado); }
  // O recado do e-mail: a carta chega voando, a ampulheta vira, o certo é carimbado.
  function recadoDoEmail(desenho) {
    const aviso = document.querySelector('#auth-painel .tb-aviso-auth'), svg = aviso && aviso.querySelector('svg');
    if (!aviso || !ligadas()) return;
    trazer(aviso, ':scope > :not(svg)');
    if (desenho === 'certo') { carimbou(svg); return; }
    mover(svg, desenho === 'carta' ? [{ opacity: 0, transform: 'translate(-220px,-90px) rotate(-28deg) scale(.6)' }, { opacity: 1, transform: 'translate(10px,4px) rotate(5deg) scale(1.08)', offset: .7 }, { opacity: 1, transform: 'none' }]
      : [{ transform: 'rotate(-180deg)' }, { transform: 'rotate(12deg)', offset: .75 }, { transform: 'none' }], { duration: 640 });
  }
  function entrou() {
    if (!ligadas()) return Promise.resolve();
    document.querySelectorAll('#mundo .peca-cai').forEach((p, i) => mover(p, [{ transform: 'none' }, { transform: 'translateY(-26px)', offset: .4 }, { transform: 'none' }], { duration: 360, delay: i * 28, easing: 'ease-out' }));
    return espera(200).then(() => mergulhar(document.querySelector('#mundo .peca-cai:nth-of-type(4)') || q('mundo'), ''));
  }

  // ── O menu ─────────────────────────────────────────────────────────────
  // A peça escolhida bate na mesa, e os peões do grupo pulam em cima dela.
  function palco(el) {
    if (!ligadas()) return;
    const peca = el.querySelector('.tb-palco-peca .peca');
    if (!peca) return;
    aoPousar(peca, 'pecaBate', .5, () => {
      const c = centro(peca);
      poeira(c.x, c.y + c.a * .45, c.l, 18);
      explodir(c.x, c.y + c.a * .42, { n: 16, forca: 300, g: 420, abre: 2.6, tam: 10 });
    });
  }
  function tirarPeca(el) {
    if (!ligadas() || !aVista(el)) return Promise.resolve();
    const c = centro(el);
    explodir(c.x, c.y, { n: 16, forca: 240, formas: ['caco', 'ponto'] });
    const a = el.animate([{ transform: 'none' }, { transform: 'translateY(-34px) rotate(-9deg)', offset: .25 }, { transform: `translateY(${window.innerHeight - c.y + 200}px) rotate(58deg)` }], { duration: 640, easing: SAIDA, fill: 'forwards' });
    return a.finished.catch(() => {});
  }

  // ── A cena ─────────────────────────────────────────────────────────────
  // O lugar mudou: a placa vira e mostra o nome novo.
  function virarPlaca() {
    const placa = document.querySelector('.sb-onde');
    if (!ligadas() || !aVista(placa)) return;
    mover(placa, [{ transform: 'perspective(900px) rotateX(-96deg)' }, { transform: 'perspective(900px) rotateX(16deg)', offset: .6 }, { transform: 'perspective(900px) rotateX(-5deg)', offset: .82 }, { transform: 'perspective(900px)' }], { duration: 820 });
    mover(q('sb-medalhao'), [{ transform: 'scale(0) rotate(-200deg)' }, { transform: 'scale(1.2) rotate(12deg)', offset: .75 }, { transform: 'none' }], { duration: 620, delay: 260 });
    const c = centro(placa);
    setTimeout(() => explodir(c.x, c.y + c.a / 2, { n: 22, forca: 240, g: 160, vida: 1.5, vento: 60, abre: 2.8, angulo: Math.PI / 2, tam: 12 }), 330);
  }
  // O dia virou: o sol ou a lua cruza a mesa, e a luz muda com ele.
  function passarODia(noite) {
    if (!ligadas() || document.querySelector('.fx-ceu')) return;
    const el = document.createElement('div');
    el.className = `fx-ceu ${noite ? 'noite' : 'dia'}`;
    el.innerHTML = `<i></i><b>${noite ? 'Anoitece' : 'Amanhece'}</b>`;
    camada().appendChild(el);
    const W = window.innerWidth, H = window.innerHeight;
    el.firstChild.animate(Array.from({ length: 13 }, (_, i) => { const k = i / 12; return { transform: `translate(${-120 + k * (W + 240)}px, ${H * .42 - Math.sin(k * Math.PI) * H * .34}px)` }; }), { duration: 2100, easing: 'ease-in-out', fill: 'both' });
    el.lastChild.animate([{ opacity: 0, transform: 'translate(-50%, 16px)' }, { opacity: 1, transform: 'translate(-50%, 0)', offset: .3 }, { opacity: 1, transform: 'translate(-50%, 0)', offset: .75 }, { opacity: 0, transform: 'translate(-50%, -10px)' }], { duration: 2100, fill: 'both' });
    if (noite) for (let i = 0; i < 26; i++) soltar({ x: sorte(0, W), y: sorte(0, H * .5), vx: 0, vy: 0, g: 0, arr: 0, vida: sorte(.7, 1.3), tam: sorte(5, 11), forma: 'estrela', cor: umDe(['#fff3cf', '#dfe6ff']), vg: 0, idade: -sorte(.3, 1) });
    else for (let i = 0; i < 18; i++) soltar({ x: sorte(0, W), y: H * sorte(.55, 1), vx: sorte(-10, 10), vy: sorte(-90, -30), g: 0, arr: .3, vida: sorte(.8, 1.4), tam: sorte(5, 10), forma: 'ponto', cor: umDe(['#ffe08a', '#fff3cf']), vg: 0, idade: -sorte(.2, .9) });
    abrirTela();
    eSome(el, el.animate([{ opacity: 0 }, { opacity: 1, offset: .25 }, { opacity: 1, offset: .72 }, { opacity: 0 }], { duration: 2100, fill: 'both' }), 2500);
  }
  function virarOCeu() { const c = q('sb-ceu'); if (ligadas() && aVista(c)) mover(c, [{ transform: 'rotate(-360deg) scale(.6)' }, { transform: 'none' }], { duration: 900, easing: PULO }); }

  // A vida de um herói mudou na margem: o cartão apanha ou se ilumina.
  function mudou(el, delta) {
    if (!ligadas() || !aVista(el)) return;
    const chave = el.dataset.num || '';
    // Com uma tela por cima (o combate, a ficha), quem mostra é ela.
    if (/^(sb|faixa):/.test(chave) && document.querySelector('body[class*="-on"]')) return;
    const heroi = /^(sb|faixa):.*:vida$/.test(chave) && el.closest('.sb-heroi, .faixa-heroi');
    if (heroi) {
      const c = centro(heroi), rosto = heroi.querySelector('.ms-rosto, .faixa-inicial') || heroi, r = centro(rosto);
      if (c.x < 0 || c.x > window.innerWidth) return;          // a gaveta do celular está fechada
      if (delta < 0) { tremer(heroi, 9, 420); explodir(r.x, r.y, { n: 12, forca: 230, formas: ['caco'], cores: ['#b3261e', '#e2735a'], tam: 8 }); }
      else { curar(r.x, r.y, r.r); }
      palavra(c.x + c.l * .3, c.y, delta > 0 ? `+${delta}` : String(delta), delta < 0 ? 'dano' : 'cura');
      return;
    }
    if (/^rst:.*:vida$/.test(chave) && delta > 0) { const c = centro(el); curar(c.x, c.y, 30); return; }
    if (/:pips$/.test(chave) && delta < 0) { const c = centro(el); explodir(c.x, c.y, { n: 8, forca: 160, formas: ['brasa'], cores: ['#ffb054', '#ff7a2e'] }); return; }
    if (/^lvl:/.test(chave) && delta > 0) { const c = centro(el); explodir(c.x, c.y, { n: 14, forca: 220, formas: ['estrela'], cores: ['#ffd66e', '#c9a64a'], tam: 10 }); }
    if (/^sb:missao:/.test(chave) && delta > 0) { const b = el.closest('.sb-missao'); if (b) { const c = centro(b); explodir(c.x, c.y, { n: 18, forca: 260 }); mover(b, [{ transform: 'none' }, { transform: 'scale(1.07) rotate(-1deg)', offset: .4 }, { transform: 'none' }], { duration: 460 }); } }
  }

  function curar(x, y, r) {
    if (!ligadas()) return;
    onda(x, y, r * 1.7, '#58b368', { dur: 620 });
    for (let i = 0; i < 12; i++) soltar({ x: x + sorte(-r, r), y: y + sorte(-r * .2, r), vx: 0, vy: sorte(-120, -50), g: -30, vida: sorte(.6, 1.2), tam: sorte(8, 15), forma: umDe(['cruz', 'ponto']), cor: umDe(['#58b368', '#a8e6b0', '#f3e6bd']), giro: 0, vg: 0, idade: -sorte(0, .25) });
    abrirTela();
  }

  // ── O dado de verdade, rolando na mesa ─────────────────────────────────
  const FACES = {
    4:  { pol: '50,6 95,86 5,86', dentro: 'M50 6V58M5 86L50 58L95 86', y: 78 },
    6:  { pol: '50,4 92,27 92,75 50,98 8,75 8,27', dentro: 'M8 27L50 50L92 27M50 50V98', y: 36 },
    8:  { pol: '50,3 94,50 50,97 6,50', dentro: 'M6 50L50 68L94 50M50 3V68', y: 52 },
    10: { pol: '50,3 95,42 84,66 50,97 16,66 5,42', dentro: 'M50 3L28 58L50 72L72 58ZM28 58L5 42M72 58L95 42M50 72V97', y: 56 },
    12: { pol: '50,3 79,12 97,37 97,66 79,89 50,98 21,89 3,66 3,37 21,12', dentro: 'M50 24L76 43L66 73H34L24 43ZM50 24V3M76 43L97 37M66 73L79 89M34 73L21 89M24 43L3 37', y: 59 },
    20: { pol: '50,3 93,27 93,74 50,98 7,74 7,27', dentro: 'M50 24L74 66H26ZM50 24V3M7 27L26 66M93 27L74 66M26 66L50 98L74 66M7 74L26 66M93 74L74 66M50 24L7 27M50 24L93 27', y: 58 },
  };
  const FACE_DE = (lados) => FACES[lados] || FACES[lados === 100 ? 10 : 20];
  function desenhoDoDado(lados, n) {
    const f = FACE_DE(lados);
    return `<svg viewBox="0 0 100 100"><polygon class="fx-dado-corpo" points="${f.pol}"/><path class="fx-dado-aresta" d="${f.dentro}"/><text x="50" y="${f.y}">${n}</text></svg>`;
  }

  // Rola até o meio da mesa, quica, para no resultado e voa para a narração.
  // Resolve quando o número pode ser lido no cartão.
  async function dado(lados, resultado, { critico, falha, destino } = {}) {
    if (!ligadas()) return;
    const botao = q('dice-tray-btn');
    const area = q('chat-area');
    const de = aVista(botao) ? centro(botao) : { x: 60, y: window.innerHeight - 60 };
    const a = area && aVista(area) ? centro(area) : { x: window.innerWidth / 2, y: window.innerHeight / 2 };
    const alvo = { x: a.x, y: Math.min(window.innerHeight * .46, a.y) };
    const el = solto('fx-dado', alvo.x, alvo.y, desenhoDoDado(lados, resultado));
    const num = el.querySelector('text');
    const dx = de.x - alvo.x, dy = de.y - alvo.y;
    const q_ = (k, alt, giro, esc, off, easing) => ({ transform: `translate(-50%,-50%) translate(${dx * (1 - k)}px, ${dy * (1 - k) - alt}px) rotate(${giro}deg) scale(${esc})`, offset: off, easing });
    const troca = setInterval(() => { num.textContent = 1 + Math.floor(Math.random() * lados); }, 75);
    const DUR = 1050;
    const rolo = el.animate([
      q_(0, 0, -1080, .35, 0, 'ease-out'), q_(.38, 210, -620, 1.15, .28, 'ease-in'), q_(.62, 0, -380, .96, .5, 'ease-out'),
      q_(.8, 95, -190, 1.06, .64, 'ease-in'), q_(.92, 0, -70, .97, .78, 'ease-out'), q_(.97, 30, -24, 1.02, .87, 'ease-in'), q_(1, 0, 0, 1, 1)],
      { duration: DUR, fill: 'both' });
    [.5, .78].forEach((t, i) => setTimeout(() => { if (ligadas()) { const c = centro(el); poeira(c.x, c.y + 44, 70, 8 - i * 2); } }, DUR * t));
    await Promise.race([rolo.finished.catch(() => {}), espera(DUR + 250)]);
    clearInterval(troca);
    num.textContent = resultado;
    if (critico) {
      el.classList.add('critico');
      raios(alvo.x, alvo.y, 300, 'rgba(255,214,110,.95)', 1300);
      onda(alvo.x, alvo.y, 190, '#ffd66e', { grosso: 12 });
      explodir(alvo.x, alvo.y, { n: 54, forca: 620, g: 620, vida: 1.4, tam: 13, formas: ['estrela', 'moeda'], cores: ['#ffd66e', '#c9a64a', '#fff3cf'] });
      palavra(alvo.x, alvo.y - 86, 'Crítico!', 'ouro');
    } else if (falha) {
      el.classList.add('falha');
      tremer(document.querySelector('.tome'), 12, 460);
      explodir(alvo.x, alvo.y, { n: 24, forca: 320, formas: ['caco'], cores: ['#6f58a8', '#4b3c78', '#b3261e'], tam: 12 });
      palavra(alvo.x, alvo.y - 86, 'Falha crítica', 'dano');
    } else onda(alvo.x, alvo.y, 92, '#c9a64a');
    await espera(critico || falha ? 900 : 480);
    const fim = destino && aVista(destino) ? centro(destino) : { x: alvo.x, y: alvo.y + 160 };
    const voo = el.animate([{ opacity: 1, transform: 'translate(-50%,-50%)' }, { opacity: 0, transform: `translate(-50%,-50%) translate(${fim.x - alvo.x}px, ${fim.y - alvo.y}px) scale(.3) rotate(180deg)` }], { duration: 300, easing: SAIDA, fill: 'forwards' });
    eSome(el, voo, 500);
    await espera(240);
  }

  // ── O combate ──────────────────────────────────────────────────────────
  // A tela se redesenha com o resultado pronto. Aqui o que aconteceu (o log
  // do motor) é encenado por cima: quem bateu avança, a flecha voa, a magia
  // tem a cor dela, quem caiu tomba.
  const pecaDe = (cartao) => { const f = cartao && cartao.querySelector('.cbt-ficha'); return aVista(f) ? f : cartao; };
  const ELEMENTOS = [
    [/fogo|chama|incend|queim|brasa|flamej|ígne|igne/, { cores: ['#ffb054', '#ff6a2a', '#ffe08a'], forma: 'brasa', luz: 'rgba(255,140,50,.9)' }],
    [/gelo|gélid|gelid|congel|neve|geada|frio|frost/, { cores: ['#bfe6ff', '#7fb8e6', '#ffffff'], forma: 'floco', luz: 'rgba(150,210,255,.9)' }],
    [/raio de luz|sagrad|radiante|divin|chama sagrada|luz|estelar/, { cores: ['#fff3c0', '#ffd66e', '#ffffff'], forma: 'estrela', luz: 'rgba(255,235,160,.95)' }],
    [/raio|relâmp|relamp|elétr|eletr|trov|choque/, { cores: ['#d8ecff', '#7fb4ff', '#ffffff'], forma: 'risco', luz: 'rgba(150,190,255,.95)', raio: true }],
    [/veneno|ácid|acid|tóxic|enxame/, { cores: ['#a5d64c', '#5f9a3a', '#e2f5a0'], forma: 'bolha', luz: 'rgba(150,210,70,.8)' }],
    [/necr|sombr|trev|maldi|drenar|morte|vampir/, { cores: ['#6b4a9a', '#2b1f45', '#b58ae0'], forma: 'nevoa', luz: 'rgba(90,50,140,.8)' }],
    [/água|agua|maré|onda|vento|rajada/, { cores: ['#8cc6da', '#3f87a8', '#ffffff'], forma: 'ponto', luz: 'rgba(120,190,220,.8)' }],
    [/pedra|terra|rocha|espinho|raiz/, { cores: ['#a08560', '#6f5a3c', '#d6c19a'], forma: 'caco', luz: 'rgba(170,140,90,.7)' }],
  ];
  const ARCANO = { cores: ['#b58ae0', '#7a5cff', '#e6d9ff'], forma: 'estrela', luz: 'rgba(150,110,240,.9)' };
  const elementoDe = (ev) => { const t = `${ev.ability || ''} ${ev.item || ''} ${ev.msg || ''}`.toLowerCase(); return (ELEMENTOS.find(([re]) => re.test(t)) || [0, ARCANO])[1]; };
  const DE_LONGE = /arco|besta|dardo|funda|azagaia|arremess|pistola|rifle|laser|flecha|revólver|revolver|espingarda|blaster/i;

  // O que há de novo no log: o que sobra depois do trecho que já se conhecia.
  function eventosNovos(antes, agora) {
    const c = (e) => `${e.round}|${e.type}|${e.actor}|${e.target}|${e.msg}`;
    const a = (antes || []).map(c), b = (agora || []).map(c);
    for (let i = 0; i <= a.length; i++) {
      const resto = a.length - i;
      if (resto > b.length) continue;
      let igual = true;
      for (let j = 0; j < resto; j++) if (a[i + j] !== b[j]) { igual = false; break; }
      if (igual) return (agora || []).slice(resto);
    }
    return agora || [];
  }

  function corteEm(x, y, r, ang, { crit, cor = '#ffffff' } = {}) {
    const R = r * (crit ? 2.1 : 1.5);
    traco(crit ? 360 : 260, (c, k) => {
      c.translate(x, y); c.rotate(ang);
      const ate = Math.min(1, k * 1.8), de = Math.max(0, k * 1.8 - .8);
      c.fillStyle = cor; c.shadowColor = crit ? '#ffd66e' : '#ffffff'; c.shadowBlur = 16 * escala; c.globalAlpha = 1 - Math.max(0, k - .7) / .3;
      c.beginPath();
      const p = (t, s) => { const u = -1 + 2 * t; return [u * R, (1 - u * u) * -R * .45 + s * (1 - u * u) * r * (crit ? .3 : .2)]; };
      for (let i = 0; i <= 14; i++) c.lineTo(...p(de + (ate - de) * i / 14, -1));
      for (let i = 14; i >= 0; i--) c.lineTo(...p(de + (ate - de) * i / 14, 1));
      c.fill();
    });
  }
  function flechaDe(a, b, ms) {
    const ang = Math.atan2(b.y - a.y, b.x - a.x), alt = Math.min(90, Math.hypot(b.x - a.x, b.y - a.y) * .18);
    const em = (k) => [a.x + (b.x - a.x) * k, a.y + (b.y - a.y) * k - Math.sin(k * Math.PI) * alt];
    traco(ms, (c, k) => {
      const [x, y] = em(k), [x2, y2] = em(Math.min(1, k + .03));
      c.translate(x, y); c.rotate(k < .97 ? Math.atan2(y2 - y, x2 - x) : ang);
      c.strokeStyle = '#5c3d22'; c.lineWidth = 3.4; c.lineCap = 'round'; c.beginPath(); c.moveTo(-30, 0); c.lineTo(10, 0); c.stroke();
      c.fillStyle = '#3a4152'; c.beginPath(); c.moveTo(20, 0); c.lineTo(7, -6); c.lineTo(7, 6); c.fill();
      c.fillStyle = '#f3efe5'; c.beginPath(); c.moveTo(-30, 0); c.lineTo(-40, -7); c.lineTo(-31, -7); c.lineTo(-21, 0); c.lineTo(-31, 7); c.lineTo(-40, 7); c.fill();
    });
  }
  function magiaDe(a, b, ms, el) {
    if (el.raio) {
      [0, 90, 180].forEach((d, n) => traco(120, (c) => {
        c.strokeStyle = n % 2 ? '#ffffff' : '#9cc4ff'; c.lineWidth = n % 2 ? 2.5 : 6; c.shadowColor = '#7fb4ff'; c.shadowBlur = 22 * escala; c.lineJoin = 'round';
        const L = Math.hypot(b.x - a.x, b.y - a.y), nx = -(b.y - a.y) / (L || 1), ny = (b.x - a.x) / (L || 1);
        c.beginPath(); c.moveTo(a.x, a.y);
        for (let i = 1; i < 12; i++) { const s = sorte(-1, 1) * 24; c.lineTo(a.x + (b.x - a.x) * i / 12 + nx * s, a.y + (b.y - a.y) * i / 12 + ny * s); }
        c.lineTo(b.x, b.y); c.stroke();
      }, ms - 180 + d));
      return;
    }
    const lado = sorte(-1, 1) * 70;
    const em = (k) => { const s = Math.sin(k * Math.PI) * lado, L = Math.hypot(b.x - a.x, b.y - a.y) || 1; return [a.x + (b.x - a.x) * k - (b.y - a.y) / L * s, a.y + (b.y - a.y) * k + (b.x - a.x) / L * s]; };
    traco(ms, (c, k) => {
      const [x, y] = em(k * k * (3 - 2 * k)), R = 18 + Math.sin(k * 40) * 3;
      const g = c.createRadialGradient(x, y, 0, x, y, R * 2); g.addColorStop(0, '#ffffff'); g.addColorStop(.25, el.cores[0]); g.addColorStop(.6, el.luz); g.addColorStop(1, 'rgba(255,255,255,0)');
      c.fillStyle = g; c.beginPath(); c.arc(x, y, R * 2, 0, 7); c.fill();
      for (let i = 0; i < 2; i++) soltar({ x: x + sorte(-6, 6), y: y + sorte(-6, 6), vx: sorte(-40, 40), vy: sorte(-40, 40), g: 0, vida: sorte(.3, .7), tam: sorte(6, 13), forma: el.forma, cor: umDe(el.cores), encolhe: true });
    });
  }

  let _corrida = 0;
  function pararLuta() { _corrida++; }

  // `antes` e `agora`: {nome: {hp, max, fora}}; `moveu`: {nome: [dx, dy]}, de
  // onde veio quem trocou de casa. Devolve quanto tempo a cena leva, em ms.
  function lutar({ antes, agora, eventos, moveu, cartaoDe, quadro: mesa, vez, vezAntes, doGrupo }) {
    if (!ligadas()) return 0;
    // Redesenho sem novidade: a cena que estiver correndo segue.
    const nada = !(eventos || []).length && vez === vezAntes && !Object.keys(moveu || {}).length
      && Object.entries(agora).every(([n, a]) => !antes[n] || (antes[n].hp === a.hp && antes[n].fora === a.fora));
    if (nada) return 0;
    const corrida = ++_corrida;
    const depois = (ms, fn) => setTimeout(() => { if (corrida === _corrida && ligadas()) fn(); }, Math.max(0, ms));
    const P = (nome) => pecaDe(cartaoDe(nome));
    const acerto = {}, morre = {};
    let t = 60, fim = 0, anterior = null;

    const CENA = {
      attack_hit: golpe, attack_crit: golpe, attack_miss: golpe, attack_fumble: golpe,
      ability: magia, item_attack: magia, item_buff: reforco, temp_hp: reforco, defend: defesa, cover: defesa, stabilize: reforco,
      death_save: marcaDoAutor, condition: marca, burning: queima, legendary: marcaDoAutor, reaction: marcaDoAutor, surrender: marcaDoAutor, flee: foge,
      combat_join: chega, concentration_break: perdeAConcentracao, legendary_resistance: resiste, condition_end: passouACondicao,
      wake: acorda, stand: levanta, recharge: recarrega, mount: monta, dismount: monta, pass: passaAVez, ready_lost: seDesfaz,
      area_dano: fere, item_heal: magia,
    };
    const lista = (eventos || []).filter(e => CENA[e.type] && (P(e.actor) || P(e.target) || (e.names || []).some(P))).slice(-7);
    const passo = lista.length > 3 ? 430 : 620;
    for (const e of lista) {
      // A mesma magia em vários alvos é uma explosão só.
      const junto = anterior && e.type === 'ability' && anterior.type === 'ability' && anterior.actor === e.actor && anterior.ability === e.ability;
      if (anterior && !junto) t += passo;
      const dur = CENA[e.type](e, t);
      if (e.target && dur !== undefined) acerto[e.target] = t + dur;
      fim = Math.max(fim, t + (dur || 0) + 380);
      anterior = e;
    }

    // Quem mudou de lugar pula da casa velha para a nova.
    for (const [nome, [dx, dy]] of Object.entries(moveu || {})) {
      const el = P(nome);
      if (!el) continue;
      mover(cartaoDe(nome), [{ transform: `translate(${dx}px,${dy}px)` }, { transform: `translate(${dx * .5}px,${dy * .5 - 46}px) scale(1.1)`, offset: .5 }, { transform: 'none' }], { duration: 520, easing: 'ease-in-out' });
      depois(500, () => { const p = centro(el); poeira(p.x, p.y + p.r, p.l, 8); });
    }

    // A vida: o número salta quando o golpe chega, e o anel desce até lá.
    for (const [nome, a] of Object.entries(agora)) {
      const b = antes && antes[nome], el = b && P(nome);
      if (!el) continue;
      const delta = a.hp - b.hp, quando = acerto[nome] || 60;
      if (delta) {
        const pct = (v) => Math.max(0, Math.min(100, b.max ? (v / b.max) * 100 : 0));
        const op = { duration: 700, delay: quando, fill: 'backwards', easing: 'cubic-bezier(.3,.8,.3,1)' };
        if (el.classList.contains('cbt-ficha')) el.animate([{ '--vida': pct(b.hp) }, { '--vida': pct(a.hp) }], op);
        const barra = cartaoDe(nome).querySelector('.cbt-bar-fill.hp');
        if (barra) barra.animate([{ width: `${pct(b.hp)}%` }, { width: `${pct(a.hp)}%` }], op);
        depois(quando, () => {
          const p = centro(el);
          palavra(p.x + (el === cartaoDe(nome) ? p.l * .3 : p.r * .9), p.y - p.r * .6, delta > 0 ? `+${delta}` : String(delta), delta < 0 ? 'dano grande' : 'cura grande');
          if (delta > 0) curar(p.x, p.y, p.r);
          else if (!acerto[nome]) tremer(el, 9);
        });
      }
      if (a.fora && !b.fora) morre[nome] = quando + (delta ? 260 : 0);
    }
    for (const [nome, quando] of Object.entries(morre)) {
      const el = P(nome);
      // Até a hora de cair, ele ainda está de pé.
      const cartao = cartaoDe(nome);
      if (cartao.classList.contains('cbt-out')) { cartao.style.transition = 'none'; cartao.classList.remove('cbt-out'); void cartao.offsetWidth; cartao.style.transition = ''; setTimeout(() => cartao.classList.add('cbt-out'), quando + 420); }
      // A ficha redonda tomba de lado; a linha do celular só despenca.
      const tomba = el.classList.contains('cbt-ficha') ? ['rotate(-14deg)', 'translateY(6px) rotate(84deg) scale(.96)', 'translateY(2px) rotate(76deg)']
        : ['translateY(-5px) rotate(-.8deg)', 'translateY(9px) rotate(3deg) scale(.98)', 'translateY(5px) rotate(1.6deg)'];
      mover(el, [{ transform: 'none' }, { transform: tomba[0], offset: .2 }, { transform: tomba[1], offset: .55 }, { transform: tomba[2], offset: .7 }, { transform: 'none' }], { duration: 1100, delay: quando, easing: 'ease-in-out', fill: 'none' });
      depois(quando + 560, () => { const p = centro(el); poeira(p.x, p.y + p.r, p.l * 1.4, 18); explodir(p.x, p.y, { n: 20, forca: 150, g: -60, vida: 1.5, vento: 30, formas: ['ponto', 'caco'], cores: ['#6b6f7d', '#3c3f4c', '#a9adba'], tam: 8 }); });
      fim = Math.max(fim, quando + 900);
    }

    // A vez passou: a peça se levanta da mesa um instante.
    if (vez && vez !== vezAntes) {
      const el = P(vez);
      if (el) {
        const quando = Math.max(60, fim - 120);
        mover(el, [{ transform: 'none' }, { transform: 'translateY(-16px) scale(1.09)', offset: .45 }, { transform: 'none' }], { duration: 440, delay: quando });
        depois(quando + 120, () => { const p = centro(el); onda(p.x, p.y, p.r * 1.9, '#e2b04c', { dur: 700 }); });
        if (doGrupo && doGrupo(vez)) depois(quando, () => faixaDaVez(vez, mesa));
      }
    }
    return fim;

    // As cenas: cada uma devolve em quanto tempo o efeito chega ao alvo.
    function golpe(e, em) {
      const A = P(e.actor), B = P(e.target);
      if (!B) return 0;
      const errou = /miss|fumble/.test(e.type), crit = e.type === 'attack_crit';
      const b = centro(B), a = A ? centro(A) : { x: b.x - 200, y: b.y, r: b.r };
      const d = Math.hypot(b.x - a.x, b.y - a.y) || 1, ux = (b.x - a.x) / d, uy = (b.y - a.y) / d;
      const longe = DE_LONGE.test(e.weapon || '');
      const chega = longe ? 380 : 250;
      if (A && longe) {
        mover(A, [{ transform: 'none' }, { transform: `translate(${-ux * 12}px,${-uy * 12}px)`, offset: .4 }, { transform: 'none' }], { duration: 420, delay: em });
        depois(em + 120, () => flechaDe(a, errou ? { x: b.x + uy * b.r * 1.5, y: b.y - ux * b.r * 1.5 } : b, chega - 120));
      } else if (A && A !== B) {
        // Encosta no alvo sem passar por cima dele; numa linha (celular), só um tranco.
        const linha = !A.classList.contains('cbt-ficha');
        const alc = linha ? 26 : Math.max(20, d - a.r - b.r * .75);
        const L = linha ? (doGrupo && doGrupo(e.actor) ? 1 : -1) : ux, V = linha ? 0 : uy;
        cartaoDe(e.actor).style.zIndex = 9;
        mover(A, [{ transform: 'none' }, { transform: `translate(${-L * 20}px,${-V * 20}px) scale(1.06)`, offset: .22, easing: 'cubic-bezier(.7,0,1,.6)' },
                  { transform: `translate(${L * alc}px,${V * alc}px) scale(1.1)`, offset: .44, easing: 'ease-out' }, { transform: `translate(${L * alc * .93}px,${V * alc * .93}px)`, offset: .56 }, { transform: 'none' }], { duration: 570, delay: em });
        depois(em + 700, () => { const c = cartaoDe(e.actor); if (c) c.style.zIndex = ''; });
      }
      if (errou) {
        mover(B, [{ transform: 'none' }, { transform: `translate(${-uy * 30}px,${ux * 30}px) rotate(9deg)`, offset: .4 }, { transform: 'none' }], { duration: 440, delay: em + chega - 130 });
        depois(em + chega, () => {
          if (!longe) corteEm(b.x - ux * b.r * .6, b.y - uy * b.r * .6, b.r, Math.atan2(uy, ux) + 1.2, { cor: 'rgba(255,255,255,.7)' });
          palavra(b.x, b.y - b.r, e.type === 'attack_fumble' ? 'Tropeçou' : 'Errou', 'errou');
          if (e.type === 'attack_fumble' && A) tremer(A, 12);
        });
        return chega;
      }
      mover(B, [{ transform: 'none' }, { transform: `translate(${ux * (crit ? 34 : 18)}px,${uy * (crit ? 34 : 18)}px) rotate(${ux * 7}deg)`, offset: .18 }, { transform: `translate(${-ux * 6}px,${-uy * 6}px)`, offset: .55 }, { transform: 'none' }], { duration: 460, delay: em + chega });
      depois(em + chega, () => {
        if (!longe) corteEm(b.x, b.y, b.r, Math.atan2(uy, ux) + sorte(.7, 1.3), { crit });
        clarao(b.x, b.y, b.r * 1.8, 'rgba(255,255,255,.85)', 220);
        explodir(b.x - ux * b.r * .4, b.y - uy * b.r * .4, { n: crit ? 40 : 16, forca: crit ? 560 : 330, angulo: Math.atan2(uy, ux), abre: crit ? 5 : 1.9, formas: ['risco', 'caco'], cores: crit ? ['#ffd66e', '#ffffff', '#b3261e'] : ['#ffd98a', '#ffffff', '#c0473a'], tam: 11, vida: .6, g: 320 });
        if (crit) { palavra(b.x, b.y - b.r * 1.5, 'Crítico!', 'ouro'); tremer(mesa, 13, 420); onda(b.x, b.y, b.r * 2.6, '#ffd66e', { grosso: 12 }); }
      });
      return chega;
    }

    function magia(e, em) {
      const A = P(e.actor), B = P(e.target) || A;
      if (!B) return 0;
      const el = elementoDe(e), b = centro(B), a = A ? centro(A) : b;
      const bb = agora[e.target], aa = antes && antes[e.target];
      const cura = (bb && aa && bb.hp > aa.hp) || /cura|curar|restaur/i.test(`${e.ability || ''} ${e.item || ''}`);
      if (A) {
        mover(A, [{ transform: 'none' }, { transform: 'translateY(-9px) scale(1.07)', offset: .4 }, { transform: 'none' }], { duration: 460, delay: em });
        depois(em, () => {
          onda(a.x, a.y, a.r * 1.6, cura ? '#58b368' : el.cores[0], { dur: 420, de: 1.2 });
          for (let i = 0; i < 10; i++) { const g = i * .628; soltar({ x: a.x + Math.cos(g) * a.r * 1.6, y: a.y + Math.sin(g) * a.r * 1.6, vx: -Math.cos(g) * a.r * 4, vy: -Math.sin(g) * a.r * 4, g: 0, vida: .4, tam: 9, forma: cura ? 'cruz' : el.forma, cor: umDe(cura ? ['#58b368', '#a8e6b0'] : el.cores), encolhe: true }); }
        });
      }
      if (cura || A === B) {
        depois(em + 260, () => { if (cura) { const p = centro(B); clarao(p.x, p.y, p.r * 2, 'rgba(160,230,170,.8)', 600); } else { onda(b.x, b.y, b.r * 2, el.cores[0]); explodir(b.x, b.y, { n: 18, forca: 190, g: -60, formas: [el.forma], cores: el.cores, vida: .9 }); } });
        return 300;
      }
      const voo = 420;
      depois(em + 160, () => magiaDe(a, b, voo, el));
      const d = Math.hypot(b.x - a.x, b.y - a.y) || 1, ux = (b.x - a.x) / d, uy = (b.y - a.y) / d;
      const apanhou = bb && aa && bb.hp < aa.hp;
      if (apanhou) mover(B, [{ transform: 'none' }, { transform: `translate(${ux * 24}px,${uy * 24}px) rotate(${ux * 8}deg)`, offset: .2 }, { transform: 'none' }], { duration: 520, delay: em + 160 + voo });
      depois(em + 160 + voo, () => {
        clarao(b.x, b.y, b.r * 2.4, el.luz, 460);
        onda(b.x, b.y, b.r * 2.2, el.cores[1]);
        explodir(b.x, b.y, { n: 30, forca: 400, g: el.forma === 'brasa' ? -120 : 220, formas: [el.forma, 'ponto'], cores: el.cores, tam: 13, vida: .95, encolhe: true });
        tremer(mesa, 5, 260);
      });
      return 160 + voo;
    }
    function reforco(e, em) {
      const B = P(e.target) || P(e.actor);
      if (B) depois(em, () => { const b = centro(B); onda(b.x, b.y, b.r * 1.9, '#5f9ad0'); explodir(b.x, b.y, { n: 12, forca: 120, g: -90, formas: ['estrela'], cores: ['#9cc4ff', '#ffffff', '#c9a64a'], raio: b.r * .8 }); });
      return 160;
    }
    function defesa(e, em) {
      const A = P(e.actor);
      if (A) depois(em, () => {
        const a = centro(A);
        traco(800, (c, k) => {
          const s = k < .25 ? .6 + k * 1.8 : 1.05 - Math.min(.05, (k - .25) * .4), R = a.r * 1.35 * s;
          c.translate(a.x, a.y); c.globalAlpha = k > .6 ? (1 - k) / .4 : Math.min(1, k * 6);
          c.fillStyle = 'rgba(120,160,215,.32)'; c.strokeStyle = '#dbe7ff'; c.lineWidth = 4;
          c.beginPath(); c.moveTo(0, -R); c.quadraticCurveTo(R * .5, -R * .75, R * .95, -R * .7); c.quadraticCurveTo(R * .95, R * .5, 0, R * 1.15); c.quadraticCurveTo(-R * .95, R * .5, -R * .95, -R * .7); c.quadraticCurveTo(-R * .5, -R * .75, 0, -R); c.fill(); c.stroke();
        });
      });
      return undefined;
    }
    function marca(e, em) {
      const B = P(e.target);
      if (B) depois(em, () => { const b = centro(B); onda(b.x, b.y, b.r * 1.7, '#8a70b8', { de: 1.4 }); tremer(B, 6); explodir(b.x, b.y, { n: 10, forca: 120, g: -40, formas: ['nevoa', 'ponto'], cores: ['#8a70b8', '#b58ae0'] }); });
      return undefined;
    }
    function marcaDoAutor(e, em) {
      const A = P(e.actor);
      if (A) { mover(A, [{ transform: 'none' }, { transform: 'scale(1.14)', offset: .35 }, { transform: 'none' }], { duration: 380, delay: em }); depois(em, () => { const a = centro(A); onda(a.x, a.y, a.r * 1.8, '#e2b04c'); if (e.reacao) palavra(a.x, a.y - a.r, e.reacao, 'ouro'); }); }
      return undefined;
    }
    function queima(e, em) {
      const B = P(e.target);
      if (B) depois(em, () => { const b = centro(B); for (let i = 0; i < 4; i++) explodir(b.x, b.y + b.r * .6, { n: 9, forca: 170, g: -260, abre: 1.6, formas: ['brasa'], cores: ['#ffb054', '#ff6a2a', '#ffe08a'], tam: 12, atraso: i * 90, encolhe: true, raio: 0 }); });
      return 160;
    }
    // Reforço no meio da luta: cada um cai na mesa, um depois do outro.
    function chega(e, em) {
      (e.names || []).forEach((nome, i) => {
        const el = P(nome);
        if (!el) return;
        const k = em + i * 130;
        mover(el, [{ opacity: 0, transform: 'translateY(-150px) scale(1.25)' }, { opacity: 1, transform: 'translateY(5px) scale(.96)', offset: .6, easing: 'ease-out' }, { opacity: 1, transform: 'none' }], { duration: 520, delay: k, easing: 'ease-in' });
        depois(k + 310, () => { const p = centro(el); poeira(p.x, p.y + p.r, p.l * 1.3, 14); onda(p.x, p.y, p.r * 1.9, '#e2b04c'); });
      });
      return undefined;
    }
    // O anel da magia que ele sustentava racha e cai em cacos.
    function perdeAConcentracao(e, em) {
      const A = P(e.actor);
      if (!A) return undefined;
      depois(em, () => {
        const a = centro(A), R = a.r * 1.5;
        traco(520, (c, k) => {
          c.translate(a.x, a.y); c.strokeStyle = '#8a70b8'; c.lineWidth = 5 * (1 - k * .6); c.globalAlpha = 1 - k;
          for (let i = 0; i < 7; i++) { const g = i * .898 + k * .5, s = R * (1 + k * .45); c.beginPath(); c.arc(0, 0, s, g, g + .898 * (1 - .25 - k * .5)); c.stroke(); }
        });
        explodir(a.x, a.y, { n: 18, forca: 210, raio: R, g: 420, formas: ['caco'], cores: ['#b58ae0', '#6f58a8', '#e6d9ff'], tam: 9 });
        palavra(a.x, a.y - a.r, 'Perdeu a concentração', 'errou miudo');
      });
      return undefined;
    }
    // Resistência lendária: o efeito bate no escudo dourado e se desfaz.
    function resiste(e, em) {
      const A = P(e.actor);
      if (!A) return undefined;
      mover(A, [{ transform: 'none' }, { transform: 'scale(1.16)', offset: .3 }, { transform: 'none' }], { duration: 460, delay: em });
      depois(em, () => {
        const a = centro(A);
        [1.35, 1.75].forEach((v, i) => onda(a.x, a.y, a.r * v * 1.2, '#ffd66e', { de: .8, dur: 620, grosso: 10 - i * 4, atraso: i * 110 }));
        explodir(a.x, a.y, { n: 20, forca: 260, raio: a.r * 1.3, g: 60, formas: ['estrela', 'risco'], cores: ['#ffd66e', '#fff3cf', '#c9a64a'], tam: 10 });
        palavra(a.x, a.y - a.r, 'Resistiu!', 'ouro');
      });
      return undefined;
    }
    // A condição acabou: o anel dela se abre e sobe, leve.
    function passouACondicao(e, em) {
      const B = P(e.target);
      if (!B) return undefined;
      depois(em, () => {
        const b = centro(B);
        traco(700, (c, k) => { c.translate(b.x, b.y - k * b.r * 1.1); c.globalAlpha = (1 - k) * .9; c.strokeStyle = '#a894d0'; c.lineWidth = 5 * (1 - k); c.beginPath(); c.ellipse(0, 0, b.r * (1.3 + k * .4), b.r * (1.3 - k * .8), 0, 0, 7); c.stroke(); });
        explodir(b.x, b.y, { n: 9, forca: 70, raio: b.r, g: -110, formas: ['ponto'], cores: ['#e6d9ff', '#ffffff'], tam: 7 });
        if (e.condicao) palavra(b.x, b.y - b.r, `${e.condicao} passou`, 'cura miudo');
      });
      return undefined;
    }
    function acorda(e, em) {
      const A = P(e.actor), B = P(e.target);
      if (A && B && A !== B) { const a = centro(A), b = centro(B), d = Math.hypot(b.x - a.x, b.y - a.y) || 1; mover(A, [{ transform: 'none' }, { transform: `translate(${(b.x - a.x) / d * 22}px,${(b.y - a.y) / d * 22}px)`, offset: .4 }, { transform: 'none' }], { duration: 380, delay: em }); }
      if (B) {
        mover(B, [0, -9, 9, -6, 5, 0].map(v => ({ transform: `translateX(${v}px) rotate(${v}deg)` })), { duration: 420, delay: em + 140, easing: 'linear' });
        depois(em + 300, () => { const b = centro(B); onda(b.x, b.y, b.r * 1.7, '#ffe08a'); palavra(b.x, b.y - b.r, 'Acordou!', 'ouro miudo'); });
      }
      return undefined;
    }
    // Estava caído: a ficha se ergue da mesa. Na linha do celular, só um pulo.
    function levanta(e, em) {
      const A = P(e.actor);
      if (!A) return undefined;
      const deitada = A.classList.contains('cbt-ficha') ? 'translateY(8px) rotate(78deg) scale(.94)' : 'translateY(8px) rotate(1.6deg)';
      mover(A, [{ transform: deitada }, { transform: 'translateY(-12px) rotate(-9deg) scale(1.06)', offset: .6 }, { transform: 'none' }], { duration: 560, delay: em, fill: 'none' });
      depois(em + 60, () => { const a = centro(A); poeira(a.x, a.y + a.r, a.l * 1.2, 12); });
      return undefined;
    }
    // O sopro voltou: a força se junta em volta dele.
    function recarrega(e, em) {
      const A = P(e.actor);
      if (!A) return undefined;
      const el = elementoDe(e);
      mover(A, [{ transform: 'none' }, { transform: 'scale(.93)', offset: .55 }, { transform: 'scale(1.14)', offset: .75 }, { transform: 'none' }], { duration: 720, delay: em });
      depois(em, () => {
        const a = centro(A);
        for (let i = 0; i < 18; i++) { const g = i * .349, r = a.r * sorte(2, 2.8); soltar({ x: a.x + Math.cos(g) * r, y: a.y + Math.sin(g) * r, vx: -Math.cos(g) * r * 2, vy: -Math.sin(g) * r * 2, g: 0, arr: 0, vida: .48, tam: 11, forma: el.forma, cor: umDe(el.cores), encolhe: true }); }
        abrirTela();
      });
      depois(em + 500, () => { const a = centro(A); clarao(a.x, a.y, a.r * 2.2, el.luz, 420); onda(a.x, a.y, a.r * 2, el.cores[0]); palavra(a.x, a.y - a.r, 'Recarregou', 'errou'); });
      return undefined;
    }
    function monta(e, em) {
      const A = P(e.actor), B = P(e.target), sobe = e.type === 'mount';
      if (A) mover(A, [{ transform: 'none' }, { transform: `translateY(${sobe ? -46 : -26}px) rotate(${sobe ? -7 : 7}deg)`, offset: .45 }, { transform: 'translateY(4px)', offset: .82 }, { transform: 'none' }], { duration: 560, delay: em });
      if (B && B !== A) mover(B, [{ transform: 'none' }, { transform: 'scale(1.08, .9)', offset: .3 }, { transform: 'none' }], { duration: 320, delay: em + 430 });
      if (A) depois(em + 440, () => { const a = centro(A); poeira(a.x, a.y + a.r, a.l * 1.3, 12); });
      return undefined;
    }
    function passaAVez(e, em) {
      const A = P(e.actor);
      if (!A) return undefined;
      mover(A, [{ transform: 'none' }, { transform: 'rotate(-6deg)', offset: .3 }, { transform: 'rotate(5deg)', offset: .65 }, { transform: 'none' }], { duration: 620, delay: em, easing: 'ease-in-out' });
      depois(em, () => { const a = centro(A); palavra(a.x, a.y - a.r, 'Não age', 'errou miudo'); });
      return undefined;
    }
    // A magia preparada não saiu: vira fumaça.
    function seDesfaz(e, em) {
      const A = P(e.actor);
      if (!A) return undefined;
      depois(em, () => {
        const a = centro(A);
        explodir(a.x, a.y - a.r * .6, { n: 14, forca: 90, g: -90, vento: 40, formas: ['nevoa'], cores: ['#8a70b8', '#a9adba'], tam: 20, vida: 1.1 });
        palavra(a.x, a.y - a.r, 'A magia se perdeu', 'errou miudo');
      });
      return undefined;
    }
    // O dano da área ou do efeito que continua, na cor dele.
    function fere(e, em) {
      const B = P(e.target);
      if (!B) return 0;
      const el = elementoDe(e);
      depois(em, () => { const b = centro(B); clarao(b.x, b.y, b.r * 1.9, el.luz, 380); explodir(b.x, b.y, { n: 16, forca: 220, g: 120, formas: [el.forma, 'ponto'], cores: el.cores, tam: 11, vida: .75, encolhe: true }); tremer(B, 7, 300); });
      return 160;
    }
    function foge(e, em) {
      const A = P(e.actor);
      if (A) { const lado = doGrupo && doGrupo(e.actor) ? -1 : 1; mover(A, [{ transform: 'none' }, { transform: `translateX(${lado * 60}px) rotate(${lado * 10}deg)` }], { duration: 420, delay: em, fill: 'none' }); depois(em, () => { const a = centro(A); poeira(a.x - lado * a.r, a.y + a.r, a.l, 14); }); }
      return undefined;
    }
  }

  function faixaDaVez(nome, mesa) {
    const campo = q('cbt-campo');
    if (!aVista(campo) || !mesa) return;
    const c = centro(campo);
    const el = solto('fx-vez', c.x, c.y - c.a * .5 + 34);
    el.textContent = `Vez de ${nome}`;
    eSome(el, el.animate([{ opacity: 0, transform: 'translate(-50%,-50%) translateX(-160px)' }, { opacity: 1, transform: 'translate(-50%,-50%)', offset: .22 }, { opacity: 1, transform: 'translate(-50%,-50%)', offset: .75 }, { opacity: 0, transform: 'translate(-50%,-50%) translateX(160px)' }], { duration: 1200, easing: 'ease-in-out', fill: 'both' }), 1500);
  }

  // O combate começa: as espadas se cruzam, e as peças são postas na mesa.
  const ESPADA = '<svg viewBox="0 0 60 200" class="fx-espada"><path d="M30 2l9 22v104H21V24z" fill="#e6ebf2" stroke="#2b3042" stroke-width="3" stroke-linejoin="round"/><path d="M30 8v120" stroke="#a9b3c4" stroke-width="3"/><path d="M4 128h52v11H4z" fill="#c9a64a" stroke="#2b3042" stroke-width="3" stroke-linejoin="round"/><path d="M24 139h12v38H24z" fill="#7a4a2c" stroke="#2b3042" stroke-width="3"/><circle cx="30" cy="184" r="9" fill="#c9a64a" stroke="#2b3042" stroke-width="3"/></svg>';
  // Depois da cena de abertura (cenas.js), o título já foi dito: `semTitulo` só
  // monta o cenário e põe as fichas.
  function comecoDoCombate(cartoes, mesa, semTitulo) {
    if (!ligadas()) return 0;
    _inicio = semTitulo ? 0 : 620;
    if (semTitulo) { _fichasEm = montarCenario(mesa, 0, _inicio) || 120; return porFichas(cartoes, 0); }
    const x = window.innerWidth / 2, y = window.innerHeight * .42;
    const el = solto('fx-combate', x, y, `<span class="a">${ESPADA}</span><span class="b">${ESPADA}</span><b>Combate!</b>`);
    const [a, b, texto] = el.children;
    const op = { duration: 1500, fill: 'both' };
    a.animate([{ opacity: 0, transform: 'translate(-520px,-160px) rotate(-70deg)' }, { opacity: 1, transform: 'translate(-30px,-20px) rotate(46deg)', offset: .2, easing: 'ease-out' }, { transform: 'translate(-38px,-20px) rotate(42deg)', offset: .28 }, { opacity: 1, transform: 'translate(-30px,-20px) rotate(45deg)', offset: .78 }, { opacity: 0, transform: 'translate(-30px,-60px) rotate(45deg) scale(1.2)' }], op);
    b.animate([{ opacity: 0, transform: 'translate(520px,-160px) rotate(70deg)' }, { opacity: 1, transform: 'translate(30px,-20px) rotate(-46deg)', offset: .2, easing: 'ease-out' }, { transform: 'translate(38px,-20px) rotate(-42deg)', offset: .28 }, { opacity: 1, transform: 'translate(30px,-20px) rotate(-45deg)', offset: .78 }, { opacity: 0, transform: 'translate(30px,-60px) rotate(-45deg) scale(1.2)' }], op);
    texto.animate([{ opacity: 0, transform: 'scale(2.6)' }, { opacity: 0, transform: 'scale(2.6)', offset: .2 }, { opacity: 1, transform: 'scale(.94)', offset: .32 }, { opacity: 1, transform: 'none', offset: .38 }, { opacity: 1, transform: 'none', offset: .8 }, { opacity: 0, transform: 'scale(1.1)' }], op);
    eSome(el, null, 1600);
    setTimeout(() => {
      if (!ligadas()) return;
      clarao(x, y - 40, 260, 'rgba(255,255,255,.95)', 300);
      explodir(x, y - 40, { n: 44, forca: 720, g: 620, formas: ['risco', 'ponto'], cores: ['#ffe9a8', '#ffffff', '#ffb054'], tam: 12, vida: .8 });
      tremer(q('cbt-frame'), 13, 460);
    }, 300);
    // Com um mapa, o cenário é montado antes de as fichas entrarem nele.
    _fichasEm = montarCenario(mesa, 0, _inicio) || 900;
    return porFichas(cartoes, 0);
  }
  let _fichasEm = 900, _inicio = 620;
  // A tela pode se redesenhar no meio da abertura (`passou`: há quanto tempo ela
  // começou). O desenho do cenário continua o mesmo; os rótulos e as fichas são
  // novos e seguem o compasso.
  function seguirAbertura(cartoes, mesa, passou) {
    montarCenario(mesa, passou, _inicio, true);
    porFichas(cartoes, passou);
  }

  // O cenário montado na frente do jogador: o chão de cada lugar cai na mesa, do
  // lado do grupo para o dos inimigos; as árvores brotam; os caminhos se pontilham.
  // Devolve quando as fichas podem entrar.
  function montarCenario(mesa, passou, inicio, soRotulos) {
    const svg = mesa && mesa.querySelector('#cbt-cenario svg');
    if (!ligadas() || !svg) return 0;
    const partes = (nome) => [...svg.querySelectorAll(`[data-parte="${nome}"]`)];
    const ordem = partes('lugar').sort((a, b) => a.dataset.ordem - b.dataset.ordem);
    const hora = {};
    ordem.forEach((el, i) => { hora[el.dataset.lugar] = inicio + 180 + i * 150; });
    const fimDoChao = inicio + 180 + ordem.length * 150 + 260;
    const entra = (el, quadros, em, dur, easing) => mover(el, quadros, { duration: dur, delay: em - passou, easing: easing || 'ease-out' });
    const pousa = (a, el, em, n) => { if (!passou) quando(a, em, () => { if (ligadas() && aVista(el)) { const c = centro(el); poeira(c.x, c.y + c.a / 2 - 4, Math.min(c.l, 260), n); } }); };
    if (!soRotulos) {
      partes('fundo').forEach(el => entra(el, [{ opacity: 0 }, { opacity: 1 }], inicio - 200, 380));
      partes('agua').forEach(el => entra(el, [{ opacity: 0, transform: 'scale(1,0)' }, { opacity: 1, transform: 'scale(1,1)' }], inicio, 620, 'cubic-bezier(.3,.7,.3,1)'));
      partes('parede').forEach(el => entra(el, [{ opacity: 0, transform: 'scale(.9)' }, { opacity: 1, transform: 'scale(1.015)', offset: .7 }, { opacity: 1, transform: 'none' }], inicio, 420));
      ordem.forEach((el, i) => {
        const em = hora[el.dataset.lugar];
        const a = entra(el, [{ opacity: 0, transform: `translate(0,-90px) rotate(${i % 2 ? 5 : -5}deg) scale(.8)` }, { opacity: 1, transform: 'translate(0,0) rotate(0deg) scale(1.02,.96)', offset: .62, easing: 'ease-out' }, { opacity: 1, transform: 'translate(0,-5px) rotate(0deg) scale(1)', offset: .8 }, { opacity: 1, transform: 'none' }], em, 480, 'ease-in');
        pousa(a, el, em + 300, 10);
      });
      partes('enfeite').forEach((el, i) => entra(el, [{ opacity: 0, transform: 'scale(0)' }, { opacity: 1, transform: 'scale(1.16)', offset: .65 }, { opacity: 1, transform: 'none' }], (hora[el.dataset.lugar] || inicio) + 300 + (i % 14) * 28, 380));
      partes('vaos').forEach(el => entra(el, [{ opacity: 0 }, { opacity: 1 }], fimDoChao - 260, 260));
      partes('pontos').forEach(g => [...g.children].forEach((liga, k) => [...liga.children].forEach((p, i) => entra(p, [{ opacity: 0 }, { opacity: 1 }], fimDoChao - 120 + k * 60 + i * 34, 140))));
    }
    // Os rótulos: o nome do lugar assim que ele pousa.
    const nomes = [...mesa.querySelectorAll('.cbt-zona[data-zona]')];
    nomes.forEach((el, i) => { const em = (hora[i] || inicio) + 380; if (em + 260 > passou) entra(el, [{ opacity: 0, transform: 'translate(0,8px)' }, { opacity: 1, transform: 'none' }], em, 260); });
    return fimDoChao + 120;
  }
  // As fichas são postas na mesa uma a uma; as que ainda não caíram num redesenho
  // seguem o compasso.
  function porFichas(cartoes, passou) {
    if (!ligadas()) return 0;
    (cartoes || []).forEach((c, i) => {
      const p = pecaDe(c.el), atraso = _fichasEm + i * 90 - passou;
      if (!p || atraso < -460) return;
      const queda = mover(p, [{ opacity: 0, transform: `translate(${c.grupo ? -260 : 260}px,-150px) scale(1.5) rotate(${c.grupo ? -50 : 50}deg)` }, { opacity: 1, transform: 'translateY(0) scale(.95)', offset: .72, easing: 'ease-out' }, { opacity: 1, transform: 'none' }], { duration: 460, delay: atraso, easing: 'ease-in' });
      // O nome, as condições e o teste de morte só chegam com a ficha.
      c.el.querySelectorAll('.cbt-ficha-nome, .cbt-conds, .cbt-morte').forEach(n => { if (p !== c.el) mover(n, [{ opacity: 0 }, { opacity: 1 }], { duration: 200, delay: atraso + 330 }); });
      if (atraso > -330) quando(queda, atraso + 330, () => { if (ligadas() && aVista(p)) { const k = centro(p); poeira(k.x, k.y + k.r, k.l, 9); } });
    });
    return _fichasEm + (cartoes || []).length * 90 + 370;
  }

  function fimDoCombate(veu, desfecho) {
    if (!ligadas()) return;
    pararLuta();
    const caixa = veu.querySelector('.cbt-end-modal'), crista = veu.querySelector('.cbt-crista');
    mover(veu, [{ opacity: 0 }, { opacity: 1 }], { duration: 320, easing: 'ease-out' });
    if (desfecho === 'vitoria') {
      mover(caixa, [{ opacity: 0, transform: 'translateY(-60vh) rotate(-5deg)' }, { opacity: 1, transform: 'translateY(16px) rotate(1deg)', offset: .6 }, { opacity: 1, transform: 'translateY(-6px)', offset: .8 }, { opacity: 1, transform: 'none' }], { duration: 760 });
      mover(crista, [{ opacity: 0, transform: 'perspective(500px) rotateY(1080deg) scale(.2)' }, { opacity: 1, transform: 'perspective(500px) rotateY(0deg) scale(1.15)', offset: .85 }, { opacity: 1, transform: 'none' }], { duration: 1000, delay: 420 });
      setTimeout(() => { if (ligadas() && aVista(crista)) { const c = centro(crista); raios(c.x, c.y, 420, 'rgba(255,214,110,.9)', 2400); explodir(c.x, c.y, { n: 40, forca: 560, formas: ['moeda', 'estrela'], cores: ['#ffd66e', '#c9a64a', '#fff3cf'], tam: 13, vida: 1.3 }); } chover({ n: 120 }); }, 900);
    } else {
      mover(caixa, [{ opacity: 0, transform: 'translateY(60px)' }, { opacity: 1, transform: 'none' }], { duration: 1100 });
      mover(crista, [{ opacity: 0, transform: 'translateY(-30px) rotate(-30deg)' }, { opacity: 1, transform: 'rotate(8deg)', offset: .7 }, { opacity: 1, transform: 'none' }], { duration: 900, delay: 600 });
      if (desfecho !== 'fuga') chover({ n: 70, formas: ['ponto', 'caco'], cores: ['#8d8f99', '#5b5d68', '#c9cbd3'], tam: 7, lento: true, g: 12, vida: 6, vento: 30 });
    }
    // Os nomes entram um a um.
    veu.querySelectorAll('.cbt-end-list li').forEach((li, i) => mover(li, [{ opacity: 0, transform: 'translateX(-20px)' }, { opacity: 1, transform: 'none' }], { duration: 260, delay: 620 + i * 80 }));
  }

  // ── O mapa ─────────────────────────────────────────────────────────────
  // As peças chegam em onda do centro para fora quando a região muda (não a
  // cada clique: escolher um lugar redesenha a mesa).
  let _regiaoVista = null;
  function mapa(mesa, chave, abrindo) {
    if (!mesa || (chave === _regiaoVista && !abrindo)) return;
    _regiaoVista = chave;
    if (!ligadas()) return;
    const volta = mesa.querySelector('.map-volta:not(.map-volta-menor)');
    if (!volta) return;
    const base = abrindo ? 260 : 0;
    const m = centro(volta);
    mover(volta, [{ opacity: 0, transform: 'scale(.35) rotate(-50deg)' }, { opacity: 1, transform: 'scale(1.025)', offset: .7 }, { opacity: 1, transform: 'none' }], { duration: 560, delay: base });
    mesa.querySelectorAll('.map-volta-menor').forEach((v, i) => mover(v, [{ opacity: 0, transform: 'translateX(-90px) scale(.5)' }, { opacity: 1, transform: 'none' }], { duration: 420, delay: base + 180 + i * 80 }));
    mover(mesa.querySelector('.map-centro'), [{ opacity: 0, transform: 'scale(.6)' }, { opacity: 1, transform: 'none' }], { duration: 300, delay: base + 240 });
    const peças = [...mesa.querySelectorAll('.map-peca')].map(el => { const c = centro(el); return { el, dx: m.x - c.x, dy: m.y - c.y, d: Math.hypot(m.x - c.x, m.y - c.y) }; }).sort((a, b) => a.d - b.d);
    peças.forEach(({ el, dx, dy }, i) => {
      const fora = el.classList.contains('map-peca-fora');
      mover(el, fora ? [{ opacity: 0, transform: 'translateX(-90px)' }, { opacity: 1, transform: 'none' }]
                     : [{ opacity: 0, transform: `translate(${dx * .8}px,${dy * .8}px) scale(.3)` }, { opacity: 1, transform: 'translateY(-20px) scale(1.12)', offset: .62 }, { opacity: 1, transform: 'none' }], { duration: 480, delay: base + 220 + i * 55 });
    });
    mesa.querySelectorAll('.map-peoes .ms-rosto').forEach((r, i) => mover(r, [{ opacity: 0, transform: 'translateY(-70px)' }, { opacity: 1, transform: 'translateY(4px)', offset: .7 }, { opacity: 1, transform: 'none' }], { duration: 420, delay: base + 760 + i * 90 }));
  }

  // "Ir até lá": os peões saltam de onde estão até o lugar escolhido.
  async function viagem(nome) {
    if (!ligadas()) return;
    const mesa = q('map-mesa');
    const peoes = mesa && mesa.querySelector('.map-peoes');
    const alvo = mesa && mesa.querySelector(`.map-peca[data-nome="${CSS.escape(nome)}"] .map-disco, .map-centro[data-nome="${CSS.escape(nome)}"]`);
    if (!aVista(peoes) || !aVista(alvo)) return;
    const b = centro(alvo);
    const rostos = [...peoes.children].slice(0, 6);
    const SALTOS = 4, DUR = 820;
    rostos.forEach((r, n) => {
      const a = centro(r), el = solto('fx-peao', a.x, a.y);
      el.appendChild(r.cloneNode(true));
      r.style.visibility = 'hidden';
      const ex = b.x + (n - (rostos.length - 1) / 2) * 17 - a.x, ey = b.y - a.y;
      const ks = [{ transform: 'translate(-50%,-50%)', easing: 'ease-out' }];
      for (let i = 0; i < SALTOS; i++) {
        const k = (i + .5) / SALTOS, f = (i + 1) / SALTOS;
        ks.push({ transform: `translate(-50%,-50%) translate(${ex * k}px,${ey * k - 34}px) scale(1.25)`, easing: 'ease-in' }, { transform: `translate(-50%,-50%) translate(${ex * f}px,${ey * f}px)`, easing: 'ease-out' });
      }
      eSome(el, null, DUR + 700);
      el.animate(ks, { duration: DUR, delay: n * 70, fill: 'both' });
    });
    await espera(DUR + rostos.length * 70);
    onda(b.x, b.y, b.r * 2.2, '#c9a64a');
    poeira(b.x, b.y + b.r, b.l, 14);
    await espera(180);
  }

  // ── As outras telas, quando algo acontece ──────────────────────────────
  // Uma peça voa de um lugar ao outro (comprar, equipar, dar o saque).
  function voar(de, ate, html, aoChegar) {
    if (!ligadas() || !de || !ate) return;
    const el = solto('fx-voo', de.x, de.y, html);
    const dx = ate.x - de.x, dy = ate.y - de.y;
    eSome(el, el.animate([{ transform: 'translate(-50%,-50%) scale(1)', easing: 'ease-out' }, { transform: `translate(-50%,-50%) translate(${dx * .5}px,${dy * .5 - 110}px) scale(1.5) rotate(160deg)`, offset: .5, easing: 'ease-in' }, { transform: `translate(-50%,-50%) translate(${dx}px,${dy}px) scale(.8) rotate(360deg)` }], { duration: 520, fill: 'both' }), 800);
    setTimeout(() => { if (ligadas()) { if (aoChegar) aoChegar(); } }, 500);
  }
  const achar = (raiz, seletor, nome, atributo = 'nome') => [...document.querySelectorAll(`${raiz} ${seletor}`)].find(e => e.dataset[atributo] === nome);

  // A loja: as moedas correm da bolsa para o balcão, ou voltam.
  function negocio(comprou) {
    if (!ligadas()) return;
    const bolsa = document.querySelector('#shop-overlay .shp-quem-on'), balcao = document.querySelector('#shop-overlay .shp-painel-disco') || q('shp-painel');
    if (!aVista(bolsa) || !aVista(balcao)) return;
    const a = centro(comprou ? bolsa : balcao), b = centro(comprou ? balcao : bolsa);
    for (let i = 0; i < 9; i++) setTimeout(() => voar({ x: a.x + sorte(-20, 20), y: a.y + sorte(-12, 12) }, { x: b.x + sorte(-14, 14), y: b.y + sorte(-14, 14) }, '<i class="fx-moeda"></i>'), i * 55);
    setTimeout(() => { if (ligadas()) { explodir(b.x, b.y, { n: 16, forca: 260, formas: ['moeda', 'estrela'], cores: ['#ffd66e', '#c9a64a'] }); mover(comprou ? balcao : bolsa, [{ transform: 'none' }, { transform: 'scale(1.09)', offset: .35 }, { transform: 'none' }], { duration: 360 }); } }, 560);
  }

  // Pechinchar: o lojista cede, balança a cabeça, ou se ofende. `pct` é o do motor.
  function pechinchou(pct) {
    const alvo = q('shp-pechinchar');
    if (!ligadas() || !aVista(alvo)) return;
    const c = centro(alvo);
    if (pct < 0) {
      mover(alvo, [{ transform: 'none' }, { transform: 'translateY(7px) rotate(4deg)', offset: .3 }, { transform: 'translateY(-3px)', offset: .6 }, { transform: 'none' }], { duration: 520 });
      explodir(c.x, c.y, { n: 18, forca: 260, formas: ['moeda', 'estrela'], cores: ['#ffd66e', '#c9a64a'] });
      palavra(c.x, c.y - c.a / 2, `${Math.abs(pct)}% a menos`, 'ouro miudo');
    } else {
      tremer(alvo, pct > 0 ? 11 : 6, 420);
      palavra(c.x, c.y - c.a / 2, pct > 0 ? 'Ofendeu-se' : 'Não cedeu', pct > 0 ? 'dano miudo' : 'errou miudo');
    }
  }

  // A mochila: o item salta da lista para o corpo. `foto` é tirada antes.
  function fotoDoItem(raiz, seletor, nome, atributo) {
    const el = achar(raiz, seletor, nome, atributo), ic = el && (el.querySelector('.inv-item-icone, .shp-item-icone, .inv-slot-disco') || el);
    return aVista(ic) ? { ...centro(ic), html: (ic.querySelector('svg') || { outerHTML: '' }).outerHTML } : null;
  }
  function vestiu(foto, nome) {
    if (!ligadas() || !foto) return;
    const slot = [...document.querySelectorAll('#inventory-overlay .inv-slot')].find(s => (s.querySelector('.inv-slot-item')?.textContent || '').trim() === nome);
    const disco = slot && slot.querySelector('.inv-slot-disco');
    if (!aVista(disco)) return;
    const b = centro(disco);
    mover(disco, [{ opacity: 0 }, { opacity: 0, offset: .9 }, { opacity: 1 }], { duration: 500, easing: 'linear' });
    voar(foto, b, `<span class="fx-item">${foto.html}</span>`, () => { onda(b.x, b.y, b.r * 2, '#c9a64a'); explodir(b.x, b.y, { n: 14, forca: 230, formas: ['risco', 'ponto'], cores: ['#ffffff', '#ffd66e'], vida: .6 }); mover(disco, [{ transform: 'scale(1.3)' }, { transform: 'none' }], { duration: 320, easing: PULO }); });
  }
  // O que mais se faz com um item. `foto` é de onde ele saiu, tirada antes.
  function mexeu(acao, foto, nome, quem) {
    if (!ligadas()) return;
    const linha = achar('#inventory-overlay', '.inv-item', nome), icone = linha && (linha.querySelector('.inv-item-icone') || linha);
    const peca = foto && `<span class="fx-item">${foto.html}</span>`;
    if (acao === 'desequipar') {
      if (foto && aVista(icone)) { const b = centro(icone); voar(foto, b, peca, () => { onda(b.x, b.y, b.r * 2, '#c9a64a'); mover(linha, [{ transform: 'none' }, { transform: 'scale(1.02)', offset: .4 }, { transform: 'none' }], { duration: 260 }); }); }
    } else if (acao === 'dar') {
      const c = achar('#inventory-overlay', '.inv-quem-sel', quem), r = c && (c.querySelector('.ms-rosto') || c);
      if (foto && aVista(r)) { const b = centro(r); voar(foto, b, peca, () => { explodir(b.x, b.y, { n: 12, forca: 200, formas: ['estrela', 'ponto'], cores: ['#ffd66e', '#c9a64a'] }); mover(c, [{ transform: 'none' }, { transform: 'translateY(-5px) scale(1.03)', offset: .35 }, { transform: 'none' }], { duration: 340 }); }); }
    } else if (acao === 'largar') {
      if (!foto) return;
      const el = solto('fx-voo', foto.x, foto.y, peca);
      eSome(el, el.animate([{ opacity: 1, transform: 'translate(-50%,-50%)' }, { opacity: 1, transform: 'translate(-50%,-50%) translate(18px,-26px) rotate(-20deg)', offset: .25 }, { opacity: 0, transform: 'translate(-50%,-50%) translate(44px,190px) rotate(130deg) scale(.8)' }], { duration: 620, easing: 'ease-in', fill: 'both' }), 900);
      setTimeout(() => poeira(foto.x + 44, foto.y + 180, 60, 8), 520);
    } else if (acao === 'guardar' || acao === 'tirar') {
      // Entra na bolsa ou sai dela: encolhe e volta no próprio lugar.
      if (aVista(icone)) { mover(icone, acao === 'guardar' ? [{ scale: 1 }, { scale: 1.3, offset: .3 }, { scale: .3, offset: .7 }, { scale: 1 }] : [{ scale: .2 }, { scale: 1.3, offset: .6 }, { scale: 1 }], { duration: 460 }); poeiraDaqui(icone, 260, 6); }
    } else if (acao === 'sintonizar' || acao === 'dessintonizar') {
      const liga = acao === 'sintonizar', contas = [...document.querySelectorAll('#inv-sintonia .inv-sintonia-conta i')];
      const conta = liga ? contas.filter(i => i.classList.contains('cheia')).pop() : contas.find(i => !i.classList.contains('cheia'));
      if (aVista(icone)) { const c = centro(icone); if (liga) { clarao(c.x, c.y, 90, 'rgba(160,120,240,.8)', 600); explodir(c.x, c.y, { n: 18, forca: 190, g: -40, formas: ['estrela'], cores: ['#b58ae0', '#e6d9ff', '#ffd66e'] }); } else onda(c.x, c.y, 60, '#a894d0', { de: 1.6 }); }
      if (aVista(conta)) { mover(conta, [{ scale: 1 }, { scale: 2, offset: .4 }, { scale: 1 }], { duration: 420, delay: 180 }); }
    } else if (acao === 'identificar') {
      if (aVista(icone)) { const c = centro(icone); raios(c.x, c.y, 130, 'rgba(255,214,110,.85)', 1000); explodir(c.x, c.y, { n: 16, forca: 220, formas: ['estrela'], cores: ['#ffd66e', '#fff3cf', '#b58ae0'] }); mover(icone, [{ transform: 'perspective(400px) rotateY(180deg)' }, { transform: 'perspective(400px)' }], { duration: 520 }); }
    } else if (acao === 'usar') {
      const c = foto || (aVista(icone) ? centro(icone) : null), el = elementoDe({ item: nome });
      if (c) { clarao(c.x, c.y, 100, el.luz, 460); explodir(c.x, c.y, { n: 18, forca: 240, formas: [el.forma, 'ponto'], cores: el.cores, encolhe: true }); }
    }
  }
  function bebeu(nome) {
    const c = document.querySelector('#inventory-overlay .inv-boneco, #inv-frame .inv-slots') || q('inv-frame');
    if (ligadas() && aVista(c)) { const p = centro(c); curar(p.x, p.y, Math.min(90, p.r)); }
  }
  // O saque: cada peça vai parar na mão de quem a ganhou.
  function deu(foto, quem) {
    if (!ligadas() || !foto) return;
    const c = achar('#loot-overlay', '.lot-cartao', quem), r = c && (c.querySelector('.ms-rosto') || c);
    if (!aVista(r)) return;
    const b = centro(r);
    voar(foto, b, `<span class="fx-item">${foto.html}</span>`, () => { explodir(b.x, b.y, { n: 14, forca: 220, formas: ['estrela', 'moeda'], cores: ['#ffd66e', '#c9a64a'] }); mover(c, [{ transform: 'none' }, { transform: 'scale(1.03) translateY(-5px)', offset: .35 }, { transform: 'none' }], { duration: 360 }); });
  }
  // Concluir o saque: cada um guarda o que ganhou, e a tela espera por isso.
  function guardou() {
    const cartoes = [...document.querySelectorAll('#loot-overlay .lot-cartao')].filter(c => aVista(c) && c.querySelector('.lot-recebe, .lot-moedas-recebe'));
    if (!ligadas() || !cartoes.length) return Promise.resolve();
    cartoes.forEach((c, i) => setTimeout(() => {
      const r = c.querySelector('.ms-rosto');
      if (!ligadas() || !aVista(r)) return;
      const b = centro(r);
      c.querySelectorAll('.lot-recebe li, .lot-moedas-recebe').forEach((li, j) => {
        const a = centro(li);
        mover(li, [{ opacity: 1, transform: 'none' }, { opacity: 1, transform: 'translateY(-7px) scale(1.04)', offset: .3 }, { opacity: 0, transform: `translate(${b.x - a.x}px,${b.y - a.y}px) scale(.16)` }], { duration: 430, delay: j * 45, fill: 'both', easing: 'ease-in' });
        li.style.opacity = '0';     // guardado: não volta quando o gesto acaba
        if (li.matches('.lot-moedas-recebe')) for (let k = 0; k < 5; k++) setTimeout(() => voar(a, b, '<i class="fx-moeda"></i>'), k * 50);
      });
      setTimeout(() => {
        if (!ligadas()) return;
        onda(b.x, b.y, b.r * 2.2, '#c9a64a');
        explodir(b.x, b.y, { n: 18, forca: 270, formas: ['estrela', 'moeda'], cores: ['#ffd66e', '#c9a64a', '#fff3cf'] });
        mover(r, [{ scale: 1 }, { scale: 1.24, offset: .35 }, { scale: 1 }], { duration: 380 });
      }, 440);
    }, i * 130));
    return new Promise(ok => setTimeout(ok, Math.min(1500, 880 + (cartoes.length - 1) * 130)));
  }
  // Deixar para trás: as peças caem no pó.
  function deixou() {
    const itens = [...document.querySelectorAll('#loot-overlay .lot-item')].filter(aVista).slice(0, 12);
    if (!ligadas() || !itens.length) return Promise.resolve();
    itens.forEach((el, i) => {
      mover(el, [{ opacity: 1, transform: 'none' }, { opacity: 0, transform: `translateY(90px) rotate(${i % 2 ? 7 : -7}deg) scale(.86)` }], { duration: 420, delay: i * 45, fill: 'both', easing: 'ease-in' });
      el.style.opacity = '0';
      setTimeout(() => poeiraDaqui(el, 160, 7), 200 + i * 45);
    });
    return new Promise(ok => setTimeout(ok, 520 + (itens.length - 1) * 45));
  }
  // O grimório: a magia aprendida acende entre as conhecidas.
  function aprendeu(el) {
    if (!ligadas() || !aVista(el)) return;
    const c = centro(el);
    clarao(c.x, c.y, 190, 'rgba(160,120,240,.8)', 700);
    explodir(c.x, c.y, { n: 30, forca: 300, g: -40, formas: ['estrela'], cores: ['#b58ae0', '#e6d9ff', '#ffd66e'], tam: 12, vida: 1.2, raio: 20 });
    mover(el, [{ transform: 'scale(1.35) rotate(-3deg)', opacity: 0 }, { transform: 'scale(.96)', opacity: 1, offset: .6 }, { transform: 'none', opacity: 1 }], { duration: 480 });
  }
  function conjurou() {
    if (!ligadas()) return;
    circuloMagico();
    setTimeout(() => { if (ligadas()) explodir(window.innerWidth / 2, window.innerHeight * .42, { n: 44, forca: 480, g: -30, formas: ['estrela', 'ponto'], cores: ['#b58ae0', '#7a5cff', '#e6d9ff'], vida: 1.3, tam: 12 }); }, 520);
  }
  function escolheu(frame) {
    if (!ligadas() || !aVista(frame)) return;
    const c = centro(frame);
    raios(c.x, c.y * .8, 560, 'rgba(255,214,110,.75)', 1300);
    explodir(c.x, c.y * .8, { n: 36, forca: 520, formas: ['estrela'], cores: ['#ffd66e', '#c9a64a', '#fff3cf'], tam: 12, vida: 1.2 });
  }
  // As missões: o objetivo cumprido é carimbado.
  function cumpriu(titulo, indice) {
    if (!ligadas()) return;
    const c = [...document.querySelectorAll('#missoes-overlay .msn-cartao')].find(e => e.dataset.titulo === titulo);
    const marco = c && c.querySelectorAll('.msn-objetivo')[indice]?.querySelector('.msn-marco');
    if (!aVista(marco)) return;
    mover(marco, [{ opacity: 0, transform: 'scale(2.6) rotate(-30deg)' }, { opacity: 1, transform: 'scale(.88)', offset: .6 }, { opacity: 1, transform: 'none' }], { duration: 380 });
    setTimeout(() => { if (ligadas() && aVista(marco)) { const m = centro(marco); onda(m.x, m.y, 70, '#58b368'); explodir(m.x, m.y, { n: 22, forca: 300 }); tremer(marco.closest('.msn-estrada'), 4, 240); } }, 230);
  }
  // O descanso longo atravessa a noite: o céu que cruza a mesa é o da hora em que
  // o grupo acorda. O curto é só uma pausa, e o céu não muda.
  function amanheceu(longo) {
    const h = ((window._lastMem || {}).relogio || {}).hora;
    if (longo) passarODia(h !== undefined && (Number(h) < 6 || Number(h) >= 18));
  }

  // ── Ligação ────────────────────────────────────────────────────────────
  document.addEventListener('DOMContentLoaded', () => {
    vigiarTelas();
    vigiarTrocas();
    if (document.body.classList.contains('game-page')) chegarNaMesa();
  });

  return {
    ligadas, trocarTema, explodir, chover, poeira, onda, raios, tremer, palavra, mover, voar, deslizar,
    virarPeca, virarPagina, pularCasa, fichaChega, pecaNova, carimbou, trazer, missaoAcabou, revelou, mexeu, pechinchou, trocouDeAba, recadoDoEmail,
    mergulhar, cobrirMesa, limpar, entrada, negado, entrou, palco, tirarPeca,
    virarPlaca, passarODia, virarOCeu, mudou, dado,
    eventosNovos, lutar, comecoDoCombate, seguirAbertura, montarCenario, fimDoCombate, pararLuta, centro, pecaDe,
    mapa, viagem, negocio, fotoDoItem, vestiu, bebeu, deu, guardou, deixou, aprendeu, conjurou, escolheu, cumpriu, amanheceu,
    TEMAS: Object.keys(CHEGADA_DO_TEMA),
  };
})();
window.Anim = Anim;
