// ═══════════════════════════════════════════════════════════════════
//  campo.js: o mapa do campo de batalha
//
//  O motor (rpg/campo.py) diz quais lugares existem, o que se liga a quê, o
//  chão de cada um. Aqui só se decide onde cada coisa fica na mesa e como ela
//  é desenhada. Nenhuma regra mora neste arquivo.
//
//    Campo.dispor(campo, W, H, emPe)  → retângulos, passagens e vagas
//    Campo.cenario(campo, d)          → o SVG do cenário
// ═══════════════════════════════════════════════════════════════════
window.Campo = (() => {
  'use strict';
  const N = '#2b3042', MARROM = '#6d4a28', SOMBRA = 'rgba(43,48,66,.15)';
  const f1 = (v) => Math.round(v * 10) / 10;

  // Sorteio com semente: o mesmo lugar sai igual a cada desenho.
  function sorteio(texto) {
    let h = 2166136261;
    for (const c of String(texto)) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
    return (a, b) => {
      h = Math.imul(h ^ (h >>> 15), 2246822507) + 0x9e3779b9 | 0;
      const t = ((h ^ (h >>> 13)) >>> 0) / 4294967296;
      return a + t * (b - a);
    };
  }

  // ── Traço ────────────────────────────────────────────────────────────
  const ret = (x, y, w, h, fill, rx = 0, st = '', sw = 0) => `<rect x="${f1(x)}" y="${f1(y)}" width="${f1(Math.max(0, w))}" height="${f1(Math.max(0, h))}" rx="${rx}" fill="${fill}"${st ? ` stroke="${st}" stroke-width="${sw}"` : ''}/>`;
  const bola = (x, y, r, fill, st = '', sw = 0) => `<circle cx="${f1(x)}" cy="${f1(y)}" r="${f1(r)}" fill="${fill}"${st ? ` stroke="${st}" stroke-width="${sw}"` : ''}/>`;
  const oval = (x, y, a, b, fill) => `<ellipse cx="${f1(x)}" cy="${f1(y)}" rx="${f1(a)}" ry="${f1(b)}" fill="${fill}"/>`;
  const risco = (d, st, sw = 2, fill = 'none') => `<path d="${d}" fill="${fill}"${st ? ` stroke="${st}" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round"` : ''}/>`;
  const em = (x, y, s, corpo, giro = 0) => `<g transform="translate(${f1(x)} ${f1(y)}) scale(${f1(s * 100) / 100}) rotate(${giro})">${corpo}</g>`;
  const roda = (n, fn) => Array.from({ length: n }, (_, k) => fn(k * 2 * Math.PI / n, k)).join('');

  // ── O chão ───────────────────────────────────────────────────────────
  function tabuas(r, q, base = '#ead7b0', linha = '#d4bb8a', passo = 20) {
    let s = ret(r.x, r.y, r.w, r.h, base), d = '';
    for (let y = r.y; y < r.y + r.h - 2; y += passo) {
      if (y > r.y) d += `M${f1(r.x)} ${f1(y)}h${f1(r.w)}`;
      for (let x = r.x + q(20, 90); x < r.x + r.w - 8; x += q(70, 130)) d += `M${f1(x)} ${f1(y + 1)}V${f1(Math.min(y + passo, r.y + r.h) - 1)}`;
    }
    return s + risco(d, linha, 1.5);
  }
  function lajotas(r, a, b, passo) {
    let s = ret(r.x, r.y, r.w, r.h, a), d = '';
    for (let i = 0; i * passo < r.w; i++) for (let j = 0; j * passo < r.h; j++) {
      if ((i + j) % 2) d += `M${f1(r.x + i * passo)} ${f1(r.y + j * passo)}h${f1(Math.min(passo, r.w - i * passo))}v${f1(Math.min(passo, r.h - j * passo))}h${f1(-Math.min(passo, r.w - i * passo))}z`;
    }
    return s + risco(d, '', 0, b);
  }
  function manchas(r, q, cor, cada, a = 9, b = 16) {
    let s = '';
    for (let n = Math.min(150, Math.round(r.w * r.h / cada)); n > 0; n--) s += oval(q(r.x + b, r.x + r.w - b), q(r.y + b * .7, r.y + r.h - b * .7), q(a, b), q(a * .6, b * .6), cor);
    return s;
  }
  function tufos(r, q, cor, cada) {
    let d = '';
    for (let n = Math.min(140, Math.round(r.w * r.h / cada)); n > 0; n--) d += `M${f1(q(r.x + 6, r.x + r.w - 12))} ${f1(q(r.y + 10, r.y + r.h - 6))}l3 -7l3 7`;
    return risco(d, cor, 2);
  }
  function ondas(r, q, cada, cor = 'rgba(255,255,255,.75)') {
    let d = '';
    for (let n = Math.max(2, Math.min(70, Math.round(r.w * r.h / cada))); n > 0; n--) d += `M${f1(q(r.x + 4, r.x + r.w - 32))} ${f1(q(r.y + 10, r.y + r.h - 6))}q7 -6 14 0t14 0`;
    return `<g class="cen-ondas">${risco(d, cor, 2.5)}</g>`;
  }
  const base = (r, cor, rx = 0, st = '', sw = 0) => ret(r.x, r.y, r.w, r.h, cor, rx, st, sw);
  const CHAO = {
    madeira: (r, q, alto) => (alto ? tabuas(r, q, '#f4e6c6', '#e0cb9c', 16) : tabuas(r, q)),
    lajota:  (r, q, alto, p) => lajotas(r, '#e6e8e2', '#d6dad2', p ? 16 : 22),
    pedra:   (r, q, alto) => base(r, alto ? '#d9dde4' : '#e2e2df', 4) + manchas(r, q, alto ? '#c9ced8' : '#d3d4d2', 1500, 8, 14),
    terra:   (r, q) => base(r, '#e8d9b4', 18) + manchas(r, q, '#d5c39a', 3600, 4, 7),
    grama:   (r, q) => base(r, '#e4ecce', 18) + tufos(r, q, '#b7c796', 2600),
    mata:    (r, q) => base(r, '#c3d6a6', 18) + tufos(r, q, '#93ad74', 1700),
    agua:    (r, q) => ret(r.x - 5, r.y - 5, r.w + 10, r.h + 10, '#c9b98d', 24) + base(r, '#a9d0dc', 20) + ondas(r, q, 2600),
    neve:    (r, q) => base(r, '#f7fafc', 18) + manchas(r, q, '#e3ebf1', 3200, 8, 18),
    areia:   (r, q) => base(r, '#f0dfb2', 18) + ondas(r, q, 4200, '#dcc68e'),
    telhado: (r) => {
      let d = '';
      for (let y = r.y, i = 0; y < r.y + r.h; y += 13, i++) for (let x = r.x + (i % 2 ? 0 : 11); x < r.x + r.w - 10; x += 22) d += `M${f1(x)} ${f1(y)}v9a5 5 0 0 0 11 0`;
      return base(r, '#cf8a66', 3, '#7d4630', 3) + risco(d, '#a9643f', 1.8);
    },
    metal:   (r, q, alto) => {
      let d = '';
      for (let x = r.x + 46; x < r.x + r.w - 6; x += 46) d += `M${f1(x)} ${f1(r.y)}v${f1(r.h)}`;
      for (let y = r.y + 46; y < r.y + r.h - 6; y += 46) d += `M${f1(r.x)} ${f1(y)}h${f1(r.w)}`;
      return base(r, alto ? '#eef1f5' : '#dbe0e8', 3) + risco(d, '#bcc4d0', 1.6);
    },
  };
  const FUNDO = {
    grama:   (r, q) => base(r, '#d3dfb8') + tufos(r, q, '#b0c18d', 3600),
    rua:     (r, q) => base(r, '#dcd8cc') + manchas(r, q, '#cfcabc', 3200),
    calcada: (r, q) => base(r, '#d8d3c4') + manchas(r, q, '#c8c2b1', 2600),
    rocha:   (r, q) => base(r, '#a39a8c') + manchas(r, q, '#958b7c', 2600, 10, 22),
    mar:     (r, q) => base(r, '#8fc0d2') + ondas(r, q, 4800),
    neve:    (r, q) => base(r, '#e6eef4') + manchas(r, q, '#d8e3ec', 4200, 10, 24),
    areia:   (r, q) => base(r, '#e6d3a0') + ondas(r, q, 7000, '#d6bf86'),
    espaco:  (r, q) => {
      let s = base(r, '#2a3150');
      for (let n = 0; n < 60; n++) s += bola(q(r.x, r.x + r.w), q(r.y, r.y + r.h), q(.7, 2), '#dfe6ff');
      return s;
    },
  };
  const PAREDE = { taverna: '#7b6243', casa: '#7b6243', navio: '#86603a', nave: '#5d6678', templo: '#9a94a6', masmorra: '#6f6b74', caverna: '#776d60' };

  // A árvore da beira da mata.
  const arvore = (x, y, s, cor = '#7fa86b') => em(x, y, s, bola(5, 9, 27, 'rgba(43,48,66,.13)') + roda(5, a => bola(18 * Math.cos(a), 18 * Math.sin(a), 16, cor)) + bola(0, 0, 19, cor) + bola(-6, -7, 10, 'rgba(255,255,255,.18)') + risco('M-14 6a5 5 0 0 1 9 3M8 -12a5 5 0 0 1 8 5M4 12a5 5 0 0 1 9 -2', 'rgba(43,70,43,.45)', 2));

  // ── Onde cada coisa fica ─────────────────────────────────────────────
  function dispor(campo, W, H, emPe) {
    const lugares = campo.lugares || [], colunas = Math.max(...lugares.map(l => l.col)) + 1;
    const vao = emPe ? 20 : Math.max(26, Math.min(44, W * .031)), entre = emPe ? 18 : 24, borda = campo.dentro ? (emPe ? 12 : 18) : (emPe ? 9 : 14);
    const ultimo = lugares.length - 1;
    // Quem começa a luta com gente dentro ganha um pouco mais de espaço.
    const peso = (l, i) => 1 + (i === 0 || i === ultimo ? .2 : 0);
    const porColuna = Array.from({ length: colunas }, (_, c) => lugares.map((l, i) => ({ l, i })).filter(o => o.l.col === c).sort((a, b) => a.l.lin - b.l.lin));
    const pesoColuna = porColuna.map(g => Math.max(...g.map(o => peso(o.l, o.i))));
    const comp = (emPe ? H : W) - borda * 2 - vao * (colunas - 1), larg = (emPe ? W : H) - borda * 2;
    const caixas = {};
    let p = borda;
    porColuna.forEach((g, c) => {
      const t = comp * pesoColuna[c] / pesoColuna.reduce((a, b) => a + b, 0);
      const util = larg - entre * (g.length - 1), soma = g.reduce((a, o) => a + peso(o.l, o.i), 0);
      let q = borda;
      g.forEach(({ l, i }) => {
        const u = util * peso(l, i) / soma;
        // De pé, o grupo chega por baixo e o fundo do campo fica em cima.
        caixas[l.nome] = emPe ? { x: q, y: H - p - t, w: u, h: t } : { x: p, y: q, w: t, h: u };
        q += u + entre;
      });
      p += t + vao;
    });

    // As passagens: o trecho mais curto entre as duas beiradas.
    const col = Object.fromEntries(lugares.map(l => [l.nome, l.col]));
    const passagens = (campo.ligas || []).map(([a, b]) => {
      const A = caixas[a], B = caixas[b];
      if (!A || !B) return null;
      const meio = (a1, a2, b1, b2) => {
        const de = Math.max(a1, b1), para = Math.min(a2, b2);
        if (para - de > 24) return [(de + para) / 2, (de + para) / 2];
        return a1 < b1 ? [a2 - 26, b1 + 26] : [a1 + 26, b2 - 26];
      };
      // De uma coluna para a outra, ou dentro da mesma.
      if ((col[a] !== col[b]) !== !!emPe) {
        const [ya, yb] = meio(A.y, A.y + A.h, B.y, B.y + B.h);
        return B.x > A.x ? { a, b, x1: A.x + A.w, y1: ya, x2: B.x, y2: yb } : { a, b, x1: A.x, y1: ya, x2: B.x + B.w, y2: yb };
      }
      const [xa, xb] = meio(A.x, A.x + A.w, B.x, B.x + B.w);
      return B.y > A.y ? { a, b, x1: xa, y1: A.y + A.h, x2: xb, y2: B.y } : { a, b, x1: xa, y1: A.y, x2: xb, y2: B.y + B.h };
    }).filter(Boolean);

    // O que sobra de cada lugar para as fichas, embaixo do nome dele.
    const topo = emPe ? 22 : 32, livre = {};
    lugares.forEach(({ nome, selo_curto: selo }) => {
      const r = caixas[nome];
      // Nome comprido no celular joga a etiqueta para a linha de baixo: a ficha desce junto.
      const desce = topo + (emPe && selo && nome.length * 8.6 + selo.length * 6.6 + 36 > r.w ? 18 : 0);
      livre[nome] = { x: r.x + 4, y: r.y + desce, w: r.w - 8, h: r.h - desce - 4 };
    });
    return { W, H, emPe, caixas, passagens, livre };
  }

  // As vagas das fichas de um lugar: o grupo de um lado, os inimigos do outro.
  // Devolve o tamanho e o centro de cada uma; lugar cheio usa até a beirada.
  function vagas(d, lugar, lados, teto) {
    lados = lados.filter(l => l.length);
    const caber = (r) => {
      let melhor = null;
      for (let n = 1; n <= 4; n++) {
        const cols = lados.map(l => Math.ceil(l.length / n)), total = cols.reduce((a, b) => a + b, 0);
        const filas = Math.max(...lados.map(l => Math.min(n, l.length)));
        const t = Math.min(teto, r.w / total - (d.emPe ? 8 : 18), r.h / filas - (d.emPe ? 16 : 26));
        if (!melhor || t > melhor.t) melhor = { t, n, cols, total };
      }
      return melhor;
    };
    let r = d.livre[lugar], m = caber(r);
    const minimo = d.emPe ? 32 : 44;
    if (m.t < minimo) {
      const c = d.caixas[lugar], todo = { x: c.x + 3, y: c.y + (d.emPe ? 18 : 28), w: c.w - 6, h: c.h - (d.emPe ? 20 : 30) }, outro = caber(todo);
      if (outro.t > m.t) { r = todo; m = outro; }
    }
    const tam = Math.max(d.emPe ? 28 : 36, m.t), cel = r.w / m.total, saida = [];
    let antes = 0;
    lados.forEach((l, k) => {
      const filas = Math.ceil(l.length / m.cols[k]);
      l.forEach((quem, i) => {
        const col = Math.floor(i / filas), nesta = Math.min(filas, l.length - col * filas);
        saida.push({ quem, tam, cel, x: r.x + (antes + col + .5) * cel, y: r.y + r.h * ((i % filas) + .5) / nesta });
      });
      antes += m.cols[k];
    });
    return saida;
  }

  // ── O cenário ────────────────────────────────────────────────────────
  // Cada parte vai num grupo com data-parte: a abertura do combate as monta uma
  // a uma (Anim.montarCenario).
  function cenario(campo, d) {
    const { W, H, caixas, passagens, emPe } = d, tudo = { x: 0, y: 0, w: W, h: H };
    const por = Object.fromEntries((campo.lugares || []).map(l => [l.nome, l]));
    const parte = (nome, corpo, extra = '') => (corpo ? `<g class="cen-parte" data-parte="${nome}"${extra}>${corpo}</g>` : '');
    const cor = PAREDE[campo.cena] || '#7b6243', dentro = campo.dentro;
    let s = `<g data-parte="fundo">${(FUNDO[campo.fundo] || FUNDO.grama)(tudo, sorteio(campo.cena + 'fundo'))}</g>`;

    // O rio passa por baixo da ponte: a faixa de água vai de uma beirada à outra.
    const ponte = (campo.lugares || []).find(l => /ponte|prancha/i.test(l.nome) && l.tipo === 'estreito');
    const rio = ponte && (campo.lugares || []).find(l => l.chao === 'agua' && l.col === ponte.col);
    if (rio) {
      const a = caixas[ponte.nome], b = caixas[rio.nome], q = sorteio('rio');
      const r = emPe ? { x: 0, y: Math.min(a.y, b.y) - 2, w: W, h: Math.max(a.h, b.h) + 4 } : { x: Math.min(a.x, b.x) - 2, y: 0, w: Math.max(a.w, b.w) + 4, h: H };
      s += parte('agua', (emPe ? ret(r.x, r.y - 5, r.w, r.h + 10, '#c9b98d') : ret(r.x - 6, r.y, r.w + 12, r.h, '#c9b98d')) + base(r, '#a9d0dc') + ondas(r, q, 2800));
    }
    if (dentro) {
      const m = emPe ? 6 : 9, xs = Object.values(caixas);
      const x0 = Math.min(...xs.map(r => r.x)) - m, y0 = Math.min(...xs.map(r => r.y)) - m, x1 = Math.max(...xs.map(r => r.x + r.w)) + m, y1 = Math.max(...xs.map(r => r.y + r.h)) + m;
      s += parte('parede', ret(x0 + 4, y0 + 7, x1 - x0, y1 - y0, 'rgba(43,48,66,.2)', 10) + ret(x0, y0, x1 - x0, y1 - y0, cor, 10, N, 2.5));
    }

    // As passagens abertas na parede, as escadas e as pontilhadas.
    let vaos = '', pontos = '';
    passagens.forEach((p, k) => {
      const comp = Math.hypot(p.x2 - p.x1, p.y2 - p.y1) || 1, sobe = [p.a, p.b].some(z => (por[z] || {}).tipo === 'alto');
      const giro = Math.atan2(p.y2 - p.y1, p.x2 - p.x1) * 180 / Math.PI, larga = emPe ? 26 : 40;
      if (dentro) vaos += risco(`M${f1(p.x1)} ${f1(p.y1)}L${f1(p.x2)} ${f1(p.y2)}`, '#ead7b0', larga);
      if (sobe) {
        const n = Math.max(3, Math.round(comp / 9));
        vaos += em(p.x1, p.y1, 1, ret(-3, -larga / 2, comp + 6, larga, dentro ? '#c79a62' : '#c3b79c', 2, MARROM, 2)
          + risco(Array.from({ length: n - 1 }, (_, i) => `M${f1((i + 1) * comp / n)} ${-larga / 2}v${larga}`).join(''), '#8c623a', 1.8), giro);
      }
      const n = Math.max(2, Math.round(comp / (emPe ? 9 : 12)));
      pontos += `<g data-liga="${k}">${Array.from({ length: n + 1 }, (_, i) => bola(p.x1 + (p.x2 - p.x1) * i / n, p.y1 + (p.y2 - p.y1) * i / n, emPe ? 2.8 : 3.6, '#fffdf6', N, emPe ? 1.3 : 1.6)).join('')}</g>`;
    });
    s += parte('vaos', vaos);

    (campo.lugares || []).forEach((l, i) => {
      const r = caixas[l.nome], q = sorteio(l.nome), alto = l.tipo === 'alto', pinta = CHAO[l.chao] || CHAO.pedra;
      let g = '';
      if (l === ponte) {
        g += ret(r.x + 4, r.y + 8, r.w, r.h, 'rgba(43,48,66,.22)', 4) + base(r, '#cfc7b6', 3) + manchas(r, q, '#bfb6a2', 1700, 7, 13);
        const e = emPe ? 6 : 9;
        g += risco(emPe ? `M${f1(r.x + 2)} ${f1(r.y - 7)}v${f1(r.h + 14)}M${f1(r.x + r.w - 2)} ${f1(r.y - 7)}v${f1(r.h + 14)}` : `M${f1(r.x - 9)} ${f1(r.y + 3)}h${f1(r.w + 18)}M${f1(r.x - 9)} ${f1(r.y + r.h - 3)}h${f1(r.w + 18)}`, '#8d8470', e);
      } else if (l !== rio) {
        if (alto) g += ret(r.x + 3, r.y + (dentro ? 4 : 9), r.w, r.h, 'rgba(43,48,66,.26)', 8);
        g += pinta(r, q, alto, emPe);
        if (alto && dentro) {      // o parapeito, com os balaústres
          g += risco(`M${f1(r.x + 2)} ${f1(r.y + r.h - 3)}h${f1(r.w - 4)}`, MARROM, 5);
          for (let x = r.x + 8; x < r.x + r.w - 6; x += 16) g += bola(x, r.y + r.h - 3, 3.2, '#c79a62', MARROM, 1.5);
        } else if (alto && l.chao === 'pedra' && /torre|muralha|guarita|castelo|campan/i.test(l.nome)) {      // ameias
          g += ret(r.x, r.y, r.w, r.h, 'none', 4, '#9aa1b0', emPe ? 8 : 12) + ret(r.x - 4, r.y - 4, r.w + 8, r.h + 8, 'none', 5, N, 2);
          let dd = '';
          for (let x = r.x + 14; x < r.x + r.w - 16; x += 22) dd += `M${f1(x)} ${f1(r.y)}h9M${f1(x)} ${f1(r.y + r.h)}h9`;
          g += risco(dd, '#d9dde4', emPe ? 5 : 8);
        } else if (alto) {         // barranco, duna: a borda de quem está no alto
          const rocha = l.chao === 'pedra';
          g += ret(r.x, r.y, r.w, r.h, 'none', rocha ? 6 : 18, rocha ? '#8d93a3' : '#a08458', 5);
          let dd = '';
          for (let x = r.x + 20; x < r.x + r.w - 18; x += 13) dd += `M${f1(x)} ${f1(r.y + r.h + 1)}l${x % 2 ? 3 : -3} 8`;
          g += risco(dd, rocha ? '#6f7588' : '#8a6f45', 3);
        }
        if (l.tipo === 'estreito') g += risco(emPe ? `M${f1(r.x + 1)} ${f1(r.y)}v${f1(r.h)}M${f1(r.x + r.w - 1)} ${f1(r.y)}v${f1(r.h)}` : `M${f1(r.x)} ${f1(r.y + 1)}h${f1(r.w)}M${f1(r.x)} ${f1(r.y + r.h - 1)}h${f1(r.w)}`, dentro ? '#5b5043' : '#8d8470', emPe ? 5 : 8);
      }
      s += parte('lugar', g, ` data-lugar="${i}" data-ordem="${l.col * 3 + l.lin}"`);
      if (l.chao === 'mata') {
        const t = emPe ? .5 : .85, n = Math.max(4, Math.round((r.w + r.h) * 2 / (70 * t))), beira = [];
        for (let k = 0; k < n; k++) {
          const u = (k + .5) / n * 2 * (r.w + r.h);
          const [x, y] = u < r.w ? [r.x + u, r.y + 4] : u < r.w + r.h ? [r.x + r.w - 4, r.y + u - r.w] : u < 2 * r.w + r.h ? [r.x + 2 * r.w + r.h - u, r.y + r.h - 4] : [r.x + 4, r.y + 2 * (r.w + r.h) - u];
          beira.push([x + q(-8, 8), y + q(-6, 6), t * q(.75, 1.1), k % 2 ? '#7fa86b' : '#6b9660']);
        }
        s += beira.map(b => parte('enfeite', arvore(...b), ` data-lugar="${i}"`)).join('');
      }
    });
    s += `<g data-parte="pontos">${pontos}</g>`;
    return `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" aria-hidden="true">${s}</svg>`;
  }

  return { dispor, vagas, cenario };
})();
