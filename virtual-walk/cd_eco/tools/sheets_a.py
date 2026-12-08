"""Architectural sheets A-xxx."""
import sys; sys.dont_write_bytecode = True
import math
import numpy as np
import proj, draw_common as D
from sheetlib import Sheet, View, text_size, DRAW

def lv(z): return D.fmt_lv(z)
ARCH = ('wall', 'roof', 'structure', 'upper', 'outside', 'ceiling')

def legend_owner(s, x, y):
    s.text(x, y, 'ผู้รับผิดชอบงบ', 2.2, bold=True, kind='legend')
    for i, (k, v) in enumerate(D.OWN.items()): s.text(x, y - 4.4 - i * 4.0, f'{k} = {v}', 2.0, kind='legend')
    yy = y - 4.4 - 3 * 4.0 - 0.6
    s.line((x, yy + 0.8), (x + 10, yy + 0.8), 'BYOWNER')
    s.text(x + 12, yy, 'เส้นประ = งานบริษัทยิม / ผู้เช่า (ไม่อยู่ในงานก่อสร้างนี้)', 2.0, kind='legend')

def notes(s, x, y, lines, w=None, h=2.0):
    s.text(x, y, lines[0], 2.2, bold=True, kind='note'); yy = y - 4.6
    for ln in lines[1:]:
        if w: yy = s.para(x, yy + h, ln, w, h, kind='note') - 2.0 - h
        else: s.text(x, yy, ln, h, kind='note'); yy -= 4.8
    return yy

# ------------------------------------------------------------------ plans
def a101(P):
    s = Sheet('A-101', 'ผังพื้นชั้นล่าง', 'A', '1:200')
    V = D.plan_view(s, 200, oy=250, x_top=-7.6)
    D.plan_base(s, V, 'ffl', P)
    D.tenant(s, V, P, 'ffl'); D.mezz_outline(s, V, P)
    D.grid_dims(s, V)
    b = P['tenant']['counter']['box']; q = V.P((b[0] - 0.4, (b[1] + b[3]) / 2))
    s.text(q[0], q[1], 'เคาน์เตอร์ (งานบริษัทยิม)', 2.0, ha='r', va='m', mask=True, kind='note')
    cw = P['tenant']['climbing_walls'][0]; q = V.P((cw['a'][0] - 0.4, (cw['a'][1] + cw['b'][1]) / 2))
    s.text(q[0], q[1] + 1.2, 'ผนังปีนผา CW1 (งานบริษัทยิม)', 2.0, ha='c', va='b', mask=True, kind='note')
    cw = P['tenant']['climbing_walls'][1]; q = V.P(((cw['a'][0] + cw['b'][0]) / 2 - 1.5, cw['a'][1] + 0.3))
    s.text(q[0], q[1], 'CW2 (งานบริษัทยิม)', 2.0, ha='c', va='m', mask=True, kind='note')
    for p, z in (((-3.0, 70.0), 1.0), ((-6.3, 70.0), 0.2), ((3.0, 82.0), 1.0), ((5.0, 110.0), 1.0), ((15.35, 107.6), 0.98)):
        D.level_mark(s, V.P(p), ('FFL ' if z >= 0.9 else 'ลาน ') + lv(z))
    s.section_mark(V.P((-7.3, 80.0)), V.P((18.0, 80.0)), '1', 'A-301')
    s.section_mark(V.P((-7.3, 100.0)), V.P((18.0, 100.0)), '2', 'A-302')
    s.section_mark(V.P((3.0, 66.3)), V.P((3.0, 118.9)), '3', 'A-303')
    s.callout(V.P((7.6, 87.4)), 'A', 'A-401'); s.callout(V.P((3.6, 98.6)), '2', 'A-501'); s.callout(V.P((11.0, 106.0)), 'B', 'A-402')
    s.callout(V.P((-0.5, 78.4)), '1', 'A-501'); s.callout(V.P((-3.0, 108.0)), '1', 'A-502')
    tagc(s, V.P((-0.9, 97.6)), 'WG3', 'glazing')
    q = V.P((9.7, 99.7)); s.text(q[0], q[1], 'ขอบ R21 เหนือ', 2.0, ha='c', va='m', mask=True, kind='note')
    D.elev_marks(s, V)
    D.x_chain(s, V, 118.2, [-4.99, -4.00, -1.97, 6.26, 8.56, 10.66, 16.81, 17.01], off=10.0, chain='xA101')
    s.view_title(26, 104, 'ผังพื้นชั้นล่าง', '1:200', num='1')
    s.north(330, 100, ang=-90); s.scale_bar(26, 92, 200); legend_owner(s, 26, 80)
    notes(s, 150, 104, ['หมายเหตุ', '1. มิติเป็นเมตร ระดับอ้างอิงถนนหน้าโครงการ ±0.00 (ดู G-002)', '2. ผนัง ประตู ห้อง ดูตาราง A-701 / A-702',
                        '3. ห้องน้ำขยาย ดู A-401, A-402 บันได/ทางลาด ดู A-501, A-502', '4. เส้นประบาง = ขอบชั้นลอย/ลาน bouldering ด้านบน (A-102)',
                        '5. R11 และย้ายห้องเก็บของ Edge = แก้จากดีไซน์ F2, ชานพักทางลาด RP1 = F6 (ดู G-002 ข้อ 4)', '6. ห้องเปียก (พื้น F2: R06 R07 R09 R10 R11) FFL +0.98 ลาดเข้าท่อระบายพื้น ดู A-702'])
    setout(s, P, 150, 64)
    for r in ('G-002', 'A-701', 'A-702', 'A-102'): s.ref(r)
    return s

GR_ADD = [((2.10, 97.45), (10.70, 97.45)), ((10.70, 97.45), (10.70, 97.70)), ((14.81, 101.95), (16.76, 101.95))]
GR_DECK = [((-1.35, 68.10), (-1.35, 69.70)), ((12.20, 68.10), (12.20, 70.50))]      # GR1-D: deck front guard extended to the rear edge in front of CW3 (model HR001 starts at y 69.70)      # GR1-5 (grid 5) + GR1-F4 (F4 edge): not in the model, calc on S-401

def _guard_band(V, a, b):
    a, b = np.array(a, float), np.array(b, float); d = b - a; L = np.hypot(*d)
    if L < 1e-6: return
    n = np.array([-d[1], d[0]]) / L * 0.05
    q = [tuple(a + n), tuple(b + n), tuple(b - n), tuple(a - n)]
    V.fill(q, 0.15); V.pline(q, 'THICK', closed=True)

def guard_lines(s, V, P, zlo, zhi, add=()):
    """GR1 drawn as a dark 0.10 band (distinct from the slab edge line); top rails as modelled + added runs; posts as ticks."""
    for m in P['members']:
        ro = m['role']
        if 'guard' in ro and not any(k in ro for k in ('infill', 'post', 'bottom')) and zlo <= m['p0'][2] <= zhi:
            _guard_band(V, m['p0'][:2], m['p1'][:2])
    for a, b in add: _guard_band(V, a, b)

def a102(P):
    s = Sheet('A-102', 'ผังชั้นลอย และลาน bouldering', 'A', '1:100')
    V = View(s, 40, 264, 100, w0=(88.0, -0.4), axes=('y', '-x'))
    D.grids(s, V, xr=(-0.2, 17.3), yr=(88.0, 102.6), labels_y=['4', '5'])
    s.clip_view(V, (-0.2, 17.3), (88.0, 102.6))
    D.plan_base(s, V, 'mezz', P, grid=False)
    r = proj.room(P, 'R21')['poly']
    for a, b in zip(r, r[1:] + r[:1]):
        if abs(a[0] - 16.81) < 0.01 and abs(b[0] - 16.81) < 0.01: continue
        s.line(V.P(a), V.P(b), 'MED')
    guard_lines(s, V, P, 5.0, 5.6, add=GR_ADD)
    q = V.P((6.4, 98.1)); s.text(q[0], q[1], 'GR1 เพิ่มขอบกริด 5 (S-401 GR1-5)', 2.0, ha='c', va='m', mask=True, kind='note')
    q = V.P((1.3, 99.4)); s.text(q[0], q[1], 'SP2 ขึ้นถึง (ช่องเปิดราว)', 2.0, ha='c', va='m', mask=True, kind='note')
    q = V.P((7.0, 91.5)); s.text(q[0], q[1], 'ราวกันตก GR1 (A-501)', 2.0, ha='c', va='m', mask=True, kind='note')
    D.level_mark(s, V.P((14.5, 90.0)), 'FFL ' + lv(P['levels']['mezz']['z']))
    q = V.P((13.2, 99.7)); s.text(q[0], q[1], 'ส่วนขยาย F4 (S-401)', 2.0, ha='c', va='m', mask=True, kind='note')
    s.clip = None
    s.dim(V.P((2.10, 96.35)), V.P((2.10, 97.45)), -6.0, value=1.10, chain='a102sp2', h=2.0)
    for a_, b_ in zip([88.45, 95.55, 97.45], [95.55, 97.45, 101.95]): s.dim(V.P((-0.2, a_)), V.P((-0.2, b_)), 4.0, value=b_ - a_, chain='a102y1', h=2.0)
    s.dim(V.P((-0.2, 88.45)), V.P((-0.2, 101.95)), 9.5, value=101.95 - 88.45, chain='a102y1_total', h=2.0)
    D.x_chain(s, V, 88.0, [2.10, 6.27, 10.66, 16.86], off=-4.0, chain='a102x1')
    s.ref('S-401'); s.ref('A-501')
    s.view_title(40, 72, 'ผังชั้นลอย co-working', '1:100', num='1')
    V2 = View(s, 222, 268, 100, w0=(66.6, 2.0), axes=('y', '-x'))
    D.grids(s, V2, xr=(-2.0, 12.8), yr=(66.6, 76.2), labels_y=['1', '2'])
    s.clip_view(V2, (-2.0, 12.8), (66.6, 76.2))
    D.plan_base(s, V2, 'deck', P, grid=False)
    r = proj.room(P, 'R31')['poly']
    for a, b in zip(r, r[1:] + r[:1]):
        if abs(a[1] - 68.10) < 0.01 and abs(b[1] - 68.10) < 0.01: continue
        s.line(V2.P(a), V2.P(b), 'MED')
    guard_lines(s, V2, P, 6.9, 7.4, add=GR_DECK)
    q = V2.P((1.4, 70.6)); s.text(q[0], q[1], 'SP1 ขึ้นถึง: แผ่นเหล็กลายกันลื่น 6 มม. ปิดช่อง 0.15 ม.', 2.0, ha='c', va='m', mask=True, kind='note')
    D.level_mark(s, V2.P((9.0, 72.5)), 'ลาน ' + lv(P['levels']['deck']['z']))
    cw = P['tenant']['climbing_walls'][2]; V2.line(tuple(cw['a']), tuple(cw['b']), 'BYOWNER')
    q = V2.P((3.0, 72.4)); s.text(q[0], q[1], 'ผนังปีนผา CW3 (งานบริษัทยิม)', 2.0, ha='c', va='m', mask=True, kind='note')
    q = V2.P((6.0, 72.4)); s.text(q[0], q[1], 'เบาะรองตก (งานบริษัทยิม)', 2.0, ha='c', va='m', mask=True, kind='note')
    s.clip = None
    for a_, b_ in zip([67.75, 68.10, 74.05], [68.10, 74.05, 74.65]): s.dim(V2.P((-2.0, a_)), V2.P((-2.0, b_)), 8.0, value=b_ - a_, chain='a102y2', h=2.0)
    s.dim(V2.P((-2.0, 67.75)), V2.P((-2.0, 74.65)), 14.0, value=74.65 - 67.75, chain='a102y2_total', h=2.0)
    s.dim(V2.P((-1.40, 66.6)), V2.P((12.20, 66.6)), -4.0, value=13.60, chain='a102x2', h=2.0)
    s.dim(V2.P((-0.62, 74.05)), V2.P((0.58, 74.05)), -5.0, value=1.20, chain='a102sp1', h=2.0)
    q = V2.P((-0.02, 75.3)); s.text(q[0], q[1], 'ช่องเปิดราว SP1', 2.0, ha='c', va='m', mask=True, kind='note')
    q = V2.P((-1.40, 66.6)); s.text(q[0] - 3.0, q[1] + 1.0, f"ขอบลาน x -1.40 = กริด A +{-1.40 - P['gx']['A']:.2f}", 2.0, ha='r', va='b', kind='note')
    q = V2.P((12.20, 66.6)); s.text(q[0] - 3.0, q[1] - 1.0, f"ขอบลาน x 12.20 = กริด B -{P['gx']['B'] - 12.20:.2f}", 2.0, ha='r', va='t', kind='note')
    s.view_title(222, 108, 'ผังลาน bouldering ชั้น 2', '1:100', num='2')
    s.scale_bar(222, 96, 100); s.north(334, 110, ang=-90)
    notes(s, 222, 82, ['หมายเหตุ', '1. แถบทึบที่ขอบเปิด = ราวกันตก GR1 สูง 1.10 ม. จากผิวพื้น ช่องว่างไม่เกิน 100 มม. (ลาน: โมเดลราวบน +7.14 ให้ผลิตที่ +7.40 เสาสูง 1.24 จากหลังคาน ตาม calc)', '2. พื้นชั้นลอย คอนกรีต 100 มม. บน metal deck (F4) ดู A-702', '2a. ลาน: ช่องว่างขอบ y 68.10 ถึงผนังจั่ว (0.35-0.40 ม.) ปิดด้วยแผ่นเหล็กลายกันลื่น PL4.5 เชื่อมขอบคาน + ขอบกันของตก (kickplate) สูง 0.10 ม. / ราว GR1-D ต่อถึงขอบ x 12.20 หลัง CW3',
                        '3. ลาน bouldering ซีเมนต์บอร์ด 20 มม. บนตงเหล็ก (F5) ดู S-402', '4. บันไดวน SP1, SP2 ดู A-501', '5. มิติแนว x อ้างอิงกริด B: ขอบลาน bouldering ด้านหลังห่างกริด B 4.66 ม. (กริด A-B 21.70 ม. ดู A-101)'], w=118)
    s.ref('A-702'); s.ref('S-402')
    return s

def a103(P):
    s = Sheet('A-103', 'ผังหลังคา', 'A', '1:200')
    V = D.plan_view(s, 200, oy=250, x_top=-7.6)
    D.grids(s, V); D.grid_dims(s, V)
    R = P['roof']; e = P['grid']['envelope']
    V.pline([(e['x0'], e['y0']), (e['x1'], e['y0']), (e['x1'], e['y1']), (e['x0'], e['y1'])], 'THICK', True)
    for z in R['zones']:
        y0, y1 = z['y']; ins = 0.2
        V.pline([(e['x0'] + ins, y0 + ins), (e['x1'] - ins, y0 + ins), (e['x1'] - ins, y1 - ins), (e['x0'] + ins, y1 - ins)], 'THIN', True)
        for xg in (e['x0'] + 0.5, e['x1'] - 0.5): V.line((xg, y0 + ins), (xg, y1 - ins), 'HIDDEN')
        V.line((R['ridge_x'], y0 + ins), (R['ridge_x'], y1 - ins), 'MED')
        ym = (y0 + y1) / 2 + (3.0 if z['id'] == 'RL' else 0) - 0.6
        for dy in np.arange(0.0, 6.0, 0.25):                       # slope arrow + label clear of skylight bands
            c = [ym + sg * dy for sg in (1, -1)]
            c = [v for v in c if y0 + 1.5 < v < y1 - 1.5 and not any(b[1] - 1.6 < v < b[3] + 0.4 for b in R['skylights'])]
            if c: ym = c[0]; break
        for x0_, x1_ in ((R['ridge_x'] - 1.0, e['x0'] + 2.5), (R['ridge_x'] + 1.0, e['x1'] - 2.5)):
            V.line((x0_, ym), (x1_, ym), 'THIN')
            d = 1 if x1_ > x0_ else -1; V.line((x1_, ym), (x1_ - d * 0.6, ym - 0.3), 'THIN'); V.line((x1_, ym), (x1_ - d * 0.6, ym + 0.3), 'THIN')
            q = V.P(((x0_ + x1_) / 2, ym + 0.9)); s.text(q[0], q[1], f"ลาด {R['pitch_deg']}°", 2.0, ha='c', va='m', mask=True, kind='note')
        q = V.P((R['ridge_x'] - 2.0, (y0 + y1) / 2 - 3.0))
        s.mtext(q[0], q[1], [z['name'], f"ชายคา {lv(z['eave'])} สัน {lv(z['ridge'])}", f"ขอบ parapet {lv(z['parapet'])}"], 2.0, lh=2.1, mask=True, kind='note')
    for b in R['skylights']:
        V.pline([(b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])], 'MED', True)
        V.line((b[0], b[1]), (b[2], b[3]), 'XTHIN'); V.line((b[0], b[3]), (b[2], b[1]), 'XTHIN')
    c = R['court']['box']; V.pline([(c[0], c[1]), (c[2], c[1]), (c[2], c[3]), (c[0], c[3])], 'MED', True)
    V.line((c[0], c[1]), (c[2], c[3]), 'THIN'); V.line((c[0], c[3]), (c[2], c[1]), 'THIN')
    q = V.P((-3.4, 96.8)); s.text(q[0], q[1], 'คอร์ตเปิดโล่ง', 2.0, ha='c', va='m', mask=True, kind='note')
    for r in P['SN']['rain']:
        for p in r['dps']:
            q = V.P(tuple(p)); s.circle(q, 1.2, 'MED')
    s.view_title(26, 104, 'ผังหลังคา', '1:200', num='1'); s.north(330, 100, ang=-90); s.scale_bar(26, 92, 200)
    notes(s, 140, 104, ['หมายเหตุ', '1. ' + R['sheet'], '2. skylight 14 แถบ (กากบาท): ' + R['skylight']['spec'], '3. ' + R['gutter'] + ' ท่อลง (วงกลม) ดู SN-103',
                        '4. ' + R['parapet_cap'] + ' / flashing รอบ skylight ดู A-601 D3 / ขอบชนผนังต่างระดับแนวเสา 4: apron flashing COLORBOND 0.47 พับขึ้นผนัง 150 ทับหลังคา 200 + foam filler + ซีล / ขอบช่องเปิดลานกลาง y 90.40-95.60: รางน้ำ COLORBOND กว้าง 150 ด้านที่หลังคาลาดเข้า ท่อลง Ø 100 ลงบ่อพักในลาน ด้านอื่นพับครอบ flashing', '5. ผนังช่วงต่างระดับแนวเสา 4 COLORBOND 0.47 มม. จากหลังคาต่ำถึง +16.40'], w=200)
    s.ref('SN-103'); s.ref('A-601')
    return s

def a104(P):
    s = Sheet('A-104', 'ผังฝ้าเพดาน', 'A', '1:200')
    V = D.plan_view(s, 200, oy=250, x_top=-7.6)
    D.grids(s, V); D.envelope(s, V); D.walls(s, V, P)
    D.columns(s, V, z=1.5)
    for r in P['rooms']:
        if r['level'] != 'ffl': continue
        cc = [f for f in r['fin'] if f.startswith('C')][0]
        poly = r['poly']
        c = tuple(r['lab']) if 'lab' in r else proj.centroid(poly); q = V.P(c)
        if cc in ('C1', 'C2'):
            pts = [V.P(tuple(p)) for p in poly]
            xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
            for k in np.arange(min(xs) + 2.5, max(xs), 2.5):
                if abs(k - q[0]) > 6: s.line((k, min(ys) + 0.4), (k, max(ys) - 0.4), 'XTHIN')
        z = P['levels']['ffl']['z'] - (0.02 if r['fin'][0] == 'F2' else 0.0) + (r['h'] if isinstance(r['h'], (int, float)) else 0)
        txt = f"{cc} {lv(z)}" if cc != 'C0' and proj.poly_area(poly) > 8 else cc
        s.text(q[0], q[1], txt, 2.0, ha='c', va='m', bold=True, mask=True, kind='ceiling'); s.tag('ceiling', cc)
    for st in P['stairs']:
        if st['id'] == 'SP2':
            V.circle(tuple(st['centre']), st['r'] + 0.20, 'MED'); q = V.P((st['centre'][0] + st['r'] + 0.5, st['centre'][1]))
            s.text(q[0], q[1], 'ช่องเปิดฝ้า SP2', 2.0, ha='c', va='m', mask=True, kind='note')
    V.pline([(-4.99, 67.58), (-4.00, 67.58), (-4.00, 117.63), (-4.99, 117.63)], 'THIN', True)
    q = V.P((-3.0, 76.0)); s.text(q[0], q[1], 'C4 ริบบิ้น (A-602)', 2.0, ha='c', va='m', bold=True, mask=True, kind='ceiling'); s.tag('ceiling', 'C4')
    q = V.P((-4.5, 102.6)); s.text(q[0], q[1], 'C3', 2.0, ha='c', va='m', bold=True, mask=True, kind='ceiling'); s.tag('ceiling', 'C3')
    s.ref('A-602')
    s.view_title(26, 104, 'ผังฝ้าเพดาน (มองขึ้น)', '1:200', num='1'); s.north(330, 100, ang=-90); s.scale_bar(26, 92, 200)
    notes(s, 140, 104, ['หมายเหตุ', '1. รหัสฝ้า + ระดับใต้ฝ้า (จากถนน ±0.00) รายละเอียดวัสดุดู A-702', '2. เส้นบาง = ทิศทางโครงคร่าวฝ้าหลัก @ 0.50 ม.',
                        '3. ช่องเปิดตรวจซ่อมฝ้า 0.60 x 0.60 ม. ห้องละ 1 จุด เหนือแนวท่อ', '4. ตำแหน่งดวงโคมดู E-201 / E-202 (ไม่แสดงซ้ำในแผ่นนี้)',
                        '5. C0 = ไม่มีฝ้า โครงหลังคาเปลือย ฉนวน PU ใต้แผ่นหลังคา', '6. ห้องเล็กแสดงเฉพาะรหัสฝ้า ระดับดู A-702',
                        f"7. ฝ้า R03 ต่ำกว่าท้องคานชั้นลอย (BR_B ท้องคาน +3.72) / R08 +3.40 / R04 R06 R07 R09 R10 R11 +3.20 (ท่อน้ำ +3.30 เหนือฝ้า ใต้ท้องคานต่ำสุด CM_K1 +3.46) / ช่องเปิดฝ้ารอบบันไดวน SP2 รัศมี {[x for x in P['stairs'] if x['id'] == 'SP2'][0]['r'] + 0.20:.2f} ม. ขอบโครงซีไลน์ปิดขอบ ทาสี (ระยะศีรษะผ่านช่องเปิด ไม่น้อยกว่า 2.00 ม.)"], w=200)
    s.ref('A-702'); s.ref('E-201'); s.ref('E-202')
    return s

# ------------------------------------------------------------------ elevations / sections from model slices
LAYM_E = {'wall': 'MED', 'roof': 'MED', 'outside': 'THIN', 'upper': 'THIN', 'structure': 'XTHIN'}
LAYM_S = {'wall': 'THICK', 'roof': 'THICK', 'structure': 'MED', 'upper': 'MED', 'outside': 'THIN', 'ceiling': 'THIN', 'climb': 'BYOWNER'}

def elev_levels(s, V, x_paper, keys, left=False, P=None):
    P = P or proj.load()
    last, shift = None, 0
    for k in sorted(keys, key=lambda k: P['levels'][k]['z']):
        z = P['levels'][k]['z']; q = V.P((0, 0, z))
        shift = (0 if shift else (-1 if left else 1) * 32) if last is not None and abs(q[1] - last) < 4.6 else 0
        last = q[1]; xp = x_paper + shift; q = (xp, q[1])
        if shift: s.line((x_paper, q[1]), (xp, q[1]), 'XTHIN')
        x_paper_, x_paper = x_paper, xp
        s.line((x_paper - (6 if not left else -6), q[1]), (x_paper + (1.4 if not left else -1.4), q[1]), 'THIN')
        D.level_mark(s, q, f"{lv(z)} {P['levels'][k]['name']}" if not left else lv(z), left=left)
        x_paper = x_paper_

def ground(s, V, a, b, z=0.2):
    pa = V.P(a + (z,)); pb = V.P(b + (z,)); s.line(pa, pb, 'THICK')

def grid_v(s, V, labels, pts, z0=-0.6, z1=17.2):
    for k, p in zip(labels, pts):
        a = V.P(p + (z0,)); b = V.P(p + (z1,)); s.line(a, b, 'GRID')
        s.group('gb'); s.top = True; c = (a[0], a[1] - 3.0); s.circle(c, 3.0, 'MED', fillc='#fff'); s.text(c[0], c[1], k, 2.5, ha='c', va='m', bold=True, kind='grid'); s.group(); s.top = False
        s.tag('grid', k)

def tagc(s, q, tg, kind):
    s.group('gt'); s.top = True; s.circle(q, 3.0, 'TAG', fillc='#fff'); s.text(q[0], q[1], tg, 2.0, ha='c', va='m', kind='tag'); s.group(); s.top = False; s.tag(kind, tg)

def a201(P):
    s = Sheet('A-201', 'รูปด้าน E1 (หน้า) และ E2 (หลัง)', 'A', '1:200')
    gy = P['gy']
    V = View(s, 34, 186, 200, w0=(-118.8, -0.6), axes=('-y', 'z'))
    D.mesh_draw(s, V, 0, -4.90, ARCH, LAYM_E); D.mesh_draw(s, V, 0, -1.90, ('wall',), {'wall': 'XTHIN'})
    ground(s, V, (-4.99, 118.6), (-4.99, 66.6), 0.0)
    grid_v(s, V, list(gy.keys()), [(-4.99, v) for v in gy.values()])
    elev_levels(s, V, 296, ['ffl', 'eave_lo', 'parapet_lo', 'eave_hi', 'parapet_hi'], P=P)
    D.level_mark(s, V.P((-4.99, 66.0, 0.2)), 'ลาน +0.20'); D.level_mark(s, V.P((-4.99, 119.6, 0.0)), 'ถนน ±0.00')
    for st in P['stairs']:
        if 'box' in st:
            yc = (st['box'][1] + st['box'][3]) / 2 if st['id'] != 'RP1' else 114.0; q = V.P((-5.6, yc, -0.75)); s.text(q[0], q[1], st['id'], 2.0, ha='c', va='m', bold=True, mask=True, kind='tag')
    for o in P['openings']:
        if o['wall'] == 'G1-01':
            q = V.P((-4.99, o['at'][1], 0.6)); s.group('dt'); s.top = True; s.rect(q[0] - 2.9, q[1] - 1.8, 5.8, 3.6, 'TAG'); s.text(q[0], q[1], o['tag'], 2.0, ha='c', va='m', mask=True, kind='tag'); s.group(); s.top = False; s.tag('door', o['tag'])
    tagc(s, V.P((-4.99, 101.0, 2.3)), 'WG1', 'glazing'); tagc(s, V.P((-4.99, 93.0, 5.5)), 'WG4', 'glazing'); tagc(s, V.P((-4.99, 114.0, 5.5)), 'WG2', 'glazing')
    s.view_title(30, 166, 'รูปด้าน E1 ด้านหน้า (ถนนกาญจนวนิช)', '1:200', num='E1')
    V2 = View(s, 34, 72, 200, w0=(66.4, -0.6), axes=('y', 'z'))
    D.mesh_draw(s, V2, 0, 16.95, ARCH, LAYM_E)
    ground(s, V2, (17.01, 66.6), (17.01, 118.6), 0.2)
    grid_v(s, V2, list(gy.keys()), [(17.01, v) for v in gy.values()])
    elev_levels(s, V2, 296, ['site', 'eave_lo', 'parapet_lo', 'eave_hi', 'parapet_hi'], P=P)
    q = V2.P((17.01, 92.95, -0.4)); s.text(q[0] + 1.5, q[1], 'ท่อลง DP ลงรางยู (SN-103)', 2.0, ha='l', va='m', mask=True, kind='note')
    s.view_title(30, 52, 'รูปด้าน E2 ด้านหลัง', '1:200', num='E2')
    notes(s, 150, 52, ['วัสดุ', '1. ผนัง COLORBOND ขาว 0.47 มม. + PU 25 มม. (G: โซนผา/Edge ตาม BOQ 07.73-07.74)', '2. parapet และหน้าจั่วเหนือหลังคา ZINCALUME 0.42 มม.',
                       '3. กระจก WG1-WG4 ประตู D01 D02 ดูตาราง A-701', '4. รายละเอียดขอบหลังคา รางน้ำ ฐานผนัง ดู A-601'])
    s.ref('A-701'); s.ref('A-601'); s.scale_bar(30, 36, 200)
    return s

def a202(P):
    s = Sheet('A-202', 'รูปด้าน E3 (ทิศใต้) และ E4 (ทิศเหนือ)', 'A', '1:200')
    gx = P['gx']
    V = View(s, 40, 182, 200, w0=(-8.0, -0.6), axes=('x', 'z'))
    D.mesh_draw(s, V, 1, 67.62, ARCH, LAYM_E)
    ground(s, V, (-7.5, 67.58), (18.5, 67.58), 0.2)
    grid_v(s, V, ['A', 'B'], [(v, 67.58) for v in gx.values()])
    elev_levels(s, V, 182, ['ffl', 'deck', 'eave_hi', 'parapet_hi'], P=P)
    s.view_title(36, 170, 'รูปด้าน E3 ทิศใต้ (โซนผา)', '1:200', num='E3')
    V2 = View(s, 40, 62, 200, w0=(-18.5, -0.6), axes=('-x', 'z'))
    D.mesh_draw(s, V2, 1, 117.55, ARCH, LAYM_E)
    ground(s, V2, (18.5, 117.63), (-7.5, 117.63), 0.2)
    grid_v(s, V2, ['B', 'A'], [(v, 117.63) for v in (gx['B'], gx['A'])])
    lvz = lambda k: P['levels'][k]['z']
    V2.pline([(-4.99, 117.63, lvz('parapet_lo')), (-4.99, 117.63, lvz('parapet_hi')), (17.01, 117.63, lvz('parapet_hi')), (17.01, 117.63, lvz('parapet_lo'))], 'MED')
    V2.line((-4.99, 117.63, lvz('eave_hi')), (17.01, 117.63, lvz('eave_hi')), 'THIN')
    q = V2.P((6.0, 117.63, 12.0)); s.text(q[0], q[1], 'ผนังต่างระดับแนวกริด 4 (ด้านหลัง ห่าง 29.2 ม.)', 2.0, ha='c', va='m', mask=True, kind='note')
    elev_levels(s, V2, 182, ['ffl', 'eave_lo', 'parapet_lo', 'eave_hi', 'parapet_hi'], P=P)
    s.view_title(36, 50, 'รูปด้าน E4 ทิศเหนือ (Edge)', '1:200', num='E4')
    tagc(s, V.P((12.2, 67.58, 9.0)), 'WG2', 'glazing'); tagc(s, V2.P((2.0, 117.63, 3.0)), 'WG2', 'glazing')
    notes(s, 230, 260, ['วัสดุ', '1. ผนังหน้าจั่ว COLORBOND ขาว 0.47 มม. บน girt C200 / wind post (S-201)', '2. กระจกหน้าจั่ว WG2 ตาม A-701',
                       '3. ขอบหัวผนังครอบ ZINCALUME 0.42 มม. ดู A-601'])
    s.ref('S-201'); s.ref('A-701'); s.ref('A-601'); s.scale_bar(230, 220, 200)
    return s

def poly_cut(poly, axis, val):
    """Segments of a polygon on the line (axis 1: y=val, returns x ranges; axis 0: x=val, returns y ranges)."""
    u = 0 if axis == 1 else 1; w = 1 - u; xs = []
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        if (a[w] - val) * (b[w] - val) < 0 or (a[w] == val) != (b[w] == val) and min(a[w], b[w]) < val < max(a[w], b[w]) + 1e-9 and a[w] != b[w]:
            xs.append(a[u] + (b[u] - a[u]) * (val - a[w]) / (b[w] - a[w]))
    xs = sorted(set(round(v, 3) for v in xs))
    return [(xs[i], xs[i + 1]) for i in range(0, len(xs) - 1, 2)]

def room_cut(s, V, P, axis, val, label=True):
    """Cut slabs (mezz / deck) and ceilings + partition walls of small rooms on a section line."""
    pt = (lambda u, z: (u, val, z)) if axis == 1 else (lambda u, z: (val, u, z))
    lvz = {k: v['z'] for k, v in P['levels'].items() if isinstance(v, dict)}
    env = (-1.90, 16.75) if axis == 1 else (68.2, 117.0)
    walls = {}
    for r in P['rooms']:
        for a, b in poly_cut(r['poly'], axis, val):
            if r['level'] in ('mezz', 'deck'):
                z = lvz[r['level']]
                V.pline([pt(a, z), pt(b, z), pt(b, z - 0.25), pt(a, z - 0.25)], 'THICK', True)
                for k in range(int((b - a) / 0.6)):
                    u = a + 0.3 + k * 0.6; V.line(pt(u, z - 0.25), pt(u + 0.15, z), 'THIN')
                if label and b - a > 2.0:
                    q = V.P(pt((a + b) / 2, z + 0.45)); s.text(q[0], q[1], f"{r['id']} พื้น {r['fin'][0]} {D.fmt_lv(z)}", 2.0, ha='c', va='b', mask=True, kind='note')
            elif isinstance(r.get('h'), (int, float)):
                zc = lvz['ffl'] - (0.02 if r['fin'][0] == 'F2' else 0.0) + r['h']
                V.line(pt(a, zc), pt(b, zc), 'MED')
                if label and b - a > 2.0 and axis == 1:
                    q = V.P(pt((a + b) / 2, lvz['ffl'] + 1.3)); s.text(q[0], q[1], r['id'], 2.0, ha='c', va='m', bold=True, mask=True, kind='room')
                    q = V.P(pt((a + b) / 2, zc)); s.text(q[0], q[1] - 1.0, f"ฝ้า {r['fin'][2]} {D.fmt_lv(zc)}", 2.0, ha='c', va='t', mask=True, kind='note')
                for e in (a, b):
                    if env[0] < e < env[1]: walls[round(e, 2)] = max(walls.get(round(e, 2), 0), zc)
    def real_wall(e):          # a room edge is drawn as a wall only where a modelled wall crosses the section line there
        u = 0 if axis == 1 else 1; w_ = 1 - u
        for wl in P['walls']:
            a_, b_ = wl['a'], wl['b']
            if min(a_[w_], b_[w_]) - 1e-6 <= val <= max(a_[w_], b_[w_]) + 1e-6:
                if abs(b_[w_] - a_[w_]) < 1e-9: continue
                cu = a_[u] + (b_[u] - a_[u]) * (val - a_[w_]) / (b_[w_] - a_[w_])
                if abs(cu - e) < 0.15: return True
        return False
    done = []
    for e in sorted(walls):
        if any(abs(e - d) < 0.15 for d in done): continue
        if not real_wall(e): done.append(e); continue
        near = [k for k in walls if abs(k - e) < 0.15]; lo, hi = min(near), max(near)
        if hi - lo < 0.05: lo, hi = (e - 0.05, e + 0.05) if True else (lo, hi)
        V.pline([pt(lo, lvz['ffl']), pt(hi, lvz['ffl']), pt(hi, max(walls[k] for k in near)), pt(lo, max(walls[k] for k in near))], 'THICK', True)
        done += near

def walkway_cut(s, V, P, axis, val):
    if axis != 1: return
    w = P['site']['walkway']['box']; z = w and P['site']['walkway']['z']
    V.pline([(w[0], val, z), (w[2], val, z), (w[2], val, z - 0.15), (w[0], val, z - 0.15)], 'MED', True)
    V.line((w[0], val, P['levels']['site']['z']), (w[0], val, z - 0.15), 'MED')
    q = V.P((w[0] + 0.1, val, z + 0.35)); s.text(q[0], q[1], 'ทางเดินหน้า +1.00', 2.0, ha='l', va='b', mask=True, kind='note')

def foundation_schematic(s, V, y, P):
    for f in P['footings']:
        if abs(f['y'] - y) > 0.3 or f['kind'] != 'main': continue
        L, B, Dd = f['cap']; top = -0.25
        x = f['x']; V.pline([(x - L / 2, y, top), (x + L / 2, y, top), (x + L / 2, y, top - Dd), (x - L / 2, y, top - Dd)], 'HIDDEN', True)

def section_sheet(P, no, title, y, num):
    s = Sheet(no, title, 'A', '1:100')
    V = View(s, 70, 66, 100, w0=(-6.2, 0.0), axes=('x', 'z'))
    D.mesh_draw(s, V, 1, y, ARCH + ('climb',), LAYM_S)
    V.pline([(-1.97, y, 1.0), (16.81, y, 1.0), (16.81, y, 0.85), (-1.97, y, 0.85)], 'MED', True)
    ground(s, V, (-6.2, y), (-4.0, y), 0.2); ground(s, V, (17.01, y), (18.2, y), 0.2)
    foundation_schematic(s, V, P['gy']['3'] if y < 88 else P['gy']['6'], P)
    room_cut(s, V, P, 1, y); walkway_cut(s, V, P, 1, y)
    grid_v(s, V, ['A', 'B'], [(v, y) for v in P['gx'].values()], z0=-1.4)
    keys = ['site', 'ffl', 'deck', 'eave_hi', 'parapet_hi'] if y < 88.45 else ['site', 'ffl', 'mezz', 'eave_lo', 'parapet_lo']
    elev_levels(s, V, 300, keys, P=P)
    q = V.P((6.0, y, 3.0)); s.text(q[0], q[1], 'R01 โถงปีนผา' if y < 88.45 else 'R12 โซน Edge', 2.2, ha='c', va='m', bold=True, mask=True, kind='room')
    s.view_title(30, 36, title, '1:100', num=num)
    notes(s, 150, 40, ['หมายเหตุ', '1. เส้นหนา = ส่วนที่ถูกตัด (ผนัง หลังคา) เส้นกลาง = โครงเหล็ก (S-301 ถึง S-303)', '2. เส้นประ = ผนังปีนผา (งานบริษัทยิม) และฐานราก (S-101)',
                       '3. ระดับทั้งหมดอ้างอิงถนน ±0.00'], w=185)
    s.ref('S-101'); s.ref('S-301'); s.scale_bar(30, 22, 100)
    return s

def a301(P): return section_sheet(P, 'A-301', 'รูปตัด 1-1 (ตัดขวางโซนผา)', 80.0, '1')
def a302(P): return section_sheet(P, 'A-302', 'รูปตัด 2-2 (ตัดขวางโซน Edge)', 100.0, '2')

def a303(P):
    s = Sheet('A-303', 'รูปตัด 3-3 (ตัดตามยาว)', 'A', '1:200')
    V = View(s, 34, 150, 200, w0=(66.4, -0.6), axes=('y', 'z'))
    D.mesh_draw(s, V, 0, 3.0, ARCH + ('climb',), LAYM_S)
    V.pline([(3.0, 68.1, 1.0), (3.0, 117.08, 1.0), (3.0, 117.08, 0.85), (3.0, 68.1, 0.85)], 'MED', True)
    grid_v(s, V, list(P['gy'].keys()), [(3.0, v) for v in P['gy'].values()])
    room_cut(s, V, P, 0, 3.0, label=False)
    elev_levels(s, V, 286, ['ffl', 'mezz', 'deck', 'eave_lo', 'eave_hi', 'parapet_hi'], P=P)
    for txt, y, z in (('R01 โถงปีนผา', 80.0, 3.0), ('R03 โถงต้อนรับ', 92.5, 2.0), ('R12 โซน Edge', 108.0, 3.0), ('R31 bouldering', 71.0, 7.6), ('R21 co-working', 92.5, 5.4)):
        q = V.P((3.0, y, z)); s.text(q[0], q[1], txt, 2.0, ha='c', va='m', mask=True, kind='room')
    s.view_title(30, 130, 'รูปตัด 3-3 มองไปทางด้านหน้าอาคาร', '1:200', num='3')
    notes(s, 150, 130, ['หมายเหตุ', '1. หลังคาส่วนสูงเหนือโซนผา (grid 1-4) ส่วนต่ำ grid 4-8 ผนังต่างระดับแนวเสา 4', '2. รายละเอียดชั้นลอย ลาน bouldering ดู A-102 / S-401 / S-402'], w=185)
    s.ref('A-102'); s.ref('S-401'); s.ref('S-402'); s.scale_bar(30, 112, 200)
    return s

# ------------------------------------------------------------------ enlarged toilets
def enlarged(P, no, title, y0, y1, x0, x1, num, scale=50, oy=270):
    s = Sheet(no, title, 'A', f'1:{scale}')
    V = View(s, 40, oy, scale, w0=(y0, -x0), axes=('y', '-x'))
    D.grids(s, V, xr=(x0 - 0.3, x1 + 0.3), yr=(y0 - 0.3, y1 + 0.3), labels_y=[k for k, v in P['gy'].items() if y0 <= v <= y1])
    s.clip_view(V, (x0 - 0.3, x1 + 0.3), (y0 - 0.3, y1 + 0.3))
    Pw = dict(P); Pw['walls'] = [w for w in P['walls'] if (min(w['a'][0], w['b'][0]) <= x1 and max(w['a'][0], w['b'][0]) >= x0)
                                 and (min(w['a'][1], w['b'][1]) <= y1 and max(w['a'][1], w['b'][1]) >= y0) and not w['type'].startswith('G')]
    D.walls(s, V, Pw)
    Pd = dict(P); Pd['openings'] = [o for o in P['openings'] if any(w['id'] == o['wall'] for w in Pw['walls']) and y0 <= o['at'][1] <= y1]
    D.doors(s, V, Pd)
    D.fixtures(s, V, P); D.cubicles(s, V, P); D.columns(s, V, z=1.5)
    s.line(V.P((16.81, y0 - 0.3)), V.P((16.81, y1 + 0.3)), 'THICK')
    for r in P['rooms']:
        if r['level'] != 'ffl': continue
        c = tuple(r['lab']) if 'lab' in r else proj.centroid(r['poly'])
        if not (y0 < c[1] < y1 and x0 < c[0] < x1): continue
        q = V.P((c[0], c[1]))
        s.text(q[0], q[1], r['id'], 2.4, ha='c', va='m', bold=True, mask=True, kind='room'); s.tag('room', r['id'])
    for p in P['sanitary_fixtures']['FD']['fixed']:
        if y0 < p[1] < y1 and x0 < p[0] < x1:
            q = V.P(tuple(p)); s.circle(q, 1.6, 'MED'); s.line((q[0] - 1.1, q[1]), (q[0] + 1.1, q[1]), 'THIN')
    F2 = P['sanitary_fixtures']
    for code, grp, key in (('WC1', 'WC', 'men'), ('WC1', 'WC', 'women'), ('WC1', 'WC', 'women_annex'), ('WC2', 'WC', 'acc'), ('UR1', 'UR', 'men'), ('LAV1', 'LAV', 'men'), ('LAV1', 'LAV', 'women'),
                           ('LAV2', 'LAV', 'acc'), ('SH1', 'SH', 'men'), ('SH1', 'SH', 'women'), ('MS1', 'MS', 'maid')):
        pts = [p for p in F2[grp][key] if y0 < p[1] < y1 and x0 < p[0] < x1]
        if not pts: continue
        TAGAT = {'acc': {'WC2': (7.05, 92.95), 'LAV2': (8.15, 91.30)}, 'maid': {'MS1': (8.20, 90.10)}, 'women': {'LAV1': (12.35, 95.85)}}   # tight rooms: keep bubbles off drains / grab bars
        p = pts[len(pts) // 2]; u = D._face(P, p); q = V.P(TAGAT[key][code]) if code in TAGAT.get(key, {}) else V.P(tuple(np.array(p) - u * 0.95))
        tagc(s, q, code, 'fixture')
    s.clip = None
    return s, V

def setout(s, P, x0, y0):
    """Setting-out table for items not on grid lines (doors, stairs, ramp, counter)."""
    gx, gy = P['gx'], P['gy']
    def ref(v, G):
        k, g = min(G.items(), key=lambda kv: abs(kv[1] - v)); d = v - g
        return k if abs(d) < 0.0005 else f"{k} {'+' if d > 0 else '-'}" + f"{abs(d):.3f}".rstrip('0').rstrip('.')
    rows = []
    for o in P['openings']:
        if o['tag'] in ('D01', 'D02', 'D11'): rows.append([o['tag'], 'ศูนย์ประตู', ref(o['at'][0], gx), ref(o['at'][1], gy), f"กว้าง {o['w']:.2f}"])
    for st in P['stairs']:
        if 'centre' in st: rows.append([st['id'], 'ศูนย์แกนบันไดวน', ref(st['centre'][0], gx), ref(st['centre'][1], gy), f"R {st['r']:.2f}"])
        else:
            b = st['box']
            if 'top_landing' in st:
                tl = st['top_landing']; y1 = st['runs'][-1][1] + 1.50
                rows.append([st['id'], 'ทางลาดรวมชานพัก มุมต่ำสุด', ref(tl[0], gx), ref(tl[1], gy), f"{b[2] - b[0]:.2f} x {y1 - tl[1]:.2f}"])
            else: rows.append([st['id'], 'มุมกล่อง x/y ต่ำสุด', ref(b[0], gx), ref(b[1], gy), f"{b[2] - b[0]:.2f} x {b[3] - b[1]:.2f}"])
    cb = P['tenant']['counter']['box']
    if cb: rows.append(['CTR', 'เคาน์เตอร์ มุม x/y ต่ำสุด', ref(cb[0], gx), ref(cb[1], gy), f"{cb[2] - cb[0]:.2f} x {cb[3] - cb[1]:.2f}"])
    s.text(x0, y0 + 3.0, 'ตารางวางผังรายการนอกแนวกริด (ม. ระยะ + = ทิศ x หรือ y เพิ่ม)', 2.2, bold=True, kind='title')
    s.table(x0, y0, [('รายการ', 14, 'c'), ('จุดอ้างอิง', 40, 'l'), ('จากกริด A/B', 26, 'c'), ('จากกริด 1-8', 26, 'c'), ('ขนาด', 26, 'c')], rows, h=2.0)

def a401(P):
    s, V = enlarged(P, 'A-401', 'ห้องน้ำชาย ผู้พิการ ห้องบริการ (ขยาย)', 88.0, 95.2, 6.0, 17.2, 'A')
    D.x_chain(s, V, 95.3, [10.66, 12.13, 16.81], off=10.0, chain='men_x')
    ys = [88.45, 91.67, 94.85]
    for a, b in zip(ys[:-1], ys[1:]): s.dim(V.P((17.05, a)), V.P((17.05, b)), -8.0, value=b - a, chain='men_y')
    s.dim(V.P((17.05, ys[0])), V.P((17.05, ys[-1])), -14.0, value=ys[-1] - ys[0], chain='men_y_total')
    for a, b in (((6.40, 92.2), (6.40, 93.1)), ((6.45, 93.17), (7.25, 93.17))): s.line(V.P(a), V.P(b), 'THICK')     # fixed bars: side wall + behind WC2
    s.line(V.P((7.20, 92.25)), V.P((7.20, 93.10)), 'HIDDEN')                                                         # fold-up bar, transfer side
    tagc(s, V.P((6.50, 92.15)), 'GB1', 'fixture')
    s.circle(V.P((7.76, 92.25)), 0.75 * V.k, 'HIDDEN')                                                               # 1.50 m turning circle
    s.dim(V.P((6.31, 93.40)), V.P((7.19, 93.40)), 3.0, value=0.88, chain='r07_x'); s.dim(V.P((7.19, 93.40)), V.P((8.51, 93.40)), 3.0, value=1.32, chain='r07_x')
    s.dim(V.P((8.30, 91.00)), V.P((8.30, 93.25)), 0.0, value=2.25, chain='r07_y')
    s.view_title(214, 270, 'ผังขยายห้องน้ำชาย / ผู้พิการ', '1:50', num='A')
    yy = notes(s, 214, 254, ['หมายเหตุ', '1. พื้นกระเบื้อง F2 ลาดเข้าท่อระบายพื้น 1:100 (กฎกระทรวงฉบับที่ 39 ข้อ 9)', '2. ผนังกั้นห้องส้วม compact HPL 12 มม. สูง 1.80 ม. ยกจากพื้น 0.15 ม. ประตู 0.60 ม.',
                       '3. ห้องส้วมกว้างภายในไม่น้อยกว่า 0.90 ม. พื้นที่ไม่น้อยกว่า 0.90 ตร.ม.', '4. ห้องน้ำผู้พิการ R07: ประตูบานเลื่อน D05 ช่องสุทธิ 0.90 ม. ไม่มีธรณียก: พื้นต่าง 20 มม. ทำลาดเอียง 1:2 ในพื้น (+1.00 → +0.98) / ที่ว่างข้างโถ 1.32 ม. (≥ 0.90) / วงเลี้ยว Ø 1.50 ม. (เส้นประ) / ราวจับ GB1 สูง 0.65-0.70 ม. ผนังข้าง + หลังโถ ราวพับได้ฝั่งว่าง (เส้นประ) / อ่าง LAV2 ใต้อ่างโล่ง สูง 0.75-0.80 ม. (กฎกระทรวงสิ่งอำนวยความสะดวก 2548)',
                       f"5. โถปัสสาวะเพิ่ม 2 ชุด (F3) รวม 12 ชุด / ส้วมชาย {P['SN']['fixture_count']['WC_men']} + ห้องผู้พิการ R07 (ใช้ร่วมชาย-หญิง นับฝั่งชาย) 1 = {P['SN']['fixture_count']['WC_men'] + 1} ชุด อ่างล้างมือ {P['SN']['fixture_count']['LAV_men']} + 1 (กฎกระทรวงฉบับที่ 39)", '6. สุขภัณฑ์ดูตาราง SN-001 ท่อ ดู SN-101 / SN-102', '7. วงกลมขีดกลาง = ท่อระบายน้ำพื้น FD Ø 75 มม.'], w=128)
    s.ref('SN-001'); s.ref('SN-101'); s.ref('SN-102'); s.scale_bar(214, yy - 6, 50)
    s.north(330, yy - 30, ang=-90)
    return s

def a402(P):
    s, V = enlarged(P, 'A-402', 'ห้องน้ำหญิง และห้องส้วมหญิงส่วนต่อ (ขยาย)', 94.6, 108.55, 10.4, 17.2, 'B', scale=50, oy=262)
    ys = [94.85, 97.63, 101.95, 108.50]
    for a, b in zip(ys[:-1], ys[1:]): s.dim(V.P((10.45, a)), V.P((10.45, b)), 8.0, value=b - a, chain='wy')
    s.dim(V.P((10.45, ys[0])), V.P((10.45, ys[-1])), 14.0, value=ys[-1] - ys[0], chain='wy_total')
    D.x_chain(s, V, 108.8, [12.66, 14.16, 15.31, 16.81], off=11.0, chain='annex_x')
    s.view_title(30, 106, 'ผังขยายห้องน้ำหญิง + ส่วนต่อ R11', '1:50', num='B')
    yy = notes(s, 30, 90, ['หมายเหตุ', '1. ห้องส้วมหญิงส่วนต่อ R11: 13 ห้อง (แถวตะวันตก 7 + แถวหลัง 6) ระยะห้อง 0.915 (ช่องสุทธิ 0.90) ลึก 1.50 ม. ทางเดินกลาง 1.15 ม. เข้าทางประตู D11 จาก R10 = แก้จากดีไซน์ F2 / เสา B/6 หุ้มบล็อก + ฉาบ เป็นเสาเอ็นระหว่างห้องที่ 2 และ 3 แถวหลัง (ช่อง 0.44 ม.)',
                       f"2. รวมส้วมหญิง {P['SN']['fixture_count']['WC_women']} ชุด อ่างล้างมือ {P['SN']['fixture_count']['LAV_women']} ชุด (ต้องการ 18 / 6 ตามกฎกระทรวงฉบับที่ 39)", '3. ห้องเก็บของ Edge ย้ายไป R13 (x 14.81-16.81, y 108.50-112.50)',
                       '4. ผนัง W1 อิฐมวลเบา 7.5 ซม. กรุกระเบื้องถึงฝ้า / ฝ้า C2 +3.20 (ท่อน้ำ +3.30 ใต้ท้องคาน CM_K1 +3.46)', '5. ชั้นลอยเหนือห้องนี้ = ส่วนขยาย F4 (S-401)'], w=290)
    s.ref('S-401'); s.scale_bar(30, yy - 6, 50)
    s.north(140, yy - 22, ang=-90)
    return s

# ------------------------------------------------------------------ stairs
def a501(P):
    s = Sheet('A-501', 'บันไดวน SP1 SP2 และราวกันตก', 'A', '1:50')
    for i, st in enumerate([x for x in P['stairs'] if 'centre' in x]):
        cx, cy = 90 + i * 150, 215
        r = st['r'] * 20
        s.circle((cx, cy), r, 'MED'); s.circle((cx, cy), 0.083 * 20, 'MED')
        n = st['treads']; sweep = st['sweep']
        for k in range(n + 1):
            a = math.radians(90 + sweep * k / n)
            s.line((cx + 1.7 * math.cos(a), cy + 1.7 * math.sin(a)), (cx + r * math.cos(a), cy + r * math.sin(a)), 'THIN')
        z0 = P['levels'][st['from']]['z']; z1 = P['levels'][st['to']]['z']; rh = (z1 - z0) / n
        s.view_title(cx - 45, cy + r + 14, f"บันไดวน {st['id']} รัศมี {st['r']:.2f} ม.", '1:50', num=str(i + 1)); s.tag('stair', st['id'])
        rows = [['จาก / ถึง', f"{lv(z0)} → {lv(z1)}"], ['จำนวนลูกตั้ง', f'{n}'], ['ลูกตั้ง', f'{rh * 1000:.0f} มม.'], ['มุมกวาดรวม', f'{sweep}°'],
                ['ลูกนอนที่ 2/3 R', f"{2 / 3 * st['r'] * math.radians(sweep / n) * 1000:.0f} มม."], ['แกนกลาง', 'CHS165.2x7.1 (S-501)'], ['แขนลูกนอน', 'RHS150x50x2.3']]
        s.table(cx - 45, cy - r - 11, [('รายการ', 40, 'l'), ('ค่า', 50, 'l')], rows, h=2.0)
    s.ref('S-501')
    x0, y0 = 40, 26; k = 50.0
    s.view_title(x0, y0 + 64, 'ราวกันตก GR1 (ขอบชั้นลอย ลาน bouldering บันได)', '1:20', num='GR1')
    s.line((x0, y0), (x0 + 72, y0), 'THICK'); s.line((x0, y0 + 1.10 * k), (x0 + 72, y0 + 1.10 * k), 'MED')
    for xx in np.arange(x0 + 4, x0 + 62, 0.11 * k): s.line((xx, y0 + 0.1 * k), (xx, y0 + 1.05 * k), 'THIN')
    for xx in (x0 + 2, x0 + 2 + 1.2 * k): s.rect(xx - 1.25, y0, 2.5, 1.10 * k, 'MED')
    s.dim((x0 + 72, y0), (x0 + 72, y0 + 1.10 * k), 4.0, value=1.10)
    s.para(x0 + 90, y0 + 54, 'ราวบน CHS48.6x3.2 / เสา SHS50x50x3.2 @ ไม่เกิน 1.20 ม. เชื่อมปีกบนคาน / ซี่ RB16 @ 110 มม. (ช่องว่างไม่เกิน 100 มม.) / สูง 1.10 ม. จากผิวพื้น / ทาสีกันสนิม + สีทับหน้า (รายการคำนวณ MISC_HR MISC_HP MISC_HI)', 150, 2.0, kind='note')
    s.tag('guard', 'GR1')
    rows = [['GR1 ทั่วไป', 'SHS50x50x3.2 @ ≤ 1.20', 'เชื่อมรอบบนปีกบนคาน', 'MISC_HP (S-701)'], ['GR1-5 / GR1-F4', 'SHS75x75x3.2 เฉพาะแนวตง (≤ 2.29)', 'เชื่อมรอบบนปีก + แผ่นยึดปลายตง GR1-5J', 'S-401 S-601 GRB-1'],
            ['GR1-D (ลาน)', 'SHS50x50x3.2 @ ≤ 1.20 สูง 1.24 จากหลังคาน', 'เชื่อมรอบบนปีกบนคาน', 'S-402 GR1-D'], ['GR ทางลาด RP1', 'SHS50x50x3.2 @ ≤ 1.20', 'แผ่นฐาน PL8 + พุก M10 4 ตัว บนขอบ ค.ส.ล.', 'A-502']]
    s.table(130, 66, [('แบบ', 30, 'l'), ('เสา', 56, 'l'), ('ฐานเสา', 66, 'l'), ('อ้างอิง', 34, 'l')], rows, h=2.0, wrap=True)
    s.para(200, 118, 'หมายเหตุ SP2: ขอบลูกนอนห่างกรอบอลูมิเนียม WG3 และผิวผนังไม่น้อยกว่า 50 มม. (วัดจริงก่อนตัดแขนลูกนอน) / ช่องระหว่างขอบช่องเปิดพื้นชั้นลอยกับลูกนอนบนสุด ปิดด้วยแผ่นเหล็กลาย 4.5 มม. กว้าง 0.10 ม. เชื่อมขอบคาน / ระยะศีรษะใต้ขอบช่องเปิด ≥ 2.00 ม. (A-104)', 140)
    return s

def a502(P):
    s = Sheet('A-502', 'บันไดหน้าอาคาร ST1 ST2 และทางลาด RP1', 'A', '1:100')
    V = View(s, 40, 240, 100, w0=(98.6, 4.5), axes=('y', '-x'))
    for st in [x for x in P['stairs'] if x['id'] in ('ST2', 'RP1')]:
        if 'runs' in st: D.ramp(s, V, st)
        else:
            Pq = dict(P); Pq['stairs'] = [st]; D.stairs(s, V, Pq)
    for b in P['site']['planters']:
        if b[1] > 95: V.pline([(b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])], 'THIN', True)
    V.line((-4.0, 98.6), (-4.0, 117.6), 'MED'); V.line((-1.97, 98.6), (-1.97, 117.6), 'THICK')
    rp = [x for x in P['stairs'] if x['id'] == 'RP1'][0]
    bl = rp['runs'][1][1] + 1.50
    V.pline([(-6.59, rp['runs'][1][1]), (-5.09, rp['runs'][1][1]), (-5.09, bl), (-6.59, bl)], 'MED', True)       # bottom landing 1.50 x 1.50 at +0.20
    V.fill([(-4.98, 103.95), (-4.43, 103.95), (-4.43, 104.15), (-4.98, 104.15)], 0.2); V.pline([(-5.08, 103.85), (-4.33, 103.85), (-4.33, 104.25), (-5.08, 104.25)], 'MED', True)
    leader(s, V.P((-4.70, 104.05)), (V.P((-4.70, 104.05))[0] + 8, V.P((-4.70, 104.05))[1] - 21), 'เสาโครงหลัก A/6 หุ้ม ค.ส.ล. ถึง +0.85 (S-102)')
    _guard_band(V, (-6.59, 103.60), (-5.59, 103.60)); _guard_band(V, (-6.59, 103.60), (-6.59, rp['runs'][0][0] + 2.4))
    for xh in (-6.49, -5.19): V.line((xh, rp['runs'][0][0] - 0.3), (xh, rp['runs'][1][1] + 0.3), 'THIN')
    leader(s, V.P((-5.19, 112.5)), (V.P((-5.19, 112.5))[0] + 14, V.P((-5.19, 112.5))[1] - 6), 'ราวจับ 2 ข้าง (เส้นบาง)')
    leader(s, V.P((-6.59, 105.0)), (V.P((-6.59, 105.0))[0] + 12, V.P((-6.59, 105.0))[1] - 32), 'GR ราวกันตก 1.10 ซี่ RB16 (ต่างระดับ ≥ 0.60)')
    leader(s, V.P((-6.1, 103.60)), (V.P((-6.1, 103.60))[0] - 6, V.P((-6.1, 103.60))[1] + 5), 'ราวเหล็กสูง 0.90 + ขอบกันล้อ (ต่างระดับ 0.80)', ha='r')
    for y_a in (104.90, 116.90): V.fill([(-6.59, y_a), (-5.09, y_a), (-5.09, y_a + 0.30), (-6.59, y_a + 0.30)], 0.55)
    q = V.P((-4.55, 109.0)); s.text(q[0], q[1], 'กระบะต้นไม้ ขอบ +1.00', 2.0, ha='c', va='m', mask=True, kind='note')
    ys = [rp['top_landing'][1], rp['top_landing'][3], rp['runs'][0][1], rp['runs'][1][0], rp['runs'][1][1], bl]
    D.x_chain(s, V, bl + 0.4, [-6.59, -5.09, -4.00], off=6.0, chain='rpx')
    for a, b in zip(ys[:-1], ys[1:]): s.dim(V.P((-6.59, a)), V.P((-6.59, b)), 8.0, value=b - a, chain='rpy')
    s.dim(V.P((-6.59, ys[0])), V.P((-6.59, ys[-1])), 14.0, value=ys[-1] - ys[0], chain='rpy_total')
    D.level_mark(s, V.P((-5.4, 104.8)), '+1.00'); D.level_mark(s, V.P((-5.9, 111.0)), '+0.60'); D.level_mark(s, V.P((-5.9, 116.9)), '+0.20')
    q = V.P((-3.0, 101.0)); s.text(q[0], q[1], 'ลานหน้า +1.00', 2.0, ha='c', va='m', mask=True, kind='note')
    q = V.P((-1.97, 112.0)); s.text(q[0], q[1] - 1.0, 'แนวผนังกระจก G1', 2.0, ha='c', va='t', kind='note')
    s.view_title(40, 200, 'ผัง ST2 + RP1 (ST1 เหมือน ST2)', '1:100', num='1')
    # longitudinal profile of RP1, 1:50
    k = 20.0; X0, Z0 = 40.0, 150.0; ya = rp['top_landing'][1]
    px = lambda y: X0 + (y - ya) * k; pz = lambda z: Z0 + (z - 0.2) * k
    (r1a, r1b), (r2a, r2b) = rp['runs']
    prof = [(ya, 1.0), (r1a, 1.0), (r1b, 0.6), (r2a, 0.6), (r2b, 0.2), (r2b + 1.5, 0.2)]
    s.pline([(px(y), pz(z)) for y, z in prof], 'THICK')
    s.pline([(px(y), pz(z - 0.15)) for y, z in prof[:-1]] + [(px(r2b), pz(0.05))], 'MED')
    s.line((px(ya), pz(1.0)), (px(ya), pz(0.85)), 'MED')
    for hh in (0.80, 0.90):
        pts = [(ya + 0.3, 1.0 + hh), (r1a, 1.0 + hh), (r1b, 0.6 + hh), (r2a, 0.6 + hh), (r2b, 0.2 + hh), (r2b + 0.3, 0.2 + hh)]
        s.pline([(px(y), pz(z)) for y, z in pts], 'THIN')
    for y in (ya + 0.3, r1a, r1b, r2a, r2b):
        z = np.interp(y, [p[0] for p in prof], [p[1] for p in prof]); s.line((px(y), pz(z)), (px(y), pz(z + 0.9)), 'MED')
    for (a, b), z0, z1 in (((r1a, r1b), 1.0, 0.6), ((r2a, r2b), 0.6, 0.2)):
        q = (px((a + b) / 2) - 12, pz((z0 + z1) / 2) - 6.5); s.text(q[0], q[1], 'ลาด 1:12', 2.0, ha='c', va='t', kind='note')
    for y, z in ((ya + 0.4, 1.0), (r1b + 0.3, 0.6), (r2b + 0.2, 0.2)):
        D.level_mark(s, (px(y), pz(z) + 0.2), lv(z))
    s.dim((px(r2b), pz(0.2)), (px(r2b), pz(1.1)), -10.0, value=0.90, chain='hr1')
    s.dim((px(r2b), pz(0.2)), (px(r2b), pz(1.0)), -4.0, value=0.80, chain='hr2')
    leader(s, (px(r1a + 2.0), pz(0.9)), (px(r1a + 2.0) + 20, pz(0.9) - 14), 'พื้น ค.ส.ล. 0.15 ม. ผิวกันลื่น บนดินบดอัด 95 %')
    leader(s, (px(r2a + 2.0), pz(0.6 + 0.9 - 2.0 / 12 * 0.4)), (px(r2a + 2.0) + 6, pz(1.6) + 6), 'ราวจับสแตนเลส Ø 40 มม. สูง 0.80 / 0.90 ม.')
    s.view_title(40, 128, 'รูปตัดตามยาวทางลาด RP1', '1:50', num='2')
    s.ref('A-101')
    rows = [['ST1 / ST2', '5 ลูกตั้ง x 160 มม. (+0.20 → +1.00) ลูกนอน 0.32 ม. กว้าง 4.20 ม. ผิวทรายล้าง กันลื่น / จมูกบันไดแถบกันลื่นสีตัดกัน 50 มม. / ราวจับสแตนเลส Ø 40 สูง 0.90 ม. สองข้าง + ราวกลาง 1 แนว ยื่นเลยปลาย 0.30 ม. / แผ่นปุ่มเตือน 0.30 ม. เต็มความกว้าง ห่างขั้นบนและล่าง 0.30 ม.', 'L'],
            ['ราวกันตก RP1', 'ขอบชานพักบน (x -6.59 y 103.60-105.50) และด้านนอกช่วงบนที่ต่างระดับ ≥ 0.60 ม.: ราวเหล็กสูง 1.10 ม. ซี่ RB16 @ 110 มม. (GR1 A-501) รวมราวจับ 0.80/0.90 ด้านใน', 'L'],
            ['RP1', 'ลาด 1:12 สองช่วง 4.80 ม. ชานพักกลาง 1.50 ม. ชานพักบน 1.90 x 2.59 ม. ชานพักล่าง 1.50 x 1.50 ม. ที่ +0.20 พื้นเรียบไม่มีสิ่งกีดขวาง กว้าง 1.50 ม. สุทธิระหว่างราวจับ ≈ 1.30 ม. (≥ 0.90 ตามกฎกระทรวง 2548) (แก้จากดีไซน์ F6)', 'L'],
            ['ราวจับ RP1', 'ท่อสแตนเลส Ø 40 มม. สองข้าง สูง 0.80 และ 0.90 ม. ยื่นเลยปลาย 0.30 ม.', 'L'],
            ['พื้นผิวต่างสัมผัส RP1', 'แผ่นปุ่มเตือน กว้าง 0.30 ม. เต็มความกว้าง ห่างต้น/ปลายทางลาด 0.30 ม. บนชานพักบนและล่าง (กฎกระทรวงสิ่งอำนวยความสะดวก 2548)', 'L'],
            ['ขอบกันล้อ', 'ขอบ ค.ส.ล. สูง 0.10 ม. ด้านที่ไม่ติดผนัง', 'L']]
    yy = s.table(40, 108, [('รายการ', 26, 'l'), ('ข้อกำหนด', 230, 'l'), ('งบ', 12, 'c')], rows, h=2.0, wrap=True)
    s.para(40, yy - 4, 'อ้างอิง: กฎกระทรวงกำหนดสิ่งอำนวยความสะดวกในอาคารสำหรับผู้พิการ (2548) ทางลาดยาวเกิน 6.0 ม. ต้องมีชานพัก ราวจับสองข้าง', 290, 2.0, kind='note')
    return s

# ------------------------------------------------------------------ details
def leader(s, p, q, txt, ha='l'):
    s.line(p, q, 'THIN'); s.circle(p, 0.5, 'THIN', fillc='#000')
    s.text(q[0] + (1.0 if ha == 'l' else -1.0), q[1], txt, 2.0, ha=ha, va='m', kind='note')

def a601(P):
    s = Sheet('A-601', 'รายละเอียดเปลือกอาคาร', 'A', 'ไม่ตามสเกล')
    ox, oy = 50, 175
    s.view_title(30, 106, 'D1 ขอบหลังคา parapet + รางน้ำ', 'ไม่ตามสเกล', num='D1')
    s.line((ox, oy - 60), (ox, oy + 90), 'THICK'); s.line((ox + 2, oy - 60), (ox + 2, oy + 90), 'MED')
    s.pline([(ox + 6, oy + 10), (ox + 6, oy - 5), (ox + 36, oy - 5), (ox + 36, oy + 10)], 'THICK')
    s.line((ox + 36, oy + 12), (ox + 110, oy + 12 + 74 * math.tan(math.radians(5))), 'THICK')
    s.pline([(ox - 2, oy + 90), (ox + 6, oy + 90), (ox + 6, oy + 84)], 'MED')
    s.line((ox + 6, oy + 12), (ox + 6, oy + 90), 'MED')
    for i in range(5): s.rect(ox + 2, oy - 55 + i * 30, 4, 7.5, 'THIN')
    leader(s, (ox + 70, oy + 15.5), (ox + 115, oy + 40), 'แผ่นหลังคา 0.47 มม. + PU 25 มม.')
    leader(s, (ox + 21, oy - 5), (ox + 115, oy - 15), 'รางน้ำ 300 x 150 มม. เหล็กอาบสังกะสี 0.8 มม. ลาด 1:200')
    leader(s, (ox + 2, oy + 89), (ox + 115, oy + 80), 'ครอบหัวผนัง ZINCALUME 0.42 มม. ลาดเข้าใน')
    leader(s, (ox + 6, oy + 50), (ox + 115, oy + 60), 'parapet ด้านใน ZINCALUME 0.42 มม. บน girt')
    leader(s, (ox + 2, oy - 30), (ox + 115, oy - 35), 'ผนัง COLORBOND 0.47 มม. + PU 25 มม. บน girt C200')
    leader(s, (ox + 30, oy - 5), (ox + 115, oy - 50), 'ช่องน้ำล้นปลายราง + ท่อลง Ø 100 มม. (SN-103)')
    s.ref('SN-103')
    ox, oy = 250, 220
    s.view_title(240, 162, 'D2 ฐานผนังเปลือกอาคาร', 'ไม่ตามสเกล', num='D2')
    s.pline([(ox, oy - 40), (ox + 25, oy - 40), (ox + 25, oy - 10), (ox, oy - 10)], 'THICK', True)
    s.line((ox - 30, oy - 25), (ox, oy - 25), 'MED'); s.line((ox + 25, oy - 10), (ox + 80, oy - 10), 'THICK')
    s.line((ox + 3, oy - 8), (ox + 3, oy + 40), 'MED'); s.pline([(ox - 2, oy - 6), (ox + 3, oy - 8), (ox + 8, oy - 8)], 'MED')
    leader(s, (ox + 3, oy + 20), (ox + 40, oy + 30), 'ผนังเมทัลชีท 0.47 มม.')
    leader(s, (ox + 1, oy - 7), (ox + 40, oy + 12), 'base flashing + กันแมลง')
    leader(s, (ox + 12, oy - 25), (ox + 40, oy - 30), 'คานคอดินขอบ GB2 (S-103)')
    s.ref('S-103')
    ox, oy = 50, 50
    s.view_title(30, 38, 'D3 แผ่นโปร่งแสงต่อทับแผ่นหลังคา', 'ไม่ตามสเกล', num='D3')
    s.line((ox, oy), (ox + 120, oy + 10.5), 'THICK'); s.line((ox + 40, oy + 5.5), (ox + 80, oy + 9.0), 'MED')
    leader(s, (ox + 60, oy + 7.6), (ox + 125, oy + 25), 'skylight PC opal IR ทับ 1 ลอน + ซีลบิวทิล')
    leader(s, (ox + 20, oy + 1.8), (ox + 125, oy - 5), 'สกรูยึดยางรองทุกลอน ที่แป C150')
    ox, oy = 250, 60
    s.view_title(240, 38, 'D4 ฐานผนังกระจกหน้า G1', 'ไม่ตามสเกล', num='D4')
    s.line((ox - 20, oy), (ox + 40, oy), 'THICK'); s.rect(ox + 10, oy, 10, 6, 'MED'); s.line((ox + 15, oy + 6), (ox + 15, oy + 40), 'MED')
    leader(s, (ox + 15, oy + 25), (ox + 40, oy + 32), 'กระจกเทมเปอร์ 8 มม.')
    leader(s, (ox + 20, oy + 3), (ox + 40, oy + 14), 'กรอบอลูมิเนียม 4 นิ้ว + ซิลิโคน')
    leader(s, (ox - 10, oy), (ox + 40, oy - 8), 'พื้น +1.00 ลาดออก 1:100 ใต้ชายคา')
    return s

def rib_segs(P):
    return [(m['p0'], m['p1']) for m in P['members'] if m['sys'] == 'RIB' and m['sec'].startswith('RHS') and abs(m['p0'][1] - m['p1'][1]) > 0.2]

def rib_xz(P, y):
    """(x_outer, x_inner, z) of the two ribbon edge beams at y."""
    hits = []
    for a, b in rib_segs(P):
        y0, y1 = sorted((a[1], b[1]))
        if y0 - 1e-6 <= y <= y1 + 1e-6:
            f = (y - a[1]) / (b[1] - a[1]); hits.append((a[0] + f * (b[0] - a[0]), a[2] + f * (b[2] - a[2])))
    xs = sorted(hits); return xs[0][0], xs[-1][0], max(h[1] for h in hits)

RIB_T = dict(beam_h=0.150, beam_b=0.075, skin=0.012, frame=0.025)   # skin + furring on the steel
GL_FACE = -2.02                                                       # outer face of glass line G1 (x -1.97 inner, t 0.10)

def glass_heads(P):
    """WG1 head level along the front: 3.60 nominal, or 20 mm under the ribbon soffit where the ribbon crosses the glass line."""
    rows = []
    nom = P['levels']['ffl']['z'] + 2.60
    for y in [67.75, 74.65, 76.0, 78.0, 80.9, 81.55, 88.45, 97.45, 100.0, 103.62, 105.12, 108.0, 110.65, 117.25]:
        xo, xi, zi = rib_xz(P, y)
        soff = zi - RIB_T['beam_h'] / 2 - RIB_T['frame'] - RIB_T['skin']
        cross = xo - RIB_T['beam_b'] / 2 - RIB_T['frame'] < GL_FACE + 0.10 and xi + RIB_T['beam_b'] / 2 + RIB_T['frame'] > GL_FACE
        head = round(min(nom, soff - 0.02), 2) if cross else nom
        rows.append(dict(y=y, xi=round(xi, 2), xo=round(xo, 2), z=round(zi, 2), soffit=round(soff, 2), cross=cross, head=head))
    return rows

def a602(P):
    s = Sheet('A-602', 'รายละเอียดริบบิ้นหน้าอาคาร', 'A', '1:40')
    y = P['gy']['3']; ffl = P['levels']['ffl']['z']; site = P['levels']['site']['z']
    V = View(s, 46, 80, 40, w0=(-5.6, 0.0), axes=('x', 'z'))
    xo, xi, zr = rib_xz(P, y)
    bh, bb, sk, fr = RIB_T['beam_h'], RIB_T['beam_b'], RIB_T['skin'], RIB_T['frame']
    box = lambda x0, x1, z0, z1, lay='THICK': V.pline([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], lay, True)
    # ground, walkway, floor
    V.line((-5.6, y, site), (-4.0, y, site), 'MED'); box(-4.0, -1.97, ffl - 0.15, ffl, 'MED'); box(-1.97, -0.6, ffl - 0.15, ffl, 'MED')
    V.line((-4.0, y, site), (-4.0, y, ffl - 0.15), 'MED')
    # main column (grid A) + girts + facade above soffit
    cA = P['gx']['A'] + 0.13; box(cA - 0.275, cA + 0.275, site - 0.4, 5.6, 'MED')
    for zg in (3.7, 5.2): box(-4.96, -4.76, zg - 0.04, zg + 0.04, 'MED')
    V.line((-5.0, y, 3.55), (-5.0, y, 5.6), 'THICK'); V.line((-5.0, y, 4.20), (-1.97, y, 4.20), 'THICK')
    # bracket RIB_X, post RIB_P, edge beams RIB_E
    box(cA + 0.275, -1.29, zr - bh / 2, zr + bh / 2)
    xp = -1.85; box(xp - 0.0375, xp + 0.0375, ffl + 0.012, zr - bh / 2); box(xp - 0.0875, xp + 0.0875, ffl, ffl + 0.012)
    for xe in (xo, xi): box(xe - bb / 2, xe + bb / 2, zr - bh / 2, zr + bh / 2)
    # skin box C4
    z0s = zr - bh / 2 - fr - sk; z1s = zr + bh / 2 + fr + sk
    box(xo - bb / 2 - fr - sk, xi + bb / 2 + fr + sk, z0s, z1s, 'MED')
    # glass line G1
    hd = [r for r in glass_heads(P) if abs(r['y'] - y) < 0.01][0]['head']
    box(-2.02, -1.92, ffl, hd, 'MED'); V.line((-1.97, y, ffl), (-1.97, y, hd), 'THIN')
    box(-2.02, -1.92, hd + 0.02, 4.20, 'THIN')
    # labels
    pl = []
    def lab(p, txt, dx, dz):
        q = V.P(p); s.line(q, (q[0] + dx, q[1] + dz), 'THIN'); s.text(q[0] + dx + (1 if dx >= 0 else -1), q[1] + dz, txt, 2.0, ha='l' if dx >= 0 else 'r', va='m', mask=True, kind='note')
    lab((cA, y, 1.6), 'เสาหลัก BH550x200 กริด A (S-301)', 66, 0)
    lab((-4.86, y, 5.2), 'แป C200 + ผนังหน้า WE (A-601)', 40, 8)
    lab((-2.6, y, 4.20), 'ฝ้าชายคาทางเดิน +4.20', 30, 18)
    lab(((cA + 0.275 + xo) / 2, y, zr + bh / 2), 'แขนยื่น RIB_X RHS150x75x3.2', 32, 32)
    lab((xi, y, zr - bh / 2), 'คานขอบ RIB_E RHS150x75x3.2 (2 แนว)', 36, 12)
    lab((xi + bb / 2 + fr + sk, y, z0s), 'ผิว C4 ยิปซัมทนชื้น 12 มม. + โครงคร่าว', 16, -6)
    lab((xp, y, 2.9), 'เสา RIB_P SHS75x75x2.3 + PL12 175x175', 22, 0)
    lab((-1.97, y, 1.8), 'กระจก G1 เทมเปอร์ 8 มม. (A-701)', 30, 0)
    lab((-3.0, y, ffl), 'ทางเดินหน้า คสล. 150 มม. +1.00', 50, -14)
    # dims
    s.dim(V.P((xo, y, z1s)), V.P((xi, y, z1s)), 7.0, value=round(xi - xo, 2), chain='r1x', h=2.0)
    s.dim(V.P((cA, y, site - 0.4)), V.P((xp, y, site - 0.4)), -8.0, value=round(xp - cA, 2), chain='r1x2', h=2.0)
    for z0, z1, c in ((ffl, hd, 'r1z'), (ffl, zr, 'r1z2')):
        if z1 - z0 > 0.005: s.dim(V.P((-2.6, y, z0)), V.P((-2.6, y, z1)), -4.0 if c == 'r1z' else 4.0, value=round(z1 - z0, 2), chain=c, h=2.0)
    elev_levels(s, V, 158, ['site', 'ffl'], P=P)
    s.view_title(30, 36, f'R1 รูปตัดริบบิ้นที่กริด 3 (y {y:.2f})', '1:40', num='R1')
    rows = [[f"{r['y']:.2f}", f"{r['xo']:.2f} / {r['xi']:.2f}", D.fmt_lv(r['z']), D.fmt_lv(r['soffit']), 'ตัด' if r['cross'] else '-', D.fmt_lv(r['head'])] for r in glass_heads(P)]
    s.table(222, 276, [('y (ม.)', 16, 'c'), ('x ขอบนอก/ใน', 26, 'c'), ('ศก.คาน', 16, 'c'), ('ท้องริบบิ้น', 18, 'c'), ('แนวกระจก', 16, 'c'), ('หัวกระจก G1', 20, 'c')], rows, h=2.0)
    rows2 = [['คานขอบ', 'RHS150x75x3.2 ช่วง 6.9 ม. (ช่อง 9.0 ม. มีเสากลาง)', 'RIB_E 0.842'], ['แขนยื่น', 'RHS150x75x3.2 จากเสาหลักกริด A', 'RIB_X 0.846'],
            ['เสา', 'SHS75x75x2.3 สูงสุด 4.3 ม. ฐาน PL12 175x175', 'RIB_P 0.717'], ['ผิว', 'ยิปซัมทนชื้น 12 มม. บนโครงคร่าว ทาสี (C4)', '-'],
            ['ปลายนอกอาคาร', 'ไฟเบอร์ซีเมนต์บอร์ด ยื่น 1.65 ม. (y 66.10) / 1.85 ม. (y 119.10)', '-'], ['ดวงโคม', 'ดาวน์ไลท์ DLX ใต้ริบบิ้น (E-201)', '-']]
    s.table(222, 176, [('ส่วน', 22, 'l'), ('ข้อกำหนด', 68, 'l'), ('UR', 22, 'c')], rows2, h=2.0, wrap=True)
    notes(s, 222, 112, ['หมายเหตุ', '1. ระดับคานริบบิ้นไล่ +3.31 ถึง +4.11 ตามโมเดล ดูตารางระดับด้านบน', '2. ช่วงที่ริบบิ้นตัดแนวกระจก G1 หัวกระจกอยู่ใต้ท้องริบบิ้น 20 มม. กรอบบนอลูมิเนียมลาดตามท้องริบบิ้น ซีลกันน้ำ (แก้จากดีไซน์ F7 ดู G-002 ข้อ 4)',
                         '3. เหนือหัวกระจกถึงฝ้าชายคา +4.20 ปิดด้วยแผ่นอลูมิเนียมคอมโพสิต', '4. มิติเป็นเมตร ระดับอ้างอิงถนน ±0.00'], w=112)
    s.ref('E-201'); s.ref('S-301'); s.ref('A-601'); s.ref('A-701')
    return s

# ------------------------------------------------------------------ schedules
def a701(P):
    s = Sheet('A-701', 'ตารางประตู หน้าต่าง และกระจก', 'A', '-')
    DT = P['door_types']
    gx, gy = P['gx'], P['gy']
    def ref(v, G):
        k, g = min(G.items(), key=lambda kv: abs(kv[1] - v)); d = v - g
        return k if abs(d) < 0.0005 else f"{k} {'+' if d > 0 else '-'}" + f"{abs(d):.3f}".rstrip('0').rstrip('.')
    ops = sorted(P['openings'], key=lambda o: o['tag'])
    rows = [[o['tag'], DT[o['type']]['name'], f"{o['w']:.2f} x {o['h']:.2f}", o['room'], 'คู่' if o['hinge'] == 'pair' else ('เลื่อน' if o['hinge'] == 'slide' else 'เดี่ยว'), DT[o['type']]['boq'], o['owner']] for o in ops]
    wrows = [[w['id'], w['type'], f"{ref(w['a'][0], gx)} / {ref(w['a'][1], gy)}", f"{ref(w['b'][0], gx)} / {ref(w['b'][1], gy)}"] for w in P['walls']]
    drows = [[o['tag'], o['wall'], f"{ref(o['at'][0], gx)} / {ref(o['at'][1], gy)}", {'pair': 'คู่', 'slide': 'เลื่อน', 'left': 'ซ้าย', 'right': 'ขวา'}.get(o['hinge'], o['hinge'])] for o in ops]
    s.text(222, 275, 'ตารางวางผังประตู (ศูนย์ช่องเปิด, ม. จากกริด A/B และ 1-8)', 2.2, bold=True, kind='title')
    yw = s.table(222, 272, [('รหัส', 14, 'c'), ('ผนัง', 18, 'c'), ('กริด x / y', 58, 'c'), ('บานพับ', 18, 'c')], drows, h=2.0)
    s.text(222, yw - 5, 'ตารางวางผังผนัง (แนวศูนย์ผนัง จุดเริ่ม / จุดปลาย)', 2.2, bold=True, kind='title')
    s.table(222, yw - 8, [('ผนัง', 14, 'c'), ('ชนิด', 10, 'c'), ('เริ่ม กริด x / y', 42, 'c'), ('ปลาย กริด x / y', 42, 'c')], wrows, h=2.0)
    yy = s.table(26, 272, [('รหัส', 14, 'c'), ('ชนิด', 50, 'l'), ('กว้าง x สูง (ม.)', 28, 'c'), ('ห้อง / ตำแหน่ง', 50, 'l'), ('บาน', 12, 'c'), ('BOQ', 20, 'c'), ('งบ', 10, 'c')], rows, h=2.0)
    s.notes['schedule'] = {'door': [o['tag'] for o in P['openings']], 'glazing': [g['tag'] for g in P['glazing']]}
    yy = s.table(26, yy - 10, [('ชนิด', 14, 'c'), ('รายละเอียด', 170, 'l')], [[k, v['spec']] for k, v in DT.items()], h=2.0, wrap=True)
    rows = [[g['tag'], g['desc'], f"{g['area']:.1f}", g['boq'], g['owner']] for g in P['glazing']]
    yy = s.table(26, yy - 10, [('รหัส', 14, 'c'), ('รายการกระจก', 134, 'l'), ('ตร.ม.', 16, 'c'), ('BOQ', 14, 'c'), ('งบ', 10, 'c')], rows, h=2.0, wrap=True)
    s.para(26, yy - 6, 'หมายเหตุ: ประตูทางออก D01 D02 เปิดออกตามทางหนีไฟ ติดป้ายทางออก (E-401) / ประตูห้องส้วม HPL 0.60 ม. อยู่ในชุดผนังกั้น (BOQ 13.08-13.09) / กระจกทุกบานเทมเปอร์ ติดแถบสติกเกอร์ที่ระดับสายตา', 190, 2.0, kind='note')
    s.ref('E-401')
    return s

def a702(P):
    s = Sheet('A-702', 'ตารางวัสดุตกแต่งห้อง', 'A', '-')
    FT = P['finish_types']
    rows = []
    for r in P['rooms']:
        f, w, c = r['fin']
        h = f"{r['h']:.2f}" if isinstance(r['h'], (int, float)) else r['h']
        if c == 'C0': h = f"ไม่มีฝ้า (ผนัง {r['h']:.2f})" if isinstance(r['h'], (int, float)) else 'ไม่มีฝ้า (ใต้หลังคา)'
        zf = P['levels'][r['level']]['z'] - (0.02 if f == 'F2' else 0.0)
        rows.append([r['id'], r['name'], f"{proj.poly_area(r['poly']):.1f}", lv(zf), f, w, c, h, r['owner']])
    s.table(26, 272, [('ห้อง', 12, 'c'), ('ชื่อห้อง', 52, 'l'), ('ตร.ม.', 14, 'c'), ('ระดับพื้น', 16, 'c'), ('พื้น', 12, 'c'), ('ผนัง', 12, 'c'), ('ฝ้า', 12, 'c'), ('สูงฝ้า (ม.)', 30, 'c'), ('งบ', 10, 'c')], rows, h=2.0)
    s.notes['schedule'] = {'room': [r['id'] for r in P['rooms']], 'ceiling': [k for k in FT if k.startswith('C')]}
    rows = [[k, v['name'], v['boq'], v.get('owner', 'L')] for k, v in FT.items()]
    s.table(194, 272, [('รหัส', 12, 'c'), ('วัสดุ', 104, 'l'), ('BOQ', 24, 'c'), ('งบ', 10, 'c')], rows, h=2.0, wrap=True)
    return s

def plan():
    return [('A-101', 'ผังพื้นชั้นล่าง', a101), ('A-102', 'ผังชั้นลอย และลาน bouldering', a102), ('A-103', 'ผังหลังคา', a103),
            ('A-104', 'ผังฝ้าเพดาน', a104), ('A-201', 'รูปด้าน E1 (หน้า) และ E2 (หลัง)', a201), ('A-202', 'รูปด้าน E3 (ทิศใต้) และ E4 (ทิศเหนือ)', a202),
            ('A-301', 'รูปตัด 1-1 (ตัดขวางโซนผา)', a301), ('A-302', 'รูปตัด 2-2 (ตัดขวางโซน Edge)', a302), ('A-303', 'รูปตัด 3-3 (ตัดตามยาว)', a303),
            ('A-401', 'ห้องน้ำชาย ผู้พิการ ห้องบริการ (ขยาย)', a401), ('A-402', 'ห้องน้ำหญิง และห้องส้วมหญิงส่วนต่อ (ขยาย)', a402),
            ('A-501', 'บันไดวน SP1 SP2 และราวกันตก', a501), ('A-502', 'บันไดหน้าอาคาร ST1 ST2 และทางลาด RP1', a502),
            ('A-601', 'รายละเอียดเปลือกอาคาร', a601), ('A-602', 'รายละเอียดริบบิ้นหน้าอาคาร', a602),
            ('A-701', 'ตารางประตู หน้าต่าง และกระจก', a701), ('A-702', 'ตารางวัสดุตกแต่งห้อง', a702)]
