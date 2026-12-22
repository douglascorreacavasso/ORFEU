"""Testes da preparação e dos limites do executável, sem janela."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import desktop_entry as E
import data_root as D

class TestDesktopEntry(unittest.TestCase):
    def test_explicit_initialized_and_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()/"dados"
            with patch.dict(os.environ,{"ORFEU_DATA_DIR":str(root)}):
                with self.assertRaises(ValueError): E.prepare()
                D.new_root(root)
                self.assertEqual(E.prepare(),root)
                self.assertEqual(E.prepare(),root)
    def test_default_prepares_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ,{"ORFEU_DATA_DIR":"","LOCALAPPDATA":tmp}):
                root=E.prepare()
                marker=root/D.MARKER
                before=marker.read_bytes()
                self.assertEqual(root,Path(tmp).resolve()/"ORFEU Studio Neural Candidato"/"Dados")
                self.assertEqual(E.prepare(),root)
                self.assertEqual(marker.read_bytes(),before)
    def test_exe_not_python_or_pip(self):
        with patch.object(sys,"argv",["ORFEU.exe","-m","demucs"]), patch.object(E,"prepare") as prep:
            self.assertEqual(E.main(),2)
            prep.assert_not_called()
        import atualizador, motores
        with patch.object(sys,"frozen",True,create=True), patch.object(atualizador,"_git") as git:
            self.assertFalse(atualizador.verificar()["disponivel"])
            self.assertFalse(atualizador.aplicar()["ok"])
            git.assert_not_called()
            self.assertFalse(motores.instalar("whisper")[0])

if __name__=="__main__":unittest.main()
