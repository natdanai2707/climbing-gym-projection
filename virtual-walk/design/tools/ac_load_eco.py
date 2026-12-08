"""Cooling load per AC zone, eco plan (Surf 8 Dec 2026). Geometry from ac_geo_eco.py (design/ac_geo_eco.json).
South = climbing + central + co-working (y < 97.56), North = Edge. Outdoor 35 C DB / 26.5 C WB, indoor 25 C 55 %.
Walls COLORBOND 0.47 uninsulated U 5.5, roof sheet + PU 25 U 0.87, skylight PC SHGC 0.5, clear tempered glass U 5.8 SHGC 0.82.
ASHRAE 62.1 outdoor air (gym 10 L/s/person + 0.3 L/s/m2). +10 % margin. Option: python3 ac_load_eco.py improved
(walls 50 mm insulation U 0.6, skylight SHGC 0.25). Prices / supplier quotes: boq/eco/INTERNAL/ac_basis.json (git-ignored)."""
import json,math,os,sys
IMP='improved' in sys.argv[1:]
G=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','ac_geo_eco.json')))
dT=10.0                     # 35 out / 25 in
FA=1.2*(82.9-53.0)          # W per L/s outdoor air, 35/26.5 -> 25 C 55 %
FAs=1.23*dT
UW=0.6 if IMP else 5.5; SG=0.25 if IMP else 0.50
q={'roof':0.87*28,'sky':SG*950+3.3*dT,'soffit':5.5*dT,
   'W|opaque':UW*(dT+0.3*550/17),'E|opaque':UW*(dT+0.3*100/17),'S|opaque':UW*(dT+0.3*150/17),'N|opaque':UW*(dT+0.3*100/17),
   'W|glass':0.82*150+5.8*dT,'S|glass':0.82*250+5.8*dT,'N|glass':0.82*100+5.8*dT,'E|glass':0.82*100+5.8*dT}
Z={'S':dict(name='โซนผา + ส่วนกลาง + co-working',vol=7268,floor=566+141+110,
            ppl=[('ปีนผา (หนัก ไม่ต่อเนื่อง)',60,170,255,10.0),('ส่วนกลาง ร้าน คาเฟ่',20,80,80,3.8),('co-working นั่ง',28,75,55,2.5)],
            light=8*(566+141+110),equip=28*100+3000,inf=200),
   'N':dict(name='Edge (Hyrox)',vol=2593,floor=379+32,
            ppl=[('ออกกำลังหนัก Hyrox',40,210,315,10.0)],light=8*411,equip=2000,inf=120)}
out={}
for sd,z in Z.items():
    env={}
    for k,a in G.items():
        p=k.split('|')
        if p[0]!=sd or (len(p)>1 and p[1]=='G5'): continue
        kk='|'.join(p[1:]); env[kk]=a*q[kk]
    ps=sum(n*s for _,n,s,l,_ in z['ppl']); pl=sum(n*l for _,n,s,l,_ in z['ppl'])
    oa=sum(t[1]*t[4] for t in z['ppl'])+0.3*z['floor']
    rows=dict(envelope=sum(env.values()),people_s=ps,people_l=pl,light=z['light'],equip=z['equip'],
              outdoor_air=oa*FA,infiltration=z['inf']*FA)
    tot=sum(rows.values()); des=tot*1.10
    out[sd]=dict(rows={k:round(v/1000,1) for k,v in rows.items()},env={k:round(v/1000,1) for k,v in env.items()},oa_Ls=round(oa),
                 kW=round(tot/1000,1),kW_design=round(des/1000,1),BTUh=round(des*3.412,-3),tons=round(des*3.412/12000,1),
                 btu_m2=round(des*3.412/z['floor']),btu_m3=round(des*3.412/z['vol'],1),units60k=math.ceil(des*3.412/60000))
print(json.dumps(out,indent=1,ensure_ascii=False))
