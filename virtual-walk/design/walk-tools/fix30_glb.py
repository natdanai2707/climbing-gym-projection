# usage: python3 fix30_glb.py <in.glb> <out.glb>   (hide removed triangles by making them degenerate, append riser boxes)
import json,struct,sys,numpy as np
from fix30 import *
b=open(sys.argv[1],'rb').read(); n=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+n]); buf=bytearray(b[20+n+8:])
p=j['extras']['hdyPack']; assert RED in p['mats']; rem=0
for ch in p['chunks']:
    if ch.get('t') is not None: continue
    mn=np.array(ch['mn']); ex=np.array(ch['ex'])
    if not any(mn[0]<B[1] and mn[0]+ex[0]>B[0] and mn[1]<B[3] and mn[1]+ex[1]>B[2] and mn[2]<B[5] and mn[2]+ex[2]>B[4] for B in REMOVE): continue
    v=mn+np.frombuffer(buf,np.uint16,ch['n']*3,ch['p']).reshape(-1,3)/65535.0*ex
    dt=np.uint32 if ch['b'] else np.uint16; f=np.frombuffer(buf,dt,ch['c'],ch['i']).reshape(-1,3).copy(); T=v[f]; lo=T.min(1); hi=T.max(1)
    m=np.zeros(len(f),bool)
    for B in REMOVE: m|=(lo[:,0]>B[0]-.02)&(hi[:,0]<B[1]+.02)&(lo[:,1]>B[2]-.02)&(hi[:,1]<B[3]+.02)&(lo[:,2]>B[4]-.02)&(hi[:,2]<B[5]+.02)&(lo[:,2]<0.99)
    if m.any():
        f[m]=f[m][:,:1]; buf[ch['i']:ch['i']+f.nbytes]=f.astype(dt).tobytes(); rem+=int(m.sum()); print('REMOVED',int(m.sum()),'tris in chunk',ch['k'][:40])
F6=np.array([(0,1,3),(0,3,2),(4,6,7),(4,7,5),(0,4,5),(0,5,1),(2,3,7),(2,7,6),(0,2,6),(0,6,4),(1,5,7),(1,7,3)]); V=[];F=[]
for x0,x1,y0,y1,z0,z1 in RISERS:
    o=len(V); V+=[(x,y,z) for x in (x0,x1) for y in (y0,y1) for z in (z0,z1)]; F+=(F6+o).tolist()
v=np.array(V); f=np.array(F); mn=v.min(0); ex=np.maximum(v.max(0)-mn,1e-5); q=np.round((v-mn)/ex*65535).astype(np.uint16)
def pad():
    while len(buf)%4: buf.append(0)
pad(); e=dict(k=RED,p=len(buf),n=len(v)); buf+=q.tobytes(); pad(); e['i']=len(buf); e['c']=int(f.size); e['b']=0; buf+=f.astype(np.uint16).tobytes(); pad()
e['mn']=[round(float(x),5) for x in mn]; e['ex']=[float(x) for x in ex]; p['chunks'].append(e)
j['buffers']=[{'byteLength':len(buf)}]; J=json.dumps(j,separators=(',',':')).encode()
while len(J)%4: J+=b' '
open(sys.argv[2],'wb').write(struct.pack('<4sII',b'glTF',2,12+8+len(J)+8+len(buf))+struct.pack('<I4s',len(J),b'JSON')+J+struct.pack('<I4s',len(buf),b'BIN\x00')+bytes(buf))
print('RISERS',len(RISERS),'removed total',rem)
