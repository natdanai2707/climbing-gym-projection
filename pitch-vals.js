// Flatten the model into a flat dict of numbers (shared by build + runtime)
function pitchFlatten(o,p,out,depth){ out=out||{}; p=p||''; depth=depth||0; if(depth>6) return out;
  if(typeof o==='number'){ if(isFinite(o)) out[p]=o; }
  else if(Array.isArray(o)){ o.forEach((v,i)=>pitchFlatten(v,p+(p?'.':'')+i,out,depth+1)); }
  else if(o&&typeof o==='object'){ for(const k in o) pitchFlatten(o[k],p+(p?'.':'')+k,out,depth+1); }
  return out; }
function pitchValues(){
  const m=computeModel(); const V=pitchFlatten(m);
  const S=m.scenarios, b=S.find(s=>/base/i.test(s.name))||S[1];
  pitchFlatten(b,'b',V);
  V.preMoney=m.postMoney-m.raise; V.sweatValue=m.sweatShares*m.sharePrice; V.prValue=m.kaeVinShares*m.sharePrice;
  V.memPct=1-m.wiPct; V.totalMo=m.opexPreRent/12; V.be=Math.ceil(m.breakEven-1e-9);
  RAISE.opexMonthly.forEach((r,i)=>V['opex.'+i]=+r.amt||0);
  const se=RAISE.opexMonthly.filter(r=>/Staff|Electric/i.test(r.name)).reduce((a,r)=>a+(+r.amt||0),0); V.staffElecPct=se/m.opexMo;
  m.gear.forEach((g,i)=>{V['gearRev.'+i]=g.price*g.attach/100;});
  const wi=Math.round(b.visitors*m.wiPct), mv=b.visitors-wi, mem=Math.round(mv*30/m.visAmo);
  V.b_wi=wi; V.b_mv=mv; V.b_mem=mem; V.b_wiRev=wi*m.days*m.rpv; V.b_memRev=mem*m.memFee*12; V.b_memRent=mv*m.days*m.anc;
  V.b_wiShare=V.b_wiRev/b.revenue; V.b_memShare=V.b_memRev/b.revenue; V.b_memRentShare=V.b_memRent/b.revenue;
  V.perVis=Math.round(b.revenue/b.visitors/10000)*10000; V.b_visYear=b.visitors*m.days; V.memLtv=m.memFee+m.anc*m.visAmo; V.memRentMo=m.anc*m.visAmo;
  V.b_yield=b.investor1/m.raise; S.forEach((s,i)=>{V['s'+i+'_yield']=s.investor1/m.raise;});
  V.b_cum3pct=(b.years[2]||{}).cum/m.raise; b.years.forEach((y,i)=>{V['y'+(i+1)+'_pct']=y.cum/m.raise;});
  V.sendPrem=m.daypass/300-1; V.bkkLo=1-m.daypass/450; V.bkkHi=1-m.daypass/500;
  // extra scenarios at fixed visitor counts
  const keep=SCENARIOS; try{ SCENARIOS=[30,25].map(v=>({name:'x'+v,visitors:v})); const mx=computeModel();
    mx.scenarios.forEach(s=>{V['x'+s.visitors+'_pb']=s.payback===null?99:s.payback; V['x'+s.visitors+'_yield']=s.investor1/mx.raise; V['x'+s.visitors+'_ebitda']=s.ebitda1;}); } finally { SCENARIOS=keep; }
  const fo=(RAISE.buckets.find(x=>x.key==='fitout')||{items:[]}).items; fo.forEach((r,i)=>V['fit.'+i]=effAmt(r));
  V.capTotal=m.capitalPool; V.inkindShown=m.inkindShares*m.sharePrice; V.reserve=m.contingency; V.founderCash=m.founderPrice; V.sysValue=m.sysValue; V.freeShares=m.sweatShares+m.kaeVinShares;
  V.wallPct=m.buckets[0].total/V.capTotal; V.equipPct=m.buckets[1].total/V.capTotal; V.fitPct=m.buckets[2].total/V.capTotal; V.inkindPct2=V.inkindShown/V.capTotal; V.reservePct=V.reserve/V.capTotal;
  V.rent2=m.rentMoY(4); V.visPeople=V.b_visYear/4; V.visPct=V.visPeople/741771; V.staffPer6=(+RAISE.opexMonthly[0].amt||0)/6;
  S.forEach((s,i)=>{ if(s.payback==null) V['scenarios.'+i+'.payback']=99; }); if(b.payback==null) V['b.payback']=99;
  let payY=0,payM=0; b.years.forEach((y,i)=>{ const n=i+1; const st=y.startMo&&y.rY>0&&!payY; if(st){payY=n;payM=y.startMo;}
    V['yl'+n]=String(n)+(st?' คืนทุน':''); V['rent'+n]= y.rY>0 ? pitchFmt(y.rentMo,'n')+(st?' (จากเดือน '+y.startMo+')':'') : 'ยังไม่มี'; });
  V.payYear=payY||0; V.payMo=payM||0;
  return V; }

function pitchFmt(v,f){ if(typeof v==='string') return v; if(v==null||!isFinite(v)) return '—';
  const c=x=>Math.round(x).toLocaleString('en-US');
  switch(f||'n'){ case 'n': return c(v); case 'd1': return v.toFixed(1); case 'M0': return (v/1e6).toFixed(0); case 'M1': return (v/1e6).toFixed(1); case 'M2': return (v/1e6).toFixed(2);
    case 'P0': return (v*100).toFixed(0); case 'P1': return (v*100).toFixed(1);
    case 'pbL': return v>=99?'เกิน 10 ปี':'≈ '+v.toFixed(1)+' ปี'; case 'pbS': return v>=99?'เกิน 10 ปี':v.toFixed(1)+' ปี'; } return c(v); }
function pitchRender(t,V){ return t.replace(/\{\{([^}|]+)(?:\|(\w+))?\}\}/g,(m,k,f)=> k in V ? pitchFmt(V[k],f) : m); }
