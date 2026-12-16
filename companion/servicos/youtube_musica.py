"""Música do YouTube: você digita o nome de uma música, o Mochi acha no YouTube e toca em segundo plano.

- Nada aparece na tela: o player roda num navegador invisível (veja _youtube.py).
- Depois da primeira música, segue o mix automático do YouTube.
- Propagandas: clica em "Pular" assim que o botão aparece e, se você quiser, tira o som delas enquanto
  não dá para pular. Propagandas sem botão "Pular" não são bloqueadas.
- O mascote dança enquanto toca, igual ao plugin do Spotify.

Sem conta e sem chave de API. A busca usa a página pública de resultados do YouTube.
"""
import queue

from .. import contrato as ct
from . import _youtube as yt

NOMES_ESTADO = {1: "tocando", 2: "pausado", 3: "carregando", 0: "acabou", -1: "carregando", 5: "carregando"}


class YoutubeMusica(ct.Plugin):
    id = "youtube_musica"
    nome = "Música do YouTube"
    categoria = "musica"
    descricao = ("Clique com o botão direito no mascote → Música do YouTube, digite a música e ela toca "
                 "em segundo plano, seguindo o mix do YouTube. Sem abrir nada na sua tela.")
    versao = "1.0"
    icone = "▶️"
    autenticacao = ["nenhuma"]
    permissoes = ["Pesquisar no YouTube o que você digitar (só quando você pedir)",
                  "Abrir o Chrome ou o Edge numa janela invisível, com um perfil só do Mochi (sem suas contas)",
                  "Controlar esse navegador invisível pelo próprio PC (pausar, próxima, pular propaganda)"]
    multi_conta = False
    ativo_por_padrao = True  # sem pedido seu, não faz nada (nem acessa a internet)
    intervalo = 1
    eventos = [("musica.tocando", "Começou a tocar (ou voltou do pause)"),
               ("musica.mudou", "Passou para a próxima música do mix"),
               ("musica.pausou", "Pausou"),
               ("musica.parou", "Parou a música (fechou o player)"),
               ("youtube.aviso", "Recado do player (pesquisando, não achou, propaganda pulada...)")]
    acoes = [("tocar", "Pesquisar e tocar uma música"), ("pausar", "Pausar"), ("continuar", "Continuar"),
             ("proxima", "Próxima música"), ("parar", "Parar a música")]
    opcoes = [
        ct.Opcao("volume", "Volume do YouTube", "int", 70, minimo=0, maximo=100, unidade="%",
                 dica="Só do player do Mochi, não mexe no volume do Windows."),
        ct.Opcao("pular_anuncio", "Pular propagandas quando aparecer o botão \"Pular\"", "bool", True),
        ct.Opcao("silenciar_anuncio", "Tirar o som da propaganda enquanto não dá para pular", "bool", True),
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
                  "Propagandas sem botão \"Pular\" não são puladas, só ficam sem som (se a opção estiver ligada). "
                  "Como não usa sua conta, não tem suas playlists nem o YouTube Premium. "
                  "Se o YouTube mudar o site, a busca ou o pular propaganda podem falhar até uma atualização do Mochi.")
    documentacao = ""

    def __init__(s, player=None, buscar=None):
        super().__init__()
        s._player_fixo = player
        s.player = player
        s._buscar = buscar or yt.buscar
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
        if ctx.memoria.get("estado") in ("tocando", "pausado", "carregando", "anuncio"):
            ctx.publicar(ct.Evento("musica.parou", s.id, {}))
        ctx.memoria.update(estado="fechado", id="", dancar=None)
        s.info = {"aberto": False, "estado": "fechado", "titulo": "", "autor": ""}

    def _comando(s, ctx, acao, termo):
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
            try:
                p.abrir(yt.url_do_mix(v["id"]), volume=ctx.opcao("volume"))
            except FileNotFoundError as e:
                s._aviso(ctx, str(e))
                return
            ctx.memoria.update(estado="carregando", id="")
            s.info = {"aberto": True, "estado": "carregando", "titulo": v["titulo"], "autor": v["canal"]}
            return
        if s.player is None or not s.player.aberto:
            return
        if acao == "parar":
            s._fechar(ctx)
        elif acao == "pausar":
            s.player.pausar()
        elif acao == "continuar":
            s.player.continuar()
        elif acao == "proxima":
            s.player.proxima()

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
        try:
            e = p.estado(bool(ctx.opcao("pular_anuncio")), bool(ctx.opcao("silenciar_anuncio")))
        except (OSError, ConnectionError, RuntimeError):
            return  # página carregando: tenta na próxima rodada
        if e is None:
            return
        if e["pulou"]:
            m["pulos"] = m.get("pulos", 0) + 1
        if e["ad"]:
            ctx.estado("Propaganda" + (" (sem som)" if e["mudo"] else ""))
            s.info = dict(s.info, estado="anuncio")
            return  # durante a propaganda o mascote continua como estava
        estado = NOMES_ESTADO.get(e["estado"], "carregando")
        antes = m.get("estado", "fechado")
        titulo, autor, vid = e["titulo"], e["autor"], e["id"]
        dancar = bool(ctx.opcao("dancar"))
        if estado == "tocando":
            if antes != "tocando" or dancar != m.get("dancar"):
                ctx.publicar(ct.Evento("musica.tocando", s.id, {"artista": autor, "faixa": titulo}))
            elif vid != m.get("id"):
                txt = f"Tocando: {titulo}" if ctx.opcao("avisar") else None
                ctx.publicar(ct.Evento("musica.mudou", s.id, {"artista": autor, "faixa": titulo}, texto=txt,
                                       prioridade=ct.INFORMATIVA))
            m["id"] = vid
        elif estado == "pausado" and antes == "tocando":
            ctx.publicar(ct.Evento("musica.pausou", s.id, {}))
        if estado in ("tocando", "pausado") or antes not in ("tocando", "pausado"):
            m["estado"] = estado
        m["dancar"] = dancar
        if int(e.get("volume", -1)) != int(ctx.opcao("volume")) and estado == "tocando" and not e["mudo"]:
            p.volume(ctx.opcao("volume"))
        s.info = {"aberto": True, "estado": m["estado"], "titulo": titulo, "autor": autor}
        nome = {"tocando": "Tocando", "pausado": "Pausado"}.get(m["estado"], "Carregando")
        extra = f" · {m['pulos']} propaganda(s) pulada(s)" if m.get("pulos") else ""
        ctx.estado(f"{nome}: {titulo}{extra}" if titulo else nome)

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
