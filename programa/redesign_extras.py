"""ORFEU laboratory only: temporary native projects, neutral acoustic fixtures, cue clock."""
import importlib.util
import os
import json
from pathlib import Path
import shutil
import subprocess
import numpy as np
import soundfile as sf

def projects(root):
 path=Path(__file__).with_name('projetos.py')
 spec=importlib.util.spec_from_file_location('orfeu_lab_native_projetos',path)
 mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
 mod.PROJ=str(root/'projetos.json')
 return mod

def fixture(name):
 rate=48000
 if name not in ('pulso80','pulso120','sustentado','silencio'):raise ValueError()
 t=np.arange(6*rate,dtype=np.float64)/rate
 carrier=np.sin(2*np.pi*(220 if name=='pulso80' else 540)*t)
 if name=='silencio':x=np.zeros_like(t)
 elif name=='sustentado':x=carrier*.025
 else:
  gap=60/int(name[5:]);phase=np.mod(t,gap)
  x=carrier*np.maximum(0,1-phase/.075)*.045
 return x,rate

def describe(x,rate):
 if rate not in (16000,48000) or not 4*rate<=x.size<=60*rate or x.ndim!=1 or not np.isfinite(x).all() or np.max(np.abs(x))>1:raise ValueError()
 rms=float(np.sqrt(np.mean(x*x)))
 frame=rate//10
 windows=x[:x.size//frame*frame].reshape(-1,frame)
 e=np.mean(np.abs(np.fft.rfft(windows*np.hanning(frame)))**2,axis=0)
 f=np.fft.rfftfreq(frame,1/rate)
 edges=(0,250,1000,4000,rate/2+1);tot=float(np.sum(e))
 bands=[float(e[(f>=a)&(f<b)].sum()/tot) for a,b in zip(edges,edges[1:])] if tot>1e-9 else None
 centroid=float(np.sum(e*f)/tot) if bands is not None else None
 q=rate//100
 env=np.sqrt(np.mean(x[:x.size//q*q].reshape(-1,q)**2,axis=1))
 floor=float(np.percentile(env,35));top=float(np.max(env))
 threshold=floor+.40*(top-floor)
 on=np.flatnonzero(np.diff(np.r_[False,env>=threshold].astype(int))==1)
 intervals=np.diff(on)*.01
 beat,consistency=None,None
 if top-floor>.001 and len(intervals)>=5:
  med=float(np.median(intervals))
  consistency=float(np.mean(np.abs(intervals-med)<=.025))
  if .30<=med<=1.0 and consistency>=.85:beat=round(60/med,1)
 return {'bpm':beat,'fracao_intervalos_regulares':consistency,'rms':rms,'centroide_hz':centroid,
         'fracao_bandas':bands,'silencio':rms<.0001,'natureza':'descritor acústico sem identidade, não calibração de confiança'}

def similar(name):
 x,s=fixture(name);a=describe(x,s)
 candidates=[]
 for k in ('pulso80','pulso120','sustentado','silencio'):
  if k==name:continue
  y,r=fixture(k);b=describe(y,r)
  if a['fracao_bandas'] is None or b['fracao_bandas'] is None:continue
  spatial=sum(abs(i-j) for i,j in zip(a['fracao_bandas'],b['fracao_bandas']))/2
  # Unknown tempo is left unknown; distance here is spectral only.
  candidates.append({'fixture':k,'distancia_bandas':round(spatial,5),'bpm':b['bpm']})
 return {'descritores':a,'vizinhos_acusticos':sorted(candidates,key=lambda v:v['distancia_bandas'])}

def video(ff,src,out):
 probe=shutil.which('ffprobe')
 if not ff or not probe:raise ValueError('FFmpeg e ffprobe são necessários.')
 t=np.arange(4*48000,dtype=float)/48000
 signal=.025*np.sin(2*np.pi*220*t)*np.sin(np.pi*t/4)**2
 sf.write(src,signal,48000)
 # Authored fixture labels and frame bounds; no interpolation of user text.
 # Windows FFmpeg may lack Fontconfig; use an installed font only inside the
 # existing temporary fixture directory, never bundle/redistribute the font.
 fontarg=""
 if os.name=="nt":
  font=Path(os.environ.get("WINDIR",r"C:\Windows"))/"Fonts"/"arial.ttf"
  if not font.is_file():raise ValueError("Fonte Windows local nao disponivel.")
  shutil.copyfile(font,Path(src).parent/"orfeu_fixture_font.ttf")
  fontarg=":fontfile=orfeu_fixture_font.ttf"
 chain=("[1:v]drawgrid=width=40:height=40:thickness=1:color=0x213c57,"
        f"format=yuv420p,drawtext=text='Abertura'{fontarg}:fontcolor=white:fontsize=25:x=30:y=24:enable='between(n,0,49)',"
        f"drawtext=text='Final'{fontarg}:fontcolor=white:fontsize=25:x=30:y=24:enable='between(n,50,99)'[v]")
 subprocess.run([ff,'-nostdin','-v','error','-i',str(src),'-f','lavfi','-i','color=c=0x102439:s=640x240:r=25:d=4','-filter_complex',chain,'-map','[v]','-map','0:a:0',
                 '-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac','-t','4','-movflags','faststart',str(out)],
                capture_output=True,timeout=22,check=True,cwd=Path(src).parent)
 raw=subprocess.run([probe,'-v','error','-count_frames','-show_streams','-of','json',str(out)],capture_output=True,timeout=6,check=True)
 tracks=json.loads(raw.stdout)['streams']
 v=next(x for x in tracks if x['codec_type']=='video')
 a=next(x for x in tracks if x['codec_type']=='audio')
 if v['codec_name']!='h264' or a['codec_name']!='aac' or int(v['nb_read_frames'])!=100 or abs(float(v['start_time'])-float(a['start_time']))>.024:raise ValueError()
 # Verify rendered cue boundaries on pixels, not just encoded start timestamps.
 filters=r"select=eq(n\,0)+eq(n\,49)+eq(n\,50)+eq(n\,99),crop=180:60:15:4,format=gray"
 check=subprocess.run([ff,'-nostdin','-v','error','-i',str(out),'-an','-vf',filters,
                       '-c:v','rawvideo','-threads','1','-fps_mode','passthrough','-f','rawvideo','pipe:1'],
                      capture_output=True,timeout=16,check=True)
 frames=np.frombuffer(check.stdout,dtype=np.uint8).reshape(-1,60,180)>190
 if len(frames)!=4:raise ValueError()
 within=max(int(np.count_nonzero(frames[0]^frames[1])),int(np.count_nonzero(frames[2]^frames[3])))
 across=int(np.count_nonzero(frames[1]^frames[2]))
 if across<100 or within>across*.35:raise ValueError()
 return {'verificacao_visual_frames':[0,49,50,99],'mudanca_pixels_legenda':across,'frames':100,'fps':25,'inicio_video_s':float(v['start_time']),'inicio_audio_s':float(a['start_time']),
         'legendas_fixadas':[{'texto':'Abertura','frame_inicio':0,'frame_fim_exclusivo':50},{'texto':'Final','frame_inicio':50,'frame_fim_exclusivo':100}],
         'transcricao_automatica':False}
