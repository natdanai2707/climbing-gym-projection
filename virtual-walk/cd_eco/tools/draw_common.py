"""Shared plan / elevation drawing helpers. All geometry comes from proj.load()."""
import math
import numpy as np
from shapely.geometry import Polygon, LineString, box as sbox
from shapely.ops import unary_union
import proj
from sheetlib import View, text_size

OWN = {'L': 'เจ้าของอาคาร', 'G': 'บริษัทยิม', 'E': 'Edge'}
Y0, Y1 = 67.58, 117.63
XF, XR = -4.99, 17.01

def plan_view(s, scale=200, ox=None, oy=None, x_top=-6.8, y_left=None):
    """Whole-building plan view: paper u = y, v = -x. Returns View. ox/oy = paper position of (y_left, x_top)."""
    y_left = Y0 if y_left is None else y_left
    k = 1000.0 / scale
    if ox is None: ox = 22 + (324 - (Y1 - Y0) * k) / 2
    if oy is None: oy = 235
    return View(s, ox, oy, scale, w0=(y_left, -x_top), axes=('y', '-x'))

def grids(s, V, xr=(XF - 1.2, XR + 0.4), yr=(Y0 - 1.0, Y1 + 1.0), bubbles=('top', 'left'), labels_y=None, bubble_r=3.0):
    P = proj.load()
    gy = P['gy']; gx = P['gx']
    ys = labels_y or list(gy.keys())
    for k in ys:
        y = gy[k]; a = V.P((xr[0], y)); b = V.P((xr[1], y))
        s.line(a, b, 'GRID')
        for end, p in (('top', a), ('bottom', b)):
            if end in bubbles:
                c = (p[0], p[1] + bubble_r if end == 'top' else p[1] - bubble_r)
                s.circle(c, bubble_r, 'MED'); s.text(c[0], c[1], k, 2.5, ha='c', va='m', bold=True, kind='grid')
                s.tag('grid', k)
    for k, x in gx.items():
        a = V.P((x, yr[0])); b = V.P((x, yr[1]))
        s.line(a, b, 'GRID')
        for end, p in (('left', a), ('right', b)):
            if end in bubbles:
                c = (p[0] - bubble_r if end == 'left' else p[0] + bubble_r, p[1])
                s.circle(c, bubble_r, 'MED'); s.text(c[0], c[1], k, 2.5, ha='c', va='m', bold=True, kind='grid')
                s.tag('grid', k)

def grid_dims(s, V, off_top=14.0, off_left=12.0, x_at=None):
    """Grid dimension chains: along y (top) and along x (left)."""
    P = proj.load(); gy = P['gy']; gx = P['gx']
    xs = x_at if x_at is not None else XF - 1.2
    ks = list(gy.keys())
    ys = [gy[k] for k in ks]
    for a, b in zip(ys[:-1], ys[1:]):
        s.dim(V.P((xs, a)), V.P((xs, b)), off_top, value=b - a, chain='gridY', h=2.0)
    s.dim(V.P((xs, ys[0])), V.P((xs, ys[-1])), off_top + 6, value=ys[-1] - ys[0], chain='gridY_total', h=2.0)
    # x: A - B
    yl = Y0 - 1.0
    s.dim(V.P((gx['A'], yl)), V.P((gx['B'], yl)), -off_left, value=gx['B'] - gx['A'], chain='gridX', h=2.0)

def _rect_member(m, sec):
    """Plan footprint polygon (x, y) of a vertical member."""
    p0 = np.array(m['p0'], float); h = sec['h'] / 1000; b = sec.get('b', sec['h']) / 1000
    w = np.array(m.get('web', [1, 0, 0]), float); w[2] = 0
    if np.linalg.norm(w) < 1e-6: w = np.array([1.0, 0, 0])
    w /= np.linalg.norm(w); f = np.array([-w[1], w[0], 0])
    c = p0[:2]
    if sec.get('shape', '').upper().startswith('CHS') or m['sec'].startswith('CHS'):
        return ('circle', c, h / 2)
    pts = [c + w[:2] * h / 2 * sx + f[:2] * b / 2 * sy for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    return ('poly', pts)

def columns(s, V, z=1.5, systems=('MAIN', 'BD', 'CM', 'BR', 'RIB', 'CY', 'STAIR'), fill=0.0, label=False):
    """Vertical members crossing level z."""
    P = proj.load(); out = []
    for m in P['members']:
        if m['sys'] not in systems: continue
        z0, z1 = sorted((m['p0'][2], m['p1'][2]))
        if not (z0 <= z <= z1): continue
        d = np.array(m['p1']) - np.array(m['p0'])
        if abs(d[2]) < 0.9 * np.linalg.norm(d): continue
        sec = P['sections'].get(m['sec'], {'h': 100})
        g = _rect_member(m, sec)
        if g[0] == 'circle': V.circle(g[1], g[2], 'MED', fillc='#000')
        else: V.fill(g[1], fill); V.pline(g[1], 'MED', True)
        out.append(m)
    return out

def wall_poly(w, P):
    t = P['wall_types'][w['type']]['t']
    a = np.array(w['a'], float); b = np.array(w['b'], float); d = b - a; L = np.linalg.norm(d); u = d / L; n = np.array([-u[1], u[0]])
    return Polygon([a + n * t / 2, b + n * t / 2, b - n * t / 2, a - n * t / 2]), u, n, t

def openings_on(P, wid): return [o for o in P['openings'] if o['wall'] == wid]

def walls(s, V, P=None, which=None, tag_types=True):
    P = P or proj.load()
    cut = []
    for w in P['walls']:
        if which and w['type'] not in which: continue
        pg, u, n, t = wall_poly(w, P)
        for o in openings_on(P, w['id']):
            c = np.array(o['at'], float); hw = o['w'] / 2 + (0.05 if o['type'] != 'DSL' else 0.0)
            cut.append(Polygon([c - u * hw + n * t, c + u * hw + n * t, c + u * hw - n * t, c - u * hw - n * t]))
        w['_pg'] = pg
    cuts = unary_union(cut) if cut else None
    for w in P['walls']:
        if which and w['type'] not in which: continue
        pg = w['_pg'] if cuts is None else w['_pg'].difference(cuts)
        geoms = getattr(pg, 'geoms', [pg])
        for g in geoms:
            if g.is_empty: continue
            pts = list(g.exterior.coords)[:-1]
            if w['type'].startswith('G'):
                # glazing: two thin lines + centre line
                V.pline(pts, 'THIN', True)
                a, b = np.array(w['a']), np.array(w['b'])
            else:
                V.fill(pts, 0.55 if w['type'] == 'W1' else 0.85)
                V.pline(pts, 'THICK', True)
        if w['type'].startswith('G'):
            V.line(w['a'], w['b'], 'XTHIN')

def doors(s, V, P=None, tags=True, tag_h=2.0, tag_r=2.4):
    P = P or proj.load()
    for o in P['openings']:
        w = [w for w in P['walls'] if w['id'] == o['wall']][0]
        a = np.array(w['a'], float); b = np.array(w['b'], float); u = (b - a) / np.linalg.norm(b - a); n = np.array([-u[1], u[0]])
        c = np.array(o['at'], float); hw = o['w'] / 2; sg = 1 if o['swing'] == '+' else -1
        if o['hinge'] == 'slide':
            p0 = c - u * hw + n * sg * 0.08; p1 = c + u * hw * 1.0 + n * sg * 0.08
            V.line(p0 + u * o['w'] * 0.9, p1 + u * o['w'] * 0.9, 'MED'); V.line(p0, p1, 'HIDDEN')
        elif o['hinge'] == 'pair':
            for side in (-1, 1):
                hp = c + u * side * hw; L = hw
                tip = hp + n * sg * L
                V.line(hp, tip, 'MED')
                ang0 = math.degrees(math.atan2(*(V.P(tuple(tip))[1] - V.P(tuple(hp))[1], V.P(tuple(tip))[0] - V.P(tuple(hp))[0])))
                _swing(s, V, hp, c, tip)
        else:
            hp = c + u * (hw if o['hinge'] == 'right' else -hw); tip = hp + n * sg * o['w']
            V.line(hp, tip, 'MED'); _swing(s, V, hp, c + u * (-hw if o['hinge'] == 'right' else hw), tip)
        if tags:
            tp = c + n * (-sg) * (0.9 if o['w'] < 1.2 else 1.2)
            q = V.P(tuple(tp))
            s.rect(q[0] - tag_r, q[1] - tag_r * 0.62, 2 * tag_r, 2 * tag_r * 0.62, 'TAG')
            s.text(q[0], q[1], o['tag'], 1.8, ha='c', va='m', kind='tag')
            s.tag('door', o['tag'])

def _swing(s, V, hinge, closed_tip, open_tip):
    h = V.P(tuple(hinge)); a = V.P(tuple(closed_tip)); b = V.P(tuple(open_tip))
    r = math.hypot(a[0] - h[0], a[1] - h[1])
    a0 = math.degrees(math.atan2(a[1] - h[1], a[0] - h[0])); a1 = math.degrees(math.atan2(b[1] - h[1], b[0] - h[0]))
    d = (a1 - a0 + 540) % 360 - 180
    s.arc(h, r, a0, a0 + d, 'XTHIN')

def envelope(s, V, level='gf'):
    """Envelope bands in plan (outer face + girt inner face) and front glass line."""
    lines = [((16.81, Y0 + 0.5), (16.81, Y1 - 0.5)), ((XR, Y0), (XR, Y1)),
             ((-1.97, Y0), (16.81 + 0.2, Y0)), ((-1.97, 68.10), (9.73, 68.10)), ((14.61, 68.10), (17.01, 68.10)),
             ((6.01, 117.08), (16.81, 117.08)), ((6.01, Y1), (XR, Y1))]
    for a, b in lines: V.line(a, b, 'MED')
    # gable glass south and north
    V.line((9.73, 67.70), (14.61, 67.70), 'THIN'); V.line((-1.97, 117.58), (6.01, 117.58), 'THIN')
    # upper front wall above (hidden): x -4.99
    V.line((XF, Y0), (XF, Y1), 'HIDDEN')

def room_labels(s, V, level, P=None, h=2.2, show_area=True, codes_only=False):
    P = P or proj.load()
    for r in P['rooms']:
        if r['level'] != level: continue
        c = proj.centroid(r['poly']); q = V.P(c)
        a = proj.poly_area(r['poly'])
        xs = [V.P(p)[0] for p in r['poly']]; ys = [V.P(p)[1] for p in r['poly']]
        wmax = (max(xs) - min(xs)) - 2; hmax = (max(ys) - min(ys)) - 2
        name = r['name']
        if not codes_only and text_size(name, h)[0] < wmax and hmax > 3 * h + 2:
            s.text(q[0], q[1] + 0.6, name, h, ha='c', va='b', bold=True, mask=True, kind='room')
            s.text(q[0], q[1] - 0.6, f"{r['id']}  {a:.1f} ตร.ม." if show_area else r['id'], 2.0, ha='c', va='t', mask=True, kind='room')
        else:
            s.text(q[0], q[1], r['id'], 2.0, ha='c', va='m', bold=True, mask=True, kind='room')
        s.tag('room', r['id'])

def level_mark(s, p, txt, h=2.0, left=False):
    x, y = p
    s.pline([(x - 1.4, y + 1.4), (x, y), (x + 1.4, y + 1.4)], 'MED', True); s.line((x - 1.4, y + 1.4), (x + 1.4, y + 1.4), 'MED')
    s.fill([(x - 1.4, y + 1.4), (x, y), (x, y + 1.4)], 0.0)
    s.text(x + (-2.0 if left else 2.0), y + 0.4, txt, h, ha='r' if left else 'l', va='b', kind='level')

def fmt_lv(z): return f'+{z:.2f}' if z >= 0 else f'{z:.2f}'

def section_profile(axis, val, z_lo=-0.3, z_hi=17.5):
    """Building section outline from structure members crossing the plane (axis 'y' const -> x/z profile)."""
    P = proj.load(); out = []
    for m in P['members']:
        p0 = np.array(m['p0']); p1 = np.array(m['p1'])
        i = 1 if axis == 'y' else 0
        a, b = p0[i] - val, p1[i] - val
        if a * b > 0 and min(abs(a), abs(b)) > 0.15: continue
        out.append(m)
    return out
