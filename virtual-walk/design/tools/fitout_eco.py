# Economy plan: fit-out moves so the architecture clears the real steel (construction audit, 6 Dec 2026).
# design/base was drawn without girts and with walls as thin planes; the lean steel (structure/out_eco) shows where
# finishes must sit. Applied after climbwall.apply (holds exist) and before steel_eco.apply.
#  1. rear climbing wall (x 16.91, y 69.3-77.3, z 1-13) was painted on the inner face of the rear wall, where the girts
#     (C200, inner face x 16.78) and column B/2 (inner flange x 16.455) stand. The climbing face moves forward to
#     x = column inner flange - 70 mm (50 mm steel standoff frame + 18 mm ply), with its holds; the gap to the wall is
#     closed with painted ply returns along every free edge.
#  2. ledge between the under-deck wall and the wall above the deck (y 68.0-69.8, top +6.0): the deck joists H300
#     (top +6.16) run through it. Ledge top raised to +6.18 so the joists sit inside the wall cavity.
#  3. holds that still intersect a steel member are taken off (re-set elsewhere by the route setter).
#  4. Edge zone rack run along the rear wall (y 108.2-117.0): it stood inside column B/7 (y 110.65); the whole run moves
#     forward clear of the inner flange (wall mirrors stay on the wall).
#  5. ground-floor walls under the co-working mezz stop at the underside of the mezz beams above them (eco mezz 6 Dec 2026:
#     beams on the wall lines, columns inside the walls).
import os, json, numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
HERE = os.path.dirname(os.path.abspath(__file__))
LAYOUT = os.path.join(HERE, '..', '..', 'structure', 'out_eco', 'layout.json')
XW = 16.908                       # inner face of the rear wall as drawn
REAR_Y = (69.25, 77.35)
LEDGE = (-1.5, 12.3, 68.0, 70.40, 5.95, 6.175, 6.18)   # ledge + foot of the wall above the deck (y 69.9-70.35)
XR = 16.77                        # back edge of the returns: stop at the girt inner face (C200, 16.78), fixed to the girts
RACK = (15.6, 16.95, 108.2, 117.0, 0.95, 3.5)          # the whole rack run along the rear wall (moves as one)
RACK_SKIP = ('Mirror', 'WC_', 'Concrete')

def _name(mats, k): return ((mats.get(k) or {}).get('names') or ['?'])[0]

def _comps(V, F):
    Vr = np.round(V, 4); u, inv = np.unique(Vr, axis=0, return_inverse=True); inv = inv.ravel(); Fi = inv[F]
    r = np.concatenate([Fi[:, 0], Fi[:, 1]]); c = np.concatenate([Fi[:, 1], Fi[:, 2]])
    _, lb = connected_components(coo_matrix((np.ones(len(r)), (r, c)), shape=(len(u), len(u))), directed=False)
    return lb[inv]                                      # component label per original vertex

def _steel_boxes():
    L = json.load(open(LAYOUT)); SEC = L['sections']; out = []
    for m in L['members']:
        s = SEC[m['sec']]; p0 = np.array(m['p0'], float); p1 = np.array(m['p1'], float); d = p1 - p0; Lm = np.linalg.norm(d)
        if Lm < 1e-6: continue
        u = d / Lm; w = np.array(m.get('web', [0, 0, 1]), float); w = w - u * (w @ u)
        if np.linalg.norm(w) < 1e-6: w = np.cross(u, [1, 0, 0]) if abs(u[0]) < 0.9 else np.cross(u, [0, 1, 0])
        w /= np.linalg.norm(w); f = np.cross(u, w)
        h = s['h'] / 1000; b = s.get('b', s['h']) / 1000
        out.append((p0, u, w, f, Lm, h / 2, b / 2, m['id']))
    return out

def _hits_steel(P, boxes, tol=0.005):
    for p0, u, w, f, Lm, hh, hb, mid in boxes:
        q = P - p0; a = q @ u; bw = q @ w; bf = q @ f
        if np.any((a > -tol) & (a < Lm + tol) & (np.abs(bw) < hh + tol) & (np.abs(bf) < hb + tol)): return mid
    return None

def apply(mats, C):
    rep = {}
    L = json.load(open(LAYOUT)); SEC = L['sections']
    colB = [m for m in L['members'] if m['sys'] == 'MAIN' and 'portal column B/' in m['role'] and REAR_Y[0] - 1 <= m['p0'][1] <= REAR_Y[1] + 1]
    XN = round(min(m['p0'][0] - SEC[m['sec']]['h'] / 2000 for m in colB) - 0.07, 3)
    rep['rear_face_x'] = XN
    CW = [ch for ch in C if ch['k'].startswith('climb') and ch['inst'] is None and _name(mats, ch['k']).startswith('CW_')]
    HOLD = [ch for ch in C if ch['k'].startswith('climb') and ch['inst'] is None and not _name(mats, ch['k']).startswith('CW_')]
    # ---- 1. rear climbing face forward: only the faces in the wall plane move (their vertices are copied), so the side
    #         and top faces of the climbing block keep running back to the wall and close the gap as returns
    moved = 0
    for ch in CW:
        V, F = ch['v'], ch['f']
        if len(F) == 0: continue
        P = V[F]; n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); nl = np.linalg.norm(n, axis=1); nx = np.abs(n[:, 0]) / np.maximum(nl, 1e-12)
        rear = (nx > 0.99) & np.all(P[:, :, 0] >= XW - 0.06, 1) & np.all((P[:, :, 1] >= REAR_Y[0]) & (P[:, :, 1] <= REAR_Y[1]), 1)
        if not rear.any(): continue
        idx = np.unique(F[rear]); new = V[idx].copy(); new[:, 0] = XN
        remap = -np.ones(len(V), np.int64); remap[idx] = len(V) + np.arange(len(idx))
        F2 = F.copy(); F2[rear] = remap[F[rear]]
        ch['v'] = np.concatenate([V, new]); ch['f'] = F2; moved += int(rear.sum())
    rep['rear_faces_moved'] = moved
    nr = 0                                              # returns stop in front of the girts (no notching on site)
    for ch in CW:
        V = ch['v']; sel = (V[:, 0] >= XW - 0.06) & (V[:, 1] >= REAR_Y[0]) & (V[:, 1] <= REAR_Y[1])
        if sel.any(): ch['v'] = V.copy(); ch['v'][sel, 0] = XR; nr += int(sel.sum())
    rep['return_verts_to_girt'] = nr
    dx = XN - XW; nh = 0
    for ch in HOLD:
        lab = _comps(ch['v'], ch['f']); V = ch['v'] = ch['v'].copy()
        for l in np.unique(lab):
            s = lab == l; P = V[s]
            if P[:, 0].min() >= 16.0 and P[:, 0].max() >= XW - 0.06 and REAR_Y[0] - 0.2 <= P[:, 1].mean() <= REAR_Y[1] + 0.2:
                V[s, 0] += dx; nh += 1
    rep['rear_holds_moved'] = nh
    # ---- 2. ledge top over the deck joists
    x0, x1, y0, y1, z0, z1, zt = LEDGE; nl = 0
    for ch in CW:
        V = ch['v']; sel = (V[:, 0] >= x0) & (V[:, 0] <= x1) & (V[:, 1] >= y0) & (V[:, 1] <= y1) & (V[:, 2] >= z0) & (V[:, 2] <= z1)
        if sel.any(): ch['v'] = V.copy(); ch['v'][sel, 2] = zt; nl += int(sel.sum())
    rep['ledge_verts_raised'] = nl
    # holds on the ledge lip (wall face y 68.29, z 6.0-6.3) follow the raised edge so they stay on the board
    nlh = 0
    for ch in HOLD:
        lab = _comps(ch['v'], ch['f']); V = ch['v'] = ch['v'].copy()
        for l in np.unique(lab):
            s = lab == l; P = V[s]; mn, mx = P.min(0), P.max(0)
            if mn[0] >= x0 and mx[0] <= x1 and y0 <= mn[1] and mx[1] <= 68.45 and z0 <= mn[2] < zt: V[s, 2] += zt - 6.0; nlh += 1
    rep['ledge_holds_raised'] = nlh
    # ---- 3. holds on steel
    boxes = _steel_boxes(); off = {}
    for ch in HOLD:
        lab = _comps(ch['v'], ch['f']); drop = np.zeros(len(ch['v']), bool)
        for l in np.unique(lab):
            s = lab == l; P = ch['v'][s]
            mn, mx = P.min(0), P.max(0)
            if (mx - mn).max() > 1.5: continue                                # big volumes are panels, not holds
            mid = _hits_steel(P, boxes)
            if mid: drop |= s; off[mid] = off.get(mid, 0) + 1
        if drop.any():
            keep = ~drop[ch['f']].any(1); ch['f'] = ch['f'][keep]
    rep['holds_off_steel'] = off
    # ---- 4. Edge rack clear of column B/7
    b7 = [m for m in L['members'] if m['sys'] == 'MAIN' and m['role'].endswith('column B/7')]
    xin = b7[0]['p0'][0] - SEC[b7[0]['sec']]['h'] / 2000 if b7 else 16.455
    rx0, rx1, ry0, ry1, rz0, rz1 = RACK; parts = []
    for ch in C:
        if not ch['k'].startswith('interior') or len(ch['f']) == 0 or any(t in _name(mats, ch['k']) for t in RACK_SKIP): continue
        if ch['inst'] is None:
            lab = _comps(ch['v'], ch['f'])
            for l in np.unique(lab):
                s = lab == l; P = ch['v'][s]; mn, mx = P.min(0), P.max(0)
                if mn[0] >= rx0 and mx[0] <= rx1 and mn[1] >= ry0 and mx[1] <= ry1 and mn[2] >= rz0 and mx[2] <= rz1: parts.append((ch, s, None, mx[0]))
        else:
            P0 = ch['v']; mn0, mx0 = P0.min(0), P0.max(0)
            for i, t in enumerate(ch['inst']):
                mn, mx = mn0 + t, mx0 + t
                if mn[0] >= rx0 and mx[0] <= rx1 and mn[1] >= ry0 and mx[1] <= ry1 and mn[2] >= rz0 and mx[2] <= rz1: parts.append((ch, None, i, mx[0]))
    if parts:
        shift = min(0.0, xin - 0.01 - max(p[3] for p in parts))
        for ch, s, i, _ in parts:
            if s is not None: ch['v'] = ch['v'].copy(); ch['v'][s, 0] += shift
            else: ch['inst'] = ch['inst'].copy(); ch['inst'][i, 0] += shift
        rep['rack_parts_moved'] = len(parts); rep['rack_shift'] = round(shift, 3)
    # ---- 5. wall tops under the mezz beams
    nw = 0
    GB_ = [(m['p0'][2] - SEC[m['sec']]['h'] / 2000 - 0.005, m['p0'][2] + SEC[m['sec']]['h'] / 2000) for m in L['members']
           if m['sys'] == 'WALL' and m['pre'] == 'G' and m['p0'][0] > 16.5 and 3.3 < m['p0'][2] < 4.3]
    for m in L['members']:
        if m['sys'] != 'CM' or m['pre'] not in ('B', 'J'): continue
        s_ = SEC[m['sec']]; p0 = np.array(m['p0']); p1 = np.array(m['p1']); ax = 0 if abs(p1[0] - p0[0]) > abs(p1[1] - p0[1]) else 1
        zt_ = p0[2] + s_['h'] / 2000; zb_ = p0[2] - s_['h'] / 2000; c_ = p0[1 - ax]; hb = s_['b'] / 2000 + 0.06
        lo, hi = min(p0[ax], p1[ax]), max(p0[ax], p1[ax])
        for ch in C:
            if not ch['k'].startswith('interior') or ch['inst'] is not None or len(ch['v']) == 0: continue
            nm = _name(mats, ch['k'])
            if any(t in nm for t in ('Glass', 'Cristal', 'Mirror')): continue
            V = ch['v']; sel = (np.abs(V[:, 1 - ax] - c_) < hb) & (V[:, ax] >= lo - 0.5) & (V[:, ax] <= hi + 0.5) & (V[:, 2] > zb_ + 0.002) & (V[:, 2] < zt_ - 0.005) & (V[:, 2] > 3.3)
            if sel.any():
                ch['v'] = V.copy(); ch['v'][sel, 2] = zb_; nw += int(sel.sum())
                for g0, g1 in GB_:      # wall end at the rear wall: notched under the girt (7 Dec 2026: shallower mezz beam)
                    e_ = sel & (V[:, 0] > XR - 0.005) & (ch['v'][:, 2] > g0); ch['v'][e_, 2] = g0
    rep['wall_tops_to_mezz_beams'] = nw
    # ---- 6. co-working (+4.2, grid 4-5) is air-conditioned: the grid 5 glass screen stops at its head (+6.30) and the space
    #         above stood open to the Edge zone up to the roof. A gypsum head wall closes it (Surf 8 Dec 2026): C75 studs
    #         @600 + 12 mm gypsum both faces, on the glass line, glass head to the roof sheet underside, cut around the steel
    #         that passes through (bay 5-6 purlins, eave strut) and sealed there with foam / flashing.
    rep['ac_head_wall_m2'] = round(_head_wall(mats, C, L, SEC), 2)
    # ---- 7. the ribbon top is open inside the building (eco12), so the box is capped on the two gable wall lines: no air path
    #         along the box to its outdoor ends. 12 mm gypsum, cut around the edge members, sealed.
    rep['ribbon_caps_m2'] = _rib_caps(mats, C)
    # ---- 8. front facade soffit (single metal sheet under the upper wall, +3.4..+4.2): no top board, the light-gauge frame
    #         on its back is left open to the space above (Surf 8 Dec 2026) and drawn: C-line runners across the soffit @1.2 m
    rep['soffit_runners'] = _soffit_frame(mats, C)
    return rep

HW = dict(x=(-0.09, 16.91), y=(97.565, 97.665), z0=6.30, ridge=6.0, us_ridge=8.113, slope=np.tan(np.radians(5.0)),
          # eco12b (Surf 8 Dec 2026): west of the glass the void over the facade soffit (+4.2) ran open from the co-working to
          # the Edge zone; the wall carries on to the facade inner face, down to the soffit, and to the ribbon underside
          # (+3.6) in the 0.1 m strip between the soffit edge and the glass end (x -2.05 .. -1.95)
          xf=-4.89, soffit=4.20, gl=(-2.05, -1.95), rib_us=3.60)
HW_KEY = 'interior#(0.85, 0.84, 0.8)|0.9|0|0|0'
RIB_CAP_Y = (68.15, 117.0)                               # inside the south / north gable cladding

def _head_wall(mats, C, L, SEC):
    from shapely.geometry import Polygon
    x0, x1 = HW['x']; z0 = HW['z0']
    us = lambda x: HW['us_ridge'] - HW['slope'] * abs(x - HW['ridge'])      # roof sheet underside (model/eco roof faces)
    xf = HW['xf']; ga, gb = HW['gl']
    return _panel_y(mats, C, Polygon([(xf, HW['soffit']), (ga, HW['soffit']), (ga, HW['rib_us']), (gb, HW['rib_us']), (gb, z0), (x0, z0),
                                      (x1, z0), (x1, us(x1)), (HW['ridge'], us(HW['ridge'])), (xf, us(xf))]), HW['y'],
                    HW_KEY, 'GYP_head_wall_AC', [0.85, 0.84, 0.8])

def _rib_caps(mats, C):
    """gypsum caps across the ribbon box on the gable wall lines (inside face), cut around the ribbon frame"""
    from shapely.geometry import box
    G = [ch for ch in C if ch['inst'] is None and len(ch['f']) and 'GYP_board_painted_red' in ((mats.get(ch['k']) or {}).get('names') or [])]
    P = np.concatenate([ch['v'][ch['f']] for ch in G]); a = 0.0
    for yc in RIB_CAP_Y:
        s = (P[:, :, 1].min(1) <= yc) & (P[:, :, 1].max(1) >= yc); Q = P[s].reshape(-1, 3)
        a += _panel_y(mats, C, box(Q[:, 0].min(), Q[:, 2].min(), Q[:, 0].max(), Q[:, 2].max()), (yc - 0.006, yc + 0.006),
                      'interior#(0.25, 0.025, 0.025)|0.9|0|0|0', 'GYP_board_painted_red', None)
    return round(a, 2)

def _panel_y(mats, C, wall, yb, key, name, color):
    """a wall panel in a y band from an (x, z) outline, cut around every steel member passing through it"""
    import shapely
    from shapely.geometry import MultiPoint
    y0, y1 = yb; bx = wall.bounds
    for p0, u, w, f, Lm, hh, hb, mid in _steel_boxes():
        a, s, t = np.meshgrid(np.linspace(0, Lm, max(2, int(Lm / 0.02) + 1)), np.linspace(-hh, hh, 9), np.linspace(-hb, hb, 9), indexing='ij')
        P = p0 + a.reshape(-1, 1) * u + s.reshape(-1, 1) * w + t.reshape(-1, 1) * f
        P = P[(P[:, 1] > y0 - 0.01) & (P[:, 1] < y1 + 0.01) & (P[:, 0] > bx[0] - 0.3) & (P[:, 0] < bx[2] + 0.3) & (P[:, 2] > bx[1] - 0.3) & (P[:, 2] < bx[3] + 0.3)]
        if len(P) < 3: continue
        hull = MultiPoint(P[:, [0, 2]].tolist()).convex_hull.buffer(0.01, join_style=2)
        if hull.intersects(wall): wall = wall.difference(hull)
    V, F = [], []
    def quad(a, b, c, d):
        n = len(V); V.extend([a, b, c, d]); F.extend([[n, n + 1, n + 2], [n, n + 2, n + 3]])
    for poly in getattr(wall, 'geoms', [wall]):
        for tri in shapely.constrained_delaunay_triangles(poly).geoms:
            q = list(tri.exterior.coords)[:3]
            for yy in (y0, y1):
                n = len(V); V.extend([[px, yy, pz] for px, pz in q]); F.append([n, n + 1, n + 2] if yy == y0 else [n, n + 2, n + 1])
        for ring in [poly.exterior, *poly.interiors]:                     # edges and notch faces
            cs = list(ring.coords)
            for (ax, az), (bx_, bz) in zip(cs[:-1], cs[1:]): quad([ax, y0, az], [bx_, y0, bz], [bx_, y1, bz], [ax, y1, az])
    if key not in mats: mats[key] = dict(color=color, rough=0.9, metal=0.0, glass=0.0, emit=0.0, names=[name])
    C.append(dict(k=key, v=np.array(V, float), f=np.array(F, np.int64), inst=None))
    return float(wall.area)

SOF_KEY = 'interior#(0.7, 0.72, 0.74)|0.45|1|0|0'
BACK_KEY = 'wall#(0.4, 0.41, 0.4)|0.8|0|0|0'

def _back_clear(B, SB, edge=0.12, tol=0.01):
    """split triangles until every edge < edge, then drop those whose corners / centre touch a steel member"""
    while True:
        e = np.max(np.linalg.norm(B[:, [1, 2, 0]] - B, axis=2), 1); big = e > edge
        if not big.any(): break
        a, b, c = B[big, 0], B[big, 1], B[big, 2]; ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
        B = np.concatenate([B[~big], np.stack([a, ab, ca], 1), np.stack([ab, b, bc], 1), np.stack([ca, bc, c], 1), np.stack([ab, bc, ca], 1)])
    P = np.concatenate([B, B.mean(1, keepdims=True)], 1); hit = np.zeros(len(B), bool)
    lo, hi = P.reshape(-1, 3).min(0) - 1, P.reshape(-1, 3).max(0) + 1
    for p0, u, w, f, Lm, hh, hb, mid in SB:
        p1 = p0 + u * Lm; r = max(hh, hb) + 0.05
        if np.any(np.minimum(p0, p1) - r > hi) or np.any(np.maximum(p0, p1) + r < lo): continue
        q = P - p0; a = q @ u; bw = q @ w; bf = q @ f
        hit |= np.any((a > -tol) & (a < Lm + tol) & (np.abs(bw) < hh + tol) & (np.abs(bf) < hb + tol), 1)
    return B[~hit]

def _soffit_frame(mats, C):
    """C-line runners (38 x 12 galv, drawn 50 x 25) across the facade soffit at 1.2 m, laid on the sheet's back"""
    from shapely.geometry import Polygon, LineString
    from shapely.ops import unary_union
    T = []
    for ch in C:
        nm = ((mats.get(ch['k']) or {}).get('names') or ['?'])[0]
        if ch['inst'] is not None or not len(ch['f']) or nm != 'Material3#1' or not ch['k'].startswith('wall'): continue
        P = ch['v'][ch['f']]; c = P.mean(1); n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); l = np.linalg.norm(n, axis=1)
        s = (l > 1e-9) & (np.abs(n[:, 2]) > 0.9 * l) & (c[:, 0] > -5.1) & (c[:, 0] < -1.8) & (c[:, 1] > 67.5) & (c[:, 1] < 117.7) & (c[:, 2] > 3.2) & (c[:, 2] < 4.3)
        T.append(P[s])
    T = np.concatenate(T); U = unary_union([Polygon(t[:, :2]).buffer(0) for t in T])
    # eco14 (Surf 8 Dec 2026): the sheet's back (seen from inside, above) in the COLORBOND backer grey, so it reads as the back
    # of the exterior sheet, not as a ceiling: a copy of the soffit faces 1 mm up, facing up. White stays on the street side.
    B = T.copy(); B[:, :, 2] += 0.001
    nb = np.cross(B[:, 1] - B[:, 0], B[:, 2] - B[:, 0]); dn = nb[:, 2] < 0; B[dn] = B[dn][:, [0, 2, 1]]
    B = _back_clear(B, _steel_boxes())                    # split fine, pieces touching steel dropped (sheet notched there)
    if BACK_KEY not in mats: mats[BACK_KEY] = dict(color=[0.4, 0.41, 0.4], rough=0.8, metal=0.0, glass=0.0, emit=0.0, names=['Sheet_back_soffit'])
    C.append(dict(k=BACK_KEY, v=B.reshape(-1, 3), f=np.arange(len(B) * 3, dtype=np.int64).reshape(-1, 3), inst=None))
    def zat(x, y):
        A, B, Cc = T[:, 0], T[:, 1], T[:, 2]; v0 = B[:, :2] - A[:, :2]; v1 = Cc[:, :2] - A[:, :2]; v2 = np.array([x, y]) - A[:, :2]
        d = v0[:, 0] * v1[:, 1] - v0[:, 1] * v1[:, 0]; ok = np.abs(d) > 1e-12; dd = np.where(ok, d, 1)
        u = (v2[:, 0] * v1[:, 1] - v2[:, 1] * v1[:, 0]) / dd; w = (v0[:, 0] * v2[:, 1] - v0[:, 1] * v2[:, 0]) / dd
        m = ok & (u >= -1e-6) & (w >= -1e-6) & (u + w <= 1 + 1e-6)
        return float((A[m, 2] + u[m] * (B[m, 2] - A[m, 2]) + w[m] * (Cc[m, 2] - A[m, 2])).max()) if m.any() else None
    V, F = [], []
    def box(p, q, hw=0.025, h=0.025):
        p = np.array(p); q = np.array(q); d = q - p; L = np.linalg.norm(d)
        if L < 1e-6: return
        u = d / L; w = np.cross([0, 0, 1], u); w /= np.linalg.norm(w); n0 = len(V)
        for t in (p, q):
            for a, b in ((-1, 0), (1, 0), (1, 1), (-1, 1)): V.append(t + w * hw * a + np.array([0, 0, h * b + 0.002]))
        for a, b, c_, d_ in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (0, 3, 2, 1), (4, 5, 6, 7)):
            F.extend([[n0 + a, n0 + b, n0 + c_], [n0 + a, n0 + c_, n0 + d_]])
    SB = _steel_boxes()
    def clear(p, q):                 # runner piece stops short of any steel (ends on a cleat at the girt / column)
        P = np.array([np.array(p) + (np.array(q) - np.array(p)) * t + [0, dy, dz] for t in (0, 0.5, 1) for dy in (-0.03, 0.03) for dz in (0.0, 0.03)])
        return _hits_steel(P, SB, tol=0.01) is None
    nrun = 0; y0, y1 = U.bounds[1], U.bounds[3]
    for y in np.arange(np.ceil(y0 / 1.2) * 1.2, y1, 1.2):
        seg = U.intersection(LineString([(U.bounds[0] - 1, y), (U.bounds[2] + 1, y)]))
        for g in getattr(seg, 'geoms', [seg]):
            if g.is_empty or g.length < 0.3: continue
            (xa, _), (xb, _) = list(g.coords)[0], list(g.coords)[-1]
            xa, xb = sorted((xa, xb)); xa += 0.03; xb -= 0.03
            xs = np.linspace(xa, xb, max(2, int((xb - xa) / 0.1) + 1)); pts = [(x, y, zat(x, y)) for x in xs]
            pts = [p for p in pts if p[2] is not None]
            for p, q in zip(pts[:-1], pts[1:]):
                if clear(p, q): box(p, q)
            nrun += 1
    if SOF_KEY not in mats: mats[SOF_KEY] = dict(color=[0.7, 0.72, 0.74], rough=0.45, metal=1.0, glass=0.0, emit=0.0, names=['GALV_C-line_soffit'])
    C.append(dict(k=SOF_KEY, v=np.array(V, float), f=np.array(F, np.int64), inst=None))
    return nrun
