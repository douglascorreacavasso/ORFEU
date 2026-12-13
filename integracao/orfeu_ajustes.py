"""Ajustes isolados do ORFEU; integrar ao aplicativo original antes de publicar."""
from dataclasses import dataclass
from itertools import chain
from threading import Event
from typing import Callable, Iterable, TypeVar

T = TypeVar('T')

# O primeiro quadro isola a mudança de cantor, preservando também o ritmo.
EXERCICIOS = (
    ('cantor_diferente_mesmos_instrumentos', 'Cantor diferente, mesmos instrumentos', True, False, False),
    ('voz_instrumentos_ritmo_diferentes', 'Voz, instrumentos e ritmo diferentes', True, True, True),
)


def completar_galeria(quadros):
    """Preserva os existentes; não duplica os IDs dos dois novos quadros."""
    resultado = list(quadros)
    ids = {quadro['id'] for quadro in resultado}
    for id_, titulo, voz, instrumentos, ritmo in EXERCICIOS:
        if id_ not in ids:
            resultado.append(dict(id=id_, titulo=titulo, mudar_voz=voz,
                                  mudar_instrumentos=instrumentos, mudar_ritmo=ritmo))
    return resultado


@dataclass(frozen=True)
class Voz:
    id: str
    idioma: str
    finalidade: str  # por exemplo: canto ou fala


class ModeloVozAusente(Exception):
    """O adaptador do motor deve emitir somente quando o modelo estiver ausente."""


class GeracaoCancelada(Exception):
    """Cancelamento cooperativo, sem confundir com modelo ausente."""


def gerar_com_voz_alternativa(solicitada: Voz, catalogo: Iterable[Voz],
                              disponivel: Callable[[Voz], bool],
                              gerar: Callable[[Voz], T], *,
                              excluir_ids: Iterable[str] = (),
                              cancelar: Event = None) -> tuple[T, Voz]:
    """Retorna áudio e voz efetiva; percorre alternativas somente se necessário."""
    vistos = set(excluir_ids)

    def verificar_cancelamento():
        if cancelar is not None and cancelar.is_set():
            raise GeracaoCancelada('Geração cancelada')

    verificar_cancelamento()
    for voz in chain((solicitada,), catalogo):
        verificar_cancelamento()
        if (voz.id in vistos or voz.idioma != solicitada.idioma
                or voz.finalidade != solicitada.finalidade):
            continue
        vistos.add(voz.id)
        try:
            if disponivel(voz):
                verificar_cancelamento()
                return gerar(voz), voz
        except ModeloVozAusente:
            continue
    verificar_cancelamento()
    raise ModeloVozAusente('Nenhuma voz compatível disponível para ' + solicitada.id)


class Encerramento:
    """Sinal cooperativo: o evento de fechamento não consulta nem espera motores."""
    def __init__(self):
        self.cancelar = Event()

    def ao_fechar(self, *_args):
        self.cancelar.set()
        # Não retornar False: o fechamento da janela não deve ser vetado.


if __name__ == '__main__':
    import unittest

    class Testes(unittest.TestCase):
        def test_galeria_preserva_e_nao_duplica(self):
            original = [{'id': 'original', 'titulo': 'Existente'}]
            nova = completar_galeria(original)
            self.assertEqual(nova[:1], original)
            self.assertEqual(len(nova), 3)
            self.assertEqual(completar_galeria(nova), nova)
            self.assertTrue(nova[1]['mudar_voz'])
            self.assertFalse(nova[1]['mudar_instrumentos'])
            self.assertFalse(nova[1]['mudar_ritmo'])
            self.assertTrue(all(nova[2][k] for k in ('mudar_voz', 'mudar_instrumentos', 'mudar_ritmo')))

        def test_voz_preferida(self):
            a = Voz('a', 'pt-BR', 'canto')
            self.assertEqual(gerar_com_voz_alternativa(a, [], lambda v: True, lambda v: v.id), ('a', a))

        def test_voz_alternativa(self):
            a = Voz('a', 'pt-BR', 'canto')
            b = Voz('b', 'pt-BR', 'fala')
            c = Voz('c', 'pt-BR', 'canto')
            self.assertEqual(gerar_com_voz_alternativa(a, [a, b, c], lambda v: v != a, lambda v: v.id), ('c', c))

        def test_modelo_desaparece(self):
            a = Voz('a', 'pt-BR', 'canto')
            b = Voz('b', 'pt-BR', 'canto')
            def gerar(v):
                if v == a:
                    raise ModeloVozAusente()
                return v.id
            self.assertEqual(gerar_com_voz_alternativa(a, [b], lambda v: True, gerar), ('b', b))

        def test_sem_voz_e_erro_real(self):
            a = Voz('a', 'pt-BR', 'canto')
            with self.assertRaises(ModeloVozAusente):
                gerar_com_voz_alternativa(a, [], lambda v: False, lambda v: None)
            def falhar(v):
                raise RuntimeError('GPU')
            with self.assertRaises(RuntimeError):
                gerar_com_voz_alternativa(a, [], lambda v: True, falhar)

        def test_encerramento(self):
            e = Encerramento()
            self.assertFalse(e.cancelar.is_set())
            self.assertIsNone(e.ao_fechar())
            self.assertTrue(e.cancelar.is_set())
            self.assertIsNone(e.ao_fechar())

    unittest.main()
