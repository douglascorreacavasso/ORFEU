"""Bateria local de escuta e clonagem de amostras autorizadas.
Não altera pesos de modelos. Persiste transcrições e resultados por arquivo."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time

EXT = {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac", ".opus", ".wma",
       ".aiff", ".mp4", ".mkv", ".mov", ".webm", ".avi", ".m4v"}
XTTS_LANG = {"en","es","fr","de","it","pt","pl","tr","ru","nl","cs","ar","zh","ja","hu","ko","hi"}

def pasta_musicas():
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
                return os.path.expandvars(winreg.QueryValueEx(k, "My Music")[0])
        except OSError:
            pass
    return str(Path.home() / "Music")

def salvar_atomic(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".treino-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(value, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def inventario(root, exclude=()):
    result = []
    excluded = {Path(p).resolve() for p in exclude}
    for directory, dirs, files in os.walk(root, followlinks=False):
        base = Path(directory)
        dirs[:] = sorted(d for d in dirs if not (base/d).is_symlink()
                         and (base/d).resolve() not in excluded)
        for name in sorted(files):
            p = base / name
            if p.suffix.lower() not in EXT or p.is_symlink():
                continue
            try:
                st = p.stat()
                if not p.is_file():
                    continue
                key = hashlib.sha256(f"{p.resolve()}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()
                result.append((key, p))
            except OSError:
                continue
    return result

class Interrompido(Exception):
    pass

class Treino:
    def __init__(self, data, output, processor=None):
        self.data = Path(data)
        self.output = Path(output)
        self.path = self.data / "treino_local.json"
        self.lock = threading.RLock()
        self.stop = threading.Event()
        self.pause = threading.Event()
        self.worker = None
        self.processor = processor or self.processar
        self.real_processor = processor is None
        self.cover = False
        self.provas = False
        self.prova_alternativas = []
        self.prova_cantor = ''
        self.prova_retentativas = 0
        self.prova_profunda = False
        self.prova_cover = None
        self.prova_root = self.data / 'provas_clonagem'
        self.voice_root = self.data / 'grafo_vozes'
        self.cover_fn = None
        self.prepare_cover = None
        self.library_fn = None
        self.partial = {}
        self.model = None
        self.root = pasta_musicas()
        self.state = {"estado":"parado", "etapa":"", "atual":"", "total":0,
                      "processados":0, "sucessos":0, "falhas":0, "percentual":0}
        self.records = {}
        try:
            obj = json.loads(self.path.read_text(encoding="utf-8"))
            self.root = obj.get("pasta", self.root)
            self.records = obj.get("registros", {})
            self.state["estado"] = "interrompido" if obj.get("ativo") else "parado"
        except FileNotFoundError:
            pass
        except (ValueError, OSError, TypeError, AttributeError) as exc:
            # Do not overwrite a damaged checkpoint silently.
            self.state.update(estado='erro', erro=f'Checkpoint ilegível: {exc}')
            self.invalid_checkpoint = True

    def persist(self, active):
        salvar_atomic(self.path, {"pasta": self.root, "ativo":active, "registros":self.records})

    def status(self):
        with self.lock:
            rec = [r for r in self.records.values() if r.get("pasta")==self.root]
            langs = {}
            for r in rec:
                if r.get("idioma"):
                    langs[r["idioma"]] = langs.get(r["idioma"], 0) + 1
            return {**self.state, "pasta":self.root, "idiomas":langs,
                    "resultados": [{k:v for k,v in r.items() if k!="texto"} for r in rec[-100:]],
                    "total_historico":len(rec)}

    def iniciar(self, folder, continuous, retry, cover=False, provas=False, alternativas=(), cantor='', retentativas=0, profunda=False):
        with self.lock:
            if self.worker and self.worker.is_alive():
                raise ValueError("Já há uma bateria em execução.")
            if getattr(self, "invalid_checkpoint", False):
                raise ValueError("Checkpoint ilegível. Faça backup de treino_local.json antes de reparar.")
            if self.real_processor:
                import importlib.util
                missing=[m for m in ("demucs","faster_whisper","imageio_ffmpeg") if importlib.util.find_spec(m) is None]
                if missing:
                    raise ValueError("Instale os motores necessários: "+", ".join(missing))
                import motor_voz as MV
                if not MV.clonagem_disponivel():
                    raise ValueError("Instale XTTS na bancada Motores IA antes da bateria.")
            if cover and not self.cover_fn:
                raise ValueError("Motor de cover não integrado.")
            self.cover = bool(cover)
            self.provas=bool(provas);self.prova_cantor=str(cantor or '')[:160]
            from retentativas_clonagem import validar_limite
            self.prova_retentativas=validar_limite(retentativas) if self.provas else 0
            self.prova_profunda=bool(self.provas and profunda is True)
            self.prova_alternativas=[]
            if self.provas:
                from provas_clonagem import digest
                if not isinstance(alternativas,(list,tuple)) or len(alternativas)>2:raise ValueError('Selecione até duas referências alternativas.')
                for value in alternativas:
                    if not value:
                        self.prova_alternativas.append(None);continue
                    path=Path(value).expanduser().resolve()
                    if not path.is_file() or path.suffix.lower() not in EXT:raise ValueError('Referência alternativa inválida.')
                    if any(x is not None and digest(path)==digest(x) for x in self.prova_alternativas):raise ValueError('As duas referências alternativas devem ser diferentes.')
                    self.prova_alternativas.append(path)
            p = Path(folder or self.root).expanduser().resolve()
            if not p.is_dir():
                raise ValueError("Selecione uma pasta de músicas existente.")
            if p == self.output.resolve() or self.output.resolve() in p.parents or p == self.data.resolve():
                raise ValueError("Escolha a pasta original, não a pasta de resultados.")
            self.root = str(p)
            if retry:
                self.records = {k:r for k,r in self.records.items()
                                if not (r.get("pasta")==self.root and (r.get("estado")=="erro" or (self.provas and r.get("matriz") and (r.get("matriz_geradas",0)<6 or
                                    (self.prova_retentativas>r.get("matriz_limite_retentativas",0)
                                     and (not r.get("matriz_triagem") or r["matriz_triagem"].get("reprovada na triagem",0)>0))))))}
            self.stop.clear()
            self.pause.clear()
            self.state.update(estado="rodando", etapa="Inventário", atual="", total=0,
                              processados=0, sucessos=0, falhas=0, percentual=0, erro="")
            self.persist(True)
            self.worker = threading.Thread(target=self.run, args=(continuous,), daemon=True)
            self.worker.start()

    def comando(self, action):
        with self.lock:
            if not self.worker or not self.worker.is_alive():
                raise ValueError("Nenhuma bateria em execução.")
            if action=="pausar":
                self.pause.set()
                self.state["estado"]="pausa solicitada"
            elif action=="retomar":
                self.pause.clear()
                self.state["estado"]="rodando"
            elif action=="parar":
                self.stop.set()
                self.pause.clear()
                self.state["estado"]="parada solicitada"
            else:
                raise ValueError("Comando inválido.")

    def checkpoint(self, stage):
        if self.stop.is_set():
            raise Interrompido()
        while self.pause.is_set():
            with self.lock:
                self.state["estado"]="pausado"
            if self.stop.wait(.3):
                raise Interrompido()
        with self.lock:
            self.state.update(estado="rodando", etapa=stage)

    def valido(self, r):
        if not r or r.get("pasta")!=self.root:
            return False
        if r.get("estado")=="erro":
            return True
        if self.provas and not r.get("matriz"):return False
        if self.cover and not (self.output / r.get('cover','')).is_file():
            return False
        return r.get("estado")=="ok" and all(
            (self.output / r.get(k, "")).is_file() for k in ("referencia","clone"))

    def run(self, continuous):
        terminal="concluido"
        try:
            if self.cover and self.prepare_cover:
                self.checkpoint("Ligando motor de música ACE-Step")
                self.prepare_cover(self.checkpoint)
            while True:
                self.checkpoint("Inventário")
                items=inventario(self.root, (self.output,self.data))
                with self.lock:
                    known=[self.records[k] for k,p in items if self.valido(self.records.get(k))]
                    self.state.update(total=len(items), processados=len(known),
                        sucessos=sum(r["estado"]=="ok" for r in known),
                        falhas=sum(r["estado"]=="erro" for r in known),
                        percentual=round(100*len(known)/len(items),1) if items else 0)
                for key, p in items:
                    self.checkpoint("Preparando arquivo")
                    if self.valido(self.records.get(key)):
                        continue
                    with self.lock:
                        self.state["atual"]=p.name
                    self.partial = {}
                    try:
                        record=self.processor(key,p,self.checkpoint)
                        if not all((self.output / record.get(k,"")).is_file() for k in ("referencia","clone")):
                            raise RuntimeError("O motor não produziu os dois arquivos esperados.")
                        if self.cover and not (self.output / record.get("cover","")).is_file():
                            raise RuntimeError("ACE-Step não produziu a versão musical.")
                        record.update(estado="ok")
                    except Interrompido:
                        raise
                    except Exception as exc:
                        record={**self.partial,"estado":"erro","erro":str(exc)[:500]}
                    with self.lock:
                        self.records[key]={**record,"nome":p.name,"pasta":self.root}
                        self.persist(True)
                        self.state["processados"]+=1
                        self.state["sucessos" if record["estado"]=="ok" else "falhas"]+=1
                        self.state["percentual"]=round(100*self.state["processados"]/len(items),1)
                    if self.library_fn and record.get("referencia"):
                        try:
                            self.library_fn(p.name, record)
                        except Exception as exc:
                            with self.lock:
                                self.state["erro"]="Biblioteca: "+str(exc)
                if not continuous:
                    terminal="concluido com falhas" if self.state["falhas"] else "concluido"
                    break
                with self.lock:
                    self.state.update(estado="monitorando", etapa="Verificando novas músicas a cada 30 s",atual="")
                for _ in range(30):
                    if self.stop.wait(1):
                        raise Interrompido()
                    if self.pause.is_set():
                        self.checkpoint("Monitoramento")
        except Interrompido:
            terminal="interrompido"
        except Exception as exc:
            terminal="erro"
            with self.lock:
                self.state["erro"]=str(exc)
        finally:
            with self.lock:
                self.state.update(estado=terminal, atual="", etapa="")
                try:
                    self.persist(False)
                except OSError as exc:
                    self.state.update(estado="erro", erro=f"Checkpoint: {exc}")

    def processar(self,key,path,stage):
        import motor_voz as MV
        from faster_whisper import WhisperModel
        import shutil
        self.output.mkdir(parents=True, exist_ok=True)
        ff=MV._ffmpeg()
        with tempfile.TemporaryDirectory(prefix="orfeu-treino-") as td:
            tmp=Path(td)
            wav=tmp/"orig.wav"
            stage("Extraindo áudio (FFmpeg)")
            subprocess.run([ff,"-nostdin","-y","-v","error","-i",str(path),
                            "-vn","-ac","2","-ar","44100",str(wav)],
                           check=True,timeout=900,capture_output=True)
            stage("Separando voz e instrumental (Demucs, CPU)")
            subprocess.run([sys.executable,"-m","demucs","-n","htdemucs",
                            "--two-stems","vocals","-d","cpu","-o",td,str(wav)],
                           check=True,timeout=3600,capture_output=True)
            vocal=tmp/"htdemucs"/"orig"/"vocals.wav"
            if not vocal.is_file():
                raise RuntimeError("Demucs não produziu a faixa vocal.")
            stage("Reconhecendo idioma e transcrevendo a faixa vocal")
            if self.model is None:
                self.model=WhisperModel("small",device="cpu",compute_type="int8")
            segs,info=self.model.transcribe(str(vocal),beam_size=3,vad_filter=True)
            segs=[s for s in segs if s.text.strip() and s.no_speech_prob<.6]
            if not segs:
                raise RuntimeError("Não há fala/canto reconhecível na faixa vocal.")
            lang=info.language
            text=" ".join(s.text.strip() for s in segs)
            self.partial={"idioma":lang,"confianca":round(info.language_probability,3),
                          "texto":text}
            if lang not in XTTS_LANG:
                raise RuntimeError(f"Idioma detectado {lang}; XTTS não oferece clonagem neste idioma.")
            # A amostra corresponde a um trecho realmente reconhecido, não ao silêncio inicial.
            best=max(segs,key=lambda s:s.end-s.start)
            snippet=best.text.strip()[:240]
            ref=tmp/"ref.wav"
            clone=tmp/"clone.wav"
            stage("Recortando referência vocal e clonando amostra falada (XTTS)")
            subprocess.run([ff,"-nostdin","-y","-v","error","-ss",str(max(0,best.start-1)),
                            "-i",str(vocal),"-t",str(min(25,max(6,best.end-best.start+2))),
                            "-ac","1","-ar","24000",str(ref)],check=True,timeout=120,capture_output=True)
            if not MV.clonagem_disponivel():
                raise RuntimeError("Instale XTTS na bancada Motores IA.")
            MV.gerar_clonado(snippet,str(clone),str(ref),idioma="zh-cn" if lang=="zh" else lang)
            if not clone.is_file() or clone.stat().st_size<100:
                raise RuntimeError("Clonagem sem áudio válido.")
            stage("Salvando amostras e conhecimento linguístico")
            refname=f"treino_{key}_ref.wav"
            clonename=f"treino_{key}_clone.wav"
            for source,name in [(ref,refname),(clone,clonename)]:
                partial=self.output/(name+".tmp")
                shutil.copyfile(source,partial)
                os.replace(partial,self.output/name)
            result={"idioma":lang,"confianca":round(info.language_probability,3),
                    "texto":text,"amostra_texto":snippet,"referencia":refname,
                    "clone":clonename,"tipo":"amostra falada XTTS"}
            self.partial=dict(result)
            if self.provas:
                from provas_clonagem import gerar_linha
                def translate(lines,de,para):
                    from traducao_letra import traduzir_linhas
                    return traduzir_linhas(lines,de,para)
                def musical(*args):
                    MV._cache_xtts=None
                    import gc
                    gc.collect()
                    if not self.prova_cover:raise RuntimeError("Motor de evidências musicais indisponível.")
                    if self.prepare_cover:self.prepare_cover(stage)
                    return self.prova_cover(*args)
                start=max(0,best.start-1)
                row=gerar_linha(self.prova_root,key,path.name,wav,vocal,ref,start,35,lang,self.model,ff,
                                MV.gerar_clonado,musical,translate,stage,self.prova_alternativas,self.prova_cantor,
                                retentativas=self.prova_retentativas,profunda=self.prova_profunda)
                if self.prova_cantor and row.get("celulas",{}).get("original",{}).get("audios"):
                    try:
                        from grafo_vozes import Graph,decode
                        voice=self.prova_root/"musicas"/key/"voz_original.wav"
                        Graph(self.voice_root).add(self.prova_cantor,decode(ff,voice),tipo="canto",source=path.name,
                            palavras=row["celulas"]["original"]["audios"][0]["palavras"])
                    except Exception as exc:result["grafo_aviso"]=str(exc)[:300]
                result["matriz"]=key
                result["matriz_triagem"]=row.get("auditoria",{}).get("triagem",{})
                result["matriz_limite_retentativas"]=self.prova_retentativas
                result["matriz_retentativas"]=sum(len(c.get("retentativas",[])) for c in row["celulas"].values())
                result["matriz_geradas"]=sum(c.get("estado") in ("original","gerado · não validado") for c in row["celulas"].values())
                self.partial=dict(result)
            if self.cover:
                stage("Recriando música com ACE-Step (cover, fidelidade não garantida)")
                # Release the cached voice model before allocating the music model.
                # The ACE server may still use GPU memory; capacity is not guaranteed.
                MV._cache_xtts=None
                import gc
                gc.collect()
                try:
                    import torch
                    if torch.cuda.is_available(): torch.cuda.empty_cache()
                except ImportError:
                    pass
                cover_path=Path(self.cover_fn(str(wav),text,lang))
                if not cover_path.is_file() or cover_path.stat().st_size<100:
                    raise RuntimeError("Cover não produzido pelo ACE-Step.")
                covername=f"treino_{key}_cover{cover_path.suffix}"
                partial=self.output/(covername+".tmp")
                shutil.copyfile(cover_path,partial)
                os.replace(partial,self.output/covername)
                result["cover"]=covername
                result["tipo"]="amostra falada XTTS + cover ACE-Step (não valida identidade vocal)"
            return result

def registrar(app,data,output,cover_fn=None,prepare_cover=None,library_fn=None,prova_cover=None):
    from flask import request,jsonify,send_from_directory
    treino=Treino(data,output)
    treino.prova_cover=prova_cover
    from grafo_vozes import registrar as registrar_vozes
    def _ff():
        import motor_voz as MV
        return MV._ffmpeg()
    registrar_vozes(app,treino.voice_root,_ff)
    from clone_learning_r31 import registrar as registrar_clone_graph
    registrar_clone_graph(app,treino.voice_root)
    @app.get("/api/treino/matriz/")
    def treino_matriz():
        from provas_clonagem import render
        render(treino.prova_root)
        return send_from_directory(treino.prova_root,"index.html")
    @app.get("/api/treino/matriz/musicas/<path:f>")
    def treino_matriz_audio(f):
        return send_from_directory(treino.prova_root/"musicas",f)
    @app.post("/api/treino/matriz/reavaliar")
    def treino_matriz_reavaliar():
        from provas_clonagem import audit_row
        with treino.lock:
            if treino.worker and treino.worker.is_alive():
                return jsonify(erro="Pare a bateria antes de reavaliar os arquivos."),409
            try:
                data=request.get_json(silent=True) or {}
                return jsonify(audit_row(treino.prova_root,str(data.get("id","")),_ff(),deep=data.get("profunda") is True))
            except (OSError,ValueError,TypeError,KeyError) as exc:return jsonify(erro=str(exc)[:300]),400
    @app.get("/api/treino/matriz/resumo")
    def treino_matriz_resumo():
        from triagem_clonagem import resumo
        from provas_clonagem import LOCK
        with LOCK:return jsonify(resumo(treino.prova_root))
    @app.get("/api/treino/matriz/zip")
    def treino_matriz_zip():
        from provas_clonagem import archive
        path=archive(treino.prova_root)
        return send_from_directory(path.parent,path.name,as_attachment=True)
    treino.cover_fn=cover_fn
    treino.prepare_cover=prepare_cover
    treino.library_fn=library_fn
    @app.get("/api/treino/status")
    def treino_status():
        return jsonify(treino.status())
    @app.get("/api/treino/conhecimento")
    def treino_conhecimento():
        # Local only: export is explicitly requested by the operator.
        from collections import Counter
        import re
        with treino.lock:
            registros=[r for r in treino.records.values()
                       if r.get("pasta")==treino.root and r.get("texto")]
            por_idioma={}
            for r in registros:
                counter=por_idioma.setdefault(r["idioma"],Counter())
                counter.update(re.findall(r"[^\W\d_]+",r["texto"].casefold(),flags=re.UNICODE))
            result={"tipo":"corpus local de reconhecimento; não treinamento neural",
                    "idiomas":{k:dict(v.most_common(1000)) for k,v in por_idioma.items()},
                    "transcricoes":[{k:r.get(k) for k in ("nome","idioma","confianca","texto")} for r in registros]}
        resp=jsonify(result)
        resp.headers["Content-Disposition"]='attachment; filename="orfeu_conhecimento.json"'
        return resp

    @app.post("/api/treino/iniciar")
    def treino_iniciar():
        d=request.get_json(silent=True) or {}
        if d.get("autorizado") is not True:
            return jsonify(erro="Confirme autorização para usar e clonar as vozes."),400
        try:
            treino.iniciar(d.get("pasta"), d.get("continuo") is True,d.get("repetir_falhas") is True,d.get("cover") is True,d.get("provas") is True,d.get("alternativas",[]),d.get("cantor",""),d.get("retentativas",0),d.get("profunda") is True)
            return jsonify(treino.status())
        except (ValueError,OSError,TypeError) as exc:
            return jsonify(erro=str(exc)),400
    @app.post("/api/treino/comando")
    def treino_comando():
        try:
            treino.comando((request.get_json(silent=True) or {}).get("acao"))
            return jsonify(treino.status())
        except ValueError as exc:
            return jsonify(erro=str(exc)),400
