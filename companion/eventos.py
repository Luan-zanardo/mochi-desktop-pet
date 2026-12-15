"""Event Manager: recebe eventos de qualquer thread e entrega na thread da interface.

Os plugins chamam `publicar()` da thread deles; o mascote chama `bombear()` no tick (30x/s).
Assim, nada de tkinter é tocado fora da thread principal e um plugin lento nunca trava o mascote.
"""
import queue
import time
import traceback


class Eventos:
    JANELA_DUPLICADO = 600  # segundos: mesmo evento (mesma chave) nesse intervalo é ignorado

    def __init__(s, log=None):
        s._fila = queue.Queue()
        s._ouvintes = []           # [(prefixo, função)]
        s._vistos = {}             # chave -> instante
        s.log = log or (lambda *a: None)
        s.recentes = []            # últimos eventos (diagnóstico), sem dados sensíveis

    def ouvir(s, prefixo, funcao):
        """prefixo: "*" para tudo, "musica." para todos os de música, ou o tipo exato."""
        s._ouvintes.append((prefixo, funcao))

    def publicar(s, evento):
        """Pode ser chamado de qualquer thread."""
        evento.ts = time.time()
        s._fila.put(evento)

    def _duplicado(s, ev, agora):
        if not ev.chave:
            return False
        k = (ev.plugin, ev.conta, ev.chave)
        antes = s._vistos.get(k)
        s._vistos[k] = agora
        if len(s._vistos) > 2000:  # limpa as chaves antigas
            limite = agora - s.JANELA_DUPLICADO
            s._vistos = {kk: t for kk, t in s._vistos.items() if t > limite}
        return antes is not None and agora - antes < s.JANELA_DUPLICADO

    def bombear(s, maximo=50):
        """Entrega até `maximo` eventos pendentes (thread da interface). Devolve quantos entregou."""
        n = 0
        agora = time.monotonic()
        while n < maximo:
            try:
                ev = s._fila.get_nowait()
            except queue.Empty:
                break
            n += 1
            if s._duplicado(ev, agora):
                continue
            s.recentes.append((ev.ts, ev.plugin, ev.tipo))
            del s.recentes[:-50]
            for prefixo, f in list(s._ouvintes):
                if prefixo == "*" or ev.tipo == prefixo or (prefixo.endswith(".") and ev.tipo.startswith(prefixo)):
                    try:
                        f(ev)
                    except Exception:  # um ouvinte com erro não impede os outros
                        s.log("ouvinte falhou", ev.tipo, traceback.format_exc())
        return n
