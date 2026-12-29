import h5py,numpy as np,csv,sys
f=h5py.File('banco_instrumentos/baixados/dl/yamnet.h5');d={}
f.visititems(lambda n,o:d.__setitem__(n,o[()]) if hasattr(o,'shape') else None)
g=lambda *t:next(v for k,v in d.items() if all(x in k for x in t))
o={}
def bn(l):
    b=g(l+'/bn','beta');m=g(l+'/bn','moving_mean');v=g(l+'/bn','moving_var');s=1/np.sqrt(v+1e-4);return s,b-m*s
s,b=bn('layer1/conv');o['c1']=g('layer1/conv/','kernel')*s if 0 else [v for k,v in d.items() if 'layer1/conv' in k and 'kernel' in k][0]*s;o['b1']=b
st={2:1,3:2,4:1,5:2,6:1,7:2,8:1,9:1,10:1,11:1,12:1,13:2,14:1}
for i in range(2,15):
    L='layer%d/'%i
    s,b=bn(L+'depthwise_conv');k=[v for n,v in d.items() if n.startswith(L) and 'depthwise_conv/' in n and 'kernel' in n][0];o['d%d'%i]=k[...,0]*s;o['e%d'%i]=b
    s,b=bn(L+'pointwise_conv');k=[v for n,v in d.items() if n.startswith(L) and 'pointwise_conv/' in n and 'kernel' in n][0];o['p%d'%i]=k[0,0]*s;o['b%d'%i]=b
    o['s%d'%i]=np.array(st[i])
o['w']=[v for n,v in d.items() if 'logits' in n and 'kernel' in n][0];o['b']=[v for n,v in d.items() if 'logits' in n and 'bias' in n][0]
print({k:np.shape(v) for k,v in list(o.items())[:6]},[n for n in d][:4])
np.savez_compressed('programa/ouvido/yamnet-f16.npz',**{k:(np.asarray(v,'f2') if k[0]!='s' else v) for k,v in o.items()})
