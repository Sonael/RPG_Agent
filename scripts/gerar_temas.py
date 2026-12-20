#!/usr/bin/env python3
"""
Gera static/css/temas.css: as mesas do jogo.

Um tema não é só uma paleta. Cada um é uma mesa diferente: o material da
moldura, o desenho do tampo, a ferragem dos cantos, a letra dos títulos e o
que se move em volta. Tudo isso sai daqui porque é quase todo SVG embutido no
CSS, ruim de escrever e pior de revisar à mão.

    python scripts/gerar_temas.py            # reescreve o temas.css
    python scripts/gerar_temas.py --conferir # sai com 1 se estiver desatualizado

O contraste de cada cor de texto contra cada fundo do tema é conferido antes de
gravar (conferir_contraste). As telas só conhecem os tokens --tb-*; a lista que
aparece nas configurações é a THEMES de static/js/utils.js, com os mesmos ids
(tests/test_temas.py confere que as duas batem).
"""
import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "static" / "css" / "temas.css"


# ═══ SVG ═══════════════════════════════════════════════════════════════

def svg(l, a, corpo):
    """Um SVG pronto para o url() do CSS."""
    s = f"<svg xmlns='http://www.w3.org/2000/svg' width='{l}' height='{a}' viewBox='0 0 {l} {a}'>{corpo}</svg>"
    s = " ".join(s.split()).replace('"', "'")
    for de, para in (("%", "%25"), ("#", "%23"), ("<", "%3C"), (">", "%3E")):
        s = s.replace(de, para)
    return f'url("data:image/svg+xml,{s}")'


def n(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def pol(cx, cy, r, graus):
    a = math.radians(graus)
    return cx + r * math.cos(a), cy + r * math.sin(a)


def poligono(pontos, extra):
    return f"<polygon points='{' '.join(f'{n(x)},{n(y)}' for x, y in pontos)}' {extra}/>"


def estrela(cx, cy, pontas, fora, dentro, extra, giro=-90):
    ps = [pol(cx, cy, fora if i % 2 == 0 else dentro, giro + 180 * i / pontas) for i in range(pontas * 2)]
    return poligono(ps, extra)


def folha(x, y, t, giro, cor, veio="#ffffff55"):
    return (f"<g transform='translate({n(x)} {n(y)}) rotate({giro})'>"
            f"<path d='M0 0C{n(t*.3)} {n(-t*.42)} {n(t*.75)} {n(-t*.4)} {n(t)} 0C{n(t*.75)} {n(t*.4)} {n(t*.3)} {n(t*.42)} 0 0Z' fill='{cor}'/>"
            f"<path d='M0 0H{n(t*.86)}' stroke='{veio}' fill='none'/></g>")


def flor(cx, cy, r, cor, miolo, giro=0):
    s = ""
    for i in range(5):
        s += (f"<path transform='translate({n(cx)} {n(cy)}) rotate({giro + 72 * i})' "
              f"d='M0 0C{n(-r*.62)} {n(-r*.35)} {n(-r*.5)} {n(-r)} {n(-r*.12)} {n(-r)}L0 {n(-r*.82)}L{n(r*.12)} {n(-r)}"
              f"C{n(r*.5)} {n(-r)} {n(r*.62)} {n(-r*.35)} 0 0Z' fill='{cor}'/>")
    return s + f"<circle cx='{n(cx)}' cy='{n(cy)}' r='{n(r*.2)}' fill='{miolo}'/>"


def cantoneira(fundo, borda):
    """A chapa que abraça a quina da moldura; os braços correm pelas bordas."""
    return f"<path d='M0 0H104L94 17H46Q17 17 17 46V94L0 104Z' fill='{fundo}' stroke='{borda}' stroke-width='2'/>"


def tachas(cor, brilho, pontos):
    return "".join(f"<circle cx='{x}' cy='{y}' r='3.4' fill='{cor}'/><circle cx='{x - 1}' cy='{y - 1}' r='1.2' fill='{brilho}'/>"
                   for x, y in pontos)


BRACOS = [(58, 9), (82, 9), (9, 58), (9, 82)]


# ═══ Os tampos (um ladrilho que se repete) ═════════════════════════════

def tampo_constelacoes():
    e = [(22, 40), (64, 18), (98, 58), (142, 44), (170, 92), (204, 70), (50, 130), (92, 156), (76, 204),
         (134, 190), (182, 168), (222, 212), (18, 218), (226, 132)]
    linhas = "M22 40L64 18L98 58L142 44L170 92L204 70M50 130L92 156L76 204M92 156L134 190L182 168"
    return (240, 240, f"<path d='{linhas}' stroke='#d9c88f' stroke-opacity='.17' fill='none'/>"
            + "".join(f"<circle cx='{x}' cy='{y}' r='{1 + (i % 3) * .5}' fill='#fff3cf' fill-opacity='{.35 + (i % 4) * .12:.2f}'/>"
                      for i, (x, y) in enumerate(e))
            + estrela(64, 18, 4, 7, 1.5, "fill='#ffe9ac' fill-opacity='.6'")
            + estrela(182, 168, 4, 6, 1.4, "fill='#cdd6ff' fill-opacity='.6'"))


def tampo_gelo():
    def floco(cx, cy, r, g=0):
        braco = (f"M0 0V{-r}M0 {n(-r*.55)}L{n(-r*.24)} {n(-r*.8)}M0 {n(-r*.55)}L{n(r*.24)} {n(-r*.8)}"
                 f"M0 {n(-r*.3)}L{n(-r*.15)} {n(-r*.45)}M0 {n(-r*.3)}L{n(r*.15)} {n(-r*.45)}")
        return "".join(f"<path transform='translate({cx} {cy}) rotate({g + i * 60})' d='{braco}'/>" for i in range(6))
    return (220, 220, "<path d='M110 0L96 62L150 96L220 80M96 62L0 110M150 96L128 220M0 220L60 128' stroke='#ffffff' stroke-opacity='.75' fill='none'/>"
            "<g fill='none' stroke='#5f8fb8' stroke-opacity='.16' stroke-width='1.3' stroke-linecap='round'>"
            f"{floco(56, 60, 34)}{floco(166, 168, 24, 15)}{floco(168, 44, 13, 8)}{floco(40, 178, 15, 20)}</g>")


def tampo_folhas():
    c = ["#5d7a3a", "#7c8f3f", "#476b45"]
    folhas = [(30, 44, 46, -30), (128, 26, 38, 40), (180, 108, 48, 150), (70, 128, 40, 80), (132, 168, 44, -60),
              (24, 190, 36, 15), (200, 198, 34, -110)]
    return 230, 230, f"<g opacity='.12'>{''.join(folha(x, y, t, g, c[i % 3], '#f8fae9') for i, (x, y, t, g) in enumerate(folhas))}</g>"


def tampo_ondas():
    s = ""
    for y, xs in ((20, (0, 40, 80)), (40, (20, 60))):
        for x in xs:
            s += "".join(f"<path d='M{x - r} {y}A{r} {r} 0 0 1 {x + r} {y}'/>" for r in (19, 13, 7))
    return 80, 40, f"<g fill='none' stroke='#2f7d8c' stroke-opacity='.15' stroke-width='1.2'>{s}</g>"


def tampo_escamas():
    s = ""
    for y, xs in ((0, (0, 44)), (22, (22,)), (44, (0, 44)), (-22, (22,))):
        for x in xs:
            s += f"<path d='M{x - 22} {y}Q{x - 20} {y + 21} {x} {y + 26}Q{x + 20} {y + 21} {x + 22} {y}'/><path d='M{x} {y + 6}V{y + 18}' stroke-opacity='.5'/>"
    return 44, 44, f"<g fill='none' stroke='#ff8b4d' opacity='.13' stroke-width='1.3'>{s}</g>"


def tampo_dunas():
    s = "".join(f"<path d='M0 {y}Q55 {y - 26} 110 {y}T220 {y}'/>" for y in range(18, 180, 18))
    return 220, 162, f"<g fill='none' stroke='#b9722f' stroke-opacity='.15' stroke-width='1.3'>{s}</g>"


def tampo_asanoha():
    """Folha de cânhamo, a trama dos quimonos de festival."""
    def rosa(cx, cy):
        s = ""
        for i in range(6):
            x1, y1 = pol(cx, cy, 34.64, 30 + 60 * i)
            mx, my = pol(cx, cy, 20, 60 * i)
            x2, y2 = pol(cx, cy, 34.64, 30 + 60 * (i - 1))
            s += (f"M{n(cx)} {n(cy)}L{n(x1)} {n(y1)}L{n(mx)} {n(my)}L{n(x2)} {n(y2)}M{n(cx)} {n(cy)}L{n(mx)} {n(my)}")
        return s
    d = "".join(rosa(*p) for p in [(0, 0), (60, 0), (30, 52), (0, 104), (60, 104)])
    return 60, 104, f"<path d='{d}' fill='none' stroke='#b8324f' stroke-opacity='.11'/>"


def tampo_hexagonos():
    return (84, 48, "<path d='M14 0L0 24L14 48H42L56 24L42 0ZM56 24H84' fill='none' stroke='#54e3d4' stroke-opacity='.12'/>"
            "<circle cx='56' cy='24' r='1.6' fill='#54e3d4' fill-opacity='.3'/><circle cx='0' cy='24' r='1.6' fill='#54e3d4' fill-opacity='.18'/>")


def tampo_traceria():
    """Arcos e quadrifólios: o rendado de pedra das janelas."""
    return (120, 120, "<g fill='none' stroke='#cdaaff' stroke-opacity='.1' stroke-width='1.4'>"
            "<path d='M0 120V70Q4 24 60 0Q116 24 120 70V120M30 120V84Q32 58 60 44Q88 58 90 84V120M60 120V44'/>"
            "<circle cx='53' cy='26' r='8'/><circle cx='67' cy='26' r='8'/><circle cx='60' cy='19' r='8'/><circle cx='60' cy='33' r='8'/></g>")


def tampo_tabuas():
    s = ""
    for i, y in enumerate((0, 64, 128)):
        x = (120, 290, 40)[i]
        s += (f"<path d='M0 {y + .5}H360M{x} {y}V{y + 64}' stroke='#7a4a22' stroke-opacity='.32' stroke-width='1.6'/>"
              f"<path d='M0 {y + 2.2}H360' stroke='#fff3d6' stroke-opacity='.5'/>")
        s += "".join(f"<path d='M0 {y + k}Q90 {y + k - 7} 180 {y + k}T360 {y + k}' stroke='#8a5628' stroke-opacity='.11' fill='none'/>"
                     for k in (14, 26, 40, 52))
    return (360, 192, s + "<g fill='none' stroke='#7a4a22' stroke-opacity='.18'><ellipse cx='214' cy='34' rx='20' ry='7'/>"
            "<ellipse cx='214' cy='34' rx='11' ry='3.6'/><ellipse cx='88' cy='162' rx='16' ry='6'/></g>")


# ═══ As molduras (o material, também em ladrilho) ══════════════════════

def ladrilho(l, a, corpo, escala=1):
    return f"{svg(l, a, corpo)} 0 0 / {n(l * escala)}px {n(a * escala)}px border-box"


def moldura_astrolabio():
    return ladrilho(24, 24, "<path fill='#39406f' d='M0 0H24V24H0Z'/><path d='M0 12H24M12 0V24' stroke='#e3c987' stroke-opacity='.26'/>"
                    "<circle cx='12' cy='12' r='2.4' fill='#e3c987'/>"
                    + "".join(f"<circle cx='{x}' cy='{y}' r='1.2' fill='#e3c987'/>" for x in (0, 24) for y in (0, 24)))


def moldura_gelo():
    return ("linear-gradient(128deg, #7ea9cc 0%, #e6f4fd 9%, #a9cde6 17%, #f6fcff 26%, #6f9cc2 38%, #d9edf9 49%, "
            "#8fb8d8 60%, #f2faff 71%, #7aa6ca 84%, #cfe6f6 100%) border-box")


def moldura_corda():
    return ("repeating-linear-gradient(48deg, #7a5a30 0 1.5px, #b89458 1.5px 4px, #ecd5a4 4px 7px, "
            "#cdaa6c 7px 10px, #8d6b3b 10px 11.5px) border-box")


def moldura_laca():
    return ("linear-gradient(160deg, #c8344a 0%, #8f1d33 22%, #d24a5c 38%, #9a2239 58%, #7c172b 78%, #bd3046 100%) border-box")


def veios(l, a, base, claro, escuro, ys):
    s = f"<path fill='{base}' d='M0 0H{l}V{a}H0Z'/>"
    for i, y in enumerate(ys):
        cor, esp = (escuro, 2.2) if i % 2 else (claro, 1.6)
        s += f"<path d='M0 {y}Q{l / 4:g} {y - 5 + i % 3 * 3} {l / 2:g} {y}T{l} {y}' stroke='{cor}' stroke-width='{esp}' fill='none'/>"
    return s


def moldura_casca():
    return ladrilho(90, 60, veios(90, 60, "#5b4328", "#7d6038", "#3d2b17", (4, 13, 21, 32, 41, 50))
                    + "<ellipse cx='62' cy='26' rx='8' ry='4' fill='#3d2b17'/><g fill='#8aa552'><circle cx='20' cy='44' r='4'/>"
                    "<circle cx='27' cy='48' r='3'/><circle cx='76' cy='8' r='3.4'/><circle cx='48' cy='6' r='2.6'/></g>")


def moldura_nogueira():
    return ladrilho(140, 48, veios(140, 48, "#4b2b15", "#6d4323", "#341b0b", (5, 11, 18, 26, 33, 41)))


def moldura_lava():
    f = "M0 18L16 12L24 26L40 20L52 34L70 28L80 18M24 26L18 46L30 62L26 80M52 34L56 54L46 66L54 80M56 54L80 60M0 60L18 46M40 20L26 0M54 0L52 10"
    return ladrilho(80, 80, "<path fill='#1a0c0b' d='M0 0H80V80H0Z'/>"
                    f"<path d='{f}' stroke='#c2300f' stroke-width='4.5' stroke-opacity='.55' fill='none'/><path d='{f}' stroke='#ffb054' stroke-width='1.8' fill='none'/>", .62)


def moldura_azulejo():
    return ladrilho(20, 20, "<path fill='#11757a' d='M0 0H20V20H0Z'/><path d='M10 0L20 10L10 20L0 10Z' fill='#f5e3bd'/>"
                    "<path d='M10 4.5L15.5 10L10 15.5L4.5 10Z' fill='#b8481f'/><circle cx='10' cy='10' r='1.8' fill='#f0b840'/>")


def moldura_casco():
    rebites = "".join(f"<circle cx='{x}' cy='{y}' r='1.8' fill='#91b1bb'/>" for x in (9, 51, 69, 111) for y in (9, 51, 69, 111))
    return ladrilho(120, 120, "<path fill='#35505b' d='M0 0H120V120H0Z'/><path d='M0 0H120M0 60H120M0 0V120M60 0V120' stroke='#16282f' stroke-width='3'/>"
                    "<path d='M0 2.5H120M0 62.5H120M2.5 0V120M62.5 0V120' stroke='#6d8f9b' stroke-opacity='.6'/>" + rebites
                    + "<path d='M24 7H36M6 84V96' stroke='#54e3d4' stroke-width='3' stroke-linecap='round'/>"
                    "<path d='M84 67H96M67 24V36' stroke='#ffb454' stroke-width='3' stroke-linecap='round'/>")


def moldura_vitral():
    cacos = [("0,0 26,0 18,22 0,16", "#8e2b52"), ("26,0 54,0 60,18 40,30 18,22", "#2f6aa8"), ("54,0 84,0 84,20 60,18", "#d8952e"),
             ("0,16 18,22 14,48 0,44", "#3c8a5a"), ("18,22 40,30 38,54 14,48", "#c9a13a"), ("40,30 60,18 84,20 84,40 62,52 38,54", "#7a3fa0"),
             ("0,44 14,48 24,84 0,84", "#2f6aa8"), ("14,48 38,54 50,84 24,84", "#b23a3a"), ("38,54 62,52 72,84 50,84", "#2e8d94"),
             ("62,52 84,40 84,84 72,84", "#8e2b52")]
    return ladrilho(84, 84, "<path fill='#15101c' d='M0 0H84V84H0Z'/><g stroke='#15101c' stroke-width='3' stroke-linejoin='round'>"
                    + "".join(f"<polygon points='{p}' fill='{c}'/>" for p, c in cacos)
                    + "</g><path d='M4 6L14 3M44 8L52 6M22 28L32 32M66 26L78 25M8 56L14 70' stroke='#fff' stroke-opacity='.35' stroke-width='2' stroke-linecap='round'/>")


# ═══ As ferragens dos cantos (desenhadas para o alto à esquerda) ═══════

def canto_lua():
    return (cantoneira("#e3c987", "#8f7434") + "<circle cx='27' cy='27' r='19' fill='#1b2145' stroke='#e3c987' stroke-width='3'/>"
            "<circle cx='27' cy='27' r='22' fill='none' stroke='#8f7434'/><path d='M31 14A13.5 13.5 0 1 0 40 32A11 11 0 0 1 31 14Z' fill='#ffeeb8'/>"
            + estrela(35, 23, 4, 4.5, 1.2, "fill='#fff'") + "".join(estrela(x, y, 4, 5, 1.4, "fill='#39406f'") for x, y in BRACOS))


def canto_gelo():
    s = ""
    for bx, by, px, py, w, c in [(0, 60, 24, 92, 14, "#bfe0f3"), (60, 0, 92, 24, 14, "#bfe0f3"), (0, 34, 34, 64, 16, "#e8f6fe"),
                                 (34, 0, 64, 34, 16, "#e8f6fe"), (0, 0, 52, 52, 24, "#ffffff"), (0, 84, 12, 114, 9, "#e8f6fe"),
                                 (84, 0, 114, 12, 9, "#e8f6fe")]:
        d = math.hypot(px - bx, py - by)
        ux, uy = (px - bx) / d, (py - by) / d
        s += poligono([(bx - uy * w, by + ux * w), (px, py), (bx + uy * w, by - ux * w)],
                      f"fill='{c}' stroke='#5b8fb8' stroke-width='1.3' stroke-linejoin='round'")
        s += f"<path d='M{bx} {by}L{px} {py}' stroke='#8fbcdc'/>"
    return s


def canto_folhas():
    ramo = "M4 112C4 60 8 22 24 18C40 10 70 4 112 4"
    s = (f"<path d='{ramo}' stroke='#3d2b17' stroke-width='7' fill='none' stroke-linecap='round'/>"
         f"<path d='{ramo}' stroke='#7d6038' stroke-width='2.4' fill='none' stroke-linecap='round'/>")
    for x, y, t, g, c in [(22, 20, 30, 45, "#5f8a3c"), (20, 22, 26, 100, "#86a84c"), (24, 18, 26, -8, "#86a84c"), (54, 8, 24, 30, "#4d7a3a"),
                          (78, 6, 20, 38, "#9bb85a"), (8, 54, 24, 60, "#4d7a3a"), (6, 78, 20, 52, "#9bb85a")]:
        s += folha(x, y, t, g, c, "#e9f2c8")
    return s + "".join(f"<circle cx='{x}' cy='{y}' r='4.2' fill='#b5452c'/><circle cx='{x - 1.4}' cy='{y - 1.4}' r='1.3' fill='#ffd9c2'/>"
                       for x, y in [(20, 14), (28, 12), (14, 24)])


def canto_bussola():
    return (cantoneira("#c8954a", "#6e4c1c") + "<circle cx='28' cy='28' r='23' fill='#fdf6e4' stroke='#6e4c1c' stroke-width='2'/>"
            "<circle cx='28' cy='28' r='20' fill='none' stroke='#c8954a' stroke-width='1.2'/>"
            + estrela(28, 28, 4, 12, 4, "fill='#c8954a'", -45) + estrela(28, 28, 4, 19, 4, "fill='#14405c'")
            + poligono([(28, 9), (31, 25), (28, 28), (25, 25)], "fill='#b4462f'")
            + "<circle cx='28' cy='28' r='2.6' fill='#fdf6e4'/>" + tachas("#6e4c1c", "#f7dda8", BRACOS))


def canto_garras():
    s = cantoneira("#3a1512", "#ff8a3c")
    for d in ("M20 12C38 14 48 24 51 48C42 34 32 28 18 26Z", "M54 8C74 10 86 20 90 42C80 28 70 22 52 20Z",
              "M8 54C10 74 20 86 42 90C28 80 22 70 20 52Z"):
        s += f"<path d='{d}' fill='#f6d9a6' stroke='#5b2410' stroke-width='1.8'/>"
    return (s + "<path d='M24 8L38 17L34 34L17 38L8 24Z' fill='#ff6a2b' stroke='#ffd08a' stroke-width='2'/>"
            "<path d='M24 8L25 22L38 17M25 22L34 34M25 22L17 38M25 22L8 24' stroke='#ffd08a' stroke-opacity='.75' fill='none'/>")


def canto_sol():
    s = cantoneira("#d39a32", "#7a3418")
    for i in range(16):
        g = 22.5 * i
        s += poligono([pol(26, 26, 14, g - 10), pol(26, 26, 22 if i % 2 else 27, g), pol(26, 26, 14, g + 10)],
                      "fill='#b8481f' stroke='#7a3418' stroke-width='.8'")
    s += ("<circle cx='26' cy='26' r='14' fill='#f7c64f' stroke='#7a3418' stroke-width='1.6'/>"
          "<path d='M20 24Q22 21 24 24M28 24Q30 21 32 24M20 30Q26 35 32 30' stroke='#7a3418' stroke-width='1.6' fill='none' stroke-linecap='round'/>")
    return s + "".join(f"<path transform='translate({x} {y}) rotate(45)' d='M-4 -4H4V4H-4Z' fill='#11757a' stroke='#f5e3bd'/>" for x, y in BRACOS)


def canto_cerejeira():
    s = ("<path d='M2 116C2 70 8 30 26 22C44 12 74 4 116 3M26 22C34 30 42 34 56 36M8 62C16 66 20 72 24 82' "
         "stroke='#4a2417' stroke-width='5' fill='none' stroke-linecap='round'/>")
    for x, y, r, c, g in [(26, 24, 17, "#f7a8bd", 10), (56, 34, 11, "#fbd0da", 30), (62, 11, 12, "#f48fab", 0), (90, 7, 9, "#fbd0da", 20),
                          (10, 62, 12, "#f48fab", 45), (25, 84, 9, "#fbd0da", 12), (6, 92, 9, "#f7a8bd", 60)]:
        s += flor(x, y, r, c, "#c22f52", g)
    return s


def canto_estacao():
    return ("<path d='M0 0H112L98 18H50L18 50V98L0 112Z' fill='#1d333c' stroke='#54e3d4' stroke-width='2'/>"
            "<path d='M14 58L58 14L70 14L14 70Z' fill='#ffb454'/>"
            "<path d='M14 60L24 60M20 52L32 52M28 44L40 44M36 36L48 36M44 28L56 28M52 20L64 20' stroke='#1d333c' stroke-width='3.4'/>"
            "<circle cx='20' cy='20' r='8' fill='#0a171c' stroke='#54e3d4' stroke-width='2'/><circle cx='20' cy='20' r='3.4' fill='#54e3d4'/>"
            "<path d='M78 9H92M9 78V92' stroke='#54e3d4' stroke-width='3' stroke-linecap='round'/>")


def canto_rosacea():
    cores = ["#b23a3a", "#d8952e", "#3c8a5a", "#2f6aa8", "#7a3fa0", "#8e2b52", "#2e8d94", "#c9a13a"]
    s = cantoneira("#2a2033", "#e2b857") + "<g transform='translate(1 1) scale(.82)'><circle cx='30' cy='30' r='27' fill='#15101c' stroke='#e2b857' stroke-width='2.8'/>"
    for i, cor in enumerate(cores):
        a, b = pol(30, 30, 23, 45 * i + 4), pol(30, 30, 23, 45 * i + 41)
        c, d = pol(30, 30, 9.5, 45 * i + 33), pol(30, 30, 9.5, 45 * i + 12)
        s += (f"<path d='M{n(a[0])} {n(a[1])}A23 23 0 0 1 {n(b[0])} {n(b[1])}L{n(c[0])} {n(c[1])}L{n(d[0])} {n(d[1])}Z' fill='{cor}'/>")
    return (s + "<circle cx='30' cy='30' r='6.6' fill='#f4d98a'/></g>"
            + "".join(f"<path transform='translate({x} {y}) rotate(45)' d='M-4 -4H4V4H-4Z' fill='{cores[i * 2]}'/>"
                      for i, (x, y) in enumerate([(70, 9), (88, 9), (9, 70), (9, 88)])))


def canto_ferro():
    return (cantoneira("#3a3833", "#191713")
            + "<path d='M3 3H96L90 13H44Q13 13 13 44V90L3 96Z' fill='none' stroke='#7c776b' stroke-width='1.4'/>"
            "<path d='M17 46Q17 17 46 17L34 34Z' fill='#3a3833' stroke='#191713' stroke-width='2'/>"
            + tachas("#8d877a", "#e0dac9", [(58, 8), (84, 8), (8, 58), (8, 84), (14, 14), (28, 28)]))


# ═══ Os temas ══════════════════════════════════════════════════════════

# Os seis primeiros ids são os dos temas antigos: quem já tinha escolhido um
# abre a versão nova dele.
TEMAS = [
    dict(id="noite-tinta", escuro=True, nome="Observatório", titulo="'Marcellus SC', serif",
         fora="#0b0e1f", mesa="#161a36", luz="#232a55", papel="#222849", papel2="#1b203d",
         contorno="#e3c987", sobre_contorno="#1a1d36", aro="#141834", ouro="#c9a85c", botao="#e3c987", sobre_botao="#1a1d36",
         tinta="#f0ecff", tinta2="#b4b9dc", linha="#3d4577", acento="#a9bbff", verde="#8fd18a", vermelho="#ff9aa8",
         sombra="4, 6, 20", moldura="clamp(8px, 1vw, 15px)", estante="#39406f",
         tampo=tampo_constelacoes, quadro=moldura_astrolabio, canto=canto_lua, ambiente="estrelas"),
    dict(id="ardosia", nome="Reino do Gelo", titulo="'Philosopher', sans-serif",
         fora="#c5d7e6", mesa="#e1edf6", luz="#f8fcff", papel="#ffffff", papel2="#f2f8fc",
         contorno="#24507a", sobre_contorno="#ffffff", aro="#1d3f61", ouro="#86abc9", botao="#2a6391", sobre_botao="#f5fbff",
         tinta="#1b2d40", tinta2="#4a6076", linha="#c8d9e7", acento="#2f62a3", verde="#24713f", vermelho="#9c2f50",
         sombra="36, 70, 102", moldura="clamp(7px, .95vw, 14px)", estante="#b9d3e6",
         tampo=tampo_gelo, quadro=moldura_gelo, canto=canto_gelo, ambiente="neve"),
    dict(id="floresta", nome="Clareira Antiga", titulo="'Almendra', serif",
         fora="#cfd8b8", mesa="#e6ecd3", luz="#f8faea", papel="#fffef6", papel2="#f5f6e6",
         contorno="#2f4a2c", sobre_contorno="#fffef0", aro="#263c24", ouro="#a98c3a", botao="#5a6b1f", sobre_botao="#fffef0",
         tinta="#24301f", tinta2="#50604a", linha="#d3dabb", acento="#99401f", verde="#2c6e35", vermelho="#9a2f2a",
         sombra="42, 56, 30", moldura="clamp(8px, 1.05vw, 16px)", estante="#c2a878",
         tampo=tampo_folhas, quadro=moldura_casca, canto=canto_folhas, ambiente="vagalumes"),
    dict(id="oceano", nome="Carta Náutica", titulo="'IM Fell English SC', serif",
         fora="#b9d3d3", mesa="#dcebe8", luz="#f7fbf6", papel="#fffdf5", papel2="#f4f7ee",
         contorno="#14405c", sobre_contorno="#fffdf5", aro="#12344b", ouro="#c08a3e", botao="#14576b", sobre_botao="#fffdf5",
         tinta="#16303f", tinta2="#456070", linha="#c9dad6", acento="#a53c26", verde="#20704f", vermelho="#9b2d3c",
         sombra="18, 52, 75", moldura="clamp(7px, .95vw, 14px)", estante="#d9bf8c",
         tampo=tampo_ondas, quadro=moldura_corda, canto=canto_bussola, ambiente=""),
    dict(id="sangue-dragao", escuro=True, nome="Covil do Dragão", titulo="'Metamorphous', serif",
         fora="#100707", mesa="#1f0f0e", luz="#3c1812", papel="#2c1714", papel2="#24120f",
         contorno="#f0a24a", sobre_contorno="#2a1008", aro="#230d0a", ouro="#e2702c", botao="#ffb054", sobre_botao="#2a1008",
         tinta="#fbe8dc", tinta2="#d0aa9b", linha="#5b2d26", acento="#ffa26e", verde="#86cf85", vermelho="#ff8b7a",
         sombra="0, 0, 0", moldura="clamp(8px, 1.05vw, 16px)", estante="#4b1d14",
         tampo=tampo_escamas, quadro=moldura_lava, canto=canto_garras, ambiente="brasas"),
    dict(id="poeira-ouro", nome="Caravana do Deserto", titulo="'El Messiri', sans-serif",
         fora="#dfbf8d", mesa="#f3e0bd", luz="#fef5e0", papel="#fffaf0", papel2="#faf0dc",
         contorno="#7a3418", sobre_contorno="#fff6e4", aro="#5b2712", ouro="#d39a32", botao="#a8441c", sobre_botao="#fff6e4",
         tinta="#3a2413", tinta2="#70533a", linha="#e6cfa8", acento="#0c686d", verde="#4b6b1e", vermelho="#a02c22",
         sombra="91, 39, 18", moldura="clamp(8px, 1.05vw, 16px)", estante="#d9a866",
         tampo=tampo_dunas, quadro=moldura_azulejo, canto=canto_sol, ambiente="poeira"),
    dict(id="cerejeiras", nome="Festival das Cerejeiras", titulo="'Kaisei Decol', serif",
         fora="#f0ced4", mesa="#fae6e8", luz="#fffafa", papel="#fffdfc", papel2="#fdf3f3",
         contorno="#6b1f33", sobre_contorno="#fff4f2", aro="#561829", ouro="#d19a3c", botao="#a32645", sobre_botao="#fff6f4",
         tinta="#3b1c26", tinta2="#74505b", linha="#efd0d6", acento="#a52f52", verde="#3f6e3a", vermelho="#a11d2f",
         sombra="86, 24, 41", moldura="clamp(7px, .9vw, 13px)", estante="#d98c98",
         tampo=tampo_asanoha, quadro=moldura_laca, canto=canto_cerejeira, ambiente="petalas"),
    dict(id="orbita", escuro=True, nome="Estação Orbital", titulo="'Chakra Petch', sans-serif",
         fora="#050d11", mesa="#081920", luz="#123742", papel="#10262f", papel2="#0c1e25",
         contorno="#54e3d4", sobre_contorno="#04211f", aro="#0d2028", ouro="#ffb454", botao="#ffb454", sobre_botao="#2b1a02",
         tinta="#e4f8f7", tinta2="#9cc0c6", linha="#285460", acento="#86cdff", verde="#7fe08f", vermelho="#ff9a8c",
         sombra="0, 8, 12", moldura="clamp(8px, 1vw, 15px)", estante="#35505b",
         tampo=tampo_hexagonos, quadro=moldura_casco, canto=canto_estacao, ambiente="sinais"),
    dict(id="vitral", escuro=True, nome="Vitral da Catedral", titulo="'Cinzel Decorative', serif",
         fora="#120c18", mesa="#1e1528", luz="#3a2752", papel="#2a1f38", papel2="#22182e",
         contorno="#e2b857", sobre_contorno="#261a33", aro="#1a1224", ouro="#e2b857", botao="#e2b857", sobre_botao="#261a33",
         tinta="#f5edff", tinta2="#bfafd2", linha="#4f3d66", acento="#d0aaff", verde="#8ad39c", vermelho="#ff96a6",
         sombra="6, 2, 12", moldura="clamp(8px, 1.15vw, 17px)", estante="#4b3563",
         tampo=tampo_traceria, quadro=moldura_vitral, canto=canto_rosacea, ambiente="luz"),
    dict(id="taverna", nome="Mesa da Taverna", titulo="'Fondamento', cursive",
         fora="#a97f4c", mesa="#e8cf9f", luz="#f6e5bf", papel="#fff9ea", papel2="#f8edd3",
         contorno="#4a2a16", sobre_contorno="#fff5dd", aro="#3c2211", ouro="#b8692e", botao="#8a3f16", sobre_botao="#fff5dd",
         tinta="#33200f", tinta2="#64462c", linha="#e2c998", acento="#8a2738", verde="#3f6320", vermelho="#9a2418",
         sombra="50, 28, 12", moldura="clamp(9px, 1.25vw, 19px)", estante="#a8733c",
         tampo=tampo_tabuas, quadro=moldura_nogueira, canto=canto_ferro, ambiente="lareira"),
]


# ═══ Contraste ═════════════════════════════════════════════════════════

def _lum(hexa):
    c = [int(hexa[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4 for v in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def contraste(a, b):
    x, y = sorted((_lum(a), _lum(b)), reverse=True)
    return (x + .05) / (y + .05)


def conferir_contraste(t):
    """Os pares ilegíveis de um tema (4,5 para texto, como pede a WCAG)."""
    pares = [(cor, t[cor], f, t[f], 4.5) for cor in ("tinta", "tinta2", "contorno", "acento", "verde", "vermelho")
             for f in ("mesa", "luz", "papel", "papel2")]
    pares += [("sobre_contorno", t["sobre_contorno"], "contorno", t["contorno"], 4.5),
              ("sobre_botao", t["sobre_botao"], "botao", t["botao"], 4.5),
              ("branco", "#ffffff", "aro", t["aro"], 7)]
    return [(f"{a} sobre {b}", round(contraste(x, y), 2)) for a, x, b, y, minimo in pares if contraste(x, y) < minimo]


# ═══ O CSS ═════════════════════════════════════════════════════════════

CANTO = 116
# Proporcional à moldura, para os braços da ferragem terem a largura dela.
TAMANHO_DO_CANTO = "var(--tb-canto, calc(var(--tb-moldura) * 6.4))"


def filete(cor):
    """O fio de ouro por dentro da moldura. São quatro retas que param antes das
    quinas: o box-shadow do tema padrão passaria por cima das ferragens."""
    comp, g = f"calc(100% - {TAMANHO_DO_CANTO} * .5)", f"linear-gradient({cor}, {cor})"
    return ([f"{g} {pos} / {comp} 3px no-repeat padding-box" for pos in ("50% 0", "50% 100%")]
            + [f"{g} {pos} / 3px {comp} no-repeat padding-box" for pos in ("0 50%", "100% 50%")])


def cantos(corpo):
    """A mesma ferragem espelhada nas quatro quinas."""
    c, tam = CANTO, TAMANHO_DO_CANTO
    return [f"{svg(c, c, '<g transform=' + chr(39) + tr + chr(39) + '>' + corpo + '</g>')} {pos} / {tam} {tam} no-repeat border-box"
            for tr, pos in (("scale(1)", "0 0"), (f"matrix(-1 0 0 1 {c} 0)", "100% 0"),
                            (f"matrix(1 0 0 -1 0 {c})", "0 100%"), (f"matrix(-1 0 0 -1 {c} {c})", "100% 100%"))]


def escudo(cor, filete):
    """O escudo da classe de armadura."""
    return svg(52, 60, f"<path d='M26 2l22 7v20c0 14-9 24-22 29C13 53 4 43 4 29V9z' fill='{cor}' stroke='{filete}' stroke-width='3'/>")


def bloco(t):
    l, a, corpo = t["tampo"]()
    brilho = f"radial-gradient(ellipse at 50% 30%, {t['luz']} 0%, {t['mesa']} 75%) padding-box"
    camadas = cantos(t["canto"]()) + filete(t["ouro"]) + ["var(--tb-tampo)", t["quadro"]()]
    tabuleiro = {
        "fora": t["fora"], "mesa": t["mesa"], "mesa-luz": t["luz"], "papel": t["papel"], "papel-2": t["papel2"],
        "naval": t["contorno"], "sobre-naval": t["sobre_contorno"], "aro": t["aro"], "quadro": t["aro"], "estante": t["estante"],
        "ouro": t["ouro"], "ouro-escuro": t["botao"], "sobre-ouro": t["sobre_botao"], "tinta": t["tinta"], "tinta-2": t["tinta2"],
        "linha": t["linha"], "roxo": t["acento"], "roxo-tinta": t["acento"],
        "roxo-papel": f"color-mix(in srgb, {t['acento']} 13%, {t['papel']})",
        "verde": t["verde"], "vermelho": t["vermelho"], "sombra": t["sombra"], "moldura": t["moldura"],
        "titulo": f"var(--titulo-escolhido, {t['titulo']})",
        "escudo": escudo(t["aro"], t["ouro"]),
        "filete": "inset 0 0 0 0 transparent",
        "tampo": f"{svg(l, a, corpo)} 50% 0 / {l}px {a}px padding-box,\n    {brilho}",
        "mesa-fundo": ",\n    ".join(camadas),
    }
    # Os nomes do livro, que o style.css ainda usa por dentro das telas.
    livro = {
        "body-bg": t["fora"], "body-bg-2": t["fora"], "cover-bg": t["aro"], "cover-border": t["aro"], "cover-text": "#ffffff",
        "page-left": t["papel2"], "page-right": t["papel"], "page-edge": t["linha"], "text-main": t["tinta"], "text-muted": t["tinta2"],
        "text-dim": t["tinta2"], "ink-user": t["acento"], "ink-sys": t["vermelho"], "ink-main": t["tinta"], "spine-color": t["aro"],
        "input-border": f"color-mix(in srgb, {t['tinta2']} 55%, {t['papel']})",
        "red": t["vermelho"], "green": t["verde"], "gold": t["ouro"],
    }
    linhas = [f"  color-scheme: {'dark' if t.get('escuro') else 'light'};"]
    linhas += [f"  --tb-{k}: {v};" for k, v in tabuleiro.items()]
    linhas += [f"  --{k}: {v};" for k, v in livro.items()]
    return f"/* ── {t['nome']} ── */\n[data-theme=\"{t['id']}\"] {{\n" + "\n".join(linhas) + "\n}\n"


AMBIENTE = """
/* ═══ O que se move na mesa ═══════════════════════════════════════════
   Dezesseis pontinhos (utils.js, montarAmbiente) por baixo de tudo, só no
   desktop e só com as animações ligadas. Cada tema diz o que eles são. */
.tb-ambiente { display: none; }
@media (min-width: 901px) {
  html:is(@TODOS@) body :is(.tome, .tb-mesa) { isolation: isolate; }
  html.anim-on:is(@TODOS@) .tb-ambiente {
    display: block; position: absolute; inset: 0; z-index: -1; overflow: hidden; border-radius: inherit; pointer-events: none;
  }
  .tb-ambiente i { position: absolute; left: var(--x); top: var(--y); width: var(--t); height: var(--t); animation-delay: var(--d) !important; }
}
@PONTOS@

[data-theme="noite-tinta"] .tb-ambiente i { border-radius: 50%; background: #fff3cf; box-shadow: 0 0 8px 1px rgba(255,240,190,.7); scale: .45; animation: ambPisca 5s ease-in-out infinite; }
[data-theme="floresta"] .tb-ambiente i { border-radius: 50%; background: #f2d64b; box-shadow: 0 0 14px 5px rgba(240,205,60,.55); scale: .7; animation: ambVagueia 13s ease-in-out infinite; }
[data-theme="ardosia"] .tb-ambiente i { top: -20px; border-radius: 50%; background: #fff; box-shadow: 0 0 5px rgba(80,130,175,.65); animation: ambCai 17s linear infinite; }
[data-theme="cerejeiras"] .tb-ambiente i { top: -24px; width: calc(var(--t) * 1.9); height: calc(var(--t) * 1.5); border-radius: 100% 8% 100% 20%; background: linear-gradient(130deg, #fbc6d3, #ee86a3); animation: ambCai 19s linear infinite; }
[data-theme="sangue-dragao"] .tb-ambiente i { top: auto; bottom: -14px; border-radius: 50%; background: #ffb054; box-shadow: 0 0 10px 3px rgba(255,110,40,.75); scale: .6; animation: ambSobe 11s ease-out infinite; }
[data-theme="poeira-ouro"] .tb-ambiente i { left: -40px; width: calc(var(--t) * 6); height: 2px; border-radius: 2px; background: linear-gradient(90deg, transparent, rgba(185,114,47,.5), transparent); animation: ambVento 14s linear infinite; }
[data-theme="orbita"] .tb-ambiente i { border-radius: 50%; border: 1px solid #54e3d4; animation: ambSinal 6s ease-out infinite; }
[data-theme="vitral"] .tb-ambiente i:nth-child(n+5),
[data-theme="taverna"] .tb-ambiente i:nth-child(n+3) { display: none; }
[data-theme="vitral"] .tb-ambiente i { left: 6%; top: -15%; width: 15%; height: 130%; rotate: 18deg; background: linear-gradient(180deg, rgba(216,149,46,.3), transparent 82%); animation: ambFeixe 12s ease-in-out infinite; }
[data-theme="vitral"] .tb-ambiente i:nth-child(2) { left: 30%; background: linear-gradient(180deg, rgba(70,130,210,.3), transparent 78%); }
[data-theme="vitral"] .tb-ambiente i:nth-child(3) { left: 55%; background: linear-gradient(180deg, rgba(190,60,110,.28), transparent 80%); }
[data-theme="vitral"] .tb-ambiente i:nth-child(4) { left: 80%; background: linear-gradient(180deg, rgba(70,170,120,.24), transparent 76%); }
[data-theme="taverna"] .tb-ambiente i { left: -6%; top: auto; bottom: -22%; width: 62%; height: 62%; background: radial-gradient(closest-side, rgba(255,150,50,.42), transparent); animation: ambLareira 4.2s ease-in-out infinite; }
[data-theme="taverna"] .tb-ambiente i:nth-child(2) { left: 46%; animation-duration: 5.6s; }

@keyframes ambPisca { 0%, 100% { opacity: .15; } 50% { opacity: 1; } }
@keyframes ambVagueia { 0%, 100% { opacity: 0; transform: none; } 20% { opacity: .9; } 50% { opacity: .35; transform: translate(46px, -58px); } 80% { opacity: .9; transform: translate(-22px, -84px); } }
@keyframes ambCai { from { transform: none; } 50% { transform: translate(46px, 50vh) rotate(200deg); } to { transform: translate(-18px, 106vh) rotate(420deg); } }
@keyframes ambSobe { 0% { opacity: 0; transform: none; } 12% { opacity: 1; } 55% { transform: translate(26px, -38vh); } 100% { opacity: 0; transform: translate(-14px, -76vh); } }
@keyframes ambVento { from { transform: none; } to { transform: translateX(106vw); } }
@keyframes ambSinal { 0% { opacity: 0; scale: .4; } 15% { opacity: .55; } 70%, 100% { opacity: 0; scale: 5; } }
@keyframes ambFeixe { 0%, 100% { opacity: .45; } 50% { opacity: 1; } }
@keyframes ambLareira { 0%, 100% { opacity: .55; } 30% { opacity: .95; } 45% { opacity: .7; } 70% { opacity: 1; } }
"""


def ambiente():
    com = ", ".join(f'[data-theme="{t["id"]}"]' for t in TEMAS if t["ambiente"])
    pontos = "\n".join(f".tb-ambiente i:nth-child({i + 1}) {{ --x: {(i * 37 + 5) % 97}%; --y: {(i * 53 + 11) % 91}%; "
                       f"--t: {5 + i * 7 % 6}px; --d: -{i * 2.3 % 17:.1f}s; }}" for i in range(16))
    return AMBIENTE.replace("@TODOS@", com).replace("@PONTOS@", pontos)


def gerar():
    return ("/* GERADO por scripts/gerar_temas.py: mude lá e rode de novo.\n"
            "   As mesas do jogo: cada tema troca os tokens --tb-*, a moldura, o tampo, as\n"
            "   ferragens dos cantos, a letra dos títulos e o que se move em volta. O tema\n"
            "   padrão (Tabuleiro) mora em tabuleiro.css. */\n\n"
            + "\n".join(bloco(t) for t in TEMAS) + ambiente())


def principal():
    ruins = {t["id"]: r for t in TEMAS if (r := conferir_contraste(t))}
    for tema, pares in ruins.items():
        print(f"Erro: {tema}: " + "; ".join(f"{p} = {v}" for p, v in pares))
    if ruins:
        return 1
    css = gerar()
    if "--conferir" in sys.argv:
        if not SAIDA.exists() or SAIDA.read_text(encoding="utf-8") != css:
            print("Erro: static/css/temas.css está desatualizado. Rode scripts/gerar_temas.py.")
            return 1
        return 0
    SAIDA.write_text(css, encoding="utf-8")
    print(f"{SAIDA.relative_to(RAIZ)}: {len(TEMAS)} temas, {len(css) // 1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
