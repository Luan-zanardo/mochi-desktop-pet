"""Plugin Manager: catálogo, ligar/desligar e isolamento de falhas.

- O catálogo é uma lista FIXA de módulos do pacote `companion.servicos` (ver CATALOGO_MODULOS).
  Nada é carregado de pastas soltas, então não dá para alguém "instalar" código arbitrário.
- Cada plugin (ou cada conta de um plugin multi-conta) roda numa thread própria.
  Se der erro, só aquele plugin fica "com erro" e tenta de novo depois, esperando cada vez mais.
- Nenhum plugin ligado = nenhuma thread rodando.
"""
import importlib
import threading
import time
import traceback

from . import contrato as ct

CATALOGO_MODULOS = [
    "companion.servicos.sistema",
    "companion.servicos.spotify_local",
    "companion.servicos.youtube_musica",
    "companion.servicos.jira",
    "companion.servicos.planejados",
]


def carregar_catalogo(modulos=None, log=None):
    """Lê as classes de plugin dos módulos da lista. Um módulo com erro não derruba os outros."""
    cat = {}
    for nome in modulos or CATALOGO_MODULOS:
        try:
            mod = importlib.import_module(nome)
        except Exception:
            if log:
                log("plugin não carregou", nome, traceback.format_exc())
            continue
        for cls in getattr(mod, "PLUGINS", []):
            if isinstance(cls, type) and issubclass(cls, ct.Plugin) and cls.id and cls.id not in cat:
                cat[cls.id] = cls
    return cat


class Contexto:
    """O que um plugin recebe na thread dele. Ele só enxerga o que é dele (opções, conta, segredos)."""

    def __init__(s, gerente, pid, cid=None):
        s._g, s.plugin, s.conta = gerente, pid, cid
        s.parar_evento = threading.Event()
        s.memoria = {}  # estado do plugin entre rodadas (por conta)

    @property
    def parando(s):
        return s.parar_evento.is_set()

    def publicar(s, ev):
        ev.plugin = s.plugin
        ev.conta = s.conta
        s._g.eventos.publicar(ev)

    def opcao(s, chave):
        return s._g.config.opcao(s.plugin, chave, s.conta)

    def global_(s, chave):
        return s._g.config.g(chave)

    def _k(s, nome):
        return f"{s.plugin}:{s.conta or '_'}:{nome}"

    def segredo(s, nome, padrao=None):
        return s._g.cofre.ler(s._k(nome), padrao) if s._g.cofre else padrao

    def guardar_segredo(s, nome, valor):
        if s._g.cofre:
            s._g.cofre.guardar(s._k(nome), valor)

    def estado(s, msg):
        """Mensagem curta de estado mostrada na Central (ex.: "Tocando agora")."""
        s._g.set_estado(s.plugin, s.conta, ct.ATIVO, msg)

    def esperar(s, segundos):
        """Espera sem travar o desligamento. Devolve True se pediram para parar."""
        return s.parar_evento.wait(segundos)


class _Trabalhador(threading.Thread):
    BACKOFF_MAX = 300

    def __init__(s, gerente, plugin, ctx):
        super().__init__(daemon=True, name=f"plugin-{plugin.id}-{ctx.conta or ''}")
        s.g, s.p, s.ctx = gerente, plugin, ctx

    def run(s):
        g, p, ctx = s.g, s.p, s.ctx
        espera_erro = 5
        iniciado = False
        g.set_estado(p.id, ctx.conta, ct.CONECTANDO, "")
        while not ctx.parando:
            try:
                if not iniciado:
                    p.iniciar(ctx)
                    iniciado = True
                p.trabalhar(ctx)
                espera_erro = 5
                if g.estado_de(p.id, ctx.conta)[0] != ct.ATIVO:
                    g.set_estado(p.id, ctx.conta, ct.ATIVO, "")
                g.marcar_sync(p.id, ctx.conta)
                espera = max(1.0, float(p.intervalo))
            except Exception as e:  # o erro fica só neste plugin
                g.log("plugin com erro", p.id, ctx.conta, traceback.format_exc())
                g.set_estado(p.id, ctx.conta, ct.ERRO, str(e)[:200] or e.__class__.__name__)
                espera = espera_erro
                espera_erro = min(s.BACKOFF_MAX, espera_erro * 2)
            if ctx.esperar(espera):
                break
        try:
            if iniciado:
                p.parar(ctx)
        except Exception:
            g.log("plugin falhou ao parar", p.id, traceback.format_exc())


class Gerente:
    def __init__(s, catalogo, config, eventos, cofre=None, log=None):
        s.catalogo, s.config, s.eventos, s.cofre = catalogo, config, eventos, cofre
        s.log = log or (lambda *a: None)
        s.instancias = {pid: cls() for pid, cls in catalogo.items()}
        s._trabalhadores = {}           # (pid, cid) -> _Trabalhador
        s._estados = {}                 # (pid, cid) -> (estado, msg)
        s._trava = threading.Lock()

    # ---------- estado ----------
    def set_estado(s, pid, cid, estado, msg=""):
        with s._trava:
            s._estados[(pid, cid)] = (estado, msg)

    def estado_de(s, pid, cid=None):
        with s._trava:
            return s._estados.get((pid, cid), (ct.DESLIGADO, ""))

    def marcar_sync(s, pid, cid):
        s.config.estado_contas.setdefault((pid, cid), {})["sync"] = time.time()

    def ultima_sync(s, pid, cid=None):
        return s.config.estado_contas.get((pid, cid), {}).get("sync")

    def planejado(s, pid):
        return bool(getattr(s.catalogo[pid], "planejado", False))

    def estado(s, pid):
        """Estado resumido do plugin para a Central."""
        p = s.instancias[pid]
        if s.planejado(pid):
            return ct.PLANEJADO, ""
        if not s.config.plugin_ativo(pid) or not s.config.g("ligado"):
            return ct.DESLIGADO, ""
        if not p.configurado(s.config):
            return ct.PRECISA_CONFIGURAR, p.requisitos.split("\n")[0] if p.requisitos else ""
        if not p.precisa_thread:
            return ct.ATIVO, p.estado_msg
        alvos = s._alvos(pid)
        if not alvos:
            return ct.PRECISA_CONFIGURAR, "Adicione uma conta" if p.multi_conta else ""
        estados = [s.estado_de(pid, cid) for cid in alvos]
        for e in (ct.ERRO, ct.CONECTANDO):
            for est, msg in estados:
                if est == e:
                    return est, msg
        return estados[0]

    def _alvos(s, pid):
        """Quem deve rodar: [None] para plugin sem contas, ou os ids das contas ligadas."""
        p = s.instancias[pid]
        if not s.config.deve_rodar(pid):
            return []
        if p.multi_conta:
            return [c["id"] for c in s.config.contas(pid) if s.config.deve_rodar(pid, c["id"])]
        return [None]

    # ---------- ligar / desligar ----------
    def sincronizar(s):
        """Liga as threads de quem deve rodar e desliga as de quem não deve. Chamar após mudar configs."""
        quer = set()
        for pid, p in s.instancias.items():
            if s.planejado(pid) or not p.precisa_thread:
                continue
            try:
                ok = p.configurado(s.config)
            except Exception:
                ok = False
            if ok:
                quer.update((pid, cid) for cid in s._alvos(pid))
        parados = []
        for chave in list(s._trabalhadores):
            t = s._trabalhadores[chave]
            if chave not in quer or not t.is_alive():
                t.ctx.parar_evento.set()
                del s._trabalhadores[chave]
                parados.append((chave, t))
        fim = time.monotonic() + 2.0  # espera a rodada atual terminar (no máximo 2 s no total)
        for chave, t in parados:
            if t is not threading.current_thread():
                t.join(max(0.0, fim - time.monotonic()))
            s.set_estado(chave[0], chave[1], ct.DESLIGADO, "")
        for chave in quer - set(s._trabalhadores):
            pid, cid = chave
            t = _Trabalhador(s, s.instancias[pid], Contexto(s, pid, cid))
            s._trabalhadores[chave] = t
            t.start()

    def rodando(s):
        return sorted(s._trabalhadores)

    def parar_todos(s, esperar=1.0):
        for t in s._trabalhadores.values():
            t.ctx.parar_evento.set()
        fim = time.monotonic() + esperar
        for t in s._trabalhadores.values():
            t.join(max(0.0, fim - time.monotonic()))
        s._trabalhadores.clear()
