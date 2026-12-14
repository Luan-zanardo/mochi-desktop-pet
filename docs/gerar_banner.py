"""Gera docs/banner.svg e docs/turma.svg a partir do desenho real do bichinho (aparencia.py).

Uso: py docs/gerar_banner.py
"""
import os, random, sys
PASTA = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PASTA)
import aparencia as apc

def sprite(ap, x, y, S, **kw):
    rs = []
    apc.desenhar(lambda a, b, c, d, cor: rs.append((a, b, c, d, cor)), x, y, S, dict(apc.PADRAO, **ap), **kw)
    return "".join(f'<rect x="{a:.1f}" y="{b:.1f}" width="{c - a:.1f}" height="{d - b:.1f}" fill="{cor}"/>'
                   for a, b, c, d, cor in rs)

W, H = 1200, 400
S = 13
pw, ph = apc.W * S, apc.H * S
px, py = 860, 250 - ph
mochi = sprite({}, 0, 0, S, eyes="happy", arm="up")

estrelas = []
import random
random.seed(7)
for _ in range(46):
    x, y = random.uniform(20, W - 20), random.uniform(15, H - 120)
    r = random.choice([1, 1.5, 2, 2.5])
    d = random.uniform(1.6, 4.2)
    estrelas.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r}" fill="#fff"><animate attributeName="opacity" '
                    f'values="0.15;0.9;0.15" dur="{d:.1f}s" repeatCount="indefinite"/></circle>')

coracoes = []
for i, (cx, atraso) in enumerate([(820, 0), (905, 1.3), (990, 2.4)]):
    coracoes.append(f'''<g opacity="0">
      <path d="M0,6 C0,-2 10,-2 10,6 C10,-2 20,-2 20,6 C20,14 10,18 10,22 C10,18 0,14 0,6 Z" fill="#FF6B9A"
            transform="translate({cx},150) scale(0.9)"/>
      <animateTransform attributeName="transform" type="translate" values="0,0;0,-70" dur="3.6s" begin="{atraso}s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0;1;0" dur="3.6s" begin="{atraso}s" repeatCount="indefinite"/>
    </g>''')

banner = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Mochi, o bichinho de tela" shape-rendering="crispEdges">
  <defs>
    <linearGradient id="ceu" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#2B1B5A"/>
      <stop offset="0.55" stop-color="#5B3FA0"/>
      <stop offset="1" stop-color="#FF8FB8"/>
    </linearGradient>
    <radialGradient id="brilho" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="#FFD6E7" stop-opacity="0.55"/>
      <stop offset="1" stop-color="#FFD6E7" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="borda"><rect width="{W}" height="{H}" rx="28" shape-rendering="geometricPrecision"/></clipPath>
  </defs>
  <g clip-path="url(#borda)">
    <rect width="{W}" height="{H}" fill="url(#ceu)"/>
    {''.join(estrelas)}
    <circle cx="{px + pw / 2:.0f}" cy="{py + ph / 2:.0f}" r="190" fill="url(#brilho)"/>
    <!-- "barra de tarefas" -->
    <rect y="{H - 62}" width="{W}" height="62" fill="#1A1033" opacity="0.55"/>
    <g fill="#FFFFFF" opacity="0.35">
      <rect x="{W / 2 - 92}" y="{H - 44}" width="26" height="26" rx="6"/>
      <rect x="{W / 2 - 52}" y="{H - 44}" width="26" height="26" rx="6"/>
      <rect x="{W / 2 - 12}" y="{H - 44}" width="26" height="26" rx="6"/>
      <rect x="{W / 2 + 28}" y="{H - 44}" width="26" height="26" rx="6"/>
      <rect x="{W / 2 + 68}" y="{H - 44}" width="26" height="26" rx="6"/>
    </g>
    <!-- balão de fala -->
    <g>
      <rect x="{px - 236}" y="{py - 86}" width="306" height="56" rx="16" fill="#FFFFFF"/>
      <path d="M{px + 18},{py - 31} l18,0 l-4,20 z" fill="#FFFFFF"/>
      <text x="{px - 83}" y="{py - 51}" text-anchor="middle" font-family="Segoe UI, Verdana, sans-serif" font-size="21" font-weight="600" fill="#3A2470">Oi! Posso morar aqui? 🐾</text>
      <animate attributeName="opacity" values="0;0;1;1;1;1;0" dur="7s" repeatCount="indefinite"/>
    </g>
    <!-- Mochi pulando -->
    <ellipse cx="{px + pw / 2:.0f}" cy="{py + ph + 6:.0f}" rx="{pw / 2.4:.0f}" ry="9" fill="#1A1033" opacity="0.35">
      <animate attributeName="rx" values="{pw / 2.4:.0f};{pw / 3.4:.0f};{pw / 2.4:.0f}" dur="1.1s" repeatCount="indefinite"/>
    </ellipse>
    <g>
      <animateTransform attributeName="transform" type="translate" values="{px},{py};{px},{py - 26};{px},{py}"
                        keyTimes="0;0.5;1" keySplines="0.3 0 0.7 1;0.3 0 0.7 1" calcMode="spline" dur="1.1s" repeatCount="indefinite"/>
      {mochi}
    </g>
    {''.join(coracoes)}
    <!-- textos -->
    <text x="80" y="150" font-family="Segoe UI, Verdana, sans-serif" font-size="88" font-weight="800" fill="#FFFFFF" letter-spacing="-2">Mochi</text>
    <text x="84" y="200" font-family="Segoe UI, Verdana, sans-serif" font-size="30" font-weight="600" fill="#FFD6E7">o bichinho que mora na sua tela</text>
    <text x="84" y="246" font-family="Segoe UI, Verdana, sans-serif" font-size="19" fill="#E8DFFF" opacity="0.9">passeia · comenta · visita os amigos na rede · lembra do Jira · saca bazucas</text>
  </g>
</svg>
'''

# turma: as variações de aparência lado a lado
variacoes = [
    ({"cor": "#FFB3C7"}, "Mochi"),
    ({"cor": "#8FD3FF", "orelhas": "urso", "chapeu": "bone", "cor_chapeu": "#3F6FD8", "rabo": "pompom"}, "Rex"),
    ({"cor": "#B9F2A1", "orelhas": "antena", "chapeu": "folhinha", "olhos": "fofos", "cor_chapeu": "#3FA34D"}, "Broto"),
    ({"cor": "#FFE08A", "orelhas": "coelho", "chapeu": "coroa", "cor_chapeu": "#FFB300", "rabo": "pompom"}, "Pipoca"),
    ({"cor": "#D7C2FF", "orelhas": "gato", "chapeu": "festa", "olhos": "sono", "cor_chapeu": "#8C5BFF"}, "Lua"),
    ({"cor": "#FF8A65", "orelhas": "urso", "chapeu": "flor", "olhos": "pontinho", "cor_chapeu": "#FF80C0", "rabo": "pompom"}, "Ratão"),
]
S2 = 7
w2, h2 = apc.W * S2, apc.H * S2
passo = 150
TW = passo * len(variacoes) + 30
TH = 170
partes = []
for i, (ap, nome) in enumerate(variacoes):
    x0 = 15 + i * passo + (passo - w2) / 2
    y0 = 20 + 30
    dur = 1.0 + i * 0.13
    partes.append(f'''<g><animateTransform attributeName="transform" type="translate" values="0,0;0,-10;0,0" dur="{dur:.2f}s" begin="{i * 0.17:.2f}s" repeatCount="indefinite"/>{sprite(ap, x0, y0, S2)}</g>
    <text x="{15 + i * passo + passo / 2}" y="{TH - 18}" text-anchor="middle" font-family="Segoe UI, Verdana, sans-serif" font-size="15" font-weight="600" fill="#7A6A9E">{nome}</text>''')
turma = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{TW}" height="{TH}" viewBox="0 0 {TW} {TH}" role="img" aria-label="Algumas aparências possíveis" shape-rendering="crispEdges">
  {''.join(partes)}
</svg>
'''
os.makedirs(os.path.join(PASTA, "docs"), exist_ok=True)
open(os.path.join(PASTA, "docs", "banner.svg"), "w", encoding="utf-8").write(banner)
open(os.path.join(PASTA, "docs", "turma.svg"), "w", encoding="utf-8").write(turma)
print("ok", len(banner), len(turma))

# ---------- imagem de prévia para redes sociais (1280x640, estática) ----------
SW, SH = 1280, 640
S3 = 17
mx, my = 830, 300 - apc.H * S3 // 2 + 20
grande = sprite({}, mx, my, S3, eyes="happy", arm="up")
random.seed(11)
pontos = "".join(f'<circle cx="{random.uniform(20, SW - 20):.0f}" cy="{random.uniform(15, SH - 170):.0f}" '
                 f'r="{random.choice([1, 1.5, 2, 2.5])}" fill="#fff" opacity="{random.uniform(0.2, 0.85):.2f}"/>'
                 for _ in range(70))
S4 = 6
fila = []
chao = SH - 64
for i, (ap, _) in enumerate(variacoes[1:]):
    x0 = 70 + i * 128
    fila.append(sprite(ap, x0, chao - apc.H * S4, S4))
chips = []
cx = 92
for t in ("Python", "zero dependências", "multiplayer na LAN", "Jira"):
    w = 22 + len(t) * 11.2
    chips.append(f'<rect x="{cx}" y="350" width="{w:.0f}" height="40" rx="20" fill="#FFFFFF" fill-opacity="0.14" '
                 f'stroke="#FFFFFF" stroke-opacity="0.35"/><text x="{cx + w / 2:.0f}" y="377" text-anchor="middle" '
                 f'font-family="Segoe UI, Verdana, sans-serif" font-size="19" font-weight="600" fill="#FFFFFF">{t}</text>')
    cx += w + 12
bx, by = mx - 250, my - 92
social = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{SW}" height="{SH}" viewBox="0 0 {SW} {SH}" shape-rendering="crispEdges">
  <defs>
    <linearGradient id="ceu2" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#2B1B5A"/><stop offset="0.55" stop-color="#5B3FA0"/><stop offset="1" stop-color="#FF8FB8"/>
    </linearGradient>
    <radialGradient id="brilho2" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="#FFD6E7" stop-opacity="0.6"/><stop offset="1" stop-color="#FFD6E7" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <rect width="{SW}" height="{SH}" fill="url(#ceu2)"/>
  {pontos}
  <circle cx="{mx + apc.W * S3 / 2:.0f}" cy="{my + apc.H * S3 / 2:.0f}" r="250" fill="url(#brilho2)" shape-rendering="geometricPrecision"/>
  <rect y="{SH - 64}" width="{SW}" height="64" fill="#1A1033" opacity="0.6"/>
  <g fill="#FFFFFF" opacity="0.3">{''.join(f'<rect x="{SW - 330 + k * 44}" y="{SH - 46}" width="28" height="28" rx="6"/>' for k in range(6))}</g>
  {''.join(fila)}
  <ellipse cx="{mx + apc.W * S3 / 2:.0f}" cy="{my + apc.H * S3 + 8:.0f}" rx="{apc.W * S3 / 2.4:.0f}" ry="11" fill="#1A1033" opacity="0.35" shape-rendering="geometricPrecision"/>
  {grande}
  <g shape-rendering="geometricPrecision">
    <rect x="{bx}" y="{by}" width="330" height="62" rx="18" fill="#FFFFFF"/>
    <path d="M{bx + 250},{by + 61} l22,0 l-6,24 z" fill="#FFFFFF"/>
    <text x="{bx + 165}" y="{by + 40}" text-anchor="middle" font-family="Segoe UI, Verdana, sans-serif" font-size="24" font-weight="600" fill="#3A2470">Oi! Posso morar aqui? 🐾</text>
    <path d="M0,6 C0,-2 10,-2 10,6 C10,-2 20,-2 20,6 C20,14 10,18 10,22 C10,18 0,14 0,6 Z" fill="#FF6B9A" transform="translate({mx - 40},{my + 10}) scale(1.3)"/>
    <path d="M0,6 C0,-2 10,-2 10,6 C10,-2 20,-2 20,6 C20,14 10,18 10,22 C10,18 0,14 0,6 Z" fill="#FF6B9A" opacity="0.7" transform="translate({mx + apc.W * S3 + 18},{my - 20}) scale(1)"/>
    <text x="88" y="200" font-family="Segoe UI, Verdana, sans-serif" font-size="128" font-weight="800" fill="#FFFFFF" letter-spacing="-3">Mochi</text>
    <text x="94" y="262" font-family="Segoe UI, Verdana, sans-serif" font-size="38" font-weight="600" fill="#FFD6E7">o bichinho que mora na sua tela</text>
    <text x="94" y="310" font-family="Segoe UI, Verdana, sans-serif" font-size="24" fill="#E8DFFF">a pixel-art desktop pet for Windows</text>
    {''.join(chips)}
    <text x="94" y="448" font-family="Consolas, monospace" font-size="20" fill="#FFFFFF" opacity="0.75">github.com/Luan-zanardo/mochi-desktop-pet</text>
  </g>
</svg>
'''
open(os.path.join(PASTA, "docs", "social-preview.svg"), "w", encoding="utf-8").write(social)
print("social ok")
