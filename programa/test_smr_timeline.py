import tempfile
import unittest
import numpy as np
import imageio_ffmpeg
from smr_studio import renderizar,validar,fase_integrada
class TestTimeline(unittest.TestCase):
    def test_integral_e_render(self):
        points=[{"t":0,"portadora":220,"diferenca":10},{"t":2,"portadora":240,"diferenca":14},{"t":4,"portadora":260,"diferenca":18}]
        t=np.array([0.,1.,2.,3.,4.])
        np.testing.assert_allclose(fase_integrada(t,points,"portadora")/(2*np.pi),220*t+5*t*t)
        with tempfile.TemporaryDirectory() as tmp:
            p={"duracao":4,"fade":.1,"ruido":"nenhum","timeline":points}
            x,m=renderizar(imageio_ffmpeg.get_ffmpeg_exe(),tmp,p);self.assertEqual(x.shape,(192000,2));self.assertEqual(m["pontos_timeline"],3)
            for a,b,expected in [(24000,48000,227.5),(144000,168000,252.5)]:
                y=x[a:b,0];f=np.fft.rfftfreq(len(y),1/48000);peak=f[np.argmax(np.abs(np.fft.rfft(y*np.hanning(len(y)))))]
                self.assertLess(abs(peak-expected),4)
            self.assertLess(float(np.max(np.abs(np.diff(x[:,0])))),.02)
            with self.assertRaises(ValueError):validar(tmp,{**p,"timeline":points[:-1]})
    def test_curva_constante(self):
        with tempfile.TemporaryDirectory() as tmp:
            p={"duracao":3,"fade":.1,"ruido":"nenhum","portadora":220,"diferenca":13.5}
            a,_=renderizar(imageio_ffmpeg.get_ffmpeg_exe(),tmp,p)
            b,_=renderizar(imageio_ffmpeg.get_ffmpeg_exe(),tmp,{**p,"timeline":[{"t":0,"portadora":220,"diferenca":13.5},{"t":3,"portadora":220,"diferenca":13.5}]})
            np.testing.assert_allclose(a,b,atol=1e-7)
if __name__=="__main__":unittest.main()
