// ═══════════════════════════════════════
//  pecas.js: as peças do tabuleiro (login e menu)
// ═══════════════════════════════════════
//
// Cada campanha é uma peça sextavada com a paisagem do gênero dela. O desenho
// é SVG escrito aqui mesmo: não baixa imagem, fica nítido em qualquer tamanho
// e funciona sem rede.
//
// Espaço de cada paisagem: x de -87 a 87, y de -100 a 100, com a peça centrada
// no zero. Para um gênero ganhar outra variação, basta mais um item na lista
// dele; a campanha escolhe a sua pelo nome, então a peça dela não muda quando
// a ordem da lista muda.
//
// O que se mexe na paisagem (moinho, nuvem, carroça, morcegos) leva a classe
// v-vivo e a do seu movimento; quem anima é o animacoes.css.
const Pecas = (() => {
  const CENAS = {
    fantasia: [
      { lado: '#4f7f5a', arte: `<path d="M-90 -102H90V102H-90z" fill="#cfe6f2"/>
<circle class="v-vivo v-brilho" cx="-26" cy="-62" r="15" fill="#ffe59a"/><path class="v-vivo v-nuvem" d="M-70 -56c4-9 17-9 21-1 8-3 13 3 11 8h-38c-3-4 1-8 6-7z" fill="#ffffff"/>
<path d="M-90 8L-52 -38L-30 -10L-8 -34L30 8z" fill="#a9b8cf"/><path d="M-52 -38l-13 16 8-2 5 5 6-6 6 4zM-8 -34l-11 12 8-1 4 4 6-5 5 3z" fill="#ffffff"/>
<path d="M-90 8C-50 -14 -10 2 20 -2S70 -12 90 -4V102H-90z" fill="#a9d08f"/>
<path d="M-90 50C-50 26 0 52 40 34S76 30 90 34V102H-90z" fill="#86b873"/>
<path d="M-14 102C-30 74 30 66 14 44S22 22 26 12h8c-4 12 -8 18 -2 30S-2 72 22 102z" fill="#efdcae"/>
<g><path d="M6 -26h48v40H6z" fill="#e8e3d8"/><path d="M6 -26h22v40H6z" fill="#f7f4ec"/><path d="M0 -44h14v58H0zM46 -44h14v58H46z" fill="#d8d2c4"/><path d="M0 -44h7v58H0zM46 -44h7v58H46z" fill="#f3efe5"/><path d="M22 -58h16v34H22z" fill="#e2dccf"/><path d="M-3 -44L7 -64l10 20zM43 -44l10 -20 10 20zM19 -58L30 -80l11 22z" fill="#6f58a8"/><path class="v-vivo v-bandeira" d="M30 -80v-10l11 4-11 4z" fill="#c9a64a"/><path d="M6 -26v-6h6v6h6v-6h6v6h6v-6h6v6h6v-6h6v6z" fill="#e8e3d8"/><path d="M24 14V2a6 6 0 0 1 12 0v12z" fill="#5c4a3a"/><path d="M27 -44h6v8h-6zM5 -30h4v8h-4zM51 -30h4v8h-4z" fill="#5b6070"/></g>
<g transform="translate(-58 34) scale(0.9)"><path d="M-2 0h4v7h-4z" fill="#7a5a3a"/><path d="M0 -34L13 0H-13z" fill="#4f7f5a"/><path d="M0 -34L0 0H-13z" fill="#6a9c70"/></g><g transform="translate(-40 42) scale(1.1)"><path d="M-2 0h4v7h-4z" fill="#7a5a3a"/><path d="M0 -34L13 0H-13z" fill="#4f7f5a"/><path d="M0 -34L0 0H-13z" fill="#6a9c70"/></g><g transform="translate(-66 56) scale(1.2)"><path d="M-2 0h4v7h-4z" fill="#7a5a3a"/><path d="M0 -34L13 0H-13z" fill="#4f7f5a"/><path d="M0 -34L0 0H-13z" fill="#6a9c70"/></g><g transform="translate(62 44) scale(0.9)"><path d="M-2 0h4v7h-4z" fill="#7a5a3a"/><path d="M0 -34L13 0H-13z" fill="#4f7f5a"/><path d="M0 -34L0 0H-13z" fill="#6a9c70"/></g><g transform="translate(48 60) scale(1.1)"><path d="M-2 0h4v7h-4z" fill="#7a5a3a"/><path d="M0 -34L13 0H-13z" fill="#4f7f5a"/><path d="M0 -34L0 0H-13z" fill="#6a9c70"/></g>` },
      { lado: '#4b7a58', arte: `<path d="M-90 -102H90V102H-90z" fill="#f6e6cf"/>
<circle class="v-vivo v-brilho" cx="-40" cy="-46" r="17" fill="#fbd58c"/><path d="M-90 -6L-60 -32L-34 -12L0 -44L40 -14L64 -30L90 -6V30H-90z" fill="#c3b7cd"/>
<path d="M-90 4C-50 -14 10 6 90 -10V102H-90z" fill="#b4ce96"/><path d="M-90 34C-40 16 20 44 90 24V102H-90z" fill="#8fb97c"/>
<path d="M-90 78C-40 46 10 74 50 44S78 22 92 18V34C70 40 60 58 34 72S-40 74 -70 104H-90z" fill="#efdcae"/>
<g transform="translate(-70 10) scale(0.9)"><path d="M-2 0h4v7h-4z" fill="#7a5a3a"/><path d="M0 -34L13 0H-13z" fill="#4f7f5a"/><path d="M0 -34L0 0H-13z" fill="#6a9c70"/></g><g transform="translate(-54 16) scale(1.2)"><path d="M-2 0h4v7h-4z" fill="#7a5a3a"/><path d="M0 -34L13 0H-13z" fill="#4f7f5a"/><path d="M0 -34L0 0H-13z" fill="#6a9c70"/></g><g transform="translate(-76 34) scale(1.3)"><path d="M-2 0h4v7h-4z" fill="#7a5a3a"/><path d="M0 -34L13 0H-13z" fill="#4f7f5a"/><path d="M0 -34L0 0H-13z" fill="#6a9c70"/></g><g transform="translate(-34 12) scale(0.8)"><path d="M-2 0h4v7h-4z" fill="#7a5a3a"/><path d="M0 -34L13 0H-13z" fill="#4f7f5a"/><path d="M0 -34L0 0H-13z" fill="#6a9c70"/></g><g transform="translate(60 4) scale(0.9)"><path d="M-2 0h4v7h-4z" fill="#7a5a3a"/><path d="M0 -34L13 0H-13z" fill="#4f7f5a"/><path d="M0 -34L0 0H-13z" fill="#6a9c70"/></g><g transform="translate(44 10) scale(1.1)"><path d="M-2 0h4v7h-4z" fill="#7a5a3a"/><path d="M0 -34L13 0H-13z" fill="#4f7f5a"/><path d="M0 -34L0 0H-13z" fill="#6a9c70"/></g><g transform="translate(74 14) scale(1)"><path d="M-2 0h4v7h-4z" fill="#7a5a3a"/><path d="M0 -34L13 0H-13z" fill="#4f7f5a"/><path d="M0 -34L0 0H-13z" fill="#6a9c70"/></g><g transform="translate(20 92) scale(1.1)"><path d="M-2 0h4v7h-4z" fill="#7a5a3a"/><path d="M0 -34L13 0H-13z" fill="#4f7f5a"/><path d="M0 -34L0 0H-13z" fill="#6a9c70"/></g><g transform="translate(46 90) scale(1.4)"><path d="M-2 0h4v7h-4z" fill="#7a5a3a"/><path d="M0 -34L13 0H-13z" fill="#4f7f5a"/><path d="M0 -34L0 0H-13z" fill="#6a9c70"/></g>
<g transform="translate(-2 48)"><g class="v-vivo v-anda"><path d="M-22 -8h40l-3 13h-34z" fill="#8a5a36"/><path d="M-22 -8c0-24 8-26 20-26s20 2 20 26z" fill="#fbf7ec"/><path d="M-12 -32c-3 6-4 14-4 24h-6c0-16 3-22 10-24zM-2 -34c-2 6-2 16-2 26h6c0-10 0-20-1-26z" fill="#ddd3bd"/><circle cx="-12" cy="8" r="8" fill="none" stroke="#4e3522" stroke-width="3"/><circle cx="10" cy="8" r="8" fill="none" stroke="#4e3522" stroke-width="3"/><path class="v-vivo v-roda" d="M-12 0v16M-20 8h16" stroke="#4e3522" stroke-width="1.5"/><path class="v-vivo v-roda" d="M10 0v16M2 8h16" stroke="#4e3522" stroke-width="1.5"/><path d="M18 2l18 0" stroke="#4e3522" stroke-width="2"/></g></g>` },
      { lado: '#5c8a4e', arte: `<path d="M-90 -102H90V102H-90z" fill="#d3edf2"/>
<circle class="v-vivo v-brilho" cx="38" cy="-58" r="13" fill="#fff0b8"/><path class="v-vivo v-nuvem" d="M-62 -60c4-8 15-8 19-1 7-3 12 2 10 8h-35c-3-4 1-8 6-7z" fill="#ffffff"/>
<path d="M-90 0C-60 -26 -30 -18 0 -10S60 -30 90 -14V102H-90z" fill="#bcd9a0"/><path d="M-90 26C-40 6 20 34 90 14V102H-90z" fill="#9cc583"/>
<path d="M-90 58C-40 40 20 70 90 50V102H-90z" fill="#e6cf7c"/><path d="M-70 64l8 38M-46 60l8 42M-20 62l6 40M8 66l4 36M36 62l2 40M62 58v44" stroke="#c9ae55" stroke-width="3"/>
<path d="M36 34l5-44h18l5 44z" fill="#f3ead8"/><path d="M50 -10h9l5 44H50z" fill="#dccfb4"/><path d="M39 -10c0-12 22-12 22 0z" fill="#8c5a3c"/><path d="M45 34V22a5 5 0 0 1 10 0v12z" fill="#6b4630"/><g class="v-vivo v-gira"><circle cx="50" cy="-16" r="27" fill="none"/><path d="M50 -16L24 -38M50 -16L76 -38M50 -16L28 10M50 -16L72 10" stroke="#6b4630" stroke-width="3"/><path d="M24 -38l10 -2 14 18-4 4zM76 -38l-2 10-18 10-4-6zM28 10l-2-10 18-12 4 6zM72 10l-10 2-12-18 4-6z" fill="#ffffff"/></g>
<path d="M-66 34V10h34v24z" fill="#f6efe0"/><path d="M-72 12L-49 -10L-26 12z" fill="#b8573f"/><path d="M-54 34V20h9v14z" fill="#6b4630"/><path d="M-63 16h6v7h-6zM-41 16h6v7h-6z" fill="#7fb0c9"/>
<path d="M-20 42V22h28v20z" fill="#efe4cd"/><path d="M-25 24L-6 4L13 24z" fill="#8a6fb3"/><path d="M-10 42V30h8v12z" fill="#6b4630"/><path d="M-38 -2v-12h6v18z" fill="#8c5a3c"/>
<g transform="translate(-80 36) scale(0.9)"><path d="M-2 0h4v7h-4z" fill="#7a5a3a"/><path d="M0 -34L13 0H-13z" fill="#4f7f5a"/><path d="M0 -34L0 0H-13z" fill="#6a9c70"/></g><g transform="translate(22 40) scale(0.7)"><path d="M-2 0h4v7h-4z" fill="#7a5a3a"/><path d="M0 -34L13 0H-13z" fill="#4f7f5a"/><path d="M0 -34L0 0H-13z" fill="#6a9c70"/></g><g transform="translate(80 36) scale(0.8)"><path d="M-2 0h4v7h-4z" fill="#7a5a3a"/><path d="M0 -34L13 0H-13z" fill="#4f7f5a"/><path d="M0 -34L0 0H-13z" fill="#6a9c70"/></g>` },
    ],
    dark_fantasy: [
      { lado: '#4b4160', arte: `<path d="M-90 -102H90V102H-90z" fill="#c9bfd9"/>
<circle cx="-34" cy="-50" r="19" fill="#f4e9ff"/><circle cx="-40" cy="-54" r="4" fill="#dccfea"/><circle cx="-29" cy="-44" r="3" fill="#dccfea"/>
<path d="M-90 2L-66 -22L-44 -4L-20 -30L10 0L40 -20L90 8V50H-90z" fill="#a597bd"/>
<path d="M-90 30C-50 6 -10 34 24 14S70 8 90 20V102H-90z" fill="#7f6f9c"/><path d="M-90 66C-40 44 10 74 90 50V102H-90z" fill="#5f5279"/>
<path d="M16 30L20 -30L12 -38V-50h6v6h6v-6h7v6h6v-6h6v12l-8 8 5 60z" fill="#3f3654"/><path d="M42 30V-4h16v34z" fill="#4b4163"/><path d="M39 -4l11 -20 11 20z" fill="#2f2842"/><path class="v-vivo v-luz" d="M27 -22h5v9h-5zM47 4h5v8h-5z" fill="#ffc46b"/><path d="M24 30V16a6 6 0 0 1 12 0v14z" fill="#241f33"/>
<path d="M-50 70c4-18 3-26-2-38M-51 42c-8-4-12-10-13-18M-49 34c6-4 10-10 10-18M-52 32c-3-8-2-14 1-20M-60 33l-9 1M-42 27l8 1" fill="none" stroke="#2f2842" stroke-width="4" stroke-linecap="round"/>
<path class="v-vivo v-voa" d="M-10 -56c4-4 7-3 8 0 2-3 5-4 8 0-3-1-6 0-8 3-2-3-5-4-8-3zM58 -52c3-3 5-2 6 0 1-2 4-3 6 0-2-1-5 0-6 2-1-2-4-3-6-2z" fill="#2f2842"/>` },
    ],
    romance: [
      { lado: '#b5657c', arte: `<path d="M-90 -102H90V102H-90z" fill="#fde3dc"/>
<circle class="v-vivo v-brilho" cx="0" cy="-20" r="34" fill="#ffd9a0"/><circle class="v-vivo v-brilho" cx="0" cy="-20" r="24" fill="#ffe9bf"/><path d="M-90 -2C-60 -26 -30 -10 0 -4S60 -24 90 -6V30H-90z" fill="#e9b3bd"/>
<path d="M-90 8H90V70H-90z" fill="#a9cfe0"/><path d="M-16 14h32M-24 24h48M-14 34h28M-30 46h20M14 48h22" stroke="#fff0d0" stroke-width="3" stroke-linecap="round"/>
<path d="M-90 60C-50 46 -20 64 10 60S60 50 90 58V102H-90z" fill="#94bd84"/>
<path d="M46 66c2-20 0-30-2-42h8c-1 14 2 26 6 42z" fill="#8a5a44"/><path d="M48 34C10 8 18 -30 36 -30c8 0 12 6 12 11 0-5 5-11 13-11C80 -30 84 8 48 34z" fill="#e58aa0"/><path d="M48 34C10 8 18 -30 36 -30c-9 14-4 44 12 64z" fill="#f0a5b6"/>
<path d="M-12 66h34M-12 58h34M-8 66v10M18 66v10M-12 50h34" stroke="#8a5a44" stroke-width="3.5" stroke-linecap="round"/>
<g class="v-vivo v-boia"><path d="M-60 34c-2-8 5-13 9-9 3 3-2 6-1 9 5-4 13-3 16 2-5 7-21 7-24-2z" fill="#ffffff"/><path d="M-50 24l-5 2 4 2z" fill="#e79a3a"/></g><path d="M-70 78l4 4M-40 82l4-4M-56 90l4 3M66 84l4-3" stroke="#f4c9d2" stroke-width="5" stroke-linecap="round"/><path class="v-vivo v-cai" style="animation-delay:0s" d="M30 -10q4-5 8 0q-3 6-8 0z" fill="#f7a9bd"/><path class="v-vivo v-cai" style="animation-delay:1.9s" d="M56 -20q4-5 8 0q-3 6-8 0z" fill="#f7a9bd"/><path class="v-vivo v-cai" style="animation-delay:3.6s" d="M70 -4q4-5 8 0q-3 6-8 0z" fill="#f7a9bd"/>` },
      // A ponte entre as cerejeiras, com as pétalas caindo.
      { lado: '#8d5f86', arte: `<path d="M-90 -102H90V102H-90z" fill="#f9e4ec"/>
<circle class="v-vivo v-brilho" cx="30" cy="-56" r="15" fill="#fff2cf"/><path class="v-vivo v-nuvem" d="M-50 -70c4-8 15-8 19-1 7-3 12 2 10 8h-35c-3-4 1-8 6-7z" fill="#ffffff"/>
<path d="M-90 -4L-50 -34L-22 -14L14 -46L56 -12L90 -28V40H-90z" fill="#d9c3dc"/><path d="M-90 10C-50 -8 20 8 90 -4V102H-90z" fill="#bcd6a6"/>
<path d="M-46 102C-30 70 -26 52 -22 30H26C30 54 36 74 54 102z" fill="#a5d0e2"/><path d="M-14 58h24M-18 76h34M-4 90h28" stroke="#e6f5fa" stroke-width="3" stroke-linecap="round"/>
<path d="M-50 44C-28 8 30 8 52 44H40C24 22 -22 22 -38 44z" fill="#c05a55"/><path d="M-50 32C-28 -4 30 -4 52 32" fill="none" stroke="#9c4340" stroke-width="4.5" stroke-linecap="round"/><path d="M-30 13v14M-10 5v14M12 5v14M32 13v14" stroke="#9c4340" stroke-width="3.5"/>
<path d="M-64 62c4-26 3-44-1-72h9c1 28 4 46 9 72zM55 56c-1-22 0-38 3-58h8c-2 20-1 36 2 58z" fill="#7a5145"/>
<g fill="#f0a3b8"><circle cx="-60" cy="-30" r="21"/><circle cx="-42" cy="-20" r="14"/><circle cx="-74" cy="-14" r="13"/><circle cx="62" cy="-16" r="18"/><circle cx="47" cy="-7" r="12"/><circle cx="74" cy="-4" r="11"/></g><g fill="#f8c6d3"><circle cx="-65" cy="-36" r="10"/><circle cx="-45" cy="-24" r="6"/><circle cx="58" cy="-21" r="9"/><circle cx="74" cy="-7" r="5"/></g>
<g class="v-vivo v-boia" fill="#f0a3b8"><path d="M-6 66l5-3 2 5zM14 82l5-2 1 5zM-20 86l5-3 2 5z"/></g><path d="M-64 78l4 3M-76 70l4 3M70 74l4 3M62 86l4-3" stroke="#f0a3b8" stroke-width="3" stroke-linecap="round"/>` },
      // A noite de festa: a roda-gigante acesa na beira do cais.
      { lado: '#54598f', arte: `<path d="M-90 -102H90V102H-90z" fill="#c9c6ec"/><path d="M-90 -44H90V0H-90z" fill="#dcc9e4"/><path d="M-90 -14H90V50H-90z" fill="#f3cfd8"/>
<g class="v-vivo v-pisca" fill="#ffffff"><circle cx="-60" cy="-58" r="2.4"/><circle cx="-36" cy="-78" r="2"/><circle cx="66" cy="-62" r="2.4"/><circle cx="-70" cy="-24" r="2"/></g><path d="M-52 -40a11 11 0 1 0 10 15a9 9 0 0 1-10 -15z" fill="#fff4d2"/>
<path d="M22 -20L2 50M22 -20L42 50" stroke="#5a5f95" stroke-width="5" stroke-linecap="round"/>
<g class="v-vivo v-gira"><circle cx="22" cy="-20" r="42" fill="none" stroke="#6d72ab" stroke-width="4"/><circle cx="22" cy="-20" r="27" fill="none" stroke="#8f93c4" stroke-width="2"/><path d="M22 -62V22M-20 -20H64M-7.700 -49.700L51.700 9.700M51.700 -49.700L-7.700 9.700" stroke="#8f93c4" stroke-width="2.500"/>
<g stroke="#4b5088" stroke-width="1.500"><circle cx="22" cy="-62" r="7" fill="#f2a0a8"/><circle cx="51.700" cy="-49.700" r="7" fill="#ffd98a"/><circle cx="64" cy="-20" r="7" fill="#a9d8d0"/><circle cx="51.700" cy="9.700" r="7" fill="#f2a0a8"/><circle cx="22" cy="22" r="7" fill="#ffd98a"/><circle cx="-7.700" cy="9.700" r="7" fill="#a9d8d0"/><circle cx="-20" cy="-20" r="7" fill="#f2a0a8"/><circle cx="-7.700" cy="-49.700" r="7" fill="#ffd98a"/></g></g>
<circle cx="22" cy="-20" r="6" fill="#fff4d2" stroke="#4b5088" stroke-width="2"/><path d="M-90 44H90V102H-90z" fill="#7f97c9"/><path d="M-90 44H90V54H-90z" fill="#8a6a5c"/><path d="M-70 54v16M-40 54v16M-10 54v16M20 54v16M50 54v16M78 54v16" stroke="#6d5148" stroke-width="5"/>
<path d="M-70 82h28M-24 88h34M24 80h24M8 96h30" stroke="#ffe3b0" stroke-width="3" stroke-linecap="round"/>
<path d="M-86 -6C-70 8 -52 8 -36 -4" fill="none" stroke="#5a5f95" stroke-width="2"/><path d="M-86 -6v50M-36 -4v48" stroke="#5a5f95" stroke-width="3.500"/><g class="v-vivo v-luz" fill="#ffd98a"><circle cx="-76" cy="2" r="4"/><circle cx="-62" cy="6" r="4"/><circle cx="-48" cy="3" r="4"/></g>
<path d="M-66 44c-1-12 3-14 6-14s6 3 6 14zM-56 44c0-12 4-14 7-14s6 4 6 14z" fill="#2b3050"/><circle cx="-60" cy="25" r="4.500" fill="#2b3050"/><circle cx="-50" cy="25" r="4.500" fill="#2b3050"/>` },
    ],
    horror: [
      { lado: '#3f5a5c', arte: `<path d="M-90 -102H90V102H-90z" fill="#bcd0cd"/>
<circle cx="44" cy="-58" r="15" fill="#eef5e6"/><path d="M-90 4C-40 -22 20 -4 90 -16V102H-90z" fill="#8fadaa"/>
<path d="M-34 20V-18H30V20z" fill="#4a5f66"/><path d="M-40 -18L-2 -46L36 -18z" fill="#34464d"/><path d="M-50 20V-34h20V20z" fill="#43575e"/><path d="M-54 -34L-40 -62L-26 -34z" fill="#2b3b42"/><path d="M14 -40v-14h8v20z" fill="#34464d"/>
<path class="v-vivo v-luz" d="M-44 -24h8v12h-8zM-22 -8h9v12h-9zM12 -8h9v12h-9z" fill="#ffd877"/><path d="M-40 -24v12M-44 -18h8M-17.5 -8v12M-22 -2h9M16.5 -8v12M12 -2h9" stroke="#34464d" stroke-width="1.5"/><path d="M-7 20V4a6 6 0 0 1 12 0v16z" fill="#233036"/>
<path d="M-90 26C-50 8 20 26 90 12V102H-90z" fill="#6f9089"/><path d="M-90 60C-40 42 20 66 90 48V102H-90z" fill="#587871"/>
<path d="M-52 62V48a8 8 0 0 1 16 0v14zM-6 72V56a9 9 0 0 1 18 0v16zM40 60V47a7 7 0 0 1 14 0v13z" fill="#d4ddd8"/><path d="M-44 46v8M-47 49h6M3 54v10M-1 58h8M47 45v8M44 48h6" stroke="#6f8580" stroke-width="2"/>
<path class="v-vivo v-nevoa" d="M-80 34h60M-10 40h70M-60 84h70M30 80h40" stroke="#e8f1ee" stroke-opacity=".55" stroke-width="6" stroke-linecap="round"/>` },
    ],
    misterio: [
      { lado: '#3b4f78', arte: `<path d="M-90 -102H90V102H-90z" fill="#c3d1ea"/><path d="M-86 -44h30v84h-30z" fill="#92a5cc"/><path d="M-30 -60h26v100h-26z" fill="#9fb0d4"/><path d="M56 -52h34v92h-34z" fill="#92a5cc"/><path d="M-62 -26h36v72h-36z" fill="#6479a8"/><path d="M-57 -19h4v5h-4z" fill="#ffe2a0"/><path d="M-48 -19h4v5h-4z" fill="#ffe2a0"/><path d="M-48 -7h4v5h-4z" fill="#ffe2a0"/><path d="M-48 5h4v5h-4z" fill="#ffe2a0"/><path d="M-39 5h4v5h-4z" fill="#ffe2a0"/><path d="M-57 17h4v5h-4z" fill="#ffe2a0"/><path d="M-39 17h4v5h-4z" fill="#ffe2a0"/><path d="M-57 29h4v5h-4z" fill="#ffe2a0"/><path d="M-39 29h4v5h-4z" fill="#ffe2a0"/><path d="M2 -38h34v84h-34z" fill="#6b80b0"/><path d="M16 -31h4v5h-4z" fill="#ffe2a0"/><path d="M25 -31h4v5h-4z" fill="#ffe2a0"/><path d="M7 -19h4v5h-4z" fill="#ffe2a0"/><path d="M25 -19h4v5h-4z" fill="#ffe2a0"/><path d="M7 -7h4v5h-4z" fill="#ffe2a0"/><path d="M25 -7h4v5h-4z" fill="#ffe2a0"/><path d="M7 5h4v5h-4z" fill="#ffe2a0"/><path d="M16 5h4v5h-4z" fill="#ffe2a0"/><path d="M16 17h4v5h-4z" fill="#ffe2a0"/><path d="M16 29h4v5h-4z" fill="#ffe2a0"/><path d="M25 29h4v5h-4z" fill="#ffe2a0"/><path d="M40 -14h30v60h-30z" fill="#5a6f9e"/><path d="M45 -7h4v5h-4z" fill="#ffe2a0"/><path d="M54 -7h4v5h-4z" fill="#ffe2a0"/><path d="M54 5h4v5h-4z" fill="#ffe2a0"/><path d="M54 17h4v5h-4z" fill="#ffe2a0"/><path d="M63 17h4v5h-4z" fill="#ffe2a0"/><path d="M45 29h4v5h-4z" fill="#ffe2a0"/><path d="M63 29h4v5h-4z" fill="#ffe2a0"/>
<path d="M-90 44H90V102H-90z" fill="#8894b4"/><path d="M-90 52H90" stroke="#b3bdd6" stroke-width="5"/><path d="M-70 78h24M-20 78h24M30 78h24" stroke="#d9dfee" stroke-width="4"/>
<path class="v-vivo v-luz" d="M-34 -14L-64 62H-4z" fill="#fff1b5" fill-opacity=".62"/><path d="M-36 62V-16h4v78zM-41 62h14v4h-14z" fill="#2b3350"/><path d="M-41 -14l3-12h8l3 12z" fill="#ffe08a"/><path d="M-43 -14h18M-40 -26h12M-34 -26v-5" stroke="#2b3350" stroke-width="3"/>
<g fill="#2b3350"><path d="M20 66V40c0-8 4-12 9-12s9 4 9 12v26z"/><circle cx="29" cy="20" r="7"/><path d="M18 17h22l-3-3H33l-1-6h-7l-1 6h-3z"/></g><path d="M38 40l10 6" stroke="#2b3350" stroke-width="4" stroke-linecap="round"/><circle cx="53" cy="49" r="5.5" fill="#e4edfb" stroke="#2b3350" stroke-width="3"/>` },
    ],
    scifi: [
      { lado: '#3f5f8f', arte: `<path d="M-90 -102H90V102H-90z" fill="#cfdcf6"/>
<circle cx="34" cy="-48" r="22" fill="#f2b8a0"/><path d="M14 -56c10 4 26 4 40-2M13 -44c12 5 28 4 42-1" stroke="#e09a80" stroke-width="4" fill="none"/><ellipse cx="34" cy="-48" rx="38" ry="8" fill="none" stroke="#6f7fc0" stroke-width="4" transform="rotate(-14 34 -48)"/>
<g class="v-vivo v-pisca" fill="#ffffff"><circle cx="-58" cy="-44" r="2.5"/><circle cx="-34" cy="-64" r="2"/><circle cx="-20" cy="-36" r="2.5"/><circle cx="4" cy="-78" r="2"/><circle cx="-46" cy="-22" r="2"/></g>
<path d="M-90 18C-50 2 20 22 90 6V102H-90z" fill="#b7a6dc"/><path d="M-90 52C-40 34 30 58 90 42V102H-90z" fill="#9a87c8"/>
<path d="M-40 34a36 36 0 0 1 72 0z" fill="#dff4fb" stroke="#5c86b8" stroke-width="3"/><path d="M-26 34V14h12v20zM-10 34V4h14v30zM8 34V18h12v16z" fill="#6f95c6"/><path d="M-23 18h6M-6 10h6M-6 17h6M-6 24h6M11 23h6" stroke="#e9fbff" stroke-width="3"/><path d="M-46 34h84v8h-84z" fill="#5c7cab"/>
<path d="M52 42V4M44 4h16M52 4v-10" stroke="#5c7cab" stroke-width="4"/><circle class="v-vivo v-pisca" cx="52" cy="-8" r="4" fill="#ff8f6b"/>
<path class="v-vivo v-risca" d="M4 -82l13-8" stroke="#ffffff" stroke-width="3" stroke-linecap="round"/><g class="v-vivo v-boia"><path d="M-66 22c-4-14 2-30 8-36 6 6 12 22 8 36z" fill="#ffffff"/><path d="M-66 22l-8 10 2-18zM-50 22l8 10-2-18z" fill="#e2735a"/><circle cx="-58" cy="4" r="4" fill="#6f95c6"/></g><ellipse cx="-30" cy="72" rx="14" ry="5" fill="#8673b6"/><ellipse cx="30" cy="80" rx="18" ry="6" fill="#8673b6"/>` },
    ],
    faroeste: [
      { lado: '#a8642f', arte: `<path d="M-90 -102H90V102H-90z" fill="#fde9c4"/>
<circle class="v-vivo v-brilho" cx="-30" cy="-34" r="22" fill="#fbb65a"/><circle class="v-vivo v-brilho" cx="-30" cy="-34" r="15" fill="#fdcf85"/>
<path d="M-90 20V-8h16l6-10h26l6 12h10V20zM14 20l4-40 6-8h30l8 10 6 38z" fill="#dc8c5a"/><path d="M14 20l4-40 6-8h6l-4 48zM-74 -8l6-10h8l-4 38h-10z" fill="#eba777"/><path d="M18 -6h48M-68 4h30" stroke="#c4733f" stroke-width="3"/>
<path d="M-90 16H90V102H-90z" fill="#f0c98c"/><path d="M-90 50C-40 34 20 58 90 42V102H-90z" fill="#e4b471"/>
<path d="M-10 102C-4 70 8 44 8 18h6C18 46 34 70 46 102z" fill="#f8e3b6"/>
<path d="M-46 66V14a7 7 0 0 1 14 0v52z" fill="#6f9a5c"/><path d="M-44 42h-10a6 6 0 0 1-6-6V26M-34 48h8a6 6 0 0 0 6-6V34" fill="none" stroke="#6f9a5c" stroke-width="8" stroke-linecap="round"/><path d="M-41 16v46" stroke="#92b87e" stroke-width="3" stroke-linecap="round"/>
<path d="M44 48V20h34v28z" fill="#a86a3c"/><path d="M40 20V10h42v10z" fill="#8a5230"/><path d="M56 48V32h10v16z" fill="#5c3620"/><path d="M48 26h5v6h-5zM70 26h5v6h-5z" fill="#ffe2a0"/><path d="M-70 84h10M-20 88h8M60 78h10" stroke="#c9924f" stroke-width="4" stroke-linecap="round"/><g class="v-vivo v-rola" fill="none" stroke="#9a6a35" stroke-width="2" stroke-linecap="round"><circle cx="0" cy="76" r="8"/><path d="M-7 73c5 5 9 1 13 5M-5 81c4-6 8-2 11-8M0 68c-3 5 4 9 1 16"/></g>` },
    ],
  };

  const FACE = '0,-100 86.6,-50 86.6,50 0,100 -86.6,50 -86.6,-50';
  const NAVAL = '#2b3042', OURO = '#c9a64a';
  // Rosto de cada peão, na ordem do grupo: [cor, brilho].
  const ROSTOS = [
    ['#c08a5c', '#f0c9a0'], ['#6a8fbd', '#b9d2ea'], ['#5f9a66', '#bfe0bd'],
    ['#a2596c', '#e6b9c4'], ['#8a70b8', '#d9c8ef'], ['#b4933f', '#f1e0b0'],
    ['#5f8f94', '#c3e0e0'], ['#7f8494', '#d4d6de'],
  ];
  // Onde os peões pisam, do fundo para a frente, conforme o tamanho do grupo.
  const CHAO = {
    1: [[-8, 74, 1]],
    2: [[-27, 65, 1], [13, 78, 1]],
    3: [[-46, 58, .86], [24, 62, .86], [-12, 78, .86]],
    4: [[-52, 50, .78], [40, 54, .78], [-24, 72, .78], [12, 80, .78]],
    5: [[-56, 46, .68], [-24, 48, .68], [40, 52, .68], [-40, 70, .68], [4, 78, .68]],
    6: [[-56, 46, .68], [-24, 48, .68], [42, 52, .68], [-42, 70, .68], [-8, 78, .68], [24, 74, .68]],
  };

  let _seq = 0;

  const _esc = s => String(s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

  // Um número estável a partir do nome (FNV-1a).
  function _numero(texto) {
    let h = 2166136261;
    for (const c of String(texto || '')) h = Math.imul(h ^ c.codePointAt(0), 16777619);
    // Mistura final: sem ela nomes curtos e parecidos caíam na mesma paisagem.
    h = Math.imul(h ^ (h >>> 16), 0x85ebca6b);
    h = Math.imul(h ^ (h >>> 13), 0xc2b2ae35);
    return (h ^ (h >>> 16)) >>> 0;
  }

  // Qual paisagem esta campanha usa, e se ela sai espelhada: com uma paisagem
  // só no gênero, duas campanhas ainda podem ficar diferentes.
  function _escolher(genero, semente) {
    const lista = CENAS[genero] || CENAS.fantasia;
    if (semente === undefined) return { ...lista[0], espelho: false };
    const n = _numero(semente);
    return { ...lista[n % lista.length], espelho: Math.floor(n / lista.length) % 2 === 1 };
  }

  // O número da paisagem, para quem não quer duas iguais lado a lado.
  const cena = (genero, semente) => _numero(semente) % (CENAS[genero] || CENAS.fantasia).length;

  // O <g> de uma peça centrada no zero. `esp` é a espessura da peça.
  function grupo(genero, semente, esp = 8) {
    const { lado, arte, espelho } = _escolher(genero, semente);
    const id = `peca-${++_seq}`;
    return `<clipPath id="${id}"><polygon points="${FACE}"/></clipPath>`
      + `<path d="M-86.6 50V${50 + esp}L0 ${100 + esp}L86.6 ${50 + esp}V50L0 100z" fill="${lado}" stroke="${NAVAL}" stroke-width="2.4" stroke-linejoin="round"/>`
      + `<g clip-path="url(#${id})"><g${espelho ? ' transform="scale(-1 1)"' : ''}>${arte}</g></g>`
      + `<polygon points="${FACE}" fill="none" stroke="${NAVAL}" stroke-width="2.4" stroke-linejoin="round"/>`
      + `<polygon points="${FACE}" transform="scale(.955)" fill="none" stroke="#fff" stroke-opacity=".75" stroke-width="1.6" stroke-linejoin="round"/>`;
  }

  // Um peão em pé no ponto (x, y). Sem letra, é só a peça.
  function peao(i, letra, x, y, t = 1) {
    const [cor, brilho] = ROSTOS[i % ROSTOS.length];
    return `<g transform="translate(${x} ${y}) scale(${(.84 * t).toFixed(3)})">`
      + '<ellipse cx="0" cy="0" rx="18" ry="5.5" fill="#2b3042" fill-opacity=".3"/>'
      + `<path d="M-14 -2c0-8 6-9 7-23H7c1 14 7 15 7 23-6 4-22 4-28 0z" fill="${NAVAL}" stroke="#fff" stroke-width="1.5"/>`
      + `<path d="M-11 -5c6 3 16 3 22 0" fill="none" stroke="${OURO}" stroke-width="2"/>`
      + `<circle cx="0" cy="-42" r="18" fill="${NAVAL}"/><circle cx="0" cy="-42" r="16" fill="#fff"/><circle cx="0" cy="-42" r="14" fill="${cor}"/>`
      + `<ellipse cx="-3" cy="-47" rx="9" ry="7" fill="${brilho}" fill-opacity=".75"/>`
      + (letra ? `<text x="0" y="-36.5" text-anchor="middle" font-family="Cinzel, serif" font-weight="900" font-size="16" fill="#fff" stroke="${NAVAL}" stroke-opacity=".35" stroke-width="2.5" paint-order="stroke">${_esc(letra)}</text>` : '')
      + '</g>';
  }

  // A peça de uma campanha, com o grupo em cima se vier.
  function svg(genero, semente, { grupo: membros = [], esp = 8, anel = false } = {}) {
    const n = Math.min(membros.length, 6);
    const peoes = n
      ? CHAO[n].map(([x, y, t], i) => `<g class="peao-vivo" style="--i:${i}">${peao(membros[i].cor ?? i, (membros[i].nome || '?').charAt(0).toUpperCase(), x, y, t)}</g>`).join('')
      : '';
    const aro = anel
      ? `<g class="peca-aro"><polygon points="${FACE}" fill="none" stroke="${OURO}" stroke-width="21" stroke-linejoin="round"/><polygon points="${FACE}" fill="none" stroke="#fff" stroke-width="14" stroke-linejoin="round"/></g>`
      : '';
    return `<svg class="peca" viewBox="-99 -112 198 ${224 + esp}" aria-hidden="true">${aro}${grupo(genero, semente, esp)}${peoes}</svg>`;
  }

  // O encaixe vazio: nova campanha, importar.
  function vazio(desenho) {
    return `<svg class="peca peca-vazia" viewBox="-99 -112 198 232" aria-hidden="true"><polygon points="${FACE}" fill="#fff" fill-opacity=".7" stroke="#7d8296" stroke-width="3" stroke-dasharray="11 9" stroke-linejoin="round"/>`
      + `<g transform="translate(-25 -25) scale(2.1)" fill="none" stroke="${NAVAL}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${desenho}</g></svg>`;
  }

  // O mundo do login: os sete gêneros juntos, caindo um a um no lugar.
  const MUNDO = [
    ['dark_fantasy', 'Dark fantasy', -.5, -1], ['scifi', 'Sci-fi', .5, -1], ['romance', 'Romance', -1, 0],
    ['fantasia', 'Fantasia', 0, 0], ['faroeste', 'Faroeste', 1, 0], ['horror', 'Horror', -.5, 1], ['misterio', 'Mistério', .5, 1],
  ];
  function mundo() {
    const dx = 180, dy = 158;
    const cai = (i, dentro) => `<g class="peca-cai" style="--i:${i}">${dentro}</g>`;
    const pecas = MUNDO.map(([g, , x, y], i) =>
      cai(i, `<g transform="translate(${x * dx} ${y * dy})">${grupo(g, undefined, 11)}</g>`)).join('');
    const peoes = cai(8, peao(0, '', -25, 52, .85)) + cai(9, peao(1, '', 13, 64, .85));
    const nomes = MUNDO.map(([g, nome, x, y]) => {
      const larg = nome.length * 6.4 + 24, cy = y * dy + (g === 'fantasia' ? 84 : 70);
      return `<g transform="translate(${x * dx} ${cy})"><rect x="${-larg / 2}" y="-11" width="${larg}" height="22" rx="11" fill="#fff" stroke="${NAVAL}" stroke-width="1.3"/>`
        + `<text y="4" text-anchor="middle" font-family="Literata, serif" font-size="11.5" fill="#262a36">${nome}</text></g>`;
    }).join('');
    return `<svg class="mundo" viewBox="-274 -266 548 548" role="img" aria-label="Sete peças de tabuleiro, uma para cada gênero de história: dark fantasy, sci-fi, romance, fantasia, faroeste, horror e mistério">${pecas}${peoes}<g class="mundo-nomes">${cai(10, nomes)}</g></svg>`;
  }

  // O dado de vinte lados, que é a marca do jogo.
  function d20() {
    return '<svg class="d20" viewBox="0 0 76 84" aria-hidden="true"><path d="M38 3l33 19v40L38 81 5 62V22z" fill="#6f58a8" stroke="#2b3042" stroke-width="3" stroke-linejoin="round"/>'
      + '<path d="M38 20l19 33H19z" fill="#8a74c0"/><path d="M38 20l19 33H19zM38 3v17M5 22l14 31M71 22L57 53M19 53l19 28 19-28M5 62l14-9M71 62l-14-9" fill="none" stroke="#fff" stroke-opacity=".65" stroke-width="1.5" stroke-linejoin="round"/>'
      + '<text x="38" y="46" text-anchor="middle" font-family="Cinzel, serif" font-weight="900" font-size="15" fill="#fff">20</text></svg>';
  }

  // A cor do rosto no HTML (os cartões do grupo), igual à do peão.
  function rosto(i) {
    const [cor, brilho] = ROSTOS[i % ROSTOS.length];
    return `radial-gradient(circle at 42% 32%, ${brilho}, ${cor} 75%)`;
  }

  return { cena, svg, vazio, mundo, d20, rosto, cores: (i) => ROSTOS[i % ROSTOS.length] };
})();
window.Pecas = Pecas;
