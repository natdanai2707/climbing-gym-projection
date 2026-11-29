# Append the extra fixture boxes (fixtures2.json from addlights2.py) to a walk hdyPack glb as two unbaked chunks.
# usage: python3 addfix_glb.py <in.glb> <out.glb>
import json,struct,sys,numpy as np
src,dst=sys.argv[1],sys.argv[2]
b=open(src,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+n]); buf=bytearray(b[20+n+8:])
p=j['extras']['hdyPack']; mats=p['mats']
K={'blk':'(0.025, 0.025, 0.025)|0.5|0|0|0','lit':'(1.0, 0.95, 0.875)|0.5|0|0|1'}
for k in K.values(): assert k in mats,k
F6=np.array([(0,1,3),(0,3,2),(4,6,7),(4,7,5),(0,4,5),(0,5,1),(2,3,7),(2,7,6),(0,2,6),(0,6,4),(1,5,7),(1,7,3)])
def pad():
    while len(buf)%4: buf.append(0)
for m in ('blk','lit'):
    V=[];F=[]
    for mm,(x0,x1,y0,y1,z0,z1) in json.load(open('/home/claude/work/fixtures2.json')):
        if mm!=m: continue
        o=len(V); V+=[(x,y,z) for x in (x0,x1) for y in (y0,y1) for z in (z0,z1)]; F+=(F6+o).tolist()
    v=np.array(V); f=np.array(F); mn=v.min(0); ex=np.maximum(v.max(0)-mn,1e-5); q=np.round((v-mn)/ex*65535).astype(np.uint16)
    pad(); e=dict(k=K[m],p=len(buf),n=len(v)); buf+=q.tobytes(); pad(); e['i']=len(buf); e['c']=int(f.size); e['b']=0
    buf+=f.astype(np.uint16).tobytes(); pad(); e['mn']=[round(float(x),5) for x in mn]; e['ex']=[float(x) for x in ex]; p['chunks'].append(e)
    print('FIXCHUNK',m,len(v),len(f))
j['buffers']=[{'byteLength':len(buf)}]; J=json.dumps(j,separators=(',',':')).encode()
while len(J)%4: J+=b' '
open(dst,'wb').write(struct.pack('<4sII',b'glTF',2,12+8+len(J)+8+len(buf))+struct.pack('<I4s',len(J),b'JSON')+J+struct.pack('<I4s',len(buf),b'BIN\x00')+bytes(buf))
