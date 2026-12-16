"""Local, portable evidence gallery. Candidates are never declared verified clones."""
import hashlib
import html
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading
import zipfile
import uuid
from retentativas_clonagem import validar_limite, escolher, instrucoes
from persistencia_galeria import salvar_json, salvar_texto
from medir_evidencias import read_pcm, describe, compare, text_score
from triagem_clonagem import avaliar, registrar_historico, resumo

COLS=(("original","1 · Original"),("voz_a","2 · Outra voz A"),
      ("pt","3 · Voz original em português"),("instrumentos","4 · Voz original / outros instrumentos"),
      ("voz_b","5 · Outra voz B / outros instrumentos"),("fala","6 · Voz original falando PT + EN"))
SPEECH={"pt":"Olá. Esta é uma amostra de voz falada em português, para comparação de timbre e pronúncia.",
        "en":"Hello. This is a spoken voice sample in English, for comparing tone and pronunciation."}
LOCK=threading.RLock()

def digest(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()

def words(model,path,language=None):
    # Timings belong to this actual recording, never copied from the original.
    segs,info=model.transcribe(str(path),language=language,beam_size=3,vad_filter=True,word_timestamps=True)
    result=[]
    for s in segs:
        if getattr(s,"no_speech_prob",0)>.6:continue
        for w in s.words or []:
            a,b=float(w.start),float(w.end);text=w.word.strip()
            if text and math.isfinite(a) and math.isfinite(b) and 0<=a<b:
                result.append({"inicio":a,"fim":b,"texto":text})
    return result

def melody_chart(points):
    """Inline SVG from measurements only; accessible time-selectable intervals."""
    if not points:return ""
    esc=lambda x:html.escape(str(x),quote=True)
    vals=[float(q[k]) for q in points for k in ("original","candidata")
          if q.get(k) is not None and math.isfinite(float(q[k]))]
    if not vals:return '<small>Trajetória vocal inconclusiva.</small>'
    low=min(vals)-1;high=max(vals)+1
    end=max(.5,float(points[-1]["t"])+.5)
    def xy(q,k):return 12+276*float(q["t"])/end,12+84*(high-float(q[k]))/(high-low)
    out=['<div class="melody"><small>Melodia medida: <span style="color:#5ce1e6">original</span> / <span style="color:#d9a4ff">candidata</span></small><svg viewBox="0 0 300 112" style="width:100%;background:#0a0f1e;border-radius:6px" role="img" aria-label="Trajetória de notas vocais em intervalos de meio segundo">']
    for q in points:
        if q.get("erro_cents") is not None and q["erro_cents"]>50:
            x=12+276*float(q["t"])/end
            out.append(f'<rect x="{x:.2f}" y="8" width="{276*.5/end:.2f}" height="92" fill="#bb573b" opacity=".23"/>')
    for key,color in (("original","#5ce1e6"),("candidata","#d9a4ff")):
        prev=None
        for q in points:
            if q.get(key) is None:
                prev=None;continue
            x,y=xy(q,key)
            if prev is not None:out.append(f'<line x1="{prev[0]:.2f}" y1="{prev[1]:.2f}" x2="{x:.2f}" y2="{y:.2f}" stroke="{color}" stroke-width="1.5"/>')
            out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="1.8" fill="{color}"/>')
            prev=(x,y)
    out.append('</svg><small>Fundo laranja: erro mediano acima de 50 cents. Lacunas: sem medida.</small><div style="display:flex;gap:4px;flex-wrap:wrap">')
    worst=sorted((q for q in points if q.get("erro_cents") is not None and q["erro_cents"]>50),key=lambda q:q["erro_cents"],reverse=True)[:5]
    for q in worst:
        out.append('<button class="melody-seek" data-time="'+esc(q["t"])+'" title="'+esc(q["erro_cents"])+' cents">'+esc(q["t"])+' s</button>')
    out.append('</div></div>')
    return "".join(out)

def render(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    with LOCK:
        rows=[]
        for p in sorted((root/"musicas").glob("*/manifest.json")):
            try:rows.append(json.loads(p.read_text(encoding="utf-8")))
            except (OSError,ValueError):continue
        esc=lambda x:html.escape(str(x if x is not None else ""),quote=True)
        parts=['<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ORFEU | Matriz de evidências</title><style>body{background:#0a0f1e;color:#dbeafe;font:15px system-ui;margin:22px}h1{color:#5ce1e6}p{max-width:1000px;color:#afc9df}table{border-collapse:separate;border-spacing:5px;min-width:1500px;width:100%;table-layout:fixed}th,td{background:#111a2e;border:1px solid #2f5274;border-radius:8px;padding:12px;vertical-align:top}th{color:#5ce1e6;position:sticky;top:0}audio{width:100%;height:42px}small{display:block;color:#abc4da;margin:8px 0}.lyrics{max-height:170px;overflow:auto;line-height:1.85}.lyrics span{padding:2px 3px;cursor:pointer}.lyrics .on{background:#5ce1e6;color:#0a0f1e;border-radius:4px}.pending{color:#ffc66d}a{color:#5ce1e6}.scroll{overflow:auto}caption{text-align:left;margin:8px}h3{margin:0 0 8px;color:#fff}</style><h1>ORFEU · Matriz de evidências de clonagem</h1><p>Uma linha por música, seis colunas. Os áudios e a letra reconhecida com tempos próprios ficam nesta pasta; copie a pasta inteira ou baixe o ZIP. Reprodução gerada é candidata, não comprovação de 100% de fidelidade. A identidade vocal, melodia, ritmo, instrumentação e letra exigem validação independente.</p><div class="scroll"><table><thead><tr>']
        summary=resumo(root)
        # The aggregate counts candidates, never songs declared successful.
        banner="<p><b>Triagem técnica:</b> "+esc(" · ".join(k+": "+str(v) for k,v in summary["candidatas_por_estado"].items()) or "sem avaliações")+". Limiares experimentais; revisão humana necessária.</p>"
        parts[0]=parts[0].replace('<div class="scroll"><table>',banner+'<div class="scroll"><table>',1)
        parts.extend("<th>"+esc(label)+"</th>" for _,label in COLS);parts.append("</tr></thead><tbody>")
        for row in rows:
            parts.append("<tr>")
            for key,label in COLS:
                cell=row.get("celulas",{}).get(key,{})
                parts.append("<td><h3>"+esc(row.get("nome"))+"</h3><small>"+esc(row.get("cantor") or "Identidade não confirmada")+" · "+esc(label)+"</small>")
                parts.append('<small class="pending">'+esc(cell.get("estado","pendente"))+" · "+esc(cell.get("motivo",""))+"</small>")
                if key=="original":parts.append('<button hidden class="audit" data-id="'+esc(row["id"])+'">Reavaliar arquivos desta linha</button><button hidden class="audit deep" data-id="'+esc(row["id"])+'">Auditoria vocal e instrumental (CPU)</button><small class="audit-status" role="status"></small>')
                attempts=cell.get("retentativas",[])
                if attempts:
                    parts.append("<small>Retentativas registradas: "+esc(len(attempts))+"</small>")
                    for a in attempts:
                        parts.append("<small>"+esc(a.get("estado"))+" · "+esc(a.get("motivo",""))+"</small>")
                for item in cell.get("audios",[]):
                    rel="musicas/"+row["id"]+"/"+Path(item["arquivo"]).name
                    if not (root/rel).is_file():
                        parts.append('<small class="pending">Arquivo ausente</small>');continue
                    if item.get("arquivo")==cell.get("preferida_tecnica"):
                        parts.append("<small>Preferida técnica provisória · escuta humana necessária</small>")
                    if item.get("integridade"):parts.append("<small>Integridade: "+esc(item["integridade"])+"</small>")
                    if item.get("duplicado_de"):parts.append("<small class=\"pending\">PCM repetido de "+esc(item["duplicado_de"])+"; transformação não demonstrada.</small>")
                    parts.append('<section><small>'+esc(item.get("rotulo"))+'</small><audio controls preload="none" src="'+esc(rel)+'"></audio><a download href="'+esc(rel)+'">Baixar áudio</a>')
                    if item.get("texto_pedido"):parts.append("<small>Texto solicitado: "+esc(item["texto_pedido"])+"</small>")
                    if item.get("similaridade_texto") is not None:parts.append("<small>Similaridade do texto reconhecido: "+esc(round(100*item["similaridade_texto"]))+"% (não mede identidade vocal)</small>")
                    measures=item.get("medidas") or {}
                    if measures:
                        def pct(key):
                            v=measures.get(key);return "inconclusivo" if v is None else str(round(v*100,1))+"%"
                        if "similaridade_harmonica" in measures:
                            parts.append("<small>Harmonia (mix): "+esc(pct("similaridade_harmonica"))+
                                " · cobertura ativa: "+esc(pct("cobertura_ativa"))+
                                " · correlação de ataques: "+esc(measures.get("correlacao_ataques") if measures.get("correlacao_ataques") is not None else "inconclusiva")+
                                " · diferença de duração: "+esc(str(measures["diferenca_duracao_s"])+" s")+"</small>")
                            parts.append("<small>Identidade, melodia vocal e instrumentação: não medidas por esta régua.</small>")
                        if measures.get("erro"):parts.append("<small>Medidas indisponíveis: "+esc(measures["erro"])+"</small>")
                    deep=item.get("medidas_separadas") or {}
                    if deep.get("erro"):parts.append("<small>Auditoria separada: "+esc(deep["erro"])+"</small>")
                    elif deep:
                        melody=deep["melodia"]
                        def val(x,unit=""):return "inconclusivo" if x is None else str(x)+unit
                        parts.append("<small>Melodia vocal: erro mediano "+esc(val(melody["erro_mediano_cents"]," cents"))+
                            " · cobertura "+esc(val(round(melody["cobertura_vozeada"]*100,1),"%"))+
                            " · notas dentro de 50 cents "+esc(val(None if melody["proporcao_ate_50_cents"] is None else round(melody["proporcao_ate_50_cents"]*100,1),"%"))+"</small>")
                        parts.append("<small>Distância MFCC vocal: "+esc(val(deep["distancia_timbre_mfcc"]))+
                            " · identidade não confirmada. Sobreposição dos grupos instrumentais: "+esc(val(deep["sobreposicao_grupos"]))+"</small>")
                        for field,label in (("energia_original","Original"),("energia_candidata","Candidata")):
                            if deep.get(field) is not None:
                                parts.append("<small>"+label+" (energia por grupo): "+esc(" · ".join(k+" "+str(round(v*100,1))+"%" for k,v in deep[field].items()))+"</small>")
                        backing=deep.get("acompanhamento")
                        if backing:parts.append("<small>Acompanhamento separado: harmonia "+esc(val(backing["similaridade_harmonica"]))+
                            " · ataques "+esc(val(backing["correlacao_ataques"]))+"</small>")
                        parts.append("<small>Grupos estimados pelo Demucs; não certificam troca de instrumentos.</small>")
                        parts.append(melody_chart(deep.get("linha_melodica",[])))
                    gate=item.get("triagem") or {}
                    if gate:
                        parts.append('<details style="border:1px solid #425976;padding:8px;border-radius:6px"><summary>Triagem: '+esc(gate["estado"])+'</summary><small>Limiares experimentais. Nenhuma conclusão sobre identidade vocal.</small>')
                        for t in gate["criterios"]:
                            val=t.get("valor")
                            criterion=esc(t["criterio"])+": "+esc(t["estado"])+" · "+esc(val if val is not None else "sem medida")
                            if "limiar" in t:criterion+=" ("+esc(t["operador"])+" "+esc(t["limiar"])+")"
                            parts.append("<small>"+criterion+" — "+esc(t["acao"])+"</small>")
                        parts.append("</details>")
                    parts.append('<div class="lyrics">')
                    for word in item.get("palavras",[]):
                        parts.append('<span data-a="'+esc(word["inicio"])+'" data-b="'+esc(word["fim"])+'">'+esc(word["texto"])+'</span> ')
                    if not item.get("palavras"):parts.append("Sem alinhamento de palavras confirmado.")
                    parts.append("</div>")
                    tracks=item.get("faixas_auditoria",[])
                    if tracks:
                        labels={"vocals":"Voz","drums":"Bateria","bass":"Baixo","guitar":"Guitarra","piano":"Piano","other":"Outros"}
                        parts.append('<details class="stem-list"><summary>Ouvir faixas separadas (Demucs)</summary><small>Estimativas do separador, mono 16 kHz. Não são os masters originais.</small>')
                        for track in tracks:
                            name=Path(track["arquivo"]).name
                            rel_stem="musicas/"+row["id"]+"/"+name
                            if not (root/rel_stem).is_file():continue
                            parts.append('<div class="stem"><small>'+esc(labels.get(track["grupo"],track["grupo"]))+'</small><audio controls preload="none" data-stem="'+esc(track["grupo"])+'" src="'+esc(rel_stem)+'"></audio><a download href="'+esc(rel_stem)+'">Baixar faixa</a></div>')
                        parts.append("</details>")
                    parts.append("</section>")
                parts.append("</td>")
            parts.append("</tr>")
        parts.append('</tbody></table></div><script>if(location.pathname==="/api/treino/matriz/"){document.querySelectorAll(".audit").forEach(b=>{b.hidden=false;b.onclick=async()=>{const status=b.parentElement.querySelector(".audit-status"),buttons=b.parentElement.querySelectorAll(".audit");buttons.forEach(x=>x.disabled=true);status.textContent=b.classList.contains("deep")?"Separando e medindo faixas em CPU…":"Reavaliando…";try{const res=await fetch("/api/treino/matriz/reavaliar",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({id:b.dataset.id,profunda:b.classList.contains("deep")})});const data=await res.json();if(!res.ok)throw Error(data.erro);location.reload()}catch(e){status.textContent=e.message;buttons.forEach(x=>x.disabled=false)}}})}document.querySelectorAll("section").forEach(s=>{const a=s.querySelector("audio"),w=[...s.querySelectorAll("[data-a]")];let last=null;function sync(){const t=a.currentTime;let active=null;for(const x of w){const on=t>=Number(x.dataset.a)&&t<Number(x.dataset.b);x.classList.toggle("on",on);if(on)active=x}if(active&&active!==last){active.scrollIntoView({block:"nearest",inline:"nearest"});last=active}}a.addEventListener("timeupdate",sync);a.addEventListener("seeked",sync);a.addEventListener("ended",sync);w.forEach(x=>x.onclick=()=>{a.currentTime=Number(x.dataset.a);a.play().catch(()=>{})});s.querySelectorAll(".melody-seek").forEach(b=>b.onclick=()=>{a.currentTime=Number(b.dataset.time);a.play().catch(()=>{})})});document.querySelectorAll("audio").forEach(a=>a.addEventListener("play",()=>document.querySelectorAll("audio").forEach(b=>{if(a!==b)b.pause()})));</script></html>')
        salvar_texto(root/"index.html","".join(parts))
        return len(rows)

def archive(root):
    root=Path(root)
    with LOCK:
        render(root)
        path=root/"ORFEU-matriz.zip"
        fd,tmp=tempfile.mkstemp(dir=root,suffix=".zip");os.close(fd)
        try:
            with zipfile.ZipFile(tmp,"w",zipfile.ZIP_DEFLATED,compresslevel=3) as z:
                z.write(root/"index.html","index.html")
                for p in sorted((root/"musicas").rglob("*")):
                    if p.is_file() and not p.is_symlink():z.write(p,p.relative_to(root).as_posix())
            os.replace(tmp,path)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
        return path

def audit_row(root,key,ff,deep=False,separator=None):
    """Audit archived files in place without regeneration, changing no audio."""
    if not re.fullmatch(r"[0-9a-f]{64}",key):raise ValueError("ID inválido.")
    root=Path(root);folder=root/"musicas"/key;manifest=folder/"manifest.json"
    with LOCK:
        row=json.loads(manifest.read_text(encoding="utf-8"))
        if row.get("id")!=key:raise ValueError("Manifesto incompatível.")
        seen={};source=None;source_hash=None;deep_source=None;deep_error=None;counts={"integridade_ok":0,"falhas":0,"repetidos":0}
        if deep:
            from medir_vozes_e_faixas import analyse,compare_stems,demucs_cpu,archive_stems
            separator=separator or demucs_cpu
        for kind,_ in COLS:
            for item in row.get("celulas",{}).get(kind,{}).get("audios",[]):
                item.pop("duplicado_de",None)
                item.pop("medidas",None)
                path=folder/Path(item["arquivo"]).name
                try:
                    if not item.get("sha256"):raise ValueError("Sem hash registrado na geração.")
                    if path.is_symlink() or not path.is_file():raise ValueError("Arquivo ausente ou inválido.")
                    if digest(path)!=item["sha256"]:raise ValueError("Hash divergente do manifesto.")
                    sig=describe(read_pcm(ff,path));item["integridade"]="hash e áudio válidos"
                    item["pcm_sha256"]=sig["pcm_sha256"];item["duracao_s"]=round(sig["duracao"],3)
                    counts["integridade_ok"]+=1
                    if kind=="original":
                        source=sig;source_hash=item["sha256"]
                        if deep:
                            try:
                                separated,sr=separator(path)
                                deep_source=analyse(separated,sr)
                                item["faixas_auditoria"]=archive_stems(folder,item["sha256"],separated,sr)
                            except Exception as exc:
                                deep_source=None;deep_error=str(exc)[:200];item.pop("faixas_auditoria",None)
                    else:
                        fingerprint=sig["pcm_sha256"]
                        if fingerprint in seen:
                            item["duplicado_de"]=seen[fingerprint];counts["repetidos"]+=1
                        if kind!="fala":
                            item["medidas"]=compare(source,sig) if source else {"erro":"Original sem integridade confirmada."}
                            provenance={"original":source_hash,"candidata":item["sha256"]}
                            if not deep and item.get("origem_medidas_separadas")!=provenance:
                                item.pop("medidas_separadas",None);item.pop("faixas_auditoria",None)
                                item.pop("origem_medidas_separadas",None)
                            if deep:
                                try:
                                    if deep_source is None:raise ValueError(deep_error or "Original sem separação disponível.")
                                    separated,sr=separator(path)
                                    item["medidas_separadas"]=compare_stems(deep_source,analyse(separated,sr))
                                    item["faixas_auditoria"]=archive_stems(folder,item["sha256"],separated,sr)
                                    item["origem_medidas_separadas"]=provenance
                                except Exception as exc:
                                    item.pop("origem_medidas_separadas",None)
                                    item["medidas_separadas"]={"erro":str(exc)[:200]}
                                    item.pop("faixas_auditoria",None)
                    seen.setdefault(sig["pcm_sha256"],kind+":"+path.name)
                except Exception as exc:
                    item["integridade"]="falha: "+str(exc)[:200];counts["falhas"]+=1
                    item.pop("medidas_separadas",None)
                    item.pop("faixas_auditoria",None)
                    item.pop("origem_medidas_separadas",None)
                if kind!="original":
                    item["triagem"]=avaliar(kind,item,source_hash)
        for kind in ("voz_a","pt","instrumentos","voz_b"):
            if kind in row.get("celulas",{}):escolher(row["celulas"][kind])
        gates=[item["triagem"]["estado"] for kind,cell in row.get("celulas",{}).items() if kind!="original" for item in cell.get("audios",[]) if "triagem" in item]
        counts["triagem"]={state:gates.count(state) for state in sorted(set(gates))}
        try:counts["episodios_locais"]=registrar_historico(folder,row)
        except (OSError,ValueError,TypeError) as exc:counts["historico_aviso"]=str(exc)[:300]
        row["auditoria"]=counts;salvar_json(manifest,row);render(root)
        return counts

def gerar_linha(root,key,nome,wav,vocal,ref,start,duration,lang,model,ff,clone,cover,translate,stage,alternates=(),cantor="",retentativas=0,profunda=False):
    """Generate and optionally retry measured failures; checkpoint each attempt."""
    retentativas=validar_limite(retentativas)
    if not re.fullmatch(r"[0-9a-f]{64}",key):raise ValueError("ID de música inválido.")
    root=Path(root);folder=root/"musicas"/key;folder.mkdir(parents=True,exist_ok=True)
    manifest=folder/"manifest.json"
    row={"id":key,"nome":nome,"cantor":cantor,"inicio":start,"duracao":duration,"idioma":lang,"celulas":{}}
    if manifest.is_file():
        previous=json.loads(manifest.read_text(encoding="utf-8"))
        row["celulas"]=previous.get("celulas",{})
        if "auditoria" in previous:row["auditoria"]=previous["auditoria"]
        # All versions must continue to reference the exact same original clip.
        start=row["inicio"]=previous.get("inicio",start)
        duration=row["duracao"]=previous.get("duracao",duration)
        if not cantor:row["cantor"]=previous.get("cantor","")
    def save():
        with LOCK:
            salvar_json(manifest,row);render(root)
    def attempt(key,fn):
        stage("Matriz · "+dict(COLS)[key])
        existing=row["celulas"].get(key,{})
        musical=key in ("voz_a","pt","instrumentos","voz_b")
        old=existing.get("audios",[])
        def intact(x):
            path=folder/Path(x["arquivo"]).name
            return not path.is_symlink() and path.is_file() and x.get("sha256")==digest(path)
        if old and (any(map(intact,old)) if musical else all(map(intact,old))):return
        if key=="original" and old:
            raise ValueError("Original arquivado alterado; restaure o arquivo conforme o hash antes de continuar.")
        try:
            items=fn()
            row["celulas"][key]={**existing,"estado":"original" if key=="original" else "gerado · não validado","audios":old+items if musical else items}
            row["celulas"][key].pop("motivo",None)
        except Exception as e:
            from treino_local import Interrompido
            if isinstance(e,Interrompido):raise
            row["celulas"][key]={**existing,"estado":"bloqueado / falhou","motivo":str(e)[:400],"audios":old if musical else []}
        save()
    def cut(source,target):
        subprocess.run([ff,"-nostdin","-y","-v","error","-ss",str(start),"-i",str(source),"-t",str(duration),"-ac","2","-ar","44100",str(target)],check=True,timeout=180,capture_output=True)
    def item(file,label,requested="",alignment=None,language=None):
        path=Path(file)
        if not path.is_file() or path.stat().st_size<100:raise RuntimeError("Motor não devolveu áudio válido.")
        if path.name!="original.wav" and digest(path)==digest(folder/"original.wav"):raise RuntimeError("O arquivo é idêntico ao original; não é prova de transformação.")
        # A file extension or length alone is not proof of valid audio.
        signal=describe(read_pcm(ff,path))
        try:timings=words(model,alignment or path,language)
        except Exception:timings=[]
        timings=[w for w in timings if w["inicio"]<signal["duracao"] and w["fim"]<=signal["duracao"]+.1]
        heard=" ".join(w["texto"] for w in timings)
        return {"arquivo":path.name,"rotulo":label,"texto_pedido":requested,"palavras":timings,"sha256":digest(path),
                "pcm_sha256":signal["pcm_sha256"],"duracao_s":round(signal["duracao"],3),
                "similaridade_texto":text_score(requested,heard)}
    original=folder/"original.wav";isolated=folder/"voz_original.wav"
    def source():
        cut(wav,original);cut(vocal,isolated)
        return [item(original,"Trecho original",alignment=isolated,language=lang)]
    attempt("original",source)
    if row["celulas"].get("original",{}).get("estado")!="original":return row
    if not isolated.is_file():cut(vocal,isolated)
    original_words=row["celulas"]["original"]["audios"][0]["palavras"]
    lyrics=" ".join(x["texto"] for x in original_words)
    source_signal=None
    try:source_signal=describe(read_pcm(ff,original))
    except Exception:pass
    # Use the source's real spoken/ sung reference, not a generated clone of it.
    def speech():
        items=[]
        for code,phrase in SPEECH.items():
            dest=folder/("fala_"+code+".wav");clone(phrase,str(dest),str(ref),idioma=code)
            items.append(item(dest,"Fala "+code.upper(),phrase,language=code))
        return items
    attempt("fala",speech)
    tasks={}
    def variant(key,requested,language,voice,prompt,extra=""):
        tasks[key]=(requested,language,voice,prompt)
        if not cover:raise RuntimeError("Motor musical não habilitado.")
        if not lyrics:raise RuntimeError("Letra original não reconhecida neste trecho.")
        if not voice:raise RuntimeError("Selecione uma referência vocal alternativa autorizada.")
        if key in ("voz_a","voz_b") and digest(voice) in (digest(ref),digest(isolated),digest(original)):raise RuntimeError("Referência alternativa idêntica ao áudio de origem.")
        ref_hash=digest(voice)
        full_prompt=prompt+(" "+extra if extra else "")
        out=Path(cover(str(original),requested,language,str(voice),full_prompt,duration))
        suffix=out.suffix.lower()
        if suffix not in (".wav",".mp3",".flac",".ogg",".m4a",".aac",".opus"):raise ValueError("Formato de candidata não aceito.")
        dest=folder/(key+"_"+uuid.uuid4().hex+suffix)
        with tempfile.TemporaryDirectory(dir=folder,prefix=".candidata-") as tmp:
            pending=Path(tmp)/dest.name;shutil.copyfile(out,pending)
            evidence=item(pending,"Candidata ACE-Step",requested,language=language)
            if source_signal and evidence["pcm_sha256"]==source_signal["pcm_sha256"]:
                raise RuntimeError("PCM idêntico ao original; transformação não demonstrada.")
            if digest(voice)!=ref_hash:raise ValueError("Referência alterada durante geração.")
            os.replace(pending,dest)
        evidence["referencia_sha256"]=ref_hash
        evidence["idioma_geracao"]=language
        evidence["prompt_geracao"]=full_prompt
        try:
            if source_signal is None:raise ValueError("Original sem medidas disponíveis.")
            evidence["medidas"]=compare(source_signal,describe(read_pcm(ff,dest)))
        except Exception as e:evidence["medidas"]={"erro":str(e)[:200]}
        if source_signal and evidence["pcm_sha256"]==source_signal["pcm_sha256"]:
            raise RuntimeError("PCM idêntico ao original; transformação não demonstrada.")
        return [evidence]
    a=alternates[0] if len(alternates)>0 else None
    b=alternates[1] if len(alternates)>1 else None
    prompts={
        "voz_a":"different target singer, preserve the same melody, lyrics, tempo, phrasing and original instruments",
        "pt":"original singer identity, same melody, rhythm and arrangement, sing the translated lyrics in Brazilian Portuguese",
        "instrumentos":"same singer and original lyrics, same melody and rhythm, replace instrumentation with acoustic strings, marimba, upright bass and brushed percussion",
        "voz_b":"different target singer, exactly the same lyrics, melody and rhythm, alternate arrangement with synthesizer, electric piano, bass and percussion",
    }
    voices={"voz_a":a,"pt":isolated,"instrumentos":isolated,"voz_b":b}
    def generate_first(kind):
        requested,language=lyrics,lang
        if kind=="pt":
            if lang=="pt":raise RuntimeError("A música já está em português; tradução para português não é um teste de mudança de idioma.")
            if not lyrics:raise RuntimeError("Letra não reconhecida.")
            requested=translate([lyrics],lang,"pt")[0];language="pt"
            if not requested.strip():raise RuntimeError("Tradução vazia.")
        return variant(kind,requested,language,voices[kind],prompts[kind])
    for kind in ("voz_a","pt","instrumentos","voz_b"):
        attempt(kind,lambda k=kind:generate_first(k))
    # Backfill measurements on valid previous candidates without replacing audio.
    if source_signal:
        for key in ("voz_a","pt","instrumentos","voz_b"):
            for evidence in row["celulas"].get(key,{}).get("audios",[]):
                if "medidas" in evidence:continue
                try:evidence["medidas"]=compare(source_signal,describe(read_pcm(ff,folder/Path(evidence["arquivo"]).name)))
                except Exception as e:evidence["medidas"]={"erro":str(e)[:200]}
        save()
    stage("Matriz · triagem técnica de candidatas")
    def reevaluate():
        nonlocal row
        audit_row(root,row["id"],ff,deep=profunda is True)
        row=json.loads(manifest.read_text(encoding="utf-8"))
    reevaluate()
    if retentativas:
        for kind in ("voz_a","pt","instrumentos","voz_b"):
            while True:
                cell=row["celulas"].get(kind,{})
                history=cell.get("retentativas",[])
                if len(history)>=retentativas:break
                best=escolher(cell)
                hints=instrucoes(best) if best else []
                voice=voices[kind]
                if not hints or not voice or not Path(voice).is_file() or not cover:break
                if best.get("referencia_sha256")!=digest(voice) or not best.get("texto_pedido"):break
                # Legacy candidates had no explicit generation language. Recover it
                # from the task only when the reference and requested words match.
                language="pt" if kind=="pt" else lang
                if best.get("idioma_geracao",language)!=language:break
                best["idioma_geracao"]=language
                stage("Matriz · retentativa "+str(len(history)+1)+"/"+str(retentativas)+" · "+kind)
                event={"id":uuid.uuid4().hex,"estado":"iniciada","base":best["arquivo"],
                       "falhas":list(best["triagem"]["falhas"]),"instrucoes":hints}
                cell.setdefault("retentativas",[]).append(event);save()
                try:
                    items=variant(kind,best["texto_pedido"],language,voice,prompts[kind]," ".join(hints))
                except Exception as exc:
                    # A cooperative stop from the training callback must propagate.
                    from treino_local import Interrompido
                    if isinstance(exc,Interrompido):raise
                    event.update(estado="falhou",motivo=str(exc)[:300]);save()
                    break
                cell["audios"].extend(items)
                event.update(estado="gerada · não validada",arquivo=items[0]["arquivo"]);save()
                stage("Matriz · medindo nova candidata")
                reevaluate()
                cell=row["celulas"][kind]
                event=next(x for x in cell["retentativas"] if x["id"]==event["id"])
                event["estado"]="avaliada"
                event["preferida_tecnica"]=cell.get("preferida_tecnica")
                save()
    return row
