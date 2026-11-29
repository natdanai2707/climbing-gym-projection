# Quantity take-off of the mz19 additions, from trace.json (calls logged while build_model.py builds the model).
# Run trace_build.py first. Output: takeoff.json
import json,math,os,collections,numpy as np
H=os.path.dirname(os.path.abspath(__file__)); T=json.load(open(os.path.join(H,'trace.json')))
FLR='interior#(0.275, 0.05, 0.025)|0.5|0|0|0'; RED='interior#(0.25, 0.025, 0.025)|0.75|0|0|0'; GLS='wall#(0.0, 0.0, 0.0)|0.5|0|1|0'
GYP='wall#(0.875, 0.875, 0.85)|0.75|0|0|0'; WOOD='interior#(0.4, 0.225, 0.1)|0.5|0|0|0'; STL='structure#(0.1, 0.025, 0.025)|0.75|0|0|0'
def quad(p):   # area of a quad given 4 corners ordered [y0x0,y0x1,y1x0,y1x1], projected on plan
    a,b,c,d=[np.array(q[:2]) for q in p]; tri=lambda u,v,w:abs((v[0]-u[0])*(w[1]-u[1])-(w[0]-u[0])*(v[1]-u[1]))/2
    return tri(a,b,c)+tri(b,d,c)
def zone(y): return 'ปีกยื่นทิศใต้' if y<67.58 else 'โซนผา' if y<88.4 else 'ส่วนกลาง' if y<97.62 else 'โซน Edge' if y<117.63 else 'ปีกยื่นทิศเหนือ'
Q={}
# ---- 1 front L2 floor (top faces of the floor finish) by zone
fl=collections.defaultdict(float); extra={}
for c in T:
    a=c['args']
    if c['fn']=='hexa' and c['caller']=='<module>' and a['k']==FLR:
        t=a['t']; ym=(t[0][1]+t[2][1])/2; y0,y1=t[0][1],t[2][1]
        # split a terrace that crosses a zone line
        cuts=[y0]+[v for v in (67.58,88.4,97.62,117.63) if y0<v<y1]+[y1]; A=quad(t)
        for u,v in zip(cuts[:-1],cuts[1:]): fl[zone((u+v)/2)]+=A*(v-u)/(y1-y0)
    if c['fn']=='put' and c['caller']=='<module>' and a['k']==FLR and isinstance(a['v'],list) and len(a['v'])==8:
        t=a['v'][4:]; fl[zone((t[0][1]+t[2][1])/2)]+=quad(t)
    if c['fn']=='box' and c['caller']=='<module>' and a['k']==FLR:
        A=(a['x1']-a['x0'])*(a['y1']-a['y0']); dz=a['z1']-a['z0']
        if abs(dz-0.02)<1e-6 and a['x0']<-4:  fl['ส่วนกลาง']+=A-0.11*(a['y1']-a['y0'])       # courtyard-side patches (minus the overlap with the ribbon)
        elif abs(dz-0.02)<1e-6 and a['x1']>2: extra['bridge']=A                              # central walkway +4.2
        elif abs(dz-0.02)<1e-6:               extra['landing']=A                             # scissor stair landing
Q['front_L2_floor_m2']={k:round(v,2) for k,v in fl.items()}; Q['front_L2_floor_total_m2']=round(sum(fl.values()),2)
Q['bridge_floor_m2']=round(extra.get('bridge',0),2); Q['stair_landing_m2']=round(extra.get('landing',0),2)
# ---- 2 fascia plate 6 mm (outer face) + wing end plates
fa=0; fl_len=0
for c in T:
    a=c['args']
    if c['fn']=='hexa' and c['caller']=='fascia':
        b,t=a['b'],a['t']; L=math.hypot(b[2][0]-b[0][0],b[2][1]-b[0][1]); h=((t[0][2]-b[0][2])+(t[2][2]-b[2][2]))/2; fa+=L*h; fl_len+=L
Q['fascia']={'length_m':round(fl_len,2),'height_m':0.45,'area_m2':round(fa,2),'kg_6mm':round(fa*0.006*7850,0)}
# ---- 3 guards (m), by group
g=collections.defaultdict(float); gl=[]
for c in T:
    if c['fn']!='guard': continue
    a=c['args']; p0,p1=a['p0'],a['p1']; z0=a['z0']; z1=z0 if a['z1'] is None else a['z1']; L=math.sqrt((p1[0]-p0[0])**2+(p1[1]-p0[1])**2+(z1-z0)**2)
    if L<0.05: continue
    h=a['h']
    if c['caller']=='edge_guard': k='ราวกันตกขอบชั้น 2 แนวหน้า สูง 1.1 ม.'
    elif h>2: k='รั้วกั้นเต็มความสูง 2.3 ม. ที่ y 88.4'
    elif abs(h-0.84)<1e-6 and a['h1'] is None: k='ราวกันตกชั้น 2 bouldering สูง 0.84 ม. (ส่วนเพิ่ม)'
    elif abs(z1-z0)>0.1: k='ราวบันไดกรรไกร (เอียง)'
    else: k='ราวกันตกชานพักบันได + ทางเดิน +4.2'
    g[k]+=L; gl.append((k,round(L,2),p0,p1))
Q['guards_m']={k:round(v,2) for k,v in g.items()}
# ---- 4 glass
ext=0; part=0; leaf=0; court=0
for c in T:
    a=c['args']
    if c['fn']=='box' and c['caller']=='<module>' and a['k']==GLS:
        dx,dy,dz=a['x1']-a['x0'],a['y1']-a['y0'],a['z1']-a['z0']
        if abs(dx-0.03)<1e-6 and a['x0']<-1.9: ext+=dy*dz                       # glass head extended up to the deck plate
        elif dz>4: court+=dx*dz                                                # glass behind the courtyard screens
        elif a['z0']>4.21: leaf+=dx*dz                                         # door leaves
        else: part+=dx*dz                                                      # fixed lights of the y 97.56 partition
Q['glass']={'extension_to_deck_m2':round(ext,2),'partition_fixed_m2':round(part,2),'double_door_leaf_m2':round(leaf,2),'double_door_sets':1,'courtyard_screen_glass_m2':round(court,2)}
# ---- 5 gypsum partition above y 97.6 (one face)
gy=0
for c in T:
    a=c['args']
    if c['fn']=='hexa' and a['k']==GYP: b,t=a['b'],a['t']; gy+=(b[1][0]-b[0][0])*((t[0][2]-b[0][2])+(t[1][2]-b[1][2]))/2
Q['gypsum_partition_m2_one_face']=round(gy,2)
# ---- 6 stairs
tr=[c['args'] for c in T if c['fn']=='box' and c['caller']=='<module>' and c['args']['k']==FLR and abs((c['args']['z1']-c['args']['z0'])-0.04)<1e-6]
up=[a for a in tr if a['x0']<-1]; lo=[a for a in tr if a['x0']>=-1]
Q['scissor_stair']={'upper_flight':{'treads':len(up),'width_m':round(up[0]['x1']-up[0]['x0'],2),'from':3.8,'to':6.3},'lower_flight':{'treads':len(lo),'width_m':round(lo[0]['x1']-lo[0]['x0'],2),'from':1.0,'to':3.8},'landing_m2':Q['stair_landing_m2'],'going_m':0.27}
Q['spiral_stair']={'sets':1,'radius_m':1.4,'treads':18,'sweep_deg':220,'from':1.0,'to':4.2}
# ---- 7 downlights
dl=[c['args'] for c in T if c['fn']=='downlight']; Q['downlights']={'total':len(dl),'under_front_L2':sum(1 for d in dl if d['z']<5),'under_L2_bouldering':sum(1 for d in dl if d['z']>=5)}
# ---- 8 furniture on the front L2
dk=[c['args'] for c in T if c['fn']=='desk']; chs=[c['args'] for c in T if c['fn']=='chair']; ct=[c['args'] for c in T if c['fn']=='counter']
Q['furniture']={'desks':len(dk),'desk_size_m':[round(dk[0]['x1']-dk[0]['x0'],2),round(dk[0]['y1']-dk[0]['y0'],2)],'chairs':len(chs),
  'desks_by_zone':dict(collections.Counter(zone(d['y0']) for d in dk)),'counters':len(ct),'counter_length_m':round(sum(c['y1']-c['y0'] for c in ct),2),
  'counter_lengths':[round(c['y1']-c['y0'],2) for c in ct],'counter_zone':[zone(c['y0']) for c in ct],'stools':sum(int((c['y1']-c['y0'])/0.7) for c in ct),'stools_each':[int((c['y1']-c['y0'])/0.7) for c in ct]}
# ---- 9 treadmills (Edge)
Q['treadmills']=sum(1 for c in T if c['fn']=='box' and c['caller']=='<module>' and c['args']['k'].startswith('interior#(0.075, 0.075, 0.075)'))
json.dump(Q,open(os.path.join(H,'takeoff.json'),'w'),ensure_ascii=False,indent=1); print(json.dumps(Q,ensure_ascii=False,indent=1))
