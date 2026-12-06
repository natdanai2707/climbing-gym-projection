# 3D DXF (mm): members as profile solids (MESH), connection plates, bolts; layers by system / assembly.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import paths
import json, os, math
import numpy as np, ezdxf
D = paths.OUT
L = json.load(open(os.path.join(D, 'layout.json'))); CN = json.load(open(os.path.join(D, 'connections.json'))); AS = json.load(open(os.path.join(D, 'assemblies.json')))
SEC = L['sections']
doc = ezdxf.new('R2013'); doc.units = ezdxf.units.MM; msp = doc.modelspace()
COL = dict(MAIN=1, ROOF=5, BRACE=3, WALL=8, FL2=30, RIB=30, BD=6, CM=40, BR=40, STAIR=94, MISC=9, CY=4, PLATE=250, BOLT=2)
for k, c in COL.items(): doc.layers.add(f'S-{k}', color=c)
def unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)
BOXF = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 2, 6, 4), (1, 5, 7, 3), (0, 4, 5, 1), (2, 3, 7, 6)]
def box(V, F, o, u, w, f, L_, cw, cf, dw, df):
    b = len(V)
    for t in (0, L_):
        for a in (-1, 1):
            for c in (-1, 1): V.append(tuple((o + u * t + w * (cw + a * dw / 2) + f * (cf + c * df / 2)) * 1000))
    F += [tuple(b + i for i in q) for q in BOXF]
def rects(p):
    h, b, tw, tf = p['h'] / 1000, p.get('b', p['h']) / 1000, (p.get('tw') or 0) / 1000, (p.get('tf') or p.get('tw') or 0) / 1000
    if p['t'] == 'H': return [(h / 2 - tf / 2, 0, tf, b), (-h / 2 + tf / 2, 0, tf, b), (0, 0, h - 2 * tf, tw)]
    if p['t'] == 'C':
        c = p['c'] / 1000; t = tw
        return [(0, -b / 2 + t / 2, h, t), (h / 2 - t / 2, 0, t, b), (-h / 2 + t / 2, 0, t, b), (h / 2 - c / 2, b / 2 - t / 2, c, t), (-h / 2 + c / 2, b / 2 - t / 2, c, t)]
    if p['t'] == 'SHS': return [(h / 2 - tw / 2, 0, tw, b), (-h / 2 + tw / 2, 0, tw, b), (0, b / 2 - tw / 2, h - 2 * tw, tw), (0, -b / 2 + tw / 2, h - 2 * tw, tw)]
    if p['t'] == 'PL': return [(0, 0, h, p['b'] / 1000)]
    return None
def prism(V, F, o, u, w, f, L_, r, n=8):
    b = len(V)
    for k in range(n):
        a = 2 * math.pi * k / n
        for t in (0, L_): V.append(tuple((o + u * t + w * r * math.cos(a) + f * r * math.sin(a)) * 1000))
    for k in range(n):
        i, j = b + 2 * k, b + 2 * ((k + 1) % n); F.append((i, j, j + 1, i + 1))
    F.append(tuple(b + 2 * k for k in range(n))); F.append(tuple(b + 2 * k + 1 for k in reversed(range(n))))
for m in L['members']:
    p = SEC[m['sec']]; o = np.array(m['p0']); u = unit(np.subtract(m['p1'], m['p0'])); w = unit(m['web']); w = unit(w - u * (w @ u)); f = np.cross(u, w)
    V, F = [], []
    rs = rects(p)
    if rs:
        for cw, cf, dw, df in rs: box(V, F, o, u, w, f, m['L'], cw, cf, dw, df)
    else: prism(V, F, o, u, w, f, m['L'], p['h'] / 2000)
    if m.get('hn'):
        hn = m['hn']; y = m['p0'][1]; t = hn['tw'] / 2; b0 = len(V)
        A = (m['p0'][0], m['p0'][2]); B = (m['p1'][0], hn['top1']); C = (m['p0'][0], hn['top0'])
        for s in (-t, t):
            for q in (A, B, C): V.append((q[0] * 1000, (y + s) * 1000, q[1] * 1000))
        F += [(b0, b0 + 1, b0 + 2), (b0 + 3, b0 + 5, b0 + 4), (b0, b0 + 3, b0 + 4, b0 + 1), (b0 + 1, b0 + 4, b0 + 5, b0 + 2), (b0 + 2, b0 + 5, b0 + 3, b0)]
    mesh = msp.add_mesh(dxfattribs={'layer': f"S-{m['sys']}"})
    with mesh.edit_data() as md: md.vertices = V; md.faces = F
for pp in CN['parts']:
    o = np.array(pp['o']); u = np.array(pp['u']); v = np.array(pp['v']); n = np.cross(u, v); V, F = [], []
    box(V, F, o - u * pp['L'] / 2, u, v, n, pp['L'], 0, 0, pp['W'], pp['t'])
    mesh = msp.add_mesh(dxfattribs={'layer': 'S-PLATE'})
    with mesh.edit_data() as md: md.vertices = V; md.faces = F
for b in CN['bolts']:
    a = unit(b['ax']); t = np.array([0, 0, 1.0]) if abs(a[2]) < 0.9 else np.array([1.0, 0, 0]); e1 = unit(np.cross(a, t)); e2 = np.cross(a, e1)
    V, F = [], []; prism(V, F, np.array(b['p']) - a * b['L'] / 2, a, e1, e2, b['L'], b['d'] / 2, 6)
    mesh = msp.add_mesh(dxfattribs={'layer': 'S-BOLT'})
    with mesh.edit_data() as md: md.vertices = V; md.faces = F
for m in L['members']:      # centrelines + marks for 2D use
    msp.add_line(tuple(np.array(m['p0']) * 1000), tuple(np.array(m['p1']) * 1000), dxfattribs={'layer': 'S-CL', 'color': 8})
out = os.path.join(D, 'ActiveSpace_Steel_3D.dxf'); doc.saveas(out); print('dxf', out)
