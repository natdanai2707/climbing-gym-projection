# Economy plan: fixings for items that hang in the air in design/base (construction audit, 6 Dec 2026).
# Input: support_eco.json = audit_support.py on the eco build without this step (items with no load path to the ground).
# Per item:
#   - services and light fittings with free roof space above: M10 galvanised hanger rods from the item's top up to the
#     roof steel (structure/out_eco layout.json). Under a rafter (|dy| <= 60 mm) the rod goes to its bottom flange;
#     under the purlins a 41x41 strut channel is fixed across the two neighbouring purlins
#     (0.12 m past each) and the rod goes to the strut. Small items (<= 0.7 m): one rod at the top centre; wide units: 4 rods near the corners;
#     long items: rods at both ends and every <= 1.5 m.
#   - wall accessories (WC bars): a 10 mm bracket to the nearest wall face within 0.6 m.
#   - display stock inside the lobby fridge / shelf (bottles, caps, labels) is FF&E, left as modelled.
import os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
LAYOUT = os.path.join(HERE, '..', '..', 'structure', 'out_eco', 'layout.json')
ROD = 'services#(0.7, 0.72, 0.74)|0.45|1|0|0'
FFE = ('aqua', 'Tapa', 'Aluminium-matte', 'Material3', 'Glass_Window')     # fridge stock / coplanar glass sliver

def _tris(C):
    TT = []; ID = []
    for ci, ch in enumerate(C):
        if len(ch['f']) == 0 or ch['k'].startswith('site'): continue
        P = ch['v'][ch['f']]
        for ti, t in enumerate(ch['inst'] if ch['inst'] is not None else [np.zeros(3)]):
            TT.append(P + t); ID.append(np.full(len(P), ci * 100000 + ti))
    TT = np.concatenate(TT); return TT, TT.min(1), TT.max(1), np.concatenate(ID)

def _ray(TT, MN, MX, o, d, own=None):
    if d[0] == 0 and d[1] == 0:
        m = (MN[:, 0] <= o[0] + 1e-6) & (MX[:, 0] >= o[0] - 1e-6) & (MN[:, 1] <= o[1] + 1e-6) & (MX[:, 1] >= o[1] - 1e-6)
    else:
        m = np.ones(len(TT), bool)
        for a in range(3):
            if d[a] == 0: m &= (MN[:, a] <= o[a] + 1e-6) & (MX[:, a] >= o[a] - 1e-6)
    if own is not None: m &= ~own
    T = TT[m]
    if len(T) == 0: return None
    e1 = T[:, 1] - T[:, 0]; e2 = T[:, 2] - T[:, 0]; p = np.cross(d, e2); det = (e1 * p).sum(1); ok = np.abs(det) > 1e-12
    inv = np.where(ok, 1 / np.where(ok, det, 1), 0); s = o - T[:, 0]; u = (s * p).sum(1) * inv; q = np.cross(s, e1)
    v = (d * q).sum(1) * inv; t = (e2 * q).sum(1) * inv
    hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-4)
    return float(t[hit].min()) if hit.any() else None

def _pdist(p, T):
    """distance from point p to the nearest of triangles T (closest point on triangle, Ericson)"""
    best = np.inf
    for a, b, c in T:
        ab, ac, ap = b - a, c - a, p - a
        d1, d2 = ab @ ap, ac @ ap
        if d1 <= 0 and d2 <= 0: q = a
        else:
            bp = p - b; d3, d4 = ab @ bp, ac @ bp
            if d3 >= 0 and d4 <= d3: q = b
            else:
                vc = d1 * d4 - d3 * d2
                if vc <= 0 and d1 >= 0 and d3 <= 0: q = a + ab * (d1 / (d1 - d3))
                else:
                    cp = p - c; d5, d6 = ab @ cp, ac @ cp
                    if d6 >= 0 and d5 <= d6: q = c
                    else:
                        vb = d5 * d2 - d1 * d6
                        if vb <= 0 and d2 >= 0 and d6 <= 0: q = a + ac * (d2 / (d2 - d6))
                        else:
                            va = d3 * d6 - d5 * d4
                            if va <= 0 and (d4 - d3) >= 0 and (d5 - d6) >= 0: q = b + (c - b) * ((d4 - d3) / ((d4 - d3) + (d5 - d6)))
                            else:
                                den = 1 / (va + vb + vc); q = a + ab * (vb * den) + ac * (vc * den)
        best = min(best, float(np.linalg.norm(p - q)))
    return best

def _box(V, F, x0, x1, y0, y1, z0, z1):
    b = len(V)
    for z in (z0, z1):
        for y in (y0, y1):
            for x in (x0, x1): V.append((x, y, z))
    F += [(b + i, b + j, b + k) for i, j, k in ((0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4), (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5))]

def _strut(V, F, a, b, w=0.041):
    """41x41 channel (solid box) from a to b (both at the channel's top centreline), running along x"""
    a = np.array(a, float); b = np.array(b, float); u = (b - a) / np.linalg.norm(b - a); s = np.array([0, 1.0, 0]); n = np.cross(u, s)
    if n[2] > 0: n = -n                                              # n points down
    base = len(V)
    for p in (a, b):
        for dn in (0, w):
            for ds in (-w / 2, w / 2): V.append(tuple(p + n * dn + s * ds))
    F += [(base + i, base + j, base + k) for i, j, k in ((0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3))]

def _steel():
    L = json.load(open(LAYOUT)); SEC = L['sections']; P = []; R = []
    for m in L['members']:
        p0, p1 = np.array(m['p0']), np.array(m['p1']); h = SEC[m['sec']]['h'] / 1000
        if m['sys'] in ('ROOF',) and m.get('grp') in ('PUR', 'PUR9') and abs(p0[0] - p1[0]) < 1e-3:
            P.append((p0[0], min(p0[1], p1[1]), max(p0[1], p1[1]), p0[2] - h / 2))
        if m['sys'] == 'MAIN' and 'rafter' in m['role'] and abs(p0[1] - p1[1]) < 1e-3:
            R.append((p0[1], min(p0[0], p1[0]), max(p0[0], p1[0]), p0, p1, h))
    return P, R

def _support(x, y, P, R):
    """(z of the fixing face, how, strut) for a hanger at x,y. Purlins (Z / C, flanges off the centreline): always a
    41x41 strut across the two purlins either side, running 0.12 m past each so it passes under the whole bottom flange"""
    for (yr, xa, xb, p0, p1, h) in R:
        if abs(y - yr) <= 0.06 and xa <= x <= xb:
            z = p0[2] + (p1[2] - p0[2]) * (x - p0[0]) / (p1[0] - p0[0]) - h / 2; return z, 'rafter', None
    cov = sorted([p for p in P if p[1] - 1e-6 <= y <= p[2] + 1e-6], key=lambda p: p[0])
    if len(cov) < 2: return None, 'none', None
    lo = [p for p in cov if p[0] <= x]; hi = [p for p in cov if p[0] > x]
    if not lo: a, b = cov[0], cov[1]
    elif not hi: a, b = cov[-2], cov[-1]
    else: a, b = lo[-1], hi[0]
    if b[0] - a[0] > 2.0: return None, 'none', None
    zl = lambda xx: a[3] + (b[3] - a[3]) * (xx - a[0]) / (b[0] - a[0]) + 0.002       # strut top, 2 mm into the flange
    x0, x1 = a[0] - 0.12, b[0] + 0.12
    return zl(x) - 0.041, 'strut', ((x0, y, zl(x0)), (x1, y, zl(x1)))

def _points(top):
    """hanger points from the item's top vertices"""
    mn, mx = top.min(0), top.max(0); ext = mx - mn
    c = (mn + mx) / 2
    if ext[:2].max() <= 0.7: return [c]
    if ext[:2].min() > 0.6:
        i = 0.12; return [np.array([x, y, mx[2]]) for x in (mn[0] + i, mx[0] - i) for y in (mn[1] + i, mx[1] - i)]
    ax = int(np.argmax(ext[:2])); n = int(np.ceil(ext[ax] / 1.5)) + 1; out = []
    for k in range(n):
        t = mn[ax] + 0.05 + (ext[ax] - 0.10) * k / (n - 1)
        near = top[np.argsort(np.abs(top[:, ax] - t))[:1]][0]          # a real top vertex near that station
        out.append(near.copy())
    return out

def apply(mats, C):
    items = json.load(open(os.path.join(HERE, 'support_eco.json')))
    if ROD not in mats: mats[ROD] = dict(color=[0.7, 0.72, 0.74], rough=0.45, metal=1.0, glass=0.0, emit=0.0, names=['GALV_hanger_M10_strut_41'])
    TT, MN, MX, ID = _tris(C); P, R = _steel()
    V, F = [], []; rep = dict(hung=0, rods=0, struts=0, brackets=0, ffe=0, left=[])
    for it in items:
        if any(any(s in n for s in FFE) for n in it['names']): rep['ffe'] += 1; continue
        mn = np.array(it['min']); mx = np.array(it['max'])
        # top vertices of the item (all its parts, instanced ones included)
        vv = []; own = np.zeros(len(TT), bool)
        for L, k, ci, ti, a, b in it['parts']:                         # chunk index in the saved file; match by key + box
            for cidx, ch in enumerate(C):
                if ch['k'] != k or (ch['inst'] is None) != (ti is None) or len(ch['f']) == 0: continue
                if ti is not None and ti >= len(ch['inst']): continue
                Vc = ch['v'] + (ch['inst'][ti] if ti is not None else 0)
                sel = np.all((Vc >= np.array(a) - 0.002) & (Vc <= np.array(b) + 0.002), 1)
                if sel.sum() >= 3:
                    vv.append(Vc[sel]); cj = cidx * 100000 + (ti or 0)
                    own |= (ID == cj) & np.all((MN >= np.array(a) - 0.002) & (MX <= np.array(b) + 0.002), 1); break
        vv = np.concatenate(vv); top = vv[vv[:, 2] >= mx[2] - 0.02]
        up = _ray(TT, MN, MX, np.array([(mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, mx[2] - 0.001]), np.array([0, 0, 1.0]), own)
        if 'WC_Steel' in ' '.join(it['names']) or up is None:
            c = (mn + mx) / 2; best = None
            for dv in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)):
                for o in (c, np.array([mn[0], mn[1], c[2]]), np.array([mx[0], mx[1], c[2]])):
                    t = _ray(TT, MN, MX, o, np.array(dv, float), own)
                    if t is not None and (best is None or t < best[0]): best = (t, dv, o)
            if best and best[0] < 0.6:
                t, dv, o = best
                for e in (mn, mx):                                     # a bracket at each end of the bar
                    p = np.array([e[0], e[1], c[2]]) if dv[0] == 0 else np.array([c[0], e[1], c[2]])
                    p = np.where(np.array(dv) != 0, o, p); q = p + np.array(dv) * (t + 0.003)
                    _box(V, F, min(p[0], q[0]) - 0.005, max(p[0], q[0]) + 0.005, min(p[1], q[1]) - 0.005, max(p[1], q[1]) + 0.005, c[2] - 0.005, c[2] + 0.005)
                rep['brackets'] += 1; continue
            rep['left'].append((it['names'][:1], it['min'])); continue
        ok = 0
        for p in _points(top):
            z, how, st = _support(p[0], p[1], P, R)
            if z is None or z <= p[2] + 0.02: continue
            hit = _ray(TT, MN, MX, np.array([p[0], p[1], p[2] - 0.01]), np.array([0, 0, 1.0]), own)
            if hit is not None and hit <= 0.03: rep['contact'] = rep.get('contact', 0) + 1; ok += 1; continue   # sits on a part
            if hit is not None: hit -= 0.012
            if hit is not None and p[2] + 0.002 + hit < z - 0.01:       # another part in the way (its own fixing is done
                z, st = p[2] + 0.002 + hit, None; rep['to_part'] = rep.get('to_part', 0) + 1   # separately): rod ends on it
            mid = np.array([p[0], p[1], (p[2] + z) / 2]); r_ = 0.008
            cand = ~own & np.all((MN <= mid + r_) & (MX >= mid - r_), 1)
            if cand.any() and _pdist(mid, TT[cand]) <= r_:                     # the rod would run inside an existing rod/tube
                rep['contact'] = rep.get('contact', 0) + 1; ok += 1; continue
            if st:
                _strut(V, F, st[0], st[1]); rep['struts'] += 1
            _box(V, F, p[0] - 0.005, p[0] + 0.005, p[1] - 0.005, p[1] + 0.005, p[2] - 0.003, z); ok += 1
        if ok: rep['hung'] += 1; rep['rods'] += ok
        else: rep['left'].append((it['names'][:1], it['min']))
    if V: C.append(dict(k=ROD, v=np.array(V, float), f=np.array(F, np.int64), inst=None))
    return rep
