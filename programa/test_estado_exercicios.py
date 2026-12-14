import tempfile
import unittest
from pathlib import Path
from estado_exercicios import audio_presente, reparar_audios, audios_referenciados_presentes


class TestEstado(unittest.TestCase):
    def test_recupera_so_exercicio_ausente(self):
        with tempfile.TemporaryDirectory() as p:
            Path(p, 'ex1.mp3').write_bytes(b'audio')
            bom = {'arquivo': 'ex1.mp3', 'medida': {'nota': 1}}
            it = {'ex1': dict(bom), 'ex4': {'arquivo': 'ex4.mp3', 'tentativas': 3,
                   'medida': {'nota': 1}, 'analise_erro': 'x', 'voz': 'B'}}
            self.assertFalse(audios_referenciados_presentes(it, p))
            self.assertEqual(reparar_audios(it, p), ['ex4'])
            self.assertEqual(it['ex1'], bom)
            self.assertEqual(it['ex4'], {'voz': 'B'})
            self.assertEqual(reparar_audios(it, p), [])

    def test_arquivo_vazio_e_diretorio(self):
        with tempfile.TemporaryDirectory() as p:
            Path(p, 'vazio.mp3').touch()
            Path(p, 'pasta.mp3').mkdir()
            self.assertFalse(audio_presente(p, 'vazio.mp3'))
            self.assertFalse(audio_presente(p, 'pasta.mp3'))

    def test_nao_aceita_caminho_externo(self):
        with tempfile.TemporaryDirectory() as p:
            self.assertFalse(audio_presente(p, '../fora.mp3'))
            self.assertFalse(audio_presente(p, ''))

    def test_pendencia_sem_arquivo_nao_muda(self):
        with tempfile.TemporaryDirectory() as p:
            it = {'ex3': {'pulado': 'sem tradutor'}}
            self.assertEqual(reparar_audios(it, p), [])
            self.assertEqual(it, {'ex3': {'pulado': 'sem tradutor'}})


if __name__ == '__main__':
    unittest.main()
