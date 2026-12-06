// Steel utilization (UR) layer for the 3D model page, eco plan (lean V12), same idea as the S-2000 HQ model:
// button "สี utilization" colours every member by UR, click a member for section / length / weight / UR / governing check.
// Data: eco/steel_ur.json (design/tools/steel_ur_eco.py). URL ?steel=util turns it on at load.
(function(){
if(window.PLAN!=='eco')return;
const BAND=u=>u==null?0x9CA3AF:u<.5?0x16A34A:u<.75?0xEAB308:u<=.9?0xF97316:0xDC2626;
const BANDS=[[0x16A34A,'<0.50'],[0xEAB308,'0.50-0.75'],[0xF97316,'0.75-0.90'],[0xDC2626,'>0.90']];
const hex=c=>'#'+c.toString(16).padStart(6,'0');
const SYS={MAIN:'โครงหลัก',ROOF:'แป',WALL:'แปผนัง',BRACE:'ค้ำยัน',BD:'พื้น bouldering',CM:'Co-working mezz',BR:'ทางเชื่อม',RIB:'โครงฝ้าหน้า (ribbon)'};
const INF=0.006; // grow the profile a little so the coloured steel sits over the baked steel
let D=null,G=null,on=false,ghost=[],btn,info,legend,T=null,mats={};
const T3=p=>[p[0],p[2],-p[1]];
function rects(p,z){
  const h=p.h/1000,b=(p.b||p.h)/1000,tw=(p.tw||0)/1000,tf=(p.tf||p.tw||0)/1000;
  if(p.t==='H')return[[h/2-tf/2,0,tf,b],[-h/2+tf/2,0,tf,b],[0,0,h-2*tf,tw]];
  if(p.t==='C'){const c=p.c/1000;
    if(z){const e=b/2-tw/2;return[[0,0,h,tw],[h/2-tw/2,e,tw,b],[-h/2+tw/2,-e,tw,b],[h/2-c/2,2*e,c,tw],[-h/2+c/2,-2*e,c,tw]]}
    return[[0,-b/2+tw/2,h,tw],[h/2-tw/2,0,tw,b],[-h/2+tw/2,0,tw,b],[h/2-c/2,b/2-tw/2,c,tw],[-h/2+c/2,b/2-tw/2,c,tw]]}
  if(p.t==='SHS')return[[h/2-tw/2,0,tw,b],[-h/2+tw/2,0,tw,b],[0,b/2-tw/2,h-2*tw,tw],[0,-b/2+tw/2,h-2*tw,tw]];
  if(p.t==='PL')return[[0,0,h,p.b/1000]];
  return null}
const sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],add=(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]],mul=(a,s)=>[a[0]*s,a[1]*s,a[2]*s];
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],crs=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const nrm=a=>mul(a,1/Math.hypot(a[0],a[1],a[2]));
function geom(m){
  const p=D.sections[m.sec],V=[],F=[],o=m.p0,u=nrm(sub(m.p1,m.p0));let w=nrm(m.w);w=nrm(sub(w,mul(u,dot(w,u))));const f=crs(u,w),L=m.L;
  const box=(cw,cf,dw,df)=>{const b=V.length;dw+=INF;df+=INF;
    for(const t of[-INF,L+INF])for(const a of[-1,1])for(const c of[-1,1])V.push(add(add(add(o,mul(u,t)),mul(w,cw+a*dw/2)),mul(f,cf+c*df/2)));
    for(const q of[[0,1,3,2],[4,6,7,5],[0,2,6,4],[1,5,7,3],[0,4,5,1],[2,3,7,6]])F.push([b+q[0],b+q[1],b+q[2]],[b+q[0],b+q[2],b+q[3]])};
  const rs=p&&rects(p,m.z);
  if(rs)rs.forEach(r=>box(...r));
  else{const r=(p?p.h:100)/2000+INF,n=p&&p.t==='CHS'?12:8,b=V.length;
    for(let k=0;k<n;k++){const a=2*Math.PI*k/n;for(const t of[0,L])V.push(add(add(add(o,mul(u,t)),mul(w,r*Math.cos(a))),mul(f,r*Math.sin(a))))}
    for(let k=0;k<n;k++){const i=2*k,j=2*((k+1)%n);F.push([b+i,b+j,b+j+1],[b+i,b+j+1,b+i+1])}}
  if(m.hn){const hn=m.hn,y=m.p0[1],t=hn.tw/2+INF,b=V.length,P=[[m.p0[0],m.p0[2]],[m.p1[0],hn.top1],[m.p0[0],hn.top0]];
    for(const s of[-t,t])for(const q of P)V.push([q[0],y+s,q[1]]);
    F.push([b,b+1,b+2],[b+3,b+5,b+4],[b,b+3,b+4],[b,b+4,b+1],[b+1,b+4,b+5],[b+1,b+5,b+2],[b+2,b+5,b+3],[b+2,b+3,b])}
  const pos=new Float32Array(F.length*9);let k=0;
  for(const tri of F)for(const i of tri){const q=T3(V[i]);pos[k++]=q[0];pos[k++]=q[1];pos[k++]=q[2]}
  return pos}
function findProto(){ // borrow three.js classes from the live scene (app.js bundles three)
  let mesh=null;V.scene.traverse(o=>{if(!mesh&&o.isMesh&&o.material&&o.material.isMeshStandardMaterial)mesh=o});
  if(!mesh)return null;
  return{Mesh:mesh.constructor,Geo:mesh.geometry.constructor,Attr:mesh.geometry.getAttribute('position').constructor,mat:mesh.material,
    Obj:Object.getPrototypeOf(mesh.constructor.prototype).constructor,Vec:V.cam.position.constructor}}
function mat(c){if(mats[c])return mats[c];const m=T.mat.clone();
  for(const k of['map','normalMap','roughnessMap','metalnessMap','aoMap','lightMap','emissiveMap'])if(k in m)m[k]=null;
  m.color.setHex(c);m.roughness=.6;m.metalness=.1;if(m.emissive)m.emissive.setHex(0);m.transparent=false;m.opacity=1;
  m.polygonOffset=true;m.polygonOffsetFactor=-1;m.polygonOffsetUnits=-2;m.vertexColors=false;m.side=2;m.onBeforeCompile=()=>{};
  m.customProgramCacheKey=()=>'ur'+c;m.needsUpdate=true;return mats[c]=m}
async function build(){
  if(G)return true;
  T=findProto();if(!T){status('ยังโหลดโมเดลไม่เสร็จ');return false}
  if(!D){status('กำลังโหลดโครงเหล็ก…');D=await fetch('eco/steel_ur.json?v='+(window.PLANV||'')+'u5').then(r=>r.json()).catch(()=>null);
    if(!D){status('โหลด steel_ur.json ไม่ได้');return false}}
  G=new T.Obj();G.name='steelUR';
  for(const m of D.members){const g=new T.Geo();g.setAttribute('position',new T.Attr(geom(m),3));g.computeVertexNormals();g.computeBoundingSphere();
    const me=new T.Mesh(g,mat(BAND(m.u)));me.userData.ur=m;G.add(me)}
  V.scene.add(G);return true}
function ribbon(v){ // see-through gypsum bulkhead so the ribbon frame inside shows
  if(v&&!ghost.length)V.scene.traverse(m=>{if(!m.userData.chunk||!m.geometry)return;const g=m.geometry;if(!g.boundingBox)g.computeBoundingBox();const b=g.boundingBox;
    if(b.min.x>-5.2&&b.max.x<0.1&&b.min.y>2.3&&b.max.y<4.4&&b.max.z-b.min.z>30&&m.material.roughness>=.85){const g2=m.material.clone();g2.transparent=true;g2.opacity=.18;g2.depthWrite=false;ghost.push([m,m.material,g2])}});
  for(const[m,a,b]of ghost)m.material=v?b:a}
function status(t){info.innerHTML=t}
function summary(){
  const us=D.members.map(m=>m.u).filter(u=>u!=null),n=c=>D.members.filter(m=>BAND(m.u)===c).length;
  legend.innerHTML='utilization: '+BANDS.map(([c,t])=>`<span style="color:${hex(c)}">■</span> ${t} (${n(c)})`).join(' ')+
    `<br>เกิน 1.00 (ไม่ผ่าน): <b>${us.filter(u=>u>1).length}</b> ชิ้น${D.members.length>us.length?` · <span style="color:#9CA3AF">■</span> ไม่มีค่า UR (${D.members.length-us.length})`:''}<br>${D.members.length} ชิ้น · ${(D.kg/1000).toFixed(1)} ตัน · UR สูงสุด <b>${Math.max(...us).toFixed(2)}</b> · คลิกชิ้นเหล็กดูค่า`;
  legend.style.display='block'}
async function setUtil(v){
  if(v&&!(await build()))return;
  on=v;btn.classList.toggle('on',on);if(G)G.visible=on;ribbon(on);
  if(on){summary();status('')}else{legend.style.display='none';status('');sel(null)}}
let hi=null,hiMat=null;
function sel(me){if(hi){hi.material=hiMat;hi=null}
  if(!me){info.innerHTML='';return}
  hi=me;hiMat=me.material;const sm=mat(0x38BDF8);me.material=sm;
  const m=me.userData.ur,c=hex(BAND(m.u));
  info.innerHTML=`<b>${m.id} · assembly ${m.asm||'-'}</b><br>${SYS[m.s]||m.s} · ${m.role||m.g}<br>หน้าตัด <b>${m.sec}</b> ${m.gr||''}<br>`+
    `ความยาว ${m.L.toFixed(2)} ม. · น้ำหนัก ${Math.round(m.kg)} กก.<br>utilization <b style="color:${c}">${m.u==null?'-':m.u.toFixed(2)}</b> · กลุ่ม ${m.g||'-'}`+
    (m.gov?`<br><span style="opacity:.8">${m.gov.replace(/</g,'&lt;')}</span>`:'')}
function pick(ev){ // ray vs member centre line, nearest hit within half the section depth
  const cam=V.getCam(),r=V.R.domElement.getBoundingClientRect(),x=(ev.clientX-r.left)/r.width*2-1,y=-(ev.clientY-r.top)/r.height*2+1;
  const a=new T.Vec(x,y,-1).unproject(cam),b=new T.Vec(x,y,1).unproject(cam);
  const O=[a.x,a.y,a.z],Dd=nrm([b.x-a.x,b.y-a.y,b.z-a.z]);let best=null,bt=1e9;
  for(const me of G.children){const m=me.userData.ur,P=T3(m.p0),Q=T3(m.p1),u=sub(Q,P),w0=sub(O,P);
    const A=dot(Dd,Dd),B=dot(Dd,u),C=dot(u,u),Dv=dot(Dd,w0),E=dot(u,w0),den=A*C-B*B;
    let s=den>1e-9?(B*E-C*Dv)/den:0,t=den>1e-9?(A*E-B*Dv)/den:0;t=Math.max(0,Math.min(1,t));s=Math.max(0,(dot(Dd,add(P,mul(u,t)))-dot(Dd,O))/A);
    const dd=Math.hypot(...sub(add(O,mul(Dd,s)),add(P,mul(u,t)))),p=D.sections[m.sec],rad=Math.max(.08,((p&&Math.max(p.h,p.b||0))||150)/2000+.03);
    if(dd<rad&&s<bt){bt=s;best=me}}
  return best}
function init(){
  const lay=document.getElementById('cutbox');if(!lay||!window.V){setTimeout(init,300);return}
  btn=document.createElement('button');btn.textContent='สี utilization';btn.title='โครงเหล็ก lean V12 ระบายสีตาม UR (AISC 360-16 LRFD)';
  btn.onclick=()=>setUtil(!on);lay.insertBefore(btn,lay.firstChild);btn.style.marginRight='8px';
  const box='position:fixed;z-index:3;right:10px;max-width:330px;background:rgba(17,18,20,.88);padding:8px 10px;font-size:13px;line-height:1.45;';
  info=document.createElement('div');info.style.cssText=box+'bottom:150px;';document.body.appendChild(info);
  legend=document.createElement('div');legend.style.cssText=box+'top:10px;display:none;';document.body.appendChild(legend);
  const st=document.createElement('style');st.textContent='@media (max-width:700px){#urinfo,#urleg{left:10px;right:10px!important;max-width:none!important;font-size:12px!important}}';
  info.id='urinfo';legend.id='urleg';document.head.appendChild(st);
  const cv=V.R.domElement;let dn=null;
  cv.addEventListener('pointerdown',e=>{dn=[e.clientX,e.clientY]});
  cv.addEventListener('pointerup',e=>{if(!on||!G||V.walking||!dn)return;if(Math.hypot(e.clientX-dn[0],e.clientY-dn[1])>5)return;const me=pick(e);sel(me)});
  if(new URLSearchParams(location.search).get('steel')==='util'){const go=()=>findProto()?setUtil(true):setTimeout(go,500);go()}}
init();
})();
