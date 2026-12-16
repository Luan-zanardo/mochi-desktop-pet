"""Peças do plugin "Música do YouTube": busca, navegador invisível e controle do player.

Como funciona:
- Busca: lê a página pública de resultados do YouTube (a mesma que o navegador abriria) e pega o
  primeiro vídeo. Não usa conta nem chave de API.
- Player: abre o Chrome (ou o Edge) com um perfil SÓ DO MOCHI, numa janela totalmente transparente,
  que deixa os cliques passarem e não aparece na barra de tarefas nem no Alt+Tab. A música toca de verdade
  nessa janela, com o mix do YouTube ("list=RD<id>"), que segue tocando sozinho.
- Controle: sem nenhuma ferramenta de automação. Pausar, continuar e próxima são os comandos de mídia do
  Windows (WM_APPCOMMAND) mandados só para a janela do Mochi; o nome da música vem do título da janela;
  "está tocando?" vem do medidor de som do Windows (_audio.py).

Por que não usar o DevTools (depuração remota)? Testado em 12/2026: com o navegador aberto com
--remote-debugging-port (ou -pipe), o YouTube corta o vídeo depois de ~40-80 s com "Algo deu errado"
(proteção de streaming, erro ump.spsrejectfailure), mesmo sem nenhum comando. Sem essa opção, toca normal.
Sem DevTools o Mochi não enxerga a página, então não pula nem silencia propagandas.
"""
import ctypes
import json
import os
import re
import subprocess
import time
import urllib.parse
import urllib.request
from ctypes import wintypes

from . import _audio, _win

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
    for tentativa in range(3):  # às vezes o YouTube devolve uma página sem os resultados: tenta de novo
        with abrir(req, timeout=timeout) as r:
            html = r.read(4_000_000).decode("utf-8", "replace")
        achados = ler_resultados(html, limite)
        if achados:
            return achados
        if tentativa < 2:
            time.sleep(1 + tentativa)
    return []


def url_do_mix(video_id, inicio=0, lista=None):
    """Vídeo + o mix automático dele (o YouTube monta a playlist e segue tocando).
    inicio: segundo onde começar (para retomar depois de uma queda)."""
    if not ID_OK.match(video_id or ""):
        raise ValueError("id de vídeo inválido")
    lista = lista or f"RD{video_id}"
    if not re.match(r"^[A-Za-z0-9_-]{2,64}$", lista):
        raise ValueError("lista inválida")
    url = f"https://www.youtube.com/watch?v={video_id}&list={lista}"
    return url + (f"&t={int(inicio)}s" if inicio and inicio > 0 else "")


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
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.FindWindowExW.restype = wintypes.HWND
user32.MapVirtualKeyW.argtypes = [wintypes.UINT, wintypes.UINT]
_ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
GWL_EXSTYLE = -20
WS_EX_LAYERED, WS_EX_TRANSPARENT, WS_EX_TOOLWINDOW, WS_EX_APPWINDOW, WS_EX_NOACTIVATE = (
    0x80000, 0x20, 0x80, 0x40000, 0x08000000)
INVISIVEL = WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
WM_APPCOMMAND, WM_CLOSE = 0x0319, 0x0010
CMD_PROXIMA = 11  # comando de mídia "próxima faixa" (o Chrome atende mesmo com a janela invisível)
WM_KEYDOWN, WM_KEYUP, WM_CHAR = 0x0100, 0x0101, 0x0102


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
    user32.SetWindowPos(hwnd, wintypes.HWND(1), 0, 0, 800, 500, 0x0010 | 0x0040)  # NOACTIVATE|SHOWWINDOW
    return True


def processo_vivo(pid):
    if not pid:
        return False
    return bool(_win.caminho_processo(pid))


def limpar_titulo(t):
    """'(2) Coldplay - Yellow (Official Video) - YouTube' -> 'Coldplay - Yellow (Official Video)'."""
    t = re.sub(r"^\(\d+\)\s*", "", (t or "").strip())
    t = re.sub(r"\s*[-–]\s*YouTube$", "", t)
    if t.lower() in ("youtube", "") or t.startswith("www.youtube.com"):
        return ""
    return t


class Player:
    """Um navegador invisível tocando YouTube. Todos os métodos rodam na thread do plugin."""

    PERFIL_PADRAO = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Mochi", "youtube")
    LIMIAR_SOM = 0.002  # pico abaixo disso = silêncio

    def __init__(s, perfil=None, navegador="auto"):
        s.perfil = perfil or s.PERFIL_PADRAO
        s.preferencia = navegador
        s.proc = None
        s.pid = 0
        s._familia = set()
        s._familia_em = 0.0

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
            fim = time.monotonic() + 5  # espera fechar de verdade, senão o novo se junta ao que está morrendo
            while processo_vivo(velho) and time.monotonic() < fim:
                time.sleep(0.1)
            time.sleep(0.3)

    def abrir(s, url):
        """Abre (ou reabre) o player tocando essa URL. Trocar de música = fechar e abrir de novo."""
        s.fechar()
        exe = achar_navegador(s.preferencia)
        if not exe:
            raise FileNotFoundError("Não achei o Google Chrome nem o Microsoft Edge neste PC.")
        os.makedirs(s.perfil, exist_ok=True)
        s._matar_sobras()
        foco = user32.GetForegroundWindow()
        # Nada de --remote-debugging-*: com isso o YouTube corta o vídeo (ver o topo do arquivo).
        args = [exe, f"--user-data-dir={s.perfil}", "--no-first-run", "--no-default-browser-check",
                "--disable-sync", "--autoplay-policy=no-user-gesture-required",
                # janela invisível não pode ser tratada como "escondida", senão o vídeo para
                "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
                "--disable-background-timer-throttling", "--disable-features=CalculateNativeWinOcclusion",
                "--window-position=-32000,-32000", "--window-size=800,500", f"--app={url}"]
        s.proc = subprocess.Popen(args, creationflags=0x08000000)
        s.pid = s.proc.pid
        s._familia, s._familia_em = set(), 0.0
        with open(s._arq_pid(), "w") as f:
            f.write(str(s.pid))
        fim = time.monotonic() + 15
        while time.monotonic() < fim and s.aberto:
            if s.esconder():
                break
            time.sleep(0.1)
        if foco:
            user32.SetForegroundWindow(foco)  # devolve o foco pra quem estava usando
        if not s.aberto:
            raise RuntimeError("O navegador fechou logo depois de abrir.")

    def esconder(s):
        """Deixa invisível qualquer janela nova do navegador. Devolve True se há alguma janela."""
        js = janelas_do_processo(s.pid)
        for h in js:
            tornar_invisivel(h)
        return bool(js)

    def _janela(s):
        js = janelas_do_processo(s.pid) if s.pid else []
        return js[0] if js else None

    def fechar(s):
        if s.proc is not None:
            h = s._janela()
            if h:
                user32.PostMessageW(h, WM_CLOSE, 0, 0)  # fecha educadamente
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

    # ---------- leitura ----------
    def _processos(s):
        agora = time.monotonic()
        if agora - s._familia_em > 5:  # o processo de áudio do navegador pode nascer depois
            s._familia, s._familia_em = _audio.familia(s.pid), agora
        return s._familia

    def estado(s):
        """{"titulo", "som", "pico"}: o que a janela mostra e se está saindo som agora."""
        s.esconder()
        h = s._janela()
        pico = _audio.pico(s._processos()) if s.pid else None
        return {"titulo": limpar_titulo(_win.titulo(h)) if h else "", "som": bool(pico and pico > s.LIMIAR_SOM),
                "pico": pico}

    # ---------- controle (comandos de mídia só para a janela do Mochi) ----------
    def _comando(s, cmd):
        h = s._janela()
        if not h:
            raise ConnectionError("sem janela do player")
        user32.SendMessageW(h, WM_APPCOMMAND, h, cmd << 16)

    def alternar(s):
        """Play/pause pela tecla "k" do YouTube, entregue só à página do player (não mexe no seu teclado).
        (O comando de mídia play/pause pausa, mas o Chrome não retoma com ele numa janela invisível.)
        Quem chama decide quando usar, olhando o medidor de som (estado()["som"])."""
        h = s._janela()
        if not h:
            raise ConnectionError("sem janela do player")
        alvo = user32.FindWindowExW(h, None, "Chrome_RenderWidgetHostHWND", None) or h
        sc = user32.MapVirtualKeyW(0x4B, 0) << 16
        user32.PostMessageW(alvo, WM_KEYDOWN, 0x4B, 1 | sc)
        user32.PostMessageW(alvo, WM_CHAR, ord("k"), 1 | sc)
        user32.PostMessageW(alvo, WM_KEYUP, 0x4B, 1 | sc | (0xC0 << 24))

    def proxima(s):
        s._comando(CMD_PROXIMA)
