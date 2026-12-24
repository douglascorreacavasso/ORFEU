"""No audio, score, note sequence output or media execution: synthetic numeric feature matrices only."""
import importlib.util
import sys
import types
import unittest
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
# Motor is unrelated to the isolated pure numeric function. Stop accidental calls.
sys.modules['motor_voz']=types.ModuleType('motor_voz')
def load(path):
    spec=importlib.util.spec_from_file_location(path.parent.name,path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
old=load(ROOT/'base_analise.py')
new=load(ROOT.parents[1]/'programa'/'analise.py')
class TestMetadata(unittest.TestCase):
    def setUp(self):
        self.matrix=np.random.default_rng(38561).random((12,33))
    def test_baseline_silent_cut_and_compatibility(self):
        p=new._acordes(self.matrix,detalhes=True)
        self.assertEqual(len(old._acordes(self.matrix)),12)
        self.assertGreater(p['total'],12)
        self.assertEqual(len(p['itens']),12)
        self.assertTrue(p['itens']==old._acordes(self.matrix))
        self.assertEqual(p['omitidos_na_pagina'],p['total']-12)
    def test_paged_counts_reconcile(self):
        cursor=0;count=0
        while cursor is not None:
            p=new._acordes(self.matrix,janelas=33,offset=cursor,limite=4,detalhes=True)
            count+=len(p['itens']);cursor=p['proximo_offset']
        self.assertEqual(count,p['total'])
        self.assertEqual(p['janelas_avaliadas'],33)
        self.assertGreater(count,12)
    def test_resolution_and_abstention(self):
        p=new._acordes(self.matrix,janelas=5,detalhes=True)
        self.assertEqual(p['janelas_avaliadas'],6)
        p=new._acordes(np.zeros((12,20)),detalhes=True)
        self.assertEqual(p['total'],0);self.assertIsNone(p['proximo_offset'])
    def test_invalid_matrices_and_controls(self):
        for a in (np.ones((11,2)),np.ones((12,0)),np.full((12,2),np.inf),np.full((12,2),-1)):
            with self.assertRaises(ValueError):new._acordes(a)
        for kw in ({'janelas':0},{'offset':True},{'limite':1001},{'offset':-1}):
            with self.assertRaises(ValueError):new._acordes(self.matrix,**kw)
    def test_read_only_and_offset_end(self):
        copy=self.matrix.copy();self.matrix.setflags(write=False)
        p=new._acordes(self.matrix,offset=100,detalhes=True)
        self.assertEqual(len(p['itens']),0);self.assertIsNone(p['proximo_offset'])
        self.assertTrue(np.array_equal(self.matrix,copy))
if __name__=='__main__':unittest.main(verbosity=2)
