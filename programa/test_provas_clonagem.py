import json,tempfile,unittest,zipfile
from pathlib import Path
from provas_clonagem import render,archive,COLS
from test_integridade_faixas import IntegridadeFaixasTest

class MatrizTest(unittest.TestCase):
    def test_portavel_e_sem_aprovacao_falsa(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);key="a"*64;folder=root/"musicas"/key;folder.mkdir(parents=True)
            (folder/"original.wav").write_bytes(b"fixture")
            row={"id":key,"nome":"<script>teste</script>","celulas":{"original":{"estado":"original","audios":[{"arquivo":"original.wav","palavras":[{"inicio":.1,"fim":.4,"texto":"olá"}]}]},"voz_a":{"estado":"bloqueado / falhou","motivo":"sem referência","audios":[]}}}
            (folder/"manifest.json").write_text(json.dumps(row))
            self.assertEqual(render(root),1)
            h=(root/"index.html").read_text()
            self.assertIn("&lt;script&gt;teste&lt;/script&gt;",h)
            self.assertIn('data-a="0.1"',h)
            self.assertIn("sem referência",h)
            self.assertEqual(h.count("<th>"),len(COLS))
            self.assertEqual(h.count("<td>"),len(COLS))
            with zipfile.ZipFile(archive(root)) as z:
                self.assertIn("index.html",z.namelist())
                self.assertIn("musicas/"+key+"/original.wav",z.namelist())
            (folder/"original.wav").unlink();render(root)
            self.assertIn("Arquivo ausente",(root/"index.html").read_text())
if __name__=="__main__":unittest.main()
