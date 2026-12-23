// ═══════════════════════════════════════
//  O botão de voltar do aparelho
// ═══════════════════════════════════════
// Mapa, mochila, combate e todas as outras telas são camadas por cima da
// MESMA página. O navegador não sabia delas: o "voltar" do Android (e o gesto
// do iPhone) saía da página, e quem só queria fechar o mapa ia parar no menu.
//
// Aqui cada camada aberta vale uma entrada no histórico, e voltar fecha a que
// abriu por último, pelo mesmo caminho do ✕ dela. Nada nas telas precisa
// saber disto: o arquivo olha quais estão à vista. Tela nova com id terminado
// em "-overlay" e a classe "hidden" já entra sozinha.
(() => {
  const el = (id) => document.getElementById(id);
  const aVista = (id) => { const e = el(id); return !!e && !e.classList.contains('hidden'); };
  const chamar = (nome, ...args) => { if (typeof window[nome] === 'function') window[nome](...args); };

  // Só avisam que algo carrega ou escurecem o fundo: não são telas.
  const NAO_SAO_TELAS = new Set(['loading-overlay', 'sidebar-overlay', 'cbt-end-overlay']);

  // O ✕ da tela é quem sabe fechá-la (a loja vira pílula, o combate fica
  // pausado). O editor da partida e as telas do menu têm função própria.
  const FECHAR = {
    'dialog-overlay': () => chamar('_closeDlg', false),
    'guide-overlay':  () => chamar('closeGuide'),
    'edit-overlay':   () => chamar(typeof window.closeEditModal === 'function' ? 'closeEditModal' : 'closeEditOverlay'),
    'wizard-overlay': () => chamar('closeWizard'),
    'import-overlay': () => chamar('closeImportModal'),
    'mestre-overlay': () => chamar('fecharMestre'),
    'rapida-overlay':     () => window.Rapida?.fechar(),
    'rapida-fim-overlay': () => window.Rapida?.fecharFim(),
    // Com o resultado na tela, é o "Apenas fechar"; no meio da luta, o ✕.
    'combat-overlay': () => (aVista('cbt-end-overlay') ? window.Combat?._closeOnly() : window.Combat?._dismiss()),
  };
  const XIS = '.lcl-close, .grm-close, .inv-close, .lvl-close, .lot-close, .rst-close, .shp-close';
  function fecharTela(id) {
    if (FECHAR[id]) { FECHAR[id](); return; }
    el(id)?.querySelector(XIS)?.click();
  }

  // O passo em que o assistente do menu está. `wzStep` e `edStep` são `let` do
  // menu.js, fora do window.
  const passo = {
    'wizard-overlay': () => (typeof wzStep === 'number' ? wzStep : 1),
    'edit-overlay':   () => (typeof edStep === 'number' ? edStep : 1),
    'rapida-overlay': () => window.Rapida?.passo() || 1,
  };
  const voltarPasso = { 'wizard-overlay': 'wizardBack', 'edit-overlay': 'editBack', 'rapida-overlay': 'voltarDaMissaoRapida' };

  // As camadas abertas agora, da de baixo para a de cima: { id, fechar }.
  function abertas() {
    const lista = [];
    const por = (id, fechar) => lista.push({ id, fechar });
    if (window.innerWidth <= 900 && el('sidebar')?.classList.contains('active')) {
      por('sidebar', () => chamar('toggleSidebar', true));
    }
    // A tela que fecha deixa uma cópia saindo (animacoes.js), com o mesmo id.
    document.querySelectorAll('[id$="-overlay"]:not(.tela-saindo)').forEach(({ id }) => {
      if (NAO_SAO_TELAS.has(id) || id === 'dialog-overlay' || !aVista(id)) return;
      por(id, () => fecharTela(id));
      if (id === 'combat-overlay') {
        // Escolhendo alvo, magia ou escrevendo a ação livre: voltar desiste
        // da escolha, e não da luta.
        const escolhendo = (aVista('cbt-targets') && el('cbt-targets').querySelector('.cbt-cancel')) || aVista('cbt-livre');
        if (escolhendo) por('cbt-escolha', () => window.Combat?._cancel());
      }
      // Voltar no passo 3 vai ao 2: fechar jogaria fora o que foi digitado.
      for (let p = 2; passo[id] && p <= passo[id](); p++) por(`${id}:${p}`, () => chamar(voltarPasso[id]));
    });
    if (el('sug-painel') && aVista('sug-painel')) por('sug-painel', () => window.Sugestoes?.fechar());
    if (el('settings-panel')?.classList.contains('open')) por('settings-panel', () => chamar('toggleSettingsPanel'));
    if (el('levelup-popup')) por('levelup-popup', () => el('levelup-popup')?.remove());
    if (el('hab-info-popup')) por('hab-info-popup', () => chamar('fecharHabInfo'));
    if (aVista('dialog-overlay')) por('dialog-overlay', () => fecharTela('dialog-overlay'));
    return lista;
  }

  let pilha = [];            // na ordem em que abriram
  function conferir() {
    const agora = abertas(), ids = new Set(agora.map(c => c.id)), tinha = new Set(pilha.map(c => c.id));
    pilha = [...pilha.filter(c => ids.has(c.id)), ...agora.filter(c => !tinha.has(c.id))];
  }

  // ── O histórico acompanha a pilha ──
  const camada = () => Number(history.state?.camada) || 0;
  let andando = false;       // um history.go() nosso está a caminho
  let saindo = false;        // a página está indo embora: mexer no histórico cancelaria a ida
  let timer = null;

  function agendar(ms = 60) {
    if (timer) return;
    timer = setTimeout(() => { timer = null; acertar(); }, ms);
  }

  // Abriu: a entrada entra já, para o voltar tocado logo em seguida encontrá-la
  // num aparelho lento. Fechou: espera um instante, porque uma tela que dá
  // lugar a outra (grupo, ficha) aproveita a entrada da primeira.
  function acertar(soAbrir) {
    if (andando || saindo) return;
    conferir();
    const tem = camada();
    if (pilha.length > tem) {
      for (let n = tem + 1; n <= pilha.length; n++) history.pushState({ camada: n }, '');
    } else if (pilha.length < tem && !soAbrir) {
      // Fechou pelo ✕: a entrada dela sobrou, e o próximo voltar não faria nada.
      andando = true;
      setTimeout(() => { if (andando) { andando = false; agendar(); } }, 1200);
      history.go(pilha.length - tem);
    }
  }

  window.addEventListener('popstate', () => {
    if (andando) { andando = false; agendar(); return; }
    conferir();
    const fica = camada();
    while (pilha.length > fica) {
      try { pilha.pop().fechar(); } catch (_) { /* a conferência seguinte repõe a entrada */ }
    }
    agendar();
  });

  window.addEventListener('beforeunload', () => {
    saindo = true;
    setTimeout(() => { saindo = false; agendar(); }, 4000);   // a saída foi cancelada
  });
  window.addEventListener('pageshow', () => { saindo = false; agendar(); });

  document.addEventListener('DOMContentLoaded', () => {
    const eCamada = (id) => !!id && (id.endsWith('-overlay') || ['sidebar', 'settings-panel', 'cbt-targets', 'cbt-livre'].includes(id));
    new MutationObserver(mudancas => {
      if (mudancas.some(m => eCamada(m.target.id))) acertar(true);
      agendar();
    }).observe(document.body, { subtree: true, attributes: true, attributeFilter: ['class'] });
    new MutationObserver(() => agendar()).observe(document.body, { childList: true });
    agendar();
  });
})();
