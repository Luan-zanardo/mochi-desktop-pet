"""Música do YouTube: você digita o nome de uma música, o Mochi acha no YouTube e toca em segundo plano.

- Nada aparece na tela: o player roda num navegador invisível (veja _youtube.py).
- Depois da primeira música, segue o mix automático do YouTube.
- O mascote dança só enquanto sai som de verdade desse player (medidor do Mixer de volume do Windows).
  Se o som parar por qualquer motivo, ele para de dançar.
- Propagandas não são puladas: para enxergar o botão "Pular" o Mochi precisaria controlar a página pelo
  DevTools, e com isso o YouTube corta o vídeo depois de ~1 minuto (ver _youtube.py).

Sem conta e sem chave de API. A busca usa a página pública de resultados do YouTube.
"""
import queue
import time

from .. import contrato as ct
from . import _youtube as yt

ECO_DA_PAUSA = 3         # o medidor ainda mostra som por um instante depois de pausar
PAUSA_CURTA = 4          # silêncio de até 4 s (troca de música, buffer) não para a dança
RECUPERAR_APOS = 15      # silêncio inesperado: manda "tocar" de novo depois disso
DESISTIR_APOS = 60       # e desiste (fecha o player e avisa) depois disso


class YoutubeMusica(ct.Plugin):
    id = "youtube_musica"
    nome = "Música do YouTube"
    categoria = "musica"
    descricao = ("Clique com o botão direito no mascote → Música do YouTube, digite a música e ela toca "
                 "em segundo plano, seguindo o mix do YouTube. Sem abrir nada na sua tela.")
    versao = "1.1"
    icone = "▶️"
    autenticacao = ["nenhuma"]
    permissoes = ["Pesquisar no YouTube o que você digitar (só quando você pedir)",
                  "Abrir o Chrome ou o Edge numa janela invisível, com um perfil só do Mochi (sem suas contas)",
                  "Mandar só para essa janela os comandos de mídia (pausar, continuar, próxima)",
                  "Ver no Mixer de volume do Windows se essa janela está tocando som (não grava nada)"]
    multi_conta = False
    ativo_por_padrao = True  # sem pedido seu, não faz nada (nem acessa a internet)
    intervalo = 1
    eventos = [("musica.tocando", "Começou a tocar (ou voltou do pause)"),
               ("musica.mudou", "Passou para a próxima música do mix"),
               ("musica.pausou", "Pausou, ou o som parou"),
               ("musica.parou", "Parou a música (fechou o player)"),
               ("youtube.aviso", "Recado do player (pesquisando, não achou, parou de tocar...)")]
    acoes = [("tocar", "Pesquisar e tocar uma música"), ("pausar", "Pausar"), ("continuar", "Continuar"),
             ("proxima", "Próxima música"), ("parar", "Parar a música")]
    opcoes = [
        ct.Opcao("navegador", "Navegador usado (invisível)", "escolha", "auto",
                 escolhas=[("auto", "Automático (Chrome, se não tiver, Edge)"), ("chrome", "Google Chrome"),
                           ("edge", "Microsoft Edge")]),
        ct.Opcao("dancar", "Dançar enquanto a música toca", "bool", True),
        ct.Opcao("intensidade", "Intensidade da dança", "escolha", "normal",
                 escolhas=[("suave", "Suave"), ("normal", "Normal"), ("animada", "Animada")]),
        ct.Opcao("estilo", "Passos de dança", "escolha", "variado",
                 escolhas=[("variado", "Variados"), ("pulinhos", "Só pulinhos"), ("bracinhos", "Bracinhos"),
                           ("giro", "Giradinhas")]),
        ct.Opcao("mostrar_nome", "Mostrar o nome da música", "bool", True,
                 dica="Aparece num balãozinho quando a música muda."),
        ct.Opcao("avisar", "Mandar notificação quando a música mudar", "bool", False),
    ]
    requisitos = ""
    limitacoes = ("Precisa do Google Chrome ou do Microsoft Edge instalado (o Edge já vem no Windows). "
                  "Não pula nem silencia propagandas: para isso o Mochi teria que controlar a página por uma "
                  "ferramenta de automação, e com ela o YouTube interrompe o vídeo depois de ~1 minuto. "
                  "O volume é o do Windows. Como não usa sua conta, não tem suas playlists nem o YouTube Premium. "
                  "Se o YouTube mudar o site, a busca pode falhar até uma atualização do Mochi.")
    documentacao = ""

    def __init__(s, player=None, buscar=None, relogio=None):
        super().__init__()
        s._player_fixo = player
        s.player = player
        s._buscar = buscar or yt.buscar
        s._agora = relogio or time.monotonic
        s.fila = queue.Queue()
        s.info = {"aberto": False, "estado": "fechado", "titulo": "", "autor": ""}

    # ---------- pedidos da interface (qualquer thread) ----------
    def pedir(s, acao, termo=""):
        if acao in dict(s.acoes):
            s.fila.put((acao, termo))

    def tocando(s):
        return s.info.get("aberto", False)

    # ---------- thread do plugin ----------
    def _aviso(s, ctx, texto):
        ctx.publicar(ct.Evento("youtube.aviso", s.id, {"texto": texto}))

    def _garantir_player(s, ctx):
        nav = ctx.opcao("navegador")
        if s.player is None or (s._player_fixo is None and s.player.preferencia != nav and not s.player.aberto):
            s.player = yt.Player(navegador=nav)
        return s.player

    def _fechar(s, ctx):
        if s.player is not None and (s.player.aberto or s.player.pid):
            s.player.fechar()
        if ctx.memoria.get("dancando"):
            ctx.publicar(ct.Evento("musica.parou", s.id, {}))
        ctx.memoria.clear()
        s.info = {"aberto": False, "estado": "fechado", "titulo": "", "autor": ""}

    def _parar_danca(s, ctx):
        if ctx.memoria.get("dancando"):
            ctx.publicar(ct.Evento("musica.pausou", s.id, {}))
            ctx.memoria["dancando"] = False

    def _comando(s, ctx, acao, termo):
        m = ctx.memoria
        if acao == "tocar":
            s._aviso(ctx, f"Procurando “{termo}” no YouTube...")
            try:
                achados = s._buscar(termo)
            except OSError:
                s._aviso(ctx, "Não consegui falar com o YouTube. Tem internet?")
                return
            if not achados:
                s._aviso(ctx, f"Não achei nada no YouTube para “{termo}”.")
                return
            v = achados[0]
            p = s._garantir_player(ctx)
            s._parar_danca(ctx)
            try:
                p.abrir(yt.url_do_mix(v["id"]))
            except (FileNotFoundError, RuntimeError) as e:
                s._aviso(ctx, str(e))
                s._fechar(ctx)
                return
            m.clear()
            m.update(aberto_em=s._agora(), ultimo_som=None, titulo=v["titulo"])
            s.info = {"aberto": True, "estado": "carregando", "titulo": v["titulo"], "autor": v["canal"]}
            return
        if s.player is None or not s.player.aberto:
            return
        if acao == "parar":
            s._fechar(ctx)
            return
        try:
            if acao == "pausar":
                if s.player.estado()["som"]:  # play/pause alterna: só manda se está tocando
                    s.player.alternar()
                m["pausado"], m["pausado_em"] = True, s._agora()
                s._parar_danca(ctx)
                s.info = dict(s.info, estado="pausado")
            elif acao == "continuar":
                if not s.player.estado()["som"]:
                    s.player.alternar()
                m["pausado"] = False
                m["ultimo_som"] = s._agora()  # dá um tempinho para o som voltar
            elif acao == "proxima":
                s.player.proxima()
                m["pausado"] = False
                m["ultimo_som"] = s._agora()
        except ConnectionError:
            pass

    def trabalhar(s, ctx):
        m = ctx.memoria
        # pedidos primeiro (espera até ~1 s por um, para responder rápido)
        try:
            acao, termo = s.fila.get(timeout=0.9)
            s._comando(ctx, acao, termo)
            while True:
                acao, termo = s.fila.get_nowait()
                s._comando(ctx, acao, termo)
        except queue.Empty:
            pass
        p = s.player
        if p is None or not p.pid:
            ctx.estado("Parado. Clique com o botão direito no mascote para tocar.")
            return
        if not p.aberto:  # fecharam o navegador por fora (ou caiu)
            s._fechar(ctx)
            return
        e = p.estado()
        agora = s._agora()
        titulo = e["titulo"] or m.get("titulo", "")
        dancar = bool(ctx.opcao("dancar"))
        eco = m.get("pausado") and agora - m.get("pausado_em", 0) < ECO_DA_PAUSA
        if e["som"] and not eco:
            m["ultimo_som"] = agora
            m["cutucou"] = False
            m["pausado"] = False  # se voltou a tocar por fora (tecla de mídia do teclado), vale também
        if m.get("pausado"):
            estado = "pausado"
        else:
            desde = m.get("ultimo_som") or m.get("aberto_em", agora)
            silencio = agora - desde
            estado = "tocando" if m.get("ultimo_som") and silencio <= PAUSA_CURTA else "silencio"
            if estado == "silencio" and silencio >= RECUPERAR_APOS and not m.get("cutucou"):
                m["cutucou"] = True  # tenta destravar uma vez com play/pause (está em silêncio)
                try:
                    p.alternar()
                except ConnectionError:
                    pass
            if estado == "silencio" and silencio >= DESISTIR_APOS:
                tocou = bool(m.get("ultimo_som"))
                s._aviso(ctx, "A música parou de tocar e não voltou. Quer tentar outra?" if tocou else
                         "O YouTube não começou a tocar. Tenta de novo daqui a pouco?")
                s._fechar(ctx)
                return
        if estado == "tocando":
            if not m.get("dancando") or dancar != m.get("dancar"):
                ctx.publicar(ct.Evento("musica.tocando", s.id, {"artista": "", "faixa": titulo}))
                m["dancando"] = True
            elif titulo and titulo != m.get("titulo"):
                txt = f"Tocando: {titulo}" if ctx.opcao("avisar") else None
                ctx.publicar(ct.Evento("musica.mudou", s.id, {"artista": "", "faixa": titulo}, texto=txt,
                                       prioridade=ct.INFORMATIVA))
        else:
            s._parar_danca(ctx)
        m["dancar"] = dancar
        if titulo:
            m["titulo"] = titulo
        visivel = estado if (m.get("ultimo_som") or estado == "pausado") else "carregando"
        s.info = {"aberto": True, "estado": visivel, "titulo": titulo, "autor": ""}
        nome = {"tocando": "Tocando", "pausado": "Pausado", "silencio": "Sem som", "carregando": "Carregando"}[visivel]
        ctx.estado(f"{nome}: {titulo}" if titulo else nome)

    def parar(s, ctx):
        s._fechar(ctx)  # desligaram o plugin ou o Mochi está saindo: fecha o navegador invisível

    # ---------- thread da interface ----------
    def reagir(s, ev, mascote, op):
        if ev.tipo == "youtube.aviso":
            mascote.falar(ev.dados.get("texto", ""))
        elif ev.tipo in ("musica.tocando", "musica.mudou"):
            legenda = f"♪ {ev.dados['faixa']}" if op.get("mostrar_nome") and ev.dados.get("faixa") else None
            if op.get("dancar"):
                mascote.dancar(True, intensidade=op.get("intensidade", "normal"), estilo=op.get("estilo", "variado"),
                               legenda=legenda)
            else:
                mascote.dancar(False)
                if legenda:
                    mascote.falar(legenda)
        elif ev.tipo in ("musica.pausou", "musica.parou"):
            mascote.dancar(False)


PLUGINS = [YoutubeMusica]
