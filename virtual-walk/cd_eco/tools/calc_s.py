"""Structural calcs for the CD set.
1. Steel: collects every member group UR from structure/out_eco (already designed by AISC 360-16 LRFD) -> schedule.
2. F4 co-working extension over the women's room (new steel, not in out_eco): joists, edge beam y 101.95, grid 5 beam upsize, columns.
3. Foundations: pile loads per footing, cap flexure / punching / one-way shear, pedestal (encasement) sizes from the base plates,
   pads on soil, grade beams, slab on grade.
Writes calc/S_calc.json + calc/S_calc.md. No prices."""
import sys; sys.dont_write_bytecode = True
import os, json, math, re
import proj

E = 200000.0; FY = 245.0; FC = 24.0; FYR = 390.0; FYT = 235.0
QA, QT = 196.0, 49.0
QA_SOIL = 100.0            # kPa, pads / slab on compacted fill [ASSUMED, verify by plate load test]
GAMMA_C = 24.0

# ------------------------------------------------------------------ steel sections
def bh(d, b, tw, tf):
    hw = d - 2 * tf
    A = 2 * b * tf + hw * tw
    Ix = (b * d ** 3 - (b - tw) * hw ** 3) / 12
    Zx = b * tf * (d - tf) + tw * hw ** 2 / 4
    Iy = 2 * tf * b ** 3 / 12 + hw * tw ** 3 / 12
    ry = math.sqrt(Iy / A)
    return dict(name=f'BH{d}x{b}x{tw}x{tf}', d=d, b=b, tw=tw, tf=tf, A=A, Ix=Ix, Zx=Zx, ry=ry, kgm=A * 7.85e-3)

def shs(B, t):
    b = B - 2 * t; A = B * B - b * b; I = (B ** 4 - b ** 4) / 12; r = math.sqrt(I / A)
    return dict(name=f'SHS{B}x{B}x{t}', A=A, I=I, r=r, kgm=A * 7.85e-3, B=B, t=t)

CAT = [bh(*s) for s in [(200, 100, 4.5, 6), (250, 100, 4.5, 6), (250, 125, 4.5, 6), (250, 125, 4.5, 9), (300, 125, 4.5, 6), (300, 125, 4.5, 9),
                        (300, 150, 4.5, 9), (350, 150, 4.5, 9), (350, 175, 6, 9), (350, 175, 6, 12), (400, 175, 6, 9), (400, 175, 6, 12),
                        (400, 200, 6, 12), (450, 200, 6, 12)]]

def flex(sec, Lb):
    """AISC F2 (compact doubly symmetric I, compact flanges checked)."""
    lam_f = sec['b'] / (2 * sec['tf']); lam_w = (sec['d'] - 2 * sec['tf']) / sec['tw']
    Mp = FY * sec['Zx']
    Mn = Mp
    if lam_f > 0.38 * math.sqrt(E / FY):              # noncompact flange (F3)
        lpf = 0.38 * math.sqrt(E / FY); lrf = 1.0 * math.sqrt(E / FY)
        Sx = sec['Ix'] / (sec['d'] / 2)
        Mn = min(Mn, Mp - (Mp - 0.7 * FY * Sx) * (lam_f - lpf) / (lrf - lpf))
    Lp = 1.76 * sec['ry'] * math.sqrt(E / FY) / 1000
    if Lb > Lp:                                        # conservative linear LTB to Lr ~ 3 Lp
        Sx = sec['Ix'] / (sec['d'] / 2); Lr = 3.0 * Lp
        Mn = min(Mn, Mp - (Mp - 0.7 * FY * Sx) * min(1, (Lb - Lp) / (Lr - Lp))) if Lb < Lr else min(Mn, 0.7 * FY * Sx * (Lr / Lb) ** 2)
    assert lam_w <= 3.76 * math.sqrt(E / FY)
    return 0.9 * Mn / 1e6

def shear(sec): return 1.0 * 0.6 * FY * sec['d'] * sec['tw'] / 1000

def pick_beam(Mu, Vu, defl_fn, Lb, target=0.95):
    for s in sorted(CAT, key=lambda s: s['kgm']):
        ur = max(Mu / flex(s, Lb), Vu / shear(s), defl_fn(s))
        if ur <= target: return s, ur
    raise RuntimeError('no section')

# ------------------------------------------------------------------ F4 extension
def g2_head_r25(P, out):
    """R25-S2 / R26-S1..S4: head member G2-HD of the G2-01 / WG3 glass partition on grid 5 (ASSUMPTIONS A19 / S39, sheets_a.g2_head): glass +1.00..+3.60
    (self weight on the sill), gypsum bulkhead +3.70..+4.20 (C-stud 64, 12 mm board both faces, notched round the ribbon stub B022) + ceiling edge.
    The member stays inside the envelope: west end x -1.95 inside the G1-01 facade frame (inner face x -1.97); both supports are posts:
    west = ribbon post C021 (x -1.85): PL12 packer welded to its north face, 2-M12 horizontal through-bolts (y) beside the post, nuts in the bulkhead lining;
    east = bridge post C040 (x 2.10, under the end of B062, soffit +3.835): PL10 end plate on the member end x 2.04, 2-M12 through-bolts (x) across the
    post at y 97.45 above +3.60, clear of the G2 glass / U-channel line (y 97.55, below +3.60). No hanger: B021 / B041 take no added load.
    Lateral: 0.5 kPa on the glass (A19) over half its height, or a leaning line load 0.75 kN/m at 1.10 (guard load of GR1-5) shared sill / head.
    Every post / bolt check takes the max over 1.4D and 1.2D + 1.6 lateral with the reactions of that case."""
    import re, steel
    mb = {m['id']: m for m in P['members']}; w = [w_ for w_ in P['walls'] if w_['id'] == 'G2-01'][0]; y = w['a'][1]
    g1 = [w_ for w_ in P['walls'] if w_['id'] == 'G1-01'][0]; xg1 = g1['a'][0]                      # facade glass line (inner face of the G1 frame)
    c40, c21, b21, b22, b41, b62 = mb['C040'], mb['C021'], mb['B021'], mb['B022'], mb['B041'], mb['B062']
    assert abs(c40['p0'][0] - b62['p0'][0]) < 1e-6 and abs(c40['p0'][1] - b62['p0'][1]) < 1e-6, 'C040 under the end of B062'
    zg0, zh = 1.00, 3.60; hg = zh - zg0; bh = 0.60; hm = 0.10                         # glass sill / head, bulkhead height (A19), member depth
    xe = c40['p0'][0]; xl = c21['p0'][0]; be = 0.100; bl = 0.075                      # post centres / post widths
    x0m = round(xg1 + 0.02, 3); x1m = round(xe - be / 2 - 0.01, 3)                    # member: 20 inside G1 inner face .. end plate 10 off the C040 west face
    assert x0m > xg1 and x0m < xl - bl / 2 - 0.05, (x0m, xg1)
    Lv = xe - xl; a_ov = xl - x0m                                                     # span post to post (C040 centre, conservative) / west overhang
    qb = 0.30; qc = 0.20; tc = 0.60; wch = 0.03                                       # bulkhead kPa (2 x 12 gypsum + C-stud), ceiling kPa x edge trib, U-channel
    wq = 0.50 * hg / 2; wlean = 0.75 * 1.10 / hg; wH = max(wq, wlean)                # lateral kN/m on the head line (service)
    def run(sec, flat=False):
        p = steel.LIB[sec]; wD = p['kgm'] * 9.81 / 1000 + qb * bh + qc * tc + wch; wBC = qb * bh + qc * tc
        Iv, Il, Zv, Zl = (p['Iy'], p['Ix'], p['Zy'], p['Zx']) if flat else (p['Ix'], p['Iy'], p['Zx'], p['Zy'])     # upright: h vertical / flat: h horizontal
        pv, pl = 0.9 * FY * Zv / 1e6, 0.9 * FY * Zl / 1e6
        Mv14 = 1.4 * wD * Lv ** 2 / 8; Mv12 = 1.2 * wD * Lv ** 2 / 8; Ml = 1.6 * wH * Lv ** 2 / 8
        dv = 5 * wBC * (Lv * 1000) ** 4 / (384 * E * Iv); dl = 5 * wH * (Lv * 1000) ** 4 / (384 * E * Il)
        ch = [('flexure 1.4D', Mv14 / pv), ('biaxial 1.2D + 1.6 lateral', Mv12 / pv + Ml / pl),
              ('deflection bulkhead + ceiling L/360', dv / (Lv * 1000 / 360)), ('lateral deflection L/360', dl / (Lv * 1000 / 360))]
        return dict(sec=sec, wD=round(wD, 3), wBC=round(wBC, 3), Mv=round(Mv14, 2), Ml=round(Ml, 2), phiMv=round(pv, 2), phiMl=round(pl, 2), dv=round(dv, 1), dl=round(dl, 1),
                    ur=round(max(u for _, u in ch), 3), checks=[[k, round(u, 3)] for k, u in ch])
    r32 = run('RHS100x50x3.2'); r32f = run('RHS100x50x3.2', True); rs = run('SHS100x100x3.2')
    assert min(r32['ur'], r32f['ur']) > 1.0 and rs['ur'] <= 1.0, (r32['ur'], r32f['ur'], rs['ur'])                  # RHS100x50x3.2 (A19) fails either way up
    def reac(wv):                                                                     # (west, east) reactions of a uniform load on span Lv + west overhang
        Rw = wv * (Lv + a_ov) ** 2 / (2 * Lv); return Rw, wv * (Lv + a_ov) - Rw
    cases = {'1.4D': (1.4 * rs['wD'], 0.0), '1.2D+1.6lat': (1.2 * rs['wD'], 1.6 * wH)}
    R = {k: (reac(v_), reac(h_)) for k, (v_, h_) in cases.items()}                 # case -> ((Vw, Ve), (Hw, He))
    phiVb12 = 0.75 * 0.45 * 800 * 84.3 / 1000; phiTb12 = 0.75 * 0.75 * 800 * 113.1 / 1000; phiBr = lambda d, t: 0.75 * 2.4 * d * t * 400 / 1000
    fw5 = 0.75 * 0.6 * 490 * 0.707 * 5 / 1000                                         # kN/mm
    def hss_post(u, mem, V, H, ev, Mx_extra=0.0):                                     # post (pinned +1.00 .. top) with V (eccentric ev) + H at the member mid height
        p = steel.LIB.get(mem['sec']) or steel.props_SHS(*(float(v) for v in re.findall(r'[\d.]+', mem['sec'])[:3]))
        Lp = mem['p1'][2] - mem['p0'][2]; ap = zh + hm / 2 - mem['p0'][2]
        M = H * ap * (Lp - ap) / Lp + V * ev + Mx_extra
        N0 = max(float(x_) for x_ in re.findall(r'Nu ([\d.]+)', ' '.join(c_[2] for c_ in u['checks'])))         # max axial over the model's cases
        phiP = float(re.search(r'φPn ([\d.]+)', u['checks'][0][2]).group(1)); pr = (N0 + V) / phiP; m_ = M / (0.9 * FY * p['Zx'] / 1e6)
        return pr + 8 / 9 * m_ if pr >= 0.2 else pr / 2 + m_, M
    # west: PL12 x 170 x 100 packer on the C021 north face (FW5 2 x 100 + 2 x 75), 2-M12 horizontal (y) through the packer + member (crush sleeve), x +-0.06 off the post
    e_w = (y - (c21['p0'][1] + bl / 2 + 0.012))                                       # member centre to packer face: torsion on the bolt / bearing couple (lever 0.05)
    chw = {}
    for k, ((Vw, Ve), (Hw, He)) in R.items():
        Tb = (Hw + Vw * e_w / 0.05) / 2; Vb = Vw / 2
        urp, Mp = hss_post(P['ur']['RIB_P'], c21, Vw, Hw, y - c21['p0'][1])
        chw[k] = [('2-M12 tension + shear (J3)', math.hypot(Tb / phiTb12, Vb / phiVb12)), ('member wall bearing 3.2', math.hypot(Vb, Tb) / phiBr(12, 3.2)),
                  ('packer FW5 350', (Vw + Hw) / (fw5 * 350)), ('packer PL12 bending (17.5 lever)', (Tb * 0.0175) / (0.9 * FY * 100 * 12 ** 2 / 4 / 1e6)),
                  ('C021 side walls (beta 1)', Hw / (2 * FY * 2.3 * (5 * 3.45 + 100) / 1000)), ('C021 N + M (H1)', urp)]
    # east: PL10 x 200 x 100 end plate (FW5 round the member end), 2-M12 through C040 along x at y 97.45, z +3.625 / +3.675 (sleeved)
    e_e = y - c40['p0'][1]; che = {}
    for k, ((Vw, Ve), (Hw, He)) in R.items():
        fz = Ve / 2; fy = He / 2 + Ve * e_e / 0.05                                    # torsion V x e over the 50 bolt pitch
        ur40, M40 = hss_post(P['ur']['BR_P'], c40, Ve, He, e_e, Mx_extra=Ve * be / 2)
        che[k] = [('2-M12 shear', math.hypot(fy, fz) / phiVb12), ('C040 wall bearing 3.2', math.hypot(fy, fz) / phiBr(12, 3.2)),
                  ('end plate PL10 bending', Ve * (y - hm / 2 - c40['p0'][1]) / (0.9 * FY * 100 * 10 ** 2 / 4 / 1e6)),
                  ('end weld FW5 400 + torsion', (Ve + He) / (fw5 * 400) + Ve * e_e * 1e3 * 70.7 / (200 ** 3 / 6) / 1000 / fw5), ('C040 N + M (H1)', ur40)]
    mx = lambda d: [[n_, round(max(d[k][i][1] for k in d), 3)] for i, (n_, _) in enumerate(next(iter(d.values())))]
    ch_w, ch_e = mx(chw), mx(che)
    uC21 = [u_ for n_, u_ in ch_w if n_.startswith('C021 N')][0]
    con = dict(east=dict(spec=f"ปลายตะวันออก x {x1m:.2f}: แผ่นปลาย PL10x200x100 เชื่อมรอบ FW5 + 2-M12 8.8 ร้อยทะลุเสา C040 ({c40['sec']}) แนว x ที่ y {c40['p0'][1]:.2f} ระดับ +3.625 / +3.675 (ปลอกกันยุบ) "
                                   f"เหนือ +3.60 พ้นแนวกระจก/U-channel y {y:.2f} (ไม่ยึด B062 ท้อง {b62['p0'][2] - 0.1125:+.3f})",
                         V=round(max(r_[0][1] for r_ in R.values()), 2), H=round(max(r_[1][1] for r_ in R.values()), 2), ur=round(max(u for _, u in ch_e), 3), checks=ch_e),
               west=dict(spec=f"ปลายตะวันตก x {x0m:.2f} (ในผิวใน G1 x {xg1:.2f}): แผ่นรอง PL12x170x100 เชื่อม FW5 ผิวเหนือเสาริบบิ้น C021 ({c21['sec']} x {xl:.2f}) + 2-M12 8.8 แนวราบร้อยทะลุคาน (ปลอกกันยุบ) "
                                   f"ที่ x {xl - 0.06:.2f} / {xl + 0.06:.2f} ข้างเสา น็อตด้านเหนือในกล่องฝ้า",
                         V=round(max(r_[0][0] for r_ in R.values()), 2), H=round(max(r_[1][0] for r_ in R.values()), 2), ur=round(max(u for _, u in ch_w), 3), checks=ch_w),
               ribbon=dict(ur=round(uC21, 3), checks=[['C021 N + M (H1)', round(uC21, 3)]], note='B021 B041 ไม่รับแรงเพิ่ม (ไม่มีที่แขวน) / C021 รับแรงลงฐานเสา'))
    assert max(con['east']['ur'], con['west']['ur']) <= 1.0, con
    b22x = (round(b22['p0'][0] - bl / 2 - 0.02, 2), round(b22['p0'][0] + bl / 2 + 0.02, 2)); zcl = 4.00          # B022 + cladding notch in the bulkhead
    out['items'].append(dict(id='G2-HD', sec=rs['sec'], ur=rs['ur'], n=1, length=round(x1m - x0m, 2), kgm=round(steel.LIB[rs['sec']]['kgm'], 2), Mu=rs['Mv'], phiMn=rs['phiMv'],
                             what=f"คานหัวกระจก G2-01 แนวกริด 5 ท้อง {zh:+.2f} x {x0m:.2f}..{x1m:.2f}: ยึดเสาริบบิ้น C021 (ตะวันตก) และเสาสะพาน C040 (ตะวันออก)",
                             note=(f"RHS100x50x3.2 (A19 เดิม) ไม่ผ่าน: ตั้ง UR {r32['ur']:.2f} (แอ่นข้าง {r32['dl']} มม.) / นอน UR {r32f['ur']:.2f} (แอ่นดิ่ง {r32f['dv']} มม.) > L/360 → {rs['sec']}: น้ำหนักกล่องฝ้า {qb} kPa x {bh} + ฝ้า {qc} kPa x {tc} "
                                   f"= {rs['wBC']} kN/m ช่วง C021-C040 {Lv:.2f} แอ่น {rs['dv']} มม. ≤ L/360 / แรงข้าง max(0.5 kPa x {hg:.2f}/2, 0.75 x 1.10/{hg:.2f}) = {wH:.2f} kN/m แอ่น {rs['dl']} มม. / "
                                   + ' / '.join(f"{k} {u:.2f}" for k, u in rs['checks'])), checks=rs['checks'], r32=r32))
    out['items'].append(dict(id='G2-HC', sec='PL10 / PL12 + M12', ur=max(con['east']['ur'], con['west']['ur']), n=0,
                             what='จุดยึดคานหัวกระจก G2-HD: แผ่นปลาย + สลักทะลุเสา C040 / แผ่นรอง + สลักทะลุคานที่เสา C021 (กรณีวิกฤตจาก 1.4D และ 1.2D + 1.6 แรงข้าง)',
                             note=con['east']['spec'] + f" UR {con['east']['ur']:.2f} / " + con['west']['spec'] + f" UR {con['west']['ur']:.2f} / " + con['ribbon']['note']))
    return dict(x0=x0m, x1=x1m, xg1=xg1, y=y, zb=zh, zt=round(zh + hm, 2), xe=xe, xl=xl, Lv=round(Lv, 3), wH=round(wH, 2), sec=rs['sec'], ur=rs['ur'],
                r32=r32, r32f=r32f, mem=rs, con=con, z21=round(b21['p0'][2] - 0.075, 3), z62=round(b62['p0'][2] - 0.1125, 3), c40=c40['sec'], c21=c21['sec'],
                b22=[b22x[0], b22x[1]], b22_core=[round(b22['p0'][0] - bl / 2, 4), round(b22['p0'][0] + bl / 2, 4)], z_clad=zcl, x41=b41['p1'][0])

def slab_cores_r28(P):
    """R28-S2: poke-through floor boxes FB (calc/E_calc.json outlets, mount 'floor') = Ø100 cores through the mezz slab R21 (100 mm concrete total on
    50-55 mm metal deck 0.75, A-102 ข้อ 2 / S-401 ข้อ 1, non-composite beams, no shear studs). One-way deck slab spanning across the joists (joists run in y,
    deck ribs span in x between the nearest joist lines). ASSUMPTIONS S40: deck tension area 900 mm2/m at fy 400 (cap), centroid h_r/2 above the soffit,
    shear-bond factor 0.60 on the plastic moment (in lieu of the supplier m-k table), rib pitch 200: lost width = max(core + 2 x 25 tolerance, 1 rib pitch)
    taken off a 1.0 m design strip centred on the core (simple span, D 4.6 / L 5.0 kPa as F4). Rules: core edge >= 0.30 from any steel flange edge
    (deck bearing / fastener / end-lap zone; no studs in the model), core centre in the middle half of the deck span, core edge >= 0.50 from the slab edge
    (room R21 outline), cores on the same deck span >= 1.0 m apart (one opening per design strip)."""
    ep = os.path.join(proj.CD, 'calc', 'E_calc.json'); EC = json.load(open(ep)) if os.path.exists(ep) else {}
    fbs = [o for o in EC.get('outlets', []) if o.get('mount') == 'floor']
    if not fbs: return None
    t, hr, dc = 100.0, 55.0, 100.0                                       # slab total, rib height (upper bound), core diameter mm
    Asd, fyd, kap, pitch, tol = 900.0, 400.0, 0.60, 200.0, 25.0
    D, L = 2.6 + 1.0 + 1.0, 5.0; wu = 1.2 * D + 1.6 * L                 # kPa
    b_loss = max(dc + 2 * tol, pitch) / 1000; bs = 1.0
    d = t - hr / 2; a = Asd * fyd / (0.85 * FC * 1000); phiMn = kap * 0.9 * Asd * fyd * (d - a / 2) / 1e6     # kNm/m
    phiVc = 0.75 * 0.17 * math.sqrt(FC) * (t - hr) * 1000 * (bs - b_loss) / 1000                                    # kN per strip, topping only above the ribs
    zl = P['levels']['mezz']['z']
    mezz = [m for m in P['members'] if m.get('p0') and abs(m['p0'][2] - m['p1'][2]) < 0.05 and zl - 0.6 < m['p0'][2] < zl and m['sec'].startswith(('BH', 'H', 'SHS', 'RHS'))]
    def bf(sec):
        q = re.findall(r'[\d.]+', sec); return float(q[1]) / 1000 if len(q) > 1 else 0.10
    def seg_d(pt, m):
        (x0, y0), (x1, y1) = m['p0'][:2], m['p1'][:2]; dx, dy = x1 - x0, y1 - y0; L2 = dx * dx + dy * dy
        u = max(0.0, min(1.0, ((pt[0] - x0) * dx + (pt[1] - y0) * dy) / L2)) if L2 else 0.0
        return math.hypot(pt[0] - x0 - u * dx, pt[1] - y0 - u * dy)
    def poly_d(pt, poly):
        return min(seg_d(pt, dict(p0=poly[i], p1=poly[(i + 1) % len(poly)])) for i in range(len(poly)))
    rooms = {r['id']: r for r in P['rooms']}
    res = []
    for fb in fbs:
        x, y = fb['at'][:2]; r = dc / 2000
        joist = [m for m in mezz if abs(m['p0'][0] - m['p1'][0]) < 0.01 and min(m['p0'][1], m['p1'][1]) - 0.1 <= y <= max(m['p0'][1], m['p1'][1]) + 0.1]
        xw = max((m['p0'][0] for m in joist if m['p0'][0] < x), default=None); xe = min((m['p0'][0] for m in joist if m['p0'][0] > x), default=None)
        assert xw is not None and xe is not None, f"{fb['tag']} ({x}, {y}): no joist line each side -> move the core into a bay between two joists"
        Ls = xe - xw; a_s = min(x - xw, xe - x)
        near = min(mezz, key=lambda m: seg_d((x, y), m) - bf(m['sec']) / 2); clr = seg_d((x, y), near) - bf(near['sec']) / 2 - r
        poly = rooms[fb['room']]['poly'] if fb.get('room') in rooms else None
        e_clr = (poly_d((x, y), poly) - r) if poly else None
        Mu = wu * Ls ** 2 / 8 * bs; Vu = max(0.0, wu * (Ls / 2 - (a_s - r))) * bs
        sib = [o for o in fbs if o is not fb and abs(o['at'][0] - x) < Ls / 2]
        sp = min((abs(o['at'][1] - y) for o in sib), default=99.0)
        chk = [('deck slab flexure, net strip (1.0 - %.2f) m' % b_loss, Mu / (phiMn * (bs - b_loss))), ('one-way shear at the core edge (topping, net strip)', Vu / phiVc),
               ('core edge to steel flange edge >= 0.30', 0.30 / max(clr, 1e-3)), ('core centre in the middle half of the deck span', (Ls / 4) / max(a_s, 1e-3)),
               ('core spacing on one deck span >= 1.0 m', 1.0 / max(sp, 1e-3))] + ([('core edge to slab edge >= 0.50', 0.50 / max(e_clr, 1e-3))] if e_clr is not None else [])
        ur = max(u for _, u in chk)
        mv = f"ย้ายไป x {(xw + xe) / 2:.2f} (กลางช่วงตง {xw:.2f}-{xe:.2f}) ห่างปีกคาน/ขอบพื้น ≥ 0.30 / 0.50"
        assert ur <= 1.0, f"{fb['tag']} ({x}, {y}) fails {max(chk, key=lambda c: c[1])}: {mv}"
        res.append(dict(tag=fb['tag'], at=[x, y], span=[xw, xe], Ls=round(Ls, 2), a_s=round(a_s, 2), steel=near['id'], steel_clr=round(clr, 2), edge_clr=round(e_clr, 2) if e_clr is not None else None,
                        spacing=round(sp, 2), Mu=round(Mu, 2), phiMn_net=round(phiMn * (bs - b_loss), 2), Vu=round(Vu, 2), phiVc=round(phiVc, 1), ur=round(ur, 3), checks=[[k, round(u, 3)] for k, u in chk]))
    # trimming bars: the core cuts at most 1 wire of the 4 mm @ 0.20 mesh each way (pitch 200 > core 100) -> 2-DB10 x 0.60 each way (crack control at the
    # re-entrant edges; the net strip carries the load without them): As 157 >= cut mesh 2 x 12.6 mm2 each way
    As_cut = 2 * math.pi * 4 ** 2 / 4; As_tb = 2 * math.pi * 10 ** 2 / 4
    assert As_tb >= As_cut
    ur = max(q['ur'] for q in res)
    return dict(cores=res, ur=ur, t=t, hr=hr, dc=dc, b_loss=b_loss, wu=round(wu, 2), phiMn=round(phiMn, 2), trim='2-DB10 ยาว 0.60 ทั้งสองทิศ วางบนลอน deck ใต้ wire mesh ห่างขอบช่อง 25 มม.',
                As_cut=round(As_cut, 1), As_trim=round(As_tb, 1), sleeve='ปลอก PVC Ø100 วางบน deck ก่อนเท (ตัดแผ่น deck ในปลอกหลังคอนกรีตได้กำลัง) หรือเจาะแกนหลังเทเฉพาะในวงที่กำหนด ห้ามตัดเหล็กเสริมรอบช่อง',
                note=(f"พื้นชั้นลอย R21 คอนกรีตรวม {t:.0f} มม. บน deck ลอน {hr:.0f} ทางเดียวข้ามตง: As deck {Asd:.0f} มม.2/ม. fy {fyd:.0f} d {d:.1f} x shear-bond {kap} → กำลัง {phiMn:.2f} kNm/ม. / "
                      f"ช่อง Ø{dc:.0f} หักแถบ {b_loss:.2f} ม. จากแถบ 1.0 ม. (ตัดลอน 1 ลอน pitch {pitch:.0f}) / wu {wu:.2f} kPa (D {D} L {L}) / ตะแกรง 4 มม.@0.20 ถูกตัด ≤ 1 เส้นต่อทิศ → เหล็กเสริมรอบช่อง 2-DB10 x 0.60 ต่อทิศ (เพื่อคุมรอยร้าว)"))

def f4(P):
    import re
    b = P['calc_s']['basis']['loads']
    D = 2.6 + 1.0 + 1.0; L = 5.0                      # kPa, same basis as the existing mezz (calc.json basis)
    wD_s = 0.30                                         # joist self weight kN/m allowance
    xs = [10.66, 12.57, 14.49, 16.30]; y0, y1 = P['gy']['5'], 101.95
    Lj = y1 - y0
    out = dict(basis=f'floor D {D} kPa (deck slab 2.6 + finish/MEP 1.0 + partitions 1.0), L {L} kPa, 1.2D+1.6L, L/360 live, L/240 total', items=[])
    trib = {x: ((xs[i + 1] - x) / 2 if i + 1 < len(xs) else 16.81 - x) + ((x - xs[i - 1]) / 2 if i > 0 else 0) for i, x in enumerate(xs)}   # last joist carries the whole 0.51 strip to the (non-loadbearing) wall x 16.81
    tj = max(trib.values())
    wu = (1.2 * (D * tj + wD_s) + 1.6 * L * tj); Mu = wu * Lj ** 2 / 8; Vu = wu * Lj / 2
    wl = L * tj; wt = D * tj + wD_s + wl
    dfl = lambda s: max(5 * wl * Lj ** 4 * 1e12 / (384 * E * s['Ix']) / (Lj * 1000 / 360), 5 * wt * Lj ** 4 * 1e12 / (384 * E * s['Ix']) / (Lj * 1000 / 240))
    sj, urj = pick_beam(Mu, Vu, dfl, Lb=0.3)
    out['items'].append(dict(id='CM_J4', what=f'ตงชั้นลอยส่วนขยาย x {xs}', sec=sj['name'], span=round(Lj, 2), trib=round(tj, 2), Mu=round(Mu, 1), phiMn=round(flex(sj, 0.3), 1),
                             Vu=round(Vu, 1), ur=round(urj, 3), n=len(xs), length=round(Lj, 2), kgm=round(sj['kgm'], 1)))
    # reactions of the interior joists (factored and service)
    R_int_u = wu * Lj / 2
    R_int_s = (D * trib[12.57] + wD_s + L * trib[12.57]) * Lj / 2
    R_edge_u = (1.2 * (D * trib[10.66] + wD_s) + 1.6 * L * trib[10.66]) * Lj / 2
    # edge beam y 101.95, columns x 10.66 and 16.30, joist loads at 12.57 / 14.49 + guard line 0.75 kN/m (L) + glass/AAC none (wall below is not loadbearing)
    Lb_ = 16.30 - 10.66
    a1, a2 = 12.57 - 10.66, 14.49 - 10.66
    def mmax(P1, P2, w, Lx=None):
        Lx = Lx or Lb_
        ra = (P1 * (Lx - a1) + P2 * (Lx - a2)) / Lx + w * Lx / 2
        return max(ra * a1 - w * a1 ** 2 / 2, ra * a2 - P1 * (a2 - a1) - w * a2 ** 2 / 2), ra
    wg = 1.2 * 0.4 + 1.6 * 0.75
    Mu_e, Ra = mmax(R_int_u, R_int_u, wg); Vu_e = Ra
    Ps = R_int_s
    def dfl_e(s):
        d = sum(Pq * a * (3 * Lb_ ** 2 - 4 * a ** 2) / (48 * E * s['Ix']) * 1e12 for Pq, a in ((Ps, min(a1, Lb_ - a1)), (Ps, min(a2, Lb_ - a2))))
        return d / (Lb_ * 1000 / 240)
    se, ure = pick_beam(Mu_e, Vu_e, dfl_e, Lb=a1)
    out['items'].append(dict(id='CM_E4', what='คานขอบส่วนขยาย แนว y 101.95 (x 10.66 - 16.30)', sec=se['name'], span=round(Lb_, 2), Mu=round(Mu_e, 1), phiMn=round(flex(se, a1), 1),
                             Vu=round(Vu_e, 1), ur=round(ure, 3), n=1, length=round(Lb_, 2), kgm=round(se['kgm'], 1)))
    # grid 5 beam (was CM_N BH300x125x4.5x6, UR 0.871 under the south bay only): joists from both sides now
    ex = P['ur']['CM_N']
    Rs_south = 1.2 * (D * 1.92 + wD_s) + 1.6 * L * 1.92
    Rs_south *= 2.60 / 2
    # point loads on CM_N4 (x from C039 at 10.66): interior joists 12.57 / 14.49 from both sides + the F4 edge joist CM_J4 at x 16.30 (trib 1.16, F4 side only)
    R16_u = (1.2 * (D * trib[16.30] + wD_s) + 1.6 * L * trib[16.30]) * Lj / 2
    XC5 = 16.22; L5 = XC5 - 10.66; a3 = L5
    def pmax(loads, w, Lx):
        rb = (sum(Pq * a for Pq, a in loads) + w * Lx ** 2 / 2) / Lx; ra = sum(Pq for Pq, a in loads) + w * Lx - rb
        Ms = [ra * x - sum(Pq * (x - a) for Pq, a in loads if a < x) - w * x * x / 2 for x in [a for _, a in loads]]
        return max(Ms), ra, rb
    Mu5, Ra5, Rb5 = pmax([(Rs_south + R_int_u, a1), (Rs_south + R_int_u, a2)], 1.2 * 0.5, L5)
    Rb5_ = Rb5; Ra5 = max(Ra5, Rb5)
    Mu5 = max(Mu5, float(ex['checks'][0][2].split('Mu ')[1].split(' ')[0]))
    s5, ur5 = pick_beam(Mu5, Ra5, lambda s: 0.0, Lb=a1)
    out['items'].append(dict(id='CM_N4', what='คานแนว grid 5 (x 10.66 - เสา CM_C5 x 16.22) เพิ่มขนาดจาก ' + ex['sec'], sec=s5['name'], span=round(L5, 2), Mu=round(Mu5, 1), phiMn=round(flex(s5, a1), 1),
                             Vu=round(Ra5, 1), ur=round(ur5, 3), n=1, length=round(L5, 2), kgm=round(s5['kgm'], 1), was=ex['sec']))
    # added reaction on portal column B/5 (MF_LO_MEZZ_COL)
    # B/5 (MF_LO_MEZZ_COL) takes NO load from the F4 extension: CM_N4 east end and the x 16.30 edge joist sit on post CM_C5 (x 16.22), CM_N4 is tied to the column flange with slotted holes (no vertical shear)
    mc = P['ur']['MF_LO_MEZZ_COL']
    out['items'].append(dict(id='MF_LO_MEZZ_COL+', what='เสาโครงหลัก B/5 ไม่รับแรงจากส่วนขยาย F4 (CM_N4 วางบนเสา CM_C5 ยึดปีกเสา B/5 ด้วยรูสล็อตแนวดิ่ง)', sec=mc['sec'], ur=round(mc['ur'], 3),
                             note='UR ตามโมเดลเดิม / แรงจากส่วนขยายลงเสา CM_C5 และฐาน F3 ของ B/5', n=0))
    # levels: top of mezz steel = CM_K (BH375, model centre 3.8725) top flange; F4 beams keep the same TOS, so each post cap = TOS - beam depth
    mk = [m for m in P['members'] if m['grp'] == 'CM_K'][0]; dK = float(re.match(r'BH(\d+)', mk['sec']).group(1)) / 1000
    TOS = round(mk['p0'][2] + dK / 2, 3)
    TCAP = 0.012                                                           # cap plates PL12
    lev = dict(tos=TOS, c5_cap=round(TOS - s5['d'] / 1000, 3), c5_base=-0.20, c39_cap=round(TOS - s5['d'] / 1000, 3), c39_pack=round(max(0.0, s5['d'] / 1000 - dK), 3),
               ck_bot=round(TOS - dK, 3))
    out['lev'] = lev
    # post CM_C5 at (16.22, 97.45): base plate on the B/5 F3 cap at -0.20 inside the combined pedestal PED-B5 (with BPP-002), cap plate top = CM_N4 underside, carries CM_N4 + CM_J4
    Nc5 = Rb5_ + R16_u
    colc5 = shs(100, 6); Lc5 = round(lev['c5_cap'] - TCAP - lev['c5_base'], 3)      # true post length; KL = full length (encasement to +0.85 ignored, conservative)
    Fe5 = math.pi ** 2 * E / (Lc5 * 1000 / colc5['r']) ** 2; Fcr5 = (0.658 ** (FY / Fe5)) * FY if FY / Fe5 <= 2.25 else 0.877 * Fe5
    phiP5 = 0.9 * Fcr5 * colc5['A'] / 1000
    out['items'].append(dict(id='CM_C5', what='เสาส่วนขยาย SHS ที่ (16.22, 97.45) รับปลายคาน CM_N4 + ตงขอบ CM_J4 x 16.30 ฐานในตอม่อ PED-B5', sec=colc5['name'], Nu=round(Nc5, 1), phiPn=round(phiP5, 1),
                             ur=round(Nc5 / phiP5 + 0.05, 3), n=1, length=round(Lc5, 2), kgm=round(colc5['kgm'], 1),
                             note=f"ยาว {Lc5:.2f} ม. (แผ่นฐาน {lev['c5_base']:+.2f} ถึงหัวเสา {lev['c5_cap'] - TCAP:+.3f} + แผ่นหัวเสา PL12 หลังแผ่น {lev['c5_cap']:+.2f} = ใต้ CM_N4) KL {Lc5:.2f} ม. / +0.05 เยื้องศูนย์ / หุ้มในตอม่อ PED-B5 ถึง +0.85"))
    bp2 = [c for c in P['conn']['connections'] if c['id'] == 'BPP-002'][0]
    xp = (16.70 - 0.35, 16.70 + 0.35)                          # 2 piles pitch 0.70 along x under the B/5 cap
    Pw = (bp2['forces']['Pu_max'] / 1.45) / 2 + (Nc5 / 1.45) * (xp[1] - 16.22) / (xp[1] - xp[0]) + GAMMA_C * 1.4 * 0.6 * 0.6 / 2
    out['pile_B5'] = round(Pw, 1)
    out['c5_cant'] = dict(Pu=round(Nc5, 1), arm=round(xp[0] - 16.22 + 0.075, 3), x=16.22, xp=xp[0])     # CM_C5 bears 0.13 m outside the west pile line (+ 75 mm pile tolerance)
    out['items'].append(dict(id='F3-B5', what='ฐาน F3 เสา B/5 รับเสา CM_C5 เพิ่ม (เยื้อง 0.48 ม. จากศูนย์ฐาน) ตอม่อรวม PED-B5', sec='F3 2 เข็ม', Nu=round(Nc5, 1), ur=round(Pw / QA, 3), n=0,
                             note=f'เข็มต้นตะวันตก ใช้งาน {Pw:.0f} / {QA:.0f} kN (B/5 {bp2["forces"]["Pu_max"] / 1.45 / 2:.0f} + CM_C5 {Nc5 / 1.45 * (xp[1] - 16.22) / (xp[1] - xp[0]):.0f} + ฐาน) / ยื่นนอกแนวเข็มตรวจใน S_calc ฐาน F3'))
    # columns of the edge beam
    Nu_c = Ra + max(R_edge_u, R16_u)
    lev['c4_cap'] = round(TOS - se['d'] / 1000, 3); lev['c4_base'] = 1.00
    col = shs(100, 6); Lc = round(lev['c4_cap'] - TCAP - lev['c4_base'], 3)             # base plate +1.00 (BPP-C4) to the cap plate under CM_E4
    Fe = math.pi ** 2 * E / (Lc * 1000 / col['r']) ** 2; Fcr = (0.658 ** (FY / Fe)) * FY if FY / Fe <= 2.25 else 0.877 * Fe
    phiPn = 0.9 * Fcr * col['A'] / 1000
    out['items'].append(dict(id='CM_C4', what='เสาส่วนขยาย SHS ที่ (10.66, 101.95) และ (16.30, 101.95)', sec=col['name'], Nu=round(Nu_c, 1), phiPn=round(phiPn, 1),
                             ur=round(Nu_c / phiPn + 0.05, 3), n=2, length=round(Lc, 2), kgm=round(col['kgm'], 1),
                             note=f"ยาว {Lc:.2f} ม. (แผ่นฐาน +1.00 ถึงหัวเสา {lev['c4_cap'] - TCAP:+.3f} + แผ่นหัวเสา PL12 หลังแผ่น {lev['c4_cap']:+.2f} = ใต้ CM_E4) / แรงอัด Nu/กำลัง {Nu_c / phiPn:.2f} + 0.05 เยื้องศูนย์ (คานวางบนแผ่นหัวเสา)"))
    out['col_service_kN'] = round((Ra + R_edge_u) / 1.45, 1)
    # added guards (not in the model). GR1-5: open mezz / bridge edge along grid 5, x 2.10 - 10.70. Posts are set ONLY on the joist lines
    # (x 2.10 B064, 3.60 J026, 5.20 J027, 6.27 J020, 8.56 J021, 10.66 J022) so the post base moment goes into the joist end through a top tie plate
    # + bottom-flange bearing stiffener (no torsion on the grid-5 edge beams, which are open BH sections without shear studs).
    def shs_zp(B, t_): return (B ** 3 - (B - 2 * t_) ** 3) / 4.0                   # plastic modulus mm3
    def chs_zp(D_, t_): return (D_ ** 3 - (D_ - 2 * t_) ** 3) / 6.0
    hl = 1.6 * 0.75; hpost = 1.24                                                  # factored line load kN/m at +1.10; post height from beam top
    xs = [2.10, 3.60, 5.20, 6.27, 8.56, 10.66]; sp = max(b - a for a, b in zip(xs, xs[1:]))
    Mp = hl * sp * hpost; post = (75, 3.2); phiMp = 0.9 * FY * shs_zp(*post) / 1e6
    Mr = hl * sp ** 2 / 8; phiMr = 0.9 * FY * chs_zp(48.6, 3.2) / 1e6
    out['items'].append(dict(id='GR1-5', what='ราวกันตกเพิ่ม ขอบชั้นลอย/สะพาน กริด 5 x 2.10-10.70: เสา SHS75x75x3.2 เฉพาะแนวตง (x 2.10 3.60 5.20 6.27 8.56 10.66) ราวบน/ล่าง CHS48.6x3.2 ซี่ RB16 @ ≤ 110',
                             sec='SHS75x75x3.2', Mu=round(Mp, 2), phiMn=round(phiMp, 2), ur=round(max(Mp / phiMp, Mr / phiMr), 3), n=len(xs), length=hpost,
                             note=f'ระยะเสาสูงสุด {sp:.2f} ม. / เสา Mu {Mp:.2f} / φMn {phiMp:.2f} kNm / ราวบน Mu {Mr:.2f} / φMn {phiMr:.2f} kNm'))
    arm_t = (150 - 6) / 1000; Tt = Mp / arm_t                                          # tie force at the top flange = bearing at the bottom stiffener
    phiTt = 0.9 * FY * 60 * 8 / 1000
    wl1 = 0.75 * 0.6 * 490 * 0.707 * 6 / 1000                                      # FW6 kN/mm
    Lwt = 2 * 120; phiW = wl1 * Lwt                                                # tie plate welded 120 mm each side of the splice (2 fillets per side -> 2 x 120)
    phiSt = 0.9 * FY * 2 * 45 * 8 / 1000                                           # bottom bearing stiffeners 2-PL8x45 (both sides of the web)
    jm = []
    for g in ('CM_J', 'BR_J'):
        u = P['ur'][g]; ms = re.findall(r'Mu ([\d.]+) / φMn ([\d.]+)', ' '.join(str(c[2]) for c in u.get('checks', [])))
        jm.append((g, max(float(y) for x, y in ms), u['ur']))
    urj = max(Mp / phiM for g, phiM, ur0 in jm)
    out['items'].append(dict(id='GR1-5J', what='จุดต่อเสา GR1-5 / GR1-F4 กับปลายตง: แผ่นยึดบน PL60x8 ยาว 300 มม. เชื่อมข้ามปีกคานขอบถึงปีกบนตง + แผ่นค้ำปีกล่าง 2-PL8x45 (โมเมนต์ปลายตงเป็นลบ ไม่เพิ่มโมเมนต์บวกกลางช่วง)',
                             sec='PL60x8', Tu=round(Tt, 1), phiTn=round(phiTt, 1), ur=round(max(Tt / phiTt, Tt / phiW, Tt / phiSt, urj), 3), n=len(xs) + 2, length=0.30,
                             note=f'แขนโมเมนต์ {arm_t * 1000:.0f} มม. (BR_J BH150) T {Tt:.1f} kN: แผ่น {Tt / phiTt:.2f} / FW6 2x120 มม. {Tt / phiW:.2f} / แผ่นค้ำ {Tt / phiSt:.2f} / ตง ' + ' / '.join(f'{g} Mu ปลาย {Mp:.2f} / φMn {phiM:.1f}' for g, phiM, ur0 in jm)))
    # vertical self-weight of the guard (0.30 kN/m D) on the grid-5 edge beams
    for g, L_, how in (('BR_B', 4.17, 'simple'), ('CM_K', 2.34, 'cant')):
        u = P['ur'][g]; ms = re.findall(r'Mu ([\d.]+) / φMn ([\d.]+)', ' '.join(str(c[2]) for c in u.get('checks', [])))
        Mu0, phiM = max(((float(x), float(y)) for x, y in ms), key=lambda q: q[0] / q[1])
        dM = 1.2 * 0.30 * L_ ** 2 / (8 if how == 'simple' else 2)
        out['items'].append(dict(id=g + '+GR', what=('คาน B062 ขอบสะพานกริด 5' if g == 'BR_B' else 'คาน B059/B060 กริด 5') + ' รับน้ำหนักราวกันตก (แนวดิ่ง)', sec=u['sec'], Mu=round(Mu0 + dM, 1), phiMn=phiM,
                                 ur=round((Mu0 + dM) / phiM, 3), n=0, note=f'ΔMu {dM:.2f} kNm (ราว 0.30 kN/m) บวก Mu วิกฤตของกลุ่ม (ปลอดภัย) / แรงราวแนวราบลงตง ไม่บิดคาน'))
    # GR1-F4: F4 edge y 101.95 from the model end post x 14.81 to the wall x 16.81: new post on the CM_C4 cap at x 16.30, rail cantilevers 0.51 to the wall (gap <= 0.10)
    xf = [10.70, 12.57, 14.49, 16.30]; spf = max(b - a for a, b in zip(xf, xf[1:]))
    trib = max(spf / 2 + 0.51, spf); Mf = hl * trib * hpost
    col_items = [i for i in out['items'] if i['id'] == 'CM_C4']
    ci = col_items[0]; colz = shs(100, 6); phiMc = 0.9 * FY * shs_zp(100, 6) / 1e6
    pr = ci['Nu'] / ci['phiPn']; urc = pr + 8 / 9 * Mf / phiMc if pr >= 0.2 else pr / 2 + Mf / phiMc
    out['items'].append(dict(id='GR1-F4', what='ราวกันตกขอบส่วนขยาย F4 แนว y 101.95 x 10.70-16.81 ทั้งแนว: เสา SHS75x75x3.2 เฉพาะแนวตง/เสา (x 10.70 12.57 14.49 16.30) แทนเสาโมเดล HP047-HP050 ราวยื่นถึงผนัง 0.51 ม.',
                             sec='SHS75x75x3.2', Mu=round(Mf, 2), phiMn=round(phiMp, 2), ur=round(max(Mf / phiMp, urc), 3), n=len(xf), length=hpost,
                             note=f'ระยะเสาสูงสุด {spf:.2f} ม. / เสา x 12.57 14.49 ยึดปลายตง CM_J4 ด้วย GR1-5J / เสา x 10.70 16.30 บนปีกบน CM_E4 ตรงหัวเสา CM_C4: SHS100x6 รับ N+M Pr/Pc {pr:.2f} + M {Mf:.2f}/{phiMc:.1f} → UR {urc:.2f}'))
    # CM_C4 governing UR = N + M from the guard post on its cap (AISC H1-1), not the axial check alone
    ci['ur_axial'] = ci['ur']; ci['ur'] = round(max(ci['ur'], urc), 3)
    ci['note'] += f' / ควบคุม: แรงอัด + โมเมนต์ราว GR1-F4 (H1-1) Pr/Pc {pr:.2f} + M {Mf:.2f}/{phiMc:.1f} kNm → UR {urc:.3f}'
    Lr_ = (10.70 - 2.10) + (16.76 - 10.70)
    out['items'].append(dict(id='GR1-R', what='ราวบน + ราวล่าง GR1-5 / GR1-F4 CHS48.6x3.2 (ราวบน +1.10 จากผิวพื้น)', sec='CHS48.6x3.2', Mu=round(hl * max(sp, spf) ** 2 / 8, 2), phiMn=round(phiMr, 2),
                             ur=round(hl * max(sp, spf) ** 2 / 8 / phiMr, 3), n=2, length=round(Lr_, 2), kgm=3.6))
    # R28-S1: infill bars RB16 (SR24 fy 235, same basis as model MISC_HI) span 0.96 between the rails, simply supported (conservative for flexure + deflection):
    # 0.22 kN point at mid-span or 0.5 kPa over the 110 bar spacing (1.6 x); end welds FW4 all round the bar (L = pi d) for V, and for M if the ends act fixed (PL/8)
    db, Lb_, sb, fyb = 16.0, 0.96, 0.11, 235.0
    Pb = 1.6 * 0.22; wb = 1.6 * 0.5 * sb; Mb_ = max(Pb * Lb_ / 4, wb * Lb_ ** 2 / 8); Vb_ = max(Pb / 2, wb * Lb_ / 2)
    phiMb = 0.9 * fyb * db ** 3 / 6 / 1e6; Ib = math.pi * db ** 4 / 64
    dlb = 220 * (Lb_ * 1000) ** 3 / (48 * E * Ib); dlim = Lb_ * 1000 / 60
    fw4 = 0.75 * 0.6 * 490; te4 = 0.707 * 4                                       # φFnw MPa, throat FW4 mm
    fv4 = Vb_ * 1000 / (math.pi * db * te4); fm4 = (Pb * Lb_ / 8) * 1e6 / (math.pi * db ** 2 / 4 * te4)
    chk_i = [('bar flexure 0.22 kN mid-span', Mb_ / phiMb), ('bar deflection 0.22 kN vs L/60', dlb / dlim), ('end weld FW4 round bar shear', fv4 / fw4), ('end weld FW4 V + M (fixed end PL/8)', math.hypot(fv4, fm4) / fw4)]
    out['items'].append(dict(id='GR1-I', what='ซี่ราว GR1-5 / GR1-F4 RB16 @ 110 มม. ยาว 0.96 ม. (จุด 0.22 kN กลางช่วง / เชื่อมราว FW4 รอบซี่)', sec='RB16', Mu=round(Mb_, 3), phiMn=round(phiMb, 3), ur=round(max(u for _, u in chk_i), 3),
                             n=math.ceil(Lr_ / 0.11), length=Lb_, kgm=1.58, checks=[[k, round(u, 3)] for k, u in chk_i],
                             note=(f'ซี่ RB16 SR24 (fy {fyb:.0f}) ช่วงระหว่างราว {Lb_:.2f} ม. ปลายธรรมดา: จุด 0.22 kN กลางช่วง x 1.6 Mu {Mb_:.3f} / φMn {phiMb:.3f} kNm (UR {Mb_ / phiMb:.2f}) '
                                   f'ควบคุมกว่า 0.5 kPa x {sb:.2f} ม. / แอ่น {dlb:.1f} มม. ≤ L/60 {dlim:.0f} / รอยเชื่อมปลายซี่กับราว CHS48.6 FW4 รอบซี่ ยาว {math.pi * db:.0f} มม.: '
                                   f'เฉือน V {Vb_:.2f} kN UR {fv4 / fw4:.2f} / V + M ปลายยึดแน่น {Pb * Lb_ / 8:.3f} kNm UR {math.hypot(fv4, fm4) / fw4:.2f} / เหมือน MISC_HI ในโมเดล (ช่องว่าง ≤ 100 มม.)')))
    hp = P['ur']['MISC_HP']
    out['items'].append(dict(id='GR1-D', what='ราวกันตกลานต่อเพิ่ม แนว x -1.35 y 68.10-69.70 (หน้าผนังปีน CW3) + ขอบ x 12.20 y 68.10-70.50 หลัง CW3: เสา SHS50x50x3.2 @ ≤ 1.20 รวม 5 ต้น เหมือน MISC_HP ราวบน +7.40',
                             sec=hp['sec'], ur=hp['ur'], n=5, length=1.24, note='เหมือน MISC_HP ในโมเดล ระยะเสา ≤ 1.20: ' + (hp['checks'][0][2] if hp.get('checks') else '')))
    # connections of the F4 addition + added guards (not in the model connections.json): AISC 360-16 J3 / J2, bolts 8.8 threads included
    def vb(d): return 0.75 * 0.45 * 800 * math.pi * d * d / 4 / 1000           # φRnv per bolt, single shear, kN
    def wld(L_mm, a_mm=6, n=2): return 0.75 * 0.6 * 490 * 0.707 * a_mm * L_mm * n / 1000
    def brg(d, t_): return 0.75 * 2.4 * d * t_ * 400 / 1000
    it_ = {i['id']: i for i in out['items']}
    def seat(sec_, Vu, ns=2, ts=8, bs=None, lb=150.0):
        """Beam end bearing on a column cap plate (AISC J10.2 web local yielding at the end + J10.8 bearing stiffeners) and cap-to-post weld FW6 all round (4 x 100, single)."""
        k = sec_['tf'] + 6; bs = bs or min(80.0, (sec_['b'] - sec_['tw']) / 2 - 5)
        Rw = 1.0 * FY * sec_['tw'] * (2.5 * k + lb) / 1000; Rs = 0.75 * 1.8 * FY * ns * ts * (bs - 15) / 1000; Rwd = wld(4 * 100, 6, 1)
        return min(Rw + Rs, Rwd), f'เอว+แผ่นค้ำ {Rw + Rs:.0f} / รอยเชื่อมหัวเสา {Rwd:.0f} kN', bs
    secs = {s_['name']: s_ for s_ in CAT}
    cs = []
    Nc = it_['CM_C4']['Nu']
    r1, t1, b1 = seat(secs[it_['CM_N4']['sec']], Nc5)
    cs.append(dict(id='F4C-1', n=1, what=f"CM_N4 วางบนแผ่นหัวเสา CM_C5 (หลังแผ่น {lev['c5_cap']:+.2f}) รับแรงดิ่งด้วยการแบก / ยึดปีกเสา B/5 ด้วยแผ่น PL10 รูสล็อตแนวดิ่ง 2-M16 กันเซ ไม่รับแรงดิ่ง", Vu=round(Nc5, 1),
                   spec=f"แผ่นหัวเสา PL12x200x200 เชื่อมรอบ FW6 / แผ่นค้ำเอวคาน 2-PL8x{b1:.0f} ตรงหัวเสา / 4-M20 8.8 ยึดปีกล่าง (ยึดตำแหน่ง แรงราบ ไม่รับแรงเฉือนแนวดิ่ง) / {t1}", phiRn=round(r1, 1), ur=round(Nc5 / r1, 3)))
    r2, t2, b2 = seat(secs[it_['CM_E4']['sec']], Nc)
    cs.append(dict(id='F4C-2', n=2, what=f"CM_E4 วางบนแผ่นหัวเสา CM_C4 (หลังแผ่น {lev['c4_cap']:+.2f}) รับแรงดิ่งด้วยการแบก / เสาราว GR1-F4 เชื่อมบนปีกบนคานตรงหัวเสา", Vu=round(Nc, 1),
                   spec=f"แผ่นหัวเสา PL12x200x200 เชื่อมรอบ FW6 / แผ่นค้ำเอวคาน 2-PL8x{b2:.0f} ตรงหัวเสา / 4-M16 8.8 ยึดปีกล่าง (ไม่รับแรงเฉือนแนวดิ่ง) / {t2}", phiRn=round(r2, 1), ur=round(Nc / r2, 3)))
    Vj = it_['CM_J4']['Vu']; nb, d, tp, Lw = 2, 16, 8, 160; cap_ = min(nb * vb(d), nb * brg(d, tp), wld(Lw))
    cs.append(dict(id='F4C-3', n=8, what='CM_J4 → CM_N4 / CM_E4 แผ่นตั้ง PL8 เชื่อมเอวคาน (fin plate) แรงเฉือนแนวดิ่งผ่านสลัก 2-M16', Vu=Vj,
                   spec=f'สลัก 2-M16 8.8 รับแรงเฉือนแนวดิ่ง (เฉือนเดี่ยว) / PL8 / FW6 สองข้าง ยาว {Lw} มม. / สลัก {nb * vb(d):.0f} แบกทาน {nb * brg(d, tp):.0f} รอยเชื่อม {wld(Lw):.0f} kN', phiRn=round(cap_, 1), ur=round(Vj / cap_, 3)))
    # C039: mezz column at (10.66, 97.45) now also carries the CM_N4 west end + the CM_J4 edge joist
    bp = [c for c in P['conn']['connections'] if c['id'] == 'BPP-039'][0]; dR5 = pmax([(R_int_u, a1), (R_int_u, a2)], 0.0, L5)[1]; Nu39 = bp['forces']['Pu_max'] + dR5 + R_edge_u
    ci = it_['CM_C4']
    cp39 = [c for c in P['conn']['connections'] if c['id'] == 'CP-014'][0]['spec']['cap'].split()[0]; tc39 = float(re.match(r'PL(\d+)', cp39).group(1)) / 1000
    L39 = round(lev['c39_cap'] - tc39 - 1.00, 3); lev['c39_top'] = round(lev['c39_cap'] - tc39, 3); lev['c39_cap_pl'] = cp39
    Fe39 = math.pi ** 2 * E / (L39 * 1000 / col['r']) ** 2; phiP39 = 0.9 * ((0.658 ** (FY / Fe39)) * FY if FY / Fe39 <= 2.25 else 0.877 * Fe39) * col['A'] / 1000
    ur39 = Nu39 / phiP39 + 0.05
    Ns39 = (Nu39 / 1.45 + GAMMA_C * 1.40 * 0.6 * 0.6) / 2          # 2-pile cap F3 (proj.footings)
    out['items'].append(dict(id='C039+', what='เสาชั้นลอย C039 (10.66, 97.45) รับปลายคาน CM_N4 + ตงขอบ CM_J4 เพิ่ม', sec=ci['sec'], Nu=round(Nu39, 1), phiPn=round(phiP39, 1), ur=round(max(ur39, Ns39 / QA), 3), n=0,
                             note=f'Nu เดิม {bp["forces"]["Pu_max"]:.0f} + CM_N4 ส่วนเพิ่ม F4 {dR5:.0f} + CM_J4 {R_edge_u:.0f} kN / ยาว {L39:.3f} ม. (ตัดหัวเสาลงถึง {lev["c39_top"]:+.3f}) / +0.05 เยื้องศูนย์ / ฐาน F3 เข็ม 2 ต้น ใช้งาน {Ns39:.0f} / {QA:.0f} kN ต่อต้น'))
    r4, t4, b4 = seat(secs[it_['CM_N4']['sec']], Nu39)
    cs.append(dict(id='F4C-4', n=1, what=f"แผ่นหัวเสา C039 ขั้นระดับ: CM_N4 BH{s5['d']} วางตรงบนแผ่นหัวเสา (หลังแผ่น {lev['c39_cap']:+.2f}) / CM_K BH{dK * 1000:.0f} วางบนแผ่นรอง {lev['c39_pack'] * 1000:.0f} มม. (ใต้คาน {lev['ck_bot']:+.3f}) หลังเหล็กทั้งสองคาน {TOS:+.2f}", Vu=round(Nu39, 1),
                   spec=f"แผ่นหัวเสา {cp39} (CP-014) หลังแผ่น {lev['c39_cap']:+.2f}: ตัดหัวเสา C039 ลงถึง {lev['c39_top']:+.3f} / แผ่นรอง PL{lev['c39_pack'] * 1000:.0f}x150x200 เชื่อม FW6 บนแผ่นหัวเสาใต้ปลาย CM_K / 4-M16 8.8 ยึดปีกล่างแต่ละคาน (ไม่รับแรงเฉือนแนวดิ่ง) / แผ่นค้ำเอวคาน 2-PL8x{b4:.0f} / {t4}",
                   phiRn=round(r4, 1), ur=round(Nu39 / r4, 3)))
    Mp5 = max(it_['GR1-5']['Mu'], it_['GR1-F4']['Mu']); Sw = 75 * 75 + 75 ** 2 / 3; fw = Mp5 * 1e6 / Sw; phiw = 0.75 * 0.6 * 490 * 0.707 * 6
    cs.append(dict(id='GRB-1', what='ฐานเสาราว GR1-5 / GR1-F4: เสาเชื่อมรอบบนปีกบนคาน/ตงโดยตรง (ไม่มีแผ่นฐาน ไม่ใช้สลัก ปีกกว้าง ≥ 100 มม.) + แผ่นค้ำเอวใต้เสา 2-PL8', Vu=round(fw, 1),
               spec='SHS75 เชื่อมรอบ FW6 บนปีกบน / แผ่นค้ำ 2-PL8x45 ใต้ปีกตรงเสา', phiRn=round(phiw, 1), ur=round(fw / phiw, 3), n=len(xs) + len(xf)))
    out['conn'] = cs
    out['g2'] = g2_head_r25(P, out)                                                   # R25-S2
    gc = out['g2']['con']; kc = max(('east', 'west'), key=lambda k: gc[k]['ur']); Vc_ = math.hypot(gc[kc]['V'], gc[kc]['H'])      # R28-S1: G2-HC row on S-601
    cs.append(dict(id='G2-HC', n=2, what='จุดยึดคานหัวกระจก G2-HD: ตะวันออก แผ่นปลาย PL10 + 2-M12 ทะลุเสา C040 / ตะวันตก แผ่นรอง PL12 + 2-M12 ทะลุคานที่เสา C021', Vu=round(Vc_, 2),
                   phiRn=round(Vc_ / gc[kc]['ur'], 1), ur=gc[kc]['ur'], at='G2', dp=1, spec=f"ดู S-401 รูป 2 / วิกฤต{'ตะวันตก' if kc == 'west' else 'ตะวันออก'} UR {gc[kc]['ur']:.2f} (ตะวันออก {gc['east']['ur']:.2f})"))
    out['f4_col_Nu_max'] = round(Nu39, 1)
    out['guard'] = dict(line='y 101.95: เสาเดิมถึง x 14.81 + GR1-F4 ถึงผนัง x 16.81 / grid 5: GR1-5', spec='ราวกันตก MISC_HR/HP/HI ตามแบบชั้นลอยเดิม สูง 1.10 ม.')
    return out

# ------------------------------------------------------------------ foundations
CAPS = {}
def size_caps(P):
    """Start from fdn.CAPS; lengthen a main cap (pile pitch along the frame plane) in 0.1 m steps until every pile <= QA and >= -QT."""
    import fdn
    CAPS.clear(); CAPS.update({k: list(v) for k, v in fdn.CAPS.items()})
    CAPS[2] = [1.40, 0.60, 0.60, 0.35]      # F3: pile pitch 0.70 = 3.2D (fdn.CAPS 1.30 gives 0.60 = 2.7D < 3D)
    # M36 anchors of the fixed bases (BPF, embed 18d = 648 mm + anchor plate 12 + nut) need >= 0.90 m cap under a -0.25 top:
    # 0.25 grout/plate zone + 0.648 + 0.05 plate/nut + 0.075 cover + 2 x DB16 bottom mat = 0.85 -> use 0.90 for every main cap
    for k, v in CAPS.items():
        if v[0] >= 2.0: v[2] = max(v[2], 0.90)
    for _ in range(10):
        pl = pile_loads(P); bad = {p['piles'] for p in pl if p['ur'] > 0.95}      # 5 % margin on the assumed pile capacity
        if not bad: return pl
        for n in bad:
            L, B, D, arm = CAPS[n]; L = round(L + 0.1, 2); CAPS[n] = [L, B, D, round((L - 0.70) / 2, 3)]
    return pl

def pile_loads(P):
    """Worst service pile load per main footing (same combos as fdn.py) + secondary bases from base plate Pu."""
    import fdn
    calc = P['calc_s']['calc']; res = []
    for grp, rr in calc.items():
        for gy, cases in (rr.get('reactions') or {}).items():
            for side in ('A', 'B'):
                g = lambda c, i: cases.get(c, {}).get(side, [0, 0, 0])[i]
                worst = (0, 0)
                n = [f for f in P['fdn_q']['main'] if f['grp'] == grp and f['grid'] == gy and f['side'] == side][0]['piles']
                Lc, Bc, Dc, arm = CAPS[n]
                for w in ('W1', 'W2', 'W3', 'W4', 'W5'):
                    for N, M, fD in ((g('D', 1) + g('L', 1) + g('Lr', 1), g('D', 2) + g('L', 2) + g('Lr', 2), 1.0),
                                     (g('D', 1) + 0.75 * (g('L', 1) + g('Lr', 1) + g(w, 1)), g('D', 2) + 0.75 * (g('L', 2) + g('Lr', 2) + g(w, 2)), 1.0),
                                     (0.6 * g('D', 1) + g(w, 1), 0.6 * g('D', 2) + g(w, 2), 0.6)):
                        Wc = GAMMA_C * Lc * Bc * (Dc + 0.3) * fD; Nt = N + Wc; mrow = n / 2
                        pmax = Nt / n + abs(M) / (2 * arm * mrow) * 2; pmin = Nt / n - abs(M) / (2 * arm * mrow) * 2
                        worst = (max(worst[0], pmax), min(worst[1], pmin))
                res.append(dict(grp=grp, y=float(gy), side=side, piles=n, L=Lc, pmax=round(worst[0], 1), pmin=round(worst[1], 1),
                                ur=round(max(worst[0] / QA, -worst[1] / QT), 3)))
    return res

def cap_design(n, L, B, D, arm, Pu_pile, col_b, col_h, cant=None):
    """Pile cap: flexure at the column face, punching at d/2, one-way shear at d from the face. Bars DB16 both ways bottom."""
    d = D * 1000 - 75 - 16
    if n == 1:
        As_min = 0.0018 * B * 1000 * D * 1000
        nb = max(4, math.ceil(As_min / 201))
        Mu = Pu_pile * 0.075; a = nb * 201 * FYR / (0.85 * FC * B * 1000); phiMn = 0.9 * nb * 201 * FYR * (d - a / 2) / 1e6     # pile placed 75 mm off (tolerance)
        return dict(d=round(d), bars=f'{nb}-DB16 แต่ละทาง ล่าง + {nb}-DB12 บน', ur=round(Mu / phiMn, 3), checks=[['เข็มต้นเดียว เยื้องศูนย์ 75 มม. (ระยะคลาดเคลื่อน) Mu / φMn', round(Mu / phiMn, 3)]])
    # piles along L (2 rows across B when n >= 4)
    ncol = n // 2 if n >= 4 else n
    rows = 2 if n >= 4 else 1
    xs = [(-arm + i * 2 * arm / (ncol - 1)) for i in range(ncol)] if ncol > 1 else [0]
    face = col_h / 2000
    Mu = sum(Pu_pile * rows * (x - face) for x in xs if x > face)
    Ru = 0.85 * FC; dd = d / 1000
    As = Mu * 1e6 / (0.9 * FYR * 0.9 * d)
    As_min = 0.0018 * B * 1000 * D * 1000
    As = max(As, As_min)
    nb = math.ceil(As / 201); sp = (B * 1000 - 150) / max(nb - 1, 1)
    if sp > 200: nb = math.ceil((B * 1000 - 150) / 200) + 1; sp = (B * 1000 - 150) / (nb - 1)
    a = nb * 201 * FYR / (0.85 * FC * B * 1000); phiMn = 0.9 * nb * 201 * FYR * (d - a / 2) / 1e6
    # punching around the column (perimeter at d/2), load = sum of piles outside
    bo = 2 * (col_b + d) + 2 * (col_h + d)
    Vp = Pu_pile * sum(1 for x in xs if abs(x) > (col_h / 2 + d / 2) / 1000) * rows
    phiVc = 0.75 * 0.33 * math.sqrt(FC) * bo * d / 1000
    # one-way shear at d from the face
    V1 = Pu_pile * rows * sum(1 for x in xs if x > face + dd)
    phiV1 = 0.75 * 0.17 * math.sqrt(FC) * B * 1000 * d / 1000
    # transverse bars: As min
    nt = math.ceil((L * 1000 - 150) / 200) + 1
    checks = [['ดัด ที่ผิวเสา', round(Mu / phiMn, 3), f'Mu {Mu:.0f} / φMn {phiMn:.0f} kNm'],
              ['เฉือนทะลุ (d/2)', round(Vp / phiVc, 3), f'Vu {Vp:.0f} / φVc {phiVc:.0f} kN'],
              ['เฉือนทางเดียว (d)', round(V1 / phiV1, 3) if V1 else 0.0, f'Vu {V1:.0f} / φVc {phiV1:.0f} kN']]
    out = dict(d=round(d), bars=f'{nb}-DB16 ทางยาว ล่าง, DB16@0.20 ทางสั้น ล่าง ({nt} เส้น), DB12@0.20 บน 2 ทาง', checks=checks, nb=nb, nt=nt)
    if cant:   # a post bearing outside the pile line (B/5: CM_C5): hogging cantilever about the pile centre, top bars DB12@0.20 (+75 mm pile tolerance in the arm)
        ntop = math.ceil((B * 1000 - 150) / 200) + 1; At = ntop * 113.1; dt = D * 1000 - 50 - 16 - 6
        at = At * FYR / (0.85 * FC * B * 1000); phiMt = 0.9 * At * FYR * (dt - at / 2) / 1e6; Mc = cant['Pu'] * cant['arm']
        checks.append(['ยื่นนอกแนวเข็ม (B/5 เสา CM_C5) เหล็กบน', round(Mc / phiMt, 3), f"Mu {Mc:.1f} / φMn {phiMt:.1f} kNm ({ntop}-DB12 บน)"])
        out['cant'] = dict(Mu=round(Mc, 1), phiMn=round(phiMt, 1), ur=round(Mc / phiMt, 3), ntop=ntop,
                           note=f"F3 ที่ B/5: เสา CM_C5 แบกที่ x {cant['x']:.2f} นอกแนวเข็ม x {cant['xp']:.2f} → โมเมนต์ยื่น Mu {Mc:.1f} kNm (Pu {cant['Pu']:.0f} kN x {cant['arm']:.3f} ม. รวมเข็มคลาด 75 มม.) / กำลังเหล็กบน {ntop}-DB12 {phiMt:.1f} kNm UR {Mc / phiMt:.2f}: เหล็กบนทางยาวต่อเนื่องเต็มฐาน งอฉากลง 12db ที่ปลายตะวันตก")
    out['ur'] = max(c[1] for c in checks)
    return out

GB1_F4 = [((8.56, 88.45), (8.56, 97.45)), ((10.66, 88.45), (10.66, 104.05)), ((8.56, 91.67), (16.86, 91.67)), ((8.56, 94.85), (16.86, 94.85)), ((10.66, 101.95), (16.86, 101.95))]
GB1_DK = [((x, 67.75), (x, 74.65)) for x in (0.05, 6.08, 12.10)]          # y ties of the 2-pile deck-post caps BPP-026/027/028 (y 74.05) to GB2 grid 1 and GB1 grid 2
PED_C_BASES = ('BPP-043', 'BPP-045')                                   # R14-S2 court corner posts beside GB2 A
GB1_DK_LEN = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in GB1_DK)
GB1_F4_LEN = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in GB1_F4)

# R19-S1: grade-beam bars vs the steel encased in the main-frame pedestals (generalises R15-S1 A/4 A/5). ACI 318-19 25.4.3.1 standard hooks:
# psi_e 1.0, psi_o 1.0 (side cover in the pedestal >= 6db), psi_c fc/105 + 0.6, lambda 1.0; psi_r 1.0 for DB16 at c/c >= 6db (GB2 2 bars / GB1 the two
# outer bars, c/c 136), psi_r 1.6 kept for DB12 (conservative, as R15-S1). The GB1 middle bar (c/c 68 < 6db) is NOT hooked: it runs straight into the
# pedestal and stops 25 clear of the steel, not counted at the end (GB1 end checked with the two outer bars).
PSI_C = FC / 105 + 0.6
def LDH(db, psir=1.0): return max(FYR * psir * PSI_C / (23 * math.sqrt(FC)) * db ** 1.5, 8 * db, 150.0)
def LDT(db, psip=1.0):                                                  # ACI 318-19 25.4.4.2 headed bar: psi_e psi_o 1.0, psi_p 1.0 (c/c >= 8db), Abrg >= 4Ab, clear >= 3db
    return max(FYR * psip * PSI_C / (31 * math.sqrt(FC)) * db ** 1.5, 8 * db, 150.0)
HK_CLR = 0.025                                                          # clear from the hook outer face to the steel
GB_BARS = {'GB2': [(-0.068, 16, 1.0, 'บน/ล่าง'), (0.068, 16, 1.0, 'บน/ล่าง'), (-0.070, 12, 1.6, 'กลาง'), (0.070, 12, 1.6, 'กลาง')],
           'GB1': [(-0.068, 16, 1.0, 'บน/ล่าง ริม'), (0.068, 16, 1.0, 'บน/ล่าง ริม'), (0.0, 16, None, 'กลาง')]}    # (lateral offset m, db, psi_r / None = straight, label)
GB_LDH = {k: max(LDH(db, pr) for _, db, pr, _ in v if pr) for k, v in GB_BARS.items()}

def frame_col(P, f):
    """Main-frame column standing in footing f with its base below the pedestal top (+0.85), or None."""
    m_ = [m for m in P['members'] if m.get('sys') == 'MAIN' and m['grp'].endswith('COL') and abs(m['p0'][0] - f['x']) < 0.05 and abs(m['p0'][1] - f['y']) < 0.05 and m['p0'][2] < 0.85]
    return m_[0] if m_ else None

def steel_rects(sec, x0, y0, web=(1.0, 0.0, 0.0), name=''):
    """Plan footprint of an I / H / SHS section as rectangles (x0, x1, y0, y1, part)."""
    v = [float(t) for t in re.findall(r'[\d.]+', sec)]
    if sec.startswith('SHS'):
        B = v[0] / 1000; return [(x0 - B / 2, x0 + B / 2, y0 - B / 2, y0 + B / 2, f'SHS {name}')]
    d, b, tw, tf = (t / 1000 for t in v[:4])
    r = [(-d / 2 + tf, d / 2 - tf, -tw / 2, tw / 2, f'เอว {name}'), (-d / 2, -d / 2 + tf, -b / 2, b / 2, f'ปีก {name}'), (d / 2 - tf, d / 2, -b / 2, b / 2, f'ปีก {name}')]
    if abs(web[0]) < 0.5: r = [(c, dd, a, bb, p) for a, bb, c, dd, p in r]          # web along y
    return [(x0 + a, x0 + bb, y0 + c, y0 + dd, p) for a, bb, c, dd, p in r]

UD_X = 17.50                                                            # rear U-drain centreline (calc_sn ud_x), 0.30 + 2 x 0.10 walls -> west wall face x 17.25
PED_XMAX = UD_X - 0.25 - 0.05                                           # R20-SN1: pedestal east faces <= 17.20 (50 clear of the U-drain wall)
PLATE_COV_MIN = 0.040                                                   # R20-A1: eccentric pedestal, plate edge cover >= 40 on the held face (as PED-C), else 100

def ped_nogo(P):
    """R20-A1: plan boxes whose finished surface is below the pedestal top +0.85 + 0.15 slab (no pedestal may stand in them): front stairs ST1 / ST2,
    RP1 runs + mid landing (y from the top-landing edge 105.50, +1.00 -> +0.20), RP1 bottom landing RP1-LB (+0.20)."""
    out = []
    for st in P['stairs']:
        if 'risers' in st and 'box' in st: out.append((st['id'], list(st['box'])))
        if st['id'] == 'RP1':
            b = st['box']; out.append(('RP1', [b[0], st['top_landing'][3], b[2], b[3]]))
            if st.get('bottom_landing'): out.append(('RP1-LB', list(st['bottom_landing'])))
    return out

def _ovl(a, b, tol=1e-6):
    return a[0] < b[2] - tol and b[0] < a[2] - tol and a[1] < b[3] - tol and b[1] < a[3] - tol

def ped_place(P, f, a, b):
    """R20-A1 / R20-SN1: plan box (x0, y0, x1, y1) of the pedestal of footing f, size a x b mm from ped_req. Centred on the plate unless
    - grid A and the centred box stands in a ramp / stair / landing (ped_nogo): west face held at that box's east edge (PK-R face x -5.09), the
      pedestal grows east to the larger of plate + 100 and the GB hook need (column + 25 + ldh of the beam along x), rounded to 100;
    - east face beyond PED_XMAX (grid B vs the rear U-drain): moved west (grows west only, size kept, no GB enters from the east)."""
    pl = f.get('plate') or ''
    try: d_ = pl.split('PL')[1].split(' ')[0].split('x'); pLx, pBx = float(d_[1]) / 1000, float(d_[2]) / 1000
    except Exception: pLx, pBx = 0.2, 0.2
    x, y = f['x'], f['y']; box = [x - a / 2000, y - b / 2000, x + a / 2000, y + b / 2000]
    hit = [nb for _, nb in ped_nogo(P) if _ovl(box, nb)]
    if hit:
        x0 = max(nb[2] for nb in hit); m_ = frame_col(P, f); need = x + pLx / 2 + 0.10
        if m_:
            d, _, tw, _ = (t / 1000 for t in [float(t) for t in re.findall(r'[\d.]+', m_['sec'])][:4])
            hx = d / 2 if abs(m_['web'][0]) > 0.5 else tw / 2
            need = max(need, m_['p0'][0] + hx + HK_CLR + (GB_LDH['GB2'] if f['grid'].split('/')[0] in ('1', '8') else GB_LDH['GB1']) / 1000)
        a2 = math.ceil((need - x0) * 10 - 1e-9) * 100; box = [round(x0, 3), box[1], round(x0 + a2 / 1000, 3), box[3]]
        assert (x - pLx / 2) - box[0] >= PLATE_COV_MIN - 1e-9, ('R20-A1 plate cover on the held face', f['base'], box)
    if box[2] > PED_XMAX + 1e-9:
        box = [round(PED_XMAX - (box[2] - box[0]), 3), box[1], PED_XMAX, box[3]]
        assert box[2] - (x + pLx / 2) >= 0.10 - 1e-9 and (x - pLx / 2) - box[0] >= 0.10 - 1e-9, ('R20-SN1 plate cover', f['base'], box)
    return [round(v, 3) for v in box]

def TAIL(db):                                                            # 90 deg standard hook, vertical out-to-out from the bar axis: bend 6db inside (3.5db to the
    return 16 * db / 1000                                                # far-face axis) + 12db extension + db / 2 (ACI 318-19 25.3.1) -> m

def ped_tails(P, out):
    """R20-S1: hook tails in elevation. All hooked GB bars stop on one line in front of the steel, so their tails share one vertical plane: every tail
    turns DOWN (top, middle and bottom bars), the bottom tails run into the pedestal below the GB soffit and must stay clear of the base plate.
    Bar axes: top 0.85 - 40 - 9 - db/2, bottom soffit + 40 + 9 + db/2, GB2 middle DB12 at mid-depth. Ranges [axis - TAIL, axis + db/2]."""
    res = {}
    for gid, h_, bars in (('GB1', 0.50, [('บน', 16), ('ล่าง', 16)]), ('GB2', 0.80, [('บน', 16), ('กลาง', 12), ('ล่าง', 16)])):
        top = 0.85; sof = round(top - h_, 3); L = []
        for lab, db in bars:
            z = top - 0.049 - db / 2000 if lab == 'บน' else (sof + 0.049 + db / 2000 if lab == 'ล่าง' else (top + sof) / 2)
            L.append(dict(lab=lab, db=db, z=round(z, 3), tail=round(TAIL(db), 3), end=round(z - TAIL(db), 3), hi=round(z + db / 2000, 3)))
        clr = [round((a['end'] - b['hi']) * 1000) for a, b in zip(L[:-1], L[1:])]                 # tail end of the bar above vs the bar below
        hk = [r for r in out['ped_hooks'] if r['beam'].startswith(gid) and r['anch'] == 'hook']
        pt = max(f.get('z', -0.2) for f in P['footings'] if f['base'] in {r['base'] for r in hk})              # highest base plate top under a hooked bar
        res[gid] = dict(h=h_, soffit=sof, bars=L, clear=clr, plate_top=pt, plate_clear=round((L[-1]['end'] - pt) * 1000), cap_top=-0.25,
                        rule='หางงอลงทุกชั้น (บน กลาง ล่าง) / ล่างลงในตอม่อใต้ท้องคาน')
        assert min(clr) >= 25, ('R20-S1 tails clash', gid, clr)
        assert res[gid]['plate_clear'] >= 25, ('R20-S1 bottom tail on the base plate', gid, res[gid]['plate_clear'])
    return res

def ped_posts(P, f):
    """R19-S3: every vertical steel post standing in footing f with its base below the pedestal top (+0.85): main-frame column, gable / B wind posts
    (WP_*), ribbon posts (RIB_P), court posts (CY_P). Frame column first."""
    m_ = [m for m in P['members'] if abs(m['p0'][0] - f['x']) < 0.05 and abs(m['p0'][1] - f['y']) < 0.05 and m['p0'][2] < 0.85
          and abs(m['p1'][0] - m['p0'][0]) < 0.01 and abs(m['p1'][1] - m['p0'][1]) < 0.01 and re.match(r'(BH|H|SHS)\d', m['sec'])]
    fc = frame_col(P, f)
    return ([fc] if fc else []) + [m for m in m_ if m is not fc]

def ped_req(P, f, a, b):
    """R19-S1: pedestal size (mm) so that the hooked GB bars arriving along x / y develop ldh before the encased frame column (25 clear).
    R19-S3: pedestals of the other encased posts (wind / ribbon / court posts) grow on the axis of a GB line whose hooks lack ldh (same SN hold)."""
    def near(f_, w_):
        return [q for k_, g_ in P['sanitary_fixtures'].items() for v_ in g_.values() if isinstance(v_, list) for q in v_
                if max(abs(q[0] - f_['x']), abs(q[1] - f_['y'])) < w_ / 2000 + (0.162 if k_ == 'WC' else 0.10)]
    m_ = frame_col(P, f)
    if not m_:
        if not ped_posts(P, f) or f['base'] in ('BPP-002', 'BPP-009') + PED_C_BASES: return a, b     # combined pedestals sized below
        a2, b2 = a, b
        for _ in range(3):
            box = [f['x'] - a2 / 2000, f['y'] - b2 / 2000, f['x'] + a2 / 2000, f['y'] + b2 / 2000]
            bad = [r for r in hook_rows(P, f, box) if r['anch'] != 'crank' and r['ldh'] > r['avail']]
            if not bad: break
            a0, b0 = a2, b2
            for r in bad:
                if r['ax'] == 'y': b2 = max(b2, math.ceil((b0 + 2 * (r['ldh'] - r['avail'])) / 100 - 1e-9) * 100)
                else: a2 = max(a2, math.ceil((a0 + 2 * (r['ldh'] - r['avail'])) / 100 - 1e-9) * 100)
        if (a2, b2) != (a, b) and len(near(f, max(a2, b2))) > len(near(f, max(a, b))): return a, b
        return a2, b2
    d, _, tw, _ = (t / 1000 for t in [float(t) for t in re.findall(r'[\d.]+', m_['sec'])][:4])
    hx, hy = (d / 2, tw / 2) if abs(m_['web'][0]) > 0.5 else (tw / 2, d / 2)
    lx = GB_LDH['GB2'] if f['grid'].split('/')[0] in ('1', '8') else GB_LDH['GB1']      # beams along x: GB2 on grids 1 / 8, GB1 on grids 2..7
    ly = GB_LDH['GB2']                                                                   # GB2 A / B along y
    ax = math.ceil((2 * (hx + HK_CLR) * 1000 + 2 * lx) / 100 - 1e-9) * 100; by = math.ceil((2 * (hy + HK_CLR) * 1000 + 2 * ly) / 100 - 1e-9) * 100
    a2, b2 = max(a, ax), max(b, by)
    # keep the SN pipe clearance: SN routes the drains round the square envelope max(a, b) of each pedestal (calc_sn pedestal_boxes); no growth that
    # brings a sanitary outlet inside its pipe clearance (WC soil: gap 0.10 + Ø100 / 2, others waste: gap 0.05 + Ø75 / 2, + 5 mm) -> that pedestal keeps
    # its size, the GB bars there use headed ends instead (ped_hooks)
    # the A and B pedestals of one frame line stay alike (mirror): held on both if either is held
    fl = [f_ for f_ in P['footings'] if (f_.get('grid') or '').split('/')[0] == f['grid'].split('/')[0] and frame_col(P, f_)]
    if (a2, b2) != (a, b) and any(len(near(f_, max(a2, b2))) > len(near(f_, max(a, b))) for f_ in fl): return a, b
    return a2, b2

def gb_frame_lines(P):
    """GB centre lines (ax = beam direction, c = lateral coordinate, r = axial range). R19-S3: + GB1 glass line x -1.97, the F4 / deck-cap GB1 ties and
    the GB2 x -4.00 front-walk edge (same set as sheets_s.grade_beams, TB-C apart: it meets no post)."""
    gx, gy = P['gx'], P['gy']; ys = [gy[k] for k in sorted(gy)]
    L = [dict(id='GB2 A', beam='GB2', ax='y', c=gx['A'], r=[ys[0], ys[-1]]), dict(id='GB2 B', beam='GB2', ax='y', c=gx['B'], r=[ys[0], ys[-1]]),
         dict(id='GB2 1', beam='GB2', ax='x', c=ys[0], r=[gx['A'], gx['B']]), dict(id='GB2 8', beam='GB2', ax='x', c=ys[-1], r=[gx['A'], gx['B']])]
    L += [dict(id=f'GB1 {k}', beam='GB1', ax='x', c=gy[k], r=[gx['A'], gx['B']]) for k in sorted(gy)[1:-1]]
    def seg(id_, beam, a, b):
        return dict(id=id_, beam=beam, ax='y', c=a[0], r=sorted([a[1], b[1]])) if abs(a[0] - b[0]) < 1e-6 else dict(id=id_, beam=beam, ax='x', c=a[1], r=sorted([a[0], b[0]]))
    L += [seg('GB1 x -1.97', 'GB1', (-1.97, ys[0]), (-1.97, ys[-1]))] + [seg('GB1-F4', 'GB1', a, b) for a, b in GB1_F4] + [seg('GB1-DK', 'GB1', a, b) for a, b in GB1_DK]
    L += [seg('GB2 x -4.00', 'GB2', a, b) for a, b in court_trimmers(P)['gb2']]
    return L

def hook_rows(P, f, box, obs=None, pid=None):
    """Bars of every GB line entering pedestal box (minx, miny, maxx, maxy) of footing f, walked to the first encased steel: hooked rows (one per beam /
    side / bar size, kind 'hook'), plus 'pass' rows for bars that clear the steel only with a crank. Outer bars may be cranked <= 30 mm (1:6 inside the
    pedestal) to keep 25 clear of a post: outward first, else inward (not closer than 45 mm to the beam axis)."""
    posts = ped_posts(P, f); m_ = posts[0]
    if obs is None: obs = [r for m in posts for r in steel_rects(m['sec'], m['p0'][0], m['p0'][1], m['web'], m['id'])]
    pid = pid or (f['grid'] if frame_col(P, f) else f['base']); rows = []
    for ln in gb_frame_lines(P):
        ia, il = (1, 0) if ln['ax'] == 'y' else (0, 1)                                # axial / lateral index into (x, y)
        if not (box[il] - 1e-6 <= ln['c'] <= box[il + 2] + 1e-6): continue
        p_lo, p_hi = box[ia], box[ia + 2]
        if not (ln['r'][0] - 1e-6 <= (p_lo + p_hi) / 2 <= ln['r'][1] + 1e-6): continue
        for sg, face, ok in ((1, p_lo, ln['r'][0] < p_lo - 0.01), (-1, p_hi, ln['r'][1] > p_hi + 0.01)):
            if not ok: continue
            sd = {('y', 1): 'S', ('y', -1): 'N', ('x', 1): 'W', ('x', -1): 'E'}[(ln['ax'], sg)]
            res = []
            for o_, db, pr, lab in GB_BARS[ln['beam']]:
                lat = ln['c'] + o_; r_ = db / 2000; shift = 0.0; hit = None
                rcs = [((q[0], q[1], q[2], q[3], q[4]) if ia == 0 else (q[2], q[3], q[0], q[1], q[4])) for q in obs]      # (axial0, axial1, lateral0, lateral1, part)
                cand = sorted([((rc[0] - face) if sg > 0 else (face - rc[1]), rc) for rc in rcs if ((rc[0] - face) if sg > 0 else (face - rc[1])) > -1e-6], key=lambda t: t[0])
                for dist, rc in cand:
                    l0, l1 = rc[2] - HK_CLR - r_, rc[3] + HK_CLR + r_; lt = lat + shift
                    if not (l0 < lt < l1): continue
                    if o_ != 0:
                        so = (l1 - lt) if o_ > 0 else -(lt - l0)                            # outward
                        si = -(lt - l0) if o_ > 0 else (l1 - lt)                            # inward
                        cr = [s_ for s_ in (so, si) if abs(shift + s_) <= 0.030 + 1e-9 and 6 * abs(s_) <= dist - HK_CLR and abs(lt + s_ - ln['c']) >= 0.045 - 1e-9]
                        if cr: shift += cr[0]; continue
                    hit = (dist, rc); break
                if not hit:
                    res.append(dict(o=o_, db=db, kind='through', crank=round(abs(shift) * 1000), lab=lab)); continue
                av = round((hit[0] - HK_CLR) * 1000); pos = round(face + sg * (hit[0] - HK_CLR), 3)
                if pr is None: res.append(dict(o=o_, db=db, kind='straight', avail=av, end=pos, obst=hit[1][4], lab=lab)); continue
                an, ld_ = 'hook', LDH(db, pr)
                if ld_ > av and frame_col(P, f): an, ld_ = 'head', LDT(db)                  # pedestal kept (SN clearance): headed bar ACI 25.4.4
                res.append(dict(o=o_, db=db, kind='hook', anch=an, avail=av, pos=pos, ldh=ld_, psir=pr, obst=hit[1][4], crank=round(abs(shift) * 1000), lab=lab))
            base = dict(ped=pid, base=f['base'], col=m_['id'], sec=m_['sec'], kind='frame' if frame_col(P, f) else 'post', beam=ln['id'], side=sd, ax=ln['ax'], face=round(face, 3))
            hk = [r for r in res if r['kind'] == 'hook']
            for db in sorted({r['db'] for r in hk}, reverse=True):
                rr = [r for r in hk if r['db'] == db]; av = min(r['avail'] for r in rr); ld_ = max(r['ldh'] for r in rr)
                rows.append(dict(base, bar=f"DB{db}", lab=rr[0]['lab'], n=len(rr), avail=av, ldh=round(ld_), anch=('head' if any(r['anch'] == 'head' for r in rr) else 'hook'),
                                 ur=round(ld_ / av, 3), psir=rr[0]['psir'], obst=sorted({r['obst'] for r in rr})[0], pos=min((r['pos'] for r in rr), key=lambda p_: abs(p_ - face)),
                                 crank=max(r['crank'] for r in rr), straight=[dict(db=r['db'], end=r['end'], avail=r['avail']) for r in res if r['kind'] == 'straight']))
            ck = [r for r in res if r['kind'] == 'through' and r['crank']]
            if ck and not hk:
                rows.append(dict(base, bar='/'.join(sorted({f"DB{r['db']}" for r in ck}, reverse=True)), lab=ck[0]['lab'], n=len(ck), anch='crank', crank=max(r['crank'] for r in ck),
                                 avail=None, ldh=None, ur=0.0, straight=[dict(db=r['db'], end=r['end'], avail=r['avail']) for r in res if r['kind'] == 'straight']))
    return rows

def ped_hooks(P, out):
    """R19-S1 / R19-S3: every pedestal encasing steel (main-frame column, wind / ribbon / court post, CM_C5) x every grade beam entering it: bars that would
    cross the web / flange / post stop in 90 deg standard hooks 25 clear of the steel, or pass cranked. Returns the check rows."""
    rows = []
    for f in P['footings']:
        if not ped_posts(P, f): continue
        obs = None
        if f['base'] == 'BPP-002':                                                       # PED-B5: + post CM_C5 SHS100 (16.22, 97.45) in the same pedestal
            m_ = frame_col(P, f); box = out['ped_b5']['box']
            obs = steel_rects(m_['sec'], m_['p0'][0], m_['p0'][1], m_['web'], m_['id']) + steel_rects('SHS100x100x6', out['ped_b5']['x5'], f['y'], name='CM_C5')
        elif f['base'] == 'BPP-009': box = out['brace_ped']['box']                       # VB019-PED (WP004 + brace VB019 upstand)
        elif f['base'] in PED_C_BASES: box = [p_ for p_ in out['ped_c']['posts'] if p_['base'] == f['base']][0]['box']
        else: box = f['ped_box']
        rows += hook_rows(P, f, box, obs)
    return rows

def court_trimmers(P, clr=0.15, bw=0.25, xw=-4.00):
    """R12-A1: GB2 x -4.00 (walkway edge) is broken round the court tree pit (circle yaml site.court tree / tree_d) and its two ends are
    framed by trimmer beams TB-C (GB2 section) west to GB2 grid A. Ends = first 0.05 m step whose beam faces are >= clr off the pit circle.
    Returns the GB2 x -4.00 segments, the trimmer centre lines and the clearances (used by calc_sn, sheets_s, sheets_a)."""
    from shapely.geometry import Point, box as sbox
    C = P['site']['court']; tc = C['tree']; r = C['tree_d'] / 2; gxA = P['gx']['A']; ys = list(P['gy'].values())
    circ = Point(tc[0], tc[1]).buffer(r, 256)
    def clear(y, sg):
        b1 = sbox(xw - bw / 2, y - 1.0, xw + bw / 2, y + bw / 2) if sg < 0 else sbox(xw - bw / 2, y - bw / 2, xw + bw / 2, y + 1.0)
        b2 = sbox(gxA, y - bw / 2, xw, y + bw / 2)
        return min(circ.distance(b1), circ.distance(b2))
    ya = math.floor((tc[1] - r) * 20) / 20
    while clear(ya, -1) < clr - 1e-9: ya = round(ya - 0.05, 2)
    yb = math.ceil((tc[1] + r) * 20) / 20
    while clear(yb, 1) < clr - 1e-9: yb = round(yb + 0.05, 2)
    cA = round(circ.distance(sbox(gxA - bw / 2, ys[0], gxA + bw / 2, ys[-1])), 3)
    return dict(y=[ya, yb], gb2=[((xw, ys[0]), (xw, ya)), ((xw, yb), (xw, ys[-1]))], tb=[((gxA, ya), (xw, ya)), ((gxA, yb), (xw, yb))],
                clr=[round(clear(ya, -1), 3), round(clear(yb, 1), 3)], clr_A=cA, r=r, c=list(tc), x=xw)

# ------------------------------------------------------------------ R23: anchor rods, concrete side (ACI 318-19 ch. 17) at f'c 24
FC_CONN = 28.0                     # structure/tools/connections.py concrete strength (steel-side design there); S-001 / this calc: FC 24
PHI_AR = 0.75                      # ACI 17.5.3 anchor reinforcement (17.5.2.1(a))
LUG_DEPTH = 100                    # lug bearing depth below the grout bed (connections.py hl - 50)

def _dg1_T(N, B, f, Pu, Mu, fc):
    """connections.py base_fixed DG1 anchor resultant re-run at fc (N, mm): returns (T, Y, fpc)."""
    Pu_N, Mu_N = Pu * 1e3, Mu * 1e6; fp = 0.65 * 0.85 * fc * 1.5; q = fp * B
    if Pu_N <= 0: return -Pu_N / 2 + Mu_N / (2 * f), 0.0, 0.0
    e = Mu_N / Pu_N; ecrit = N / 2 - Pu_N / (2 * q)
    if e <= ecrit: return 0.0, N - 2 * e, Pu_N / (B * (N - 2 * e))
    disc = (f + N / 2) ** 2 - 2 * Pu_N * (e + f) / q
    if disc < 0: return None, None, None
    Y = (f + N / 2) - math.sqrt(disc); return max(0.0, q * Y - Pu_N), Y, min(Pu_N / (B * Y), fp)

def ped_bar_xy(box, nb, ins=0.057):
    """R23-S2: pedestal verticals, uniform layout: 4 corners + the rest shared by the faces in proportion to their length (cover 40 + RB9 + db/2)."""
    x0, y0, x1, y1 = box[0] + ins, box[1] + ins, box[2] - ins, box[3] - ins; La, Lb = x1 - x0, y1 - y0
    half = (nb - 4) // 2; na = round(half * La / (La + Lb)); nbb = half - na; pts = [(x0, y0), (x1, y0), (x0, y1), (x1, y1)]
    for i in range(1, na + 1): pts += [(x0 + La * i / (na + 1), y0), (x0 + La * i / (na + 1), y1)]
    for i in range(1, nbb + 1): pts += [(x0, y0 + Lb * i / (nbb + 1)), (x1, y0 + Lb * i / (nbb + 1))]
    return pts, dict(x_face=na, y_face=nbb, s_x=round(La / (na + 1) * 1000), s_y=round(Lb / (nbb + 1) * 1000))

def _ncbg(hef, s1, s2, c, fc, kc=10.0):
    """ACI 17.6.2 breakout of a group in tension (cracked, psi_c,N 1.0, psi_cp,N 1.0, concentric). s1 / s2 = outer anchor spread in x / y,
    c = edge distances [x-, x+, y-, y+] (mm). 17.6.2.1.2: 3 or more edges < 1.5 hef -> hef' = max(ca,max / 1.5, s / 3)."""
    near = [v for v in c if v < 1.5 * hef]; red = len(near) >= 3
    h = max(max(near) / 1.5, max(s1, s2) / 3) if red else hef; h = min(h, hef)
    ANc = (min(c[0], 1.5 * h) + s1 + min(c[1], 1.5 * h)) * (min(c[2], 1.5 * h) + s2 + min(c[3], 1.5 * h)); ANco = 9 * h * h
    psi_ed = 1.0 if min(c) >= 1.5 * h else 0.7 + 0.3 * min(c) / (1.5 * h)
    Nb = kc * math.sqrt(fc) * h ** 1.5
    return dict(hef=round(h), reduced=red, ANc_ANco=round(ANc / ANco, 3), psi_ed=round(psi_ed, 3), Ncbg=round(ANc / ANco * psi_ed * Nb / 1000, 1))

def anchors_r23(P, out):
    """R23-S1..S3. BPF fixed bases: every anchor headed (plate washer PL12x80x80 + nut at the embedded end) -> pullout 17.6.3.2.1;
    BPP pinned bases: hooked rods 4d -> pullout 17.6.3.2.2; Tu per bolt from connections.json (re-run at f'c 24 for the BPF stress block).
    BPF anchor heads sit in the pile cap (plate underside ~ -0.24, grout 50, head ~ -0.85); breakout reference 17.6.2 (cap, and the pedestal faces as
    if the cap were no wider), design by anchor reinforcement 17.5.2.1(a): pedestal verticals DB16 within 0.5 hef of the tension anchors, carried
    down into the cap with a 90 deg hook on the bottom mat, developed below (ldh) and above (ld) the 35 deg breakout surface."""
    J = P['conn']; B_ = J['bolts']; fpd = {f['base']: f for f in P['footings']}
    Ab16 = 201.1; db = 16.0; ldh16 = LDH(db); ld16 = math.ceil(FYR / (2.1 * math.sqrt(FC)) * db)           # 25.4.3.1 / 25.4.2.3 (DB19 and smaller, cover / spacing ok)
    pbar = PHI_AR * Ab16 * FYR / 1000
    rows, lug = [], []
    for c in [c for c in J['connections'] if c['type'] == 'BPF']:
        f = fpd[c['id']]; sp = c['spec']; d = int(re.search(r'M(\d+)', sp['anchors']).group(1)); emb = int(re.search(r'embed (\d+)', sp['anchors']).group(1))
        tp, N, Bp = (float(v) for v in re.findall(r'\d+', sp['plate'])[:3]); nside = int(re.match(r'(\d+)-', sp['anchors']).group(1)) // 2
        bl = [B_[i]['p'] for i in c['bolts']]; xc, yc, zp = c['at']; fx = max(abs(p[0] - xc) for p in bl) * 1000
        Tb28 = float(re.search(r'Tu/bolt (\d+)', [k for k in c['checks'] if k[0] == 'anchor tension'][0][2]).group(1))
        # f'c 24 vs 28: worst ratio of the anchor resultant over the envelope (Pu_min..Pu_max, 0.3..1.0 Mu), cases with T >= 0.5 of the governing one.
        # Plate: tension side t ~ sqrt(T), compression side t ~ sqrt(fp Y (m - Y/2)) with fp Y B = T + Pu -> both demands grow <= rT, t by <= sqrt(rT)
        Fo = c['forces']; rT = 1.0
        for i in range(41):
            Pu = Fo['Pu_min'] + (Fo['Pu_max'] - Fo['Pu_min']) * i / 40
            for j in range(8):
                Mu = Fo['Mu'] * (0.3 + 0.1 * j); a = _dg1_T(N, Bp, fx, Pu, Mu, FC_CONN); b = _dg1_T(N, Bp, fx, Pu, Mu, FC)
                if a[0] is None or b[0] is None: continue
                if a[0] >= 0.5 * nside * Tb28 * 1e3: rT = max(rT, b[0] / a[0])
        Tb = Tb28 * rT; Tg = nside * Tb
        ur_steel = [k for k in c['checks'] if k[0] == 'anchor tension'][0][1] * rT
        ur_plate = [k for k in c['checks'] if k[0].startswith('plate thickness')][0][1] * rT ** 0.5
        # headed pullout 17.6.3.2.1: plate washer 80 x 80 x 12, bearing taken to nut width + 2 t (projection <= t), net of the rod, cracked psi_c,P 1.0
        snut = {24: 36, 36: 55}.get(d, 1.5 * d); wb = min(80.0, snut + 2 * 12); Abrg = wb * wb - math.pi * d * d / 4
        phiNp = 0.70 * 1.0 * 8 * Abrg * FC / 1000
        # hef: embed below the plate underside - grout 50 - nut (d) - washer 12 (bearing face = top of the washer)
        hef = emb - 50 - d - 12; zs = zp - tp / 1000 - 0.050; zh = zs - hef / 1000
        L, Bc, Dc = f['cap']; capbot = -0.25 - Dc; zhk = capbot + 0.075 + 0.032 + db / 2000                         # hook on the bottom mat (2 x DB16)
        box = out['ped_boxes'][c['id']]; nb = int([p['bars'] for p in out['pedestals'] if c['id'] in p['bases']][0].split('-')[0])
        bars, lay = ped_bar_xy(box, nb)
        # R25-S1: cap-end anchorage of the anchor-reinforcement bars. Hook psi_r 1.0 only at c/c >= 6db (Table 25.4.3.2, no confining ties around the hooks);
        # closer bars -> psi_r 1.6 (ldh 294 > 242..253 available) -> headed DB16 instead (S33 product, Abrg >= 4Ab, head on the bottom mat, bearing face 12 above
        # the bar end): ldt 25.4.4.2 psi_p 1.6 (c/c < 8db, no Att), psi_o 1.0 (side cover in the cap >= 6db), psi_e 1.0
        s_cc = min(lay['s_x'], lay['s_y']); psir = 1.0 if s_cc >= 6 * db else 1.6; ldh_r = LDH(db, psir); end = 'hook' if psir == 1.0 else 'head'
        ldt_p = LDT(db, 1.0 if s_cc >= 8 * db else 1.6); t_hd = 12
        l_req = ldh_r if end == 'hook' else ldt_p; off = 0 if end == 'hook' else t_hd
        sides = []
        for sg in (-1, 1):
            ta = [(p[0], p[1]) for p in bl if (p[0] - xc) * sg > 0]
            cnt = []
            for bx_, by_ in bars:
                r = min(math.hypot(bx_ - ax, by_ - ay) for ax, ay in ta) * 1000
                if r > 0.5 * hef: continue
                zc = zh + max(0.0, r - wb / 2) / 1.5 / 1000                                                          # 35 deg cone from the washer edge
                below = round((zc - (zhk - db / 2000)) * 1000) - off; above = round((0.80 - zc) * 1000)
                cnt.append(dict(r=round(r), below=below, above=above))
            ok = [q for q in cnt if q['below'] >= l_req and q['above'] >= ld16]
            n_h16 = len([q for q in cnt if q['below'] + off >= LDH(db, 1.6) and q['above'] >= ld16])            # what a psi_r 1.6 hook would develop (reference)
            ys_ = sorted(p[1] for p in ta); sy = (ys_[-1] - ys_[0]) * 1000
            xa = ta[0][0]; ccap = [(xa - (f['x'] - L / 2)) * 1000, (f['x'] + L / 2 - xa) * 1000, (ys_[0] - (f['y'] - Bc / 2)) * 1000, (f['y'] + Bc / 2 - ys_[-1]) * 1000]
            cped = [(xa - box[0]) * 1000, (box[2] - xa) * 1000, (ys_[0] - box[1]) * 1000, (box[3] - ys_[-1]) * 1000]
            if sg < 0: ccap[1] = cped[1] = 1e9                                                                       # inner side: no edge
            else: ccap[0] = cped[0] = 1e9
            sides.append(dict(side='W' if sg < 0 else 'E', n=len(ok), n_hook16=n_h16, r_max=max(q['r'] for q in ok) if ok else None, below_min=min(q['below'] for q in ok) if ok else None,
                              above_min=min(q['above'] for q in ok) if ok else None, brk_cap=_ncbg(hef, 0.0, sy, ccap, FC), brk_ped=_ncbg(hef, 0.0, sy, cped, FC)))
        gov = min(sides, key=lambda s_: s_['n']); n_req = math.ceil(Tg / pbar - 1e-9); hp = max(0, math.ceil((n_req - gov['n']) / 2))
        n_tot = gov['n'] + 2 * hp; phiAs = round(n_tot * pbar, 1)
        brk = min(sides, key=lambda s_: s_['brk_cap']['Ncbg'])
        rows.append(dict(id=c['id'], grid=f['grid'], anchors=f"{2 * nside}-M{d}", hef=hef, Tb28=Tb28, rT=round(rT, 3), Tb=round(Tb, 1), Tg=round(Tg, 1), ur_steel=round(ur_steel, 3), ur_plate=round(ur_plate, 3),
                         phiNp=round(phiNp, 1), ur_pull=round(Tb / phiNp, 3), ped=list(round(v * 1000) for v in (box[2] - box[0], box[3] - box[1])), nb=nb, layout=lay,
                         n_bars=gov['n'], side=gov['side'], sides=[{k: v for k, v in s_.items() if not k.startswith('brk')} for s_ in sides], n_req=n_req, hairpins=hp, n_tot=n_tot, phiAs_fy=phiAs,
                         ur_ar=round(Tg / phiAs, 3), below_min=gov['below_min'], above_min=gov['above_min'], ldh=round(ldh16), ld=ld16, end=end, s_cc=s_cc, psir=psir, l_req=round(l_req), ldh_r=round(ldh_r), ldt=round(ldt_p), n_hook16=min(s_['n_hook16'] for s_ in sides), z_head=round(zh, 3), z_hook=round(zhk, 3), cap=[L, Bc, Dc],
                         brk_cap=dict(brk['brk_cap'], phiN=round(0.70 * brk['brk_cap']['Ncbg'], 1), ur=round(Tg / (0.70 * brk['brk_cap']['Ncbg']), 2)),
                         brk_ped=dict(brk['brk_ped'], phiN=round(0.70 * brk['brk_ped']['Ncbg'], 1), ur=round(Tg / (0.70 * brk['brk_ped']['Ncbg']), 2))))
        assert rows[-1]['ur_pull'] <= 1.0 and rows[-1]['ur_ar'] <= 1.0 and rows[-1]['ur_steel'] <= 1.0 and rows[-1]['ur_plate'] <= 1.0, ('R23 BPF anchorage', rows[-1])
        assert gov['n'] == 0 or (gov['below_min'] >= l_req and gov['above_min'] >= ld16), ('R23 bar development', c['id'])
        assert end == 'head' or s_cc >= 6 * db, ('R25-S1 hooked anchor bars at c/c < 6db need psi_r 1.6 or a head', c['id'], s_cc)
        assert end == 'hook' or l_req == ldt_p, ('R25-S1 headed bar ldt', c['id'])
        # R23-S3: shear lug bearing at f'c 24 on the 100 mm below the grout bed, lug in a grouted pocket (lug + 50 each side, >= 110 deep)
        tl, wl, hl = (int(v) for v in re.findall(r'\d+', sp['lug'])[:3])
        phiB = 0.65 * 0.85 * FC * wl * LUG_DEPTH / 1000
        lug.append(dict(id=c['id'], lug=sp['lug'], Vu=round(Fo['Vu'], 1), phiBn=round(phiB, 1), ur=round(Fo['Vu'] / phiB, 3), ur28=[k for k in c['checks'] if k[0] == 'shear lug bearing'][0][1],
                        pocket=[wl + 100, tl + 100, LUG_DEPTH + 10]))
        assert lug[-1]['ur'] <= 1.0
    # BPP: hooked rods 4d, pullout 17.6.3.2.2 (eh 4 da within 3..4.5 da), cracked psi_c,P 1.0, phi 0.70; breakout of the 4-rod group in the cap / pad (reference)
    bpp = []
    for c in [c for c in J['connections'] if c['type'] == 'BPP']:
        d = int(re.search(r'M(\d+)', c['spec']['anchors']).group(1)); emb = int(re.search(r'embed (\d+)', c['spec']['anchors']).group(1))
        m_ = re.search(r'Tu/bolt ([\d.]+)', ' '.join(k[2] for k in c['checks'])); Tb = float(m_.group(1)) if m_ else 0.0
        phiNp = 0.70 * 1.0 * 0.9 * FC * 4 * d * d / 1000
        ur_brg = [k for k in c['checks'] if k[0] == 'concrete bearing'][0][1] * FC_CONN / FC
        brk = None
        if Tb > 0 and c['id'] in fpd and fpd[c['id']].get('cap'):
            f = fpd[c['id']]; L, Bc, Dc = f['cap']; bl = [B_[i]['p'] for i in c['bolts']]; xs = [p[0] for p in bl]; ys = [p[1] for p in bl]
            hef = emb - 50 - d; cc = [(min(xs) - (f['x'] - L / 2)) * 1000, (f['x'] + L / 2 - max(xs)) * 1000, (min(ys) - (f['y'] - Bc / 2)) * 1000, (f['y'] + Bc / 2 - max(ys)) * 1000]
            brk = _ncbg(hef, (max(xs) - min(xs)) * 1000, (max(ys) - min(ys)) * 1000, cc, FC); brk['ur'] = round(4 * Tb / (0.70 * brk['Ncbg']), 3)
        bpp.append(dict(id=c['id'], d=d, Tb=Tb, phiNp=round(phiNp, 1), ur_pull=round(Tb / phiNp, 3), ur_brg=round(ur_brg, 3), brk=brk))
        assert bpp[-1]['ur_pull'] <= 1.0 and ur_brg <= 1.0 and (brk is None or brk['ur'] <= 1.0), ('R23 BPP', bpp[-1])
    # R24-S2: lug pocket (-0.29 .. -0.40 below a seat at -0.29) vs the cap top mat DB12@0.20 both ways at 75 cover (axes -0.331 / -0.343): 1-2 bars per
    # direction cross the pocket -> shifted aside (not cut), 25 clear to the pocket face; the local gap stays <= 0.40 <= max spacing min(3h, 450)
    # (ACI 7.7.2.3 / 24.4.3.3), As per metre width of the cap unchanged (bars moved, not removed) -> top-mat hogging / shrinkage checks unchanged
    s_tm, db_tm, cv_tm = 200, 12, 75; z_tm = [round(-0.25 - (cv_tm + db_tm / 2) / 1000, 3), round(-0.25 - (cv_tm + 1.5 * db_tm) / 1000, 3)]
    pk_bot = round(-0.29 - lug[0]['pocket'][2] / 1000, 3)                                            # deepest seat (PL40 at -0.20) -0.29
    gaps = []
    for l_ in lug:
        for dim_ in l_['pocket'][:2]:
            g_ = dim_ + 2 * (25 + db_tm / 2); n_ = math.ceil(dim_ / s_tm); gaps.append(dict(dim=dim_, n_shift=n_, gap=round(g_)))
    D_min = min(r['cap'][2] for r in rows) * 1000; s_max = min(3 * D_min, 450)
    topmat = dict(bars=f'DB12@{s_tm / 1000:.2f} สองทาง หุ้ม {cv_tm}', z=z_tm, pocket=[-0.29, pk_bot], clash=z_tm[1] > pk_bot, n_shift=max(g['n_shift'] for g in gaps),
                  gap_max=max(g['gap'] for g in gaps), gap_lim=400, s_max=round(s_max), clear=25,
                  rule='เหล็กบนฐานรากที่ผ่านช่องเว้น lug ให้เลื่อนหลบข้างช่อง ระยะเฉพาะที่ ≤ 0.40 ห้ามตัด')
    assert topmat['gap_max'] <= topmat['gap_lim'] <= topmat['s_max'], ('R24-S2 top mat local spacing', topmat)
    bg = max(bpp, key=lambda r: r['ur_pull']); bk = max([r for r in bpp if r['brk']], key=lambda r: r['brk']['ur'])
    nmin = {r['id']: r['n_tot'] for r in rows}
    return dict(bpf=rows, lug=lug, topmat=topmat, bpp_gov=bg, bpp_brk=dict(id=bk['id'], **bk['brk']), bpp_n=len(bpp), bpp_ur_brg=max(r['ur_brg'] for r in bpp),
                ldh=round(ldh16), ld=ld16, phi_bar=round(pbar, 1), rT_max=max(r['rT'] for r in rows),
                ldh16r=round(LDH(16.0, 1.6)), ldt16=round(LDT(16.0, 1.6)), head_ids=[r['id'] for r in rows if r['end'] == 'head'], hook_ids=[r['id'] for r in rows if r['end'] == 'hook'],
                below_head=min([r['below_min'] for r in rows if r['end'] == 'head'] or [0]), below_hook=min([r['below_min'] for r in rows if r['end'] == 'hook'] or [0]),
                note=(f"BPF ทุกตัว (M24 M36) ปลายฝังแผ่นยึด PL12x80x80 + น็อต / BPP (M20 M24) งอปลาย 4d / เหล็กยืนตอม่อ DB16 ภายใน 0.5hef รอบสลักฝั่งดึง = anchor reinforcement "
                      f"(ACI 17.5.2.1a φ 0.75) ลงฐานรากงอฉากบนเหล็กล่าง"))

def foundations(P, f4res):
    import fdn
    pl = size_caps(P)
    for t in P['footing_types']:
        if t['piles'] in CAPS: t['cap'] = CAPS[t['piles']][:3]
    for f in P['footings']:
        if f['piles'] in CAPS: f['cap'] = CAPS[f['piles']][:3]
    out = dict(basis=f'เสาเข็ม I-0.22 ยาว 15 ม. รับน้ำหนักปลอดภัย {QA:.0f} kN แรงถอน {QT:.0f} kN [ASSUMED รอผลเจาะสำรวจดิน + ทดสอบเข็ม]; '
                     f"คอนกรีต f'c {FC:.0f} MPa, เหล็ก SD40 fy {FYR:.0f} MPa, SR24; ฐานแผ่บนดินถมบดอัด qa {QA_SOIL:.0f} kPa [ASSUMED]; ACI 318-19 / วสท.",
               piles=pl, types=[], pads=[], pedestals=[], grade_beams=[], slab=None)
    # pile cap types
    for t in P['footing_types']:
        fs = [f for f in P['footings'] if f['mark'] == t['mark']]
        n = t['piles']
        if n == 0: continue
        L, B, D = t['cap']; arm = CAPS[n][3]
        if any(f['kind'] == 'main' for f in fs):
            pm = max(p['pmax'] for p in pl if p['piles'] == n)
            pmin = min(p['pmin'] for p in pl if p['piles'] == n)
            colh = 600; colb = 200
            sec_ = [(f4res['f4_col_Nu_max'] if c['id'] == 'BPP-039' else c['forces']['Pu_max']) for c in P['conn']['connections'] if c['id'] in [f['base'] for f in fs if f['kind'] != 'main']]
            if sec_: pm = max(pm, (max(sec_) / 1.45 + GAMMA_C * L * B * D) / n)     # deck / secondary columns on the same cap type
            if n == 2 and f4res.get('pile_B5'): pm = max(pm, f4res['pile_B5'])           # B/5 cap also carries post CM_C5 (F3-B5)
        else:
            Pu = max(([c['forces']['Pu_max'] for c in P['conn']['connections'] if c['id'] in [f['base'] for f in fs]] or [0]))
            if t['mark'] and n == 1: Pu = max(Pu, f4res['col_service_kN'] * 1.45)
            pm = (Pu / 1.45 + GAMMA_C * L * B * D) / n; pmin = 0.0
            colh = colb = 200
        cd = cap_design(n, L, B, D, arm, pm * 1.5, colb, colh, cant=f4res.get('c5_cant') if (n == 2 and any(f['base'] == 'BPP-002' for f in fs)) else None)
        out['types'].append(dict(mark=t['mark'], piles=n, cap=[L, B, D], count=len(fs), pile_max=round(pm, 1), pile_min=round(pmin, 1),
                                 ur_pile=round(max(pm / QA, -pmin / QT), 3), design=cd))
    # pads on soil (no pile): size by bearing and uplift (pad + 3 m of grade beam >= 1.5 x uplift)
    pads = {}
    for c in P['conn']['connections']:
        if c['type'] != 'BPP': continue
        f = [f for f in P['footings'] if f['base'] == c['id']]
        if not f or f[0]['piles']: continue
        if c['id'] in ('BPP-009', 'BPP-017') and abs(c['at'][1] - P['gy']['1']) < 0.05: continue     # combined footing CF1, below
        Ns = c['forces']['Pu_max'] / 1.45; Tu = -c['forces'].get('Pu_min', 0) / 1.0
        if c['id'] == 'BPP-029': Tu = max(Tu, 12.0)       # bottom of deck brace VB020 (BD_BR CHS139.8) lands on the BD_P post: vertical component of the brace tension ~12 kN (model Pu_min 0)
        for s in (0.6, 0.7, 0.8, 0.9, 1.0, 1.2):
            Dp = 0.4 if s <= 0.7 else 0.5
            W = GAMMA_C * s * s * Dp; q = (Ns + W) / (s * s)
            upl = (W + GAMMA_C * 0.25 * 0.5 * 3.0) / (1.5 * Tu) if Tu > 0 else 9
            if q <= QA_SOIL and upl >= 1.0: break
        key = (s, Dp); pads.setdefault(key, []).append(dict(base=c['id'], note=c['note'], N=round(Ns, 1), q=round(q, 1), ur=round(q / QA_SOIL, 3)))
    # CF1: combined pad under BPP-009 (x -1.40) + BPP-017 (x -2.10) on grid 1, centre x -1.70; B widened so the merged pedestal VB019-PED (y to 68.25) sits fully on it
    cc = [c for c in P['conn']['connections'] if c['id'] in ('BPP-009', 'BPP-017')]
    c9 = [c for c in cc if c['id'] == 'BPP-009'][0]; gu = [c for c in P['conn']['connections'] if c['id'] == 'GU-017'][0]
    # merged pedestal VB019-PED: wind post BPP-009 encasement (plate + 100 mm, to +0.85) and the brace VB019 bottom (GU-017 at (-1.30, 68.05, +1.20)) upstand 0.40 x 0.40 to +1.15
    d9 = [float(v) for v in c9['spec']['plate'].split('PL')[1].split('x')[1:3]]
    px9 = max(400, math.ceil((d9[0] + 200) / 100) * 100) / 1000; py9 = max(400, math.ceil((d9[1] + 200) / 100) * 100) / 1000
    ub = 0.40; gx_, gy_ = gu['at'][0], gu['at'][1]
    X0, X1 = min(c9['at'][0] - px9 / 2, gx_ - ub / 2), max(c9['at'][0] + px9 / 2, gx_ + ub / 2)
    Y0, Y1 = min(c9['at'][1] - py9 / 2, gy_ - ub / 2), max(c9['at'][1] + py9 / 2, gy_ + ub / 2)
    pxm, pym = round(X1 - X0, 2), round(Y1 - Y0, 2)
    L1, D1 = 1.40, 0.70; B1 = round(2 * max(Y1 - P['gy']['1'], P['gy']['1'] - Y0) + 0.20, 2)     # 100 mm of pad beyond the pedestal face, symmetric about grid 1
    W1 = GAMMA_C * L1 * B1 * D1; Wp = GAMMA_C * (pxm * pym * (0.85 + 0.25) + ub * ub * (1.15 - 0.85))
    Ns1 = sum(c['forces']['Pu_max'] for c in cc) / 1.45; Nu1 = sum(c['forces']['Pu_max'] for c in cc)
    Tu1 = max(-c['forces'].get('Pu_min', 0) for c in cc)
    Nb = float(gu['checks'][0][2].split('Nu ')[1].split(' ')[0])
    Tb, Hb = Nb * 4.585 / 7.393, Nb * 5.80 / 7.393
    Tu1 = Tu1 + Tb
    Mp_ = Hb * (gu['at'][2] - 0.85); dp = 400 - 40 - 9 - 8; Asp = 3 * 201; phiMp_ = 0.9 * Asp * FYR * (dp - Asp * FYR / (0.85 * FC * 400) / 2) / 1e6      # upstand at +0.85, 3-DB16 per face
    As_m = 0.01 * pxm * pym * 1e6; nbm = max(4, math.ceil(As_m / 201) // 2 * 2)
    Mb_ = Hb * (gu['at'][2] + 0.25); db_ = pym * 1000 - 40 - 9 - 8; Asb = 4 * 201; phiMb_ = 0.9 * Asb * FYR * (db_ - Asb * FYR / (0.85 * FC * pxm * 1000) / 2) / 1e6   # body at -0.25, 4-DB16 per face (brace force along y)
    phiTb = 0.9 * 8 * 201 * FYR / 1000
    out['brace_ped'] = dict(id='VB019-PED', at=[round((X0 + X1) / 2, 3), round((Y0 + Y1) / 2, 3)], box=[round(X0, 3), round(Y0, 3), round(X1, 3), round(Y1, 3)], size=[pxm, pym], top=0.85,
                            up=dict(at=[gx_, gy_], size=[ub, ub], top=1.15, bars='8-DB16 ปลอก RB9@0.10 ฝังลงตอม่อล่าง 40d', plate='PL12 4-M16'),
                            bars=f'{nbm}-DB16 ปลอก RB9@0.10', bases=['BPP-009', 'VB019'], T=round(Tb, 1), H=round(Hb, 1), Mu=round(Mp_, 1), phiMn=round(phiMp_, 1), Mu_body=round(Mb_, 1), phiMn_body=round(phiMb_, 1),
                            ur=round(max(Mp_ / phiMp_, Mb_ / phiMb_, Tb / phiTb), 3),
                            note=f'แรงค้ำยัน Nu {Nb:.0f} kN (GU-017): ถอน {Tb:.1f} kN แนวราบ {Hb:.1f} kN ที่ +{gu["at"][2]:.2f} / ตอม่อรวม {pxm:.2f} x {pym:.2f} ม. (BPP-009 + VB019) จากหลัง CF1 -0.25 ถึง +0.85 + ตอม่อยื่น {ub:.2f} x {ub:.2f} ที่ ({gx_:.2f}, {gy_:.2f}) ถึง +1.15 แผ่นฐานเสียบ PL12 4-M16 / ส่วนยื่น Mu {Mp_:.1f} / {phiMp_:.1f} kNm / ตอม่อล่าง Mu {Mb_:.1f} / {phiMb_:.1f} kNm / แรงราบเข้า CF1 → GB2 กริด 1')
    q1 = (Ns1 + W1 + Wp) / (L1 * B1); upl1 = (0.9 * (W1 + Wp + GAMMA_C * 0.25 * 0.5 * 3.0)) / Tu1 if Tu1 > 0 else 9
    Mu1 = max(c['forces']['Pu_max'] for c in cc) * 0.35        # worst post load at 0.35 m from the centre, cantilever to the face (conservative)
    As1 = (B1 / 0.15 + 1) * 113.1; d1 = D1 * 1000 - 75 - 12; a_ = As1 * FYR / (0.85 * FC * B1 * 1000); phiM1 = 0.9 * As1 * FYR * (d1 - a_ / 2) / 1e6
    out['cf1'] = dict(mark='CF1', size=[L1, B1, D1], bases=['BPP-009 x -1.40', 'BPP-017 x -2.10'], N_service=round(Ns1, 1), q=round(q1, 1), ur_bearing=round(q1 / QA_SOIL, 3),
                      Tu=round(Tu1, 1), uplift_fs=round(upl1, 2), Mu=round(Mu1, 1), phiMn=round(phiM1, 1), ur=round(max(q1 / QA_SOIL, Mu1 / phiM1, 1 / upl1), 3), bars='DB12@0.15 สองทาง ล่าง', Nu=round(Nu1, 1))
    for k in sorted(pads, key=lambda k: -k[0]):
        lst = pads[k]
        out['pads'].append(dict(size=[k[0], k[0], k[1]], count=len(lst), ur=max(x['ur'] for x in lst), bars=f'DB12@0.15 สองทาง ล่าง', bases=lst))
    # pedestals: concrete encasement around the base plate, 100 mm each side min (ตอม่อ)
    peds = {}
    for f in P['footings']:
        pl_ = f.get('plate') or ''
        try:
            dims = pl_.split('PL')[1].split(' ')[0].split('x'); pLx, pBx = float(dims[1]), float(dims[2])
        except Exception: pLx, pBx = 200.0, 200.0
        a = max(400, math.ceil((pLx + 200) / 100) * 100); b = max(400, math.ceil((pBx + 200) / 100) * 100)
        a, b = ped_req(P, f, a, b)                                 # R19-S1: room for the GB hooks in front of the encased frame column
        z = f.get('z', -0.2)
        if f['base'] in ('BPP-002', 'BPP-009'): continue          # combined pedestals PED-B5 / VB019-PED below
        if f['base'] in PED_C_BASES: continue                   # R14-S2: court corner posts, pedestal PED-C against GB2 A (below)
        box = ped_place(P, f, a, b); a = round((box[2] - box[0]) * 1000)              # R20-A1 / R20-SN1: eccentric where needed
        k = (a, b)
        peds.setdefault(k, []).append(f['base'])
        f['ped'] = [a, b]; f['ped_box'] = box; out.setdefault('ped_boxes', {})[f['base']] = box
        if abs((box[0] + box[2]) / 2 - f['x']) > 1e-3: out.setdefault('ped_ecc', []).append(dict(base=f['base'], grid=f.get('grid'), box=box, size=[a, b], dx=round((box[0] + box[2]) / 2 - f['x'], 3), west_bars='corner_only' if str(f.get('grid', '')).endswith('/A') else 'normal'))   # R21-S1: held west face -> plate cover 60, intermediate bars would hit the plate edge
    for k, v in sorted(peds.items(), key=lambda kv: -kv[0][0] * kv[0][1]):
        As = 0.01 * k[0] * k[1]; nb = max(4, math.ceil(As / 201) // 2 * 2)
        out['pedestals'].append(dict(size=list(k), count=len(v), bars=f'{nb}-DB16 ปลอก RB9@0.15', bases=v,
                                     note='ตอม่อหุ้มแผ่นฐาน 100 มม. ทุกด้าน + หุ้มเสาเหล็กถึงใต้พื้น (กันสนิมในดิน), As 1 %'))
    # PED-B5: one pedestal for the B/5 column (BPP-002, PL x 16.35-17.05) and the F4 post CM_C5 (BPP-C5, PL200 at x 16.22) on the same F3 cap, -0.25 to +0.85
    f2 = [f for f in P['footings'] if f['base'] == 'BPP-002'][0]; d2 = [float(v) for v in f2['plate'].split('PL')[1].split('x')[1:3]]
    capx0 = f2['x'] - CAPS[2][0] / 2
    X0 = max(capx0, math.floor((f4res['c5_cant']['x'] - 0.10 - 0.10) * 20) / 20); X1 = f2['x'] + max(400, math.ceil((d2[0] + 200) / 100) * 100) / 2000
    Yh = max(400, math.ceil((d2[1] + 200) / 100) * 100) / 2000
    a_, b_ = round((X1 - X0) * 1000), round(2 * Yh * 1000); nb = max(4, math.ceil(0.01 * a_ * b_ / 201) // 2 * 2)
    out['ped_b5'] = dict(id='PED-B5', x5=f4res['c5_cant']['x'], cant=[t['design']['cant'] for t in out['types'] if t['design'].get('cant')][0], box=[round(X0, 3), round(f2['y'] - Yh, 3), round(X1, 3), round(f2['y'] + Yh, 3)], size=[a_, b_], top=0.85, bars=f'{nb}-DB16 ปลอก RB9@0.15', bases=['BPP-002', 'BPP-C5'],
                         note=f'ตอม่อรวมเสา B/5 (BPP-002) + เสา CM_C5 (BPP-C5) บนฐาน F3 เดียวกัน x {X0:.2f}-{X1:.2f} ผิวตะวันตกตรงขอบฐาน F3 / แผ่นฐานทั้งสอง -0.20 หุ้มถึง +0.85')
    for b5_ in ('BPP-002', 'BPP-C5'): out['ped_boxes'][b5_] = out['ped_b5']['box']
    f2['ped_box'] = out['ped_b5']['box']
    out['pedestals'].append(dict(id='PED-B5', size=[a_, b_], count=1, bars=f'{nb}-DB16 ปลอก RB9@0.15', bases=['BPP-002', 'BPP-C5'], note=out['ped_b5']['note']))
    # R14-S2 PED-C: court corner posts BPP-043 (-4.56, 90.30) / BPP-045 (-4.56, 95.60) PL225 on pads (P3 0.60x0.60x0.40, R15-S3). A centred 500 x 500 pedestal would overlap
    # GB2 A (x -4.965..-4.715) by 95 mm inside the torsion zone (its DB16 verticals / RB9 ties clash with the GB2 A east-face ties + side bars).
    # Fix: pedestal set with its WEST face ON the GB2 A east face (x -4.715) and cast with the beam; the two cages stay separate (pedestal ties
    # x >= -4.675, GB2 A ties x <= -4.755: 80 mm gap). Plate stays centred on its pedestal axis (plate west edge cover 42 >= 40); west-face
    # verticals only at the two corners (outside the plate y range), interface U-bars DB10 @ 0.20 hooked round the GB2 A east-face side bars.
    gA = P['gx']['A']; xe_A = gA + 0.125; pcs = []
    for b_ in PED_C_BASES:
        f_ = [f for f in P['footings'] if f['base'] == b_][0]; dims = f_['plate'].split('PL')[1].split(' ')[0].split('x'); pl_ = float(dims[1]) / 1000
        x1_ = round(max(math.ceil((f_['x'] + pl_ / 2 + 0.10) * 200 - 1e-9) / 200, xe_A + 0.40), 3)      # plate + 100 east, 400 min (as the other pedestals)
        a_c = round((x1_ - xe_A) * 1000); b_c = max(400, math.ceil((float(dims[2]) + 200) / 100) * 100)
        cov_pl = round((f_['x'] - pl_ / 2 - xe_A) * 1000, 1); f_['ped'] = [a_c, b_c]
        pcs.append(dict(base=b_, at=[f_['x'], f_['y']], box=[round(xe_A, 3), round(f_['y'] - b_c / 2000, 3), x1_, round(f_['y'] + b_c / 2000, 3)], plate=f_['plate'],
                        cov_plate=cov_pl, pad=list(f_['cap']), yplate=[round(f_['y'] - float(dims[2]) / 2000, 4), round(f_['y'] + float(dims[2]) / 2000, 4)]))
    a_c, b_c = pcs[0]['box'][2] - pcs[0]['box'][0], pcs[0]['box'][3] - pcs[0]['box'][1]
    nbc = max(4, math.ceil(0.01 * a_c * b_c * 1e6 / 201) // 2 * 2)
    yv = round(pcs[0]['box'][1] + 0.040 + 0.009 + 0.008 - pcs[0]['at'][1], 3)                     # corner bar offset from the post axis
    assert abs(yv) > (pcs[0]['yplate'][1] - pcs[0]['at'][1]) + 0.008 + 0.025, 'PED-C west corner bars must clear the plate'
    assert pcs[0]['cov_plate'] >= 40.0, ('PED-C plate cover', pcs[0]['cov_plate'])
    # R15-S3: pad mark of the PED-C posts read from the pad schedule (S-102 numbers pads P1.. by size, largest first), not hard-coded
    pmk = [f'P{i + 1}' for i, pd in enumerate(sorted(out['pads'], key=lambda p: -p['size'][0])) if abs(pd['size'][0] - pcs[0]['pad'][0]) < 1e-6 and abs(pd['size'][2] - pcs[0]['pad'][2]) < 1e-6][0]
    out['ped_c'] = dict(id='PED-C', pad_mark=pmk, size=[round(a_c * 1000), round(b_c * 1000)], count=len(pcs), bars=f'{nbc}-DB16 ปลอก RB9@0.15', posts=pcs, top=0.85, x0=round(xe_A, 3),
                        gap=round(((xe_A + 0.040) - (gA + 0.125 - 0.040)) * 1000), ubar='U DB10@0.20 ช่วง +0.05..+0.85 คล้องเหล็กข้าง GB2 A ด้านตะวันออก ฝากตอม่อ 0.30',
                        layout=dict(corner=4, west=0, north=(nbc - 4) // 3, south=(nbc - 4) // 3, east=(nbc - 4) - 2 * ((nbc - 4) // 3)), note=(f"ตอม่อ PED-C {round(a_c * 1000)} x {round(b_c * 1000)} ผิวตะวันตกชิดผิวตะวันออก GB2 A x {xe_A:.3f} เทพร้อมคาน "
                        f"(กรงเหล็กแยก ห่าง {round(((xe_A + 0.040) - (gA + 0.125 - 0.040)) * 1000)} มม.) / แผ่นฐานหุ้ม {pcs[0]['cov_plate']:.0f} มม. ด้านตะวันตก / เหล็กยืนด้านตะวันตกเฉพาะมุม (นอกแนวแผ่น) / พุกฝังในฐาน {pmk} {pcs[0]['pad'][0]:.2f}x{pcs[0]['pad'][1]:.2f}x{pcs[0]['pad'][2]:.2f}"))
    for pc_ in pcs:
        out['ped_boxes'][pc_['base']] = pc_['box']; [f_ for f_ in P['footings'] if f_['base'] == pc_['base']][0]['ped_box'] = pc_['box']
    out['pedestals'].append(dict(id='PED-C', size=out['ped_c']['size'], count=len(pcs), bars=out['ped_c']['bars'], bases=list(PED_C_BASES), note=out['ped_c']['note']))
    bpd = out['brace_ped']
    out['ped_boxes']['BPP-009'] = bpd['box']; [f_ for f_ in P['footings'] if f_['base'] == 'BPP-009'][0]['ped_box'] = bpd['box']
    # R20-A1 / R20-SN1: no pedestal in a ramp / stair / landing box, none past the rear U-drain clearance line
    for b_, bx_ in out['ped_boxes'].items():
        for nid, nb in ped_nogo(P): assert not _ovl(bx_, nb), ('R20-A1 pedestal in', nid, b_, bx_)
        assert bx_[2] <= PED_XMAX + 1e-9, ('R20-SN1 pedestal past the U-drain line', b_, bx_)
    out['pedestals'].append(dict(id='VB019-PED', size=[round(bpd['size'][0] * 1000), round(bpd['size'][1] * 1000)], count=1, bars=bpd['bars'], bases=['BPP-009', 'VB019'], note=bpd['note'], up=bpd['up']))
    # grade beams: GB1 0.25x0.50 ties / slab edge (span 6.9 on caps), GB2 perimeter retaining the fill 0.80 m
    for gid, b_, h_, span, wD, wL, lat in (('GB1', 0.25, 0.50, 6.9, 3.6 + 0.5 * 4.6, 0.5 * 5.0, 0.0), ('GB2', 0.25, 0.80, 6.9, 1.5 + 0.5 * 4.6, 0.5 * 5.0, 0.33 * 18 * 0.8 ** 2 / 2)):
        sw = GAMMA_C * b_ * h_
        wu = 1.2 * (wD + sw) + 1.6 * wL; Mu = wu * span ** 2 / 10; Vu = wu * span / 2
        Me = 0.5 * f4res['f4_col_Nu_max'] * 0.075 if gid == 'GB1' else 0.0      # F4 single pile: 75 mm pile tolerance moment, half to each of the 2 ties
        Mu += Me
        d = h_ * 1000 - 40 - 9 - 8
        for nb, db, Ab in ((2, 12, 113), (2, 16, 201), (3, 16, 201), (4, 16, 201)):
            As = nb * Ab; a = As * FYR / (0.85 * FC * b_ * 1000); phiMn = 0.9 * As * FYR * (d - a / 2) / 1e6
            Asmin = max(1.4 / FYR, 0.25 * math.sqrt(FC) / FYR) * b_ * 1000 * d
            if Mu / phiMn <= 0.95 and (As >= Asmin or Mu / phiMn <= 0.75): break
        phiVc = 0.75 * 0.17 * math.sqrt(FC) * b_ * 1000 * d / 1000
        Mlat = 1.6 * lat * span ** 2 / 10
        Pmax = max(c['forces'].get('Pu_max', 0) for c in P['conn']['connections'] if c['type'] == 'BPF')
        Tu = 0.10 * Pmax; phiTn = 0.9 * 2 * nb * Ab * FYR / 1000      # tie between footings: 10 % of the largest column load, all bars
        out['grade_beams'].append(dict(id=gid, b=b_, h=h_, span=span, top=0.85, bars=f'{nb}-DB{db} บน + {nb}-DB{db} ล่าง' + (' + 2-DB12 กลาง' if h_ > 0.6 else ''), stirrups='RB9@0.20',
                                       Mu=round(Mu, 1), phiMn=round(phiMn, 1), Vu=round(Vu, 1), phiVc=round(phiVc, 1),
                                       ur=round(max(Mu / phiMn, Vu / phiVc, Tu / phiTn), 3), Mlat=round(Mlat, 2), Tu=round(Tu, 1), phiTn=round(phiTn, 1), Me=round(Me, 1),
                                       use=f'คานยึดรั้งฐาน แนวโครง / แนวกระจก: ช่วงระหว่างฐาน ≤ 6.9 ม. ตรวจดัด / แนวกริด 2-7 ยาว 21.7 ม. วางบนดินถมบดอัด 95% ตลอดแนว ไม่มีช่วงลอย ตรวจแรงดึงอัด 10% แรงเสา {Tu:.0f} / {phiTn:.0f} kN / รวมโมเมนต์ยึดฐาน F4 เข็มเดี่ยว {Me:.1f} kNm ที่ปลาย: Mu {Mu:.1f} / กำลังออกแบบ {phiMn:.1f} / คานยึดฐาน F4 เพิ่ม ยาวรวม {GB1_F4_LEN:.1f} ม. (S-101)' if gid == 'GB1' else 'คานขอบพื้นยก (กันดินถม 0.80 ม.) แนว A, B, grid 1, grid 8 และขอบทางเดินหน้า x -4.00'))
    # R19-S1: hooks of the GB bars in front of the encased frame columns (all A / B pedestals), checked and carried into the GB1 / GB2 schedule UR
    out['ped_hooks'] = ped_hooks(P, out)
    out['ped_tails'] = ped_tails(P, out)                                                  # R20-S1
    # R20-S2: headed bars (4/A 4/B GB1 outer DB16): product spec + fallback plate head welded to the bar end (weld checked for As fy)
    hd_ = [r for r in out['ped_hooks'] if r['anch'] == 'head']
    if hd_:
        Ab16 = 201.1; Fw = 0.6 * 482.0; s_w = 8.0; Lw = math.pi * 16; phiRw = 2 * 0.75 * Fw * 0.707 * s_w * Lw / 1000      # plate drilled Ø18, bar through, fillet 8 both faces
        Abrg = 50 * 50 - math.pi * 9 ** 2
        out['headed'] = dict(peds=sorted({r['ped'] for r in hd_}), bar='DB16', avail=min(r['avail'] for r in hd_), ldt=max(r['ldh'] for r in hd_), Abrg_req=round(4 * Ab16),
                             head_d=math.ceil(math.sqrt(5 * Ab16 * 4 / math.pi)), cover=2 * 16, spec='ASTM A970 หรือเทียบเท่า', fallback='PL50x50x12 เจาะรู Ø 18 สอดปลายเหล็ก เชื่อม fillet 8 รอบสองหน้า',
                             Abrg_pl=round(Abrg), T=round(Ab16 * FYR / 1000, 1), phiRw=round(phiRw, 1), ur_weld=round(Ab16 * FYR / 1000 / phiRw, 3))
        assert out['headed']['Abrg_pl'] >= out['headed']['Abrg_req'] and out['headed']['ur_weld'] <= 1.0 and out['headed']['avail'] >= out['headed']['ldt']
    assert {r['ped'] for r in out['ped_hooks']} >= {f['grid'] for f in P['footings'] if frame_col(P, f)}, 'R19-S1: a frame pedestal without hook rows'
    out['anchors'] = anchors_r23(P, out)                                                 # R23-S1..S3
    g1 = [g for g in out['grade_beams'] if g['id'] == 'GB1'][0]; wu1 = (g1['Mu'] - g1['Me']) * 10 / g1['span'] ** 2
    d1 = 500 - 40 - 9 - 8; As2 = 2 * 201.0; a2 = As2 * FYR / (0.85 * FC * 250); phiM2 = 0.9 * As2 * FYR * (d1 - a2 / 2) / 1e6
    Mend = wu1 * g1['span'] ** 2 / 16                                     # ACI 6.5.2: interior face of exterior support built integrally (column) wu ln^2 / 16, ln <= span
    out['gb1_end'] = dict(Mu=round(Mend, 1), phiMn=round(phiM2, 1), ur=round(Mend / phiM2, 3), As='2-DB16 ริม งอฉาก (กลางตรงไม่นับ)', Tu=g1['Tu'], phiTn=round(0.9 * 4 * 201 * FYR / 1000, 1),
                          note=f"ปลาย GB1 ที่ตอม่อเสาโครง: เหล็กกลางชนเหล็กเสา ไม่งอ ไม่นับ / Mu wl²/16 {Mend:.1f} ≤ φMn 2-DB16 {phiM2:.1f} kNm / ดึง {g1['Tu']:.0f} ≤ {0.9 * 4 * 201 * FYR / 1000:.0f} kN")
    for g_ in out['grade_beams']:
        if g_['id'] not in ('GB1', 'GB2'): continue
        hr = [r for r in out['ped_hooks'] if r['beam'].startswith(g_['id'])]
        g_['ur_hook'] = round(max(r['ur'] for r in hr), 3); g_['ur'] = round(max(g_['ur'], g_['ur_hook'], out['gb1_end']['ur'] if g_['id'] == 'GB1' else 0.0), 3)
        assert g_['ur_hook'] <= 1.0, ('R19-S1 hook ldh > available', max(hr, key=lambda r: r['ur']))
    # deck post caps (2 piles in x, weak axis y): base shear x pedestal height + 75 mm pile tolerance, taken fully by the 6.3 m y tie (the 0.60 m stub to GB1 grid 2 ignored)
    dk = [c for c in P['conn']['connections'] if c['id'] in ('BPP-026', 'BPP-027', 'BPP-028')]
    Nk = max(c['forces']['Pu_max'] for c in dk); Vk = max(c['forces']['Vu'] for c in dk); hp_ = 1.19
    gb = out['grade_beams'][0]; Mk = Vk * hp_ + Nk * 0.075 + 1.2 * GAMMA_C * 0.25 * 0.5 * 6.3 ** 2 / 8
    out['grade_beams'].append(dict(id='GB1-DK', b=0.25, h=0.50, span=6.3, top=0.85, bars=gb['bars'], stirrups=gb['stirrups'], Mu=round(Mk, 1), phiMn=gb['phiMn'], Vu=round(Mk / 6.3 + Vk, 1), phiVc=gb['phiVc'],
                                   ur=round(Mk / gb['phiMn'], 3), Me=round(Vk * hp_ + Nk * 0.075, 1),
                                   use=f'คานยึดฐาน F3 เสาลาน BPP-026/027/028 (y 74.05) ทิศ y: x 0.05 6.08 12.10 จาก GB2 กริด 1 ถึง GB1 กริด 2 ยาวรวม {GB1_DK_LEN:.1f} ม. / Mu = Vu {Vk:.0f} x ตอม่อ {hp_} + Nu {Nk:.0f} x 0.075 + น้ำหนักคาน = {Mk:.1f} kNm (หน้าตัดเดียวกับ GB1)'))
    # R12-A1 / R13-S1 court tree pit: GB2 x -4.00 broken round the pit, each end framed by a trimmer TB-C (0.25 x 0.80, top +0.85) cantilevering
    # east from GB2 grid A. Fill support ignored under TB-C and the GB2 x -4.00 end segments (pit excavation): end segment simply supported
    # GB1 grid 4 / 5 stub -> TB-C tip; TB-C fixed-end moment Mt = EQUILIBRIUM torsion in GB2 grid A (ACI 318-19 22.7.3.1, no redistribution).
    # R13-S1: both TB-C turn GB2 A in the same sense and GB2 A is torsionally restrained only by the caps A/4 (F2) and A/5 (F3), so each end
    # segment cap face -> TB-C carries the FULL Tu = Mt (the old Mt / 2 split was wrong; middle segment between the TB-C carries ~0).
    # Option compared: support the GB2 x -4.00 ends directly (2 extra piles / pads at the pit edge, 0.17 m off the pit, inside the root zone,
    # or a 3.30 m cantilever of GB2 x -4.00 off the GB1 stub: Mu ~ wL2/2 = 78 kNm needs extra top bars into the 6.9 m back span + torsion in
    # the GB1 stubs) -> rejected; the torsion design below adds only closed ties DB10@0.15 + 4-DB12 side bars between the cap faces A/4 - A/5.
    CT = court_trimmers(P); g2 = [g for g in out['grade_beams'] if g['id'] == 'GB2'][0]; gy_ = P['gy']
    wD2, wL2 = 1.5 + 0.5 * 4.6, 0.5 * 5.0; sw2 = GAMMA_C * 0.25 * 0.80; wu2 = 1.2 * (wD2 + sw2) + 1.6 * wL2
    Ls = max(CT['y'][0] - gy_['4'], gy_['5'] - CT['y'][1]); Ms = wu2 * Ls ** 2 / 8; Rs = wu2 * Ls / 2
    Lc = CT['x'] - P['gx']['A']; Mt = Rs * Lc + 1.2 * sw2 * Lc ** 2 / 2; Vt = Rs + 1.2 * sw2 * Lc
    # TB-C: top bars hooked 90 deg (standard hook, tail down) inside the GB2 A closed ties AND inside the far-face GB2 A side bars (ACI 318-19 25.4.3.1).
    # R14-S3: available = 250 - far cover 40 - tie DB10 - far side bar DB12 = 188 < ldh DB12 191 -> top bars 2-DB10 (ldh 150); checks phiMn >= Mt
    # and As >= 4/3 As,req (ACI 9.6.1.3, As,min waived). Bottom 2-DB12 = compression / nominal (hogging cantilever), not relied on for anchorage.
    dbT = 10; AbT = 78.5
    dTB = 800 - 40 - 10 - 16 - dbT / 2; AsT = 2 * AbT; aT = AsT * FYR / (0.85 * FC * 250); phiMT = 0.9 * AsT * FYR * (dTB - aT / 2) / 1e6
    AsTr = Mt * 1e6 / (0.9 * FYR * 0.9 * dTB); phiVcT = 0.75 * 0.17 * math.sqrt(FC) * 250 * dTB / 1000
    psic = FC / 105 + 0.6                                                                       # psi_e 1.0, psi_r 1.6 (no ties along ldh), psi_o 1.0 (cover normal to hook plane >= 6db: GB2 A runs on in y)
    ldh_ = lambda db: max(FYR * 1.0 * 1.6 * 1.0 * psic / (23 * math.sqrt(FC)) * db ** 1.5, 8 * db, 150.0)
    ldh = ldh_(dbT); ldh12 = ldh_(12); ldh16 = FYR * 1.6 * psic / (23 * math.sqrt(FC)) * 16 ** 1.5
    l_av = 250 - 40 - 10 - 12                                                                   # GB2 A width - far cover - tie DB10 - far-face side bar DB12 (tail inside the side bars)
    # R14-S1: GB2 A (soffit +0.05) sits ABOVE the caps (top -0.25): its torque goes into the PEDESTALS A/4 (BPF-007) / A/5 (BPP-001), so the
    # torsion zone runs pedestal face to pedestal face (ACI 9.5.4.3: ties bt + d past the TB-C -> whole bay), the closed ties DB10@0.15 continue
    # THROUGH both pedestals (pedestal far face - 50) and the added 4-DB12 run >= ld past each pedestal face (straight, through the pedestal).
    fA = {g: [f for f in P['footings'] if f.get('grid') == f'{g}/A'][0] for g in ('4', '5')}
    capB = {g: [t['cap'] for t in out['types'] if t['piles'] == fA[g]['piles']][0] for g in ('4', '5')}
    pdA = {g: fA[g]['ped'] for g in ('4', '5')}                                                 # [x, y] mm from the plate (BPF-007 800 x 500 / BPP-001 900 x 500)
    yf4, yf5 = gy_['4'] + pdA['4'][1] / 2000, gy_['5'] - pdA['5'][1] / 2000; Lz = yf5 - yf4
    yt4, yt5 = gy_['4'] - pdA['4'][1] / 2000 + 0.05, gy_['5'] + pdA['5'][1] / 2000 - 0.05            # tie zone into the pedestals
    psit = 1.3                                                                                  # upper side bars: > 300 mm of fresh concrete below
    ld12 = math.ceil(FYR * psit * 1.0 * 1.0 / (2.1 * 1.0 * math.sqrt(FC)) * 12 / 10) * 10           # ACI 25.4.2.3 (DB19 and smaller, spacing / cover / ties ok)
    Tu = Mt; tdb, tA, sT, fyt = 10, 78.5, 150.0, FYR                                              # closed ties DB10 SD40, 135 deg hooks
    bw_, h_, cv = 250.0, 800.0, 40.0
    x1_, y1_ = bw_ - 2 * (cv + tdb / 2), h_ - 2 * (cv + tdb / 2); Aoh = x1_ * y1_; ph = 2 * (x1_ + y1_); Ao = 0.85 * Aoh; Acp = bw_ * h_; pcp = 2 * (bw_ + h_)
    phiTth = 0.75 * 0.083 * math.sqrt(FC) * Acp ** 2 / pcp / 1e6
    phiTn = 0.75 * 2 * Ao * tA * fyt / sT / 1e6                                                  # theta 45 deg
    Ats = Tu * 1e6 / (0.75 * 2 * Ao * fyt)                                                      # required At/s mm2/mm per leg
    dA = h_ - cv - tdb - 8; phiVcA = 0.75 * 0.17 * math.sqrt(FC) * bw_ * dA / 1000
    VuA = Vt + wu2 * max(CT['y'][0] - yf4, yf5 - CT['y'][1])                                    # GB2 A taken suspended cap face -> TB-C for the shear + torsion stress check
    Avs = max(0.0, (VuA - phiVcA) * 1e3 / (0.75 * fyt * dA))
    trq = max(Ats + Avs / 2, max(0.062 * math.sqrt(FC), 0.35) * bw_ / fyt / 2)                   # per leg, incl. ACI 9.6.4.2 minimum (Av + 2At)/s
    vcomb = math.sqrt((VuA * 1e3 / (bw_ * dA)) ** 2 + (Tu * 1e6 * ph / (1.7 * Aoh ** 2)) ** 2); vlim = 0.75 * (0.17 + 0.66) * math.sqrt(FC)
    Al = Ats * ph * fyt / FYR; Almin = max(0.0, 0.42 * math.sqrt(FC) * Acp / FYR - max(Ats, 0.175 * bw_ / fyt) * ph * fyt / FYR); Alr = max(Al, Almin)
    Al_side = Alr * 2 * y1_ / ph; Al_tb = Alr * x1_ / ph                                       # sides together / each of top, bottom
    Alp_side = 6 * 113.1                                                                        # 2-DB12 mid (GB2) + 4-DB12 added: 3 per face @ y1/4 = {y1_ / 4:.0f} <= 300
    AsF = g2['Mu'] / g2['phiMn'] * 402.0                                                        # GB2 flexural steel demand per layer (2-DB16 = 402)
    # caps: torque about y -> pile couple along x (piles at +-arm). Service torque D+L ~ Tu (wD+wL)/wu, uplift combo 0.6 x D part
    TsDL = Tu * (wD2 + sw2 + wL2) / wu2; TsD = Tu * (wD2 + sw2) / wu2
    pc = []
    for g in ('4', '5'):
        n_ = fA[g]['piles']; Lcap = capB[g][0]; arm_ = Lcap / 2 - 0.35; nrow = 2 if n_ >= 4 else 1
        kx = arm_ / (nrow * (2 * arm_ ** 2)) if n_ >= 2 else 0.0                                # dP = T x arm / sum(x2), sum(x2) = rows x 2 arm2
        pr = [p for p in out['piles'] if p['side'] == 'A' and abs(p['y'] - gy_[g]) < 0.05][0]
        pmx = pr['pmax'] + TsDL * kx; pmn = pr['pmin'] - 0.6 * TsD * kx
        ty = [t for t in out['types'] if t['piles'] == n_][0]; mm = [c for c in ty['design']['checks'] if c[0].startswith('ดัด')][0]
        import re as _re
        Mu0, phiM0 = (float(v) for v in _re.search(r'Mu ([\d.]+) / φMn ([\d.]+)', mm[2]).groups())
        pc.append(dict(grid=f'A/{g}', mark=ty['mark'], piles=n_, dP=round(TsDL * kx, 1), pmax=round(pmx, 1), pmin=round(pmn, 1), ur_pile=round(max(pmx / QA, -pmn / QT), 3),
                       Mu=round(Mu0 + Tu / 2, 1), phiMn=phiM0, ur_cap=round((Mu0 + Tu / 2) / phiM0, 3)))
        ty['pile_max'] = round(max(ty['pile_max'], pmx), 1); ty['pile_min'] = round(min(ty['pile_min'], pmn), 1)          # schedule S-102 carries the torque case
        ty['ur_pile'] = round(max(ty['ur_pile'], pmx / QA, -pmn / QT), 3)
    qA = (wD2 + sw2 + wL2 + Vt / 1.45 / (0.25 + 2 * 0.80)) / 0.25                              # GB2 A bearing under a TB-C (spread 2h each side), on grade like all GB2
    # R14-S1 torque transfer into the pedestals: GB2 A torque Tu (about y) enters each pedestal over the beam depth as a moment about y -> pedestal
    # bending in x down to the cap top (lever arm ignored, moment constant), verticals on the two x faces (pedestal schedule bars, 1 % As).
    pt = []
    for g in ('4', '5'):
        a_p, b_p = pdA[g]; nb_p = max(4, math.ceil(0.01 * a_p * b_p / 201) // 2 * 2)
        nf = max(2, round(nb_p * b_p / (2 * (a_p + b_p))) + 1)                                   # bars on one x face (incl. corners)
        dp_ = a_p - 40 - 9 - 8; Asf = nf * 201; ap_ = Asf * FYR / (0.85 * FC * b_p); phiMp = 0.9 * Asf * FYR * (dp_ - ap_ / 2) / 1e6
        Mup = Tu + (VuA * 0.0)                                                                  # pedestal Mu about y from the beam torque
        pt.append(dict(grid=f'A/{g}', base=fA[g]['base'], size=[a_p, b_p], face=round(yf4 if g == '4' else yf5, 2), n_face=nf, Mu=round(Mup, 1), phiMn=round(phiMp, 1), ur=round(Mup / phiMp, 3)))
    ch_tb = [('GB2 x -4.00 end segment flexure', Ms / g2['phiMn']), ('TB-C cantilever flexure 2-DB10 top', Mt / phiMT), ('TB-C As 2-DB10 >= 4/3 As,req', 4 / 3 * AsTr / AsT), ('TB-C shear', Vt / phiVcT),
             ('TB-C top bar DB10 hook ldh / available inside the GB2 A side bars', ldh / l_av),
             ('GB2 grid A torsion Tu / phiTn (DB10@0.15 closed)', Tu / phiTn), ('GB2 grid A ties (At/s + Av/2s) / provided', trq / (tA / sT)),
             ('GB2 grid A shear + torsion stress', vcomb / vlim), ('GB2 grid A Al sides / 6-DB12', Al_side / Alp_side), ('GB2 grid A top/bottom As flex + Al / 2-DB16', (AsF + Al_tb) / 402.0),
             ('GB2 grid A bearing under TB-C', qA / QA_SOIL)] + [(f"{c['grid']} pedestal {c['size'][0]}x{c['size'][1]} torque transfer Mu / phiMn", c['ur']) for c in pt] + [(f"{c['grid']} {c['mark']} piles + torque", c['ur_pile']) for c in pc] + [(f"{c['grid']} {c['mark']} cap flexure + Tu/2", c['ur_cap']) for c in pc]
    # R15-S1: the steel columns pass THROUGH the pedestals A/4 (C007 H400x200, web along x at y 88.45) and A/5 (C009 BH600x200, y 97.45): the web spans
    # the whole GB2 A width (x -4.98..-4.58 / -4.98..-4.38 vs beam -4.965..-4.715), so NO GB2 A longitudinal bar can run straight through or pass
    # beside the web. Every GB2 A bar (2-DB16 top / bottom, 2-DB12 mid, 4-DB12 torsion) ends in a standard 90 deg hook (tail vertical) inside the
    # pedestal between its inner face and the web (25 mm clear to the web); bars of the outer bays hook into the other half the same way.
    # ACI 318-19 25.4.3: psi_e 1.0, psi_o 1.0 (side cover to the pedestal x faces >= 6db), psi_c fc/105+0.6; psi_r 1.6 kept for DB12 (conservative),
    # psi_r 1.0 for DB16 (hooked bars c/c 150 >= 6db = 96, Table 25.4.3.2). Al (torsion) developed by the hook at the pedestal face.
    def _col(g):
        m_ = [m for m in P['members'] if m['grp'].endswith('COL') and abs(m['p0'][1] - gy_[g]) < 0.02 and abs(m['p0'][0] - P['gx']['A']) < 0.30 and m['p0'][2] < 0.0][0]
        d_, b_, tw_, tf_ = (float(v) for v in re.findall(r'[\d.]+', m_['sec'])[:4])
        return dict(id=m_['id'], sec=m_['sec'], x=m_['p0'][0], y=gy_[g], tw=tw_, web=[round(m_['p0'][0] - d_ / 2000, 3), round(m_['p0'][0] + d_ / 2000, 3)])
    import re
    ldh16r = FYR * 1.0 * psic / (23 * math.sqrt(FC)) * 16 ** 1.5                                 # psi_r 1.0 (s >= 6db)
    hk = []
    for g, yf_, sgn in (('4', yf4, +1), ('5', yf5, -1)):
        c_ = _col(g); yw = c_['y'] + sgn * (c_['tw'] / 2000 + 0.025)                            # hook outer face limit, 25 clear to the web
        avh = abs(yf_ - yw) * 1000
        assert c_['web'][0] <= P['gx']['A'] - 0.125 + 0.01 and c_['web'][1] >= P['gx']['A'] + 0.125 - 0.01, ('web spans GB2 A', c_)
        hk.append(dict(grid=f'A/{g}', col=c_['id'], sec=c_['sec'], web_x=c_['web'], web_y=c_['y'], tw=c_['tw'], face=round(yf_, 3), y_hook=round(yw, 3), avail=round(avh),
                       ur12=round(ldh12 / avh, 3), ur16=round(ldh16r / avh, 3)))
    avh_min = min(h_['avail'] for h_ in hk)
    ch_tb += [(f"{h_['grid']} DB12 hook ldh {ldh12:.0f} / {h_['avail']} inner face -> web ({h_['col']} {h_['sec']})", h_['ur12']) for h_ in hk]
    ch_tb += [(f"{h_['grid']} DB16 top/bottom hook ldh {ldh16r:.0f} (psi_r 1.0) / {h_['avail']}", h_['ur16']) for h_ in hk]
    Al_y = [hk[0]['y_hook'], hk[1]['y_hook']]; Al_L = round(Al_y[1] - Al_y[0] + 2 * 12 * 12 / 1000, 2)
    nties = math.floor((yt5 - yt4) / (sT / 1000) + 1e-9) + 1; Ltie = (2 * (x1_ + y1_) + 2 * 12 * tdb) / 1000      # 135 deg hooks 6db >= 75 -> 2 x 12db allowance
    out['court_tb'] = dict(y=CT['y'], x=CT['x'], xA=P['gx']['A'], clr=CT['clr'], clr_A=CT['clr_A'], tree=CT['c'], d=2 * CT['r'], Ls=round(Ls, 2), Rs=round(Rs, 1), Lc=round(Lc, 2),
                           Mt=round(Mt, 1), Vt=round(Vt, 1), Tu=round(Tu, 1), phiTn=round(phiTn, 1), phiTth=round(phiTth, 1), ur_T=round(Tu / phiTn, 3),
                           ties=f'DB10@{sT / 1000:.2f} งอ 135°', tie_n=nties, tie_L=round(Ltie, 2), zone=[round(yf4, 2), round(yf5, 2)], Lz=round(Lz, 2),
                           tie_zone=[round(yt4, 2), round(yt5, 2)], zone_from='ผิวตอม่อ A/4 (BPF-007) ถึง ผิวตอม่อ A/5 (BPP-001)', peds=pt, ld12=ld12,
                           Al=round(Alr), Al_bars='4-DB12 เพิ่ม (รวม 2-DB12 กลางเดิม = 3 เส้นต่อข้าง)', Al_L=Al_L, Al_y=[round(v, 2) for v in Al_y], hooks=hk, ldh16r=round(ldh16r), hook_txt=(f"เหล็กยืน GB2 A ทุกเส้น (2-DB16 บน/ล่าง 2-DB12 กลาง 4-DB12 รับบิด) ผ่านเอวเสาไม่ได้ (เอว {hk[0]['sec']} / {hk[1]['sec']} กว้างเต็มคาน): "
                           f"หยุดงอฉาก 90° หางตั้ง ในตอม่อ ระหว่างผิวตอม่อถึงห่างเอวเสา 25 มม. (มีระยะ {avh_min} มม. ≥ ldh DB12 {ldh12:.0f} / DB16 {ldh16r:.0f}) เหล็กช่วงนอกงอเข้าอีกครึ่งตอม่อแบบเดียวกัน"),
                           ldh=round(ldh), ldh12=round(ldh12), ldh16=round(ldh16), l_av=round(l_av), tb_top='2-DB10', tb_db=dbT, AsTr=round(AsTr), AsT=round(AsT),
                           phiMT=round(phiMT, 1), Ats=round(Ats, 3), VuA=round(VuA, 1), caps=pc, qA=round(qA, 1), tb_bars='2-DB10 บน + 2-DB12 ล่าง + 2-DB12 กลาง',
                           checks=[[k, round(u, 3)] for k, u in ch_tb])
    out['grade_beams'].append(dict(id='TB-C', b=0.25, h=0.80, span=round(Lc, 2), top=0.85, bars=out['court_tb']['tb_bars'], stirrups='RB9@0.15',
                                   Mu=round(Mt, 1), phiMn=round(phiMT, 1), Vu=round(Vt, 1), phiVc=round(phiVcT, 1), ur=round(max(u for _, u in ch_tb), 3),
                                   use=f"รับปลาย GB2 x {CT['x']:.2f} หลุมต้นไม้ y {CT['y'][0]:.2f} / {CT['y'][1]:.2f} ยื่น {Lc:.2f} ม. บิด GB2 A {Tu:.1f}/{phiTn:.1f} kNm (S-102 รูป 2)"))
    # slab on grade 150 with DB12@0.20 at mid depth: shrinkage + 5 kPa on compacted fill (k 30 MPa/m) - check As >= 0.0018 bh and point load 12 kN (auto-belay base)
    As = 565; Asmin = 0.0018 * 1000 * 150
    t = 150; P_ = 1.6 * 12.0; Rad = 0.10
    phiVc = 0.75 * 0.33 * math.sqrt(FC) * (2 * math.pi * (Rad * 1000 + t / 2)) * (t / 2) / 1000
    out['slab'] = dict(t=0.15, mesh='DB12@0.20 กลางความหนา', As=As, Asmin=round(Asmin), ur=round(max(Asmin / As, P_ / phiVc), 3),
                       note='พื้นวางบนดินถมบดอัด รับ 5 kPa + จุดยึด auto-belay 12 kN; เหล็กเสริมกันแตกร้าว ≥ 0.0018bh', checks=[['As min', round(Asmin / As, 3)], ['punching จุดโหลด 12 kN', round(P_ / phiVc, 3)]])
    # R14-A(S2): front walkway slab S2 = slab on compacted fill 0.15, soffit +0.85 (= GB2 x -4.00 / GB1 x -1.97 tops), top +1.00 (A-601 / A-602),
    # extent = yaml site.walkway box less the court (S3). Fill-supported; checked also spanning GB2 x -4.00 -> GB1 x -1.97 if the fill settles.
    wk = P['site']['walkway']['box']; cb = P['site']['court']['box']
    t2 = 0.15; sp2 = round(wk[2] - wk[0], 2); wu2 = 1.2 * (GAMMA_C * t2 + 1.0) + 1.6 * 4.0; Mu2 = wu2 * sp2 ** 2 / 8; d2 = t2 * 1000 / 2
    As2 = 1000 / 200 * 78.5; a2_ = As2 * FYR / (0.85 * FC * 1000); phiM2 = 0.9 * As2 * FYR * (d2 - a2_ / 2) / 1e6; Amin2 = 0.0018 * 1000 * t2 * 1000
    ext2 = [[wk[0], wk[1], wk[2], cb[1]], [wk[0], cb[3], wk[2], wk[3]]]
    out['slab_s2'] = dict(id='S2', t=t2, span=sp2, mesh='DB10@0.20 สองทาง กลางความหนา', Mu=round(Mu2, 2), phiMn=round(phiM2, 2), ur=round(max(Mu2 / phiM2, Amin2 / As2), 3),
                          note=f'พื้นทางเดินหน้า S2 หนา {t2:.2f} ม. ท้อง +0.85 หลัง +1.00 วางบนดินถมบดอัดระหว่าง GB2 x {wk[0]:.2f} และ GB1 x {wk[2]:.2f} (ตรวจช่วงลอย {sp2:.2f} ม. L 4 kPa + วัสดุผิว 1.0 kPa)')
    # R15-S4: S2 saw-cut joints (40 deep, within 24 h) across the strip (lines of constant y, x wk0..wk2) at <= 3.00 m, equal panels per run,
    # forced at the D02 depression edges. R15-A1: local depression +0.98 in front of D02 (A-601 D4 / SN d02 slot x -2.43): y = door width,
    # 0.75 m out from the glass; slab falls from the glass to the slot, edges ramp back to +1.00 within 0.40 (1:20) outside the box.
    # D01 (y 93.85-95.35) is on S3 (court), see court_slab.levels.
    dps = []
    for d_ in [d for d in P['openings'] if d.get('tag') in ('D01', 'D02')]:
        yy0, yy1 = round(d_['at'][1] - d_['w'] / 2, 2), round(d_['at'][1] + d_['w'] / 2, 2)
        if any(e[1] - 1e-6 <= yy0 and yy1 <= e[3] + 1e-6 for e in ext2):
            sl_ = P['site'].get(d_['tag'].lower(), {}).get('slot')
            dp_ = dict(door=d_['tag'], y=[yy0, yy1], x=[round(wk[2] - 0.75, 2), wk[2]], top=0.98, edge=1.00, ramp=0.40, t_min=round(0.98 - 0.85, 2),
                       fall_to=(f"slot drain x {sl_[0][0]:.2f}" if sl_ else 'ขอบ'), slot=sl_, openings=[])
            # R16-S (round 16 item 3): the D02 catch pit (SN_calc storm.front.d02, outer box) and the slot-drain trench are OPENINGS in S2 (trim bars); the
            # depression +0.98 is extended to cover the pit (edge ramps outside it) and the saw-cut joint moves off the pit to its edge
            snp2 = os.path.join(proj.CD, 'calc', 'SN_calc.json')
            dq = (json.load(open(snp2))['storm']['front'].get(d_['tag'].lower()) if os.path.exists(snp2) else None) or P['site'].get(d_['tag'].lower(), {})
            if dq.get('box'):
                bo = dq.get('box_out', 0.80) / 2; bx = [round(dq['box'][0] - bo, 3), round(dq['box'][0] + bo, 3)]; by = [round(dq['box'][1] - bo, 3), round(dq['box'][1] + bo, 3)]
                dp_['openings'].append(dict(id=f"{d_['tag']}-CP", what='บ่อดัก', x=bx, y=by, trim='2-DB10 ยาว ช่อง + 0.80 แต่ละด้าน + มุม 2-DB10 x 0.80 แนวทแยง'))
                dp_['x'][0] = round(min(dp_['x'][0], bx[0]), 3); dp_['y'] = [round(min(dp_['y'][0], by[0]), 3), round(max(dp_['y'][1], by[1]), 3)]
            if sl_:
                sw_ = dq.get('slot_w', P['site'].get(d_['tag'].lower(), {}).get('slot_w', 0.15)) / 2; sy_ = sorted(v[1] for v in sl_)
                y_end_ = min(sy_[1], dp_['openings'][0]['y'][0]) if dp_['openings'] else sy_[1]
                dp_['openings'].append(dict(id=f"{d_['tag']}-SL", what='ร่องราง slot drain', x=[round(sl_[0][0] - sw_, 3), round(sl_[0][0] + sw_, 3)], y=[sy_[0], round(y_end_, 3)],
                                            trim='2-DB10 ยาว ร่อง + 0.80 แต่ละข้าง + ปลายร่อง 2-DB10 ขวาง'))
            # R17-S2: trim bars as segments. S2 edge (GB1 / glass line x wk2) is only (wk2 - pit east face) away from the pit -> the x-trims stop 40 short of the
            # S2 edge and are turned down there (lapped with the S2 mesh over the strip); no diagonal at the two corners on that side. The slot side trims run
            # from 0.40 past the slot's free end to the pit wall and are anchored into the pit-wall cage (90 deg into the wall); the pit's slot-side trim is
            # split at the slot and stops at the slot trims. c = 50 from the opening face, extension e = 0.40, diagonal 0.80 x 2-DB10 at the free corners.
            cT, eT, xe_ = 0.05, 0.40, round(wk[2] - 0.04, 3)
            cp_ = next((o_ for o_ in dp_['openings'] if o_['id'].endswith('CP')), None); sl2 = next((o_ for o_ in dp_['openings'] if o_['id'].endswith('SL')), None)
            if cp_:
                (bx0, bx1), (by0, by1) = cp_['x'], cp_['y']; bars = []
                for xx in (bx0 - cT, bx1 + cT): bars.append(dict(p=[[round(xx, 3), round(by0 - eT, 3)], [round(xx, 3), round(by1 + eT, 3)]], end=['', '']))
                for yy, side in ((by0 - cT, 'S'), (by1 + cT, 'N')):
                    xa_, xb_ = round(bx0 - eT, 3), xe_
                    cut = [sl2['x'][0] - cT, sl2['x'][1] + cT] if (sl2 and side == ('S' if sl2['y'][1] <= by0 + 1e-6 else 'N')) else None
                    for a_, b_, ea, eb in (([xa_, cut[0], '', 'slot'], [cut[1], xb_, 'slot', 'down']) if cut else ([xa_, xb_, '', 'down'],)):
                        bars.append(dict(p=[[round(a_, 3), round(yy, 3)], [round(b_, 3), round(yy, 3)]], end=[ea, eb]))
                for xc_, yc_, sx_, sy2 in ((bx0, by0, -1, -1), (bx0, by1, -1, 1)):                         # free (west) corners only
                    p0_ = [xc_ + sx_ * 0.08, yc_ + sy2 * 0.08]; L_ = 0.80 / math.sqrt(2)
                    bars.append(dict(p=[[round(p0_[0], 3), round(p0_[1], 3)], [round(p0_[0] + sx_ * L_, 3), round(p0_[1] + sy2 * L_, 3)]], end=['', ''], diag=True))
                cp_['bars'] = bars; cp_['edge_gap'] = round(wk[2] - bx1, 3); cp_['x_stop'] = xe_
                cp_['trim'] = (f"2-DB10 รอบช่อง ห่างผิว 50: แนว y ยาวช่อง + 0.40 สองปลาย / แนว x เริ่ม 0.40 นอกช่องฝั่ง x {bx0:.2f} หยุดที่ x {xe_:.2f} (ห่างขอบ S2 40) ปลายตรง (S2 ช่วงยุบหนา 0.13 งอไม่ได้) ทาบตะแกรง S2 "
                               f"(ช่องถึงขอบ S2 เหลือ {(wk[2] - bx1):.2f}) / มุมทแยง 2-DB10 x 0.80 เฉพาะ 2 มุมฝั่ง x {bx0:.2f} (ฝั่ง GB1 ไม่ใส่) / ขอบด้านร่องราง: แบ่งท่อนหยุดที่เหล็กขอบร่อง")
            if sl2:
                (sx0, sx1), (sy0, sy1) = sl2['x'], sl2['y']; tow = cp_ and abs(sy1 - cp_['y'][0]) < 1e-6
                sl2['bars'] = [dict(p=[[round(xx, 3), round(sy0 - eT, 3)], [round(xx, 3), round(sy1, 3)]], end=['', 'wall' if tow else '']) for xx in (sx0 - cT, sx1 + cT)] + \
                              [dict(p=[[round(sx0 - 0.20, 3), round(sy0 - cT, 3)], [round(sx1 + 0.20, 3), round(sy0 - cT, 3)]], end=['', ''])]
                sl2['trim'] = (f"2-DB10 ข้างร่อง เริ่ม y {sy0 - eT:.2f} (0.40 เลยปลายร่อง) ถึงผนังบ่อ y {sy1:.2f} เข้าผนังบ่อ 0.06 งอฉากลงในกรงผนังบ่อ (ไม่ยื่นเข้าช่องบ่อ) / ปลายร่อง y {sy0:.2f} 2-DB10 ขวาง ยาว ร่อง + 0.40"
                               if tow else sl2['trim'])
            dps.append(dp_)
    def _jy(a, b, forced):
        cuts = [a] + sorted(f for f in forced if a + 0.3 < f < b - 0.3) + [b]; js = []
        for u, v in zip(cuts[:-1], cuts[1:]):
            n_ = max(1, math.ceil((v - u) / 3.0 - 1e-9)); js += [round(u + (v - u) * i / n_, 2) for i in range(1, n_)]
            if v != b: js.append(round(v, 2))
        return js
    fy_ = [v for d in dps for v in d['y']]
    j2 = [y for e in ext2 for y in _jy(e[1], e[3], fy_)]
    pan2 = max(max(b_ - a_ for a_, b_ in zip([e[1]] + [y for y in j2 if e[1] < y < e[3]], [y for y in j2 if e[1] < y < e[3]] + [e[3]])) for e in ext2)
    out['s2'] = dict(mark='S2', t=t2, soffit=0.85, top=1.00, rebar='DB10@0.20 สองทาง กลางความหนา', extent=ext2, joints_y=j2, joint_x=[wk[0], wk[2]], panel_max=round(pan2, 2),
                     depressions=dps, openings=[o_ for d in dps for o_ in d.get('openings', [])], dep_txt=' / '.join(f"หน้า {d['door']} ยุบ {d['top']:+.2f} x {d['x'][0]:.2f}..{d['x'][1]:.2f} y {d['y'][0]:.2f}-{d['y'][1]:.2f} ลาดจากแนวกระจกลง {d['fall_to']} ขอบกรอบลาดขึ้น {d['edge']:+.2f} ภายใน {d['ramp']:.2f} ม. (1:20) หนาเหลือ {d['t_min'] * 1000:.0f}" + ''.join(f" / ช่อง{o_['what']} x {o_['x'][0]:.2f}..{o_['x'][1]:.2f} y {o_['y'][0]:.2f}-{o_['y'][1]:.2f} เสริมขอบ {o_['trim']}" for o_ in d.get('openings', [])) for d in dps),
                     extent_txt=f"x {wk[0]:.2f} ถึง {wk[2]:.2f} / y {wk[1]:.2f}-{cb[1]:.2f} และ {cb[3]:.2f}-{wk[3]:.2f} (เว้นคอร์ต S3)", joint=f"รอยต่อตัดลึก 40 มม. ภายใน 24 ชม. ขวางแนวทางเดิน @ ≤ 3.00 ม. (แผงยาวสุด {pan2:.2f} ม.) ที่ y " + ' '.join(f'{y:.2f}' for y in j2) + f" / รอยต่อเทกับ S3 ที่ y {cb[1]:.2f} / {cb[3]:.2f}",
                     ur=out['slab_s2']['ur'], checks=[['As min 0.0018bh', round(Amin2 / As2, 3)], [f'span {sp2:.2f} if fill settles', round(Mu2 / phiM2, 3)],
                                                      ['joint spacing <= 3.00', round(pan2 / 3.0, 3)]] + [[f"{d['door']} depression t {d['t_min'] * 1000:.0f}: As min / span", round(max(0.0018 * d['t_min'] * 1e6 / As2, Mu2 / (0.9 * As2 * FYR * (d['t_min'] * 500 - a2_ / 2) / 1e6)), 3)] for d in dps])
    # R14-S4: court slab S3 (yaml site.court box, A-702 D10): slab on compacted fill, soffit +0.85 (flush with the GB2 A / TB-C tops), top +1.00 at
    # the court edges -> +0.98 at the tree-pit ring (grate +0.98 flush) and around CP-C (rim / grate +0.96 = 20 mm drop), t 0.13-0.15.
    # DB10@0.25 at mid depth: As 314 >= 0.0018 x 1000 x 150 = 270 (the old WM 6@0.20 = 141 < 234 fails). Free edges at the ring / CP-C
    # (isolation joints): Westergaard EDGE stress under a 4.5 kN point load (maintenance / trolley wheel 100 x 100) at t 130, k 30 MPa/m.
    C_ = P['site']['court']; tc_ = C_['tree']; rr = C_['tree_d'] / 2
    snp_ = os.path.join(proj.CD, 'calc', 'SN_calc.json'); SNc = json.load(open(snp_))['storm']['court'] if os.path.exists(snp_) else {}
    zg_t = SNc.get('tree', {}).get('z_grate', 0.98); z_cp = SNc.get('rim', C_.get('cp_rim', 0.96)); cp_ = SNc.get('pit', C_['cp']); cpo = SNc.get('pit_out', 0.55)
    t3s, t3e = round(zg_t - 0.85, 3), round(C_['z_edge'] - 0.85, 3); As3 = 1000 / 250 * 78.5; Amin3 = 0.0018 * 1000 * t3e * 1000
    t3 = t3s * 1000; kq3 = 0.030; Ec3 = 4700 * math.sqrt(FC); P3 = 1.6 * 4.5; a3 = math.sqrt(100 * 100 / math.pi)
    l3 = (Ec3 * t3 ** 3 / (12 * (1 - 0.15 ** 2) * kq3)) ** 0.25; b3 = math.sqrt(1.6 * a3 ** 2 + t3 ** 2) - 0.675 * t3 if a3 < 1.724 * t3 else a3
    se3 = 0.572 * P3 * 1000 / t3 ** 2 * (4 * math.log10(l3 / b3) + 0.359); si3 = 0.316 * P3 * 1000 / t3 ** 2 * (4 * math.log10(l3 / b3) + 1.069)
    ft3 = 0.60 * 0.42 * math.sqrt(FC); q3 = GAMMA_C * t3e + 1.0 + 5.0
    jx = round(tc_[0], 2); jy = round(tc_[1], 2)
    joints3 = dict(saw=[[[cb[0], jy], [round(tc_[0] - rr, 2), jy]], [[round(tc_[0] + rr, 2), jy], [cb[2], jy]], [[jx, cb[1]], [jx, round(tc_[1] - rr, 2)]], [[jx, round(tc_[1] + rr, 2)], [jx, cb[3]]]],
                   iso=['วงแหวนหลุมต้นไม้ (โฟมอัด 12 มม. + ซีล PU)', 'ขอบบ่อพัก CP-C', 'เสา BPP-043 / BPP-045 (ตอม่อ PED-C)', 'แนวกระจก GB1 x -1.97'],
                   cj=[[cb[0], cb[1]], [cb[0], cb[3]]])
    pan = max(max(jy - cb[1], cb[3] - jy), max(jx - cb[0], cb[2] - jx))
    ch3 = [('As min 0.0018bh (t 150 edge)', Amin3 / As3), ('Westergaard free edge at ring / CP-C 4.5 kN (t 130)', se3 / ft3), ('Westergaard interior 4.5 kN', si3 / ft3),
           ('panel <= 30 t (sawcut spacing)', pan / (30 * t3s)), ('soil 5 kPa + slab', q3 / QA_SOIL)]
    # R15-A2: S3 levels at the glass line / D01. Channel (SN storm.court.channel) x -2.35 y ch[1]..ch[0], grate top z_d01 at the D01 end -> z_cp at
    # the CP-C end. Glass strip x (ch - w_out/2)..-1.97 over the channel length: +0.98 at the glass = D01 sill (flush, no step), falls >= 0 to the grate;
    # outside the channel length the glass edge stays +1.00. Rest of S3: +1.00 at the outer edges -> ring +0.98 / CP-C +0.96 (unchanged).
    chn = SNc.get('channel', {}); chy = sorted([C_['ch'][0][1], C_['ch'][1][1]]); chx = C_['ch'][0][0]; cw_ = chn.get('w_out', 0.15)
    d01 = [d for d in P['openings'] if d.get('tag') == 'D01'][0]; d01y = [round(d01['at'][1] - d01['w'] / 2, 2), round(d01['at'][1] + d01['w'] / 2, 2)]
    lev3 = dict(edge=C_['z_edge'], glass_edge=C_['z_edge'], glass_strip=C_['z_d01'], glass_strip_x=[round(chx + cw_ / 2, 3), cb[2]], glass_strip_y=chy, d01_sill=C_['z_d01'], d01_y=d01y,
                ring=zg_t, cp=z_cp, channel=dict(x=chx, y=chy, top=[chn.get('z_cp', z_cp), chn.get('z_d01', C_['z_d01'])], w=round(cw_, 3)),
                falls_desc=(f"ขอบนอกคอร์ต (x {cb[0]:.2f} / y {cb[1]:.2f} / y {cb[3]:.2f}) {C_['z_edge']:+.2f} ลาดลงวงแหวนหลุม {zg_t:+.2f} และบ่อ CP-C {z_cp:+.2f} / "
                            f"แถบหน้ากระจก x {chx + cw_ / 2:.3f}..{cb[2]:.2f} ช่วงราง y {chy[0]:.3f}-{chy[1]:.2f}: {C_['z_d01']:+.2f} ที่แนวกระจก = ธรณี D01 (y {d01y[0]:.2f}-{d01y[1]:.2f} เสมอธรณี ไม่มีขั้น) "
                            f"ลาดลงขอบรางรับน้ำ x {chx:.2f} (ตะแกรง {chn.get('z_d01', C_['z_d01']):+.2f} ปลาย D01 → {chn.get('z_cp', z_cp):+.2f} ปลาย CP-C) / แนวกระจกนอกช่วงราง {C_['z_edge']:+.2f}"))
    out['court_slab'] = dict(mark='S3', levels=lev3, t=[t3s, t3e], top=[zg_t, C_['z_edge']], soffit=0.85, z_cp=z_cp, z_ring=zg_t, rebar='DB10@0.25 กลางความหนา', As=round(As3), Asmin=round(Amin3),
                             extent=list(cb), joint=('รอยต่อตัดลึก 1/4 ความหนา (30 มม.) ภายใน 24 ชม. แนว ' + f"y {jy:.2f} และ x {jx:.2f} จากขอบหลุมถึงขอบคอร์ต (แผงใหญ่สุด {pan:.2f} ม.) / "
                                                     'รอยต่อแยก 12 มม. เต็มความหนารอบวงแหวนหลุม CP-C เสา และแนวกระจก / รอยต่อเทกับ S2 ' + f"y {cb[1]:.2f} / {cb[3]:.2f}"),
                             joints=joints3, cp=[cp_[0], cp_[1]], cp_out=cpo, sig_e=round(se3, 2), sig_i=round(si3, 2), phi_ft=round(ft3, 2), lrs=round(l3),
                             ur=round(max(u for _, u in ch3), 3), checks=[[k, round(u, 3)] for k, u in ch3],
                             note=(f"พื้นคอร์ต S3 วางบนดินถมบดอัด ท้อง +0.85 เสมอหลัง GB2 A / TB-C หลัง {C_['z_edge']:+.2f} ที่ขอบ ลาดถึง {zg_t:+.2f} ที่ขอบหลุม (หนา {t3s * 1000:.0f}-{t3e * 1000:.0f}) "
                                   f"ขอบ CP-C {z_cp:+.2f} (ต่ำกว่า 20 มม.) / DB10@0.25 กลางหนา As {As3:.0f} ≥ 0.0018bh {Amin3:.0f} มม.²/ม. / ขอบอิสระ σ {se3:.2f} / {ft3:.2f} MPa"))
    # R14-S4: tree-pit ring beam TR-C (kerb + grate seat): outer face = pit circle (clearances to GB2 A / TB-C unchanged), widened 100 -> 150 inward
    # so cover 40 (S-001 beam) fits: 150 - 2 x 40 - 2 x RB6 = 58 clear >= DB12. Loads: grate 0.6 kPa + L 5 kPa over the pit (r_in^2 / 2 r_c per m)
    # + self weight, on lean concrete 50 on compacted fill (pit side open). Flexure over a 1.5 m soft spot, bearing, As min, lap 0.60.
    bR, hR, cR = 0.15, 0.30, 40.0; ri = rr - bR; rc_ = rr - bR / 2
    wR = (1.2 * 0.6 + 1.6 * 5.0) * ri ** 2 / (2 * rc_) + 1.2 * GAMMA_C * bR * hR; wRs = (0.6 + 5.0) * ri ** 2 / (2 * rc_) + GAMMA_C * bR * hR
    dR = hR * 1000 - cR - 6 - 6; aR = 113.1 * FYR / (0.85 * FC * bR * 1000); phiMR = 0.9 * 113.1 * FYR * (dR - aR / 2) / 1e6; MuR = wR * 1.5 ** 2 / 8
    lapR = math.ceil(1.3 * FYR / (2.1 * math.sqrt(FC)) * 12 / 50) * 50; fitR = bR * 1000 - 2 * cR - 2 * 6
    chR = [('flexure 1.5 m soft spot 1-DB12', MuR / phiMR), ('As min 0.0018bh / 1-DB12', 0.0018 * bR * hR * 1e6 / 113.1), ('bearing on fill', wRs / bR / QA_SOIL), ('bar fit DB12 in 150 (cover 40)', 12 / fitR)]
    out['tree_ring'] = dict(mark='TR-C', b=bR, h=hR, D=C_['tree_d'], D_in=round(C_['tree_d'] - 2 * bR, 2), top=zg_t, bottom=round(zg_t - hR, 2), rebar='2-DB12 (บน 1 ล่าง 1) ทาบ ' + f'{lapR / 1000:.2f}',
                            links='ปลอกปิด RB6@0.20', cover=cR / 1000, lap=lapR / 1000, base='คอนกรีตหยาบ 50 บนดินถมบดอัด',
                            pit_D=round(C_['tree_d'] - 2 * bR, 2), pit_wall=f"ผนังหลุม + แผ่นกันราก (root barrier HDPE 1.0 มม.) ที่ผิวใน Ø {C_['tree_d'] - 2 * bR:.2f} จากใต้วงแหวนลงถึงก้นหลุม",
                            under_ring=dict(base=round(zg_t - hR - 0.05, 2), lean=0.05, fill='ดินถมบดอัด 95% Standard Proctor ใต้รอยวงแหวน (Ø ใน {:.2f} ถึง Ø นอก {:.2f}) ชั้นละ 200 มม. ถึง {:+.2f}'.format(C_['tree_d'] - 2 * bR, C_['tree_d'], zg_t - hR - 0.05),
                                            excav=f"ขุดหลุมดินปลูกในผิวใน Ø {C_['tree_d'] - 2 * bR:.2f} เท่านั้น ห้ามขุดใต้รอยวงแหวน (ถ้าขุดเกิน ถมบดอัดคืน)"), ur=round(max(u for _, u in chR), 3), checks=[[k, round(u, 3)] for k, u in chR],
                            note=f"วงแหวนหลุม ค.ส.ล. {bR * 1000:.0f} x {hR * 1000:.0f} ผิวนอก Ø {C_['tree_d']:.2f} (กว้างเข้าด้านใน) หลัง {zg_t:+.2f} ท้อง {zg_t - hR:+.2f} หุ้ม 40 / w {wR:.1f} kN/ม. Mu {MuR:.2f} / φMn {phiMR:.1f} kNm / q {wRs / bR:.0f} kPa")
    out['grade_beams'].append(dict(id='TR-C', b=bR, h=hR, span=1.5, top=zg_t, bars=out['tree_ring']['rebar'], stirrups='RB6@0.20 ปิด', Mu=round(MuR, 2), phiMn=round(phiMR, 1),
                                   Vu=round(wR * 0.75, 1), phiVc=round(0.75 * 0.17 * math.sqrt(FC) * bR * 1000 * dR / 1000, 1), ur=out['tree_ring']['ur'],
                                   use=f"วงแหวนหลุมต้นไม้คอร์ต ผิวนอก Ø {C_['tree_d']:.2f} ใน Ø {C_['tree_d'] - 2 * bR:.2f} หลัง {zg_t:+.2f} บนคอนกรีตหยาบ / แยกจากพื้น S3 ด้วยรอยต่อ 12 มม. (S-103 รูป 2)"))
    front_edge(P, out)
    front_stairs(P, out)
    walk_ends(P, out)
    brace_gb2a(P, out)
    return out

def front_edge(P, out):
    """R15-S2: court street edge + PL1 planter kerbs along x -5.59 (0.80 m drop to the yard +0.20, GR1-W on the court edge).
    Chosen (minimum buildable, no new piles): an RC L-edge whose base (heel) is cast monolithic with the OUTER face of GB2 A at the GB2 soffit level
    (+0.05..+0.25, x -5.59..GB2 A outer face), stem on its outer edge up to +1.00 (court: 200 with the GR1-W plates / planters: 100 single layer).
    Overturning: the L alone (about the outer bottom edge). Sliding: friction under heel + GB2 A, the thrust spans horizontally (heel + GB2 A =
    deep horizontal beam, 2-DB16 chord at the outer edge) to the grid-A pedestals -> half passive on the caps. Alternative (cut S3 back to GB2 A,
    rail on GB2 A) rejected: the planters on the same line need the edge anyway and the court would step back 0.625 from the planter line.
    Beside RP1 (planter x -5.09) GB2 A is widened 125 outward full depth (PK-R) with a 100 kerb to +1.00. Ends / returns of the planters: 100 walls
    spanning horizontally between the edge wall, GB2 A and GB2 x -4.00 on a 0.30 x 0.20 strip. All pipes pass under the heel (crown <= 0.00, as GB2);
    the line-A downpipes at x -5.29 pass through the heel in sleeves."""
    ka, gs, gp, mu, Kp = 0.33, 18.0, 20.0, 0.45, 3.0
    S_ = P['site']; cb = S_['court']['box']; gxA = P['gx']['A']; xAo = round(gxA - 0.125, 3); xAi = round(gxA + 0.125, 3); gy_ = P['gy']
    xo = min([b[0] for b in S_['planters']] + [cb[0]]); B = round(xAo - xo, 3); zs, th, zt, zy = 0.05, 0.20, 1.00, P['levels']['site']['z']
    zh = zs + th; H = zt - zs
    pl_out = [b for b in S_['planters'] if abs(b[0] - xo) < 1e-6]; pl_in = [b for b in S_['planters'] if b[0] > xo + 1e-6]
    rp = [r for r in P['stairs'] if r['id'] == 'RP1'][0]; y_end = round(rp['top_landing'][1] - 0.20 - 0.05, 2)     # RP1 edge footing toe 0.20 south of y 103.60, 50 clear
    y0 = min(b[1] for b in pl_out + [cb])
    # R15-S follow-up: the heel stops at the front stairs ST1 / ST2 (box from x -5.59): it would stand 50 above the bottom landing +0.20 and cut the flight.
    stf = sorted([s_ for s_ in P['stairs'] if 'risers' in s_ and 'box' in s_ and abs(s_['box'][0] - xo) < 1e-6], key=lambda s_: s_['box'][1])
    pieces, a_ = [], y0
    for s_ in stf:
        c0, c1 = s_['box'][1], s_['box'][3]
        if c0 >= y_end or c1 <= a_: continue
        if c0 > a_ + 1e-6: pieces.append([round(a_, 2), round(c0, 2)])
        a_ = max(a_, c1)
    if y_end > a_ + 1e-6: pieces.append([round(a_, 2), y_end])
    inP = lambda y: any(p_[0] - 1e-6 <= y <= p_[1] + 1e-6 for p_ in pieces)
    segs = sorted([dict(kind='court', id='EW-C', y=[cb[1], cb[3]], ts=0.20, fill=0.85, gam=gs, qD=GAMMA_C * 0.15, qL=5.0)] +
                  [dict(kind='planter', id='EW-P', y=[b[1], b[3]], ts=0.10, fill=0.90, gam=gp, qD=0.0, qL=1.0) for b in pl_out], key=lambda d: d['y'][0])
    res = {}
    for sg in segs:
        k = sg['kind']
        if k in res: continue
        ts, gam, qD, qL, zf = sg['ts'], sg['gam'], sg['qD'], sg['qL'], sg['fill']
        Pa1 = 0.5 * ka * gam * H ** 2; Pa2 = ka * (qD + qL) * H; PaD = Pa1 + ka * qD * H
        Mo = Pa1 * H / 3 + ka * (qD + qL) * H ** 2 / 2
        Ws = GAMMA_C * ts * (zt - zh); Wh = GAMMA_C * B * th; Wf = gam * (B - ts) * (zf - zh); Wd = qD * (B - ts); Wl = qL * (B - ts)
        a_s, a_h, a_f = ts / 2, B / 2, ts + (B - ts) / 2
        WD = Ws + Wh + Wf + Wd; MrD = Ws * a_s + Wh * a_h + (Wf + Wd) * a_f
        fs_o = MrD / Mo; fs_s1 = mu * WD / (Pa1 + Pa2)
        Wt = WD + Wl; Mr_t = MrD + Wl * a_f; e = B / 2 - (Mr_t - Mo) / Wt
        qmax = Wt / B * (1 + 6 * abs(e) / B) if abs(e) <= B / 6 else 2 * Wt / (3 * (B / 2 - e))
        hs = zt - zh
        Mst = 1.6 * ka * gam * hs ** 3 / 6 + (1.6 * qL + 1.2 * qD) * ka * hs ** 2 / 2
        Vst = 1.6 * 0.5 * ka * gam * hs ** 2 + (1.6 * qL + 1.2 * qD) * ka * hs
        if ts >= 0.2:
            db, Ab, cv = 12, 113.1, 40.0; ds = ts * 1000 - cv - db / 2
        else:
            db, Ab, cv = 10, 78.5, 0.0; ds = ts * 1000 / 2                                        # single central layer (cover 45)
        As_ = 1000 / 200 * Ab; a_ = As_ * FYR / (0.85 * FC * 1000); phiMs = 0.9 * As_ * FYR * (ds - a_ / 2) / 1e6
        phiVs = 0.75 * 0.17 * math.sqrt(FC) * 1000 * ds / 1000
        Hu = 1.6 * Pa1 + (1.6 * qL + 1.2 * qD) * ka * H
        res[k] = dict(ts=ts, gam=gam, qD=round(qD, 2), qL=qL, fill=zf, Pa=round(Pa1 + Pa2, 2), Hs=round(Pa1 + Pa2, 2), Hu=round(Hu, 2), Mo=round(Mo, 2), WD=round(WD, 1), Wt=round(Wt, 1),
                      fs_o=round(fs_o, 2), fs_s1=round(fs_s1, 2), e=round(e, 3), q=round(qmax, 1), Mst=round(Mst, 2), phiMs=round(phiMs, 2), Vst=round(Vst, 2), phiVs=round(phiVs, 1),
                      stem_bars=(f'DB12@0.20 ตั้งด้านดิน + DB10@0.20 ตั้งด้านนอก / นอน DB10@0.20 สองด้าน' if ts >= 0.2 else 'DB10@0.20 สองทาง ชั้นเดียวกลางผนัง (หุ้ม 45)'))
    # GR1-W post on the court stem (200): SHS50x50x3.2 @ <= 1.20, 0.75 kN/m at 1.10 above the court, PL8x150x150 + 4-M10 (4.6) cast-in headed, hef 80, 100 c/c
    pc_ = 1.20; hr_ = 1.10; Mpo = 1.6 * 0.75 * pc_ * hr_; Vpo = 1.6 * 0.75 * pc_
    Zp = (50 ** 3 - (50 - 2 * 3.2) ** 3) / 4; phiMpo = 0.9 * FY * Zp / 1e6
    sb, hef, ca = 100.0, 80.0, (200 - 100) / 2; Tb = Mpo / (sb / 1000) / 2; phiNsa = 0.75 * 58.0 * 400 / 1000
    Nb = 10 * math.sqrt(FC) * hef ** 1.5 / 1000; ANc = (ca + min(200 - ca, 1.5 * hef)) * (1.5 * hef + sb + 1.5 * hef); ANco = 9 * hef ** 2
    psied = 0.7 + 0.3 * ca / (1.5 * hef); phiNcbg = 0.70 * min(ANc / ANco, 2.0) * psied * 1.0 * Nb
    Mpl = 2 * Tb * (sb / 2 - 25) / 1000; phiMpl = 0.9 * FY * 150 * 8 ** 2 / 4 / 1e6
    phiVsa = 0.65 * 0.6 * 58.0 * 400 / 1000 * 4
    gr = dict(post='SHS50x50x3.2 @ ≤ 1.20', plate='PL8x150x150', anchors='4-M10 (4.6) หัวหมุด/งอ ฝังหล่อ hef 80 ระยะ 100x100', at_x=round(xo + 0.10, 2), edge=ca,
              Mu=round(Mpo, 2), phiMp=round(phiMpo, 2), Tb=round(Tb, 2), phiNsa=round(phiNsa, 1), phiNcbg=round(phiNcbg, 1), Mpl=round(Mpl, 3), phiMpl=round(phiMpl, 3),
              ur=round(max(Mpo / phiMpo, Tb / phiNsa, 2 * Tb / phiNcbg, Mpl / phiMpl, Vpo / phiVsa), 3))
    res['court']['Mst'] = round(res['court']['Mst'] + Mpo / pc_, 2)                               # post moment spread over the post spacing
    # horizontal action: heel + GB2 A spanning between the grid-A pedestal faces (2-DB16 chord 50 in from the outer face, lever 0.9 x (GB2 A centre - chord))
    peds = sorted([(f['y'] - f['ped'][1] / 2000, f['y'] + f['ped'][1] / 2000, f) for f in P['footings'] if f.get('grid', '') and f['grid'].endswith('/A') and f.get('ped')], key=lambda t: t[0])
    peds = [p for p in peds if p[0] < y_end]
    def Hu_at(y):
        for sg in segs:
            if sg['y'][0] - 1e-6 <= y <= sg['y'][1] + 1e-6: return res[sg['kind']]['Hu'], res[sg['kind']]['Hs']
        return 0.0, 0.0
    def load_int(a, b, n=200):                                                                    # factored / service resultant and moment about a (simple span a..b)
        dy = (b - a) / n; R = Rs = M = 0.0
        for i in range(n):
            y_ = a + (i + 0.5) * dy; hu, hs_ = Hu_at(y_); R += hu * dy; Rs += hs_ * dy; M += hu * dy * (y_ - a)
        return R, Rs, M
    xc = xo + 0.05; jd = 0.9 * (gxA - xc); Ach = 2 * 201.0; phiMch = 0.9 * Ach * FYR * jd / 1e3     # kNm
    dV = (xAi - xo) * 1000 - 50; phiVh = 0.75 * 0.17 * math.sqrt(FC) * th * 1000 * dV / 1000
    bays = []
    pgrp = [(pc, [p for p in peds if pc[0] - 1e-6 <= (p[0] + p[1]) / 2 <= pc[1] + 1e-6]) for pc in pieces]
    for pc, pp in pgrp:
        assert pp, ('heel piece without pedestal', pc)
        for (a0, a1, fa), (b0, b1, fb) in zip(pp[:-1], pp[1:]):
            L_ = b0 - a1; R, Rs, Ma = load_int(a1, b0)
            Rb = Ma / L_; Ra = R - Rb; Mmax = 0.0; V = Ra; dy = L_ / 200
            for i in range(200):
                y_ = a1 + (i + 0.5) * dy; V -= Hu_at(y_)[0] * dy; Mmax = max(Mmax, Ra * (y_ - a1) - sum(Hu_at(a1 + (j + 0.5) * dy)[0] * dy * (y_ - (a1 + (j + 0.5) * dy)) for j in range(i + 1)))
            bays.append(dict(span=[round(a1, 2), round(b0, 2)], L=round(L_, 2), Mu=round(Mmax, 1), Vu=round(max(Ra, Rb), 1), Rs=round(Rs, 1), ends=[fa['grid'], fb['grid']]))
        # cantilevers past the last pedestal of the piece and before the first (free end at a stair / heel end): tension on the GB2 A inner face bars
        for side, (a_, b_) in (('N', (pp[-1][1], pc[1])), ('S', (pc[0], pp[0][0]))):
            if b_ - a_ <= 1e-6: continue
            R, Rs, Ma = load_int(a_, b_); Mc = Ma if side == 'N' else R * (b_ - a_) - Ma
            bays.append(dict(span=[round(a_, 2), round(b_, 2)], L=round(b_ - a_, 2), Mu=round(Mc, 1), Vu=round(R, 1), Rs=round(Rs, 1), ends=['cant ' + side], cant=True))
    Mch = max(b_['Mu'] for b_ in bays if not b_.get('cant')); Vch = max(b_['Vu'] for b_ in bays)
    # cantilever: compression at the heel outer edge, tension in the GB2 A inner-face bars (2-DB16 + 1-DB12 hooked in the pedestal)
    Ain = 2 * 201.0 + 113.1; jdc = 0.9 * ((xAi - 0.057) - (xo + 0.05)); phiMcant = 0.9 * Ain * FYR * jdc / 1e3
    Mcant = max([b_['Mu'] for b_ in bays if b_.get('cant')] + [0.0])
    # pedestal / cap lateral: service reaction (half bays + cantilevers) vs friction on the tributary heel + GB2 A strip and half passive on the cap face
    WG = GAMMA_C * 0.25 * 0.80
    rc = []
    for (pc, pp) in pgrp:
      for i_, (p0, p1, f) in enumerate(pp):
        lo = (pp[i_ - 1][1] + p0) / 2 if i_ > 0 else pc[0]; hi = (p1 + pp[i_ + 1][0]) / 2 if i_ < len(pp) - 1 else pc[1]
        _, Rs, _ = load_int(lo, hi); WDt = 0.0; n = 100; dy = (hi - lo) / n
        for j in range(n):
            y_ = lo + (j + 0.5) * dy; kk = [sg['kind'] for sg in segs if sg['y'][0] <= y_ <= sg['y'][1]]
            WDt += ((res[kk[0]]['WD'] if kk else GAMMA_C * B * th + gs * B * (0.85 - zh)) + WG) * dy
        cap = f['cap']; d1, d2 = zy - (-0.25), zy - (-0.25 - cap[2])
        Pp = 0.5 * 0.5 * Kp * gs * (d2 ** 2 - d1 ** 2) * cap[1]
        fs = (mu * WDt + Pp) / Rs if Rs > 0 else 99.0
        rc.append(dict(grid=f['grid'], base=f['base'], trib=[round(lo, 2), round(hi, 2)], Rs=round(Rs, 1), fric=round(mu * WDt, 1), Pp_half=round(Pp, 1), fs=round(fs, 2)))
    # beside RP1: GB2 A widened 125 to x b[0] full depth + kerb 100 to +1.00 (PK-R); differential fill planter +0.90 vs ramp down to +0.20 over GB2 A
    pk = []
    for b in pl_in:
        w_ = round(xAo - b[0], 3); hk_ = 0.90 - zs; Hu_k = 1.6 * 0.5 * ka * gp * hk_ ** 2; Lk = max(y2 - y1 for (y1, y2) in zip([gy_[g] for g in ('6', '7')], [gy_[g] for g in ('7', '8')]))
        Mk = Hu_k * Lk ** 2 / 8; dk = (xAi - b[0]) * 1000 - 50; Ask = 3 * 113.1; phiMk = 0.9 * Ask * FYR * 0.9 * dk / 1e6
        Mkerb = 1.6 * ka * gp * 0.10 ** 3 / 6 + 1.6 * 1.0 * ka * 0.15 ** 2 / 2; phiMkerb = 0.9 * 392.5 * FYR * (50 - 3.8) / 1e6
        pk.append(dict(id='PK-R', y=[b[1], b[3]], x=[b[0], xAo], widen=w_, z=[zs, 0.85], kerb=dict(x=[b[0], round(b[0] + 0.10, 2)], top=zt, t=0.10),
                       Hu=round(Hu_k, 2), L=round(Lk, 2), Mu=round(Mk, 1), phiMn=round(phiMk, 1), ur=round(max(Mk / phiMk, Mkerb / phiMkerb), 3),
                       bars='GB2 A ขยายด้านนอก 125: 3-DB12 ตามยาว (บน กลาง ล่าง) ผิวนอก + U DB10@0.20 คล้องเหล็ก GB2 A / ขอบ 100 DB10@0.20 ชั้นเดียว',
                       note=f"GB2 A ขยายออก {w_ * 1000:.0f} มม. เต็มความลึก +0.05..+0.85 x {b[0]:.2f}..{xAo:.3f} y {b[1]:.2f}-{b[3]:.2f} + ขอบ 100 ถึง +1.00 (ผิวนอกกระบะข้างทางลาด RP1) / ดินกระบะ +0.90 ต่างทางลาดถึง {0.90 - zy:.2f} ม. Mu {Mk:.1f} / φMn {phiMk:.1f} kNm (ช่วง {Lk:.2f})"))
    # planter ends / returns: 100 wall spanning horizontally <= Lr between the edge stem, GB2 A, GB2 x -4.00 on a 0.30 x 0.20 strip at +0.05
    xw_ = P['site']['walkway']['box'][0]; Lr = max(xAo - (xo + 0.10), (xw_ - 0.125) - xAi, 0.0)
    wr = 1.6 * ka * gp * (0.90 - zs); Mr_ = wr * Lr ** 2 / 8; phiMr = 0.9 * 392.5 * FYR * (50 - 3.8) / 1e6
    qr = (GAMMA_C * 0.10 * (zt - zs - 0.20) + GAMMA_C * 0.30 * 0.20) / 0.30
    yr_ = sorted({round(v, 2) for b in S_['planters'] for v in (b[1], b[3])})
    ret = dict(y=yr_, t=0.10, L=round(Lr, 2), Mu=round(Mr_, 2), phiMn=round(phiMr, 2), strip='ฐานแถบ 0.30 x 0.20 ท้อง +0.05 (ส่วนนอกส้น EW)', q=round(qr, 1),
               bars='DB10@0.20 สองทาง ชั้นเดียว เหล็กนอนฝากเข้า EW / GB2 A / GB2 x -4.00 ระยะ 0.30', ur=round(max(Mr_ / phiMr, qr / QA_SOIL), 3))
    # returns on a stair side (= stair end wall): the EW stem / heel stop there -> the 100 wall cantilevers horizontally from GB2 A (outer face) to x -5.59,
    # strip kept on the planter side (top +0.25 never under the stair / landing +0.20)
    cutsY = sorted({v for s_ in stf for v in (s_['box'][1], s_['box'][3])} & set(yr_))
    Lc_r = xAo - xo; Mrc = wr * Lc_r ** 2 / 2
    ret['stair_side'] = dict(y=cutsY, Lc=round(Lc_r, 3), Mu=round(Mrc, 2), phiMn=round(phiMr, 2), ur=round(Mrc / phiMr, 3),
                             note='ปลายกระบะข้างบันได = ผนังข้างบันได: ผนัง 100 ยื่นช่วงนอนจากผิวนอก GB2 A ถึง x {:.2f} ({:.3f} ม.) ฐานแถบอยู่ฝั่งกระบะ'.format(xo, Lc_r))
    ret['ur'] = round(max(ret['ur'], ret['stair_side']['ur']), 3)
    ch = []
    for k, r in res.items():
        ch += [(f'{k} overturning FS >= 1.5 (L alone, about outer edge)', 1.5 / r['fs_o']), (f'{k} bearing', r['q'] / QA_SOIL), (f'{k} stem flexure', r['Mst'] / r['phiMs']), (f'{k} stem shear', r['Vst'] / r['phiVs'])]
    ch += [('heel + GB2 A horizontal chord 2-DB16', Mch / phiMch), ('heel horizontal shear', Vch / phiVh), ('heel cantilever at stair / end (GB2 A inner bars)', Mcant / phiMcant)]
    ch += [(f"{c['grid']} sliding FS >= 1.5 (friction + 1/2 passive on cap)", 1.5 / c['fs']) for c in rc]
    ch += [('GR1-W post / anchors / plate', gr['ur'])] + [('PK-R GB2 A widened + kerb', p_['ur']) for p_ in pk] + [('planter ends / returns 100', ret['ur'])]
    dps_ = []; snp = os.path.join(proj.CD, 'calc', 'SN_calc.json')
    if os.path.exists(snp):
        sn_ = json.load(open(snp))
        if sn_.get('front_dp_sleeves'):                                    # R16: SN_calc front_dp_sleeves (y, x) = the line-A downpipes moved off the stairs
            dps_ = [[f_['x'], f_['y']] for f_ in sn_['front_dp_sleeves'] if xo < f_['x'] < xAo and inP(f_['y'])]
        else:
            dps_ = [p for r in sn_['rain'] if r['side'] == 'A' for p in r['dps'] if xo < p[0] < xAo and inP(p[1])]
    for p in dps_:                                                         # R16: Ø 150 sleeve + 2-DB12 x 0.80 trim bars must lie inside one heel piece (cover 50)
        hp_ = next((q for q in pieces if q[0] <= p[1] <= q[1]), None)
        assert hp_ and p[1] - 0.40 >= hp_[0] + 0.05 - 1e-6 and p[1] + 0.40 <= hp_[1] - 0.05 + 1e-6, ('DP sleeve trim outside heel piece', p, pieces)
    vol = dict(stem_c=round(0.20 * (zt - zh) * (cb[3] - cb[1]), 2), stem_p=round(0.10 * (zt - zh) * sum(b[3] - b[1] for b in pl_out), 2), heel=round(B * th * sum(p_[1] - p_[0] for p_ in pieces), 2),
               pkr=round(sum(p_['widen'] * 0.80 * (p_['y'][1] - p_['y'][0]) + 0.10 * 0.15 * (p_['y'][1] - p_['y'][0]) for p_ in pk), 2),
               ret=round(len(yr_) * Lr * (0.10 * (zt - zs - 0.20) + 0.30 * 0.20), 2))
    ur_ = round(max(u for _, u in ch), 3)
    Lc_ = sum(sg['y'][1] - sg['y'][0] for sg in segs if sg['kind'] == 'court'); gr['n'] = int(math.ceil(Lc_ / pc_ - 1e-6)) + 1   # GR1-W posts on EW-C
    ye_ = pieces[-1][1]
    assert xo + 0.05 + 0.008 + 0.040 <= min(p_[2]['ped_box'][0] for p_ in peds), 'R20-A1: heel chord must pass outside the grid-A pedestals'
    E = dict(x=xo, x_in=dict(court=round(xo + 0.20, 2), planter=round(xo + 0.10, 2)), gb2_face=xAo, extent=[round(y0, 2), ye_], cuts=[[s_['id'], s_['box'][1], s_['box'][3]] for s_ in stf],
             heel=dict(x=[xo, xAo], z=[zs, zh], t=th, B=B, y=[round(y0, 2), ye_], pieces=pieces, lean=0.05,
                       ped_cast=dict(peds=[p_[2]['grid'] for p_ in peds if p_[2]['ped_box'][0] < xAo - 1e-6 and inP((p_[0] + p_[1]) / 2)],   # R20-A1: pedestals reaching into the heel
                                     x0=round(min(p_[2]['ped_box'][0] for p_ in peds), 3), chord_x=round(xo + 0.05, 3),
                                     note='ส้น EW + GB2 A หล่อชนผิวตอม่อแนว A (ตอม่อเทก่อน) เหล็กส้นตามขวางช่วงตอม่อหยุดห่างผิว 40 + เดือย DB12@0.20 ฝังอีพ็อกซี 0.15 ยื่น 0.40 / chord 2-DB16 ผ่านนอกตอม่อ')),
             segs=[dict(id=sg['id'], kind=sg['kind'], y=sg['y'], wall_t=sg['ts'], top=zt) for sg in segs], wall_t=dict(court=0.20, planter=0.10), h=round(zt - zy, 2), H=round(H, 2), top=zt, yard=zy,
             footing=f"ส้น ค.ส.ล. {B:.3f} x {th:.2f} ม. ท้อง {zs:+.2f} หลัง {zh:+.2f} x {xo:.2f}..{xAo:.3f} เทพร้อม GB2 A เป็นช่วง y " + ' / '.join(f'{a:.2f}-{b:.2f}' for a, b in pieces) + " หยุดที่ขอบบันได " + ' '.join(s_['id'] for s_ in stf) + " (ปลาย 2-DB16 งอฉากเข้าปลายส้น) บนคอนกรีตหยาบ 50",
             rebar=dict(court=res['court']['stem_bars'], planter=res['planter']['stem_bars'], heel='DB12@0.20 ตามขวาง บน-ล่าง งอฉากเข้า GB2 A (ฝาก 12db ในกรงคาน) + DB10@0.25 ตามยาว / ขอบนอก 2-DB16 ต่อเนื่องในแต่ละช่วงส้น (ทาบ 0.80) ผ่านนอกตอม่อ A ปลายงอฉาก 12db ที่ขอบบันได',
                        chord='2-DB16'),
             res=res, bays=bays, chord=dict(bars='2-DB16', x=round(xc, 2), jd=round(jd, 3), Mu=round(Mch, 1), phiMn=round(phiMch, 1), Vu=round(Vch, 1), phiVc=round(phiVh, 1), Mcant=round(Mcant, 1), phiMcant=round(phiMcant, 1)), peds=rc,
             gr1w_anchor=gr, dp_sleeves=[[round(p[0], 2), round(p[1], 2)] for p in dps_], sleeve='ปลอก PVC Ø 150 ผ่านส้น (ท่อลง Ø 100) เสริมรอบปลอก 2-DB12 ยาว 0.80 บน/ล่าง',
             pipes='ท่อลอดใต้ส้น หลังท่อ ≤ 0.00 (เหมือน GB2) ห้ามเจาะส้น/ผนังนอกจากปลอกที่ระบุ / รูระบายกระบะ PVC Ø 50 @ 1.50 ผ่านผนัง 100 ที่ +0.35',
             returns=ret, planter_kerb=pk, vol=vol, ur=ur_, checks=[[k, round(u, 3)] for k, u in ch],
             note=(f"ผนังกันดินขอบหน้า x {xo:.2f} (ต่างระดับ {zt - zy:.2f} ม. ถึงลาน {zy:+.2f}): ผนัง ค.ส.ล. หลัง {zt:+.2f} บนส้น {B:.3f} x {th:.2f} ท้อง {zs:+.2f} เทพร้อม GB2 A / คอร์ต EW-C หนา 200 (GR1-W) "
                   f"กระบะ EW-P หนา 100 / FS พลิก {res['court']['fs_o']:.1f} / {res['planter']['fs_o']:.1f} แรงแบก {max(r['q'] for r in res.values()):.0f} kPa / แรงราบรับโดยส้น + GB2 A เป็นคานราบ "
                   f"2-DB16 Mu {Mch:.1f} / φMn {phiMch:.1f} kNm ส่งตอม่อ A FS เลื่อน ≥ {min(c['fs'] for c in rc):.1f}"))
    out['court_edge'] = E
    out['planter_kerb'] = dict(outer=dict(id='EW-P', x=xo, t=0.10, segs=[s_ for s_ in E['segs'] if s_['kind'] == 'planter'], rebar=res['planter']['stem_bars'], top=zt, soil=0.90),
                               rp1=pk, returns=ret, note='ขอบกระบะ PL1: ด้านนอก x {:.2f} = EW-P (ผนัง 100 บนส้น EW) / ข้างทางลาด RP1 = PK-R (GB2 A ขยาย + ขอบ 100) / ปลายและด้านข้าง = ผนัง 100 ช่วงนอนบนฐานแถบ'.format(xo))
    out['court_slab']['joints']['iso'].append(f'ผิวในผนังขอบคอร์ต EW-C x {xo + 0.20:.2f} (S3 ชนผนัง)')
    out['court_slab']['x_in'] = round(xo + 0.20, 2)
    # schedule rows: S-105 (EW-C / EW-P / PK-R / returns), not in the S-102 grade-beam table

# ------------------------------------------------------------------ R15 follow-up: front stairs ST1 / ST2, walkway ends, VB011 / VB013 at GB2 A
GB_A_PEDS = lambda P: sorted([(f['y'] - f['ped'][1] / 2000, f['y'] + f['ped'][1] / 2000, f) for f in P['footings'] if (f.get('grid') or '').endswith('/A') and f.get('ped')], key=lambda t: t[0])
BRACE_GU_Z = 1.15          # S-202 note 3: wall-brace bottom gussets on the column at +1.15 (not cast in the pedestal)

def _brace_lines(P, x0, x1):
    """Wall X-brace members in a plane x = const inside x0..x1, as built (ends below +1.15 raised to the column gusset at +1.15)."""
    out = []
    for m in P['members']:
        if not m['grp'].startswith('ROD_WALL'): continue
        a, b = m['p0'], m['p1']
        if abs(a[0] - b[0]) > 0.01 or not (x0 < a[0] < x1): continue
        a = a if a[2] >= BRACE_GU_Z else [a[0], a[1], BRACE_GU_Z]; b = b if b[2] >= BRACE_GU_Z else [b[0], b[1], BRACE_GU_Z]
        D_ = float(re.match(r'CHS([\d.]+)', m['sec']).group(1)) / 1000 if m['sec'].startswith('CHS') else 0.024
        out.append(dict(id=m['id'], x=a[0], a=a, b=b, D=D_, sec=m['sec']))
    return out

SUS_FY = 205.0                                                       # SUS304 0.2 % proof stress MPa (handrails / GR-ST)
def _chs_zp(D_, t_): return (D_ ** 3 - (D_ - 2 * t_) ** 3) / 6.0

def stair_guards(P, st, treads, R, G, th, xr, sides):
    """R15 follow-up S2 (R15-A7 / A8): handrails, GR-ST barrier and the ST2 north guard of a front stair, from yaml stairs (rails_y / walk / barrier / guard_n).
    Posts: SUS Ø 60.5 base-mounted at the tread centres of the lowest / highest treads (x from the treads), one per rail line and barrier post line.
    Loads (ASSUMPTIONS S24 / S26): handrail 0.89 kN point or 0.73 kN/m at 0.90 + R/2 above the tread; guard (GR-ST / GR1-W) 1.0 kN point or 0.75 kN/m at
    1.10 (+ R/2) - not simultaneous, any direction; 1.6 L. Anchors 4-M10 A4-70 epoxy hef 80 @100 on PL10x150x150: tension pair = M / s, bond 7 MPa,
    concrete breakout ACI 17.6.2 with the edge to the nosing (tread / 2 - s / 2) and to the side wall joint, shear breakout toward the nosing, interaction 17.8."""
    x0, y0, x1, y1 = st['box']; xr_s = sorted(xr); sw = math.sqrt(FC)
    lines = [round(v, 2) for v in (st.get('rails_y') or [y0 + 0.15, (y0 + y1) / 2, y1 - 0.15])]
    xs = [round((treads[-1]['x'][0] + treads[-1]['x'][1]) / 2, 3), round((treads[0]['x'][0] + treads[0]['x'][1]) / 2, 3)]
    B = st.get('barrier') or {}; wk = st.get('walk'); cx = B.get('closures_x', xs) if B else []
    ys_s = B.get('post_y_s') if B else None; ys_n = B.get('post_y_n') if B else None           # R16: north closure post (walk edge -> wall 0.55 > cantilever)
    py = sorted(set(lines + ([round(ys_s, 2)] if B else []) + ([round(ys_n, 2)] if ys_n else [])))
    sp_h = (xs[1] - xs[0]) / math.cos(th)                                                # rail span between the 2 posts of a line (on the slope)
    ext = [round(xs[0] - (xr_s[0] - 0.32), 3), round(x1 + 0.30 - xs[1], 3)]              # handrail ends 0.30 (+20 return) past the bottom / top riser (A-502)
    e_h = max(ext); h_h = 0.90 + R / 2; h_g = 1.10 + R / 2
    sa, da = 100.0, 10.0; phiNsa = 0.75 * 58.0 * 700 / 1000; phiVsa = 0.65 * 0.6 * 58.0 * 700 / 1000
    def anc(hef): return hef, 7 * sw * hef ** 1.5 / 1000, 9 * hef ** 2, 1.5 * hef, 0.65 * 7.0 * math.pi * da * hef / 1000   # hef, Nb, ANco, 1.5 hef, bond
    hef = 80.0
    d_nos = G / 2 * 1000 - sa / 2                                                          # anchor row to the nosing (tread centre post)
    Vb1 = 0.6 * (hef / da) ** 0.2 * math.sqrt(da) * sw * d_nos ** 1.5 / 1000               # shear breakout toward the nosing, one anchor
    phiVcbg = 0.70 * min((3 * d_nos + sa) * 1.5 * d_nos / (4.5 * d_nos ** 2), 2.0) * Vb1   # front pair (s = 100), depth under the nosing >> 1.5 ca1
    phiMpl = 0.9 * SUS_FY * 150 * 10 ** 2 / 4 / 1e6; phiFw = 0.75 * 0.6 * 520
    def wall_c(y): return max(0.0, min(abs(y - y0), abs(y1 - y)) * 1000 - sa / 2)        # anchor row to the stair side joint (PL1-R / SW-N face)
    gy = set(round(v, 2) for v in (wk or [])); posts = []
    for y in py:
        role = ('G' if (B and (abs(y - ys_s) < 1e-6 or (ys_n and abs(y - ys_n) < 1e-6))) else 'GH' if y in gy and B else 'H')
        for x in xs:
            # tributary lengths: barrier along the walk edge (span sp_h, 2 posts) / closure along y (wall -> post_y_s -> walk edge, north: walk edge -> wall)
            tr_y = sp_h / 2 if role == 'GH' else 0.0
            if role == 'G': tr_x = ((y - y0) + (wk[0] - y) / 2) if y < (y0 + y1) / 2 else ((y1 - y) + (y - wk[1]) / 2)
            elif role == 'GH': tr_x = ((y - ys_s) / 2) if y < (y0 + y1) / 2 else (((ys_n - y) / 2) if ys_n else (y1 - y))
            else: tr_x = 0.0
            # load cases (not simultaneous): handrail (point at the rail end -> M + torsion) / guard (point or line at the GR-ST top)
            cases = []
            if role != 'G': cases.append((1.6 * max(0.89 * h_h, 0.73 * (sp_h / 2 + e_h) * h_h), 1.6 * 0.89 * e_h, 1.6 * 0.89))
            if role != 'H': cases.append((1.6 * max(1.0 * h_g, 0.75 * max(tr_x, tr_y) * h_g), 0.0, 1.6 * 1.0))
            Mu = max(c_[0] for c_ in cases); Tq = max(c_[1] for c_ in cases)
            hef, Nb, ANco, c15, phiNa = anc(80.0 if role == 'H' else 100.0)            # GR-ST posts: hef 100 (tread depth >= 223 at the post)
            for t_ in (3.0, 3.9):
                phiMp = 0.9 * SUS_FY * _chs_zp(60.5, t_) / 1e6; phiT = 0.9 * 0.6 * SUS_FY * math.pi * (60.5 - t_) ** 2 * t_ / 2 / 1e6
                if max(M_ / phiMp + (T_ / phiT) ** 2 for M_, T_, _ in cases) <= 0.95: break
            cw = wall_c(y); cmin = min(d_nos, cw)
            A_y = (min(d_nos, c15) + sa + c15) * (min(cw, c15) + c15)                     # load across the stair: tension pair along x
            A_x = (min(d_nos, c15) + c15) * (min(cw, c15) + sa + c15)                     # load along the stair: tension pair along y (nosing side)
            psi = 0.7 + 0.3 * min(1.0, cmin / c15)
            phiNcbg = 0.65 * min(min(A_y, A_x) / ANco, 4.0) * psi * Nb
            Sw = math.pi * (60.5 / 2) ** 2 * 0.707 * 5
            ck = {}
            for M_, T_, V_ in cases:
                Ta = M_ / (sa / 1000) / 2; Vb_ = V_ / 4 + T_ / (4 * 0.0707)                  # per anchor: tension pair = M / s / shear direct + torsion (r = 70.7)
                nu = max(Ta / phiNa, 2 * Ta / phiNcbg); vu = max(Vb_ / phiVsa, 2 * Vb_ / phiVcbg)
                for k, u in ((f'post SUS304 Ø 60.5x{t_} (M + T)', M_ / phiMp + (T_ / phiT) ** 2), ('anchor steel A4-70 M10', Ta / phiNsa), ('anchor bond (cracked 7 MPa)', Ta / phiNa),
                             (f'anchor pair breakout (nosing {d_nos:.0f} / side {min(cw, 999):.0f})', 2 * Ta / phiNcbg), ('anchor shear / breakout to nosing', vu),
                             ('tension-shear interaction 17.8', (nu if vu <= 0.2 else (nu ** (5 / 3) + vu ** (5 / 3)))),
                             ('base plate PL10 SUS', 2 * Ta * (sa / 2 - 60.5 / 2) / 1000 / phiMpl), ('post weld FW5 all round', M_ * 1e6 / Sw / phiFw)):
                    ck[k] = max(ck.get(k, 0.0), u)
            chk = list(ck.items()); Ta = Mu / (sa / 1000) / 2
            posts.append(dict(x=x, y=y, role=role, sec=f'SUS304 Ø 60.5x{t_}', hef=hef, h=round((h_g if role != 'H' else h_h), 3), Mu=round(Mu, 2), Tu=round(Tq, 2), phiMp=round(phiMp, 2),
                              Ta=round(Ta, 2), ca=[round(d_nos), round(min(cw, 999))], ur=round(max(u for _, u in chk), 3), checks=[[k, round(u, 3)] for k, u in chk]))
    # handrail rail SUS Ø 40x3.0 (A-502 Ø 40): span between posts + end extension (cantilever) with 0.89 kN at the end; bracket rod Ø 16 x 70 on the guard posts
    phiR = 0.9 * SUS_FY * _chs_zp(40.0, 3.0) / 1e6
    Mr_s = 1.6 * max(0.89 * sp_h / 4, 0.73 * sp_h ** 2 / 8); Mr_c = 1.6 * max(0.89 * e_h, 0.73 * e_h ** 2 / 2)
    # R17-A5: on GR-ST (GH) lines the handrail is offset toward the walkway on a Ø 16 bracket, rail_off = post axis -> rail axis (yaml, 0.08):
    # clear rail face -> GR-ST infill bar face = off - 20 - 8 >= 50; net width between rail faces; bracket arm = off
    off = st.get('rail_off', 0.07) if B else 0.0; mid_ = (y0 + y1) / 2
    rail_y = [round(l_ + (off if l_ < mid_ else -off), 3) if (B and l_ in gy) else l_ for l_ in lines]
    clr_inf = round((off - 0.020 - 0.008) * 1000) if B else None; net_r = round(max(rail_y) - min(rail_y) - 0.040, 2)
    if B: assert clr_inf >= 50, ('R17-A5: handrail clear to the GR-ST infill < 50', st['id'], clr_inf)
    phiBr = 0.9 * SUS_FY * 16 ** 3 / 6 / 1e6; Mbr = 1.6 * 0.89 * max(off, 0.07)
    rail = dict(sec='SUS304 Ø 40x3.0', span=round(sp_h, 3), ext=ext, Mu=round(max(Mr_s, Mr_c), 3), phiMp=round(phiR, 3),
                bracket=(f'ขายึด SUS Ø 16 ศูนย์เสา-ศูนย์ราว {off * 1000:.0f} เยื้องเข้าทางเดิน + ฐานรองราว (เฉพาะเสาราวกั้น) ช่องว่างผิวราวถึงซี่ {clr_inf} มม.' if B else 'ราวบนหัวเสา'),
                off=round(off * 1000), rail_y=rail_y, clear_infill=clr_inf, net=net_r,
                ur=round(max(Mr_s, Mr_c) / phiR, 3), ur_bracket=round(Mbr / phiBr, 3) if B else 0.0,
                checks=[['rail span', round(Mr_s / phiR, 3)], [f'rail end cantilever {e_h:.2f}', round(Mr_c / phiR, 3)]] + ([[f'bracket Ø 16 arm {off * 1000:.0f} (centre-centre)', round(Mbr / phiBr, 3)]] if B else []))
    pm = max(posts, key=lambda p_: p_['ur'])
    hr = dict(lines_y=lines, rail_y=rail_y, rail_off=round(off * 1000), rail_clear_infill=clr_inf, rail_net=net_r, posts_x=xs, posts_y=py, n=len(posts), posts=posts, rail_chk=rail,
              post='SUS304 Ø 60.5x3.0 (50A) / เสาราวกั้น Ø 60.5x3.9 (50A Sch40)' if any(p_['role'] != 'H' for p_ in posts) else 'SUS304 Ø 60.5x3.0 (50A)',
              rail='SUS304 Ø 40x3.0 (A-502 Ø 40) บน 0.90 จากแนวจมูก ปลายยื่น 0.30 เลยลูกตั้ง', plate='PL10x150x150 SUS304',
              anchors='4-M10 A4-70 พุกเคมี (epoxy) hef 80 ระยะ 100x100' + (' / เสาราวกั้น hef 100' if any(p_['role'] != 'H' for p_ in posts) else ''),
              at='กลางลูกนอนขั้นล่างสุดและขั้นบนสุด (ห่างจมูก 0.16)', Mu=pm['Mu'], phiMp=pm['phiMp'], Ta=pm['Ta'], ca=pm['ca'],
              ur=round(max([p_['ur'] for p_ in posts] + [rail['ur'], rail['ur_bracket']]), 3),
              checks=[[f"post ({p_['x']:.2f}, {p_['y']:.2f}) {p_['role']}", p_['ur']] for p_ in posts] + rail['checks'])
    gst = None
    if B:
        # GR-ST: top + bottom rail SUS Ø 42.7x2.0, bars SUS Ø 16 @ 110, on the walk edges (sloped, between the closure posts) + closures x = posts (horizontal along y)
        phiT = 0.9 * SUS_FY * _chs_zp(42.7, 2.0) / 1e6
        sp_c = wk[0] - ys_s; c_s = ys_s - y0; c_n = y1 - (ys_n or wk[1]); sp_n = (ys_n - wk[1]) if ys_n else 0.0
        Mt = {f'walk edge span {sp_h:.2f}': 1.6 * max(1.0 * sp_h / 4, 0.75 * sp_h ** 2 / 8), f'closure span {sp_c:.2f}': 1.6 * max(1.0 * sp_c / 4, 0.75 * sp_c ** 2 / 8),
              f'closure cantilever S {c_s:.2f}': 1.6 * max(1.0 * c_s, 0.75 * c_s ** 2 / 2), f'closure cantilever N {c_n:.2f}': 1.6 * max(1.0 * c_n, 0.75 * c_n ** 2 / 2)}
        if ys_n: Mt[f'closure span N {sp_n:.2f}'] = 1.6 * max(1.0 * sp_n / 4, 0.75 * sp_n ** 2 / 8)
        Lb = h_g - 0.10 - 0.05; Mb = 1.6 * 0.22 * Lb / 4; phiB = 0.9 * SUS_FY * 16 ** 3 / 6 / 1e6               # bar: 0.22 kN infill load (ASCE 7 4.5.1.2) at mid
        # end bracket at the PL1-R wall (100): FB40x8 end bar on the rail ends, PL6 tab with a HORIZONTAL slot + 1-M10 A4-70 through-bolt and SUS back plate
        # PL6x60x60 on the planter face at +0.95 (wall top +1.00 / soil +0.90): positional restraint only (no guard load: rails cantilever from the posts,
        # above); design actions = axial pull / push along the closure 1.6 x 1.0 kN + self weight. Through-bolt = headed anchor hef = wall 100, edge to top 50.
        zb = 0.95; tw = 0.10; hefw = tw * 1000; cw_ = (1.00 - zb) * 1000
        Nbw = 10 * sw * hefw ** 1.5 / 1000; ANcw = (min(cw_, 1.5 * hefw) + 1.5 * hefw) * (3 * hefw); psiw = 0.7 + 0.3 * cw_ / (1.5 * hefw)
        phiNw = 0.70 * ANcw / (9 * hefw ** 2) * psiw * Nbw; Fe = 1.6 * 1.0; Vsw = 1.6 * 0.15
        punch = 0.75 * 0.33 * sw * 4 * (60 + 50) * 50 / 1000
        chk_e = [('through-bolt M10 A4-70 tension', Fe / phiNsa), ('breakout (back plate, hef 100, edge 50 to top)', Fe / phiNw), ('back plate punching (wall 100)', Fe / punch),
                 ('bolt shear (self weight)', Vsw / phiVsa)]
        # architect's fixing (plate + 2-M10 post-installed on the wall face, 100 apart) under the 1.0 kN point on the closure top rail -> in-plane couple
        lev = (treads[-1]['z'] + h_g + R / 2) - zb; Vc = 1.6 * 1.0 * lev / 0.10
        Vb50 = 0.6 * (60 / da) ** 0.2 * math.sqrt(da) * sw * 50 ** 1.5 / 1000; phiV50 = 0.70 * Vb50
        rej = dict(desc='PL + 2-M10 พุกเคมีที่ผิวผนัง 100 (A)', edge=50, ca_min=6 * da, Vu=round(Vc, 1), phiVcb=round(phiV50, 1), ur=round(Vc / phiV50, 2),
                   note=f'ระยะขอบถึงหลังผนัง +1.00 ≤ 50 < 6da = 60 (ACI 17.9.2.1) / แรงคู่ในระนาบ {Vc:.1f} kN ต่อพุก vs breakout ขอบบน {phiV50:.1f} kN (UR {Vc / phiV50:.1f}) / ใต้ +0.90 ด้านหลังเป็นดินกระบะ -> ไม่ใช้')
        n_ext = 2 * len(cx)                                                                 # closure ends at the 2 walls
        rails_L = 2 * (2 * sp_h + len(cx) * (wk[0] - y0) + len(cx) * (y1 - wk[1]))
        nb = sum(math.ceil(L_ / 0.11) for L_ in [sp_h] * 2 + [wk[0] - y0, y1 - wk[1]] * len(cx))
        chk_g = [(f'top rail SUS Ø 42.7x2.0 {k}', v / phiT) for k, v in Mt.items()] + [('bar SUS Ø 16 @110 (0.22 kN)', Mb / phiB)] + \
                [(f'post {p_["role"]} ({p_["x"]:.2f}, {p_["y"]:.2f})', p_['ur']) for p_ in posts if p_['role'] != 'H'] + [(f'end bracket: {k}', u) for k, u in chk_e]
        gst = dict(id=B.get('id', 'GR-ST'), h=B.get('h', 1.10), walk=wk, closures_x=cx, post_y_s=ys_s, post_y_n=ys_n, top_rail='SUS304 Ø 42.7x2.0', bottom_rail='SUS304 Ø 42.7x2.0 (+0.10 จากจมูก)',
                   bars='SUS304 Ø 16 @ 110 (ช่องว่าง ≤ 94)', post='SUS304 Ø 60.5x3.9 (50A Sch40) + PL10x150x150 + 4-M10 A4-70 hef 100',
                   end='FB40x8 SUS ปิดปลายราว ห่างผิวผนัง 20 + แผ่นหู PL6 รูยาวแนวราบ ±10 + 1-M10 A4-70 ทะลุผนัง 100 ที่ +0.95 + แผ่นหลัง SUS PL6x60x60 ด้านกระบะ (เหนือดิน +0.90)',
                   end_z=zb, n_end=n_ext, rails_L=round(rails_L, 2), n_bars=nb, bar_L=round(Lb, 2), rejected=rej,
                   Mu_rail=round(max(Mt.values()), 3), phiMp_rail=round(phiT, 3), ur_end=round(max(u for _, u in chk_e), 3),
                   ur=round(max(u for _, u in chk_g), 3), checks=[[k, round(u, 3)] for k, u in chk_g],
                   note=(f"GR-ST สูง {B.get('h', 1.10):.2f} จากแนวจมูก ขอบทางเดิน y {wk[0]:.2f} / {wk[1]:.2f} ระหว่างเสา x {cx[0]:.2f}..{cx[1]:.2f} (ช่วงเอียง {sp_h:.2f}) + ปิดข้าง x {cx[0]:.2f} / {cx[1]:.2f} "
                         f"y {y0:.2f}-{wk[0]:.2f} (เสา {ys_s:.2f} / {wk[0]:.2f} ยื่น {c_s:.2f} ถึงผนัง) และ y {wk[1]:.2f}-{y1:.2f} (เสา {wk[1]:.2f}" + (f" / {ys_n:.2f}" if ys_n else '') + f" ยื่น {c_n:.2f} ถึงผนัง) / แรงราวกันตกลงเสาทั้งหมด ปลายผนังยึดตำแหน่งเท่านั้น"))
    gn = None
    if st.get('guard_n'):
        # ST2 north: GR1-W on SW-N (150). Top-mounted PL8x150x150 + 4-M10 @100 leaves 25 mm to each wall face -> rejected. Chosen: SIDE-mounted post on the
        # stair face of SW-N: PL10x150x220 on 4-M12 (4.6) headed anchors CAST IN with SW-N (hef 90, 100 h x 140 v, top row 55 below the wall top +1.00).
        g = st['guard_n']; swn = [sd for sd in sides if sd.get('id') == 'SW-N']; sd = swn[0] if swn else dict(y_wall=[g['y'], g['y'] + 0.15], x=[x0, x1], t=0.15)
        zt = 1.00 + 1.10; zp = [0.775, 0.995]; zrow = [0.945, 0.805]; s_h, s_v = 100.0, (zrow[0] - zrow[1]) * 1000; hef2, d2 = 90.0, 12.0
        Pp = 1.6 * 1.0; spn = sorted(g['posts_x']); trib = max(abs(spn[0] - g['x'][0]) / 2 + abs(spn[1] - spn[0]) / 2, abs(spn[1] - spn[0]) / 2 + abs(g['x'][1] - spn[1]))
        Pl = 1.6 * 0.75 * trib; Pg = max(Pp, Pl)
        Zp50 = (50 ** 3 - (50 - 2 * 3.2) ** 3) / 4; phiMp50 = 0.9 * FY * Zp50 / 1e6
        Mpost = Pg * (zt - zp[1])                                                           # post at the top of the plate
        Tpair = Pg * (zt - zp[0]) / (zrow[0] - zp[0])                                       # top row in tension, bearing at the plate bottom edge
        Ta2 = Tpair / 2; phiNsa2 = 0.75 * 84.3 * 400 / 1000
        # R16-S (round 16 item 2): every anchor in SW-N - the edges are the wall end x0 (west) and the cold joint with the GB2 A end (x = GB2 A outer face, east)
        Nb2 = 10 * sw * hef2 ** 1.5 / 1000; xj_ = P['gx']['A'] - 0.125
        c_end = min(abs(p_ - s_h / 2000 - sd['x'][0]) for p_ in spn) * 1000; c_j = min(xj_ - (p_ + s_h / 2000) for p_ in spn) * 1000
        assert c_j >= 0.0, ('R16: GR1-W-N anchor inside the GB2 A end (separate pour)', spn, xj_)
        Ax2 = min(min(c_end, 1.5 * hef2) + s_h + 1.5 * hef2, 1.5 * hef2 + s_h + min(c_j, 1.5 * hef2)); Az2 = (1.00 - zrow[0]) * 1000 + 1.5 * hef2
        psi2 = 0.7 + 0.3 * min(1.0, min((1.00 - zrow[0]) * 1000, c_end, c_j) / (1.5 * hef2))
        phiNcbg2 = 0.70 * Ax2 * Az2 / (9 * hef2 ** 2) * psi2 * Nb2
        phiNp2 = 0.70 * 8 * 200 * FC / 1000                                                 # pullout, head bearing area 200 mm2 (heavy nut M12)
        # rail along the wall (x): rail axially rigid -> point load shared by the 2 GR1-W posts; in-plane couple over the 2 rows
        Px = Pp / 2; Vrow = Px * (zt - (zrow[0] + zrow[1]) / 2) / (s_v / 1000) + Px / 2
        ca1 = min(c_end, c_j); Vb2 = 0.6 * (hef2 / d2) ** 0.2 * math.sqrt(d2) * sw * ca1 ** 1.5 / 1000
        twl = sd.get('t', 0.15) * 1000; psih = max(1.0, math.sqrt(1.5 * ca1 / twl))
        Av2 = ((1.00 - zrow[0]) * 1000 + s_v + 1.5 * ca1) * min(twl, 1.5 * ca1); psiv = 0.7 + 0.3 * (1.00 - zrow[0]) * 1000 / (1.5 * ca1)
        phiVcbg2 = 0.70 * min(Av2 / (4.5 * ca1 ** 2), 1.0) * psiv * psih * Vb2
        phiVsa2 = 0.65 * 0.6 * 84.3 * 400 / 1000
        Mpl2 = Ta2 * (s_h / 2 - 25) / 1000; phiMpl2 = 0.9 * FY * 50 * 10 ** 2 / 4 / 1e6
        Swl = 2 * 220 ** 2 / 6 * 0.707 * 6; fwl = Pg * (zt - sum(zp) / 2) * 1e6 / Swl; phiw = 0.75 * 0.6 * 490
        # SW-N (150) with the guard: (1) vertical bending at the strip (+0.25), point spread over b_eff (limited by the free end x -5.59) + earth as a vertical cantilever
        H_ = 1.00 - 0.25; beff = min(0.15 + 2 * (sum(zp) / 2 - 0.25), c_end / 1000 + 0.05 + 0.075 + (sum(zp) / 2 - 0.25))
        Mv = Pg * (zt - 0.25) / beff + 1.6 * 0.33 * 18.0 * H_ ** 3 / 6 + 0.33 * 1.6 * 4.0 * H_ ** 2 / 2
        dv = 150 - 40 - 12 - 5; Asv = 1000 / 200 * 78.5; av = Asv * FYR / (0.85 * FC * 1000); phiMv = 0.9 * Asv * FYR * (dv - av / 2) / 1e6
        # (2) horizontal cantilever from the GB2 A outer face (soil, as SW-N) + the guard point at its arm
        xAo_ = P['gx']['A'] - 0.125; arm = max(abs(p_ - xAo_) for p_ in spn if p_ < xAo_) if any(p_ < xAo_ for p_ in spn) else 0.0
        Mh_tot = sd.get('Mu_c', 0.0) * H_ + Pg * arm; phiMh_tot = sd.get('phiMn', 17.6) * H_
        rej = dict(desc='PL8x150x150 + 4-M10 @100 บนหลังผนัง 150 (A)', edge=25, Tpair=round(Pg * 1.10 / 0.10, 1))
        ANr = (25 + 100 + 25) * (120 + 100 + 120); phiNr = 0.70 * ANr / (9 * 80 ** 2) * (0.7 + 0.3 * 25 / 120) * 10 * sw * 80 ** 1.5 / 1000
        rej.update(phiNcbg=round(phiNr, 1), ur=round(rej['Tpair'] / phiNr, 2), note=f'ระยะขอบ 25 มม. ถึงผิวผนังทั้งสองด้าน (< 6da 60) breakout คู่ {rej["Tpair"]:.1f} / {phiNr:.1f} kN -> ไม่ใช้')
        chk_n = [('post SHS50x50x3.2 at the plate top', Mpost / phiMp50), ('anchor M12 4.6 tension', Ta2 / phiNsa2), ('anchor pullout (head)', Ta2 / phiNp2),
                 ('top pair breakout (edge to wall top 55)', Tpair / phiNcbg2), (f'in-plane shear breakout to wall end / GB2 A joint (ca1 {ca1:.0f})', Vrow / phiVcbg2), ('anchor shear steel', Vrow / 2 / phiVsa2),
                 ('side plate PL10 bending', Mpl2 / phiMpl2), ('post-to-plate fillet FW6 2 x 220', fwl / phiw),
                 ('SW-N vertical bending at +0.25 (guard + earth)', Mv / phiMv), ('SW-N horizontal cantilever + guard', Mh_tot / phiMh_tot)]
        yp = round(sd['y_wall'][0] - 0.010 - 0.025, 3)
        gn = dict(id=g['id'], y=g['y'], x=g['x'], posts_x=spn, post_y=yp, top=zt, post='SHS50x50x3.2 ยาว {:.2f} (+{:.3f}..+{:.2f}) ฝาปิดบน-ล่าง'.format(zt - zp[0], zp[0], zt),
                  plate='PL10x150x220 ติดข้างผนัง SW-N ด้านบันได (+{:.3f}..+{:.3f})'.format(*zp), anchors='4-M12 (4.6) หัวน็อต/แหวน ฝังหล่อพร้อม SW-N hef 90 ระยะ 100 (นอน) x 140 (ตั้ง) แถวบน +0.945',
                  rail='CHS48.6x3.2 ราวบน +2.10 / ราวล่าง +1.10 ต่อเนื่องจาก GR1-R ซี่ RB16 @110 / ปลาย x {:.2f}'.format(g['x'][1]), zplate=zp, zrow=zrow,
                  Mu=round(Mpost, 2), phiMp=round(phiMp50, 2), Tpair=round(Tpair, 1), phiNcbg=round(phiNcbg2, 1), Mv=round(Mv, 2), phiMv=round(phiMv, 1), beff=round(beff, 2),
                  rejected=rej, length=round(zt - zp[0], 3), c_end=round(c_end), c_joint=round(c_j), x_joint=round(xj_, 3), ur=round(max(u for _, u in chk_n), 3), checks=[[k, round(u, 3)] for k, u in chk_n],
                  note=(f"{g['id']} ST2 เหนือ y {g['y']:.2f} x {g['x'][0]:.2f}..{g['x'][1]:.2f}: เสา x {' / '.join(f'{v:.2f}' for v in spn)} ติดข้าง SW-N (ศูนย์เสา y {yp:.3f}) "
                        f"แรง 1.0 kN ที่ +{zt:.2f} / แถวพุกบนดึง {Tpair:.1f} / {phiNcbg2:.1f} kN / SW-N ดัดแนวตั้ง {Mv:.2f} / {phiMv:.1f} kNm/ม. (b {beff:.2f})"))
    return hr, gst, gn

def front_stairs(P, out):
    """R15 follow-up S1: front stairs ST1 / ST2 (yaml stairs, A-502: 5 risers 160 from site +0.20 to FFL +1.00, treads 0.32 counted from the walkway
    edge x -4.00, bottom riser x -5.28, bottom landing x -5.59..-5.28 = yard apron). Chosen: RC stepped slab on compacted fill, waist 150, cast on
    three lines of support - toe beam ST-T under the bottom riser (bearing on fill + lean 50), GB2 A (top lowered to the tread above it, steps
    cast on the beam) and GB2 x -4.00 (R17-S3: top RAISED to the top tread +0.867, cage lifted 17 mm; the top riser = S2 edge). Designed also as spanning toe -> GB2 x -4.00
    if the fill settles. Side walls: planter ends (100, horizontal cantilever from GB2 A) / ST2 north = SW-N 150 retaining the RP1 top landing.
    Handrails (A-502: Ø 40 SUS both sides + middle) on SUS posts base-mounted on the treads. Headroom under the grid-A X-brace checked."""
    E = out['court_edge']; xo = E['x']; gxA = P['gx']['A']; xAo, xAi = round(gxA - 0.125, 3), round(gxA + 0.125, 3)
    zy, zf = P['levels']['site']['z'], P['levels']['ffl']['z']; xw = P['site']['walkway']['box'][0]; xg0 = round(xw - 0.125, 3)
    LL = P['structure']['live_loads_kPa']['stairs']; ka, gs = 0.33, 18.0
    stf = sorted([s_ for s_ in P['stairs'] if 'risers' in s_ and 'box' in s_ and abs(s_['box'][0] - xo) < 1e-6], key=lambda s_: s_['box'][1])
    rp = [r for r in P['stairs'] if r['id'] == 'RP1'][0]; peds = GB_A_PEDS(P)
    gb2 = [g for g in out['grade_beams'] if g['id'] == 'GB2'][0]
    res = []
    for st in stf:
        # R16-S1: risers / tread from yaml (กฎกระทรวงสิ่งอำนวยความสะดวก 2548: ลูกตั้ง <= 150 ลูกนอน >= 280) - riser kept unrounded for the levels
        x0, y0, x1, y1 = st['box']; n = st['risers']; R = (zf - zy) / n; G = st.get('tread', 0.32); W = round(y1 - y0, 2)
        assert R <= 0.150 + 1e-9 and G >= 0.280 - 1e-9 and x1 - (n - 1) * G >= x0 - 1e-6, ('front stair riser / tread / box', st['id'], R, G)
        xr = [round(x1 - i * G, 3) for i in range(n)]                       # riser faces x (top riser = S2 edge x -4.00 ... bottom riser)
        treads = [dict(k=i, x=[round(x1 - i * G, 3), round(x1 - (i - 1) * G, 3)], z=round(zf - i * R, 3)) for i in range(1, n)]
        th = math.atan(R / G); t = 0.15; tv = t / math.cos(th)
        # waist / steps: worst case spanning toe beam (bottom riser) -> GB2 x -4.00 (GB2 A support ignored, fill settled)
        bT = round(xAo - xr[-1], 3); xT = round(xr[-1] + bT / 2, 3); L_all = x1 - xT; L1 = gxA - xT; L2 = x1 - gxA   # ST-T fills bottom tread, against GB2 A
        wD = GAMMA_C * (tv + R / 2); wu = 1.2 * wD + 1.6 * LL; Mu = wu * L_all ** 2 / 8; Vu = wu * L_all / 2
        d_ = t * 1000 - 50 - 5; As = 1000 / 200 * 78.5; a_ = As * FYR / (0.85 * FC * 1000); phiM = 0.9 * As * FYR * (d_ - a_ / 2) / 1e6
        phiV = 0.75 * 0.17 * math.sqrt(FC) * 1000 * d_ / 1000; Amin = 0.0018 * t * 1e6 / 1000 * 1000 / 1000
        Amin = 0.0018 * 1000 * t * 1000
        # toe beam ST-T under the bottom tread (west face = bottom riser, east face cast against GB2 A), top = bottom tread, bottom -0.10 (0.30 below the yard), lean 50
        zT0 = -0.10; zT1 = treads[-1]['z']; hT = zT1 - zT0
        Rs_toe = (wD + LL) * L_all / 2 + GAMMA_C * bT * hT; qT = Rs_toe / bT
        # GB2 A under the flight: top = LOWEST tread over the beam width (R16: the riser over the beam stands on it, steps cast on the beam), soffit +0.05 -> h reduced
        tA = min([tr for tr in treads if tr['x'][0] < xAi - 0.001 and tr['x'][1] > xAo + 0.001], key=lambda tr: tr['z']); zA = tA['z']; hA = round(zA - 0.05, 3)
        x_on = [x_ for x_ in xr if xAo + 0.001 < x_ < xAi - 0.001]                                    # riser standing on the beam top (stepped concrete)
        pa = [p for p in peds if p[1] <= y0 + 1e-6][-1]; pb = [p for p in peds if p[0] >= y1 - 1e-6][0]; LA = pb[0] - pa[1]
        wA = 1.2 * (GAMMA_C * 0.25 * hA + wD * (L1 + L2) / 2) + 1.6 * LL * (L1 + L2) / 2
        MA = wA * LA ** 2 / 10; VA = wA * LA / 2; dA = hA * 1000 - 40 - 9 - 8; AsA = 3 * 201.0; aA = AsA * FYR / (0.85 * FC * 250)
        phiMA = 0.9 * AsA * FYR * (dA - aA / 2) / 1e6; phiVA = 0.75 * 0.17 * math.sqrt(FC) * 250 * dA / 1000
        TuA = gb2['Tu']; phiTA = 0.9 * (2 * 201 + 3 * 201 + 2 * 113) * FYR / 1000
        # R16-S (round 16 item 1): bar detail at the two steps +0.85 -> zA (stair edges y0 / y1). Lowered length = stair width only.
        # ld DB16 top bar (ACI 318-19 25.4.2.3, db <= 19: fy psi_t / (2.1 sqrt fc) db, psi_t 1.3) / ldh DB16 (25.4.3.1)
        ld16 = math.ceil(FYR * 1.3 / (2.1 * math.sqrt(FC)) * 16 / 10) / 100; ldh16 = math.ceil(LDH(16) / 10) / 100     # R19-S1: ACI 318-19 25.4.3.1 (as the pedestal hooks), was the 318-14 0.24 fy / sqrt fc db
        Ash = 2 * 63.6; n_hang = max(2, math.ceil(VA * 1000 / (0.75 * FYT * Ash)))               # hanger stirrups at the re-entrant corner of each step (shear hung up, phi 0.75)
        steps = []
        for ys_, sg_, pd_ in ((y0, -1, pa), (y1, 1, pb)):
            face = pd_[1] if sg_ < 0 else pd_[0]; dist = round(abs(face - ys_), 3)
            hook = dist < ld16 + 0.04                                                        # lower top bars: run ld past the step, else into the pedestal with a hook
            e_top = round(ys_ + sg_ * ld16, 3)
            e_b3 = round(ys_ + sg_ * 0.80, 3); b3_hook = (e_b3 - face) * sg_ > -0.04       # 3rd bottom DB16: stair width + 0.80 each side, hooked in the pedestal when it reaches it
            steps.append(dict(y=ys_, side='S' if sg_ < 0 else 'N', ped=pd_[2]['grid'], ped_face=round(face, 3), ped_w=round(pd_[1] - pd_[0], 3), dist=dist,
                              top_low=('ldh' if hook else 'ld'), top_low_end=(round(face + sg_ * (round(pd_[1] - pd_[0], 3) - 0.05), 3) if hook else e_top),
                              b3_end=(round(face + sg_ * (round(pd_[1] - pd_[0], 3) - 0.05), 3) if b3_hook else e_b3), b3_hook=bool(b3_hook)))
        # R17-S1: at A/4 and A/5 the steel column web (C007 / C009) spans the whole GB2 A width (R15-S1, court_tb hooks): every GB2 A bar coming from the
        # stair bay (upper top 1, bottom 3, middle 5) stops with a 90 deg hook inside the pedestal, 25 clear of the web (no bar passes through these pedestals).
        # R17-S1 hogging: the support moment at a pedestal close to the step (deep stub = dist) is taken - conservatively the full face moment wA LA^2 / 10 -
        # on the LOWERED section (2-DB16 lowered top bars, d = top bar - soffit), as the stub is too short to develop the deep section.
        # R19-S1: the same at 3/A (C005) and 6/A (C011): no GB2 A bar runs through any grid-A pedestal - bars 1-5 that reach a pedestal (incl. the lowered
        # top bars 2 = ST1 hogging anchorage at 3/A, and the 3rd bottom bar 4) hook 25 clear of the web, checks from fdn ped_hooks (beam GB2 A, arriving side).
        dlo = (zA - 0.057 - 0.05) * 1000; Alo = 2 * 201.0; alo = Alo * FYR / (0.85 * FC * 250); phiMlo = 0.9 * Alo * FYR * (dlo - alo / 2) / 1e6
        for sd_ in steps:
            arr = 'N' if sd_['side'] == 'S' else 'S'                                            # the bars come into the pedestal from the stair bay
            hr = {r['bar']: r for r in out['ped_hooks'] if r['beam'] == 'GB2 A' and r['ped'] == sd_['ped'] and r['side'] == arr}
            if hr:
                r16, r12 = hr['DB16'], hr['DB12']; fp_ = [f_ for f_ in P['footings'] if f_.get('grid') == sd_['ped']][0]; m_ = frame_col(P, fp_)
                tw_ = float(re.findall(r'[\d.]+', m_['sec'])[2]); yh_ = r16['pos']
                sd_['hook'] = dict(grid='A/' + sd_['ped'].split('/')[0], col=r16['col'], sec=r16['sec'], web_y=m_['p0'][1], tw=tw_, y_hook=yh_, avail=r16['avail'],
                                   ur16=r16['ur'], ur12=r12['ur'], ldh16=r16['ldh'], ldh12=r12['ldh'],
                                   bars=('1-5' if (sd_['top_low'] == 'ldh' and sd_['b3_hook']) else '1 3 5') + ' (2-DB16 บน / 2-DB16 ล่าง / 2-DB12 กลาง' + (' / 2-DB16 บนต่ำ / DB16 ล่างเส้นที่ 3' if sd_['top_low'] == 'ldh' else '') + ')')
                sd_['hook']['tail_bot'] = 'down' if sd_['top_low'] == 'ldh' else 'up'           # bars 3 / 4 tails down into the pedestal below the soffit where bar 2 (tail down) hooks too
                if sd_['top_low'] == 'ldh': sd_['top_low_end'] = yh_                            # lowered top bars 2: hook at the web, not through it
                if sd_['b3_hook']: sd_['b3_end'] = yh_
            Mh = MA if sd_['dist'] <= 1.0 else max(MA - VA * sd_['dist'] + wA * sd_['dist'] ** 2 / 2, 0.0)
            sd_['hog'] = dict(Mu=round(Mh, 1), d=round(dlo / 1000, 3), As='2-DB16', phiMn=round(phiMlo, 1), ur=round(Mh / phiMlo, 3), stub=sd_['dist'],
                              basis=('Mu ที่ผิวตอม่อ wL²/10 บนหน้าตัดต่ำ (ช่วงลึก %.2f สั้นเกิน)' % sd_['dist']) if sd_['dist'] <= 1.0 else 'M ที่ขั้น (ห่างตอม่อ %.2f)' % sd_['dist'])
        stp = dict(ld=ld16, ldh=ldh16, hook12=round(12 * 0.016, 3), n_hang=n_hang, hang='RB9 2 ขา', Vu=round(VA, 1), phiVh=round(n_hang * 0.75 * FYT * Ash / 1000, 1),
                   stir_deep=[170, 720], stir_low=[170, int(round((hA - 0.08) * 1000))], z_top_hi=round(0.85 - 0.057, 3), z_top_lo=round(zA - 0.057, 3), z_bot=round(0.05 + 0.057, 3),
                   mid_hi=0.45, mid_lo=round((0.05 + zA) / 2, 3), steps=steps)
        # GB2 x -4.00: top tread over its outer half. R17-S3: the tread +0.867 is 17 mm ABOVE the standard top +0.85 -> beam top raised to the tread over the
        # stair width + 0.30 by lifting the whole cage 17 mm (bottom cover 57, top cover unchanged) so the top tread is cast monolithic with the beam
        z_top1 = treads[0]['z']
        # side walls
        sides = []
        for yy, sg in ((y0, -1), (y1, 1)):
            pl = [b for b in P['site']['planters'] if (abs(b[3] - yy) < 1e-6 and sg < 0) or (abs(b[1] - yy) < 1e-6 and sg > 0)]
            if pl:
                rr = out['planter_kerb']['returns']['stair_side']
                sides.append(dict(y=yy, side='S' if sg < 0 else 'N', kind='planter', id='PL1-R', t=0.10, top=1.00, ur=rr['ur'],
                                  desc=f"ปลายกระบะ PL1 ผนัง 100 (ยื่นช่วงนอนจาก GB2 A ถึง x {xo:.2f}) ดินกระบะ +0.90 / ฐานแถบอยู่ฝั่งกระบะ"))
            elif sg > 0 and abs(rp['top_landing'][1] - yy) < 1e-6:
                tw_, H_ = 0.15, 1.00 - 0.05; qD_, qL_ = GAMMA_C * 0.15, 4.0
                wbase = 1.6 * ka * gs * H_ + ka * (1.2 * qD_ + 1.6 * qL_)
                Lc_ = xAo - xo; Ls_ = (xg0) - xAi; Mc_ = wbase * Lc_ ** 2 / 2; Ms_ = wbase * Ls_ ** 2 / 8
                dw = tw_ * 1000 - 40 - 10 - 6; Asw = 5 * 113.1; aw = Asw * FYR / (0.85 * FC * 1000); phiMw = 0.9 * Asw * FYR * (dw - aw / 2) / 1e6
                Vw = wbase * Lc_; phiVw = 0.75 * 0.17 * math.sqrt(FC) * 1000 * dw / 1000
                qs_ = (GAMMA_C * tw_ * (1.00 - 0.25) + GAMMA_C * 0.30 * 0.20) / 0.30
                urw = max(Mc_ / phiMw, Ms_ / phiMw, Vw / phiVw, qs_ / QA_SOIL)
                # R16-S2: the 0.30 strip would run 0.10 into the A/6 pedestal and leave a 50 unformable gap -> strip stops at the pedestal west face; over the
                # pedestal width SW-N is cast against the pedestal face (thickened to it) with DB12@0.20 dowels drilled + epoxy 0.15 into the pedestal
                pdN = pb[2]; pdx = [pdN['ped_box'][0], pdN['ped_box'][2]]
                sx1 = pdx[0] if pb[0] < yy + 0.30 - 1e-6 else xg0
                sides.append(dict(y=yy, side='N', kind='rp1', id='SW-N', t=tw_, top=1.00, y_wall=[yy, round(yy + tw_, 2)], x=[xo, xg0], strip=dict(y=[yy, round(yy + 0.30, 2)], z=[0.05, 0.25], x=[xo, sx1]),
                                  ped=dict(grid=pdN['grid'], x=pdx, y=[round(pb[0], 3), round(pb[1], 3)]), ped_cast=dict(x=[max(pdx[0], xo), min(pdx[1], xg0)], y=[round(yy + tw_, 3), round(pb[0], 3)],
                                  dowels='DB12@0.20 เจาะฝังอีพ็อกซี 0.15 ในตอม่อ ยื่น 0.40 เข้าผนัง', note=f"ช่วงตอม่อ {pdN['grid']} x {pdx[0]:.2f}..{pdx[1]:.2f} ผนังหล่อชนผิวตอม่อ y {pb[0]:.2f} (หนา {pb[0] - yy:.2f}) ไม่มีฐานแถบ"),
                                  bars='DB12@0.20 นอน สองด้าน (ฝาก GB2 A 0.50 / ทาบ RP1-EW 0.60) + DB10@0.20 ตั้ง', Mu_c=round(Mc_, 2), Mu_s=round(Ms_, 2), phiMn=round(phiMw, 1), q=round(qs_, 1),
                                  ur=round(urw, 3), desc=f"SW-N ผนัง 150 y {yy:.2f}-{yy + tw_:.2f} x {xo:.2f}..{xg0:.3f} หลัง +1.00 กันดินชานพัก RP1 (ต่อแนวผนัง RP1-EW) ยื่นช่วงนอนจาก GB2 A {Lc_:.3f} / ช่วง GB2 A-GB2 x -4.00 {Ls_:.2f} บนฐานแถบ 0.30 x 0.20 ท้อง +0.05 ฝั่งชานพัก"))
        hr, gst, gn = stair_guards(P, st, treads, R, G, th, xr, sides)
        if gn:                                                                          # SW-N carries the GR1-W side plates
            for sd in sides:
                if sd.get('id') == 'SW-N': sd['ur'] = round(max(sd['ur'], max(u for k, u in gn['checks'] if k.startswith('SW-N'))), 3); sd['guard'] = gn['id']; sd['bars'] = sd['bars'].replace('+ DB10@0.20 ตั้ง', '+ DB10@0.20 ตั้ง สองด้าน (เดือยเข้าฐานแถบ 0.30) / แผ่นฝัง GR1-W-N')
        # headroom under the grid-A wall X-brace (as built, gussets +1.15). R16-S1: measured vertically from the NOSING (pitch) line, not the tread, at the
        # brace face toward the top of the flight (x_b + D/2: the highest pitch point under the tube), requirement head_req (2.10, กฎกระทรวงฉบับที่ 55 ข้อ 23)
        hd = None; br = _brace_lines(P, x0, x1); req = st.get('head_req', 2.10)
        if br:
            xb = br[0]['x']; Db = max(b_['D'] for b_ in br); tb = [tr for tr in treads if tr['x'][0] - 1e-6 <= xb <= tr['x'][1] + 1e-6]; zt_b = tb[0]['z'] if tb else zf
            pitch = lambda x_: zf - (x1 - x_) * R / G                                         # line through the nosings (x = riser, z = tread above it)
            zp_b = round(pitch(xb + Db / 2), 3)
            low = []
            for k_ in range(int(round(W / 0.01)) + 1):
                y_ = y0 + k_ * 0.01; zz = []
                for b_ in br:
                    (ya, za), (yb, zb) = (b_['a'][1], b_['a'][2]), (b_['b'][1], b_['b'][2])
                    if min(ya, yb) - 1e-9 <= y_ <= max(ya, yb) + 1e-9 and abs(yb - ya) > 1e-6:
                        z_ = za + (zb - za) * (y_ - ya) / (yb - ya); ang = math.atan(abs((zb - za) / (yb - ya))); zz.append((z_ - b_['D'] / 2 / math.cos(ang), b_['id']))
                if zz: m_ = min(zz); low.append((round(y_, 2), round(m_[0] - zp_b, 3), m_[1]))
            if not low: br = []
        if br:
            bad = [l_ for l_ in low if l_[1] < req - 1e-9]
            okl = [l_[0] for l_ in low if l_[1] >= req - 1e-9]
            rng = []
            for l_ in bad:
                if rng and l_[0] - rng[-1][1] < 0.015 and l_[2] == rng[-1][2]: rng[-1][1] = l_[0]; rng[-1][3] = min(rng[-1][3], l_[1])
                else: rng.append([l_[0], l_[0], l_[2], l_[1]])
            wk_ = st.get('walk') or [y0, y1]; clr = {l_[0]: l_[1] for l_ in low}
            at = [(round(y_, 2), clr.get(round(y_, 2), 9.0)) for y_ in wk_]
            assert all(c_ >= req - 1e-9 for _, c_ in at), ('R16-S1: ST walk edges inside the low-brace zone', st['id'], at, req)
            hd = dict(x=round(xb, 3), D=round(Db, 4), tread=zt_b, pitch=zp_b, x_pitch=round(xb + Db / 2, 3), req=req, basis='แนวจมูก (pitch line) ที่ผิวค้ำยัน x {:.3f}'.format(xb + Db / 2),
                      ranges=[dict(y=[round(a, 2), round(b, 2)], brace=c, min_clear=round(m, 2)) for a, b, c, m in rng], walk=wk_, at=at,
                      braces=sorted({r_[2] for r_ in rng}), min_clear=min(l_[1] for l_ in low), at_y=min(low, key=lambda l_: l_[1])[0], ok_y=[okl[0], okl[-1]] if okl else None,
                      walk_min=min(c_ for _, c_ in at),
                      note='ค้ำยันผนังแนว A (ปลายล่าง +1.15) ผ่านระนาบบันไดที่ x {:.3f} (ผิวบน x {:.3f}): ระยะศีรษะจากแนวจมูก {:+.3f} < {:.2f} ม. ช่วง '.format(xb, xb + Db / 2, zp_b, req)
                           + ' / '.join(f'y {a:.2f}-{b:.2f} ({c} ต่ำสุด {m:.2f})' for a, b, c, m in rng)
                           + (f' / ผ่านได้ y {okl[0]:.2f}-{okl[-1]:.2f}' if okl else '') + f" / ทางเดิน y {wk_[0]:.2f}-{wk_[1]:.2f} ระยะศีรษะขอบทางเดิน {' / '.join(f'{c_:.2f}' for _, c_ in at)}")
        vol = round((sum((tr['x'][1] - tr['x'][0]) * R / 2 for tr in treads) + L_all / math.cos(th) * t) * W + bT * hT * W, 2)
        chk = [('waist flexure (span toe - GB2 x -4.00)', Mu / phiM), ('waist shear', Vu / phiV), ('waist As min 0.0018', Amin / As), ('toe beam bearing', qT / QA_SOIL),
               ('GB2 A lowered flexure 3-DB16', MA / phiMA), ('GB2 A lowered shear', VA / phiVA), ('GB2 A tie 10 %', TuA / phiTA),
               (f"GB2 A step hanger {n_hang}-RB9 2 ขา", VA / stp['phiVh'])] + \
              [(f"GB2 A hogging at step y {sd_['y']:.2f} ({sd_['ped']}, deep stub {sd_['dist']:.2f}): Mu {sd_['hog']['Mu']} on lowered 2-DB16 d {sd_['hog']['d']:.2f} phiMn {sd_['hog']['phiMn']}", sd_['hog']['ur']) for sd_ in steps] + \
              [(f"GB2 A bars {sd_['hook']['bars'].split(' (')[0]} hook in {sd_['hook']['grid']} ldh DB16 {sd_['hook']['ldh16']} / DB12 {sd_['hook']['ldh12']} vs {sd_['hook']['avail']} to web {sd_['hook']['col']}", max(sd_['hook']['ur16'], sd_['hook']['ur12'])) for sd_ in steps if sd_.get('hook')] + \
              [(f"GB2 A bar 2 (hogging at step) hook in {sd_['hook']['grid']} ldh DB16 {sd_['hook']['ldh16']} / {sd_['hook']['avail']}", sd_['hook']['ur16']) for sd_ in steps if sd_.get('hook') and sd_['top_low'] == 'ldh'] + \
              [(f"side {sd['id']} y {sd['y']:.2f}", sd['ur']) for sd in sides] + [('handrail posts / anchors / rail', hr['ur'])] + \
              ([(f"{gst['id']} barrier / posts / end bracket", gst['ur'])] if gst else []) + ([(f"{gn['id']} north guard on SW-N", gn['ur'])] if gn else [])
        res.append(dict(id=st['id'], box=st['box'], risers=n, riser=round(R, 4), tread=G, width=W, pitch_x=[x1, xr[-1]], basis='กฎกระทรวงสิ่งอำนวยความสะดวก 2548: ลูกตั้ง ≤ 150 ลูกนอน ≥ 280 ราวจับสองข้าง 0.80-0.90 ยื่น 0.30', riser_x=xr, treads=treads, landing=[x0, xr[-1], zy],
                        waist_t=t, waist_v=round(tv, 3), slope=round(math.degrees(th), 1),
                        rebar='ท้อง DB10@0.20 ตามแนวบันได (ล่าง หุ้ม 50) + DB10@0.20 ตามขวาง / จมูกขั้นละ 1-DB10 + ปลอกขั้น RB9@0.20 / เดือย DB10@0.20 ยาว 0.50 จาก ST-T GB2 A GB2 x -4.00',
                        footing=dict(id='ST-T', x=[xr[-1], xAo], z=[zT0, zT1], b=bT, h=round(hT, 2), bars='4-DB12 ปลอก RB9@0.20', lean=0.05,
                                     Rs=round(Rs_toe, 1), q=round(qT, 1)),
                        top=dict(beam='GB2 x -4.00', z=z_top1, raise_mm=round((z_top1 - 0.85) * 1000), x=[xg0, round(xw + 0.125, 3)], note=f"GB2 x -4.00 ช่วงบันได y {y0 - 0.30:.2f}-{y1 + 0.30:.2f} หลังคาน {z_top1:+.3f} (ยกกรง {round((z_top1 - 0.85) * 1000):.0f} มม. = ลูกนอนบนสุด) / ลูกตั้งบนสุด = ขอบ S2 x {xw:.2f} (+{z_top1:.2f}..+{zf:.2f}) เดือย DB10@0.20"),
                        gb2a=dict(top=zA, h=hA, y=[y0, y1], span=W, L_low=W, span_ped=round(LA, 2), ped_faces=[round(pa[1], 3), round(pb[0], 3)], ends=[pa[2]['grid'], pb[2]['grid']], tread_k=tA['k'],
                                  bars='2-DB16 บน (ที่ +{:.2f}) + 3-DB16 ล่าง (เพิ่ม 1-DB16 ยาว ช่วง + 0.80 สองข้าง) + 2-DB12 กลาง ปลอก RB9@0.20'.format(zA - 0.057),
                                  Mu=round(MA, 1), phiMn=round(phiMA, 1), Vu=round(VA, 1), phiVc=round(phiVA, 1), riser_face=xAo, riser_on=x_on, step=stp,
                                  note=(f"GB2 A ใต้บันได y {y0:.2f}-{y1:.2f} (ช่วงลดระดับ = กว้างบันได {W:.2f} ในช่วงตอม่อ {pa[2]['grid']}-{pb[2]['grid']} {LA:.2f}) หลังคาน {zA:+.2f} (= ลูกนอน {tA['k']} ต่ำสุดเหนือคาน) ท้อง +0.05 สูง {hA:.2f} / ผิวนอก x {xAo:.3f}"
                                        + (f" ลูกตั้ง x {' / '.join(f'{v:.2f}' for v in x_on)} ตั้งบนคาน (ขั้นเทบนคาน เดือย DB10@0.20)" if x_on else '')
                                        + f" / ขั้น +0.85 → {zA:+.2f} ที่ y {y0:.2f} / {y1:.2f}: เหล็กบนช่วงปกติงอฉากลง 12db / เหล็กบนช่วงต่ำยื่น ld {ld16:.2f} หรืองอเข้าตอม่อ (ldh {ldh16:.2f}) / ปลอกแขวน {n_hang}-RB9 ที่ขั้น (S-501 รูป 5)")),
                        bottom=dict(z=zy, landing=[x0, xr[-1]], beam='ST-T', q=round(qT, 1), note=f"ชานพักล่าง x {x0:.2f}..{xr[-1]:.2f} = ลานคอนกรีต {zy:+.2f} (งาน 21.01) แยกด้วยรอยต่อ 12 มม. จาก ST-T"),
                        sides=sides, handrail_anchor=hr, barrier=gst, guard_n=gn, headroom=hd, vol=vol, Mu=round(Mu, 2), phiMn=round(phiM, 2), checks=[[k, round(u, 3)] for k, u in chk], ur=round(max(u for _, u in chk), 3),
                        note=(f"{st['id']} บันได ค.ส.ล. วางบนดินถมบดอัด {n} x {R * 1000:.0f} / ลูกนอน {G:.2f} กว้าง {W:.2f} ท้องหนา {t * 1000:.0f} (ตั้งฉาก) รองรับ 3 แนว: ST-T {bT:.3f} x {hT:.2f} ใต้ลูกนอนล่าง x {xr[-1]:.2f}..{xAo:.3f} ชิด GB2 A q {qT:.0f} kPa / "
                              f"GB2 A หลัง {zA:+.2f} / GB2 x -4.00 หลัง {z_top1:+.2f} / ช่วงพาด {L_all:.2f} (ถ้าดินทรุด) Mu {Mu:.1f} / φMn {phiM:.1f} kNm/ม.")))
    out['stairs_front'] = res
    g_ = max(res, key=lambda r_: r_['gb2a']['Mu'] / r_['gb2a']['phiMn'])['gb2a']
    out['grade_beams'].append(dict(id='GB2-ST', b=0.25, h=g_['h'], span=g_['span'], span_ped=g_['span_ped'], L_total=round(sum(r_['gb2a']['L_low'] for r_ in res), 2), top=g_['top'], bars='2-DB16 บน + 3-DB16 ล่าง + 2-DB12 กลาง', stirrups='RB9@0.20',
                                   Mu=g_['Mu'], phiMn=g_['phiMn'], Vu=g_['Vu'], phiVc=g_['phiVc'], ur=round(max(u for r_ in res for k, u in r_['checks'] if k.startswith('GB2 A')), 3),   # R18-S1: governing incl. hogging at step / hook / hanger
                                   ur_gov=max(((k, u) for r_ in res for k, u in r_['checks'] if k.startswith('GB2 A')), key=lambda c: c[1])[0],
                                   use=f"GB2 แนว A ใต้บันได " + ' '.join(r_['id'] for r_ in res) + f" ช่วงลดระดับ = กว้างบันได {g_['L_low']:.2f} หลัง {g_['top']:+.2f} ท้อง +0.05 (S-105 รูป 2 / ขั้นเหล็ก S-501 รูป 5)"))

def walk_ends(P, out):
    """R15 follow-up S2: walkway S2 ends y 67.58 / 117.63 (drop 0.80 to the yard +0.20, GR1-W across x -4.00..-1.97). The end lies outside the grid-1 / grid-8
    GB2 (outer face 67.625 / 117.375): EW-E = that GB2 formed out to the walkway end line, full depth +0.05..+0.85, plus a 200 kerb to +1.00 on its outer 0.20
    (S2 butts on it with dowels, GR1-W plates as on EW-C). The thrust spans horizontally between the pedestal A and the GB1 glass-line junction.
    GB1 x -1.97 (soffit +0.35) ends inside, in the grid-1 / 8 GB2, so it is never exposed."""
    w = P['site']['walkway']['box']; gy_ = P['gy']; gxA = P['gx']['A']; ka, gs = 0.33, 18.0; zy = P['levels']['site']['z']
    E = out['court_edge']; gr = E['gr1w_anchor']; peds = GB_A_PEDS(P)
    xg0, xg1 = round(w[0] - 0.125, 3), round(w[2] + 0.125, 3); H = 1.00 - 0.05; qD, qL = GAMMA_C * 0.15, P['structure']['live_loads_kPa']['gym']
    res = []
    for ye, g, sg in ((w[1], '1', -1), (w[3], '8', 1)):
        face = gy_[g] + sg * 0.125; wid = round(abs(ye - face), 3); bt = 0.25 + wid
        p_ = [p for p in peds if p[2]['grid'] == f'{g}/A'][0][2]; xpf = p_['ped_box'][2]; L = round(-1.97 - xpf, 2)
        Hu = 1.6 * 0.5 * ka * gs * H ** 2 + ka * (1.2 * qD + 1.6 * qL) * H; Hs = 0.5 * ka * gs * H ** 2 + ka * (qD + qL) * H
        Mu = Hu * L ** 2 / 8; As_o = (3 * 113.1) if wid > 0.10 else (2 * 201 + 113.1); jd = 0.9 * (bt - 0.057 - 0.05); phiM = 0.9 * As_o * FYR * jd / 1e3
        Vu = Hu * L / 2; phiV = 0.75 * 0.17 * math.sqrt(FC) * 800 * (bt * 1000 - 60) / 1000
        zr = 0.05 + (0.5 * ka * gs * H ** 3 / 3 + ka * (qD + qL) * H ** 2 / 2) / Hs; Tu = Hu * abs(0.45 - zr) * L / 2
        Acp = bt * 1000 * 800; pcp = 2 * (bt * 1000 + 800); phiTth = 0.75 * 0.083 * math.sqrt(FC) * Acp ** 2 / pcp / 1e6
        W_ = GAMMA_C * (bt * 0.80 + 0.20 * 0.15) + qD * max(bt - 0.20, 0) + qL * max(bt - 0.20, 0); q_ = W_ / bt
        n_gr = int(math.ceil((w[2] - w[0]) / 1.20 - 1e-6)) + 1
        ch = [('horizontal flexure', Mu / phiM), ('horizontal shear', Vu / phiV), ('torsion vs threshold', Tu / phiTth), ('bearing', q_ / QA_SOIL), ('GR1-W post / anchors (= EW-C)', gr['ur'])]
        res.append(dict(id='EW-E' + g, y=ye, grid=g, face_gb2=round(face, 3), widen=wid, b=round(bt, 3), x=[xg0, xg1], z=[0.05, 0.85], kerb=dict(y=sorted([round(ye, 3), round(ye - sg * 0.20, 3)]), z=[0.85, 1.00], t=0.20),
                        drop=round(1.00 - zy, 2), L=L, Hu=round(Hu, 2), Mu=round(Mu, 2), phiMn=round(phiM, 1), Tu=round(Tu, 2), phiTth=round(phiTth, 1), q=round(q_, 1), gr_n=n_gr,
                        bars=('GB2 ขยาย: 3-DB12 ตามยาว ผิวนอก (บน กลาง ล่าง) + U DB10@0.20 คล้องเหล็ก GB2 / ' if wid > 0.10 else 'ผิวนอก GB2 เลื่อนถึงแนวปลาย (เหล็ก GB2 เดิม) / ') + 'ขอบ 200: 2-DB12 + ปลอก DB10@0.20 / เดือย S2 DB10@0.20 ยาว 0.40',
                        ur=round(max(u for _, u in ch), 3), checks=[[k, round(u, 3)] for k, u in ch],
                        note=(f"ปลายทางเดิน y {ye:.2f}: GB2 กริด {g} ผิวนอกเดิม y {face:.3f} ห่างแนวปลาย {wid * 1000:.0f} มม. → หล่อ GB2 ออกถึง y {ye:.2f} เต็มลึก +0.05..+0.85 (กว้างรวม {bt:.3f}) x {xg0:.3f}..{xg1:.3f} + ขอบ 200 ถึง +1.00 / "
                              f"ต่างระดับ {1.00 - zy:.2f} ถึงลาน {zy:+.2f} (ท้อง +0.05 ฝังใต้ลาน 0.15) / แรงดินรับเป็นคานราบช่วง {L:.2f} (ผิวตอม่อ {g}/A ถึงแนว GB1 x -1.97) Mu {Mu:.1f} / φMn {phiM:.1f} kNm / "
                              f"GR1-W {n_gr} ต้น {gr['plate']} {gr['anchors']} บนขอบ 200 (เหมือน EW-C) / GB1 x -1.97 สิ้นสุดใน GB2 กริด {g} ท้อง +0.35 อยู่ในดินถม ไม่โผล่")))
    out['walk_ends'] = res

def brace_gb2a(P, out):
    """R15 follow-up S3: wall X-brace VB011 (A/3) / VB013 (A/4) in the plane x -4.683 vs the GB2 A cage (east face x -4.715). In plan the tube is only
    ~15 mm off the stirrups; built per S-202 note 3 (bottom gussets on the column at +1.15, gusset bottom edge >= +1.00) nothing of the brace is below
    +1.00, so the cage and the 40 cover are untouched; the model end at -0.20 (gusset cast in the pedestal) is NOT permitted."""
    gxA = P['gx']['A']; xe = gxA + 0.125; x_st = xe - 0.040; x_bar = xe - 0.040 - 0.009 - 0.008
    br = [b for b in _brace_lines(P, gxA - 0.3, gxA + 0.3) if abs(min(b['a'][2], b['b'][2]) - BRACE_GU_Z) < 1e-6]
    rows = []
    for b in br:
        lo, hi = (b['a'], b['b']) if b['a'][2] <= b['b'][2] else (b['b'], b['a'])
        cn = [c for c in P['conn']['connections'] if c['type'] == 'GU' and b['id'] in c['members']]
        ang = math.atan2(hi[2] - lo[2], abs(hi[1] - lo[1])); s_end = 0.25           # tube end 0.25 along the axis from the work point (gusset 300 long)
        z_tube = lo[2] + s_end * math.sin(ang) - b['D'] / 2 / math.cos(ang)
        rows.append(dict(id=b['id'], gusset=cn[0]['id'] if cn else '-', gplate=(cn[0]['spec'].get('gusset') if cn else '-'), x=round(b['x'], 4), y_col=lo[1], wp_z=BRACE_GU_Z,
                         plan_clear_stirrup=round((x_st - (b['x'] - b['D'] / 2)) * -1000 if False else ((b['x'] - b['D'] / 2) - x_st) * 1000, 1),
                         plan_clear_bar=round(((b['x'] - b['D'] / 2) - (x_bar + 0.008)) * 1000, 1), z_gusset_bot=1.00, z_tube_min=round(z_tube, 2),
                         v_clear_concrete=round(1.00 - 0.85, 2), v_clear_bar=round(1.00 - (0.85 - 0.057), 3), slope=round(math.degrees(ang), 1)))
    out['brace_gb2a'] = dict(rows=rows, gb2a_east_face=round(xe, 3), stirrup_x=round(x_st, 3), bar_x=round(x_bar, 3), top=0.85, soil=0.90,
                             note=(f"ค้ำยัน {' / '.join(r['id'] for r in rows)} ระนาบ x {rows[0]['x']:.3f} ห่างผิวปลอก GB2 A {rows[0]['plan_clear_stirrup']:.0f} มม. ในผัง (ผิวเหล็กยืน {rows[0]['plan_clear_bar']:.0f}) "
                                   f"→ ปลายล่าง + {' / '.join(r['gusset'] for r in rows)} ต่อเสาที่ +{BRACE_GU_Z:.2f} ขอบล่างแผ่น ≥ +1.00 (สูงกว่าหลังคาน/ตอม่อ +0.85 0.15 / ดินกระบะ +0.90 0.10) ท่อต่ำสุด +{min(r['z_tube_min'] for r in rows):.2f} "
                                   "ห้ามฝังค้ำยันหรือแผ่นในคอนกรีต (โมเดลปลาย -0.20 ไม่ใช้) / เหล็ก GB2 A ไม่ต้องเลื่อน") if rows else '')

# ------------------------------------------------------------------ round-10 additions (members / details not in structure/out_eco)
def r10(P):
    """R10 checks: roof purlins as built (Z lapped / PUR9 simple span + 2 bridging rows), court wall WC head girt, W2 head beams, CW4 foot loads on the slab,
    RP1 retaining edge + GR1-R post base. Every item carries ur <= 1.0."""
    import re, steel
    out = dict(items=[])
    def add(**k): out['items'].append(k); return k
    g9 = 9.81e-3; Fcf = 245.0
    # ---- S1 purlins. PUR: bays 1-4 (3 x 6.90, high roof) and 5-8 (3 x 6.60, low roof) = two 3-span chains of the SAME Z section lapped over the
    # rafters -> end-span moment wL2/10 and deflection 0.55 x simple used in structure/sizing.py hold. The 9.0 m bay 4-5 (PUR9) sits between
    # the two chains and cannot lap with them (different depth) -> designed here as a SIMPLE span.
    pu = P['ur']['PUR']; zsec = pu['sec'].replace('C', 'Z', 1); pc = steel.LIB[pu['sec']]
    up = abs(float(re.search(r'uplift (-?[\d.]+) kPa', pu['note']).group(1)))     # service uplift kPa (zone 2 + internal)
    sp = 1.5; wD = 0.35 * sp; wLr = 0.30 * sp; wW = up * sp
    Ls = 6.9; sw = pc['kgm'] * g9; wu = 1.2 * (wD + sw) + 1.6 * wLr
    Ms = 0.10 * wu * Ls ** 2; Vs = 0.60 * wu * Ls                                  # interior support of a 3-span chain
    lap = math.ceil(0.10 * Ls * 20) / 20                                            # each side of the rafter
    Fb = Ms / (2 * lap) + Vs / 4                                                    # lap-end bolt pair: couple over the lap + share of shear
    phiVb = 0.75 * 0.45 * 800 * 113.1 / 1000                                        # M12 8.8 single shear (threads incl.)
    phiBr = 0.60 * 3.0 * 0.75 * 12 * pc['tw'] * 400 / 1000                         # AISI E3.3.1 bearing, 3.2 mm web, single shear
    ub = Fb / (2 * min(phiVb, phiBr))
    add(id='PUR', sec=zsec, ur=round(max(pu['ur'], ub), 3), n=0, what=f'แป Z ต่อทาบต่อเนื่อง 3 ช่วง (ช่วง 1-4 / 5-8) ทาบเหนือจันทัน ข้างละ {lap:.2f} ม.',
        note=f"หน้าตัด {zsec} (Ix ≥ {pc['Ix'] / 1e4:.0f} ซม.4 Sx ≥ {pc['Sx'] / 1e3:.1f} ซม.3 = ค่าที่ใช้ในรายการคำนวณ) / ช่วงปลาย wL²/10 แอ่นตัว 0.55 เท่าช่วงเดี่ยว: UR {pu['ur']:.3f} ({pu['checks'][1][2]}) / "
             f"สลักทาบ 2-M12 8.8 ที่ปลายทาบแต่ละข้าง แรง {Fb:.1f} kN (Mu ที่จันทัน {Ms:.2f} kNm / ทาบ {2 * lap:.2f} ม. + V/4) / กำลังต่อ 2 ตัว {2 * min(phiVb, phiBr):.1f} kN UR {ub:.2f}",
        lap=lap, Ms=round(Ms, 2), Fb=round(Fb, 1))
    # PUR9 (R10 follow-up, minimum fix): keep the model section C200x75x25x4.5 as a SIMPLE span and replace the single mid-span sag row by
    # TWO bridging rows at the third points (y 91.45 / 94.45, rods through the web 50 mm above the bottom flange) -> bottom flange braced at
    # Lb = 3.00 m in uplift. Uplift checked by AISI S100 F2.1.1 (lateral-torsional, Cb 1.0, sheeting restraint ignored); the R-factor
    # method (I6.2.1, sheeting only) gives 1.016 and is not relied on. Options compared below (lightest passing chosen).
    L9 = 9.0; Lb9 = 3.0
    def ltb_C(p, Lb, Cb=1.0):
        tt = p['tw']; a = p['h'] - tt; b = p['b'] - tt; c = p['c'] - tt / 2
        m = b * tt / (12 * p['Ix']) * (6 * c * a ** 2 + 3 * b * a ** 2 - 8 * c ** 3); xo = m + p['xc']
        Cw = a ** 2 * b ** 2 * tt / 12 * (2 * a ** 3 * b + 3 * a ** 2 * b ** 2 + 48 * c ** 4 + 112 * b * c ** 3 + 8 * a * c ** 3 + 48 * a * b * c ** 2 + 12 * a ** 2 * c ** 2
                                          + 12 * a ** 2 * b * c + 6 * a ** 3 * c) / (6 * a ** 2 * b + (a + 2 * c) ** 3 - 24 * a * c ** 2)
        r0 = math.sqrt(p['rx'] ** 2 + p['ry'] ** 2 + xo ** 2); sey = math.pi ** 2 * E / (Lb / p['ry']) ** 2
        st = (77200.0 * p['J'] + math.pi ** 2 * E * Cw / Lb ** 2) / (p['A'] * r0 ** 2); Fe = Cb * r0 * p['A'] / p['Sx'] * math.sqrt(sey * st)
        Fc = Fcf if Fe >= 2.78 * Fcf else (10 / 9 * Fcf * (1 - 10 * Fcf / (36 * Fe)) if Fe > 0.56 * Fcf else Fe)
        return 0.9 * p['Se'] * Fc / 1e6, Fe
    def chk9(p, Lb):
        sw_ = p['kgm'] * g9; Mg_ = (1.2 * (wD + sw_) + 1.6 * wLr) * L9 ** 2 / 8; Mu_ = (1.6 * wW - 0.9 * (wD + sw_)) * L9 ** 2 / 8
        EI_ = E * p['Ix'] * 1e-9; d_ = 5 * (wLr + wD + sw_) * L9 ** 4 / (384 * EI_); dW_ = 5 * (wW - wD - sw_) * L9 ** 4 / (384 * EI_)
        cu_ = ltb_C(p, Lb * 1000)[0] if Lb else steel.flex_C(p, Fcf, False)
        return dict(Mg=Mg_, cg=steel.flex_C(p, Fcf, True), Mu=Mu_, cu=cu_, d=d_, dW=dW_, ur=max(Mg_ / steel.flex_C(p, Fcf, True), Mu_ / cu_, d_ / (L9 / 180), dW_ / (L9 / 180)))
    pr9 = P['ur']['PUR9']; po = steel.LIB[pr9['sec']]; uo = chk9(po, None)['Mu'] / steel.flex_C(po, Fcf, False)
    opts = [('a', f"{pr9['sec']} + bridging 2 แถว Lb 3.0", po, Lb9), ('b', 'C200x75x25x5.0 [ASSUMED]', steel.props_C(200, 75, 25, 5.0), None),
            ('b2', 'C250x75x25x4.5', steel.LIB['C250x75x25x4.5'], None), ('c', 'H200x100x5.5x8', steel.LIB['H200x100x5.5x8'], None)]
    res9 = []
    for k_, nm, p_, lb_ in opts:
        if p_['t'] == 'H':
            sw_ = p_['kgm'] * g9; u_ = max((1.6 * wW - 0.9 * (wD + sw_)) * L9 ** 2 / 8 / steel.flex_I(p_, 245, L9 / 2 * 1000, 1.0), (1.2 * (wD + sw_) + 1.6 * wLr) * L9 ** 2 / 8 / steel.flex_I(p_, 245, 0.0))
        else: u_ = chk9(p_, lb_)['ur']
        res9.append((k_, nm, round(u_, 3), round(p_['kgm'], 2)))
    sec9 = pr9['sec']; c9 = chk9(po, Lb9)
    V9 = (1.2 * (wD + po['kgm'] * g9) + 1.6 * wLr) * L9 / 2; cl9 = 2 * phiVb
    ch9 = [('gravity (sheeting braced)', c9['Mg'] / c9['cg']), (f'uplift LTB Lb {Lb9:.1f} (F2.1.1)', c9['Mu'] / c9['cu']), ('deflection D+Lr L/180', c9['d'] / (L9 / 180)),
           ('deflection W', c9['dW'] / (L9 / 180)), ('cleat 2-M12', V9 / cl9)]
    add(id='PUR9', sec=sec9, ur=round(max(u for _, u in ch9), 3), n=0, was=pr9['sec'], Lb=Lb9, rows=[91.45, 94.45], opts=res9, kgm=round(po['kgm'], 2),
        what='แปช่วง 9.0 ม. (bay 4-5) ช่วงเดี่ยว ไม่ต่อทาบ (คนละขนาดกับแป Z ช่วงข้างเคียง) + bridging 2 แถวที่ 1/3 ช่วง',
        note=f"คงหน้าตัด {sec9} คิดช่วงเดี่ยว: วิธี R-factor (ยึดแผ่นหลังคาอย่างเดียว) แรงยก UR {uo:.3f} ไม่ใช้ → bridging 2 แถวที่ y 91.45 / 94.45 (แทนแถวกลาง y 92.95) "
             f"ยึดปีกล่าง Lb {Lb9:.1f} ม.: แรงยก Mu {c9['Mu']:.2f} / φMn {c9['cu']:.2f} kNm (AISI F2.1.1 Cb 1.0) / ดัด Mu {c9['Mg']:.2f} / φMn {c9['cg']:.2f} / "
             f"แอ่น {c9['d'] * 1000:.0f} มม. ≤ L/180 {L9 / 0.180:.0f} มม. / cleat PL8 + 2-M12 Vu {V9:.1f} / {cl9:.0f} kN / เทียบทางเลือก: "
             + ' / '.join(f"{nm} UR {u:.3f} {kg:.2f} กก./ม." for _, nm, u, kg in res9),
        checks=[[k, round(u, 3)] for k, u in ch9])
    # ---- S2 court wall WC head girt +7.30 (third CY_G between the back posts x -2.32, y 90.30 / 95.60), wall +4.23 .. +7.47
    cy = P['ur']['CY_G']; pg = steel.LIB[cy['sec']]
    bk = [c for c in cy['checks'] if c[0] == 'back flexure 1.6W'][0]
    wb = float(re.search(r'w ([\d.]+) kN/m', bk[2]).group(1)); pb = wb / 1.56       # panel pressure kPa (edge zone) used for the back girts
    Lg = float(re.search(r'L ([\d.]+) m', bk[2]).group(1)); Mcs = steel.flex_C(pg, Fcf, False); EIg = E * pg['Ix'] * 1e-9
    zs = [4.30, 5.80, 7.30]; z0w, z1w = 4.23, 7.47
    tr = [((zs[1] - zs[0]) / 2 + (zs[0] - z0w)), (zs[2] - zs[0]) / 2, (z1w - zs[2]) + (zs[2] - zs[1]) / 2]
    gi = []
    for z, t in zip(zs, tr):
        w = pb * t; Mu = 1.6 * w * Lg ** 2 / 8; d = 5 * w * Lg ** 4 / (384 * EIg)
        gi.append(dict(z=z, trib=round(t, 2), w=round(w, 2), Mu=round(Mu, 2), ur=round(max(Mu / Mcs, d / (Lg / 150)), 3)))
    R73 = 1.6 * pb * tr[2] * Lg / 2; phiCl = min(2 * phiVb, 2 * 0.75 * 2.4 * 12 * 8 * 400 / 1000)
    add(id='CY_G7', sec=cy['sec'], ur=round(max(max(g['ur'] for g in gi), R73 / phiCl), 3), n=1, length=round(Lg, 2), kgm=round(pg['kgm'], 2),
        what='girt หัวผนัง WC +7.30 (เพิ่ม) ระหว่างเสาคอร์ตหลัง x -2.32 y 90.30 / 95.60 ยึด cleat PL8 + 2-M12 ที่หน้าเสา',
        note=' / '.join(f"+{g['z']:.2f}: trib {g['trib']:.2f} ม. w {g['w']:.2f} kN/m Mu {g['Mu']:.2f} / φMn {Mcs:.2f} kNm UR {g['ur']:.2f}" for g in gi) + f" / cleat R {R73:.1f} / {phiCl:.0f} kN",
        girts=gi, p=round(pb, 3))
    # ---- S5 W2 free-standing partition heads (R02 +3.70 (R11: lowered from +4.30, C2 ceiling +3.60), R13 +3.60): horizontal head beams C100x50x20x2.3 laid flat
    # W2-01 (x 12.91, 4.00 m) spans corner W2-02 -> grid-4 beam CM_E (cleat under the bottom flange +3.71); W2-02 (y 84.45) wall stops at x 16.55 clear of the
    # line-B X-brace plane x 16.70, its head beam runs on to the girt G050 +3.70 (3.90 m, axial into the girt); W2-03 (x 14.81, 4.00 m) spans W1-17 -> corner;
    # W2-04 (y 112.5) wall stops at x 16.55 clear of rod VB009, head beam runs on to the girt G071 +3.70 (2.00 m)
    ph = steel.LIB['C100x50x20x2.3']; qp = 0.25                                       # interior partition lateral load kPa
    hw = {'R02': 3.70 - 1.00, 'R13': 3.60 - 1.00}
    hb = []
    for wid, rm, L_ in (('W2-01', 'R02', 4.00), ('W2-02', 'R02', 3.90), ('W2-03', 'R13', 4.00), ('W2-04', 'R13', 2.00)):
        w = qp * hw[rm] / 2; Mu = 1.6 * w * L_ ** 2 / 8; d = 5 * w * L_ ** 4 / (384 * E * ph['Ix'] * 1e-9)
        hb.append(dict(wall=wid, L=L_, w=round(w, 3), Mu=round(Mu, 2), R=round(1.6 * w * L_ / 2, 2), ur=round(max(Mu / steel.flex_C(ph, Fcf, False), d / (L_ / 240)), 3)))
    add(id='W2-HB', sec='C100x50x20x2.3', ur=max(h['ur'] for h in hb), n=4, length=round(sum(h['L'] for h in hb) / 4, 2), kgm=round(ph['kgm'], 2),
        what='คานหัวผนัง W2 วางนอน (ปีกตั้ง) บนรางบน C75: W2-01 W2-02 (R02 +3.70) W2-03 W2-04 (R13 +3.60) ช่วงระหว่างมุมผนังกับโครงสร้าง',
        note=' / '.join(f"{h['wall']} ช่วง {h['L']:.2f} ม. Mu {h['Mu']:.2f} kNm UR {h['ur']:.2f}" for h in hb) + f" (แรงด้านข้างผนัง {qp} kPa, φMn {steel.flex_C(ph, Fcf, False):.2f} kNm)", beams=hb)
    # R11-S03/S07 head-beam end connections (replace the R10 post W2-HP, which clashed with the line-B X-brace plane x 16.70):
    # W2-02 / W2-04 end: the wall stops at x 16.55, the head beam runs on through the brace plane to a cleat on the girt inner flange (+3.70);
    # at y 84.45 the CHS114 braces are at z 3.08 (VB001) / 4.32 (VB004), at y 112.5 the rods at z 1.82 (VB009) / 4.98 (VB010) -> clear.
    mb = {m['id']: m for m in P['members']}
    def zcut(mid, y):
        a, b = mb[mid]['p0'], mb[mid]['p1']; t = (y - a[1]) / (b[1] - a[1]); return a[2] + t * (b[2] - a[2])
    clr = dict(y84=dict(VB001=round(zcut('VB001', 84.45), 2), VB004=round(zcut('VB004', 84.45), 2), head=3.70, beam=[3.65, 3.70]),
               y112=dict(VB009=round(zcut('VB009', 112.5), 2), VB010=round(zcut('VB010', 112.5), 2), head=3.60, beam=[3.55, 3.60]))
    hv = 0.114 / 2 / math.cos(math.atan(3.9 / 3.45))                                  # half vertical extent of the CHS114 cut at a fixed y
    c84 = min(clr['y84']['beam'][0] - (clr['y84']['VB001'] + hv), (clr['y84']['VB004'] - hv) - clr['y84']['beam'][1])
    c112 = min(clr['y112']['beam'][0] - (clr['y112']['VB009'] + 0.012), (clr['y112']['VB010'] - 0.012) - clr['y112']['beam'][1])
    assert c84 >= 0.30 and c112 >= 0.30, (c84, c112)
    R2 = [h for h in hb if h['wall'] == 'W2-02'][0]['R']; R1 = [h for h in hb if h['wall'] == 'W2-01'][0]['R']; R4 = [h for h in hb if h['wall'] == 'W2-04'][0]['R']
    gr = P['ur']['GIRT']; pgr = steel.LIB[gr['sec']]
    Ms_g = float(re.search(r'Mu ([\d.]+)', [c for c in gr['checks'] if c[0].startswith('suction')][0][2]).group(1))
    Pn_g, kl_g = steel.comp_C(pgr, Fcf, 6880, 6880 / 2)
    Rg = max(R2, R4)                                                                   # whole head reaction into the girt as axial force
    ug = Rg / Pn_g + 8 / 9 * Ms_g / steel.flex_C(pgr, Fcf, False) if Rg / Pn_g >= 0.2 else Rg / (2 * Pn_g) + Ms_g / steel.flex_C(pgr, Fcf, False)
    phiB12 = min(phiVb, 0.75 * 2.4 * 12 * 2.3 * 400 / 1000)                           # M12 in the 2.3 mm head-beam flange (bearing governs)
    Mcl = R1 * 0.025; phiMcl = 0.9 * 245 * 100 * 5 ** 2 / 4 / 1e6                    # W2-01 cleat L50x50x5 x 100 leg bending, 25 mm lever
    ch_he = [('W2-02/04 cleat 2-M12 on girt', Rg / (2 * phiB12)), ('girt +3.70 axial + suction H1', ug), ('W2-01 2-M12 through CM_E bottom flange', R1 / (2 * phiB12)), ('W2-01 cleat L50x5', Mcl / phiMcl)]
    add(id='W2-HE', sec='L50x50x5 / PL8', ur=round(max(u for _, u in ch_he), 3), n=0, clr=clr, c84=round(c84, 2), c112=round(c112, 2),
        what='จุดยึดปลายคานหัวผนัง W2: W2-01 ใต้ปีกล่าง CM_E (+3.71) / W2-02 และ W2-04 ผนังหยุด x 16.55 คานหัวผนังวิ่งต่อถึง girt +3.70 แนว B (แทนเสา W2-HP เดิม)',
        note=f"W2-01: cleat L50x50x5 ยาว 100 มม. 2-M12 ผ่านปีกล่าง CM_E (ท้องคาน +3.71 หัวผนัง +3.70 เว้น 10 มม.) แรง {R1:.2f} kN / "
             f"W2-02 (+3.70) และ W2-04 (+3.60): คาน C100 วิ่งผ่านระนาบค้ำยัน x 16.70 ถึงปีกใน girt G050 / G071 cleat PL8 + 2-M12 แรง {Rg:.2f} kN ตามแกน girt: "
             f"ระยะพ้นค้ำยัน y 84.45 (VB001 z {clr['y84']['VB001']:.2f} / VB004 z {clr['y84']['VB004']:.2f}) ≥ {c84:.2f} ม. / y 112.50 (VB009 z {clr['y112']['VB009']:.2f} / VB010 z {clr['y112']['VB010']:.2f}) ≥ {c112:.2f} ม. / "
             f"girt +3.70 แรงตามแกน + ลมดูด Mu {Ms_g:.2f} kNm φPn {Pn_g:.1f} kN (KL/r {kl_g:.0f}) H1 UR {ug:.3f}",
        checks=[[k, round(u, 3)] for k, u in ch_he])
    # ---- S4 CW4 free-standing boulder block on slab S1 (150 mm, DB12@0.20 mid-depth): allowable foot loads + anchors
    # R11-S05: slab-on-grade flexure under a foot (Westergaard, k 30 MPa/m, E 4700 sqrt f'c, nu 0.15) added; rule revised to 12 kN / plate 300 / >= 0.70 m from edges and joints
    t = 150.0; d_ = t / 2; bp = 300.0; kq = 0.030; Ec = 4700 * math.sqrt(FC); nu = 0.15
    phiVp = 0.75 * 0.33 * math.sqrt(FC) * 4 * (bp + d_) * d_ / 1000
    Nfoot = 12.0; Nu_f = 1.6 * Nfoot; qfoot = Nfoot / (1.0 * 1.0)                   # service foot load spread over 1.0 x 1.0 m of slab on fill
    lrs = (Ec * t ** 3 / (12 * (1 - nu ** 2) * kq)) ** 0.25                            # radius of relative stiffness, mm
    a_eq = math.sqrt(bp * bp / math.pi); b_eq = math.sqrt(1.6 * a_eq ** 2 + t ** 2) - 0.675 * t if a_eq < 1.724 * t else a_eq
    sig_i = 0.316 * Nu_f * 1000 / t ** 2 * (4 * math.log10(lrs / b_eq) + 1.069)       # interior, MPa
    sig_e = 0.572 * Nu_f * 1000 / t ** 2 * (4 * math.log10(lrs / b_eq) + 0.359)       # free edge / unloaded joint (not permitted, for information)
    phi_ft = 0.60 * 0.42 * math.sqrt(FC)                                                # ACI 318-19 14.5.2.1 plain concrete (mesh at mid-depth ignored)
    edge_min = round(math.ceil(lrs / 1000 * 20) / 20, 2)                               # interior case holds >= l from edges / joints
    hef = 100.0; Nb = 7 * math.sqrt(FC) * hef ** 1.5 / 1000; phiNcb = 0.65 * Nb; Tall = 2.5
    Wsl = GAMMA_C * 0.15 * 1.0 * 1.0
    ch_cw = [('Westergaard interior', sig_i / phi_ft), ('punching', Nu_f / phiVp), ('soil', qfoot / QA_SOIL), ('anchor breakout', 1.6 * Tall / phiNcb), ('anchor uplift vs slab weight', Tall / (0.9 * Wsl))]
    add(id='CW4-S1', sec='slab 150', n=0, ur=round(max(u for _, u in ch_cw), 3),
        what='CW4 บล็อกโบลเดอร์อิสระ (งานบริษัทยิม) บนพื้น S1 หนา 0.15 ม.: แรงที่ขาที่ยอมให้',
        note=f"ขาละ ≤ {Nfoot:.0f} kN ใช้งาน แผ่นรองขา ≥ {bp:.0f}x{bp:.0f}x12 มม. ห่างขอบพื้น / รอยต่อตัด ≥ {edge_min:.2f} ม. ระยะขา ≥ 1.0 ม.: "
             f"ดัดพื้น Westergaard (k 30 MPa/ม. ℓ {lrs:.0f} มม. b {b_eq:.0f} มม.) กลางแผ่น σ {sig_i:.2f} / กำลัง {phi_ft:.2f} MPa (0.60 x 0.42 √f'c พื้นไม่เสริม) UR {sig_i / phi_ft:.2f} "
             f"[ขอบพื้น σ {sig_e:.2f} MPa UR {sig_e / phi_ft:.2f} ไม่อนุญาต] / เฉือนทะลุ Vu {Nu_f:.1f} / φVc {phiVp:.0f} kN / ดินใต้พื้น {qfoot:.0f} / {QA_SOIL:.0f} kPa / "
             f"แรงถอนต่อพุก ≤ {Tall:.1f} kN ใช้งาน (พุกเคมี M12 ฝัง {hef:.0f} มม. φNcb {phiNcb:.1f} kN, น้ำหนักพื้นรอบพุก 1 x 1 ม. {Wsl:.1f} kN) แรงราบต่อพุก ≤ 3.0 kN",
        N_all=Nfoot, T_all=Tall, plate=bp, edge_min=edge_min, sig_i=round(sig_i, 2), sig_e=round(sig_e, 2), phi_ft=round(phi_ft, 2), lrs=round(lrs), checks=[[k, round(u, 3)] for k, u in ch_cw])
    # ---- A1 RP1 retaining edge (outer edge x -6.84, ramp +1.00 .. +0.20, ground +0.20): cantilever L-wall, toe outward to x -7.04
    # R11-S02: NO passive resistance in front of the toe (the front collector trench x -7.75..-7.25, bottom ~-0.57, lies there): the heel is widened until
    # sliding FS >= 1.5 on base friction alone. R11-A07: GR1-R posts sit on local 200 mm pilasters (stem thickened outward 50 mm, 0.30 long) so the
    # PL10x120 plate has 40 mm cover. R11-S01: local footing thickening at the two Ø 150 sleeves of the ramp laterals (y 106.80 / 113.80).
    ka, gs, mu = 0.33, 18.0, 0.45
    zt, zg, zft, tf_, ts = 1.00, 0.20, -0.10, 0.25, 0.15
    qs = 4.0 + GAMMA_C * 0.15                                                       # ramp live 4 kPa + ramp slab 0.15
    H = zt - (zft - tf_); hs = zt - zft; toe = 0.20; xo = -6.84
    for B in [round(0.90 + 0.05 * i, 2) for i in range(20)]:
        heel = B - toe - ts
        Ws = GAMMA_C * ts * (zt + 0.10 - zft); Wf = GAMMA_C * B * tf_; Wh = gs * heel * (zt - 0.15 - zft); Wq = GAMMA_C * 0.15 * heel
        xs = toe + ts / 2; xf = B / 2; xh = toe + ts + heel / 2
        Pa1 = 0.5 * ka * gs * H ** 2; Pa2 = ka * qs * H
        Mo = Pa1 * H / 3 + Pa2 * H / 2; Mr = Ws * xs + Wf * xf + (Wh + Wq) * xh; W = Ws + Wf + Wh + Wq
        fs_o = Mr / Mo; fs_s = mu * W / (Pa1 + Pa2)                                  # friction only, no passive
        e = B / 2 - (Mr - Mo) / W; qmax = W / B * (1 + 6 * abs(e) / B) if abs(e) <= B / 6 else 2 * W / (3 * (B / 2 - e))
        if fs_o >= 1.5 and fs_s >= 1.5 and qmax <= QA_SOIL: break
    fs_p = (mu * W + 0.5 * 0.5 * 3.0 * gs * (zg - (zft - tf_)) ** 2) / (Pa1 + Pa2)    # for information: R10 basis with 1/2 passive
    Mst = 1.6 * (ka * gs * hs ** 3 / 6 + ka * qs * hs ** 2 / 2); ds = ts * 1000 - 40 - 6
    As = 1000 / 200 * 113.1; a_ = As * FYR / (0.85 * FC * 1000); phiMs = 0.9 * As * FYR * (ds - a_ / 2) / 1e6
    Vst = 1.6 * (0.5 * ka * gs * hs ** 2 + ka * qs * hs); phiVs = 0.75 * 0.17 * math.sqrt(FC) * 1000 * ds / 1000
    Mhe = 1.2 * (Wh + Wq) * heel / 2 + 1.2 * GAMMA_C * tf_ * heel ** 2 / 2; dh = tf_ * 1000 - 50 - 6; phiMh = 0.9 * As * FYR * (dh - a_ / 2) / 1e6
    Vhe = 1.2 * (Wh + Wq + GAMMA_C * tf_ * heel); phiVh = 0.75 * 0.17 * math.sqrt(FC) * 1000 * dh / 1000
    # sleeves: ramp laterals PVC Ø 100 (DP at x -4.60) -> collector x -7.50, crown below the ramp; invert at the toe = collector invert + 0.03
    ymid = (P['grid']['envelope']['y0'] + P['grid']['envelope']['y1']) / 2; il_c = lambda y: -0.35 - abs(y - ymid) / 200
    xt0 = xo - toe; xh0 = round(xt0 + B, 2); zb_t = -0.65; Lt = 0.80; slv = []
    for ysl in (106.80, 113.80):
        il_t = round(il_c(ysl) + 0.03, 2); zc_t = round(il_t + 0.05, 2)               # pipe invert / sleeve centre at the toe x -7.04, both fall 1:100 to the collector
        zc_h = round(zc_t + (xh0 - xt0) / 100, 2)
        top_c = zft - (zc_h + 0.08); bot_c = (zc_t - 0.08) - zb_t
        assert top_c >= 0.15 and bot_c >= 0.15, (ysl, top_c, bot_c)
        slv.append(dict(y=ysl, il_coll=round(il_c(ysl), 3), il_toe=il_t, zc_toe=zc_t, zc_heel=zc_h, top_cover=round(top_c, 2), bot_cover=round(bot_c, 2), y0=round(ysl - Lt / 2, 2), y1=round(ysl + Lt / 2, 2)))
    # footing at a sleeve: 0.80 strip, depth 0.55, net width 0.80 - 0.16, heel flexure / one-way shear re-checked per metre run
    dt = (zft - zb_t) * 1000 - 50 - 6; bnet = (Lt - 0.16) / Lt
    phiMt = 0.9 * As * bnet * FYR * (dt - a_ / 2) / 1e6; phiVt = 0.75 * 0.17 * math.sqrt(FC) * 1000 * bnet * dt / 1000
    # GR1-R post on the cast-in plate on the edge kerb: 0.75 kN/m at 1.10 above the ramp, posts <= 1.20, kerb +0.10
    Mpo = 1.6 * 0.75 * 1.20 * 1.00; Zp = (50 ** 3 - (50 - 2 * 3.2) ** 3) / 4; phiMpo = 0.9 * FY * Zp / 1e6
    Tbar = Mpo / 0.09 / 2; phiTbar = 0.9 * 113.1 * FYR / 1000
    tp_ = 200; cov_pl = (tp_ - 120) / 2                                               # pilaster thickness / side cover to the PL10x120
    Tcb = 2 * Tbar; Anc = (tp_ - 0) * (300 + 2 * 1.5 * 0) ; phiNcb2 = 0.70 * 0.65 * 7 * math.sqrt(FC) * 250 ** 1.5 / 1000      # 2 bars in tension, hooked 300 (embed 250), edge reduction 0.70
    ch_rp = [('พลิกคว่ำ FS ≥ 1.5', 1.5 / fs_o), ('เลื่อนไถล FS ≥ 1.5 (ไม่คิดแรงต้านด้านหน้า)', 1.5 / fs_s), ('แรงแบกดิน', qmax / QA_SOIL), ('ดัดผนัง', Mst / phiMs), ('เฉือนผนัง', Vst / phiVs),
             ('ดัดส้นฐาน', Mhe / phiMh), ('เฉือนส้นฐาน', Vhe / phiVh), ('ฐานที่ปลอก ดัด', Mhe / phiMt), ('ฐานที่ปลอก เฉือน', Vhe / phiVt), ('เสา GR1-R SHS50', Mpo / phiMpo),
             ('เหล็กยึดแผ่นฝัง DB12', Tbar / phiTbar), ('แผ่นฝังบนเสาเอ็น 200 คอนกรีตแตก', Tcb / phiNcb2)]
    prof = [(103.60, 1.10), (105.50, 1.10), (110.30, 0.70), (111.80, 0.70), (116.60, 0.30)]          # kerb top along the outer edge = ramp + 0.10
    out['rp1_edge'] = dict(x_face=xo, x_in=round(xo + ts, 2), toe_x=round(xt0, 2), heel_x=xh0, B=B, tf=tf_, ts=ts, z_ftop=zft, z_fbot=round(zft - tf_, 2),
                           kerb=round(zt + 0.10, 2), kerb_prof=prof, H=round(H, 2), hs=round(hs, 2), fs_o=round(fs_o, 2), fs_s=round(fs_s, 2), fs_p=round(fs_p, 2), q=round(qmax, 1),
                           sleeves=slv, thick_bot=zb_t, thick_len=Lt, pil=dict(t=tp_, out=0.05, L=0.30, cover=cov_pl),
                           bars_stem='DB12@0.20 แนวตั้งด้านดินถม + DB12@0.20 นอน', bars_fdn='DB12@0.20 บน-ล่าง ตามขวาง + 4-DB12 ตามยาว', plate='PL10x120x120 + 4-DB12 งอฉาก ยาว 300 มม. หล่อในเสาเอ็น 200',
                           trim='ปลอก PVC Ø 150 + เหล็กเสริมรอบปลอก 2-DB12 ยาว 1.00 บน/ล่าง สองข้าง + เหล็กยืนผนังเลื่อนหลบ ≤ 50 มม.')
    add(id='RP1-EW', sec='ค.ส.ล.', n=0, ur=round(max(u for _, u in ch_rp), 3), what=f'ผนังกันดินขอบทางลาด RP1 (x {xo:.2f}, y 103.60-116.60 และขอบเหนือชานพักบน y 103.60) สูงกันดินสูงสุด {zt - zg:.2f} ม.',
        note=f"ผนัง {ts * 1000:.0f} มม. x {xo:.2f}..{xo + ts:.2f} หลังขอบ = ผิวทางลาด + 0.10 (+1.10 ชานพักบน → +0.30 ที่ y 116.60) / ฐาน {B:.2f} x {tf_:.2f} ม. หลังฐาน {zft:+.2f} x {xt0:.2f}..{xh0:.2f} / "
             f"Ka {ka} γ {gs:.0f} q {qs:.1f} kPa: FS พลิก {fs_o:.2f} เลื่อน {fs_s:.2f} (μ {mu} เท่านั้น ไม่คิดแรงต้านด้านหน้า: หน้าฐานเป็นร่องท่อรวม / เดิม R10 ½ แรงต้าน {fs_p:.2f}) แรงแบก {qmax:.0f} / {QA_SOIL:.0f} kPa / ผนัง Mu {Mst:.2f} / φMn {phiMs:.1f} kNm/ม. / "
             f"ปลอก Ø 150 สองจุด y {slv[0]['y']:.2f} / {slv[1]['y']:.2f}: ฐานหนาเฉพาะที่ถึง {zb_t:+.2f} ยาว {Lt:.2f} ม. ศก.ปลอกที่ปลายนอก {slv[0]['zc_toe']:+.2f} / {slv[1]['zc_toe']:+.2f} ระยะหุ้มบน ≥ {min(s_['top_cover'] for s_ in slv):.2f} ล่าง ≥ {min(s_['bot_cover'] for s_ in slv):.2f} ม. ดัดฐานที่ปลอก Mu {Mhe:.2f} / φMn {phiMt:.1f} / "
             f"เสา GR1-R Mu {Mpo:.2f} / φMp {phiMpo:.2f} kNm บนเสาเอ็น {tp_} มม. (ยื่นออกด้านถนน 50 มม. ยาว 0.30 ม.) แผ่นฝัง PL10x120x120 ระยะหุ้มข้าง {cov_pl:.0f} มม. + 4-DB12 แรงดึง {Tbar:.1f} / {phiTbar:.1f} kN",
        checks=[[k, round(u, 3)] for k, u in ch_rp])
    # ---- R17-S6 RP1 bottom landing RP1-LB: slab on grade at +0.20 (site level, no retained height), x RX0..RX1 y 116.60-118.10 (A-101 / G-003 / A-502)
    rp_ = next(x for x in P['stairs'] if x['id'] == 'RP1'); bl_ = rp_.get('bottom_landing', [rp_['box'][0], rp_['box'][3], rp_['box'][2], rp_['box'][3] + 1.50])
    hlb = 0.15; Llb = round(bl_[2] - bl_[0], 2); wlb = 1.2 * (24 * hlb) + 1.6 * 4.0                  # simply supported across the width on subgrade loss (conservative), L 4 kPa
    Mlb = wlb * Llb ** 2 / 8; As_lb = 78.5 / 0.20; dlb = hlb / 2 * 1000; alb = As_lb * FYR / (0.85 * FC * 1000)
    phiMlb = 0.9 * As_lb * FYR * (dlb - alb / 2) / 1e6; Asmin_lb = 0.0018 * 1000 * hlb * 1000
    Vlb = wlb * Llb / 2; phiVlb = 0.75 * 0.17 * math.sqrt(FC) * 1000 * dlb / 1000
    ch_lb = [('ดัด (ช่วงเต็มกว้าง สมมุติดินทรุด)', Mlb / phiMlb), ('เฉือน', Vlb / phiVlb), ('As min 0.0018', Asmin_lb / As_lb)]
    out['rp1_landing'] = dict(box=[round(v, 2) for v in bl_], z=0.20, h=hlb, bars='DB10@0.20 สองทาง กลางความหนา', thick=dict(h=0.30, b=0.25),
                              edges=dict(street='ขอบนอก x %.2f คานขอบหนา 0.30 x 0.25 + 2-DB12' % bl_[0], north='ชน U-drain ข้างอาคาร (SN) รอยต่อ 12 มม. วัสดุยาแนว ไม่ยึด',
                                         south='ต่อปลายทางลาด y %.2f เดือย DB12@0.30 ยาว 0.60' % bl_[1], east='ชนขอบ PL1 / EW-E8 รอยต่อ 12 มม.'))
    add(id='RP1-LB', sec='ค.ส.ล.', n=0, ur=round(max(u for _, u in ch_lb), 3),
        what=f'ชานพักล่างทางลาด RP1 +0.20 x {bl_[0]:.2f}..{bl_[2]:.2f} y {bl_[1]:.2f}-{bl_[3]:.2f} ({Llb:.2f} x {bl_[3] - bl_[1]:.2f} ม.) พื้นวางบนดิน',
        note=f"พื้น ค.ส.ล. {hlb * 1000:.0f} มม. บนทรายรองพื้น 50 + ดินบดอัด 95 % DB10@0.20 สองทาง กลางความหนา / ขอบถนน x {bl_[0]:.2f} คานขอบ 0.25 x 0.30 + 2-DB12 / "
             f"ขอบเหนือ y {bl_[3]:.2f} ชนผนัง U-drain ข้างอาคาร รอยต่อ 12 มม. / ขอบใต้ต่อปลายทางลาด เดือย DB12@0.30 ยาว 0.60 / "
             f"wu {wlb:.2f} kPa ช่วง {Llb:.2f}: Mu {Mlb:.2f} / φMn {phiMlb:.1f} kNm/ม. Vu {Vlb:.1f} / φVc {phiVlb:.0f} kN/ม. / As {As_lb:.0f} ≥ {Asmin_lb:.0f} มม.²/ม.",
        checks=[[k, round(u, 3)] for k, u in ch_lb])
    # ---- R11-S04 stand-off cleats: Z150 chain grid 5-8 raised 50 mm so its top meets the PUR9 C200 top at grid 5 (top of purlin = rafter top + 0.200 on grids 4-8)
    so = 0.050; wu_z = 1.2 * (wD + sw) + 1.6 * wLr; Rz = 1.10 * wu_z * 6.60 * 1.0 + 0.0      # interior support of a 3-span chain (lap: both Z on one cleat)
    Hz = Rz * math.sin(math.radians(P['roof']['pitch_deg'])); ecl = so + 0.075             # down-slope component, lever to the bolt centroid
    Mcl_s = Hz * ecl; phiMcl_s = 0.9 * FY * 8 * 100 ** 2 / 4 / 1e6                          # cleat PL8 x 100 (along the rafter) strong axis
    Mcl_w = Rz * 0.0056; phiMcl_w = 0.9 * FY * 100 * 8 ** 2 / 4 / 1e6                       # bolted on one face: eccentricity t/2 + tw/2
    Wup = (1.6 * wW - 0.9 * (wD + sw)) * 1.10 * 6.60; phiWcl = 0.75 * 0.6 * 490 * 0.707 * 6 * 2 * 100 / 1000
    nlines = len({round(m['p0'][0], 2) for m in P['members'] if m['grp'] == 'PUR'}); nso = nlines * 4
    ch_so = [('cleat strong axis H x e', Mcl_s / phiMcl_s), ('cleat weak axis (one-face)', Mcl_w / phiMcl_w), ('weld FW6 2x100 uplift', Wup / phiWcl), ('2-M12 bearing', Rz / (2 * min(phiVb, phiBr)))]
    add(id='PUR-SO', sec='PL8x100x200', ur=round(max(u for _, u in ch_so), 3), n=0, nso=nso, so=so,
        what='cleat ยก (stand-off) แป Z150 ชุด grid 5-8 สูงขึ้น 50 มม. ให้หลังแปเสมอ PUR9 C200 ที่ grid 5',
        note=f"cleat PL8 กว้าง 100 สูง 200 (เดิม 150) เชื่อม FW6 สองข้างบนปีกบนจันทัน grid 5 6 7 8 ทุกแนวแป {nlines} แนว = {nso} ตัว / ท้องแป Z ยกพ้นปีกบนจันทัน {so * 1000:.0f} มม. / หลังแป = หลังจันทัน + 0.200 ทุกแนว (grid 4-8) / "
             f"R {Rz:.1f} kN แรงตามลาด {Hz:.2f} kN แขน {ecl * 1000:.0f} มม. / แรงยก {Wup:.1f} kN",
        checks=[[k, round(u, 3)] for k, u in ch_so])
    # ---- R11-S06 PUR9 bridging rows: diagonal anchor ties to the rafter at the free low end (court-edge purlin P067 x -1.80) and at the ridge pair
    # 5.88 / 6.12 (west slope 7 purlins vs east 8: unbalanced). Row force = max(gravity down-slope incl. C-section roll 0.10 (as the model SAG check),
    # 2 % of the sum of the braced bottom-flange forces in uplift (AISI S100 I6.4 / D3.2 style, no reduction)).
    xs9 = sorted({round(m['p0'][0], 2) for m in P['members'] if m['grp'] == 'PUR9' and abs(m['p0'][1] - 88.45) < 0.01 and abs(m['p1'][1] - 97.45) < 0.01})
    nW = len([x for x in xs9 if x <= P['grid']['ridge_x']]); nE = len([x for x in xs9 if x > P['grid']['ridge_x']])
    wu9 = 1.2 * (wD + po['kgm'] * g9) + 1.6 * wLr; trib9 = 1.10 * L9 / 3                     # interior reaction of a 3-span (rows at the third points)
    Pg = max(nW, nE) * wu9 * trib9 * (math.sin(math.radians(P['roof']['pitch_deg'])) + 0.10)
    Ff = c9['Mu'] / (po['h'] / 1000); Pu2 = 0.02 * Ff * max(nW, nE)
    Prow = max(Pg, Pu2)
    gl = [(-1.80, 1.48, 'ปลายล่าง (P067 x -1.80 → แนวแป x 1.48)'), (5.88, 2.95, 'สัน (5.88 → 2.95)'), (6.12, 9.06, 'สัน (6.12 → 9.06)')]       # over two purlin spaces: angle factor <= 1.45
    dia = []
    for xa, xb, nm in gl:
        Ld = math.hypot(xb - xa, 3.0); fd = Ld / abs(xb - xa); dia.append(dict(at=nm, x=[xa, xb], L=round(Ld, 2), f=round(fd, 2), T=round(Prow * fd, 1)))
    sg = P['ur']['SAG']; phiTs = float(re.search(r'φTn ([\d.]+)', sg['checks'][0][2]).group(1))
    Tmax = max(d_['T'] for d_ in dia); nrow = 2; nd = len(gl) * nrow
    add(id='PUR9-AS', sec=sg['sec'], ur=round(Tmax / phiTs, 3), n=nd, length=round(sum(d_['L'] for d_ in dia) / len(dia), 2), kgm=0.89, dia=dia, Prow=round(Prow, 1),
        what='เหล็กยึดทแยงปลายแถว bridging PUR9 ลงจันทัน grid 4 / 5 (ปลายล่างที่แปขอบคอร์ต P067 x -1.80 และคู่สัน 5.88 / 6.12) แถว y 91.45 / 94.45',
        note=f"แรงแถว = max(แรงตามลาด {Pg:.1f} kN ({max(nW, nE)} แป x {wu9:.2f} kN/ม. x {trib9:.2f} ม. x (sin5° + 0.10)), 2 % แรงปีก {Ff:.1f} kN x {max(nW, nE)} = {Pu2:.1f} kN) = {Prow:.1f} kN / "
             + ' / '.join(f"{d_['at']} ยาว {d_['L']:.2f} ม. แรง {d_['T']:.1f} kN" for d_ in dia) + f" / {sg['sec']} φTn {phiTs:.1f} kN / ตัวยึด: แผ่นยึด PL6 ที่ปีกบนจันทันข้าง cleat แป + น็อตคู่",
        checks=[['ทแยงสูงสุด', round(Tmax / phiTs, 3)]])
    # ---- R11-S08 purlin quantities incl. laps (for the S-701 schedule)
    pur_m = [m for m in P['members'] if m['grp'] == 'PUR']; n_lap = nlines * 4                  # interior rafters of the two chains: grids 2 3 / 6 7
    out['items'][[i for i, it in enumerate(out['items']) if it['id'] == 'PUR'][0]].update(n_lap=n_lap, L_lap=round(n_lap * 2 * lap, 1), L_cc=round(sum(m['L'] for m in pur_m), 1),
        n_bolt_lap=n_lap * 2 * 2, Se=round(pc['Se'] / 1e3, 1))
    sag_m = [m for m in P['members'] if m['grp'] == 'SAG' and abs(m['p0'][1] - 92.95) < 0.05]
    out['sag'] = dict(row_L=round(sum(m['L'] for m in sag_m), 2), n_add=len(sag_m), rows=len({round(m['p0'][1], 2) for m in P['members'] if m['grp'] == 'SAG'}) + 1, L_add=round(sum(m['L'] for m in sag_m), 2))
    # ---- R11-A10 / R12-S4 rear fence end post: free-standing, panel cantilevers over the rear U-drain to 50 mm short of the cladding (nothing fixed to the wall).
    # R12-S4: post moved so its footing face is >= 0.30 off the U-drain OUTER wall face (SN_calc storm ud_x, drain 0.30 + 2 x 0.10 walls);
    # footing top = yard slab top +0.20 (isolation joint), footing depth 0.80 below the yard; Broms short rigid free-head pile in sand:
    # Hu = 0.5 gamma b L^3 Kp / (e + L), e = load height above ground (wind resultant at fence mid-height), FS 1.5 on the factored load.
    snp = os.path.join(proj.CD, 'calc', 'SN_calc.json'); udx = json.load(open(snp))['storm']['ud_x'] if os.path.exists(snp) else 17.50
    bf, df = 0.40, 0.80; ud_out = udx + 0.15 + 0.10; xp_ = math.ceil((ud_out + 0.30 + bf / 2) * 20 - 1e-9) / 20
    qw = 0.60; sol = 0.30; hf = 1.80; xg_ = P['grid']['envelope']['x1'] + 0.05; Lc_ = xp_ - xg_; Lp = 2.50
    Ff_ = 1.6 * qw * sol * hf * (Lc_ + Lp / 2); Mf_ = Ff_ * hf / 2
    Tf_ = 1.6 * qw * sol * hf * Lc_ * (Lc_ / 2)                                                  # torsion from the cantilever panel
    Zp5 = (50 ** 3 - (50 - 2 * 2.3) ** 3) / 4; phiMf = 0.9 * FY * Zp5 / 1e6; phiTf = 0.9 * 0.6 * FY * 2 * (50 - 2.3) ** 2 * 2.3 / 1e6
    Kp = 3.0; ef = hf / 2; Hu = 0.5 * gs * bf * df ** 3 * Kp / (ef + df)                          # Broms short pile, cohesionless, free head
    ch_f = [('post SHS50x2.3 M + T', Mf_ / phiMf + Tf_ / phiTf), (f'footing {bf:.2f}x{bf:.2f}x{df:.2f} Broms lateral (FS 1.5)', Ff_ / (Hu / 1.5))]
    add(id='FN-EP', sec='SHS50x50x2.3', ur=round(max(u for _, u in ch_f), 3), n=0, x=xp_, Lc=round(Lc_, 2), ud_out=round(ud_out, 2), ftg=[bf, bf, df], ftg_top=0.20, embed=0.60, clr=round(xp_ - bf / 2 - ud_out, 2), Hu=round(Hu, 2),
        what=f'เสาปลายรั้วหลัง x {xp_:.2f} (2 ต้น y 67.58 / 117.63) แผงยื่นข้ามรางยู {Lc_:.2f} ม. หยุดห่างผนัง 50 มม. ไม่ยึดผนังอาคาร',
        note=f"ลม {qw} kPa x ความทึบ {sol} สูง {hf} ม. แผงยื่น {Lc_:.2f} + ครึ่งช่วง {Lp / 2:.2f} ม.: Fu {Ff_:.2f} kN Mu {Mf_:.2f} / φMp {phiMf:.2f} kNm + บิด {Tf_:.2f} / {phiTf:.2f} kNm / "
             f"ฐาน {bf:.2f} x {bf:.2f} ลึก {df:.2f} ม. หลังฐาน +0.20 (ขอบห่างผนังนอกรางยู x {ud_out:.2f} = {xp_ - bf / 2 - ud_out:.2f} ม.) Broms Hu = 0.5γbL³Kp/(e+L) = {Hu:.2f} kN (e {ef:.2f} Kp {Kp}) / FS 1.5",
        checks=[[k, round(u, 3)] for k, u in ch_f])
    # R12-S4: typical fence post (same method): SHS50 @ 2.50, wind on one 2.50 bay; footing 0.30 x 0.30 deepened 0.60 -> 0.80 (Broms with FS 1.5 needs it)
    bt, dt = 0.30, 0.80; Ft_ = 1.6 * qw * sol * hf * Lp; Mt_ = Ft_ * hf / 2; Hut = 0.5 * gs * bt * dt ** 3 * Kp / (ef + dt)
    ch_t = [('post SHS50x2.3 M', Mt_ / phiMf), (f'footing {bt:.2f}x{bt:.2f}x{dt:.2f} Broms lateral (FS 1.5)', Ft_ / (Hut / 1.5))]
    add(id='FN-P', sec='SHS50x50x2.3', ur=round(max(u for _, u in ch_t), 3), n=0, spacing=Lp, ftg=[bt, bt, dt], ftg_top=0.20, embed=0.50, Hu=round(Hut, 2),
        what=f'เสารั้วทั่วไป @ ≤ {Lp:.2f} ม. ฐาน {bt:.2f} x {bt:.2f} ลึก {dt:.2f} ม. หลังฐาน +0.20 เสาฝัง 0.50 ม.',
        note=f"ลม {qw} kPa x ความทึบ {sol} สูง {hf} ม. ช่วง {Lp:.2f} ม.: Fu {Ft_:.2f} kN Mu {Mt_:.2f} / φMp {phiMf:.2f} kNm / Broms Hu {Hut:.2f} kN (e {ef:.2f} Kp {Kp}) / FS 1.5 (ฐานลึก 0.60 ไม่ผ่าน: UR "
             f"{Ft_ / (0.5 * gs * bt * 0.60 ** 3 * Kp / (ef + 0.60) / 1.5):.2f})",
        checks=[[k, round(u, 3)] for k, u in ch_t])
    # R13-S3: rear double gate 3.00 m (x 19.40-22.40 at y 117.63, G-003): 2 leaves 1.50 x 1.80 hung on hinge posts FN-G (one per leaf, also the fence
    # end posts). Leaf D 0.30 kPa (frame + mesh / sheet), maintenance / child hanging 0.5 kN at the free end (L), wind on a SOLID leaf (sheet
    # cladding allowed) + half a mesh bay; leaf closed or held open: drop bolt into a ground keeper takes the free end in wind -> post gets half.
    def shs_zp(B, t_): return (B ** 3 - (B - 2 * t_) ** 3) / 4.0
    lv_ = lambda z: f'{z:+.2f}'
    gD, gB, gH, gq = 0.30, 1.50, 1.80, 0.50; Wl = gD * gB * gH; zc = 0.05 + gH / 2               # leaf weight kN, resultant height above the yard
    Mg_ = 1.2 * Wl * gB / 2 + 1.6 * gq * gB; Mg_w = 1.2 * Wl * gB / 2 + 0.5 * gq * gB              # in the leaf plane (hinge couple)
    Fw_ = 1.6 * qw * gH * (1.0 * gB / 2 + sol * Lp / 2); Mw_ = Fw_ * zc                            # normal to the leaf
    gp = shs(100, 4); Zg = shs_zp(100, 4); phiMg = 0.9 * FY * Zg / 1e6; Ig = (100 ** 4 - 92 ** 4) / 12
    Ms_ = Wl * gB / 2 + gq * gB; sag = Ms_ * 1e6 * gH * 1000 / (E * Ig) * gB * 1000                 # leaf tip sag from post rotation (couple over the post height), mm
    bg, dg = 0.50, 1.00; Hug = 0.5 * gs * bg * dg ** 3 * Kp / (zc + dg); Mug = 0.5 * gs * bg * dg ** 3 * Kp    # Broms short pile, free head; moment capacity about the toe
    ch_g = [('post SHS100x4 gravity 1.2D+1.6L', Mg_ / phiMg), ('post SHS100x4 biaxial 1.2D+1.6W+0.5L', (Mg_w + Mw_) / phiMg), ('leaf tip sag <= 10 mm', sag / 10.0),
            (f'footing {bg:.2f}x{bg:.2f}x{dg:.2f} Broms lateral (FS 1.5)', Fw_ / (Hug / 1.5)),
            ('footing overturning M about toe (FS 1.5)', math.hypot(Fw_ * (zc + dg), Mg_w) / (Mug / 1.5))]
    add(id='FN-G', sec='SHS100x100x4', ur=round(max(u for _, u in ch_g), 3), n=2, x=[19.40, 22.40], y=117.63, leaf=[gB, gH], ftg=[bg, bg, dg], ftg_top=0.20, embed=0.80, length=round(gH + 0.10 + 0.80, 2), kgm=round(gp['kgm'], 2),
        Hu=round(Hug, 2), sag=round(sag, 1), swing='เข้าด้านใน (ลานบริการ -y)',
        plugs=[[round((19.40 + 22.40) / 2, 2), 117.63], [19.40, round(117.63 - gB + 0.05, 2)], [22.40, round(117.63 - gB + 0.05, 2)]], plug=[0.30, 0.30, 0.30],
        plug_note='ปลอก GI Ø25 ยาว 0.15 ม. ฝังในก้อนคอนกรีต 0.30x0.30x0.30 หลัง +0.20 (เสมอลานหินคลุก) รูระบายน้ำก้นปลอก: กลางบาน (ปลอกปิด 2 ตัว ห่าง 0.10) 1 ก้อน + ตำแหน่งเปิด 90° 2 ก้อน',
        what='เสาประตูรั้วบานคู่ 3.00 ม. (x 19.40 / 22.40 ที่ y 117.63) เสาบานพับ SHS100x100x4 ฝัง 0.80 ในฐาน 0.50x0.50x1.00 หลังฐาน +0.20 / บานพับหนัก 2 ตัวต่อบาน / กลอนตก Ø16 + ปลอกรับพื้น (เปิด 90° และปิด) / กลอนกลางบาน',
        note=f"บาน {gB:.2f} x {gH:.2f} ม. น้ำหนัก {Wl:.2f} kN (0.30 kPa) เยื้อง {gB / 2:.2f} ม. + คนโหน {gq} kN ที่ปลายบาน: Mu {Mg_:.2f} kNm / ลมบานทึบ {qw} kPa ครึ่งบาน + ครึ่งช่วงรั้ว Fu {Fw_:.2f} kN Mu {Mw_:.2f} kNm "
             f"/ φMp {phiMg:.2f} kNm / ปลายบานตก {sag:.1f} มม. (≤ 10) / ฐาน Broms Hu {Hug:.2f} kN Mu ฐาน {Mug:.1f} kNm FS 1.5",
        checks=[[k, round(u, 3)] for k, u in ch_g])
    # R13-S4: deck exit sign on a guard post extension + fire extinguishers hung on guard posts (positions from calc/E_calc.json, data driven:
    # EX / FE with mount 'post'; the post = nearest MISC_HP guard post of that level). GR1-DS: extension SHS50x50x3.2 bolted to the OUTER face of the
    # guard post (2-M12 8.8 through bolts 0.40 apart, below the rail top) up to the sign top; conduit EMT 1/2" strapped to the post / extension.
    ep = os.path.join(proj.CD, 'calc', 'E_calc.json'); EC = json.load(open(ep)) if os.path.exists(ep) else {}
    hp_m = [m for m in P['members'] if m['grp'] == 'MISC_HP']; hpu = P['ur']['MISC_HP']
    def near_post(at, lev):
        zl = P['levels'][lev]['z']; c = [m for m in hp_m if zl - 0.5 < m['p0'][2] < zl + 0.2]
        return min(c, key=lambda m: math.hypot(m['p0'][0] - at[0], m['p0'][1] - at[1])) if c else None
    Zp50 = shs_zp(50, 3.2); phi50 = 0.9 * FY * Zp50 / 1e6; I50 = (50 ** 4 - 43.6 ** 4) / 12
    for ex in [e for e in EC.get('EX', []) if e.get('mount') == 'post']:
        m = near_post(ex['at'], ex['level']); zl = P['levels'][ex['level']]['z']; zb_, zr = m['p0'][2], zl + 1.10            # post base (beam top), rail top
        zt_ = ex['zt']; Lx = round(zt_ - (zr - 0.60), 2)                                       # extension from 0.60 below the rail top to the sign top
        As_ = 0.45 * ex['h']; Fs = 1.6 * qw * As_; Fe_ = 1.6 * qw * 0.05 * (zt_ - zr); Fm = 1.6 * 0.30     # sign 0.45 x h, extension above the rail, maintenance 0.30 kN at the sign
        zs = (ex['zb'] + zt_) / 2
        Msp = max(Fs * (zs - zr) + Fe_ * (zt_ - zr) / 2, Fm * (zs - zr))                       # at the top bolt (rail top level - 0.10 ~ rail top)
        Mb_g = hpu['checks'][0][2]; Mg0 = float(re.search(r'Mu ([\d.]+)', Mb_g).group(1))
        Mbase = max(Mg0, Fs * (zs - zb_) + Fe_ * ((zt_ + zr) / 2 - zb_) + 0.5 / 1.6 * Mg0, Fm * (zs - zb_))   # guard 1.6L / 1.6W + 0.5L / maintenance
        Tb = Msp / 0.40 + max(Fs + Fe_, Fm)                                                      # top bolt (couple over 0.40 + direct)
        phiTb = 0.75 * 620 * 84.3 / 1000; phiVb_ = 0.75 * 372 * 113.1 / 1000
        dl = (Fm / 1.6) * 1e3 * (zs - zb_) ** 3 * 1e9 / (3 * E * I50)                              # sign sway under the 0.30 kN maintenance load (service), mm
        ch_s = [('extension SHS50x3.2 at the bolts', Msp / phi50), ('guard post base (guard / wind + 0.5 guard / maintenance)', Mbase / phi50),
                ('2-M12 8.8 top bolt tension', Tb / phiTb), ('M12 shear (load along the rail)', Tb / phiVb_), ('sign sway <= h/60', dl / ((zs - zb_) * 1000 / 60))]
        add(id='GR1-DS', sec='SHS50x50x3.2', ur=round(max(u for _, u in ch_s), 3), n=1, length=Lx, kgm=4.5, post=m['id'], at=[round(m['p0'][0], 3), round(m['p0'][1], 3)], sign_at=ex['at'],
            z=[round(zr - 0.60, 2), round(zt_, 2)], zb=ex['zb'], zt=zt_, zr=round(zr, 2), zbase=round(zb_, 2), ckt=ex.get('ckt'), ckt_label=ex.get('ckt_label'), route_desc=ex.get('route_desc'), kind=ex.get('dir', ''), h=ex['h'],
            what=f"ป้ายทางออกลาน ({ex.get('dir', '')}) บนเสาราว {m['id']} ({m['p0'][0]:.2f}, {m['p0'][1]:.2f}): เสาต่อ SHS50x50x3.2 ยาว {Lx:.2f} ม. ประกบผิวนอกเสาราว {lv_(zr - 0.60)} ถึง {lv_(zt_)} สลัก 2-M12 8.8 ห่าง 0.40 / ป้ายใต้ {lv_(ex['zb'])}",
            note=f"ป้าย 0.45 x {ex['h']:.2f} ม. ลม {qw} kPa Fu {Fs:.2f} kN + เสาต่อ {Fe_:.2f} kN / บำรุงรักษา 0.30 kN ที่ป้าย (1.6) / Mu ที่สลัก {Msp:.2f} / φMp {phi50:.2f} kNm / "
                 f"เสาราวที่ฐาน Mu {Mbase:.2f} kNm (ราว {Mg0:.2f}) / สลักบน T {Tb:.2f} kN / ท่อ EMT 1/2\" รัดเสา @ 0.50 วงจร {ex.get('ckt_label') or 'ดู E-402'}",
            checks=[[k, round(u, 3)] for k, u in ch_s])
    fes = []
    for fe in [f for f in EC.get('FE', []) if f.get('mount') == 'post']:
        m = near_post(fe['at'], fe['level'])
        if m is None: continue
        fes.append(dict(at=fe['at'], level=fe['level'], z=fe['z'], kind=fe.get('kind', ''), post=m['id'], post_at=[round(m['p0'][0], 3), round(m['p0'][1], 3)], post_sec=m.get('sec', hpu['sec'])))
    if fes:
        Wfe = 1.6 * 2.0 * 0.075; e_fe = 0.10; Mfe = Wfe * e_fe                                    # 4 kg ABC gross ~7.5 kg, x2 handling impact, 100 mm off the post face
        Nclamp = 5.0; slip = 2 * 2 * Nclamp * 0.30                                                # 2 U-bolts M8 snug (5 kN each), 2 legs, friction 0.30
        Tub = Mfe / 0.15 / 2; phiT8 = 0.75 * 620 * 36.6 / 1000                                    # top U-bolt couple over 0.15
        ch_fe = [('clamp slip', Wfe / slip), ('U-bolt M8 tension', Tub / phiT8), ('guard post (FE moment negligible vs guard)', (hpu['ur'] * phi50 + Mfe) / phi50)]
        add(id='GR1-FE', sec='PL5 hook + 2 U-bolt M8', ur=round(max(u for _, u in ch_fe), 3), n=len(fes), fes=fes,
            what='ขอแขวนถังดับเพลิงบนเสาราวกันตก: แผ่นขอ PL5x50 ยาว 150 + ประกับรัด U-bolt M8 2 ตัว (ไม่เชื่อม ไม่เจาะเสา) ' + ' / '.join(f"{f['post']} ({f['post_at'][0]:.2f}, {f['post_at'][1]:.2f}) {f['level']}" for f in fes),
            note=f"ถัง {fes[0]['kind']} มวลรวม ≈ 7.5 กก. x 2 (กระแทก) Wu {Wfe:.2f} kN เยื้อง {e_fe:.2f} ม. / U-bolt M8 แรงรัด 5 kN ต่อตัว μ 0.30 กันลื่น {slip:.1f} kN / ขอแขวน +1.00 จากพื้น ยอดถัง ≤ 1.50 ม. (เสาราวสูง 1.10)",
            checks=[[k, round(u, 3)] for k, u in ch_fe])
    for it in out['items']:                                        # drawings carry no phi glyph
        for kk in ('note', 'what'):
            if isinstance(it.get(kk), str): it[kk] = it[kk].replace('φ', 'กำลัง ')
    return out

def stair_items(out):
    """R15 follow-up S2: front-stair handrails, GR-ST barrier and the ST2 north GR1-W as built members (S-701/702 schedule, S-402 details 4-6)."""
    SF = out['stairs_front']; it = out['r10']['items']
    po = [(st['id'], p_) for st in SF for p_ in st['handrail_anchor']['posts']]
    hp = [p_ for _, p_ in po if p_['role'] == 'H']; gp = [p_ for _, p_ in po if p_['role'] != 'H']
    sus = lambda D_, t_: round(math.pi * (D_ - t_) * t_ * 7.93e-3, 2)
    if hp:
        hs_ = sorted({i_ for i_, p_ in po if p_['role'] == 'H'})
        it.append(dict(id='HR-ST', what='เสาราวจับบันไดหน้า ' + ' '.join(hs_) + ' (ทุกแนวราวจับที่ไม่อยู่บนราวกั้น) SUS304 บน PL10x150x150 + 4-M10 A4-70 พุกเคมี hef 80 กลางลูกนอนขั้นล่าง-บนสุด',
                       sec='SUS304 Ø60.5x3.0', ur=max(p_['ur'] for p_ in hp), n=len(hp), length=round(max(p_['h'] for p_ in hp) + 0.01, 2), kgm=sus(60.5, 3.0),
                       note=f"ราวจับ 0.89 kN ที่ปลายยื่น + บิด / Mu {max(p_['Mu'] for p_ in hp):.2f} kNm ระยะพุกถึงจมูก {hp[0]['ca'][0]} มม. / S-501 รูป 2"))
    rc = [st['handrail_anchor']['rail_chk'] for st in SF]; nl = sum(len(st['handrail_anchor']['lines_y']) for st in SF)
    Lr = round(sum(rc[0]['ext']) + rc[0]['span'] + 0.0, 2)
    hb_ = next((st['handrail_anchor'] for st in SF if st['handrail_anchor'].get('rail_clear_infill')), None)
    it.append(dict(id='HR-ST-R', what='ราวจับบันไดหน้า Ø 40 สูง 0.90 จากแนวจมูก ปลายยื่น 0.30 เลยลูกตั้งบน-ล่าง (A-502)' + (f" / ขายึด Ø 16 ศก.-ศก. {hb_['rail_off']} ห่างซี่ {hb_['rail_clear_infill']}" if hb_ else ''), sec='SUS304 Ø40x3.0',
                   ur=max(max(r_['ur'], r_['ur_bracket']) for r_ in rc), n=nl, length=Lr, kgm=sus(40.0, 3.0),
                   note=f"ช่วงเสา {rc[0]['span']:.2f} / ปลายยื่นจากเสา {max(rc[0]['ext']):.2f} ม. แรงจุด 0.89 kN ที่ปลาย Mu {rc[0]['Mu']:.2f} / {rc[0]['phiMp']:.2f} kNm"))
    for st in SF:
        g = st.get('barrier')
        if not g: continue
        it.append(dict(id='GR-ST', what=f"เสาราวกั้น {g['id']} {st['id']} (ขอบทางเดิน y {g['walk'][0]:.2f} / {g['walk'][1]:.2f} + ปิดข้าง y {' / '.join(f'{v:.2f}' for v in (g['post_y_s'], g.get('post_y_n')) if v)}) รับราวจับด้วย บน PL10x150x150 + 4-M10 A4-70 พุกเคมี hef 100",
                       sec='SUS304 Ø60.5x3.9', ur=max(p_['ur'] for p_ in gp), n=len(gp), length=round(max(p_['h'] for p_ in gp) + 0.01, 2), kgm=sus(60.5, 3.9),
                       note=f"ราวกันตก 1.0 kN / 0.75 kN/ม. ที่ +1.10 Mu {max(p_['Mu'] for p_ in gp):.2f} kNm / breakout ขอบจมูก {min(p_['ca'][0] for p_ in gp)} ข้างผนัง {min(p_['ca'][1] for p_ in gp)} / S-501 รูป 2"))
        it.append(dict(id='GR-ST-R', what=f"ราวบน + ราวล่าง {g['id']} (ล่าง +0.10 จากจมูก) ขอบทางเดินเอียง + ปิดข้างแนวราบถึงผนัง PL1-R", sec='SUS304 Ø42.7x2.0',
                       ur=round(max(u for k, u in g['checks'] if k.startswith('top rail')), 3), n=2, length=round(g['rails_L'] / 2, 2), kgm=sus(42.7, 2.0),
                       note=f"Mu {g['Mu_rail']:.2f} / {g['phiMp_rail']:.2f} kNm (ช่วงเอียง / ปิดข้าง / ยื่นถึงผนัง ≤ {max(abs(g['post_y_s'] - st['box'][1]), abs(st['box'][3] - (g.get('post_y_n') or g['walk'][1]))):.2f})"))
        it.append(dict(id='GR-ST-I', what=f"ซี่ราว {g['id']} @ 110 (ช่องว่าง ≤ 94)", sec='SUS304 Ø16', ur=round(max(u for k, u in g['checks'] if k.startswith('bar')), 3),
                       n=g['n_bars'], length=g['bar_L'], kgm=1.58, note='แรง 0.22 kN กลางซี่'))
        it.append(dict(id='GR-ST-E', what=f"ปลาย {g['id']} ที่ผนัง PL1-R 100: {g['end']}", sec='FB40x8 SUS + 1-M10 A4-70', ur=g['ur_end'], n=g['n_end'], length=1.0, kgm=2.54,
                       note=f"ยึดตำแหน่งเท่านั้น (รูยาวแนวราบ) แรงราวลงเสา / แบบ A แผ่น + 2-M10 พุกที่ผิวผนัง: {g['rejected']['note']} / S-501 รูป 3"))
    for st in SF:
        g = st.get('guard_n')
        if not g: continue
        it.append(dict(id='GR1-W-N', what=f"{g['id']} {st['id']} เหนือ y {g['y']:.2f} x {g['x'][0]:.2f}..{g['x'][1]:.2f}: เสา x {' / '.join(f'{v:.2f}' for v in g['posts_x'])} ติดข้างผนัง SW-N ด้านบันได {g['plate']} {g['anchors']}",
                       sec='SHS50x50x3.2', ur=g['ur'], n=len(g['posts_x']), length=g['length'], kgm=4.55,
                       note=f"แบบ A (แผ่นบนหลังผนัง 150) ระยะขอบ 25: {g['rejected']['note']} / ราว {g['rail']} / S-501 รูป 4"))

def run():
    P = proj.load()
    f = f4(P)
    fd = foundations(P, f)
    steel = []
    for k, v in P['ur'].items():
        steel.append(dict(group=k, sec=v['sec'], ur=v['ur'], note=v.get('note', ''), gov=(max(v['checks'], key=lambda c: c[1])[0] if v.get('checks') else '')))
    # seismic screening (กฎกระทรวง 2564: สงขลา = บริเวณเฝ้าระวัง [ตรวจยืนยัน]): light steel shed, compare V = Cs W (Cs 0.05 upper bound zone 1) with the factored wind shear
    Ws = sum(m['kg'] for m in P['members']) * 9.81 / 1000
    W = Ws + 0.30 * 1090 + (4.6 + 0.25 * 5.0) * P['areas_boq']['mezz'] + 1.5 * P['areas_boq']['deck']
    Vw_t = 0.469 * 1.3 * 1.6 * 49.5 * 11.5; Vw_l = 0.469 * 1.3 * 1.6 * 21.7 * 12.0
    out_seis = dict(W=round(W), V=round(0.05 * W), Vw_t=round(Vw_t), Vw_l=round(Vw_l))
    out = dict(steel=steel, f4=f, fdn=fd, seismic=out_seis, r10=r10(P))
    out['slab_cores'] = slab_cores_r28(P)                                                   # R28-S2
    out.update(s2=fd['s2'], court_slab=fd['court_slab'], tree_ring=fd['tree_ring'],          # R14: top-level keys read by the A / SN sheets
               court_edge=fd['court_edge'], planter_kerb=fd['planter_kerb'])                  # R15-S2: court / planter edge along x -5.59 (A-101 A-502 A-702 D10)
    out.update(stairs_front=fd['stairs_front'], walk_ends=fd['walk_ends'], brace_gb2a=fd['brace_gb2a'])   # R15 follow-up: ST1 ST2 / walkway ends / VB011 VB013 (A-101 A-502)
    stair_items(out)
    # anchor / base plate list
    out['bases'] = [dict(id=c['id'], at=c['at'], note=c['note'], plate=c.get('spec', {}).get('plate'), anchors=c.get('spec', {}).get('anchors'),
                         ur=max(x[1] for x in c['checks'])) for c in P['conn']['connections'] if c['type'] in ('BPF', 'BPP')]
    c5 = [i for i in f['items'] if i['id'] == 'CM_C5'][0]; c39m = [c for c in P['conn']['connections'] if c['id'] == 'BPP-039'][0]
    pl39 = {x[0]: x[1] for x in c39m['checks']}['plate']
    out['bases'].append(dict(id='BPP-C5', at=[16.22, 97.45, -0.2], note='base F4 post CM_C5 (SHS100x100x6) on the B/5 F3 cap beside BPP-002, inside the combined pedestal PED-B5', plate='PL16x200x200', anchors='4-M20 SS400, embed 300 mm',
                             ur=round(pl39 * c5['Nu'] / c39m['forces']['Pu_max'], 3)))
    # BPP-039 (C039) carries the F4 extension too: Pu 214 -> f4_col_Nu_max. Plate bending ~ P/t^2, bearing ~ P -> PL20x200x200
    for b in out['bases']:
        if b['id'] == 'BPP-039':
            c = [c for c in P['conn']['connections'] if c['id'] == 'BPP-039'][0]; k = f['f4_col_Nu_max'] / c['forces']['Pu_max']
            chk = {x[0]: x[1] for x in c['checks']}
            b['plate'] = 'PL20x200x200'; b['ur'] = round(max(chk['plate'] * k * (16 / 20) ** 2, chk['concrete bearing'] * k), 3)
            b['note'] = (b.get('note') or '') + f' / C039 รับ F4: Pu {f["f4_col_Nu_max"]:.0f} kN → PL20 (เดิม PL16 UR {chk["plate"]:.3f} x {k:.2f} x (16/20)^2)'
    os.makedirs(os.path.join(proj.CD, 'calc'), exist_ok=True)
    json.dump(out, open(os.path.join(proj.CD, 'calc', 'S_calc.json'), 'w'), ensure_ascii=False, indent=1)
    write_md(out)
    P['S'] = out
    return out

def write_md(o):
    L = ['# รายการคำนวณโครงสร้าง (สรุป) Active Space Hat Yai eco lean', '',
         'มาตรฐาน: AISC 360-16 LRFD (วสท. 011038), ACI 318-19 (วสท.), มยผ. 1311-50 แรงลม, กฎกระทรวงฉบับที่ 6 (2527) น้ำหนักบรรทุกจร', '',
         '## 1. โครงเหล็ก (จาก structure/out_eco ออกแบบแล้ว)', '', '| กลุ่ม | หน้าตัด | UR | กรณีควบคุม |', '|---|---|---|---|']
    for s in o['steel']: L.append(f"| {s['group']} | {s['sec']} | {s['ur']:.3f} | {s['gov']} |")
    L += ['', '## 2. ส่วนขยายชั้นลอย F4 (ใหม่)', '', o['f4']['basis'], '', '| รหัส | รายการ | หน้าตัด | UR | หมายเหตุ |', '|---|---|---|---|---|']
    for i in o['f4']['items']: L.append(f"| {i['id']} | {i['what']} | {i['sec']} | {i['ur']:.3f} | {i.get('note', '')} Mu {i.get('Mu', '-')} φMn {i.get('phiMn', '-')} |")
    fd = o['fdn']
    L += ['', '## 3. ฐานราก', '', fd['basis'], '', '| ฐาน | เข็ม | ฐานราก L×B×D (ม.) | จำนวน | แรงต่อเข็มสูงสุด (kN) | ต่ำสุด | UR เข็ม | UR ฐาน | เหล็กเสริม |', '|---|---|---|---|---|---|---|---|---|']
    for t in fd['types']: L.append(f"| {t['mark']} | {t['piles']} | {t['cap'][0]:.2f}×{t['cap'][1]:.2f}×{t['cap'][2]:.2f} | {t['count']} | {t['pile_max']} | {t['pile_min']} | {t['ur_pile']:.3f} | {t['design']['ur']:.3f} | {t['design']['bars']} |")
    L += ['', '| ฐานแผ่ | ขนาด (ม.) | จำนวน | UR แรงแบก |', '|---|---|---|---|']
    for i, p in enumerate(fd['pads']): L.append(f"| P{i + 1} | {p['size'][0]:.2f}×{p['size'][1]:.2f}×{p['size'][2]:.2f} | {p['count']} | {p['ur']:.3f} |")
    L += ['', '| ตอม่อ | ขนาด (มม.) | จำนวน | เหล็ก |', '|---|---|---|---|']
    for p in fd['pedestals']: L.append(f"| {p['size'][0]}×{p['size'][1]} | {p['count']} | {p['bars']} |")
    L += ['', '| คานคอดิน | b×h | เหล็ก | Mu/φMn | Vu/φVc | UR |', '|---|---|---|---|---|---|']
    for g in fd['grade_beams']: L.append(f"| {g['id']} | {g['b']}×{g['h']} | {g['bars']} {g['stirrups']} | {g['Mu']}/{g['phiMn']} | {g['Vu']}/{g['phiVc']} | {g['ur']:.3f} |")
    L += ['', 'ปลายเหล็กคานคอดินในตอม่อเสาโครง (R19-S1, ACI 318-19 25.4.3 / 25.4.4): เหล็กที่ชนเอว/ปีกเสาเหล็กงอฉาก 90° ห่างเหล็ก 25 มม. ไม่ผ่านตอม่อ', '',
          '| ตอม่อ | เสา | คาน | ฝั่ง | เหล็ก | ระยะ มม. | ldh/ldt มม. | ปลาย | UR |', '|---|---|---|---|---|---|---|---|---|']
    for r_ in fd['ped_hooks']:
        L.append(f"| {r_['ped']} | {r_['col']} {r_['sec']} | {r_['beam']} | {r_['side']} | {r_['n']}-{r_['bar']} {r_['lab']} | {r_['avail'] if r_['avail'] else '-'} | {r_['ldh'] or '-'} | {dict(head='หัวสมอ', crank='ผ่าน').get(r_['anch'], 'งอฉาก')}"
                 + (f" ดัด {r_['crank']}" if r_['crank'] else '') + f" | {r_['ur']:.3f} |")
    L += ['', fd['gb1_end']['note']]
    A = fd['anchors']                                                                   # R23-S1..S3
    L += ['', f"สลักยึดฐานเสา ฝั่งคอนกรีต (R23, ACI 318-19 บทที่ 17, f'c {FC:.0f}): {A['note']} / Tu ต่อสลักจาก connections.json (f'c {FC_CONN:.0f}) คูณอัตราส่วน DG1 ที่ f'c {FC:.0f} ≤ {A['rT_max']:.3f}", '',
          "| ฐาน | สลัก | hef | Tu/สลัก kN | Tu กลุ่มฝั่งดึง kN | φNp หัว 17.6.3.2.1 | UR | ตอม่อ | เหล็กยืน DB16 ใน 0.5hef (W/E) | ต้องการ | เพิ่ม hairpin | φ0.75 As fy kN | UR | ปลายล่าง (c/c มม.) | ใต้/บนระนาบแตก มม. (ldh หรือ ldt/ld) | งอ ψr 1.6 ได้ W/E | breakout อ้างอิง ฐานราก / ตอม่อ (hef') UR |",
          '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for r in A['bpf']:
        L.append(f"| {r['id']} | {r['anchors']} | {r['hef']} | {r['Tb']} | {r['Tg']} | {r['phiNp']} | {r['ur_pull']:.3f} | {r['ped'][0]}x{r['ped'][1]} {r['nb']}-DB16 | "
                 + '/'.join(str(q['n']) for q in r['sides']) + f" | {r['n_req']} | {r['hairpins']} | {r['phiAs_fy']} | {r['ur_ar']:.3f} | {dict(head='หัวสมอ', hook='งอฉาก')[r['end']]} ({r['s_cc']:.0f}) | {r['below_min']}/{r['above_min']} ({r['l_req']}/{r['ld']}) | "
                 + '/'.join(str(q['n_hook16']) for q in r['sides']) + " | "
                 f"{r['brk_cap']['ur']:.2f} / {r['brk_ped']['ur']:.2f} ({r['brk_ped']['hef']}) |")
    L += ['', f"ปลายล่างเหล็กยืน (R25-S1): งอฉาก ψr 1.0 (ldh {A['ldh']}) เฉพาะระยะศูนย์ ≥ 6db = 96 (ตาราง 25.4.3.2 ไม่มีปลอกรัดขอ) / {' '.join(A['head_ids'])} ด้าน 600 ระยะ 81 < 6db: ขอ ψr 1.6 ldh {A['ldh16r']} > ใต้ระนาบแตก "
              f"จึงใช้หัวสมอ DB16 (S33 / headed ปลายตอม่อ) ldt 25.4.4.2 ψp 1.6 ψo 1.0 ψe 1.0 = {A['ldt16']} ≤ ใต้ {A['below_head']} (วัดถึงผิวรับแรงหัว 12 เหนือปลายเหล็ก) ระยะว่าง 65 ≥ 3db / งอ {A['below_hook']} ≥ {A['ldh']}"]
    L += ['', 'breakout 17.6.2 (φ 0.70 ไม่นับเหล็ก) แสดงอ้างอิงเท่านั้น: ไม่ผ่าน จึงออกแบบด้วย anchor reinforcement 17.5.2.1(a) (ไม่ต้องตรวจ breakout) / ตอม่อ = หน้าตอม่อเป็นขอบ ใช้ hef ลด 17.6.2.1.2',
          '', '| ฐาน | shear lug | Vu kN | φBn (0.65·0.85·fc·w·100) kN | UR f\'c 24 | UR เดิม f\'c 28 | ช่องฝัง ยาว x กว้าง x ลึก มม. |', '|---|---|---|---|---|---|---|']
    for r in A['lug']: L.append(f"| {r['id']} | {r['lug']} | {r['Vu']} | {r['phiBn']} | {r['ur']:.3f} | {r['ur28']:.3f} | {r['pocket'][0]}x{r['pocket'][1]}x{r['pocket'][2]} |")
    tm = A['topmat']; L += ['', f"ช่อง lug กับเหล็กบนฐานราก (R24-S2): {tm['bars']} ที่ {tm['z'][0]:+.3f} / {tm['z'][1]:+.3f} อยู่ในช่อง {tm['pocket'][0]:+.2f}..{tm['pocket'][1]:+.2f} → {tm['rule']} "
                            f"(เลื่อน ≤ {tm['n_shift']} เส้นต่อทิศ ห่างผิวช่อง {tm['clear']} ระยะเฉพาะที่ {tm['gap_max']} ≤ {tm['gap_lim']} ≤ ระยะสูงสุด {tm['s_max']} มม. / As ต่อความกว้างฐานรากไม่ลด)"]
    g = A['bpp_gov']; k = A['bpp_brk']
    L += ['', f"BPP {A['bpp_n']} ฐาน สลักงอปลาย 4d (17.6.3.2.2, eh 4da, ψc,P 1.0, φ 0.70): สูงสุด {g['id']} M{g['d']} Tu {g['Tb']} / φNp {g['phiNp']} kN UR {g['ur_pull']:.3f} / "
          f"breakout กลุ่ม 4 ตัว สูงสุด {k['id']} hef {k['hef']} UR {k['ur']:.3f} / แรงแบกคอนกรีตที่ f'c {FC:.0f} UR ≤ {A['bpp_ur_brg']:.3f}"]
    tb_ = fd['court_tb']; L += ['', f"TB-C (R12-A1 หลุมต้นไม้คอร์ต Ø {tb_['d']:.2f} ศก. {tuple(tb_['tree'])}): GB2 x {tb_['x']:.2f} ตัดที่ y {tb_['y'][0]:.2f} / {tb_['y'][1]:.2f} ห่างหลุม {min(tb_['clr']):.3f} / GB2 แนว A ห่างหลุม {tb_['clr_A']:.3f} ม. / "
                                + ' / '.join(f'{k} {u:.3f}' for k, u in tb_['checks'])]
    s = fd['slab']; L += ['', f"พื้น slab on grade {s['t']} ม. {s['mesh']} UR {s['ur']:.3f} ({s['note']})", '']
    q = fd['s2']; L += [f"S2 ทางเดินหน้า: หนา {q['t']:.2f} ท้อง {q['soffit']:+.2f} หลัง {q['top']:+.2f} {q['rebar']} {q['extent_txt']} / " + ' / '.join(f'{k} {u:.3f}' for k, u in q['checks']), '']
    q = fd['court_slab']; L += [f"S3 พื้นคอร์ต: {q['note']} / {q['joint']} / " + ' / '.join(f'{k} {u:.3f}' for k, u in q['checks']), '']
    q = fd['tree_ring']; L += [f"TR-C วงแหวนหลุมต้นไม้: {q['note']} / {q['rebar']} {q['links']} / " + ' / '.join(f'{k} {u:.3f}' for k, u in q['checks']), '']
    q = fd['ped_c']; L += [f"PED-C ตอม่อเสามุมคอร์ต BPP-043 / BPP-045: {q['note']} / {q['bars']} / {q['ubar']}", '']
    q = fd['court_tb']; L += [f"GB2 A แรงบิด (R14-S1): เขต {q['zone_from']} y {q['zone'][0]:.2f}-{q['zone'][1]:.2f} ปลอกเข้าตอม่อ y {q['tie_zone'][0]:.2f}-{q['tie_zone'][1]:.2f} ({q['tie_n']} ปลอก) / 4-DB12 ยาว {q['Al_L']:.2f} ม. y {q['Al_y'][0]:.2f}-{q['Al_y'][1]:.2f} งอฉากในตอม่อ / {q['hook_txt']} / "
                              + ' / '.join(f"{c['grid']} ตอม่อ {c['size'][0]}x{c['size'][1]} Mu {c['Mu']} / φMn {c['phiMn']}" for c in q['peds']) + f" / TB-C เหล็กบน {q['tb_top']} ldh {q['ldh']} ≤ {q['l_av']}", '']
    q = fd['court_edge']; L += [f"EW ผนังกันดินขอบหน้า (R15-S2): {q['note']} / {q['footing']} / คอร์ต {q['rebar']['court']} / กระบะ {q['rebar']['planter']} / ส้น {q['rebar']['heel']} / "
                               f"GR1-W {q['gr1w_anchor']['plate']} {q['gr1w_anchor']['anchors']} UR {q['gr1w_anchor']['ur']:.2f} / ปลอกท่อลง {len(q['dp_sleeves'])} จุด / " + ' / '.join(f'{k} {u:.3f}' for k, u in q['checks']), '']
    q = fd['s2']; L += [f"S2 รอยต่อ: {q['joint']} / {q['dep_txt']}", '']
    for q in fd['stairs_front']:
        L += [f"{q['id']} บันไดหน้า (R15 ติดตาม): {q['note']} / {q['rebar']} / ST-T {q['footing']['bars']} q {q['footing']['q']} kPa / {q['gb2a']['note']} {q['gb2a']['bars']} Mu {q['gb2a']['Mu']} / φMn {q['gb2a']['phiMn']} / {q['top']['note']} / "
              + ' / '.join(sd['desc'] + f" UR {sd['ur']:.3f}" for sd in q['sides']) + f" / ราวจับ {q['handrail_anchor']['post']} {q['handrail_anchor']['plate']} {q['handrail_anchor']['anchors']} / "
              + (q['headroom']['note'] + ' / ' if q['headroom'] else '') + ' / '.join(f'{k} {u:.3f}' for k, u in q['checks']), '']
        L += [f"  เสา {p_['role']} ({p_['x']:.2f}, {p_['y']:.2f}) {p_['sec']} hef {p_['hef']:.0f} Mu {p_['Mu']} Tu {p_['Tu']} kNm ระยะพุกถึงจมูก/ข้าง {p_['ca']} มม. UR {p_['ur']:.3f}: "
              + ' / '.join(f'{k} {u:.3f}' for k, u in p_['checks']) for p_ in q['handrail_anchor']['posts']] + ['']
        for g in (q.get('barrier'), q.get('guard_n')):
            if g: L += [f"  {g['id']}: {g['note']} / " + ' / '.join(f'{k} {u:.3f}' for k, u in g['checks']) + f" / ไม่ใช้: {g['rejected']['desc']} {g['rejected']['note']}", '']
    for q in fd['walk_ends']: L += [f"{q['id']} ปลายทางเดิน: {q['note']} / {q['bars']} / " + ' / '.join(f'{k} {u:.3f}' for k, u in q['checks']), '']
    L += [f"ค้ำยันแนว A กับ GB2 A: {fd['brace_gb2a']['note']}", '']
    q = fd['court_slab']['levels']; L += [f"S3 ระดับ (R15): {q['falls_desc']}", '']
    q = fd['tree_ring']; L += [f"TR-C ใต้วงแหวน: {q['pit_wall']} / {q['under_ring']['fill']} / {q['under_ring']['excav']}", '']
    sc = o.get('slab_cores')
    if sc:                                                                              # R28-S2
        L += ['## 3a. ช่องเจาะพื้นชั้นลอย R21 สำหรับกล่องเต้ารับพื้น FB (R28-S2, ตำแหน่งจาก E_calc.json)', '', sc['note'], '',
              '| ช่อง | ศก. (x, y) | ช่วง deck (ตง x) | ห่างตง | ห่างปีกเหล็ก | ห่างขอบพื้น | ห่างช่องอื่น | Mu kNm | กำลังแถบสุทธิ kNm | Vu / กำลัง kN | UR | การตรวจ |', '|---|---|---|---|---|---|---|---|---|---|---|---|']
        for q in sc['cores']:
            L.append(f"| {q['tag']} | ({q['at'][0]:.2f}, {q['at'][1]:.2f}) | {q['span'][0]:.2f}-{q['span'][1]:.2f} ({q['Ls']:.2f}) | {q['a_s']:.2f} | {q['steel_clr']:.2f} ({q['steel']}) | {q['edge_clr']} | {q['spacing']:.2f} | "
                     f"{q['Mu']} | {q['phiMn_net']} | {q['Vu']} / {q['phiVc']} | {q['ur']:.3f} | " + ' / '.join(f'{k} {u:.3f}' for k, u in q['checks']) + ' |')
        L += ['', f"เหล็กเสริมรอบช่อง: {sc['trim']} (As {sc['As_trim']} ≥ ตะแกรงที่ถูกตัด {sc['As_cut']} มม.2 ต่อทิศ) / {sc['sleeve']}", '']
    L += ['## 4. รายการเพิ่มรอบ R10 (ชิ้นส่วน / รายละเอียดนอกโมเดล)', '', '| รหัส | รายการ | หน้าตัด | UR | หมายเหตุ |', '|---|---|---|---|---|']
    for i in o['r10']['items']: L.append(f"| {i['id']} | {i['what']} | {i['sec']} | {i['ur']:.3f} | {i.get('note', '')} |")
    L.append('')
    open(os.path.join(proj.CD, 'calc', 'S_calc.md'), 'w').write('\n'.join(L))

if __name__ == '__main__':
    o = run()
    for i in o['f4']['items']: print(i['id'], i['sec'], i['ur'])
    for t in o['fdn']['types']: print(t['mark'], t['piles'], t['cap'], t['count'], t['pile_max'], t['ur_pile'], t['design']['ur'], t['design']['bars'])
    for p in o['fdn']['pads']: print('pad', p['size'], p['count'], p['ur'])
    for p in o['fdn']['pedestals']: print('ped', p['size'], p['count'])
    for g in o['fdn']['grade_beams']: print(g['id'], g['bars'], g['ur'])
    print('slab', o['fdn']['slab']['ur'])
    print('max steel UR', max(s['ur'] for s in o['steel']))
    for i in o['r10']['items']: print('R10', i['id'], i['sec'], i['ur'])
    print('RP1', o['r10']['rp1_edge'])
