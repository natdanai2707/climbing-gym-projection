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
    s.text(26, yy - 8, f"ตรวจจำนวนตามกฎกระทรวงฉบับที่ 39 ตาราง 2 (17) สถานกีฬาในร่ม {SN['units']} หน่วย ({SN['area']:.0f} ตร.ม.)", 2.4, bold=True, kind='title')
    yy = s.table(26, yy - 12, [('รายการ', 70, 'l'), ('ต้องการ', 22, 'c'), ('มี', 22, 'c'), ('ผล', 22, 'c')], rows, h=2.0)
    yy = notes(s, 192, 272, ['1. มาตรฐาน', 'กฎกระทรวงฉบับที่ 39 (2537) / กฎกระทรวงฉบับที่ 33 ไม่บังคับ / ประมวลหลักการปฏิบัติวิชาชีพ วสท. ระบบประปาและสุขาภิบาล / มาตรฐานน้ำทิ้งอาคาร ประกาศกระทรวงทรัพยากรธรรมชาติฯ'], w=150)
    yy = notes(s, 192, yy - 4, ['2. ระบบน้ำประปา', f"{SN['supply']['meter']} / {SN['supply']['feed']}", f"ปริมาณใช้น้ำ {SN['demand_m3d']} ลบ.ม./วัน ถังเก็บ {SN['tank']['n']} x {SN['tank']['each_m3']:.0f} ลบ.ม. = 1 วัน / WSFU {SN['wsfu']} อัตราสูงสุด {SN['peak']} ล./วินาที",
        f"ปั๊ม {SN['pump']['q_lpm']} ล./นาที ที่ {SN['pump']['H']} ม. มอเตอร์ {SN['pump']['motor']} kW: {SN['pump']['type']}", f"ท่อเมน {SN['supply']['main']} ความเร็ว {SN['supply']['v']} ม./วินาที",
        'ท่อน้ำดีในอาคาร PVC ชั้น 13.5 (ขนาดคำนวณจากรูในของ PVC 13.5) เดินลอยยึดผนังทุก 1.50 ม. ทดสอบแรงดัน 1.5 เท่าของแรงดันใช้งาน 2 ชม. ไม่รั่ว'], w=150)
    yy = notes(s, 192, yy - 4, ['3. ระบบน้ำเสีย', f"แยกท่อส้วม (โสโครก) และท่อน้ำทิ้ง / ท่อส้วม PVC 8.5 Ø 100 มม. ลาด 1:10 (ไม่น้อยกว่ากฎกระทรวง) ท่อน้ำทิ้ง Ø 75 มม. ลาด 1:50 / DFU ส้วม {SN['dfu']['soil']} น้ำทิ้ง {SN['dfu']['waste']}",
        f"ท่อน้ำทิ้ง Ø 75: IL ต้น ≤ {D.fmt_lv(SN['waste'][0]['il_start'])} (หลังท่อต่ำกว่าท้องพื้น +0.85 ≥ 0.05 ม.) ลาด 1:50 ต่อเข้าท่อส้วมภายในช่องคานคอดินเดียวกัน ไม่ลอดคาน / ท่อส้วมลอดคานคอดิน: หลังท่อ ≤ ท้องคาน - 0.05 (GB1 ≤ {D.fmt_lv(SN['gb_check']['gb1_lim'])} GB2 ≤ {D.fmt_lv(SN['gb_check']['gb2_lim'])}) ระดับตาม SN-102",
        f"{SN['vent']} / บ่อตรวจ (cleanout) ทุกจุดเลี้ยว และทุก 15 ม.", f"{SN['septic']['type']} {SN['septic']['n']} ถัง x {SN['septic']['each']:.0f} ลบ.ม. รับ {SN['septic']['Q']:.0f} ลบ.ม./วัน {SN['septic']['effluent']}",
        f"น้ำทิ้ง: {SN['septic']['outlet']}"], w=150)
    yy = notes(s, 192, yy - 4, ['4. ระบบระบายน้ำฝน', f"ความเข้มฝนออกแบบ {P['sanitary']['rain']['intensity_mm_h']} มม./ชม. ({P['sanitary']['rain']['note']}) / รางน้ำหลังคา + ช่องรับน้ำ + ท่อลง PVC Ø 100 มม. UR ≤ 1.0 (SN-103) / ช่องน้ำล้นทะลุ parapet รับ Q เต็ม (A-601) / {SN['storm']['pipe']}",
        'น้ำร้อน: ' + SN['water_heater']], w=150)
    for r in ('SN-101', 'SN-102', 'SN-103'): s.ref(r)
    return s

# ------------------------------------------------------------------ SN-101 water
def sn101(P):
    s, V = sn_plan('SN-101', 'ผังระบบน้ำประปา', P)
    SN = P['SN']; pl = []
    meter = tuple(P['site']['utilities']['water']['at']); meter = (-8.5, meter[1]); tank = SN['tank']['at']; pump = SN['pump']['at']
    q = V.P(meter); s.rect(q[0] - 2, q[1] - 1.5, 4, 3, 'MED'); place(s, q, 'มาตรวัดน้ำ 25 มม.', 2.0, pl, [(0, 4.0), (6, 4.0)], kind='tag')
    pipe(s, V, [meter, (-8.5, 65.8), (21.6, 65.8), (21.6, tank[1] - 1.2), (20.75, tank[1] - 1.2)], 'HIDDEN')
    q = V.P((4.0, 65.8)); s.mtext(q[0] - 1.5, q[1] + 1.0, ['PE Ø 32', 'ฝังดิน 0.50 ม.'], 2.0, lh=2.4, ha='r', kind='tag'); pl.append((q[0] - 16, q[1] - 5, q[0] - 1, q[1] + 3))
    for i in range(SN['tank']['n']):
        V.circle((tank[0], tank[1] - 1.2 + i * 2.6), 1.15, 'MED')
    place(s, V.P((tank[0], tank[1])), f"ถังเก็บน้ำ {SN['tank']['n']} x {SN['tank']['each_m3']:.0f} ลบ.ม.", 2.0, pl, [(0, -8.5)], kind='tag')
    V.pline([(pump[0] - 0.75, pump[1] - 1.0), (pump[0] + 0.75, pump[1] - 1.0), (pump[0] + 0.75, pump[1] + 1.0), (pump[0] - 0.75, pump[1] + 1.0)], 'MED', closed=True)
    for dy_ in (-0.45, 0.45): s.circle(V.P((pump[0], pump[1] + dy_)), 1.2, 'THIN')
    q = V.P(tuple(pump)); place(s, q, f"ห้องปั๊ม 1.5 x 2.0 ม.: ปั๊ม 2 ชุด {SN['pump']['q_lpm']} ล./นาที {SN['pump']['H']} ม. + ถังแรงดัน + PC-1", 2.0, pl, [(-14, -9), (14, -9), (0, -9), (0, 9)], kind='tag')
    V.line((tank[0], tank[1] - 2.35), (pump[0], pump[1] + 0.5), 'MED')
    CS = {c['id']: c for c in SN['ceiling']['services']}       # coordinated ceiling routes (SN calc ceiling_coord)
    main = [tuple(p_) for p_ in CS['W-main']['route']]
    pipe(s, V, main, 'MED', None, pl, at=0.3)
    q = V.P((17.8, pump[1] + 1.6)); place(s, q, f"เมน Ø {SN['supply']['main_nom']}", 2.0, pl, [(0, 0), (0, -4), (6, 0)], kind='tag')
    B = {b['group']: b for b in SN['branches']}
    br = [(list(B)[0], [tuple(p_) for p_ in CS['W-R09']['route']]), (list(B)[1], [tuple(p_) for p_ in CS['W-R10']['route']]),
          (list(B)[2], [tuple(p_) for p_ in CS['W-R07']['route']])]
    for k_ in ('V-col', 'V-S2', 'V-N', 'V-S3', 'D-R07'): V.pline([tuple(p_) for p_ in CS[k_]['route']], 'VENT')     # air routes (SN-102 / E-301) for coordination
    for x_ in SN['ceiling']['crossings']:
        q = V.P(tuple(x_['at'])); s.circle(q, 1.0, 'THIN')
    for k, pts in br:
        pipe(s, V, pts, 'MED', f"Ø {B[k]['nom']}", pl, at=0.5)
        a0, a1 = np.array(pts[0], float), np.array(pts[1], float); u = (a1 - a0) / np.linalg.norm(a1 - a0)
        gv(s, V, tuple(a0 + u * 0.6), u)
    # R11-E04: W-R10 branches inside the R10 / R11 ceilings: row headers (labelled) + one drop per flush valve / basin group (SN calc fx_branches)
    for c_ in SN['ceiling']['services']:
        if not c_.get('branch'): continue
        pts = [tuple(p_) for p_ in c_['route']]
        if c_['id'] in ('W-R10a', 'W-R11r'): pipe(s, V, pts, 'MED', f"Ø {c_['nom']}", pl, at=0.5)
        else: V.pline(pts, 'MED')
    hb = list(B)[3]; pipe(s, V, [(20.6, pump[1] - 0.5), (20.6, 70.0)], 'MED', f"Ø {B[hb]['nom']} ก๊อกสนาม 2 จุด (หลังแนวคอยล์ร้อน)", pl, at=0.45)
    gv(s, V, (20.6, pump[1] - 1.0), np.array([0.0, -1.0]))
    for yb in (84.0, 70.0): V.circle((20.6, yb), 0.3, 'MED')
    for f in P['sanitary_fixtures'].values():
        for k, pts in f.items():
            if isinstance(pts, list):
                for p in pts: q = V.P(tuple(p)); s.circle(q, 0.5, 'THIN', fillc='#000')
    s.view_title(26, 104, 'ผังระบบน้ำประปา', '1:200', num='1'); s.north(128, 100, ang=-90, r=5.0); s.scale_bar(26, 92, 200)
    rows = [[b['group'], str(b['wsfu']), f"{b['q_ls']}", f"{b['nom']}", f"{b['v']}"] for b in SN['branches']]
    yy = s.table(140, 104, [('กลุ่มท่อแยก', 50, 'l'), ('WSFU', 12, 'c'), ('ล./วินาที', 16, 'c'), ('Ø มม.', 12, 'c'), ('ม./วินาที', 16, 'c')], rows, h=2.0)
    CC = SN['ceiling']; bw_, ba_ = CC['band']['water'], CC['band']['air']
    notes(s, 140, yy - 5, ['หมายเหตุ', f"1. เส้นประ = ท่อฝังดิน เส้นเต็ม = ท่อเดินลอยในอาคาร เหนือฝ้าห้องน้ำ {D.fmt_lv(CC['ceil'])}: ศูนย์ท่อน้ำ +3.30 ({D.fmt_lv(bw_[0])} ถึง {D.fmt_lv(bw_[1])}) ใต้ท้องคานต่ำสุด CM_K1 {D.fmt_lv(CC['beams'][0][1])} ห้ามเจาะเอวคาน / เส้นประจุด = ท่ออากาศ + ท่อลม R07 (ท้องท่อ {D.fmt_lv(ba_[0])}) วงกลม = จุดตัดท่อ {len(CC['crossings'])} จุด (ช่องคาน ห่างชั้น ≥ {min(x_['gap'] for x_ in CC['crossings']):.3f} ม.) ลำดับชั้นตามรูปตัด 2 / ประตูน้ำที่ท่อลงในผนัง / จุดดำ = จุดต่อสุขภัณฑ์",
        '2. สามเหลี่ยมคู่บนท่อ = ประตูน้ำ (gate valve) ต้นทางทุกกลุ่มท่อแยก + ทุกห้อง / check valve หลังปั๊ม / ก๊อกสนาม 2 จุดที่ลานหลังอาคาร', '2a. จุดตัดท่อ PE Ø 32 กับท่อออกบ่อพักน้ำฝน Ø 200 (x -8.5 y ~66.7): ท่อน้ำดีลอดใต้ ระยะห่างผิวท่อ ≥ 0.10 ม. ใส่ปลอก PVC Ø 55 ยาว 1.0 ม. / ท่อเข้าห้องปั๊มแนว x 21.6 นอกผนังห้อง',
        f"3. ผังขยาย A-401 A-402 / SN-201 / ตาราง 3 (E-301) / R10 + R11: Ø {B[list(B)[1]]['nom']} x {CS['W-R10']['route'][-1][0]:.2f} เหนือฝ้า (รูปตัด 2) หัวแถว Ø {max(c_['nom'] for c_ in SN['ceiling']['services'] if c_.get('branch'))} ลงฟลัชวาล์ว Ø {min(c_['nom'] for c_ in SN['ceiling']['services'] if c_.get('branch'))} ทุกตัว"], w=106)
    ceiling_section(s, P, 252, 50)
    yard_table(s, P, 26, 82)
    for r in ('A-401', 'A-402', 'SN-201', 'E-301'): s.ref(r)
    return s

def yard_table(s, P, x, y):
    """Rear-yard set-out (behind wall B): extents of pads, tanks, pits, excavation (SN calc 'yard')."""
    SN = P['SN']; yc = SN['yard_clear']
    fence = next(d for d in SN['yard'] if d['item'] == 'แนวรั้วหลัง')['box'][0]
    tk = [d for d in SN['yard'] if d['item'].startswith('ถังเก็บน้ำ')]
    yd = [d for d in SN['yard'] if d['item'] != 'แนวรั้วหลัง' and not d['item'].startswith('ถังเก็บน้ำ')]
    yd.insert(2 if len(yd) > 2 else len(yd), dict(item=f"ถังเก็บน้ำ {len(tk)} ใบ Ø 2.30 (ฐาน Ø 2.60) ต่อกันแนว y", box=[min(d['box'][0] for d in tk), min(d['box'][1] for d in tk), max(d['box'][2] for d in tk), max(d['box'][3] for d in tk)]))
    s.text(x, y + 2, f"ตาราง 3 ตำแหน่งงานลานหลังอาคาร (พิกัดอาคาร ม. / รั้วหลัง x {fence:.2f})", 2.2, bold=True, kind='title')
    rows = [[d['item'], f"{d['box'][0]:.2f} - {d['box'][2]:.2f}" if d['box'][2] > d['box'][0] else f"{d['box'][0]:.2f}", f"{d['box'][1]:.2f} - {d['box'][3]:.2f}" if d['box'][3] > d['box'][1] else f"{d['box'][1]:.2f}"] for d in yd]
    yy = s.table(x, y - 1.5, [('รายการ', 62, 'l'), ('x', 21, 'c'), ('y', 24, 'c')], rows, h=2.0, rh=4.7, wrap=True)
    s.para(x, yy - 3, f"แท่นห่างรางยู ≥ {yc['pad_drain']:.2f} / เขตขุด ≥ {yc['pad_exc']:.2f} / blower ห่างเขตขุด {yc['blower_exc']:.2f} ม. / วางผังจากกริด B ±0.02 ม.", 107, 2.0, kind='note')

def ceiling_section(s, P, x0, y0):
    """Coordinated section through the toilet ceiling void, 1:20 composite (breaks between the cuts): stacking order + levels (SN calc ceiling)."""
    CC = P['SN']['ceiling']; k = 50.0; z0 = 2.75
    Y = lambda z: y0 + (z - z0) * k
    bm = dict(CC['beams']); bw_, ba_ = CC['band']['water'], CC['band']['air']
    cw = 10.5
    wr10 = next(c_ for c_ in CC['services'] if c_['id'] == 'W-R10'); odw = round(wr10['z'][1] - wr10['z'][0], 3)
    cuts = [(x0, 'ใต้ CM_K1', bm['CM_K1'], 0.150, [('W', 0.048, 3.30)]), (x0 + 12, 'ใต้ CM_N', bm['CM_N'], 0.125, [('W', odw, 3.30)]),
            (x0 + 24, 'ใต้ CM_E', bm['CM_E'], 0.125, [('A', 0.089, ba_[0] + 0.0445)]),
            (x0 + 38, 'จุดตัด', None, 0, [('W', 0.076, 3.30), ('X', 0.114, ba_[0] + 0.057)])]
    for ic_, (cx, lab, sf, bwid, pipes) in enumerate(cuts):
        s.line((cx, Y(CC['ceil'])), (cx + cw, Y(CC['ceil'])), 'THICK'); s.line((cx, Y(CC['frame'])), (cx + cw, Y(CC['frame'])), 'XTHIN')
        s.line((cx, Y(CC['deck_soffit'])), (cx + cw, Y(CC['deck_soffit'])), 'MED')
        if sf: s.rect(cx + cw / 2 - bwid * k / 2, Y(sf), bwid * k, Y(CC['deck_soffit']) - Y(sf), 'MED', fillc='#bbb')
        for kind, od, zc in pipes:
            if kind == 'X': s.rect(cx + 0.8, Y(zc - od / 2), cw - 1.6, od * k, 'MED')       # air pipe along the cut, passing over the water pipe
            else: s.circle((cx + cw / 2, Y(zc)), od * k / 2, 'MED')
        s.text(cx + cw / 2, Y(CC['deck_soffit']) + 1.2, lab, 2.0, ha='c', va='b', kind='note')
        s.text(cx + cw / 2, Y(z0) + 0.5 - 3.6 * (ic_ % 2), 'น้ำ+อากาศ' if not sf else ('น้ำ Ø 40' if lab.endswith('K1') else (f"น้ำ Ø {wr10['nom']}" if lab.endswith('N') else 'อากาศ Ø 75')), 2.0, ha='c', va='b', kind='note')
    wx = x0 + 50                                                    # wall B: girt, air pipes through the wall, wall fan below the ceiling
    s.line((wx + 6, Y(z0)), (wx + 6, Y(CC['deck_soffit'])), 'THICK'); s.line((wx, Y(CC['ceil'])), (wx + 6, Y(CC['ceil'])), 'THICK')
    s.line((wx, Y(CC['deck_soffit'])), (wx + 9, Y(CC['deck_soffit'])), 'MED')
    s.rect(wx + 6, Y(CC['girt']), 3.0, 0.075 * k, 'MED', fillc='#bbb')
    s.rect(wx - 1, Y(ba_[0]), 10, (ba_[1] - ba_[0]) * k, 'MED')
    s.rect(wx + 2.5, Y(2.80), 3.5, 0.30 * k, 'MED'); s.line((wx + 2.5, Y(2.80)), (wx + 6, Y(3.10)), 'XTHIN')
    s.text(wx + 3, Y(CC['deck_soffit']) + 1.2, 'ผนัง B', 2.0, ha='c', va='b', kind='note')
    s.text(wx + 3, Y(z0) + 0.5, 'EF', 2.0, ha='c', va='b', kind='note')
    # level labels right of the wall (leader to the level)
    lv = [(CC['deck_soffit'], f"{D.fmt_lv(CC['deck_soffit'])} ท้องพื้นชั้นลอย"), (bm['CM_J'], f"{D.fmt_lv(bm['CM_J'])} ท้อง CM_J"), (CC['girt'], f"{D.fmt_lv(CC['girt'])} ใต้ girt ผนัง B"),
          (bm['CM_N'], f"{D.fmt_lv(bm['CM_N'])} ท้อง CM_N"),
          (bm['CM_E'], f"{D.fmt_lv(bm['CM_E'])} ท้อง CM_E"), (ba_[1], f"{D.fmt_lv(ba_[1])} หลังท่ออากาศ Ø 100"), (bm['CM_K1'], f"{D.fmt_lv(bm['CM_K1'])} ท้อง CM_K1"),
          (ba_[0], f"{D.fmt_lv(ba_[0])} ท้องท่ออากาศ / ท่อลม"), (bw_[1], f"{D.fmt_lv(bw_[1])} หลังท่อน้ำ ศูนย์ +3.30"), (CC['frame'], f"{D.fmt_lv(CC['frame'])} โครงฝ้า"),
          (CC['ceil'], f"{D.fmt_lv(CC['ceil'])} ฝ้า C2"), (2.80, 'พัดลมผนัง B +2.80 ถึง +3.10')]
    ly = Y(CC['deck_soffit']) + 1.0; lx = wx + 10.3
    for z, t in lv:
        ty = min(ly, Y(z))
        s.text(lx, ty, t, 2.0, va='m', kind='note'); s.line((lx - 0.6, ty), (wx + 9.3, Y(z)), 'XTHIN'); ly = ty - 4.7
    s.view_title(x0, y0 - 10, 'รูปตัดประสานงานเหนือฝ้าห้องน้ำ', '1:20 (ตัดต่อ)', num='2')
    s.para(x0, y0 - 21, f"ท่อทุกเส้นลอดใต้คานที่ข้าม เหลือ ≥ {CC['worst'] * 1000:.0f} มม. (ตรวจ SN calc ทุกจุด) / จุดตัดท่อน้ำ-ท่ออากาศ {len(CC['crossings'])} จุด อยู่ในช่องคาน ไม่ตัดกันใต้คาน / EF R09 R10 R11 ติดผนัง B ใต้ฝ้า / R07 พัดลมฝ้า low-profile สูง ≤ 0.20 ม. + ท่อลม Ø 100 ไปผนัง B (E-301) / ดาวน์ไลท์ลึก ≤ 0.07 ม. ไม่วางใต้ท่อน้ำ", 92, 2.0, kind='note')

# ------------------------------------------------------------------ SN-102 waste
def runs(P):
    return [(r, tuple(r['at'])) for r in P['SN']['soil']]

def gv(s, V, p, u, w=1.6):
    """Gate valve: two triangles tip to tip on the pipe."""
    q = np.array(V.P(tuple(p))); d = np.array(V.P(tuple(np.add(p, u)))) - q; d = d / np.linalg.norm(d); n = np.array([-d[1], d[0]])
    for sg in (-1, 1): s.pline([tuple(q), tuple(q + sg * d * w + n * w * 0.6), tuple(q + sg * d * w - n * w * 0.6)], 'MED', True)

WASTE = ('LAV', 'UR', 'SH', 'MS', 'FD')

def sn102(P):
    s, V = sn_plan('SN-102', 'ผังระบบน้ำเสีย และถังบำบัด', P)
    SN = P['SN']; st = SN['septic']; ic = st['ic']; pl = []
    sx, sy = st['at']; ix, iy = ic['at']
    septic_group(s, V, P, full=True); place(s, V.P(tuple(st['blower']['at'])), 'BLW', 2.0, pl, [(5, 0), (-5, 0), (0, 3.5)], kind='tag')
    for k_ in ('V-col', 'V-S2', 'V-N', 'V-S3'): V.pline([tuple(p_) for p_ in {c['id']: c for c in SN['ceiling']['services']}[k_]['route']], 'VENT')      # vent collector above the ceilings (SN-101 section 2)
    for p_ in ((ix, iy), (sx, sy - 1.4), (sx, sy + 1.5), (sx + 1.4, iy)): q = V.P(p_); pl.append((q[0] - 5, q[1] - 6, q[0] + 5, q[1] + 6))
    q0 = V.P((sx + 1.0, sy + 2.7)); q1 = (q0[0] + 24, q0[1] + 6); s.line(q0, (q1[0] - 1, q1[1] + 1.2), 'THIN'); s.circle(q0, 0.4, 'THIN', fillc='#000')
    s.mtext(q1[0], q1[1], [f"ถังบำบัด aerobic {st['n']} x {st['each']:.0f} ลบ.ม. + IC-1", 'บ่อแบ่งน้ำ + บ่อสูบรวม (ผังขยาย 2)'], 2.0, lh=2.6, bold=False, kind='tag'); pl.append((q1[0] - 1, q1[1] - 4, q1[0] + 62, q1[1] + 2.5))
    vs = SN['vent_stack']; q = V.P(tuple(vs['at'])); s.circle(q, 1.0, 'MED'); s.circle(q, 0.4, 'THIN', fillc='#000')
    place(s, q, f"VTR Ø {vs['nom']} ↑ {D.fmt_lv(vs['top'])}", 2.0, pl, [(0, -4.0), (12, -4.0), (-12, -4.0)], kind='tag')
    R = runs(P)
    for k, (r, (x, y)) in enumerate(R):          # soil routes from SN calc (clear of GB1 / GB2 soffits and pedestals: calc_sn gb_check)
        pipe(s, V, [tuple(p_) for p_ in r['route']], 'THICK')
        q = V.P((x, y)); s.circle(q, 1.2, 'MED'); s.circle(q, 0.6, 'THIN', fillc='#000')
        place(s, q, f"S{k + 1}", 2.0, pl, [(-3.5, 2.5), (3.5, 2.5), (-3.5, -2.5), (3.5, -2.5)], bold=True, kind='tag')
    # waste (grey) Ø 75 1:50: each fixture -> soil route inside the same grade-beam bay (SN calc 'waste')
    for w in SN['waste']:
        V.pline([tuple(p_) for p_ in w['path']], 'HIDDEN')
        if w['fx'] == 'FD': q = V.P(tuple(w['at'])); s.circle(q, 1.0, 'THIN'); s.line((q[0] - 0.7, q[1]), (q[0] + 0.7, q[1]), 'THIN')
    q = V.P(((sx + 1.5 + SN['storm']['ud_x']) / 2, 103.0)); place(s, q, 'PE Ø 50 ลงรางหลัง', 2.0, pl, [(0, 3.0), (0, -3.0), (8, 3.0)], kind='tag')
    s.view_title(26, 104, 'ผังระบบน้ำเสีย', '1:200', num='1'); s.north(110, 114, ang=-90); s.scale_bar(26, 92, 200)
    def xc(r):
        if not r['cross']: return '-'
        c = max(r['cross'], key=lambda c: c['crown'] - c['lim']); return f"{len(r['cross'])} จุด {D.fmt_lv(c['crown'])} ≤ {D.fmt_lv(c['lim'])}"
    rows = [[f"S{i + 1} {r['run']}", f"{r['L']}", r['slope'], D.fmt_lv(r['inv_start']), D.fmt_lv(r['inv_tank']), f"{r['depth_below_site']:.2f}", xc(r)] for i, r in enumerate(SN['soil'])]
    rows.append([f"{ic['id']} → ถังบำบัด", f"{sx - 1.0 - ix:.1f}", '1:10', D.fmt_lv(ic['out_inv']), D.fmt_lv(st['inlet_inv']), f"{0.2 - st['inlet_inv']:.2f}", '-'])
    yy = s.table(140, 104, [('แนวท่อส้วม', 46, 'l'), ('ยาว ม.', 13, 'c'), ('ลาด', 11, 'c'), ('IL ต้น', 14, 'c'), ('IL ปลาย', 14, 'c'), ('ลึกจากลาน', 17, 'c'), ('ลอดคานคอดิน: หลังท่อสูงสุด ≤ เกณฑ์', 52, 'c')], rows, h=2.0, wrap=True)
    gc = SN['gb_check']
    notes(s, 140, yy - 6, ['หมายเหตุ', f"1. เส้นหนา = ท่อส้วม PVC 8.5 Ø 100 มม. ลาด 1:10 ฝังใต้พื้น แยก 4 แนวลง IC-1 (ท่อที่สูงกว่าต่อแบบ drop) / วงกลม = ต้นท่อ + VTR Ø 50 / ลอดคานคอดิน {gc['n']} จุด: หลังท่อที่ขอบคานด้านต้นน้ำ ≤ ท้องคาน - {gc['clr']:.2f} (GB1 ≤ {D.fmt_lv(gc['gb1_lim'])} GB2 ≤ {D.fmt_lv(gc['gb2_lim'])}) ห่างตอม่อ ≥ 0.10 ม. (ตรวจใน SN calc ห้ามยกท่อ/ย้ายแนวโดยไม่ตรวจใหม่)",
        f"1a. ท่ออากาศ VTR Ø 50 ขึ้นในผนัง W1 ถึงใต้พื้นชั้นลอย / เหนือฝ้า (ห้ามเจาะพื้นชั้นลอย) {SN['vent'].replace('ท่ออากาศ PVC Ø 50 มม. ทุกกลุ่มส้วม (≥ 25 มม. ตามกฎกระทรวง) ', '')}",
        f"2. เส้นประ = ท่อน้ำทิ้ง PVC Ø 75 ลาด 1:50 ({gc['n_waste']} จุด อ่าง โถปัสสาวะ ฝักบัว floor drain วงกลมขีด) ผ่านดักกลิ่น: IL ต้น ≤ {D.fmt_lv(SN['waste'][0]['il_start'])} (หลังท่อต่ำกว่าท้องพื้น +0.85 ≥ 0.05) ต่อเข้าท่อส้วมในช่องคานคอดินเดียวกัน ไม่ลอดคาน ไม่ผ่านตอม่อ ยาว ≤ {gc['waste_L_max']:.1f} ม. IL ปลาย ≥ {D.fmt_lv(gc['waste_il_min'])} สูงกว่าท้องท่อส้วมที่จุดต่อ ≥ {gc['waste_drop_min']:.2f} (Y 45° / drop)",
        f"3. ถังบำบัด: เข้า IL {D.fmt_lv(st['inlet_inv'])} ออก IL {D.fmt_lv(st['outlet_inv'])} ต่อขนาน บ่อแบ่งน้ำ 2 ทาง (ฝายเท่ากัน) → ถัง 2 ใบ → บ่อสูบรวม ปั๊ม 0.4 kW (L22) ลูกลอยเตือนระดับสูง + blower {st['blower']['q_total']} ล./นาที {st['blower']['kw']} kW (L23) สวิตช์แรงดันลมต่ำ → แผงเตือน AP-1 ที่ R03 เคาน์เตอร์ต้อนรับ (E-301) / blower บนฐาน ค.ส.ล. 0.60 x 0.60 แยกนอกเขตขุด x {st['blower']['at'][0]:.2f} y {st['blower']['at'][1]:.2f} (ห่างเขตขุด {P['SN']['yard_clear']['blower_exc']:.2f} ม.) ท่อลม PE Ø 20 ยาว {st['blower']['air']:.1f} ม. ลงถัง / ถังห่าง 0.50 ม. ทรายถมรอบ / กันลอย: แผ่นฐาน {st['flotation']['slab']['t']:.2f} ม. ยื่น {st['flotation']['slab']['proj']:.2f} ม. + สายรัด FS {st['flotation']['FS']} (SN-301 D1) / ผัง 2: เส้นประ = ฐานราก B/5 ห่าง ≥ 0.50 ม.",
        '4. ลำดับงาน: วางถังบำบัดก่อนหล่อฐานถังน้ำดี / ขุดลึกเกิน 1.50 ม. ค้ำยัน sheet pile ด้านฐานราก B/5 และถังน้ำ ห้ามขุดต่ำกว่า -0.85 ภายใน 1.0 ม. จากขอบฐาน'], w=200)
    septic_inset(s, P)
    s.ref('SN-201'); s.ref('SN-103')
    return s

def septic_group(s, V, P, full=True):
    """Septic group in plan, same geometry on plan 1 (1:200) and inset 2 (1:100): IC-1, splitter, 2 tanks, effluent sump, blower pad,
    effluent PE 50 to the rear U-drain (full) or cut with an arrow (inset). Returns tank y ranges."""
    SN = P['SN']; st = SN['septic']; sx, sy = st['at']; ix, iy = st['ic']['at']; fl = st['flotation']
    tanks = [(sy - 2.6 + i * 2.9, sy - 0.2 + i * 2.9) for i in range(st['n'])]
    for y0, y1 in tanks: V.pline([(sx - 1.0, y0), (sx + 1.0, y0), (sx + 1.0, y1), (sx - 1.0, y1)], 'MED', True)
    pj = fl['slab']['proj']; V.pline([(sx - 1.0 - pj, tanks[0][0] - pj), (sx + 1.0 + pj, tanks[0][0] - pj), (sx + 1.0 + pj, tanks[-1][1] + pj), (sx - 1.0 - pj, tanks[-1][1] + pj)], 'HIDDEN', True)
    def box(c, a, lay='MED'): V.pline([(c[0] - a, c[1] - a), (c[0] + a, c[1] - a), (c[0] + a, c[1] + a), (c[0] - a, c[1] + a)], lay, True)
    box((ix, iy), 0.3); box((18.70, iy), 0.2); box((sx + 1.5, iy), 0.3)
    bw = st['blower']['at']
    if full: box(tuple(bw), 0.3, 'THIN')
    V.line((ix + 0.3, iy), (18.50, iy), 'THICK')
    for y0, y1 in tanks:
        yc = (y0 + y1) / 2; V.pline([(18.70, iy + (0.2 if yc > iy else -0.2)), (18.70, yc), (sx - 1.0, yc)], 'THICK')
        V.pline([(sx + 1.0, yc), (sx + 1.5, yc), (sx + 1.5, iy + (0.3 if yc > iy else -0.3))], 'MED')
    if full:
        V.pline([(sx + 1.5, iy + 0.3), (sx + 1.5, 103.0), (SN['storm']['ud_x'] + 0.15, 103.0)], 'MED')      # y 103.0: inside the dig band, clear of the AC-E1 pads (y >= 103.30) and the blower pad
    else:
        V.pline([(sx + 1.5, iy + 0.3), (sx + 1.5, 102.7)], 'MED'); q = V.P((sx + 1.5, 102.7)); s.pline([(q[0] - 1.2, q[1] + 0.8), q, (q[0] - 1.2, q[1] - 0.8)], 'MED')
        gv(s, V, (sx + 1.5, 100.6), (0, 1), 1.2)
    return tanks

def septic_inset(s, P):
    """Enlarged plan of IC-1, splitter, tanks, effluent sump (1:100)."""
    from sheetlib import View as _V
    st = P['SN']['septic']; ic = st['ic']; sx, sy = st['at']; ix, iy = ic['at']
    V = _V(s, 34, 76, 100, w0=(96.4, -17.0)); B = 17.01
    V.line((B, 96.4), (B, 102.4), 'THICK'); q = V.P((B, 98.3)); s.text(q[0], q[1] + 1.0, 'ผนังแนว B', 2.0, va='b', kind='note')
    f = [f_ for f_ in proj.footings(P) if f_['grid'] == '5/B'][0]; L_, B_ = f['cap'][0], f['cap'][1]
    V.pline([(f['x'] - L_ / 2, f['y'] - B_ / 2), (f['x'] + L_ / 2, f['y'] - B_ / 2), (f['x'] + L_ / 2, f['y'] + B_ / 2), (f['x'] - L_ / 2, f['y'] + B_ / 2)], 'HIDDEN', True)
    tanks = septic_group(s, V, P, full=False)
    for i, (y0, y1) in enumerate(tanks):
        s.text(*V.P((sx + 0.25, (y0 + y1) / 2)), f"ถัง {i + 1}", 2.0, ha='c', va='m', kind='tag'); s.text(*V.P((sx + 0.55, (y0 + y1) / 2)), f"{st['each']:.0f} ลบ.ม.", 2.0, ha='c', va='m', kind='tag')
    xr = 100
    for p, yt, txt in [((ix, iy + 0.3), 70, f"{ic['id']} 0.60x0.60 ก้น {D.fmt_lv(ic['bottom'])}"), ((18.70, iy + 0.2), 64, 'บ่อแบ่งน้ำ 0.40x0.40 ฝาย 2 ทาง'),
                       ((sx + 1.65, iy + 0.3), 34.5, 'บ่อสูบรวม 0.60x0.60 ปั๊ม 0.4 kW'), ((sx + 1.5, 102.7), 39.5, 'PE Ø 50 + CV + GV (ผัง 1)')]:
        q = V.P(p); s.pline([q, (xr - 4, q[1] if abs(q[1] - yt) < 0.1 else yt), (xr, yt)], 'THIN'); s.circle(q, 0.5, 'THIN', fillc='#000'); s.text(xr + 1, yt, txt, 2.0, va='m', kind='note')
    a, b = V.P((sx + 1.0, tanks[0][0])), V.P((sx + 1.0, tanks[0][1])); s.dim(a, b, -14, value=tanks[0][1] - tanks[0][0], chain='tk')
    a, b = V.P((sx + 1.0, tanks[1][0])), V.P((sx + 1.0, tanks[1][1])); s.dim(a, b, -14, value=tanks[1][1] - tanks[1][0], chain='tk')
    a, b = V.P((sx - 1.0, tanks[0][0])), V.P((sx + 1.0, tanks[0][0])); s.dim(a, b, -5, value=2.0)
    a, b = V.P((B, tanks[0][0])), V.P((sx - 1.0, tanks[0][0])); s.dim(a, b, -5, value=sx - 1.0 - B)
    s.view_title(100, 25, 'ผังขยายถังบำบัด', '1:100', num='2')
    oi = st['outlet_inv']; sm = st['sump']
    fl = st['flotation']
    for y_, l_ in zip((18.6, 13.9), [f"IL: IC-1 {D.fmt_lv(ic['out_inv'])} / บ่อแบ่ง {D.fmt_lv(ic['out_inv'] - 0.02)} ฝาย {D.fmt_lv(st['inlet_inv'] + 0.02)} / ถังเข้า {D.fmt_lv(st['inlet_inv'])} ออก {D.fmt_lv(oi)} / ฐานถัง {D.fmt_lv(fl['tank']['base'])} ขุด {D.fmt_lv(fl['slab']['excav'])}",
                                     f"บ่อสูบรวม เข้า {D.fmt_lv(sm['inlet'])} ก้น {D.fmt_lv(sm['bottom'])} / ปั๊มหยุด {D.fmt_lv(sm['stop'])} เดิน {D.fmt_lv(sm['start'])} เตือน {D.fmt_lv(sm['alarm'])} / ถังห่าง 0.50"]): s.text(26, y_, l_, 2.0, kind='note')

# ------------------------------------------------------------------ SN-103 rain
def sn103(P):
    s = Sheet('SN-103', 'ผังระบบระบายน้ำฝน', 'SN', '1:200')
    V = D.plan_view(s, 200, oy=258, x_top=-7.6)
    D.grids(s, V); D.envelope(s, V)
    SN = P['SN']; pl = []
    allp = sorted({tuple(p) for r in SN['rain'] for p in r['dps']}, key=lambda p: (p[0] > 6.0, p[1]))
    ids = {p: f"DP{i + 1}" for i, p in enumerate(allp)}
    for r in SN['rain']:
        r['dp_ids'] = sorted((ids[tuple(p)] for p in r['dps']), key=lambda x: int(x[2:]))
        for p in r['dps']:
            q = V.P(tuple(p)); s.circle(q, 1.4, 'MED'); s.circle(q, 0.5, 'THIN', fillc='#000'); pl.append((q[0] - 1.6, q[1] - 1.6, q[0] + 1.6, q[1] + 1.6))
            place(s, q, ids[tuple(p)], 2.0, pl, [(0, -4.0), (0, 4.0), (4.5, -3), (-4.5, -3)], kind='tag')
    gx = P['gx']; y0, y1 = 67.58, 117.63; e0, e1 = 0.88, 0.75     # side / rear-end drains offset clear of the grid-1 and grid-8 caps (y 67.05 / 117.95)
    for x in (gx['A'] + 0.3, gx['B'] - 0.3): V.line((x, y0), (x, y1), 'THIN')
    ux = SN['storm']['ud_x']
    ch = [(SN['storm']['front']['x'] + 0.3, y0 - e0), (ux, y0 - e0), (ux, y1 + e1), (SN['storm']['front']['x'] + 0.3, y1 + e1)]
    pipe(s, V, [ch[1], ch[2]], 'THICK', 'รางยู 0.30 ม. ลาด 1:300', pl, at=0.5)
    V.line(ch[0], ch[1], 'THICK'); V.line(ch[2], ch[3], 'THICK')
    o = SN['storm']['outfall']['at']
    px = SN['storm']['front']['x']
    for yy_ in (y0 - e0, y1 + e1): V.line((px, yy_), (-7.8, yy_), 'HIDDEN')
    hp = (ux, (y0 + y1) / 2); Lr = ux - (px); Ls = (y1 - y0) / 2 + e0
    il_hp = 0.2 - 0.25; il_c = il_hp - Ls / 300; il_o = il_c - Lr / 300
    il_p = round(min(il_o, SN['storm']['front']['il_end']) - 0.05, 2)     # catch-pit outlet = lowest level in the pit
    for pt, il in ((hp, il_hp), ((ux, y0 - e0), il_c), ((ux, y1 + e1), il_c), ((px, y0 - e0), il_o), ((px, y1 + e1), il_o)):
        q = V.P(pt); s.circle(q, 0.6, 'THIN', fillc='#000')
        c = [(-14, 0), (14, 0)] if pt[1] < hp[1] else [(14, 0), (-14, 0)]
        place(s, q, f"ท้องราง {D.fmt_lv(il)}", 2.0, pl, ([(0, -4.5), (14 if pt[1] < hp[1] else -14, 3.0)] if pt[0] > 0 and pt is not hp else []) + c + [(0, -4.5)], kind='tag')
    fr = SN['storm']['front']; xm = (y0 + y1) / 2
    V.line((fr['x'], y0 - e0), (fr['x'], y1 + e1), 'HIDDEN')
    for r in SN['rain']:
        for p in r['dps']:
            if r['side'] == 'A': V.line(tuple(p), (fr['x'], p[1]), 'HIDDEN')
    ct = SN['storm']['court']                          # entrance court: edge gutter DP -> catch pit CP-C -> Ø 100 lateral to the front collector
    q = V.P(tuple(ct['dp'])); s.circle(q, 1.4, 'MED'); s.circle(q, 0.5, 'THIN', fillc='#000'); pl.append((q[0] - 1.6, q[1] - 1.6, q[0] + 1.6, q[1] + 1.6))
    gxm = sum(ct['gx']) / 2; V.line((gxm, 90.40), (gxm, 95.60), 'THICK')          # court gutter x -2.30..-2.45 on the court face of wall WC
    pc = ct['pit']; hw = ct['pit_out'] / 2
    V.pline([(pc[0] - hw, pc[1] - hw), (pc[0] + hw, pc[1] - hw), (pc[0] + hw, pc[1] + hw), (pc[0] - hw, pc[1] + hw)], 'MED', True)
    V.pline([tuple(p_) for p_ in ct['dp_branch']['route']], 'HIDDEN'); V.pline([tuple(p_) for p_ in ct['lat']['route']], 'HIDDEN')    # R12-A3: CP-C west outlet, DP-C into the CP-C south face
    d2 = fr['d02']                                     # R12-A2: D02 slot drain + trap box west of the glass-line GB1 -> PVC Ø 100 under GB2 (R13: no sleeve, deep box + flap valve) -> ramp DP (y 113.80)
    hb2 = d2['box_out'] / 2; sl2 = d2['slot']
    V.pline([(sl2[0][0] - d2['slot_w'] / 2, sl2[0][1]), (sl2[0][0] + d2['slot_w'] / 2, sl2[0][1]), (sl2[0][0] + d2['slot_w'] / 2, sl2[-1][1]), (sl2[0][0] - d2['slot_w'] / 2, sl2[-1][1])], 'THIN', True)
    V.pline([tuple(p_) for p_ in d2['route']], 'HIDDEN'); q = V.P(tuple(d2['box'])); bx_ = d2['box']
    V.pline([(bx_[0] - hb2, bx_[1] - hb2), (bx_[0] + hb2, bx_[1] - hb2), (bx_[0] + hb2, bx_[1] + hb2), (bx_[0] - hb2, bx_[1] + hb2)], 'MED', True); pl.append((q[0] - 2.5, q[1] - 2.5, q[0] + 2.5, q[1] + 2.5))
    hi2 = d2.get('box_in', d2['box_out']) / 2                                       # R14-SN2: inner face of the cast-in-situ box
    V.pline([(bx_[0] - hi2, bx_[1] - hi2), (bx_[0] + hi2, bx_[1] - hi2), (bx_[0] + hi2, bx_[1] + hi2), (bx_[0] - hi2, bx_[1] + hi2)], 'THIN', True)
    qd = (q[0] - 8, q[1] - 32); s.line(q, qd, 'THIN'); s.circle(q, 0.5, 'THIN', fillc='#000'); s.line(qd, (qd[0] - 4, qd[1]), 'THIN')
    s.para(qd[0] - 128, qd[1] + 1.8, f"slot drain x {sl2[0][0]:.2f} ลึก {d2['slot_depth']:.2f} (ท้อง {D.fmt_lv(d2['inv0'])}) → บ่อดัก D02 ค.ส.ล. ({d2['box'][0]:.2f}, {d2['box'][1]:.2f}) ใน {d2['box_in']:.2f} x {d2['box_in']:.2f} นอก {d2['box_out']:.2f} ผนัง {d2['wall_t'] * 1000:.0f} พื้น {d2['floor_t'] * 1000:.0f} ฝาตะแกรง A15 ห่าง GB1 {fr['gb_clash']['D02 box']:.2f} ท่อออก {D.fmt_lv(d2['inv_out'])} + flap valve ถอดจากปากบ่อ (ลึกถึงท่อ {d2['reach']:.2f} ม.) ก้นบ่อ {D.fmt_lv(d2['box_bot'])} (A-601 D4) → "
           f"PVC Ø {d2['nom']} 1:100 ยาว {d2['L']:.2f} ม. ลอดใต้ GB2 x {d2['sleeve_x']:.2f} หลังท่อ {D.fmt_lv(d2['crown_gb2'])} ≤ {D.fmt_lv(d2['lim_gb2'])} ไม่มีปลอก ไม่เจาะคาน (S-101 ข้อ 9) → Y ขาท่อลง y {d2['route'][-1][1]:.2f} ท้อง {D.fmt_lv(d2['inv_dp'])}", 124, 2.0, kind='note', mask=True)
    chn = ct['channel']                                # grated channel 100 mm along the glass line D01 -> CP-C (double line)
    for d_ in (-chn['w'] / 2, chn['w'] / 2):
        V.pline([(p_[0] + d_, p_[1]) for p_ in chn['route']], 'THIN')
    q = V.P(tuple(chn['route'][0])); leader(s, q, (q[0] + 8, q[1] + 22), f"รางตะแกรง 100 มม. x {chn['route'][0][0]:.2f} (พ้น GB1) D01 → CP-C ยาว {chn['L']:.1f} ม. ({chn['Q']:.2f} ล./วินาที UR {chn['ur']:.2f})", mask=True)
    q = V.P(tuple(pc)); leader(s, q, (q[0] + 10, q[1] - 16), f"บ่อพัก CP-C ใน {ct['pit_size']:.2f} / นอก {ct['pit_out']:.2f} (ออกด้านตะวันตก) + DP-C → PVC Ø 100 1:100 ลงท่อรวมหน้า ({ct['Q']:.2f} ล./วินาที UR {ct['lat']['ur']:.2f})", mask=True)
    for pt in ((px, y0 - e0), (px, y1 + e1)): q = V.P(pt); s.rect(q[0] - 1.5, q[1] - 1.5, 3, 3, 'MED')
    dsl = SN.get('front_dp_sleeves') or fr.get('dp_sleeves', [])      # R16-SN6: Ø 150 heel sleeves (S-105) at the line-A downpipes
    for d_ in dsl: q = V.P((d_['x'], d_['y'])); s.rect(q[0] - 2.1, q[1] - 2.1, 4.2, 4.2, 'THIN')
    for rl in fr['ramp_laterals']:                     # laterals under RP1: inspection pit 0.40 at the collector, outside the ramp + its edge footing
        q = V.P(tuple(rl['pit'])); s.rect(q[0] - 1.0, q[1] - 1.0, 2.0, 2.0, 'MED'); pl.append((q[0] - 1.5, q[1] - 1.5, q[0] + 1.5, q[1] + 1.5))
        place(s, q, 'IP', 2.0, pl, [(-3.5, 0), (3.5, 0), (0, 3.0)], kind='tag')
    q = V.P((fr['x'], 78.5)); place(s, q, f"ท่อรวมน้ำฝนหน้า PVC Ø {fr['nom']} ฝังดิน ลาด {fr['slope']} IL {D.fmt_lv(fr['il_start'])} (กลาง) → {D.fmt_lv(fr['il_end'])} (มุม)", 2.0, pl, [(0, -7.0), (0, -3.5), (0, 3.0)], kind='tag')
    for yy_ in (y1 + e1, y0 - e0):
        q0 = V.P((-7.8, yy_)); q = place(s, q0, f"บ่อพัก ท่อออก {D.fmt_lv(il_p)} PVC Ø 200 ลาด 1:100 → รางสาธารณะ (ตรวจท้องรางสาธารณะต่ำกว่า {D.fmt_lv(il_p - 0.10)} ก่อนก่อสร้าง)", 2.0, pl, [(-30 if yy_ > hp[1] else 30, 9)], kind='tag')
        s.line(q0, (q0[0], q[1] - 1.8), 'THIN')
    s.view_title(26, 104, 'ผังระบบระบายน้ำฝน', '1:200', num='1'); s.north(116, 104, ang=-90, r=5.0); s.scale_bar(26, 92, 200)
    rows = [[r['side'], r['face'], f"{r['A']:.0f}", f"{r['Q']:.2f}", f"{r['dp']} x Ø {r['dp_nom']} ({' '.join(r['dp_ids'])})", f"{r['ur']:.2f}"] for r in SN['rain']]
    rows.append(['A', 'คอร์ตทางเข้า: หลังคาลาดเข้าคอร์ต + พื้นคอร์ต → CP-C', f"{ct['A_roof'] + ct['A_floor']:.0f}", f"{ct['Q']:.2f}", '1 x Ø 100 (DP-C)', f"{max(ct['ur_dp'], ct['ur_gutter'], ct['lat']['ur']):.2f}"])
    yy = s.table(140, 120, [('แนว', 10, 'c'), ('พื้นที่หลังคา', 72, 'l'), ('ตร.ม.', 14, 'c'), ('ล./วินาที', 16, 'c'), ('ท่อลง', 46, 'c'), ('UR', 14, 'c')], rows, h=2.0, wrap=True)
    notes(s, 140, yy - 6, ['หมายเหตุ', f"1. {SN['rain'][0]['gutter']} ภายในหลัง parapet ท่อลง PVC 8.5 Ø 100 มม. ยึดเสาทุก 1.50 ม. / ด้านหลัง (แนว B) ลงรางยู / ด้านหน้า (แนว A) ลงท่อรวม Ø {SN['storm']['front']['nom']} แนว x {SN['storm']['front']['x']:.2f} นอกฐานราก F1 (คิดฝั่งที่รับน้ำมากกว่า {SN['storm']['front']['Q_half']} ล./วินาที UR {SN['storm']['front']['ur']}) นอกฐานขอบกันดิน RP1 (ข้อ 7) → บ่อพักมุมอาคาร 0.60 x 0.60 (ห่างฐานทางลาด {fr['corner_clear']:.2f} ม.) → ท่อ Ø 200 ลอดทางเดิน", f"2. {SN['storm']['pipe']} (Q {SN['storm']['Q_total']} ล./วินาที UR {SN['storm']['ur']})",
        f"3. ความเข้มฝน {P['sanitary']['rain']['intensity_mm_h']} มม./ชม. [ASSUMED ยืนยันกราฟ IDF ท้องถิ่น] / ช่องรับน้ำ Ø 100 รับ {SN['rain'][0]['cap_out']} ล./วินาที ที่น้ำ 75 มม. / UR = max(ท่อลง, ช่องรับน้ำ, ราง) ≤ 1.0 / ท่อลงด้านหน้าอยู่ในแนวกระบะต้นไม้",
        '4. ช่องน้ำล้นทะลุผนัง parapet ทุกช่วงราง (สถาปนิกเพิ่มใน A-601 D1) ขนาดรับ Q เต็มของช่วงนั้นเมื่อท่อลงอุดตัน ท้องช่องน้ำล้นต่ำกว่าขอบรางด้านอาคาร 25 มม.',
        f"5. คอร์ตทางเข้า: {ct['gutter']} → DP-C Ø 100 (x {ct['dp'][0]:.2f} y {ct['dp'][1]:.2f}) → บ่อพัก CP-C ({ct['pit'][0]:.2f}, {ct['pit'][1]:.2f}) ใน {ct['pit_size']:.2f} นอก {ct['pit_out']:.2f} ฝาตะแกรง ท่อออก {D.fmt_lv(ct['pit_il'])} → ท่อออกด้านตะวันตกบ่อ PVC Ø 100 1:100 ยาว {ct['lat']['L']:.1f} ม. y {ct['lat']['y']:.2f} ห่างหลุมต้นไม้ ≥ {ct['lat']['tp_clr']:.2f} ม. เข้าท่อรวม / บ่อห่างหลุมต้นไม้ {ct['lat']['pit_clr']:.2f} ห่าง GB1 {fr['gb_clash']['CP-C']:.2f} ฐาน {ct['lat']['pad']} {ct['lat']['pad_clr']:.2f} ม. / DP-C: เหนือ +{ct['dp_branch']['support']['wall_from']:.2f} ยึดผนัง WC / ต่ำกว่า แคลมป์บนแขนยื่น L50 จากเสา {ct['dp_branch']['support']['post'].split()[0]} ({ct['dp_branch']['support']['post_at'][0]:.2f}, {ct['dp_branch']['support']['post_at'][1]:.2f}) U-bolt ไม่เจาะเสา ที่ {' '.join(f'{z_:+.2f}' for z_ in ct['dp_branch']['support']['z_clamps'])} (≤ {ct['dp_branch']['support']['cc_max']:.2f}) ลงใต้พื้น (ช่องล้างที่โคน ท้อง {D.fmt_lv(ct['dp_branch']['inv_dp'])}) Ø 100 ยาว {ct['dp_branch']['L']:.2f} ม. เข้าผนังใต้ CP-C ท้อง {D.fmt_lv(ct['dp_branch']['inv_j'])} / พื้นคอร์ต {D.fmt_lv(ct['channel']['z_d01'])} ที่ D01 ลาด 1:100 ลงรางตะแกรง 100 มม. x {ct['channel']['route'][0][0]:.2f} ยาว {ct['channel']['L']:.1f} ม. เข้า CP-C (ท้องราง {D.fmt_lv(ct['channel']['inv_cp'])}) / ท่อแยกรวม {ct['Q']:.2f} ล./วินาที / ท่อซับน้ำหลุมต้นไม้ Ø {ct['tree']['subdrain']['nom']} {ct['tree']['subdrain']['slope']} เข้าผนังเหนือ CP-C ที่ x {ct['tree']['subdrain']['route'][-1][0]:.2f} (พ้นมุมใน {ct['tree']['subdrain']['in_corner']:.2f}) (A-601 D8 / A-702 D9)"], w=200)
    ft = fr['ftg']
    notes(s, 26, 82, ['หมายเหตุ (ต่อ)', f"6. ท่อแยกใต้ทางลาด RP1 ({' '.join('y %.2f' % r_['y'] for r_ in fr['ramp_laterals'])}): PVC Ø 100 ยาว {fr['ramp_laterals'][0]['L']:.2f} ม. ใต้ทางลาด {fr['ramp_laterals'][0]['L_under']:.2f} ม. หุ้มคอนกรีตหยาบ 0.10 ม. ลอดฐานขอบกันดินในปลอก PVC Ø 150 / บ่อตรวจ IP {fr['ramp_laterals'][0]['pit_size']:.2f} x {fr['ramp_laterals'][0]['pit_size']:.2f} ฝาเหล็กหล่อที่ท่อรวม (นอกทางลาด) + ช่องล้างที่โคนท่อลง / ท้องท่อ: " + ' / '.join(f"y {r_['y']:.2f} โคนท่อลง {D.fmt_lv(r_['inv_dp'])} ส้นฐาน {D.fmt_lv(r_['inv_heel'])} ปลายฐาน {D.fmt_lv(r_['toe'])} ที่ IP {D.fmt_lv(r_['col'])}" for r_ in fr['ramp_laterals']) + f" / ฐานหนาถึง {D.fmt_lv(fr['ramp_laterals'][0]['ftg_bot'])} ช่วง " + ' '.join(f"y {r_['thick'][0]:.2f}-{r_['thick'][1]:.2f}" for r_ in fr['ramp_laterals']),
        f"7. ท่อรวม Ø 200 ข้างฐานขอบกันดิน RP1 (x {ft['x'][0]:.2f} ถึง {ft['x'][1]:.2f} ใต้ฐาน {D.fmt_lv(ft['bot'])} บนคอนกรีตหยาบ 50 ท้อง {D.fmt_lv(ft['lean_bot'])} A-502 รายละเอียด 3): ผิวท่อ x {ft['pipe_edge']:.2f} / ร่องกว้าง {ft['trench_w']:.2f} ขอบร่อง x {ft['tr_edge']:.2f} / ท้องท่อช่วงทางลาด {D.fmt_lv(ft['il'][0])} ถึง {D.fmt_lv(ft['il'][1])} ก้นร่อง {D.fmt_lv(ft['tb'][0])} ถึง {D.fmt_lv(ft['tb'][1])} / เส้น 1:1 จากมุมใต้คอนกรีตหยาบที่ปลายฐาน ถึงขอบร่อง {D.fmt_lv(ft['line_z'])}"
        + (f" ก้นร่องต่ำกว่าเส้น: เทคอนกรีตหยาบใต้ฐานขอบกันดินถึงก้นร่อง {D.fmt_lv(ft['lean_to'])}" if ft['lean_extra'] else ' ก้นร่องอยู่เหนือเส้น ไม่ต้องเทคอนกรีตหยาบเพิ่ม') + ' / วางท่อก่อนหล่อฐาน (ระดับท่อ ดู A-502 รายละเอียด 3)']
        + ([f"8. ท่อลงแนว A ผ่านส้นผนังกันดิน EW (S-105): ปลอก PVC Ø {dsl[0]['sleeve_nom']} {len(dsl)} จุด x {dsl[0]['x']:.2f} y " + ' '.join(f"{d_['y']:.2f}" for d_ in dsl)
             + f" ฝังก่อนเท / ห่างปลายส้นด้านบันได ST1 ST2 ≥ {min(d_['stair_gap'] for d_ in dsl):.2f} ม."] if dsl else []), w=96)
    s.ref('S-101'); s.ref('S-105')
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
    box(s, 158, y, 34, 10, f"ปั๊ม {SN['pump']['motor']} kW x 2"); s.line((175, y), (195, y), 'MED'); s.text(185, y + 2, f"Ø {SN['supply']['main_nom']}", 2.0, ha='c', kind='tag')
    s.line((195, y + 24), (195, y + 24 - 24 * (len(SN['branches']) - 1)), 'THICK')
    for i, b in enumerate(SN['branches']):
        yy = y + 24 - i * 24; s.line((195, yy), (225, yy), 'MED'); s.text(210, yy + 2, f"Ø {b['nom']}", 2.0, ha='c', kind='tag')
        box(s, 268, yy, 84, 10, f"{b['group']} WSFU {b['wsfu']}")
    s.view_title(26, 168, 'ไดอะแกรมระบบน้ำเสีย (ไม่ตามมาตราส่วน)', '-', num='2')
    y = 128; st = SN['septic']
    for i, (r, _) in enumerate(runs(P)):
        yy = y + 18 - i * 12; box(s, 70, yy, 80, 8, f"S{i + 1} {r['run']}"); s.line((110, yy), (186, yy - 4 - i * 0.5), 'THICK')
        s.text(150, yy + 1.2, f"Ø 100 ลาด {r['slope']} ยาว {r['L']} ม. IL {D.fmt_lv(r['inv_tank'])}", 2.0, ha='c', va='b', kind='tag')
    s.rect(186, y - 24, 8, 46, 'THICK'); s.text(190, y + 24, f"{st['ic']['id']} (drop)", 2.0, ha='c', va='b', bold=True, kind='tag')
    s.line((194, y), (225 - 30, y), 'THICK')
    box(s, 225, y, 60, 12, f"ถังบำบัด {st['n']} x {st['each']:.0f} ลบ.ม."); s.text(225, y - 9, f"เข้า IL {D.fmt_lv(st['inlet_inv'])} ออก IL {D.fmt_lv(st['outlet_inv'])}", 2.0, ha='c', va='m', kind='tag')
    s.line((255, y), (268, y), 'HIDDEN'); box(s, 305, y, 74, 10, 'บ่อสูบรวม ปั๊มน้ำทิ้ง → PE Ø 50 → รางระบายน้ำ')
    for i in range(len(runs(P))):
        yy = y + 18 - i * 12; s.line((30, yy), (24, yy), 'MED'); s.line((24, yy), (24, yy + 5), 'MED'); 
    s.line((24, y + 23), (24, y + 34), 'MED'); s.text(26, y + 30, f"ท่ออากาศ VTR Ø 50 ทุกกลุ่ม S1-S4 → รวม Ø {SN['vent_stack']['nom']} ขึ้นถึง {D.fmt_lv(SN['vent_stack']['top'])}", 2.0, va='m', kind='note')
    s.para(26, 70, f"หมายเหตุ: ท่ออากาศทุกกลุ่มส้วม {SN['vent']} / บ่อตรวจทุกจุดเลี้ยว / น้ำทิ้ง floor drain และอ่างล้างมือ ต่อเข้าถังบำบัดร่วมกัน (ระบบรวม) ตามกฎกระทรวง ไม่ปล่อยลงรางระบายน้ำโดยตรง", 300, 2.0, kind='note')
    return s

# ------------------------------------------------------------------ SN-301 details
def sn301(P):
    s = Sheet('SN-301', 'รายละเอียดงานสุขาภิบาล', 'SN', 'ไม่ตามมาตราส่วน')
    st = P['SN']['septic']
    x0, y0 = 70, 200
    s.view_title(26, 270, 'D1 ถังบำบัดน้ำเสียฝังดิน', '-', num='D1')
    fl = st['flotation']; k = 60 / fl['tank']['L']; tb = fl['slab']['t'] * k; pj = fl['slab']['proj'] * k
    s.line((x0 - 40, y0 + 40), (x0 + 90, y0 + 40), 'THICK'); s.rect(x0, y0, 60, 32, 'MED'); s.rect(x0 - pj, y0 - tb, 60 + 2 * pj, tb, 'MED')
    s.text(x0 + 18, y0 + 41, f"GWL {D.fmt_lv(fl['gw'])}", 2.0, va='b', kind='note')
    for cx in (x0 + 15, x0 + 45): s.rect(cx - 5, y0 + 32, 10, 8, 'THIN')
    for sx_ in (x0 + 6, x0 + 30, x0 + 54):       # hold-down straps over the tank, anchored into the slab
        s.pline([(sx_ - 1.5, y0 - tb * 0.5), (sx_ - 1.5, y0 + 32.6), (sx_ + 1.5, y0 + 32.6), (sx_ + 1.5, y0 - tb * 0.5)], 'THIN')
    s.line((x0 - 30, y0 + 26), (x0, y0 + 26), 'THICK'); s.line((x0 + 60, y0 + 22), (x0 + 72, y0 + 22), 'MED')
    s.rect(x0 + 72, y0 + 2, 9, 38, 'MED'); s.rect(x0 + 69, y0 - 3, 15, 5, 'MED'); s.rect(x0 + 73.5, y0 + 4, 6, 6, 'THIN'); s.pline([(x0 + 76.5, y0 + 10), (x0 + 76.5, y0 + 44), (x0 + 90, y0 + 44)], 'MED')
    leader(s, (x0 - 15, y0 + 26), (x0 - 25, y0 + 52), f"ท่อเข้า Ø 100 IL {D.fmt_lv(st['inlet_inv'])}", ha='l')
    leader(s, (x0 + 76.5, y0 + 7), (x0 + 100, y0 + 4), f"บ่อสูบรวม ค.ส.ล. ก้น {D.fmt_lv(P['SN']['septic']['sump']['bottom'])} ปั๊ม 0.4 kW")
    leader(s, (x0 + 85, y0 + 44), (x0 + 100, y0 + 62), 'ท่อ PE Ø 50 ขึ้นรางระบายน้ำหลังอาคาร (SN-103)')
    leader(s, (x0 + 30, y0 - tb * 0.5), (x0 + 100, y0 - 10), f"แผ่นฐาน ค.ส.ล. หนา {fl['slab']['t']:.2f} ยื่น {fl['slab']['proj']:.2f} ม.")
    leader(s, (x0 + 54, y0 + 20), (x0 + 100, y0 + 18), f"สายรัด {fl['straps']} เส้น/ถัง SWL ≥ {fl['strap_swl_kN']} kN")
    leader(s, (x0 + 45, y0 + 38), (x0 + 100, y0 + 50), 'ฝาเปิด ดูดตะกอนปีละ 1 ครั้ง')
    leader(s, (x0 + 45, y0 + 12), (x0 + 100, y0 + 30), f"ถัง aerobic {st['each']:.0f} ลบ.ม. x 2 (ขนาน)")
    leader(s, (x0 - 30, y0 + 26), (x0 - 38, y0 - 16), f"บ่อแบ่งน้ำ 2 ทาง (ฝายเท่ากัน) + ท่ออากาศ PE Ø 20 จาก blower {st['blower']['q_total']} ล./นาที {st['blower']['kw']} kW", ha='l')
    s.para(26, 176, f"แผ่นฐาน ค.ส.ล. {fl['slab']['L']:.2f} x {fl['slab']['W']:.2f} x {fl['slab']['t']:.2f} ม. (ยื่นรอบถัง {fl['slab']['proj']:.2f} ม.) DB12@0.15 บน-ล่าง ท้อง {D.fmt_lv(fl['slab']['bottom'])} ขุด {D.fmt_lv(fl['slab']['excav'])} / ถัง ฐาน {D.fmt_lv(fl['tank']['base'])} บน {D.fmt_lv(fl['tank']['top'])} / สายรัดยึดถังตามผู้ผลิต {fl['straps']} เส้น/ถัง SWL ≥ {fl['strap_swl_kN']} kN/เส้น ยึดพุกสแตนเลสฝังในแผ่นฐาน / บ่อสูบรวม ผนัง {fl['sump']['wall']:.2f} แผ่นฐาน {fl['sump']['slab']:.2f} x {fl['sump']['slab']:.2f} x {fl['sump']['t']:.2f} ม.\nตรวจการลอยตัว (กันลอย): {fl['basis']} / แรงลอยถังว่าง 2 ถัง U = {fl['U_kN']} kN / ต้าน: แผ่นฐาน {fl['W_slab']} + ดินบนส่วนยื่น {fl['W_soil_proj']} + ดินบนหลังถัง {fl['W_soil_top']} kN "
           f"→ FS = {fl['FS']} ≥ 1.2 / สายรัดรับแรงลอยสุทธิต่อถัง {fl['strap_net_kN']} kN x 1.5 / {fl['straps']} เส้น → SWL ≥ {fl['strap_swl_kN']} kN / บ่อสูบรวม FS {fl['sump']['FS']} / ขนาดถัง {fl['tank']['L']} x {fl['tank']['W']} x {fl['tank']['H']} ม. [ASSUMED ยืนยันกับแบบผู้ผลิต ถ้าต่างคำนวณใหม่] / ห้ามสูบน้ำออกจากถังขณะน้ำใต้ดินสูง ถมทรายรอบถังเป็นชั้นละ 0.30 ม. พร้อมเติมน้ำในถังตามลำดับ", 165, 2.0, lh=2.4, kind='note')
    x0, y0 = 250, 215
    s.view_title(200, 270, 'D2 รางระบายน้ำรูปตัวยู', '-', num='D2')
    s.pline([(x0 - 22, y0 + 30), (x0 - 22, y0), (x0 + 22, y0), (x0 + 22, y0 + 30)], 'THICK'); s.pline([(x0 - 15, y0 + 30), (x0 - 15, y0 + 7), (x0 + 15, y0 + 7), (x0 + 15, y0 + 30)], 'MED')
    s.line((x0 - 16, y0 + 30), (x0 + 16, y0 + 30), 'MED')
    leader(s, (x0, y0 + 30), (x0 + 30, y0 + 42), 'ฝาตะแกรงเหล็ก 25 x 5 มม.')
    leader(s, (x0 + 18, y0 + 15), (x0 + 30, y0 + 20), 'ค.ส.ล. หนา 0.10 ม. DB10@0.20')
    s.text(x0, y0 - 5, 'กว้างใน 0.30 ม. ลึก 0.25-0.45 ม. ลาด 1:300 / ช่วงข้ามฐานราก: พื้นรางหล่อบนหลังฐานราก -0.25', 2.0, ha='c', va='t', kind='note')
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
