"""Integração do bichinho com o Jira.

- Busca as tarefas atribuídas à pessoa (Jira Cloud: e-mail + token de API;
  Jira Server/Data Center: token pessoal, sem e-mail).
- O token fica guardado no Gerenciador de Credenciais do Windows, nunca no
  bitu_config.json.
- Os dados do Jira ficam só neste PC: nada disso vai pela rede do bichinho.
"""
import base64
import ctypes
import datetime
import json
import queue
import random
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from ctypes import wintypes

import tkinter as tk
from tkinter import ttk

JQL_PADRAO = "assignee = currentUser() AND statusCategory != Done ORDER BY duedate ASC, priority DESC"
LINK_TOKEN = "https://id.atlassian.com/manage-profile/security/api-tokens"
CAMPOS = "summary,status,duedate,priority,project,updated,created,assignee"

# ======================= cofre do Windows =======================
_ALVO = "BituBichinho:Jira"
_advapi = ctypes.WinDLL("advapi32", use_last_error=True)


class _CRED(ctypes.Structure):
    _fields_ = [("Flags", wintypes.DWORD), ("Type", wintypes.DWORD), ("TargetName", wintypes.LPWSTR),
                ("Comment", wintypes.LPWSTR), ("LastWritten", wintypes.FILETIME),
                ("CredentialBlobSize", wintypes.DWORD), ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
                ("Persist", wintypes.DWORD), ("AttributeCount", wintypes.DWORD),
                ("Attributes", ctypes.c_void_p), ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR)]


_advapi.CredWriteW.argtypes = [ctypes.POINTER(_CRED), wintypes.DWORD]
_advapi.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                              ctypes.POINTER(ctypes.POINTER(_CRED))]
_advapi.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
_advapi.CredFree.argtypes = [ctypes.c_void_p]


def guardar_token(token, usuario=""):
    blob = token.encode("utf-8")
    buf = (ctypes.c_ubyte * len(blob)).from_buffer_copy(blob)
    c = _CRED(Type=1, TargetName=_ALVO, CredentialBlobSize=len(blob),
              CredentialBlob=ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte)),
              Persist=2, UserName=usuario or "bitu")
    if not _advapi.CredWriteW(ctypes.byref(c), 0):
        raise OSError(ctypes.get_last_error(), "Não consegui guardar o token no Windows")


def ler_token():
    p = ctypes.POINTER(_CRED)()
    if not _advapi.CredReadW(_ALVO, 1, 0, ctypes.byref(p)):
        return None
    try:
        c = p.contents
        return bytes(c.CredentialBlob[:c.CredentialBlobSize]).decode("utf-8")
    finally:
        _advapi.CredFree(p)


def apagar_token():
    _advapi.CredDeleteW(_ALVO, 1, 0)


# ======================= cliente do Jira =======================
class ErroJira(Exception):
    pass


def normalizar_site(site):
    site = (site or "").strip().rstrip("/")
    if site and "://" not in site:
        site = "https://" + site
    return site


def _site_seguro(site):
    u = urllib.parse.urlparse(site)
    if u.scheme == "https":
        return True
    return u.scheme == "http" and u.hostname in ("localhost", "127.0.0.1", "::1")


class Cliente:
    def __init__(s, site, email, token):
        s.site = normalizar_site(site)
        s.email = (email or "").strip()
        s.token = (token or "").strip()
        s.jql = JQL_PADRAO  # sempre só as tarefas atribuídas a você
        s.eu = None
        if not s.site:
            raise ErroJira("Falta o endereço do Jira.")
        if not _site_seguro(s.site):
            raise ErroJira("O endereço precisa começar com https:// (o token não pode ir sem criptografia).")
        if not s.token:
            raise ErroJira("Falta o token.")

    def _auth(s):
        if s.email:
            return "Basic " + base64.b64encode(f"{s.email}:{s.token}".encode()).decode()
        return "Bearer " + s.token

    def _get(s, caminho, params=None):
        url = s.site + caminho
        if params:
            url += "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"Authorization": s._auth(), "Accept": "application/json",
                                                   "User-Agent": "BituBichinho/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=20, context=ssl.create_default_context()) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise ErroJira("O Jira recusou o login. Confira o e-mail e o token.") from None
            if e.code in (404, 410):
                raise _NaoTem() from None
            if e.code == 400:
                try:
                    msg = "; ".join(json.loads(e.read().decode("utf-8")).get("errorMessages", []))
                except Exception:
                    msg = ""
                raise ErroJira("Consulta (JQL) inválida. " + msg) from None
            raise ErroJira(f"O Jira respondeu com erro {e.code}.") from None
        except urllib.error.URLError as e:
            raise ErroJira(f"Não consegui falar com o Jira ({e.reason}).") from None
        except (TimeoutError, OSError):
            raise ErroJira("O Jira demorou demais pra responder.") from None
        except ValueError:
            raise ErroJira("O endereço não parece ser de um Jira.") from None

    def quem_sou(s):
        for v in ("3", "2"):
            try:
                d = s._get(f"/rest/api/{v}/myself")
                s.eu = {x for x in (d.get("accountId"), d.get("name"), d.get("key")) if x}
                return d.get("displayName") or d.get("name") or s.email
            except _NaoTem:
                continue
        raise ErroJira("O endereço não parece ser de um Jira.")

    def tarefas(s):
        brutas = None
        # Jira Cloud (API nova)
        try:
            brutas, token_pag, n = [], None, 0
            while n < 3:
                p = {"jql": s.jql, "fields": CAMPOS, "maxResults": 100}
                if token_pag:
                    p["nextPageToken"] = token_pag
                d = s._get("/rest/api/3/search/jql", p)
                brutas += d.get("issues", [])
                token_pag = d.get("nextPageToken")
                n += 1
                if not token_pag or d.get("isLast", True):
                    break
        except _NaoTem:
            brutas = None
        # Jira Server / Data Center (ou Cloud antigo)
        if brutas is None:
            try:
                d = s._get("/rest/api/2/search", {"jql": s.jql, "fields": CAMPOS, "maxResults": 200})
            except _NaoTem:
                raise ErroJira("O endereço não parece ser de um Jira.") from None
            brutas = d.get("issues", [])
        if s.eu is None:
            s.quem_sou()
        # segunda trava: só fica o que está atribuído a você mesmo
        return [s._tarefa(i) for i in brutas if isinstance(i, dict) and i.get("key") and s._e_meu(i)]

    def _e_meu(s, i):
        a = (i.get("fields") or {}).get("assignee")
        if not isinstance(a, dict):
            return False
        return bool(s.eu & {x for x in (a.get("accountId"), a.get("name"), a.get("key")) if x})

    def _tarefa(s, i):
        f = i.get("fields") or {}
        st = f.get("status") or {}
        prazo = None
        if isinstance(f.get("duedate"), str):
            try:
                prazo = datetime.date.fromisoformat(f["duedate"][:10])
            except ValueError:
                pass
        return {
            "chave": str(i["key"])[:30],
            "resumo": limpar(f.get("summary"), 300) or "(sem título)",
            "status": limpar(st.get("name"), 40),
            "cat": (st.get("statusCategory") or {}).get("key", ""),
            "prazo": prazo,
            "prioridade": limpar((f.get("priority") or {}).get("name"), 20),
            "projeto": limpar((f.get("project") or {}).get("name"), 60),
            "url": f"{s.site}/browse/{urllib.parse.quote(str(i['key']))}",
        }


class _NaoTem(Exception):
    pass


def limpar(t, n):
    if not isinstance(t, str):
        return ""
    return "".join(ch for ch in t if ch.isprintable()).strip()[:n]


def curto(t, n=46):
    return t if len(t) <= n else t[:n - 1].rstrip() + "…"


# ======================= análise das tarefas =======================
def grupos(tarefas, hoje=None):
    hoje = hoje or datetime.date.today()
    g = {"atrasadas": [], "hoje": [], "amanha": [], "semana": [], "depois": [], "sem_prazo": []}
    for t in tarefas:
        p = t["prazo"]
        if p is None:
            g["sem_prazo"].append(t)
        elif p < hoje:
            g["atrasadas"].append(t)
        elif p == hoje:
            g["hoje"].append(t)
        elif p == hoje + datetime.timedelta(days=1):
            g["amanha"].append(t)
        elif p <= hoje + datetime.timedelta(days=7):
            g["semana"].append(t)
        else:
            g["depois"].append(t)
    return g


DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]


def quando(p, hoje=None):
    hoje = hoje or datetime.date.today()
    if p is None:
        return "sem prazo"
    d = (p - hoje).days
    if d < -1:
        return f"atrasada {-d} dias"
    if d == -1:
        return "venceu ontem"
    if d == 0:
        return "hoje"
    if d == 1:
        return "amanhã"
    if d < 7:
        return DIAS[p.weekday()]
    return p.strftime("%d/%m")


def lista(ts, n=3, com_prazo=False):
    linhas = []
    for t in ts[:n]:
        extra = f" ({quando(t['prazo'])})" if com_prazo else ""
        linhas.append(f"• {t['chave']} {t['resumo']}{extra}")
    if len(ts) > n:
        linhas.append(f"…e mais {len(ts) - n}")
    return "\n".join(linhas)


def plural(n, um, varios):
    return f"{n} {um if n == 1 else varios}"


def resumo_dia(tarefas, cumprimento=True):
    g = grupos(tarefas)
    h = datetime.datetime.now().hour
    oi = ("Bom dia!" if h < 12 else "Boa tarde!" if h < 18 else "Boa noite!") if cumprimento else ""
    if not tarefas:
        return f"{oi} Sua lista do Jira tá vazia. Dia tranquilo!".strip()
    partes = []
    if g["atrasadas"]:
        partes.append(plural(len(g["atrasadas"]), "atrasada", "atrasadas"))
    if g["hoje"]:
        partes.append(f"{len(g['hoje'])} pra hoje")
    if g["amanha"]:
        partes.append(f"{len(g['amanha'])} pra amanhã")
    and_ = [t for t in tarefas if t["cat"] == "indeterminate"]
    if and_:
        partes.append(f"{len(and_)} em andamento")
    if not partes:
        partes.append(plural(len(tarefas), "tarefa aberta", "tarefas abertas"))
    texto = f"{oi} No Jira você tem " + _juntar(partes) + "."
    foco = g["atrasadas"] + g["hoje"]
    if foco:
        texto += "\n" + lista(foco, 3, com_prazo=bool(g["atrasadas"]))
    elif g["amanha"] or g["semana"]:
        texto += "\nPróximas entregas:\n" + lista(g["amanha"] + g["semana"], 3, com_prazo=True)
    return texto.strip()


def resumo_hoje(tarefas):
    g = grupos(tarefas)
    if not tarefas:
        return "Nenhuma tarefa aberta no Jira. Aproveita!"
    foco = g["atrasadas"] + g["hoje"]
    if not foco:
        and_ = [t for t in tarefas if t["cat"] == "indeterminate"]
        if and_:
            return "Nada vencendo hoje! Em andamento:\n" + lista(and_, 3)
        return "Nada vencendo hoje! Próximas:\n" + lista(tarefas, 3, com_prazo=True)
    texto = ""
    if g["hoje"]:
        texto += "Pra entregar HOJE:\n" + lista(g["hoje"], 4)
    if g["atrasadas"]:
        texto += ("\n" if texto else "") + "Atrasadas:\n" + lista(g["atrasadas"], 3, com_prazo=True)
    return texto


def resumo_semana(tarefas):
    g = grupos(tarefas)
    ts = g["hoje"] + g["amanha"] + g["semana"]
    if not ts:
        return "Nada vencendo nos próximos 7 dias." + (
            f"\n(Mas tem {plural(len(g['atrasadas']), 'atrasada', 'atrasadas')}!)" if g["atrasadas"] else "")
    return f"Vence nos próximos 7 dias ({len(ts)}):\n" + lista(ts, 5, com_prazo=True)


def resumo_atrasadas(tarefas):
    at = grupos(tarefas)["atrasadas"]
    if not at:
        return random.choice(["Nada atrasado! Tá voando!", "Zero atrasadas. Orgulho!"])
    return f"{plural(len(at), 'tarefa atrasada', 'tarefas atrasadas')}:\n" + lista(at, 4, com_prazo=True)


def _juntar(p):
    return p[0] if len(p) == 1 else ", ".join(p[:-1]) + " e " + p[-1]


def lembrete(tarefas):
    """Um comentário curto pra ele soltar de vez em quando (ou None)."""
    if not tarefas:
        return None
    g = grupos(tarefas)
    op = []
    for t in g["atrasadas"][:3]:
        op += [f"Psiu... a {t['chave']} tá {quando(t['prazo'])}. Bora?",
               f"Lembra da {t['chave']}? “{t['resumo']}” já passou do prazo!"]
    for t in g["hoje"][:3]:
        op += [f"A {t['chave']} vence hoje! “{t['resumo']}”",
               f"Não esquece: {t['chave']} é pra hoje!"]
    for t in g["amanha"][:2]:
        op.append(f"Amanhã vence a {t['chave']}. Já dá pra adiantar!")
    and_ = [t for t in tarefas if t["cat"] == "indeterminate"]
    for t in and_[:3]:
        op += [f"Como tá a {t['chave']}? “{t['resumo']}”", f"Força na {t['chave']}! Você consegue!"]
    if len(tarefas) >= 8:
        op.append(f"{len(tarefas)} tarefas abertas no Jira... um café antes?")
    if not op:
        t = random.choice(tarefas)
        op.append(f"Que tal pegar a {t['chave']}? “{t['resumo']}”")
    return random.choice(op)


def novidades(antigas, novas):
    """Compara duas listas e devolve frases sobre o que mudou."""
    if antigas is None:
        return []
    velhas = {t["chave"]: t for t in antigas}
    atuais = {t["chave"]: t for t in novas}
    frases = []
    chegaram = [t for k, t in atuais.items() if k not in velhas]
    sairam = [t for k, t in velhas.items() if k not in atuais]
    if len(chegaram) == 1:
        t = chegaram[0]
        frases.append(f"Chegou tarefa nova pra você!\n{t['chave']} {t['resumo']}"
                      + (f"\nPrazo: {quando(t['prazo'])}" if t["prazo"] else ""))
    elif chegaram:
        frases.append(f"Chegaram {len(chegaram)} tarefas novas!\n" + lista(chegaram, 3, com_prazo=True))
    if len(sairam) == 1:
        frases.append(f"A {sairam[0]['chave']} saiu da sua lista. Terminou? Parabéns!")
    elif sairam:
        frases.append(f"{len(sairam)} tarefas saíram da sua lista. Que produtividade!")
    for k, t in atuais.items():
        v = velhas.get(k)
        if v and v["prazo"] != t["prazo"] and t["prazo"]:
            frases.append(f"O prazo da {k} mudou pra {quando(t['prazo'])}.")
    return frases[:3]


# ======================= gerente (thread + estado) =======================
class Gerente:
    """Busca as tarefas numa thread e entrega os resultados pela fila (sem travar a animação)."""

    def __init__(s, cfg):
        s.fila = queue.Queue()
        s.tarefas = None
        s.nome = ""
        s.erro = ""
        s.atualizado = None
        s.buscando = False
        s.proxima = 0.0
        s.configurar(cfg)

    def configurar(s, cfg):
        cfg = cfg if isinstance(cfg, dict) else {}
        s.site = normalizar_site(cfg.get("site", ""))
        s.email = str(cfg.get("email", ""))[:120]
        s.lembretes = bool(cfg.get("lembretes", True))
        try:
            s.intervalo = max(5, min(240, int(cfg.get("intervalo_min", 15))))
        except (TypeError, ValueError):
            s.intervalo = 15
        s.proxima = 0.0

    @property
    def configurado(s):
        return bool(s.site)

    def cliente(s):
        return Cliente(s.site, s.email, ler_token() or "")

    def buscar(s, motivo="auto"):
        if s.buscando or not s.configurado:
            return False
        s.buscando = True
        s.proxima = time.monotonic() + s.intervalo * 60

        def trabalho():
            try:
                c = s.cliente()
                nome = s.nome or c.quem_sou()
                s.fila.put(("ok", motivo, nome, c.tarefas()))
            except ErroJira as e:
                s.fila.put(("erro", motivo, str(e), None))
            except Exception as e:  # nunca derruba o bichinho
                s.fila.put(("erro", motivo, f"Erro inesperado: {type(e).__name__}", None))
        threading.Thread(target=trabalho, daemon=True).start()
        return True

    def tick(s):
        """Chamado no loop principal. Devolve a lista de eventos novos."""
        if s.configurado and not s.buscando and time.monotonic() >= s.proxima:
            s.buscar()
        eventos = []
        while True:
            try:
                tipo, motivo, info, tarefas = s.fila.get_nowait()
            except queue.Empty:
                break
            s.buscando = False
            if tipo == "ok":
                antigas = s.tarefas
                s.nome, s.erro = info, ""
                s.tarefas = tarefas
                s.atualizado = datetime.datetime.now()
                eventos.append(("ok", motivo, antigas, tarefas))
            else:
                s.erro = info
                s.proxima = time.monotonic() + min(s.intervalo, 5) * 60
                eventos.append(("erro", motivo, info, None))
        return eventos

    def status(s):
        if not s.configurado:
            return "Jira não conectado"
        if s.erro:
            return "Jira: " + curto(s.erro, 60)
        if s.buscando and not s.atualizado:
            return "Jira: conectando..."
        if s.atualizado:
            n = len(s.tarefas or [])
            return f"Jira: {s.nome} · {plural(n, 'tarefa', 'tarefas')} · {s.atualizado:%H:%M}"
        return "Jira: aguardando"


# ======================= janelas =======================
FUNDO = "#F7F3FF"


def _icone(w, icone):
    if icone:
        try:
            w.iconbitmap(icone)
        except tk.TclError:
            pass


class JanelaConfig(tk.Toplevel):
    def __init__(s, root, cfg, ao_salvar, icone=None):
        super().__init__(root)
        s.ao_salvar = ao_salvar
        s.title("Conectar ao Jira")
        s.configure(bg=FUNDO)
        s.resizable(False, False)
        _icone(s, icone)
        cfg = cfg if isinstance(cfg, dict) else {}
        s.tem_token = bool(ler_token())
        pad = {"padx": 16}

        tk.Label(s, text="Integração com o Jira", font=("Segoe UI", 13, "bold"), bg=FUNDO, fg="#5B4B8A")\
            .pack(anchor="w", pady=(14, 2), **pad)
        tk.Label(s, text="O bichinho lê as tarefas atribuídas a você e te avisa do que vence.\n"
                         "O token fica guardado no cofre do Windows e nada vai pra rede dos amigos.",
                 font=("Segoe UI", 9), bg=FUNDO, fg="#555", justify="left").pack(anchor="w", **pad)

        f = tk.Frame(s, bg=FUNDO)
        f.pack(fill="x", pady=10, **pad)
        s.v_site = tk.StringVar(value=cfg.get("site", ""))
        s.v_email = tk.StringVar(value=cfg.get("email", ""))
        s.v_token = tk.StringVar()
        s.v_lemb = tk.BooleanVar(value=cfg.get("lembretes", True))
        s.v_int = tk.StringVar(value=str(cfg.get("intervalo_min", 15)))

        def linha(r, rot, var, dica="", **kw):
            tk.Label(f, text=rot, font=("Segoe UI", 9, "bold"), bg=FUNDO).grid(row=r * 2, column=0, sticky="w")
            e = tk.Entry(f, textvariable=var, width=52, font=("Segoe UI", 10), **kw)
            e.grid(row=r * 2 + 1, column=0, sticky="we", pady=(0, 2))
            if dica:
                tk.Label(f, text=dica, font=("Segoe UI", 8), fg="#888", bg=FUNDO).grid(row=r * 2 + 1, column=1,
                                                                                       sticky="w", padx=6)
            return e
        e_site = linha(0, "Endereço do Jira", s.v_site, "ex.: empresa.atlassian.net")
        linha(1, "Seu e-mail do Jira", s.v_email, "deixe vazio no Jira Server (token pessoal)")
        linha(2, "Token de API", s.v_token, "(já salvo: deixe vazio pra manter)" if s.tem_token else "", show="•")
        lk = tk.Label(f, text="Como criar um token? (abre o site da Atlassian)", font=("Segoe UI", 8, "underline"),
                      fg="#3366CC", bg=FUNDO, cursor="hand2")
        lk.grid(row=6, column=0, sticky="w", pady=(0, 8))
        lk.bind("<Button-1>", lambda *_: webbrowser.open(LINK_TOKEN))

        op = tk.Frame(s, bg=FUNDO)
        op.pack(fill="x", **pad)
        tk.Checkbutton(op, text="Lembrar das tarefas de vez em quando", variable=s.v_lemb, bg=FUNDO,
                       font=("Segoe UI", 9)).pack(side="left")
        tk.Label(op, text="   Atualizar a cada", bg=FUNDO, font=("Segoe UI", 9)).pack(side="left")
        ttk.Combobox(op, textvariable=s.v_int, values=["5", "10", "15", "30", "60"], width=4,
                     state="readonly").pack(side="left", padx=4)
        tk.Label(op, text="min", bg=FUNDO, font=("Segoe UI", 9)).pack(side="left")

        tk.Label(s, text="Mostra só as tarefas abertas atribuídas a você (responsável = seu usuário).",
                 font=("Segoe UI", 8), fg="#888", bg=FUNDO).pack(anchor="w", pady=(6, 0), **pad)

        s.msg = tk.Label(s, text="", font=("Segoe UI", 9), bg=FUNDO, wraplength=470, justify="left")
        s.msg.pack(anchor="w", pady=(8, 0), **pad)

        bf = tk.Frame(s, bg=FUNDO)
        bf.pack(fill="x", pady=(8, 14), **pad)
        s.b_testar = tk.Button(bf, text="Testar conexão", width=14, command=s.testar)
        s.b_testar.pack(side="left")
        if s.tem_token or cfg.get("site"):
            tk.Button(bf, text="Desconectar", width=12, command=s.desconectar).pack(side="left", padx=6)
        tk.Button(bf, text="Salvar", width=10, command=s.salvar).pack(side="right")
        tk.Button(bf, text="Cancelar", width=10, command=s.destroy).pack(side="right", padx=6)

        s.update_idletasks()
        s.geometry(f"+{(s.winfo_screenwidth() - s.winfo_reqwidth()) // 2}+{(s.winfo_screenheight() - s.winfo_reqheight()) // 3}")
        s.lift()
        s.focus_force()
        e_site.focus_set()

    def _dados(s):
        token = s.v_token.get().strip() or (ler_token() if s.tem_token else "")
        return {"site": normalizar_site(s.v_site.get()), "email": s.v_email.get().strip(),
                "lembretes": s.v_lemb.get(),
                "intervalo_min": int(s.v_int.get() or 15)}, token

    def _aviso(s, texto, cor="#555"):
        if s.winfo_exists():
            s.msg.configure(text=texto, fg=cor)

    def testar(s):
        cfg, token = s._dados()
        try:
            c = Cliente(cfg["site"], cfg["email"], token)
        except ErroJira as e:
            s._aviso(str(e), "#C62828")
            return
        s._aviso("Testando...")
        s.b_testar.configure(state="disabled")
        res = queue.Queue()

        def trabalho():
            try:
                nome = c.quem_sou()
                ts = c.tarefas()
                res.put((True, f"Conectado como {nome}! {plural(len(ts), 'tarefa aberta', 'tarefas abertas')}."))
            except ErroJira as e:
                res.put((False, str(e)))
            except Exception as e:
                res.put((False, f"Erro inesperado: {type(e).__name__}"))
        threading.Thread(target=trabalho, daemon=True).start()

        def esperar():
            if not s.winfo_exists():
                return
            try:
                ok, texto = res.get_nowait()
            except queue.Empty:
                s.after(150, esperar)
                return
            s.b_testar.configure(state="normal")
            s._aviso(("✓ " if ok else "✗ ") + texto, "#2E7D32" if ok else "#C62828")
        esperar()

    def salvar(s):
        cfg, token = s._dados()
        try:
            Cliente(cfg["site"], cfg["email"], token)
        except ErroJira as e:
            s._aviso(str(e), "#C62828")
            return
        if s.v_token.get().strip():
            try:
                guardar_token(s.v_token.get().strip(), cfg["email"])
            except OSError as e:
                s._aviso(str(e), "#C62828")
                return
        s.v_token.set("")
        s.destroy()
        s.ao_salvar(cfg)

    def desconectar(s):
        apagar_token()
        s.destroy()
        s.ao_salvar(None)


class Quadro(tk.Toplevel):
    """Lista das tarefas agrupadas por prazo. Duplo clique abre no navegador."""

    def __init__(s, root, ger, ao_atualizar, icone=None):
        super().__init__(root)
        s.ger, s.ao_atualizar = ger, ao_atualizar
        s.title("Minhas tarefas do Jira")
        s.configure(bg=FUNDO)
        s.geometry("920x460")
        _icone(s, icone)
        topo = tk.Frame(s, bg=FUNDO)
        topo.pack(fill="x", padx=12, pady=(10, 4))
        s.cab = tk.Label(topo, text="", font=("Segoe UI", 10, "bold"), bg=FUNDO, fg="#5B4B8A")
        s.cab.pack(side="left")
        tk.Button(topo, text="Atualizar", command=s.atualizar).pack(side="right")
        tk.Label(s, text="Duplo clique abre a tarefa no navegador.", font=("Segoe UI", 8), bg=FUNDO, fg="#888")\
            .pack(anchor="w", padx=12)
        cols = ("chave", "resumo", "status", "prazo", "prioridade")
        s.detalhe = tk.Label(s, text="Clique numa tarefa pra ver o título completo.", font=("Segoe UI", 10),
                             bg="#FFFFFF", fg="#333", anchor="w", justify="left", wraplength=880,
                             relief="solid", bd=1, padx=8, pady=6)
        s.detalhe.pack(side="bottom", fill="x", padx=12, pady=(0, 12))
        fr = tk.Frame(s)
        fr.pack(fill="both", expand=True, padx=12, pady=(4, 6))
        s.tv = ttk.Treeview(fr, columns=cols, show="tree headings")
        for c, rot, w in zip(cols, ("Chave", "Resumo", "Status", "Prazo", "Prioridade"), (80, 340, 110, 110, 80)):
            s.tv.heading(c, text=rot)
            s.tv.column(c, width=w, anchor="w", stretch=(c == "resumo"))
        s.tv.heading("#0", text="Quando")
        s.tv.column("#0", width=150, stretch=False)
        sb = ttk.Scrollbar(fr, orient="vertical", command=s.tv.yview)
        s.tv.configure(yscrollcommand=sb.set)
        s.tv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        s.tv.tag_configure("atrasadas", foreground="#C62828")
        s.tv.tag_configure("hoje", foreground="#E65100")
        s.tv.tag_configure("grupo", font=("Segoe UI", 9, "bold"))
        s.urls = {}
        s.tv.bind("<Double-1>", s.abrir)
        s.tv.bind("<<TreeviewSelect>>", s.selecionou)
        s.bind("<Configure>", lambda e: s.detalhe.configure(wraplength=max(200, s.winfo_width() - 60)))
        s.preencher()
        s.lift()
        s.focus_force()

    def atualizar(s):
        s.cab.configure(text="Atualizando...")
        s.ao_atualizar()

    def preencher(s):
        if not s.winfo_exists():
            return
        s.tv.delete(*s.tv.get_children())
        s.urls = {}
        if s.ger.erro:
            s.cab.configure(text=s.ger.erro)
        if s.ger.tarefas is None:
            if not s.ger.erro:
                s.cab.configure(text="Buscando suas tarefas...")
            return
        g = grupos(s.ger.tarefas)
        nomes = [("atrasadas", "Atrasadas"), ("hoje", "Pra hoje"), ("amanha", "Amanhã"),
                 ("semana", "Próximos 7 dias"), ("depois", "Mais pra frente"), ("sem_prazo", "Sem prazo")]
        for k, rot in nomes:
            if not g[k]:
                continue
            pai = s.tv.insert("", "end", text=f"{rot} ({len(g[k])})", open=True, tags=("grupo",))
            for t in g[k]:
                iid = s.tv.insert(pai, "end", text="", tags=(k,), values=(
                    t["chave"], t["resumo"], t["status"], quando(t["prazo"]), t["prioridade"]))
                s.urls[iid] = t["url"]
        if not s.ger.erro:
            n = len(s.ger.tarefas)
            s.cab.configure(text=f"{s.ger.nome} · {plural(n, 'tarefa aberta', 'tarefas abertas')} · "
                                 f"atualizado às {s.ger.atualizado:%H:%M}")

    def selecionou(s, _e=None):
        v = s.tv.item(s.tv.focus(), "values")
        if v:
            s.detalhe.configure(text=f"{v[0]} — {v[1]}\nStatus: {v[2]} · Prazo: {v[3]}"
                                     + (f" · Prioridade: {v[4]}" if v[4] else ""))

    def abrir(s, _e):
        sel = s.tv.focus()
        url = s.urls.get(sel)
        if url and url.startswith(("https://", "http://")):
            webbrowser.open(url)
