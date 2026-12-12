"""Electrical design for the CD set: lumen-method layouts, emergency/exit/extinguisher positions, outlets, AC tenant points,
circuits, DB schedules, cable + breaker sizing, voltage drop, PEA service, sub-meters L/G/E, grounding. Writes calc/E_calc.json + .md."""
import sys; sys.dont_write_bytecode = True
import os, json, math
import numpy as np
from shapely.geometry import Polygon, Point, LineString, box as sbox
from shapely.ops import unary_union
import proj

V3, V1 = 400.0, 230.0
# copper THW (60227 IEC 01) in conduit, 40 C (วสท. 2564 group 2, method B): mm2 -> A
# AMP1: 2 loaded conductors (1 phase); AMP3: 3 loaded conductors (3 phase feeders / AC), conservative values
AMP3 = [(2.5, 18), (4, 24), (6, 31), (10, 42), (16, 57), (25, 72), (35, 90), (50, 108), (70, 138), (95, 167), (120, 188), (150, 216), (185, 245), (240, 290)]
AMP1 = [(2.5, 21), (4, 28), (6, 36), (10, 50), (16, 66), (25, 84), (35, 104), (50, 125), (70, 160), (95, 194), (120, 225), (150, 260), (185, 297), (240, 350)]
R70 = {2.5: 8.87, 4: 5.52, 6: 3.69, 10: 2.19, 16: 1.38, 25: 0.870, 35: 0.627, 50: 0.463, 70: 0.321, 95: 0.232, 120: 0.184, 150: 0.150, 185: 0.121, 240: 0.0929}
XL = 0.08
BRK = [10, 16, 20, 25, 32, 40, 50, 63, 80, 100, 125, 160, 200, 225, 250, 300, 350, 400, 500, 630]
GND = [(35, 10), (50, 16), (95, 25), (185, 35), (300, 50), (500, 70)]       # main conductor <= mm2 -> ground mm2 (วสท. ตาราง 4-1)
UF = {'HB': 0.55, 'PD': 0.60, 'DL': 0.55, 'DLX': 0.60, 'SF': 0.30}     # SF: 13.6 x 2.75 m strip at +5.86 open on one side (RI about 0.4) -> UF 0.30
MF = 0.80
WP_H = 0.75          # R24-A1: working plane above the floor (room index)
UF_DL_RI = [(0.6, 0.36), (0.8, 0.40), (1.0, 0.44), (1.25, 0.47), (1.5, 0.50), (2.0, 0.55), (2.5, 0.58), (3.0, 0.60)]   # DL (surface, wide beam) UF vs room index,
#   ceiling 0.7 / wall 0.5 / floor 0.2 [ASSUMED generic table]; 0.55 at RI 2.0 = the UF['DL'] basis (ceilings at +3.60). Used only where a DL room's ceiling is above +3.60 (R03)
ROOM_FIX = {'R01': 'HB', 'R12': 'HB', 'R31': 'HB', 'R21': 'PD'}
LUX_KEY = {'R01': 'climb', 'R02': 'store', 'R03': 'lobby', 'R04': 'corridor', 'R05': 'store', 'R06': 'store', 'R07': 'toilet', 'R08': 'office',
           'R09': 'toilet', 'R10': 'toilet', 'R11': 'toilet', 'R12': 'edge', 'R13': 'store', 'R21': 'cowork', 'R31': 'deck'}
LEVEL_Z = {'ffl': 1.0, 'mezz': 4.2, 'deck': 6.3}
FALL_ZONE = 2.0      # bouldering impact zone in front of CW2 (m) [ASSUMED EN 12572-2; tenant wall maker to confirm]
CW_CLEAR = 3.0       # no luminaire within 3.0 m (plan) of a climbing face a climber can reach it from: fitting z between wall base - 0.5 and wall top + CW_REACH
CW_REACH = 3.0       # climber body + rope swing above the top hold (m) [ASSUMED]
# mounting heights (absolute z, m) [ASSUMED rules, checked against the steel in structure/out_eco/layout.json]
HB_HI = 12.50        # high bay under the high roof (rafter underside about +14.6)
HB_LO = 6.50         # high bay under the low roof (rafter BH550 underside at the eave about +6.5)
PD_ABOVE = 2.40      # pendant underside above the floor it serves
EM_ABOVE = 2.50      # emergency luminaire on wall, above the floor it serves
EX_DIR = 2.40        # directional sign above the floor
RP_ABOVE = 2.00      # counter pendants above the floor
FL_Z = 4.50          # CW1 floodlight on the grid-1 gable girts (below the deck level, outside the deck)
HVLS = dict(r=2.75, z=9.50, clear=1.0)   # HVLS 5.5 m: blade plane +9.50 [ASSUMED tenant fan]; no high bay within r + 1.0 m (strobe / blade strike)

# conduit fill (วสท. / NEC ch.9 table 1: 1 cable 53 %, 2 cables 31 %, 3+ 40 %); internal diameters mm (NEC ch.9 table 4) and cable ODs mm
# [ASSUMED typical Thai catalogue values: THW 60227 IEC 01, NYY 0.6/1 kV; confirm with the supplied brand]
IMC_ID = {'1/2': 16.8, '3/4': 21.9, '1': 28.1, '1 1/4': 36.8, '1 1/2': 42.7, '2': 54.6, '2 1/2': 64.9, '3': 80.7, '4': 105.1}
EMT_ID = {'1/2': 15.8, '3/4': 20.9, '1': 26.6, '1 1/4': 35.1, '1 1/2': 40.9, '2': 52.5, '2 1/2': 69.4, '3': 85.2, '4': 108.2}
OD_THW = {1.0: 2.9, 1.5: 3.3, 2.5: 3.9, 4: 4.4, 6: 5.0, 10: 6.4, 16: 7.6, 25: 9.5, 35: 10.8, 50: 12.6, 70: 14.5, 95: 16.8}
OD_NYY4 = {4: 14.5, 6: 16.0, 10: 18.5, 16: 21.5, 25: 26.0, 35: 28.5, 50: 32.5, 70: 37.5, 95: 43.0, 120: 47.5, 150: 52.5, 185: 58.0, 240: 65.0}
OD_NYY2 = {2.5: 11.0, 4: 12.5, 6: 13.5, 10: 15.5}
OD_NYY1 = {35: 13.5, 50: 15.0, 70: 17.0, 95: 19.0, 120: 21.0, 150: 23.0, 185: 25.5, 240: 28.5}   # single core (service: 4 x 1C per set)
OD_SIG = 6.5                    # 2C x 1.0 mm2 control cable
TRADE = ['1/2', '3/4', '1', '1 1/4', '1 1/2', '2', '2 1/2', '3', '4']

def fill_pct(ods, trade, kind='EMT'):
    idm = (IMC_ID if kind == 'IMC' else EMT_ID)[trade]
    return round(100 * sum(d * d for d in ods) / (idm * idm), 1), (53 if len(ods) == 1 else 31 if len(ods) == 2 else 40)

def conduit_for(ods, kind='EMT', min_trade='1/2'):
    for t in TRADE[TRADE.index(min_trade):]:
        f, lim = fill_pct(ods, t, kind)
        if f <= lim: return t, f, lim
    raise AssertionError(('no conduit', ods))

def roof_under(P, x, y, top=False):
    """Underside z of the lowest main rafter of the roof zone at plan x (rafters given A -> ridge, B side mirrored; conservative min)."""
    zs = []; hi = y < P['levels']['zone_split_y'] - 4.5
    for m in P['layout']['members']:
        g = m.get('grp', '')
        if not (g.startswith('MF_') and g.endswith('RAF')): continue
        if (m['p0'][2] > 11.0) != hi: continue
        (x0, _, z0), (x1, _, z1) = m['p0'], m['p1']
        if abs(x1 - x0) < 1e-6: continue
        h = P['layout']['sections'][m['sec']]['h'] / 1000.0
        xm = x if x <= x1 else 2 * x1 - x
        if not (min(x0, x1) - 0.6 <= xm <= max(x0, x1) + 0.6): continue
        zs.append(z0 + (z1 - z0) * (xm - x0) / (x1 - x0) + (h / 2 if top else -h / 2))
    return round(min(zs), 2)

def grid_points(poly, n, margin=0.6):
    pg = Polygon(poly); x0, y0, x1, y1 = pg.bounds
    inner = pg.buffer(-margin) if pg.buffer(-margin).area > 0.2 else pg
    A = pg.area; s = math.sqrt(A / n)
    for k in range(60):
        nx = max(1, round((x1 - x0) / s)); ny = max(1, round((y1 - y0) / s))
        xs = [x0 + (i + 0.5) * (x1 - x0) / nx for i in range(nx)]; ys = [y0 + (j + 0.5) * (y1 - y0) / ny for j in range(ny)]
        pts = [(round(x, 2), round(y, 2)) for x in xs for y in ys if inner.contains(Point(x, y))]
        if len(pts) >= n: return pts
        s *= 0.93
    return pts

SHR_DL = 1.5         # R25-E1: max spacing / mounting height above the working plane for DL (wide beam) [ASSUMED generic catalogue value]
DL_TARGET = 0.8      # R25-E1: layout target in open rooms > 20 m2 (20 % margin under the SHR limit, even field); small rooms to the limit 1.0 (= the assert)

def dl_cover(poly, pts, holes, hm, step=0.10, edge=0.25):
    """R25-E1: coverage of a DL room: every interior point (room - edge strip - stair openings) must lie within SHR_DL * Hm / sqrt 2 of a fitting
    (Hm = fitting height above the working plane, per fitting: R03 +4.20 / +4.00 / +3.60 zones). Returns the worst point, its distance and ratio (<= 1.0 ok)."""
    pg = Polygon(poly).difference(unary_union([Point(*c).buffer(rr, 32) for c, rr in holes] or [Polygon()])); inn = pg.buffer(-edge)
    if inn.is_empty: inn = pg
    lim = [(p, SHR_DL * hm(p) / math.sqrt(2)) for p in pts]; x0, y0, x1, y1 = inn.bounds; worst = (0.0, None, 0.0, 0.0)
    for x in np.arange(x0, x1 + 1e-9, step):
        for y in np.arange(y0, y1 + 1e-9, step):
            if not inn.contains(Point(x, y)): continue
            k_ = min(lim, key=lambda pl: math.hypot(x - pl[0][0], y - pl[0][1]) / pl[1]); d_ = math.hypot(x - k_[0][0], y - k_[0][1])
            if d_ / k_[1] > worst[0]: worst = (d_ / k_[1], (round(float(x), 2), round(float(y), 2)), d_, k_[1])
    return dict(ratio=round(worst[0], 3), worst=worst[1], d=round(worst[2], 2), lim=round(worst[3], 2), shr=SHR_DL)

def cable_for(I, L, phase, vd_lim, min_mm=2.5):
    for mm, a in (AMP3 if phase == 3 else AMP1):
        if mm < min_mm or a < I: continue
        vd = (math.sqrt(3) if phase == 3 else 2) * I * L / 1000 * (R70[mm] * 0.9 + XL * 0.436) / (V3 if phase == 3 else V1) * 100
        if vd <= vd_lim: return mm, a, round(vd, 2)
    return 240, (AMP3 if phase == 3 else AMP1)[-1][1], None

def brk_for(I, cap):
    for b in BRK:
        if b >= I * 1.0 and b <= cap: return b
    return None

def perim_points(poly, n, skip_x=None, off=0.15, avoid=(), solid=None, tol=0.10, keep_out=None, adv=0.05):
    """n points spread evenly along the room perimeter, skipping the glass line (skip_x) and any avoid box [x0, y0, x1, y1]
    (climbing walls, DB fronts). R27-E1: with `solid` (union of the solid wall / envelope face lines) only the parts of the room edges within `tol`
    of a solid face are used (G1 / G2 glass and open room boundaries drop out); `keep_out` (stair footprints + 0.3, door leaves) is removed too.
    R27-E2: a point whose inward offset is not inside the room (corner) is not flipped outside: it advances along the edge in `adv` steps."""
    pg = Polygon(poly); ring = list(pg.exterior.coords); inner = pg.buffer(-0.02)
    segs = []; AV = unary_union([sbox(*b) for b in avoid] + ([keep_out] if keep_out is not None else [])) if (avoid or keep_out is not None) else None
    SB = solid.buffer(tol) if solid is not None else None
    if SB is not None:          # R27-E1: not at the jamb of an opening / glass: 0.30 m clear of every non-solid part of the room edge
        opn = LineString(ring).difference(SB)
        if not opn.is_empty: AV = opn.buffer(0.30) if AV is None else unary_union([AV, opn.buffer(0.30)])
    for a, b in zip(ring[:-1], ring[1:]):
        if skip_x is not None and abs(a[0] - skip_x) < 0.05 and abs(b[0] - skip_x) < 0.05: continue
        ls = LineString([a, b])
        if SB is not None: ls = ls.intersection(SB)
        if AV is not None and not ls.is_empty: ls = ls.difference(AV)
        ev = np.array(b) - np.array(a); parts = []
        for g in (getattr(ls, 'geoms', None) or [ls]):
            if g.is_empty or g.geom_type != 'LineString' or g.length < 0.3: continue
            c = list(g.coords)
            if np.dot(np.array(c[-1]) - np.array(c[0]), ev) < 0: c = c[::-1]     # keep the ring direction
            parts.append((np.array(c[0]), np.array(c[-1])))
        segs += sorted(parts, key=lambda pq: float(np.dot(pq[0] - np.array(a), ev)))
    Ltot = sum(np.linalg.norm(b - a) for a, b in segs); step = Ltot / n; out = []; acc = step / 2
    for a, b in segs:
        Ls = np.linalg.norm(b - a); u = (b - a) / Ls; nrm = np.array([-u[1], u[0]])
        while acc <= Ls + 1e-9:
            p = a + u * min(acc, Ls); q = next((c for c in (p + nrm * off, p - nrm * off) if inner.contains(Point(*c))), None)
            if q is None: acc += adv; continue          # R27-E2: corner -> slide along the edge, never keep an outside offset
            out.append((round(float(q[0]), 2), round(float(q[1]), 2))); acc += step
        acc -= Ls
    return out[:n]

EM_TOP_GAP = 0.05   # R12-E03: wall EM in a room with a ceiling: top of the unit <= ceiling - 0.05; level in tables = unit underside
EM_BODY = 0.10      # wall EM: low-profile body height <= 0.10 m (underside = top - 0.10)
EX_TOP_GAP = 0.05   # R12-E04: wall exit sign in a room with a ceiling: top <= ceiling - 0.05 (ceiling-flush signs: top = ceiling)
EX_H = {'wall': 0.20, 'ceiling': 0.15}    # sign body height: wall / over-door / post / pendant 0.20, ceiling-flush double-sided 0.15
EX_ABOVE_HEAD = 0.05  # over-door sign underside above the door head
HEAD_EM = 2.00      # EM / EX underside >= 2.00 above the floor it serves
MOUNT_TOL = 0.30    # wall / post units: within 0.30 m (plan) of a real mounting face
G1_H = 2.60         # front glass G1 height above FFL (door frames D01 / D02 run full glass height)
# emergency luminaire data [ASSUMED, to be confirmed by the supplier: photometric file per unit]: emergency-mode lumens after 2 h (end of duration), body height,
# charger W; distribution I(g) constant to g1, linear to 0 at g2 (deg from nadir), rotationally symmetric; wall units emit all flux into the front half space
EMF = {'EM': dict(lm=400, body=EM_BODY, W=6, g=(60, 90), name='ไฟฉุกเฉินติดผนัง LED 2 x 3W (low-profile สูง ≤ 0.10 ม.)'),
       'EMH': dict(lm=3000, body=0.30, W=12, g=(45, 70), name='ไฟฉุกเฉินแขวนสูง LED 25W 3,000 lm (โหมดฉุกเฉิน) แบตเตอรี่ LiFePO4 2 ชม. IP65 แขวนแปข้าง high bay'),
       'EMP': dict(lm=1000, body=0.15, W=8, g=(60, 90), name='ไฟฉุกเฉินแขวนก้าน LED 10W 1,000 lm (โหมดฉุกเฉิน) แบตเตอรี่ 2 ชม.')}
EMF['EMB'] = dict(lm=400, body=0.20, W=3, g=(60, 90), name='โคมกันน้ำ IP65 bulkhead LED 20W ติดเสา แบบ maintained + แบตเตอรี่ 2 ชม. (โหมดฉุกเฉิน 400 lm)')     # R16-E1 exit discharge
EMF['DLE'] = dict(lm=400, body=0.0, W=3, g=(40, 70), name='ชุดแบตเตอรี่ฉุกเฉิน 2 ชม. ในดาวน์ไลท์ DLX (โหมดฉุกเฉิน 400 lm)')                                  # R16-E1 walkway S2
EM_MF = 0.80        # maintenance factor on the emergency lumens
# R16-E1: exit discharge outside D01 / D02 (walkway S2 -> ST1 / ST2 / RP1 -> yard +0.20). IP65 bulkheads (maintained: normal lamp on L-sw of L1 through
# the photocell + time switch, battery charged from L-perm of L1) on the line-A building columns beside each stair / along the ramp, and battery packs in
# the walkway DLX over the route [ASSUMED photometry, supplier to confirm]. Normal lumens / distribution for the tread / ramp point calculation:
BH = dict(lm=2200, W=20, g=(60, 90), body=0.20, depth=0.10, w=0.30, z0=3.10, name='โคมกันน้ำ IP65 bulkhead LED 20W 2,200 lm ติดเสา')
EXT_UO = 0.20       # tread / ramp uniformity Emin / Eavg [ASSUMED EN 12464-2 walkway / stairs class]
EM_W = 0.35         # wall EM body length along the wall (board-riser check)
PCS = dict(z=3.30, d_min=2.5, cable='THW 2 x 1.5 ตร.มม.', conduit='EMT ½"')     # R16-E2 photocell sensor head (L1), north face of a line-A column
DBACG_Y = 80.60     # R16-E4: DB-ACG centre on wall B (was 80.00): body >= CW_CLEAR from the CW1 face (y 69.30-77.30), clear of column C006 (B/3 flange y 81.45)
R05_EM = (7.10, 88.57)   # R16-E5: R05 EM on the south wall W1-18 (face y 88.50) between the feeder lanes x 6.45-6.75 and the outdoor lanes x 8.00-8.20, off the CP-L / DB-L risers
EM_FRONT_R01_GABLE, EM_FRONT_R12_GABLE = (-1.60, 68.25), (-1.75, 116.95)    # R13-E03: glass-corner units on the gable inner faces
ROUTE_LUX = dict(avg=10.0, min=1.0, ratio=40.0, step=0.5)    # MR 39 / วสท. 2004 avg >= 10 lux on the escape route floor, any point >= 1 lux, Emax/Emin <= 40 (EN 1838)

RIB_T = dict(beam_h=0.150, beam_b=0.075, skin=0.012, frame=0.025)   # R14: same basis as A-602 (sheets_a.glass_heads / rib_xz)
GL_FACE = -2.02
D02_FRAME = 'วงกบ ≥ 2 มม. เสริมรับ FE/EM/EX + รางโลหะติดผิว (ไม่ร้อยท่อในโพรงวงกบ)'
# R16-E3: EMT 1/2" (OD 17.9, min bend radius about 100 mm) cannot turn 90 deg from the jamb face into a 25 x 25 head hollow. Transition: the EMT drop on the
# north-jamb inner face ends in a 1/2" EMT 'T' conduit body (gasketed cover, cover facing the room) at the head level: bottom outlet -> short EMT nipple into
# the EM top, side outlet -> galvanised steel surface raceway on the inner face of the head member (no conduit in the frame hollow) to the side knock-out
# of the exit sign. [ASSUMED catalogue sizes, contractor to confirm with the supplied brand]
D02_T = dict(body_l=0.10, body_w=0.030, name='ข้อต่อ T (conduit body) EMT ½" ฝาปะเก็น')
D02_CH = dict(w=0.020, d=0.012, name='รางโลหะติดผิวชุบสังกะสี 20 x 12 มม. + ข้อต่อ EMT ½"', sign_w=0.45)

def D02_ROUTE_DESC(r, em, head):
    """R15-E3: one-line route text for E-401 / E-402 / A-701 DG2"""
    q = r['route3']; zr = [p_[2] for p_ in q[2:-1]]
    return (f"L ถาวร {r['src']['ckt'].split()[0]} จาก EM เสา RIB_P ({em['at'][0]:.2f}, {em['at'][1]:.2f}): {r['conduit']} {r['cable']} ออกข้าง EM ข้าง RIB_X ลอดใต้ท้องริบบิ้นใน +{q[0][2]:.2f} "
            f"→ ผิวด้านในอาคารของริบบิ้นใน RIB_E +{max(zr):.2f} ลาดลง +{min(zr):.2f} เหนือวงกบตั้งด้านเหนือ D02 y {q[-1][1]:.2f} (ท่อสูงกว่าหัววงกบ {head:+.2f} ≥ {r['z_over_head']:.2f} ม. ภายในแนวกระจก) "
            f"แคลมป์บนโครงคร่าวผิวริบบิ้น @ ≤ 1.0 ม. ไม่เจาะ/เชื่อม RHS → ลงผิวในวงกบตั้งด้านเหนือถึง{r['t_body']['name']} {r['t_body']['z'][0]:+.2f}..{r['t_body']['z'][1]:+.2f}: "
            f"ทางล่าง → ท่อสั้นเข้าด้านบน EM / ทางข้าง → {r['channel']['name']} ผิวในหัววงกบ {r['channel']['z'][0]:+.2f}..{r['channel']['z'][1]:+.2f} ยาว {r['L_frame']:.2f} ม. เข้า knockout ข้างป้ายทางออก "
            f"(ไม่ร้อยท่อในโพรงวงกบ: EMT ½\" ดัดฉากเข้าโพรง {r['frame_hollow']['min_clear_mm']} x {r['frame_hollow']['min_clear_mm']} มม. ไม่ได้) / ห้ามยึดบนกระจก G1 / ยาว {r['L']:.1f} ม.")

def frame_head(P, y):
    """R14-A: G1 / door-frame head at y = 3.60 nominal, or 20 mm under the ribbon soffit where the ribbon crosses the glass line (A-602 table basis)."""
    nom = LEVEL_Z['ffl'] + G1_H; hits = []
    for m in P['members']:
        if m.get('sys') != 'RIB' or not m['sec'].startswith('RHS') or abs(m['p0'][1] - m['p1'][1]) <= 0.2: continue
        a, b = m['p0'], m['p1']; y0, y1 = sorted((a[1], b[1]))
        if y0 - 1e-6 <= y <= y1 + 1e-6:
            f = (y - a[1]) / (b[1] - a[1]); hits.append((a[0] + f * (b[0] - a[0]), a[2] + f * (b[2] - a[2])))
    if not hits: return 3.21
    xs = sorted(hits); xo, xi, zi = xs[0][0], xs[-1][0], max(h[1] for h in hits)
    soff = zi - RIB_T['beam_h'] / 2 - RIB_T['frame'] - RIB_T['skin']
    cross = xo - RIB_T['beam_b'] / 2 - RIB_T['frame'] < GL_FACE + 0.10 and xi + RIB_T['beam_b'] / 2 + RIB_T['frame'] > GL_FACE
    return round(min(nom, soff - 0.02), 2) if cross else nom

def door_head(P, o):
    """lowest frame head across the door width (jambs + centre)"""
    return min(frame_head(P, o['at'][1] + d_ * o['w'] / 2) for d_ in (-1, 0, 1))

def _sec_dims(sec):
    import re
    m_ = re.match(r'[A-Z]+(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)', sec)
    if not m_: return 0.10, 0.10
    a, b = float(m_.group(1)) / 1000, float(m_.group(2)) / 1000
    return (a, a) if sec.startswith('CHS') else (a, b)

def mount_face(P, level, p, z):
    """Nearest real mounting face (plan distance, m) for a wall / post unit at plan p whose top is at z: GF partitions + front glass line (yaml walls), envelope
    inner faces (back wall x 16.81, gables), columns that reach z (layout.json, footprint = inscribed circle of the section), guard rails of the level."""
    fz = LEVEL_Z[level]; cands = []; q = Point(p)
    rooms = [r for r in P['rooms'] if r['level'] == level]
    xb = max(max(c[0] for c in r['poly']) for r in P['rooms'] if r['level'] == 'ffl')
    for r in rooms:                      # envelope inner faces: back wall + gables (room edges on the envelope)
        ring = r['poly'] + [r['poly'][0]]
        for a, b in zip(ring[:-1], ring[1:]):
            on_back = abs(a[0] - xb) < 0.01 and abs(b[0] - xb) < 0.01
            on_gable = level == 'ffl' and abs(a[1] - b[1]) < 0.01 and (abs(a[1] - 68.10) < 0.01 or abs(a[1] - 117.08) < 0.01)
            if on_back or on_gable: cands.append((LineString([a, b]).distance(q), f"ผนังเปลือก {r['id']}"))
    if level == 'ffl':
        # R13-E03: glass walls (G1 8 mm pane in a 4" frame, no mullion grid / G2 glass partition) are NOT a mounting face; in the G1 line only the
        # exit-door frames count: jambs (frame 0.10 deep, full glass height) and the door head transom (bracket, E-401 detail B) above the door head
        for w in P['walls']:
            if w['type'] in ('G1', 'G2'): continue
            cands.append((LineString([w['a'], w['b']]).distance(q), 'ผนัง ' + w['id']))
        for o in P['openings']:
            if o.get('wall', '').startswith('G1') and o['tag'] in ('D01', 'D02'):
                ya, yb = o['at'][1] - o['w'] / 2, o['at'][1] + o['w'] / 2; xg = o['at'][0]; gh = door_head(P, o)       # R14-A: real frame head (A-602), not +3.60
                if z <= gh + 1e-6:
                    for yj in (ya, yb): cands.append((sbox(xg - 0.05, yj - 0.05, xg + 0.05, yj + 0.05).distance(q), f"วงกบตั้งประตู {o['tag']} y {yj:.2f}"))
                if LEVEL_Z['ffl'] + o['h'] <= z <= gh + 1e-6:
                    cands.append((LineString([(xg, ya), (xg, yb)]).distance(q), f"หัววงกบประตู {o['tag']} ผิวใน (รายละเอียด B E-402)"))
    for m in P['layout']['members']:
        (x0, y0, z0), (x1, y1, z1) = m['p0'], m['p1']
        if abs(x0 - x1) < 0.05 and abs(y0 - y1) < 0.05 and min(z0, z1) <= max(fz, z - 0.30) and max(z0, z1) >= z:
            d_ = q.distance(Point(x0, y0).buffer(min(_sec_dims(m['sec'])) / 2)); cands.append((d_, f"เสา {m.get('grp', '')} ({x0:.2f}, {y0:.2f})"))
        if m.get('grp') == 'MISC_HR' and abs(z0 - z1) < 0.01 and fz <= z0 <= fz + 1.3:
            cands.append((LineString([(x0, y0), (x1, y1)]).distance(q), 'ราวกันตก'))
    return min(cands) if cands else (99.0, '-')

def escape_lux(P, EM, routes):
    """Point method (EN 1838 style) on the escape-route centre lines at floor level, 0.5 m steps: E = I(g) cos(g) / d^2 x MF summed over the emergency units
    with line of sight. Occluders: GF partitions to +3.66 (W1 / W2 / G2 to the mezz beam), grid-4 step wall +7.00..+16.40, room ceilings, mezz and deck slabs."""
    rooms = {r['id']: r for r in P['rooms']}
    walls = [(LineString([w['a'], w['b']]), LEVEL_Z['ffl'], 3.66) for w in P['walls'] if w['type'] != 'G1'] + [(LineString([(-5.0, 88.45), (17.0, 88.45)]), 7.0, 16.4)]
    slabs = [(Polygon(r['poly']).difference(unary_union([z_[0] for z_ in ceil_zones(P, r)] or [Polygon()])), room_ceil(r)) for r in P['rooms'] if room_ceil(r)] + \
            [(z_[0], z_[1]) for r in P['rooms'] if room_ceil(r) for z_ in ceil_zones(P, r)] + [(Polygon(rooms['R21']['poly']), 3.90), (Polygon(rooms['R31']['poly']), 6.00)]
    # R16-E1: outside, the planter / edge walls (site +0.20 .. kerb +1.00) and the raised S2 walkway / court / RP1 top landing (+1.00) block rays to the
    # lower treads / yard (no effect on the indoor routes: floor and units are at or above +1.00)
    zs_, zk_ = P['levels']['site']['z'], LEVEL_Z['ffl']
    for b_ in P['site'].get('planters', []): walls.append((LineString([(b_[0], b_[1]), (b_[2], b_[1]), (b_[2], b_[3]), (b_[0], b_[3]), (b_[0], b_[1])]), zs_, zk_))
    for b_ in [P['site']['walkway']['box'], P['site']['court']['box']] + [st['top_landing'] for st in P['stairs'] if 'top_landing' in st]:
        slabs.append((sbox(*b_), zk_))
    I0 = {}
    for k_, f in EMF.items():                # normalise: flux of the lower hemisphere = lm
        g1, g2 = map(math.radians, f['g']); gs = np.linspace(0, math.pi / 2, 2001); sh = np.where(gs <= g1, 1.0, np.clip((g2 - gs) / (g2 - g1), 0, 1))
        I0[k_] = f['lm'] / (2 * math.pi * np.trapezoid(sh * np.sin(gs), gs))
    def I(k_, g):
        g1, g2 = EMF[k_]['g']; gd = math.degrees(g)
        return I0[k_] * (1.0 if gd <= g1 else max(0.0, (g2 - gd) / (g2 - g1)))
    def seen(L, Q):
        for ls, zb, zt in walls:
            x_ = ls.intersection(LineString([L[:2], Q[:2]]))
            if x_.is_empty or x_.geom_type != 'Point': continue
            t = math.hypot(x_.x - L[0], x_.y - L[1]) / max(math.hypot(Q[0] - L[0], Q[1] - L[1]), 1e-9); zz = L[2] + t * (Q[2] - L[2])
            if zb < zz < zt and 0.02 < t < 0.98: return False
        for pg, zs in slabs:
            if (L[2] - zs) * (Q[2] - zs) >= 0: continue
            t = (L[2] - zs) / (L[2] - Q[2])
            if pg.contains(Point(L[0] + t * (Q[0] - L[0]), L[1] + t * (Q[1] - L[1]))): return False
        return True
    out = []
    for rt in routes:
        fz = LEVEL_Z[rt['level']]; ls = LineString(rt['pts']); n_ = max(2, int(ls.length / ROUTE_LUX['step']) + 1)
        pts = [ls.interpolate(i * ls.length / (n_ - 1)) for i in range(n_)]
        zf = rt.get('zf'); us_ = [u for u in EM if u.get('room') == rt['units']] if rt.get('units') else [u for u in EM if u.get('room') != 'EXT']     # indoor routes: indoor units only
        Es = []
        for q in pts:
            Q = (q.x, q.y, zf(q.x, q.y) if zf else fz); e_ = 0.0
            for u in us_:
                L = (u['at'][0], u['at'][1], u['z']); d = np.subtract(Q, L); dist = float(np.linalg.norm(d))
                if d[2] >= 0 or not seen(L, Q): continue
                if u.get('nrm') and d[0] * u['nrm'][0] + d[1] * u['nrm'][1] <= 0: continue        # R16-E1: oriented wall unit, nothing behind it
                g = math.acos(-d[2] / dist); e_ += I(u['kind'], g) * (2.0 if u['mount'] == 'wall' else 1.0) * math.cos(g) / dist ** 2 * EM_MF
            Es.append(e_)
        Es = np.array(Es)
        o_ = dict(id=rt['id'], name=rt['name'], level=rt['level'], pts=[list(p_) for p_ in rt['pts']], n=len(Es), L=round(ls.length, 1),
                  min=round(float(Es.min()), 1), avg=round(float(Es.mean()), 1), max=round(float(Es.max()), 1), ratio=round(float(Es.max() / max(Es.min(), 1e-6)), 1),
                  at_min=[round(pts[int(Es.argmin())].x, 2), round(pts[int(Es.argmin())].y, 2)])
        if rt.get('units'): o_.update(ext=True, units=rt['units'], z_range=[round(float(min(zf(p_.x, p_.y) for p_ in pts)), 2), round(float(max(zf(p_.x, p_.y) for p_ in pts)), 2)])
        out.append(o_)
    return out

def ext_geom(P):
    """R16-E1: exterior walking surfaces of the exit discharge. Stair tread levels from calc/S_calc.json stairs_front (treads x / z, bottom landing),
    else from project.yaml (risers over the box depth); RP1 levels from its runs / mid landing (linear along each run, the drop split by run length).
    Returns floor(x, y) -> walking level, the stair / ramp walk boxes and their tread / run tables (never hard-coded levels)."""
    zs, zf = P['levels']['site']['z'], LEVEL_Z['ffl']
    SF = {}
    sp_ = os.path.join(proj.CD, 'calc', 'S_calc.json')
    if os.path.exists(sp_):
        try: SF = {d_['id']: d_ for d_ in json.load(open(sp_)).get('stairs_front', []) if isinstance(d_, dict) and 'id' in d_}
        except Exception: SF = {}
    st = {}
    for s_ in P['stairs']:
        if 'risers' not in s_ or 'box' not in s_: continue
        b = s_['box']; n = int(s_['risers']); sf = SF.get(s_['id'], {})
        if sf.get('treads'):
            fl = [(min(t['x']), max(t['x']), t['z']) for t in sf['treads']]
            ld = sf.get('landing') or [b[0], min(f_[0] for f_ in fl), zs]; fl.append((ld[0], ld[1], ld[2]))
            src = 'S_calc stairs_front'
        else:
            t = (b[2] - b[0]) / n; rh = (zf - zs) / n
            fl = [(round(b[2] - k * t, 3), round(b[2] - (k - 1) * t, 3), round(zf - k * rh, 3)) for k in range(1, n)] + [(b[0], round(b[2] - (n - 1) * t, 3), zs)]
            src = 'project.yaml risers'
        wk = s_.get('walk') or [b[1], b[3]]
        st[s_['id']] = dict(box=b, walk=[float(wk[0]), float(wk[-1])], flats=sorted(fl), src=src, n=len(fl))
    rp = next((s_ for s_ in P['stairs'] if s_.get('id') == 'RP1'), None); ramp = None
    if rp:
        runs = rp['runs']; Ltot = sum(r_[1] - r_[0] for r_ in runs); dz = zf - zs; z_ = zf; tab = []
        for r_ in runs:
            z1 = z_ - dz * (r_[1] - r_[0]) / Ltot; tab.append((r_[0], r_[1], z_, z1)); z_ = z1
        ramp = dict(box=rp['box'], top=rp['top_landing'], runs=tab, mid=rp.get('mid_landing'))
    hi = [P['site']['walkway']['box'], P['site']['court']['box']] + ([ramp['top']] if ramp else [])
    def floor(x, y):
        for b_ in hi:
            if b_[0] - 1e-6 <= x <= b_[2] + 1e-6 and b_[1] - 1e-6 <= y <= b_[3] + 1e-6: return zf
        for d_ in st.values():
            b_ = d_['box']
            if b_[0] - 1e-6 <= x <= b_[2] + 1e-6 and b_[1] - 1e-6 <= y <= b_[3] + 1e-6:
                for x0, x1, z in d_['flats']:
                    if x0 - 1e-6 <= x <= x1 + 1e-6: return z
                return zf if x > b_[2] - 0.5 else zs
        if ramp and ramp['box'][0] - 1e-6 <= x <= ramp['box'][2] + 1e-6 and ramp['box'][1] - 1e-6 <= y <= ramp['box'][3] + 1e-6:
            if y <= ramp['runs'][0][0]: return zf
            for y0, y1, z0, z1 in ramp['runs']:
                if y0 <= y <= y1: return z0 + (z1 - z0) * (y - y0) / (y1 - y0)
            for (_, y1, _, z1), (y0, _, z0, _) in zip(ramp['runs'][:-1], ramp['runs'][1:]):
                if y1 <= y <= y0: return z1
            return zs
        return zs
    return dict(floor=floor, stairs=st, ramp=ramp, site=zs, ffl=zf)

def line_a_cols(P):
    """R16-E1: line-A frame columns (main frame, x about -4.7) that reach above the ribbon: id, centre, section depth along x / flange width along y."""
    out = []
    for m in P['layout']['members']:
        g = m.get('grp', '')
        if not (g.startswith('MF_') and g.endswith('COL')): continue
        (x0, y0, z0), (x1, y1, z1) = m['p0'], m['p1']
        if abs(x0 - x1) > 0.05 or x0 > -4.0 or min(z0, z1) > 0.5 or max(z0, z1) < 4.0: continue
        sec = P['layout']['sections'][m['sec']]; out.append(dict(id=m['id'], at=[round(x0, 3), round(y0, 3)], h=sec['h'] / 1000.0, b=sec['b'] / 1000.0, tw=(sec.get('tw') or 6) / 1000.0, sec=m['sec']))
    return sorted(out, key=lambda c: c['at'][1])

def pt_lux(units, Q, lm_key='lm', mf=MF):
    """R16-E1: horizontal illuminance at Q (x, y, z) from oriented wall units (I constant to g1, linear to 0 at g2, all flux in the front half space)."""
    e_ = 0.0
    for u in units:
        g1, g2 = map(math.radians, u['g']); gs = np.linspace(0, math.pi / 2, 721); sh = np.where(gs <= g1, 1.0, np.clip((g2 - gs) / (g2 - g1), 0, 1))
        I0 = u[lm_key] / (2 * math.pi * np.trapezoid(sh * np.sin(gs), gs))
        d = np.subtract(Q, (u['at'][0], u['at'][1], u['z'])); dist = float(np.linalg.norm(d))
        if d[2] >= 0 or d[0] * u['nrm'][0] + d[1] * u['nrm'][1] <= 0: continue
        g = math.acos(-d[2] / dist); gd = math.degrees(g)
        I_ = I0 * (1.0 if gd <= u['g'][0] else max(0.0, (u['g'][1] - gd) / (u['g'][1] - u['g'][0])))
        e_ += 2.0 * I_ * math.cos(g) / dist ** 2 * mf
    return e_

# escape routes (centre lines, floor level): to D01 / D02 from the climbing hall, deck, mezz, corridor and Edge
ROUTES = [dict(id='ท1', name='CW1 → ช่องหน้าผา → R03 → D01', level='ffl', pts=[(14.0, 70.5), (14.0, 79.0), (12.3, 83.6), (0.3, 85.8), (-0.8, 88.4), (-0.8, 94.6), (-1.9, 94.6)]),
          dict(id='ท2', name='ใต้ลาน / CW2 → แนวกระจกหน้า', level='ffl', pts=[(5.0, 73.6), (5.0, 76.4), (12.0, 76.4)]),
          dict(id='ท3', name='เชิงบันได SP1 → แนวกระจกหน้า → R03', level='ffl', pts=[(5.0, 76.4), (1.3, 77.6), (-1.0, 78.6), (-1.0, 88.4)]),
          dict(id='ท4', name='เชิงบันได SP2 → D01', level='ffl', pts=[(4.3, 96.9), (4.3, 93.6), (-0.8, 93.6), (-0.8, 94.6)]),
          dict(id='ท5', name='ทางเดิน R04 → R12 → D02', level='ffl', pts=[(9.6, 88.9), (9.6, 99.2), (0.2, 101.5), (0.2, 111.75), (-1.9, 111.75)]),
          dict(id='ท6', name='ท้าย Edge → D02', level='ffl', pts=[(15.8, 114.8), (8.0, 113.0), (0.2, 111.75)]),
          dict(id='ท7', name='ชั้นลอย R21 → หัวบันได SP2', level='mezz', pts=[(15.8, 89.3), (15.8, 96.5), (3.2, 96.5)]),
          dict(id='ท8', name='ชั้นลอย ปีกใต้ / ปีกเหนือ → แกนกลาง', level='mezz', pts=[(7.0, 89.3), (7.0, 96.5), (13.2, 96.5), (13.2, 101.2)]),
          dict(id='ท9', name='ลาน bouldering → หัวบันได SP1', level='deck', pts=[(11.6, 73.4), (1.2, 73.6), (0.2, 74.0)])]

def room_ceil(r):
    """Ceiling level of a room with a ceiling (A master): FFL (wet rooms F2 -0.02) + h; None when the room is open to the roof / deck."""
    h = r.get('h')
    if not isinstance(h, (int, float)) or r['level'] != 'ffl': return None
    return round(LEVEL_Z['ffl'] - (0.02 if r['fin'][0] == 'F2' else 0.0) + h, 2)

_CZ = {}
def ceil_zones(P, r):
    """R24-A1: local ceiling zones inside a room's main ceiling (A-104 note 7, same basis as sheets_a.ceil_zones):
    'under' = room ∩ mezz footprint at FFL + h_under (R03: SP2 tongue under R21, C1 +3.60 under BR_B);
    'rib'   = the ribbon C4 band where it runs inside the room (clad soffit = RIB_E axis - beam_h/2 - frame - skin) when it is below the main ceiling.
    Returns [(Polygon, z, tag)]."""
    if r['id'] in _CZ: return _CZ[r['id']]
    c = room_ceil(r); out = []
    if c is not None:
        pg = Polygon(r['poly'])
        if isinstance(r.get('h_under'), (int, float)):
            mz = unary_union([Polygon(m['poly']) for m in P['rooms'] if m['level'] == 'mezz']); u = pg.intersection(mz)
            if u.area > 0.5: out.append((u, round(LEVEL_Z['ffl'] + r['h_under'], 2), 'under'))
        segs = [(m['p0'], m['p1']) for m in P['members'] if m.get('sys') == 'RIB' and m['sec'].startswith('RHS') and abs(m['p0'][1] - m['p1'][1]) > 0.2]
        y0, y1 = pg.bounds[1], pg.bounds[3]; L_, R_, zs = [], [], []
        for y in np.linspace(y0, y1, 41):
            hits = []
            for a, b in segs:
                ya, yb = sorted((a[1], b[1]))
                if ya - 1e-6 <= y <= yb + 1e-6:
                    f = (y - a[1]) / (b[1] - a[1]); hits.append((a[0] + f * (b[0] - a[0]), a[2] + f * (b[2] - a[2])))
            if len(hits) < 2: continue
            hs = sorted(hits); e_ = RIB_T['beam_b'] / 2 + RIB_T['frame'] + RIB_T['skin']
            L_.append((hs[0][0] - e_, y)); R_.append((hs[-1][0] + e_, y)); zs.append(max(h[1] for h in hits) - RIB_T['beam_h'] / 2 - RIB_T['frame'] - RIB_T['skin'])
        if len(L_) > 2:
            rb = Polygon(L_ + R_[::-1]).buffer(0).intersection(pg)
            if out: rb = rb.difference(out[0][0])
            zr = round(min(zs), 2)
            if rb.area > 0.5 and zr < c - 0.05: out.append((rb, zr, 'rib'))
    _CZ[r['id']] = out
    return out

def ceil_at(P, r, p):
    """R24-A1: ceiling level over plan point p in room r (local zone, else the room ceiling); None when the room has no ceiling."""
    c = room_ceil(r)
    if c is None: return None
    for pg, z, _ in ceil_zones(P, r):
        if pg.buffer(1e-6).contains(Point(p)): return z
    return c

def room_at(P, p, level):
    for r in P['rooms']:
        if r['level'] == level and Polygon(r['poly']).contains(Point(*p)): return r
    for r in P['rooms']:
        if r['level'] == level and Polygon(r['poly']).buffer(0.3).contains(Point(*p)): return r
    return None

# R15-E1: board ways = real DIN module widths (1 module = 18 mm) [ASSUMED device convention, E-001 ข้อ 3a / E-101]:
#   MCB 1P 1 / MCB 3P 3 / RCBO Type A 1P+N 2 (36 mm, common Thai-market width) / Type B 3P+N = RCCB Type B 4P 40 A 30 mA (4) + MCB 3P C (3) = 7
#   per circuit (an integrated 3P+N Type B RCBO, 4-7 modules by maker, fits the same reserve) / board main switch 4P isolator 4 (main <= 63 A;
#   above 63 A the main is an MCCB on its own mounting plate, +0.20 m enclosure height, no DIN modules) / control MCB 1P 6 A (coils, time
#   switches, photocell) 1 / control gear: contactor 25 A AC-1 2 + auto-off-manual selector 1 per CT / PC circuit, time switch 2 per group,
#   photocell relay 1. Spare >= 25 % of the used modules, counted on the packed rails (a device never spans two rows).
MOD = dict(mcb1=1, mcb3=3, rcbo_a=2, rcbo_b=7, main_sw=4, ctrl_mcb=1, k=3, ts=2, pcr=1)
MOD_TXT = 'RCBO-B 3P+N = RCCB Type B 4P 40 A 30 mA + MCB 3P (7 โมดูล) / RCBO-A 1P+N 2 โมดูล / MCB 1P 1 3P 3 / main isolator 4P 4 (≤ 63 A; เกิน 63 A = MCCB บนแผ่นยึดแยก) / MCB ควบคุม 6 A 1 / คอนแทคเตอร์ + สวิตช์เลือก 3 / time switch 2 / photocell 1'
# DIN wall enclosures (modules, rows, modules per row), surface mounted; outside size W = per x 18 + 120 mm, H = rows x 150 + 150 mm (+200 MCCB plate),
# D 140 (160 with an MCCB plate) [ASSUMED typical catalogue sizes, confirm with the supplied brand]; top of every board +2.00 above its floor
ENCL = [(12, 1, 12), (18, 1, 18), (24, 1, 24), (36, 2, 18), (48, 2, 24), (72, 3, 24), (96, 4, 24)]
BOARD_TOP = 2.00
WS_DEPTH = 1.00      # clear working space in front of every board (วสท.), no other equipment body inside it; spaces of boards at right angles may share floor

def ckt_mod(c):
    if c.get('rcd'): return MOD['rcbo_b'] if (c.get('rcd_type') == 'B' or c['poles'] == 3) else MOD['rcbo_a']
    return MOD['mcb3'] if c['poles'] == 3 else MOD['mcb1']

def pack_rails(devs, rows, per):
    """devs [(label, width, kind)] -> rows [[(label, width, kind, start)]], packed in order, a device never split over two rows; None if they do not fit"""
    R = [[] for _ in range(rows)]; used = [0] * rows; r = 0
    for d in devs:
        while r < rows and used[r] + d[1] > per: r += 1
        if r >= rows: return None
        R[r].append([d[0], d[1], d[2], used[r]]); used[r] += d[1]
    return R

def choose_encl(devs, plate=False, max_mod=96):
    used = sum(d[1] for d in devs); need = max(4, math.ceil(used * 0.25))
    for mod, rows, per in ENCL:
        if mod > max_mod or mod < used + need: continue
        R = pack_rails(devs, rows, per)
        if R is None: continue
        return dict(modules=mod, rows=rows, per=per, used=used, spare=mod - used, spare_req=need, spare_pct=round(100.0 * (mod - used) / used, 0), rails=R,
                    W=round(per * 0.018 + 0.12, 3), H=round(rows * 0.15 + 0.15 + (0.20 if plate else 0.0), 2), D=0.16 if plate else 0.14, plate=plate)
    return None

def board_fit(P, B, others):
    """R15-E1: wall space check of one board B (encl + mount): body inside its room along the wall, clear of the wall ends / columns / doors / outlets /
    switches / FE on that wall, standoff in front of wall-plane rod braces, WS_DEPTH clear working space in front (no other body inside it)."""
    m = B['mount']; e = B['encl']; rm = Polygon(proj.room(P, m['room'])['poly']); ax = m['axis']; nrm = m['n']
    a0, a1 = m['c'] - e['W'] / 2, m['c'] + e['W'] / 2
    zb, zt = LEVEL_Z['ffl'] + BOARD_TOP - e['H'], LEVEL_Z['ffl'] + BOARD_TOP
    back = m['face']
    for mb in P['layout']['members']:                 # wall-plane rod braces crossing the board zone: stand the board off in front of them
        if not str(mb.get('grp', '')).startswith('ROD_WALL') or ax != 'y': continue
        (x0, y0, z0), (x1, y1, z1) = mb['p0'], mb['p1']
        if abs(x0 - m['face']) > 0.20 or y0 == y1: continue
        for yy in np.linspace(a0, a1, 12):
            t = (yy - y0) / (y1 - y0)
            if 0 <= t <= 1 and zb - 0.05 <= z0 + t * (z1 - z0) <= zt + 0.05:
                rr = _sec_dims(mb['sec'])[0] / 2 if not mb['sec'].startswith('RB') else float(mb['sec'][2:]) / 2000
                back = min(back, round(min(x0, x1) - rr - 0.015, 3) if nrm < 0 else back)
    front = round(back + nrm * e['D'], 3)
    def bx(u0, u1, v0, v1):                           # u along the wall, v along the normal
        return sbox(min(v0, v1), min(u0, u1), max(v0, v1), max(u0, u1)) if ax == 'y' else sbox(min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1))
    body = bx(a0, a1, back, front); ws = bx(a0, a1, front, front + nrm * WS_DEPTH)
    assert rm.buffer(0.005).contains(body), (B['id'], 'body outside room', body.bounds)
    assert rm.buffer(0.005).contains(ws), (B['id'], 'working space outside room', ws.bounds)
    for o in others:
        assert not body.intersects(o['body']) or body.intersection(o['body']).area < 1e-6, (B['id'], 'body overlaps', o['id'])
        assert ws.intersection(o['body']).area < 1e-6, (B['id'], 'working space blocked by', o['id'])
        assert o['ws'].intersection(body).area < 1e-6, (B['id'], 'body inside working space of', o['id'])
    # clearances along the wall: room ends on this face, columns, doors in the wall, outlets / switches / FE on the face
    seg = [p_[1] if ax == 'y' else p_[0] for p_ in rm.exterior.coords if abs((p_[0] if ax == 'y' else p_[1]) - m['face']) < 0.06]
    obs = [('ปลายผนัง', min(seg), min(seg)), ('ปลายผนัง', max(seg), max(seg))]
    for mb in P['layout']['members']:
        (x0, y0, z0), (x1, y1, z1) = mb['p0'], mb['p1']
        if abs(x0 - x1) < 0.05 and abs(y0 - y1) < 0.05 and min(z0, z1) < zt and max(z0, z1) > zb and str(mb.get('grp', '')).startswith(('MF_', 'WP_')):
            da, db_ = _sec_dims(mb['sec']); u_, v_ = (y0, x0) if ax == 'y' else (x0, y0)
            if abs(v_ - m['face']) < da / 2 + 0.25: obs.append((f"เสา {mb.get('id', '')}", u_ - db_ / 2, u_ + db_ / 2))
    for o in P['openings']:
        if o.get('wall') == m['wall']: c_ = o['at'][1] if ax == 'y' else o['at'][0]; obs.append((f"ประตู {o['tag']}", c_ - o['w'] / 2, c_ + o['w'] / 2))
    for nm_, pts_ in (('เต้ารับ', [o_['at'] for o_ in m.get('outlets', [])]), ('สวิตช์', m.get('switches', [])), ('ถังดับเพลิง', m.get('fe', []))):
        for p_ in pts_:
            u_, v_ = (p_[1], p_[0]) if ax == 'y' else (p_[0], p_[1])
            if abs(v_ - m['face']) < 0.30: obs.append((nm_, u_ - 0.10, u_ + 0.10))
    clr = []
    for nm_, u0, u1 in obs:
        d_ = max(u0 - a1, a0 - u1)
        assert d_ >= 0.05 - 1e-6 or nm_ == 'ปลายผนัง' and d_ >= 0.0, (B['id'], 'no wall space', nm_, round(d_, 3))
        clr.append((round(d_, 2), nm_))
    def pt(v_, u_): return (v_, u_) if ax == 'y' else (u_, v_)
    depth = min(LineString([pt(front + nrm * 0.001, u_), pt(front + nrm * 30, u_)]).intersection(rm.exterior).distance(Point(*pt(front, u_)))
                for u_ in (a0 + 0.01, m['c'], a1 - 0.01))
    assert depth >= WS_DEPTH - 1e-6, (B['id'], 'working depth', depth)
    # R16-E4: climbing-wall clearance (same rule as the luminaires / EM: no fitting within CW_CLEAR, plan, of a face it overlaps in height)
    cwd = {}
    for c in P['tenant']['climbing_walls']:
        if zt < c['z'][0] - 0.5 or zb > c['z'][1] + CW_REACH: continue
        d_ = LineString([c['a'], c['b']]).distance(body); cwd[c['id']] = round(d_, 2)
        assert d_ >= CW_CLEAR - 1e-6, (B['id'], 'board within the climbing-wall clearance', c['id'], round(d_, 2))
    # R16-E5: conduit riser zone above the board (board span + 0.05 each side, wall face .. 0.30 out, board top .. ceiling / +4.0): no wall EM / EX body in it
    rz = bx(a0 - 0.05, a1 + 0.05, m['face'], m['face'] + nrm * 0.30); riser_clr = 99.0
    for e in m.get('em', []):
        u_, v_ = (e['at'][1], e['at'][0]) if ax == 'y' else (e['at'][0], e['at'][1])
        eb = bx(u_ - EM_W / 2, u_ + EM_W / 2, v_ - 0.05, v_ + 0.05)
        if e['zt'] < zt: continue
        d_ = rz.distance(eb); riser_clr = min(riser_clr, d_)
        assert d_ > 1e-6, (B['id'], 'EM / EX body over the board conduit riser zone', e['at'])
    return dict(span=[round(a0, 3), round(a1, 3)], back=back, front=front, z=[round(zb, 2), round(zt, 2)], standoff=round(abs(m['face'] - back), 3),
                body=[round(v, 3) for v in body.bounds], ws=[round(v, 3) for v in ws.bounds], ws_depth=round(depth, 2), clr=min(clr), cw=cwd,
                riser=[round(v, 3) for v in rz.bounds], riser_clr=round(riser_clr, 2) if riser_clr < 99 else None, _body=body, _ws=ws)

OD_EMT = {'1/2': 17.9, '3/4': 23.4, '1': 29.5, '1 1/4': 38.4, '1 1/2': 44.2, '2': 55.8, '2 1/2': 73.0, '3': 88.9}
OD_IMC = {'1/2': 20.7, '3/4': 26.1, '1': 32.8, '1 1/4': 41.6, '1 1/2': 47.8, '2': 60.0, '2 1/2': 72.6, '3': 88.3}
TOILETS = ('R06', 'R07', 'R09', 'R10', 'R11')

HEAD = 2.10                 # R11-A17: min clear height under a conduit above any walkable floor along the route

def clash3d(P, SNc, routes, step=0.05, gap=0.01):
    """R11-E02 / E03: 3D check of the conduit routes (feeders, outdoor circuits, AP-1). Each route is sampled every 0.05 m and must keep >= 0.01
    clear of: every layout member (oriented box h x b about its axis; CM_ beams: axis = top of steel; MF haunch plates: solid web up to the rafter),
    the SN ceiling services (water / vent / duct tubes), the EF wall openings (0.30 x 0.30, x 16.75-17.15), the VTR (x 17.11 y 93.60 +3.40-8.70),
    the R07 duct exit, high-bay / pendant lights (0.6 x 0.6 x 0.4 box), and every other route (except within 0.40 of a shared end point at a board).
    No route may run below +4.00 inside a toilet room (R06 R07 R09-R11 ceiling voids are for the SN services).
    R11-A17 headroom rule: every horizontal run (vertical risers / drops on walls and at boards exempt, and the 0.40 at each end) over a walkable
    floor (room polygons, GF +1.00 / mezz +4.20 / deck +6.30: the highest floor below the point) keeps its underside >= HEAD (2.10) above it.
    Returns the summary dict."""
    L = P['layout']; S = L['sections']; boxes = []
    for m in L['members']:
        sec = S.get(m['sec']) or {}; g = m.get('grp', '') or ''
        h = (sec.get('h') or 30) / 1000; b = (sec.get('b') or 30) / 1000
        p0, p1 = np.array(m['p0'], float), np.array(m['p1'], float); u = p1 - p0; Lm = np.linalg.norm(u)
        if Lm < 1e-6: continue
        u /= Lm
        w = np.array(m.get('web', [1, 0, 0]), float)
        if abs(u[2]) < 0.9: w = np.array([0.0, 0.0, 1.0]) if not g == 'GIRT' else np.array([-u[1], u[0], 0.0])   # girts: web horizontal, across the wall
        w = w - u * (w @ u); n_ = np.linalg.norm(w)
        if n_ < 1e-6: w = np.array([0.0, 0.0, 1.0]) if abs(u[2]) < 0.9 else np.array([1.0, 0.0, 0.0]); w = w - u * (w @ u); n_ = np.linalg.norm(w)
        w /= n_; v = np.cross(u, w)
        c0 = p0.copy()
        if g.startswith('CM_') and abs(u[2]) < 0.9: c0 = c0 - w * h / 2
        if m['sec'].startswith('PL') and g.startswith('MF_'): h = 0.80; c0 = c0 + w * 0.40          # haunch: plate + web up to the rafter
        if m['sec'].startswith('PL') and not g.startswith('MF_'): h, b = 0.03, (sec.get('b') or 150) / 1000
        boxes.append((g, c0, u, Lm, w, h / 2, v, b / 2))
    O = np.array([bx[1] for bx in boxes]); U = np.array([bx[2] for bx in boxes]); LL = np.array([bx[3] for bx in boxes])
    W = np.array([bx[4] for bx in boxes]); HH = np.array([bx[5] for bx in boxes]); Vv = np.array([bx[6] for bx in boxes]); BB = np.array([bx[7] for bx in boxes])
    aabb = []                                   # other obstacles: (name, x0, y0, z0, x1, y1, z1)
    if SNc:
        for s_ in SNc['ceiling']['services']:
            r_ = (s_['z'][1] - s_['z'][0]) / 2
            for a_, b_ in zip(s_['route'][:-1], s_['route'][1:]):
                aabb.append((s_['id'], min(a_[0], b_[0]) - r_, min(a_[1], b_[1]) - r_, s_['z'][0], max(a_[0], b_[0]) + r_, max(a_[1], b_[1]) + r_, s_['z'][1]))
    for y_ in P.get('_ef_open', []):
        aabb.append(('EF opening', 16.75, y_ - 0.15, 2.80, 17.15, y_ + 0.15, 3.10))
    aabb.append(('VTR', 17.11 - 0.06, 93.60 - 0.06, 3.40, 17.11 + 0.06, 93.60 + 0.06, 8.70))
    aabb.append(('R07 duct exit', 16.40, 91.30 - 0.06, 3.40, 17.20, 91.30 + 0.06, 3.51))
    for l_ in P.get('_lights', []):
        if l_.get('z'): aabb.append((l_['type'], l_['at'][0] - 0.30, l_['at'][1] - 0.30, l_['z'] - 0.40, l_['at'][0] + 0.30, l_['at'][1] + 0.30, l_['z'] + 0.05))
    A = np.array([a_[1:] for a_ in aabb]) if aabb else np.zeros((0, 6))
    toil = [(r['id'], Polygon(r['poly'])) for r in P['rooms'] if r['id'] in TOILETS]
    samp = {}; flr = [(r['id'], Polygon(r['poly']), LEVEL_Z[r['level']]) for r in P['rooms'] if r['level'] in LEVEL_Z]
    head = dict(min=9.0, at=None, room=None, n=0); hfails = []
    for nm, r3, od in routes:
        pts = []; hz = []
        for a_, b_ in zip(r3[:-1], r3[1:]):
            a_, b_ = np.array(a_, float), np.array(b_, float); n = max(1, int(np.ceil(np.linalg.norm(b_ - a_) / step)))
            seg = [a_ + (b_ - a_) * t for t in np.linspace(0, 1, n + 1)]; pts += seg
            if math.hypot(b_[0] - a_[0], b_[1] - a_[1]) > 1e-6: hz += seg            # horizontal / sloping run (risers exempt)
        e0_, e1_ = np.array(r3[0], float), np.array(r3[-1], float)
        for p_ in hz:
            if min(np.linalg.norm(p_ - e0_), np.linalg.norm(p_ - e1_)) < 0.40: continue
            fz = [(z_, rid) for rid, pg, z_ in flr if z_ <= p_[2] and pg.contains(Point(p_[0], p_[1]))]
            if not fz: continue
            z_, rid = max(fz); h_ = float(p_[2]) - od / 2 - z_; head['n'] += 1
            if h_ < head['min']: head.update(min=round(h_, 3), at=[round(x, 2) for x in p_], room=rid, route=nm)
            if rid == 'R21' and h_ < head.setdefault('mezz', dict(min=9.0))['min']: head['mezz'] = dict(min=round(h_, 3), at=[round(x, 2) for x in p_], route=nm)
            if h_ < HEAD - 1e-6: hfails.append((nm, 'headroom', rid, round(h_, 3), [round(x, 2) for x in p_]))
        samp[nm] = (np.array(pts), od / 2, e0_, e1_)
    assert not hfails, hfails[:6]
    worst = dict(member=9.0, other=9.0, route=9.0); fails = []; nm_worst = {}
    for nm, (pts, r, e0, e1) in samp.items():
        D = pts[:, None, :] - O[None, :, :]
        t = D @ U.T if False else np.einsum('pmk,mk->pm', D, U)
        dh = np.abs(np.einsum('pmk,mk->pm', D, W)); dv = np.abs(np.einsum('pmk,mk->pm', D, Vv))
        ex_ = np.maximum.reduce([-t, t - LL[None, :], np.zeros_like(t)])
        cl = np.sqrt(ex_ ** 2 + np.maximum(dh - HH[None, :], 0) ** 2 + np.maximum(dv - BB[None, :], 0) ** 2) - r
        inside = (ex_ <= 0) & (dh <= HH[None, :]) & (dv <= BB[None, :])
        cl = np.where(inside, -r - np.minimum(HH[None, :] - dh, BB[None, :] - dv), cl)
        # end points sit on a board / device: ignore members within 0.30 of the route ends (wall plates, the board's own wall)
        nearend = (np.linalg.norm(pts - e0, axis=1) < 0.30) | (np.linalg.norm(pts - e1, axis=1) < 0.30)
        cl[nearend, :] = 9.0
        k = np.unravel_index(np.argmin(cl), cl.shape); mn = float(cl[k]); worst['member'] = min(worst['member'], mn); nm_worst[nm] = (boxes[k[1]][0], round(mn, 3), [round(x, 2) for x in pts[k[0]]])
        if mn < gap: fails.append((nm, 'member', boxes[k[1]][0], round(mn, 3), [round(x, 2) for x in pts[k[0]]]))
        if len(A):
            lo = A[None, :, :3] - pts[:, None, :]; hi = pts[:, None, :] - A[None, :, 3:]
            dd = np.sqrt((np.maximum(np.maximum(lo, hi), 0) ** 2).sum(-1)) - r
            dd[nearend, :] = 9.0
            k = np.unravel_index(np.argmin(dd), dd.shape); mn = float(dd[k]); worst['other'] = min(worst['other'], mn)
            if mn < gap: fails.append((nm, 'other', aabb[k[1]][0], round(mn, 3), [round(x, 2) for x in pts[k[0]]]))
        for p_ in pts:
            if p_[2] < 4.0:
                for rid, pg in toil:
                    if pg.contains(Point(p_[0], p_[1])): fails.append((nm, 'toilet zone', rid, round(float(p_[2]), 2), [round(x, 2) for x in p_])); break
    names = list(samp); npair = 0
    for i, a in enumerate(names):
        pa, ra, a0, a1 = samp[a]
        for b in names[i + 1:]:
            pb, rb, b0, b1 = samp[b]
            d = np.linalg.norm(pa[:, None, :] - pb[None, :, :], axis=2) - ra - rb
            shared = [e for e in (a0, a1) if any(np.linalg.norm(e - f) < 0.5 for f in (b0, b1))]
            for e in shared:
                d[np.linalg.norm(pa - e, axis=1) < 0.40, :] = 9.0; d[:, np.linalg.norm(pb - e, axis=1) < 0.40] = 9.0
            npair += 1; mn = float(d.min()); worst['route'] = min(worst['route'], mn)
            if mn < gap: k = np.unravel_index(np.argmin(d), d.shape); fails.append((a, b, 'route', round(mn, 3), [round(x, 2) for x in pa[k[0]]]))
    assert not fails, fails
    return dict(n_routes=len(samp), n_pairs=npair, n_members=len(boxes), n_other=len(aabb), step=step, gap=gap,
                worst={k_: round(v_, 3) for k_, v_ in worst.items()}, per_route=nm_worst, head=dict(head, rule=HEAD), toilet_rule='ไม่มีท่อสายป้อน / สายภายนอก / AP-1 ต่ำกว่า +4.00 ในห้อง ' + ' '.join(TOILETS))

def plan2(r3):
    out = []
    for p_ in r3:
        q = [round(p_[0], 3), round(p_[1], 3)]
        if not out or math.hypot(q[0] - out[-1][0], q[1] - out[-1][1]) > 1e-6: out.append(q)
    return out

def len3(r3): return round(sum(math.dist(a, b) for a, b in zip(r3[:-1], r3[1:])), 2)

def run():
    P = proj.load(); E = P['electrical']; FX = E['fixtures']
    rooms = {r['id']: r for r in P['rooms']}
    lights = []; rows = []
    deck = Polygon(rooms['R31']['poly'])
    zones = []
    CW = {c['id']: c for c in P['tenant']['climbing_walls']}; cw1, cw2, cw3 = CW['CW1'], CW['CW2'], CW['CW3']
    BDJ = [m for m in P['layout']['members'] if m.get('grp') == 'BD_J']
    joists = sorted(round(m['p0'][0], 3) for m in BDJ)
    j_under = round(min(m['p0'][2] for m in BDJ) - P['layout']['sections'][BDJ[0]['sec']]['h'] / 2000.0, 2)
    rib_under = round(min(m['p0'][2] for m in P['layout']['members'] if m.get('grp') == 'RIB_X') - 0.075, 2)
    def mount_z(t, rid, lvl, p):
        z0 = LEVEL_Z.get(lvl, 1.0)
        if t == 'HB': return HB_HI if p[1] < P['levels']['zone_split_y'] - 4.5 else HB_LO
        if t == 'PD': return round(z0 + PD_ABOVE, 2)
        if t == 'SF': return j_under
        if t == 'FL': return FL_Z
        if t == 'RP': return round(z0 + RP_ABOVE, 2)
        if t == 'DLX': return rib_under
        if rid == 'R01': return j_under                       # behind CW2: under the deck
        return ceil_at(P, rooms[rid], p) if p is not None else room_ceil(rooms[rid])     # R24-A1: local zone (R03 under R21 / ribbon band)
    def cw_ok(p, z):
        """True if a fitting at plan p, height z keeps CW_CLEAR from every climbing face it could be reached from."""
        return all(LineString([c['a'], c['b']]).distance(Point(p)) >= CW_CLEAR for c in CW.values() if c['z'][0] - 0.5 <= z <= c['z'][1] + CW_REACH)
    for rid, r in rooms.items():
        t = ROOM_FIX.get(rid, 'DL')
        if rid == 'R01':          # high bays only outside the deck footprint; under the deck: surface fittings flush to the deck soffit (no pendants: CW2 bouldering volume)
            zones.append((rid, r, t, [list(c) for c in Polygon(r['poly']).difference(deck).exterior.coords][:-1], 'climb', ''))
            dk = Polygon(r['poly']).intersection(deck); x0, y0, x1, y1 = dk.bounds; yw = cw2['a'][1]
            zones.append((rid, r, 'SF', [list(c) for c in dk.intersection(sbox(x0, yw, x1, y1)).exterior.coords][:-1], 'climb', ' (ใต้ลาน หน้าผนัง CW2)'))
            zones.append((rid, r, 'DL', [list(c) for c in dk.intersection(sbox(x0, y0, x1, yw)).exterior.coords][:-1], 'void', ' (ช่องหลังผนัง CW2 ซ่อมบำรุง)'))
        else: zones.append((rid, r, t, r['poly'], LUX_KEY[rid], ''))
    sf_row = None
    for rid, r, t, poly, lkey, sfx in zones:
        lux = E['lux_target'][lkey]
        A = proj.poly_area(poly); lm = FX[t]['lm']; uf_ = UF[t]; ri_ = None
        if t == 'DL' and room_ceil(r) and room_ceil(r) > P['levels']['room_ceiling']['z'] + 0.01:      # R24-A1: ceiling above the +3.60 basis (R03 +4.20)
            bx_ = Polygon(poly).bounds; hm_ = room_ceil(r) - (LEVEL_Z[r['level']] + WP_H)                 # room index at the main ceiling, UF from UF_DL_RI
            ri_ = round(A / (hm_ * ((bx_[2] - bx_[0]) + (bx_[3] - bx_[1]))), 2); uf_ = round(min(UF[t], float(np.interp(ri_, *zip(*UF_DL_RI)))), 3)
        n = max(1, math.ceil(lux * A / (lm * uf_ * MF)))
        holes = [(st['centre'], st['r'] + 0.3) for st in P['stairs'] if 'centre' in st and r['level'] in (st['from'], st['to'])]
        free = lambda p: all(math.hypot(p[0] - c[0], p[1] - c[1]) > rr for c, rr in holes) and (t not in ('HB', 'PD') or cw_ok(p, mount_z(t, rid, r['level'], p)))
        if t == 'SF':             # one row flush to the soffit at the joist-bay centres, just inside the deck edge, beyond the CW2 fall zone
            x0, y0, x1, y1 = Polygon(poly).bounds; yr_ = round(y1 - 0.30, 2); assert yr_ - cw2['a'][1] > FALL_ZONE, 'SF row inside the fall zone'
            bays = [round((a + b) / 2, 2) for a, b in zip(joists[:-1], joists[1:]) if x0 <= (a + b) / 2 <= x1]
            per = math.ceil(n / len(bays)); off = [0.0] if per == 1 else [-0.45, 0.45] if per == 2 else None; assert off is not None, n
            pts = [(bx + o, yr_) for bx in bays for o in off]
            assert all(min(abs(p[0] - j) for j in joists) >= 0.35 for p in pts), 'SF on a joist'
            sf_row = dict(y=yr_, fall_zone=[cw2['a'][1], round(cw2['a'][1] + FALL_ZONE, 2)], clear=round(yr_ - cw2['a'][1] - FALL_ZONE, 2), joists=joists, bays=bays,
                          z=j_under, uf=UF['SF'], strip=[round(x1 - x0, 2), round(y1 - y0, 2)], n_req=n)
        elif rid == 'R31':        # deck high bays: one row spread along the deck, at the first y that clears CW3 (and CW1) by CW_CLEAR, SP1 well kept clear
            x0, y0, x1, y1 = Polygon(poly).bounds; xs_ = [round(x0 + (i + 0.5) * (x1 - x0) / n, 2) for i in range(n)]; yr_ = y0 + 0.5
            while not all(free((x_, yr_)) for x_ in xs_): yr_ = round(yr_ + 0.05, 2); assert yr_ <= y1 - 0.4, 'deck HB: no row clears CW3'
            yr_ = round(min(yr_ + 0.15, y1 - 0.5), 2)               # + 0.15 m setting-out tolerance beyond the 3.0 m line
            pts = [(x_, yr_) for x_ in xs_]; assert all(free(p) for p in pts)
        elif n > 1:
            for extra in range(0, 12):
                pts = [p for p in grid_points(poly, n + extra, margin=0.5 if A > 20 else 0.3) if free(p)]
                if len(pts) >= n: break
            pts = pts[:n]
            if t == 'DL':          # R25-E1: grid order kept the first n free points and could drop a whole edge strip (R03 x 5.39 by the SP2 foot, R09-R11
                rest = [p for p in grid_points(poly, n + extra, margin=0.5 if A > 20 else 0.3) if free(p) and p not in pts]   # corners): put back the free
                while rest:                                   # grid point nearest the worst-covered spot until the SHR rule holds (dl_cover)
                    cv_ = dl_cover(poly, pts, holes, lambda p: mount_z(t, rid, r['level'], p) - LEVEL_Z[r['level']] - WP_H)
                    if cv_['ratio'] <= (DL_TARGET if A > 20 else 1.0): break
                    q_ = min(rest, key=lambda c: math.hypot(c[0] - cv_['worst'][0], c[1] - cv_['worst'][1])); pts = list(pts) + [q_]; rest.remove(q_)
        else: pts = [proj.centroid(poly)]
        if rid == 'R01' and t == 'HB':     # CW1 face (lanes y 70.1-76.5): 2 more high bays 3.0 m off the face, first y that clears CW1 + CW3, second 3.2 m on
            xc = round(cw1['a'][0] - CW_CLEAR - 0.08, 2); yc = cw1['a'][1]
            while not cw_ok((xc, yc), HB_HI): yc = round(yc + 0.05, 2)
            cw1_hb = [(xc, yc), (xc, round(min(yc + 3.2, cw1['b'][1] - 0.7), 2))]
            assert all(free(p) for p in cw1_hb); pts = list(pts) + cw1_hb
        n = len(pts); Eav = n * lm * uf_ * MF / A
        owner = r['owner'] if t in ('HB', 'PD', 'SF') or r['owner'] != 'L' else 'L'
        rows.append(dict(room=rid, name=r['name'] + sfx, area=round(A, 1), type=t, lux=lux, n=n, E=round(Eav), W=n * FX[t]['W'], owner=owner, level=r['level']))
        if ri_ is not None: rows[-1].update(ri=ri_, uf=uf_, hm=round(hm_, 2))
        if t == 'DL':              # R25-E1: no interior point of a DL room farther than SHR_DL x Hm / sqrt 2 from a fitting (square-grid worst point at spacing 1.5 Hm)
            cv_ = dl_cover(poly, pts, holes, lambda p: mount_z(t, rid, r['level'], p) - LEVEL_Z[r['level']] - WP_H); rows[-1].update(cover=cv_)
            assert cv_['ratio'] <= 1.0, f"R25-E1: {rid}{sfx} DL dark spot {cv_}"
        for p in pts: lights.append(dict(type=t, at=[round(p[0], 2), round(p[1], 2)], room=rid, level=r['level'], owner=owner, z=mount_z(t, rid, r['level'], p)))
        if rid == 'R01' and t == 'HB':     # CW1 floodlight: wall-mounted on the gable girts at grid 1, below the deck level, aimed at the lower CW1 lanes
            fp = (cw1_hb[0][0], round(P['gy']['1'] + 0.15, 2)); assert cw_ok(fp, FL_Z)
            lights.append(dict(type='FL', at=list(fp), room='R01', level='ffl', owner=owner, z=FL_Z, aim=[cw1['a'][0], 71.0, 6.0]))
            # vertical illuminance on the CW1 face (normal -x): HB cosine law I = lm/pi cos(g); FL uniform 60 deg cone (85 % of lm in the beam); MF 0.8
            def ev(q):
                e = 0.0
                for l in lights:
                    if l['room'] != 'R01' or l['type'] not in ('HB', 'FL'): continue
                    d = np.array([q[0] - l['at'][0], q[1] - l['at'][1], q[2] - l['z']]); dist = np.linalg.norm(d)
                    if d[0] <= 0: continue
                    cw_ = d[0] / dist
                    if l['type'] == 'HB': I = FX['HB']['lm'] / math.pi * (-d[2] / dist) if d[2] < 0 else 0.0
                    else:
                        a = np.array(l['aim']) - np.array(l['at'] + [l['z']]); ang = math.degrees(math.acos(max(-1.0, min(1.0, np.dot(a, d) / np.linalg.norm(a) / dist))))
                        I = FX['FL']['lm'] * 0.85 / (2 * math.pi * (1 - math.cos(math.radians(30)))) if ang <= 30 else 0.0
                    e += I * cw_ / dist ** 2 * MF
                return e
            lanes = [70.1, 71.7, 73.3, 74.9, 76.5]; zs_ = [2.0, 4.5, 7.0, 9.5, 12.0]
            grid_ = [[round(ev((cw1['a'][0], y_, z_))) for z_ in zs_] for y_ in lanes]
            cw1_ev = dict(lanes=lanes, z=zs_, Ev=grid_, avg=round(float(np.mean(grid_))), min=int(np.min(grid_)), target=E['lux_target']['climb_face'], hb=[list(p) for p in cw1_hb], fl=list(fp))
            assert cw1_ev['avg'] >= cw1_ev['target'], cw1_ev
            rows.append(dict(room=rid, name='หน้าผนัง CW1 (Ev แนวตั้ง)', area=0.0, type='FL', lux=cw1_ev['target'], n=1, E=cw1_ev['avg'], W=FX['FL']['W'], owner=owner, level='ffl'))
    # exterior walkway downlights under the ribbon: 50 lux on x -4.00..-1.97
    wk = P['site']['walkway']['box']; A = (wk[2] - wk[0]) * (wk[3] - wk[1]); t = 'DLX'
    n = math.ceil(E['lux_target']['walkway'] * A / (FX[t]['lm'] * UF[t] * MF)); xs = (wk[0] + wk[2]) / 2
    ys = [wk[1] + (i + 0.5) * (wk[3] - wk[1]) / n for i in range(n)]
    for y in ys: lights.append(dict(type=t, at=[round(xs, 2), round(y, 2)], room='EXT', level='ffl', owner='L', z=rib_under))
    rows.append(dict(room='EXT', name='ทางเดินหน้าอาคาร (ใต้ริบบิ้น)', area=round(A, 1), type=t, lux=E['lux_target']['walkway'], n=n,
                     E=round(n * FX[t]['lm'] * UF[t] * MF / A), W=n * FX[t]['W'], owner='L', level='ffl'))
    # tenant reception pendants / track (G): counter is tenant work, show 3 RP points at the counter zone + 4 TR in lobby retail
    for i in range(3): lights.append(dict(type='RP', at=[3.0, round(91.2 + i * 1.0, 2)], room='R03', level='ffl', owner='G', z=mount_z('RP', 'R03', 'ffl', None)))
    # emergency lights (2 h battery, MR 39 ข้อ 7/17) R12-E01/E02: every unit on a real mounting face (wall / glass mullion / column / guard post) or hung at
    # high level (EMH beside a high bay / EMP pendant) where the floor is open; climbing-wall clearance as for luminaires; route illuminance by the point method
    def emh(rid, near, dy, level='ffl'):                 # EMH hung on the purlins beside the nearest high bay (dy along the purlin line)
        h_ = min((l for l in lights if l['type'] == 'HB' and l['room'] == rid), key=lambda l: math.hypot(l['at'][0] - near[0], l['at'][1] - near[1]))
        return dict(at=[h_['at'][0], round(h_['at'][1] + dy, 2)], level=level, kind='EMH', mount='hb', hb=list(h_['at']))
    EM = [dict(at=list(p), level='ffl', kind='EM', mount='wall') for p in (
              # R13-E03: nothing on the G1 glass (8 mm pane, no mullions): front units on the RIB_P posts x -1.85 (inner face, R01 / R12 side),
              # the grid-1 / grid-8 gable inner faces at the glass corners and the D02 door jamb
              EM_FRONT_R01_GABLE, (-1.85, 81.65), (-1.85, 88.30), (-1.85, 93.0), (-1.85, 104.15), (-1.85, 112.58), EM_FRONT_R12_GABLE,
              (16.40, 81.55),                                   # R01: inner flange of frame column B/3, 4.25 m past the CW1 end (auto-belay lanes y 70.1-76.5)
              (10.53, 90.0), (10.53, 96.6),                     # R04: corridor face of W1-01
              R05_EM, (10.80, 91.2), (10.80, 98.5), (14.70, 108.35),   # R05 (R16-E5: south wall W1-18, clear of the board risers) / R09 R10 on W1-01 / R11 on W1-17 (R14-E6: R09 unit y 91.20, clear of the R04 unit back-to-back at y 90.00 and of D07)
              (4.40, 97.42), (12.0, 116.95), (8.0, 116.95))]   # R03 on W2-05 / R12 on the grid-8 gable
    EM += [emh('R01', (7.42, 75.71), -0.60), emh('R01', (13.68, 80.79), 0.60), emh('R01', (1.16, 85.86), 0.60),
           emh('R12', (7.42, 107.34), -0.60), emh('R12', (7.42, 113.83), -0.60), emh('R12', (1.16, 113.83), -0.60)]
    EM += [dict(at=[16.66, 90.0], level='mezz', kind='EM', mount='wall'), dict(at=[16.66, 100.8], level='mezz', kind='EM', mount='wall'),   # mezz: back wall girts
           dict(at=[7.0, 90.0], level='mezz', kind='EMP', mount='pd'), dict(at=[12.0, 96.0], level='mezz', kind='EMP', mount='pd'), dict(at=[4.8, 96.5], level='mezz', kind='EMP', mount='pd')]
    EM += [emh('R31', (2.0, 73.35), 0.60, 'deck'), emh('R31', (8.8, 73.35), 0.60, 'deck'), dict(emh('R31', (2.0, 73.35), 0.0, 'deck'), at=[0.0, 73.35])]
    # R16-E1: exit discharge. Bulkheads EMB on the line-A columns: per front stair the nearest column each side (stair-facing web side, between the
    # flange tips), along RP1 every column from the top landing to the ramp foot (outer flange, facing the ramp); battery packs DLE in the walkway DLX
    # over the D01 / D02 -> stair / ramp legs. All on L1 (3-wire: L-sw through the photocell + time switch, L-perm for the batteries).
    XG = ext_geom(P); LAC = line_a_cols(P); ext_units = []
    def _bh(c, side, what):
        xc, yc = c['at']; off = c['tw'] / 2 + BH['depth'] / 2
        if side in ('+y', '-y'): sg = 1 if side == '+y' else -1; at = [xc, round(yc + sg * off, 3)]; nrm = [0.0, float(sg)]
        else: at = [round(xc - c['h'] / 2 - BH['depth'] / 2, 3), yc]; nrm = [-1.0, 0.0]
        return dict(at=at, level='ffl', kind='EMB', mount='wall', nrm=nrm, col=c['id'], col_at=c['at'], side=side, serves=what, ext=True)
    for sid, d_ in sorted(XG['stairs'].items(), key=lambda kv: kv[1]['box'][1]):
        b_ = d_['box']; cs_ = [c for c in LAC if c['at'][1] < b_[1]]; cn_ = [c for c in LAC if c['at'][1] > b_[3]]
        if cs_: ext_units.append(_bh(cs_[-1], '+y', sid))
        if cn_: ext_units.append(_bh(cn_[0], '-y', sid))
    if XG['ramp']:
        rb_ = XG['ramp']['box']; tl_ = XG['ramp']['top']
        for c in LAC:
            if tl_[1] - 0.2 <= c['at'][1] <= rb_[3] + 1.0: ext_units.append(_bh(c, '-x', 'RP1'))
    for u in ext_units: u['z'] = BH['z0']
    dlx_ = [l for l in lights if l['room'] == 'EXT' and l['type'] == 'DLX']
    d1_, d2_ = [o for o in P['openings'] if o['tag'] == 'D01'][0], [o for o in P['openings'] if o['tag'] == 'D02'][0]
    yl_ = [(d_['walk'][0] + d_['walk'][1]) / 2 for d_ in XG['stairs'].values()] + [d1_['at'][1], d2_['at'][1]] + ([(XG['ramp']['top'][1] + XG['ramp']['top'][3]) / 2] if XG['ramp'] else [])
    sp_dl = (dlx_[1]['at'][1] - dlx_[0]['at'][1]) if len(dlx_) > 1 else 6.0
    for l in dlx_:
        if min(yl_) - sp_dl / 2 <= l['at'][1] <= max(yl_) + sp_dl / 2:
            l['em_pack'] = True; ext_units.append(dict(at=list(l['at']), level='ffl', kind='DLE', mount='dl', z=l['z'], ext=True, serves='S2'))
    EM += ext_units
    for e in EM:                                  # R12-E03: wall unit = low-profile body <= EM_BODY, level = unit underside; in a room with a ceiling top <= ceiling - EM_TOP_GAP
        r_ = room_at(P, e['at'], e['level']); c_ = ceil_at(P, r_, e['at']) if r_ else None; fz = LEVEL_Z[e['level']]
        e['room'] = r_['id'] if r_ else ''; e['ceil'] = c_
        if e.get('ext'): e['room'] = 'EXT'; e['ceil'] = None
        elif e['mount'] == 'hb': e['z'] = HB_HI if e['at'][1] < P['levels']['zone_split_y'] - 4.5 else HB_LO
        elif e['mount'] == 'pd': e['z'] = round(fz + PD_ABOVE, 2)
        else:
            z_ = round(fz + EM_ABOVE, 2); e['z'] = min(z_, round(c_ - EM_TOP_GAP - EM_BODY, 2)) if c_ else min(z_, round(roof_under(P, *e['at']) - 0.10 - EM_BODY, 2))
        e['zt'] = round(e['z'] + EMF[e['kind']]['body'], 2)
    OP = {o['tag']: o for o in P['openings']}; o2 = OP['D02']; d02_head = door_head(P, o2)
    for e in EM:                                  # R14-A: EM on the D02 jamb: top <= real frame head - EM_TOP_GAP (A-602 head, ribbon soffit above)
        if e['mount'] == 'wall' and e['level'] == 'ffl' and abs(e['at'][0] - o2['at'][0]) < 0.20 and abs(abs(e['at'][1] - o2['at'][1]) - o2['w'] / 2) < 0.20:
            e['zt'] = round(min(e['zt'], d02_head - EM_TOP_GAP), 2); e['z'] = round(e['zt'] - EMF[e['kind']]['body'], 2); e['frame'] = 'D02'
    # exit signs: above the two exits + directional at the corridor / mezz / deck stair heads. R12-E04: level = sign underside (headroom), sign 0.20 high
    # (0.15 ceiling-flush double-sided); directional signs on walls / guard posts / ceiling / pendant rods, never free-standing
    EX = [dict(at=[-1.37, 94.6], level='ffl', kind='ทางออก', dir='-', mount='ceiling'), dict(at=[-1.85, 111.75], level='ffl', kind='ทางออก', dir='-'),
          dict(at=[9.6, 93.5], level='ffl', kind='ลูกศร', dir='ไป R12 → D02', to=[9.6, 96.0], mount='ceiling'),
          dict(at=[7.4, 88.33], level='ffl', kind='ลูกศร', dir='ไป D01', to=[3.0, 88.33], mount='wall'),
          dict(at=[5.0, 116.95], level='ffl', kind='ลูกศร', dir='ไป D02', to=[1.0, 116.95], mount='wall'),
          dict(at=[5.4, 97.0], level='mezz', kind='ลูกศร', dir='ลง SP2', to=[2.0, 96.8], mount='pd'),
          dict(at=[0.9, 74.0], level='deck', kind='ลูกศร', dir='ลง SP1', to=[0.0, 74.3], mount='post', feed=['R01', 'SF']),   # R14-E1: fed from G5 (SF under the deck, 3-wire)
          dict(at=[14.735, 103.6], level='ffl', kind='ลูกศร', dir='ไป D11 → R10', to=[14.735, 101.95], mount='ceiling')]
    for e in EX:
        dr = [o for o in ('D01', 'D02') if e['kind'] == 'ทางออก' and abs(OP[o]['at'][1] - e['at'][1]) < 0.3]; e['door'] = dr[0] if dr else ''
        r_ = room_at(P, e['at'], e['level']); c_ = ceil_at(P, r_, e['at']) if r_ else None; e['room'] = r_['id'] if r_ else ''; e['ceil'] = c_; fz = LEVEL_Z[e['level']]
        e['cz'] = next((t_ for pg_, z_, t_ in (ceil_zones(P, r_) if r_ else []) if pg_.buffer(1e-6).contains(Point(e['at']))), '')
        if dr:            # over the door head; where that is above ceiling - gap the sign is ceiling-flush 0.60 m inside the door
            # R24-A1: D01 is a frameless G1 door: above its head (+3.60) only the WL5 panel to the ribbon soffit +4.00 (no mounting face, R13-E03),
            # so its sign stays flush in the ribbon soffit 0.60 m inside the door (mount='ceiling' preset)
            pre_ = e.get('mount'); e['mount'] = 'wall'; e['h'] = EX_H['wall']; zb = round(LEVEL_Z['ffl'] + OP[dr[0]]['h'] + EX_ABOVE_HEAD, 2)
            if c_ and (pre_ == 'ceiling' or zb + e['h'] > c_ - EX_TOP_GAP):
                e['mount'] = 'ceiling'; assert abs(e['at'][0] - OP[dr[0]]['at'][0]) >= 0.50, e
            elif not c_ and zb + e['h'] > door_head(P, OP[dr[0]]):    # R14-A: no room above the door head under the frame head: slim sign (0.15) on the inside face
                e['h'] = EX_H['ceiling']; zb = round(door_head(P, OP[dr[0]]) - e['h'], 2); e['frame'] = dr[0]     # of the head member, top = frame head (outward-swing leaves)
                assert zb - LEVEL_Z['ffl'] >= HEAD_EM - 1e-6, ('D02 sign headroom', zb)
        if e['mount'] == 'ceiling':
            assert c_, ('ceiling-flush sign in a room without a ceiling', e); e['h'] = EX_H['ceiling']; zb = round(c_ - e['h'], 2)
        elif not dr:
            e['h'] = EX_H['wall']; zb = round(fz + EX_DIR - e['h'] / 2, 2)
            if c_: zb = min(zb, round(c_ - EX_TOP_GAP - e['h'], 2))
        e['zb'] = zb; e['zt'] = round(zb + e['h'], 2); e['z'] = round(zb + e['h'] / 2, 2)
    # extinguishers: 4 kg dry chemical (ABC) <= 45 m apart, >= 1 per floor, top <= 1.50 m (MR 39 ข้อ 3); CO2 5 lb outside the electrical room.
    # R12-E01: on walls / mullions / guard posts, clear of the climbing walls
    FE = [dict(at=[-1.75, 92.95], level='ffl', kind='ABC 4 กก.'), dict(at=[-1.80, 110.92], level='ffl', kind='ABC 4 กก.'),
          dict(at=[-1.75, 81.55], level='ffl', kind='ABC 4 กก.'), dict(at=[16.66, 82.4], level='ffl', kind='ABC 4 กก.'),
          dict(at=[9.6, 88.6], level='ffl', kind='CO2 5 ปอนด์ (หน้าห้องไฟฟ้า)'), dict(at=[16.66, 115.0], level='ffl', kind='ABC 4 กก.'),
          dict(at=[5.8, 95.62], level='mezz', kind='ABC 4 กก.'), dict(at=[-1.25, 73.6], level='deck', kind='ABC 4 กก.')]
    for f in FE: f['mount'] = 'post' if f['level'] in ('mezz', 'deck') else 'wall'; f['z'] = round(LEVEL_Z[f['level']] + (1.00 if f['mount'] == 'post' else 1.50), 2)
    # R14-E5: the post-hung extinguishers sit ON the S-402 guard posts (GR1-FE hook + U-bolts): plan point = post centre (S_calc GR1-FE post_at when
    # available, else the nearest MISC_HP post of the level), mounting face = that post
    sp_ = os.path.join(proj.CD, 'calc', 'S_calc.json'); FEP = {}
    if os.path.exists(sp_):
        def _walk(o):
            if isinstance(o, dict):
                if o.get('id') == 'GR1-FE':
                    for f_ in o.get('fes', []): FEP[f_['level']] = (f_['post'], f_['post_at'])
                for v_ in o.values(): _walk(v_)
            elif isinstance(o, list):
                for v_ in o: _walk(v_)
        _walk(json.load(open(sp_)))
    HP_ = [m for m in P['layout']['members'] if m.get('grp') == 'MISC_HP']
    for f in FE:
        if f['mount'] != 'post': continue
        m_ = min((m for m in HP_ if abs(min(m['p0'][2], m['p1'][2]) - LEVEL_Z[f['level']]) < 0.5), key=lambda m: math.hypot(m['p0'][0] - f['at'][0], m['p0'][1] - f['at'][1]))
        pid, pat = FEP.get(f['level'], (m_['id'], [round(m_['p0'][0], 3), round(m_['p0'][1], 3)]))
        f['at'] = [round(pat[0], 3), round(pat[1], 3)]; f['post'] = pid
    # ---- checks: mounting face, ceiling caps, headroom, climbing-wall clearance, roof / HVLS for the hung units
    deck_pg = Polygon(rooms['R31']['poly'])
    def cw_item(p, z0, z1, level):
        """Climbing-wall clearance for an item occupying z0..z1 at plan p; a wall on the other side of the deck slab cannot be reached."""
        bad = []
        for c in CW.values():
            if level == 'deck' and c['z'][1] <= LEVEL_Z['deck'] + 0.05: continue
            if level == 'ffl' and deck_pg.contains(Point(p)) and c['z'][0] >= LEVEL_Z['deck'] - 0.05: continue
            if z1 < c['z'][0] - 0.5 or z0 > c['z'][1] + CW_REACH: continue
            d_ = LineString([c['a'], c['b']]).distance(Point(p))
            if d_ < CW_CLEAR: bad.append((c['id'], round(d_, 2)))
        return bad
    hv_ = next(o for o in E['other_loads'] if o['id'] == 'HVLS')
    for k_, items in (('EM', EM), ('EX', EX), ('FE', FE)):
        for e in items:
            fz = LEVEL_Z[e['level']]; z0, z1 = (fz + 0.8, e['z']) if k_ == 'FE' else (e.get('zb', e['z']), e['zt'])
            if k_ != 'FE': assert z0 - fz >= HEAD_EM - 1e-6, ('EM/EX headroom (underside)', e)
            if e.get('ceil') and e['mount'] not in ('hb', 'pd'):
                cap = e['ceil'] if e['mount'] == 'ceiling' else e['ceil'] - (EM_TOP_GAP if k_ == 'EM' else EX_TOP_GAP)
                assert z1 <= cap + 1e-6, ('EM/EX above the ceiling cap', e)
            e['cw'] = {c['id']: round(LineString([c['a'], c['b']]).distance(Point(e['at'])), 2) for c in CW.values()}
            if e['mount'] in ('wall', 'post') and not e.get('ceil'): assert z1 <= roof_under(P, *e['at']) - 0.10 + 1e-6, ('wall unit into the rafter / haunch', e)
            bad = cw_item(e['at'], z0, z1, e['level']); assert not bad, ('climbing-wall clearance', k_, e, bad)
            if e['mount'] in ('wall', 'post'):
                d_, what = mount_face(P, e['level'], e['at'], z1); e['face'] = what if not e.get('post') else f"เสาราว {e['post']}"; e['face_d'] = round(d_, 3)
                assert d_ <= MOUNT_TOL, ('no mounting face within', MOUNT_TOL, k_, e, what, round(d_, 2))
            elif e['mount'] == 'ceiling': assert e['ceil'], e; e['face'] = ('ท้องริบบิ้น C4 ' if e.get('cz') == 'rib' else 'ฝ้า ') + e['room']
            elif e['mount'] == 'dl':          # R16-E1: battery pack inside an exterior DLX (same plan point, flush in the ribbon soffit)
                assert any(l_['type'] == 'DLX' and l_['at'] == e['at'] for l_ in lights), e; e['face'] = 'ในดาวน์ไลท์ DLX ท้องริบบิ้น'
            elif e['mount'] == 'hb':
                assert e['zt'] <= roof_under(P, *e['at']) - 0.10, e; e['face'] = 'แปหลังคา ข้าง high bay'
                assert math.hypot(e['at'][0] - hv_['at'][0], e['at'][1] - hv_['at'][1]) >= HVLS['r'] + HVLS['clear'], ('EMH in the HVLS strobe / strike zone', e)
            elif e['mount'] == 'pd':
                assert e['zt'] <= roof_under(P, *e['at'], top=True) - 0.40, e; e['face'] = 'แขวนจากแป (ก้านแขวน)'
            if e['mount'] in ('hb', 'pd'):
                assert all(math.hypot(e['at'][0] - l['at'][0], e['at'][1] - l['at'][1]) >= 0.50 for l in lights if l['type'] in ('HB', 'PD')), ('hung unit on a luminaire', e)
    # R16-E1: exterior units: face = the host column itself, headroom >= 2.10 over the +1.00 walkway / landing, body clear of every other member
    for e in EM:
        if e.get('kind') != 'EMB': continue
        assert e['z'] - LEVEL_Z['ffl'] >= HEAD - 1e-6, ('EMB headroom', e)
        assert e['face'].startswith('เสา') and abs(e['face_d']) <= MOUNT_TOL, ('EMB not on its column', e)
        e['face'] = f"เสา {e['col']} ({e['col_at'][0]:.2f}, {e['col_at'][1]:.2f}) " + {'+y': 'ด้านเอว ทิศเหนือ', '-y': 'ด้านเอว ทิศใต้', '-x': 'ปีกนอก ทิศตะวันตก'}[e['side']]
        c_ = np.array([e['at'][0], e['at'][1], (e['z'] + e['zt']) / 2]); dmin = 99.0
        for m in P['layout']['members']:
            if m.get('id') == e['col']: continue
            a_, b_ = np.array(m['p0'], float), np.array(m['p1'], float); ab = b_ - a_; t = float(np.clip(np.dot(c_ - a_, ab) / max(np.dot(ab, ab), 1e-9), 0, 1))
            dd = float(np.linalg.norm(c_ - (a_ + t * ab))) - max(_sec_dims(m['sec'])) / 2 - 0.5 * math.hypot(BH['w'], BH['body'])
            dmin = min(dmin, dd)
        e['clr'] = round(dmin, 2); assert dmin >= 0.05, ('EMB body on another member', e)
    # R16-E1: exit-discharge routes D01 / D02 -> walkway S2 -> stair / ramp -> yard (1.0 m past the foot), floor level along the route from ext_geom
    xw = round((P['site']['walkway']['box'][0] + P['site']['walkway']['box'][2]) / 2, 2); RX = []; DO_ = {o['tag']: o for o in P['openings'] if o['tag'] in ('D01', 'D02')}
    for k_, (sid, d_) in enumerate(sorted(XG['stairs'].items(), key=lambda kv: kv[1]['box'][1])):
        b_ = d_['box']; ys_ = round((d_['walk'][0] + d_['walk'][1]) / 2, 2); dr = min(DO_.values(), key=lambda o: abs(o['at'][1] - ys_))
        RX.append(dict(id=f"ท{10 + k_}", name=f"{dr['tag']} → ทางเดิน S2 → บันได {sid} → ลาน {XG['site']:+.2f}", level='ffl', units='EXT', zf=XG['floor'],
                       pts=[(round(dr['at'][0] - 0.30, 2), dr['at'][1]), (xw, dr['at'][1]), (xw, ys_), (b_[2], ys_), (b_[0], ys_), (round(b_[0] - 1.0, 2), ys_)]))
    if XG['ramp']:
        rb_ = XG['ramp']['box']; tl_ = XG['ramp']['top']; xr_ = round((rb_[0] + rb_[2]) / 2, 3); yt_ = round((tl_[1] + tl_[3]) / 2, 2); dr = DO_['D02']
        RX.append(dict(id=f"ท{10 + len(RX)}", name=f"D02 → ทางเดิน S2 → ชานพัก + ทางลาด RP1 → ลาน {XG['site']:+.2f}", level='ffl', units='EXT', zf=XG['floor'],
                       pts=[(round(dr['at'][0] - 0.30, 2), dr['at'][1]), (xw, dr['at'][1]), (xw, yt_), (xr_, yt_), (xr_, rb_[3]), (xr_, round(rb_[3] + 1.0, 2))]))
    em_routes = escape_lux(P, EM, ROUTES + RX)
    # R16-E1: normal lighting on the treads / ramp (point method, horizontal E on the walking surface, bulkheads only, normal lumens, MF 0.80):
    # average >= the walkway target, Emin / Eavg >= EXT_UO
    bhu = [dict(e, lm=BH['lm'], g=BH['g']) for e in EM if e.get('kind') == 'EMB']
    ext_norm = []
    def _grid(x0, y0, x1, y1, st=0.25, ins=0.10):
        return [(x_, y_) for x_ in np.arange(x0 + ins, x1 - ins + 1e-6, st) for y_ in np.arange(y0 + ins, y1 - ins + 1e-6, st)]
    zones_ = [(sid, f"บันได {sid} (ลูกนอน + ชานพักล่าง)", [(d_['box'][0], d_['walk'][0], d_['box'][2], d_['walk'][1])]) for sid, d_ in sorted(XG['stairs'].items(), key=lambda kv: kv[1]['box'][1])]
    if XG['ramp']: zones_.append(('RP1', 'ทางลาด RP1 + ชานพักบน/กลาง', [tuple(XG['ramp']['box'][:2]) + (XG['ramp']['box'][2], XG['ramp']['box'][3]), (XG['ramp']['top'][0], XG['ramp']['top'][1], XG['ramp']['top'][2], XG['ramp']['box'][1])]))
    for zid, nm_, bxs in zones_:
        pts_ = [p_ for b_ in bxs for p_ in _grid(*b_)]; Es_ = np.array([pt_lux(bhu, (x_, y_, XG['floor'](x_, y_))) for x_, y_ in pts_])
        A_ = sum((b_[2] - b_[0]) * (b_[3] - b_[1]) for b_ in bxs); n_ = sum(1 for e in EM if e.get('kind') == 'EMB' and e.get('serves') == zid)
        r_ = dict(id=zid, name=nm_, area=round(A_, 1), n_pts=len(Es_), avg=round(float(Es_.mean()), 1), min=round(float(Es_.min()), 1), uo=round(float(Es_.min() / Es_.mean()), 2),
                  target=E['lux_target']['walkway'], uo_req=EXT_UO, n=n_, z=[round(float(min(XG['floor'](*p_) for p_ in pts_)), 2), round(float(max(XG['floor'](*p_) for p_ in pts_)), 2)])
        assert r_['avg'] >= r_['target'] and r_['uo'] >= EXT_UO, ('exterior stair / ramp lighting', r_)
        ext_norm.append(r_)
        rows.append(dict(room='EXT', name=nm_ + ' (จุด)', area=r_['area'], type='BH', lux=r_['target'], n=n_, E=round(r_['avg']), W=n_ * BH['W'], owner='L', level='ffl'))
    for r_ in em_routes: assert r_['avg'] >= ROUTE_LUX['avg'] and r_['min'] >= ROUTE_LUX['min'] and r_['ratio'] <= ROUTE_LUX['ratio'], ('escape route lux', r_)
    # mounting-height table (E-001) + checks: high bays / pendants under the rafters, pendants >= 2.40 above the floor, HVLS strobe / strike clearance
    mtab = {}
    for l in lights:
        if l['z'] is None: continue
        k = (l['type'], l['room']); fz = LEVEL_Z.get(l['level'], 1.0)
        if l['type'] == 'DL' and l['room'] in rooms:      # R24-A1: one row per local ceiling zone (R03 C1 +4.20 / ribbon soffit +4.00)
            l['cz'] = next((t_ for pg_, z_, t_ in ceil_zones(P, rooms[l['room']]) if pg_.buffer(1e-6).contains(Point(l['at']))), '')
            k = (l['type'], l['room'], l['z'])
        if l['type'] in ('HB', 'PD'):
            ru = roof_under(P, l['at'][0], l['at'][1])            # HB: body below the rafter flange; PD: hung between rafters from the purlins (rafter top) with >= 0.40 m drop
            assert (l['z'] <= ru - 0.10) if l['type'] == 'HB' else (l['z'] <= roof_under(P, l['at'][0], l['at'][1], top=True) - 0.40), (l, ru); l['roof_under'] = ru
        v = mtab.setdefault(k, dict(type=l['type'], room=l['room'], level=l['level'], z=l['z'], above=0.0, n=0, roof_under=[], cz=l.get('cz', '')))
        v['n'] += 1; v['z'] = min(v['z'], l['z']); v['above'] = round(v['z'] - fz, 2)
        if 'roof_under' in l: v['roof_under'].append(l['roof_under'])
    for v in mtab.values(): v['roof_under'] = min(v['roof_under']) if v['roof_under'] else None
    assert all(v['above'] >= PD_ABOVE for v in mtab.values() if v['type'] == 'PD')
    assert all(v['z'] <= HB_LO for v in mtab.values() if v['type'] == 'HB' and v['room'] == 'R12')
    hv = next(o for o in E['other_loads'] if o['id'] == 'HVLS')
    hv_d = min(math.hypot(l['at'][0] - hv['at'][0], l['at'][1] - hv['at'][1]) for l in lights if l['type'] == 'HB' and l['level'] == 'ffl')
    deck_r = Polygon(rooms['R31']['poly']).distance(Point(hv['at']))
    hvls = dict(at=hv['at'], r=HVLS['r'], z=HVLS['z'], hb_min=round(hv_d, 2), hb_req=HVLS['r'] + HVLS['clear'], deck_gap=round(deck_r - HVLS['r'], 2), above_deck=round(HVLS['z'] - LEVEL_Z['deck'], 2), roof_under=roof_under(P, *hv['at']))
    assert hvls['hb_min'] >= hvls['hb_req'] and hvls['above_deck'] >= 3.05 and HVLS['z'] < hvls['roof_under'] - 1.0, hvls
    ORD = ['HB', 'PD', 'SF', 'FL', 'DL', 'DLX', 'RP']
    mounts = sorted(mtab.values(), key=lambda v: (ORD.index(v['type']) if v['type'] in ORD else 9, v['room']))
    MW = {'EM': 'ผนัง/เสา', 'EMP': 'แขวนก้านจากแป', 'EMH': 'ข้าง high bay', 'EMB': 'เสาแนว A (= BH)', 'DLE': 'ใน DLX ท้องริบบิ้น'}
    for lv in ('ffl', 'mezz', 'deck'):            # EM rows grouped by level / kind / underside (R12-E03: level = unit underside, top shown in 'where')
        for kd in ('EM', 'EMP', 'EMH', 'EMB', 'DLE'):
            for z_ in sorted({e['z'] for e in EM if e['level'] == lv and e['kind'] == kd}, reverse=True):
                g_ = [e for e in EM if e['level'] == lv and e['kind'] == kd and e['z'] == z_]; rms = sorted({e['room'] for e in g_ if e['ceil']})
                op_ = any(not e['ceil'] for e in g_)
                mounts.append(dict(type=kd, room=lv, level=lv, z=z_, above=round(z_ - LEVEL_Z[lv], 2), n=len(g_), roof_under=None, top=max(e['zt'] for e in g_),
                                   where=('' if kd == 'EM' else MW[kd] + ' ') + 'บน ' + f"{max(e['zt'] for e in g_):+.2f}" + (' ' + ' / '.join((['ไม่มีฝ้า'] if op_ else []) + ([('ใต้ฝ้า ' + ' '.join(rms))] if rms else [])) if kd == 'EM' else '')))
    MX = {'wall': 'ติดผนัง', 'ceiling': 'แนบฝ้า', 'post': 'เสาบนราวกันตก', 'pd': 'แขวนก้านจากแป'}
    for e in EX:
        if e['door']: mounts.append(dict(type='EX', room=e['door'], level='ffl', z=e['zb'], above=round(e['zb'] - 1.0, 2), n=1, roof_under=None, top=e['zt'],
                                         where=(f"แนบ{'ท้องริบบิ้น' if e.get('cz') == 'rib' else 'ฝ้า'} {e['room']} สูง {e['h']:.2f}") if e['mount'] == 'ceiling' else (f"ผิวในหัววงกบ (หัววงกบ {e['zt']:+.2f} ใต้ริบบิ้น) สูง {e['h']:.2f}" if e.get('frame') else f"เหนือวงกบ สูง {e['h']:.2f}")))
    for lv in ('ffl', 'mezz', 'deck'):
        for z_, mt_ in sorted({(e['zb'], e['mount']) for e in EX if not e['door'] and e['level'] == lv}, reverse=True):
            g_ = [e for e in EX if not e['door'] and e['level'] == lv and e['zb'] == z_ and e['mount'] == mt_]; rms = sorted({e['room'] for e in g_ if e['ceil']})
            mounts.append(dict(type='EX', room='ลูกศร', level=lv, z=z_, above=round(z_ - LEVEL_Z[lv], 2), n=len(g_), roof_under=None, top=max(e['zt'] for e in g_),
                               where=f"{MX[mt_]} {' '.join(rms) if mt_ == 'ceiling' else ''} สูง {g_[0]['h']:.2f}".replace('  ', ' ')))
    # max distance check: every point of the GF to the nearest extinguisher (straight line, conservative proxy)
    gf = [Polygon(rooms[r]['poly']) for r in rooms if rooms[r]['level'] == 'ffl']
    from shapely.ops import unary_union
    U = unary_union(gf); worst = 0
    for x in np.arange(U.bounds[0], U.bounds[2], 1.0):
        for y in np.arange(U.bounds[1], U.bounds[3], 1.0):
            if U.contains(Point(x, y)): worst = max(worst, min(math.hypot(x - f['at'][0], y - f['at'][1]) for f in FE if f['level'] == 'ffl' and f['kind'].startswith('ABC')))
    # outlets (counts from the BOQ)
    oc = E['outlets']; outlets = []
    DB_AT = [[8.1, 89.6], [12.81, 86.4], [16.71, 109.0], [16.71, DBACG_Y], [16.71, 114.5], [6.6, 89.1]]       # DB / MDB fronts: no outlet within 1.0 m (CP-L: in R05, fixed outlet)
    AV_DB = [[d[0] - 1.0, d[1] - 1.0, d[0] + 1.0, d[1] + 1.0] for d in DB_AT]
    AV_CW = [[cw1['a'][0] - 2.0, 67.5, 17.5, cw1['b'][1] + 0.7],                          # CW1 face + base: outlets at y >= 78.0
             [cw2['a'][0] - 1.0, 67.5, cw2['b'][0] + 1.0, cw2['a'][1] + 0.5]]                            # behind / at the foot of CW2
    # R27-E1: GF wall outlets (+0.30) only on solid faces: W1 / W2 partitions (project.yaml) + envelope inner faces (back wall, gables). G1 / G2 glass
    # and open room boundaries (grid-4 R01 / R03, R04 mouth into R12) are not a face (same rule as the EM units, R12-E02 / R13-E03). Kept clear of the
    # SP1 / SP2 footprints + 0.3 m and the door leaves (opening width + 0.15 each side, 0.30 each side of the wall line).
    xb_ = max(max(c[0] for c in r['poly']) for r in P['rooms'] if r['level'] == 'ffl')
    yg_ = (min(min(c[1] for c in r['poly']) for r in P['rooms'] if r['level'] == 'ffl'), max(max(c[1] for c in r['poly']) for r in P['rooms'] if r['level'] == 'ffl'))
    xg_ = min(min(c[0] for c in r['poly']) for r in P['rooms'] if r['level'] == 'ffl')
    SOLID = unary_union([LineString([w['a'], w['b']]) for w in P['walls'] if w['type'] not in ('G1', 'G2')] +
                        [LineString([(xb_, yg_[0]), (xb_, yg_[1])]), LineString([(xg_, yg_[0]), (xb_, yg_[0])]), LineString([(xg_, yg_[1]), (xb_, yg_[1])])])
    STAIR_KO = unary_union([Point(*sp['centre']).buffer(sp['r'] + 0.3, 64) for sp in P['stairs'] if 'centre' in sp and sp['from'] == 'ffl'])
    def _door_box(o):
        w_ = next(w for w in P['walls'] if w['id'] == o['wall']); hz = abs(w_['a'][1] - w_['b'][1]) < 1e-6; h_ = o['w'] / 2 + 0.15
        return sbox(o['at'][0] - 0.30, o['at'][1] - h_, o['at'][0] + 0.30, o['at'][1] + h_) if not hz else sbox(o['at'][0] - h_, o['at'][1] - 0.30, o['at'][0] + h_, o['at'][1] + 0.30)
    DOOR_KO = unary_union([_door_box(o) for o in P['openings'] if o.get('wall')])
    KO = unary_union([STAIR_KO, DOOR_KO])
    # R27-E3: mezzanine R21. The W1 / W2 / G2 partitions stop at the mezz beams (+3.66) and every R21 edge except wall B is an open slab edge with
    # guard GR1 (grid 4, x 6.27 / 2.10 bridge, y 95.55 / 97.45 grid 5, x 10.66 and the F4 edge y 101.95): the only solid face above +4.20 is the
    # envelope (wall B x 16.81; the gables y 68.10 / 117.08 do not reach R21). Wall outlets on wall B (clear of the C008 / C010 column flanges and the
    # wall-B EM units), the rest as poke-through floor boxes FB in the composite slab (100 mm concrete on 50-55 mm metal deck, A-102 ข้อ 2 / S-401)
    # over the R04 corridor ceiling void (fed from below: no toilet ceiling void, R10-E03), mid-bay between the joists / beams.
    SOLID_LV = {'ffl': SOLID, 'mezz': unary_union([LineString([(xb_, yg_[0]), (xb_, yg_[1])]), LineString([(xg_, yg_[0]), (xb_, yg_[0])]), LineString([(xg_, yg_[1]), (xb_, yg_[1])])])}
    KO_LV = {'ffl': KO, 'mezz': unary_union([Point(*sp['centre']).buffer(sp['r'] + 0.3, 64) for sp in P['stairs'] if 'centre' in sp] +
                                            [sbox(2.10, 95.55, 4.50, 97.45)])}              # SP1 / SP2 footprints + 0.3, SP2 arrival landing on the bridge
    MZ_COLS = [(m['id'], m['p0'][1], P['layout']['sections'][m['sec']]['b'] / 2000) for m in P['layout']['members']
               if (m.get('grp', '').startswith('MF_') and 'COL' in m.get('grp', '')) and m['p0'][0] > 16.0 and 88.0 <= m['p0'][1] <= 102.5]
    AV_MZ = [[xb_ - 0.60, y_ - h_ - 0.30, xb_ + 0.10, y_ + h_ + 0.30] for _, y_, h_ in MZ_COLS] + \
            [[e_['at'][0] - 0.30, e_['at'][1] - 0.50, xb_ + 0.10, e_['at'][1] + 0.50] for e_ in EM if e_['level'] == 'mezz' and e_.get('mount') == 'wall']
    N_MZ_W = 3
    FB_AT = [(9.60, 90.05), (9.60, 93.25), (9.60, 95.95)]        # R04 corridor bay x 8.61-10.61 centre, mid-way between the CM beams y 88.45 / 91.67 / 94.85 / 97.45
    for p in perim_points(rooms['R01']['poly'], oc['climb']['n'], skip_x=-1.97, avoid=AV_CW + AV_DB, solid=SOLID, keep_out=KO): outlets.append(dict(at=list(p), room='R01', owner='G', level='ffl'))
    for p in perim_points(rooms['R12']['poly'], oc['edge']['n'], skip_x=-1.97, avoid=AV_DB, solid=SOLID, keep_out=KO): outlets.append(dict(at=list(p), room='R12', owner='L', level='ffl'))
    common = [('R03', 4), ('R04', 2), ('R05', 1), ('R06', 1), ('R08', 3), ('R21', 6)]
    # R15-E2: the two small service rooms take fixed outlets (perimeter spreading put R05's at the door corner outside the room and R06's on the
    # R06 / R07 wall): R05 on the south wall clear of the MDB / DB-L / CP-L faces and their working spaces' bodies, R06 on W1-04 mid-room
    FIXED_OUT = {'R05': [(7.75, 88.65)], 'R06': [(6.46, 90.38)]}
    for rid, k in common:
        if rid in FIXED_OUT:
            for p in FIXED_OUT[rid][:k]: assert Polygon(rooms[rid]['poly']).contains(Point(*p)); outlets.append(dict(at=list(p), room=rid, owner='L', level='ffl'))
            continue
        if rid == 'R21':                                         # R27-E3: wall B + floor boxes (see above)
            assert k == N_MZ_W + len(FB_AT), ('R21 outlet split', k)
            for p in perim_points(rooms[rid]['poly'], N_MZ_W, avoid=AV_MZ, solid=SOLID_LV['mezz'], keep_out=KO_LV['mezz']):
                outlets.append(dict(at=list(p), room=rid, owner='L', level='mezz', mount='wall'))
            for i_, p in enumerate(FB_AT): outlets.append(dict(at=list(p), room=rid, owner='L', level='mezz', mount='floor', tag=f'FB{i_ + 1}'))
            continue
        gf_ = rooms[rid]['level'] == 'ffl'
        for p in perim_points(rooms[rid]['poly'], k, skip_x=-1.97, avoid=AV_DB if rid not in ('R05',) else (), solid=SOLID if gf_ else None, keep_out=KO if gf_ else None):
            outlets.append(dict(at=list(p), room=rid, owner='L', level=rooms[rid]['level']))
    for rid, k in [('R01', oc['climb']['n']), ('R12', oc['edge']['n'])] + common:
        assert sum(1 for o in outlets if o['room'] == rid) == k, ('outlet count', rid, k)
    mz_rt = [LineString(r_['pts']) for r_ in ROUTES if r_['level'] == 'mezz']
    CMB = [m for m in P['layout']['members'] if m.get('grp', '').startswith(('CM_', 'BR_')) and abs(m['p0'][2] - m['p1'][2]) < 0.05 and 3.5 < m['p0'][2] < 4.2]
    for o in outlets:
        if o['room'] == 'R01': assert not (cw1['a'][1] - 0.7 < o['at'][1] < cw1['b'][1] + 0.7 and o['at'][0] > 15.0), o
        assert Polygon(rooms[o['room']]['poly']).contains(Point(*o['at'])), ('R27-E2 outlet outside its room', o)
        o.setdefault('mount', 'wall')
        assert not KO_LV[o['level']].contains(Point(*o['at'])), ('R27-E1/E3 outlet on a stair footprint / landing / door leaf', o)
        if o['mount'] == 'wall':                                  # R27-E1 (GF) / R27-E3 (all levels): every wall outlet within 0.30 of a solid face
            o['face'] = round(SOLID_LV[o['level']].distance(Point(*o['at'])), 2)
            assert o['face'] <= 0.30, ('R27-E1/E3 wall outlet not on a solid face', o)
            if o['level'] == 'mezz':
                assert all(abs(o['at'][1] - y_) >= h_ + 0.30 - 1e-6 for _, y_, h_ in MZ_COLS), ('R27-E3 wall outlet on a column flange', o)
        else:                                                     # R27-E3 floor box: >= 0.60 from every open slab edge (guard), off the escape-route
            pt_ = Point(*o['at']); pg_ = Polygon(rooms[o['room']]['poly'])        # centre lines, mid-bay (>= 0.15 from every CM / BR flange), over a non-wet GF room
            o['edge'] = round(pg_.exterior.distance(pt_), 2); assert o['edge'] >= 0.60, ('R27-E3 floor box at the slab edge', o)
            o['route_clr'] = round(min(l_.distance(pt_) for l_ in mz_rt), 2); assert o['route_clr'] >= 0.50, ('R27-E3 floor box on an escape route', o)
            o['steel_clr'] = round(min(LineString([m['p0'][:2], m['p1'][:2]]).distance(pt_) - P['layout']['sections'][m['sec']]['b'] / 2000 for m in CMB), 2)
            assert o['steel_clr'] >= 0.15, ('R27-E3 floor box core over a beam / joist flange', o)
            below = room_at(P, o['at'], 'ffl'); o['below'] = below['id'] if below else None
            assert below and below['id'] not in TOILETS and room_ceil(below), ('R27-E3 floor box not over a dry room with a ceiling void', o, o['below'])
    assert sum(k for _, k in common) == oc['common']['n']
    # ---- circuits
    circuits = []
    def add(db, desc, kw, phase, owner, n=0, kind='L', pts=None, rise=3.0, room=None):
        circuits.append(dict(db=db, desc=desc, kw=round(kw, 3), phase=phase, owner=owner, n=n, kind=kind, pts=[list(p) for p in (pts or [])], rise=rise, room=room))
    by = {}
    for l in lights: by.setdefault((l['room'], l['type']), []).append(l)
    DBMAP = {'G': 'DB-G', 'E': 'DB-E', 'L': 'DB-L'}
    CTRL = {'CT': 'CT ตู้', 'PC': 'PC ตู้', 'SW': 'สวิตช์ห้อง'}
    def ctrl_of(rid, t):   # CT = contactor + 24 h timer + auto/off/manual selector in the DB; PC = photocell + timer; SW = room switch at the door
        return 'SW' if t == 'RP' else 'CT' if (t in ('HB', 'SF', 'FL') or rid in ('R03', 'R04')) else 'PC' if t == 'DLX' else 'SW'
    for (rid, t), ls in sorted(by.items()):
        W = FX[t]['W']; per = max(1, int(1500 // W)); own = ls[0]['owner']
        db = DBMAP[own] if rid not in ('R21',) else 'DB-L'
        nck = math.ceil(len(ls) / per); per = math.ceil(len(ls) / nck)        # balanced groups, each <= 1.5 kW
        for i in range(0, len(ls), per):
            grp = ls[i:i + per]
            add(db, f"แสงสว่าง {rid} {t} x{len(grp)} ({CTRL[ctrl_of(rid, t)]})", len(grp) * W / 1000, 1, own, len(grp), 'L', [g['at'] for g in grp], max((g['z'] or 4.0) for g in grp) - 1.0, room=rid)
            for g in grp: g['ckt'] = len(circuits)
            circuits[-1]['ctrl'] = ctrl_of(rid, t)
    # R16-E1: the exit-discharge bulkheads are also the normal stair / ramp lights: lamp on L1 L-sw (photocell + time switch, PC), battery on L1 L-perm
    c_x = next(c for c in circuits if c.get('room') == 'EXT' and c['kind'] == 'L'); i_x = circuits.index(c_x) + 1
    for e in EM:
        if e.get('kind') != 'EMB': continue
        lights.append(dict(type='BH', at=list(e['at']), room='EXT', level='ffl', owner='L', z=e['z'], ckt=i_x, nrm=e['nrm'], col=e['col'], serves=e['serves']))
        c_x['kw'] = round(c_x['kw'] + BH['W'] / 1000, 3); c_x['n'] += 1; c_x['pts'].append(list(e['at']))
    c_x['desc'] = f"แสงสว่าง EXT DLX x{sum(1 for l in lights if l['room'] == 'EXT' and l['type'] == 'DLX')} + BH x{sum(1 for l in lights if l['type'] == 'BH')} บันได/ทางลาด (PC ตู้)"
    # room switches (+1.20, latch side, 0.20 m from the door frame) for SW circuits; CT / PC groups have no room switch
    switches = []
    fixed = {'R21': (5.0, 97.2), 'RP': (2.9, 93.7)}     # R21: at the SP2 arrival; RP: tenant counter
    for (rid, t), ls in sorted(by.items()):
        if ctrl_of(rid, t) != 'SW': continue
        ck = sorted({l['ckt'] for l in ls}); pg = Polygon(rooms[rid]['poly']) if rid in rooms else None; at = None
        if t == 'RP': at = fixed['RP']
        elif rid == 'R21': at = fixed['R21']
        elif rid == 'R01': at = (10.2, 68.35)                    # void behind CW2: switch at its east opening
        else:
            for o in P['openings']:
                if o['tag'] in ('D01', 'D02'): continue
                for nv in ((0.3, 0), (-0.3, 0), (0, 0.3), (0, -0.3)):
                    if not pg.contains(Point(o['at'][0] + nv[0], o['at'][1] + nv[1])): continue
                    al = np.array([nv[1], nv[0]]) / 0.3
                    for sg in (1, -1):
                        q = np.array(o['at']) + np.array(nv) * 0.5 + sg * al * (o['w'] / 2 + 0.20)
                        if pg.buffer(-0.05).contains(Point(*q)): at = (round(float(q[0]), 2), round(float(q[1]), 2)); break
                    if not at:      # room too narrow beside the door: switch outside on the corridor side of the same wall
                        q = np.array(o['at']) - np.array(nv) * 0.5 + al * (o['w'] / 2 + 0.20); at = (round(float(q[0]), 2), round(float(q[1]), 2))
                    if at: break
                if at: break
        assert at, rid
        switches.append(dict(room=rid, type=t, at=list(at), level=ls[0]['level'], ckts=ck))
    # emergency / exit units: charged from the unswitched live of the nearest lighting circuit on the same level, so a local trip turns them on.
    # R13-E01: every lighting circuit that feeds EM / EX units is switched (CT contactor or room switch), so it is run as THW 3 x 2.5 + G:
    # L-sw (through the contactor / switch) + L-perm (tapped on the MCB load side AHEAD of the contactor / switch, never switched) + N. The EM / EX
    # units take L-perm (charge + mains sensing); the circuit MCB tripping or a supply failure drops L-perm and the units light; the time switch /
    # room switch only drops L-sw.
    # R14-E7: a unit is monitored by the lighting circuit of the room it stands in (room_at: inside first, then 0.3 m buffer) so a local trip of that
    # room's circuit lights it; only a unit with no lit circuit in its own room falls back to the rooms within 0.3 m / the level. R14-E1: the deck
    # exit sign (on guard post HP007) is fed from G5 (SF row under the deck, 3-wire), the SF in the joist bay of the post: EMT up the post (route_desc)
    def _ok(l): return l.get('ckt') and l['room'] != 'EXT' and not (l['room'] == 'R01' and l['type'] == 'DL')      # never the exterior (photocell) circuit
    for e in EM + EX:
        q_ = e['at']
        if e.get('feed'):
            cand = [l for l in lights if _ok(l) and [l['room'], l['type']] == list(e['feed'])]
            hp_ = min((m for m in P['layout']['members'] if m.get('grp') == 'MISC_HP' and abs(m['p0'][2] - LEVEL_Z[e['level']]) < 0.5),
                      key=lambda m: math.hypot(m['p0'][0] - e['at'][0], m['p0'][1] - e['at'][1]))
            e['post'] = hp_['id']; q_ = [hp_['p0'][0], hp_['p0'][1]]
            m_bd = min((m for m in P['layout']['members'] if m.get('grp') == 'BD_G'), key=lambda m: LineString([m['p0'][:2], m['p1'][:2]]).distance(Point(q_)))
            bay = max(j for j in joists if j <= q_[0]), min(j for j in joists if j > q_[0])
            cand = [l for l in cand if bay[0] < l['at'][0] < bay[1]] or cand
        else:
            cand = [l for l in lights if _ok(l) and l['room'] == e['room'] and l['level'] == e['level']]
            if e['room'] == 'EXT': cand = [l for l in lights if l['room'] == 'EXT' and l['type'] == 'DLX' and l.get('ckt')]    # R16-E1: L1 L-perm (3-wire)
            if not cand:
                inroom = [rid for rid, r in rooms.items() if r['level'] == e['level'] and Polygon(r['poly']).buffer(0.3).contains(Point(*e['at']))]
                cand = [l for l in lights if _ok(l) and l['room'] in inroom] or [l for l in lights if l['level'] == e['level'] and _ok(l)]
        l = min(cand, key=lambda l: abs(l['at'][0] - q_[0]) + abs(l['at'][1] - q_[1]))
        c = circuits[l['ckt'] - 1]; c['kw'] = round(c['kw'] + (EMF[e['kind']]['W'] / 1000 if e['kind'] in EMF else 0.003), 3); c['pts'].append(list(e['at'])); e['ckt'] = l['ckt']
        c['em'] = c.get('em', 0) + 1; c['rise'] = round(max(c['rise'], e.get('zt', e['z']) - LEVEL_Z['ffl']), 2)       # route rise to the highest unit
        if e.get('feed'):
            zs_ = round(m_bd['p0'][2] - P['layout']['sections'][m_bd['sec']]['h'] / 2000.0 - 0.035, 2)            # under the deck-edge girder bottom flange
            r3 = [(l['at'][0], l['at'][1], round(l['z'] + 0.25, 2)), (q_[0], l['at'][1], round(l['z'] + 0.25, 2)), (q_[0], l['at'][1], zs_), (q_[0], round(q_[1] + 0.15, 2), zs_),
                  (q_[0], round(q_[1] + 0.15, 2), e['zb'])]
            e['route3'] = [list(p_) for p_ in r3]; e['route'] = plan2(r3); e['feed_from'] = list(l['at']); e['route_L'] = len3(r3)
            e['route_desc'] = (f"EMT ½\" จากกล่องต่อสายข้างโคม SF x {l['at'][0]:.2f} (ท้องพื้นลาน ช่องตงเดียวกับเสา) ไป x {q_[0]:.2f} ลงอ้อมใต้ปีกล่างคานขอบลาน {m_bd['id']} ({zs_:+.2f}) "
                               f"ขึ้นผิวนอกคานและเสาราว {e['post']} / เสาต่อ GR1-DS ถึงป้าย {e['zb']:+.2f} รัด @ 0.50 ไม่เจาะคาน/เสา ยาว ≈ {len3(r3):.1f} ม.")
    ob = {}
    for o in outlets: ob.setdefault((o['owner'], o['room']), []).append(o)
    for (own, rid), os_ in sorted(ob.items()):
        for i in range(0, len(os_), 8):
            grp = os_[i:i + 8]
            add(DBMAP[own] if rid != 'R12' else 'DB-E', f"เต้ารับ {rid} x{len(grp)}", len(grp) * 0.18, 1, own, len(grp), 'R', [g['at'] for g in grp], 3.0 + LEVEL_Z.get(grp[0]['level'], 1.0) - 1.0, room=rid)
            for g in grp: g['ckt'] = len(circuits)
    # R27-E3: R21 outlet circuit as drawn 3D routes (clash3d + length). Wall branch: DB-L top -> x 7.90 south at +3.25 (feeder level) through W1-18 (below the CM_K1
    # soffit +3.46) -> R01 lane y 87.83 +4.10 (between the F2 / F4 lanes) over the W2-01 head -> riser x 14.10 (east of the F3 / F4 risers) to +6.40
    # -> north over the grid-4 mezz edge (above guard + 0.30) -> y 89.10 east to wall B x 16.50 (in front of the wall-plane rods) -> drop on the
    # wall-B girts to +4.50 -> surface EMT along wall B at +4.50 (outlet boxes +0.30 above the mezz floor), stepping round the C010 flange x 16.35.
    # Floor-box branch: DB-L top -> x 8.30 east through W1-05 into the R04 corridor ceiling void at +3.36 (C1 +3.20, under the SN duct / vent +3.40 and the CM beam soffits
    # +3.46) -> north on x 9.60 -> FB1-FB3 poke-through risers to the mezz floor +4.20.
    c21 = next(c for c in circuits if c['kind'] == 'R' and c.get('room') == 'R21')
    W_ = sorted([o for o in outlets if o['room'] == 'R21' and o['mount'] == 'wall'], key=lambda o: o['at'][1])
    F_ = sorted([o for o in outlets if o['room'] == 'R21' and o['mount'] == 'floor'], key=lambda o: o['at'][1])
    ZJ, ZW, ZH, ZV, YD, XR = 3.25, 4.10, 6.40, 3.36, 89.10, 14.10      # ZV: between W-R07 (top +3.324) and the D-R07 / V-col (+3.40) in the R04 void
    zw_ = round(LEVEL_Z['mezz'] + 0.30, 2)
    w3d = [(8.10, 89.60, 2.90), (7.90, 89.60, 2.90), (7.90, 89.60, ZJ), (7.90, 87.83, ZJ), (7.90, 87.83, ZW), (XR, 87.83, ZW), (XR, 87.83, ZH), (XR, YD, ZH), (16.50, YD, ZH), (16.50, YD, zw_)]
    c10 = next(((y_, h_) for nm_, y_, h_ in MZ_COLS if y_ > YD and y_ < W_[-1]['at'][1]), None)
    tail = [(16.50, YD, zw_), (W_[0]['at'][0], YD, zw_)]
    if c10: tail += [(W_[0]['at'][0], c10[0] - c10[1] - 0.10, zw_), (16.35, c10[0] - c10[1] - 0.10, zw_), (16.35, c10[0] + c10[1] + 0.10, zw_), (W_[0]['at'][0], c10[0] + c10[1] + 0.10, zw_)]
    tail += [(W_[-1]['at'][0], W_[-1]['at'][1], zw_)]
    fb3d = [(8.10, 89.60, 2.90), (8.30, 89.60, 2.90), (8.30, 89.60, ZV), (F_[0]['at'][0], 89.60, ZV), (F_[-1]['at'][0], F_[-1]['at'][1], ZV), (F_[-1]['at'][0], F_[-1]['at'][1], LEVEL_Z['mezz'])]
    tees = [round(LEVEL_Z['mezz'] - ZV, 2)] * (len(F_) - 1)
    c21.update(route3=[list(p_) for p_ in w3d], tail=[list(p_) for p_ in tail], tail_L=len3(tail), route3_fb=[list(p_) for p_ in fb3d],
               mz=dict(n_wall=len(W_), n_fb=len(F_), zw=zw_, drop=[16.50, YD], riser_x=XR, zh=ZH, zv=ZV, xfb=F_[0]['at'][0],
                       L_w=round(len3(w3d) + len3(tail), 1), L_fb=round(len3(fb3d) + sum(tees), 1)))
    c21['mz']['L_emt'] = round(c21['mz']['L_w'] + c21['mz']['L_fb'], 1)
    loads = []
    snp = os.path.join(proj.CD, 'calc', 'SN_calc.json')
    SNc = json.load(open(snp)) if os.path.exists(snp) else None
    # ---- toilet exhaust fans EF (6, one per toilet zone): 10 ACH of the zone volume (h 2.22) [ASSUMED rule, MR 39 opening-less toilets],
    #      fan size from EF_SIZES (duct <= 3 m to wall B / roof cowl), on the DB-L contactor + time switch (opening hours, CT)
    #      R10-E03: the toilet ceiling void (+3.22 to the CM_K1 soffit +3.46) takes only the water + air pipes (SN-101 section 2): R09 R10 R11
    #      fans are through-wall fans on wall B (centre +2.95, below the ceiling, louvre + backdraft shutter outside); R07 (no outside wall) has a
    #      low-profile ceiling fan (body <= 0.20 m, between the CM_K1 beams) + Ø 100 duct to wall B on the SN 'D-R07' route, checked for pressure.
    WALLB = 16.75                                  # R11-A02: wet-room lining W4 face x 16.75; wall-fan openings 0.30 x 0.30 centre +2.95
    EF_AT = [('R07', (8.10, 91.30), 2.20 * 2.25, 'C'), ('R09', (WALLB, 90.95), 6.10 * 3.20, 'W'), ('R09', (WALLB, 94.30), 6.10 * 3.10, 'W'),
             ('R10', (WALLB, 96.20), 6.10 * 3.00, 'W'), ('R10', (WALLB, 99.80), 6.10 * 4.00, 'W'), ('R11', (WALLB, 106.30), 4.15 * 6.45, 'W')]
    EF_SIZES = [(150, 0.025), (250, 0.035), (350, 0.045), (450, 0.06), (600, 0.08)]     # fan m3/h at 50 Pa, motor kW [ASSUMED catalogue range]
    ef = []
    snp_ = os.path.join(proj.CD, 'calc', 'SN_calc.json'); SNc_ = json.load(open(snp_)) if os.path.exists(snp_) else None
    CS_ = {c_['id']: c_ for c_ in SNc_['ceiling']['services']} if SNc_ and 'ceiling' in SNc_ else {}
    for rid, p, A_, mt in EF_AT:
        assert Polygon(rooms[rid]['poly']).buffer(-0.2 if mt == 'C' else -0.05).contains(Point(p)), (rid, p)
        dl = min(math.hypot(l['at'][0] - p[0], l['at'][1] - p[1]) for l in lights if l['room'] == rid)
        q_req = round(A_ * rooms[rid]['h'] * 10, 0); assert dl >= 0.5, (rid, dl)
        q_, kw_ = next(f_ for f_ in EF_SIZES if f_[0] >= q_req)
        e_ = dict(room=rid, at=list(p), A=round(A_, 1), q_req=q_req, q=q_, kw=kw_, d_light=round(dl, 2), mount='wall' if mt == 'W' else 'ceiling', z=2.95 if mt == 'W' else None)
        if mt == 'C' and 'D-R07' in CS_:            # duct pressure at q_req: Darcy f 0.025 + entry 0.5 + 1 bend 0.3 + wall hood / backdraft 1.5
            r_ = CS_['D-R07']['route']; Ld = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(r_[:-1], r_[1:])) + 0.3
            v_ = q_req / 3600 / (math.pi * 0.1 ** 2 / 4); pv = 0.6 * v_ ** 2; dp = 0.025 * Ld / 0.1 * pv + 2.3 * pv
            for w_ in CS_.values():                 # fan body 0.25 x 0.25 not under a water pipe (body top +3.45 > water underside)
                if w_['kind'] == 'water': assert LineString(w_['route']).distance(Point(p)) >= 0.125 + 0.05, ('EF under water pipe', w_['id'])
            assert dp <= 50.0, dp
            e_.update(duct=dict(L=round(Ld, 1), v=round(v_, 2), dp=round(dp, 1), route=r_, body_h=0.20, z=CS_['D-R07']['z']))
        ef.append(e_)
    # toilet downlights (recess <= 0.07 m, top about +3.29) never under a water pipe of the ceiling routes (water underside +3.255)
    dl_w = []
    for l in lights:
        if l['type'] != 'DL' or l['room'] not in ('R04', 'R06', 'R07', 'R09', 'R10', 'R11'): continue
        for w_ in CS_.values():
            if w_['kind'] == 'water': dl_w.append(LineString(w_['route']).distance(Point(l['at'])))
    dl_water = round(min(dl_w), 2) if dl_w else None
    assert dl_water is None or dl_water >= 0.15, dl_water
    # ---- Edge ceiling fans CF (6, tenant L): on the R12 floor grid, >= 1.0 m (plan) from every R12 high bay, clear of the stairs; one speed
    #      regulator each, 6-gang plate inside D02 (+1.20)
    pg12 = Polygon(rooms['R12']['poly']); hb12 = [l['at'] for l in lights if l['room'] == 'R12']
    holes12 = [(st['centre'], st['r'] + 0.6) for st in P['stairs'] if 'centre' in st]
    cand = [(round(x_, 2), round(y_, 2)) for x_ in np.arange(-1.0, 16.0, 0.25) for y_ in np.arange(98.0, 117.0, 0.25)
            if pg12.buffer(-1.2).contains(Point(x_, y_)) and min(math.hypot(x_ - h[0], y_ - h[1]) for h in hb12) >= 1.0
            and all(math.hypot(x_ - c[0], y_ - c[1]) > rr for c, rr in holes12)]
    cf = [min(cand, key=lambda c: math.hypot(c[0] - 4.3, c[1] - 104.0))]
    while len(cf) < 6: cf.append(max(cand, key=lambda c: min(math.hypot(c[0] - f[0], c[1] - f[1]) for f in cf)))
    cf_sw = [-1.62, 113.05]
    # ---- accessible toilet R07 emergency call (A-401): pull cord + reset in R07, light + sounder over D05 (R04 side), repeater at the counter,
    #      24 V DC control unit with battery above the R07 ceiling, fed from the unswitched live of the R07 lighting circuit (fused 3 A)
    d05 = next(o for o in P['openings'] if o['tag'] == 'D05')['at']
    acall = dict(cu=[8.20, 92.55], pull=[6.45, 92.45], reset=[8.30, 92.00], h=dict(button=0.45, pull=0.10, reset=0.90), over=[round(d05[0] + 0.45, 2), round(d05[1] - 0.75, 2)], rep=[3.40, 94.20], kw=0.015,
                 cable='สาย 24 V 2C x 1.0 ตร.มม. ใน EMT 1/2"')
    acall['routes'] = [[acall['cu'], [6.45, 91.30], acall['pull']], [acall['cu'], [8.30, 91.30], acall['reset']], [acall['cu'], [acall['cu'][0], acall['over'][1]], acall['over']],
                       [acall['cu'], [acall['cu'][0], 90.95], [5.90, 90.95], [5.90, acall['rep'][1]], acall['rep']]]
    acall['L'] = round(sum(sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(r[:-1], r[1:])) for r in acall['routes']) + 4 * 2.5, 1)    # + drops 2.5 m each
    # ---- outdoor services behind wall B (PC-1, effluent pump, blower) + septic alarm panel AP-1 in R03 (R11-E03) (battery backed, 24 V):
    #      clear of the septic excavation (SN slab + 0.60 m working space), the water tanks and the AC pads
    # R11-E03: AP-1 moved from R08 to the R03 face of wall W1 behind the reception counter (staffed in opening hours; R08 has no route out that avoids
    # the toilet / corridor ceiling voids): signal conduit up the W1 face, above the R03 ceiling (open to the roof, no mezz there) to grid 4, then with
    # (R24-A1: above the R03 C1 +4.20 at +4.35, a ceiling-void check is in the R03 note on E-301)
    # the rest of the bundle in R01 / R02 and down wall B outside
    al = dict(at=[6.12, 93.40], kw=0.02, desc='แผงเตือน AP-1 24 V DC แบตเตอรี่สำรอง 24 ชม. ไฟกะพริบ + เสียง 2 จุด (ระดับสูงบ่อสูบ / ลมต่ำ blower) + ปุ่มรับทราบ', room='R03', z=1.50)
    if SNc:
        st_ = SNc['septic']; sx_, sy_ = st_['at']; pj_ = st_['flotation']['slab']['proj']
        exc = sbox(*st_['exc'])                    # R11-E07: the drawn dig rectangle (SN calc: tank slab + sump + 0.60 working space), same on SN-102 / E-301
        sump = [sx_ + 1.5 + 0.45, st_['ic']['at'][1]]; blw = st_['blower'].get('at', [sx_ + 2.3, sy_ - 2.2])
        tk = SNc['tank']; tanks_w = [Point(tk['at'][0], tk['at'][1] - 1.2 + i * 2.6).buffer(1.15 + 0.30) for i in range(tk['n'])]
        slab_ = sbox(sx_ - 1.0 - pj_, sy_ - 2.6 - pj_, sx_ + 1.0 + pj_, sy_ - 0.2 + 2.9 * (st_['n'] - 1) + pj_)
    else:
        exc = sbox(0, 0, 0, 0); sump = [21.85, 99.5]; blw = [21.6, 103.65]; tanks_w = []; slab_ = sbox(0, 0, 0, 0)
    # R10-E05: rear fence x FENCE; the trench stays inside it (x <= FENCE - 0.30). The sump sits inside the dig, so the two sump circuits leave
    # the trench north of the dig and run straight south into it (nested: inner line turns west first); the blower pad is outside the dig.
    FENCE = P['site']['fence']['x']; tx_in, tx_out = round(min(blw[0] + 0.40, FENCE - 0.60), 2), round(FENCE - 0.60 + 0.0, 2)     # AL x 22.00, EFP x 22.30
    PADS = [sbox(a['at'][0] - 0.30, y_ - 0.60, a['at'][0] + 0.30, y_ + 0.60) for a in E['ac_points'] for y_ in
            [a['span'][0] + (a['span'][1] - a['span'][0]) * i / max(1, a['units'] - 1) for i in range(a['units'])]]       # condenser pads 0.60 x 1.20 [ASSUMED]
    assert all(not pd_.intersects(exc) for pd_ in PADS), 'AC pad inside the septic excavation'
    ys_ = round(exc.bounds[3] + 0.50, 2)
    while any(LineString([(P['gx']['B'], ys_ + d_), (tx_out, ys_ + d_)]).distance(pd_) < 0.30 for pd_ in PADS for d_ in (0.0, 0.15, 0.30)): ys_ = round(ys_ + 0.05, 2)
    yB = 90.45; xB = P['gx']['B']; ud_x = SNc['storm']['ud_x'] if SNc else 17.50
    pu_ = SNc['pump']['at'] if SNc else [20.4, 89.65]
    # R11-E02 / E03: no MDB / DB-L run passes a toilet ceiling. Indoor bundle: from R05 south through the grid-4 wall into R01 / R02 at +3.00
    # (outdoor circuits; +3.15 R11-A17) / +3.25 (feeders) / +3.45 (AP-1), east along y 87.5-88.3 (R01 face of the core, then inside store R02 under its ceiling
    # +3.60), out through wall B between the girts +2.20 / +3.70; outside on a strut on the cladding at x XO, one conduit per level +2.30 / +2.40 /
    # +2.50 / +2.60 (below the EF openings +2.80-3.10, the R07 duct / VTR exits +3.40-3.51), each dropping to -0.50 at its own y beyond the
    # grid-6 cap (y >= 104.85) into the U-drain sleeves; the pump circuit drops at y 90.45. Routes are 3D (x, y, z); plan = projection.
    # levels absolute (FFL +1.00): boards top +2.90; R05 wall crossing (below CM_K1 soffit +3.46) outdoor +3.15 / feeders +3.25; in R01 / R02 the
    # lanes rise above the R02 ceiling (+3.60): outdoor +3.85 / feeders +4.10 / AP-1 +4.35, and leave wall B between the girts +3.70 / +5.20
    XO, ZB, ZO, ZA = round(P['grid']['envelope']['x1'] + 0.09, 2), -0.50, 3.15, 4.35      # strut line x 17.10 (cladding face 17.01 + strut)
    # R11-A17 headroom rule: outdoor lanes R05 -> R01 at +3.15 (was +3.00: underside 1.98 above FFL in R05 / R01 < 2.10)
    ZOL = 3.85
    LN = dict(EFP=87.98, AL=87.88, BLW=87.78, PUMP=87.68)                       # lane y in R01 / R02 (north -> south); AP-1 joins its lane at x 16.45
    JX = dict(PUMP=8.00, BLW=8.10, EFP=8.20)                                    # jogs from DB-L (8.10, 89.60): southern lanes start furthest west (no crossings)
    ZS = dict(PUMP=2.30, BLW=2.40, AL=2.50, EFP=2.60)                           # strut levels: the first to drop is the lowest, northern exits highest
    DBL = (8.10, 89.60, 2.90)
    def out3(k, tail):
        return [DBL, (JX[k], DBL[1], DBL[2]), (JX[k], DBL[1], ZO), (JX[k], LN[k], ZO), (JX[k], LN[k], ZOL), (xB, LN[k], ZOL), (XO, LN[k], ZOL), (XO, LN[k], ZS[k])] + tail
    out3d = {'PUMP': out3('PUMP', [(XO, yB, ZS['PUMP']), (XO, yB, ZB), (pu_[0] - 0.75, yB, ZB), (pu_[0] - 0.75, yB, 0.50)]),
             'BLW': out3('BLW', [(XO, ys_, ZS['BLW']), (XO, ys_, ZB), (blw[0] - 0.15, ys_, ZB), (blw[0] - 0.15, blw[1] + 0.30, ZB), (blw[0] - 0.15, blw[1] + 0.30, 0.50)]),
             'EFP': out3('EFP', [(XO, ys_ + 0.30, ZS['EFP']), (XO, ys_ + 0.30, ZB), (tx_out, ys_ + 0.30, ZB), (tx_out, sump[1] - 0.15, ZB), (sump[0], sump[1] - 0.15, ZB), (sump[0], sump[1] - 0.15, 0.40)])}
    ap = al['at']
    # R24-A1: R03 ceiling now +4.20 (was +3.60): the run above the R03 ceiling goes straight up to +ZA (was +3.80, which would hang below the new ceiling)
    al3d = [(ap[0], ap[1], round(1.00 + al['z'] + 0.20, 2)), (ap[0], ap[1], ZA), (6.00, ap[1], ZA), (6.00, 88.32, ZA), (16.45, 88.32, ZA), (16.45, LN['AL'], ZA), (xB, LN['AL'], ZA),
            (XO, LN['AL'], ZA), (XO, LN['AL'], ZS['AL']), (XO, ys_ + 0.15, ZS['AL']), (XO, ys_ + 0.15, ZB), (tx_in, ys_ + 0.15, ZB), (tx_in, sump[1] + 0.15, ZB), (sump[0], sump[1] + 0.15, ZB), (sump[0], sump[1] + 0.15, 0.40)]
    out_r = {k: plan2(v) for k, v in out3d.items()}
    al_r = plan2(al3d)
    al_b = [[tx_in, blw[1]], [blw[0] + 0.30, blw[1]]]                     # tee box at x tx_in: branch to the blower low-air pressure switch
    assert all(p_[0] <= FENCE - 0.30 + 1e-6 for r_ in list(out_r.values()) + [al_r] for p_ in r_), 'cable trench outside the fence line'
    assert tx_in - (blw[0] + 0.30) >= 0.10 - 1e-6
    def rl(r): return round(sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(r[:-1], r[1:])), 1)
    in_exc = {}
    for k_, r3 in list(out3d.items()) + [('AL', al3d)]:          # buried legs (z -0.50): clear of the septic tanks / slab and the water tank bases; length inside the dig noted
        for a_, b_ in zip(r3[:-1], r3[1:]):
            if not (a_[2] <= 0.0 and b_[2] <= 0.0) or math.hypot(b_[0] - a_[0], b_[1] - a_[1]) < 1e-6: continue
            assert min(a_[0], b_[0]) > xB + 0.20, (k_, 'buried leg at x <= 17.06 (pile caps / soil pipes)', a_, b_)
            seg = LineString([a_[:2], b_[:2]]); assert seg.distance(slab_) >= 0.30 or SNc is None, (k_, 'septic slab', a_, b_)
            assert all(not seg.intersects(t_) for t_ in tanks_w), (k_, 'water tank', a_, b_)
            in_exc[k_] = round(in_exc.get(k_, 0.0) + seg.intersection(exc).length, 2)
    assert in_exc.get('BLW', 0.0) == 0.0 and in_exc.get('PUMP', 0.0) == 0.0, in_exc
    al.update(route=al_r, route3=[list(p_) for p_ in al3d], route_blw=al_b, L=round(len3(al3d) + rl(al_b) + 2 * 1.5, 1), sw_kw=0.0, conduit='1',
              signal='สายสัญญาณ 2 x (2C x 1.0 ตร.มม.) ท่อ 1" ทั้งแนว: IMC 1" ภายนอก / ฝังดิน -0.50 (ขนาดเท่าปลอกลอดราง) EMT 1" ในอาคาร (แยกท่อจากสายกำลัง)',
              exc=[round(v, 2) for v in exc.bounds], trench_x=[tx_in, tx_out], trench_y=ys_, fence=FENCE, in_exc=in_exc, blw=blw, sump=sump,
              strut=dict(x=XO, z=ZS, lane=LN, z_in=dict(out=ZO, ap=ZA), ys=dict(PUMP=yB, BLW=ys_, AL=round(ys_ + 0.15, 2), EFP=round(ys_ + 0.30, 2))))
    for o in E['other_loads']:
        if o['id'] == 'PUMP' and SNc:
            pu = SNc['pump']; o = dict(o, kw=round(pu['motor'] / 0.85, 2), phase=3 if pu['motor'] >= 2.2 else 1, at=pu['at'], desc=f"ปั๊มน้ำดี {pu['motor']} kW x 2 สลับทำงาน ผ่านตู้ควบคุมปั๊ม PC-1 (ประสิทธิภาพมอเตอร์ 0.85)")
        if o['id'] == 'BLW' and SNc:     # own pad beside the tanks (not on a tank lid); motor from SN calc
            bw = SNc['septic']['blower']; o = dict(o, kw=bw['kw'], at=list(blw), desc=f"เครื่องเติมอากาศ {bw['q_total']} ล./นาที {bw['kw']} kW 24 ชม. ถังบำบัด {SNc['septic']['n']} ถัง")
        if o['id'] == 'EFP' and SNc:
            o = dict(o, desc=f"ปั๊มน้ำทิ้งบ่อสูบรวม {o['kw']} kW + ลูกลอยเตือนระดับสูง → แผงเตือน AP-1 (R03)")
        if o['id'] == 'EF': o = dict(o, kw=round(sum(f_['kw'] for f_ in ef), 3), desc=f"พัดลมระบายอากาศห้องน้ำ {len(ef)} ตัว 10 ACH (CT ตู้)", pts=[f_['at'] for f_ in ef])
        if o['id'] == 'CF': o = dict(o, desc=f"พัดลมเพดาน Edge {len(cf)} ตัว + ตัวปรับรอบ {len(cf)} ชุด ข้าง D02", pts=[list(c_) for c_ in cf] + [cf_sw])
        add({'G': 'DB-G', 'L': 'DB-L', 'E': 'DB-E'}[o['owner']] if o['id'] not in ('CF',) else 'DB-E', o['desc'], o['kw'], o['phase'], o['owner'], 1, 'M', o.get('pts') or [o['at']], 4.0)
        if o['id'] in out_r: circuits[-1]['route'] = out_r[o['id']]; circuits[-1]['route3'] = [list(p_) for p_ in out3d[o['id']]]; circuits[-1]['outdoor'] = True; circuits[-1]['rise'] = 0.0
        if o['id'] == 'EF': circuits[-1]['ctrl'] = 'CT'
        loads.append(dict(o, ckt=len(circuits)))
    # emergency call (R07 lighting circuit, unswitched) / alarm panel AP-1 (R03 outlet circuit, fused spur 3 A): add their loads + points
    c7 = next(c for c in circuits if c['kind'] == 'L' and c.get('room') == 'R07'); c7['kw'] = round(c7['kw'] + acall['kw'], 3); c7['pts'] += [acall['cu'], acall['rep']]
    c7['desc'] += ' + ชุดเรียกฉุกเฉิน 24 V'; acall['ckt'] = circuits.index(c7) + 1
    # R14-E3: the 24 V call unit must never lose its charger when the R07 room switch is off: L7 is run 3-wire (L-sw + L-perm + N), the unit is
    # taken from L-perm (tapped ahead of the room switch) through a 3 A fused connection unit beside the control unit (above the R07 ceiling)
    c7['perm'] = 'acall'; acall['supply'] = 'L ถาวร (ต่อก่อนสวิตช์ห้อง) ผ่านฟิวส์ 3 A ในกล่องต่อสายมีฟิวส์ข้างชุดควบคุม'; acall['fuse_A'] = 3
    c8 = next(c for c in circuits if c['kind'] == 'R' and c.get('room') == 'R03'); c8['kw'] = round(c8['kw'] + al['kw'], 3); c8['pts'].append(al['at'])
    c8['desc'] += ' + แผงเตือน AP-1'; al['ckt'] = circuits.index(c8) + 1
    for a in E['ac_points']:
        db = 'DB-ACG' if a['owner'] == 'G' else 'DB-ACE'
        y0, y1 = a['span']
        for i in range(a['units']):
            q = [a['at'][0], round(y0 + (y1 - y0) * i / max(1, a['units'] - 1), 2)]
            add(db, f"จุดไฟแอร์ {a['id']}-{i + 1:02d} {a['btu_each'] // 1000}k BTU + isolator", a['kw_each'], 3, a['owner'], 1, 'AC', [q], 4.0)
    # size branch circuits
    for c in circuits:
        S = c['kw'] / E['pf'] * 1000
        I = S / (math.sqrt(3) * V3) if c['phase'] == 3 else S / V1
        mn = 2.5 if c['kind'] in ('L', 'EM') else 4 if c['kind'] in ('R', 'M') else 4
        brk = 16 if c['kind'] in ('L', 'EM') else 20 if c['kind'] in ('R', 'M') else max(20, brk_for(I * 1.25, 630))
        c.update(I=round(I, 1), brk=brk, poles=3 if c['phase'] == 3 else 1)
        c['wet'] = (c['kind'] == 'L' and LUX_KEY.get(c.get('room')) == 'toilet') or (c['kind'] == 'M' and 'ห้องน้ำ' in c['desc'])      # lighting in toilet / shower rooms, toilet exhaust fans
        c['rcd'] = 30 if (c['kind'] in ('R', 'AC') or c['wet'] or 'ถังบำบัด' in c['desc'] or 'EXT' in c['desc'] or 'ปั๊ม' in c['desc'] or 'flap gate' in c['desc']) else 0   # outlets, wet rooms, outdoor loads: RCBO 30 mA
        c['rcd_type'] = ('B' if (c['kind'] == 'AC' or 'แรงดันคงที่' in c['desc'] or 'ปั๊มน้ำดี' in c['desc']) else 'A') if c['rcd'] else ''   # inverter AC / VFD pump: Type B, others Type A
        if c['owner'] == 'E': c['owner'] = 'L'
    # assign phases (balance) and group per DB
    dbs = {}
    for c in circuits: dbs.setdefault(c['db'], []).append(c)
    DB_INFO = {'DB-L': dict(at=[8.1, 89.6], owner='L', meter='M-L', L=3.0, desc='ส่วนกลาง ห้องน้ำ co-working ภายนอก ปั๊ม'),
               'DB-G': dict(at=[12.81, 86.4], owner='G', meter='M-G', L=30.0, desc='โซนผา (บริษัทยิม)'),
               'DB-E': dict(at=[16.71, 109.0], owner='L', meter='M-E', L=32.0, desc='โซน Edge'),
               'DB-ACG': dict(at=[16.71, DBACG_Y], owner='G', meter='M-G', L=24.0, desc='จุดไฟแอร์โซนผา (บริษัทยิม)'),
               'DB-ACE': dict(at=[16.71, 114.5], owner='L', meter='M-E', L=36.0, desc='จุดไฟแอร์ Edge')}
    MDB_AT = [6.6, 89.1]
    # R11-E02: feeders MDB -> DB as drawn 3D routes, none through a toilet ceiling void. From the MDB top (+2.00) up to +3.25 inside R05, south
    # through the grid-4 wall into R01 / R02 on their own lanes (west jog -> south lane, no crossings), then
    #   F1 DB-G  : east on y 87.48 to x 12.70, south to the DB (R01 face of R02);
    #   F2 DB-ACG: east on y 87.58 to x 16.30 (inside R02 under its ceiling +3.60), south along wall B through W2-02 above the door head, to y DBACG_Y;
    #   F3 DB-E / F4 DB-ACE (R11-A17 headroom): east on y 88.18 / 88.08 to x 13.90 / 13.80 (R02), up to +FH in R01 / R02 (south of grid 4),
    #   north over the mezz R21 at +FH (underside >= +4.20 + 2.10) on x 13.90 / 13.80: west of the grid-5 haunch (plate x 14.20-16.40, +5.94 at
    #   the column, +6.01 at x 16.20) and under the grid-4 / grid-5 rafters (soffit +6.81 / +6.72 at x 13.8); past the mezz edge y 101.95 east
    #   on y 102.40 / 102.50 over R11 to x 16.20 / 16.10, down to +FZ and north on the wall-B side of R11 / R13 (clear of the column flanges
    #   x >= 16.40 and below the rafter haunches y 104.05 / 110.65 +6.29), then east and down to the DB.
    FZ = 5.80                                           # wall-B run north of the mezz (over R11 / R13 / R12 only: GF +1.00, 4.8 m clear)
    FH = 6.40                                           # run over the mezz R21 (+4.20): conduit underside >= +6.30 (HEAD 2.10)
    FLANE = {'DB-G': (6.45, 87.48, None), 'DB-ACG': (6.55, 87.58, 16.30), 'DB-ACE': (6.65, 88.08, 16.10), 'DB-E': (6.75, 88.18, 16.20)}
    FMZ = {'DB-ACE': (13.80, 102.50), 'DB-E': (13.90, 102.40)}      # x of the run over the mezz, y of the jog back to wall B (past R21 y 101.95)
    ZF, ZD, ZL = 3.25, 2.90, 4.10
    def froute(db):
        jx, ly, xr_ = FLANE[db]; at = list(DB_INFO[db]['at']); m0 = (MDB_AT[0], MDB_AT[1], ZD)
        if at[0] > 16.6: at[0] = 16.50              # wall-B boards: drop in front of the wall-plane rod braces (x 16.70) into the board top
        r = [m0, (jx, MDB_AT[1], ZD), (jx, MDB_AT[1], ZF), (jx, ly, ZF), (jx, ly, ZL)]
        if db == 'DB-G': r += [(12.70, ly, ZL), (12.70, at[1], ZL), (at[0], at[1], ZL), (at[0], at[1], ZD)]
        elif db == 'DB-ACG': r += [(xr_, ly, ZL), (xr_, at[1], ZL), (at[0], at[1], ZL), (at[0], at[1], ZD)]
        else:
            xm_, yj_ = FMZ[db]
            r += [(xm_, ly, ZL), (xm_, ly, FH), (xm_, yj_, FH), (xr_, yj_, FH), (xr_, yj_, FZ), (xr_, at[1], FZ), (at[0], at[1], FZ), (at[0], at[1], ZD)]
        return r
    for k, v in DB_INFO.items():   # feeder length = drawn 3D route x 1.05 + 2 m tails (DB-L next to the MDB: 3 m)
        if k != 'DB-L': v['route3'] = [list(p_) for p_ in froute(k)]; v['route'] = plan2(v['route3']); v['L'] = round(len3(v['route3']) * 1.05 + 2.0, 0)
    # R17-E2: one building-envelope entry point EP-1 for the exterior L1 (PC) circuit and the photocell PC-S lead. The front G1 line is 8 mm
    # frameless glazing (no fixings, no drilling) and the ribbon RHS is not drilled, so both EMT 1/2" pass through ONE weatherproof sleeve in the
    # aluminium-composite head panel WL5 above the G1 head (A-602 note 3, F7), in the R01 bay just south of grid 4 (y EP_Y): sleeve GI 2 1/2" through
    # the WL5 panel + its sub-frame, EPDM flashing collar outside, sealed both ends (drip loop outside). Inside R01 the two conduits run east at
    # +3.15 along the R01 face of the core (south of grid 4), cross the R05 south wall W1-18 in a sleeve below the CM_K1 soffit (+3.46) between the
    # R05 EM (x 7.10) and the outdoor lanes (x >= 8.00), and rise into the CP-L top. 3D routes go to clash3d (members, services, routes, headroom).
    EP = dict(id='EP-1', x=-1.97, y=87.60, z=3.80, sleeve='2 1/2', d_in=0.02)
    OD12 = OD_EMT['1/2'] / 1000
    rib_ = [m for m in P['members'] if m.get('sys') == 'RIB' and m['sec'].startswith('RHS') and abs(m['p0'][1] - m['p1'][1]) > 0.2
            and min(m['p0'][1], m['p1'][1]) - 1e-6 <= EP['y'] <= max(m['p0'][1], m['p1'][1]) + 1e-6]
    zr_ = max(m['p0'][2] + (EP['y'] - m['p0'][1]) / (m['p1'][1] - m['p0'][1]) * (m['p1'][2] - m['p0'][2]) for m in rib_)
    EP['soffit'] = round(zr_ - RIB_T['beam_h'] / 2 - RIB_T['frame'] - RIB_T['skin'], 3); EP['head'] = frame_head(P, EP['y'])
    r_sl = OD_EMT[EP['sleeve']] / 2000
    assert EP['z'] - r_sl >= EP['head'] + 0.10 - 1e-6 and EP['z'] + r_sl <= EP['soffit'] - 0.05 + 1e-6, ('EP-1 sleeve not inside the WL5 head panel', EP)
    rp_ = [m['p0'] for m in P['members'] if m.get('grp') == 'RIB_P']
    EP['post_clr'] = round(min(math.hypot(p_[0] - EP['x'], p_[1] - EP['y']) for p_ in rp_), 2); assert EP['post_clr'] >= 0.30, EP
    assert all(not (o['at'][1] - o['w'] / 2 - 0.30 <= EP['y'] <= o['at'][1] + o['w'] / 2 + 0.30) for o in P['openings'] if o.get('wall', '').startswith('G1')), 'EP-1 over a G1 door'
    EP['em_clr'] = round(min(math.hypot(e_['at'][0] - EP['x'], e_['at'][1] - EP['y']) for e_ in EM if e_['level'] == 'ffl'), 2); assert EP['em_clr'] >= 0.30, EP
    ZR5, XS = 3.15, dict(L1=7.50, PC=7.54)                                 # W1-18 crossing level (R05 / R01 headroom 2.14) / south-run x (L1 inside the turns)
    YR = dict(L1=round(EP['y'] + EP['d_in'], 3), PC=round(EP['y'] - EP['d_in'], 3)); YS = dict(L1=89.64, PC=89.68); XT = dict(L1=7.20, PC=7.30)
    ztop_ = LEVEL_Z['ffl'] + BOARD_TOP; XRISE = -1.70
    def ep_in(k):
        return [(XT[k], YS[k], ztop_), (XT[k], YS[k], ZR5), (XS[k], YS[k], ZR5), (XS[k], YR[k], ZR5), (XRISE, YR[k], ZR5), (XRISE, YR[k], EP['z']), (EP['x'] - 0.08, YR[k], EP['z'])]
    EP['in'] = {k: [list(p_) for p_ in ep_in(k)] for k in ('L1', 'PC')}
    EP['w1_18'] = dict(wall='W1-18', y=88.45, x=[XS['L1'], XS['PC']], z=ZR5, sleeve='ปลอกเหล็ก Ø 1" 2 ชุด + วัสดุอุดกันไฟ')
    XJ = round((P['site']['walkway']['box'][0] + P['site']['walkway']['box'][2]) / 2, 2)       # L1 trunk x (walkway centre = DLX line)
    EP['jb'] = [XJ, round(YR['L1'], 3)]
    for c in circuits:   # route length: DB -> farthest point, orthogonal x 1.10 + rise + 2 m tails (min 10 m)
        d = DB_INFO[c['db']]['at']
        Lr = max(10.0, round(max([(abs(p[0] - d[0]) + abs(p[1] - d[1])) * 1.10 for p in c['pts']] or [20.0]) + c['rise'] + 2.0, 0))
        if c.get('ctrl') == 'PC' and c.get('room') == 'EXT':                  # R17-E2: CP-L -> EP-1 (3D, drawn) + EP-1 -> JB on the walkway trunk -> farthest unit + drop
            Lx_ = max(abs(EP['jb'][0] - EP['x']) + abs(p[1] - EP['jb'][1]) + abs(p[0] - EP['jb'][0]) for p in c['pts'])
            c['ep'] = dict(id=EP['id'], L_in=len3(EP['in']['L1']), L_ext=round(Lx_, 2), drop=round(EP['z'] - BH['z0'], 2))
            Lr = max(10.0, round((len3(EP['in']['L1']) + Lx_ + c['ep']['drop']) * 1.05 + 2.0, 0))
        if c.get('route3'): Lr = max(10.0, round((len3(c['route3']) + c.get('tail_L', 0.0)) * 1.05 + 2.0, 0))   # drawn 3D route (E-301, rises included; R27-E3 + wall-B tail) + 5 % + tails
        elif c.get('route'): Lr = max(10.0, round(rl(c['route']) * 1.05 + c['rise'] + 2.0, 0))       # drawn route (E-301) + 5 % + rise + tails
        mn = 2.5 if c['kind'] in ('L', 'EM') else 4
        k = 1.0 if c['kind'] in ('L', 'EM', 'AC', 'M') else 0.8      # VD at design current (outlets: 80 % of breaker, diversity)
        Iv = max(c['I'], k * c['brk'] if c['kind'] == 'R' else c['I'])
        for mm, amp in (AMP3 if c['phase'] == 3 else AMP1):
            if mm < mn or amp < c['brk']: continue
            vd = (math.sqrt(3) if c['phase'] == 3 else 2) * Iv * Lr / 1000 * (R70[mm] * 0.9 + XL * 0.436) / (V3 if c['phase'] == 3 else V1) * 100
            if vd <= E['vd_limit_pct']['branch']: break
        c.update(cable=mm, amp=amp, vd=round(vd, 2), L=Lr)
        g_ = mm if mm <= 6 else next(g for m, g in GND if mm <= m)
        if c['kind'] == 'AC' or c.get('outdoor'):      # R10-E01: buried outdoor circuits = NYY multi-core + separate G in IMC >= 1" (same as the drain sleeves)
            ods = [(OD_NYY4 if c['phase'] == 3 else OD_NYY2)[mm], OD_THW[g_]]
            t_, f_, lim_ = conduit_for(ods, 'IMC', '1')
            c.update(cable_type=f"NYY {4 if c['phase'] == 3 else 2}C x {mm} + G {g_}", conduit=t_, conduit_kind='IMC', fill=f_, fill_lim=lim_, gnd=g_)
        else:                                          # THW in EMT: 1 phase L N + G / 3 phase L1 L2 L3 N + G
            lp_ = c['kind'] == 'L' and (c.get('em', 0) > 0 or c.get('perm')) and c.get('ctrl') in ('CT', 'SW', 'PC')      # R16-E1: + L1 (PC) for the exterior batteries      # R13-E01: + L-perm for the EM / EX units (R14-E3: + the R07 call unit)
            assert not (c['kind'] == 'L' and c.get('em', 0) > 0) or lp_, ('EM on an unswitchable circuit type', c['desc'])
            nc_ = (3 if lp_ else 2) if c['phase'] == 1 else 4
            ods = [OD_THW[mm]] * nc_ + [OD_THW[g_]]
            t_, f_, lim_ = conduit_for(ods, 'EMT', '1/2')
            c.update(cable_type=f"THW {nc_} x {mm} + G {g_}" + (' (L ถาวร + L สวิตช์ + N)' if lp_ else ''), conduit=t_, conduit_kind='EMT', fill=f_, fill_lim=lim_, gnd=g_, n_cond=nc_, lp=lp_)
    feeders = []
    for db, cs in dbs.items():
        ph = [0.0, 0.0, 0.0]
        for c in sorted(cs, key=lambda c: -c['kw']):
            if c['phase'] == 3: c['ph'] = 'RST'; ph = [p + c['kw'] / 3 for p in ph]
            else:
                k = ph.index(min(ph)); c['ph'] = 'RST'[k]; ph[k] += c['kw']
        for i, c in enumerate(cs): c['no'] = i + 1
        conn = sum(c['kw'] for c in cs)
        dem = sum(c['kw'] * E['demand_factor'][{'L': 'lighting', 'EM': 'lighting', 'R': 'outlets', 'M': 'fans', 'AC': 'ac'}[c['kind']]] for c in cs)
        Iph = max(ph) * 1000 / E['pf'] / V1
        Id = max(Iph * dem / conn, dem * 1000 / E['pf'] / (math.sqrt(3) * V3))
        brk = max(32, brk_for(Id * 1.25, 630))
        mm, amp, vd = cable_for(brk, DB_INFO[db]['L'], 3, E['vd_limit_pct']['feeder'], min_mm=10)
        gnd = next(g for m, g in GND if mm <= m)
        poles = sum(c['poles'] for c in cs)
        # R14-E4 / R15-E1: ways = real DIN modules on packed rails (MOD above): main switch, control MCB, every branch device at its own width
        # (RCBO-B 7, RCBO-A 2), the CT / PC control gear (contactor + selector 3 per circuit, time switch 2 per group, photocell relay 1); spare >= 25 %.
        # A board whose gear would need more than 72 modules keeps the protective devices and takes its control gear in an adjacent DIN control
        # enclosure CP-x (same wall, own door, short EMT nipple).
        n_ct = sum(1 for c in cs if c.get('ctrl') == 'CT'); n_pc = sum(1 for c in cs if c.get('ctrl') == 'PC')
        ctrl_mod = MOD['k'] * (n_ct + n_pc) + (MOD['ts'] if n_ct else 0) + (MOD['ts'] + MOD['pcr'] if n_pc else 0)
        plate = brk > 63
        devs = ([(f"MAIN {brk}A", MOD['main_sw'], 'main')] if not plate else []) + ([('C6', MOD['ctrl_mcb'], 'cmcb')] if ctrl_mod else []) + \
               [(f"{db.replace('DB-', '')}{c['no']}", ckt_mod(c), 'B' if ckt_mod(c) == MOD['rcbo_b'] else 'A' if ckt_mod(c) == MOD['rcbo_a'] else 'mcb') for c in cs]
        gear = [(f"K {db.replace('DB-', '')}{c['no']}", MOD['k'], 'k') for c in cs if c.get('ctrl') in ('CT', 'PC')] + \
               ([('TS CT', MOD['ts'], 'ts')] if n_ct else []) + ([('TS PC', MOD['ts'], 'ts'), ('PC', MOD['pcr'], 'pcr')] if n_pc else [])
        enc = choose_encl(devs + gear, plate, max_mod=72) if ctrl_mod else choose_encl(devs, plate)
        ctrl_box = None
        if enc is None:
            enc = choose_encl(devs, plate); cenc = choose_encl(gear)
            ctrl_box = dict(id='CP-' + db.replace('DB-', ''), modules=cenc['modules'], used=ctrl_mod, encl=cenc,
                            desc=f"ตู้ควบคุม DIN {cenc['modules']} โมดูล ข้างตู้ {db} (คอนแทคเตอร์ สวิตช์เลือก time switch photocell relay)")
        assert enc and enc['spare'] >= enc['spare_req'], (db, enc)
        mdev = sum(d[1] for d in devs)
        t_, f_, lim_ = conduit_for([OD_NYY4[mm], OD_THW[gnd]], 'EMT', '1')        # NYY 4C + G in EMT (fill check)
        feeders.append(dict(db=db, **DB_INFO[db], connected_kw=round(conn, 2), demand_kw=round(dem, 2), phase_kw=[round(p, 2) for p in ph],
                            I=round(Id, 1), brk=brk, cable=mm, gnd=gnd, amp=amp, vd=vd, ways=enc['modules'], n=len(cs), conduit=t_, fill=f_, fill_lim=lim_,
                            poles=poles, mod_dev=mdev, ctrl_mod=ctrl_mod, n_ct=n_ct, n_pc=n_pc, ctrl_box=ctrl_box, encl=enc, spare=enc['spare'], used=enc['used']))
    # R15-E1: board positions on their walls (axis = the wall runs along x or y, face = room-side face of the wall, n = into the room, c = centre along
    # the wall) and the wall-space check. MDB 0.80 x 1.20 x 0.30 on W1-04 [ASSUMED panel-builder size] is checked as an obstacle / with its own space.
    BOARD_MOUNT = {'MDB': dict(wall='W1-04', room='R05', axis='y', face=6.31, n=1, c=89.10),
                   'DB-L': dict(wall='W1-06', room='R05', axis='x', face=89.75, n=-1, c=8.10), 'CP-L': dict(wall='W1-06', room='R05', axis='x', face=89.75, n=-1, c=7.10),
                   'DB-G': dict(wall='W2-01', room='R01', axis='y', face=12.86, n=-1, c=86.40), 'DB-ACG': dict(wall='B', room='R01', axis='y', face=16.81, n=-1, c=DBACG_Y),
                   'DB-E': dict(wall='B', room='R13', axis='y', face=16.81, n=-1, c=109.00), 'DB-ACE': dict(wall='B', room='R12', axis='y', face=16.81, n=-1, c=114.50)}
    def ccode(c): return f"{c['db'].replace('DB-', '')}{c['no']}"
    boards = [dict(id='MDB', encl=dict(W=0.80, H=1.20, D=0.30), mount=BOARD_MOUNT['MDB'])]
    for f in feeders:
        boards.append(dict(id=f['db'], encl=f['encl'], mount=BOARD_MOUNT[f['db']]))
        if f['ctrl_box']: boards.append(dict(id=f['ctrl_box']['id'], encl=f['ctrl_box']['encl'], mount=BOARD_MOUNT[f['ctrl_box']['id']]))
    fits = {}
    for B in boards:
        B['mount'] = dict(B['mount'], outlets=[o for o in outlets if o['level'] == 'ffl'], switches=[s_['at'] for s_ in switches if s_['level'] == 'ffl'],
                          fe=[f_['at'] for f_ in FE if f_['level'] == 'ffl'],
                          em=[dict(at=e_['at'], zt=e_['zt']) for e_ in EM + EX if e_['level'] == 'ffl' and e_.get('mount') == 'wall' and e_.get('room') == B['mount']['room']])
        if B['id'] == 'MDB':                           # MDB: floor-to-+2.20 panel, its own 1.0 m space toward +x
            e_ = dict(B['encl']); B['encl'] = dict(e_, H=1.20)
        fits[B['id']] = board_fit(P, B, [dict(id=k_, body=v_['_body'], ws=v_['_ws']) for k_, v_ in fits.items()])
    for f in feeders:
        f['mount'] = {k_: v_ for k_, v_ in fits[f['db']].items() if not k_.startswith('_')}; f['mount'].update(wall=BOARD_MOUNT[f['db']]['wall'], room=BOARD_MOUNT[f['db']]['room'], axis=BOARD_MOUNT[f['db']]['axis'])
        if f['ctrl_box']:
            cb = f['ctrl_box']; cb['mount'] = {k_: v_ for k_, v_ in fits[cb['id']].items() if not k_.startswith('_')}
            cb['mount'].update(wall=BOARD_MOUNT[cb['id']]['wall'], room=BOARD_MOUNT[cb['id']]['room'], axis=BOARD_MOUNT[cb['id']]['axis'])
            cb['at'] = [BOARD_MOUNT[cb['id']]['c'], round((cb['mount']['back'] + cb['mount']['front']) / 2, 3)]
            gap = round(fits[f['db']]['span'][0] - cb['mount']['span'][1], 3)
            # R15-E2: DB-L -> CP-L wiring. Per CT / PC circuit: L from its MCB / RCBO in DB-L + its own N (through the RCBO where there is one) to CP-L;
            # in CP-L the L-perm (EM / EX charging, 3-wire circuits *) is tapped on the contactor LINE side, the contactor switches L-sw; the circuit
            # leaves CP-L (L-sw [+ L-perm] + N + G) in its own EMT 1/2" from the CP-L top. Control: MCB C6 1P 6 A in DB-L -> CP-L (L + N 1.5) for the
            # contactor coils, time switches, photocell relay. One G 4 (largest MCB 20 A) for the nipple. All in one EMT 1" nipple <= 0.60 m between
            # the board sides (no derating for a nipple <= 0.60 m: วสท. 2564 / NEC 310.15(C)(1)(b)).
            cc = [c for c in dbs[f['db']] if c.get('ctrl') in ('CT', 'PC')]
            # R17-E1: an RCBO circuit's N leaves from the RCBO N terminal (never the N bar); the C6 control supply has its own L + N from the N bar,
            # never joined to an RCBO circuit's N (a shared N trips the RCBO): coil chain C6 L -> TS -> PC relay contact -> selector S -> coil K -> C6 N
            cond = [dict(what=f"{ccode(c)} L + N" + (" (N จากขั้ว N ของ RCBO)" if c.get('rcd') else " (N จากบาร์ N)"), n=2, mm=c['cable'], ckt=ccode(c), lp=bool(c.get('lp')), rcbo=bool(c.get('rcd'))) for c in cc] + \
                   [dict(what='ควบคุม C6 L + N (N แยกจากบาร์ N)', n=2, mm=1.5), dict(what='G ร่วม', n=1, mm=4)]
            ods = [OD_THW[c_['mm']] for c_ in cond for _ in range(c_['n'])]
            nip = 0.60; assert gap + 0.10 <= nip, ('CP-L nipple', gap)
            fl_, lim2 = fill_pct(ods, '1', 'EMT'); assert fl_ <= lim2, ('CP-L link fill', fl_)
            cb['link'] = dict(conduit='1', kind='EMT', L=nip, gap=gap, z=round(LEVEL_Z['ffl'] + BOARD_TOP - 0.10, 2), conductors=cond, n=len(ods), fill=fl_, fill_lim=lim2,
                              cc=sum(c_['n'] for c_ in cond if c_['what'] != 'G ร่วม'), ckts=[ccode(c) for c in cc], lp=[ccode(c) for c in cc if c.get('lp')])
            cb['ctrl_mcb'] = dict(A=6, poles=1, curve='C', db=f['db'], mm=1.5, what='คอยล์คอนแทคเตอร์ time switch photocell relay')
            # R16-E2: photocell sensor head PC-S of L1: north-facing (+y, no direct sun) on the web side of a line-A column that hosts no bulkhead, the one
            # farthest (plan) from every exterior luminaire (DLX / BH), above the DLX level, under the girt / ribbon; 2 x 1.5 THW in its own EMT 1/2" to the
            # CP-L top (not through the DB-L nipple): along the ribbon soffit with the L1 run, into the building with it, to R05 at +3.15
            if any(c.get('ctrl') == 'PC' for c in cc):
                xl_ = [l_ for l_ in lights if l_['room'] == 'EXT']; hosts = {l_.get('col') for l_ in xl_}
                cands = [c for c in line_a_cols(P) if c['id'] not in hosts]
                def _pos(c): return [c['at'][0], round(c['at'][1] + c['tw'] / 2 + 0.04, 3)]
                def _dmin(c): return min(math.dist(_pos(c), l_['at']) for l_ in xl_)
                pcol = max(cands, key=_dmin); pa = _pos(pcol); dmn = round(_dmin(pcol), 2); assert dmn >= PCS['d_min'], ('photocell too near a luminaire', dmn)
                assert PCS['z'] > max(l_['z'] for l_ in xl_ if l_['type'] == 'DLX') and PCS['z'] + 0.10 <= 3.60, PCS
                # R17-E2: PC-S lead in its own EMT 1/2" beside the L1 run: column -> walkway (x XJ + 0.30, clear of the DLX line) -> EP-1 sleeve (with L1)
                # -> R01 at +3.15 -> W1-18 -> CP-L top (EP['in']['PC'], 3D, clash-checked). Plan route ext + int; length = ext x 1.10 + 3D int + 2 x 1.0 tails
                assert abs(cb['at'][0] - 7.10) < 0.01 and abs(cb['at'][1] - EP['in']['PC'][0][1]) < 0.05, ('CP-L moved: re-route EP-1 runs', cb['at'])
                xw_ = round(EP['jb'][0] + 0.30, 2); ype_ = EP['in']['PC'][-1][1]
                rx_ = [pa, [xw_, pa[1]], [xw_, ype_], [EP['x'], ype_]]
                rt_ = rx_ + [[p_[0], p_[1]] for p_ in EP['in']['PC'][::-1][1:]]
                Ls_ = round(sum(math.dist(a_, b_) for a_, b_ in zip(rx_[:-1], rx_[1:])) * 1.10 + len3(EP['in']['PC']) + 2 * 1.0, 1)
                fl_s = fill_pct([OD_THW[1.5]] * 2, '1/2', 'EMT')
                cb['sensor'] = dict(id='PC-S', ckt='L1', at=pa, z=PCS['z'], col=pcol['id'], col_at=pcol['at'], face=f"เสา {pcol['id']} ({pcol['at'][0]:.2f}, {pcol['at'][1]:.2f}) ด้านเอว หันทิศเหนือ",
                                    d_lum=dmn, cable=PCS['cable'], conduit=PCS['conduit'], n=2, mm=1.5, L=Ls_, fill=fl_s[0], fill_lim=fl_s[1], route=rt_,
                                    route3_in=EP['in']['PC'], entry=EP['id'],
                                    desc=f"หัวเซนเซอร์ photocell PC-S (L1) IP65 หันทิศเหนือ บนเสา {pcol['id']} ด้านเอว ศก. +{PCS['z']:.2f} ห่างโคมภายนอกใกล้สุด {dmn:.2f} ม. ไม่เห็นแสงโคมตรง / "
                                         f"สาย {PCS['cable']} ใน {PCS['conduit']} แยกท่อ x {xw_:.2f} ข้างแนวท่อ L1 → จุดเข้าอาคาร {EP['id']} (ปลอกเดียวกับ L1 y {EP['y']:.2f} +{EP['z']:.2f}) → R01 +{ZR5:.2f} → ผนัง W1-18 → ด้านบน {cb['id']} ยาว ≈ {Ls_:.0f} ม.")
            cb['where'] = (f"ผนัง {BOARD_MOUNT[cb['id']]['wall']} ทิศเหนือ R05 ทางตะวันตกของ {f['db']} x {cb['mount']['span'][0]:.2f}-{cb['mount']['span'][1]:.2f} "
                           f"บนตู้ +{LEVEL_Z['ffl'] + BOARD_TOP:.2f} เท่า {f['db']} ท่อสั้น EMT 1\" ยาว ≤ {nip:.2f} ม. ระหว่างข้างตู้ (ช่องว่าง {gap:.2f} ม.)")
    mdb_fit = {k_: v_ for k_, v_ in fits['MDB'].items() if not k_.startswith('_')}
    for e in EM + EX:                                 # R14-E1: printable circuit code on every EM / EX (S-402 / A sheets read ckt_label, not the list index)
        c_ = circuits[e['ckt'] - 1]; e['ckt_label'] = f"{c_['db'].replace('DB-', '')}{c_['no']} ({c_['db']})"
    P['_ef_open'] = [f_['at'][1] for f_ in ef if f_['mount'] == 'wall']; P['_lights'] = [l for l in lights if l['type'] in ('HB', 'PD', 'RP')]
    clash = clash3d(P, SNc, [(f['db'], f['route3'], (OD_EMT.get(f['conduit']) or 30.0) / 1000) for f in feeders if f.get('route3')] +
                    [(f"{c['db'].replace('DB-', '')}{c['no']}", c['route3'], 0.0328) for c in circuits if c.get('route3')] + [('AP-1', al['route3'], 0.0328)]
                    + [(f"{c['db'].replace('DB-', '')}{c['no']} FB", c['route3_fb'], 0.0328) for c in circuits if c.get('route3_fb')]
                    + [('L1 EP-1', EP['in']['L1'], OD12), ('PC-S EP-1', EP['in']['PC'], OD12)])
    # MDB + service
    Dtot = sum(f['demand_kw'] for f in feeders)
    S = Dtot / E['pf']; Im = S * 1000 / (math.sqrt(3) * V3)
    main_brk = brk_for(Im * 1.25, 630)
    Lsvc = 33.0
    mm, amp, vd = cable_for(main_brk, Lsvc, 3, 1.5, min_mm=35)
    # parallel if needed
    par = 1
    while amp < main_brk:
        par += 1; mm, amp1, vd = cable_for(main_brk / par, Lsvc, 3, 1.5, min_mm=35); amp = amp1 * par * 0.8
    gnd = next(g for m, g in GND if mm * par <= m)
    svc_cd = conduit_for([OD_NYY1[mm]] * 4 * par + [OD_THW[gnd]], 'IMC', '1')   # 4 x NYY 1C per set + G in one IMC
    meters = {}
    for f in feeders: meters.setdefault(f['meter'], []).append(f['db'])
    svc = dict(demand_kw=round(Dtot, 1), kva=round(S, 1), I=round(Im, 1), main_brk=main_brk, cable=mm, parallel=par, gnd=gnd, vd=vd, L=Lsvc, conduit=svc_cd[0], fill=svc_cd[1], fill_lim=svc_cd[2],
               meter=f"มิเตอร์ กฟภ. 3 เฟส 4 สาย แรงต่ำ CT {next(c for c in (100, 150, 200, 250, 300, 400, 600) if c >= main_brk)}/5 A", kA=25,
               transformer=f"หม้อแปลงในระบบ กฟภ. (ขอใช้ไฟแรงต่ำ) ขนาดโหลด {S:.0f} kVA [ASSUMED: ถ้าหม้อแปลงในพื้นที่ไม่พอ กฟภ. จะกำหนดให้ติดหม้อแปลงลูกค้า 160 kVA]",
               submeters=[dict(id=k, dbs=v, owner={'M-L': 'L', 'M-G': 'G', 'M-E': 'L (Edge)'}[k], meter=(lambda b: f'kWh 3 เฟส 15(45) A ต่อตรง' if b <= 45 else f'kWh 3 เฟส CT {next(c for c in (100, 150, 200, 250) if c >= b)}/5 A')(sum(x['brk'] for x in feeders if x['db'] in v))) for k, v in meters.items()])
    # R11-E06: a direct (whole-current) kWh meter 15(45) A must sit downstream of its feeder MCCB (the MDB bus is fed through the 225 A main):
    # MDB bus -> MCCB -> kWh -> feeder. CT meters (M-G / M-E, two boards each) take their CTs on the group tap ahead of the two MCCBs.
    for m_ in svc['submeters']:
        brs = [x['brk'] for x in feeders if x['db'] in m_['dbs']]
        if 'ต่อตรง' in m_['meter']:
            assert len(brs) == 1 and brs[0] <= 45, (m_['id'], brs); m_['pos'] = 'after'; m_['upstream'] = f"MCCB {brs[0]} AT"
        else:
            ct = int(m_['meter'].split('CT ')[1].split('/')[0]); assert ct >= sum(brs), (m_['id'], ct, brs); m_['pos'] = 'before'; m_['upstream'] = 'บัส MDB (CT)'
    # MDB breakers: MCCB 3P, frame (AF) = smallest standard frame >= trip (AT), breaking capacity Icu = the main's 25 kA (selectivity / fault level
    # at the MDB from the PEA transformer <= 250 kVA Uk 4 %: about 9 kA, E-102)
    AF = (100, 160, 250, 400, 630)
    svc['af'] = next(a for a in AF if a >= svc['main_brk'])
    for f in feeders: f['af'] = next(a for a in AF if a >= f['brk']); f['icu'] = svc['kA']
    vd_tot = max((f['vd'] or 0) + (vd or 0) + max((c['vd'] or 0) for c in dbs[f['db']]) for f in feeders)
    grounding = dict(rod='แท่งหลักดินทองแดง 5/8 นิ้ว ยาว 3.0 ม.', n=2, R_max_ohm=5, main_gnd=gnd, note='ต่อประสานเหล็กโครงสร้าง ท่อน้ำโลหะ และท่อร้อยสาย EMT/IMC ที่ MDB (วสท. หมวด 4)')
    # LPS earth rods: front x -6.20 (>= 0.8 m from the storm collector x -7.10); rear x 19.50, >= 1.0 m clear of every condenser pad
    AC_PAD = (0.60, 1.20)        # condenser pad x-width, y-length (m) [ASSUMED for 60k BTU units; tenant AC drawings to confirm]
    # R17-E4: front north rod moved from y 100.75 (ST2 exit landing, connector under ST-T / GB2-ST) to y LPS_FRONT_Y[1] in the yard west of the
    # court edge wall EW-C: >= 1.0 m from every front storm lateral (DP sleeves / CP-C lateral y 91.30 / ramp laterals, read from SN_calc), outside
    # every stair / ramp box; connector 50 sq.mm at -0.40 east under the EW heel (bottom +0.00) into the GB2 ring at x -4.84
    LPS_FRONT_Y = (71.20, 95.00)
    rods = [[-6.20, LPS_FRONT_Y[0]], [19.50, 71.20], [-6.20, LPS_FRONT_Y[1]], [19.50, 115.06]]
    lat_y = []
    if SNc:
        st_ = SNc['storm']; lat_y = [d_['y'] for d_ in st_['front']['dp_sleeves']] + [d_['y'] for d_ in st_['front'].get('ramp_laterals', [])] + [st_['court']['lat']['route'][0][1]]
    rod_lat = round(min([abs(r_[1] - y_) for r_ in rods if r_[0] < 0 for y_ in lat_y] or [9.0]), 2); assert rod_lat >= 1.0, ('front rod on a storm lateral', rod_lat)
    sbx_ = [s_['box'] for s_ in P['stairs'] if 'box' in s_]
    rod_conn = [[list(r_), [min(max(r_[0], -4.84), 16.86), r_[1]]] for r_ in rods]
    for a_, b_ in rod_conn:
        assert all(LineString([a_, b_]).distance(sbox(*bx_)) > 0.30 for bx_ in sbx_), ('rod connector under a stair / ramp', a_)
    rod_sp = round(min(math.dist(a_, b_) for i_, a_ in enumerate(rods) for b_ in rods[i_ + 1:]), 1); assert rod_sp >= 2 * 3.0, rod_sp     # >= 2 x rod length
    pads = [(a['at'][0], a['span'][0] + (a['span'][1] - a['span'][0]) * i / max(1, a['units'] - 1)) for a in E['ac_points'] for i in range(a['units'])]
    rod_clear = round(min(sbox(px - AC_PAD[0] / 2, py - AC_PAD[1] / 2, px + AC_PAD[0] / 2, py + AC_PAD[1] / 2).distance(Point(*r)) for r in rods for px, py in pads), 2)
    assert rod_clear >= 1.0, rod_clear
    lps = dict(required=False, basis='กฎกระทรวงฉบับที่ 33 (อาคารสูง/ขนาดใหญ่พิเศษ) ไม่ใช้กับอาคารนี้ (สูงถึงขอบ parapet +16.40 ม. < 23 ม., พื้นที่ < 10,000 ตร.ม.) ไม่พบข้อบังคับระบบป้องกันฟ้าผ่าโดยตรง',
               provided='ใช้ชิ้นส่วนธรรมชาติตาม วสท./IEC 62305-3: หลังคาเหล็ก + โครงเหล็กเป็นตัวนำลง ตัวนำลง = เสาโครงหลักแนว A B 16 ต้น + เสา wind post หน้าจั่ว 4 ต้น (ระยะห่างสูงสุด 10.4 ม. ≤ 15 ม. LPL III IEC 62305-3) / ตัวนำวงแหวนทองแดงเปลือย 50 ตร.มม. วางท้องคานคอดิน GB2 รอบอาคาร (ตัวนำต่อประสาน ต่อเหล็กเสริมทุกฐานด้วย exothermic) / หลักดิน 4 แท่งนอกแนวฐานราก ระหว่างกริด (ด้านหน้า x -6.20 ห่างท่อรวมน้ำฝน ≥ 0.8 ม. / ด้านหลัง x 19.50 ห่างแท่นคอยล์ร้อนแอร์ ≥ 1.0 ม.) สายต่อ 50 ตร.มม. ฝัง -0.40 ตั้งฉากเข้า GB2 / ความต้านทานรวม ≤ 10 Ω วัดก่อนกลบ ถ้าเกินเพิ่มหลักดิน / SPD Type 1+2 ที่ MDB (ราคาต่ำ ป้องกันความเสียหายจากฟ้าผ่าตรง)',
               cols=[[gx_, y_] for gx_ in (-4.84, 16.86) for y_ in (67.75, 74.65, 81.55, 88.45, 97.45, 104.05, 110.65, 117.25)] + [[x_, y_] for x_ in (5.60, 9.62) for y_ in (67.75, 117.25)],
               ring=[[-4.84, 67.75], [16.86, 67.75], [16.86, 117.25], [-4.84, 117.25]], rods=rods, rod_clear=rod_clear, rod_lat=rod_lat, rod_sp=rod_sp, rod_conn=rod_conn, pad=AC_PAD, R_target=10)
    # SPD Type 1+2 at the MDB: backup overcurrent device as the SPD maker's datasheet (typ. gG 125 A for Iimp 12.5 kA/pole) [ASSUMED]
    spd = dict(type='T1+2', iimp=12.5, backup='ฟิวส์ gG 125 A 3P (ฐานฟิวส์ NH00)', backup_A=125, gnd=16, note='ขนาดฟิวส์สำรองตาม datasheet ผู้ผลิต SPD [ASSUMED]')
    assert spd['backup_A'] < main_brk
    # AC circuits to the isolators at x 18.0 + the outdoor service circuits (PC-1, effluent pump, blower) + the AP-1 signal cable cross the rear
    # U-drain (x ud +-0.25): one IMC sleeve each under the drain base; drain invert from SN-103 (high point / corners), base slab 0.10
    ud_x = SNc['storm']['ud_x'] if SNc else 17.50; site = P['levels']['site']['z']
    ud_il = SNc['storm'].get('ud_il', [round(site - 0.25, 2), round(site - 0.45, 2)]) if SNc else [round(site - 0.25, 2), round(site - 0.45, 2)]
    ud_base = round(min(ud_il) - 0.10, 2)                  # underside of the drain base at its lowest point
    acc = [c for c in circuits if c['kind'] == 'AC']; occ = [c for c in circuits if c.get('outdoor')]
    def code_(c): return f"{c['db'].replace('DB-', '')}{c['no']}"
    def cross_y(r): return round(next(b[1] for a, b in zip(r[:-1], r[1:]) if min(a[0], b[0]) < ud_x < max(a[0], b[0])), 2)
    # R10-E02: the drain floor is cast on the pile caps where it crosses them (top -0.25), so no sleeve may pass over a cap: every sleeve
    # >= 0.15 m (outside face, IMC 1" OD 33.4 mm) clear of each cap edge (caps from the footing list, so S changes follow)
    r_sl = 0.0334 / 2; CLR_CAP = 0.15
    caps = []
    for f_ in proj.footings(P):
        L_, B_ = f_['cap'][0], f_['cap'][1]
        if f_['x'] - L_ / 2 < ud_x + 0.25 and f_['x'] + L_ / 2 > ud_x - 0.25: caps.append(dict(id=f"{f_.get('mark', '')} {f_.get('grid') or f_.get('base')}", y=[round(f_['y'] - B_ / 2, 3), round(f_['y'] + B_ / 2, 3)]))
    def cap_clear(y): return min((max(c_['y'][0] - y, y - c_['y'][1]) - r_sl) for c_ in caps)
    def sleeve_y(y0, lo, hi):
        """nearest y to y0 inside [lo, hi] (the pad / route reach) with >= CLR_CAP clear of every cap"""
        cand = sorted({round(y0, 2)} | {round(c_['y'][0] - CLR_CAP - r_sl - 0.005, 2) for c_ in caps} | {round(c_['y'][1] + CLR_CAP + r_sl + 0.005, 2) for c_ in caps}, key=lambda v: abs(v - y0))
        return next(v for v in cand if lo - 1e-6 <= v <= hi + 1e-6 and cap_clear(v) >= CLR_CAP - 1e-6)
    sleeves = []
    for c in acc:                                      # AC: within the pad length (+-0.60) so the cable runs straight on to the isolator
        py = c['pts'][0][1]; sy = sleeve_y(py, py - 0.55, py + 0.55); c['sleeve_y'] = sy
        sleeves.append(dict(ckt=code_(c), y=sy, pad_y=py, clr=round(cap_clear(sy), 2), kind='AC'))
    for c in occ:
        sy = cross_y(c['route']); assert cap_clear(sy) >= CLR_CAP - 1e-6, (c['desc'], sy); sleeves.append(dict(ckt=code_(c), y=sy, clr=round(cap_clear(sy), 2), kind='OUT'))
    sy = cross_y(al['route']); assert cap_clear(sy) >= CLR_CAP - 1e-6, ('AP-1', sy); sleeves.append(dict(ckt='AP-1', y=sy, clr=round(cap_clear(sy), 2), kind='SIG'))
    ys_all = sorted(s_['y'] for s_ in sleeves); assert all(b - a >= 0.10 - 1e-6 for a, b in zip(ys_all[:-1], ys_all[1:])), ys_all
    sig_fill = fill_pct([OD_SIG, OD_SIG], '1', 'IMC'); assert sig_fill[0] <= sig_fill[1], sig_fill
    ud_sleeve = dict(x=[round(ud_x - 0.25, 2), round(ud_x + 0.25, 2)], il=ud_il, base=ud_base, crown=round(ud_base - 0.15, 2), n_ac=len(acc), n_out=len(occ), n_sig=1,
                     n=len(acc) + len(occ) + 1, cable=max(c['cable'] for c in acc + occ), L=round(0.50 + 2 * 0.60, 2),
                     at_out=[[round(ud_x, 2), cross_y(c['route'])] for c in occ], sleeves=sorted(sleeves, key=lambda s_: s_['y']), caps=caps, cap_clr=CLR_CAP,
                     clr_min=round(min(s_['clr'] for s_ in sleeves), 2), fill=max(c['fill'] for c in acc + occ), sig_fill=sig_fill[0])
    fills = [dict(what=c['desc'][:40], kind=c['conduit_kind'], conduit=c['conduit'], fill=c['fill'], lim=c['fill_lim']) for c in circuits] + \
            [dict(what=f['db'], kind='EMT', conduit=f['conduit'], fill=f['fill'], lim=f['fill_lim']) for f in feeders] + \
            [dict(what='service', kind='IMC', conduit=svc['conduit'], fill=svc['fill'], lim=svc['fill_lim']), dict(what='AP-1 signal', kind='IMC', conduit='1', fill=sig_fill[0], lim=sig_fill[1])]
    assert all(f_['fill'] <= f_['lim'] for f_ in fills)
    # R15-E3: D02 EM / EX feed. G1 glass both sides of D02 (no fixings) and the ribbon soffit 0.02 above the frame head leave no room over the head,
    # so the L-perm of E1 comes from the E1 EM on RIB_P C022 (-1.85, 104.15): EMT 1/2" (THW L-perm + N + G 2.5) off the EM side under the RIB_X /
    # inner-ribbon soffits, up the inner (+x) face of the inner ribbon RIB_E (saddles on the cladding sub-frame <= 1.0 m, no drilling / welding of the
    # RHS) down its slope to above the D02 north jamb, drop on the jamb inner face to the jamb EM; the exit sign is fed through the hollow of the
    # head member (EMT 1/2" OD 17.9 through knockouts with bushings), so the head and north-jamb hollows must be >= 25 x 25 mm clear.
    o2_ = OP['D02']; yj_n = round(o2_['at'][1] + o2_['w'] / 2, 2); yj_s = round(o2_['at'][1] - o2_['w'] / 2, 2)
    em_r = next(e for e in EM if e['level'] == 'ffl' and e.get('ckt') and 'RIB_P' in (e.get('face') or '') and abs(e['at'][1] - 104.15) < 0.2)
    em_j = next(e for e in EM if e.get('frame') == 'D02'); ex_j = next(e for e in EX if e.get('frame') == 'D02')
    assert em_r['ckt'] == em_j['ckt'] == ex_j['ckt'], ('D02 feed circuit', em_r['ckt'], em_j['ckt'], ex_j['ckt'])
    rib = sorted([m for m in P['members'] if m.get('sys') == 'RIB' and m.get('grp') == 'RIB_E' and min(m['p0'][0], m['p1'][0]) > -2.3 and
                  max(m['p0'][1], m['p1'][1]) > em_r['at'][1] and min(m['p0'][1], m['p1'][1]) < yj_n + 0.1], key=lambda m: min(m['p0'][1], m['p1'][1]))
    chain = []
    for m in rib:
        for q in sorted((m['p0'], m['p1']), key=lambda q: q[1]):
            if not chain or abs(chain[-1][1] - q[1]) > 1e-3: chain.append(list(q))
    def rib_at(y):
        for a, b in zip(chain[:-1], chain[1:]):
            if a[1] - 1e-6 <= y <= b[1] + 1e-6:
                t = (y - a[1]) / (b[1] - a[1]); return a[0] + t * (b[0] - a[0]), a[2] + t * (b[2] - a[2])
        return chain[-1][0], chain[-1][2]
    rx = [m for m in P['members'] if m.get('grp') == 'RIB_X' and abs(m['p0'][1] - m['p1'][1]) < 1e-3 and abs(m['p0'][1] - 104.05) < 0.2][0]
    OD12 = OD_EMT['1/2'] / 1000; side = RIB_T['beam_b'] / 2 + RIB_T['frame'] + RIB_T['skin']; dz_ = 0.035
    rx_y = rx['p0'][1]; rx_soff = rx['p0'][2] - RIB_T['beam_h'] / 2 - RIB_T['frame'] - RIB_T['skin']
    y0_ = round(rx_y + side + OD12 / 2, 3); z0_ = round(min(em_r['zt'] - 0.05, rx_soff - OD12 / 2 - 0.005), 3)
    xr0, zr0 = rib_at(y0_)
    r3 = [(round(em_r['at'][0] + 0.15, 3), y0_, z0_), (round(xr0 + side + OD12 / 2, 3), y0_, z0_), (round(xr0 + side + OD12 / 2, 3), y0_, round(zr0 - dz_, 3))]
    for q in chain:
        if y0_ < q[1] < yj_n: r3.append((round(q[0] + side + OD12 / 2, 3), round(q[1], 3), round(q[2] - dz_, 3)))
    xe, ze = rib_at(yj_n + 0.05); r3.append((round(xe + side + OD12 / 2, 3), round(yj_n + 0.05, 3), round(ze - dz_, 3)))
    r3.append((r3[-1][0], r3[-1][1], round(em_j['zt'] + 0.01, 3)))
    for a_, b_ in zip(r3[:-1], r3[1:]):                # inside the glass line, clear above the door head where over the doorway, under the RIB_X soffit at the start
        for t in np.linspace(0, 1, 11):
            x_, y_, z_ = (a_[i] + t * (b_[i] - a_[i]) for i in range(3))
            assert x_ - OD12 / 2 >= GL_FACE + 0.05, ('D02 route outside the glass line', x_, y_)
            if yj_s - 0.05 <= y_ <= yj_n - 0.05 and abs(b_[2] - a_[2]) < 1e-6: assert z_ - OD12 / 2 >= d02_head + 0.05, ('D02 route over the head', z_)
    assert r3[0][2] + OD12 / 2 <= rx_soff - 0.004, ('D02 route under RIB_X', r3[0][2], rx_soff)
    L_in = round(sum(math.dist(a_, b_) for a_, b_ in zip(r3[:-1], r3[1:])), 2)
    # R16-E3: T body on the jamb face at the head level, surface raceway along the head inner face (top 5 mm under the frame head) to the sign end
    ch_z = (round(d02_head - 0.005 - D02_CH['w'], 3), round(d02_head - 0.005, 3)); t_z = (round(em_j['zt'] + 0.005, 3), round(em_j['zt'] + 0.005 + D02_T['body_l'], 3))
    assert ch_z[0] >= LEVEL_Z['ffl'] + o2['h'] - 1e-6 and ch_z[0] >= em_j['zt'] - 1e-6, ('D02 raceway below the door head / on the EM', ch_z)
    assert t_z[0] <= (ch_z[0] + ch_z[1]) / 2 <= t_z[1], ('D02 raceway not at the T side outlet', t_z, ch_z)
    assert t_z[1] <= r3[-2][2] - OD12 / 2 + 1e-6 or t_z[1] <= d02_head + 0.10, ('D02 T body above the drop start', t_z)
    L_fr = round(yj_n + 0.05 - (ex_j['at'][1] + D02_CH['sign_w'] / 2), 2); assert L_fr > 0.10, L_fr
    r3[-1] = (r3[-1][0], r3[-1][1], t_z[1])
    d02_route = dict(route3=[list(q) for q in r3], route=[[q[0], q[1]] for q in r3], L=round(L_in + L_fr, 1), L_surface=L_in, L_frame=L_fr,
                     src=dict(at=em_r['at'], z=[em_r['z'], em_r['zt']], face=em_r['face'], ckt=em_r['ckt_label'] if em_r.get('ckt_label') else ''),
                     z_over_head=round(min(q[2] for q in r3[3:-1]) - OD12 / 2 - d02_head, 3), cable='THW 3 x 2.5 (L ถาวร + N + G)', conduit='EMT 1/2"',
                     frame_hollow=dict(min_clear_mm=25, emt_od_mm=OD_EMT['1/2'], members='หัววงกบ + วงกบตั้งด้านเหนือ D02 (ไม่ร้อยท่อ)', mode='surface',
                                       note='R16-E3: ไม่ร้อยท่อ/สายในโพรงวงกบ (EMT ½" ดัดฉากเข้าโพรง 25 x 25 มม. ไม่ได้) สายป้อนป้ายเดินรางโลหะติดผิวในหัววงกบ โพรงใช้ยึดสกรู/rivet nut ของป้าย EM ถังดับเพลิงเท่านั้น'),
                     t_body=dict(D02_T, z=list(t_z), at=[r3[-1][0], r3[-1][1]]), channel=dict(D02_CH, z=list(ch_z), L=L_fr, y=[round(ex_j['at'][1] + D02_CH['sign_w'] / 2, 3), round(yj_n + 0.05, 3)]),
                     transition='T + surface raceway')
    # R16-E1: exterior exit-discharge summary (S / A read: units on columns, routes, normal lighting, control)
    pcs_ = next((f_['ctrl_box'].get('sensor') for f_ in feeders if f_.get('ctrl_box') and f_['ctrl_box'].get('sensor')), None)
    EP['l1_route'] = [[p_[0], p_[1]] for p_ in EP['in']['L1']] + [list(EP['jb'])]
    EP['pc_route'] = pcs_['route'] if pcs_ else None
    EP['desc'] = (f"จุดเข้าอาคาร {EP['id']}: แผงอลูมิเนียมคอมโพสิต WL5 เหนือหัวกระจก G1 (หัว +{EP['head']:.2f} ท้องริบบิ้น +{EP['soffit']:.2f}) y {EP['y']:.2f} ช่อง R01 ทิศใต้กริด 4 "
                  f"(ห่างเสา RIB_P {EP['post_clr']:.2f} ม.) ศก. +{EP['z']:.2f}: ปลอกเหล็กอาบสังกะสี Ø {EP['sleeve']}\" ผ่านแผง WL5 + โครงคร่าว ปลอกเดียวรับ EMT ½\" 2 ท่อ ({code_(c_x)} + PC-S) "
                  f"ครอบยาง EPDM ด้านนอก ซีลซิลิโคนกันน้ำสองปลาย ท่อลาดออกนอก + drip loop / ห้ามยึดหรือเจาะกระจก G1 และ RHS ริบบิ้น / "
                  f"ใน R01: EMT ½\" 2 ท่อ ลง +{ZR5:.2f} ที่ x {XRISE:.2f} ตามแนว y {YR['PC']:.2f}/{YR['L1']:.2f} ผ่านผนัง W1-18 (x {XS['L1']:.2f}/{XS['PC']:.2f} +{ZR5:.2f} ปลอก + อุดกันไฟ) ขึ้นด้านบน CP-L / "
                  f"นอกอาคาร: {code_(c_x)} ถึงกล่องต่อสาย JB x {EP['jb'][0]:.2f} y {EP['jb'][1]:.2f} แนวดาวน์ไลท์ DLX / PC-S แยกท่อ x {EP['jb'][0] + 0.30:.2f} ถึงเสา {pcs_['col'] if pcs_ else '-'}")
    ext_exit = dict(entry=EP, units=[dict(kind=e['kind'], at=e['at'], z=[e['z'], e['zt']], col=e.get('col'), side=e.get('side'), nrm=e.get('nrm'), serves=e.get('serves'), face=e['face'], ckt=e['ckt_label'])
                           for e in EM if e.get('room') == 'EXT'],
                    bh=BH, routes=[r_['id'] for r_ in em_routes if r_.get('ext')], normal=ext_norm, uo_req=EXT_UO, ckt=code_(c_x), cable=c_x['cable_type'],
                    stairs={k_: dict(box=v_['box'], walk=v_['walk'], flats=[list(f_) for f_ in v_['flats']], src=v_['src']) for k_, v_ in XG['stairs'].items()},
                    ramp=dict(box=XG['ramp']['box'], runs=[list(r_) for r_ in XG['ramp']['runs']]) if XG['ramp'] else None, photocell=pcs_,
                    control=f"{code_(c_x)} (PC): photocell PC-S อนุกรม time switch TS PC ใน CP-L / ตั้ง time switch ให้ตัดหลังปิดทำการ + 30 นาทีเท่านั้น ห้ามตัดในเวลาเปิดทำการ (ช่วงมืด photocell สั่งเปิด) / "
                            f"แบตเตอรี่ EMB DLE ชาร์จจาก L ถาวรของ {code_(c_x)} ต่อก่อนคอนแทคเตอร์ ไม่ผ่าน photocell / time switch: ไฟดับหรือ MCB {code_(c_x)} ตัด → ไฟฉุกเฉินภายนอกติด")
    out = dict(ext_exit=ext_exit, em_rule=dict(top=EM_TOP_GAP, body=EM_BODY, ex_top=EX_TOP_GAP, ex_h=EX_H, head=HEAD_EM, tol=MOUNT_TOL), em_lux=dict(routes=em_routes, crit=ROUTE_LUX, data=EMF, mf=EM_MF), clash=clash, lighting=rows, spd=spd, ud_sleeve=ud_sleeve, fills=fills, dl_water=dl_water, ef=ef, cf=[list(c_) for c_ in cf], cf_sw=cf_sw, acall=acall, alarm=al, lights=lights, switches=switches, sf_row=sf_row, cw1_ev=cw1_ev, mounts=mounts, hvls=hvls, cw_rule=dict(clear=CW_CLEAR, reach=CW_REACH), EM=EM, EX=EX, FE=FE, fe_max_dist=round(worst, 1), outlets=outlets, circuits=circuits, feeders=feeders, loads=loads,
               service=svc, vd_total=round(vd_tot, 2),
               d02_mount=dict(head=d02_head, em_z=next([e['z'], e['zt']] for e in EM if e.get('frame') == 'D02'), ex_z=next([e['zb'], e['zt']] for e in EX if e.get('frame') == 'D02'),
                              ex_h=next(e['h'] for e in EX if e.get('frame') == 'D02'), fe_z=next(f['z'] for f in FE if 'D02' in (f.get('face') or '')), frame_req=D02_FRAME,
                              basis='หัววงกบ D02 = ใต้ท้องริบบิ้น - 0.02 (ตาราง A-602 ค่าต่ำสุดตลอดความกว้างประตู)', route=d02_route, frame_hollow=d02_route['frame_hollow']['min_clear_mm'],
                              route_desc=D02_ROUTE_DESC(d02_route, em_r, d02_head)), grounding=grounding, lps=lps, ac=E['ac_points'],
               mdb=dict(at=[6.6, 89.1], name='MDB', desc='ตู้ควบคุมไฟฟ้าหลัก + มิเตอร์ย่อย M-L / M-G / M-E', mount=dict(mdb_fit, wall='W1-04', room='R05', axis='y', size=[0.80, 1.20, 0.30])),
               modules=dict(rule=MOD, txt=MOD_TXT, encl=[list(e_) for e_ in ENCL], top=BOARD_TOP, ws=WS_DEPTH))
    os.makedirs(os.path.join(proj.CD, 'calc'), exist_ok=True)
    json.dump(out, open(os.path.join(proj.CD, 'calc', 'E_calc.json'), 'w'), ensure_ascii=False, indent=1)
    md(out); P['E'] = out
    return out

def md(o):
    L = ['# รายการคำนวณไฟฟ้า Active Space Hat Yai eco lean', '', 'มาตรฐาน: มาตรฐานการติดตั้งทางไฟฟ้าสำหรับประเทศไทย วสท. 2564, ข้อกำหนด กฟภ., กฎกระทรวงฉบับที่ 39 (ไฟฉุกเฉิน ป้ายทางออก ถังดับเพลิง)', '',
         '## แสงสว่าง (lumen method, MF 0.8)', '', '| ห้อง | ชื่อ | พื้นที่ | โคม | ลักซ์เป้า | จำนวน | ลักซ์ได้ | W |', '|---|---|---|---|---|---|---|---|']
    for r in o['lighting']: L.append(f"| {r['room']} | {r['name']} | {r['area']} | {r['type']} | {r['lux']} | {r['n']} | {r['E']} | {r['W']} |")
    cr_ = o['em_lux']['crit']
    L += ['', f"## ไฟฉุกเฉินบนทางหนีไฟ (วิธีจุด ทุก {cr_['step']} ม. MF {o['em_lux']['mf']}: เฉลี่ย ≥ {cr_['avg']} lux ทุกจุด ≥ {cr_['min']} lux สูง/ต่ำ ≤ {cr_['ratio']})", '',
          '| ทาง | เส้นทาง | ชั้น | ยาว ม. | จุด | ต่ำสุด | เฉลี่ย | สูงสุด | สูง/ต่ำ |', '|---|---|---|---|---|---|---|---|---|']
    for r in o['em_lux']['routes']: L.append(f"| {r['id']} | {r['name']} | {r['level']} | {r['L']} | {r['n']} | {r['min']} | {r['avg']} | {r['max']} | {r['ratio']} |")
    L += ['', '| ชนิด | lm (ฉุกเฉิน) | I คงที่ถึง / ศูนย์ที่ (องศา) | สูงตัวโคม ม. |', '|---|---|---|---|']
    for k_, d_ in o['em_lux']['data'].items(): L.append(f"| {k_} | {d_['lm']} | {d_['g'][0]} / {d_['g'][1]} | {d_['body']} |")
    x_ = o['ext_exit']
    L += ['', f"## ทางหนีไฟภายนอก (D01 / D02 → บันได ST1 ST2 / ทางลาด RP1 → ลาน) แสงสว่างปกติ (วิธีจุด bulkhead {x_['bh']['lm']} lm MF 0.8)", '',
          '| พื้นที่ | ตร.ม. | ระดับ | โคม | เฉลี่ย lux | ต่ำสุด | Uo |', '|---|---|---|---|---|---|---|']
    for r in x_['normal']: L.append(f"| {r['name']} | {r['area']} | {r['z'][0]:+.2f}..{r['z'][1]:+.2f} | {r['n']} | {r['avg']} | {r['min']} | {r['uo']} |")
    if x_['photocell']: L += ['', x_['photocell']['desc']]
    L += ['', x_['control']]
    L += ['', f"ถังดับเพลิง {len(o['FE'])} ถัง ระยะไกลสุดจากจุดใดในชั้นล่างถึงถัง {o['fe_max_dist']} ม. (เกณฑ์ ≤ 45 ม.)", '',
          '## ตู้ไฟฟ้าย่อย', '', '| ตู้ | ต่อ kW | demand kW | I (A) | เบรกเกอร์ | สาย (มม.²) | ดิน | VD % | โมดูล DIN |', '|---|---|---|---|---|---|---|---|---|']
    for f in o['feeders']: L.append(f"| {f['db']} | {f['connected_kw']} | {f['demand_kw']} | {f['I']} | {f['brk']} AT 3P | 4x{f['cable']} | {f['gnd']} | {f['vd']} | {f['ways']} ({f['encl']['rows']}x{f['encl']['per']}) ใช้ {f['used']} สำรอง {f['spare']} |")
    s = o['service']
    L += ['', f"ความต้องการไฟฟ้ารวม {s['demand_kw']} kW = {s['kva']} kVA, I {s['I']} A, เบรกเกอร์เมน {s['main_brk']} AT, สายเมน {s['parallel']}x(4x{s['cable']}) มม.² + G {s['gnd']} มม.², VD {s['vd']} %", '',
          f"แรงดันตกรวมสูงสุด {o['vd_total']} % (เกณฑ์ ≤ 5 %)", '', s['transformer'], '']
    open(os.path.join(proj.CD, 'calc', 'E_calc.md'), 'w').write('\n'.join(L))

if __name__ == '__main__':
    o = run()
    for r in o['lighting']: print(r)
    for f in o['feeders']: print({k: f[k] for k in ('db', 'connected_kw', 'demand_kw', 'I', 'brk', 'cable', 'vd', 'ways', 'n', 'phase_kw')})
    print(o['service']); print('vd tot', o['vd_total'], 'fe dist', o['fe_max_dist'], 'circuits', len(o['circuits']))
    print([ (c['desc'], c['brk'], c['cable'], c['vd']) for c in o['circuits'] if c['vd'] is None or c['vd'] > 3])
