/* Pitch & documents overlay for the Investor Projection page. Content lives in an AES-GCM encrypted bundle (pitch.enc). */
(function(){
const el=(t,p,h)=>{const e=document.createElement(t); if(p) Object.assign(e,p); if(h!=null) e.innerHTML=h; return e;};
const te=new TextEncoder(), td=new TextDecoder();
const b64=u=>{let s=''; for(let i=0;i<u.length;i++) s+=String.fromCharCode(u[i]); return btoa(s);}, ub64=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
async function mkKey(pw,salt){ const km=await crypto.subtle.importKey('raw',te.encode(pw),'PBKDF2',false,['deriveKey']);
  return crypto.subtle.deriveKey({name:'PBKDF2',salt,iterations:310000,hash:'SHA-256'},km,{name:'AES-GCM',length:256},false,['encrypt','decrypt']); }
async function encrypt(obj,pw){ const salt=crypto.getRandomValues(new Uint8Array(16)), iv=crypto.getRandomValues(new Uint8Array(12));
  const ct=new Uint8Array(await crypto.subtle.encrypt({name:'AES-GCM',iv},await mkKey(pw,salt),te.encode(JSON.stringify(obj))));
  return JSON.stringify({v:1,kdf:'PBKDF2-SHA256-310000',salt:b64(salt),iv:b64(iv),ct:b64(ct)}); }
async function decrypt(txt,pw){ const o=JSON.parse(txt); const pt=await crypto.subtle.decrypt({name:'AES-GCM',iv:ub64(o.iv)},await mkKey(pw,ub64(o.salt)),ub64(o.ct)); return JSON.parse(td.decode(pt)); }
window.pitchCrypto={encrypt,decrypt};
function getSettings(){ const inputs={}; document.querySelectorAll('input[id^="in-"],select[id^="in-"]').forEach(e=>{inputs[e.id]=e.type==='checkbox'?e.checked:e.value;});
  return {savedAt:new Date().toISOString(),inputs,warehouse:RAISE.warehouse,buckets:RAISE.buckets,opexMonthly:RAISE.opexMonthly,scenarios:SCENARIOS}; }
function applySettings(s){ if(!s) return; for(const id in (s.inputs||{})){ const e=document.getElementById(id); if(!e) continue; if(e.type==='checkbox') e.checked=!!s.inputs[id]; else e.value=s.inputs[id]; }
  const rep=(a,b)=>{ if(Array.isArray(a)&&Array.isArray(b)) a.splice(0,a.length,...JSON.parse(JSON.stringify(b))); };
  rep(RAISE.warehouse,s.warehouse); rep(RAISE.opexMonthly,s.opexMonthly);
  if(Array.isArray(s.buckets)) s.buckets.forEach(sb=>{ const t=RAISE.buckets.find(x=>x.key===sb.key); if(t) rep(t.items,sb.items); });
  if(Array.isArray(s.scenarios)) SCENARIOS=JSON.parse(JSON.stringify(s.scenarios));
  if(typeof renderEditableTables==='function') renderEditableTables(); recalcAll(); }
window.pitchSettings={get:getSettings,apply:applySettings};
function download(name,text,type){ const a=el('a',{href:URL.createObjectURL(new Blob([text],{type:type||'application/json'})),download:name}); document.body.appendChild(a); a.click(); setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove();},500); }
const pick=(accept)=>new Promise(res=>{ const i=el('input',{type:'file',accept}); i.onchange=()=>{ const f=i.files[0]; if(!f) return res(null); const r=new FileReader(); r.onload=()=>res(r.result); r.readAsText(f); }; i.click(); });

let B=null, tab='present', idx=0, ov=null, sr=null;
const TABS=[['present','Present'],['investor','เอกสารนักลงทุน'],['script','สคริปต์'],['qa','คำตอบคำถาม'],['playbook','คู่มือพิช']];
const DOCCSS=`.doc{max-width:860px;margin:0 auto;padding:32px 22px 80px;font:17px/1.7 Sarabun,Tahoma,sans-serif;color:#1C1917}
.doc h1{font:600 30px/1.3 Prompt,Tahoma,sans-serif;margin:8px 0 6px}.doc h2{font:600 22px/1.35 Prompt,Tahoma,sans-serif;margin:34px 0 8px;padding-top:14px;border-top:2px solid #1C1917}
.doc h3{font:600 18px/1.4 Prompt,Tahoma,sans-serif;margin:22px 0 6px;color:#B8452C}.doc p{margin:8px 0}.doc ul{margin:8px 0 8px 22px;padding:0}.doc li{margin:4px 0}
.doc table{border-collapse:collapse;width:100%;margin:12px 0;font-size:15.5px}.doc th,.doc td{border-bottom:1px solid #d9d2c7;padding:7px 8px;text-align:left;vertical-align:top}
.doc th{font-weight:700;border-bottom:2px solid #1C1917}.doc td:not(:first-child),.doc th:not(:first-child){font-variant-numeric:tabular-nums}.docwrap{background:#F4EFE8;min-height:100%}`;
const UICSS=`:host{all:initial}.wrap{position:fixed;inset:0;display:flex;flex-direction:column;background:#1C1917;font-family:Sarabun,Tahoma,sans-serif}
.bar{display:flex;gap:6px;align-items:center;padding:8px 10px;background:#12100e;overflow-x:auto;flex:none}.bar button{font:500 14px Prompt,Tahoma,sans-serif;color:#F4EFE8;background:#2c2622;border:0;border-radius:8px;padding:8px 12px;white-space:nowrap;cursor:pointer}
.bar button.on{background:#B8452C}.bar .sp{flex:1}.body{flex:1;overflow:auto;position:relative}.stage{position:absolute;inset:0;overflow:hidden;display:flex;align-items:center;justify-content:center}
.stage .sl{width:1920px;height:1080px;flex:none;transform-origin:center center}.stage .sl section{margin:0}.nav{position:absolute;bottom:10px;left:0;right:0;display:flex;justify-content:center;gap:10px;align-items:center;color:#F4EFE8;font:14px Prompt,Tahoma,sans-serif;pointer-events:none}
.nav button{pointer-events:auto;font-size:20px;width:44px;height:44px;border-radius:22px;border:0;background:rgba(28,25,23,.75);color:#F4EFE8;cursor:pointer}
.box{max-width:440px;margin:12vh auto;background:#F4EFE8;border-radius:14px;padding:24px;color:#1C1917;font:16px/1.6 Sarabun,Tahoma,sans-serif}.box h2{font:600 22px Prompt,Tahoma,sans-serif;margin:0 0 8px}
.box input{width:100%;box-sizing:border-box;font:16px Sarabun,Tahoma,sans-serif;padding:10px;border:1px solid #1C1917;border-radius:8px;margin:6px 0}.box button{font:500 15px Prompt,Tahoma,sans-serif;padding:10px 14px;border-radius:8px;border:0;background:#1C1917;color:#F4EFE8;margin:6px 6px 0 0;cursor:pointer}
.box button.alt{background:transparent;color:#1C1917;border:1px solid #1C1917}.msg{color:#B8452C;min-height:1.4em;font-size:14px}`;
function ensureFonts(){ if(document.getElementById('pitch-fonts')) return; document.head.appendChild(el('link',{id:'pitch-fonts',rel:'stylesheet',href:'https://fonts.googleapis.com/css2?family=Prompt:wght@500;600&family=Sarabun:wght@400;700&display=swap'})); }
function slideHtml(i,V){ return pitchRender(B.slides[i].html,V); }
function docHtml(k,V){ return '<div class="docwrap"><div class="doc">'+pitchRender(B.docs[k],V)+'</div></div>'; }
function fit(){ const st=sr.querySelector('.stage'); if(!st) return; const sl=st.querySelector('.sl'); const s=Math.min(st.clientWidth/1920,st.clientHeight/1080); sl.style.transform='scale('+s+')'; }
function paint(){ if(!ov||!B) return; const V=pitchValues(); const body=sr.querySelector('.body'); sr.querySelectorAll('.bar button[data-t]').forEach(b=>b.classList.toggle('on',b.dataset.t===tab));
  if(tab==='present'){ idx=Math.max(0,Math.min(B.slides.length-1,idx));
    body.innerHTML='<div class="stage"><div class="sl">'+slideHtml(idx,V)+'</div></div><div class="nav"><button data-n="-1">‹</button><span>'+(idx+1)+' / '+B.slides.length+'</span><button data-n="1">›</button></div>';
    body.querySelectorAll('.nav button').forEach(b=>b.onclick=()=>{idx+=+b.dataset.n; paint();}); fit(); }
  else { const y=body.scrollTop; body.innerHTML=docHtml(tab,V); body.scrollTop=y; } }
function printAll(){ const V=pitchValues(); const isP=tab==='present';
  const inner=isP? B.slides.map((s,i)=>slideHtml(i,V)).join('') : docHtml(tab,V);
  const css=(isP? B.css+'@page{size:1920px 1080px;margin:0} body{margin:0;background:none} section{margin:0!important;break-after:page}' : DOCCSS+'@page{size:A4;margin:14mm} body{margin:0} .docwrap{background:none}.doc{padding:0;max-width:none;font-size:12pt}');
  const f=el('iframe',{style:'position:fixed;right:0;bottom:0;width:0;height:0;border:0'}); document.body.appendChild(f);
  const d=f.contentDocument; d.open(); d.write('<!doctype html><meta charset="utf-8"><base href="'+location.href+'"><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Prompt:wght@500;600&family=Sarabun:wght@400;700&display=swap"><style>*{-webkit-print-color-adjust:exact;print-color-adjust:exact}'+css+'</style>'+inner); d.close();
  setTimeout(()=>{ f.contentWindow.focus(); f.contentWindow.print(); setTimeout(()=>f.remove(),60000); },1200); }
function menu(){ const body=sr.querySelector('.body');
  body.innerHTML='<div class="box"><h2>ไฟล์และตัวเลข</h2><p>ปรับตัวเลขที่หน้า Settings ของโมเดล แล้วกลับมาหน้านี้ ทุกหน้าจะเปลี่ยนตาม</p><button data-a="save">Save ตัวเลข (JSON)</button><button data-a="load" class="alt">Load ตัวเลข (JSON)</button><button data-a="print">พิมพ์ / Save PDF หน้านี้</button><hr><p>Export ไฟล์เข้ารหัสสำหรับขึ้นเว็บ รหัสควรยาว 16 ตัวขึ้นไป</p><input type="password" id="p1" placeholder="รหัสผ่าน" autocomplete="new-password"><input type="password" id="p2" placeholder="รหัสผ่านอีกครั้ง" autocomplete="new-password"><button data-a="enc">Export pitch.enc</button><div class="msg"></div></div>';
  const msg=t=>body.querySelector('.msg').textContent=t;
  body.querySelectorAll('button[data-a]').forEach(b=>b.onclick=async()=>{ const a=b.dataset.a;
    if(a==='save') download('project-rock-settings-'+new Date().toISOString().slice(0,10)+'.json',JSON.stringify(getSettings(),null,1));
    if(a==='load'){ const t=await pick('.json,application/json'); if(t){ try{ applySettings(JSON.parse(t)); msg('โหลดตัวเลขแล้ว'); }catch(e){ msg('ไฟล์ไม่ถูกต้อง'); } } }
    if(a==='print'){ tab=menu.prev||'present'; paint(); printAll(); }
    if(a==='enc'){ const p1=body.querySelector('#p1').value, p2=body.querySelector('#p2').value; if(p1.length<12) return msg('รหัสสั้นเกินไป ใช้อย่างน้อย 12 ตัว'); if(p1!==p2) return msg('รหัสสองช่องไม่ตรงกัน');
      msg('กำลังเข้ารหัส'); const out=await encrypt(Object.assign({},B,{settings:getSettings()}),p1); download('pitch.enc',out,'application/octet-stream'); msg('ได้ไฟล์ pitch.enc แล้ว นำไปวางใน repo แทนไฟล์เดิม'); } }); }
function shell(){ ensureFonts(); if(ov) ov.remove(); ov=el('div',{id:'pitch-overlay'}); ov.style.cssText='position:fixed;inset:0;z-index:2147483000'; document.body.appendChild(ov); sr=ov.attachShadow({mode:'open'});
  sr.innerHTML='<style>'+UICSS+(B?B.css:'')+DOCCSS+'</style><div class="wrap"><div class="bar"></div><div class="body"></div></div>'; const bar=sr.querySelector('.bar');
  if(B){ TABS.forEach(([k,n])=>{ if(k==='present'||B.docs[k]){ const b=el('button',null,n); b.dataset.t=k; b.onclick=()=>{tab=k; paint();}; bar.appendChild(b); } });
    bar.appendChild(el('span',{className:'sp'})); const m=el('button',null,'⚙ ไฟล์'); m.onclick=()=>{ menu.prev=tab; tab='menu'; sr.querySelectorAll('.bar button[data-t]').forEach(b=>b.classList.remove('on')); menu(); }; bar.appendChild(m); }
  else bar.appendChild(el('span',{className:'sp'}));
  const x=el('button',null,'✕ ปิด'); x.onclick=close; bar.appendChild(x); }
function close(){ if(ov){ ov.remove(); ov=null; sr=null; } }
function unlockUI(note){ shell(); const body=sr.querySelector('.body');
  body.innerHTML='<div class="box"><h2>Pitch และเอกสาร</h2><p>ใส่รหัสผ่านเพื่อเปิด slide และเอกสารนักลงทุน</p><input type="password" id="pw" placeholder="รหัสผ่าน" autocomplete="current-password"><button data-a="go">เปิด</button><button data-a="file" class="alt">เปิดจากไฟล์</button><div class="msg">'+(note||'')+'</div></div>';
  const msg=t=>body.querySelector('.msg').textContent=t, pw=body.querySelector('#pw');
  const open=async(txt)=>{ let o; try{ o=JSON.parse(txt); }catch(e){ return msg('ไฟล์ไม่ถูกต้อง'); }
    if(o.slides){ B=o; } else { if(!pw.value) return msg('ใส่รหัสผ่านก่อน'); msg('กำลังถอดรหัส'); try{ B=await decrypt(txt,pw.value); }catch(e){ return msg('รหัสผ่านไม่ถูกต้อง'); } }
    if(B.settings) applySettings(B.settings); tab='present'; idx=0; shell(); paint(); };
  body.querySelector('[data-a="go"]').onclick=async()=>{ try{ const r=await fetch('pitch.enc',{cache:'no-store'}); if(!r.ok) throw 0; open(await r.text()); }catch(e){ msg('ยังไม่มีไฟล์ pitch.enc บนเว็บ ใช้ปุ่ม เปิดจากไฟล์'); } };
  body.querySelector('[data-a="file"]').onclick=async()=>{ const t=await pick('.enc,.json'); if(t) open(t); };
  pw.onkeydown=e=>{ if(e.key==='Enter') body.querySelector('[data-a="go"]').click(); }; }
window.openPitch=function(){ if(B){ shell(); paint(); } else unlockUI(); };
window.pitchLoadBundle=function(o){ B=o; };
window.addEventListener('resize',()=>{ if(ov&&tab==='present') fit(); });
window.addEventListener('keydown',e=>{ if(!ov||tab!=='present'||!B) return; if(e.key==='ArrowRight'||e.key===' '||e.key==='PageDown'){idx++;paint();} if(e.key==='ArrowLeft'||e.key==='PageUp'){idx--;paint();} if(e.key==='Escape') close(); });
document.addEventListener('DOMContentLoaded',()=>{ const h=document.querySelector('header'); if(h){ const b=el('button',{className:'hdr-btn',type:'button'},'🔒 Pitch และเอกสาร'); b.onclick=window.openPitch; (h.querySelector('.hdr-btn')?.parentNode||h).appendChild(b); }
  const orig=window.recalcAll; if(typeof orig==='function'){ window.recalcAll=function(){ const r=orig.apply(this,arguments); try{ if(ov&&B&&tab!=='menu') paint(); }catch(e){} return r; }; } });
})();
