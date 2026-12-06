# support-chain audit: every component must reach the ground through touching parts (< TOL).
# Unlike audit_float.py (which only asks "touches anything?") a group of parts touching each other but nothing else
# (pendant shade + its short cable) is reported. Instanced chunks (lamps, fittings) are included per instance.
# Anchors: site, roof sheet (carried by the purlins), anything reaching z <= 0.05 (foundations, slab on grade),
#          and very large parts (> BIG m: slabs, walls, frames) which are checked by the structure pipeline.
# usage: python3 audit_support.py <model dir> [out.json]
import geo, numpy as np, sys, json, collections
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
mats, C = geo.load(sys.argv[1]); OUTJ = sys.argv[2] if len(sys.argv) > 2 else None
SP, TOL, BIG = 0.1, 0.04, 8.0
BX = (-7, 19, 62, 124, -1, 17)
INST_LAYERS = ('interior', 'services', 'duct', 'outside')

def sample(T):
    out = [T.reshape(-1, 3), T.mean(1)]
    e = np.maximum.reduce([np.linalg.norm(T[:, 1] - T[:, 0], axis=1), np.linalg.norm(T[:, 2] - T[:, 1], axis=1), np.linalg.norm(T[:, 0] - T[:, 2], axis=1)])
    k = np.minimum(np.ceil(e / SP).astype(int), 400)
    for kk in np.unique(k):
        if kk < 2: continue
        S = T[k == kk]; i, j = np.mgrid[0:kk + 1, 0:kk + 1]; m = (i + j) <= kk; W = np.stack([1 - (i[m] + j[m]) / kk, i[m] / kk, j[m] / kk], 1)
        bs = max(1, 200000 // len(W))
        for s0 in range(0, len(S), bs): out.append(np.einsum('qk,tkd->tqd', W, S[s0:s0 + bs]).reshape(-1, 3))
    return np.concatenate(out)

def split(V, F):
    Vr = np.round(V, 3); u, inv = np.unique(Vr, axis=0, return_inverse=True); inv = inv.ravel(); Fi = inv[F]
    r = np.concatenate([Fi[:, 0], Fi[:, 1]]); c = np.concatenate([Fi[:, 1], Fi[:, 2]])
    _, lb = connected_components(coo_matrix((np.ones(len(r)), (r, c)), shape=(len(u), len(u))), directed=False)
    fl = lb[Fi[:, 0]]
    return [u[Fi[fl == L]] for L in np.unique(fl)]

comps = []          # (layer, key, min, max, chunk, inst, anchor)
pts = []
for ci, ch in enumerate(C):
    if len(ch['f']) == 0: continue
    L = ch['k'].split('#')[0]
    if ch['inst'] is not None and L not in INST_LAYERS: continue
    parts = split(ch['v'], ch['f'])
    for ti, t in enumerate(ch['inst'] if ch['inst'] is not None else [np.zeros(3)]):
        for T0 in parts:
            T = T0 + t; mn = T.reshape(-1, 3).min(0); mx = T.reshape(-1, 3).max(0)
            if mx[0] < BX[0] or mn[0] > BX[1] or mx[1] < BX[2] or mn[1] > BX[3] or mn[2] > BX[5]: continue
            anc = L in ('site', 'roof') or mn[2] <= 0.05 or (mx - mn).max() > BIG
            P = sample(T).astype(np.float32)
            comps.append((L, ch['k'], mn, mx, ci, ti if ch['inst'] is not None else None, anc)); pts.append(P)
P = np.concatenate(pts); Lb = np.concatenate([np.full(len(p), i) for i, p in enumerate(pts)])
print('points', len(P), 'comps', len(comps), 'anchors', sum(c[6] for c in comps))
tree = cKDTree(P)
adj = collections.defaultdict(set)
for i, c in enumerate(comps):
    if c[6]: continue                                  # anchors are found from the other side
    Q = pts[i]
    if len(Q) > 4000: Q = Q[np.random.default_rng(0).choice(len(Q), 4000, replace=False)]
    for lst in tree.query_ball_point(Q, TOL):
        for j in set(Lb[lst].tolist()):
            if j != i: adj[i].add(j); adj[j].add(i)
def reach():
    seen = set(i for i, c in enumerate(comps) if c[6]); dq = collections.deque(seen)
    while dq:
        i = dq.popleft()
        for j in adj[i]:
            if j not in seen: seen.add(j); dq.append(j)
    return seen
seen = reach()

# exact second pass for the parts still unreached: the coarse samples (SP) can sit up to ~7 cm apart on two touching
# faces, so test fine samples (2 cm) of the part against the neighbours' triangles (point-triangle distance), both ways
def tri_of(i):
    L, k, mn, mx, ci, ti, anc = comps[i]; ch = C[ci]; P = ch['v'][ch['f']] + (ch['inst'][ti] if ti is not None else 0)
    m = np.all((P.min(1) >= mn - 2e-3) & (P.max(1) <= mx + 2e-3), 1); return P[m]
def fine(T, step=0.02):
    global SP
    s0 = SP; SP = step
    try: return sample(T)
    finally: SP = s0
def pt_tri(Pt, T):
    """min distance from each point to the triangle set (Ericson closest-point, vectorised over T)"""
    best = np.full(len(Pt), np.inf)
    if len(T) == 0 or len(Pt) == 0: return best
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    ab, ac = b - a, c - a
    for s0 in range(0, len(Pt), 256):
        p = Pt[s0:s0 + 256, None, :]
        ap = p - a; bp = p - b; cp = p - c
        d1 = (ab * ap).sum(-1); d2 = (ac * ap).sum(-1); d3 = (ab * bp).sum(-1); d4 = (ac * bp).sum(-1); d5 = (ab * cp).sum(-1); d6 = (ac * cp).sum(-1)
        va = d3 * d6 - d5 * d4; vb = d5 * d2 - d1 * d6; vc = d1 * d4 - d3 * d2
        den = np.where(np.abs(va + vb + vc) < 1e-18, 1e-18, va + vb + vc); v = vb / den; w = vc / den
        q = a + ab * v[..., None] + ac * w[..., None]
        # outside the face: fall back to the three edges
        for (e0, e1) in ((a, b), (b, c), (c, a)):
            ed = e1 - e0; t = np.clip(((p - e0) * ed).sum(-1) / np.maximum((ed * ed).sum(-1), 1e-18), 0, 1)
            qe = e0 + ed * t[..., None]
            inside = (va >= 0) & (vb >= 0) & (vc >= 0)
            q = np.where(inside[..., None], q, np.where((np.linalg.norm(p - qe, axis=-1) < np.linalg.norm(p - q, axis=-1))[..., None], qe, q))
        best[s0:s0 + 256] = np.linalg.norm(p - q, axis=-1).min(1)
    return best
bboxes = np.array([np.concatenate([c[2], c[3]]) for c in comps])
for i in [i for i in range(len(comps)) if i not in seen]:
    mn, mx = comps[i][2] - TOL, comps[i][3] + TOL
    near = np.where(np.all(bboxes[:, :3] <= mx, 1) & np.all(bboxes[:, 3:] >= mn, 1))[0]
    Ti = tri_of(i); Pi = fine(Ti)
    for j in near:
        if j == i or j in adj[i]: continue
        Tj = tri_of(j)
        zone = lambda T: T[np.all(T.max(1) >= mn, 1) & np.all(T.min(1) <= mx, 1)]
        Tz = zone(Tj)
        if len(Tz) == 0: continue
        if len(Tz) > 4000: Tz = Tz[:4000]
        Pz = Pi[np.all((Pi >= Tz.reshape(-1, 3).min(0) - TOL) & (Pi <= Tz.reshape(-1, 3).max(0) + TOL), 1)]
        hitc = len(Pz) > 0 and pt_tri(Pz[:3000], Tz).min() <= TOL
        if not hitc:
            Pj = fine(Tz); Pj = Pj[np.all((Pj >= mn) & (Pj <= mx), 1)]
            hitc = len(Pj) > 0 and len(Ti) > 0 and pt_tri(Pj[:3000], Ti).min() <= TOL
        if hitc: adj[i].add(j); adj[j].add(i)
seen = reach()
bad = [i for i in range(len(comps)) if i not in seen]
# group unsupported parts that touch each other (one item = one group)
grp = {}; out = []
for i in bad:
    if i in grp: continue
    st = [i]; g = []; grp[i] = len(out)
    while st:
        a = st.pop(); g.append(a)
        for b in adj[a]:
            if b in bad and b not in grp: grp[b] = len(out); st.append(b)
    mn = np.min([comps[a][2] for a in g], 0); mx = np.max([comps[a][3] for a in g], 0)
    names = sorted(set(' '.join((mats.get(comps[a][1]) or {}).get('names') or ['?'])[:30] for a in g))
    out.append(dict(layers=sorted(set(comps[a][0] for a in g)), n=len(g), min=mn.round(3).tolist(), max=mx.round(3).tolist(), names=names[:4],
                    parts=[[comps[a][0], comps[a][1], comps[a][4], comps[a][5], comps[a][2].round(3).tolist(), comps[a][3].round(3).tolist()] for a in g]))
print('unsupported items', len(out), 'parts', len(bad))
cnt = collections.Counter(tuple(o['layers']) for o in out); print(dict(cnt))
for o in sorted(out, key=lambda o: (o['layers'], o['min'][1], o['min'][0])):
    print(o['layers'], o['n'], o['min'], o['max'], o['names'])
if OUTJ: json.dump(out, open(OUTJ, 'w'))
