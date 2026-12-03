"""Fonte 5x5 do mosaico e desenho das celulas em imagem (2x)."""
import numpy as np

CELL, SCALE = 8, 2
PX = CELL * SCALE                      # 16 px por celula na imagem
BG = (8, 9, 12)                        # fundo de cada celula
DOT = (30, 32, 40)                     # o ponto da grade nas celulas vazias

G = {
    'dot': "00000 00000 00100 00000 00000",
    # o miolo do logo
    '#':   "01010 11111 01010 11111 01010",
    # a borda: pontuacao, escolhida pelo formato do pedaco da imagem que cai na celula
    '.':   "00000 00000 00000 00000 00100", ',':  "00000 00000 00000 00100 01000",
    "'":   "00100 00100 00000 00000 00000", '`':  "01000 00100 00000 00000 00000",
    ':':   "00000 00100 00000 00100 00000", ';':  "00000 00100 00000 00100 01000",
    '-':   "00000 00000 11111 00000 00000", '_':  "00000 00000 00000 00000 11111",
    '^':   "00100 01010 10001 00000 00000", 'v':  "00000 10001 10001 01010 00100",
    '/':   "00001 00010 00100 01000 10000", '\\': "10000 01000 00100 00010 00001",
    '|':   "00100 00100 00100 00100 00100", '(':  "00010 00100 00100 00100 00010",
    ')':   "01000 00100 00100 00100 01000", '<':  "00010 00100 01000 00100 00010",
    '>':   "01000 00100 00010 00100 01000", '+':  "00100 00100 11111 00100 00100",
    '=':   "00000 11111 00000 11111 00000", 'x':  "10001 01010 00100 01010 10001",
    # so no ruido do glitch
    '0':   "01110 10011 10101 11001 01110", '1':  "00100 01100 00100 00100 01110",
    '$':   "01111 10100 01110 00101 11110", 'full': "11111 11111 11111 11111 11111",
}
BORDA = ['.', ',', "'", '`', ':', ';', '-', '_', '^', 'v', '/', '\\', '|', '(', ')', '<', '>', '+', '=', 'x']
NAMES = list(G)
IDX = {n: i for i, n in enumerate(NAMES)}


def bits(name):
    """O desenho 5x5 do caractere (bool)."""
    return np.array([[c == '1' for c in row] for row in G[name].split()])


def _mask(name):
    m = np.zeros((CELL, CELL), bool)
    m[1:6, 1:6] = bits(name)
    return np.kron(m, np.ones((SCALE, SCALE), bool))


MASK_ARR = np.stack([_mask(n) for n in NAMES])


def render(glyph, color, present=None, so_tinta=False):
    """glyph (R,C) int (-1 = vazio: so o ponto da grade), color (R,C,3). present=False deixa a celula
    transparente. Celula presente = quadrado de fundo opaco + caractere; com so_tinta, so os pixels do
    caractere (o resto transparente), para as copias coloridas do glitch. Devolve RGBA."""
    R, C = glyph.shape
    if present is None:
        present = np.ones((R, C), bool)
    empty = glyph < 0
    m = MASK_ARR[np.where(empty, IDX['dot'], glyph)]                    # (R, C, PX, PX)
    col = np.where(empty[..., None], np.array(DOT, float), np.clip(color, 0, 255)).astype(np.uint8)
    rgb = np.where(m[..., None], col[:, :, None, None, :], np.array(BG, np.uint8))
    vis = present[:, :, None, None] & (m & ~empty[:, :, None, None] if so_tinta else True)
    a = (np.broadcast_to(vis, m.shape) * 255).astype(np.uint8)[..., None]
    img = np.concatenate([rgb, a], axis=-1)
    img[a[..., 0] == 0] = 0
    return np.ascontiguousarray(img.transpose(0, 2, 1, 3, 4).reshape(R * PX, C * PX, 4))
