"""Bounded full-source decode and streaming assembly for local authorized analysis.
No music or voice generation. Tests may use artificial non-musical fixtures.
"""
import math, os, shutil, subprocess, time
from pathlib import Path
import numpy as np
import soundfile as sf
from qualidade_sonora import video_input_options
from separation_external_adapter import sha

RATE=44100
CHANNELS=2
BYTES_PER_FRAME=8
MAX_DURATION_S=600
MAX_FRAMES=RATE*MAX_DURATION_S
WINDOW=198450
OVERLAP=11025
STRIDE=WINDOW-OVERLAP
DURATION_TOLERANCE_S=.6
DISK_FLOOR=1024**3
# FS fuse sits beyond legitimate maximum. Any exceeded frame limit is a failure,
# never a successful subset. No FFmpeg -t or output-duration truncation.
FUSE_BYTES=(MAX_FRAMES+RATE)*BYTES_PER_FRAME+65536
JOB_TIMEOUT_S=7200
DECODE_TIMEOUT_S=600

def expected_duration(technical):
    d=technical.get('duration')
    if isinstance(d,bool) or not isinstance(d,(int,float)) or not math.isfinite(d) or d<=0:
        raise ValueError('Duracao tecnica integral nao comprovada; original preservado.')
    if d>MAX_DURATION_S:
        raise ValueError(f'Duracao superior ao limite integral local de {MAX_DURATION_S} s; original preservado.')
    return float(d)

def reserve_space(root, jobs, duration):
    raw=math.ceil(min(MAX_DURATION_S,duration+DURATION_TOLERANCE_S)*RATE)*BYTES_PER_FRAME
    root,jobs=Path(root).resolve(),Path(jobs).resolve()
    # Work: decoded + overlapping input chunks + six estimates, plus margin.
    # Worker: six estimates per overlapping window, plus margin.
    req_work=10*raw; req_worker=8*raw
    if os.path.splitdrive(str(root))[0].casefold()==os.path.splitdrive(str(jobs))[0].casefold():
        if shutil.disk_usage(root).free < req_work+req_worker+DISK_FLOOR:
            raise OSError('Espaco insuficiente para analise integral e recibos; original preservado.')
    else:
        if shutil.disk_usage(root).free < req_work+DISK_FLOOR or shutil.disk_usage(jobs).free < req_worker+DISK_FLOOR:
            raise OSError('Espaco insuficiente em um dos volumes de trabalho; original preservado.')
    return {'expected_pcm_bytes':raw,'work_budget_bytes':req_work,'worker_budget_bytes':req_worker,'disk_floor_bytes':DISK_FLOOR}

def check_disk(root,jobs):
    if min(shutil.disk_usage(root).free,shutil.disk_usage(jobs).free)<DISK_FLOOR:
        raise OSError('Reserva minima de disco atingida; original preservado.')

def decode_full(ff,path,dst,duration,check,progress=lambda *_:None):
    duration=expected_duration({'duration':duration})
    path,dst=Path(path),Path(dst)
    if dst.exists() or dst.is_symlink():
        raise ValueError('Conversao anterior preservada; sem sobrescrita.')
    cmd=[ff,'-nostdin','-hide_banner','-loglevel','error','-xerror','-threads','1',
         *video_input_options(path),'-i',str(path),'-map','0:a:0','-vn','-sn','-dn',
         '-ac',str(CHANNELS),'-ar',str(RATE),'-c:a','pcm_f32le','-fs',str(FUSE_BYTES),'-n',str(dst)]
    t=time.monotonic()
    check()
    log_path=dst.with_name('decode-full.stderr')
    with log_path.open('xb') as log:
        proc=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=log,
                              creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        try:
            import psutil
            pp=psutil.Process(proc.pid)
            if hasattr(pp,'cpu_affinity'):
                pp.cpu_affinity(pp.cpu_affinity()[:1])
            if os.name=='nt':
                pp.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
        except (OSError,ValueError,AttributeError,psutil.Error):
            pass
        try:
            while proc.poll() is None:
                if time.monotonic()-t>DECODE_TIMEOUT_S:
                    raise TimeoutError('Tempo de conversao integral excedido; original preservado.')
                check()
                sz=dst.stat().st_size if dst.is_file() else 0
                if sz>=FUSE_BYTES:
                    raise ValueError('Conversao ultrapassou o limite de seguranca; nao concluida.')
                progress(sz,math.ceil(duration*RATE)*BYTES_PER_FRAME)
                time.sleep(.25)
            if proc.returncode!=0 or not dst.is_file():
                raise ValueError('Conversao integral local nao concluida.')
            check()
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
    info=sf.info(dst)
    if not (0<info.frames<=MAX_FRAMES and info.channels==CHANNELS and info.samplerate==RATE and info.subtype=='FLOAT'):
        raise ValueError('Conversao fora do limite integral/formato; original preservado.')
    if dst.stat().st_size>=FUSE_BYTES or abs(duration-info.duration)>DURATION_TOLERANCE_S:
        raise ValueError('Duracao integral convertida divergente; nenhum resultado parcial aprovado.')
    progress(info.frames*BYTES_PER_FRAME,info.frames*BYTES_PER_FRAME)
    return info

def segment_plan(frames):
    if type(frames) is not int or not 0<frames<=MAX_FRAMES:
        raise ValueError('Quantidade de amostras fora do limite integral.')
    starts=[0]
    while starts[-1]+WINDOW<frames:starts.append(starts[-1]+STRIDE)
    plan=[{'start':s,'frames':min(WINDOW,frames-s)} for s in starts]
    coverage(plan,frames)
    return plan

def coverage(plan,frames):
    if not plan or plan[0]['start']!=0 or not 0<frames<=MAX_FRAMES:
        raise ValueError('Inicio da cobertura invalido.')
    previous_end=0;sum_frames=0
    for i,ch in enumerate(plan):
        start,n=ch['start'],ch['frames']
        if type(start) is not int or type(n) is not int or not 0<n<=WINDOW or start+n>frames:
            raise ValueError('Segmento fora dos limites.')
        if i and (start!=previous_end-OVERLAP or n<=OVERLAP):
            raise ValueError('Lacuna/sobreposicao invalida.')
        if i<len(plan)-1 and n!=WINDOW:
            raise ValueError('Janela intermediaria incompleta.')
        previous_end=start+n;sum_frames+=n
    if previous_end!=frames or sum_frames-(len(plan)-1)*OVERLAP!=frames:
        raise ValueError('Cobertura integral incompleta.')
    return {'sample_rate':RATE,'channels':CHANNELS,'decoded_frames':frames,'covered_frames':frames,
            'segment_frames_including_overlap':sum_frames,'segments':len(plan),
            'overlap_frames':OVERLAP,'first_frame':0,'last_frame_exclusive':previous_end,
            'full_coverage':True,'window_frames':WINDOW}

def write_segments(decoded,work,check,on_segment):
    info=sf.info(decoded)
    if info.channels!=CHANNELS or info.samplerate!=RATE or info.subtype!='FLOAT':
        raise ValueError('Formato de conversao invalido.')
    plan=segment_plan(info.frames);rows=[]
    with sf.SoundFile(decoded) as f:
        for i,ch in enumerate(plan):
            check();f.seek(ch['start']);x=f.read(ch['frames'],dtype='float32',always_2d=True)
            if x.shape!=(ch['frames'],CHANNELS) or not np.isfinite(x).all():
                raise ValueError('Amostras de segmento invalidas.')
            path=Path(work)/f'chunk-{i:04d}.wav'
            if path.exists():raise ValueError('Segmento anterior preservado.')
            sf.write(path,x,RATE,subtype='FLOAT')
            ci=sf.info(path)
            if ci.frames!=ch['frames'] or ci.channels!=CHANNELS or ci.samplerate!=RATE:
                raise ValueError('Segmento persistido divergente.')
            row={**ch,'sha256':sha(path),'path':str(path)}
            rows.append(row);on_segment(row,len(rows),len(plan))
    return rows,coverage(rows,info.frames)

def assemble_stream(chunks,frames,label,dst,check):
    """Stream actual engine estimates, with exact overlap-add and bounded RAM."""
    cov=coverage(chunks,frames);dst=Path(dst)
    if dst.exists():raise ValueError('Estimativa anterior preservada.')
    tail=None;emitted=0;energy=[]
    ramp=np.linspace(0,1,OVERLAP,dtype=np.float32)[:,None]
    with sf.SoundFile(dst,'w',samplerate=RATE,channels=CHANNELS,subtype='FLOAT',format='WAV') as writer:
        def emit(x):
            nonlocal emitted
            if not len(x):return
            if not np.isfinite(x).all():raise ValueError('Estimativa nao finita.')
            writer.write(x);emitted+=len(x)
            energy.append(float(np.square(x.astype(np.float64)).sum()))
        for i,ch in enumerate(chunks):
            check()
            f=Path(ch['result_dir'])/(label+'.wav')
            if sha(f)!=ch['files'][f.name]:raise ValueError('SHA de estimativa divergente.')
            with sf.SoundFile(f) as rd:
                if rd.samplerate!=RATE or rd.channels!=CHANNELS or rd.frames!=ch['frames']:
                    raise ValueError('Formato de estimativa divergente.')
                x=rd.read(ch['frames'],dtype='float32',always_2d=True)
            if x.shape!=(ch['frames'],CHANNELS) or not np.isfinite(x).all():
                raise ValueError('Amostras de estimativa divergentes.')
            if i:
                if tail is None or len(tail)!=OVERLAP:raise ValueError('Sobreposicao ausente.')
                emit(tail*(1-ramp)+x[:OVERLAP]*ramp)
                x=x[OVERLAP:]
            if i<len(chunks)-1:
                emit(x[:-OVERLAP]);tail=x[-OVERLAP:].copy()
            else:emit(x)
    info=sf.info(dst)
    if emitted!=frames or info.frames!=frames or info.channels!=CHANNELS or info.samplerate!=RATE:
        raise ValueError('Estimativa integral incompleta.')
    rms=math.sqrt(math.fsum(energy)/(frames*CHANNELS))
    if not math.isfinite(rms):raise ValueError('Metrica invalida.')
    return rms,{**cov,'written_frames':emitted}
