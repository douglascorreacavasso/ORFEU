import tempfile
import time
import unittest
from pathlib import Path
from treino_local import Treino, inventario

class TreinoTest(unittest.TestCase):
    def test_inventario_e_retomada(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"music"; root.mkdir()
            out=Path(d)/"out"; out.mkdir()
            data=Path(d)/"data"
            (root/"a.mp3").write_bytes(b"test")
            (root/"b.wav").write_bytes(b"test")
            (root/"ignored.txt").write_bytes(b"test")
            called=[]
            def fake(key,p,stage):
                called.append(p.name)
                if p.name=="b.wav": raise ValueError("teste de erro")
                names=[key+"_ref.wav",key+"_clone.wav"]
                for n in names: (out/n).write_bytes(b"test")
                return {"referencia":names[0],"clone":names[1],"idioma":"pt"}
            self.assertEqual(len(inventario(root)),2)
            t=Treino(data,out,fake)
            t.iniciar(root,False,False)
            t.worker.join(5)
            self.assertEqual(t.status()["percentual"],100)
            self.assertEqual(t.status()["sucessos"],1)
            self.assertEqual(t.status()["falhas"],1)
            t=Treino(data,out,fake)
            t.iniciar(root,False,False);t.worker.join(5)
            self.assertEqual(len(called),2)
            t.iniciar(root,False,True);t.worker.join(5)
            self.assertEqual(called.count("b.wav"),2)
    def test_pausa_parada(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"music";root.mkdir()
            out=Path(d)/"out";out.mkdir()
            (root/"a.mp3").write_bytes(b"test")
            def fake(key,p,stage):
                time.sleep(.1);stage("teste");raise AssertionError("não deve chegar aqui")
            t=Treino(Path(d)/"data",out,fake)
            t.iniciar(root,False,False)
            t.comando("pausar")
            time.sleep(.2)
            t.comando("parar")
            t.worker.join(5)
            self.assertEqual(t.status()["estado"],"interrompido")
            self.assertEqual(t.status()["processados"],0)
if __name__=="__main__": unittest.main()
