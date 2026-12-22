from contextlib import closing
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
            with closing(sqlite3.connect(g.cortex.path)) as c, c:
                self.assertEqual(c.execute("SELECT value FROM meta WHERE key='formato'").fetchone()[0],"ORFEU-NGB-1")
                self.assertEqual(c.execute("SELECT count(*) FROM episodes").fetchone()[0],2)
                self.assertGreater(c.execute("SELECT max(hebb_count) FROM edges").fetchone()[0],1)
                self.assertTrue(c.execute("SELECT 1 FROM nodes WHERE camada='motora'").fetchone())
                # Disable the actual sensory route: ranking must change, proving inference uses the graph.
                c.execute("UPDATE nodes SET threshold=2 WHERE key LIKE 'timbre:%'")
            self.assertEqual(g.recognize(a,one["id"])["vozes_candidatas"],[])
            with closing(sqlite3.connect(g.cortex.path)) as c, c:c.execute("UPDATE nodes SET threshold=.025 WHERE key LIKE 'timbre:%'")
            with self.assertRaises(ValueError):g.evaluate(a,one["id"])
            novel=(.35*np.sin(2*np.pi*221*x)).astype(np.float32)
            evaluation=g.evaluate(novel,one["id"])
            self.assertTrue(evaluation["avaliacao"]["acertou"])
            self.assertEqual(g.summary()["vozes"][0]["avaliacoes"],1)
            with self.assertRaises(ValueError):g.add("Voz A",novel)
    def test_caminhos_acusticos_ordenados_e_migracao(self):
        from cortex_acustico import Cortex,code,path_similarity
        from pathlib import Path
        import sqlite3
        with tempfile.TemporaryDirectory() as tmp:
            brain=Cortex(Path(tmp)/"test.ngb")
            a=[-1.]*13;b=[1.]*13;c=[3.]*13
            seq=[a,a,b,b,c,c];rev=[c,c,b,b,a,a]
            g={"vozes":{"v":{"nome":"V"}},"amostras":{
                "f1":{"voz":"v","tipo":"fala","frase":"abrir","comando":"abrir","timbre":[0.]*26,"sequencia":seq},
                "f2":{"voz":"v","tipo":"fala","frase":"fechar","comando":"fechar","timbre":[0.]*26,"sequencia":rev}},
                "nos_palavras":{},"arestas":[]}
            brain.save(g)
            self.assertEqual(path_similarity([1,1,2,3],[1,2,3]),1)
            self.assertLess(path_similarity([1,2,3],[3,2,1]),.5)
            scores=brain.lexical_candidates(seq)
            self.assertGreater(scores["frase:"+code("abrir")],scores.get("frase:"+code("fechar"),0))
            with closing(sqlite3.connect(brain.path)) as db, db:
                count=db.execute("SELECT sum(hebb_count) FROM edges").fetchone()[0]
                db.execute("DELETE FROM acoustic_paths")
            brain.load(Path(tmp)/"old.json")
            with closing(sqlite3.connect(brain.path)) as db, db:
                self.assertEqual(db.execute("SELECT sum(hebb_count) FROM edges").fetchone()[0],count)
                self.assertEqual(db.execute("SELECT count(*) FROM acoustic_paths").fetchone()[0],2)
                db.execute("DELETE FROM edges WHERE tipo='unidade_evento'")
            self.assertEqual(brain.lexical_candidates(seq),{})
    def test_composicao_lexical_com_lacuna_desconhecida(self):
        from cortex_acustico import Cortex,code
        from pathlib import Path
        import sqlite3
        with tempfile.TemporaryDirectory() as tmp:
            brain=Cortex(Path(tmp)/"test.ngb")
            a,b,c,d,e=([v]*13 for v in (-3.,-1.,1.,3.,5.))
            first=[a,b];second=[c,d];unknown=[e]
            def sample(seq,phrase="",command=""):
                return {"voz":"v","tipo":"fala","frase":phrase,"comando":command,"timbre":[0.]*26,"sequencia":seq}
            g={"vozes":{"v":{"nome":"V"}},"amostras":{
                "f1":sample(first),"f2":sample(second),"f3":sample(unknown),
                "f4":sample([a,c,b,d],"abrir musica","abrir musica")},
                "nos_palavras":{
                  "palavra:abrir":{"tipo":"palavra","texto":"abrir","exemplos":[{"id":"f1:0","sequencia":first}]},
                  "palavra:musica":{"tipo":"palavra","texto":"musica","exemplos":[{"id":"f2:0","sequencia":second}]}},
                "arestas":[]}
            brain.save(g)
            key="comando:v:"+code("abrir musica")
            with brain.connection() as db:
                self.assertEqual([k for k,_ in brain.decode_words(db,first+second)],
                                 ["palavra:"+code("abrir"),"palavra:"+code("musica")])
                self.assertIn(key,brain.composed_commands(db,first+second,"v"))
                self.assertEqual(brain.composed_commands(db,second+first,"v"),{})
                self.assertEqual(brain.composed_commands(db,first+unknown+second,"v"),{})
                self.assertEqual(brain.composed_commands(db,first+second,"outra"),{})
                db.execute("DELETE FROM edges WHERE tipo='significado'")
                db.commit()
                self.assertEqual(brain.composed_commands(db,first+second,"v"),{})
    def test_avaliacao_aberta_e_palavra_isolada(self):
        from grafo_vozes import vocal_decision,validation_stats
        from cortex_acustico import code
        with tempfile.TemporaryDirectory() as tmp:
            g=Graph(tmp);x=np.arange(SR)/SR
            a=(.4*np.sin(2*np.pi*220*x)).astype(np.float32)
            b=(.4*np.sin(2*np.pi*660*x)).astype(np.float32)
            one=g.add("A",a,phrase="abrir")["id"]
            two=g.add("B",b,phrase="fechar")["id"]
            self.assertIn("palavra:abrir",g.load()["nos_palavras"])
            self.assertIn("palavra:"+code("abrir"),g.cortex.lexical_candidates(g.load()["amostras"][next(iter(g.load()["amostras"]))]["sequencia"]))
            novel=(.3*np.sin(2*np.pi*221*x)).astype(np.float32)
            other=(.25*np.sin(2*np.pi*1800*x)).astype(np.float32)
            g.evaluate(novel,one)
            g.evaluate(other,None)
            stats=validation_stats(g.load(),one,"fala")
            self.assertEqual((stats["positivos"],stats["negativos"]),(1,1))
            self.assertEqual(stats["evidencia"],"amostra inicial")
            self.assertEqual(validation_stats(g.load(),two,"canto")["positivos"],0)
            with self.assertRaises(ValueError):g.add("C",other)
            self.assertIsNone(vocal_decision([{"id":"a","distancia":.08}])["voz"])
            self.assertIsNone(vocal_decision([{"id":"a","distancia":.08},{"id":"b","distancia":.10}])["voz"])
            self.assertEqual(vocal_decision([{"id":"a","distancia":.08},{"id":"b","distancia":.30}])["voz"],"a")
if __name__=="__main__":unittest.main()
