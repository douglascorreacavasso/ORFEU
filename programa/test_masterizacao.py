import tempfile
import unittest
from pathlib import Path
import numpy as np
import soundfile as sf
import imageio_ffmpeg
from masterizacao import exportar, VINIL_HIFI, VINIL_VINTAGE


class TestMasterizacao(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.ff = imageio_ffmpeg.get_ffmpeg_exe()
        self.sr = 48000
        t = np.arange(self.sr * 2) / self.sr
        self.x = np.column_stack([.8*np.sin(2*np.pi*440*t), .65*np.sin(2*np.pi*880*t)])
        self.src = self.base / "source.wav"
        sf.write(self.src, self.x, self.sr, subtype="PCM_24")

    def test_wav_flac_sem_perdas_adicionais(self):
        original = self.src.read_bytes()
        signals = []
        for ext in ("wav", "flac"):
            dst = self.base / ("hifi." + ext)
            exportar(self.ff, self.src, dst, VINIL_HIFI)
            y, sr = sf.read(dst)
            self.assertEqual(sr, self.sr)
            self.assertEqual(y.shape, self.x.shape)
            self.assertEqual(sf.info(dst).subtype, "PCM_24")
            self.assertTrue(np.isfinite(y).all())
            self.assertLessEqual(np.max(np.abs(y)), .892)
            for ch, f in enumerate((440, 880)):
                self.assertAlmostEqual(np.argmax(abs(np.fft.rfft(y[:, ch]))) * sr / len(y), f, delta=1)
            signals.append(y)
        np.testing.assert_array_equal(*signals)
        self.assertEqual(original, self.src.read_bytes())

    def test_vintage_e_mp3(self):
        dst = self.base / "vintage.mp3"
        exportar(self.ff, self.src, dst, VINIL_VINTAGE)
        self.assertGreater(dst.stat().st_size, 1000)

    def test_silencio(self):
        sf.write(self.src, np.zeros((4800, 2)), self.sr, subtype="PCM_24")
        dst = self.base / "silent.wav"
        exportar(self.ff, self.src, dst, VINIL_HIFI)
        y, _ = sf.read(dst)
        self.assertEqual(len(y), 4800)
        self.assertFalse(np.any(y))

    def test_falha_nao_publica_e_preserva_saida(self):
        dst = self.base / "out.wav"
        dst.write_bytes(b"original")
        with self.assertRaises(RuntimeError):
            exportar(self.ff, self.src, dst, "filtro_inexistente")
        self.assertEqual(dst.read_bytes(), b"original")
        self.assertFalse(list(self.base.glob(".master-*")))
        dst.unlink()
        with self.assertRaises(RuntimeError):
            exportar(self.ff, self.src, dst, "filtro_inexistente")
        self.assertFalse(dst.exists())

    def test_rejeita_destino_origem_e_formato(self):
        for dst in (self.src, self.base / "out.txt"):
            with self.assertRaises(ValueError):
                exportar(self.ff, self.src, dst, VINIL_HIFI)


if __name__ == "__main__":
    unittest.main()
