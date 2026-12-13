import unittest
from threading import Event
from orfeu_ajustes import (Voz, ModeloVozAusente, GeracaoCancelada,
                           Encerramento, gerar_com_voz_alternativa)


class TestFluxos(unittest.TestCase):
    a = Voz('a', 'pt-BR', 'canto')
    b = Voz('b', 'pt-BR', 'canto')
    c = Voz('c', 'pt-BR', 'canto')

    def test_catalogo_preguicoso(self):
        def catalogo():
            self.fail('Catálogo consultado sem necessidade')
            yield self.b
        self.assertEqual(gerar_com_voz_alternativa(self.a, catalogo(), lambda v: True, lambda v: v.id), ('a', self.a))

    def test_exclui_cantor_original(self):
        self.assertEqual(gerar_com_voz_alternativa(self.a, [self.b, self.c], lambda v: True, lambda v: v.id, excluir_ids=['a', 'b']), ('c', self.c))

    def test_sem_voz_distinta(self):
        with self.assertRaises(ModeloVozAusente):
            gerar_com_voz_alternativa(self.a, [self.a], lambda v: True, lambda v: v.id, excluir_ids=['a'])

    def test_cancelado_antes_de_gerar(self):
        e = Encerramento()
        e.ao_fechar()
        with self.assertRaises(GeracaoCancelada):
            gerar_com_voz_alternativa(self.a, [], lambda v: self.fail('Consulta indevida'), lambda v: v.id, cancelar=e.cancelar)

    def test_cancelado_durante_verificacao(self):
        e = Event()
        def disponivel(v):
            e.set()
            return True
        with self.assertRaises(GeracaoCancelada):
            gerar_com_voz_alternativa(self.a, [self.b], disponivel, lambda v: self.fail('Síntese indevida'), cancelar=e)

    def test_nao_repete_modelo_ausente(self):
        chamadas = []
        def disponivel(v):
            chamadas.append(v.id)
            return v == self.c
        self.assertEqual(gerar_com_voz_alternativa(self.a, [self.a, self.b, self.b, self.c], disponivel, lambda v: v.id), ('c', self.c))
        self.assertEqual(chamadas, ['a', 'b', 'c'])


if __name__ == '__main__':
    unittest.main()
