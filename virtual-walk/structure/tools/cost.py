# Steel BOQ priced from the S-2000 internal cost table (out/INTERNAL/rates_S2000.csv, NOT in git).
# Writes
#   out/INTERNAL/ActiveSpace_Steel_BOQ_cost.xlsx   internal cost + JV, HQ comparison, full rate table  (git-ignored)
#   out/ActiveSpace_Steel_BOQ.xlsx                  JV quote only (unit rates already include OH&P), no cost columns
# Quantities: out/ActiveSpace_Steel_BOM.xlsx (Members), out/connections.json (plates, bolts, welds, bases),
#             boq/boq_mz19.json (deck take-off, mz19 placeholder, foundation assumptions).
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import paths
import csv, json, os, re, statistics, collections
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

H = os.path.dirname(os.path.abspath(__file__)); OUT = paths.OUT; INT = os.path.join(OUT, 'INTERNAL')
BOQ = os.path.join(H, '..', '..', 'boq', 'boq_mz19.json')
RATES = {r['รหัส']: r for r in csv.DictReader(open(os.path.join(INT, 'rates_S2000.csv'), encoding='utf-8'))}
ECO = paths.ECO
STEEL_T = 77.691                           # full plan; eco: recomputed from the BOM below
WASTE_SEC, WASTE_PL = 0.05, 0.10          # per return prompt ข. [ASSUMED]
CONT, OHP, VAT = 0.05, 0.10, 0.07
_HQ = json.load(open(os.path.join(INT, 'hq_ref.json'))); HQ_COST_T, HQ_MKT_T = _HQ['hq_cost_per_t'], _HQ['hq_market_per_t']

def num(x):
    try: return float(x)
    except (TypeError, ValueError): return None
def rate(code):
    r = RATES[code]; return num(r['ค่าวัสดุ/หน่วย']) or 0.0, num(r['ค่าแรง/หน่วย']) or 0.0
def med(prefix, unit_kg=True):
    rows = [r for k, r in RATES.items() if k.startswith(prefix) and num(r['ค่าแรง/หน่วย'])]
    return statistics.median(num(r['ค่าวัสดุ/หน่วย']) for r in rows), statistics.median(num(r['ค่าแรง/หน่วย']) for r in rows)

# ---------------- quantities
wb = openpyxl.load_workbook(os.path.join(OUT, 'ActiveSpace_Steel_BOM.xlsx'), data_only=True)
sec_kg = collections.defaultdict(float); sec_L = collections.defaultdict(float); grp_L = collections.defaultdict(float)
for r in wb['Members'].iter_rows(min_row=2, values_only=True):
    sec_kg[r[2]] += r[5]; sec_L[r[2]] += r[4] / 1000; grp_L[r[7]] += r[4] / 1000
CN = json.load(open(os.path.join(OUT, 'connections.json')))
pl_kg = sum(p['kg'] for p in CN['parts']); pl_m2 = sum(p['L'] * p['W'] for p in CN['parts'])
pl_by_t = collections.defaultdict(float)
for p in CN['parts']: pl_by_t[round(p['t'] * 1000)] += p['kg']
if ECO: STEEL_T = round((sum(sec_kg.values()) + pl_kg) / 1000, 3)
bolts = CN['summary']['bolt_list']; welds = CN['summary']['welds']; nby = CN['summary']['by_type']
B = json.load(open(BOQ)); K = B['key_mz19']; T = K['takeoff']; RW = {x['id']: x for x in B['rows']}

def dims(s):
    return [float(v) for v in re.findall(r'[\d.]+', s)]
def perim(s):                                  # painted perimeter m/m
    d = dims(s)
    if s.startswith(('H', 'BH')): h, b, tw = d[0], d[1], d[2]; return (2 * h + 4 * b - 2 * tw) / 1000
    if s.startswith('CHS') or s.startswith('RB'): return 3.1416 * d[0] / 1000
    if s.startswith('SHS'): return 4 * d[0] / 1000
    if s.startswith('RHS'): return 2 * (d[0] + d[1]) / 1000
    if s.startswith('PL'): return 2 * d[1] / 1000
    return 0.0

# ---------------- line items: (cat, item, spec, qty, unit, mat, lab, code, qsrc, assumed, note)
L = []
def add(cat, item, spec, qty, unit, mat, lab, code, qsrc, assumed=False, note=''):
    L.append(dict(cat=cat, item=item, spec=spec, qty=round(qty, 2), unit=unit, mat=round(mat, 2), lab=round(lab, 2), code=code, qsrc=qsrc, a=assumed, note=note))

C1, C2, C3, C4, C5, C6, C7, C8, C9, C10, C11 = ('1 เหล็กรีดร้อน H', '2 เหล็ก C ชุบ (แป / girt)', '3 ท่อ เหล็กกลม เหล็กกล่อง', '4 แผ่นเหล็ก',
    '5 สลักเกลียว anchor', '6 สี', '7 เชื่อม UT เกราท์', '8 metal deck + คอนกรีต', '9 เครน ขนส่ง นั่งร้าน', '10 อื่นๆ (ลูกนอนบันได shop drawing)', ('11 ฐานราก ตอม่อ เสาเข็ม (จากแรงปฏิกิริยา eco)' if paths.ECO else '11 ฐานราก ตอม่อ เสาเข็ม (แยก ยังไม่ออกแบบ)'))
STEEL_CATS = [C1, C2, C3, C4, C5, C6, C7, C9, C10]

WF_BIG, WF_MID, H_SMALL = rate('L-S1-05'), rate('L-S1-02'), rate('L-S1-01')
for s in sorted([s for s in sec_kg if s.startswith('H')], key=lambda s: -sec_kg[s]):
    h = dims(s)[0]
    if h >= 400: m, l, c = *WF_BIG, 'L-S1-05'
    elif h >= 244: m, l, c = *WF_MID, 'L-S1-02'
    else: m, l, c = *H_SMALL, 'L-S1-01'
    big = h > 400
    add(C1, f'เหล็ก {s} SS400', f'{sec_L[s]:.1f} ม. {sec_kg[s]:,.0f} กก. + เผื่อ 5%', sec_kg[s] * (1 + WASTE_SEC), 'กก.', m, l, c + (' / X-01' if big else ''),
        'BOM Members', big, 'X-01: ขนาดเกิน WF400 ใช้ราคา WF400 [ASSUMED] ยังไม่มีราคาตลาด H500/H800 (ค้นแล้วไม่พบราคาไทย)' if big else 'ค่าแรง = ประกอบ + ติดตั้ง (ผู้รับเหมาช่วง)')
bm, bl = rate('L-S4-09'); BH_LAB = 4.0
for s in sorted([s for s in sec_kg if s.startswith('BH')], key=lambda s: -sec_kg[s]):     # eco: welded plate I (built-up) frames
    add(C1, f'เหล็กประกอบ {s} SS400 (ตัดแผ่น + เชื่อม 4 แนว ในโรงงาน)', f'{sec_L[s]:.1f} ม. {sec_kg[s]:,.0f} กก. + เผื่อ 5%', sec_kg[s] * (1 + WASTE_SEC), 'กก.', bm, bl + BH_LAB,
        'L-S4-09 / X-18', 'BOM Members', True, f'X-18: ราคาแผ่น 9 มม. + ค่าเชื่อมประกอบ/ดัดตรง +{BH_LAB:.0f} บ./กก. [ASSUMED] รอโรงงานยืนยัน')
cm, cl = med('L-S2'); GALV_C = 3.0
for s in [s for s in sec_kg if s.startswith('C') and not s.startswith('CHS')]:
    add(C2, f'เหล็ก {s} SSC400 ชุบสังกะสี Z275', f'{sec_L[s]:.1f} ม. {sec_kg[s]:,.0f} กก. + เผื่อ 5%', sec_kg[s] * (1 + WASTE_SEC), 'กก.', cm + GALV_C, cl, 'L-S2 median + X-02',
        'BOM Members', True, f'L-S2 median {cm:.2f}+{cl:.0f}; ส่วนต่างชุบ X-02 +{GALV_C:.1f} บ./กก. [ASSUMED]')
tm, tl = rate('HQ-3.18')
for s in sorted([s for s in sec_kg if s[:3] in ('CHS', 'SHS', 'RHS') or s.startswith('RB')], key=lambda s: -sec_kg[s]):
    proxy = s.startswith('CHS') or s.startswith('RB')
    add(C3, f'{s}' + (' SR24' if s.startswith('RB') else ' STK400'), f'{sec_L[s]:.1f} ม. {sec_kg[s]:,.0f} กก. + เผื่อ 5%', sec_kg[s] * (1 + WASTE_SEC), 'กก.', tm, tl,
        'HQ-3.18' + (' / X-03' if proxy else ''), 'BOM Members', proxy, 'X-03: ใช้ราคาเหล็กกล่อง HQ-3.18 เป็นค่าเทียบ [ASSUMED]' if proxy else '')
pm, pl = rate('HQ-3.32')
for s in [s for s in sec_kg if s.startswith('PL')]:
    add(C4, f'แผ่นเหล็ก {s} SS400 ' + ('fascia ชั้น 2' if s == 'PL6x450' else 'ปีก haunch'), f'{sec_kg[s]:,.0f} กก. + เผื่อ 10%', sec_kg[s] * (1 + WASTE_PL), 'กก.', pm, pl, 'HQ-3.32', 'BOM Members')
for t in sorted(pl_by_t):
    add(C4, f'แผ่นเหล็กต่อเชื่อม PL{t}', 'base / end / fin / cap / gusset / stiffener', pl_by_t[t] * (1 + WASTE_PL), 'กก.', pm, pl, 'HQ-3.32', 'connections.json parts')

# bolts
F10T, B88_M20 = 120.0, 949.17 / 10
U_RS = 'https://th.rs-online.com/web/p/hex-bolts/1925601'
for b in bolts:
    d, g, n, Lb = b['d'], b['grade'], b['n'], b['L']
    if b['kind'] == 'anchor':
        m20m, m20l = rate('L-S5-07')
        if d == 20: add(C5, f'Anchor M20x{Lb} SS400 + น็อต + แหวน', 'ฐานเสารอง', n, 'ชุด', m20m, m20l, 'L-S5-07', 'connections.json bolt_list')
        else:
            f = (d / 20) ** 2 * Lb / 500
            add(C5, f'Anchor M{d}x{Lb} SS400 + น็อต 2 + plate washer', 'ฐานเสาหลัก fixed base', n, 'ชุด', m20m * f, m20l * (1 + (d - 20) / 20), 'X-11', 'connections.json bolt_list', True,
                f'X-11: เทียบ L-S5-07 M20x500 ตามน้ำหนักเหล็ก x{f:.2f} [ASSUMED]')
    elif g == 'F10T':
        add(C5, f'HSFG F10T M20x{Lb} ชุด (bolt + nut + 2 washer)', 'end plate moment', n, 'ชุด', F10T, 0, 'X-08', 'connections.json bolt_list', True, 'X-08: ไม่พบราคา F10T [ASSUMED] 120 บ./ชุด')
    elif g == '8.8' and d == 20:
        add(C5, f'Bolt 8.8 M20x{Lb} + nut + washer', 'shear', n, 'ชุด', B88_M20, 0, 'X-10', 'connections.json bolt_list', False, f'RS Thailand M20x70 8.8 949.17/10 (ไม่รวม VAT, ราคาปลีก) {U_RS}')
    else:
        m, _ = rate('HQ-3.33')
        add(C5, f'Bolt {g} M{d}x{Lb} + nut + washer', 'cleat / shear', n, 'ชุด', m, 0, 'HQ-3.33 / X-09', 'connections.json bolt_list', True, 'HQ-3.33 35 บ./ชุด (HQ ก็เป็น [ASSUMED])')
for r in wb['Bolts'].iter_rows(min_row=2, values_only=True):
    if r[0].startswith('turnbuckle'):
        d = int(re.findall(r'M(\d+)', r[0])[0]); add(C5, f'Turnbuckle M{d} + bevel washer + nut', 'rod brace', r[4], 'ชุด', 450 if d == 30 else 250, 0, 'X-10', 'BOM Bolts', True, '[ASSUMED]')

# paint (all non-galvanised steel), epoxy system per S-000 note 5
area = sum(perim(s) * sec_L[s] for s in sec_L if not (s.startswith('C') and not s.startswith('CHS')))
area += 2 * pl_m2
add(C6, 'สี: blast SA2.5 + zinc-rich epoxy 75 µm + epoxy MIO 125 µm + PU finish', f'H ท่อ เหล็กกลม แผ่น (ไม่รวม C ชุบ) {area:,.0f} ตร.ม.', area, 'ตร.ม.', 180, 100, 'X-07', 'BOM Members + connections.json (perimeter x length)', True,
    'X-07: HQ-3.35 105 เป็นสีอัลคิด ไม่ตรงสเปค; epoxy + blast [ASSUMED] 180 + 100')

# welds / UT / grout
cjp = sum(w['L'] for w in welds if w['type'] == 'CJP'); fw = sum(w['L'] for w in welds if w['type'] == 'FW')
add(C7, 'งานเชื่อม fillet + CJP ในโรงงาน', f'fillet {fw:.0f} ม. CJP {cjp:.0f} ม. (รวมในค่าแรงเหล็ก/กก.)', 1, 'งาน', 0, 0, 'L-S1 / L-S2 ค่าแรง', 'connections.json welds', False, 'ค่าแรงประกอบ 10-14 บ./กก. รวมเชื่อมแล้ว')
add(C7, 'ตรวจ UT 100% รอยเชื่อม CJP', f'{cjp:.0f} ม. + shop splice {nby["SP"]} จุด', 1, 'งาน', 0, 25000, 'X-13', 'connections.json welds', True, 'X-13 [ASSUMED] เหมา 25,000')
gv = 0.0
for p in CN['parts']:
    if p['name'] == 'base plate': gv += p['L'] * p['W'] * 0.05
bags = gv * 1.15 / 0.0125
add(C7, 'Non-shrink grout ใต้ base plate 50 มม.', f'{nby["BPF"] + nby["BPP"]} ฐาน {gv:.2f} ลบ.ม. + 15%', bags, 'ถุง 25 กก.', 265 / 1.07, 0, 'X-12', 'connections.json base plates', False,
    'HomePro LANKO 701 25 กก. 265 บ. รวม VAT https://www.homepro.co.th/p/124514')
add(C7, 'ค่าแรงเกราท์ใต้ฐานเสา', '', nby['BPF'] + nby['BPP'], 'ฐาน', 0, 300, 'X-12', 'connections.json', True, '[ASSUMED]')

# deck + concrete + mesh + studs
bd = (12.2 + 1.4) * (74.05 - 68.0); cm2 = (16.66 - 6.76) * (97.45 - 88.45)
if ECO:   # no front L2; walkway x 2.10-6.76 y 95.55-97.45; BD +6.3 = light board floor (not composite)
    areas = [('สะพาน co-working +4.2', (6.76 - 2.10) * (97.45 - 95.55), 'layout.json eco bridge'), ('co-working +4.2', cm2, 'layout.json ขอบคาน CM')]
else: areas = [('ชั้น 2 แนวหน้า', T['front_L2_floor_total_m2'], 'boq/takeoff (mz19)'), ('สะพาน + ชานพัก', T['bridge_floor_m2'] + T['stair_landing_m2'], 'boq/takeoff (mz19)'),
         ('ชั้น 2 bouldering +6.3', bd, 'layout.json ขอบคาน BD'), ('co-working +4.2', cm2, 'layout.json ขอบคาน CM')]
A = sum(a for _, a, _ in areas)
dm, dl = rate('L-D1-01')
for z, a, src in areas:
    add(C8, f'Metal deck 1.2 มม. G300 Z180 ({z})', 'เผื่อ 5%', a * 1.05, 'ตร.ม.', dm, dl, 'L-D1-01', src)
cm_, cl_ = rate('L-R1-04')
add(C8, 'คอนกรีต 280 ksc composite slab 120 มม.', f'{A:.1f} ตร.ม. x 0.09 ม. (หนาเฉลี่ย) + 3%', A * 0.09 * 1.03, 'ลบ.ม.', cm_, cl_, 'L-R1-04', 'พื้นที่ deck', False, 'หนาเฉลี่ยตาม boq mz19 04.32')
mm, ml = rate('HQ-2.30')
add(C8, 'Wire mesh Ø6 @0.20', 'เผื่อทาบ 10%', A * 1.10, 'ตร.ม.', mm, ml, 'HQ-2.30', 'พื้นที่ deck')
studL = sum(grp_L[g] for g in (('CM_B9', 'CM_P', 'BR_B', 'BR_J') if ECO else ('FL2_J', 'FL2_E', 'FL2_W', 'BD_J', 'BD_G', 'CM_B9', 'CM_P', 'BR_B', 'BR_J')))
add(C8, 'Shear stud Ø19x100 ยิงผ่าน deck', f'คาน/ตงใต้พื้น {studL:.0f} ม. @0.30', studL / 0.30, 'ตัว', 30, 15, 'X-14', 'BOM Members', True, 'X-14 ปริมาณและราคา [ASSUMED]')

if ECO:
    U_VIVA = 'https://www.homepro.co.th/p/1109611'
    add(C8, 'พื้น BD +6.3 เบา: ซีเมนต์บอร์ด 20 มม. 120x240 (32 กก./ตร.ม.) บนตงเหล็ก ยึดสกรู + ยาแนวรอยต่อ', f'{bd:.1f} ตร.ม. + เผื่อ 8%', bd * 1.08, 'ตร.ม.',
        861 / 1.07 / 2.88, 120, 'X-19', 'layout.json ขอบคาน BD', True, f'วัสดุ HomePro VIVA 20 มม. 861 บ./แผ่น รวม VAT (100+ แผ่น) {U_VIVA}; ค่าแรง + สกรู 120 บ./ตร.ม. [ASSUMED]')
# crane, transport, scaffold
cr = num(RATES['HQ-3.36']['ค่าแรง/หน่วย'])
add(C9, 'เครน + ขนส่งเหล็ก (HQ-3.36 x 1.5)', f'{STEEL_T:.1f} ตัน 1.8 เท่าของ HQ', 1.5, 'งาน', 0, cr, 'HQ-3.36', 'return prompt ง.1', True, 'ตัวคูณ 1.5 [ASSUMED]')
sm, _ = rate('L-S9-09')
add(C9, 'นั่งร้าน / รถกระเช้า งานสูง +15 ม.', '', 2, 'งาน', sm, 0, 'L-S9-09', 'return prompt ง.1', True, 'x2 ของงานปกติ [ASSUMED]')

# other
tread_eco = 3.1416 * 1.3 ** 2 * 560 / 360 + 3.1416 * 1.9 ** 2 * 180 / 360   # SP1 + SP2
tread = tread_eco if ECO else T['scissor_stair']['upper_flight']['treads'] * 0.85 * 0.27 + T['scissor_stair']['lower_flight']['treads'] * 0.85 * 0.27 + T['stair_landing_m2'] + 3.1416 * 1.4 ** 2 * 220 / 360
tm_, tl_ = rate('HQ-4.22')
add(C10, ('ลูกนอนเหล็กแผ่นพับ บันไดวน SP1 + SP2' if ECO else 'ลูกนอนเหล็กแผ่นเจาะรู บันไดกรรไกร + ชานพัก + บันไดวน'), f'{tread:.1f} ตร.ม. (โครงอยู่ใน BOM)', tread, 'ตร.ม.', tm_, tl_, 'HQ-4.22 / X-15', 'boq/takeoff', True, 'HQ-4.22 เป็นราคาตลาด [ASSUMED] ใน HQ')
add(C10, 'Shop drawing / BIM LOD400 / NC files', 'ทำแล้วในโปรเจกต์นี้ (structure/out)', 1, 'งาน', 0, 0, 'X-17', '-', False, 'ไม่คิดเงิน ถ้าผู้รับเหมาทำเองให้เพิ่ม')

# foundations (assumed quantities from mz19 BOQ)
fq = [('ขุดดินฐานราก', RW['02.02']['qty'], 'ลบ.ม.', 'HQ-1.03'), ('เสาเข็ม I-0.22 ยาว 15 ม. รวมตอก', RW['03.01']['qty'], 'ต้น', 'L-F1-12'),
      ('ตัดหัวเสาเข็ม', RW['03.01']['qty'], 'ต้น', 'L-F1-04'), ('คอนกรีตหยาบ 5 ซม.', RW['04.01']['qty'], 'ลบ.ม.', 'L-R1-02'),
      ('คอนกรีต 280 ksc ฐานราก + ตอม่อ', RW['04.02']['qty'] + RW['04.03']['qty'], 'ลบ.ม.', 'L-R1-04'),
      ('เหล็กเสริม SD40 ฐาน 90 + ตอม่อ 160 กก./ลบ.ม. + 7%', (RW['04.02']['qty'] * 90 + RW['04.03']['qty'] * 160) * 1.07, 'กก.', 'L-R2-05'),
      ('ไม้แบบ ฐาน + ตอม่อ', 150, 'ตร.ม.', 'L-R3-02')]
if ECO:   # pile caps from the final eco frame reactions (service combos, cap weight), same method as the lean study
    import subprocess, tempfile
    C_ = json.load(open(os.path.join(OUT, 'calc.json')))['calc']
    tmp = tempfile.mkdtemp(); sj = os.path.join(tmp, 's.json'); oj = os.path.join(tmp, 'o.json')
    json.dump({'ECO': dict(env={}, kg_grp={}, sizes={}, reactions={k: v['reactions'] for k, v in C_.items() if v.get('reactions')})}, open(sj, 'w'))
    subprocess.run([sys.executable, os.path.join(H, '..', 'out', 'INTERNAL', 'lean_cost.py'), sj, oj], check=True, stdout=subprocess.DEVNULL)
    FD = json.load(open(oj))['rows']['ECO']['fdn']
    CAPS = {2: (1.30, 0.60, 0.60), 3: (1.40, 1.30, 0.70), 4: (1.40, 1.40, 0.70), 6: (2.10, 1.40, 0.80), 8: (2.80, 1.40, 0.90)}
    npile = sum(f['piles'] for f in FD); vcap = sum(CAPS[f['piles']][0] * CAPS[f['piles']][1] * CAPS[f['piles']][2] for f in FD)
    fcap = sum(2 * (CAPS[f['piles']][0] + CAPS[f['piles']][1]) * CAPS[f['piles']][2] for f in FD)
    vexc = sum((CAPS[f['piles']][0] + 0.6) * (CAPS[f['piles']][1] + 0.6) * (CAPS[f['piles']][2] + 0.3) for f in FD)
    nsec = nby['BPP']      # secondary bases (BD / CM / wind posts / ribbon / spirals): 2-pile cap each [ASSUMED]
    npile += 2 * nsec; vcap += nsec * 1.3 * 0.6 * 0.6; fcap += nsec * 2 * 1.9 * 0.6; vexc += nsec * 1.9 * 1.2 * 0.9
    ped = (len(FD) + nsec) * 0.4 * 0.4 * 1.2
    sp_ = f'ฐานโครงหลัก {len(FD)} ฐานจากแรงปฏิกิริยา eco (lean) + ฐานรอง {nsec} ฐาน x 2 ต้น [ASSUMED]'
    fq = [('ขุดดินฐานราก', vexc, 'ลบ.ม.', 'HQ-1.03'), ('เสาเข็ม I-0.22 ยาว 15 ม. รวมตอก (20 ตัน/ต้น)', npile, 'ต้น', 'L-F1-12'), ('ตัดหัวเสาเข็ม', npile, 'ต้น', 'L-F1-04'),
          ('คอนกรีตหยาบ 5 ซม.', vexc / 0.9 * 0.05 * 0.6, 'ลบ.ม.', 'L-R1-02'), ('คอนกรีต 280 ksc ฐานราก + ตอม่อ', vcap + ped, 'ลบ.ม.', 'L-R1-04'),
          ('เหล็กเสริม SD40 ฐาน 90 + ตอม่อ 160 กก./ลบ.ม. + 7%', (vcap * 90 + ped * 160) * 1.07, 'กก.', 'L-R2-05'), ('ไม้แบบ ฐาน + ตอม่อ', fcap + (len(FD) + nsec) * 1.6 * 1.2, 'ตร.ม.', 'L-R3-02')]
    for it, q, u, c in fq:
        m, l = rate(c); add(C11, it, sp_, q, u, m, l, c, 'calc.json reactions', True, 'เสาเข็มรับแรงดึง 5 ตัน และดิน [ASSUMED] รอผลเจาะสำรวจดิน')
else:
  for it, q, u, c in fq:
    m, l = rate(c); add(C11, it, 'ปริมาณจาก boq mz19 (16+16 ฐาน); แบบโครงสร้างมี 43 ฐาน', q, u, m, l, c, 'boq_mz19.json 02-04', True, 'ปริมาณ [ASSUMED] รอออกแบบฐานราก')

for x in L: x['amt'] = x['qty'] * (x['mat'] + x['lab'])
cats = [C1, C2, C3, C4, C5, C6, C7, C8, C9, C10, C11]
sub = {c: sum(x['amt'] for x in L if x['cat'] == c) for c in cats}
steel_sub = sum(sub[c] for c in STEEL_CATS)
mz19_steel = sum(RW[f'05.{i}']['total'] for i in range(31, 45))

# ---------------- workbook writer
RED = Font(color='C00000'); BOLD = Font(bold=True); HDR = PatternFill('solid', fgColor='DDE6F0'); CATF = PatternFill('solid', fgColor='F2F2F2')
NUM = '#,##0.00'; INT0 = '#,##0'
def widths(ws, w):
    for i, v in enumerate(w, 1): ws.column_dimensions[get_column_letter(i)].width = v

def build(path, internal):
    k = 1.0 if internal else (1 + OHP)
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'BOQ'
    title = 'ต้นทุนภายใน (ไม่รวม OH&P)' if internal else f'ราคาเสนอ JV (ราคาต่อหน่วยรวม OH&P {OHP:.0%} แล้ว)'
    ws.append([f'Active Space Hat Yai · BOQ งานโครงสร้างเหล็ก · {title} · ไม่รวม VAT · โมเดล mz19 · 5 ธ.ค. 2569']); ws['A1'].font = BOLD
    ws.append(['ตัวเลขสีแดง = [ASSUMED] ต้องยืนยัน'])
    ws['A2'].font = RED
    hdr = ['ลำดับ', 'รายการ', 'รายละเอียด', 'ปริมาณ', 'หน่วย', 'วัสดุ/หน่วย', 'ค่าแรง/หน่วย', 'รวม/หน่วย', 'จำนวนเงิน', 'รหัสราคา', 'แหล่งปริมาณ', 'หมายเหตุ']
    ws.append(hdr)
    for c in ws[3]: c.font = BOLD; c.fill = HDR
    rows_cat = {}
    for c in cats:
        ws.append([c]); r = ws.max_row; ws.cell(r, 1).font = BOLD
        for j in range(1, 13): ws.cell(r, j).fill = CATF
        first = r + 1; n = 0
        for x in [x for x in L if x['cat'] == c]:
            n += 1; r = ws.max_row + 1
            if internal: item, spec, code, note = x['item'], x['spec'], x['code'], x['note']
            else:                                  # public: no internal rate codes, no internal numbers
                item = re.sub(r' \(HQ-[\d.]+ x [\d.]+\)', '', x['item']); spec = re.sub(r' [\d.]+ เท่าของ HQ', '', x['spec'])
                code = ' / '.join(re.findall(r'X-\d+', x['code'])) or 'S-2000'
                note = ' '.join(['ราคา [ASSUMED] ต้องยืนยัน' if x['a'] else ''] + re.findall(r'https://\S+', x['note'])).strip()
            ws.append([f'{c.split()[0]}.{n:02d}', item, spec, x['qty'], x['unit'], round(x['mat'] * k, 2), round(x['lab'] * k, 2), f'=F{r}+G{r}', f'=D{r}*H{r}',
                       code, x['qsrc'], note])
            for j in (4, 6, 7, 8, 9): ws.cell(r, j).number_format = NUM
            if x['a']:
                for j in (4, 6, 7): ws.cell(r, j).font = RED
        last = ws.max_row
        ws.append(['', f'รวม {c}', '', '', '', '', '', '', f'=SUM(I{first}:I{last})']); r = ws.max_row
        ws.cell(r, 2).font = BOLD; ws.cell(r, 9).font = BOLD; ws.cell(r, 9).number_format = NUM; rows_cat[c] = r
    widths(ws, [7, 46, 40, 11, 9, 11, 11, 11, 14, 18, 26, 60]); ws.freeze_panes = 'D4'

    s = wb.create_sheet('สรุป'); s.append(['สรุปราคาแยกหมวด', '', 'ไม่รวม VAT']); s['A1'].font = BOLD
    s.append(['หมวด', 'จำนวนเงิน', 'บาท/ตันเหล็ก']); [setattr(c, 'font', BOLD) for c in s[2]]
    srow = {}
    for c in cats:
        s.append([c, f"=BOQ!I{rows_cat[c]}", f'=B{s.max_row + 1}/{STEEL_T}']); srow[c] = s.max_row
    r0 = s.max_row
    st = '+'.join(f'B{srow[c]}' for c in STEEL_CATS)
    s.append(['ก. งานเหล็ก (หมวด 1-7, 9, 10)', f'={st}', f'=B{r0 + 1}/{STEEL_T}'])
    s.append(['ข. รวมงานเหล็ก + deck/คอนกรีต (ก + หมวด 8)', f'=B{r0 + 1}+B{srow[C8]}', f'=B{r0 + 2}/{STEEL_T}'])
    s.append(['ค. รวมทั้งหมด รวมฐานราก (ข + หมวด 11)', f'=B{r0 + 2}+B{srow[C11]}', f'=B{r0 + 3}/{STEEL_T}'])
    s.append([]); s.append(['ค่าเผื่อ / ภาษี', 'อัตรา']); s[f'A{s.max_row}'].font = BOLD
    s.append(['Contingency', CONT]); rc = s.max_row
    s.append(['VAT', VAT]); rv = s.max_row
    if internal: s.append(['OH&P (ราคาเสนอ JV) [ASSUMED]', OHP]); ro = s.max_row
    s.append([])
    s.append(['ราคารวม', 'ก. งานเหล็ก', 'ข. + deck', 'ค. + ฐานราก']); [setattr(c, 'font', BOLD) for c in s[s.max_row]]
    def line(lbl, f):
        s.append([lbl] + [f.format(c=f'B{r0 + i}') for i in (1, 2, 3)])
        for j in (2, 3, 4): s.cell(s.max_row, j).number_format = INT0
    if internal:
        line('ต้นทุน (ก่อนเผื่อ)', '={c}')
        line('ต้นทุน + contingency + VAT', f'={{c}}*(1+B{rc})*(1+B{rv})')
        line('ราคาเสนอ JV = ต้นทุน + OH&P + contingency + VAT', f'={{c}}*(1+B{ro})*(1+B{rc})*(1+B{rv})')
        line('ราคาเสนอ JV บาท/ตันเหล็ก', f'={{c}}*(1+B{ro})*(1+B{rc})*(1+B{rv})/{STEEL_T}')
    else:
        line('ราคาเสนอ JV (รวม OH&P ก่อนเผื่อ)', '={c}')
        line('ราคาเสนอ JV + contingency + VAT', f'={{c}}*(1+B{rc})*(1+B{rv})')
        line('บาท/ตันเหล็ก (รวม contingency + VAT)', f'={{c}}*(1+B{rc})*(1+B{rv})/{STEEL_T}')
    for rr in range(3, r0 + 4):
        s.cell(rr, 2).number_format = INT0; s.cell(rr, 3).number_format = INT0
    if internal:
        s.append([]); s.append(['เทียบ S-2000 HQ (บาท/ตัน ก่อน contingency / OH&P / VAT)']); s[f'A{s.max_row}'].font = BOLD
        s.append(['ActiveSpace งานเหล็ก (ก.)', f'=C{r0 + 1}', 'ActiveSpace สูงกว่า']); ra = s.max_row
        s.append(['HQ ต้นทุน (44.1 ตัน รวมสี ขนส่ง เครน)', HQ_COST_T, f'=B{ra}/B{ra + 1}-1'])
        s.append(['HQ ราคาตลาด', HQ_MKT_T, f'=B{ra}/B{ra + 2}-1'])
        for rr in range(s.max_row - 2, s.max_row + 1): s.cell(rr, 2).number_format = INT0; s.cell(rr, 3).number_format = '0.0%'
    s.append([]); s.append([f'น้ำหนักเหล็กตาม BOM {STEEL_T} ตัน (ไม่รวมเผื่อเศษ) · เผื่อเศษ H/C/ท่อ 5% แผ่น 10% [ASSUMED] · หมวด 11 ปริมาณ [ASSUMED]'])
    widths(s, [52, 18, 18, 18])

    m = wb.create_sheet('เทียบ mz19')
    m.append(['เทียบกับ BOQ mz19 (placeholder 4,000 บาท/ตร.ม. x 1,100 ตร.ม. = 56.63 บ./กก., ไม่รวม VAT OH&P)']); m['A1'].font = BOLD
    m.append(['รายการ', 'mz19 placeholder', 'ใหม่', 'ส่วนต่าง บาท', 'ส่วนต่าง %']); [setattr(c, 'font', BOLD) for c in m[2]]
    m.append(['งานโครงสร้างเหล็ก 05.31-05.44 (77.69 ตัน)', mz19_steel, f"='สรุป'!B{r0 + 1}", '=C3-B3', '=D3/B3'])
    d19 = sum((RW[i]['qty'] or 0) * (RW[i]['mat'] or 0) for i in ('04.31', '04.32', '04.33'))
    m.append(['deck + คอนกรีต + mesh ชั้น 2 แนวหน้า (04.31-04.33, mz19 มีราคาเฉพาะคอนกรีต)', d19, f"='สรุป'!B{srow[C8]}", '=C4-B4', '=D4/B4'])
    m.append(['หมายเหตุ', 'mz19 ไม่มีราคา: deck, mesh, สี 12.01, anchor 04.14, bolt 05.45, บันได 05.46-47; ราคาใหม่รวมรายการเหล่านี้ในงานเหล็กแล้ว'])
    for rr in (3, 4):
        for j in (2, 3, 4): m.cell(rr, j).number_format = INT0
        m.cell(rr, 5).number_format = '0.0%'
    m.append(['ใหม่: ' + ('ต้นทุน S-2000 ไม่รวม contingency OH&P VAT' if internal else 'ราคาเสนอ JV รวม OH&P 10% ไม่รวม contingency VAT')])
    widths(m, [70, 18, 18, 18, 12])

    if internal:
        rt = wb.create_sheet('ราคาต่อหน่วย')
        cols = list(next(iter(RATES.values())).keys()); rt.append(cols)
        for c in rt[1]: c.font = BOLD; c.fill = HDR
        for r in RATES.values(): rt.append([num(r[c]) if c in ('ค่าวัสดุ/หน่วย', 'ค่าแรง/หน่วย', 'รวม/หน่วย') and num(r[c]) is not None else r[c] for c in cols])
        widths(rt, [10, 26, 60, 8, 12, 12, 12, 8, 30, 60]); rt.freeze_panes = 'A2'
    wb.save(path)

os.makedirs(INT, exist_ok=True)
build(os.path.join(INT, 'ActiveSpace_Steel_BOQ_cost.xlsx'), True)
build(os.path.join(INT if ECO else OUT, 'ActiveSpace_Steel_BOQ.xlsx'), False)   # eco JV quote kept local until Surf approves a push

f = (1 + CONT) * (1 + VAT)
res = dict(cost_sub=sub, steel_sub=steel_sub, deck=sub[C8], fdn=sub[C11], mz19_steel=mz19_steel, deck_m2=A, paint_m2=area,
           cost_t=steel_sub / STEEL_T, jv_steel=steel_sub * (1 + OHP) * f, jv_t=steel_sub * (1 + OHP) * f / STEEL_T,
           assumed=sorted({x['code'] for x in L if x['a']}))
json.dump(res, open(os.path.join(INT, 'cost_summary.json'), 'w'), ensure_ascii=False, indent=1, default=float)
for c in cats: print(f'{c:45s} {sub[c]:>14,.0f}')
print(f"steel {steel_sub:,.0f} = {steel_sub / STEEL_T:,.0f}/t | +deck {steel_sub + sub[C8]:,.0f} | +fdn {steel_sub + sub[C8] + sub[C11]:,.0f}")
print(f"JV steel incl cont+VAT {res['jv_steel']:,.0f} = {res['jv_t']:,.0f}/t ; mz19 steel {mz19_steel:,.0f}; deck {A:.1f} m2 paint {area:.0f} m2")
