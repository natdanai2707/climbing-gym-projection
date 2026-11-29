import sys
p=sys.argv[1]; LMI=sys.argv[2]; s=open(p).read()
a='k.setIndex(new t.BufferAttribute(D.b?new Uint32Array(d,D.i,D.c):new Uint16Array(d,D.i,D.c),1));'
assert s.count(a)==1; s=s.replace(a,a+'D.u!=null&&k.setAttribute("uv1",new t.BufferAttribute(new Uint16Array(d,D.u,D.n*2),2,!0));')
b='let ot=s.add(new t.Mesh(k,rt));'
assert s.count(b)==1; s=s.replace(b,b+'D.u!=null&&(window.__LM=window.__LM||[]).push({m:ot,k:D.k,g:D.g,o:rt,c:l.mats[D.k].color});')
c='km(s),await Vm(s)'
assert s.count(c)==1
lm='(()=>{const L=window.__LM;if(!L)return;const tl=new t.TextureLoader(),tx=[0,1].map(g=>{const x=tl.load("lm"+g+".jpg?v=LMV");x.channel=1;x.colorSpace=t.SRGBColorSpace;x.anisotropy=4;return x}),C={};for(const e of L){const q=e.k+"|"+e.g;e.b=C[q]||(C[q]=new t.MeshBasicMaterial({color:new t.Color().setRGB(...e.c),lightMap:tx[e.g],lightMapIntensity:__LMI__,side:t.DoubleSide}))}window.__he=he;window.__lmSwap=q=>{for(const e of L)e.m.material=q?e.b:e.o}})(),'.replace('__LMI__',LMI)
s=s.replace(c,lm+c)
d='let st=()=>{'
assert s.count(d)==1; s=s.replace(d,d+'window.__lmSwap&&window.__lmSwap(Q);')
open(p,'w').write(s); print('patched')
