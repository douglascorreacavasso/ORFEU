import tempfile,unittest
import numpy as np
from grafo_vozes import Graph,SR

class GrafoTest(unittest.TestCase):
    def test_aprendizado_e_comparacao_sem_transcricao(self):
        with tempfile.TemporaryDirectory() as tmp:
            g=Graph(tmp);x=np.arange(SR)/SR
            a=(.4*np.sin(2*np.pi*220*x)).astype(np.float32)
            b=(.4*np.sin(2*np.pi*660*x)).astype(np.float32)
            one=g.add("Voz A",a,phrase="abrir música",command="abrir música")
            self.assertFalse(one["duplicada"])
            self.assertTrue(g.add("Voz A",a)["duplicada"])
            with self.assertRaises(ValueError):g.add("Voz B",a)
            g.add("Voz B",b,phrase="fechar música",command="fechar música")
            result=g.recognize(a,one["id"])
            self.assertEqual(result["vozes_candidatas"][0]["nome"],"Voz A")
            self.assertEqual(result["comandos_candidatos"][0]["comando"],"abrir música")
            self.assertFalse(result["executado"])
            self.assertEqual(result["confianca"],"não calibrada")
            self.assertEqual(Graph(tmp).summary()["vozes"][0]["amostras"],1)
if __name__=="__main__":unittest.main()
