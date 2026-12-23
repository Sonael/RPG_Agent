// ═══════════════════════════════════════
//  sugestoes.js: "O que posso fazer?"
// ═══════════════════════════════════════
//
// Fica fechado em cima do campo de escrever. Abrir pede ao servidor ideias para
// a cena de agora (/api/chat/sugestoes); escolher uma só preenche o campo, e
// quem envia é o jogador, depois de mudar o que quiser.
//
// A IA só é chamada quando se abre, e uma vez por cena: fechar e abrir de novo
// mostra a mesma lista.
window.Sugestoes = (() => {
  const el = (id) => document.getElementById(id);
  let lista = null, recado = '', erro = false, buscando = false, vez = 0, posta = '';

  const aberta = () => !el('sug-painel').classList.contains('hidden');
  function mostrar(sim) {
    el('sug-painel').classList.toggle('hidden', !sim);
    el('sug-abrir').setAttribute('aria-expanded', String(sim));
    window.posicionarPilulas?.();
  }
  function fechar() { if (aberta()) mostrar(false); }
  function alternar() {
    if (aberta()) { fechar(); return; }
    if (waiting) return;
    if (typeof closeCmdMenu === 'function') closeCmdMenu();
    mostrar(true);
    if (lista || buscando) desenhar(); else buscar();
  }
  // A cena mudou: o que foi sugerido não vale mais.
  function nova() { vez++; lista = null; recado = ''; erro = buscando = false; fechar(); }

  function desenhar() {
    const cab = `<div class="sug-cab"><b>Ideias para esta cena</b><button type="button" class="sug-fechar" aria-label="Fechar as sugestões" onclick="Sugestoes.fechar()">&#10005;</button></div>`;
    let corpo;
    if (buscando) corpo = '<p class="sug-nota" role="status">Pensando no que dá para fazer...</p>';
    else if (!lista) corpo = `<p class="sug-nota" role="${erro ? 'alert' : 'status'}">${escapeHtml(recado)}</p>${erro ? '<div class="sug-fim"><button type="button" class="tb-botao" onclick="Sugestoes.buscar()">Tentar de novo</button></div>' : ''}`;
    else corpo = `<ul class="sug-lista">${lista.map((s, i) => `<li><button type="button" class="sug-item" onclick="Sugestoes.escolher(${i})">${escapeHtml(s)}</button></li>`).join('')}</ul>
      ${recado ? `<p class="sug-nota" role="alert">${escapeHtml(recado)}</p>` : ''}
      <div class="sug-fim"><span class="sug-nota">Vai para o campo, e você muda antes de enviar.</span><button type="button" class="tb-botao" onclick="Sugestoes.buscar(true)">Outras ideias</button></div>`;
    el('sug-painel').innerHTML = cab + corpo;
    window.posicionarPilulas?.();
  }

  async function buscar(outras) {
    if (buscando || waiting) return;
    const minha = ++vez;
    buscando = true; recado = ''; erro = false;
    desenhar();
    let veio = null;
    try {
      const res = await authFetch(`${API}/api/chat/sugestoes`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ outras: !!outras }),
      });
      const d = await res.json();
      if (minha !== vez) return;
      if (d.aviso) { lista = null; recado = d.aviso; }
      else if (!res.ok || !d.ok) throw new Error(d.error || 'Não deu para buscar sugestões. Tente de novo.');
      else veio = d.sugestoes;
    } catch (e) {
      if (minha !== vez) return;
      erro = true;
      recado = e instanceof SyntaxError || e instanceof TypeError ? 'O servidor não respondeu. Tente de novo.' : e.message;
    }
    buscando = false;
    if (veio) lista = veio;
    desenhar();
    if (veio) window.Anim?.trazer(el('sug-painel'), '.sug-item');
  }

  function escolher(i) {
    const campo = el('chat-input'), texto = lista?.[i];
    if (!texto || waiting) return;
    // O que o jogador já escreveu fica; a sugestão anterior dá lugar à nova.
    const dele = campo.value.trim();
    campo.value = !dele || dele === posta ? texto : `${dele} ${texto}`;
    posta = campo.value;
    fechar();
    autoResize(campo);
    if (typeof focarNoCampo === 'function') focarNoCampo();
    campo.setSelectionRange(campo.value.length, campo.value.length);
    if (typeof destacar === 'function') destacar(campo.closest('#input-row') || campo, 'campo-recebeu');
  }

  document.addEventListener('click', (e) => {
    // O item clicado pode já ter saído da página (a lista foi redesenhada).
    if (aberta() && e.target.isConnected && !e.target.closest('#sugestoes')) fechar();
  });
  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape' || !aberta()) return;
    fechar();
    el('sug-abrir').focus();
  });
  return { alternar, fechar, nova, buscar, escolher, aberta };
})();
