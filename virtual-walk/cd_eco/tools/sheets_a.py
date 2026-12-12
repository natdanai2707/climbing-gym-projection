"""Architectural sheets A-xxx."""
import sys; sys.dont_write_bytecode = True
import math, re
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
# R11-A02: wet-room lining W4 on wall B (R09 R10 R11): room face x 16.75 (girt face 16.81), boxed around the columns that stand
# proud of the girt face (C008 B/4, C010 B/5, C012 B/6 inside its block pier); the board passes in front of wind post WP011.
W4_FACE, W4_BACK = 16.75, 16.81
W4_RUNS = [(88.50, 94.80), (94.90, 101.90), (102.00, 108.45)]           # R09 / R10 / R11 (between the W1 cross walls)
W4_EF = [(90.95, 'R09'), (94.30, 'R09'), (96.20, 'R10'), (99.80, 'R10'), (106.30, 'R11')]   # through-wall EF centres +2.95 (E-calc), framed 0.30 x 0.30
def w4_paths():
    P = proj.load(); cols = []
    for m in P['members']:
        if m['id'] in ('C008', 'C010', 'C012'):
            g = np.array(D._rect_member(m, P['sections'][m['sec']])[1]); cols.append((g[:, 0].min(), g[:, 1].min(), g[:, 1].max()))
    out = []
    for y0, y1 in W4_RUNS:
        pts = [(W4_BACK, y0), (W4_FACE, y0)]
        for xm, c0, c1 in sorted(cols, key=lambda c: c[1]):
            if xm >= W4_FACE or c1 + 0.06 < y0 or c0 - 0.06 > y1: continue
            a, b = max(y0, c0 - 0.06), min(y1, c1 + 0.06)
            if a <= y0 + 1e-6: pts = [(W4_BACK, y0), (xm - 0.06, y0)]
            else: pts += [(W4_FACE, a), (xm - 0.06, a)]
            pts += [(xm - 0.06, b)] + ([(W4_FACE, b)] if b < y1 - 1e-6 else [])
        pts += [(pts[-1][0], y1), (W4_BACK, y1)] if abs(pts[-1][1] - y1) > 1e-6 else [(W4_BACK, y1)]
        out.append(pts)
    return out

def w4_lining(s, V, ef=True):
    for pts in w4_paths():
        V.fill(pts, 0.35); V.pline(pts, 'MED')
    if ef:
        for y, _ in W4_EF: V.pline([(W4_FACE - 0.04, y - 0.15), (W4_FACE - 0.04, y + 0.15)], 'HIDDEN')

# R11 follow-up (A-side of R11-E02/E03): conduit / feeder routes read from E_calc (3D, absolute levels) -> wall crossings for A-201 / A-301 / A-701
FEED_ID = {'DB-G': 'F1', 'DB-ACG': 'F2', 'DB-E': 'F3', 'DB-ACE': 'F4'}
def e_routes(P):
    E = P['E']; out = [(FEED_ID.get(f['db'], f['db']), f['route3']) for f in E['feeders'] if f.get('route3')]
    out += [(f"{c['db'].replace('DB-', '')}{c['no']}", c['route3']) for c in E['circuits'] if c.get('route3')]
    return out + [('AP-1', E['alarm']['route3'])]

def wall_cross(P, ax, val, lo, hi):
    """Crossings of the plane coord[ax] = val by the E routes, with the other plan coord in [lo, hi]: [(name, other, z)] sorted."""
    o = 1 - ax; res = []
    for nm, r in e_routes(P):
        for a, b in zip(r[:-1], r[1:]):
            if (a[ax] - val) * (b[ax] - val) < 0 and abs(a[o] - b[o]) < 1e-6 and abs(a[2] - b[2]) < 1e-6 and lo <= a[o] <= hi:
                res.append((nm, round(a[o], 2), round(a[2], 2)))
    return sorted(res, key=lambda t: (t[2], t[1]))

def strut_b(P):
    """Outside wall B: conduit exits (y, z) through the cladding, the strut run and its brackets on the +2.20 girt (<= 1.50 m)."""
    al = P['E']['alarm']; st = al['strut']; xs = st['x']
    ex = wall_cross(P, 0, P['grid']['envelope']['x1'], 80.0, 110.0)
    y0 = min(st['lane'].values()); y1 = max(st['ys'].values()); nb = math.ceil((y1 - y0) / 1.50 - 1e-6) + 1
    zg = sorted({round(m['p0'][2], 2) for m in P['members'] if m['grp'] == 'GIRT' and abs(m['p0'][0] - P['gx']['B']) < 0.6})   # wall-B girt levels (S-202)
    zb = max(z for z in zg if z < min(st['z'].values()))                                       # brackets on the girt under the strut
    ze = [e[2] for e in ex]; gb = (max(z for z in zg if z < min(ze)), min(z for z in zg if z > max(ze)))   # girts above / below the exits
    return dict(x=xs, ex=ex, y0=y0, y1=y1, nb=nb, ys=[round(y0 + (y1 - y0) * i / (nb - 1), 2) for i in range(nb)], z=st['z'], lane=st['lane'], drop=st['ys'], zg=zb, gb=gb)

def pen_note(P, no):
    """R11-A13: feeder / conduit wall crossings (E_calc 3D routes, R11-E02/E03); R05 = electrical room -> fire-stopping."""
    gy = P['gy']
    def rng(v): return f"{min(v):.2f}-{max(v):.2f}" if max(v) - min(v) > 1e-6 else f"{v[0]:.2f}"
    def zs(c): return ' / '.join(f"+{z_:.2f}" for z_ in sorted({t[2] for t in c}))
    w18 = [w for w in P['walls'] if w['id'] == 'W1-18'][0]; w21 = [w for w in P['walls'] if w['id'] == 'W2-01'][0]; w22 = [w for w in P['walls'] if w['id'] == 'W2-02'][0]
    c18 = wall_cross(P, 1, w18['a'][1], w18['a'][0], w18['b'][0]); c21 = wall_cross(P, 0, w21['a'][0], w21['a'][1], w21['b'][1]); c22 = wall_cross(P, 1, w22['a'][1], w22['a'][0], w22['b'][0])
    cm = wall_cross(P, 1, gy['4'], w18['b'][0], P['grid']['envelope']['x1']); zgd = P['levels']['mezz']['z'] + 1.10
    assert c18 and c21 and c22 and cm
    assert all(z_ > 3.70 for _, _, z_ in c21 + c22), 'conduit through a W2 wall below its head'
    assert all(z_ - zgd >= 0.30 for _, _, z_ in cm), 'riser over the mezz edge below guard top + 0.30'
    return (f"{no}. ช่องท่อสายไฟผ่านผนัง (E-301): ห้องไฟฟ้า R05 ผนัง W1-18 (y {w18['a'][1]:.2f}) x {rng([t[1] for t in c18])} {len(c18)} ท่อ ที่ {zs(c18)} ใต้ท้องคาน CM_K1 +3.46: "
            f"ปลอกเหล็ก / EMT ฝังในบล็อก อุดรอบท่อและในปลอกด้วยวัสดุอุดกันไฟ (fire-stop sealant / ปูนทนไฟ ≥ 1 ชม. [ASSUMED]) ทั้งสองหน้า แทนโฟม PU (ทุกช่องท่อ R05) / "
            f"แนว y {rng([t[1] for t in c21])} ข้ามหัวผนัง W2-01 (x {w21['a'][0] - 0.05:.2f}-{w21['a'][0] + 0.05:.2f}) ที่ {zs(c21)} และ {c22[0][0]} ข้ามหัว W2-02 ที่ x {c22[0][1]:.2f} {zs(c22)} "
            f"เหนือหัวผนัง +3.70 ไม่เจาะผนัง ห้ามแขวนท่อกับคานหัวผนัง W2-HB / " + ' '.join(t[0] for t in cm) + f" ขึ้นที่ x {rng([t[1] for t in cm])} ข้ามขอบชั้นลอยกริด 4 ที่ {zs(cm)} "
            f"เหนือราวกันตก {zgd:+.2f} ยึดโครงสร้าง ห้ามยึดราว / ผนัง B ดู A-201 E2 ข้อ 7")

def a101(P):
    s = Sheet('A-101', 'ผังพื้นชั้นล่าง', 'A', '1:200')
    V = D.plan_view(s, 200, oy=250, x_top=-7.6)
    Pt = dict(P); Pt['openings'] = [dict(o, tag_d=-0.95) if o['tag'] == 'D07' else o for o in P['openings']]   # D07 tag on the R09 side, clear of D05
    D.plan_base(s, V, 'ffl', Pt, rooms=False)
    SMALL = ('R09', 'R10', 'R11')                       # wet rooms full of fixtures: code only at a clear spot, names in A-702
    Pr = dict(P); Pr['rooms'] = [r for r in P['rooms'] if r['id'] not in SMALL]; D.room_labels(s, V, 'ffl', Pr)
    for rid, p in (('R09', (12.05, 89.55)), ('R10', (11.25, 100.9)), ('R11', (14.72, 107.4))):
        q = V.P(p); s.text(q[0], q[1], rid, 2.0, ha='c', va='m', bold=True, mask=True, kind='room'); s.tag('room', rid)
    D.tenant(s, V, P, 'ffl'); D.mezz_outline(s, V, P)
    for a, b in GR_WALK: _guard_band(V, a, b)
    CE = front_edge_plan(s, V, P); ga_ = CE.get('gr1w_anchor', {})
    q0 = V.P((-5.59, 90.7)); leader(s, q0, (V.P((-6.35, 88.6))[0], V.P((-6.35, 88.6))[1]), f"EW-C 200 + GR1-W 1.10 เสา {ga_.get('n', 6)} ต้น (A-502)", ha='r', mask=True)
    for w in P['S'].get('walk_ends', []) or [dict(id='GR1-W', y=117.63), dict(id='GR1-W', y=67.58)]:
        q0 = V.P((-3.0, w['y'])); leader(s, q0, (q0[0] + 5, q0[1] + 7.0), f"{w['id']} + GR1-W" if w['id'] != 'GR1-W' else 'GR1-W', mask=True)
    q = V.P((-4.80, 77.0)); s.text(q[0], q[1], 'กระบะ PL1 ขอบ EW-P (A-502)', 2.0, ha='c', va='m', mask=True, kind='note')
    D.grid_dims(s, V)
    b = P['tenant']['counter']['box']; q = V.P((b[0] - 0.4, (b[1] + b[3]) / 2))
    s.text(q[0], q[1], 'เคาน์เตอร์ (งานบริษัทยิม)', 2.0, ha='r', va='m', mask=True, kind='note')
    cw = P['tenant']['climbing_walls'][0]; q = V.P((cw['a'][0] - 0.4, (cw['a'][1] + cw['b'][1]) / 2))
    s.text(q[0], q[1] + 1.2, 'ผนังปีนผา CW1 (งานบริษัทยิม)', 2.0, ha='c', va='b', mask=True, kind='note')
    cw = P['tenant']['climbing_walls'][1]; q = V.P(((cw['a'][0] + cw['b'][0]) / 2 - 1.5, cw['a'][1] + 0.3))
    s.text(q[0], q[1], 'CW2 (งานบริษัทยิม)', 2.0, ha='c', va='m', mask=True, kind='note')
    bb = boulder_block()                              # free-standing boulder block in R01 as modelled (climb layer), tenant item: outline at max overhang (R9-A07)
    V.pline(bb['hull'], 'BYOWNER', True)
    q0 = V.P((9.6, 80.5)); s.mtext(q0[0], q0[1] + 2.4, ['CW4 บล็อกโบลเดอร์อิสระ', f"สูง {lv(bb['top'])} (งานบริษัทยิม)"], 2.0, lh=2.4, kind='note', mask=True, ha='c')
    for p, z in (((-3.0, 70.0), 1.0), ((-6.3, 70.0), 0.2), ((3.0, 82.0), 1.0), ((5.0, 110.0), 1.0), ((14.95, 102.5), 0.98)):
        D.level_mark(s, V.P(p), ('FFL ' if z >= 0.9 else 'ลาน ') + lv(z))
    D.level_mark(s, V.P((-2.9, 94.6)), 'คอร์ตหน้า D01 +0.98 (A-601 D8)')
    blb = rp1_bottom_landing(s, V, P)                                                  # R17-A6: RP1 bottom landing +0.20 (A-502)
    q0 = V.P(((blb[0] + blb[2]) / 2, blb[3] - 0.08)); leader(s, q0, (q0[0] + 1.5, q0[1] + 27.0), f"ชานพักล่าง RP1 {lv(0.20)} {blb[2] - blb[0]:.2f} x {blb[3] - blb[1]:.2f} คอนกรีตผิวหยาบ + ปุ่มเตือน (A-502)", ha='r', mask=True)
    w4_lining(s, V, ef=False)
    C = P['site']['court']; cp = C['cp']; CS_ = P['SN']['storm']['court']; CH_ = CS_['channel']   # R12-A3: CP-C at its outside size, channel off GB1 (SN_calc)
    ho_ = CS_['pit_out'] / 2; hi_ = CS_['pit_size'] / 2
    V.pline([(cp[0] - ho_, cp[1] - ho_), (cp[0] + ho_, cp[1] - ho_), (cp[0] + ho_, cp[1] + ho_), (cp[0] - ho_, cp[1] + ho_)], 'MED', True)
    V.pline([(cp[0] - hi_, cp[1] - hi_), (cp[0] + hi_, cp[1] - hi_), (cp[0] + hi_, cp[1] + hi_), (cp[0] - hi_, cp[1] + hi_)], 'THIN', True)
    V.line((cp[0] - hi_, cp[1] - hi_), (cp[0] + hi_, cp[1] + hi_), 'XTHIN')
    for dx in (-CH_['w'] / 2, CH_['w'] / 2): V.pline([(x_ + dx, y_) for x_, y_ in CH_['route']], 'THIN')
    q = V.P(tuple(cp)); leader(s, q, (q[0] + 14, q[1] - 4.5), f"CP-C ({cp[0]:.2f}, {cp[1]:.2f}) ใน {CS_['pit_size']:.2f} นอก {CS_['pit_out']:.2f} ขอบ {lv(C['cp_rim'])}", mask=True)
    LT = P['SN']['storm']['court']['lat']                                  # R11-A12: CP-C lateral dog-leg round the tree pit (SN_calc route)
    V.pline([tuple(p_) for p_ in LT['route']], 'HIDDEN'); V.pline([tuple(p_) for p_ in P['SN']['storm']['court']['dp_branch']['route']], 'HIDDEN')   # R11-A15 DP-C Y branch
    q = V.P((-6.50, LT['y'])); leader(s, q, V.P((-7.60, 89.6)), 'ท่อแยก CP-C (หมายเหตุ 8)', mask=True)
    DB_ = CS_['dp_branch']
    LTt = (f"8. ท่อแยก CP-C (เส้นประ) PVC Ø {LT['nom']} {LT['slope']} ยาว {LT['L']:.2f} ม. ออกด้านตะวันตกของบ่อ แนว y {LT['y']:.2f} ถึง x {LT['route'][-1][0]:.2f}"
           + f" ห่างหลุมต้นไม้ Ø {2 * LT['tp_r']:.2f} ≥ {LT['tp_clr']:.2f} ม. ท้อง {CS_['pit_il']:+.2f} → {LT['inv_end']:+.2f} ลอด GB2 x " + ' / '.join(f"{c['at'][0]:.2f}" for c in LT['cross'])
           + f" / DP-C ({CS_['dp'][0]:.2f}, {CS_['dp'][1]:.2f}) เข้าผนังใต้ CP-C ท้อง {DB_['inv_j']:+.2f} / ราง x {CH_['route'][0][0]:.2f} ยาว {CH_['L']:.2f} ท้อง {lv(CH_['inv_top'])} → {lv(CH_['inv_cp'])} (A-601 D8 / SN-103)")
    yb_ = s.para(26, 58.5, LTt, 120, 2.0, lh=2.4, kind='note'); s.para(26, yb_ - 1.0, pen_note(P, 9), 120, 2.0, lh=2.4, kind='note'); s.ref('A-201'); s.ref('SN-103'); s.ref('E-301')
    al = P['E']['alarm']; q = V.P(tuple(al['at'])); s.rect(q[0] - 0.9, q[1] - 0.6, 1.8, 1.2, 'MED', fillc='#000')     # R11-A14: alarm panel AP-1 on the R03 wall
    leader(s, q, (q[0] - 3.0, q[1] + 9.0), f"AP-1 แผงเตือนบ่อสูบ / เติมอากาศ ผนัง {al['room']} +{al['z']:.2f} จากพื้น (E-301)", ha='r', mask=True)
    D.level_mark(s, V.P((-5.25, 91.0)), f"ขอบคอร์ต {lv(C['z_edge'])}")
    s.dim(V.P((-1.97, 90.40)), V.P((-1.97, cp[1])), -3.0, value=cp[1] - 90.40, chain='cpy', h=2.0)
    VB = [p_ for p_ in P['S']['fdn']['pedestals'] if p_.get('id') == 'VB019-PED'][0]['up']   # R11-S10: VB019 pedestal stub above FFL
    a_ = VB['at']; h_ = VB['size'][0] / 2; V.fill([(a_[0] - h_, a_[1] - h_), (a_[0] + h_, a_[1] - h_), (a_[0] + h_, a_[1] + h_), (a_[0] - h_, a_[1] + h_)], 0.6)
    q = V.P(tuple(a_)); q1 = V.P((0.9, 69.0)); leader(s, q, q1, f"ตอม่อยื่น VB019-PED ถึง {lv(VB['top'])} ทาสีเตือน ลบมุม 20", mask=True); q1 = (q1[0] + 1.0, q1[1] - 4.7)
    s.text(q1[0], q1[1], 'เหลือง-ดำ กันกระแทกยาง (S-101 รูป 3)', 2.0, ha='l', va='m', kind='note', mask=True)
    s.section_mark(V.P((-7.75, 80.0)), V.P((18.0, 80.0)), '1', 'A-301')   # R22-A2: head clear of grid 3 bubble
    s.section_mark(V.P((-7.3, 100.0)), V.P((18.0, 100.0)), '2', 'A-302')
    s.section_mark(V.P((3.0, 66.3)), V.P((3.0, 118.9)), '3', 'A-303')
    s.callout(V.P((7.6, 87.4)), 'A', 'A-401'); s.callout(V.P((3.6, 98.6)), '2', 'A-501'); s.callout(V.P((11.0, 106.0)), 'B', 'A-402')
    s.callout(V.P((-0.5, 78.4)), '1', 'A-501'); s.callout(V.P((-3.0, 108.0)), '1', 'A-502')
    tagc(s, V.P((-0.35, 98.3)), 'WG3', 'glazing')   # R22-A2: clear of CP-C leader text
    for p0, p1, tg in (((-1.97, 106.5), (-0.6, 107.6), 'WG1'), ((12.2, 67.58), (12.2, 69.4), 'WG2'), ((2.0, 117.63), (2.0, 115.9), 'WG2')):   # glazing tags with leaders (A-701 / A-202)
        q0, q1 = V.P(p0), V.P(p1); s.line(q0, q1, 'THIN'); tagc(s, q1, tg, 'glazing')
    q = V.P((9.7, 99.7)); s.text(q[0], q[1], 'ขอบ R21 เหนือ', 2.0, ha='c', va='m', mask=True, kind='note')
    D.elev_marks(s, V)
    D.x_chain(s, V, 118.2, [-4.99, -4.00, -1.97, 6.26, 8.56, 10.66, 16.81, 17.01], off=10.0, chain='xA101')
    s.view_title(26, 104, 'ผังพื้นชั้นล่าง', '1:200', num='1')
    s.north(330, 100, ang=-90); s.scale_bar(26, 92, 200); legend_owner(s, 26, 80)
    notes(s, 150, 107.5, ['หมายเหตุ', '1. มิติเป็นเมตร ระดับอ้างอิง ±0.00 = หมุด BM หลังคันหินถนนหน้าโครงการ (G-003 หมายเหตุ 7)', '2. ผนัง ประตู ห้อง ดูตาราง A-701 / A-702',
                        '3. ห้องน้ำขยาย ดู A-401, A-402 บันได/ทางลาด ดู A-501, A-502 / GR1-W ราวกันตก 1.10 (แถบทึบ) และกระบะต้นไม้ PL1 ดู A-502', '4. เส้นประบาง = ขอบชั้นลอย/ลาน bouldering ด้านบน (A-102)',
                        '5. R11 และย้ายห้องเก็บของ Edge = แก้จากดีไซน์ F2, ชานพักทางลาด RP1 = F6 (ดู G-002 ข้อ 4)', '6. ห้องเปียก (พื้น F2: R06 R07 R09 R10 R11) FFL +0.98 ลาดเข้าท่อระบายพื้น ดู A-702', front_note(P)])
    setout(s, P, 150, 64)
    for r in ('G-002', 'A-701', 'A-702', 'A-102'): s.ref(r)
    return s

def front_note(P):
    """R15-A5: A-101 note 7 (front edge x -5.59) from S_calc court_edge / planter_kerb / walk_ends / stairs_front."""
    CE = P['S'].get('court_edge', {}); xi = CE.get('x_in', {}); GA = CE.get('gr1w_anchor', {}); seg = {g.get('kind'): g for g in CE.get('segs', [])}
    c = seg.get('court', {'y': [90.4, 95.6]}); PK = (P['S'].get('planter_kerb', {}).get('rp1') or [{}])[0]; kx = PK.get('kerb', {}).get('x', [-5.09, -4.99])
    we = ' / '.join(f"{w['id']} y {w['y']:.2f}" for w in P['S'].get('walk_ends', [])); wk = front_stair(P, 'ST1')['st'].get('walk', [83.70, 86.30])
    return (f"7. ขอบหน้า x {CE.get('x', -5.59):.2f} (แถบเทา): EW-C 200 + GR1-W {GA.get('n', 6)} ต้น / EW-P 100 / {PK.get('id', 'PK-R')} / "
            + ' '.join(w['id'] for w in P['S'].get('walk_ends', [])) + f" + GR1-W 3 ต้น / ส้น EW (เส้นประ) / ST1 เทา = ห้ามเดิน (A-502)")

def rp1_bottom_landing(s, V, P, rails=True, tactile=True):
    """R17-A6: RP1 bottom landing at +0.20 (yaml stairs.RP1.bottom_landing = S_calc RP1-LB slab on grade): outline, tactile strip 0.30 at 0.30 from the
    ramp foot, handrail extensions 0.30 past the ramp end (rail centres 0.10 in from each edge). Returns the landing box."""
    rp = next(x for x in P['stairs'] if x['id'] == 'RP1'); b = rp.get('bottom_landing') or [rp['box'][0], rp['box'][3], rp['box'][2], rp['box'][3] + 1.50]
    V.pline([(b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])], 'MED', True)
    if tactile: V.fill([(b[0], b[1] + 0.30), (b[2], b[1] + 0.30), (b[2], b[1] + 0.60), (b[0], b[1] + 0.60)], 0.55)
    if rails:
        for xh in (b[0] + 0.10, b[2] - 0.10): V.line((xh, b[1] - 0.6), (xh, b[1] + 0.30), 'THIN')
    return b

def front_edge_plan(s, V, P):
    """R15-A5: front edge x -5.59 at 1:200 from S_calc court_edge / planter_kerb / walk_ends: EW-C 200 (court) + GR1-W posts, EW-P 100 (planters),
    S3 edge, EW heel (hidden, stops at ST1 / ST2), PK-R kerb beside RP1, walkway end kerbs EW-E1 / EW-E8 + GR1-W posts, ST1 closed-off zones."""
    CE = P['S'].get('court_edge', {}); xo = CE.get('x', -5.59); xi = CE.get('x_in', {}); GA = CE.get('gr1w_anchor', {})
    box = lambda x0, x1, y0, y1: [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for g in CE.get('segs', []):
        x1_ = xo + g.get('wall_t', 0.1); V.fill(box(xo, x1_, g['y'][0], g['y'][1]), 0.55); V.pline(box(xo, x1_, g['y'][0], g['y'][1]), 'THIN', True)
        if g.get('kind') == 'court':
            n = int(GA.get('n', 6)); ax = GA.get('at_x', xo + 0.10); a, b = g['y'][0] + 0.10, g['y'][1] - 0.10
            for i in range(n):
                yp = a + (b - a) * i / (n - 1); V.fill(box(ax - 0.075, ax + 0.075, yp - 0.075, yp + 0.075), 0.0)
    hl = CE.get('heel', {}); hx = hl.get('x', [xo, CE.get('gb2_face', -4.965)])
    for y0, y1 in hl.get('pieces', []): V.pline(box(hx[0], hx[1], y0, y1), 'HIDDEN', True)
    for k_ in P['S'].get('planter_kerb', {}).get('rp1', []):
        kx = k_.get('kerb', {}).get('x', [-5.09, -4.99]); ky = k_.get('y', [105.5, 117.63]); V.fill(box(kx[0], kx[1], ky[0], ky[1]), 0.55)
    for w in P['S'].get('walk_ends', []):
        ky = w.get('kerb', {}).get('y', [w['y'], w['y']]); V.pline(box(-4.00, -1.97, ky[0], ky[1]), 'THIN', True)
        for xp in walk_end_posts(w): V.fill(box(xp - 0.075, xp + 0.075, sum(ky) / 2 - 0.075, sum(ky) / 2 + 0.075), 0.0)
    g2 = front_stair(P, 'ST2')['GN']
    if g2:                                                                     # R15-A11: GR1-W-N on the ST2 north edge, posts side-mounted on the stair face of SW-N (S-501 detail 4)
        yp = g2.get('post_y', g2['y'] - 0.035); _guard_band(V, (g2['x'][0], yp), (g2['x'][1], yp))
        for xp in g2.get('posts_x', []): V.fill(box(xp - 0.06, xp + 0.06, yp - 0.12, yp), 0.0)
    fs = front_stair(P, 'ST1'); wk = fs['st'].get('walk')
    if wk:
        x0, y0, x1, y1 = fs['box']; r0 = min(fs['rx'])
        for a, b in ((y0, wk[0]), (wk[1], y1)): V.fill(box(r0, x1, a, b), 0.8)
    return CE

_BB = None
def boulder_block():
    """Free-standing boulder block in R01 from the model climb layer (CW_* materials, y > 78): plan outline (convex hull of slices +1.1..+5.3) and top level."""
    global _BB
    if _BB is None:
        import meshslice as M
        from shapely.geometry import MultiPoint
        pts, top = [], 0.0
        for z in np.arange(1.1, 5.31, 0.3):
            for c, sg in M.section(2, z, layers=['climb']):
                if not c['names'] or not c['names'][0].startswith('CW'): continue
                pts += [tuple(p[:2]) for a, b in sg if a[1] > 78 and b[1] > 78 for p in (a, b)]
        for c in M.chunks():
            if c['layer'] == 'climb' and c['names'] and c['names'][0].startswith('CW'):
                T = c['tri']; m = T.mean(1)[:, 1] > 78
                if m.any(): top = max(top, float(T[m][:, :, 2].max()))
        h = MultiPoint(pts).convex_hull.simplify(0.05)
        _BB = dict(hull=[tuple(round(float(v), 2) for v in p) for p in list(h.exterior.coords)[:-1]], top=round(top, 2), bounds=[round(v, 2) for v in h.bounds])
    return _BB

GR_WALK = [((-5.59, 90.40), (-5.59, 95.60)), ((-4.00, 67.58), (-1.97, 67.58)), ((-4.00, 117.63), (-1.97, 117.63))]   # GR1-W: walkway +1.00 drops 0.80 to +0.20 (court edge + both walkway ends)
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
    q = V.P((4.6, 97.45)); leader(s, q, (q[0] + 7, q[1] + 4), 'GR1 เพิ่มขอบกริด 5 (S-401 GR1-5)', mask=True)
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
    D.level_mark(s, V2.P((9.0, 72.5)), 'ลาน ' + lv(P['levels']['deck']['z']))
    cw = P['tenant']['climbing_walls'][2]; V2.line(tuple(cw['a']), tuple(cw['b']), 'BYOWNER')
    pc = (2.6, cw['a'][1] + (cw['b'][1] - cw['a'][1]) * (2.6 - cw['a'][0]) / (cw['b'][0] - cw['a'][0])); q = V2.P(pc); qt = V2.P((2.6, 71.0))
    s.line(q, qt, 'THIN'); s.circle(q, 0.5, 'THIN', fillc='#000'); s.mtext(qt[0] + 1.0, qt[1] + 2.2, ['ผนังปีนผา CW3', '(งานบริษัทยิม)'], 2.0, lh=2.4, kind='note', mask=True)
    q = V2.P((8.0, 72.0)); s.text(q[0], q[1], 'เบาะรองตก (งานบริษัทยิม)', 2.0, ha='c', va='m', mask=True, kind='note')
    s.clip = None
    q = V2.P((-0.3, 74.05)); qt = V2.P((5.2, 75.6)); s.line(q, qt, 'THIN'); s.circle(q, 0.5, 'THIN', fillc='#000')
    s.mtext(qt[0] + 1.0, qt[1] + 1.0, ['SP1 ขึ้นถึง:', 'แผ่นเหล็กลายกันลื่น', '6 มม. ปิดช่อง 0.15 ม.'], 2.0, lh=2.4, kind='note', mask=True)
    for a_, b_ in zip([67.75, 68.10, 74.05], [68.10, 74.05, 74.65]): s.dim(V2.P((-2.0, a_)), V2.P((-2.0, b_)), 8.0, value=b_ - a_, chain='a102y2', h=2.0)
    s.dim(V2.P((-2.0, 67.75)), V2.P((-2.0, 74.65)), 14.0, value=74.65 - 67.75, chain='a102y2_total', h=2.0)
    s.dim(V2.P((-1.40, 66.6)), V2.P((12.20, 66.6)), -4.0, value=13.60, chain='a102x2', h=2.0)
    s.dim(V2.P((-0.62, 74.05)), V2.P((0.58, 74.05)), -5.0, value=1.20, chain='a102sp1', h=2.0)
    q = V2.P((0.0, 74.15)); leader(s, q, (q[0] + 9.0, q[1] - 22.0), 'ช่องเปิดราว SP1', mask=True)          # label clear of the SP1 treads
    q = V2.P((-1.40, 66.6)); s.text(q[0] - 3.0, q[1] + 1.0, f"ขอบลาน x -1.40 = กริด A +{-1.40 - P['gx']['A']:.2f}", 2.0, ha='r', va='b', kind='note')
    q = V2.P((12.20, 66.6)); s.text(q[0] - 3.0, q[1] - 1.0, f"ขอบลาน x 12.20 = กริด B -{P['gx']['B'] - 12.20:.2f}", 2.0, ha='r', va='t', kind='note')
    s.view_title(222, 108, 'ผังลาน bouldering ชั้น 2', '1:100', num='2')
    s.scale_bar(222, 96, 100); s.north(334, 110, ang=-90)
    notes(s, 222, 82, ['หมายเหตุ', '1. แถบทึบที่ขอบเปิด = ราวกันตก GR1 สูง 1.10 ม. จากผิวพื้น ช่องว่างไม่เกิน 100 มม. (ลาน: โมเดลราวบน +7.14 ให้ผลิตที่ +7.40 เสาสูง 1.24 จากหลังคาน ตาม calc)', '2. พื้นชั้นลอย คอนกรีตรวม 100 มม. บน metal deck (F4) ดู A-702', '2a. ลาน: ช่องว่างขอบ y 68.10 ถึงผนังจั่ว (0.35-0.40 ม.) ปิดด้วยแผ่นเหล็กลายกันลื่น PL4.5 เชื่อมขอบคาน + ขอบกันของตก (kickplate) สูง 0.10 ม. / ราว GR1-D ต่อถึงขอบ x 12.20 หลัง CW3',
                        '3. ลาน bouldering ซีเมนต์บอร์ด 20 มม. บนตงเหล็ก (F5) ดู S-402', '4. บันไดวน SP1, SP2 ดู A-501', '5. มิติแนว x อ้างอิงกริด B: ขอบลาน bouldering ด้านหลังห่างกริด B 4.66 ม. (กริด A-B 21.70 ม. ดู A-101)'], w=118)
    s.ref('A-702'); s.ref('S-402')
    return s

def dp_clamps(P):
    """R13-A4: DP-C support below the WC wall: clamps on stand-off arms off the court back post (SN_calc dp_branch.support, fallbacks = model post C042)."""
    ct = P['SN']['storm']['court']; dp = ct['dp']; sp_ = ct.get('dp_branch', {}).get('support'); sp_ = sp_ if isinstance(sp_, dict) else {}
    post = [m for m in P['members'] if m['id'] == 'C042'][0]; pc = sp_.get('post_at') or post['p0']
    hw = float(post['sec'].split('x')[0].replace('SHS', '')) / 2000                               # SHS half width (model)
    zf = P['site']['court']['z_d01']; z_top = sp_.get('wall_from', WC_SPEC['z0']); cc = sp_.get('cc_max', 1.50)
    zs = sp_.get('z_clamps') if isinstance(sp_.get('z_clamps'), list) and all(isinstance(v, (int, float)) for v in sp_.get('z_clamps')) else [round(zf + 0.32 + i * (z_top - 0.08 - zf - 0.32) / 2, 2) for i in range(3)]
    face = pc[1] + hw * (1 if dp[1] > pc[1] else -1)
    m_ = re.search(r'(L\d+x\d+x\d+)[^0-9]*?ยาว ([0-9.]+)', sp_.get('desc', ''))
    return dict(post=post['id'], sec=sp_.get('post', post['sec']), pc=pc, face=face, arm=round(abs(dp[1] - face), 3), z=zs, max=cc, dp=dp, wall=z_top,
                arm_sec=m_.group(1) if m_ else 'L50x50x5', arm_L=float(m_.group(2)) if m_ else 0.49, fix='U-bolt M10' if 'U-bolt' in sp_.get('desc', 'U-bolt') else 'ประกับรัด M10')

def dpc_note(P):
    """R13-A1: DP-C route text from SN_calc dp_branch (enters the CP-C south wall, no Y into the lateral)."""
    ct = P['SN']['storm']['court']; db = ct.get('dp_branch', {}); dp = ct['dp']; C = dp_clamps(P)
    return (f"ท่อลง DP-C Ø {ct.get('dp_nom', 100)} ที่ผิว WC ด้านคอร์ต x {dp[0]:.2f} (y {dp[1]:.2f}) แคลมป์ @ ≤ {C['max']:.2f} ม. ใต้ผนัง WC ยึดแขนยื่นจากเสา {C['post']} "
            f"ลงใต้พื้นคอร์ต ท่อ Ø {db.get('nom', 100)} ยาว {db.get('L', 0):.2f} ม. เข้าผนังด้านใต้ของบ่อ {db.get('into', 'CP-C')} ท้อง {db.get('inv_j', 0):+.2f} (A-702 D9 / A-601 D8 / SN-103)")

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
        ed = sorted([y0] + [v for sk in R['skylights'] if sk[0] < R['ridge_x'] and y0 < sk[1] < y1 for v in (sk[1], sk[3])] + [y1])
        gaps = [(ed[i], ed[i + 1]) for i in range(0, len(ed) - 1, 2) if not ed[i] < ym < ed[i + 1]]   # clear bands between skylights, not the slope-arrow band
        g0 = max(gaps, key=lambda g: g[1] - g[0])[0]
        q = V.P((R['ridge_x'] - 4.6, g0 + 0.6))           # zone label clear of the ridge, skylights and slope arrow
        s.mtext(q[0], q[1], [z['name'], f"ชายคา {lv(z['eave'])}", f"สัน {lv(z['ridge'])}", f"ขอบ parapet {lv(z['parapet'])}"], 2.0, lh=2.1, mask=True, kind='note')
    for b in R['skylights']:
        V.pline([(b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])], 'MED', True)
        V.line((b[0], b[1]), (b[2], b[3]), 'XTHIN'); V.line((b[0], b[3]), (b[2], b[1]), 'XTHIN')
    c = R['court']['box']; V.pline([(c[0], c[1]), (c[2], c[1]), (c[2], c[3]), (c[0], c[3])], 'MED', True)
    V.line((c[0], c[1]), (c[2], c[3]), 'THIN'); V.line((c[0], c[3]), (c[2], c[1]), 'THIN')
    q = V.P((-3.2, 93.0)); s.text(q[0], q[1], 'คอร์ตเปิดโล่ง', 2.0, ha='c', va='m', mask=True, kind='note')
    for r in P['SN']['rain']:
        for p in r['dps']:
            q = V.P(tuple(p)); s.circle(q, 1.2, 'MED')
    for r in of_rows(P):                                  # overflow scuppers through the parapet (A-601 D1 / D5)
        out = -1 if r['side'] == 'A' else 1
        for yy in r['locs']:
            a = V.P((r['x'] - out * 0.15, yy - 0.4)); b = V.P((r['x'] + out * 0.45, yy + 0.4))
            s.rect(min(a[0], b[0]), min(a[1], b[1]), abs(b[0] - a[0]), abs(b[1] - a[1]), 'MED', fillc='#000')
            q = V.P((r['x'] + out * 1.35, yy)); s.text(q[0], q[1], 'OF', 2.0, ha='c', va='m', mask=True, kind='note')
        for yy in r['rwh']:                               # rainwater head on the gutter side wall + overflow pipe to PL1
            a = V.P((-4.99 + 0.05, yy - 0.4)); b = V.P((-4.99 + 0.55, yy + 0.4))
            s.rect(min(a[0], b[0]), min(a[1], b[1]), abs(b[0] - a[0]), abs(b[1] - a[1]), 'MED')
            q = V.P((RWH_X, yy)); s.circle(q, 0.7, 'THIN', fillc='#000')
            q = V.P((r['x'] - 1.35, yy)); s.text(q[0], q[1], 'RWH', 2.0, ha='c', va='m', mask=True, kind='note')
    ct = P['SN']['storm']['court']                       # court-edge gutter on x -1.97 (roof falls into the court) + DP-C at the y 90.40 corner
    c = R['court']['box']; xg_ = -2.375; _guard_band(V, (xg_, c[1]), (xg_, c[3]))         # court-edge gutter x -2.30..-2.45 on the court face of WC (A-602 C1 / H1)
    q = V.P(tuple(ct['dp'])); s.circle(q, 1.2, 'MED')
    s.section_mark(V.P((-6.2, 93.0)), V.P((-0.6, 93.0)), 'C1', 'A-602')
    for yw in (c[1], c[3]): _guard_band(V, (c[0], yw), (c[2], yw))   # WG4 court side glazing (A-701 note 6)
    q = V.P((-3.4, c[3])); q2 = V.P((-3.4, c[3] + 2.2)); s.line(q, (q2[0], q2[1]), 'THIN'); tagc(s, q2, 'WG4', 'glazing')
    q = V.P((-3.4, c[1])); q2 = V.P((-3.4, c[1] - 2.2)); s.line(q, (q2[0], q2[1]), 'THIN'); tagc(s, q2, 'WG4', 'glazing')
    q = V.P((xg_, 92.0)); leader(s, q, (q[0] + 13, q[1] - 9.5), 'รางขอบคอร์ต 150 x 100 หน้า WC ลาดไป DP-C Ø 100 (A-601 D8, SN-103)', mask=True)
    s.view_title(26, 104, 'ผังหลังคา', '1:200', num='1'); s.north(330, 100, ang=-90); s.scale_bar(26, 92, 200)
    wg4_roof_detail(s, P)
    notes(s, 140, 104, ['หมายเหตุ', '1. ' + R['sheet'], '2. skylight 14 แถบ (กากบาท): ' + R['skylight']['spec'], '3. ' + R['gutter'] + ' ท่อลง (วงกลม) ดู SN-103',
                        '4. ' + R['parapet_cap'] + ' / flashing รอบ skylight ดู A-601 D3 / ขอบหลังคาชนผนังต่างระดับแนวเสา 4 และ parapet หน้าจั่วแนว 1 / 8: side flashing + counter flashing ดู A-601 D6 / ครอบสัน ดู A-601 D7 / รางน้ำ บ่อรับน้ำ ฐานรองราง ดู A-601 D1 / ขอบช่องเปิดคอร์ต y 90.40-95.60: ด้านใน (หลังคาลาดเข้า ขอบแผ่น x -2.30 เหนือผนัง WC ผิว x -2.26) รางน้ำ COLORBOND 150 x 100 (x -2.30..-2.45) ลาด 1:200 ไปมุม y 90.40 ' + dpc_note(P) + ' ด้าน y 90.40 / 95.60 (ขนานแนวลาด) และด้านหน้า x -4.99 พับครอบ flashing ขึ้นกรอบ WG4 / WG2', '5. ผนังช่วงต่างระดับแนวเสา 4 COLORBOND 0.47 มม. จากหลังคาต่ำถึง +16.40', '6. OF (สี่เหลี่ยมทึบ) = ช่องน้ำล้น 150 x 100 มม. ผ่าน parapet รวม ' + str(sum(len(v) for v in OF_LOC.values())) + ' ช่อง + RWH (สี่เหลี่ยมโปร่ง + จุดท่อลง) ' + str(sum(len(v) for v in OF_RWH.values())) + ' จุด ข้างทางลาด RP1 ท่อ Ø 100 ลงกระบะ PL1 ที่ x -4.60 / ท่อพ่นแนว A อยู่เหนือกระบะต้นไม้เท่านั้น / ท้องช่องสูงกว่าพื้นราง 50 มม. รับฝน ' + str(P['sanitary']['rain']['intensity_mm_h']) + ' มม./ชม. เต็มอัตรากรณีท่อลงตัน ดู A-601 D1 D5 และตาราง OF'], w=200)
    s.ref('SN-103'); s.ref('A-601')
    return s

def wg4_roof_detail(s, P):
    """R11-A01/A06: WG4 (court side glazing y 90.40, seen from the court) x -4.99..-2.26 = WC face, +4.20..+8.40, sloping transom on the
    court edge member R019 at the roof line, apron + counter flashing, court gutter stop-end, DP-C clear of the frame, corner jamb on post C042."""
    k = 1000 / 75; ox, oz = 32.0, 30.0; X = lambda x: ox + (x + 4.99) * k; Z = lambda z: oz + (z - 4.20) * k
    t5 = math.tan(math.radians(P['roof']['pitch_deg'])); zr = lambda x: 6.955 + (x + 4.99) * t5 + 0.075        # transom on R019 (SHS75 centre +6.955 at x -4.99)
    x0, x1 = -4.99, -2.26
    s.rect(X(x0), Z(4.20), (x1 - x0) * k, (8.40 - 4.20) * k, 'MED')
    xm = (x0 + x1) / 2
    s.line((X(xm), Z(4.20)), (X(xm), Z(zr(xm))), 'THIN'); s.line((X(xm), Z(zr(xm) + 0.05)), (X(xm), Z(8.40)), 'THIN')
    for dz in (0.0, 0.05): s.line((X(x0), Z(zr(x0) + dz)), (X(x1), Z(zr(x1) + dz)), 'THICK')              # sloping transom 50 deep
    s.line((X(x0), Z(zr(x0) + 0.17)), (X(x1), Z(zr(x1) + 0.17)), 'THIN')                                    # counter flashing line on the transom
    s.line((X(x0), Z(zr(x0) - 0.04)), (X(x1), Z(zr(x1) - 0.04)), 'HIDDEN')                                  # roof sheet behind (interior side)
    s.rect(X(-2.45), Z(7.37), 0.15 * k, 0.10 * k, 'MED', fillc='#000')                                       # court gutter stop-end at y 90.40
    for xx in (-2.43, -2.33): s.line((X(xx), Z(7.37)), (X(xx), Z(4.20)), 'THIN')                             # DP-C in front of the glass (court side y 90.75, R11-A15)
    s.line((X(x1), Z(4.20)), (X(x1), Z(8.40)), 'THICK')                                                       # corner jamb on post C042 / WC face
    s.dim((X(x0), Z(4.20)), (X(x1), Z(4.20)), -2.5, value=x1 - x0, chain='wg4w')
    s.dim((X(x0), Z(4.20)), (X(x0), Z(8.40)), -4.0, value=4.20, chain='wg4h')
    labels(s, [((X(x0 + 0.3), Z(8.40)), 'หัว +8.40 ใต้ครอบ flashing ขอบหลังคา'),
               ((X(-3.0), Z(zr(-3.0) + 0.17)), 'counter flashing บนตัวกรอบรับ ทับ flashing ข้างพับขึ้น 150'),
               ((X(-4.6), Z(zr(-4.6) + 0.03)), 'transom ลาดบน R019 +6.96 ถึง +7.18'),
               ((X(-2.40), Z(7.45)), 'stop-end รางขอบคอร์ต y 90.40 ซีล'),
               ((X(-2.38), Z(5.6)), f"DP-C Ø 100 (y {P['SN']['storm']['court']['dp'][1]:.2f}) ห่างกรอบ ≥ 40 มม."),
               ((X(x1), Z(4.8)), 'เสามุมบน C042 + flashing ฉากชน WC / girt G156 หยุด y 90.44 cleat PL8 2-M12')],
           80, 84, 30, w=58)
    s.view_title(26, 18, 'WG4 / หลังคา มองจากคอร์ต', '1:75', num='2')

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
        for g_, z_, t_ in ceil_zones(P, r):            # R24-A1: local ceiling zones (R03: under R21 +3.60 / ribbon C4 soffit +4.00), outline + level
            for pg_ in (getattr(g_, 'geoms', None) or [g_]):
                V.pline([tuple(c_) for c_ in pg_.exterior.coords][:-1], 'MED' if t_ == 'under' else 'THIN', True)
                lp_ = (pg_.bounds[2] - 0.75, (pg_.bounds[1] + pg_.bounds[3]) / 2) if t_ == 'under' else ((pg_.bounds[0] + pg_.bounds[2]) / 2, 93.0)
                q_ = V.P(lp_); s.text(q_[0], q_[1], f"{cc} {lv(z_)}" if t_ == 'under' else f"ท้องริบบิ้น C4 {lv(z_)}", 2.0, ha='c', va='m', bold=t_ == 'under', mask=True, kind='ceiling', rot=90 if t_ == 'under' else 0)
    g5 = g2_head(P)                                     # R25-A1: grid-5 bulkhead over G2-01 (head +3.60 to C1 +4.20) where no mezz beam is over the glass
    V.pline([(g5['x0'], g5['ye']), (g5['xu'], g5['ye']), (g5['xu'], g5['ye'] + 0.10), (g5['x0'], g5['ye'] + 0.10)], 'MED', True)
    for x_ in np.arange(g5['x0'] + 0.15, g5['xu'], 0.30): V.line((x_, g5['ye']), (x_ + 0.10, g5['ye'] + 0.10), 'XTHIN')
    leader(s, V.P((0.6, g5['ye'] + 0.05)), V.P((1.4, 100.3)), f"กล่องฝ้ายิปซัม {lv(g5['head'])} ถึงท้องริบบิ้น {lv(g5['zr'])} / C1 {lv(g5['top'])} เหนือ G2-01 (ข้อ 7)", mask=True)
    for st in P['stairs']:
        if st['id'] == 'SP2':
            V.circle(tuple(st['centre']), st['r'] + 0.20, 'MED'); q = V.P((st['centre'][0], st['centre'][1] - st['r'] - 0.75))     # R24-A1: label south of the opening (tongue east is the +3.60 zone)
            s.text(q[0], q[1], 'ช่องเปิดฝ้า SP2', 2.0, ha='c', va='m', mask=True, kind='note')
    c = P['roof']['court']['box']                       # C3 stops at the open-to-sky court (y 90.40 / 95.60): no soffit over the court (R9-A03)
    for y0_, y1_ in ((67.58, c[1]), (c[3], 117.63)): V.pline([(-4.99, y0_), (-4.00, y0_), (-4.00, y1_), (-4.99, y1_)], 'THIN', True)
    V.pline([(c[0], c[1]), (c[2], c[1]), (c[2], c[3]), (c[0], c[3])], 'MED', True)
    V.line((c[0], c[1]), (c[2], c[3]), 'XTHIN'); V.line((c[0], c[3]), (c[2], c[1]), 'XTHIN')
    q = V.P(((c[0] + c[2]) / 2, (c[1] + c[3]) / 2)); s.text(q[0], q[1], 'คอร์ตโล่ง', 2.0, ha='c', va='m', mask=True, kind='note')
    q = V.P((-3.0, 76.0)); s.text(q[0], q[1], 'C4 ริบบิ้น (A-602)', 2.0, ha='c', va='m', bold=True, mask=True, kind='ceiling'); s.tag('ceiling', 'C4')
    q = V.P((-4.40, 101.0)); s.text(q[0], q[1], 'C3 +4.20 (A-602)', 2.0, ha='c', va='m', bold=True, mask=True, kind='ceiling'); s.tag('ceiling', 'C3')
    s.ref('A-602')
    s.view_title(26, 104, 'ผังฝ้าเพดาน (มองขึ้น)', '1:200', num='1'); s.north(330, 100, ang=-90); s.scale_bar(26, 92, 200)
    notes(s, 140, 104, ['หมายเหตุ', '1. รหัสฝ้า + ระดับใต้ฝ้า (จากถนน ±0.00) รายละเอียดวัสดุดู A-702', '2. เส้นบาง = ทิศทางโครงคร่าวฝ้าหลัก @ 0.50 ม.',
                        '3. ช่องเปิดตรวจซ่อมฝ้า 0.60 x 0.60 ม. ห้องละ 1 จุด เหนือแนวท่อ', '4. ตำแหน่งดวงโคมดู E-201 / E-202 (ไม่แสดงซ้ำในแผ่นนี้)',
                        '5. C0 = ไม่มีฝ้า โครงหลังคาเปลือย ฉนวน PU ใต้แผ่นหลังคา', '6. ห้องเล็กแสดงเฉพาะรหัสฝ้า ระดับดู A-702',
                        (lambda r3, sp, cz: f"7. ฝ้า R03 (R24-A1): C1 {lv(ceil_z_at(P, r3, (0.8, 90.2)))} สุทธิ {r3['h']:.2f} ม. ≥ 3.00 (ห้องร้านค้า) ไม่อยู่ใต้ชั้นลอย ใต้หลังคาต่ำ = แนวฝ้าชายคา C3 / หัวแผ่น WL5 +4.20 / เฉพาะส่วนใต้ชั้นลอย R21 (ลิ้น SP2 x {cz['under'][0].bounds[0]:.2f}-{cz['under'][0].bounds[2]:.2f} y {cz['under'][0].bounds[1]:.2f}-{cz['under'][0].bounds[3]:.2f} เส้นหนา) C1 {lv(cz['under'][1])} ใต้ BR_B (ท้องคาน +3.72) ขอบต่างระดับ {lv(cz['under'][1])}/{lv(ceil_z_at(P, r3, (0.8, 90.2)))} แนว y {cz['under'][0].bounds[1]:.2f} ปิดยิปซัมหุ้มคาน BR_B / แถบริบบิ้น C4 ผ่านภายในเหนือแนวกระจก (เส้นบาง) x {cz['rib'][0].bounds[0]:.2f} ถึง {cz['rib'][0].bounds[2]:.2f} ท้องริบบิ้น {lv(cz['rib'][1])} ต่ำกว่าฝ้า {ceil_z_at(P, r3, (0.8, 90.2)) - cz['rib'][1]:.2f} ฝ้าชนข้างริบบิ้น / หัวกระจก G1 และประตู D01 +3.60 เหนือหัวถึงท้องริบบิ้นบุยิปซัมด้านใน / ขอบฝ้าด้าน R08 (x 6.21) ปิดยิปซัมหุ้มคานขอบชั้นลอย CM_J (ท้อง +3.69) ถึง +4.20 / ด้านกริด 4 (y 88.45) เปิดสู่ R01 ปิดขอบด้วยเหล็กฉากขอบ / " + (lambda g: f"ด้านกริด 5 (y {g['ye']:.2f}) ชน R12 ตามกระจก G2-01: x {g['x0']:.2f} ถึง {g['xu']:.2f} ไม่มีคานชั้นลอยเหนือ หัวกระจก {lv(g['head'])} U-channel ใต้คานหัว G2-HD SHS100x100x3.2 x -1.95..2.04 ในผิวใน G1 (ยึดเสา C021 / C040 S-401 รูป 2) + กล่องฝ้ายิปซัม 2 หน้า โครง C-stud (เส้นหนา): x {g['x0']:.2f}..{g['xr']:.2f} ถึงท้องริบบิ้น {lv(g['zr'])} / x {g['xr']:.2f}..{g['xu']:.2f} ถึง C1 {lv(g['top'])} ขั้นปิดด้วยผิวข้างในริบบิ้น / x {g['xu']:.2f}..{g['x1']:.2f} ชนฝ้าลิ้น (A-701 G2) / ")(g2_head(P)) + f"R08 +3.40 / R04 R06 R07 R09 R10 R11 +3.20 (ท่อน้ำ +3.30 เหนือฝ้า ใต้ท้องคานต่ำสุด CM_K1 +3.46) / ช่องเปิดฝ้ารอบบันไดวน SP2 รัศมี {sp['r'] + 0.20:.2f} ม. ขอบโครงซีไลน์ปิดขอบ ทาสี (ระยะศีรษะผ่านช่องเปิด ไม่น้อยกว่า 2.00 ม.)")(*(lambda r3: (r3, next(x for x in P['stairs'] if x['id'] == 'SP2'), {t_: (g_, z_) for g_, z_, t_ in ceil_zones(P, r3)}))(next(x for x in P['rooms'] if x['id'] == 'R03'))),
                        '8. คอร์ตทางเข้า x -4.99 ถึง -1.97 y 90.40-95.60 (กากบาท) เปิดโล่งถึงฟ้า ไม่มีฝ้า C3: ฝ้า C3 หยุดที่ y 90.40 / 95.60 ปิดขอบด้วยเหล็กฉากขอบ + ครอบ COLORBOND ใต้ราง WG4 / ด้านใน เหนือ +4.20 ปิดด้วยผนัง WC ผิว x -2.26 y 90.40-95.54 (หยุดที่ผิวเสา SHS125) ถึงใต้หลังคา (A-701 / A-602 C1)'], w=200)
    s.ref('A-702'); s.ref('E-201'); s.ref('E-202'); s.ref('A-701')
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

WG2_PANELS = [            # gable / clerestory glazing WG2 as drawn (x or y range, sill, head, bays, rows); BOQ 08.03 lists 96.3 m2
    dict(face='E3', a=(9.73, 14.61), z=(1.00, 5.50), nx=4, nz=3),
    dict(face='E3', a=(12.53, 14.61), z=(5.50, 11.40), nx=2, nz=4),
    dict(face='E4', a=(-1.97, 6.01), z=(1.00, 3.40), nx=7, nz=2),
    dict(face='E1', a=(90.40, 95.50), z=(4.20, 7.40), nx=4, nz=2),
]

def wg2_draw(s, V, face, pt):
    """WG2 panels of one face: frame MED, mullions / transoms THIN. pt(a, z) -> 3D point."""
    for w in WG2_PANELS:
        if w['face'] != face: continue
        (a0, a1), (z0, z1) = w['a'], w['z']
        V.pline([pt(a0, z0), pt(a1, z0), pt(a1, z1), pt(a0, z1)], 'MED', True)
        for i in range(1, w['nx']): a = a0 + (a1 - a0) * i / w['nx']; V.line(pt(a, z0), pt(a, z1), 'THIN')
        for j in range(1, w['nz']): z = z0 + (z1 - z0) * j / w['nz']; V.line(pt(a0, z), pt(a1, z), 'THIN')

def wg2_rows():
    out = []
    for w in WG2_PANELS:
        b = abs(w['a'][1] - w['a'][0]); h = w['z'][1] - w['z'][0]
        out.append([w['face'], f'{b:.2f} x {h:.2f}', f"{lv(w['z'][0])} / {lv(w['z'][1])}", f"{w['nx']} x {b / w['nx']:.2f}", f"{w['nz']} x {h / w['nz']:.2f}", f'{b * h:.2f}'])
    return out

def dp_elev(s, V, P, side, xdp, front):
    """Downpipes seen on the long elevations: solid where outside the skin, hidden where behind it."""
    for r in P['SN']['rain']:
        if r['side'] != side: continue
        ze = P['levels']['eave_hi' if 'สูง' in r['face'] else 'eave_lo']['z']
        for x, y in r['dps']:
            zb = 1.00 if front else 0.20
            for dy in (-0.06, 0.06):                   # pipe drawn as two lines so it reads beside the grid line
                if front and x > -5.0:                 # inside the front skin: hidden down to the walkway soffit, visible below
                    V.line((xdp, y + dy, ze), (xdp, y + dy, 4.20), 'HIDDEN'); V.line((xdp, y + dy, 4.20), (xdp, y + dy, zb), 'MED')
                else:
                    V.line((xdp, y + dy, ze), (xdp, y + dy, zb), 'MED')
            s.tag('dp', 'DP')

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
    wg2_draw(s, V, 'E1', lambda a, z: (-4.99, a, z))
    dp_elev(s, V, P, 'A', -5.29, True)
    for (pa, pb) in GR_WALK:                           # GR1-W guard at the court opening and walkway ends (A-502)
        ya, yb = pa[1], pb[1]
        V.line((-5.6, ya, 2.10), (-5.6, yb, 2.10), 'MED'); V.line((-5.6, ya, 1.10), (-5.6, yb, 1.10), 'THIN')
        for yy in np.linspace(ya, yb, max(2, int(abs(yb - ya) / 1.3) + 2)): V.line((-5.6, yy, 1.0), (-5.6, yy, 2.10), 'THIN')
    leader(s, V.P((-5.6, 91.0, 2.10)), (V.P((-5.6, 91.0, 2.10))[0] + 10, V.P((0, 0, 3.0))[1]), 'GR1-W 1.10 (A-502)', mask=True)
    q = V.P((-5.29, 110.65, 5.6)); leader(s, q, (q[0] - 8, q[1] + 4), 'DP Ø 100 (SN-103)', ha='r', mask=True)
    tagc(s, V.P((-4.99, 101.0, 2.3)), 'WG1', 'glazing'); tagc(s, V.P((-4.99, 93.0, 5.8)), 'WG2', 'glazing')
    pa, pb = V.P((-4.99, 95.50, 4.20)), V.P((-4.99, 95.50, 7.40)); s.dim(pa, pb, -3.0, value=3.20)
    for yw, dy in ((95.60, 1.7), (90.40, -1.1)):          # WG4: court side glazing y 90.40 / 95.60 seen edge-on, sill +4.20 head +8.40 (A-701 note 6)
        V.line((-4.99, yw, 4.20), (-4.99, yw, 8.40), 'THICK')
        q = V.P((-4.99, yw + dy, 4.85)); tagc(s, q, 'WG4', 'glazing'); s.line((q[0] + (3.0 if dy > 0 else -3.0), q[1]), V.P((-4.99, yw, 4.85)), 'THIN')
    q = V.P((-4.99, 87.9, 9.2)); s.text(q[0], q[1], 'WG4 ข้างคอร์ต y 90.40 / 95.60 x -4.99 ถึง -2.26 ธรณี +4.20 หัว +8.40 (A-103 รูป 2)', 2.0, ha='l', va='b', mask=True, kind='note')
    s.view_title(30, 166, 'รูปด้าน E1 ด้านหน้า (ถนนกาญจนวนิช)', '1:200', num='E1')
    V2 = View(s, 34, 72, 200, w0=(66.4, -0.6), axes=('y', 'z'))
    D.mesh_draw(s, V2, 0, 16.95, ARCH, LAYM_E)
    ground(s, V2, (17.01, 66.6), (17.01, 118.6), 0.2)
    grid_v(s, V2, list(gy.keys()), [(17.01, v) for v in gy.values()])
    elev_levels(s, V2, 296, ['site', 'eave_lo', 'parapet_lo', 'eave_hi', 'parapet_hi'], P=P)
    dp_elev(s, V2, P, 'B', 17.5, False)
    q = V2.P((17.5, 100.75, 2.6)); leader(s, q, (q[0] + 6, q[1] + 5), 'DP Ø 100 ลงรางยู (SN-103)', mask=True)
    # R11-A09: wall-B penetrations (wet rooms behind lining W4): EF through-wall fans +2.95, R07 duct hood, water main sleeve, vent stack to +8.70
    for y_, _ in W4_EF: V2.pline([(17.01, y_ - 0.15, 2.80), (17.01, y_ + 0.15, 2.80), (17.01, y_ + 0.15, 3.10), (17.01, y_ - 0.15, 3.10)], 'MED', True)
    q = V2.P((17.01, 91.30, 3.45)); s.circle(q, 0.25, 'MED'); q = V2.P((17.01, 89.65, 3.30)); s.circle(q, 0.25, 'MED')
    V2.line((17.01, 93.60, 3.46), (17.01, 93.60, 8.70), 'MED')
    for (y_, z_), t_, zt in (((W4_EF[3][0], 3.10), 'EF 5 จุด (กรอบ 0.30) ศก. +2.95 บานเกล็ดกันฝน + กันลมย้อน (E-201)', 12.2),
                             ((91.30, 3.45), 'ท่อลม R07 Ø 100 +3.45 + ฝาครอบ (E-201)', 10.6),
                             ((89.65, 3.30), 'ปลอกท่อประปาเข้า +3.30 (SN-101)', 9.0),
                             ((93.60, 8.70), 'ท่ออากาศ (vent) y 93.60 ถึง +8.70 (SN-102)', 13.8)):
        q = V2.P((17.01, y_, z_)); q1 = V2.P((17.01, 97.8, zt)); leader(s, q, q1, t_, mask=True)
    # R11-A12: conduit exits through wall B (E-301 note 8) + outdoor strut on the cladding, brackets into the girt below (values from E_calc)
    SB = strut_b(P); key = {'L21': 'PUMP', 'L23': 'BLW', 'L22': 'EFP', 'AP-1': 'AL'}
    for nm, y_, z_ in SB['ex']:
        s.circle(V2.P((17.01, y_, z_)), 0.3, 'MED')
        k_ = key[nm]; zs_ = SB['z'][k_]; yd_ = SB['drop'][k_]
        V2.pline([(SB['x'], y_, z_ - 0.05), (SB['x'], y_, zs_), (SB['x'], yd_, zs_), (SB['x'], yd_, 0.2)], 'THIN')
    for y_ in SB['ys']: V2.line((SB['x'], y_, SB['zg']), (SB['x'], y_, max(SB['z'].values()) + 0.05), 'MED')
    zl_ = ' / '.join(f"+{z_:.2f}" for z_ in sorted(SB['z'].values()))
    ex_ = ' / '.join(f"{nm} y {y_:.2f} +{z_:.2f}" for nm, y_, z_ in SB['ex'])
    q = V2.P((17.01, SB['ex'][-1][1], SB['ex'][-1][2])); q1 = V2.P((17.01, 86.6, 6.10)); s.line(q, q1, 'THIN'); s.circle(q, 0.5, 'THIN', fillc='#000')
    s.mtext(q1[0] - 1.0, q1[1] + 1.0, s.wrap(f"ท่อร้อยสายผ่านผนัง B {len(SB['ex'])} จุด ระหว่าง girt +{SB['gb'][0]:.2f} / +{SB['gb'][1]:.2f}: {ex_} (E-301 ข้อ 8) ปลอก + ซีล ดูข้อ 7", 96), 2.0, lh=2.4, ha='r', kind='note', mask=True)
    q = V2.P((17.01, SB['ys'][2], SB['zg'])); q1 = V2.P((17.01, 86.6, 2.90)); s.line(q, q1, 'THIN'); s.circle(q, 0.5, 'THIN', fillc='#000')
    s.mtext(q1[0] - 1.0, q1[1] + 1.0, s.wrap(f"strut 41x41 x {SB['x']:.2f} y {SB['y0']:.2f}-{SB['y1']:.2f} ท่อ {zl_} ยึด girt +{SB['zg']:.2f} ด้วยฉากยื่น ≥ 100 มม. {SB['nb']} จุด @ ≤ 1.50 ม. สกรูปลายสว่าน 2 ตัว + แหวน EPDM (S-202 ข้อ 6) ลงดินที่ y " + ' / '.join(f"{v:.2f}" for v in sorted(set(SB['drop'].values()))), 96), 2.0, lh=2.4, ha='r', kind='note', mask=True)
    s.view_title(30, 52, 'รูปด้าน E2 ด้านหลัง', '1:200', num='E2')
    notes(s, 150, 52, ['วัสดุ', '1. ผนัง COLORBOND ขาว 0.47 มม. + PU 25 มม. (G: โซนผา/Edge ตาม BOQ 07.73-07.74)', '2. parapet และหน้าจั่วเหนือหลังคา ZINCALUME 0.42 มม.',
                       '3. กระจก WG1-WG4 ประตู D01 D02 ดูตาราง A-701 / WG2 เหนือทางเข้า 5.10 x 3.20 ม. +4.20 ถึง +7.40', '4. รายละเอียดขอบหลังคา รางน้ำ ช่องน้ำล้น OF ฐานผนัง ดู A-601',
                       '5. DP = ท่อลง Ø 100 มม. ตำแหน่งตามผังหลังคา A-103 / ด้านหน้า DP ที่กริด 7, 8 อยู่หลังผิวอาคาร (เส้นประ) เห็นใต้ฝ้า +4.20',
                       '6. GR1-W ราวกันตก 1.10 ม. ที่ช่องคอร์ตและปลายทางเดินหน้า ดู A-502',
                       '7. ช่องทะลุผนัง B (ท่อร้อยสาย ปลอกประปา ท่อลม EF): เจาะพอดีท่อ ห่าง girt ≥ 50 มม. ห้ามตัด girt / ปลอกยาง EPDM (pipe flashing boot) ยึด rivet บนลอนแผ่น',
                       '   + ซีลกันน้ำ MS polymer รอบท่อทั้งสองหน้า อุด PU รอบปลอก / ท่อลาดออกนอก / สกรูฉากยึด strut แหวนยาง EPDM ทุกตัว (A-701 ข้อ 9)'])
    s.ref('A-701'); s.ref('A-601'); s.ref('E-301'); s.scale_bar(30, 36, 200)
    return s

def a202(P):
    s = Sheet('A-202', 'รูปด้าน E3 (ทิศใต้) และ E4 (ทิศเหนือ)', 'A', '1:200')
    gx = P['gx']
    V = View(s, 40, 182, 200, w0=(-8.0, -0.6), axes=('x', 'z'))
    D.mesh_draw(s, V, 1, 67.62, ARCH, LAYM_E)
    ground(s, V, (-7.5, 67.58), (18.5, 67.58), 0.2)
    grid_v(s, V, ['A', 'B'], [(v, 67.58) for v in gx.values()])
    elev_levels(s, V, 182, ['ffl', 'deck', 'eave_hi', 'parapet_hi'], P=P)
    D.level_mark(s, V.P((-6.6, 67.58, 0.2)), 'ลาน +0.20', left=True)
    wg2_draw(s, V, 'E3', lambda a, z: (a, 67.58, z))
    for zz, xx in ((11.40, 12.53), (5.50, 9.73)):
        q = V.P((xx, 67.58, zz)); s.text(q[0] - 1.0, q[1] - 0.2, lv(zz), 2.0, ha='r', va='t', mask=True, kind='level')
    pa, pb, pc = V.P((9.73, 67.58, 1.0)), V.P((12.53, 67.58, 1.0)), V.P((14.61, 67.58, 1.0))
    pA, pB = V.P((gx['A'], 67.58, 1.0)), V.P((gx['B'], 67.58, 1.0))          # WG2 set-out from grids A / B
    s.dim(pA, pa, -13.0, value=round(9.73 - gx['A'], 2), chain='wg2e3'); s.dim(pa, pb, -13.0, value=2.80, chain='wg2e3'); s.dim(pb, pc, -13.0, value=2.08, chain='wg2e3'); s.dim(pc, pB, -13.0, value=round(gx['B'] - 14.61, 2), chain='wg2e3')
    s.dim(V.P((14.61, 67.58, 1.0)), V.P((14.61, 67.58, 5.50)), 15.0, value=4.50); s.dim(V.P((14.61, 67.58, 5.50)), V.P((14.61, 67.58, 11.40)), 15.0, value=5.90)
    q = V.P((2.0, 67.58, 3.40)); s.text(q[0], q[1] + 1.0, '+3.40 รอยต่อแผ่นผนังบน girt (S-201)', 2.0, ha='c', va='b', mask=True, kind='note')
    V.line((-4.0, 67.58, 2.10), (-1.97, 67.58, 2.10), 'MED'); V.line((-4.0, 67.58, 1.0), (-1.97, 67.58, 1.0), 'THICK')
    for xx in (-4.0, -2.98, -1.97): V.line((xx, 67.58, 1.0), (xx, 67.58, 2.10), 'THIN')
    zs1 = [r for r in glass_heads(P) if abs(r['y'] - P['gy']['1']) < 0.01][0]['soffit']      # ribbon soffit from the A-602 table (same source)
    q = V.P((-3.0, 67.58, zs1)); leader(s, q, (q[0] - 4, q[1] + 9), f'ริบบิ้น C4 ท้อง {lv(zs1)} (A-602)', ha='r', mask=True)
    q = V.P((-4.0, 67.58, 2.10)); leader(s, q, (q[0] - 4, q[1] + 3), 'GR1-W ปลายทางเดิน +1.00', ha='r', mask=True)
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
    D.level_mark(s, V2.P((17.9, 117.63, 0.2)), 'ลาน +0.20', left=True)
    wg2_draw(s, V2, 'E4', lambda a, z: (a, 117.63, z))
    s.dim(V2.P((gx['B'], 117.63, 0.2)), V2.P((6.01, 117.63, 0.2)), -5.0, value=round(gx['B'] - 6.01, 2), chain='wg2e4'); s.dim(V2.P((6.01, 117.63, 0.2)), V2.P((-1.97, 117.63, 0.2)), -5.0, value=7.98, chain='wg2e4'); s.dim(V2.P((-1.97, 117.63, 0.2)), V2.P((gx['A'], 117.63, 0.2)), -5.0, value=round(-1.97 - gx['A'], 2), chain='wg2e4'); s.dim(V2.P((6.01, 117.63, 1.0)), V2.P((6.01, 117.63, 3.40)), -4.0, value=2.40)
    q = V2.P((9.0, 117.63, 3.40)); s.text(q[0], q[1] + 1.0, '+3.40 รอยต่อแผ่นผนัง', 2.0, ha='c', va='b', mask=True, kind='note')
    V2.line((-4.0, 117.63, 2.10), (-1.97, 117.63, 2.10), 'MED'); V2.line((-4.0, 117.63, 1.0), (-1.97, 117.63, 1.0), 'THICK')
    for xx in (-4.0, -2.98, -1.97): V2.line((xx, 117.63, 1.0), (xx, 117.63, 2.10), 'THIN')
    q = V2.P((-4.0, 117.63, 2.10)); leader(s, q, (q[0] + 4, q[1] + 3), 'GR1-W ปลายทางเดิน +1.00', mask=True)
    zs8 = [r for r in glass_heads(P) if abs(r['y'] - P['gy']['8']) < 0.01][0]['soffit']
    q = V2.P((-3.0, 117.63, zs8)); leader(s, q, (q[0] + 4, q[1] + 9), f'ริบบิ้น C4 ท้อง {lv(zs8)} (A-602)', mask=True)
    s.view_title(36, 50, 'รูปด้าน E4 ทิศเหนือ (Edge)', '1:200', num='E4')
    tagc(s, V.P((11.1, 67.58, 3.0)), 'WG2', 'glazing'); tagc(s, V2.P((4.3, 117.63, 2.2)), 'WG2', 'glazing')
    notes(s, 230, 260, ['วัสดุ', '1. ผนังหน้าจั่ว COLORBOND ขาว 0.47 มม. บน girt C200 / wind post (S-201)', '2. กระจกหน้าจั่ว WG2 ตาม A-701: กระจกลามิเนตเทมเปอร์ 6+6 มม. กรอบอลูมิเนียม ฝังรับ girt / wind post ตั้งเสาแบ่ง (mullion) ≤ 1.25 ม. คานแบ่ง (transom) ≤ 1.50 ม. ตรงแนว girt',
                       '3. ขอบหัวผนังครอบ ZINCALUME 0.42 มม. ดู A-601', '4. ธรณีกระจก WG2 ที่ +1.00 ใช้ subsill ขอบตั้ง 30 มม. + weep ตาม A-601 D4'], w=110)
    s.text(230, 214, 'ตารางกระจก WG2 (ตามที่เขียน)', 2.2, bold=True, kind='title')
    rw = wg2_rows(); tot = sum(float(r[-1]) for r in rw)
    yb = s.table(230, 211, [('รูปด้าน', 14, 'c'), ('กว้าง x สูง ม.', 24, 'c'), ('ธรณี / หัว', 24, 'c'), ('mullion', 18, 'c'), ('transom', 18, 'c'), ('ม.²', 14, 'c')], rw + [['รวม', '', '', '', '', f'{tot:.2f}']], h=2.0)
    s.para(230, yb - 3, f'BOQ 08.03 ระบุ WG2 96.3 ม.² / ที่เขียนในแบบ {tot:.2f} ม.² ส่วนต่างให้ผู้รับจ้างวัดจริงและยืนยันก่อนสั่งผลิต (บันทึกใน BOQ_DIFF)', 110, 2.0, kind='note')
    s.ref('S-201'); s.ref('A-701'); s.ref('A-601'); s.scale_bar(230, 120, 200)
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

def ceil_zones(P, r):
    """R24-A1: local ceiling zones of a room with a ceiling (same basis as calc_e.ceil_zones): 'under' = room ∩ mezz footprint at FFL + h_under
    (R03: SP2 tongue under R21, C1 +3.60 under BR_B +3.72); 'rib' = ribbon C4 band where it runs inside the room, at its clad soffit
    (RIB_E axis - beam_h/2 - frame - skin) when that is below the main ceiling. Returns [(Polygon, z, tag)]."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    if not isinstance(r.get('h'), (int, float)) or r['level'] != 'ffl': return []
    ffl = P['levels']['ffl']['z']; c = ffl - (0.02 if r['fin'][0] == 'F2' else 0.0) + r['h']; pg = Polygon(r['poly']); out = []
    if isinstance(r.get('h_under'), (int, float)):
        u = pg.intersection(unary_union([Polygon(m['poly']) for m in P['rooms'] if m['level'] == 'mezz']))
        if u.area > 0.5: out.append((u, round(ffl + r['h_under'], 2), 'under'))
    L_, R_, zs = [], [], []; e_ = RIB_T['beam_b'] / 2 + RIB_T['frame'] + RIB_T['skin']
    for y in np.linspace(pg.bounds[1], pg.bounds[3], 41):
        try: xo, xi, zr = rib_xz(P, y)
        except Exception: continue
        if abs(xi - xo) < 0.2: continue
        L_.append((xo - e_, y)); R_.append((xi + e_, y)); zs.append(zr - RIB_T['beam_h'] / 2 - RIB_T['frame'] - RIB_T['skin'])
    if len(L_) > 2:
        rb = Polygon(L_ + R_[::-1]).buffer(0).intersection(pg)
        if out: rb = rb.difference(out[0][0])
        if rb.area > 0.5 and min(zs) < c - 0.05: out.append((rb, round(min(zs), 2), 'rib'))
    return out

def ceil_geom(P, r):
    """[(geometry, z, tag)] of a room's ceiling: local zones + the main ceiling, all less the ceiling openings around the spiral stairs (r + 0.20)."""
    from shapely.geometry import Polygon, Point
    from shapely.ops import unary_union
    ffl = P['levels']['ffl']['z']; c = ffl - (0.02 if r['fin'][0] == 'F2' else 0.0) + r['h']
    holes = unary_union([Point(*st['centre']).buffer(st['r'] + 0.20, 64) for st in P['stairs'] if 'centre' in st and r['level'] in (st['from'], st['to'])] or [Polygon()])
    zs = ceil_zones(P, r); main = Polygon(r['poly']).difference(unary_union([g for g, _, _ in zs] or [Polygon()]))
    return [(g.difference(holes), z, t) for g, z, t in zs] + [(main.difference(holes), round(c, 2), 'main')]

def ceil_z_at(P, r, p):
    """ceiling level over plan point p of room r (local zone, else main); openings ignored."""
    from shapely.geometry import Point
    for g, z, _ in ceil_zones(P, r):
        if g.buffer(1e-6).contains(Point(p)): return z
    return round(P['levels']['ffl']['z'] - (0.02 if r['fin'][0] == 'F2' else 0.0) + r['h'], 2)

def g2_head(P):
    """R25-A1: head of the G2-01 / WG3 glass partition on grid 5 (option b): glass head = R03 tongue ceiling (+3.60), gypsum bulkhead from the head up to
    the R03 C1 main ceiling (+4.20) where no mezzanine beam is over the glass (x from the glass end to the tongue edge x 2.10, B062 starts there)."""
    w = next(w for w in P['walls'] if w['id'] == 'G2-01'); r3 = next(r for r in P['rooms'] if r['id'] == 'R03'); cz = {t_: (g_, z_) for g_, z_, t_ in ceil_zones(P, r3)}
    xs = sorted((w['a'][0], w['b'][0])); xu = cz['under'][0].bounds[0]; y = w['a'][1]
    zh = cz['under'][1]; zc = ceil_z_at(P, r3, ((xs[0] + xu) / 2, r3['poly'][2][1] - 0.05))
    # R27-A1: over the clad ribbon box (ceil_zones 'rib', gypsum-wrapped, soffit +4.00) the bulkhead stops at the ribbon soffit; beyond its inner side
    # skin it runs to C1. Two parts along the glass line, step closed by the ribbon inner side skin.
    # ceil_zones samples the band at 41 rows (last one short of the room edge), so the inner edge is taken on the glass line with the same
    # ceil_zones formula (rib_xz + half beam + frame + skin); the soffit level is the 'rib' zone level
    _, xi_, _ = rib_xz(P, r3['poly'][2][1] - 0.05); zr = float(cz['rib'][1])                  # last ribbon row inside R03 (y 97.45, edge beam B041)
    xr = round(min(max(xi_ + RIB_T['beam_b'] / 2 + RIB_T['frame'] + RIB_T['skin'], xs[0]), xu), 2)
    assert abs(xr - cz['rib'][0].bounds[2]) < 0.05, (xr, cz['rib'][0].bounds)
    parts = [dict(x=(xs[0], xr), top=zr, tag='rib'), dict(x=(xr, xu), top=zc, tag='c1')]
    parts = [q for q in parts if q['x'][1] - q['x'][0] > 0.01]
    area = round(sum(2 * (q['x'][1] - q['x'][0]) * (q['top'] - zh) for q in parts), 1)          # gypsum both faces
    return dict(x0=xs[0], x1=xs[1], xu=xu, y=y, ye=r3['poly'][2][1], head=zh, top=zc, h=round(zh - P['levels']['ffl']['z'], 2), L=round(xs[1] - xs[0], 2),
                bh=round(zc - zh, 2), area=round((xs[1] - xs[0]) * (zh - P['levels']['ffl']['z']), 2), xr=xr, zr=zr, parts=parts, bk_area=area)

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
                from shapely.geometry import LineString
                pp = (lambda u: (u, val)) if axis == 1 else (lambda u: (val, u)); cl = LineString([pp(a), pp(b)])
                for g_, z_, _ in ceil_geom(P, r):                      # R24-A1: split ceilings (R03 +4.20 / +3.60 under R21 / ribbon soffit), stair openings left open
                    x_ = g_.intersection(cl)
                    for sg in (getattr(x_, 'geoms', None) or [x_]):
                        if sg.is_empty or sg.length < 0.02: continue
                        cs = list(sg.coords); u0, u1 = sorted((c_[0] if axis == 1 else c_[1]) for c_ in (cs[0], cs[-1]))
                        V.line(pt(u0, z_), pt(u1, z_), 'MED')
                if label and b - a > 2.0 and axis == 1:
                    q = V.P(pt((a + b) / 2, lvz['ffl'] + 1.3)); s.text(q[0], q[1], r['id'], 2.0, ha='c', va='m', bold=True, mask=True, kind='room')
                    q = V.P(pt((a + b) / 2, zc)); s.text(q[0], q[1] - 1.0, f"ฝ้า {r['fin'][2]} {D.fmt_lv(zc)}", 2.0, ha='c', va='t', mask=True, kind='note')
                for e in (a, b):
                    ze = ceil_z_at(P, r, pp(e + (0.05 if e == a else -0.05)))
                    if env[0] < e < env[1]: walls[round(e, 2)] = max(walls.get(round(e, 2), 0), ze)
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
    q = V.P((w[0] + 0.1, val, z + 0.35)); s.text(q[0], q[1], 'ทางเดิน +1.00', 2.0, ha='l', va='b', mask=True, kind='note')

def foundation_schematic(s, V, y, P):
    for f in P['footings']:
        if abs(f['y'] - y) > 0.3 or f['kind'] != 'main': continue
        L, B, Dd = f['cap']; top = -0.25
        x = f['x']; V.pline([(x - L / 2, y, top), (x + L / 2, y, top), (x + L / 2, y, top - Dd), (x - L / 2, y, top - Dd)], 'HIDDEN', True)

def guard_cut(s, V, P, axis, val, label=True):
    """Mezzanine GR1 where a guard run crosses the section plane: post 1.10 m from the floor + top rail cap (like the deck guard of R31)."""
    zf = P['levels']['mezz']['z']; runs = []
    for m in P['members']:
        ro = m['role']
        if 'guard' in ro and not any(k in ro for k in ('infill', 'post', 'bottom')) and m['p0'][2] < 6.0: runs.append((m['p0'][:2], m['p1'][:2]))
    runs += [(a, b) for a, b in GR_ADD]
    pt = (lambda u, z: (u, val, z)) if axis == 1 else (lambda u, z: (val, u, z))
    done = []
    for a, b in runs:
        k = 1 if axis == 1 else 0; c0, c1 = a[k], b[k]
        if (c0 - val) * (c1 - val) > 0 or abs(c1 - c0) < 1e-6: continue
        f = (val - c0) / (c1 - c0); u = (a[0] + f * (b[0] - a[0])) if axis == 1 else (a[1] + f * (b[1] - a[1]))
        if any(abs(u - d) < 0.05 for d in done): continue
        done.append(u)
        V.pline([pt(u - 0.025, zf), pt(u + 0.025, zf), pt(u + 0.025, zf + 1.10), pt(u - 0.025, zf + 1.10)], 'MED', True)
        V.line(pt(u - 0.12, zf + 1.10), pt(u + 0.12, zf + 1.10), 'THICK'); V.line(pt(u - 0.08, zf + 0.10), pt(u + 0.08, zf + 0.10), 'MED')
    if label and done:
        u = max(done); q = V.P(pt(u, zf + 1.10))
        leader(s, q, (q[0] - 9, q[1] + 7), 'GR1 สูง 1.10 (A-501)', ha='r', mask=True)
    return done

def front_zone(s, V, P, y):
    """Front band x -5.59 .. -1.92 drawn explicitly so the sections agree with A-602 / A-502: G1 glass + head, composite panel, soffit C3 +4.20,
    ribbon C4, walkway, planter (y 80) or ST2 as built (S_calc risers / tread, y 100)."""
    ffl, site = P['levels']['ffl']['z'], P['levels']['site']['z']
    box = lambda x0, x1, z0, z1, lay='MED': V.pline([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], lay, True)
    nom = ffl + 2.60; hd = nom
    try:
        xo, xi, zr = rib_xz(P, y); bh, bb, sk, fr = RIB_T['beam_h'], RIB_T['beam_b'], RIB_T['skin'], RIB_T['frame']
        z0s = zr - bh / 2 - fr - sk; z1s = zr + bh / 2 + fr + sk
        cross = xo - bb / 2 - fr < GL_FACE + 0.10 and xi + bb / 2 + fr > GL_FACE
        hd = round(min(nom, z0s - 0.02), 2) if cross else nom
        box(xo - bb / 2 - fr - sk, xi + bb / 2 + fr + sk, z0s, z1s, 'MED')
        for xe in (xo, xi): box(xe - bb / 2, xe + bb / 2, zr - bh / 2, zr + bh / 2, 'THIN')
    except Exception:
        zr = None
    box(-2.02, -1.92, ffl, hd, 'MED'); V.line((-1.97, y, ffl), (-1.97, y, hd), 'THIN')
    V.fill([(-2.02, y, hd + 0.02), (-1.92, y, hd + 0.02), (-1.92, y, 4.20), (-2.02, y, 4.20)], 0.55); box(-2.02, -1.92, hd + 0.02, 4.20, 'THIN')
    V.line((-4.99, y, 4.20), (-1.92, y, 4.20), 'THICK'); V.line((-4.99, y, 4.35), (-2.02, y, 4.35), 'XTHIN')
    lab = []
    def L(p, txt, dz):
        q = V.P(p); qt = (60.0, V.P((0, y, dz))[1]); lab.append(leader(s, q, qt, txt, ha='r', mask=True))
    L((-4.2, y, 4.20), 'ฝ้า C3 +4.20 (A-602)', 5.0)
    L((-1.97, y, (hd + 4.20) / 2), 'แผ่นคอมโพสิต WL5', 4.3 if hd < 3.9 else 3.9)
    if zr: L((-2.6, y, zr), 'ริบบิ้น C4 (A-602)', 3.4)
    L((-1.97, y, 2.0), f'กระจก G1 หัว {D.fmt_lv(hd)} (A-602)', 2.4)
    if y < 88.45:            # planter PL1 in front of the walkway
        box(-5.59, -5.49, site, ffl, 'THICK'); V.line((-5.49, y, 0.90), (-4.0, y, 0.90), 'THIN'); V.line((-5.49, y, site + 0.10), (-4.0, y, site + 0.10), 'THIN')
        ground(s, V, (-6.2, y), (-5.59, y), site)
        L((-4.8, y, 0.90), 'PL1 ขอบ +1.00 ดิน +0.90', 1.2)
    else:                    # ST2 (R16): n risers (S_calc stairs_front riser / tread) from the walkway edge x -4.00
        f2 = front_stair(P, 'ST2'); n_, rh_, tr_ = f2['n'], (ffl - site) / f2['n'], f2['tr']
        pts = [(-4.0, ffl)]
        for i in range(n_):
            x_ = -4.0 - i * tr_; z_ = ffl - (i + 1) * rh_
            pts += [(x_, z_), (x_ - tr_, z_)] if i < n_ - 1 else [(x_, site)]
        V.pline([(a, y, b) for a, b in pts], 'THICK'); V.line((-4.0, y, ffl - 0.15), (pts[-1][0], y, site - 0.05), 'MED')
        ground(s, V, (-6.2, y), (pts[-1][0], y), site)
        L((-4.64, y, 0.68), f'ST2 {n_} x {rh_ * 1000:.0f} นอน {tr_ * 1000:.0f} (A-502)', 1.2)
    return lab

def section_sheet(P, no, title, y, num):
    s = Sheet(no, title, 'A', '1:100')
    V = View(s, 70, 66, 100, w0=(-6.2, 0.0), axes=('x', 'z'))
    ztop = 14.6 if y < 88.45 else 6.6           # below the eave: the roof itself is kept
    keep = lambda p: not ((-4.95 < p[0] < -1.0 and 1.02 < p[2] < ztop) or (-6.3 < p[0] < -3.9 and p[2] < 1.05))
    D.mesh_draw(s, V, 1, y, ARCH + ('climb',), LAYM_S, clip=keep)
    V.pline([(-1.97, y, 1.0), (16.81, y, 1.0), (16.81, y, 0.85), (-1.97, y, 0.85)], 'MED', True)
    ground(s, V, (17.01, y), (18.2, y), 0.2)
    foundation_schematic(s, V, P['gy']['3'] if y < 88 else P['gy']['6'], P)
    room_cut(s, V, P, 1, y); walkway_cut(s, V, P, 1, y); front_zone(s, V, P, y); guard_cut(s, V, P, 1, y)
    if any(a <= y <= b for a, b in W4_RUNS):                                # R11-A02: wet-room lining W4 on wall B in the cut
        V.fill([(W4_FACE, y, 1.15), (W4_BACK, y, 1.15), (W4_BACK, y, 3.20), (W4_FACE, y, 3.20)], 0.35); V.pline([(W4_FACE, y, 1.15), (W4_FACE, y, 3.20)], 'THICK')
        V.fill([(W4_FACE, y, 0.98), (W4_BACK, y, 0.98), (W4_BACK, y, 1.15), (W4_FACE, y, 1.15)], 0.7)
        leader(s, V.P((W4_FACE, y, 1.9)), V.P((14.6, y, 1.6)), 'W4 ผนังบุกันน้ำ + คัน 150 (A-401 ข้อ 8)', ha='r', mask=True)
    SB = strut_b(P)
    if y < SB['y0']:                                                       # R11-A12: looking north, wall-B conduit exits + outdoor strut seen beyond (y 87.68 ->)
        xw = P['grid']['envelope']['x1']; zs = sorted(SB['z'].values())
        for z_ in sorted({e[2] for e in SB['ex']}): V.line((P['gx']['B'], y, z_), (SB['x'], y, z_), 'HIDDEN')
        V.pline([(xw, y, SB['zg']), (SB['x'] + 0.04, y, SB['zg']), (SB['x'] + 0.04, y, zs[-1] + 0.05), (xw, y, zs[-1] + 0.05)], 'HIDDEN')
        leader(s, V.P((SB['x'], y, sum(zs) / len(zs))), V.P((13.2, y, 2.25)), f"เห็นไกล y {SB['y0']:.2f}: ท่อร้อยสายผ่านผนัง B +" + ' / +'.join(f"{z_:.2f}" for z_ in sorted({e[2] for e in SB['ex']}))
               + f" / strut {zs[0]:+.2f} ถึง {zs[-1]:+.2f} บน girt {SB['zg']:+.2f} (A-201 E2)", ha='r', mask=True); s.ref('A-201')
    grid_v(s, V, ['A', 'B'], [(v, y) for v in P['gx'].values()], z0=-1.4)
    keys =['site', 'ffl', 'deck', 'eave_hi', 'parapet_hi'] if y < 88.45 else ['site', 'ffl', 'mezz', 'eave_lo', 'parapet_lo']
    elev_levels(s, V, 300, keys, P=P)
    q = V.P((6.0, y, 3.0)); s.text(q[0], q[1], 'R01 โถงปีนผา' if y < 88.45 else 'R12 โซน Edge', 2.2, ha='c', va='m', bold=True, mask=True, kind='room')
    s.view_title(30, 36, title, '1:100', num=num)
    notes(s, 150, 40, ['หมายเหตุ', '1. เส้นหนา = ส่วนที่ถูกตัด (ผนัง หลังคา) เส้นกลาง = โครงเหล็ก (S-301 ถึง S-303)', '2. เส้นประ = ผนังปีนผา CW1-CW3 และบล็อกโบลเดอร์อิสระ CW4 ใน R01 (งานบริษัทยิม ตำแหน่งดู A-101) และฐานราก (S-101)',
                       '3. ระดับทั้งหมดอ้างอิงถนน ±0.00 / แถบหน้าอาคาร (ทางเดิน กระจก G1 ฝ้าชายคา ริบบิ้น) ตาม A-602 พื้นที่เหนือฝ้าชายคา +4.20 ถึงผนังหน้า WE เป็นช่องโล่งภายในอาคาร ไม่มีพื้นหรือฝ้าอื่น'], w=185)
    s.ref('S-101'); s.ref('S-301'); s.scale_bar(30, 22, 100)
    return s

def a301(P): return section_sheet(P, 'A-301', 'รูปตัด 1-1 (ตัดขวางโซนผา)', 80.0, '1')
def a302(P): return section_sheet(P, 'A-302', 'รูปตัด 2-2 (ตัดขวางโซน Edge)', 100.0, '2')

def sp2_cut(s, V, P, xc):
    """R24-A2: spiral stair SP2 on section 3-3 (plane x = xc, looking -x): centre column FFL .. mezz, treads as built (layout arms 'spiral tread arm SP2 k':
    tread top = arm axis + RHS depth/2 + PL6, plan extent = sector of sweep/n about the arm out to r), the 16th riser onto the landing at the tongue (R21),
    and the ceiling opening edge. Parts with x > xc are cut (THICK), the rest is seen beyond (THIN)."""
    st = next(x for x in P['stairs'] if x['id'] == 'SP2'); c = st['centre']; r = st['r']; n = st['treads']; sw = math.radians(st['sweep'])
    z0, z1 = P['levels'][st['from']]['z'], P['levels'][st['to']]['z']; rh = (z1 - z0) / n
    col = next(m for m in P['members'] if m['role'] == f"spiral centre column {st['id']}"); rc = _sec_d(col['sec']) / 2
    arms = sorted([m for m in P['members'] if m['role'].startswith(f"spiral tread arm {st['id']} ")], key=lambda m: m['p0'][2])
    da = sw / n; ang = [math.atan2(m['p1'][1] - c[1], m['p1'][0] - c[0]) for m in arms]
    dirn = 1 if len(ang) < 2 or math.sin(ang[1] - ang[0]) > 0 else -1
    lay_c = 'THICK' if c[0] + rc > xc else 'MED'
    V.pline([(xc, c[1] - rc, z0), (xc, c[1] + rc, z0), (xc, c[1] + rc, z1), (xc, c[1] - rc, z1)], lay_c, True)          # centre column FFL .. landing
    prev = None; top_pts = []
    for m, a in zip(arms, ang):
        zt = round(z0 + rh * round((m['p0'][2] - z0) / rh + 0.5), 3)                                                       # tread top = next riser level
        aa = np.linspace(a - dirn * da / 2, a + dirn * da / 2, 9); ys = [c[1] + rc * math.sin(x) for x in aa] + [c[1] + r * math.sin(x) for x in aa]
        y0, y1 = min(ys), max(ys); xs_ = [c[0] + r * math.cos(x) for x in aa]
        lay = 'MED' if max(xs_) > xc else 'THIN'
        V.pline([(xc, y0, zt), (xc, y1, zt), (xc, y1, zt - 0.006 - _sec_d(m['sec'])), (xc, y0, zt - 0.006 - _sec_d(m['sec']))], lay, True)
        top_pts.append((y0, y1, zt))
    # landing: last riser onto the mezz tongue (R21 slab edge at the arrival side) - the tongue slab itself is cut by room_cut
    yl = max(t[1] for t in top_pts[-2:]); V.line((xc, yl, top_pts[-1][2]), (xc, yl, z1), 'THIN')
    q = V.P((xc, c[1], (z0 + z1) / 2)); lab = (q[0] + 14, q[1] - 2)
    s.line(q, lab, 'THIN'); s.text(lab[0] + 0.5, lab[1], f"{st['id']} (A-501)", 2.0, ha='l', va='m', bold=True, mask=True, kind='tag'); s.tag('stair', st['id']); s.ref('A-501')
    return top_pts

def _sec_d(sec):
    m_ = re.match(r'[A-Z]+(\d+(?:\.\d+)?)', sec); return float(m_.group(1)) / 1000 if m_ else 0.10

def a303(P):
    s = Sheet('A-303', 'รูปตัด 3-3 (ตัดตามยาว)', 'A', '1:200')
    V = View(s, 34, 150, 200, w0=(66.4, -0.6), axes=('y', 'z'))
    D.mesh_draw(s, V, 0, 3.0, ARCH + ('climb',), LAYM_S)
    V.pline([(3.0, 68.1, 1.0), (3.0, 117.08, 1.0), (3.0, 117.08, 0.85), (3.0, 68.1, 0.85)], 'MED', True)
    grid_v(s, V, list(P['gy'].keys()), [(3.0, v) for v in P['gy'].values()])
    room_cut(s, V, P, 0, 3.0, label=False); guard_cut(s, V, P, 0, 3.0)
    sp2_cut(s, V, P, 3.0)
    r3 = next(r for r in P['rooms'] if r['id'] == 'R03'); cg3 = {t_: (g_, z_) for g_, z_, t_ in ceil_geom(P, r3)}      # R24-A1: R03 ceiling line grid 4-5
    q = V.P((3.0, P['gy']['4'] + 1.8, cg3['main'][1])); s.text(q[0], q[1] - 1.6, f"ฝ้า C1 {lv(cg3['main'][1])}", 2.0, ha='c', va='t', mask=True, kind='note')
    g5 = g2_head(P)                                       # R25-A1: G2-01 head + grid-5 bulkhead, seen beyond (x < 3.00) edge-on at y 97.50-97.60
    V.pline([(2.0, g5['ye'], g5['head']), (2.0, g5['ye'] + 0.10, g5['head']), (2.0, g5['ye'] + 0.10, g5['top']), (2.0, g5['ye'], g5['top'])], 'THIN', True)
    leader(s, V.P((2.0, g5['ye'] + 0.10, 3.72)), V.P((2.0, 99.0, 3.72)), f"กล่องฝ้า {lv(g5['head'])}/{lv(g5['top'])} เหนือ G2-01 (เห็นไกล)", mask=True)
    elev_levels(s, V, 286, ['ffl'], P=P)
    lz = lambda k: P['levels'][k]['z']; t5 = math.tan(math.radians(P['roof']['pitch_deg']))
    zr = {k: lz(k) + (3.0 - P['grid']['envelope']['x0']) * t5 for k in ('eave_hi', 'eave_lo')}       # roof top at the cut line x 3.00
    gy = P['gy']
    for y_, z_, txt, lft in ((86.2, zr['eave_hi'], f"{lv(zr['eave_hi'])} หลังคาสูงที่แนวตัด", True),
                             (67.58, lz('parapet_hi'), f"{lv(lz('parapet_hi'))} parapet ส่วนสูง (กริด 1)", False),
                             (gy['4'], lz('parapet_hi'), f"{lv(lz('parapet_hi'))} ผนังต่างระดับกริด 4", False),
                             (104.6, zr['eave_lo'], f"{lv(zr['eave_lo'])} หลังคาต่ำที่แนวตัด", False),
                             (117.63, lz('parapet_lo'), f"{lv(lz('parapet_lo'))} parapet ส่วนต่ำ (กริด 8)", False),
                             (72.0, lz('deck'), f"{lv(lz('deck'))} ชั้น 2 bouldering", False),
                             (97.2, lz('mezz'), f"{lv(lz('mezz'))} ชั้นลอย co-working", False)):
        q = V.P((3.0, y_, z_)); q = (q[0] + 3.0, q[1]) if y_ in (67.58, 117.63) else q
        if y_ in (67.58, 117.63, gy['4']): s.line(V.P((3.0, y_, z_)), q, 'THIN')
        D.level_mark(s, q, txt, left=lft)
    for txt, y, z in (('R01 โถงปีนผา', 80.0, 3.0), ('R03 โถงต้อนรับ', 90.6, 2.0), ('R12 โซน Edge', 108.0, 3.0), ('R31 bouldering', 71.0, 7.6)):
        q = V.P((3.0, y, z)); s.text(q[0], q[1], txt, 2.0, ha='c', va='m', mask=True, kind='room')
    q = leader(s, V.P((3.0, 96.0, lz('mezz') + 0.12)), V.P((3.0, 99.2, 5.7)), 'R21 co-working (ลิ้น SP2)', mask=True)    # R25-A2: R21 is only the tongue on the x 3.00 cut
    s.view_title(30, 130, 'รูปตัด 3-3 มองไปทางด้านหน้าอาคาร', '1:200', num='3')
    notes(s, 150, 130, ['หมายเหตุ', '1. หลังคาส่วนสูงเหนือโซนผา (grid 1-4) ส่วนต่ำ grid 4-8 ผนังต่างระดับแนวเสา 4', '2. รายละเอียดชั้นลอย ลาน bouldering ดู A-102 / S-401 / S-402 / เส้นประ = ผนังปีนผา CW1-CW3 และบล็อกโบลเดอร์อิสระ CW4 (งานบริษัทยิม ดู A-101)', f"3. ระดับหลังคาวัดที่แนวตัด x 3.00 (ลาด {P['roof']['pitch_deg']}° จากชายคาด้านหน้า: ส่วนสูง {lv(lz('eave_hi'))} ส่วนต่ำ {lv(lz('eave_lo'))} ที่ x -4.99 ดู A-301 / A-302) / parapet หน้าจั่วกริด 1 {lv(lz('parapet_hi'))} กริด 8 {lv(lz('parapet_lo'))} / ผนังต่างระดับกริด 4 ถึง {lv(lz('parapet_hi'))}",
                        (lambda st: f"4. บันไดวน {st['id']} (ศูนย์ x {st['centre'][0]:.2f} y {st['centre'][1]:.2f} รัศมี {st['r']:.2f} {st['treads']} ลูกตั้ง กวาด {st['sweep']}°) ลูกนอนอยู่ฝั่ง x < 3.00 จึงเป็นเส้นเห็นไกลหลังแนวตัด: แกนกลาง {lv(lz(st['from']))} ถึง {lv(lz(st['to']))} ลูกนอนตามแขนในแบบจำลอง ลูกตั้งสุดท้ายขึ้นชานพักลิ้นชั้นลอย R21 (ตัด) / ฝ้า R03 กริด 4-5: C1 +4.20 เปิดช่องรอบ SP2 ใต้ลิ้น R21 +3.60 / แนวกริด 5 เหนือกระจก G2-01 (หัว +3.60) กล่องฝ้ายิปซัมถึง +4.20 เห็นไกล (A-104 ข้อ 7)")(next(x for x in P['stairs'] if x['id'] == 'SP2'))], w=185)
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
    Pd = dict(P); Pd['openings'] = [dict(o, tag_d=0.45) if o['tag'] == 'D07' else o for o in P['openings'] if any(w['id'] == o['wall'] for w in Pw['walls']) and y0 <= o['at'][1] <= y1]   # D07 tag next to its leaf
    D.doors(s, V, Pd)
    D.fixtures(s, V, P); D.cubicles(s, V, P); D.columns(s, V, z=1.5)
    s.line(V.P((16.81, y0 - 0.3)), V.P((16.81, y1 + 0.3)), 'THICK'); w4_lining(s, V)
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
        TAGAT = {'acc': {'WC2': (7.05, 92.95), 'LAV2': (8.15, 91.30)}, 'maid': {'MS1': (8.20, 90.10)}, 'women': {'LAV1': (12.35, 95.85), 'WC1': (14.56, 99.60)},
                 'women_annex': {'WC1': (14.77, 107.70)}}   # tight rooms: keep bubbles off drains / grab bars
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

def _gref(vals, G):
    """values relative to the grid line nearest to their mean: (grid key, ['+a.aa', ...])."""
    k, g = min(G.items(), key=lambda kv: abs(kv[1] - sum(vals) / len(vals)))
    return k, [f'{v - g:+.2f}' for v in vals]

def fixture_setout(s, P, x0, y0, items, part_rows, w=132, title='ตารางวางผังสุขภัณฑ์และผนังกั้นห้องส้วม (ม. จากกริด, + = ทิศ x หรือ y เพิ่ม)'):
    """Set-out table from project.yaml fixture centres (R9-A04): each row of fixtures = the fixed line + the centres along the row,
    each cubicle row = partition faces (centre +- pitch / 2) and the front panel line 1.50 from the back wall (as drawn by D.cubicles)."""
    gx, gy = P['gx'], P['gy']; F = P['sanitary_fixtures']; rows = []
    def line_row(code, room, pts):
        xs = sorted({round(p[0], 3) for p in pts}); ys = sorted({round(p[1], 3) for p in pts})
        if len(xs) == 1:
            k, r = _gref([xs[0]], gx); k2, rr = _gref(ys, gy); return [code, room, f'x = {k} {r[0]}', f'y = {k2} ' + ' / '.join(rr)]
        k, r = _gref([ys[0]], gy); k2, rr = _gref(xs, gx); return [code, room, f'y = {k} {r[0]}', f'x = {k2} ' + ' / '.join(rr)]
    for code, room, grp, key in items:
        pts = [list(p) for p in F[grp][key]]
        while pts:                                          # greedy: the largest set of fixtures sharing one x or one y = one row
            best = max(((ax, round(p[ax], 2)) for p in pts for ax in (1, 0)), key=lambda k: sum(1 for p in pts if round(p[k[0]], 2) == k[1]))
            g = [p for p in pts if round(p[best[0]], 2) == best[1]]; pts = [p for p in pts if p not in g]
            rows.append(line_row(code, room, g))
    for lab, room, pts in part_rows:
        u = D._face(P, pts[0]); back = np.array(pts[0], float) + u * 0.45; front = back - u * 1.50
        ax = 0 if abs(u[1]) > 0.5 else 1                    # coordinate varying along the row
        cs = sorted(p[ax] for p in pts); pitch = min(np.diff(cs)) if len(cs) > 1 else 0.925
        edges = []
        for e in sorted({round(c + d, 3) for c in cs for d in (-pitch / 2, pitch / 2)}):   # faces of adjacent stalls 10 mm apart = one partition (12 mm HPL)
            if edges and e - edges[-1][-1] < 0.03: edges[-1].append(e)
            else: edges.append([e])
        edges = [sum(e) / len(e) for e in edges]
        G, Gf = (gx, gy) if ax == 0 else (gy, gx); nm, nf = ('x', 'y') if ax == 0 else ('y', 'x')
        k, rr = _gref(edges, G); kf, rf = _gref([front[1 - ax]], Gf)
        rows.append([lab, room, f'แผงหน้า {nf} = {kf} {rf[0]}', f'ผนังกั้น {nm} = {k} ' + ' / '.join(rr)])
    s.text(x0, y0 + 3.0, title, 2.2, bold=True, kind='title')
    return s.table(x0, y0, [('รายการ', 16, 'c'), ('ห้อง', 12, 'c'), ('แนวคงที่', 34, 'l'), ('ศูนย์ / ผิวตามแนว', w - 62, 'l')], rows, h=2.0, wrap=True)

def a401(P):
    s, V = enlarged(P, 'A-401', 'ห้องน้ำชาย ผู้พิการ ห้องบริการ (ขยาย)', 88.0, 95.2, 6.0, 17.2, 'A')
    D.x_chain(s, V, 95.3, [10.66, 12.13, 16.81], off=10.0, chain='men_x')
    ys = [88.45, 91.67, 94.85]
    for a, b in zip(ys[:-1], ys[1:]): s.dim(V.P((17.05, a)), V.P((17.05, b)), -8.0, value=b - a, chain='men_y')
    s.dim(V.P((17.05, ys[0])), V.P((17.05, ys[-1])), -14.0, value=ys[-1] - ys[0], chain='men_y_total')
    for a, b in (((6.40, 92.2), (6.40, 93.1)), ((6.45, 93.17), (7.25, 93.17))): s.line(V.P(a), V.P(b), 'THICK')     # fixed bars: side wall + behind WC2
    s.line(V.P((7.20, 92.25)), V.P((7.20, 93.10)), 'HIDDEN')                                                         # fold-up bar, transfer side
    tagc(s, V.P((6.50, 92.15)), 'GB1', 'fixture')
    al = P['E']['alarm']; q = V.P(tuple(al['at'])); s.rect(q[0] - 2.0, q[1] - 1.2, 4.0, 2.4, 'MED', fillc='#000')   # R11-A14: AP-1 on the R03 face of W1-04
    leader(s, (q[0] - 2.0, q[1]), (q[0] - 27.0, q[1] + 8.0), f"AP-1 แผงเตือน ผนัง {al['room']} +{al['z']:.2f} จากพื้น (E-301)", ha='r', mask=True); s.ref('E-301')
    s.circle(V.P((7.76, 92.25)), 0.75 * V.k, 'HIDDEN')                                                               # 1.50 m turning circle
    s.dim(V.P((6.31, 93.40)), V.P((7.00, 93.40)), 3.0, value=0.69, chain='r07_x'); s.dim(V.P((7.00, 93.40)), V.P((8.51, 93.40)), 3.0, value=1.51, chain='r07_x')   # wall | WC edge | side transfer space
    s.dim(V.P((7.05, 91.00)), V.P((7.05, 92.59)), 0.0, value=1.59)                                                     # clear space in front of WC2
    q = V.P((6.33, 92.45)); s.circle(q, 1.0, 'MED', fillc='#000'); leader(s, q, (q[0] - 6, q[1] + 18), 'EC ปุ่มสูงจากพื้น 0.45 สายดึงปลาย 0.10', ha='r', mask=True)
    q = V.P((8.75, 93.20)); s.rect(q[0] - 1.2, q[1] - 1.2, 2.4, 2.4, 'MED'); leader(s, (q[0] + 1.2, q[1]), (q[0] + 7, q[1] - 5), 'ป้ายผู้พิการ + ไฟเตือน EC', mask=True)
    s.view_title(214, 270, 'ผังขยายห้องน้ำชาย / ผู้พิการ', '1:50', num='A')
    yy = notes(s, 214, 254, ['หมายเหตุ', '1. พื้นกระเบื้อง F2 ลาดเข้าท่อระบายพื้น 1:100 (กฎกระทรวงฉบับที่ 39 ข้อ 9)', '2. ผนังกั้นห้องส้วม compact HPL 12 มม. สูง 1.80 ม. ยกจากพื้น 0.15 ม. ประตู 0.60 ม.',
                       '3. ห้องส้วมกว้างภายในไม่น้อยกว่า 0.90 ม. พื้นที่ไม่น้อยกว่า 0.90 ตร.ม.', '4. ห้องน้ำผู้พิการ R07: ประตูบานเลื่อน D05 ช่องสุทธิ 0.90 ม. ไม่มีธรณียก: พื้นต่าง 20 มม. ทำลาดเอียง 1:2 ในพื้น (+1.00 → +0.98) / ที่ว่างข้างโถ (ขอบโถถึงผนัง) 1.51 ม. (≥ 0.90) ที่ว่างหน้าโถ 1.59 ม. / วงเลี้ยว Ø 1.50 ม. (เส้นประ) / ราวจับ GB1 สูง 0.65-0.70 ม. ผนังข้าง + หลังโถ ราวพับได้ฝั่งว่าง (เส้นประ) / อ่าง LAV2 ใต้อ่างโล่ง สูง 0.75-0.80 ม. / EC = ระบบขอความช่วยเหลือ: ปุ่มกดข้างโถ สูงจากพื้น 0.45 ม. / ปลายสายดึง สูงจากพื้น 0.10 ม. (ถึงได้จากพื้นเมื่อล้ม) / ปุ่มยกเลิก (reset) ข้างประตูด้านใน สูงจากพื้น 0.90 ม. ต่อไฟ + เสียงเตือนหน้า D05 และเคาน์เตอร์ (ระบบไฟฟ้าดู E-301 หมายเหตุ 6) / ป้ายสัญลักษณ์ผู้พิการที่ D05 (กฎกระทรวงสิ่งอำนวยความสะดวก 2548)',
                       f"5. โถปัสสาวะเพิ่ม 2 ชุด (F3) รวม 12 ชุด / ส้วมชาย {P['SN']['fixture_count']['WC_men']} + ห้องผู้พิการ R07 (ใช้ร่วมชาย-หญิง นับฝั่งชาย) 1 = {P['SN']['fixture_count']['WC_men'] + 1} ชุด อ่างล้างมือ {P['SN']['fixture_count']['LAV_men']} + 1 (กฎกระทรวงฉบับที่ 39)", '6. สุขภัณฑ์ดูตาราง SN-001 ท่อ ดู SN-101 / SN-102', '7. วงกลมขีดกลาง = ท่อระบายน้ำพื้น FD Ø 75 มม.',
                       '8. แนว B (แถบเทา) = ผนังบุกันน้ำ W4 ผิว x 16.75: โครงกล่อง 38x38 ยึด girt + ไฟเบอร์ซีเมนต์ 12 + membrane ต่อเนื่องกันซึมพื้น บนคันคอนกรีต 150 (ถึง +1.15) หุ้มเสา B/4 B/5 / ผ่านหน้าเสาลม WP011 ยึดปีกตรง / ช่อง EF (เส้นประ) กรอบเหล็กกล่อง 0.30 x 0.30 ศก. +2.95 / ส้วมและฝักบัวเลื่อนจากแนว B: ส้วม ระยะ 0.915 (x 12.63-16.29) ฝักบัว x 14.57 / 15.46 / 16.32'], w=128)
    s.ref('SN-001'); s.ref('SN-101'); s.ref('SN-102'); s.scale_bar(214, yy - 6, 50)
    s.north(330, yy - 30, ang=-90)
    F = P['sanitary_fixtures']
    fixture_setout(s, P, 212, yy - 46, [('WC1', 'R09', 'WC', 'men'), ('UR1', 'R09', 'UR', 'men'), ('UR1 เพิ่ม', 'R09', 'UR', 'men_add'), ('LAV1', 'R09', 'LAV', 'men'), ('SH1', 'R09', 'SH', 'men'),
                                          ('WC2', 'R07', 'WC', 'acc'), ('LAV2', 'R07', 'LAV', 'acc'), ('MS1', 'R06', 'MS', 'maid')], [('HPL ส้วม', 'R09', F['WC']['men'])])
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
                       '4. ผนัง W1 อิฐมวลเบา 7.5 ซม. กรุกระเบื้องถึงฝ้า / ฝ้า C2 +3.20 (ท่อน้ำ +3.30 ใต้ท้องคาน CM_K1 +3.46)', '5. ชั้นลอยเหนือห้องนี้ = ส่วนขยาย F4 (S-401)', '6. ตำแหน่งสุขภัณฑ์ / ผนังกั้นห้องส้วม ดูตารางวางผัง (ศูนย์สุขภัณฑ์จากกริด)',
                       '7. แนว B (แถบเทา) = ผนังบุกันน้ำ W4 ผิว x 16.75 (A-401 หมายเหตุ 8) หุ้มเสา B/5 และต่อชนเสาเอ็น B/6 / R11 แถวหลัง: ห้องลึกสุทธิ 1.44 ม. จากผิว W4 (มิติ 16.81 = แนว girt) ศูนย์โถห่างผิว W4 0.39 ม. ใช้โถชนิดชิดผนัง (back-to-wall)'], w=160)
    s.ref('S-401'); s.scale_bar(30, yy - 6, 50)
    s.north(150, 24, ang=-90)
    F = P['sanitary_fixtures']; ann = F['WC']['women_annex']
    fixture_setout(s, P, 200, 92, [('WC1', 'R10', 'WC', 'women'), ('LAV1', 'R10', 'LAV', 'women'), ('LAV1 เพิ่ม', 'R10', 'LAV', 'women_add'), ('SH1', 'R10', 'SH', 'women'), ('WC1', 'R11', 'WC', 'women_annex')],
                   [('HPL ส้วม', 'R10', F['WC']['women']), ('HPL แถวตก', 'R11', [p for p in ann if p[0] < 15]), ('HPL แถวหลัง', 'R11', [p for p in ann if p[0] > 15])])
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
                ['ลูกนอนที่ 2/3 R', f"{2 / 3 * st['r'] * math.radians(sweep / n) * 1000:.0f} มม."], ['แกนกลาง', 'CHS165.2x7.1 (S-501)'], ['แขนลูกนอน', 'RHS150x50x2.3'],
                ['ความกว้างลูกนอนสุทธิ', f"{st['r'] - 0.083 - 0.060:.2f} ม. (ผิวแกน ถึงผิวในราวนอก)"], ['ราว', 'นอก GR1-S 1.10 / แกน ราวจับ 0.90']]
        s.table(cx - 45, cy - r - 11, [('รายการ', 40, 'l'), ('ค่า', 50, 'l')], rows, h=2.0)
    s.ref('S-501')
    x0, y0 = 40, 26; k = 50.0
    s.view_title(x0, y0 + 64, 'ราวกันตก GR1 (ขอบชั้นลอย ลาน bouldering บันได)', '1:20', num='GR1')
    s.line((x0, y0), (x0 + 72, y0), 'THICK'); s.line((x0, y0 + 1.10 * k), (x0 + 72, y0 + 1.10 * k), 'MED')
    for xx in np.arange(x0 + 4, x0 + 62, 0.11 * k): s.line((xx, y0 + 0.1 * k), (xx, y0 + 1.05 * k), 'THIN')
    for xx in (x0 + 2, x0 + 2 + 1.2 * k): s.rect(xx - 1.25, y0, 2.5, 1.10 * k, 'MED')
    s.dim((x0 + 72, y0), (x0 + 72, y0 + 1.10 * k), 4.0, value=1.10)
    s.para(x0 + 90, y0 + 58, 'ราวบน CHS48.6x3.2 / เสา SHS50x50x3.2 @ ไม่เกิน 1.20 ม. เชื่อมปีกบนคาน / ซี่ RB16 @ 110 มม. (ช่องว่างไม่เกิน 100 มม.) / สูง 1.10 ม. จากผิวพื้น / ทาสีกันสนิม + สีทับหน้า (รายการคำนวณ MISC_HR MISC_HP MISC_HI)', 150, 2.0, kind='note')
    s.tag('guard', 'GR1')
    rows = [['GR1 ทั่วไป', 'SHS50x50x3.2 @ ≤ 1.20', 'เชื่อมรอบบนปีกบนคาน', 'MISC_HP (S-701)'], ['GR1-5 / GR1-F4', 'SHS75x75x3.2 เฉพาะแนวตง (≤ 2.29)', 'เชื่อมรอบบนปีก + แผ่นยึดปลายตง GR1-5J', 'S-401 S-601 GRB-1'],
            ['GR1-D (ลาน)', 'SHS50x50x3.2 @ ≤ 1.20 สูง 1.24 จากหลังคาน', 'เชื่อมรอบบนปีกบนคาน', 'S-402 GR1-D'], ['GR1-R ทางลาด RP1', 'SHS50x50x3.2 @ ≤ 1.20', 'แผ่นฝัง PL10x120x120 + 4-DB12 ในขอบ +1.10', 'A-502 รูป 3'],
            ['GR1-W ทางเดินหน้า', 'SHS50x50x3.2 @ ≤ 1.20 ยาว 9.26 ม.', 'PL8 + 4-M10 ฝังหล่อ hef 80 (A-502)', 'A-101 A-502'],
            ['GR1-W-N ST2 เหนือ', 'SHS50x50x3.2 ติดข้าง SW-N', 'PL10x150x220 4-M12 ฝังหล่อ (S-501 รูป 4)', 'S-501 A-502'],
            ['GR1-S บันไดวน SP1 SP2', 'ด้านนอก (ด้านเปิด): สูง 1.10 วัดดิ่งจากจมูกลูกนอน ซี่ RB16 @ 110 ตามแนวโค้ง ราวบน CHS48.6 ดัดโค้ง / ด้านแกน: ราวจับ Ø 40 สูง 0.90', 'เสา SHS50 ทุก 2 ลูกนอน เชื่อมปลายแขนลูกนอน RHS150x50', 'S-501']]
    s.table(130, 70, [('แบบ', 30, 'l'), ('เสา', 56, 'l'), ('ฐานเสา', 66, 'l'), ('อ้างอิง', 34, 'l')], rows, h=2.0, wrap=True)
    s.para(45, 117, 'ชานพักบนบันไดวน: ราวด้านนอก GR1-S ต่อเนื่องเข้ากับราวกันตกขอบช่องเปิดพื้น (GR1 / GR1-D) ช่องว่างไม่เกิน 100 มม. ทุกจุด / ลูกนอนบนสุดเสมอพื้นชั้นบน ปิดช่องด้วยแผ่นเหล็กลาย / ราวจับด้านแกนยื่นเลยลูกตั้งแรกและสุดท้าย 0.30 ม. ปลายราวโค้งลง / ความกว้างลูกนอนสุทธิดูตาราง', 140, 2.0, kind='note')
    s.para(195, 108, 'หมายเหตุ SP2: ขอบลูกนอนห่างกรอบอลูมิเนียม WG3 และผิวผนังไม่น้อยกว่า 50 มม. (วัดจริงก่อนตัดแขนลูกนอน) / ช่องระหว่างขอบช่องเปิดพื้นชั้นลอยกับลูกนอนบนสุด ปิดด้วยแผ่นเหล็กลาย 4.5 มม. กว้าง 0.10 ม. เชื่อมขอบคาน / ระยะศีรษะใต้ขอบช่องเปิด ≥ 2.00 ม. (A-104)', 140)
    return s

# ------------------------------------------------------------------ R15-A5..A8: front edge x -5.59, front stairs ST1 / ST2 (S_calc court_edge / planter_kerb / stairs_front / walk_ends)
ST1_OLD_RAILS = [83.70, 85.00, 86.30]   # R16: ST1 handrail lines of R15-A7 before the one-lane walk (yaml ST1 note)
BRACE_GU_Z = 1.15                     # wall X-brace bottom gussets on the column at +1.15 (S-202 note 3, same basis as S_calc headroom)
def front_stair(P, sid):
    """yaml stair + S_calc stairs_front entry (fallbacks = yaml box, 5 x 160 / 320)."""
    st = next(x for x in P['stairs'] if x['id'] == sid); F = next((f for f in (P['S'].get('stairs_front') or P['S'].get('fdn', {}).get('stairs_front') or []) if f.get('id') == sid), {})
    x0, y0, x1, y1 = st['box']; n = F.get('risers', st.get('risers', 5)); rh = F.get('riser', 0.16); tr = F.get('tread', 0.32)
    rx = F.get('riser_x') or [round(x1 - i * tr, 3) for i in range(n)]
    treads = F.get('treads') or [dict(k=i + 1, x=[x1 - (i + 1) * tr, x1 - i * tr], z=round(1.0 - (i + 1) * rh, 2)) for i in range(n - 1)]
    HA = F.get('handrail_anchor', {}); ft = F.get('footing', {})
    return dict(st=st, F=F, box=(x0, y0, x1, y1), n=n, rh=rh, tr=tr, rx=rx, treads=treads, z0=F.get('bottom', {}).get('z', P['levels']['site']['z']),
                z1=P['levels']['ffl']['z'], posts_x=HA.get('posts_x', [rx[-1] + tr / 2, x1 - tr / 2]), rails_y=st.get('rails_y', HA.get('lines_y', [y0 + 0.15, (y0 + y1) / 2, y1 - 0.15])),
                rail_c=HA.get('rail_y') or st.get('rails_y', HA.get('lines_y', [y0 + 0.15, (y0 + y1) / 2, y1 - 0.15])),     # R17-A5: rail centrelines (offset on GR-ST lines)
                HA=HA, ft=ft, gb2a=F.get('gb2a', {}), sides=F.get('sides', []), HD=F.get('headroom') or {},
                B=dict(st.get('barrier') or {}, **(F.get('barrier') or {})), GN=dict(st.get('guard_n') or {}, **(F.get('guard_n') or {})))

def stair_posts(fs):
    """R15-A10: SUS posts with their role from S_calc handrail_anchor.posts (G / GH = GR-ST guard post Ø 60.5x3.9 hef 100, H = handrail-only Ø 60.5x3.0 hef 80);
    fallback = posts_x on every rail line (H) + the GR-ST closure posts at post_y_s (G)."""
    ps = fs['HA'].get('posts')
    if ps: return [dict(x=p['x'], y=p['y'], role=p.get('role', 'H'), sec=p.get('sec', ''), hef=p.get('hef', 0)) for p in ps]
    out = [dict(x=x, y=y, role='H', sec='SUS304 Ø 60.5x3.0', hef=80) for y in fs['rails_y'] for x in fs['posts_x']]
    if fs['st'].get('walk'):
        B = fs['B']; out += [dict(x=x, y=B.get('post_y_s', fs['box'][1] + 0.15), role='G', sec='SUS304 Ø 60.5x3.9', hef=100) for x in B.get('closures_x', fs['posts_x'])]
    return out

def post_roles(fs):
    """{'G': (sec, hef, n, ys), 'H': (...)} - guard (G / GH) and handrail-only (H) post groups for notes and the A-502 table."""
    out = {}
    for p in stair_posts(fs):
        k = 'H' if p['role'] == 'H' else 'G'; sec = p['sec'].replace('SUS304 ', '').replace('Ø ', 'Ø')
        o = out.setdefault(k, dict(sec=sec, hef=p['hef'], n=0, ys=[])); o['n'] += 1
        if p['y'] not in o['ys']: o['ys'].append(p['y'])
    return out

def nosings(fs):
    """Nosing points (x, z) bottom -> top: each riser line top."""
    pts = []
    for i, x in enumerate(sorted(fs['rx'])):
        pts.append((x, round(fs['z0'] + (i + 1) * fs['rh'], 3)))
    return pts

def brace_under(P, y, x0, x1):
    """Lowest underside of the wall X-brace tubes (plane x in x0..x1) at y, as built (ends below +1.15 raised to the gusset); None when no brace."""
    zz = []
    for m in P['members']:
        if not m['grp'].startswith('ROD_WALL'): continue
        a, b = m['p0'], m['p1']
        if abs(a[0] - b[0]) > 0.01 or not (x0 < a[0] < x1): continue
        a = a if a[2] >= BRACE_GU_Z else [a[0], a[1], BRACE_GU_Z]; b = b if b[2] >= BRACE_GU_Z else [b[0], b[1], BRACE_GU_Z]
        if abs(b[1] - a[1]) < 1e-6 or not (min(a[1], b[1]) - 1e-9 <= y <= max(a[1], b[1]) + 1e-9): continue
        Dm = float(re.match(r'CHS([\d.]+)', m['sec']).group(1)) / 1000 if m['sec'].startswith('CHS') else 0.024
        z = a[2] + (b[2] - a[2]) * (y - a[1]) / (b[1] - a[1]); ang = math.atan(abs((b[2] - a[2]) / (b[1] - a[1])))
        zz.append((z - Dm / 2 / math.cos(ang), m['id'], a[0]))
    return min(zz) if zz else None

def st1_head(P, fs):
    """R16-A: ST1 headroom from S_calc stairs_front headroom, measured from the NOSING (pitch) line under the wall-brace face (not the tread):
    zt = pitch-line level at the brace, zr = tread level there, at = walk-edge clearances, low = worst point of the closed-off zone."""
    x0, y0, x1, y1 = fs['box']; HD = fs['HD']
    if not HD or HD.get('x') is None: return None
    wk = fs['st'].get('walk', HD.get('walk', [y0, y1])); req = fs['st'].get('head_req', HD.get('req', 2.10))
    out = dict(x=HD['x'], zt=HD['pitch'], zr=HD['tread'], xp=HD.get('x_pitch', HD['x']), req=req, walk=wk, basis=HD.get('basis', ''),
               at=[(a[0], a[1]) for a in HD['at']], low=(HD['min_clear'], HD['at_y']), ok_y=HD.get('ok_y', wk))
    assert all(c >= req - 1e-6 for _, c in out['at']), ('ST1 headroom at the walk edges', out['at'], req)
    return out

def stair_plan(s, V, P, fs, det=True):
    """Front stair in plan: treads + risers (S_calc), ST-T toe (dashed), GB2 A riser face, side walls, handrails with 0.30 extensions, SUS posts; ST1 adds the
    closed-off zones under the wall brace (hatched) + barrier GR-ST; ST2 adds SW-N + the GR1-W guard on the RP1 landing edge."""
    x0, y0, x1, y1 = fs['box']; st = fs['st']; rx = sorted(fs['rx'])
    V.pline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 'MED', True)
    for x in rx: V.line((x, y0), (x, y1), 'THIN')
    for x in rx: V.line((x + 0.05, y0), (x + 0.05, y1), 'XTHIN')                                   # nosing strip 50 (contrast)
    ft = fs['ft']
    if ft.get('x'): V.pline([(ft['x'][0], y0), (ft['x'][1], y0), (ft['x'][1], y1), (ft['x'][0], y1)], 'HIDDEN', True)
    for sd in fs['sides']:                                                                          # side walls: PL1 end wall 100 / SW-N 150
        t = sd.get('t', 0.10); ys = sd.get('y_wall') or ([sd['y'] - t, sd['y']] if sd.get('side') == 'S' else [sd['y'], sd['y'] + t])
        xs = sd.get('x', [x0, x1]); V.fill([(xs[0], ys[0]), (xs[1], ys[0]), (xs[1], ys[1]), (xs[0], ys[1])], 0.6); V.pline([(xs[0], ys[0]), (xs[1], ys[0]), (xs[1], ys[1]), (xs[0], ys[1])], 'MED', True)
    xe0, xe1 = rx[0] - 0.30 - 0.02, x1 + 0.30                                                       # handrail ends: 0.30 past the bottom / top riser
    for yr in fs['rail_c']: V.line((xe0, yr), (xe1, yr), 'MED')                                       # R17-A5: rail centrelines (GR-ST lines: offset toward the walk)
    if det:
        for yp_, yr in zip(fs['rails_y'], fs['rail_c']):
            if abs(yr - yp_) > 1e-3:
                for xp_ in fs['posts_x']: V.line((xp_, yp_), (xp_, yr), 'THICK')                             # Ø 16 bracket post -> rail
    if 'walk' in st:                                                                                 # ST1: zones under the low brace closed off
        wk = st['walk']; B = fs['B']; cx = B.get('closures_x', fs['posts_x']); ee = 0.02 + 0.004      # GR-ST end bar FB40x8 20 off the PL1-R wall face (S-501 detail 3)
        for a, b in ((y0, wk[0]), (wk[1], y1)):
            V.fill([(rx[0], a), (x1, a), (x1, b), (rx[0], b)], 0.88)
        for yb in wk: _guard_band(V, (cx[0], yb), (cx[1], yb))
        for xc in cx: _guard_band(V, (xc, y0 + ee), (xc, wk[0])); _guard_band(V, (xc, wk[1]), (xc, y1 - ee))   # closures stop 20 short of the wall (slotted locator)
        if det:
            for xc in cx:
                for yw, sg in ((y0, 1), (y1, -1)): V.pline([(xc - 0.03, yw + sg * 0.02), (xc + 0.03, yw + sg * 0.02), (xc + 0.03, yw + sg * 0.028), (xc - 0.03, yw + sg * 0.028)], 'MED', True)
    for p in stair_posts(fs):                                                                        # filled = GR-ST guard post Ø 60.5x3.9 / open = handrail post Ø 60.5x3.0
        V.circle((p['x'], p['y']), 0.0605 / 2 if det else 0.04, 'MED', fillc='#000' if p['role'] != 'H' else '#fff')
    if fs['GN']:
        g = fs['GN']; side_post(V, g)
    # tactile warning strips 0.30 (0.30 clear of the first / last step)
    rc_ = fs['rail_c']
    V.fill([(x1 + 0.30, rc_[0]), (x1 + 0.60, rc_[0]), (x1 + 0.60, rc_[-1]), (x1 + 0.30, rc_[-1])], 0.7)
    V.fill([(rx[0] - 0.60, rc_[0]), (rx[0] - 0.30, rc_[0]), (rx[0] - 0.30, rc_[-1]), (rx[0] - 0.60, rc_[-1])], 0.7)

def side_post(V, g, hw=0.0243, gray=0.15):
    """GR1-W-N (S_calc guard_n): rail CHS48.6 on the post line, SHS50 posts side-mounted on the stair face of SW-N (centre post_y) on PL10 plates."""
    yp = g.get('post_y', g['y'] - 0.035); ws = g['y']; b = 0.05; tp = 0.010; wp = 0.15
    V.fill([(g['x'][0], yp - hw), (g['x'][1], yp - hw), (g['x'][1], yp + hw), (g['x'][0], yp + hw)], gray); V.pline([(g['x'][0], yp - hw), (g['x'][1], yp - hw), (g['x'][1], yp + hw), (g['x'][0], yp + hw)], 'MED', True)
    for xp in g.get('posts_x', []):
        V.fill([(xp - b / 2, yp - b / 2), (xp + b / 2, yp - b / 2), (xp + b / 2, yp + b / 2), (xp - b / 2, yp + b / 2)], 0.0)
        V.pline([(xp - wp / 2, ws - tp), (xp + wp / 2, ws - tp), (xp + wp / 2, ws), (xp - wp / 2, ws)], 'MED', True)

def walk_end_posts(e):
    """GR1-W posts on a walkway end kerb (S_calc walk_ends gr_n): 0.15 in from the walk edge x -4.00 and the glass line x -1.97, equal spaces."""
    n = max(2, int(e.get('gr_n', 3))); a, b = -4.00 + 0.15, -1.97 - 0.15
    return [round(a + (b - a) * i / (n - 1), 3) for i in range(n)]

def st1_views(s, P):
    """R15-A6/A7: ST1 plan 1:50 (treads, posts, rails, barrier, closed-off zones), cross-section in the brace plane 1:100 (headroom), long section 1:50 (handrails)."""
    fs = front_stair(P, 'ST1'); st = fs['st']; x0, y0, x1, y1 = fs['box']; rx = sorted(fs['rx']); H = st1_head(P, fs); wk = st.get('walk', [y0, y1])
    B = fs['B']; xb = H['x'] if H else -4.683; zt = H['zt'] if H else 0.72; zr = H['zr'] if H else 0.60     # zt = pitch line, zr = tread (R16)
    # ---- plan 1:50 (paper u = y, v = -x: street up)
    V = View(s, 194, 180, 50, w0=(y0 - 0.15, -x1 + 0.55)); stair_plan(s, V, P, fs)
    V.line((xb, y0 - 0.1), (xb, y1 + 0.1), 'CENTER')
    xs = ([x0] if abs(rx[0] - x0) > 0.01 else []) + rx + ([x1] if abs(x1 - rx[-1]) > 0.01 else [])
    if abs(rx[0] - x0) > 0.01: s.dim(V.P((x0, y1)), V.P((rx[0], y1)), 5.0, value=round(rx[0] - x0, 2), chain='st1x')         # R16: landing + risers as n x tread
    s.dim(V.P((rx[0], y1)), V.P((x1, y1)), 5.0, value=round(x1 - rx[0], 2), txt=f"{len(rx) - 1} x {fs['tr']:.2f} = {x1 - rx[0]:.2f}", chain='st1x')
    ym = (wk[0] + wk[1]) / 2 - 0.35
    q0, q1 = V.P((-5.40, ym)), V.P((-4.15, ym)); s.line(q0, q1, 'THIN'); s.fill([q1, (q1[0] - 0.6, q1[1] + 1.6), (q1[0] + 0.6, q1[1] + 1.6)], 0.0)     # up arrow (toward the building)
    q = V.P((-4.45, (wk[0] + wk[1]) / 2 + 0.35)); s.text(q[0], q[1], 'ST1 ขึ้น', 2.0, ha='c', va='m', bold=True, kind='tag', mask=True); s.tag('stair', 'ST1')
    q = V.P((-4.45, (y0 + wk[0]) / 2)); s.text(q[0], q[1], 'เขตห้ามเดิน', 2.0, ha='c', va='m', kind='note', mask=True)
    D.level_mark(s, V.P((x0 + 0.16, y0 + 0.45)), lv(fs['z0'])); D.level_mark(s, V.P((x1 + 0.18, y0 + 0.45)), lv(fs['z1']))
    ftid = fs['ft'].get('id', 'ST-T'); ftx = fs['ft'].get('x', [-5.28, -4.965]); PR = post_roles(fs); B = fs['B']
    SP_ = stair_posts(fs); cx = B.get('closures_x', fs['posts_x'])
    pg = max((p for p in SP_ if p['role'] != 'H'), key=lambda p: (p['y'], p['x']), default=None); ph = max((p for p in SP_ if p['role'] == 'H'), key=lambda p: p['x'], default=None)
    ga_ = fs['gb2a']; ron = ' '.join(f'{v:.2f}' for v in ga_.get('riser_on', []))
    it = [(V.P(((ftx[0] + ftx[1]) / 2, y1 - 0.08)), f"{ftid} (เส้นประ) / ลูกตั้ง x {ron} บน GB2-ST {lv(ga_.get('top', 0.47))}"),
          (V.P((cx[1], (wk[1] + y1) / 2)), f"{B.get('id', 'GR-ST')} ราวกั้น {B.get('h', 1.10):.2f} ซี่ @110 ปิด 3 ด้าน"),
          (V.P((cx[1] - 0.035, y1 - 0.024)), f"ปลาย {B.get('id', 'GR-ST')} ห่างผนัง 20 + 1-M10 ทะลุ (S-501 รูป 3)")]
    if pg and 'G' in PR: it.append((V.P((pg['x'] + 0.07, pg['y'])), f"เสาทึบ = ราวกั้น {PR['G']['sec']} hef {PR['G']['hef']:.0f} {PR['G']['n']} ต้น (S-501 รูป 2)"))
    if ph and 'H' in PR: it.append((V.P((ph['x'] + 0.07, ph['y'])), f"เสาโปร่ง = ราวจับ {PR['H']['sec']} hef {PR['H']['hef']:.0f} {PR['H']['n']} ต้น"))
    if fs['rail_c'] != fs['rails_y']: it.append((V.P((-4.45, fs['rail_c'][-1])), f"ราวจับ Ø 40 ศก. y {' / '.join(f'{v:.2f}' for v in fs['rail_c'])} เยื้องจากเสา {fs['HA'].get('rail_off', 80)} (รูป 4A)"))
    q = V.P((x1 + 0.45, sum(fs['rails_y'][::len(fs['rails_y']) - 1]) / 2)); s.text(q[0], q[1], 'แผ่นปุ่มเตือน 0.30 ห่างขั้น 0.30', 2.0, ha='c', va='m', kind='note', mask=True)
    labels(s, it, 279, 147.5, 123.5, w=66, order='x')
    s.view_title(196, 150, 'ผังบันได ST1', '1:50', num='4')
    # ---- cross-section in the brace plane 1:100 (paper u = y, v = z), brace drawn up to +2.85
    W = View(s, 196, 115, 100, w0=(y0 - 0.4, 0.05), axes=('y', 'z')); ZC = 3.00                    # R17-A7: brace lines run past the headroom points
    W.line((xb, y0, zr), (xb, y1, zr), 'THICK'); W.line((xb, y0 - 0.25, zt), (xb, y1 + 0.25, zt), 'HIDDEN'); W.line((xb, y0 - 0.4, fs['z0']), (xb, y0 - 0.1, fs['z0']), 'THIN'); W.line((xb, y1 + 0.1, fs['z0']), (xb, y1 + 0.4, fs['z0']), 'THIN')
    for a, b in ((y0 - 0.10, y0), (y1, y1 + 0.10)): W.pline([(xb, a, fs['z0'] - 0.1), (xb, b, fs['z0'] - 0.1), (xb, b, 1.0), (xb, a, 1.0)], 'MED', True)
    for a, b in ((y0, wk[0]), (wk[1], y1)): W.fill([(xb, a, zr), (xb, b, zr), (xb, b, zt + B.get('h', 1.10)), (xb, a, zt + B.get('h', 1.10))], 0.88)
    for m in P['members']:                                                                        # wall X-brace in this plane (as built from +1.15)
        if not m['grp'].startswith('ROD_WALL'): continue
        a, b = m['p0'], m['p1']
        if abs(a[0] - b[0]) > 0.01 or not (x0 < a[0] < x1) or min(a[2], b[2]) > ZC: continue
        a = a if a[2] >= BRACE_GU_Z else [a[0], a[1], BRACE_GU_Z]; b = b if b[2] >= BRACE_GU_Z else [b[0], b[1], BRACE_GU_Z]
        if a[2] > b[2]: a, b = b, a
        f = lambda y: a[2] + (b[2] - a[2]) * (y - a[1]) / (b[1] - a[1]); yz = a[1] + (ZC - a[2]) * (b[1] - a[1]) / (b[2] - a[2])
        ya = min(max(a[1], y0 - 0.4), y1 + 0.4); yb_ = min(max(yz, y0 - 0.4), y1 + 0.4)
        for d in (-0.06, 0.06): W.line((xb, ya, f(ya) + d), (xb, yb_, f(yb_) + d), 'MED')
        ym_ = ya + (yb_ - ya) * (0.35 if yb_ > ya else 0.75); q = W.P((xb, ym_, f(ym_) + 0.08))
        s.text(q[0] - 0.8, q[1] + 0.6, m['id'], 2.0, ha='r', va='b', kind='note', mask=True)
    for yb in wk: W.line((xb, yb, zr), (xb, yb, zt + B.get('h', 1.10)), 'MED')
    for yr_ in fs['rails_y']:
        if all(abs(yr_ - w_) > 0.01 for w_ in wk): W.line((xb, yr_, zr), (xb, yr_, zt + 0.90), 'MED')
    q = W.P((xb, y1 + 0.25, zt)); s.text(q[0] + 0.8, q[1], f"แนวจมูก {lv(zt)}", 2.0, va='m', kind='note', mask=True)
    if H:
        for y_, c in H['at']: s.dim(W.P((xb, y_, zt)), W.P((xb, y_, zt + c)), 0.0, value=c, chain=f'hd{y_:.0f}')     # R17-A7: on the walk-edge lines
        s.dim(W.P((xb, H['low'][1], zt)), W.P((xb, H['low'][1], zt + H['low'][0])), 2.5, value=H['low'][0], chain='hdlow')
    zs = [y0, wk[0], wk[1], y1]
    for a, b in zip(zs[:-1], zs[1:]): s.dim(W.P((xb, a, fs['z0'])), W.P((xb, b, fs['z0'])), -2.6, value=round(b - a, 2), chain='st1cw', h=2.0)
    s.view_title(251, 113, f"ตัด ST1 ผิวค้ำยัน x {H['xp'] if H else xb:.3f} (ระยะศีรษะ)", '1:100', num='5', h=2.6)
    # ---- long section at the middle rail 1:50 (paper u = x, v = z)
    yc = round((wk[0] + wk[1]) / 2, 2); L = View(s, 299, 160, 50, w0=(x0 - 0.15, -0.15), axes=('x', 'z'))
    ns = nosings(fs); zz = fs['z0']; prof = [(x0 - 0.75, fs['z0'])]
    for x in rx: prof += [(x, zz), (x, zz + fs['rh'])]; zz += fs['rh']
    prof += [(x1 + 0.50, zz)]
    L.pline([(x, yc, z) for x, z in prof], 'THICK')
    ftz = fs['ft'].get('z', [-0.10, fs['z0'] + fs['rh']])
    L.pline([(ftx[0], yc, ftz[1]), (ftx[0], yc, ftz[0]), (ftx[1], yc, ftz[0]), (ftx[1], yc, ftz[1])], 'HIDDEN')
    g2 = fs['gb2a']; gf = g2.get('riser_face', -4.965); gt = g2.get('top', 0.52); gh = g2.get('h', 0.47)
    L.pline([(gf, yc, gt), (gf, yc, gt - gh), (gf + 0.25, yc, gt - gh), (gf + 0.25, yc, gt)], 'MED')
    tp = fs['F'].get('top', {}); tx = tp.get('x', [x1 - 0.25, x1]); tz = tp.get('z', 0.84)
    L.pline([(tx[0], yc, tz), (tx[0], yc, tz - 0.45), (tx[1], yc, tz - 0.45)], 'MED')
    hr = 0.90; pz = lambda x: ns[0][1] + (x - ns[0][0]) * (ns[-1][1] - ns[0][1]) / (ns[-1][0] - ns[0][0])
    wv = fs['F'].get('waist_v', 0.168); L.line((gf + 0.25, yc, min(pz(gf + 0.25) - wv, gt)), (tx[0], yc, pz(tx[0]) - wv), 'MED')     # stepped slab soffit (S-105 รูป 2)
    xe0 = rx[0] - 0.32; xe1 = x1 + 0.30
    rail = [(xe0, yc, fs['z0'] + hr), (ns[0][0], yc, ns[0][1] + hr), (ns[-1][0], yc, ns[-1][1] + hr), (xe1, yc, fs['z1'] + hr)]
    L.pline(rail, 'MED'); L.line(rail[0], (xe0, yc, fs['z0'] + 0.75), 'MED'); L.line(rail[-1], (xe1, yc, fs['z1'] + 0.75), 'MED')   # ends returned down
    L.pline([(rx[0], yc, ns[0][1] + B.get('h', 1.10)), (ns[-1][0], yc, ns[-1][1] + B.get('h', 1.10))], 'HIDDEN')          # GR-ST top 1.10 (behind, closed-off zones)
    for xp in fs['posts_x']:
        zt_ = next((t_['z'] for t_ in fs['treads'] if t_['x'][0] - 1e-6 <= xp <= t_['x'][1] + 1e-6), fs['z0']); L.line((xp, yc, zt_), (xp, yc, pz(xp) + hr), 'MED')
    s.dim(L.P((xe0, yc, fs['z0'])), L.P((xe0, yc, fs['z0'] + hr)), 2.0, value=hr, chain='hrb')
    s.dim(L.P((xe1, yc, fs['z1'])), L.P((xe1, yc, fs['z1'] + hr)), 2.0, value=hr, chain='hrt')
    s.dim(L.P((x1, yc, fs['z1'] + hr)), L.P((xe1, yc, fs['z1'] + hr)), 2.0, value=round(xe1 - x1, 2), chain='hrx')
    s.dim(L.P((xe0, yc, fs['z0'] + hr)), L.P((rx[0], yc, fs['z0'] + hr)), 3.5, value=round(rx[0] - xe0, 2), chain='hrx0')
    q = L.P((x0 - 0.62, yc, fs['z0'])); D.level_mark(s, (q[0], q[1] + 1.6), lv(fs['z0'])); s.line((q[0], q[1]), (q[0], q[1] + 1.6), 'XTHIN'); D.level_mark(s, L.P((x1 + 0.02, yc, fs['z1'])), lv(fs['z1']))     # R16-A4: clear of the bottom riser
    q = L.P((gf + 0.125, yc, gt - gh / 2)); s.text(q[0], q[1], 'GB2', 2.0, ha='c', va='m', kind='note', mask=True)
    s.view_title(299, 153, f"ตัด ST1 y {yc:.2f}", '1:50', num='6', h=2.6)
    return fs, H

def st1_rail_sketch(s, fs, X=116.0, V0=208.5, k=100.0):
    """R17-A5: 1:10 plan of the ST1 handrail at a GR-ST walk-edge post (GH): post Ø 60.5 on the walk-edge line, GR-ST infill Ø 16 @110 and its top rail
    (above, dashed) on the same line, handrail Ø 40 offset toward the walk on a Ø 16 bracket: centre-centre rail_off, clear to the infill >= 50."""
    HA = fs['HA']; yp = fs['rails_y'][0]; yr = fs['rail_c'][0]
    if abs(yr - yp) < 1e-3: return
    T = lambda dx, dy: (X + dx * k, V0 - dy * k)                              # u = x along the rail, v = -y (walk below)
    L_ = 0.10
    s.line(T(-L_, -0.0214), T(L_, -0.0214), 'HIDDEN'); s.line(T(-L_, 0.0214), T(L_, 0.0214), 'HIDDEN')       # GR-ST top rail Ø 42.7 (+1.10, above)
    for dx in (-0.085, 0.085): s.circle(T(dx, 0.0), 0.008 * k, 'THIN', fillc='#000')                        # infill Ø 16 @110
    s.fill([T(-0.008, 0.026), T(0.008, 0.026), T(0.008, yr - yp - 0.020), T(-0.008, yr - yp - 0.020)], 0.55); s.pline([T(-0.008, 0.026), T(0.008, 0.026), T(0.008, yr - yp - 0.020), T(-0.008, yr - yp - 0.020)], 'MED', True)   # bracket Ø 16
    s.circle(T(0, 0), 0.03025 * k, 'MED', fillc='#fff'); s.circle(T(0, 0), (0.03025 - 0.0039) * k, 'THIN')                        # post Ø 60.5x3.9
    dr = yr - yp
    for e_ in (-0.020, 0.020): s.line(T(-L_, dr + e_), T(L_, dr + e_), 'MED')                                  # handrail Ø 40
    s.line(T(-L_ - 0.01, dr), T(L_ + 0.01, dr), 'CENTER'); s.line(T(-L_ - 0.01, 0), T(-0.04, 0), 'CENTER')
    s.dim(T(-L_, 0), T(-L_, dr), -3.0, txt=f"{HA.get('rail_off', round(dr * 1000))}", h=2.0)
    s.dim(T(L_, 0.008), T(L_, dr - 0.020), 3.5, txt=f"{HA.get('rail_clear_infill', round((dr - 0.028) * 1000))}", h=2.0)
    lx = X + L_ * k + 7.5
    for i_, (tx, h_, b_) in enumerate([("4A ราวจับ ST1 ที่เสา GR-ST 1:10", 2.0, True),
                                       (f"ราว Ø 40 เยื้องเข้าทางเดิน ขายึด Ø 16", 2.0, False),
                                       (f"ศก.เสา-ศก.ราว {HA.get('rail_off', 80)} / ห่างซี่ {HA.get('rail_clear_infill', 52)} (≥ 50)", 2.0, False),
                                       (f"ศก.ราว y {' / '.join(f'{v:.2f}' for v in fs['rail_c'])} สุทธิ {HA.get('rail_net', 1.90):.2f}", 2.0, False)]):
        s.text(lx, V0 + 0.8 - i_ * 3.8 - (0.6 if i_ else 0), tx, h_, ha='l', va='t', bold=b_, kind='note')

def st2_north_inset(s, P, f2, g2, sw):
    """R15-A11: 1:20 enlarged plan of the ST2 north edge: SW-N 150, GR1-W-N SHS50 posts side-mounted on the stair face (PL10 plate, S-501 detail 4),
    ST2 handrail Ø 40 on y 103.45 + its Ø 60.5x3.0 post: clear gap between the handrail face and the guard post face (S_calc 70 mm)."""
    V = View(s, 22.0, 252.0, 20, w0=(103.30, 5.40), axes=('y', '-x'))
    yw = sw.get('y_wall', [g2['y'], g2['y'] + sw.get('t', 0.15)]); xa, xb = -5.40, -4.92; yr = max(y for y in f2['rails_y'] if y < yw[0])
    bx_ = [(21.0, 227.2), (46.6, 227.2), (46.6, 253.0), (21.0, 253.0)]; s.fill(bx_, 1.0); s.pline(bx_, 'XTHIN', True)        # inset window masks the 1:100 planter lines
    V.fill([(xa, yw[0]), (xb, yw[0]), (xb, yw[1]), (xa, yw[1])], 0.6); V.line((xa, yw[0]), (xb, yw[0]), 'MED'); V.line((xa, yw[1]), (xb, yw[1]), 'MED')
    for x_ in (xa, xb): V.line((x_, yr - 0.08), (x_, yw[1]), 'XTHIN')
    pc = sw.get('ped_cast'); pd = sw.get('ped')
    if pc and pd:                                                          # R16-S2: wall cast against pedestal A/6 (x -5.16..), its strip footing stops there
        pa = max(pd['x'][0], xa); ye = min(pc['y'][1], 103.30 + (46.4 - 22.0) / 50.0)      # window edge u 46.6 (pedestal face y 103.80 just beyond)
        V.fill([(pa, pc['y'][0]), (xb, pc['y'][0]), (xb, ye), (pa, ye)], 0.25); V.line((pa, pc['y'][0]), (pa, ye), 'MED')
    side_post(V, dict(g2, x=[max(g2['x'][0], xa), min(g2['x'][1], xb)]), gray=1.0)
    rd = 0.040; V.line((xa, yr - rd / 2), (xb, yr - rd / 2), 'MED'); V.line((xa, yr + rd / 2), (xb, yr + rd / 2), 'MED')       # ST2 handrail Ø 40 (plan)
    for p in stair_posts(f2):
        if abs(p['y'] - yr) < 1e-6 and xa < p['x'] < xb: V.circle((p['x'], p['y']), 0.0605 / 2, 'MED', fillc='#fff')
    yp = g2.get('post_y', yw[0] - 0.035); gap = round((yp - 0.025) - (yr + rd / 2), 3); xd = g2.get('posts_x', [-5.30])[0]
    s.dim(V.P((xa, yr + rd / 2)), V.P((xa, yp - 0.025)), 3.0, value=gap, chain='gn_gap', h=2.0)
    y0_ = V.P((xb, 0))[1]
    for k_, (tx, h_, b_) in enumerate([("1A ขยาย ST2 เหนือ 1:20", 2.2, True),
                                       (f"ราวจับ Ø 40 y {yr:.2f} ห่างผิวเสา {gap * 1000:.0f}" + (f" / เข้ม = หล่อชนตอม่อ {pd['grid']}" if pc and pd else " มม."), 2.0, False),
                                       (f"{g2.get('id', 'GR1-W')} SHS50 ศก. y {yp:.3f} + PL10 (S-501 รูป 4)", 2.0, False)]):
        s.text(22.0, y0_ - 1.9 - k_ * 3.3 - (0.5 if k_ else 0.0), tx, h_, ha='l', va='t', bold=b_, kind='note')

def a502(P):
    s = Sheet('A-502', 'บันไดหน้าอาคาร ST1 ST2 และทางลาด RP1', 'A', '1:100')
    V = View(s, 40, 240, 100, w0=(98.6, 4.5), axes=('y', '-x'))
    for st in [x for x in P['stairs'] if x['id'] == 'RP1']: D.ramp(s, V, st)
    f2 = front_stair(P, 'ST2'); stair_plan(s, V, P, f2, det=False)                 # R15-A6/A8: treads, ST-T, SW-N, rails + posts, GR1-W on the RP1 landing edge
    q = V.P((-4.70, (f2['rails_y'][0] + f2['rails_y'][1]) / 2)); s.text(q[0], q[1], 'ST2', 2.0, ha='c', va='m', bold=True, mask=True, kind='tag'); s.tag('stair', 'ST2')
    for k_ in (P['S'].get('planter_kerb') or {}).get('rp1', []):                    # PK-R: kerb 100 beside RP1 (GB2 A widened)
        kx = k_.get('kerb', {}).get('x', [-5.09, -4.99]); ky = k_.get('y', [105.5, 117.63])
        V.fill([(kx[0], ky[0]), (kx[1], ky[0]), (kx[1], ky[1]), (kx[0], ky[1])], 0.6); V.pline([(kx[0], ky[0]), (kx[1], ky[0]), (kx[1], ky[1]), (kx[0], ky[1])], 'MED', True)
    for b in P['site']['planters']:
        if b[1] > 95: V.pline([(b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])], 'THIN', True)
    V.line((-4.0, 98.6), (-4.0, 117.6), 'MED'); V.line((-1.97, 98.6), (-1.97, 117.6), 'THICK')
    rp = [x for x in P['stairs'] if x['id'] == 'RP1'][0]
    RX0, RX1 = rp['box'][0], rp['box'][2]; RW = RX1 - RX0; RCL = RW - 2 * 0.10 - 0.04      # overall width / clear between Ø 40 handrails (centres 0.10 in from each edge)
    bl = rp1_bottom_landing(s, V, P, rails=False, tactile=False)[3]                     # R17-A6: bottom landing from yaml (= S_calc RP1-LB) at +0.20
    V.fill([(-4.98, 103.95), (-4.43, 103.95), (-4.43, 104.15), (-4.98, 104.15)], 0.2); pb6 = P['S']['fdn'].get('ped_boxes', {}).get('BPP-003', [-5.08, 103.85, -4.33, 104.25])   # R21-A1: real 6/A pedestal box from S_calc
    V.pline([(pb6[0], pb6[1]), (pb6[2], pb6[1]), (pb6[2], pb6[3]), (pb6[0], pb6[3])], 'MED', True)
    leader(s, V.P((-4.70, 104.05)), (V.P((-4.70, 104.05))[0] + 8, V.P((-4.70, 104.05))[1] - 21), 'เสาโครงหลัก 6/A 7/A 8/A หุ้ม ค.ส.ล. ถึง +0.85 (7/A 8/A ตอม่อชิด PK-R / S-102)')
    for e_ in P['S']['fdn'].get('ped_ecc', []):                                                  # R22-A1: eccentric pedestals 7/A 8/A under PK-R (S_calc boxes)
        if not str(e_.get('grid', '')).endswith('/A'): continue
        b_ = e_['box']; xc_ = (b_[0] + b_[2]) / 2 - e_['dx']; yc_ = (b_[1] + b_[3]) / 2
        V.fill([(xc_ - 0.275, yc_ - 0.10), (xc_ + 0.275, yc_ - 0.10), (xc_ + 0.275, yc_ + 0.10), (xc_ - 0.275, yc_ + 0.10)], 0.2)
        V.pline([(b_[0], b_[1]), (b_[2], b_[1]), (b_[2], b_[3]), (b_[0], b_[3])], 'MED', True)
    _guard_band(V, (RX0, 103.60), (-5.59, 103.60)); _guard_band(V, (RX0, 103.60), (RX0, rp['runs'][0][0] + 2.4))
    for xh in (RX0 + 0.10, RX1 - 0.10): V.line((xh, rp['runs'][0][0] - 0.3), (xh, rp['runs'][1][1] + 0.3), 'THIN')
    leader(s, V.P((-5.19, 112.5)), (V.P((-5.19, 112.5))[0] + 14, V.P((-5.19, 112.5))[1] - 6), 'ราวจับ 2 ข้าง (เส้นบาง)')
    leader(s, V.P((RX0, 106.4)), (V.P((RX0, 106.4))[0] + 12, V.P((RX0, 106.4))[1] - 32), 'GR1-R ด้านนอกช่วงต่างระดับ ≥ 0.60 (ราวจับ 0.80/0.90 ด้านใน + ขอบกันล้อ 0.10)')
    leader(s, V.P((-6.1, 103.60)), (V.P((-6.1, 103.60))[0] - 6, V.P((-6.1, 103.60))[1] + 14), 'GR1-R ราวกันตก 1.10 ซี่ RB16 @110 (ต่างระดับ 0.80)', ha='r')
    g2 = f2['GN']; sw = next((d for d in f2['sides'] if d.get('id') == 'SW-N'), {})
    if g2:
        qg = V.P(((g2['x'][0] + g2['x'][1]) / 2, g2.get('post_y', g2['y']))); leader(s, qg, (qg[0] - 6, qg[1] + 15), f"{g2['id']} 1.10 ติดข้าง {sw.get('id', 'SW-N')} (1A / S-501 รูป 4)", ha='r')
    e8 = next((w for w in P['S'].get('walk_ends', []) if w.get('id') == 'EW-E8'), {}); ky = e8.get('kerb', {}).get('y', [117.43, 117.63])
    V.pline([(-4.0, ky[0]), (-1.97, ky[0]), (-1.97, ky[1]), (-4.0, ky[1])], 'MED', True)                             # EW-E8 kerb 200 to +1.00
    yg_ = (ky[0] + ky[1]) / 2; _guard_band(V, (-4.00, yg_), (-1.97, yg_))
    for xp in walk_end_posts(e8): V.pline([(xp - 0.075, yg_ - 0.075), (xp + 0.075, yg_ - 0.075), (xp + 0.075, yg_ + 0.075), (xp - 0.075, yg_ + 0.075)], 'THIN', True)
    q0 = V.P((-3.0, yg_)); leader(s, q0, (q0[0] + 6, q0[1] - 12), f"{e8.get('id', 'EW-E8')} ขอบ 200 + GR1-W {e8.get('gr_n', 3)} ต้น (ต่างระดับ {e8.get('drop', 0.80):.2f})")
    for y_a in (104.90, 116.90): V.fill([(RX0, y_a), (RX1, y_a), (RX1, y_a + 0.30), (RX0, y_a + 0.30)], 0.55)
    q = V.P((-4.52, 109.0)); s.text(q[0], q[1], 'PL1 ขอบ PK-R +1.00 ดิน +0.90', 2.0, ha='c', va='m', mask=True, kind='note')
    ys = [rp['top_landing'][1], rp['top_landing'][3], rp['runs'][0][1], rp['runs'][1][0], rp['runs'][1][1], bl]
    D.x_chain(s, V, bl, [RX0, RX1, -4.00], off=4.0, chain='rpx')            # R11-S09: inside view 1 (across the bottom landing)
    for a, b in zip(ys[:-1], ys[1:]): s.dim(V.P((RX0, a)), V.P((RX0, b)), 8.0, value=b - a, chain='rpy')
    s.dim(V.P((RX0, ys[0])), V.P((RX0, ys[-1])), 14.0, value=ys[-1] - ys[0], chain='rpy_total')
    s.dim(V.P((RX0 + 0.12, 110.55)), V.P((RX1 - 0.12, 110.55)), 0.0, value=round(RCL, 2), chain='rpcl', h=2.0)   # clear between handrail faces
    D.level_mark(s, V.P((-5.4, 104.8)), '+1.00'); D.level_mark(s, V.P((-5.9, 116.9)), '+0.20')
    q = V.P((-3.0, 103.2)); s.text(q[0], q[1], 'ลานหน้า +1.00', 2.0, ha='c', va='m', mask=True, kind='note')
    q = V.P((-1.97, 112.0)); s.text(q[0], q[1] - 1.0, 'แนวผนังกระจก G1', 2.0, ha='c', va='t', kind='note')
    EU_ = [u for u in (P['E'].get('ext_exit') or {}).get('units', []) if u.get('kind') == 'EMB' and 98.6 < u['at'][1] < 117.6]   # R16: E_calc ext_exit bulkheads (E-401) shown in view 1
    for u in EU_:
        q_ = V.P(tuple(u['at'])); s.circle(q_, 0.9, 'THIN'); s.fill([(q_[0] - 0.55, q_[1] - 0.55), (q_[0] + 0.55, q_[1] - 0.55), (q_[0] + 0.55, q_[1] + 0.55), (q_[0] - 0.55, q_[1] + 0.55)], 0.0)
    if EU_:
        u = min(EU_, key=lambda u: abs(u['at'][1] - 110.65)); q_ = V.P(tuple(u['at']))
        leader(s, q_, (q_[0] + 6, q_[1] - 7.2), f"EMB IP65 +{u['z'][0]:.2f} x {len(EU_)} (E-401)")
    s.view_title(40, 200, 'ผัง ST2 + RP1 / ST1 ที่รูป 4', '1:100', num='1')
    # longitudinal profile of RP1, 1:100 (R15: 1:50 -> 1:100 to make room for ST1 views 4-6)
    k = 10.0; X0, Z0 = 34.0, 166.0; ya = rp['top_landing'][1]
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
    yg = r1a + 2.4; zg = 1.0 - 2.4 / 12                      # GR1-R on the outer side while the drop to +0.20 is >= 0.60
    s.pline([(px(ya), pz(2.10)), (px(r1a), pz(2.10)), (px(yg), pz(zg + 1.10))], 'MED')
    s.pline([(px(ya), pz(1.10)), (px(r1a), pz(1.10)), (px(yg), pz(zg + 0.10))], 'THIN')
    for y in np.arange(ya, yg + 0.01, (yg - ya) / math.ceil((yg - ya) / 1.20)):
        z = np.interp(y, [p[0] for p in prof], [p[1] for p in prof]); s.line((px(y), pz(z)), (px(y), pz(z + 1.10)), 'MED')
    for y in np.arange(ya + 0.11, yg, 0.11):
        z = np.interp(y, [p[0] for p in prof], [p[1] for p in prof]); s.line((px(y), pz(z + 0.10)), (px(y), pz(z + 1.10)), 'XTHIN')
    s.dim((px(ya), pz(1.0)), (px(ya), pz(2.10)), -4.0, value=1.10, chain='gr1r')
    leader(s, (px(ya + 1.2), pz(2.10)), (px(ya + 1.2) + 10, pz(2.10) + 6), 'GR1-R ราวกันตก 1.10 ซี่ RB16 @110 ด้านนอก (ต่างระดับ ≥ 0.60) A-501')
    for (a, b), z0, z1 in (((r1a, r1b), 1.0, 0.6), ((r2a, r2b), 0.6, 0.2)):
        q = (px(a + (b - a) * 0.72), pz(z0 + (z1 - z0) * 0.72) + 2.5); s.text(q[0], q[1], 'ลาด 1:12', 2.0, ha='c', va='b', kind='note')
    for y, z in ((ya + 0.4, 1.0), (r1b + 0.3, 0.6), (r2b + 1.35, 0.2)):
        D.level_mark(s, (px(y), pz(z) + 0.2), lv(z))
    s.dim((px(r2b + 0.3), pz(0.2)), (px(r2b + 0.3), pz(1.1)), 2.5, value=0.90, chain='hr1')
    s.dim((px(r2b + 0.3), pz(0.2)), (px(r2b + 0.3), pz(1.0)), 6.5, value=0.80, chain='hr2')
    it2 = [((px(r1a + 1.5), pz(1.0 - 1.5 / 12 - 0.07)), 'พื้น ค.ส.ล. 0.15 ม. ผิวกันลื่น บนดินบดอัด 95 %')]
    leader(s, (px(r2a + 2.0), pz(0.6 + 0.9 - 2.0 / 12 * 0.4)), (px(r2a + 2.0) + 4, pz(1.6) + 7), 'ราวจับสแตนเลส Ø 40 มม. สูง 0.80 / 0.90 ม.')
    labels(s, it2 + rp1_edge_elev(s, P, px, pz, k), 96.0, 155.0, 124.0, w=74)
    s.view_title(26, 119, 'รูปตัดตามยาว RP1 + ผนังขอบ', '1:100', num='2')
    rp1_edge_section(s, P)
    st1_views(s, P)
    s.ref('A-101'); s.ref('S-105'); s.ref('S-501')
    fs1, fs2 = front_stair(P, 'ST1'), front_stair(P, 'ST2'); H1 = st1_head(P, fs1); B1 = fs1['B']; wk1 = fs1['st'].get('walk', fs1['box'][1::2])
    HA = fs1['HA']; ft1 = fs1['ft']; F1 = fs1['F']; CE = P['S'].get('court_edge', {}); GA = CE.get('gr1w_anchor', {}); PKO = P['S'].get('planter_kerb', {}).get('outer', {})
    PKR = (P['S'].get('planter_kerb', {}).get('rp1') or [{}])[0]; WE = {w.get('id'): w for w in P['S'].get('walk_ends', [])}; g2 = fs2['GN']
    yy_ = lambda v: ' / '.join(f'{y:.2f}' for y in v); court = next((g for g in CE.get('segs', []) if g.get('kind') == 'court'), {'y': [90.40, 95.60], 'wall_t': 0.2})
    lanes = lambda f: ' / '.join(f'{b - a - 0.04:.2f}' for a, b in zip(f['rail_c'][:-1], f['rail_c'][1:]))
    r_st = (f"{fs1['n']} ลูกตั้ง x {fs1['rh'] * 1000:.0f} มม. ({lv(fs1['z0'])} → {lv(fs1['z1'])}) ลูกนอน {fs1['tr']:.2f} ม. กว้าง {F1.get('width', 4.20):.2f} ม. ค.ส.ล. (S-105): ลูกตั้งแรก x {min(fs1['rx']):.2f} บนฐานตีน {ft1.get('id', 'ST-T')} x {ft1.get('x', [0, 0])[0]:.2f}..{ft1.get('x', [0, 0])[1]:.3f}"
            f" (≤ 150 / ≥ 0.28)"
            f" / ลูกตั้ง x {' '.join(f'{v:.2f}' for v in fs1['gb2a'].get('riser_on', []))} บน GB2-ST {lv(fs1['gb2a'].get('top', 0.47))} (S-501 รูป 5) / ลูกนอนบนสุด = หลัง GB2 x -4.00 {F1.get('top', {}).get('z', 0.84):+.3f} (ยกกรง {F1.get('top', {}).get('raise_mm', 17)} มม.) / ข้าง ST1: ปลายกระบะ PL1-R 100 สองข้าง ST2: ใต้ PL1-R เหนือ SW-N 150 (กันดินชานพัก RP1)"
            f" / ผิวทรายล้างกันลื่น จมูกแถบกันลื่นสีตัดกัน 50 มม. / แผ่นปุ่มเตือน 0.30 ม. เต็มช่วงทางเดิน ห่างขั้นแรกและสุดท้าย 0.30 ม.")
    R10 = {it_['id']: it_ for it_ in P['S'].get('r10', {}).get('items', [])}; PR1, PR2 = post_roles(fs1), post_roles(fs2)
    rsec = (HA.get('rail_chk') or {}).get('sec') or R10.get('HR-ST-R', {}).get('sec', 'SUS304 Ø40x3.0')
    pG = PR1.get('G') or dict(sec=R10.get('GR-ST', {}).get('sec', 'SUS304 Ø60.5x3.9').replace('SUS304 ', ''), hef=100, n=6, ys=[82.55, 83.70, 86.30])
    pH = PR1.get('H') or PR2.get('H') or dict(sec=R10.get('HR-ST', {}).get('sec', 'SUS304 Ø60.5x3.0').replace('SUS304 ', ''), hef=80, n=8, ys=[])
    nH = sum(p_.get('n', 0) for p_ in (PR1.get('H', {}), PR2.get('H', {}))) or pH['n']
    r_hr = (f"{rsec} สูง 0.90 จากแนวจมูก ST1 {len(fs1['rails_y'])} แนว ST2 {len(fs2['rails_y'])} แนว ต่อเนื่อง ยื่นเลยขั้นแรก-สุดท้าย 0.30 ม. ปลายงอลง (กฎกระทรวงสิ่งอำนวยความสะดวก 2548) / เสา SUS304 x {yy_(fs1['posts_x'])} บน {HA.get('plate', 'PL10x150x150').split(' ')[0]} 4-M10 A4-70 (S-501 รูป 2):"
            f" เสาราวกั้น {B1.get('id', 'GR-ST')} {pG['sec']} hef {pG['hef']:.0f} ST1 y {yy_(sorted(pG['ys']))} ({pG['n']} ต้น) / เสาราวจับ {pH['sec']} hef {pH['hef']:.0f} = " + (f"ST2 เท่านั้น {nH} ต้น" if not PR1.get('H') else f"{nH} ต้น ST1 y {yy_(sorted(PR1['H']['ys']))} + ST2") +
            f" / ST1 เสาแนว y {yy_(fs1['rails_y'])} = ขอบทางเดิน (GR-ST) ราวจับเยื้องเข้าทางเดิน ขายึด Ø16 ศก.เสา-ศก.ราว {HA.get('rail_off', 80)} มม. → ศก.ราว y {yy_(fs1['rail_c'])} ห่างซี่ GR-ST {HA.get('rail_clear_infill', 52)} มม. (≥ 50) ทางเดียว สุทธิ {lanes(fs1)} ≥ 1.50 [ตรวจยืนยัน] (2 ช่อง = {((fs1['rail_c'][-1] - fs1['rail_c'][0]) - 0.04 * 3) / 2:.2f} < 1.20) (รูป 4A) / ST2 แนว y {yy_(fs2['rails_y'])} ช่องสุทธิ {lanes(fs2)} ม.")
    r_hd = (f"ค้ำยันผนังแนว A ({', '.join(fs1['HD'].get('braces', ['VB011', 'VB013']))}) ที่ระนาบค้ำยัน x {H1['x'] if H1 else -4.683:.3f} (ผิว -4.626): จากแนวจมูก {lv(H1['zt'] if H1 else 0.72)} ระยะศีรษะต่ำสุด {H1['low'][0] if H1 else 0.98:.2f} ม. (y {H1['low'][1] if H1 else 82.40:.2f}) → เปิดให้เดินเฉพาะ y {wk1[0]:.2f}-{wk1[1]:.2f} กว้าง {wk1[1] - wk1[0]:.2f} ม."
            f" ระยะศีรษะที่ขอบทางเดิน {' / '.join(f'{c:.2f}' for _, c in (H1['at'] if H1 else []))} ม. ≥ {fs1['st'].get('head_req', 2.10):.2f} (กฎกระทรวงฉบับที่ 55 ข้อ 23 [ตรวจยืนยัน]) / เขต y {fs1['box'][1]:.2f}-{wk1[0]:.2f} และ {wk1[1]:.2f}-{fs1['box'][3]:.2f} ปิดด้วยราวกั้น {B1.get('id', 'GR-ST')} สูง {B1.get('h', 1.10):.2f}"
            f" สามด้าน / ปลายที่ผนัง PL1-R {B1.get('n_end', 4)} จุด FB40x8 ห่างผนัง 20 + หู PL6 รูยาว ±10 + 1-M10 A4-70 ทะลุผนังที่ {lv(B1.get('end_z', 0.95))} + แผ่นหลัง PL6x60x60 (S-501 รูป 3)")
    r_gw = (f"ทางเดิน +1.00 ต่างระดับ {CE.get('h', 0.80):.2f} ม. ถึงลาน +0.20: ขอบคอร์ต EW-C {court.get('wall_t', 0.2) * 1000:.0f} มม. x {CE.get('x', -5.59):.2f} y {court['y'][0]:.2f}-{court['y'][1]:.2f} เสา {GA.get('n', 6)} ต้น"
            + ''.join(f" / {w}: ขอบ {WE[w].get('kerb', {}).get('t', 0.2) * 1000:.0f} y {WE[w].get('y', 0):.2f} x -4.00 ถึงแนวกระจก G1 เสา {WE[w].get('gr_n', 3)} ต้น x {yy_(walk_end_posts(WE[w]))}" for w in ('EW-E1', 'EW-E8') if w in WE)
            + f" / ราวกันตกสูง 1.10 ม. แบบ GR1 ซี่ RB16 @ 110 มม. เสา {GA.get('post', 'SHS50x50x3.2 @ ≤ 1.20')} แผ่นฐาน {GA.get('plate', 'PL8x150x150')} {GA.get('anchors', '4-M10')} ที่ x {GA.get('at_x', -5.49):.2f} (A-501 / S-105)")
    r_pl = (f"ด้านนอก {PKO.get('id', 'EW-P')} ผนัง ค.ส.ล. {PKO.get('t', 0.10) * 1000:.0f} มม. x {PKO.get('x', -5.59):.2f} บนส้น EW / ข้างทางลาด RP1 {PKR.get('id', 'PK-R')} ขอบ 100 x {'..'.join(f'{v:.2f}' for v in PKR.get('kerb', {}).get('x', [-5.09, -4.99]))} y {'-'.join(f'{v:.2f}' for v in PKR.get('y', [105.5, 117.63]))} (GB2 A ขยาย)"
            f" / หลังขอบ {lv(PKO.get('top', 1.0))} ดินปลูก {lv(PKO.get('soil', 0.9))} / ภายในทากันซึมชนิดยืดหยุ่น 2 ชั้นถึงหลังขอบ + แผ่นป้องกันราก / กรวดระบายน้ำ 0.10 ม. + แผ่นใยสังเคราะห์ / รูระบาย PVC Ø 50 มม. @ 1.50 ม. ออกรางระบายน้ำรอบอาคาร (SN-103) / ไม่ใช่ทางเดิน")
    rows = [['ST1 / ST2', r_st, 'L'], ['ราวจับ ST1 ST2', r_hr, 'L'], ['ST1 ระยะศีรษะ', r_hd, 'L'],
            ['GR1-R ราวกันตก RP1', f'ขอบชานพักบน (x {RX0:.2f} ถึง -5.59 ที่ y 103.60 และ x {RX0:.2f} y 103.60-105.50) และด้านนอกช่วงแรกถึง y 107.90 (ต่างระดับ ≥ 0.60 ม.): ราวกันตกสูง 1.10 ม. ซี่ RB16 @ 110 มม. แบบ GR1 (A-501) ยาวรวม {(-5.59 - RX0) + 1.90 + 2.40:.2f} ม. / ด้านในราวจับ 0.80 และ 0.90 ม. ต่อเนื่อง / ขอบกันล้อ 0.10 ม.' + (f" / ต่อเหนือ ST2: {g2['id']} x {g2['x'][0]:.2f}..{g2['x'][1]:.2f} (R15-A8) เสา {g2.get('post', 'SHS50x50x3.2').split(' ')[0]} x {yy_(g2.get('posts_x', []))} ข้าง SW-N ด้านบันได ศก. y {g2.get('post_y', g2['y'] - 0.035):.3f} บน {g2.get('plate', 'PL10x150x220').split(' ')[0]} 4-M12 ฝังหล่อ (S-501 รูป 4 / 1A) ห่างผิวราวจับ ST2 y {max(fs2['rails_y']):.2f} {((g2.get('post_y', g2['y'] - 0.035) - 0.025) - (max(fs2['rails_y']) + 0.02)) * 1000:.0f} มม." if g2 else ''), 'L'],
            ['ผนังกันดินขอบ RP1', (lambda E: f"ด้านนอก (ถนน) ตลอดทางลาดและชานพัก y 103.60-116.60 + ขอบเหนือชานพักบน: ผนัง ค.ส.ล. {E['ts'] * 1000:.0f} มม. x {E['x_face']:.2f} ถึง {E['x_in']:.2f} หลังขอบ {lv(E['kerb'])} บนฐาน {E['B']:.2f} x {E['tf']:.2f} ม. x {E['toe_x']:.2f} ถึง {E['heel_x']:.2f} หลังฐาน {lv(E['z_ftop'])} / FS พลิก {E['fs_o']:.2f} เลื่อน {E['fs_s']:.2f} (แรงเสียดทานใต้ฐานอย่างเดียว ไม่คิดแรงต้านด้านหน้า) แรงแบก {E['q']:.0f} kPa (S_calc RP1-EW) / ร่องท่อรวม Ø 200 x -7.75 ถึง -7.25 ก้น -0.57 อยู่นอกแนว 1:1 จากมุมล่างฐาน (ระยะผิวท่อถึงปลายฐาน 0.36 ในรูป 3) วางท่อก่อนเทฐาน / หลังผนังตามทางลาด + 0.10 เสาเอ็น 200 ใต้เสา GR1-R / ปลอก Ø 150 + ฐานหนา -0.65 ที่ y 106.80 / 113.80 (รูป 2 รูป 3)")(P['S']['r10']['rp1_edge']), 'L'],
            ['GR1-W ทางเดินหน้า', r_gw, 'L'],
            ['กระบะต้นไม้ PL1', r_pl, 'L'],
            ['RP1', f'ลาด 1:12 สองช่วง 4.80 ม. ชานพักกลาง 1.50 ม. รวมความยาวทางลาด 11.10 ม. ชานพักบน 1.90 x {-4.00 - RX0:.2f} ม. ชานพักล่าง {RW:.2f} x 1.50 ม. ที่ +0.20 (RP1-LB S-103) พื้นเรียบไม่มีสิ่งกีดขวาง สุทธิระหว่างผิวราวจับ {RCL:.2f} ม. (ทางลาดยาวตั้งแต่ 6 ม. ต้องกว้างสุทธิ ≥ 1.50 ม. กฎกระทรวงสิ่งอำนวยความสะดวก 2548 ข้อ 8 [ตรวจยืนยันเลขข้อ]) (แก้จากดีไซน์ F6 / R9-A02 ขยายออกด้านถนน ขอบในคงที่ x {RX1:.2f}) / ราวจับ SUS Ø 40 สองข้าง สูง 0.80 และ 0.90 ม. ยื่นเลยปลาย 0.30 ม. / แผ่นปุ่มเตือน 0.30 ม. เต็มความกว้าง ห่างต้น/ปลายทางลาด 0.30 ม. / ขอบกันล้อ ค.ส.ล. 0.10 ม. ด้านที่ไม่ติดผนัง / ทางลาดยาวเกิน 6.0 ม. ต้องมีชานพัก', 'L']]
    yy = s.table(26, 108, [('รายการ', 26, 'l'), ('ข้อกำหนด', 282, 'l'), ('งบ', 12, 'c')], rows, h=2.0, wrap=True)
    st1_rail_sketch(s, fs1)
    if g2: st2_north_inset(s, P, fs2, g2, next((d for d in fs2['sides'] if d.get('id') == 'SW-N'), {}))      # last: its white window masks the 1:100 lines
    return s

def rp1_edge_section(s, P):
    """R10-A01 / R11-S01 S02 A07 A08: retaining edge wall along the outer (road) side of RP1, 1:50, from S_calc r10.rp1_edge.
    Section at the top landing (kerb +1.10) through a GR1-R post: footing B (no passive: front collector trench in front of the toe),
    collector trench + lean concrete + pipe, pilaster 200 under the post plate; the sleeve thickening is shown dashed (y 106.80 / 113.80 only)."""
    E = P['S']['r10']['rp1_edge']; k = 20.0; XC = -7.50; RP = 0.10                         # front collector centre x / radius (SN, coordinator R10)
    X = lambda x: 258.0 + (x + 7.70) * k; Z = lambda z: 238.0 + (z + 0.55) * k; Q = lambda x, z: (X(x), Z(z))
    xf, xi, xt_, xh = E['x_face'], E['x_in'], E['toe_x'], E['heel_x']
    TX0, TX1, TB = -7.75, -7.25, -0.57; sl = E['sleeves']; il0 = sl[0]['il_coll']        # collector trench (SN) / invert at the first sleeve
    s.pline([Q(xt_, E['z_fbot']), Q(xh, E['z_fbot']), Q(xh, E['z_ftop']), Q(xi, E['z_ftop']), Q(xi, 0.85), Q(-6.00, 0.85)], 'THICK')
    s.pline([Q(-6.00, 1.00), Q(xi, 1.00), Q(xi, E['kerb']), Q(xf, E['kerb']), Q(xf, E['z_ftop']), Q(xt_, E['z_ftop']), Q(xt_, E['z_fbot'])], 'THICK')
    s.pline([Q(xt_, E['z_fbot']), Q(xt_, E['thick_bot']), Q(xh, E['thick_bot']), Q(xh, E['z_fbot'])], 'HIDDEN')           # local thickening at the sleeves
    zc0, zc1 = sl[0]['zc_toe'], sl[0]['zc_heel']
    for dz in (-0.075, 0.075): s.line(Q(xt_, zc0 + dz), Q(xh, zc1 + dz), 'HIDDEN')                                          # Ø 150 sleeve (falls 1:100 to the collector)
    s.pline([Q(xf - 0.05, E['z_ftop']), Q(xf - 0.05, E['kerb']), Q(xf, E['kerb'])], 'HIDDEN')                               # pilaster 200 (50 outward) under the post
    s.line(Q(-6.00, 0.80), Q(-6.00, 1.05), 'THIN')                                         # break
    s.line(Q(-7.85, 0.20), Q(TX0, 0.20), 'MED'); s.line(Q(TX1, 0.20), Q(xf - 0.05, 0.20), 'MED')   # outside grade (front yard +0.20)
    s.pline([Q(TX0, 0.20), Q(TX0, TB), Q(TX1, TB), Q(TX1, 0.20)], 'MED')                  # collector trench
    s.fill([Q(TX0, TB), Q(TX1, TB), Q(TX1, TB + 0.05), Q(TX0, TB + 0.05)], 0.55)            # lean concrete 50 under the pipe bedding
    s.fill([Q(xt_, E['z_fbot'] - 0.05), Q(xh, E['z_fbot'] - 0.05), Q(xh, E['z_fbot']), Q(xt_, E['z_fbot'])], 0.55)   # lean concrete 50 under the footing
    s.line(Q(xt_, E['z_fbot'] - 0.05), Q(xt_ - (E['z_fbot'] - 0.05 - TB), TB), 'XTHIN')     # 1:1 line from the footing corner: clear of the trench
    for x in np.arange(-6.60, -6.05, 0.12): s.line(Q(x, 0.85), Q(x + 0.08, 0.20 + (x + 6.6) * 0.0), 'XTHIN')     # compacted fill hatch
    s.line(Q(xi - 0.04, E['z_fbot'] + 0.06), Q(xi - 0.04, E['kerb'] - 0.04), 'MED'); s.line(Q(xi - 0.04, E['z_fbot'] + 0.06), Q(xi + 0.20, E['z_fbot'] + 0.06), 'MED')   # stem bar + hook
    for zb in (E['z_fbot'] + 0.05, E['z_ftop'] - 0.05): s.line(Q(xt_ + 0.05, zb), Q(xh - 0.05, zb), 'MED')
    for x in (xt_ + 0.08, -6.40, xh - 0.08): s.circle(Q(x, E['z_fbot'] + 0.07), 0.5, 'MED', fillc='#000')
    xp = (xf - 0.05 + xi) / 2; s.rect(X(xp - 0.06), Z(E['kerb']), 0.12 * k, 0.2, 'MED')    # PL10x120 centred on the 200 pilaster
    for d in (-0.03, 0.03): s.line(Q(xp + d, E['kerb']), Q(xp + d, E['kerb'] - 0.30), 'THIN')
    s.rect(X(xp - 0.025), Z(E['kerb']) + 0.2, 0.05 * k, (1.70 - E['kerb']) * k - 0.2, 'MED')  # SHS50 post (cut at the break)
    s.line(Q(xp - 0.12, 1.70), Q(xp + 0.12, 1.74), 'THIN')
    c = Q(XC, il0 + RP); s.circle(c, RP * k, 'MED'); s.line((c[0] - 1, c[1]), (c[0] + 1, c[1]), 'XTHIN'); s.line((c[0], c[1] - 1), (c[0], c[1] + 1), 'XTHIN')
    s.dim(Q(TX0, -0.70), Q(TX1, -0.70), -2.5, value=round(TX1 - TX0, 2), chain='rpe1', h=2.0)
    s.dim(Q(TX1, -0.70), Q(xt_, -0.70), -2.5, value=round(xt_ - TX1, 2), chain='rpe1', h=2.0)
    s.dim(Q(xt_, -0.70), Q(xh, -0.70), -2.5, value=round(xh - xt_, 2), chain='rpe1', h=2.0)
    s.dim(Q(XC + RP, 0.30), Q(xt_, 0.30), 0.0, value=round(xt_ - XC - RP, 2), chain='rpe4', h=2.0)                    # pipe face -> toe (the 0.36 of the table)
    s.line(Q(XC + RP, il0 + 2 * RP + 0.02), Q(XC + RP, 0.28), 'XTHIN'); s.line(Q(xt_, E['z_ftop'] + 0.02), Q(xt_, 0.28), 'XTHIN')    # pipe face -> toe (the 0.36 of the table)
    s.dim(Q(xf - 0.05, E['kerb']), Q(xf - 0.05, 0.20), -2.0, value=round(E['kerb'] - 0.20, 2), chain='rpe3', h=2.0)
    for z, t in ((E['kerb'], lv(E['kerb'])), (1.00, '+1.00'), (0.20, '+0.20'), (E['z_ftop'], lv(E['z_ftop'])), (E['z_fbot'], lv(E['z_fbot'])), (TB, lv(TB))):
        if z == 1.00: s.text(X(-6.45), Z(z) + 0.5, t, 2.0, ha='c', va='b', kind='level')
        else: s.text(X(-7.85) - 0.8, Z(z), t, 2.0, ha='r', va='m', kind='level')
    s.text(X(XC), Z(-0.465), 'Ø 200', 2.0, ha='c', va='m', kind='note')
    labels(s, [(Q(xp, 1.55), f"GR1-R SHS50 บน PL10x120 + 4-DB12 เสาเอ็น {E['pil']['t']} (ยื่นออก 50 ยาว {E['pil']['L']:.2f}) หุ้มข้าง {E['pil']['cover']:.0f} มม."),
               (Q(xi - 0.04, 0.60), f"ผนัง {E['ts'] * 1000:.0f} ด้านนอก x {xf:.2f} หลังผนังดูรูป 2"),
               (Q(-6.30, 0.92), 'พื้นทางลาด 0.15 บนดินถมบดอัด'),
               (Q(-6.40, -0.15), f"ฐาน {E['B']:.2f} x {E['tf']:.2f} บนคอนกรีตหยาบ 50 / ไม่คิดแรงต้านด้านหน้า"),
               (Q(-6.20, E['thick_bot'] + 0.02), f"ที่ปลอก: ฐานหนา {lv(E['thick_bot'])} ปลอก Ø 150"),
               (Q(TX1 - 0.05, TB + 0.10), f"ร่องท่อรวม 0.50 ก้น {lv(TB)} คอนกรีตหยาบ 50 ท้องท่อ {lv(il0)} (y {sl[0]['y']:.2f})")],
           294, 282, 228, w=50)
    s.view_title(232, 219, 'ผนังกันดินขอบ RP1 (ตัดชานพักบน)', '1:50', num='3')

def rp1_edge_elev(s, P, px, pz, k=20.0):
    """R11-S01 / A07: outer face of the RP1 edge wall seen from the road, on the longitudinal profile (view 2): wall top (= ramp + 0.10),
    footing, local thickenings + Ø 150 sleeves of the two ramp laterals (centre at the outer face, invert of the collector)."""
    E = P['S']['r10']['rp1_edge']
    s.pline([(px(y), pz(z)) for y, z in E['kerb_prof']], 'MED')
    y0, y1 = E['kerb_prof'][0][0], E['kerb_prof'][-1][0]
    s.pline([(px(y0), pz(E['kerb_prof'][0][1])), (px(y0), pz(E['z_fbot'])), (px(y1), pz(E['z_fbot'])), (px(y1), pz(E['kerb_prof'][-1][1]))], 'THIN')
    s.line((px(y0), pz(E['z_ftop'])), (px(y1), pz(E['z_ftop'])), 'HIDDEN')
    for sl in E['sleeves']:
        s.pline([(px(sl['y0']), pz(E['z_fbot'])), (px(sl['y0']), pz(E['thick_bot'])), (px(sl['y1']), pz(E['thick_bot'])), (px(sl['y1']), pz(E['z_fbot']))], 'MED')
        s.circle((px(sl['y']), pz(sl['zc_toe'])), 0.075 * k, 'MED')
    a = E['sleeves'][0]; b = E['sleeves'][1]
    its = [((px(a['y']), pz(a['zc_toe'])), f"ปลอก PVC Ø 150 ศก. {lv(a['zc_toe'])} / {lv(b['zc_toe'])} ที่ผิวนอก ลาด 1:100 / ท่อรวมท้อง {lv(a['il_coll'])} / {lv(b['il_coll'])}")]
    its.append(((px(a['y1']) - 0.5, pz(E['thick_bot']) + 0.5), f"y {a['y']:.2f} / {b['y']:.2f}: ฐานหนาเฉพาะที่ถึง {lv(E['thick_bot'])} ยาว {E['thick_len']:.2f} (หุ้มปลอก ≥ 0.15) + 2-DB12 ยาว 1.00 รอบปลอก"))
    q = (px(y0 + 0.9), pz(E['kerb_prof'][0][1])); its.append((q, 'หลังผนังขอบ = ผิวทางลาด + 0.10 (+1.10 → +0.70 → +0.30) / ฐาน -0.10 ถึง -0.35 มองจากถนน'))
    return its

# ------------------------------------------------------------------ details
def leader(s, p, q, txt, ha='l', mask=False):
    s.line(p, q, 'THIN'); s.circle(p, 0.5, 'THIN', fillc='#000')
    return s.text(q[0] + (1.0 if ha == 'l' else -1.0), q[1], txt, 2.0, ha=ha, va='m', kind='note', mask=mask)

# line A spouts only over the planter strips PL1 (y 67.58-82.40 / 86.60-90.40 / 95.60-99.40), never over ST1 / ST2 / RP1 / the court;
# beside RP1 (planter x -5.09..-4.00 only) the overflow goes through a rainwater head RWH + Ø 100 overflow pipe down to the soffit, free outlet into PL1 at x -4.60
OF_LOC = {('A', 'สูง'): [71.0, 79.0, 87.5], ('B', 'สูง'): [71.0, 77.5, 84.5], ('A', 'ต่ำ'): [89.5, 97.5], ('B', 'ต่ำ'): [95.0, 101.5, 108.0, 114.0]}
OF_RWH = {('A', 'ต่ำ'): [108.5, 115.5]}
RWH_X = -4.60                      # overflow pipe drop line (same strip as DP6 / DP7, inside PL1 beside RP1)
OF_B, OF_H = 0.150, 0.075          # overflow scupper clear width; design head over the invert (invert 50 above the gutter sole, 25 freeboard to the 150 gutter rim)
def of_cap(n): return n * 1.6 * OF_B * OF_H ** 1.5 * 1000          # broad-crested weir Q = 1.6 b H^1.5 (L/s)

def of_rows(P):
    rows = []
    for r in P['SN']['rain']:
        zone = 'สูง' if 'สูง' in r['face'] else 'ต่ำ'; locs = OF_LOC[(r['side'], zone)]; rwh = OF_RWH.get((r['side'], zone), []); n = len(locs) + len(rwh)
        rows.append(dict(side=r['side'], zone=zone, Q=r['Q'], n=n, cap=of_cap(n), locs=locs, rwh=rwh, x=(-5.10 if r['side'] == 'A' else 17.12)))   # RWH inlet = same 150 x 100 weir; Ø 100 pipe 5.72 L/s > weir
    return rows

def _seg_hits_circle(a, b, c, R):
    dx, dy = b[0] - a[0], b[1] - a[1]; L2 = dx * dx + dy * dy or 1e-9
    u = max(0.0, min(1.0, ((c[0] - a[0]) * dx + (c[1] - a[1]) * dy) / L2))
    return math.hypot(a[0] + u * dx - c[0], a[1] + u * dy - c[1]) < R

def labels(s, items, xt, ytop, ybot, w=52, h=2.0, order='y', avoid=None):
    """items = [(point, text)]: leaders to a text column at xt, spread evenly from ytop to ybot in the order of the points (top first;
    order='x': rightmost point first, for points above the column).
    R16-A6 avoid = (centre, R) paper circle: a point OUTSIDE it whose straight leader would cross it gets a dog-leg leader (down past the circle bottom,
    along under it, then up to its label); those labels are ordered by the dog-leg level so the leaders do not cross."""
    def route(p):
        if not avoid: return None
        c, R = avoid
        if math.hypot(p[0] - c[0], p[1] - c[1]) <= R or not _seg_hits_circle(p, (xt - 1.0, p[1]), c, R): return None
        return R
    key = (lambda it: -it[0][0]) if order == 'x' else (lambda it: -(it[2] if len(it) > 2 else it[0][1] if route(it[0]) is None else avoid[0][1] - avoid[1] - 1.0 - 0.01 * it[0][0]))
    items = [it[:2] for it in sorted(items, key=key)]                       # optional 3rd item = paper y used for the order only (R16-A6)
    lines = [s.wrap(t, w, h) for _, t in items]; need = [len(l) * 4.8 for l in lines]
    gap = max(1.6, ((ytop - ybot) - sum(need)) / max(len(items) - 1, 1)); y = ytop
    nlow = 0
    for (p, _), ls, nd in zip(items, lines, need):
        q = (xt, y - 1.0); end = (xt - 1.0, q[1])
        if avoid and route(p) is not None and _seg_hits_circle(p, end, *avoid):
            c, R = avoid; yb = c[1] - R - 1.5 - 1.2 * nlow; nlow += 1; xr = c[0] + R + 1.5 + 1.2 * nlow
            s.pline([p, (p[0], yb), (xr, yb), end], 'THIN')
        else:
            s.line(p, end, 'THIN')
        s.circle(p, 0.5, 'THIN', fillc='#000')
        s.mtext(xt, y, ls, h, lh=2.4, kind='note', mask=True); y -= nd + gap

def d02_text(P):
    """R13-A2: D02 slot drain / trap box / pipe route text, all read from SN_calc storm.front.d02 (route, beam crossing or sleeve, end point)."""
    D = P['SN']['storm']['front'].get('d02', {}); CL = P['SN']['storm']['front'].get('gb_clash', {})
    sl = D.get('slot') or [[0, 0], [0, 0]]; rt = D.get('route') or [D.get('box', [0, 0])]; bx = D.get('box', rt[0])
    t = f"D02 เท่านั้น: slot drain กว้าง {D.get('slot_w', 0.15) * 1000:.0f} มม. x {sl[0][0]:.2f} y {sl[0][1]:.2f}-{sl[-1][1]:.2f} (หน้า GB1 ด้านคอร์ต)"
    t += f" → กล่องดัก {D.get('box_out', 0.30):.2f} x {D.get('box_out', 0.30):.2f} ({bx[0]:.2f}, {bx[1]:.2f}) รับน้ำ {lv(D.get('inv0', 0))}"
    if isinstance(D.get('box_bot'), (int, float)): t += f" ก้นกล่อง {lv(D['box_bot'])}"
    if 'D02 box' in CL: t += f" ห่าง GB1 {CL['D02 box']:.3f}"
    if D.get('flap'): t += ' + flap valve'
    inv_o = D.get('inv_out')
    t += f" → PVC Ø {D.get('nom', 100)}" + (f" ท้อง {lv(inv_o)}" if isinstance(inv_o, (int, float)) else '') + (f" ยาว {D['L']:.2f} ม." if 'L' in D else '')
    if len(rt) > 2: t += ' แนว ' + ' → '.join(f"({q[0]:.2f}, {q[1]:.2f})" for q in rt[1:-1])
    cr = [c for c in (D.get('cross') or []) if isinstance(c, dict)]
    if cr:                                                                      # pipe passes under the grade beam(s)
        t += ' ' + ' / '.join(f"ลอดใต้ {c.get('beam', 'GB')}" + (f" x {c['at'][0]:.2f}" if c.get('at') else '') + (f" หลังท่อ {c['crown']:+.2f} < ท้องคาน {c['bottom']:+.2f}" if 'crown' in c and 'bottom' in c else '') for c in cr)
        if D.get('no_sleeve'): t += ' ไม่มีปลอก'
    elif D.get('no_sleeve'):
        t += ' ลอดใต้ GB2' + (f" หลังท่อ {D['crown_gb2']:+.2f}" if isinstance(D.get('crown_gb2'), (int, float)) else '') + ' ไม่มีปลอก'
    elif isinstance(D.get('sleeve'), (int, float)) and 'sleeve_x' in D:        # pipe through a sleeve in the beam
        t += f" ปลอก Ø {D['sleeve']} ใน GB2 x {D['sleeve_x']:.2f}" + (f" (ศก. {lv(D['sleeve_c'])})" if 'sleeve_c' in D else '')
    end = rt[-1]; inv_e = D.get('inv_end', D.get('inv_ip', D.get('inv_dp')))
    it_ = str(D.get('into', 'บ่อพัก')).split(' (')[0]
    t += f" → {it_} " + (f"x {end[0]:.2f}" if f"{end[1]:.2f}" in it_ else f"({end[0]:.2f}, {end[1]:.2f})") + (f" ท้อง {lv(inv_e)}" if isinstance(inv_e, (int, float)) else '') + ' / D01 ดู D8 (SN-103)'
    return t

def cpc_text(P, short=False):
    """R13-A5: CP-C build-up: inner size, 75 walls / 100 base, floor (sump) level, cast-iron grate, rim vs the court (SN_calc, safe fallbacks)."""
    CS = P['SN']['storm']['court']; C = P['site']['court']
    wt = CS.get('pit_wall', C.get('cp_wall', (CS['pit_out'] - CS['pit_size']) / 2)); bt = CS.get('pit_base', 0.10)
    zf = CS.get('pit_floor', CS.get('sump', CS['pit_il'] - 0.10)); zf = zf if isinstance(zf, (int, float)) else CS['pit_il'] - 0.10
    zc = C.get('z_d01', 0.98)
    if short: return f"CP-C ใน {CS['pit_size']:.2f} ผนัง {wt * 1000:.0f} พื้น {bt * 1000:.0f} มม. ท่อออก {CS['pit_il']:+.2f} ก้นบ่อ {zf:+.2f} ฝาตะแกรงเหล็กหล่อ ขอบ {lv(CS['rim'])} (A-702 D9)"
    t = f"CP-C ค.ส.ล. ศก. ({CS['pit'][0]:.2f}, {CS['pit'][1]:.2f}) ใน {CS['pit_size']:.2f} ผนัง {wt * 1000:.0f} พื้น {bt * 1000:.0f} มม. (นอก {CS['pit_out']:.2f})"
    t += f" ท่อออก {CS['pit_il']:+.2f} ก้นบ่อ (sump) {zf:+.2f} ท้องฐาน {zf - bt:+.2f} / ฝาตะแกรงเหล็กหล่อ ขอบ {lv(CS['rim'])} (ต่ำกว่าคอร์ต {lv(zc)} {(zc - CS['rim']) * 1000:.0f} มม.)"
    return t

def labels_l(s, items, xt, ytop, ybot, w=52, h=2.0, lh=2.4):
    """labels() with the text column LEFT of the points: leaders run from the point to the right end of the column (xt + w)."""
    items = sorted(items, key=lambda it: -it[0][1])
    lines = [s.wrap(t, w, h) for _, t in items]; need = [len(l) * h * lh for l in lines]
    gap = max(1.2, ((ytop - ybot) - sum(need)) / max(len(items) - 1, 1)); y = ytop
    for (p, _), ls, nd in zip(items, lines, need):
        q = (xt + w + 1.0, y - 1.0); s.line(p, q, 'THIN'); s.circle(p, 0.5, 'THIN', fillc='#000')
        s.mtext(xt, y, ls, h, lh=lh, kind='note', mask=True); y -= nd + gap
    return y

def d4_trap(s, P):
    """R14-A2: D4 = G1 sill / D01-D02 threshold + D02 trap box, ONE 1:20 section at the box centre (y = box y, looking north),
    every level / size from SN_calc storm.front.d02, S_calc s2 + grade beam GB1 (fallbacks = round-14 values)."""
    D2 = P['SN']['storm']['front'].get('d02', {}); S2 = P['S'].get('s2', {})
    GB = next((g for g in P['S'].get('fdn', {}).get('grade_beams', []) if g.get('id') == 'GB1'), {})
    bx = D2.get('box', [-2.60, 112.75]); bi = D2.get('box_in', 0.60); wt = D2.get('wall_t', 0.10); ft = D2.get('floor_t', 0.15); lt = D2.get('lean_t', 0.05)
    bo = D2.get('box_out', bi + 2 * wt); zt = D2.get('z_top', 0.98); zb = D2.get('box_bot', -0.27); io = D2.get('inv_out', -0.12); nom = D2.get('nom', 100)
    sl = D2.get('slot') or [[-2.43, 111.0], [-2.43, 112.35]]; sw = D2.get('slot_w', 0.15); sd = D2.get('slot_depth', 0.53); si = D2.get('slot_inv', D2.get('inv0', 0.45))
    gf = D2.get('gb1_face', -2.095); reach = D2.get('reach', round(zt - io, 2))
    t2 = S2.get('t', 0.15); so2 = S2.get('soffit', 0.85); top2 = S2.get('top', 1.00); gbh = GB.get('h', 0.50); gbb = GB.get('b', 0.25); gbt = GB.get('top', so2)
    ffl = P['levels']['ffl']['z']; xg = -1.97
    xL, xR, zL, zH = bx[0] - bo / 2 - 0.20, -1.70, zb - ft - lt - 0.02, ffl + 0.07
    k = 50.0; ox, oy = 270.0, 77.0
    def T(x, z): return (ox + (x - xL) * k, oy + (z - zL) * k)
    def rc(x0, z0, x1, z1, lay='MED', g=None):
        pts = [T(x0, z0), T(x1, z0), T(x1, z1), T(x0, z1)]
        if g is not None: s.fill(pts, g)
        s.pline(pts, lay, True)
    xo0, xo1 = bx[0] - bo / 2, bx[0] + bo / 2; xi0, xi1 = bx[0] - bi / 2, bx[0] + bi / 2
    # walkway S2 (court side of G1) on compacted fill, + the floor slab inside G1 on GB1
    dep_ = next((d_ for d_ in S2.get('depressions', []) if d_.get('door') == 'D02'), {})
    xr0_ = dep_.get('x', [xo0])[0] - dep_.get('ramp', 0.40); zL_ = zt + (dep_.get('edge', top2) - zt) * min(1.0, max(0.0, (dep_.get('x', [xo0])[0] - xL) / max(dep_.get('ramp', 0.40), 1e-6)))
    pS2 = [T(xL, so2), T(xo0, so2), T(xo0, zt), T(xL, zL_)]; s.fill(pS2, 0.88); s.pline(pS2, 'MED', True)      # R16: S2 ramps up to +1.00 OUTSIDE the depression (pit covered)
    rc(xo1, so2, xg, zt, 'MED', 0.88); rc(xg, so2, xR, top2, 'MED', 0.88)
    s.line(T(xL, so2 - 0.05), T(xo0, so2 - 0.05), 'XTHIN')
    rc(gf, gbt - gbh, gf + gbb, gbt, 'MED', 0.75)                                                  # GB1 (cut)
    s.text(*T(gf + gbb / 2, gbt - gbh / 2), 'GB1', 2.0, ha='c', va='m', kind='note', mask=True)
    # trap box: walls, floor (sump), lean concrete
    rc(xo0, zb - ft, xi0, zt - 0.05, 'MED', 0.85); rc(xi1, zb - ft, xo1, zt - 0.05, 'MED', 0.85); rc(xo0, zb - ft, xo1, zb, 'MED', 0.85)
    rc(xo0 - 0.05, zb - ft - lt, xo1 + 0.05, zb - ft, 'THIN', 0.95)
    for xa, sg in ((xi0, 1), (xi1, -1)):                                                           # L50x50x5 seat angles cast in the rim
        s.pline([T(xa - sg * 0.05, zt - 0.05), T(xa, zt - 0.05), T(xa, zt - 0.10)], 'MED')
        s.line(T(xa - sg * 0.05, zt - 0.05), T(xa - sg * 0.05, zt), 'MED')
    gi0, gi1 = xi0 - 0.02, xi1 + 0.02
    rc(gi0, zt - 0.03, gi1, zt, 'MED')                                                             # grate 0.64 flush with the walkway
    for i_ in range(1, 16): s.line(T(gi0 + i_ * (gi1 - gi0) / 16, zt - 0.03), T(gi0 + i_ * (gi1 - gi0) / 16, zt), 'XTHIN')
    # slot drain body (in front of the cut, south wall): dashed outline + end opening into the box
    sx = sl[0][0]
    s.pline([T(sx - sw / 2, zt), T(sx - sw / 2, si), T(sx + sw / 2, si), T(sx + sw / 2, zt)], 'HIDDEN')
    s.pline([T(sx - 0.05, zt - 0.015), T(sx - 0.05, si + 0.03), T(sx + 0.05, si + 0.03), T(sx + 0.05, zt - 0.015)], 'HIDDEN')
    # outlet PVC through the west wall + slip coupling + flap valve + pull ring
    r_ = 0.055
    for z_ in (io, io + 2 * r_): s.line(T(xL, z_), T(xi0 + 0.06, z_), 'MED')
    s.pline([T(xL + 0.03, io - 0.02), T(xL - 0.01, io + r_), T(xL + 0.03, io + 2 * r_ + 0.02)], 'THIN')     # break
    rc(xi0, io - 0.012, xi0 + 0.07, io + 2 * r_ + 0.012, 'MED')                                      # slip coupling
    s.line(T(xi0 + 0.07, io + 2 * r_ + 0.01), T(xi0 + 0.10, io - 0.01), 'THICK')                     # flap (hinged at the top)
    s.circle(T(xi0 + 0.085, io + 2 * r_ + 0.05), 0.025 * k, 'THIN'); s.line(T(xi0 + 0.085, io + 2 * r_ + 0.075), T(xi0 + 0.085, io + 2 * r_ + 0.20), 'XTHIN')
    s.line(T(xi0 + 0.06, zb + 0.01), T(xi1 - 0.06, zb + 0.01), 'XTHIN')                             # sump floor
    # glass line G1: aluminium subsill with 30 upstand + frame + glass (broken above)
    s.pline([T(xg - 0.05, top2), T(xg - 0.05, top2 + 0.03), T(xg + 0.05, top2 + 0.03), T(xg + 0.05, top2)], 'MED')
    rc(xg - 0.035, top2 + 0.03, xg + 0.035, top2 + 0.07, 'MED'); s.line(T(xg, top2 + 0.07), T(xg, zH), 'MED')
    s.circle(T(xg - 0.035, top2 + 0.015), 0.006 * k, 'THIN')
    s.pline([T(xg - 0.06, zH - 0.01), T(xg - 0.01, zH - 0.01), T(xg + 0.01, zH + 0.01), T(xg + 0.06, zH + 0.01)], 'THIN')
    # R15-A1: S2 depression in front of D02 (S_calc s2.depressions): dashed profile in front of the cut, falls to the slot drain
    dep_ = next((d_ for d_ in S2.get('depressions', []) if d_.get('door') == 'D02'), {})
    dz_ = dep_.get('top', zt); dx_ = dep_.get('x', [-2.72, xg]); dy_ = dep_.get('y', [111.00, 112.50]); dsx_ = (dep_.get('slot') or sl)[0][0]
    xr_ = dx_[0] - dep_.get('ramp', 0.40)
    s.pline([T(max(xr_, xL), dep_.get('edge', top2)), T(dx_[0], dz_), T(dsx_ - sw / 2, dz_ - 0.004)], 'HIDDEN'); s.pline([T(dsx_ + sw / 2, dz_ - 0.004), T(xg - 0.05, dz_)], 'HIDDEN')
    for a_, b_ in (((xg - 0.07, dz_ + 0.035), (dsx_ + sw / 2 + 0.03, dz_ + 0.035)), ((dx_[0] + 0.04, dz_ + 0.035), (dsx_ - sw / 2 - 0.03, dz_ + 0.035))):   # fall arrows to the slot
        p_, q_ = T(*a_), T(*b_); s.line(p_, q_, 'THIN'); sg_ = 1 if q_[0] > p_[0] else -1
        s.fill([q_, (q_[0] - sg_ * 1.6, q_[1] + 0.6), (q_[0] - sg_ * 1.6, q_[1] - 0.6)], 0.0)
    # dimensions
    s.dim(T(xi0, zt), T(xi1, zt), 3.5, value=bi, txt=f"{bi:.2f}", chain='d4_in')
    s.dim(T(xo1, so2 - 0.12), T(gf, so2 - 0.12), -3.0, value=round(gf - xo1, 3), txt=f"{gf - xo1:.3f}", chain='d4_gb1')
    s.dim(T(xi1 - 0.02, zt), T(xi1 - 0.02, zb), -4.0, value=round(zt - zb, 2), txt=f"{zt - zb:.2f}", chain='d4_dep')
    s.dim(T(xi0 + 0.16, zt), T(xi0 + 0.16, io), 3.0, value=round(reach, 2), txt=f"{reach:.2f}", chain='d4_reach')
    # labels (column left of the section)
    it = [(T(gi0 + 0.06, zt), f"ฝาตะแกรงกัลวาไนซ์ {bi + 0.04:.2f} x {bi + 0.04:.2f} ช่อง ≤ 13 มม. A15 บน L50x50x5 สลักกันขโมย ผิว {lv(zt)}"),
          (T(sx, (zt + si) / 2), f"slot drain (เส้นประ) x {sx:.2f} y {sl[0][1]:.2f}-{sl[-1][1]:.2f} ตัว {sw * 1000:.0f} ลึก {sd:.2f} ท้อง {lv(si)} ทะลุผนังใต้บ่อ + ยางกันซึม"),
          (T(xo0 + wt / 2, 0.35), f"บ่อดัก ค.ส.ล. ศก. ({bx[0]:.2f}, {bx[1]:.2f}) ใน {bi:.2f} x {bi:.2f} ผนัง {wt * 1000:.0f} พื้น {ft * 1000:.0f} หยาบ {lt * 1000:.0f} DB12@0.20"),
          (T(xi0 + 0.085, io + 2 * r_ + 0.05), f"flap valve Ø {nom} บนข้อต่อสวมถอดได้ + ห่วงดึงสแตนเลส เอื้อมจากปากบ่อ {reach:.2f} ม."),
          (T(xL + 0.06, io + r_), f"ท่อออก PVC Ø {nom} ท้อง {lv(io)} → {str(D2.get('into', 'DP')).split(' (')[0]}"),
          (T(bx[0] + 0.12, zb), f"sump ก้นบ่อ {lv(zb)} ต่ำกว่าท่อออก {(io - zb) * 1000:.0f}"),
          (T(xL + 0.04, zL_ - 0.002), f"S2 หลัง {lv(top2)} / หน้า D02 ยุบ {lv(dz_)} (เส้นประ) x {dx_[0]:.2f}..{dx_[1]:.2f} y {dy_[0]:.2f}-{dy_[1]:.2f} ลาดลง slot ขอบลาด {lv(dep_.get('edge', top2))} ใน {dep_.get('ramp', 0.40):.2f} (S-103) / D01: A-702 D9"),
          (T(xg, top2 + 0.05), f"G1 10 มม. subsill ขอบตั้ง 30 + weep @ 600 / FFL {lv(ffl)}")]
    labels_l(s, it, 200.0, 153.5, 86.0, w=67, lh=2.2)
    s.view_title(198, 80, 'D4 ธรณี G1 / บ่อดัก D02', f"1:20 ตัด y {bx[1]:.2f} มองทิศเหนือ", num='D4')

def a601(P):
    s = Sheet('A-601', 'รายละเอียดเปลือกอาคาร', 'A', 'ไม่ตามสเกล')
    # ---------------- D1 box gutter behind the parapet (approx. 1:10)
    ox, oy = 46, 198
    s.line((ox, oy - 36), (ox, oy + 5), 'THICK'); s.line((ox, oy + 15), (ox, oy + 74), 'THICK')            # outer skin, gap = scupper
    for yy in (oy - 30, oy + 28, oy + 52): s.rect(ox + 1, yy, 4, 6, 'MED')                                   # girts C200
    s.line((ox + 7, oy + 25), (ox + 7, oy + 74), 'MED')                                                       # parapet inner lining
    s.pline([(ox - 3, oy + 71), (ox - 3, oy + 77), (ox + 11, oy + 75.5), (ox + 11, oy + 70)], 'MED')          # cap
    s.pline([(ox + 9, oy + 5), (ox + 9, oy), (ox + 39, oy), (ox + 39, oy + 15)], 'THICK'); s.line((ox + 9, oy + 15), (ox + 9, oy + 25), 'THICK')   # gutter 300 x 150, back upstand (cut by OF)
    s.rect(ox + 6, oy - 4, 36, 3, 'MED')                                                                      # support angle
    s.rect(ox + 16, oy - 12, 16, 12, 'HIDDEN'); s.line((ox + 22, oy - 12), (ox + 22, oy - 34), 'HIDDEN'); s.line((ox + 26, oy - 12), (ox + 26, oy - 34), 'HIDDEN')
    s.rect(ox - 10, oy + 5, 19, 10, 'MED')                                                                    # overflow scupper + spitter
    for k in range(3): s.arc((ox - 10, oy + 1 - k * 4), 4 + k * 2, 150, 200, 'XTHIN')
    sl = math.tan(math.radians(5)); x1 = ox + 76
    s.line((ox + 33, oy + 21), (x1, oy + 21 + (x1 - ox - 33) * sl), 'THICK'); s.line((ox + 33, oy + 21), (ox + 33, oy + 15.5), 'MED')
    s.line((ox + 35, oy + 18.6), (x1, oy + 18.6 + (x1 - ox - 35) * sl), 'XTHIN')
    s.rect(ox + 50, oy + 12.3, 4, 6, 'MED'); s.rect(ox + 68, oy + 13.9, 4, 6, 'MED')                          # purlins
    labels(s, [((ox + 4, oy + 76), 'ครอบหัวผนัง ZINCALUME 0.42 มม. ลาดเข้าใน'), ((ox + 7, oy + 45), 'บุด้านใน parapet ZINCALUME 0.42 มม. บน girt'),
               ((ox + 62, oy + 21 + 29 * sl), 'แผ่นหลังคา COLORBOND 0.47 มม. + PU 25 มม. ต่อทับปลายแผ่น ≥ 150 มม. (D3)'),
               ((ox + 33, oy + 17), 'ปลายแผ่นพับลง (drip) 50 มม. ยื่นเข้าราง ≥ 50 มม. + foam filler'),
               ((ox + 9, oy + 21), 'ขอบรางด้านผนังพับขึ้นสูงกว่าขอบหน้า 100 มม.'),
               ((ox + 30, oy), 'รางน้ำ 300 x 150 มม. เหล็กอาบสังกะสี 0.8 มม. ลาด 1:200 รอยต่อ rivet + ซีล ปลายรางปิดตาย'),
               ((ox - 6, oy + 10), 'OF ช่องน้ำล้น 150 x 100 มม. ท้องช่องสูงกว่าพื้นราง 50 มม. ท่อพ่นยื่น 100 มม. (D5)'),
               ((ox + 41, oy - 2.5), 'ฐานรองราง เหล็กฉาก 40x40x4 มม. @ 1.00 ม. ยึดโครงหลังคา'),
               ((ox + 31, oy - 8), 'บ่อรับน้ำ (sump) 300 x 300 ลึก 100 มม. ทุกท่อลง + ตะแกรงกันใบไม้'),
               ((ox + 24, oy - 28), 'ท่อลง PVC Ø 100 มม. (SN-103)'), ((ox, oy - 18), 'ผนัง COLORBOND 0.47 มม. + PU 25 มม. บน girt C200')],
           128, 282, 160, w=54)
    s.view_title(26, 154, 'D1 รางน้ำหลัง parapet + ช่องน้ำล้น', 'ไม่ตามสเกล', num='D1')
    s.ref('SN-103')
    # ---------------- D6 side abutment flashing (gable parapets grid 1 / 8, step wall grid 4), section across the ribs
    ox, oy = 196, 240
    s.line((ox, oy - 13), (ox, oy + 42), 'THICK'); s.line((ox - 4, oy - 13), (ox - 4, oy + 42), 'MED'); s.rect(ox - 4, oy + 14, 4, 6, 'MED')
    prof = [(ox + 1, oy)]
    for k in range(4):
        b = ox + 4 + k * 12; prof += [(b, oy), (b + 2, oy + 5), (b + 5, oy + 5), (b + 7, oy)]
    prof += [(ox + 56, oy)]; s.pline(prof, 'THICK')
    s.pline([(ox + 0.8, oy + 24), (ox + 0.8, oy + 6.5), (ox + 14, oy + 6.5), (ox + 14, oy + 4.5)], 'MED')       # side flashing over the first rib
    s.pline([(ox - 6, oy + 30), (ox + 0.8, oy + 30), (ox + 0.8, oy + 26), (ox + 3.5, oy + 24.5)], 'MED')        # counter flashing
    s.rect(ox + 1.5, oy + 0.4, 2, 1.6, 'THIN')
    labels(s, [((ox + 0.8, oy + 15), 'แผ่นปิดข้าง (side flashing) COLORBOND 0.47 มม. พับขึ้นผนัง 150 มม. ทับลอนแรกเต็มลอน ปลายพับลง 20 มม.'),
               ((ox + 3, oy + 28), 'แผ่นปิดทับ (counter flashing) ยึดผนัง สกรู @ 300 มม. + ซีล PU ต่อเนื่อง'),
               ((ox + 8, oy + 6.5), 'สกรูยึดที่สันลอน @ 300 มม. + เทปบิวทิลใต้ปีก'), ((ox + 2.5, oy + 1.2), 'foam filler ปิดลอนข้างผนัง'),
               ((ox - 4, oy - 8), 'parapet / ผนังต่างระดับ COLORBOND บน girt')],
           262, 282, 226, w=80)
    s.view_title(186, 216, 'D6 แผ่นปิดข้างชนผนัง (กริด 1, 8 และผนังต่างระดับกริด 4)', 'ไม่ตามสเกล', num='D6')
    # ---------------- D7 ridge cap
    ox, oy = 196, 180
    s.line((ox, oy), (ox + 30, oy + 5), 'THICK'); s.line((ox + 30, oy + 5), (ox + 60, oy), 'THICK')
    s.pline([(ox + 16, oy + 3.6), (ox + 16, oy + 5.3), (ox + 30, oy + 8), (ox + 44, oy + 5.3), (ox + 44, oy + 3.6)], 'MED')
    for xx in (ox + 18, ox + 39): s.rect(xx, oy + (xx - ox) / 6 + 0.3 if xx < ox + 30 else oy + (ox + 60 - xx) / 6 + 0.3, 3, 1.4, 'THIN')
    s.line((ox + 27, oy + 4.5), (ox + 27, oy + 6), 'MED'); s.line((ox + 33, oy + 4.5), (ox + 33, oy + 6), 'MED')
    labels(s, [((ox + 30, oy + 8), 'ครอบสัน COLORBOND 0.47 มม. ทับแผ่นข้างละ ≥ 150 มม. ต่อทับครอบสัน 150 มม. + ซีล'),
               ((ox + 19.5, oy + 4), 'foam filler ปิดลอนใต้ครอบสัน 2 ข้าง'), ((ox + 27, oy + 5.5), 'ปลายแผ่นพับขึ้น (turn-up) ที่สัน'),
               ((ox + 50, oy + 1.7), 'สกรู + แหวนยาง ทุกสันลอน')],
           262, 206, 168, w=80)
    s.view_title(186, 160, 'D7 ครอบสันหลังคา', 'ไม่ตามสเกล', num='D7')
    # ---------------- D2 wall base on GB2 (approx. 1:25)
    ox, oy = 44, 118
    s.rect(ox, oy - 26, 12, 26, 'THICK'); s.rect(ox, oy, 22, 6, 'MED'); s.line((ox - 18, oy - 26), (ox, oy - 26), 'THICK')
    s.line((ox - 2, oy - 2), (ox - 2, oy + 24), 'MED'); s.pline([(ox - 4, oy - 3.5), (ox - 2, oy - 2), (ox - 2, oy + 3), (ox, oy + 3)], 'THIN')
    s.pline([(ox + 0.3, oy + 0.3), (ox + 3, oy + 0.3)], 'THIN')
    SL_ = P['S'].get('fdn', {}).get('slab', {}); S2_ = P['S'].get('s2', {})                                 # R14-A3: slab / GB2 values from S_calc
    GB2_ = next((g for g in P['S'].get('fdn', {}).get('grade_beams', []) if g.get('id') == 'GB2'), {})
    labels(s, [((ox + 18, oy + 6), f"FFL {lv(P['levels']['ffl']['z'])} พื้น ค.ส.ล. {SL_.get('t', 0.15):.2f} ม. {SL_.get('mesh', 'DB12@0.20').split(' ')[0]} / ทางเดินหน้า S2 {S2_.get('t', 0.15):.2f} ท้อง {lv(S2_.get('soffit', 0.85))} หลัง {lv(S2_.get('top', 1.00))} (S-103)"),
               ((ox + 6, oy), f"หลังคานคอดินขอบ GB2 {lv(GB2_.get('top', 0.85))} (S-103)"),
               ((ox - 2, oy - 2), 'ปลายแผ่นผนัง +0.80 ทับหน้า GB2 50 มม. + base flashing มีปีกหยดน้ำ + ตะแกรงกันแมลง'),
               ((ox - 2, oy + 16), 'ผนัง COLORBOND 0.47 มม. บน girt'), ((ox - 12, oy - 26), 'ลาน +0.20 (ปลายแผ่นสูงจากลาน 0.60 ม.)')],
           72, 146, 86, w=44)
    s.view_title(26, 80, 'D2 ฐานผนังเปลือกอาคาร', 'ไม่ตามสเกล', num='D2')
    s.ref('S-103')
    # ---------------- D3 skylight / sheet end lap
    ox, oy = 120, 104
    s.line((ox, oy), (ox + 30, oy + 4.2), 'THICK'); s.line((ox + 14, oy + 3.0), (ox + 40, oy + 6.6), 'MED')
    s.rect(ox + 18, oy - 2.4, 4, 5.4, 'MED'); s.circle((ox + 22, oy + 3.6), 0.6, 'THIN'); s.circle((ox + 27, oy + 4.3), 0.6, 'THIN')
    s.line((ox + 20, oy + 5.0), (ox + 20, oy + 1.0), 'MED')
    s.dim((ox + 14, oy + 7.5), (ox + 30, oy + 7.5), 4.0, txt='≥ 150')
    labels(s, [((ox + 36, oy + 6.1), 'skylight PC opal IR ลอนเดียวกับหลังคา'), ((ox + 27, oy + 4.3), 'ระยะต่อทับปลายแผ่น ≥ 150 มม. (ลาด 5°) เทปบิวทิล 2 แนว'),
               ((ox + 20, oy + 5.0), 'สกรู + แหวนยาง ทุกลอนที่แป'), ((ox + 8, oy + 1.1), 'แผ่นหลังคาตัวล่าง (แผ่นบนทับแผ่นล่างเสมอ)'), ((ox + 20, oy - 2.4), 'แป C150')],
           164, 146, 86, w=33)
    s.view_title(118, 80, 'D3 ต่อทับปลายแผ่น / skylight', 'ไม่ตามสเกล', num='D3')
    d4_trap(s, P)                                                                                            # R14-A2: D4 = G1 sill + D02 trap box, 1:20 section from SN_calc
    # ---------------- D5 overflow scupper elevation (outer face of the parapet)
    ox, oy = 32, 34; k = 50.0             # 1:20
    s.rect(ox, oy, 23, 20, 'MED')
    s.line((ox, oy + 5), (ox + 23, oy + 5), 'HIDDEN')
    s.rect(ox + 7.75, oy + 5 + 0.05 * k, OF_B * k, 0.10 * k, 'THICK'); s.rect(ox + 7.25, oy + 5 + 0.05 * k - 0.5, OF_B * k + 1, 0.10 * k + 1, 'THIN')
    s.dim((ox + 7.75, oy + 20), (ox + 15.25, oy + 20), 2.5, value=150, txt='150')
    s.dim((ox + 7.75, oy + 7.5), (ox + 7.75, oy + 12.5), -5.0, value=100, txt='100')
    s.dim((ox + 7.75, oy + 5), (ox + 7.75, oy + 7.5), -5.0, value=50, txt='50')
    labels(s, [((ox + 11.5, oy + 10), 'ช่องน้ำล้น OF 150 x 100 มม. + ท่อพ่นสแตนเลส ยื่น 100 มม.'), ((ox + 22, oy + 5), 'แนวพื้นรางด้านใน (เส้นประ)'),
               ((ox + 23, oy + 14), 'ผิว parapet ด้านนอก')],
           60, 72, 30, w=32)
    s.view_title(26, 20, 'D5 ช่องน้ำล้น (มองจากด้านนอก)', '1:20', num='D5')
    # ---------------- D8 entrance court drainage (section across the court, x direction, schematic)
    ox, fy = 102, 36; CS = P['SN']['storm']['court']; LT = CS['lat']; CH8 = CS['channel']; TR8 = CS['tree']
    s.line((ox, fy), (ox + 28.2, fy), 'THICK')                                                                # court floor +0.98 at D01, falls 1:100 to CP-C
    s.pline([(ox + 28.2, fy), (ox + 28.2, fy - 2.2), (ox + 29.6, fy - 2.2), (ox + 29.6, fy)], 'MED')             # grated channel 100 along the glass line, D01 -> CP-C
    s.line((ox + 28.0, fy - 0.3), (ox + 29.8, fy - 0.3), 'THIN')
    s.pline([(ox + 29.6, fy), (ox + 30, fy), (ox + 30, fy + 0.6), (ox + 34, fy + 0.6)], 'THICK')                 # 20 mm threshold (exaggerated) to FFL +1.00 inside
    s.line((ox + 30, fy + 0.6), (ox + 30, fy + 15), 'MED'); s.rect(ox + 29.5, fy + 15, 1.0, 3.5, 'THIN')      # glass line G1 / door D01 + WL5 / C3
    s.line((ox + 30.5, fy + 33.5), (ox + 39, fy + 34.2), 'THICK')                                              # low roof falling into the court
    s.pline([(ox + 30.8, fy + 33.8), (ox + 30.8, fy + 31), (ox + 26.5, fy + 31), (ox + 26.5, fy + 33)], 'MED')  # court-edge gutter
    zj_ = CS.get('dp_branch', {}).get('inv_j', -0.05); fj_ = fy - (P['site']['court']['z_d01'] - zj_) * 31.0 / (7.37 - P['site']['court']['z_d01'])
    for xx in (27.6, 28.6): s.line((ox + xx, fy + 31), (ox + xx, fy), 'MED')                                  # DP-C down to the court slab
    for xx in (27.6, 28.6): s.line((ox + xx, fy), (ox + xx, fj_ + 0.9), 'HIDDEN')                             # R14-A5: below the slab, in front of the pit (y 90.75)
    s.arc((ox + 28.1, fj_ + 0.9), 0.5, 180, 360, 'HIDDEN'); s.circle((ox + 28.1, fj_), 0.5, 'MED')          # 90° bend -> enters the CP-C south wall at inv_j
    s.rect(ox + 24.5, fy - 7, 5.5, 7, 'MED'); s.line((ox + 24.5, fy - 0.6), (ox + 30, fy - 0.6), 'THIN')       # CP-C + grate
    s.pline([(ox + 25.1, fy - 0.6), (ox + 25.1, fy - 6.0), (ox + 29.4, fy - 6.0), (ox + 29.4, fy - 0.6)], 'THIN')   # R13-A5: 75 walls + 100 base (schematic)
    s.rect(ox + 26.6, fy - 6.0, 1.3, 0.5, 'XTHIN')                                                             # sump below the outlet invert
    for k_ in range(9): s.line((ox + 25.3 + k_ * 0.5, fy - 0.6), (ox + 25.3 + k_ * 0.5, fy - 0.15), 'XTHIN')   # cast-iron grate bars
    CC = dp_clamps(P); kz = 31.0 / (7.37 - P['site']['court']['z_d01'])                                        # R13-A4: DP-C clamps on stand-off arms (post behind)
    for zc in CC['z']:
        zz = fy + (zc - P['site']['court']['z_d01']) * kz
        s.rect(ox + 27.3, zz - 0.35, 1.6, 0.7, 'MED'); s.line((ox + 28.9, zz), (ox + 29.6, zz), 'HIDDEN')
    s.line((ox + 24.5, fy - 5.5), (ox + 1, fy - 5.5), 'HIDDEN'); s.pline([(ox + 3, fy - 4.6), (ox + 1, fy - 5.5), (ox + 3, fy - 6.4)], 'THIN')   # lateral to the collector
    s.rect(ox + 6, fy - 5, 11, 5, 'THIN'); s.line((ox + 6, fy - 0.6), (ox + 17, fy - 0.6), 'THIN')              # tree pit + grate
    s.line((ox + 9, fy - 3.8), (ox + 24.5, fy - 3.8), 'HIDDEN')                                                # perforated sub-drain
    for xx in (11, 12.2): s.line((ox + xx, fy), (ox + xx, fy + 17), 'THIN')                                   # tree trunk
    s.pline([(ox + 20, fy + 1.2), (ox + 24, fy + 0.8)], 'THIN'); s.pline([(ox + 23, fy + 1.3), (ox + 24, fy + 0.8), (ox + 23, fy + 0.4)], 'THIN')   # fall arrow
    labels(s, [((ox + 28.6, fy + 31.5), 'รางขอบคอร์ต 150 x 100 ลาด 1:200 ไป DP-C'),
               ((ox + 28.1, fy + 20), f"DP-C Ø {CS.get('dp_nom', 100)} ({CS['dp'][0]:.2f}, {CS['dp'][1]:.2f}) แคลมป์ @ ≤ {CC['max']:.2f} ม. แขนยื่นจากเสา {CC['post']} → ใต้พื้น {CS['dp_branch']['L']:.2f} ม. เข้าผนังใต้ CP-C ท้อง {CS['dp_branch']['inv_j']:+.2f}"),
               ((ox + 29.2, fy - 1.0), f"รางตะแกรง {CH8['w'] * 1000:.0f} x {CH8['route'][0][0]:.2f} เข้า CP-C ยาว {CH8['L']:.2f} ลาด {CH8['slope']} ท้อง {lv(CH8['inv_top'])} → {lv(CH8['inv_cp'])}"),
               ((ox + 29.7, fy - 3.0), cpc_text(P, short=True)),            # R14-A5: leader on the pit wall
               ((ox + 21, fy - 5.5), f"ท่อซับน้ำหลุมต้นไม้ Ø {TR8['subdrain']['nom']} → CP-C / ท่อแยก Ø {LT['nom']} ออกด้านตะวันตก {LT['L']:.2f} ม. ท้อง {CS['pit_il']:+.2f} → {LT['inv_end']:+.2f} (ผัง A-702 D9 D10)")],
           138, 75, 25, w=74)
    CSL = P['S'].get('court_slab', {}); ct_ = CSL.get('top', [0.98, 1.00]); ct_ = ct_ if isinstance(ct_, list) else [ct_, ct_]   # R14-A4: S3 levels (S_calc)
    zcp_ = CSL.get('z_cp', 0.96)
    s.mtext(ox - 3.0, fy + 30.5, [f"คอร์ต S3 {lv(max(ct_))} ที่ขอบ", f"→ {lv(min(ct_))} รอบหลุม / CP-C", f"ฝา CP-C {lv(zcp_)} (ต่ำ {(min(ct_) - zcp_) * 1000:.0f} มม.)"], 2.0, lh=2.2, kind='note', mask=True)
    s.line((ox + 3.0, fy + 19.6), (ox + 3.0, fy), 'THIN'); s.circle((ox + 3.0, fy), 0.5, 'THIN', fillc='#000')
    s.view_title(100, 20, 'D8 ระบายน้ำคอร์ตทางเข้า', 'ไม่ตามสเกล', num='D8')
    s.ref('SN-103'); s.ref('A-702')
    # ---------------- overflow sizing table + notes
    R = of_rows(P)
    rows = [[f"{r['zone']} แนว {r['side']}", f"{r['Q']:.1f}", f"{r['n']}", f"{r['cap']:.1f}", f"{r['Q'] / r['cap']:.2f}", ' / '.join([f'{v:.1f}' for v in r['locs']] + [f'RWH {v:.1f}' for v in r['rwh']])] for r in R]
    assert all(r['Q'] / r['cap'] <= 1.0 for r in R)
    s.text(214, 72, f"ตาราง OF (ฝน {P['sanitary']['rain']['intensity_mm_h']} มม./ชม. กรณีท่อลงตันทั้งหมด)", 2.2, bold=True, kind='title')
    yb = s.table(214, 69, [('รางน้ำ', 20, 'l'), ('Q ล./วิ.', 15, 'c'), ('ช่อง', 10, 'c'), ('รับได้', 15, 'c'), ('UR', 11, 'c'), ('ตำแหน่ง y (ม.)', 61, 'l')], rows, h=2.0)
    s.para(214, yb - 3, f'Q ต่อช่อง = 1.6 b H^1.5 = 1.6 x {OF_B:.2f} x {OF_H:.3f}^1.5 = {of_cap(1):.1f} ล./วิ. (H {OF_H * 1000:.0f} มม. เหลือถึงขอบราง 25 มม.) / แนว A ท่อพ่นอยู่เหนือกระบะ PL1 เท่านั้น ไม่อยู่เหนือ ST1 ST2 RP1 คอร์ต / RWH (ข้าง RP1) = กล่องรับน้ำล้นช่อง 150 x 100 ระดับเดียวกับ OF + ท่อ PVC Ø 100 ในผนัง ลงทะลุฝ้า C3 ที่ x -4.60 ข้องอ 45° ปล่อยลง PL1 ที่ +1.30 / แนว B ลงรางหลัง x 17.50 / ทางออกน้ำล้นต้องมองเห็นได้ = สัญญาณท่อลงตัน', 132, 2.0, kind='note')
    s.ref('A-103')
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
    d2_ = next((o for o in P['openings'] if o['tag'] == 'D02'), None)                       # R14-A1: D02 jambs + centre rows (door head = min across the width)
    ys_ = [67.75, 74.65, 76.0, 78.0, 80.9, 81.55, 88.45, 97.45, 100.0, 103.62, 105.12, 108.0, 110.65, 117.25]
    if d2_: ys_ = sorted(set(ys_) | {round(d2_['at'][1] + d_ * d2_['w'] / 2, 2) for d_ in (-1, 0, 1)})
    for y in ys_:
        xo, xi, zi = rib_xz(P, y)
        soff = zi - RIB_T['beam_h'] / 2 - RIB_T['frame'] - RIB_T['skin']
        cross = xo - RIB_T['beam_b'] / 2 - RIB_T['frame'] < GL_FACE + 0.10 and xi + RIB_T['beam_b'] / 2 + RIB_T['frame'] > GL_FACE
        head = round(min(nom, soff - 0.02), 2) if cross else nom
        rows.append(dict(y=y, xi=round(xi, 2), xo=round(xo, 2), z=round(zi, 2), soffit=round(soff, 2), cross=cross, head=head,
                         d02=bool(d2_) and abs(y - d2_['at'][1]) <= d2_['w'] / 2 + 1e-6))
    return rows

def d02_head(P):
    """R14-A1: D02 frame head = E_calc d02_mount.head (min of the A-602 rows across the door width); A-602 value as fallback / cross-check."""
    hs = [r['head'] for r in glass_heads(P) if r.get('d02')]; a = min(hs) if hs else None
    e = P['E'].get('d02_mount', {}).get('head', a)
    return e if e is not None else 3.18, a

def a602(P):
    s = Sheet('A-602', 'รายละเอียดริบบิ้นหน้าอาคาร', 'A', '1:40')
    y = P['gy']['3']; ffl = P['levels']['ffl']['z']; site = P['levels']['site']['z']
    V = View(s, 46, 80, 40, w0=(-5.6, 0.0), axes=('x', 'z'))
    xo, xi, zr = rib_xz(P, y)
    bh, bb, sk, fr = RIB_T['beam_h'], RIB_T['beam_b'], RIB_T['skin'], RIB_T['frame']
    box = lambda x0, x1, z0, z1, lay='THICK': V.pline([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], lay, True)
    # ground, walkway, floor
    S2 = P['S'].get('s2', {}); t2 = S2.get('t', 0.15)                                       # R14-A3: walkway S2 from S_calc
    V.line((-5.6, y, site), (-4.0, y, site), 'MED'); box(-4.0, -1.97, S2.get('soffit', ffl - t2), S2.get('top', ffl), 'MED'); box(-1.97, -0.6, ffl - P['S'].get('fdn', {}).get('slab', {}).get('t', 0.15), ffl, 'MED')
    V.line((-4.0, y, site), (-4.0, y, S2.get('soffit', ffl - t2)), 'MED')
    # planter PL1 in front of the walkway (y 67.58-82.40): outer kerb wall to +1.00, soil +0.90 -> no open drop at the walkway edge
    box(-5.59, -5.49, site - 0.10, ffl, 'THICK'); V.line((-5.49, y, 0.90), (-4.0, y, 0.90), 'THIN')
    for k in range(8): xh = -5.40 + k * 0.17; V.line((xh, y, 0.90), (xh + 0.08, y, 0.80), 'XTHIN')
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
    lab((-1.97, y, 1.8), 'กระจก G1 เทมเปอร์ 10 มม. (A-701)', 30, 0)
    lab((-3.0, y, S2.get('top', ffl)), f"ทางเดิน S2 {t2 * 1000:.0f} หลัง {lv(S2.get('top', ffl))} ท้อง {lv(S2.get('soffit', 0.85))} {S2.get('rebar', 'DB10@0.20').split(' ')[0]} (S-103)", 22, -14)
    lab((-5.54, y, 0.55), 'กระบะต้นไม้ PL1 ขอบ +1.00 ดิน +0.90 กันตกขอบทางเดิน (A-502)', 16, -32)
    # dims
    s.dim(V.P((xo, y, z1s)), V.P((xi, y, z1s)), 7.0, value=round(xi - xo, 2), chain='r1x', h=2.0)
    s.dim(V.P((cA, y, site - 0.4)), V.P((xp, y, site - 0.4)), -8.0, value=round(xp - cA, 2), chain='r1x2', h=2.0)
    for z0, z1, c in ((ffl, hd, 'r1z'), (ffl, zr, 'r1z2')):
        if z1 - z0 > 0.005: s.dim(V.P((-2.6, y, z0)), V.P((-2.6, y, z1)), -4.0 if c == 'r1z' else 4.0, value=round(z1 - z0, 2), chain=c, h=2.0)
    elev_levels(s, V, 158, ['site', 'ffl'], P=P)
    s.view_title(30, 36, f'R1 รูปตัดริบบิ้นที่กริด 3 (y {y:.2f})', '1:40', num='R1')
    rows = [[f"{r['y']:.2f}" + (' D02' if r.get('d02') else ''), f"{r['xo']:.2f} / {r['xi']:.2f}", D.fmt_lv(r['z']), D.fmt_lv(r['soffit']), 'ตัด' if r['cross'] else '-', D.fmt_lv(r['head'])] for r in glass_heads(P)]
    s.table(222, 283, [('y (ม.)', 20, 'c'), ('x ขอบนอก/ใน', 24, 'c'), ('ศก.คาน', 16, 'c'), ('ท้องริบบิ้น', 18, 'c'), ('แนวกระจก', 16, 'c'), ('หัวกระจก G1', 20, 'c')], rows, h=2.0)
    rows2 = [['คานขอบ', 'RHS150x75x3.2 ช่วง 6.9 ม. (ช่อง 9.0 ม. มีเสากลาง)', 'RIB_E 0.842'], ['แขนยื่น', 'RHS150x75x3.2 จากเสาหลักกริด A', 'RIB_X 0.846'],
            ['เสา', 'SHS75x75x2.3 สูงสุด 4.3 ม. ฐาน PL12 175x175', 'RIB_P 0.717'], ['ผิว', 'ยิปซัมทนชื้น 12 มม. บนโครงคร่าว ทาสี (C4)', '-'],
            ['ปลายนอกอาคาร', 'ไฟเบอร์ซีเมนต์บอร์ด ยื่น 1.65 ม. (y 66.10) / 1.85 ม. (y 119.10)', '-'], ['ดวงโคม', 'ดาวน์ไลท์ DLX ใต้ริบบิ้น (E-201)', '-']]
    s.table(222, 176, [('ส่วน', 22, 'l'), ('ข้อกำหนด', 68, 'l'), ('UR', 22, 'c')], rows2, h=2.0, wrap=True)
    notes(s, 222, 126, ['หมายเหตุ', '1. ระดับคานริบบิ้นไล่ +3.31 ถึง +4.11 ตามโมเดล ดูตารางระดับด้านบน', '2. ช่วงที่ริบบิ้นตัดแนวกระจก G1 หัวกระจกอยู่ใต้ท้องริบบิ้น 20 มม. กรอบบนอลูมิเนียมลาดตามท้องริบบิ้น ซีลกันน้ำ (แก้จากดีไซน์ F7 ดู G-002 ข้อ 4)',
                         '3. เหนือหัวกระจกถึงฝ้าชายคา +4.20 ปิดด้วยแผ่นอลูมิเนียมคอมโพสิต WL5 (ช่วงคอร์ต y 90.40-95.60 ไม่มีฝ้า C3: WL5 ถึง +4.20 แล้วต่อผนัง WC ถึงใต้หลังคา ดู C1) / หัวกระจก G1 ระหว่างแถวในตารางไล่ระดับเส้นตรงตามท้องริบบิ้น (เช่น y 80.00 = +3.52 ใน A-301) ตารางนี้เป็นค่าควบคุมเดียวสำหรับ A-301 A-302 A-701 A-702 / ประตู D01 (y 94.60) หัว +3.60 = หัวกระจกช่วงนั้น / ' + (lambda h_, a_: f"D02 หัววงกบ {lv(h_)} = ต่ำสุดในแถว D02 (= E-401)" + ('' if a_ is None or abs(a_ - h_) < 0.005 else f" [ตารางนี้ {lv(a_)} ตรวจสอบ]"))(*d02_head(P)), '4. มิติเป็นเมตร ระดับอ้างอิงถนน ±0.00',
                         (lambda d_: f"5. ทางเดิน S2 หน้า D02 ยุบ {lv(d_.get('top', 0.98))} x {d_.get('x', [-2.72, -1.97])[0]:.2f}..{d_.get('x', [-2.72, -1.97])[1]:.2f} y {d_.get('y', [111.0, 112.5])[0]:.2f}-{d_.get('y', [111.0, 112.5])[1]:.2f} ลาดจากแนวกระจกลง slot drain x {(d_.get('slot') or [[-2.43]])[0][0]:.2f} ขอบลาดขึ้น {lv(d_.get('edge', 1.0))} ใน {d_.get('ramp', 0.40):.2f} ม. (A-601 D4)")(next((d_ for d_ in P['S'].get('s2', {}).get('depressions', []) if d_.get('door') == 'D02'), {}))], w=112)
    s.ref('E-201'); s.ref('S-301'); s.ref('A-601'); s.ref('A-701')
    court_section(s, P); wc_details(s, P)
    return s

WC_SPEC = dict(x=-2.26, z0=4.23, z1=7.47, y0=90.40, y1=95.54, gx=-2.16, gz=(4.30, 5.80, 7.30))
# court back wall WC: ONE set-out = sheet face x -2.26 (court side), PU 25 behind on the court-side flange of the CY girts (girt centre x -2.16, web 150 along x,
# strong axis to the wind; cleated to the side faces of the back posts SHS125 x -2.32), y 90.40 (WG4) to the post face y 95.54, sill on the ribbon top,
# head on the added CY_G head girt +7.30 (R10, S_calc CY_G7) under the court-edge gutter

def court_section(s, P, y=93.0):
    """C1: partial section through the open entrance court (x direction, +3.40 to +8.60) showing wall WC at x -1.97 with sill / head."""
    V = View(s, 30, 230, 100, w0=(-5.7, 3.4), axes=('x', 'z'))
    box = lambda x0, x1, z0, z1, lay='MED': V.pline([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], lay, True)
    zb = 3.4; xs = np.linspace(-5.7, -0.4, 12)
    V.pline([(x_, y, zb + (0.06 if i % 2 else -0.06)) for i, x_ in enumerate(xs)], 'XTHIN')          # break line
    hd = [r for r in glass_heads(P) if abs(r['y'] - 97.45) < 0.01][0]['head']
    box(-2.02, -1.92, zb, hd); V.fill([(-2.02, y, hd + 0.02), (-1.92, y, hd + 0.02), (-1.92, y, 4.20), (-2.02, y, 4.20)], 0.55); box(-2.02, -1.92, hd + 0.02, 4.20, 'THIN')
    xo, xi, zr = rib_xz(P, y); bh, bb, sk, fr = RIB_T['beam_h'], RIB_T['beam_b'], RIB_T['skin'], RIB_T['frame']
    box(xo - bb / 2 - fr - sk, xi + bb / 2 + fr + sk, zr - bh / 2 - fr - sk, zr + bh / 2 + fr + sk, 'MED'); box(xo - bb / 2, xo + bb / 2, zr - bh / 2, zr + bh / 2, 'THIN')
    W = WC_SPEC; V.line((W['x'], y, W['z0']), (W['x'], y, W['z1']), 'THICK'); V.line((W['x'] + 0.025, y, W['z0']), (W['x'] + 0.025, y, W['z1']), 'THIN')
    for zg in W['gz']: box(W['gx'] - 0.075, W['gx'] + 0.075, zg - 0.025, zg + 0.025, 'MED')             # CY girts C150x50: web 150 along x (strong axis to wind)
    box(-2.3825, -2.2575, zb, 8.35, 'HIDDEN')                                                          # back post SHS125 x -2.32 (beyond, y 95.60)
    box(-1.8375, -1.7625, 7.27, 7.47, 'THIN')                                                          # courtyard edge purlin PUR9 C200x75 (x -1.80)
    t5 = math.tan(math.radians(P['roof']['pitch_deg'])); zr0 = 7.47
    V.line((-2.30, y, zr0), (-0.4, y, zr0 + 1.9 * t5), 'THICK')                         # roof sheet, edge turned into the court gutter
    V.pline([(-2.30, y, 7.47), (-2.30, y, 7.37), (-2.45, y, 7.37), (-2.45, y, 7.45)], 'MED')            # court-edge gutter 150 x 100
    V.pline([(-2.26, y, 7.20), (-2.33, y, 7.14)], 'THIN')                                               # head flashing drip under the gutter
    V.pline([(-2.32, y, 4.18), (-2.26, y, 4.26), (-2.06, y, 4.26)], 'THIN')                             # sill flashing over the ribbon top, drip to the court
    box(-5.05, -4.93, zb, 7.40, 'THIN'); V.line((-4.99, y, zb), (-4.99, y, 7.40), 'XTHIN'); V.line((-5.0, y, 7.40), (-5.0, y, 8.40), 'THICK')   # WG2 over the entrance + WE above
    V.pline([(-4.93, y, 4.20), (-2.39, y, 4.20), (-2.39, y, 8.40), (-4.93, y, 8.40)], 'HIDDEN', True)  # WG4 beyond (y 95.60)
    q = V.P((-4.15, y, 5.2)); s.mtext(q[0], q[1] + 2.4, ['คอร์ตโล่ง', 'WG4 (ประ)'], 2.0, lh=2.4, ha='c', mask=True, kind='note')
    q = V.P((-5.0, y, 5.6)); s.text(q[0] - 1.2, q[1], 'WG2', 2.0, ha='r', va='m', mask=True, kind='note')
    s.dim(V.P((W['x'], y, W['z0'])), V.P((W['x'], y, W['z1'])), -9.0, value=round(W['z1'] - W['z0'], 2), h=2.0)
    sg = P['S']['r10']['items']; cyg = [i for i in sg if i['id'] == 'CY_G7'][0]['sec']; s.tag('member', 'CY_G7')
    labels(s, [(V.P((W['x'], y, 6.6)), f"WC COLORBOND 0.47 + PU 25 ผิว x {W['x']:.2f} y {W['y0']:.2f}-{W['y1']:.2f} +{W['z0']:.2f} ถึง +{W['z1']:.2f} (A-701)"),
               (V.P((-2.30, y, 7.42)), 'หัว: แผ่นปิดใต้รางขอบคอร์ต + drip + ซีล PU (H1)'),
               (V.P((W['gx'], y, 7.30)), f"girt หัว CY_G {cyg} +7.30 (เพิ่ม R10) cleat PL8 2-M12 ที่เสา"),
               (V.P((-1.80, y, 7.37)), f"แปขอบคอร์ต PUR9 {[i for i in P['S']['r10']['items'] if i['id'] == 'PUR9'][0]['sec']} x -1.80"),
               (V.P((W['gx'], y, 5.80)), f"girt CY_G {cyg} +5.80 web 150 ตามแนว x (แกนแข็งรับลม)"),
               (V.P((W['gx'], y, 4.30)), f"girt CY_G {cyg} +4.30 web 150 ตามแนว x"),
               (V.P((-2.20, y, 4.25)), 'ธรณี: แผ่นปิดทับหัวริบบิ้น/WL5 ลาดออก 1:10 + drip (S1)'),
               (V.P((-1.97, y, 3.75)), 'WL5 / ริบบิ้น C4 / G1 หัว +3.60 (ซ้าย = คอร์ต ขวา = ภายใน)')],
           95, 282, 232, w=110)
    s.view_title(26, 223, f'C1 รูปตัดคอร์ตทางเข้า y {y:.2f} (ส่วนบน)', '1:100', num='C1')

def wc_details(s, P, y=93.0):
    """H1 head / S1 sill of the court wall WC, 1:10 (A9)."""
    W = WC_SPEC
    def det(ox, oy, xr, zr_, title, num, items, xt, yt, yb):
        V = View(s, ox, oy, 10, w0=(xr[0], zr_[0]), axes=('x', 'z'))
        box = lambda x0, x1, z0, z1, lay='MED': V.pline([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], lay, True)
        for zg in W['gz']:
            if zr_[0] < zg < zr_[1]:
                gx0, gx1 = W['gx'] - 0.075, W['gx'] + 0.075                     # C150x50x20: web 150 horizontal (along x), flanges 50 vertical, lips 20 inward
                V.line((gx0, y, zg - 0.025), (min(gx1, xr[1]), y, zg - 0.025), 'MED')
                for xf_, sg_ in ((gx0, 1), (gx1, -1)):
                    if xf_ <= xr[1]: V.pline([(xf_, y, zg - 0.025), (xf_, y, zg + 0.025), (xf_ + sg_ * 0.020, y, zg + 0.025)], 'MED')
        z0 = max(zr_[0], W['z0']); z1 = min(zr_[1], W['z1'])
        V.line((W['x'], y, z0), (W['x'], y, z1), 'THICK'); box(W['x'], W['x'] + 0.025, z0, z1, 'THIN')
        for k_ in np.arange(z0 + 0.01, z1, 0.03): V.line((W['x'] + 0.003, y, k_), (W['x'] + 0.022, y, k_ + 0.015), 'XTHIN')
        V.line((-2.2575, y, zr_[0]), (-2.2575, y, zr_[1]), 'HIDDEN')
        return V
    # H1 head
    t5 = math.tan(math.radians(P['roof']['pitch_deg']))
    V = det(160, 20, (-2.50, -2.12), (7.14, 7.52), 'H1', 'H1', None, 0, 0, 0)
    V.line((-2.30, y, 7.47), (-2.12, y, 7.47 + 0.18 * t5), 'THICK')                                         # roof sheet
    V.pline([(-2.30, y, 7.47), (-2.30, y, 7.37), (-2.45, y, 7.37), (-2.45, y, 7.45), (-2.47, y, 7.45)], 'MED')   # court-edge gutter 150 x 100
    V.pline([(-2.30, y, 7.36), (-2.30, y, 7.30), (W['x'] - 0.005, y, 7.30)], 'THIN')                         # gutter bracket to the head girt
    V.pline([(W['x'] - 0.004, y, 7.37), (W['x'] - 0.004, y, 7.20), (-2.30, y, 7.16)], 'MED')                  # head flashing + drip
    V.pline([(W['x'], y, 7.47), (W['x'] + 0.025, y, 7.47)], 'THICK')
    pts = lambda x_, z_: V.P((x_, y, z_))
    labels(s, [(pts(-2.40, 7.37), 'รางขอบคอร์ต COLORBOND 150 x 100'), (pts(-2.30, 7.33), 'ขารางยึด girt หัว @ 0.90 ม.'),
               (pts(-2.20, 7.48), 'แผ่นหลังคา + ซีล PU ปิดลอนบนหัวผนัง'),
               (pts(W['gx'] - 0.05, 7.30), 'girt หัว CY_G +7.30 (R10)'), (pts(W['x'] - 0.004, 7.25), 'แผ่นปิดหัว 0.47 + drip พับ 15 มม.'),
               (pts(W['x'], 7.16), f"WC ผิว x {W['x']:.2f} + PU 25")], 201, 62, 22, w=40)
    s.view_title(104, 16, 'H1 หัวผนัง WC', '1:10', num='H1')
    # S1 sill
    V = det(246, 20, (-2.42, -1.94), (4.06, 4.44), 'S1', 'S1', None, 0, 0, 0)
    V.pline([(-2.32, y, 4.18), (-2.26, y, 4.255), (-2.06, y, 4.255), (-2.06, y, 4.21)], 'MED')               # sill flashing, falls out 1:10, drip
    V.pline([(-2.15, y, 4.06), (-2.15, y, 4.20), (-1.94, y, 4.20)], 'MED')                                     # ribbon C4 top / WL5 to +4.20
    V.pline([(-2.02, y, 4.06), (-2.02, y, 4.20)], 'THIN'); V.pline([(-1.92, y, 4.06), (-1.94, y, 4.20)], 'THIN')
    pts = lambda x_, z_: V.P((x_, y, z_))
    labels(s, [(pts(W['x'], 4.40), f"WC ผิว x {W['x']:.2f} + PU 25 เริ่ม +{W['z0']:.2f}"), (pts(W['gx'] - 0.05, 4.30), 'girt CY_G +4.30'),
               (pts(-2.29, 4.22), 'แผ่นปิดธรณี 0.47 ลาดออก 1:10 + drip ยื่น 50 มม.'), (pts(-2.10, 4.20), 'หัวริบบิ้น C4 / WL5 +4.20 ซีลใต้แผ่นปิด')],
           297, 62, 26, w=44)
    s.view_title(298, 16, 'S1 ธรณีผนัง WC', '1:10', num='S1')

# ------------------------------------------------------------------ schedules
def n2_d0x(P):
    """R15-A1/A2: A-701 note 2 door thresholds: D02 = S2 depression (S_calc s2.depressions), D01 = court S3 glass strip (S_calc court_slab.levels)."""
    dep = next((d_ for d_ in P['S'].get('s2', {}).get('depressions', []) if d_.get('door') == 'D02'), {}); LV = P['S'].get('court_slab', {}).get('levels', {})
    sw = P['SN']['storm']['front'].get('d02', {}).get('slot_w', 0.15); ch = LV.get('channel', {}); dx = dep.get('x', [-2.72, -1.97]); dy = dep.get('y', [111.0, 112.5]); gx = LV.get('glass_strip_x', [-2.275, -1.97])
    t = (f"/ หน้า D02: S2 ยุบ {lv(dep.get('top', 0.98))} y {dy[0]:.2f}-{dy[1]:.2f} ลาดลง slot x {(dep.get('slot') or [[-2.43]])[0][0]:.2f} กว้าง {sw * 1000:.0f} (A-601 D4)"
         f" / หน้า D01: S3 {lv(LV.get('glass_strip', 0.98))} = ธรณี {lv(LV.get('d01_sill', 0.98))} ลาดลงราง x {ch.get('x', -2.35):.2f} (A-702 D9)")
    return t

def g1_spec(P, spec):
    """R15-A4: G1 glass height is not one value: head per the A-602 table (under the ribbon soffit) -> pane height min-max, measured on site."""
    ffl = P['levels']['ffl']['z']; hs = [r['head'] - ffl for r in glass_heads(P)]
    return re.sub(r'สูง\s*[\d.]+\s*ม\.', f"สูงตามตาราง A-602 ({min(hs):.2f}-{max(hs):.2f} ม.) วัดในสนามก่อนสั่งกระจก", spec)

WG4_BOX = dict(x0=-4.99, z=(4.20, 8.40), n=2)          # court side glazing y 90.40 / 95.60 from the front skin to the WC face (WC_SPEC x), A-701 note 6 / A-103 fig 2

def glazing_drawn(P):
    """R27-A2: drawn glazing areas (m2) for the A-701 schedule, from the same sources as the drawings: WG1 = G1-01 line with the A-602 heads
    (glass_heads, sill FFL) less the D01 / D02 openings; WG2 = WG2_PANELS (A-202); WG3 = G2-01 (g2_head); WG4 = 2 panels WG4_BOX to the WC face."""
    import numpy as np
    ffl = P['levels']['ffl']['z']; r = glass_heads(P); Y = [q['y'] for q in r]; H = [q['head'] for q in r]
    w = next(w_ for w_ in P['walls'] if w_['id'] == 'G1-01'); y0, y1 = sorted((w['a'][1], w['b'][1])); ys = np.linspace(y0, y1, 4001)
    g1 = float(np.trapezoid(np.interp(ys, Y, H) - ffl, ys)) - sum(o['w'] * (float(np.interp(o['at'][1], Y, H)) - ffl) for o in P['openings'] if o['wall'] == 'G1-01')
    wg2 = sum(abs(p['a'][1] - p['a'][0]) * (p['z'][1] - p['z'][0]) for p in WG2_PANELS)
    wg4 = WG4_BOX['n'] * (WC_SPEC['x'] - WG4_BOX['x0']) * (WG4_BOX['z'][1] - WG4_BOX['z'][0])
    return dict(WG1=round(g1, 1), WG2=round(wg2, 1), WG3=round(g2_head(P)['area'], 1), WG4=round(wg4, 1))

def a701(P):
    s = Sheet('A-701', 'ตารางประตู หน้าต่าง และกระจก', 'A', '-')
    DT = P['door_types']
    gx, gy = P['gx'], P['gy']
    def ref(v, G):
        k, g = min(G.items(), key=lambda kv: abs(kv[1] - v)); d = v - g
        return k if abs(d) < 0.0005 else f"{k} {'+' if d > 0 else '-'}" + f"{abs(d):.3f}".rstrip('0').rstrip('.')
    ops = sorted(P['openings'], key=lambda o: o['tag'])
    rows = [[o['tag'], o['type'], DT[o['type']]['name'], f"{o['w']:.2f} x {o['h']:.2f}", o['room'], 'คู่' if o['hinge'] == 'pair' else ('เลื่อน' if o['hinge'] == 'slide' else 'เดี่ยว'), DT[o['type']]['boq'], o['owner']] for o in ops]
    wrows = [[w['id'], w['type'], f"{ref(w['a'][0], gx)} / {ref(w['a'][1], gy)}", f"{ref(w['b'][0], gx)} / {ref(w['b'][1], gy)}"] for w in P['walls']]
    drows = [[o['tag'], o['wall'], f"{ref(o['at'][0], gx)} / {ref(o['at'][1], gy)}", {'pair': 'คู่', 'slide': 'เลื่อน', 'left': 'ซ้าย', 'right': 'ขวา'}.get(o['hinge'], o['hinge'])] for o in ops]
    s.text(222, 275, 'ตารางวางผังประตู (ศูนย์ช่องเปิด, ม. จากกริด A/B และ 1-8)', 2.2, bold=True, kind='title')
    yw = s.table(222, 272, [('รหัส', 14, 'c'), ('ผนัง', 18, 'c'), ('กริด x / y', 58, 'c'), ('บานพับ', 18, 'c')], drows, h=2.0)
    s.text(222, yw - 5, 'ตารางวางผังผนัง (แนวศูนย์ผนัง จุดเริ่ม / จุดปลาย)', 2.2, bold=True, kind='title')
    yw = s.table(222, yw - 8, [('ผนัง', 14, 'c'), ('ชนิด', 10, 'c'), ('เริ่ม กริด x / y', 42, 'c'), ('ปลาย กริด x / y', 42, 'c')], wrows, h=2.0)
    W2E = max(w['b'][0] for w in P['walls'] if w['id'] in ('W2-02', 'W2-04'))      # R12-A7: free end of W2-02 / W2-04 vs girt face W4_BACK
    s.para(222, yw - 4, 'หมายเหตุ 6. WG4 ข้างคอร์ต 2 แผง y 90.40 / 95.60 x -4.99 ถึง -2.26 กว้าง 2.73 ธรณี +4.20 หัว +8.40 ใต้ flashing ขอบหลังคา / transom ลาดบน R019 แนวหลังคา + flashing + stop-end ราง (A-103 รูป 2) '
           '/ WG1 = แนว G1 x -1.97 / WG2 ดู A-202 / หัว G1 ดู A-602 7. ห้องไฟฟ้า R05: ผนัง W1 ครบ 4 ด้าน ก่อชนท้องคาน / พื้นชั้นลอย หัวผนังและช่องท่ออุดวัสดุกันไฟแทนโฟม PU / D03 บานทึบทนไฟ [ตรวจยืนยัน] '
           '8. W2 หัวผนังไม่ชนโครงสร้าง (R02 หัว +3.70 ฝ้า C2 +3.60 / R13 +3.60): รางบน C75 + คาน C100x50x20x2.3 วางนอน (W2-HB): W2-01 ยึดใต้ปีกล่าง CM_E (+3.71) L50x50x5 + 2-M12 / '
           f"W2-02 W2-04 ตัวผนังหยุด x {W2E:.2f} พ้นค้ำยันแนว B คานหัวผนังต่อถึง girt +3.70 cleat PL8 + 2-M12 (W2-HE, S-202) / ช่อง x {W2E:.2f}-{W4_BACK:.2f} ถึง girt ปิดแผ่นเหล็ก 0.47 มม. บนเหล็กฉาก L40x40x4 ยึดฝั่งผนังเท่านั้น เว้นรอบค้ำยัน ≥ 25 + ซีลยืดหยุ่น / " 'W2-03 ยึด W1-17 / มุมเสาเคร่าคู่ / ไม่มี kicker หรือเสาสั้น '
           '9. ช่องท่อสายไฟผนังห้องไฟฟ้า R05 อุดวัสดุกันไฟ ≥ 1 ชม. ทั้งสองหน้า / ท่อข้ามหัวผนัง W2-01 W2-02 ไม่เจาะผนัง / F3 F4 ข้ามขอบชั้นลอยกริด 4 ที่ ' + ' / '.join(sorted({f'+{t[2]:.2f}' for t in wall_cross(P, 1, P['gy']['4'], 6.0, P['grid']['envelope']['x1']) if t[0] in ('F3', 'F4') and t[2] > P['levels']['mezz']['z']})) + f" ใต้ท่อสูงจากพื้นชั้นลอย ≥ {P['E']['clash']['head']['mezz']['min']:.2f} ม. (E-301) (A-101 ข้อ 9 / ผนัง B A-201 E2 ข้อ 7)", 122, 2.0, kind='note')
    yy = s.table(26, 281, [('รหัส', 14, 'c'), ('แบบ', 12, 'c'), ('ชนิด', 44, 'l'), ('กว้าง x สูง (ม.)', 28, 'c'), ('ห้อง / ตำแหน่ง', 46, 'l'), ('บาน', 12, 'c'), ('BOQ', 20, 'c'), ('งบ', 10, 'c')], rows, h=2.0)
    s.notes['schedule'] = {'door': [o['tag'] for o in P['openings']], 'glazing': [g['tag'] for g in P['glazing']]}
    DM = P['E'].get('d02_mount', {}); h02, _ = d02_head(P); o02 = next((o for o in P['openings'] if o['tag'] == 'D02'), {})   # R14-A1: D02 frame head + frame spec (E_calc)
    d02s = f" / D02 หัววงกบ {lv(h02)} (A-602) " + DM.get('frame_req', 'วงกบ ≥ 2 มม. เสริมรับ FE/EM/EX + ร้อย EMT ในวงกบ') + ' (E-401)'
    RT_ = DM.get('route', {}); RT_ = RT_ if isinstance(RT_, dict) else {}; FH_ = RT_.get('frame_hollow', {})   # R15-A9: frame hollow for the ½" EMT + feed route (E_calc d02_mount, E-402 B)
    hol_ = FH_.get('min_clear_mm', DM.get('frame_hollow', 25))
    if FH_.get('mode') == 'surface':                                       # R16: E_calc d02_mount.route surface raceway (no conduit in the frame hollow)
        CH_ = RT_.get('channel', {}); TB_ = RT_.get('t_body', {})
        d02s += ("" if "ไม่ร้อยท่อ" in DM.get("frame_req", "") else " / ไม่ร้อยท่อในโพรงวงกบ") + f": รางโลหะ {CH_.get('w', 0.02) * 1000:.0f}x{CH_.get('d', 0.012) * 1000:.0f} ผิวในหัววงกบ + ข้อต่อ T ที่วงกบตั้ง"
    else:
        d02s += f" / โพรงใน{FH_.get('members', 'หัววงกบ + วงกบตั้งด้านเหนือ')} ≥ {hol_:.0f} x {hol_:.0f} มม. + knockout บุชชิ่ง"
    d02s += f" / แนวสายป้อน EM/EX ผิวในริบบิ้น ห้ามยึดกระจก G1" + (f" ({RT_['L']:.1f} ม.)" if 'L' in RT_ else '') + ' ดู E-402 รูป B'
    yy = s.table(26, yy - 3.5, [('แบบ', 14, 'c'), ('รายละเอียด (แบบประตูตามคอลัมน์ "แบบ" ในตารางบน)', 172, 'l')], [[k, v['spec'] + (d02s if k == o02.get('type') else '')] for k, v in DT.items()], h=2.0, wrap=True)
    GA = glazing_drawn(P)                                                   # R27-A2: drawn quantities (A-602 / A-202 / g2_head / WG4 box), BOQ figures in BOQ_DIFF
    rows = [[g['tag'], g['desc'], f"{GA[g['tag']]:.1f}", g['boq'], g['owner']] for g in P['glazing']]
    yy = s.table(26, yy - 3.5, [('รหัส', 14, 'c'), ('รายการกระจก', 134, 'l'), ('ตร.ม. แบบ', 16, 'c'), ('BOQ', 14, 'c'), ('งบ', 10, 'c')], rows, h=2.0, wrap=True)
    WT = P['wall_types']
    WH = {'WE': ('ถึงชายคา / parapet', 'ครอบหัวผนัง ZINCALUME (A-601 D1)'), 'W1': ('ถึงใต้พื้นชั้นลอย / ฝ้า + 0.10 (R05 ถึงท้องคาน +3.66)', 'ทับหลัง ค.ส.ล. + เหล็กฉากยึดโครง เว้น 20 มม. อุดโฟม PU (R05 วัสดุกันไฟ)'),
          'W2': ('ถึงใต้คาน / ฝ้า + 0.10 (อิสระ R02 +3.70 R13 +3.60)', 'รางบน C75 ยึดโครงสร้าง เลื่อนตัว 20 มม. / ผนังอิสระ ค้ำหัว (หมายเหตุ 8)'), 'W3': ('ถึง +3.60 บน girt', 'ปิดขอบบนด้วยเหล็กฉากทาสี'), 'W4': ('+1.00 ถึงฝ้า C2 +3.20', 'คัน 150 / หุ้มเสา B/5 B/6 / กรอบช่อง EF (A-401)'),
          'G1': (f"+1.00 ถึงหัวกระจกตามตาราง A-602 ({lv(min(r['head'] for r in glass_heads(P)))} ถึง {lv(max(r['head'] for r in glass_heads(P)))})", 'หัวกรอบใต้ท้องริบบิ้น / WL5 ถึงฝ้า C3 +4.20 / ช่วงคอร์ต WL5 ถึง +4.20 ต่อ WC (A-602)'), 'G2': (lambda g: (f"+1.00-{g['head']:.2f} / ถึงท้องริบบิ้น {lv(g['zr'])} / C1 {lv(g['top'])}", "U-channel ยึดคานหัว SHS100 / เสา C040 (S-401)"))(g2_head(P))}
    s.text(26, yy - 4, 'ตารางชนิดผนัง', 2.2, bold=True, kind='title')
    W = WC_SPEC
    wc_row = ['WC', f"ผนังปิดคอร์ตด้านใน ผิวแผ่นด้านคอร์ต x {W['x']:.2f} (ค่าวางผังเดียว) y {W['y0']:.2f}-{W['y1']:.2f} ({W['y1'] - W['y0']:.2f} ม. หยุดที่ผิวเสา SHS125 y {W['y1']:.2f}): COLORBOND 0.47 มม. + PU 25 มม. บน girt คอร์ต CY_G C150 +4.30 / +5.80 / +7.30 (ศก. x {W['gx']:.2f})",
              f"+{W['z0']:.2f} (หัวริบบิ้น / WL5) ถึง +{W['z1']:.2f} ใต้แผ่นหลังคา", 'หัว: ยึด girt หัว +7.30 แผ่นปิดใต้รางขอบคอร์ต + drip (A-602 H1) / ธรณี: แผ่นปิดทับหัว WL5 ลาดออก (A-602 S1)']
    yy = s.table(26, yy - 6.5, [('ชนิด', 12, 'c'), ('ส่วนประกอบ', 98, 'l'), ('ความสูง', 34, 'l'), ('รายละเอียดหัวผนัง', 42, 'l')],
                 [[k, f"{v['name']}: {g1_spec(P, v['spec']) if k == 'G1' else v['spec']}", WH.get(k, ('-', '-'))[0], WH.get(k, ('-', '-'))[1]] for k, v in WT.items()] + [wc_row], h=2.0, wrap=True)
    s.para(26, yy - 3.5, 'หมายเหตุ: 1. ประตูทางออก D01 D02 เปิดออกตามทางหนีไฟ ติดป้ายทางออก (E-401) ประตูคู่บานไม่เท่า บานหลักช่องโล่งสุทธิ ≥ 0.90 ม. (บาน 0.95 + 0.55) ไม่มีเสากลาง บานรองล็อก flush bolt บน-ล่าง '
           '2. ธรณีกระจก G1 / WG2 ใช้ subsill ขอบตั้ง 30 มม. + weep @ 600 ' + n2_d0x(P) + ' '
           '3. ห้องน้ำผู้พิการ R07: ระบบขอความช่วยเหลือ EC ปุ่ม 0.45 / สายดึง 0.10 / ปุ่มยกเลิก 0.90 ม. จากพื้น (A-401 / E-301) '
           '4. ป้ายผู้พิการ 3 ป้าย: D05 D01 เชิงทางลาด RP1 '
           '5. ประตูส้วม HPL 0.60 ม. (BOQ 13.08-13.09) / กระจกเทมเปอร์ทุกบาน + แถบสติกเกอร์ระดับสายตา', 190, 2.0, kind='note')
    s.ref('E-401'); s.ref('A-601'); s.ref('A-602'); s.ref('A-101'); s.ref('A-201')
    return s

def court_details(s, P, ytop):
    """R12-A1/A3: entrance-court CP-C junction plan (D9, 1:50) + tree-pit section (D10, 1:40), all from SN_calc / S_calc / yaml."""
    CS = P['SN']['storm']['court']; LT = CS['lat']; CH = CS['channel']; TR = CS['tree']; SD = TR['subdrain']; DB = CS['dp_branch']
    TB = P['S']['fdn']['court_tb']; cp = CS['pit']; ho = CS['pit_out'] / 2; hi = CS['pit_size'] / 2
    RG = P['S'].get('tree_ring', {}); CSL = P['S'].get('court_slab', {})                    # R14-A3: ring TR-C + court slab S3 from S_calc
    tc = TR['c']; r = RG.get('D', TR['d']) / 2; kb = RG.get('b', TR['kerb'][0]); bw = 0.25; xA = P['gx']['A']; xg = -1.97; xw = TR['tb']['x']; ty = TR['tb']['y']
    pad = [f for f in proj.footings(P) if f.get('base') == LT['pad']][0]; pc = pad['cap']
    clr = P['SN']['storm']['front']['gb_clash']; urT = max(c_[1] for c_ in TB['checks'])
    # ---- D9 plan 1:50 (paper u = y, v = -x as A-101)
    LV9 = CSL.get('levels', {}); Y0, Y1, X0, X1 = 89.90, max(94.45, P['site']['court']['box'][3] + 0.15), -1.75, -5.05   # R15-A2: plan to the court north edge (D01 sill)
    oy = ytop - (X0 - X1) * 20 - 2; ox = 32
    V = View(s, ox, oy, 50, w0=(Y0, -X0)); s.clip_view(V, (X0, X1), (Y0, Y1))
    def box(x0, y0, x1, y1, lay):
        V.pline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], lay, True)
    box(xg - bw / 2, Y0, xg + bw / 2, Y1, 'HIDDEN')                                                     # GB1 glass line
    box(xA - bw / 2, Y0, xA + bw / 2, Y1, 'HIDDEN')                                                     # GB2 grid A
    V.pline([(xw + bw / 2, Y0), (xw + bw / 2, ty[0] + bw / 2), (xA + bw / 2, ty[0] + bw / 2)], 'HIDDEN')   # GB2 x -4.00 south part + TB-C
    V.pline([(xw - bw / 2, Y0), (xw - bw / 2, ty[0] - bw / 2), (xA + bw / 2, ty[0] - bw / 2)], 'HIDDEN')
    V.pline([(xw + bw / 2, Y1), (xw + bw / 2, ty[1] - bw / 2), (xA + bw / 2, ty[1] - bw / 2)], 'HIDDEN')   # north part + TB-C
    V.pline([(xw - bw / 2, Y1), (xw - bw / 2, ty[1] + bw / 2), (xA + bw / 2, ty[1] + bw / 2)], 'HIDDEN')
    box(pad['x'] - pc[0] / 2, pad['y'] - pc[1] / 2, pad['x'] + pc[0] / 2, pad['y'] + pc[1] / 2, 'HIDDEN')
    box(cp[0] - ho, cp[1] - ho, cp[0] + ho, cp[1] + ho, 'MED'); box(cp[0] - hi, cp[1] - hi, cp[0] + hi, cp[1] + hi, 'THIN')
    for i_ in range(1, 8): V.line((cp[0] - hi + i_ * hi / 4, cp[1] - hi), (cp[0] - hi + i_ * hi / 4, cp[1] + hi), 'XTHIN')   # R13-A5 cast-iron grate
    CC = dp_clamps(P); pc_ = CC['pc']; hw_ = abs(CC['face'] - pc_[1])                                  # R13-A4 post + stand-off arm to DP-C
    box(pc_[0] - hw_, pc_[1] - hw_, pc_[0] + hw_, pc_[1] + hw_, 'MED')
    V.line((pc_[0] - 0.025, CC['face']), (CC['dp'][0] - 0.025, CC['dp'][1] - 0.07), 'MED'); V.line((pc_[0] + 0.025, CC['face']), (CC['dp'][0] + 0.025, CC['dp'][1] - 0.07), 'MED')
    V.circle(tuple(CC['dp']), 0.075, 'THIN')
    cx = CH['route'][0][0]
    chy = (min(p_[1] for p_ in CH['route']), max(p_[1] for p_ in CH['route']))
    for d_ in (CH['w_out'] / 2, -CH['w_out'] / 2): V.pline([(cx + d_, chy[0]), (cx + d_, chy[1])], 'MED')
    V.line((cx - CH['w_out'] / 2, chy[1]), (cx + CH['w_out'] / 2, chy[1]), 'MED')
    for d_ in (CH['w'] / 2, -CH['w'] / 2): V.line((cx + d_, chy[0]), (cx + d_, chy[1]), 'XTHIN')
    cb_ = P['site']['court']['box']; V.line((cb_[0], cb_[3]), (xg, cb_[3]), 'MED')                    # court north edge y 95.60 (S3 / S2 construction joint)
    gsx = LV9.get('glass_strip_x', [-2.275, xg]); gsy = LV9.get('glass_strip_y', [chy[0], chy[1]])
    V.pline([(gsx[0], gsy[0]), (gsx[0], gsy[1])], 'XTHIN')                                         # glass strip +0.98 edge (falls to the channel)
    d01_ = LV9.get('d01_y', [93.85, 95.35]); V.line((xg, d01_[0]), (xg, d01_[1]), 'THICK')            # D01 opening (sill)
    V.circle(tuple(tc), r, 'MED'); V.circle(tuple(tc), RG.get('D_in', 2 * (r - kb)) / 2, 'THIN'); V.circle(tuple(tc), 0.30, 'THIN')
    V.circle(tuple(CS['dp']), 0.055, 'MED'); V.pline([tuple(p) for p in DB['route']], 'HIDDEN')
    V.pline([tuple(p) for p in LT['route']], 'HIDDEN'); V.pline([tuple(p) for p in SD['route']], 'HIDDEN')
    s.clip_view(None, None, None)
    # R14-A4: S3 falls + spot levels (S_calc court_slab): edge +1.00 -> +0.98 at the ring / CP-C surround -> CP-C grate +0.96
    ct9 = CSL.get('top', [0.98, 1.00]); ct9 = ct9 if isinstance(ct9, list) else [ct9, ct9]
    def fall(a, b):
        p, q = V.P(a), V.P(b); s.line(p, q, 'THIN'); d_ = math.hypot(q[0] - p[0], q[1] - p[1]); ux, uy = (q[0] - p[0]) / d_, (q[1] - p[1]) / d_
        s.fill([q, (q[0] - 1.6 * ux - 0.6 * uy, q[1] - 1.6 * uy + 0.6 * ux), (q[0] - 1.6 * ux + 0.6 * uy, q[1] - 1.6 * uy - 0.6 * ux)], 0.0)
    def spot(p, z_, ha='l'):
        q = V.P(p); s.line((q[0] - 0.7, q[1] - 0.7), (q[0] + 0.7, q[1] + 0.7), 'THIN'); s.line((q[0] - 0.7, q[1] + 0.7), (q[0] + 0.7, q[1] - 0.7), 'THIN')
        s.text(q[0] + (1.2 if ha == 'l' else -1.2), q[1] + 0.3, lv(z_), 2.0, ha=ha, va='b', kind='level', mask=True)
    fall((-3.30, 90.62), (-2.84, 91.12)); spot((-3.36, 90.55), max(ct9), 'r'); spot((-2.84, 90.98), min(ct9), 'r')
    fall((-4.75, 90.70), (-4.33, 92.18)); spot((-4.80, 90.55), max(ct9), 'r'); spot((-4.25, 92.30), min(ct9))
    yn_ = P['site']['court']['box'][3]; fall((-4.60, yn_ - 0.08), (-4.15, 94.05)); spot((-4.65, yn_ - 0.06), LV9.get('edge', max(ct9)), 'r')   # R15-A2: north edge +1.00 -> ring
    for yf_ in (d01_[0] + 0.35, d01_[1] - 0.35): fall((xg - 0.02, yf_), (gsx[0] - 0.04, yf_))         # glass strip: sill line -> channel
    q_ = V.P((xg, (d01_[0] + d01_[1]) / 2)); s.text(q_[0] + 1.0, q_[1] - 5.6, 'D01', 2.0, ha='c', va='t', bold=True, kind='tag', mask=True)
    spot((xg - 0.08, (d01_[0] + d01_[1]) / 2), LV9.get('d01_sill', min(ct9)))
    q9 = V.P((cp[0], cp[1])); s.text(q9[0], q9[1], lv(CSL.get('z_cp', CS['rim'])), 2.0, ha='c', va='m', kind='level', mask=True)   # CP-C grate level
    a_ = V.P((CC['dp'][0], CC['face'])); b_ = V.P(tuple(CC['dp'])); s.dim(a_, b_, 5.0, value=CC['arm'], txt=f"{CC['arm']:.2f}", chain='dpc_arm')
    xt = ox + (Y1 - Y0) * 20 + 6
    labels(s, [(V.P((cp[0] + ho - 0.04, cp[1] + ho * 0.6)), cpc_text(P, short=True).replace(' (A-702 D9)', '')),
               (V.P((cx, 93.9)), f"รางตะแกรง {CH['w'] * 1000:.0f} (นอก {CH['w_out'] * 1000:.0f}) x {cx:.2f} ยาว {CH['L']:.2f} ท้อง {lv(CH['inv_top'])} → {lv(CH['inv_cp'])} ห่างหลุม {CH['tp_clr']:.3f}"),
               (V.P((xg, 91.75)), f"GB1 x {xg:.2f} ห่าง CP-C {clr['CP-C']:.2f} / ราง {clr['D01 channel']:.2f}", V.P((pad['x'] + pc[0] / 2 - 0.04, pad['y'] - pc[1] / 2 + 0.04))[1] + 0.1),
               (V.P((xg - 0.15, d01_[1] - 0.10)), f"ธรณี D01 {lv(LV9.get('d01_sill', 0.98))} y {d01_[0]:.2f}-{d01_[1]:.2f} = แถบหน้ากระจก x {gsx[0]:.3f}..{gsx[1]:.2f} {lv(LV9.get('glass_strip', 0.98))} ไม่มีขั้น ลาดลงราง x {cx:.2f} / ขอบคอร์ต {lv(LV9.get('edge', 1.0))} (S-103)"),
               (V.P((pad['x'] + pc[0] / 2 - 0.04, pad['y'] - pc[1] / 2 + 0.04)), f"ฐาน {LT['pad']} ห่าง CP-C {LT['pad_clr']:.3f}"),
               (V.P(tuple(CS['dp'])), f"DP-C Ø {CS['dp_nom']} เข้าผนังใต้ CP-C ท้อง {DB['inv_j']:+.2f} / แคลมป์ @ ≤ {CC['max']:.2f} ม. บนแขนยื่น {CC['arm_sec']} จากเสา {CC['post']} (A-601 D8)"),
               (V.P((X1 + 0.12, LT['y'])), f"ท่อแยก Ø {LT['nom']} {LT['slope']} ลอด GB2 x {xw:.2f} / แนว A หลังท่อ {LT['cross'][0]['crown']:+.3f} < ท้องคาน {LT['cross'][0]['bottom']:+.2f}"),
               (V.P((tc[0] + 0.3, tc[1] + 0.75)), f"หลุมต้นไม้ Ø {TR['d']:.2f} ศก. ({tc[0]:.2f}, {tc[1]:.2f}) ห่าง CP-C {LT['pit_clr']:.2f} GB2 {TR['tb']['clr_A']:.3f} TB-C {TR['tb']['clr'][0]:.3f} (D10)"),
               (V.P((SD['route'][0][0] * 0.2 + SD['route'][1][0] * 0.8, SD['route'][0][1] * 0.2 + SD['route'][1][1] * 0.8)), f"ท่อซับน้ำ Ø {SD['nom']} {SD['slope']} ยาว {SD['L']:.2f} ท้อง {SD['inv_pit']:+.2f} → {SD['inv_cp']:+.3f}"),
               (V.P((xw - bw / 2, ty[1] + 0.1)), f"GB2 x {xw:.2f} หยุด y {ty[0]:.2f} / {ty[1]:.2f} + TB-C ยื่น {TB['Lc']:.2f} UR {urT:.2f} (S-101)")],
           xt, ytop, oy - 2.0, w=54, avoid=(V.P(tuple(tc)), r * 20.0 + 0.6))
    s.view_title(ox - 6, oy - 29.0, 'D9 ผังบ่อพัก CP-C และหลุมต้นไม้คอร์ต', '1:50', num='D9')
    # ---- D10 section through the tree pit at y = tree centre, looking north (paper u = x, v = z) 1:40
    k = 20.0; xs0, xs1, z0, z1 = -5.05, -1.75, -0.25, 1.30
    ox2 = 219.0; oy2 = ytop - (z1 - z0) * k - 2
    def T(x, z): return (ox2 + (x - xs0) * k, oy2 + (z - z0) * k)
    UR_ = RG.get('under_ring', {}); pitD = RG.get('pit_D', RG.get('D_in', 1.70))
    zg = RG.get('top', TR['z_grate']); zs = TR['soil_b']; zb = TR['gravel_b']; kd = RG.get('h', TR['kerb'][1]); xe, xw_ = tc[0] + r, tc[0] - r
    zur = UR_.get('base', zg - RG.get('h', TR['kerb'][1]) - UR_.get('lean', 0.05))
    ZSB = CSL.get('soffit', 0.85); CSB = 0.05; CJ = 0.012          # slab soffit = GB top (S_calc S3), sand bed 50, isolation joint 12
    ct = CSL.get('top', [0.98, 1.00]); ct = ct if isinstance(ct, list) else [ct, ct]; zcp = CSL.get('z_cp', 0.96); cv = RG.get('cover', 0.04)
    GBs = {g['id']: g for g in P['S'].get('fdn', {}).get('grade_beams', [])}; g1, g2 = GBs.get('GB1', {}), GBs.get('GB2', {})
    def rc(x0, z0_, x1, z1_, lay='MED', g=None):
        pts = [T(x0, z0_), T(x1, z0_), T(x1, z1_), T(x0, z1_)]
        if g is not None: s.fill(pts, g)
        s.pline(pts, lay, True)
    rc(xA - bw / 2, g2.get('top', 0.85) - g2.get('h', 0.80), xA + bw / 2, g2.get('top', 0.85), 'MED', 0.75); rc(xg - bw / 2, g1.get('top', 0.85) - g1.get('h', 0.50), xg + bw / 2, g1.get('top', 0.85), 'MED', 0.75)   # GB2 grid A / GB1 glass line
    # R13-A6: court slab (soffit flush with the grade-beam tops) + sand bed, isolation joint at the kerb ring, ring bars
    for (xa, za), (xb, zb_) in (((xs0, max(ct)), (xw_ - CJ, min(ct))), ((xe + CJ, min(ct)), (cx - CH['w_out'] / 2, min(ct))), ((cx + CH['w_out'] / 2, min(ct)), (xs1, max(ct)))):
        pts = [T(xa, ZSB), T(xb, ZSB), T(xb, zb_), T(xa, za)]; s.fill(pts, 0.88); s.pline(pts, 'MED', True); s.line(T(xa, za), T(xb, zb_), 'THICK')
        s.line(T(xa, ZSB - CSB), T(xb, ZSB - CSB), 'XTHIN')
    for xj in (xw_ - CJ / 2, xe + CJ / 2): s.line(T(xj, ZSB), T(xj, zg - 0.01), 'THICK')                 # preformed joint filler + sealant
    for xk in (xw_, xe - kb):
        xc_ = xk + kb / 2; lc = cv + 0.003                                                        # closed link RB6 at the cover, 1 DB12 top + 1 bottom
        s.pline([T(xk + lc, zg - kd + lc), T(xk + kb - lc, zg - kd + lc), T(xk + kb - lc, zg - lc), T(xk + lc, zg - lc)], 'XTHIN', True)
        for zb_ in (zg - cv - 0.012, zg - kd + cv + 0.012): s.circle(T(xc_, zb_), 0.006 * k, 'THIN', fillc='#000')
        s.fill([T(xk, zur), T(xk + kb, zur), T(xk + kb, zg - kd), T(xk, zg - kd)], 0.55); s.pline([T(xk, zur), T(xk + kb, zur), T(xk + kb, zg - kd), T(xk, zg - kd)], 'THIN', True)   # R15-A3 lean 50 under the ring
        for i_ in range(int((zur - zb) / 0.06)):                                                   # compacted fill under the ring footprint (not excavated)
            z_a = zb + i_ * 0.06; s.line(T(xk, z_a), T(xk + kb, min(z_a + kb, zur)), 'XTHIN')
    # R14-A6: level marks on separate extension lines (no stacking): slab soffit + gravel at the left edge, ring top on the grate, ring bottom inside the pit
    D.level_mark(s, T(xs0 - 0.02, ZSB), lv(ZSB), left=True); D.level_mark(s, T(xs0 - 0.02, zb), lv(zb), left=True)
    q_ = T(tc[0] - 0.70, zg); s.line(T(xw_ + kb, zg), q_, 'XTHIN'); D.level_mark(s, q_, lv(zg))
    q_ = T(xw_ + kb + 0.30, zg - kd); s.line(T(xw_ + kb, zg - kd), (q_[0] + 1.6, q_[1]), 'XTHIN'); D.level_mark(s, q_, lv(zg - kd))
    rc(cx - CH['w_out'] / 2, zg - 0.20, cx + CH['w_out'] / 2, zg, 'MED')
    for xk in (xw_, xe - kb): rc(xk, zg - kd, xk + kb, zg, 'MED', 0.85)                                  # kerb ring + grate seat
    s.line(T(xw_ + kb, zg - 0.02), T(tc[0] - 0.30, zg - 0.02), 'MED'); s.line(T(tc[0] + 0.30, zg - 0.02), T(xe - kb, zg - 0.02), 'MED')   # grate
    for xb in (xw_ + kb + 0.004, xe - kb - 0.004): s.line(T(xb, zg - kd), T(xb, zb), 'THICK')            # R15-A3: pit wall Ø D_in + HDPE root barrier at the inner face
    s.dim(T(xw_ + kb, zb), T(xe - kb, zb), -4.0, value=pitD, txt=f"Ø {pitD:.2f}")
    q_ = T(xw_ - 0.10, zur); s.line(T(xw_, zur), q_, 'XTHIN'); D.level_mark(s, q_, lv(zur), left=True)
    s.line(T(xw_, zs), T(xe, zs), 'XTHIN'); s.line(T(xw_, zb), T(xe, zb), 'THIN')                        # geotextile / gravel base
    for xp in (xw_ + 0.15, xe - 0.15): s.circle(T(xp, SD['inv_pit'] + 0.025), 0.025 * k, 'THIN')       # perforated ring
    for xt_ in (tc[0] - 0.12, tc[0] + 0.12): s.line(T(xt_, zg - 0.30), T(xt_, 1.20), 'THIN')             # trunk
    s.dim(T(xw_, zg), T(xe, zg), 8.5, value=TR['d'], txt=f"Ø {TR['d']:.2f}")
    labels(s, [(T(tc[0] + 0.55, zg - 0.02), f"ตะแกรงเหล็กหล่อ 2 ซีก เสมอผิว {lv(zg)} ช่องลำต้น Ø 0.60 บนเหล็กฉาก L50x50x5 ฝังขอบ"),
               (T(xe - kb / 2, 0.75), f"วงแหวน {RG.get('mark', 'TR-C')} ค.ส.ล. {kb * 1000:.0f} x {kd * 1000:.0f} Ø {2 * r:.2f} / {RG.get('D_in', 2 * (r - kb)):.2f} หลัง {lv(zg)} ท้อง {lv(zg - kd)}: {RG.get('rebar', '2-DB12').split(' (')[0]} + {RG.get('links', 'ปลอกปิด RB6@0.20')} หุ้ม {cv * 1000:.0f} (S-103)"),
               (T(xe + CJ / 2, 0.90), f"รอยต่อแยก {CJ * 1000:.0f} มม. เต็มความหนา โฟมอัด + ซีล PU (พื้นไม่ยึดวงแหวน)"),
               (T(-2.0, 0.93), f"พื้นคอร์ต {CSL.get('mark', 'S3')} ผิวทรายล้าง หนา {round((min(ct) - ZSB) * 1000):.0f} ({lv(min(ct))} ขอบหลุม) - {round((max(ct) - ZSB) * 1000):.0f} ({lv(max(ct))} ขอบคอร์ต) ท้อง {lv(ZSB)} {CSL.get('rebar', 'DB10@0.25').split(' ')[0]} / ฝา CP-C {lv(zcp)} / รอยต่อ S-103 / ทราย {CSB * 1000:.0f} บนดินถมบดอัด"),
               (T(xA + bw / 2, 0.83), f"GB2 แนว A ห่าง {TR['tb']['clr_A']:.3f} (คานช่วงบนเสาเข็ม)"),
               (T(cx, 0.80), f"รางตะแกรง x {cx:.2f} ห่างหลุม {CH['tp_clr']:.3f}"),
               (T(xe - kb, 0.35), f"ผนังหลุม Ø {pitD:.2f} = ผิวในวงแหวน: แผ่นกันราก HDPE 1.0 มม. จากใต้วงแหวน {lv(zg - kd)} ถึงก้นหลุม {lv(zb)} ทับต่อ 300"),
               (T(xe - kb / 2, (zur + zb) / 2), f"ใต้วงแหวน: คอนกรีตหยาบ {UR_.get('lean', 0.05) * 1000:.0f} ({lv(zur)}..{lv(zg - kd)}) บนดินถมบดอัด 95% ชั้นละ 200 / ขุดเฉพาะใน Ø {pitD:.2f} ห้ามขุดใต้วงแหวน"),
               (T(tc[0] + 0.5, 0.40), f"ดินปลูกลึก {TR['soil']:.2f} ถึง {lv(zs)} + ผ้าใยสังเคราะห์"),
               (T(xe - 0.15, SD['inv_pit'] + 0.025), f"หินกรวด 100 ก้น {lv(zb)} + ท่อพรุน Ø {SD['nom']} → CP-C")],
           ox2 + (xs1 - xs0) * k + 4, ytop, 32.0, w=53)
    s.view_title(ox2 - 6, 44.0, f"D10 รูปตัดหลุมต้นไม้ (y {tc[1]:.2f})", '1:50', num='D10')
    s.para(ox2 - 6, 34.0, 'หมายเหตุ D10: ขุดหลุมหลังเทคาน GB2 / TB-C ครบอายุ 7 วัน ใช้แผ่นกันดินชั่วคราวข้างคาน ห้ามขุดใต้ท้องคาน / พันธุ์ไม้รากไม่ชอนไช ตามเจ้าของอาคาร / ระดับ (สามเหลี่ยม) อ้างอิงถนน ±0.00', 70, 2.0, lh=2.4, kind='note')
    s.ref('SN-103'); s.ref('S-101'); s.ref('S-103')

def a702(P):
    s = Sheet('A-702', 'ตารางวัสดุตกแต่งห้อง', 'A', '-')
    FT = P['finish_types']
    rows = []
    for r in P['rooms']:
        f, w, c = r['fin']
        h = f"{r['h']:.2f}" if isinstance(r['h'], (int, float)) else r['h']
        if c == 'C0': h = 'ไม่มีฝ้า (หมายเหตุผนัง)' if isinstance(r['h'], (int, float)) else 'ไม่มีฝ้า (ใต้หลังคา)'
        elif isinstance(r.get('h_under'), (int, float)): h = f"{r['h']:.2f} / ใต้ R21 {r['h_under']:.2f}"     # R24-A1: split ceiling (A-104 note 7)
        zf = P['levels'][r['level']]['z'] - (0.02 if f == 'F2' else 0.0)
        rows.append([r['id'], r['name'], f"{proj.poly_area(r['poly']):.1f}", lv(zf), f, w, c, h, r['owner']])
    yb = s.table(26, 272, [('ห้อง', 12, 'c'), ('ชื่อห้อง', 50, 'l'), ('ตร.ม.', 14, 'c'), ('ระดับพื้น', 16, 'c'), ('พื้น', 12, 'c'), ('ผนัง', 12, 'c'), ('ฝ้า', 12, 'c'), ('สูงฝ้า (ม.)', 30, 'c'), ('งบ', 10, 'c')], rows, h=2.0)
    r3_ = next(x for x in P['rooms'] if x['id'] == 'R03'); cz3_ = {t_: (g_, z_) for g_, z_, t_ in ceil_zones(P, r3_)}; u3_ = cz3_['under'][0]
    ybp = s.para(26, yb - 5, f"หมายเหตุความสูงห้อง: R03 ร้านค้า ใต้หลังคาต่ำ (ทับ R21 เฉพาะลิ้น SP2 {u3_.area / proj.poly_area(r3_['poly']) * 100:.0f} %) ฝ้า C1 {lv(P['levels']['ffl']['z'] + r3_['h'])} สุทธิ {r3_['h']:.2f} ≥ 3.00 ม. ลิ้นใต้ R21 {lv(cz3_['under'][1])} (A-104 ข้อ 7) / กริด 5: หัว G2 {lv(g2_head(P)['head'])} + กล่องฝ้า (A-701) / R08 ออฟฟิศ ฝ้า 2.40 ม. ใต้ชั้นลอย R21 ทั้งห้อง ใช้เกณฑ์ห้องใต้ชั้นลอย กฎกระทรวงฉบับที่ 55 ข้อ 21-22 (≥ 2.40 ม.) [ASSUMED] ยืนยันกับเจ้าพนักงานท้องถิ่น หากไม่เข้าเกณฑ์ ยกฝ้าหรือเปิดฝ้าโล่งถึงใต้พื้นชั้นลอย", 168, 2.0, kind='note')
    ybq = s.para(26, ybp - 4, 'หมายเหตุผนัง (ห้องไม่มีฝ้า / ผนังอิสระ): R05 ห้องไฟฟ้า ใต้ชั้นลอย ผนัง W1 4 ด้าน (W1-04 W1-05 W1-06 W1-18) สูงจาก +1.00 ก่อชนท้องคาน / พื้นชั้นลอย (คานกริด 4 ท้อง +3.66 สูง 2.66 ม.) อุดหัวผนังวัสดุกันไฟ / '
           'R13 ห้องเก็บของ Edge ผนัง W2-03 W2-04 สูง 2.60 ม. (+1.00 ถึง +3.60) ผนังอิสระ ไม่มีฝ้า / R02 ห้องเก็บของโซนผา ผนัง W2-01 W2-02 ถึง +3.70 (ฝ้า C2 +3.60 + 0.10 ใต้ CM_E +3.71 และพ้นค้ำยันแนว B) ผนังอิสระ / ผนังอิสระทั้งสองห้อง ค้ำหัวผนังและปิดช่องปลายผนัง W2-02 W2-04 ถึง girt ตาม A-701 หมายเหตุ 8 / R09 R10 R11 ผนังแนว B บุ W4 กันน้ำ (A-401 หมายเหตุ 8) ฝ้า C2 +3.20 = ค่าหลัก (SN / E ใช้ค่านี้)', 168, 2.0, kind='note')
    s.notes['schedule'] = {'room': [r['id'] for r in P['rooms']], 'ceiling': [k for k in FT if k.startswith('C')]}
    rows = [[k, v['name'], v['boq'], v.get('owner', 'L')] for k, v in FT.items()]
    rows.append(['WL5', 'แผ่นอลูมิเนียมคอมโพสิต 4 มม. สีขาว บนโครงเหล็กกล่อง ปิดแถบหน้าอาคารเหนือหัวกระจก G1 (ระดับหัวตามตาราง A-602 ' + f"{lv(min(r['head'] for r in glass_heads(P)))} ถึง {lv(max(r['head'] for r in glass_heads(P)))} / D02 {lv(d02_head(P)[0])}" + ') ถึงฝ้า C3 +4.20 ยาวตลอดแนว G1 / ช่วงคอร์ต y 90.40-95.60 ต่อผนัง WC (A-701) ถึงใต้หลังคา (A-602)', '- (BOQ_DIFF)', 'L'])
    ybt = s.table(200, 272, [('รหัส', 12, 'c'), ('วัสดุ', 98, 'l'), ('BOQ', 24, 'c'), ('งบ', 10, 'c')], rows, h=2.0, wrap=True)
    s.ref('A-602')
    court_details(s, P, min(ybq, ybt) - 8.0)       # R12-A1/A3: court CP-C junction plan D9 + tree-pit section D10
    return s

def plan():
    return [('A-101', 'ผังพื้นชั้นล่าง', a101), ('A-102', 'ผังชั้นลอย และลาน bouldering', a102), ('A-103', 'ผังหลังคา', a103),
            ('A-104', 'ผังฝ้าเพดาน', a104), ('A-201', 'รูปด้าน E1 (หน้า) และ E2 (หลัง)', a201), ('A-202', 'รูปด้าน E3 (ทิศใต้) และ E4 (ทิศเหนือ)', a202),
            ('A-301', 'รูปตัด 1-1 (ตัดขวางโซนผา)', a301), ('A-302', 'รูปตัด 2-2 (ตัดขวางโซน Edge)', a302), ('A-303', 'รูปตัด 3-3 (ตัดตามยาว)', a303),
            ('A-401', 'ห้องน้ำชาย ผู้พิการ ห้องบริการ (ขยาย)', a401), ('A-402', 'ห้องน้ำหญิง และห้องส้วมหญิงส่วนต่อ (ขยาย)', a402),
            ('A-501', 'บันไดวน SP1 SP2 และราวกันตก', a501), ('A-502', 'บันไดหน้าอาคาร ST1 ST2 และทางลาด RP1', a502),
            ('A-601', 'รายละเอียดเปลือกอาคาร', a601), ('A-602', 'รายละเอียดริบบิ้นหน้าอาคาร', a602),
            ('A-701', 'ตารางประตู หน้าต่าง และกระจก', a701), ('A-702', 'ตารางวัสดุตกแต่งห้อง', a702)]
