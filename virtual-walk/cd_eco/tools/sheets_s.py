"""Structural sheets S-xxx. Sizes come from calc/S_calc.json (calc_s.py) and structure/out_eco (layout, connections)."""
import sys; sys.dont_write_bytecode = True
import math, collections
import numpy as np
import proj, draw_common as D
from sheetlib import Sheet, View, text_size
from sheets_a import notes, leader, tagc, elev_levels, grid_v, strut_b

def lv(z): return D.fmt_lv(z)

def SEC(P):
    d = {g['group']: dict(g) for g in P['S']['steel']}
    for it in P['S']['f4']['items']:
        if it['id'] == 'MF_LO_MEZZ_COL+': d['MF_LO_MEZZ_COL'].update(ur=it['ur'], gov=it['note'] + ' (รวมส่วนขยาย F4)')
        if it['id'] == 'CM_N4': d['CM_N'].update(sec=it['sec'], ur=it['ur'])
    for it in P['S'].get('r10', {}).get('items', []):                     # R10: purlins as built (Z lapped / PUR9 simple span + 2 bridging rows), calc in S_calc section 4
        if it['id'] in ('PUR', 'PUR9'): d[it['id']].update(sec=it['sec'], ur=it['ur'], gov=it['what'], note=it['note'])
    FIXN = {'BD_C': ('H 4.5 m', 'H 4.77 m'), 'BD_P': ('H 5.0 m', 'H 4.91 m'), 'SP_LND': ('(SHS, top', '(RHS, top'),
            'SP_TIE': ('over H 6.3 m', 'over SP1 column H 5.18 m (+1.00 to +6.18)')}     # note text vs model geometry (UR from the model run)
    for g, (a_, b_) in FIXN.items():
        if g in d: d[g]['note'] = d[g]['note'].replace(a_, b_)
    return d

def built_groups(P):
    have = set(m['grp'] for m in P['members'])
    return [g for g in P['S']['steel'] if g['group'] in have]

# ------------------------------------------------------------------ foundation marks (from calc_s, not the old fdn module)
def fdn_marks(P):
    """Each footing -> design mark (F1..F4 pile caps, P1..P4 pads) + pedestal size. Adds the two F4 extension columns."""
    F = P['S']['fdn']; types = {t['piles']: t for t in F['types']}
    pads = {}; pi = 0
    for i, pd in enumerate(sorted(F['pads'], key=lambda p: -p['size'][0])):
        for b in pd['bases']: pads[b['base']] = (f'P{i + 1}', pd)
    ped = {}
    for p in F['pedestals']:
        for b in p['bases']: ped[b] = p
    out = []
    for f in P['footings']:
        g = dict(f)
        if f['kind'] == 'main':
            e = [q for q in F['piles'] if abs(q['y'] - f['y']) < 0.05 and q['side'] == f['grid'].split('/')[1]][0]
            t = types[e['piles']]; g.update(mark=t['mark'], cap=t['cap'], piles=e['piles'])
        elif f['kind'] in ('pile1', 'piled2'):
            t = types[1 if f['kind'] == 'pile1' else 2]; g.update(mark=t['mark'], cap=t['cap'], piles=t['piles'])
        else:
            m, pd = pads.get(f['base'], (None, None))
            if m is None and not (f.get('base') in ('BPP-009', 'BPP-017') and abs(f['y'] - P['gy']['1']) < 0.05): continue
            if m is not None: g.update(mark=m, cap=pd['size'], piles=0)
        g['ped'] = ped.get(f['base'])
        if f.get('base') in ('BPP-009', 'BPP-017') and abs(f['y'] - P['gy']['1']) < 0.05:   # grid 1: ribbon post + wind post pads touch at x -1.80 -> one footing
            g.update(mark='CF1', cap=list(F['cf1']['size']), piles=0, x=-1.70, x_base=f['x'])
        out.append(g)
    return out

def pile_pts(n, L, B):
    if n == 1: return [(0, 0)]
    if n == 2: return [(-L / 2 + 0.35, 0), (L / 2 - 0.35, 0)]
    nx = n // 2; xs = np.linspace(-L / 2 + 0.35, L / 2 - 0.35, nx)
    return [(x, y) for x in xs for y in (-B / 2 + 0.35, B / 2 - 0.35)]

def grade_beams(P):
    """GB2 on the perimeter + front walkway edge, GB1 on the frame lines and the glass line."""
    gx, gy = P['gx'], P['gy']; ys = list(gy.values())
    import calc_s
    CT = calc_s.court_trimmers(P)                  # R12-A1: GB2 x -4.00 broken round the court tree pit, ends on trimmers TB-C to GB2 grid A
    gb2 = [((gx['A'], ys[0]), (gx['A'], ys[-1])), ((gx['B'], ys[0]), (gx['B'], ys[-1])), ((gx['A'], ys[0]), (gx['B'], ys[0])), ((gx['A'], ys[-1]), (gx['B'], ys[-1]))] + CT['gb2'] + CT['tb']
    gb1 = [((gx['A'], y), (gx['B'], y)) for y in ys[1:-1]] + [((-1.97, ys[0]), (-1.97, ys[-1]))] + list(calc_s.GB1_F4) + list(calc_s.GB1_DK)
    return gb1, gb2

def court_tb(s, V, P, note):
    """R12-A1: court tree pit (dashed circle) + TB-C label with a leader on S-101 / S-103."""
    C = P['site']['court']; T = P['S']['fdn']['court_tb']
    V.circle(tuple(C['tree']), C['tree_d'] / 2, 'HIDDEN')
    q = V.P((T['xA'] + (T['x'] - T['xA']) / 2, T['y'][1])); q1 = V.P((-6.9, 95.9))
    leader(s, q, q1, f"TB-C ({note})", ha='r', mask=True); s.tag('gbeam', 'TB-C')
    q = V.P((T['xA'] + (T['x'] - T['xA']) / 2, T['y'][0])); s.line(q, (q1[0], q1[1]), 'THIN'); s.circle(q, 0.5, 'THIN', fillc='#000')

def front_edge_plan(s, V, P, note, lab=True, pkr=True, stn='S-105 รูป 2 3', ewn='S-105 รูป 4', ewt='EW-E ปลายทางเดิน', st_y=96.0, st_ha='l', st_x=-6.35):
    """R15-S2: front edge along x -5.59 on S-101 / S-103 plans: heel strip (thin), EW-C 200 / EW-P 100 stems (thick), PK-R widening beside RP1,
    downpipe sleeves through the heel (o). Geometry from S_calc court_edge / planter_kerb."""
    E = P['S']['fdn']['court_edge']; h = E['heel']
    for a_, b_ in h['pieces']:                                             # heel stops at the front stairs (R15 follow-up)
        V.pline([(h['x'][0], a_), (h['x'][1], a_), (h['x'][1], b_), (h['x'][0], b_)], 'THIN', True)
    for st in P['S']['fdn']['stairs_front']:                               # ST1 / ST2: outline, risers (xthin), toe beam ST-T, side wall SW-N
        x0, y0, x1, y1 = st['box']; V.pline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 'XTHIN', True)
        for xr_ in st['riser_x'][1:]: V.line((xr_, y0), (xr_, y1), 'XTHIN')
        ft = st['footing']; V.pline([(ft['x'][0], y0), (ft['x'][1], y0), (ft['x'][1], y1), (ft['x'][0], y1)], 'MED', True)
        for sd in st['sides']:
            if sd['id'] == 'SW-N': s.tag('edge', 'SW-N'); V.pline([(sd['x'][0], sd['y_wall'][0]), (sd['x'][1], sd['y_wall'][0]), (sd['x'][1], sd['y_wall'][1]), (sd['x'][0], sd['y_wall'][1])], 'MED', True)
            if sd['id'] == 'SW-N' and sd.get('ped_cast'):                 # R16-S2: wall cast against pedestal A/6 (no strip under that length)
                pc = sd['ped_cast']; V.pline([(pc['x'][0], pc['y'][0]), (pc['x'][1], pc['y'][0]), (pc['x'][1], pc['y'][1]), (pc['x'][0], pc['y'][1])], 'MED', True)
        s.tag('fstair', st['id'])
    for e_ in P['S']['fdn']['walk_ends']:                                  # EW-E: GB2 grid 1 / 8 formed out to the walkway end + 200 kerb
        ya, yb = sorted((e_['face_gb2'], e_['y'])); yk = e_['kerb']['y']
        if yb - ya > 0.02: V.pline([(e_['x'][0], ya), (e_['x'][1], ya), (e_['x'][1], yb), (e_['x'][0], yb)], 'THIN', True)
        V.pline([(e_['x'][0], yk[0]), (e_['x'][1], yk[0]), (e_['x'][1], yk[1]), (e_['x'][0], yk[1])], 'MED', True)
        s.tag('edge', e_['id'])
    for sg in E['segs']:
        x0, x1 = E['x'], E['x'] + sg['wall_t']; y0, y1 = sg['y']
        V.pline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 'THICK' if sg['kind'] == 'court' else 'MED', True)
    for pk in P['S']['fdn']['planter_kerb']['rp1']:
        V.pline([(pk['x'][0], pk['y'][0]), (pk['x'][1], pk['y'][0]), (pk['x'][1], pk['y'][1]), (pk['x'][0], pk['y'][1])], 'MED', True)
    for p_ in E['dp_sleeves']: s.circle(V.P(tuple(p_)), 0.5, 'THIN')
    for t_ in ('EW-C', 'EW-P', 'PK-R'): s.tag('edge', t_)
    if not lab: return
    c = [sg for sg in E['segs'] if sg['kind'] == 'court'][0]; xl = -6.35
    q = V.P((E['x'], c['y'][0] + 0.6)); leader(s, q, V.P((xl, c['y'][0] - 0.6)), f"EW-C 200 + GR1-W ({note})", ha='r', mask=True)
    q = V.P((E['x'], 70.2)); leader(s, q, V.P((xl, 70.8)), f"EW-P 100 + ส้น ({note})", mask=True)
    tq = V.P((st_x, st_y))
    for st in P['S']['fdn']['stairs_front']:
        q = V.P((st['box'][0] + 0.15, (st['box'][1] + st['box'][3]) / 2)); s.line(q, tq, 'THIN'); s.circle(q, 0.5, 'THIN', fillc='#000')
    s.text(tq[0] + (1.0 if st_ha == 'l' else -1.0), tq[1], f"ST1 ST2 ({stn})", 2.0, ha=st_ha, va='m', kind='note', mask=True)
    e8 = P['S']['fdn']['walk_ends'][1]; q = V.P((e8['x'][0] + 1.5, (e8['kerb']['y'][0] + e8['kerb']['y'][1]) / 2)); leader(s, q, V.P((xl, 110.6)), f"{ewt} ({ewn})", mask=True)
    if not pkr: return
    pk = P['S']['fdn']['planter_kerb']['rp1'][0]; q = V.P((pk['x'][0], 108.5)); leader(s, q, V.P((xl, 107.8)), f"PK-R ({note})", ha='r', mask=True)

def ew_note(P, no):
    E = P['S']['fdn']['court_edge']
    return (f"{no}. ขอบหน้า x {E['x']:.2f}: EW-C 200 + GR1-W / EW-P 100 บนส้น {E['heel']['B']:.3f} (เว้นที่ ST1 ST2) / PK-R / EW-E / ท่อลง (o) / S-105")

def place(s, q0, txt, h, placed, cands, avoid=(), **kw):
    """Put txt at the first candidate offset whose box is clear of placed boxes and avoid boxes."""
    w = text_size(txt, h, kw.get('bold', False))[0]
    for dx, dy in cands:
        q = (q0[0] + dx, q0[1] + dy); box = (q[0] - w / 2 - 0.4, q[1] - h * 0.8, q[0] + w / 2 + 0.4, q[1] + h * 0.9)
        if not any(not (box[2] < b[0] or box[0] > b[2] or box[3] < b[1] or box[1] > b[3]) for b in list(placed) + list(avoid)): break
    placed.append(box); s.text(q[0], q[1], txt, h, ha='c', va='m', mask=True, **kw); return q

def beam2(V, a, b, w, lay='THIN'):
    a, b = np.array(a, float), np.array(b, float); d = b - a; L = np.linalg.norm(d)
    if L < 1e-6: return
    n = np.array([-d[1], d[0]]) / L * w / 2
    V.line(tuple(a + n), tuple(b + n), lay); V.line(tuple(a - n), tuple(b - n), lay)

# ------------------------------------------------------------------ S-001
def s001(P):
    s = Sheet('S-001', 'หมายเหตุทั่วไปงานโครงสร้าง', 'S', '-')
    st = P['structure']; LL = st['live_loads_kPa']
    yy = notes(s, 26, 272, ['1. มาตรฐานอ้างอิง',
        f'มยผ. 1311-50 (แรงลม) / มยผ. 1301/1302 (แผ่นดินไหว: สงขลาอยู่ในบริเวณเฝ้าระวังตามกฎกระทรวง 2564 [ตรวจยืนยัน] ตรวจแล้ว V = 0.05W = {P['S']['seismic']['V']} kN < แรงลมประลัย {min(P['S']['seismic']['Vw_t'], P['S']['seismic']['Vw_l'])} kN ทั้งสองทิศ แรงลมควบคุม) / วสท. 011038 และ AISC 360-16 (LRFD) โครงสร้างเหล็ก / AISI S100 เหล็กรีดเย็น / ACI 318-19 และ วสท. คอนกรีต / EN 12572 จุดยึดผนังปีน [ASSUMED]',
        'กฎกระทรวงฉบับที่ 6 (2527) น้ำหนักบรรทุกจรขั้นต่ำ: ใช้ค่าที่สูงกว่าตามตารางในข้อ 3'], w=150)
    rows = [['โถงปีนผา / Edge (พื้นชั้นล่าง)', f"{LL['gym']:.1f}"], ['ชั้นลอย co-working', f"{LL['mezz']:.1f}"], ['ลาน bouldering ชั้น 2', f"{LL['deck']:.1f}"],
            ['บันได / ทางลาด', f"{LL['stairs']:.1f}"], ['หลังคา', f"{LL['roof']:.2f}"], ['ราวกันตก แรงแนวนอนที่ราวบน (kN/ม.)', f"{LL['guard_kNm']:.2f}"],
            ['ผนังปีนผา (งานบริษัทยิม) จุดยึด protection / top anchor / auto-belay (kN)', f"{P['tenant']['climb_loads']['protection_kN']} / {P['tenant']['climb_loads']['top_anchor_kN']} / {P['tenant']['climb_loads']['autobelay_kN']}"]]
    s.text(26, yy - 2, '2. น้ำหนักบรรทุกจร (kPa)', 2.2, bold=True, kind='note')
    yy = s.table(26, yy - 6, [('ตำแหน่ง', 112, 'l'), ('ค่า', 38, 'c')], rows, h=2.0, wrap=True)
    yy = notes(s, 26, yy - 8, ['3. แรงลม', 'มยผ. 1311-50 วิธีอย่างง่าย ความเร็วลมอ้างอิง V50 25 ม./วินาที กลุ่ม 4ก (สงขลา) ตัวคูณไต้ฝุ่น TF 1.2 พื้นที่ประเภท A (โล่ง อนุรักษ์) Iw 1.0 q = 0.469 kPa Ce = (z/10)^0.2 ≥ 0.9 ตัวคูณน้ำหนัก 1.6',
        'ผนังและหลังคาออกแบบรวมแรงดันภายใน Cpi ±0.3 (อาคารปิด มีช่องเปิดกระจายสม่ำเสมอ)'], w=150)
    yy = notes(s, 26, yy - 4, ['4. การรวมน้ำหนัก', '1.4D / 1.2D+1.6L+0.5Lr / 1.2D+1.6Lr+0.5W / 1.2D+1.6W+0.5L+0.5Lr / 0.9D+1.6W (แรงถอนฐานราก) ตาม ASCE 7 / AISC 360 LRFD (ค่าลม มยผ. 1311-50 ตัวคูณ 1.6)',
        'การโก่งตัว: คาน L/360 จร L/240 รวม / แป L/150 / girt L/120 / โครงข้อแข็งเคลื่อนด้านข้าง H/150 (ลมคาบ 10 ปี)'], w=150)
    yy = notes(s, 26, yy - 4, ['พิกัด', f"พิกัด (x, y) ในแบบเป็นเมตร (ดู G-002) กริด A = x {P['gx']['A']:.2f} / กริด 1 = y {P['gy']['1']:.2f} / ระดับ z อ้างอิงถนน ±0.00"], w=150)
    x = 192
    yy = notes(s, x, 272, ['5. วัสดุเหล็ก',
        'เหล็กรูปพรรณรีดร้อน / BH เชื่อมประกอบ: SS400 (fy 245 MPa) ตาม มอก. 1227 / แผ่นเหล็ก SS400 / เหล็กรีดเย็น C, Z: SSC400 G550 ตามระบุ (fy 245 MPa ใช้ออกแบบ) / ท่อ CHS, SHS, RHS: STK400, STKR400 (fy 245 MPa) / เหล็กเส้นยึดโยง RB: SR24',
        'BH ประกอบ: เชื่อมปีกกับเอวด้วย fillet 2 ด้านต่อเนื่อง ขนาดตามตารางชิ้นส่วน (S-701) อย่างน้อย 0.7 x ความหนาเอว',
        'สลักเกลียว: แผ่นต่อปลายคานโครงข้อแข็ง F10T (ขันตึงเต็มแรง turn-of-nut) / ต่อทั่วไป 8.8 (ขันแน่น snug) / ฐานเสา SS400 (M20 ขึ้นไป) แหวน + น็อต 2 ตัว',
        'ลวดเชื่อม E70XX (AWS D1.1) fillet ขั้นต่ำตาม AISC J2.4 (ชิ้นบาง ≤ 6 มม.: 3 มม. / 6-13 มม.: 5 มม.) และไม่เกินความหนาผนังท่อ / CJP ต่อตัวที่โรงงาน ตรวจ UT 100 %',
        'ระยะศูนย์สลักถึงขอบแผ่น ≥ 1.5d และไม่น้อยกว่า 35 มม. (M20) / 28 มม. (M16) / 22 มม. (M12) รูเผื่อ +2 มม. รูยาวตามระบุเท่านั้น'], w=150)
    yy = notes(s, x, yy - 4, ['6. งานสี', 'พ่นทราย Sa 2½ / รองพื้น epoxy zinc phosphate 75 ไมครอน / ทับหน้า polyurethane 50 ไมครอน (ภายใน) / ผิวเชื่อมหน้างาน ซ่อมสีเท่าเดิม',
        'เหล็กรีดเย็นแบบเคลือบ ZAM / galvanized ไม่ต้องทาสี เฉพาะรอยตัด ทาสีซิงค์'], w=150)
    yy = notes(s, x, yy - 4, ['7. คอนกรีตและฐานราก',
        f"คอนกรีต f'c {st['concrete']['fc_cyl_MPa']} MPa (ทรงกระบอก) ที่ 28 วัน / เหล็กเสริม {st['rebar']['main']} (fy 390 MPa) ปลอก {st['rebar']['ties']} / ระยะหุ้ม ฐานราก {st['rebar']['cover_mm']['footing']} ตอม่อ {st['rebar']['cover_mm']['pedestal']} คาน {st['rebar']['cover_mm']['beam']} พื้น {st['rebar']['cover_mm']['slab']} มม.",
        f"เสาเข็ม: {st['pile']['type']} น้ำหนักบรรทุกปลอดภัย {st['pile']['qa_kN']} kN แรงถอน {st['pile']['qt_kN']} kN [ASSUMED] ผู้รับจ้างต้องเจาะสำรวจดิน 2 หลุม และทดสอบ dynamic load test 2 ต้น ก่อนตอกเข็มจริง ถ้าผลต่ำกว่านี้ ต้องส่งผู้ออกแบบปรับ",
        'ฐานแผ่ (P1-P3 + CF1) วางบนดินถมบดอัด 95 % Standard Proctor รับ qa 100 kPa [ASSUMED] ทดสอบ plate load ก่อนเท',
        'หัวเข็มตัดให้ฝังในฐาน 75 มม. เหล็กหัวเข็มดัดเข้าฐาน 40d / ระยะเยื้องศูนย์เข็มยอม ≤ 75 มม. เกินต้องแจ้งผู้ออกแบบ',
        'ทรายหยาบรองพื้น 50 มม. + คอนกรีตหยาบ 50 มม. ใต้ฐานรากทุกฐาน'], w=150)
    s.ref('S-701'); s.ref('S-101'); s.ref('S-102')
    return s

# ------------------------------------------------------------------ S-101 foundation plan
def s101(P):
    s = Sheet('S-101', 'ผังเสาเข็มและฐานราก', 'S', '1:200')
    V = D.plan_view(s, 200, oy=250, x_top=-7.6)
    D.grids(s, V); D.grid_dims(s, V)
    gb1, gb2 = grade_beams(P)
    for a, b in gb2: beam2(V, a, b, 0.25, 'MED')
    for a, b in gb1: beam2(V, a, b, 0.25, 'THIN')
    FM = fdn_marks(P); s.notes['fm'] = len(FM)
    done = set(); boxes = []
    placed = [(it['bbox'][0] - 1.5, it['bbox'][1] - 1.5, it['bbox'][2] + 1.5, it['bbox'][3] + 1.5) for it in s.items if it['t'] == 'text' and it.get('kind') == 'grid']
    for f in FM:
        L, B = f['cap'][0], f['cap'][1]; a = V.P((f['x'] - L / 2, f['y'] - B / 2)); b = V.P((f['x'] + L / 2, f['y'] + B / 2))
        boxes.append((min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])))
    for f in FM:
        L, B = f['cap'][0], f['cap'][1]; x, y = f['x'], f['y']
        V.pline([(x - L / 2, y - B / 2), (x + L / 2, y - B / 2), (x + L / 2, y + B / 2), (x - L / 2, y + B / 2)], 'MED', True)
        for px, py in pile_pts(f['piles'], L, B):
            c = V.P((x + px, y + py)); s.circle(c, 0.11 * V.k, 'THIN'); s.line((c[0] - 0.8, c[1] - 0.8), (c[0] + 0.8, c[1] + 0.8), 'XTHIN'); s.line((c[0] - 0.8, c[1] + 0.8), (c[0] + 0.8, c[1] - 0.8), 'XTHIN')
        s.tag('footing', f['mark'])
        key = (f['mark'], round(x, 1), round(y, 1))
        if key in done: continue
        done.add(key)
        q = V.P((x, y)); hy = L / 2 * V.k + 2.6; hx = B / 2 * V.k + 4.0
        place(s, q, f['mark'], 2.0, placed, [(0, -hy), (0, hy), (hx, 0), (-hx, 0), (hx, -hy), (-hx, -hy), (hx, hy), (-hx, hy), (0, -hy - 3.5), (0, hy + 3.5)], avoid=boxes, bold=True, kind='tag')
    for a, b in ((gb2[0][0], gb2[0][1]),):
        pass
    q = V.P((-4.84, 71.2)); s.text(q[0], q[1] + 0.6, 'GB2', 2.0, ha='c', va='b', mask=True, kind='tag'); s.tag('gbeam', 'GB2')
    q = V.P((9.0, 74.65)); s.text(q[0] + 0.6, q[1], 'GB1', 2.0, ha='l', va='m', mask=True, kind='tag', rot=0); s.tag('gbeam', 'GB1')
    q = V.P((12.6, 93.26)); s.text(q[0], q[1], 'GB1 ยึดฐาน F4', 2.0, ha='c', va='m', mask=True, kind='tag')
    q = V.P((-0.55, 71.2)); s.text(q[0], q[1], 'GB1-DK', 2.0, ha='c', va='m', mask=True, kind='tag'); s.tag('gbeam', 'GB1-DK')
    court_tb(s, V, P, 'หมายเหตุ 10')
    front_edge_plan(s, V, P, 'หมายเหตุ 11')
    s.view_title(26, 104, 'ผังเสาเข็มและฐานราก', '1:200', num='1'); s.north(330, 100, ang=-90); s.scale_bar(26, 92, 200)
    cnt = collections.Counter(f['mark'] for f in FM)
    npile = sum(f['piles'] for f in FM); GB = [g for g in P['S']['fdn']['grade_beams'] if g['id'] == 'GB1'][0]
    yy = notes(s, 150, 115.5, ['หมายเหตุ', f"1. เสาเข็ม I-0.22 ยาว 15 ม. รวม {npile} ต้น (วงกลมกากบาท) ฐานราก " + ' '.join(f'{k} {v // 2 if k == "CF1" else v}' for k, v in sorted(cnt.items())),
        '2. ขนาดฐาน เหล็กเสริม ตอม่อ ดูตาราง S-102 / แผ่นฐานเสา + สลักยึด ดู S-104', '3. คานคอดิน GB1 (เส้นบาง) GB2 ขอบพื้นยก (เส้นหนา) ดู S-103',
        '4. ระดับหลังฐานราก -0.25 จากระดับถนน (ใต้หลังคานคอดิน) ยกเว้นระบุ', f"5. F4 = เสาในผนังชั้นลอย {cnt['F4'] - 2} ต้น + เสาส่วนขยาย F4 2 ต้น / เสา C039 (10.66, 97.45) ใช้ F3 เข็ม 2 ต้น (รับคาน CM_N4 + ตง CM_J4 เพิ่ม S-401)", '6. ฐานเสาริบบิ้น (x -2.10) กับฐานเสา wind post (x -1.40) ที่กริด 1 ขอบชนกันที่ x -1.80 เทรวมเป็นฐานเดียว CF1 (ศูนย์ x -1.70) ' + ' x '.join(f'{v:.2f}' for v in P['S']['fdn']['cf1']['size']) + ' ม. (กว้างรับตอม่อรวม VB019-PED ความหนารับแรงถอนค้ำยัน VB019 S-102) เหล็กเสริม DB12@0.15 สองทาง ล่าง ต่อเนื่อง', '7. พิกัดศูนย์ฐานรากทุกต้น ดู S-105', f"8. F4 เข็มเดี่ยว: เข็มเยื้องศูนย์ได้ 75 มม. → โมเมนต์รับโดยคานคอดิน GB1 สองทิศตั้งฉากทุกฐาน (ปลายคานละ {GB['Me']:.1f} kNm รวมใน GB1 Mu {GB["Mu"]:.1f} / กำลังออกแบบ {GB["phiMn"]:.1f} kNm) / คานยึดฐาน F4 แนว x 8.56 10.66 และ y 91.67 94.85 101.95 ตามผัง / ฐาน F4 ที่ x 16.30 เทเชื่อมต่อเนื่องเข้า GB2 แนว B (เติมคอนกรีตช่องว่าง 85 มม. เหล็กบน-ล่างฐานยื่นเข้า GB2 ระยะฝัง 40d)", "9. ท่อโสโครก/ท่อน้ำทิ้งลอดใต้คานคอดิน: หลังท่อ ≤ +0.30 ใต้ GB1 และ ≤ 0.00 ใต้ GB2 ห้ามเจาะคาน ดูระดับท่อ SN-102", tb_note(P, 10), ew_note(P, 11)], w=146)
    pedc_detail(s, P)
    ped_details(s, P, P['S']['fdn'])
    for r in ('S-102', 'S-103', 'S-104', 'S-105'): s.ref(r)
    return s

# ------------------------------------------------------------------ S-102 schedule + typical details
def s102(P):
    s = Sheet('S-102', 'ตารางฐานรากและรายละเอียด', 'S', 'ตามระบุ')
    F = P['S']['fdn']; FM = fdn_marks(P); cnt = collections.Counter(f['mark'] for f in FM)
    rows = []
    for t in F['types']:
        d = t.get('design', {})
        rows.append([t['mark'], f"{t['piles']}", f"{t['cap'][0]:.2f} x {t['cap'][1]:.2f} x {t['cap'][2]:.2f}", d.get('bars', ''), f"{t['pile_max']:.0f} / {t['pile_min']:.0f}", f"{t['ur_pile']:.2f}", f"{cnt[t['mark']]}"])
    for i, pd in enumerate(sorted(F['pads'], key=lambda p: -p['size'][0])):
        m = f'P{i + 1}'; rows.append([m, '-', f"{pd['size'][0]:.2f} x {pd['size'][1]:.2f} x {pd['size'][2]:.2f}", pd['bars'], f"q {max(b['q'] for b in pd['bases']):.0f} kPa", f"{pd['ur']:.2f}", f"{cnt[m]}"])
    rows.append(['CF1', '-', ' x '.join(f'{v:.2f}' for v in F['cf1']['size']), 'DB12@0.15 สองทาง ล่าง (ฐานรวม BPP-017 + BPP-009 กริด 1 ศูนย์ x -1.70)', f"q {F['cf1']['q']:.0f} kPa / ยก FS {F['cf1']['uplift_fs']:.1f}", f"{F['cf1']['ur']:.2f}", f"{cnt['CF1'] // 2}"])
    s.notes['schedule'] = {'footing': [r[0] for r in rows], 'gbeam': [g['id'] for g in F['grade_beams']]}
    s.text(26, 274, 'ตารางฐานราก', 2.6, bold=True, kind='title')
    BG = F['brace_gb2a']; r0 = BG['rows'][0]                       # R15 follow-up S3: wall X-brace bay 3-4 bottom ends beside GB2 A
    s.text(279, 274, 'ค้ำยันผนัง A ช่วง 3-4 ข้าง GB2 A', 2.2, bold=True, kind='note')
    yq = s.para(279, 270.5, (f"{' / '.join(r_['id'] + ' ' + r_['gusset'] for r_ in BG['rows'])} ระนาบ x {r0['x']:.3f} ห่างผิวปลอก GB2 A {r0['plan_clear_stirrup']:.0f} มม. (เหล็กยืน {r0['plan_clear_bar']:.0f}) ในผัง: "
                        f"ปลายล่างต่อเสาที่ {r0['wp_z']:+.2f} (S-202) ขอบล่าง {r0['gplate'].split('x')[0]} ≥ {r0['z_gusset_bot']:+.2f} ห่างหลังคาน {BG['top']:+.2f} {r0['v_clear_concrete'] * 1000:.0f} มม. ท่อต่ำสุด {r0['z_tube_min']:+.2f} / "
                        f"ห้ามฝังค้ำยันหรือแผ่นในคอนกรีต (ปลาย -0.20 ในโมเดลไม่ใช้) / เหล็ก GB2 A ไม่ต้องเลื่อน หุ้ม 40 ตามปกติ"), 66, 2.0, kind='note')
    AN = F['anchors']; ng = collections.OrderedDict()                                   # R23-S2 / S3: BPF pedestals = anchor reinforcement, lug pocket
    for r_ in AN['bpf']: ng.setdefault(r_['n_tot'], []).append(r_['id'][-3:])
    s.text(279, yq - 2.6, 'ตอม่อฐานยึดแน่น BPF', 2.2, bold=True, kind='note')
    s.para(279, yq - 5.8, (f"เหล็กยืน DB16 ใน 0.5hef ฝั่งดึง ≥ {min(ng)}..{max(ng)} = anchor reinforcement ปลายหัว/งอบนเหล็กล่าง ไม่ต่อทาบ / "
                           f"ช่อง lug ลึก ≥ {AN['lug'][0]['pocket'][2]} / {AN['topmat']['rule']} (S-104 รูป 3)"), 66, 2.0, lh=2.2, kind='note')
    yy = s.table(26, 270, [('ฐาน', 12, 'c'), ('เข็ม', 12, 'c'), ('กว้าง x ยาว x หนา (ม.)', 40, 'c'), ('เหล็กเสริม', 120, 'l'), ('แรงต่อต้น max/min kN', 34, 'c'), ('UR', 14, 'c'), ('จำนวน', 16, 'c')], rows, h=2.0, wrap=True)
    zb = {b['id']: (b['at'][2], int(_re.match(r'PL(\d+)', b['plate'] or 'PL20').group(1)) / 1000) for b in P['S']['bases']}
    def ped_h(zt):
        z, tp = zt; seat = round(z - tp - 0.05, 2)        # top of plate z, plate tp, grout 50 mm
        if z < 0.5: return f'แผ่น {lv(z)} ฐานใต้แผ่น {lv(seat)}'
        return f'แผ่น {lv(z)} ตอม่อถึง {lv(seat)} สูง {seat + 0.25:.2f}'
    def ped_row(p):
        if p.get('id') == 'VB019-PED':
            u = p['up']
            return [f"{p['size'][0]} x {p['size'][1]}", f"{p['bars'].replace('ปลอก ', '')}",
                    f"แผ่น {lv(-0.20)} ถึง +0.85 / ยื่น {u['size'][0] * 1000:.0f}x{u['size'][1] * 1000:.0f} 8-DB16 ถึง {lv(u['top'])} {u['plate']} (S-101 รูป 3)", 'VB019-PED: BPP-009 + VB019 บน CF1', f"{p['count']}"]
        zl_ = sorted({zb.get(b, (-0.2, 0.025)) for b in p['bases']}); lv_ = []
        for z0 in sorted({z_ for z_, _ in zl_}):                                          # R19-S1 / R20: one entry per plate level, its seats listed
            se = sorted({round(z_ - tp_ - 0.05, 2) for z_, tp_ in zl_ if z_ == z0}, reverse=True)
            lv_.append(f"แผ่น {lv(z0)} ฐานใต้แผ่น " + ' / '.join(lv(v) for v in se) if z0 < 0.5 else
                       f"แผ่น {lv(z0)} ตอม่อถึง " + ' / '.join(lv(v) for v in se) + ' สูง ' + ' / '.join(f'{v + 0.25:.2f}' for v in se))
        lvl = ' / '.join(lv_)
        if p.get('id') == 'PED-C':
            c = F['ped_c']
            return [f"{p['size'][0]} x {p['size'][1]}", p['bars'], f"{lvl} / ชิด GB2 A x {c['x0']:.3f} เทพร้อมคาน (S-101 รูป 4)", 'PED-C: ' + ' '.join(p['bases']) + f" บน {c['pad_mark']}", f"{p['count']}"]
        if p.get('id') == 'PED-B5':
            c = F['ped_b5']['cant']
            return [f"{p['size'][0]} x {p['size'][1]}", p['bars'], f"{lvl} ถึง +0.85 / F3 ยื่น UR {c['ur']:.2f} (S-101 รูป 2)", 'PED-B5: BPP-002 + BPP-C5 บน F3 B/5', f"{p['count']}"]
        return [f"{p['size'][0]} x {p['size'][1]}", p['bars'], lvl, ' '.join(p['bases']), f"{p['count']}"]
    rows = [ped_row(p) for p in F['pedestals']]
    s.text(26, yy - 8, 'ตารางตอม่อ (มม. / ม.) หลังฐานราก -0.25 ยกหรือบากเฉพาะใต้แผ่นฐาน ให้ grout 50 มม. / ตอม่อผ่านพื้นแยกรอยต่อรอบตอม่อ', 2.6, bold=True, kind='title')
    s.text(26, yy - 13, 'แผ่นฐานต่ำกว่าพื้น (เสาโครงหลัก + wind post): ตอม่อหุ้มเสาจากหลังฐานรากถึง +0.85 รับแรง ปลอก RB9@0.10 ช่วงคานคอดิน / '
           'เสาโครง A B + wind post BPP-009..016: เหล็ก GB ไม่ผ่านเอว/ปีกเสา งอฉากในตอม่อ (S-103 รูป 3)', 2.0, kind='note')     # R19-S1 / S3
    EC = F.get('ped_ecc', []); TL = F['ped_tails']['GB2']; eA = [e for e in EC if e['grid'] and e['grid'].endswith('/A')]; eB = [e for e in EC if e['grid'] and e['grid'].endswith('/B')]
    s.text(26, yy - 17.8, (f"ตอม่อเยื้อง: {' '.join(e['grid'] for e in eA)} x {eA[0]['box'][0]:.2f}..{eA[0]['box'][2]:.2f} (ชิด PK-R / ด้านตะวันตกเหล็กยืนเฉพาะมุม นอกแผ่น) / กริด B ผิวตะวันออก ≤ x {max(e['box'][2] for e in eB):.2f} (พ้นราง U ≥ 50) / "
                           f"หาง GB บน กลาง ล่าง งอลงทุกชั้น ล่างถึง {TL['bars'][-1]['end']:+.2f} เหนือแผ่นฐาน {TL['plate_top']:+.2f} (S-103 รูป 3 4)"), 2.0, kind='note')     # R20-A1 / SN1 / S1
    yy = s.table(26, yy - 21.8, [('ขนาด', 22, 'c'), ('เหล็กเสริม', 40, 'l'), ('ระดับ / ความสูง', 96, 'l'), ('ฐานเสา', 74, 'l'), ('จำนวน', 14, 'c')], rows, h=2.0, wrap=True)
    import calc_s as _cs
    def gb_use(g):                                                   # R14: compact schedule text (full text in S_calc.md)
        if g['id'] == 'GB1': return (f"ยึดรั้งฐาน ช่วง ≤ {g['span']:.1f} ม.: Mu {g['Mu']:.1f} / {g['phiMn']:.1f} kNm (รวม F4 {g['Me']:.1f}) "
                                     f"/ ดึง-อัด {g['Tu']:.0f} / {g['phiTn']:.0f} kN / ยึด F4 รวม {_cs.GB1_F4_LEN:.1f} ม. (S-101)")
        if g['id'] == 'GB1-DK': return f"ยึด F3 BPP-026/027/028 ทิศ y ที่ x 0.05 6.08 12.10 รวม {_cs.GB1_DK_LEN:.1f} ม. Mu {g['Mu']:.1f} / {g['phiMn']:.1f} kNm (หน้าตัด GB1)"
        if g['id'] == 'TR-C': return f"วงแหวนหลุมต้นไม้คอร์ต Ø {F['tree_ring']['D']:.2f} (ใน {F['tree_ring']['D_in']:.2f}) หลัง {lv(g['top'])} หุ้ม {F['tree_ring']['cover'] * 1000:.0f} (S-103 รูป 2)"
        return g['use']
    rows = [[g['id'], f"{g['b']:.2f} x {g['h']:.2f}", g['bars'], g['stirrups'], (f"{g['ur']:.3f}" if g['id'] == 'GB2-ST' else f"{g['ur']:.2f}"), gb_use(g)] for g in F['grade_beams']]   # R18-S1: GB2-ST 0.997 not rounded to 1.00
    s.text(26, yy - 8, 'ตารางคานคอดิน', 2.6, bold=True, kind='title')
    yy = s.table(26, yy - 12, [('คาน', 12, 'c'), ('b x h (ม.)', 22, 'c'), ('เหล็กยืน', 52, 'l'), ('ปลอก', 22, 'c'), ('UR', 12, 'c'), ('ตำแหน่ง', 128, 'l')], rows, h=2.0, wrap=True)
    # typical pile cap section
    k = 12.0; x0, y0 = 120, max(min(yy - 36, 62), 29)
    s.view_title(30, yy - 8, 'รูปตัดฐานรากเข็มทั่วไป', '1:80', num='1')
    L, H = 2.1, 0.8
    s.rect(x0 - L / 2 * k, y0, L * k, H * k, 'THICK')
    s.rect(x0 - 0.5 * k, y0 + H * k, 1.0 * k, 0.6 * k, 'THICK')
    s.line((x0 - 1.5 * k, y0 + (H + 0.6) * k), (x0 + 1.5 * k, y0 + (H + 0.6) * k), 'THIN')
    for px in (-0.70, 0.0, 0.70):
        s.rect(x0 + px * k - 0.11 * k, y0 - 1.2 * k, 0.22 * k, 1.2 * k + 0.075 * k, 'MED')
    s.line((x0 - L / 2 * k + 2, y0 + 2.5), (x0 + L / 2 * k - 2, y0 + 2.5), 'MED'); s.line((x0 - L / 2 * k + 2, y0 + H * k - 2.5), (x0 + L / 2 * k - 2, y0 + H * k - 2.5), 'MED')
    s.rect(x0 - L / 2 * k - 1.25, y0 - 2.5, L * k + 2.5, 1.25, 'THIN'); s.rect(x0 - L / 2 * k - 1.25, y0 - 3.75, L * k + 2.5, 1.25, 'THIN')
    leader(s, (x0 + 0.3 * k, y0 + 2.5), (x0 + 1.3 * k, y0 - 9), 'เหล็กล่าง / ความหนาฐาน ตามตาราง')
    leader(s, (x0 - 0.3 * k, y0 + H * k - 2.5), (x0 - 1.8 * k, y0 + H * k + 10), 'เหล็กบน DB12@0.20', ha='r')
    leader(s, (x0, y0 + (H + 0.3) * k), (x0 + 1.3 * k, y0 + (H + 0.6) * k + 5), 'ตอม่อ ตามตาราง')
    leader(s, (x0 + 0.7 * k, y0 - 0.9 * k), (x0 + 1.3 * k, y0 - 1.2 * k), 'เข็ม I-0.22 ฝัง 75 มม.')
    leader(s, (x0 - L / 2 * k, y0 - 3), (x0 - L / 2 * k - 6, y0 - 12), 'ทราย 50 + คอนกรีตหยาบ 50 มม.', ha='r')
    s.text(x0 + 1.55 * k, y0 + (H + 0.6) * k, 'ผิวพื้น', 2.0, va='m', kind='note')
    s.ref('S-101')
    tb_joint(s, P)
    return s

def pedc_detail(s, P):
    """R14-S2: plan 1:25 of PED-C (court corner post BPP-043; BPP-045 the same, mirrored) against GB2 A in the torsion zone: separate cages."""
    F = P['S']['fdn']; C = F['ped_c']; T = F['court_tb']; po = C['posts'][0]; bx = po['box']; k = 40.0; bw = 0.25
    xA = P['gx']['A']; xa0, xa1 = xA - bw / 2, xA + bw / 2; xc, yc = po['at']
    wx0, wx1, wy0, wy1 = xa0 - 0.03, bx[2] + 0.04, bx[1] - 0.08, bx[3] + 0.08
    ox, oy = 304.0, 50.0
    Q = lambda x, y: (ox + (x - wx0) * k, oy + (y - wy0) * k)
    s.line(Q(xa0, wy0), Q(xa0, wy1), 'THICK'); s.line(Q(xa1, wy0), Q(xa1, bx[1]), 'THICK'); s.line(Q(xa1, bx[3]), Q(xa1, wy1), 'THICK')
    s.pline([Q(xa1, bx[1]), Q(bx[2], bx[1]), Q(bx[2], bx[3]), Q(xa1, bx[3])], 'THICK')
    s.line(Q(xa1, bx[1]), Q(xa1, bx[3]), 'XTHIN')                                          # cast together (no joint), shown thin
    for xx0, xx1 in ((xa0, xa1),):
        for yy_ in (wy0, wy1): s.line(Q(xx0 - 0.02, yy_), Q(xx1 + 0.02, yy_), 'THIN')
    y_ = wy0 + 0.02                                                                          # GB2 A closed ties DB10@0.15 (in the torsion zone)
    while y_ < wy1 - 0.01: s.line(Q(xa0 + 0.045, y_), Q(xa1 - 0.045, y_), 'THIN'); y_ += 0.15
    for xx in (xa0 + 0.056, xa1 - 0.056): s.line(Q(xx, wy0 + 0.01), Q(xx, wy1 - 0.01), 'MED')    # side bars (seen in plan)
    s.rect(*Q(bx[0] + 0.0445, bx[1] + 0.0445), (bx[2] - bx[0] - 0.089) * k, (bx[3] - bx[1] - 0.089) * k, 'THIN')   # pedestal tie RB9
    L = C['layout']; xs_ = bx[0] + 0.057; xe_ = bx[2] - 0.057; ys_ = bx[1] + 0.057; ye_ = bx[3] - 0.057
    pts = [(xs_, ys_), (xs_, ye_), (xe_, ys_), (xe_, ye_)]
    pts += [(xs_ + (xe_ - xs_) * (i + 1) / (L['north'] + 1), yy) for i in range(L['north']) for yy in (ys_, ye_)]
    pts += [(xe_, ys_ + (ye_ - ys_) * (i + 1) / (L['east'] + 1)) for i in range(L['east'])]
    for p_ in pts: s.circle(Q(*p_), 0.32, 'MED', fillc='#000')
    pl = float(po['plate'].split('x')[1]) / 1000
    s.rect(*Q(xc - pl / 2, yc - pl / 2), pl * k, pl * k, 'HIDDEN'); s.rect(*Q(xc - 0.0625, yc - 0.0625), 0.125 * k, 0.125 * k, 'MED')
    for yy in (yc - 0.10, yc + 0.10): s.pline([Q(xa1 - 0.056, yy), Q(xs_ + 0.10, yy)], 'THIN')   # interface U-bars (plan)
    s.dim(Q(xa0, wy0), Q(xa1, wy0), -2.5, value=bw, chain='pc1', h=2.0); s.dim(Q(xa1, wy0), Q(bx[2], wy0), -2.5, value=round(bx[2] - xa1, 2), chain='pc1', h=2.0)
    s.dim(Q(bx[2], bx[1]), Q(bx[2], bx[3]), 2.5, value=round(bx[3] - bx[1], 2), chain='pc2', h=2.0)
    s.text(Q(xA, wy1)[0], Q(xA, wy1)[1] + 1.0, 'GB2 A', 2.0, ha='c', va='b', kind='note')
    s.view_title(300, 84, 'ตอม่อ PED-C', '1:25', num='4')
    s.para(300, oy - 6.0, f"{C['size'][0]}x{C['size'][1]} {C['bars']} / ด้านคาน: เหล็กยืนเฉพาะมุม / แผ่นหุ้ม {po['cov_plate']:.0f} / กรงแยก {C['gap']} / U DB10@0.20 คล้องเหล็กข้าง GB2 A / BPP-045 เหมือนกัน", 44, 2.0, lh=2.3, kind='note')

def ped_details(s, P, F):
    """Plans 1:50 of the two combined pedestals (S-101 bottom left): 2 = PED-B5 on the B/5 F3 cap, 3 = VB019-PED on CF1."""
    k = 20.0; xt = 74.0
    def R(T, a, b, lay):                     # world box -> sheet rect
        p, q = T(a), T(b); s.rect(min(p[0], q[0]), min(p[1], q[1]), abs(q[0] - p[0]), abs(q[1] - p[1]), lay)
    def lines(x, y, L):
        for i, t in enumerate(L): s.text(x, y - i * 4.7, t, 2.0, kind='note')
    # detail 2: PED-B5 (plan, x to the right, y up)
    pb = F['ped_b5']; bx = pb['box']; f2 = [f for f in P['footings'] if f['base'] == 'BPP-002'][0]
    L3, B3 = [t for t in F['types'] if t['piles'] == 2][0]['cap'][:2]
    xc, yc = f2['x'], f2['y']; ox, oy = 46.0, 67.0; xc5 = pb['x5']
    T = lambda w: (ox + (w[0] - xc) * k, oy + (w[1] - yc) * k)
    s.view_title(26, 83, 'ตอม่อรวม PED-B5 (B/5 + CM_C5)', '1:50', num='2')
    R(T, (xc - L3 / 2, yc - B3 / 2), (xc + L3 / 2, yc + B3 / 2), 'MED')
    R(T, (bx[0], bx[1]), (bx[2], bx[3]), 'THICK')
    for px in (xc - L3 / 2 + 0.35, xc + L3 / 2 - 0.35):
        R(T, (px - 0.11, yc - 0.11), (px + 0.11, yc + 0.11), 'HIDDEN')
    R(T, (xc - 0.35, yc - 0.15), (xc + 0.35, yc + 0.15), 'THIN'); R(T, (xc - 0.30, yc - 0.10), (xc + 0.30, yc + 0.10), 'MED')
    R(T, (xc5 - 0.10, yc - 0.10), (xc5 + 0.10, yc + 0.10), 'THIN'); R(T, (xc5 - 0.05, yc - 0.05), (xc5 + 0.05, yc + 0.05), 'MED')
    s.dim(T((bx[0], yc - B3 / 2)), T((bx[2], yc - B3 / 2)), -3.5, value=round(bx[2] - bx[0], 2), chain='pb5a', h=2.0)
    s.tag('footing', 'F3')
    lines(xt, 76, [f"PED-B5 {pb['size'][0]} x {pb['size'][1]} x {bx[0]:.2f}-{bx[2]:.2f}", f"-0.25 ถึง +0.85 / {pb['bars'].replace('ปลอก ', '')}",
                   'หุ้มแผ่น BPP-002 + BPP-C5 ที่ -0.20', f"CM_C5 x {xc5:.2f} ห่างขอบ {xc5 - bx[0]:.2f} / B/5 {xc - xc5:.2f}",
                   f"F3 ยื่น Mu {pb['cant']['Mu']:.1f}/{pb['cant']['phiMn']:.1f} เหล็กบน {pb['cant']['ntop']}-DB12"])
    # detail 3: VB019-PED on CF1
    bp = F['brace_ped']; b3 = bp['box']; c1 = F['cf1']['size']; u = bp['up']
    xc, yc = -1.70, P['gy']['1']; ox, oy = 46.0, 27.0
    T = lambda w: (ox + (w[0] - xc) * k, oy + (w[1] - yc) * k)
    s.view_title(26, 51, 'ตอม่อรวม VB019-PED บน CF1', '1:50', num='3')
    R(T, (xc - c1[0] / 2, yc - c1[1] / 2), (xc + c1[0] / 2, yc + c1[1] / 2), 'MED')
    R(T, (b3[0], b3[1]), (b3[2], b3[3]), 'THICK')
    R(T, (u['at'][0] - u['size'][0] / 2, u['at'][1] - u['size'][1] / 2), (u['at'][0] + u['size'][0] / 2, u['at'][1] + u['size'][1] / 2), 'MED')
    R(T, (-1.40 - 0.1625, yc - 0.125), (-1.40 + 0.1625, yc + 0.125), 'THIN')
    R(T, (-2.10 - 0.0875, yc - 0.0875), (-2.10 + 0.0875, yc + 0.0875), 'THIN')
    cx0, cx1, cy0, cy1 = xc - c1[0] / 2, xc + c1[0] / 2, yc - c1[1] / 2, yc + c1[1] / 2      # R10-S06 set-out
    s.dim(T((cx0, cy0)), T((b3[0], cy0)), -3.0, value=round(b3[0] - cx0, 2), chain='vb3x', h=2.0)
    s.dim(T((b3[0], cy0)), T((b3[2], cy0)), -3.0, value=round(b3[2] - b3[0], 2), chain='vb3x', h=2.0)
    s.dim(T((cx0, cy0)), T((cx0, cy1)), -3.0, value=round(cy1 - cy0, 2), chain='vb3y', h=2.0)
    s.dim(T((b3[2], b3[1])), T((b3[2], b3[3])), 6.0, value=round(b3[3] - b3[1], 2), chain='vb3p', h=2.0)
    uc = T(tuple(u['at'])); s.line((uc[0] - 1.5, uc[1]), (uc[0] + 1.5, uc[1]), 'THIN'); s.line((uc[0], uc[1] - 1.5), (uc[0], uc[1] + 1.5), 'THIN')
    lines(xt - 2, 41, [f"CF1 {c1[0]:.2f}x{c1[1]:.2f}x{c1[2]:.2f} x {cx0:.2f}..{cx1:.2f} y {cy0:.2f}..{cy1:.2f}",
                   f"VB019-PED {bp['size'][0]:.2f}x{bp['size'][1]:.2f} x {b3[0]:.2f}..{b3[2]:.2f} y {b3[1]:.2f}..{b3[3]:.2f}",
                   f"ถึง +0.85 {bp['bars'].split()[0]} ปลอก RB9@0.10",
                   f"ยื่น {u['size'][0]:.2f}x{u['size'][1]:.2f} ศูนย์ (+) {u['at'][0]:.2f}, {u['at'][1]:.2f} ถึง {lv(u['top'])}",
                   f"8-DB16 {u['plate']} รับ GU-017 / ถอน {bp['T']:.1f} ราบ {bp['H']:.1f} kN FS {F['cf1']['uplift_fs']:.1f}"])
def tb_joint(s, P):
    """R13-S2: TB-C -> GB2 grid A and GB2 x -4.00 -> TB-C tip, plan + section A-A 1:20 (S-102 detail 2, south TB-C; north TB-C mirrored).
    Bars / ties / torsion zone from S_calc court_tb; no sleeve or opening drawn in GB2 / TB-C (pipes pass under the beams, S-101 note 9)."""
    T = P['S']['fdn']['court_tb']; C = P['site']['court']; k = 50.0                       # 1:20
    xA, xw, yt = T['xA'], T['x'], T['y'][0]; bw = 0.25; c = 0.05                          # bar centre ~ 50 mm in from the face (cover 40 + tie 10)
    xa0, xa1 = xA - bw / 2, xA + bw / 2; xe = xw + bw / 2; xw0 = xw - bw / 2; t0, t1 = yt - bw / 2, yt + bw / 2
    # ---- plan (x right, y up)
    X0, Y0, wx0, wy0, wy1 = 186.0, 22.0, -5.03, yt - 0.33, yt + 0.36
    Q = lambda x, y: (X0 + (x - wx0) * k, Y0 + (y - wy0) * k)
    s.view_title(186, 16, 'รอยต่อ TB-C กับ GB2 แนว A (ผัง)', '1:20', num='2')
    s.line(Q(xa0, wy0), Q(xa0, wy1), 'THICK'); s.line(Q(xa1, wy0), Q(xa1, t0), 'THICK'); s.line(Q(xa1, t1), Q(xa1, wy1), 'THICK')
    s.pline([Q(xa1, t1), Q(xe, t1), Q(xe, wy0)], 'THICK'); s.pline([Q(xa1, t0), Q(xw0, t0), Q(xw0, wy0)], 'THICK')
    for xx0, xx1 in ((xa0, xa1), (xw0, xe)):                                              # break lines at the cut ends
        a, b = Q(xx0 - 0.03, wy0), Q(xx1 + 0.03, wy0); s.line(a, b, 'THIN')
    a, b = Q(xa0 - 0.03, wy1), Q(xa1 + 0.03, wy1); s.line(a, b, 'THIN')
    s.arc(Q(*C['tree']), C['tree_d'] / 2 * k, 238, 255, 'HIDDEN')                        # pit edge (only the arc inside the window)
    # GB2 A: closed ties DB10@0.15 from the cap face, longitudinal bars
    y_ = T.get('tie_zone', T['zone'])[0]
    while y_ <= wy1 + 1e-6:
        if y_ >= wy0: s.line(Q(xa0 + c, y_), Q(xa1 - c, y_), 'THIN')
        y_ += 0.15
    for xx in (xa0 + c, xa1 - c): s.line(Q(xx, wy0 + 0.02), Q(xx, wy1 - 0.02), 'MED')
    # TB-C top bars 2-DB10 (R14-S3): from the tip (cover 50) to inside the far GB2 A side bars, hooks down at both ends (dots)
    xh = xa0 + 0.040 + 0.010 + 0.012 + 0.005                                                   # hook tail inside the far-face DB12 side bar
    for yy in (yt - 0.065, yt + 0.065):
        s.line(Q(xe - c, yy), Q(xh, yy), 'MED')
        for xx in (xe - c, xh): s.circle(Q(xx, yy), 0.6, 'MED', fillc='#000')
    x_ = xa1 + 0.075
    while x_ < xw0 - 0.02: s.line(Q(x_, t0 + c), Q(x_, t1 - c), 'THIN'); x_ += 0.15        # TB-C ties RB9@0.15
    for xx in (xw - 0.065, xw + 0.065):                                                   # GB2 x -4.00 bars into the TB-C end, hooked (dot)
        s.line(Q(xx, wy0 + 0.02), Q(xx, t1 - c), 'MED'); s.circle(Q(xx, t1 - c), 0.7, 'MED', fillc='#000')
    a, b = Q(xa0 - 0.10, yt), Q(xe + 0.10, yt); s.line(a, b, 'CENTER')                    # cut A-A
    for p_, ha in ((a, 'r'), (b, 'l')):
        s.line((p_[0], p_[1]), (p_[0], p_[1] + 3.0), 'MED'); s.fill([(p_[0] - 0.9, p_[1] + 3.0), (p_[0] + 0.9, p_[1] + 3.0), (p_[0], p_[1] + 4.8)], 0.0)
        s.text(p_[0] + (-1.2 if ha == 'r' else 1.2), p_[1] + 2.0, 'A', 2.2, ha=ha, va='m', bold=True, kind='sym', mask=True)
    s.dim(Q(xA, wy1 + 0.02), Q(xw, wy1 + 0.02), 2.0, value=round(xw - xA, 2), chain='tbj1', h=2.0)
    lx = 252.0
    leader(s, Q(xa1 - c, wy1 - 0.12), (lx, 53.4), f"GB2 แนว A: ปลอกปิด {T['ties']} + 4-DB12 ข้าง")
    leader(s, Q(-4.30, yt + 0.065), (lx, 48.8), f"TB-C เหล็กบน {T.get('tb_top', '2-DB10')} งอฉากลง 12db ในเหล็กข้าง GB2 A")
    leader(s, Q(xw + 0.065, t1 - c), (lx, 44.2), f"GB2 x {xw:.2f} บน-ล่าง งอฉาก 12db ใน TB-C")
    leader(s, Q(xe, yt), (lx, 39.6), f"ปลาย TB-C ยื่นถึงผิวนอก GB2 x {xw:.2f} ({xe:.3f})", mask=True)
    leader(s, Q(C['tree'][0] + C['tree_d'] / 2 * math.cos(math.radians(247)), C['tree'][1] + C['tree_d'] / 2 * math.sin(math.radians(247))), (lx, 58.0), f"ขอบหลุมต้นไม้ ห่าง TB-C {min(T['clr']):.3f} / GB2 A {T['clr_A']:.3f} ม.")
    s.text(lx, 31.6, f"ldh DB{T.get('tb_db', 10)} {T['ldh']} ≤ {T['l_av']} มม. (250-40-10-12) / ห้าม DB12 ({T.get('ldh12', 191)}) DB16 ({T['ldh16']})", 2.0, kind='note')
    s.text(lx, 27.0, f"ผังแสดง TB-C ใต้ y {yt:.2f} / TB-C เหนือ y {T['y'][1]:.2f} กลับด้าน", 2.0, kind='note')
    s.text(lx, 22.4, f"ปลอก GB2 A y {T['tie_zone'][0]:.2f}-{T['tie_zone'][1]:.2f} (ผ่านตอม่อ) Tu {T['Tu']:.1f} / {T['phiTn']:.1f} kNm", 2.0, kind='note')
    # ---- section A-A (x right, z up) in the right column
    X1, Z1, sx0 = 284.0, 158.0, xa0 - 0.05
    R = lambda x, z: (X1 + (x - sx0) * k, Z1 + (z - 0.05) * k)
    s.view_title(284, 204, 'รูปตัด A-A', '1:20')
    zt_, zb_ = 0.85, 0.05
    s.pline([R(xa0, zb_), R(xa0, zt_), R(xe, zt_), R(xe, zb_), R(xa0, zb_)], 'THICK', True)
    s.line(R(xa1, zb_), R(xa1, zt_), 'THIN')                                              # GB2 A / TB-C construction joint face (cast together)
    s.rect(*R(xa0 + 0.045, zb_ + 0.045), (bw - 0.09) * k, (0.80 - 0.09) * k, 'MED')        # GB2 A closed tie
    zs = [zb_ + 0.05 + i * (0.70 / 4) for i in range(5)]
    for zz in zs:
        for xx in (xa0 + c, xa1 - c):
            r_ = 0.8 if zz in (zs[0], zs[-1]) else 0.6
            s.circle(R(xx, zz), r_, 'MED', fillc='#000')
    zT, zB = zt_ - c - 0.016 - 0.006, zb_ + c + 0.016 + 0.006                             # TB-C top bars under the GB2 A top DB16
    xh = xa0 + 0.040 + 0.010 + 0.012 + 0.006                                                   # R14-S3: tails inside the far-face side bars
    tl = 12 * T.get('tb_db', 10) / 1000
    s.pline([R(xe - c, zT - tl), R(xe - c, zT), R(xh, zT), R(xh, zT - tl)], 'MED')
    s.pline([R(xe - c, zB + 0.144), R(xe - c, zB), R(xh, zB), R(xh, zB + 0.144)], 'MED')
    x_ = xa1 + 0.075
    while x_ < xw0 - 0.02: s.line(R(x_, zb_ + 0.04), R(x_, zt_ - 0.04), 'THIN'); x_ += 0.15
    for zz in (zt_ - c, zb_ + c): s.circle(R(xw, zz), 0.8, 'MED')                           # GB2 x -4.00 bars (hooked, seen end-on)
    for zz, lab in ((zt_, '+0.85'), (zb_, '+0.05')): s.text(R(xa0, zz)[0] - 1.0, R(xa0, zz)[1], lab, 2.0, ha='r', va='m', kind='level')
    s.dim(R(xa0, zb_), R(xe, zb_), -3.5, value=round(xe - xa0, 3), chain='tbj3', h=2.0)
    s.text(284, 151.0, f"ซ้าย GB2 A / ขวา GB2 x -4.00 (o) / ขอ 12db", 2.0, kind='note')
    s.text(R((xa1 + xw0) / 2, 0.45)[0], R(0, 0.45)[1], 'TB-C ปลอก RB9@0.15', 2.0, ha='c', va='m', kind='note', mask=True)
    notes(s, 284, 144, ['หมายเหตุรูป 2', f"1. TB-C ยื่น {T['Lc']:.2f} ม. Mt {T['Mt']:.1f} kNm = แรงบิดสมดุล GB2 แนว A เต็มค่า ทั้งสองช่วงปลาย (ตอม่อ A/4 A/5 → ฐาน F2 F3 รับบิด UR ≤ {max(c_['ur'] for c_ in T['peds']):.2f})",
                                     f"2. GB2 A: เขตบิด y {T['zone'][0]:.2f}-{T['zone'][1]:.2f} ปลอกปิด {T['ties']} ผ่านตอม่อ y {T['tie_zone'][0]:.2f}-{T['tie_zone'][1]:.2f} ({T['tie_n']}) + 4-DB12 ยาว {T['Al_L']:.2f} y {T['Al_y'][0]:.2f}-{T['Al_y'][1]:.2f} / เหล็ก GB2 A ทุกเส้นงอฉากในตอม่อ A/4 A/5 หน้าเอวเสา (รูปเล็ก) / PED-C S-101 รูป 4",
                                     '3. เท GB2 A + TB-C + GB2 x -4.00 พร้อมกัน / ห้ามท่อผ่านคานช่วงนี้ (S-101 ข้อ 9)'], w=60)
    s.tag('gbeam', 'TB-C')
    tb_hook_inset(s, P)

def tb_hook_inset(s, P):
    """R15-S1: plan 1:20 of the GB2 A bar ends in pedestal A/4 (A/5 alike): web of C007 across the full beam width -> every bar hooked 90 deg (tail
    vertical, dot) between the pedestal inner face and 25 mm off the web; outer-bay bars hook into the other half (dashed)."""
    T = P['S']['fdn']['court_tb']; h = T['hooks'][0]; k = 50.0; xA = T['xA']; xa0, xa1 = xA - 0.125, xA + 0.125
    wx0, wx1, wy0, wy1 = -5.04, -4.53, h['web_y'] - 0.06, h['face'] + 0.08
    X0, Y0 = 286.0, 61.5
    Q = lambda x, y: (X0 + (x - wx0) * k, Y0 + (y - wy0) * k)
    s.line(Q(wx0, h['face']), Q(wx1, h['face']), 'MED')                                   # pedestal inner (north) face, pedestal beyond the window
    for xx in (xa0, xa1): s.line(Q(xx, h['face']), Q(xx, wy1), 'THICK')                    # GB2 A faces north of the pedestal
    tw = h['tw'] / 1000; fx = [h['web_x'][0], h['web_x'][1]]
    s.rect(*Q(fx[0], h['web_y'] - tw / 2), (fx[1] - fx[0]) * k, tw * k, 'THICK')            # web
    for xf in (fx[0], fx[1] - 0.013):
        s.rect(*Q(xf, wy0), 0.013 * k, (min(h['web_y'] + 0.10, wy1) - wy0) * k, 'THICK')      # flanges (cut by the window)
    yh = h['y_hook']; ys = 2 * h['web_y'] - yh
    for xx in (xa0 + 0.05, xa1 - 0.05):
        s.line(Q(xx, wy1 - 0.01), Q(xx, yh), 'MED'); s.circle(Q(xx, yh), 0.6, 'MED', fillc='#000')
        s.line(Q(xx, wy0 + 0.01), Q(xx, ys), 'HIDDEN'); s.circle(Q(xx, ys), 0.6, 'MED')
    s.dim(Q(fx[1] + 0.02, yh), Q(fx[1] + 0.02, h['face']), 2.0, value=round(h['face'] - yh, 3), chain='hk1', h=2.0)
    s.text(X0, Y0 + (wy1 - wy0) * k + 1.2, f"ปลายเหล็ก GB2 A ที่ตอม่อ {h['grid']} (ผัง) 1:20", 2.0, bold=True, kind='title')
    lx = X0 + (wx1 - wx0) * k + 7.0
    s.mtext(lx, Y0 + 17.0, [f"เอว {h['sec'].split('x')[0]}", 'งอฉาก 90°', 'หางลง (•)', f"ว่าง {h['avail']} ≥ {T['ldh12']}", f"A/5 {T['hooks'][1]['avail']}"], 2.0, lh=2.3, kind='note')

def slab_joints(P):
    """R12-S3: S1 saw-cut joint grid (yaml structure.slab joint_x / joint_y0 + n joint_dy) inside grid 1-8."""
    sl = P['structure']['slab']; y1 = P['gy']['8']
    JY = []; y = sl['joint_y0']
    while y < y1 - 1e-6: JY.append(round(y, 2)); y += sl['joint_dy']
    return list(sl['joint_x']), JY

def tb_note(P, no):
    T = P['S']['fdn']['court_tb']; C = P['site']['court']
    return (f"{no}. หลุมต้นไม้ Ø {C['tree_d']:.2f}: GB2 x {T['x']:.2f} หยุด y {T['y'][0]:.2f} / {T['y'][1]:.2f} ต่อ TB-C / GB2 A บิด {T['Tu']:.1f}/{T['phiTn']:.1f} kNm ผิวตอม่อ y {T['zone'][0]:.2f}-{T['zone'][1]:.2f}: "
            f"ปลอก {T['ties'].split()[0]} ผ่านตอม่อ + 4-DB12 y {T['Al_y'][0]:.2f}-{T['Al_y'][1]:.2f} / เหล็ก GB2 A ทุกเส้นงอฉากในตอม่อ A/4 A/5 หน้าเอวเสา (S-102 รูป 2) / PED-C รูป 4")

def s2_runs(q):
    """R15-S4: S2 joint runs as text: 'y a-b n แผง w' between the fixed ends (strip ends, D02 depression edges)."""
    out = []
    for e in q['extent']:
        cuts = [e[1]] + sorted({v for d in q['depressions'] for v in d['y'] if e[1] < v < e[3]}) + [e[3]]
        for a, b in zip(cuts[:-1], cuts[1:]):
            n = len([y for y in q['joints_y'] if a + 1e-6 < y < b - 1e-6]) + 1
            if any(abs(a - d['y'][0]) < 1e-6 and abs(b - d['y'][1]) < 1e-6 for d in q['depressions']): continue
            out.append(f"y {a:.2f}-{b:.2f} {n} แผง {(b - a) / n:.2f}")
    return ' / '.join(out)

def s2_opening_inset(s, V, P, d):
    """R16-S (round 16 item 3): 1:100 inset (masked window inside bay 7-8 of the S-103 plan, same orientation: paper right = +y, down = +x) of the D02
    depression with the catch-pit and slot-trench OPENINGS in S2, their trim bars, the edge ramp outside the box and the saw-cut joints at the box edges."""
    S2 = P['S']['fdn']['s2']; k = 10.0; ya, yb = 110.50, 113.53; xa, xb = -3.60, -1.90
    u0 = V.P((0.0, 110.92))[0]; vt = V.P((-0.6, 0.0))[1]; W = (yb - ya) * k; Hc = (xb - xa) * k; 
    Ti = lambda x, y: (u0 + (y - ya) * k, vt - 5.0 - (x - xa) * k)
    s.group('s2i'); s.top = True
    s.text(u0 + 0.6, vt - 3.0, f"{d['door']} ช่องเปิด S2 1:100", 2.0, bold=True, kind='title', mask=True)
    s.line(Ti(-1.97, ya), Ti(-1.97, yb), 'MED')                                                      # S2 edge at GB1 / glass line
    r_ = d['ramp']; xr0 = max(d['x'][0] - r_, xa); yr0, yr1 = max(d['y'][0] - r_, ya), min(d['y'][1] + r_, yb)
    s.pline([Ti(-1.97, yr0), Ti(xr0, yr0), Ti(xr0, yr1), Ti(-1.97, yr1)], 'THIN')                     # ramp toe outside the box
    s.pline([Ti(-1.97, d['y'][0]), Ti(d['x'][0], d['y'][0]), Ti(d['x'][0], d['y'][1]), Ti(-1.97, d['y'][1])], 'MED')
    for y in S2['joints_y']:
        if ya < y < yb: s.line(Ti(xa, y), Ti(-1.97, y), 'HIDDEN')
    for o_ in d['openings']:                                                                          # R17-S2: trim bars from S_calc (segments + end treatment)
        (x0, x1), (y0, y1) = o_['x'], o_['y']
        pts = [Ti(x0, y0), Ti(x1, y0), Ti(x1, y1), Ti(x0, y1)]; s.fill(pts, 0.85); s.pline(pts, 'MED', True)
        if o_['id'].endswith('CP'): s.line(pts[0], pts[2], 'XTHIN'); s.line(pts[1], pts[3], 'XTHIN')
        for b_ in o_.get('bars', []):
            (pa, pb) = b_['p']; clp = lambda q: (min(max(q[0], xa), xb), min(max(q[1], ya), yb))
            s.line(Ti(*clp(pa)), Ti(*clp(pb)), 'MED')
            for q, en in zip((pa, pb), b_['end']):
                if en == 'down': s.line(Ti(q[0], q[1] - 0.06), Ti(q[0], q[1] + 0.06), 'MED')                     # R18-S2: straight end 40 short of the S2 edge (end tick)
                elif en == 'wall':                                                                              # 90 deg into the pit-wall cage
                    q2 = Ti(q[0], q[1] + 0.06); s.line(Ti(*q), q2, 'MED'); s.circle(q2, 0.45, 'MED', fillc='#000')
    oc = d['openings'][0]; os_ = d['openings'][-1]
    para = [f"บ่อดัก {oc['x'][1] - oc['x'][0]:.2f}x{oc['y'][1] - oc['y'][0]:.2f} ศก. ({(oc['x'][0] + oc['x'][1]) / 2:.2f}, {(oc['y'][0] + oc['y'][1]) / 2:.2f}) / ร่อง {(os_['x'][1] - os_['x'][0]) * 1000:.0f} x {(os_['x'][0] + os_['x'][1]) / 2:.2f} y {os_['y'][0]:.2f}-{os_['y'][1]:.2f}",
            f"เส้นหนา 2-DB10 (ทแยงเฉพาะมุมฝั่ง x {oc['x'][0]:.2f}) / ขีดปลาย = ปลายตรง x {oc.get('x_stop', -2.01):.2f} ห่างขอบ S2 40 / จุดทึบ = งอฉากเข้าผนังบ่อ",
            f"ยุบ {d['top']:+.2f} คลุมบ่อ / ลาด {d['edge']:+.2f} นอกกรอบ {d['ramp']:.2f} (บาง) / รอยต่อ (ประ) y {d['y'][1]:.2f}"]
    yy = vt - 7.5 - Hc
    for ln in para: yy = s.para(u0 + 0.4, yy, ln, W - 1.0, 2.0, 1.9, kind='note', mask=True) - 0.3
    vb = yy - 1.0
    s.fill([(u0 - 0.6, vt + 0.6), (u0 + W + 0.6, vt + 0.6), (u0 + W + 0.6, vb), (u0 - 0.6, vb)], 1.0)
    s.rect(u0 - 0.6, vb, W + 1.2, vt + 0.6 - vb, 'THIN')
    s.group(); s.top = False

def frame_ped_inset(s, V, P, grid='3/A'):
    """R19-S1: 1:30 inset (masked window in bay 2-3 of the S-103 plan, same orientation: paper right = +y, down = +x) of a main-frame pedestal: the
    encased column web / flanges stop every GB bar that would cross them -> 90 deg standard hooks (tail vertical, dot) 25 clear of the steel; GB1 middle
    bar straight (tick, not counted). All A / B pedestals alike (B mirrored), values from S_calc fdn.ped_hooks."""
    import calc_s
    F = P['S']['fdn']; HKA = F['ped_hooks']; HK = [r_ for r_ in HKA if r_['kind'] == 'frame']; f = [f_ for f_ in P['footings'] if f_.get('grid') == grid][0]; m_ = calc_s.frame_col(P, f)
    bx = F['ped_boxes'][f['base']]                                                                          # R20: real (eccentric) box
    st = 0.15; k = 1000 / 30; xA = P['gx']['A']; ya, xa = bx[1] - st, bx[0]
    u0 = V.P((0.0, P['gy']['2'] + 0.55))[0]; vt = V.P((-1.5, 0.0))[1]; W = (bx[3] - bx[1] + 2 * st) * k
    Ti = lambda x, y: (u0 + (y - ya) * k, vt - 11.5 - (x - xa) * k)
    s.group('fpi'); s.top = True
    s.text(u0 + 0.4, vt - 2.4, f"3 ปลายเหล็ก GB 1:30", 2.0, bold=True, kind='title', mask=True)
    s.text(u0 + 0.4, vt - 5.6, f"ตอม่อ {grid} (ทุกต้น A B)", 2.0, kind='title', mask=True)
    s.pline([Ti(bx[0], bx[1]), Ti(bx[0], bx[3]), Ti(bx[2], bx[3]), Ti(bx[2], bx[1])], 'MED', True)                       # pedestal
    for y0_, y1_ in ((bx[1] - st, bx[1]), (bx[3], bx[3] + st)):                                                      # GB2 A stubs
        for xx in (xA - 0.125, xA + 0.125): s.line(Ti(xx, y0_), Ti(xx, y1_), 'THIN')
    for yy in (f['y'] - 0.125, f['y'] + 0.125): s.line(Ti(bx[2], yy), Ti(bx[2] + st, yy), 'THIN')                       # GB1 stub (from +x)
    for r_ in calc_s.steel_rects(m_['sec'], m_['p0'][0], m_['p0'][1], m_['web'], m_['id']):
        pts = [Ti(r_[0], r_[2]), Ti(r_[1], r_[2]), Ti(r_[1], r_[3]), Ti(r_[0], r_[3])]; s.fill(pts, 0.15); s.pline(pts, 'THIN', True)
    rows = [r_ for r_ in HK if r_['ped'] == grid]
    for r_ in rows:
        if r_['bar'] != 'DB16': continue
        if r_['beam'] == 'GB2 A':
            y_out = bx[1] - st + 0.02 if r_['side'] == 'S' else bx[3] + st - 0.02
            for o_ in (-0.068, 0.068):
                s.line(Ti(xA + o_, y_out), Ti(xA + o_, r_['pos']), 'MED'); s.circle(Ti(xA + o_, r_['pos']), 0.45, 'MED', fillc='#000')
        elif r_['beam'].startswith('GB1'):
            for o_ in (-0.068, 0.068):
                s.line(Ti(bx[2] + st - 0.02, f['y'] + o_), Ti(r_['pos'], f['y'] + o_), 'MED'); s.circle(Ti(r_['pos'], f['y'] + o_), 0.45, 'MED', fillc='#000')
            for sg_ in r_['straight']:
                q0, q1 = Ti(bx[2] + st - 0.02, f['y']), Ti(sg_['end'], f['y']); s.line(q0, q1, 'THIN'); s.line((q1[0] - 0.7, q1[1]), (q1[0] + 0.7, q1[1]), 'MED')
    rS = [r_ for r_ in rows if r_['beam'] == 'GB2 A' and r_['side'] == 'S' and r_['bar'] == 'DB12'][0]
    rE = [r_ for r_ in rows if r_['beam'].startswith('GB1') and r_['bar'] == 'DB16'][0]
    s.dim(Ti(bx[0], bx[1]), Ti(bx[0], rS['pos']), 1.5, value=round(rS['avail'] / 1000, 3), chain='fpi1', h=2.0)
    s.dim(Ti(bx[2], bx[3]), Ti(rE['pos'], bx[3]), -1.5, value=round(rE['avail'] / 1000, 3), chain='fpi2', h=2.0)
    q = Ti(bx[2] + st, f['y'] + 0.125); s.text(q[0] + 0.6, q[1] + 1.2, 'GB1', 2.0, va='m', kind='tag', mask=True)
    q = Ti(xA + 0.125, bx[3] + st); s.text(q[0], q[1] - 0.6, 'GB2 A', 2.0, ha='r', va='t', kind='tag', mask=True)
    g16 = [r_ for r_ in HK if r_['bar'] == 'DB16']; g12 = [r_ for r_ in HK if r_['bar'] == 'DB12']
    hk_ = [r_ for r_ in HK if r_['anch'] == 'hook']
    para = ["• งอฉาก หางลง ห่างเหล็ก 25 (รูป 4) / ขีด = GB1 กลาง ปลายตรง",
            f"ระยะ ≥ {min(r_['avail'] for r_ in hk_)} ≥ ldh {max(r_['ldh'] for r_ in hk_)} UR ≤ {max(r_['ur'] for r_ in HK):.2f}"]
    hd_ = sorted({r_['ped'] for r_ in HK if r_['anch'] == 'head'}); ck_ = [r_ for r_ in HK if r_['crank']]
    if hd_: para.append(f"{' '.join(hd_)} GB1 ริม หัวสมอ (รูป 4)")
    if ck_: para.append(f"{ck_[0]['ped']} GB1 ริม ดัด {ck_[0]['crank']} เลี่ยง CM_C5")
    wp_ = [r_ for r_ in HKA if r_['kind'] == 'post' and r_['anch'] == 'hook']; sp_ = [r_ for r_ in HKA if r_['kind'] == 'post' and r_['anch'] == 'crank']      # R19-S3
    para2 = []
    if wp_:
        b16 = [p_ for p_ in F['pedestals'] if 'BPP-016' in p_['bases']][0]['size']
        para2.append(f"• wind post {min(r_['base'] for r_ in wp_)}..{max(r_['base'] for r_ in wp_)[-3:]} GB2 งอฉากหน้าเอว ห่าง 25 ระยะ ≥ {min(r_['avail'] for r_ in wp_)} ≥ ldh {max(r_['ldh'] for r_ in wp_)}"
                     f" UR ≤ {max(r_['ur'] for r_ in wp_):.2f} / ริมดัดเข้า ≤ {max(r_['crank'] for r_ in wp_)} หลบปีก / BPP-016 ตอม่อ {b16[0]}x{b16[1]}")
    if sp_: para2.append(f"• SHS75 BPP-{' '.join(sorted({r_['base'][-3:] for r_ in sp_}))}: เหล็กริมดัด ≤ {max(r_['crank'] for r_ in sp_)} (1:6) ผ่าน ห่าง 25")
    yy = vt - 13.5 - (bx[2] + st - xa) * k - 1.5
    for ln in para: yy = s.para(u0 + 0.4, yy, ln, W - 0.8, 2.0, 2.1, kind='note', mask=True) - 0.3
    vb = yy - 1.0
    s.fill([(u0 - 0.6, vt + 0.6), (u0 + W + 0.6, vt + 0.6), (u0 + W + 0.6, vb), (u0 - 0.6, vb)], 1.0)
    s.rect(u0 - 0.6, vb, W + 1.2, vt + 0.6 - vb, 'THIN')
    if para2:                                                                        # R19-S3: other encased posts, note box in bay 4-5 (below the S3 leader)
        u1 = V.P((0.0, P['gy']['4'] + 0.35))[0]; W2 = (P['gy']['5'] - P['gy']['4'] - 0.7) * 5; v1 = vt - 8.0
        s.text(u1 + 0.4, v1 - 2.4, '3 (ต่อ) เสาอื่นในตอม่อ', 2.0, bold=True, kind='title', mask=True); y2 = v1 - 5.6
        for ln in para2: y2 = s.para(u1 + 0.4, y2, ln, W2 - 0.8, 2.0, 2.1, kind='note', mask=True) - 0.3
        s.fill([(u1 - 0.6, v1), (u1 + W2 + 0.6, v1), (u1 + W2 + 0.6, y2 - 1.0), (u1 - 0.6, y2 - 1.0)], 1.0)
        s.rect(u1 - 0.6, y2 - 1.0, W2 + 1.2, v1 - y2 + 1.0, 'THIN')
    s.group(); s.top = False

def ped_elev(s, V, P, grid='3/A'):
    """R20-S1 / R20-S2: 4 = 1:30 section along GB2 A through frame pedestal {grid} (paper right = +y as the plan, up = z): the three GB2 bar levels
    from both sides stop 25 clear of the web and ALL tails turn down (bottom tails into the pedestal below the soffit, clear of the base plate);
    notes: GB1 levels, tail clears, the headed-bar spec at 4/A 4/B with the plate-head fallback. Masked window in bays 5-7 of the S-103 plan."""
    import calc_s
    F = P['S']['fdn']; TL = F['ped_tails']; HD = F.get('headed'); f = [f_ for f_ in P['footings'] if f_.get('grid') == grid][0]; m_ = calc_s.frame_col(P, f)
    bx = F['ped_boxes'][f['base']]; st = 0.06; k = 1000 / 30; ya = bx[1] - st
    u0 = V.P((0.0, P['gy']['5'] + 0.35))[0]; uR = V.P((0.0, P['gy']['7'] - 0.35))[0]; vt = V.P((-1.5, 0.0))[1] - 1.0
    ul = u0 + 9.5; zb = vt - 9.0 - (0.85 + 0.35) * k
    T = lambda y, z: (ul + (y - ya) * k, zb + (z + 0.35) * k)
    s.group('pel'); s.top = True
    s.text(u0 + 0.4, vt - 2.4, f"4 หางเหล็ก GB ในตอม่อ 1:30", 2.0, bold=True, kind='title', mask=True)
    s.text(u0 + 0.4, vt - 6.6, f"รูปตัดตาม GB2 A ที่ {grid} (ทุกต้น)", 2.0, kind='title', mask=True)
    yb_ = bx[3] + st
    s.pline([T(bx[1], -0.25), T(bx[1], 0.85), T(bx[3], 0.85), T(bx[3], -0.25)], 'MED')                                     # pedestal
    s.line(T(ya - 0.02, -0.25), T(yb_ + 0.02, -0.25), 'MED')                                                               # cap top
    for y0_, y1_ in ((ya, bx[1]), (bx[3], yb_)):
        for z_ in (0.05, 0.85): s.line(T(y0_, z_), T(y1_, z_), 'MED')                                                      # GB2 A stubs
    d_, b_, tw_, _ = (t / 1000 for t in [float(t) for t in _re.findall(r'[\d.]+', m_['sec'])][:4])
    yc = m_['p0'][1]; hw = (tw_ if abs(m_['web'][0]) > 0.5 else d_) / 2; hb = (b_ if abs(m_['web'][0]) > 0.5 else tw_) / 2
    zp = f.get('z', -0.2); pl = [float(v) for v in f['plate'].split('PL')[1].split('x')]; tp = pl[0] / 1000; pB = pl[2] / 1000
    s.fill([T(yc - pB / 2, zp - tp), T(yc + pB / 2, zp - tp), T(yc + pB / 2, zp), T(yc - pB / 2, zp)], 0.15); s.pline([T(yc - pB / 2, zp - tp), T(yc + pB / 2, zp - tp), T(yc + pB / 2, zp), T(yc - pB / 2, zp)], 'THIN', True)
    s.fill([T(yc - hw, zp), T(yc + hw, zp), T(yc + hw, 1.0), T(yc - hw, 1.0)], 0.15)                             # web (cut)
    for yy_ in (yc - hb, yc + hb): s.line(T(yy_, zp), T(yy_, 1.0), 'THIN')                                             # flange edges beyond
    HK = {(r_['side'], r_['bar']): r_ for r_ in F['ped_hooks'] if r_['ped'] == grid and r_['beam'] == 'GB2 A'}
    for b in TL['GB2']['bars']:
        lay = 'MED' if b['db'] == 16 else 'THIN'
        for sd, y_out in (('S', ya + 0.01), ('N', yb_ - 0.01)):
            r_ = HK[(sd, f"DB{b['db']}")]
            s.line(T(y_out, b['z']), T(r_['pos'], b['z']), lay); s.line(T(r_['pos'], b['z']), T(r_['pos'], b['end']), lay)
    for z_, t_, va_ in ((0.85, '+0.85', 'm'), (0.05, '+0.05', 'm'), (zp, f"แผ่น {zp:+.2f}", 'b'), (-0.25, '-0.25', 't')):
        q = T(ya, z_); s.text(q[0] - 0.8, q[1] + (0.4 if va_ == 'b' else -0.4 if va_ == 't' else 0), t_, 2.0, ha='r', va=va_, kind='note', mask=True)
    rN = HK[('N', 'DB16')]; q = T(rN['pos'], TL['GB2']['bars'][-1]['end']); s.text(q[0] + 0.8, q[1], f"{TL['GB2']['bars'][-1]['end']:+.2f}", 2.0, va='m', kind='note', mask=True)
    G1, G2 = TL['GB1'], TL['GB2']
    para = [f"• GB2 บน {G2['bars'][0]['z']:+.2f} กลาง {G2['bars'][1]['z']:+.2f} ล่าง {G2['bars'][2]['z']:+.2f} หางลงทุกชั้น 16db ถึง {G2['bars'][0]['end']:+.2f} / {G2['bars'][1]['end']:+.2f} / "
            f"{G2['bars'][2]['end']:+.2f} ว่าง {' / '.join(str(c_) for c_ in G2['clear'])} / หางล่างในตอม่อ เหนือแผ่นฐาน {G2['plate_clear']}",
            f"• GB1 บน {G1['bars'][0]['z']:+.2f} → {G1['bars'][0]['end']:+.2f} ล่าง {G1['bars'][1]['z']:+.2f} → {G1['bars'][1]['end']:+.2f} (ใต้ท้อง +0.35) ห้ามงอหางขึ้น"]
    if HD:
        hdp = (f"• หัวสมอ {' '.join(HD['peds'])} GB1 ริม {HD['bar']}: Abrg ≥ 4Ab {HD['Abrg_req']} (หัว Ø ≥ {HD['head_d']}) {HD['spec']} / ผิวรับแรงหัว ≥ {HD['ldt']} จากผิวตอม่อ (มี {HD['avail']}) "
               f"/ หุ้มหัว ≥ 2db / ผู้รับเหมาส่งตัวอย่างก่อนสั่ง / ทางเลือก PL50x50x12 รู Ø 18 สอดเหล็ก เชื่อม fillet 8 สองหน้า WPS อนุมัติ ({HD['phiRw']:.0f} ≥ As fy {HD['T']:.0f} kN)")
    un = T(yb_, 0)[0] + 8.0; yy = vt - 2.4
    for ln in para: yy = s.para(un, yy, ln, uR - un - 0.4, 2.0, 2.1, kind='note', mask=True) - 0.3
    yy = min(yy, zb - 2.5) - 2.0
    if HD: yy = s.para(u0 + 0.4, yy, hdp, uR - u0 - 0.8, 2.0, 2.35, kind='note', mask=True) - 0.3
    vb = yy - 1.0
    s.fill([(u0 - 0.6, vt + 0.6), (uR + 0.6, vt + 0.6), (uR + 0.6, vb), (u0 - 0.6, vb)], 1.0)
    s.rect(u0 - 0.6, vb, uR - u0 + 1.2, vt + 0.6 - vb, 'THIN')
    s.group(); s.top = False

def s103(P):
    s = Sheet('S-103', 'ผังพื้นชั้นล่างและคานคอดิน', 'S', '1:200')
    V = D.plan_view(s, 200, oy=250, x_top=-7.6)
    D.grids(s, V); D.grid_dims(s, V)
    gb1, gb2 = grade_beams(P)
    for a, b in gb2: beam2(V, a, b, 0.25, 'MED')
    for a, b in gb1: beam2(V, a, b, 0.25, 'THIN')
    JX, JY = slab_joints(P)                                                # R12-S3: saw-cut joint grid from yaml, dimensioned
    for y in JY: V.line((-1.97, y), (16.86, y), 'HIDDEN')
    for x in JX: V.line((x, 67.75), (x, 117.25), 'HIDDEN')
    ys_ = [P['gy']['1']] + JY + [P['gy']['8']]
    for a_, b_ in zip(ys_[:-1], ys_[1:]): s.dim(V.P((17.3, a_)), V.P((17.3, b_)), -3.0, value=round(b_ - a_, 2), chain='s103j', h=2.0)
    D.x_chain(s, V, 118.0, [-1.97] + JX + [P['gx']['B']], off=4.0, chain='s103jx')
    court_tb(s, V, P, 'หมายเหตุ 3')
    q = V.P((3.5, 81.85)); s.mtext(q[0], q[1], ['S1 พื้นวางบนดิน', 'หนา 0.15 ม. FFL +1.00', 'DB12@0.20 กลางหนา'], 2.0, lh=2.2, mask=True, kind='tag'); s.tag('slab', 'S1')
    leader(s, V.P((-3.0, 100.75)), V.P((-6.4, 104.7)), 'S2 (หมายเหตุ 5)'); s.tag('slab', 'S2')
    CSL = P['S']['fdn']['court_slab']; cb = CSL['extent']                    # R14-S4: court slab S3 outline + saw-cut joints (from S_calc)
    V.pline([(cb[0], cb[1]), (cb[2], cb[1]), (cb[2], cb[3]), (cb[0], cb[3])], 'THIN', True)
    for a_, b_ in CSL['joints']['saw']: V.line(tuple(a_), tuple(b_), 'HIDDEN')
    leader(s, V.P((-2.6, 90.8)), V.P((-0.6, 89.2)), 'S3 + TR-C (หมายเหตุ 6 รูป 2)', ha='r', mask=True); s.tag('slab', 'S3'); s.tag('gbeam', 'TR-C')
    S2 = P['S']['fdn']['s2']                                                # R15-S4: S2 saw-cut joints across the walkway + D02 depression (R15-A1)
    for y in S2['joints_y']: V.line((S2['joint_x'][0], y), (S2['joint_x'][1], y), 'HIDDEN')
    for d in S2['depressions']:
        V.pline([(d['x'][0], d['y'][0]), (d['x'][1], d['y'][0]), (d['x'][1], d['y'][1]), (d['x'][0], d['y'][1])], 'MED', True)
        V.line((d['x'][0], d['y'][0]), (d['x'][1], d['y'][1]), 'XTHIN'); V.line((d['x'][0], d['y'][1]), (d['x'][1], d['y'][0]), 'XTHIN')
        q = V.P((d['x'][0], (d['y'][0] + d['y'][1]) / 2)); leader(s, q, (q[0] + 3.0, q[1] + 9.0), f"{d['door']} ยุบ {d['top']:+.2f} (หมายเหตุ 5)", mask=True)
        for o_ in d.get('openings', []):                                   # R16-S3: catch pit + slot trench = S2 openings (1:200 outline, 1:100 inset)
            V.fill([(o_['x'][0], o_['y'][0]), (o_['x'][1], o_['y'][0]), (o_['x'][1], o_['y'][1]), (o_['x'][0], o_['y'][1])], 0.35)
        if d.get('openings'): s2_opening_inset(s, V, P, d)
    front_edge_plan(s, V, P, 'S-105 รูป 1', pkr=False, ewt='EW-E')     # R17: short label, clear of RP1-LB
    frame_ped_inset(s, V, P)                                                # R19-S1: GB bar ends at the encased frame columns (bay 2-3 window)
    ped_elev(s, V, P)                                                       # R20-S1 / S2: tails in elevation + headed spec (bays 5-7 window)
    LB = P['S']['r10'].get('rp1_landing')                                      # R17-S6 / A6: RP1 bottom landing slab on grade RP1-LB (S_calc), thickened street edge dashed
    if LB:
        b_ = LB['box']; V.pline([(b_[0], b_[1]), (b_[2], b_[1]), (b_[2], b_[3]), (b_[0], b_[3])], 'MED', True)
        V.line((b_[0] + LB['thick']['b'], b_[1]), (b_[0] + LB['thick']['b'], b_[3]), 'HIDDEN')
        q = V.P((b_[2] - 0.30, b_[3] - 0.12)); qt = (q[0] + 4.5, q[1] + 39.0); s.line(q, qt, 'THIN'); s.circle(q, 0.5, 'THIN', fillc='#000')
        s.mtext(qt[0] - 1.0, qt[1] + 1.0, [f"RP1-LB ชานพักล่างทางลาด {LB['z']:+.2f} พื้นวางบนดิน หนา {LB['h']:.2f} {LB['bars']} บนทราย 50 + ดินบดอัด 95 %",
                                         f"{LB['edges']['street']} (เส้นประ) / {LB['edges']['south']}", f"ขอบเหนือ{LB['edges']['north']} / {LB['edges']['east']} (S_calc RP1-LB)"],
                2.0, lh=1.7, ha='r', kind='note', mask=True)
        s.tag('slab', 'RP1-LB')
    q = V.P((-4.84, 71.0)); s.text(q[0] + 2.0, q[1], 'GB2', 2.0, va='b', mask=True, kind='tag'); s.tag('gbeam', 'GB2')
    q = V.P((6.0, 74.65)); s.text(q[0], q[1] + 1.0, 'GB1', 2.0, ha='c', va='b', mask=True, kind='tag'); s.tag('gbeam', 'GB1')
    s.view_title(26, 104, 'ผังพื้นชั้นล่างและคานคอดิน', '1:200', num='1'); s.north(122, 101, ang=-90); s.scale_bar(26, 92, 200)
    sl = P['structure']['slab']
    notes(s, 138, 116, ['หมายเหตุ', f"1. {sl['joint']} (เส้นประ) แนว x {' / '.join(f'{x:.2f}' for x in JX)} และ y {JY[0]:.2f} + {sl['joint_dy']:.2f}n ตามมิติ (CW4 ดู S-402 ข้อ 7)", f"2. รองพื้น: {sl['base']}", '3. ช่องเปิดพื้นสำหรับท่อ ดู SN-101 / SN-102 ก่อนเท ห้ามเจาะภายหลัง / TB-C รอบหลุมต้นไม้ (เส้นประ) ห่างหลุม ≥ ' + f"{min(P['S']['fdn']['court_tb']['clr']):.2f}" + ' เหล็ก TB-C งอฉากใน GB2 A (S-102 รูป 2)',
                        (lambda c: f"4. จุดยึด auto-belay ที่พื้น (งานบริษัทยิม) ใช้ chemical anchor ฝังไม่เกิน 100 มม. ห้ามตัดเหล็กเสริม / บล็อก CW4 (CW4-S1): ขาละ ≤ {c['N_all']:.0f} kN แผ่นรอง ≥ {c['plate']:.0f}x{c['plate']:.0f}x12 มม. ศูนย์ขาห่างขอบพื้น รอยต่อตัด และรอยต่อเท ≥ {c['edge_min']:.2f} ม. ระยะขา ≥ 1.0 ม. ถอน ≤ {c['T_all']:.1f} kN ต่อพุก M12 ฝัง 100 / พิกัดรอยต่อและแถบห้ามวางขา ดู S-402 ข้อ 7")(next(i for i in P['S']['r10']['items'] if i['id'] == 'CW4-S1')),
                        (lambda q: f"5. S1 หนา 0.15 FFL +1.00 DB12@0.20 กลางหนา UR {P['S']['fdn']['slab']['ur']:.2f} / S2 ทางเดินหน้า x {q['extent'][0][0]:.2f}..{q['extent'][0][2]:.2f} (เว้น S3) หนา {q['t']:.2f} ท้อง {q['soffit']:+.2f} หลัง {q['top']:+.2f} DB10@0.20 สองทาง กลางหนา UR {q['ur']:.2f} "
                                   f"/ S2 รอยต่อตัด 40 ภายใน 24 ชม. ขวางทาง (เส้นประ) แผงเท่า {s2_runs(q)} / " + ' / '.join(f"หน้า {d['door']} ยุบ {d['top']:+.2f} x {d['x'][0]:.2f}..{d['x'][1]:.2f} y {d['y'][0]:.2f}-{d['y'][1]:.2f} ลาดลง {d['fall_to']} ขอบลาดขึ้น {d['edge']:+.2f} ใน {d['ramp']:.2f} (กากบาท)" + (" / ช่องเปิดบ่อดัก + ร่องราง (ทึบ) รูปขยาย 1:100" if d.get('openings') else '') for d in q['depressions']))(P['S']['fdn']['s2']),
                        (lambda c: f"6. S3 พื้นคอร์ต (เส้นบาง / รอยต่อตัดเส้นประ) ท้อง {c['soffit']:+.2f} หลัง {c['top'][1]:+.2f} ที่ขอบ ถึง {c['top'][0]:+.2f} ที่หลุม (หนา {c['t'][0] * 1000:.0f}-{c['t'][1] * 1000:.0f}) ขอบ CP-C {c['z_cp']:+.2f} / {c['rebar'].split()[0]} กลางหนา UR {c['ur']:.2f} / ตัดรอยต่อ y {c['joints']['saw'][0][0][1]:.2f} และ x {c['joints']['saw'][2][0][0]:.2f} / รอยต่อแยก 12 มม. รอบ TR-C CP-C เสา แนวกระจก ผิว EW-C x {c['x_in']:.2f} (รูป 2) "
                                   f"/ แนวกระจกช่วงราง y {c['levels']['glass_strip_y'][0]:.2f}-{c['levels']['glass_strip_y'][1]:.2f} {c['levels']['glass_strip']:+.2f} = ธรณี D01 ลาดลงราง x {c['levels']['channel']['x']:.2f} (ตะแกรง {c['levels']['channel']['top'][1]:+.2f}..{c['levels']['channel']['top'][0]:+.2f}) นอกช่วง {c['levels']['glass_edge']:+.2f}")(P['S']['fdn']['court_slab']),
                        ], w=204)
    for r in ('SN-101', 'SN-102', 'S-102'): s.ref(r)
    # GB sections
    for i, (gid, h, bars) in enumerate((('GB1', 0.50, (3, 3, 0)), ('GB2', 0.80, (2, 2, 2)))):
        x0, y0, k = 30 + i * 28, 30, 50.0
        s.rect(x0, y0, 0.25 * k, h * k, 'THICK'); s.rect(x0 + 2, y0 + 2, 0.25 * k - 4, h * k - 4, 'THIN')
        for j in range(bars[0]): s.circle((x0 + 3.5 + j * (0.25 * k - 7) / max(1, bars[0] - 1), y0 + h * k - 3.5), 0.8, 'MED', fillc='#000')
        for j in range(bars[1]): s.circle((x0 + 3.5 + j * (0.25 * k - 7) / max(1, bars[1] - 1), y0 + 3.5), 0.8, 'MED', fillc='#000')
        if bars[2]:
            for sx in (x0 + 3.5, x0 + 0.25 * k - 3.5): s.circle((sx, y0 + h * k / 2), 0.6, 'MED', fillc='#000')
        s.text(x0 + 0.125 * k, y0 - 3, f'{gid} 1:50', 2.2, ha='c', va='t', bold=True, kind='title')
    s.text(30, 78, 'รูปตัดคานคอดิน (ดูตาราง S-102)', 2.2, bold=True, kind='title')
    for i, (gid, h) in enumerate((('GB1', 0.50), ('GB2', 0.80))):
        x0, y0 = 30 + i * 28, 30
        s.text(x0 + 13.5, y0 + h * 50 - 1.0, '+0.85', 2.0, va='m', kind='level'); s.text(x0 + 13.5, y0 + 1.0, f'{0.85 - h:+.2f}', 2.0, va='m', kind='level')
    # detail: GB1 into the pedestal of a single-pile F4 cap (levels from S-102 / S_calc)
    cx = 140.0; Z = lambda z: 14.0 + (z + 1.10) * 19.0; k_ = 19.0
    s.line((cx - 42, Z(1.00)), (cx + 42, Z(1.00)), 'MED'); s.line((cx - 42, Z(0.85)), (cx - 4, Z(0.85)), 'THIN'); s.line((cx + 4, Z(0.85)), (cx + 42, Z(0.85)), 'THIN')
    s.rect(cx - 0.20 * k_, Z(-0.25), 0.40 * k_, (0.85 + 0.25) * k_, 'THICK')
    s.rect(cx - 0.35 * k_, Z(-0.85), 0.70 * k_, 0.60 * k_, 'THICK')
    s.rect(cx - 0.11 * k_, Z(-1.10), 0.22 * k_, 0.25 * k_, 'MED')
    for sg in (-1, 1):
        xa, xb = cx + sg * 0.20 * k_, cx + sg * 42
        s.line((xa, Z(0.35)), (xb, Z(0.35)), 'THICK'); s.line((xa, Z(0.85)), (xb, Z(0.85)), 'THICK')
        xh = cx - sg * 0.12 * k_
        s.line((xb, Z(0.79)), (xh, Z(0.79)), 'MED'); s.line((xh, Z(0.79)), (xh, Z(0.79) - 0.20 * k_), 'MED')
        s.line((xb, Z(0.41)), (xh, Z(0.41)), 'MED'); s.line((xh, Z(0.41)), (xh, Z(0.41) + 0.20 * k_), 'MED')
    for z_, tx in ((1.00, 'FFL +1.00'), (0.85, '+0.85'), (0.35, '+0.35'), (-0.25, '-0.25'), (-0.85, '-0.85')):
        s.text(cx - 44, Z(z_), tx, 2.0, ha='r', va='m', kind='level')
    xt = cx + 48
    leader(s, (cx + 30, Z(0.60)), (xt, Z(0.95)), 'GB1 0.25 x 0.50 (หลังคาน +0.85 = ใต้พื้น S1)')
    leader(s, (cx - 0.12 * k_, Z(0.70)), (xt, Z(0.55)), 'GB1 ผ่านตอม่อ ปลายงอฉาก 12db / เสาโครง รูป 3')
    leader(s, (cx + 0.20 * k_, Z(0.0)), (xt, Z(0.15)), 'ตอม่อตามตาราง S-102 (ปลอกถี่ RB9@0.10 ช่วง GB1)')
    leader(s, (cx + 0.35 * k_, Z(-0.55)), (xt, Z(-0.30)), 'ฐาน F4 0.70 x 0.70 x 0.60 เข็มเดี่ยว (หลังฐาน -0.25)')
    leader(s, (cx + 0.11 * k_, Z(-1.0)), (xt, Z(-0.75)), 'เข็ม I-0.22 คลาดศูนย์ ≤ 75 มม. (โมเมนต์ลง GB1 สองทิศ S_calc)')
    s.text(cx + 48, 12.5, 'รอยต่อ GB กับตอม่อ F4 (ไม่มีเหล็กเสาในตอม่อ) 1:50', 2.2, bold=True, kind='title')
    court_slab_detail(s, P)
    return s

def court_slab_detail(s, P):
    """R14-S4: section 1:20 through the court slab S3 edge at the tree-pit ring TR-C (isolation joint, ring bars / links, grate seat), S_calc."""
    C = P['S']['fdn']['court_slab']; R = P['S']['fdn']['tree_ring']; k = 50.0
    u0, z0, ox, oz = -0.30, 0.60, 272.0, 26.0                                             # u = radial, + toward the pit centre (ring outer face u = 0)
    T = lambda u, z: (ox + (u - u0) * k, oz + (z - z0) * k)
    zt, zs, j = C['top'][0], C['soffit'], 0.012
    pts = [T(u0, zs), T(-j, zs), T(-j, zt), T(u0, zt + 0.004)]; s.fill(pts, 0.88); s.pline(pts, 'MED', True)     # slab (top rising to +1.00 away from the pit)
    s.line(T(u0, zs - 0.05), T(-j, zs - 0.05), 'XTHIN')                                    # sand bed 50
    s.line(T(u0 + 0.02, (zs + zt) / 2), T(-j - 0.03, (zs + zt) / 2), 'MED')                # DB10@0.25 mid depth
    for u_ in (-0.25,): s.circle(T(u_, (zs + zt) / 2 - 0.012), 0.35, 'MED', fillc='#000')
    s.line(T(-j / 2, zs), T(-j / 2, zt), 'THICK')                                           # isolation joint 12
    rb, rh = R['b'], R['h']; zb = R['bottom']; cv = R['cover']
    pts = [T(0, zb), T(rb, zb), T(rb, zt), T(0, zt)]; s.fill(pts, 0.80); s.pline(pts, 'MED', True)
    s.rect(*T(cv, zb + cv), (rb - 2 * cv) * k, (rh - 2 * cv) * k, 'THIN')                    # closed link RB6
    for zz in (zt - cv - 0.006 - 0.006, zb + cv + 0.006 + 0.006): s.circle(T(rb / 2, zz), 0.3, 'MED', fillc='#000')
    s.rect(*T(-0.03, zb - 0.05), (rb + 0.06) * k, 0.05 * k, 'XTHIN')                         # lean concrete 50
    s.pline([T(rb - 0.05, zt), T(rb - 0.05, zt - 0.05), T(rb, zt - 0.05)], 'THIN')            # L50x50x5 grate seat
    s.rect(*T(rb, zt - 0.03), 0.17 * k, 0.03 * k, 'THIN')                                    # grate (cut), flush +0.98
    s.line(T(u0 + 0.02, zb + 0.02), T(u0 + 0.02, zs - 0.06), 'XTHIN')
    for z_ in (zt, zs, zb):
        q = T(u0, z_); s.line((q[0] - 3.0, q[1]), (q[0], q[1]), 'XTHIN'); s.text(q[0] - 3.4, q[1], lv(z_), 2.0, ha='r', va='m', kind='level')
    s.dim(T(0, zb - 0.06), T(rb, zb - 0.06), -2.0, value=rb, chain='trc1', h=2.0)
    lx = 305.0
    leader(s, T(-0.20, zt - 0.02), (lx, 52.0), f"S3 {C['rebar'].split()[0]} กลางหนา")
    leader(s, T(-j / 2, (zs + zt) / 2 + 0.02), (lx, 47.6), 'รอยต่อแยก 12 + ซีล PU')
    leader(s, T(rb / 2, zt - cv - 0.012), (lx, 43.2), f"TR-C {R['b'] * 1000:.0f}x{R['h'] * 1000:.0f} {R['rebar'].split(' (')[0]}")
    leader(s, T(cv, (zb + zt) / 2), (lx, 38.8), f"{R['links']} หุ้ม {R['cover'] * 1000:.0f}")
    leader(s, T(rb + 0.08, zt - 0.015), (lx, 34.4), f"ตะแกรง {lv(R['top'])} บน L50x50x5")
    leader(s, T(rb / 2, zb - 0.025), (lx, 30.0), 'หยาบ 50 บนดินบดอัด 95%')
    s.text(lx + 1.0, 25.6, f"Ø {R['D']:.2f} / หลุม Ø {R['pit_D']:.2f} + กันราก", 2.0, va='m', kind='note')   # R15-A3 pit wall / under-ring
    s.view_title(270, 16, 'พื้นคอร์ต S3 / วงแหวน TR-C', '1:20', num='2')
    s.ref('A-702')

# ------------------------------------------------------------------ S-104 base plates
def bpf_cap_section(s, P, ox, oy, base='BPF-003'):
    """R24-S1 / S2: 1:30 section along x through a BPF fixed base (typical BPF-003 M36, M24 values in the legend): pedestal verticals continuous to the cap
    bottom mat with a 90 deg hook, headed anchors, 35 deg breakout cone with the development lengths, embed / hef definitions, lug pocket and the
    cap top mat shifted beside the pocket. Values from S_calc fdn.anchors."""
    import calc_s
    A = P['S']['fdn']['anchors']; TM = A['topmat']; R = {r['id']: r for r in A['bpf']}; r = R[base]; r24 = [q for q in A['bpf'] if q['anchors'].endswith('M24')][0]
    c = [c for c in P['conn']['connections'] if c['id'] == base][0]; xc = c['at'][0]; bl = [P['conn']['bolts'][i]['p'] for i in c['bolts']]
    fx = max(abs(p[0] - xc) for p in bl); d = int(r['anchors'].split('M')[1]) / 1000
    tp, N, Bp = (float(v) / 1000 for v in _re.findall(r'\d+', c['spec']['plate'])[:3]); emb = int(_re.search(r'embed (\d+)', c['spec']['anchors']).group(1))
    f = [f for f in P['footings'] if f['base'] == base][0]; m_ = calc_s.frame_col(P, f); hc = float(_re.findall(r'[\d.]+', m_['sec'])[0]) / 1000
    zp = c['at'][2]; zpb = zp - tp; zs = round(zpb - 0.05, 3); zend = zpb - emb / 1000; zh = r['z_head']; zhk = r['z_hook']; capb = -0.25 - r['cap'][2]
    pa = r['ped'][0] / 2000; xb = pa - 0.057; tl = A['lug'][[q['id'] for q in A['lug']].index(base)]; pkx = tl['pocket'][1] / 2000; pkz = zs - tl['pocket'][2] / 1000
    k = 1000 / 30; xmin, xmax, zmin = -0.62, 0.80, capb - 0.06
    T = lambda x, z: (ox + (x - xmin) * k, oy + (z - zmin) * k)
    s.group('bpfsec')
    zz = lambda x0, z0, z1: s.pline([T(x0, z0), T(x0, (2 * z0 + z1) / 3), T(x0 - 0.03, (z0 + z1) / 2), T(x0 + 0.03, (z0 + z1) / 2), T(x0, (z0 + 2 * z1) / 3), T(x0, z1)], 'THIN')
    xr = N / 2 + 0.025
    s.pline([T(xmin, -0.25), T(-xr, -0.25), T(-xr, zs), T(-pkx, zs), T(-pkx, pkz), T(pkx, pkz), T(pkx, zs), T(xr, zs), T(xr, -0.25), T(xmax, -0.25)], 'THICK')   # cap top, recess, pocket
    s.line(T(xmin, capb), T(xmax, capb), 'THICK'); zz(xmin, capb, -0.25); zz(xmax, capb, -0.25)
    s.pline([T(-pa, -0.25), T(-pa, 0.85), T(pa, 0.85), T(pa, -0.25)], 'THICK')                                       # pedestal
    s.fill([T(-xr, zs), T(xr, zs), T(xr, zpb), T(-xr, zpb)], 0.92); s.fill([T(-pkx, pkz), T(pkx, pkz), T(pkx, zs), T(-pkx, zs)], 0.92)     # grout
    s.fill([T(-N / 2, zpb), T(N / 2, zpb), T(N / 2, zp), T(-N / 2, zp)], 0.3)                                     # plate
    s.fill([T(-hc / 2, zp), T(hc / 2, zp), T(hc / 2, 0.95), T(-hc / 2, 0.95)], 0.88)                               # encased column
    for sx in (-1, 1): s.line(T(sx * hc / 2, zp), T(sx * hc / 2, 0.95), 'MED')
    s.fill([T(-0.014, zpb - 0.150), T(0.014, zpb - 0.150), T(0.014, zpb), T(-0.014, zpb)], 0.3)                    # lug
    for sx in (-1, 1):                                                                                             # anchors: rod, washer, nuts
        x = sx * fx; s.line(T(x, zend), T(x, zp + 0.06), 'MED')
        s.fill([T(x - 0.04, zh - 0.012), T(x + 0.04, zh - 0.012), T(x + 0.04, zh), T(x - 0.04, zh)], 0.0)
        s.rect(*T(x - 0.75 * d, zend), 1.5 * d * k, d * k, 'MED'); s.rect(*T(x - 0.75 * d, zp), 1.5 * d * k, 0.6 * d * k, 'THIN')
    for sx in (-1, 1):                                                                                             # pedestal verticals + hook / R25-S1 head (c/c < 6db)
        if r['end'] == 'hook': s.pline([T(sx * xb, 0.80), T(sx * xb, zhk), T(sx * (xb - 0.192), zhk)], 'THICK')
        else:
            ze = zhk - 0.008; s.line(T(sx * xb, 0.80), T(sx * xb, ze + 0.012), 'THICK')
            s.fill([T(sx * xb - 0.025, ze), T(sx * xb + 0.025, ze), T(sx * xb + 0.025, ze + 0.012), T(sx * xb - 0.025, ze + 0.012)], 0.0)
    zbm = capb + 0.075 + 0.008; s.line(T(xmin + 0.05, zbm + 0.016), T(xmax - 0.05, zbm + 0.016), 'MED')          # bottom mat
    for i in range(-3, 5): s.circle(T(i * 0.2 - 0.05, zbm), 0.25, 'MED', fillc='#000')
    zt0, zt1 = TM['z']; gx = pkx + 0.031                                                                          # top mat: x bars broken at the pocket (shifted aside in y), y bars clear
    s.line(T(xmin + 0.05, zt0), T(-xr - 0.0, zt0), 'MED'); s.line(T(xr, zt0), T(xmax - 0.05, zt0), 'MED')
    s.line(T(-xr, zt0), T(-gx, zt0), 'HIDDEN'); s.line(T(gx, zt0), T(xr, zt0), 'HIDDEN')
    for xx in (-0.5, -0.3, -0.1, 0.1, 0.3, 0.5, 0.7): s.circle(T(xx, zt1), 0.22, 'THIN', fillc='#000')
    xw = fx + 0.04; zc = zh + (xb - xw) / 1.5                                                                    # 35 deg cone from the washer edge (tension side +x)
    s.line(T(xw, zh), T(xmax, zh + (xmax - xw) / 1.5), 'HIDDEN'); s.line(T(fx - 0.04, zh), T(fx - 0.04 - 1.5 * (zs - zh), zs), 'HIDDEN')
    s.circle(T(xb, zc), 0.6, 'MED')
    q = T(xb, zc); s.text(q[0] + 0.9, (q[1] + T(0, zhk)[1]) / 2, f"≥ {r['below_min']}", 2.0, ha='l', va='m', kind='note', mask=True)
    s.text(T(pa, 0)[0] + 0.8, T(0, 0.30)[1], f"≥ {r['above_min']}", 2.0, ha='l', va='m', kind='note', mask=True)
    s.dim(T(-fx, zpb), T(-fx, zend), -0.6, value=emb / 1000, h=2.0)
    s.dim(T(fx - 0.06, zs), T(fx - 0.06, zh), 1.2, value=r['hef'] / 1000, h=2.0)
    for z_, t_ in ((0.85, '+0.85'), (-0.25, '-0.25'), (zh, f'{zh:+.2f}'), (zhk, f'{zhk:+.3f}'), (capb, f'{capb:+.2f}')):
        q = T(xmin, z_); s.text(q[0] - 0.8, q[1], t_, 2.0, ha='r', va='m', kind='note', mask=True)
    for n_, (x_, z_) in enumerate([(-xb + 0.07, 0.20), (-xb + 0.13, zhk + 0.07), (-fx + 0.11, zh - 0.03), (xb + 0.13, zc + 0.04), (-fx - 0.16, zend - 0.01), (0.0, pkz - 0.04), (0.5, zt0 - 0.08)], 1):
        q = T(x_, z_); s.circle(q, 1.4, 'THIN'); s.text(q[0], q[1], str(n_), 2.0, ha='c', va='m', kind='tag')
    e24 = int(_re.search(r'embed (\d+)', [c_ for c_ in P['conn']['connections'] if c_['id'] == r24['id']][0]['spec']['anchors']).group(1))
    lg = [f"1 เหล็กยืน DB16 เส้นเดียว +0.80 ถึงเหล็กล่าง ไม่ต่อทาบ (ห้ามช่วงหลังฐานราก ถึงระนาบแตก + ld {A['ld']})",
          (f"2 หัวสมอ DB16 (S-103 รูป 4) บนเหล็กล่าง {zhk - 0.008:+.3f} (ระยะ {r['s_cc']:.0f} < 6db) / {' '.join(q[-3:] for q in A['hook_ids'])} งอฉาก หาง 192" if r['end'] == 'head' else f"2 งอฉากบนเหล็กล่าง หาง 192 (12db) ที่ {zhk:+.3f}"),
          f"3 สลัก BPF ไม่งอ หัว PL12x80x80 + น็อต M36 {zh:+.2f} / M24 {r24['z_head']:+.2f}",
          f"4 ระนาบแตก 35°: ใต้ ≥ {A['below_head']} ≥ ldt {A['ldt16']} (งอ {A['below_hook']} ≥ ldh {A['ldh']}) บน ≥ {min(q['above_min'] for q in A['bpf'])} ≥ ld {A['ld']}",
          f"5 ฝัง {emb}/{e24} = ใต้แผ่นฐานถึงปลายสลัก / hef {r['hef']}/{r24['hef']} = ผิว grout ถึงบนแผ่นยึด",
          f"6 lug ในช่องเว้น {zs:+.2f}..{pkz:+.2f} เท grout พร้อมแผ่น",
          f"7 ช่อง lug: {TM['rule']}"]
    yy = oy + (0.95 - zmin) * k
    for ln in lg: yy = s.para(T(xmax, 0)[0] + 3.0, yy, ln, 41, 2.0, 2.15, kind='note') - 0.4
    s.view_title(ox - 4, oy + (0.95 - zmin) * k + 8, f'รูปตัดตอม่อ BPF บนฐานราก ({base} ทั่วไป)', '1:30', num='3')
    s.group()
    return min(yy, oy)

def s104(P):
    s = Sheet('S-104', 'แผ่นฐานเสาและสลักยึด', 'S', 'ตามระบุ')
    groups = collections.OrderedDict()
    for b in sorted(P['S']['bases'], key=lambda b: (b['id'][:3], b['plate'])):
        groups.setdefault((b['plate'], b['anchors']), []).append(b)
    rows = []; codes = []
    for i, ((pl, an), bs) in enumerate(groups.items()):
        c = f'BP{i + 1}'; codes.append(c)
        kind = 'ยึดแน่น' if bs[0]['id'].startswith('BPF') else 'ยึดหมุน'
        rows.append([c, kind, pl, an, f"{max(b['ur'] for b in bs):.2f}", ' '.join(b['id'].replace('BPF-', 'F').replace('BPP-', 'P') for b in bs), f'{len(bs)}'])
    s.notes['schedule'] = {'base': codes}
    code_of = {b['id']: c for c, (k, bs) in zip(codes, groups.items()) for b in bs}
    V = View(s, 168, 32, 300, w0=(66.6, -18.0), axes=('y', '-x'))
    D.grids(s, V, bubble_r=2.2)
    placed = [(it['bbox'][0], it['bbox'][1], it['bbox'][2], it['bbox'][3]) for it in s.items if it['t'] == 'text' and it.get('kind') == 'grid']
    for b in P['S']['bases']:
        q = V.P((b['at'][0], b['at'][1])); placed.append((q[0] - 0.8, q[1] - 0.8, q[0] + 0.8, q[1] + 0.8))
    for b in P['S']['bases']:
        q = V.P((b['at'][0], b['at'][1])); s.rect(q[0] - 0.6, q[1] - 0.6, 1.2, 1.2, 'MED')
        tq = place(s, q, code_of[b['id']], 2.0, placed, [(0, 3.0), (0, -3.0), (5, 0), (-5, 0), (5, 3), (-5, 3), (5, -3), (-5, -3), (0, 6), (0, -6), (6, 6), (-6, 6), (6, -6), (-6, -6), (0, 9), (0, -9), (10, 0), (-10, 0)], kind='tag')
        d = np.hypot(tq[0] - q[0], tq[1] - q[1])
        if d > 4.0:  # far tag: short leader so the code reads against its own base
            u = ((tq[0] - q[0]) / d, (tq[1] - q[1]) / d); s.line((q[0] + u[0] * 0.9, q[1] + u[1] * 0.9), (tq[0] - u[0] * 2.6, tq[1] - u[1] * 1.6), 'THIN')
        s.tag('base', code_of[b['id']])
    s.view_title(168, 20, 'ผังตำแหน่งแผ่นฐานเสา', '1:300', num='2'); s.north(150, 44, ang=-90)
    s.text(26, 274, 'ตารางแผ่นฐานเสา (รหัสฐานตาม connections.json: BPF = ยึดแน่น BPP = ยึดหมุน)', 2.6, bold=True, kind='title')
    yy = s.table(26, 270, [('รหัส', 12, 'c'), ('ชนิด', 14, 'c'), ('แผ่นฐาน', 26, 'c'), ('สลักยึด', 76, 'l'), ('UR', 10, 'c'), ('เลขฐาน (F = BPF-, P = BPP-)', 66, 'l'), ('จำนวน', 12, 'c')], rows, h=2.0, wrap=True)
    bpf_cap_section(s, P, 254, 186)                                                    # R24-S1 / S2
    x0, y0 = 50, min(yy - 27, 113)                                                      # R23: room for the BPF anchor-reinforcement table below
    s.view_title(26, y0 + 47.5, 'รายละเอียดฐานเสาทั่วไป', '-', num='1')
    A = P['S']['fdn']['anchors']; LG = A['lug']; pk = LG[0]['pocket']                 # R23-S1 / S3: BPF headed (left), BPP hooked (right), BPF lug in a grouted pocket
    kz = 0.08; hw_ = (max(l_['pocket'][1] for l_ in LG)) * kz / 2; xl = x0 + 15
    s.line((x0 - 30, y0), (xl - hw_, y0), 'THICK'); s.line((xl + hw_, y0), (x0 + 60, y0), 'THICK'); s.rect(x0 - 2, y0 + 4, 34, 2.5, 'MED'); s.rect(x0 + 10, y0 + 6.5, 10, 36, 'MED')
    s.pline([(xl - hw_, y0), (xl - hw_, y0 - pk[2] * kz), (xl + hw_, y0 - pk[2] * kz), (xl + hw_, y0)], 'THICK')          # pocket
    s.rect(xl - 0.9, y0 + 4 - 150 * kz, 1.8, 150 * kz, 'MED')                                                           # lug 150 below the plate
    s.line((x0 - 30, y0 + 3), (x0 + 60, y0 + 3), 'THIN')
    for ax in (x0 + 2, x0 + 28):
        s.line((ax, y0 - 22), (ax, y0 + 9), 'MED'); s.rect(ax - 2, y0 + 6.5, 4, 1.5, 'THIN')
    s.rect(x0 + 2 - 3.2, y0 - 22, 6.4, 1.0, 'MED'); s.rect(x0 + 2 - 1.4, y0 - 23.4, 2.8, 1.4, 'MED')                      # BPF: plate washer + nut at the embedded end
    s.line((x0 + 28, y0 - 22), (x0 + 32, y0 - 22), 'MED')                                                               # BPP: hook 4d
    leader(s, (x0 + 30, y0 + 5), (x0 + 58, y0 + 16), 'แผ่นฐานตามตาราง')
    leader(s, (x0 + 24, y0 + 2), (x0 + 58, y0 + 6), 'grout ไม่หดตัว 50 มม.')
    leader(s, (x0 + 28, y0 - 12), (x0 + 58, y0 - 8), 'BPP (M20 M24): สลักงอปลาย 4d')
    leader(s, (xl, y0 - 5), (x0 + 58, y0 - 15), f'BPF: shear lug ในช่องเว้น ลึก ≥ {pk[2]} (หมายเหตุ)')
    leader(s, (x0 + 5.2, y0 - 21.5), (x0 + 58, y0 - 22), 'BPF ทุกตัว: ไม่งอ แผ่นยึด PL12x80x80 + น็อต')
    leader(s, (x0 + 2, y0 + 8.5), (x0 + 58, y0 + 26), 'น็อต 2 ตัว + แหวน (แหวนแผ่นตามตาราง)')
    leader(s, (x0 + 15, y0 + 30), (x0 + 58, y0 + 36), 'เสาเหล็ก เชื่อม FW รอบ (S-601)')
    s.ref('S-601')
    s.para(200, y0 + 47, 'หมายเหตุ: ใช้แม่แบบเหล็กยึดสลักระหว่างเทคอนกรีต ตำแหน่งคลาดเคลื่อนไม่เกิน ±3 มม. / ฐานยึดแน่น (BPF) มีเหล็กกันเฉือน (shear lug) ใต้แผ่นฐานตามรายการคำนวณ ฝังในช่องเว้นหลังฐานราก (lug + 50 มม. รอบ ลึก ≥ 110 ใต้ผิวรอง grout) เท grout ไม่หดตัวพร้อมใต้แผ่นฐาน / ' + P['S']['fdn']['anchors']['topmat']['rule'] + ' (รูป 3) / ตอม่อหุ้มเสาเหล็กถึงใต้พื้นกันสนิม / เสาท่อผนัง ≤ 3.2 มม. เชื่อมรอบแผ่นฐาน/แผ่นต่อ FW3 แทนค่าในตาราง (S-001 ข้อ 5) / ฐานยึดแน่น BPF ทุกตัว (M24 และ M36) สลักไม่งอ ปลายฝังมีแผ่นยึด PL12x80x80 + น็อต (plate washer ในตาราง = ที่ปลายฝัง) / ฐานยึดหมุน BPP (M20 M24) งอปลาย 4d / แผ่นฐานกว้าง ≤ 200 มม. ใต้เสาท่อ ≤ 100 มม. (ดูคอลัมน์แผ่นฐาน): สลัก 4 ตัวมุมชนแนวเชื่อม ให้ใช้ 2-M20 บนแนวศูนย์แผ่น ระยะขอบ ≥ 35 มม. (ตาม S-001: ขยายความยาวแผ่นตามต้องการ) แทน 4-M20 ในตาราง (ตามโมเดล) / UR สลักเพิ่มเท่าตัว ≤ 0.05', 140, 2.0, kind='note')
    # R23-S2: BPF anchor reinforcement (ACI 318-19 17.5.2.1(a)) from S_calc fdn.anchors
    rows = [[r['id'], r['anchors'], f"{r['ped'][0]}x{r['ped'][1]} {r['nb']}-DB16", f"{r['hef']}", f"{r['Tg']:.0f}", f"≥ {r['n_tot']}-DB16 {dict(head='หัว', hook='งอ')[r['end']]}" + (f" (+{r['hairpins']} hairpin)" if r['hairpins'] else ''),
             f"{r['phiAs_fy']:.0f}", f"{r['ur_ar']:.2f}", f"{r['ur_pull']:.2f}"] for r in A['bpf']]
    ya = y0 - 30
    s.text(26, ya, 'ตาราง anchor reinforcement ฐานยึดแน่น BPF (ACI 318-19 17.5.2.1a, f\'c 24)', 2.4, bold=True, kind='title')
    yb = s.table(26, ya - 3, [('ฐาน', 13, 'c'), ('สลัก', 11, 'c'), ('ตอม่อ', 25, 'c'), ('hef', 8, 'c'), ('Tu kN', 10, 'c'), ('ใน 0.5hef', 19, 'c'),
                                  ('0.75As fy', 12, 'c'), ('UR', 8, 'c'), ('UR ถอน', 10, 'c')], rows, h=2.0)
    s.para(26, yb - 2.5, (f"เหล็กยืนตอม่อ ≥ n-DB16 ใน 0.5hef รอบสลักฝั่งดึง (สองฝั่ง) = anchor reinforcement เรียงระยะเท่ากัน ห้ามเลื่อนหรือตัด / "
                          f"ลงถึงเหล็กล่างฐานราก: หัว = หัวสมอ DB16 (ระยะ < 6db ห้ามงอ) ใต้ระนาบแตก ≥ {A['below_head']} ≥ ldt {A['ldt16']} / งอ = งอฉาก ≥ {A['below_hook']} ≥ ldh {A['ldh']} / "
                          f"บน ≥ {min(r['above_min'] for r in A['bpf'])} ≥ ld {A['ld']} มม. (รูป 3) / "
                          f"ไม่ใช้ breakout 17.6.2 (ไม่ผ่าน) / UR ถอน 17.6.3.2.1"), 115, 2.0, kind='note')
    return s

# ------------------------------------------------------------------ framing helpers
ROOF = ('MF_HI_END_RAF', 'MF_HI_RAF', 'MF_STEP_RAF', 'MF_STEP_LRAF', 'MF_LO_MEZZ_RAF', 'MF_LO_RAF', 'MF_LO_END_RAF', 'PUR', 'PUR9', 'ROD_ROOF_HI', 'ROD_ROOF_LO',
        'STRUT_ROOF', 'EAVE_HI', 'EAVE_LO', 'SAG', 'CY_R', 'CY_RB')
LAYG = {'PUR': 'THIN', 'PUR9': 'THIN', 'SAG': 'XTHIN', 'ROD_ROOF_HI': 'HIDDEN', 'ROD_ROOF_LO': 'HIDDEN', 'ROD_WALL_HI': 'HIDDEN', 'ROD_WALL_LO': 'HIDDEN', 'CY_RB': 'HIDDEN',
        'GIRT': 'THIN', 'CY_G': 'THIN', 'MISC_HI': 'XTHIN', 'MISC_HR': 'THIN', 'MISC_HP': 'THIN', 'MISC_HB': 'THIN'}

def mlines(s, V, P, pred, axes2=(0, 1), lay=None):
    """Draw members passing pred (projected with V). Returns {grp: [member,...]}."""
    out = collections.defaultdict(list)
    for m in P['members']:
        if not pred(m): continue
        if m['sec'].startswith('PL'): continue
        a = tuple(m['p0'][i] for i in range(3)); b = tuple(m['p1'][i] for i in range(3))
        if m['grp'].startswith('ROD_WALL'):     # model ends the rods at the base plate (-0.20); built per note: gusset on the column at +1.15 (F8)
            a = a if a[2] >= 1.15 else (a[0], a[1], 1.15); b = b if b[2] >= 1.15 else (b[0], b[1], 1.15)
        V.line(a, b, lay or LAYG.get(m['grp'], 'MED')); out[m['grp']].append(m)
    return out

def label_groups(s, V, P, groups, per=1, h=2.0, skip=(), placed=None):
    """One label per group at the longest member mid point: 'GROUP SEC'."""
    sec = SEC(P); placed = placed if placed is not None else []
    for g, ms in sorted(groups.items()):
        if g in skip or g == 'CM_N': continue
        ms = sorted(ms, key=lambda m: -m['L'])[:per]
        for m in ms:
            mid = tuple((np.array(m['p0']) + np.array(m['p1'])) / 2)
            q = V.P(mid); txt = f"{g} {sec[g]['sec']}" if g in sec else g
            w = text_size(txt, h)[0]
            pa, pb = V.P(tuple(m['p0'])), V.P(tuple(m['p1']))
            if abs(pa[1] - pb[1]) > 3 * abs(pa[0] - pb[0]): q = (q[0] + w / 2 + 1.5, q[1]) if q[0] + w + 2 < 346 else (q[0] - w / 2 - 1.5, q[1])
            for _ in range(12):
                box = (q[0] - w / 2, q[1] - 1.2, q[0] + w / 2, q[1] + 2.6)
                if not any(not (box[2] < b[0] or box[0] > b[2] or box[3] < b[1] or box[1] > b[3]) for b in placed): break
                q = (q[0], q[1] - 4.2)
            placed.append(box)
            s.text(q[0], q[1], txt, h, ha='c', va='m', mask=True, kind='member'); s.tag('member', g)
    return placed

def conn_tags(s, V, P, pred, placed=None):
    """One callout per connection type: code in a small box with a leader to the first connection of that type."""
    seen = set(); placed = placed if placed is not None else []
    for c in P['conn']['connections']:
        if c['type'] in seen or not pred(c): continue
        q = V.P(tuple(c['at']))
        if not (22 < q[0] < 344 and 14 < q[1] < 284): continue
        seen.add(c['type'])
        for dx, dy in ((8, 8), (-8, 8), (8, -8), (-8, -8), (14, 0), (-14, 0), (0, 12), (0, -12), (16, 14), (-16, 14)):
            t = (q[0] + dx, q[1] + dy); box = (t[0] - 3.5, t[1] - 2, t[0] + 3.5, t[1] + 2)
            if not any(not (box[2] < b[0] or box[0] > b[2] or box[3] < b[1] or box[1] > b[3]) for b in placed): break
        placed.append(box)
        s.group('ct'); s.line(q, (t[0] - (3.5 if dx > 0 else -3.5), t[1]), 'XTHIN'); s.circle(q, 0.5, 'THIN', fillc='#000')
        s.top = True; s.rect(t[0] - 3.5, t[1] - 2.0, 7.0, 4.0, 'TAG', fillc='#fff') if False else s.rect(t[0] - 3.5, t[1] - 2.0, 7.0, 4.0, 'TAG')
        s.text(t[0], t[1], CDISP.get(c['type'], c['type']), 2.0, ha='c', va='m', mask=True, kind='tag'); s.top = False; s.group(); s.tag('conn', CDISP.get(c['type'], c['type']))

def s201(P):
    s = Sheet('S-201', 'ผังโครงหลังคา แป และค้ำยัน', 'S', '1:200')
    V = D.plan_view(s, 200, oy=250, x_top=-7.6)
    D.grids(s, V); D.grid_dims(s, V)
    R9 = [i for i in P['S']['r10']['items'] if i['id'] == 'PUR9'][0]
    G = mlines(s, V, P, lambda m: m['grp'] in ROOF and not (m['grp'] == 'SAG' and abs(m['p0'][1] - 92.95) < 0.05))   # R10: bay 4-5 mid row replaced
    for m in [m for m in P['members'] if m['grp'] == 'SAG' and abs(m['p0'][1] - 92.95) < 0.05]:
        for yr in R9['rows']: V.line((m['p0'][0], yr), (m['p1'][0], yr), 'XTHIN')                          # bridging rows at the third points of PUR9
    AS = [i for i in P['S']['r10']['items'] if i['id'] == 'PUR9-AS'][0]
    for yr in R9['rows']:                                                                                       # R11-S06 diagonal anchor ties to the rafter at grid 4 / 5
        for d_ in AS['dia']:
            ye = 88.45 if yr < 92.95 else 97.45
            V.line((d_['x'][0], yr), (d_['x'][1], ye), 'MED')
    s.tag('member', 'PUR9-AS')
    leader(s, V.P((7.59, 89.95)), V.P((18.7, 94.2)), f"PUR9-AS {AS['sec']} ทแยงยึดปลายแถว bridging ({AS['n']} เส้น) หมายเหตุ 3")
    D.columns(s, V, z=6.5, systems=('MAIN',))
    pre = []                                                                                                    # R12-S6: member labels keep clear of the PUR9-AS tie lines
    for yr in R9['rows']:
        for d_ in AS['dia']:
            a_, b_ = V.P((d_['x'][0], yr)), V.P((d_['x'][1], 88.45 if yr < 92.95 else 97.45))
            pre.append((min(a_[0], b_[0]) - 0.5, min(a_[1], b_[1]) - 0.5, max(a_[0], b_[0]) + 0.5, max(a_[1], b_[1]) + 0.5))
    pl = label_groups(s, V, P, G, placed=pre)
    conn_tags(s, V, P, lambda c: c['at'][2] > 6.5 and c['type'] in ('CL', 'AP'), placed=pl)
    s.view_title(26, 104, 'ผังโครงหลังคา', '1:200', num='1'); s.north(330, 100, ang=-90); s.scale_bar(26, 92, 200)
    sec = SEC(P)
    R10 = {i['id']: i for i in P['S']['r10']['items']}; lap = R10['PUR']['lap']
    notes(s, 140, 112, ['หมายเหตุ', f"1. แป PUR {sec['PUR']['sec']} @ 1.50 ม. แป Z ต่อทาบต่อเนื่อง 2 ชุด: grid 1-4 (3 ช่วง x 6.90) และ grid 5-8 (3 ช่วง x 6.60) ทาบเหนือจันทันตัวในทุกตัว ข้างละ {lap:.2f} ม. (≥ 10 % ของช่วง รวม {2 * lap:.2f} ม.) สลักทาบ 2-M12 8.8 ที่ปลายทาบแต่ละข้าง + 2-M12 ยึด cleat (รายละเอียด 2) / ปลายชุดที่ grid 1 4 5 8 = ช่วงปลาย ไม่ทาบ ยึด cleat 2-M12 (ออกแบบช่วงปลาย wL²/10 S_calc ข้อ 4)",
        f"2. หน้าตัด Z ต้องมี Ix ≥ {steel_ix(P, 'PUR')} ซม.4 Sx ≥ {steel_sx(P, 'PUR')} ซม.3 และโมดูลัสหน้าตัดประสิทธิผล Se ≥ {R10['PUR']['Se']:.1f} ซม.3 (เท่าค่าที่ใช้คำนวณ) ปีกบน/ล่างต่างกันเพื่อซ้อนทาบได้ตามผู้ผลิต [ASSUMED: มีจำหน่ายในประเทศ ยืนยันก่อนสั่ง] ห้ามใช้ C แทนในช่วงที่ทาบ",
        f"3. PUR9 {sec['PUR9']['sec']} ช่วง 9.0 ม. (grid 4-5) ช่วงเดี่ยว ไม่ทาบ (ลึกต่างจากแป Z ข้างเคียง) วางบน cleat PL8 + 2-M12 ผ่านเอว / bridging SAG 2 แถวที่ 1/3 ช่วง y {R9['rows'][0]:.2f} / {R9['rows'][1]:.2f} (แทนแถวกลาง) รูเจาะเอวสูง 50 มม. จากปีกล่าง ยึดปีกล่างรับแรงยก Lb {R9['Lb']:.1f} ม. UR {R9['ur']:.2f} (S_calc PUR9) / ปลายแถวยึดทแยง PUR9-AS {R10['PUR9-AS']['sec']} ลงจันทัน grid 4 / 5 (เส้นทึบ) UR {R10['PUR9-AS']['ur']:.2f}",
        f"4. เหล็กยึดโยงแป SAG {sec['SAG']['sec']} 1 แถวกลางช่วง (ช่วง 4-5: 2 แถว ข้อ 3) ยึดข้ามสันทั้งสองข้าง / grid 5-8: cleat ยก {R10['PUR-SO']['nso']} ตัว (PUR-SO UR {R10['PUR-SO']['ur']:.2f}) รายละเอียด 3", f"5. ค้ำยันหลังคา (เส้นประ) ROD_ROOF_HI {sec['ROD_ROOF_HI']['sec']} / ROD_ROOF_LO {sec['ROD_ROOF_LO']['sec']} ขันตึงด้วย turnbuckle",
        '6. ขนาดจันทันตามโครงข้อแข็ง S-301 ถึง S-303 / ตารางชิ้นส่วน S-701'], w=182)
    # detail 2: Z lap over an interior rafter (elevation along the purlin), 1:20
    k = 40.0; x0, y0 = 72.0, 48.0; d_ = 0.150; ext = 0.30
    s.rect(x0 - 0.075 * k, y0 - 0.35 * k, 0.15 * k, 0.35 * k, 'THIN'); s.text(x0, y0 - 0.35 * k - 1.5, 'จันทัน', 2.0, ha='c', va='t', kind='note')
    s.rect(x0 - 0.04 * k, y0, 0.08 * k, 0.12 * k, 'MED')                                                          # cleat PL8
    for sgn, lay in ((-1, 'THICK'), (1, 'MED')):
        xa = x0 - sgn * lap * k; xb = x0 + sgn * (lap + ext) * k; dz = 0.008 * k if sgn < 0 else 0.0
        s.line((min(xa, xb), y0 + dz), (max(xa, xb), y0 + dz), lay); s.line((min(xa, xb), y0 + d_ * k + dz), (max(xa, xb), y0 + d_ * k + dz), lay)
        s.line((xa, y0 + dz), (xa, y0 + d_ * k + dz), lay)
        s.pline([(xb, y0 - 1), (xb - 1, y0 + d_ * k / 2), (xb + 1, y0 + d_ * k / 2 + 1), (xb, y0 + d_ * k + 1)], 'XTHIN')    # break line
    for xb_ in (x0 - lap * k + 0.05 * k, x0 + lap * k - 0.05 * k, x0):
        for zb in (0.045, 0.105): s.circle((xb_, y0 + zb * k), 0.7, 'THIN', fillc='#000')
    s.dim((x0 - lap * k, y0 + d_ * k), (x0, y0 + d_ * k), 5.0, value=lap, chain='lapz')
    s.dim((x0, y0 + d_ * k), (x0 + lap * k, y0 + d_ * k), 5.0, value=lap, chain='lapz')
    leader(s, (x0 + lap * k - 0.05 * k, y0 + 0.045 * k), (x0 + lap * k + 6, y0 - 4), 'สลักทาบ 2-M12 8.8 (ปลายทาบทุกข้าง)')
    leader(s, (x0 + 0.03 * k, y0 + 0.03 * k), (x0 + 10, y0 - 11), 'cleat PL8 เชื่อมจันทัน + 2-M12 ผ่าน Z ทั้งสองตัว')
    s.text(x0 - (lap + ext) * k, y0 - 2.0, f"{sec['PUR']['sec']} ช่วงซ้าย", 2.0, va='t', kind='note')
    s.text(x0 + (lap + ext) * k, y0 + d_ * k + 10.5, f"{sec['PUR']['sec']} ช่วงขวา (ซ้อนใน)", 2.0, ha='r', kind='note')
    s.view_title(26, 20, 'ต่อทาบแป Z เหนือจันทันตัวใน (ด้านข้าง)', '1:25', num='2')
    # detail 3 (R11-S04): purlin level step at grid 5 (section along the rafter): PUR9 C200 (bay 4-5) and Z150 (bay 5-6) on one raised cleat, tops level
    k3 = 100.0; x3, y3 = 312.0, 21.0; so = R10['PUR-SO']['so']; xl = 286.0
    s.rect(x3 - 0.075 * k3, y3 - 0.05 * k3, 0.15 * k3, 0.05 * k3, 'THIN')                                     # rafter top flange
    s.rect(x3 - 0.004 * k3, y3, 0.008 * k3, 0.200 * k3, 'MED')                                                   # cleat PL8 x 200 high
    s.pline([(x3 - 0.004 * k3, y3), (x3 - 0.079 * k3, y3), (x3 - 0.079 * k3, y3 + 0.200 * k3), (x3 - 0.004 * k3, y3 + 0.200 * k3)], 'THICK')   # PUR9 C200
    s.pline([(x3 + 0.070 * k3, y3 + so * k3), (x3 + 0.004 * k3, y3 + so * k3), (x3 + 0.004 * k3, y3 + (so + 0.150) * k3), (x3 + 0.070 * k3, y3 + (so + 0.150) * k3)], 'THICK')   # Z150
    s.line((x3 - 0.10 * k3, y3 + 0.200 * k3), (x3 + 0.10 * k3, y3 + 0.200 * k3), 'HIDDEN')                     # common top of purlin
    for zb in (0.090, 0.150): s.circle((x3, y3 + zb * k3), 0.7, 'THIN', fillc='#000')
    s.dim((x3 + 0.10 * k3, y3), (x3 + 0.10 * k3, y3 + so * k3), 4.0, value=so, chain='so3a')
    s.dim((x3 + 0.10 * k3, y3 + so * k3), (x3 + 0.10 * k3, y3 + 0.200 * k3), -3.0, value=0.150, chain='so3')
    for (px, pz), t_, ty in (((x3 - 0.06 * k3, y3 + 0.200 * k3), 'หลังแป = หลังจันทัน + 0.200 ทุกแนว grid 4-8', 43.0), ((x3 - 0.079 * k3, y3 + 0.12 * k3), 'PUR9 C200 ช่วง 4-5', 33.0),
                             ((x3 + 0.04 * k3, y3 + 0.17 * k3), 'Z150 ช่วง 5-6 ยกพ้นปีกจันทัน', 38.0), ((x3, y3 + 0.03 * k3), 'cleat PL8x100x200 FW6 + 2-M12', 25.0), ((x3 - 0.05 * k3, y3 - 0.025 * k3), 'ปีกบนจันทัน grid 5', 18.0)):
        leader(s, (px, pz), (xl, ty), t_, ha='r')
    s.view_title(150, 20, 'ระดับแปที่ grid 5 (cleat ยก ตัดตามจันทัน)', '1:10', num='3')
    for r in ('S-301', 'S-701'): s.ref(r)
    return s

def steel_ix(P, g):
    import steel; return f"{steel.LIB[P['ur'][g]['sec']]['Ix'] / 1e4:.0f}"
def steel_sx(P, g):
    import steel; return f"{steel.LIB[P['ur'][g]['sec']]['Sx'] / 1e3:.1f}"

def side_elev(s, V, P, x, tol=0.6):
    return mlines(s, V, P, lambda m: abs(m['p0'][0] - x) < tol and abs(m['p1'][0] - x) < tol and not m['grp'].startswith('MISC'))

def s202(P):
    s = Sheet('S-202', 'โครงผนังด้านข้าง แนว A และ B', 'S', '1:200')
    gy = P['gy']
    for i, (side, x, oy, ax, w0) in enumerate((('A', P['gx']['A'], 170, ('-y', 'z'), (-118.8, -0.6)), ('B', P['gx']['B'], 56, ('y', 'z'), (66.4, -0.6)))):
        V = View(s, 34, oy, 200, w0=w0, axes=ax)
        G = side_elev(s, V, P, x)
        grid_v(s, V, list(gy.keys()), [(x, v) for v in gy.values()], z0=-0.4, z1=17.0)
        elev_levels(s, V, 296, ['ffl', 'eave_lo', 'eave_hi'], P=P)
        pre = []                                                            # R12-S6: member labels keep clear of the W2-HE markers / strut brackets / conduit exits (side B)
        if side == 'B':
            SB0 = strut_b(P)
            for p_ in [(x, 84.45, 3.70), (x, 112.50, 3.60)] + [(x, y_, SB0['zg']) for y_ in SB0['ys']] + [(x, y_, z_) for _, y_, z_ in SB0['ex']]:
                q_ = V.P(p_); pre.append((q_[0] - 1.0, q_[1] - 1.0, q_[0] + 1.0, q_[1] + 1.0))
        pl = label_groups(s, V, P, {g: m for g, m in G.items() if not g.startswith('MF_')}, placed=pre)
        conn_tags(s, V, P, lambda c: abs(c['at'][0] - x) < 0.6 and c['type'] in ('GU', 'XC', 'SE', 'CL', 'GP'), placed=pl)
        zg = sorted({round(m['p0'][2], 2) for m in P['members'] if m['grp'] == 'GIRT' and abs(m['p0'][0] - x) < 0.6})      # R10-S05 girt levels
        y_end = gy['1'] if side == 'B' else gy['8']
        zl = -9.0
        for z in zg:
            if z - zl < 0.6: continue
            zl = z; q = V.P((x, y_end, z)); s.line((q[0] - 1.0, q[1]), (q[0] - 3.0, q[1]), 'THIN'); s.text(q[0] - 3.5, q[1], f'{z:+.2f}', 2.0, ha='r', va='m', kind='level')
        if side == 'B':                                                     # R11-S03/S07: W2-02 / W2-04 head beams end on cleats at the girt (S_calc W2-HE)
            for yy_, zz_ in ((84.45, 3.70), (112.50, 3.60)):
                q = V.P((x, yy_, zz_)); s.rect(q[0] - 0.8, q[1] - 0.8, 1.6, 1.6, 'MED', fillc='#000')
            leader(s, V.P((x, 84.45, 3.70)), V.P((x, 76.2, 10.8)), 'W2-HE (ข้อ 5)', mask=True); s.tag('member', 'W2-HB')
            SB = strut_b(P)                                                 # R11-A12: conduit exits between girts + strut brackets on the girt below (A-201 E2)
            for _, y_, z_ in SB['ex']: s.circle(V.P((x, y_, z_)), 0.3, 'MED')
            for y_ in SB['ys']: s.rect(V.P((x, y_, SB['zg']))[0] - 0.4, V.P((x, y_, SB['zg']))[1] - 0.4, 0.8, 0.8, 'MED')
            leader(s, V.P((x, SB['ys'][-4], SB['zg'])), V.P((x, 101.2, 0.3)), f"ฉากยึด strut {SB['nb']} จุด (ข้อ 6)", mask=True)
        s.view_title(30, oy - 12, f'โครงผนังแนว {side} ' + ('(มองจากด้านหน้าอาคาร)' if side == 'A' else '(มองจากด้านหลัง)'), '1:200', num=str(i + 1))
    sec = SEC(P)
    notes(s, 150, 50, ['หมายเหตุ', f"1. girt {sec['GIRT']['sec']} @ ไม่เกิน 1.50 ม. / ค้ำยันผนัง ROD_WALL_HI {sec['ROD_WALL_HI']['sec']} (ช่วง 3-4) ROD_WALL_LO {sec['ROD_WALL_LO']['sec']} (ช่วง 7-8)",
                       '2. รายละเอียดจุดต่อค้ำยัน gusset / crossing plate ดู S-601', '3. ปลายล่างค้ำยัน (GU) ยกขึ้นต่อที่เสา +1.15 เหนือพื้น ไม่ฝังในตอม่อ / พื้น (แก้จากโมเดล F8 มุมค้ำเปลี่ยน < 3° แรงเปลี่ยน < 3 %)', '4. ระดับชายคา +7.00 / +15.00 = ระดับสถาปัตย์ (ขอบบนผนัง/รางน้ำ) / หัวเสาใน S-301 ถึง S-303 (+7.14 / +15.14) = แนวศูนย์กลางจันทันที่หน้าเสา / strut ชายคา EAVE_HI ศก. +14.75', (lambda h, p: f"5. ระดับ girt (ศก.) ที่ปลายผนัง / แนว B สี่เหลี่ยมทึบ = ปลายคานหัวผนัง W2 บน girt +3.70 (W2-HE UR {h['ur']:.2f} W2-HB UR {p['ur']:.2f} A-701 ข้อ 8)")(*[next(i for i in P['S']['r10']['items'] if i['id'] == k) for k in ('W2-HE', 'W2-HB')])], w=190)
    s.para(30, 34, (lambda b: f"6. แนว B วงกลม = ท่อร้อยสายผ่านผนัง {len(b['ex'])} จุด y {min(e[1] for e in b['ex']):.2f}-{max(e[1] for e in b['ex']):.2f} ระหว่าง girt +{b['gb'][0]:.2f} / +{b['gb'][1]:.2f} ห่าง girt ≥ 50 มม. ห้ามตัด girt / "
                                  f"สี่เหลี่ยมโปร่ง = ฉากยึด strut ภายนอก {b['nb']} จุด y {b['y0']:.2f}-{b['y1']:.2f}: ฉากยื่นสำเร็จรูป (cantilever strut bracket) ยาว ≥ 100 มม. ยึดปีก girt {sec['GIRT']['sec']} +{b['zg']:.2f} "
                                  f"ด้วยสกรูปลายสว่าน (self-drilling) 2 ตัว ชนิดเจาะเหล็กหนา {sec['GIRT']['sec'].split('x')[-1]} มม. + แหวนยาง EPDM / น้ำหนักท่อ IMC 1\" 4 เส้นน้อยมาก ไม่มีผลต่อ girt (A-201 E2)")(strut_b(P)), 112, 2.0, lh=2.4, kind='note'); s.ref('A-201')
    s.ref('S-601')
    return s

FR = [('HI_END', ['1']), ('HI', ['2', '3']), ('STEP', ['4']), ('LO_MEZZ', ['5']), ('LO', ['6', '7']), ('LO_END', ['8'])]

def frame_view(s, P, fid, grids, ox, oy):
    y = P['gy'][grids[0]]
    V = View(s, ox, oy, 200, w0=(-5.6, -0.6), axes=('x', 'z'))
    G = mlines(s, V, P, lambda m: abs(m['p0'][1] - y) < 0.12 and abs(m['p1'][1] - y) < 0.12 and not m['grp'].startswith('MISC'))
    for k, xv in P['gx'].items():
        a = V.P((xv, y, -0.6)); s.line(a, V.P((xv, y, 17.0)), 'GRID')
        s.group('gb'); s.top = True; c = (a[0], a[1] - 3.0); s.circle(c, 3.0, 'MED', fillc='#fff'); s.text(c[0], c[1], k, 2.5, ha='c', va='m', bold=True, kind='grid'); s.group(); s.top = False
    s.line(V.P((-6.0, y, 0.0)), V.P((18.0, y, 0.0)), 'THIN')
    sec_ = ('CM_', 'BR_', 'RIB_P') if fid == 'LO_MEZZ' else ()
    pl = label_groups(s, V, P, {g: v for g, v in G.items() if not g.startswith(sec_)} if sec_ else G)
    if sec_:
        q = (ox + 10, oy - 33.5); s.text(q[0], q[1], f"ชิ้นส่วนชั้นลอย CM_ BR_ RIB_P ดู S-401 / เสา BR_P {SEC(P)['BR_P']['sec']}", 2.0, ha='l', va='m', mask=True, kind='note'); s.tag('member', 'BR_P')
    bases = [b for b in P['S']['bases'] if abs(b['at'][1] - y) < 0.12 and abs(abs(b['at'][0] - 6.0) - 10.85) < 0.6]
    for b in bases:
        q = V.P((b['at'][0], y, b['at'][2]))
    cz = max([max(m['p0'][2], m['p1'][2]) for ms in G.values() for m in ms if m['grp'].endswith('_COL')] or [0])
    rz = max([max(m['p0'][2], m['p1'][2]) for ms in G.values() for m in ms if m['grp'].endswith('_RAF')] or [0])
    xb = P['gx']['B']
    last = None
    for z, t in ((1.0, 'FFL'), (cz, 'ศก.หัวเสา'), (rz, 'ศก.สัน')):
        q = V.P((xb, y, z)); dy = max(0.0, last + 5.0 - q[1]) if last is not None else 0.0; last = q[1] + dy
        s.pline([(q[0] + 1.0, q[1]), (q[0] + 3.0, q[1] + dy), (q[0] + 4.0, q[1] + dy)], 'THIN'); D.level_mark(s, (q[0] + 4.5, q[1] + dy), f'{t} {lv(z)}')
    conn_tags(s, V, P, lambda c: abs(c['at'][1] - y) < 0.15 and c['type'] in ('KN', 'AP', 'BPF', 'BPP', 'SP', 'EP', 'SE', 'WT', 'SB', 'GP'), placed=pl + [tuple(it['bbox']) for it in s.items if it['t'] == 'text' and it.get('kind') == 'level'])
    s.dim(V.P((P['gx']['A'], y, -0.6)), V.P((P['gx']['B'], y, -0.6)), -9.0, value=P['gx']['B'] - P['gx']['A'], chain=f'fr{fid}')
    if fid == 'LO_MEZZ':                                                  # F4 addition, not in the model: CM_N4 along grid 5
        n4 = [i for i in P['S']['f4']['items'] if i['id'] == 'CM_N4'][0]
        LV = P['S']['f4']['lev']; zc = LV['tos'] - int(n4['sec'].split('x')[0][2:]) / 2000
        a, b = V.P((10.66, y, zc)), V.P((16.22, y, zc)); s.line(a, b, 'THICK'); s.line(V.P((16.22, y, LV['c5_base'])), V.P((16.22, y, LV['c5_cap'])), 'MED')
        leader(s, ((a[0] + b[0]) / 2 + 6, a[1]), ((a[0] + b[0]) / 2 - 2, a[1] + 7), f"CM_N4 + เสา CM_C5 (F4)", ha='r'); s.tag('member', 'CM_N4')
    s.view_title(ox - 4, oy - 22, f"โครงข้อแข็ง {fid} แนว grid {', '.join(grids)}", '1:200', num=grids[0])
    return G

def portal_sheet(P, no, pair):
    s = Sheet(no, 'โครงข้อแข็ง ' + ' และ '.join(f"grid {'/'.join(g)}" for _, g in pair), 'S', '1:200')
    for i, (fid, grids) in enumerate(pair):
        frame_view(s, P, fid, grids, 34 + i * 156, 150)
    sec = SEC(P)
    rows = []
    for fid, grids in pair:
        for g in (f'MF_{fid}_COL', f'MF_{fid}_RAF', f'MF_{fid}_LRAF'):
            if g in sec: rows.append([g, sec[g]['sec'], f"{sec[g]['ur']:.3f}", sec[g]['gov'] if 'gov' in sec[g] else sec[g]['note'][:60]])
    yy = s.table(26, 112, [('กลุ่ม', 40, 'l'), ('หน้าตัด', 36, 'l'), ('UR', 14, 'c'), ('กรณีวิกฤต / หมายเหตุ', 200, 'l')], rows, h=2.0, wrap=True)
    s.para(26, yy - 5, 'หมายเหตุ: ฐานเสาโครงข้อแข็ง grid 1-4 ยึดแน่น (BPF) grid 5-8 ยึดหมุน (BPP) / รอยต่อ haunch / apex / ต่อตัวเสา ดู S-601 / ฐานเสาตาม S-104 / ระดับอ้างอิงถนน ±0.00 ระดับที่แสดงเป็นแนวศูนย์กลางชิ้นส่วน (หลังแปทุกโครงอยู่ในระนาบหลังคาเดียวกัน) / ขนาดชิ้นส่วนรองดูตาราง S-701', 300, 2.0, kind='note')
    for r in ('S-601', 'S-104', 'S-701'): s.ref(r)
    return s

def s301(P): return portal_sheet(P, 'S-301', FR[0:2])
def s302(P): return portal_sheet(P, 'S-302', FR[2:4])
def s303(P): return portal_sheet(P, 'S-303', FR[4:6])

# ------------------------------------------------------------------ mezz + deck
def g2_head_detail(s, P, ox, oy):
    """R25-S2 / R26-S1..S4: 1:40 elevation (looking north) of the G2-01 glass head member G2-HD on grid 5: west end inside the G1-01 facade frame,
    packer + horizontal through-bolts on the ribbon post C021, end plate through-bolted across the bridge post C040 above the glass line, gypsum
    bulkhead to the ribbon soffit over the ribbon box and to C1 beyond (R27-A1). ox, oy = paper position of (x -2.25, z 3.30)."""
    G = P['S']['f4']['g2']; k = 1000 / 40; xa, za = -2.25, 3.30
    T = lambda x, z: (ox + (x - xa) * k, oy + (z - za) * k)
    s.group('g2hd')
    zb, zt = G['zb'], G['zt']
    s.rect(*T(G['x0'], zb), (G['x1'] - G['x0']) * k, (zt - zb) * k, 'THICK'); s.tag('member', 'G2-HD')
    from sheets_a import g2_head
    BK = g2_head(P); pts = [T(BK['parts'][0]['x'][0], zt)]                        # R27-A1: bulkhead to the ribbon soffit over the ribbon box, to C1 beyond
    for q_ in BK['parts']: pts += [T(q_['x'][0], q_['top']), T(q_['x'][1], q_['top'])]
    s.pline(pts + [T(BK['parts'][-1]['x'][1], zt)], 'HIDDEN')
    s.rect(*T(G['b22_core'][0], G['z21']), (G['b22_core'][1] - G['b22_core'][0]) * k, 0.15 * k, 'MED')          # B022 end-on
    for x_ in (G['xg1'] - 0.10, G['xg1']): s.line(T(x_, za), T(x_, 4.00), 'THIN')                  # G1-01 facade frame (x -2.07..-1.97) to the ribbon soffit
    s.line(T(G['x1'], zb), T(2.27, zb), 'THIN'); s.line(T(2.27, 3.36), T(2.27, zb), 'THIN')          # glass head / end beyond the member (U-channel runs on)
    s.pline([T(2.05, za), T(2.05, 3.819), T(2.15, 3.819), T(2.15, za)], 'MED')                   # C040
    s.rect(*T(2.05, G['z62']), (2.45 - 2.05) * k, 0.225 * k, 'MED')                              # B062
    s.fill([T(G['x1'], zb), T(G['x1'] + 0.01, zb), T(G['x1'] + 0.01, zt), T(G['x1'], zt)], 0.0)     # end plate PL10
    s.pline([T(-1.8875, za), T(-1.8875, G['z21']), T(-1.8125, G['z21']), T(-1.8125, za)], 'MED')  # C021
    s.rect(*T(xa, G['z21']), (G['x41'] - xa) * k, 0.15 * k, 'MED')                                 # B041 (B021 behind)
    s.fill([T(-1.935, zb), T(-1.765, zb), T(-1.765, zt), T(-1.935, zt)], 0.6)                     # packer PL12 (in front of the member)
    for x_ in (-1.91, -1.79): s.circle(T(x_, zb + 0.05), 0.35, 'THIN', fillc='#000')
    for x_, z_, t_, ha_ in ((-1.2, G['z21'] + 0.075, 'B041 (B021 หลัง)', 'c'), (2.27, G['z62'] + 0.30, 'B062', 'c'), (-0.17, 4.25, 'B022', 'r'),
                            (-1.78, 3.40, 'C021', 'l'), (2.02, 3.40, 'C040', 'r'), (-1.92, 3.08, 'G1-01 กรอบกระจกหน้า x -2.07..-1.97', 'l')):
        q = T(x_, z_); s.text(q[0], q[1], t_, 2.0, ha=ha_, va='m', kind='member', mask=True)
    s.line(T(G['xg1'] - 0.05, za), T(-1.94, 3.08), 'THIN')
    for z_, t_ in ((zb, f'{zb:+.2f}'), (G['z21'], f"{G['z21']:+.3f}")):
        q = T(xa, z_); s.text(q[0] - 0.8, q[1], t_, 2.0, ha='r', va='m', kind='note', mask=True)
    s.dim(T(G['xl'], za + 0.02), T(G['xe'], za + 0.02), -2.5, value=G['Lv'], h=2.0)
    tg = [((1.2, zb), (1.2, 3.46)), ((G['x1'] + 0.005, zt), (1.85, 3.90)), ((-1.79, zb + 0.05), (-1.35, 3.50)), ((-0.6, 4.00), (-0.6, 3.86))]
    for n_, (p_, q_) in enumerate(tg, 1):
        a_, b_ = T(*p_), T(*q_); s.line(a_, b_, 'THIN'); s.circle(b_, 1.4, 'THIN', fillc='#fff'); s.text(b_[0], b_[1], str(n_), 2.0, ha='c', va='m', kind='tag')
    E_, W_ = G['con']['east'], G['con']['west']
    lg = [f"1 G2-HD {G['sec']} ท้อง {zb:+.2f} x {G['x0']:.2f}..{G['x1']:.2f} (ในผิวใน G1 {G['xg1']:.2f}) UR {G['ur']:.2f} (แทน RHS100x50x3.2)",
          f"2 แผ่นปลาย PL10x200x100 + 2-M12 ทะลุเสา C040 (y 97.45 เหนือ +3.60 พ้นกระจก) UR {E_['ur']:.2f}",
          f"3 แผ่นรอง PL12x170x100 ที่เสา C021 + 2-M12 แนวราบทะลุคาน UR {W_['ur']:.2f} (เสา C021 รวม / B041 ไม่รับเพิ่ม)",
          f"4 กล่องฝ้า x {BK['x0']:.2f}..{BK['xr']:.2f} ถึงท้องริบบิ้น {BK['zr']:+.2f} / ถึง {BK['xu']:.2f} C1 {BK['top']:+.2f} / U-channel ถึง x 2.27 / แรงข้าง {G['wH']:.2f} kN/m"]
    yy = oy - 9.0
    for ln in lg: yy = s.para(ox - 6, yy, ln, 120, 2.0, kind='note') - 0.4
    s.view_title(ox - 6, oy + (4.30 - za) * k + 8, 'คานหัวกระจก G2-01 แนวกริด 5 (มองทิศเหนือ)', '1:40', num='2')
    s.group()
    return yy

def slab_core_detail(s, P, ox, oy):
    """R28-S2: typical Ø100 core of the poke-through floor boxes FB (E-402) in the R21 mezz slab, section across the deck span 1:10 + notes from calc slab_cores."""
    sc = P['S'].get('slab_cores')
    if not sc: return
    k = 0.1; t, hr, dc = sc['t'], sc['hr'], sc['dc']
    X = lambda u: ox + u * k; Z = lambda v: oy + v * k
    W = 600.0; c = 300.0
    pts = []
    for i in range(3):                                              # deck 0.75, pitch 200: trough 70 / web 25 / crest 80 / web 25
        b = i * 200.0; pts += [(b, 0), (b + 70, 0), (b + 95, hr), (b + 175, hr), (b + 200, 0)]
    pts = [(u, v) for u, v in pts if not (c - dc / 2 < u < c + dc / 2)]
    left = [q for q in pts if q[0] <= c - dc / 2]; right = [q for q in pts if q[0] >= c + dc / 2]
    def hz(u):                                                       # R29-S1: deck profile height at u (same pitch as pts)
        m = u % 200.0
        return 0.0 if m <= 70 else (hr * (m - 70) / 25 if m < 95 else (hr if m <= 175 else hr * (200 - m) / 25))
    s.pline([(X(u), Z(v)) for u, v in left] + [(X(c - dc / 2), Z(hz(c - dc / 2)))], 'MED')
    s.pline([(X(c + dc / 2), Z(hz(c + dc / 2)))] + [(X(u), Z(v)) for u, v in right], 'MED')
    s.line((X(0), Z(t)), (X(c - dc / 2), Z(t)), 'MED'); s.line((X(c + dc / 2), Z(t)), (X(W), Z(t)), 'MED')
    for u in (c - dc / 2, c + dc / 2): s.line((X(u), Z(0)), (X(u), Z(t)), 'THICK')                # sleeve / core face
    for u0, u1 in ((0, c - dc / 2 - 25), (c + dc / 2 + 25, W)): s.line((X(u0), Z(hr + 22)), (X(u1), Z(hr + 22)), 'HIDDEN')     # mesh 4 @ 0.20 cut 25 off the core
    s.line((X(c - 300), Z(hr + 15)), (X(c - dc / 2 - 25), Z(hr + 15)), 'THIN'); s.line((X(c + dc / 2 + 25), Z(hr + 15)), (X(c + 300), Z(hr + 15)), 'THIN')
    for u in (c - dc / 2 - 30, c + dc / 2 + 30):                     # DB10 on bar chairs (or the crest) under the mesh
        s.circle((X(u), Z(hr + 5)), 0.5, 'THIN', fillc='#000')
        if hz(u) < hr - 1: s.line((X(u), Z(hz(u))), (X(u), Z(hr)), 'THIN')
    for u in (0, W): s.line((X(u), Z(-8)), (X(u), Z(t + 8)), 'THIN')                               # breaks
    s.text(X(c), Z(t) + 1.2, f"Ø{dc:.0f}", 2.0, ha='c', kind='note')
    s.text(X(W) + 1.5, Z(t) - 1.0, f"{t:.0f}", 2.0, va='m', kind='note'); s.text(X(W) + 1.5, Z(0) + 1.0, f"ลอน {hr:.0f}", 2.0, va='m', kind='note')
    s.view_title(ox, oy - 9.0, 'ช่องเจาะพื้น FB1-FB3', '1:10', num='3')
    cs = sc['cores']
    L_ = [f"1 ช่อง Ø{dc:.0f} " + ' / '.join(f"{q['tag']} ({q['at'][0]:.2f}, {q['at'][1]:.2f})" for q in cs) + f" กลางช่วงตง x {cs[0]['span'][0]:.2f}-{cs[0]['span'][1]:.2f}",
          f"2 ห่างปีกเหล็ก ≥ {min(q['steel_clr'] for q in cs):.2f} (≥ 0.30) ขอบพื้น ≥ {min(q['edge_clr'] for q in cs):.2f} (≥ 0.50) ห่างกัน ≥ {min(q['spacing'] for q in cs):.2f} (≥ 1.00) ไม่มี shear stud",
          f"3 {sc['sleeve']}",
          "4 เหล็กเสริมรอบช่อง " + sc['trim'].replace('วางบนลอน deck ใต้ wire mesh', 'บนเก้าอี้/หลังลอน ใต้ตะแกรง'),
          f"5 แถบพื้น 1.0 ม. หักช่อง {sc['b_loss']:.2f} ม. UR {sc['ur']:.2f} (S_calc 3a) / ตำแหน่งอื่นต้องตรวจใหม่"]
    y = oy + 22.0; x0 = ox + 74
    for ln in L_: y = s.para(x0, y, ln, 110, 2.0, kind='note') - 0.6
    assert y > 14, y

def s401(P):
    s = Sheet('S-401', 'ผังโครงสร้างชั้นลอยและส่วนขยาย F4', 'S', '1:100')
    V = View(s, 40, 268, 100, w0=(88.0, 1.0), axes=('y', '-x'))
    D.grids(s, V, xr=(1.6, 17.3), yr=(88.0, 103.0), labels_y=['4', '5'])
    s.clip_view(V, (1.6, 17.3), (88.0, 103.0))
    G = mlines(s, V, P, lambda m: m['grp'].startswith(('CM_', 'BR_')) and abs(m['p0'][2] - m['p1'][2]) < 0.3)
    D.columns(s, V, z=3.0, systems=('MAIN', 'CM', 'BR'))
    F4 = {it['id']: it for it in P['S']['f4']['items']}
    for x in (10.66, 12.57, 14.49, 16.30): V.line((x, 97.45), (x, 101.95), 'THICK')
    V.line((10.66, 101.95), (16.30, 101.95), 'THICK'); V.line((10.66, 97.45), (16.22, 97.45), 'THICK')
    V.pline([(16.17, 97.40), (16.27, 97.40), (16.27, 97.50), (16.17, 97.50)], 'MED', True)
    for x in (10.66, 16.30): V.pline([(x - 0.05, 101.9), (x + 0.05, 101.9), (x + 0.05, 102.0), (x - 0.05, 102.0)], 'MED', True)
    s.clip = None
    fbb = []                                                                            # R28-S2: floor box cores FB1-FB3 (S_calc 3a / fig 3)
    for q_ in (P['S'].get('slab_cores') or {}).get('cores', []):
        c_ = V.P(tuple(q_['at'])); s.circle(c_, 0.6, 'MED'); tb_ = s.text(c_[0] + 1.2, c_[1] + 0.6, q_['tag'], 2.0, kind='note')
        fbb.append((c_[0] - 1.0, c_[1] - 1.2, c_[0] + 8.0, c_[1] + 3.2))
    pl = label_groups(s, V, P, G, skip=('CM_N',), placed=fbb)
    conn_tags(s, V, P, lambda c: 3.5 < c['at'][2] < 4.6 and c['type'] in ('FP', 'EP', 'CP', 'SB'), placed=pl)
    D.x_chain(s, V, 104.4, [6.27, 8.56, 10.66, 12.57, 14.49, 16.86], off=8.0, chain='s401x')
    s.dim(V.P((16.30, 102.3)), V.P((16.86, 102.3)), 3.0, value=0.56, chain='s401c4', h=2.0)
    for a_, b_ in ((88.45, 91.67), (91.67, 94.85), (94.85, 95.55), (95.55, 97.45), (97.45, 101.95)): s.dim(V.P((1.9, a_)), V.P((1.9, b_)), 6.0, value=round(b_ - a_, 2), chain='s401y', h=2.0)
    s.north(176, 82, ang=-90)
    V.line((2.10, 97.62), (10.70, 97.62), 'HIDDEN'); leader(s, V.P((5.20, 97.62)), V.P((4.5, 98.3)), 'GR1-5 + GR1-5J'); s.tag('member', 'GR1-5'); s.tag('member', 'GR1-5J')
    for xp in (2.10, 3.60, 5.20, 6.27, 8.56, 10.66): q = V.P((xp, 97.62)); s.rect(q[0] - 0.4, q[1] - 0.4, 0.8, 0.8, 'MED')
    V.line((10.70, 101.80), (16.76, 101.80), 'HIDDEN')
    for xp in (10.70, 12.57, 14.49, 16.30): q = V.P((xp, 101.80)); s.rect(q[0] - 0.4, q[1] - 0.4, 0.8, 0.8, 'MED')
    leader(s, V.P((12.57, 101.80)), V.P((12.1, 102.2)), 'GR1-F4'); s.tag('member', 'GR1-F4')
    q = V.P((16.30, 103.3)); s.text(q[0], q[1], f"CM_C4 {[i for i in P['S']['f4']['items'] if i['id'] == 'CM_C4'][0]['sec']}", 2.0, ha='c', va='m', mask=True, kind='member'); s.tag('member', 'CM_C4')
    leader(s, V.P((16.22, 97.45)), V.P((17.55, 96.6)), f"CM_C5 {F4['CM_C5']['sec']} (ฐานในตอม่อ PED-B5)", ha='r'); s.tag('member', 'CM_C5')
    for txt, p in ((f"CM_J4 {F4['CM_J4']['sec']}", (11.6, 99.7)), ):
        q = V.P(p); s.text(q[0], q[1], txt, 2.0, ha='c', va='m', mask=True, kind='member'); s.tag('member', txt.split()[0])
    for txt, p, t_, ha_ in ((f"CM_E4 {F4['CM_E4']['sec']}", (13.6, 101.95), (13.4, 101.4), 'r'), (f"CM_N4 {F4['CM_N4']['sec']}", (15.4, 97.45), (15.1, 98.0), 'l')):
        a_, b_ = V.P(p), V.P(t_); leader(s, a_, b_, txt, ha=t_[2] if False else ha_); s.tag('member', txt.split()[0])
    s.clip = None
    s.view_title(40, 72, 'ผังโครงสร้างชั้นลอย +4.20 (เส้นหนา = ส่วนขยาย F4)', '1:100', num='1')
    rows = [[it['id'], (it['what'].split(':')[0] if 'ที่ (' in it['what'] else it['what'].split(':')[0].split(' (')[0]), it['sec'], f"{it['ur']:.3f}"] for it in P['S']['f4']['items'] if it['id'] not in ('GR1-R', 'GR1-I', 'BR_B+GR', 'CM_K+GR')]
    for g_ in ('GR1-R', 'GR1-I'): s.tag('member', g_)
    yy = s.table(200, 280, [('รหัส', 28, 'l'), ('รายการ', 78, 'l'), ('หน้าตัด', 30, 'l'), ('UR', 12, 'c')], rows, h=2.0, wrap=True)
    g2_head_detail(s, P, 226, 60)                                                       # R25-S2
    slab_core_detail(s, P, 30, 40)                                                      # R28-S2
    notes(s, 240, yy - 8, ['หมายเหตุ', '1. พื้น metal deck ลอนสูง 50-55 มม. หนา 0.75 มม. (G550 เคลือบสังกะสี Z275) + คอนกรีตรวม 100 มม. wire mesh 4 มม.@0.20 ช่วง 1.91-2.29 ม. ค้ำยันกลางช่วงระหว่างเทเมื่อช่วง > 2.0 ม. (ตามตารางผู้ผลิต) / ขอบ y 101.95 ใช้แผ่นปิดขอบ pour stop หนา 1.5 มม. สูง 100 มม. ยิงยึดปีกบนคาน CM_E4 @ 0.30 / ไม่ใช้ shear stud: คานออกแบบแบบ non-composite (น้ำหนักพื้นคิดตามข้อ 2)', '2. ' + P['S']['f4']['basis'],
                          '3. เสา CM_CS SHS100 + แผ่นฐาน 200 มม. หุ้มด้วยผนังเบาหนา 0.25 ม. เฉพาะช่วงเสา (ผนังทั่วไป 100 มม.) ฐาน F4 (S-101)', '4. ราวกันตก GR1 ที่ขอบเปิด ดู A-501', '5. ส่วนขยาย F4 ไม่อยู่ในโมเดล / shop drawing เดิม: ผู้รับเหมาทำ shop drawing เพิ่มจาก S-401 S-402 S-601 ส่งตรวจก่อนผลิต (CM_N4 ใช้ ' + F4['CM_N4']['sec'] + ' แทน BH300)',
                          (lambda L: f"6. ระดับ: หลังเหล็กชั้นลอยทุกคาน (TOS) {lv(L['tos'])} / หลังแผ่นหัวเสา CM_C5 {lv(L['c5_cap'])} (แผ่นฐาน {lv(L['c5_base'])} ยาว {F4['CM_C5']['length']:.2f} ม.) / CM_C4 {lv(L['c4_cap'])} (แผ่นฐาน {lv(L['c4_base'])} ยาว {F4['CM_C4']['length']:.2f} ม.) / C039 {lv(L['c39_cap'])} ตัดหัวเสาถึง {lv(L['c39_top'])} + แผ่นรอง {L['c39_pack'] * 1000:.0f} มม. ใต้ CM_K (F4C-4)")(P['S']['f4']['lev'])], w=100)
    for r in ('S-101', 'A-501', 'S-601'): s.ref(r)
    return s

def cw4_joints(P, ck):
    """R12-S3: saw-cut joints that cross / touch the CW4 frame and the bands where no foot centre may sit (joint +- edge_min)."""
    JX, JY = slab_joints(P); b = P['tenant']['boulder_block']['box']; e = ck['edge_min']
    jx = [x for x in JX if b[0] - e < x < b[2] + e]; jy = [y for y in JY if b[1] - e < y < b[3] + e]
    return (f"(รอยต่อตัด S-103 x {' / '.join(f'{x:.2f}' for x in JX)}, y {JY[0]:.2f} + {P['structure']['slab']['joint_dy']:.2f}n: ห้ามศูนย์ขาในแถบ "
            + ' / '.join(f"x {x - e:.2f}-{x + e:.2f}" for x in jx) + ', ' + ' / '.join(f"y {y - e:.2f}-{y + e:.2f}" for y in jy) + ')')

def emt_text(P, ds):
    """R14-S6: conduit label from E_calc EX (ckt_label / route_desc, written by calc_e) for this sign; never the raw circuit list index."""
    ex = [e for e in (P.get('E') or {}).get('EX', []) if [round(v, 3) for v in e.get('at', [])[:2]] == [round(v, 3) for v in ds['sign_at'][:2]]]
    e = ex[0] if ex else {}
    lab = e.get('ckt_label') or ds.get('ckt_label'); rd = e.get('route_desc') or ds.get('route_desc')
    t = 'ท่อ EMT 1/2" รัด @ 0.50 ขึ้นผิวนอกเสา ไม่เจาะเสา'
    if lab: t += f' วงจร {lab}'
    return t + ' เส้นทางดู E-402 ผัง 2'

def sign_post_detail(s, P):
    """R13-S4: deck exit sign on a guard-post extension (GR1-DS) + FE hook bracket on guard posts (GR1-FE), side elevation 1:20 with breaks.
    Post, sign level and FE posts come from S_calc (which reads calc/E_calc.json), so a moved sign / FE follows."""
    it = {i['id']: i for i in P['S']['r10']['items']}; ds = it.get('GR1-DS'); fe = it.get('GR1-FE')
    if not ds: return
    k = 50.0; y0 = ds['at'][1]; zl = ds['zr'] - 1.10
    zb1, zb2 = ds['zr'] - 0.10, ds['zr'] - 0.50
    seg = [(ds['zbase'] - 0.02, zl + 0.12), (ds['z'][0] - 0.04, ds['zr'] + 0.04), (ds['zb'] - 0.04, ds['zt'] + 0.03)]   # shown bands, broken between
    base = [16.0]
    for a, b in seg[:-1]: base.append(base[-1] + (b - a) * k + 5.0)
    def Z(z):
        for (a, b), z0 in zip(seg, base):
            if a - 1e-6 <= z <= b + 1e-6: return z0 + (z - a) * k
        raise ValueError(z)
    X = lambda y: 300.0 + (y - y0) * k
    def V(ya, yb, za, zb, lay):                                   # vertical member drawn band by band
        for a, b in seg:
            lo, hi = max(a, za), min(b, zb)
            if hi > lo: s.rect(X(ya), Z(lo), (yb - ya) * k, Z(hi) - Z(lo), lay)
    V(y0 - 0.025, y0 + 0.025, ds['zbase'], ds['zr'], 'MED')                                   # guard post
    V(y0 + 0.025, y0 + 0.075, ds['z'][0], ds['z'][1], 'THICK')                                 # extension on the outer face
    s.rect(X(y0 + 0.075), Z(ds['zb']), 0.04 * k, Z(ds['zt']) - Z(ds['zb']), 'THICK')           # sign (edge-on)
    s.rect(X(y0 + 0.075), Z(ds['zt'] - 0.006), 0.04 * k, 0.006 * k, 'MED')                    # PL6 hanger
    for (a, b), z0 in zip(seg[:-1], base[:-1]):                                                # break marks
        zt_ = z0 + (b - a) * k
        for zz in (zt_ + 0.6, zt_ + 4.4): s.line((X(y0 - 0.08), zz), (X(y0 + 0.13), zz), 'XTHIN')
    s.line((X(y0 - 0.30), Z(zl)), (X(y0 + 0.12), Z(zl)), 'MED'); s.line((X(y0 - 0.30), Z(ds['zbase'])), (X(y0 + 0.10), Z(ds['zbase'])), 'THIN')
    for zz in (zb1, zb2):
        s.line((X(y0 - 0.045), Z(zz)), (X(y0 + 0.095), Z(zz)), 'MED'); s.circle((X(y0 - 0.045), Z(zz)), 0.6, 'MED', fillc='#000')
    s.circle((X(y0), Z(ds['zr'])), 0.0243 * k, 'THIN')                                         # top rail (cut)
    for a, b in seg:                                                                           # EMT conduit on the extension's side face (hidden behind it)
        lo, hi = max(a, ds['zbase'] - 0.02), min(b, ds['zb'])
        if hi > lo: s.line((X(y0 + 0.05), Z(lo)), (X(y0 + 0.05), Z(hi)), 'HIDDEN')
    for zz in (ds['zt'], ds['zb'], ds['zr'], ds['z'][0], zl):
        s.line((X(y0 + 0.13), Z(zz)), (X(y0 + 0.17), Z(zz)), 'XTHIN')
        s.text(X(y0 + 0.18), Z(zz), f'{zz:+.2f}', 2.0, va='m', kind='level')
    lx = 283.0
    L = [((X(y0 + 0.075), Z((ds['zb'] + ds['zt']) / 2)), f"ป้ายทางออก ({ds['kind']}) 0.45 x {ds['h']:.2f} สองหน้า แขวน PL6 + 2-M6"),
         ((X(y0 + 0.025), Z(ds['zb'] - 0.03)), f"เสาต่อ SHS50x50x3.2 ยาว {ds['length']:.2f} ฝาปิด PL3 ผิวนอกเสาราว"),
         ((X(y0), Z(ds['zr'])), f"ราวบน CHS48.6 {ds['zr']:+.2f} (เดิม) ไม่ตัดราว"),
         ((X(y0 - 0.045), Z(zb1)), 'สลัก 2-M12 8.8 ทะลุ ห่าง 0.40 + ปลอกกันบี้'),
         ((X(y0 + 0.05), Z(zb2 - 0.10)), emt_text(P, ds)),
         ((X(y0 - 0.025), Z(zl + 0.10)), f"เสาราว {ds['post']} SHS50x50x3.2 (เดิม) ที่ ({ds['at'][0]:.2f}, {ds['at'][1]:.2f})"),
         ((X(y0 - 0.25), Z(zl)), f"พื้นลาน / S_calc GR1-DS UR {ds['ur']:.2f}")]
    yy = 58.0
    for p_, t_ in L: leader(s, p_, (lx, yy), t_, ha='r'); yy -= 4.6
    if fe:                                                                                     # FE hook on a guard post (every post-mounted FE, S_calc GR1-FE)
        # R15-S5: 1:20 (kf 50) with a break between +0.10 and +0.70 above the floor; hook +1.00 dimensioned from the floor
        xf = 326.0; kf = 50.0; zb0, zb1, gap = 0.10, 0.70, 2.5
        Zf = lambda h: 16.0 + (min(h, zb0) + 0.05) * kf + (gap + (h - zb1) * kf if h >= zb1 else 0.0)
        pw = 0.05 * kf
        s.line((xf - 7, Zf(0)), (xf + 12, Zf(0)), 'MED')                                          # floor
        for a_, b_ in ((-0.05, zb0), (zb1, 1.10)): s.rect(xf - pw / 2, Zf(a_), pw, Zf(b_) - Zf(a_), 'MED')   # guard post SHS50 (broken)
        for zz in (Zf(zb0) + 0.6, Zf(zb1) - 0.6): s.line((xf - pw, zz - 0.5), (xf + pw, zz + 0.5), 'XTHIN')
        s.rect(xf + pw / 2, Zf(0.975), 0.06 * kf, 0.05 * kf, 'MED')                               # hook plate PL5x50
        for zz in (1.06, 0.89): s.line((xf - pw / 2 - 0.6, Zf(zz)), (xf + pw / 2 + 0.6, Zf(zz)), 'THIN')   # U-bolts M8
        s.pline([(xf + pw / 2 + 0.5, Zf(zb1)), (xf + pw / 2 + 0.5, Zf(0.95)), (xf + pw / 2 + 0.5 + 0.16 * kf, Zf(0.95)), (xf + pw / 2 + 0.5 + 0.16 * kf, Zf(zb1))], 'THIN')   # FE cylinder (broken, hangs from the hook)
        s.dim((xf - pw / 2, Zf(0)), (xf - pw / 2, Zf(1.00)), -3.5, value=1.00, chain='fe1', h=2.0)
        zl_ = {f['level']: f['z'] for f in fe['fes']}
        s.mtext(318.0, Zf(1.10) + 7.6, ['+1.00 จากพื้น', f"(≈ {zl_.get('deck', 0):+.2f} / {zl_.get('mezz', 0):+.2f})"], 2.0, lh=2.3, kind='level')
        lab = ' / '.join(f"{f['post']} ({f['level']})" for f in fe['fes'])
        s.mtext(318.0, 86.0, s.wrap(f"FE: ขอ PL5x50 + U-bolt M8 2 ตัว (ไม่เจาะ ไม่เชื่อม) หู +1.00 ยอดถัง ≤ 1.50 เสา {lab} (1:20)", 27), 2.0, lh=2.3, kind='note')
    s.view_title(205, 17, 'ป้ายทางออก GR1-DS / ขอแขวนถัง FE', '1:20', num='3')
    s.tag('member', 'GR1-DS')

def s402(P):
    s = Sheet('S-402', 'ผังโครงสร้างลาน bouldering และจุดยึดผนังปีน', 'S', '1:100')
    V = View(s, 40, 268, 100, w0=(66.6, 2.0), axes=('y', '-x'))
    D.grids(s, V, xr=(-2.0, 12.8), yr=(66.6, 76.2), labels_y=['1', '2'])
    s.clip_view(V, (-2.0, 12.8), (66.6, 76.2))
    G = mlines(s, V, P, lambda m: m['grp'].startswith('BD_') and abs(m['p0'][2] - m['p1'][2]) < 0.3)
    D.columns(s, V, z=4.0, systems=('MAIN', 'BD'))
    s.clip = None
    pl = label_groups(s, V, P, G)
    for m in P['members']:
        if m['grp'] in ('BD_C', 'BD_P'):
            place(s, V.P((m['p0'][0], m['p0'][1])), m['grp'], 2.0, pl, [(0, -5), (6, -5), (-6, -5), (0, 5), (7, 0)], kind='member'); s.tag('member', m['grp'])
    wpd = set()
    for m in P['members']:
        if m['grp'].startswith('WP') and abs(m['p0'][1] - P['gy']['1']) < 0.2 and -2.0 < m['p0'][0] < 12.8 and abs(m['p0'][0] - m['p1'][0]) < 0.01 and abs(m['p0'][1] - m['p1'][1]) < 0.01:
            k_ = round(m['p0'][0], 1)
            if k_ in wpd: continue
            wpd.add(k_); place(s, V.P((m['p0'][0], m['p0'][1])), m['grp'], 2.0, pl, [(0, 5), (0, 8), (5, 5), (-5, 5)], kind='member'); s.tag('member', m['grp'])
    conn_tags(s, V, P, lambda c: 5.4 < c['at'][2] < 6.5 and c['type'] in ('FP', 'CP', 'SB'), placed=pl)
    xs = sorted({round(m['p0'][0], 2) for m in P['members'] if m['grp'] == 'BD_J'})
    D.x_chain(s, V, 75.4, xs + [P['gx']['B']], off=16.0, chain='s402x')
    for a_, b_ in ((P['gy']['1'], 68.0), (68.0, 74.05), (74.05, P['gy']['2'])): s.dim(V.P((-1.9, a_)), V.P((-1.9, b_)), 10.0, value=round(b_ - a_, 2), chain='s402y', h=2.0)
    s.north(150, 120, ang=-90)
    V.line((-1.20, 68.10), (-1.20, 69.70), 'HIDDEN'); place(s, V.P((-1.20, 68.9)), 'GR1-D', 2.0, pl, [(-6, 0), (-6, 4), (-6, -4), (6, 0)], kind='member'); s.tag('member', 'GR1-D')
    sec_bd = SEC(P)['BD_BR']
    for xb in (-1.30, 12.15):
        V.line((xb, 68.05), (xb, 73.85), 'HIDDEN')
    place(s, V.P((12.15, 70.9)), 'BD_BR (รูปด้าน 2)', 2.0, pl, [(0, -4), (0, -7), (8, -4)], kind='member')
    # elevation 2: deck side brace BD_BR (VB019 x -1.30 / VB020 x 12.15), 1:50, y horizontal, z vertical
    ox, oz, k_ = 180.0, 92.0, 13.333
    E_ = lambda y, z: (ox + (y - P['gy']['1']) * k_, oz + (z - 1.0) * k_)
    s.line(E_(67.45, 1.0), E_(74.95, 1.0), 'THICK')
    for yc, nm in ((67.95, 'BD_P'), (74.05, 'BD_C')):
        s.line(E_(yc, 1.0), E_(yc, 6.30), 'MED'); s.text(E_(yc, 3.6)[0] + (1.0 if yc > 70 else -1.0), E_(yc, 3.6)[1], nm, 2.0, ha=('l' if yc > 70 else 'r'), va='m', kind='member')
    s.line(E_(67.75, 6.30), E_(74.65, 6.30), 'MED'); s.line(E_(67.75, 6.05), E_(74.65, 6.05), 'THIN')
    s.line(E_(68.05, 1.20), E_(73.85, 5.785), 'THICK')
    for yy_, zz_ in ((68.05, 1.20), (73.85, 5.785)): s.rect(E_(yy_, zz_)[0] - 1.6, E_(yy_, zz_)[1] - 1.6, 3.2, 3.2, 'THIN')
    s.dim(E_(68.05, 1.0), E_(73.85, 1.0), -9.0, value=5.80, chain='s402e')
    s.dim(E_(67.45, 1.20), E_(67.45, 5.785), -6.0, value=4.585, chain='s402z')
    s.text(E_(67.75, 6.30)[0] + 1, E_(67.75, 6.30)[1] + 2.5, '+6.30', 2.0, kind='level')
    xt = E_(74.65, 1.0)[0] + 6
    leader(s, E_(72.2, 4.48), (xt, E_(72.2, 4.48)[1] + 3), f"BD_BR {sec_bd['sec']} VB019 / VB020")
    leader(s, E_(73.85, 5.785), (xt, E_(73.85, 5.785)[1] + 9), 'GU-017..020 PL12x300x220 4xFW6x100')
    leader(s, E_(68.05, 1.20), (xt, oz + 12), 'x 12.15: gusset บนเสา BD_P (BPP-029)')
    s.text(xt + 1.0, oz - 2.1, 'VB020 x 12.15 = ศูนย์เสา x 12.20 - 50 มม.', 2.0, kind='note')
    s.text(xt + 1.0, oz + 7.3, 'x -1.30: VB019-PED บน CF1 ถึง +1.15', 2.0, kind='note')
    s.text(xt + 1.0, oz + 2.6, '(ไม่ยึดเสาลม WP_G1 / แรงถอน 12 kN S_calc)', 2.0, kind='note')
    s.view_title(ox, oz - 24, 'รูปด้านค้ำยันลาน BD_BR (แนว x -1.30 / x 12.15)', '1:75', num='2')
    sec = SEC(P); yk = 98
    for g in ('BD_C', 'BD_P', 'BD_BR'):
        s.text(40, yk, f"{g} {sec[g]['sec']}: {sec[g]['note'][:70]}", 2.0, kind='member'); s.tag('member', g); yk -= 4.6
    s.text(40, yk, f"กริด A x {P['gx']['A']:.2f} / กริด B x {P['gx']['B']:.2f} อยู่นอกขอบภาพ (ระยะถึงกริด B ตามมิติ)", 2.0, kind='note')
    s.text(40, yk - 9.2, 'แนว CW1 x 16.38 = ผิวด้านหลังโครงผนังปีน ห่างปีกในเสา B/2 (x 16.455) 75 มม. ผู้ผลิตผนังตรวจระยะก่อนติดตั้ง', 2.0, kind='note')
    s.view_title(40, 110, 'ผังโครงสร้างลาน bouldering +6.30', '1:100', num='1')
    CL = P['tenant']['climb_loads']
    rows = [[c['id'], f"({c['a'][0]:.2f}, {c['a'][1]:.2f}) - ({c['b'][0]:.2f}, {c['b'][1]:.2f})", f"{lv(c['z'][0])} ถึง {lv(c['z'][1])}"] for c in P['tenant']['climbing_walls']]
    bb = P['tenant']['boulder_block']; ck = [i for i in P['S']['r10']['items'] if i['id'] == 'CW4-S1'][0]
    rows.append([bb['id'], f"กรอบ x {bb['box'][0]:.2f}-{bb['box'][2]:.2f} y {bb['box'][1]:.2f}-{bb['box'][3]:.2f} (A-101)", f"{lv(bb['z'][0])} ถึง {lv(bb['z'][1])}"])
    s.text(160, 274, 'จุดยึดผนังปีนผา (งานบริษัทยิม: โครงผนังโดยผู้ผลิตผนัง)', 2.4, bold=True, kind='title')
    yy = s.table(160, 270, [('ผนัง', 14, 'c'), ('แนว (x, y)', 96, 'l'), ('ระดับ', 50, 'c')], rows, h=2.0)
    yy = notes(s, 160, yy - 8, ['ข้อกำหนดจุดยึด', f"1. แรงออกแบบที่จุดยึด: protection {CL['protection_kN']} kN, top anchor {CL['top_anchor_kN']} kN, auto-belay {CL['autobelay_kN']} kN, น้ำหนักผนัง {CL['wall_DL_kPa']} kPa ({CL['standard']})",
        '2. CW1 (y 69.30-77.30 ข้ามกริด 2 สูง 12 ม.) เป็นโครงยืนอิสระของผู้ผลิต ค้ำยันลงพื้นบนฐานรากของตนเอง ห่างผนังอาคาร ≥ 50 มม. ห้ามยึดหรือถ่ายแรงเข้า girt และเสาโครงหลัก (girt ไม่ได้ออกแบบรับแรงปีนผา)',
        '3. CW2 ตั้งบนพื้นชั้นล่าง ยึดหัวด้วยค้ำไปยังโครงลาน BD_J ห้ามเชื่อมกับ girt', '4. CW3 ยึดกับคาน BD_S / BD_J ด้วยแผ่นยึด ไม่เจาะปีกคาน',
        '5. ผู้ผลิตผนังต้องส่งแบบ + รายการคำนวณจุดยึดให้ผู้ออกแบบตรวจก่อนติดตั้ง ห้ามเชื่อมหรือเจาะชิ้นส่วนหลักโดยไม่ได้รับอนุมัติ', f"6. มิติแนว x ในผังเป็นพิกัด x ของแนวตง BD_J (กริด A = x {P['gx']['A']:.2f}) แนว y ระหว่าง BD_S (y 68.00) และ BD_G (y 74.05)",
        f"7. CW4 บล็อกโบลเดอร์อิสระบนพื้น S1 หนา 0.15 ม. (S-103) ไม่ยึดโครงอาคาร: ผู้ผลิตส่งแรงที่ขาทุกขา (ดิ่ง ราบ ถอน) และการตรวจพลิกคว่ำ (FS ≥ 1.5 ด้วยน้ำหนักตัวเอง) ก่อนติดตั้ง / ขาละ ≤ {ck['N_all']:.0f} kN ใช้งาน แผ่นรองขา ≥ {ck['plate']:.0f}x{ck['plate']:.0f}x12 มม. ระยะขา ≥ 1.0 ม. ศูนย์ขาห่างขอบพื้น รอยต่อตัด และรอยต่อเท ≥ {ck['edge_min']:.2f} ม. {cw4_joints(P, ck)} (Westergaard กลางแผ่น {ck['sig_i']:.2f} / {ck['phi_ft']:.2f} MPa ที่ขอบ {ck['sig_e']:.2f} MPa เกิน) / "
        f"ถ้าต้องยึด: พุกเคมี M12 ฝัง 100 มม. แรงถอน ≤ {ck['T_all']:.1f} kN แรงราบ ≤ 3.0 kN ต่อพุก ระยะพุก ≥ 1.0 ม. ห้ามเจาะทะลุพื้น (S_calc CW4-S1 UR {ck['ur']:.2f}) / เกินค่านี้ต้องทำฐานแยกตามแบบผู้ออกแบบ"], w=170)
    s.ref('S-701')
    sign_post_detail(s, P)
    return s

# ------------------------------------------------------------------ stairs
def front_guard_details(s, P):
    """R15 follow-up S2: front-stair handrails / GR-ST barrier / ST2 north GR1-W (S_calc stairs_front + r10 HR-ST GR-ST GR1-W-N): schedule, post base on the
    tread (1:10), GR-ST end at the PL1-R wall (1:20), GR1-W side-mounted on SW-N (1:20)."""
    SF = P['S']['stairs_front']; R10 = {i['id']: i for i in P['S']['r10']['items']}
    st1 = next((st for st in SF if st.get('barrier')), SF[0]); st2 = next((st for st in SF if st.get('guard_n')), SF[-1])
    g = st1.get('barrier'); gn = st2.get('guard_n'); hr1 = st1['handrail_anchor']
    if not g or not gn: return
    ids = [k for k in ('HR-ST', 'GR-ST', 'HR-ST-R', 'GR-ST-R', 'GR-ST-I', 'GR-ST-E', 'GR1-W-N') if k in R10]
    yy_ = lambda v: ' '.join(f'{x:.2f}' for x in v)
    ph = [p_ for st in SF for p_ in st['handrail_anchor']['posts'] if p_['role'] == 'H']; pg = [p_ for p_ in hr1['posts'] if p_['role'] != 'H']
    swn = next(sd for sd in st2['sides'] if sd.get('id') == 'SW-N')
    hrc = hr1['rail_chk']; pgh = sorted({p_['y'] for p_ in pg if p_['role'] == 'GH'})
    rows = [['HR-ST', (f"{st1['id']} – บนเสา GR-ST y {yy_(pgh)} / " if not any(p_['y'] < 90 for p_ in ph) else f"{st1['id']} y {yy_(sorted({p_['y'] for p_ in ph if p_['y'] < 90}))} / ")
             + f"{st2['id']} y {yy_(st2['handrail_anchor']['lines_y'])} x {yy_(st2['handrail_anchor']['posts_x'])}", 'Ø60.5x3.0 + PL10x150 + 4-M10 A4-70 hef 80', f"{R10['HR-ST']['ur']:.2f}"],
            ['GR-ST', f"{st1['id']} y {yy_(sorted({p_['y'] for p_ in pg}))} x {yy_(hr1['posts_x'])}", 'Ø60.5x3.9 + PL10x150 + 4-M10 A4-70 hef 100', f"{R10['GR-ST']['ur']:.2f}"],
            ['HR-ST-R', f"ยื่นจากเสา {max(hrc['ext']):.2f} / {st1['id']} ศก.ราว y {yy_(hr1['rail_y'])} สุทธิ {hr1['rail_net']:.2f}", f"Ø40x3.0 / ขายึด Ø16 ศก.-ศก. {hr1['rail_off']} ห่างซี่ {hr1['rail_clear_infill']}", f"{R10['HR-ST-R']['ur']:.2f}"],
            ['GR-ST-R', f"ขอบทางเดิน y {yy_(g['walk'])} + ปิดข้าง", 'ราวบน/ล่าง Ø42.7x2.0 (ล่าง +0.10)', f"{R10['GR-ST-R']['ur']:.2f}"],
            ['GR-ST-I', f"ซี่ {g['n_bars']} ซี่", 'Ø16 @110 ช่องว่าง ≤ 94', f"{R10['GR-ST-I']['ur']:.2f}"],
            ['GR-ST-E', f"ปลายปิดข้างที่ผนัง PL1-R {g['n_end']} จุด (รูป 3)", 'FB40x8 + 1-M10 ทะลุ + PL6x60x60', f"{R10['GR-ST-E']['ur']:.2f}"],
            ['GR1-W-N', f"{st2['id']} y {gn['y']:.2f} x {yy_(gn['posts_x'])} ห่างราวจับ 70 (รูป 4)", 'SHS50x3.2 + PL10x150x220 + 4-M12 hef 90', f"{R10['GR1-W-N']['ur']:.2f}"],
            ['SW-N', 'ผนัง 150 รับ GR1-W-N (ดัดแนวตั้ง)', f"Mu {gn['Mv']:.2f} / {gn['phiMv']:.1f} kNm/ม. DB10@0.20 ตั้ง 2 ด้าน", f"{swn['ur']:.2f}"]]
    s.text(196, 186, 'ราวบันไดหน้า ST1 ST2 / ราวกั้น GR-ST / ราวกันตก ST2 เหนือ (S_calc stairs_front)', 2.4, bold=True, kind='title')
    yt = s.table(196, 182, [('รหัส', 17, 'c'), ('ตำแหน่ง', 58, 'l'), ('หน้าตัด / การยึด', 58, 'l'), ('UR', 9, 'c')], rows, h=2.0, rh=4.6, wrap=True)
    for k in ids: s.tag('member', k)
    # ---- 2: post base on the tread, plan 1:10 (post (x, y) nearest the side wall: edge to nosing + wall joint), y to the right, x up (nosing at the bottom)
    p0 = min(pg, key=lambda p_: (p_['ca'][1], p_['x'])); tr = next(t_ for t_ in st1['treads'] if t_['x'][0] - 1e-6 <= p0['x'] <= t_['x'][1] + 1e-6)
    y0 = st1['box'][1]; k2 = 100.0; X2, Y2 = 194.0, 97.0
    T2 = lambda x, y: (X2 + (y - (y0 - 0.10)) * k2, Y2 + (x - tr['x'][0]) * k2)
    ye = y0 + 0.30
    s.fill([T2(tr['x'][0], y0 - 0.10), T2(tr['x'][1], y0 - 0.10), T2(tr['x'][1], y0), T2(tr['x'][0], y0)], 0.6); s.pline([T2(tr['x'][0], y0 - 0.10), T2(tr['x'][1], y0 - 0.10), T2(tr['x'][1], y0), T2(tr['x'][0], y0)], 'MED', True)
    s.line(T2(tr['x'][0], y0), T2(tr['x'][0], ye), 'THICK'); s.line(T2(tr['x'][1], y0), T2(tr['x'][1], ye), 'MED')
    s.rect(*T2(p0['x'] - 0.075, p0['y'] - 0.075), 0.15 * k2, 0.15 * k2, 'MED')
    s.circle(T2(p0['x'], p0['y']), 0.06050 / 2 * k2, 'MED'); s.circle(T2(p0['x'], p0['y']), (0.0605 / 2 - 0.0039) * k2, 'THIN')
    for dx in (-0.05, 0.05):
        for dy in (-0.05, 0.05): s.circle(T2(p0['x'] + dx, p0['y'] + dy), 0.6, 'MED', fillc='#000')
    xa = p0['x'] - 0.05; ya_ = p0['y'] - 0.05
    s.dim(T2(tr['x'][0], ye - 0.03), T2(xa, ye - 0.03), 0.0, value=round(xa - tr['x'][0], 3), chain='gb2x', h=2.0)
    s.dim(T2(xa, ye - 0.03), T2(xa + 0.10, ye - 0.03), 0.0, value=0.10, chain='gb2x', h=2.0)
    s.dim(T2(tr['x'][0] + 0.01, y0), T2(tr['x'][0] + 0.01, ya_), -4.0, value=round(ya_ - y0, 3), chain='gb2y', h=2.0)
    s.dim(T2(tr['x'][0] + 0.01, ya_), T2(tr['x'][0] + 0.01, ya_ + 0.10), -4.0, value=0.10, chain='gb2y', h=2.0)
    lx = X2 + 0.40 * k2
    for (p_, t_), yy in zip(((T2(p0['x'] + 0.075, p0['y'] + 0.06), 'PL10x150x150'), (T2(p0['x'] + 0.05, p0['y'] + 0.05), '4-M10 A4-70'),
                              (T2(tr['x'][0], y0 + 0.27), 'จมูก')), (Y2 + 31, Y2 + 26.5, Y2 + 2)):
        leader(s, p_, (lx, yy), t_)
    q_ = T2((tr['x'][0] + tr['x'][1]) / 2, y0 - 0.05); s.text(q_[0], q_[1], 'PL1-R', 2.0, ha='c', va='m', rot=90, mask=True, kind='note')
    s.view_title(192, 86, f"ฐานเสา ({p0['x']:.2f}, {p0['y']:.2f})", '1:10', num='2')
    # ---- 3: GR-ST closure end at the PL1-R wall, section at x = post (looking +x), y to the right, z up, 1:20 with a break
    k3 = 50.0; X3, Y3 = 268.0, min(96.0, yt - 6.0 - ((1.04 - 0.30) * 50.0 + 3.0 + (p0['h'] + tr['z'] - (p0['h'] + tr['z'] - 0.10)) * 50.0)); zc0, zb0, zb1 = 0.30, 1.04, round(p0['h'] + tr['z'] - 0.10, 2)
    ztop = round(tr['z'] + p0['h'], 3); zbot = round(tr['z'] + st1['riser'] / 2 + 0.10, 3); zbt = g['end_z']
    Z3 = lambda z: Y3 + (min(z, zb0) - zc0) * k3 + (3.0 + (z - zb1) * k3 if z >= zb1 else 0.0)
    T3 = lambda y, z: (X3 + (y - (y0 - 0.18)) * k3, Z3(z))
    def vbar(ya, yb, za, zb, lay='MED'):
        if za < zb0: s.rect(T3(ya, za)[0], Z3(za), (yb - ya) * k3, Z3(min(zb, zb0)) - Z3(za), lay)
        if zb > zb1: s.rect(T3(ya, zb1)[0], Z3(zb1), (yb - ya) * k3, Z3(zb) - Z3(zb1), lay)
    wy = [y0 - 0.10, y0]
    g3 = [T3(wy[0], zc0), T3(wy[1], zc0), T3(wy[1], 1.00), T3(wy[0], 1.00)]; s.fill(g3, 0.6); s.pline(g3, 'MED', True)
    s.line(T3(y0 - 0.18, 0.90), T3(wy[0], 0.90), 'MED')
    for yd in (y0 - 0.16, y0 - 0.13):
        for zd in (0.50, 0.70): s.circle(T3(yd, zd), 0.2, 'XTHIN')
    s.line(T3(wy[1], tr['z']), T3(y0 + 0.30, tr['z']), 'THICK')
    s.fill([T3(wy[1], zc0), T3(y0 + 0.30, zc0), T3(y0 + 0.30, tr['z']), T3(wy[1], tr['z'])], 0.85)
    vbar(p0['y'] - 0.03025, p0['y'] + 0.03025, tr['z'] + 0.01, ztop)                                     # post
    s.rect(T3(p0['y'] - 0.075, 0)[0], Z3(tr['z']), 0.15 * k3, 0.01 * k3, 'MED')
    vbar(y0 + 0.02, y0 + 0.028, zbot, ztop, 'THICK')                                                    # FB40x8 end bar
    for zr in (zbot, ztop):                                                                              # rails Ø 42.7 (along y, cut by the view -> two lines)
        s.line(T3(y0 + 0.028, zr - 0.021), T3(y0 + 0.30, zr - 0.021), 'THIN'); s.line(T3(y0 + 0.028, zr + 0.021), T3(y0 + 0.30, zr + 0.021), 'THIN')
    s.rect(*T3(wy[1], zbt - 0.025), 0.02 * k3, 0.05 * k3, 'THIN')                                       # tab PL6
    s.line(T3(wy[0] - 0.012, zbt), T3(y0 + 0.035, zbt), 'MED')                                          # through-bolt
    s.fill([T3(wy[0] - 0.006, zbt - 0.03), T3(wy[0], zbt - 0.03), T3(wy[0], zbt + 0.03), T3(wy[0] - 0.006, zbt + 0.03)], 0.0)
    zz = Z3(zb0) + 1.5; s.line((T3(y0 - 0.02, 0)[0], zz - 0.8), (T3(y0 + 0.30, 0)[0], zz + 0.8), 'XTHIN')
    for z_, txt in ((1.00, '+1.00'), (0.90, 'ดิน +0.90'), (tr['z'], f"{tr['z']:+.2f}"), (ztop, f"{ztop:+.2f}")):
        q = T3(y0 - 0.18, z_); s.line(q, (q[0] - 2.0, q[1]), 'XTHIN'); s.text(q[0] - 2.4, q[1], txt, 2.0, ha='r', va='m', kind='level', mask=True)
    lx3 = 300.0; yy = Z3(ztop) - 1.0
    for p_, t_ in ((T3(p0['y'], ztop - 0.04), f"เสา GR-ST Ø60.5x3.9 y {p0['y']:.2f}"), (T3(y0 + 0.20, ztop + 0.021), 'ราว Ø42.7x2.0 บน/ล่าง'),
                   (T3(y0 + 0.024, zbot + 0.20), 'FB40x8 ห่างผิวผนัง 20'), (T3(y0 + 0.01, zbt + 0.02), 'หู PL6 รูยาวแนวราบ ±10'),
                   (T3(y0 - 0.05, zbt), f"1-M10 A4-70 ทะลุผนัง {zbt:+.2f}"), (T3(wy[0] - 0.003, zbt - 0.025), 'แผ่นหลัง PL6x60x60 เหนือดิน'),
                   (T3(y0 - 0.05, 0.50), 'PL1-R 100 ห้ามพุกที่ผิว (ขอบ 50)')):
        leader(s, p_, (lx3, yy), t_); yy -= 4.4
    s.view_title(262, Y3 - 9.0, f"ปลาย GR-ST ที่ผนัง PL1-R (ตัด x {p0['x']:.2f})", '1:20', num='3')
    # ---- 4: GR1-W-N side-mounted on SW-N (section at the east post, looking west), y to the right, z up, 1:20 with a break
    k4 = 50.0; X4, Y4 = 258.0, 27.0; zc4, zb4a, zb4b = 0.62, 1.16, 1.98
    yw0, yw1 = swn['y_wall']; xp4 = max(gn['posts_x']); tr4 = next((t_['z'] for t_ in st2['treads'] if t_['x'][0] - 1e-6 <= xp4 <= t_['x'][1] + 1e-6), st2['landing'][2])
    Z4 = lambda z: Y4 + (min(z, zb4a) - zc4) * k4 + (3.0 + (z - zb4b) * k4 if z >= zb4b else 0.0)
    T4 = lambda y, z: (X4 + (y - (yw0 - 0.30)) * k4, Z4(z))
    g4 = [T4(yw0, zc4), T4(yw1, zc4), T4(yw1, 1.00), T4(yw0, 1.00)]; s.fill(g4, 0.6); s.pline(g4, 'MED', True)
    pc4 = swn.get('ped_cast'); onped = bool(pc4) and pc4['x'][0] - 1e-6 <= xp4 <= pc4['x'][1] + 1e-6
    if onped:                                                              # R16-S2: section x lies over pedestal A/6 -> wall cast against it, dowels
        yc0, yc1 = pc4['y']; yp1 = yc1 + 0.16                          # pedestal drawn 0.16 deep, broken
        g4c = [T4(yw1, zc4), T4(yc1, zc4), T4(yc1, 1.00), T4(yw1, 1.00)]; s.fill(g4c, 0.6); s.line(g4c[1], g4c[2], 'XTHIN'); s.line(g4c[2], g4c[3], 'MED')
        gp = [T4(yc1, zc4), T4(yp1, zc4), T4(yp1, 0.85), T4(yc1, 0.85)]; s.fill(gp, 0.45); s.pline(gp, 'MED', True)
        s.fill([T4(yc1, 0.85), T4(yp1, 0.85), T4(yp1, 1.00), T4(yc1, 1.00)], 0.8); s.line(T4(yc1, 1.00), T4(yp1, 1.00), 'THICK')
        q0, q1 = T4(yp1, zc4 - 0.02), T4(yp1, 1.02); xm = q0[0] + 0.3; ym = (q0[1] + q1[1]) / 2
        s.fill([T4(yp1, zc4), (xm + 3.0, q0[1]), (xm + 3.0, q1[1]), T4(yp1, 1.00)], 1.0)
        s.pline([q0, (xm, ym - 1.2), (xm - 1.0, ym - 0.4), (xm + 1.0, ym + 0.4), (xm, ym + 1.2), q1], 'THIN')
        for zd in (0.70, 0.90): s.line(T4(yw0 + 0.05, zd), T4(yc1 + 0.15, zd), 'MED')
    else:
        s.fill([T4(yw1, 0.85), T4(yw1 + 0.22, 0.85), T4(yw1 + 0.22, 1.00), T4(yw1, 1.00)], 0.8); s.line(T4(yw1, 1.00), T4(yw1 + 0.22, 1.00), 'THICK')
        for yd in (yw1 + 0.06, yw1 + 0.14):
            for zd in (0.70, 0.78): s.circle(T4(yd, zd), 0.2, 'XTHIN')
    if tr4 > zc4: s.line(T4(yw0 - 0.30, tr4), T4(yw0, tr4), 'THICK')
    zp = gn['zplate']; zr_ = gn['zrow']
    s.rect(*T4(yw0 - 0.010, zp[0]), 0.010 * k4, (zp[1] - zp[0]) * k4, 'MED')
    for zr in zr_:
        s.line(T4(yw0, zr), T4(yw0 + 0.09, zr), 'MED'); s.line(T4(yw0 + 0.09, zr - 0.012), T4(yw0 + 0.09, zr + 0.012), 'MED')
    ypf = yw0 - 0.010
    for za, zb in ((zp[0], zb4a), (zb4b, gn['top'])):
        s.rect(T4(ypf - 0.05, 0)[0], Z4(za), 0.05 * k4, Z4(zb) - Z4(za), 'MED')
    zz = Z4(zb4a) + 1.5; s.line((T4(ypf - 0.08, 0)[0], zz - 0.8), (T4(ypf + 0.03, 0)[0], zz + 0.8), 'XTHIN')
    for zr in (1.10, gn['top'] + 0.0243): s.circle(T4(ypf - 0.025, zr), 0.0243 * k4, 'THIN')
    s.line(T4(ypf - 0.025, 1.10 + 0.0243), T4(ypf - 0.025, zb4a), 'HIDDEN')
    for z_, txt in ((1.00, '+1.00'), (gn['top'], f"{gn['top']:+.2f}"), (tr4, f"{tr4:+.2f}")):
        if z_ < zc4: continue
        q = T4(yw0 - 0.30, z_); s.line(q, (q[0] - 2.0, q[1]), 'XTHIN'); s.text(q[0] - 2.4, q[1], txt, 2.0, ha='r', va='m', kind='level', mask=True)
    s.dim(T4(yw0 - 0.06, zr_[0]), T4(yw0 - 0.06, 1.00), -3.0, value=round(1.00 - zr_[0], 3), chain='g4z', h=2.0)
    s.dim(T4(yw0 - 0.06, zr_[1]), T4(yw0 - 0.06, zr_[0]), -3.0, value=round(zr_[0] - zr_[1], 3), chain='g4z', h=2.0)
    lx4 = 300.0; yy = Z4(gn['top']) + 2.0
    for p_, t_ in ((T4(ypf - 0.025, gn['top'] + 0.0243), 'ราวบน CHS48.6 ต่อจาก GR1-R'), (T4(ypf - 0.05, zb4b + 0.05), f"GR1-W-N SHS50x3.2 x {yy_(gn['posts_x'])}"),
                   (T4(ypf - 0.025, 1.10), 'ราวล่าง +1.10 ซี่ RB16 @110'), (T4(yw0 - 0.005, zp[1] - 0.02), 'PL10x150x220 ข้างผนัง'),
                   (T4(yw0 + 0.06, zr_[0]), f"4-M12 hef 90 ขอบ {gn['c_end']} / {gn['c_joint']} มม."), (T4((yw0 + yw1) / 2, 0.66), f"SW-N 150 UR {swn['ur']:.2f} (S-105)")) + \
                  (((T4(yc1 + 0.08, 0.90), 'DB12@0.20 อีพ็อกซีเข้าตอม่อ'), (T4((yc1 + yp1) / 2, 0.66), f"ตอม่อ {swn['ped']['grid']} หล่อชน ไม่มีฐานแถบ")) if onped else ()):
        leader(s, p_, (lx4, yy), t_); yy -= 4.4
    s.view_title(250, 18, f"GR1-W-N ST2 เหนือ ติดข้าง SW-N (ตัด x {xp4:.2f})", '1:20', num='4')
    s.ref('S-105'); s.ref('A-502')

def gb2st_steps(s, P):
    """R16-S (round 16 item 1): 1:25 long sections of GB2 A at the front stairs (S_calc stairs_front gb2a.step): normal +0.85 -> lowered top over the stair
    width only; upper top bars bent down 12db at the step, lower top bars run ld past the step or hook into the pedestal, 3rd bottom DB16 cut-off,
    stirrups for each depth + hanger stirrups at the re-entrant corner. Broken views (zig-zag), lengths written on the dimensions; bar marks 1-7 + legend."""
    SF = P['S']['stairs_front']; k = 40.0; X0 = 32.0; gap = 3.0; Ys = [72.0, 19.0]; stp0 = None
    def mark(p_, q_, n_):
        s.line(p_, q_, 'XTHIN'); s.circle(p_, 0.35, 'THIN', fillc='#000'); s.circle(q_, 1.7, 'THIN', fillc='#fff')
        s.text(q_[0], q_[1], str(n_), 2.0, ha='c', va='m', kind='tag', mask=True)
    for idx, st in enumerate(SF[:2]):
        ga = st['gb2a']; stp = ga.get('step')
        if not stp: continue
        stp0 = stp0 or stp
        y0, y1 = ga['y']; zA = ga['top']; SS = {d['side']: d for d in stp['steps']}; S_, N_ = SS['S'], SS['N']
        fS, fN = S_['ped_face'], N_['ped_face']; pwS, pwN = S_['ped_w'], N_['ped_w']
        shS = min(pwS, 0.40) if (S_['top_low'] == 'ldh' or S_['b3_hook']) else (0.36 if S_.get('hook') else 0.20); shN = min(pwN, 0.40) if (N_['top_low'] == 'ldh' or N_['b3_hook']) else (0.36 if N_.get('hook') else 0.20)
        HK = {'S': S_.get('hook'), 'N': N_.get('hook')}                                    # R17-S1 / R19-S1: every grid-A pedestal - bars hook 90 deg 25 clear of the column web
        tb_ = {k_: (-1 if (h_ and h_.get('tail_bot') == 'down') else 1) for k_, h_ in HK.items()}   # R19-S1: bottom-bar tails down where bar 2 hooks too (3/A 6/A)
        def yend(sd, f_, sg, pw_):
            h_ = HK[sd]; return h_['y_hook'] if h_ else f_ + sg * (pw_ - 0.05)
        iv = ([[fS - shS, y0 + 0.36]] if S_['dist'] <= 1.0 else [[fS - shS, fS + 0.20], [y0 - 0.85, y0 + 0.36]]) + \
             ([[y1 - 0.36, fN + shN]] if N_['dist'] <= 1.0 else [[y1 - 0.36, y1 + 0.85], [fN - 0.20, fN + shN]])
        Y0 = Ys[idx]
        def U(y):
            u = X0
            for a, b in iv:
                if y <= b + 1e-9: return u + (max(y, a) - a) * k
                u += (b - a) * k + gap
            return u - gap
        T = lambda y, z: (U(y), Y0 + z * k)
        def clip(ya, yb): return [(max(ya, a), min(yb, b)) for a, b in iv if min(yb, b) > max(ya, a) + 1e-9]
        def box(ya, yb, za, zb, g):
            for a, b in clip(ya, yb):
                pts = [T(a, za), T(b, za), T(b, zb), T(a, zb)]; s.fill(pts, g); s.line(pts[0], pts[1], 'MED'); s.line(pts[2], pts[3], 'MED')
        def bar(pts, lay='MED'):
            for (ya, za), (yb, zb) in zip(pts[:-1], pts[1:]):
                if abs(ya - yb) < 1e-9:
                    if clip(ya - 1e-6, ya + 1e-6): s.line(T(ya, za), T(yb, zb), lay)
                    continue
                for a, b in clip(min(ya, yb), max(ya, yb)): s.line(T(a, za), T(b, zb), lay)
        box(fS - pwS, fS, -0.10, 0.85, 0.72); box(fN, fN + pwN, -0.10, 0.85, 0.72)
        box(fS, y0, 0.05, 0.85, 0.88); box(y1, fN, 0.05, 0.85, 0.88); box(y0, y1, 0.05, zA, 0.88)
        ztr = next((t_['z'] for t_ in st['treads'] if t_['x'][0] - 1e-6 <= P['gx']['A'] <= t_['x'][1] + 1e-6), zA)
        for a, b in clip(y0, y1): s.line(T(a, ztr), T(b, ztr), 'HIDDEN')
        for yv, za, zb in ((fS, -0.10, 0.85), (fN, -0.10, 0.85), (y0, zA, 0.85), (y1, zA, 0.85)):
            if clip(yv - 1e-6, yv + 1e-6): s.line(T(yv, za), T(yv, zb), 'MED')
        for a, b in iv:                                                        # piece ends: zig-zag break lines
            for yv in (a, b):
                zt_ = zA if y0 < yv < y1 else 0.85; zb_ = -0.10 if (yv < fS or yv > fN) else 0.05
                q0, q1 = T(yv, zb_ - 0.03), T(yv, zt_ + 0.03); xm = q0[0]; ym = (q0[1] + q1[1]) / 2
                s.pline([q0, (xm, ym - 1.2), (xm - 1.0, ym - 0.4), (xm + 1.0, ym + 0.4), (xm, ym + 1.2), q1], 'THIN')
        c = 0.04; h12 = stp['hook12']; zth, ztl, zb = stp['z_top_hi'], stp['z_top_lo'], stp['z_bot']
        p3b = [(yend('S', fS, -1, pwS), zb), (yend('N', fN, 1, pwN), zb)]                                    # 3: 2-DB16 bottom, hooked at every pedestal (R19-S1)
        if HK['S']: p3b = [(p3b[0][0], zb + tb_['S'] * h12)] + p3b
        if HK['N']: p3b = p3b + [(p3b[-1][0], zb + tb_['N'] * h12)]
        bar(p3b, 'MED')
        e3 = [S_['b3_end'], N_['b3_end']]; p3 = [(e3[0], zb + 0.025), (e3[1], zb + 0.025)]
        if S_['b3_hook']: p3 = [(e3[0], zb + 0.025 + tb_['S'] * h12)] + p3
        if N_['b3_hook']: p3 = p3 + [(e3[1], zb + 0.025 + tb_['N'] * h12)]
        bar(p3, 'THICK')                                                                                    # 4: 3rd bottom DB16
        for f_, ys_, sg in ((fS, y0, -1), (fN, y1, 1)):                                                     # 1: upper top bars, bent down 12db at the step
            pw_ = pwS if sg < 0 else pwN; sd = 'S' if sg < 0 else 'N'; ye_ = yend(sd, f_, sg, pw_)
            bar([(ys_ + sg * c, zth - h12), (ys_ + sg * c, zth), (ye_, zth)] + ([(ye_, zth - h12)] if HK[sd] else []), 'MED')
        eT = [S_['top_low_end'], N_['top_low_end']]; pT = [(eT[0], ztl), (eT[1], ztl)]
        if S_['top_low'] == 'ldh': pT = [(eT[0], ztl - h12)] + pT
        if N_['top_low'] == 'ldh': pT = pT + [(eT[1], ztl - h12)]
        bar(pT, 'MED')                                                                                      # 2: lower top bars
        h12m = 12 * 0.012
        for sd, f_, sg, pw_, ys_ in (('S', fS, -1, pwS, y0), ('N', fN, 1, pwN, y1)):                       # 5: middle DB12 (deep): hooked at every pedestal (R19-S1)
            ye_ = yend(sd, f_, sg, pw_) - (sg * 0.02 if HK[sd] else 0.0); pm = [(ye_, stp['mid_hi']), (ys_ + sg * c, stp['mid_hi'])]   # DB12 hook 20 inside the DB16 tails
            if HK[sd]: pm = [(ye_, stp['mid_hi'] + h12m)] + pm
            bar(pm, 'THIN')
        for sd, f_, sg in (('S', fS, -1), ('N', fN, 1)):                                                     # column web through the pedestal (C005 C007 C009 C011)
            h_ = HK[sd]
            if not h_: continue
            for yw_ in (h_['web_y'] - h_['tw'] / 2000, h_['web_y'] + h_['tw'] / 2000):
                if clip(yw_ - 1e-6, yw_ + 1e-6): s.line(T(yw_, -0.10), T(yw_, 0.85), 'THICK')
        ml = [max(fS + c, y0 - 0.60), min(fN - c, y1 + 0.60)]; bar([(ml[0], stp['mid_lo']), (ml[1], stp['mid_lo'])], 'THIN')
        for ya_, yb_, zt_ in ((fS, y0, 0.85), (y0, y1, zA), (y1, fN, 0.85)):                                # 6: stirrups RB9@0.20 (each depth)
            nn = max(1, int(round((yb_ - ya_ - 0.10) / 0.20)))
            for i in range(nn + 1):
                yv = ya_ + 0.05 + i * (yb_ - ya_ - 0.10) / nn
                if clip(yv - 1e-6, yv + 1e-6): s.line(T(yv, 0.05 + c), T(yv, zt_ - c), 'XTHIN')
        for ys_, sg in ((y0, -1), (y1, 1)):                                                                 # 7: hanger stirrups at the step (deep side)
            for i in range(stp['n_hang']):
                yv = ys_ + sg * (0.05 + 0.05 * i)
                if clip(yv - 1e-6, yv + 1e-6): s.line(T(yv, 0.05 + c), T(yv, 0.85 - c), 'MED')
        # bar marks (numbers = legend)
        u_m = lambda y: T(y, 0)[0]
        mark(T(y0 - 0.20, zth), (u_m(y0 - 0.20), Y0 + 0.97 * k), 1)
        mark(T(y0 + 0.25, ztl), (u_m(y0 + 0.25), Y0 + 0.97 * k), 2)
        mark(T(y1 - 0.30, zb), (u_m(y1 - 0.30) - 4.0, Y0 - 0.02 * k + 1.0), 3)
        mark(T(y1 - 0.15, zb + 0.025), (u_m(y1 - 0.15) + 4.0, Y0 - 0.02 * k + 1.0), 4)
        mark(T(y0 - 0.40, stp['mid_hi']), (u_m(y0 - 0.40), Y0 + 0.97 * k), 5)
        yst = y1 - 0.05 - 0.20; mark(T(yst, (0.05 + zA) / 2 + 0.03), (u_m(yst) - 4.0, Y0 + 0.97 * k), 6)
        mark(T(y1 + 0.05, 0.70), (u_m(y1 + 0.10) + 6.0, Y0 + 0.97 * k), 7)
        # levels, pedestals, caption, dims
        q = T(fS - shS, 0.85); s.text(q[0] - 1.0, q[1], '+0.85', 2.0, ha='r', va='m', kind='level')
        q = T(fS - shS, 0.05); s.text(q[0] - 1.0, q[1], '+0.05', 2.0, ha='r', va='m', kind='level')
        q = T(y0 + 0.20, zA); s.text(q[0] + 1.0, q[1] + 0.6, f"{zA:+.3f}", 2.0, ha='l', va='b', kind='level', mask=True)
        for d_, f_, sg, pw_ in ((S_, fS, -1, shS), (N_, fN, 1, shN)):
            yl_ = (d_['hook']['web_y'] + sg * 0.07) if d_.get('hook') else f_ + sg * pw_ / 2                  # R19-S1: label beyond the web
            q = T(yl_, 0.40); s.text(q[0], q[1], f"ตอม่อ {d_['ped']}" + (f" / เอว {d_['hook']['col']}" if d_.get('hook') else ''), 2.0, ha='c', va='m', rot=90, kind='note', mask=True)
        q = T(fS - shS, 0.85); s.text(q[0], Y0 + 0.97 * k + 3.0, f"{st['id']} GB2 A {ga['ends'][0]}-{ga['ends'][1]}: ลดระดับเฉพาะกว้างบันได {y1 - y0:.2f} (ตอม่อ-ตอม่อ {fN - fS:.2f})", 2.0, va='b', bold=True, kind='note')
        zd = -0.10; ch = f'gst{idx}'
        s.dim(T(fS, zd), T(y0, zd), -2.5, value=S_['dist'], chain=ch, h=2.0)
        s.dim(T(y0, zd), T(y1, zd), -2.5, value=round(y1 - y0, 2), chain=ch, h=2.0)
        s.dim(T(y1, zd), T(fN, zd), -2.5, value=N_['dist'], chain=ch, h=2.0)
        for sd, f_ in (('S', fS), ('N', fN)):                                                               # hook position: face -> hook (25 clear of the web)
            h_ = HK[sd]
            if h_: s.dim(T(f_, zd), T(h_['y_hook'], zd), -2.5, value=round(h_['avail'] / 1000, 2), chain=ch, h=2.0)
    if not stp0: return
    lx = 170.0; ly = 68.0
    hg = [(st_['id'], dict(sd_['hog'], ped=sd_['ped'])) for st_ in SF for sd_ in st_['gb2a']['step']['steps'] if sd_['dist'] <= 1.0]
    hks = [sd_['hook'] for st_ in SF for sd_ in st_['gb2a']['step']['steps'] if sd_.get('hook')]
    hkd = [h_['grid'].split('/')[1] + '/A' for h_ in hks if h_.get('tail_bot') == 'down']
    s.view_title(lx - 2.0, 74.5, 'GB2-ST ขั้นหลังคานที่ขอบบันได (ตัดตามยาว)', '1:25', num='5', h=2.6)
    items = [f"1. 2-DB16 บนช่วงปกติ (+{stp0['z_top_hi']:.2f}) งอฉากลง 12db = {stp0['hook12']:.2f} ที่ขั้น",
             f"2. 2-DB16 บนช่วงต่ำ (+{stp0['z_top_lo']:.2f}) เลยขั้น ld {stp0['ld']:.2f} / ไม่ถึง: งอในตอม่อ",
             f"3. 2-DB16 ล่าง +0.11 ไม่ผ่านตอม่อ งอฉากหน้าเอวเสา (ข้อ 8)",
             '4. DB16 ล่างเส้นที่ 3 = กว้างบันได + 0.80 สองข้าง / งอในตอม่อ',
             f"5. 2-DB12 กลาง +{stp0['mid_hi']:.2f} หยุดที่ขั้น / ต่ำ +{stp0['mid_lo']:.2f} ทาบเลย 0.60",
             f"6. ปลอก RB9@0.20 ช่วงปกติ {stp0['stir_deep'][0]}x{stp0['stir_deep'][1]} / ช่วงต่ำ {stp0['stir_low'][0]}x{stp0['stir_low'][1]}",
             f"7. ปลอกแขวน {stp0['n_hang']}-RB9 @0.05 ข้างขั้น ฝั่งลึก (Vu {max(st_['gb2a']['step']['Vu'] for st_ in SF):.0f} ≤ {stp0['phiVh']:.0f} kN)",
             f"8. {' '.join(sorted(h_['grid'].split('/')[1] + '/A' for h_ in hks))}: 1-5 งอฉาก 90° ห่างเอว 25 (≥ {min(h_['avail'] for h_ in hks)} ≥ ldh {max(h_['ldh12'] for h_ in hks)}) / {' '.join(sorted(hkd))} หาง 3 4 ลง (S-103 รูป 3)",
             f"9. M ลบที่ขั้น " + ' / '.join(f"{i_} {sd_['ped']} {sd_['Mu']:.0f}" for i_, sd_ in hg) + f" ≤ กำลัง {hg[0][1]['phiMn']:.0f} kNm (2-DB16 ต่ำ d {hg[0][1]['d']:.2f})",
             'เส้นประ = ขั้นบันได (S-105 รูป 2) / เส้นหนาในตอม่อ = เอวเสา']
    for it in items: ly = s.para(lx, ly, it, 76, 2.0, 2.05, kind='note') - 0.25
    s.tag('gbeam', 'GB2-ST')

def s501(P):
    s = Sheet('S-501', 'โครงสร้างบันไดวน SP1 SP2 และราวบันไดหน้า', 'S', '1:50')
    sec = SEC(P)
    rows = [[g, sec[g]['sec'], f"{sec[g]['ur']:.3f}", sec[g]['note'][:110].replace('(SHS, top', '(RHS, top')] for g in ('SP_COL', 'SP_ARM', 'SP_TIE', 'SP_LND', 'MISC_HB', 'MISC_HR', 'MISC_HP', 'MISC_HI') if g in sec]
    yy = s.table(26, 270, [('กลุ่ม', 26, 'l'), ('หน้าตัด', 34, 'l'), ('UR', 14, 'c'), ('หมายเหตุ', 230, 'l')], rows, h=2.0, wrap=True)
    for g in ('SP_COL', 'SP_ARM', 'SP_TIE', 'SP_LND', 'MISC_HB', 'MISC_HR', 'MISC_HP', 'MISC_HI'): s.tag('member', g)
    x0, y0, k = 62, 136, 10.0                                                                     # R16: SP1 elevation 1:100 (room for detail 5 GB2-ST)
    s.view_title(40, yy - 10, 'รูปด้านบันไดวนทั่วไป (SP1)', '1:100', num='1')
    st = [x for x in P['stairs'] if x['id'] == 'SP1'][0]
    z0, z1 = P['levels'][st['from']]['z'], P['levels'][st['to']]['z']
    s.rect(x0 - 1.65, y0, 3.3, (z1 - z0) * k, 'THICK')
    n = st['treads']; r = st['r'] * k
    for i in range(n):
        zz = y0 + (i + 1) * (z1 - z0) / n * k; a = math.radians(st['sweep'] * i / n); dx = r * math.cos(a)
        s.line((x0, zz), (x0 + dx, zz), 'MED')
    s.line((x0 - 30, y0), (x0 - 2.5, y0), 'THICK'); s.line((x0 + 2.5, y0), (x0 + 30, y0), 'THICK')     # slab FFL +1.00, isolated around the pedestal
    hp = 1.19 * k; s.rect(x0 - 2.5, y0 - 0.06 * k - hp, 5, hp, 'MED')                                 # pedestal 0.50 x 0.50 to +0.94, grout 50 + plate
    s.rect(x0 - 4.5, y0 - 0.06 * k - hp - 0.5 * k, 9, 0.5 * k, 'MED')                                  # pad P1 top -0.25
    xl = x0 + 32
    leader(s, (x0 + 0.8, y0 + 22), (xl, y0 + 26), f"แกนกลาง {sec['SP_COL']['sec']} เชื่อมแผ่นฐานยึดหมุน")
    ia = max(range(2, n // 2), key=lambda i: r * math.cos(math.radians(st['sweep'] * i / n)))
    za = y0 + (ia + 1) * (z1 - z0) / n * k; xa = x0 + 0.6 * r * math.cos(math.radians(st['sweep'] * ia / n))
    leader(s, (xa, za), (xl, y0 + 14), f"แขนลูกนอน {sec['SP_ARM']['sec']} เชื่อมรอบแกน FW3 (Mu 3.9 kNm UR 0.63 ที่ผนัง 2.3 มม.)")
    leader(s, (x0 + 2.5, y0 - 6), (xl, y0 - 4), 'ตอม่อ 0.50 x 0.50 ถึง +0.94 + grout 50 แผ่นฐาน BPP-041 +1.00 แยกรอยต่อรอบตอม่อ')
    leader(s, (x0 + 4.5, y0 - 0.06 * k - hp - 2.5), (xl, y0 - 0.06 * k - hp - 3.5), 'ฐานแผ่น P1 0.90 x 0.90 x 0.50 ม. หลังฐาน -0.25 (S-102)')
    leader(s, (x0, y0 + (z1 - z0) * k), (xl, y0 + (z1 - z0) * k + 4), f"หัวเสา SP1 ค้ำ SP_TIE {sec['SP_TIE']['sec']} ไปยังโครงลาน")
    s.dim((x0 - 8, y0), (x0 - 8, y0 + (z1 - z0) * k), 0.0, value=z1 - z0, chain='sph')
    s.ref('S-102'); s.ref('A-501')
    front_guard_details(s, P)
    gb2st_steps(s, P)
    s.para(200, yy - 14, 'หมายเหตุ: ลูกนอนแผ่นเหล็กลาย 4.5 มม. เชื่อมบนแขน RHS / ลูกกรงตั้งบนปลายแขนทุกขั้น (MISC_HB) ราวบน CHS48.6 ดัดตามเกลียว / รูปแบบ geometry ดู A-501 / SP2 (ชั้นล่าง → ชั้นลอย +4.20) ใช้รายละเอียดเดียวกัน รัศมี 1.90 ม. 16 ลูกตั้ง กวาด 180° แขนยาว 1.80 ม. = กรณีวิกฤตของ SP_ARM หัวเสา SP2 (+3.96) เป็น cap plate รับคานสะพานชั้นลอยด้านใต้ ไม่มี SP_TIE', 140, 2.0, kind='note')
    return s

# ------------------------------------------------------------------ connections
CDISP = {'SP': 'CS'}   # splice tag shown as CS (SP1/SP2 are the spiral stairs)
CTYPE = {'BPF': 'ฐานเสายึดแน่น', 'BPP': 'ฐานเสายึดหมุน', 'KN': 'รอยต่อ haunch เสา-จันทัน', 'AP': 'รอยต่อยอดจั่ว (apex)', 'EP': 'end plate คาน-เสา', 'FP': 'fin plate คานรอง',
         'CP': 'cap plate หัวเสา', 'SB': 'seat bracket', 'XC': 'แผ่นจุดตัดค้ำยัน', 'SE': 'end plate ท่อค้ำ', 'GU': 'gusset ค้ำยัน', 'CL': 'cleat แป / girt', 'WT': 'หัว wind post รูยาว',
         'SP': 'ต่อตัวเสา/คาน CJP โรงงาน', 'GP': 'แผ่นฐานเสาสั้น'}

def s601(P):
    s = Sheet('S-601', 'ตารางจุดต่อโครงเหล็ก', 'S', '-')
    C = P['conn']['connections']; by = collections.defaultdict(list)
    for c in C: by[c['type']].append(c)
    cid = {c['id'] for c in C}
    xb = [dict(id=b['id'], type=b['id'][:3], at=b['at'], ur=b['ur'], spec=dict(plate=b['plate'], anchors=b['anchors']), checks=[], note=b['note']) for b in P['S']['bases'] if b['id'] not in cid]
    for b in xb: by[b['type']].append(b)                     # bases added outside the model connections (BPP-C5 of post CM_C5)
    rows = []
    PT = collections.defaultdict(list); BT = collections.defaultdict(list)
    for pt in P['conn']['parts']: PT[pt['conn']].append(pt)
    for b in P['conn']['bolts']: BT[b['conn']].append(b)
    def kit(c):
        ps = collections.Counter(f"PL{pt['t'] * 1000:.0f}x{pt['L'] * 1000:.0f}x{pt['W'] * 1000:.0f}" for pt in PT[c['id']] if pt.get('t'))
        bs = collections.Counter(f"M{b['d'] * 1000:.0f}" for b in BT[c['id']])
        return ' '.join(f'{n}x{k}' if n > 1 else k for k, n in ps.items()) + ((' / ' + ' '.join(f'{n}-{k}' for k, n in bs.items())) if bs else '')
    for t, cs in sorted(by.items(), key=lambda kv: -max(c.get('ur', 0) for c in kv[1])):
        w = max(cs, key=lambda c: c.get('ur', 0))
        spec = w.get('spec', {}); sp = ' / '.join(f'{v}' for v in spec.values() if str(v).strip() not in ('', '-', 'None')) if spec else (w['checks'][-1][2] if w['checks'] else w['note'])
        k = kit(w); sp = clean_num(sp) + (f' / ชิ้นส่วน {k}' if k else '')
        sp = sp.replace('30-50 mm', '50 mm').replace('30-50 มม.', '50 มม.')
        sp = sp.replace('plate washer PL12x80x80', 'plate washer PL12x80x80 ที่ปลายฝัง ไม่งอ') if t == 'BPF' else (sp.replace(' SS400,', ' SS400 งอปลาย 4d,', 1) if t == 'BPP' else sp)     # R23-S1
        rows.append([CDISP.get(t, t), CTYPE.get(t, t), f'{len(cs)}', f"{w['ur']:.2f}" if w.get('ur') else 'ตามแบบ', w['id'], sp])
    for c in P['S']['f4'].get('conn', []):
        rows.append([c['id'], c['what'], str(c.get('n', '-')), f"{c['ur']:.2f}", c.get('at', 'F4/ราว'), f"{c['spec']} (แรง {c['Vu']:.{c.get('dp', 0)}f} / กำลังออกแบบ {c['phiRn']:.{c.get('dp', 0)}f} kN) ไม่อยู่ในโมเดล คำนวณใน S_calc"])
    s.notes['schedule'] = {'conn': [CDISP.get(k, k) for k in by]}
    yy = s.table(26, 272, [('รหัส', 12, 'c'), ('ชนิด', 46, 'l'), ('จำนวน', 14, 'c'), ('UR สูงสุด', 16, 'c'), ('จุดวิกฤต', 20, 'c'), ('ข้อกำหนดของจุดวิกฤต (ทุกจุดรายตัว: แบบขยายจุดต่อ S-2000 ActiveSpace_Steel_ShopDrawings_A3 ออกพร้อมชุดนี้)', 210, 'l')], rows, h=2.0, wrap=True)
    notes(s, 26, yy - 8, ['หมายเหตุ', '1. แบบขยายจุดต่อรายจุด (haunch สัน ฐานเสา splice cleat ทุกตำแหน่ง ขนาดแผ่น สลัก รอยเชื่อม ระดับ) อยู่ในชุดแบบขยาย S-2000 ActiveSpace_Steel_ShopDrawings_A3 ออกพร้อมชุดนี้ / UR "ตามแบบ" = จุดต่อกำหนดตามรายละเอียดมาตรฐาน ไม่มีแรงออกแบบ',
        '2. F10T ขันตึงเต็มแรงแบบ turn-of-nut ตรวจ 10 % ของจำนวน / 8.8 ขันแน่น snug', '3. รอยเชื่อม fillet ตรวจด้วยสายตา 100 % / CJP ตรวจ UT 100 %',
        '4. ตำแหน่งจุดต่อแต่ละรหัสดูผังโครงหลังคา S-201 โครงข้อแข็ง S-301 ถึง S-303 และโครงชั้นลอย S-401', (lambda add: f"5. จำนวน BPP {len(by['BPP'])} จุด = connections.json {len(by['BPP']) - len(add)} จุด + ฐานเสาส่วนขยาย F4 ที่เพิ่มจากโมเดล {len(add)} จุด ({' '.join(add)}: CM_C4 2 ต้น + CM_C5 บนฐาน F3 B/5 ในตอม่อ PED-B5) ตรงกับ S-104 / S-105")(
            sorted([c['id'] for c in by['BPP'] if str(c['id']).startswith(('BPP-C4', 'BPP-C5'))])),
        '6. จุดต่อ F4C: คานวางบนแผ่นหัวเสา (F4C-1 F4C-2 F4C-4) รับแรงดิ่งด้วยการแบกของปีกล่าง + แผ่นค้ำเอว สลักปีกล่างไม่รับแรงเฉือนแนวดิ่ง / F4C-3 แรงเฉือนแนวดิ่งผ่านสลัก 2-M16 ของ fin plate / หนึ่งจุดต่อหนึ่งรหัส',
        '7. ฐานเสา (R23): BPF สลักทุกตัว (M24 M36) ไม่งอ ปลายฝังแผ่นยึด PL12x80x80 + น็อต / shear lug ในช่องเว้นหลังฐานราก ลึก ≥ 110 เท grout พร้อมแผ่นฐาน / BPP สลัก M20 M24 งอปลาย 4d / ฝั่งคอนกรีต (ถอน breakout anchor reinforcement ที่ f\'c 24) ดู S-104'], w=300)
    for r in ('S-201', 'S-301', 'S-401'): s.ref(r)
    return s

# ------------------------------------------------------------------ member schedule
import re as _re
def clean_num(t): return _re.sub(r'\d+\.\d{5,}', lambda m: f'{float(m.group()):.3f}'.rstrip('0').rstrip('.'), str(t))

def member_rows(P):
    cnt = collections.Counter(); L = collections.Counter()
    for m in P['members']:
        if m['sec'].startswith('PL'): continue
        cnt[m['grp']] += 1; L[m['grp']] += m['L']
    rows = []
    sec = SEC(P)
    urp = {it['id'][:-3]: it['ur'] for it in P['S']['f4']['items'] if it['id'].endswith('+GR')}
    c39 = [it for it in P['S']['f4']['items'] if it['id'] == 'C039+']
    if c39: urp['CM_CS'] = c39[0]['ur']
    R10 = {i['id']: i for i in P['S'].get('r10', {}).get('items', [])}; XN = {}
    if 'PUR' in R10 and 'L_lap' in R10['PUR']:                             # R11-S08: purlin length incl. laps + lap bolts; second SAG row in bay 4-5
        pu = R10['PUR']; L['PUR'] += pu['L_lap']
        XN['PUR'] = f"[ยาวรวม = ศก.จันทัน {pu['L_cc']:.1f} + ทาบ {pu['n_lap']} จุด x 2 x {pu['lap']:.2f} = {pu['L_lap']:.1f} ม. / สลักทาบ {pu['n_bolt_lap']} ตัว M12 8.8 / Se ≥ {pu['Se']:.1f} ซม.3] "
    sg = P['S'].get('r10', {}).get('sag')
    if sg:
        L['SAG'] += sg['L_add']; cnt['SAG'] += sg['n_add']
        XN['SAG'] = f"[ช่วง 4-5: 2 แถว y 91.45 / 94.45 แทนแถวกลาง (+1 แถว {sg['L_add']:.2f} ม. รวมในยาวรวม)] "
    for g in [sec[x['group']] for x in built_groups(P)]:
        if g['group'] == 'CM_N': continue   # replaced by CM_N4 (F4)
        u_ = max(g['ur'], urp.get(g['group'], 0)); nt = XN.get(g['group'], '') + clean_num(g['note']) + ((f" / C039 รับส่วนขยาย F4: Nu {c39[0]['Nu']:.0f} kN (C039+ S-401)" if g['group'] == 'CM_CS' else f" / รวมน้ำหนักราว GR1-5 ({g['group']}+GR S-401)") if g['group'] in urp else '')
        rows.append([g['group'], g['sec'], f"{cnt[g['group']]}", f"{L[g['group']]:.1f}", f"{u_:.3f}", nt])
    for it in P['S']['f4']['items']:
        if it.get('n'): rows.append([it['id'], it['sec'], f"{it['n']}", f"{it['n'] * it.get('length', 0):.2f}", f"{it['ur']:.3f}", it['what']])
    for it in P['S'].get('r10', {}).get('items', []):                      # R10 members not in the model (calc S_calc section 4)
        if it.get('n') and it.get('length'): rows.append([it['id'], it['sec'], f"{it['n']}", f"{it['n'] * it['length']:.2f}", f"{it['ur']:.3f}", it['what']])
    return rows

def schedule_sheet(P, no, part, nparts=2):
    s = Sheet(no, f'ตารางชิ้นส่วนโครงเหล็ก ({part}/{nparts})', 'S', '-')
    rows = member_rows(P); n = math.ceil(len(rows) / nparts); chunk = rows[(part - 1) * n: part * n]
    s.table(26, 272, [('กลุ่ม', 30, 'l'), ('หน้าตัด', 34, 'l'), ('จำนวน', 14, 'c'), ('ยาวรวม ม.', 18, 'c'), ('UR', 14, 'c'), ('หมายเหตุการออกแบบ', 206, 'l')], chunk, h=2.0, wrap=True)
    if part == 1:
        s.notes['schedule'] = {'member': [r[0] for r in rows]}
    s.para(26, 16, 'UR = อัตราส่วนแรงต่อกำลัง (ต้องไม่เกิน 1.00 เป้าหมาย 0.85-0.95) ตามรายการคำนวณโครงสร้าง (เล่มแยก ประกอบการขออนุญาต) / กลุ่ม ST_STR ST_LB ST_POST ไม่ใช้ในแบบ eco (ไม่มีบันไดหน้าชั้น 2)', 300, 2.0, kind='note')
    return s

def s701(P): return schedule_sheet(P, 'S-701', 1)
def s702(P): return schedule_sheet(P, 'S-702', 2)

def ew_section(s, P, kind, X0, Y0, k, lx, ly0, dy=4.6, title_y=None, num='1'):
    """R15-S2: section through the front edge (looking north): EW stem on the heel cast with GB2 A, fill, S3 / planter soil, GR1-W plate (court).
    X0, Y0 = paper position of (x0 window, z 0). Labels in a column at lx from ly0 down. Values from S_calc court_edge."""
    E = P['S']['fdn']['court_edge']; r = E['res'][kind]; hl = E['heel']; ts = r['ts']; xo = E['x']; xAo = E['gb2_face']; xAi = round(xAo + 0.25, 3)
    zs, zh, zt, zy = hl['z'][0], hl['z'][1], E['top'], E['yard']; x0w = xo - 0.30; x1w = xAi + 0.10
    T = lambda x, z: (X0 + (x - x0w) * k, Y0 + z * k)
    s.line(T(x0w, zy), T(xo, zy), 'MED')                                                   # yard
    s.rect(*T(xo, zs - hl['lean']), (xAo - xo) * k, hl['lean'] * k, 'XTHIN')               # lean concrete
    pts = [T(xo, zs), T(xAo, zs), T(xAo, zh), T(xo + ts, zh), T(xo + ts, zt), T(xo, zt)]
    s.fill(pts, 0.85); s.pline(pts, 'THICK', True)
    g = [T(xAo, zs), T(xAi, zs), T(xAi, 0.85), T(xAo, 0.85)]; s.fill(g, 0.85); s.pline(g, 'THICK', True)   # GB2 A
    s.line(T(xAi, zs - 0.03), T(xAi, 0.88), 'XTHIN')
    zf = r['fill']
    if kind == 'court':
        sl = [T(xo + ts + 0.012, 0.85), T(x1w, 0.85), T(x1w, zt), T(xo + ts + 0.012, zt)]; s.fill(sl, 0.75); s.pline(sl, 'MED', True)
        s.line(T(xo + ts + 0.006, 0.85), T(xo + ts + 0.006, zt), 'THICK')                   # isolation joint
    else:
        s.line(T(xo + ts, zf), T(x1w, zf), 'THIN')                                          # planter soil surface
        s.circle(T(xo + ts / 2, 0.35), 0.025 * k, 'THIN')                                   # weep sleeve Ø 50 (seen in section)
    for x_ in (xo + ts + 0.03 + i * 0.06 for i in range(int((xAo - xo - ts - 0.04) / 0.06))):  # fill hatch (sparse dots)
        for z_ in (zh + 0.15, zh + 0.35):
            if z_ < min(zf, 0.85) - 0.04: s.circle(T(x_, z_), 0.15, 'XTHIN')
    # rebar
    c = 0.045
    if kind == 'court':
        for xb in (xo + c, xo + ts - c): s.pline([T(xb + (0.10 if xb > xo + ts / 2 else 0.10), zs + c), T(xb, zs + c), T(xb, zt - c)], 'MED')
    else:
        s.pline([T(xo + ts / 2 + 0.12, zs + c), T(xo + ts / 2, zs + c), T(xo + ts / 2, zt - c)], 'MED')
    xh = xAi - 0.06
    s.pline([T(xo + c, zh - c), T(xh, zh - c), T(xh, zh - c - 0.12)], 'MED')                 # heel top bar hooked into GB2 A
    s.pline([T(xo + c, zs + c + 0.012), T(xh, zs + c + 0.012), T(xh, zs + c + 0.13)], 'MED')  # heel bottom bar hooked into GB2 A
    for zz in (zs + c + 0.03, zh - c - 0.012): s.circle(T(xo + 0.05 + 0.005, zz), 0.016 * k / 2 + 0.2, 'MED', fillc='#000')  # 2-DB16 chord
    for xx in (xAo + 0.05, xAi - 0.05):
        for zz in (zs + 0.05, 0.85 - 0.05): s.circle(T(xx, zz), 0.4, 'MED', fillc='#000')
    gr = E['gr1w_anchor']
    if kind == 'court':
        xc = xo + ts / 2; s.rect(*T(xc - 0.075, zt), 0.15 * k, 0.008 * k, 'MED')
        for xx in (xc - 0.05, xc + 0.05): s.line(T(xx, zt + 0.02), T(xx, zt - 0.08), 'MED')
        ztop = zt + 0.25; s.rect(*T(xc - 0.025, zt + 0.008), 0.05 * k, (ztop - zt - 0.008) * k, 'MED')
        for dz in (0.0, 0.012): s.line(T(xc - 0.06, ztop + dz), T(xc + 0.06, ztop + dz + 0.01), 'XTHIN')
    for z_, txt in ((zt, f'{zt:+.2f}'), (0.85, '+0.85'), (zh, f'{zh:+.2f}'), (zs, f'{zs:+.2f}')):
        q = T(x1w, z_); s.line(q, (q[0] + 2.0, q[1]), 'XTHIN'); s.text(q[0] + 2.4, q[1], txt, 2.0, va='m', kind='level', mask=True)
    q = T(x0w, zy); s.text(q[0], q[1] + 0.8, f'ลาน {zy:+.2f}', 2.0, va='b', kind='level', mask=True)
    s.dim(T(xo, zs - 0.10), T(xAo, zs - 0.10), -2.0, value=round(xAo - xo, 3), chain=f'ew{num}a', h=2.0)
    s.dim(T(xAo, zs - 0.10), T(xAi, zs - 0.10), -2.0, value=0.25, chain=f'ew{num}a', h=2.0)
    s.dim(T(xo, zs - 0.10), T(xo + ts, zs - 0.10), -6.5, value=ts, chain=f'ew{num}b', h=2.0)
    s.dim(T(x0w + 0.04, zy), T(x0w + 0.04, zt), -2.0, value=round(zt - zy, 2), chain=f'ew{num}c', h=2.0)
    L = []
    if kind == 'court':
        L += [(T(xo + ts / 2, zt + 0.18), f"GR1-W SHS50x50x3.2 @ ≤ 1.20 บน {gr['plate']}"),
              (T(xo + ts / 2 - 0.05, zt - 0.05), f"4-M10 (4.6) ฝังหล่อ hef 80 ห่าง 100 ขอบ {gr['edge']:.0f}"),
              (T(xo + ts - c, 0.70), 'EW-C 200 ตั้ง DB12@0.20 ด้านดิน / DB10@0.20 นอก'),
              (T(xo + ts + 0.20, 0.95), 'S3 + รอยต่อแยก 12 + ซีล PU ที่ผิวผนัง')]
    else:
        L += [(T(xo + ts / 2, 0.70), 'EW-P 100 DB10@0.20 สองทาง ชั้นเดียวกลาง'), (T(xo + ts / 2, 0.35), 'รูระบาย PVC Ø 50 @ 1.50 ที่ +0.35')]
    L += [(T(xo + 0.25, zh - c), f"ส้น DB12@0.20 บน-ล่าง งอเข้า GB2 A 12db"),
          (T(xo + 0.055, zs + c + 0.03), "2-DB16 ขอบนอก ต่อเนื่อง ทาบ 0.80"),
          (T((xAo + xAi) / 2, 0.55), 'GB2 A 0.25 x 0.80 เทพร้อมส้น'),
          (T((xo + xAo) / 2, zs - 0.025), 'คอนกรีตหยาบ 50 บนดินเดิมบดอัด')]
    yy = ly0
    for p_, t_ in L: leader(s, p_, (lx, yy), t_); yy -= dy
    return yy

def ew_schedule(s, P, x, y):
    E = P['S']['fdn']['court_edge']; PK = P['S']['fdn']['planter_kerb']; r = E['res']; hl = E['heel']; gr = E['gr1w_anchor']; R_ = PK['returns']
    segc = [g for g in E['segs'] if g['kind'] == 'court']; segp = [g for g in E['segs'] if g['kind'] == 'planter']
    ch = {k_: u for k_, u in E['checks']}
    urc = max(1.5 / r['court']['fs_o'], r['court']['q'] / 100, r['court']['Mst'] / r['court']['phiMs']); urp = max(1.5 / r['planter']['fs_o'], r['planter']['q'] / 100, r['planter']['Mst'] / r['planter']['phiMs'])
    urh = max(E['chord']['Mu'] / E['chord']['phiMn'], max(1.5 / c_['fs'] for c_ in E['peds']))
    rows = [['EW-C', 'x {:.2f}..{:.2f} y '.format(E['x'], E['x_in']['court']) + ' / '.join(f"{g['y'][0]:.2f}-{g['y'][1]:.2f}" for g in segc), f"0.20 สูง {hl['z'][1]:+.2f}..{E['top']:+.2f}", 'DB12@0.20 ใน / DB10@0.20 นอก', f"{urc:.2f}"],
            ['EW-P', 'x {:.2f}..{:.2f} ตามกระบะ PL1 (S-101)'.format(E['x'], E['x_in']['planter']), f"0.10 สูง {hl['z'][1]:+.2f}..{E['top']:+.2f}", 'DB10@0.20 สองทาง ชั้นเดียว', f"{urp:.2f}"],
            ['ส้น EW', f"x {hl['x'][0]:.2f}..{hl['x'][1]:.3f} y {hl['y'][0]:.2f}-{hl['y'][1]:.2f}", f"{hl['B']:.3f} x {hl['t']:.2f} ท้อง {hl['z'][0]:+.2f}", 'DB12@0.20 + 2-DB16', f"{urh:.2f}"],
            ['PK-R', f"x {PK['rp1'][0]['x'][0]:.2f}..{PK['rp1'][0]['x'][1]:.3f} y {PK['rp1'][0]['y'][0]:.2f}-{PK['rp1'][0]['y'][1]:.2f}", f"GB2 A ขยาย {PK['rp1'][0]['widen'] * 1000:.0f} + ขอบ 0.10", '3-DB12 + U DB10@0.20', f"{PK['rp1'][0]['ur']:.2f}"],
            ['ปลาย PL1', f"ปลาย/ข้างกระบะ {len(R_['y'])} แนว (S-101)", f"0.10 ช่วง ≤ {R_['L']:.2f} ฐาน 0.30", 'DB10@0.20 สองทาง ชั้นเดียว', f"{R_['ur']:.2f}"],
            ['GR1-W', 'บน EW-C / EW-E เสา @ ≤ 1.20', f"{gr['plate']} + 4-M10 hef 80", 'SHS50x50x3.2 เชื่อมรอบ', f"{gr['ur']:.2f}"]]
    SF = P['S']['fdn']['stairs_front']; WE = P['S']['fdn']['walk_ends']; st0 = SF[0]; ft = st0['footing']; hr = st0['handrail_anchor']
    swn = [sd for st in SF for sd in st['sides'] if sd['id'] == 'SW-N']
    rows += [[' '.join(st['id'] for st in SF), 'y ' + ' / '.join(f"{st['box'][1]:.2f}-{st['box'][3]:.2f}" for st in SF),
              f"{st0['risers']} x {st0['riser'] * 1000:.0f} / {st0['tread'] * 1000:.0f} ท้อง {st0['waist_t'] * 1000:.0f}", 'DB10@0.20 2 ทาง + จมูก DB10', f"{max(u for st in SF for k, u in st['checks'] if not k.startswith(('GB2 A', 'handrail', 'GR-ST', 'GR1-W'))):.2f}"],   # R18-S1: stair slab / ST-T / sides only (R19-S2: GR1-W guard has its own row)
             ['ST-T', f"x {ft['x'][0]:.2f}..{ft['x'][1]:.3f} ชิด GB2 A", f"{ft['b']:.3f} x {ft['h']:.2f} ท้อง {ft['z'][0]:+.2f}", ft['bars'], f"{ft['q'] / 100:.2f}"],
             ['GB2-ST', f"GB2 A หลัง {st0['gb2a']['top']:+.2f} (S-501 รูป 5)", f"0.25 x {st0['gb2a']['h']:.2f}", '2+3-DB16 + 2-DB12', f"{max(u for st in SF for k, u in st['checks'] if k.startswith('GB2 A')):.3f}"]]
    if swn: w_ = swn[0]; rows.append(['SW-N', f"y {w_['y_wall'][0]:.2f}-{w_['y_wall'][1]:.2f} x {w_['x'][0]:.2f}..{w_['x'][1]:.3f}", f"0.15 หลัง +1.00 ฐาน 0.30x0.20", 'DB12 นอน + DB10 ตั้ง @0.20 2 ด้าน', f"{w_['ur']:.2f}"])
    gs_ = [st['barrier'] for st in SF if st.get('barrier')] + [st['guard_n'] for st in SF if st.get('guard_n')]
    rows += [['ราวบันได', 'เสา ' + ' / '.join(f"{st['id']} {st['handrail_anchor']['n']}" for st in SF) + ' ต้น (S-501)', "Ø 60.5x3.0 / 3.9 + PL10x150", '4-M10 A4-70 hef 80 / 100',
              f"{max([st['handrail_anchor']['ur'] for st in SF] + [g_['ur'] for g_ in gs_]):.2f}"]]
    for e in WE:                                                            # R16-S4: one row each - EW-E1 = GB2 face formed out only (existing bars), EW-E8 = widened with its own bars
        ext_ = e['widen'] < 0.10
        rows.append([e['id'], f"y {e['y']:.2f} x {e['x'][0]:.3f}..{e['x'][1]:.3f}", (f"ผิว GB2 หล่อออก {e['widen'] * 1000:.0f}" if ext_ else f"GB2 ขยาย {e['widen'] * 1000:.0f}") + ' + ขอบ 0.20',
                     ('เหล็ก GB2 เดิมเท่านั้น / ขอบ 2-DB12' if ext_ else '3-DB12+U DB10@0.20 ขอบ 2-DB12'), f"{e['ur']:.2f}"])
    s.text(x, y + 4, 'ตารางผนังกันดินขอบหน้า บันไดหน้า ปลายทางเดิน (S_calc court_edge / planter_kerb / stairs_front / walk_ends)', 2.4, bold=True, kind='title')
    s.notes['schedule'] = dict(edge=['EW-C', 'EW-P', 'PK-R', 'ST-T'] + (['SW-N'] if swn else []) + [e['id'] for e in WE], fstair=[st['id'] for st in SF])
    return s.table(x, y, [('รหัส', 17, 'c'), ('ตำแหน่ง (ม.)', 46, 'l'), ('ขนาด', 40, 'l'), ('เหล็กหลัก', 47, 'l'), ('UR', 8, 'c')], rows, h=2.0, rh=4.6, wrap=True)

def stair_section(s, P, st, X0, Y0, k, lx, ly0, dy=4.4):
    """R15 follow-up: section through the front stair (looking north) at the middle of the flight. X0, Y0 = paper of (x -5.80, z 0)."""
    xw0 = -5.80; T = lambda x, z: (X0 + (x - xw0) * k, Y0 + z * k)
    zy = st['landing'][2]; ft = st['footing']; ga = st['gb2a']; tp = st['top']; tr = sorted(st['treads'], key=lambda t_: t_['x'][0])
    xr = sorted(st['riser_x']); x1 = st['box'][2]; R = st['riser']; xAo = ga['riser_face']; xAi = round(xAo + 0.25, 3)
    xg0, xg1 = tp['x']; zt = tp['z']; zf = zt + R
    # yard apron + joint at the bottom riser
    s.line(T(xw0, zy), T(xr[0] - 0.012, zy), 'MED'); s.line(T(xw0, zy - 0.10), T(xr[0] - 0.012, zy - 0.10), 'XTHIN')
    s.line(T(xr[0] - 0.006, zy - 0.10), T(xr[0] - 0.006, zy), 'THICK')
    # ST-T, GB2-ST, GB2 x -4.00 (+ lean 50)
    for (xa, xb, za, zb) in ((ft['x'][0], ft['x'][1], ft['z'][0], ft['z'][1]), (xAo, xAi, 0.05, ga['top']), (xg0, xg1, 0.05, zt)):
        g = [T(xa, za), T(xb, za), T(xb, zb), T(xa, zb)]; s.fill(g, 0.85); s.pline(g, 'THICK', True)
        s.rect(*T(xa, za - 0.05), (xb - xa) * k, 0.05 * k, 'XTHIN')
    # stepped slab (R16: 6 risers): steps cast on ST-T and on GB2-ST (riser over the beam stands on it), waist from GB2-ST to GB2 x -4.00, soffit parallel
    # to the pitch line (waist measured square); ST-T itself forms the bottom riser + tread
    sl = lambda x: zy + R / st['tread'] * (x - xr[0]) - st['waist_v']
    zT1 = ft['z'][1]; pts = [T(tr[1]['x'][0], zT1)]
    for t_ in tr[1:]:
        pts += [T(t_['x'][0], t_['z']), T(min(t_['x'][1], xg0), t_['z'])]
        if t_['x'][1] < xg0 - 1e-6: pts.append(T(t_['x'][1], t_['z'] + R))
    pts += [T(xg0, zt), T(xg0, sl(xg0)), T(xAi, max(sl(xAi), ga['top'])), T(xAi, ga['top']), T(xAo, ga['top']), T(xAo, zT1)]
    s.fill(pts, 0.85); s.pline(pts, 'THICK', True)
    # S2 slab at the top riser
    xwe = xw0 + 2.00; sl2 = [T(x1, zt), T(xwe, zt), T(xwe, zf), T(x1, zf)]; s.fill(sl2, 0.75); s.pline(sl2, 'MED', True)
    # fill dots under the flight
    for x_ in [xAi + 0.06 + i * 0.07 for i in range(8)]:
        for z_ in (0.15, 0.30, 0.45):
            if x_ < xg0 - 0.03 and z_ < sl(x_) - 0.04: s.circle(T(x_, z_), 0.15, 'XTHIN')
    # rebar: waist bottom bar (cover 50) GB2-ST -> GB2 x -4.00, nosing bars, dowels, beam bars
    c = 0.05; s.pline([T(xAo + 0.05, ga['top'] - 0.06), T(xAi - 0.02, ga['top'] - 0.06), T(xAi + 0.02, sl(xAi + 0.02) + c), T(xg0 + 0.05, sl(xg0 + 0.05) + c), T(xg0 + 0.12, sl(xg0 + 0.05) + c)], 'MED')
    for t_ in tr: s.circle(T(t_['x'][0] + 0.04, t_['z'] - 0.04), 0.4, 'MED', fillc='#000')
    for xd in [x_ for x_ in ga.get('riser_on', [])] + [tr[1]['x'][0]]:                            # dowels DB10 from GB2-ST / ST-T into the steps above
        zb_ = ga['top'] if xAo < xd < xAi else zT1; s.line(T(xd + 0.05, zb_ - 0.12), T(xd + 0.05, zb_ + R - 0.03), 'MED')
    for xx in (ft['x'][0] + 0.05, ft['x'][1] - 0.05):
        for zz in (ft['z'][0] + 0.05, ft['z'][1] - 0.05): s.circle(T(xx, zz), 0.4, 'MED', fillc='#000')
    for xx in (xAo + 0.05, xAo + 0.125, xAi - 0.05): s.circle(T(xx, 0.10), 0.45, 'MED', fillc='#000')
    for xx in (xAo + 0.05, xAi - 0.05): s.circle(T(xx, ga['top'] - 0.06), 0.45, 'MED', fillc='#000'); s.circle(T(xx, ga.get('step', {}).get('mid_lo', 0.30)), 0.35, 'MED', fillc='#000')
    for xx in (xg0 + 0.05, xg1 - 0.05):
        for zz in (0.10, zt - 0.06): s.circle(T(xx, zz), 0.45, 'MED', fillc='#000')
    # handrail posts (2 per line) with break above the rail line
    hr = st['handrail_anchor']; zn = lambda x: tr[0]['z'] + R / st['tread'] * (x - xr[0])
    for xp in hr['posts_x']:
        t_ = [t_ for t_ in tr if t_['x'][0] - 1e-6 <= xp <= t_['x'][1] + 1e-6][0]; zb = t_['z']; ztop = min(zn(xp) + 0.90, 1.28)
        s.rect(*T(xp - 0.075, zb), 0.15 * k, 0.01 * k, 'MED')
        for dx in (-0.05, 0.05): s.line(T(xp + dx, zb + 0.01), T(xp + dx, zb - 0.08), 'MED')
        s.rect(*T(xp - 0.030, zb + 0.01), 0.0605 * k, (ztop - zb - 0.01) * k, 'MED')
        q = T(xp, ztop); s.pline([(q[0] - 2.2, q[1]), (q[0] - 0.8, q[1] + 0.8), (q[0] + 0.8, q[1] - 0.8), (q[0] + 2.2, q[1])], 'THIN')
    # levels
    for z_, txt in ((zf, f'S2 {zf:+.2f}'), (zt, f'{zt:+.3f}'), (ga['top'], f'{ga["top"]:+.2f}'), (0.05, '+0.05')):
        q = T(xwe, z_); s.line(q, (q[0] + 2.0, q[1]), 'XTHIN'); s.text(q[0] + 2.4, q[1], txt, 2.0, va='m', kind='level', mask=True)
    q = T(xw0, zy); s.text(q[0], q[1] + 0.8, f'ลาน {zy:+.2f}', 2.0, va='b', kind='level', mask=True)
    q = T(xw0, ft['z'][0]); s.line(q, (q[0] + 3.0, q[1]), 'XTHIN'); s.text(q[0], q[1] - 0.8, f"{ft['z'][0]:+.2f}", 2.0, va='t', kind='level', mask=True)
    # dims: treads + riser stack
    xs = sorted(set(xr + [x1]))
    for a, b in zip(xs[:-1], xs[1:]): s.dim(T(a, -0.32), T(b, -0.32), 0.0, value=round(b - a, 2), chain='stA', h=2.0)
    s.dim(T(ft['x'][0], -0.32), T(xAo, -0.32), -4.5, value=round(xAo - ft['x'][0], 3), chain='stB', h=2.0)
    s.dim(T(xAo, -0.32), T(xAi, -0.32), -4.5, value=0.25, chain='stB', h=2.0)
    s.dim(T(xw0 + 0.06, zy), T(xw0 + 0.06, zf), 0.0, value=round(zf - zy, 2), chain='stC', h=2.0)
    pr_ = sorted({p_['role'] != 'H' for p_ in hr.get('posts', [])}); sec_ = ' / '.join(['Ø 60.5x3.0 hef 80'] * (False in pr_) + ['Ø 60.5x3.9 hef 100'] * (True in pr_)) or 'Ø 60.5x3.0 hef 80'
    L = [(T(hr['posts_x'][1], 1.20), "ราว Ø 40 สูง 0.90 จากจมูก"),
         (T(hr['posts_x'][1] + 0.02, zt + 0.30), f"เสา SUS {sec_}"),
         (T(hr['posts_x'][1] + 0.06, zt + 0.005), f"PL10x150x150 4-M10 A4-70"),
         (T(x1 + 0.10, zt + 0.08), f"S2 ขอบ = ลูกตั้งบนสุด"),
         (T(tr[-2]['x'][0] + 0.04, tr[-2]['z'] - 0.04), f"ลูกตั้ง {st['risers']}x{R * 1000:.0f} นอน {st['tread'] * 1000:.0f}"),
         (T(xg0 + 0.10, sl(xg0 + 0.10) + c), f"ท้อง {st['waist_t'] * 1000:.0f} DB10@0.20 2 ทาง"),
         (T(xg0 + 0.12, 0.40), f"GB2 x -4.00 {zt:+.3f} ยกกรง {tp.get('raise_mm', 17)}"),
         (T(xAo + 0.125, 0.30), f"GB2-ST {ga['top']:+.2f} (S-501 รูป 5)"),
         (T(ft['x'][0] + 0.10, 0.10), f"ST-T {ft['b']:.3f}x{ft['h']:.2f} 4-DB12"),
         (T(xr[0] - 0.006, zy - 0.05), 'รอยต่อแยก 12 กับลาน'),
         (T(xAi + 0.10, 0.15), 'ดินถมบดอัด 95%')]
    yy = ly0
    for p_, t_ in L: leader(s, p_, (lx, yy), t_); yy -= dy
    s.tag('gbeam', 'GB2-ST'); s.tag('edge', 'ST-T'); s.tag('fstair', st['id'])
    return yy

def stair_plan_key(s, P, st, X0, Y0, k):
    """Key plan of one stair (x down, y to the right as the 1:200 plans). X0, Y0 = paper of (y y0 - 0.30, x -5.80)."""
    x0, y0, x1, y1 = st['box']; ya = y0 - 0.30; T = lambda x, y: (X0 + (y - ya) * k, Y0 - (x + 5.80) * k)
    s.pline([T(x0, y0), T(x0, y1), T(x1, y1), T(x1, y0)], 'MED', True)
    for xr_ in st['riser_x'][1:]: s.line(T(xr_, y0), T(xr_, y1), 'THIN')
    ft = st['footing']; ga = st['gb2a']; tp = st['top']
    for xa, xb in (ft['x'], (ga['riser_face'], ga['riser_face'] + 0.25), tp['x']):
        s.pline([T(xa, y0 - 0.02), T(xa, y1 + 0.02)], 'HIDDEN'); s.pline([T(xb, y0 - 0.02), T(xb, y1 + 0.02)], 'HIDDEN')
    for sd in st['sides']:
        if sd['id'] == 'SW-N': yw = sd['y_wall']
        else: yw = [sd['y'] - sd['t'], sd['y']] if sd['side'] == 'S' else [sd['y'], sd['y'] + sd['t']]
        g = [T(x0, yw[0]), T(x0, yw[1]), T(ga['riser_face'], yw[1]), T(ga['riser_face'], yw[0])]; s.fill(g, 0.6); s.pline(g, 'MED', True)
    hr = st['handrail_anchor']
    for yl in hr['lines_y']: s.line(T(hr['posts_x'][0] - 0.30, yl), T(x1 + 0.0, yl), 'CENTER')
    for p_ in hr.get('posts') or [dict(x=xp, y=yl, role='H') for yl in hr['lines_y'] for xp in hr['posts_x']]:
        q_ = T(p_['x'], p_['y']); s.rect(q_[0] - 0.75, q_[1] - 0.75, 1.5, 1.5, 'MED')
        if p_['role'] != 'H': s.fill([(q_[0] - 0.75, q_[1] - 0.75), (q_[0] + 0.75, q_[1] - 0.75), (q_[0] + 0.75, q_[1] + 0.75), (q_[0] - 0.75, q_[1] + 0.75)], 0.0)
    g_ = st.get('barrier')
    if g_:                                                                                          # GR-ST: walk edges + closures to the PL1-R walls
        for yb in g_['walk']: s.line(T(g_['closures_x'][0], yb), T(g_['closures_x'][1], yb), 'THICK')
        for xc in g_['closures_x']: s.line(T(xc, y0), T(xc, g_['walk'][0]), 'THICK'); s.line(T(xc, g_['walk'][1]), T(xc, y1), 'THICK')
    ym = (y0 + y1) / 2; q0, q1 = T(-5.75, ym), T(-3.85, ym)
    s.line((q0[0], q0[1] + 1.5), (q0[0], q0[1] - 1.5), 'THICK'); s.line((q1[0], q1[1] + 1.5), (q1[0], q1[1]), 'THICK')
    s.text(q0[0] - 1.2, q0[1], '2', 2.0, ha='r', va='m', kind='tag')
    q = T(st['riser_x'][2], ym + 0.8); s.text(q[0], q[1], 'ขึ้น', 2.0, ha='c', va='m', kind='note', mask=True)

def ewe_section(s, P, e, X0, Y0, k, lx, ly0, dy=4.4):
    """Section through the walkway end EW-E (looking west, y to the right). X0, Y0 = paper of (y window start, z 0)."""
    sgn = 1 if e['y'] > e['face_gb2'] else -1; yo = e['y']; yw0 = yo - sgn * 0.60
    T = lambda y, z: (X0 + (sgn * (y - yw0)) * k, Y0 + z * k)
    yf = e['face_gb2']; yi = round(yf - sgn * 0.25, 3); zk = e['kerb']['z']; yk = e['kerb']['y']; yki = yk[0] if sgn > 0 else yk[1]
    g = [T(yi, 0.05), T(yo, 0.05), T(yo, zk[1]), T(yki, zk[1]), T(yki, 0.85), T(yi, 0.85)]; s.fill(g, 0.85); s.pline(g, 'THICK', True)
    s.line(T(yf, 0.06), T(yf, 0.84), 'HIDDEN')
    pl_ = T(yi if sgn > 0 else yo, 0.0); s.rect(pl_[0], pl_[1], abs(yo - yi) * k, 0.05 * k, 'XTHIN')
    sl2 = [T(yw0, 0.85), T(yki, 0.85), T(yki, zk[1]), T(yw0, zk[1])]; s.fill(sl2, 0.75); s.pline(sl2, 'MED', True)
    s.line(T(yo, 0.20), T(yo + sgn * 0.30, 0.20), 'MED')
    for y_ in (yi + sgn * 0.05, yf - sgn * 0.05):
        for z_ in (0.10, 0.45, 0.80): s.circle(T(y_, z_), 0.45, 'MED', fillc='#000')
    for z_ in (0.10, 0.45, 0.80): s.circle(T(yo - sgn * 0.05, z_), 0.4, 'MED', fillc='#000')
    for y_ in (yo - sgn * 0.05, yki + sgn * 0.05): s.circle(T(y_, zk[1] - 0.04), 0.4, 'MED', fillc='#000')
    s.pline([T(yf - sgn * 0.02, 0.10), T(yo - sgn * 0.05, 0.10), T(yo - sgn * 0.05, 0.80), T(yf - sgn * 0.02, 0.80)], 'THIN')
    ym = (yk[0] + yk[1]) / 2; pa = T(ym - sgn * 0.075, zk[1]); s.rect(min(pa[0], pa[0] + 0.15 * k * sgn), pa[1], 0.15 * k, 0.008 * k, 'MED')
    pb = T(ym - sgn * 0.025, zk[1] + 0.008); s.rect(min(pb[0], pb[0] + 0.05 * k * sgn), pb[1], 0.05 * k, 0.30 * k, 'MED')
    q = T(ym, zk[1] + 0.31); s.pline([(q[0] - 1.6, q[1]), (q[0] - 0.6, q[1] + 0.6), (q[0] + 0.6, q[1] - 0.6), (q[0] + 1.6, q[1])], 'THIN')
    for z_, txt in ((zk[1], f'{zk[1]:+.2f}'), (0.85, '+0.85'), (0.20, 'ลาน +0.20'), (0.05, '+0.05')):
        q = T(yo + sgn * 0.30, z_); s.line(q, (q[0] + 1.5, q[1]), 'XTHIN'); s.text(q[0] + 1.9, q[1], txt, 2.0, va='m', kind='level', mask=True)
    s.dim(T(yi, -0.08), T(yf, -0.08), 0.0, value=0.25, chain='ewe', h=2.0)
    s.dim(T(yf, -0.08), T(yo, -0.08), 0.0, value=round(abs(yo - yf), 3), chain='ewe', h=2.0)
    L = [(T(ym, zk[1] + 0.20), 'GR1-W 3 ต้น / ปลาย (เหมือน EW-C)'),
         (T(yki + sgn * 0.10, zk[1] - 0.06), f"ขอบ {e['kerb']['t'] * 1000:.0f} 2-DB12 + ปลอก DB10@0.20"),
         (T(yw0 + sgn * 0.20, 0.93), 'S2 เดือย DB10@0.20 ยาว 0.40'),
         (T(yo - sgn * 0.05, 0.45), f"GB2 ขยาย 3-DB12 + U DB10@0.20"),
         (T((yi + yf) / 2, 0.30), f"GB2 กริด {e['grid']} เดิม 0.25 x 0.80")]
    yy = ly0
    for p_, t_ in L: leader(s, p_, (lx, yy), t_, ha='r'); yy -= dy
    for e_ in P['S']['fdn']['walk_ends']: s.tag('edge', e_['id'])
    return yy

def s105(P):
    s = Sheet('S-105', 'พิกัดฐานราก และผนังขอบหน้า', 'S', 'ตามระบุ')
    gx, gy = P['gx'], P['gy']
    def ref(v, G):
        k, g = min(G.items(), key=lambda kv: abs(kv[1] - v)); d = v - g
        return k if abs(d) < 0.005 else f"{k} {'+' if d > 0 else '-'}{abs(d):.2f}"
    F = sorted(fdn_marks(P), key=lambda f: (f['y'], f['x']))
    # base plates that sit on another footing (BPP-C5: post CM_C5 on the B/5 F3 cap inside PED-B5) -> extra plate rows, same footing
    have = {f.get('base') for f in F}
    for b in P['S']['bases']:
        if b['id'] in have: continue
        host = min((f for f in F if f['piles']), key=lambda f: math.hypot(f['x'] - b['at'][0], f['y'] - b['at'][1]))
        F.append(dict(host, base=b['id'], x=b['at'][0], y=b['at'][1], x_base=b['at'][0], shared=host.get('base'), piles=host['piles']))
    F = sorted(F, key=lambda f: (f['y'], f['x']))
    rows = [[f['mark'], str(f.get('base') or '-').replace('BPP-C5', 'BPP-C5 *'), f"{f.get('x_base', f['x']):.2f}", f"{f['y']:.2f}", ref(f.get('x_base', f['x']), gx), ref(f['y'], gy), ('-' if f.get('shared') else str(f['piles']))] for f in F]
    n_fdn = len({(f['mark'], round(f['x'], 2), round(f['y'], 2)) for f in F if not f.get('shared')}); n_pl = len(rows)
    assert n_pl == len(P['S']['bases']), (n_pl, len(P['S']['bases']))
    nq = 4; per = (len(rows) + nq - 1) // nq
    cols = [('ฐาน', 8, 'c'), ('แผ่นฐาน', 15, 'c'), ('x', 10, 'c'), ('y', 11, 'c'), ('กริด A/B', 14.5, 'c'), ('กริด 1-8', 12.5, 'c'), ('เข็ม', 7, 'c')]
    tw = sum(c_[1] for c_ in cols); gap = (320 - nq * tw) / (nq - 1)
    s.text(26, 274, f'ตารางพิกัดศูนย์กลางฐานราก {n_fdn} ฐาน / {n_pl} แผ่นฐาน (ม.) CF1 = 1 ฐาน 2 แผ่นฐาน / F3 B/5 = 1 ฐาน 2 แผ่นฐาน (BPP-002 + BPP-C5) ศูนย์ฐาน = ศูนย์แผ่นฐาน = ศูนย์เสา', 2.6, bold=True, kind='title')
    y1 = min(s.table(26 + i_ * (tw + gap), 270, cols, rows[i_ * per:(i_ + 1) * per], h=2.0, rh=4.0) for i_ in range(nq))
    E = P['S']['fdn']['court_edge']; r_ = E['res']; cs_ = [g for g in E['segs'] if g['kind'] == 'court'][0]
    SF = P['S']['fdn']['stairs_front']; WE = P['S']['fdn']['walk_ends']; st0 = SF[0]; hd = [st['headroom'] for st in SF if st.get('headroom')]
    yn = notes(s, 26, y1 - 6, ['หมายเหตุ', f"1. พิกัด x y ตาม G-002 ข้อ 1 / กริด A x {gx['A']:.2f} B x {gx['B']:.2f} / ระยะ + = ทิศ x หรือ y เพิ่ม / ศูนย์เข็มในฐานตามรูปตัด S-102 (ระยะขอบ 0.35 ม.) วางผังด้วยกล้องจากกริด ตรวจระยะก่อนตอกทุกต้น คลาดเคลื่อนไม่เกิน 75 มม. / ขนาดฐานและตอม่อดู S-102 แผ่นฐาน สลักยึด ดู S-104",
        '2. CF1 (กริด 1) = ฐานรวม 2 แผ่นฐาน: พิกัดในตาราง = ศูนย์แผ่นฐานแต่ละแผ่น (BPP-009 x -1.40 / BPP-017 x -2.10) ศูนย์ฐาน CF1 x -1.70 / ขอบ CF1 x -2.40 ถึง -1.00 y 67.15 ถึง 68.35 / ตอม่อรวม VB019-PED x -1.70 ถึง -1.10 y 67.50 ถึง 68.25 ตอม่อยื่นศูนย์ (-1.30, 68.05) (S-101 รายละเอียด 3)'
        + f" / * BPP-C5 = แผ่นฐานเสา CM_C5 (ส่วนขยาย F4) วางบนฐาน F3 ของ B/5 (ไม่มีเข็มเพิ่ม) ในตอม่อรวม PED-B5 x {P['S']['fdn']['ped_b5']['box'][0]:.2f}-{P['S']['fdn']['ped_b5']['box'][2]:.2f} (S-101 รายละเอียด 2)",
        (f"3. รูป 1 EW-C: EW-P เหมือนกัน ผนัง 100 ดินปลูก +0.90 รูระบาย Ø 50 @ 1.50 ที่ +0.35 / PK-R = GB2 A ขยาย 125 + ขอบ 100 ถึง +1.00 / ปลาย-ข้างกระบะ ผนัง 100 บนฐานแถบ 0.30x0.20 / "
         f"FS พลิก EW-C {r_['court']['fs_o']:.1f} EW-P {r_['planter']['fs_o']:.1f} / แรงแบก {r_['court']['q']:.0f} / {r_['planter']['q']:.0f} kPa / ส้น + GB2 A = คานราบ 2-DB16 Mu {E['chord']['Mu']:.0f} / {E['chord']['phiMn']:.0f} kNm FS เลื่อน ≥ {min(c_['fs'] for c_ in E['peds']):.1f} / "
         f"ส้นเป็นช่วง y " + ' / '.join(f"{a:.2f}-{b:.2f}" for a, b in E['heel']['pieces']) + f" เว้นที่ ST1 ST2 (2-DB16 งอฉาก ยื่น Mu {E['chord']['Mcant']:.1f} / {E['chord']['phiMcant']:.0f} kNm) / ท่อลอดหลัง ≤ 0.00 / ท่อลง x -5.29 ปลอก Ø 150 ({len(E['dp_sleeves'])} จุด) / "
         + (lambda c: f"ส้นหล่อชนตอม่อ {c['peds'][0]}-{c['peds'][-1]} (ถึง x {c['x0']:.2f}) เดือย DB12@0.20 อีพ็อกซี")(E['heel']['ped_cast'])),
        (f"4. รูป 2 3 บันได {' '.join(st['id'] for st in SF)}: {st0['risers']} ลูกตั้ง x {st0['riser'] * 1000:.0f} / ลูกนอน {st0['tread'] * 1000:.0f} จาก +0.20 ถึง +1.00 ค.ส.ล. บนดินถมบดอัด รองรับ ST-T (ใต้ลูกนอนล่าง) GB2-ST (GB2 A ลดหลัง {st0['gb2a']['top']:+.2f} เฉพาะช่วงกว้างบันได {st0['gb2a']['L_low']:.2f} "
         f"ในช่วงตอม่อ {' / '.join(f'{st_['gb2a']['span_ped']:.2f}' for st_ in SF)} ขั้นเหล็กดู S-501 รูป 5) และ GB2 x -4.00 (หลังคาน {st0['top']['z']:+.3f} ยกกรง {st0['top']['raise_mm']} มม. = ลูกนอนบนสุด ช่วงบันได + 0.30) / "
         f"ข้างบันได = ปลายกระบะ PL1 ผนัง 100 / ST2 ข้างเหนือ SW-N 150 กันดินชานพัก RP1 (ช่วงตอม่อ A/6 หล่อชนผิวตอม่อ ฐานแถบหยุดที่ตอม่อ) / เสาราว " + ' '.join(f"{st['id']} {st['handrail_anchor']['n']}" for st in SF) + " ต้น บนลูกนอนล่างสุด-บนสุด / ราวกั้น GR-ST + GR1-W-N บน SW-N ดู S-501 / ไม่มีส้น EW ใต้บันได"
         + (f" / ค้ำยันแนว A ผ่านเหนือ ST1: ระยะศีรษะจากแนวจมูก < {hd[0]['req']:.2f} ช่วง " + ' / '.join(f"y {g_['y'][0]:.2f}-{g_['y'][1]:.2f} ({g_['brace']} {g_['min_clear']:.2f})" for h_ in hd for g_ in h_['ranges']) + ' กั้นด้วย GR-ST (A-502)' if hd else '')),
        (f"5. รูป 4 ปลายทางเดิน " + ' / '.join(f"{e['id']} y {e['y']:.2f} GB2 กริด {e['grid']} ขยาย {e['widen'] * 1000:.0f} (Mu {e['Mu']:.1f} / {e['phiMn']:.1f})" for e in WE)
         + " เต็มลึก +0.05..+0.85 + ขอบ 200 ถึง +1.00 / GR1-W 3 ต้นต่อปลาย / GB1 x -1.97 สิ้นสุดใน GB2 กริด 1 / 8 ท้อง +0.35 ไม่โผล่ (อยู่ในดินถม)")], w=318, h=2.0)
    ew_schedule(s, P, 26, yn - 4.0)
    ew_section(s, P, 'court', 28.0, 24.0, 40.0, 100.0, 74.0, dy=4.2)
    s.view_title(100, 18, f"ผนังขอบคอร์ต EW-C y {cs_['y'][0]:.2f}-{cs_['y'][1]:.2f}", '1:25', num='1')
    stp = SF[0]
    stair_section(s, P, stp, 188.0, 80.0, 50.0, 306.0, 146.0, dy=4.4)
    s.view_title(190, 50, f"รูปตัดบันได {stp['id']} ({' '.join(st['id'] for st in SF[1:])} เหมือนกัน)", '1:20', num='2')
    stair_plan_key(s, P, stp, 192.0, 43.5, 10.0)
    s.view_title(190, 18, f"ผังบันได {stp['id']}", '1:100', num='3')
    e8 = max(WE, key=lambda e: e['widen'])
    ewe_section(s, P, e8, 292.0, 30.0, 40.0, 289.0, 44.0, dy=4.0)
    s.view_title(256, 18, f"ปลายทางเดิน {e8['id']}", '1:25', num='4')
    for t_ in ('EW-C', 'EW-P', 'PK-R'): s.tag('edge', t_)
    for r in ('S-101', 'S-102', 'S-103', 'S-104', 'S-501', 'G-002', 'A-502'): s.ref(r)
    return s

def plan():
    return [('S-001', 'หมายเหตุทั่วไปงานโครงสร้าง', s001), ('S-101', 'ผังเสาเข็มและฐานราก', s101), ('S-102', 'ตารางฐานรากและรายละเอียด', s102),
            ('S-103', 'ผังพื้นชั้นล่างและคานคอดิน', s103), ('S-104', 'แผ่นฐานเสาและสลักยึด', s104), ('S-105', 'พิกัดฐานราก และผนังขอบหน้า', s105), ('S-201', 'ผังโครงหลังคา แป และค้ำยัน', s201),
            ('S-202', 'โครงผนังด้านข้าง แนว A และ B', s202), ('S-301', 'โครงข้อแข็ง grid 1 และ grid 2/3', s301), ('S-302', 'โครงข้อแข็ง grid 4 และ grid 5', s302),
            ('S-303', 'โครงข้อแข็ง grid 6/7 และ grid 8', s303), ('S-401', 'ผังโครงสร้างชั้นลอยและส่วนขยาย F4', s401),
            ('S-402', 'ผังโครงสร้างลาน bouldering และจุดยึดผนังปีน', s402), ('S-501', 'โครงสร้างบันไดวน SP1 SP2 และราวบันไดหน้า', s501), ('S-601', 'ตารางจุดต่อโครงเหล็ก', s601),
            ('S-701', 'ตารางชิ้นส่วนโครงเหล็ก (1/2)', s701), ('S-702', 'ตารางชิ้นส่วนโครงเหล็ก (2/2)', s702)]
