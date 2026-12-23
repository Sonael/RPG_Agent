// ═══════════════════════════════════════════════════════════════════
//  cenas.js: as cenas de palco da luta
//
//  A luta acontece no mapa. Nos momentos fortes um palco abre por cima dele,
//  por uns três segundos, com os personagens de corpo inteiro: a luta começa,
//  o chefe entra, o golpe é crítico, um herói cai, o último inimigo tomba.
//
//    Cenas.escolher(o que mudou)     → a cena deste desenho da tela, ou null
//    Cenas.tocar(cena, campo, fim)   → põe a cena em cima do campo
//    Cenas.fechar()                  → tira, sem chamar o fim
//
//  O motor diz que figura é a de cada um e quem é o chefe (rpg/figuras.py).
//  Aqui só há desenho: nenhuma regra mora neste arquivo, e a tela nunca espera
//  uma cena para mostrar o resultado certo.
// ═══════════════════════════════════════════════════════════════════
window.Cenas = (() => {
  'use strict';
  const N = '#2b3042', OURO = '#c9a64a', ACO = '#dfe3ea', MADEIRA = '#a97b4a', COURO = '#5a3d26';
  const f1 = (v) => Math.round(v * 10) / 10;
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const semente = (t) => { let h = 2166136261; for (const c of String(t)) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return h >>> 0; };
  function sorteio(texto) { let h = semente(texto); return (a, b) => { h = Math.imul(h ^ (h >>> 15), 2246822507) + 0x9e3779b9 | 0; return a + ((h ^ (h >>> 13)) >>> 0) / 4294967296 * (b - a); }; }

  // ── Traço ────────────────────────────────────────────────────────────
  const T = ` stroke-linecap="round" stroke-linejoin="round"`;
  const p = (d, fill = 'none', st = N, sw = 2.5) => `<path d="${d}" fill="${fill}"${st ? ` stroke="${st}" stroke-width="${sw}"${T}` : ''}/>`;
  const linha = (d, st, sw) => p(d, 'none', st, sw);
  const vara = (d, cor, sw = 3.6) => linha(d, N, sw + 3.6) + linha(d, cor, sw);          // traço grosso com contorno
  const r = (x, y, w, h, fill, rx = 0, st = '', sw = 2.5) => `<rect x="${f1(x)}" y="${f1(y)}" width="${f1(Math.max(0, w))}" height="${f1(Math.max(0, h))}" rx="${rx}" fill="${fill}"${st ? ` stroke="${st}" stroke-width="${sw}"` : ''}/>`;
  const c = (x, y, a, fill, st = '', sw = 2.5) => `<circle cx="${f1(x)}" cy="${f1(y)}" r="${f1(a)}" fill="${fill}"${st ? ` stroke="${st}" stroke-width="${sw}"` : ''}/>`;
  const e = (x, y, a, b, fill, st = '', sw = 2.5) => `<ellipse cx="${f1(x)}" cy="${f1(y)}" rx="${f1(a)}" ry="${f1(b)}" fill="${fill}"${st ? ` stroke="${st}" stroke-width="${sw}"` : ''}/>`;
  const g = (x, y, s, corpo, giro = 0) => `<g transform="translate(${f1(x)} ${f1(y)}) scale(${Math.round(s * 1000) / 1000})${giro ? ` rotate(${giro})` : ''}">${corpo}</g>`;
  const rep = (n, fn) => Array.from({ length: Math.max(0, n) }, (_, k) => fn(k)).join('');
  function claro(cor, k) {          // k > 0 clareia, k < 0 escurece
    const n = parseInt(cor.slice(1), 16), alvo = k > 0 ? 255 : 0, q = Math.abs(k);
    return '#' + [n >> 16, n >> 8 & 255, n & 255].map(v => Math.round(v + (alvo - v) * q).toString(16).padStart(2, '0')).join('');
  }

  // ── Gente ────────────────────────────────────────────────────────────
  // Os pés ficam em (0,0), o corpo tem uns 140 de altura e olha para a direita.
  const pe = (x, larg = 34) => e(x + 3, 4, larg + 4, 9, 'rgba(43,48,66,.22)');
  const disco = (cor, larg = 34) => pe(0, larg) + e(0, 0, larg, 8, cor, N);
  const pernas = (calca, bota) => p('M-12 -44L-14 -6H-3L-1 -44ZM2 -44L4 -6H15L13 -44Z', calca) + p('M-15 -14H-3V-2H-16ZM4 -14H15L21 -2H4Z', bota);
  const tronco = (cor, gola, cinto = COURO) => p('M-20 -96C-10 -103 10 -103 20 -96L24 -40C10 -34 -10 -34 -24 -40Z', cor) + linha('M-22 -58H22', cinto, 5) + r(-5, -62, 10, 9, OURO, 2, N, 1.5) + p('M-9 -99L0 -84L9 -99', gola, N, 2);
  const manto = (cor, frente, cinto = '#8b6b16') => p('M-20 -96C-10 -103 10 -103 20 -96L30 -5C10 1 -12 1 -30 -5Z', cor) + (frente ? p('M-5 -98L-7 -3H9L6 -98Z', frente, N, 2) : '') + linha('M-23 -60H23', cinto, 5);
  const capa = (cor) => p('M-18 -98C-34 -70 -36 -34 -31 -18L-6 -28Z', cor);
  const braco = (x1, y1, x2, y2, cor, pele) => linha(`M${x1} ${y1}L${x2} ${y2}`, N, 14) + linha(`M${x1} ${y1}L${x2} ${y2}`, cor, 9.5) + c(x2, y2, 5.5, pele, N, 2);
  const cara = (pele) => c(1, -116, 15, pele, N) + c(7, -117, 1.8, N) + linha('M6 -109q4 1 6 -1', N, 1.8);
  const orelha = (pele) => p('M-6 -118L-20 -127L-11 -110Z', pele, N, 2);
  const capuz = (cor) => p('M-19 -104C-22 -136 6 -142 18 -124C12 -128 4 -126 2 -118C0 -108 4 -102 8 -99C-4 -94 -16 -96 -19 -104Z', cor);
  const curto = (cor) => p('M-15 -110C-20 -134 8 -142 18 -121C10 -124 4 -126 -2 -124C-6 -118 -8 -112 -9 -106Z', cor);
  const longo = (cor) => p('M-15 -114C-22 -138 14 -142 18 -120C10 -123 4 -126 -2 -124C-8 -118 -6 -104 -8 -90C-16 -88 -24 -92 -23 -98C-18 -102 -14 -106 -15 -114Z', cor);
  const elmo = (pluma) => p('M-16 -112C-18 -138 18 -140 18 -114L18 -120H2V-104L-14 -101Z', '#c7cbd4') + (pluma ? p('M-2 -134C-14 -150 -26 -140 -28 -128C-20 -134 -10 -132 -2 -130Z', pluma, N, 2) : '');
  const mascara = (cor = N) => p('M-5 -112H16L12 -101H-3Z', cor, N, 1.5);
  const barba = (cor) => p('M-6 -106C0 -100 10 -104 15 -108C15 -96 6 -88 0 -92C-5 -95 -8 -100 -6 -106Z', cor, N, 2);
  const chapeuDeMago = (cor) => p('M-24 -120C-8 -128 14 -128 27 -119C22 -124 16 -126 13 -127L-6 -166C-14 -160 -14 -140 -13 -127C-18 -125 -22 -123 -24 -120Z', cor) + linha('M-12 -130Q0 -134 12 -130', OURO, 4);
  // o que vai na mão da frente (45,-74)
  const NA_MAO = {
    espada: () => p('M38 -82L52 -148L58 -154L60 -145L46 -80Z', ACO, N, 2.2) + linha('M30 -86L54 -78', OURO, 6),
    sabre: () => p('M44 -74C64 -92 76 -112 76 -130C84 -108 70 -84 50 -68Z', ACO, N, 2.2) + linha('M36 -80q6 14 18 12', OURO, 5),
    adaga: () => p('M42 -76L66 -92L69 -87L46 -70Z', ACO, N, 2),
    machado: () => vara('M34 -58L58 -138', MADEIRA) + p('M50 -140C66 -152 82 -140 82 -120C74 -126 64 -124 54 -118Z', ACO) + p('M52 -138C40 -146 32 -138 34 -126L48 -122Z', ACO, N, 2.2),
    maca: () => vara('M36 -62L52 -120', MADEIRA) + c(55, -131, 13, '#aeb4c2', N) + linha('M55 -148V-114M38 -131H72', N, 3),
    cajado: (luz = '#ffe28a') => c(36, -140, 17, luz, '', 0).replace('/>', ' opacity=".5"/>') + vara('M36 -132V-4', MADEIRA) + c(36, -140, 8, luz, N, 2.2),
    lanca: () => vara('M40 -6V-140', MADEIRA) + p('M40 -166L50 -142L40 -134L30 -142Z', ACO, N, 2.2),
    alaude: () => p('M-4 -52C-8 -72 16 -84 28 -74C38 -64 28 -44 12 -42C4 -41 -2 -46 -4 -52Z', '#c98d4a') + c(13, -60, 5, N) + vara('M27 -76L54 -100', '#8a5a2c', 5) + linha('M4 -52L52 -97', '#fff7e0', 1.2),
    arco: (x = 34, flecha = true) => linha(`M${x} -122C${x + 24} -104 ${x + 24} -62 ${x} -44`, N, 6.5) + linha(`M${x} -122C${x + 24} -104 ${x + 24} -62 ${x} -44`, MADEIRA, 3) + (flecha ? linha(`M${x} -122L${x - 12} -83L${x} -44`, '#5b6070', 1.4) + linha(`M${x - 12} -83H${x + 30}`, N, 2.4) + p(`M${x + 30} -88l9 5l-9 5Z`, '#c7cbd4', N, 1.5) : linha(`M${x} -122V-44`, '#5b6070', 1.4)),
  };
  const escudo = (cor) => p('M-6 -86C4 -84 14 -84 24 -88C26 -66 20 -52 8 -44C-4 -52 -8 -66 -6 -86Z', cor) + linha('M8 -80V-52M-2 -70H20', OURO, 3.5);

  // Cada figura recebe as cores de quem ela veste: `q.cor` (a do personagem),
  // `q.claro`, `q.fundo` (o disco do chão), `q.pele`, `q.cabelo`; `q.soltou`
  // quando a flecha já voou.
  const FIGURAS = {
    guerreiro: (q) => disco(q.fundo) + pernas('#9aa1b0', '#7a8192') + tronco(q.cor, ACO) + braco(-12, -88, -24, -62, '#b8bdc8', q.pele) + cara(q.pele) + elmo(q.detalhe) + NA_MAO.espada() + braco(12, -88, 38, -74, '#b8bdc8', q.pele) + escudo(claro(q.cor, -.3)),
    paladino: (q) => disco(q.fundo) + capa(q.cor) + pernas('#c7cbd4', '#9aa1b0') + tronco('#e6e9ef', OURO, '#8b6b16') + p('M-5 -82H5V-74H12V-66H5V-46H-5V-66H-12V-74H-5Z', OURO, N, 1.5) + braco(-12, -88, -24, -62, '#dfe3ea', q.pele) + cara(q.pele) + curto(q.cabelo) + NA_MAO.maca() + braco(12, -88, 38, -70, '#dfe3ea', q.pele) + p('M-34 -92C-24 -90 -14 -90 -6 -94C-4 -70 -10 -54 -21 -46C-32 -54 -36 -70 -34 -92Z', q.cor) + linha('M-20 -86V-56M-29 -74H-11', OURO, 3.5),
    barbaro: (q) => disco(q.fundo) + pernas('#7a5a3a', '#4b3524') + p('M-23 -96C-10 -104 10 -104 23 -96L24 -40C10 -34 -10 -34 -24 -40Z', q.pele) + p('M-24 -62C-8 -56 8 -56 24 -62L27 -30L14 -36L4 -26L-6 -36L-16 -26L-27 -32Z', '#8a6544') + p('M-26 -98C-12 -110 14 -110 27 -97C20 -84 8 -90 0 -82C-10 -90 -20 -84 -26 -98Z', q.cor) + braco(-13, -86, -26, -58, q.pele, q.pele) + cara(q.pele) + longo(q.cabelo) + barba(q.cabelo) + NA_MAO.machado() + braco(13, -86, 40, -72, q.pele, q.pele),
    arqueiro: (q) => disco(q.fundo) + capa(q.claro) + pernas('#6b5a45', COURO) + tronco(q.cor, q.claro) + cara(q.pele) + capuz(q.cor) + (q.mau ? mascara() : '') + braco(-10, -88, 18, -83, q.claro, q.pele) + NA_MAO.arco(34, !q.soltou) + braco(10, -88, 45, -83, q.cor, q.pele),
    clerigo: (q) => disco(q.fundo) + manto(q.cor, '#fbf3df') + longo(q.cabelo) + cara(q.pele) + curto(q.cabelo) + c(1, -76, 6, OURO, N, 1.8) + NA_MAO.cajado('#ffe28a') + braco(12, -88, 36, -74, q.cor, q.pele) + braco(-12, -88, -6, -64, q.cor, q.pele),
    mago: (q) => disco(q.fundo) + manto(q.cor, claro(q.cor, .45)) + p('M8 -40l4 8l-8 4M-14 -30l3 7l-7 3', 'none', OURO, 2.4) + braco(-12, -88, -30, -78, q.cor, q.pele) + c(-34, -90, 9, claro(q.cor, .6), N, 1.8) + cara(q.pele) + longo(q.cabelo) + chapeuDeMago(q.cor) + NA_MAO.cajado(claro(q.cor, .55)) + braco(12, -88, 36, -72, q.cor, q.pele),
    bardo: (q) => disco(q.fundo) + capa(q.claro) + pernas('#5b4a6b', '#3f3049') + tronco(q.cor, '#fbf3df') + cara(q.pele) + curto(q.cabelo) + p('M-22 -122C-10 -136 16 -138 24 -124C12 -128 -8 -126 -22 -122Z', claro(q.cor, -.25)) + p('M-12 -130C-26 -146 -34 -140 -36 -128C-28 -134 -20 -130 -12 -128Z', OURO, N, 2) + braco(-10, -88, 6, -58, q.cor, q.pele) + NA_MAO.alaude() + braco(12, -88, 40, -86, q.cor, q.pele),
    monge: (q) => disco(q.fundo) + pernas('#e6dcc4', '#8a6544') + p('M-20 -96C-10 -103 10 -103 20 -96L26 -34L8 -40L0 -28L-8 -40L-26 -34Z', q.cor) + linha('M-16 -96L8 -58M16 -96L-8 -58', q.claro, 5) + linha('M-23 -56H23', '#fbf3df', 6) + braco(-12, -88, 14, -76, q.cor, q.pele) + cara(q.pele) + p('M-14 -112C-16 -132 14 -134 17 -118C8 -122 -4 -122 -14 -112Z', q.cabelo, N, 2) + linha('M-14 -118H16', q.claro, 4) + braco(12, -88, 46, -92, q.cor, q.pele) + c(48, -92, 8, q.pele, N, 2.2),
    ladino: (q) => disco(q.fundo) + capa(claro(q.cor, -.3)) + pernas('#4b4f5e', '#2f323e') + tronco(q.cor, claro(q.cor, .4)) + linha('M-18 -92L20 -52', COURO, 5) + p('M-26 -66L-44 -44L-40 -40L-20 -60Z', ACO, N, 2) + braco(-12, -88, -26, -66, q.cor, q.pele) + cara(q.pele) + capuz(claro(q.cor, -.3)) + NA_MAO.adaga() + braco(12, -88, 40, -72, q.cor, q.pele),
    bandido: (q) => disco(q.fundo) + pernas('#4b4f5e', COURO) + tronco(q.cor, '#d9b48a') + braco(-12, -88, -26, -66, q.cor, q.pele) + cara(q.pele) + capuz(claro(q.cor, -.38)) + mascara() + NA_MAO.adaga() + braco(12, -88, 40, -72, q.cor, q.pele),
    capitao: (q) => disco(q.fundo) + pernas(N, '#3a2a20') + p('M-22 -96C-10 -103 10 -103 22 -96L32 -24L10 -32L6 -60L-6 -60L-10 -32L-32 -24Z', q.cor) + p('M-7 -99L0 -62L8 -99Z', '#f7e7bd', N, 2) + linha('M-14 -60H14', OURO, 5) + braco(-14, -88, -28, -64, q.cor, q.pele) + cara(q.pele) + linha('M4 -108C10 -104 16 -106 17 -110', q.cabelo, 5) + p('M-28 -122C-10 -130 14 -130 30 -120C26 -140 10 -146 0 -146C-12 -146 -22 -138 -28 -122Z', N) + p('M-8 -142C-20 -160 -36 -156 -40 -142C-30 -146 -20 -140 -10 -134Z', OURO, N, 2) + NA_MAO.sabre() + braco(14, -88, 42, -72, q.cor, q.pele),
    cultista: (q) => disco(q.fundo) + manto(q.cor, claro(q.cor, -.35), OURO) + braco(-12, -88, -24, -70, q.cor, q.pele) + c(1, -116, 15, '#241a2e', N) + c(5, -117, 2.2, '#ffb054') + c(12, -117, 2, '#ffb054') + p('M-19 -100C-24 -138 8 -146 20 -122C14 -128 6 -130 0 -122C-6 -112 0 -100 8 -97C-4 -92 -16 -94 -19 -100Z', q.cor) + c(0, -76, 7, OURO, N, 1.8) + c(0, -76, 2.6, N) + p('M44 -72C54 -86 48 -98 58 -110C62 -98 60 -84 50 -68Z', ACO, N, 2) + braco(12, -88, 42, -70, q.cor, q.pele),
    viajante: (q) => disco(q.fundo) + pernas('#6b5a45', COURO) + tronco(q.cor, '#fbf3df') + braco(-12, -88, -22, -58, q.cor, q.pele) + cara(q.pele) + curto(q.cabelo) + vara('M42 -6L36 -112', MADEIRA) + braco(12, -88, 37, -70, q.cor, q.pele),

    // ── Criaturas ──────────────────────────────────────────────────────
    goblin: (q) => disco(q.fundo, 28) + p('M-10 -34L-12 -6H-2L0 -34ZM2 -34L4 -6H13L11 -34Z', q.pele) + p('M-18 -66C-8 -72 8 -72 18 -66L20 -28C8 -22 -8 -22 -20 -28Z', '#7a5a3a') + linha('M-18 -44H19', N, 4) + braco(-12, -60, -24, -40, q.pele, q.pele) + p('M-8 -92L-34 -100L-14 -78Z', q.pele) + e(3, -86, 19, 16, q.pele, N) + p('M16 -94L42 -106L22 -80Z', q.pele) + e(9, -89, 4.2, 3.4, '#ffe28a', N, 1.6) + c(10, -89, 1.7, N) + linha('M6 -78Q12 -73 18 -79', N, 2) + p('M11 -77l2 5l2 -6', '#fff', N, 1) + p('M38 -44L62 -66L66 -61L43 -37Z', ACO, N, 2) + braco(12, -60, 38, -42, q.pele, q.pele),
    bruto: (q) => disco(q.fundo, 44) + p('M-24 -52L-26 -8H-6L-3 -52ZM3 -52L6 -8H26L23 -52Z', q.pele) + p('M-28 -10H-5V0H-30ZM5 -10H27L34 0H5Z', q.pele) + p('M-34 -118C-16 -130 16 -130 34 -118L36 -54C16 -40 -16 -40 -36 -54Z', q.pele) + p('M-36 -68C-14 -58 14 -58 36 -68L32 -34L16 -42L4 -30L-10 -42L-30 -34Z', '#7a5a3a') + p('M-34 -118L22 -56L12 -52L-36 -100Z', q.cor, N, 2) + vara('M-28 -108L-48 -66', q.pele, 15) + c(-49, -62, 9, q.pele, N) + p('M-8 -148C-12 -128 24 -122 28 -140C30 -160 -4 -168 -8 -148Z', q.pele) + p('M-7 -146L-20 -154L-10 -136Z', q.pele, N, 2) + c(17, -147, 2.4, N) + linha('M10 -154L22 -151', N, 3) + p('M10 -132Q19 -128 27 -134L24 -141L20 -133L14 -141Z', '#fff', N, 1.6) + p('M52 -84C62 -120 76 -140 92 -134C104 -126 84 -98 66 -74Z', '#8a5a2c') + p('M84 -128l9 -8M74 -112l12 -2M90 -112l8 4', 'none', ACO, 4) + vara('M28 -108L56 -78', q.pele, 15) + c(58, -76, 9.5, q.pele, N),
    esqueleto: (q) => { const o = '#efeadb'; return disco(q.fundo) + vara('M-8 -46L-10 -8M8 -46L10 -8', o, 5) + vara('M-12 -4H-2M8 -4H19', o, 5) + p('M-14 -52C-6 -44 6 -44 14 -52L10 -42H-10Z', o) + vara('M0 -100V-50', o, 5) + vara('M-15 -90Q0 -80 15 -90M-14 -78Q0 -68 14 -78M-11 -67Q0 -59 11 -67', o, 3.6) + vara('M-14 -94L-26 -76L-22 -56', o, 5) + p('M-14 -118C-16 -138 16 -140 18 -118L14 -108L12 -100H-2L-4 -106L-12 -108Z', o) + e(3, -118, 4, 5, N) + e(13, -118, 3, 4.6, N) + linha('M2 -103V-100M6 -103V-100M10 -103V-100', N, 1.8) + NA_MAO.espada() + vara('M14 -94L28 -84L40 -76', o, 5) + p('M-30 -90C-20 -94 -10 -92 -4 -96C-2 -72 -8 -56 -18 -48C-28 -56 -32 -72 -30 -90Z', q.cor) + c(-17, -72, 5, OURO, N, 1.8); },
    zumbi: (q) => { const v = '#94a678'; return disco(q.fundo) + pernas('#6a5f58', '#4a4340') + p('M-21 -95C-10 -103 10 -103 20 -96L24 -42L14 -34L8 -42L0 -32L-10 -42L-22 -34Z', q.cor) + p('M-8 -76L4 -80L8 -64L-4 -60Z', v, N, 1.6) + braco(-10, -86, 34, -92, v, v) + c(1, -116, 15, v, N) + c(8, -118, 3.4, '#fff', N, 1.4) + c(9, -118, 1.3, N) + linha('M3 -107Q9 -104 14 -109', N, 2.2) + linha('M-10 -124L-2 -120M-8 -119L-4 -126', '#5b3a3a', 2) + p('M-14 -118C-18 -134 0 -138 6 -130C-2 -128 -8 -126 -10 -114Z', '#4b4a3a', N, 2) + braco(12, -86, 50, -80, v, v); },
    fantasma: (q) => `<g opacity=".88">` + e(3, 4, 30, 7, 'rgba(43,48,66,.16)') + p('M-26 -14C-30 -60 -30 -138 2 -140C32 -138 30 -80 26 -22C20 -30 16 -10 8 -18C2 -26 -4 -4 -12 -12C-16 -20 -20 -4 -26 -14Z', '#e4ecf7', '#7f93b8') + e(2, -112, 4.6, 7, N) + e(15, -112, 4, 6.4, N) + e(9, -96, 4, 6, N) + p('M-18 -84C-34 -84 -40 -70 -44 -60C-34 -62 -28 -66 -18 -66Z', '#e4ecf7', '#7f93b8') + p('M22 -86C38 -90 48 -82 58 -72C46 -72 36 -68 24 -68Z', '#e4ecf7', '#7f93b8') + linha('M-16 -50C-14 -40 -16 -34 -14 -26M12 -52C14 -42 10 -36 12 -28', '#b3c2de', 3) + '</g>',
    vampiro: (q) => disco(q.fundo) + p('M-22 -98C-44 -60 -46 -20 -40 -4L-4 -12L34 -4C40 -30 32 -70 20 -98Z', '#2b2233') + p('M-20 -96L-34 -14L-4 -20Z', q.cor) + pernas('#2f2a3a', '#1f1c28') + tronco('#3a3346', '#f3efe5', q.cor) + p('M-22 -92L-14 -120L-4 -98ZM20 -92L18 -114L6 -98Z', '#2b2233') + cara('#dfd8e2') + p('M-15 -112C-18 -138 12 -142 18 -122C10 -122 4 -128 1 -122C-4 -126 -8 -118 -11 -108Z', '#1f1c28') + p('M8 -107l1.5 5l1.5 -5M12.5 -107l1.2 4l1.2 -4.5', '#fff', N, .8) + c(7, -117, 2.2, '#c0342c') + braco(-12, -88, -30, -84, '#3a3346', '#dfd8e2') + braco(12, -88, 42, -92, '#3a3346', '#dfd8e2') + linha('M44 -94l8 -6M46 -91l9 -1M44 -88l8 4', N, 2.4),
    fera: (q) => { const k = q.pelo, m = claro(k, -.25); return pe(0, 58) + p('M-52 -56C-74 -62 -84 -48 -88 -36C-78 -40 -68 -40 -54 -42Z', k) + p('M-44 -44L-48 -2H-34L-28 -34ZM24 -40L22 -2H36L42 -44Z', m) + p('M-56 -62C-44 -78 10 -80 40 -78C52 -70 50 -44 40 -34C10 -28 -30 -28 -46 -30C-60 -36 -62 -52 -56 -62Z', k) + p('M-40 -36L-38 -4C-38 0 -24 0 -24 -4L-22 -32ZM30 -36L34 -4C34 0 48 0 48 -4L48 -40Z', k) + p('M26 -80C30 -104 52 -108 66 -96L92 -84C94 -76 88 -70 78 -70L60 -66C52 -58 36 -58 30 -64Z', k) + p('M36 -98L32 -120L50 -104Z', k) + p('M52 -103L56 -122L66 -100Z', m) + c(64, -90, 2.8, '#ffe28a', N, 1.4) + c(92, -82, 3.4, N) + p('M66 -72L88 -73L84 -64L80 -71L76 -63L72 -71Z', '#fff', N, 1.4) + linha('M-30 -72l6 8M-14 -74l6 8M2 -74l6 8', m, 4); },
    aranha: (q) => { const k = q.pelo, m = claro(k, .3); return pe(0, 62) + rep(4, i => vara(`M${-14 + i * 12} -46L${[-58, -40, -26, -14][i]} ${[-86, -96, -98, -92][i]}L${[-82, -64, -44, -24][i]} -2`, k, 4)) + rep(4, i => vara(`M${8 + i * 9} -44L${[30, 46, 62, 74][i]} ${[-88, -94, -88, -76][i]}L${[34, 56, 78, 96][i]} -2`, k, 4)) + e(-26, -52, 34, 27, k, N) + p('M-40 -66L-26 -50L-12 -66M-40 -40L-26 -50L-12 -40', 'none', q.cor, 5) + e(26, -44, 22, 18, m, N) + c(36, -50, 4, '#ffd667', N, 1.6) + c(27, -54, 3, '#ffd667', N, 1.4) + c(42, -42, 2.6, '#ffd667', N, 1.2) + p('M36 -32L40 -16L44 -30ZM26 -30L28 -16L33 -28Z', '#efeadb', N, 1.8); },
    serpente: (q) => { const k = q.pelo; const d = 'M-60 -8C-20 -2 44 -2 46 -20C46 -38 -34 -30 -36 -50C-36 -70 30 -60 26 -86C24 -104 12 -108 8 -112'; return pe(0, 56) + linha(d, N, 27) + linha(d, k, 21) + linha(d, claro(k, .35), 6).replace('/>', ' stroke-dasharray="3 14"/>') + p('M-4 -120C0 -140 34 -140 44 -122C46 -112 32 -104 18 -104C4 -104 -6 -108 -4 -120Z', k) + c(28, -125, 3.2, '#ffe28a', N, 1.6) + linha('M42 -114L58 -110L66 -115M58 -110L65 -104', '#c0342c', 2.6) + p('M30 -108l2 9l4 -9', '#fff', N, 1.2); },
    dragao: (q) => { const k = q.pelo, m = claro(k, .45), s = claro(k, -.3); return pe(0, 74) + p('M-60 -38C-96 -34 -108 -14 -104 -2C-92 -14 -74 -14 -48 -16Z', k) + p('M-104 -2L-122 -8L-110 8Z', s) + p('M-14 -84C-40 -130 -76 -150 -112 -148C-98 -132 -98 -118 -104 -104C-88 -110 -78 -100 -76 -86C-62 -92 -50 -82 -46 -68Z', s) + linha('M-14 -84C-42 -118 -72 -138 -104 -144M-24 -80C-46 -100 -70 -108 -96 -108M-30 -74C-46 -86 -60 -90 -74 -90', N, 2) + p('M-62 -46C-54 -86 6 -96 34 -84C46 -70 46 -40 34 -22C6 -10 -40 -10 -54 -20C-62 -26 -64 -36 -62 -46Z', k) + p('M6 -34C24 -40 34 -60 32 -80C48 -66 48 -36 34 -20C24 -14 12 -14 0 -14Z', m, N, 2) + p('M-48 -30L-52 -2H-30L-28 -22ZM14 -28L16 -2H40L36 -28Z', k) + linha('M-50 -2h20M18 -2h22', '#fff7e0', 4) + p('M12 -84C14 -120 34 -142 58 -146C74 -148 92 -138 104 -128C104 -118 94 -112 82 -114L64 -112C54 -104 48 -92 46 -74Z', k) + p('M50 -144L36 -166L62 -150ZM62 -148L56 -170L74 -148Z', '#efeadb', N, 2) + c(74, -132, 3.2, '#ffe28a', N, 1.6) + c(98, -127, 1.8, N) + p('M70 -114L100 -119L94 -110L88 -115L82 -108L78 -114Z', '#fff', N, 1.4) + p('M6 -92L-2 -106L14 -100L12 -116L24 -110L26 -126L36 -120', 'none', s, 5); },
    gosma: (q) => { const k = q.pelo; return pe(0, 52) + `<g opacity=".92">` + p('M-52 -2C-58 -22 -44 -34 -40 -52C-34 -86 24 -90 34 -56C40 -38 56 -26 52 -2C34 4 -34 4 -52 -2Z', k) + e(-12, -62, 11, 7, claro(k, .6)) + '</g>' + c(4, -42, 9, '#fff', N, 2) + c(7, -41, 4, N) + c(26, -40, 7, '#fff', N, 2) + c(28, -39, 3, N) + p('M0 -22Q18 -10 34 -24Q18 -18 0 -22Z', N, N, 2) + e(-30, -20, 6, 6, claro(k, -.18)) + p('M-30 -8l8 -6l4 7z', '#efeadb', N, 1.5); },
    planta: (q) => { const k = q.pelo, m = claro(k, -.28); return pe(0, 48) + p('M-20 -2C-34 2 -46 2 -52 -2C-36 -10 -26 -22 -22 -50L20 -50C24 -22 38 -8 52 -2C40 4 26 0 16 -4C8 4 -8 4 -20 -2Z', '#8a5f38') + p('M-24 -44C-28 -80 -18 -104 0 -108C20 -104 28 -80 24 -44Z', '#8a5f38') + linha('M-10 -40V-60M8 -36V-56M-16 -78V-90', '#5f4226', 3) + vara('M-20 -82C-40 -84 -46 -98 -56 -110M-40 -92L-56 -88', '#8a5f38', 7) + vara('M20 -82C38 -82 48 -94 62 -100M44 -90L60 -80', '#8a5f38', 7) + p('M-34 -112C-52 -112 -50 -138 -34 -138C-34 -160 0 -168 8 -152C24 -164 46 -148 36 -134C52 -130 44 -106 28 -110C16 -100 -20 -100 -34 -112Z', k) + p('M-18 -126q8 -8 16 0M8 -138q8 -8 16 0M-26 -146q6 -6 12 0', 'none', m, 3) + e(3, -84, 4.5, 6, N) + e(16, -84, 4, 5.5, N) + c(4, -85, 1.7, '#ffe28a') + c(17, -85, 1.5, '#ffe28a') + linha('M0 -68Q9 -62 18 -70', N, 3); },
    golem: (q) => { const k = q.pelo, m = claro(k, -.2), l = claro(k, .3); return disco(q.fundo, 46) + r(-28, -46, 23, 44, m, 5, N) + r(5, -46, 24, 44, k, 5, N) + p('M-38 -112L-26 -122H26L40 -110L32 -52H-30Z', k) + linha('M-20 -108L-8 -96L-16 -84M18 -66L10 -78M-24 -64l8 -6', m, 3.4) + c(3, -88, 9, q.cor, N, 2.2) + c(3, -88, 4, l) + r(-58, -114, 23, 34, m, 7, N) + r(-60, -78, 27, 32, m, 8, N) + p('M-14 -146H22L26 -120H-16Z', l) + r(4, -138, 16, 6, N, 3) + c(12, -135, 2.2, '#ffb054') + r(36, -114, 24, 34, k, 7, N) + r(44, -86, 32, 28, k, 8, N) + linha('M52 -76h16M52 -68h16', m, 3); },
    elemental: (q) => { const k = q.elemento; return pe(0, 36) + p('M-10 -2C-38 -14 -44 -50 -32 -78C-28 -64 -22 -62 -20 -70C-24 -98 -8 -118 -4 -146C14 -128 12 -112 20 -102C22 -110 26 -114 30 -118C36 -90 46 -66 36 -36C30 -14 10 2 -10 -2Z', k[0]) + p('M-4 -8C-22 -18 -26 -44 -16 -62C-10 -52 -6 -56 -6 -66C-2 -80 6 -88 8 -100C18 -84 28 -62 24 -40C20 -20 8 -6 -4 -8Z', k[1], '', 0) + e(3, -66, 4.4, 6, N) + e(18, -66, 4, 5.5, N) + p('M2 -48Q12 -38 22 -50Q12 -46 2 -48Z', N, N, 2) + p('M-34 -74C-54 -78 -58 -92 -56 -104C-48 -96 -40 -98 -30 -92Z', k[0]) + p('M34 -78C54 -86 62 -100 74 -102C72 -86 60 -70 40 -62Z', k[0]); },
    demonio: (q) => { const k = q.pelo, m = claro(k, -.35); return disco(q.fundo) + p('M-14 -92C-40 -126 -66 -128 -84 -118C-70 -108 -70 -96 -74 -84C-60 -88 -52 -80 -50 -70C-40 -76 -28 -72 -20 -64Z', m) + p('M-18 -40C-44 -30 -46 -10 -62 -14', 'none', N, 8) + p('M-18 -40C-44 -30 -46 -10 -62 -14', 'none', k, 4.5) + p('M-62 -14L-78 -20L-70 -4Z', k) + p('M-12 -44L-16 -20L-12 -6H-2L-1 -44ZM2 -44L6 -20L4 -6H16L13 -44Z', m) + p('M-15 -8H-1V0H-17ZM3 -8H16L21 0H3Z', N) + p('M-22 -96C-10 -104 10 -104 22 -96L20 -40C10 -34 -10 -34 -22 -40Z', k) + linha('M-8 -76Q0 -70 8 -76M0 -92V-52M-7 -62H7', m, 3) + braco(-13, -88, -28, -68, k, k) + p('M-8 -128C-22 -134 -24 -150 -18 -160C-14 -148 -6 -142 2 -138Z', '#efeadb', N, 2) + p('M8 -132C14 -146 24 -150 32 -150C28 -142 26 -132 16 -124Z', '#efeadb', N, 2) + c(1, -116, 15, k, N) + c(8, -118, 2.6, '#ffe28a', N, 1.2) + linha('M3 -123L12 -121', N, 2.6) + p('M4 -108Q10 -103 15 -109L12 -108L10 -105L7 -108Z', '#fff', N, 1.2) + vara('M40 -20L44 -132', '#5b3a3a') + p('M44 -130L32 -152L38 -134ZM44 -130L45 -160L48 -132ZM44 -130L58 -150L50 -132Z', ACO, N, 2) + braco(13, -88, 41, -72, k, k); },
    alado: (q) => { const k = q.pelo, m = claro(k, -.28); return e(3, 4, 30, 7, 'rgba(43,48,66,.2)') + p('M-14 -84C-40 -132 -76 -140 -104 -128C-92 -118 -92 -108 -98 -96C-82 -100 -74 -92 -72 -80C-58 -84 -46 -76 -40 -60C-30 -62 -20 -62 -12 -58Z', m) + p('M20 -86C36 -136 72 -150 100 -142C92 -130 94 -120 100 -110C86 -112 78 -102 78 -90C64 -92 52 -84 48 -68C38 -70 28 -66 20 -60Z', k) + linha('M-14 -80L-92 -122M-16 -72L-70 -86M20 -80L90 -136M22 -70L74 -96', N, 1.8) + p('M-16 -40L-20 -14L-28 -6M-14 -40L-12 -10M10 -40L14 -14L8 -6M12 -40L22 -12', 'none', N, 5) + p('M-20 -92C-8 -102 12 -102 22 -90C26 -60 14 -36 2 -34C-12 -36 -24 -62 -20 -92Z', k) + p('M-8 -74q6 6 12 0q6 6 12 0M-6 -60q5 6 10 0q5 6 10 0', 'none', m, 3) + c(8, -110, 16, k, N) + p('M-4 -122L-10 -138L6 -126ZM10 -126L16 -140L20 -120Z', m, N, 2) + c(14, -112, 3.2, '#ffe28a', N, 1.6) + p('M22 -112L40 -104L21 -102Z', '#e0a63c', N, 2); },
    aberracao: (q) => { const k = q.pelo, m = claro(k, .35), t = (d) => vara(d, k, 7); return pe(0, 40) + t('M-20 -40C-34 -24 -26 -10 -44 -4') + t('M-6 -34C-14 -20 0 -14 -8 -2') + t('M12 -34C8 -18 24 -14 18 -2') + t('M26 -42C40 -30 34 -14 52 -8') + t('M-28 -96C-44 -108 -40 -124 -50 -132') + t('M-8 -108C-14 -124 -4 -136 -10 -148') + t('M18 -108C16 -126 30 -132 28 -146') + t('M34 -92C50 -100 52 -116 64 -120') + [[-51, -136], [-10, -152], [28, -150], [67, -123]].map(([x, y]) => c(x, y, 7, '#fff', N, 2) + c(x + 1.5, y, 3, N)).join('') + e(3, -72, 42, 40, k, N) + e(-20, -58, 6, 5, m) + e(-24, -86, 5, 4, m) + e(16, -82, 17, 15, '#fff', N) + c(21, -81, 8.5, q.cor, N, 2) + c(22, -81, 3.8, N) + p('M-10 -52C4 -42 26 -42 38 -54L33 -46L28 -51L22 -43L16 -48L10 -42L4 -48L-2 -45Z', '#fff', N, 1.8); },
  };
  // O tamanho em cena, a altura do desenho, onde ele apanha e de onde ele atira.
  const MEDIDA = {
    goblin: { t: .92, alt: 104, peito: [2, -50], mao: [42, -48] }, bruto: { t: 1.16, alt: 166, peito: [4, -88], mao: [62, -84] },
    fera: { t: 1, alt: 122, peito: [24, -62], mao: [88, -80], larg: 96 }, aranha: { t: 1.02, alt: 98, peito: [14, -48], mao: [48, -44], larg: 100 },
    serpente: { t: 1.05, alt: 138, peito: [10, -76], mao: [56, -112], larg: 70 }, dragao: { t: 1.2, alt: 170, peito: [16, -58], mao: [98, -122], larg: 122 },
    gosma: { t: 1.05, alt: 84, peito: [4, -38], mao: [40, -40], larg: 58 }, planta: { t: 1.12, alt: 162, peito: [2, -64], mao: [60, -96], larg: 62 },
    golem: { t: 1.14, alt: 148, peito: [2, -84], mao: [72, -74], larg: 76 }, elemental: { t: 1.05, alt: 146, peito: [4, -58], mao: [70, -96], larg: 74 },
    alado: { t: 1.02, alt: 152, peito: [2, -68], mao: [38, -104], larg: 104 }, aberracao: { t: 1.1, alt: 158, peito: [6, -66], mao: [38, -74], larg: 70 },
    demonio: { t: 1.05, alt: 164, peito: [2, -74], mao: [46, -90], larg: 84 }, mago: { t: 1, alt: 168, peito: [2, -74], mao: [36, -138] },
    ficha: { t: 1, alt: 124, peito: [0, -66], mao: [46, -66] }, clerigo: { t: 1, alt: 156, peito: [2, -74], mao: [36, -138] }, capitao: { t: 1, alt: 158, peito: [2, -74], mao: [60, -92], larg: 84 },
  };
  const medida = (tipo) => ({ t: 1, alt: 146, peito: [3, -74], mao: [58, -83], larg: 66, ...(MEDIDA[tipo] || {}) });

  const VINHOS = ['#7a2f42', '#9a4a3a', '#6b3a5c', '#8a5a2c', '#5a3a4c'];
  const PELES = ['#eec7a0', '#dfae84', '#b98055', '#8a5a3c'], CABELOS = ['#6d4a28', '#2f2a33', '#4b2d1a', '#8a6a3c'];
  const PELOS = { fera: ['#8a7a68', '#6b5a4c', '#a08a70', '#5f6472'], aranha: ['#4b3f52', '#3f4a45', '#5a4636'], serpente: ['#6f8f4a', '#8a7a3c', '#4a7a72'], dragao: ['#b5483a', '#4a7a5a', '#4a6c9a', '#7a5a9a'], gosma: ['#8fbf5a', '#6fb0a0', '#a98fc9'], planta: ['#6f9a4a', '#8aa043', '#5a8a5c'], golem: ['#a6abb8', '#b59a78', '#8f9a9c'], demonio: ['#b8483c', '#8a3f5c', '#7a4a8a'], alado: ['#8a7a9a', '#7a8a9a', '#9a8068'], aberracao: ['#8a6aa0', '#6a8a7a', '#a06a7a'] };
  const ELEMENTO = [[/gelo|agua|água|frio|neve|onda/, ['#7fb8e6', '#d8f0ff']], [/terra|pedra|lama|areia/, ['#a08560', '#d6c19a']], [/ar\b|vento|raio|trov|tempest/, ['#a9b9d9', '#f3f7ff']], [/./, ['#f0842e', '#ffd667']]];
  const PELE_DE = { goblin: '#8dad5a', bruto: '#9aa56b' };

  // Quem é este combatente em cena: o tipo, as cores e o lado para onde olha.
  function ator(comb, doGrupo) {
    const fig = comb.figura || {}, tipo = FIGURAS[fig.tipo] ? fig.tipo : 'ficha';
    const s = semente(comb.name), un = (l) => l[s % l.length];
    const [cor, brilho] = (window.Mesa && window.Mesa.cores && window.Mesa.cores(comb.name)) || ['#5a7fae', '#b9d2ea'];
    const minha = doGrupo ? cor : (comb.chefe ? '#4d1f2c' : un(VINHOS));
    return { nome: comb.name, tipo, grupo: !!doGrupo, m: medida(tipo), cores: {
      cor: minha, claro: doGrupo ? brilho : claro(minha, .28), fundo: doGrupo ? cor : '#8c2f45', detalhe: doGrupo ? '#a8322c' : '#2b3042', mau: !doGrupo,
      pele: fig.pele || PELE_DE[tipo] || PELES[(s >>> 3) % PELES.length], cabelo: fig.cabelo || CABELOS[(s >>> 5) % CABELOS.length],
      pelo: un(PELOS[tipo] || PELOS.fera), letra: String(comb.name).trim().charAt(0).toUpperCase() || '?', elemento: ELEMENTO.find(([re]) => re.test(comb.name.toLowerCase()))[1] } };
  }
  const figura = (a, mais) => FIGURAS[a.tipo]({ ...a.cores, ...(mais || {}) });

  // Quem não tem desenho (o Mestre inventou algo que nenhuma figura representa)
  // entra como uma ficha redonda, em pé no palco.
  FIGURAS.ficha = (q) => pe(0, 40) + r(-26, -14, 52, 14, N, 5, OURO, 2) + c(0, -66, 54, N) + c(0, -66, 49, OURO) + c(0, -66, 43, q.cor, N, 2)
    + e(-12, -84, 20, 14, claro(q.cor, .35)) + `<text x="0" y="-48" text-anchor="middle" font-family="Cinzel, serif" font-weight="900" font-size="50" fill="#fff"${q.espelho ? ' transform="scale(-1 1)"' : ''}>${esc(q.letra)}</text>`;

  // ── Os cenários ──────────────────────────────────────────────────────
  // Telões pintados, com o chão do palco na frente. `y` é onde a parede (ou o
  // horizonte) encontra o chão; `k`, o tamanho das peças.
  const P = {
    janela: (k) => r(-34, -190, 68, 84, '#8a5a2c', 6, N) + r(-27, -183, 54, 70, '#bfe0f0') + linha('M0 -183V-113M-27 -148H27', '#8a5a2c', 5),
    lareira: () => r(-62, -128, 124, 128, '#b9b3a6', 6, N) + linha('M-62 -96h32M-62 -60h26M30 -104h32M34 -62h28M-20 -128v18', '#928b7c', 3) + p('M-36 0V-66C-30 -88 30 -88 36 -66V0Z', '#4b3a34') + p('M-20 0C-26 -26 -8 -30 -6 -52C10 -40 8 -30 14 -34C22 -20 22 -8 16 0Z', '#f0842e', N, 2) + p('M-8 0C-10 -14 0 -18 2 -28C10 -16 10 -6 6 0Z', '#ffd667', '', 0) + r(-74, -140, 148, 16, '#8a5a2c', 4, N),
    prateleira: () => r(-56, -108, 112, 9, '#8a5a2c', 2, N) + r(-56, -166, 112, 9, '#8a5a2c', 2, N) + rep(5, i => r(-48 + i * 21, -136 + (i % 2) * 6, 13, 28 - (i % 2) * 6, ['#7fa06a', '#b5532a', '#6a8fbd', '#c9a64a', '#a2596c'][i], 4, N, 2) + r(-46 + i * 21, -192 + (i % 3) * 5, 13, 26 - (i % 3) * 5, ['#c9a64a', '#6a8fbd', '#7fa06a', '#a2596c', '#b5532a'][i], 4, N, 2)),
    barril: () => p('M-24 0C-32 -20 -32 -46 -24 -66H24C32 -46 32 -20 24 0Z', '#b07d47') + linha('M-28 -18H28M-28 -48H28', '#6b6f7c', 5) + linha('M-9 -66V0M9 -66V0', '#7a5426', 2),
    estante: () => r(-48, -150, 96, 150, '#8a5a2c', 4, N) + rep(3, l => r(-41, -142 + l * 48, 82, 38, '#6a4320') + rep(7, i => r(-39 + i * 11.5, -138 + l * 48 + (i * 7 + l) % 9, 9, 34 - (i * 7 + l) % 9, ['#a2596c', '#6a8fbd', '#c9a64a', '#5f9a66', '#8a70b8'][(i + l) % 5], 1, N, 1.3))),
    quadro: () => r(-32, -188, 64, 52, OURO, 3, N) + r(-25, -181, 50, 38, '#cfe0e8') + p('M-25 -143L-8 -168L6 -154L14 -162L25 -143Z', '#7fa06a', '', 0),
    coluna: () => r(-17, -232, 34, 222, '#efe8d6', 0, N) + linha('M-6 -226V-14M6 -226V-14', '#cfc5ab', 4) + r(-26, -242, 52, 14, '#e0d6bd', 3, N) + r(-26, -14, 52, 14, '#e0d6bd', 3, N),
    vitral: () => p('M-32 -96V-176C-32 -226 32 -226 32 -176V-96Z', '#6a8fbd') + p('M0 -212V-96M-32 -150H32', 'none', N, 4) + c(0, -164, 15, '#f0c04a', N, 2.5) + p('M-30 -110l14 -18l-14 -14ZM30 -110l-14 -18l14 -14Z', '#a2596c', N, 2),
    velas: () => rep(3, i => r(-22 + i * 17, -28 - (i % 2) * 12, 9, 28 + (i % 2) * 12, '#fbf3df', 2, N, 2) + p(`M${-17.5 + i * 17} ${-44 - (i % 2) * 12}q7 10 0 14q-7 -4 0 -14Z`, '#ffb054', N, 1.5)),
    estandarte: (k, s) => r(-32, -222, 64, 8, OURO, 3, N) + p('M-26 -214H26V-112L0 -90L-26 -112Z', s % 2 ? '#8c2f45' : '#3f6f9a') + p('M0 -186l9 18l20 2l-15 13l5 20l-19 -11l-19 11l5 -20l-15 -13l20 -2Z', OURO, N, 1.8),
    tocha: () => p('M-6 -120L-3 -84H3L6 -120Z', '#8a5a2c') + r(-9, -100, 18, 6, '#6b6f7c', 2, N, 1.8) + p('M-12 -122C-14 -142 0 -146 2 -164C14 -150 16 -134 11 -122Z', '#f0842e', N, 2) + p('M-4 -122C-5 -134 3 -136 3 -146C9 -136 8 -128 5 -122Z', '#ffe28a', '', 0),
    grade: () => p('M-40 0V-108C-40 -152 40 -152 40 -108V0Z', '#4b5062') + linha('M-20 -134V0M0 -141V0M20 -134V0M-40 -58H40M-40 -100H40', '#a6abb8', 5),
    corrente: () => rep(6, i => e(0, -212 + i * 16, i % 2 ? 3 : 6, 9, 'none', '#7a8192', 3.5)) + c(0, -112, 11, 'none', '#7a8192', 4.5),
    visor: () => r(-74, -196, 148, 84, '#c7cbd4', 18, N) + r(-64, -186, 128, 64, '#26304f', 12, N) + rep(9, i => c(-54 + i * 13.5, -178 + (i * 23) % 48, i % 3 ? 1.6 : 2.6, '#fff')) + c(34, -146, 13, '#e0a65c', N, 1.8),
    painel: () => r(-48, -96, 96, 96, '#dfe3ea', 8, N) + r(-38, -86, 76, 34, '#9fd3d0', 5, N, 2) + linha('M-30 -66l12 -8l10 6l14 -10l12 6', '#2f7a78', 3) + rep(4, i => c(-28 + i * 19, -36, 6, ['#d8584a', '#f0c04a', '#7fbf6a', '#6a8fbd'][i], N, 1.8)) + r(-38, -20, 76, 8, '#aeb4c2', 3),
    cristal: () => p('M-26 0L-32 -44L-18 -62L-8 0ZM-10 0L-6 -84L10 -100L20 -80L16 0ZM14 0L26 -48L38 -38L32 0Z', '#a9c8ea') + p('M-6 -84L4 -76L16 0M4 -76L10 -100', 'none', '#fff', 2),
    estalagmite: () => p('M-34 0L-14 -74L0 -30L12 -108L34 0Z', '#a3927e'),
    arvore: (k, s) => r(-10, -92, 20, 92, '#8a5f38', 3, N) + p('M-52 -84C-72 -100 -60 -134 -36 -132C-36 -166 12 -178 24 -150C52 -156 66 -122 48 -104C52 -82 16 -72 0 -82C-14 -70 -42 -70 -52 -84Z', ['#7fae62', '#6a9c58', '#94b964'][s % 3]) + p('M-26 -112q9 -9 18 0M8 -130q9 -9 18 0M8 -100q8 -7 16 0', 'none', '#4f7a44', 3),
    pinheiro: (k, s) => r(-7, -30, 14, 30, '#8a5f38', 2, N) + rep(3, i => p(`M${-46 + i * 9} ${-24 - i * 42}L0 ${-96 - i * 42}L${46 - i * 9} ${-24 - i * 42}Z`, '#6f9c86') + p(`M${-20 + i * 3} ${-64 - i * 42}L0 ${-96 - i * 42}L${20 - i * 3} ${-64 - i * 42}L8 ${-70 - i * 42}L0 ${-60 - i * 42}L-8 ${-70 - i * 42}Z`, '#fff', N, 1.8)),
    arbusto: () => p('M-40 0C-50 -24 -28 -36 -18 -28C-12 -46 16 -46 20 -28C36 -36 50 -18 40 0Z', '#86b06a') + p('M-16 -14q7 -7 14 0M8 -20q7 -7 14 0', 'none', '#5c8a4b', 3),
    predio: (k, s) => { const h = 128 + (s * 37) % 54, cor = ['#efd9b0', '#e3c7b4', '#d9dcc0', '#cfdbe4'][s % 4]; return r(-60, -h, 120, h, cor, 0, N) + p(`M-74 ${-h}L0 ${-h - 58}L74 ${-h}Z`, ['#b5583f', '#6a8fbd', '#8a6a9a'][s % 3]) + linha(`M-60 ${-h + 46}H60M-22 ${-h}V${-h + 46}M22 ${-h}V${-h + 46}`, '#8a5a2c', 5) + r(-42, -h + 58, 30, 34, '#ffe9a8', 2, N) + r(14, -h + 58, 30, 34, '#ffe9a8', 2, N) + r(-15, -48, 30, 48, '#8a5a2c', 3, N) + c(8, -24, 2.5, OURO); },
    duna: () => p('M-190 0C-110 -52 -60 -78 -10 -76C40 -72 100 -20 190 0Z', '#efd092', '#c9a45c', 2.5) + p('M-10 -76C10 -50 0 -20 -30 0', 'none', '#d9b573', 3),
    cacto: () => p('M-11 0V-92C-11 -108 11 -108 11 -92V0Z', '#7fae72') + p('M-11 -40H-30V-66C-30 -76 -42 -76 -42 -66V-28H-11ZM11 -54H26V-80C26 -90 38 -90 38 -80V-42H11Z', '#7fae72') + linha('M0 -88V-6', '#5c8a55', 2.5),
    seca: () => p('M-13 0C-8 -40 -12 -60 -8 -92L-40 -122L-36 -128L-4 -104L-2 -158H6L6 -106L34 -140L40 -135L12 -92C10 -60 14 -36 18 0Z', '#8f8676'),
    taboa: () => rep(5, i => linha(`M${-22 + i * 11} 0Q${-20 + i * 11} -30 ${-26 + i * 13} ${-58 - (i % 2) * 14}`, '#6d8a55', 3.5) + e(-26 + i * 13, -62 - (i % 2) * 14, 4.5, 10, '#8a5a34', N, 1.5)),
    mastro: () => r(-8, -300, 16, 300, '#8a5a2c', 3, N) + p('M-96 -242H96C82 -196 82 -150 98 -112H-98C-82 -150 -82 -196 -96 -242Z', '#fbf3df') + linha('M-96 -242H96M-98 -112H98', '#8a5a2c', 8) + linha('M-40 -236Q-30 -176 -42 -118M40 -236Q30 -176 42 -118', '#ddd0b0', 3),
    monte: (k, s) => p('M-170 0L-70 -118L-30 -76L30 -158L170 0Z', '#b7c3cf', '#8a98a8', 2.5) + p('M30 -158L4 -122L22 -126L34 -112L46 -128L62 -120Z', '#fff', '#8a98a8', 1.8),
    nuvem: () => p('M-46 -196C-60 -196 -58 -218 -42 -216C-36 -236 -4 -236 2 -220C18 -230 40 -216 34 -200C32 -194 26 -194 20 -194Z', '#fff', '', 0),
    sol: () => c(0, -200, 26, '#ffe28a'),
  };
  // parede/céu, chão, risco do chão, e as peças: [o que, posição 0..1 ou passo].
  const CENARIOS = {
    taverna: { alto: '#ecd9b4', risco: '#d9bf90', chao: '#c79a62', veio: '#a97b4a', dentro: 'tabua', pecas: ['prateleira', 'janela', 'lareira', 'janela', 'barril'] },
    casa: { alto: '#f1e6d0', risco: '#dfceae', chao: '#cda574', veio: '#a97b4a', dentro: 'rodape', pecas: ['estante', 'janela', 'quadro', 'janela', 'estante'] },
    templo: { alto: '#e9e4f0', risco: '#d3cbe0', chao: '#d9d2c4', veio: '#b8af9c', dentro: 'pedra', pecas: ['coluna', 'vitral', 'velas', 'vitral', 'coluna'] },
    castelo: { alto: '#dcdfe6', risco: '#bfc4d0', chao: '#c3a9a4', veio: '#a88a84', dentro: 'pedra', pecas: ['estandarte', 'tocha', 'coluna', 'tocha', 'estandarte'] },
    masmorra: { alto: '#c3c6cf', risco: '#a4a8b6', chao: '#a8a39a', veio: '#8a857c', dentro: 'pedra', pecas: ['grade', 'tocha', 'corrente', 'grade', 'tocha'] },
    nave: { alto: '#d6e2ea', risco: '#b3c5d1', chao: '#aebccc', veio: '#8c9bb0', dentro: 'painel', pecas: ['painel', 'visor', 'painel', 'visor', 'painel'] },
    caverna: { alto: '#cbbfb2', risco: '#b3a596', chao: '#b7a48d', veio: '#97856f', dentro: 'rocha', pecas: ['estalagmite', 'cristal', 'tocha', 'cristal', 'estalagmite'] },
    floresta: { alto: '#d8ecf0', chao: '#b5cf8f', veio: '#8fb06c', longe: '#c1d9a8', pecas: ['arvore', 'arbusto', 'arvore', 'arvore', 'arbusto', 'arvore'], ceu: ['sol', 'nuvem'] },
    campo: { alto: '#d8ecf6', chao: '#bcd592', veio: '#96b670', longe: '#cbdfab', pecas: ['arbusto', 'monte', 'arvore', 'arbusto'], ceu: ['sol', 'nuvem', 'nuvem'] },
    rua: { alto: '#dcebf4', chao: '#d3c6ae', veio: '#b0a084', pecas: ['predio', 'predio', 'predio', 'predio', 'predio', 'predio'], ceu: ['nuvem', 'sol'], junto: true },
    neve: { alto: '#dfeaf4', chao: '#f4f7fb', veio: '#c5d3e2', longe: '#e6eef6', pecas: ['pinheiro', 'monte', 'pinheiro', 'pinheiro'], ceu: ['nuvem'] },
    deserto: { alto: '#fbe6c4', chao: '#efcf90', veio: '#d0a861', longe: '#f5dcaa', pecas: ['cacto', 'duna', 'duna', 'cacto'], ceu: ['sol'] },
    pantano: { alto: '#dbe3cc', chao: '#a9b58a', veio: '#7f8f66', longe: '#c3cda9', pecas: ['seca', 'taboa', 'seca', 'taboa', 'seca'], ceu: ['nuvem'] },
    ponte: { alto: '#d8ecf6', chao: '#c79a62', veio: '#a97b4a', longe: '#bfd8e6', pecas: ['monte', 'pinheiro', 'monte', 'pinheiro'], ceu: ['sol', 'nuvem'], cerca: true },
    navio: { alto: '#d8ecf6', chao: '#c79a62', veio: '#a97b4a', longe: '#8fc0dc', pecas: ['', 'mastro', '', 'mastro', ''], ceu: ['sol', 'nuvem', 'nuvem'], cerca: true },
  };
  function telao(cena, W, H, y, k) {
    const q = CENARIOS[cena] || CENARIOS.campo, s = sorteio(cena);
    let o = r(0, 0, W, y, q.alto);
    if (q.dentro === 'tabua') o += rep(Math.ceil(W / (46 * k)), i => r(i * 46 * k, 0, 2.5, y, q.risco)) + r(0, y - 12 * k, W, 12 * k, '#a97b4a');
    if (q.dentro === 'rodape') o += rep(Math.ceil(W / (60 * k)), i => r(i * 60 * k, 0, 20 * k, y, claro(q.alto, .35))) + r(0, y - 34 * k, W, 34 * k, '#c79a62') + r(0, y - 36 * k, W, 4 * k, '#a97b4a');
    if (q.dentro === 'pedra' || q.dentro === 'painel') {
      const h = (q.dentro === 'pedra' ? 34 : 70) * k, w = (q.dentro === 'pedra' ? 78 : 150) * k;
      o += rep(Math.ceil(y / h), l => r(0, y - l * h, W, 2.5, q.risco) + rep(Math.ceil(W / w) + 1, i => r(i * w - (l % 2) * w / 2, y - (l + 1) * h, 2.5, h, q.risco)));
    }
    if (q.dentro === 'rocha') o += p('M0 0' + rep(Math.ceil(W / (70 * k)), i => `L${f1((i * 70 + 24) * k)} ${f1(s(24, 86) * k)}L${f1((i * 70 + 62) * k)} ${f1(s(4, 20) * k)}`) + `L${W} 0Z`, '#a3927e') + rep(Math.ceil(W / (150 * k)), i => linha(`M${f1(i * 150 * k + 30)} ${f1(y * s(.4, .7))}l${f1(26 * k)} ${f1(-12 * k)}l${f1(20 * k)} ${f1(8 * k)}`, q.risco, 3));
    (q.ceu || []).forEach((n, i) => { o += g(W * [.8, .32, .58][i], Math.min(y, 300 * k) + 6 * k, k, P[n]()); });
    if (q.longe) o += p(`M0 ${f1(y)}V${f1(y - 46 * k)}` + (cena === 'navio' ? `H${W}` : `C${W * .2} ${f1(y - 92 * k)} ${W * .3} ${f1(y - 20 * k)} ${W * .5} ${f1(y - 52 * k)}S${W * .8} ${f1(y - 84 * k)} ${W} ${f1(y - 34 * k)}`) + `V${f1(y)}Z`, q.longe, '', 0);
    const n = Math.max(3, Math.min(q.pecas.length, Math.round(W / ((q.junto ? 118 : 200) * k))));
    const lista = q.pecas.slice(0, n), extra = q.junto ? Math.max(0, Math.ceil(W / (118 * k)) - n) : 0;
    const todas = [...lista, ...Array(extra).fill(q.pecas[0])];
    todas.forEach((nome, i) => { if (nome) o += g(W * (i + .5) / todas.length, y + 2, k, P[nome](k, i)); });
    o += r(0, y, W, H - y, q.chao) + r(0, y - 1.5, W, 3, N);
    const chao = H - y;
    if (/tabua|rodape/.test(q.dentro) || q.cerca) o += rep(9, i => linha(`M${f1(W * (i + 1) / 10)} ${f1(y)}L${f1(W * .5 + (W * (i + 1) / 10 - W * .5) * 1.5)} ${H}`, q.veio, 2)) + linha(`M0 ${f1(y + chao * .3)}H${W}`, q.veio, 1.5);
    else if (q.dentro) o += linha(`M0 ${f1(y + chao * .28)}H${W}M0 ${f1(y + chao * .62)}H${W}`, q.veio, 2) + rep(9, i => linha(`M${f1(W * (i + 1) / 10)} ${f1(y)}L${f1(W * .5 + (W * (i + 1) / 10 - W * .5) * 1.5)} ${H}`, q.veio, 2));
    else o += rep(Math.round(W / 60), () => { const x = s(0, W), a = y + s(.1, .9) * chao; return linha(`M${f1(x)} ${f1(a)}q${f1(6 * k)} ${f1(-7 * k)} ${f1(12 * k)} 0`, q.veio, 2.5); });
    if (q.cerca) o += rep(Math.ceil(W / (64 * k)) + 1, i => r(i * 64 * k - 4 * k, y - 42 * k, 8 * k, 44 * k, '#a97b4a', 2, N, 2)) + r(0, y - 46 * k, W, 8 * k, '#8a5a2c', 0, N, 2);
    return o;
  }

  // ── O palco ──────────────────────────────────────────────────────────
  const svg = (W, H, dentro, classe = '') => `<svg class="cn-tela ${classe}" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" aria-hidden="true">${dentro}</svg>`;
  function sanefa(m) {           // a franja de cima, por cima dos panos
    const h = m.cel ? 12 : 22, n = Math.max(5, Math.round(m.W / (m.cel ? 46 : 92))), w = m.W / n;
    return svg(m.W, h * 2 + 12, rep(n, i => p(`M${f1(i * w)} ${h - 2}q${f1(w / 2)} ${h + 8} ${f1(w)} 0Z`, i % 2 ? '#7a2539' : '#8c2f45', N, 2) + linha(`M${f1(i * w + 4)} ${h + 1}q${f1(w / 2 - 4)} ${h + 1} ${f1(w - 8)} 0`, OURO, 2.5)) + r(0, 0, m.W, h, '#8c2f45', 0, N, 2));
  }
  function pano(m, lado) {
    const w = Math.round(m.W / 2) + 2, sobra = m.cel ? 11 : Math.round(m.W * .036), n = m.cel ? 5 : 11;
    const s = r(0, 0, w, m.H, '#8c2f45', 0, N) + rep(n - 1, i => r(w * (i + 1) / n - 3, 0, 6, m.H, '#6b1f33')) + r(0, m.H * .8, w, 7, OURO);
    return `<div class="cn-pano" style="${lado}:0;width:${w}px;transform:translateX(${(w - sobra) * (lado === 'left' ? -1 : 1)}px)">${svg(w, m.H, s)}</div>`;
  }
  const cortinas = (m) => pano(m, 'left') + pano(m, 'right') + sanefa(m);
  const faixa = (titulo, sub, antes = '') => `<div class="cn-faixa">${antes}<span><b>${esc(titulo)}</b><small>${esc(sub)}</small></span></div>`;
  const DADO = '<svg class="cn-dado" viewBox="0 0 48 48" aria-hidden="true"><path d="M24 2L43 13V35L24 46L5 35V13Z" fill="#c9a64a" stroke="#fff7e0" stroke-width="2.5" stroke-linejoin="round"/><path d="M24 2L12 31H36ZM5 13L12 31L24 46L36 31L43 13" fill="none" stroke="#8a6a14" stroke-width="1.5"/><text x="24" y="29" text-anchor="middle" font-family="Cinzel, serif" font-weight="900" font-size="14" fill="#2b3042">20</text></svg>';
  const FLECHA = p('M-46 0H22', 'none', N, 6) + linha('M-46 0H22', MADEIRA, 3) + p('M20 -8L42 0L20 8Z', ACO, N, 2.2) + p('M-46 0l-12 -8h12l8 8l-8 8h-12Z', '#a9d0a6', N, 1.8);

  // Um combatente no palco: os pés em (x, y), do tamanho `t`, virado para o
  // outro lado. O movimento (`classe`) corre no grupo de dentro, já virado.
  function poe(a, x, y, t, vira, classe = '', atraso = 0, mais) {
    return `<g transform="translate(${f1(x)} ${f1(y)}) scale(${f1(t * 100) / 100 * (vira ? -1 : 1)} ${f1(t * 100) / 100})" data-quem="${esc(a.nome)}" data-tipo="${a.tipo}"><g class="${classe}" style="animation-delay:${atraso}s">${figura(a, { ...(mais || {}), espelho: vira })}</g></g>`;
  }
  // As medidas do quadro: o chão fica logo acima da faixa do título.
  function medidas(W, H) {
    const cel = W < 640, baixo = H < 300;
    const f = baixo ? 54 : cel ? 72 : 82, chao = H - f - (baixo ? 12 : cel ? 18 : 30);
    const topo = (cel ? 26 : 46), k = Math.min(cel ? 1 : 1.35, (chao - topo) / (cel ? 236 : 250));
    return { W, H, cel, baixo, f, chao, topo, k, horizonte: chao - (cel ? 30 : 44) * Math.max(.6, k) };
  }
  // O tamanho com que `a` cabe em `alt` de altura e `larg` de largura.
  const cabe = (a, alt, larg, teto = 9) => Math.min(teto, alt / a.m.alt, larg / (a.m.larg * 1.5)) ;

  // Um lado do palco: até seis, em duas fileiras quando não cabem numa.
  function turma(m, lista, x0, x1, vira) {
    const alt = (m.chao - m.topo) * (m.cel ? .5 : .74), larg = x1 - x0, duas = lista.length > (m.cel ? 1 : 3);
    const peso = (l) => l.reduce((t, a) => t + a.m.larg * a.m.t * 1.35, 0);
    const tras = duas ? lista.filter((_, i) => i % 2) : [], frente = duas ? lista.filter((_, i) => !(i % 2)) : lista;
    const t = Math.min(alt / 150, larg / Math.max(peso(tras), peso(frente), 1) * (m.cel ? 1.25 : 1.1), m.cel ? 1.25 : 1.75);
    let i = 0;
    const linhaDe = (l, y, desvio) => l.map((a, j) => {
      const x = x0 + larg * (j + .5 + desvio) / (l.length + Math.abs(desvio));
      const s = Math.min(t * a.m.t, (y - m.topo) / a.m.alt);
      return poe(a, vira ? x0 + x1 - x : x, y, s, vira, 'cn-vem', .5 + .09 * i++);
    }).join('');
    return (duas ? linhaDe(tras, m.chao - 34 * t, .25) : '') + linhaDe(frente, m.chao, duas ? -.25 : 0);
  }
  // Gente cai de costas; bicho e monstro desabam no lugar.
  const cair = (a) => (a.m.larg > 66 && a.tipo !== 'capitao' || /goblin|bruto|fantasma/.test(a.tipo) ? 'cn-desaba' : 'cn-tomba');
  const NOVE = (R, q) => 'M' + rep(18, i => `${i ? 'L' : ''}${f1((i % 2 ? q : R) * Math.cos(i * Math.PI / 9))} ${f1((i % 2 ? q : R) * Math.sin(i * Math.PI / 9))}`) + 'Z';
  function raios(m, x, y, fundo, cor) {
    const L = m.W + m.H;
    return r(0, 0, m.W, m.H, fundo) + rep(16, i => { const a = i * Math.PI / 8, b = a + Math.PI / 16; return p(`M${f1(x)} ${f1(y)}L${f1(x + L * Math.cos(a))} ${f1(y + L * Math.sin(a))}L${f1(x + L * Math.cos(b))} ${f1(y + L * Math.sin(b))}Z`, cor, '', 0); });
  }
  const DE_LONGE = /\barco|\bbesta|\bfunda|dardo|arremess|zarabatana|pistola|revolver|rifle|carabina|espingarda|laser|blaster|\barma de fogo/;
  const MAGICO = /raio|rajada|magi|arcan|chama sagrada|cajado de/;
  const sem = (t) => String(t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

  // O golpe visto de perto: quem bate, quem apanha e o choque entre os dois.
  // O grupo fica sempre à esquerda, bata ou apanhe.
  function golpeDePerto(m, quem, alvo, arma, { cai } = {}) {
    const [esq, dir] = quem.grupo || !alvo.grupo ? [quem, alvo] : [alvo, quem];
    const y = m.H - m.f + (m.cel ? 6 : 26), alt = (y - m.topo * .5) * .94;
    const w = sem(arma), longe = DE_LONGE.test(w) || (!w && quem.tipo === 'arqueiro'), magia = !longe && MAGICO.test(w);
    const deita = cai && cair(alvo) === 'cn-tomba', cl = m.cel && cai;
    const xe = m.W * (m.cel ? .24 : longe || magia ? .25 : .33), xd = m.W * (cl ? (deita ? .56 : .68) : m.cel ? .76 : longe || magia ? .74 : .66);
    const te = cabe(esq, alt, m.W * (m.cel ? .46 : .3), m.cel ? 2.1 : 3), td = cabe(dir, cl && deita ? m.W * .4 : alt, m.W * (cl ? .4 : m.cel ? .46 : .3), m.cel ? 2.1 : 3);
    const quemEsq = quem === esq, ta = quemEsq ? td : te, tq = quemEsq ? te : td;
    const ax = (quemEsq ? xd : xe) + (quemEsq ? -1 : 1) * alvo.m.peito[0] * ta, ay = y + alvo.m.peito[1] * ta;
    const ox = (quemEsq ? xe : xd) + (quemEsq ? 1 : -1) * quem.m.mao[0] * tq, oy = y + quem.m.mao[1] * tq;
    const bate = longe || magia ? 'cn-vem' : 'cn-bote', sofre = cai ? cair(alvo) : 'cn-treme';
    const k = Math.min(m.cel ? .62 : 1, m.H / 460), ang = Math.atan2(ay - oy, ax - ox) * 180 / Math.PI;
    let o = svg(m.W, m.H, raios(m, ax, ay, '#fbeec6', '#f3d58c'))
      + svg(m.W, m.H, poe(alvo, quemEsq ? xd : xe, y, ta, quemEsq, sofre) + poe(quem, quemEsq ? xe : xd, y, tq, !quemEsq, bate, 0, { soltou: longe }));
    const em = (x, a, classe, corpo, est = '') => `<div class="cn-ponto" style="left:${f1(x)}px;top:${f1(a)}px"><div class="${classe}" style="${est}"><svg class="cn-solto" width="1" height="1" aria-hidden="true">${corpo}</svg></div></div>`;
    if (!longe && !magia) o += em(ax, ay, 'cn-corte', `<g transform="scale(${f1(k * 14) / 10 * (quemEsq ? 1 : -1)} ${f1(k * 14) / 10})">${p('M-96 -92C20 -88 92 -20 88 92C70 4 0 -58 -96 -92Z', '#fff', N, 3)}</g>`);
    o += em(ax, ay, cai ? 'cn-estala cn-apaga' : 'cn-estala', `<g transform="scale(${f1(k * 100) / 100})">${p(NOVE(92, 50), '#f0842e', N, 3)}${p(NOVE(62, 34), '#fff3c4')}</g>`);
    if (longe && !cai) o += em(ax, ay, 'cn-voa', `<g transform="rotate(${f1(ang)}) translate(${f1(-30 * k)} 0) scale(${m.cel ? 1 : f1(1.8 * Math.max(.45, k))})">${FLECHA}</g>`, `--dx:${f1(ox - ax)}px;--dy:${f1(oy - ay)}px`);
    if (longe && cai) o += em(ax, ay, 'cn-voa cn-apaga', `<g transform="rotate(${f1(ang)}) scale(${m.cel ? 1 : f1(1.8 * Math.max(.45, k))})">${FLECHA}</g>`, `--dx:${f1(ox - ax)}px;--dy:${f1(oy - ay)}px`);
    if (magia) o += em(ax, ay, cai ? 'cn-voa cn-apaga' : 'cn-voa', c(0, 0, 40 * k, '#8a74c0', '', 0) + c(0, 0, 26 * k, '#fff', '#8a74c0', 4), `--dx:${f1(ox - ax)}px;--dy:${f1(oy - ay)}px`);
    return { html: o, ax, ay, fora: quemEsq ? 1 : -1 };
  }

    const lista = (n) => (n.length < 2 ? n.join('') : `${n.slice(0, -1).join(', ')} e ${n[n.length - 1]}`);
  const MONTAR = {
    abertura(q, m) {
      const meio = m.W / 2, vao = m.cel ? 6 : m.W * .035, bor = m.cel ? 26 : m.W * .06;
      return svg(m.W, m.H, telao(q.cena, m.W, m.H, m.horizonte, m.k) + turma(m, q.grupo.slice(0, 6), bor, meio - vao, false) + turma(m, q.inimigos.slice(0, 6), meio + vao, m.W - bor, true))
        + cortinas(m) + faixa('A luta começa', q.primeiro ? `${q.primeiro} é quem age primeiro` : lista(q.inimigos.slice(0, 3).map(a => a.nome)));
    },
    critico(q, m) {
      const o = golpeDePerto(m, q.quem, q.alvo, q.arma);
      // O número fica ao lado de quem apanha; no celular, no alto, entre os dois.
      const nx = m.cel ? m.W / 2 : o.ax + o.fora * 190 * Math.min(1, m.H / 460), ny = m.cel ? 48 : o.ay - 96 * Math.min(1, m.H / 460);
      const num = q.dano ? `<b class="cn-numero" style="left:${f1(nx)}px;top:${f1(ny)}px">-${q.dano}</b>` : '';
      return o.html + num + faixa('Acerto crítico!', `${q.quem.nome} acerta ${q.alvo.nome} em cheio${q.dano ? `: ${q.dano} de dano` : ''}`, DADO);
    },
    chefe(q, m) {
      const a = q.chefe, fala = q.fala, x = m.W * (fala ? (m.cel ? .3 : .36) : .5);
      const t = cabe(a, (m.chao - m.topo) * .98, m.W * (m.cel ? .5 : .36), m.cel ? 1.7 : 2.4), larg = Math.max(66, a.m.larg) * t;
      const lado = q.outros.slice(0, 2), tl = t * .68;
      const luz = p(`M${f1(x - larg * .4)} 0H${f1(x + larg * .4)}L${f1(x + larg)} ${f1(m.chao + 4)}H${f1(x - larg)}Z`, 'rgba(255,240,170,.42)', '', 0) + e(x, m.chao + 3, larg, 13 * t, 'rgba(255,236,150,.8)');
      const xs = m.cel ? (fala ? [.62, .86] : [.14, .86]) : (fala ? [.13, .58] : [.24, .76]);
      return svg(m.W, m.H, telao(q.cena, m.W, m.H, m.horizonte, m.k) + r(0, 0, m.W, m.H, 'rgba(43,48,66,.58)')) + svg(m.W, m.H, luz, 'cn-acende')
        + svg(m.W, m.H, lado.map((b, i) => { const cx = m.W * xs[i]; return poe(b, cx, m.chao - 6, Math.min(tl * b.m.t, cabe(b, 999, m.W * .22)), cx > x, 'cn-vem', .5 + .06 * i); }).join('') + poe(a, x, m.chao, t, !fala, 'cn-cai', .5))
        + (fala ? `<div class="cn-fala" style="left:${f1(m.cel ? m.W * .5 : m.W * .55)}px;top:${f1(m.topo + (m.cel ? 8 : 26))}px;max-width:${f1(m.cel ? m.W * .45 : Math.min(420, m.W * .36))}px">${esc(fala)}</div>` : '')
        + cortinas(m) + faixa(a.nome, q.chegou ? 'entra na luta' : lado.length ? 'comanda os inimigos' : 'é quem o grupo enfrenta');
    },
    queda(q, m) {
      const a = q.quem, t = Math.min(cabe(a, (m.chao - m.topo) * .92, m.W * (m.cel ? .5 : .34), m.cel ? 1.6 : 2.3), m.W * .5 / a.m.alt), x = m.W * (m.cel ? (q.autor ? .62 : .78) : q.autor ? .46 : .58);
      const b = q.autor, tb = b && cabe(b, (m.chao - m.topo) * .92, m.W * .4, m.cel ? 1.5 : 2.2);
      return svg(m.W, m.H, telao(q.cena, m.W, m.H, m.horizonte, m.k) + r(0, 0, m.W, m.H, 'rgba(43,48,66,.66)')
          + p(`M${f1(x - 106 * t)} 0H${f1(x - 34 * t)}L${f1(x + 50 * t)} ${f1(m.chao + 4)}H${f1(x - 190 * t)}Z`, 'rgba(200,224,255,.3)', '', 0) + e(x - 70 * t, m.chao + 3, 120 * t, 13 * t, 'rgba(214,232,255,.6)'))
        + (b ? svg(m.W, m.H, poe(b, m.W * (m.cel ? .82 : .76), m.chao - 8, tb, true, 'cn-vem', .1), 'cn-sombra') : '')
        + svg(m.W, m.H, poe(a, x, m.chao, t, false, cair(a)))
        + cortinas(m) + faixa(q.morreu ? `${a.nome} morreu` : `${a.nome} caiu!`, q.morreu ? 'O grupo perde um dos seus' : 'Sem vida: ainda dá tempo de salvar');
    },
    final(q, m) {
      if (q.autor) return golpeDePerto(m, q.autor, q.quem, q.arma, { cai: true }).html + faixa('Golpe final!', `${q.autor.nome} derruba ${q.quem.nome}`);
      const t = cabe(q.quem, (m.chao - m.topo) * .95, m.W * .5, m.cel ? 1.7 : 2.4);
      return svg(m.W, m.H, raios(m, m.W / 2, m.H * .45, '#fbeec6', '#f3d58c') + poe(q.quem, m.W / 2 - (cair(q.quem) === 'cn-tomba' ? 70 * t : 0), m.chao, Math.min(t, m.W * .8 / q.quem.m.alt), true, cair(q.quem))) + faixa('Golpe final!', `${q.quem.nome} cai, e a luta acaba`);
    },
  };
  const DURA = { abertura: 3400, critico: 2600, chefe: 3600, queda: 3200, final: 3000 };
  const ROTULO = { abertura: 'A luta começa', critico: 'Acerto crítico', chefe: 'A entrada do chefe', queda: 'Um herói cai', final: 'O golpe final' };

  // ── Qual cena, se alguma ─────────────────────────────────────────────
  const GUARDADA = 'rpg_cenas';
  const ESCOLHAS = [
    { id: 'todas', label: 'Todas', desc: 'Abertura, chefe, acerto crítico, herói que cai e golpe final' },
    { id: 'essenciais', label: 'Só abertura e chefe', desc: 'Os golpes ficam só no mapa' },
    { id: 'nenhuma', label: 'Nenhuma', desc: 'A luta inteira no mapa' },
  ];
  function escolha() {
    try { const v = localStorage.getItem(GUARDADA); return ESCOLHAS.some(x => x.id === v) ? v : 'todas'; } catch (_) { return 'todas'; }
  }
  function guardar(id) {
    try { localStorage.setItem(GUARDADA, id); } catch (_) { /* sem armazenamento, vale o padrão */ }
    document.querySelectorAll('.settings-cena-option').forEach(el => el.classList.toggle('active', el.dataset.cena === id));
  }

  /*
   * A cena deste desenho da tela, ou null. Uma só, a mais importante:
   *   snap       o combate como está; entrando: a tela acabou de abrir
   *   antes      { nome: { hp, fora } } do desenho anterior; agora: o deste
   *   eventos    o que o diário ganhou desde então
   *   doGrupo    (combatente) => é do lado do grupo?
   */
  function escolher({ snap, entrando, antes, agora, eventos, doGrupo }) {
    const quais = escolha();
    if (quais === 'nenhuma') return null;
    const todos = snap.combatants || [], por = (n) => todos.find(x => x.name === n);
    const at = (x) => x && ator(x, doGrupo(x)), cena = (snap.campo || {}).cena || 'campo';
    const deIni = (l) => (snap.order || []).map(por).filter(Boolean).concat(l).filter((x, i, v) => v.indexOf(x) === i && l.includes(x));
    const chefe = todos.find(x => x.chefe && !(agora[x.name] || {}).fora);
    const comChefe = (chegou) => ({ tipo: 'chefe', cena, chegou, chefe: at(chefe), fala: chefe.fala || '',
      outros: todos.filter(x => x !== chefe && !doGrupo(x) && x.lado === 'inimigo' && !(agora[x.name] || {}).fora).map(at) });
    if (entrando) {
      const maus = deIni(todos.filter(x => x.lado === 'inimigo' && !(agora[x.name] || {}).fora)), nossos = deIni(todos.filter(x => doGrupo(x) && !(agora[x.name] || {}).fora));
      if (!maus.length || !nossos.length || (snap.round || 1) > 1 || (eventos || []).some(ev => /^attack|ability/.test(ev.type))) return null;   // voltou no meio da luta
      if (chefe) return comChefe(false);
      return { tipo: 'abertura', cena, grupo: nossos.map(at), inimigos: maus.map(at), primeiro: (snap.order || [])[0] || '' };
    }
    if (!antes) return null;
    const evs = (eventos || []).filter(Boolean);
    const caiu = (x) => antes[x.name] && !antes[x.name].fora && agora[x.name] && agora[x.name].fora && agora[x.name].hp <= 0;
    const golpeEm = (n) => [...evs].reverse().find(v => v.target === n && v.actor && v.actor !== n && por(v.actor) && /^(attack_hit|attack_crit|ability|item_attack|area_dano)$/.test(v.type));
    if (quais === 'todas') {
      if (!snap.is_active && (snap.result || {}).outcome === 'vitoria') {
        const mortos = todos.filter(x => !doGrupo(x) && caiu(x));
        if (mortos.length) {
          const x = mortos.find(v => v.chefe) || mortos[mortos.length - 1], v = golpeEm(x.name), autor = v && por(v.actor);
          return { tipo: 'final', cena, quem: at(x), autor: autor && doGrupo(autor) ? at(autor) : null, arma: v ? (v.weapon || v.ability || v.item || '') : '' };
        }
      }
      const heroi = todos.find(x => x.is_party && caiu(x));
      if (heroi) {
        const v = golpeEm(heroi.name), autor = v && por(v.actor);
        return { tipo: 'queda', cena, quem: at(heroi), autor: autor && !doGrupo(autor) ? at(autor) : null, morreu: /mort/.test(sem(heroi.status)) };
      }
    }
    if (chefe && !antes[chefe.name]) return comChefe(true);
    if (quais === 'todas') {
      const v = [...evs].reverse().find(x => x.type === 'attack_crit' && por(x.actor) && por(x.target) && x.actor !== x.target);
      if (v) return { tipo: 'critico', cena, quem: at(por(v.actor)), alvo: at(por(v.target)), arma: v.weapon || '', dano: Number(v.dmg) || 0 };
    }
    return null;
  }

  // ── Pôr em cena ──────────────────────────────────────────────────────
  let _no = null, _timer = null, _fim = null;
  function onde(campo) {
    const frame = document.getElementById('cbt-frame').getBoundingClientRect(), b = campo.getBoundingClientRect();
    const barra = document.querySelector('.cbt-action-panel'), fixa = barra && getComputedStyle(barra).position === 'fixed' ? barra.getBoundingClientRect().top : innerHeight;
    const topo = document.querySelector('.cbt-header').getBoundingClientRect().bottom;
    const [x, y, l, a] = b.height > 160 && b.width > 200 ? [b.left, b.top, b.width, b.height] : [frame.left, topo, frame.width, innerHeight - topo];
    const t = Math.max(0, y), pe_ = Math.min(y + a, fixa, innerHeight);
    return { x: Math.max(0, x), y: t, W: Math.round(Math.min(l, innerWidth)), H: Math.round(pe_ - t) };
  }

  // Devolve quanto a cena dura, ou 0 se não há onde pô-la. `aoFim` é chamado uma
  // vez, quando ela acaba ou é pulada.
  function tocar(cena, campo, aoFim) {
    fechar();
    const quadro = document.getElementById('combat-overlay');
    if (!cena || !campo || !quadro) return 0;
    const q = onde(campo);
    if (q.H < 170 || q.W < 240) return 0;
    const m = medidas(q.W, q.H), no = document.createElement('div');
    no.className = `cn-cena cn-${cena.tipo}${m.cel ? ' cn-cel' : ''}${m.baixo ? ' cn-baixo' : ''}`;
    no.dataset.cena = cena.tipo;
    no.style.cssText = `left:${q.x}px;top:${q.y}px;width:${q.W}px;height:${q.H}px;--cn-faixa:${m.f}px;border-radius:${getComputedStyle(campo).borderRadius}`;
    no.innerHTML = `<div class="cn-quadro" role="img" aria-label="${ROTULO[cena.tipo]}">${MONTAR[cena.tipo](cena, m)}</div><button type="button" class="cn-pular">Pular</button>`;
    no.addEventListener('click', acabar);
    quadro.appendChild(no);
    _no = no; _fim = aoFim;
    addEventListener('resize', acabar);
    _timer = setTimeout(acabar, DURA[cena.tipo]);
    return DURA[cena.tipo];
  }
  function fechar() {
    clearTimeout(_timer);
    removeEventListener('resize', acabar);
    _fim = null;
    if (!_no) return;
    const no = _no;
    _no = null;
    no.classList.add('cn-saindo');
    setTimeout(() => no.remove(), 260);
  }
  function acabar() {
    const fn = _fim;
    fechar();
    if (fn) fn();
  }
  const aberta = () => !!_no;
  // Esc pula a cena, sem chegar à tela de combate por baixo.
  document.addEventListener('keydown', (ev) => { if (_no && ev.key === 'Escape') { ev.preventDefault(); ev.stopImmediatePropagation(); acabar(); } }, true);

  return { escolher, tocar, fechar, acabar, aberta, escolha, guardar, ESCOLHAS, TIPOS: Object.keys(FIGURAS), CENARIOS: Object.keys(CENARIOS), ator, _montar: (cena, W, H) => MONTAR[cena.tipo](cena, medidas(W, H)), _figura: figura };
})();
