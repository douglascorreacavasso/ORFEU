import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from persistencia_galeria import salvar_texto, salvar_json


class TestPersistencia(unittest.TestCase):
    def test_json_unicode(self):
        with tempfile.TemporaryDirectory() as p:
            f = Path(p, 'item.json')
            salvar_json(f, {'voz': 'João'})
            self.assertEqual(json.loads(f.read_text(encoding='utf-8')), {'voz': 'João'})
            self.assertEqual(list(Path(p).iterdir()), [f])

    def test_falha_antes_da_troca_preserva_original(self):
        with tempfile.TemporaryDirectory() as p:
            f = Path(p, 'item.json')
            salvar_texto(f, 'anterior')
            with patch('persistencia_galeria.os.replace', side_effect=PermissionError('bloqueado')):
                with self.assertRaises(PermissionError):
                    salvar_texto(f, 'novo')
            self.assertEqual(f.read_text(encoding='utf-8'), 'anterior')
            self.assertEqual(list(Path(p).iterdir()), [f])

    def test_json_invalido_preserva_original(self):
        with tempfile.TemporaryDirectory() as p:
            f = Path(p, 'item.json')
            salvar_json(f, {'ok': True})
            with self.assertRaises(TypeError):
                salvar_json(f, object())
            self.assertEqual(json.loads(f.read_text(encoding='utf-8')), {'ok': True})

    def test_substitui_html_integralmente(self):
        with tempfile.TemporaryDirectory() as p:
            f = Path(p, 'index.html')
            salvar_texto(f, '<html>antigo</html>')
            salvar_texto(f, '<html>novo</html>')
            self.assertEqual(f.read_text(encoding='utf-8'), '<html>novo</html>')


if __name__ == '__main__':
    unittest.main()
