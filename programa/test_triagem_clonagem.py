import json
import tempfile
import unittest
from pathlib import Path
from triagem_clonagem import avaliar,registrar_historico,resumo

class TestTriagem(unittest.TestCase):
    def candidate(self):
        return {"sha256":"b"*64,"integridade":"hash e áudio válidos","similaridade_texto":.9,
                "medidas":{"duracao_original_s":20,"diferenca_duracao_s":.1,"cobertura_ativa":.99,
                           "similaridade_harmonica":.9,"correlacao_ataques":.8,"pcm_identico":False},
                "medidas_separadas":{"melodia":{"quadros_comparaveis":400,"cobertura_vozeada":.9,"proporcao_ate_50_cents":.95},
                    "acompanhamento":{"similaridade_harmonica":.9,"correlacao_ataques":.8},"sobreposicao_grupos":.95}}
    def test_preservar_ou_trocar(self):
        c=self.candidate()
        g=avaliar("voz_a",c,"a"*64)
        self.assertEqual(g["estado"],"passou na triagem técnica")
        self.assertTrue(g["revisao_humana_necessaria"])
        g=avaliar("instrumentos",c,"a"*64)
        self.assertIn("grupos_alterados",g["falhas"])
        c["medidas_separadas"]["sobreposicao_grupos"]=.2
        self.assertEqual(avaliar("instrumentos",c,"a"*64)["estado"],"passou na triagem técnica")
    def test_medidas_ausentes_e_duplicadas(self):
        c=self.candidate();del c["medidas_separadas"]
        self.assertEqual(avaliar("pt",c,"a"*64)["estado"],"inconclusiva")
        c["duplicado_de"]="original"
        self.assertIn("transformacao",avaliar("pt",c,"a"*64)["falhas"])
        c["integridade"]="falha: hash"
        self.assertIn("integridade",avaliar("fala",c,None)["falhas"])
        c=self.candidate()
        self.assertEqual(avaliar("pt",c,None)["estado"],"inconclusiva")
    def test_historico_idempotente(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);key="a"*64;folder=root/"musicas"/key;folder.mkdir(parents=True)
            c=self.candidate();c["triagem"]=avaliar("voz_a",c,key)
            row={"id":key,"celulas":{"original":{"audios":[{"sha256":key,"integridade":"hash e áudio válidos"}]},"voz_a":{"audios":[c]}}}
            self.assertEqual(registrar_historico(folder,row),1)
            self.assertEqual(registrar_historico(folder,row),1)
            c["similaridade_texto"]=.1;c["triagem"]=avaliar("voz_a",c,key)
            self.assertEqual(registrar_historico(folder,row),2)
            (folder/"manifest.json").write_text(json.dumps(row))
            r=resumo(root)
            self.assertEqual(r["candidatas_por_estado"]["reprovada na triagem"],1)
            self.assertEqual(r["falhas_por_criterio"]["texto_reconhecido"],1)
if __name__=="__main__":unittest.main()
