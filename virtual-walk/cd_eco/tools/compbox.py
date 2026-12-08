"""Connected components of model/eco chunks whose material names match a key; prints/returns bounding boxes. Read-only."""
import sys, numpy as np, meshslice as M
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
def boxes(key, layers=None, minsize=0.0):
    out = []
    for c in M.chunks():
        if layers and c['layer'] not in layers: continue
        if not any(key in n for n in c['names']): continue
        T = c['tri']; V = T.reshape(-1, 3); Vr = np.round(V, 3)
        u, inv = np.unique(Vr, axis=0, return_inverse=True); inv = inv.ravel(); F = inv.reshape(-1, 3)
        r = np.concatenate([F[:, 0], F[:, 1]]); cc = np.concatenate([F[:, 1], F[:, 2]])
        n, lb = connected_components(coo_matrix((np.ones(len(r)), (r, cc)), shape=(len(u), len(u))), directed=False)
        for i in range(n):
            P = u[lb == i]; mn, mx = P.min(0), P.max(0)
            if (mx - mn).max() >= minsize: out.append((c['names'][0], mn, mx))
    return out
if __name__ == '__main__':
    key = sys.argv[1]; ms = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
    B = boxes(key, minsize=ms)
    # merge boxes that overlap (one fixture made of several components)
    B.sort(key=lambda b: (round(b[1][1], 1), b[1][0]))
    for nm, mn, mx in B: print(f'{nm[:22]:22s} x {mn[0]:6.2f}..{mx[0]:6.2f}  y {mn[1]:7.2f}..{mx[1]:7.2f}  z {mn[2]:5.2f}..{mx[2]:5.2f}')
