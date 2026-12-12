"""Sanitary design: fixture count (MR 39 table 2), water demand, storage tank, booster pump, WSFU / DFU pipe sizing,
soil pipe slopes (MR 39 ข้อ 9(5): >= 100 mm, >= 1:10), septic tank, rainwater gutters and downpipes. Writes calc/SN_calc.json + .md."""
import sys; sys.dont_write_bytecode = True
import os, json, math
import proj

WSFU = {'WC': 10, 'UR': 5, 'LAV': 2, 'SH': 4, 'MS': 3, 'HB': 2}      # public, WC / UR on flush valves (SN-001 WC1 WC2 UR1) (IPC table E103.3(2))
DFU = {'WC': 4, 'UR': 2, 'LAV': 1, 'SH': 2, 'MS': 3, 'FD': 2}
# Hunter curves WSFU -> gpm (IPC E103.3(3)): flush valve systems (HUNTER_FV) and flush tank (HUNTER, hose bibs only)
HUNTER_FV = [(10, 27), (20, 35), (30, 41), (40, 46), (50, 51), (60, 55), (80, 62), (100, 68), (120, 73.5), (140, 77.5), (160, 81), (180, 85.5), (200, 90), (250, 101), (300, 108), (400, 127), (500, 143)]
HUNTER = [(6, 5), (10, 8), (20, 14), (30, 20), (40, 24.8), (50, 29), (60, 32), (80, 38), (100, 43.5), (120, 48), (140, 52.5), (160, 57), (180, 61), (200, 65), (250, 75), (300, 85)]
PIPE_V = 2.0          # m/s max water velocity
PVC = [(15, 0.0167), (20, 0.0218), (25, 0.0274), (32, 0.0351), (40, 0.0408), (50, 0.0508), (65, 0.0646), (80, 0.0782), (100, 0.1004)]   # nominal, ID m (PVC 13.5)
# building drain capacity (DFU) at 1:50 (IPC 710.1(1) 1/4"/ft): 100 mm 216, 150 mm 720; horizontal branch 100 mm 160
DRAIN_DFU = {(100, 50): 216, (150, 50): 720, (100, 100): 180, (150, 100): 700}

STAIR_DP_GAP = 0.45                 # R16-SN6: line-A downpipe centre >= 0.45 m from a stair-side heel end (ST1 / ST2), was 0.30
FRONT_X = -7.50                     # front storm collector centre line (R10: moved from -7.10; RP1 retaining edge footing outer face <= RP_FTG, S-101)
def _rp1_edge():
    """R12-S1: RP1 retaining edge footing extent / underside from S_calc r10.rp1_edge (toe x, heel x, footing bottom); lean concrete 50 under it."""
    sp = os.path.join(proj.CD, 'calc', 'S_calc.json')
    e = json.load(open(sp))['r10']['rp1_edge'] if os.path.exists(sp) else dict(toe_x=-7.04, heel_x=-5.79, z_fbot=-0.35)
    return e['toe_x'], e['heel_x'], e['z_fbot']
RP_FTG, RP_HEEL, RP_FTG_BOT = _rp1_edge()   # RP1 retaining edge footing x toe..heel, bottom (S_calc / A-502 detail 3)
LEAN = 0.05                          # lean concrete under the RP1 edge footing: 1:1 influence line taken from its underside (A-502 detail 3)
OD_SOIL, OD_WASTE = 0.114, 0.089   # PVC 100 (4") / 75 (3") outside diameters (m)
CLR = 0.05                          # crown >= 0.05 below a grade-beam soffit
WASTE_IL = 0.70                     # waste start invert: crown +0.79 under the slab soffit +0.85 (- 0.05)
SLAB_SOFFIT = 0.85
BW = 0.25                           # grade beam width GB1 / GB2

def grade_beam_lines(P):
    """GB1 (bottom +0.35) / GB2 (bottom +0.05) centre lines, same set as S-101 (sheets_s.grade_beams / calc_s GB1_F4 GB1_DK)."""
    import calc_s
    gx, gy = P['gx'], P['gy']; ys = list(gy.values())
    CT = calc_s.court_trimmers(P)                     # R12-A1: GB2 x -4.00 broken round the court tree pit + trimmers TB-C (GB2 section) to grid A
    gb2 = [((gx['A'], ys[0]), (gx['A'], ys[-1])), ((gx['B'], ys[0]), (gx['B'], ys[-1])), ((gx['A'], ys[0]), (gx['B'], ys[0])), ((gx['A'], ys[-1]), (gx['B'], ys[-1]))] + CT['gb2'] + CT['tb']
    gb1 = [((gx['A'], y), (gx['B'], y)) for y in ys[1:-1]] + [((-1.97, ys[0]), (-1.97, ys[-1]))] + list(calc_s.GB1_F4) + list(calc_s.GB1_DK)
    return [dict(id='GB1', a=a, b=b, bottom=0.85 - 0.50) for a, b in gb1] + [dict(id='GB2', a=a, b=b, bottom=0.85 - 0.80) for a, b in gb2]

def calc_s_tb(P):
    import calc_s
    c = calc_s.court_trimmers(P)
    return dict(y=c['y'], x=c['x'], clr=c['clr'], clr_A=c['clr_A'], tb=[[list(a), list(b)] for a, b in c['tb']])

def gb_clash(P, items, min_box=0.10, gap=0.05):
    """R12-A2: plan clash check against every grade-beam footprint (GB1 / GB2 / TB-C, width BW).
    items: (name, 'box', (x0, y0, x1, y1)) for pits / boxes / channels sitting inside the beam depth -> clear distance >= min_box;
    (name, 'circle', (x, y, r)) for the tree pit -> >= min_box; (name, 'route', pts, r) for buried pipes -> a pipe may CROSS a beam
    (levels checked separately) but must not run along it: no segment parallel to a beam within BW / 2 + r + gap of its centre line.
    Returns {name: min clearance (m)}."""
    from shapely.geometry import LineString, Point, box as sbox
    gbs = grade_beam_lines(P); out = {}
    fps = [LineString([g['a'], g['b']]).buffer(BW / 2, cap_style=2) for g in gbs]
    for it in items:
        nm, kind = it[0], it[1]
        if kind in ('box', 'circle'):
            geo = sbox(*it[2]) if kind == 'box' else Point(it[2][0], it[2][1]).buffer(it[2][2], 256)
            d = min(f.distance(geo) for f in fps); out[nm] = round(d, 3)
            assert d >= min_box - 1e-6, ('R12 grade beam clash', nm, round(d, 3))
        else:
            pts, r = it[2], it[3]; dmin = 9.0
            for a, b in zip(pts[:-1], pts[1:]):
                for g in gbs:
                    u = (b[0] - a[0], b[1] - a[1]); v = (g['b'][0] - g['a'][0], g['b'][1] - g['a'][1])
                    if abs(u[0] * v[1] - u[1] * v[0]) > 1e-6 * math.hypot(*u) * math.hypot(*v): continue     # crossing / oblique: level check elsewhere
                    d = LineString([a, b]).distance(LineString([g['a'], g['b']])); dmin = min(dmin, d)
                    assert d >= BW / 2 + r + gap - 1e-6, ('R12 pipe runs along a grade beam', nm, g, round(d, 3))
            out[nm] = round(dmin, 3)
    return out

def pedestal_boxes(P):
    """Pedestals (to +0.85) of the footings inside the building, plan boxes; size from S_calc (default 0.50)."""
    sp = os.path.join(proj.CD, 'calc', 'S_calc.json'); ped = {}; pbx = {}
    if os.path.exists(sp):
        fd_ = json.load(open(sp))['fdn']; pbx = fd_.get('ped_boxes', {})          # R20-SN1: real (possibly eccentric) boxes from calc_s
        for p in fd_['pedestals']:
            for b in p['bases']: ped[b] = (p['size'][0] / 1000, p['size'][1] / 1000)
    out = []
    for f in proj.footings(P):
        if f.get('base') in pbx:                                                     # actual box (x0, y0, x1, y1), held faces at 7/A 8/A and grid B
            out.append(dict(base=f.get('base'), at=(f['x'], f['y']), box=tuple(pbx[f['base']]))); continue
        w, h = ped.get(f.get('base'), (0.5, 0.5)); w, h = max(w, h), max(w, h)       # no box in S_calc: square envelope
        out.append(dict(base=f.get('base'), at=(f['x'], f['y']), box=(f['x'] - w / 2, f['y'] - h / 2, f['x'] + w / 2, f['y'] + h / 2)))
    return out

def route_len(r):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(r[:-1], r[1:]))

def crossings(route, gbs):
    """Orthogonal route vs beam centre lines: list of crossings with distance d along the route from its start (levels are checked at the
    upstream beam face d - BW/2, the highest point of the pipe under the beam)."""
    out = []; acc = 0.0
    for a, b in zip(route[:-1], route[1:]):
        sl = math.hypot(b[0] - a[0], b[1] - a[1])
        for g in gbs:
            (p, q) = g['a'], g['b']
            d1 = (b[0] - a[0], b[1] - a[1]); d2 = (q[0] - p[0], q[1] - p[1]); den = d1[0] * d2[1] - d1[1] * d2[0]
            if abs(den) < 1e-9: continue
            t = ((p[0] - a[0]) * d2[1] - (p[1] - a[1]) * d2[0]) / den; u = ((p[0] - a[0]) * d1[1] - (p[1] - a[1]) * d1[0]) / den
            if 1e-6 < t < 1 - 1e-6 and -1e-6 <= u <= 1 + 1e-6:
                out.append(dict(beam=g['id'], at=[round(a[0] + t * d1[0], 2), round(a[1] + t * d1[1], 2)], d=round(acc + t * sl, 3), bottom=g['bottom']))
        acc += sl
    return sorted(out, key=lambda c: c['d'])

def ped_clear(route, peds, r, inv_at, name, check=True, gap=0.10):
    """Route keeps >= gap + pipe radius from every pedestal box (plan)."""
    from shapely.geometry import LineString, box as sbox
    ls = LineString(route)
    for pd in peds:
        if ls.distance(sbox(*pd['box'])) < gap + r - 1e-6:
            if check: raise AssertionError((name, 'pedestal', pd))
            return False
    return True

CEIL = 3.20                 # toilet ceilings C2 +3.20 = A master (wet floor +0.98 + 2.22, R11-A11); ceiling frame top +3.23
OD_PVC = {25: 0.032, 32: 0.040, 40: 0.048, 50: 0.060, 65: 0.076, 75: 0.089, 80: 0.089, 100: 0.114}

def ceiling_coord(P, S, br=None, main_nom=80):
    """Toilet ceiling void (+3.20 ceiling to the mezz beam soffits): one coordinated set of routes + levels, checked here.
    Stacking: ceiling frame +3.23 / water (centre +3.30) / air: vent collector + R07 exhaust duct (invert +3.40), out through wall B in the same
    band under the wall-B girt (girt web horizontal: underside = z - flange/2). Water and air cross only with disjoint bands. EF in R09 R10 R11
    are wall fans on wall B below the ceiling (no ceiling void used); R07 (no outside wall) has a low-profile ceiling fan <= 0.20 m between beams.
    Checks: every service under every beam it crosses (top <= soffit - 0.02), every service-service crossing with disjoint level bands (>= 0.03),
    all bands above the ceiling frame. Beam soffit = top of steel (layout z) - section depth."""
    br = br or {'R09': 65, 'R10': 65, 'R07': 40}
    pu = [20.4, 89.65]
    XW = 13.40                                       # W-R10 line in the R10 / R11 ceilings, parallel to V-N (x 13.11)
    wcw = sorted([p_ for p_ in P['sanitary_fixtures']['WC']['women_annex'] if p_[0] < 14.0], key=lambda p_: p_[1])
    wm0 = min(P['sanitary_fixtures']['WC']['men'], key=lambda p_: p_[0]); ww0 = min(P['sanitary_fixtures']['WC']['women'], key=lambda p_: p_[0])
    xr = P['gx']['B'] + 0.15                         # air pipes run on through wall B (outer face) at the air band
    VY, DY = 93.60, 91.30                            # vent collector / R07 duct lines (y)
    W = lambda c, nom: (round(c - OD_PVC[nom] / 2, 3), round(c + OD_PVC[nom] / 2, 3))
    band = dict(water=W(3.30, main_nom), air=(3.40, round(3.40 + OD_PVC[100], 3)))
    exit_band = band['air']
    sv = [dict(id='W-main', kind='water', nom=main_nom, z=W(3.30, main_nom), route=[pu, [16.6, pu[1]], [16.6, 95.0]]),
          dict(id='W-R09', kind='water', nom=br['R09'], z=W(3.30, br['R09']), route=[[16.6, 93.0], [11.0, 93.0], [11.0, 89.2]]),
          dict(id='W-R10', kind='water', nom=br['R10'], z=W(3.30, br['R10']), route=[[16.6, 95.0], [16.6, 96.8], [XW, 96.8], [XW, round(wcw[-1][1], 2)]]),
          dict(id='W-R07', kind='water', nom=br['R07'], z=W(3.30, br['R07']), route=[[11.0, 90.2], [7.6, 90.2], [7.6, 92.6]]),
          dict(id='V-col', kind='vent', nom=100, z=(3.40, round(3.40 + OD_PVC[100], 3)), route=[[6.79, 93.10], [8.75, 93.10], [8.75, VY], [xr, VY]]),
          dict(id='V-S2', kind='vent', nom=50, z=(3.40, round(3.40 + OD_PVC[50], 3)), route=[[wm0[0], 91.50], [wm0[0], VY]]),
          dict(id='V-N', kind='vent', nom=75, z=(3.40, round(3.40 + OD_PVC[75], 3)), route=[[13.11, 108.0], [13.11, VY]]),
          dict(id='V-S3', kind='vent', nom=50, z=(3.40, round(3.40 + OD_PVC[50], 3)), route=[[ww0[0], ww0[1]], [13.11, ww0[1]]]),
          dict(id='D-R07', kind='duct', nom=100, z=(3.40, 3.50), route=[[8.10, DY], [xr, DY]])]
    # R11-E04: W-R10 inside the R10 / R11 ceilings at x XW (0.29 east of V-N, not in the R12 pocket) + branches to every R10 / R11 WC row and the
    # R10 added basins: row headers sized on their own WSFU (flush valves), one stub per flush valve down the wall behind the bowl
    for id_, nom_, rt_ in fx_branches(P, XW):
        sv.append(dict(id=id_, kind='water', nom=nom_, z=W(3.30, nom_), route=rt_, branch=True))
    from shapely.geometry import LineString as LS
    beams = []
    for m in P['layout']['members']:
        g = m.get('grp', '') or ''
        if not (g.startswith('CM_') or g == 'GIRT'): continue
        (x0, y0, z0), (x1, y1, z1) = m['p0'], m['p1']
        if abs(z1 - z0) > 0.01 or not (2.5 < z0 < 5.0): continue
        if max(x0, x1) < 6.0 or min(x0, x1) > 17.2 or max(y0, y1) < 88.0 or min(y0, y1) > 109.0: continue
        sec = P['layout']['sections'][m['sec']]
        if g == 'GIRT': beams.append(dict(grp=g, a=[x0, y0], b=[x1, y1], soffit=round(z0 - sec['b'] / 2000, 3), w=sec['h'] / 1000))   # web horizontal (layout web=[1,0,0])
        else: beams.append(dict(grp=g, a=[x0, y0], b=[x1, y1], soffit=round(z0 - sec['h'] / 1000, 3), w=sec.get('b', 150) / 1000))
    worst = 9.0; hits = []
    for s_ in sv:
        assert s_['z'][0] >= CEIL + 0.03 - 1e-6, (s_['id'], 'below the ceiling frame')
        ls = LS(s_['route'])
        for bm in beams:
            if ls.intersects(LS([bm['a'], bm['b']]).buffer(bm['w'] / 2 + 0.01, cap_style=2)):
                mg = round(bm['soffit'] - 0.02 - s_['z'][1], 3)
                hits.append(dict(svc=s_['id'], beam=bm['grp'], soffit=bm['soffit'], margin=mg)); worst = min(worst, mg)
    assert worst >= 0.0, [h for h in hits if h['margin'] < 0]
    xs = []
    for i, a in enumerate(sv):
        for b in sv[i + 1:]:
            if a['kind'] == b['kind'] and a['kind'] in ('vent', 'water'): continue      # tees / joints of the same tree
            ia = LS(a['route']).intersection(LS(b['route']))
            if ia.is_empty: continue
            pts = [ia] if ia.geom_type == 'Point' else list(getattr(ia, 'geoms', []))
            for p_ in pts:
                if p_.geom_type != 'Point': continue
                if any(abs(p_.x - q[0]) < 1e-6 and abs(p_.y - q[1]) < 1e-6 for q in (a['route'][0], a['route'][-1])) and a['kind'] == b['kind']: continue
                gap = max(b['z'][0] - a['z'][1], a['z'][0] - b['z'][1])
                xs.append(dict(a=a['id'], b=b['id'], at=[round(p_.x, 2), round(p_.y, 2)], gap=round(gap, 3)))
    assert all(x_['gap'] >= 0.03 for x_ in xs), xs
    beam_lo = sorted({(b_['grp'], b_['soffit']) for b_ in beams if b_['grp'] != 'GIRT'}, key=lambda t: t[1])
    return dict(ceil=CEIL, frame=round(CEIL + 0.03, 2), band=band, exit_band=exit_band, vent_y=VY, duct_y=DY, rise_x=xr, services=sv, beams=beam_lo,
                girt=min(b_['soffit'] for b_ in beams if b_['grp'] == 'GIRT'), deck_soffit=3.935, hits=hits, worst=worst, crossings=xs, void_min=round(beam_lo[0][1] - CEIL, 2))

def fx_branches(P, XW):
    """Water branches from W-R10 (x XW) to the R10 / R11 fixtures: (id, nom, route). R10 WC row: header 0.30 behind the bowls; R11 west row
    (bowls face +x, valves at the wall x 12.76): one stub each; R11 rear row (bowls face -x, valves at the lining x 16.65): header x 16.10 (clear of
    column B/6 + pier) + stubs; R10 added basins: header y 101.45."""
    F = P['sanitary_fixtures']['WC']; out = []
    def nom_of(w): return pipe_for(gpm(w) * 0.0631, 25)[0]
    wr = sorted(F['women'], key=lambda p_: p_[0]); yh = round(wr[0][1] + 0.30, 2)
    out.append(('W-R10a', nom_of(len(wr) * WSFU['WC']), [[wr[0][0], yh], [wr[-1][0], yh]]))
    ann = F['women_annex']; west = sorted([p_ for p_ in ann if p_[0] < 14.0], key=lambda p_: p_[1]); rear = sorted([p_ for p_ in ann if p_[0] >= 14.0], key=lambda p_: p_[1])
    for i, p_ in enumerate(west): out.append((f'W-R11w{i + 1}', nom_of(WSFU['WC']), [[XW, round(p_[1], 2)], [12.76, round(p_[1], 2)]]))
    yr0 = 102.20; xr_ = 16.10
    out.append(('W-R11r', nom_of(len(rear) * WSFU['WC']), [[XW, yr0], [xr_, yr0], [xr_, round(rear[-1][1], 2)]]))
    for i, p_ in enumerate(rear): out.append((f'W-R11r{i + 1}', nom_of(WSFU['WC']), [[xr_, round(p_[1], 2)], [16.65, round(p_[1], 2)]]))
    la = sorted(P['sanitary_fixtures']['LAV']['women_add'], key=lambda p_: p_[0])
    out.append(('W-R10L', nom_of(len(la) * WSFU['LAV']), [[XW, round(la[0][1] - 0.25, 2)], [la[0][0], round(la[0][1] - 0.25, 2)]]))
    return out

def sec_h(P, sec): return P['layout']['sections'][sec]['h'] / 1000

def gpm(w, fv=True):
    H = HUNTER_FV if fv else HUNTER
    for (a, qa), (b, qb) in zip(H[:-1], H[1:]):
        if a <= w <= b: return qa + (qb - qa) * (w - a) / (b - a)
    return H[-1][1] if w > H[-1][0] else H[0][1]

def pipe_for(q_ls, min_nom=15):
    for nom, d in PVC:
        if nom < min_nom: continue
        v = q_ls / 1000 / (math.pi * d * d / 4)
        if v <= PIPE_V: return nom, round(v, 2)
    return 100, None

def run():
    P = proj.load(); S = P['sanitary']; F = P['sanitary_fixtures']
    cnt = dict(WC_men=len(F['WC']['men']), WC_acc=len(F['WC']['acc']), WC_women=len(F['WC']['women']) + len(F['WC']['women_annex']),
               UR=len(F['UR']['men']) + len(F['UR']['men_add']), LAV_men=len(F['LAV']['men']), LAV_acc=len(F['LAV']['acc']),
               LAV_women=len(F['LAV']['women']) + len(F['LAV']['women_add']), SH=len(F['SH']['men']) + len(F['SH']['women']), MS=len(F['MS']['maid']))
    area = P['areas']['gf'] + P['areas']['mezz'] + P['areas']['deck']
    units = math.ceil(area / 200)
    req = dict(WC_men=1 * units, UR=2 * units, LAV_men=1 * units, WC_women=3 * units, LAV_women=1 * units)
    have = dict(WC_men=cnt['WC_men'] + cnt['WC_acc'], UR=cnt['UR'], LAV_men=cnt['LAV_men'] + cnt['LAV_acc'], WC_women=cnt['WC_women'], LAV_women=cnt['LAV_women'])
    fixture_check = [dict(item=k, req=req[k], have=have[k], ok=have[k] >= req[k]) for k in req]
    # demand / storage
    Qd = S['water_lpcd'] * S['peak_users_day'] / 1000
    tank_req = Qd * S['storage_days']
    tank_n = math.ceil(tank_req / 10.0); tank = dict(n=tank_n, each_m3=10.0, total=tank_n * 10.0, type='ถังเก็บน้ำ PE บนดิน 10,000 ลิตร', at=[19.6, 93.2])
    # WSFU / peak flow
    nWC = cnt['WC_men'] + cnt['WC_acc'] + cnt['WC_women']; nLAV = cnt['LAV_men'] + cnt['LAV_acc'] + cnt['LAV_women']
    W = nWC * WSFU['WC'] + cnt['UR'] * WSFU['UR'] + nLAV * WSFU['LAV'] + cnt['SH'] * WSFU['SH'] + cnt['MS'] * WSFU['MS'] + 2 * WSFU['HB']
    q = gpm(W) * 0.0631
    main_nom, main_v = pipe_for(q)
    # pump: static (tank low level +0.30 -> highest pipe run +3.30 between the wet-room ceilings +3.20 and the lowest beam soffit +3.46) + friction (main ~ 45 m equiv x 1.3, Hazen-Williams C 150) + residual 15 m (flush valve, 1.5 bar)
    d = dict(PVC)[main_nom]; Lp = 45 * 1.3
    hf = 10.67 * Lp * (q / 1000) ** 1.852 / (150 ** 1.852 * d ** 4.87)
    H = (3.30 - 0.30) + hf + 15.0
    kw = 9.81 * q / 1000 * H / 0.55
    pump = dict(q_ls=round(q, 2), q_lpm=round(q * 60), H=round(H, 1), kw=round(kw, 2), motor=next(m for m in (0.37, 0.55, 0.75, 1.1, 1.5, 2.2, 3.0, 3.7, 4.0, 5.5) if m >= kw * 1.15),
                type='ปั๊มน้ำอัตโนมัติแบบแรงดันคงที่ + ถังแรงดัน (1 ชุด) + ปั๊มสำรอง 1 ชุด สลับทำงาน', at=[20.4, 89.65])
    supply = dict(meter='มาตรวัดน้ำ กปภ. 1 นิ้ว (25 มม.) ที่แนวเขตด้านหน้า', meter_pipe=25, feed=f'ท่อ PE 100 PN10 Ø 32 มม. มาตรวัด → ถังเก็บน้ำ ฝังดินลึก 0.50 ม.',
                  main=f'ท่อ PVC ชั้น 13.5 Ø {main_nom} มม. จากปั๊มเข้าห้องน้ำ (ขนาดคำนวณจากรูใน PVC 13.5 ห้ามเปลี่ยนชนิดท่อโดยไม่คำนวณใหม่)', v=main_v, main_nom=main_nom)
    # branches: each toilet group gets its own branch sized by its own WSFU
    nSH = len(F['SH']['men'])
    groups = {'ชาย (R09)': (cnt['WC_men'] * WSFU['WC'] + cnt['UR'] * WSFU['UR'] + cnt['LAV_men'] * WSFU['LAV'] + nSH * WSFU['SH'], True),
              'หญิง (R10 + R11)': (cnt['WC_women'] * WSFU['WC'] + cnt['LAV_women'] * WSFU['LAV'] + (cnt['SH'] - nSH) * WSFU['SH'], True),
              'ผู้พิการ + แม่บ้าน (R06 R07)': (cnt['WC_acc'] * WSFU['WC'] + cnt['LAV_acc'] * WSFU['LAV'] + cnt['MS'] * WSFU['MS'], True),
              'ก๊อกสนาม 2 จุด (หลังอาคาร)': (2 * WSFU['HB'], False)}
    branches = []
    for k, (w, fv) in groups.items():   # branch serving a flush valve >= 25 mm
        qq = gpm(w, fv) * 0.0631; nom, v = pipe_for(qq, 25 if fv else 15); branches.append(dict(group=k, wsfu=w, q_ls=round(qq, 2), nom=nom, v=v))
    # drainage DFU, soil pipes 100 mm at 1:10 (MR 39), waste 1:50
    dfu_soil = nWC * DFU['WC'] + cnt['UR'] * DFU['UR']
    dfu_waste = nLAV * DFU['LAV'] + cnt['SH'] * DFU['SH'] + cnt['MS'] * DFU['MS'] + 7 * DFU['FD']
    septic_at = [19.9, 99.5]
    ffl = P['levels']['ffl']['z']; inv0 = ffl - 0.35
    ud_x = 17.50                       # rear U-drain centreline (0.30 + 2 x 0.10 walls = x 17.25-17.75); grid-B pedestal east faces held <= x 17.20 by calc_s (R20-SN1, 50 clear)
    import calc_s
    assert abs(ud_x - calc_s.UD_X) < 1e-9, ('U-drain line differs from calc_s', ud_x, calc_s.UD_X)
    assert all(pb_['box'][2] <= ud_x - 0.25 - 0.05 + 1e-6 for pb_ in pedestal_boxes(P) if 66.70 <= pb_['at'][1] <= 118.38), ('R20-SN1 pedestal into the U-drain clearance', [pb_ for pb_ in pedestal_boxes(P) if pb_['box'][2] > ud_x - 0.30 + 1e-6])
    ic = [18.2, septic_at[1]]          # inspection / junction chamber IC-1 (x 17.90-18.50) clear of the rear U-drain (x 17.25-17.75); LPS ring is in GB2 on grid B (x 16.86), rods at x 19.50 (E calc); 4 soil runs drop in separately
    ic_max = -0.45                     # soil runs pass under the U-drain (invert about -0.12, base -0.22): crown <= -0.25 at the crossing
    wm0 = min(F['WC']['men'], key=lambda p_: p_[0]); ww0 = min(F['WC']['women'], key=lambda p_: p_[0])     # soil runs start at the first WC of each row (R11-A02 set-out)
    runs = [('ส้วมผู้พิการ R07', tuple(F['WC']['acc'][0])), ('ส้วมชาย R09', tuple(wm0)), ('ส้วมหญิง R10', tuple(ww0)), ('ส้วมหญิงส่วนต่อ R11', (13.11, 108.0))]
    # ---- routes under the slab, clear of the grade beams (GB1 0.25 x 0.50 top +0.85 bottom +0.35, GB2 0.25 x 0.80 bottom +0.05) and pedestals
    GBX = grade_beam_lines(P); PED = pedestal_boxes(P)
    # runs west of the F4 tie x 8.56 (R07) go y-first (cross the frame GB1 at grid 5 only, 4.6 m from the start); the others x-first to a lane
    # x 15.60 / 15.35 / 15.10 then along y; IC-1 entries 0.15 apart inside its 0.60 face, y-first runs between the north and south x-first runs
    yfirst = [x < 8.56 for _, (x, y) in runs]
    xf = [i for i in range(len(runs)) if not yfirst[i]]
    order = sorted([i for i in xf if runs[i][1][1] < ic[1]], key=lambda i: runs[i][1][1]) + [i for i in range(len(runs)) if yfirst[i]] + \
        sorted([i for i in xf if runs[i][1][1] >= ic[1]], key=lambda i: runs[i][1][1])
    soil = []
    for k, (name, (x, y)) in enumerate(runs):
        ly = round(ic[1] + (order.index(k) - (len(runs) - 1) / 2) * 0.15, 3)
        if yfirst[k]: route = [(x, y), (x, ly), (ic[0] - 0.3, ly)]
        else: lx = round(15.6 - 0.25 * xf.index(k), 2); route = [(x, y), (lx, y), (lx, ly), (ic[0] - 0.3, ly)]
        L = route_len(route) + 0.3
        cr = crossings(route, GBX)
        i0 = min([inv0] + [c['bottom'] - CLR - OD_SOIL + (c['d'] - BW / 2) / 10 for c in cr]); i0 = math.floor(i0 * 100 + 1e-6) / 100
        inv = min(i0 - L / 10, ic_max); i0 = round(inv + L / 10, 2)
        for c in cr: c['inv'] = round(i0 - (c['d'] - BW / 2) / 10, 3); c['crown'] = round(c['inv'] + OD_SOIL, 3); c['lim'] = round(c['bottom'] - CLR, 2) + 0.0
        assert all(c['crown'] <= c['lim'] + 1e-6 for c in cr), (name, cr)
        ped_clear(route, PED, OD_SOIL / 2, lambda d_: i0 - d_ / 10, name)
        soil.append(dict(run=name, at=[x, y], route=[list(p) for p in route], L=round(L, 1), slope='1:10', inv_start=round(i0, 2), inv_tank=round(inv, 2),
                         depth_below_site=round(P['levels']['site']['z'] - inv, 2), cross=cr))
    # ---- waste Ø 75 1:50: each fixture to the nearest point of a soil route reachable without crossing a grade beam or a pedestal
    waste = []
    for g in ('LAV', 'UR', 'SH', 'MS', 'FD'):
        for kk, pts_ in F.get(g, {}).items():
            if not isinstance(pts_, list): continue
            for p_ in pts_:
                best = None
                for si, s_ in enumerate(soil):
                    rt = s_['route']; acc = 0.0
                    for a, b in zip(rt[:-1], rt[1:]):
                        sl = math.hypot(b[0] - a[0], b[1] - a[1])
                        t0 = max(0.0, min(1.0, ((p_[0] - a[0]) * (b[0] - a[0]) + (p_[1] - a[1]) * (b[1] - a[1])) / sl ** 2))
                        for t in sorted({t0} | {min(1.0, k_ * 0.25 / sl) for k_ in range(int(sl / 0.25) + 1)}):     # projection + every 0.25 m (junction low enough)
                            j = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])); dj = acc + t * sl
                            for path in ([tuple(p_), (p_[0], j[1]), j], [tuple(p_), (j[0], p_[1]), j]):
                                path = [q for i_, q in enumerate(path) if i_ == 0 or math.hypot(q[0] - path[i_ - 1][0], q[1] - path[i_ - 1][1]) > 1e-6]
                                Lw = route_len(path)
                                if WASTE_IL - Lw / 50 < s_['inv_start'] - dj / 10 + 0.02: continue          # waste enters >= 0.02 above the soil invert
                                if crossings(path, GBX) or not ped_clear(path, PED, OD_WASTE / 2, None, None, check=False, gap=0.05): continue
                                if best is None or Lw < best[0] - 1e-6: best = (Lw, si, path, dj)
                        acc += sl
                assert best, (g, p_)
                Lw, si, path, dj = best; s_ = soil[si]
                wj = round(WASTE_IL - Lw / 50, 3); sj = round(s_['inv_start'] - dj / 10, 3)
                assert wj >= sj and WASTE_IL + OD_WASTE <= SLAB_SOFFIT - CLR, (g, p_, wj, sj)
                waste.append(dict(fx=g, at=list(p_), path=[[round(q[0], 3), round(q[1], 3)] for q in path], L=round(Lw, 2), run=f"S{si + 1}", il_start=WASTE_IL, il_end=wj, soil_il=sj))
    allc = [c for s_ in soil for c in s_['cross']]
    gb_check = dict(n=len(allc), worst=round(max(c['crown'] - c['lim'] for c in allc), 3), gb1_lim=round(0.85 - 0.50 - CLR, 2), gb2_lim=round(0.85 - 0.80 - CLR, 2) + 0.0,
                    n_waste=len(waste), waste_L_max=round(max(w['L'] for w in waste), 2), waste_il_min=min(w['il_end'] for w in waste),
                    waste_drop_min=round(min(w['il_end'] - w['soil_il'] for w in waste), 2), od_soil=OD_SOIL, od_waste=OD_WASTE, clr=CLR)
    deepest = min(s['inv_tank'] for s in soil)
    ic_out = round(deepest - 0.05, 2); tank_in = round(ic_out - (septic_at[0] - 1.0 - ic[0]) / 10, 2)
    Qww = 0.8 * Qd
    sept_req = max(Qww * 1.0, 4.0)        # aerobic packaged: HRT >= 24 h on average flow
    sept_n = math.ceil(sept_req / 8.0)
    septic = dict(Q=round(Qww, 1), V_req=round(sept_req, 1), n=sept_n, each=8.0, inlet_inv=tank_in, ic=dict(id='IC-1', at=ic, size='0.60 x 0.60 ม. ค.ส.ล. ฝาเหล็กหล่อ', out_inv=ic_out, bottom=round(ic_out - 0.10, 2)), outlet_inv=round(tank_in - 0.10, 2), at=septic_at, type=S['septic']['type'],
                  effluent=f"BOD ออก ≤ {S['septic']['bod_out_limit']} มก./ล. (ประกาศ ทส. มาตรฐานน้ำทิ้งอาคาร)",
                  outlet='น้ำทิ้งหลังบำบัด ท้องท่อต่ำกว่ารางระบายน้ำ: ไหลลงบ่อสูบรวม ค.ส.ล. 0.60 x 0.60 ม. แยกนอกถัง (ก้น -2.20) ปั๊มน้ำทิ้ง 0.4 kW 1 ชุด + ลูกลอยเตือนระดับสูง (ไฟ+เสียง ที่แผง AP-1 เคาน์เตอร์ต้อนรับ R03) ส่งท่อ PE Ø 50 + check valve + gate valve ขึ้นรางระบายน้ำหลังอาคาร → รางระบายน้ำสาธารณะ')
    # effluent sump levels: tank 2 outlet -> sump inlet falls 0.05 (PVC 100 over ~0.5 m); alarm 0.08 below the inlet; pump start / stop give 0.30 m draw-down
    oi = septic['outlet_inv']; zb_s = -2.20
    septic['sump'] = dict(inlet=round(oi - 0.05, 2), alarm=round(oi - 0.13, 2), start=round(oi - 0.28, 2), stop=round(oi - 0.58, 2), bottom=zb_s)
    sm_ = septic['sump']; assert sm_['inlet'] > sm_['alarm'] > sm_['start'] > sm_['stop'] > sm_['bottom'] + 0.20, sm_
    # ---- aeration: 100-150 L/min per 8 m3 aerobic tank (maker range) -> design 150 L/min per tank; head = diffuser depth + losses
    q_t = 150; Qa = q_t * sept_n; Ha = 2.0 + 0.5; eta = 0.40
    kw_a = Qa / 60000 * 9810 * Ha / eta / 1000
    septic['blower'] = dict(q_tank=q_t, q_total=Qa, head_m=Ha, eta=eta, kw_calc=round(kw_a, 3), kw=next(m for m in (0.15, 0.25, 0.37, 0.55, 0.75) if m >= kw_a * 1.1),
                            alarm=f'ลูกลอยเตือนระดับสูงบ่อสูบ {septic["sump"]["alarm"]:+.2f} → ไฟกะพริบ + เสียง ที่แผง AP-1 เคาน์เตอร์ต้อนรับ R03 (แบตเตอรี่สำรอง) / blower มีสวิตช์แรงดันลมต่ำแจ้งเตือนที่เดียวกัน')
    # ---- flotation (groundwater at grade, tanks EMPTY, buoyant unit weights, tank self weight ignored)
    gw = P['levels']['site']['z']; g_w, g_c, g_s = 9.81, 24.0, 18.0          # soil gamma_sat 18 kN/m3 [ASSUMED, sand backfill]
    TL, TW, TH, base = 2.40, 2.00, 2.30, -2.90                            # tank envelope [ASSUMED maker 8 m3 FRP, confirm with shop drawing]; top -0.60
    gap = 0.50; top = base + TH; riser = 2 * math.pi * 0.30 ** 2            # 2 access risers dia 0.60 per tank (no soil above)
    U = sept_n * TL * TW * TH * g_w
    for proj_, ts in ((p_, t_) for t_ in (0.30, 0.35, 0.40, 0.45, 0.50) for p_ in (0.30, 0.40, 0.50, 0.60)):
        SL, SW_ = sept_n * TL + (sept_n - 1) * gap + 2 * proj_, TW + 2 * proj_
        Ws = SL * SW_ * ts * (g_c - g_w)
        Wp = (SL * SW_ - sept_n * TL * TW) * (gw - base) * (g_s - g_w)
        Wt = sept_n * (TL * TW - riser) * (gw - top) * (g_s - g_w)
        FS = (Ws + Wp + Wt) / U
        if FS >= 1.2: break
    net = TL * TW * TH * g_w - (TL * TW - riser) * (gw - top) * (g_s - g_w)      # per tank, carried by the straps into the slab
    n_st = 4; swl = math.ceil(1.5 * net / n_st / 5) * 5
    # effluent sump: RC 0.60 x 0.60 inside, walls 0.15, base -2.20 on a 0.20 slab projecting 0.30
    si, sw_, sb, stp = 0.60, 0.15, 0.20, 0.30; so = si + 2 * sw_; sbs = so + 2 * stp; zb = septic['sump']['bottom']; ztop = gw + 0.10
    Us = si * si * (gw - zb) * g_w
    Rs = (so * so - si * si) * (ztop - zb) * (g_c - g_w) + sbs * sbs * sb * (g_c - g_w) + (sbs * sbs - so * so) * (gw - zb) * (g_s - g_w)
    septic['flotation'] = dict(gw=gw, tank=dict(L=TL, W=TW, H=TH, base=base, top=round(top, 2)), U_kN=round(U, 1), slab=dict(L=round(SL, 2), W=round(SW_, 2), t=ts, proj=proj_, bottom=round(base - ts, 2), excav=round(base - ts - 0.05, 2)),
                               W_slab=round(Ws, 1), W_soil_proj=round(Wp, 1), W_soil_top=round(Wt, 1), FS=round(FS, 2), strap_net_kN=round(net, 1), straps=n_st, strap_swl_kN=swl,
                               sump=dict(U_kN=round(Us, 1), R_kN=round(Rs, 1), FS=round(Rs / Us, 2), slab=sbs, t=sb, wall=sw_),
                               basis='น้ำใต้ดินที่ระดับลาน +0.20 ถังว่าง หน่วยน้ำหนักลอยตัว (คอนกรีต 24 ดินอิ่มตัว 18 kN/ลบ.ม.) ไม่นับน้ำหนักถัง')
    assert septic['flotation']['FS'] >= 1.2 and septic['flotation']['sump']['FS'] >= 1.2
    # excavation limit (base slab + sump + 0.60 m working space, same as E calc) and the blower on its own pad OUTSIDE it (north side, R10-E05)
    sx_, sy_ = septic_at; pj_ = proj_
    exc = [round(sx_ - 1.0 - pj_ - 0.60, 2), round(sy_ - 2.6 - pj_ - 0.60, 2), round(max(sx_ + 1.0 + pj_, sx_ + 1.5 + 0.75) + 0.60, 2), round(sy_ - 0.2 + 2.9 * (sept_n - 1) + pj_ + 0.60, 2)]
    blw = [21.60, round(exc[3] + 0.25 + 0.30, 2)]                   # pad 0.60 x 0.60, 0.25 m clear of the excavation line
    FENCE_X = P['site']['fence']['x']                                # R11-A10: rear fence x 23.05 (excavation edge 22.75 + 0.30)
    assert blw[1] - 0.30 >= exc[3] + 0.20 and blw[0] + 0.30 <= FENCE_X - 0.60 and exc[2] + 0.30 <= FENCE_X + 1e-6, (exc, FENCE_X)
    septic['blower']['at'] = blw; septic['blower']['pad'] = 0.60; septic['exc'] = exc
    septic['blower']['air'] = round(abs(blw[1] - (sy_ - 0.2 + 2.9 * (sept_n - 1))) + abs(blw[0] - sx_) + 2 * 1.5, 1)   # PE 20 air line to the far diffuser + 2 drops
    # rainwater: 4 roof faces, eaves at A (front, behind the parapet: box gutter) and B (rear eave gutter)
    i = S['rain']['intensity_mm_h']; gx = P['gx']; gy = P['gy']; rx = P['grid']['ridge_x']
    faces = [('หลังคาสูง ด้านหน้า (box gutter หลัง parapet แนว A)', gy['4'] - P['grid']['envelope']['y0'], rx - P['grid']['envelope']['x0']),
             ('หลังคาสูง ด้านหลัง (box gutter หลัง parapet แนว B)', gy['4'] - P['grid']['envelope']['y0'], P['grid']['envelope']['x1'] - rx),
             ('หลังคาต่ำ ด้านหน้า (box gutter หลัง parapet แนว A)', P['grid']['envelope']['y1'] - gy['4'], rx - P['grid']['envelope']['x0']),
             ('หลังคาต่ำ ด้านหลัง (box gutter หลัง parapet แนว B)', P['grid']['envelope']['y1'] - gy['4'], P['grid']['envelope']['x1'] - rx)]
    rain = []
    for name, Lg, w in faces:
        A = Lg * w; Q = i / 1000 * A / 3600 * 1000
        # box-gutter outlet dia 100 at 75 mm head (half the 150 mm gutter depth): min(weir 1.6 x pi D h^1.5, orifice 0.6 A sqrt(2gh)); downpipe 6.0 L/s
        hO, dO = 0.075, 0.100
        cap_out = min(1.6 * math.pi * dO * hO ** 1.5, 0.6 * math.pi * dO ** 2 / 4 * math.sqrt(2 * 9.81 * hO)) * 1000
        q_lim = min(6.0, cap_out)
        # gutter 300 x 150 steel box: Manning n 0.012, flowing at 0.10 m depth, slope 1:200 -> capacity
        b, h, n, s = 0.30, 0.10, 0.012, S['rain']['gutter_slope']; Ar = b * h; R = Ar / (b + 2 * h); cap = Ar * R ** (2 / 3) * s ** 0.5 / n * 1000
        side = 'A' if 'แนว A' in name else 'B'; ys = [v for k, v in gy.items() if (float(v) <= gy['4'] + 0.01) == ('สูง' in name)]
        if 'ต่ำ' in name: ys = [v for k, v in gy.items() if float(v) >= gy['4'] + 0.01]
        # outlet positions: grid lines + mid-bays (bracket to wall); flow per outlet = its tributary gutter length (half way to the neighbours / roof ends)
        za, zb = (P['grid']['envelope']['y0'], gy['4']) if 'สูง' in name else (gy['4'], P['grid']['envelope']['y1'])
        cand = sorted(set([float(v) for v in ys] + [round((a_ + b_) / 2, 2) for a_, b_ in zip(sorted(ys)[:-1], sorted(ys)[1:])] + ([round((za + min(ys)) / 2 + 0.0, 2)] if min(ys) - za > 4.0 else [])))
        if side == 'A':     # front: downpipes only in the planter strips (not in the entrance court, on the stairs or the ramp)
            # R16-SN6: a planter end that is a stair-side return (ST1 / ST2 box edge, where the EW heel stops: S-105) keeps the downpipe 0.45 off it
            # (0.30 elsewhere) so the Ø 150 heel sleeve stays clear of the heel end / return corner
            stb_ = [s_['box'] for s_ in P['stairs'] if 'risers' in s_ and 'box' in s_]
            def _end_m(yv_, b_): return STAIR_DP_GAP if any(abs(yv_ - y_) < 0.01 and sb_[0] < b_[2] and sb_[2] > b_[0] for sb_ in stb_ for y_ in (sb_[1], sb_[3])) else 0.3
            pls = [(b_[1] + _end_m(b_[1], b_), b_[3] - _end_m(b_[3], b_)) for b_ in P['site']['planters']]
            cand = sorted({round(y_, 2) for lo_, hi_ in pls for y_ in [lo_ + 0.5 * k_ for k_ in range(int((hi_ - lo_) / 0.5) + 1)] + [hi_] if za - 0.01 <= y_ <= zb + 0.01
                           and all(abs(y_ - yr_) >= 1.0 for yr_ in (71.20, 95.00))})     # laterals >= 1.0 m from the front LPS earth rods (E calc LPS_FRONT_Y, x -6.20; R17-E4 y 95.00)
        for ndp in range(2, len(cand) + 1):
            pick = sorted({min(cand, key=lambda c_: abs(c_ - (za + (i_ + 0.5) * (zb - za) / ndp))) for i_ in range(ndp)})
            bnd = [za] + [(a_ + b_) / 2 for a_, b_ in zip(pick[:-1], pick[1:])] + [zb]
            qs = [Q * (b_ - a_) / (zb - za) for a_, b_ in zip(bnd[:-1], bnd[1:])]
            if len(pick) == ndp and max(qs) <= q_lim: break
        qseg = max(qs)
        dps = [[gx[side] + (-0.45 if side == 'A' else 0.64), y] for y in pick]      # B side: over the U-drain channel centre x 17.50
        dps = [[(-4.60 if (side == 'A' and 103.5 <= p[1] <= 118.2) else p[0]), p[1]] for p in dps]   # beside RP1: downpipe in the planter strip, not on the ramp
        rain.append(dict(dps=dps, qs=[round(q_, 2) for q_ in qs], side=side, face=name, A=round(A, 1), Q=round(Q, 2), dp=ndp, dp_nom=100, q_dp=round(qseg, 2), gutter='รางเหล็กอาบสังกะสี 0.8 มม. 300 x 150 มม. ลาด 1:200',
                         cap=round(cap, 2), cap_out=round(cap_out, 2), ur_out=round(qseg / cap_out, 3), ur=round(max(qseg / 6.0, qseg / cap_out, qseg / cap), 3)))
    assert all(r['ur'] <= 1.0 for r in rain)
    # open U-channel around the sides and rear (cheaper than a 150 mm pipe ring, which is too small): Manning n 0.013, 1:300, 0.25 m water depth
    b, h, n, s_ = 0.30, 0.25, 0.013, 1 / 300; Ar = b * h; R = Ar / (b + 2 * h); cap = Ar * R ** (2 / 3) * s_ ** 0.5 / n * 1000
    Qt = sum(r['Q'] for r in rain if r['side'] == 'B')
    # front downpipes (line A): PVC Ø 200 collector under the front apron x FRONT_X (clear of the grid-A caps, x -6.34..-3.34, and of the RP1 edge footing), high point at mid length,
    # 1:200 to the corner catch pits; sized on the worse side (downpipes are not split evenly)
    fr = [p for r in rain if r['side'] == 'A' for p in r['dps']]
    ymid = (P['grid']['envelope']['y0'] + P['grid']['envelope']['y1']) / 2
    # entrance court (roof void y 90.40-95.60): the low roof falls towards line A; the strip ridge -> court edge drains into a
    # 150 x 100 eave gutter at x -2.30..-2.45 (WC court face), one DP Ø 100 at the y 90.40 corner down to catch pit CP-C in the court floor;
    # CP-C also takes the open court floor (via the grated channel along the glass line) and the tree-pit sub-drain; PVC Ø 100 lateral to the collector.
    # (the line-A low gutter area above still counts the full face incl. this strip and the void: conservative)
    cb = P['site']['court']['box']; rb = P['roof']['court']['box']
    rp_x = min(r['box'][0] for r in P['stairs'] if r['id'] == 'RP1')
    Ag = (rx - rb[2]) * (rb[3] - rb[1]); Af_ = (cb[2] - cb[0]) * (cb[3] - cb[1])
    Qg = i / 1000 * Ag / 3600 * 1000; Qf_ = i / 1000 * Af_ / 3600 * 1000
    bg, hg = 0.15, 0.075; Ag_ = bg * hg; Rg = Ag_ / (bg + 2 * hg); capg = Ag_ * Rg ** (2 / 3) * S['rain']['gutter_slope'] ** 0.5 / 0.012 * 1000
    d100 = 0.094; A1 = math.pi * d100 ** 2 / 4; cap100 = A1 * (d100 / 4) ** (2 / 3) * (1 / 100) ** 0.5 / 0.010 * 1000
    hO, dO = 0.075, 0.100; cap_o = min(1.6 * math.pi * dO * hO ** 1.5, 0.6 * math.pi * dO ** 2 / 4 * math.sqrt(2 * 9.81 * hO)) * 1000
    # court gutter x -2.30..-2.45 hung on the court face of wall WC; DP-C under it on the WC court face (A-601 D8)
    # R12-A3: CP-C set-out from yaml (inside cp_in, walls cp_wall) rim +0.96, outlet invert -0.15 (crown under the GB2 soffits it crosses)
    CT = P['site']['court']; cp_ = list(CT['cp'])
    court = dict(gutter='รางน้ำ COLORBOND 0.47 มม. 150 x 100 มม. ขอบคอร์ต x -2.30..-2.45 (หน้าผนัง WC ด้านคอร์ต) ลาด 1:200 ไปมุม y 90.40', A_roof=round(Ag, 1), Q_roof=round(Qg, 2), cap_gutter=round(capg, 2),
                 gx=[-2.45, -2.30], dp=[-2.38, round(rb[1] + 0.35, 2)],      # R11-A15: DP-C y 90.55 -> 90.75 (foot clear of pedestal BPP-044 y <= 90.55)
                 dp_nom=100, cap_out=round(cap_o, 2), ur_dp=round(Qg / min(6.0, cap_o), 3), ur_gutter=round(Qg / capg, 3),
                 pit=cp_, pit_size=CT['cp_in'], pit_out=round(CT['cp_in'] + 2 * CT['cp_wall'], 3), pit_il=-0.15, rim=CT['cp_rim'], A_floor=round(Af_, 1), Q_floor=round(Qf_, 2), Q=round(Qg + Qf_, 2),
                 lat=dict(nom=100, slope='1:100', cap=round(cap100, 2), ur=round((Qg + Qf_) / cap100, 3)))
    # R12-A1/A3: tree pit circle Ø tree_d at CT['tree'] (moved off the grid-A GB2, GB2 x -4.00 broken round it: calc_s.court_trimmers);
    # CP-C moved south of the pit to (-2.50, 91.30): 0.40 inside / 0.55 outside (75 walls), lateral straight west from the CP-C WEST face at
    # y = cp y to the front collector (crosses GB2 x -4.00 / grid A south of trimmer TB-C), DP-C drops into the CP-C south face (short Ø 100 leg),
    # the grated channel (moved off the glass-line GB1 to x -2.35) runs D01 -> CP-C north face. Clearances to the pit / beams / pads asserted.
    from shapely.geometry import LineString as _LS, Point as _Pt, box as _bx
    TP = CT['tree']; TPR = CT['tree_d'] / 2; TP_CLR = 0.30; hwi = CT['cp_in'] / 2; hwo = hwi + CT['cp_wall']; ylat = cp_[1]
    cpb = (cp_[0] - hwo, cp_[1] - hwo, cp_[0] + hwo, cp_[1] + hwo)
    lr = [[round(cp_[0] - hwo, 3), ylat], [FRONT_X, ylat]]
    _circ = _Pt(TP[0], TP[1]).buffer(TPR, 256)
    tp_clr = round(_LS(lr).distance(_circ), 3); assert tp_clr >= TP_CLR - 1e-6, ('R12 lateral vs tree pit', tp_clr)
    pit_clr = round(_circ.distance(_bx(*cpb)), 3); assert pit_clr >= 0.30 - 1e-6, ('R12 CP-C vs tree pit', pit_clr)
    pads_ = [f for f in proj.footings(P) if f.get('kind') == 'pad']
    pad_c = min((round(_bx(*cpb).distance(_bx(f['x'] - f['cap'][0] / 2, f['y'] - f['cap'][1] / 2, f['x'] + f['cap'][0] / 2, f['y'] + f['cap'][1] / 2)), 3), f['base']) for f in pads_)
    assert pad_c[0] >= 0.30 - 1e-6, ('R12 CP-C vs pad footing', pad_c)
    Ll = route_len(lr); crl = crossings(lr, grade_beam_lines(P))
    for c in crl: c['inv'] = round(court['pit_il'] - (c['d'] - BW / 2) / 100, 3); c['crown'] = round(c['inv'] + OD_SOIL, 3); c['lim'] = round(c['bottom'] - CLR, 3)
    assert all(c['crown'] <= c['lim'] + 1e-6 for c in crl), crl
    PED_ = pedestal_boxes(P); ped_clear(lr, PED_, OD_SOIL / 2, None, 'CP-C lateral')
    il_col = round(-0.35 - abs(ylat - (P['grid']['envelope']['y0'] + P['grid']['envelope']['y1']) / 2) / 200, 3)
    court['lat'].update(route=lr, L=round(Ll, 2), inv_end=round(court['pit_il'] - Ll / 100, 3), col_inv=il_col, cross=crl, tp_clr=tp_clr, tp_r=TPR, tp_c=list(TP), tp_min=TP_CLR, y=ylat,
                        out='west', drop=round(court['pit_il'] - Ll / 100 - il_col, 3), pit_clr=pit_clr, pad_clr=pad_c[0], pad=pad_c[1])
    assert court['lat']['inv_end'] > il_col + 0.05, court['lat']
    # DP-C: foot at (dp x, dp y) on the WC court face -> Ø 100 north into the CP-C south wall, invert 0.10 above the CP-C outlet
    dpf = list(court['dp']); assert cp_[0] - hwi + OD_SOIL / 2 <= dpf[0] <= cp_[0] + hwi - OD_SOIL / 2, dpf
    br = [dpf, [dpf[0], round(cp_[1] - hwo, 3)]]; Lb = route_len(br)
    inv_j = round(court['pit_il'] + 0.10, 3); inv_dpf = round(inv_j + Lb / 100 + 0.01, 3)
    b_clr = round(_LS(br).distance(_circ), 3); assert b_clr >= TP_CLR - 1e-6, b_clr
    assert not crossings(br, grade_beam_lines(P)); ped_clear(br, PED_, OD_SOIL / 2, None, 'DP-C branch')
    court['dp_branch'] = dict(route=br, L=round(Lb, 2), junction=br[-1], d_j=0.0, inv_j=inv_j, inv_dp=inv_dpf, tp_clr=b_clr, nom=100, into='CP-C')
    court['dp_pit'] = court['dp_branch']['L']
    # R13-SN6: DP-C support. Wall WC only spans +4.23 .. +7.47 (calc_s S2), so below +4.23 the Ø 100 would stand free in the open court (G1 glass
    # 0.41 m away): clamps <= DP_CC c/c on a stand-off arm from the nearest solid steel post reaching the court floor .. +4.23 (layout.json),
    # U-bolt band round the post (no drilling / welding of the post); above +4.23 clamps on the WC wall at the same pitch.
    WC_Z0, DP_CC, zf_ = 4.23, 1.50, CT['z_edge']
    best = None
    for m in P['layout']['members']:
        (x0_, y0_, z0_), (x1_, y1_, z1_) = m['p0'], m['p1']
        if abs(x0_ - x1_) > 0.05 or abs(y0_ - y1_) > 0.05 or min(z0_, z1_) > zf_ or max(z0_, z1_) < WC_Z0: continue
        if not any(m.get('grp', '').startswith(g_) for g_ in ('CY_P', 'RIB_P', 'WP_')): continue
        d_ = math.hypot(x0_ - dpf[0], y0_ - dpf[1])
        if best is None or d_ < best[0]: best = (d_, m)
    assert best and best[0] <= 0.60, ('R13 DP-C: no post within 0.60 m', best)
    pm = best[1]; hs_ = float(pm['sec'].split('x')[0][3:]) / 2000 if pm['sec'].startswith('SHS') else 0.06
    arm = round(best[0] - hs_, 3)                                          # post face -> pipe centre
    z_top = round(WC_Z0 - 0.10, 2); z_bot = round(zf_ + 0.40, 2); n_ = math.ceil((z_top - z_bot) / DP_CC - 1e-9)
    zc_ = [round(z_bot + k * (z_top - z_bot) / n_, 2) for k in range(n_ + 1)]
    assert all(b_ - a_ <= DP_CC + 1e-6 for a_, b_ in zip(zc_[:-1], zc_[1:])) and WC_Z0 + DP_CC - z_top >= 0.10
    g1_ = round(abs(-1.97 - dpf[0]), 2)
    court['dp_branch']['support'] = dict(post=f"{pm.get('grp')} {pm['sec']}", post_at=[round(pm['p0'][0], 3), round(pm['p0'][1], 3)], d=round(best[0], 3), arm=arm, z_clamps=zc_, cc_max=DP_CC,
                                         wall_from=WC_Z0, g1_clr=g1_, desc=f"ท่อ DP-C ใต้ผนัง WC (+{WC_Z0:.2f} ลงมา) ยึดแคลมป์รัดท่อสเตนเลส บนแขนยื่นเหล็กฉาก L50x50x5 ยาว {arm + 0.10:.2f} ม. จากเสา {pm.get('grp')} {pm['sec']} ({pm['p0'][0]:.2f}, {pm['p0'][1]:.2f}) รัดเสาด้วย U-bolt M10 (ไม่เจาะ/ไม่เชื่อมเสา) ที่ " + ' / '.join(f"{z_:+.2f}" for z_ in zc_) + f" (≤ {DP_CC:.2f} ม.) เหนือ +{WC_Z0:.2f} ยึดผนัง WC ทุก ≤ {DP_CC:.2f} ม.")
    # grated channel D01 -> CP-C north face, x off the glass-line GB1 (R12-A2)
    d01 = next(d for d in P['openings'] if isinstance(d, dict) and d.get('tag') == 'D01')
    ch_r = [list(p_) for p_ in CT['ch']]; y_top = ch_r[0][1]
    bc, hc = 0.10, 0.075; bco = bc + 0.05                                                                       # channel 100 inside, body 150 outside
    assert abs(ch_r[-1][1] - (cp_[1] + hwo)) < 0.01 and abs(ch_r[-1][0] - cp_[0]) + bc / 2 <= hwi + 1e-6, ch_r     # enters the CP-C north wall inside the pit width
    assert y_top >= d01['at'][1] + d01['w'] / 2 - 1e-6                                                          # covers the whole D01 width
    ch_clr = round(_circ.distance(_LS(ch_r).buffer(bco / 2, cap_style=2)), 3); assert ch_clr >= 0.10 - 1e-6, ('R12 channel vs tree pit', ch_clr)
    Lch = round(sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(ch_r[:-1], ch_r[1:])), 2)
    Ac = bc * hc; Rc = Ac / (bc + 2 * hc); capc = Ac * Rc ** (2 / 3) * (1 / 100) ** 0.5 / 0.013 * 1000   # polymer channel n 0.013, water 75 mm
    z_d01 = CT['z_d01']; z_cp = CT['cp_rim']
    assert abs((CT['ch_il'][0] - CT['ch_il'][1]) - Lch / 100) <= 0.01 and CT['ch_il'][1] > court['pit_il'] + 0.30, (CT['ch_il'], Lch)
    court['channel'] = dict(route=ch_r, L=Lch, w=bc, w_out=bco, depth=0.10, slope='1:100', cap=round(capc, 2), Q=round(Qf_, 2), ur=round(Qf_ / capc, 3), z_d01=z_d01, z_cp=z_cp, z_edge=CT['z_edge'],
                            inv_top=CT['ch_il'][0], inv_cp=CT['ch_il'][1], tp_clr=ch_clr, grate='ตะแกรงเหล็กหล่อ / สเตนเลส กันส้นรองเท้า (heel-safe) รับน้ำหนักคนเดิน A15')
    court['tree'] = dict(c=list(TP), d=CT['tree_d'], soil=CT['tree_soil'], tb=calc_s_tb(P))
    # R12-A1: tree-pit sub-drain (perforated PVC Ø 50 ring in 100 gravel under the soil) -> solid PVC Ø 50 1:50 straight to the CP-C north face
    TS = P['site']['court']; zg = TS['z_d01'] if 'z_grate' not in TS else TS['z_grate']
    # R13-SN4: the entry is set >= SD_IN (0.10) inside the CP-C inside west face (was on the centre line tree -> pit: x -2.67, tangent to the inside
    # corner x -2.70); straight line tree centre -> entry point, pipe edge >= 0.05 clear of the D01 channel body entering the same face
    SD_IN = 0.10; xin = max(cp_[0] - hwi + SD_IN, TP[0] + (cp_[0] - TP[0]) * (TP[1] - (cp_[1] + hwo)) / (TP[1] - cp_[1]))
    p1 = (round(xin, 3), cp_[1] + hwo); ux, uy = p1[0] - TP[0], p1[1] - TP[1]; dl = math.hypot(ux, uy); ux, uy = ux / dl, uy / dl
    p0 = (TP[0] + TPR * ux, TP[1] + TPR * uy)
    assert cp_[0] - hwi + SD_IN - 1e-6 <= p1[0] <= cp_[0] + hwi - SD_IN, ('R13 sub-drain entry too near the CP-C inside corner', p1)
    sd_ch = round(abs(CT['ch'][-1][0] - p1[0]) - 0.15 / 2 - 0.03, 3); assert sd_ch >= 0.05 - 1e-6, ('R13 sub-drain vs D01 channel', sd_ch)
    Lsd = math.hypot(p1[0] - p0[0], p1[1] - p0[1]); soil_b = round(zg - CT['tree_soil'], 3); gr_b = round(soil_b - 0.10, 3)
    inv0 = round(gr_b + 0.02, 3); inv1 = round(inv0 - Lsd / 50, 3)
    assert inv1 >= court['pit_il'] - 1e-6, ('R12 sub-drain below the CP-C outlet', inv1)
    court['tree'].update(z_grate=zg, soil_b=soil_b, gravel_b=gr_b, kerb=[0.10, 0.30],
                         subdrain=dict(nom=50, slope='1:50', route=[[round(p0[0], 3), round(p0[1], 3)], [round(p1[0], 3), round(p1[1], 3)]], L=round(Lsd, 2), inv_pit=inv0, inv_cp=inv1,
                                      in_corner=round(p1[0] - (cp_[0] - hwi), 3), ch_clr=sd_ch))
    court['inlets'] = dict(dp=round(Qg, 2), channel=round(Qf_, 2))      # lateral total Q = DP-C (Y junction, R11-A15) + CP-C (channel / court floor); lateral check uses the sum
    assert court['channel']['ur'] <= 1.0 and abs(court['Q'] - (Qg + Qf_)) < 0.02
    assert court['gx'][0] <= court['dp'][0] <= court['gx'][1]
    assert max(court['ur_dp'], court['ur_gutter'], court['lat']['ur']) <= 1.0
    qsd = [sum(q_ for r in rain if r['side'] == 'A' for p, q_ in zip(r['dps'], r['qs']) if (p[1] < ymid) == lo) + (court['Q'] if (court['pit'][1] < ymid) == lo else 0) for lo in (True, False)]
    d200 = 0.192; Af = math.pi * d200 ** 2 / 4; capf = Af * (d200 / 4) ** (2 / 3) * (1 / 200) ** 0.5 / 0.010 * 1000
    front = dict(x=FRONT_X, nom=200, slope='1:200', Q_side=[round(q_, 2) for q_ in qsd], Q_half=round(max(qsd), 2), cap=round(capf, 1), ur=round(max(qsd) / capf, 3), il_start=-0.35, il_end=round(-0.35 - 25.5 / 200, 2), n_dp=len(fr),
                 desc=f'ท่อรวมน้ำฝนหน้าอาคาร PVC 8.5 Ø 200 มม. แนว x {FRONT_X:.2f} นอกฐานราก F1 และนอกฐานขอบกันดินทางลาด RP1 (ขอบทางลาด x {rp_x:.2f} ผิวนอกฐาน ≤ {RP_FTG:.2f} ผิวท่อห่าง ≥ {RP_FTG - FRONT_X - 0.11:.2f} ม.) ดินกลบ ≥ 0.30 ม. จุดสูงกลางอาคาร ลาด 1:200 ลงบ่อพักมุมอาคาร x {FRONT_X:.2f} → ท่อ Ø 200 ลอดลานหน้า')
    assert RP_FTG - (FRONT_X + 0.11) >= 0.15 - 1e-6, 'front collector vs RP1 edge footing'
    # R16-SN6: line-A downpipes through the EW heel (S-105): one PVC Ø 150 sleeve each at the DP plan point; S reads front_dp_sleeves (y, x)
    stb_ = [s_['box'] for s_ in P['stairs'] if 'risers' in s_ and 'box' in s_]
    fsl = [dict(y=p[1], x=p[0], dp_nom=100, sleeve_nom=150, stair_gap=round(min(min(abs(p[1] - sb_[1]), abs(p[1] - sb_[3])) for sb_ in stb_), 2))
           for p in sorted(fr, key=lambda q_: q_[1]) if not (103.5 <= p[1] <= 118.2)]
    assert all(f_['stair_gap'] >= STAIR_DP_GAP - 1e-6 for f_ in fsl), fsl
    front['dp_sleeves'] = fsl
    # laterals DP -> collector that run under the ramp RP1 (incl. its top landing): concrete surround under the ramp, PVC Ø 150 sleeve through the
    # retaining edge footing, inspection pit 0.40 x 0.40 at the collector junction outside the ramp (rodding access), cleanout at the DP foot
    rp_ = next(r for r in P['stairs'] if r['id'] == 'RP1'); ry0 = min(rp_['box'][1], rp_['top_landing'][1]); ry1 = rp_['box'][3]
    front['ramp_laterals'] = []
    for p in fr:
        if not (ry0 - 0.20 <= p[1] <= ry1 + 0.20): continue
        pit_ = [FRONT_X, p[1]]; assert pit_[0] + 0.20 <= RP_FTG - 0.10, pit_
        front['ramp_laterals'].append(dict(y=p[1], x_dp=p[0], L=round(p[0] - FRONT_X, 2), L_under=round(rp_['box'][2] - rp_x if p[0] >= rp_['box'][2] else p[0] - rp_x, 2), pit=pit_, pit_size=0.40,
                                           q=next(q_ for r in rain if r['side'] == 'A' for pp, q_ in zip(r['dps'], r['qs']) if pp == p)))
    # R11-S01 / A-502 detail 3 (S/A agent): lateral sleeves through the RP1 edge footing (x -7.04 toe .. -5.79 heel, thickened to -0.65 over 0.80 m
    # at each lateral): pipe inverts at the toe face / sleeve centres toe + heel / collector junction. Invert at the DP = toe + (x_dp - toe) / 100.
    RLV = {106.80: dict(col=-0.421, toe=-0.39, c_toe=-0.34, c_heel=-0.33, thick=[106.40, 107.20]), 113.80: dict(col=-0.456, toe=-0.43, c_toe=-0.38, c_heel=-0.37, thick=[113.40, 114.20])}
    X_TOE, X_HEEL = RP_FTG, RP_HEEL
    for rl in front['ramp_laterals']:
        v = RLV[round(rl['y'], 2)]; rl.update(v, x_toe=X_TOE, x_heel=X_HEEL, inv_heel=round(v['toe'] + (X_HEEL - X_TOE) / 100, 3), inv_dp=round(v['toe'] + (rl['x_dp'] - X_TOE) / 100, 3), ftg_bot=-0.65)
        il_c = -0.35 - abs(rl['y'] - ymid) / 200; assert v['col'] < v['toe'] < rl['inv_heel'] < rl['inv_dp'] and abs(v['col'] - il_c) <= 0.002, (rl, il_c)   # collector invert matches the 1:200 line
        rl['cover_bot'] = round(min(v['c_toe'], v['c_heel']) - 0.084 + 0.65, 3)                      # Ø 150 sleeve (OD 0.168) to the thickened soffit -0.65
        assert rl['inv_dp'] - v['toe'] >= (rl['x_dp'] - X_TOE) / 100 - 0.001 and rl['cover_bot'] >= 0.15, rl
    # R11-A05 / R12-A2: D02 threshold slot drain (yaml site.d02, x clear of the glass-line GB1) -> trap box (0.30 outside, >= 0.10 off the GB1 face).
    # R13-SN1: NO sleeve in GB2 x -4.00 (S-101 note 9: no beam penetrations, crown <= 0.00 under GB2): the box is deepened, its outlet invert set so
    # the PVC 100 1:100 west passes UNDER GB2 with the crown <= GB2 soffit - CLR at the upstream beam face, then on to the DP (-4.60, 113.80) of the
    # ramp lateral (Y into the DP leg below the planter, well above the lateral invert). R13-SN5: backwater flap valve on the box outlet (own line to
    # the IP y 113.80 would need a 2nd Ø 150 sleeve through the RP1 edge footing: S/A scope, not taken). Slot + box wholly west of GB1.
    wk_ = P['site']['walkway']['box']; d02 = next(d for d in P['openings'] if isinstance(d, dict) and d.get('tag') == 'D02'); DD = P['site']['d02']
    A02 = d02['w'] * (wk_[2] - wk_[0]); Q02 = i / 1000 * A02 / 3600 * 1000
    # R14-SN2: the 0.30 box (1.25 deep) left no hand access to the flap valve. Box now cast in situ: inside D2_IN square (arm reach to the outlet
    # <= 1.2 m), walls D2_WALL, floor D2_FLOOR on 50 lean; east outside face kept >= D2_GB1 off the glass-line GB1 (same 0.105 as before), so the
    # slot drain moves 0.10 west (x -2.45) to enter the box through its south wall inside the east inner face (>= 0.05 margin).
    D2_IN, D2_WALL, D2_FLOOR, D2_LEAN = 0.60, 0.10, 0.15, 0.05
    gb1_face = DD['box'][0] + DD['box_out'] / 2 + 0.105                                    # glass-line GB1 west face (yaml box face 0.105 clear)
    D2_OUT = D2_IN + 2 * D2_WALL; hb = D2_OUT / 2
    bxc = round(gb1_face - 0.105 - hb, 3); sx_ = round(bxc + D2_IN / 2 - 0.05 - DD['slot_w'] / 2, 2)      # box centre x / slot centre x
    DD = dict(DD, slot=[[sx_, DD['slot'][0][1]], [sx_, DD['slot'][-1][1]]], box=[bxc, round(DD['slot'][-1][1] + hb, 2)], box_out=D2_OUT)
    bx0 = list(DD['box']); xs_ = -4.00
    dr = [bx0, [-4.30, bx0[1]], [-4.60, 113.80]]; L02 = route_len(dr)            # R13-SN1: straight through under GB2, bend 0.18 past its face
    gbx = [g for g in grade_beam_lines(P) if g['id'] == 'GB2' and abs(g['a'][0] - xs_) < 1e-6 and abs(g['b'][0] - xs_) < 1e-6 and min(g['a'][1], g['b'][1]) <= bx0[1] <= max(g['a'][1], g['b'][1])][0]
    lim02 = round(gbx['bottom'] - CLR, 3) or 0.0                                              # crown limit under GB2 (S-101 note 9: <= 0.00)
    d_face = abs(bx0[0] - xs_) - BW / 2 - hb                                           # box outlet face -> upstream GB2 face
    inv_out = math.floor((lim02 - OD_SOIL + d_face / 100) * 100 - 1e-6) / 100 - 0.01   # 0.01 setting-out margin
    def inv02(sd): return round(inv_out - (sd - hb) / 100, 3)                          # invert at distance sd along the route from the box centre
    cr02 = crossings(dr, grade_beam_lines(P))
    for c in cr02: c['inv'] = inv02(c['d'] - BW / 2); c['crown'] = round(c['inv'] + OD_SOIL, 3); c['lim'] = round(c['bottom'] - CLR, 3)
    assert cr02 and all(c['crown'] <= c['lim'] + 1e-6 for c in cr02), cr02
    assert all(c['beam'] == 'GB2' for c in cr02), cr02                                 # no GB1 crossed
    cx02 = next(c for c in cr02 if abs(c['at'][0] - xs_) < 0.01)
    inv_dp2 = inv02(L02); inv_s = cx02['inv']; sl_c = round(inv02(cx02['d']) + OD_SOIL / 2, 3)
    box_bot = round(inv_out - 0.15, 2)                                                 # 150 silt / trap sump below the outlet
    slot = [list(p_) for p_ in DD['slot']]; assert slot[0][1] <= d02['at'][1] - d02['w'] / 2 + 0.01 and abs(slot[-1][1] - (bx0[1] - hb)) < 0.01, slot
    assert bx0[0] - D2_IN / 2 + 0.05 - 1e-6 <= slot[0][0] - DD['slot_w'] / 2 and slot[0][0] + DD['slot_w'] / 2 <= bx0[0] + D2_IN / 2 - 0.05 + 1e-6 and DD['inv'] - inv_out >= 0.30
    z_top = P['site']['court']['z_d01']; reach = round(z_top - inv_out, 2)
    assert D2_IN >= 0.60 - 1e-6 or reach <= 0.90, ('flap valve out of reach', D2_IN, reach)       # >= 0.60 inside: kneeling arm reach to the outlet <= 1.2 m
    assert reach <= 1.20 + 1e-6, ('flap valve deeper than arm reach', reach)
    rl13 = next(r_ for r_ in front['ramp_laterals'] if abs(r_['y'] - 113.80) < 0.01)
    assert abs(dr[-1][1] - rl13['y']) < 0.01 and abs(dr[-1][0] - rl13['x_dp']) < 0.01 and inv_dp2 > rl13['inv_dp'] + 0.20, (inv_dp2, rl13['inv_dp'])
    rl13['q_d02'] = round(Q02, 2); rl13['q'] = round(rl13['q'] + Q02, 2)
    front['d02'] = dict(box=dr[0], box_out=DD['box_out'], slot=slot, slot_w=DD['slot_w'], route=dr, L=round(L02, 2), inv0=DD['inv'], inv_sleeve=inv_s, sleeve_c=sl_c, sleeve_x=xs_, inv_dp=inv_dp2, A=round(A02, 2), Q=round(Q02, 2), ur=round(Q02 / cap100, 3), nom=100,
                        sleeve='ไม่มี (ลอดใต้ GB2)',                                    # R13-SN1: GB2 sleeve deleted; sleeve_c / inv_sleeve = pipe centre / invert under GB2
                        no_sleeve=True, inv_out=inv_out, box_bot=box_bot, box_depth=round(P['site']['court']['z_d01'] - box_bot, 2),
                        cross=[dict(c) for c in cr02], crown_gb2=cx02['crown'], lim_gb2=lim02, j_above=round(inv_dp2 - rl13['inv_dp'], 3),
                        flap='วาล์วกันน้ำย้อน (flap valve) PVC Ø 100 สวมปากท่อออกผนังตะวันตกในบ่อดัก (ข้อต่อสวมถอดได้ + ห่วงดึงสแตนเลส) ถอดล้างจากปากบ่อ ไม่ต้องลงบ่อ', into='DP y 113.80 (Y ขาท่อลง ใต้กระบะต้นไม้)',
                        box_in=D2_IN, wall_t=D2_WALL, floor_t=D2_FLOOR, lean_t=D2_LEAN, reach=reach, z_top=z_top, gb1_face=round(gb1_face, 3),
                        box_desc=f"บ่อดัก ค.ส.ล. หล่อในที่ ภายใน {D2_IN:.2f} x {D2_IN:.2f} ผนัง {D2_WALL * 1000:.0f} พื้น {D2_FLOOR * 1000:.0f} บนคอนกรีตหยาบ {D2_LEAN * 1000:.0f} เหล็ก DB12@0.20 สองทาง / ก้นบ่อ sump 0.15 ใต้ท่อออก",
                        grate=f"ฝาตะแกรงเหล็กชุบกัลวาไนซ์ {D2_IN + 0.04:.2f} x {D2_IN + 0.04:.2f} ช่อง ≤ 13 มม. (กันส้นรองเท้า) บนกรอบเหล็กฉาก L50x50x5 หล่อฝังขอบบ่อ ยึดสลักกันขโมย ถอดได้ รับน้ำหนักคนเดิน (EN 1433 A15) ผิวเรียบระดับทางเดิน",
                        slot_product='ราง slot drain สำเร็จรูป (polymer concrete / สแตนเลส) กว้างภายใน 100 ตัวราง ' + f"{DD['slot_w'] * 1000:.0f}" + ' ร่องรับน้ำ 12-15 มม. ปลายรางทะลุผนังใต้บ่อดัก (ปลายเปิด + ยางกันซึม) รับน้ำหนักคนเดิน A15',
                        slot_depth=round(z_top - DD['inv'], 2), slot_inv=DD['inv'])
    for rl in front['ramp_laterals']: rl['ur'] = round(rl['q'] / cap100, 3); assert rl['ur'] <= 1.0, rl
    # R12-A2: grade-beam clash check (plan) for every pit / box / channel / buried route of the front + court drainage
    ch_ = court['channel']; cx_ = ch_['route'][0][0]; po_ = court['pit_out'] / 2; pc_ = court['pit']
    front['gb_clash'] = gb_clash(P, [('CP-C', 'box', (pc_[0] - po_, pc_[1] - po_, pc_[0] + po_, pc_[1] + po_)), ('tree pit', 'circle', (*court['tree']['c'], court['tree']['d'] / 2)),
                                     ('D01 channel', 'box', (cx_ - ch_['w_out'] / 2, ch_['route'][-1][1], cx_ + ch_['w_out'] / 2, ch_['route'][0][1])),
                                     ('D02 box', 'box', (bx0[0] - hb, bx0[1] - hb, bx0[0] + hb, bx0[1] + hb)),
                                     ('D02 slot drain', 'box', (slot[0][0] - DD['slot_w'] / 2, slot[0][1], slot[0][0] + DD['slot_w'] / 2, slot[-1][1])),
                                     ('CP-C lateral', 'route', court['lat']['route'], OD_SOIL / 2), ('DP-C leg', 'route', court['dp_branch']['route'], OD_SOIL / 2), ('tree sub-drain', 'route', court['tree']['subdrain']['route'], 0.03),
                                     ('D02 pipe', 'route', dr, OD_SOIL / 2)] + [(f"ramp lateral y {rl['y']:.2f}", 'route', [[rl['x_dp'], rl['y']], [FRONT_X, rl['y']]], 0.084) for rl in front['ramp_laterals']]
                                 + [(f"soil {r_['run']}", 'route', r_['route'], OD_SOIL / 2) for r_ in soil])
    # corner catch pits 0.60 x 0.60 on the collector line at the drain ends, clear of the RP1 bottom landing and its retaining edge footing
    front['corner_pits'] = [[FRONT_X, round(67.58 - 0.88, 2)], [FRONT_X, round(117.63 + 0.75, 2)]]; front['corner_pit_size'] = 0.60
    front['corner_clear'] = round(RP_FTG - (FRONT_X + 0.30), 2); assert front['corner_clear'] >= 0.10, front['corner_clear']
    # R10 / R12-S1: RP1 edge footing x toe..heel (S_calc r10.rp1_edge) bottom z_fbot on lean concrete 50. ONE basis with A-502 detail 3: the 1:1
    # line is taken down from the toe corner of the LEAN CONCRETE UNDERSIDE (z_fbot - 0.05); the collector trench (0.50 wide, bedding 0.10) must
    # stay above it, otherwise the gap under the footing is filled with lean concrete to the trench bottom. The pipe is laid before the footing is cast.
    TW, BED, WALL = 0.50, 0.10, 0.0045
    il_y = lambda y: -0.35 - abs(y - ymid) / 200
    tr_edge = FRONT_X + TW / 2; line_z = RP_FTG_BOT - LEAN - (RP_FTG - tr_edge)   # 1:1 line from the lean-concrete underside at the toe, level at the trench's near wall
    fy = [rp_['top_landing'][1], rp_['box'][3]]                                   # footing length along the ramp outer edge
    tb = [round(il_y(y) - WALL - BED, 3) for y in fy]
    lean = [y for y, t in zip(fy, tb) if t < line_z - 1e-6]
    front['ftg'] = dict(x=[RP_FTG, RP_HEEL], bot=RP_FTG_BOT, lean=LEAN, lean_bot=round(RP_FTG_BOT - LEAN, 3), y=fy, trench_w=TW, tr_edge=round(tr_edge, 2), line_z=round(line_z, 3), tb=tb, tb_min=min(tb),
                        il=[round(il_y(y), 3) for y in fy], lean_extra=bool(lean), lean_to=round(min(tb), 2) if lean else None, pipe_edge=round(FRONT_X + 0.11, 2))
    storm = dict(ud_x=ud_x, ud_il=[round(P['levels']['site']['z'] - 0.25, 2), round(P['levels']['site']['z'] - 0.25 - ((117.63 - 67.58) / 2 + 0.88) / 300, 2)],   # rear drain invert: high point / corners (SN-103)
                 front=front, court=court, pipe='รางระบายน้ำ ค.ส.ล. รูปตัวยู กว้าง 0.30 ม. ลึก 0.25-0.45 ม. ฝาตะแกรงเหล็ก ลาด 1:300 (ช่วงข้ามฐานราก: พื้นรางหล่อชนหลังฐานราก -0.25 โดยตรง ไม่มีคอนกรีตหยาบ) รอบด้านข้างและด้านหลัง (ด้านหลัง แนว x 17.50 พ้นผิวตอม่อกริด B x ≤ 17.20 ห่าง ≥ 50 มม.) ต่อท่อ PVC Ø 200 มม. ลอดทางเดินหน้า 2 จุด',
                 cap_ls=round(cap, 1), Q_total=round(Qt, 1), outfall=P['site']['utilities']['drain'], ur=round(Qt / cap, 3))
    # vent: 4 group vents dia 50 collected under the mezz / above the ceilings into one header dia 100 (= building drain size, conservative),
    # out through wall B at vy, up the wall to >= 0.30 m above the low-roof parapet, >= 3.0 m (plan) from every condenser
    E_ = P['electrical']; par_low = next(z['parapet'] for z in P['roof']['zones'] if z['id'] == 'RL')
    pads = [(a['at'][0], a['span'][0] + (a['span'][1] - a['span'][0]) * i / max(1, a['units'] - 1)) for a in E_['ac_points'] for i in range(a['units'])]
    CC = ceiling_coord(P, S, {'R09': branches[0]['nom'], 'R10': branches[1]['nom'], 'R07': branches[2]['nom']}, main_nom)
    vx, vy = P['gx']['B'] + 0.25, CC['vent_y']
    dmin = min(math.hypot(vx - px, vy - py) for px, py in pads)
    vent = dict(at=[vx, vy], nom=100, branch=50, top=round(par_low + 0.30, 2), parapet=par_low, d_ac=round(dmin, 1), exit_z=CC['exit_band'])
    assert dmin >= 3.0 and vent['top'] >= 8.70
    vent_txt = (f"ท่ออากาศ PVC Ø {vent['branch']} มม. ทุกกลุ่มส้วม (≥ 25 มม. ตามกฎกระทรวง) รวมเป็นท่อ Ø {vent['nom']} เหนือฝ้าห้องน้ำ (ท้องท่อ {CC['band']['air'][0]:+.2f}) ออกผนังแนว B ที่ y {vy:.2f} "
                f"ท้องท่อ {CC['exit_band'][0]:+.2f} เหนือแป girt ยึดผนังขึ้นถึง {vent['top']:+.2f} (เหนือ parapet หลังคาต่ำ {par_low:+.2f} ≥ 0.30 ม.) ห่างคอยล์ร้อนแอร์ใกล้สุด {vent['d_ac']} ม. (≥ 3.0 ม.) ปลายครอบกันฝน + ตะแกรง")
    # rear-yard set-out (R10-E07): every item behind wall B with its plan extents; pads / tanks / pits / excavation must not overlap
    from shapely.geometry import box as sbox, Point as SP
    pdw, pdl = 0.60, 1.20                          # condenser pad (E calc AC_PAD) [ASSUMED]
    tk = tank; st = septic; sxs, sys_ = st['at']; icx, icy = st['ic']['at']
    yard = [dict(item='รางยู (กว้างรวมผนัง)', box=[ud_x - 0.25, 66.70, ud_x + 0.25, 118.38])]
    for a in E_['ac_points']:
        ys = [a['span'][0] + (a['span'][1] - a['span'][0]) * i_ / max(1, a['units'] - 1) for i_ in range(a['units'])]
        yard.append(dict(item=f"แท่นคอยล์ร้อน {a['id']} {a['units']} x {pdw:.2f} x {pdl:.2f} @{(ys[-1] - ys[0]) / max(1, len(ys) - 1):.2f}", box=[a['at'][0] - pdw / 2, ys[0] - pdl / 2, a['at'][0] + pdw / 2, ys[-1] + pdl / 2],
                         centre=f"x {a['at'][0]:.2f} y {ys[0]:.2f}-{ys[-1]:.2f}", parts=[[a['at'][0] - pdw / 2, y_ - pdl / 2, a['at'][0] + pdw / 2, y_ + pdl / 2] for y_ in ys]))
    for i_ in range(tk['n']):
        c_ = [tk['at'][0], tk['at'][1] - 1.2 + i_ * 2.6]; yard.append(dict(item=f"ถังเก็บน้ำ {i_ + 1} Ø 2.30 (ฐาน Ø 2.60)", box=[c_[0] - 1.30, c_[1] - 1.30, c_[0] + 1.30, c_[1] + 1.30], centre=f"x {c_[0]:.2f} y {c_[1]:.2f}", circle=c_))
    yard.append(dict(item='ห้องปั๊ม 1.50 x 2.00', box=[pump['at'][0] - 0.75, pump['at'][1] - 1.0, pump['at'][0] + 0.75, pump['at'][1] + 1.0]))
    yard.append(dict(item=f"IC-1 0.60 x 0.60 / บ่อแบ่ง 0.40", box=[icx - 0.30, icy - 0.30, 18.90, icy + 0.30]))
    yard.append(dict(item=f"ถังบำบัด {st['n']} x 2.00 x 2.40 (ห่าง 0.50)", box=[sxs - 1.0, sys_ - 2.6, sxs + 1.0, sys_ - 0.2 + 2.9 * (st['n'] - 1)]))
    yard.append(dict(item=f"แผ่นฐานถังบำบัด หนา {st['flotation']['slab']['t']:.2f}", box=[sxs - 1.0 - proj_, sys_ - 2.6 - proj_, sxs + 1.0 + proj_, sys_ - 0.2 + 2.9 * (st['n'] - 1) + proj_]))
    yard.append(dict(item='บ่อสูบรวม 0.60 x 0.60 (ผนัง 0.15)', box=[sxs + 1.5 - 0.45, icy - 0.45, sxs + 1.5 + 0.45, icy + 0.45]))
    yard.append(dict(item='ฐาน blower 0.60 x 0.60 (นอกเขตขุด)', box=[st['blower']['at'][0] - 0.30, st['blower']['at'][1] - 0.30, st['blower']['at'][0] + 0.30, st['blower']['at'][1] + 0.30]))
    yard.append(dict(item='ขอบเขตขุดถังบำบัด (ฐาน + 0.60)', box=list(st['exc'])))
    yard.append(dict(item=f"ท่ออากาศ VTR Ø {vent['nom']} ยึดผนัง B", box=[vx - 0.06, vy - 0.06, vx + 0.06, vy + 0.06], centre=f"x {vx:.2f} y {vy:.2f}"))
    yard.append(dict(item='แนวรั้วหลัง', box=[FENCE_X, 66.60, FENCE_X, 118.40], centre=f'x {FENCE_X:.2f}'))
    for d_ in yard:
        d_['box'] = [round(v_, 2) for v_ in d_['box']]
        d_.setdefault('centre', f"x {(d_['box'][0] + d_['box'][2]) / 2:.2f} y {(d_['box'][1] + d_['box'][3]) / 2:.2f}")
    # no overlaps: pads vs drain / excavation / tanks / pump room; blower and tank bases outside the excavation
    ud_b = sbox(*yard[0]['box']); exb = sbox(*st['exc'])
    for d_ in yard:
        for pb in d_.get('parts', []):
            g_ = sbox(*pb); assert g_.distance(ud_b) >= 0.10 - 1e-6 and g_.distance(exb) >= 0.15 - 1e-6, (d_['item'], pb)
            assert all(g_.distance(SP(*t_['circle']).buffer(1.30)) >= 0.30 for t_ in yard if 'circle' in t_), (d_['item'], pb)
    yard_clear = dict(pad_drain=round(min(sbox(*pb).distance(ud_b) for d_ in yard for pb in d_.get('parts', [])), 2),
                      pad_exc=round(min(sbox(*pb).distance(exb) for d_ in yard for pb in d_.get('parts', [])), 2),
                      blower_exc=round(sbox(*yard[-4]['box']).distance(exb), 2))
    out = dict(front_dp_sleeves=[dict(y=f_['y'], x=f_['x'], dp_nom=f_['dp_nom'], sleeve_nom=f_['sleeve_nom'], stair_gap=f_['stair_gap']) for f_ in storm['front']['dp_sleeves']], rain_i=i, units=units, yard=yard, yard_clear=yard_clear, ceiling=CC, area=round(area, 1), fixture_count=cnt, fixture_check=fixture_check, demand_m3d=Qd, tank=tank, wsfu=W, peak=round(q, 2),
               pump=pump, supply=supply, branches=branches, dfu=dict(soil=dfu_soil, waste=dfu_waste, building_drain_nom=100 if dfu_soil <= 216 else 150),
               soil=soil, waste=waste, gb_check=gb_check, septic=septic, rain=rain, storm=storm, vent=vent_txt, vent_stack=vent,
               water_heater='ไม่มี (ประหยัด, ไม่ใช่ข้อบังคับ)')
    os.makedirs(os.path.join(proj.CD, 'calc'), exist_ok=True)
    json.dump(out, open(os.path.join(proj.CD, 'calc', 'SN_calc.json'), 'w'), ensure_ascii=False, indent=1)
    md(out); P['SN'] = out
    return out

def md(o):
    L = ['# รายการคำนวณสุขาภิบาล Active Space Hat Yai eco lean', '', 'อ้างอิง: กฎกระทรวงฉบับที่ 39 (2537) แก้ไข 2563 ตารางที่ 2 (17) สถานกีฬาในร่ม, IPC 2021 (WSFU/DFU), วสท. ระบบสุขาภิบาล', '',
         f"พื้นที่อาคารรวม {o['area']} ตร.ม. → {o['units']} หน่วย (ต่อ 200 ตร.ม.)", '', '| รายการ | ต้องมี | มี | ผล |', '|---|---|---|---|']
    for f in o['fixture_check']: L.append(f"| {f['item']} | {f['req']} | {f['have']} | {'ผ่าน' if f['ok'] else 'ไม่ผ่าน'} |")
    p = o['pump']; t = o['tank']; s = o['septic']
    L += ['', f"น้ำใช้ {o['demand_m3d']} ลบ.ม./วัน ถังเก็บ {t['n']} x {t['each_m3']:.0f} ลบ.ม.; WSFU {o['wsfu']} → {o['peak']} ล./วินาที; ปั๊ม {p['q_lpm']} ล./นาที @ {p['H']} ม. มอเตอร์ {p['motor']} kW",
          f"ส้วม DFU {o['dfu']['soil']}, ท่อน้ำทิ้ง DFU {o['dfu']['waste']}; ท่อส้วม 100 มม. ลาด 1:10 ตามกฎกระทรวง", '', '| แนวท่อส้วม | ยาว (ม.) | ท้องท่อต้น | ท้องท่อที่ถัง | ลึกจากลาน |', '|---|---|---|---|---|']
    for r in o['soil']: L.append(f"| {r['run']} | {r['L']} | {r['inv_start']:+.2f} | {r['inv_tank']:+.2f} | {r['depth_below_site']} |")
    fl = s['flotation']; bw = s['blower']; v = o['vent_stack']
    L += ['', f"ถังบำบัด {s['type']} {s['n']} x {s['each']:.0f} ลบ.ม. (ต้องการ ≥ {s['V_req']} ลบ.ม., น้ำเสีย {s['Q']} ลบ.ม./วัน) {s['effluent']}", '',
          f"น้ำทิ้ง: {s['outlet']}", '',
          f"เติมอากาศ: {bw['q_tank']} ล./นาที/ถัง x {s['n']} = {bw['q_total']} ล./นาที แรงดัน {bw['head_m']} ม. ประสิทธิภาพ {bw['eta']} → {bw['kw_calc']} kW → มอเตอร์ {bw['kw']} kW / {bw['alarm']}", '',
          f"กันลอย ({fl['basis']}): U {fl['U_kN']} kN / แผ่นฐาน {fl['slab']['L']} x {fl['slab']['W']} x {fl['slab']['t']} ม. ยื่น {fl['slab']['proj']} ม. {fl['W_slab']} + ดินบนส่วนยื่น {fl['W_soil_proj']} + ดินบนถัง {fl['W_soil_top']} kN → FS {fl['FS']} / สายรัด {fl['straps']} เส้น/ถัง SWL ≥ {fl['strap_swl_kN']} kN / บ่อสูบรวม FS {fl['sump']['FS']}", '',
          f"ท่ออากาศ: Ø {v['nom']} ที่ {v['at']} ปลาย {v['top']:+.2f} (parapet {v['parapet']:+.2f}) ห่างคอยล์ร้อน {v['d_ac']} ม.", '',
          f"ฝนออกแบบ {o.get('rain_i', '')} มม./ชม. ช่องรับน้ำ Ø 100 รับ {o['rain'][0]['cap_out']} ล./วินาที", '',
          '| หลังคา | พื้นที่ | Q (ล./วินาที) | ท่อลง 100 มม. | q สูงสุดต่อท่อ | UR |', '|---|---|---|---|---|---|']
    for r in o['rain']: L.append(f"| {r['face']} | {r['A']} | {r['Q']} | {r['dp']} | {r['q_dp']} | {r['ur']} |")
    c = o['storm']['court']
    L += ['', f"คอร์ตทางเข้า: หลังคาลาดเข้าคอร์ต {c['A_roof']} ตร.ม. Q {c['Q_roof']} ล./วินาที รางขอบคอร์ต UR {c['ur_gutter']} ท่อลง Ø 100 UR {c['ur_dp']} / พื้นคอร์ต {c['A_floor']} ตร.ม. Q {c['Q_floor']} → บ่อพัก CP-C ใน {c['pit_size']:.2f} / นอก {c['pit_out']:.2f} ม. ท่อออก {c['pit_il']:+.2f} / DP-C ลงบ่อ CP-C รวม {c['Q']} ล./วินาที ท่อ Ø 100 1:100 UR {c['lat']['ur']}", f"ท่อแยก CP-C (R12-A3): ออกด้านตะวันตกบ่อ " + ' → '.join(f'({a:.2f}, {b:.2f})' for a, b in c['lat']['route']) + f" ยาว {c['lat']['L']} ม. ห่างหลุมต้นไม้ (วงกลม r {c['lat']['tp_r']:.2f} ศก. {tuple(c['lat']['tp_c'])}) {c['lat']['tp_clr']:.2f} ม. ≥ {c['lat']['tp_min']:.2f} / บ่อห่างหลุม {c['lat']['pit_clr']:.2f} ฐาน {c['lat']['pad']} {c['lat']['pad_clr']:.2f} ม. / DP-C {tuple(c['dp'])} → ผนังใต้ CP-C ยาว {c['dp_branch']['L']} ม. / หลุมต้นไม้ Ø {c['tree']['d']:.2f} ศก. {tuple(c['tree']['c'])} TB-C y {c['tree']['tb']['y']}",
          'ตรวจชนคานคอดิน (ระยะในผัง ม.): ' + ' / '.join(f'{k} {v:.2f}' for k, v in o['storm']['front']['gb_clash'].items())]
    L += ['', f"ท่อระบายน้ำฝนรอบอาคาร {o['storm']['pipe']} UR {o['storm']['ur']} / ท่อรวมหน้า Ø 200 UR {o['storm']['front']['ur']}", '']
    open(os.path.join(proj.CD, 'calc', 'SN_calc.md'), 'w').write('\n'.join(L))

if __name__ == '__main__':
    o = run()
    print(o['fixture_check']); print(o['tank'], o['wsfu'], o['peak']); print(o['pump']); print(o['branches']); print(o['soil']); print(o['septic']); print(o['rain']); print(o['storm'])
