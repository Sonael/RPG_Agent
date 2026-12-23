// ═══════════════════════════════════════
//  mesa.js: peças comuns das telas do jogo no tabuleiro
// ═══════════════════════════════════════
//
// Os ícones em traço (lugares, itens, ações), o rosto de cada personagem e o
// losango da vida. Só desenho: nenhuma regra do jogo mora aqui.
window.Mesa = (() => {
  const ICONES = {
    // Lugares
    alfinete: '<path d="M12 21c-4-5-6.5-8-6.5-11.5a6.5 6.5 0 0 1 13 0C18.5 13 16 16 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
    bigorna: '<path d="M4 8h13c0 2.5-2 4-4.5 4H11v3h3v3H6v-3h3v-3H8C5.8 12 4 10.3 4 8zM17 8h3"/>',
    caneca: '<path d="M5 8h11v10a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2zM16 10h2a2.5 2.5 0 0 1 0 7h-2M5 8c0-3 3-4 5.5-3 2.5-1 5.5 0 5.5 3M9 12v4M12 12v4"/>',
    balanca: '<path d="M12 4v16M8 20h8M5 7h14M5 7l-3 7h6zM19 7l-3 7h6z"/>',
    portao: '<path d="M4 20V8h3V5h3v3h4V5h3v3h3v12M9 20v-5a3 3 0 0 1 6 0v5M3 20h18"/>',
    pinheiro: '<path d="M12 3l5 7h-3l4 6H6l4-6H7zM12 16v5"/>',
    bifurca: '<path d="M12 21v-8M12 13L5 5M12 13l7-8M5 10V5h5M19 10V5h-5"/>',
    templo: '<path d="M3 9l9-5 9 5zM5 9v9M10 9v9M14 9v9M19 9v9M3 20h18"/>',
    gruta: '<path d="M3 20l3-9 4-6 5 1 4 6 2 8zM9 20c0-5 1-7 3-7s3 2 3 7"/>',
    ancora: '<circle cx="12" cy="5" r="2"/><path d="M12 7v14M8 11h8M4 14c0 4 4 7 8 7s8-3 8-7"/>',
    casas: '<path d="M3 20v-8l5-4 5 4v8zM13 13l3-5 5 5v7h-8M7 20v-4h2v4M3 20h18"/>',
    nave: '<path d="M12 3c4 3 5 8 4 13H8C7 11 8 6 12 3zM8 13l-4 5h4M16 13l4 5h-4M10 19v2M14 19v2"/><circle cx="12" cy="10" r="1.6"/>',
    // Itens
    espada: '<path d="M14.5 3H21v6.500L10 20.5 3.5 14z"/><path d="M6 11l7 7M4 20l3-3"/>',
    machado: '<path d="M4 20L15 9"/><path d="M13 4c3 0 7 3 7 7-2 0-4-1-5.5-2.500S12 6 13 4z"/>',
    maca: '<path d="M5 19l8-8"/><circle cx="15.5" cy="8.5" r="3.5"/><path d="M15.5 3.500v1.500M20.5 8.500H19M15.5 13.500V12M10.5 8.500H12"/>',
    haste: '<path d="M4 20L18 6"/><path d="M15 3l6 6-3 1-4-4z"/>',
    adaga: '<path d="M13 4l7 7-6 2-3-3z"/><path d="M11 10l-7 7M7 13l4 4"/>',
    besta: '<path d="M4 20L17 7M8 5c5-1.5 11 2.5 11 11M8 5l2 3M19 16l-3-2M8 5l11 11"/>',
    flecha: '<path d="M4 20L19 5M14 4.500h5.500V10M4 20l1-4M4 20l4-1"/>',
    escudo: '<path d="M12 3l7.5 2.500V11c0 5-3.2 8.3-7.5 10-4.3-1.7-7.5-5-7.5-10V5.500z"/><path d="M12 3v18"/>',
    armadura: '<path d="M8 3L4 6l1.5 5H7v9h10v-9h1.500L20 6l-4-3c-.7 2-2 3-4 3S8.7 5 8 3z"/><path d="M12 10v10"/>',
    pocao: '<path d="M9.5 3h5M10.5 3v5L6 15.500A3.8 3.8 0 0 0 9.3 21h5.400A3.8 3.8 0 0 0 18 15.500L13.5 8V3M7.6 14h8.8"/>',
    amuleto: '<path d="M6 3c0 5 2.5 8 6 8s6-3 6-8"/><circle cx="12" cy="16" r="4.5"/><path d="M12 14v4"/>',
    anel: '<circle cx="12" cy="14.5" r="6"/><path d="M9.5 5.500L12 3l2.5 2.500L12 8.500z"/>',
    mochila: '<path d="M7 8a5 5 0 0 1 10 0v11a1 1 0 0 1-1 1H8a1 1 0 0 1-1-1zM9.5 8V6.500a2.5 2.5 0 0 1 5 0V8M9 13h6v4H9z"/>',
    cabeca: '<path d="M5 14a7 7 0 0 1 14 0v4h-4v-4H9v4H5zM12 7V4"/>',
    capa: '<path d="M9 4h6l4 16c-4-1.5-10-1.5-14 0zM9 4c0 2 6 2 6 0"/>',
    luvas: '<path d="M8 21v-5l-3-4 1.5-1.500L9 13V5.500a1.3 1.3 0 0 1 2.6 0V10V4.500a1.3 1.3 0 0 1 2.6 0V10V6a1.3 1.3 0 0 1 2.6 0v10l-1 5z"/>',
    botas: '<path d="M8 4h6v9l5 3v4H8z"/><path d="M8 17h11"/>',
    cinto: '<rect x="3" y="9" width="18" height="6" rx="1"/><rect x="9" y="7.5" width="6" height="9" rx="1"/>',
    varinha: '<path d="M4 20L15 9M18 3v4M16 5h4M20 10v3M18.5 11.500h3M11 4v3M9.5 5.500h3"/>',
    livro: '<path d="M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3zM5 17a3 3 0 0 1 3-3h11M9 8h6"/>',
    rolo: '<path d="M6 4h11a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H8M6 4a2 2 0 0 0-2 2v2h4V6a2 2 0 0 0-2-2zM8 20a2 2 0 0 1-2-2v-1h4v1a2 2 0 0 1-2 2zM10 9h6M10 13h6"/>',
    ferramenta: '<path d="M14 6a4 4 0 0 1 5-3l-2.5 2.5 2 2L21 5a4 4 0 0 1-5 5l-8.5 9a2 2 0 0 1-3-3L13 8z"/>',
    joia: '<path d="M7 4h10l4 5-9 11L3 9zM3 9h18M9 9l3 11 3-11-2-5h-2z"/>',
    comida: '<path d="M5 12c0-5 4-7 8-7s7 2 7 5-3 3-3 5 0 4-4 4-8-3-8-7z"/><path d="M9 10l1.5 1.500M13 9v2M13 14l1.5 1"/>',
    saco: '<path d="M9 4h6l-1.5 3c4 1.5 6 5 6 8.500C19.5 19 17 20 12 20s-7.5-1-7.5-4.500c0-3.5 2-7 6-8.500z"/>',
    bau: '<path d="M4 10c0-3 2-5 5-5h6c3 0 5 2 5 5v9H4zM4 11h16M10.5 10h3v4h-3z"/>',
    // Criaturas
    goblin: '<path d="M6 10c-2-1-3.5-2.500-4-4 2.500 0 4 .5 5.500 1.500C8.700 6.500 10.200 6 12 6s3.300.5 4.500 1.500C18 6.500 19.500 6 22 6c-.5 1.500-2 3-4 4 0 5-2.500 8-6 8s-6-3-6-8z"/><path d="M9.500 11h.01M14.500 11h.01M10 14.500c1.300.8 2.700.8 4 0"/>',
    caveira: '<path d="M12 3c-4.5 0-7.5 3-7.5 7 0 2.5 1.200 4.200 3 5.200V19h9v-3.800c1.800-1 3-2.700 3-5.200 0-4-3-7-7.500-7zM10 19v-2.500M14 19v-2.500"/><circle cx="9.200" cy="10.500" r="1.400"/><circle cx="14.800" cy="10.500" r="1.400"/>',
    pata: '<path d="M12 12c-3 0-5.500 2.700-5.500 5 0 1.800 1.300 2.500 2.700 2.500 1.100 0 1.800-.500 2.800-.500s1.700.500 2.800.500c1.400 0 2.700-.700 2.700-2.500 0-2.300-2.500-5-5.500-5z"/><ellipse cx="5.500" cy="11" rx="1.500" ry="2"/><ellipse cx="9.500" cy="6.500" rx="1.500" ry="2.200"/><ellipse cx="14.500" cy="6.500" rx="1.500" ry="2.200"/><ellipse cx="18.500" cy="11" rx="1.500" ry="2"/>',
    // Ações e gente
    peao: '<circle cx="12" cy="7" r="3.700"/><path d="M8.800 10.800h6.400M10.300 10.800c0 3.700-1.300 5.700-3.300 7.700h10c-2-2-3.300-4-3.300-7.700M5.500 21h13"/>',
    raio: '<path d="M13 3L5 14h6l-1 7 8-11h-6z"/>',
    passos: '<path d="M7 4c1.7 0 2.5 2 2.5 4S8.7 11 7 11s-2.5-1-2.5-3S5.3 4 7 4zM5.5 13h3v2a1.5 1.5 0 0 1-3 0zM17 8c1.7 0 2.5 2 2.5 4s-.8 3-2.5 3-2.5-1-2.5-3 .8-4 2.5-4zM15.5 17h3v2a1.5 1.5 0 0 1-3 0z"/>',
    fala: '<path d="M4 5h16v11H11l-5 4v-4H4z"/><path d="M8 9h8M8 12h5"/>',
    manobra: '<path d="M12 3l7.5 2.500V11c0 5-3.2 8.3-7.5 10-4.3-1.7-7.5-5-7.5-10V5.500z"/><path d="M8.5 11.500l2.5 2.5 4.5-5"/>',
    fogueira: '<path d="M12 3c1 4 5 5 5 10a5 5 0 0 1-10 0c0-2 1-3 2-4 .5 2 1.5 2.5 2 2.500C12 9 11 6 12 3zM4 21l16-3M20 21L4 18"/>',
    lupa: '<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>',
    mais: '<path d="M12 5v14M5 12h14"/>',
    certo: '<path d="M5 12.500l4.5 4.500L19 7.5"/>',
    xis: '<path d="M6 6l12 12M18 6L6 18"/>',
    sol: '<circle cx="12" cy="12" r="4.5"/><path d="M12 2.500v2M12 19.500v2M2.5 12h2M19.5 12h2M5.3 5.300l1.4 1.400M17.3 17.300l1.4 1.400M5.3 18.700l1.4-1.400M17.3 6.700l1.4-1.4"/>',
    ferradura: '<path d="M7 3C4 6 3 10 4 14c1 4 4 7 8 7s7-3 8-7c1-4 0-8-3-11l-3 1.500c2 3 2.500 5.500 2 8.500-.5 2.500-2 4-4 4s-3.500-1.500-4-4c-.5-3 0-5.500 2-8.500z"/>',
    coracao: '<path d="M20.500 4.800a5.300 5.300 0 0 0-7.500 0l-1 1-1-1a5.300 5.300 0 0 0-7.500 7.500l8.500 8.400 8.500-8.400a5.300 5.300 0 0 0 0-7.500z"/>',
    lua: '<path d="M20 14.500A8.5 8.5 0 1 1 9.5 4 7 7 0 0 0 20 14.500z"/>',
  };

  const esc = (s) => (window.escapeHtml ? window.escapeHtml(s) : String(s == null ? '' : s));
  const simples = (s) => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

  function icone(id, tam = 24) {
    return `<svg class="ms-icone" width="${tam}" height="${tam}" viewBox="0 0 24 24" fill="none" stroke="currentColor"`
      + ` stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONES[id] || ICONES.alfinete}</svg>`;
  }

  // O desenho de um lugar sai do nome dele: o motor não guarda o tipo. Sem
  // palavra conhecida, o alfinete. Palavra curta vai inteira (\b dos dois
  // lados): "rio" solto punha uma âncora no "Interior do grimório" e no
  // cemitério, e "ilha", na trilha.
  const LUGARES = [
    ['bigorna', /forja|ferrar|ferreir|armeir|oficina|bigorna/],
    ['caneca', /tavern|estalag|hosped|pousada|saloon|\bbar\b|cantina|cafe|restaurante|cervej/],
    ['pocao', /boticari|alquimi|herbal|farmac|pocoes|laborator|hospital|clinica|enfermar/],
    ['livro', /bibliotec|livrari|\blivro|grimorio|pergaminho|arquivo|escola|academia|universidade/],
    ['balanca', /cartorio|magistrad|tribunal|delegaci|prefeitur|banco|mercad|feira|emporio|loja|bazar/],
    ['templo', /templo|capela|igreja|santuario|catedral|altar|mosteiro|convento/],
    ['gruta', /caverna|gruta|\bminas?\b|masmorra|cripta|ruina|tumba|catacumb|cemiterio|covil|subterr|esgoto/],
    ['nave', /\bnaves?\b|estacao|orbita|hangar|colonia|planeta|cargueiro|modulo/],
    ['ancora', /\bportos?\b|\bcais\b|\bdocas?\b|navio|praia|\bmar\b|\brios?\b|\blagos?\b|lagoa|\bilhas?\b|\bpontes?\b/],
    ['portao', /castelo|palacio|fortale|torre|muralha|portao|quartel|forte\b|mansao|guarda/],
    ['pinheiro', /florest|bosque|\bmata\b|selva|clareira|pantan|campo|parque|jardim/],
    ['bifurca', /estrada|trilha|caminho|encruzilh|passagem|\brota\b|beco|rua\b|avenida/],
    ['casas', /\bvilas?\b|vilarejo|cidade|aldeia|povoado|praca|bairro|casa|fazenda|rancho|apartament|sitio/],
  ];
  function doLugar(nome) {
    const n = simples(nome);
    return (LUGARES.find(([, re]) => re.test(n)) || ['alfinete'])[0];
  }

  // O desenho de um item, pelo nome e pelo que o motor diz dele.
  const ITENS = [
    ['pocao', /pocao|elixir|frasco|oleo|veneno|antidoto|agua benta|acido|fogo alquimico|tonico|perfume/],
    ['flecha', /^flecha|virote|^municao|projetil|^bala|^dardo|agulha de zarabatana/],
    ['besta', /besta|\barco\b|funda|zarabatana|pistola|rifle|mosquete|revolver|espingarda/],
    ['machado', /machad|picareta/],
    ['maca', /maca|mangual|martelo|clava|porrete|malho|estrela da manha|chicote/],
    ['haste', /lanca|alabarda|glaive|tridente|pique|azagaia|foice|bordao|cajado/],
    ['adaga', /adaga|faca|punhal/],
    ['espada', /espada|rapieira|cimitarra|sabre|katana|lamina/],
    ['escudo', /escudo|broquel/],
    ['armadura', /armadura|cota|couro|gibao|peitoral|brunea|placas|talas|loriga|colete|traje/],
    ['amuleto', /amuleto|colar|medalh|pingente|talisma|simbolo sagrado/],
    ['anel', /\banel\b|alianca/],
    ['cabeca', /elmo|capacete|chapeu|coroa|tiara|capuz|mascara/],
    ['capa', /\bcapa\b|manto|robe|tunica|roupa|vestes|disfarce/],
    ['luvas', /luva|manopla|bracadeira|bracelete/],
    ['botas', /bota|sapat|sandalia/],
    ['cinto', /cinto|cinturao/],
    ['varinha', /varinha|\bvara\b|cetro|orbe|foco arcano/],
    ['rolo', /pergaminho|carta|mapa|bilhete|documento|contrato|papel|selo/],
    ['livro', /livro|grimorio|tomo|diario|caderno/],
    ['joia', /gema|rubi|safira|esmeralda|diamante|perola|joia|estatueta|topazio|ametista|quartzo|onix|opala/],
    ['comida', /racao|racoes|comida|pao|carne|queijo|fruta|cantil|odre|vinho|cerveja/],
    ['ferramenta', /ferrament|kit|chave|corda|pe de cabra|lanterna|tocha|pederneira|instrumento|corrente|algema/],
    ['mochila', /mochila|pacote|saco de dormir|tenda|barraca/],
  ];
  function doItem(nome, tipo) {
    const n = simples(nome);
    const achado = ITENS.find(([, re]) => re.test(n));
    if (achado) return achado[0];
    const t = simples(tipo);
    if (/armadura/.test(t)) return 'armadura';
    if (/arma|marcial|simples|corpo/.test(t)) return 'espada';
    if (/pocao/.test(t)) return 'pocao';
    if (/joia|tesouro|gema/.test(t)) return 'joia';
    return 'saco';
  }

  // O rosto: o peão de cada personagem é um disco com a inicial. A cor segue a
  // ordem do grupo (a mesma do menu); quem não é do grupo tira a cor do nome.
  let _grupo = [];
  function grupo(nomes) { _grupo = (nomes || []).map(n => simples(n)); }
  function _indice(nome) {
    const n = simples(nome);
    const i = _grupo.indexOf(n);
    if (i >= 0) return i;
    let h = 7;
    for (const c of n) h = (h * 31 + c.charCodeAt(0)) >>> 0;
    return h;
  }
  function fundo(nome) { return window.Pecas ? window.Pecas.rosto(_indice(nome) % 8) : 'var(--tb-roxo)'; }
  // [a cor, o brilho] de alguém, para quem desenha a figura em vez do disco.
  const cores = (nome) => (window.Pecas ? window.Pecas.cores(_indice(nome) % 8) : null);
  // A cor de uma relação de -100 a 100: perto do zero ela não é boa nem ruim.
  const tom = (valor) => (valor >= 20 ? 'bom' : valor <= -20 ? 'ruim' : 'neutro');

  function rosto(nome, dentro = '', classe = '') {
    const letra = String(nome || '?').trim().charAt(0).toUpperCase() || '?';
    return `<span class="ms-rosto ${classe}" style="--rosto:${fundo(nome)}" aria-hidden="true"><b>${esc(letra)}</b>${dentro}</span>`;
  }

  // O inimigo é sempre vinho, para nunca se confundir com o grupo.
  const CRIATURAS = [
    ['goblin', /goblin|\borc|ogro|hobgob|troll|kobold|diabret/],
    ['caveira', /esquelet|zumbi|carnic|lich|fantasma|espectr|aparic|vampir|mort[oa]/],
    ['pata', /lobo|urso|aranha|serpente|cobra|\brato|felin|pantera|leao|tigre|javali|\bcao\b|\bcaes\b|corvo|fera/],
  ];
  function rostoInimigo(nome, dentro = '', classe = '') {
    const achado = CRIATURAS.find(([, re]) => re.test(simples(nome)));
    const letra = String(nome || '?').trim().charAt(0).toUpperCase() || '?';
    return `<span class="ms-rosto ms-inimigo ${classe}" aria-hidden="true">${achado ? icone(achado[0]) : `<b>${esc(letra)}</b>`}${dentro}</span>`;
  }

  // O disco da placa com a inicial de quem a tela mostra (mochila, ficha).
  function placa(titulo, nome) {
    if (!titulo) return;
    titulo.classList.toggle('tem-rosto', !!nome);
    titulo.dataset.letra = String(nome || '').trim().charAt(0).toUpperCase();
    titulo.style.setProperty('--disco', nome ? fundo(nome) : '');
    if (!nome) titulo.style.removeProperty('--disco');
  }

  // No celular o grupo vira uma faixa que rola: quem está escolhido aparece.
  function mostrarEscolhido(faixa) {
    const on = faixa && faixa.querySelector('.shp-quem-on, .hro-quem-sel.on, .tl-quem.on');
    if (on && faixa.scrollWidth > faixa.clientWidth) faixa.scrollLeft = Math.max(0, on.offsetLeft - faixa.offsetLeft - 14);
  }

  // O disco da placa com o desenho de um lugar (a ficha do local).
  function placaDoLugar(titulo, nome) {
    if (!titulo) return;
    const svg = `<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='#000' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'>${ICONES[doLugar(nome)].replace(/"/g, "'")}</svg>`;
    titulo.style.setProperty('--ic', `url("data:image/svg+xml,${encodeURIComponent(svg).replace(/'/g, '%27')}")`);
  }

  // Quem do grupo a tela mostra: um cartão por pessoa, no lugar da caixa de
  // escolher. `sobre(nome)` é a linha de baixo; `chamada` recebe o nome.
  function quens(nomes, atual, chamada, classe, sobre) {
    if ((nomes || []).length < 2) return '';
    const aspas = (s) => esc(String(s).replace(/\\/g, '\\\\').replace(/'/g, "\\'"));
    return `<h2 class="lcl-secao">Quem</h2><div class="tl-quens">${nomes.map(n => `
      <button type="button" class="tl-quem ${classe}${n === atual ? ' on' : ''}" data-nome="${esc(n)}" aria-pressed="${n === atual}"
              onclick="${chamada}('${aspas(n)}')">${rosto(n)}<span><b>${esc(n)}</b>${sobre && sobre(n) ? `<small>${esc(sobre(n))}</small>` : ''}</span></button>`).join('')}</div>`;
  }

  // O peão grande, na cor de quem ele representa.
  function peao(nome) {
    const [cor, brilho] = (window.Pecas && window.Pecas.cores(_indice(nome) % 8)) || ['#8d78bd', '#cabfe6'];
    const id = `peao-${_indice(nome) % 8}`;
    return `<svg class="ms-peao" viewBox="0 0 120 372" aria-hidden="true"><defs><linearGradient id="${id}" x1="0" x2="1"><stop offset="0" stop-color="${brilho}"/><stop offset="1" stop-color="${cor}"/></linearGradient></defs>`
      + '<ellipse cx="60" cy="352" rx="58" ry="13" fill="#2b3042" opacity=".14"/>'
      + `<path d="M22 112c0-9 76-9 76 0 0 16-18 26-18 50l7 138c17 4 25 13 25 26 0 10-24 16-52 16s-52-6-52-16c0-13 8-22 25-26l7-138c0-24-18-34-18-50z" fill="url(#${id})" stroke="#2b3042" stroke-width="3.500" stroke-linejoin="round"/>`
      + `<circle cx="60" cy="54" r="47" fill="url(#${id})" stroke="#2b3042" stroke-width="3.5"/><circle cx="60" cy="54" r="38" fill="none" stroke="#fff" stroke-opacity=".6" stroke-width="2"/>`
      + '<path d="M33 300c16 7 38 7 54 0" fill="none" stroke="#2b3042" stroke-opacity=".5" stroke-width="2.5"/></svg>';
  }

  // O losango com a vida, no canto do rosto.
  function tomDaVida(v) {
    if (!v || v.atual === 0) return 'caido';
    if (v.pct <= 25) return 'critica';
    return v.pct <= 50 ? 'baixa' : '';
  }
  function losango(v) {
    return `<span class="ms-losango ${tomDaVida(v)}"><i>${v.atual}</i></span>`;
  }

  return { icone, doLugar, doItem, grupo, fundo, cores, rosto, rostoInimigo, placa, placaDoLugar, quens, peao, mostrarEscolhido, losango, tom, tomDaVida, simples };
})();
