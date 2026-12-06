# Phase 4: connection design (AISC 360-16 chapter J, AISC DG1 base plates, DG16 extended end plates) and LOD400 parts.
# Every connection gets: type, location, members, design forces, checks (UR), plates (3D boxes), bolts (3D), welds.
# Output: out/connections.json (+ parts are consumed by the viewer, BOM and drawings).
import json, math, os, collections
import numpy as np
import sizing as S
from steel import LIB

D = S.D
L = json.load(open(os.path.join(D, 'layout.json')))
MEM = {m['id']: m for m in L['members']}
SEC = L['sections']
FC = 28.0          # pedestal concrete f'c MPa (assumed, confirm with foundation design)
FEXX = 490.0       # E70XX electrodes (TIS / AWS E7016)
BOLT = {'F10T': 1000.0, '8.8': 800.0, '4.6': 400.0, 'AB': 400.0}     # Fu MPa; AB = SS400 anchor rod
PLT = [6, 8, 9, 10, 12, 16, 20, 25, 28, 32, 36, 40, 45, 50]

CONN = []; PARTS = []; BOLTS = []; WELDS = []
def new_conn(typ, at, members, note=''):
    c = dict(id=f'{typ}-{sum(1 for x in CONN if x["type"] == typ) + 1:03d}', type=typ, at=[round(float(v), 3) for v in at],
             members=members, forces={}, checks=[], note=note, parts=[], bolts=[], welds=[])
    CONN.append(c); return c

def unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)
def plate(c, o, u, v, Lu, Wv, t, name, grade='SS400'):
    """box centred at o: Lu along u, Wv along v, t along n = u x v (all metres)"""
    u, v = unit(u), unit(v); n = np.cross(u, v)
    p = dict(id=f'{c["id"]}/{name}', conn=c['id'], o=[round(float(x), 4) for x in o], u=u.round(5).tolist(), v=v.round(5).tolist(),
             L=round(Lu, 4), W=round(Wv, 4), t=round(t, 4), grade=grade, name=name,
             kg=round(Lu * Wv * t * 7850, 2))
    PARTS.append(p); c['parts'].append(p['id']); return p
def bolt(c, p, axis, d, grip, grade, kind='bolt'):
    Ln = grip + (1.0 * d + 0.008 + 0.006 if kind == 'bolt' else 0)
    Ln = math.ceil(Ln * 1000 / 5) * 5 / 1000
    b = dict(conn=c['id'], p=[round(float(x), 4) for x in p], ax=unit(axis).round(5).tolist(), d=d, L=round(Ln, 3), grade=grade, kind=kind)
    BOLTS.append(b); c['bolts'].append(len(BOLTS) - 1); return b
def weld(c, typ, size, length, where):
    w = dict(conn=c['id'], type=typ, size=size, L=round(length, 3), where=where); WELDS.append(w); c['welds'].append(w)
def chk(c, name, ur, txt): c['checks'].append((name, round(float(ur), 3), txt))

# ---------------------------------------------------------------- resistances (kN, mm)
Ab = lambda d: math.pi * d * d / 4
def bolt_v(d, g, planes=1, incl=True): return 0.75 * (0.45 if incl else 0.563) * BOLT[g] * Ab(d) * planes / 1e3
def bolt_t(d, g): return 0.75 * 0.75 * BOLT[g] * Ab(d) / 1e3
def bear(d, t, Fu=400.0, lc=None):
    r = 2.4 * d * t * Fu
    if lc: r = min(r, 1.2 * lc * t * Fu)
    return 0.75 * r / 1e3
def fil(w, Lmm, sides=1): return 0.75 * 0.6 * FEXX * 0.707 * w * Lmm * sides / 1e3
def pick_t(treq):
    for t in PLT:
        if t >= treq - 1e-6: return t
    return PLT[-1]
hole = lambda d: d + (2 if d <= 24 else 3)

# ---------------------------------------------------------------- frame forces at the critical sections
def frame_forces():
    F = {}
    for key, cf in S.FR.items():
        col, raf = S.SIZES[f'MF_{key}_COL'], S.SIZES[f'MF_{key}_RAF']; lr = S.SIZES.get('MF_STEP_LRAF') if key == 'STEP' else None
        for gi in cf['grids']:
            f, cols, rafs, lows, knees, _ = S.build_frame(key, gi, col, raf, lr)
            for cname, combo in S.COMBOS:
                r = f.solve(combo, pdelta=True, red=0.8)
                for e in cols:
                    el = f.El[e]
                    if abs(f.N[el['i']][1] - S.ZB) < 1e-6:
                        st = f.stations(e, r, combo, 3)[0]
                        F.setdefault((gi, 'base', el['meta']['side']), []).append((-st[1], abs(st[2]), abs(st[3]), cname))
                for e in rafs:
                    k = f.El[e]['meta']['k']
                    if k in (0, 7):
                        st = f.stations(e, r, combo, 9); s0 = st[0] if k == 0 else st[-1]
                        F.setdefault((gi, 'knee', 'A' if k == 0 else 'B'), []).append((-s0[1], abs(s0[2]), s0[3], cname))
                    if k == 3:
                        st = f.stations(e, r, combo, 3)[-1]; F.setdefault((gi, 'apex', ''), []).append((-st[1], abs(st[2]), st[3], cname))
                for e in lows:
                    for st in (f.stations(e, r, combo, 3)[0], f.stations(e, r, combo, 3)[-1]):
                        F.setdefault((gi, 'lowend', ''), []).append((-st[1], abs(st[2]), st[3], cname))
    return F
FF = frame_forces()

def mem_frame(m):
    """grid index + side of a main-frame member"""
    gi = min(range(8), key=lambda i: abs(S.GY[i] - m['p0'][1]))
    return gi, ('A' if m['p0'][0] < 6 else 'B')

# ================================================================ 1. base plates
def base_fixed(m, gi, side):
    p = SEC[m['sec']]; h, b, tf, tw = p['h'], p['b'], p['tf'], p['tw']
    lst = FF[(gi, 'base', side)]
    best = None
    for d in (24, 27, 30, 36):
        for nside in (2, 3):
            for ext, Badd in [(e_, b_) for e_ in (100, 125, 150, 175, 200, 250) for b_ in (100, 200, 300)]:
                N = h + 2 * ext; B = b + Badd
                f = N / 2 - 55; ok = True; urs = []; tp_req = 0
                for Pu, Vu, Mu, cn in lst:
                    Pu_N, Mu_N = Pu * 1e3, Mu * 1e6
                    fp = 0.65 * 0.85 * FC * 1.5                     # bearing, A2/A1 benefit sqrt ~1.5 (pedestal)
                    qmax = fp * B
                    if Pu_N <= 0:                                    # net uplift: anchors both sides
                        T = -Pu_N / 2 + Mu_N / (2 * f); Y = 0
                        Tside = T
                    else:
                        e = Mu_N / Pu_N
                        ecrit = N / 2 - Pu_N / (2 * qmax)
                        if e <= ecrit:
                            Y = N - 2 * e; Tside = 0.0
                        else:
                            disc = (f + N / 2) ** 2 - 2 * Pu_N * (e + f) / qmax
                            if disc < 0: ok = False; break
                            Y = (f + N / 2) - math.sqrt(disc); Tside = max(0.0, qmax * Y - Pu_N)
                    Tbolt = Tside / nside / 1e3
                    urs.append(('anchor tension', Tbolt / bolt_t(d, 'AB'), f'{cn}: Tu/bolt {Tbolt:.0f} kN vs φRn {bolt_t(d, "AB"):.0f} (M{d} SS400)'))
                    m_ = (N - 0.95 * h) / 2
                    fpu = (Pu_N / (B * Y)) if (Pu_N > 0 and Y > 0) else 0
                    fpc = min(fpu, fp)
                    if fpu <= 0: tc = 0
                    elif Y >= m_: tc = 1.5 * m_ * math.sqrt(fpc / 245)
                    else: tc = 2.11 * math.sqrt(fpc * Y * (m_ - Y / 2) / 245)        # DG1 eq. 3.3.15 (Y < m)
                    x = f - h / 2 + tf / 2
                    tt = 2.11 * math.sqrt(Tside * x / (B * 245)) if Tside > 0 else 0
                    tp_req = max(tp_req, tc, tt)
                if not ok: continue
                tp = pick_t(tp_req)
                if tp > 40: continue
                ur = max(u[1] for u in urs)
                if ur > 1.0: continue
                cost = N * B * tp + nside * 2 * d * d * 40
                if best is None or cost < best[0]: best = (cost, d, nside, N, B, tp, urs, f, tp_req)
    cost, d, nside, N, B, tp, urs, f, tp_req = best
    Vu = max(x[1] for x in lst)
    c = new_conn('BPF', [m['p0'][0], m['p0'][1], m['p0'][2]], [m['id']], f'fixed base {m["sec"]}, grid {gi+1}/{side}')
    c['forces'] = dict(Mu=max(x[2] for x in lst), Pu_max=max(x[0] for x in lst), Pu_min=min(x[0] for x in lst), Vu=Vu)
    gov = max(urs, key=lambda u: u[1]); chk(c, *gov)
    chk(c, 'plate thickness (DG1)', tp_req / tp, f'treq {tp_req:.1f} -> PL{tp} {N:.0f}x{B:.0f}, anchors {2*nside}-M{d}')
    # shear lug (friction not relied on under uplift): bearing 0.65*0.85fc' on embedded lug
    hl = 150; wl = 200; Vu_N = Vu * 1e3; bear_l = 0.65 * 0.85 * FC * wl * (hl - 50)
    tl = pick_t(math.sqrt(4 * Vu_N * (50 + (hl - 50) / 2) / (0.9 * 245 * wl)))
    chk(c, 'shear lug bearing', Vu_N / bear_l, f'Vu {Vu:.0f} kN, lug PL{tl}x{wl}x{hl}')
    # geometry
    x0, y0, z0 = m['p0']; ux = np.array([1, 0, 0]); uy = np.array([0, 1, 0]); uz = np.array([0, 0, 1])
    plate(c, [x0, y0, z0 - tp / 2000], ux, uy, N / 1000, B / 1000, tp / 1000, 'base plate')
    plate(c, [x0, y0, z0 - tp / 1000 - hl / 2000], uy, uz, wl / 1000, hl / 1000, tl / 1000, 'shear lug')
    hs, ls = 0.25, (N - h) / 2000 - 0.01
    for sgn in (-1, 1):   # web-line stiffeners beyond each flange
        xs = x0 + sgn * (h / 2000 + ls / 2)
        plate(c, [xs, y0, z0 + hs / 2], ux, uz, ls, hs, max(12, tf) / 1000, f'stiffener {"+" if sgn > 0 else "-"}')
    ys = [(-(B / 2 - 60) + k * (B - 120) / (nside - 1)) / 1000 for k in range(nside)]
    for sgn in (-1, 1):
        for yy in ys:
            bolt(c, [x0 + sgn * f / 1000, y0 + yy, z0 - tp / 1000 - 18 * d / 2000 + 0.05], uz, d / 1000, 18 * d / 1000 + 0.1, 'SS400 anchor', 'anchor')
    weld(c, 'CJP', 0, 2 * b / 1000, 'column flanges to base plate'); weld(c, 'FW', 8, 2 * (h - 2 * tf) / 1000, 'column web to base plate')
    weld(c, 'FW', 8, 4 * ls + 4 * hs, 'stiffeners'); weld(c, 'FW', 10, 2 * wl / 1000, 'shear lug')
    c['spec'] = dict(plate=f'PL{tp}x{N:.0f}x{B:.0f}', anchors=f'{2*nside}-M{d} SS400, embed {18*d} mm, plate washer PL12x80x80', grout='50 mm non-shrink', lug=f'PL{tl}x{wl}x{hl}')

def base_pinned(m, Pmax, Pmin, Vu, note, d0=20):
    p = SEC[m['sec']]; h, b = p['h'], p['b']; tf = p.get('tf', p.get('tw', 6)); t_ = p['t']
    N = h + 100; B = b + 100
    for d in (d0, 24, 27, 30):
        nb = 4
        Tb = max(0.0, -Pmin) / nb; Vb = Vu / nb
        ft = Tb / bolt_t(d, 'AB'); fv = Vb / (0.75 * 0.45 * 400 * Ab(d) / 1e3)
        ur_b = ft ** 2 + fv ** 2 if Tb > 0 else fv
        if ur_b <= 1.0: break
    fp = 0.65 * 0.85 * FC * 1.5; fpu = Pmax * 1e3 / (N * B)
    m_ = (N - 0.95 * h) / 2; n_ = (B - 0.8 * b) / 2; l_ = max(m_, n_)
    tc = l_ * math.sqrt(2 * fpu / (0.9 * 245))
    g = 100 if h <= 300 else 120
    tt = math.sqrt(4 * Tb * 1e3 * (g / 2 - (p['tw'] if t_ == 'H' else 0) / 2) / (0.9 * 245 * 100)) if Tb else 0
    tp = max(pick_t(max(tc, tt)), 12 if h < 300 else 16)
    c = new_conn('BPP', m['p0'], [m['id']], note)
    c['forces'] = dict(Pu_max=Pmax, Pu_min=Pmin, Vu=Vu)
    chk(c, 'concrete bearing', fpu / fp, f'fpu {fpu:.2f} vs φfp {fp:.1f} MPa')
    chk(c, 'anchors T+V', ur_b, f'{nb}-M{d}: Tu/bolt {Tb:.1f}, Vu/bolt {Vb:.1f} kN')
    chk(c, 'plate', max(tc, tt) / tp, f'PL{tp} {N:.0f}x{B:.0f}')
    x0, y0, z0 = m['p0']
    wd = np.array(m['web']); ex, ey = (np.array([1.0, 0, 0]), np.array([0, 1.0, 0])) if abs(wd[1]) < 0.7 else (np.array([0, 1.0, 0]), np.array([-1.0, 0, 0]))
    plate(c, [x0, y0, z0 - tp / 2000], ex, ey, N / 1000, B / 1000, tp / 1000, 'base plate')
    for sx in (-1, 1):
        for sy in (-1, 1):
            a1 = sx * g / 2000 if t_ == 'H' else sx * (N / 2 - 40) / 1000; a2 = sy * (B / 2 - 45) / 1000 if t_ != 'H' else sy * (g / 2000)
            q_ = np.array([x0, y0, 0.0]) + ex * a1 + ey * a2
            bolt(c, [q_[0], q_[1],
                     z0 - tp / 1000 - 15 * d / 2000 + 0.05], [0, 0, 1], d / 1000, 15 * d / 1000 + 0.1, 'SS400 anchor', 'anchor')
    weld(c, 'FW', 6 if tf < 12 else 8, 2 * (2 * b + h) / 1000 if t_ == 'H' else 4 * b / 1000, 'all round')
    c['spec'] = dict(plate=f'PL{tp}x{N:.0f}x{B:.0f}', anchors=f'4-M{d} SS400, embed {15*d} mm', grout='30-50 mm non-shrink')
    return c

# main frame columns
for m in L['members']:
    if not (m['sys'] == 'MAIN' and m['pre'] == 'C'): continue
    gi, side = mem_frame(m)
    if S.FR[[k for k, v in S.FR.items() if gi in v['grids']][0]]['base'] == 'fixed': base_fixed(m, gi, side)
    else:
        lst = FF[(gi, 'base', side)]
        base_pinned(m, max(x[0] for x in lst), min(x[0] for x in lst), max(x[1] for x in lst), f'pinned base {m["sec"]}, grid {gi+1}/{side}', d0=24)
# other columns / posts (gravity + wind posts)
def col_reac(m):
    g = m['grp']
    if g == 'FL2_C': return S.FL2_COLRD[0] * 1.2 + S.FL2_COLRD[1] * 1.6, 0.0, 10.0
    if g == 'BD_C': return 1.2 * 92 + 1.6 * 104, 0.0, 0.03 * (1.2 * 92 + 1.6 * 104) + 18.0
    if g == 'BD_P': return 60.0, 0.0, 5.0
    if g == 'CM_C': return 320.0, 0.0, 8.0
    if g.startswith('WP_'): return 60.0, -10.0, 1.6 * 0.54 * 3.7 * 15.4 / 2
    if g == 'ST_POST': return 25.0, 0.0, 3.0
    if g in getattr(S, 'BASE_R', {}): return S.BASE_R[g]                 # factored reactions from sizing (CY_P, SP_COL, BR_P)
    if g == 'RIB_P' and hasattr(S, 'RIB_P_'): return 1.2 * (2 * S.RIB_P_ + 1.0), 0.0, 2.0
    if g == 'SP_COL': return 40.0, 0.0, 6.0
    return 20.0, 0.0, 3.0
for m in L['members']:
    if m['pre'] in ('C', 'WP', 'SC') and not (m['sys'] == 'MAIN' and m['pre'] == 'C'):
        if m['pre'] == 'WP' and m['grp'] == 'WP_G4': continue          # clerestory posts sit on the low rafter
        if m['grp'] == 'CY_PS':                                         # parapet stub post bolted to the column cap plate
            b0 = np.array(m['p0']); c = new_conn('GP', b0, [m['id']], 'parapet stub post base on column A/5 cap')
            ck = S.CALC['CY_PS']['checks'][0]; Mu = float(ck[2].split('Mu ')[1].split(' ')[0])
            chk(c, f'base plate bending + 4-M16 tension, Mu {Mu:.2f} kNm', max(Mu / (0.9 * 245 * 0.2 * 0.012 ** 2 / 4 * 1e3 * 2), Mu / 0.14 / 2 / (0.75 * 620 * 157 / 1e3)), 'PL12x200x200, 4-M16 8.8')
            plate(c, b0 + np.array([0, 0, -0.006]), [1, 0, 0], [0, 1, 0], 0.20, 0.20, 0.012, 'base plate')
            for sx in (-1, 1):
                for sy in (-1, 1): bolt(c, b0 + np.array([sx * 0.07, sy * 0.07, -0.01]), [0, 0, 1], 0.016, 0.04, '8.8')
            weld(c, 'FW', 6, 0.4, 'post all round'); continue
        Pm, Pn, V = col_reac(m)
        base_pinned(m, Pm, Pn, V, f'base {m["role"]} ({m["sec"]})')

# ================================================================ 2. knee (extended end plate on the haunch), column stiffeners, cap, apex
def end_plate_moment(c, Mu_neg, Mu_pos, Vu, Nu, dk, bp, tf_t, tf_c, lim_t=45):
    """4-bolt-per-flange extended end plate both flanges (moment reversal). dk = depth at the face (mm). Returns design dict."""
    for g_ in ('F10T',):
        for d in (20, 22, 24, 27, 30):
            pf = 50 if d <= 24 else 60; gage = 120 if d <= 22 else 140
            h0 = dk - tf_t / 2 + pf; h1 = dk - tf_t / 2 - tf_t - pf    # top flange in tension (hogging): lever to bottom flange
            Pt = 0.75 * BOLT[g_] * Ab(d) / 1e3
            Mnp = 0.75 * 2 * Pt * (h0 + h1) / 1e3          # kNm
            hb0 = dk - tf_c / 2 - tf_c - pf; hb1 = hb0 - 90           # sagging: two inner rows above the haunch flange in tension
            Mnp_b = 0.75 * 2 * Pt * (hb0 + hb1) / 1e3
            if Mu_neg > Mnp or Mu_pos > Mnp_b: continue
            s = 0.5 * math.sqrt(bp * gage)
            Yp = bp / 2 * (h1 * (1 / pf + 1 / s) + h0 * (1 / pf) - 0.5) + 2 / gage * (h1 * (pf + s))
            treq = math.sqrt(1.11 * max(Mu_neg, Mu_pos) * 1e6 / (0.9 * 245 * Yp))
            tp = pick_t(treq)
            if tp > lim_t: continue
            nshear = 4                                        # compression-side + mid rows for shear
            Vr = nshear * bolt_v(d, g_)
            return dict(d=d, g=g_, pf=pf, gage=gage, tp=tp, h0=h0, h1=h1, Mnp=Mnp, Mnp_b=Mnp_b, Vr=Vr, treq=treq, Yp=Yp)
    raise RuntimeError('end plate not found')

def knee(mh):
    gi, side = mem_frame(mh)
    key = [k for k, v in S.FR.items() if gi in v['grids']][0]
    col, raf = S.SIZES[f'MF_{key}_COL'], S.SIZES[f'MF_{key}_RAF']
    pc, pr = LIB[col], LIB[raf]
    lst = FF[(gi, 'knee', side)]
    Mneg = max(-x[2] for x in lst); Mpos = max(x[2] for x in lst); Vu = max(x[1] for x in lst); Nu = max(abs(x[0]) for x in lst)
    dk = 2 * pr['h']; bp = max(pr['b'], pc['b'])
    ep = end_plate_moment(None, Mneg, max(Mpos, 0), Vu, Nu, dk, bp, pr['tf'], pr['tf'])
    c = new_conn('KN', mh['p0'], [mh['id']], f'knee grid {gi+1}/{side}: {raf} + haunch to {col}')
    c['forces'] = dict(Mu_hog=Mneg, Mu_sag=Mpos, Vu=Vu, Nu=Nu)
    chk(c, 'bolts tension (hogging)', Mneg / ep['Mnp'], f'Mu {Mneg:.0f} / φMnp {ep["Mnp"]:.0f} kNm, 4-M{ep["d"]} F10T at top flange')
    chk(c, 'bolts tension (uplift reversal)', max(Mpos, 0) / ep['Mnp_b'], f'Mu {Mpos:.0f} / φMnp {ep["Mnp_b"]:.0f} kNm, 4-M{ep["d"]} at haunch flange')
    chk(c, 'end plate yield line (DG16)', ep['treq'] / ep['tp'], f'treq {ep["treq"]:.1f} -> PL{ep["tp"]}, Yp {ep["Yp"]:.0f}')
    chk(c, 'bolt shear', Vu / ep['Vr'], f'Vu {Vu:.0f} / φRn {ep["Vr"]:.0f} kN')
    # panel zone (column web): Ru = Mu / dk
    Ru = Mneg * 1e3 / (dk - pr['tf']); Rv = 0.9 * 0.6 * 245 * pc['h'] * pc['tw'] / 1e3
    tdb = 0
    if Ru > Rv: tdb = pick_t((Ru - Rv) * 1e3 / (0.9 * 0.6 * 245 * pc['h']))
    chk(c, 'column panel zone shear', Ru / (Rv + (0.9 * 0.6 * 245 * pc['h'] * tdb / 1e3 if tdb else 0)), f'Ru {Ru:.0f} / φRv {Rv:.0f} kN' + (f' + doubler PL{tdb}' if tdb else ''))
    # continuity stiffeners: always at rafter top flange and haunch flange level
    ts = pick_t(max(pr['tf'], 10))
    # geometry: plate on the column inner face
    hc = pc['h'] / 1000; xface = mh['p0'][0]; sgn = 1 if side == 'A' else -1       # +x into the span for A
    y0 = mh['p0'][1]; ztop = mh['hn']['top0'] + pr['h'] / 1000; zbot = mh['p0'][2] - mh['hn']['tf'] / 2
    ext = (ep['pf'] + 45) / 1000
    Hpl = ztop + ext - (zbot - 0.03)
    zc = (ztop + ext + zbot - 0.03) / 2; tp = ep['tp'] / 1000
    plate(c, [xface + sgn * tp / 2, y0, zc], [0, 1, 0], [0, 0, 1], bp / 1000 + 0.02, Hpl, tp, 'end plate')
    xb = xface - sgn * 0.0                      # bolts through end plate + column flange
    grip = (ep['tp'] + pc['tf']) / 1000
    zb1 = zbot + mh['hn']['tf'] + ep['pf'] / 1000           # two rows just inside the haunch flange (uplift reversal)
    zrows = [ztop + ep['pf'] / 1000, ztop - pr['tf'] / 1000 - ep['pf'] / 1000, zb1, zb1 + 0.09, (ztop + zbot) / 2]
    for zz in zrows:
        for sy in (-1, 1):
            bolt(c, [xface - sgn * pc['tf'] / 2000 + sgn * tp / 2, y0 + sy * ep['gage'] / 2000, zz], [sgn, 0, 0], ep['d'] / 1000, grip, 'F10T')
    # column stiffeners at both flange levels (two per level, each side of the column web)
    xcc = xface - sgn * hc / 2
    for zz in (ztop - pr['tf'] / 2000, zbot + mh['hn']['tf'] / 2):
        for sy in (-1, 1):
            wst = (pc['b'] - pc['tw']) / 2000 - 0.01
            plate(c, [xcc, y0 + sy * (pc['tw'] / 2000 + wst / 2), zz], [1, 0, 0], [0, 1, 0], hc - 2 * pc['tf'] / 1000, wst, ts / 1000, f'column stiffener z{zz:.2f}')
    if tdb: plate(c, [xcc, y0 + pc['tw'] / 2000 + tdb / 2000, (ztop + zbot) / 2], [1, 0, 0], [0, 0, 1], hc - 2 * pc['tf'] / 1000, ztop - zbot, tdb / 1000, 'web doubler')
    # column cap plate
    ctop = S.tos(xcc, S.FR[key]['E'])
    plate(c, [xcc, y0, min(ctop, ztop + ext) + 0.006], [1, 0, 0], [0, 1, 0], hc, pc['b'] / 1000, 0.012, 'column cap')
    weld(c, 'CJP', 0, 2 * bp / 1000, 'rafter + haunch tension flanges to end plate'); weld(c, 'FW', 8, 2 * (dk / 1000), 'webs to end plate both sides')
    weld(c, 'FW', 8, 8 * (hc - 2 * pc['tf'] / 1000), 'column stiffeners')
    c['spec'] = dict(end_plate=f'PL{ep["tp"]}x{bp+20:.0f}x{Hpl*1000:.0f}', bolts=f'{2*len(zrows)}-M{ep["d"]} F10T pretensioned', stiffeners=f'4-PL{ts}', doubler=f'PL{tdb}' if tdb else '-')

def apex(m1, gi, key):
    raf = S.SIZES[f'MF_{key}_RAF']; pr = LIB[raf]
    lst = FF[(gi, 'apex', '')]
    Mpos = max(x[2] for x in lst); Mneg = max(-x[2] for x in lst); Vu = max(x[1] for x in lst)
    ep = end_plate_moment(None, Mneg, Mpos, Vu, 0, pr['h'], pr['b'], pr['tf'], pr['tf'])
    xr = S.XR; y0 = S.GY[gi]; E = S.FR[key]['E']; ztop = S.tos(xr, E)
    c = new_conn('AP', [xr, y0, ztop - pr['h'] / 2000], [m1], f'apex grid {gi+1}: {raf}')
    c['forces'] = dict(Mu_sag=Mpos, Mu_hog=Mneg, Vu=Vu)
    chk(c, 'bolts tension', max(Mpos / ep['Mnp_b'], Mneg / ep['Mnp']), f'Mu {max(Mpos, Mneg):.0f} / φMnp {min(ep["Mnp"], ep["Mnp_b"]):.0f} kNm')
    chk(c, 'end plate yield line', ep['treq'] / ep['tp'], f'PL{ep["tp"]}')
    tp = ep['tp'] / 1000; H = pr['h'] / 1000 + 2 * (ep['pf'] + 45) / 1000
    for sgn in (-1, 1):
        plate(c, [xr + sgn * tp / 2, y0, ztop - pr['h'] / 2000], [0, 1, 0], [0, 0, 1], pr['b'] / 1000 + 0.02, H, tp, f'apex plate {"B" if sgn > 0 else "A"}')
    for zz in (ztop + ep['pf'] / 1000, ztop - pr['tf'] / 1000 - ep['pf'] / 1000, ztop - pr['h'] / 1000 + pr['tf'] / 1000 + ep['pf'] / 1000, ztop - pr['h'] / 1000 - ep['pf'] / 1000):
        for sy in (-1, 1): bolt(c, [xr, y0 + sy * ep['gage'] / 2000, zz], [1, 0, 0], ep['d'] / 1000, 2 * tp, 'F10T')
    weld(c, 'CJP', 0, 4 * pr['b'] / 1000, 'rafter flanges to apex plates'); weld(c, 'FW', 8, 4 * pr['h'] / 1000, 'webs')
    c['spec'] = dict(end_plates=f'2-PL{ep["tp"]}x{pr["b"]+20}x{H*1000:.0f}', bolts=f'8-M{ep["d"]} F10T pretensioned')

for m in L['members']:
    if m['pre'] == 'HN': knee(m)
done_apex = set()
for m in L['members']:
    if m['sys'] == 'MAIN' and m['pre'] == 'R' and 'low rafter' not in m['role']:
        gi, _ = mem_frame(m); key = [k for k, v in S.FR.items() if gi in v['grids']][0]
        if gi not in done_apex: done_apex.add(gi); apex(m['id'], gi, key)

# low rafter grid 4: pinned shear end plates to the high columns + apex (sagging only)
def shear_end_plate(m, end, Vu, support_t, sup_Fu=400.0, label='', axis_out=None, d=20, grade='8.8', place=None):
    p = SEC[m['sec']]; hb = p['h']; tw = p['tw'] if p['t'] in ('H', 'C') else 6
    nrow = max(2, math.ceil(Vu / (2 * min(bolt_v(d, grade), bear(d, 10, lc=35)))) )
    nmax = max(2, int((hb - 2 * p.get('tf', 6) - 60) // 70) + 1)
    nrow = min(nrow, nmax)
    tp = 10 if hb < 400 else 12
    Hp = (nrow - 1) * 70 + 80; Bp = max(p.get('b', 100), 150) if p['t'] == 'H' else 150
    Rb = 2 * nrow * min(bolt_v(d, grade), bear(d, tp, lc=35), bear(d, support_t, Fu=sup_Fu, lc=35))
    Rpl = 1.0 * 0.6 * 245 * Hp * tp * 2 / 1e3
    Lw = Hp - 20; wsz = 6 if tw <= 8 else 8; Rw = fil(wsz, Lw, 2)
    pe = np.array(m['p1'] if end else m['p0']); u = unit(np.subtract(m['p1'], m['p0'])) * (1 if end else -1)
    c = new_conn('EP', pe, [m['id']], label or f'shear end plate {m["role"]}')
    c['forces'] = dict(Vu=Vu)
    chk(c, 'bolts shear / bearing', Vu / Rb, f'Vu {Vu:.0f} / φRn {Rb:.0f} kN, {2*nrow}-M{d} {grade}')
    chk(c, 'plate shear yield', Vu / Rpl, f'PL{tp}x{Bp}x{Hp}')
    chk(c, 'web weld', Vu / Rw, f'FW{wsz} both sides x {Lw:.0f}')
    w = unit(m['web']); w = unit(w - u * (w @ u)); f = np.cross(u, w)
    o = pe - u * tp / 2000                            # plate on the beam side of the support face (beam cut back by tp)
    plate(c, o, f, w, Bp / 1000, Hp / 1000, tp / 1000, 'end plate')
    for k in range(nrow):
        dz = (-(nrow - 1) * 70 / 2 + k * 70) / 1000
        for sg in (-1, 1): bolt(c, pe + u * (support_t - tp) / 2000 + w * dz + f * sg * 0.045, u, d / 1000, (tp + support_t) / 1000, grade)
    weld(c, 'FW', wsz, 2 * Lw / 1000, 'beam web to end plate')
    c['spec'] = dict(end_plate=f'PL{tp}x{Bp}x{Hp}', bolts=f'{2*nrow}-M{d} {grade}')
    return c
for m in L['members']:
    if 'low rafter' in m['role']:
        Vu = max(x[1] for x in FF[(3, 'lowend', '')])
        end = 0 if m['p0'][0] < 6 and abs(m['p0'][0] - 6) > 1 else 1
        if 'A-ridge' in m['role']: shear_end_plate(m, 0, Vu, LIB[S.SIZES['MF_STEP_COL']]['tf'], label='low rafter 4 to column A/4 (pinned)')
        else: shear_end_plate(m, 1, Vu, LIB[S.SIZES['MF_STEP_COL']]['tf'], label='low rafter 4 to column B/4 (pinned)')

# ================================================================ 3. floor framing: fin plates, end plates, cap plates
def Vu_from_calc(grp):
    c = S.CALC.get(grp)
    if not c: return 20.0
    for n_, ur, txt in c['checks']:
        if n_.startswith('shear 1.2D+1.6L'): return float(txt.split()[1])
    return 20.0
def fin_plate(m, end, Vu, sup_label, d=20, grade='8.8'):
    p = SEC[m['sec']]; hb = p['h']; tw = p['tw']; tf = p.get('tf', 6)
    nmax = max(2, int((hb - 2 * tf - 50) // 70) + 1)
    tp = 8 if tw < 8 else 10
    for d_ in (d, 22, 24):
        n = 2
        while n <= nmax:
            Rb = n * min(bolt_v(d_, grade), bear(d_, tw, lc=40), bear(d_, tp, lc=40)) * 0.85     # eccentricity allowance
            if Rb >= Vu: break
            n += 1
        if Rb >= Vu: d = d_; break
    Hp = (n - 1) * 70 + 80
    Rpl = min(1.0 * 0.6 * 245 * Hp * tp, 0.75 * 0.6 * 400 * (Hp - n * hole(d)) * tp) / 1e3
    wsz = max(5, math.ceil(5 / 8 * tp)); Rw = fil(wsz, Hp, 2)
    pe = np.array(m['p1'] if end else m['p0']); u = unit(np.subtract(m['p1'], m['p0'])) * (1 if end else -1)   # u points out of the beam end
    c = new_conn('FP', pe, [m['id']], f'fin plate {m["role"]} -> {sup_label}')
    c['forces'] = dict(Vu=Vu)
    chk(c, 'bolts shear / bearing', Vu / Rb, f'Vu {Vu:.0f} / φRn {Rb:.0f} kN, {n}-M{d} {grade}')
    chk(c, 'plate shear', Vu / Rpl, f'PL{tp}x110x{Hp}')
    chk(c, 'weld to support', Vu / Rw, f'FW{wsz} both sides')
    w = unit(m['web']); w = unit(w - u * (w @ u)); f = np.cross(u, w)
    Lp = 0.11; o = pe + u * (0.012 - Lp / 2) + f * (tw / 2000 + tp / 2000)
    plate(c, o, u, w, Lp, Hp / 1000, tp / 1000, 'fin plate')
    for k in range(n):
        dz = (-(n - 1) * 70 / 2 + k * 70) / 1000
        bolt(c, pe - u * 0.045 + w * dz + f * (tw / 2000 + tp / 2000), f, d / 1000, (tw + tp) / 1000, grade)
    weld(c, 'FW', wsz, 2 * Hp / 1000, 'fin plate to support')
    c['spec'] = dict(fin=f'PL{tp}x110x{Hp}', bolts=f'{n}-M{d} {grade}', gap='12 mm')
    return c
def cap_plate(col, beams, R):
    p = SEC[col['sec']]; top = np.array(col['p1'])
    t = 16 if R > 150 else 12; Lc = max(p['h'], 200) / 1000 + 0.1; Wc = max(p['b'], 200) / 1000 + 0.05
    c = new_conn('CP', top, [col['id']] + beams, f'cap plate {col["role"]}')
    c['forces'] = dict(Ru=R)
    A = Lc * Wc * 1e6; chk(c, 'local web yielding of beam (J10.2)', R / (1.0 * 245 * (5 * 20 + t) * 8 / 1e3 * 2), f'Ru {R:.0f} kN on 2 beam webs')
    plate(c, top + np.array([0, 0, t / 2000]), [1, 0, 0], [0, 1, 0], Lc, Wc, t / 1000, 'cap plate')
    for sx in (-1, 1):
        for sy in (-1, 1): bolt(c, top + np.array([sx * (Lc / 2 - 0.035), sy * 0.045, t / 1000]), [0, 0, 1], 0.02, (t + 12) / 1000, '8.8')
    weld(c, 'FW', 6, 2 * (p['h'] + p['b']) / 1000, 'column to cap all round')
    c['spec'] = dict(cap=f'PL{t}x{Lc*1000:.0f}x{Wc*1000:.0f}', bolts='4-M20 8.8 + bearing stiffeners PL10 under beams')
    return c

def near(a, b, tol=0.35): return np.linalg.norm(np.subtract(a, b)) < tol
fl2_cols = [m for m in L['members'] if m['grp'] == 'FL2_C']
for m in L['members']:
    g = m['grp']
    if g in ('FL2_J', 'FL2_S', 'BR_J'):
        for e in (0, 1): fin_plate(m, e, Vu_from_calc(g), 'edge beam web')
    elif g == 'FL2_X':
        shear_end_plate(m, 0, Vu_from_calc(g), LIB[S.SIZES['MF_HI_COL']]['tf'], label=f'{m["role"]}: end plate to column A flange')
    elif g == 'BD_J':
        for e in (0, 1): fin_plate(m, e, Vu_from_calc(g), 'girder / south beam web')
    elif g == 'CM_B9':
        for e in (0, 1): fin_plate(m, e, Vu_from_calc(g), 'mezz primary beam web')
    elif g == 'CM_J':
        for e in (0, 1): fin_plate(m, e, Vu_from_calc(g), 'mezz beam web')
    elif g in ('CM_E', 'CM_N') and 'column B' in m['note']:
        shear_end_plate(m, 1, Vu_from_calc(g), LIB[S.SIZES['MF_LO_MEZZ_COL']]['tf'], label=f'{m["role"]}: end plate to column B flange')
    elif g == 'BR_B':
        for e in (0, 1): fin_plate(m, e, Vu_from_calc(g), 'support beam web')
    elif g == 'CM_P' and m['p1'][0] > 15:
        shear_end_plate(m, 1, Vu_from_calc(g) * 0.6, LIB[S.SIZES['MF_LO_MEZZ_COL']]['tf'], label=f'{m["role"]}: end plate to column B flange')
    elif g == 'ST_LB':
        for e in (0, 1): fin_plate(m, e, Vu_from_calc(g), 'stringer / L2 edge beam')
    elif g == 'ST_STR':
        top, bot = (m['p0'], m['p1']) if m['p0'][2] > m['p1'][2] else (m['p1'], m['p0'])
        shear_end_plate(m, 0 if m['p0'][2] > m['p1'][2] else 1, 25.0, 10, label='stringer top end plate')
    elif g == 'FL2_E' and 'courtyard' in m['role']:
        for e in (0, 1): fin_plate(m, e, Vu_from_calc('FL2_J') * 0.6, 'full-width joist web')
    elif g == 'FL2_E' and 'outer' in m['role']:
        for e in (0, 1):
            pt = m['p1'] if e else m['p0']
            if any(abs(pt[1] - gy) < 0.05 for gy in S.GY): fin_plate(m, e, Vu_from_calc(g), 'column A web')
# caps: FL2 inner columns (cross beam + inner edge beams), BD columns (girder), CM columns (primary beam continuous)
for col in fl2_cols:
    top = col['p1']
    beams = [m['id'] for m in L['members'] if m['sys'] == 'FL2' and m['pre'] == 'B' and (near(m['p0'][:2], top[:2], 0.3) or near(m['p1'][:2], top[:2], 0.3))]
    cap_plate(col, beams, 1.2 * S.FL2_COLRD[0] + 1.6 * S.FL2_COLRD[1])
for m in L['members']:
    if m['grp'] == 'BD_C': cap_plate(m, [x['id'] for x in L['members'] if x['grp'] == 'BD_G'], 1.2 * 92 + 1.6 * 104)
    if m['grp'] == 'CM_C': cap_plate(m, [], 320.0)
    if m['grp'] == 'CM_CS': cap_plate(m, [], S.BASE_R['CM_CS'][0])
    if m['grp'] == 'BD_P': cap_plate(m, [], 60.0)

# BD south beam on gable posts: seat brackets
for m in L['members']:
    if m['grp'] != 'WP_G1': continue
    x0, y0 = m['p0'][0], m['p0'][1]; ps = SEC[m['sec']]
    sb = [b for b in L['members'] if b['grp'] == 'BD_S'][0]
    zb = sb['p0'][2] - SEC[sb['sec']]['h'] / 2000
    c = new_conn('SB', [x0, y0 + ps['h'] / 2000, zb], [m['id'], sb['id']], f'seat bracket {m["role"]} x{x0:.2f} under +6.3 south beam')
    Ru = 1.2 * S.RgD_bdS + 1.6 * S.RgL_bdS
    c['forces'] = dict(Ru=Ru)
    # stiffened seat (AISC Manual Part 10): stiffener PL12 x 150 outstand carries the reaction at e = 0.6 x 150
    chk(c, 'stiffener yield', Ru / (0.9 * 245 * 12 * 150 / 1e3), f'Ru {Ru:.0f} kN, stiffener PL12x150x160')
    chk(c, 'stiffener welds (2 x FW8 x 160, eccentric)', Ru / (0.55 * fil(8, 160, 2)), 'FW8 both sides')
    chk(c, 'beam web local yielding', Ru / (1.0 * 245 * (2.5 * 20 + 120) * SEC[sb['sec']]['tw'] / 1e3), 'bearing length 120 mm')
    yo = y0 + ps['h'] / 2000
    plate(c, [x0, yo + 0.09, zb - 0.01], [1, 0, 0], [0, 1, 0], 0.2, 0.18, 0.02, 'seat plate')
    plate(c, [x0, yo + 0.075, zb - 0.02 - 0.09], [0, 1, 0], [0, 0, 1], 0.15, 0.16, 0.012, 'seat stiffener')
    for sx in (-1, 1): bolt(c, [x0 + sx * 0.06, yo + 0.12, zb], [0, 0, 1], 0.02, 0.04, '8.8')
    weld(c, 'FW', 8, 0.76, 'seat + stiffener to post flange')
    c['spec'] = dict(seat='PL20x200x180 + PL12 stiffener', bolts='2-M20 8.8 through beam flange')

# FL2 edge beams: segment joints off the grid (terrace steps) -> bolted moment splice with tall end plates (step 200 mm)
def moment_splice(at, mem_ids, Mu, Vu, dz, sec, label):
    p = SEC[sec]; d = 20; Pt = 0.75 * 1000 * Ab(d) / 1e3
    lever = (p['h'] - p['tf']) / 1000
    nb = max(4, 2 * math.ceil(Mu / (0.75 * Pt * lever * 2) * 1.0))
    c = new_conn('MS', at, mem_ids, label)
    c['forces'] = dict(Mu=Mu, Vu=Vu)
    chk(c, 'bolts tension', Mu / (0.75 * Pt * 2 * lever * 2), f'Mu {Mu:.0f} kNm, 8-M20 F10T, lever {lever*1000:.0f}')
    chk(c, 'bolts shear', Vu / (4 * bolt_v(20, 'F10T')), f'Vu {Vu:.0f} kN')
    H = p['h'] / 1000 + dz + 0.1; tp = 0.016
    for sg in (-1, 1):
        plate(c, np.array(at) + np.array([0, sg * tp / 2, dz / 2]), [1, 0, 0], [0, 0, 1], p['b'] / 1000 + 0.02, H, tp, f'splice plate {"+" if sg > 0 else "-"}')
    for zz in (-p['h'] / 2000 + 0.05, -p['h'] / 2000 + 0.12, p['h'] / 2000 + dz - 0.12, p['h'] / 2000 + dz - 0.05):
        for sx in (-1, 1): bolt(c, np.array(at) + np.array([sx * 0.055, -tp, zz]), [0, 1, 0], 0.02, 2 * tp, 'F10T')
    weld(c, 'FW', 8, 4 * p['h'] / 1000 + 4 * p['b'] / 1000, 'beams to splice plates')
    c['spec'] = dict(plates=f'2-PL16x{p["b"]+20}x{H*1000:.0f}', bolts='8-M20 F10T pretensioned')
segE = [m for m in L['members'] if m['grp'] == 'FL2_E' and 'inner edge' in m['role']]
wE = (1.2 * (S.DL_SLAB + S.DL_SDL + 0.3) + 1.6 * S.LL) * 2.42
seen = set()
for m in segE:
    for e in (0, 1):
        pt = m['p1'] if e else m['p0']
        if any(abs(pt[1] - gy) < 0.05 for gy in S.GY) or round(pt[1], 2) in seen: continue
        if pt[1] < 66.2 or pt[1] > 119.0: continue
        seen.add(round(pt[1], 2))
        other = [x for x in segE if x is not m and (abs(x['p0'][1] - pt[1]) < 0.02 or abs(x['p1'][1] - pt[1]) < 0.02)]
        z2 = (other[0]['p0'][2] if abs(other[0]['p0'][1] - pt[1]) < 0.02 else other[0]['p1'][2]) if other else pt[2]
        moment_splice([pt[0], pt[1], min(pt[2], z2)], [m['id']] + [o['id'] for o in other], wE * 6.9 ** 2 / 10, wE * 6.9 / 2, abs(z2 - pt[2]), m['sec'],
                      f'edge beam step splice y{pt[1]:.2f} (step {abs(z2-pt[2])*1000:.0f} mm)')
wW = (1.2 * (S.DL_SLAB + S.DL_SDL + 0.3) + 1.6 * S.LL) * 1.5
for m in L['members']:
    if m['grp'] == 'FL2_W':
        Mu = wW * 1.65 ** 2 / 2 + 1.6 * 1.1 * 1.65
        moment_splice(m['p0'], [m['id']], Mu, wW * 1.65, 0.0, m['sec'], f'wing cantilever root {m["role"]} x{m["p0"][0]:.2f} (through-bolted pair / over cap)')

# ================================================================ 4. bracing: CHS X gussets, CHS / eave struts end plates, rods
def gusset_chs(m, end):
    p = SEC[m['sec']]; Nd = float(S.CALC[m['grp']]['checks'][0][2].split()[1]) if m['grp'] in S.CALC else 50.0
    tg = 12; wsz = 6; Lw = max(100, math.ceil(Nd * 1e3 / (4 * 0.75 * 0.6 * FEXX * 0.707 * wsz) / 10) * 10)
    pe = np.array(m['p1'] if end else m['p0']); u = unit(np.subtract(m['p1'], m['p0'])) * (1 if end else -1)
    c = new_conn('GU', pe, [m['id']], f'gusset {m["role"]}')
    c['forces'] = dict(Nu=Nd)
    Ww = p['h'] + 2 * Lw * math.tan(math.radians(30))
    chk(c, 'tube-to-gusset welds (4 x FW6)', Nd / fil(wsz, Lw, 4), f'Nu {Nd:.0f} kN, Lw {Lw} mm')
    chk(c, 'Whitmore yield', Nd * 1e3 / (0.9 * 245 * Ww * tg), f'Ww {Ww:.0f} mm, PL{tg}')
    n_ = np.array([1.0, 0, 0]) if abs(u[0]) < 0.5 else np.array([0, 1.0, 0])     # brace plane normal
    v = unit(np.cross(n_, u))
    Lg = (Lw + 120) / 1000
    plate(c, pe - u * (Lg / 2 - 0.15), u, v, Lg, 0.30, tg / 1000, 'gusset')
    weld(c, 'FW', wsz, 4 * Lw / 1000, 'slotted tube to gusset'); weld(c, 'FW', 8, 0.6, 'gusset to column web / flange')
    c['spec'] = dict(gusset=f'PL{tg}x300x{Lg*1000:.0f}', welds=f'4 x FW6 x {Lw}', tube='slotted end + end cap PL6')
def strut_end(m, end, Nu):
    p = SEC[m['sec']]; t = 10; side = 0.2 if p['h'] < 150 else 0.25
    pe = np.array(m['p1'] if end else m['p0']); u = unit(np.subtract(m['p1'], m['p0'])) * (1 if end else -1)
    c = new_conn('SE', pe, [m['id']], f'strut end plate {m["role"]}')
    c['forces'] = dict(Nu=Nu)
    chk(c, 'bolts (4-M16 8.8) shear/tension', Nu / (4 * bolt_t(16, '8.8')), f'Nu {Nu:.0f} kN')
    w = np.array([0, 0, 1.0]); f = unit(np.cross(u, w))
    plate(c, pe + u * t / 2000, f, w, side, side, t / 1000, 'end plate')
    for a in (-1, 1):
        for b in (-1, 1): bolt(c, pe + u * t / 1000 + f * a * (side / 2 - 0.04) + w * b * (side / 2 - 0.04), u, 0.016, 0.03, '8.8')
    weld(c, 'FW', 6, math.pi * p['h'] / 1000, 'tube to end plate all round')
    c['spec'] = dict(end_plate=f'PL{t}x{side*1000:.0f}x{side*1000:.0f}', bolts='4-M16 8.8 through rafter / column web')
# crossing points of the CHS X halves -> one crossing plate each (both diagonals slotted, 4 x FW6)
XPTS = []
_halves = [m for m in L['members'] if 'half' in m['role']]
_cnt = collections.Counter(tuple(np.round(p, 3)) for m in _halves for p in (m['p0'], m['p1']))
for pt, k in _cnt.items():
    if k >= 4:
        XPTS.append(list(pt)); hs = [m for m in _halves if tuple(np.round(m['p0'], 3)) == pt or tuple(np.round(m['p1'], 3)) == pt]
        Nd = float(S.CALC['ROD_WALL_HI']['checks'][0][2].split()[1])
        c = new_conn('XC', pt, [m['id'] for m in hs], 'CHS X-brace crossing plate')
        c['forces'] = dict(Nu=Nd)
        chk(c, 'plate yield (Whitmore 2 x 120 mm)', Nd * 1e3 / (0.9 * 245 * 2 * 120 * 12), f'Nu {Nd:.0f} kN, PL12x420x420')
        chk(c, 'welds 4 x FW6 x 100 per tube end', Nd / fil(6, 100, 4), 'FW6')
        plate(c, np.array(pt), [0, 1.0, 0], [0, 0, 1.0], 0.42, 0.42, 0.012, 'crossing plate')
        weld(c, 'FW', 6, 4 * 4 * 0.1, '4 slotted tube ends to crossing plate')
        c['spec'] = dict(plate='PL12x420x420', welds='4 tube ends x 4 x FW6 x 100')
XPTS = [list(map(float, p)) for p in XPTS]
_XP = set(tuple(round(v, 3) for v in p) for p in XPTS)
XPTS = [m_p for m_p in []]
for m in L['members']:
    g = m['grp']
    if g in ('ROD_WALL_HI', 'BD_BR'):
        for e in (0, 1):
            if 'half' in m['role'] and tuple(round(v, 3) for v in (m['p1'] if e else m['p0'])) in _XP: continue
            gusset_chs(m, e)
    elif g in ('STRUT_ROOF', 'STRUT_WALL', 'EAVE_HI', 'EAVE_LO'):
        Nu = float(S.CALC[g]['checks'][0][2].split()[1])
        for e in (0, 1): strut_end(m, e, Nu)
# rods: through-web with bevel washer + double nut, turnbuckle at mid-length (accessories only)
ROD_ACC = collections.Counter()
for m in L['members']:
    if m['grp'] in ('ROD_ROOF_HI', 'ROD_ROOF_LO', 'ROD_WALL_LO'):
        d = SEC[m['sec']]['h']; ROD_ACC[f'turnbuckle M{d}'] += 1; ROD_ACC[f'bevel washer + 2 nuts M{d}'] += 2; ROD_ACC[f'web hole Ø{d+3}'] += 2
    if m['grp'] == 'SAG': ROD_ACC['sag rod nuts M12'] += 4

# ================================================================ 5. purlin / girt cleats, wind post tops, guard post bases
def cleat(at, normal, u, Lc, Wc, t, nb, d, label, axis, members=()):
    c = new_conn('CL', at, list(members), label)
    plate(c, at, u, np.cross(normal, u), Lc, Wc, t, 'cleat')
    for k in range(nb):
        off = (-(nb - 1) / 2 + k) * 0.06
        bolt(c, np.array(at) + unit(u) * off, axis, d, t + 0.004, '4.6')
    weld(c, 'FW', 5, 2 * Lc, 'cleat to support')
    return c
for m in L['members']:
    if m['pre'] == 'P':            # purlin cleats at each rafter (both ends of each bay piece)
        for e in (0, 1):
            pt = np.array(m['p1'] if e else m['p0']); h = SEC[m['sec']]['h'] / 1000; ps = SEC[m['sec']]
            u_ = unit(np.subtract(m['p1'], m['p0'])); w_ = unit(m['web']); w_ = unit(w_ - u_ * (w_ @ u_)); f_ = np.cross(u_, w_)
            off = -(ps['b'] / 2000 + 0.003)            # lipped C: web is on the -f side, cleat against its back face
            nb_ = [x['id'] for x in L['members'] if x['pre'] == 'P' and x is not m and abs(x['p0'][0] - m['p0'][0]) < 0.01 and (np.linalg.norm(np.subtract(x['p0'], pt)) < 0.01 or np.linalg.norm(np.subtract(x['p1'], pt)) < 0.01)]
            cleat(pt + f_ * off, f_, w_, h - 0.03, 0.14, 0.006, 2, 0.012, 'purlin cleat PL6', f_, [m['id']] + nb_)
    if m['pre'] == 'G':            # girt cleats (horizontal plate under the girt web)
        for e in (0, 1):
            pt = np.array(m['p1'] if e else m['p0']); u_ = unit(np.subtract(m['p1'], m['p0']))
            h = SEC[m['sec']]['h'] / 1000; n_ = np.array([0, 0, 1.0]); a = np.array([1.0, 0, 0]) if abs(u_[1]) > 0.5 else np.array([0, 1.0, 0])
            cleat(pt - np.array([0, 0, SEC[m['sec']]['b'] / 2000 + 0.003]) - u_ * (0.05 if e else -0.05), n_, a, h, 0.10, 0.006, 2, 0.012, 'girt cleat PL6', [0, 0, 1], [m['id']])
for m in L['members']:
    if m['pre'] == 'WP':
        top = np.array(m['p1']); p = SEC[m['sec']]
        c = new_conn('WT', top, [m['id']], f'wind post top {m["role"]} (vertical slots, no gravity from the rafter)')
        Hu = 1.6 * 0.54 * 3.7 * 9.4 / 2
        chk(c, 'bolts shear (2-M20 8.8)', Hu / (2 * bolt_v(20, '8.8')), f'Hu {Hu:.0f} kN')
        wd = np.array(m['web']); fdir = np.array([1.0, 0, 0]) if abs(wd[1]) > 0.7 else np.array([0, 1.0, 0])   # normal to the post web
        along = np.cross(fdir, [0, 0, 1.0])
        plate(c, top + fdir * (p['tw'] / 2000 + 0.005) + np.array([0, 0, -0.13]), along, [0, 0, 1], 0.16, 0.26, 0.01, 'slotted cleat')
        for dz in (-0.07, -0.18): bolt(c, top + np.array([0, 0, dz]), fdir, 0.02, 0.025, '8.8')
        weld(c, 'FW', 6, 0.32, 'cleat to rafter bottom flange')
        c['spec'] = dict(cleat='PL10x160x260, vertical slots 22x50', bolts='2-M20 8.8 snug')
for m in L['members']:
    if m['pre'] == 'HP':
        b0 = np.array(m['p0']); h_ = m['L']
        if 'baluster' in m['role']:          # spiral baluster: welded all round to the tread arm top flange (no plate)
            c = new_conn('GP', b0, [m['id']], 'baluster weld to tread arm')
            Mu = 1.6 * 0.9 * h_; Sw = (0.05 * 0.05 + 0.05 ** 2 / 3) * 0.0035 * 1e9          # box fillet weld SHS50, throat 3.5 mm
            chk(c, f'fillet weld all round, Mu {Mu:.2f} kNm (0.9 kN at {h_:.2f} m)', Mu / (0.75 * 0.6 * 480 * Sw / 1e6), 'FW5 all round SHS50 to the arm flange')
            weld(c, 'FW', 5, 0.2, 'baluster all round to arm top flange')
            continue
        c = new_conn('GP', b0, [m['id']], 'guard post base')
        Mu = 1.6 * max(0.75 * 1.2, 0.9) * h_
        chk(c, f'post base moment ({h_:.2f} m, 0.75 kN/m x 1.2 m / 0.9 kN)', Mu / (0.9 * 245 * 10 * 100 ** 2 / 6 / 1e6), 'PL10x100x150, 2-M12 8.8')
        chk(c, 'bolt tension (lever arm 0.10 m, 2-M12 8.8 on one side)', Mu / 0.10 / 2 / (0.75 * 620 * 84.3 / 1e3), '2-M12 8.8')
        plate(c, b0 + np.array([0, 0, 0.0055]), [1, 0, 0], [0, 1, 0], 0.15, 0.10, 0.01, 'base plate')   # sits on the beam top flange
        for sx in (-1, 1): bolt(c, b0 + np.array([sx * 0.05, 0, 0.0]), [0, 0, 1], 0.012, 0.03, '8.8')
        weld(c, 'FW', 5, 0.2, 'post all round')

# ================================================================ 6. shop splices (members longer than 12 m stock)
SPL = []
for m in L['members']:
    if m['L'] > 12.0 and m['pre'] in ('C', 'B', 'R'):
        p0, p1 = np.array(m['p0']), np.array(m['p1']); a = 10.0 / m['L'] if m['pre'] == 'C' else 0.5
        c = new_conn('SP', p0 + (p1 - p0) * a, [m['id']], f'shop CJP splice {m["role"]} ({m["L"]:.2f} m > 12 m stock)')
        weld(c, 'CJP', 0, 2 * SEC[m['sec']]['b'] / 1000 + SEC[m['sec']]['h'] / 1000, 'full-penetration flanges + web, UT 100 %')
        c['spec'] = dict(weld='CJP flanges + web, full strength, UT 100 %')

# ================================================================ output
for c in CONN: c['ur'] = max([x[1] for x in c['checks']] or [0])
summ = collections.Counter(c['type'] for c in CONN)
bolts = collections.Counter((b['kind'], b['grade'], round(b['d'] * 1000), round(b['L'] * 1000)) for b in BOLTS)
plates_kg = sum(p['kg'] for p in PARTS)
wld = collections.defaultdict(float)
for w in WELDS: wld[(w['type'], w['size'])] += w['L']
out = dict(basis=dict(fc=FC, FEXX=FEXX, bolts='F10T (JIS B1186) pretensioned for moment end plates; 8.8 snug-tight for shear; 4.6 for purlin/girt cleats; anchors SS400 rods',
                      checks='AISC 360-16 J3 bolts, J2 welds, J4 elements, J10 local; DG1 base plates; DG16 extended end plates (yield line)'),
           connections=CONN, parts=PARTS, bolts=BOLTS, welds=WELDS, rod_accessories=dict(ROD_ACC),
           summary=dict(by_type=dict(summ), n_bolts=len(BOLTS), plates_kg=round(plates_kg, 1),
                        bolt_list=[dict(kind=k[0], grade=k[1], d=k[2], L=k[3], n=v) for k, v in sorted(bolts.items())],
                        welds=[dict(type=k[0], size=k[1], L=round(v, 1)) for k, v in sorted(wld.items())]))
json.dump(out, open(os.path.join(D, 'connections.json'), 'w'), separators=(',', ':'), ensure_ascii=False)
if __name__ == '__main__':
    print(dict(summ)); print('bolts', len(BOLTS), 'plates', len(PARTS), f'{plates_kg/1000:.2f} t')
    for t in sorted(summ):
        cs = [c for c in CONN if c['type'] == t]; w = max(cs, key=lambda c: c['ur'])
        print(f'{t:4s} n={len(cs):4d} URmax {w["ur"]:.2f} {w["id"]} {w["note"][:60]} {w.get("spec", "")}')
