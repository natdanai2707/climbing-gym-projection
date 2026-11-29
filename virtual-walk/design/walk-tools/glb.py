import json,struct,numpy as np
def load(path):
    b=open(path,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+n]); buf=b[20+n+8:]
    p=j['extras']['hdyPack']; out=[]
    for ch in p['chunks']:
        q=np.frombuffer(buf,np.uint16,ch['n']*3,ch['p']).reshape(-1,3).astype(np.float64)
        v=np.array(ch['mn'])+q/65535*np.array(ch['ex'])
        f=np.frombuffer(buf,np.uint32 if ch['b'] else np.uint16,ch['c'],ch['i']).astype(np.int64).reshape(-1,3)
        inst=np.frombuffer(buf,np.float32,ch['tn']*3,ch['t']).reshape(-1,3).astype(np.float64) if ch.get('t') is not None else None
        out.append(dict(k=ch['k'],v=v,f=f,inst=inst))
    return j,p['mats'],out
