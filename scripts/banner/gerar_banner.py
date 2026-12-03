"""Gera o banner do README: o logo do Samurai (Cyberpunk 2077) em caracteres, animado e com glitch.

O miolo do logo e preenchido com '#'; a borda e os tracos pretos do desenho usam pontuacao escolhida
pelo formato (o caractere que mais se parece com o pedaco da imagem que cai na celula). Vermelho e
branco como no logo.

Animacao:
- entrada: o logo se decifra a partir de caracteres aleatorios, na cor da celula e apagados, que vao
  travando no lugar (1,2 s), e um glitch que estabiliza;
- chamas vivas: as pontas das chamas tremulam o tempo todo;
- implante aceso: a lente vermelha do olho cibernetico pulsa;
- olho do demonio: um brilho de vez em quando;
- varredura: uma linha de scan desce pelo logo e clareia os caracteres por onde passa;
- ruido digital: alguns caracteres trocam por um instante;
- glitch: a cada 7 s, um tremido e um tranco (faixas fora do lugar, uma copia vermelha deslocada, ruido).
So vermelho e branco, como o logo.
Onde a animacao nao roda (ou com movimento reduzido), fica o logo parado.
A imagem nao vai para o repositorio (o logo nao e meu): passe o caminho dela.
Depois, scripts/readme/gerar_visual.py poe a moldura e grava tema/banner.svg.

uso: python scripts/banner/gerar_banner.py IMAGEM MOSAICO.svg
"""
import base64
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cv2
import numpy as np
from PIL import Image

import mosaico as st

COLS, ROWS = 100, 56
CELL = st.CELL
W, H = COLS * CELL, ROWS * CELL                    # 800 x 448
LINHAS = 54                                        # altura do logo em celulas
SUB = 20                                           # px por celula na amostragem (5x5 blocos de 4x4)
CHEIO = 0.65                                       # a partir daqui a celula e miolo ('#')
VERMELHO = (255, 44, 52)
BRANCO = (246, 244, 238)
FOGO = [(255, 44, 52), (255, 96, 48), (255, 150, 70)]

# pontos marcados na imagem original (px): a lente vermelha do implante e a pupila do olho direito
LENTE = (281, 221)
OLHO = (381, 224)

DECIFRA = 1.2                                      # s ate o logo terminar de se decifrar
ATRASO = 1.6                                       # os ciclos comecam depois da entrada
CICLO = 7.0                                        # varredura, olho e glitch
RUIDOS = ['x', '0', '1', '#', '$', '>', '<', '=', '+', '/', '\\']


# ---------------------------------------------------------------- imagem -> caracteres
def amostrar(caminho):
    """Cobertura 5x5 de cada celula (R, C, 5, 5), as fracoes de vermelho e de branco (R, C) e a funcao
    que leva um ponto da imagem para a celula. O logo (o que nao e preto) fica com LINHAS de altura,
    centrado no banner."""
    im = np.asarray(Image.open(caminho).convert('RGB')).astype(np.float32)
    ys, xs = np.nonzero(im.max(axis=2) > 60)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    px = (y1 - y0) / LINHAS                        # px da imagem por celula
    X0 = (x0 + x1) / 2 - COLS / 2 * px
    Y0 = (y0 + y1) / 2 - ROWS / 2 * px
    M = np.float32([[SUB / px, 0, -X0 / px * SUB], [0, SUB / px, -Y0 / px * SUB]])
    big = cv2.warpAffine(im, M, (COLS * SUB, ROWS * SUB), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0))
    r, g, b = big[..., 0], big[..., 1], big[..., 2]
    branco = ((r > 120) & (g > 120) & (b > 110)).astype(np.float32)
    verm = ((r > 100) & (r > g * 1.6)).astype(np.float32) * (1 - branco)
    q = SUB // 5

    def pad5(m):
        return m.reshape(ROWS, 5, q, COLS, 5, q).mean(axis=(2, 5)).transpose(0, 2, 1, 3)

    def celula(x, y):
        return int((y - Y0) / px), int((x - X0) / px)
    return pad5(branco + verm), pad5(verm).mean(axis=(2, 3)), pad5(branco).mean(axis=(2, 3)), celula


def caracteres(P):
    """Indice do caractere de cada celula (-1 = vazia)."""
    media = P.mean(axis=(2, 3))
    G = np.stack([st.bits(n).astype(np.float32) for n in st.BORDA])
    custo = ((P[:, :, None] - G[None, None]) ** 2).sum(axis=(3, 4))
    vazio = (P ** 2).sum(axis=(2, 3)) <= custo.min(axis=2)
    g = np.array([st.IDX[n] for n in st.BORDA])[custo.argmin(axis=2)]
    g = np.where(vazio | (media < 0.08), -1, g)
    return np.where(media >= CHEIO, st.IDX['#'], g)


# ---------------------------------------------------------------- SVG
def encode(rgba):
    """Menor entre WebP sem perda e PNG com paleta (este so se sair identico)."""
    im = Image.fromarray(rgba, 'RGBA')
    b = io.BytesIO()
    im.save(b, 'WEBP', lossless=True, quality=100, method=6)
    best = ('image/webp', b.getvalue())
    q = im.quantize(colors=255, method=Image.Quantize.FASTOCTREE)
    if np.array_equal(np.asarray(q.convert('RGBA')), rgba):
        b = io.BytesIO()
        q.save(b, 'PNG', optimize=True)
        if len(b.getvalue()) < len(best[1]):
            best = ('image/png', b.getvalue())
    return best


class Doc:
    def __init__(self):
        self.defs, self.body, self.css, self.bytes, self.n = [], [], [], 0, 0
        self.clips = set()

    def _b64(self, rgba):
        mime, data = encode(rgba)
        self.bytes += len(data)
        return f'data:{mime};base64,{base64.b64encode(data).decode()}'

    def image(self, ident, rgba):
        """Embute a imagem inteira (W x H) nas defs, com id, para ser usada por <use>."""
        self.defs.append(f'<image id="{ident}" width="{W}" height="{H}" href="{self._b64(rgba)}"/>')

    def recorte(self, rgba):
        """A imagem cortada em volta do que nao e transparente, como tag solta (ou '' se vazia)."""
        a = rgba[..., 3] > 0
        if not a.any():
            return ''
        ys, xs = np.nonzero(a.any(axis=1))[0], np.nonzero(a.any(axis=0))[0]
        y0, y1 = ys[0] // st.PX * st.PX, (ys[-1] // st.PX + 1) * st.PX
        x0, x1 = xs[0] // st.PX * st.PX, (xs[-1] // st.PX + 1) * st.PX
        href = self._b64(np.ascontiguousarray(rgba[y0:y1, x0:x1]))
        return (f'<image x="{x0 // st.SCALE}" y="{y0 // st.SCALE}" width="{(x1 - x0) // st.SCALE}" '
                f'height="{(y1 - y0) // st.SCALE}" href="{href}"/>')

    def clip(self, r0, h):
        key = f"c{r0}_{h}"
        if key not in self.clips:
            self.clips.add(key)
            self.defs.append(f'<clipPath id="{key}"><rect y="{r0 * CELL}" width="{W}" height="{h * CELL}"/></clipPath>')
        return key

    def once(self, inner, t_on, t_off):
        """Mostra `inner` de t_on a t_off (s), uma vez so."""
        if not inner:
            return
        self.n += 1
        cls = f"k{self.n}"
        self.css.append(f'.{cls}{{animation:on {t_off - t_on:.3f}s step-end {t_on:.3f}s forwards}}')
        self.body.append(f'<g class="h {cls}">{inner}</g>')

    def loop(self, inner, intervalos, periodo, atraso=ATRASO):
        """Mostra `inner` nos intervalos (s, dentro do periodo), para sempre, comecando em `atraso`."""
        if not inner:
            return
        self.n += 1
        cls = f"k{self.n}"
        kf = ['0%{opacity:0}']
        for a, b in sorted(intervalos):
            kf.append(f'{a / periodo * 100:.3f}%{{opacity:1}}')
            kf.append(f'{min(b / periodo, 1) * 100:.3f}%{{opacity:0}}')
        self.css.append(f'.{cls}{{animation:{cls} {periodo:g}s step-end {atraso:.3f}s infinite}}'
                        f'@keyframes {cls}{{{"".join(kf)}}}')
        self.body.append(f'<g class="h {cls}">{inner}</g>')


def celulas(doc, g, col, quais):
    """Camada so com as celulas marcadas (fundo opaco + caractere)."""
    return doc.recorte(st.render(g, col, quais))


# ---------------------------------------------------------------- as animacoes
def decifrar(doc, g, col, rng, quadros=10):
    """Entrada: cada celula do logo mostra caracteres aleatorios, na sua cor e apagados, ate a sua hora
    de travar (de cima para baixo, com sorteio); no quadro em que trava, pisca em branco."""
    logo = g >= 0
    rr = np.mgrid[0:ROWS, 0:COLS][0]
    trava = 0.1 + (DECIFRA - 0.15) * (0.55 * rng.random(g.shape) + 0.45 * rr / (ROWS - 1))
    dt = DECIFRA / quadros
    for k in range(quadros):
        t = k * dt
        abertas = logo & (trava > t)
        travando = abertas & (trava <= t + dt)
        gl = rng.choice([st.IDX[n] for n in RUIDOS], size=g.shape)
        cl = col * np.where(rng.random(g.shape) < 0.15, 0.9, 0.5)[..., None]
        gl = np.where(travando, g, gl)
        cl[travando] = (255, 255, 255)
        doc.once(celulas(doc, gl, cl, abertas), t, t + dt)


def chamas(doc, g, col, fr, fw, rng, quadros=8, dt=0.11):
    """As pontas das chamas (celulas vermelhas com o vazio logo acima, fora do rosto) tremulam: trocam de
    caractere e de cor, somem por um instante, ou ganham uma lambida na celula de cima."""
    rr, cc = np.mgrid[0:ROWS, 0:COLS]
    verm = (g >= 0) & (fr >= fw)
    regiao = (rr <= 22) | ((cc <= 38) & (rr <= 36)) | ((cc >= 67) & (rr <= 30))
    acima = np.roll(g, 1, axis=0) < 0
    acima[0] = True
    pontas = verm & regiao & acima
    vazio_acima = np.roll(pontas, -1, axis=0) & (g < 0)
    pontas_ar = ['^', "'", '`', ',', '(', ')', '.', ':', '|']
    lambidas = ['.', "'", '`', '^', ',']
    fogo = np.array(FOGO, float)
    periodo = quadros * dt
    for k in range(quadros):
        gl, cl = g.copy(), col.copy()
        troca = pontas & (rng.random(g.shape) < 0.35)
        some = pontas & ~troca & (rng.random(g.shape) < 0.15)
        lambe = vazio_acima & (rng.random(g.shape) < 0.25)
        gl[troca] = rng.choice([st.IDX[n] for n in pontas_ar], size=int(troca.sum()))
        cl[troca] = fogo[rng.integers(0, len(fogo), int(troca.sum()))]
        gl[some] = -1
        gl[lambe] = rng.choice([st.IDX[n] for n in lambidas], size=int(lambe.sum()))
        cl[lambe] = fogo[rng.integers(1, len(fogo), int(lambe.sum()))]
        doc.loop(celulas(doc, gl, cl, troca | some | lambe), [(k * dt, (k + 1) * dt)], periodo, atraso=DECIFRA)
    print(f"chamas: {int(pontas.sum())} pontas, {int(vazio_acima.sum())} lugares de lambida")


def implante(doc, g, col, lente, periodo=2.4):
    """A lente do implante pulsa: acende, fica cheia com um risco de luz para os lados, e apaga."""
    r, c = lente
    passos = [(0.00, 0.25, {(r, c): ('0', (255, 70, 70))}),
              (0.25, 0.55, {(r, c): ('full', (255, 150, 140)), (r, c - 1): ('-', (255, 90, 90)),
                            (r, c + 1): ('-', (255, 90, 90))}),
              (0.55, 0.80, {(r, c): ('0', (255, 70, 70))})]
    for a, b, quais in passos:
        doc.loop(marcar(doc, g, col, quais), [(a, b)], periodo)


def olho(doc, g, col, pupila):
    """Um brilho no olho do demonio, duas vezes por ciclo: um bloco claro com uma cruz, e depois a brasa."""
    r, c = pupila
    brilho = {(r, c): ('full', (255, 238, 228))}
    brilho.update({(r + a, c + b): ('+', (255, 90, 90)) for a, b in ((-1, 0), (1, 0), (0, -1), (0, 1))})
    brasa = {(r, c): ('0', (255, 60, 60))}
    for t in (3.4, 6.3):
        doc.loop(marcar(doc, g, col, brilho), [(t, t + 0.12)], CICLO)
        doc.loop(marcar(doc, g, col, brasa), [(t + 0.12, t + 0.40)], CICLO)


def marcar(doc, g, col, quais):
    gl, cl = g.copy(), col.copy()
    m = np.zeros(g.shape, bool)
    for (r, c), (nome, cor) in quais.items():
        if 0 <= r < ROWS and 0 <= c < COLS:
            gl[r, c], cl[r, c], m[r, c] = st.IDX[nome], cor, True
    return celulas(doc, gl, cl, m)


def varredura(doc, inicio=0.4, passo=0.05, altura=3, avanco=2):
    """Uma faixa de 3 linhas desce pelo banner a cada ciclo, com o logo mais claro dentro dela e um
    risco vermelho na frente."""
    linhas = range(-altura, ROWS, avanco)
    for k, r0 in enumerate(linhas):
        a = inicio + k * passo
        r, h = max(r0, 0), min(r0 + altura, ROWS) - max(r0, 0)
        frente = min(r0 + altura, ROWS) * CELL - 1
        inner = (f'<g clip-path="url(#{doc.clip(r, h)})"><use href="#claro"/></g>' if h > 0 else '')
        inner += f'<rect y="{frente}" width="{W}" height="1" fill="rgb{VERMELHO}" opacity=".5"/>'
        doc.loop(inner, [(a, a + passo)], CICLO)


def ruido_digital(doc, g, col, rng, periodo=4.3, grupos=14, por_grupo=3):
    """Alguns caracteres do logo trocam por um instante, espalhados pelo periodo."""
    logo = np.argwhere(g >= 0)
    for i in range(grupos):
        quais = logo[rng.choice(len(logo), por_grupo, replace=False)]
        gl, cl = g.copy(), col.copy()
        m = np.zeros(g.shape, bool)
        for r, c in quais:
            gl[r, c] = st.IDX[rng.choice(RUIDOS)]
            cl[r, c] = np.minimum(col[r, c] * 1.15 + 20, 255)
            m[r, c] = True
        t = (i + rng.random() * 0.6) * periodo / grupos
        doc.loop(celulas(doc, gl, cl, m), [(t, t + 0.13)], periodo)


def tranco(doc, faixas=(), ruido=(), vermelho=None):
    """Um quadro de glitch: faixas (linha, altura, deslocamento em celulas) do logo fora do lugar, uma
    copia vermelha deslocada e linhas de ruido. A copia fica por baixo dos caracteres do logo (sem
    fundo), entao so aparece como franja na borda e por tras do branco."""
    p = [f'<g clip-path="url(#{doc.clip(r0, h)})"><use href="#logo" x="{dx * CELL}"/></g>' for r0, h, dx in faixas]
    if vermelho is not None:
        p.append(f'<use href="#ver" x="{vermelho * CELL}"/>')
    if vermelho is not None:
        p.append('<use href="#tinta"/>')
    p += [f'<use href="#ruido" y="{r * CELL}"/>' for r in ruido]
    return ''.join(p)


def faixa_de_ruido():
    rng = np.random.default_rng(3)
    nomes = ['x', '0', '1', '#', '$', 'full', '>', '=']
    g = rng.choice([st.IDX[n] for n in nomes], size=(2, COLS))
    pal = np.array([BRANCO, VERMELHO, (255, 120, 120), (255, 255, 255)], float)
    col = pal[rng.integers(0, len(pal), size=(2, COLS))]
    return st.render(g, col, rng.random((2, COLS)) < 0.5)


# ---------------------------------------------------------------- montagem
def main(imagem, saida):
    P, fr, fw, celula = amostrar(imagem)
    g = caracteres(P)
    col = np.where((fw > fr)[..., None], np.array(BRANCO, float), np.array(VERMELHO, float))
    claro = np.where((fw > fr)[..., None], np.array((255, 255, 255), float), np.array((255, 150, 150), float))
    rng = np.random.default_rng(7)

    doc = Doc()
    doc.image('logo', st.render(g, col))
    doc.image('claro', st.render(g, claro))
    doc.image('ver', st.render(g, np.broadcast_to(np.array(VERMELHO, float), col.shape), so_tinta=True))
    doc.image('tinta', st.render(g, col, so_tinta=True))
    doc.image('ruido', faixa_de_ruido())
    doc.body.append('<use href="#logo"/>')

    # por baixo para cima: chamas, implante, olho, ruido, varredura, glitch, e a entrada por cima de tudo
    chamas(doc, g, col, fr, fw, rng)
    implante(doc, g, col, celula(*LENTE))
    olho(doc, g, col, celula(*OLHO))
    ruido_digital(doc, g, col, rng)
    varredura(doc)
    for t0, dur, kw in [
        (2.20, 0.07, dict(faixas=[(19, 2, 4)], vermelho=1)),
        (5.00, 0.08, dict(faixas=[(8, 3, 8), (22, 4, -10), (35, 3, 6)], ruido=[29], vermelho=-2)),
        (5.08, 0.07, dict(faixas=[(14, 5, -7), (31, 3, 12), (44, 3, -4)], ruido=[17, 41])),
        (5.15, 0.08, dict(faixas=[(26, 2, 3)], vermelho=1)),
    ]:
        doc.loop(tranco(doc, **kw), [(t0, t0 + dur)], CICLO)
    decifrar(doc, g, col, rng)
    for t0, dur, kw in [                           # o glitch de entrada, logo depois de decifrar
        (DECIFRA + 0.00, 0.10, dict(faixas=[(6, 4, -9), (17, 3, 7), (28, 5, -5), (40, 3, 10), (49, 3, -6)],
                                    ruido=[13, 36], vermelho=-2)),
        (DECIFRA + 0.10, 0.10, dict(faixas=[(10, 3, 6), (24, 4, -8), (37, 2, 4)], ruido=[30], vermelho=1)),
        (DECIFRA + 0.20, 0.10, dict(faixas=[(21, 2, -3), (45, 2, 3)], vermelho=-1)),
    ]:
        doc.once(tranco(doc, **kw), t0, t0 + dur)

    css = ('.h{opacity:0}@keyframes on{0%{opacity:1}100%{opacity:0}}' + ''.join(doc.css) +
           '@media (prefers-reduced-motion:reduce){*{animation:none!important}}')
    out = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
           f'role="img" aria-label="Logo do Samurai, de Cyberpunk 2077, em caracteres, animado e com glitch">'
           f'<title>Logo do Samurai em caracteres (fan art de Cyberpunk 2077)</title>'
           f'<style>{css}</style><defs>{"".join(doc.defs)}</defs>'
           f'<rect width="{W}" height="{H}" fill="#08090c"/>{"".join(doc.body)}</svg>')
    with open(saida, 'w', encoding='utf-8') as fh:
        fh.write(out)
    print(f"logo: {int((g >= 0).sum())} celulas com caractere ({int((g == st.IDX['#']).sum())} de miolo); "
          f"lente na celula {celula(*LENTE)}, olho na {celula(*OLHO)}")
    print(f"svg: {len(out.encode()) / 1024:.0f} KB (imagens {doc.bytes / 1024:.0f} KB antes do base64), "
          f"{doc.n} camadas animadas")


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
