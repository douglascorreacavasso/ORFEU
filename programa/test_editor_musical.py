import math
import tempfile
import wave
import struct
import unittest
from pathlib import Path
import imageio_ffmpeg
from editor_musical import intervalo, ganho, duracao

def tone(path, freq=220, seconds=3):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000)
        w.writeframes(b"".join(struct.pack("<h",int(7000*math.sin(2*math.pi*freq*i/16000))) for i in range(16000*seconds)))

class EditorTest(unittest.TestCase):
    def test_intervalo(self):
        self.assertEqual(intervalo({"inicio":1,"fim":2},3),(1,2))
        for a,b in [(2,1),(-1,2),(0,5),(float("nan"),2)]:
            with self.assertRaises(ValueError):intervalo({"inicio":a,"fim":b},3)
    def test_ganho_real_preserva_original(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"a.wav";dst=Path(d)/"b.wav";tone(src);original=src.read_bytes()
            ff=imageio_ffmpeg.get_ffmpeg_exe();self.assertAlmostEqual(duracao(ff,src),3,places=2)
            ganho(ff,src,dst,1,2,-12)
            self.assertEqual(src.read_bytes(),original)
            with wave.open(str(dst)) as w:s=struct.unpack("<"+"h"*w.getnframes(),w.readframes(w.getnframes()))
            def rms(a,b):return math.sqrt(sum(x*x for x in s[a:b])/(b-a))
            self.assertLess(rms(18000,28000),rms(1000,10000)*.35)
            self.assertAlmostEqual(rms(35000,45000)/rms(1000,10000),1,places=2)
if __name__=="__main__":unittest.main()
