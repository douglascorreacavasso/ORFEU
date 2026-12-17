import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from portabilidade import path_for,venv_python,ace_command,local_path
class TestPortabilidade(unittest.TestCase):
    def test_python_nativo(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/".venv"/("Scripts/python.exe" if os.name=="nt" else "bin/python");p.parent.mkdir(parents=True);p.touch()
            self.assertEqual(venv_python(root/".venv"),str(p))
            self.assertEqual(ace_command(root),[str(p),"-m","acestep.api_server"])
    def test_config_relativa(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.assertEqual(local_path("pesos",root),str((root/"pesos").resolve()))
            with patch.dict(os.environ,{"ORFEU_TEST_PATH":str(root)}):self.assertEqual(path_for("ORFEU_TEST_PATH","fallback"),str(root.resolve()))
    def test_sem_uv(self):
        with tempfile.TemporaryDirectory() as tmp,patch("portabilidade.shutil.which",return_value=None),patch("portabilidade.Path.home",return_value=Path(tmp)):
            with self.assertRaises(RuntimeError):ace_command(tmp)
if __name__=="__main__":unittest.main()
