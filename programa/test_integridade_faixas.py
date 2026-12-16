import copy
import tempfile
import unittest
import wave
from pathlib import Path
from integridade_faixas import GROUPS, SR, publicar_faixa, validar_faixas, sha256


class IntegridadeFaixasTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.source = 'a' * 64
        self.tracks = [self.make(k, i + 1) for i, k in enumerate(GROUPS)]

    def make(self, group, value, n=1600, rate=SR):
        temp = self.folder / 'temp.wav'
        with wave.open(str(temp), 'wb') as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(rate)
            f.writeframes(value.to_bytes(2, 'little', signed=True) * n)
        name, digest = publicar_faixa(self.folder, temp, self.source, group)
        temp.unlink(missing_ok=True)
        return dict(grupo=group, arquivo=name, sha256=digest, duracao_s=round(n / SR, 3), ganho_comum=1.)

    def check(self, tracks=None):
        return validar_faixas(self.folder, self.source, self.tracks if tracks is None else tracks)

    def test_valid(self):
        self.assertTrue(self.check())

    def test_corruption(self):
        (self.folder / self.tracks[0]['arquivo']).write_bytes(b'bad')
        with self.assertRaises(ValueError): self.check()

    def test_missing(self):
        (self.folder / self.tracks[0]['arquivo']).unlink()
        with self.assertRaises(ValueError): self.check()

    def test_duplicate(self):
        with self.assertRaises(ValueError): self.check(self.tracks[:-1] + self.tracks[:1])

    def test_partial(self):
        with self.assertRaises(ValueError): self.check(self.tracks[:-1])

    def test_path_escape(self):
        t = copy.deepcopy(self.tracks); t[0]['arquivo'] = '../outside.wav'
        with self.assertRaises(ValueError): self.check(t)

    def test_wrong_origin(self):
        with self.assertRaises(ValueError): validar_faixas(self.folder, 'b' * 64, self.tracks)

    def test_wrong_rate(self):
        with self.assertRaises(ValueError): self.check([self.make('vocals', 9, rate=8000)] + self.tracks[1:])

    def test_misaligned(self):
        with self.assertRaises(ValueError): self.check([self.make('vocals', 9, n=800)] + self.tracks[1:])

    def test_gain(self):
        t = copy.deepcopy(self.tracks); t[0]['ganho_comum'] = .5
        with self.assertRaises(ValueError): self.check(t)

    def test_duration(self):
        t = copy.deepcopy(self.tracks); t[0]['duracao_s'] = .2
        with self.assertRaises(ValueError): self.check(t)

    def test_immutable(self):
        old = self.tracks[0]; new = self.make('vocals', 99)
        self.assertNotEqual(old['arquivo'], new['arquivo'])
        self.assertEqual(sha256(self.folder / old['arquivo']), old['sha256'])
        self.assertTrue(self.check([new] + self.tracks[1:]))
        self.assertTrue(self.check())

    def test_idempotent(self):
        self.assertEqual(self.tracks[0], self.make('vocals', 1))

    def test_legacy(self):
        for t in self.tracks:
            old = f"faixa_{self.source}_{t['grupo']}.wav"
            (self.folder / t['arquivo']).rename(self.folder / old); t['arquivo'] = old
        self.assertTrue(self.check())


if __name__ == '__main__': unittest.main()
