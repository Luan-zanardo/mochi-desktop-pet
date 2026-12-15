"""Mochi Companion: plugins, contas, eventos, notificações e configurações.

Uso pelo mascote (ajudante.pyw):

    comp = Companion(pet, carregar_config, salvar_config, pasta)
    ... no tick (30x/s):  comp.bombear()
    ... ao sair:          comp.encerrar()
"""
import os
import time

from . import contrato
from .cofre import Cofre
from .configuracoes import Config
from .eventos import Eventos
from .mascote import Mascote
from .notificacoes import Notificacoes
from .plugins import Gerente, carregar_catalogo

__all__ = ["Companion", "contrato"]


class Companion:
    INTERVALO_SINCRONIA = 3.0

    def __init__(s, pet, carregar, salvar, pasta, log=None, catalogo=None, bipe=None):
        s.log = log or (lambda *a: None)
        s.catalogo = catalogo if catalogo is not None else carregar_catalogo(log=s.log)
        s.config = Config(carregar, salvar, s.catalogo)
        s.cofre = Cofre(os.path.join(pasta, "companion_cofre.dat"))
        s.eventos = Eventos(log=s.log)
        s.plugins = Gerente(s.catalogo, s.config, s.eventos, s.cofre, log=s.log)
        s.mascote = Mascote(pet) if pet is not None else None
        nomes = {pid: cls.nome for pid, cls in s.catalogo.items()}
        s.notificacoes = Notificacoes(s.config, s.mascote, nomes, bipe=bipe)
        s.eventos.ouvir("*", s.notificacoes.receber)
        s.eventos.ouvir("*", s._reacao_padrao)
        s.config.ao_mudar.append(s.plugins.sincronizar)
        s._prox_sinc = 0.0
        s.plugins.sincronizar()

    def _reacao_padrao(s, ev):
        """Cada plugin decide a sua reação padrão (dançar, modo gamer...), sempre via Mascot Controller."""
        # Só plugins ligados geram eventos; não checamos deve_rodar aqui de propósito, para que o evento de
        # "desliguei" (ex.: saiu do jogo, música parou) ainda devolva o mascote ao normal.
        p = s.plugins.instancias.get(ev.plugin)
        if p is None or s.mascote is None:
            return
        opcoes = {o.chave: s.config.opcao(ev.plugin, o.chave, ev.conta) for o in p.opcoes}
        p.reagir(ev, s.mascote, opcoes)

    def bombear(s):
        """Chamar no laço principal. Barato quando não há nada a fazer."""
        s.eventos.bombear()
        agora = time.monotonic()
        if agora >= s._prox_sinc:  # recupera threads que morreram e aplica mudanças de config
            s._prox_sinc = agora + s.INTERVALO_SINCRONIA
            s.plugins.sincronizar()

    def encerrar(s):
        s.plugins.parar_todos()
