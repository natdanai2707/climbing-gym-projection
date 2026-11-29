(()=>{const T=__walk.kit.THREE,S=__walk.scene;S.updateMatrixWorld(true);
const SIG=__SIG__;const sigset=new Set(SIG.map(a=>a[0]));const B={},texs={};let geoSkip=0,blades=0;const mid=new WeakMap();let nm=0;
function b64(a){const u=new Uint8Array(a.buffer,a.byteOffset,a.byteLength);let s='';for(let i=0;i<u.length;i+=32768)s+=String.fromCharCode.apply(null,u.subarray(i,i+32768));return btoa(s)}
function texId(t){if(!t)return null;const im=t.image;let key;
 if(im&&im.src){key='file:'+im.src.split('/').pop().split('?')[0]}else{key='cv:'+t.uuid;if(!texs[key]){try{let c=im;if(!(c instanceof HTMLCanvasElement)){c=document.createElement('canvas');c.width=im.width;c.height=im.height;c.getContext('2d').drawImage(im,0,0)}texs[key]=c.toDataURL('image/png')}catch(e){texs[key]=null}}}
 if(!texs[key])texs[key]=key.startsWith('file:')?key:texs[key];return key}
function matInfo(m){const c=m.color?m.color.clone():new T.Color(1,1,1);
 if(m.map)m.map.updateMatrix();
 return {type:m.type,color:[c.r,c.g,c.b],rough:m.roughness??1,metal:m.metalness??0,emis:m.emissive?[m.emissive.r*m.emissiveIntensity,m.emissive.g*m.emissiveIntensity,m.emissive.b*m.emissiveIntensity]:[0,0,0],
  op:m.opacity,tr:!!m.transparent,trans:m.transmission||0,map:texId(m.map),vc:!!m.vertexColors,side:m.side,name:m.name||'',ior:m.ior||1.5}}

function bladeExport(o){const g=o.geometry,m=o.material;if(!mid.has(m))mid.set(m,'m'+(nm++));const id=mid.get(m);
 if(!B[id]){const mi=matInfo(m);mi.vc=true;mi.blade=true;B[id]={mat:mi,p:[],n:[],uv:[],c:[]}}const b=B[id];
 const seg=g.attributes.position.count/2;const t0=seg===4;const A=g.attributes.iA,Bb=g.attributes.iB,Cc=g.attributes.iC;const cnt=g.instanceCount;
 const M=o.matrixWorld;const V=new T.Vector3();
 for(let k=0;k<cnt;k++){const ax=A.getX(k),ay=A.getY(k),az=A.getZ(k),len=A.getW(k),yaw=Bb.getX(k),tilt=Bb.getY(k),wid=Bb.getZ(k),kk=Bb.getW(k),cr=Cc.getX(k),cg=Cc.getY(k),cb=Cc.getZ(k),cw=Cc.getW(k);
  const d=[Math.sin(tilt)*Math.cos(yaw),Math.cos(tilt),Math.sin(tilt)*Math.sin(yaw)],pe=[Math.cos(tilt)*Math.cos(yaw),-Math.sin(tilt),Math.cos(tilt)*Math.sin(yaw)],sd=[-Math.sin(yaw),0,Math.cos(yaw)];
  const ka=Math.abs(kk)<.06?.06:kk;const rows=[];
  for(let r=0;r<seg;r++){const v=r/(seg-1);const sK=Math.sin(ka*v),cK=Math.cos(ka*v);
   const c=[0,1,2].map(i=>[ax,ay,az][i]+len*(d[i]*(sK/ka)+pe[i]*((1-cK)/ka)));const N=[0,1,2].map(i=>pe[i]*cK-d[i]*sK);
   const tw=(cw-.5)*1.8*v;const S=[0,1,2].map(i=>sd[i]*Math.cos(tw)+N[i]*Math.sin(tw));const BN=[0,1,2].map(i=>N[i]*Math.cos(tw)-sd[i]*Math.sin(tw));
   const shape=t0?1-Math.pow(v,1.6):Math.pow(Math.max(Math.sin(Math.PI*Math.pow(v,.62)),0),.7);const half=wid*.5*shape;
   const f=(t0?.42:.62)+((1.08-(t0?.42:.62))*v);
   const L=[0,1,2].map(i=>c[i]-S[i]*half),R=[0,1,2].map(i=>c[i]+S[i]*half);
   rows.push({L:V.set(...L).applyMatrix4(M).toArray(),R:V.set(...R).applyMatrix4(M).toArray(),n:BN,col:[cr*f,cg*f,cb*f]})}
  for(let r=0;r<seg-1;r++){const a=rows[r],e=rows[r+1];
   for(const tri of [[a.L,a.R,e.L,a,a,e],[a.R,e.R,e.L,a,e,e]]){for(let q=0;q<3;q++){b.p.push(...tri[q]);b.n.push(...tri[3+q].n);b.uv.push(0,0);b.c.push(...tri[3+q].col)}}}}
 blades+=cnt}
const v=new T.Vector3(),n=new T.Vector3(),M=new T.Matrix4(),N=new T.Matrix3(),IM=new T.Matrix4(),ic=new T.Color();
let skipped=[];
S.traverse(o=>{if(!o.isMesh)return;let vis=true;o.traverseAncestors(a=>{if(!a.visible)vis=false});if(!o.visible||!vis)return;
 const g=o.geometry;if(!g.attributes.position)return;g.computeBoundingSphere();
 const ms=Array.isArray(o.material)?o.material:[o.material];
 if(g.boundingSphere.radius>150&&!o.isInstancedMesh){skipped.push(o.name+':'+ms[0].type+':'+g.boundingSphere.radius.toFixed(0));return}
 if(sigset.has(g.attributes.position.count)){const P0=g.attributes.position;if(SIG.some(a=>a[0]===P0.count&&Math.abs(a[1]-P0.getX(0))<2e-3&&Math.abs(a[2]-P0.getY(0))<2e-3&&Math.abs(a[3]-P0.getZ(0))<2e-3)){geoSkip++;return}}
 if(g.attributes.iA){bladeExport(o);return}
 const P=g.attributes.position,Nn=g.attributes.normal,UV=g.attributes.uv,C=g.attributes.color;
 const idx=g.index?g.index.array:null;const cnt=idx?idx.length:P.count;
 const groups=g.groups.length?g.groups:[{start:0,count:cnt,materialIndex:0}];
 const inst=o.isInstancedMesh?o.count:1;
 for(const gr of groups){const m=ms[gr.materialIndex||0];if(!m||m.visible===false)continue;
  if(m.type==='MeshBasicMaterial'&&m.transparent&&m.opacity<0.6)continue;
  if(m.type==='ShaderMaterial'||m.type==='RawShaderMaterial'){skipped.push('shader:'+o.name);continue}
  if(!mid.has(m))mid.set(m,'m'+(nm++));const id=mid.get(m);
  if(!B[id])B[id]={mat:matInfo(m),p:[],n:[],uv:[],c:[]};const b=B[id];
  const mx=m.map?m.map.matrix:null;
  for(let k=0;k<inst;k++){M.copy(o.matrixWorld);let col=null;
   if(o.isInstancedMesh){o.getMatrixAt(k,IM);M.multiply(IM);if(o.instanceColor){o.getColorAt(k,ic);col=[ic.r,ic.g,ic.b];b.mat.vc=true}}
   N.getNormalMatrix(M);const flip=M.determinant()<0;
   const end=Math.min(gr.start+gr.count,cnt);
   for(let t=gr.start;t+2<end;t+=3){const tri=flip?[t,t+2,t+1]:[t,t+1,t+2];
    for(const q of tri){const i=idx?idx[q]:q;v.fromBufferAttribute(P,i).applyMatrix4(M);b.p.push(v.x,v.y,v.z);
     if(Nn){n.fromBufferAttribute(Nn,i).applyMatrix3(N).normalize();b.n.push(n.x,n.y,n.z)}else b.n.push(0,1,0);
     if(UV){let u=UV.getX(i),w=UV.getY(i);if(mx){const e=mx.elements;const uu=e[0]*u+e[3]*w+e[6],ww=e[1]*u+e[4]*w+e[7];u=uu;w=ww}b.uv.push(u,w)}else b.uv.push(0,0);
     let cc=[1,1,1];if(C&&m.vertexColors){cc=[C.getX(i),C.getY(i),C.getZ(i)]}if(col)cc=[cc[0]*col[0],cc[1]*col[1],cc[2]*col[2]];b.c.push(cc[0],cc[1],cc[2])}}}}});
window.__X=Object.entries(B).map(([k,b])=>({id:k,mat:b.mat,p:b64(new Float32Array(b.p)),n:b64(new Float32Array(b.n)),uv:b64(new Float32Array(b.uv)),c:b64(new Float32Array(b.c)),tris:b.p.length/9}));
window.__XT=texs;
return JSON.stringify({geoSkip,blades,groups:__X.length,tris:__X.reduce((a,b)=>a+b.tris,0),tex:Object.keys(texs).length,skipped})})()
