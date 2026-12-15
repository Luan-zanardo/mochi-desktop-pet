"""Vários monitores e dados do mapa da rede (sem abrir janelas)."""
import importlib.util
import os
import sys
import types
import unittest

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARQ = os.path.join(AQUI, "ajudante.pyw")
sys.path.insert(0, AQUI)
_spec = importlib.util.spec_from_loader("ajudante_teste", loader=None)
aj = importlib.util.module_from_spec(_spec)
aj.__file__ = ARQ
exec(compile(open(ARQ, encoding="utf-8").read(), ARQ, "exec"), aj.__dict__)
Pet = aj.Pet

# dois monitores como os deste PC de desenvolvimento: o 2º à direita e 92 px mais alto
TELAS = [{"x0": 0, "x1": 1366, "teto": 92, "fundo": 860, "chao": 812, "principal": True},
         {"x0": 1366, "x1": 2966, "teto": 0, "fundo": 900, "chao": 852, "principal": False}]


def falso(telas=TELAS, x=100):
    f = types.SimpleNamespace(telas=telas, x=x, S=3)
    f.tela_em = types.MethodType(Pet.tela_em, f)
    f.chao_em = types.MethodType(Pet.chao_em, f)
    return f


class TestTelas(unittest.TestCase):
    def test_monitores_detectados(self):
        mons = aj.monitores()
        self.assertGreaterEqual(len(mons), 1)
        self.assertEqual(sum(1 for m in mons if m[2]), 1, "exatamente um monitor principal")
        for limites, util, _ in mons:
            self.assertLessEqual(util[3], limites[3], "área útil dentro do monitor")

    def test_chao_de_cada_monitor(self):
        f = falso()
        self.assertEqual(f.chao_em(500), 812)
        self.assertEqual(f.chao_em(2000), 852)
        self.assertEqual(f.chao_em(1366), 852, "a emenda pertence ao monitor da direita")

    def test_fora_dos_monitores_usa_o_mais_perto(self):
        f = falso()
        self.assertEqual(f.chao_em(-50), 812)
        self.assertEqual(f.chao_em(5000), 852)

    def test_monitores_empilhados_usa_o_de_baixo(self):
        telas = [{"x0": 0, "x1": 1920, "teto": 0, "fundo": 1080, "chao": 1040, "principal": False},
                 {"x0": 0, "x1": 1920, "teto": 1080, "fundo": 2160, "chao": 2120, "principal": True}]
        self.assertEqual(falso(telas).chao_em(500), 2120)

    def test_ground_segue_o_bichinho(self):
        f = falso(x=2000)
        self.assertEqual(Pet.ground.fget(f), 852)
        f.x = 300
        self.assertEqual(Pet.ground.fget(f), 812)

    def test_telas_validas_da_rede(self):
        self.assertEqual(Pet.telas_validas([[0, 0, 1920, 1080]]), [[0.0, 0.0, 1920.0, 1080.0]])
        self.assertIsNone(Pet.telas_validas("lixo"))
        self.assertIsNone(Pet.telas_validas([[0, 0, -5, 10]]), "retângulo invertido")
        self.assertIsNone(Pet.telas_validas([[0, 0, 1e9, 10]]), "número absurdo")
        self.assertIsNone(Pet.telas_validas([["a", 0, 1, 1]]))
        self.assertEqual(len(Pet.telas_validas([[0, 0, 10, 10]] * 50)), 6, "no máximo 6 monitores")

    def test_cursor_relativo_a_origem(self):
        antes, real = list(aj.ORIGEM), aj.cursor_tela
        try:
            aj.cursor_tela = lambda: (-1500, 40)  # mouse num monitor à esquerda do principal
            aj.ORIGEM[:] = [-1920, -92]
            self.assertEqual(aj.cursor_pos(), (420, 132))
        finally:
            aj.ORIGEM[:] = antes
            aj.cursor_tela = real


if __name__ == "__main__":
    unittest.main()
