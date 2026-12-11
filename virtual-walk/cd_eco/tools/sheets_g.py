"""General sheets G-xxx: cover + sheet index, notes / symbols / law check, site plan."""
import sys; sys.dont_write_bytecode = True
import math
import proj, draw_common as D
from sheetlib import Sheet
from sheets_a import notes, legend_owner, _guard_band, GR_WALK, labels, rp1_bottom_landing, leader
from sheets_s import place

DISC_NAME = {'G': 'ทั่วไป', 'A': 'สถาปัตยกรรม', 'S': 'โครงสร้าง', 'E': 'ไฟฟ้า', 'SN': 'สุขาภิบาล'}

def disc_of(no): return no.split('-')[0]

# ------------------------------------------------------------------ G-001 cover + index
def g001(P):
    s = Sheet('G-001', 'ปกและสารบัญแบบ', 'G', '-')
    pr = P['project']; ar = P['areas']
    s.text(26, 266, 'แบบก่อสร้าง (FOR CONSTRUCTION)', 3.0, bold=True, kind='title')
    s.text(26, 254, pr['name'], 7.0, bold=True, kind='title')
    s.text(26, 245, f"{pr['use']}", 3.0, kind='title')
    s.text(26, 239, ' '.join(pr['address_lines']), 2.6, kind='title')
    s.text(26, 233, f"เจ้าของโครงการ: {pr['owner']}", 2.6, kind='title')
    s.line((26, 228), (334, 228), 'THICK')
    from shapely.geometry import Polygon
    ab = P['areas_boq']; rm = {r['id']: Polygon(r['poly']).area for r in P['rooms']}
    net_gf = sum(Polygon(r['poly']).area for r in P['rooms'] if r['level'] == 'ffl')
    rows = [['ชั้นล่าง (ภายในแนวกระจก)', f"{ab['gf']:,.1f}", f"{net_gf:,.1f} สุทธิ", f"{ar['gf']:,.1f}"],
            ['ชั้นลอย co-working R21', f"{ab['mezz']:,.1f}", f"{rm['R21']:,.1f}", f"{ar['mezz']:,.1f}"],
            ['ลาน bouldering ชั้น 2 R31', f"{ab['deck']:,.1f}", f"{rm['R31']:,.1f}", f"{ar['deck']:,.1f}"],
            ['รวม', f"{sum(ab.values()):,.1f}", '-', f"{ar['gf'] + ar['mezz'] + ar['deck']:,.1f}"]]
    s.text(26, 221, 'พื้นที่อาคาร (ตร.ม.)', 2.2, bold=True, kind='note')
    s.table(26, 217, [('รายการ', 44, 'l'), ('BOQ', 14, 'c'), ('วัดจากแบบ', 22, 'c'), ('ใช้ตรวจ กม.', 20, 'c')], rows, h=2.0)
    s.text(26, 185, 'ใช้ตรวจ กม. = ค่าที่มากกว่าระหว่าง BOQ กับแบบ (ชั้นล่างวัดสุทธิภายในผนัง จึงใช้ BOQ)', 2.0, kind='note')
    lv = P['levels']
    rows = [[lv[k]['name'], D.fmt_lv(lv[k]['z'])] for k in ('street', 'site', 'ffl', 'mezz', 'deck', 'parapet_lo', 'parapet_hi')]
    s.text(134, 221, 'ระดับอ้างอิง (ม.)', 2.2, bold=True, kind='note')
    s.table(134, 217, [('ระดับ', 62, 'l'), ('ม.', 18, 'c')], rows, h=2.0)
    s.text(222, 221, 'ผู้รับผิดชอบงบ (ป้ายในแบบ)', 2.2, bold=True, kind='note')
    for i, (k, v) in enumerate(D.OWN.items()): s.text(222, 214 - i * 5.2, f'{k} = {v}', 2.0, kind='note')
    s.para(222, 196.6, 'ชุดนี้เป็นงานเตรียมพื้นที่ (tenant prep) ของเจ้าของอาคาร งาน G / E แสดงเพื่อประสานงานเท่านั้น', 112, 2.0, kind='note')
    # index
    sl = P['sheet_list']; half = (len(sl) + 1) // 2
    s.text(26, 168, f"สารบัญแบบ ({len(sl)} แผ่น)", 3.0, bold=True, kind='title')
    cols = [('แผ่นที่', 18, 'c'), ('หมวด', 22, 'l'), ('ชื่อแผ่น', 112, 'l')]
    for k, part in enumerate((sl[:half], sl[half:])):
        rows = [[no, DISC_NAME[disc_of(no)], t] for no, t in part]
        s.table(26 + k * 158, 162, cols, rows, h=2.0, rh=4.8)
    return s

# ------------------------------------------------------------------ G-002 notes, symbols, abbreviations, law
SYMS = [('grid', 'เส้นกริดเสา / ชื่อกริด'), ('sec', 'เครื่องหมายรูปตัด (บน = ชื่อ ล่าง = แผ่นที่)'), ('call', 'แบบขยาย (บน = ชื่อ ล่าง = แผ่นที่)'),
        ('elev', 'รูปด้าน (ลูกศรชี้ด้านที่มอง)'), ('lv', 'ระดับ (ม. จาก ±0.00 ถนน)'), ('door', 'ป้ายประตู (ตาราง A-701)'), ('glz', 'ป้ายกระจก / ช่องแสง (ตาราง A-701)'),
        ('north', 'ทิศเหนือ (ตามแกนโมเดล ตรวจกับโฉนด)'), ('hid', 'เส้นประ = ซ่อน / อยู่ด้านบน / งานผู้เช่า'), ('cen', 'เส้นศูนย์ / แนวตัด')]

def symbol(s, k, x, y):
    if k == 'grid': s.line((x - 7, y), (x + 1, y), 'GRID'); s.circle((x + 4, y), 3.0, 'MED'); s.text(x + 4, y, '4', 2.5, ha='c', va='m', bold=True, kind='sym')
    elif k in ('sec', 'call', 'elev'):
        if k == 'elev': s.fill([(x + 7.2, y), (x + 1.2, y + 3.0), (x + 1.2, y - 3.0)], 0.0)
        if k == 'sec': s.line((x - 8, y), (x - 4.4, y), 'CENTER')
        s.circle((x, y), 4.4, 'MED', fillc='#fff'); s.line((x - 4.4, y), (x + 4.4, y), 'THIN')
        s.text(x, y + 0.5, {'sec': '1', 'call': 'A', 'elev': 'E1'}[k], 2.0, ha='c', va='b', bold=True, kind='sym')
        s.text(x, y - 0.5, {'sec': 'A-301', 'call': 'A-401', 'elev': 'A-201'}[k], 2.0, ha='c', va='t', kind='sym')
    elif k == 'lv': D.level_mark(s, (x - 3, y - 0.6), '+1.00')
    elif k == 'door': s.rect(x - 2.9, y - 1.8, 5.8, 3.6, 'TAG'); s.text(x, y, 'D01', 2.0, ha='c', va='m', kind='sym')
    elif k == 'glz': s.circle((x, y), 3.0, 'TAG'); s.text(x, y, 'WG1', 2.0, ha='c', va='m', kind='sym')
    elif k == 'north': s.north(x, y - 0.5, ang=-90, r=4.0)
    elif k == 'hid': s.line((x - 7, y), (x + 7, y), 'HIDDEN')
    elif k == 'cen': s.line((x - 7, y), (x + 7, y), 'CENTER')

ABBR = [('FFL', 'ระดับพื้นสำเร็จชั้นล่าง'), ('IL', 'ระดับท้องท่อ'), ('ค.ส.ล.', 'คอนกรีตเสริมเหล็ก'), ('SHS / RHS', 'เหล็กกล่องสี่เหลี่ยมจัตุรัส / ผืนผ้า'),
        ('DB / MDB', 'ตู้ไฟย่อย / ตู้เมน'), ('RCBO', 'เบรกเกอร์กันดูดรวมกันกระแสเกิน'), ('UR', 'อัตราส่วนการใช้กำลัง (ต้อง ≤ 1.00)'),
        ('WSFU / DFU', 'หน่วยสุขภัณฑ์น้ำดี / น้ำเสีย'), ('EQ', 'ระยะเท่ากัน'), ('[ASSUMED]', 'ค่าที่สมมติ ต้องยืนยันก่อนสั่งของ')]

LAW = [('อาคาร', 'สถานกีฬาในร่ม (อาคารสาธารณะ) พื้นที่รวม {tot:,.0f} ตร.ม. ไม่เป็นอาคารสูง / ขนาดใหญ่พิเศษ / ยอดผนังจั่ว parapet +16.40 (สูงจากลาน ~16.2 ม. > 15 ม. และพื้นที่ > 1,000 ตร.ม.) อาจเข้าข่ายอาคารขนาดใหญ่ (กฎกระทรวงฉบับที่ 33 / 39 / 55) ต้องยืนยันวิธีวัดความสูงกับผู้ออกใบอนุญาตก่อนยื่น', 'BLOCKED B2 (STATUS): แจ้งเหตุ + ทางหนีไฟ หรือ parapet ≤ +15.20'),
       ('แจ้งเหตุเพลิงไหม้', 'กฎกระทรวงฉบับที่ 39 ข้อ 5: บังคับเมื่อพื้นที่รวมเกิน 2,000 ตร.ม.', 'ไม่ติดตั้ง'),
       ('ถังดับเพลิง', 'ฉบับที่ 39 ข้อ 3: ระยะเข้าถึง ≤ 45 ม. อย่างน้อยชั้นละ 1 ถัง', 'ABC 4 กก. ตาม E-401'),
       ('ทางออก / ไฟฉุกเฉิน', 'ฉบับที่ 39 ข้อ 7 / 17: ป้ายทางออก + ไฟฉุกเฉิน แบตเตอรี่ในตัว', 'E-401 E-402'),
       ('สุขภัณฑ์', 'ฉบับที่ 39 ตารางที่ 2 (17) ต่อ 200 ตร.ม.: ชาย ส้วม 6 โถปัสสาวะ 12 อ่าง 6 (R09 5+5 รวมห้องผู้พิการ R07 1+1) / หญิง ส้วม 18 อ่าง 6', 'SN-001 (F2 F3)'),
       ('ระบบท่อ', 'ท่อส้วม ≥ 100 มม. ลาด ≥ 1:10 / ท่ออากาศ ≥ 25 มม. / พื้นห้องน้ำลาด ≥ 1:100', 'SN-102 SN-201'),
       ('ผู้พิการ', 'กฎกระทรวงสิ่งอำนวยความสะดวก 2548: ทางลาด 1:12 ช่วงละ ≤ 6 ม. มีชานพัก ราวจับ 2 ข้าง / ทางลาดยาวตั้งแต่ 6 ม. กว้างสุทธิ ≥ 1.50 ม. (ข้อ 8 [ตรวจยืนยันเลขข้อ]) RP1 ยาว 11.10 ม. กว้างรวม 1.75 สุทธิระหว่างราว 1.51 ม. / ห้องน้ำ ประตูกว้าง ≥ 0.90 ม.', 'A-502 (F6 R9-A02) A-401 (F1)'),
       ('บันได', 'อาคารสาธารณะ: ลูกตั้ง ≤ 190 มม. ช่วงละสูง ≤ 4.0 ม. (กฎกระทรวงฉบับที่ 55) / บันไดวน SP1 (ลูกตั้ง 204 สูง 5.30 ช่วงเดียว) และ SP2 (ลูกตั้ง 200) เป็นทางขึ้นลงเดียวของชั้นลอยและลาน ไม่ผ่าน / บันไดหน้า ST1 ST2 (ทางเข้าสาธารณะ ใช้เกณฑ์ผู้พิการ): ลูกตั้ง ≤ 150 ลูกนอน ≥ 280 มม. (กฎกระทรวงสิ่งอำนวยความสะดวก 2548 [ตรวจยืนยันเลขข้อ]) ทำ 6 x 133 นอน 300 / ระยะศีรษะ ≥ 2.10 ม. วัดจากแนวจมูก (ฉบับที่ 55 ข้อ 23 [ตรวจยืนยัน]) / ราวจับ 0.90 สองข้าง ยื่น 0.30 ม. / ST1 ทางเดียว y 83.95-86.05 ใต้ค้ำยันผนัง A กว้างสุทธิ ≥ 1.50 ไม่มีราวกลาง (R16)', 'BLOCKED B1 (STATUS) / A-502'),
       ('ที่ดิน', 'ไม่มีผังรังวัด: ระยะร่นและที่จอดรถ ตรวจกับผังที่ยื่นขออนุญาต', 'G-003')]

def g002(P):
    s = Sheet('G-002', 'หมายเหตุทั่วไป สัญลักษณ์ และข้อกฎหมาย', 'G', '-')
    lv = P['levels']
    yy = notes(s, 26, 272, ['1. ทั่วไป', f"มิติเป็นเมตร เว้นแต่ระบุหน่วย (แบบรายละเอียดเหล็กและรอยต่อ S-5xx A-6xx ระบุ มม.) / ระดับอ้างอิง ±0.00 = หมุด BM หลังคันหินถนนหน้าโครงการ ตรงแนวกริด 3 (ดู G-003 หมายเหตุ 7) ตั้งและป้องกันหมุดก่อนวางผัง ลานรอบอาคาร {D.fmt_lv(lv['site']['z'])} FFL {D.fmt_lv(lv['ffl']['z'])}",
        f"พิกัด (x, y) ในแบบเป็นเมตร: x ตั้งฉากถนน (ด้านถนน → ด้านหลัง) y ตามแนวถนน / กริด A = x {P['gx']['A']:.2f} กริด B = x {P['gx']['B']:.2f} / กริด 1 = y {P['gy']['1']:.2f} กริด 8 = y {P['gy']['8']:.2f}",
        'ห้ามวัดขนาดจากแบบ ใช้ตัวเลขมิติ / ผู้รับเหมาตรวจขนาดและระดับในสนามก่อนสั่งผลิตหรือสั่งของ',
        'ลำดับความสำคัญเมื่อขัดแย้ง: รายการคำนวณ > แบบขยาย > แบบรวม > BOQ ให้แจ้งผู้ออกแบบก่อนทำงาน'], w=150)
    yy = notes(s, 26, yy - 4, ['2. ขอบเขตงาน', 'งานเตรียมพื้นที่ (tenant prep) ของเจ้าของอาคาร (L) งานบริษัทยิม (G) และ Edge (E) แสดงเส้นประเพื่อประสานงาน ไม่อยู่ในงานนี้',
        'ผนังปีนผา เคาน์เตอร์ เฟอร์นิเจอร์ เครื่องปรับอากาศ: งานผู้เช่า งานนี้ทำเฉพาะจุดยึด / จุดต่อไฟ / จุดต่อท่อ ตามที่ระบุ'], w=150)
    yy = notes(s, 26, yy - 4, ['3. หมายเหตุแต่ละหมวด', 'โครงสร้าง S-001 / ไฟฟ้า E-001 / สุขาภิบาล SN-001 / ประตูหน้าต่าง A-701 วัสดุผิว A-702'], w=150)
    yy = notes(s, 26, yy - 4, ['4. แก้จากดีไซน์ (ขั้นต่ำตามกฎหมาย)', 'F1 ประตูห้องน้ำผู้พิการ บานเลื่อนกว้างสุทธิ 0.90 ม. / F2 เพิ่มห้องส้วมหญิง R11 13 ห้อง / F3 เพิ่มโถปัสสาวะ 2',
        'F4 เพิ่มโครงชั้นลอยเหนือห้องน้ำหญิง / F5 ใช้ประตูทางออกเดิม D01 D02 / F6 ทางลาด RP1 แบ่ง 2 ช่วง มีชานพักกลาง', 'F7 หัวกระจก G1 อยู่ใต้ท้องริบบิ้น (A-602)'], w=150)
    s.text(26, yy - 4, '5. ข้อกฎหมายที่ใช้ตรวจ', 2.2, bold=True, kind='note')
    tot = P['areas']['gf'] + P['areas']['mezz'] + P['areas']['deck']
    rows = [[a, b.format(tot=tot), c] for a, b, c in LAW]
    s.table(26, yy - 8, [('หัวข้อ', 24, 'l'), ('เกณฑ์', 96, 'l'), ('ในแบบ', 30, 'l')], rows, h=2.0, wrap=True)
    for r in ('S-001', 'E-001', 'SN-001', 'A-701', 'A-702', 'E-401', 'A-502', 'G-003'): s.ref(r)
    # symbols
    s.text(196, 272, 'สัญลักษณ์', 2.2, bold=True, kind='legend')
    y = 262
    for k, t in SYMS:
        symbol(s, k, 208, y); s.text(222, y - 0.8, t, 2.0, kind='legend'); y -= 11
    legend_owner(s, 196, y - 2)
    s.text(196, y - 30, 'ตัวย่อ', 2.2, bold=True, kind='legend')
    s.table(196, y - 34, [('ตัวย่อ', 26, 'l'), ('ความหมาย', 112, 'l')], [list(a) for a in ABBR], h=2.0)
    return s

# ------------------------------------------------------------------ G-003 site plan
def rect_m(V, b, lay='THIN'): V.pline([(b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])], lay, True)

FENCE = dict(x=23.05, yS=67.58, yN=117.63, gap=0.05)   # R11-A10: x 23.05 = septic excavation edge 22.75 + 0.30; end post x from S_calc FN-EP (R12-S4)

def g003(P):
    s = Sheet('G-003', 'ผังบริเวณ', 'G', '1:250')
    V = D.plan_view(s, 250, oy=262, x_top=-14.6)
    S = P['site']; e = P['grid']['envelope']; lv = P['levels']; pl = []
    x0, x1, y0, y1 = e['x0'], e['x1'], e['y0'], e['y1']
    gk_ = list(proj.load()['gy'].keys())
    D.grids(s, V, xr=(x0 - 1.6, x1 + 0.4), labels_y=[k for k in gk_ if k not in ('6', '7', '8')])
    D.grids(s, V, xr=(-7.9, x1 + 0.4), labels_y=['6', '7', '8'], bubbles=('top',))   # R18-A1 / R19-A1: only 6-8 pushed out past RP1 bottom landing x -6.84
    # building footprint + roof zones
    rect_m(V, (x0, y0, x1, y1), 'THICK')
    zs = P['grid']['y']['4']
    V.line((x0, zs), (x1, zs), 'MED')
    V.line((P['grid']['ridge_x'], y0), (P['grid']['ridge_x'], y1), 'CENTER')
    place(s, V.P((10.5, (y0 + zs) / 2)), f"หลังคาส่วนสูง parapet {D.fmt_lv(lv['parapet_hi']['z'])}", 2.2, pl, [(0, 0)], kind='note')
    place(s, V.P((10.5, (zs + y1) / 2)), f"หลังคาส่วนต่ำ parapet {D.fmt_lv(lv['parapet_lo']['z'])}", 2.2, pl, [(0, 0)], kind='note')
    place(s, V.P((10.5, (y0 + zs) / 2)), f"อาคาร FFL {D.fmt_lv(lv['ffl']['z'])}", 2.2, pl, [(0, -6)], kind='note')
    place(s, V.P((10.5, (zs + y1) / 2)), f"อาคาร FFL {D.fmt_lv(lv['ffl']['z'])}", 2.2, pl, [(0, -6)], kind='note')
    # front works
    D.site_front(s, V, P)
    Pst = dict(P); Pst['stairs'] = [x for x in P['stairs'] if 'box' in x]; D.stairs(s, V, Pst, labels=True)
    blb = rp1_bottom_landing(s, V, P)                                                  # R17-A6: RP1 bottom landing +0.20 (A-502)
    q0 = V.P(((blb[0] + blb[2]) / 2 - 0.3, blb[1] + 0.15)); leader(s, q0, (q0[0] + 9.0, q0[1] - 7.0), f"ชานพักล่าง RP1 {D.fmt_lv(0.20)}", ha="l", mask=True)
    w = S['walkway']['box']; place(s, V.P(((w[0] + w[2]) / 2, 77.0)), 'ทางเดินหน้ามีหลังคา +1.00', 2.0, pl, [(0, 0)], kind='note')
    c = S['court']; place(s, V.P((-6.8, (c['box'][1] + c['box'][3]) / 2)), 'คอร์ตทางเข้า', 2.0, pl, [(0, 0)], kind='note')
    for a, b in GR_WALK: _guard_band(V, a, b)                 # GR1-W guard: walkway +1.00 drops 0.80 to the court / site +0.20 (A-502)
    # apron (widths from BOQ 21.01 areas: sides 28.5 / 22.0 m, rear 87.4 / 50.05 m)
    ws, wr = 28.5 / (x1 - x0), 87.4 / (y1 - y0)
    for b in ((x0, y0 - ws, x1, y0), (x0, y1, x1, y1 + ws), (x1, y0, x1 + wr, y1)):
        rect_m(V, b, 'THIN')
    place(s, V.P((x1 + wr / 2, 100.0)), f"ลานคอนกรีต 100 มม. กว้าง {wr:.2f} ม. ({D.fmt_lv(lv['site']['z'])})", 2.0, pl, [(0, -9.5)], kind='note')
    s.dim(V.P((14.0, y0 - ws)), V.P((14.0, y0)), 6.0, value=round(ws, 2), chain='g3side', h=2.0)
    s.dim(V.P((14.0, y1)), V.P((14.0, y1 + ws)), 6.0, value=round(ws, 2), chain='g3side2', h=2.0)
    s.dim(V.P((x1, 70.0)), V.P((x1 + wr, 70.0)), -6.0, value=round(wr, 2), chain='g3rear', h=2.0)
    place(s, V.P((21.0, 80.0)), f"ลานบริการหลัง หินคลุกบดอัด x {x1 + wr:.2f}-{FENCE['x']:.2f}: แอร์ ถังน้ำ ปั๊ม ถังบำบัด (SN-101 SN-102 E-301)", 2.0, pl, [(0, 0), (0, 4), (0, -4)], kind='note')
    # street + utilities
    xs = -13.2
    V.line((xs, y0 - 3.0), (xs, y1 + 3.0), 'HIDDEN')
    xo = min([st['box'][0] for st in P['stairs'] if 'box' in st] + [b[0] for b in S['planters']] + [S['court']['box'][0], x0])   # outermost element toward the street (R9-A09)
    s.dim(V.P((xs, y1 + 3.0)), V.P((xo, y1 + 3.0)), 6.0, txt='≥ 6.00 ตรวจในสนาม', chain='g3street', h=2.0)
    V.line((xo, 116.6), (xo, y1 + 3.0), 'XTHIN')
    # benchmark (R9-A05): +-0.00 = kerb top of the road in front, on the boundary line opposite grid 3
    bm = (xs - 0.4, P['gy']['3']); q = V.P(bm)                          # kerb of the road = outside (street side of) the ROW line x -13.20
    s.circle(q, 1.6, 'MED'); s.line((q[0] - 1.6, q[1]), (q[0] + 1.6, q[1]), 'THIN'); s.line((q[0], q[1] - 1.6), (q[0], q[1] + 1.6), 'THIN')
    s.fill([(q[0] + 1.6 * math.cos(math.radians(a)), q[1] + 1.6 * math.sin(math.radians(a))) for a in range(0, 91, 10)] + [(q[0], q[1])], 0.0)
    s.fill([(q[0] + 1.6 * math.cos(math.radians(a)), q[1] + 1.6 * math.sin(math.radians(a))) for a in range(180, 271, 10)] + [(q[0], q[1])], 0.0)
    s.text(q[0] + 2.6, q[1] - 2.2, f'BM ±0.00 หลังคันหินถนน x {bm[0]:.2f} (นอกแนวเขตทาง x {xs:.2f}) y {bm[1]:.2f} (แนวกริด 3)', 2.0, ha='l', va='t', mask=True, kind='note')
    # rear service yard fence + 3.00 m double gate for the septic truck (note 6, R9-A10)
    # fence line (R10-A03/A04): x 23.05 (R11-A10, set after the septic excavation is backfilled), sides on the building side-face lines y 67.58 / 117.63
    # (side U-drains y 66.70 / 118.38 stay outside), end post x from S_calc FN-EP (footing 0.30 clear of the U-drain outer face, R12-S4), panel spans the drain to a wall end-post at the corner
    xf = FENCE['x']; yS, yN = FENCE['yS'], FENCE['yN']; g0, g1 = 19.4, 22.4; sep = P['SN']['septic']['at']; EP = fn_item('FN-EP'); TP = fn_item('FN-P'); xp0 = EP['x']
    xg = x1 + FENCE['gap']                                                # R11-A10: panel stops 50 mm short of the cladding, no wall post
    for a, b in (((xg, yS), (xf, yS)), ((xf, yS), (xf, yN)), ((xf, yN), (g1, yN)), ((g0, yN), (xg, yN))):
        V.line(a, b, 'MED')
        n = max(1, int(abs(b[0] - a[0] + b[1] - a[1]) / 3.0))
        for i in range(1, n + 1):
            pm = (a[0] + (b[0] - a[0]) * i / (n + 1), a[1] + (b[1] - a[1]) * i / (n + 1)); qm = V.P(pm)
            s.line((qm[0] - 0.7, qm[1] - 0.7), (qm[0] + 0.7, qm[1] + 0.7), 'THIN'); s.line((qm[0] - 0.7, qm[1] + 0.7), (qm[0] + 0.7, qm[1] - 0.7), 'THIN')
    for yy_ in (yS, yN):                                                  # free-standing end post (FN-EP), nothing fixed to the wall
        for xx_ in (xp0,):
            q = V.P((xx_, yy_)); s.rect(q[0] - 0.5, q[1] - 0.5, 1.0, 1.0, 'MED', fillc='#000')
    s.dim(V.P((xg, yS)), V.P((xp0, yS)), -19.0, value=round(xp0 - xg, 2), chain='g3fx', h=2.0)
    s.dim(V.P((xp0, yS)), V.P((xf, yS)), -19.0, value=round(xf - xp0, 2), chain='g3fx', h=2.0)
    for hx, tx in ((g0, g0 + 1.5), (g1, g1 - 1.5)):                       # two 1.50 leaves swinging into the yard (-y)
        q = V.P((hx, yN)); s.rect(q[0] - 0.6, q[1] - 0.6, 1.2, 1.2, 'MED', fillc='#000')     # FN-G hinge post
        V.line((hx, yN), (hx, yN - 1.5), 'MED'); s.arc(V.P((hx, yN)), 1.5 * V.k, 180 if hx == g0 else 90, 270 if hx == g0 else 180, 'XTHIN')
    for pp in fn_item('FN-G').get('plugs', []):                           # R14-B concrete plugs at the drop-bolt sleeves (closed + 90 deg open)
        q = V.P(tuple(pp)); s.rect(q[0] - 0.6, q[1] - 0.6, 1.2, 1.2, 'THIN')
    s.dim(V.P((g0, yN)), V.P((g1, yN)), 5.0, value=round(g1 - g0, 2), chain='g3gate', h=2.0)
    V.pline([((g0 + g1) / 2, yN + 0.4), ((g0 + g1) / 2, sep[1] + 1.2)], 'CENTER')
    hose = (g0 + g1) / 2 - sep[0], yN - sep[1]; hl = (hose[0] ** 2 + hose[1] ** 2) ** 0.5
    q = V.P((g0 - 0.3, yN + 2.2)); s.mtext(q[0], q[1], ['ประตูรั้วบานคู่ 3.00 ม.', f'สายดูดถึงฝาถังบำบัด ≈ {hl:.0f} ม.', 'รถดูดส้วมเข้าทางทิศเหนือ', 'ทางกว้าง ≥ 3.00 ม.', '(ตรวจเขตที่ดิน)'], 2.0, lh=2.4, kind='note', mask=True)
    u = S['utilities']
    for k, txt, ref in (('water', 'จุดต่อประปา PE Ø 32 → มาตรวัด (SN-101)', 'SN-101'), ('power', 'จุดต่อไฟฟ้า กฟภ. → มิเตอร์ / MDB (E-101)', 'E-101'),
                        ('drain', 'จุดระบายน้ำฝน / น้ำทิ้ง (SN-102 SN-103)', 'SN-103')):
        q = V.P(tuple(u[k]['at'])); s.circle(q, 1.4, 'MED', fillc='#000')
        place(s, q, txt, 2.0, pl, [(0, -9.5)] if k == 'power' else [(0, -4.5)], kind='note'); s.ref(ref)
    place(s, V.P((xs, 104.0)), 'แนวเขตทาง / รางระบายน้ำสาธารณะ ถนนกาญจนวนิช (ตรวจในสนาม)', 2.2, pl, [(0, 3)], kind='note')
    s.ref('SN-102')
    s.view_title(26, 104, 'ผังบริเวณ', '1:250', num='1'); s.north(330, 98, ang=-90); s.scale_bar(26, 92, 250)
    sb = S['setbacks_min']
    notes(s, 120, 108, ['หมายเหตุ', f"1. {S['boundary_note']}",
        f"2. ระยะร่นต่ำสุดที่ต้องตรวจ: ด้านถนน {sb['front_road_m']:.1f} ม. วัดถึงส่วนที่ยื่นออกมากที่สุด = ขอบทางลาด RP1 x {xo:.2f} (บันได ST1 ST2 / ราว GR1-W / กระบะ PL1 x -5.59 ผนังอาคาร x -4.99) แนวเขตทาง x {xs:.2f} เป็นค่าที่ต้องตรวจในสนาม / ด้านข้าง {sb['side_m']:.1f} ม. / ด้านหลัง {sb['rear_m']:.1f} ม. (ผู้ควบคุมงานยืนยันกับโฉนดก่อนวางผัง)",
        '3. ทิศเหนือตามแกนโมเดล ยังไม่ยืนยันกับผังรังวัด ผู้ควบคุมงานตรวจกับโฉนดก่อนวางผัง / ที่จอดรถตามกฎกระทรวงฉบับที่ 7 ตรวจกับผังที่ยื่นขออนุญาต',
        '4. ทางลาด ทางเดิน บันไดหน้า ดู A-502 (บันไดวน A-501) / แถบทึบที่ขอบคอร์ตและปลายทางเดินหน้า = ราวกันตก GR1-W สูง 1.10 ม. (ต่างระดับ 0.80 ม.) / ระบายน้ำรอบอาคาร SN-103 / ฐานรากใต้ลาน S-101', '5. เขตที่ดินด้านหลังต้องอยู่ที่ x ≥ 23.05 + ระยะร่นด้านหลัง (ลานบริการ F14 F26) ตรวจกับโฉนดก่อนวางผัง', f"6. ลานบริการหลัง: เฉพาะแถบลานคอนกรีตกว้าง {wr:.2f} ม. (x {x1:.2f}-{x1 + wr:.2f} 87.4 ตร.ม.) เป็นพื้น ค.ส.ล. หนา 0.10 ม. wire mesh 4 มม.@0.20 บนทรายบดอัด ระดับ +0.20 ลาด 1:100 ลงรางระบายน้ำหลัง x 17.50 "
        f"/ ส่วนที่เหลือถึงรั้ว x {FENCE['x']:.2f} เป็นหินคลุกบดอัดหนา 0.10 ม. ระดับ +0.20 "
        '/ รั้วตาข่ายเหล็กสูง 1.80 ม. (เส้น + กากบาท) แนว x 23.05 (ห่างขอบขุดถังบำบัด x 22.75 0.30 ม.: ตั้งรั้วหลังถมกลับบดอัดบ่อถังแล้วเท่านั้น / ท่อร้อยสายไฟฟ้าลานหลังเดินในรั้ว x ≤ 22.60) และด้านข้างแนวผนังข้างอาคาร y 67.58 / 117.63 (ราง U ข้างอาคาร y 66.70 / 118.38 อยู่นอกรั้ว) ' f"เสาปลายตั้งอิสระ x {EP['x']:.2f} (FN-EP ฐาน {EP['ftg'][0]:.2f}x{EP['ftg'][1]:.2f}x{EP['ftg'][2]:.2f} ห่างผนังนอกรางหลัง x {EP['ud_out']:.2f} {EP['clr']:.2f} ม. UR {EP['ur']:.2f}) "
        f"แผงรั้วยื่นข้ามรางหลัง {EP['Lc']:.2f} ม. หยุดห่างผนังอาคาร 50 มม. ไม่ยึดผนัง / เสา SHS50x50x2.3 @ ≤ {TP['spacing']:.2f} ม. ฐาน {TP['ftg'][0]:.2f}x{TP['ftg'][1]:.2f}x{TP['ftg'][2]:.2f} หลังฐาน {TP['ftg_top']:+.2f} (FN-P UR {TP['ur']:.2f} รูป 2) ห่างขอบราง / ฐานรากอื่น ≥ 0.30 ม. " f"+ ประตูบานคู่ 3.00 ม. (x 19.40-22.40 ที่ y 117.63 เสา FN-G รูป 2) เปิดเข้าด้านใน / กลอนตกลงปลอก Ø25 ในก้อนคอนกรีต {fn_item('FN-G')['plug'][0]:.2f}x{fn_item('FN-G')['plug'][1]:.2f}x{fn_item('FN-G')['plug'][2]:.2f} {len(fn_item('FN-G')['plugs'])} ก้อน " '/ รถดูดส้วมจอดหน้าประตู สายดูดถึงฝาถังบำบัด (เส้นศูนย์) / ทางรถด้านทิศเหนือกว้าง ≥ 3.00 ม. ตรวจกับเขตที่ดิน ถ้าไม่พอ ใช้รถสายยาวจอดถนนด้านข้าง [ตรวจยืนยัน] / ทางเดินข้างอาคาร 1.30 ม. ผิวเดียวกัน',
        '7. หมุดระดับ BM ±0.00 = หลังคันหินถนนกาญจนวนิช ตรงแนวกริด 3 (สัญลักษณ์วงกลมแบ่ง 4) ผู้รับจ้างตั้งหมุด BM ถาวร (หมุดทองเหลืองฝังแท่งคอนกรีต) และหมุดสำรอง BM2 นอกเขตก่อสร้าง ก่อนวางผัง ป้องกันไม่ให้ถูกรื้อ / ทับตลอดงาน ตรวจสอบระหว่าง BM-BM2 ทุกเดือน / ระดับทั้งหมดในชุดแบบ (ลาน +0.20 FFL +1.00 ฯลฯ) อ้างอิง BM นี้ ถ้าหลังคันหินไม่สม่ำเสมอ ผู้ควบคุมงานกำหนดค่าและบันทึกก่อนเริ่มงาน'], w=200)
    s.ref('SN-101')
    for r in ('A-501', 'A-502', 'S-101'): s.ref(r)
    fence_post_detail(s)
    return s

def fn_item(i):
    import json, os
    c = json.load(open(os.path.join(os.path.dirname(__file__), '..', 'calc', 'S_calc.json')))
    return [it for it in c['r10']['items'] if it['id'] == i][0]

def fence_post_detail(s):
    """R10-A03 / R12-S4 / R13-S3: typical fence post footing (FN-P) + gate hinge post FN-G (S_calc), elevation 1:50; end post FN-EP in the label."""
    TP = fn_item('FN-P'); EP = fn_item('FN-EP'); GP = fn_item('FN-G')
    b, d, zt, em = TP['ftg'][0], TP['ftg'][2], TP['ftg_top'], TP['embed']; zb = zt - d
    bg, dg, emg = GP['ftg'][0], GP['ftg'][2], GP['embed']; zbg = GP['ftg_top'] - dg
    k = 20.0; cx, ex, gx = 46.0, 58.0, 72.0; Z = lambda z: 36.0 + (z - zbg + 0.05) * k
    be, de, eme = EP['ftg'][0], EP['ftg'][2], EP['embed']; zbe = EP['ftg_top'] - de             # R14-S5: end post FN-EP drawn as its own footing
    s.rect(cx - b / 2 * k, Z(zb), b * k, d * k, 'THICK')                                  # fence footing, top flush with the yard +0.20
    s.rect(ex - be / 2 * k, Z(zbe), be * k, de * k, 'THICK')                               # end post footing FN-EP
    s.rect(ex - 0.025 * k, Z(EP['ftg_top'] - eme), 0.05 * k, (1.00 - EP['ftg_top'] + eme) * k, 'MED'); s.line((ex - 3, Z(1.00)), (ex + 3, Z(1.05)), 'THIN')
    s.rect(gx - bg / 2 * k, Z(zbg), bg * k, dg * k, 'THICK')                              # gate post footing
    s.line((cx - 14, Z(0.20)), (cx - b / 2 * k, Z(0.20)), 'MED'); s.line((cx + b / 2 * k, Z(0.20)), (ex - be / 2 * k, Z(0.20)), 'MED')
    s.line((ex + be / 2 * k, Z(0.20)), (gx - bg / 2 * k, Z(0.20)), 'MED')
    pg = GP.get('plug', [0.30, 0.30, 0.30]); xk = gx + 9.0
    s.line((gx + bg / 2 * k, Z(0.20)), (xk - pg[0] / 2 * k, Z(0.20)), 'MED'); s.line((xk + pg[0] / 2 * k, Z(0.20)), (xk + 4, Z(0.20)), 'MED')
    s.rect(xk - pg[0] / 2 * k, Z(0.20 - pg[2]), pg[0] * k, pg[2] * k, 'THICK')                # R14-B concrete plug at each drop-bolt sleeve
    s.rect(cx - 0.025 * k, Z(zt - em), 0.05 * k, (1.00 - zt + em) * k, 'MED')              # SHS50 post, embedded, drawn to the break at +1.00
    s.line((cx - 3, Z(1.00)), (cx + 3, Z(1.05)), 'THIN')
    s.rect(gx - 0.05 * k, Z(GP['ftg_top'] - emg), 0.10 * k, (1.00 - GP['ftg_top'] + emg) * k, 'MED')   # SHS100 gate post
    s.line((gx - 3, Z(1.00)), (gx + 3, Z(1.05)), 'THIN')
    for z in (0.35, 0.95): s.line((cx + 0.025 * k, Z(z)), (cx + 5, Z(z)), 'THIN')            # mesh rails (fence 1.80 high, cut)
    s.line((gx + 0.05 * k, Z(0.30)), (xk + 1, Z(0.30)), 'THIN'); s.line((gx + 0.05 * k, Z(0.95)), (xk + 1, Z(0.95)), 'THIN')   # leaf frame (cut)
    s.rect(gx + 0.05 * k, Z(0.80), 0.6, 2.0, 'THIN')                                       # hinge
    s.line((xk, Z(0.95)), (xk, Z(0.08)), 'MED'); s.rect(xk - 0.5, Z(0.05), 1.0, 0.15 * k, 'THIN')   # drop bolt into the GI sleeve (0.15) in the plug
    s.dim((cx - b / 2 * k, Z(zb)), (cx - b / 2 * k, Z(zt)), -10.0, value=d, chain='fpd2', h=2.0)
    s.dim((cx - b / 2 * k, Z(zt - em)), (cx - b / 2 * k, Z(zt)), -4.0, value=em, chain='fpd3', h=2.0)
    s.dim((ex + be / 2 * k, Z(EP['ftg_top'] - eme)), (ex + be / 2 * k, Z(EP['ftg_top'])), 2.5, value=eme, chain='fpd5', h=2.0)
    s.dim((ex - be / 2 * k, Z(zbe)), (ex + be / 2 * k, Z(zbe)), -7.0, value=be, chain='fpd6', h=2.0)
    s.dim((gx - bg / 2 * k, Z(zbg)), (gx + bg / 2 * k, Z(zbg)), -3.0, value=bg, chain='fpd4', h=2.0)
    for z in (zt, zb):
        s.text(cx - 17, Z(z), f'{z:+.2f}', 2.0, ha='r', va='m', kind='level')
    s.text(gx, Z(zbg) - 6.0, f'ก้นฐาน {zbg:+.2f}', 2.0, ha='c', va='t', kind='level')
    labels(s, [((cx, Z(0.70)), f"เสา SHS50x2.3 @ {TP['spacing']:.2f}"),
               ((gx, Z(0.60)), f"FN-G {GP['sec'].replace('x100x', 'x')} UR {GP['ur']:.2f}"),
               ((xk, Z(0.02)), f"กลอนตก Ø16 + ปลอก Ø25 ในก้อน {pg[0]:.2f}x{pg[1]:.2f}x{pg[2]:.2f}"),
               ((cx + 0.10 * k, Z(zt - 0.25)), f"FN-P {b:.2f}x{b:.2f}x{d:.2f} ฝัง {em:.2f} UR {TP['ur']:.2f}"),
               ((ex + 0.10 * k, Z(EP['ftg_top'] - 0.70)), f"FN-EP {be:.2f}x{be:.2f}x{de:.2f} ฝัง {eme:.2f} UR {EP['ur']:.2f}"),
               ((gx + 0.15 * k, Z(zbg + 0.40)), f"FN-G {bg:.2f}x{bg:.2f}x{dg:.2f} ฝัง {emg:.2f}"),
               ((gx + bg / 2 * k, Z(zbg + 0.05)), 'ห่างราง / ฐานอื่น ≥ 0.30')], 87, 84, 30, w=32)
    s.view_title(26, 16, 'ฐานเสารั้ว / เสาประตู (หมายเหตุ 6)', '1:50', num='2')
    s.tag('member', 'FN-G')

def plan():
    return [('G-001', 'ปกและสารบัญแบบ', g001), ('G-002', 'หมายเหตุทั่วไป สัญลักษณ์ และข้อกฎหมาย', g002), ('G-003', 'ผังบริเวณ', g003)]
