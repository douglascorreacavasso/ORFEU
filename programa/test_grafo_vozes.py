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
            self.assertTrue(Graph(tmp).summary()["vozes"][0]["audios"])
            self.assertNotIn("arestas",g.summary())
            import sqlite3
            with sqlite3.connect(g.cortex.path) as c:
                self.assertEqual(c.execute("SELECT value FROM meta WHERE key='formato'").fetchone()[0],"ORFEU-NGB-1")
                self.assertEqual(c.execute("SELECT count(*) FROM episodes").fetchone()[0],2)
                self.assertGreater(c.execute("SELECT max(hebb_count) FROM edges").fetchone()[0],1)
                self.assertTrue(c.execute("SELECT 1 FROM nodes WHERE camada='motora'").fetchone())
                # Disable the actual sensory route: ranking must change, proving inference uses the graph.
                c.execute("UPDATE nodes SET threshold=2 WHERE key LIKE 'timbre:%'")
            self.assertEqual(g.recognize(a,one["id"])["vozes_candidatas"],[])
            with sqlite3.connect(g.cortex.path) as c:c.execute("UPDATE nodes SET threshold=.025 WHERE key LIKE 'timbre:%'")
            with self.assertRaises(ValueError):g.evaluate(a,one["id"])
            novel=(.35*np.sin(2*np.pi*221*x)).astype(np.float32)
            evaluation=g.evaluate(novel,one["id"])
            self.assertTrue(evaluation["avaliacao"]["acertou"])
            self.assertEqual(g.summary()["vozes"][0]["avaliacoes"],1)
            with self.assertRaises(ValueError):g.add("Voz A",novel)
if __name__=="__main__":unittest.main()
