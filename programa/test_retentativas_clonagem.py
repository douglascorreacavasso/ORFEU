import json
import tempfile
import unittest
import wave
from pathlib import Path
import numpy as np
import imageio_ffmpeg
from retentativas_clonagem import validar_limite,melhor,escolher,instrucoes
from provas_clonagem import gerar_linha,digest

def candidate(name,states,ref="x"):
    return {"arquivo":name,"integridade":"hash e áudio válidos","referencia_sha256":ref,"texto_pedido":"a",
            "idioma_geracao":"en","triagem":{"versao":"v","criterios":[{"criterio":k,"estado":v} for k,v in states.items()],
            "falhas":[k for k,v in states.items() if v=="falha"]}}

class TestRetentativas(unittest.TestCase):
    def test_selecao_conservadora(self):
        a=candidate("a",{"duracao":"ok","texto_reconhecido":"falha"})
        b=candidate("b",{"duracao":"ok","texto_reconhecido":"ok"})
        c=candidate("c",{"duracao":"falha","texto_reconhecido":"ok"})
        self.assertTrue(melhor(b,a));self.assertFalse(melhor(c,a))
        self.assertFalse(melhor(candidate("d",{"duracao":"ok","texto_reconhecido":"inconclusivo"}),a))
        self.assertFalse(melhor(candidate("e",{"duracao":"ok","texto_reconhecido":"ok"},"outra"),a))
        cell={"audios":[a,b,c]};self.assertEqual(escolher(cell)["arquivo"],"b")
        self.assertEqual(cell["preferida_tecnica"],"b")
        self.assertTrue(instrucoes(a));self.assertEqual(instrucoes(b),[])
        for v in (True,3,-1,1.0):
            with self.assertRaises(ValueError):validar_limite(v)

    def test_ciclo_com_pcm_real_e_motor_injetado(self):
        from types import SimpleNamespace as NS
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);ff=imageio_ffmpeg.get_ffmpeg_exe()
            def wav(path,hz,seconds=2):
                t=np.arange(round(16000*seconds))/16000
                y=(5000*np.sin(2*np.pi*hz*t)*np.where(t%.5<.25,1.,.2)).astype("<i2")
                with wave.open(str(path),"wb") as f:
                    f.setnchannels(1);f.setsampwidth(2);f.setframerate(16000);f.writeframes(y.tobytes())
                return path
            source=wav(root/"input.wav",440);voice=wav(root/"voice.wav",440);alt=wav(root/"alt.wav",330)
            before=digest(source);calls=[]
            class Model:
                def transcribe(self,*args,**kwargs):
                    return [NS(no_speech_prob=0,words=[NS(start=.1,end=.4,word="hello")])],None
            def clone(text,dest,ref,idioma):wav(Path(dest),510)
            def cover(audio,lyrics,language,ref,prompt,duration):
                calls.append(prompt)
                # First cover for each category is too short; retries have full length.
                corrected="Match the reference segment duration" in prompt
                hz=440+3*len(calls)
                return wav(root/("candidate"+str(len(calls))+".wav"),hz,2 if corrected else .75)
            args=(root/"proofs","a"*64,"fixture",source,voice,voice,0,2,"en",Model(),ff,clone,cover,
                  lambda lines,de,para:["hello"],lambda _:None,(alt,None),"")
            row=gerar_linha(*args,retentativas=1)
            cell=row["celulas"]["voz_a"]
            self.assertEqual(len(cell["retentativas"]),1)
            self.assertEqual(len(cell["audios"]),2)
            self.assertEqual(cell["retentativas"][0]["estado"],"avaliada")
            self.assertTrue(any("Match the reference segment duration" in p for p in calls))
            folder=root/"proofs"/"musicas"/("a"*64)
            hashes={x["arquivo"]:digest(folder/x["arquivo"]) for x in cell["audios"]}
            n=len(calls)
            again=gerar_linha(*args,retentativas=1)
            self.assertEqual(len(again["celulas"]["voz_a"]["retentativas"]),1)
            self.assertEqual(len(calls),n)
            self.assertEqual(before,digest(source))
            for name,h in hashes.items():self.assertEqual(digest(folder/name),h)
            self.assertEqual(len(again["celulas"]["voz_a"]["audios"]),2)
if __name__=="__main__":unittest.main()
