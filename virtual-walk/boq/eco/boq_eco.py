# Economy-plan BOQ (Surf, 5 Dec 2026). Starts from the mz19 BOQ (boq/boq_mz19.json) and builds three priced versions with
# one price book, so the comparison only shows design changes:
#   full    = mz19 as designed (front L2, scissor stair, central spiral R1.4) + full steel BOM (structure/out)
#   pre     = eco design with the full-plan member sizes (eco before lean, structure commit d00365b layout)
#   eco     = eco design, lean set V12 (structure/out_eco, 59.66 t)
# Price book, in order: S-2000 internal cost (structure/out/INTERNAL/rates_S2000.csv) where a line matches, else the price
# already in the mz19 BOQ (Surf 28 Nov / provincial and OBEC tables), else market price with source (INTERNAL/market_prices.json).
# All prices THB excluding VAT. Outputs with prices go to boq/eco/INTERNAL (git-ignored). No prices in this file.
import csv, json, math, os, re, sys, subprocess, collections, statistics
import openpyxl
H = os.path.dirname(os.path.abspath(__file__)); V = os.path.join(H, '..', '..'); ST = os.path.join(V, 'structure')
sys.path.insert(0, os.path.join(ST, 'tools')); import fdn
INT = os.path.join(H, 'INTERNAL'); os.makedirs(INT, exist_ok=True)
B = json.load(open(os.path.join(H, '..', 'boq_mz19.json')))
RATES = {r['รหัส']: r for r in csv.DictReader(open(os.path.join(ST, 'out', 'INTERNAL', 'rates_S2000.csv'), encoding='utf-8'))}
MKT = {}
for f in ('market_prices.json',):
    p = os.path.join(INT, f)
    if os.path.exists(p): MKT.update({x['id']: x for x in json.load(open(p))})
num = lambda x: float(re.sub(r'[^\d.\-]', '', str(x)) or 0) if x not in (None, '') else 0.0
def rate(code): r = RATES[code]; return num(r['ค่าวัสดุ/หน่วย']), num(r['ค่าแรง/หน่วย'])
INV = B['investors']; T = B['trades']; OK, WAIT = 'ตามที่ตกลง', 'รอยืนยัน'
S2K = 'S-2000 ต้นทุนภายใน'

# ------------------------------------------------------------------ price book: S-2000 codes per BOQ line
# (code, factor, note). factor scales the S-2000 unit to the BOQ unit.
PB_S2K = {
    '01.01': ('HQ-1.01', 0.4, 'งานวางผังของ HQ x 0.4 (ไม่รวมป้าย รั้ว)'), '01.05': ('HQ-1.02', 0.45, 'HQ รวมนั่งร้าน เครื่องจักร ขนส่ง; คิดเฉพาะสำนักงานสนาม น้ำไฟ 45%'),
    '02.02': ('HQ-1.03', 1, ''), '02.03': ('L-F1-01', 1, 'งานถม S-2000'), '02.04': ('L-F1-11', 1, ''),
    '03.01': ('L-F1-12', 1, 'รวมค่าตอก'), '03.03': ('L-F1-04', 1, ''),
    '04.01': ('L-R1-02', 1, ''), '04.02': ('L-R1-04', 1, '280 ksc'), '04.03': ('L-R1-04', 1, ''), '04.04': ('L-R1-04', 1, ''), '04.05': ('L-R1-04', 1, ''),
    '04.06': ('L-R1-04', 1, ''), '04.07': ('L-R1-04', 1, ''), '04.08': ('HQ-2.28', 1, 'metal deck 0.9 มม.'), '04.09': ('L-R2-05', 1, ''), '04.10': ('HQ-2.30', 1, ''),
    '04.11': ('L-R3-02', 1, ''), '04.31': ('HQ-2.28', 1, 'metal deck 0.9 มม.'), '04.33': ('HQ-2.30', 1, ''), '04.32': ('L-R1-04', 1, ''), '04.14': ('L-S5-07', 1, 'anchor M20 x 500 (ขนาดอื่นอยู่ในงานเหล็ก 05.68)'),
    '05.25': ('HQ-4.33', 1, ''), '05.26': ('HQ-4.33', 1, ''), '05.49': ('HQ-4.33', 1, ''), '05.52': ('HQ-4.33', 1, ''),
    '05.48': ('HQ-4.33', 1, ''), '05.50': ('HQ-4.33', 1, ''), '05.51': ('HQ-4.33', 1, ''),
    '06.03': ('HQ-4.01', None, 'ฉนวน PU: ส่วนต่าง HQ-4.01 (เมทัลชีท+PU) ลบ HQ-4.02 (เมทัลชีท)'),
    '06.04': ('HQ-4.03', 1, ''), '06.05': ('HQ-4.03', 1, ''), '06.09': ('HQ-4.04', 1, ''), '06.10': ('HQ-4.04', 1, ''),
    '08.05': ('HQ-4.29', 1, 'ประตูกระจกกรอบอลูมิเนียมบานคู่'), '08.06': ('HQ-4.27', 1, ''), '08.07': ('HQ-4.27', 1, ''),
    '09.02': ('HQ-4.09', 1, ''), '09.03': ('HQ-4.11', 1, ''), '09.31': ('HQ-4.14', 1, 'ยิปซัม 2 ด้าน'),
    '10.02': ('HQ-4.18', 1, ''), '10.03': ('HQ-4.12', 1, ''), '10.04': ('HQ-4.05', 1, 'membrane PU'), '10.05': ('HQ-4.17', 1, 'แกรนิตโต้ 60x60 [รอยืนยัน วัสดุ]'),
    '10.06': ('HQ-4.32', 1, ''), '11.05': ('HQ-4.24', 1, ''), '11.06': ('HQ-4.23', 1, ''),
    '12.02': ('HQ-4.31', 1, ''), '12.03': ('HQ-4.31', 1, ''),
    '13.01': ('HQ-6.03', 1, 'ราคาเฉลี่ยสุขภัณฑ์ต่อชุด'), '13.02': ('HQ-6.03', 1, ''), '13.03': ('HQ-6.03', 1, ''),
    '14.01': ('HQ-6.01', None, 'ระบบประปา สุขาภิบาล ต่อ ตร.ม. ห้องน้ำ + ส่วนกลาง'), '14.04': ('HQ-6.05', 1, '+ ปั๊ม HQ-6.07'), '14.05': ('HQ-6.02', 1, 'ถังบำบัด บ่อพัก ระบบระบาย'),
    '15.17': ('HQ-5.02', 1, ''), '17.02': ('HQ-5.04', None, 'ต่อ ตร.ม. พื้นที่อาคาร'), '17.04': ('HQ-5.05', None, 'LAN CCTV ต่อ ตร.ม.'),
    '19.13': ('HQ-4.34', 0.6, 'ป้ายตัวอักษร x 0.6 (ขนาดเล็กกว่า)'), '21.01': ('HQ-4.32', 1, ''), '21.03': ('HQ-4.35', None, 'จัดสวน ต่อ ตร.ม.'),
}
AREA_BLDG = 1100.0; AREA_WET = 88.4 + 176.6           # toilets + central zone, for the per-m2 plumbing line
def s2k_price(i, r):
    code, f, note = PB_S2K[i]; m, l = rate(code)
    if i == '06.03': m2, l2 = rate('HQ-4.02'); m, l = m - m2, l - l2
    elif i == '14.01': m, l = m * AREA_WET / r['qty'], l * AREA_WET / r['qty']                     # per-m2 rate spread over the points
    elif i == '14.04': m3, l3 = rate('HQ-6.07'); m, l = m + m3, l + l3
    elif i in ('17.02', '17.04'): m, l = m * AREA_BLDG, l * AREA_BLDG
    elif i == '21.03': m, l = m / 15.0, l / 15.0                                                   # HQ job ~15 m2 planter -> per m2 [ASSUMED]
    else: m, l = m * f, l * f
    return round(m, 2), round(l, 2), f'{S2K} {code}' + (f' · {note}' if note else '')

# ------------------------------------------------------------------ steel by category (S-2000 rates, as structure/tools/cost.py)
def sec_rate(s):
    d = [float(v) for v in re.findall(r'[\d.]+', s)]
    if s.startswith('BH'): m, l = rate('L-S4-09'); return m, l + 4.0, 1.05
    if s.startswith('H'): c = 'L-S1-05' if d[0] >= 400 else ('L-S1-02' if d[0] >= 244 else 'L-S1-01'); m, l = rate(c); return m, l, 1.05
    if s.startswith('C') and not s.startswith('CHS'):
        rows = [r for k, r in RATES.items() if k.startswith('L-S2') and num(r['ค่าแรง/หน่วย'])]
        return statistics.median(num(r['ค่าวัสดุ/หน่วย']) for r in rows) + 3.0, statistics.median(num(r['ค่าแรง/หน่วย']) for r in rows), 1.05
    if s.startswith('PL'): m, l = rate('HQ-3.32'); return m, l, 1.10
    m, l = rate('HQ-3.18'); return m, l, 1.05
CAT = [('05.61', 'โครงหลัก: เสา จันทัน haunch เสารับลม', ('MAIN',), 5, 'ทั้งอาคาร'), ('05.62', 'แปหลังคา girt ผนัง sag rod eave strut', ('ROOF', 'WALL'), 6, 'ทั้งอาคาร'),
       ('05.63', 'ค้ำยัน rod / strut / CHS X-brace', ('BRACE',), 5, 'ทั้งอาคาร'), ('05.64', 'โครงริบบิ้นหน้า: คานขอบ แขนยื่น เสา', ('RIB',), 13, 'ภายนอก'),
       ('05.65', 'ชั้น 2 bouldering +6.3: คาน ตง เสา ค้ำ', ('BD',), 8, 'โซนผา'), ('05.66', 'Co-working +4.2 + สะพาน: คาน ตง เสา', ('CM', 'BR'), 8, 'ส่วนกลาง'),
       ('05.67', 'บันได + ราว กรอบกระจก', ('STAIR', 'MISC'), 8, 'ทั้งอาคาร'), ('05.69', 'ชั้น 2 แนวหน้า: คาน ตง เสา fascia', ('FL2',), 8, 'ทั้งอาคาร')]
def steel(out_dir, layout=None):
    """category -> (kg, cost) from the BOM (or from a layout.json without connections, scaled for plates/bolts)."""
    if layout is None:
        wb = openpyxl.load_workbook(os.path.join(out_dir, 'ActiveSpace_Steel_BOM.xlsx'), data_only=True)
        M = [(r[2], r[5], r[6]) for r in wb['Members'].iter_rows(min_row=2, values_only=True) if r[0] and 'guard' not in (r[8] or '')]   # guards: per metre in 05.25 / 05.26
    else:
        M = [(m['sec'], m['kg'], m['sys']) for m in json.load(open(layout))['members'] if 'guard' not in m['role']]
    kg = collections.defaultdict(float); cost = collections.defaultdict(float); secs = collections.defaultdict(set)
    for s, k, sy in M:
        m, l, w = sec_rate(s); kg[sy] += k; cost[sy] += k * w * (m + l); secs[sy].add(s)
    return kg, cost, secs
CS = {p: json.load(open(os.path.join(ST, d, 'INTERNAL', 'cost_summary.json'))) for p, d in (('full', 'out'), ('eco', 'out_eco'))}
def extras(p):   # plates+bolts+welds/UT/grout, paint, crane, treads from cost.py
    c = CS[p]['cost_sub']; g = lambda k: next(v for kk, v in c.items() if kk.startswith(k))
    return dict(conn=g('4 ') + g('5 ') + g('7 '), paint=g('6 '), crane=g('9 '), tread=g('10 '), paint_m2=CS[p]['paint_m2'])

# ------------------------------------------------------------------ eco take-off (model/eco, structure/out_eco, ECO_SPEC.md)
RIB_GYP = 191.9                                   # ribbon bulkhead: underside + sides 0.6 m + top on the two outdoor ends only (ribbon_eco.py total_gyp_m2, eco12)
AC_HEAD = 35.03                                   # gypsum head wall on grid 5, co-working AC, glass head / facade soffit to the roof (fitout_eco.py ac_head_wall_m2, eco13)
SOFFIT = 134.7                                    # front facade soffit under the upper wall, plan area measured in model/eco (eco13), was not priced
RIB_OUT = (67.75 - 66.10 + 119.10 - 117.25) * 2.0 # the two ends outside the gable walls, width ~2.0 m [ASSUMED]
PARAPET_OUT = 166 * 1.4                           # outer parapet faces above the roof line (06.12 length x 1.4 m)
_G = json.load(open(os.path.join(V, 'design', 'ac_geo_eco.json')))
WALL_INS = {z: round(sum(v for k, v in _G.items() if k.startswith(z + '|') and k.endswith('|opaque') and '|G5|' not in k), 1) for z in 'SN'}  # Surf 8 Dec
OPAL_UP = 0.3                                     # [ASSUMED] IR opal over clear PC, material share; replace with the supplier quote
TOILET_AAC = 113.0                               # [ASSUMED] share of 09.01 (251.1 m2) that is toilets / wash rooms, rest -> C75 gypsum
F = {p: fdn.quantities(os.path.join(ST, d)) for p, d in (('full', 'out'), ('eco', 'out_eco'))}
F['pre'] = F['eco']                               # same main-frame pile count in the lean study (72 piles both)

def build(plan):
    rows = []
    for r0 in B['rows']:
        r = dict(r0); r.update(chg='คงเดิม', old_spec='', old_qty=r0['qty'])
        if r0['chg'] == 'ตัด': continue
        rows.append(r)
    by = {r['id']: r for r in rows}
    def cut(i, why):
        r = by[i]; r['qty'] = 0; r['chg'] = 'ตัด'; r['note'] = why
    def edit(i, why, **k):
        r = by[i]; r['old_spec'] = f"{r['item']} | {r['spec']} | {r['qty']} {r['unit']}"; r.update(k); r['chg'] = 'แก้'; r['note'] = why
        r['status'] = k.get('status', WAIT)
    seq = collections.Counter()
    def add(t, item, spec, qty, unit, inv, zone, step, src, i=None, price=None, note='', st=WAIT):
        seq[t] += 1; i = i or f'{t}.{70 + seq[t]:02d}'
        r = dict(id=i, t=t, trade=T[t], item=item, spec=spec, qty=round(qty, 2), unit=unit, mat=None, lab=None, inv=inv, investor=INV[inv], status=st,
                 zone=zone, src=src, psrc='', note=note, step=step, chg='ใหม่', old_spec='', old_qty=None, price=price)
        k = max((j for j, x in enumerate(rows) if x['t'] == t), default=len(rows) - 1) + 1; rows.insert(k, r); by[i] = r; return r
    # ---- steel: estimate rows 05.31-05.45 -> category rows priced at S-2000 rates
    for i in [f'05.{k}' for k in range(31, 46)]: by[i]['qty'] = 0; by[i]['chg'] = 'แทน'
    out_dir = os.path.join(ST, 'out' if plan == 'full' else 'out_eco')
    if plan == 'pre':
        lay = os.path.join(INT, 'eco_prelean_layout.json')
        if not os.path.exists(lay):
            open(lay, 'w').write(subprocess.run(['git', '-C', V, 'show', 'd00365b:virtual-walk/structure/out_eco/layout.json'], capture_output=True, text=True, check=True).stdout)
        kg, cost, secs = steel(None, lay); kg_e, _, _ = steel(os.path.join(ST, 'out_eco')); fx = sum(kg.values()) / sum(kg_e.values())
        X = {k: v * (fx if k != 'paint_m2' else fx) for k, v in extras('eco').items()}
    else:
        kg, cost, secs = steel(out_dir); X = extras('full' if plan == 'full' else 'eco')
    for cid, name, sys_, step, zone in CAT:
        k = sum(kg[s] for s in sys_); c = sum(cost[s] for s in sys_)
        if cid == '05.67': c += X['tread']
        if k < 1: continue
        ss = sorted(set().union(*[secs[s] for s in sys_]))
        add('05', name, ', '.join(ss[:6]) + (' ...' if len(ss) > 6 else ''), k, 'กก.', 'L', zone, step, 'BOM เหล็ก ' + ('structure/out' if plan == 'full' else 'structure/out_eco'),
            i=cid, price=(round(c / k, 2), 0.0, f'{S2K} ราคาต่อหน้าตัด (L-S1 / L-S2 / L-S4 / HQ-3) + เผื่อเศษ 5%' + (' + ลูกนอนบันได' if cid == '05.67' else '')), st=OK)
    pk = sum(kg.values()) * 0.053 if plan == 'pre' else None
    add('05', 'เพลทต่อ สลักเกลียว anchor เชื่อม UT เกราท์', 'ตาม connections.json', 1, 'งาน', 'L', 'ทั้งอาคาร', 5, 'connections.json', i='05.68',
        price=(round(X['conn'], 2), 0.0, f'{S2K} (หมวด 4 5 7 ของ cost.py)' + (' ประมาณตามน้ำหนัก' if plan == 'pre' else '')), st=OK)
    edit('12.01', 'คิดจากพื้นที่ผิวจริงของ BOM', spec='blast SA2.5 + zinc-rich epoxy + MIO + PU', qty=X['paint_m2'],
         price=(round(X['paint'] / X['paint_m2'], 2), 0.0, f'{S2K} X-07 (epoxy 180 + ค่าแรง 100)'), status=OK)
    by['12.01']['chg'] = 'แก้' if plan != 'full' else 'คงเดิม'
    by['01.06']['price'] = (round(X['crane'], 2), 0.0, f'{S2K} HQ-3.36 x 1.5 + นั่งร้าน L-S9-09 x 2')
    # ---- foundations from reactions (fdn.py), same method all plans
    Q = F[plan]; mz = by['04.09']; rest_rb = 17990.36 - 12.29 * 90 - 7.39 * 160; rest_form = 511.5 - 131.0; rest_lean = 7.68 - 1.07
    fs = f"ฐานโครงหลัก {Q['n_main']} ฐาน {Q['piles_main']} ต้น + ฐานรองมีเข็ม {Q['n_sec_piled']} ฐาน + ฐานเสาในผนังเข็มเดี่ยว {Q.get('n_sec_pile1', 0)} ฐาน + ฐานรองบนคานคอดิน {Q['n_sec_pad']} ฐาน"
    for i, q, sp in (('02.02', Q['exc_m3'], fs), ('03.01', Q['piles'], fs), ('03.03', Q['piles'], ''), ('04.02', Q['cap_m3'], fs), ('04.03', Q['ped_m3'], 'ตอม่อ 0.4x0.4 สูง 1.2 ม.'),
                     ('04.01', rest_lean + Q['lean_m3'], 'ฐานราก + คาน'), ('04.09', rest_rb + Q['rebar_kg'], mz['spec']), ('04.11', rest_form + Q['form_m2'], 'ฐานราก ตอม่อ ข้างคาน ขอบพื้น')):
        r = by[i]; r['old_spec'] = f"{r['spec']} | {r['qty']} {r['unit']}"; r['qty'] = round(q, 2); r['spec'] = sp; r['chg'] = 'แก้'
        r['note'] = 'จากแรงปฏิกิริยาโครงสร้าง (fdn.py) เข็มรับแรงดึง 5 ตัน [ASSUMED] รอผลเจาะดิน'
    by['04.14']['qty'] = 0; by['04.14']['chg'] = 'แก้'; by['04.14']['note'] = 'anchor ทั้งหมดอยู่ในงานเหล็ก 05.68 (connections.json)'
    by['03.02']['qty'] = 0; by['03.02']['note'] = 'รวมในราคาเข็ม 03.01 (S-2000 L-F1-12 รวมตอก)'; by['03.02']['chg'] = 'แก้'
    # electrical: landowner scope as an allowance of 15 % of the landowner budget (Surf): set in finish()
    for i in ('15.01', '15.02', '15.05', '15.06', '15.08', '15.11', '15.13', '15.14', '15.15', '15.16', '15.17', '15.31'):
        if i in by: by[i]['elec_allow'] = True
    if plan == 'full': return rows
    # ================================================================== eco changes (pre + eco)
    for i, why in (('04.31', 'ไม่มีชั้น 2 แนวหน้า'), ('04.32', 'ไม่มีชั้น 2 แนวหน้า'), ('04.33', 'ไม่มีชั้น 2 แนวหน้า'), ('05.46', 'ไม่มีบันไดวน R1.4 กลาง'),
                   ('05.47', 'ไม่มีบันไดกรรไกร ใช้บันไดวนเดิมในโซนผา (SP1)'), ('05.48', 'ไม่มีบันไดกรรไกร'), ('05.50', 'ไม่มีชั้น 2 แนวหน้า'), ('05.51', 'ไม่มีชั้น 2 แนวหน้า'),
                   ('08.31', 'ไม่มีชั้น 2 แนวหน้า กระจกจบใต้ริบบิ้น'), ('08.32', 'ไม่มีชั้น 2 แนวหน้า'), ('08.33', 'ไม่มีชั้น 2 แนวหน้า'), ('10.31', 'ไม่มีชั้น 2 แนวหน้า'),
                   ('15.31', 'ไม่มีชั้น 2 แนวหน้า แทนด้วยโคมใต้ริบบิ้น'), ('19.31', 'ไม่มีชั้น 2 แนวหน้า'), ('19.32', 'ไม่มีชั้น 2 แนวหน้า'), ('19.33', 'ไม่มีชั้น 2 แนวหน้า'), ('19.34', 'ไม่มีชั้น 2 แนวหน้า')):
        if i in by: cut(i, why)
    add('05', 'บันไดวน SP1 โซนผา +1.0 ถึง +6.3 (เดิม)', 'R 1.3 ม. 26 ขั้น กวาด 560 องศา เสากลาง CHS165', 1, 'ชุด', 'L', 'โซนผา', 8, 'model/eco', note='น้ำหนักเหล็กอยู่ใน 05.67 รายการนี้ไว้นับชุด', st=OK)
    add('05', 'บันไดวน SP2 ขึ้น co-working +1.0 ถึง +4.2 (เดิม)', 'R 1.9 ม. 16 ขั้น กวาด 180 องศา', 1, 'ชุด', 'L', 'ส่วนกลาง', 8, 'model/eco', note='น้ำหนักเหล็กอยู่ใน 05.67 รายการนี้ไว้นับชุด', st=OK)
    # railings (7 Dec 2026): lengths of the guard runs in structure/out_eco (posts, top + bottom rail, RB16 infill @110);
    # their steel is left out of 05.67 so the railing is priced once, per metre
    GLN = collections.defaultdict(float)
    for m in json.load(open(os.path.join(ST, 'out_eco', 'layout.json')))['members']:
        if m['pre'] == 'HR' and 'guard' in m['role'] and 'bottom' not in m['role']:
            GLN['deck' if '0.84' in m['role'] else 'mezz'] += math.dist(m['p0'], m['p1'])   # 0.84: deck + SP1 head landing
    for i, q, why in (('05.25', GLN['mezz'], 'ขอบชั้นลอยด้านตะวันตก + ใต้ ทางเดิน หลังคาห้องน้ำ ตามโครงสร้าง out_eco (เสา SHS50 ราวบน-ล่าง CHS48.6 ซี่ RB16 @110)'),
                      ('05.49', 0, 'รวมใน 05.25'), ('05.26', GLN['deck'], 'ขอบชั้นปีนผาด้านตะวันตก เหนือ ตะวันออก + ชานพักบันไดวน สูง 0.84 ตามโครงสร้าง out_eco'), ('05.52', 0, 'รวมใน 05.26')):
        r = by[i]; r['qty'] = round(q, 2); r['chg'] = 'แก้'; r['note'] = why
    # cladding: Colorbond white 0.47 (walls) + Zincalume 0.42 (parapets and gable above the roof line, both faces)
    for i in [f'07.0{k}' for k in range(1, 9)]: by[i]['old_spec'] = f"{by[i]['item']} | {by[i]['qty']} ตร.ม."
    wall = sum(by[f'07.0{k}']['qty'] for k in range(1, 9))
    for k in range(1, 9):
        r = by[f'07.0{k}']; r['qty'] = round(r['qty'] * (wall - PARAPET_OUT) / wall, 2); r['item'] = r['item'].replace('ผนังเมทัลชีทเคลือบสี 0.47 มม.', 'ผนัง COLORBOND ขาว 0.47 มม.')
        r['chg'] = 'แก้'; r['status'] = OK; r['note'] = f'หักส่วน parapet เหนือแนวหลังคาไปเป็น Zincalume (ECO_SPEC) สัดส่วน {PARAPET_OUT:.0f}/{wall:.0f}'
    add('07', 'ฝ้าชายคาหน้าอาคาร ใต้ผนังหน้าส่วนบน: แผ่นเมทัลชีท COLORBOND ขาว 0.47 มม. ปิดท้องชั้นเดียว บนโครง C-line ยึดแปผนัง', 'แนวหน้าทั้งแนว กว้าง ~3 ม. หักช่องคอร์ตต้นไม้และ ribbon; ด้านบนไม่ปิด (เป็นพื้นที่ในอาคาร เห็นโครง)', SOFFIT, 'ตร.ม.', 'L', 'ภายนอก', 10,
        'model/eco วัดพื้นที่ฝ้าชายคา', price=(650.0, 0.0, 'Surf 28 พ.ย.: งานหลังคาและผนัง 650 บาท/ตร.ม. (ใช้กับฝ้าชายคาเมทัลชีท)'), note='Surf 8 ธ.ค.: ไม่ปิดด้านบน; รายการนี้ตกหล่นใน BOQ เดิม')
    r = by['07.09']; r['old_spec'] = f"{r['item']} | {r['qty']} ตร.ม."; r['item'] = 'ผนัง parapet ZINCALUME 0.42 มม. ด้านใน + หน้าจั่วเหนือหลังคา'; r['chg'] = 'แก้'
    r['price'] = ('ZINC', None, None); r['status'] = WAIT
    add('07', 'ผนัง parapet ZINCALUME 0.42 มม. ด้านนอก (เหนือแนวหลังคา)', 'ส่วนสูง 86 + ส่วนต่ำ 80 ม. x สูง 1.4 ม.', PARAPET_OUT, 'ตร.ม.', 'L', 'ภายนอก', 10, 'ECO_SPEC + 06.12', price=('ZINC', None, None),
        note='ราคา = ราคาผนัง Surf 650 x อัตราส่วนราคาตลาด Zincalume 0.42 / Colorbond 0.47')
    # Surf 8 Dec: wall insulation + IR opal skylight, paid by the gym company (G). Areas: design/ac_geo_eco.json (opaque perimeter walls).
    # Price = same PU-backed sheet differential as roof 06.03 (HQ-4.01 - HQ-4.02); opal = upgrade over 06.04/06.05 PC [ASSUMED factor, quote pending].
    m1, l1 = rate('HQ-4.01'); m2, l2 = rate('HQ-4.02'); ins = (round(m1 - m2, 2), round(l1 - l2, 2), f'{S2K} ส่วนต่าง HQ-4.01 (เมทัลชีท+PU 25) ลบ HQ-4.02 (เมทัลชีท) เหมือน 06.03')
    for zone, q in (('โซนผา', WALL_INS['S']), ('โซน Edge', WALL_INS['N'])):
        add('07', f'ฉนวนผนัง PU 25 มม. หลังแผ่น COLORBOND (แผ่นเมทัลชีทติด PU ผิวฟอยล์) {zone}', 'ผนังรอบนอกทึบทุกด้าน ไม่รวมกระจกและ parapet เหนือหลังคา', q, 'ตร.ม.', 'G', zone, 10,
            'design/ac_geo_eco.json ผนังทึบรอบนอก', price=ins, note='Surf 8 ธ.ค.: ติดฉนวนผนังเพื่อลดขนาดแอร์และค่าไฟ (design/AC_BASIS.md) บริษัทยิมเป็นผู้จ่าย')
    pc = rate('HQ-4.03')
    add('06', 'ส่วนเพิ่ม skylight เป็นแผ่น opal กันความร้อน (IR reflective) แทน PC ใส', '06.04 + 06.05 ทั้ง 14 แถบ SHGC ไม่เกิน 0.3', by['06.04']['qty'] + by['06.05']['qty'], 'ตร.ม.', 'G', 'ทั้งอาคาร', 10,
        'BOQ 06.04 + 06.05', price=(round(pc[0] * OPAL_UP, 2), 0.0, f'{S2K} HQ-4.03 x {OPAL_UP} ส่วนต่างวัสดุ [ASSUMED รอใบเสนอราคา]'),
        note='Surf 8 ธ.ค.: ใช้ opal บริษัทยิมจ่ายส่วนต่าง แผ่นพื้นฐานอยู่ใน 06.04 06.05')
    for i in ('06.04', '06.05'): by[i]['spec'] += ' · แผ่น opal IR (ส่วนต่างดู 06.71)'
    # glass
    edit('08.01', 'ECO_SPEC: กระจกหน้าเทมเปอร์ 8 มม. (แผง 1.0 ม. หรือแคบกว่าใช้ 6 มม.)', item='ผนังกระจกหน้าอาคารชั้นล่าง เทมเปอร์ 8 มม. กรอบอลูมิเนียม', price=('MKT', 'N07'))
    edit('08.02', 'ECO_SPEC: ประตูกรอบอลูมิเนียม เทมเปอร์ 6 มม. (ไม่ใช้บานเปลือย)', item='ประตูอลูมิเนียมบานสวิงคู่ ทางเข้าหน้า เทมเปอร์ 6 มม.', price=('MKT', 'N09'))
    edit('08.04', 'ECO_SPEC: กระจกกั้นภายในเทมเปอร์ 6 มม. กรอบอลูมิเนียม', item='ผนังกระจกกั้นส่วนกลางกับ Edge เทมเปอร์ 6 มม. กรอบอลูมิเนียม', price=('MKT', 'N08'))
    by['08.05']['spec'] = '2 บาน 0.7 x 2.06 ม. กรอบอลูมิเนียม เทมเปอร์ 6 มม.'
    # internal walls: C75 + 12 mm gypsum except toilets / wash rooms
    edit('09.01', 'ECO_SPEC: ก่อ AAC เฉพาะห้องน้ำ ห้องอาบน้ำ ที่เหลือเป็นผนังเบา (09.71)', qty=TOILET_AAC, spec='ห้องน้ำ ห้องอาบน้ำ (พื้นที่หน้าเดียว) [ASSUMED สัดส่วน]')
    edit('09.02', 'ตามพื้นที่ AAC', qty=round(by['09.02']['qty'] * TOILET_AAC / 251.08, 2)); edit('09.03', 'ตามพื้นที่ AAC', qty=round(TOILET_AAC * 2, 2))
    add('09', 'ผนังเบา C75 @600 ยิปซัม 12 มม. สองหน้า ออฟฟิศ EE ห้องเก็บของ Edge', 'แทน AAC เดิม', 251.08 - TOILET_AAC, 'ตร.ม.', 'L', 'ส่วนกลาง', 11, 'ECO_SPEC', price=('MKT', 'N03'))
    edit('09.04', 'ECO_SPEC: ห้องเก็บของโซนผาเป็นผนังเบา C75 ยิปซัม 2 หน้า', item='ผนังห้องเก็บของโซนผา C75 @600 ยิปซัม 12 มม. 2 หน้า + ฝ้า', price=('MKT', 'N03'), status=OK)
    edit('09.05', 'ECO_SPEC: ผนังบุ Edge ด้านติดผนังนอก หน้าเดียว', item='ผนังบุภายใน Edge C75 @600 ยิปซัม 12 มม. หน้าเดียว ทาสี', price=('MKT', 'N04'), status=OK)
    edit('09.06', 'ECO_SPEC: ผนังบุ Edge หน้าเดียว ทาสีเข้ม', item='ผนังบุภายใน Edge ปลายทิศเหนือ C75 ยิปซัม 12 มม. หน้าเดียว ทาสีเข้ม', price=('MKT', 'N04'), status=OK)
    by['12.03']['qty'] = round(by['12.03']['qty'] - (251.08 - TOILET_AAC) * 2 + (251.08 - TOILET_AAC) * 2 + 146.1 + 93.1, 2); by['12.03']['chg'] = 'แก้'
    by['12.03']['note'] = 'เพิ่มผนังบุ Edge ยิปซัมที่ต้องทาสี + ผนังเหนือกระจกแนวเสา 5 สองหน้า'
    add('09', 'ผนังเบากั้นแอร์ co-working แนวเสา 5 C75 @600 ยิปซัม 12 มม. สองหน้า', 'เหนือหัวกระจก +6.30 และเหนือฝ้าชายคา +4.2 ถึงใต้แผ่นหลังคา ยาว 21.8 ม. ตัดรอบแป อุดโฟม/flashing', AC_HEAD, 'ตร.ม.', 'L', 'ส่วนกลาง', 11,
        'fitout_eco.py ac_head_wall_m2', price=('MKT', 'N03'), note='Surf 8 ธ.ค.: ปิดเหนือกระจกด้วยยิปซัม กันแอร์ห้อง co-working')
    by['12.03']['qty'] = round(by['12.03']['qty'] + 2 * AC_HEAD, 2)
    # front ribbon: closed gypsum bulkhead under the facade soffit, light-gauge frame (steel edge beams / brackets / posts in 05.64)
    gyp = RIB_GYP - 2 * RIB_OUT
    add('11', 'ริบบิ้นหน้า: ฝ้าหลืบยิปซัม 12 มม. บนโครงคร่าวฝ้า (ท้อง + ขอบลึก 0.6 ม. ด้านบนเปิดโชว์โครง) ฉาบเรียบ', f'รวม {RIB_GYP} ตร.ม. จากโมเดล หักปลายนอกอาคาร; ช่วงใต้ฝ้าชายคาไม่มีแผ่นหลัง (ใช้ฝ้าชายคาเดิม)', gyp, 'ตร.ม.', 'L', 'ภายนอก', 13,
        'ribbon_eco.py total_gyp_m2', price=('MKT', 'N05'), note='Surf 5 ธ.ค.: ทำเป็นงานยิปซัมทั้งหมด คิดน้ำหนักตัวเองเหมือนฝ้า; Surf 8 ธ.ค.: ไม่ปิดด้านบน โชว์โครง')
    add('11', 'ริบบิ้นหน้า ปลาย 2 ข้างนอกอาคาร: ไฟเบอร์ซีเมนต์บอร์ด / ยิปซัมทนชื้น', f'ยื่นนอกผนังหน้าจั่ว 1.65 + 1.85 ม. กว้าง ~2.0 ม. หลัง + ท้อง', 2 * RIB_OUT, 'ตร.ม.', 'L', 'ภายนอก', 13,
        'ECO_SPEC', price=('MKT', 'N06'))
    add('12', 'สีริบบิ้นหน้า (ยิปซัม + ไฟเบอร์ซีเมนต์) รองพื้น + 2 เที่ยว', '', gyp + 2 * RIB_OUT, 'ตร.ม.', 'L', 'ภายนอก', 13, 'ribbon', price=(*rate('HQ-4.30'), f'{S2K} HQ-4.30'))
    add('15', 'โคม downlight LED ติดลอย ใต้ริบบิ้นหน้า', 'ระยะ ~2.4 ม. ตามแนวริบบิ้น 53 ม.', 22, 'ชุด', 'L', 'ภายนอก', 12, 'model/eco', price=('MKT', 'N10'))['elec_allow'] = True
    # floors: bouldering deck +6.3 board floor (eco lean only), co-working composite stays
    if plan == 'eco':
        bd = 64.4
        edit('04.07', 'ชั้น 2 bouldering เป็นพื้นเบา (ซีเมนต์บอร์ด) เหลือ co-working', qty=round(134.0 * 0.10, 2), spec='co-working 134.0 ตร.ม.', status=OK)
        edit('04.08', 'เหลือ co-working', qty=134.0, status=OK); edit('04.10', 'เหลือ co-working', qty=134.0, status=OK)
        add('04', 'พื้น bouldering +6.3 เบา: ซีเมนต์บอร์ด 20 มม. บนตงเหล็ก ยึดสกรู', '64.4 ตร.ม. + เผื่อ 8% (32 กก./ตร.ม. ปูเบาะทับ)', bd * 1.08, 'ตร.ม.', 'L', 'โซนผา', 8, 'structure/out_eco',
            price=(round(861 / 1.07 / 2.88, 2), 120.0, 'HomePro VIVA 20 มม. 861 บ./แผ่น รวม VAT https://www.homepro.co.th/p/1109611; ค่าแรง [ASSUMED]'),
            note='lean V12: fn >= 5 Hz ไม่ composite')
    return rows

# fills for lines with no S-2000 / mz19 / market price (all plans)
_HQ604 = sum(rate('HQ-6.04'))
FILL = {
    '08.02': lambda: (round(MKT['N09']['mat'] * 1.5, 2), round(MKT['N09']['lab'] * 1.5, 2), 'ประตูกระจกเปลือยบานคู่ = ตลาด N09 x 1.5 [ASSUMED]'),
    '09.05': lambda: (num(MKT['N04']['mat']), num(MKT['N04']['lab']), f"ตลาด {MKT['N04']['src']} (ผนังบุหน้าเดียว) [ASSUMED]"),
    '10.31': lambda: (*rate('HQ-4.17'), f'{S2K} HQ-4.17 แทนผิวพื้นสีแดง 20 มม. [ASSUMED]'),
    '13.10': lambda: (num(MKT['19.07']['mat']), num(MKT['19.07']['lab']), f"ตลาด {MKT['19.07']['src']} {MKT['19.07']['url']} ฐานเดียวกับกระจกเงา 19.07 [ASSUMED]"),
    '13.13': lambda: (round(_HQ604 * 0.2 / 21, 2), 0.0, f'{S2K} HQ-6.04 x 20% / 21 ชุด (ส่วนอุปกรณ์เล็ก) [ASSUMED]'),
    '14.03': lambda: (20000.0, 5000.0, 'ค่าเผื่อ ท่อเมน + ค่าติดตั้งมาตร กปภ. รอใบประมาณการจาก กปภ. หาดใหญ่ https://pwa.co.th/contents/files/about/policy-strategy/7.คู่มือลูกค้าใหม่2569.pdf [ASSUMED]'),
    '14.06': lambda: (0.0, 0.0, f'{S2K} รวมใน 14.05 (HQ-6.02 ระบายน้ำรอบอาคาร บ่อพัก ท่อ ถังบำบัด)'),
    '15.03': lambda: (round(8880 / 1.07 + 6000, 2), 3000.0, 'HomePro Schneider QO3-100EZ24G/SN 8,880 รวม VAT https://www.homepro.co.th/p/252887 + เบรกเกอร์ 6,000 + ค่าแรง 3,000 [ASSUMED]'),
    '15.12': lambda: (900.0, 600.0, 'เต้ารับคู่ + สาย VAF 2x2.5 ~15 ม. + ท่อ; ค่าแรง ว480 2569 https://www.yotathai.com/labor-rates/electrical [ASSUMED]'),
    '19.31': lambda: (round(num(MKT['19.09']['mat']) * 0.525 / 1.12, 2), num(MKT['19.09']['lab']), 'ตลาด 19.09 ปรับตามพื้นที่โต๊ะ 0.525/1.12 [ASSUMED]'),
    '19.32': lambda: (num(MKT['19.11']['mat']), num(MKT['19.11']['lab']), 'ตลาด 19.11 เก้าอี้ชนิดเดียวกัน [ASSUMED]'),
    '19.33': lambda: (round(num(MKT['19.08']['mat']) / 2.4, 2), round(num(MKT['19.08']['lab']) / 2.4, 2), 'ตลาด 19.08 ต่อเมตร [ASSUMED]'),
    '19.34': lambda: (num(MKT['19.11']['mat']), num(MKT['19.11']['lab']), 'ตลาด 19.11 [ASSUMED]'),
}
# ------------------------------------------------------------------ pricing
def price(rows, plan):
    miss = []
    for r in rows:
        r.setdefault('price', None); r.setdefault('elec_allow', False); p = r['price']; m = l = None; src = ''
        if r['chg'] in ('ตัด', 'แทน') or not r['qty']: r.update(mat=r['mat'], lab=r['lab'], total=0.0, psrc=r.get('psrc', '')); continue
        if isinstance(p, tuple) and p and p[0] == 'MKT':
            x = MKT.get(p[1]);
            if x: m, l, src = num(x['mat']), num(x['lab']), f"ตลาด {x['src']} {x.get('url','')} {x.get('note','')}".strip()
        elif isinstance(p, tuple) and p and p[0] == 'ZINC':
            a, b = MKT.get('N02'), MKT.get('N01')
            k = (num(a['mat']) + num(a['lab'])) / (num(b['mat']) + num(b['lab'])) if a and b else 0.85
            m, l, src = round(650 * k, 2), 0.0, f'Surf 650 x {k:.2f} (ตลาด Zincalume 0.42 / Colorbond 0.47)' + ('' if a and b else ' [ASSUMED 0.85]')
        elif isinstance(p, tuple):
            m, l, src = p
        elif r['id'] in PB_S2K:
            m, l, src = s2k_price(r['id'], r)
        elif r['mat'] or r['lab']:
            m, l, src = r['mat'] or 0.0, r['lab'] or 0.0, r.get('psrc') or 'BOQ mz19'
        elif r['id'] in MKT:
            x = MKT[r['id']]; m, l, src = num(x['mat']), num(x['lab']), f"ตลาด {x['src']} {x.get('url','')} {x.get('note','')}".strip()
        if m is None and r['id'] in FILL: m, l, src = FILL[r['id']]()
        if m is None and ('นับ' in (r.get('note') or '') or r['id'] == '04.13'):
            m, l, src = 0.0, 0.0, 'รวมในรายการอื่น' if r['id'] == '04.13' else 'รายการนับจำนวน ราคาอยู่ในน้ำหนักเหล็ก'
        if m is None:
            if not r.get('elec_allow'): miss.append(r['id'])
            m = l = 0.0
        r['mat'], r['lab'], r['psrc'] = round(m, 2), round(l, 2), src
        r['assumed'] = ('ASSUMED' in src) or src.startswith('ตลาด') and 'ASSUMED' in src
        r['total'] = round(r['qty'] * (m + l), 2)
    return miss
def finish(rows):
    """electrical allowance: landowner electrical = 15 % of the landowner budget (incl. the allowance)."""
    for r in rows:
        if r.get('elec_allow') and r['chg'] not in ('ตัด',): r['allow_total'] = r['total']; r['total'] = 0.0
    tl = sum(r['total'] for r in rows if r['inv'] == 'L')
    E = round(tl * 0.15 / 0.85, 2)
    rows.insert(next(j for j, r in enumerate(rows) if r['t'] == '15'),
                dict(id='15.00', t='15', trade=T['15'], item='ระบบไฟฟ้า แสงสว่าง เต้ารับ ตู้ สายเมน ล่อฟ้า (ส่วนเจ้าของที่ดิน)', spec='ค่าเผื่อ 15% ของงบเจ้าของที่ดิน (Surf)',
                     qty=1, unit='งาน', mat=E, lab=0.0, total=E, inv='L', investor=INV['L'], status=OK, zone='ทั้งอาคาร', src='Surf: ไฟฟ้า 15% ของงบรวม', psrc='ค่าเผื่อ 15%',
                     note='แทนรายการไฟฟ้าของเจ้าของที่ดิน 15.01-15.17 (รายการย่อยเก็บไว้อ้างอิง ราคา 0)', step=12, chg='แก้', old_spec='', old_qty=None, assumed=False))
    return E

PLANS = {}
for plan in ('full', 'pre', 'eco'):
    rows = build(plan); miss = price(rows, plan); E = finish(rows); PLANS[plan] = rows
    tot = sum(r['total'] for r in rows); inv = collections.defaultdict(float)
    for r in rows: inv[r['inv']] += r['total']
    print(f'{plan:5s} total {tot:>14,.0f}  ' + '  '.join(f'{k} {v:,.0f}' for k, v in inv.items()) + f'  elec {E:,.0f}  missing {len(miss)}: {miss[:12]}')
json.dump(dict(plans=PLANS, steps=B['steps'], investors=INV, trades=T, fdn={k: {kk: vv for kk, vv in v.items() if not isinstance(vv, list)} for k, v in F.items()}),
          open(os.path.join(INT, 'boq_eco.json'), 'w'), ensure_ascii=False, indent=1, default=float)
