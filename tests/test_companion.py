"""Testes do Mochi Companion. Rodar na pasta do projeto:  py -m unittest discover -s tests -v"""
import datetime
import json
import os
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from companion import Companion, contrato as ct  # noqa: E402
from companion.cofre import Cofre, abrir, proteger  # noqa: E402
from companion.configuracoes import Config  # noqa: E402
from companion.eventos import Eventos  # noqa: E402
from companion.notificacoes import Notificacoes, em_horario_silencioso  # noqa: E402
from companion.plugins import Gerente, carregar_catalogo  # noqa: E402
from companion.servicos import sistema as sis  # noqa: E402
from companion.servicos.spotify_local import SpotifyLocal, ler_estado  # noqa: E402


class Disco:
    """Simula o bitu_config.json em memória."""

    def __init__(s, inicial=None):
        s.dados = json.loads(json.dumps(inicial or {"aparencia": {"nome": "Mochi"}}))

    def carregar(s):
        return json.loads(json.dumps(s.dados))

    def salvar(s, d):
        s.dados = json.loads(json.dumps(d))


class MascoteFalso:
    def __init__(s):
        s.avisos, s.dancas, s.gamer, s.falas = [], [], [], []

    def avisar(s, texto, prioridade=3, duracao=7, animar=True):
        s.avisos.append((texto, prioridade))

    def dancar(s, ligar, **kw):
        s.dancas.append(ligar)

    def modo_gamer(s, ligar, motivo=""):
        s.gamer.append(ligar)

    def falar(s, texto, duracao=None):
        s.falas.append(texto)


def esperar(cond, segundos=5.0):
    fim = time.monotonic() + segundos
    while time.monotonic() < fim:
        if cond():
            return True
        time.sleep(0.02)
    return False


# ---------------------------------------------------------------- cofre
class TesteCofre(unittest.TestCase):
    def setUp(s):
        s.dir = tempfile.mkdtemp()
        s.arq = os.path.join(s.dir, "cofre.dat")

    def test_dpapi_ida_e_volta(s):
        segredo = b"token-super-secreto" * 200  # 3,8 KB: maior que o limite do Gerenciador de Credenciais
        cifrado = proteger(segredo)
        s.assertNotIn(b"token-super-secreto", cifrado)
        s.assertEqual(abrir(cifrado), segredo)

    def test_arquivo_nao_tem_texto_puro(s):
        c = Cofre(s.arq)
        c.guardar("gmail:a1:refresh", "meu-refresh-token-123")
        with open(s.arq, "rb") as f:
            s.assertNotIn(b"meu-refresh-token-123", f.read())
        s.assertEqual(Cofre(s.arq).ler("gmail:a1:refresh"), "meu-refresh-token-123")

    def test_apagar_prefixo(s):
        c = Cofre(s.arq)
        c.guardar("gmail:a1:x", "1")
        c.guardar("gmail:b2:x", "2")
        c.guardar("outlook:c3:x", "3")
        s.assertEqual(c.apagar_prefixo("gmail:a1:"), 1)
        s.assertEqual(c.chaves(), ["gmail:b2:x", "outlook:c3:x"])
        c.apagar_prefixo("gmail:")
        s.assertEqual(c.chaves(), ["outlook:c3:x"])

    def test_arquivo_estragado_nao_quebra(s):
        with open(s.arq, "wb") as f:
            f.write(b"lixo")
        s.assertEqual(Cofre(s.arq).ler("x", "padrao"), "padrao")


# ---------------------------------------------------------------- eventos
class TesteEventos(unittest.TestCase):
    def test_prefixo_e_duplicado(s):
        e = Eventos()
        musica, tudo = [], []
        e.ouvir("musica.", musica.append)
        e.ouvir("*", tudo.append)
        e.publicar(ct.Evento("musica.tocando", "sp"))
        e.publicar(ct.Evento("sistema.lembrete", "sis", chave="x"))
        e.publicar(ct.Evento("sistema.lembrete", "sis", chave="x"))  # duplicado
        e.bombear()
        s.assertEqual([x.tipo for x in musica], ["musica.tocando"])
        s.assertEqual(len(tudo), 2)

    def test_ouvinte_com_erro_nao_para_os_outros(s):
        e = Eventos()
        ok = []
        e.ouvir("*", lambda ev: 1 / 0)
        e.ouvir("*", ok.append)
        e.publicar(ct.Evento("a.b", "p"))
        e.bombear()
        s.assertEqual(len(ok), 1)

    def test_publicar_de_outras_threads(s):
        e = Eventos()
        got = []
        e.ouvir("*", got.append)
        ts = [threading.Thread(target=lambda: [e.publicar(ct.Evento("x.y", "p")) for _ in range(100)])
              for _ in range(5)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        while e.bombear():
            pass
        s.assertEqual(len(got), 500)


# ---------------------------------------------------------------- configurações e contas
class PluginOpcoes(ct.Plugin):
    id = "teste"
    multi_conta = True
    opcoes = [ct.Opcao("limite", "Limite", "int", 15, minimo=5, maximo=50),
              ct.Opcao("cor", "Cor", "escolha", "azul", escolhas=[("azul", "Azul"), ("rosa", "Rosa")], por_conta=True)]


class TesteConfig(unittest.TestCase):
    def setUp(s):
        s.disco = Disco({"aparencia": {"nome": "Rex"}, "opcoes": {"parado": True}})
        s.cfg = Config(s.disco.carregar, s.disco.salvar, {"teste": PluginOpcoes})

    def test_nao_mexe_nas_configs_antigas(s):
        s.cfg.set_plugin_ativo("teste", True)
        s.assertEqual(s.disco.dados["aparencia"], {"nome": "Rex"})
        s.assertEqual(s.disco.dados["opcoes"], {"parado": True})
        s.assertTrue(s.disco.dados["companion"]["plugins"]["teste"]["ativo"])

    def test_persiste_apos_reabrir(s):
        s.cfg.set_plugin_ativo("teste", True)
        s.cfg.set_opcao("teste", "limite", 30)
        cid = s.cfg.adicionar_conta("teste", "Pessoal", "eu@x.com")
        cfg2 = Config(s.disco.carregar, s.disco.salvar, {"teste": PluginOpcoes})
        s.assertTrue(cfg2.plugin_ativo("teste"))
        s.assertEqual(cfg2.opcao("teste", "limite"), 30)
        s.assertEqual(cfg2.conta("teste", cid)["identificacao"], "eu@x.com")

    def test_opcao_validada_e_padrao(s):
        s.assertEqual(s.cfg.opcao("teste", "limite"), 15)
        s.cfg.set_opcao("teste", "limite", 999)
        s.assertEqual(s.cfg.opcao("teste", "limite"), 50)
        s.cfg.set_opcao("teste", "cor", "verde")  # não existe: volta ao padrão
        s.assertEqual(s.cfg.opcao("teste", "cor"), "azul")

    def test_opcao_por_conta(s):
        a = s.cfg.adicionar_conta("teste", "A")
        b = s.cfg.adicionar_conta("teste", "B")
        s.cfg.set_opcao("teste", "cor", "rosa", conta=a)
        s.assertEqual(s.cfg.opcao("teste", "cor", a), "rosa")
        s.assertEqual(s.cfg.opcao("teste", "cor", b), "azul")

    def test_muitas_contas_sem_limite(s):
        ids = {s.cfg.adicionar_conta("teste", f"Conta {i}") for i in range(40)}
        s.assertEqual(len(ids), 40)
        s.assertEqual(len(s.cfg.contas("teste")), 40)

    def test_tres_niveis(s):
        a = s.cfg.adicionar_conta("teste", "A")
        b = s.cfg.adicionar_conta("teste", "B")
        s.assertFalse(s.cfg.deve_notificar("teste", a))  # plugin desligado
        s.cfg.set_plugin_ativo("teste", True)
        s.assertTrue(s.cfg.deve_notificar("teste", a))
        s.cfg.set_conta("teste", b, "notificar", False)  # conta B não notifica
        s.assertTrue(s.cfg.deve_notificar("teste", a))
        s.assertFalse(s.cfg.deve_notificar("teste", b))
        s.assertTrue(s.cfg.deve_rodar("teste", b))       # mas continua conectada
        s.cfg.set_plugin_notifica("teste", False)        # plugin inteiro sem notificação
        s.assertFalse(s.cfg.deve_notificar("teste", a))
        s.cfg.set_plugin_notifica("teste", True)
        s.cfg.set_g("ligado", False)                     # global desliga tudo
        s.assertFalse(s.cfg.deve_rodar("teste", a))

    def test_remover_conta_apaga_segredos(s):
        cofre = Cofre(os.path.join(tempfile.mkdtemp(), "c.dat"))
        a = s.cfg.adicionar_conta("teste", "A")
        b = s.cfg.adicionar_conta("teste", "B")
        cofre.guardar(f"teste:{a}:token", "x")
        cofre.guardar(f"teste:{b}:token", "y")
        s.cfg.remover_conta("teste", a, cofre)
        s.assertIsNone(s.cfg.conta("teste", a))
        s.assertEqual(cofre.chaves(), [f"teste:{b}:token"])
        s.assertNotIn("token", json.dumps(s.disco.dados).replace('"teste"', ""))


# ---------------------------------------------------------------- notificações
class TesteNotificacoes(unittest.TestCase):
    def setUp(s):
        s.disco = Disco()
        s.cfg = Config(s.disco.carregar, s.disco.salvar, {"teste": PluginOpcoes})
        s.cfg.set_plugin_ativo("teste", True)
        s.m = MascoteFalso()
        s.n = Notificacoes(s.cfg, s.m, {"teste": "Teste"})

    def ev(s, texto, prio=ct.NORMAL, conta=None):
        e = ct.Evento("x.y", "teste", texto=texto, prioridade=prio, conta=conta)
        e.ts = time.time()
        return e

    def test_prioridade_minima(s):
        s.n.receber(s.ev("info", ct.INFORMATIVA))
        s.n.receber(s.ev("normal", ct.NORMAL))
        s.assertEqual([a[0] for a in s.m.avisos], ["normal"])
        s.assertEqual(len(s.n.historico), 2)  # o informativo vai só para o histórico

    def test_horario_silencioso(s):
        s.assertTrue(em_horario_silencioso("22:00", "07:00", datetime.datetime(2026, 1, 1, 23, 30)))
        s.assertTrue(em_horario_silencioso("22:00", "07:00", datetime.datetime(2026, 1, 1, 6, 59)))
        s.assertFalse(em_horario_silencioso("22:00", "07:00", datetime.datetime(2026, 1, 1, 12, 0)))
        s.assertFalse(em_horario_silencioso("", "", datetime.datetime(2026, 1, 1, 12, 0)))
        agora = datetime.datetime.now()
        s.cfg.dados["global"].update(silencio_inicio=f"{agora.hour:02d}:00",
                                     silencio_fim=f"{(agora.hour + 1) % 24:02d}:00")
        s.n.receber(s.ev("normal"))
        s.n.receber(s.ev("CRÍTICO", ct.CRITICA))
        s.assertEqual([a[0] for a in s.m.avisos], ["CRÍTICO"])

    def test_conta_e_global(s):
        a = s.cfg.adicionar_conta("teste", "A")
        b = s.cfg.adicionar_conta("teste", "B")
        s.cfg.set_conta("teste", b, "notificar", False)
        s.n.receber(s.ev("da A", conta=a))
        s.n.receber(s.ev("da B", conta=b))
        s.assertEqual([x[0] for x in s.m.avisos], ["da A"])
        s.cfg.set_g("notificacoes", False)
        s.n.receber(s.ev("depois", conta=a))
        s.assertEqual(len(s.m.avisos), 1)

    def test_agrupa_rajada(s):
        for i in range(4):
            s.n.receber(s.ev(f"m{i}"))
        s.assertIn("4 avisos de Teste", s.m.avisos[-1][0])

    def test_lidas(s):
        s.n.receber(s.ev("a"))
        s.assertEqual(s.n.nao_lidas(), 1)
        s.n.marcar_todas_lidas()
        s.assertEqual(s.n.nao_lidas(), 0)


# ---------------------------------------------------------------- plugin manager
class PluginOk(ct.Plugin):
    id = "ok"
    intervalo = 0.05
    ativo_por_padrao = True

    def trabalhar(s, ctx):
        ctx.memoria["n"] = ctx.memoria.get("n", 0) + 1
        if ctx.memoria["n"] == 3:
            ctx.publicar(ct.Evento("ok.terceira", s.id))


class PluginQuebrado(ct.Plugin):
    id = "quebrado"
    intervalo = 0.05
    ativo_por_padrao = True
    vezes = 0

    def trabalhar(s, ctx):
        PluginQuebrado.vezes += 1
        raise RuntimeError("API fora do ar")


class PluginMulti(ct.Plugin):
    id = "multi"
    multi_conta = True
    intervalo = 0.05

    def trabalhar(s, ctx):
        ctx.guardar_segredo("visto", "sim")
        ctx.estado(f"conta {ctx.conta}")


class PluginSemConfig(ct.Plugin):
    id = "semconfig"
    ativo_por_padrao = True

    def configurado(s, cfg):
        return False


class TesteGerente(unittest.TestCase):
    def setUp(s):
        s.disco = Disco()
        cat = {c.id: c for c in (PluginOk, PluginQuebrado, PluginMulti, PluginSemConfig)}
        s.cfg = Config(s.disco.carregar, s.disco.salvar, cat)
        s.ev = Eventos()
        s.cofre = Cofre(os.path.join(tempfile.mkdtemp(), "c.dat"))
        s.g = Gerente(cat, s.cfg, s.ev, s.cofre)
        s.cfg.ao_mudar.append(s.g.sincronizar)

    def tearDown(s):
        s.g.parar_todos()

    def test_erro_isolado(s):
        got = []
        s.ev.ouvir("ok.", got.append)
        s.g.sincronizar()
        s.assertTrue(esperar(lambda: s.ev.bombear() or got))
        s.assertEqual(s.g.estado("ok")[0], ct.ATIVO)
        s.assertTrue(esperar(lambda: s.g.estado("quebrado")[0] == ct.ERRO))
        s.assertIn("API fora do ar", s.g.estado("quebrado")[1])
        s.assertEqual(s.g.estado("semconfig")[0], ct.PRECISA_CONFIGURAR)
        s.assertNotIn(("semconfig", None), s.g.rodando())

    def test_backoff_nao_martela_a_api(s):
        PluginQuebrado.vezes = 0
        s.g.sincronizar()
        time.sleep(1.0)
        s.assertLessEqual(PluginQuebrado.vezes, 2)  # 1ª falha, depois espera 5 s

    def test_desligar_para_a_thread(s):
        s.g.sincronizar()
        s.assertIn(("ok", None), s.g.rodando())
        s.cfg.set_plugin_ativo("ok", False)
        s.assertNotIn(("ok", None), s.g.rodando())
        s.assertEqual(s.g.estado("ok")[0], ct.DESLIGADO)

    def test_global_desliga_tudo(s):
        s.g.sincronizar()
        s.cfg.set_g("ligado", False)
        s.assertEqual(s.g.rodando(), [])

    def test_uma_thread_por_conta(s):
        s.cfg.set_plugin_ativo("multi", True)
        s.assertEqual(s.g.estado("multi")[0], ct.PRECISA_CONFIGURAR)  # sem contas
        a = s.cfg.adicionar_conta("multi", "A")
        b = s.cfg.adicionar_conta("multi", "B")
        c = s.cfg.adicionar_conta("multi", "C")
        s.cfg.set_conta("multi", c, "ativa", False)
        s.cofre.apagar_prefixo(f"multi:{c}:")  # pode ter rodado uma vez antes de ser desativada
        rod = [r for r in s.g.rodando() if r[0] == "multi"]
        s.assertEqual(sorted(rod), sorted([("multi", a), ("multi", b)]))
        s.assertTrue(esperar(lambda: s.g.estado_de("multi", a)[1] == f"conta {a}"))
        s.assertTrue(esperar(lambda: s.cofre.ler(f"multi:{b}:visto") == "sim"))
        s.assertIsNone(s.cofre.ler(f"multi:{c}:visto"))
        s.cfg.remover_conta("multi", a, s.cofre)
        s.assertNotIn(("multi", a), s.g.rodando())
        s.assertIsNone(s.cofre.ler(f"multi:{a}:visto"))

    def test_sem_plugins_ligados_sem_threads(s):
        for pid in ("ok", "quebrado", "semconfig"):
            s.cfg.set_plugin_ativo(pid, False)
        s.assertEqual(s.g.rodando(), [])


# ---------------------------------------------------------------- catálogo
class TesteCatalogo(unittest.TestCase):
    def test_catalogo_completo(s):
        cat = carregar_catalogo()
        for pid in ("sistema", "spotify_local", "jira", "gmail", "outlook", "whatsapp_business", "claude"):
            s.assertIn(pid, cat)
        categorias = dict(ct.CATEGORIAS)
        for cls in cat.values():
            s.assertIn(cls.categoria, categorias, cls.id)
            s.assertTrue(cls.nome and cls.descricao, cls.id)
        s.assertTrue(all(getattr(cat[p], "planejado", False) for p in ("gmail", "outlook", "spotify")))
        s.assertFalse(getattr(cat["spotify_local"], "planejado", False))

    def test_modulo_quebrado_nao_derruba(s):
        logs = []
        cat = carregar_catalogo(["companion.servicos.nao_existe", "companion.servicos.sistema"],
                                log=lambda *a: logs.append(a))
        s.assertEqual(list(cat), ["sistema"])
        s.assertTrue(logs)


# ---------------------------------------------------------------- Spotify deste PC
class Ctx:
    def __init__(s, opcoes):
        s.memoria, s.op, s.eventos, s.msg = {}, opcoes, [], ""

    def opcao(s, k):
        return s.op[k]

    def publicar(s, ev):
        s.eventos.append(ev)

    def estado(s, msg):
        s.msg = msg


class TesteSpotifyLocal(unittest.TestCase):
    def test_ler_estado(s):
        s.assertEqual(ler_estado([]), ("fechado", "", ""))
        s.assertEqual(ler_estado(["Spotify Premium"]), ("pausado", "", ""))
        s.assertEqual(ler_estado(["Spotify Free", "Default IME"]), ("pausado", "", ""))
        s.assertEqual(ler_estado(["Pitty - Me Adora"]), ("tocando", "Pitty", "Me Adora"))
        s.assertEqual(ler_estado(["Legião Urbana - Tempo Perdido - Remaster"])[2], "Tempo Perdido - Remaster")
        s.assertEqual(ler_estado(["Advertisement"])[0], "anuncio")
        s.assertEqual(ler_estado(["Spotify - Advertisement"])[0], "anuncio")

    def test_sequencia_e_reacao(s):
        titulos = []
        p = SpotifyLocal(ler_titulos=lambda: list(titulos))
        op = {o.chave: o.padrao for o in p.opcoes}
        ctx = Ctx(op)
        m = MascoteFalso()
        seq = [["Spotify Premium"], ["Pitty - Me Adora"], ["Pitty - Me Adora"], ["Pitty - Na Sua Estante"],
               ["Spotify Premium"], []]
        for t in seq:
            titulos[:] = t
            p.trabalhar(ctx)
        tipos = [e.tipo for e in ctx.eventos]
        s.assertEqual(tipos, ["musica.tocando", "musica.mudou", "musica.pausou", "musica.parou"])
        for ev in ctx.eventos:
            p.reagir(ev, m, op)
        s.assertEqual(m.dancas, [True, True, False, False])

    def test_desligar_danca_no_meio(s):
        titulos = ["Pitty - Me Adora"]
        p = SpotifyLocal(ler_titulos=lambda: list(titulos))
        op = {o.chave: o.padrao for o in p.opcoes}
        ctx, m = Ctx(op), MascoteFalso()
        p.trabalhar(ctx)
        p.reagir(ctx.eventos[-1], m, op)
        op["dancar"] = False
        p.trabalhar(ctx)
        p.reagir(ctx.eventos[-1], m, op)
        s.assertEqual(len(ctx.eventos), 2)
        s.assertEqual(m.dancas, [True, False])

    def test_janela_real_de_um_processo_spotify(s):
        """Abre uma janela de verdade num processo chamado Spotify.exe e lê pelo Windows."""
        import shutil
        import subprocess
        from companion.servicos import _win
        pasta = tempfile.mkdtemp()
        exe = os.path.join(pasta, "Spotify.exe")
        shutil.copy(sys.executable, exe)
        for dll in os.listdir(os.path.dirname(sys.executable)):
            if dll.lower().endswith(".dll"):
                shutil.copy(os.path.join(os.path.dirname(sys.executable), dll), pasta)
        cod = ("import tkinter as tk,sys;r=tk.Tk();r.title('Banda Teste - Música Teste');"
               "r.geometry('200x50+0+0');r.after(6000,r.destroy);r.mainloop()")
        env = dict(os.environ, PYTHONHOME=sys.base_prefix)
        proc = subprocess.Popen([exe, "-c", cod], env=env)
        try:
            ok = esperar(lambda: ler_estado(_win.titulos_do_programa("spotify.exe"))[0] == "tocando", 8)
            s.assertTrue(ok, _win.titulos_do_programa("spotify.exe"))
            s.assertEqual(ler_estado(_win.titulos_do_programa("spotify.exe"))[1:], ("Banda Teste", "Música Teste"))
        finally:
            proc.kill()
            proc.wait(5)


# ---------------------------------------------------------------- Sistema
class TesteSistema(unittest.TestCase):
    def novo(s, bat, foco, agora=datetime.datetime(2026, 12, 15, 9, 31)):
        p = sis.Sistema(bateria=lambda: dict(bat), em_foco=lambda: (foco[0], ""), agora=lambda: agora)
        op = {o.chave: o.padrao for o in p.opcoes}
        return p, Ctx(op)

    def test_bateria_avisa_uma_vez(s):
        bat = {"tem_bateria": True, "na_tomada": False, "porcento": 40}
        p, ctx = s.novo(bat, ["C:\\Windows\\explorer.exe"])
        p.trabalhar(ctx)
        for pct in (14, 13, 12):
            bat["porcento"] = pct
            ctx.memoria["prox_bateria"] = 0
            p.trabalhar(ctx)
        baixas = [e for e in ctx.eventos if e.tipo == "sistema.bateria_baixa"]
        s.assertEqual(len(baixas), 1)
        s.assertEqual(baixas[0].prioridade, ct.IMPORTANTE)
        bat["na_tomada"] = True           # carregou...
        ctx.memoria["prox_bateria"] = 0
        p.trabalhar(ctx)
        bat.update(na_tomada=False, porcento=4)  # ...e descarregou de novo: avisa de novo, crítico
        ctx.memoria["prox_bateria"] = 0
        p.trabalhar(ctx)
        baixas = [e for e in ctx.eventos if e.tipo == "sistema.bateria_baixa"]
        s.assertEqual(len(baixas), 2)
        s.assertEqual(baixas[1].prioridade, ct.CRITICA)

    def test_pc_sem_bateria(s):
        p, ctx = s.novo({"tem_bateria": False, "na_tomada": True, "porcento": None}, ["C:\\x.exe"])
        p.trabalhar(ctx)
        s.assertFalse([e for e in ctx.eventos if e.tipo.startswith("sistema.bateria")])

    def test_jogo(s):
        foco = ["C:\\Program Files (x86)\\Steam\\steamapps\\common\\Hades\\Hades.exe"]
        p, ctx = s.novo({"tem_bateria": False, "na_tomada": True, "porcento": None}, foco)
        p.trabalhar(ctx)
        p.trabalhar(ctx)
        foco[0] = "C:\\Windows\\explorer.exe"
        p.trabalhar(ctx)
        tipos = [e.tipo for e in ctx.eventos]
        s.assertEqual(tipos, ["sistema.jogo_aberto", "sistema.jogo_fechado"])
        m = MascoteFalso()
        for e in ctx.eventos:
            p.reagir(e, m, ctx.op)
        s.assertEqual(m.gamer, [True, False])

    def test_lista_de_jogos(s):
        s.assertTrue(sis.e_jogo("D:\\Jogos\\Minecraft\\javaw.exe", sis.lista_exes("minecraft, javaw")))
        s.assertFalse(sis.e_jogo("C:\\Program Files (x86)\\Steam\\steam.exe"))
        s.assertFalse(sis.e_jogo("C:\\Epic Games\\Jogo\\jogo.exe", ignorar=sis.lista_exes("jogo.exe")))

    def test_lembretes(s):
        s.assertEqual(sis.ler_lembretes("09:30 Daily\nlixo\n25:00 x\n14:00"), [(570, "Daily"), (840, "Lembrete!")])
        p, ctx = s.novo({"tem_bateria": False, "na_tomada": True, "porcento": None}, ["C:\\x.exe"])
        ctx.op["lembretes"] = "09:30 Daily do time\n18:00 Ir embora"
        p.trabalhar(ctx)
        p.trabalhar(ctx)
        lem = [e for e in ctx.eventos if e.tipo == "sistema.lembrete"]
        s.assertEqual([e.texto for e in lem], ["⏰ Daily do time"])


# ---------------------------------------------------------------- tudo junto
class TesteCompanion(unittest.TestCase):
    def test_evento_vira_reacao_e_notificacao(s):
        class Pet:
            pass
        disco = Disco()
        cat = {"sistema": sis.Sistema}
        comp = Companion(None, disco.carregar, disco.salvar, tempfile.mkdtemp(), catalogo=cat)
        m = MascoteFalso()
        comp.mascote = m
        comp.notificacoes.mascote = m
        try:
            ev = ct.Evento("sistema.jogo_aberto", "sistema", {"exe": "x.exe"})
            comp.eventos.publicar(ev)
            comp.eventos.publicar(ct.Evento("sistema.bateria_baixa", "sistema", texto="Bateria em 10%!",
                                            prioridade=ct.IMPORTANTE))
            comp.bombear()
            s.assertEqual(m.gamer, [True])
            s.assertEqual(m.avisos, [("Bateria em 10%!", ct.IMPORTANTE)])
        finally:
            comp.encerrar()


if __name__ == "__main__":
    unittest.main()
