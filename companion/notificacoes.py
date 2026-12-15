"""Notification Manager: decide se um evento vira aviso, com que prioridade, e guarda o histórico.

Um evento vira notificação quando tem `texto`. Antes de mostrar, passa pelos filtros:
global ligado → plugin notifica → conta notifica → prioridade mínima → horário silencioso.
Avisos críticos furam o horário silencioso (mas não o "desligar tudo").
O histórico fica só em memória (some ao fechar o app) e pode ser desligado.
"""
import datetime
import time

from . import contrato as ct


def _hm(txt):
    try:
        h, m = str(txt).strip().split(":")
        return int(h) * 60 + int(m)
    except (ValueError, AttributeError):
        return None


def em_horario_silencioso(inicio, fim, agora=None):
    a, b = _hm(inicio), _hm(fim)
    if a is None or b is None or a == b:
        return False
    agora = agora or datetime.datetime.now()
    m = agora.hour * 60 + agora.minute
    return a <= m < b if a < b else (m >= a or m < b)  # atravessa a meia-noite


class Notificacoes:
    MAX_HISTORICO = 300
    AGRUPAR_SEG = 4.0  # vários avisos do mesmo plugin em sequência viram um só

    def __init__(s, config, mascote, nomes_plugins=None, bipe=None):
        s.config, s.mascote = config, mascote
        s.nomes = nomes_plugins or {}
        s.historico = []           # dicts: ts, plugin, conta, texto, prioridade, lida, mostrada
        s._ultimo = {}             # plugin -> (instante, quantos)
        s.bipe = bipe
        s.ao_mudar = []

    def receber(s, ev):
        if not ev.texto:
            return
        cfg = s.config
        if not cfg.deve_notificar(ev.plugin, ev.conta):
            return
        prio = ev.prioridade if ev.prioridade in ct.NOME_PRIORIDADE else ct.NORMAL
        mostrar = prio <= int(cfg.g("prioridade_minima") or 3)
        if mostrar and prio != ct.CRITICA and em_horario_silencioso(cfg.g("silencio_inicio"), cfg.g("silencio_fim")):
            mostrar = False
        item = {"ts": ev.ts or time.time(), "plugin": ev.plugin, "conta": ev.conta, "texto": ev.texto,
                "prioridade": prio, "lida": False, "mostrada": mostrar}
        if cfg.g("historico"):
            s.historico.append(item)
            del s.historico[:-s.MAX_HISTORICO]
        if mostrar:
            agora = time.monotonic()
            t0, n = s._ultimo.get(ev.plugin, (0.0, 0))
            n = n + 1 if agora - t0 < s.AGRUPAR_SEG else 1
            s._ultimo[ev.plugin] = (agora, n)
            texto = ev.texto if n < 3 else f"{n} avisos de {s.nomes.get(ev.plugin, ev.plugin)} — o último:\n{ev.texto}"
            s.mascote.avisar(texto, prio, duracao=float(cfg.g("duracao") or 7), animar=bool(cfg.g("animacoes")))
            if cfg.g("som") and prio <= ct.IMPORTANTE and s.bipe:
                s.bipe(prio)
        for f in list(s.ao_mudar):
            f()

    def nao_lidas(s):
        return sum(1 for i in s.historico if not i["lida"])

    def marcar_todas_lidas(s):
        for i in s.historico:
            i["lida"] = True
        for f in list(s.ao_mudar):
            f()

    def limpar(s):
        s.historico.clear()
        for f in list(s.ao_mudar):
            f()
