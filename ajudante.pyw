"""
Mochi - um bichinho pixelado e fofo que vive na sua tela (nome e aparência editáveis).

Ele perambula em cima da barra de tarefas, comenta o que você está fazendo,
dorme quando você some, e de vez em quando apronta umas loucuras
(bazuca, olhos laser, jetpack, OVNI, meteoro...).

Só Windows. Sem dependências: Python 3 + tkinter.

Controles:
  - Clique nele ............ ele reage
  - Arraste ................ pega e arremessa
  - Duplo clique ........... loucura aleatória
  - Botão direito .......... menu (escolher loucura, modo silencioso, sair)
"""

import ctypes
import datetime
import getpass
import json
import math
import os
import random
import socket
import subprocess
import sys
import time
import traceback
import uuid
from collections import deque
from ctypes import wintypes

import tkinter as tk

# ============================== CONFIG ==============================
ESCALA = 3                 # tamanho padrão de cada "pixel" do bichinho (dá pra mudar no editor)
FPS = 30
LOUCURA_MIN = 150          # segundos mínimos entre loucuras aleatórias
LOUCURA_MAX = 420          # segundos máximos entre loucuras aleatórias
TEMPO_PRA_DORMIR = 120     # segundos sem mexer no PC até ele dormir
COOLDOWN_COMENTARIO = 25   # segundos mínimos entre comentários sobre apps
ESCONDER_EM_TELA_CHEIA = True

# --- Rede (vários PCs, um bichinho só) ---
REDE_LIGADA = True
PORTA = 47474              # porta UDP usada por todos os PCs
GRUPO = "bitu"             # só conversa com PCs do mesmo grupo
PEERS_MANUAIS = []         # se a rede bloquear broadcast: ["10.0.0.15", "10.0.0.22:47474"]
# ====================================================================

# Opções que dá pra ligar/desligar (Configurações). Ficam salvas em bitu_config.json -> "opcoes".
OPCOES_PADRAO = {
    "parado": False,             # fica paradinho (não anda nem faz loucuras sozinho)
    "silencioso": False,         # não fala nada sozinho
    "tela_cheia": ESCONDER_EM_TELA_CHEIA,
    "comentar_apps": True,       # comenta o programa em foco
    "comentar_atividade": True,  # digitação rápida, mouse chacoalhando, Ctrl+C
    "comentar_horario": True,    # almoço, café, fim do expediente, sextou
    "dormir": True,              # cochila quando o PC fica parado
    "loucuras": True,            # loucuras automáticas
    "visitas": True,             # aceita visitas e convites
    "passear": True,             # vai sozinho visitar os PCs dos amigos
    "brincar_visitas": True,     # brinca sozinho com as visitas
    "efeitos_amigos": True,      # festa, foguete, bola e reações vindos dos amigos
}
FREQUENCIAS = {"pouca": 2.2, "normal": 1.0, "muita": 0.4}   # multiplica o intervalo das loucuras

AQUI = os.path.dirname(os.path.abspath(__file__))
CONFIG_ARQ = os.path.join(AQUI, "bitu_config.json")
ICONE_ARQ = os.path.join(AQUI, "bichinho.ico")
sys.path.insert(0, AQUI)
import aparencia as apc  # noqa: E402
import bandeja  # noqa: E402
import editor  # noqa: E402
import jira_bitu as jb  # noqa: E402
import painel  # noqa: E402

try:  # integrações: se algo der errado aqui, o mascote continua funcionando sem elas
    import companion  # noqa: E402
except Exception:  # pragma: no cover
    companion = None
    _ERRO_COMPANION = traceback.format_exc()

# overrides por variável de ambiente (usado nos testes)
PORTA = int(os.environ.get("BITU_PORTA", PORTA))
GRUPO = os.environ.get("BITU_GRUPO", GRUPO)
if os.environ.get("BITU_PEERS"):
    PEERS_MANUAIS = [p.strip() for p in os.environ["BITU_PEERS"].split(",") if p.strip()]


def dbg(*a):
    if os.environ.get("BITU_DEBUG"):
        print(f"[{os.environ.get('BITU_NOME', '')} {time.strftime('%H:%M:%S')}]", *a, flush=True)


_SEGREDOS = None


def log_erro(*partes):
    """Registra um erro técnico no ajudante.log (máx. ~512 KB), apagando qualquer coisa com cara de token."""
    global _SEGREDOS
    import re
    if _SEGREDOS is None:
        _SEGREDOS = re.compile(r"(?i)(bearer\s+|basic\s+|(?:access|refresh|id)_token[\"':= ]+|"
                               r"(?:token|secret|senha|password|apikey|api_key|client_secret)[\"':= ]+)[^\s\"',&]+")
    texto = " ".join(str(p) for p in partes)
    texto = _SEGREDOS.sub(lambda m: m.group(1) + "***", texto)
    dbg(texto)
    arq = os.path.join(AQUI, "ajudante.log")
    try:
        if os.path.exists(arq) and os.path.getsize(arq) > 512 * 1024:
            os.replace(arq, arq + ".1")
        with open(arq, "a", encoding="utf-8") as f:
            f.write(datetime.datetime.now().isoformat(timespec="seconds") + " " + texto + "\n")
    except OSError:
        pass


def carregar_config():
    try:
        with open(CONFIG_ARQ, encoding="utf-8") as f:
            c = json.load(f)
            return c if isinstance(c, dict) else {}
    except Exception:
        return {}


def salvar_config(c):
    try:
        with open(CONFIG_ARQ, "w", encoding="utf-8") as f:
            json.dump(c, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def nome_deste_pc():
    if os.environ.get("BITU_NOME"):
        return os.environ["BITU_NOME"]
    n = carregar_config().get("nome")
    if isinstance(n, str) and n.strip():
        return n.strip()[:20]
    try:
        u = getpass.getuser()
        return u.split(".")[0].split("_")[0].capitalize()[:20] or socket.gethostname()
    except Exception:
        return socket.gethostname()[:20]

# ----------------------------- Win32 -------------------------------
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetAncestor.restype = wintypes.HWND
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetWindowLongW.restype = ctypes.c_long
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetWindowLongW.restype = ctypes.c_long
user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetClipboardSequenceNumber.restype = wintypes.DWORD
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, wintypes.UINT]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                                wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.GetTickCount.restype = wintypes.DWORD
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
HWND_TOPMOST = wintypes.HWND(-1)
SWP_FLAGS = 0x0001 | 0x0002 | 0x0010  # NOSIZE | NOMOVE | NOACTIVATE


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


# Canto superior esquerdo da área de trabalho virtual (a soma de todos os monitores). A janela do bichinho
# cobre essa área inteira e as coordenadas internas (x, y do bichinho, efeitos) são relativas a este canto.
ORIGEM = [0, 0]


def cursor_tela():
    """Posição do mouse em coordenadas de tela (para abrir menus e janelas)."""
    p = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def cursor_pos():
    """Posição do mouse nas coordenadas do bichinho (relativas à área virtual)."""
    x, y = cursor_tela()
    return x - ORIGEM[0], y - ORIGEM[1]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD)]


user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MONITORINFO)]
user32.MonitorFromWindow.restype = wintypes.HANDLE
_ENUM_MON = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HANDLE, wintypes.HDC, ctypes.POINTER(wintypes.RECT),
                               wintypes.LPARAM)


def _ret(r):
    return r.left, r.top, r.right, r.bottom


def info_monitor(h):
    mi = MONITORINFO()
    mi.cbSize = ctypes.sizeof(mi)
    if h and user32.GetMonitorInfoW(h, ctypes.byref(mi)):
        return _ret(mi.rcMonitor), _ret(mi.rcWork), bool(mi.dwFlags & 1)
    return None


def monitores():
    """[(limites, área útil sem a barra de tarefas, é o principal)] em coordenadas de tela."""
    lista = []

    def cb(h, _hdc, _r, _lp):
        i = info_monitor(h)
        if i:
            lista.append(i)
        return True
    user32.EnumDisplayMonitors(None, None, _ENUM_MON(cb), 0)
    if not lista:  # não deveria acontecer; volta ao jeito antigo (só o principal)
        sw, sh = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        lista.append(((0, 0, sw, sh), work_area(), True))
    return lista


def last_input():
    """(tick do último input, segundos ocioso). Não lê teclas, só o horário."""
    lii = LASTINPUTINFO()
    lii.cbSize = ctypes.sizeof(lii)
    user32.GetLastInputInfo(ctypes.byref(lii))
    idle = ((kernel32.GetTickCount() - lii.dwTime) & 0xFFFFFFFF) / 1000.0
    return lii.dwTime, idle


def work_area():
    r = wintypes.RECT()
    user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)
    return r.left, r.top, r.right, r.bottom


def foreground_info(own_hwnd):
    """(nome do exe, título, é tela cheia?) da janela ativa, ou None se for a nossa."""
    hwnd = user32.GetForegroundWindow()
    if not hwnd or hwnd == own_hwnd:
        return None
    buf = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(hwnd, buf, 512)
    title = buf.value
    cls = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, cls, 256)
    exe = ""
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = kernel32.OpenProcess(0x1000, False, pid.value)  # QUERY_LIMITED_INFORMATION
    if h:
        pbuf = ctypes.create_unicode_buffer(520)
        size = wintypes.DWORD(520)
        if kernel32.QueryFullProcessImageNameW(h, 0, pbuf, ctypes.byref(size)):
            exe = os.path.basename(pbuf.value).lower()
        kernel32.CloseHandle(h)
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    mon = info_monitor(user32.MonitorFromWindow(hwnd, 2))  # 2 = o monitor mais próximo
    ml, mt, mr, mb = mon[0] if mon else (0, 0, user32.GetSystemMetrics(0), user32.GetSystemMetrics(1))
    full = (r.left <= ml and r.top <= mt and r.right >= mr and r.bottom >= mb
            and cls.value not in ("Progman", "WorkerW", "Shell_TrayWnd"))
    return exe, title, full


# ----------------------------- Falas -------------------------------
APPS = [
    (("youtube",), ["YouTube no expediente? Não conto pra ninguém.",
                    "Me chama pra assistir também!",
                    "Só mais um vídeo, né?"]),
    (("claude",), ["Ei, conheço esse aí! É da família.",
                   "Falando com o Claude? Manda um oi meu!"]),
    (("webmail", "outlook", "gmail", "thunderbird"),
     ["Mais e-mail... respira fundo.",
      "Caixa de entrada zerada é lenda urbana.",
      "Responde com 'conforme e-mail anterior'."]),
    (("dbeaver", "ssms", "pgadmin", "datagrip"),
     ["SELECT * FROM lanche WHERE fome = 'muita';",
      "DELETE sem WHERE? Eu vi, hein...",
      "Esse banco tá precisando de um índice. Ou de um abraço.",
      "JOIN demais faz mal pro coração."]),
    (("spoon", "pentaho", "kettle"),
     ["Pentaho! Arrasta, conecta e reza.",
      "Mais uma transformação? Bora!",
      "ETL: Extrai, Transforma e... Lamenta."]),
    (("hop-gui", "apache hop", "hop web"),
     ["Apache Hop! Pulando de pipeline em pipeline.",
      "Hop hop hop! Eu também sei pular."]),
    (("pbidesktop", "power bi"),
     ["Power BI! Faz um gráfico de pizza pra mim?",
      "DAX é uma linguagem ou um feitiço?",
      "Esse dashboard vai ficar lindo."]),
    (("excel",), ["Excel aberto. Que comecem os PROCVs.",
                  "Cuidado com a célula mesclada...",
                  "Planilha nova? Adoro uma tabela dinâmica."]),
    (("winword",), ["Escrevendo um documento? Capricha na fonte.",
                    "Não esquece de salvar, hein!"]),
    (("powerpnt",), ["Slides! Bota uma transição de estrela.",
                     "Apresentação? Me coloca no slide final."]),
    (("code.exe", "visual studio code", "antigravity", "pycharm", "idea64", "devenv"),
     ["Codando! Lembra de commitar.",
      "Se compilar de primeira eu pago o café.",
      "Isso aí é um bug ou uma feature?",
      "Funciona na minha máquina. E na sua?"]),
    (("windowsterminal", "powershell", "cmd.exe", "bash", "mintty", "pwsh"),
     ["Modo hacker ativado.",
      "Cuidado com o comando que você cola aí!",
      "Tela preta = pessoa séria."]),
    (("teams", "slack", "whatsapp", "discord", "telegram"),
     ["Fofoca no chat? Me conta!",
      "Responde rápido que tão esperando.",
      "Reunião? Vou ficar quietinho... ou não."]),
    (("spotify",), ["Bota um som aí!",
                    "Essa música é boa. Acho. Não tenho ouvidos."]),
    (("steam", "epicgames", "riotclient", "roblox"),
     ["Opa, joguinho? Me deixa jogar também!"]),
    (("chrome", "msedge", "firefox", "brave", "opera"),
     ["Navegando por aí...",
      "Quantas abas abertas? Prefiro não saber.",
      "Pesquisando 'como ser produtivo'?"]),
    (("notepad",), ["Bloco de notas: o editor mais confiável do mundo."]),
    (("explorer.exe",), ["Arrumando as pastas? Organizadinho!",
                         "Essa Área de Trabalho tá cheia, hein."]),
]

PENSAMENTOS = [
    "Será que eu sou um caranguejo?",
    "Eu sou feito de pixels e muito amor.",
    "Bebe água!",
    "Já levantou pra alongar hoje?",
    "Tô de olho em você. Literalmente, tenho dois olhos.",
    "Um dia eu saio dessa tela.",
    "Fato: eu nunca tive um bug. Mentira.",
    "Pausa pro café?",
    "Postura! Costas retas!",
    "Tudo sob controle. Eu acho.",
    "Pensando em nada. Muito ocupado.",
    "Ctrl+S salva vidas.",
    "Se eu tivesse dedos eu te ajudava a digitar.",
    "Quem andou na minha barra de tarefas?",
    "Hoje eu tô me sentindo bem laranja.",
    "Às vezes eu só ando. É isso. Andar.",
]
CLIQUE = ["Ei!", "Cócegas!", "Oi oi!", "Precisa de algo?", "Hihi", "Tô trabalhando aqui, viu?", "Boop!"]
PEGOU = ["Wiii!", "Me põe no chão!", "Opa, tô voando!", "Cuidado comigo!", "Aonde a gente vai?"]
QUEDA = ["Ai!", "Isso doeu.", "Pousei. Mais ou menos.", "Tô bem! Tô bem!"]
CHACOALHA = ["Calma, respira!", "Tá nervoso com esse mouse?", "Tô ficando tonto aqui!"]
DIGITANDO = ["Que velocidade! O teclado tá pegando fogo!", "Digita, digita, digita...",
             "Isso é código ou desabafo?", "Calma que o teclado tem sentimentos!"]
COPIOU = ["Ctrl+C, Ctrl+V... clássico.", "Copiou? Vou fingir que não vi.", "Copia e cola: a arte suprema."]
ACORDOU = ["Ah! Voltou! Eu tava... vigiando.", "Não tava dormindo, juro!", "Bom te ver de novo!"]
DORMIR = ["Ninguém mexendo? Vou tirar um cochilo...", "Zzz... só cinco minutinhos..."]
BOOMS = ["BOOM!", "KABUM!", "POW!", "BLAM!", "CABRUM!"]

# ----------------------------- Visual ------------------------------
W, H = apc.W, apc.H          # sprite em células
TRANSP = "#010203"
FOGO = ["#FF4500", "#FFA500", "#FFD700", "#FF6347", "#FFB347"]
FUMACA = ["#9A9A9A", "#B5B5B5", "#7D7D7D", "#C8C8C8"]
CONFETE = ["#FF5E5E", "#FFD93D", "#6BCB77", "#4D96FF", "#C77DFF", "#FF8FAB"]

rnd = random.uniform


def rot_rect(x, y, a, f0, f1, h):
    """Retângulo rotacionado: ao longo do ângulo a, de f0 a f1, meia-espessura h."""
    c, s = math.cos(a), math.sin(a)
    pts = []
    for f, n in ((f0, -h), (f1, -h), (f1, h), (f0, h)):
        pts += [x + c * f - s * n, y + s * f + c * n]
    return pts


# ----------------------------- Efeitos -----------------------------
class Particle:
    def __init__(s, x, y, vx, vy, life, color, size=4, grav=0.0, shrink=True, layer=1, oval=False):
        s.x, s.y, s.vx, s.vy = x, y, vx, vy
        s.life = s.life0 = life
        s.color, s.size, s.grav, s.shrink, s.layer, s.oval = color, size, grav, shrink, layer, oval

    def update(s, dt, w):
        s.vy += s.grav * dt
        s.x += s.vx * dt
        s.y += s.vy * dt
        s.life -= dt
        return s.life > 0

    def draw(s, cv):
        r = s.size * (s.life / s.life0 if s.shrink else 1) / 2
        if r < 0.5:
            return
        f = cv.create_oval if s.oval else cv.create_rectangle
        f(s.x - r, s.y - r, s.x + r, s.y + r, fill=s.color, outline="")


class FloatText:
    layer = 1

    def __init__(s, x, y, text, color="#222", size=11, vy=-40, life=1.2, bold=True, shadow=False):
        s.x, s.y, s.text, s.color, s.vy, s.life = x, y, text, color, vy, life
        s.font = ("Segoe UI", size, "bold" if bold else "normal")
        s.shadow = shadow

    def update(s, dt, w):
        s.y += s.vy * dt
        s.life -= dt
        return s.life > 0

    def draw(s, cv):
        if s.shadow:
            cv.create_text(s.x + 2, s.y + 2, text=s.text, font=s.font, fill="#1A1A1A")
        cv.create_text(s.x, s.y, text=s.text, font=s.font, fill=s.color)


class Flash:
    layer = 1

    def __init__(s, x, y, r):
        s.x, s.y, s.R, s.t = x, y, r, 0.0

    def update(s, dt, w):
        s.t += dt
        return s.t < 0.35

    def draw(s, cv):
        r = s.R * (s.t / 0.08 if s.t < 0.08 else max(0.0, 1 - (s.t - 0.08) / 0.27))
        cv.create_oval(s.x - r, s.y - r, s.x + r, s.y + r, fill="#FFE066", outline="#FF8C1A", width=2)


class Rocket:
    layer = 1

    def __init__(s, x, y, tx, ty, S, sai=None):
        d = math.hypot(tx - x, ty - y) or 1
        sp = 760
        s.x, s.y, s.tx, s.ty, s.S = x, y, tx, ty, S
        s.vx, s.vy = (tx - x) / d * sp, (ty - y) / d * sp
        s.t, s.maxt = 0.0, d / sp
        s.sai = sai  # -1/1: foguete vai sair pela borda e viajar pro PC vizinho

    def update(s, dt, w):
        s.t += dt
        s.x += s.vx * dt
        s.y += s.vy * dt
        w.add(Particle(s.x - s.vx * 0.015, s.y - s.vy * 0.015, rnd(-25, 25), rnd(-40, 5),
                       rnd(0.3, 0.6), random.choice(FUMACA), size=s.S * 1.3, grav=-30, oval=True))
        if s.sai and (s.x < -10 or s.x > w.sw + 10):
            w.foguete_saiu(s)
            return False
        if s.t >= s.maxt:
            w.explode(s.tx, s.ty)
            return False
        return True

    def draw(s, cv):
        a = math.atan2(s.vy, s.vx)
        L, T = s.S * 3.4, s.S * 0.95
        cv.create_polygon(rot_rect(s.x, s.y, a, -L / 2, L / 2, T / 2), fill="#E8E8E8", outline="#444")
        cv.create_polygon(rot_rect(s.x, s.y, a, L / 2 - T * 0.6, L / 2 + T * 0.5, T / 2.4),
                          fill="#E53935", outline="")
        cv.create_polygon(rot_rect(s.x, s.y, a, -L / 2 - T * 0.2, -L / 2 + T * 0.5, T * 0.8),
                          fill="#555", outline="")


class Meteor:
    layer = 1

    def __init__(s, x, y, tx, ty, S):
        d = math.hypot(tx - x, ty - y) or 1
        sp = 560
        s.x, s.y, s.tx, s.ty, s.S = x, y, tx, ty, S
        s.vx, s.vy = (tx - x) / d * sp, (ty - y) / d * sp
        s.t, s.maxt, s.done = 0.0, d / sp, False

    def update(s, dt, w):
        s.t += dt
        s.x += s.vx * dt
        s.y += s.vy * dt
        for _ in range(2):
            w.add(Particle(s.x + rnd(-4, 4), s.y + rnd(-4, 4), -s.vx * 0.2 + rnd(-30, 30),
                           -s.vy * 0.2 + rnd(-30, 30), rnd(0.2, 0.45), random.choice(FOGO),
                           size=s.S * rnd(1, 2), oval=True))
        if s.t >= s.maxt:
            w.explode(s.tx, s.ty, 1.7)
            s.done = True
            return False
        return True

    def draw(s, cv):
        r = s.S * 2.6
        cv.create_oval(s.x - r, s.y - r, s.x + r, s.y + r, fill="#6D4C3D", outline="#FF8C1A", width=2)
        cv.create_oval(s.x - r * 0.4, s.y - r * 0.5, s.x + r * 0.1, s.y, fill="#4E342E", outline="")


class CanopyFall:
    """Paraquedas murchando e caindo depois do pouso."""
    layer = 1

    def __init__(s, cx, base, lw, h, chao, cor, lado):
        s.cx, s.base, s.lw, s.h, s.chao, s.cor, s.lado = cx, base, lw / 2, h, chao, cor, lado
        s.t = 0.0

    def update(s, dt, w):
        s.t += dt
        s.base += (s.chao - 4 - s.base) * min(1.0, 3 * dt)
        s.cx += s.lado * 60 * dt
        return s.t < 1.1

    def draw(s, cv):
        k = max(0.0, 1 - s.t / 1.1)
        h = max(1.0, s.h * k * 0.6)
        cv.create_arc(s.cx - s.lw, s.base - h, s.cx + s.lw, s.base + h, start=0, extent=180,
                      style="chord", fill=s.cor, outline="#3A2A40")


class Bola:
    """Bola de praia que quica, rola e passa de uma tela pra outra."""
    CORES = ["#FF5E5E", "#FFFFFF", "#4D96FF", "#FFD93D"]

    def __init__(s, x, y, vx, vy, S):
        s.x, s.y, s.vx, s.vy = x, y, vx, vy
        s.r = 3.4 * S
        s.ang = 0.0
        s.parada = 0.0
        s.cd_pet = 0.0

    def draw(s, cv):
        r = s.r
        for i, c in enumerate(Bola.CORES):
            cv.create_arc(s.x - r, s.y - r, s.x + r, s.y + r, start=math.degrees(s.ang) + i * 90, extent=90,
                          style="pieslice", fill=c, outline="")
        cv.create_oval(s.x - r, s.y - r, s.x + r, s.y + r, outline="#3A2A40", width=2)
        cv.create_oval(s.x - r * 0.25, s.y - r * 0.25, s.x + r * 0.25, s.y + r * 0.25, fill="#FFFFFF", outline="")
        cv.create_oval(s.x - r * 0.6, s.y - r * 0.7, s.x - r * 0.25, s.y - r * 0.4, fill="#FFFFFF", outline="")


def _caixa_texto(cv, x, y, texto, anchor, fonte=("Segoe UI", 10), cor="#222222", fundo="#FFFFFF",
                 borda="#5B4B8A", largura=320):
    tid = cv.create_text(x, y, text=texto, font=fonte, fill=cor, anchor=anchor, width=largura, justify="center")
    x1, y1, x2, y2 = cv.bbox(tid)
    r = cv.create_rectangle(x1 - 10, y1 - 6, x2 + 10, y2 + 6, fill=fundo, outline=borda, width=2)
    cv.tag_raise(tid, r)


class Banner:
    """Aviso grande no topo da tela (esconde-esconde, festa geral)."""
    layer = 1

    def __init__(s, pos, texto, life=6.0, cor="#5B4B8A"):
        s.pos, s.texto, s.life, s.cor = pos, texto, life, cor  # pos = (centro x, topo) do monitor principal

    def update(s, dt, w):
        s.life -= dt
        return s.life > 0

    def draw(s, cv):
        _caixa_texto(cv, s.pos[0], s.pos[1] + 60, s.texto, "n", fonte=("Segoe UI", 13, "bold"), cor=s.cor,
                     largura=600)


class Toast:
    """Avisinho no canto (reações e recados quando o bichinho não está aqui)."""
    layer = 1

    def __init__(s, pet, texto, life=6.0):
        s.pet, s.texto, s.life = pet, texto, life

    def update(s, dt, w):
        s.life -= dt
        return s.life > 0

    def draw(s, cv):
        toasts = [e for e in s.pet.effects if isinstance(e, Toast)]
        k = toasts.index(s) if s in toasts else 0
        p = s.pet.prim
        x, y = p["x1"] - 20, p["chao"] - 60 - k * 52
        _caixa_texto(cv, x, y, s.texto, "se", largura=280)


class Arco:
    """Bolinha (de neve, de papel...) voando em arco de um ponto a outro."""
    layer = 1

    def __init__(s, x0, y0, x1, y1, dur, cor, r):
        s.x0, s.y0, s.x1, s.y1, s.dur, s.cor, s.r = x0, y0, x1, y1, dur, cor, r
        s.t = 0.0

    def update(s, dt, w):
        s.t += dt
        return s.t < s.dur

    def draw(s, cv):
        k = min(1.0, s.t / s.dur)
        x = s.x0 + (s.x1 - s.x0) * k
        y = s.y0 + (s.y1 - s.y0) * k - math.sin(k * math.pi) * 90
        cv.create_oval(x - s.r, y - s.r, x + s.r, y + s.r, fill=s.cor, outline="#9E9E9E")


def rect_desenho(cv, x, y, yoff, S, ang=0.0, corte=None):
    """Função 'rect' pro aparencia.desenhar: normal, girada (ang) ou cortada embaixo (corte)."""
    if abs(ang) > 0.001:
        ca, sa = math.cos(ang), math.sin(ang)
        ox, oy = x + W * S / 2, y + yoff + H * S / 2

        def rect(x0, y0, x1, y1, c):
            pts = []
            for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
                dx, dy = px - ox, py - oy
                pts += [ox + dx * ca - dy * sa, oy + dx * sa + dy * ca]
            cv.create_polygon(pts, fill=c, outline="")
    elif corte is not None:
        def rect(x0, y0, x1, y1, c):
            y1 = min(y1, corte)
            if y1 > y0:
                cv.create_rectangle(x0, y0, x1, y1, fill=c, outline="")
    else:
        def rect(x0, y0, x1, y1, c):
            cv.create_rectangle(x0, y0, x1, y1, fill=c, outline="")
    return rect


VISITA_FALAS = [
    "Que tela bonita a do {casa}!", "Aqui é mais arrumadinho que no PC do {dono}.", "Cadê o lanche dessa casa?",
    "Vim só fazer uma visitinha!", "O {dono} tá trabalhando e eu passeando. Hehe.", "Que barra de tarefas espaçosa!",
    "Será que o {casa} tem biscoito?", "Daqui dá pra ver o PC do {dono}? Não? Tudo bem.",
    "Eu podia morar aqui. Brincadeira, {dono}!", "Essa tela tem uma vibe boa.",
]
BRINCADEIRAS = [("abraco", "Abraço"), ("toca_aqui", "Toca aqui!"), ("danca", "Batalha de dança"),
                ("corrida", "Corrida"), ("pega_pega", "Pega-pega"), ("conversa", "Conversinha"),
                ("bolinhas", "Guerra de bolinha de papel"), ("presente", "Trocar presente")]
CLIQUE_VISITA = ["Oi! Sou visita!", "Hihi, cócegas!", "Prazer!", "Seu PC é legal!", "Boop!"]
POSTAIS = ["Tô me divertindo muito por aqui!", "A tela daqui é enorme!", "Fiz um amigo novo!",
           "Volto logo, juro!", "Aqui tem muitas abas abertas também.", "Tá tudo bem, não esquece de beber água!"]
PRESENTES = ["um biscoito", "uma florzinha", "um pixel dourado", "um cafezinho", "uma meia perdida",
             "um adesivo brilhante", "uma estrela cadente"]
CONVERSAS = [
    [("a", "Oi {b}! Como tá o PC do {dono}?"), ("b", "Cheio de abas abertas, como sempre."), ("a", "Aqui também...")],
    [("b", "Seu dono trabalha muito?"), ("a", "Digita igual um foguete!"), ("b", "O meu fica olhando planilha.")],
    [("a", "Já experimentou a bazuca?"), ("b", "Já! Mas não conta pro {dono}."), ("a", "Segredo nosso.")],
    [("b", "Que tela bonita, {a}!"), ("a", "Obrigado! Eu mesmo que limpo."), ("b", "Dá pra ver!")],
    [("a", "Você é de qual PC mesmo?"), ("b", "Do {dono}! Vim de longe."), ("a", "Seja bem-vindo!")],
    [("b", "Bora fazer bagunça?"), ("a", "Sempre!"), ("b", "Hehehe.")],
    [("a", "Qual seu programa favorito?"), ("b", "O Bloco de Notas. Clássico."), ("a", "Respeito.")],
]


class Visitante:
    """Bichinho de outro PC passeando nesta tela. Quem cuida dele aqui é o Pet deste PC."""

    def __init__(s, w, dono, dono_nome, ap, gen, entra, alt=0.0, vx=0.0, vy=0.0):
        s.w, s.dono, s.dono_nome, s.gen = w, dono, dono_nome, gen
        s.ap = apc.validar(ap if isinstance(ap, dict) else {})
        pw = W * w.S
        s.facing = 1 if entra == "L" else -1
        s.x = -pw * 0.5 if entra == "L" else w.sw - pw * 0.5
        s.y = s.gy - alt
        s.vx, s.vy = vx, vy
        s.script = None
        s.bubble = None
        s.pose_reset()
        s.dragging = False
        s.ocupado = False      # numa brincadeira comandada pelo bichinho daqui
        s.saindo = False       # pode passar da borda (indo embora)
        s.carga = None
        s.destino = None
        s.esconde = None
        s.clip_chao = False
        s.ang = 0.0
        s.sumido = None
        s.presente = False
        now = time.monotonic()
        s.chegou = now
        s.fica = rnd(150, 300)
        s.blink_until = 0.0
        s.next_blink = now + rnd(2, 5)
        s.mostra_nome_ate = now + 5
        s.postal_cd = now + rnd(40, 90)

    def pose_reset(s):
        s.walking = False
        s.sit = False
        s.eyes = "normal"
        s.arm = "down"
        s.yoff = 0.0
        s.acc = set()

    @property
    def nome(s):
        return s.ap["nome"]

    @property
    def S(s):
        return s.w.S

    @property
    def gy(s):
        return s.w.chao_em(s.cx) - H * s.S

    @property
    def on_ground(s):
        return s.y >= s.gy - 0.5

    @property
    def cx(s):
        return s.x + W * s.S / 2

    def livre(s):
        pw = W * s.S
        return (not s.ocupado and not s.saindo and not s.esconde and not s.dragging and s.on_ground
                and s.vy == 0 and 0 <= s.x <= s.w.sw - pw)

    def say(s, txt, dur=None):
        if s.w.muted.get() or not txt or s.esconde:
            return
        s.bubble = (txt, time.monotonic() + (dur or 2.6 + len(txt) * 0.05))

    def pt(s, cx, cy):
        px = s.x + (cx if s.facing == 1 else W - cx) * s.S
        py = s.y + s.yoff + cy * s.S + (apc.SIT_DY * s.S if s.sit else 0)
        return px, py

    def hit(s, p, margin=6):
        x, y = p
        if s.clip_chao and y > s.w.chao_em(s.cx):
            return False
        top = s.y + s.yoff + apc.topo(s.ap) * s.S - margin
        return (s.x - margin <= x <= s.x + W * s.S + margin
                and top <= y <= s.y + s.yoff + H * s.S + margin)

    def wait(s, t):
        end = time.monotonic() + t
        while time.monotonic() < end:
            yield

    def walk_to(s, tx, speed=70):
        tx = max(0, min(s.w.sw - W * s.S, tx))
        s.facing = 1 if tx > s.x else -1
        s.walking = True
        while abs(s.x - tx) > 1:
            s.x += s.facing * min(speed * s.w.dt, abs(tx - s.x))
            yield
        s.walking = False

    # ---------- ciclo ----------
    def update(s, dt, now):
        w = s.w
        if now > s.next_blink:
            s.blink_until = now + 0.13
            s.next_blink = now + rnd(2, 6)
        if s.script and not s.dragging and not s.ocupado:
            try:
                next(s.script)
            except StopIteration:
                s.script = None
                s.pose_reset()
        if s.dragging or s.esconde:
            return
        if not s.on_ground or s.vy != 0:  # != 0: termina a aterrissagem mesmo parando a <0,5 px do chão
            s.vy += 1500 * dt
            s.x += s.vx * dt
            s.y += s.vy * dt
            teto = w.tela_em(s.cx)["teto"]
            if s.y < teto and s.vy < 0:  # bate no topo da tela
                s.y, s.vy = teto, -s.vy * 0.35
            if s.y >= s.gy:
                s.y = s.gy
                if s.vy > 750:
                    s.vy = -s.vy * 0.3
                    s.vx *= 0.6
                    s.say(random.choice(QUEDA))
                else:
                    s.vy = 0.0
                    s.vx = 0.0
        else:
            s.y = s.gy
        pw = W * s.S
        if s.x < -pw * 0.55 or s.x > w.sw - pw * 0.45:
            if (s.saindo or abs(s.vx) > 200 or not s.on_ground) and not s.ocupado:
                w.visitante_saiu(s, -1 if s.x < 0 else 1)
                return
        if not s.saindo and not s.script and not s.ocupado and s.on_ground:
            s.x = max(0, min(w.sw - pw, s.x))
        if not s.script and not s.ocupado and s.on_ground and s.vy == 0:
            s.brain(now)

    def brain(s, now):
        w = s.w
        if now - s.chegou > s.fica:
            s.script = s.sc_ir_embora()
            return
        if w.bolas and random.random() < 0.35:
            s.script = s.sc_chutar(random.choice(w.bolas))
            return
        if w.pode_brincar() and s.livre() and random.random() < 0.3:
            w.run(w.sc_brincadeira(s))
            return
        if now > s.postal_cd and random.random() < 0.3:
            s.postal_cd = now + rnd(90, 180)
            w.mandar_postal(s)
        opcoes = [(s.sc_andar, 40), (s.sc_parado, 25), (s.sc_sentar, 8), (s.sc_pular, 6),
                  (s.sc_dancinha, 5), (s.sc_comentar, 9)]
        fs, ws = zip(*opcoes)
        s.script = random.choices(fs, ws)[0]()

    # ---------- comportamentos ----------
    def sc_andar(s):
        yield from s.walk_to(s.x + rnd(80, 420) * random.choice([-1, 1]), rnd(40, 85))

    def sc_parado(s):
        yield from s.wait(rnd(2, 5))

    def sc_sentar(s):
        s.sit = True
        yield from s.wait(rnd(3, 7))
        s.sit = False

    def sc_pular(s):
        s.vy = -380
        yield
        while not s.on_ground:
            yield

    def sc_dancinha(s):
        yield from dancar(s, rnd(1.5, 2.5))

    def sc_comentar(s):
        s.say(random.choice(VISITA_FALAS).format(casa=s.w.nome_pc, dono=s.dono_nome))
        yield from s.wait(3)

    def sc_chegada(s, de):
        w = s.w
        lado = s.facing
        yield from s.walk_to(s.x + lado * rnd(140, 360), 90)
        if s.carga and s.carga.get("para") == w.id:
            rec, s.carga = s.carga, None
            s.eyes = "happy"
            s.say(f"Recado do {rec['de']}:\n“{rec['texto']}”", dur=12)
            yield from s.wait(4)
            return
        if s.destino and s.destino != w.id and s.destino in w.vivos():
            s.say(f"Só de passagem! Indo pro PC do {w.nome_de(s.destino)}.")
            yield from s.wait(1)
            s.saindo = True
            while True:
                s.facing, s.walking = lado, True
                s.x += lado * 120 * w.dt
                yield
        s.destino = None
        s.say(random.choice([f"Oi! Eu sou o {s.nome}, do PC do {s.dono_nome}!", "Visita surpresa!",
                             f"Cheguei! O {s.dono_nome} mandou um oi!", "Posso entrar? Já entrei."]))
        s.eyes = "happy"
        if w.present and not w.script and not w.esconde:
            w.facing = 1 if s.cx > w.cx else -1
            w.say(random.choice([f"Oba! O {s.nome} veio me visitar!", f"Oi {s.nome}! A tela é sua!",
                                 "Visitaaa!"]))
        yield from s.wait(1.5)

    def sc_ir_embora(s, fala=None):
        w = s.w
        s.ocupado = False
        s.saindo = True
        s.sit = False
        lado = w.lado_para(s.dono) if s.dono in w.vivos() else (1 if s.cx > w.sw / 2 else -1)
        s.say(fala or random.choice(["Tchau! Vou pra casa.", "Foi ótimo, até a próxima!",
                                     f"Tá na hora, o {s.dono_nome} deve tá com saudade.", "Volto outro dia!"]))
        yield from s.wait(1.4)
        while True:
            s.facing, s.walking = lado, True
            s.x += lado * 130 * w.dt
            yield

    def sc_chutar(s, b):
        w = s.w
        t = 0.0
        while b in w.bolas and t < 6:
            t += w.dt
            alvo = b.x - W * s.S / 2 - s.facing * W * s.S * 0.4
            if abs(alvo - s.x) < 6 and b.y > w.chao_em(b.x) - b.r * 3:
                break
            s.facing = 1 if b.x > s.cx else -1
            s.walking = True
            s.x = max(0, min(w.sw - W * s.S, s.x + s.facing * min(170 * w.dt, abs(alvo - s.x))))
            yield
        s.walking = False
        if b in w.bolas:
            s.say(random.choice(["Minha!", "Gol!", "Toma!"]))
            s.arm = "up"
            w.chutar(b, s.facing, forte=1.1)
            yield from s.wait(0.4)
            s.arm = "down"
        yield from s.wait(0.6)

    def sc_carinho(s):
        s.eyes = "happy"
        s.say(random.choice(["Hihi, que bom!", "Ai que carinho gostoso!", "Vou contar pro meu dono!"]))
        for _ in range(5):
            x, y = s.pt(rnd(3, 13), apc.topo(s.ap))
            s.w.add(FloatText(x, y, "❤", color=random.choice(["#FF4D79", "#FF8FAB"]), size=random.randint(10, 15),
                              vy=-rnd(30, 55), life=rnd(1.0, 1.6), bold=False))
            yield from s.wait(0.2)
        yield from s.wait(1.2)

    def sc_escondido(s, rodada):
        w = s.w
        S, pw = s.S, W * s.S
        lugar = random.choice(["lado", "topo", "barra"])
        s.esconde = {"rodada": rodada, "inicio": time.monotonic()}
        s.bubble = None
        s.vx = s.vy = 0.0
        if lugar == "lado":
            if random.random() < 0.5:
                s.x, s.facing = -pw * 0.62, 1
            else:
                s.x, s.facing = w.sw - pw * 0.38, -1
            s.y = s.gy
        elif lugar == "topo":
            s.x = rnd(pw, w.sw - 2 * pw)
            s.y = -H * S * 0.55
            s.ang = math.pi
        else:
            s.x = rnd(pw, w.sw - 2 * pw)
            s.y = s.gy + H * S * 0.6
            s.clip_chao = True
        dica = time.monotonic() + rnd(18, 26)
        while s.esconde and time.monotonic() - s.esconde["inicio"] < 100:
            if time.monotonic() > dica:
                dica = time.monotonic() + rnd(15, 22)
                hx = max(30, min(w.sw - 30, s.cx))
                hy = max(20, min(w.chao_em(s.cx) - 10, s.y + (H * S if lugar == "topo" else 0)))
                w.add(FloatText(hx, hy, "hihi", color="#9C8FC4", size=8, vy=-10, life=1.2, bold=False))
            yield
        if s.esconde:  # ninguém achou
            s.esconde = None
            w.espalhar(w.envelope("esconde_fim", rodada=rodada, achou=None, segs=100, pnome=s.nome))
            w.on_esconde_fim(None, 100, s.nome)
            s.sair_esconderijo()
            s.script = s.sc_ir_embora("Ninguém me achou! Ganhei! Vou pra casa.")

    def sair_esconderijo(s):
        s.esconde = None
        s.clip_chao = False
        s.ang = 0.0
        if s.y > s.gy:
            s.y = s.gy
            s.vy = -450
        elif s.y < 0:
            s.y = 0
        s.x = max(0, min(s.w.sw - W * s.S, s.x))

    # ---------- desenho ----------
    def draw(s, cv, now):
        S = s.S
        mx, my = cursor_pos()
        ex, ey = s.pt(8, 4)
        lx = ((1 if mx > ex else -1) * s.facing) if abs(mx - ex) > 40 else 0
        ly = -1 if my < ey - 150 else 0
        rect = rect_desenho(cv, s.x, s.y, s.yoff, S, s.ang, s.w.chao_em(s.cx) if s.clip_chao else None)
        apc.desenhar(rect, s.x, s.y, S, s.ap, facing=s.facing, yoff=s.yoff, sit=s.sit,
                     walk_phase=int(now * 9) % 2 if s.walking else None,
                     eyes="big" if s.dragging else s.eyes, arm=s.arm, acc=s.acc, look=(lx, ly),
                     blink=now < s.blink_until, soot=False)
        if s.presente:
            x0, y0 = s.pt(13.8 if s.facing == 1 else 2.2, 5.0)
            x1 = x0 + 3 * S * s.facing
            xa, xb = min(x0, x1), max(x0, x1)
            cv.create_rectangle(xa, y0, xb, y0 + 3 * S, fill="#4D96FF", outline="#2B5797")
            cv.create_rectangle((xa + xb) / 2 - S * 0.35, y0, (xa + xb) / 2 + S * 0.35, y0 + 3 * S,
                                fill="#FFD93D", outline="")
            cv.create_rectangle(xa, y0 + 1.15 * S, xb, y0 + 1.85 * S, fill="#FFD93D", outline="")

    def draw_bubble(s, cv, now):
        if s.esconde:
            return
        if s.bubble and now > s.bubble[1]:
            s.bubble = None
        hx = s.cx
        hy = s.y + s.yoff - 6 + (apc.topo(s.ap) + (apc.SIT_DY if s.sit else 0)) * s.S
        if s.bubble:
            balao(cv, s.w.sw, s.bubble[0], 240, hx, hy, s.y + s.yoff + H * s.S + 10)
        elif now < s.mostra_nome_ate or s.hit(cursor_pos()):
            _caixa_texto(cv, hx, hy - 4, f"{s.nome} · visita do {s.dono_nome}", "s", fonte=("Segoe UI", 8),
                         cor="#5B4B8A", borda="#C9B8F0", largura=260)


def dancar(b, dur):
    """Dancinha pra qualquer bichinho (o daqui ou visita)."""
    w = b if isinstance(b, Pet) else b.w
    end = time.monotonic() + dur
    i = 0
    while time.monotonic() < end:
        i += 1
        b.facing *= -1
        b.arm = "up" if i % 2 else "down"
        b.yoff = -b.S * 1.5
        if i % 2:
            x, y = b.pt(rnd(2, 14), apc.topo(b.ap) - 1)
            w.add(FloatText(x, y, random.choice(["♪", "♫"]), color=random.choice(CONFETE), size=13, vy=-30,
                            life=1.0, bold=False))
        yield from b.wait(0.12)
        b.yoff = 0.0
        yield from b.wait(0.13)
    b.arm = "down"
    b.yoff = 0.0


class _Acabou(Exception):
    """A brincadeira foi interrompida (visita saiu, foi arrastada...)."""


# ----------------------------- Rede --------------------------------
class Net:
    """UDP simples: descoberta por broadcast + mensagens JSON pequenas.
    Só carrega estado do bichinho (posição, foguete, chamado). Nada do PC é enviado."""

    def __init__(self, porta):
        self.porta = porta
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        try:
            s.ioctl(socket.SIO_UDP_CONNRESET, False)  # Windows: ignora "porta inalcançável"
        except Exception:
            pass
        s.bind(("", porta))
        s.setblocking(False)
        self.sock = s
        self.broadcasts = self._broadcasts()
        self.manuais = []
        for p in PEERS_MANUAIS:
            host, _, port = p.partition(":")
            self.manuais.append((host, int(port) if port else PORTA))

    def _broadcasts(self):
        alvos = {"255.255.255.255"}
        try:
            for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
                ip = info[4][0]
                if not ip.startswith("127."):
                    alvos.add(".".join(ip.split(".")[:3]) + ".255")
        except Exception:
            pass
        return [(a, PORTA) for a in alvos]

    def send(self, msg, addr):
        try:
            self.sock.sendto(json.dumps(msg, ensure_ascii=False).encode("utf-8"), addr)
        except OSError:
            pass

    def recv_all(self):
        for _ in range(200):
            try:
                data, addr = self.sock.recvfrom(4096)
            except BlockingIOError:
                return
            except OSError:
                continue
            try:
                m = json.loads(data.decode("utf-8"))
            except Exception:
                continue
            if isinstance(m, dict):
                yield m, addr


# ----------------------------- O bichinho -------------------------
class Pet:
    def __init__(self, root):
        self.root = root
        self.atualizar_monitores()
        self.dpi = 96
        try:
            self.dpi = user32.GetDpiForSystem()
        except Exception:
            pass
        cfg0 = carregar_config()
        self.ap = apc.validar(cfg0.get("aparencia", {}))
        esc = cfg0.get("escala", ESCALA)
        self.escala = esc if isinstance(esc, int) and 2 <= esc <= 8 else ESCALA
        self.S = max(2, round(self.escala * self.dpi / 96))

        root.overrideredirect(True)
        root.geometry(self.geometria())
        root.attributes("-topmost", True)
        root.attributes("-transparentcolor", TRANSP)
        root.configure(bg=TRANSP)
        self.cv = tk.Canvas(root, bg=TRANSP, highlightthickness=0, width=self.sw, height=self.sh)
        self.cv.pack(fill="both", expand=True)
        root.update_idletasks()
        root.update()
        self.hwnd = user32.GetAncestor(root.winfo_id(), 2) or root.winfo_id()
        st = user32.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(self.hwnd, GWL_EXSTYLE, st | WS_EX_LAYERED | WS_EX_TOOLWINDOW | WS_EX_TRANSPARENT)
        self._clickthrough = True

        # estado físico
        self.x = rnd(self.prim["x0"] + 40, self.prim["x1"] - 40 - W * self.S)  # nasce no monitor principal
        self.y = -H * self.S * 2
        self.vx = self.vy = 0.0
        self.facing = 1
        self.flying = False
        self.dragging = False
        self.ang = 0.0            # rotação (rolando)
        self.omega = 0.0
        self.rolando = False
        self.air_top = self.y     # ponto mais alto da queda atual
        self.paraquedas = False
        self.pq_open = 0.0
        self.pq_t = 0.0
        self.roda_ang = 0.0
        self.carro_cor = "#E53935"
        # brincadeiras em rede
        self.bolas = []
        self.carga = None          # recado que ele está levando
        self.esconde = None        # esconde-esconde em andamento (escondido neste PC)
        self.clip_chao = False     # esconderijo atrás da barra de tarefas
        self.limites = {}          # anti-spam por tipo de mensagem
        plac = carregar_config().get("placar", {})
        self.placar = {str(k)[:20]: int(v) for k, v in plac.items()
                       if isinstance(v, int)} if isinstance(plac, dict) else {}
        self.pressing = False
        self.drag_hist = deque(maxlen=8)

        # pose
        self.pose_reset()
        self.soot_until = 0.0
        self.blink_until = 0.0
        self.next_blink = time.monotonic() + rnd(2, 5)

        # IA / scripts
        self.script = None
        self.sleeping = False
        self.effects, self.pending = [], []
        self.bubble = None
        self.oculto_ate = 0.0  # "sumir por um tempo"
        self.gamer = None      # modo gamer: nome do jogo aberto (escondido enquanto joga)
        self.musica = None     # dançando com música: {"intensidade", "estilo", "so_ativo"}
        self.companion = None
        self.iniciar_opcoes()
        self.dt = 1 / FPS
        self.last = time.monotonic()

        # sensores
        now = time.monotonic()
        self.next_crazy = now + rnd(40, 90)  # a primeira loucura vem logo
        self.next_fg = now
        self.next_misc = now
        self.last_exe = None
        self.comment_cd = now + 8
        self.typing_cd = now + 30
        self.shake_cd = now
        self.clip_cd = now + 20
        self.clip_seq = user32.GetClipboardSequenceNumber()
        self.last_tick, _ = last_input()
        self.last_cur = cursor_pos()
        self.key_frames = deque()
        self.cur_hist = deque()
        self.clicks = deque()
        self.fullscreen = False
        self.landed_hard_said = False
        self.flags_dia = set()

        # rede
        self.present = False          # o bichinho está NESTE PC?
        self.id = os.environ.get("BITU_ID") or uuid.uuid4().hex[:10]
        self.nome_pc = nome_deste_pc()
        cfg = carregar_config()
        self.ordem = float(cfg.get("ordem", 100)) if isinstance(cfg.get("ordem", 100), (int, float)) else 100.0
        self.peers = {}               # id -> dict(nome, addr, ordem, pet, gen, idle, last)
        self.pet_gen = 0
        self.max_gen = 0
        self.transit = None
        self.visit_destino = None
        self.sem_pet_desde = now
        self.primeiro_spawn = True
        self.next_hello = now
        self.foguete_cd = 0.0
        self.casa_press = False
        # cada PC tem o seu bichinho; os dos amigos aparecem aqui como visitas
        self.visitantes = {}          # id do dono -> Visitante
        self.vis_gen = {}             # id do dono -> última geração recebida
        self.vis_transit = {}         # id do dono -> envio de visita em andamento
        self.onde = None              # id do PC onde o MEU bichinho está visitando
        self.onde_sumido = None
        self.v_press = None
        self.v_hist = deque(maxlen=8)
        self.net = None
        if REDE_LIGADA:
            try:
                self.net = Net(PORTA)
            except OSError as e:
                dbg("rede desligada:", e)
                self.net = None
        self.nascer(1)
        if self.net:
            self.hello(pergunta=True)

        self.jira_iniciar()
        self.criar_bandeja()
        self.iniciar_companion()
        self.bind()
        self.tick()

    # ---------- rede ----------
    def envelope(self, t, **kw):
        m = {"app": "bitu", "v": 1, "grupo": GRUPO, "id": self.id, "nome": self.nome_pc, "t": t}
        m.update(kw)
        return m

    def tem_pet(self):
        return self.present or self.transit is not None

    def hello(self, pergunta=False, addr=None):
        if not self.net:
            return
        m = self.envelope("hello", porta=self.net.porta, ordem=self.ordem, pet=self.present,
                          gen=self.pet_gen, idle=round(last_input()[1]), q=pergunta,
                          pnome=self.nome, aceita=self.visitas_ok.get() and not self.oculto, fora=self.onde,
                          visitas=(list(self.visitantes) + list(self.vis_transit))[:20],
                          telas=[[t["x0"], t["teto"], t["x1"], t["fundo"]] for t in self.telas][:6])
        if addr:
            self.net.send(m, addr)
            return
        alvos = set(self.net.broadcasts) | set(self.net.manuais)
        for p in self.vivos().values():
            alvos.add(p["addr"])
        for a in alvos:
            self.net.send(m, a)

    def vivos(self):
        now = time.monotonic()
        return {pid: p for pid, p in self.peers.items() if now - p["last"] < 8}

    def anel(self):
        """Lista de ids na ordem da esquerda pra direita (fecha em círculo)."""
        lst = [(p["ordem"], p["nome"], pid) for pid, p in self.vivos().items()]
        lst.append((self.ordem, self.nome_pc, self.id))
        lst.sort()
        return [x[2] for x in lst]

    def vizinhos(self):
        if not self.net:
            return None, None
        a = self.anel()
        if len(a) < 2:
            return None, None
        i = a.index(self.id)
        v = self.vivos()
        esq, dir_ = v.get(a[(i - 1) % len(a)]), v.get(a[(i + 1) % len(a)])
        if esq:
            esq = dict(esq, id=a[(i - 1) % len(a)])
        if dir_:
            dir_ = dict(dir_, id=a[(i + 1) % len(a)])
        return esq, dir_

    def tem_vizinho(self):
        return self.vizinhos()[1] is not None

    @staticmethod
    def telas_validas(v):
        """Monitores que outro PC anunciou: até 6 retângulos [x0, y0, x1, y1] com números razoáveis."""
        if not isinstance(v, list):
            return None
        saida = []
        for r in v[:6]:
            if (isinstance(r, list) and len(r) == 4 and all(isinstance(n, (int, float)) for n in r)
                    and all(abs(n) < 100000 for n in r) and r[2] > r[0] and r[3] > r[1]):
                saida.append([float(n) for n in r])
        return saida or None

    def mapa_rede(self):
        """PCs da rede na ordem das telas (esquerda → direita), para o mapa da Central."""
        vivos = self.vivos()

        def pn(pid):
            return self.nome if pid == self.id else vivos.get(pid, {}).get("pnome", "bichinho")
        saida = []
        for pid in self.anel():
            if pid == self.id:
                saida.append({"id": pid, "eu": True, "nome": self.nome_pc, "pnome": self.nome,
                              "em_casa": self.present, "escondido": self.oculto,
                              "telas": [[t["x0"], t["teto"], t["x1"], t["fundo"]] for t in self.telas],
                              "visitas": [pn(d) for d in self.visitantes],
                              "aceita": self.visitas_ok.get() and not self.oculto})
            else:
                p = vivos[pid]
                saida.append({"id": pid, "eu": False, "nome": p["nome"], "pnome": p["pnome"], "em_casa": p["pet"],
                              "escondido": False, "telas": p.get("telas") or [[0, 0, 1920, 1080]],
                              "visitas": [pn(d) for d in p["visitas"]], "aceita": p["aceita"]})
        return saida

    def nome_de(self, pid):
        if pid == self.id:
            return self.nome_pc
        p = self.peers.get(pid)
        return p["nome"] if p else "?"

    def onde_esta(self):
        if self.present:
            return self.nome_pc
        if self.onde and self.onde in self.vivos():
            return self.nome_de(self.onde)
        return None

    def vizinhos_visita(self):
        """Vizinhos que aceitam receber visita do meu bichinho."""
        esq, dir_ = self.vizinhos()
        return (esq if esq and esq.get("aceita", True) else None,
                dir_ if dir_ and dir_.get("aceita", True) else None)

    def nascer(self, gen, fala=None):
        dbg("nasceu gen", gen)
        self.present = True
        self.transit = None
        self.pet_gen = gen
        self.max_gen = max(self.max_gen, gen)
        self.script = None
        self.pose_reset()
        self.parar_giro()
        self.x = rnd(self.sw * 0.2, self.sw * 0.8)
        self.y = -H * self.S * 2
        self.vx = self.vy = 0.0
        self.landed_hard_said = True
        self.onde = None
        self.onde_sumido = None
        if self.primeiro_spawn:
            self.say(self.saudacao())
        else:
            self.say(fala or random.choice(["Voltei! Alguém fechou o PC onde eu tava.", "Caí do céu! De novo."]))
        self.primeiro_spawn = False
        self.hello()

    def net_tick(self, now):
        if not self.net:
            return
        for m, addr in self.net.recv_all():
            try:
                self.on_msg(m, addr, now)
            except Exception:
                dbg("msg ruim", traceback.format_exc())

        if now > self.next_hello:
            self.next_hello = now + 2
            self.hello()

        # transferência em andamento: reenvia até confirmar
        tr = self.transit
        if tr:
            if now > tr["prazo"]:
                dbg("transferência falhou, pet volta")
                self.transit = None
                self.present = True
                self.pose_reset()
                pw = W * self.S
                if tr["saiu"] < 0:
                    self.x, self.facing = 0, 1
                else:
                    self.x, self.facing = self.sw - pw, -1
                self.y = self.gy
                self.say(f"O PC do {tr['nome']} não tá aceitando visitas agora. Voltei!" if tr.get("recusou")
                         else f"A porta do PC do {tr['nome']} tava fechada! Voltei.")
                if isinstance(tr["msg"].get("carga"), dict):
                    self.carga = tr["msg"]["carga"]
            elif now > tr["prox"]:
                tr["prox"] = now + 0.4
                self.net.send(tr["msg"], tr["addr"])

        vivos = self.vivos()
        # meu bichinho está visitando alguém: confere se ele continua existindo por lá
        if not self.present and not self.transit:
            host = next((pid for pid, p in vivos.items() if self.id in p.get("visitas", ())), None)
            if host:
                self.onde, self.onde_sumido = host, None
            elif self.onde_sumido is None:
                self.onde_sumido = now
            elif now - self.onde_sumido > 8:
                nome = self.nome_de(self.onde) if self.onde else "?"
                self.nascer(self.max_gen + 1, fala=f"Voltei pra casa! O PC do {nome} sumiu da rede."
                            if nome != "?" else "Me perdi no caminho... mas voltei!")
        # visitas indo embora: reenvia até o outro lado confirmar
        for dono, tr in list(self.vis_transit.items()):
            if now > tr["prazo"]:
                self.vis_transit.pop(dono, None)
            elif now > tr["prox"]:
                tr["prox"] = now + 0.4
                self.net.send(tr["msg"], tr["addr"])
        # visitas cujo dono sumiu ou já tem o bichinho em casa
        for dono, v in list(self.visitantes.items()):
            p = vivos.get(dono)
            if p is None:
                v.sumido = v.sumido or now
                if now - v.sumido > 10:
                    self.remover_visitante(v, f"Meu dono ({v.dono_nome}) saiu da rede. Tchau!")
            else:
                v.sumido = None
                if p.get("pet") and now - v.chegou > 6:
                    self.remover_visitante(v, None)

    def on_msg(self, m, addr, now):
        if m.get("app") != "bitu" or m.get("grupo") != GRUPO:
            return
        pid, t = m.get("id"), m.get("t")
        if not isinstance(pid, str) or pid == self.id or len(pid) > 40:
            return
        nome = str(m.get("nome", "?"))[:20]

        if t == "hello":
            porta = int(m.get("porta", PORTA))
            gen = int(m.get("gen", 0))
            novo = pid not in self.vivos()
            vis = m.get("visitas") if isinstance(m.get("visitas"), list) else []
            self.peers[pid] = {"nome": nome, "addr": (addr[0], porta), "ordem": float(m.get("ordem", 100)),
                               "pet": bool(m.get("pet")), "gen": gen, "idle": float(m.get("idle", 0)),
                               "last": now, "pnome": self.texto_limpo(m.get("pnome"), 20) or "bichinho",
                               "aceita": m.get("aceita", True) is not False,
                               "visitas": {x for x in vis if isinstance(x, str)},
                               "telas": self.telas_validas(m.get("telas"))}
            if novo:
                dbg("conheceu", nome)
                if self.present and not self.transit:
                    self.say(f"Achei o PC do {nome} na rede!")
            if m.get("q"):
                self.hello(addr=(addr[0], porta))
            return

        if t == "tchau":
            self.peers.pop(pid, None)
            v = self.visitantes.get(pid)
            if v:
                self.remover_visitante(v, f"Meu dono desligou o PC. Tchau tchau!")
            return

        if t == "aparencia":
            # o dono mudou o visual do bichinho dele: se ele estiver aqui de visita, atualiza
            v = self.visitantes.get(pid)
            if v and isinstance(m.get("ap"), dict):
                v.ap = apc.validar(m["ap"])
                v.say("Meu dono me deixou de visual novo!")
            return

        if t in ("ack", "recusa"):
            gen = int(m.get("gen", -1))
            dono = m.get("dono") if isinstance(m.get("dono"), str) else self.id
            if dono == self.id:
                if self.transit and gen == self.transit["gen"]:
                    dbg(t, "de", nome)
                    if t == "ack":
                        self.onde = self.transit.get("para") or pid
                        self.onde_sumido = None
                        self.transit = None
                    else:
                        self.transit["recusou"] = True
                        self.transit["prazo"] = 0
            else:
                tr = self.vis_transit.get(dono)
                if tr and gen == tr["gen"]:
                    self.vis_transit.pop(dono, None)
            return

        if t == "postal":
            texto = self.texto_limpo(m.get("texto"))
            if texto and not self.present and self.liberado(("postal", pid), 20):
                self.add(Toast(self, f"📮 Cartão-postal do {self.nome} (no PC do {nome}):\n“{texto}”", life=10))
            return

        if t == "convite":
            if not self.liberado(("convite", pid), 5):
                return
            motivo = None
            if not self.visitas_ok.get():
                motivo = "não tá aceitando convites"
            elif self.oculto:
                motivo = "tá escondido agora"
            elif not self.present or self.transit:
                motivo = "já tá passeando"
            elif self.esconde or self.parado.get() or self.sleeping or self.dragging:
                motivo = "tá ocupado agora"
            if motivo:
                self.net.send(self.envelope("convite_nao", motivo=motivo, pnome=self.nome), addr)
                return
            self.run(self.sc_visitar(self.lado_para(pid), destino=pid,
                                     fala=f"O {nome} me convidou pra visitar! Já vou!"))
            return

        if t == "convite_nao":
            pn = self.texto_limpo(m.get("pnome"), 20) or "bichinho"
            mot = self.texto_limpo(m.get("motivo"), 40)
            self.add(Toast(self, f"O {pn} (PC do {nome}) {mot}.", life=5))
            return

        if t == "pet":
            self.receber_pet(m, addr, nome)
            return

        if t in ("foguete", "bola", "festa_geral", "reacao") and not self.opc("efeitos_amigos"):
            return

        if t == "foguete":
            if now < self.foguete_cd:
                return
            self.foguete_cd = now + 0.4
            entra = m.get("entra")
            yf = max(0.05, min(0.9, float(m.get("yf", 0.4))))
            x = -10 if entra == "L" else self.sw + 10
            y = yf * self.sh
            tx = rnd(self.sw * 0.25, self.sw * 0.75)
            ty = rnd(self.sh * 0.2, self.ground - 100)
            self.add(Rocket(x, y, tx, ty, self.S))
            fx = 90 if entra == "L" else self.sw - 90
            self.add(FloatText(fx, y - 24, f"Foguete do PC do {nome}!", color="#E53935", size=10,
                               vy=-15, life=2.5, shadow=True))
            dbg("foguete recebido de", nome)
            if self.present:
                self.say(random.choice([f"Ei! O {nome} tá atirando em mim!", "Ataque aéreo!",
                                        f"Isso veio do PC do {nome}?!"]))
            return

        if t == "recado_direto":
            texto = self.texto_limpo(m.get("texto"))
            if texto and self.liberado(("recado", pid), 2):
                de = self.texto_limpo(m.get("de"), 20) or nome
                self.add(Toast(self, f"✉ Recado do {de}:\n{texto}", life=12))
            return

        if t == "bola":
            if not self.liberado(("bola", pid), 0.3):
                return
            if len(self.bolas) >= 3:
                self.bolas.pop(0)
            r = 3.4 * self.S
            x = -r if m.get("entra") == "L" else self.sw + r
            y = max(r, min(self.ground - r, float(m.get("yf", 0.5)) * self.sh))
            vx = max(-1500.0, min(1500.0, float(m.get("vx", 0))))
            vy = max(-1500.0, min(1500.0, float(m.get("vy", 0))))
            if m.get("entra") == "L":
                vx = abs(vx) or 300
            else:
                vx = -abs(vx) or -300
            b = Bola(x, y, vx, vy, self.S)
            self.bolas.append(b)
            if self.present and not self.script and not self.esconde and random.random() < 0.7:
                self.say(random.choice([f"Bola do {nome}!", "Opa, bola!", "Chegou a bola!"]))
                self.script = self.sc_chutar(b)
            return

        if t == "esconde_comeco":
            if self.liberado("esconde_comeco", 5):
                self.on_esconde_comeco(self.texto_limpo(m.get("por"), 20) or nome,
                                       self.texto_limpo(m.get("pnome"), 20) or "bichinho")
            return

        if t == "esconde_fim":
            if self.liberado("esconde_fim", 3):
                achou = self.texto_limpo(m.get("achou"), 20) or None
                self.on_esconde_fim(achou, max(0, min(999, int(m.get("segs", 0)))),
                                    self.texto_limpo(m.get("pnome"), 20) or "bichinho")
            return

        if t == "festa_geral":
            if self.liberado(("festa", pid), 15):
                self.festa_geral(por=nome)
            return

        if t == "reacao":
            if self.liberado(("reacao", pid), 2):
                self.reagir(str(m.get("tipo")), de=nome)
            return

        if t == "chamar":
            # o dono quer o bichinho dele de volta
            v = self.visitantes.get(pid)
            if v and not v.esconde and not v.saindo:
                dbg("visita chamada pelo dono", nome)
                v.ocupado = False
                v.dragging = False
                v.script = v.sc_ir_embora(f"Meu dono tá me chamando! Tchau, {self.nome_pc}!")
            return

    def enviar_pet(self, viz, lado, modo="walk", silencioso=False, **extra):
        """Manda o bichinho pro vizinho. lado = -1 (saiu pela esquerda) ou 1 (direita)."""
        gen = self.max_gen + 1
        self.max_gen = gen
        msg = self.envelope("pet", gen=gen, entra="R" if lado < 0 else "L",
                            alt=max(0.0, self.gy - self.y), vx=self.vx, vy=self.vy, modo=modo,
                            soot=max(0.0, self.soot_until - time.monotonic()),
                            destino=self.visit_destino, ap=self.ap,
                            carro=self.carro_cor if self.carro else None, carga=self.carga,
                            dono=self.id, dono_nome=self.nome_pc, **extra)
        self.carga = None
        now = time.monotonic()
        self.transit = {"gen": gen, "msg": msg, "addr": viz["addr"], "nome": viz["nome"], "para": viz.get("id"),
                        "prox": now + 0.4, "prazo": now + 3.0, "saiu": lado}
        self.net.send(msg, viz["addr"])
        dbg("enviou pet para", viz["nome"], "gen", gen)
        self.pet_gen = gen
        self.present = False
        self.script = None
        self.pose_reset()
        self.bubble = None
        if not silencioso:
            fx = 70 if lado < 0 else self.sw - 70
            seta = "←" if lado < 0 else "→"
            self.add(FloatText(fx, self.chao_em(fx) - 70, f"{seta} PC do {viz['nome']}", color="#555555",
                               size=10, vy=-12, life=2.2))
        self.hello()

    def receber_pet(self, m, addr, nome):
        pid = m.get("id")
        gen = int(m.get("gen", 0))
        dono = m.get("dono") if isinstance(m.get("dono"), str) else pid
        if dono != self.id and (not self.visitas_ok.get() or self.oculto):
            self.net.send(self.envelope("recusa", gen=gen, dono=dono), addr)
            return
        self.net.send(self.envelope("ack", gen=gen, dono=dono), addr)
        entra = m.get("entra") if m.get("entra") in ("L", "R") else ("R" if self.lado_para(pid) > 0 else "L")
        if dono != self.id:
            self.receber_visitante(m, dono, gen, entra, nome)
            return
        # é o MEU bichinho voltando pra casa
        if self.present and self.pet_gen >= gen:
            return  # repetida
        dbg("meu pet voltou de", nome, "gen", gen)
        self.onde = None
        self.onde_sumido = None
        self.present = True
        self.transit = None
        self.pet_gen = gen
        self.max_gen = max(self.max_gen, gen)
        self.script = None
        self.pose_reset()
        pw = W * self.S
        if entra == "L":
            self.x, self.facing = -pw * 0.5, 1
        else:
            self.x, self.facing = self.sw - pw * 0.5, -1
        alt = max(0.0, min(float(m.get("alt", 0)), self.gy - 40))
        self.y = self.gy - alt
        self.vx = max(-1600.0, min(1600.0, float(m.get("vx", 0))))
        self.vy = max(-1600.0, min(1600.0, float(m.get("vy", 0))))
        soot = max(0.0, min(30.0, float(m.get("soot", 0))))
        if soot:
            self.soot_until = time.monotonic() + soot
        self.landed_hard_said = False
        self.parar_giro()
        self.air_top = self.y - (200 if alt > 2 else 0)
        cg = m.get("carga")
        if isinstance(cg, dict) and isinstance(cg.get("para"), str) and self.texto_limpo(cg.get("texto")):
            self.carga = {"de": self.texto_limpo(cg.get("de"), 20) or nome, "para": cg["para"][:40],
                          "texto": self.texto_limpo(cg.get("texto"))}
        if m.get("modo") == "esconde":
            self.vx = self.vy = 0.0
            self.script = self.sc_escondido(self.texto_limpo(m.get("rodada"), 12))
            self.hello()
            return
        destino = m.get("destino") if isinstance(m.get("destino"), str) else None
        carro = m.get("carro")
        if isinstance(carro, str) and apc._HEX.match(carro) and alt <= 2:
            self.vx = self.vy = 0.0
            self.script = self.sc_carro_chega(nome, carro)
        elif alt > 2:
            self.say(f"Wiiii! Vim voando do PC do {nome}!")
        elif m.get("modo") == "throw" and abs(self.vx) > 1:
            self.rolando = True  # veio rolando pelo chão
            self.ang = 0.5 * (1 if self.vx > 0 else -1)
            self.say(f"Vim rolando do PC do {nome}!")
        else:
            self.vx = self.vy = 0.0
            self.script = self.sc_chegada(nome, destino)
        self.hello()

    def foguete_saiu(self, r):
        esq, dir_ = self.vizinhos()
        viz = dir_ if r.sai > 0 else esq
        if not viz:
            return
        self.net.send(self.envelope("foguete", entra="L" if r.sai > 0 else "R",
                                    yf=r.y / self.sh), viz["addr"])
        dbg("foguete enviado para", viz["nome"])

    def chamar(self):
        for pid, p in self.vivos().items():
            if p["pet"]:
                self.net.send(self.envelope("chamar"), p["addr"])
                x, y = self.casa_pos()[:2]
                self.add(FloatText(x, y - 20, f"Chamando o {self.nome}...", color="#555555", size=10,
                                   vy=-15, life=2))
                return
        x, y = self.casa_pos()[:2]
        self.add(FloatText(x, y - 20, "Ninguém respondeu...", color="#555555", size=10, vy=-15, life=2))

    def mover_posicao(self, d):
        lst = sorted([(p["ordem"], p["nome"], pid) for pid, p in self.vivos().items()]
                     + [(self.ordem, self.nome_pc, self.id)])
        i = [x[2] for x in lst].index(self.id)
        if d < 0 and i > 0:
            a = lst[i - 1][0]
            b = lst[i - 2][0] if i >= 2 else a - 2
            self.ordem = (a + b) / 2 if b < a else a - 0.5
        elif d > 0 and i < len(lst) - 1:
            a = lst[i + 1][0]
            b = lst[i + 2][0] if i + 2 < len(lst) else a + 2
            self.ordem = (a + b) / 2 if b > a else a + 0.5
        cfg = carregar_config()
        cfg["ordem"] = self.ordem
        salvar_config(cfg)
        self.hello()

    # ---------- monitores ----------
    def atualizar_monitores(self):
        """Lê os monitores. Devolve True se a área mudou desde a última leitura."""
        mons = monitores()
        x0 = min(m[0][0] for m in mons)
        y0 = min(m[0][1] for m in mons)
        x1 = max(m[0][2] for m in mons)
        y1 = max(m[0][3] for m in mons)
        telas = sorted(({"x0": b[0] - x0, "x1": b[2] - x0, "teto": b[1] - y0, "fundo": b[3] - y0,
                         "chao": u[3] - y0, "principal": p} for b, u, p in mons), key=lambda t: t["x0"])
        antes = (tuple(ORIGEM), getattr(self, "sw", None), getattr(self, "sh", None), getattr(self, "telas", None))
        ORIGEM[:] = [x0, y0]
        self.sw, self.sh = x1 - x0, y1 - y0
        self.telas = telas
        self.prim = next((t for t in telas if t["principal"]), telas[0])
        return antes != (tuple(ORIGEM), self.sw, self.sh, telas)

    def geometria(self):
        return f"{self.sw}x{self.sh}+{ORIGEM[0]}+{ORIGEM[1]}"

    def tela_em(self, x):
        """O monitor na posição x (se houver dois um em cima do outro, o de baixo)."""
        melhor = None
        for t in self.telas:
            if t["x0"] <= x < t["x1"] and (melhor is None or t["chao"] > melhor["chao"]):
                melhor = t
        if melhor:
            return melhor
        return min(self.telas, key=lambda t: min(abs(x - t["x0"]), abs(x - t["x1"])))

    def chao_em(self, x):
        return self.tela_em(x)["chao"]

    @property
    def ground(self):
        """Chão (topo da barra de tarefas) do monitor onde o bichinho está."""
        return self.chao_em(self.x + W * self.S / 2)

    def topo_principal(self):
        p = self.prim
        return (p["x0"] + p["x1"]) / 2, p["teto"]

    def casa_pos(self):
        s = self.S / 4
        w, h = 34 * s, 30 * s
        x = self.prim["x1"] - w - 18
        y = self.prim["chao"] - h - 2
        return x, y, w, h

    def hit_casa(self, p):
        x, y, w, h = self.casa_pos()
        return x - 4 <= p[0] <= x + w + 4 and y - 4 <= p[1] <= y + h + 4

    # ---------- helpers ----------
    @property
    def gy(self):
        return self.ground - H * self.S

    @property
    def on_ground(self):
        return self.y >= self.gy - 0.5

    @property
    def cx(self):
        return self.x + W * self.S / 2

    def pose_reset(self):
        self.walking = False
        self.sit = False
        self.eyes = "normal"
        self.arm = "down"
        self.acc = set()
        self.yoff = 0.0
        self.hidden = False
        self.aim = None
        self.laser = None
        self.ufo = None
        self.beam = False
        self.flying = False
        self.sleeping = False
        self.visit_destino = None
        self.carro = False

    def parar_giro(self):
        self.ang = self.omega = 0.0
        self.rolando = False
        if getattr(self, "paraquedas", False):
            self.paraquedas = False
            self.pq_open = 0.0

    def abrir_paraquedas(self):
        self.paraquedas = True
        self.pq_open = 0.0
        self.pq_t = 0.0
        self.say(random.choice(["Paraquedas!", "Ainda bem que eu trouxe isso!", "Que vista linda daqui!",
                                "Wiiii... devagarinho.", "Geronimooo!"]))

    def fechar_paraquedas(self):
        self.paraquedas = False
        cx = self.x + W * self.S / 2
        topo_pet = self.y + apc.topo(self.ap) * self.S
        self.add(CanopyFall(cx, topo_pet - 5 * self.S, 26 * self.S, 8 * self.S, self.ground,
                            self.ap["cor_chapeu"], self.facing))
        self.pq_open = 0.0
        if random.random() < 0.6:
            self.say(random.choice(["Pouso perfeito!", "Aterrissei com estilo.", "Nota 10 dos jurados!"]))

    def ficar_tonto(self):
        if self.script or self.dragging:
            return
        self.run(self.sc_tonto())

    def sc_tonto(self):
        if random.random() < 0.7:
            self.say(random.choice(["Uou... tô tonto!", "O mundo tá girando...", "De novo! De novo!",
                                    "Rolei bonito, né?"]))
        self.eyes = "closed"
        for i in range(6):
            x, y = self.pt(rnd(2, 14), apc.topo(self.ap) - 0.5)
            self.add(FloatText(x, y, random.choice(["★", "✦", "★"]), color=random.choice(["#FFD93D", "#FFB300"]),
                               size=random.randint(9, 12), vy=-18, life=0.9, bold=False))
            self.facing *= -1
            yield from self.wait(0.22)
        self.eyes = "normal"
        yield from self.wait(0.6)

    def run(self, gen):
        self.pose_reset()
        self.script = gen

    def add(self, e):
        self.pending.append(e)

    def say(self, text, dur=None):
        if self.muted.get() or not text or not self.present or self.esconde or self.oculto:
            return
        self.bubble = (text, time.monotonic() + (dur or 2.6 + len(text) * 0.05))

    @property
    def nome(self):
        return self.ap["nome"]

    def pt(self, cx, cy, body=True):
        S = self.S
        px = self.x + (cx if self.facing == 1 else W - cx) * S
        py = self.y + self.yoff + cy * S + (apc.SIT_DY * S if body and self.sit else 0)
        return px, py

    def hit(self, p, margin=6):
        x, y = p
        if self.clip_chao and y > self.ground:
            return False
        top = self.y + self.yoff + apc.topo(self.ap) * self.S - margin
        return (self.x - margin <= x <= self.x + W * self.S + margin
                and top <= y <= self.y + self.yoff + H * self.S + margin)

    def wait(self, t):
        end = time.monotonic() + t
        while time.monotonic() < end:
            yield

    def walk_to(self, tx, speed=60):
        tx = max(0, min(self.sw - W * self.S, tx))
        self.facing = 1 if tx > self.x else -1
        self.walking = True
        while abs(self.x - tx) > 1:
            step = min(speed * self.dt, abs(tx - self.x))
            self.x += self.facing * step
            yield
        self.walking = False

    def wait_ground(self):
        while not self.on_ground:
            yield

    def puff(self, x, y, n=16):
        for _ in range(n):
            a = rnd(0, math.tau)
            sp = rnd(30, 140)
            self.add(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp - 20, rnd(0.4, 0.8),
                              random.choice(FUMACA), size=self.S * rnd(1.5, 3), oval=True))

    def explode(self, x, y, size=1.0):
        S = self.S
        self.add(Flash(x, y, 5 * S * size))
        for _ in range(int(24 * size)):
            a = rnd(0, math.tau)
            sp = rnd(60, 260) * size
            self.add(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp - 90, rnd(0.35, 0.9),
                              random.choice(FOGO), size=S * rnd(0.8, 1.7), grav=420))
        for _ in range(int(7 * size)):
            self.add(Particle(x + rnd(-10, 10), y + rnd(-10, 10), rnd(-30, 30), rnd(-60, -20),
                              rnd(0.6, 1.1), random.choice(FUMACA), size=S * rnd(2, 3.5), oval=True))
        self.add(FloatText(x, y - 14, random.choice(BOOMS), color="#FF3B1F",
                           size=int(11 * min(size, 1.4)), vy=-70, life=0.9, shadow=True))

    def saudacao(self):
        h = datetime.datetime.now().hour
        if h < 12:
            return f"Bom dia! Eu sou o {self.nome}. Vou ficar por aqui."
        if h < 18:
            return f"Boa tarde! {self.nome} na área!"
        return f"Boa noite! Trabalhando até tarde? {self.nome} te faz companhia."

    # ---------- entrada do mouse ----------
    def bind(self):
        self.cv.bind("<ButtonPress-1>", self.on_press)
        self.cv.bind("<B1-Motion>", self.on_motion)
        self.cv.bind("<ButtonRelease-1>", self.on_release)
        self.cv.bind("<Double-Button-1>", self.on_double)
        self.cv.bind("<ButtonPress-3>", self.on_menu)

    def on_press(self, e):
        p = cursor_pos()
        for b in self.bolas:  # clique na bola = chute
            if math.hypot(p[0] - b.x, p[1] - b.y) < b.r + 6:
                lado = 1 if b.x >= p[0] else -1
                self.chutar(b, lado)
                return
        if self.present and self.esconde and self.hit(p):
            self.achar()
            return
        if not (self.present and not self.hidden and self.hit(p)):
            # visitas (o bichinho daqui fica por cima, então ele tem prioridade)
            for v in reversed(list(self.visitantes.values())):
                if v.hit(p):
                    if v.esconde:
                        self.achar_visitante(v)
                        return
                    self.v_press = v
                    self.v_press_pos = p
                    self.v_grab = (p[0] - v.x, p[1] - v.y)
                    self.v_hist.clear()
                    return
        if not self.present:
            self.casa_press = self.hit_casa(p)
            return
        if not self.hit(p):
            return
        self.pressing = True
        self.press_pos = p
        self.grab_off = (p[0] - self.x, p[1] - self.y)
        self.drag_hist.clear()

    def on_motion(self, e):
        v = self.v_press
        if v:
            p = cursor_pos()
            if not v.dragging and math.hypot(p[0] - self.v_press_pos[0], p[1] - self.v_press_pos[1]) > 6:
                v.dragging = True
                v.ocupado = False
                v.script = None
                v.pose_reset()
                v.ang = 0.0
                if random.random() < 0.6:
                    v.say(random.choice(PEGOU))
            if v.dragging:
                v.x = p[0] - self.v_grab[0]
                v.y = p[1] - self.v_grab[1]
                self.v_hist.append((time.monotonic(), p[0], p[1]))
            return
        if not self.pressing:
            return
        p = cursor_pos()
        if not self.dragging and math.hypot(p[0] - self.press_pos[0], p[1] - self.press_pos[1]) > 6:
            self.dragging = True
            self.script = None
            self.pose_reset()
            self.parar_giro()
            self.eyes = "big"
            if random.random() < 0.6:
                self.say(random.choice(PEGOU))
        if self.dragging:
            self.x = p[0] - self.grab_off[0]
            self.y = p[1] - self.grab_off[1]
            self.drag_hist.append((time.monotonic(), p[0], p[1]))

    def on_release(self, e):
        v, self.v_press = self.v_press, None
        if v:
            if v.dragging:
                v.dragging = False
                if len(self.v_hist) >= 2:
                    t0, x0, y0 = self.v_hist[0]
                    t1, x1, y1 = self.v_hist[-1]
                    dt = max(1e-3, t1 - t0)
                    v.vx = max(-1600, min(1600, (x1 - x0) / dt))
                    v.vy = max(-1600, min(1600, (y1 - y0) / dt))
                if v.y < v.gy and abs(v.vy) < 1:
                    v.vy = 1.0  # solta no ar: cai
            elif self.visitantes.get(v.dono) is v and not v.ocupado and not v.saindo:
                v.say(random.choice(CLIQUE_VISITA))
                if v.on_ground and not v.script:
                    v.vy = -330
            return
        if self.casa_press:
            self.casa_press = False
            if self.hit_casa(cursor_pos()):
                self.chamar()
            return
        if self.dragging:
            self.dragging = False
            self.eyes = "normal"
            if len(self.drag_hist) >= 2:
                t0, x0, y0 = self.drag_hist[0]
                t1, x1, y1 = self.drag_hist[-1]
                dt = max(1e-3, t1 - t0)
                self.vx = max(-1600, min(1600, (x1 - x0) / dt))
                self.vy = max(-1600, min(1600, (y1 - y0) / dt))
            self.landed_hard_said = False
            self.air_top = self.y
        elif self.pressing:
            self.on_click()
        self.pressing = False

    def on_click(self):
        now = time.monotonic()
        self.clicks.append(now)
        while self.clicks and now - self.clicks[0] > 2.5:
            self.clicks.popleft()
        if len(self.clicks) >= 4:
            self.clicks.clear()
            self.say("PARA DE ME CUTUCAR!")
            self.run(self.sc_bazooka(alvo_mouse=True, falou=True))
            return
        self.say(random.choice(CLIQUE))
        if self.on_ground and not self.script:
            self.vy = -330

    def on_double(self, e):
        p = cursor_pos()
        if not (self.present and self.hit(p)):
            for v in self.visitantes.values():
                if v.hit(p):
                    self.carinho(v)
                    return
        if not self.present or not self.hit(p):
            return
        self.pressing = False
        if random.random() < 0.5:
            self.say("Pediu? Levou!")
            self.run(self.sc_bazooka(alvo_mouse=True, falou=True))
        else:
            self.crazy()

    def on_menu(self, e):
        p = cursor_pos()
        if not (self.present and self.hit(p)):
            for v in self.visitantes.values():
                if v.hit(p) and not v.esconde:
                    m = self.menu_visitante(self.root, v)
                    m.insert_command(0, label=f"{v.nome} - visita do PC do {v.dono_nome}", state="disabled")
                    m.insert_separator(1)
                    user32.SetForegroundWindow(self.hwnd)
                    try:
                        m.tk_popup(*cursor_tela())
                    finally:
                        m.grab_release()
                    return
        if self.present and self.hit(p):
            pass
        elif not self.present and self.hit_casa(p):
            pass
        else:
            return
        self.popup_menu()

    def menu_acoes(self, pai):
        r = tk.Menu(pai, tearoff=0)
        for rot, fn in (("Pular", self.sc_pular), ("Dancinha", self.sc_dancinha), ("Girar", self.sc_girar),
                        ("Sentar um pouco", self.sc_sentar), ("Tirar um cochilo", self.sc_dormir),
                        ("Dar uma volta de carrinho", self.sc_carrinho),
                        ("Pular de paraquedas", self.sc_pular_alto)):
            r.add_command(label=rot, command=lambda f=fn: self.run(f()))
        r.add_separator()
        r.add_command(label="Fala alguma coisa", command=lambda: self.say(random.choice(PENSAMENTOS)))
        return r

    def menu_loucuras(self, pai):
        r = tk.Menu(pai, tearoff=0)
        for rot, fn in (("Bazuca!", lambda: self.sc_bazooka()),
                        ("Bazuca no mouse", lambda: self.sc_bazooka(alvo_mouse=True)),
                        ("Olhos laser", self.sc_laser), ("Jetpack", self.sc_jetpack), ("Festa", self.sc_festa),
                        ("OVNI", self.sc_ovni), ("Meteoro", self.sc_meteoro), ("Ninja", self.sc_ninja)):
            r.add_command(label=rot, command=lambda f=fn: self.run(f()))
        r.add_separator()
        r.add_command(label="Uma aleatória!", command=self.crazy)
        return r

    def popup_menu(self):
        m = tk.Menu(self.root, tearoff=0)
        # cabeçalho: quem é e onde está
        if self.gamer:
            estado = "modo gamer"
        elif self.oculto:
            mins = self.minutos_oculto()
            estado = f"escondido (volta em {mins} min)" if mins else "escondido"
        elif self.present:
            estado = "dançando" if self.musica else ("paradinho" if self.parado.get() else "em casa")
        else:
            estado = f"passeando no PC do {self.onde_esta()}" if self.onde_esta() else "viajando..."
        m.add_command(label=f"🐾  {self.nome} — {estado}", state="disabled")
        m.add_separator()

        # 1) o que ele faz agora
        if self.oculto:
            m.add_command(label=f"Aparecer agora", command=self.aparecer)
        elif self.present:
            m.add_cascade(label="Fazer algo", menu=self.menu_acoes(m))
            m.add_cascade(label="Loucuras", menu=self.menu_loucuras(m))
        else:
            m.add_command(label=f"Chamar o {self.nome} de volta", command=self.chamar)
        m.add_separator()

        # 2) com os amigos
        m.add_cascade(label=f"Visitas ({len(self.visitantes)})" if self.visitantes else "Visitas",
                      menu=self.menu_visitas(m))
        m.add_cascade(label="Brincadeiras em rede", menu=self.menu_brincadeiras(m))
        if self.net and self.vivos():
            m.add_command(label=f"Mapa da rede ({len(self.vivos()) + 1} PCs)...", command=lambda: self.abrir_painel("rede"))
        if self.jira_ligado():
            m.add_cascade(label="Jira - minhas tarefas", menu=self.menu_jira(m))
        m.add_separator()

        # 3) liga/desliga rápido
        yt = self.youtube()
        if yt and yt.tocando():
            m.add_cascade(label="▶ Música do YouTube", menu=self.menu_youtube(m, yt))
        elif yt:
            m.add_command(label="▶ Tocar música do YouTube...", command=self.pedir_youtube)
        if self.musica:
            m.add_command(label="Parar de dançar", command=lambda: self.musica_dancar(False))
        if not self.oculto:
            m.add_cascade(label="Sumir por um tempo", menu=self.menu_sumir(m))
        m.add_checkbutton(label="Ficar paradinho", variable=self.parado)
        m.add_checkbutton(label="Modo silencioso", variable=self.muted)
        m.add_separator()

        # 4) o resto fica na Central (plugins, notificações, rede, privacidade, sistema)
        nao_lidas = self.companion.notificacoes.nao_lidas() if self.companion else 0
        if nao_lidas:
            m.add_command(label=f"Notificações ({nao_lidas} novas)...", command=lambda: self.abrir_painel("notificacoes"))
        m.add_command(label="Abrir a central...", command=self.abrir_painel)
        m.add_command(label="Editar aparência...", command=self.abrir_editor)
        m.add_separator()
        m.add_command(label="Sair", command=self.sair)
        p = cursor_pos()
        user32.SetForegroundWindow(self.hwnd)  # pro menu fechar ao clicar fora (vindo da bandeja)
        try:
            m.tk_popup(*cursor_tela())
        finally:
            m.grab_release()

    # ================= OPÇÕES =================
    def iniciar_opcoes(self):
        cfg = carregar_config()
        o = cfg.get("opcoes") if isinstance(cfg.get("opcoes"), dict) else {}
        antigos = {"parado": cfg.get("parado"), "visitas": cfg.get("visitas")}  # versões anteriores
        self.op = {}
        for k, padrao in OPCOES_PADRAO.items():
            v = o.get(k, antigos.get(k))
            self.op[k] = tk.BooleanVar(value=bool(padrao if v is None else v))
        freq = o.get("frequencia")
        self.op["frequencia"] = tk.StringVar(value=freq if freq in FREQUENCIAS else "normal")
        # nomes antigos usados pelo resto do código
        self.parado = self.op["parado"]
        self.muted = self.op["silencioso"]
        self.visitas_ok = self.op["visitas"]
        self._carregando_op = True
        for k, var in self.op.items():
            var.trace_add("write", lambda *_, chave=k: self.mudou_opcao(chave))
        self._carregando_op = False

    def opc(self, k):
        return self.op[k].get()

    def mudou_opcao(self, k):
        if self._carregando_op:
            return
        cfg = carregar_config()
        cfg["opcoes"] = {kk: v.get() for kk, v in self.op.items()}
        cfg.pop("parado", None)
        cfg.pop("visitas", None)
        salvar_config(cfg)
        if k == "parado":
            self.mudou_parado()
        elif k == "visitas":
            self.hello()
        elif k == "silencioso" and self.muted.get():
            self.bubble = None
        elif k == "frequencia":
            self.next_crazy = time.monotonic() + rnd(LOUCURA_MIN, LOUCURA_MAX) * FREQUENCIAS[self.opc("frequencia")]
        self.atualizar_dica()

    # ---------- sumir por um tempo ----------
    @property
    def oculto(self):
        return time.monotonic() < self.oculto_ate or bool(self.gamer)

    def sumir(self, minutos=None):
        """Some da tela por alguns minutos (None = até chamar de volta)."""
        if self.present:
            self.puff(self.cx, self.y + H * self.S / 2, 22)
        for v in list(self.visitantes.values()):  # visitas voltam pra casa na hora
            v.saindo = True
            self.visitante_saiu(v, self.lado_para(v.dono) if v.dono in self.vivos() else 1)
        self.oculto_ate = time.monotonic() + (minutos * 60 if minutos else 10 ** 9)
        self.bubble = None
        self.fullscreen = True
        self.atualizar_dica()
        self.hello()

    def aparecer(self, fala=None):
        self.oculto_ate = 0.0
        self.gamer = None
        self.fullscreen = False
        self.atualizar_dica()
        self.hello()
        if self.present:
            self.parar_giro()
            self.script = None
            self.pose_reset()
            self.x = rnd(self.sw * 0.2, self.sw * 0.8)
            self.y = -H * self.S * 2
            self.vx = self.vy = 0.0
            self.landed_hard_said = True
            self.say(fala or random.choice(["Voltei! Sentiu saudade?", "Tcharam! Apareci!", "Cheguei de novo!"]))

    def minutos_oculto(self):
        if self.gamer and time.monotonic() >= self.oculto_ate:
            return None
        resta = self.oculto_ate - time.monotonic()
        return None if resta > 10 ** 8 else max(1, int(resta / 60 + 0.99))

    # ---------- música do YouTube (plugin companion/servicos/youtube_musica.py) ----------
    def youtube(self):
        """O plugin do YouTube, se estiver ligado na Central (senão None)."""
        c = self.companion
        if not c or not c.config.deve_rodar("youtube_musica"):
            return None
        return c.plugins.instancias.get("youtube_musica")

    def pedir_youtube(self):
        self.pedir_texto("Música do YouTube", f"Qual música o {self.nome} coloca pra tocar?",
                         lambda t: self.tocar_youtube(t), botao="Tocar", limite=100)

    def tocar_youtube(self, termo):
        yt = self.youtube()
        if yt:
            yt.pedir("tocar", termo)

    def menu_youtube(self, pai, yt):
        r = tk.Menu(pai, tearoff=0)
        info = yt.info
        titulo = info.get("titulo") or "carregando..."
        r.add_command(label=f"♪ {titulo[:45]}{'…' if len(titulo) > 45 else ''}", state="disabled")
        r.add_separator()
        if info.get("estado") == "pausado":
            r.add_command(label="Continuar", command=lambda: yt.pedir("continuar"))
        else:
            r.add_command(label="Pausar", command=lambda: yt.pedir("pausar"))
        r.add_command(label="Próxima música", command=lambda: yt.pedir("proxima"))
        r.add_command(label="Tocar outra música...", command=self.pedir_youtube)
        r.add_separator()
        r.add_command(label="Parar a música", command=lambda: yt.pedir("parar"))
        return r

    def menu_sumir(self, pai):
        r = tk.Menu(pai, tearoff=0)
        for rot, mins in (("5 minutos", 5), ("15 minutos", 15), ("30 minutos", 30), ("1 hora", 60),
                          ("2 horas", 120), ("Até eu chamar", None)):
            r.add_command(label=rot, command=lambda m=mins: self.sumir(m))
        return r

    # ---------- iniciar com o Windows ----------
    @staticmethod
    def atalho_inicializar():
        pasta = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs",
                             "Startup")
        return os.path.join(pasta, "Bichinho de tela.lnk")

    def inicia_com_windows(self):
        return os.path.exists(self.atalho_inicializar())

    def definir_inicio_windows(self, ligar):
        lnk = self.atalho_inicializar()
        if not ligar:
            try:
                os.remove(lnk)
            except OSError:
                pass
            return True
        exe = sys.executable
        if exe.lower().endswith("python.exe"):
            exe = exe[:-len("python.exe")] + "pythonw.exe"
        script = os.path.join(AQUI, "ajudante.pyw")
        ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:BITU_LNK);"
              "$s.TargetPath=$env:BITU_EXE;$s.Arguments='\"'+$env:BITU_SCRIPT+'\"';"
              "$s.WorkingDirectory=$env:BITU_DIR;$s.IconLocation=$env:BITU_ICO;$s.Save()")
        env = dict(os.environ, BITU_LNK=lnk, BITU_EXE=exe, BITU_SCRIPT=script, BITU_DIR=AQUI,
                   BITU_ICO=ICONE_ARQ if os.path.exists(ICONE_ARQ) else exe)
        try:
            subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], env=env,
                           timeout=20, creationflags=0x08000000, check=False)
        except (OSError, subprocess.SubprocessError):
            return False
        return os.path.exists(lnk)

    def mudou_parado(self):
        if self.parado.get() and self.present:
            if self.script and not self.flying and not self.rolando:
                self.script = None
                self.pose_reset()
            self.say(random.choice(["Tá bom, fico quietinho aqui.", "Modo estátua ativado!", "Paradinho. Prometo."]))
        elif self.present:
            self.say(random.choice(["Ebaaa, liberdade!", "Posso andar de novo!"]))

    # ================= COMPANION (plugins e integrações) =================
    def iniciar_companion(self):
        if companion is None:
            log_erro("integrações não carregaram:\n" + _ERRO_COMPANION)
            return
        try:
            self.companion = companion.Companion(self, carregar_config, salvar_config, AQUI, log=log_erro,
                                                 bipe=lambda prio: user32.MessageBeep(0x30 if prio <= 1 else 0x40))
        except Exception:
            self.companion = None
            log_erro("integrações não iniciaram:\n" + traceback.format_exc())

    def jira_ligado(self):
        return not self.companion or self.companion.config.plugin_ativo("jira") and self.companion.config.g("ligado")

    def ocioso_seg(self):
        return last_input()[1]

    def aviso_companion(self, texto, prioridade=3, duracao=7.0, animar=True):
        """Aviso vindo de uma integração. Modo silencioso: só os críticos. Escondido: só no histórico."""
        if self.oculto or (self.muted.get() and prioridade > 1):
            return
        if self.present and not self.esconde and not self.hidden:
            self.bubble = (texto, time.monotonic() + max(3.0, duracao), 330 if len(texto) > 40 else 240)
            if animar and prioridade <= 2 and self.on_ground and self.vy == 0 and not self.dragging:
                self.vy = -380 if prioridade == 1 else -260
        else:
            self.add(Toast(self, texto, life=max(3.0, duracao)))

    CALMOS = {"sc_andar", "sc_parado", "sc_sentar", "sc_olhar", "sc_pensar", "sc_perseguir", "walk_to", "sc_dormir"}

    def musica_dancar(self, ligar, intensidade="normal", estilo="variado", so_ativo=False, legenda=None):
        if not ligar:
            self.musica = None
            return
        novo = self.musica is None
        self.musica = {"intensidade": intensidade, "estilo": estilo, "so_ativo": so_ativo}
        if legenda and self.present and not self.oculto and not self.esconde:
            self.say(legenda, 3.5)
        # se ele só estava andando à toa, começa a dançar já
        nome = getattr(self.script, "__name__", "") if self.script else ""
        if novo and nome in self.CALMOS and self.on_ground and not self.dragging and self.pode_dancar():
            self.script = None
            self.pose_reset()

    def pode_dancar(self):
        if not self.musica or not self.present or self.oculto or self.esconde or self.dragging:
            return False
        return not (self.musica.get("so_ativo") and last_input()[1] > 60)

    def sc_dancar_musica(self):
        """Dança enquanto a música toca (detecção de estado, sem sincronizar com o áudio)."""
        estilos = ["pulinhos", "bracinhos", "giro"]
        t, fim, passo = 0.0, rnd(18, 28), 0
        while t < fim and self.pode_dancar():
            m = self.musica or {}  # lido a cada quadro: mudar intensidade/estilo vale na hora
            k = {"suave": 0.6, "normal": 1.0, "animada": 1.45}.get(m.get("intensidade"), 1.0)
            estilo = m.get("estilo", "variado")
            atual = estilo if estilo in estilos else estilos[int(t / 4) % 3]
            t += self.dt
            if atual == "pulinhos":
                self.yoff = -abs(math.sin(t * 7 * k)) * self.S * 1.6 * k
                self.arm = "up" if math.sin(t * 7 * k) > 0.6 else "down"
            elif atual == "bracinhos":
                fase = int(t * 3.2 * k)
                self.arm = "up" if fase % 2 else "down"
                self.facing = 1 if (fase // 2) % 2 else -1
                self.yoff = -abs(math.sin(t * 6.4 * k)) * self.S * 0.6
            else:  # giro
                fase = int(t * 4 * k)
                self.facing = 1 if fase % 2 else -1
                self.yoff = -abs(math.sin(t * 8 * k)) * self.S * 0.9
                self.arm = "up" if fase % 4 == 0 else "down"
            self.eyes = "happy"
            if int(t * 1.6 * k) != passo:
                passo = int(t * 1.6 * k)
                x, y = self.pt(rnd(2, 14), apc.topo(self.ap) - 1)
                self.add(FloatText(x, y, random.choice(["♪", "♫", "♬"]), color=random.choice(CONFETE), size=13,
                                   vy=-32, life=1.1, bold=False))
            yield
        self.yoff = 0.0
        self.arm = "down"
        self.eyes = "normal"

    def modo_gamer(self, ligar, motivo=""):
        if ligar:
            if self.gamer:
                self.gamer = motivo or self.gamer
                return
            if self.present and not self.oculto:
                self.puff(self.cx, self.y + H * self.S / 2, 18)
            for v in list(self.visitantes.values()):  # visitas voltam pra casa
                v.saindo = True
                self.visitante_saiu(v, self.lado_para(v.dono) if v.dono in self.vivos() else 1)
            self.gamer = motivo or "jogo"
            self.bubble = None
            self.fullscreen = True
            self.atualizar_dica()
            self.hello()
        elif self.gamer:
            self.gamer = None
            if time.monotonic() < self.oculto_ate:  # também estava escondido por tempo: continua
                return
            self.aparecer(random.choice(["GG! Ganhou?", "Acabou a partida? Voltei!", "E aí, venceu?"]))

    def comemorar(self):
        if self.present and not self.oculto and not self.script:
            self.run(self.sc_dancinha())

    def jira_desconectar_tudo(self):
        """Usado na Central (Privacidade): apaga o token do Jira e a configuração dele."""
        try:
            jb.apagar_token()
        except Exception:
            pass
        self.salvou_jira(None)

    # ================= JIRA =================
    def jira_iniciar(self):
        cfg = carregar_config()
        self.jira = jb.Gerente(cfg.get("jira"))
        self.jira_lemb = tk.BooleanVar(value=self.jira.lembretes)
        self.jira_cfg_win = None
        self.quadro = None
        self.jira_pedido = None          # função que monta a resposta de um pedido feito no menu
        self.jira_fila = []              # novidades esperando a vez de serem faladas
        self.jira_dia = cfg.get("jira_resumo_dia")
        self.jira_erro_avisado = False
        self.jira_prox_lembrete = time.monotonic() + rnd(10, 20) * 60
        self.prancheta_ate = 0.0

    def falar_jira(self, texto, auto=False):
        """Fala sobre o Jira: no balão se ele estiver aqui, senão num avisinho no canto."""
        if not texto:
            return False
        if auto and (self.muted.get() or self.fullscreen):
            return False
        dur = min(18.0, 4.0 + len(texto) * 0.06)
        if self.present and not self.esconde and not self.hidden:
            self.bubble = (texto, time.monotonic() + dur, 330)
            self.prancheta_ate = time.monotonic() + dur
        else:
            self.add(Toast(self, texto, life=dur))
        return True

    def pedir_jira(self, fn):
        j = self.jira
        fresco = j.atualizado and (datetime.datetime.now() - j.atualizado).total_seconds() < 600
        if j.tarefas is not None and fresco and not j.erro:
            self.falar_jira(fn(j.tarefas))
            return
        self.jira_pedido = fn
        j.buscar("pedido")
        if self.present and not self.esconde:
            self.bubble = ("Deixa eu ver no Jira...", time.monotonic() + 20)
            self.prancheta_ate = time.monotonic() + 20
        else:
            self.add(Toast(self, "Consultando o Jira...", life=3))

    def jira_tick(self, now):
        for tipo, motivo, a, b in self.jira.tick():
            if self.quadro:
                try:
                    self.quadro.preencher()
                except tk.TclError:
                    self.quadro = None
            if tipo == "erro":
                if self.jira_pedido:
                    self.jira_pedido = None
                    self.falar_jira("Não consegui ler o Jira:\n" + a)
                elif not self.jira_erro_avisado:
                    self.jira_erro_avisado = True
                    self.falar_jira("Não consegui ler o Jira:\n" + a, auto=True)
                continue
            self.jira_erro_avisado = False
            antigas, tarefas = a, b
            hoje = datetime.date.today().isoformat()
            if self.jira_pedido:
                fn, self.jira_pedido = self.jira_pedido, None
                self.falar_jira(fn(tarefas))
                self.jira_dia = hoje
            elif self.jira_dia != hoje:
                # resumo do dia: espera o bichinho estar à vontade (ou vira avisinho se ele estiver longe)
                self.jira_dia = hoje
                self.jira_resumo_pend = (jb.resumo_dia(tarefas), now + 15)
                cfg = carregar_config()
                cfg["jira_resumo_dia"] = hoje
                salvar_config(cfg)
            else:
                self.jira_fila += jb.novidades(antigas, tarefas)
        pend = getattr(self, "jira_resumo_pend", None)
        if pend:
            livre = self.present and not self.script and self.on_ground and not self.bubble and not self.esconde
            if livre or (not self.present and now > pend[1]) or now > pend[1] + 60:
                self.jira_resumo_pend = None
                self.falar_jira(pend[0], auto=True)
        # novidades esperando a vez
        if self.jira_fila and not self.bubble and not self.script:
            self.falar_jira(self.jira_fila.pop(0), auto=True)
        # lembretes de vez em quando
        if self.jira.lembretes and self.jira.tarefas and now > self.jira_prox_lembrete:
            if (self.present and not self.script and not self.bubble and not self.esconde
                    and not self.sleeping and self.on_ground):
                self.jira_prox_lembrete = now + rnd(25, 50) * 60
                self.falar_jira(jb.lembrete(self.jira.tarefas), auto=True)

    def menu_jira(self, pai):
        r = tk.Menu(pai, tearoff=0)
        if not self.jira.configurado:
            r.add_command(label="Conectar ao Jira...", command=self.abrir_config_jira)
            return r
        r.add_command(label="O que tenho pra hoje?", command=lambda: self.pedir_jira(jb.resumo_hoje))
        r.add_command(label="O que vence essa semana?", command=lambda: self.pedir_jira(jb.resumo_semana))
        r.add_command(label="Tem algo atrasado?", command=lambda: self.pedir_jira(jb.resumo_atrasadas))
        r.add_command(label="Resumo geral", command=lambda: self.pedir_jira(lambda t: jb.resumo_dia(t, False)))
        r.add_separator()
        r.add_command(label="Ver todas as tarefas...", command=self.abrir_quadro)
        r.add_command(label="Atualizar agora", command=lambda: self.jira.buscar("manual"))
        r.add_checkbutton(label="Lembrar de vez em quando", variable=self.jira_lemb, command=self.mudou_lembretes)
        r.add_separator()
        r.add_command(label=self.jira.status(), state="disabled")
        r.add_command(label="Configurar Jira...", command=self.abrir_config_jira)
        return r

    def mudou_lembretes(self):
        cfg = carregar_config()
        jc = cfg.get("jira") if isinstance(cfg.get("jira"), dict) else {}
        jc["lembretes"] = self.jira_lemb.get()
        cfg["jira"] = jc
        salvar_config(cfg)
        self.jira.lembretes = self.jira_lemb.get()

    def abrir_config_jira(self):
        if self.jira_cfg_win and self.jira_cfg_win.winfo_exists():
            self.jira_cfg_win.lift()
            return
        self.jira_cfg_win = jb.JanelaConfig(self.root, carregar_config().get("jira"), self.salvou_jira,
                                            icone=ICONE_ARQ if os.path.exists(ICONE_ARQ) else None)

    def salvou_jira(self, jc):
        cfg = carregar_config()
        if jc:
            cfg["jira"] = jc
        else:
            cfg.pop("jira", None)
        salvar_config(cfg)
        self.jira.configurar(jc or {})
        self.jira.tarefas, self.jira.nome, self.jira.erro, self.jira.atualizado = None, "", "", None
        self.jira_lemb.set(self.jira.lembretes)
        if jc:
            self.pedir_jira(jb.resumo_dia)
        else:
            self.falar_jira("Pronto, desconectei do Jira.")

    def abrir_quadro(self):
        if self.quadro and self.quadro.winfo_exists():
            self.quadro.lift()
            return
        self.quadro = jb.Quadro(self.root, self.jira, lambda: self.jira.buscar("manual"),
                                icone=ICONE_ARQ if os.path.exists(ICONE_ARQ) else None)
        if self.jira.tarefas is None:
            self.jira.buscar("manual")

    def draw_prancheta(self):
        cv, S = self.cv, self.S
        x0, y0 = self.pt(13.6 if self.facing == 1 else 2.4, 3.6)
        x1 = x0 + 3.6 * S * self.facing
        xa, xb = min(x0, x1), max(x0, x1)
        y1 = y0 + 4.6 * S
        cv.create_rectangle(xa, y0, xb, y1, fill="#A0703C", outline="#5D3A1A")
        cv.create_rectangle(xa + S * 0.4, y0 + S * 0.5, xb - S * 0.4, y1 - S * 0.3, fill="#FFFFFF", outline="")
        cv.create_rectangle((xa + xb) / 2 - S * 0.8, y0 - S * 0.3, (xa + xb) / 2 + S * 0.8, y0 + S * 0.5,
                            fill="#9E9E9E", outline="")
        for i in range(3):
            ly = y0 + S * (1.3 + i * 0.9)
            cv.create_line(xa + S * 0.8, ly, xb - S * 0.8, ly, fill="#5B4B8A")

    # ---------- bandeja e editor ----------
    def criar_bandeja(self):
        self.bandeja = None
        self.editor = None
        try:
            apc.gerar_ico(self.ap, ICONE_ARQ)
            self.bandeja = bandeja.Bandeja(ICONE_ARQ, self.dica_bandeja(),
                                           ao_clicar=self.abrir_painel, ao_menu=self.popup_menu)
        except Exception:
            dbg("bandeja falhou", traceback.format_exc())

    def dica_bandeja(self):
        if self.gamer:
            estado = "modo gamer"
        elif self.oculto:
            m = self.minutos_oculto()
            estado = f"escondido por mais {m} min" if m else "escondido"
        elif self.present:
            estado = "em casa"
        else:
            estado = f"passeando no PC do {self.onde_esta()}" if self.onde_esta() else "passeando"
        return f"{self.nome} ({estado})\nClique: central · Botão direito: menu"

    def atualizar_dica(self):
        if getattr(self, "bandeja", None):
            try:
                self.bandeja.atualizar(dica=self.dica_bandeja())
            except Exception:
                pass

    def abrir_painel(self, aba=None):
        if getattr(self, "painel", None) and self.painel.winfo_exists():
            self.painel.mostrar(aba)
            return
        self.painel = painel.Painel(self.root, self, icone=ICONE_ARQ if os.path.exists(ICONE_ARQ) else None,
                                    aba=aba)

    def atualizar_icone(self):
        try:
            apc.gerar_ico(self.ap, ICONE_ARQ)
            if self.bandeja:
                self.bandeja.atualizar(ICONE_ARQ, self.dica_bandeja())
        except Exception:
            dbg("ícone falhou", traceback.format_exc())

    def abrir_editor(self):
        if self.editor:
            self.editor.mostrar()
            return
        self.editor = editor.Editor(self.root, self.ap, self.escala, ao_mudar=self.aplicar_aparencia,
                                    ao_salvar=self.salvar_aparencia,
                                    ao_fechar=lambda: setattr(self, "editor", None),
                                    icone=ICONE_ARQ if os.path.exists(ICONE_ARQ) else None)

    def aplicar_aparencia(self, ap, escala=None):
        no_chao = self.on_ground
        self.ap = apc.validar(ap)
        if escala:
            self.escala = escala
            self.S = max(2, round(escala * self.dpi / 96))
            if no_chao:
                self.y = self.gy

    def salvar_aparencia(self, ap, escala, espalhar=True):
        self.aplicar_aparencia(ap, escala)
        cfg = carregar_config()
        cfg["aparencia"] = self.ap
        if escala:
            cfg["escala"] = self.escala
        salvar_config(cfg)
        self.atualizar_icone()
        if espalhar and self.net:
            msg = self.envelope("aparencia", ap=self.ap)
            for a in set(self.net.broadcasts) | set(self.net.manuais) | {p["addr"] for p in self.vivos().values()}:
                self.net.send(msg, a)
        if espalhar:
            self.say(random.choice(["Gostei do visual novo!", "Tô lindo, né?", "Visual renovado!",
                                    f"Agora eu sou o {self.nome}!"]))

    def menu_rede(self, pai):
        r = tk.Menu(pai, tearoff=0)
        if not self.net:
            r.add_command(label=f"Rede desligada (porta {PORTA} ocupada ou bloqueada)", state="disabled")
            return r
        anel = self.anel()
        if len(anel) < 2:
            r.add_command(label="Nenhum outro PC encontrado ainda", state="disabled")
        else:
            r.add_command(label="PCs, da esquerda pra direita:", state="disabled")
            for i, pid in enumerate(anel, 1):
                tag = " (você)" if pid == self.id else ""
                pn = self.nome if pid == self.id else self.peers[pid].get("pnome", "?")
                casa = (self.present if pid == self.id else self.peers[pid]["pet"])
                r.add_command(label=f"   {i}. {self.nome_de(pid)}{tag}  ({pn}{'' if casa else ' passeando'})",
                              state="disabled")
            r.add_separator()
            r.add_command(label="Mover meu PC pra esquerda", command=lambda: self.mover_posicao(-1))
            r.add_command(label="Mover meu PC pra direita", command=lambda: self.mover_posicao(1))
            if self.present:
                esq, dir_ = self.vizinhos()
                r.add_separator()
                for lado, v in ((-1, esq), (1, dir_)):
                    if v and not (lado == 1 and esq and v["id"] == esq["id"]):
                        r.add_command(label=f"Bazuca no PC do {v['nome']}",
                                      command=lambda l=lado: self.run(self.sc_bazuca_vizinho(l)))
        r.add_separator()
        r.add_command(label=f"Este PC: {self.nome_pc}  (porta UDP {PORTA})", state="disabled")
        return r

    def sair(self):
        self.say("Tchau!")
        if self.companion:
            try:
                self.companion.encerrar()
            except Exception:
                dbg("companion encerrar", traceback.format_exc())
        # visitas voltam pra casa antes de fechar
        for v in list(self.visitantes.values()):
            v.saindo = True
            self.visitante_saiu(v, self.lado_para(v.dono) if v.dono in self.vivos() else 1)
        if self.net:
            self.root.after(500, lambda: self.net.send(self.envelope("tchau"), ("255.255.255.255", PORTA)))
            for p in self.vivos().values():
                self.root.after(500, lambda a=p["addr"]: self.net.send(self.envelope("tchau"), a))
        if self.bandeja:
            self.bandeja.remover()
            self.bandeja = None
        self.root.after(900, self.root.destroy)

    # ---------- loop principal ----------
    def tick(self):
        now = time.monotonic()
        self.dt = min(0.1, now - self.last)
        self.last = now
        try:
            self.update(now)
            self.render(now)
        except Exception:
            with open(os.path.join(AQUI, "ajudante.log"), "a", encoding="utf-8") as f:
                f.write(datetime.datetime.now().isoformat() + "\n" + traceback.format_exc() + "\n")
            self.script = None
            self.pose_reset()
        self.root.after(max(1, int(1000 / FPS)), self.tick)
        if getattr(self, "bandeja", None):  # cliques no ícone da bandeja (anotados pelo Windows, executados aqui)
            try:
                self.bandeja.processar()
            except Exception:
                dbg("bandeja", traceback.format_exc())

    def update(self, now):
        dt = self.dt
        self.sense(now)
        self.net_tick(now)
        if self.jira_ligado():
            self.jira_tick(now)
        if self.companion:
            try:
                self.companion.bombear()
            except Exception:
                dbg("companion", traceback.format_exc())
        if self.oculto_ate or self.gamer:
            if not self.oculto:  # acabou o tempo
                self.aparecer()
            else:  # sumido (ou jogando): fica congelado e a tela deixa os cliques passarem
                self.fullscreen = True
                self.effects, self.pending = [], []
                self.set_clickthrough(True)
                return
        sozinho = not any(self.vizinhos_visita())

        # script atual
        if self.present and self.script and not self.dragging:
            try:
                next(self.script)
            except StopIteration:
                self.script = None
                self.pose_reset()

        # física
        if self.present and not self.dragging and not self.flying:
            R = H * self.S / 2
            maxx = self.sw - W * self.S
            # vy != 0 (e não só < 0): se ele parou a menos de 0,5 px do chão ainda descendo (ex.: de paraquedas),
            # o próximo passo completa a aterrissagem; antes ele ficava preso com vy > 0 e o cérebro não agia mais
            if not self.on_ground or self.vy != 0:
                self.air_top = min(self.air_top, self.y)
                if (not self.paraquedas and not self.carro and self.vy > 0
                        and self.gy - self.y > max(220, self.sh * 0.28)):
                    self.abrir_paraquedas()
                if self.paraquedas:
                    # desce devagar balançando
                    self.pq_t += dt
                    self.pq_open = min(1.0, self.pq_open + dt / 0.35)
                    if self.vy > 95:
                        self.vy += (95 - self.vy) * min(1.0, 5 * dt * self.pq_open)
                    else:
                        self.vy = min(95.0, self.vy + 1500 * dt)
                    self.vx += (math.sin(self.pq_t * 1.6) * 45 - self.vx) * min(1.0, 2 * dt)
                    self.ang *= max(0.0, 1 - 8 * dt)
                else:
                    self.vy += 1500 * dt
                    # caindo de alto ou arremessado: vai girando
                    if (self.y - self.air_top) > 110 or abs(self.vx) > 220:
                        w = self.vx / R if abs(self.vx) > 60 else self.facing * 9
                        self.omega = max(-14.0, min(14.0, w))
                        self.ang += self.omega * dt
                self.x += self.vx * dt
                self.y += self.vy * dt
                if sozinho and (self.x < 0 or self.x > maxx):
                    self.x = max(0, min(maxx, self.x))
                    self.vx *= -0.5
                teto = self.tela_em(self.cx)["teto"]
                if self.y < teto and self.vy < 0:  # bate no topo da tela e volta
                    self.y = teto
                    self.vy = -self.vy * 0.35
                    if abs(self.vy) > 250:
                        self.add(Particle(self.cx, teto + 2, rnd(-40, 40), rnd(10, 40), 0.4, "#FFFFFF",
                                          size=self.S, oval=True))
                if self.y >= self.gy:
                    self.y = self.gy
                    if self.paraquedas:
                        self.fechar_paraquedas()
                        self.vy = self.vx = 0.0
                        self.ang = 0.0
                    elif self.vy > 750:
                        self.vy = -self.vy * 0.3
                        self.vx *= 0.6
                        if not self.landed_hard_said:
                            self.landed_hard_said = True
                            self.say(random.choice(QUEDA))
                    else:
                        self.vy = 0
                        if abs(self.ang) > 0.01:  # chegou girando: sai rolando no chão
                            self.rolando = True
                            if abs(self.vx) < 120:
                                self.vx = math.copysign(220, self.omega or self.facing)
                        else:
                            self.vx = 0
                    self.air_top = self.y
            else:
                self.y = self.gy
                self.air_top = self.y
                if self.rolando:
                    if abs(self.vx) > 45:
                        self.x += self.vx * dt
                        self.ang += self.vx * dt / R
                        if sozinho and (self.x < 0 or self.x > maxx):
                            self.x = max(0, min(maxx, self.x))
                            self.vx *= -0.6
                        self.facing = 1 if self.vx > 0 else -1
                        self.vx -= math.copysign(420 * dt, self.vx)
                        if abs(self.vx) <= 45:
                            self.ultimo_lado = 1 if self.vx >= 0 else -1
                            self.vx = 0.0
                        if random.random() < 0.3:
                            self.add(Particle(self.cx, self.ground - 2, -self.vx * 0.2 + rnd(-20, 20),
                                              rnd(-50, -10), rnd(0.3, 0.5), "#D7CCC8", size=self.S * 1.2,
                                              oval=True))
                    else:
                        # termina a volta até ficar em pé
                        volta = 2 * math.pi
                        perto = round(self.ang / volta) * volta
                        if abs(self.ang - perto) < 0.7:
                            alvo = perto
                        else:
                            lado = getattr(self, "ultimo_lado", 1)
                            alvo = (math.ceil(self.ang / volta) if lado >= 0 else math.floor(self.ang / volta)) * volta
                        d = alvo - self.ang
                        if abs(d) < 0.06:
                            self.ang = 0.0
                            self.vx = 0.0
                            self.rolando = False
                            self.ficar_tonto()
                        else:
                            passo = math.copysign(min(abs(d), 6 * dt), d)
                            self.ang += passo
                            self.x += passo * R
        if self.present and not self.dragging:
            pw = W * self.S
            if sozinho:
                self.x = max(0, min(self.sw - pw, self.x))
            else:
                # passou da borda? vai pro PC vizinho (se ele aceitar visitas)
                esq, dir_ = self.vizinhos_visita()
                saindo_esq = self.vx < 0 or (self.vx == 0 and self.facing == -1)
                saindo_dir = self.vx > 0 or (self.vx == 0 and self.facing == 1)
                modo = "throw" if not self.on_ground or abs(self.vx) > 200 else "walk"
                if self.x < -pw * 0.55 and saindo_esq and esq:
                    self.enviar_pet(esq, -1, modo)
                elif self.x > self.sw - pw * 0.45 and saindo_dir and dir_:
                    self.enviar_pet(dir_, 1, modo)
                elif not esq and self.x < 0 and self.on_ground:
                    self.x = 0
                elif not dir_ and self.x > self.sw - pw and self.on_ground:
                    self.x = self.sw - pw

        # cérebro
        if (self.present and not self.script and not self.dragging and self.on_ground
                and self.vy == 0 and not self.rolando):
            if -2 <= self.x <= self.sw - W * self.S + 2:
                if self.musica and self.pode_dancar() and (self.parado.get() or last_input()[1] > 60 or random.random() < 0.85):
                    self.script = self.sc_dancar_musica()
                elif self.parado.get():
                    self.facing = 1 if cursor_pos()[0] > self.cx else -1  # só acompanha o mouse com o olhar
                else:
                    self.brain(now)
            else:  # ficou meio pra fora da tela: volta
                self.script = self.walk_to(self.sw / 2, 80)

        # efeitos
        keep = [e for e in self.effects if e.update(dt, self)]
        self.effects = (keep + self.pending)[-500:]
        self.pending = []
        self.update_bolas(dt)
        self.update_visitantes(dt, now)

        # piscar
        if now > self.next_blink:
            self.blink_until = now + 0.13
            self.next_blink = now + rnd(2, 6)

        # clique atravessa a janela, exceto em cima do bichinho
        cp = cursor_pos()
        if self.present:
            over = self.dragging or self.pressing or (not self.hidden and not self.fullscreen
                                                       and self.hit(cp))
        else:
            over = self.casa_press or (not self.fullscreen and self.hit_casa(cp))
        if not over and not self.fullscreen:
            over = any(math.hypot(cp[0] - b.x, cp[1] - b.y) < b.r + 6 for b in self.bolas)
        if not over and not self.fullscreen:
            over = self.v_press is not None or any(v.hit(cp) for v in self.visitantes.values())
        self.set_clickthrough(not over)

    def set_clickthrough(self, on):
        if on == self._clickthrough:
            return
        self._clickthrough = on
        st = user32.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
        st = (st | WS_EX_TRANSPARENT) if on else (st & ~WS_EX_TRANSPARENT)
        user32.SetWindowLongW(self.hwnd, GWL_EXSTYLE, st)

    # ---------- sensores ----------
    def sense(self, now):
        tick, idle = last_input()
        cur = cursor_pos()
        moved = cur != self.last_cur

        # digitação (só conta que houve input sem mexer o mouse; não lê teclas)
        if tick != self.last_tick and not moved:
            self.key_frames.append(now)
        self.last_tick = tick
        while self.key_frames and now - self.key_frames[0] > 10:
            self.key_frames.popleft()
        if len(self.key_frames) > 45 and now > self.typing_cd and self.opc("comentar_atividade"):
            self.typing_cd = now + 150
            self.key_frames.clear()
            self.say(random.choice(DIGITANDO))
            if random.random() < 0.25 and self.loucura_auto():
                self.run(random.choice([self.sc_jetpack, self.sc_festa])())

        # mouse chacoalhando
        self.cur_hist.append((now, cur[0], cur[1]))
        while self.cur_hist and now - self.cur_hist[0][0] > 0.7:
            self.cur_hist.popleft()
        if now > self.shake_cd and len(self.cur_hist) > 6 and self.opc("comentar_atividade"):
            pts = list(self.cur_hist)
            trocas, caminho, sinal = 0, 0.0, 0
            for (_, x0, y0), (_, x1, y1) in zip(pts, pts[1:]):
                dx = x1 - x0
                caminho += abs(dx) + abs(y1 - y0)
                if abs(dx) > 8:
                    s = 1 if dx > 0 else -1
                    if sinal and s != sinal:
                        trocas += 1
                    sinal = s
            if trocas >= 4 and caminho > 1400:
                self.shake_cd = now + 60
                if random.random() < 0.4 and self.loucura_auto():
                    self.say("ESSE MOUSE TÁ ME ENCARANDO!")
                    self.run(self.sc_bazooka(alvo_mouse=True, falou=True))
                else:
                    self.say(random.choice(CHACOALHA))
        self.last_cur = cur

        # dormir / acordar
        if (self.present and idle > TEMPO_PRA_DORMIR and not self.sleeping and not self.script
                and not self.dragging and self.on_ground and self.opc("dormir") and not self.parado.get()):
            # se tem alguém ativo do lado, às vezes vai visitar em vez de dormir
            esq, dir_ = self.vizinhos_visita() if self.opc("passear") else (None, None)
            ativos = [(l, v) for l, v in ((-1, esq), (1, dir_)) if v and v.get("idle", 999) < 60]
            if ativos and random.random() < 0.6:
                lado, v = random.choice(ativos)
                self.run(self.sc_visitar(lado, fala=f"Você sumiu... vou ver o que o {v['nome']} tá fazendo."))
            else:
                self.run(self.sc_dormir())

        # janela ativa
        if now > self.next_fg:
            self.next_fg = now + 0.5
            info = foreground_info(self.hwnd)
            if info:
                exe, title, full = info
                self.fullscreen = (self.opc("tela_cheia") and full) or self.oculto
                if exe != self.last_exe:
                    first = self.last_exe is None
                    self.last_exe = exe
                    if not first:
                        self.comentar_app(exe, title, now)

        # área de transferência (só percebe que mudou, não lê o conteúdo)
        seq = user32.GetClipboardSequenceNumber()
        if seq != self.clip_seq:
            self.clip_seq = seq
            if (now > self.clip_cd and random.random() < 0.2 and not self.sleeping
                    and self.opc("comentar_atividade")):
                self.clip_cd = now + 90
                self.say(random.choice(COPIOU))

        # horário e manutenção
        if now > self.next_misc:
            self.next_misc = now + 20
            if self.atualizar_monitores():  # ligou/desligou/mudou monitor ou a barra de tarefas
                self.root.geometry(self.geometria())
                self.cv.configure(width=self.sw, height=self.sh)
                self.x = max(0, min(self.sw - W * self.S, self.x))
            user32.SetWindowPos(self.hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_FLAGS)
            self.comentar_horario()
            self.atualizar_dica()

        # loucura aleatória (só no PC onde ele está)
        if not self.present:
            self.next_crazy = max(self.next_crazy, now + 30)
        elif now > self.next_crazy:
            if self.loucura_auto() and not self.script:
                self.next_crazy = now + rnd(LOUCURA_MIN, LOUCURA_MAX) * FREQUENCIAS[self.opc("frequencia")]
                self.crazy()
            else:
                self.next_crazy = now + 10

    def pode_loucura(self):
        return self.present and not (self.muted.get() or self.dragging or self.sleeping or self.fullscreen
                                     or self.esconde or self.parado.get() or self.oculto)

    def loucura_auto(self):
        """Loucura que acontece sozinha (não pedida pelo menu)."""
        return self.pode_loucura() and self.opc("loucuras")

    def comentar_app(self, exe, title, now):
        if now < self.comment_cd or self.sleeping or self.fullscreen or not self.opc("comentar_apps"):
            return
        texto = f"{exe} {title}".lower()
        for chaves, falas in APPS:
            if any(k in texto for k in chaves):
                if random.random() < 0.65:
                    self.comment_cd = now + COOLDOWN_COMENTARIO
                    self.say(random.choice(falas))
                    if exe == "excel.exe" and random.random() < 0.12 and self.loucura_auto():
                        self.run(self.sc_laser())
                return

    def comentar_horario(self):
        if not self.opc("comentar_horario"):
            return
        agora = datetime.datetime.now()
        hoje = agora.date().isoformat()
        hm = agora.hour * 60 + agora.minute

        def uma_vez(chave, cond, fala):
            k = hoje + chave
            if cond and k not in self.flags_dia:
                self.flags_dia.add(k)
                self.say(fala, 5)

        uma_vez("almoco", 11 * 60 + 50 <= hm < 13 * 60, "Hora do almoço! Vai comer, eu cuido da tela.")
        uma_vez("cafe", 15 * 60 + 30 <= hm < 16 * 60, "Cafezinho da tarde?")
        uma_vez("tchau", 17 * 60 + 30 <= hm < 18 * 60 + 30, "Tá quase na hora de ir embora, hein!")
        uma_vez("tarde", 19 * 60 <= hm < 23 * 60, "Ainda trabalhando? Vai descansar!")
        uma_vez("sextou", agora.weekday() == 4 and hm >= 14 * 60, "SEXTOU!")

    # ---------- cérebro ----------
    def brain(self, now):
        # tem recado pra entregar? isso vem primeiro
        if self.carga:
            para = self.carga.get("para")
            if para == self.id:
                self.script = self.sc_entregar()
                return
            if para in self.vivos():
                self.script = self.sc_visitar(self.lado_para(para), destino=para,
                                              fala=f"Ainda tenho um recado pro {self.nome_de(para)}!")
                return
            self.say("O PC do destinatário sumiu... joguei o recado fora.")
            self.carga = None
        # tem visita? de vez em quando chama pra brincar
        livres = [v for v in self.visitantes.values() if v.livre()] if self.opc("brincar_visitas") else []
        if livres and random.random() < 0.3:
            self.script = self.sc_brincadeira(random.choice(livres))
            return
        # bola parada aqui? vai brincar
        if self.bolas and random.random() < 0.55:
            self.script = self.sc_chutar(random.choice(self.bolas))
            return
        opcoes = [
            (self.sc_andar, 40), (self.sc_parado, 22), (self.sc_sentar, 8),
            (self.sc_olhar, 7), (self.sc_pensar, 7), (self.sc_pular, 5),
            (self.sc_dancinha, 3), (self.sc_perseguir, 4), (self.sc_girar, 3), (self.sc_carrinho, 3),
        ]
        if self.tem_vizinho():
            if self.opc("passear"):
                opcoes.append((lambda: self.sc_visitar(random.choice([-1, 1])), 4))
        fs, ws = zip(*opcoes)
        self.script = random.choices(fs, ws)[0]()

    def crazy(self):
        opcoes = [(lambda: self.sc_bazooka(), 34), (self.sc_laser, 12), (self.sc_jetpack, 14),
                  (self.sc_festa, 12), (self.sc_ovni, 10), (self.sc_meteoro, 10), (self.sc_ninja, 8),
                  (self.sc_pular_alto, 10)]
        if self.tem_vizinho():
            opcoes.append((lambda: self.sc_bazuca_vizinho(), 18))
        fs, ws = zip(*opcoes)
        self.run(random.choices(fs, ws)[0]())

    def sc_pular_alto(self):
        self.say(random.choice(["Super pulo!", "Lá vou eu!", "Segura que eu vou voar!"]))
        self.yoff = self.S  # agacha pra pegar impulso
        yield from self.wait(0.5)
        self.yoff = 0
        altura = self.sh * rnd(0.5, 0.7)
        self.vy = -math.sqrt(2 * 1500 * altura)
        self.vx = rnd(-80, 80)
        self.puff(self.cx, self.ground, 8)
        yield
        yield from self.wait_ground()
        yield from self.wait(1.0)

    # ---------- carrinho ----------
    def dirigir(self, tx, vmax=300):
        """Dirige até tx acelerando e freando, com fumacinha e rodas girando."""
        S = self.S
        vira = (1 if tx > self.x else -1) != self.facing
        self.facing = 1 if tx > self.x else -1
        if vira:  # derrapada pra virar
            for _ in range(10):
                self.add(Particle(self.cx + rnd(-8 * S, 8 * S), self.ground - 2, rnd(-60, 60), rnd(-60, -10),
                                  rnd(0.3, 0.6), "#D7CCC8", size=S * rnd(1.2, 2.2), oval=True))
        v, t, fum = 0.0, 0.0, 0.0
        while True:
            dist = abs(tx - self.x)
            if dist < 2 or t > 15:
                break
            t += self.dt
            v = min(vmax, v + 420 * self.dt, math.sqrt(2 * 380 * dist) + 10)
            passo = min(dist, v * self.dt)
            self.x += self.facing * passo
            self.roda_ang += passo / (1.45 * S)
            self.yoff = -abs(math.sin(t * 22)) * 0.35 * S * (v / vmax)
            fum += self.dt
            if fum > 0.07:
                fum = 0
                ex, ey = self.pt(-3.6, 8.6, body=False)
                self.add(Particle(ex, ey, -self.facing * rnd(30, 70), rnd(-30, -5), rnd(0.4, 0.8),
                                  random.choice(FUMACA), size=S * rnd(1, 2), oval=True))
            yield
        self.yoff = 0

    def buzinar(self):
        x, y = self.pt(18, 2, body=False)
        self.add(FloatText(x, y, random.choice(["bi-bi!", "fom fom!", "bii!"]), color="#E53935", size=10,
                           vy=-30, life=1.0, shadow=True))

    def sc_carrinho(self):
        S = self.S
        self.say(random.choice(["Bi-bi! Olha meu carrinho!", "Vrum vrum!", "Bora dar um rolê!",
                                "Tirei carteira ontem."]))
        self.puff(self.cx, self.ground - 3 * S, 14)
        self.carro = True
        self.carro_cor = random.choice(["#E53935", "#4D96FF", "#FFC83D", "#6BCB77", "#C77DFF", "#FF8FAB"])
        self.sit = True
        yield from self.wait(0.7)
        self.buzinar()
        for _ in range(random.randint(2, 4)):
            yield from self.dirigir(rnd(3.5 * S, self.sw - 21 * S))
            if random.random() < 0.5:
                self.buzinar()
            yield from self.wait(rnd(0.2, 0.7))
        if self.tem_vizinho() and self.opc("passear") and random.random() < 0.35:
            lado = random.choice([-1, 1])
            esq, dir_ = self.vizinhos()
            viz = dir_ if lado > 0 else esq
            if viz:
                self.say(f"Vou de carro visitar o {viz['nome']}!")
                self.buzinar()
                yield from self.wait(0.8)
                destino = -40 * S if lado < 0 else self.sw + 40 * S
                yield from self.dirigir(destino, 340)  # passa da borda: a rede leva ele
                return
        self.say(random.choice(["Estacionei!", "Baliza perfeita.", "Gasolina tá cara..."]))
        yield from self.wait(0.6)
        self.puff(self.cx, self.ground - 3 * S, 14)
        self.carro = False
        self.sit = False
        yield from self.wait(1.2)

    def sc_carro_chega(self, de, cor):
        S = self.S
        self.carro = True
        self.carro_cor = cor
        self.sit = True
        alvo = self.x + self.facing * rnd(200, 450)
        yield from self.dirigir(max(3.5 * S, min(self.sw - 21 * S, alvo)))
        self.buzinar()
        self.say(random.choice([f"Cheguei de carro do PC do {de}! Bi-bi!", "Entrega expressa: eu!"]))
        yield from self.wait(1.4)
        self.puff(self.cx, self.ground - 3 * S, 14)
        self.carro = False
        self.sit = False
        yield from self.wait(1.2)

    # ================= BRINCADEIRAS EM REDE =================
    def espalhar(self, msg):
        """Manda uma mensagem pra todos os PCs do grupo."""
        if not self.net:
            return
        for a in set(self.net.broadcasts) | set(self.net.manuais) | {p["addr"] for p in self.vivos().values()}:
            self.net.send(msg, a)

    def liberado(self, chave, intervalo):
        """Anti-spam: True se 'chave' não aconteceu nos últimos 'intervalo' segundos."""
        now = time.monotonic()
        if now - self.limites.get(chave, -1e9) < intervalo:
            return False
        self.limites[chave] = now
        return True

    def lado_para(self, pid):
        a = self.anel()
        if pid not in a:
            return 1
        i, j, n = a.index(self.id), a.index(pid), len(a)
        return 1 if (j - i) % n <= (i - j) % n else -1

    @staticmethod
    def texto_limpo(t, n=140):
        if not isinstance(t, str):
            return ""
        return "".join(ch for ch in t if ch.isprintable()).strip()[:n]

    def pedir_texto(self, titulo, rotulo, ao_ok, botao="Enviar", limite=140):
        w = tk.Toplevel(self.root)
        w.title(titulo)
        w.attributes("-topmost", True)
        w.resizable(False, False)
        w.configure(bg="#F7F3FF")
        if os.path.exists(ICONE_ARQ):
            try:
                w.iconbitmap(ICONE_ARQ)
            except tk.TclError:
                pass
        tk.Label(w, text=rotulo, font=("Segoe UI", 10), bg="#F7F3FF").pack(padx=16, pady=(14, 6), anchor="w")
        v = tk.StringVar()
        e = tk.Entry(w, textvariable=v, width=46, font=("Segoe UI", 10))
        e.pack(padx=16)
        cont = tk.Label(w, text=f"0/{limite}", font=("Segoe UI", 8), fg="#888", bg="#F7F3FF")
        cont.pack(padx=16, anchor="e")

        def mudou(*_):
            if len(v.get()) > limite:
                v.set(v.get()[:limite])
            cont.configure(text=f"{len(v.get())}/{limite}")
        v.trace_add("write", mudou)

        def ok(*_):
            t = self.texto_limpo(v.get())
            w.destroy()
            if t:
                ao_ok(t)
        bf = tk.Frame(w, bg="#F7F3FF")
        bf.pack(fill="x", padx=16, pady=(6, 14))
        tk.Button(bf, text=botao, width=10, command=ok).pack(side="right")
        tk.Button(bf, text="Cancelar", width=10, command=w.destroy).pack(side="right", padx=6)
        e.bind("<Return>", ok)
        e.bind("<Escape>", lambda *_: w.destroy())
        w.update_idletasks()
        p = self.prim
        cx = ORIGEM[0] + (p["x0"] + p["x1"] - w.winfo_reqwidth()) // 2
        cy = ORIGEM[1] + p["teto"] + (p["fundo"] - p["teto"] - w.winfo_reqheight()) // 3
        w.geometry(f"+{int(cx)}+{int(cy)}")
        w.lift()
        e.focus_force()

    # ---------- recados ----------
    def pedir_recado(self, pid):
        nome = self.nome_de(pid)
        self.pedir_texto(f"Recado pro {nome}", f"O {self.nome} vai levar esse recado até o PC do {nome}:",
                         lambda t: self.enviar_recado(pid, t))

    def enviar_recado(self, pid, texto):
        rec = {"de": self.nome_pc, "para": pid, "texto": texto}
        if self.present and not self.esconde:
            self.carga = rec
            self.run(self.sc_visitar(self.lado_para(pid), destino=pid,
                                     fala=f"Deixa comigo! Levo o recado pro {self.nome_de(pid)}."))
            return
        # o bichinho tá fora (ou ocupado): o recado vai direto, como avisinho
        alvo = self.vivos().get(pid)
        if alvo:
            self.net.send(self.envelope("recado_direto", texto=texto), alvo["addr"])
            x, y = self.casa_pos()[:2] if not self.present else self.pt(W / 2, -2)
            self.add(FloatText(x, y - 20, "Recado enviado!", color="#555555", size=10, vy=-12, life=2))

    def sc_entregar(self):
        rec = self.carga
        if not rec:
            return
        self.eyes = "happy"
        x, y = self.pt(W / 2, apc.topo(self.ap) - 1)
        self.add(FloatText(x, y - 10, "✉", color="#5B4B8A", size=18, vy=-25, life=1.5))
        yield from self.wait(0.6)
        self.carga = None
        self.say(f"Recado do {rec['de']}:\n“{rec['texto']}”", dur=12)
        yield from self.wait(3)

    def draw_envelope(self):
        cv, S = self.cv, self.S
        x0, y0 = self.pt(14.2 if self.facing == 1 else 1.8, 5.2)
        x1, y1 = x0 + 3 * S * self.facing, y0 + 2 * S
        xa, xb = min(x0, x1), max(x0, x1)
        cv.create_rectangle(xa, y0, xb, y1, fill="#FFFFFF", outline="#5B4B8A")
        cv.create_line(xa, y0, (xa + xb) / 2, y0 + S, xb, y0, fill="#5B4B8A")
        cv.create_rectangle((xa + xb) / 2 - S * 0.3, y0 + S * 0.7, (xa + xb) / 2 + S * 0.3, y0 + S * 1.3,
                            fill="#FF4D79", outline="")

    # ---------- bola ----------
    def soltar_bola(self, x=None):
        if len(self.bolas) >= 3:
            self.bolas.pop(0)
        x = rnd(self.sw * 0.2, self.sw * 0.8) if x is None else x
        self.bolas.append(Bola(x, -20, rnd(-150, 150), 0, self.S))
        if self.present and not self.script:
            self.say(random.choice(["BOLA!", "Oba, bola!", "Toca pra mim!"]))

    def guardar_bolas(self):
        for b in self.bolas:
            self.puff(b.x, b.y, 8)
        self.bolas = []

    def chutar(self, b, lado=None, forte=1.0):
        if lado is None:
            lado = random.choice([-1, 1])
        b.vx = lado * rnd(450, 800) * forte
        b.vy = -rnd(380, 650) * forte
        b.cd_pet = 0.8
        self.add(FloatText(b.x, b.y - b.r - 8, random.choice(["Pof!", "Tum!", "Bonk!"]), color="#555555",
                           size=9, vy=-30, life=0.7))

    def update_bolas(self, dt):
        sozinho = not self.tem_vizinho()
        for b in list(self.bolas):
            b.vy += 1400 * dt
            b.x += b.vx * dt
            b.y += b.vy * dt
            chao = self.chao_em(b.x) - b.r
            if b.y >= chao:
                b.y = chao
                b.vy = -b.vy * 0.62 if abs(b.vy) > 90 else 0.0
                b.vx *= max(0.0, 1 - 1.6 * dt)
            if b.y < b.r and b.vy < 0:
                b.vy *= -0.5
            b.ang -= b.vx * dt / b.r
            # paredes ou PC vizinho
            esq, dir_ = self.vizinhos()
            if b.x < -b.r or b.x > self.sw + b.r:
                lado = -1 if b.x < 0 else 1
                viz = esq if lado < 0 else dir_
                if viz and not sozinho:
                    self.net.send(self.envelope("bola", entra="R" if lado < 0 else "L", yf=b.y / self.sh,
                                                vx=b.vx, vy=b.vy), viz["addr"])
                    self.bolas.remove(b)
                    continue
            if sozinho and (b.x < b.r or b.x > self.sw - b.r):
                b.x = max(b.r, min(self.sw - b.r, b.x))
                b.vx *= -0.7
            # bateu no bichinho
            b.cd_pet = max(0.0, b.cd_pet - dt)
            if (self.present and not self.hidden and not b.cd_pet and abs(b.vx) + abs(b.vy) > 350
                    and b.vx * (self.cx - b.x) > 0  # só se a bola estiver indo na direção dele
                    and self.x <= b.x <= self.x + W * self.S and self.y <= b.y <= self.y + H * self.S):
                b.cd_pet = 0.6
                b.vx = -b.vx * 0.6
                b.vy = -abs(b.vy) * 0.5 - 150
                if not self.script and self.on_ground and not self.esconde:
                    self.say(random.choice(["Ai! Na cabeça!", "Ei!", "Cabeçada!"]))
                    self.vy = -250
            b.parada = b.parada + dt if abs(b.vx) < 8 and b.y >= chao - 1 else 0.0

    def sc_chutar(self, b):
        if b not in self.bolas:
            return
        self.say(random.choice(["Minha!", "Deixa comigo!", "Lá vai!"]))
        t = 0.0
        while b in self.bolas and t < 6:
            t += self.dt
            alvo = b.x - W * self.S / 2 - self.facing * W * self.S * 0.4
            if abs(alvo - self.x) < 6 and b.y > self.chao_em(b.x) - b.r * 3:
                break
            self.facing = 1 if b.x > self.cx else -1
            self.walking = True
            self.x += self.facing * min(170 * self.dt, abs(alvo - self.x))
            self.x = max(0, min(self.sw - W * self.S, self.x))
            yield
        self.walking = False
        if b in self.bolas:
            esq, dir_ = self.vizinhos()
            lado = self.facing
            if (esq or dir_) and random.random() < 0.6:
                lado = random.choice([l for l, v in ((-1, esq), (1, dir_)) if v])
                v = dir_ if lado > 0 else esq
                self.say(random.choice([f"Toca pro {v['nome']}!", f"Passe pro {v['nome']}!", "GOOOL!"]))
            self.facing = lado
            self.arm = "up"
            self.chutar(b, lado, forte=1.1)
            yield from self.wait(0.4)
            self.arm = "down"
        yield from self.wait(0.6)

    # ---------- esconde-esconde ----------
    def iniciar_esconde(self):
        if self.esconde or not self.liberado("esconde", 5):
            return
        rodada = uuid.uuid4().hex[:8]
        if self.present and not self.transit:
            self.comecar_esconde(rodada, self.nome_pc)
        else:
            x, y = self.casa_pos()[:2]
            self.add(FloatText(x, y - 20, f"O {self.nome} precisa estar em casa pra se esconder!",
                               color="#555555", size=10, vy=-12, life=2.5))

    def comecar_esconde(self, rodada, por):
        if not self.present or self.esconde or self.transit:
            return
        self.espalhar(self.envelope("esconde_comeco", rodada=rodada, por=por, pnome=self.nome))
        self.on_esconde_comeco(por, self.nome)
        alvos = [self.id] + [pid for pid, p in self.vivos().items() if p.get("aceita", True)]
        alvo = random.choice(alvos)
        self.puff(self.cx, self.y + H * self.S / 2)
        if alvo == self.id:
            self.run(self.sc_escondido(rodada))
        else:
            p = self.vivos()[alvo]
            self.enviar_pet(dict(p, id=alvo), self.lado_para(alvo), "esconde", rodada=rodada, silencioso=True)

    def on_esconde_comeco(self, por, pnome):
        self.add(Banner(self.topo_principal(), f"Esconde-esconde! ({por} começou)\nO {pnome} se escondeu em algum PC... achem ele!",
                        life=7))

    def sc_escondido(self, rodada):
        S, pw = self.S, W * self.S
        lugar = random.choice(["lado", "topo", "barra"])
        self.esconde = {"rodada": rodada, "inicio": time.monotonic(), "lugar": lugar}
        self.bubble = None
        self.flying = True
        self.vx = self.vy = 0.0
        if lugar == "lado":
            if random.random() < 0.5:
                self.x, self.facing = -pw * 0.62, 1
            else:
                self.x, self.facing = self.sw - pw * 0.38, -1
            self.y = self.gy
        elif lugar == "topo":
            self.x = rnd(pw, self.sw - 2 * pw)
            self.y = -H * S * 0.55
            self.ang = math.pi
        else:
            self.x = rnd(pw, self.sw - 2 * pw)
            self.y = self.gy + H * S * 0.6
            self.clip_chao = True
        dica = time.monotonic() + rnd(18, 26)
        while self.esconde and time.monotonic() - self.esconde["inicio"] < 100:
            if time.monotonic() > dica:
                dica = time.monotonic() + rnd(15, 22)
                hx = max(30, min(self.sw - 30, self.cx))
                hy = max(20, min(self.ground - 10, self.y + (H * S if lugar == "topo" else 0)))
                self.add(FloatText(hx, hy, "hihi", color="#9C8FC4", size=8, vy=-10, life=1.2, bold=False))
            yield
        if self.esconde:  # ninguém achou
            self.terminar_esconde(None, 100)
            yield from self.sair_esconderijo("Ninguém me achou! Eu ganhei!")

    def achar(self):
        if not self.esconde:
            return
        segs = int(time.monotonic() - self.esconde["inicio"])
        self.terminar_esconde(self.nome_pc, segs)
        self.run(self.sair_esconderijo(random.choice(["Achou! Você é bom nisso!", "Ahh, me achou!",
                                                       "Como você me viu?!"])))

    def terminar_esconde(self, achou, segs):
        rodada = self.esconde["rodada"] if self.esconde else ""
        self.esconde = None
        self.espalhar(self.envelope("esconde_fim", rodada=rodada, achou=achou, segs=segs, pnome=self.nome))
        self.on_esconde_fim(achou, segs, self.nome)

    def achar_visitante(self, v):
        """Alguém aqui clicou num bichinho de outro PC que estava escondido."""
        if not v.esconde:
            return
        segs = int(time.monotonic() - v.esconde["inicio"])
        rodada = v.esconde["rodada"]
        v.sair_esconderijo()
        self.espalhar(self.envelope("esconde_fim", rodada=rodada, achou=self.nome_pc, segs=segs, pnome=v.nome))
        self.on_esconde_fim(self.nome_pc, segs, v.nome)
        v.eyes = "happy"
        v.script = v.sc_ir_embora(random.choice(["Achou! Você é bom nisso! Vou contar pro meu dono.",
                                                 "Ahh, me achou! Tchau, vou pra casa!"]))

    def on_esconde_fim(self, achou, segs, pnome):
        if achou:
            self.placar[achou] = self.placar.get(achou, 0) + 1
            cfg = carregar_config()
            cfg["placar"] = self.placar
            salvar_config(cfg)
            self.add(Banner(self.topo_principal(), f"{achou} achou o {pnome} em {segs}s!", life=6, cor="#2E7D32"))
        else:
            self.add(Banner(self.topo_principal(), f"Ninguém achou o {pnome}! Ele venceu dessa vez.", life=6))

    def sair_esconderijo(self, fala):
        self.esconde = None
        self.clip_chao = False
        self.ang = 0.0
        self.flying = False
        self.eyes = "happy"
        if self.y > self.gy:
            self.y = self.gy
            self.vy = -450
        self.say(fala)
        yield
        yield from self.wait_ground()
        if not (0 <= self.x <= self.sw - W * self.S):
            yield from self.walk_to(self.sw / 2 + rnd(-200, 200), 120)
        yield from self.wait(1.5)

    # ---------- festa geral, reações, foguete ----------
    def festa_geral(self, por=None):
        if not self.liberado("festa_geral_local", 15):
            return
        if por is None:
            self.espalhar(self.envelope("festa_geral"))
            por = self.nome_pc
        for _ in range(170):
            self.add(Particle(rnd(0, self.sw), rnd(-300, 0), rnd(-40, 40), rnd(20, 90), rnd(3.0, 5.0),
                              random.choice(CONFETE), size=self.S * rnd(0.8, 1.4), grav=45, shrink=False))
        self.add(Banner(self.topo_principal(), f"FESTA! Cortesia do {por}", life=4, cor="#C2185B"))
        if self.present and not self.esconde:
            self.run(self.sc_festa())

    REACOES = {
        "coracao": ("Coração", "mandou um coração ❤"),
        "cafe": ("Café?", "tá chamando pra um café ☕"),
        "almoco": ("Bora almoçar?", "tá chamando pra almoçar!"),
        "bomdia": ("Bom dia!", "deu bom dia!"),
        "haha": ("Hahaha", "achou graça: hahaha"),
        "ajuda": ("Me ajuda?", "tá pedindo uma ajudinha!"),
    }

    def reagir(self, tipo, de=None):
        if tipo not in self.REACOES:
            return
        texto = self.REACOES[tipo][1]
        if de is None:
            if not self.liberado("reacao", 3):
                return
            self.espalhar(self.envelope("reacao", tipo=tipo))
            x, y = (self.pt(W / 2, -2) if self.present else self.casa_pos()[:2])
            self.add(FloatText(x, y - 10, "Enviado!", color="#555555", size=9, vy=-20, life=1.2))
            return
        if self.present and not self.esconde:
            self.say(f"O {de} {texto}", dur=6)
            px, py = self.pt(W / 2, apc.topo(self.ap))
        else:
            self.add(Toast(self, f"{de} {texto}", life=7))
            px, py = self.prim["x1"] - 80, self.prim["chao"] - 40
        if tipo == "coracao":
            for i in range(6):
                self.add(FloatText(px + rnd(-30, 30), py - rnd(0, 20), "❤", color=random.choice(["#FF4D79", "#FF8FAB"]),
                                   size=random.randint(10, 16), vy=-rnd(30, 60), life=rnd(1.2, 2.0), bold=False))

    def foguete_no_vizinho(self, lado):
        if self.present and not self.esconde:
            self.run(self.sc_bazuca_vizinho(lado))
            return
        if not self.liberado("foguete_casa", 1.5):
            return
        x, y, w, h = self.casa_pos()
        bx, by = x + w / 2, y - 4
        alvo = (-300 if lado < 0 else self.sw + 300, rnd(self.sh * 0.2, self.ground - 200))
        self.add(Rocket(bx, by, alvo[0], alvo[1], self.S, sai=lado))
        self.puff(bx, by, 8)
        self.add(Flash(bx, by, self.S * 2))

    def menu_brincadeiras(self, pai):
        r = tk.Menu(pai, tearoff=0)
        vivos = self.vivos()
        if not self.net or not vivos:
            r.add_command(label="Precisa de outro PC na rede", state="disabled")
            return r
        rec = tk.Menu(r, tearoff=0)
        for pid, p in sorted(vivos.items(), key=lambda kv: kv[1]["nome"]):
            rec.add_command(label=f"PC do {p['nome']}...", command=lambda i=pid: self.pedir_recado(i))
        r.add_cascade(label="✉ Mandar recado", menu=rec)
        r.add_command(label="Esconde-esconde!", command=self.iniciar_esconde)
        r.add_command(label="Soltar uma bola", command=self.soltar_bola)
        if self.bolas:
            r.add_command(label="Guardar as bolas", command=self.guardar_bolas)
        r.add_command(label="Festa em todos os PCs!", command=self.festa_geral)
        rea = tk.Menu(r, tearoff=0)
        for k, (rot, _) in self.REACOES.items():
            rea.add_command(label=rot, command=lambda t=k: self.reagir(t))
        r.add_cascade(label="Mandar reação pra todos", menu=rea)
        esq, dir_ = self.vizinhos()
        for lado, v in ((-1, esq), (1, dir_)):
            if v and not (lado == 1 and esq and v["id"] == esq["id"]):
                r.add_command(label=f"Foguete no PC do {v['nome']}", command=lambda l=lado: self.foguete_no_vizinho(l))
        if self.placar:
            r.add_separator()
            r.add_command(label="Placar do esconde-esconde:", state="disabled")
            for nome, n in sorted(self.placar.items(), key=lambda kv: -kv[1])[:8]:
                r.add_command(label=f"   {nome}: {n}", state="disabled")
        return r

    # ---------- comportamentos de rede ----------
    # ================= VISITAS (bichinhos dos amigos aqui) =================
    def receber_visitante(self, m, dono, gen, entra, nome):
        if gen <= self.vis_gen.get(dono, 0):
            return  # repetida
        if dono not in self.visitantes and len(self.visitantes) >= 6:
            return
        self.vis_gen[dono] = gen
        self.vis_transit.pop(dono, None)
        velho = self.visitantes.pop(dono, None)
        alt = max(0.0, min(float(m.get("alt", 0)), self.gy - 40))
        vx = max(-1600.0, min(1600.0, float(m.get("vx", 0))))
        vy = max(-1600.0, min(1600.0, float(m.get("vy", 0))))
        v = Visitante(self, dono, self.texto_limpo(m.get("dono_nome"), 20) or nome, m.get("ap"), gen, entra,
                      alt, vx, vy)
        if velho:
            v.chegou = velho.chegou
        dest = m.get("destino")
        v.destino = dest[:40] if isinstance(dest, str) else None
        cg = m.get("carga")
        if isinstance(cg, dict) and isinstance(cg.get("para"), str) and self.texto_limpo(cg.get("texto")):
            v.carga = {"de": self.texto_limpo(cg.get("de"), 20) or v.dono_nome, "para": cg["para"][:40],
                       "texto": self.texto_limpo(cg.get("texto"))}
        if m.get("modo") == "esconde":
            v.vx = v.vy = 0.0
            v.mostra_nome_ate = 0
            v.script = v.sc_escondido(self.texto_limpo(m.get("rodada"), 12))
        elif alt > 2:
            v.say(f"Wiiii! Cheguei voando no PC do {self.nome_pc}!")
        elif m.get("modo") == "throw" and abs(vx) > 1:
            v.say("Me arremessaram até aqui!")
        else:
            v.vx = v.vy = 0.0
            v.script = v.sc_chegada(nome)
        self.visitantes[dono] = v
        dbg("visita chegou:", v.nome, "de", v.dono_nome)
        self.hello()

    def visitante_saiu(self, v, lado):
        """A visita passou da borda: vai pro próximo PC (se estiver de passagem) ou volta pra casa."""
        if self.visitantes.get(v.dono) is v:
            self.visitantes.pop(v.dono)
        vivos = self.vivos()
        esq, dir_ = self.vizinhos()
        viz = None
        if v.destino and v.destino != self.id and v.destino != v.dono and v.destino in vivos:
            viz = dir_ if lado > 0 else esq
        if viz is None:
            p = vivos.get(v.dono)
            if not p:
                self.puff(v.cx, v.y + H * self.S / 2)
                return
            viz = dict(p, id=v.dono)
        vizinho_do_lado = viz is (dir_ if lado > 0 else esq) or \
            (viz["id"] == (dir_ or {}).get("id") and lado > 0) or (viz["id"] == (esq or {}).get("id") and lado < 0)
        gen = v.gen + 1
        msg = self.envelope("pet", gen=gen, dono=v.dono, dono_nome=v.dono_nome, ap=v.ap,
                            entra=("L" if lado > 0 else "R") if vizinho_do_lado else None,
                            alt=max(0.0, v.gy - v.y), vx=v.vx, vy=v.vy,
                            modo="throw" if not v.on_ground or abs(v.vx) > 200 else "walk",
                            destino=v.destino if viz["id"] != v.dono else None, carga=v.carga)
        now = time.monotonic()
        self.vis_transit[v.dono] = {"gen": gen, "msg": msg, "addr": viz["addr"], "prox": now + 0.4,
                                    "prazo": now + 3.0}
        self.net.send(msg, viz["addr"])
        fx = 80 if lado < 0 else self.sw - 80
        txt = f"{v.nome} voltou pra casa" if viz["id"] == v.dono else f"{v.nome} → PC do {viz['nome']}"
        self.add(FloatText(fx, self.chao_em(fx) - 70, txt, color="#555555", size=9, vy=-12, life=2.2))
        dbg("visita saiu:", v.nome, "->", viz["nome"])
        self.hello()

    def remover_visitante(self, v, fala):
        if self.visitantes.get(v.dono) is v:
            self.visitantes.pop(v.dono)
        self.puff(v.cx, v.y + H * self.S / 2)
        if fala:
            self.add(FloatText(v.cx, v.y - 10, fala, color="#555555", size=9, vy=-15, life=2.5))
        self.hello()

    def update_visitantes(self, dt, now):
        for v in list(self.visitantes.values()):
            v.update(dt, now)

    def mandar_postal(self, v):
        p = self.vivos().get(v.dono)
        if p and self.net:
            self.net.send(self.envelope("postal", texto=random.choice(POSTAIS)), p["addr"])

    def chamar(self):
        """Chama o meu bichinho de volta pra casa."""
        x, y = self.casa_pos()[:2]
        p = self.vivos().get(self.onde) if self.onde else None
        if p:
            self.net.send(self.envelope("chamar"), p["addr"])
            self.add(FloatText(x, y - 20, f"Chamando o {self.nome}...", color="#555555", size=10, vy=-15, life=2))
        else:
            self.add(FloatText(x, y - 20, "Ele já tá voltando...", color="#555555", size=10, vy=-15, life=2))

    def convidar(self, pid):
        p = self.vivos().get(pid)
        if not p or not self.liberado(("convidar", pid), 3):
            return
        self.net.send(self.envelope("convite"), p["addr"])
        x, y = self.pt(W / 2, -2) if self.present else self.casa_pos()[:2]
        self.add(FloatText(x, y - 10, f"Convite enviado pro {p.get('pnome', 'bichinho')}!", color="#555555",
                           size=9, vy=-20, life=1.8))

    def levar_para(self, pid):
        if not self.present or self.esconde:
            return
        p = self.vivos().get(pid)
        if p and not p.get("aceita", True):
            self.say(f"O PC do {p['nome']} não tá aceitando visitas agora.")
            return
        lado = self.lado_para(pid)
        if not self.vizinhos_visita()[0 if lado < 0 else 1]:
            self.say("O caminho até lá tá fechado (o PC do meio não aceita visitas).")
            return
        self.run(self.sc_visitar(self.lado_para(pid), destino=pid,
                                 fala=f"Partiu PC do {self.nome_de(pid)}!"))

    def mandar_embora(self, v, fala=None):
        if self.visitantes.get(v.dono) is v and not v.saindo:
            v.ocupado = False
            if v.esconde:
                v.sair_esconderijo()
            v.script = v.sc_ir_embora(fala)

    def menu_visitas(self, pai):
        r = tk.Menu(pai, tearoff=0)
        vivos = self.vivos()
        if self.visitantes:
            for v in list(self.visitantes.values()):
                r.add_cascade(label=f"{v.nome} (visita do {v.dono_nome})", menu=self.menu_visitante(r, v))
            if len(self.visitantes) > 1:
                r.add_command(label="Mandar todas as visitas pra casa",
                              command=lambda: [self.mandar_embora(v) for v in list(self.visitantes.values())])
            r.add_separator()
        if not self.net or not vivos:
            r.add_command(label="Nenhum outro PC na rede ainda", state="disabled")
        else:
            if self.present:
                for pid, p in sorted(vivos.items(), key=lambda kv: kv[1]["nome"]):
                    if p.get("aceita", True):
                        r.add_command(label=f"Levar o {self.nome} pro PC do {p['nome']}",
                                      command=lambda i=pid: self.levar_para(i))
            else:
                onde = self.onde_esta()
                r.add_command(label=f"Chamar o {self.nome} de volta" + (f" (tá no PC do {onde})" if onde else ""),
                              command=self.chamar)
            casa = [(pid, p) for pid, p in vivos.items() if p.get("pet") and pid not in self.visitantes]
            if casa:
                r.add_separator()
                for pid, p in sorted(casa, key=lambda kv: kv[1]["nome"]):
                    r.add_command(label=f"Convidar o {p.get('pnome', 'bichinho')} (PC do {p['nome']}) pra cá",
                                  command=lambda i=pid: self.convidar(i))
        r.add_separator()
        r.add_checkbutton(label="Aceitar visitas e convites", variable=self.visitas_ok, command=self.mudou_visitas)
        return r

    def menu_visitante(self, pai, v):
        r = tk.Menu(pai, tearoff=0)
        r.add_command(label="Fazer carinho", command=lambda: self.carinho(v))
        if self.present:
            b = tk.Menu(r, tearoff=0)
            for k, rot in BRINCADEIRAS:
                b.add_command(label=rot, command=lambda t=k: self.brincar(v, t))
            r.add_cascade(label=f"Brincar com o {self.nome}", menu=b)
        r.add_command(label="Mandar de volta pra casa", command=lambda: self.mandar_embora(v))
        return r

    def mudou_visitas(self):
        pass  # salvar e avisar a rede acontece em mudou_opcao("visitas")

    def carinho(self, v):
        if self.visitantes.get(v.dono) is v and not v.ocupado and not v.saindo and not v.esconde:
            v.script = v.sc_carinho()

    def brincar(self, v, tipo):
        if not self.present or self.esconde or self.visitantes.get(v.dono) is not v:
            return
        if v.ocupado:  # já estão brincando: troca de brincadeira
            v.ocupado = False
        if not v.on_ground or v.saindo or v.esconde:
            return
        self.parar_giro()
        self.run(self.sc_brincadeira(v, tipo))

    def pode_brincar(self):
        return (self.opc("brincar_visitas") and not self.oculto and self.present and not self.script and not self.esconde and not self.dragging and not self.sleeping
                and not self.parado.get() and self.on_ground and self.vy == 0 and not self.rolando)

    # ---------- brincadeiras entre bichinhos ----------
    def _ok(self, v):
        if self.visitantes.get(v.dono) is not v or v.dragging or v.saindo or not v.ocupado:
            raise _Acabou()

    def _esperar(self, v, t):
        end = time.monotonic() + t
        while time.monotonic() < end:
            self._ok(v)
            yield

    def _mover(self, v, pares, speed=110, limite=15):
        t = 0.0
        while t < limite:
            self._ok(v)
            feito = True
            for b, tx in pares:
                d = tx - b.x
                if abs(d) > 1.5:
                    feito = False
                    b.facing = 1 if d > 0 else -1
                    b.walking = True
                    b.x += b.facing * min(speed * self.dt, abs(d))
                else:
                    b.walking = False
            if feito:
                break
            t += self.dt
            yield
        for b, _ in pares:
            b.walking = False

    def _juntos(self, v, gap, speed=110):
        """Os dois andam um até o outro e ficam de frente."""
        pw = W * self.S
        folga = pw + max(0.0, gap) / 2 + 4
        meio = max(folga, min(self.sw - folga, (self.cx + v.cx) / 2))
        if self.cx <= v.cx:
            ax, bx = meio - pw - gap / 2, meio + gap / 2
        else:
            ax, bx = meio + gap / 2, meio - pw - gap / 2
        yield from self._mover(v, [(self, ax), (v, bx)], speed)
        self.facing = 1 if v.cx > self.cx else -1
        v.facing = -self.facing

    def _fala(self, v, quem, txt, t=None):
        outro = v if quem is self else self
        outro.bubble = None
        quem.say(txt, dur=t)
        yield from self._esperar(v, t or (1.6 + len(txt) * 0.045))

    def _pular(self, b, forca=330):
        if b.on_ground:
            b.vy = -forca

    def _coracoes(self, x, y, n=6):
        for _ in range(n):
            self.add(FloatText(x + rnd(-30, 30), y - rnd(0, 20), "❤", color=random.choice(["#FF4D79", "#FF8FAB"]),
                               size=random.randint(10, 16), vy=-rnd(30, 60), life=rnd(1.2, 2.0), bold=False))

    def sc_brincadeira(self, v, tipo=None):
        if self.visitantes.get(v.dono) is not v or v.saindo or v.esconde:
            return
        tipo = tipo or random.choice([k for k, _ in BRINCADEIRAS])
        v.ocupado = True
        v.script = None
        v.pose_reset()
        try:
            yield from getattr(self, "br_" + tipo)(v)
        except _Acabou:
            pass
        finally:
            if v.ocupado:
                v.ocupado = False
                v.pose_reset()
            v.presente = False
            self.pose_reset()

    def br_abraco(self, v):
        yield from self._juntos(v, -W * self.S * 0.25)
        yield from self._fala(v, self, random.choice([f"Abraço, {v.nome}!", "Vem cá, abraço de urso!"]))
        for b in (self, v):
            b.arm, b.eyes = "up", "happy"
        self._coracoes((self.cx + v.cx) / 2, self.y)
        yield from self._esperar(v, 1.4)
        yield from self._fala(v, v, random.choice(["Que saudade!", "Melhor abraço da rede!", "Awww!"]))

    def br_toca_aqui(self, v):
        yield from self._juntos(v, W * self.S * 0.1)
        yield from self._fala(v, self, "Toca aqui!", 1.0)
        for b in (self, v):
            b.arm = "up"
            self._pular(b, 300)
        yield from self._esperar(v, 0.3)
        x, y = (self.cx + v.cx) / 2, self.y - 4 * self.S
        self.add(Flash(x, y, self.S * 3))
        self.add(FloatText(x, y - 10, "PÁ!", color="#FF8C1A", size=14, vy=-50, life=0.9, shadow=True))
        for b in (self, v):
            b.eyes = "happy"
        yield from self._esperar(v, 1.0)
        yield from self._fala(v, v, random.choice(["Isso aí!", "Time bom!", "Dupla imbatível!"]))

    def br_danca(self, v):
        yield from self._juntos(v, W * self.S * 0.9)
        yield from self._fala(v, self, "Batalha de dança! Valendo!", 1.6)
        for i in range(4):
            b = self if i % 2 == 0 else v
            g = dancar(b, 1.6)
            end = time.monotonic() + 1.7
            while time.monotonic() < end:
                self._ok(v)
                try:
                    next(g)
                except StopIteration:
                    break
                yield
        ganhou, perdeu = random.sample([self, v], 2)
        for _ in range(30):
            self.add(Particle(ganhou.cx + rnd(-20, 20), ganhou.y - 10, rnd(-120, 120), rnd(-260, -120),
                              rnd(0.8, 1.4), random.choice(CONFETE), size=self.S * 0.9, grav=420, shrink=False))
        ganhou.eyes = "happy"
        self._pular(ganhou, 380)
        yield from self._fala(v, ganhou, random.choice(["Ganhei! Sou o rei da pista!", "Eu sabia!", "Imbatível!"]))
        yield from self._fala(v, perdeu, random.choice(["Revanche amanhã!", "Os jurados foram comprados!",
                                                        "Deixei você ganhar."]))

    def br_corrida(self, v):
        pw = W * self.S
        ini, fim = pw * 0.6, self.sw - pw * 1.6
        if self.cx > self.sw / 2:
            ini, fim = fim, ini
        yield from self._mover(v, [(self, ini), (v, ini)], 140)
        lado = 1 if fim > ini else -1
        self.facing = v.facing = lado
        yield from self._fala(v, v, "Apostamos corrida até o outro lado?", 1.6)
        for txt in ("3", "2", "1", "JÁ!"):
            self.add(FloatText(self.cx, self.y - 30, txt, color="#E53935", size=18, vy=-20, life=0.8, shadow=True))
            yield from self._esperar(v, 0.7)
        vel = {self: rnd(170, 250), v: rnd(170, 250)}
        chegou = None
        while chegou is None:
            self._ok(v)
            for b in (self, v):
                b.walking = True
                b.facing = lado
                b.x += lado * (vel[b] + rnd(-60, 60)) * self.dt
                if random.random() < 0.15:
                    self.add(Particle(b.cx - lado * pw * 0.4, self.ground - 2, -lado * rnd(20, 60), rnd(-40, -10),
                                      rnd(0.3, 0.5), "#D7CCC8", size=self.S, oval=True))
                if (b.x - fim) * lado >= 0:
                    chegou = b
            yield
        for b in (self, v):
            b.walking = False
        perdeu = v if chegou is self else self
        chegou.eyes = "happy"
        self._pular(chegou, 380)
        yield from self._fala(v, chegou, random.choice(["GANHEI!", "Primeiro lugar!", "Comi poeira? Não, você comeu!"]))
        yield from self._fala(v, perdeu, random.choice(["Foi sorte!", "Meu pé escorregou!", "Na próxima eu ganho."]))

    def br_pega_pega(self, v):
        pw = W * self.S
        pegador, fujao = self, v
        yield from self._fala(v, v, "Pega-pega! Você tá com ela!", 1.4)
        for rodada in range(2):
            end = time.monotonic() + 7
            while time.monotonic() < end:
                self._ok(v)
                d = fujao.cx - pegador.cx
                fuga = 1 if d >= 0 else -1
                if fujao.x <= 0 or fujao.x >= self.sw - pw:
                    fuga = -fuga if abs(d) > pw * 2 else fuga
                fujao.facing = fuga
                pegador.facing = 1 if d > 0 else -1
                fujao.walking = pegador.walking = True
                fujao.x = max(0, min(self.sw - pw, fujao.x + fuga * 150 * self.dt))
                pegador.x = max(0, min(self.sw - pw, pegador.x + pegador.facing * 185 * self.dt))
                if abs(d) < pw * 0.6:
                    break
                yield
            fujao.walking = pegador.walking = False
            self._pular(pegador, 300)
            yield from self._fala(v, pegador, random.choice(["Peguei!", "Tá com você!", "Te achei!"]), 1.2)
            pegador, fujao = fujao, pegador
        for b in (self, v):
            b.eyes = "closed"
        yield from self._fala(v, v, "Ufa... cansei!", 1.4)

    def br_conversa(self, v):
        yield from self._juntos(v, W * self.S * 0.9, 90)
        for quem, txt in random.choice(CONVERSAS):
            b = self if quem == "a" else v
            yield from self._fala(v, b, txt.format(a=self.nome, b=v.nome, dono=v.dono_nome, casa=self.nome_pc))

    def br_bolinhas(self, v):
        pw = W * self.S
        yield from self._juntos(v, pw * 3.5)
        yield from self._fala(v, self, "Guerra de bolinha de papel!", 1.4)
        for i in range(5):
            a, b = (self, v) if i % 2 == 0 else (v, self)
            a.arm = "up"
            x0, y0 = a.pt(12, 4)
            x1, y1 = b.cx, b.y + 4 * self.S
            self.add(Arco(x0, y0, x1, y1, 0.6, "#FAFAFA", self.S * 1.1))
            yield from self._esperar(v, 0.6)
            a.arm = "down"
            if random.random() < 0.75:
                b.eyes = "closed"
                for _ in range(8):
                    self.add(Particle(x1, y1, rnd(-90, 90), rnd(-120, 0), rnd(0.3, 0.6), "#EEEEEE",
                                      size=self.S * 0.8, grav=300))
                self.add(FloatText(x1, y1 - 12, "Ploft!", color="#555555", size=10, vy=-40, life=0.8))
            else:
                self._pular(b, 300)
                self.add(FloatText(x1, y1 - 12, "Errou!", color="#555555", size=10, vy=-40, life=0.8))
            yield from self._esperar(v, 0.5)
            b.eyes = "normal"
        yield from self._fala(v, random.choice([self, v]), random.choice(["Empate!", "Trégua?", "Essa foi boa!"]))

    def br_presente(self, v):
        yield from self._juntos(v, W * self.S * 0.3, 80)
        v.presente = True
        item = random.choice(PRESENTES)
        yield from self._fala(v, v, f"Trouxe um presente do PC do {v.dono_nome} pra você!")
        v.presente = False
        self.eyes = "happy"
        self._coracoes(self.cx, self.y, 4)
        self.add(FloatText(self.cx, self.y - 20, f"Ganhou {item}!", color="#5B4B8A", size=10, vy=-25, life=2.2))
        yield from self._fala(v, self, f"Uau, {item}! Obrigado, {v.nome}!")

    def sc_visitar(self, lado, destino=None, fala=None):
        esq, dir_ = self.vizinhos_visita()
        viz = dir_ if lado > 0 else esq
        if not viz:
            return
        self.visit_destino = destino
        self.vx = 0.0
        if fala is None:
            fala = random.choice([f"Vou dar um pulo no PC do {viz['nome']}!",
                                  f"Já volto! Vou fofocar com o {viz['nome']}.",
                                  f"Hora de visitar o {viz['nome']}!"])
        self.say(fala)
        yield from self.wait(1.0)
        self.facing = lado
        self.walking = True
        # com vários monitores o caminho até a borda pode ser longo: aperta o passo para chegar em ~9 s
        falta = (self.sw - self.x) if lado > 0 else (self.x + W * self.S)
        veloc = max(120.0, falta / 9.0)
        t = 0.0
        while t < 40:
            t += self.dt
            self.x += lado * veloc * self.dt
            if not self.vizinhos_visita()[0 if lado < 0 else 1]:  # o vizinho sumiu no meio do caminho
                break
            yield
        self.walking = False

    def sc_chegada(self, de, destino=None):
        lado = self.facing
        if destino and destino != self.id and destino in self.vivos():
            yield from self.sc_visitar(lado, destino,
                                       fala=f"Só de passagem! Indo pro PC do {self.nome_de(destino)}.")
            return
        alvo = self.x + lado * rnd(140, 360)
        yield from self.walk_to(alvo, 90)
        if self.carga and self.carga.get("para") == self.id:
            yield from self.sc_entregar()
            return
        self.say(random.choice(["Cheguei em casa!", f"Voltei! O PC do {de} é legal, mas aqui é melhor.",
                                f"O {de} mandou um oi!", "Lar, doce lar!", "Que saudade da minha tela!"]))
        self.eyes = "happy"
        yield from self.wait(1.5)

    def sc_bazuca_vizinho(self, lado=None):
        esq, dir_ = self.vizinhos()
        if lado is None:
            lado = random.choice([-1, 1])
        viz = dir_ if lado > 0 else esq
        if not viz:
            return
        self.say(random.choice([f"Correio expresso pro PC do {viz['nome']}!",
                                f"Um presentinho pro {viz['nome']}!",
                                f"Ô {viz['nome']}, se abaixa!"]))
        self.acc.add("bazuca")
        alvo = (-300 if lado < 0 else self.sw + 300, rnd(self.sh * 0.2, self.ground - 150))
        self.aim = lambda: alvo
        self.facing = lado
        self.eyes = "big"
        yield from self.wait(0.9)
        for _ in range(random.randint(1, 2)):
            mx, my, a = self.muzzle()
            bx, by = mx + math.cos(a) * self.S * 6.3, my + math.sin(a) * self.S * 6.3
            self.add(Rocket(bx, by, alvo[0], alvo[1], self.S, sai=lado))
            self.puff(bx, by, 8)
            self.add(Flash(bx, by, self.S * 2))
            self.x -= self.facing * self.S * 2
            yield from self.wait(0.7)
        yield from self.wait(1.2)
        self.eyes = "happy"
        self.say(random.choice(["Entregue!", "Ele nem viu de onde veio.", "Fui eu não."]))
        yield from self.wait(1.6)

    # ---------- comportamentos normais ----------
    def sc_andar(self):
        dist = rnd(80, 500) * random.choice([-1, 1])
        yield from self.walk_to(self.x + dist, rnd(40, 85))
        yield from self.wait(rnd(0.3, 1.2))

    def sc_parado(self):
        yield from self.wait(rnd(1.5, 4.5))

    def sc_sentar(self):
        self.sit = True
        yield from self.wait(rnd(3, 7))
        self.sit = False
        yield from self.wait(0.3)

    def sc_olhar(self):
        for _ in range(random.randint(2, 4)):
            self.facing *= -1
            yield from self.wait(rnd(0.4, 0.9))

    def sc_pensar(self):
        self.say(random.choice(PENSAMENTOS))
        for _ in range(4):
            self.arm = "up"
            yield from self.wait(0.2)
            self.arm = "down"
            yield from self.wait(0.2)
        yield from self.wait(1.5)

    def sc_pular(self):
        self.vy = -rnd(380, 520)
        self.vx = rnd(-120, 120)
        yield
        yield from self.wait_ground()
        yield from self.wait(0.4)

    def sc_dancinha(self):
        t = 0.0
        while t < 2.2:
            t += self.dt
            self.yoff = -abs(math.sin(t * 9)) * self.S * 1.5
            if int(t * 3) % 2 == 0:
                self.facing = 1
            else:
                self.facing = -1
            yield
        self.yoff = 0

    def sc_perseguir(self):
        cx, cy = cursor_pos()
        if cy < self.ground - 400:
            yield from self.sc_parado()
            return
        self.say(random.choice(["Vou pegar esse mouse!", "Volta aqui, setinha!"]))
        t = 0.0
        while t < 4:
            t += self.dt
            cx, _ = cursor_pos()
            alvo = cx - W * self.S / 2
            if abs(alvo - self.x) < 6:
                self.say("Peguei!")
                self.vy = -420
                break
            self.facing = 1 if alvo > self.x else -1
            self.walking = True
            self.x += self.facing * min(150 * self.dt, abs(alvo - self.x))
            yield
        self.walking = False
        yield from self.wait(1)

    def sc_girar(self):
        for _ in range(8):
            self.facing *= -1
            yield from self.wait(0.08)
        self.eyes = "happy"
        yield from self.wait(0.8)

    def sc_dormir(self):
        self.sleeping = True
        self.say(random.choice(DORMIR))
        self.sit = True
        self.eyes = "closed"
        prox_z = 0.0
        while last_input()[1] > 1.0:
            now = time.monotonic()
            if now > prox_z:
                prox_z = now + 1.3
                x, y = self.pt(W - 3, apc.topo(self.ap))
                self.add(FloatText(x + rnd(-4, 8), y - 4, random.choice(["z", "Z", "z"]),
                                   color="#6C7AE0", size=random.randint(9, 13), vy=-28, life=2.2))
            yield
        self.sit = False
        self.sleeping = False
        self.eyes = "big"
        self.say(random.choice(ACORDOU))
        self.vy = -350
        yield
        yield from self.wait_ground()
        yield from self.wait(1.5)

    # ---------- LOUCURAS ----------
    def muzzle(self):
        px, py = self.pt(15, 6)
        tx, ty = self.aim() if callable(self.aim) else self.aim
        a = math.atan2(ty - py, tx - px)
        return px, py, a

    def sc_bazooka(self, alvo_mouse=False, falou=False):
        if not falou:
            self.say(random.choice(["Hora da BAZUCA!", "Segura essa!", "Tô armado e sou fofo.",
                                    "Fogo no parquinho!", "Alguém pediu explosão?"]))
        self.acc.add("bazuca")
        if alvo_mouse:
            self.aim = cursor_pos
        else:
            alvo = (rnd(self.sw * 0.1, self.sw * 0.9), rnd(self.sh * 0.15, self.ground - 150))
            self.aim = lambda: alvo
        self.eyes = "big"
        yield from self.wait(0.8)
        for _ in range(random.randint(1, 3)):
            if not alvo_mouse:
                alvo = (rnd(self.sw * 0.1, self.sw * 0.9), rnd(self.sh * 0.15, self.ground - 150))
            # mira (vira pro lado do alvo)
            t = 0.0
            while t < 0.45:
                t += self.dt
                tx, _ = self.aim()
                self.facing = 1 if tx > self.cx else -1
                yield
            mx, my, a = self.muzzle()
            bx, by = mx + math.cos(a) * self.S * 6.3, my + math.sin(a) * self.S * 6.3
            tx, ty = self.aim()
            self.add(Rocket(bx, by, tx, ty, self.S))
            self.puff(bx, by, 8)
            self.add(Flash(bx, by, self.S * 2))
            self.x -= self.facing * self.S * 2  # coice
            self.yoff = -self.S
            yield from self.wait(0.08)
            self.yoff = 0
            yield from self.wait(0.6)
        yield from self.wait(1.0)
        self.eyes = "happy"
        self.say(random.choice(["Ops.", "Foi sem querer.", "Melhor que reunião.", "Relaxa, era de festim.",
                                "Ninguém viu nada."]))
        yield from self.wait(1.6)

    def sc_laser(self):
        self.say(random.choice(["OLHOS LASER!", "pew pew pew", "Ativando visão de calor..."]))
        self.eyes = "big"
        yield from self.wait(0.7)
        self.eyes = "laser"
        x0 = self.cx + self.facing * 90
        x1 = self.cx + self.facing * rnd(320, 650)
        x1 = max(20, min(self.sw - 20, x1))
        ya = self.ground - rnd(60, 260)
        dur, t, marca = 1.6, 0.0, 0.0
        while t < dur:
            t += self.dt
            f = t / dur
            tx = x0 + (x1 - x0) * f
            ty = ya + math.sin(f * math.pi * 3) * 50
            self.laser = (tx, ty)
            for _ in range(2):
                self.add(Particle(tx, ty, rnd(-120, 120), rnd(-200, -40), rnd(0.15, 0.4),
                                  random.choice(["#FFF176", "#FF5252", "#FFFFFF"]), size=self.S * 0.7, grav=600))
            marca += self.dt
            if marca > 0.025:
                marca = 0
                self.add(Particle(tx, ty, 0, 0, 2.5, "#3A2A20", size=self.S * 0.9, shrink=False, layer=0))
            yield
        self.laser = None
        self.eyes = "normal"
        yield from self.wait(0.4)
        self.say(random.choice(["Ops, queimei sua tela.", "Relaxa, isso sai.", "Visão de raio-x? Não, de laser mesmo."]))
        yield from self.wait(2)

    def sc_jetpack(self):
        self.acc.add("jetpack")
        self.say(random.choice(["JETPACK!", "Houston, decolando!", "Até o infinito e... ali."]))
        yield from self.wait(0.6)
        self.flying = True
        pw = W * self.S
        pontos = [(self.x, self.gy - rnd(220, 380))]
        for _ in range(random.randint(2, 3)):
            pontos.append((rnd(0, self.sw - pw), rnd(self.sh * 0.12, self.gy - 160)))
        pontos.append((rnd(0, self.sw - pw), self.gy))
        t = 0.0
        for tx, ty in pontos:
            while True:
                dx, dy = tx - self.x, ty - self.y
                d = math.hypot(dx, dy)
                if d < 4:
                    break
                sp = min(380 * self.dt, d)
                self.x += dx / d * sp
                self.y += dy / d * sp
                if abs(dx) > 2:
                    self.facing = 1 if dx > 0 else -1
                t += self.dt
                self.yoff = math.sin(t * 8) * self.S * 0.6
                fx, fy = self.pt(-0.4, 8.6)
                for _ in range(2):
                    self.add(Particle(fx + rnd(-3, 3), fy, rnd(-25, 25), rnd(160, 280), rnd(0.12, 0.3),
                                      random.choice(FOGO), size=self.S * rnd(0.7, 1.2)))
                yield
        self.y = self.gy
        self.yoff = 0
        self.flying = False
        self.puff(self.cx, self.ground, 10)
        self.acc.discard("jetpack")
        self.say(random.choice(["Pousei com estilo.", "Aterrissagem nota 10.", "Combustível acabou. Ufa."]))
        yield from self.wait(1.8)

    def sc_festa(self):
        self.acc.add("oculos")
        self.say(random.choice(["FESTA!", "Solta o som, DJ!", "Hora da dancinha!"]))
        for _ in range(110):
            self.add(Particle(self.cx + rnd(-380, 380), max(0, self.y - rnd(120, 480)),
                              rnd(-40, 40), rnd(10, 70), rnd(2.5, 4.2), random.choice(CONFETE),
                              size=self.S * rnd(0.8, 1.3), grav=55, shrink=False))
        t, nota = 0.0, 0.0
        while t < 4.5:
            t += self.dt
            self.yoff = -abs(math.sin(t * 10)) * self.S * 2
            self.facing = 1 if int(t * 2.5) % 2 == 0 else -1
            self.arm = "up" if int(t * 5) % 2 == 0 else "down"
            nota += self.dt
            if nota > 0.45:
                nota = 0
                x, y = self.pt(rnd(0, W), -3)
                self.add(FloatText(x, y - 6, random.choice(["♪", "♫"]), color=random.choice(CONFETE),
                                   size=14, vy=-45, life=1.5))
            yield
        self.yoff = 0
        self.arm = "down"
        self.say(random.choice(["Sou estiloso demais.", "Óculos escuros: +10 de carisma."]))
        yield from self.wait(2.5)

    def sc_ovni(self):
        S = self.S
        lado = random.choice([-1, 1])
        ux, uy = (-120 if lado > 0 else self.sw + 120), max(60, self.gy - 300)
        self.ufo = [ux, uy]
        self.eyes = "big"
        self.say("Ué? O que é aquilo?")
        # OVNI chega
        while True:
            dx = self.cx - self.ufo[0]
            if abs(dx) < 4:
                break
            self.ufo[0] += math.copysign(min(420 * self.dt, abs(dx)), dx)
            self.facing = 1 if dx < 0 else -1
            yield
        yield from self.wait(0.4)
        self.beam = True
        yield from self.wait(0.5)
        self.say("AAAAAAH!")
        self.flying = True
        topo = self.ufo[1] + 6 * S - H * S
        t = 0.0
        while self.y > topo + 2:
            t += self.dt
            self.y -= min(140 * self.dt, self.y - topo)
            self.facing = 1 if int(t * 6) % 2 == 0 else -1
            yield
        self.hidden = True
        self.beam = False
        t = 0.0
        while t < 1.4:
            t += self.dt
            self.ufo[1] = uy + math.sin(t * 14) * 3
            yield
        self.ufo[1] = uy
        self.hidden = False
        self.flying = False
        self.vy = 0
        self.eyes = "big"
        yield
        yield from self.wait_ground()
        # OVNI vai embora
        while -150 < self.ufo[0] < self.sw + 150:
            self.ufo[0] += lado * 700 * self.dt
            self.ufo[1] -= 120 * self.dt
            yield
        self.ufo = None
        self.eyes = "normal"
        self.say(random.choice(["...eles me devolveram. Disseram que sou fofo demais.",
                                "Fui abduzido e só ganhei esse adesivo.",
                                "Nunca mais falo disso."]))
        yield from self.wait(2.5)

    def sc_meteoro(self):
        alvo = self.cx
        lado = random.choice([-1, 1])
        m = Meteor(alvo + lado * rnd(350, 600), -60, alvo, self.ground - self.S, self.S)
        self.add(m)
        x, y = self.pt(W / 2, apc.topo(self.ap) - 1)
        self.add(FloatText(x, y - 8, "!", color="#E53935", size=18, vy=-20, life=1.0, shadow=True))
        self.eyes = "big"
        self.facing = lado
        self.say("Hã? O que é aquilo no céu?")
        yield from self.wait(0.5)
        foge = random.random() < 0.55
        if foge:
            self.say("CORRE!")
            destino = self.x - lado * 260
            if destino < 0 or destino > self.sw - W * self.S:
                destino = self.x + lado * 260
            yield from self.walk_to(destino, 280)
            self.facing = 1 if alvo > self.cx else -1
        else:
            self.say("Ah não...")
        while not m.done:
            yield
        if foge:
            self.say("Ufa! Essa foi perto.")
        else:
            self.soot_until = time.monotonic() + 7
            self.vy = -300
            yield
            yield from self.wait_ground()
            self.say(random.choice(["...cof cof. Tô bem.", "Isso foi... revigorante.", "Alguém anotou a placa?"]))
        yield from self.wait(2.2)

    def sc_ninja(self):
        self.say(random.choice(["Modo ninja.", "Você não me vê...", "Técnica secreta!"]))
        yield from self.wait(0.6)
        self.puff(self.cx, self.y + H * self.S / 2)
        self.hidden = True
        yield from self.wait(0.5)
        self.x = rnd(0, self.sw - W * self.S)
        self.puff(self.cx, self.y + H * self.S / 2)
        self.hidden = False
        self.eyes = "happy"
        self.say(random.choice(["Nem me viu.", "Tcharam!", "Ninja de pixel."]))
        yield from self.wait(2)

    # ---------- desenho ----------
    def render(self, now):
        cv = self.cv
        cv.delete("all")
        if self.fullscreen:
            return
        for e in self.effects:
            if getattr(e, "layer", 1) == 0:
                e.draw(cv)
        if self.ufo and self.beam:
            ux, uy = self.ufo
            r = self.S / 4
            cv.create_polygon(ux - 14 * r, uy + 8 * r, ux + 14 * r, uy + 8 * r,
                              ux + 42 * r, self.ground, ux - 42 * r, self.ground,
                              fill="#FFF6A8", outline="")
        for b in self.bolas:
            b.draw(cv)
        for v in list(self.visitantes.values()):
            v.draw(cv, now)
        if self.present and not self.hidden:
            self.draw_pet(now)
            if self.carga and not self.esconde:
                self.draw_envelope()
            elif now < self.prancheta_ate and not self.esconde and not self.carro:
                self.draw_prancheta()
        for e in self.effects:
            if getattr(e, "layer", 1) == 1:
                e.draw(cv)
        for v in list(self.visitantes.values()):
            v.draw_bubble(cv, now)
        if self.present:
            if self.ufo:
                self.draw_ufo(now)
            self.draw_bubble(now)
        else:
            self.draw_casa()

    def draw_casa(self):
        """Casinha que aparece quando o bichinho está em outro PC (clique pra chamar)."""
        cv = self.cv
        x, y, w, h = self.casa_pos()
        s = self.S / 4
        cv.create_rectangle(x, y + h * 0.42, x + w, y + h, fill="#E0B07A", outline="#6B4423", width=2)
        cv.create_polygon(x - 4 * s, y + h * 0.46, x + w / 2, y, x + w + 4 * s, y + h * 0.46,
                          fill="#C0392B", outline="#6B2018", width=2)
        cv.create_rectangle(x + w * 0.38, y + h * 0.62, x + w * 0.62, y + h, fill="#5D3A1A", outline="")
        if self.hit_casa(cursor_pos()):
            onde = self.onde_esta()
            txt = (f"{self.nome} está no PC do {onde}.\nClique pra chamar!" if onde
                   else f"{self.nome} está viajando...")
            tid = cv.create_text(x + w, y - 12, text=txt, font=("Segoe UI", 9), fill="#222222",
                                 anchor="se", justify="right")
            bx1, by1, bx2, by2 = cv.bbox(tid)
            r = cv.create_rectangle(bx1 - 6, by1 - 4, bx2 + 6, by2 + 4, fill="#FFFFFF", outline="#222222", width=2)
            cv.tag_raise(tid, r)

    def draw_pet(self, now):
        cv, S = self.cv, self.S
        mx, my = cursor_pos()
        ex, ey = self.pt(8, 4)
        lx = ((1 if mx > ex else -1) * self.facing) if abs(mx - ex) > 40 else 0
        ly = -1 if my < ey - 150 else 0
        if self.walking:
            fase = int(now * 9) % 2
        else:
            fase = None
        if self.paraquedas:
            self.draw_paraquedas()
        if abs(self.ang) > 0.001:
            # girando: cada "pixel" vira um quadrilátero rotacionado em volta do centro
            ca, sa = math.cos(self.ang), math.sin(self.ang)
            ox = self.x + W * S / 2
            oy = self.y + self.yoff + H * S / 2 - abs(sa) * (W - H) / 2 * S

            def rect(x0, y0, x1, y1, c):
                pts = []
                for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
                    dx, dy = px - ox, py - (self.y + self.yoff + H * S / 2)
                    pts += [ox + dx * ca - dy * sa, oy + dx * sa + dy * ca]
                cv.create_polygon(pts, fill=c, outline="")
        elif self.carro or self.clip_chao:
            # dentro do carro (ou escondido atrás da barra): nada aparece abaixo do corte
            corte = self.ground if self.clip_chao else self.y + self.yoff + 8.5 * S

            def rect(x0, y0, x1, y1, c):
                y1 = min(y1, corte)
                if y1 > y0:
                    cv.create_rectangle(x0, y0, x1, y1, fill=c, outline="")
        else:
            def rect(x0, y0, x1, y1, c):
                cv.create_rectangle(x0, y0, x1, y1, fill=c, outline="")
        apc.desenhar(rect, self.x, self.y, S, self.ap, facing=self.facing, yoff=self.yoff, sit=self.sit,
                     walk_phase=fase, eyes="big" if (self.rolando or abs(self.ang) > 0.001) and
                     self.eyes == "normal" else self.eyes,
                     arm="up" if self.paraquedas else self.arm, acc=self.acc, look=(lx, ly),
                     blink=now < self.blink_until, soot=now < self.soot_until)
        if self.carro:
            self.draw_carro(now)

        # laser
        if self.laser:
            tx, ty = self.laser
            for c in (5, 11):
                x, y = self.pt(c, 4)
                cv.create_line(x, y, tx, ty, fill="#FF1744", width=max(3, S))
                cv.create_line(x, y, tx, ty, fill="#FFF59D", width=max(1, S // 3))

        # bazuca
        if "bazuca" in self.acc and self.aim:
            px, py, a = self.muzzle()
            cv.create_polygon(rot_rect(px, py, a, -3.6 * S, 6.0 * S, 1.15 * S), fill="#5B6B2E", outline="#2F3818")
            cv.create_polygon(rot_rect(px, py, a, -4.1 * S, -3.4 * S, 1.35 * S), fill="#333333", outline="")
            cv.create_polygon(rot_rect(px, py, a, 5.4 * S, 6.3 * S, 1.4 * S), fill="#2A2A2A", outline="")
            cv.create_polygon(rot_rect(px, py, a, 1.2 * S, 2.0 * S, 1.2 * S), fill="#C9A227", outline="")
            sx = px + math.cos(a) * 0.5 * S + math.sin(a) * 1.4 * S
            sy = py + math.sin(a) * 0.5 * S - math.cos(a) * 1.4 * S
            cv.create_rectangle(sx - S * 0.4, sy - S * 0.4, sx + S * 0.4, sy + S * 0.4, fill="#222", outline="")
            hx, hy = self.pt(15.5, 6.1)
            cv.create_rectangle(hx - S * 0.9, hy - S * 0.7, hx + S * 0.9, hy + S * 0.7,
                                fill=self.ap["cor"], outline="")

    def draw_paraquedas(self):
        cv, S = self.cv, self.S
        k = self.pq_open
        cx = self.x + W * S / 2 + math.sin(self.pq_t * 1.6) * 2.5 * S * k
        base = self.y + self.yoff + apc.topo(self.ap) * S - 5 * S * k
        lw, h = 13 * S * (0.3 + 0.7 * k), 8 * S * k
        cor = self.ap["cor_chapeu"]
        # cordinhas até as mãos
        maos = [self.pt(0.6, 5), self.pt(15.4, 5)]
        for i, fx in enumerate((-1, -0.45, 0.45, 1)):
            mx, my = maos[0] if fx < 0 else maos[1]
            if self.facing == -1:
                mx, my = maos[1] if fx < 0 else maos[0]
            cv.create_line(cx + fx * lw, base, mx, my, fill="#6D6D6D", width=1)
        # cúpula listrada
        for i in range(4):
            cv.create_arc(cx - lw, base - h, cx + lw, base + h, start=i * 45, extent=45, style="pieslice",
                          fill=cor if i % 2 == 0 else "#FFFFFF", outline="#3A2A40", width=1)
        cv.create_line(cx - lw, base, cx + lw, base, fill="#3A2A40", width=2)

    def draw_carro(self, now):
        cv, S = self.cv, self.S

        def caixa(cx, cy, w, h, cor, borda="#2A1A1A"):
            px = self.x + (cx if self.facing == 1 else W - cx - w) * S
            py = self.y + self.yoff + cy * S
            cv.create_rectangle(px, py, px + w * S, py + h * S, fill=cor, outline=borda)

        c = self.carro_cor
        escura = apc.mix(c, "#000000", 0.25)
        caixa(16.2, 2.0, 0.9, 4.2, "#BDE6FF", "#4A6A80")      # para-brisa
        caixa(-3, 5.6, 4.2, 1.5, c)                           # traseira
        caixa(16, 5.8, 4.2, 1.4, c)                           # capô
        caixa(-3.2, 6.8, 23.6, 3.0, c)                        # lataria
        caixa(-3.2, 7.9, 23.6, 0.5, "#FFFFFF", "")            # faixa
        caixa(19.7, 7.0, 0.8, 0.9, "#FFF59D", "")             # farol
        caixa(-3.4, 7.0, 0.6, 0.9, "#FF5252", "")             # lanterna
        caixa(-3.2, 9.4, 23.6, 0.4, escura, "")               # para-choque
        caixa(-2.0, 9.8, 21.0, 1.0, "#3A3A3A", "")            # assoalho (esconde a barriga)
        for rx in (1.5, 15.5):
            wx, wy = self.pt(rx, 9.6, body=False)
            r = 1.45 * S
            cv.create_oval(wx - r, wy - r, wx + r, wy + r, fill="#2B2B2B", outline="#111111")
            cv.create_oval(wx - r * 0.45, wy - r * 0.45, wx + r * 0.45, wy + r * 0.45, fill="#BDBDBD", outline="")
            a = self.roda_ang * self.facing
            cv.create_line(wx - math.cos(a) * r * 0.8, wy - math.sin(a) * r * 0.8,
                           wx + math.cos(a) * r * 0.8, wy + math.sin(a) * r * 0.8, fill="#777777", width=2)

    def draw_ufo(self, now):
        cv = self.cv
        ux, uy = self.ufo
        r = self.S / 4
        cv.create_oval(ux - 16 * r, uy - 18 * r, ux + 16 * r, uy + 4 * r, fill="#9EE7FF", outline="#3C8DAD", width=2)
        cv.create_oval(ux - 44 * r, uy - 6 * r, ux + 44 * r, uy + 12 * r, fill="#A9A9B8", outline="#4D4D5C", width=2)
        cv.create_oval(ux - 30 * r, uy + 5 * r, ux + 30 * r, uy + 16 * r, fill="#7D7D8C", outline="")
        for i, off in enumerate((-30, -10, 10, 30)):
            on = (int(now * 6) + i) % 2 == 0
            cor = "#FFEB3B" if on else "#FF5252"
            cv.create_oval(ux + off * r - 4 * r, uy + 1 * r, ux + off * r + 4 * r, uy + 7 * r, fill=cor, outline="")

    def draw_bubble(self, now):
        if not self.bubble or self.hidden:
            if self.bubble and now > self.bubble[1]:
                self.bubble = None
            return
        text, until = self.bubble[:2]
        larg = self.bubble[2] if len(self.bubble) > 2 else 240
        if now > until:
            self.bubble = None
            return
        hx = self.x + W * self.S / 2
        hy = self.y + self.yoff - 6 + (apc.topo(self.ap) + (apc.SIT_DY if self.sit else 0)) * self.S
        if self.paraquedas:  # fala acima do paraquedas
            hy -= 14 * self.S * self.pq_open
        balao(self.cv, self.sw, text, larg, hx, hy, self.y + self.yoff + H * self.S + 10)


def balao(cv, sw, text, larg, hx, hy, pes):
    """Balão de fala com setinha apontando pra cabeça (ou pros pés, se não couber em cima)."""
    tid = cv.create_text(hx, hy - 6, text=text, font=("Segoe UI", 10), fill="#222222",
                         width=larg, anchor="s", justify="left" if larg > 240 else "center")
    x1, y1, x2, y2 = cv.bbox(tid)
    pad = 8
    dx = 0
    if x1 - pad < 4:
        dx = 4 - (x1 - pad)
    elif x2 + pad > sw - 4:
        dx = (sw - 4) - (x2 + pad)
    embaixo = y1 - pad < 4
    dy = (pes + pad) - y1 if embaixo else 0
    if dx or dy:
        cv.move(tid, dx, dy)
        x1, y1, x2, y2 = x1 + dx, y1 + dy, x2 + dx, y2 + dy
    bx1, by1, bx2, by2 = x1 - pad, y1 - pad + 2, x2 + pad, y2 + pad - 2
    rr = 8
    pts = [bx1 + rr, by1, bx2 - rr, by1, bx2, by1, bx2, by1 + rr, bx2, by2 - rr, bx2, by2,
           bx2 - rr, by2, bx1 + rr, by2, bx1, by2, bx1, by2 - rr, bx1, by1 + rr, bx1, by1]
    cv.create_polygon(pts, smooth=True, fill="#FFFFFF", outline="#222222", width=2)
    tx = max(bx1 + 12, min(bx2 - 12, hx))
    if embaixo:
        cv.create_polygon(tx - 6, by1 + 1, tx + 6, by1 + 1, tx, by1 - 8, fill="#FFFFFF", outline="")
        cv.create_line(tx - 6, by1, tx, by1 - 8, tx + 6, by1, fill="#222222", width=2)
    else:
        cv.create_polygon(tx - 6, by2 - 1, tx + 6, by2 - 1, tx, by2 + 8, fill="#FFFFFF", outline="")
        cv.create_line(tx - 6, by2, tx, by2 + 8, tx + 6, by2, fill="#222222", width=2)
    cv.tag_raise(tid)


def main():
    mutex = None
    if not os.environ.get("BITU_SEM_MUTEX"):
        mutex = kernel32.CreateMutexW(None, False, "Local\\BituBichinhoDeTela")
        if ctypes.get_last_error() == 183:  # já está rodando
            return
    root = tk.Tk()
    root.title("Bichinho de tela")
    pet = Pet(root)
    try:
        root.mainloop()
    finally:
        if pet.bandeja:
            pet.bandeja.remover()
    del mutex


if __name__ == "__main__":
    main()
