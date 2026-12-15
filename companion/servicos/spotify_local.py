"""Spotify deste PC: o mascote dança enquanto o app do Spotify toca música.

Como funciona (sem conta e sem internet): o app do Spotify para Windows mostra "Artista - Música" no
título da janela enquanto toca e volta para "Spotify Premium"/"Spotify Free" quando pausa. O plugin
só lê esse título, a cada 1,5 s. Nenhum dado sai do PC.

Limitações: só enxerga o Spotify deste PC (para o celular é preciso o plugin "Spotify (conta)", que
usa a Web API), não sabe a capa do álbum nem o dispositivo, e o formato do título pode mudar se o
Spotify mudar o app.
"""
import re

from .. import contrato as ct
from . import _win

PAUSADO = {"spotify", "spotify free", "spotify premium"}
ANUNCIO = re.compile(r"(advertisement|anúncio|anuncio|^spotify\s*[-–]\s*)", re.I)


def ler_estado(titulos):
    """Dos títulos das janelas do Spotify, devolve ("fechado"|"pausado"|"anuncio"|"tocando", artista, faixa)."""
    if not titulos:
        return "fechado", "", ""
    achou_pausa = False
    for t in titulos:
        tl = t.strip().lower()
        if tl in PAUSADO:
            achou_pausa = True
            continue
        if ANUNCIO.search(t):
            return "anuncio", "", ""
        if " - " in t:
            artista, faixa = t.split(" - ", 1)
            return "tocando", artista.strip(), faixa.strip()
    return ("pausado" if achou_pausa else "fechado"), "", ""


class SpotifyLocal(ct.Plugin):
    id = "spotify_local"
    nome = "Spotify (este PC)"
    categoria = "musica"
    descricao = "O mascote dança enquanto o Spotify toca neste computador. Sem conta e sem internet."
    versao = "1.0"
    icone = "🎵"
    autenticacao = ["nenhuma"]
    permissoes = ["Ler o título da janela do app Spotify (onde aparece \"Artista - Música\")"]
    multi_conta = False
    ativo_por_padrao = True  # só lê coisas locais, custa quase nada
    intervalo = 1.5
    eventos = [("musica.tocando", "Começou a tocar (ou voltou do pause)"),
               ("musica.mudou", "Trocou de música"),
               ("musica.pausou", "Pausou"),
               ("musica.parou", "Fechou o Spotify")]
    acoes = []
    opcoes = [
        ct.Opcao("dancar", "Dançar enquanto a música toca", "bool", True),
        ct.Opcao("intensidade", "Intensidade da dança", "escolha", "normal",
                 escolhas=[("suave", "Suave"), ("normal", "Normal"), ("animada", "Animada")]),
        ct.Opcao("estilo", "Passos de dança", "escolha", "variado",
                 escolhas=[("variado", "Variados"), ("pulinhos", "Só pulinhos"), ("bracinhos", "Bracinhos"),
                           ("giro", "Giradinhas")]),
        ct.Opcao("so_ativo", "Dançar só quando eu estiver usando o PC", "bool", False,
                 dica="Se o PC ficar parado por 1 minuto, ele para de dançar até você voltar."),
        ct.Opcao("mostrar_nome", "Mostrar o nome da música", "bool", True,
                 dica="Aparece num balãozinho quando a música muda."),
        ct.Opcao("ao_parar", "Quando a música parar", "escolha", "normal",
                 escolhas=[("normal", "Voltar ao normal"), ("comentar", "Comentar e voltar ao normal")]),
        ct.Opcao("avisar", "Mandar notificação quando a música mudar", "bool", False,
                 dica="Vai para a central de notificações como aviso informativo."),
    ]
    limitacoes = ("Só funciona com o app do Spotify para Windows, neste PC. Não mostra a capa do álbum "
                  "nem o dispositivo. Para dançar com a música do celular, use o plugin Spotify (conta).")
    documentacao = ""

    def __init__(s, ler_titulos=None):
        super().__init__()
        s._ler = ler_titulos or (lambda: _win.titulos_do_programa("spotify.exe"))

    def trabalhar(s, ctx):
        estado, artista, faixa = ler_estado(s._ler())
        m = ctx.memoria
        antes = m.get("estado", "fechado")
        musica = f"{artista} - {faixa}" if artista else ""
        dancar = bool(ctx.opcao("dancar"))
        if estado == "tocando":
            if antes != "tocando" or dancar != m.get("dancar"):  # (re)começou, ou ligaram/desligaram a dança
                ctx.publicar(ct.Evento("musica.tocando", s.id, {"artista": artista, "faixa": faixa}))
            elif musica != m.get("musica"):
                txt = f"Tocando: {faixa} — {artista}" if ctx.opcao("avisar") else None
                ctx.publicar(ct.Evento("musica.mudou", s.id, {"artista": artista, "faixa": faixa}, texto=txt,
                                       prioridade=ct.INFORMATIVA))
            ctx.estado(f"Tocando: {faixa} — {artista}")
        elif estado in ("pausado", "anuncio"):
            if antes == "tocando":
                ctx.publicar(ct.Evento("musica.pausou", s.id, {}))
            ctx.estado("Anúncio" if estado == "anuncio" else "Pausado")
        else:
            if antes in ("tocando", "pausado", "anuncio"):
                ctx.publicar(ct.Evento("musica.parou", s.id, {}))
            ctx.estado("Spotify fechado")
        m["estado"], m["musica"], m["dancar"] = estado, musica, dancar

    def parar(s, ctx):
        if ctx.memoria.get("estado") == "tocando":  # desligaram o plugin no meio da música
            ctx.publicar(ct.Evento("musica.parou", s.id, {}))

    def reagir(s, ev, mascote, op):
        if ev.tipo in ("musica.tocando", "musica.mudou"):
            legenda = None
            if op.get("mostrar_nome") and ev.dados.get("faixa"):
                legenda = f"♪ {ev.dados['faixa']}"
            if op.get("dancar"):
                mascote.dancar(True, intensidade=op.get("intensidade", "normal"), estilo=op.get("estilo", "variado"),
                               so_ativo=bool(op.get("so_ativo")), legenda=legenda)
            else:
                mascote.dancar(False)
                if legenda and ev.tipo == "musica.mudou":
                    mascote.falar(legenda)
        elif ev.tipo in ("musica.pausou", "musica.parou"):
            mascote.dancar(False)
            if op.get("ao_parar") == "comentar":
                mascote.falar("Ué, acabou a música?" if ev.tipo == "musica.parou" else "Pausou? Eu tava no embalo!")


PLUGINS = [SpotifyLocal]
