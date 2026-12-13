"""Validação de metadados dos exercícios ORFEU, independente dos motores."""
from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True)
class Arranjo:
    cantor: str
    instrumentos: tuple[str, ...]
    ritmo: str

    def __post_init__(self):
        if not self.cantor or not self.ritmo or not self.instrumentos or any(not i for i in self.instrumentos):
            raise ValueError('Metadados incompletos do arranjo')


def divergencias(id_exercicio: str, original: Arranjo, resultado: Arranjo) -> tuple[str, ...]:
    """IDs reais do motor, não rótulos da interface. Vazio = metadados coerentes."""
    if id_exercicio == 'cantor_diferente_mesmos_instrumentos':
        esperado = (True, False, False)
    elif id_exercicio == 'voz_instrumentos_ritmo_diferentes':
        esperado = (True, True, True)
    else:
        raise ValueError('Exercício não reconhecido: ' + id_exercicio)
    alterado = (original.cantor != resultado.cantor,
                Counter(original.instrumentos) != Counter(resultado.instrumentos),
                original.ritmo != resultado.ritmo)
    return tuple(campo for campo, real, alvo in zip(('cantor', 'instrumentos', 'ritmo'), alterado, esperado)
                 if real != alvo)


if __name__ == '__main__':
    import unittest

    class Testes(unittest.TestCase):
        primeiro = 'cantor_diferente_mesmos_instrumentos'
        segundo = 'voz_instrumentos_ritmo_diferentes'
        base = Arranjo('a', ('piano', 'baixo'), 'rock')

        def test_preserva_instrumentos_independente_da_ordem(self):
            self.assertEqual(divergencias(self.primeiro, self.base, Arranjo('b', ('baixo', 'piano'), 'rock')), ())

        def test_rejeita_fallback_para_cantor_original(self):
            self.assertEqual(divergencias(self.primeiro, self.base, self.base), ('cantor',))

        def test_rejeita_ritmo_ou_instrumentos_alterados(self):
            self.assertEqual(divergencias(self.primeiro, self.base, Arranjo('b', ('piano',), 'samba')), ('instrumentos', 'ritmo'))

        def test_tres_alteracoes(self):
            self.assertEqual(divergencias(self.segundo, self.base, Arranjo('b', ('flauta',), 'samba')), ())

        def test_tres_atributos_iguais(self):
            self.assertEqual(divergencias(self.segundo, self.base, self.base), ('cantor', 'instrumentos', 'ritmo'))

        def test_multiplicidade(self):
            self.assertEqual(divergencias(self.primeiro, self.base, Arranjo('b', ('piano', 'baixo', 'baixo'), 'rock')), ('instrumentos',))

        def test_metadados_incompletos(self):
            with self.assertRaises(ValueError):
                Arranjo('', ('piano',), 'rock')

        def test_id_desconhecido(self):
            with self.assertRaises(ValueError):
                divergencias('outro', self.base, self.base)

    unittest.main()
