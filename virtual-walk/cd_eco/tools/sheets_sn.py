"""Sanitary sheets SN-xxx. Numbers from calc/SN_calc.json (calc_sn.py)."""
import sys; sys.dont_write_bytecode = True
import re, math, collections
import numpy as np
import proj, draw_common as D
from sheetlib import Sheet, View, text_size
from sheets_a import notes, leader
from sheets_s import place

FIX = [('WC1', 'สุขภัณฑ์ชักโครก ฟลัชวาล์ว (ห้องส้วมทั่วไป)', 'WC', ('men', 'women', 'women_annex')),
       ('WC2', 'สุขภัณฑ์ชักโครกผู้พิการ สูง 0.45 ม. ฟลัชวาล์วแบบคันโยก', 'WC', ('acc',)),
       ('UR1', 'โถปัสสาวะชาย ฟลัชวาล์วอัตโนมัติ (12 ชุด รวมเพิ่ม F3)', 'UR', ('men', 'men_add')),
       ('LAV1', 'อ่างล้างมือฝังเคาน์เตอร์ ก๊อกปิดอัตโนมัติ', 'LAV', ('men', 'women', 'women_add')),
       ('LAV2', 'อ่างล้างมือผู้พิการ แขวนผนัง ใต้อ่างโล่ง สูง 0.75 ม.', 'LAV', ('acc',)),
       ('SH1', 'ฝักบัวอาบน้ำ (ไม่มีเครื่องทำน้ำอุ่น)', 'SH', ('men', 'women')),
       ('MS1', 'อ่างล้างไม้ถูพื้น (ห้องแม่บ้าน)', 'MS', ('maid',)),
       ('GB1', 'ราวจับสแตนเลส Ø 32 มม. ห้องน้ำผู้พิการ รูปตัว L + ราวพับ', None, ())]

def n_fix(P, grp, keys):
    if not grp: return 1
    return sum(len(P['sanitary_fixtures'][grp][k]) for k in keys if isinstance(P['sanitary_fixtures'][grp].get(k), list))

def sn_plan(no, title, P):
    s = Sheet(no, title, 'SN', '1:200')
    V = D.plan_view(s, 200, oy=258, x_top=-7.6)
    D.plan_base(s, V, 'ffl', P, doors_tags=False, rooms=False)
    return s, V

def pipe(s, V, pts, lay='MED', label=None, placed=None, at=0.5):
    V.pline([tuple(p) for p in pts], lay)
    if label:
        L = [np.linalg.norm(np.subtract(b, a)) for a, b in zip(pts[:-1], pts[1:])]; t = at * sum(L); i = 0
        while t > L[i] and i < len(L) - 1: t -= L[i]; i += 1
        p = np.add(pts[i], np.subtract(pts[i + 1], pts[i]) * t / max(L[i], 1e-6))
        place(s, V.P(tuple(p)), label, 2.0, placed if placed is not None else [], [(0, 3.2), (0, -3.2), (0, 6.4), (0, -6.4), (12, 3.2), (-12, 3.2)], kind='tag')

# ------------------------------------------------------------------ SN-001
def sn001(P):
    s = Sheet('SN-001', 'หมายเหตุทั่วไป และตารางสุขภัณฑ์', 'SN', '-')
    SN = P['SN']
    rows = [[c, d, str(n_fix(P, g, k))] for c, d, g, k in FIX]
    s.text(26, 274, 'ตารางสุขภัณฑ์', 2.6, bold=True, kind='title')
    yy = s.table(26, 270, [('รหัส', 14, 'c'), ('รายการ', 120, 'l'), ('จำนวน', 16, 'c')], rows, h=2.0, wrap=True)
    s.notes['schedule'] = {'fixture': [r[0] for r in rows]}
    nm = {'WC_men': 'ส้วมชาย (รวมผู้พิการ)', 'UR': 'โถปัสสาวะ', 'LAV_men': 'อ่างล้างมือชาย (รวมผู้พิการ)', 'WC_women': 'ส้วมหญิง', 'LAV_women': 'อ่างล้างมือหญิง'}
    rows = [[nm.get(c['item'], c['item']), str(c['req']), str(c['have']), 'ผ่าน' if c['ok'] else 'ไม่ผ่าน'] for c in SN['fixture_check']]
    s.text(26, yy - 8, f"ตรวจจำนวนตามกฎกระทรวงฉบับที่ 39 ตาราง 2 (17) อาคารพาณิชย์/ชุมนุมคน {SN['units']} หน่วย ({SN['area']:.0f} ตร.ม.)", 2.4, bold=True, kind='title')
    yy = s.table(26, yy - 12, [('รายการ', 70, 'l'), ('ต้องการ', 22, 'c'), ('มี', 22, 'c'), ('ผล', 22, 'c')], rows, h=2.0)
    yy = notes(s, 192, 272, ['1. มาตรฐาน', 'กฎกระทรวงฉบับที่ 39 (2537) / กฎกระทรวงฉบับที่ 33 ไม่บังคับ / ประมวลหลักการปฏิบัติวิชาชีพ วสท. ระบบประปาและสุขาภิบาล / มาตรฐานน้ำทิ้งอาคาร ประกาศกระทรวงทรัพยากรธรรมชาติฯ'], w=150)
    yy = notes(s, 192, yy - 4, ['2. ระบบน้ำประปา', f"{SN['supply']['meter']} / {SN['supply']['feed']}", f"ปริมาณใช้น้ำ {SN['demand_m3d']} ลบ.ม./วัน ถังเก็บ {SN['tank']['n']} x {SN['tank']['each_m3']:.0f} ลบ.ม. = 1 วัน / WSFU {SN['wsfu']} อัตราสูงสุด {SN['peak']} ล./วินาที",
        f"ปั๊ม {SN['pump']['q_lpm']} ล./นาที ที่ {SN['pump']['H']} ม. มอเตอร์ {SN['pump']['motor']} kW: {SN['pump']['type']}", f"ท่อเมน {SN['supply']['main']} ความเร็ว {SN['supply']['v']} ม./วินาที",
        'ท่อน้ำดีในอาคาร PPR PN20 / PVC 13.5 เดินลอยยึดผนังทุก 1.50 ม. ทดสอบแรงดัน 1.5 เท่าของแรงดันใช้งาน 2 ชม. ไม่รั่ว'], w=150)
    yy = notes(s, 192, yy - 4, ['3. ระบบน้ำเสีย', f"แยกท่อส้วม (โสโครก) และท่อน้ำทิ้ง / ท่อส้วม PVC 8.5 Ø 100 มม. ลาด 1:10 (ไม่น้อยกว่ากฎกระทรวง) ท่อน้ำทิ้ง Ø 75 มม. ลาด 1:50 / DFU ส้วม {SN['dfu']['soil']} น้ำทิ้ง {SN['dfu']['waste']}",
        f"{SN['vent']} / บ่อตรวจ (cleanout) ทุกจุดเลี้ยว และทุก 15 ม.", f"{SN['septic']['type']} {SN['septic']['n']} ถัง x {SN['septic']['each']:.0f} ลบ.ม. รับ {SN['septic']['Q']:.0f} ลบ.ม./วัน {SN['septic']['effluent']}",
        f"น้ำทิ้ง: {SN['septic']['outlet']}"], w=150)
    yy = notes(s, 192, yy - 4, ['4. ระบบระบายน้ำฝน', f"ความเข้มฝน {P['sanitary']['rain']['intensity_mm_h']} มม./ชม. / รางน้ำหลังคา + ท่อลง PVC Ø 100 มม. (SN-103) / {SN['storm']['pipe']}",
        'น้ำร้อน: ' + SN['water_heater']], w=150)
    for r in ('SN-101', 'SN-102', 'SN-103'): s.ref(r)
    return s

# ------------------------------------------------------------------ SN-101 water
def sn101(P):
    s, V = sn_plan('SN-101', 'ผังระบบน้ำประปา', P)
    SN = P['SN']; pl = []
    meter = (-7.0, 114.0); tank = SN['tank']['at']; pump = SN['pump']['at']
    q = V.P(meter); s.rect(q[0] - 2, q[1] - 1.5, 4, 3, 'MED'); place(s, q, 'มาตรวัดน้ำ 25 มม.', 2.0, pl, [(0, -4.5), (12, 0)], kind='tag')
    pipe(s, V, [meter, (-7.0, 118.3), (18.4, 118.3), (18.4, tank[1] + 1.4)], 'HIDDEN', f"PE Ø {32} ฝังดิน 0.50 ม.", pl, at=0.45)
    for i in range(SN['tank']['n']):
        V.circle((tank[0], tank[1] - 1.2 + i * 2.6), 1.15, 'MED')
    place(s, V.P((tank[0], tank[1])), f"ถังเก็บน้ำ {SN['tank']['n']} x {SN['tank']['each_m3']:.0f} ลบ.ม.", 2.0, pl, [(0, -8.5)], kind='tag')
    q = V.P(tuple(pump)); s.rect(q[0] - 2.5, q[1] - 2.5, 5, 5, 'MED'); s.circle(q, 1.6, 'THIN')
    place(s, q, f"ปั๊ม {SN['pump']['q_lpm']} ล./นาที {SN['pump']['H']} ม.", 2.0, pl, [(0, -13)], kind='tag')
    V.line((tank[0], tank[1] + 1.4), (pump[0], pump[1] - 0.5), 'MED')
    main = [tuple(pump), (16.6, pump[1]), (16.6, 95.0)]
    pipe(s, V, main, 'MED', 'เมน Ø 65', pl, at=0.3)
    B = {b['group']: b for b in SN['branches']}
    br = [(list(B)[0], [(16.6, 93.0), (11.0, 93.0), (11.0, 89.2)]), (list(B)[1], [(16.6, 95.0), (16.6, 96.8), (11.2, 96.8), (11.2, 108.0)]),
          (list(B)[2], [(11.0, 93.0), (10.66, 93.0), (10.66, 90.2), (7.6, 90.2), (7.6, 92.6)])]
    for k, pts in br: pipe(s, V, pts, 'MED', f"Ø {B[k]['nom']}", pl, at=0.5)
    for f in P['sanitary_fixtures'].values():
        for k, pts in f.items():
            if isinstance(pts, list):
                for p in pts: q = V.P(tuple(p)); s.circle(q, 0.5, 'THIN', fillc='#000')
    s.view_title(26, 104, 'ผังระบบน้ำประปา', '1:200', num='1'); s.north(120, 72, ang=-90); s.scale_bar(26, 92, 200)
    rows = [[b['group'], str(b['wsfu']), f"{b['q_ls']}", f"{b['nom']}", f"{b['v']}"] for b in SN['branches']]
    yy = s.table(140, 104, [('กลุ่มท่อแยก', 56, 'l'), ('WSFU', 14, 'c'), ('ล./วินาที', 18, 'c'), ('Ø มม.', 14, 'c'), ('ม./วินาที', 18, 'c')], rows, h=2.0)
    notes(s, 140, yy - 6, ['หมายเหตุ', '1. เส้นประ = ท่อฝังดิน เส้นเต็ม = ท่อเดินลอยในอาคาร สูง +3.40 ใต้ฝ้าห้องน้ำ / จุดดำ = จุดต่อสุขภัณฑ์', '2. ประตูน้ำ (gate valve) ต้นทางทุกกลุ่มท่อแยก + ทุกห้อง / check valve หลังปั๊ม',
        '3. รายละเอียดผังขยายห้องน้ำ A-401 A-402 / ไอโซเมตริก SN-201'], w=200)
    for r in ('A-401', 'A-402', 'SN-201'): s.ref(r)
    return s

# ------------------------------------------------------------------ SN-102 waste
def runs(P):
    out = []
    for r in P['SN']['soil']:
        m = re.search(r'\(([-\d.]+), ([-\d.]+)\)', r['run']); out.append((r, (float(m.group(1)), float(m.group(2)))))
    return out

def sn102(P):
    s, V = sn_plan('SN-102', 'ผังระบบน้ำเสีย และถังบำบัด', P)
    SN = P['SN']; st = SN['septic']; pl = []
    sx, sy = st['at']
    for i in range(st['n']): V.pline([(sx - 1.0, sy - 2.6 + i * 2.7), (sx + 1.0, sy - 2.6 + i * 2.7), (sx + 1.0, sy - 0.2 + i * 2.7), (sx - 1.0, sy - 0.2 + i * 2.7)], 'MED', True)
    place(s, V.P((sx, sy)), f"ถังบำบัด aerobic {st['n']} x {st['each']:.0f} ลบ.ม.", 2.0, pl, [(14, 0), (0, -10), (0, 10)], bold=True, kind='tag')
    for r, (x, y) in runs(P):
        pts = [(x, y), (17.6, y), (17.6, sy - 1.4), (sx - 1.0, sy - 1.4)] if abs(y - sy) > 0.5 else [(x, y), (sx - 1.0, y)]
        pipe(s, V, pts, 'THICK', f"Ø 100 1:10 IL {D.fmt_lv(r['inv_tank'])}", pl, at=0.3)
        q = V.P((x, y)); s.circle(q, 1.2, 'MED')
    for p in P['sanitary_fixtures']['FD']['fixed']:
        q = V.P(tuple(p)); s.circle(q, 1.0, 'THIN'); s.line((q[0] - 0.7, q[1]), (q[0] + 0.7, q[1]), 'THIN')
    pipe(s, V, [(sx + 1.0, sy), (20.6, sy), (20.6, 117.9)], 'HIDDEN', 'น้ำทิ้งหลังบำบัด Ø 100', pl, at=0.6)
    s.view_title(26, 104, 'ผังระบบน้ำเสีย', '1:200', num='1'); s.north(120, 72, ang=-90); s.scale_bar(26, 92, 200)
    rows = [[r['run'], f"{r['L']}", r['slope'], D.fmt_lv(r['inv_start']), D.fmt_lv(r['inv_tank']), f"{r['depth_below_site']:.2f}"] for r in SN['soil']]
    yy = s.table(140, 104, [('แนวท่อส้วม', 66, 'l'), ('ยาว ม.', 14, 'c'), ('ลาด', 12, 'c'), ('IL ต้น', 16, 'c'), ('IL ถัง', 16, 'c'), ('ลึกจากลาน', 18, 'c')], rows, h=2.0, wrap=True)
    notes(s, 140, yy - 6, ['หมายเหตุ', '1. เส้นหนา = ท่อส้วม PVC 8.5 Ø 100 มม. ลาด 1:10 ฝังใต้พื้น / วงกลม = จุดต่อโถส้วมกลุ่มแรก / วงกลมขีด = floor drain Ø 75 ลาด 1:50',
        f"2. ถังบำบัดฝังดินหลังอาคาร ท่อเข้า IL {D.fmt_lv(st['inlet_inv'])} ฐานคอนกรีตตามผู้ผลิต + ท่อระบายอากาศ / ฝาเปิดดูดตะกอนเข้าถึงได้", '3. ท่ออากาศ Ø 50 ขึ้นเหนือหลังคา (SN-201)'], w=200)
    s.ref('SN-201')
    return s

# ------------------------------------------------------------------ SN-103 rain
def sn103(P):
    s = Sheet('SN-103', 'ผังระบบระบายน้ำฝน', 'SN', '1:200')
    V = D.plan_view(s, 200, oy=258, x_top=-7.6)
    D.grids(s, V); D.envelope(s, V)
    SN = P['SN']; pl = []
    for r in SN['rain']:
        for p in r['dps']:
            q = V.P(tuple(p)); s.circle(q, 1.4, 'MED'); s.circle(q, 0.5, 'THIN', fillc='#000')
    gx = P['gx']; y0, y1 = 67.58, 117.63
    for x in (gx['A'] + 0.3, gx['B'] - 0.3): V.line((x, y0), (x, y1), 'THIN')
    ch = [(-6.0, y0 - 0.5), (17.7, y0 - 0.5), (17.7, y1 + 0.5), (-6.0, y1 + 0.5)]
    pipe(s, V, [ch[1], ch[2]], 'THICK', 'รางยู 0.30 ม. ลาด 1:300', pl, at=0.5)
    V.line(ch[0], ch[1], 'THICK'); V.line(ch[2], ch[3], 'THICK')
    o = SN['storm']['outfall']['at']
    for yy_ in (y0 - 0.5, y1 + 0.5): V.line((-6.0, yy_), (-7.4, yy_), 'HIDDEN')
    place(s, V.P((-6.6, y1 + 0.5)), 'PVC Ø 200 ลอดทางเดิน → รางสาธารณะ', 2.0, pl, [(0, 11), (0, -4)], kind='tag')
    place(s, V.P((-6.6, y0 - 0.5)), 'PVC Ø 200 ลอดทางเดิน → รางสาธารณะ', 2.0, pl, [(0, 11), (0, -4)], kind='tag')
    s.view_title(26, 104, 'ผังระบบระบายน้ำฝน', '1:200', num='1'); s.north(120, 72, ang=-90); s.scale_bar(26, 92, 200)
    rows = [[r['side'], r['face'], f"{r['A']:.0f}", f"{r['Q']:.2f}", f"{r['dp']} x Ø {r['dp_nom']}", f"{r['ur']:.2f}"] for r in SN['rain']]
    yy = s.table(140, 104, [('แนว', 10, 'c'), ('พื้นที่หลังคา', 92, 'l'), ('ตร.ม.', 14, 'c'), ('ล./วินาที', 16, 'c'), ('ท่อลง', 22, 'c'), ('UR ราง', 14, 'c')], rows, h=2.0, wrap=True)
    notes(s, 140, yy - 6, ['หมายเหตุ', f"1. {SN['rain'][0]['gutter']} ภายในหลัง parapet ท่อลง PVC 8.5 Ø 100 มม. ยึดเสาทุก 1.50 ม. ลงรางยู", f"2. {SN['storm']['pipe']} (Q {SN['storm']['Q_total']} ล./วินาที UR {SN['storm']['ur']})",
        '3. ช่องน้ำล้นปลายรางทุกช่วง (A-601 D1)'], w=200)
    s.ref('A-601')
    return s

# ------------------------------------------------------------------ SN-201 riser diagrams
def box(s, x, y, w, h, txt, lay='MED'):
    s.rect(x - w / 2, y - h / 2, w, h, lay); s.text(x, y, txt, 2.0, ha='c', va='m', kind='note')

def sn201(P):
    s = Sheet('SN-201', 'ไดอะแกรมท่อน้ำดีและท่อน้ำเสีย', 'SN', '-')
    SN = P['SN']
    s.view_title(26, 270, 'ไดอะแกรมระบบน้ำดี (ไม่ตามมาตราส่วน)', '-', num='1')
    y = 230
    box(s, 50, y, 30, 10, 'มาตรวัด 25 มม.'); s.line((65, y), (85, y), 'MED'); s.text(75, y + 2, 'PE Ø 32', 2.0, ha='c', kind='tag')
    box(s, 105, y, 38, 10, f"ถัง {SN['tank']['n']} x {SN['tank']['each_m3']:.0f} ลบ.ม."); s.line((124, y), (140, y), 'MED')
    box(s, 158, y, 34, 10, f"ปั๊ม {SN['pump']['motor']} kW x 2"); s.line((175, y), (195, y), 'MED'); s.text(185, y + 2, 'Ø 65', 2.0, ha='c', kind='tag')
    s.line((195, y + 30), (195, y - 30), 'THICK')
    for i, b in enumerate(SN['branches']):
        yy = y + 24 - i * 24; s.line((195, yy), (225, yy), 'MED'); s.text(210, yy + 2, f"Ø {b['nom']}", 2.0, ha='c', kind='tag')
        box(s, 268, yy, 84, 10, f"{b['group']} WSFU {b['wsfu']}")
    s.view_title(26, 168, 'ไดอะแกรมระบบน้ำเสีย (ไม่ตามมาตราส่วน)', '-', num='2')
    y = 128; st = SN['septic']
    for i, (r, _) in enumerate(runs(P)):
        yy = y + 18 - i * 12; box(s, 70, yy, 80, 8, r['run']); s.line((110, yy), (190, yy - 4 - i * 0.5), 'THICK')
        s.text(150, yy + 1.2, f"Ø 100 ลาด {r['slope']} ยาว {r['L']} ม. IL {D.fmt_lv(r['inv_tank'])}", 2.0, ha='c', va='b', kind='tag')
    s.line((190, y + 20), (190, y - 22), 'THICK')
    box(s, 225, y, 60, 12, f"ถังบำบัด {st['n']} x {st['each']:.0f} ลบ.ม."); s.line((190, y), (195, y), 'THICK')
    s.line((255, y), (280, y), 'HIDDEN'); box(s, 305, y, 46, 10, 'บ่อพัก → รางสาธารณะ')
    s.line((70, y + 22), (70, y + 34), 'MED'); s.text(72, y + 30, 'ท่ออากาศ Ø 50 เหนือหลังคา 0.30 ม.', 2.0, va='m', kind='note')
    s.para(26, 70, f"หมายเหตุ: ท่ออากาศทุกกลุ่มส้วม {SN['vent']} / บ่อตรวจทุกจุดเลี้ยว / น้ำทิ้ง floor drain และอ่างล้างมือ ต่อเข้าถังบำบัดร่วมกัน (ระบบรวม) ตามกฎกระทรวง ไม่ปล่อยลงรางระบายน้ำโดยตรง", 300, 2.0, kind='note')
    return s

# ------------------------------------------------------------------ SN-301 details
def sn301(P):
    s = Sheet('SN-301', 'รายละเอียดงานสุขาภิบาล', 'SN', 'ไม่ตามมาตราส่วน')
    st = P['SN']['septic']
    x0, y0 = 70, 200
    s.view_title(26, 270, 'D1 ถังบำบัดน้ำเสียฝังดิน', '-', num='D1')
    s.line((x0 - 40, y0 + 40), (x0 + 90, y0 + 40), 'THICK'); s.rect(x0, y0, 60, 32, 'MED'); s.rect(x0 - 4, y0 - 6, 68, 6, 'MED')
    for cx in (x0 + 15, x0 + 45): s.rect(cx - 5, y0 + 32, 10, 8, 'THIN')
    s.line((x0 - 30, y0 + 26), (x0, y0 + 26), 'THICK'); s.line((x0 + 60, y0 + 22), (x0 + 90, y0 + 22), 'THICK')
    leader(s, (x0 - 15, y0 + 26), (x0 - 25, y0 + 52), f"ท่อเข้า Ø 100 IL {D.fmt_lv(st['inlet_inv'])}", ha='l')
    leader(s, (x0 + 75, y0 + 22), (x0 + 100, y0 + 10), 'ท่อออก Ø 100 → บ่อพัก')
    leader(s, (x0 + 30, y0 - 3), (x0 + 100, y0 - 10), 'ฐาน ค.ส.ล. 0.15 ม. DB12@0.20 + ยึดกันลอย')
    leader(s, (x0 + 15, y0 + 38), (x0 + 100, y0 + 50), 'ฝาเปิด ดูดตะกอนปีละ 1 ครั้ง')
    leader(s, (x0 + 45, y0 + 16), (x0 + 100, y0 + 30), f"ถังสำเร็จรูป aerobic {st['each']:.0f} ลบ.ม. (2 ถัง)")
    x0, y0 = 250, 215
    s.view_title(200, 270, 'D2 รางระบายน้ำรูปตัวยู', '-', num='D2')
    s.pline([(x0 - 22, y0 + 30), (x0 - 22, y0), (x0 + 22, y0), (x0 + 22, y0 + 30)], 'THICK'); s.pline([(x0 - 15, y0 + 30), (x0 - 15, y0 + 7), (x0 + 15, y0 + 7), (x0 + 15, y0 + 30)], 'MED')
    s.line((x0 - 16, y0 + 30), (x0 + 16, y0 + 30), 'MED')
    leader(s, (x0, y0 + 30), (x0 + 30, y0 + 42), 'ฝาตะแกรงเหล็ก 25 x 5 มม.')
    leader(s, (x0 + 18, y0 + 15), (x0 + 30, y0 + 20), 'ค.ส.ล. หนา 0.10 ม. DB9@0.20')
    s.text(x0, y0 - 5, 'กว้างใน 0.30 ม. ลึกเฉลี่ย 0.35 ม. ลาด 1:300', 2.0, ha='c', va='t', kind='note')
    x0, y0 = 70, 90
    s.view_title(26, 140, 'D3 ท่อระบายพื้น / บ่อตรวจ', '-', num='D3')
    s.line((x0 - 40, y0 + 20), (x0 + 40, y0 + 20), 'THICK'); s.rect(x0 - 6, y0 + 8, 12, 12, 'MED'); s.line((x0, y0 + 8), (x0, y0 - 10), 'MED'); s.line((x0, y0 - 10), (x0 + 40, y0 - 14), 'MED')
    leader(s, (x0, y0 + 20), (x0 + 50, y0 + 30), 'ตะแกรงสแตนเลส + กันกลิ่น Ø 75')
    leader(s, (x0 + 25, y0 - 12), (x0 + 50, y0 - 2), 'ท่อ PVC Ø 75 ลาด 1:50')
    leader(s, (x0 - 30, y0 + 20), (x0 - 20, y0 + 34), 'พื้นลาด 1:100 เข้าจุดระบาย', ha='l')
    x0, y0 = 250, 90
    s.view_title(200, 140, 'D4 ฐานถังเก็บน้ำ / ปั๊ม', '-', num='D4')
    s.rect(x0 - 30, y0, 60, 6, 'MED'); s.circle((x0 - 12, y0 + 22), 15, 'MED'); s.rect(x0 + 12, y0 + 6, 14, 10, 'MED')
    leader(s, (x0, y0 + 3), (x0 - 10, y0 - 10), 'ฐาน ค.ส.ล. หนา 0.15 ม. DB12@0.20 สูงจากลาน 0.10 ม.', ha='r')
    leader(s, (x0 + 19, y0 + 16), (x0 + 40, y0 + 30), 'ปั๊ม + ถังแรงดัน + หลังคาคลุม')
    return s

def plan():
    return [('SN-001', 'หมายเหตุทั่วไป และตารางสุขภัณฑ์', sn001), ('SN-101', 'ผังระบบน้ำประปา', sn101), ('SN-102', 'ผังระบบน้ำเสีย และถังบำบัด', sn102),
            ('SN-103', 'ผังระบบระบายน้ำฝน', sn103), ('SN-201', 'ไดอะแกรมท่อน้ำดีและท่อน้ำเสีย', sn201), ('SN-301', 'รายละเอียดงานสุขาภิบาล', sn301)]
