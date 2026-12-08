"""Economy plan, lean structure (Surf, 5 Dec 2026: lean V12): the walk model shows the steel as designed in
structure/out_eco/layout.json instead of the schematic frames of the architectural model.
  * removed: architectural 'structure' faces that lie on a lean main frame, deck, mezzanine or bridge line
  * added, true section shapes: main frames (built-up BH + rolled H, haunches), Z purlins @1.5 m, C girts,
    bracing, BD deck girders + mid column, co-working mezzanine beams, bridge
  * added: guards at the mezz west edge, walkway south edge and deck edges (posts, rails, infill bars)
  * removed (7 Dec 2026): architectural guard bars / rails standing on a structural guard line (no double rails)
  * kept from the architectural model: front ribbon frame (ribbon_eco), stairs, spiral rails
apply(mats, C) changes mats and C in place and returns a small report."""
import json, os, math, numpy as np
LAYOUT = os.environ.get('LAYOUT', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'structure', 'out_eco', 'layout.json'))
STL = 'structure#(0.1, 0.025, 0.025)|0.75|0|0|0'
GAL = 'structure#(0.7, 0.72, 0.74)|0.45|1|0|0'          # galvanised cold-formed purlins / girts
ADD = ('MAIN', 'ROOF', 'WALL', 'BRACE', 'BD', 'CM', 'BR', 'CY', 'RIB')   # CY: courtyard frame inside the side walls; RIB: ribbon frame, open top (eco12)
CUT = ('MAIN', 'BD', 'CM', 'BR')
CUT_R = 0.30
KEEP = [(-5.1, 0.0, 66.0, 119.5, 2.35, 4.3),             # front ribbon box (ribbon_eco frame)
        (-1.86, 0.01, 74.1, 76.85, 2.35, 4.15)]          # climbing-zone spiral

def _unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)
def _box(V, F, o, u, w, f, L, cw, cf, dw, df):
    b = len(V)
    for t in (0, L):
        for a in (-1, 1):
            for c in (-1, 1): V.append(o + u * t + w * (cw + a * dw / 2) + f * (cf + c * df / 2))
    for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 2, 6, 4), (1, 5, 7, 3), (0, 4, 5, 1), (2, 3, 7, 6)):
        F += [(b + q[0], b + q[1], b + q[2]), (b + q[0], b + q[2], b + q[3])]
def _prism(V, F, o, u, w, f, L, r, n=10):
    b = len(V)
    for k in range(n):
        a = 2 * math.pi * k / n
        for t in (0, L): V.append(o + u * t + w * r * math.cos(a) + f * r * math.sin(a))
    for k in range(n):
        i, j = 2 * k, 2 * ((k + 1) % n); F += [(b + i, b + j, b + j + 1), (b + i, b + j + 1, b + i + 1)]
    F += [(b, b + 2 * k, b + 2 * k + 2) for k in range(1, n - 1)] + [(b + 1, b + 2 * k + 3, b + 2 * k + 1) for k in range(1, n - 1)]
def _rects(p, z):
    """profile as rectangles (along web dir, across, size web dir, size across), metres"""
    h, b = p['h'] / 1000, p.get('b', p['h']) / 1000; tw = (p.get('tw') or 0) / 1000; tf = (p.get('tf') or p.get('tw') or 0) / 1000
    if p['t'] == 'H': return [(h / 2 - tf / 2, 0, tf, b), (-h / 2 + tf / 2, 0, tf, b), (0, 0, h - 2 * tf, tw)]
    if p['t'] == 'C':
        c = p['c'] / 1000
        if z:                                                       # Z: web on the line, flanges + lips to opposite sides
            e = b / 2 - tw / 2
            return [(0, 0, h, tw), (h / 2 - tw / 2, e, tw, b), (-h / 2 + tw / 2, -e, tw, b), (h / 2 - c / 2, 2 * e, c, tw), (-h / 2 + c / 2, -2 * e, c, tw)]
        return [(0, -b / 2 + tw / 2, h, tw), (h / 2 - tw / 2, 0, tw, b), (-h / 2 + tw / 2, 0, tw, b), (h / 2 - c / 2, b / 2 - tw / 2, c, tw), (-h / 2 + c / 2, b / 2 - tw / 2, c, tw)]
    if p['t'] == 'SHS': return [(h / 2 - tw / 2, 0, tw, b), (-h / 2 + tw / 2, 0, tw, b), (0, b / 2 - tw / 2, h - 2 * tw, tw), (0, -b / 2 + tw / 2, h - 2 * tw, tw)]
    if p['t'] == 'PL': return [(0, 0, h, p['b'] / 1000)]
    return None
def _member(V, F, m, p):
    o = np.array(m['p0'], float); u = _unit(np.subtract(m['p1'], m['p0'])); w = _unit(m['web']); w = _unit(w - u * (w @ u)); f = np.cross(u, w)
    rs = _rects(p, m['sys'] == 'ROOF' and m.get('grp') == 'PUR')
    if rs:
        for cw, cf, dw, df in rs: _box(V, F, o, u, w, f, m['L'], cw, cf, dw, df)
    else: _prism(V, F, o, u, w, f, m['L'], p['h'] / 2000, 12 if p['t'] == 'CHS' else 8)
    if m.get('hn'):                                                     # haunch web plate
        hn = m['hn']; y = m['p0'][1]; t = hn['tw'] / 2; b = len(V)
        A, B, Cc = (m['p0'][0], m['p0'][2]), (m['p1'][0], hn['top1']), (m['p0'][0], hn['top0'])
        for s in (-t, t):
            for q in (A, B, Cc): V.append(np.array([q[0], y + s, q[1]]))
        F += [(b, b + 1, b + 2), (b + 3, b + 5, b + 4), (b, b + 3, b + 4), (b, b + 4, b + 1), (b + 1, b + 4, b + 5), (b + 1, b + 5, b + 2), (b + 2, b + 5, b + 3), (b + 2, b + 3, b)]
def _in(P, bx): return (P[:, 0] >= bx[0]) & (P[:, 0] <= bx[1]) & (P[:, 1] >= bx[2]) & (P[:, 1] <= bx[3]) & (P[:, 2] >= bx[4]) & (P[:, 2] <= bx[5])

def apply(mats, C):
    L = json.load(open(LAYOUT)); SEC = L['sections']; M = [m for m in L['members'] if m['sys'] in ADD or (m['sys'] == 'MISC' and 'guard' in m['role']) or 'head landing' in m['role']]   # + mezz / walkway / deck guards (7 Dec 2026)
    assert STL in mats
    if GAL not in mats: mats[GAL] = dict(color=[0.70, 0.72, 0.74], rough=0.45, metal=1.0, glass=0.0, emit=0.0, names=['GALV_cold_formed'])
    # 1. remove the schematic frames
    cut = [m for m in M if m['sys'] in CUT]; A = np.array([m['p0'] for m in cut], float); B = np.array([m['p1'] for m in cut], float); AB = B - A
    removed = 0
    for ch in C:
        if not ch['k'].startswith('structure') or ch['inst'] is not None or len(ch['f']) == 0: continue
        P = ch['v'][ch['f']].mean(1); near = np.zeros(len(P), bool)
        for s in range(0, len(P), 2000):
            Q = P[s:s + 2000]; t = np.clip(((Q[:, None] - A) * AB).sum(-1) / np.maximum((AB * AB).sum(-1), 1e-9), 0, 1)
            near[s:s + 2000] = np.linalg.norm(Q[:, None] - (A + t[..., None] * AB), axis=-1).min(1) < CUT_R
        for bx in KEEP: near &= ~_in(P, bx)
        removed += int(near.sum()); ch['f'] = ch['f'][~near]
    # 1b. architectural guards replaced by the structural guards: thin vertical bars and thin rails whose centre and both ends
    #     lie within 0.35 m (plan) of a structural guard rail line, between its floor and rail level (any chunk, KEEP ignored)
    GR = [m for m in M if m['pre'] == 'HR' and 'guard' in m['role'] and 'bottom rail' not in m['role']]
    GA = np.array([m['p0'] for m in GR], float); GB = np.array([m['p1'] for m in GR], float)
    gzb = np.array([min(m['p0'][2], m['p1'][2]) - 1.25 for m in GR]); gzt = GA[:, 2] + 0.15
    def _on_guard(q, top):     # top: z of the bar / rail top, must reach the structural rail level (furniture legs stay)
        d = GB[:, :2] - GA[:, :2]; t = np.clip(((q[:2] - GA[:, :2]) * d).sum(1) / np.maximum((d * d).sum(1), 1e-9), 0, 1)
        return (np.linalg.norm(q[:2] - (GA[:, :2] + t[:, None] * d), axis=1) < 0.35) & (q[2] > gzb) & (q[2] < gzt) & (np.abs(top - GA[:, 2]) < 0.3)
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    gremoved = 0
    for ch in C:
        if ch['inst'] is not None or len(ch['f']) == 0 or ch['k'] in (STL, GAL) or ch['k'].split('#')[0] not in ('structure', 'interior'): continue
        V, F = ch['v'], ch['f']; u, inv = np.unique(np.round(V, 4), axis=0, return_inverse=True); Fi = inv.ravel()[F]
        r = np.concatenate([Fi[:, 0], Fi[:, 1]]); c = np.concatenate([Fi[:, 1], Fi[:, 2]])
        n, lb = connected_components(coo_matrix((np.ones(len(r)), (r, c)), shape=(len(u), len(u))), directed=False)
        mn = np.full((n, 3), np.inf); mx = np.full((n, 3), -np.inf); np.minimum.at(mn, lb, u); np.maximum.at(mx, lb, u); ex = mx - mn
        cand = np.where(((ex[:, 0] < 0.08) & (ex[:, 1] < 0.08) & (ex[:, 2] > 0.5) & (ex[:, 2] < 1.3)) |
                        ((ex[:, 2] < 0.08) & (np.minimum(ex[:, 0], ex[:, 1]) < 0.08) & (np.maximum(ex[:, 0], ex[:, 1]) > 0.3)))[0]
        drop = np.zeros(n, bool)
        for l in cand:
            e0, e1 = mn[l].copy(), mx[l].copy(); cc = (e0 + e1) / 2
            if ex[l, 2] < 0.08: e0[2] = e1[2] = cc[2]
            else: e0[:2] = e1[:2] = cc[:2]
            drop[l] = all(_on_guard(q, mx[l, 2]).any() for q in (cc, e0, e1))
        if drop.any():
            kf = ~drop[lb[Fi[:, 0]]]; gremoved += int((~kf).sum()); ch['f'] = F[kf]
    # 2. add the lean members
    rep = {}
    for key, sel in ((STL, lambda m: m['sys'] not in ('ROOF', 'WALL') or SEC[m['sec']]['t'] not in ('C',)), (GAL, lambda m: m['sys'] in ('ROOF', 'WALL') and SEC[m['sec']]['t'] == 'C')):
        V, F = [], []
        for m in M:
            if sel(m): _member(V, F, m, SEC[m['sec']]); rep[m['sys']] = rep.get(m['sys'], 0) + 1
        C.append(dict(k=key, v=np.array(V), f=np.array(F, np.int64), inst=None))
    return dict(arch_tris_removed=removed, arch_guard_tris_removed=gremoved, members_added=rep, kg=round(sum(m['kg'] for m in M)))
