import pickle,sys,io,zipfile,struct,numpy as np,collections
# leitor restrito do arquivo .pt: só tensores, sem executar nada de fora
src,dst=sys.argv[1:]
raw=open(src,'rb').read(4); f=open(src,'rb')
T={'FloatStorage':'<f4','LongStorage':'<i8','IntStorage':'<i4','DoubleStorage':'<f8'}
class St:
    def __init__(s,t): s.t=t
def rebuild(st,off,size,stride,*a): return ('T',st,off,size,stride)
def cls(m,n):
    if n in T: return St(n)
    if n in('_rebuild_tensor_v2','_rebuild_tensor'): return rebuild
    if n=='_rebuild_parameter': return lambda d,*a:d
    if (m,n)==('collections','OrderedDict'): return collections.OrderedDict
    raise pickle.UnpicklingError(m+'.'+n)
sto={}
class U(pickle.Unpickler):
    find_class=lambda s,m,n: cls(m,n)
    def persistent_load(s,p):
        k=p[2]; sto.setdefault(k,[p[1].t,None]); return k
if raw[:2]==b'PK':
    z=zipfile.ZipFile(f); b=[n for n in z.namelist() if n.endswith('data.pkl')][0]
    o=U(io.BytesIO(z.read(b))).load()
    for k in sto: sto[k][1]=np.frombuffer(z.read(b.replace('data.pkl','data/'+k)),T[sto[k][0]])
else:
    for _ in range(3): U(f).load()
    o=U(f).load(); keys=U(f).load()
    for k in keys:
        n=struct.unpack('<q',f.read(8))[0]; d=np.dtype(T[sto[k][0]]); sto[k][1]=np.frombuffer(f.read(n*d.itemsize),d)
def num(t):
    _,k,off,size,stride=t; a=sto[k][1]
    return np.lib.stride_tricks.as_strided(a[off:],size,[s*a.itemsize for s in stride]).copy()
m=o['model_state']; print({k:num(v).shape for k,v in m.items()})
np.savez_compressed(dst,**{k.replace('.','_'):num(v).astype('f2') for k,v in m.items() if k.startswith(('lstm','linear'))})
