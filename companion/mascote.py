"""Mascot Controller: a única ponte entre o mundo dos plugins e o bichinho.

Os plugins e as automações pedem coisas genéricas ("dançar", "avisar", "modo gamer") e esta classe
traduz para o que o Pet do ajudante.pyw já sabe fazer. Se um dia o mascote mudar, só este arquivo muda.
"""
from . import contrato as ct


class Mascote:
    def __init__(s, pet):
        s.pet = pet

    # ---------- consultas ----------
    def em_casa(s):
        return bool(s.pet.present) and not s.pet.oculto

    def ocioso_seg(s):
        return s.pet.ocioso_seg()

    def nome(s):
        return s.pet.nome

    # ---------- ações ----------
    def falar(s, texto, duracao=None):
        s.pet.say(texto, duracao)

    def avisar(s, texto, prioridade=ct.NORMAL, duracao=7.0, animar=True):
        """Mostra um aviso: no balão (se ele estiver em casa e livre) ou no cantinho da tela.
        Com o modo silencioso ligado, só avisos críticos aparecem."""
        s.pet.aviso_companion(texto, prioridade, duracao, animar)

    def dancar(s, ligar, intensidade="normal", estilo="variado", so_ativo=False, legenda=None):
        s.pet.musica_dancar(ligar, intensidade=intensidade, estilo=estilo, so_ativo=so_ativo, legenda=legenda)

    def modo_gamer(s, ligar, motivo=""):
        s.pet.modo_gamer(ligar, motivo)

    def silenciar(s, ligar):
        s.pet.muted.set(bool(ligar))

    def comemorar(s):
        s.pet.comemorar()

    # ---------- janelas antigas (Jira) ----------
    def abrir_config_jira(s):
        s.pet.abrir_config_jira()

    def abrir_quadro_jira(s):
        s.pet.abrir_quadro()
