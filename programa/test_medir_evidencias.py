import unittest
import numpy as np
from medir_evidencias import describe,compare,text_score,SR

class MedidasTest(unittest.TestCase):
    def test_harmonia_ataques_e_duracao(self):
        t=np.arange(2*SR)/SR
        env=np.where((t%.5)<.18,np.exp(-((t%.5)/.09)),0.)
        a=.3*np.sin(2*np.pi*440*t)*env
        b=.2*np.sin(2*np.pi*440*t)*env
        c=.3*np.sin(2*np.pi*622.25*t)*env
        ref=describe(a);same=compare(ref,describe(b));other=compare(ref,describe(c))
        self.assertGreater(same["similaridade_harmonica"],other["similaridade_harmonica"])
        self.assertGreater(same["correlacao_ataques"],.9)
        self.assertFalse(same["pcm_identico"])
        self.assertTrue(compare(ref,describe(a))["pcm_identico"])
        short=compare(ref,describe(a[:SR]))
        self.assertEqual(short["diferenca_duracao_s"],-1.)
        self.assertLess(short["cobertura_ativa"],.6)
        self.assertEqual(same["identidade_vocal"],"não medida")
        with self.assertRaises(ValueError):describe(np.zeros(SR))
    def test_letra(self):
        self.assertEqual(text_score("Olá mundo","olá mundo!"),1.)
        self.assertIsNone(text_score("Olá",""))
        self.assertLess(text_score("um dois três","três dois um"),1.)
if __name__=="__main__":unittest.main()
