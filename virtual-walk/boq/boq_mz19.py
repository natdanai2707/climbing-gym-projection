# BOQ for model mz19: starts from the 28 Nov 2026 BOQ (boq_2026-11-28.json, design of 27 Nov with Surf's prices),
# swaps the estimated steel for the real BOM (structure/out/ActiveSpace_Steel_BOM.xlsx), adds the mz19 items from takeoff.json,
# cuts what no longer exists. Output: boq_mz19.json.  Run: trace_build.py -> takeoff.py -> boq_mz19.py -> mkxlsx_mz19.py
import json,os,re,collections,openpyxl
H=os.path.dirname(os.path.abspath(__file__))
B=json.load(open(os.path.join(H,'boq_2026-11-28.json'))); rows=B['rows']; by={r['id']:r for r in rows}; Q=json.load(open(os.path.join(H,'takeoff.json')))
wb=openpyxl.load_workbook(os.path.join(H,'..','structure','out','ActiveSpace_Steel_BOM.xlsx'),data_only=True)
ws=wb['Members']; hd=[c.value for c in ws[1]]; M=[dict(zip(hd,r)) for r in ws.iter_rows(min_row=2,values_only=True) if r[0]]
kg=collections.defaultdict(float); n=collections.Counter()
for m in M: k=(m['System'],re.match(r'[A-Z]+',m['Id']).group(0)); kg[k]+=m['kg'] or 0; n[k]+=1
SUM={r[0]:r[1] for r in wb['Summary'].iter_rows(min_row=2,values_only=True) if r[0]}
PLATES=round(SUM['Connection plates (all)']*1000,1); TOTAL=round(sum(kg.values())+PLATES,1)
assert abs(TOTAL/1000-SUM['TOTAL steel (excl. bolts, welds ~1.5 %)'])<0.01,(TOTAL,SUM)
bolts=[r for r in wb['Bolts'].iter_rows(min_row=2,values_only=True) if r[0] in('Anchor','Bolt')]
NA=sum(r[4] for r in bolts if r[0]=='Anchor'); NB=sum(r[4] for r in bolts if r[0]=='Bolt')
for r in rows: r['q27']=r['qty']; r['t27']=r['total']; r['chg']='คงเดิม'
OK,WAIT='ตามที่ตกลง','รอยืนยัน'; INV=B['investors']; T=B['trades']
def cut(i,why):
    r=by[i]; r['qty']=0; r['chg']='ตัด'; r['note']=(why+' | '+(r.get('note') or '')).strip(' |')
def edit(i,**k):
    r=by[i]; r.update(k); r['chg']='แก้'
seq=collections.Counter()
def add(t,item,spec,qty,unit,inv,zone,step,src,mat=None,lab=None,psrc='',note='',st=OK):
    seq[t]+=1; i=f'{t}.{30+seq[t]:02d}'
    r=dict(id=i,t=t,trade=T[t],item=item,spec=spec,qty=round(qty,2),unit=unit,mat=mat,lab=lab,inv=inv,investor=INV[inv],status=st,zone=zone,src=src,psrc=psrc,note=note,step=step,q27=None,t27=None,chg='ใหม่')
    k=max(j for j,x in enumerate(rows) if x['t']==t)+1; rows.insert(k,r); by[i]=r; return r
BOM='BOM เหล็ก (structure/out)'; MZ='ถอดจากโมเดล mz19'
# ---------------- 1. structural steel: estimate (70.9 t) -> BOM (77.69 t)
for i in [f'05.{k:02d}' for k in range(1,23)]: cut(i,'แทนด้วยน้ำหนักจาก BOM เหล็ก (รายการ 05.31 ขึ้นไป)')
cut('05.23','แทนด้วยบันไดวนตัวใหม่ R1.4 (05.46)'); cut('05.24','บันไดวนฝั่งผาเดิมถูกแทนด้วยบันไดกรรไกร (05.47)')
AREA=1100.0; RATE=round(4000*AREA/TOTAL,4); PS=f'S-2000 (Surf 28 พ.ย.): 4,000 บาท/ตร.ม. x {AREA:,.0f} ตร.ม. ผัง = {4000*AREA:,.0f} กระจายตามน้ำหนัก BOM {TOTAL:,.0f} กก.'
def S(item,spec,keys,step,zone,extra=0,note=''):
    w=sum(kg[k] for k in keys)+extra; return add('05',item,spec,w,'กก.','L',zone,step,BOM,mat=RATE,psrc=PS,note=note)
ALL,CL,CE,ED,EX='ทั้งอาคาร','โซนผา','ส่วนกลาง','โซน Edge','ภายนอก'
S('โครงหลัก: เสา portal 16 ต้น','H400x200 / H500x200 / H450x200 ฐานที่ -0.20',[('MAIN','C')],5,ALL)
S('โครงหลัก: จันทัน 18 ท่อน + haunch 16 จุด','H350x175 / H400x200 จั่ว 5 องศา',[('MAIN','R'),('MAIN','HN')],5,ALL)
S('โครงหลัก: เสารับลม 11 ต้น','wind post หน้าจั่วและแนวต่างระดับ',[('MAIN','WP')],6,ALL)
S('ค้ำยัน: rod bracing, strut, CHS X-brace','RB20 / RB30 / CHS114.3 / CHS139.8',[('BRACE','RB'),('BRACE','ST'),('BRACE','VB')],5,ALL)
S('แปหลังคา 138 ท่อน + sag rod + eave strut','C150x75x20x3.2 / C200x75 SSC400 ชุบสังกะสี',[('ROOF','P'),('ROOF','SR'),('ROOF','ES')],6,ALL)
S('Girt ผนัง 141 ท่อน','C200x75x20x3.2 วางระหว่างปีกเสา',[('WALL','G')],6,ALL)
S('ชั้น 2 แนวหน้า: คาน ตง เสา','คาน H294x200 51 ท่อน, ตง H244x175 16 ท่อน, เสา SHS150 10 ต้น',[('FL2','B'),('FL2','J'),('FL2','C')],8,ALL)
S('ชั้น 2 แนวหน้า: เหล็กแผ่นปิดหน้า (fascia) PL6x450',f"ยาว {Q['fascia']['length_m']} ม. พื้นที่ {Q['fascia']['area_m2']} ตร.ม. ด้านนอกด้านเดียว",[('FL2','FP')],13,EX,note=f"ถอดจากโมเดลได้ {Q['fascia']['kg_6mm']:,.0f} กก. ตรงกับ BOM")
S('ราวกันตก (เสา + ราวบน) และกรอบกระจก','SHS50x50 44 ต้น, CHS48.6 81.5 ม., RHS100x50 กรอบกระจก',[('MISC','HP'),('MISC','HR'),('MISC','GF')],8,ALL,note='ลูกกรง 20 มม. @120 ตามแบบสถาปัตย์ยังไม่อยู่ใน BOM')
S('ชั้น 2 bouldering +6.3: คาน ตง เสา ค้ำ','girder H800x300, ตง 7, เสา 3',[('BD','B'),('BD','J'),('BD','C'),('BD','VB')],8,CL)
S('Co-working +4.2: คาน เสา','คาน 12 ท่อน เสา 4 ต้น',[('CM','B'),('CM','C')],8,CE)
S('สะพาน +4.2 (ทางเดินไปบันไดวน)','คาน 2 ตง 3',[('BR','B'),('BR','J')],8,CE)
S('บันได: แม่บันได ลูกขั้น เสากลางบันไดวน','บันไดกรรไกร + บันไดวน R1.4',[('STAIR','SS'),('STAIR','SB'),('STAIR','SC'),('STAIR','TR')],8,ALL)
add('05','เพลทต่อทั้งหมด (base plate, end plate, fin plate, splice, gusset)','PL6 ถึง PL40 ตาม connections.json',PLATES,'กก.','L',ALL,5,BOM,mat=RATE,psrc=PS)
add('05','สลักเกลียว + anchor bolt',f'anchor {NA} ตัว (M20 ถึง M36) + bolt {NB} ตัว (4.6 / 8.8 / F10T)',NA+NB,'ตัว','L',ALL,5,BOM,note='BOM ไม่นับน้ำหนักน็อตและรอยเชื่อม (ราว 1.5%) ถือว่ารวมในราคาโครงเหล็กต่อ ตร.ม.',st=WAIT)
sp=Q['spiral_stair']; sc=Q['scissor_stair']
add('05','บันไดวนเหล็ก ส่วนกลาง ตัวใหม่',f"R {sp['radius_m']} ม. {sp['treads']} ขั้น กวาด {sp['sweep_deg']} องศา +1.0 ถึง +4.2",1,'ชุด','L',CE,8,MZ,note='น้ำหนักเหล็กอยู่ในรายการบันไดของ BOM แล้ว รายการนี้ไว้นับชุด')
add('05','บันไดกรรไกร ฝั่งผา',f"ช่วงล่าง {sc['lower_flight']['treads']} ขั้น +1.0 ถึง +3.8, ช่วงบน {sc['upper_flight']['treads']} ขั้น +3.8 ถึง +6.3 กว้าง {sc['upper_flight']['width_m']} ม. ชานพัก {sc['landing_m2']} ตร.ม.",1,'ชุด','L',CL,8,MZ,note='น้ำหนักเหล็กอยู่ในรายการบันไดของ BOM แล้ว รายการนี้ไว้นับชุด')
for k,v in Q['guards_m'].items(): add('05',k,'เสา 50x50 @1.5 ม. ราวบน-ล่าง ลูกกรง 20 มม. @120',v,'ม.','L',ALL,8,MZ,note='เสาและราวบนอยู่ใน BOM แล้ว รายการนี้ไว้นับความยาว')
edit('04.14',qty=NA,unit='ตัว',item='สลักเกลียวฝังฐานเสา (anchor bolt) ตามแบบโครงสร้าง',spec='M20 108, M24 32, M27 24, M36 24',src=BOM)
# ---------------- 2. front L2 floor: composite slab on metal deck (structure decision D1); the architectural model draws a 12 mm plate
FA=Q['front_L2_floor_total_m2']+Q['bridge_floor_m2']; fz=Q['front_L2_floor_m2']
fs='โซนผา %.1f ส่วนกลาง %.1f Edge %.1f ปีกยื่น %.1f + สะพาน %.1f ตร.ม.'%(fz['โซนผา'],fz['ส่วนกลาง'],fz['โซน Edge'],fz['ปีกยื่นทิศใต้']+fz['ปีกยื่นทิศเหนือ'],Q['bridge_floor_m2'])
MOC='พาณิชย์ จ.สงขลา ส.ค. 2569'
add('04','แผ่น metal deck 0.9 มม. พื้นชั้น 2 แนวหน้า + สะพาน',fs,FA,'ตร.ม.','L',ALL,8,MZ,st=WAIT,note='แบบโครงสร้างใช้ composite slab 120 มม. แต่โมเดลสถาปัตย์วาดเป็นเหล็กแผ่น 12 มม. ต้องเลือก ยังหาราคาอ้างอิง metal deck ในไทยไม่ได้')
add('04','คอนกรีตทับหน้าพื้นชั้น 2 แนวหน้า (composite slab 120 มม.)',f'{FA:.1f} ตร.ม. x หนาเฉลี่ย 0.09 ม.',FA*0.09,'ลบ.ม.','L',ALL,8,MZ,mat=2597.20,psrc=MOC,st=WAIT)
add('04','ตะแกรง wire mesh พื้นชั้น 2 แนวหน้า','',FA,'ตร.ม.','L',ALL,8,MZ,st=WAIT)
add('10','ผิวพื้นสีแดง 20 มม. ชั้น 2 แนวหน้า + ลูกขั้นบันได','',FA,'ตร.ม.','L',ALL,16,MZ,st=WAIT)
# ---------------- 3. glass, doors, gypsum
G=Q['glass']; SN='snglass.com 1,800-2,200 เฉพาะกระจก'
add('08','กระจกต่อจากหัวกระจกเดิม +3.6 ขึ้นถึงใต้พื้นชั้น 2 (กั้นแอร์)','แนวกระจกหน้า x -1.97 เทมเปอร์ 10 มม.',G['extension_to_deck_m2'],'ตร.ม.','L',ALL,14,MZ,mat=2000,psrc=SN,st=WAIT,note='ยังไม่รวมอุปกรณ์ยึดและกรอบ')
add('08','ผนังกระจกกั้น ส่วนกลาง | Edge บนชั้น 2 แนวหน้า (บานติดตาย)','y 97.56 กว้าง 4.9 ม. สูง 2.1 ม. หักช่องประตู',G['partition_fixed_m2'],'ตร.ม.','L',CE,14,MZ,mat=2000,psrc=SN,st=WAIT)
add('08','ประตูกระจกบานคู่ ไปฝั่ง Edge บนชั้น 2 แนวหน้า','1.6 x 2.1 ม. พร้อมมือจับ',1,'ชุด','L',CE,14,MZ,mat=14287,psrc='homepro.co.th ประตูบานสวิงคู่อะลูมิเนียม 190x205 ซม. (ราคาอ้างอิงใกล้เคียง)',st=WAIT,note='ตรวจว่าซ้ำกับ 08.05 หรือไม่')
add('08','กระจกหลังระแนงคอร์ตต้นไม้ 2 แผง','3.0 x 4.2 ม. ต่อแผง (+4.2 ถึง +8.4)',G['courtyard_screen_glass_m2'],'ตร.ม.','L',CE,14,MZ,mat=2000,psrc=SN,st=WAIT)
edit('08.04',qty=round(by['08.04']['qty']-1.88*2.12,2),note='หักกระจกเดิม 1.88 x 2.12 ม. ที่ถูกแทนด้วยผนังกระจกมีประตู (08.32, 08.33)')
OB='บัญชีราคา สพฐ. ปีงบ 2569 ยิปซัมคร่าวโลหะ 12 มม. 328 + ค่าแรง 97 ต่อหน้า คิด 2 หน้า (ราคาเทียบเคียง)'
add('09','ผนังยิปซัมเหนือแนวกระจก y 97.6 กั้นแอร์ ส่วนกลาง | Edge','จาก +6.3 ถึงท้องจันทัน ยาว 21.9 ม. โครงคร่าวโลหะ 2 หน้า',Q['gypsum_partition_m2_one_face'],'ตร.ม.','L',CE,15,MZ,mat=656,lab=194,psrc=OB,st=WAIT)
# ---------------- 4. lighting, furniture, treadmills
D=Q['downlights']; HP='homepro.co.th ดาวน์ไลท์ LED ติดลอย BEC BILBO-PO 24W สีดำ 329 บาท (เฉพาะโคม)'
add('15','โคม downlight ติดลอย ใต้พื้นชั้น 2 แนวหน้า','ทางเดินหน้า ปีกยื่น และใต้ ribbon',D['under_front_L2'],'ชุด','L',EX,12,MZ,mat=329,psrc=HP,st=WAIT)
add('15','โคม downlight ติดลอย ใต้พื้นชั้น 2 bouldering','6 แถว x 3',D['under_L2_bouldering'],'ชุด','G',CL,12,MZ,mat=329,psrc=HP,st=WAIT)
cut('15.07','ฝ้าชายคาเดิมไม่มีแล้ว แทนด้วยโคมใต้พื้นชั้น 2 แนวหน้า (15.31)')
cut('11.07','ไม่มีฝ้า slope ใต้ทางเดินหน้าแล้ว ท้องพื้นชั้น 2 แนวหน้าเปิดโครงเหล็ก'); cut('11.08','แทนด้วยเหล็กแผ่นปิดหน้า PL6 (05.38)'); cut('12.04','ไม่มีฝ้าชายคาแล้ว สี fascia เหล็กรวมในสีโครงเหล็ก')
by['12.01']['note']='พื้นที่ยังเป็นค่าของแบบ 27 พ.ย. ต้องคิดใหม่จาก BOM'; by['12.01']['status']=WAIT
F=Q['furniture']
add('19','โต๊ะทำงานติดราว ชั้น 2 แนวหน้า',f"{F['desk_size_m'][0]} x {F['desk_size_m'][1]} ม. โซนผา {F['desks_by_zone']['โซนผา']} ส่วนกลาง {F['desks_by_zone']['ส่วนกลาง']} Edge {F['desks_by_zone']['โซน Edge']}",F['desks'],'ตัว','L',ALL,19,MZ,st=WAIT)
add('19','เก้าอี้ ชั้น 2 แนวหน้า','',F['chairs'],'ตัว','L',ALL,19,MZ,st=WAIT)
add('19','เคาน์เตอร์ติดผนังหน้า ชั้น 2 แนวหน้า','4 ช่วง: '+' / '.join(f'{x} ม.' for x in F['counter_lengths'])+' ลึก 0.45 สูง 1.05 ม.',F['counter_length_m'],'ม.','L',ALL,19,MZ,st=WAIT)
add('19','สตูลบาร์ ชั้น 2 แนวหน้า','',F['stools'],'ตัว','L',ALL,19,MZ,st=WAIT)
add('20','ลู่วิ่งไฟฟ้า โซน Edge ข้างเครื่องกรรเชียง','เกรด commercial',Q['treadmills'],'เครื่อง','E',ED,19,MZ,mat=79000,psrc='homepro.co.th HOMEFITTOOLS S9 commercial 79,000 บาท',st=WAIT)
# ---------------- totals, steps, notes
for r in rows: r['total']=round(r['qty']*((r['mat'] or 0)+(r['lab'] or 0)),2) if (r['mat'] or r['lab']) and r['qty'] else (0 if r['chg']=='ตัด' and r['t27'] else None)
for s in B['steps']:
    if s['n']==8:  s['name']='ชั้น 2 แนวหน้า ชั้นลอย บันได ราวกันตก'; s['desc']='โครงชั้น 2 แนวหน้า ชั้น 2 bouldering co-working สะพาน metal deck เทคอนกรีตทับหน้า บันไดกรรไกร บันไดวน ราวกันตก'
    if s['n']==10: s['name']='ผนังเมทัลชีท'; s['desc']='ผนังรอบอาคาร ผนังช่วงต่างระดับ ด้านใน parapet'
    if s['n']==13: s['name']='เหล็กแผ่นปิดหน้า (fascia) ชั้น 2 แนวหน้า'; s['desc']='PL6x450 ยาว 53 ม. ด้านนอก ทำก่อนติดตั้งกระจก (แทนฝ้าใต้ทางเดินหน้าเดิมที่ตัดออก)'
B['assumptions']=[a for a in B['assumptions'] if 'ราคาโครงเหล็ก 4,000' not in a and 'ยังไม่มีแบบโครงสร้าง' not in a]+[
 f'เหล็กโครงสร้างใช้น้ำหนักจาก BOM {TOTAL/1000:.2f} ตัน (แบบโครงสร้าง phase 5 ตามโมเดล mz19) ราคา 4,000 บาท/ตร.ม. คิดบนผัง {AREA:,.0f} ตร.ม. กระจายตามน้ำหนัก เท่ากับ {RATE:.2f} บาท/กก.',
 'ฐานราก เสาเข็ม คานคอดิน ยังเป็นสมมติฐาน แบบโครงสร้างมีเฉพาะเหล็กและ base plate',
 'พื้นชั้น 2 แนวหน้าคิดเป็น composite slab 120 มม. บน metal deck ตามแบบโครงสร้าง (โมเดลสถาปัตย์วาดเหล็กแผ่น 12 มม.)',
 'รายการที่ถอดใหม่จาก mz19 มีเฉพาะชั้น 2 แนวหน้า กระจกและยิปซัมกั้นแอร์ บันได ราว ไฟใต้ชั้น 2 เฟอร์นิเจอร์ชั้น 2 ลู่วิ่ง รายการอื่นใช้ปริมาณของฉบับ 27 พ.ย.']
B['key_mz19']=dict(steel_t=round(TOTAL/1000,2),steel_rate=RATE,front_L2_floor_m2=round(FA,2),takeoff=Q)
json.dump(B,open(os.path.join(H,'boq_mz19.json'),'w'),ensure_ascii=False,indent=1)
tot=lambda f:sum((r[f] or 0) for r in rows)
bi=collections.defaultdict(float); bi27=collections.defaultdict(float)
for r in rows: bi[r['inv']]+=r['total'] or 0; bi27[r['inv']]+=r['t27'] or 0
print('rows',len(rows),'steel kg',TOTAL,'rate',RATE,'total',round(tot('total')),'27Nov',round(tot('t27')),'diff',round(tot('total')-tot('t27')))
print({k:(round(bi[k]),round(bi27[k])) for k in bi})
bt=collections.defaultdict(lambda:[0,0])
for r in rows: bt[r['trade']][0]+=r['total'] or 0; bt[r['trade']][1]+=r['t27'] or 0
for k,v in bt.items():
    if abs(v[0]-v[1])>1: print(' ',k,round(v[0]),round(v[1]),round(v[0]-v[1]))
bs=collections.defaultdict(float)
for r in rows: bs[r['step']]+=r['total'] or 0
c=0
for s in B['steps']: c+=bs[s['n']]; print(s['n'],s['name'],round(bs[s['n']]),round(c))
print(collections.Counter(r['chg'] for r in rows), sum(1 for r in rows if r['qty'] and r['total'] is None))
