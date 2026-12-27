# -*- coding: utf-8 -*-
"""
video_letra.py - VIDEO COM A LETRA sincronizada (16/11/2026, V9).

Capa da musica no fundo + a linha que esta sendo cantada em destaque + a
proxima linha menor embaixo. Sem modelo: o Orfeu acha os trechos em que ha voz
(energia na faixa de voz do componente harmonico) e distribui as linhas da letra
nesses trechos pelo numero de silabas de cada linha.
"""
import os
import re
import tempfile
import subprocess


def _silabas(linha):
    return max(1, len(re.findall(r"[aeiouáéíóúâêôãõày]+", linha.lower())))


def linhas_da_letra(letra):
    out = []
    for l in (letra or "").splitlines():
        l = l.strip()
        if l and not (l.startswith("[") and l.endswith("]")):
            out.append(re.sub(r"\[[^\]]*\]", "", l).strip())
    return [l for l in out if l]


def trechos_com_voz(cam, min_dur=0.6):
    """[(ini, fim)] em segundos onde parece haver voz cantando."""
    import numpy as np
    import librosa
    import scipy.signal as ss
    y, sr = librosa.load(cam, sr=16000, mono=True)
    harm, _ = librosa.effects.hpss(y)
    sos = ss.butter(4, [250, 3500], btype="band", fs=sr, output="sos")
    v = ss.sosfilt(sos, harm)
    hop = 320
    e = librosa.feature.rms(y=v, frame_length=1024, hop_length=hop)[0]
    e = ss.medfilt(e, 15)
    limiar = np.percentile(e, 45)
    ativo = e > limiar
    trechos, ini = [], None
    for i, a in enumerate(ativo):
        t = i * hop / sr
        if a and ini is None:
            ini = t
        elif not a and ini is not None:
            if t - ini >= min_dur:
                trechos.append([ini, t])
            ini = None
    if ini is not None:
        trechos.append([ini, len(y) / sr])
    # junta buracos curtos (respiracao)
    juntos = []
    for a, b in trechos:
        if juntos and a - juntos[-1][1] < 0.5:
            juntos[-1][1] = b
        else:
            juntos.append([a, b])
    return juntos, len(y) / sr


def sincronizar_por_silabas(letra, cam):
    """02/12/2026: separa a VOZ (sem instrumentos) e acha os NÚCLEOS DE SÍLABA (picos de energia da voz que têm tom,
    o mesmo passo 1 do 4º pilar, conta própria). A linha i começa no núcleo que corresponde à fração de sílabas já
    cantadas antes dela. Antes a energia vinha da música inteira e o instrumento empurrava a letra para fora do tempo."""
    import numpy as np
    import librosa
    import analise_musica as AN
    import pilar4_ouvir as P4
    linhas = linhas_da_letra(letra)
    if not linhas:
        return []
    faixas, sr = AN._separar(cam)
    voz = librosa.resample(faixas["vocals"], orig_sr=sr, target_sr=P4.SR).astype(np.float32)
    nuc = list(P4.nucleos(voz))
    dur = len(voz) / P4.SR
    if len(nuc) < len(linhas):
        return None
    pesos = [_silabas(l) for l in linhas]
    tot = float(sum(pesos))
    out, acc = [], 0
    n = len(nuc)
    for i, (l, p) in enumerate(zip(linhas, pesos)):
        a = min(n - 1, int(round(acc / tot * n)))
        b = min(n - 1, max(a, int(round((acc + p) / tot * n)) - 1))
        ini = max(0.0, nuc[a] - 0.15)
        fim = nuc[b] + 0.35
        out.append([ini, fim, l])
        acc += p
    for i in range(len(out) - 1):                   # a linha fica na tela até a próxima começar (sem buraco curto)
        if out[i + 1][0] - out[i][1] < 1.0:
            out[i][1] = out[i + 1][0]
    out[-1][1] = min(dur, max(out[-1][1], out[-1][0] + 1.0))
    return [tuple(x) for x in out]


def sincronizar(letra, cam):
    """Distribui as linhas pelo tempo cantado. Devolve [(ini, fim, linha)].
    02/12: primeiro tenta pelas sílabas da voz separada; se não der, usa o jeito antigo (energia da música inteira)."""
    try:
        r = sincronizar_por_silabas(letra, cam)
        if r:
            return r
    except Exception as e:
        print("sincronia por sílabas falhou, uso a antiga:", repr(e)[:120])
    return sincronizar_antigo(letra, cam)


def sincronizar_antigo(letra, cam):
    """Distribui as linhas pelo tempo cantado. Devolve [(ini, fim, linha)]."""
    linhas = linhas_da_letra(letra)
    if not linhas:
        return []
    trechos, dur = trechos_com_voz(cam)
    if not trechos:
        trechos = [[0.0, dur]]
    total = sum(b - a for a, b in trechos)
    pesos = [_silabas(l) for l in linhas]
    soma = float(sum(pesos))
    # mapa: tempo "cantado" acumulado -> tempo real
    def real(tc):
        acc = 0.0
        for a, b in trechos:
            if tc <= acc + (b - a):
                return a + (tc - acc)
            acc += b - a
        return trechos[-1][1]
    out, tc = [], 0.0
    for l, p in zip(linhas, pesos):
        d = total * p / soma
        out.append((real(tc), real(tc + d), l))
        tc += d
    return out


def _quadro(capa, linha, proxima, W, H, destino):
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    if capa and os.path.exists(capa):
        fundo = Image.open(capa).convert("RGB")
        lado = max(W, H)
        fundo = fundo.resize((lado, lado)).crop(((lado - W) // 2, (lado - H) // 2, (lado - W) // 2 + W, (lado - H) // 2 + H))
        fundo = fundo.filter(ImageFilter.GaussianBlur(6))
    else:
        fundo = Image.new("RGB", (W, H), (14, 11, 20))
    d = ImageDraw.Draw(fundo, "RGBA")
    d.rectangle([0, 0, W, H], fill=(0, 0, 0, 90))
    if capa and os.path.exists(capa):
        mini = Image.open(capa).convert("RGB").resize((int(H * 0.42), int(H * 0.42)))
        fundo.paste(mini, ((W - mini.width) // 2, int(H * 0.08)))
    fp = next((p for p in ("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf") if os.path.exists(p)), None)
    def fonte(t):
        try:
            return ImageFont.truetype(fp, t) if fp else ImageFont.load_default()
        except Exception:
            return ImageFont.load_default()
    def escreve(txt, y, tam, cor):
        if not txt:
            return
        f = fonte(tam)
        while d.textlength(txt, font=f) > W * 0.92 and tam > 14:
            tam -= 2
            f = fonte(tam)
        x = (W - d.textlength(txt, font=f)) / 2
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            d.text((x + dx, y + dy), txt, font=f, fill=(0, 0, 0, 200))
        d.text((x, y), txt, font=f, fill=cor)
    escreve(linha, int(H * 0.62), int(H * 0.065), (255, 255, 255, 255))
    escreve(proxima, int(H * 0.75), int(H * 0.04), (220, 220, 220, 170))
    fundo.save(destino)


def gerar(cam_audio, letra, destino, capa=None, formato="16:9", log=print):
    import motor_voz as MV
    W, H = {"16:9": (1280, 720), "9:16": (720, 1280), "1:1": (1080, 1080)}.get(formato, (1280, 720))
    sinc = sincronizar(letra, cam_audio)
    tmp = tempfile.mkdtemp(prefix="orfeu_vletra_")
    partes, t = [], 0.0
    import soundfile as sf
    dur_total = sf.info(cam_audio).duration if cam_audio.lower().endswith(".wav") else None
    if dur_total is None:
        import librosa
        dur_total = librosa.get_duration(path=cam_audio)
    eventos = [(0.0, "", sinc[0][2] if sinc else "")]
    for i, (a, b, l) in enumerate(sinc):
        prox = sinc[i + 1][2] if i + 1 < len(sinc) else ""
        eventos.append((a, l, prox))
        eventos.append((b, "", prox))
    eventos.sort(key=lambda e: e[0])
    lista = os.path.join(tmp, "lista.txt")
    with open(lista, "w", encoding="utf-8") as f:
        for i, (ini, l, prox) in enumerate(eventos):
            fim = eventos[i + 1][0] if i + 1 < len(eventos) else dur_total
            if fim - ini <= 0.01:
                continue
            q = os.path.join(tmp, "q%04d.png" % i)
            _quadro(capa, l, prox, W, H, q)
            f.write("file '{}'\nduration {:.3f}\n".format(q.replace("\\", "/"), fim - ini))
        f.write("file '{}'\n".format(q.replace("\\", "/")))
    ff = MV._ffmpeg()
    r = subprocess.run([ff, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lista, "-i", cam_audio,
                        "-vf", "fps=25,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                        "-c:a", "aac", "-b:a", "192k", "-shortest", destino], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("video com letra falhou: " + (r.stderr or "")[-300:])
    return destino, sinc


# R40: explicit user-provided cue times. No recognition, transcription or music generation.
def validar_manual(cam_audio,cues,formato,resolucao,fps,fundo,cor,sem_audio):
    import math
    import soundfile as sf
    from motor_video import CORES
    if formato not in ('16:9','9:16','1:1') or resolucao not in (720,1080) or fps not in (25,30) or fundo not in ('preto','chroma') or cor not in CORES or type(sem_audio) is not bool:raise ValueError('Opções de exportação inválidas.')
    try:dur=float(sf.info(cam_audio).duration)
    except Exception:
        import librosa
        dur=float(librosa.get_duration(path=cam_audio))
    if not math.isfinite(dur) or dur<=0 or dur>600:raise ValueError('Duração deve estar entre 0 e 600 s.')
    if not isinstance(cues,list) or not 1<=len(cues)<=100:raise ValueError('Informe de 1 a 100 marcações manuais.')
    total=math.floor(dur*fps);out=[];last=0
    for x in cues:
        if not isinstance(x,dict) or set(x)!={'inicio','fim','texto'} or isinstance(x['inicio'],bool) or isinstance(x['fim'],bool):raise ValueError('Marcação inválida.')
        a,b=float(x['inicio']),float(x['fim']);text=x['texto']
        if not math.isfinite(a) or not math.isfinite(b) or a<0 or b<=a or b>dur+.001 or not isinstance(text,str) or not text.strip() or len(text)>240:raise ValueError('Tempo ou texto fora dos limites.')
        aa,bb=round(a*fps),min(total,round(b*fps))
        if aa<last or bb<=aa or bb>total:raise ValueError('Marcações devem ser ordenadas, sem sobreposição e ter pelo menos um quadro.')
        out.append((aa,bb,text.strip()));last=bb
    if total<1:raise ValueError('Áudio curto demais.')
    return {'cues':out,'frames':total,'duration':total/fps,'format':formato,'resolution':resolucao,'fps':fps,'background':fundo,'color':cor,'silent':sem_audio}
def gerar_manual(cam_audio,plano,destino,progress=None):
    from pathlib import Path
    from PIL import Image,ImageDraw,ImageFont
    import motor_voz as MV
    from motor_video import CORES
    from qualidade_diagnostico import identidade
    W,H={'16:9':(int(plano['resolution']*16/9)//2*2,plano['resolution']),'9:16':(plano['resolution'],int(plano['resolution']*16/9)//2*2),'1:1':(plano['resolution'],plano['resolution'])}[plano['format']]
    import hashlib
    def sha(path):
        h=hashlib.sha256()
        with open(path,'rb') as f:
            for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
        return h.hexdigest()
    fps=plano['fps'];source=identidade(cam_audio);source_sha=sha(cam_audio);bg=(0,255,0) if plano['background']=='chroma' else (0,0,0);rgb=tuple(bytes.fromhex(CORES[plano['color']][2:])); fontpath=next((p for p in ('C:/Windows/Fonts/seguisb.ttf','C:/Windows/Fonts/arialbd.ttf','C:/Windows/Fonts/arial.ttf') if os.path.isfile(p)),None)
    def draw_frame(path,active,next_line):
        im=Image.new('RGB',(W,H),bg);d=ImageDraw.Draw(im)
        for txt,y,size,color in ((active,int(H*.40),int(H*.08),rgb),(next_line,int(H*.57),int(H*.055),(255,255,255))):
            if not txt:continue
            f=ImageFont.truetype(fontpath,max(12,size)) if fontpath else ImageFont.load_default()
            while d.textlength(txt,font=f)>W*.94 and size>12:
                size-=2;f=ImageFont.truetype(fontpath,size) if fontpath else ImageFont.load_default()
                if not fontpath:break
            d.text((W/2,y),txt,font=f,fill=color,anchor='mt',stroke_width=1,stroke_fill=(0,0,0))
        im.save(path)
    segments=[];last=0;cues=plano['cues']
    for i,(a,b,text) in enumerate(cues):
        if a>last:segments.append((a-last,'',text))
        segments.append((b-a,text,cues[i+1][2] if i+1<len(cues) else ''));last=b
    if last<plano['frames']:segments.append((plano['frames']-last,'',''))
    with tempfile.TemporaryDirectory(prefix='orfeu-manual-',dir=str(Path(destino).parent)) as tmp:
        root=Path(tmp);entries=[]
        for i,(frames,a,b) in enumerate(segments):
            img=root/('q%04d.png'%i);draw_frame(img,a,b);entries.append((img,frames))
        cmd=[MV._ffmpeg(),'-nostdin','-y','-v','error','-f','image2pipe','-framerate',str(fps),'-vcodec','png','-i','pipe:0']
        if not plano['silent']:cmd+=['-protocol_whitelist','file,pipe','-i',str(cam_audio),'-map','0:v:0','-map','1:a:0','-c:a','aac','-b:a','192k']
        else:cmd+=['-map','0:v:0','-an']
        cmd+=['-vf','format=yuv420p','-frames:v',str(plano['frames']),'-t',str(plano['duration']),'-c:v','libx264','-threads','2','-preset','veryfast','-crf','23','-movflags','+faststart',str(destino)]
        with (root/'ffmpeg.log').open('wb') as log:
            p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            try:
                submitted=0
                for img,frames in entries:
                    data=img.read_bytes()
                    for _ in range(frames):
                        p.stdin.write(data);submitted+=1
                        if progress and submitted%max(fps,plano['frames']//100)==0:progress(5+int(85*submitted/plano['frames']), 'Quadros enviados ao codificador: %d/%d'%(submitted,plano['frames']))
                p.stdin.close();rc=p.wait(timeout=900)
            except BaseException:
                if p.poll() is None:p.terminate();p.wait(timeout=15)
                raise
        if rc or not Path(destino).is_file():raise RuntimeError('Falha ao exportar MP4 manual: '+(root/'ffmpeg.log').read_text(encoding='utf8',errors='replace')[-300:])
    if identidade(cam_audio)!=source or sha(cam_audio)!=source_sha:raise RuntimeError('Fonte alterada durante exportação.')
    return {'frames':plano['frames'],'fps':fps,'duration':plano['duration'],'width':W,'height':H,'silent':plano['silent'],'source_preserved':True,'source_sha256':source_sha,'output_sha256':sha(destino),'cue_method':'user_manual_frames','cue_count':len(cues),'font':Path(fontpath).name if fontpath else 'default'}
