// ═══════════════════════════════════════
//  reescrever.js: outro texto para a última fala do Mestre
// ═══════════════════════════════════════
//
// O jogador não gostou de como a cena foi escrita e pede outra versão. Muda SÓ
// o texto: o servidor (/api/chat/reescrever) não chama ferramenta nenhuma, então
// dado, ficha, mapa e missão ficam como estão. Rolar de novo não é para isto.
//
// O botão mora na última fala, e só quando ela é a última da conversa gravada:
// quem diz é o servidor, no "done" do turno.
window.Reescrever = (() => {
  const JEITOS = [['', 'De outro jeito'], ['mais curto', 'Mais curto'], ['mais detalhado, com mais imagens e sensações', 'Mais detalhado'],
                  ['mais direto, com menos enfeite', 'Mais direto'], ['com mais diálogo', 'Mais diálogo']];
  const GIRO = '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 8a8 8 0 1 0 1 6M20 3v5.500h-5.500"/></svg>';
  let linha = null, caixa = null, anterior = false, jeito = '', ocupado = false;

  function tirar() {
    if (caixa) caixa.remove();
    linha = caixa = null; anterior = false; jeito = ''; ocupado = false;
  }
  // A última fala do Mestre na tela ganha o botão.
  function marcar() {
    tirar();
    const falas = document.querySelectorAll('#chat-history .msg-row.master');
    linha = falas[falas.length - 1] || null;
    if (!linha) return;
    caixa = document.createElement('div');
    caixa.className = 'fala-acoes';
    linha.appendChild(caixa);
    fechada();
  }
  function fechada(recado) {
    caixa.classList.remove('aberta');
    caixa.innerHTML = `<button type="button" class="fala-botao" id="fala-refazer" onclick="Reescrever.abrir()">${GIRO}Reescrever o texto</button>${
      anterior ? '<button type="button" class="fala-botao" id="fala-voltar" onclick="Reescrever.voltar()">Voltar ao texto anterior</button>' : ''}${
      recado ? `<span class="fala-recado" role="alert">${escapeHtml(recado)}</span>` : ''}`;
  }
  function abrir() {
    if (!caixa || waiting) return;
    jeito = '';
    caixa.classList.add('aberta');
    caixa.innerHTML = `<p class="fala-nota">Muda só o jeito de contar. Os dados, as fichas e o que aconteceu ficam como estão.</p>
      <div class="fala-jeitos" role="group" aria-label="Como reescrever">${JEITOS.map(([v, nome], i) =>
        `<button type="button" class="fala-jeito" aria-pressed="${i === 0}" onclick="Reescrever.escolher(${i})">${nome}</button>`).join('')}</div>
      <label class="fala-campo"><span>Ou diga como prefere</span><input id="fala-pedido" type="text" maxlength="200" placeholder="Ex: com mais suspense" onkeydown="if (event.key === 'Enter') Reescrever.pedir()"></label>
      <div class="fala-fim"><button type="button" class="tb-botao" onclick="Reescrever.fechar()">Deixar como está</button><button type="button" class="tb-botao tb-ouro" id="fala-pedir" onclick="Reescrever.pedir()">Reescrever</button></div>`;
    caixa.scrollIntoView({ block: 'nearest' });
  }
  function escolher(i) {
    jeito = JEITOS[i][0];
    caixa.querySelectorAll('.fala-jeito').forEach((b, j) => b.setAttribute('aria-pressed', String(i === j)));
  }
  function fechar() { if (caixa && !ocupado) fechada(); }

  async function trocar(corpo) {
    if (!caixa || ocupado || waiting) return;
    const minha = linha;
    ocupado = true; waiting = true;
    setInputDisabled(true);
    let recado = '';
    try {
      const res = await authFetch(`${API}/api/chat/reescrever`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo),
      });
      const d = await res.json();
      if (!res.ok || !d.ok) throw new Error(d.error || 'Não deu para reescrever. Tente de novo.');
      const bolha = minha.querySelector('.msg-bubble');
      bolha.innerHTML = renderMarkdown(d.texto);
      if (typeof animacoesLigadas === 'function' && animacoesLigadas()) {
        bolha.classList.remove('fala-nova');
        void bolha.offsetWidth;
        [...bolha.children].forEach((b, i) => b.style.setProperty('--i', Math.min(i, 12)));
        bolha.classList.add('fala-nova');
      }
      anterior = !corpo.voltar;
      minha.scrollIntoView({ block: 'nearest' });
    } catch (e) {
      recado = e instanceof SyntaxError || e instanceof TypeError ? 'O servidor não respondeu. Tente de novo.' : e.message;
    } finally {
      ocupado = false; waiting = false;
      setInputDisabled(false);
    }
    if (caixa && linha === minha) fechada(recado);
  }
  function pedir() {
    if (!caixa || ocupado || waiting) return;
    const pedido = [jeito, (document.getElementById('fala-pedido')?.value || '').trim()].filter(Boolean).join('; ');
    caixa.classList.remove('aberta');
    caixa.innerHTML = '<p class="fala-nota" role="status">O Mestre está reescrevendo a cena...</p>';
    trocar({ pedido });
  }
  return { marcar, tirar, abrir, fechar, escolher, pedir, voltar: () => trocar({ voltar: true }) };
})();
