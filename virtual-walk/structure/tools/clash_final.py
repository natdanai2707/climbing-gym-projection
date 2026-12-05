# Final clash: (1) members, plates, bolts vs mz19 architecture, (2) steel vs steel (member crossings away from joints,
# plates against members that are not part of their connection). Output out/clash_final.csv + .json
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import paths
import json, os, collections, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'design', 'tools')); import geo
D = paths.OUT
L = json.load(open(os.path.join(D, 'layout.json'))); CN = json.load(open(os.path.join(D, 'connections.json'))); AS = json.load(open(os.path.join(D, 'assemblies.json')))
SEC = L['sections']; MEM = L['members']; BYID = {m['id']: m for m in MEM}; CONN = {c['id']: c for c in CN['connections']}
def unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)
def obb_member(m, shrink=0.005):
    u = unit(np.subtract(m['p1'], m['p0'])); w = unit(m['web']); w = unit(w - u * (w @ u)); f = np.cross(u, w); p = SEC[m['sec']]
    return np.array(m['p0']), u, w, f, m['L'], p['h'] / 2000 - shrink, p.get('b', p['h']) / 2000 - shrink
def comps(m, shrink=0.003):
    """real section parts as boxes (flanges + web for H, lips/flanges/web for C, 4 walls for SHS, envelope for tubes / bars)"""
    o, u, w, f, Ln, hw, hf = obb_member(m, 0.0); p = SEC[m['sec']]
    tw = (p.get('tw') or 0) / 1000; tf = (p.get('tf') or p.get('tw') or 0) / 1000; h, b = p['h'] / 1000, p.get('b', p['h']) / 1000
    if p['t'] == 'H': R = [(h / 2 - tf / 2, 0, tf, b), (-h / 2 + tf / 2, 0, tf, b), (0, 0, h - 2 * tf, tw)]
    elif p['t'] == 'C': R = [(0, -b / 2 + tw / 2, h, tw), (h / 2 - tw / 2, 0, tw, b), (-h / 2 + tw / 2, 0, tw, b)]
    elif p['t'] == 'SHS': R = [(h / 2 - tw / 2, 0, tw, b), (-h / 2 + tw / 2, 0, tw, b), (0, b / 2 - tw / 2, h, tw), (0, -b / 2 + tw / 2, h, tw)]
    else: R = [(0, 0, h, b)]
    return [(o + w * cw + f * cf, u, w, f, Ln, max(dw / 2 - shrink, 0.0005), max(df / 2 - shrink, 0.0005)) for cw, cf, dw, df in R]
def inside_any(P, cs, end_tol=0.0):
    r = np.zeros(len(P), bool)
    for ob in cs: r |= inside(P, ob, end_tol)
    return r
def obb_plate(pp, shrink=0.003):
    u = np.array(pp['u']); v = np.array(pp['v']); n = np.cross(u, v)
    return np.array(pp['o']) - u * pp['L'] / 2, u, v, n, pp['L'], pp['W'] / 2 - shrink, pp['t'] / 2 - shrink
def inside(P, ob, end_tol=0.0):
    o, u, w, f, Ln, hw, hf = ob; Q = P - o; t = Q @ u
    return (t > end_tol) & (t < Ln - end_tol) & (np.abs(Q @ w) < hw) & (np.abs(Q @ f) < hf)
# architecture point cloud (same exclusions as clash.py)
MT, C = geo.load(paths.MODEL)
SKIP = ('structure#', 'interior#(0.25, 0.025, 0.025)', 'interior#(0.275, 0.05, 0.025)', 'roof#', 'site#', 'outside#', 'ceiling#')
P, NM = [], []
for ch in C:
    if ch['inst'] is not None or ch['k'].startswith(SKIP): continue
    T = ch['v'][ch['f']]; pts = np.concatenate([T.mean(1), (T[:, 0] + T[:, 1]) / 2, (T[:, 1] + T[:, 2]) / 2, (T[:, 2] + T[:, 0]) / 2])
    P.append(pts); NM += [((MT.get(ch['k']) or {}).get('names') or ['-'])[0] + ' [' + ch['k'].split('#')[0] + ']'] * len(pts)
P = np.concatenate(P); NM = np.array(NM)
rows = []
def arch(kind, ident, ob, lo, hi, label):
    sel = np.all((P > lo - 0.05) & (P < hi + 0.05), 1)
    if not sel.any(): return
    h = inside(P[sel], ob, 0.0)
    if h.any():
        H = P[sel][h]; rows.append(dict(kind=kind, a=ident, b=sorted(set(NM[sel][h]))[:3], n=int(h.sum()), at=H.mean(0).round(3).tolist(), label=label, group='arch'))
for m in MEM:
    ob = obb_member(m); lo = np.minimum(m['p0'], m['p1']) - 0.4; hi = np.maximum(m['p0'], m['p1']) + 0.4
    arch('member', m['id'], ob, lo, hi, f"{AS['amark'].get(m['id'], '')} {m['role']}")
for pp in CN['parts']:
    ob = obb_plate(pp); c = np.array(pp['o']); r = max(pp['L'], pp['W']) / 2 + 0.05
    arch('plate', pp['id'], ob, c - r, c + r, f"{AS['pmark'].get(pp['id'], '')} {pp['name']}")
for i, b in enumerate(CN['bolts']):
    a = unit(b['ax']); t = np.array([0, 0, 1.0]) if abs(a[2]) < 0.9 else np.array([1.0, 0, 0]); e1 = unit(np.cross(a, t)); e2 = np.cross(a, e1)
    ob = (np.array(b['p']) - a * b['L'] / 2, a, e1, e2, b['L'], b['d'] / 2, b['d'] / 2); c = np.array(b['p']); r = b['L'] / 2 + 0.05
    if b['kind'] == 'anchor': continue           # anchors are embedded in the pedestal by design
    arch('bolt', f'{b["conn"]}#{i}', ob, c - r, c + r, f"M{b['d']*1000:.0f} {b['grade']}")
# steel vs steel: sample each member's envelope, test against other members' OBB away from both members' ends
def samples(m, n=12):
    o, u, w, f, Ln, hw, hf = obb_member(m, 0.0); out = []
    for k in range(1, n):
        t = Ln * k / n
        for a in (-1, 0, 1):
            for c in (-1, 0, 1): out.append(o + u * t + w * a * hw * 0.95 + f * c * hf * 0.95)
    return np.array(out)
OB = {m['id']: comps(m, 0.004) for m in MEM}
BR = ('RB', 'VB', 'ST', 'ES', 'SR')
cent = {m['id']: (np.add(m['p0'], m['p1']) / 2, m['L'] / 2 + 0.6) for m in MEM}
conn_pairs = set()
for c in CN['connections']:
    for a_ in c['members']:
        for b_ in c['members']: conn_pairs.add((a_, b_))
seen = set()
for m in MEM:
    if m['pre'] in ('HR', 'HP', 'SR'): continue
    S = samples(m)
    for n in MEM:
        if n is m or n['pre'] in ('HR', 'HP', 'SR') or (m['id'], n['id']) in conn_pairs: continue
        ca, ra = cent[m['id']]; cb, rb = cent[n['id']]
        if np.linalg.norm(ca - cb) > ra + rb: continue
        h = inside_any(S, OB[n['id']], 0.35)
        if h.any():
            q = S[h].mean(0); o, u = np.array(m['p0']), unit(np.subtract(m['p1'], m['p0'])); t = (q - o) @ u
            if t < 0.35 or t > m['L'] - 0.35: continue          # joint zone of m
            key = tuple(sorted((m['id'], n['id'])))
            if key in seen: continue
            seen.add(key)
            rows.append(dict(kind='member-member', a=m['id'], b=[n['id']], n=int(h.sum()), at=q.round(3).tolist(), label=f"{m['role']} x {n['role']}", group='steel'))
# plates vs members not in their connection (and not their host)
for pp in CN['parts']:
    c = CONN[pp['conn']]; skip = set(c['members']) | {AS['host'].get(pp['id'])}
    o, u, v, n_, Ln, hw, ht = obb_plate(pp)
    pts = np.array([o + u * Ln * a + v * hw * b * 0.9 + n_ * ht * cc * 0.9 for a in (0.1, 0.3, 0.5, 0.7, 0.9) for b in (-1, 0, 1) for cc in (-1, 0, 1)])
    for m in MEM:
        if m['id'] in skip or m['pre'] in ('HR', 'HP', 'SR'): continue
        cm, rm = cent[m['id']]
        if np.linalg.norm(cm - np.array(pp['o'])) > rm + 0.4: continue
        h = inside_any(pts, OB[m['id']], 0.25 if m['pre'] in BR else 0.0)
        if h.sum() >= 3:
            rows.append(dict(kind='plate-member', a=pp['id'], b=[m['id']], n=int(h.sum()), at=pts[h].mean(0).round(3).tolist(), label=f"{pp['name']} x {m['role']}", group='steel'))
json.dump(rows, open(os.path.join(D, 'clash_final.json'), 'w'), indent=0)
with open(os.path.join(D, 'clash_final.csv'), 'w') as fh:
    fh.write('group,kind,a,b,hits,x,y,z,label\n')
    for r in rows: fh.write(f"{r['group']},{r['kind']},{r['a']},\"{'/'.join(r['b'])}\",{r['n']},{r['at'][0]},{r['at'][1]},{r['at'][2]},\"{r['label']}\"\n")
cnt = collections.Counter((r['group'], r['kind']) for r in rows)
print('final clash', len(rows), dict(cnt))
for r in rows:
    if r['group'] == 'steel': print(r['kind'], r['a'], r['b'], r['n'], r['at'], r['label'][:80])
