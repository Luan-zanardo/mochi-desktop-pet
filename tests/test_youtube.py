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
        with s.assertRaises(ValueError):
            yt.url_do_mix("x&list=evil")

    def test_cdp_so_conecta_no_proprio_pc(s):
        with s.assertRaises(ValueError):
            yt.CDP("ws://10.0.0.5:9222/devtools/page/1")


class PlayerFalso:
    def __init__(s):
        s.aberto, s.pid, s.preferencia = False, 0, "auto"
        s.urls, s.chamadas = [], []
        s.e = None

    def abrir(s, url, volume=60):
        s.urls.append((url, volume))
        s.aberto, s.pid = True, 123

    def fechar(s):
        s.chamadas.append("fechar")
        s.aberto, s.pid = False, 0

    def estado(s, pular, silenciar):
        s.chamadas.append(("estado", pular, silenciar))
        return s.e

    def pausar(s):
        s.chamadas.append("pausar")

    def continuar(s):
        s.chamadas.append("continuar")

    def proxima(s):
        s.chamadas.append("proxima")

    def volume(s, v):
        s.chamadas.append(("volume", v))


def est(estado=1, ad=False, titulo="Tempo Perdido", vid="tI9kSZgMLsc", pulou=False, mudo=False, volume=70):
    return {"ok": True, "estado": estado, "ad": ad, "pulou": pulou, "mudo": mudo, "volume": volume,
            "titulo": titulo, "autor": "Legião", "id": vid, "pular": None}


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


class TestePlugin(unittest.TestCase):
    def setUp(s):
        s.pl = PlayerFalso()
        s.buscas = []

        def buscar(termo):
            s.buscas.append(termo)
            return [] if termo == "nada" else [{"id": "tI9kSZgMLsc", "titulo": "Tempo Perdido", "canal": "Legião"}]

        s.p = YoutubeMusica(player=s.pl, buscar=buscar)
        s.ctx = Ctx()

    def rodada(s, e=None):
        s.pl.e = e
        s.p.trabalhar(s.ctx)

    def test_parado_nao_faz_nada(s):
        s.rodada()
        s.assertEqual(s.buscas, [])
        s.assertEqual(s.pl.chamadas, [])
        s.assertFalse(s.p.tocando())

    def test_tocar_dancar_pausar_parar(s):
        s.p.pedir("tocar", "tempo perdido")
        s.rodada(None)
        s.assertEqual(s.pl.urls, [("https://www.youtube.com/watch?v=tI9kSZgMLsc&list=RDtI9kSZgMLsc", 70)])
        s.assertEqual(s.ctx.tipos(), ["youtube.aviso"])  # "Procurando..."
        s.assertTrue(s.p.tocando())
        s.rodada(est(1))
        s.assertEqual(s.ctx.tipos(), ["musica.tocando"])
        s.rodada(est(1))
        s.assertEqual(s.ctx.tipos(), [])
        s.rodada(est(1, titulo="Pais e Filhos", vid="BBBBBBBBBBB"))  # o mix passou para a próxima
        s.assertEqual(s.ctx.tipos(), ["musica.mudou"])
        s.p.pedir("pausar")
        s.rodada(est(2))
        s.assertIn("pausar", s.pl.chamadas)
        s.assertEqual(s.ctx.tipos(), ["musica.pausou"])
        s.assertEqual(s.p.info["estado"], "pausado")
        s.p.pedir("continuar")
        s.rodada(est(1, vid="BBBBBBBBBBB"))
        s.assertEqual(s.ctx.tipos(), ["musica.tocando"])
        s.p.pedir("proxima")
        s.rodada(est(1, vid="BBBBBBBBBBB"))
        s.assertIn("proxima", s.pl.chamadas)
        s.p.pedir("parar")
        s.rodada()
        s.assertIn("fechar", s.pl.chamadas)
        s.assertEqual(s.ctx.tipos(), ["musica.parou"])
        s.assertFalse(s.p.tocando())

    def test_propaganda_nao_mexe_na_danca(s):
        s.p.pedir("tocar", "x")
        s.rodada(est(1))
        s.ctx.tipos()
        s.rodada(est(-1, ad=True, mudo=True))
        s.assertEqual(s.ctx.tipos(), [])
        s.assertEqual(s.p.info["estado"], "anuncio")
        s.assertIn("Propaganda", s.ctx.msg)
        s.rodada(est(-1, ad=True, pulou=True, mudo=True))
        s.rodada(est(1))
        s.assertEqual(s.ctx.tipos(), [])  # voltou à mesma música: segue dançando sem evento novo
        s.assertIn("1 propaganda(s) pulada(s)", s.ctx.msg)

    def test_opcoes_de_propaganda_chegam_no_player(s):
        s.ctx.op.update(pular_anuncio=False, silenciar_anuncio=True)
        s.p.pedir("tocar", "x")
        s.rodada(est(1))
        s.assertIn(("estado", False, True), s.pl.chamadas)

    def test_volume_mudado_na_central(s):
        s.p.pedir("tocar", "x")
        s.rodada(est(1, volume=70))
        s.assertNotIn(("volume", 40), s.pl.chamadas)
        s.ctx.op["volume"] = 40
        s.rodada(est(1, volume=70))
        s.assertIn(("volume", 40), s.pl.chamadas)

    def test_nao_achou_e_sem_internet(s):
        s.p.pedir("tocar", "nada")
        s.rodada()
        textos = [e.dados["texto"] for e in s.ctx.eventos]
        s.assertIn("Não achei nada no YouTube para “nada”.", textos)
        s.assertEqual(s.pl.urls, [])

        def sem_rede(termo):
            raise OSError("sem rede")
        s.p._buscar = sem_rede
        s.ctx.eventos.clear()
        s.p.pedir("tocar", "x")
        s.rodada()
        s.assertIn("Tem internet?", s.ctx.eventos[-1].dados["texto"])

    def test_navegador_fechado_por_fora(s):
        s.p.pedir("tocar", "x")
        s.rodada(est(1))
        s.ctx.tipos()
        s.pl.aberto = False  # o processo morreu
        s.rodada()
        s.assertEqual(s.ctx.tipos(), ["musica.parou"])
        s.assertFalse(s.p.tocando())

    def test_desligar_plugin_fecha_o_player(s):
        s.p.pedir("tocar", "x")
        s.rodada(est(1))
        s.p.parar(s.ctx)
        s.assertIn("fechar", s.pl.chamadas)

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
