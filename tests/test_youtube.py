"""Testes do plugin Música do YouTube (sem internet e sem abrir navegador)."""
import io
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from companion import contrato as ct  # noqa: E402
from companion.plugins import carregar_catalogo  # noqa: E402
from companion.servicos import _youtube as yt  # noqa: E402
from companion.servicos.youtube_musica import YoutubeMusica  # noqa: E402


def pagina(videos):
    """Monta uma página de resultados parecida com a do YouTube."""
    itens = [{"videoRenderer": v} for v in videos]
    dados = {"contents": {"twoColumnSearchResultsRenderer": {"primaryContents": {"sectionListRenderer": {
        "contents": [{"itemSectionRenderer": {"contents": [{"adSlotRenderer": {}}] + itens}}]}}}}}
    return f"<html><script>var ytInitialData = {json.dumps(dados)};</script></html>"


def video(vid, titulo, canal="Canal", duracao="3:30"):
    v = {"videoId": vid, "title": {"runs": [{"text": titulo}]}, "ownerText": {"runs": [{"text": canal}]}}
    if duracao:
        v["lengthText"] = {"simpleText": duracao}
    return v


class TesteBusca(unittest.TestCase):
    def test_le_resultados(s):
        html = pagina([video("AAAAAAAAAAA", "Ao vivo agora", duracao=None),
                       video("tI9kSZgMLsc", "Tempo Perdido", "Legião"),
                       video("ruim", "id inválido"),
                       video("M4uG1MmZVl0", "Outra")])
        r = yt.ler_resultados(html)
        s.assertEqual([x["id"] for x in r], ["tI9kSZgMLsc", "M4uG1MmZVl0"])  # sem live e sem id estranho
        s.assertEqual(r[0], {"id": "tI9kSZgMLsc", "titulo": "Tempo Perdido", "canal": "Legião", "duracao": "3:30"})

    def test_pagina_estranha_nao_quebra(s):
        s.assertEqual(yt.ler_resultados("<html>nada</html>"), [])
        s.assertEqual(yt.ler_resultados("var ytInitialData = {quebrado;</script>"), [])

    def test_buscar_monta_a_url(s):
        pedidos = []

        def abrir(req, timeout):
            pedidos.append(req.full_url)
            return io.BytesIO(pagina([video("tI9kSZgMLsc", "Tempo Perdido")]).encode())

        r = yt.buscar("legião urbana & cia", abrir=abrir)
        s.assertEqual(r[0]["id"], "tI9kSZgMLsc")
        s.assertTrue(pedidos[0].startswith("https://www.youtube.com/results?search_query=legi%C3%A3o+urbana+%26+cia"))
        s.assertEqual(yt.buscar("   ", abrir=abrir), [])
        s.assertEqual(len(pedidos), 1)

    def test_url_do_mix(s):
        s.assertEqual(yt.url_do_mix("tI9kSZgMLsc"), "https://www.youtube.com/watch?v=tI9kSZgMLsc&list=RDtI9kSZgMLsc")
        s.assertEqual(yt.url_do_mix("tI9kSZgMLsc", 83, "RDabc"),
                      "https://www.youtube.com/watch?v=tI9kSZgMLsc&list=RDabc&t=83s")
        with s.assertRaises(ValueError):
            yt.url_do_mix("tI9kSZgMLsc", 0, "RD&x=1")
        with s.assertRaises(ValueError):
            yt.url_do_mix("x&list=evil")

    def test_titulo_da_janela(s):
        s.assertEqual(yt.limpar_titulo("(2) Coldplay - Yellow (Official Video) - YouTube"),
                      "Coldplay - Yellow (Official Video)")
        s.assertEqual(yt.limpar_titulo("YouTube"), "")
        s.assertEqual(yt.limpar_titulo("www.youtube.com_/watch"), "")

    def test_nada_de_devtools(s):
        """Com --remote-debugging-* o YouTube corta o vídeo em ~1 min: o player não pode usar."""
        import inspect
        s.assertNotIn("--remote-debugging", inspect.getsource(yt.Player.abrir).replace("Nada de --remote-debugging", ""))


class PlayerFalso:
    def __init__(s):
        s.aberto, s.pid, s.preferencia = False, 0, "auto"
        s.urls, s.chamadas = [], []
        s.som, s.titulo = False, ""

    def abrir(s, url):
        s.urls.append(url)
        s.aberto, s.pid = True, 123

    def fechar(s):
        s.chamadas.append("fechar")
        s.aberto, s.pid = False, 0

    def estado(s):
        return {"titulo": s.titulo, "som": s.som, "pico": 0.3 if s.som else 0.0}

    def alternar(s):
        s.chamadas.append("alternar")
        s.som = not s.som

    def proxima(s):
        s.chamadas.append("proxima")


class Ctx:
    def __init__(s):
        s.memoria, s.eventos, s.msg = {}, [], ""
        s.op = {o.chave: o.padrao for o in YoutubeMusica.opcoes}

    def opcao(s, k):
        return s.op[k]

    def publicar(s, ev):
        s.eventos.append(ev)

    def estado(s, msg):
        s.msg = msg

    def tipos(s):
        t = [e.tipo for e in s.eventos]
        s.eventos.clear()
        return t

    def textos(s):
        return [e.dados.get("texto", "") for e in s.eventos]


class TestePlugin(unittest.TestCase):
    def setUp(s):
        s.pl = PlayerFalso()
        s.buscas = []

        def buscar(termo):
            s.buscas.append(termo)
            return [] if termo == "nada" else [{"id": "tI9kSZgMLsc", "titulo": "Tempo Perdido", "canal": "Legião"}]

        s.relogio = [1000.0]
        s.p = YoutubeMusica(player=s.pl, buscar=buscar, relogio=lambda: s.relogio[0])
        original = s.p.fila.get
        s.p.fila.get = lambda block=True, timeout=None: original(False)  # testes sem a espera de 0,9 s
        s.ctx = Ctx()

    def rodada(s, som=None, titulo=None, passa=1.0):
        s.relogio[0] += passa
        if som is not None:
            s.pl.som = som
        if titulo is not None:
            s.pl.titulo = titulo
        s.p.trabalhar(s.ctx)

    def tocando(s, titulo="Legião Urbana - Tempo Perdido"):
        s.p.pedir("tocar", "tempo perdido")
        s.rodada(som=False)
        s.rodada(som=True, titulo=titulo)
        s.ctx.tipos()

    def test_parado_nao_faz_nada(s):
        s.rodada()
        s.assertEqual(s.buscas, [])
        s.assertEqual(s.pl.chamadas, [])
        s.assertFalse(s.p.tocando())

    def test_so_danca_com_som(s):
        s.p.pedir("tocar", "tempo perdido")
        s.rodada(som=False)
        s.assertEqual(s.pl.urls, ["https://www.youtube.com/watch?v=tI9kSZgMLsc&list=RDtI9kSZgMLsc"])
        s.assertEqual(s.ctx.tipos(), ["youtube.aviso"])  # "Procurando..."
        s.assertEqual(s.p.info["estado"], "carregando")
        s.rodada(som=False)
        s.assertEqual(s.ctx.tipos(), [])  # abriu, mas ainda sem som: não dança
        s.rodada(som=True, titulo="Legião Urbana - Tempo Perdido")
        s.assertEqual(s.ctx.tipos(), ["musica.tocando"])
        s.assertEqual(s.ctx.msg, "Tocando: Legião Urbana - Tempo Perdido")

    def test_som_parou_para_de_dancar(s):
        """O caso relatado: a música parou e o bichinho continuava dançando."""
        s.tocando()
        s.rodada(som=False)
        s.rodada(som=False, passa=2)
        s.assertEqual(s.ctx.tipos(), [])  # troca de música/buffer: até 4 s não para
        s.rodada(som=False, passa=2)
        s.assertEqual(s.ctx.tipos(), ["musica.pausou"])
        s.assertEqual(s.p.info["estado"], "silencio")
        s.rodada(som=True)
        s.assertEqual(s.ctx.tipos(), ["musica.tocando"])  # o som voltou: dança de novo

    def test_silencio_longo_cutuca_e_desiste(s):
        s.tocando()
        s.rodada(som=False, passa=16)
        s.assertEqual(s.pl.chamadas.count("alternar"), 1)  # tenta destravar uma vez
        s.pl.som = False  # não adiantou
        s.rodada(som=False, passa=10)
        s.assertEqual(s.pl.chamadas.count("alternar"), 1)
        s.rodada(som=False, passa=40)
        s.assertIn("A música parou de tocar e não voltou. Quer tentar outra?", s.ctx.textos())
        s.assertIn("fechar", s.pl.chamadas)
        s.assertFalse(s.p.tocando())

    def test_nunca_comecou(s):
        s.p.pedir("tocar", "x")
        s.rodada(som=False)
        s.rodada(som=False, passa=61)
        s.assertIn("O YouTube não começou a tocar. Tenta de novo daqui a pouco?", s.ctx.textos())

    def test_trocou_de_musica(s):
        s.tocando()
        s.rodada(som=True, titulo="Legião Urbana - Pais e Filhos")
        s.assertEqual(s.ctx.tipos(), ["musica.mudou"])
        s.rodada(som=True)
        s.assertEqual(s.ctx.tipos(), [])

    def test_pausar_continuar_proxima_parar(s):
        s.tocando()
        s.p.pedir("pausar")
        s.rodada(som=True, passa=0.5)  # eco: o medidor ainda mostra som logo depois de pausar
        s.assertEqual(s.pl.chamadas.count("alternar"), 1)
        s.assertEqual(s.ctx.tipos(), ["musica.pausou"])
        s.assertEqual(s.p.info["estado"], "pausado")
        s.rodada(som=False, passa=120)
        s.assertNotIn("fechar", s.pl.chamadas)  # pausado não conta como travado
        s.assertEqual(s.ctx.tipos(), [])
        s.p.pedir("continuar")
        s.rodada()
        s.assertEqual(s.pl.chamadas.count("alternar"), 2)
        s.assertEqual(s.ctx.tipos(), ["musica.tocando"])
        s.p.pedir("continuar")  # já está tocando: não pode alternar (senão pausaria)
        s.rodada()
        s.assertEqual(s.pl.chamadas.count("alternar"), 2)
        s.p.pedir("proxima")
        s.rodada(som=False)
        s.assertIn("proxima", s.pl.chamadas)
        s.assertEqual(s.ctx.tipos(), [])  # sem som por um instante na troca: segue dançando
        s.p.pedir("parar")
        s.rodada()
        s.assertIn("fechar", s.pl.chamadas)
        s.assertEqual(s.ctx.tipos(), ["musica.parou"])
        s.assertFalse(s.p.tocando())

    def test_tocar_outra_reabre(s):
        s.tocando()
        s.p.pedir("tocar", "outra")
        s.rodada(som=False)
        s.assertEqual(len(s.pl.urls), 2)
        s.assertIn("musica.pausou", s.ctx.tipos())

    def test_nao_achou_e_sem_internet(s):
        s.p.pedir("tocar", "nada")
        s.rodada()
        s.assertIn("Não achei nada no YouTube para “nada”.", s.ctx.textos())
        s.assertEqual(s.pl.urls, [])

        def sem_rede(termo):
            raise OSError("sem rede")
        s.p._buscar = sem_rede
        s.ctx.eventos.clear()
        s.p.pedir("tocar", "x")
        s.rodada()
        s.assertIn("Tem internet?", s.ctx.eventos[-1].dados["texto"])

    def test_navegador_fechado_por_fora(s):
        s.tocando()
        s.pl.aberto = False  # o processo morreu
        s.rodada()
        s.assertEqual(s.ctx.tipos(), ["musica.parou"])
        s.assertFalse(s.p.tocando())

    def test_desligar_plugin_fecha_o_player(s):
        s.tocando()
        s.p.parar(s.ctx)
        s.assertIn("fechar", s.pl.chamadas)

    def test_desligar_a_danca_na_central(s):
        s.tocando()
        s.ctx.op["dancar"] = False
        s.rodada(som=True)
        s.assertEqual(s.ctx.tipos(), ["musica.tocando"])  # reage de novo, agora sem dança

    def test_pedido_desconhecido_ignorado(s):
        s.p.pedir("apagar_tudo")
        s.assertTrue(s.p.fila.empty())

    def test_reacao(s):
        class M:
            def __init__(m):
                m.dancas, m.falas = [], []

            def dancar(m, ligar, **kw):
                m.dancas.append((ligar, kw.get("legenda")))

            def falar(m, t, duracao=None):
                m.falas.append(t)
        m = M()
        op = {o.chave: o.padrao for o in YoutubeMusica.opcoes}
        s.p.reagir(ct.Evento("musica.tocando", "youtube_musica", {"faixa": "Tempo Perdido"}), m, op)
        s.p.reagir(ct.Evento("musica.parou", "youtube_musica", {}), m, op)
        s.p.reagir(ct.Evento("youtube.aviso", "youtube_musica", {"texto": "oi"}), m, op)
        s.assertEqual(m.dancas, [(True, "♪ Tempo Perdido"), (False, None)])
        s.assertEqual(m.falas, ["oi"])

    def test_no_catalogo(s):
        cat = carregar_catalogo()
        s.assertIn("youtube_musica", cat)
        s.assertFalse(getattr(cat["youtube_musica"], "planejado", False))


if __name__ == "__main__":
    unittest.main()
