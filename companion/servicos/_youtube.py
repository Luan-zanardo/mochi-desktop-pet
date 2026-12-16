"""Peças do plugin "Música do YouTube": busca, navegador invisível e controle do player.

Como funciona:
- Busca: lê a página pública de resultados do YouTube (a mesma que o navegador abriria) e pega o
  primeiro vídeo. Não usa conta nem chave de API.
- Player: abre o Chrome (ou o Edge) com um perfil SÓ DO MOCHI, numa janela totalmente transparente,
  que deixa os cliques passarem e não aparece na barra de tarefas nem no Alt+Tab. A música toca de verdade
  nessa janela, com o mix do YouTube ("list=RD<id>"), que segue tocando sozinho.
- Controle: pelo protocolo de depuração do próprio navegador (DevTools), só em 127.0.0.1 e só nesse
  perfil separado (sem nenhuma conta logada). É assim que o Mochi pausa, pula de música, clica no botão
  "Pular" das propagandas e lê o nome da música.

Limitações honestas: propagandas que não têm botão "Pular" não são puladas (seria bloquear anúncio,
o que vai contra os termos do YouTube); o Mochi só tira o som delas, se você quiser. Se o YouTube mudar
a página, a busca ou o botão de pular podem parar de funcionar até o Mochi ser atualizado.
"""
import base64
import ctypes
import json
import os
import re
import socket
import struct
import subprocess
import time
import urllib.parse
import urllib.request
from ctypes import wintypes

from . import _win

AGENTE = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
          "Chrome/131.0.0.0 Safari/537.36")
SO_VIDEOS = "EgIQAQ=="  # filtro "Tipo: vídeo" da busca do YouTube
ID_OK = re.compile(r"^[A-Za-z0-9_-]{11}$")


# ======================= BUSCA =======================
def _textos(o):
    if not isinstance(o, dict):
        return ""
    if "simpleText" in o:
        return o["simpleText"]
    return "".join(r.get("text", "") for r in o.get("runs", []))


def ler_resultados(html, limite=5):
    """Da página de resultados, devolve [{"id", "titulo", "canal", "duracao"}] (só vídeos comuns)."""
    m = re.search(r"var ytInitialData\s*=\s*(\{.*?\});\s*</script>", html, re.S)
    if not m:
        return []
    try:
        dados = json.loads(m.group(1))
    except ValueError:
        return []
    saida = []

    def andar(o):
        if len(saida) >= limite:
            return
        if isinstance(o, dict):
            v = o.get("videoRenderer")
            if isinstance(v, dict) and ID_OK.match(str(v.get("videoId", ""))):
                # ao vivo não tem duração: fica de fora (não acaba nunca e não segue o mix)
                if v.get("lengthText"):
                    saida.append({"id": v["videoId"], "titulo": _textos(v.get("title")),
                                  "canal": _textos(v.get("ownerText")), "duracao": _textos(v.get("lengthText"))})
                return
            for x in o.values():
                andar(x)
        elif isinstance(o, list):
            for x in o:
                andar(x)

    andar(dados)
    return saida


def buscar(termo, limite=5, timeout=10, abrir=None):
    termo = (termo or "").strip()[:150]
    if not termo:
        return []
    url = "https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": termo, "sp": SO_VIDEOS})
    req = urllib.request.Request(url, headers={"User-Agent": AGENTE, "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.5"})
    abrir = abrir or urllib.request.urlopen
    with abrir(req, timeout=timeout) as r:
        html = r.read(4_000_000).decode("utf-8", "replace")
    return ler_resultados(html, limite)


def url_do_mix(video_id):
    """Vídeo + o mix automático dele (o YouTube monta a playlist e segue tocando)."""
    if not ID_OK.match(video_id or ""):
        raise ValueError("id de vídeo inválido")
    return f"https://www.youtube.com/watch?v={video_id}&list=RD{video_id}"


# ======================= NAVEGADOR =======================
def achar_navegador(preferencia="auto"):
    """Caminho do Chrome ou do Edge (Edge vem em todo Windows 10/11)."""
    pf = [os.environ.get(k, "") for k in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")]
    chrome = [os.path.join(p, "Google", "Chrome", "Application", "chrome.exe") for p in pf if p]
    edge = [os.path.join(p, "Microsoft", "Edge", "Application", "msedge.exe") for p in pf if p]
    ordem = {"chrome": chrome, "edge": edge}.get(preferencia, chrome + edge)
    for c in ordem:
        if os.path.isfile(c):
            return c
    return ""


class CDP:
    """Cliente mínimo do protocolo DevTools (WebSocket), só com o que o player precisa."""

    def __init__(s, ws_url, timeout=5):
        if not ws_url.startswith("ws://127.0.0.1:"):
            raise ValueError("só conecta no próprio PC")
        resto = ws_url[len("ws://"):]
        host, caminho = resto.split("/", 1)
        h, p = host.split(":")
        s.sock = socket.create_connection((h, int(p)), timeout=timeout)
        chave = base64.b64encode(os.urandom(16)).decode()
        s.sock.sendall((f"GET /{caminho} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\n"
                        f"Connection: Upgrade\r\nSec-WebSocket-Key: {chave}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            parte = s.sock.recv(4096)
            if not parte:
                raise ConnectionError("navegador fechou a conexão")
            buf += parte
        if b" 101 " not in buf.split(b"\r\n", 1)[0]:
            raise ConnectionError("navegador recusou a conexão")
        s._sobra = buf.split(b"\r\n\r\n", 1)[1]
        s._id = 0

    def _ler(s, n):
        d = s._sobra[:n]
        s._sobra = s._sobra[n:]
        while len(d) < n:
            parte = s.sock.recv(n - len(d))
            if not parte:
                raise ConnectionError("navegador fechou a conexão")
            d += parte
        return d

    def _enviar(s, dados):
        n = len(dados)
        if n < 126:
            cab = bytes([0x81, 0x80 | n])
        elif n < 65536:
            cab = bytes([0x81, 0x80 | 126]) + struct.pack(">H", n)
        else:
            cab = bytes([0x81, 0x80 | 127]) + struct.pack(">Q", n)
        masc = os.urandom(4)
        s.sock.sendall(cab + masc + bytes(b ^ masc[i % 4] for i, b in enumerate(dados)))

    def _quadro(s):
        b1, b2 = s._ler(2)
        n = b2 & 127
        if n == 126:
            n = struct.unpack(">H", s._ler(2))[0]
        elif n == 127:
            n = struct.unpack(">Q", s._ler(8))[0]
        if b2 & 0x80:
            s._ler(4)  # servidor não deveria mascarar; ignora
        return b1 & 0x0F, s._ler(n)

    def chamar(s, metodo, **params):
        s._id += 1
        meu = s._id
        s._enviar(json.dumps({"id": meu, "method": metodo, "params": params}).encode())
        partes = b""
        while True:
            op, dados = s._quadro()
            if op == 8:
                raise ConnectionError("navegador fechou a conexão")
            if op == 9:  # ping
                continue
            partes += dados
            if op == 0 or op in (1, 2):
                try:
                    msg = json.loads(partes)
                except ValueError:
                    continue  # quadro em pedaços
                partes = b""
                if msg.get("id") == meu:
                    if "error" in msg:
                        raise RuntimeError(msg["error"].get("message", "erro do navegador"))
                    return msg.get("result", {})

    def avaliar(s, expr):
        r = s.chamar("Runtime.evaluate", expression=expr, returnByValue=True)
        if "exceptionDetails" in r:
            raise RuntimeError("erro no script da página")
        return r.get("result", {}).get("value")

    def fechar(s):
        try:
            s.sock.close()
        except OSError:
            pass


# ---- janela invisível ----
user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowLongW.restype = ctypes.c_long
user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
user32.SetLayeredWindowAttributes.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_ubyte, wintypes.DWORD]
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, wintypes.UINT]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.GetForegroundWindow.restype = wintypes.HWND
_ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
GWL_EXSTYLE = -20
WS_EX_LAYERED, WS_EX_TRANSPARENT, WS_EX_TOOLWINDOW, WS_EX_APPWINDOW, WS_EX_NOACTIVATE = (
    0x80000, 0x20, 0x80, 0x40000, 0x08000000)
INVISIVEL = WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE


def janelas_do_processo(pid):
    saida = []

    def cb(h, _):
        if user32.IsWindowVisible(h) and _win.pid_da_janela(h) == pid:
            saida.append(h)
        return True

    user32.EnumWindows(_ENUM(cb), 0)
    return saida


def tornar_invisivel(hwnd):
    """Janela 100% transparente, que deixa o mouse passar, fora da barra de tarefas e do Alt+Tab.
    Ela continua "aberta" para o navegador (se estivesse escondida/minimizada, o vídeo travaria)."""
    ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    if (ex & INVISIVEL) == INVISIVEL:
        return False
    user32.ShowWindow(hwnd, 0)  # tira da barra de tarefas antes de trocar o estilo
    user32.SetWindowLongW(hwnd, GWL_EXSTYLE, (ex | INVISIVEL) & ~WS_EX_APPWINDOW)
    user32.SetLayeredWindowAttributes(hwnd, 0, 0, 2)  # LWA_ALPHA = 0
    # volta pra dentro da tela (abriu lá fora para não piscar), atrás de tudo, sem pegar o foco
    user32.SetWindowPos(hwnd, wintypes.HWND(1), 0, 0, 640, 400, 0x0010 | 0x0040)  # NOACTIVATE|SHOWWINDOW
    return True


def processo_vivo(pid):
    if not pid:
        return False
    return bool(_win.caminho_processo(pid))


class Player:
    """Um navegador invisível tocando YouTube. Todos os métodos rodam na thread do plugin."""

    PERFIL_PADRAO = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Mochi", "youtube")

    def __init__(s, perfil=None, navegador="auto"):
        s.perfil = perfil or s.PERFIL_PADRAO
        s.preferencia = navegador
        s.proc = None
        s.pid = 0
        s.cdp = None
        s._mudo_por_nos = False
        s._volume, s._volume_ok = 60, False

    # ---------- abrir / fechar ----------
    @property
    def aberto(s):
        return s.proc is not None and s.proc.poll() is None

    def _arq_pid(s):
        return os.path.join(s.perfil, "mochi.pid")

    def _matar_sobras(s):
        """Se o Mochi fechou sem desligar o player (queda, desligamento), fecha o navegador que sobrou."""
        try:
            with open(s._arq_pid()) as f:
                velho = int(f.read().strip() or 0)
        except (OSError, ValueError):
            return
        exe = os.path.basename(_win.caminho_processo(velho)).lower() if velho else ""
        if exe in ("chrome.exe", "msedge.exe"):
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(velho)], capture_output=True,
                           creationflags=0x08000000)
            time.sleep(0.5)

    def abrir(s, url, volume=60):
        if s.aberto and s._conectar():
            s.cdp.chamar("Page.navigate", url=url)
            s._mudo_por_nos = False
            s._volume = volume
            s._volume_ok = False
            return
        s.fechar()
        exe = achar_navegador(s.preferencia)
        if not exe:
            raise FileNotFoundError("Não achei o Google Chrome nem o Microsoft Edge neste PC.")
        os.makedirs(s.perfil, exist_ok=True)
        s._matar_sobras()
        try:
            os.remove(os.path.join(s.perfil, "DevToolsActivePort"))
        except OSError:
            pass
        foco = user32.GetForegroundWindow()
        args = [exe, f"--user-data-dir={s.perfil}", "--remote-debugging-port=0",
                "--remote-debugging-address=127.0.0.1", "--no-first-run", "--no-default-browser-check",
                "--disable-sync", "--autoplay-policy=no-user-gesture-required",
                # janela invisível não pode ser tratada como "escondida", senão o vídeo para
                "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
                "--disable-background-timer-throttling", "--disable-features=CalculateNativeWinOcclusion",
                "--window-position=-32000,-32000", "--window-size=640,400", f"--app={url}"]
        s.proc = subprocess.Popen(args, creationflags=0x08000000)
        s.pid = s.proc.pid
        with open(s._arq_pid(), "w") as f:
            f.write(str(s.pid))
        s._volume, s._volume_ok = volume, False
        fim = time.monotonic() + 15
        escondeu = False
        while time.monotonic() < fim and s.aberto:
            if s.esconder():
                escondeu = True
            if escondeu and s._conectar():
                break
            time.sleep(0.1)
        if foco:
            user32.SetForegroundWindow(foco)  # devolve o foco pra quem estava usando
        if not s.aberto:
            raise RuntimeError("O navegador fechou logo depois de abrir.")
        if not s.cdp:
            s.fechar()
            raise RuntimeError("O navegador abriu, mas não respondeu.")

    def esconder(s):
        """Deixa invisível qualquer janela nova do navegador. Devolve True se há alguma janela."""
        js = janelas_do_processo(s.pid)
        for h in js:
            tornar_invisivel(h)
        return bool(js)

    def _conectar(s):
        if s.cdp:
            return True
        try:
            with open(os.path.join(s.perfil, "DevToolsActivePort")) as f:
                porta = int(f.readline().strip())
            alvos = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{porta}/json/list", timeout=2).read())
        except (OSError, ValueError):
            return False
        for a in alvos:
            if a.get("type") == "page" and "youtube.com" in a.get("url", ""):
                try:
                    s.cdp = CDP(a["webSocketDebuggerUrl"])
                    return True
                except (OSError, ValueError, KeyError):
                    return False
        return False

    def fechar(s):
        if s.cdp:
            try:
                s.cdp.chamar("Browser.close")
            except Exception:
                pass
            s.cdp.fechar()
            s.cdp = None
        if s.proc is not None:
            try:
                s.proc.wait(3)
            except subprocess.TimeoutExpired:
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(s.pid)], capture_output=True,
                               creationflags=0x08000000)
            s.proc = None
        try:
            os.remove(s._arq_pid())
        except OSError:
            pass
        s.pid = 0

    # ---------- controle ----------
    JS_ESTADO = r"""(()=>{const p=document.getElementById('movie_player');
if(!p||!p.getPlayerState)return {ok:false};
const ad=p.classList.contains('ad-showing');let pular=null;
if(ad){const b=document.querySelector('.ytp-skip-ad-button,.ytp-ad-skip-button,.ytp-ad-skip-button-modern');
 if(b&&b.offsetParent!==null){const r=b.getBoundingClientRect();if(r.width>0)pular=[r.x+r.width/2,r.y+r.height/2];}}
const d=p.getVideoData?p.getVideoData():{};
return {ok:true,estado:p.getPlayerState(),ad:ad,pular:pular,mudo:p.isMuted(),volume:p.getVolume(),
 titulo:(d&&d.title)||'',autor:(d&&d.author)||'',id:(d&&d.video_id)||''};})()"""

    def _js(s, expr):
        if not s._conectar():
            raise ConnectionError("sem conexão com o navegador")
        try:
            return s.cdp.avaliar(expr)
        except (OSError, ConnectionError):
            s.cdp.fechar()
            s.cdp = None
            raise

    def _clicar(s, x, y):
        """Clique de verdade (como o do mouse) dentro da página invisível."""
        for tipo in ("mousePressed", "mouseReleased"):
            s.cdp.chamar("Input.dispatchMouseEvent", type=tipo, x=x, y=y, button="left", clickCount=1)

    def estado(s, pular_anuncio=True, silenciar_anuncio=True):
        """Lê o player e cuida das propagandas. Devolve dict (ou None se a página ainda não carregou)."""
        s.esconder()
        e = s._js(s.JS_ESTADO)
        if not e or not e.get("ok"):
            return None
        e["pulou"] = False
        if e["ad"]:
            if pular_anuncio and e.get("pular"):
                s._clicar(*e["pular"])
                e["pulou"] = True
            if silenciar_anuncio and not e["mudo"]:
                s._js("document.getElementById('movie_player').mute()")
                s._mudo_por_nos = True
        else:
            if s._mudo_por_nos:
                s._js("document.getElementById('movie_player').unMute()")
                s._mudo_por_nos = False
                e["mudo"] = False
            if not s._volume_ok and e["estado"] in (1, 2, 3):
                s._js(f"document.getElementById('movie_player').setVolume({int(s._volume)})")
                s._volume_ok = True
        return e

    def pausar(s):
        s._js("document.getElementById('movie_player').pauseVideo()")

    def continuar(s):
        s._js("document.getElementById('movie_player').playVideo()")

    def proxima(s):
        s._js("document.getElementById('movie_player').nextVideo()")

    def volume(s, v):
        s._volume = max(0, min(100, int(v)))
        s._js(f"document.getElementById('movie_player').setVolume({s._volume})")
