# app.js + index.html for mz19: Neutral tone mapping, day-mode AmbientLight 1.0, cache-bust
import sys,re
src,dst,V=sys.argv[1],sys.argv[2],sys.argv[3]
s=open(src+'/app.js').read()
def rep(a,b,n=1):
    global s
    assert s.count(a)==n,(a,s.count(a)); s=s.replace(a,b)
rep('he.toneMapping=xr;','he.toneMapping=Pc;')
rep('(()=>{const L=window.__LM;if(!L)return;','(()=>{const L=window.__LM;if(!L)return;const AL=new t.AmbientLight(16777215,1);AL.visible=!1;s.add(AL);')
rep('__lmSwap=q=>{for(const e of L)e.m.material=q?e.b:e.o}','__lmSwap=q=>{AL.visible=!!q;for(const e of L)e.m.material=q?e.b:e.o}')
rep('lightMapIntensity:7.368','lightMapIntensity:7.228'); rep('geo.glb?v=lm1','geo.glb?v='+V); rep('.jpg?v=1")','.jpg?v='+V+'")'); rep('"-7")','"-'+V+'")')
open(dst+'/app.js','w').write(s)
h=open(src+'/index.html').read(); assert 'app.js?v=lm1' in h and 'pano.js?v=2' in h
open(dst+'/index.html','w').write(h.replace('app.js?v=lm1','app.js?v='+V).replace('pano.js?v=2','pano.js?v='+V))
print('patched',V)
