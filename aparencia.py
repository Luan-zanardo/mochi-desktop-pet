"""Aparência do bichinho: opções, desenho em pixel art e geração do ícone (.ico).

O desenho é feito por uma função `rect(x0, y0, x1, y1, cor)` qualquer, então o mesmo
código desenha na tela (Canvas do tkinter), na prévia do editor e no ícone da bandeja.
"""

import re
import struct

W, H = 16, 11        # área do corpo em células (orelhas e chapéu ficam acima, em y negativo)
SIT_DY = 1           # quanto o corpo desce quando senta

PADRAO = {
    "nome": "Mochi",
    "cor": "#FFB3C7",
    "orelhas": "gato",
    "olhos": "brilhantes",
    "chapeu": "laco",
    "rabo": "gato",
    "bochechas": True,
    "barriga": True,
    "contorno": True,
    "cor_bochecha": "#FF7F9E",
    "cor_chapeu": "#FF4D79",
}

OPCOES = {
    "orelhas": [("gato", "Gatinho"), ("coelho", "Coelho"), ("urso", "Ursinho"),
                ("antena", "Antena"), ("nenhuma", "Nenhuma")],
    "olhos": [("brilhantes", "Brilhantes"), ("fofos", "Fofos (grandões)"), ("pontinho", "Pontinho"),
              ("sono", "Sonolentos")],
    "chapeu": [("nenhum", "Nenhum"), ("laco", "Laço"), ("festa", "Chapéu de festa"),
               ("coroa", "Coroa"), ("bone", "Boné"), ("folhinha", "Folhinha"), ("flor", "Florzinha")],
    "rabo": [("gato", "Rabinho de gato"), ("pompom", "Pompom"), ("nenhum", "Nenhum")],
}

CORES_SUGERIDAS = ["#FFB3C7", "#FFD1A9", "#FFE9A8", "#C8F0B4", "#A8E6E2", "#AFCBFF",
                   "#CDB4FF", "#F5F0E6", "#BFBFC8", "#8D6E63", "#3A3A48", "#FF8A65"]

_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def validar(d):
    """Aceita só valores conhecidos (a aparência também chega pela rede)."""
    ap = dict(PADRAO)
    if not isinstance(d, dict):
        return ap
    for k, ops in OPCOES.items():
        if d.get(k) in [o[0] for o in ops]:
            ap[k] = d[k]
    for k in ("cor", "cor_bochecha", "cor_chapeu"):
        if isinstance(d.get(k), str) and _HEX.match(d[k]):
            ap[k] = d[k].upper()
    for k in ("bochechas", "barriga", "contorno"):
        if isinstance(d.get(k), bool):
            ap[k] = d[k]
    nome = d.get("nome")
    if isinstance(nome, str):
        nome = "".join(ch for ch in nome if ch.isprintable()).strip()[:16]
        if nome:
            ap["nome"] = nome
    return ap


# ----------------------------- cores ------------------------------
def _rgb(c):
    return int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)


def mix(a, b, t):
    """Mistura a cor a com b (t=0 -> a, t=1 -> b)."""
    ra, ga, ba = _rgb(a)
    rb, gb, bb = _rgb(b)
    return "#%02X%02X%02X" % (round(ra + (rb - ra) * t), round(ga + (gb - ga) * t), round(ba + (bb - ba) * t))


def escura(c):
    r, g, b = _rgb(c)
    return (r * 299 + g * 587 + b * 114) / 1000 < 110


# ----------------------------- formas -----------------------------
CORPO = [(5, 0, 6, 1), (3, 1, 10, 1), (2, 2, 12, 1), (1, 3, 14, 5), (2, 8, 12, 1), (3, 9, 10, 1)]

ORELHAS = {  # lado esquerdo (o direito é espelhado); (partes, partes internas)
    "gato": ([(3, -3, 1, 1), (3, -2, 2, 1), (3, -1, 3, 1), (3, 0, 3, 1)], [(3.4, -1.6, 1.1, 1.3)]),
    "coelho": ([(4, -6, 2, 6.2)], [(4.5, -5.2, 1, 4.6)]),
    "urso": ([(2, -1.6, 4, 2.4), (2.6, -2.2, 2.8, 0.7)], [(3, -1.2, 2, 1.4)]),
}

CHAPEUS = {  # (partes com cor de chapéu, partes com cor própria)
    "laco": ([(10.4, -1.4, 2.1, 2.1), (13.1, -1.4, 2.1, 2.1), (12.3, -0.9, 1.0, 1.1)], []),
    "festa": ([(6, -1, 4, 1), (7, -3, 2, 1)], [(6.5, -2, 3, 1, "#FFD93D"), (7.5, -4, 1, 1, "#FFD93D"),
                                              (7.1, -5.1, 1.8, 1.3, "#FFFFFF")]),
    "coroa": ([], [(5, -2, 6, 2, "#FFC83D"), (5, -3, 1, 1, "#FFC83D"), (7.5, -3.3, 1, 1.3, "#FFC83D"),
                   (10, -3, 1, 1, "#FFC83D"), (7.5, -1.6, 1, 1, "#E53935")]),
    "bone": ([(4, -1.6, 8, 2.1), (7.5, -2.1, 1, 0.6)], [(10.5, -0.2, 4.5, 0.9, "#00000033")]),
    "folhinha": ([], [(7.7, -2.2, 0.6, 2.3, "#3E8E41"), (5.9, -3.1, 2, 1.1, "#6BCB77"),
                      (8.3, -3.7, 2, 1.1, "#6BCB77")]),
    "flor": ([(6.1, -2.6, 1.2, 1.4), (8.7, -2.6, 1.2, 1.4), (7.3, -3.8, 1.4, 1.2), (7.3, -1.4, 1.4, 1.0)],
             [(7.3, -2.6, 1.4, 1.3, "#FFD93D")]),
}


def topo(ap):
    """Linha (em células, negativa) do ponto mais alto do bichinho."""
    t = 0
    o = ap.get("orelhas")
    if o == "coelho":
        t = -6
    elif o == "gato":
        t = -3
    elif o == "urso":
        t = -2.2
    elif o == "antena":
        t = -4.3
    t = min(t, {"festa": -5.1, "coroa": -3.3, "bone": -2.1, "folhinha": -3.7, "flor": -3.8,
                "laco": -1.4}.get(ap.get("chapeu"), 0))
    return t


def desenhar(rect, x, y, S, ap, facing=1, yoff=0.0, sit=False, walk_phase=None, eyes="normal",
             arm="down", acc=(), look=(0, 0), blink=False, soot=False):
    """Desenha o bichinho com o canto superior-esquerdo do corpo em (x, y)."""

    def cell(cx, cy, w, h, cor, body=True):
        px = x + (cx if facing == 1 else W - cx - w) * S
        py = y + yoff + cy * S + (SIT_DY * S if body and sit else 0)
        rect(px, py, px + w * S, py + h * S, cor)

    cor = "#4A4A4A" if soot else ap["cor"]
    pe = mix(cor, "#000000", 0.18)
    contorno = "#1A1A1A" if soot else mix(cor, "#2A1530", 0.72)
    barriga = mix(cor, "#FFFFFF", 0.55) if not soot else "#5C5C5C"
    interno = mix(cor, "#FF6F91", 0.45) if not soot else "#3A3A3A"
    olho = "#FFFFFF" if soot else ("#1E1B2E" if not escura(cor) else "#FFFFFF")
    brilho = "#FFFFFF" if not escura(cor) else "#1E1B2E"
    cor_ch = ap["cor_chapeu"]
    o = 0.32 if ap.get("contorno", True) else 0

    def silhueta(partes):
        """partes: (cx, cy, w, h, cor, body) — desenha contorno e depois o preenchimento."""
        if o:
            for cx, cy, w, h, c, b in partes:
                if not c.endswith("33"):
                    cell(cx - o, cy - o, w + 2 * o, h + 2 * o, contorno, b)
        for cx, cy, w, h, c, b in partes:
            if c.endswith("33"):  # sombra
                c = mix(cor_ch, "#000000", 0.35)
            cell(cx, cy, w, h, c, b)

    partes = []

    # jetpack nas costas
    if "jetpack" in acc:
        partes += [(-1.6, 2.5, 2.4, 5, "#8A8F98", True), (-1.2, 7.5, 1.6, 1, "#4A4A4A", True)]

    # rabo
    if ap["rabo"] == "gato":
        partes += [(-0.6, 6.5, 1.8, 1, cor, True), (-1.5, 4.4, 1.1, 3.1, cor, True)]
    elif ap["rabo"] == "pompom":
        partes += [(-1.0, 6.2, 2.0, 2.0, mix(cor, "#FFFFFF", 0.65), True)]

    # orelhas
    if ap["orelhas"] in ORELHAS:
        ext, _ = ORELHAS[ap["orelhas"]]
        for cx, cy, w, h in ext:
            partes += [(cx, cy, w, h, cor, True), (W - cx - w, cy, w, h, cor, True)]
    elif ap["orelhas"] == "antena":
        partes += [(7.6, -3, 0.8, 3, contorno, True), (7, -4.3, 2, 1.6, "#FFD93D", True)]

    # pés
    if not sit:
        if walk_phase is None:
            pes = [(3, 10, 3, 1), (10, 10, 3, 1)]
        elif walk_phase == 0:
            pes = [(3, 10, 3, 1), (10, 9.5, 3, 1)]
        else:
            pes = [(3, 9.5, 3, 1), (10, 10, 3, 1)]
        partes += [(cx, cy, w, h, pe, False) for cx, cy, w, h in pes]

    # corpo e braços
    partes += [(cx, cy, w, h, cor, True) for cx, cy, w, h in CORPO]
    partes += [(0, 5, 1.2, 2, cor, True)]
    if arm == "up":
        partes += [(14.8, 2.2, 1.2, 2.8, cor, True)]
    else:
        partes += [(14.8, 5, 1.2, 2, cor, True)]
    silhueta(partes)

    # detalhes das orelhas
    if ap["orelhas"] in ORELHAS:
        _, inn = ORELHAS[ap["orelhas"]]
        for cx, cy, w, h in inn:
            cell(cx, cy, w, h, interno)
            cell(W - cx - w, cy, w, h, interno)

    # barriga
    if ap.get("barriga", True):
        cell(5.2, 6.8, 5.6, 2.0, barriga)
        cell(6.2, 8.6, 3.6, 0.6, barriga)

    # bochechas
    if ap.get("bochechas", True) and not soot:
        cell(2.2, 5.3, 1.7, 0.8, ap["cor_bochecha"])
        cell(12.1, 5.3, 1.7, 0.8, ap["cor_bochecha"])

    # olhos
    lx, ly = look[0] * 0.5, look[1] * 0.5
    for ex in (4, 10):
        if eyes == "closed":
            cell(ex - 0.2, 4.2, 2.4, 0.5, olho)
        elif eyes == "happy":
            cell(ex - 0.3, 4.2, 0.8, 0.7, olho)
            cell(ex + 0.6, 3.5, 0.8, 0.7, olho)
            cell(ex + 1.5, 4.2, 0.8, 0.7, olho)
        elif eyes == "big":
            cell(ex - 0.3, 2.5, 2.6, 2.8, olho)
            cell(ex, 2.8, 1, 1, brilho)
        elif eyes == "laser":
            cell(ex, 3, 2, 2, "#FF1744")
            cell(ex + 0.5, 3.5, 1, 1, "#FFF59D")
        elif blink:
            cell(ex, 4, 2, 0.5, olho)
        else:
            st = ap["olhos"]
            if st == "fofos":
                cell(ex + lx - 0.1, 2.6 + ly, 2.2, 2.7, olho)
                cell(ex + lx + 0.15, 2.85 + ly, 0.95, 0.95, brilho)
                cell(ex + lx + 1.25, 4.45 + ly, 0.5, 0.5, brilho)
            elif st == "pontinho":
                cell(ex + 0.5 + lx, 3.4 + ly, 1, 1.2, olho)
            elif st == "sono":
                cell(ex + lx, 4 + ly, 2, 0.7, olho)
            else:
                cell(ex + lx, 3 + ly, 2, 2, olho)
                cell(ex + lx + 0.2, 3.2 + ly, 0.8, 0.8, brilho)

    # boca
    if eyes == "big":
        cell(7.4, 5.8, 1.2, 1.0, olho)
    else:
        cell(7.1, 5.6, 0.6, 0.5, olho)
        cell(7.7, 6.0, 0.6, 0.4, olho)
        cell(8.3, 5.6, 0.6, 0.5, olho)

    # óculos escuros
    if "oculos" in acc:
        cell(3.4, 2.7, 3.2, 2.4, "#111111")
        cell(9.4, 2.7, 3.2, 2.4, "#111111")
        cell(6.4, 3.2, 3.2, 0.6, "#111111")
        cell(3.8, 3.0, 0.8, 0.6, "#FFFFFF")
        cell(9.8, 3.0, 0.8, 0.6, "#FFFFFF")

    # chapéu / acessório de cabeça
    ch = ap["chapeu"]
    if ch in CHAPEUS:
        com_cor, proprias = CHAPEUS[ch]
        p = [(cx, cy, w, h, cor_ch, True) for cx, cy, w, h in com_cor]
        p += [(cx, cy, w, h, c, True) for cx, cy, w, h, c in proprias]
        silhueta(p)

    # mãozinha segurando a bazuca
    if "bazuca" in acc:
        cell(14.6, 5.4, 1.8, 1.4, cor)


# ----------------------------- ícone ------------------------------
def _raster(ap, S=8):
    """Desenha o bichinho de frente num buffer RGBA. Retorna (largura, altura, pixels)."""
    t = topo(ap)
    ox, oy = 3 * S, int((-t + 1) * S)
    w, h = (W + 6) * S, int((H - t + 2) * S)
    buf = bytearray(w * h * 4)

    def rect(x0, y0, x1, y1, cor):
        if len(cor) != 7:
            return
        r, g, b = _rgb(cor)
        xa, xb = max(0, int(round(x0))), min(w, int(round(x1)))
        ya, yb = max(0, int(round(y0))), min(h, int(round(y1)))
        px = bytes((r, g, b, 255)) * max(0, xb - xa)
        for yy in range(ya, yb):
            i = (yy * w + xa) * 4
            buf[i:i + len(px)] = px

    desenhar(rect, ox, oy, S, ap)
    return w, h, buf


def _encolher(w, h, buf, n):
    """Recorta o desenho, centraliza num quadrado e reduz para n x n (média por área)."""
    xs = [x for y in range(h) for x in range(w) if buf[(y * w + x) * 4 + 3]]
    ys = [y for y in range(h) for x in range(w) if buf[(y * w + x) * 4 + 3]]
    x0, x1, y0, y1 = min(xs), max(xs) + 1, min(ys), max(ys) + 1
    lado = max(x1 - x0, y1 - y0)
    cx, cy = (x0 + x1) / 2 - lado / 2, (y0 + y1) / 2 - lado / 2
    out = bytearray(n * n * 4)
    k = lado / n
    for ty in range(n):
        for tx in range(n):
            sx0, sy0 = cx + tx * k, cy + ty * k
            acc = [0.0, 0.0, 0.0, 0.0]
            cnt = 0
            for sy in range(int(sy0), int(sy0 + k + 0.999)):
                for sx in range(int(sx0), int(sx0 + k + 0.999)):
                    cnt += 1
                    if 0 <= sx < w and 0 <= sy < h:
                        i = (sy * w + sx) * 4
                        a = buf[i + 3]
                        acc[0] += buf[i] * a
                        acc[1] += buf[i + 1] * a
                        acc[2] += buf[i + 2] * a
                        acc[3] += a
            j = (ty * n + tx) * 4
            if acc[3]:
                out[j] = int(acc[0] / acc[3])
                out[j + 1] = int(acc[1] / acc[3])
                out[j + 2] = int(acc[2] / acc[3])
                out[j + 3] = int(acc[3] / max(1, cnt))
    return out


def gerar_ico(ap, caminho, tamanhos=(16, 20, 24, 32, 48)):
    """Gera um .ico (DIB 32 bits com alfa) com o rostinho do bichinho."""
    w, h, buf = _raster(ap)
    imagens = []
    for n in tamanhos:
        px = _encolher(w, h, buf, n)
        linhas = []
        for y in range(n - 1, -1, -1):  # DIB é de baixo pra cima, em BGRA
            row = bytearray()
            for x in range(n):
                i = (y * n + x) * 4
                row += bytes((px[i + 2], px[i + 1], px[i], px[i + 3]))
            linhas.append(bytes(row))
        mask_row = ((n + 31) // 32) * 4
        dib = struct.pack("<IiiHHIIiiII", 40, n, n * 2, 1, 32, 0, 0, 0, 0, 0, 0)
        dib += b"".join(linhas) + b"\x00" * (mask_row * n)
        imagens.append((n, dib))
    cab = struct.pack("<HHH", 0, 1, len(imagens))
    off = 6 + 16 * len(imagens)
    entradas, dados = b"", b""
    for n, dib in imagens:
        entradas += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(dib), off)
        off += len(dib)
        dados += dib
    with open(caminho, "wb") as f:
        f.write(cab + entradas + dados)
