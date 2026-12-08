"""Structural calcs for the CD set.
1. Steel: collects every member group UR from structure/out_eco (already designed by AISC 360-16 LRFD) -> schedule.
2. F4 co-working extension over the women's room (new steel, not in out_eco): joists, edge beam y 101.95, grid 5 beam upsize, columns.
3. Foundations: pile loads per footing, cap flexure / punching / one-way shear, pedestal (encasement) sizes from the base plates,
   pads on soil, grade beams, slab on grade.
Writes calc/S_calc.json + calc/S_calc.md. No prices."""
import sys; sys.dont_write_bytecode = True
import os, json, math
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
def f4(P):
    b = P['calc_s']['basis']['loads']
    D = 2.6 + 1.0 + 1.0; L = 5.0                      # kPa, same basis as the existing mezz (calc.json basis)
    wD_s = 0.30                                         # joist self weight kN/m allowance
    xs = [10.66, 12.57, 14.49, 16.30]; y0, y1 = P['gy']['5'], 101.95
    Lj = y1 - y0
    out = dict(basis=f'floor D {D} kPa (deck slab 2.6 + finish/MEP 1.0 + partitions 1.0), L {L} kPa, 1.2D+1.6L, L/360 live, L/240 total', items=[])
    trib = {x: ((xs[i + 1] - x if i + 1 < len(xs) else 16.81 - x) + (x - xs[i - 1] if i > 0 else 0)) / 2 for i, x in enumerate(xs)}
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
    Mu5, Ra5 = mmax(Rs_south + R_int_u, Rs_south + R_int_u, 1.2 * 0.5, 5.84)
    Mu5 = max(Mu5, float(ex['checks'][0][2].split('Mu ')[1].split(' ')[0]))
    s5, ur5 = pick_beam(Mu5, Ra5, lambda s: 0.0, Lb=a1)
    out['items'].append(dict(id='CM_N4', what='คานแนว grid 5 (x 10.66 - เสา B/5) เพิ่มขนาดจาก ' + ex['sec'], sec=s5['name'], span=5.84, Mu=round(Mu5, 1), phiMn=round(flex(s5, a1), 1),
                             Vu=round(Ra5, 1), ur=round(ur5, 3), n=1, length=5.84, kgm=round(s5['kgm'], 1), was=ex['sec']))
    # added reaction on portal column B/5 (MF_LO_MEZZ_COL)
    dN = (R_int_u * (a1 + a2)) / 5.84
    mc = P['ur']['MF_LO_MEZZ_COL']; txt = mc['checks'][0][2]
    import re
    m = re.search(r'Nu (-?[\d.]+) kN / φPn ([\d.]+)', txt)
    Nu0, phiPn = float(m.group(1)), float(m.group(2))
    ur_c = mc['ur'] + (dN * 0.5 / phiPn if (Nu0 + dN) / phiPn < 0.2 else dN / phiPn)
    out['items'].append(dict(id='MF_LO_MEZZ_COL+', what='เสาโครงหลัก B/5 รับแรงเพิ่มจากคาน grid 5', sec=mc['sec'], ur=round(ur_c, 3), note=f'ΔNu {dN:.0f} kN (1.2D+1.6L), H1-1 จาก UR เดิม {mc["ur"]}', n=0))
    # columns of the edge beam
    Nu_c = Ra + R_edge_u
    col = shs(100, 6); Lc = 4.2 - 1.0 - 0.0
    Fe = math.pi ** 2 * E / (Lc * 1000 / col['r']) ** 2; Fcr = (0.658 ** (FY / Fe)) * FY if FY / Fe <= 2.25 else 0.877 * Fe
    phiPn = 0.9 * Fcr * col['A'] / 1000
    out['items'].append(dict(id='CM_C4', what='เสาส่วนขยาย SHS ที่ (10.66, 101.95) และ (16.30, 101.95)', sec=col['name'], Nu=round(Nu_c, 1), phiPn=round(phiPn, 1),
                             ur=round(Nu_c / phiPn + 0.05, 3), n=2, length=round(Lc, 2), kgm=round(col['kgm'], 1), note='+0.05 สำหรับ eccentricity ของจุดต่อคาน (shear tab 100 มม.)'))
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
    Tt = Mp / 0.20                                                                 # tie force: lever arm ~ 0.20 m (BH150 joist, conservative)
    phiTt = 0.9 * FY * 60 * 8 / 1000
    jm = []
    for g in ('CM_J', 'BR_J'):
        u = P['ur'][g]; ms = re.findall(r'Mu ([\d.]+) / φMn ([\d.]+)', ' '.join(str(c[2]) for c in u.get('checks', [])))
        jm.append((g, max(float(y) for x, y in ms), u['ur']))
    urj = max(max(ur0, Mp / phiM) for g, phiM, ur0 in jm)
    out['items'].append(dict(id='GR1-5J', what='จุดต่อเสา GR1-5 กับปลายตง: แผ่นยึดบน PL60x8 เชื่อมข้ามปีกคานกริด 5 ถึงปีกบนตง + แผ่นค้ำปีกล่าง PL8 ในคาน (โมเมนต์ปลายตงเป็นลบ ไม่เพิ่มโมเมนต์บวกกลางช่วง)',
                             sec='PL60x8', Tu=round(Tt, 1), phiTn=round(phiTt, 1), ur=round(max(Tt / phiTt, urj), 3), n=len(xs),
                             note='ตง ' + ' / '.join(f'{g} Mu ปลาย {Mp:.2f} / φMn {phiM:.1f}' for g, phiM, ur0 in jm) + ' / เชื่อม FW6 รอบแผ่นยึด'))
    # vertical self-weight of the guard (0.30 kN/m D) on the grid-5 edge beams
    for g, L_, how in (('BR_B', 4.17, 'simple'), ('CM_K', 2.34, 'cant')):
        u = P['ur'][g]; ms = re.findall(r'Mu ([\d.]+) / φMn ([\d.]+)', ' '.join(str(c[2]) for c in u.get('checks', [])))
        Mu0, phiM = max(((float(x), float(y)) for x, y in ms), key=lambda q: q[0] / q[1])
        dM = 1.2 * 0.30 * L_ ** 2 / (8 if how == 'simple' else 2)
        out['items'].append(dict(id=g + '+GR', what=('คาน B062 ขอบสะพานกริด 5' if g == 'BR_B' else 'คาน B059/B060 กริด 5') + ' รับน้ำหนักราวกันตก (แนวดิ่ง)', sec=u['sec'], Mu=round(Mu0 + dM, 1), phiMn=phiM,
                                 ur=round((Mu0 + dM) / phiM, 3), n=0, note=f'ΔMu {dM:.2f} kNm (ราว 0.30 kN/m) บวก Mu วิกฤตของกลุ่ม (ปลอดภัย) / แรงราวแนวราบลงตง ไม่บิดคาน'))
    # GR1-F4: F4 edge y 101.95 from the model end post x 14.81 to the wall x 16.81: new post on the CM_C4 cap at x 16.30, rail cantilevers 0.51 to the wall (gap <= 0.10)
    trib = (16.30 - 14.81) / 2 + 0.51; Mf = hl * trib * hpost
    col_items = [i for i in out['items'] if i['id'] == 'CM_C4']
    ci = col_items[0]; colz = shs(100, 6); phiMc = 0.9 * FY * shs_zp(100, 6) / 1e6
    pr = ci['Nu'] / ci['phiPn']; urc = pr + 8 / 9 * Mf / phiMc if pr >= 0.2 else pr / 2 + Mf / phiMc
    out['items'].append(dict(id='GR1-F4', what='ราวกันตกขอบส่วนขยาย F4 แนว y 101.95 x 14.81-16.81: เสา SHS75x75x3.2 บนแผ่นหัวเสา CM_C4 (x 16.30) ราวยื่นถึงผนัง 0.51 ม. ต่อปลายราวกับเสาเดิม x 14.81',
                             sec='SHS75x75x3.2', Mu=round(Mf, 2), phiMn=round(phiMp, 2), ur=round(max(Mf / phiMp, urc), 3), n=1, length=hpost,
                             note=f'เสา CM_C4 SHS100x6 รับ N+M: Pr/Pc {pr:.2f} + M {Mf:.2f}/{phiMc:.1f} → UR {urc:.2f} / เสาเดิม x 14.81 รับช่วงเพิ่ม M {hl * (1.03 / 2 + 0.745) * hpost:.2f} / φMn 2.32 kNm'))
    hp = P['ur']['MISC_HP']
    out['items'].append(dict(id='GR1-D', what='ราวกันตกลานต่อเพิ่ม แนว x -1.35 y 68.10-69.70 (หน้าผนังปีน CW3): เสา SHS50x50x3.2 2 ต้น (y 68.10 68.90) เหมือน MISC_HP ราวบน +7.40',
                             sec=hp['sec'], ur=hp['ur'], n=2, length=1.24, note='เหมือน MISC_HP ในโมเดล ระยะเสา ≤ 1.20: ' + (hp['checks'][0][2] if hp.get('checks') else '')))
    # connections of the F4 addition + added guards (not in the model connections.json): AISC 360-16 J3 / J2, bolts 8.8 threads included
    def vb(d): return 0.75 * 0.45 * 800 * math.pi * d * d / 4 / 1000           # φRnv per bolt, single shear, kN
    def wld(L_mm, a_mm=6, n=2): return 0.75 * 0.6 * 490 * 0.707 * a_mm * L_mm * n / 1000
    def brg(d, t_): return 0.75 * 2.4 * d * t_ * 400 / 1000
    it_ = {i['id']: i for i in out['items']}
    cs = []
    for cid, what, Vu, nb, d, tp, Lw in (('F4C-1', 'CM_N4 → ปีกเสาโครงหลัก B/5 (แผ่นตั้ง shear tab PL10 เชื่อมปีกเสา)', it_['CM_N4']['Vu'], 3, 20, 10, 230),
                                       ('F4C-2', 'CM_E4 → CM_C4 (แผ่นตั้ง PL10 เชื่อมบนแผ่นหัวเสา)', it_['CM_E4']['Vu'], 2, 16, 10, 160),
                                       ('F4C-3', 'CM_J4 → CM_N4 / CM_E4 (แผ่นตั้ง PL8 เชื่อมเอวคาน + แผ่นค้ำ)', it_['CM_J4']['Vu'], 2, 16, 8, 160)):
        cap_ = min(nb * vb(d), nb * brg(d, tp), wld(Lw))
        cs.append(dict(id=cid, what=what, Vu=Vu, spec=f'{nb}-M{d} 8.8 / PL{tp} / FW6 สองข้าง ยาว {Lw} มม.', phiRn=round(cap_, 1), ur=round(Vu / cap_, 3)))
    Nc = it_['CM_C4']['Nu']; Ab = 200 * 200; fp = Nc * 1000 / Ab
    cs.append(dict(id='F4C-4', what='แผ่นหัวเสา CM_C4 PL12x200x200 รับคาน CM_E4 + เสาราว GR1-F4', Vu=Nc, spec='PL12x200x200 เชื่อมรอบ FW6 / 4-M16 8.8 ยึดปีกล่างคาน',
               phiRn=round(0.65 * 0.85 * 24 * Ab / 1000, 1), ur=round(max(Nc / (wld(4 * 100, 6, 1)), 0.1), 3)))
    Mp5 = it_['GR1-5']['Mu']; Tb = Mp5 / 0.11 / 2; phiT = 0.75 * 600 * 84.3 / 1000
    cs.append(dict(id='GRB-1', what='ฐานเสาราว GR1-5 / GR1-F4 / GR1-D: แผ่นฐาน PL10x150x150 ยึดปีกบนคาน/ตง 4-M12 8.8 + แผ่นค้ำใต้ปีก', Vu=round(Tb, 1),
               spec='PL10x150x150 / 4-M12 8.8 ระยะ 110 มม. / เสาเชื่อมรอบ FW5', phiRn=round(phiT, 1), ur=round(Tb / phiT, 3)))
    out['conn'] = cs
    out['guard'] = dict(line='y 101.95: เสาเดิมถึง x 14.81 + GR1-F4 ถึงผนัง x 16.81 / grid 5: GR1-5', spec='ราวกันตก MISC_HR/HP/HI ตามแบบชั้นลอยเดิม สูง 1.10 ม.')
    return out

# ------------------------------------------------------------------ foundations
CAPS = {}
def size_caps(P):
    """Start from fdn.CAPS; lengthen a main cap (pile pitch along the frame plane) in 0.1 m steps until every pile <= QA and >= -QT."""
    import fdn
    CAPS.clear(); CAPS.update({k: list(v) for k, v in fdn.CAPS.items()})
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

def cap_design(n, L, B, D, arm, Pu_pile, col_b, col_h):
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
    return dict(d=round(d), bars=f'{nb}-DB16 ทางยาว ล่าง, DB16@0.20 ทางสั้น ล่าง ({nt} เส้น), DB12@0.20 บน 2 ทาง',
                ur=max(c[1] for c in checks), checks=checks, nb=nb, nt=nt)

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
            sec_ = [c['forces']['Pu_max'] for c in P['conn']['connections'] if c['id'] in [f['base'] for f in fs if f['kind'] != 'main']]
            if sec_: pm = max(pm, (max(sec_) / 1.45 + GAMMA_C * L * B * D) / n)     # deck / secondary columns on the same cap type
        else:
            Pu = max(([c['forces']['Pu_max'] for c in P['conn']['connections'] if c['id'] in [f['base'] for f in fs]] or [0]))
            if t['mark'] and n == 1: Pu = max(Pu, f4res['col_service_kN'] * 1.45)
            pm = (Pu / 1.45 + GAMMA_C * L * B * D) / n; pmin = 0.0
            colh = colb = 200
        cd = cap_design(n, L, B, D, arm, pm * 1.5, colb, colh)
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
        for s in (0.6, 0.7, 0.8, 0.9, 1.0, 1.2):
            Dp = 0.4 if s <= 0.7 else 0.5
            W = GAMMA_C * s * s * Dp; q = (Ns + W) / (s * s)
            upl = (W + GAMMA_C * 0.25 * 0.5 * 3.0) / (1.5 * Tu) if Tu > 0 else 9
            if q <= QA_SOIL and upl >= 1.0: break
        key = (s, Dp); pads.setdefault(key, []).append(dict(base=c['id'], note=c['note'], N=round(Ns, 1), q=round(q, 1), ur=round(q / QA_SOIL, 3)))
    # CF1: combined pad 1.40 x 0.80 x 0.50 under BPP-009 (x -1.40) + BPP-017 (x -2.10) on grid 1, centre x -1.70
    cc = [c for c in P['conn']['connections'] if c['id'] in ('BPP-009', 'BPP-017')]
    L1, B1, D1 = 1.40, 0.80, 0.50; W1 = GAMMA_C * L1 * B1 * D1
    Ns1 = sum(c['forces']['Pu_max'] for c in cc) / 1.45; Nu1 = sum(c['forces']['Pu_max'] for c in cc)
    Tu1 = max(-c['forces'].get('Pu_min', 0) for c in cc)
    q1 = (Ns1 + W1) / (L1 * B1); upl1 = (0.9 * (W1 + GAMMA_C * 0.25 * 0.5 * 3.0)) / Tu1 if Tu1 > 0 else 9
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
        z = f.get('z', -0.2)
        k = (a, b)
        peds.setdefault(k, []).append(f['base'])
        f['ped'] = [a, b]
    for k, v in sorted(peds.items(), key=lambda kv: -kv[0][0] * kv[0][1]):
        As = 0.01 * k[0] * k[1]; nb = max(4, math.ceil(As / 201) // 2 * 2)
        out['pedestals'].append(dict(size=list(k), count=len(v), bars=f'{nb}-DB16 ปลอก RB9@0.15', bases=v,
                                     note='ตอม่อหุ้มแผ่นฐาน 100 มม. ทุกด้าน + หุ้มเสาเหล็กถึงใต้พื้น (กันสนิมในดิน), As 1 %'))
    # grade beams: GB1 0.25x0.50 ties / slab edge (span 6.9 on caps), GB2 perimeter retaining the fill 0.80 m
    for gid, b_, h_, span, wD, wL, lat in (('GB1', 0.25, 0.50, 6.9, 3.6 + 0.5 * 4.6, 0.5 * 5.0, 0.0), ('GB2', 0.25, 0.80, 6.9, 1.5 + 0.5 * 4.6, 0.5 * 5.0, 0.33 * 18 * 0.8 ** 2 / 2)):
        sw = GAMMA_C * b_ * h_
        wu = 1.2 * (wD + sw) + 1.6 * wL; Mu = wu * span ** 2 / 10; Vu = wu * span / 2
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
                                       ur=round(max(Mu / phiMn, Vu / phiVc, Tu / phiTn), 3), Mlat=round(Mlat, 2), Tu=round(Tu, 1), phiTn=round(phiTn, 1),
                                       use=f'คานยึดรั้งฐาน แนวโครง / แนวกระจก: ช่วงระหว่างฐาน ≤ 6.9 ม. ตรวจดัด / แนวกริด 2-7 ยาว 21.7 ม. วางบนดินถมบดอัด 95% ตลอดแนว ไม่มีช่วงลอย ตรวจแรงดึงอัด 10% แรงเสา {Tu:.0f} / {phiTn:.0f} kN' if gid == 'GB1' else 'คานขอบพื้นยก (กันดินถม 0.80 ม.) แนว A, B, grid 1, grid 8 และขอบทางเดินหน้า x -4.00'))
    # slab on grade 150 with DB12@0.20 at mid depth: shrinkage + 5 kPa on compacted fill (k 30 MPa/m) - check As >= 0.0018 bh and point load 12 kN (auto-belay base)
    As = 565; Asmin = 0.0018 * 1000 * 150
    t = 150; P_ = 1.6 * 12.0; Rad = 0.10
    phiVc = 0.75 * 0.33 * math.sqrt(FC) * (2 * math.pi * (Rad * 1000 + t / 2)) * (t / 2) / 1000
    out['slab'] = dict(t=0.15, mesh='DB12@0.20 กลางความหนา', As=As, Asmin=round(Asmin), ur=round(max(Asmin / As, P_ / phiVc), 3),
                       note='พื้นวางบนดินถมบดอัด รับ 5 kPa + จุดยึด auto-belay 12 kN; เหล็กเสริมกันแตกร้าว ≥ 0.0018bh', checks=[['As min', round(Asmin / As, 3)], ['punching จุดโหลด 12 kN', round(P_ / phiVc, 3)]])
    return out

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
    out = dict(steel=steel, f4=f, fdn=fd, seismic=out_seis)
    # anchor / base plate list
    out['bases'] = [dict(id=c['id'], at=c['at'], note=c['note'], plate=c.get('spec', {}).get('plate'), anchors=c.get('spec', {}).get('anchors'),
                         ur=max(x[1] for x in c['checks'])) for c in P['conn']['connections'] if c['type'] in ('BPF', 'BPP')]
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
    s = fd['slab']; L += ['', f"พื้น slab on grade {s['t']} ม. {s['mesh']} UR {s['ur']:.3f} ({s['note']})", '']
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
