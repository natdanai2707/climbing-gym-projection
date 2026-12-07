# Phase 3: loads, analysis and member sizing (AISC 360-16 LRFD, Direct Analysis Method for the portal frames).
# Reads out/layout.json (geometry), picks the lightest catalogue section per design group that passes strength,
# deflection, drift and vibration, writes out/sizes.json (consumed by layout.py) and out/calc.json (report data).
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import paths
import json, math, os, itertools
import numpy as np
from steel import *
from frame2d import Frame

D = paths.OUT
LAY = json.load(open(os.path.join(D, 'layout.json')))
MEM = LAY['members']
g9 = 9.81e-3                                    # kg -> kN
ECO = paths.ECO
# lean study options (PLAN=eco): env overrides, defaults = recommended eco set
OPT = dict(FRAME=os.environ.get('FRAME', 'rolled'),      # rolled | built (welded plate I, S-2000 shop)
           BASE_HI=os.environ.get('BASE_HI', 'fixed'),   # fixed | pinned (high zone, grids 1-4)
           LL_CM=float(os.environ.get('LL_CM', '5.0')),  # co-working + walkway live load kPa
           PUR=os.environ.get('PUR', 'C'),               # C (simple, 2 sag rows) | Z (lapped continuous, 1 sag row)
           PUR_SP=float(os.environ.get('PUR_SP', '1.175')),
           BD=os.environ.get('BD', 'girder'),            # girder (no column in the fall zone) | col (2 columns at the fall-zone edge)
           BD_FLOOR=os.environ.get('BD_FLOOR', 'composite'),  # composite 120 | light (ply/board on joists)
           TF=float(os.environ.get('TF', '1.2')),
           ULIM=float(os.environ.get('ULIM', '0.95' if paths.ECO else '1.0')))
FY = 245.0; FU = 400.0; FY_CF = 245.0; FY_STK = 235.0; FY_ROD = 235.0; FU_ROD = 380.0

# ================================================================ design basis
BASIS = dict(
    method='AISC 360-16 LRFD; portal frames by the Direct Analysis Method (2nd-order P-Delta, 0.8EI/0.8EA, notional 0.002Yi, K=1)',
    combos=['1.4D', '1.2D+1.6L+0.5Lr', '1.2D+1.6Lr+0.5L', '1.2D+1.6W+0.5L+0.5Lr', '0.9D+1.6W'],
    wind='มยผ. 1311-50 simplified procedure: Songkhla group 4A, V50 = 25 m/s, TF = 1.2, Iw = 1.0, terrain A (open, conservative). '
         'q = 0.5*1.25*V^2*TF = 0.469 kPa; Ce = (z/10)^0.2 >= 0.9; low-rise CpCg: wall 0.75 / -0.55, roof -1.3 / -0.7, side wall -0.7; '
         'internal CpiCgi +0.3 / -0.3. 50-year wind with load factor 1.6.',
    loads=dict(roof_SDL='sheet + insulation 0.15 kPa, MEP + lighting hung 0.20 kPa, purlins by section', roof_Lr='0.30 kPa (กฎกระทรวง) + 1.0 kN point on purlins',
               floor_SDL='composite slab 120 mm on metal deck 2.6 kPa, finish + ceiling + MEP 1.0 kPa, partitions co-working 1.0 kPa',
               floor_L='5.0 kPa (gym, mezz, front L2, stairs, bridge); guard 0.75 kN/m at +1.1',
               climbing='wall DL 0.5 kPa of face; protection point 8 kN/lane; top anchor 12 kN/lane; auto-belay 12 kN/device; climber 1 kN/lane; '
                        'global: 1 of 2 adjacent lanes active (3 of 5 rear lanes); climbing loads factored as L (1.6)'),
    serviceability='beams L/360 live, L/240 total; cantilevers 2L/360; purlins/girts L/180; rafters L/240 Lr; climbing-zone drift H/200, low zone H/150 (1.0W, full EI)',
    vibration='AISC DG11 walking: co-working / front L2 ap/g <= 0.5 %; bouldering deck ap/g <= 1.5 % and fn >= 9 Hz (target)',
    materials='SS400 Fy 245 (hot-rolled H, plates), TIS 1228 SSC400 Fy 245 (lipped C), STKR400 Fy 245 (SHS), STK400 Fy 235 (CHS), SR24 rods Fy 235 / Fu 380')

q = 0.5 * 1.25 * 25 ** 2 * OPT['TF'] / 1000           # kPa
Ce = lambda z: max(0.9, (z / 10) ** 0.2)
qh_hi, qh_lo = q * Ce(15.95), q * Ce(8.0)
CPI = 0.3

ZB = -0.20                               # top of pedestal (main columns, wind posts)
GY = [67.75, 74.65, 81.55, 88.45, 97.45, 104.05, 110.65, 117.25]
XR = 6.0; SL = math.tan(math.radians(5))
tos = lambda x, E: E + (10.84 - abs(x - XR)) * SL
XFA, XFB = -4.98, 17.00
PLAN = [(66.1, -3.99, -1.99), (74.9, -3.99, -1.99), (80.9, -3.24, -1.24), (82.4, -3.24, -1.24), (88.4, -2.09, -0.09),
        (97.62, -2.09, -0.09), (103.62, -3.24, -1.24), (105.12, -3.24, -1.24), (111.12, -3.99, -1.99), (119.1, -3.99, -1.99)]
xe = lambda y: float(np.interp(y, [p[0] for p in PLAN], [p[2] for p in PLAN]))

DL_SLAB, DL_SDL, DL_PART, LL = 2.6, 1.0, 1.0, 5.0

H_ALL = sorted([n for n, p in LIB.items() if p['t'] == 'H'], key=lambda n: LIB[n]['kgm'])
C_ALL = sorted([n for n, p in LIB.items() if p['t'] == 'C'], key=lambda n: LIB[n]['kgm'])
SHS_ALL = sorted([n for n, p in LIB.items() if p['t'] == 'SHS'], key=lambda n: LIB[n]['kgm'])
CHS_ALL = sorted([n for n, p in LIB.items() if p['t'] == 'CHS'], key=lambda n: LIB[n]['kgm'])
RB_ALL = sorted([n for n, p in LIB.items() if p['t'] == 'RB'], key=lambda n: LIB[n]['kgm'])

if OPT['FRAME'] == 'built':
    for h_ in range(350, 751, 50):
        for b_ in (150, 200):
            for tw_ in (6,):
                for tf_ in (10, 12, 16):
                    if (h_ - 2 * tf_) / tw_ > 3.76 * math.sqrt(E / FY) or b_ / 2 / tf_ > 0.38 * math.sqrt(E / FY) * 1.6: continue
                    p_ = built_I(h_, b_, tw_, tf_); p_['built'] = True; LIB[f'BH{h_}x{b_}x{tw_}x{tf_}'] = p_
BH_ALL = sorted([n for n in LIB if n.startswith('BH')], key=lambda n: LIB[n]['kgm'])
if ECO:   # light RHS on the Thai market (S-2000 price list: 150x50x3.2, 150x75x3.2, 125x50x3.2, 100x50x2.3/3.2, 75x75x3.2)
    for (h_, b_, t_) in ((150, 50, 2.3), (150, 50, 3.2), (150, 75, 3.2), (125, 50, 3.2), (100, 50, 2.3), (75, 75, 2.3), (100, 100, 6.0)):
        LIB[name_SHS(h_, b_, t_)] = props_SHS(h_, b_, t_)
    SHS_ALL = sorted([n for n, p in LIB.items() if p['t'] == 'SHS'], key=lambda n: LIB[n]['kgm'])
# eco: cost-ranked picks (S-2000 internal rates per kg by family in out_eco/INTERNAL/steel_rates.json, git-ignored; Surf 6 Dec 2026).
# Families: rolled H, welded plate I (plate + fab), box / tube. No rate file -> lightest section as before.
RATE = {}
if ECO:
    _rp = os.path.join(paths.H, '..', 'out_eco', 'INTERNAL', 'steel_rates.json')
    if os.path.exists(_rp): RATE = json.load(open(_rp))
def rate(s):
    if not RATE: return 1.0
    if s.startswith('BH'): return RATE['BH']
    return RATE.get(LIB[s]['t'], RATE['H'])
def cost(s): return LIB[s]['kgm'] * rate(s)
BHS = []                  # eco: small welded I for floor / wall beams (plate 4.5-12, compact web and flanges)
if ECO and RATE:
    for h_ in range(150, 501, 25):
        for b_ in (100, 125, 150, 175, 200):
            for tw_ in (4.5, 6):
                for tf_ in (6, 8, 10, 12):
                    if b_ > h_ or (h_ - 2 * tf_) / tw_ > 1.10 * math.sqrt(5.34 * E / FY) or b_ / 2 / tf_ > 0.38 * math.sqrt(E / FY): continue
                    n_ = f'BH{h_}x{b_}x{tw_:g}x{tf_}'
                    if n_ not in LIB: p_ = built_I(h_, b_, tw_, tf_); p_['built'] = True; LIB[n_] = p_
                    BHS.append(n_)
SIZES, CALC = {}, {}
def record(grp, sec, checks, note='', extra=None):
    ur = max(c[1] for c in checks)
    SIZES[grp] = sec
    CALC[grp] = dict(sec=sec, ur=round(ur, 3), checks=[(c[0], round(c[1], 3), c[2]) for c in checks], note=note, **(extra or {}))
    return ur

# ================================================================ simple beam checker
def beam_check(sec, L, wD, wL, Lb=0.5, Cb=1.0, pD=(), pL=(), cant=False, lim_L=360, lim_T=240, Fy=FY, Nu=0.0, extra_M=0.0):
    """simply supported (or cantilever) beam, UDL kN/m (self weight added) + point loads [(a_frac, P)].
    returns list of checks (name, UR, text)"""
    p = LIB[sec]; sw = p['kgm'] * g9
    wDt = wD + sw
    def MV(w, pts):
        if cant:
            M = w * L * L / 2 + sum(P * a * L for a, P in pts); V = w * L + sum(P for _, P in pts)
        else:
            M = w * L * L / 8 + sum(P * a * (1 - a) * L for a, P in pts); V = w * L / 2 + sum(P * max(a, 1 - a) for a, P in pts)
        return M, V
    def defl(w, pts):
        EI = E * p['Ix'] * 1e-12 * 1e3   # kN m2
        if cant: return w * L ** 4 / (8 * EI) + sum(P * (a * L) ** 2 * (3 * L - a * L) / (6 * EI) for a, P in pts)
        d = 5 * w * L ** 4 / (384 * EI)
        for a, P in pts:
            aa = a * L; b = L - aa; x = L / 2
            d += P * b * x * (L * L - b * b - x * x) / (6 * EI * L) if aa >= x else P * aa * (L - x) * (2 * L * x - x * x - aa * aa) / (6 * EI * L)
        return d
    out = []
    for nm, fD, fL in (('1.4D', 1.4, 0), ('1.2D+1.6L', 1.2, 1.6)):
        Mu, Vu = MV(fD * wDt + fL * wL, [(a, fD * P) for a, P in pD] + [(a, fL * P) for a, P in pL])
        Mu += extra_M
        if p['t'] == 'H':
            Mc = flex_I(p, Fy, Lb * 1000 if not cant else L * 1000, Cb); Vc = shear_I(p, Fy)
            if Nu: Pc, _ = comp_I(p, Fy, L * 1000, Lb * 1000); ur = interact(Nu, Pc, Mu, Mc)
            else: ur = Mu / Mc
        elif p['t'] == 'C':
            Mc = flex_C(p, Fy); Vc = 0.95 * 0.6 * Fy * p['h'] * p['tw'] / 1e3; ur = Mu / Mc
        else:
            Mc = flex_hss(p, Fy); Vc = 0.9 * 0.6 * Fy * 2 * p['h'] * p['tw'] / 1e3; ur = Mu / Mc
        out.append((f'flexure {nm}', ur, f'Mu {Mu:.1f} / φMn {Mc:.1f} kNm'))
        out.append((f'shear {nm}', Vu / Vc, f'Vu {Vu:.1f} / φVn {Vc:.1f} kN'))
    k = 2 if cant else 1
    dL = defl(wL, pL); dT = defl(wDt + wL, list(pD) + list(pL))
    out.append(('deflection live', dL / (k * L / lim_L), f'{dL*1000:.1f} mm vs {k}L/{lim_L} = {k*L/lim_L*1000:.1f}'))
    out.append(('deflection total', dT / (k * L / lim_T), f'{dT*1000:.1f} mm vs {k}L/{lim_T} = {k*L/lim_T*1000:.1f}'))
    return out

def pick(cands, fn, maxdepth=None, mindepth=0, minb=0):
    best = None
    if RATE: cands = sorted(set(cands + (BHS if cands is H_ALL else [])), key=lambda s: (cost(s), s))
    for s in cands:
        p = LIB[s]
        if maxdepth and p['h'] > maxdepth: continue
        if p['h'] < mindepth or p['b'] < minb: continue
        ch = fn(s)
        if max(c[1] for c in ch) <= OPT['ULIM']: return s, ch
        if best is None or max(c[1] for c in ch) < max(c[1] for c in best[1]): best = (s, ch)
    return best

# ================================================================ composite vibration (AISC DG11 walking)
def vib(joist, Lj, Sj, girder, Lg, wD_kpa, floor_width, beta=0.03, Po=0.29, w_live=0.5):
    """joist panel + girder panel; transformed composite I with Ec dyn = 1.35 Ec, slab de = 0.09 m (deck ribs)"""
    Es, Ec = 200e6, 1.35 * 4700 * math.sqrt(28) * 1e3   # kN/m2
    n = Es / Ec; de = 0.09; hs = 0.12
    def Icomp(sec, b_eff):
        p = LIB[sec]; As = p['A'] * 1e-6; Is = p['Ix'] * 1e-12; d = p['h'] / 1000
        Ac = b_eff * de / n; yc = d + hs - de / 2; ys = d / 2
        yb = (As * ys + Ac * yc) / (As + Ac)
        return Is + As * (yb - ys) ** 2 + b_eff * de ** 3 / (12 * n) + Ac * (yc - yb) ** 2
    Ij = Icomp(joist, min(Sj, 0.4 * Lj))
    wj = (wD_kpa + w_live) * Sj + LIB[joist]['kgm'] * g9
    dj = 5 * wj * Lj ** 4 / (384 * Es * Ij)
    Ds = de ** 3 / (12 * n); Dj = Ij / Sj
    Bj = min(2.0 * (Ds / Dj) ** 0.25 * Lj, 2 / 3 * floor_width)
    Wj = wj / Sj * Bj * Lj
    if girder:
        Ig = Icomp(girder, min(Lj, 0.4 * Lg))
        wg = (wD_kpa + w_live) * Lj + LIB[girder]['kgm'] * g9
        dg = 5 * wg * Lg ** 4 / (384 * Es * Ig)
        Dg = Ig / Lj; Bg = min(1.8 * (Dj / Dg) ** 0.25 * Lg, 2 / 3 * floor_width)
        Wg = wg / Lj * Bg * Lg
    else:
        dg, Wg = 0.0, 1.0
    fn = 0.18 * math.sqrt(9.81 / (dj + dg))
    W = dj / (dj + dg) * Wj + dg / (dj + dg) * Wg
    ap = Po * math.exp(-0.35 * fn) / (beta * W)
    return fn, ap, W

# ================================================================ 1. purlins, girts
def purlin(span, sp, grp):
    wD = (0.15 + 0.20) * sp; wLr = 0.30 * sp; wW = -(1.3 + CPI) * qh_hi * sp      # uplift (zone 2 + internal)
    def fn(s):
        p = LIB[s]; sw = p['kgm'] * g9
        km, kd = (1 / 10, 0.55) if OPT['PUR'] == 'Z' else (1 / 8, 1.0)     # lapped Z: end-span moment wL2/10, deflection ~0.55 of simple
        Mg = max((1.2 * (wD + sw) + 1.6 * wLr) * span ** 2 * km, 1.2 * (wD + sw) * span ** 2 * km + 1.6 * 1.0 * span / 4)
        Mu_up = (1.6 * abs(wW) - 0.9 * (wD + sw)) * span ** 2 * km
        if p['t'] == 'C':
            Mc_g = flex_C(p, FY_CF, True); Mc_u = flex_C(p, FY_CF, False)
        else:
            Mc_g = flex_I(p, FY, 0.0); Mc_u = flex_I(p, FY, span / 3 * 1000, 1.0)
        EI = E * p['Ix'] * 1e-9
        dW = kd * 5 * (abs(wW) - (wD + sw)) * span ** 4 / (384 * EI); dL = kd * 5 * (wLr + wD + sw) * span ** 4 / (384 * EI)
        return [('gravity 1.2D+1.6Lr', Mg / Mc_g, f'Mu {Mg:.2f} / φMn {Mc_g:.2f} kNm'),
                ('uplift 0.9D+1.6W (R-factor)', Mu_up / Mc_u, f'Mu {Mu_up:.2f} / φMn {Mc_u:.2f} kNm'),
                ('deflection D+Lr', dL / (span / 180), f'{dL*1000:.1f} mm vs L/180'),
                ('deflection W', dW / (span / 180), f'{dW*1000:.1f} mm vs L/180')]
    s, ch = pick(C_ALL + [h for h in H_ALL if LIB[h]['h'] <= 200], fn)
    record(grp, s, ch, f'span {span} m @ {sp} m, ' + ('Z lapped continuous (wL2/10), 1 sag row' if OPT['PUR'] == 'Z' else 'simple C, sag rods at third points') + f', uplift {wW/sp:.2f} kPa (service)')
purlin(6.9, OPT['PUR_SP'], 'PUR')
purlin(9.0, OPT['PUR_SP'], 'PUR9')

def girt():
    span, sp = 6.9, 1.5
    w = (0.75 + CPI) * qh_hi * sp; ws = -(0.7 + CPI) * qh_hi * sp * 1.15      # pressure / suction (end zone factor)
    def fn(s):
        p = LIB[s]
        Mp = 1.6 * w * span ** 2 / 8; Ms = 1.6 * abs(ws) * span ** 2 / 8
        EI = E * p['Ix'] * 1e-9; d = 5 * max(w, abs(ws)) * span ** 4 / (384 * EI)
        return [('pressure', Mp / flex_C(p, FY_CF, True), f'Mu {Mp:.2f} kNm'), ('suction (R-factor)', Ms / flex_C(p, FY_CF, False), f'Mu {Ms:.2f} kNm'),
                ('deflection W', d / (span / 180), f'{d*1000:.1f} mm vs L/180')]
    s, ch = pick(C_ALL, fn); record('GIRT', s, ch, f'span {span} m @ {sp} m, wind {w/sp:.2f} / {ws/sp:.2f} kPa (service)')
girt()

# ================================================================ 2. floors
# --- front L2: worst deck width (facade -> inner edge) 4.85 m central zone, joists @ <= 2.3 m
wD_fl = DL_SLAB + DL_SDL; wd = 4.85; sj = 2.3
def fl2():
    s, ch = pick(H_ALL, lambda s: beam_check(s, wd, wD_fl * sj, LL * sj), maxdepth=250); record('FL2_J', s, ch, f'span {wd} m, @ {sj} m')
    s, ch = pick(H_ALL, lambda s: beam_check(s, wd, wD_fl * sj, LL * sj), maxdepth=300); record('FL2_X', s, ch, f'grid cross beam span {wd} m (simple), trib {sj} m')
    s, ch = pick(H_ALL, lambda s: beam_check(s, wd, wD_fl * sj + 0.5, LL * sj), maxdepth=300); record('FL2_S', s, ch, f'step beam span {wd} m, trib {sj} m + upstand')
    # edge beams: span 6.9 between grid supports, half deck width + guard/fascia
    trib = wd / 2
    s, ch = pick(H_ALL, lambda s: beam_check(s, 6.9, wD_fl * trib + 0.35, LL * trib), maxdepth=300)
    fn, ap, W = vib(LIB[SIZES['FL2_J']] and SIZES['FL2_J'], wd, sj, s, 6.9, wD_fl, 6.9 * 3)
    ch = ch + [('vibration walking ap/g ≤ 0.5 %', ap / 0.005, f'fn {fn:.1f} Hz, W {W:.0f} kN, ap/g {ap*100:.2f} %')]
    if ap > 0.005:   # stiffen the edge beams until the bay passes
        for s2 in H_ALL:
            if LIB[s2]['h'] > 350 or LIB[s2]['kgm'] < LIB[s]['kgm']: continue
            fn, ap, W = vib(SIZES['FL2_J'], wd, sj, s2, 6.9, wD_fl, 6.9 * 3)
            if ap <= 0.005:
                s = s2; ch = beam_check(s2, 6.9, wD_fl * trib + 0.35, LL * trib) + [('vibration walking ap/g ≤ 0.5 %', ap / 0.005, f'fn {fn:.1f} Hz, W {W:.0f} kN, ap/g {ap*100:.2f} %')]; break
    ch9 = beam_check(s, 9.0, wD_fl * 1.05 + 0.35, LL * 1.05)      # entrance bay inner edge beam: 9.0 m, 2 m ribbon
    ch = ch + [(f'entrance bay 9.0 m: {n_}', u_, t_) for n_, u_, t_ in ch9]
    if max(c[1] for c in ch9) > 1.0:
        for s2 in H_ALL:
            if LIB[s2]['h'] > 350 or LIB[s2]['kgm'] < LIB[s]['kgm']: continue
            c9 = beam_check(s2, 9.0, wD_fl * 1.05 + 0.35, LL * 1.05)
            if max(c[1] for c in c9) <= 1.0:
                s = s2; ch = beam_check(s2, 6.9, wD_fl * trib + 0.35, LL * trib) + [(f'entrance bay 9.0 m: {n_}', u_, t_) for n_, u_, t_ in c9]; break
    record('FL2_E', s, ch, f'edge beams span 6.9 m, trib {trib:.2f} m + guard / fascia 0.35 kN/m; entrance bay 9.0 m trib 1.05 m')
    # wing cantilever 1.65 m, trib 1.5 m + tip load from wing end beam
    s = SIZES['FL2_E']; ch = beam_check(s, 1.65, wD_fl * 1.5, LL * 1.5, cant=True, pD=[(1.0, 0.5)], pL=[(1.0, 0.75 * 1.5)])
    record('FL2_W', s, ch, 'cantilever 1.65 m = continuation of the edge beam (same section), back-span over grid')
    # inner columns: two edge-beam reactions + cross beam
    N_D = (wD_fl + 0.15) * (wd / 2) * 7.8 + 0.35 * 7.8; N_L = LL * (wd / 2) * 7.8
    Hc = 3.9
    def fc(s):
        p = LIB[s]; Nu = 1.2 * N_D + 1.6 * N_L; Mu = 1.6 * N_L / 2 * (0.1 + p['h'] / 2000)   # one side live, end plate eccentricity
        Pc, kl = comp_simple(p, FY, Hc * 1000)
        return [('axial + bending', interact(Nu, Pc, Mu, flex_hss(p, FY)), f'Nu {Nu:.0f} / φPn {Pc:.0f} kN, Mu {Mu:.1f} kNm, KL/r {kl:.0f}')]
    s, ch = pick([x for x in SHS_ALL if LIB[x]['h'] == LIB[x]['b']], fc, mindepth=150, minb=150)
    record('FL2_C', s, ch, f'H {Hc} m, trib {wd/2:.2f} x 7.8 m')
    return N_D, N_L
def rib():
    # eco ribbon (Surf 5 Dec 2026): gypsum box on light-gauge ceiling frame, self weight only (no access, no maintenance LL)
    # gypsum 12 mm top + sides + underside 0.25, C-line frame 0.07, paint 0.03 kPa on plan -> 0.35 kPa, ribbon 2.0 m wide
    wR = 0.35
    fe = lambda s: beam_check(s, 6.9, wR * 1.0, 0.0, lim_T=360) + [(f'cantilever end {c[0]}', c[1], c[2]) for c in
                   beam_check(s, 1.85, wR * 1.0, 0.0, cant=True, lim_T=360, pD=[(1.0, wR * 2.0 * 0.15)])]
    s, ch = pick(SHS_ALL, fe, maxdepth=150)
    record('RIB_E', s, ch, 'edge beam span 6.9 m (9.0 m entrance bay has a mid post), half ribbon width 1.0 m, DL 0.35 kPa, L/360 total; '
           'cantilever ends 1.65 m (y 66.1) / 1.85 m (y 119.1) past grids 1 / 8 + end cap; y 95.5 step: kinked edge beam 92.95 -> 97.45 (4.5 m) through rigid step risers of the same section')
    P = wR * 1.0 * 7.8 + LIB[s]['kgm'] * g9 * 7.8
    s2, ch = pick(SHS_ALL, lambda x: beam_check(x, 1.8, 0.0, 0.0, cant=True, pD=[(1.0, P)], lim_T=360), maxdepth=150)
    record('RIB_X', s2, ch, f'grid bracket: cantilever 1.8 m past the post, inner edge beam reaction {P:.1f} kN')
    N = 2 * P + 1.0
    def fp(x):
        Pc, kl = comp_simple(LIB[x], FY, 4.3e3); return [('axial', 1.2 * N / Pc, f'Nu {1.2*N:.1f} / φPn {Pc:.0f} kN'), ('KL/r ≤ 200', kl / 200, f'KL/r {kl:.0f}')]
    s3, ch = pick([x for x in SHS_ALL if LIB[x]['h'] == LIB[x]['b']], fp); record('RIB_P', s3, ch, 'post H 4.3 m max')
    return P
if ECO: RIB_P_ = rib()
else: FL2_COLRD = fl2()
# reaction of the front L2 on main column A (per grid): half deck width x tributary bay
def fl2_on_A(g):
    if ECO:                                   # ribbon bracket: column A takes ~ half of the ribbon self weight per bay
        b = {67.75: 6.9 / 2 + 1.65, 74.65: 6.9, 81.55: 6.9, 88.45: 7.95, 97.45: 7.8, 104.05: 6.6, 110.65: 6.6, 117.25: 6.6 / 2 + 1.85}[g]
        return 0.35 * 2.0 * b * 0.5 + 0.3, 0.0
    b = {67.75: 6.9 / 2 + 1.65, 74.65: 6.9, 81.55: 6.9, 88.45: (6.9 + 2.0) / 2, 97.45: (2.1 + 6.6) / 2, 104.05: 6.6, 110.65: 6.6, 117.25: 6.6 / 2 + 1.65}[g]
    w = xe(g) - XFA; trib = w / 2
    return (DL_SLAB + DL_SDL + 0.3) * trib * b + 0.35 * b, LL * trib * b

# --- bouldering deck +6.3
wD_bd = DL_SLAB + 0.5 + 0.15          # slab, ceiling/MEP below, crash mats
Lj_bd, sj_bd, Lg_bd = 6.15, 13.45 / 6, (12.05 if ECO else 13.45)
if OPT['BD'] == 'col': Lg_bd = 12.05 / 2          # one extra column mid-girder at the fall-zone edge (x ~6.1, y 74.05)
if OPT['BD_FLOOR'] == 'light': wD_bd = 0.45 + 0.5 + 0.15   # 2 x 18 mm structural ply / cement board + joist infill 0.45 kPa
wall_D, wall_L = 2.9, 0.67            # upper bouldering wall line load kN/m along x, at 1.3 m from the south support
def bd():
    s, ch = pick([x for x in H_ALL + BHS if LIB[x]['b'] <= 150] if ECO else H_ALL, lambda s: beam_check(s, Lj_bd, wD_bd * sj_bd, LL * sj_bd, pD=[(0.21, wall_D * sj_bd)], pL=[(0.21, wall_L * sj_bd)]), maxdepth=300 if ECO else 400)   # eco: deck soffit and flange width held (upper climbing wall under it, brace gussets beside it)
    record('BD_J', s, ch, f'joist span {Lj_bd} m @ {sj_bd:.2f} m + upper wall line load')
    J = s
    R_end = lambda fD, fL: fD * (wD_bd * sj_bd + LIB[J]['kgm'] * g9) * Lj_bd / 2 + fL * LL * sj_bd * Lj_bd / 2   # girder-side reaction per joist
    PD = (wD_bd * sj_bd + LIB[J]['kgm'] * g9) * Lj_bd / 2 + wall_D * sj_bd * 0.21; PL = LL * sj_bd * Lj_bd / 2 + wall_L * sj_bd * 0.21
    pts = [(k / 6, None) for k in range(1, 6)] if OPT['BD'] != 'col' else [(k / 3, None) for k in range(1, 3)]
    def fg(s, Fy=FY):
        ch = beam_check(s, Lg_bd, wD_bd * 0.1, LL * 0.1, Lb=sj_bd, pD=[(a, PD) for a, _ in pts], pL=[(a, PL) for a, _ in pts], Fy=Fy)
        fn, ap, W = vib(J, Lj_bd, sj_bd, s, Lg_bd, wD_bd, 13.45, beta=0.03)
        if OPT['BD_FLOOR'] == 'light':          # non-composite light floor: bare-steel frequency, matted bouldering floor criterion fn >= 5 Hz
            EIg = E * LIB[s]['Ix'] * 1e-9 * 1e3; EIj = E * LIB[J]['Ix'] * 1e-9 * 1e3
            wj = (wD_bd + 0.5) * sj_bd + LIB[J]['kgm'] * g9; dj = 5 * wj * Lj_bd ** 4 / (384 * EIj)
            wg = (wD_bd + 0.5) * Lj_bd + LIB[s]['kgm'] * g9; dg = 5 * wg * Lg_bd ** 4 / (384 * EIg)
            fn = 0.18 * math.sqrt(9.81 / (dj + dg))
            return ch + [('vibration fn ≥ 5 Hz (matted, non-composite)', 5.0 / fn, f'fn {fn:.1f} Hz')]
        return ch + [('vibration ap/g ≤ 1.5 %', ap / 0.015, f'ap/g {ap*100:.2f} %, W {W:.0f} kN'), ('vibration fn ≥ 6 Hz', 6.0 / fn, f'fn {fn:.1f} Hz (9 Hz needs 2 columns at the fall-zone edge)')]
    s, ch = pick(H_ALL, fg, maxdepth=400 if ECO else None)     # eco: girder soffit held (deck column caps over the climbing wall)
    alt = pick(H_ALL, lambda s: fg(s, 355.0), maxdepth=400 if ECO else None)
    opts = []
    for g_ in ['H700x300x13x24', 'H800x300x14x26', 'H900x300x16x28']:
        fn_, ap_, _ = vib(J, Lj_bd, sj_bd, g_, Lg_bd, wD_bd, 13.45); opts.append((g_, round(fn_, 1), round(ap_ * 100, 2)))
    for g_ in ['H350x175x7x11']:
        fn_, ap_, _ = vib(J, Lj_bd, sj_bd, g_, 4.5, wD_bd, 13.45); opts.append(('2 extra columns + ' + g_, round(fn_, 1), round(ap_ * 100, 2)))
    record('BD_G', s, ch, f'girder span {Lg_bd} m, 5 joist point loads, Lb {sj_bd:.2f} m ' + ('(mid column x 6.08 at the fall-zone edge)' if OPT['BD'] == 'col' else '(no column in the fall zone)'),
           extra=dict(vib_options=opts))
    G_ = s
    # south beam on gable posts: span 3.7, joist reactions near the wall (wall line load mostly here)
    PDs = (wD_bd * sj_bd + LIB[J]['kgm'] * g9) * Lj_bd / 2 + wall_D * sj_bd * 0.79; PLs = LL * sj_bd * Lj_bd / 2 + wall_L * sj_bd * 0.79
    s, ch = pick(H_ALL, lambda s: beam_check(s, 3.7, PDs / sj_bd, PLs / sj_bd), maxdepth=250 if ECO else 400); record('BD_S', s, ch, 'span 3.7 m between gable posts, UDL from joists + wall')
    # NE / NW columns: girder end reaction + edge joist
    npt = len(pts); RgD = (npt * PD + LIB[G_]['kgm'] * g9 * Lg_bd) / 2 + PD / 2; RgL = npt * PL / 2 + PL / 2
    if OPT['BD'] == 'col': RgD *= 1.25 * 2; RgL *= 1.25 * 2      # middle column of a 2-span girder
    def fc(s):
        p = LIB[s]; Nu = 1.2 * RgD + 1.6 * RgL; Mu = 1.6 * RgL * 0.25 * (0.1 + p['h'] / 2000)
        Pc, kl = comp_I(p, FY, 4.5e3, 4.5e3); return [('axial + bending', interact(Nu, Pc, Mu, flex_I(p, FY, 4500)), f'Nu {Nu:.0f} / φPn {Pc:.0f} kN, KL/r {kl:.0f}')]
    s, ch = pick(H_ALL, fc, minb=200); record('BD_C', s, ch, f'H 4.5 m, girder end reaction D {RgD:.0f} / L {RgL:.0f} kN')
    def fp(s):
        p = LIB[s]; Nu = 1.2 * (PDs / 2 + 2) + 1.6 * PLs / 2; Pc, kl = comp_simple(p, FY, 5.0e3)
        return [('axial', Nu / Pc, f'Nu {Nu:.0f} / φPn {Pc:.0f} kN')]
    s, ch = pick([x for x in SHS_ALL if LIB[x]['h'] == LIB[x]['b']], fp, mindepth=150); record('BD_P', s, ch, 'SE post, H 5.0 m')
    # N-S side bracing: 2.5 % of deck gravity + climbers 0.5 kN/m along the wall, to two braced planes
    Hd = 0.025 * (1.2 * wD_bd + 1.6 * LL) * 13.45 * 6.3 + 1.6 * 0.5 * 13.45
    Lbr = math.hypot(6.0, 4.8); Nb = Hd / 2 * Lbr / 6.0
    s, ch = pick(CHS_ALL, lambda s: [('compression', Nb / comp_simple(LIB[s], FY_STK, Lbr * 1000)[0], f'Nu {Nb:.1f} kN, L {Lbr:.1f} m'),
                                     ('slenderness KL/r ≤ 200', comp_simple(LIB[s], FY_STK, Lbr * 1000)[1] / 200, '')])
    record('BD_BR', s, ch, f'deck lateral {Hd:.1f} kN (2.5 % gravity + climbers), 2 planes')
    return RgD, RgL
bd()

# --- co-working mezz +4.2: 9.0 m beams @ 1.98 m, primary beams on grid 4/5 continuous over the columns
LL_CM = OPT['LL_CM'] if ECO else LL
wD_cm = DL_SLAB + DL_SDL + DL_PART; Sm = (16.66 - 6.81) / 5
def cm():
    def fb(s):
        ch = beam_check(s, 9.0, wD_cm * Sm, LL_CM * Sm)
        fn, ap, W = vib(s, 9.0, Sm, None, 0, DL_SLAB + DL_SDL, 9.2)
        return ch + [('vibration walking ap/g ≤ 0.5 %', ap / 0.005, f'fn {fn:.1f} Hz, W {W:.0f} kN, ap/g {ap*100:.2f} %')]
    s, ch = pick(H_ALL, fb, maxdepth=500); record('CM_B9', s, ch, f'span 9.0 m @ {Sm:.2f} m, simple')
    B9 = s
    PD = (wD_cm * Sm + LIB[B9]['kgm'] * g9) * 9.0 / 2; PL = LL_CM * Sm * 9.0 / 2
    # primary beam: supports at 8.15, 11.60 (columns), end at B column face ~16.4; cantilever to 6.81; point loads at beam lines
    xs_b = list(np.linspace(6.81, 16.66, 6)); sup = [8.15, 11.60, 16.40]
    def fp(s):
        p = LIB[s]; f = Frame(); EIfac = 1.0
        nodes = sorted(set([round(x, 3) for x in xs_b + sup + [6.81]]))
        nid = [f.node(x, 0) for x in nodes]; els = []
        for a, b in zip(nid[:-1], nid[1:]): els.append(f.elem(a, b, E * 1e3, p['A'] * 1e-6, p['Ix'] * 1e-12))
        for x in sup: f.support(f.node(round(x, 3), 0), True, True, False)
        for x in xs_b:
            n_ = f.node(round(x, 3), 0); share = 0.5 if (x < 6.8 or x > 16.6) else 1.0   # edge beams carry half a bay each side
            f.load_node('D', n_, fz=-2 * PD * share); f.load_node('L', n_, fz=-2 * PL * share)
        for e in els: f.udl('D', e, wz=-p['kgm'] * g9)
        Mmax = Vmax = 0
        for combo in ({'D': 1.4}, {'D': 1.2, 'L': 1.6}, {'D': 1.2}):
            r = f.solve(combo, pdelta=False, red=1.0)
            for ei in range(len(els)):
                for st in f.stations(ei, r, combo, 5): Mmax = max(Mmax, abs(st[3])); Vmax = max(Vmax, abs(st[2]))
        rL = f.solve({'L': 1.0}, pdelta=False, red=1.0); dmax = max(abs(rL['U'][1::3]))
        Mc = flex_I(p, FY, 1.5e3); Vc = shear_I(p, FY)
        return [('flexure', Mmax / Mc, f'Mu {Mmax:.0f} / φMn {Mc:.0f} kNm'), ('shear', Vmax / Vc, f'Vu {Vmax:.0f} / φVn {Vc:.0f} kN'),
                ('deflection live (cantilever tip / span)', dmax / (2 * 1.34 / 360), f'{dmax*1000:.1f} mm')]
    s, ch = pick(H_ALL, fp, maxdepth=500); record('CM_P', s, ch, 'continuous over columns x 8.15 / 11.60, cantilever 1.34 m to x 6.81')
    # columns
    Rc_D = PD * 2 * 1.25 + 1.0; Rc_L = PL * 2 * 1.25
    def fc(s):
        p = LIB[s]; Nu = 1.2 * Rc_D + 1.6 * Rc_L; Pc, kl = comp_I(p, FY, 3.1e3, 3.1e3)
        return [('axial', Nu / Pc, f'Nu {Nu:.0f} / φPn {Pc:.0f} kN, KL/r {kl:.0f}')]
    s, ch = pick(H_ALL, fc, minb=150); record('CM_C', s, ch, 'H 3.1 m, two 9 m beam reactions x 1.25 continuity')
    return PD, PL
def cm_eco():
    # eco (Surf 6 Dec 2026): E-W beam lines on the wall lines, SHS columns inside the walls, N-S joists span <= 3.22 m
    BRR = ((DL_SLAB + DL_SDL) * 1.0 + 0.95 + 0.3) * 4.71 / 2, LL_CM * 1.0 * 4.71 / 2          # bridge beam end reaction D, L
    lines = {}
    for m in MEM:
        if m['sys'] != 'CM': continue
        if m['pre'] == 'B':
            lab = m['role'].replace('mezz beam ', '').replace(' cantilever', ''); L_ = lines.setdefault(lab, dict(y=m['p0'][1], x=set(), cols=[], sec=m['sec']))
            L_['x'] |= {round(m['p0'][0], 3), round(m['p1'][0], 3)}
        elif m['pre'] == 'C': lines.setdefault(m['role'].split('in wall ')[1].split(' x')[0], dict(y=m['p0'][1], x=set(), cols=[], sec=None))['cols'].append(round(m['p0'][0], 3))
    labs = sorted(lines, key=lambda k: lines[k]['y']); Ys = [lines[k]['y'] for k in labs]
    JX = sorted({round(m['p0'][0], 3) for m in MEM if m['sys'] == 'CM' and m['pre'] == 'J'})
    XEDGE = 16.90                                                                    # slab edge at the wall line B
    trib = {x: ((JX[i + 1] if i + 1 < len(JX) else XEDGE) - (JX[i - 1] if i else x)) / 2 + (0 if i else 0.0) for i, x in enumerate(JX)}
    trib[JX[0]] = (JX[1] - JX[0]) / 2; trib[JX[-1]] = (JX[-1] - JX[-2]) / 2 + (XEDGE - JX[-1])
    edge_D = 0.65 + 0.3                                                              # west edge: glass partition + guard kN/m
    girder = lines[labs[1]]['sec']
    # ---- joists: every (x, bay) case; the west edge joist of the north bay takes the bridge south beam end (y 95.55)
    cases = []
    for ya, yb in zip(Ys[:-1], Ys[1:]):
        Lj = yb - ya
        for x in JX:
            pD = pL = ()
            if x == JX[0] and ya < 95.55 < yb: pD, pL = [((95.55 - ya) / Lj, BRR[0])], [((95.55 - ya) / Lj, BRR[1])]
            cases.append((x, ya, yb, Lj, wD_cm * trib[x] + (edge_D if x == JX[0] else 0), LL_CM * trib[x], pD, pL))
    def fj(s):
        out = []
        for x, ya, yb, Lj, wD, wL, pD, pL in cases:
            out += [(f'{n} (x {x:.2f}, span {Lj:.2f})', u, t) for n, u, t in beam_check(s, Lj, wD, wL, Lb=0.6, pD=pD, pL=pL)]
        Lmax = max(c[3] for c in cases); Smax = max(trib[x] for x in JX[1:-1])
        fn, ap, W = vib(s, Lmax, Smax, girder, 3.43, DL_SLAB + DL_SDL, 9.0)
        out.append(('vibration walking ap/g ≤ 0.5 %', ap / 0.005, f'fn {fn:.1f} Hz, W {W:.0f} kN, ap/g {ap*100:.2f} % (girder {girder} 3.43 m)'))
        return out
    sj, ch = pick(H_ALL, fj, maxdepth=400); record('CM_J', sj, ch, f'N-S joists, spans {", ".join(f"{yb-ya:.2f}" for ya, yb in zip(Ys[:-1], Ys[1:]))} m, x {JX}')
    swj = LIB[sj]['kgm'] * g9
    # ---- beam lines: continuous, joist reactions at JX, pinned supports at the wall columns (+ column B face on grids 4 / 5)
    RJ = {}                                                                          # joist end reactions on each line (D, L)
    for x, ya, yb, Lj, wD, wL, pD, pL in cases:
        RD = (wD + swj) * Lj / 2; RL = wL * Lj / 2
        for (a, P) in pD: RD += P * (1 - a) if True else 0
        for (a, P) in pL: RL += P * (1 - a)
        RDb = (wD + swj) * Lj / 2 + sum(P * a for a, P in pD); RLb = wL * Lj / 2 + sum(P * a for a, P in pL)
        for y_, d_, l_ in ((ya, RD, RL), (yb, RDb, RLb)):
            k = (round(y_, 3), x); o = RJ.get(k, (0, 0)); RJ[k] = (o[0] + d_, o[1] + l_)
    RES = {}
    SECOF_L = {m['grp']: m['sec'] for m in MEM if m['sys'] == 'CM'}
    GMAP = lambda lab, xm: (('CM_K' if lab in ('y94.85', 'grid 5') else 'CM_K1') if xm < 10.0 else ('CM_N' if lab == 'grid 5' else 'CM_E'))
    SECK = {g: SECOF_L.get(g, 'H250x125x6x9') for g in ('CM_K', 'CM_K1', 'CM_E', 'CM_N')}
    def line_checks(lab, s, grp):
        """s = trial section of design group grp; the other parts of the line keep their current sections"""
        L_ = lines[lab]; y_ = L_['y']; xs = sorted(L_['x']); cols = sorted(L_['cols'])
        secx = lambda xm: s if GMAP(lab, xm) == grp else SECK[GMAP(lab, xm)]
        sup = cols + ([xs[-1]] if lab.startswith('grid') else [])
        f = Frame(); nodes = sorted(set([round(v, 3) for v in xs + cols + JX if xs[0] - 1e-6 <= v <= xs[-1] + 1e-6]))
        nid = [f.node(v, 0) for v in nodes]; els = []; esec = []
        for a, b, va, vb in zip(nid[:-1], nid[1:], nodes[:-1], nodes[1:]):
            p = LIB[secx((va + vb) / 2)]; els.append(f.elem(a, b, E * 1e3, p['A'] * 1e-6, p['Ix'] * 1e-12)); esec.append(((va + vb) / 2, p))
        for v in sup: f.support(f.node(round(v, 3), 0), True, True, False)
        for x in JX:
            if (round(y_, 3), x) in RJ and xs[0] - 1e-6 <= x <= xs[-1] + 1e-6:
                d_, l_ = RJ[(round(y_, 3), x)]; f.load_node('D', f.node(round(x, 3), 0), fz=-d_); f.load_node('L', f.node(round(x, 3), 0), fz=-l_)
        if lab == 'grid 5': f.load_node('D', f.node(round(JX[0], 3), 0), fz=-BRR[0]); f.load_node('L', f.node(round(JX[0], 3), 0), fz=-BRR[1])
        for e, (xm, p) in zip(els, esec): f.udl('D', e, wz=-p['kgm'] * g9)
        urM = urV = 0; txt = ''
        for combo in ({'D': 1.4}, {'D': 1.2, 'L': 1.6}, {'D': 1.2}):
            r = f.solve(combo, pdelta=False, red=1.0)
            for ei, (xm, p) in enumerate(esec):
                if GMAP(lab, xm) != grp: continue
                Mc = flex_I(p, FY, 2.1e3); Vc = shear_I(p, FY)
                for st in f.stations(ei, r, combo, 5):
                    if abs(st[3]) / Mc > urM: urM = abs(st[3]) / Mc; txt = f'Mu {abs(st[3]):.0f} / φMn {Mc:.0f} kNm, segment around x {xm:.2f}'
                    urV = max(urV, abs(st[2]) / Vc)
        rL = f.solve({'L': 1.0}, pdelta=False, red=1.0); U = rL['U'][1::3]
        dr = 0.0
        for v, u in zip(nodes, U):
            if GMAP(lab, v) != grp: continue
            if v < cols[0]: lim = 2 * (cols[0] - xs[0]) / 360
            else:
                a_ = max([c for c in sup if c <= v + 1e-6]); b_ = min([c for c in sup if c >= v - 1e-6] or [a_ + 1])
                lim = max(b_ - a_, 0.5) / 360
            dr = max(dr, abs(u) / lim)
        return [(f'{lab} flexure', urM, txt), (f'{lab} shear', urV, ''), (f'{lab} deflection live', dr, 'cantilever 2L/360, spans L/360')]
    NOTE = dict(CM_K='cantilever 2.29 m + back span to the x 10.66 column, lines y 94.85 / grid 5 (bridge beam ends at the tip)',
                CM_K1='cantilever 2.29 m + back span to the x 10.66 column, lines grid 4 / y 91.67',
                CM_E='x 10.66 -> 16.30 / column B, grid 4, y 91.67, y 94.85: 5.6 m span, joists x 12.57 / 14.49 on the beam',
                CM_N='grid 5, x 10.66 -> column B/5 face, 5.8 m span (no wall on the line)')
    for it in range(2):
        for grp in ('CM_K', 'CM_K1', 'CM_E', 'CM_N'):
            labs_g = [l for l in labs if any(GMAP(l, xm) == grp for xm in (9.0, 12.0))]
            sg, ch = pick(H_ALL, lambda s: sum((line_checks(l, s, grp) for l in labs_g), []), maxdepth=400, mindepth=LIB[sj]['h']); SECK[grp] = sg   # joists frame in: beam >= joist depth
            if it == 1: record(grp, sg, ch, NOTE[grp])
    # support reactions by statics fallback: tributary of the joist reactions (if the frame does not return R)
    def trib_R(lab, v):
        L_ = lines[lab]; y_ = round(L_['y'], 3); sup = sorted(L_['cols'] + ([max(L_['x'])] if lab.startswith('grid') else []))
        i = sup.index(v); lo = (sup[i - 1] + v) / 2 if i else min(L_['x']) - 1; hi = (sup[i + 1] + v) / 2 if i + 1 < len(sup) else 99
        D_ = sum(d for (yy, x), (d, l) in RJ.items() if yy == y_ and lo < x <= hi); Lr_ = sum(l for (yy, x), (d, l) in RJ.items() if yy == y_ and lo < x <= hi)
        if lab == 'grid 5' and lo < JX[0] <= hi: D_ += BRR[0]; Lr_ += BRR[1]
        return 1.25 * D_, 1.25 * Lr_                                                 # 1.25: continuity over the cap
    RC = {}
    for l in labs:
        for v in lines[l]['cols'] + ([max(lines[l]['x'])] if l.startswith('grid') else []):
            r_ = RES.get((l, v), {})
            RC[(l, v)] = (r_['D'], r_['L']) if r_.get('D') is not None else trib_R(l, v)
    colR = {k: v for k, v in RC.items() if k[1] in lines[k[0]]['cols']}
    Nmax = max(1.2 * d + 1.6 * l for d, l in colR.values()); Hc = max(m['L'] if 'L' in m else np.linalg.norm(np.subtract(m['p1'], m['p0']))
                                                                       for m in MEM if m['sys'] == 'CM' and m['pre'] == 'C')
    def fc(s):
        p = LIB[s]; Pc, kl = comp_simple(p, FY, Hc * 1e3); Mc = flex_hss(p, FY); Mu = Nmax * 0.025            # 25 mm cap eccentricity (bearing stiffeners over the column)
        return [('axial + cap eccentricity', interact(Nmax, Pc, Mu, Mc), f'Nu {Nmax:.0f} / φPn {Pc:.0f} kN, Mu {Mu:.1f} / φMn {Mc:.1f} kNm, L {Hc:.2f} m'),
                ('KL/r ≤ 200', kl / 200, f'KL/r {kl:.0f}')]
    sc, ch = pick([x for x in SHS_ALL if LIB[x]['h'] == LIB[x]['b'] and LIB[x]['h'] <= 100], fc)
    record('CM_CS', sc, ch, f'SHS inside the 100 mm walls, {len(colR)} columns, worst Nu {Nmax:.0f} kN')
    BASE_R['CM_CS'] = (Nmax, 0.0, 0.02 * Nmax)
    onB = [v for k, v in RC.items() if k[1] not in lines[k[0]]['cols']]
    return max(d for d, l in onB), max(l for d, l in onB)
BASE_R = globals().get('BASE_R', {})
if ECO:
    CM_ON_B = cm_eco(); CM_PD = CM_PL = 0.0                                          # mezz no longer on the lobby wind post
else:
    CM_PD, CM_PL = cm()
    # reaction of the mezz on column B/4, B/5 (primary beam end, 1 beam line at x 14.6 + half of the edge line)
    CM_ON_B = (CM_PD * 2 * 0.5 + CM_PD * 2 * 0.45, CM_PL * 2 * 0.5 + CM_PL * 2 * 0.45)

# --- bridge
def br():
    Lb_ = 4.66 if ECO else 6.95
    s, ch = pick(H_ALL, lambda s: beam_check(s, Lb_, (DL_SLAB + DL_SDL) * 1.0 + 0.65 + 0.3, LL_CM * 1.0), maxdepth=350)
    record('BR_B', s, ch, f'span {Lb_} m, trib 1.0 m + glass partition 0.65 kN/m + guard')
    s, ch = pick(H_ALL, lambda s: beam_check(s, 1.95, (DL_SLAB + DL_SDL) * 1.8, LL_CM * 1.8), maxdepth=250); record('BR_J', s, ch, 'span 1.95 m @ 1.8 m')
br()

# --- stairs
def stairs():
    wDs, b = 1.2, 0.95 / 2          # tread pan + finish kPa (plan), half width per stringer
    s, ch = pick(H_ALL if ECO else H_ALL + C_ALL, lambda s: beam_check(s, 4.45, wDs * b + 0.3, LL * b), maxdepth=250)
    record('ST_STR', s, ch, 'lower flight horizontal span 4.45 m (upper 3.71 m), plan loads')
    Pst = (1.2 * wDs * b + 1.6 * LL * b) * 4.45 / 2
    s, ch = pick(H_ALL, lambda s: beam_check(s, 2.1, (wDs + 0.5) * 0.45, LL * 0.45, pD=[(0.3, wDs * b * 4.45 / 2), (0.75, wDs * b * 4.45 / 2)],
                                             pL=[(0.3, LL * b * 4.45 / 2), (0.75, LL * b * 4.45 / 2)]), maxdepth=250)
    record('ST_LB', s, ch, 'landing beam span 2.1 m with 2 stringer reactions')
    def fp(s):
        Nu = 2 * 2 * Pst * 0.5; Pc, kl = comp_simple(LIB[s], FY, 2.7e3); return [('axial', Nu / Pc, f'Nu {Nu:.0f} / φPn {Pc:.0f} kN')]
    s, ch = pick([x for x in SHS_ALL if LIB[x]['h'] == LIB[x]['b']], fp, mindepth=100); record('ST_POST', s, ch, 'landing post H 2.7 m')
    # spiral: 18 treads, each 0.209 m2, 220 deg sweep, column tied at head to the bridge beam
    At = 0.5 * 1.4 ** 2 * math.radians(220) / 18
    wt = 1.2 * 1.0 + 1.6 * LL; Ptot = 18 * At * wt + 1.2 * 3.0
    Mov = 18 * At * wt * 0.93 * math.sin(math.radians(110)) / math.radians(110)
    def fsc(s):
        p = LIB[s]; Pc, kl = comp_simple(p, FY_STK, 4.2e3); Mc = flex_hss(p, FY_STK)
        return [('axial + overturning', interact(Ptot, Pc, Mov * 0.6, Mc), f'Nu {Ptot:.0f} kN, Mu {Mov*0.6:.1f} kNm (propped head)')]
    s, ch = pick(CHS_ALL, fsc, mindepth=160); record('SP_COL', s, ch, 'CHS centre column, head tied to the bridge south beam')
    def fa(s):
        p = LIB[s]; Mu = wt * At * 1.3 * 2 / 3 + 1.6 * 1.3 * 1.25
        return [('cantilever arm', Mu / flex_I(p, FY, 1.3e3), f'Mu {Mu:.2f} kNm (tread + 1.3 kN point at tip)')]
    s, ch = pick(H_ALL, fa); record('SP_ARM', s, ch, 'tread arm cantilever 1.29 m')
stairs()

# ================================================================ 3. wind posts (gable, clerestory, B lobby)
def post(grp, Ltot, braced_at, trib, qref, P_extra=(0.0, 0.0), N_D=5.0, N_L=0.0):
    w = (0.75 + CPI) * qref * trib
    spans = [(braced_at[i + 1] - braced_at[i]) for i in range(len(braced_at) - 1)]
    def fn(s):
        p = LIB[s]; out = []
        for Ls in spans:
            Mu = 1.6 * w * Ls ** 2 / 8 + 1.6 * P_extra[0] * Ls / 4
            Nu = 1.2 * (N_D + p['kgm'] * g9 * Ltot) + 0.5 * N_L
            Pc, kl = comp_I(p, FY, Ls * 1000, 1.5e3)
            out.append((f'span {Ls:.1f} m wind + axial', interact(Nu, Pc, Mu, flex_I(p, FY, 3.0e3)), f'Mu {Mu:.1f} kNm, Nu {Nu:.0f} kN'))
            d = 5 * w * Ls ** 4 / (384 * E * p['Ix'] * 1e-9); out.append((f'deflection span {Ls:.1f}', d / (Ls / 180), f'{d*1000:.0f} mm vs L/180'))
            Nu2 = 1.2 * (N_D + p['kgm'] * g9 * Ltot) + 1.6 * N_L
            out.append((f'gravity 1.2D+1.6L', Nu2 / Pc, f'Nu {Nu2:.0f} kN'))
        return out
    s, ch = pick(H_ALL, fn, maxdepth=250 if ECO else None); record(grp, s, ch, f'spans {spans}, trib {trib} m, wind {(0.75+CPI)*qref:.2f} kPa')
RgD_bdS = ((wD_bd * sj_bd) * Lj_bd / 2 + wall_D * sj_bd * 0.79) / sj_bd * 3.7
RgL_bdS = (LL * sj_bd * Lj_bd / 2 + wall_L * sj_bd * 0.79) / sj_bd * 3.7
post('WP_G1', 15.8, [ZB, 6.0, 15.4], 3.7, qh_hi, P_extra=(3.3, 0), N_D=RgD_bdS + 0.15 * 3.7 * 15, N_L=RgL_bdS)
post('WP_G8', 7.8, [ZB, 7.4], 5.4, qh_lo, N_D=0.15 * 5.4 * 7.5)
post('WP_G4', 8.2, [0.0, 8.2], 5.4, qh_hi, N_D=0.15 * 5.4 * 8)
post('WP_B', 7.2, [ZB, 7.0], 4.5, qh_lo, N_D=0.15 * 4.5 * 7 + CM_PD * 0.5, N_L=CM_PL * 0.5)

# ================================================================ 4. portal frames (Direct Analysis Method)
FR = dict(HI_END=dict(grids=[0], E=15.0, base=OPT['BASE_HI'], b_roof=3.45, b_wall=3.45),
          HI=dict(grids=[1, 2], E=15.0, base=OPT['BASE_HI'], b_roof=6.9, b_wall=6.9),
          STEP=dict(grids=[3], E=15.0, base=OPT['BASE_HI'], b_roof=3.45, b_wall=3.45, low_b=4.5),
          LO_MEZZ=dict(grids=[4], E=7.0, base='pinned', b_roof=7.8, b_wall=7.8),
          LO=dict(grids=[5, 6], E=7.0, base='pinned', b_roof=6.6, b_wall=6.6),
          LO_END=dict(grids=[7], E=7.0, base='pinned', b_roof=3.3 + 0.5, b_wall=3.3))
PUR_KGM = LIB[SIZES['PUR']]['kgm']
ROOF_D = 0.15 + 0.20 + PUR_KGM * g9 / 1.175          # kPa
# climbing wall (rear, y 69.3-77.3, 5 lanes): auto-belay 12 kN at +13.0, 3 of 5 lanes active; share by grid
LANES = [70.1, 71.7, 73.3, 74.9, 76.5]
def lane_share(gi):
    g = GY[gi]; sh = []
    for y in LANES:
        if GY[max(gi - 1, 0)] <= y <= g and gi > 0: sh.append((y - GY[gi - 1]) / (g - GY[gi - 1]))
        elif g <= y <= GY[gi + 1]: sh.append((GY[gi + 1] - y) / (GY[gi + 1] - g))
        else: sh.append(0)
    return sum(sorted(sh, reverse=True)[:3])
CW_V = {gi: 12.0 * lane_share(gi) for gi in (0, 1, 2)}

def build_frame(key, gi, col, raf, lraf=None):
    cf = FR[key]; E_ = cf['E']; g = GY[gi]
    pc, pr = LIB[col], LIB[raf]; hc, dr = pc['h'] / 1000, pr['h'] / 1000
    xA, xB = XFA + hc / 2, XFB - hc / 2
    f = Frame(); Es = E * 1e3
    zr = lambda x: tos(x, E_) - dr / 2
    nA0, nB0 = f.node(xA, ZB), f.node(xB, ZB)
    nAk, nBk = f.node(xA, zr(xA)), f.node(xB, zr(xB))
    if cf['base'] == 'fixed': f.support(nA0); f.support(nB0)
    else: f.support(nA0, True, True, False); f.support(nB0, True, True, False)
    # column nodes at load points
    zA = [ZB]; zB = [ZB]
    zdeck = {67.75: 3.4, 74.65: 3.4, 81.55: 3.8, 88.45: 4.2, 97.45: 4.2, 104.05: 3.8, 110.65: 3.6, 117.25: 3.4}[g] - 0.14 - 0.15
    zA.append(zdeck)
    if gi in (3, 4): zB.append(4.06 - 0.2)
    if gi in (0, 1, 2): zB += [4.0, 8.5, 13.0]
    if gi == 3: zA.append(zr(xA) - (15 - 7)); zB.append(zr(xB) - 8)        # low rafter at +7
    zA = sorted(set(zA + [zr(xA)])); zB = sorted(set(zB + [zr(xB)]))
    cols = []
    for x, zs in ((xA, zA), (xB, zB)):
        ns = [f.node(x, z) for z in zs]
        for a, b in zip(ns[:-1], ns[1:]):
            cols.append(f.elem(a, b, Es, pc['A'] * 1e-6, pc['Ix'] * 1e-12, 'col', meta=dict(side='A' if x < 6 else 'B')))
    # rafter with haunch (2 sub-elements per side, 2.2 m)
    xs = [xA, xA + 1.1, xA + 2.2, xA + 5.0, XR, xB - 5.0, xB - 2.2, xB - 1.1, xB]
    rn = [f.node(x, zr(x)) for x in xs]
    raf_el = []
    hn = built_I(pr['h'] * 1.75, pr['b'], pr['tw'], pr['tf']); hn2 = built_I(pr['h'] * 1.25, pr['b'], pr['tw'], pr['tf'])
    for k, (a, b) in enumerate(zip(rn[:-1], rn[1:])):
        pp = hn if k in (0, 7) else (hn2 if k in (1, 6) else pr)
        raf_el.append(f.elem(a, b, Es, pp['A'] * 1e-6, pp['Ix'] * 1e-12, 'haunch' if k in (0, 1, 6, 7) else 'raf', meta=dict(k=k)))
    els_low = []
    if lraf:  # step frame: low rafter pinned to the high columns at +7
        pl = LIB[lraf]; dl = pl['h'] / 1000; zl = lambda x: tos(x, 7.0) - dl / 2
        ln = [None, f.node(XR, zl(XR)), None]
        ln[0] = f.node(xA, zA[[abs(z - zl(xA)) for z in zA].index(min(abs(z - zl(xA)) for z in zA))])
        ln[2] = f.node(xB, zB[[abs(z - zl(xB)) for z in zB].index(min(abs(z - zl(xB)) for z in zB))])
        els_low.append(f.elem(ln[0], ln[1], Es, pl['A'] * 1e-6, pl['Ix'] * 1e-12, 'lraf', rel=(True, False)))
        els_low.append(f.elem(ln[1], ln[2], Es, pl['A'] * 1e-6, pl['Ix'] * 1e-12, 'lraf', rel=(False, True)))
    # ---- loads
    br_, bw = cf['b_roof'], cf['b_wall']
    for e in raf_el:
        f.udl('D', e, wz=-ROOF_D * br_, proj=True); f.udl('Lr', e, wz=-0.30 * br_, proj=True)
        f.udl('D', e, wz=-pr['kgm'] * g9)
    for e in cols: f.udl('D', e, wz=-pc['kgm'] * g9 - 0.15 * bw)                # self + girts/cladding
    for e in els_low:
        lb = cf['low_b']; f.udl('D', e, wz=-ROOF_D * lb, proj=True); f.udl('Lr', e, wz=-0.30 * lb, proj=True); f.udl('D', e, wz=-LIB[lraf]['kgm'] * g9)
    # front L2 on column A (deck level), eccentric to the inner face
    RD, RL = fl2_on_A(g); e_ = hc / 2 + 0.08; nd = f.node(xA, zdeck)
    f.load_node('D', nd, fz=-RD, my=-RD * e_); f.load_node('L', nd, fz=-RL, my=-RL * e_)
    if gi in (3, 4):
        nm = f.node(xB, 4.06 - 0.2); f.load_node('D', nm, fz=-CM_ON_B[0], my=CM_ON_B[0] * (hc / 2 + 0.08)); f.load_node('L', nm, fz=-CM_ON_B[1], my=CM_ON_B[1] * (hc / 2 + 0.08))
    if gi in (0, 1, 2):          # climbing wall: auto-belay vertical at +13 on an arm 0.75 m off the face, 15 deg lean
        V = CW_V[gi]; n13 = f.node(xB, 13.0); f.load_node('L', n13, fz=-V, fx=-0.26 * V, my=V * (hc / 2 + 0.75))
        for z, H_ in ((4.0, 1.5), (8.5, 1.5), (13.0, 1.5)):          # wall dead-load overturning ties
            f.load_node('D', f.node(xB, z), fx=-H_ * (1 if gi == 1 else 0.5))
    # wind: 4 transverse cases + 1 longitudinal uplift case
    qh = qh_hi if E_ > 10 else qh_lo
    def wind(case, sgn, cpi):
        # sgn +1 wind from street (A windward), -1 from rear
        ww, lw = 0.75, -0.55
        pA = (ww if sgn > 0 else lw) - cpi; pB = (lw if sgn > 0 else ww) - cpi     # + toward building on that face
        for e in cols:
            side = f.El[e]['meta']['side']
            if side == 'A': f.udl(case, e, wx=pA * qh * bw)                       # pressure on A pushes +x
            else: f.udl(case, e, wx=-pB * qh * bw)                                # pressure on B pushes -x
        for e in raf_el:
            k = f.El[e]['meta']['k']; windward = (k < 4) == (sgn > 0)
            cp = (-1.3 if windward else -0.7) - cpi
            f.udl(case, e, wn=-cp * qh * br_)                                    # suction -> +local y (up)
        for e in els_low:
            f.udl(case, e, wn=(1.3 + cpi) * qh * cf['low_b'])
    wind('W1', +1, 0.3); wind('W2', +1, -0.3); wind('W3', -1, 0.3); wind('W4', -1, -0.3)
    for e in cols: f.udl('W5', e, wx=(1.0 if f.El[e]['meta']['side'] == 'B' else -1.0) * (0.7 + 0.3) * qh * bw)
    for e in raf_el + els_low: f.udl('W5', e, wn=(1.3 + 0.3) * qh * br_)
    return f, cols, raf_el, els_low, (nAk, nBk), (xA, xB)

COMBOS = [('1.4D', {'D': 1.4}), ('1.2D+1.6L+0.5Lr', {'D': 1.2, 'L': 1.6, 'Lr': 0.5}), ('1.2D+1.6Lr+0.5L', {'D': 1.2, 'Lr': 1.6, 'L': 0.5})]
for w in ('W1', 'W2', 'W3', 'W4', 'W5'):
    COMBOS.append((f'1.2D+1.6{w}+0.5L+0.5Lr', {'D': 1.2, w: 1.6, 'L': 0.5, 'Lr': 0.5}))
    COMBOS.append((f'0.9D+1.6{w}', {'D': 0.9, w: 1.6}))

def check_frame(key, col, raf, lraf=None, detail=False):
    worst = []; res_all = {}
    for gi in FR[key]['grids']:
        f, cols, rafs, lows, knees, (xA, xB) = build_frame(key, gi, col, raf, lraf)
        pc, pr = LIB[col], LIB[raf]; E_ = FR[key]['E']
        Hcol = tos(xA, E_) - ZB
        env = {}
        reactions = {}
        for cname, combo in COMBOS:
            # notional loads from a first-order pass
            r0 = f.solve(combo, pdelta=False, red=1.0)
            grav = sum(abs(v) for k, v in combo.items() if k in ('D', 'L', 'Lr'))
            Y = 0.0
            for e in rafs + cols + lows:
                pass
            # total factored vertical load = sum of vertical base reactions
            Ksum = 0.0
            f.nl.pop('N', None)
            Vtot = 0.0
            for nd in list(f.fix):
                pass
            # approximate: vertical load = sum of element loads
            Vtot = sum(abs(fac) * tot for case, fac in combo.items() for tot in [case_total(f, case)] if case in ('D', 'L', 'Lr'))
            c2 = dict(combo)
            if not any(k.startswith('W') for k in combo):
                f.load_node('N', knees[0], fx=0.002 * Vtot / 2); f.load_node('N', knees[1], fx=0.002 * Vtot / 2); c2['N'] = 1.0
            r = f.solve(c2, pdelta=True, red=0.8)
            if detail:
                # base reactions (first-order, full stiffness, unfactored per case are produced separately)
                pass
            for e in cols + rafs + lows:
                tag = f.El[e]['tag']
                for st in f.stations(e, r, c2, 7):
                    k = (tag, e)
                    env.setdefault(k, []).append((st[1], st[2], st[3], cname))
        # member checks
        Fy = FY
        for (tag, e), lst in env.items():
            if tag == 'col':
                p = pc; L = Hcol; Lb = 3.2
                Pc, kl = comp_I(p, Fy, L * 1000, Lb * 1000); Mc = flex_I(p, Fy, Lb * 1000); Vc = shear_I(p, Fy)
            elif tag in ('raf', 'haunch'):
                p = pr if tag == 'raf' else built_I(pr['h'] * (1.75 if f.El[e]['meta']['k'] in (0, 7) else 1.25), pr['b'], pr['tw'], pr['tf'])
                if tag == 'haunch': p['hw_clear'] = p['h'] - 2 * p['tf']
                L = 10.9; Lb = 2.35
                Pc, kl = comp_I(p, Fy, L * 1000, Lb * 1000); Mc = flex_I(p, Fy, Lb * 1000); Vc = shear_I(p, Fy)
            else:
                p = LIB[lraf]; L = 10.9; Lb = 2.35
                Pc, kl = comp_I(p, Fy, L * 1000, Lb * 1000); Mc = flex_I(p, Fy, Lb * 1000); Vc = shear_I(p, Fy)
            for N_, V_, M_, cn in lst:
                ur = interact(-N_ if N_ < 0 else 0.0, Pc, M_, Mc) if N_ < 0 else abs(M_) / Mc + 0 * N_
                worst.append((tag, ur, f'grid {gi+1} {cn}: Nu {-N_:.0f} kN / φPn {Pc:.0f}, Mu {abs(M_):.0f} / φMn {Mc:.0f} kNm', cn))
                worst.append((tag + ' shear', abs(V_) / Vc, f'grid {gi+1} {cn}: Vu {abs(V_):.0f} / φVn {Vc:.0f} kN', cn))
        # serviceability: drift under 1.0W (full EI, 1st order), rafter deflection under Lr
        lim = (Hcol / 200) if E_ > 10 else (Hcol / 150)
        for w in ('W1', 'W2', 'W3', 'W4'):
            r = f.solve({w: 1.0}, pdelta=False, red=1.0)
            d = max(abs(r['U'][3 * knees[0]]), abs(r['U'][3 * knees[1]]))
            worst.append(('drift', d / lim, f'grid {gi+1} {w}: {d*1000:.0f} mm vs H/{200 if E_>10 else 150} = {lim*1000:.0f}', w))
        r = f.solve({'Lr': 1.0}, pdelta=False, red=1.0); nR = f.node(XR, tos(XR, E_) - pr['h'] / 2000)
        dz = abs(r['U'][3 * nR + 1]); limr = 21.4 / 240
        worst.append(('rafter deflection Lr', dz / limr, f'grid {gi+1}: {dz*1000:.0f} mm vs L/240 = {limr*1000:.0f}', 'Lr'))
        if detail:
            reac = {}
            for case in ('D', 'L', 'Lr', 'W1', 'W2', 'W3', 'W4', 'W5'):
                r = f.solve({case: 1.0}, pdelta=False, red=1.0)
                # reactions from element end forces at support nodes
                R = {}
                for nd in f.fix:
                    RR = np.zeros(3)
                    for ei, el in enumerate(f.El):
                        k, T, L_ = f._kl(el, 0, 1.0)
                        if el['i'] == nd or el['j'] == nd:
                            fg = T.T @ r['ends'][ei]
                            RR += fg[:3] if el['i'] == nd else fg[3:]
                    for nd2, v in f.nl.get(case, {}).items():
                        if nd2 == nd: RR -= v
                    R['A' if f.N[nd][0] < 6 else 'B'] = [round(float(RR[0]), 1), round(float(RR[1]), 1), round(float(RR[2]), 1)]
                reac[case] = R
            res_all[GY[gi]] = reac
    return worst, res_all

def case_total(f, case):
    tot = 0.0
    for el in f.El:
        L, c, s = f._geom(el)
        for ld in el['loads']:
            if ld[0] != case: continue
            if ld[1] == 'u': tot += abs(ld[2]) * (L * abs(c) if ld[3] else L)
            else: tot += abs(ld[4])
    for n_, v in f.nl.get(case, {}).items(): tot += abs(v[1])
    return tot

def design_frame(key):
    hi = FR[key]['E'] > 10
    HC = H_ALL + (BH_ALL if OPT['FRAME'] == 'built' else [])
    cc = [s for s in HC if (LIB[s]['h'] >= 400 if hi else LIB[s]['h'] >= 250) and LIB[s]['h'] <= 600 and LIB[s]['b'] >= 150]
    rc = [s for s in HC if LIB[s]['h'] >= 250 and LIB[s]['h'] <= 600 and LIB[s]['b'] >= 150]
    lc = [s for s in H_ALL if 250 <= LIB[s]['h'] <= 500] if key == 'STEP' else [None]
    best = None
    pairs = sorted(itertools.product(cc, rc, lc), key=lambda t: 2 * 15 * cost(t[0]) + 22 * cost(t[1]) + (22 * cost(t[2]) if t[2] else 0))
    if OPT['FRAME'] == 'built':          # search window: 55-100 % of the rolled frame weight (rolled result from out/sizes.json)
        ref_ = json.load(open(os.path.join(paths.H, '..', 'out', 'sizes.json')))
        wt = lambda t: 2 * 15 * LIB[t[0]]['kgm'] + 22 * LIB[t[1]]['kgm'] + (22 * LIB[t[2]]['kgm'] if t[2] else 0)
        r0 = wt((ref_[f'MF_{key}_COL'], ref_[f'MF_{key}_RAF'], ref_.get('MF_STEP_LRAF') if key == 'STEP' else None))
        pairs = [t for t in pairs if 0.55 * r0 <= wt(t) <= 1.0 * r0] + [(ref_[f'MF_{key}_COL'], ref_[f'MF_{key}_RAF'], lc[0] if key != 'STEP' else ref_['MF_STEP_LRAF'])]
    tried = 0
    for col, raf, lr in pairs:
        tried += 1
        w, _ = check_frame(key, col, raf, lr)
        ur = max(x[1] for x in w)
        if best is None or ur < best[3]: best = (col, raf, lr, ur)
        if ur <= OPT['ULIM']:
            best = (col, raf, lr, ur); break
        if tried > (2500 if OPT['FRAME'] == 'built' else 400): break
    if best[3] > OPT['ULIM'] and OPT['FRAME'] == 'built':   # no built-up pair passes in the window -> rolled H for this frame
        rp = [t for t in sorted(itertools.product([s for s in cc if s in H_ALL], [s for s in rc if s in H_ALL], lc), key=wt)]
        for i, (col, raf, lr) in enumerate(rp[:400]):
            tried += 1; w, _ = check_frame(key, col, raf, lr); ur = max(x[1] for x in w)
            if ur <= OPT['ULIM']: best = (col, raf, lr, ur); break
    col, raf, lr, ur = best
    w, reac = check_frame(key, col, raf, lr, detail=True)
    def top(tag):
        xs = [x for x in w if x[0].startswith(tag)]
        return max(xs, key=lambda x: x[1]) if xs else None
    checks = []
    for tag, nm in (('col', 'column N+M (H1-1)'), ('col shear', 'column shear'), ('raf', 'rafter N+M'), ('raf shear', 'rafter shear'),
                    ('haunch', 'haunch N+M'), ('lraf', 'low rafter N+M'), ('drift', 'drift'), ('rafter deflection', 'rafter deflection')):
        t = top(tag)
        if t: checks.append((nm, t[1], t[2]))
    SIZES[f'MF_{key}_COL'] = col; SIZES[f'MF_{key}_RAF'] = raf
    if lr: SIZES['MF_STEP_LRAF'] = lr
    CALC[f'MF_{key}_COL'] = dict(sec=col, ur=round(max(c[1] for c in checks if 'column' in c[0] or c[0] == 'drift'), 3),
                                 checks=[(c[0], round(c[1], 3), c[2]) for c in checks], note=f'frame {key}: grids {[g+1 for g in FR[key]["grids"]]}, base {FR[key]["base"]}',
                                 reactions=reac)
    CALC[f'MF_{key}_RAF'] = dict(sec=raf, ur=round(max(c[1] for c in checks if 'rafter' in c[0] or 'haunch' in c[0]), 3), checks=[], note=f'see MF_{key}_COL')
    if lr: CALC['MF_STEP_LRAF'] = dict(sec=lr, ur=round(max(c[1] for c in checks if 'low rafter' in c[0]), 3), checks=[], note='see MF_STEP_COL')
    print(f'frame {key}: col {col} raf {raf} {lr or ""} UR {ur:.2f} ({tried} tried)')
for k in FR: design_frame(k)

# ================================================================ 5. bracing (longitudinal wind, factored)
A_g1 = 21.7 * (15.0 - 0.2) + 0.5 * 21.7 * 0.95 + 21.7 * 0.9      # gable 1 incl. parapet
A_g8 = 21.7 * (7.0 - 0.2) + 0.5 * 21.7 * 0.95 + 21.7 * 0.9
A_g4 = 21.7 * 8.5
F_hi = 1.6 * (0.75 + 0.55) * qh_hi * max(A_g1, A_g4); F_lo = 1.6 * (0.75 + 0.55) * qh_lo * A_g8
roof_hi, roof_lo = 0.55 * F_hi, 0.55 * F_lo
eave_hi, eave_lo = roof_hi / 2, roof_lo / 2
def rod_pick(grp, T, L, note):
    s, ch = pick(RB_ALL, lambda s: [('tension (threaded)', T / tension(LIB[s], FY_ROD, FU_ROD, True), f'Tu {T:.0f} kN, L {L:.1f} m')])
    record(grp, s, ch, note)
dg_roof = math.hypot(5.42, 6.9)
rod_pick('ROD_ROOF_HI', eave_hi * dg_roof / 6.9, dg_roof, f'high roof X-brace: gable force {F_hi:.0f} kN, 55 % to roof, panel shear {eave_hi:.0f} kN')
rod_pick('ROD_ROOF_LO', eave_lo * math.hypot(5.42, 6.6) / 6.6, math.hypot(5.42, 6.6), f'low roof X-brace: gable 8 force {F_lo:.0f} kN')
dg_w = math.hypot(6.9, 8.0)
# bay 3-4: force too high for a single rod -> CHS X (tension + compression, diagonals connected at the crossing)
Nd = (eave_hi + eave_lo) * dg_w / 6.9 / 2
s, ch = pick(CHS_ALL, lambda s: [('compression diagonal (Lc = L/2)', Nd / comp_simple(LIB[s], FY_STK, dg_w * 500)[0], f'Nu {Nd:.0f} kN, Lc {dg_w/2:.2f} m'),
                                 ('tension diagonal', Nd / tension(LIB[s], FY_STK, FU), f'Tu {Nd:.0f} kN'),
                                 ('KL/r ≤ 200', comp_simple(LIB[s], FY_STK, dg_w * 500)[1] / 200, '')])
record('ROD_WALL_HI', s, ch, f'CHS X-brace bay 3-4 (A and B), tension + compression: eave {eave_hi:.0f} kN + low-zone line A {eave_lo:.0f} kN')
rod_pick('ROD_WALL_LO', eave_lo * math.hypot(6.6, 6.8) / 6.6, math.hypot(6.6, 6.8), 'wall X-brace line B bay 7-8')
def strut(grp, N, L, cands, note):
    s, ch = pick(cands, lambda s: [('compression', N / (comp_simple(LIB[s], FY_STK, L * 1000)[0] if LIB[s]['t'] != 'C' else comp_C(LIB[s], FY_CF, L * 1000, L * 500)[0]), f'Nu {N:.0f} kN, L {L} m'),
                                   ('KL/r ≤ 200', (comp_simple(LIB[s], FY, L * 1000)[1] if LIB[s]['t'] != 'C' else 0) / 200, '')])
    record(grp, s, ch, note)
strut('STRUT_ROOF', eave_hi / 2, 6.9, CHS_ALL, 'roof strut at panel points (gable post reactions)')
strut('STRUT_WALL', eave_hi + eave_lo, 6.9, CHS_ALL + SHS_ALL, 'wall strut at +7.0 / +7.6 tiers')
strut('EAVE_HI', eave_hi, 6.9, CHS_ALL + SHS_ALL, 'eave strut grid 1 -> bay 3-4 (compression from roof bracing)')
strut('EAVE_LO', eave_lo, 9.0, CHS_ALL + SHS_ALL, 'low eave strut line A, 4 bays (9.0 m lobby bay governs) into node A/4')

# ================================================================ 4. secondary members (every member built must have a check)
SECOF = {}
BASE_R = dict(BASE_R)                 # factored base reactions (N max, N min, V) of the secondary posts -> connections base plates
for m_ in MEM: SECOF.setdefault(m_['grp'], m_['sec'])
GRPS = set(SECOF)
def verify(grp, checks, note):
    if grp in GRPS: record(grp, SECOF[grp], checks, note)
# 4a sag rods (Z / C purlins): downslope component + Z-section lateral thrust (~0.10 W, AISI D6.3.1 order) accumulated eave -> ridge
if 'SAG' in GRPS:
    sp_ = OPT['PUR_SP']; n_p = math.ceil(10.84 / math.cos(math.radians(5)) / sp_)
    w_g = 1.2 * ((0.15 + 0.20) * sp_ + LIB[SIZES.get('PUR9', 'C200x75x25x4.5')]['kgm'] * g9) + 1.6 * 0.30 * sp_
    ns_ = 1 if OPT['PUR'] == 'Z' else 2
    Wp = w_g * 9.0 * (0.625 if ns_ == 1 else 0.367)              # purlin reaction at the sag line, 9.0 m bay governs
    T_ = n_p * Wp * (math.sin(math.radians(5)) + 0.10)
    w_u = 1.6 * (1.3 + CPI) * qh_hi * sp_ - 0.9 * (0.15 + 0.20) * sp_
    Tu_ = n_p * w_u * 9.0 * (0.625 if ns_ == 1 else 0.367) * 0.10
    p_ = LIB[SECOF['SAG']]; Tc = tension(p_, FY_ROD, FU_ROD, True)
    verify('SAG', [('tension gravity 1.2D+1.6Lr', T_ / Tc, f'Tu {T_:.1f} / φTn {Tc:.1f} kN ({n_p} purlins x {Wp:.1f} kN x (sin5° + 0.10))'),
                   ('tension uplift 0.9D+1.6W', Tu_ / Tc, f'Tu {Tu_:.1f} kN (Z thrust 0.10 W)')],
           f'{ns_} sag row(s), eave -> ridge, ridge ends tied across (balanced), threaded ends')
# 4b guards (มยผ./ASCE 7-16 4.5: 0.75 kN/m or 0.9 kN point at the top, any direction; factored as L 1.6)
GL, GP = 0.75, 0.9
if 'MISC_HR' in GRPS:
    p_ = LIB[SECOF['MISC_HR']]; Mc = 0.9 * FY_STK * p_['Zx'] / 1e6; spn = 1.2
    Mu1 = 1.6 * GL * spn ** 2 / 8; Mu2 = 1.6 * GP * spn / 4
    EI = E * p_['Ix'] * 1e-9; dl = max(GL * spn ** 4 * 5 / 384, GP * spn ** 3 / 48) / EI
    verify('MISC_HR', [('flexure line load', Mu1 / Mc, f'Mu {Mu1:.2f} / φMn {Mc:.2f} kNm, post spacing {spn} m'),
                       ('flexure point load', Mu2 / Mc, f'Mu {Mu2:.2f} kNm'), ('deflection', dl / (spn / 120), f'{dl*1000:.1f} mm vs L/120')],
           'top rail continuous over posts @ <= 1.2 m (deck, walkway) / one tread (spiral, 0.41-0.51 m); checked as simple span 1.2 m')
def guard_post(grp, h, sp, note):
    if grp not in GRPS: return
    p_ = LIB[SECOF[grp]]; Mc = flex_hss(p_, FY)
    Mu = 1.6 * max(GL * sp, GP) * h
    EI = E * p_['Ix'] * 1e-9; d = max(GL * sp, GP) * h ** 3 / (3 * EI)
    verify(grp, [('cantilever flexure', Mu / Mc, f'Mu {Mu:.2f} / φMn {Mc:.2f} kNm, h {h} m'), ('deflection top', d / (h / 60), f'{d*1000:.1f} mm vs h/60')], note)
def _len(m): return float(np.linalg.norm(np.subtract(m['p1'], m['p0'])))
hHP = max([_len(m) for m in MEM if m['grp'] == 'MISC_HP'] or [1.1]); hHB = max([_len(m) for m in MEM if m['grp'] == 'MISC_HB'] or [0.95])
sHB = max([_len(m) for m in MEM if m['grp'] == 'MISC_HR' and 'helical' in m['role']] or [0.51])
guard_post('MISC_HP', round(hHP, 2), 1.2, f'guard post cantilever from the beam / joist top flange, h {hHP:.2f} m max (top of steel -> rail), posts @ <= 1.2 m (base plate checked in connections)')
guard_post('MISC_HB', round(hHB, 2), round(sHB, 2), f'spiral baluster on each tread arm tip, h {hHB:.2f} m, rail span {sHB:.2f} m; the tread plate welded to arm + column takes the base torsion')
if 'MISC_HI' in GRPS:     # eco guard infill bar: 0.22 kN on any 0.09 m2 (ASCE 7-16 4.5.1.2), simple span between the rails
    p_ = LIB[SECOF['MISC_HI']]; Lb_ = max(_len(m) for m in MEM if m['grp'] == 'MISC_HI'); Mc = 0.9 * FY_STK * p_['Zx'] / 1e6
    Mu = 1.6 * 0.22 * Lb_ / 4; dl = 0.22 * Lb_ ** 3 / (48 * E * p_['Ix'] * 1e-9)
    verify('MISC_HI', [('flexure 0.22 kN mid-span', Mu / Mc, f'Mu {Mu:.3f} / φMn {Mc:.3f} kNm, L {Lb_:.2f} m'), ('deflection', dl / (Lb_ / 60), f'{dl*1000:.1f} mm vs L/60')],
           'guard infill bars @ <= 110 mm (clear < 100 mm), welded to the top and bottom rails')
# 4c courtyard glass frame (wind normal to the glass, depth normal to the glass)
if 'MISC_GF' in GRPS:
    p_ = LIB[SECOF['MISC_GF']]; qg = (0.75 + CPI) * q * Ce(8.4) * 1.15; Mc = flex_hss(p_, FY)
    out_ = []
    for nm, Lg, trib in (('mullion', 4.2, 1.425), ('head', 2.85, 2.1)):
        w = qg * trib; Mu = 1.6 * w * Lg ** 2 / 8; EI = E * p_['Ix'] * 1e-9; d = 5 * w * Lg ** 4 / (384 * EI)
        out_ += [(f'{nm} flexure 1.6W', Mu / Mc, f'Mu {Mu:.2f} / φMn {Mc:.2f} kNm, L {Lg} m, trib {trib} m'), (f'{nm} deflection W', d / (Lg / 175), f'{d*1000:.1f} mm vs L/175')]
    verify('MISC_GF', out_, f'courtyard glass +4.2 -> +8.4, wind {qg:.2f} kPa (wall + internal, edge 1.15), glass dead load on the sill')
# 4d bridge NW post
if 'BR_P' in GRPS:
    p_ = LIB[SECOF['BR_P']]; A_ = (6.81 - 2.10) * 1.90 / 3
    Nu = (1.2 * (DL_SLAB + DL_SDL) + 1.6 * LL_CM) * A_ + 1.2 * 0.95 * 4.66 / 2; BASE_R['BR_P'] = (Nu, 0.0, 0.02 * Nu)
    Pc, kl = comp_simple(p_, FY, 2.85e3)
    verify('BR_P', [('axial', Nu / Pc, f'Nu {Nu:.0f} / φPn {Pc:.0f} kN, L 2.85 m'), ('KL/r ≤ 200', kl / 200, f'KL/r {kl:.0f}')],
           f'trib 1/3 of the walkway {A_:.1f} m2 + guard')
# 4e eco spirals: geometry of model/eco (SP1 R 1.3, 26 treads, 560°, +1.0 -> +6.3; SP2 R 1.9, 16 treads, 180°, +1.0 -> +4.2 + walkway)
if ECO and 'SP_COL' in GRPS:
    wt = 1.2 * 1.2 + 1.6 * LL
    def sp_checks(scol, sarm):
        cs, ar = [], []
        pc_, pa_ = LIB[scol], LIB[sarm]
        for tag, r_, n_, sw_, H_, Pcap in (('SP1', 1.30, 26, 560, 6.3, 0.0), ('SP2', 1.90, 16, 180, 3.2, (1.2 * 3.6 + 1.6 * LL_CM) * (6.81 - 2.10) * 1.90 / 3)):
            At = 0.5 * r_ ** 2 * math.radians(sw_) / n_
            n180 = min(n_ - 1, n_ * 180 / sw_)                                     # worst pattern: half a turn loaded (n - 1 treads)
            Ptot = (n_ - 1) * At * wt + Pcap + 1.2 * pc_['kgm'] * g9 * (H_ + 1.0)
            Mov = n180 * At * wt * (2 / 3 * r_) * (2 / math.pi) * 0.6               # head propped (tie to girder / walkway)
            Pc, kl = comp_simple(pc_, FY_STK, H_ * 1e3); Mc = flex_hss(pc_, FY_STK)
            BASE_R['SP_COL'] = max(BASE_R.get('SP_COL', (0, 0, 0)), (Ptot, 0.0, 1.5 * Mov / H_ + 0.02 * Ptot))
            cs.append((f'{tag} axial + overturning', interact(Ptot, Pc, Mov, Mc), f'Nu {Ptot:.0f} / φPn {Pc:.0f} kN, Mu {Mov:.1f} / φMn {Mc:.1f} kNm, L {H_} m'))
            La = r_ - 0.11; Mu = wt * At * (2 / 3 * La) + 1.6 * 1.3 * La + 1.6 * GP * 0.0
            Ma = flex_hss(pa_, FY) if pa_['t'] == 'SHS' else flex_I(pa_, FY, La * 1e3, 1.0)
            EI = E * pa_['Ix'] * 1e-9; d = (1.2 * At + 1.3) * La ** 3 / (3 * EI)
            ar += [(f'{tag} arm flexure', Mu / Ma, f'Mu {Mu:.2f} / φMn {Ma:.2f} kNm, cantilever {La:.2f} m (tread + 1.3 kN at tip)'),
                   (f'{tag} arm deflection', d / (2 * La / 360), f'{d*1000:.1f} mm vs 2L/360')]
        return cs, ar
    # arms: RHS (Surf 6 Dec 2026: tube / plate cheaper per kg than rolled H), depth <= 150 under the tread
    sa_, _ = pick([x for x in SHS_ALL if LIB[x]['h'] <= 150 and LIB[x]['h'] >= LIB[x]['b']], lambda x: sp_checks(SECOF['SP_COL'], x)[1])
    sc_, cs = pick([x for x in CHS_ALL if LIB[x]['h'] >= 160], lambda x: sp_checks(x, sa_)[0])
    ar = sp_checks(sc_, sa_)[1]
    record('SP_COL', sc_, cs, 'eco spirals SP1 / SP2 (model/eco geometry), half-turn pattern load, head propped')
    record('SP_ARM', sa_, ar, 'eco spiral tread arms (RHS), SP2 governs (R 1.9)')

# 4f SP1 head tie (column top prop -> deck north girder): prop force of the half-turn pattern + 2 % of the column load
if ECO and 'SP_TIE' in GRPS:
    pc_ = LIB[SIZES['SP_COL']]; r_, n_, sw_, H_ = 1.30, 26, 560, 6.3
    At = 0.5 * r_ ** 2 * math.radians(sw_) / n_; n180 = n_ * 180 / sw_
    M0 = n180 * At * (1.2 * 1.2 + 1.6 * LL) * (2 / 3 * r_) * (2 / math.pi)
    Ptot = n_ * At * (1.2 * 1.2 + 1.6 * LL) + 1.2 * pc_['kgm'] * g9 * (H_ + 1.0)
    Nt = 1.5 * M0 / H_ + 0.02 * Ptot                                         # propped cantilever: prop = 3M/(2H)
    p_ = LIB[SECOF['SP_TIE']]; Lt = 1.35
    Pc, kl = comp_simple(p_, FY_STK, Lt * 1e3)
    verify('SP_TIE', [('axial (tension / compression)', Nt / Pc, f'Nu {Nt:.1f} / φPn {Pc:.0f} kN, L {Lt} m'), ('KL/r ≤ 200', kl / 200, f'KL/r {kl:.0f}')],
           f'SP1 column head prop: overturning of the half-turn pattern {M0:.1f} kNm over H {H_} m + 2 % of Nu {Ptot:.0f} kN')
# 4f2 SP1 head landing (eco 7 Dec 2026): A chord edge cantilever 1.15 m from the column (landing triangle + reaction of C +
# 1.3 kN at the tip), B column -> girder 1.23 m simple (strip 0.60 m), C girder -> A tip 0.70 m simple (strip 0.55 m)
if ECO and 'SP_LND' in GRPS:
    wt_ = 1.2 * 1.2 + 1.6 * LL; ws_ = 1.2 + LL
    def lnd_checks(x):
        p_ = LIB[x]; Ma = flex_hss(p_, FY); EI = E * p_['Ix'] * 1e-9; out_ = []
        LA, LB, LC = 1.15, 1.23, 0.70; Rc = wt_ * 0.55 * LC / 2; Rcs = ws_ * 0.55 * LC / 2
        MA = wt_ * 0.35 * LA / 2 + (Rc + 1.6 * 1.3) * LA; dA = ws_ * 0.35 * LA ** 3 / (8 * EI) + (Rcs + 1.3) * LA ** 3 / (3 * EI)
        MB = wt_ * 0.60 * LB ** 2 / 8; dB = 5 * ws_ * 0.60 * LB ** 4 / (384 * EI)
        MC = wt_ * 0.55 * LC ** 2 / 8
        return [('A flexure (cantilever)', MA / Ma, f'Mu {MA:.2f} / φMn {Ma:.2f} kNm, L {LA} m'), ('A deflection', dA / (2 * LA / 360), f'{dA*1000:.1f} mm vs 2L/360'),
                ('B flexure', MB / Ma, f'Mu {MB:.2f} / φMn {Ma:.2f} kNm, L {LB} m'), ('B deflection', dB / (LB / 360), f'{dB*1000:.1f} mm vs L/360'),
                ('C flexure', MC / Ma, f'Mu {MC:.2f} / φMn {Ma:.2f} kNm, L {LC} m')]
    sl_, ch_ = pick([x for x in SHS_ALL if LIB[x]['h'] <= 150 and LIB[x]['h'] >= LIB[x]['b']], lnd_checks)
    record('SP_LND', sl_, ch_, 'SP1 head landing bearers (SHS, top +6.18 under the landing plate), stair live load')
# 4g eco courtyard frame CY (side walls sheet + fins +4.2 -> +8.4, sheet panel on the glass line +4.25 -> +7.42)
BASE_Z = -0.20                                                             # top of pedestal (layout BASE)
def beam1d(zA, zB, zT, loads, EI):
    """beam on pins at zA, zB with overhang to zT; loads = [(z0, z1, w)] kN/m. returns Mmax, RA, RB, max deflection (span or tip)"""
    z = np.linspace(zA, zT, 801); dz = z[1] - z[0]
    w = np.zeros_like(z)
    for a, b, q_ in loads: w += np.where((z >= a) & (z <= b), q_, 0.0)
    W = np.trapezoid(w, z); Mw = np.trapezoid(w * (z - zA), z)
    RB = Mw / (zB - zA); RA = W - RB
    V = RA - np.concatenate([[0], np.cumsum((w[1:] + w[:-1]) / 2 * dz)]) + np.where(z > zB, RB, 0.0)
    M = np.concatenate([[0], np.cumsum((V[1:] + V[:-1]) / 2 * dz)])
    th = np.concatenate([[0], np.cumsum((M[1:] + M[:-1]) / 2 * dz)]) / EI
    y = np.concatenate([[0], np.cumsum((th[1:] + th[:-1]) / 2 * dz)])
    iB = np.argmin(abs(z - zB)); y = y - y[iB] * (z - zA) / (zB - zA)
    sp = z <= zB
    return float(abs(M).max()), RA, RB, float(abs(y[sp]).max()), float(abs(y[-1]))
if ECO and 'CY_P' in GRPS:
    z84 = Ce(8.4); p_side = 1.5 * q * z84                                   # free-standing wall, net Cf 1.5 (open front)
    p_back = (0.75 + CPI) * q * z84 * 1.15                                 # glass-line panel, edge zone
    L_side, L_back, L_fr, L_ov = 2.24 - 0.13, 5.02, 1.85, 0.37            # post faces -4.56 .. -2.32, back girts 90.42 .. 95.48, front overhang
    zP, zT = 7.05, 8.35                                                    # roof-level prop, post top
    # posts: y from the side wall (half the 2.24 m span + the 0.37 m front overhang), x on the back posts (half the 5.06 m panel)
    # and on the front posts (line A return girts, half of 1.85 m)
    def fpost(sn):
        p_ = LIB[sn]; EI = E * p_['Ix'] * 1e-9; Mc = flex_hss(p_, FY); out, R = [], []
        for nm, ty, tx in (('front', 1.12 + 0.37, 0.93), ('back', 1.12, 2.53)):
            My, Ry_b, Ry, dy, dyt = beam1d(BASE_Z, zP, zT, [(4.2, 8.4, p_side * ty)], EI)
            Mx, Rx_b, Rx, dx, dxt = beam1d(BASE_Z, zP, zT, [(4.25, 7.42 if nm == 'back' else 8.4, p_back * tx)], EI)
            G_ = 0.25 * ty * 4.2 + 0.15 * tx * 3.2 + (0.15 + 0.10) * 1.3 * 0.93 + p_['kgm'] * g9 * 8.6 + 3 * LIB[SECOF['CY_G']]['kgm'] * g9 * 1.5
            Lr = 0.30 * 1.3 * 0.93
            Nu = 1.2 * G_ + 0.5 * Lr; Pc, kl = comp_simple(p_, FY, zP * 1e3 - BASE_Z * 1e3)
            out += [(f'{nm} axial + biaxial 1.2D + 1.6W', interact(Nu, Pc, 1.6 * Mx, Mc, 1.6 * My, Mc), f'Nu {Nu:.1f} / φPn {Pc:.0f} kN, Mux {1.6*Mx:.1f} Muy {1.6*My:.1f} / φMn {Mc:.1f} kNm'),
                    (f'{nm} gravity 1.2D + 1.6Lr', (1.2 * G_ + 1.6 * Lr) / Pc, f'Nu {1.2*G_+1.6*Lr:.1f} kN'),
                    (f'{nm} deflection span W', max(dx, dy) / ((zP - BASE_Z) / 150), f'{max(dx,dy)*1000:.1f} mm vs H/150'),
                    (f'{nm} deflection top W', max(dxt, dyt) / (2 * (zT - zP) / 150), f'{max(dxt,dyt)*1000:.1f} mm vs 2L/150')]
            R.append((Ry, Rx, 1.2 * G_ + 1.6 * Lr, 1.6 * math.hypot(Ry_b, Rx_b)))
        out.append(('KL/r ≤ 200', kl / 200, f'KL/r {kl:.0f}'))
        return out, R
    scp, chp = pick([x for x in SHS_ALL if LIB[x]['h'] == LIB[x]['b']], lambda x: fpost(x)[0], maxdepth=125)
    Rf, Rb = fpost(scp)[1]; Ry_ = Rf[0]; Rx_ = Rb[1]; BASE_R['CY_P'] = (max(Rf[2], Rb[2]), 0.0, max(Rf[3], Rb[3]))
    record('CY_P', scp, chp, f'4 corner posts (front inside the pier box, 125 max: eave strut clearance), pinned base -0.2, propped at +{zP} '
           f'(front y: cleat to the eave strut; back y and all x: roof-level beam + strip X-rods), top +{zT}; side wall {p_side:.2f} kPa (Cf 1.5), '
           f'panel / returns {p_back:.2f} kPa; props front Ry {Ry_:.1f} kN, back Rx {Rx_:.1f} kN (service)')
    # girts: wind about the strong axis, sheet restrains the outer flange; suction with the R-factor
    def fgirt(sn):
        p_ = LIB[sn]; EI = E * p_['Ix'] * 1e-9; Mc = flex_C(p_, FY_CF, True); Mcs = flex_C(p_, FY_CF, False); out = []
        for nm, Lg, w, cant in (('side', L_side, p_side * 1.4, False), ('side front overhang', L_ov, p_side * 1.4, True), ('back', L_back, p_back * 1.56, False),
                                ('front return', L_fr, p_back * 1.4, False)):
            Mu = 1.6 * w * Lg ** 2 / (2 if cant else 8); d = w * Lg ** 4 / (8 * EI) if cant else 5 * w * Lg ** 4 / (384 * EI)
            out += [(f'{nm} flexure 1.6W', Mu / Mcs, f'Mu {Mu:.2f} kNm, L {Lg:.2f} m, w {w:.2f} kN/m (suction: R-factor)'),
                    (f'{nm} deflection W', d / ((2 if cant else 1) * Lg / 150), f'{d*1000:.1f} mm')]
        Nr = 1.6 * p_back * 1.4 * L_fr / 2; Pc_ = comp_C(p_, FY_CF, L_ov * 1e3, L_ov * 1e3)[0]
        out.append(('side overhang axial (return girt reaction)', Nr / Pc_, f'Nu {Nr:.1f} / φPn {Pc_:.0f} kN'))
        return out
    sg, chg = pick(C_ALL, fgirt, maxdepth=150)
    record('CY_G', sg, chg, 'courtyard girts: side walls, glass-line panel, line A front returns (top girt N cantilevers 1.8 m past the post)')
    # roof-level beam: strip purlin reactions (gravity) + side wall wind (weak axis) + prop of the back post (axial)
    def froof(sn):
        p_ = LIB[sn]; Lb_ = L_side; Mcx = flex_hss(p_, FY); Mcy = 0.9 * FY * p_['Zy'] / 1e6
        wD = (0.15 + 0.10) * 0.93 + p_['kgm'] * g9; wL = 0.30 * 0.93; wW = p_side * 0.95
        Mx = max((1.2 * wD + 1.6 * wL) * Lb_ ** 2 / 8, (1.2 * wD + 1.6 * wL) * L_ov ** 2 / 2)
        My = max(1.6 * wW * Lb_ ** 2 / 8 + 1.6 * Ry_ * 0.25, 1.6 * wW * L_ov ** 2 / 2)
        Nu = 1.6 * max(Rx_, p_back * 1.4 * L_fr / 2); Pc, kl = comp_simple(p_, FY, Lb_ * 1e3)
        d = 5 * (wD + wL) * Lb_ ** 4 / (384 * E * p_['Ix'] * 1e-9)
        return [('axial + biaxial', interact(Nu, Pc, Mx, Mcx, My, Mcy), f'Nu {Nu:.1f} kN, Mux {Mx:.2f} / {Mcx:.1f}, Muy {My:.2f} / {Mcy:.1f} kNm'),
                ('deflection D+L', d / (Lb_ / 360), f'{d*1000:.1f} mm')]
    sr, chr_ = pick(SHS_ALL, froof, maxdepth=150, minb=75)                 # 75 min: bearing for the purlin cleats
    record('CY_R', sr, chr_, 'roof-level beam of each side wall: strip purlins (span 1.85 m) on top, side wall wind, back-post prop into the strip X-rod panel')
    # strip X-rods: x prop of the back post as panel shear (1.47 x 1.85 m panel), tension-only diagonal
    th = math.atan2(1.85, 1.466); T_ = 1.6 * Rx_ / math.cos(th)
    rod_pick('CY_RB', T_, math.hypot(1.85, 1.466), f'courtyard strip X-rod: back-post prop Rx {Rx_:.1f} kN (1.6W) as panel shear into rafter 4 / 5')
    # parapet stub post on the A/5 column cap: top return girt N (span 1.85 m, trib 0.7 m) + its own 0.9 m strip of facade +7.0 .. +8.4
    def fstub(sn):
        p_ = LIB[sn]; h_ = 8.35 - 7.02; Mc = flex_hss(p_, FY); P_ = p_back * 0.7 * L_fr / 2; w_ = p_back * 0.9
        Mu = 1.6 * (P_ * (8.30 - 7.02) + w_ * h_ ** 2 / 2); d = (P_ * (8.30 - 7.02) ** 3 / 3 + w_ * h_ ** 4 / 8) / (E * p_['Ix'] * 1e-9)
        return [('cantilever flexure 1.6W', Mu / Mc, f'Mu {Mu:.2f} / φMn {Mc:.2f} kNm, h {h_:.2f} m'), ('deflection top W', d / (2 * h_ / 150), f'{d*1000:.1f} mm vs 2h/150')]
    ss_, chs_ = pick([x for x in SHS_ALL if LIB[x]['h'] == LIB[x]['b']], fstub, maxdepth=125, mindepth=75)   # 75 min: girt cleat face
    record('CY_PS', ss_, chs_, 'parapet stub post on the column A/5 cap (base plate PL12 + 4-M16), carries the courtyard return top girt N')
    # the front-post y props load the low eave strut (same longitudinal wind case)
    strut('EAVE_LO', eave_lo + 1.6 * 2 * Ry_, 9.0, CHS_ALL + SHS_ALL, f'low eave strut line A, 4 bays (9.0 m lobby bay governs) into node A/4; + courtyard front-post props 2 x {1.6*Ry_:.1f} kN')

# ================================================================ output
json.dump(SIZES, open(os.path.join(D, 'sizes.json'), 'w'), indent=1)
json.dump(dict(basis=BASIS, q=q, qh_hi=qh_hi, qh_lo=qh_lo, calc=CALC), open(os.path.join(D, 'calc.json'), 'w'), indent=1, ensure_ascii=False)
if __name__ == '__main__':
    print(f'q {q:.3f} kPa, qh_hi {qh_hi:.3f}, qh_lo {qh_lo:.3f}')
    for k, v in CALC.items(): print(f"{k:16s} {v['sec']:20s} UR {v['ur']:.2f}  {v['note'][:70]}")
