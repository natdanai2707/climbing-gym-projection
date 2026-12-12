"""Electrical sheets E-xxx. All numbers from calc/E_calc.json (calc_e.py)."""
import sys; sys.dont_write_bytecode = True
import math, collections
import numpy as np
import proj, draw_common as D
from sheetlib import Sheet, View, text_size
from sheets_a import notes, leader
from sheets_s import place

def code(c): return f"{c['db'].replace('DB-', '')}{c['no']}"

def ckt_of(P, i): return P['E']['circuits'][i - 1]

# ------------------------------------------------------------------ symbols
def sym(s, q, t, r=1.4, d=None):
    x, y = q
    if t == 'HB': s.circle(q, r + 0.4, 'MED'); s.line((x - r, y - r), (x + r, y + r), 'THIN'); s.line((x - r, y + r), (x + r, y - r), 'THIN')
    elif t == 'PD': s.circle(q, r + 0.2, 'MED'); s.circle(q, 0.5, 'THIN', fillc='#000')
    elif t == 'DL': s.circle(q, r * 0.75, 'MED')
    elif t == 'SF': s.rect(x - r * 1.1, y - r * 0.55, 2.2 * r, 1.1 * r, 'MED'); s.line((x - r * 1.1, y), (x + r * 1.1, y), 'THIN')
    elif t == 'SW': s.circle(q, 0.6, 'MED', fillc='#000'); s.line((x, y), (x + 1.2, y + 1.2), 'MED')
    elif t == 'FL': s.rect(x - r, y - r * 0.6, 2 * r, 1.2 * r, 'MED'); s.fill([(x - r, y - r * 0.6), (x + r, y - r * 0.6), (x, y + r * 0.6)], 0.0)
    elif t == 'DLX': s.rect(x - r * 0.85, y - r * 0.85, 1.7 * r, 1.7 * r, 'MED'); s.circle(q, r * 0.6, 'THIN')
    elif t in ('RP', 'TR'): s.rect(x - r, y - 0.6, 2 * r, 1.2, 'MED')
    elif t == 'EM': s.rect(x - 1.6, y - 0.8, 3.2, 1.6, 'MED'); s.fill([(x - 1.6, y - 0.8), (x, y - 0.8), (x, y + 0.8), (x - 1.6, y + 0.8)], 0.0)
    elif t == 'EMH': s.circle(q, 2.4, 'THIN'); sym(s, q, 'EM')
    elif t == 'BH': s.rect(x - 1.6, y - 0.9, 3.2, 1.8, 'MED'); s.circle(q, 0.55, 'THIN')                                   # R16-E1 IP65 bulkhead (normal)
    elif t == 'EMB': sym(s, q, 'BH'); s.fill([(x - 1.6, y - 0.9), (x - 0.55, y - 0.9), (x - 0.55, y + 0.9), (x - 1.6, y + 0.9)], 0.0)     # + battery (maintained EM)
    elif t == 'DLE': sym(s, q, 'DLX'); s.fill([(x - r * 0.85, y - r * 0.85), (x + r * 0.85, y - r * 0.85), (x - r * 0.85, y + r * 0.85)], 0.0)   # DLX + battery pack
    elif t == 'PCS': s.circle(q, 1.1, 'MED'); s.fill([(x - 1.1, y), (x + 1.1, y), (x + 0.78, y + 0.78), (x, y + 1.1), (x - 0.78, y + 0.78)], 0.0)  # photocell head
    elif t == 'EMP': s.line((x, y + 0.8), (x, y + 2.4), 'MED'); s.circle((x, y + 2.4), 0.45, 'THIN', fillc='#000'); sym(s, q, 'EM')
    elif t == 'EX':
        s.rect(x - 2.0, y - 1.0, 4.0, 2.0, 'MED'); u = np.array(d if d is not None else (-1.0, 0.0), float); u = u / max(np.linalg.norm(u), 1e-9); v = np.array([-u[1], u[0]])
        if abs(u[0]) < 0.5: u, v = u * 0.6, v                      # vertical arrow: shorter inside the box
        tip = np.array([x, y]) + u * 1.4; base = np.array([x, y]) - u * 0.2
        s.fill([tuple(tip), tuple(base + v * 0.6), tuple(base - v * 0.6)], 0.0); s.line(tuple(base), tuple(np.array([x, y]) - u * 1.5), 'MED')
    elif t == 'FE': s.fill([(x, y + 1.8), (x - 1.5, y - 1.0), (x + 1.5, y - 1.0)], 0.0)
    elif t == 'OUT': s.circle(q, 1.1, 'MED'); s.line((x - 1.1, y), (x + 1.1, y), 'THIN')
    elif t == 'FB': s.rect(x - 1.6, y - 1.6, 3.2, 3.2, 'MED'); sym(s, q, 'OUT')                                       # R27-E3 poke-through floor box
    elif t == 'AC': s.rect(x - 1.8, y - 1.8, 3.6, 3.6, 'MED'); s.line((x - 1.8, y - 1.8), (x + 1.8, y + 1.8), 'THIN'); s.line((x - 1.8, y + 1.8), (x + 1.8, y - 1.8), 'THIN')
    elif t == 'DB': s.rect(x - 2.4, y - 1.2, 4.8, 2.4, 'MED'); s.fill([(x - 2.4, y - 1.2), (x + 2.4, y - 1.2), (x + 2.4, y + 1.2)], 0.0)
    elif t == 'EF': s.rect(x - 1.3, y - 1.3, 2.6, 2.6, 'MED'); s.circle(q, 0.9, 'THIN'); s.line((x - 0.9, y), (x + 0.9, y), 'THIN')
    elif t == 'CF': s.circle(q, 1.5, 'MED'); [s.line((x, y), (x + 1.3 * math.cos(a_), y + 1.3 * math.sin(a_)), 'MED') for a_ in (0.5, 2.6, 4.7)]
    elif t == 'RG': s.rect(x - 1.2, y - 0.7, 2.4, 1.4, 'MED'); s.line((x - 1.2, y - 0.7), (x + 1.2, y + 0.7), 'THIN')
    elif t == 'CB': s.rect(x - 0.9, y - 0.9, 1.8, 1.8, 'MED'); s.circle(q, 0.45, 'THIN', fillc='#000')
    elif t == 'CL': s.circle(q, 1.1, 'MED'); s.fill([(x - 1.1, y), (x + 1.1, y), (x, y + 1.1)], 0.0)
    elif t == 'CR': s.rect(x - 1.3, y - 0.8, 2.6, 1.6, 'MED'); s.circle(q, 0.45, 'THIN', fillc='#000')
    elif t == 'CU': s.rect(x - 1.3, y - 0.8, 2.6, 1.6, 'MED'); s.line((x - 1.3, y - 0.8), (x + 1.3, y + 0.8), 'THIN'); s.line((x - 1.3, y + 0.8), (x + 1.3, y - 0.8), 'THIN')
    elif t == 'AP': s.rect(x - 1.8, y - 1.1, 3.6, 2.2, 'MED'); s.fill([(x - 1.8, y + 1.1), (x + 1.8, y + 1.1), (x, y - 0.3)], 0.0)
    elif t == 'LW': s.line((x - 2.5, y), (x + 2.5, y), 'WIRE')
    elif t == 'LS': s.line((x - 2.5, y), (x + 2.5, y), 'VENT')
    elif t == 'LR': s.line((x - 2.5, y), (x + 2.5, y), 'HIDDEN')
    elif t == 'GR': s.circle(q, 1.4, 'MED'); s.line((x, y - 1.4), (x, y - 3.0), 'MED'); [s.line((x - w, y - 3.0 - i * 0.6), (x + w, y - 3.0 - i * 0.6), 'MED') for i, w in enumerate((1.4, 0.9, 0.4))]

LEG = [('HB', 'โคม high bay LED 200W'), ('PD', 'โคมแขวน LED 60W'), ('SF', 'โคมติดลอยแนบท้องพื้นลาน 70W IK10 (ไม่แขวน)'), ('FL', 'โคมสาดผนัง LED 150W IK10 ส่องผนัง CW1 (ติดผนัง)'), ('SW', 'สวิตช์ไฟ +1.20 ข้างประตู (ด้านมือจับ)'), ('DL', 'ดาวน์ไลท์ LED 18W'), ('DLX', 'ดาวน์ไลท์ LED 15W IP65 ภายนอก (กรอบเหลี่ยม)'), ('RP', 'โคมแขวนเคาน์เตอร์ (งานบริษัทยิม)'),
       ('BH', 'bulkhead IP65 20W เสาแนว A บันได/ทางลาด (L1)'), ('PCS', 'หัว photocell PC-S ของ L1 (หันทิศเหนือ)'),
       ('EM', 'ไฟฉุกเฉินติดผนัง/เสา 2 x 3W low-profile 2 ชม.'), ('EMB', 'BH + แบตเตอรี่ 2 ชม. (maintained) ภายนอก'), ('DLE', 'DLX + ชุดแบตเตอรี่ฉุกเฉิน 2 ชม.'), ('EMH', 'ไฟฉุกเฉินแขวนสูงข้าง high bay 3,000 lm 2 ชม.'), ('EMP', 'ไฟฉุกเฉินแขวนก้านจากแป 1,000 lm 2 ชม.'), ('EX', 'ป้ายทางออก LED แบตเตอรี่ 2 ชม.'), ('FE', 'ถังดับเพลิง ABC 4 กก.'), ('LR', 'เส้นกึ่งกลางทางหนีไฟ จุดตรวจความส่องสว่าง'), ('OUT', 'เต้ารับคู่ มีสายดิน 16A +0.30 (ห้องน้ำ +1.20)'), ('FB', 'กล่องเต้ารับพื้น poke-through ทนไฟ ฝาเรียบพื้น (R21)'),
       ('AC', 'จุดต่อแอร์ + isolator (งานเครื่อง: ผู้เช่า)'), ('DB', 'ตู้ไฟย่อย DB'), ('GR', 'หลักดิน'),
       ('EF', 'พัดลมระบายอากาศห้องน้ำ (ผนัง B / R07 ฝ้า) L20'), ('CF', 'พัดลมเพดาน Edge E4'), ('RG', 'ตัวปรับรอบพัดลม +1.20'),
       ('CB', 'สายดึง/ปุ่มเรียกฉุกเฉิน ห้องน้ำผู้พิการ (+ ปุ่มยกเลิก)'), ('CL', 'ไฟกะพริบ + เสียงเตือน เหนือประตู D05'), ('CR', 'ไฟเตือนซ้ำ ที่เคาน์เตอร์ R03'),
       ('CU', 'ชุดควบคุมเรียกฉุกเฉิน 24 V DC + แบตเตอรี่'), ('AP', 'แผงเตือน AP-1 บ่อสูบ / blower (แบตเตอรี่)'),
       ('LW', 'สายกำลังภายนอก strut ผนัง B / IMC ฝังดิน -0.50'), ('LS', 'สาย 24 V / สายสัญญาณ (ท่อแยก)')]

def legend(s, x, y, keys=None, title=True, dy=5.0):
    if title: s.text(x, y, 'สัญลักษณ์', 2.2, bold=True, kind='legend')
    yy = y - 5.0
    for k, t in LEG:
        if keys and k not in keys: continue
        sym(s, (x + 3, yy + 0.7), k); s.text(x + 8, yy, t, 2.0, kind='legend'); yy -= dy
    return yy

E_LAB = {'R03': (-0.33, 89.95)}       # R25-E2: R03 code between the DL rows x -1.15 / 0.48 and columns y 89.20 / 90.71 (A lab point sat on the DL at (0.48, 89.20))

def base(s, V, P, level='ffl', occupy=(), outside=()):
    """Arch background + room codes; returns occupied boxes (room codes, spiral stairs) for label placement."""
    D.plan_base(s, V, level, P, doors_tags=False, rooms=False, grid=True)
    placed = []
    for p in occupy: q = V.P(tuple(p)); placed.append((q[0] - 2.2, q[1] - 2.2, q[0] + 2.2, q[1] + 2.2))
    for st in P['stairs']:
        if 'centre' in st:
            q = V.P(tuple(st['centre'])); r = V.m(st['r']); placed.append((q[0] - r, q[1] - r, q[0] + r, q[1] + r))
    for r in P['rooms']:
        if r['level'] != level: continue
        c = E_LAB.get(r['id']) or (tuple(r['lab']) if 'lab' in r else proj.centroid(r['poly']))
        if (proj.poly_area(r['poly']) < 4.0 or r['id'] in outside) and level == 'ffl':          # small service rooms at 1:200: label outside the building with a leader
            yb = {'R05': 86.6, 'R06': 85.0, 'R07': 83.4}.get(r['id'], 86.0); qa = V.P(c); qt = V.P((-7.6, yb))
            s.text(qt[0], qt[1], r['id'], 2.0, ha='c', va='m', bold=True, mask=True, kind='room'); s.line((qt[0], qt[1] + 1.2), qa, 'XTHIN'); s.tag('room', r['id'])
            placed.append((qt[0] - 3, qt[1] - 1.5, qt[0] + 3, qt[1] + 1.5))
            a_ = (qt[0], qt[1] + 1.2); L_ = math.dist(a_, qa); n_ = max(1, int((L_ - 4.0) / 1.0))     # R27-E1: the leader itself is an obstacle for later tags (stops 4 mm short of the room)
            for i_ in range(n_ + 1):
                t_ = i_ * 1.0 / L_; px_, py_ = a_[0] + (qa[0] - a_[0]) * t_, a_[1] + (qa[1] - a_[1]) * t_; placed.append((px_ - 0.6, py_ - 0.6, px_ + 0.6, py_ + 0.6))
            continue
        place(s, V.P(c), r['id'], 2.0, placed, [(0, 0), (0, 4), (0, -4), (6, 0), (-6, 0)], bold=True, kind='room'); s.tag('room', r['id'])
    return placed

SMALL = ('R05', 'R06', 'R07', 'R08')

def tag_in_room(s, V, P, rid, q, txt, placed):
    """Tag inside a small room: first free spot (0.5 mm paper grid) fully inside the room outline (0.3 mm off the wall line), nearest the item;
    leader to the item when the tag is not next to it."""
    from shapely.geometry import Polygon as _PG, box as _BX
    pg = _PG([V.P(tuple(p_)) for p_ in proj.room(P, rid)['poly']]); inner = pg.buffer(-0.3); x0, y0, x1, y1 = pg.bounds
    w = text_size(txt, 2.0)[0]
    cand = sorted(((x0 + i * 0.5, y0 + j * 0.5) for i in range(int((x1 - x0) / 0.5) + 1) for j in range(int((y1 - y0) / 0.5) + 1)),
                  key=lambda c: math.hypot(c[0] - q[0], c[1] - q[1]))
    for c in cand:
        box = (c[0] - w / 2 - 0.4, c[1] - 1.6, c[0] + w / 2 + 0.4, c[1] + 1.8)
        if not inner.contains(_BX(*box)): continue
        if any(not (box[2] < b[0] + 0.8 or box[0] > b[2] - 0.8 or box[3] < b[1] + 0.8 or box[1] > b[3] - 0.8) for b in placed): continue      # reserved symbol boxes are 0.8 mm larger than the ink
        placed.append(box); s.text(c[0], c[1], txt, 2.0, ha='c', va='m', mask=True, kind='tag')
        if math.hypot(c[0] - q[0], c[1] - q[1]) > 3.5:
            from shapely.geometry import LineString as _LS
            e = _LS([c, q]).intersection(_BX(*box).exterior)
            e = (e.x, e.y) if e.geom_type == 'Point' else c
            s.line(e, q, 'XTHIN')
        return True
    return False

def ckt_labels(s, V, P, items, placed, inroom=()):
    """One circuit code per (circuit, room) cluster at its first item. Rooms in SMALL + inroom: the tag is kept fully inside the room it serves
    (R15-E4: L4 R04 / L10 R10 units either side of one wall)."""
    seen = set()
    for it in items:
        k = (it['ckt'], it.get('room'))
        if k in seen: continue
        seen.add(k); c = ckt_of(P, it['ckt']); q = V.P(tuple(it['at']))
        rm_ = (it.get('room') or '').split(':')[0]
        if (rm_ in SMALL or rm_ in inroom) and tag_in_room(s, V, P, rm_, q, code(c), placed): s.tag('circuit', code(c)); continue
        place(s, q, code(c), 2.0, placed, [(0, 3.6), (0, -3.6), (4.5, 0), (-4.5, 0), (4, 4), (-4, 4), (4, -4), (-4, -4), (0, 7), (0, -7), (8, 0), (-8, 0), (7, 6), (-7, 6), (7, -6), (-7, -6), (0, 10), (0, -10), (10, 4), (-10, 4), (10, -4), (-10, -4), (12, 0), (-12, 0), (-12, 4), (-12, -4), (0, 13), (0, -13), (14, 0), (-14, 0)], kind='tag')
        s.tag('circuit', code(c))

def plan_sheet(no, title, scale='1:200'):
    s = Sheet(no, title, 'E', scale)
    V = D.plan_view(s, 200, oy=256, x_top=-7.6)
    return s, V

def fb_note(P, full=False):
    """R27-E3: R21 wall outlets + poke-through floor boxes. full=False: one-line pointer for E-001 ข้อ 3; full=True: the E-402 note lines."""
    E = P['E']; c = next(c for c in E['circuits'] if c.get('mz')); m = c['mz']; fb = [o for o in E['outlets'] if o.get('mount') == 'floor']
    if not full:
        return f"R21: ผนัง B {m['n_wall']} + FB {m['n_fb']} (E-402)"
    return ['เต้ารับชั้นลอย R21 (' + code(c) + ')',
            f"1. ขอบ R21 ทุกด้าน = ราวกันตก GR1 / ผนังทึบเหนือ +4.20 มีเฉพาะผนัง B: เต้ารับผนัง {m['n_wall']} จุด {m['zw']:+.2f} (+0.30 จากพื้น) ห่างผิวผนัง ≤ 0.30 พ้นปีกเสา C008 C010",
            f"2. สายผนัง B: EMT ½\" R05 → R01 +4.10 → ขึ้น x {m['riser_x']:.2f} ถึง +{m['zh']:.2f} ข้ามขอบกริด 4 → ลงผนัง B ที่ y {m['drop'][1]:.2f} ยึด girt → ติดผิวผนัง {m['zw']:+.2f}",
            f"3. FB {m['n_fb']} จุด: กล่องพื้น poke-through ทนไฟ ≥ 1 ชม. แกนเจาะ Ø 100 ผ่านคอนกรีต 100 มม. บน metal deck ในท้องลอน กลางช่องตง ห่างปีกเหล็ก ≥ {min(o['steel_clr'] for o in fb):.2f} ขอบพื้น ≥ {min(o['edge'] for o in fb):.2f} ม. "
            f"ฝาโลหะเรียบพื้น เต้ารับคู่ 16 A + G / สายใต้พื้นในฝ้าทางเดิน R04 +{m['zv']:.2f} (ไม่ผ่านฝ้าห้องน้ำ) / ช่องเจาะ Ø100 + เหล็กเสริม 2-DB10 ตาม S-401 รูป 3 (S_calc 3a) ",
            f"4. ท่อ EMT ½\" วงจรนี้ ≈ {m['L_emt']:.0f} ม. (ผนัง {m['L_w']:.0f} + FB {m['L_fb']:.0f}) / ยาวคำนวณ VD {c['L']:.0f} ม. {c['vd']:.2f} %"]

# ------------------------------------------------------------------ E-001
def e001(P):
    s = Sheet('E-001', 'หมายเหตุทั่วไป สัญลักษณ์ งานไฟฟ้า', 'E', '-')
    E = P['E']; sv = E['service']; el = P['electrical']
    yy = notes(s, 26, 272, ['1. มาตรฐาน', 'มาตรฐานการติดตั้งทางไฟฟ้าสำหรับประเทศไทย วสท. 2001-64 (2564) / ข้อกำหนดการไฟฟ้าส่วนภูมิภาค (กฟภ.) / กฎกระทรวงฉบับที่ 39 (2537) ระบบไฟฉุกเฉิน ป้ายทางออก ถังดับเพลิง / มอก. ของอุปกรณ์ทุกชิ้น'], w=166)
    yy = notes(s, 26, yy - 4, ['2. ระบบไฟฟ้า', f"{el['supply']['system']} จาก {el['supply']['utility']} / {sv['meter']} / โหลดออกแบบ {sv['demand_kw']} kW {sv['kva']} kVA กระแส {sv['I']} A / เมนเบรกเกอร์ {sv['main_brk']} AT {sv['kA']} kA",
        f"{sv['transformer']}", f"แรงดันตกรวมสูงสุด {E['vd_total']} % (เกณฑ์ ป้อน {el['vd_limit_pct']['feeder']} % ย่อย {el['vd_limit_pct']['branch']} % รวม {el['vd_limit_pct']['total']} %)"], w=166)
    yy = notes(s, 26, yy - 4, ['3. สายไฟและท่อ', 'สายป้อน NYY / สายวงจรย่อย THW-A ไม่ได้ใช้: ใช้ IEC 01 (THW) ในท่อ EMT ภายในอาคาร ท่อ IMC ฝังดิน / สายดินเขียวแถบเหลือง ทุกวงจร',
        'วงจรแสงสว่าง 2.5 ตร.มม. เต้ารับ 4 ตร.มม. ขั้นต่ำ เว้นระบุ / ท่อเดินลอยยึดโครงเหล็กด้วย beam clamp ห้ามเชื่อมหรือเจาะชิ้นส่วนหลัก',
        'เต้ารับในห้องน้ำ / ภายนอก วงจรเต้ารับทั้งหมด วงจรแสงสว่างห้องน้ำ/ห้องอาบน้ำ (R07 R09 R10 R11) พัดลมระบายอากาศห้องน้ำ และจุดจ่ายไฟอุปกรณ์ผู้เช่า (flap gate / CCTV) ใช้ RCBO 30 mA Type A (แอร์ inverter / ปั๊มแรงดันคงที่ Type B) / ' + fb_note(P),
        'สายป้อน MDB → DB ทุกเส้น: ท่อ EMT เดินลอยยึดโครงเหล็กใต้ชั้นลอย / ใต้จันทัน ขนาดท่อตาม E-101 (ไม่ใช้รางเคเบิล) / ภายนอกและฝังดิน IMC / อุปกรณ์ภายนอกทั้งหมด (isolator แอร์ ตู้ PC-1 กล่องควบคุมปั๊ม) IP65'], w=166)
    yy = notes(s, 26, yy - 4, ['3a. การควบคุมแสงสว่าง', 'CT = high bay / โคมใต้ลาน / โถง R03 ทางเดิน R04: คอนแทคเตอร์ 25 A AC-1 + time switch 24 ชม. + สวิตช์เลือก 3 ตำแหน่ง auto-off-manual ในตู้ DB (M ข้าม time switch) (ไม่มีสวิตช์ในห้อง) / PC = โคมภายนอก L1 (DLX + BH บันได ทางลาด): photocell PC-S เสา C001 หันเหนือ + time switch ใน CP-L ห้ามตัดในเวลาเปิดทำการ / ห้องอื่น: สวิตช์ทางเดียว 10 A +1.20 ข้างประตูด้านมือจับ ห่างวงกบ 0.20 ม. (E-201 E-202)',
        'ไฟฉุกเฉินและป้ายทางออก: วงจรแสงสว่างที่จ่ายไฟฉุกเฉิน/ป้าย/ชุดเรียกฉุกเฉิน (' + ' '.join(code(c) for c in E['circuits'] if c.get('lp')) + ') เดินสาย THW 3 x 2.5 + G = L สวิตช์ (ผ่านคอนแทคเตอร์ / สวิตช์ห้อง) + L ถาวร + N / L ถาวรต่อที่ขั้วออกเบรกเกอร์วงจรในตู้ ก่อนคอนแทคเตอร์ (CT) หรือแยกก่อนเข้าสวิตช์ห้อง (SW) ไม่ผ่านอุปกรณ์ตัดต่อใด ๆ / ไฟฉุกเฉินและป้ายรับไฟชาร์จจาก L ถาวร: ปิดสวิตช์หรือ time switch ตัด ไฟฉุกเฉินไม่ติดและยังชาร์จอยู่ / เบรกเกอร์วงจรตัดหรือไฟดับ ไฟฉุกเฉินติด / ไฟฉุกเฉินต่อวงจรแสงสว่างของห้องที่ติดตั้ง (ป้ายลาน: ' + next(e['ckt_label'].split()[0] for e in E['EX'] if e.get('route_desc')) + ' โคม SF ใต้ลาน)'
        + f" / ชุดเรียกฉุกเฉิน R07 24 V: L ถาวรของ {code(ckt_of(P, E['acall']['ckt']))} + ฟิวส์ {E['acall']['fuse_A']} A (ปิดไฟห้องไม่ตัด) / ช่องตู้ = โมดูล DIN 18 มม. ตามจริง: RCBO-B = RCCB-B 4P + MCB 3P 7 โมดูล RCBO-A 2 คอนแทคเตอร์ + สวิตช์เลือก 3 time switch 2 photocell 1 (E-101)" + ''.join(f" {f['ctrl_box']['id']} ข้าง {f['db']} (E-102)" for f in E['feeders'] if f['ctrl_box'])], w=166)
    yy = notes(s, 26, yy - 4, ['4. ขอบเขตงาน', 'L = เจ้าของอาคาร (งานนี้) / G = บริษัทยิม E = Edge: งานนี้เดินสายถึงจุดต่อ + เบรกเกอร์ในตู้ เท่านั้น ตัวเครื่องแอร์ โคมตกแต่ง อุปกรณ์ผู้เช่า ไม่อยู่ในงานนี้ (เส้นประ)',
        'แอร์: ทำเฉพาะจุดจ่ายไฟ isolator 3 เฟส + เบรกเกอร์ ที่ตำแหน่ง AC (E-301) ไม่ออกแบบระบบปรับอากาศ'], w=166)
    hv = E['hvls']; cr = E['cw_rule']
    er = E['em_rule']; exc = sorted(e['room'] for e in E['EX'] if e['mount'] == 'ceiling' and not e['door'])
    yy = notes(s, 26, yy - 4, ['5. ระดับติดตั้งโคม (ตารางขวา: ระดับ = ใต้ตัวโคม / ป้ายทางออก = ใต้ป้าย)',
        f"high bay ใต้หลังคาสูงแขวนจากแป ใต้ตัวโคม +{E['mounts'][0]['z']:.2f} (ต่ำกว่าท้องจันทัน ≥ 0.10 ม.) / ใต้หลังคาต่ำ ≤ +6.50 / โคมแขวนชั้นลอยสูงจากพื้นชั้นลอย ≥ 2.40 ม. แขวนจากแประหว่างจันทัน",
        f"ไฟฉุกเฉินติดผนัง/เสา (EM): ใต้โคม 2.50 ม. จากพื้น ตัวโคม low-profile ติดลอย สูง ≤ {er['body']:.2f} ม. / ห้องมีฝ้า: บนโคม ≤ ฝ้า - {er['top']:.2f} ใต้โคม ≥ พื้น + {er['head']:.2f} / ชั้นลอยแนวผนัง B: บนโคมต่ำกว่าท้องจันทัน ≥ 0.10 ม. / พื้นที่โล่งไม่มีผนัง (โถงผา Edge ลาน): EMH แขวนแปข้าง high bay ระดับเดียวกับ high bay / ชั้นลอย: EMP แขวนก้านจากแป ใต้โคม 2.40 ม. จากพื้น",
        f"ป้ายทางออก: ระดับ = ใต้ป้าย ≥ {er['head']:.2f} ม. จากพื้น / เหนือวงกบ: ใต้ป้าย = หัวประตู + 0.05 ป้ายสูง {er['ex_h']['wall']:.2f} / D01 (แนบท้องริบบิ้น R03) และทางเดิน {' '.join(exc)}: ป้ายแนบฝ้าสองหน้า สูง ≤ {er['ex_h']['ceiling']:.2f} ม. ใต้ป้าย = ฝ้า - {er['ex_h']['ceiling']:.2f} / ป้ายติดผนังในห้องมีฝ้า: บนป้าย ≤ ฝ้า - {er['ex_top']:.2f} / D02 (หัววงกบ {E['d02_mount']['head']:+.2f} ใต้ริบบิ้น): ป้ายบาง {E['d02_mount']['ex_h']:.2f} ผิวในหัววงกบ EM บนโคม ≤ หัววงกบ - 0.05 (E-402 B)",
        f"ไฟฉุกเฉิน ป้ายทางออก ถังดับเพลิง ที่ติดผนัง: ห่างผิวผนัง เสา กรอบกระจก หรือราวกันตก ≤ {er['tol']:.2f} ม. ทุกจุด (ตรวจใน calc_e) ห้ามติดลอยกลางพื้นที่",
        f"ระยะห่างผนังปีน: ห้ามโคม ไฟฉุกเฉิน ป้ายทางออก และถังดับเพลิง ภายในระยะราบ {cr['clear']:.1f} ม. จากหน้าผนัง CW1 CW2 CW3 เมื่ออยู่ในช่วงความสูงตั้งแต่ฐานผนัง - 0.50 ถึงยอดผนัง + {cr['reach']:.1f} ม. (ผู้ปีน + เชือกแกว่ง / บนลานไม่นับ CW2 ใต้พื้นลาน) [ASSUMED]",
        f"พัดลม HVLS Ø {2 * hv['r']:.1f} ม. (งานบริษัทยิม) ใบพัด +{hv['z']:.2f} [ASSUMED]: high bay ใกล้สุดห่างแกนพัดลม {hv['hb_min']:.2f} ม. ≥ รัศมี + 1.0 = {hv['hb_req']:.2f} ม. (ไม่เกิดเงากะพริบ / ใบพัดไม่ชนโคม) / ใบพัดสูงกว่าพื้นลาน bouldering {hv['above_deck']:.2f} ม. ห่างขอบลาน {hv['deck_gap']:.2f} ม. / ใต้จันทัน +{hv['roof_under']:.2f} / พัดลมเพดาน Edge: ใบพัดต่ำกว่าใต้ high bay ≥ 0.60 ม. และห่างโคมในแนวราบ ≥ 1.0 ม. (ตำแหน่งตามผู้เช่า)"], w=166)
    ks = [k for k, _ in LEG if k != 'FB']; h_ = (len(ks) + 1) // 2                 # R12: two legend columns so the mounting table fits the sheet
    ly = min(legend(s, 200, 274.5, keys=ks[:h_], dy=4.3), legend(s, 274, 274.5, keys=ks[h_:], title=False, dy=4.3))
    TN = {'HB': 'high bay', 'PD': 'โคมแขวน', 'SF': 'ติดท้องลาน', 'FL': 'โคมสาดผนัง', 'DL': 'ดาวน์ไลท์', 'DLX': 'ดาวน์ไลท์ภายนอก', 'RP': 'แขวนเคาน์เตอร์', 'EM': 'ไฟฉุกเฉินผนัง/เสา', 'EMH': 'ไฟฉุกเฉินแขวนสูง', 'EMP': 'ไฟฉุกเฉินแขวนก้าน', 'EX': 'ป้ายทางออก', 'EMB': 'bulkhead EM', 'DLE': 'แบต DLX'}
    LV = {'ffl': 'ชั้นล่าง', 'mezz': 'ชั้นลอย', 'deck': 'ลาน'}
    MG = []                                            # ceiling downlights of several rooms at one level: one row, rooms in the last column
    for m in E['mounts']:
        if m['type'] == 'DL' and m['level'] == 'ffl' and not m['roof_under']:
            g_ = next((g for g in MG if g['type'] == 'DL' and g.get('grp') and g['z'] == m['z'] and (g.get('cz', '') == 'rib') == (m.get('cz', '') == 'rib')), None)
            if g_: g_['n'] += m['n']; g_['where'] += ' ' + m['room'] + ('(ใต้ R21)' if m.get('cz') == 'under' else ''); continue     # R25-E1: R03 +3.60 under R21 joins the +3.60 row
            MG.append(dict(m, grp=True, room='ffl', where=('ท้องริบบิ้น C4 ' if m.get('cz') == 'rib' else 'ฝ้า ' if m['room'] != 'R01' else 'ใต้ลาน ') + m['room'] + ('(ใต้ R21)' if m.get('cz') == 'under' else ''))); continue
        MG.append(dict(m))
    rows = [[f"{m['type']}", TN.get(m['type'], ''), LV.get(m['room'], m['room']), f"{m['z']:+.2f}", f"{m['above']:.2f}", f"{m['roof_under']:+.2f}" if m['roof_under'] else '-', f"{m['n']}", m.get('where', '')] for m in MG]
    rows.append(['กฎ', 'EM / EX', 'ทุกจุด', '-', f"≥ {er['head']:.2f}", '-', '-', "ตามหมายเหตุ 5"])   # R12-E03/E04: checked in calc_e
    s.text(200, ly - 3, 'ตารางระดับติดตั้งโคม (ระดับอ้างอิงถนน ±0.00 / FFL +1.00)', 2.2, bold=True, kind='title')
    s.table(200, ly - 6, [('ชนิด', 11, 'c'), ('โคม', 25, 'l'), ('ห้อง / จุด', 16, 'c'), ('ระดับ', 13, 'c'), ('สูงจากพื้น', 17, 'c'), ('ใต้จันทัน', 16, 'c'), ('ชุด', 8, 'c'), ('ตำแหน่ง / ฝ้า', 38, 'l')], rows, h=2.0, wrap=True)
    s.ref('E-301')
    return s

# ------------------------------------------------------------------ E-101 SLD
def e101(P):
    s = Sheet('E-101', 'ไดอะแกรมเส้นเดียว (SLD)', 'E', '-')
    E = P['E']; sv = E['service']; F = E['feeders']
    x0, ytop = 60, 262
    s.text(x0, ytop, 'ระบบ กฟภ. 22 kV', 2.2, ha='c', bold=True, kind='note')
    s.circle((x0, ytop - 9), 3.5, 'MED'); s.circle((x0, ytop - 14), 3.5, 'MED')
    s.text(x0 + 6, ytop - 11.5, 'หม้อแปลง กฟภ. (ขอใช้ไฟแรงต่ำ)', 2.0, va='m', kind='note')
    s.line((x0, ytop - 17.5), (x0, ytop - 26), 'THICK')
    s.rect(x0 - 5, ytop - 33, 10, 7, 'MED'); s.text(x0, ytop - 29.5, 'kWh', 2.0, ha='c', va='m', kind='sym')
    s.text(x0 + 7, ytop - 29.5, sv['meter'], 2.0, va='m', kind='note')
    s.line((x0, ytop - 33), (x0, ytop - 46), 'THICK')
    s.text(x0 + 4, ytop - 40, f"NYY 1C 4 x {sv['cable']} + G {sv['gnd']} ตร.มม. ยาว {sv['L']:.0f} ม. ใน IMC {sv['conduit']}\" ฝังดิน พื้นที่สาย {sv['fill']:.0f} % (VD {sv['vd']} %)", 2.0, va='m', kind='note')
    s.rect(x0 - 3, ytop - 52, 6, 6, 'THICK'); s.text(x0 + 5, ytop - 49, f"MCCB {sv['main_brk']} AT / {sv['af']} AF 3P Icu {sv['kA']} kA (MDB)", 2.0, va='m', bold=True, kind='note')
    bus = ytop - 60; s.line((x0, ytop - 52), (x0, bus), 'THICK')
    order = []
    for f in F:
        if f['meter'] not in order: order.append(f['meter'])
    F = sorted(F, key=lambda f: order.index(f['meter']))
    xs = [x0 + 10 + i * 56 for i in range(len(F))]
    s.line((x0 - 13, bus), (xs[-1] + 6, bus), 'THICK'); s.text(xs[-1] + 8, bus, 'BUS MDB', 2.0, ha='l', va='m', bold=True, kind='note')
    gx, gy = x0 - 20, bus - 30
    yn, ym = bus - 9, bus - 17                                       # neutral bar / main earthing terminal (MET) in the MDB, one N-E link
    s.line((gx - 8, yn), (x0 - 4, yn), 'THICK'); s.text(gx - 9, yn, 'N', 2.0, ha='r', va='m', bold=True, kind='note')
    s.line((gx - 8, ym), (x0 - 4, ym), 'THICK'); s.text(gx - 9, ym, 'MET', 2.0, ha='r', va='m', bold=True, kind='note')
    s.line((x0 - 7, yn), (x0 - 7, ym), 'MED'); s.rect(x0 - 8, (yn + ym) / 2 - 1.2, 2, 2.4, 'MED')
    s.text(x0 - 9.5, (yn + ym) / 2 - 1.4, 'N-E link', 2.0, ha='r', va='m', kind='note')
    s.line((x0, bus + 4), (x0 - 4, bus + 4), 'HIDDEN'); s.line((x0 - 4, bus + 4), (x0 - 4, yn), 'HIDDEN')
    s.line((gx, ym), (gx, gy + 1.4), 'MED'); sym(s, (gx, gy), 'GR')
    s.text(gx + 3, gy - 2, f"หลักดิน {E['grounding']['n']} แท่ง R ≤ {E['grounding']['R_max_ohm']} Ω", 2.0, va='m', kind='note')
    s.text(gx + 3, gy - 6.5, f"สายดินหลัก {E['grounding']['main_gnd']} ตร.มม.", 2.0, va='m', kind='note')
    sx_ = x0 - 11; s.line((sx_, bus), (sx_, bus + 9), 'MED'); s.rect(sx_ - 2.5, bus + 9, 5, 4, 'MED'); s.text(sx_, bus + 11, 'SPD', 1.6 + 0.4, ha='c', va='m', kind='sym')
    s.rect(sx_ - 1.0, bus + 2.5, 2.0, 4.0, 'MED')                       # backup fuse (rectangle with the conductor through it)
    sp = E['spd']; s.mtext(sx_ - 4, bus + 18, [f"SPD {sp['type']}", f"{sp['iimp']} kA/เฟส", f"ฟิวส์ gG {sp['backup_A']}A 3P", '[ASSUMED]',f"G {sp['gnd']} ตร.มม."], 2.0, lh=1.8, ha='r', kind='note')
    sm = {m['id']: m for m in sv['submeters']}
    for m in order:
        gxs = [x for x, f in zip(xs, F) if f['meter'] == m]; mx = (gxs[0] + gxs[-1]) / 2
        if sm[m].get('pos') == 'after':              # R11-E06: direct meter after its MCCB (drawn on the feeder below)
            s.line((mx, bus), (mx, bus - 14), 'MED'); continue
        s.line((mx, bus), (mx, bus - 5), 'MED'); s.rect(mx - 5, bus - 11, 10, 6, 'MED'); s.text(mx, bus - 8, 'kWh', 2.0, ha='c', va='m', kind='sym')
        s.text(mx + 6, bus - 6.2, f"{m} ผู้ใช้ {sm[m]['owner']}", 2.0, va='m', bold=True, kind='note'); s.text(mx + 6, bus - 10.4, sm[m]['meter'], 2.0, va='m', kind='note')
        s.line((mx, bus - 11), (mx, bus - 14), 'MED')
        if len(gxs) > 1: s.line((gxs[0], bus - 14), (gxs[-1], bus - 14), 'MED')
    for x, f in zip(xs, F):
        s.line((x, bus - 14), (x, bus - 19), 'MED'); s.rect(x - 2.5, bus - 24, 5, 5, 'MED')
        s.mtext(x + 4, bus - 20.3, [f"MCCB {f['brk']} AT / {f['af']} AF", f"3P Icu {f['icu']} kA"], 2.0, lh=2.4, kind='note')
        yc_ = bus - 30
        if sm[f['meter']].get('pos') == 'after': s.line((x, bus - 24), (x, bus - 47), 'MED'); s.line((x, bus - 53), (x, bus - 58), 'MED')
        else: s.line((x, bus - 24), (x, bus - 58), 'MED')
        if sm[f['meter']].get('pos') == 'after':
            s.rect(x - 5, bus - 53, 10, 6, 'MED'); s.text(x, bus - 50, 'kWh', 2.0, ha='c', va='m', kind='sym')
            s.text(x + 6, bus - 48.2, f"{f['meter']} ผู้ใช้ {sm[f['meter']]['owner']} (หลัง MCCB)", 2.0, va='m', bold=True, kind='note'); s.text(x + 6, bus - 52.4, sm[f['meter']]['meter'], 2.0, va='m', kind='note')
        s.mtext(x + 2, yc_, [f"NYY 4 x {f['cable']}", f"+ G {f['gnd']} ตร.มม.", f"ท่อ EMT {f['conduit']}\" พื้นที่สาย {f['fill']:.0f} %", f"ยาว {f['L']:.0f} ม. VD {f['vd']} %"], 2.0, lh=2.2, kind='note')
        s.rect(x - 14, bus - 72, 28, 14, 'THICK'); s.text(x, bus - 62, f['db'], 2.4, ha='c', va='m', bold=True, kind='tag'); s.tag('db', f['db'])
        s.text(x, bus - 67, f"{f['ways']} โมดูล main {f['brk']} A", 2.0, ha='c', va='m', kind='note')
        if f['ctrl_box']:
            cb = f['ctrl_box']; s.rect(x + 15, bus - 70, 12, 8, 'MED'); s.text(x + 21, bus - 66, cb['id'], 2.0, ha='c', va='m', bold=True, kind='tag'); s.line((x + 14, bus - 66), (x + 15, bus - 66), 'MED'); s.tag('db', cb['id'])
        s.para(x - 14, bus - 76, f"{f['desc']} / งบ {f['owner']} / โหลด {f['demand_kw']} kW / โมดูล: อุปกรณ์ {f['mod_dev']}" + (f" + ควบคุม {f['ctrl_mod']}" if f['ctrl_mod'] and not f['ctrl_box'] else '') + f" + สำรอง {f['spare']} ({f['encl']['spare_pct']:.0f} %)" + (f" / ควบคุมในตู้ {f['ctrl_box']['id']} {f['ctrl_box']['modules']} โมดูล" if f['ctrl_box'] else ''), 30, 2.0, kind='note')
    s.notes['schedule'] = {'db': [f['db'] for f in F] + [f['ctrl_box']['id'] for f in F if f['ctrl_box']]}
    yy = 92
    rows = [[f['db'], f['meter'], f"{f['connected_kw']:.2f}", f"{f['demand_kw']:.2f}", ' / '.join(f"{v:.1f}" for v in f['phase_kw']), f"{f['I']:.1f}", f"{f['brk']}", f"4x{f['cable']}+G{f['gnd']}", f"{f['vd']}", f['owner']] for f in F]
    for r_, f in zip(rows, F): r_[6] = f"{f['brk']}/{f['af']}AF"
    rows.append(['รวม', '-', f"{sum(f['connected_kw'] for f in F):.1f}", f"{sv['demand_kw']}", '-', f"{sv['I']}", f"{sv['main_brk']}/{sv['af']}AF", f"4x{sv['cable']}+G{sv['gnd']}", f"{sv['vd']}", '-'])
    yb_ = s.table(26, yy, [('ตู้', 18, 'c'), ('มิเตอร์', 18, 'c'), ('kW ติดตั้ง', 20, 'c'), ('kW ใช้งาน', 20, 'c'), ('kW ต่อเฟส L1/L2/L3', 36, 'c'), ('I (A)', 16, 'c'), ('เบรกเกอร์', 18, 'c'), ('สาย (ตร.มม.)', 30, 'c'), ('VD %', 14, 'c'), ('งบ', 10, 'c')], rows, h=2.0)
    lpc = [c for c in E['circuits'] if c.get('lp')]                  # R13-E01: switched lighting circuits that also charge EM / EX units
    cbs = [f for f in F if f['ctrl_box']]
    if cbs: s.para(26, yb_ - 13, ' / '.join(f"{f['ctrl_box']['id']}: {f['ctrl_box']['desc']} ใช้ {f['ctrl_box']['used']} โมดูล {f['ctrl_box']['where']} / สาย {f['db']} → {f['ctrl_box']['id']} {f['ctrl_box']['link']['n']} เส้น พื้นที่สาย {f['ctrl_box']['link']['fill']:.0f} % + MCB ควบคุม {f['ctrl_box']['ctrl_mcb']['A']} A 1P ใน {f['db']} (E-102 รายละเอียด 2)" for f in cbs) + " / จำนวนช่องตู้ = โมดูล DIN ตามจริงบนราง + สำรอง ≥ 25 % (ตารางขวา)", 200, 2.0, kind='note')
    encl_table(s, 232, 92, P)
    s.para(26, yb_ - 4, f"ไฟฉุกเฉิน/ป้ายทางออก: ชาร์จจาก L ถาวรของวงจรแสงสว่างในพื้นที่ {len(lpc)} วงจร (" + ' '.join(code(c) for c in lpc) + ") ต่อที่ขั้วออก MCB ก่อนคอนแทคเตอร์ / สวิตช์ห้อง สาย THW 3 x 2.5 + G (L สวิตช์ + L ถาวร + N) ตาราง E-102 E-103 / E-001 ข้อ 3a", 200, 2.0, kind='note')
    s.ref('E-102'); s.ref('E-501')
    return s

# ------------------------------------------------------------------ DB schedules

def encl_table(s, x, y, P):
    """R15-E1: board enclosures (DIN modules on packed rails), sizes and their wall space (calc_e board_fit)."""
    E = P['E']; rows = []
    for f in E['feeders']:
        for b in [dict(id=f['db'], encl=f['encl'], mount=f['mount'], main=f['brk'])] + ([dict(id=f['ctrl_box']['id'], encl=f['ctrl_box']['encl'], mount=f['ctrl_box']['mount'], main=None)] if f['ctrl_box'] else []):
            e, m = b['encl'], b['mount']; d_, nm_ = m['clr']
            rows.append([b['id'], f"{m['wall']} / {m['room']}", f"{e['used']} / {e['spare']} ({e['spare_pct']:.0f}%)", f"{e['modules']} ({e['rows']}x{e['per']})",
                         f"{e['W'] * 1000:.0f}x{e['H'] * 1000:.0f}x{e['D'] * 1000:.0f}", f"{d_:.2f}", f"{m['ws_depth']:.2f}" if m['ws_depth'] < 9 else '> 9'])
    s.text(x, y + 2, 'ตารางขนาดตู้ DIN และพื้นที่ผนัง', 2.2, bold=True, kind='title')
    yb = s.table(x, y - 1, [('ตู้', 12, 'c'), ('ผนัง / ห้อง', 21, 'c'), ('ใช้ / สำรอง', 21, 'c'), ('โมดูล', 15, 'c'), ('กxสxล มม.', 20, 'c'), ('ว่างข้าง', 11, 'c'), ('หน้าตู้', 11, 'c')], rows, h=2.0)
    so = [f for f in E['feeders'] if f['mount']['standoff'] > 0]
    md = E['mdb']['mount']
    return s.para(x, yb - 3, f"บนตู้ +{E['modules']['top']:.2f} จากพื้น / ช่องว่างหน้าตู้ ≥ {E['modules']['ws']:.2f} ม. ไม่มีตัวตู้อื่นล้ำ (ว่างข้าง = ระยะถึงปลายผนัง เสา ประตู เต้ารับ สวิตช์ ถังดับเพลิง ใกล้สุด / หน้าตู้ = ถึงผนังตรงข้าม ม.) / "
                  + ''.join(f"{f['db']} ยึดโครง strut ห่างผนัง {f['mount']['standoff']:.2f} ม. พ้นแนวเหล็กค้ำยันผนัง / " for f in so)
                  + f"DB-G บนผนังเบา W2-01: เสริมโครงคร่าว + ไม้อัด 18 มม. หลังตู้ / MDB {md['size'][0]:.2f} x {md['size'][1]:.2f} x {md['size'][2]:.2f} ผนัง W1-04 [ASSUMED] / โมดูล: " + E['modules']['txt'], 112, 2.0, kind='note')

def db_table(s, x, y, P, db):
    E = P['E']; C = [c for c in E['circuits'] if c['db'] == db]; f = next(f_ for f_ in E['feeders'] if f_['db'] == db); cb = f['ctrl_box']
    wd = {d[0]: d[1] for r_ in f['encl']['rails'] for d in r_}
    def desc(c): return c['desc'].replace('(CT ตู้)', f"(CT ใน {cb['id']})").replace('(PC ตู้)', f"(PC ใน {cb['id']})") if cb else c['desc']
    rows = [[code(c), desc(c), f"{c['kw']:.2f}", c.get('ph', '-') if c['poles'] == 1 else 'RST', f"{c['I']:.1f}", f"{c['brk']}/{c['poles']}P" + (f" RCBO-{c.get('rcd_type') or 'A'}" if c.get('rcd') else ''), str(wd.get(code(c), '')), (f"3x{c['cable']} THW*" if c.get('lp') else f"{c['cable']} {'NYY' if c['conduit_kind'] == 'IMC' else 'THW'}") + f" / {c['conduit_kind']} {c['conduit']}\"", f"{c['L']:.0f}", f"{c['vd']}", c['owner']] for c in C]
    if f['ctrl_mod']:                                  # R15-E2: control supply MCB (coils, time switches, photocell), counted in the ways
        rows.append(['C6', f"MCB ควบคุม คอยล์ K / TS / PC" + (f" ใน {cb['id']}" if cb else ''), '-', 'R', '-', '6/1P', str(wd.get('C6', '')),
                     '1.5 THW / ' + ("EMT 1\" ท่อสั้น" if cb else 'ในตู้'), '-', '-', f['owner']])
    s.text(x, y + 2, f"ตาราง {db} ({f['ways']} โมดูล {f['encl']['rows']} แถว: ใช้ {f['used']} สำรอง {f['spare']})", 2.4, bold=True, kind='title')
    return s.table(x, y - 2, [('วงจร', 13, 'c'), ('รายการ', 56, 'l'), ('kW', 11, 'c'), ('เฟส', 9, 'c'), ('I (A)', 11, 'c'), ('เบรกเกอร์', 22, 'c'), ('โมดูล', 10, 'c'), ('สาย ตร.มม. / ท่อ', 30, 'c'), ('ยาว ม.', 11, 'c'), ('VD %', 11, 'c'), ('งบ', 8, 'c')], rows, h=2.0, wrap=True)

RAIL_FILL = {'B': 0.82, 'main': 0.9}

def rails(s, x, y, enc, title, cw=4.4, rh=8.0):
    """R15-E1: DIN rail layout of one enclosure (calc_e pack_rails): device blocks to scale in modules, spare dashed. Returns bottom y."""
    from sheetlib import text_size as _ts
    s.text(x, y, title, 2.2, bold=True, kind='title'); yt = y - 3.0
    rows = enc['rails'] + [[] for _ in range(enc['rows'] - len(enc['rails']))]
    for row in rows:
        yb = yt - rh
        end = 0
        for lab, w, k, st in row:
            x0 = x + st * cw; ww = w * cw
            if k in RAIL_FILL: s.fill([(x0, yb), (x0 + ww, yb), (x0 + ww, yt), (x0, yt)], RAIL_FILL[k])
            s.rect(x0, yb, ww, rh, 'MED')
            if _ts(lab, 2.0)[0] + 1.4 <= ww: s.text(x0 + ww / 2, yb + rh / 2, lab, 2.0, ha='c', va='m', kind='table')
            else: s.text(x0 + ww / 2, yb + rh / 2, lab.replace('K ', ''), 2.0, ha='c', va='m', rot=90, kind='table')
            end = st + w
        if end < enc['per']:
            x0 = x + end * cw; ww = (enc['per'] - end) * cw; s.rect(x0, yb, ww, rh, 'HIDDEN')
            t_ = f"สำรอง {enc['per'] - end}"
            if _ts(t_, 2.0)[0] + 1.4 <= ww: s.text(x0 + ww / 2, yb + rh / 2, t_, 2.0, ha='c', va='m', kind='table')
        yt = yb - 1.6
    return yt

def cp_wiring(s, x, Y, P):
    """R15-E2 / R17-E1: DB-L -> CP-L wiring of the PC circuit (typical, 3-wire with L-perm; CT circuits the same without the PC relay) + the nipple
    conductor list (calc_e ctrl_box.link). RCBO circuits: L and N both out of the RCBO terminals; C6 control has its own L + N from the N bar."""
    f = next(f_ for f_ in P['E']['feeders'] if f_['ctrl_box']); cb = f['ctrl_box']; lk = cb['link']; cm = cb['ctrl_mcb']
    c3 = next(c for c in P['E']['circuits'] if code(c) in lk['lp'] and c.get('ctrl') == 'PC'); db_ = f['db']; cp_ = cb['id']
    rc_ = [c_['ckt'] for c_ in lk['conductors'] if c_.get('rcbo')]; mc_ = [c_['ckt'] for c_ in lk['conductors'] if c_.get('ckt') and not c_.get('rcbo')]
    sn_ = cb.get('sensor')
    s.text(x, Y, f"รายละเอียด 2: {db_} → {cp_} วงจร PC {code(c3)} (แบบทั่วไป CT: ไม่มี PC relay)", 2.2, bold=True, kind='title')
    yt, yb = Y - 5, Y - 56; xo = x + 92
    s.rect(x, yb, 26, yt - yb, 'HIDDEN'); s.rect(x + 46, yb, xo - x - 46, yt - yb, 'HIDDEN')
    s.text(x + 13, yb + 2.5, db_, 2.0, ha='c', va='m', bold=True, kind='tag'); s.text(x + 69, yb + 2.5, cp_, 2.0, ha='c', va='m', bold=True, kind='tag')
    s.text(x + 36, Y - 8.0, 'EMT 1"', 2.0, ha='c', va='m', kind='note'); s.text(x + 36, yb + 2.5, f"≤ {lk['L']:.2f} ม.", 2.0, ha='c', va='m', kind='note')
    yL, yP, yN, yG, yCN, yCL, yS = Y - 12, Y - 18, Y - 24, Y - 29, Y - 35, Y - 42, Y - 50
    # DB-L: RCBO-A (L + N terminals, N in from the N bar) / N bar / C6 MCB (own L + N) / G bar
    s.rect(x + 5, yN - 1.5, 7, yL - yN + 3.0, 'MED'); s.text(x + 1.2, yL + 3.6, f"{code(c3)} RCBO-A {c3['brk']}A", 2.0, va='m', kind='note')
    s.line((x + 1.0, yL), (x + 5, yL), 'MED'); s.text(x + 8.5, (yL + yN) / 2, 'RCBO', 2.0, ha='c', va='m', rot=90, kind='sym')
    s.line((x + 2.2, yN), (x + 2.2, yCN), 'THICK'); s.line((x + 2.2, yN), (x + 5, yN), 'MED')        # N bar -> RCBO N in
    s.text(x + 3.4, yG, 'บาร์ N', 2.0, va='m', kind='note'); s.line((x + 16, yG - 1.5), (x + 16, yG + 1.5), 'THICK'); s.text(x + 17.0, yG - 2.6, 'G', 2.0, va='m', kind='note')
    s.rect(x + 5, yCL - 1.8, 7, 3.6, 'MED'); s.line((x + 1.0, yCL), (x + 5, yCL), 'MED'); s.text(x + 8.5, yCL - 4.4, f"C{cm['A']} {cm['A']}A ควบคุม", 2.0, ha='c', va='m', kind='note')
    s.circle((x + 2.2, yCN), 0.5, 'THIN', fillc='#000')
    # nipple terminals in CP-L (x + 50.8)
    for yy_ in (yL, yN, yCN, yCL): s.circle((x + 50.8, yy_), 0.8, 'THIN')
    # power: RCBO L -> terminal -> L-perm tap -> contactor main contact -> L-sw ; RCBO N -> terminal -> load (not joined to any other N)
    s.line((x + 12, yL), (x + 50, yL), 'MED'); s.line((x + 51.6, yL), (x + 76, yL), 'MED')
    s.circle((x + 55, yL), 0.5, 'THIN', fillc='#000'); s.line((x + 55, yL), (x + 55, yP), 'MED'); s.line((x + 55, yP), (xo, yP), 'MED')
    s.line((x + 76, yL), (x + 81, yL + 2.4), 'MED'); s.line((x + 82, yL), (xo, yL), 'MED'); s.text(x + 78.5, yL + 4.0, 'K', 2.0, ha='c', va='m', kind='note')
    s.line((x + 12, yN), (x + 50, yN), 'MED'); s.line((x + 51.6, yN), (xo, yN), 'MED')
    s.line((x + 16, yG), (xo, yG), 'HIDDEN')
    # control: C6 L -> TS -> PC relay contact -> selector S (A-O-M) -> coil K -> C6 N (own N from the N bar)
    s.line((x + 2.2, yCN), (x + 50, yCN), 'MED'); s.line((x + 51.6, yCN), (x + 87, yCN), 'MED')
    s.line((x + 12, yCL), (x + 50, yCL), 'MED'); s.line((x + 51.6, yCL), (x + 52, yCL), 'MED')
    for x0, lab in ((52, 'TS'), (60, 'PC'), (68, 'S')):
        s.rect(x + x0, yCL - 2.0, 6, 4.0, 'MED'); s.text(x + x0 + 3, yCL, lab, 2.0, ha='c', va='m', kind='sym'); s.line((x + x0 + 6, yCL), (x + x0 + 8, yCL), 'MED')
    for xs_ in (55, 63):                                                                                     # TS / PC relay supply N (L from the chain side)
        s.line((x + xs_, yCN), (x + xs_, yCL + 2.0), 'THIN'); s.circle((x + xs_, yCN), 0.45, 'THIN', fillc='#000')
    # R19-E1: selector M contact = C6 L straight to K, bypassing TS + PC (A contact = series chain)
    s.circle((x + 51.8, yCL), 0.45, 'THIN', fillc='#000'); s.line((x + 51.8, yCL), (x + 51.8, yCL + 4.2), 'THIN'); s.line((x + 51.8, yCL + 4.2), (x + 72.5, yCL + 4.2), 'THIN'); s.line((x + 72.5, yCL + 4.2), (x + 72.5, yCL + 2.0), 'THIN')
    s.text(x + 70.0, yCL + 5.5, 'M ข้าม', 2.0, ha='c', va='m', kind='note'); s.text(x + 67.6, yCL - 3.5, 'A ผ่าน TS + PC', 2.0, ha='l', va='m', kind='note')
    s.rect(x + 76, yCL - 2.0, 6, 4.0, 'MED'); s.text(x + 79, yCL, 'K', 2.0, ha='c', va='m', kind='sym')
    s.line((x + 82, yCL), (x + 87, yCL), 'MED'); s.line((x + 87, yCL), (x + 87, yCN), 'MED'); s.circle((x + 87, yCN), 0.5, 'THIN', fillc='#000')
    s.line((x + 79, yCL + 2.0), (x + 79, yL + 1.4), 'HIDDEN')                                 # coil -> main contact (mechanical link)
    # PC relay <- photocell head PC-S (own EMT 1/2" into the CP-L top through EP-1)
    if sn_:
        s.line((x + 63, yCL - 2.0), (x + 63, yS), 'THIN'); s.line((x + 63, yS), (xo + 2.4, yS), 'THIN'); sym(s, (xo + 3.5, yS), 'PCS')
        s.text(xo + 5.4, yS + 0.6, f"{sn_['id']} เสา {sn_['col']}", 2.0, va='b', kind='note'); s.text(xo + 5.4, yS - 0.6, f"ผ่าน {sn_.get('entry', '-')}", 2.0, va='t', kind='note')
        s.text(x + 65, yS + 0.8, f"2 x {sn_['mm']} EMT ½\" แยก", 2.0, va='b', kind='note')
    for yy_, t_ in ((yL, 'L สวิตช์'), (yP, 'L ถาวร EM/EX'), (yN, f"N {code(c3)}"), (yG, 'G')): s.text(xo + 1.0, yy_, t_, 2.0, va='m', kind='note')
    s.text(x + 69, yCN + 1.2, f"N ควบคุม C{cm['A']}", 2.0, ha='c', va='b', kind='note'); s.text(x + 36, yN + 1.0, 'N จาก RCBO', 2.0, ha='c', va='b', kind='note')
    rows = [[c_['what'], str(c_['n']), f"{c_['mm']}"] for c_ in lk['conductors']] + [['รวม', str(lk['n']), f"พื้นที่ {lk['fill']:.0f} % ≤ {lk['fill_lim']}"]]
    if sn_: rows.append([f"{sn_['id']} photocell ({sn_['ckt']}) แยก EMT ½\" เข้าบน {cp_} (ผ่าน {sn_.get('entry', '-')})", str(sn_['n']), f"{sn_['mm']} / {sn_['fill']:.0f} % ≤ {sn_['fill_lim']}"])
    yb2 = s.table(x, yb - 6, [(f'สายใน EMT 1" {db_} → {cp_}', 60, 'l'), ('เส้น', 12, 'c'), ('ตร.มม.', 30, 'c')], rows, h=2.0, wrap=True)
    return s.para(x, yb2 - 3, f"THW ทุกเส้น / วงจร RCBO ({' '.join(rc_)}): L และ N ออกจากขั้ว L N ของ RCBO ไปถึงโหลด (N ไม่ต่อบาร์ N ไม่ต่อร่วม N วงจรอื่น) / วงจร MCB ({' '.join(mc_)}): N จากบาร์ N / "
                  f"MCB ควบคุม C{cm['A']} {cm['A']} A 1P ใน {db_}: L + N ของตัวเอง (N จากบาร์ N แยก ห้ามต่อร่วม N ของวงจร RCBO มิฉะนั้น RCBO ตัด) จ่ายคอยล์: C{cm['A']} L → TS → หน้าสัมผัส PC relay (อนุกรม) → S → คอยล์ K → N C{cm['A']} / S 3 ตำแหน่ง: A ผ่าน TS + PC / 0 ตัด / M ต่อ C{cm['A']} L ตรงเข้าคอยล์ K ข้าม TS + PC (ทดสอบ บำรุงรักษา) "
                  f"(วงจร CT ไม่มี PC relay) ไฟเลี้ยง TS และ PC relay จาก C{cm['A']} / L ถาวร ({' '.join(lk['lp'])}) ต่อแยกใน {cp_} ที่ขั้วเข้าคอนแทคเตอร์ (ก่อนหน้าสัมผัส) ไม่ผ่าน time switch / photocell / "
                  f"สายวงจรออกจากด้านบน {cp_} ท่อ EMT ½\" ของแต่ละวงจรตาม E-102 / ท่อสั้นยาว ≤ {lk['L']:.2f} ม. ไม่ต้องลดพิกัดกระแสตามจำนวนสาย ({lk['cc']} เส้นมีกระแส) / สายดินร่วม 4 ตร.มม. ตามเบรกเกอร์ใหญ่สุด 20 A"
                  + (f" / {sn_['desc']} / time switch ของ {sn_['ckt']} ตั้งตัดหลังปิดทำการเท่านั้น ห้ามตัดในเวลาเปิดทำการ (ไฟภายนอกทางหนีไฟ)" if sn_ else ''), 112, 2.0, kind='note')

def e102(P):
    s = Sheet('E-102', 'ตารางตู้ไฟ DB-L', 'E', '-')
    yy = db_table(s, 26, 270, P, 'DB-L')
    wet = ' '.join(code(c) for c in P['E']['circuits'] if c.get('wet'))
    s.para(26, yy - 6, f'หมายเหตุ: เบรกเกอร์ย่อย MCB 10 kA (IEC 60898) / RCBO = กันไฟรั่ว 30 mA (เต้ารับทุกวงจร + โหลดภายนอก + วงจรแสงสว่างห้องน้ำ/ห้องอาบน้ำ และพัดลมระบายอากาศห้องน้ำ {wet}) RCBO-A = Type A / RCBO-B = Type B (แอร์ inverter + ปั๊มน้ำดี: ตามข้อกำหนดผู้ผลิต) / ท่อร้อยสาย: ในอาคาร EMT สาย THW (1 เฟส 2 เส้น L N + G / 3 เฟส 4 เส้น L1 L2 L3 N + G / * = วงจรแสงสว่างที่จ่ายไฟฉุกเฉิน/ป้ายทางออก 3 เส้น L สวิตช์ + L ถาวร (ต่อก่อนคอนแทคเตอร์/สวิตช์) + N + G ตาม E-001 ข้อ 3a พื้นที่สายในท่อ 1/2 นิ้ว {max(c['fill'] for c in P['E']['circuits'] if c.get('lp')):.0f} % ≤ 40 %) / ภายนอกและฝังดิน (แอร์ทุกจุด L21 L22 L23) สาย NYY หลายแกน (3 เฟส 4C / 1 เฟส 2C) + สายดิน G ใน IMC ขั้นต่ำ 1 นิ้ว ตรงกับปลอกลอดราง E-301 / สายสัญญาณ AP-1 ท่อ 1" ทั้งแนว / ขนาดท่อในตารางตรวจพื้นที่หน้าตัดสาย ≤ 53 / 31 / 40 % (สาย 1 / 2 / ≥ 3 เส้น วสท.) / แอร์ isolator IP65 ภายนอก / ปั๊มน้ำดีผ่านตู้ควบคุม PC-1 (สลับทำงาน ลูกลอยกันน้ำแห้ง overload) ติดผนังห้องปั๊ม IP65 / ปั๊มน้ำทิ้ง: กล่องควบคุม IP65 + ลูกลอยเตือนระดับสูง / blower สวิตช์แรงดันลมต่ำ → แผงเตือน AP-1 ผนัง R03 หลังเคาน์เตอร์ต้อนรับ (24 V แบตเตอรี่ ไฟจาก {code(next(c for c in P["E"]["circuits"] if "AP-1" in c["desc"] and c["kind"] == "R"))}, E-301) / ชุดเรียกฉุกเฉินห้องน้ำผู้พิการ 24 V ไฟจาก L ถาวรของ {code(next(c for c in P["E"]["circuits"] if "เรียกฉุกเฉิน" in c["desc"]))} (3 เส้น *) ผ่านกล่องฟิวส์ {P["E"]["acall"]["fuse_A"]} A / อุปกรณ์ควบคุม CT PC: {' '.join(f"{f['db']} {f['ctrl_mod']} โมดูล" + (f" ในตู้ {f['ctrl_box']['id']} ({f['ctrl_box']['modules']} โมดูล ข้างตู้)" if f['ctrl_box'] else ' ในตู้') for f in P["E"]["feeders"] if f['ctrl_mod'])} ตาราง E-101 / พัดลมห้องน้ำ: คอนแทคเตอร์ + time switch / MDB: MCCB 3P ทุกตัว Icu {P["E"]["service"]["kA"]} kA ขนาด AF ตาม E-101 / (CT ตู้) = คอนแทคเตอร์ + time switch ในตู้ (PC ตู้) = photocell + time switch (สวิตช์ห้อง) = สวิตช์ข้างประตู ตาม E-001 ข้อ 3a / กระแสลัดวงจรที่ MDB ≤ 9 kA เมื่อหม้อแปลง ≤ 250 kVA Uk 4 % (ขอค่าจริงจาก กฟภ. ถ้าเกิน 10 kA ใช้ MCB 15 kA) / ช่องว่างสำรองไม่น้อยกว่า 25 % ของจำนวนช่อง / MDB ติดตั้ง SPD Type 1+2 (Iimp {P["E"]["spd"]["iimp"]} kA ต่อเฟส) ป้องกันฟ้าผ่าและแรงดันกระชาก อุปกรณ์ป้องกันสำรอง {P["E"]["spd"]["backup"]} {P["E"]["spd"]["note"]} / สายวงจรรวมสายดินขนาดเท่าสายเฟสถึง 6 ตร.มม.', 196, 2.0, kind='note')
    f = next(f_ for f_ in P['E']['feeders'] if f_['db'] == 'DB-L')
    yr = rails(s, 228, 272, f['encl'], f"รายละเอียด 1: ราง DIN DB-L {f['ways']} โมดูล ({f['encl']['rows']} x {f['encl']['per']}) เทา = RCBO-B 7 / main")
    if f['ctrl_box']:
        cb = f['ctrl_box']; yr = rails(s, 228, yr - 3, cb['encl'], f"ราง DIN {cb['id']} {cb['modules']} โมดูล (K = คอนแทคเตอร์ + สวิตช์เลือก TS PC)")
        cp_wiring(s, 228, yr - 5, P)
    s.notes['schedule'] = {'circuit': [code(c) for c in P['E']['circuits']]}
    return s

def e103(P):
    s = Sheet('E-103', 'ตารางตู้ไฟ DB-G DB-E DB-ACG DB-ACE', 'E', '-')
    yy = db_table(s, 26, 270, P, 'DB-G'); yy = db_table(s, 26, yy - 10, P, 'DB-E')
    yy = db_table(s, 26, yy - 10, P, 'DB-ACG'); yy = db_table(s, 26, yy - 10, P, 'DB-ACE'); assert yy > 30, ('E-103 tables', yy)
    s.para(26 if yy > 30 else 200, yy - 6 if yy > 30 else 150, f'หมายเหตุ: RCBO-A / RCBO-B = กันไฟรั่ว 30 mA Type A / B / {code(next(c for c in P["E"]["circuits"] if "flap gate" in c["desc"]))} จุดจ่ายไฟ flap gate + reception + CCTV ใช้ RCBO 30 mA Type A / isolator แอร์ภายนอก IP65 / (CT ตู้) คอนแทคเตอร์ + time switch ในตู้ ตาม E-001 ข้อ 3a (คอนแทคเตอร์ สวิตช์เลือก time switch นับเป็นช่องตู้ ตาราง E-101) / * = 3 x 2.5 + G: L สวิตช์ + L ถาวรต่อก่อนคอนแทคเตอร์ (ชาร์จไฟฉุกเฉิน/ป้ายทางออก) + N / รายละเอียดอื่นตามหมายเหตุ E-102 / ราง DIN ขวา: เทา = RCBO-B (RCCB Type B 4P + MCB 3P 7 โมดูล) / main', 170, 2.0, kind='note')
    yr = 272
    for db in ('DB-G', 'DB-E', 'DB-ACG', 'DB-ACE'):
        f = next(f_ for f_ in P['E']['feeders'] if f_['db'] == db)
        yr = rails(s, 228, yr, f['encl'], f"ราง DIN {db} {f['ways']} โมดูล ({f['encl']['rows']} x {f['encl']['per']}) ใช้ {f['used']} สำรอง {f['spare']}" + (' + MCCB บนแผ่นยึด' if f['encl']['plate'] else '')) - 4
    return s

# ------------------------------------------------------------------ plans
def e201(P):
    s, V = plan_sheet('E-201', 'ผังแสงสว่าง ชั้นล่าง')
    L = [l for l in P['E']['lights'] if l['level'] == 'ffl']
    placed = base(s, V, P, occupy=[l['at'] for l in L] + [P['E']['mdb']['at']])
    pair_ = col_pairs(s, V, [l for l in L if l['type'] == 'BH'], 'BH', placed, 'BH')                                # R17-E3: C011 two bulkheads side by side
    for l in L:
        if id(l) in pair_: continue
        q = V.P(tuple(l['at'])); sym(s, q, l['type']); placed.append((q[0] - 2, q[1] - 2, q[0] + 2, q[1] + 2))
    m = P['E']['mdb']; q = V.P(tuple(m['at'])); sym(s, q, 'DB'); place(s, q, 'MDB', 2.0, placed, [(0, 3.5), (0, -3.5), (6, 0), (-6, 0), (0, 7), (6, 5), (-6, 5)], bold=True, kind='tag')
    D.tenant(s, V, P); cw2 = [c for c in P['tenant']['climbing_walls'] if c['id'] == 'CW2'][0]; fz = P['E']['sf_row']['fall_zone']
    sf = P['E']['sf_row']; dk = proj.room(P, 'R31')['poly']; V.pline([tuple(p) for p in dk], 'HIDDEN', True)        # deck outline above
    jy = [m for m in P['layout']['members'] if m.get('grp') == 'BD_J'][0]
    for jx in sf['joists']: V.line((jx, jy['p0'][1]), (jx, jy['p1'][1]), 'XTHIN')
    for cw in P['tenant']['climbing_walls']:
        if cw['z'][0] > 2: continue
        V.line(tuple(cw['a']), tuple(cw['b']), 'MED')
    V.pline([(cw2['a'][0], fz[0]), (cw2['b'][0], fz[0]), (cw2['b'][0], fz[1]), (cw2['a'][0], fz[1])], 'HIDDEN', True)
    for sw in P['E']['switches']:
        if sw['level'] != 'ffl': continue
        q = V.P(tuple(sw['at'])); sym(s, q, 'SW'); placed.append((q[0] - 1.0, q[1] - 1.0, q[0] + 1.8, q[1] + 1.8))
    ext_tags(s, V, P, placed, 'L')                                                                              # R16-E1/E2: photocell head PC-S + one L1 tag for the exterior
    entry_runs(s, V, P, placed)                                                                                 # R17-E2: L1 + PC-S home runs through EP-1
    ckt_labels(s, V, P, [l for l in L if l['type'] != 'BH'], placed)
    q = V.P((cw2['b'][0] + 2.0, (fz[0] + fz[1]) / 2)); place(s, q, f"พื้นที่ตก CW2 {fz[1] - fz[0]:.1f} ม.", 2.0, placed, [(0, 0), (0, -2.5), (4, 0)], kind='note')
    cws = {c['id']: c for c in P['tenant']['climbing_walls']}
    q = V.P((cws['CW2']['a'][0] - 0.2, cws['CW2']['a'][1])); place(s, q, f"CW2 +{cws['CW2']['z'][0]:.2f}..+{cws['CW2']['z'][1]:.2f}", 2.0, placed, [(-2, -6), (-2, 6), (-10, 0)], kind='note')
    q = V.P((16.0, 73.3)); place(s, q, f"CW1 +{cws['CW1']['z'][0]:.2f}..+{cws['CW1']['z'][1]:.2f}", 2.0, placed, [(0, 0), (0, -3), (0, 3)], kind='note')
    q = V.P((sf['bays'][4], 70.1)); place(s, q, 'ตง BD_J', 2.0, placed, [(0, 0), (4, 0), (-4, 0)], kind='note')
    s.view_title(26, 104, 'ผังแสงสว่าง ชั้นล่าง', '1:200', num='1'); s.north(120, 72, ang=-90); s.scale_bar(26, 92, 200)
    legend(s, 140, 104, keys=('HB', 'SF', 'FL', 'DL', 'DLX', 'BH', 'RP', 'SW', 'PCS', 'DB'), dy=4.5)
    lr_ = [r for r in P['E']['lighting'] if r['level'] == 'ffl']; bh_ = [r for r in lr_ if r['type'] == 'BH']
    rows = [[r['room'], r['name'], f"{r['area']:.0f}" if r['area'] else '-', r['type'], f"{r['n']}", f"{r['lux']}", f"{r['E']}", r['owner']] for r in lr_ if r['type'] != 'BH']
    if bh_:                                                                                                     # R16-E1: stairs ST1 ST2 + ramp RP1 (point calc, E-401) in one row
        rows.append(['EXT', 'บันได ST1 ST2 ทางลาด RP1', '-', 'BH', f"{sum(r['n'] for r in bh_)}", f"{bh_[0]['lux']}", f"≥{min(r['E'] for r in bh_)}", bh_[0]['owner']])
    yy = s.table(226, 117, [('ห้อง', 12, 'c'), ('ชื่อ', 40, 'l'), ('ตร.ม.', 12, 'c'), ('โคม', 10, 'c'), ('ชุด', 10, 'c'), ('เป้า lux', 14, 'c'), ('ได้ lux', 14, 'c'), ('งบ', 8, 'c')], rows, h=2.0, wrap=True)
    ev = P['E']['cw1_ev']
    s.para(26, 86, f"หมายเหตุ: 1. โคมในห้องอาบน้ำ R09 R10 และโคมภายนอก กันน้ำ IP65 / ห้อง EE R05: MDB ผนัง W1-04 x 6.31 / DB-L + CP-L ผนังเหนือ W1-06 ช่องว่างหน้าตู้ ≥ 1.00 ม. ไม่ทับตัวตู้อื่น (ขนาดตู้ E-101) "
           f"2. ใต้ลาน bouldering (เส้นประ = ขอบลาน เส้นบาง = ตง BD_J x {' '.join(f'{j:.2f}' for j in sf['joists'])}): โคม SF {len(sf['bays'])} ชุด กึ่งกลางช่องตง x {' '.join(f'{b:.2f}' for b in sf['bays'])} แนบท้องพื้นลาน ใต้โคม ≥ +{sf['z']:.2f} (ท้องตง) แถวเดียว y {sf['y']:.2f} นอกพื้นที่ตก CW2 (y {sf['fall_zone'][0]:.2f}-{sf['fall_zone'][1]:.2f} [ASSUMED EN 12572-2]) UF {sf['uf']:.2f} (แถบ {sf['strip'][0]:.1f} x {sf['strip'][1]:.2f} ม. เปิดหนึ่งด้าน) ห้ามโคมแขวน "
           f"3. ผนัง CW1: high bay 2 ชุด x {ev['hb'][0][0]:.2f} y {ev['hb'][0][1]:.2f} / {ev['hb'][1][1]:.2f} (≥ 3.0 ม. จากหน้า CW1 และ CW3) + โคมสาดผนัง FL ติดผนังหน้าจั่ว y {ev['fl'][1]:.2f} {next(l['z'] for l in P['E']['lights'] if l['type'] == 'FL'):+.2f} ส่องเลนล่าง: Ev หน้าผนังเฉลี่ย {ev['avg']} lux (เป้า {ev['target']}) ต่ำสุด {ev['min']} lux "
           f"4. ช่องหลัง CW2 ดาวน์ไลท์ 50 lux ซ่อมบำรุง / ระดับติดตั้งทุกโคม ตาราง E-001 " + "".join(f"/ {r_['room']} ฝ้า {lz_:+.2f} UF {r_['uf']:.3f} (RI {r_['ri']:.2f}) " for r_ in lr_ if r_.get('uf') for lz_ in [r_['hm'] + 1.75]) + f"5. การควบคุม: CT = คอนแทคเตอร์ + time switch ในตู้ / PC = photocell / สวิตช์ห้องตามสัญลักษณ์ (E-001 ข้อ 3a) ไฟฉุกเฉินต่อไฟถาวรก่อนสวิตช์/คอนแทคเตอร์", 84, 2.0, lh=2.4, kind='note')
    s.para(140, 56, '6. ' + ep_note(P, 'BH'), 80, 2.0, lh=2.4, kind='note')
    s.ref('E-102')
    return s

def stair_boxes(V, P):
    out = []
    for st in P['stairs']:
        if 'centre' in st:
            q = V.P(tuple(st['centre'])); r = V.m(st['r']); out.append((q[0] - r, q[1] - r, q[0] + r, q[1] + r))
    return out

def upper_views(s, P, items_fn, title):
    out = []
    for i, (lvl, xr, yr, w0, ox) in enumerate((('mezz', (1.6, 17.3), (88.0, 102.6), (88.0, 1.0), 40), ('deck', (-2.0, 12.8), (66.6, 76.2), (66.6, 2.0), 222))):
        V = View(s, ox, 268, 100, w0=w0, axes=('y', '-x'))
        D.grids(s, V, xr=xr, yr=yr, labels_y=[k for k, v in P['gy'].items() if yr[0] <= v <= yr[1]])
        s.clip_view(V, xr, yr)
        D.plan_base(s, V, lvl, P, rooms=False, grid=False)
        items_fn(s, V, lvl)
        s.clip = None
        out.append(V)
    s.view_title(40, 72, f'{title} ชั้นลอย +4.20', '1:100', num='1'); s.view_title(222, 108, f'{title} ลาน bouldering +6.30', '1:100', num='2')
    s.north(176, 70, ang=-90, r=6.0); s.north(334, 104, ang=-90, r=5.0)
    return out

def cw3_overlay(s, V, P, placed, what='โคม'):
    """Deck plan: CW3 face (tenant line) + the CW_CLEAR offset line inside the deck (no luminaire / EM / EX / FE on the wall side)."""
    from shapely.geometry import LineString as _LS, Polygon as _PG
    c3 = [c for c in P['tenant']['climbing_walls'] if c['id'] == 'CW3'][0]; cr = P['E']['cw_rule']['clear']
    V.line(tuple(c3['a']), tuple(c3['b']), 'BYOWNER')
    off = _LS([c3['a'], c3['b']]).buffer(cr, cap_style=1).exterior.intersection(_PG(proj.room(P, 'R31')['poly']).buffer(-0.05))
    for g in (getattr(off, 'geoms', None) or [off]):
        if g.length > 0.5: V.pline([tuple(p) for p in g.coords], 'CENTER')
    q = V.P((3.0, 71.2)); place(s, q, f"CW3 +{c3['z'][0]:.2f}..+{c3['z'][1]:.2f}", 2.0, placed, [(0, 0), (0, 3), (0, -3)], kind='note')
    q = V.P((9.0, 71.75)); place(s, q, f"ระยะ {cr:.1f} ม. ห้าม {what}", 2.0, placed, [(0, 0), (0, 3), (0, -3)], kind='note')

def e202(P):
    s = Sheet('E-202', 'ผังแสงสว่าง ชั้นลอย และลาน bouldering', 'E', '1:100')
    def items(s, V, lvl):
        L = [l for l in P['E']['lights'] if l['level'] == lvl]; placed = stair_boxes(V, P)
        for l in L: q = V.P(tuple(l['at'])); sym(s, q, l['type'], r=2.0); placed.append((q[0] - 2.5, q[1] - 2.5, q[0] + 2.5, q[1] + 2.5))
        for sw in P['E']['switches']:
            if sw['level'] == lvl: q = V.P(tuple(sw['at'])); sym(s, q, 'SW'); placed.append((q[0] - 1.0, q[1] - 1.0, q[0] + 1.8, q[1] + 1.8))
        if lvl == 'deck': cw3_overlay(s, V, P, placed)
        ckt_labels(s, V, P, L, placed)
    upper_views(s, P, items, 'ผังแสงสว่าง')
    yy = legend(s, 222, 92, keys=('HB', 'PD', 'SW'))
    mt = {(m['type'], m['room']): m for m in P['E']['mounts']}; hb = [l for l in P['E']['lights'] if l['room'] == 'R31']
    s.para(282, 92, f"ชั้นลอย R21: โคมแขวน ใต้โคม {mt[('PD', 'R21')]['z']:+.2f} ({mt[('PD', 'R21')]['above']:.2f} ม. เหนือพื้น) สวิตช์ที่หัวบันได SP2 / ลาน R31: high bay ใต้โคม {mt[('HB', 'R31')]['z']:+.2f} แนว y {hb[0]['at'][1]:.2f} ห่างหน้า CW3 ≥ {P['E']['cw_rule']['clear']:.1f} ม. คอนแทคเตอร์ + time switch ในตู้ DB-G (CT) / ไฟฉุกเฉินต่อไฟถาวรก่อนสวิตช์ (E-001 ข้อ 3a) / ไฟฉุกเฉินลาน EMH {sum(1 for e in P['E']['EM'] if e['level'] == 'deck')} ชุด แขวนแปข้าง high bay ห่างหน้า CW3 ≥ {P['E']['cw_rule']['clear']:.1f} ม. ตาม E-402", 56, 2.0, kind='note')
    rows = [[r['room'], r['name'], f"{r['area']:.0f}", r['type'], f"{r['n']}", f"{r['lux']}", f"{r['E']}", r['owner']] for r in P['E']['lighting'] if r['level'] in ('mezz', 'deck')]
    s.table(222, 60, [('ห้อง', 12, 'c'), ('ชื่อ', 38, 'l'), ('ตร.ม.', 12, 'c'), ('โคม', 10, 'c'), ('ชุด', 10, 'c'), ('เป้า lux', 14, 'c'), ('ได้ lux', 14, 'c'), ('งบ', 8, 'c')], rows, h=2.0, wrap=True)
    return s

def board_list(E):
    """MDB + every DB + control enclosures with their mount (calc_e board_fit)"""
    out = [dict(id='MDB', **E['mdb']['mount'])]
    for f in E['feeders']:
        out.append(dict(id=f['db'], **f['mount']))
        if f['ctrl_box']: out.append(dict(id=f['ctrl_box']['id'], **f['ctrl_box']['mount']))
    return out

def board_box(b, dmin=0.20):
    """plan box of a board body, drawn at least dmin deep (1.0 mm at 1:200) from the back face into the room"""
    x0, y0, x1, y1 = b['body']; bk, fr = b['back'], b['front']; d = fr - bk
    if abs(d) < dmin: fr = bk + math.copysign(dmin, d)
    if b['axis'] == 'x': y0, y1 = sorted((bk, fr))
    else: x0, x1 = sorted((bk, fr))
    return x0, y0, x1, y1

def draw_boards(s, V, BRD, placed):
    """R15-E1/E2: boards to scale on their walls (calc_e board_fit). R05 (MDB / CP-L / DB-L): tags outside the room's south wall with leaders,
    the leaders reserved so later tags keep clear of them."""
    for b in BRD:
        x0_, y0_, x1_, y1_ = board_box(b); pts_ = [(x0_, y0_), (x1_, y0_), (x1_, y1_), (x0_, y1_)]
        V.pline(pts_, 'MED', True); V.fill([pts_[0], pts_[1], pts_[2]] if b['axis'] == 'x' else [pts_[0], pts_[2], pts_[3]], 0.0)
        q = V.P(((x0_ + x1_) / 2, (y0_ + y1_) / 2)); w_ = text_size(b['id'], 2.0, True)[0]
        if b['room'] == 'R05':
            dx_ = V.P((0, 88.5))[0] - q[0] - 1.5 - w_ / 2
            dys = {'MDB': (2.0, 2.6, 3.4), 'CP-L': (1.0, 1.6, 0.0), 'DB-L': (-2.4, -3.0, -1.8)}.get(b['id'], (0.0, 2.4, -2.4))      # tags stacked clear of the R05 outlet tag row
            qt = place(s, q, b['id'], 2.0, placed, [(dx_, d_) for d_ in dys] + [(dx_ - 3, d_) for d_ in dys], bold=True, kind='tag')
            e0 = (qt[0] + w_ / 2 + 0.5, qt[1] + 0.2); e1 = (min(V.P(p_)[0] for p_ in pts_) - 0.3, q[1])
            s.line(e0, e1, 'XTHIN'); placed.append((e0[0], min(e0[1], e1[1]) - 0.4, e1[0], max(e0[1], e1[1]) + 0.4))
        else: place(s, q, b['id'], 2.0, placed, [(0, 4.2), (7, 4.2), (-7, 4.2), (0, 7.5), (0, -3.6), (8, 0), (-8, 0)], bold=True, kind='tag')
        if b['id'] != 'MDB': s.tag('db', b['id'])

def e301(P):
    s, V = plan_sheet('E-301', 'ผังเต้ารับ แอร์ ตู้ไฟ ชั้นล่าง')
    E = P['E']
    O = [o for o in E['outlets'] if o['level'] == 'ffl']
    ac_ = E['acall']; al_ = E['alarm']
    FANS = [('EF', f_['at']) for f_ in E['ef']] + [('CF', c_) for c_ in E['cf']] + [('RG', E['cf_sw'])]
    ELV = [('CU', ac_['cu']), ('CB', ac_['pull']), ('CB', ac_['reset']), ('CL', ac_['over']), ('CR', ac_['rep']), ('AP', al_['at'])]
    placed = base(s, V, P, occupy=[o['at'] for o in O] + [o['at'] for o in E['loads'] if o['id'] not in ('EF', 'CF')] + [f['at'] for f in E['feeders']] + [E['mdb']['at']] + [p_ for _, p_ in FANS + ELV], outside=('R07',))
    placed.append((224, 0, 420, 96))       # notes block
    for o in O: q = V.P(tuple(o['at'])); sym(s, q, 'OUT'); placed.append((q[0] - 1.5, q[1] - 1.5, q[0] + 1.5, q[1] + 1.5))
    # fans (each one), emergency call, alarm panel: symbols first so the tags keep clear of them
    for k_, p_ in FANS + ELV: q = V.P(tuple(p_)); sym(s, q, k_); placed.append((q[0] - 1.8, q[1] - 1.8, q[0] + 1.8, q[1] + 1.8))
    BRD = board_list(E)
    for b in BRD: x0_, y0_, x1_, y1_ = board_box(b); qa, qb = V.P((x0_, y0_)), V.P((x1_, y1_)); placed.append((min(qa[0], qb[0]) - 0.4, min(qa[1], qb[1]) - 0.4, max(qa[0], qb[0]) + 0.4, max(qa[1], qb[1]) + 0.4))
    draw_boards(s, V, [b for b in BRD if b['room'] == 'R05'], placed)     # R15-E2: R05 tags + leaders first, the R05 / R06 outlet tags keep clear of them
    ckt_labels(s, V, P, O, placed)
    placed.append((136, 20, 232, 96))      # legend block
    for o in E['loads']:
        if o['id'] in ('EF', 'CF'): continue
        q = V.P(tuple(o['at'])); s.circle(q, 1.0, 'MED', fillc='#000'); placed.append((q[0] - 1.6, q[1] - 1.6, q[0] + 1.6, q[1] + 1.6))
    # outdoor service circuits L21-L23 (WIRE: on wall B above the drain, then IMC buried -0.50) + AP-1 signal / call cables (VENT, own conduit)
    for c in E['circuits']:
        if c.get('route'): V.pline([tuple(p_) for p_ in c['route']], 'WIRE')
    V.pline([tuple(p_) for p_ in al_['route']], 'VENT'); V.pline([tuple(p_) for p_ in al_['route_blw']], 'VENT')   # AP-1 branch to the blower low-air pressure switch
    for f_ in E['ef']:                                  # R07 low-profile ceiling fan: duct (double line) above the ceiling to wall B
        if f_.get('duct'):
            r_ = f_['duct']['route']; [V.pline([(p_[0], p_[1] + d_) for p_ in r_], 'THIN') for d_ in (-0.05, 0.05)]
    for r_ in ac_['routes']: V.pline([tuple(p_) for p_ in r_], 'VENT')
    ex = al_['exc']; V.pline([(ex[0], ex[1]), (ex[2], ex[1]), (ex[2], ex[3]), (ex[0], ex[3])], 'XTHIN', True)
    for a in E['ac']:
        cs = [c for c in E['circuits'] if a['id'] in c['desc']]
        for c in cs:
            q = V.P(tuple(c['pts'][0])); sym(s, q, 'AC'); placed.append((q[0] - 1.9, q[1] - 1.9, q[0] + 1.9, q[1] + 1.9)); s.tag('circuit', code(c))
            place(s, q, code(c), 2.0, placed, [(0, -4.2), (0, -7.4), (5.0, -4.2), (-5.0, -4.2), (0, -11.0)], kind='tag')
        ys = [c['pts'][0][1] for c in cs]
        q = V.P((cs[0]['pts'][0][0], (ys[0] + ys[-1]) / 2))
        place(s, q, f"{a['id']} {a['units']} x {a['btu_each'] // 1000}k BTU (งบ {a['owner']}) @{(ys[-1] - ys[0]) / max(1, len(ys) - 1):.2f} ม.", 2.0, placed, ([(5.0, -8.4)] if ys[0] > 100 else []) + [(0, -8.4), (-26, -8.4), (26, -8.4), (0, -11.6)], kind='tag')
    draw_boards(s, V, [b for b in BRD if b['room'] != 'R05'], placed)
    # R11-E02: main feeder routes MDB -> DB as computed (calc_e 3D routes, clash-checked): R05 -> R01 / R02 lanes y 87.48-88.18 +3.25, F2 along
    # wall B +3.25, F3 / F4 (R11-A17) up to +6.40 at x 13.90 / 13.80 over the mezz (headroom >= 2.10), back to wall B +5.80 past the mezz; none in a toilet ceiling void
    FD = {f['db']: f for f in E['feeders']}
    FROUTE = ('DB-G', 'DB-ACG', 'DB-E', 'DB-ACE'); ftxt = []
    for i, db in enumerate(FROUTE):
        f = FD[db]; pts = [tuple(p_) for p_ in f['route']]
        V.pline(pts, 'CENTER')
        k_ = max(range(len(pts) - 1), key=lambda j: math.dist(pts[j], pts[j + 1]))
        q = V.P(((pts[k_][0] + pts[k_ + 1][0]) / 2, (pts[k_][1] + pts[k_ + 1][1]) / 2 + (0.0 if i < 2 else (i - 2) * 3.0)))
        place(s, q, f"F{i + 1}", 2.0, placed, [(-3, 0), (3, 0), (-6, 0), (6, 0), (0, 2.2), (0, -2.2), (-3, 2.2), (-3, -2.2), (-9, 0)], bold=True, kind='tag')
        ftxt.append(f"F{i + 1} {db} NYY 4x{f['cable']}+G{f['gnd']} EMT {f['conduit']}\" {f['L']:.0f} ม.")
    def lead(q0, txt, cands, **kw):                  # R10-E06: yard labels kept off the route / outline lines, with a leader to the item
        q = place(s, q0, txt, 2.0, placed, cands, **kw); w = text_size(txt, 2.0, kw.get('bold', False))[0]
        if abs(q[1] - q0[1]) <= 2.6: end = (q[0] - w / 2 - 0.5 if q0[0] < q[0] else q[0] + w / 2 + 0.5, q[1])
        else:                                         # to the label's near end (keeps the leader short and off neighbouring text)
            ex_ = q[0] if abs(q0[0] - q[0]) < w / 2 else (q[0] - w / 2 + 1.0 if q0[0] < q[0] else q[0] + w / 2 - 1.0)
            end = (ex_, q[1] + (1.6 if q0[1] > q[1] else -1.4))
        s.line(q0, end, 'XTHIN'); return q
    ex = al_['exc']; qa, qb = V.P((ex[0], ex[1])), V.P((ex[2], ex[3]))
    exb = (min(qa[0], qb[0]) - 0.5, min(qa[1], qb[1]) - 0.5, max(qa[0], qb[0]) + 0.5, max(qa[1], qb[1]) + 0.5); placed.append(exb)
    yard_rt = [c['route'] for c in E['circuits'] if c.get('route')] + [al_['route']]
    for r_ in yard_rt:                                # the buried runs beyond wall B: keep labels off them
        for a_, b_ in zip(r_[:-1], r_[1:]):
            if max(a_[0], b_[0]) < 16.9: continue
            pa, pb = V.P(tuple(a_)), V.P(tuple(b_)); placed.append((min(pa[0], pb[0]) - 0.6, min(pa[1], pb[1]) - 0.6, max(pa[0], pb[0]) + 0.6, max(pa[1], pb[1]) + 0.6))
    YC = [(dx, dy) for dy in (-6, -9, -12, -15) for dx in (0, 12, -12, 24, -24, 36, -36)]
    for o in E['loads']:
        if o['id'] not in ('EFP', 'BLW'): continue
        q0 = V.P(tuple(o['at'])); cc = E['circuits'][o['ckt'] - 1]; s.tag('circuit', code(cc))
        cands = [(dx, (exb[1] - q0[1]) + dy + 2) for dy in (-3, -6) for dx in (-14, -20, -26, -32)] if o['id'] == 'EFP' else [((exb[2] - q0[0]) + dx, dy) for dx in (16, 22, 28) for dy in (-4, -7, -10, -2)]
        lead(q0, f"{o['id']} {o['kw']} kW ({o['owner']}) {code(cc)}", cands, kind='tag')
    tw_ = text_size('ขอบเขตขุดถังบำบัด', 2.0)[0]          # inside the dig outline, clear of the outline and the sump / blower runs
    s.text(exb[0] + 1.5 + tw_ / 2, exb[3] - 3.0, 'ขอบเขตขุดถังบำบัด', 2.0, ha='c', va='m', kind='note')
    for o in E['loads']:
        if o['id'] in ('EFP', 'BLW'): continue
        q = V.P(tuple(o['at'] if o['id'] not in ('EF', 'CF') else (o.get('pts') or [o['at']])[-2]))
        if o['id'] == 'EF': q = V.P((14.0, 98.6))       # label in R10 above the stalls (fans themselves on wall B)
        cc = [E['circuits'][o['ckt'] - 1]]
        cd = (' ' + code(cc[0])) if cc else ''
        if cc: s.tag('circuit', code(cc[0]))
        t_ = f"{o['id']} {o['kw']} kW ({o['owner']}){cd}"; w_ = text_size(t_, 2.0)[0]
        c0_ = [(0, 3.4), (0, -3.4), (12, 0), (0, 6.8), (0, -6.8), (14, 4), (14, -4), (0, 10), (0, -10), (-12, 0), (-14, 4), (-14, -4)]
        def _free(dx, dy):
            b_ = (q[0] + dx - w_ / 2 - 0.4, q[1] + dy - 1.6, q[0] + dx + w_ / 2 + 0.4, q[1] + dy + 1.8)
            return not any(not (b_[2] < b[0] or b_[0] > b[2] or b_[3] < b[1] or b_[1] > b[3]) for b in placed)
        if not any(_free(*c_) for c_ in c0_):       # R27-E1: all near spots taken (e.g. GATE under the R05-R07 leaders): nearest free spot + leader
            g_ = sorted(((dx, dy) for dx in np.arange(-30, 30.1, 1.0) for dy in np.arange(-16, 16.1, 1.0) if abs(dy) >= 3.0), key=lambda c_: math.hypot(*c_))
            c_ = next((c_ for c_ in g_ if _free(*c_)), None)
            if c_ is not None:
                qt_ = place(s, q, t_, 2.0, placed, [c_], kind='tag')
                s.line((q[0], q[1] + (0.9 if qt_[1] > q[1] else -0.9)), (qt_[0], qt_[1] + (-1.4 if qt_[1] > q[1] else 1.6)), 'XTHIN'); continue
        place(s, q, t_, 2.0, placed, c0_, kind='tag')
    s.view_title(26, 104, 'ผังเต้ารับ จุดไฟแอร์ ตู้ไฟ ชั้นล่าง', '1:200', num='1'); s.north(116, 104, ang=-90, r=5.0); s.scale_bar(26, 92, 200)
    for k_, (p_, t_) in enumerate(((E['ud_sleeve']['at_out'][0], 'ปลอก IMC L21'), (E['ud_sleeve']['at_out'][-1], f"ปลอก IMC {E['ud_sleeve']['n_out'] - 1 + E['ud_sleeve']['n_sig']} ท่อ L22 L23 AP-1"))):
        q0 = V.P(tuple(p_)); w_ = text_size(t_, 2.0)[0]; lead(q0, t_, [(w_ / 2 + 2.5, dy) for dy in (-14, -17, -20)] + [(dx, dy - 8) for dx, dy in YC], kind='note')   # leader drops just beside the buried runs
    q = V.P(tuple(al_['at'])); place(s, q, 'AP-1', 2.0, placed, [(0, 3.6), (6.0, 3.6), (-6.0, 3.6), (6.0, 0), (0, 6.5), (0, -3.6)], bold=True, kind='tag')
    legend(s, 140, 94, keys=('OUT', 'AC', 'DB', 'EF', 'CF', 'RG', 'LW'))
    legend(s, 140, 59, keys=('CB', 'CL', 'CR', 'CU', 'AP', 'LS'), title=False)
    us = E['ud_sleeve']; SL = us['sleeves']; ng = 4; nr = -(-len(SL) // ng)       # table 2: y of every sleeve (R10-E02), 4 groups side by side
    s.text(26, 86.0, f"ตาราง 2 ปลอก IMC ลอดรางหลัง x {us['x'][0]:.2f}-{us['x'][1]:.2f}: y ศูนย์กลาง / ห่างขอบฐานราก (ม.)", 2.0, bold=True, kind='title')
    rows_ = []
    for i in range(nr):
        r_ = []
        for g in range(ng):
            j = g * nr + i
            r_ += [SL[j]['ckt'], f"{SL[j]['y']:.2f}", f"{SL[j]['clr']:.2f}"] if j < len(SL) else ['', '', '']
        rows_.append(r_)
    s.table(26, 84.5, [('วงจร', 9.5, 'c'), ('y', 10.5, 'c'), ('ห่าง', 8, 'c')] * ng, rows_, h=2.0)
    x0, y0 = 30, 30                                            # detail: circuits under the rear U-drain (section across the drain, 1:20)
    k = 50.0 / 1.0
    def P2(x, z): return (x0 + (x - us['x'][0] + 0.6) * k / 2.5, y0 + (z + 0.8) * k / 2.5)
    s.line(P2(us['x'][0] - 0.6, 0.20), P2(us['x'][0], 0.20), 'MED'); s.line(P2(us['x'][1], 0.20), P2(us['x'][1] + 0.6, 0.20), 'MED')
    s.pline([P2(us['x'][0], 0.20), P2(us['x'][0], us['base']), P2(us['x'][1], us['base']), P2(us['x'][1], 0.20)], 'THICK')
    s.pline([P2(us['x'][0] + 0.10, 0.20), P2(us['x'][0] + 0.10, us['base'] + 0.10), P2(us['x'][1] - 0.10, us['base'] + 0.10), P2(us['x'][1] - 0.10, 0.20)], 'MED')
    for dx in (-0.12, 0.0, 0.12): s.circle(P2((us['x'][0] + us['x'][1]) / 2 + dx, us['crown'] - 0.0165), 0.66, 'MED')
    s.line(P2(us['x'][0] - 0.6, us['crown'] - 0.0165), P2(us['x'][1] + 0.6, us['crown'] - 0.0165), 'CENTER')
    xr_ = us['x'][1] + 0.65; cx_ = (us['x'][0] + us['x'][1]) / 2
    for zt, (px_, pz_), t_ in ((0.20, (us['x'][1] + 0.6, 0.20), 'ลาน +0.20'),
                               (-0.035, (us['x'][1] - 0.10, us['il'][1]), f"ท้องราง {us['il'][1]:+.2f} ต่ำสุด (SN-103 {us['il'][0]:+.2f} ถึง {us['il'][1]:+.2f})"),
                               (-0.27, (us['x'][1], us['base']), f"ใต้พื้นราง {us['base']:+.2f} (ต่ำสุด)"),
                               (-0.505, (cx_ + 0.12, us['crown']), f"IMC Ø 1\" หลังท่อ {us['crown']:+.2f}")):
        a_ = P2(px_, pz_); b_ = P2(xr_, zt); s.line(a_, (b_[0] - 0.5, b_[1]), 'XTHIN'); s.text(b_[0], b_[1], t_, 2.0, va='m', kind='note')
    s.text(x0, y0 - 5, f"ขยาย 1: สายลอดรางระบายน้ำหลังอาคาร (x {us['x'][0]:.2f}-{us['x'][1]:.2f})", 2.0, bold=True, kind='note')
    s.para(x0, y0 - 9, f"IMC Ø 1\" 1 ท่อ/วงจร {us['n']} ท่อ ยาว {us['L']:.2f} ม. หลังท่อ {us['crown']:+.2f} ใต้พื้นราง ≥ 0.15 ทรายหุ้ม 0.10 บุชชิ่ง + อุดกันน้ำ / ห้ามวางบนฐานราก: y ตามตาราง 2 ห่างขอบฐานราก ≥ {us['cap_clr']:.2f} (ต่ำสุด {us['clr_min']:.2f})", 108, 2.0, kind='note')
    efd = next(f_ for f_ in E['ef'] if f_.get('duct')); efw = [f_ for f_ in E['ef'] if f_['mount'] == 'wall']; ie = al_['in_exc']; h_ = ac_['h']; st_ = al_['strut']
    _fr = {f_['db']: f_['route3'] for f_ in E['feeders'] if f_.get('route3')}                 # R11-A17: F3 / F4 riser x, run over the mezz, jog to wall B
    f3r, f4r = _fr['DB-E'][6], _fr['DB-ACE'][6]; f3j, f4j = _fr['DB-E'][7], _fr['DB-ACE'][7]; f3z = _fr['DB-E'][9][2]
    notes(s, 226, 96, ['หมายเหตุ', '1. จุดแอร์: isolator 3 เฟส IP65 ข้างคอยล์ร้อน (E-103) / 2. จุดดำ = จุดต่อโหลดอื่น',
        f"3. สายป้อน F1-F4 (เส้นยาว-จุด) NYY ใน EMT ไม่ผ่านฝ้าห้องน้ำ: ออก R05 +3.25 → R01 / R02 y 87.48-88.18 +4.10 / F2 เลียบผนัง B x 16.30 / F3 F4 x {f3r[0]:.2f} / {f4r[0]:.2f} +{f3r[2]:.2f} เหนือชั้นลอย (ใต้ท่อ {E['clash']['head']['mezz']['min']:.2f} ม. ≥ {E['clash']['head']['rule']:.2f}) → ผนัง B +{f3z:.2f} / ตรวจชน 3 มิติ ว่าง ≥ {E['clash']['worst']['member']:.2f} ม. (E-101)",
        f"4. ลอดรางหลัง: ปลอก IMC 1\" {us['n']} ท่อ (ขยาย 1 ตาราง 2) / สายภายนอก NYY + G ใน IMC 1\" (E-102)",
        f"5. EF {len(E['ef'])} ตัว (L20) 10 ACH ลบ.ม./ชม.: " + ' / '.join(f"{f_['room']} {f_['q']:.0f}" for f_ in E['ef']) + f" / R09-R11 ผนัง B +{efw[0]['z']:.2f} / R07 ติดฝ้า + ท่อลม Ø 100 {efd['duct']['L']:.1f} ม. +{efd['duct']['z'][0]:.2f} ({efd['duct']['dp']:.0f} Pa SN-101) / time switch DB-L / CF 6 ตัว",
        f"6. เรียกฉุกเฉิน R07: ปุ่มข้างโถ {h_['button']:.2f} / ปลายสายดึง {h_['pull']:.2f} / ปุ่มยกเลิก {h_['reset']:.2f} ม. / ไฟ+เสียงเหนือ D05 + เคาน์เตอร์ / 24 V จาก L ถาวร {code(ckt_of(P, ac_['ckt']))} (3 x 2.5) + ฟิวส์ {ac_['fuse_A']} A / 2C 1.0 EMT 1/2\" {ac_['L']:.0f} ม.",
        f"7. AP-1 ผนัง R03 หลังเคาน์เตอร์ สูง {al_['z']:.2f} ม. 24 V แบตเตอรี่ จาก {code(ckt_of(P, al_['ckt']))} / สัญญาณ 2 x 2C 1.0 ท่อ 1\" {al_['L']:.0f} ม. เหนือฝ้า R03 (C1 +4.20) ที่ +{al_['route3'][1][2]:.2f} → R01 +4.35 / สาขา y {al_['blw'][1]:.2f} ถึง blower",
        f"8. นอกผนัง B: strut x {st_['x']:.2f} " + ' '.join(f"{nm_} +{st_['z'][k_]:.2f} ลงที่ y {st_['ys'][k_]:.2f} /" for k_, nm_ in (('PUMP', 'L21'), ('BLW', 'L23'), ('AL', 'AP-1'), ('EFP', 'L22'))) + f" ใต้ช่อง EF +2.80 ท่อ R07 / VTR +3.40 / ร่อง -0.50: AP-1 x {al_['trench_x'][0]:.2f} L22 x {al_['trench_x'][1]:.2f} (รั้ว {al_['fence']:.2f}) L23 y {al_['trench_y']:.2f} / ในเขตขุด L22 {ie['EFP']:.2f} AP-1 {ie['AL']:.2f} ม. บนดินถมบดอัด 95 %"], w=118)
    s.para(140, 23.5, f"9. เต้ารับ +0.30 บนผนังทึบ W1 W2 / เปลือก ห่าง ≤ 0.30 (สูงสุด {max(o['face'] for o in E['outlets'] if 'face' in o):.2f}) ไม่บนกระจก G1 G2 แนวเปิด / พ้นบันไดวน + 0.30 และประตู / ชั้นลอย R21: ผนัง B + กล่องพื้น FB (E-402)", 82, 2.0, kind='note')
    s.ref('E-103')
    return s

def ext_tags(s, V, P, placed, what='EM'):
    """R16-E1: one circuit tag for all exterior units (bulkheads / DLX battery packs, all L1) + the photocell head PC-S (E-201 / E-401)."""
    E = P['E']; X = E.get('ext_exit')
    if not X: return
    us = X['units']; ck = X['ckt']
    pc = X.get('photocell')
    if pc:
        qp = V.P(tuple(pc['at'])); sym(s, qp, 'PCS')
        txt_ = f"PC-S เสา {pc['col']} +{pc['z']:.2f} หันทิศเหนือ / {ck} {X['cable'].split(' (')[0]}: EMB DLE BH ภายนอกทุกจุด"
        qe = (qp[0] + 6, qp[1] + 7); w_ = text_size(txt_, 2.0)[0]
        leader(s, qp, qe, txt_, ha='l', mask=True); placed.append((qe[0], qe[1] - 1.6, qe[0] + w_ + 1.4, qe[1] + 1.8)); placed.append((qp[0] - 1.6, qp[1] - 1.6, qp[0] + 1.6, qp[1] + 1.6))

def entry_runs(s, V, P, placed):
    """R17-E2: L1 (PC) and PC-S home runs CP-L -> R01 -> envelope entry EP-1 (one weatherproof sleeve in the WL5 head panel above G1) -> walkway
    (L1 to the junction box on the DLX line, PC-S to its column). E-201 / E-401."""
    X = P['E'].get('ext_exit') or {}; ep = X.get('entry')
    if not ep: return
    V.pline([tuple(p_) for p_ in ep['l1_route']], 'WIRE')
    if ep.get('pc_route'): V.pline([tuple(p_) for p_ in ep['pc_route']], 'VENT')
    q = V.P((ep['x'], ep['y'])); s.rect(q[0] - 1.1, q[1] - 1.1, 2.2, 2.2, 'MED'); s.line((q[0] - 1.1, q[1] - 1.1), (q[0] + 1.1, q[1] + 1.1), 'THIN'); s.line((q[0] - 1.1, q[1] + 1.1), (q[0] + 1.1, q[1] - 1.1), 'THIN')
    qj = V.P(tuple(ep['jb'])); s.fill([(qj[0] - 0.8, qj[1] - 0.8), (qj[0] + 0.8, qj[1] - 0.8), (qj[0] + 0.8, qj[1] + 0.8), (qj[0] - 0.8, qj[1] + 0.8)], 0.0)
    placed.append((q[0] - 1.4, q[1] - 1.4, q[0] + 1.4, q[1] + 1.4)); placed.append((qj[0] - 1.0, qj[1] - 1.0, qj[0] + 1.0, qj[1] + 1.0))
    ck = X.get('ckt', 'L1'); w18 = ep['w1_18']
    txt_ = f"{ep['id']} ปลอกกันน้ำ Ø {ep['sleeve']}\" แผง WL5 +{ep['z']:.2f} ({ck} + PC-S)"
    w_ = text_size(txt_, 2.0)[0]
    for dx_, dy_ in [(-29, 10.2), (-14, 9), (-18, 12), (-14, -9), (-24, 9)]:
        qe = (q[0] + dx_, q[1] + dy_); bx_ = (qe[0] - w_ - 1.4, qe[1] - 1.6, qe[0] - 0.6, qe[1] + 1.8)
        if not any(not (bx_[2] < b[0] or bx_[0] > b[2] or bx_[3] < b[1] or bx_[1] > b[3]) for b in placed): break
    leader(s, q, qe, txt_, ha='r', mask=True); placed.append(bx_)
    qw = V.P((w18['x'][0], w18['y'])); s.circle(qw, 0.6, 'THIN', fillc='#000')                          # R05 wall crossing W1-18

def ep_note(P, kind='EMB'):
    """R17-E2/E3: one-line note for E-201 / E-401 (entry point EP-1 + the C011 pair count)"""
    X = P['E'].get('ext_exit') or {}; ep = X.get('entry')
    if not ep: return ''
    n_ = sum(1 for u in X['units'] if u['kind'] == 'EMB'); w18 = ep['w1_18']; pc = X.get('photocell') or {}
    return (f"{X['ckt']} + PC-S เข้าอาคารจุดเดียว {ep['id']} (กรอบกากบาท): ปลอกเหล็กอาบสังกะสี Ø {ep['sleeve']}\" ผ่านแผงอลูมิเนียมคอมโพสิต WL5 เหนือหัวกระจก G1 (+{ep['head']:.2f}) "
            f"y {ep['y']:.2f} ศก. +{ep['z']:.2f} ใต้ท้องริบบิ้น +{ep['soffit']:.2f} ครอบยาง EPDM ซีลกันน้ำสองด้าน + drip loop / ห้ามยึดหรือเจาะกระจก G1 และ RHS ริบบิ้น / "
            f"ใน R01 EMT ½\" x 2 +{w18['z']:.2f} ผ่านผนัง {w18['wall']} (ปลอก + อุดกันไฟ) ขึ้นด้านบน CP-L / นอกอาคาร {X['ckt']} ถึงกล่องต่อสาย JB (สี่เหลี่ยมทึบ) แนว DLX / "
            f"PC-S (เส้นประถี่) x {pc['route'][1][0]:.2f} ถึงเสา {pc.get('col', '-')} / เสา C011 มี {kind} 2 ชุด (บันได ST2 + ทางลาด RP1) แสดงเยื้องพร้อมเส้นชี้ รวม {kind} {n_} ชุด") if pc else ''

def col_pairs(s, V, items, kind, placed, label):
    """R17-E3: two units on one column (C011: stair-side web + ramp flange) drawn side by side off the column with leaders to their true points,
    tagged 'EMB x 2 (C011)' so the plan count reads every unit. Returns the ids drawn (skip them in the normal loop)."""
    by = collections.defaultdict(list)
    for it in items:
        if it.get('col'): by[it['col']].append(it)
    done = set()
    for col, us in by.items():
        if len(us) < 2: continue
        qs = [V.P(tuple(u['at'])) for u in us]; qc = (sum(q_[0] for q_ in qs) / len(qs), sum(q_[1] for q_ in qs) / len(qs))
        tag = f"{label} x {len(us)} ({col})"; wt = text_size(tag, 2.0)[0]; n = len(us); sp = 4.4
        def boxes_(dx_, dy_, how):
            c0 = (qc[0] + dx_, qc[1] + dy_); xs_ = [c0[0] + (i - (n - 1) / 2) * sp for i in range(n)]
            bx_ = (min(xs_) - 2.0, c0[1] - 1.2, max(xs_) + 2.0, c0[1] + 1.2)
            tb_ = (min(xs_) - 2.6 - wt - 0.4, c0[1] - 1.4, min(xs_) - 2.2, c0[1] + 1.6) if how == 'left' else \
                  (c0[0] - wt / 2 - 0.4, c0[1] + 1.4, c0[0] + wt / 2 + 0.4, c0[1] + 4.6) if dy_ > 0 else (c0[0] - wt / 2 - 0.4, c0[1] - 4.6, c0[0] + wt / 2 + 0.4, c0[1] - 1.4)
            return c0, xs_, bx_, tb_
        for dx_, dy_, how in [(-6.5, 7.0, 'left'), (-6.5, -7.0, 'left'), (-13.0, 7.5, 'above'), (-9.0, -8.0, 'above'), (9.0, -8.0, 'above')]:
            c0, xs_, bx_, tb_ = boxes_(dx_, dy_, how)
            if not any(not (b_[2] < b[0] or b_[0] > b[2] or b_[3] < b[1] or b_[1] > b[3]) for b in placed for b_ in (bx_, tb_)): break
        for u, q_, xx in zip(sorted(us, key=lambda u_: V.P(tuple(u_['at']))[0]), sorted(qs), xs_):
            qq = (xx, c0[1]); s.circle(q_, 0.45, 'THIN', fillc='#000'); s.line(q_, (qq[0], qq[1] - math.copysign(0.9, dy_)), 'THIN'); sym(s, qq, kind)
            done.add(id(u))
        if how == 'left': s.text(tb_[2] - 0.2, c0[1], tag, 2.0, ha='r', va='m', mask=True, kind='note')
        else: s.text(c0[0], c0[1] + (2.0 if dy_ > 0 else -2.0), tag, 2.0, ha='c', va='b' if dy_ > 0 else 't', mask=True, kind='note')
        s.tag('count', tag); placed.append(bx_); placed.append(tb_)
    return done

def e401(P):
    s, V = plan_sheet('E-401', 'ผังไฟฉุกเฉิน ป้ายทางออก ถังดับเพลิง')
    E = P['E']
    placed = base(s, V, P, occupy=[it['at'] for k in ('EM', 'EX', 'FE') for it in E[k] if it['level'] == 'ffl'])
    ext_tags(s, V, P, placed, 'EM')
    entry_runs(s, V, P, placed)                                                                                 # R17-E2: L1 + PC-S home runs through EP-1
    emergency_items(s, V, P, 'ffl', placed, ext=2.2)
    for it in E['FE']:
        if it['kind'].startswith('CO2'): place(s, V.P(tuple(it['at'])), 'CO2', 2.0, placed, [(0, -4), (4.5, 0), (-4.5, 0), (0, 4)], bold=True, kind='tag')
    # R14-E7: one circuit tag per cluster (same circuit, same room, within ~6 m), so a unit far from its circuit's first tag is never read as the nearest tag's circuit
    ckt_labels(s, V, P, [dict(it, room=f"{it.get('room', '')}:{round(it['at'][1] / 6.0)}") for k in ('EM', 'EX') for it in E[k] if it['level'] == 'ffl' and it.get('room') != 'EXT'], placed, inroom=('R04', 'R10'))
    for o in P['openings']:
        if o['tag'] in ('D01', 'D02'):
            q = V.P(tuple(o['at'])); place(s, q, f"ทางออก {o['tag']}", 2.0, placed, [(13, 4.5), (-13, 4.5), (0, 7.5), (0, 10.5)], bold=True, kind='note')
    # R15-E3: D02 EM / EX feed (L ถาวร E1) from the EM on post RIB_P along the inner face of the inner ribbon RIB_E, over the D02 north jamb (E-402 B)
    rt = E['d02_mount']['route']; r_ = [V.P(tuple(p_)) for p_ in rt['route']]
    V.pline([tuple(p_) for p_ in rt['route']], 'WIRE'); s.circle(r_[-1], 0.5, 'THIN', fillc='#000')
    qm = ((r_[3][0] + r_[4][0]) / 2, (r_[3][1] + r_[4][1]) / 2); txt_ = f"{rt['src']['ckt'].split()[0]} EMT ½\" → D02 (B E-402)"
    w_ = text_size(txt_, 2.0)[0]
    for dx_, dy_ in [(-4, -5.5), (-4, -16), (4, -16), (-6, 9), (6, 9)]:
        qe = (qm[0] + dx_, qm[1] + dy_); ha_ = 'r' if dx_ < 0 else 'l'; bx_ = (qe[0] - w_ - 1.4, qe[1] - 1.6, qe[0] - 0.6, qe[1] + 1.8) if ha_ == 'r' else (qe[0] + 0.6, qe[1] - 1.6, qe[0] + w_ + 1.4, qe[1] + 1.8)
        if not any(not (bx_[2] < b[0] or bx_[0] > b[2] or bx_[3] < b[1] or bx_[1] > b[3]) for b in placed): break
    leader(s, qm, qe, txt_, ha=ha_, mask=True); placed.append(bx_)
    # R16-E1: legend raised beside the plan foot (8 keys incl. the exterior EMB / DLE / PC-S); the route table takes the exterior rows ท10-ท12
    s.view_title(26, 110, 'ผังไฟฉุกเฉิน ป้ายทางออก ถังดับเพลิง ชั้นล่าง', '1:200', num='1'); s.north(330, 250, ang=-90); s.scale_bar(26, 98, 200)
    legend(s, 140, 127.5, keys=('EM', 'EMH', 'EMB', 'DLE', 'EX', 'FE', 'PCS', 'LR'), dy=4.3)
    cnt = {k: collections.Counter(i['level'] for i in E[k]) for k in ('EM', 'EX', 'FE')}; kc = collections.Counter(e['kind'] for e in E['EM'])
    er = E['em_rule']; lx = E['em_lux']; d_ = lx['data']; cr_ = lx['crit']
    exc = sorted(e['room'] for e in E['EX'] if e['mount'] == 'ceiling' and not e['door'])
    notes(s, 226, 125, ['หมายเหตุ (กฎกระทรวงฉบับที่ 39)', f"1. ไฟฉุกเฉิน {len(E['EM'])} ชุด (ชั้นล่าง {cnt['EM']['ffl']} ชั้นลอย {cnt['EM']['mezz']} ลาน {cnt['EM']['deck']}) สำรอง 2 ชม. ชาร์จจาก L ถาวร (สายเส้นที่ 3 ของวงจรแสงสว่างในพื้นที่ THW 3 x 2.5 + G ต่อที่ขั้วออกเบรกเกอร์ก่อนคอนแทคเตอร์ / สวิตช์ห้อง E-001 ข้อ 3a) รหัสวงจรกำกับที่ตัวโคม / "
        f"EM {kc['EM']} ชุด ติดผนังทึบ เสา วงกบประตู (ห้ามติดบนกระจก G1 / G2) ใต้โคม 2.50 ม. จากพื้น ตัวโคม ≤ {er['body']:.2f} ม. ห้องมีฝ้า บนโคม ≤ ฝ้า - {er['top']:.2f} / พื้นที่โล่ง: EMH {kc['EMH']} ชุด แขวนแปข้าง high bay / ชั้นลอย: EMP {kc['EMP']} ชุด แขวนก้าน ตามตาราง E-001",
        f"2. ป้ายทางออก {len(E['EX'])} ชุด / ใต้ป้าย ≥ {er['head']:.2f} ม. จากพื้น / D01 แนบท้องริบบิ้น C4 (R03) / ทางเดิน {' '.join(exc)}: แนบฝ้าสองหน้าสูง ≤ {er['ex_h']['ceiling']:.2f} ม. / ลูกศรโถงผาบนผนัง W1-18 Edge บนผนังหน้าจั่ว",
        f"3. ถังดับเพลิง ABC 4 กก. {sum(1 for f in E['FE'] if f['kind'].startswith('ABC'))} ถัง + CO2 5 ปอนด์ 1 ถังหน้าห้องไฟฟ้า ไกลสุดถึงถัง ABC {E['fe_max_dist']} ม. (เกณฑ์ ≤ 45 ม.) สูงจากพื้น: หัวถังผนัง 1.50 ({next((f['z'] for f in E['FE'] if f['level'] == 'ffl' and f.get('mount') == 'wall'), 2.50):+.2f}) / ตะขอเสาราว 1.00 ({' / '.join(f"{f.get('post', '')} {f['z']:+.2f}" for f in E['FE'] if f['level'] in ('mezz', 'deck'))}) S-402 รูป 3",
        f"4. EM EX FE ทุกจุด: ติดผิวผนัง เสา หรือราว ห่าง ≤ {er['tol']:.2f} ม. / ห่างหน้าผนังปีน ≥ {E['cw_rule']['clear']:.1f} ม. (E-001 ข้อ 5) / ชั้นลอย ลาน ตาม E-402",
        '5. พื้นที่รวมไม่เกิน 2,000 ตร.ม. ไม่บังคับระบบสัญญาณเตือนเพลิงไหม้',

        f"6. ตรวจความส่องสว่างทางหนีไฟแบบจุด (EN 1838) ทุก {cr_['step']:.1f} ม. บนเส้นกึ่งกลาง ท1-ท9 ที่พื้น ท10-ท12 ภายนอกถึงลาน +0.20 บนผิวลูกนอน ชานพัก ทางลาด (EMB บนเสาแนว A + DLE ใน DLX) ไฟฉุกเฉินเท่านั้น MF {lx['mf']:.2f} บังด้วยผนัง ฝ้า พื้นชั้นลอย พื้นลาน: เฉลี่ย ≥ {cr_['avg']:.0f} lux ทุกจุด ≥ {cr_['min']:.0f} lux สูง/ต่ำ ≤ {cr_['ratio']:.0f} (ตารางซ้าย)",
        f"7. แนวกระจกหน้า G1 (10 มม. ไม่มีเสากลางกรอบ): ห้ามยึดอุปกรณ์บนกระจก / EM บนเสา RIB_P x -1.85 ด้านใน หรือผนังหน้าจั่วที่มุมกระจก / D02 (หัววงกบ {E['d02_mount']['head']:+.2f} ใต้ริบบิ้น): EM วงกบตั้งด้านเหนือ บนโคม ≤ {E['d02_mount']['em_z'][1]:+.2f} ถังดับเพลิงวงกบตั้งด้านใต้ ป้ายทางออกบาง {E['d02_mount']['ex_h']:.2f} ติดผิวในหัววงกบ บนป้าย {E['d02_mount']['ex_z'][1]:+.2f} (รายละเอียด A B แผ่น E-402) / สายป้อน D02: E1 EMT ½\" จาก EM เสา RIB_P ผิวในริบบิ้นใน (เส้นประในผัง) {E['d02_mount']['route']['L']:.0f} ม. ลงกล่อง T บนหัววงกบ ต่อรางโลหะติดผิวถึงป้าย (ไม่ร้อยท่อในโพรงวงกบ)"], w=118)
    X = E.get('ext_exit') or {}
    rows = [[r['id'], r['name'].replace('ทางเดิน S2 → ', 'S2 → ').replace('ชานพัก + ', ''), 'ภายนอก' if r.get('ext') else {'ffl': 'ชั้นล่าง', 'mezz': 'ชั้นลอย', 'deck': 'ลาน'}[r['level']], f"{r['L']:.1f}", f"{r['n']}", f"{r['min']:.1f}", f"{r['avg']:.1f}", f"{r['ratio']:.1f}",
             'ผ่าน' if r['avg'] >= cr_['avg'] and r['min'] >= cr_['min'] and r['ratio'] <= cr_['ratio'] else 'ไม่ผ่าน'] for r in lx['routes']]
    s.text(26, 87.5, 'ตารางตรวจความส่องสว่างไฟฉุกเฉินบนทางหนีไฟ (lux ที่พื้น / ผิวลูกนอน ทางลาด วิธีจุด)', 2.2, bold=True, kind='title')
    yb = s.table(26, 84.5, [('ทาง', 9, 'c'), ('เส้นทาง', 57, 'l'), ('ชั้น', 14, 'c'), ('ยาว ม.', 13, 'c'), ('จุด', 9, 'c'), ('ต่ำสุด', 13, 'c'), ('เฉลี่ย', 13, 'c'), ('สูง/ต่ำ', 14, 'c'), ('ผล', 12, 'c')], rows, h=2.0, rh=4.7)
    nm = ' / '.join(f"{r['id']} {r['avg']:.0f} lux ต่ำสุด {r['min']:.0f} Uo {r['uo']:.2f}" for r in X.get('normal', []))
    s.para(26, yb - 2.3, f"ข้อมูลโคม [ASSUMED ผู้รับจ้างส่งไฟล์โฟโตเมตริกยืนยันก่อนสั่งซื้อ ค่าฉุกเฉินปลาย 2 ชม.]: EM {d_['EM']['lm']} lm I คงที่ 0-{d_['EM']['g'][0]}° ถึง 0 ที่ {d_['EM']['g'][1]}° หน้าผนัง / "
           f"EMH {d_['EMH']['lm']:,} lm 0-{d_['EMH']['g'][0]}°/{d_['EMH']['g'][1]}° / EMP {d_['EMP']['lm']:,} lm 0-{d_['EMP']['g'][0]}°/{d_['EMP']['g'][1]}°"
           + (f" / EMB {d_['EMB']['lm']} lm 0-{d_['EMB']['g'][0]}°/{d_['EMB']['g'][1]}° ด้านหน้าเสา / DLE {d_['DLE']['lm']} lm 0-{d_['DLE']['g'][0]}°/{d_['DLE']['g'][1]}°"
              if X else ''), 152, 2.0, kind='note')
    if X:                                                                                                       # R16-E1: exterior normal lighting + L1 control beside the table
        nm = '\n'.join(f"{r['id']} เฉลี่ย {r['avg']:.0f} ต่ำ {r['min']:.0f} lux Uo {r['uo']:.2f}" for r in X['normal'])
        s.text(182, 87.5, 'แสงปกติภายนอก', 2.2, bold=True, kind='title')
        yx_ = s.para(182, 84, f"bulkhead {X['bh']['lm']:,} lm {X['bh']['W']} W IP65 (= EMB แบบ maintained) วิธีจุด MF 0.80 บนลูกนอน ชานพัก ทางลาด เป้า {X['normal'][0]['target']} lux Uo ≥ {X['uo_req']:.2f}\n{nm}\n"
               f"{X['ckt']}: photocell PC-S + time switch ใน CP-L ตั้งตัดหลังปิดทำการเท่านั้น ห้ามตัดในเวลาเปิดทำการ / แบตเตอรี่ EMB DLE ชาร์จจาก L ถาวร", 41, 2.0, kind='note')
        ep_ = X.get('entry'); n_ = sum(1 for u in X['units'] if u['kind'] == 'EMB')
        if ep_:                                                                                             # R17-E2/E3: entry point + C011 pair count (E-201 note 6)
            s.para(182, yx_ - 1.0, f"8. {ep_['id']} = จุดเข้าอาคาร {X['ckt']} + PC-S (E-201 หมายเหตุ 6) / C011 มี EMB 2 ชุด รวม {n_}", 41, 2.0, kind='note')
    s.ref('E-402')
    return s

def glass_details(s, P):
    """R13-E03: E-402 details A (plan: EM on a RIB_P post inside the G1 glass) and B (elevation: D02 frame with the exit sign on a bracket over the
    door head transom, EM on the north jamb, extinguisher on the south jamb). Not to scale; levels from E_calc."""
    E = P['E']; d2 = next(o for o in P['openings'] if o['tag'] == 'D02')
    ex = next(e for e in E['EX'] if e.get('door') == 'D02'); em = min((e for e in E['EM'] if e['level'] == 'ffl'), key=lambda e: math.hypot(e['at'][0] + 1.85, e['at'][1] - d2['at'][1] - d2['w'] / 2))
    fe = min(E['FE'], key=lambda f: math.hypot(f['at'][0] + 1.97, f['at'][1] - d2['at'][1] + d2['w'] / 2))
    rib = min((e for e in E['EM'] if 'RIB_P' in (e.get('face') or '')), key=lambda e: e['at'][1])
    def num(q, n): s.circle(q, 1.6, 'THIN', fillc='#fff'); s.text(q[0], q[1], str(n), 2.0, ha='c', va='m', bold=True, kind='sym')
    # ---- A: plan 1:10 (paper mm), interior to the right of the glass
    gx, yc = 30.0, 44.0
    s.line((gx, 30), (gx, 60), 'MED'); s.line((gx + 0.8, 30), (gx + 0.8, 60), 'MED')                          # G1 glass 8 mm in the frame line
    s.rect(gx + 8.25, yc - 3.75, 7.5, 7.5, 'THICK')                                                             # RIB_P SHS75 (centre 0.12 inside the glass)
    s.rect(gx + 7.65, yc - 4.35, 8.7, 8.7, 'THIN'); s.line((gx + 16.35, yc - 1.0), (gx + 17.0, yc - 1.0), 'THIN'); s.line((gx + 16.35, yc + 1.0), (gx + 17.0, yc + 1.0), 'THIN')
    s.rect(gx + 17.0, yc - 12.0, 8.0, 24.0, 'MED'); s.fill([(gx + 17.0, yc - 12.0), (gx + 21.0, yc - 12.0), (gx + 21.0, yc + 12.0), (gx + 17.0, yc + 12.0)], 0.0)
    num((gx - 3.0, 56.0), 1); num((gx + 12.0, yc + 7.2), 2); num((gx + 12.0, yc - 7.2), 3); num((gx + 21.0, yc + 15.0), 4)
    s.para(60, 62, f"1 กระจก G1 10 มม. ห้ามยึด / เจาะ\n2 เสา RIB_P SHS75 (x -1.85)\n3 แคลมป์รัดเสา เหล็กแบน 25 x 3 + M6 ไม่เจาะ ไม่เชื่อมเสา\n3a FE เสาเดียวกัน: แคลมป์ชุด 2 + ตะขอ หัวถัง {next((f["z"] for f in E["FE"] if f["level"] == "ffl" and f.get("mount") == "wall"), 2.50):+.2f} (FFL + 1.50)\n"
           f"4 EM ด้านในเสา ใต้โคม {rib['z']:+.2f} สาย L ถาวร EMT 1/2\" ตามเสา", 42, 2.0, kind='note')
    s.view_title(26, 19, 'A: EM บนเสา RIB_P (ผัง)', '-', num='A')
    # ---- B: elevation 1:60 from inside (north = right), FFL at y 25
    # R14-A: frame to the real head (A-602: ribbon soffit - 0.02), not +3.60; the head member spans door head .. frame head; the ribbon soffit above
    dm = E['d02_mount']; x0, y0, k = 116.0, 25.0, 1000.0 / 60; w = d2['w'] * k; hd = y0 + d2['h'] * k; gt = y0 + (dm['head'] - 1.0) * k; fr = 1.4
    s.line((x0 - 8, y0), (x0 + w + 6, y0), 'MED'); s.text(x0 - fr - 4.0, y0 + 1.2, 'FFL +1.00', 2.0, ha='r', va='b', kind='note')
    s.rect(x0 - fr, y0, fr, gt - y0, 'MED'); s.rect(x0 + w, y0, fr, gt - y0, 'MED'); s.rect(x0, hd, w, gt - hd, 'MED')             # jambs + head member (door head .. frame head)
    s.line((x0 + w / 2, y0), (x0 + w / 2, hd), 'THIN')                                                           # leaves meeting line
    so = gt + 0.02 * k; s.line((x0 - 8, so), (x0 + w + 6, so), 'THICK'); s.text(x0 + w / 2 - 3.0, so + 4.2, f"ท้องริบบิ้น {dm['head'] + 0.02:+.2f} / หัววงกบ {dm['head']:+.2f} (A-602)", 2.0, ha='c', va='b', kind='note')
    zb = (ex['zb'] - 1.0) * k + y0; zt = (ex['zt'] - 1.0) * k + y0
    s.rect(x0 + w / 2 - 5.5, zb, 11.0, zt - zb, 'MED'); s.fill([(x0 + w / 2 - 5.5, zb), (x0 + w / 2 + 5.5, zb), (x0 + w / 2 + 5.5, zt), (x0 + w / 2 - 5.5, zt)], 0.55)    # slim sign on the inside face of the head, to scale
    ez = (em['z'] - 1.0) * k + y0; eh = (em['zt'] - em['z']) * k; s.rect(x0 + w - 2.0, ez, 5.0, eh, 'MED'); s.fill([(x0 + w - 2.0, ez), (x0 + w + 0.5, ez), (x0 + w + 0.5, ez + eh), (x0 + w - 2.0, ez + eh)], 0.0)
    fz0 = y0 + 0.8 * k; fz1 = (fe['z'] - 1.0) * k + y0
    s.rect(x0 - fr - 3.4, fz0, 3.0, fz1 - fz0, 'MED'); s.line((x0 - fr - 0.4, fz1 - 2.5), (x0 - fr, fz1 - 2.5), 'THICK')
    # R15-E3: the E1 L-perm conduit (EMT 1/2") on the inner face of the inner ribbon, over the head, down the north jamb face to the EM; the sign fed
    # through the head-member hollow (hidden line)
    rt = dm['route']; ys_ = d2['at'][1] - d2['w'] / 2; ex_ = lambda y: x0 + (y - ys_) * k; ez_ = lambda z: y0 + (z - 1.0) * k; xl_ = x0 - 8.0
    r3 = rt['route3']; pts_ = []
    for a_, b_ in zip(r3[:-1], r3[1:]):
        if ex_(b_[1]) < xl_: continue
        if ex_(a_[1]) < xl_ <= ex_(b_[1]) and b_[1] != a_[1]:
            tt = (xl_ - ex_(a_[1])) / (ex_(b_[1]) - ex_(a_[1])); pts_.append((xl_, ez_(a_[2] + tt * (b_[2] - a_[2]))))
        elif not pts_: pts_.append((ex_(a_[1]), ez_(a_[2])))
        pts_.append((ex_(b_[1]), ez_(b_[2])))
    pts_[-1] = (pts_[-1][0], ez + eh); s.pline(pts_, 'WIRE'); s.circle(pts_[-1], 0.4, 'THIN', fillc='#000')
    # R16-E3: no conduit in the 25 x 25 frame hollow (EMT 1/2" cannot bend 90 deg into it): T conduit body on the jamb face + surface raceway on the head face
    tb_ = rt.get('t_body'); ch_ = rt.get('channel'); xt_ = pts_[-1][0]
    if tb_ and ch_:
        s.rect(xt_ - 0.9, ez_(tb_['z'][0]), 1.8, ez_(tb_['z'][1]) - ez_(tb_['z'][0]), 'THICK')
        xc0 = ex_(ch_['y'][0]); zc0, zc1 = ez_(ch_['z'][0]) - 0.3, ez_(ch_['z'][1]) + 0.3
        s.rect(xc0, zc0, xt_ - 0.9 - xc0, zc1 - zc0, 'MED'); s.fill([(xc0, zc0), (xt_ - 0.9, zc0), (xt_ - 0.9, zc1), (xc0, zc1)], 0.3)
        num((xt_ - 5.5, zb - 2.6), 6); s.line((xt_ - 4.4, zb - 1.5), (xt_ - 1.0, ez_(tb_['z'][0])), 'XTHIN')
    else:
        hm_ = (hd + gt) / 2; s.pline([(xt_ - 0.3, ez + eh), (xt_ - 0.3, hm_), (x0 + w / 2 + 5.5, hm_)], 'HIDDEN')
    num((xl_ - 2.4, pts_[0][1]), 5)
    num((x0 + w / 2 - 8.5, zb - 2.2), 1); num((x0 + w + 6.0, ez + 0.8), 2); num((x0 - fr - 6.0, (fz0 + fz1) / 2), 3); num((x0 + w + 4.5, hd - 9.0), 4)
    s.para(153, 62, f"1 ป้ายบาง {ex['h']:.2f} ผิวในหัววงกบ {ex['zb']:+.2f}..{ex['zt']:+.2f} โช้คด้านนอก\n"
           f"2 EM วงกบตั้งด้านเหนือ {em['z']:+.2f} ถึง {em['zt']:+.2f}\n3 ถังดับเพลิง ABC 4 กก. วงกบตั้งด้านใต้ หัวถัง {fe['z']:+.2f}\n"
           f"4 {dm['frame_req'].split(' (')[0]}\n5 {rt['src']['ckt'].split()[0]} L ถาวร EMT ½\" ผิวในริบบิ้น +{min(q_[2] for q_ in r3[3:-1]):.2f} (เหนือหัว {rt['z_over_head']:.2f}) ลงวงกบถึง T"
           + (f"\n6 ข้อต่อ T EMT ½\" {rt['t_body']['z'][0]:+.2f}..{rt['t_body']['z'][1]:+.2f} ลง EM / รางโลหะ 20 x 12 ผิวหัววงกบ {rt['channel']['L']:.2f} ม. เข้าข้างป้าย (ไม่ร้อยในโพรง)" if rt.get('t_body') else ' / ป้าย: เส้นประ ในโพรงหัววงกบ'), 68, 2.0, kind='note')
    s.view_title(104, 19, 'B: ประตู D02 รูปด้านจากภายใน', '-', num='B')

def emergency_items(s, V, P, lvl, placed, ext=None):
    """EM (by kind) / EX / FE symbols of one level + the escape-route centre lines of the illuminance check (dashed, labelled E1..)."""
    E = P['E']
    for r in E['em_lux']['routes']:
        if r['level'] != lvl: continue
        V.pline([tuple(p) for p in r['pts']], 'HIDDEN')
        q = V.P(tuple(r['pts'][-1] if r.get('ext') else r['pts'][0]))           # R16-E1: exterior routes tagged at the yard end (outside the building line)
        place(s, q, r['id'], 2.0, placed, [(0, 3.2), (0, -3.2), (3.5, 0), (-3.5, 0), (3.5, 3.2), (-3.5, 3.2), (3.5, -3.2), (-3.5, -3.2)] + ([(-4.5, 0), (4.5, 0), (-6, 3)] if r.get('ext') else []), bold=True, kind='tag')
    pair_ = col_pairs(s, V, [it for it in E['EM'] if it['level'] == lvl and it.get('kind') == 'EMB'], 'EMB', placed, 'EMB')    # R17-E3: C011 pair
    for k in ('EM', 'EX', 'FE'):
        for it in E[k]:
            if it['level'] != lvl or id(it) in pair_: continue
            q = V.P(tuple(it['at']))
            if k == 'FE' and any(e['level'] == lvl and math.hypot(e['at'][0] - it['at'][0], e['at'][1] - it['at'][1]) < 0.40 for e in E['EM']):   # R22-E1: FE beside EM on same post -> offset inward + leader
                q2 = V.P((it['at'][0] + 0.80, it['at'][1])); s.line(q, q2, 'XTHIN'); q = q2
            sym(s, q, it['kind'] if k == 'EM' else k, d=tuple(np.subtract(V.P(tuple(it['to'])), q)) if 'to' in it else None)
            if ext: placed.append((q[0] - ext, q[1] - ext, q[0] + ext, q[1] + ext))

def mezz_outlet_runs(s, V, P, placed):
    """R27-E3: R21 outlet circuit on the mezz plan: wall branch over the mezz (+6.40 run, drop on wall B, surface run +0.30 along wall B, WIRE)
    and the floor-box feed under the slab (R04 ceiling void, HIDDEN), FB tags, one leader note per branch."""
    E = P['E']; c = next(c for c in E['circuits'] if c.get('mz')); m = c['mz']; gy4 = P['gy']['4']
    w = [p_ for p_ in c['route3'] if p_[1] >= gy4 - 1e-6 and p_[2] > P['levels']['mezz']['z']]
    run = [(c['mz']['riser_x'], gy4)] + [tuple(p_[:2]) for p_ in w]
    V.pline(run, 'WIRE'); V.pline([tuple(p_[:2]) for p_ in c['tail']], 'WIRE')
    fb = [tuple(p_[:2]) for p_ in c['route3_fb']]; fb = [p_ for i_, p_ in enumerate(fb) if i_ == 0 or math.dist(p_, fb[i_ - 1]) > 1e-6]     # from DB-L (below the slab)
    V.pline(fb, 'HIDDEN')
    for pts in (run, [tuple(p_[:2]) for p_ in c['tail']], fb):
        for a_, b_ in zip(pts[:-1], pts[1:]):
            qa, qb = V.P(a_), V.P(b_); n_ = max(1, int(math.dist(qa, qb) / 1.5))
            for i_ in range(n_ + 1):
                t_ = i_ / n_; px_, py_ = qa[0] + (qb[0] - qa[0]) * t_, qa[1] + (qb[1] - qa[1]) * t_; placed.append((px_ - 0.5, py_ - 0.5, px_ + 0.5, py_ + 0.5))
    for o in E['outlets']:
        if o.get('mount') != 'floor': continue
        place(s, V.P(tuple(o['at'])), o['tag'], 2.0, placed, [(4.5, 0), (-4.5, 0), (0, 3.8), (0, -3.8), (5, 3.5), (-5, 3.5)], kind='tag')
    qa = V.P(((run[1][0] + run[2][0]) / 2, run[1][1])); qt = V.P((12.6, 92.6))
    t_ = f"{code(c)} EMT ½\" +{m['zh']:.2f} → ลงผนัง B → ติดผิว {m['zw']:+.2f}"; leader(s, qa, qt, t_, mask=True)
    w_ = text_size(t_, 2.0)[0]; placed.append((qt[0], qt[1] - 1.8, qt[0] + w_ + 1.5, qt[1] + 1.8))
    qa = V.P((fb[-2][0], (fb[-3][1] + fb[-2][1]) / 2 + 1.3)); qt = V.P((8.45, 91.6))
    t_ = f"{code(c)} ใต้พื้น ฝ้า R04 +{m['zv']:.2f} (หมายเหตุ R21)"; leader(s, qa, qt, t_, mask=True)
    w_ = text_size(t_, 2.0)[0]; placed.append((qt[0], qt[1] - 1.8, qt[0] + w_ + 1.5, qt[1] + 1.8))

def e402(P):
    s = Sheet('E-402', 'ผังเต้ารับ ไฟฉุกเฉิน ชั้นลอยและลาน bouldering', 'E', '1:100')
    E = P['E']
    def items(s, V, lvl):
        placed = stair_boxes(V, P)
        if lvl == 'deck': cw3_overlay(s, V, P, placed, what='EM EX FE')
        emergency_items(s, V, P, lvl, placed)
        for e in E['EX']:                             # R14-E1: deck sign fed from G5: EMT from the SF under the deck (dashed fitting) to the guard post
            if e['level'] != lvl or not e.get('route'): continue
            V.pline([tuple(p_) for p_ in e['route']], 'WIRE'); q = V.P(tuple(e['feed_from'])); s.rect(q[0] - 2.4, q[1] - 1.3, 4.8, 2.6, 'HIDDEN')
            placed.append((q[0] - 2.6, q[1] - 1.5, q[0] + 2.6, q[1] + 1.5))
            q2 = V.P(tuple(e['route'][-1])); s.circle(q2, 0.5, 'THIN', fillc='#000')
            r_ = [V.P(tuple(p_)) for p_ in e['route']]; qm = ((r_[0][0] + r_[1][0]) / 2, (r_[0][1] + r_[1][1]) / 2)
            leader(s, qm, (q[0] - 12, q[1] - 11), f"{e['ckt_label'].split()[0]} SF ใต้ลาน → EMT ½\" เสา {e.get('post', '')}", ha='r', mask=True)
        ckt_labels(s, V, P, [dict(it, room=None) for k in ('EM', 'EX') for it in E[k] if it['level'] == lvl], placed)
        O = [o for o in E['outlets'] if o['level'] == lvl]
        for o in O:
            q = V.P(tuple(o['at'])); sym(s, q, 'FB' if o.get('mount') == 'floor' else 'OUT'); placed.append((q[0] - 1.9, q[1] - 1.9, q[0] + 1.9, q[1] + 1.9))
        if lvl == 'mezz': mezz_outlet_runs(s, V, P, placed)
        ckt_labels(s, V, P, O, placed)
    upper_views(s, P, items, 'ผังไฟฟ้า')
    glass_details(s, P)
    yy = legend(s, 222, 92, keys=('OUT', 'FB', 'EM', 'EMH', 'EMP', 'EX', 'FE', 'LR'), dy=4.4)
    mt = {(m['type'], m['level']): m for m in E['mounts'] if m['type'] in ('EM', 'EMH', 'EMP')}; dk = [e for e in E['EM'] if e['level'] == 'deck']
    xd = next(e for e in E['EX'] if e['level'] == 'deck'); xm = next(e for e in E['EX'] if e['level'] == 'mezz')
    c3 = min(e['cw']['CW3'] for e in dk + [xd] + [f for f in E['FE'] if f['level'] == 'deck'])
    s.para(222, yy - 1, f"ป้ายวงจรแสดงที่จุดแรกของวงจร จุดอื่นในห้องเดียวกันต่อวงจรเดียวกัน (เต้ารับ R21 6 จุด วงจรเดียว ผนัง B 3 + FB 3) / ไฟฉุกเฉิน ป้ายทางออก ชาร์จจาก L ถาวร (สายเส้นที่ 3 ของวงจรแสงสว่างในพื้นที่ ต่อก่อนสวิตช์ / คอนแทคเตอร์ E-001 ข้อ 3a รหัสที่ตัวโคม) / แนวกระจก G1 รายละเอียด A B / "
           f"ลาน: EMH {len(dk)} ชุด แขวนแปข้าง high bay ใต้โคม {mt[('EMH', 'deck')]['z']:+.2f} ป้ายลูกศรบนเสาต่อจากเสาราวกันตก ใต้ป้าย {xd['zb']:+.2f} วงจร {xd['ckt_label'].split()[0]} จาก SF ใต้ลาน EMT ½\" ลอดใต้คานขอบลาน ขึ้นเสา {xd.get('post', '')} (เส้นในผัง 2) / ถังดับเพลิงบนเสาราว {' '.join(f.get('post', '') for f in E['FE'] if f['level'] in ('deck', 'mezz'))} แขวนเสาราว ห่างหน้า CW3 ≥ {c3:.2f} ม. (เกณฑ์ {E['cw_rule']['clear']:.1f}) / "
           f"ชั้นลอย: EM ผนัง B ใต้โคม {mt[('EM', 'mezz')]['z']:+.2f} EMP แขวนก้าน ใต้โคม {mt[('EMP', 'mezz')]['z']:+.2f} ป้ายลูกศรแขวนก้าน ใต้ป้าย {xm['zb']:+.2f} / ผลตรวจความส่องสว่าง ท7-ท9 ตาราง E-401", 112, 2.0, kind='note')
    notes(s, 186, 238, fb_note(P, full=True), w=38)
    s.ref('E-401')
    return s

def e501(P):
    s, V = plan_sheet('E-501', 'ระบบสายดิน ป้องกันฟ้าผ่า และมิเตอร์ย่อย')
    D.grids(s, V); D.envelope(s, V); D.columns(s, V, z=1.5, systems=('MAIN',))
    E = P['E']; g = E['grounding']; lp = E['lps']
    rods = lp['rods']
    for a, b in zip(rods, [rods[1], rods[3], rods[0], rods[2]]): pass
    ring = lp['ring'] + [lp['ring'][0]]
    for a, b in zip(ring[:-1], ring[1:]): V.line(tuple(a), tuple(b), 'HIDDEN')
    for r_ in rods: V.line(tuple(r_), (min(max(r_[0], -4.84), 16.86), r_[1]), 'MED')
    for r in rods:
        q = V.P(tuple(r)); sym(s, q, 'GR')
        if r[0] < 0: s.text(q[0] + 2.0, q[1] + 1.2, f"y {r[1]:.2f}", 2.0, va='b', mask=True, kind='note')          # R17-E4: front rods (yard, clear of ST1 / ST2 and the storm laterals)
    for c in lp['cols']: q = V.P(tuple(c)); s.circle(q, 0.9, 'MED', fillc='#000')
    sv = P['site']['utilities']['power']['at']; md_ = E['mdb']['at']
    pts = [tuple(sv), (sv[0], 89.6), (md_[0], 89.6), tuple(md_)]; V.pline(pts, 'HIDDEN'); q = V.P(tuple(sv)); s.circle(q, 1.4, 'MED'); s.text(q[0], q[1] - 2.5, 'เสา กฟภ. + มิเตอร์ CT', 2.0, ha='c', va='t', mask=True, kind='note')
    q = V.P((-9.0, 89.6)); s.text(q[0], q[1] + 1.0, 'สายเมน ท่อ IMC ฝังดินหลังท่อ -0.75 (ลอดใต้ท่อรวมน้ำฝน และใต้ท้องคาน GB2 +0.05) ขึ้นที่ MDB', 2.0, ha='l', va='b', mask=True, kind='note')
    m = E['mdb']; q = V.P(tuple(m['at'])); sym(s, q, 'DB'); s.text(q[0] + 3.5, q[1] + 1.0, 'MDB', 2.0, va='b', bold=True, mask=True, kind='tag')
    for i in range(g['n']):
        r = (7.4, 89.1 - i * 3.0); qq = V.P(r); sym(s, qq, 'GR'); s.line(q, qq, 'MED'); s.rect(qq[0] - 2.2, qq[1] - 2.2, 4.4, 4.4, 'THIN')
    s.view_title(26, 104, 'ผังระบบสายดินและป้องกันฟ้าผ่า', '1:200', num='1'); s.north(60, 30, ang=-90); s.scale_bar(26, 92, 200)
    yy = notes(s, 140, 104, ['ระบบสายดิน', f"1. {g['rod']} {g['n']} แท่ง ห่างกัน ≥ 3 ม. ที่ MDB ในบ่อตรวจ 0.30 x 0.30 ม. ฝาเหล็กหล่อเรียบพื้น (กรอบสี่เหลี่ยม) ตอกและวัดก่อนเทพื้น วัดซ้ำได้ทางบ่อตรวจ ค่าความต้านทาน ≤ {g['R_max_ohm']} Ω ถ้าเกินเพิ่มแท่ง / ต่อประสานกับวงแหวนสายดินรอบอาคาร",
        f"2. สายต่อหลักดิน {g['main_gnd']} ตร.มม. เชื่อมด้วย exothermic / {g['note']}", 'ระบบป้องกันฟ้าผ่า', f"3. {lp['basis']}", f"4. {lp['provided']} (เส้นประ = ตัวนำวงแหวนในคาน GB2 แนวกริด A B 1 8 / จุดดำ = ตัวนำลง (เสา) / เส้นทึบ = สายต่อหลักดิน 50 ตร.มม. ฝัง -0.40 ตั้งฉากเข้า GB2 ลอดใต้รางระบายน้ำ ใส่ปลอก PVC) / หลักดินด้านหน้า x -6.20 y {' '.join('%.2f' % r_[1] for r_ in rods if r_[0] < 0)} ในลานดินนอกผนังขอบคอร์ต EW (ไม่อยู่ใต้บันได ST1 ST2 ชานพัก ทางลาด) ห่างท่อแยกน้ำฝนหน้าอาคาร ≥ {lp.get('rod_lat', 1.0):.2f} ม. สายต่อลอดใต้ส้น EW (ท้อง +0.00) เข้าวงแหวน GB2 x -4.84 / ระยะห่างหลักดินต่ำสุด {lp.get('rod_sp', 0):.1f} ม.",
        f"5. ตัวนำลงทุกต้น: แถบทองแดง 25x3 มม. จากปีกเสา (สลักสแตนเลส M10 ขูดสี) ฝังตอม่อ เชื่อม exothermic กับวงแหวน + เหล็กเสริมฐาน (สลักยึดผ่าน grout ไม่นับ) / หลักดินมี test clamp ในบ่อตรวจ / R รวม ≤ {lp['R_target']} Ω / ต่อกับสายดินไฟฟ้าที่ MDB จุดเดียว"], w=200)
    rows = [[m_['id'], ', '.join(m_['dbs']), m_['owner'], m_['meter']] for m_ in E['service']['submeters']]
    s.table(26, 82, [('มิเตอร์', 16, 'c'), ('ตู้', 30, 'l'), ('งบ', 18, 'c'), ('ชนิด', 46, 'l')], rows, h=2.0, wrap=True)
    return s

def plan():
    return [('E-001', 'หมายเหตุทั่วไป สัญลักษณ์ งานไฟฟ้า', e001), ('E-101', 'ไดอะแกรมเส้นเดียว (SLD)', e101), ('E-102', 'ตารางตู้ไฟ DB-L', e102),
            ('E-103', 'ตารางตู้ไฟ DB-G DB-E DB-ACG DB-ACE', e103), ('E-201', 'ผังแสงสว่าง ชั้นล่าง', e201), ('E-202', 'ผังแสงสว่าง ชั้นลอย และลาน bouldering', e202),
            ('E-301', 'ผังเต้ารับ แอร์ ตู้ไฟ ชั้นล่าง', e301), ('E-401', 'ผังไฟฉุกเฉิน ป้ายทางออก ถังดับเพลิง', e401),
            ('E-402', 'ผังเต้ารับ ไฟฉุกเฉิน ชั้นลอยและลาน bouldering', e402), ('E-501', 'ระบบสายดิน ป้องกันฟ้าผ่า และมิเตอร์ย่อย', e501)]
