"""Testes dos seletores reais de voz, sem dependências de síntese."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import motor_voz as MV


class Vozes(unittest.TestCase):
    def test_piper_mesmo_idioma(self):
        with tempfile.TemporaryDirectory() as pasta, patch.object(MV, "VOZES_DIR", pasta):
            Path(pasta, "en_US-ryan-high.onnx").touch()
            Path(pasta, "pt_BR-edresson-low.onnx").touch()
            self.assertEqual(MV.voz_piper_alternativa("pt_BR-faber-medium"), "pt_BR-edresson-low")
            self.assertIsNone(MV.voz_piper_alternativa("fr_FR-modele"))

    def test_piper_instalado_fora_do_catalogo(self):
        with tempfile.TemporaryDirectory() as pasta, patch.object(MV, "VOZES_DIR", pasta):
            Path(pasta, "pt_PT-local-medium.onnx").touch()
            self.assertEqual(MV.voz_piper_alternativa("pt_BR-faber-medium"), "pt_PT-local-medium")

    def test_speaker_preservado(self):
        tts = SimpleNamespace(speakers=["a", "b"])
        self.assertEqual(MV.escolher_speaker_xtts(tts, "b"), "b")

    def test_speaker_ausente(self):
        tts = SimpleNamespace(speakers=["a", "b"])
        self.assertEqual(MV.escolher_speaker_xtts(tts, "x", lambda s: None), "a")

    def test_speaker_sem_catalogo(self):
        self.assertEqual(MV.escolher_speaker_xtts(SimpleNamespace(), "x"), "x")


if __name__ == "__main__":
    unittest.main()
