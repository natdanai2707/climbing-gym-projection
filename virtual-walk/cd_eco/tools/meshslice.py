"""Slice the eco model mesh (model/eco) with horizontal / vertical planes. Read-only use of model/eco."""
import sys as _s; _s.dont_write_bytecode = True
import os, sys, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); V = os.path.normpath(os.path.join(H, '..', '..'))
sys.path.insert(0, os.path.join(V, 'design', 'tools')); import geo
_C = None
def chunks():
    global _C
    if _C is None:
        mats, C = geo.load(os.path.join(V, 'model', 'eco'))
        out = []
        for c in C:
            v, f = c['v'], c['f']
            if c['inst'] is not None:  # instanced foliage: skip (site only)
                continue
            names = (mats.get(c['k']) or {}).get('names') or []
            out.append(dict(k=c['k'], layer=c['k'].split('#')[0], names=names, tri=v[f]))
        _C = out
    return _C
def slice_tris(T, axis, val):
    """T (n,3,3); returns segments (m,2,3) where plane coord[axis]==val cuts the triangles."""
    d = T[:, :, axis] - val
    s = np.sign(d); s[s == 0] = 1e-9
    m = ~((s > 0).all(1) | (s < 0).all(1))
    T, d = T[m], d[m]
    segs = []
    for (a, b) in ((0, 1), (1, 2), (2, 0)):
        da, db = d[:, a], d[:, b]
        cross = (da * db) < 0
        t = np.where(cross, da / np.where(cross, da - db, 1), 0)
        p = T[:, a] + (T[:, b] - T[:, a]) * t[:, None]
        segs.append((cross, p))
    out = []
    c0, p0 = segs[0]; c1, p1 = segs[1]; c2, p2 = segs[2]
    for ca, pa, cb, pb in ((c0, p0, c1, p1), (c1, p1, c2, p2), (c0, p0, c2, p2)):
        k = ca & cb
        if k.any(): out.append(np.stack([pa[k], pb[k]], 1))
    return np.concatenate(out) if out else np.zeros((0, 2, 3))
def section(axis, val, layers=None, exclude=()):
    res = []
    for c in chunks():
        if layers and c['layer'] not in layers: continue
        if any(e in c['k'] for e in exclude): continue
        s = slice_tris(c['tri'], axis, val)
        if len(s): res.append((c, s))
    return res
