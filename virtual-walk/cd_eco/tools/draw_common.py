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

def grids(s, V, xr=(XF - 1.9, XR + 0.4), yr=(Y0 - 1.0, Y1 + 1.0), bubbles=('top', 'left'), labels_y=None, bubble_r=3.0):
    P = proj.load()
    gy = P['gy']; gx = P['gx']
    ys = labels_y or list(gy.keys())
    for k in ys:
        y = gy[k]
        if not (min(yr) - 0.01 <= y <= max(yr) + 0.01): continue
        a = V.P((xr[0], y)); b = V.P((xr[1], y))
        s.line(a, b, 'GRID')
        for end, p in (('top', a), ('bottom', b)):
            if end in bubbles:
                c = (p[0], p[1] + bubble_r if end == 'top' else p[1] - bubble_r)
                s.group('gb'); s.top = True; s.circle(c, bubble_r, 'MED', fillc='#fff'); s.text(c[0], c[1], k, 2.5, ha='c', va='m', bold=True, kind='grid'); s.group(); s.top = False
                s.tag('grid', k)
    for k, x in gx.items():
        if not (min(xr) - 0.01 <= x <= max(xr) + 0.01): continue
        a = V.P((x, yr[0])); b = V.P((x, yr[1]))
        s.line(a, b, 'GRID')
        for end, p in (('left', a), ('right', b)):
            if end in bubbles:
                c = (p[0] - bubble_r if end == 'left' else p[0] + bubble_r, p[1])
                s.group('gb'); s.top = True; s.circle(c, bubble_r, 'MED', fillc='#fff'); s.text(c[0], c[1], k, 2.5, ha='c', va='m', bold=True, kind='grid'); s.group(); s.top = False
                s.tag('grid', k)

def grid_dims(s, V, off_top=3.0, off_left=3.0, x_at=None):
    """Grid dimension chains: along y (top) and along x (left)."""
    P = proj.load(); gy = P['gy']; gx = P['gx']
    xs = x_at if x_at is not None else XF - 1.9 - 7.0 / V.k
    ks = list(gy.keys())
    ys = [gy[k] for k in ks]
    for a, b in zip(ys[:-1], ys[1:]):
        s.dim(V.P((xs, a)), V.P((xs, b)), off_top, value=b - a, chain='gridY', h=2.0)
    s.dim(V.P((xs, ys[0])), V.P((xs, ys[-1])), off_top + 6, value=ys[-1] - ys[0], chain='gridY_total', h=2.0)
    # x: A - B
    yl = Y0 - 1.0 - 7.0 / V.k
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

def doors(s, V, P=None, tags=True, tag_h=2.0, tag_r=2.9):
    P = P or proj.load()
    for o in P['openings']:
        w = [w for w in P['walls'] if w['id'] == o['wall']][0]
        a = np.array(w['a'], float); b = np.array(w['b'], float); u = (b - a) / np.linalg.norm(b - a); n = np.array([-u[1], u[0]])
        c = np.array(o['at'], float); hw = o['w'] / 2; sg = 1 if o['swing'] == '+' else -1
        if o['hinge'] == 'slide':
            p0 = c - u * hw + n * sg * 0.08; p1 = c + u * hw * 1.0 + n * sg * 0.08
            sd = o.get('slide', 1); V.line(p0 + u * sd * o['w'] * 0.9, p1 + u * sd * o['w'] * 0.9, 'MED'); V.line(p0, p1, 'HIDDEN')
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
            tp = c + n * (-sg) * o.get('tag_d', 0.9 if o['w'] < 1.2 else 1.2)
            q = V.P(tuple(tp))
            s.group('dt'); s.rect(q[0] - tag_r, q[1] - tag_r * 0.62, 2 * tag_r, 2 * tag_r * 0.62, 'TAG')
            s.text(q[0], q[1], o['tag'], 2.0, ha='c', va='m', kind='tag', mask=True); s.group()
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
        c = tuple(r['lab']) if 'lab' in r else proj.centroid(r['poly']); q = V.P(c)
        a = proj.poly_area(r['poly'])
        xs = [V.P(p)[0] for p in r['poly']]; ys = [V.P(p)[1] for p in r['poly']]
        wmax = (max(xs) - min(xs)) - 2; hmax = (max(ys) - min(ys)) - 2
        name = r['name']
        wet = 'F2' in r.get('fin', []) and r.get('h') == 2.60 and a > 20
        if wet and not codes_only:
            s.text(q[0], q[1], r['id'], 2.2, ha='c', va='m', bold=True, mask=True, kind='room')
        elif not codes_only and text_size(name, h)[0] < wmax and hmax > 3 * h + 2:
            s.text(q[0], q[1] + 0.6, name, h, ha='c', va='b', bold=True, mask=True, kind='room')
            s.text(q[0], q[1] - 0.6, f"{r['id']}  {a:.1f} ตร.ม." if show_area else r['id'], 2.0, ha='c', va='t', mask=True, kind='room')
        else:
            s.text(q[0], q[1], r['id'], 2.0, ha='c', va='m', bold=True, mask=True, kind='room')
        s.tag('room', r['id'])

def level_mark(s, p, txt, h=2.0, left=False):
    x, y = p; s.group('lv')
    s.pline([(x - 1.4, y + 1.4), (x, y), (x + 1.4, y + 1.4)], 'MED', True); s.line((x - 1.4, y + 1.4), (x + 1.4, y + 1.4), 'MED')
    s.fill([(x - 1.4, y + 1.4), (x, y), (x, y + 1.4)], 0.0)
    s.text(x + (-2.0 if left else 2.0), y + 0.4, txt, h, ha='r' if left else 'l', va='b', kind='level', mask=True); s.group()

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

# ------------------------------------------------------------------ fixtures, stairs, site, tenant
def _wall_lines(P):
    L = [(np.array(w['a'], float), np.array(w['b'], float)) for w in P['walls'] if not w['type'].startswith('G')]
    L += [(np.array([16.81, Y0]), np.array([16.81, Y1])), (np.array([XF, 68.10]), np.array([XR, 68.10])), (np.array([XF, 117.08]), np.array([XR, 117.08]))]
    return L

def _face(P, p):
    """unit vector from the fixture toward the nearest wall (fixture back side)."""
    p = np.array(p, float); best = None
    for a, b in _wall_lines(P):
        d = b - a; t = np.clip(np.dot(p - a, d) / np.dot(d, d), 0, 1); q = a + d * t; dist = np.linalg.norm(p - q)
        if best is None or dist < best[0]: best = (dist, q)
    v = best[1] - p; n = np.linalg.norm(v)
    if n < 1e-6: return np.array([1.0, 0])
    v = v / n
    return np.array([round(v[0]), round(v[1])]) if abs(v[0]) > 0.9 or abs(v[1]) > 0.9 else v

def fixtures(s, V, P=None, tags=False):
    P = P or proj.load(); F = P['sanitary_fixtures']
    def rect(c, u, w, d, back=0.0, lay='THIN'):
        n = np.array([-u[1], u[0]]); c = np.array(c) + u * back
        pts = [c + n * w / 2, c + n * w / 2 + u * d, c - n * w / 2 + u * d, c - n * w / 2]
        V.pline([tuple(q) for q in pts], lay, True)
    for grp in ('men', 'women', 'acc', 'women_annex'):
        for p in F['WC'][grp]:
            u = _face(P, p); c = np.array(p)
            rect(c + u * 0.12, u, 0.42, 0.20, lay='THIN')            # tank
            V.circle(tuple(c - u * 0.08), 0.20, 'THIN')               # bowl
    for grp in ('men', 'men_add'):
        for p in F['UR'][grp]:
            u = _face(P, p); rect(np.array(p) - u * 0.05, u, 0.36, 0.22, lay='THIN')
    for grp in ('men', 'women', 'women_add', 'acc'):
        for p in F['LAV'][grp]:
            u = _face(P, p); c = np.array(p); rect(c - u * 0.10, u, 0.48, 0.38, lay='THIN'); V.circle(tuple(c - u * 0.0), 0.12, 'XTHIN')
    for grp in ('men', 'women'):
        for p in F['SH'][grp]:
            c = np.array(p); h = 0.42
            V.pline([(c[0] - h, c[1] - h), (c[0] + h, c[1] - h), (c[0] + h, c[1] + h), (c[0] - h, c[1] + h)], 'THIN', True)
            V.line((c[0] - h, c[1] - h), (c[0] + h, c[1] + h), 'XTHIN'); V.line((c[0] - h, c[1] + h), (c[0] + h, c[1] - h), 'XTHIN')
    for p in F['MS']['maid']:
        c = np.array(p); V.pline([(c[0] - 0.25, c[1] - 0.25), (c[0] + 0.25, c[1] - 0.25), (c[0] + 0.25, c[1] + 0.25), (c[0] - 0.25, c[1] + 0.25)], 'THIN', True)

def cubicles(s, V, P=None):
    """Toilet cubicle partitions (HPL 1.80 high on legs): between WCs of each row + front line with door gaps."""
    P = P or proj.load(); F = P['sanitary_fixtures']
    rows = {}
    for grp in ('men', 'women'):
        pts = sorted(F['WC'][grp]); rows[grp] = pts
    ann = F['WC']['women_annex']; rows['annex_a'] = sorted([p for p in ann if p[0] > 15]); rows['annex_b'] = sorted([p for p in ann if p[0] < 15])
    for k, pts in rows.items():
        u = _face(P, pts[0]); depth = 1.50
        back = np.array(pts[0]) + u * 0.45            # wall line approx (fixture centre 0.45 from the wall)
        along = np.array([u[1], -u[0]]) if abs(u[0]) > 0.5 else np.array([1.0, 0])
        coords = sorted(float(np.dot(np.array(p), along)) for p in pts)
        pitch = float(min(np.diff(coords))) if len(coords) > 1 else 0.925
        edges = sorted({round(c + d, 3) for c in coords for d in (-pitch / 2, pitch / 2)})   # stall faces (a gap row for an encased column gets both faces)
        base = back - along * np.dot(back, along)
        for e in edges:
            a = base + along * e; b = a - u * depth
            V.line(tuple(a), tuple(b), 'MED')
        for c in coords:          # front panel with a 0.60 door (swing in)
            a = base + along * (c - pitch / 2) - u * depth; b = base + along * (c + pitch / 2) - u * depth
            d0 = base + along * (c - 0.30) - u * depth; d1 = base + along * (c + 0.30) - u * depth
            V.line(tuple(a), tuple(d0), 'MED'); V.line(tuple(d1), tuple(b), 'MED')
            V.line(tuple(d0), tuple(d0 + u * 0.60), 'XTHIN')

def stairs(s, V, P=None, level='ffl', labels=True):
    P = P or proj.load()
    for st in P['stairs']:
        if 'centre' in st:
            c = st['centre']; r = st['r']
            V.circle(tuple(c), r, 'MED'); V.circle(tuple(c), 0.083, 'MED')
            arms = [m for m in P['members'] if m['role'].startswith(f"spiral tread arm {st['id']} ")]
            arms.sort(key=lambda m: m['p0'][2])
            if arms:     # treads as built in the model (sweep, start and arrival), UP arrow along 0.6 r
                for m in arms:
                    d = np.subtract(m['p1'][:2], c); d = d / np.linalg.norm(d)
                    V.line(tuple(np.add(c, d * 0.09)), tuple(np.add(c, d * r)), 'XTHIN')
                a0 = math.atan2(arms[0]['p1'][1] - c[1], arms[0]['p1'][0] - c[0]); a1 = math.atan2(arms[-1]['p1'][1] - c[1], arms[-1]['p1'][0] - c[0])
                sw = math.radians(st.get('sweep', 180)); dirn = 1 if ((a1 - a0) % (2 * math.pi)) < math.pi or sw > 2 * math.pi else -1
                k = 24; ang = [a0 + dirn * min(sw, ((a1 - a0) * dirn) % (2 * math.pi) if sw <= 2 * math.pi else sw - 0.4) * i / k for i in range(k + 1)]
                if sw > 2 * math.pi: ang = ang[-int(k * 2 * math.pi / sw):]   # multi-turn: draw the last turn only
                pts = [(c[0] + 0.6 * r * math.cos(x), c[1] + 0.6 * r * math.sin(x)) for x in ang]
                V.pline(pts, 'THIN'); tip = np.array(pts[-1]); back = np.array(pts[-3])
                dv = (tip - back) / np.linalg.norm(tip - back); nv = np.array([-dv[1], dv[0]])
                for sg in (-1, 1): V.line(tuple(tip), tuple(tip - dv * 0.30 + nv * sg * 0.15), 'THIN')
                q = V.P((c[0] + 0.6 * r * math.cos(ang[0]), c[1] + 0.6 * r * math.sin(ang[0]))); s.circle(q, 0.6, 'THIN', fillc='#000')
            else:
                for i in range(16):
                    a = 2 * math.pi * i / 16; V.line((c[0] + 0.09 * math.cos(a), c[1] + 0.09 * math.sin(a)), (c[0] + r * math.cos(a), c[1] + r * math.sin(a)), 'XTHIN')
            if labels:
                q = V.P((c[0] + r + 0.5, c[1]))
                s.text(q[0], q[1] - 1.0, st['id'], 2.0, ha='c', va='t', bold=True, kind='tag', mask=True); s.tag('stair', st['id'])
        elif 'runs' in st:
            ramp(s, V, st, labels)
        else:
            x0, y0, x1, y1 = st['box']
            V.pline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 'MED', True)
            if 'risers' in st:
                n = st['risers']; w = (x1 - x0) / n
                xr_ = [x1 - i * st['tread'] for i in range(1, n)] if st.get('tread') else [x0 + i * w for i in range(1, n)]   # R16: risers at the tread go from the top
                for xr in xr_: V.line((xr, y0), (xr, y1), 'THIN')
                V.line(((x0 + x1) / 2, (y0 + y1) / 2), (x1 - 0.15, (y0 + y1) / 2), 'THIN')
            else:
                V.line(((x0 + x1) / 2, y0 + 0.3), ((x0 + x1) / 2, y1 - 0.3), 'THIN')
                for sg in (-1, 1): V.line(((x0 + x1) / 2, y1 - 0.3), ((x0 + x1) / 2 + sg * 0.25, y1 - 0.75), 'THIN')
            if labels:
                q = V.P(((x0 + x1) / 2, (y0 + y1) / 2))
                s.text(q[0], q[1] + (4.0 if 'slope' in st else 0), st['id'], 2.0, ha='c', va='m', bold=True, kind='tag', mask=True); s.tag('stair', st['id'])

def site_front(s, V, P=None, labels=True):
    P = P or proj.load(); S = P['site']
    w = S['walkway']['box']; V.pline([(w[0], w[1]), (w[2], w[1]), (w[2], w[3]), (w[0], w[3])], 'THIN', True)
    for b in S['planters']:
        V.pline([(b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])], 'THIN', True)
        V.line((b[0], b[1]), (b[2], b[3]), 'XTHIN')
    c = S['court']['box']; V.pline([(c[0], c[1]), (c[2], c[1]), (c[2], c[3]), (c[0], c[3])], 'THIN', True)
    V.circle(tuple(S['court']['tree']), S['court']['tree_d'] / 2, 'THIN'); V.circle(tuple(S['court']['tree']), 0.15, 'THIN')   # R12-A1 tree pit Ø tree_d (off the grid-A GB2)

def tenant(s, V, P=None, level='ffl'):
    P = P or proj.load(); T = P['tenant']
    for cw in T['climbing_walls']:
        if level == 'ffl' and cw['z'][0] > 2: continue
        V.line(tuple(cw['a']), tuple(cw['b']), 'BYOWNER')
    b = T['counter']['box']
    if level == 'ffl': V.pline([(b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])], 'BYOWNER', True)

def mezz_outline(s, V, P=None, lay='HIDDEN'):
    P = P or proj.load()
    for rid in ('R21', 'R31'):
        r = proj.room(P, rid); V.pline([tuple(p) for p in r['poly']], lay, True)

def plan_base(s, V, level='ffl', P=None, rooms=True, doors_tags=True, light=False, grid=True):
    """Architectural base used by every discipline plan. light=True: thin, no fills (background for E / SN / S)."""
    P = P or proj.load()
    if grid: grids(s, V)
    if level == 'ffl':
        envelope(s, V); walls(s, V, P); doors(s, V, P, tags=doors_tags)
        fixtures(s, V, P); cubicles(s, V, P); stairs(s, V, P, labels=rooms); site_front(s, V, P)
        columns(s, V, z=1.5)
        if rooms: room_labels(s, V, 'ffl', P)
    else:
        envelope(s, V)
        columns(s, V, z=4.0 if level == 'mezz' else 6.0)
        r = proj.room(P, 'R21' if level == 'mezz' else 'R31'); V.pline([tuple(p) for p in r['poly']], 'THICK', True)
        stairs(s, V, P, labels=rooms)
        if rooms: room_labels(s, V, level, P)

def elev_marks(s, V):
    """Elevation reference marks: circle + solid pointer toward the face viewed."""
    marks = (('E1', (-9.4, 64.3), (1, 0), 'A-201'), ('E2', (18.9, 64.3), (-1, 0), 'A-201'), ('E3', (1.0, 63.0), (0, 1), 'A-202'), ('E4', (10.0, 122.4), (0, -1), 'A-202'))
    for lab, p, d, sh in marks:
        q = V.P(p); t = V.P((p[0] + d[0], p[1] + d[1])); u = np.array(t) - np.array(q); u = u / np.linalg.norm(u); n = np.array([-u[1], u[0]])
        c = np.array(q); tip = c + u * 6.6; s.group('em'); s.top = True
        s.fill([tuple(tip), tuple(c + n * 3.0 + u * 1.2), tuple(c - n * 3.0 + u * 1.2)], 0.0)
        s.circle(q, 4.4, 'MED', fillc='#fff'); s.line((q[0] - 4.4, q[1]), (q[0] + 4.4, q[1]), 'THIN')
        s.text(q[0], q[1] + 0.5, lab, 2.0, ha='c', va='b', bold=True, kind='sym'); s.text(q[0], q[1] - 0.5, sh, 2.0, ha='c', va='t', kind='sym')
        s.group(); s.top = False; s.ref(sh, 'elevation ' + lab)

def x_chain(s, V, y, xs, off=0.0, chain='xchain'):
    for a, b in zip(xs[:-1], xs[1:]):
        s.dim(V.P((a, y)), V.P((b, y)), off, value=b - a, chain=chain, h=2.0)
    s.dim(V.P((xs[0], y)), V.P((xs[-1], y)), off + (6 if off >= 0 else -6), value=xs[-1] - xs[0], chain=chain + '_total', h=2.0)

# ------------------------------------------------------------------ mesh slices for elevations / sections
_SEG = {}
def mesh_segs(axis, val, layers, clip=None):
    import meshslice as M
    key = (axis, round(val, 3), tuple(layers))
    if key not in _SEG:
        out = []
        for c, sg in M.section(axis, val, layers=list(layers)):
            for a, b in sg:
                out.append((c['layer'], tuple(np.round(a, 3)), tuple(np.round(b, 3))))
        seen = set(); ded = []
        for l, a, b in out:
            k = (l, a, b) if a <= b else (l, b, a)
            if k in seen or np.linalg.norm(np.array(a) - np.array(b)) < 0.02: continue
            seen.add(k); ded.append((l, a, b))
        _SEG[key] = ded
    segs = _SEG[key]
    if clip: segs = [s for s in segs if clip(s[1]) and clip(s[2])]
    return segs

def mesh_draw(s, V, axis, val, layers, laymap, clip=None):
    for l, a, b in mesh_segs(axis, val, layers, clip):
        lay = laymap.get(l)
        if lay: V.line(a, b, lay)

def ramp(s, V, st, labels=True):
    x0, y0, x1, y1 = st['box']; tl = st['top_landing']
    V.pline([(tl[0], tl[1]), (tl[2], tl[1]), (tl[2], tl[3]), (tl[0], tl[3])], 'MED', True)
    for a, b in st['runs']:
        V.pline([(x0, a), (x1, a), (x1, b), (x0, b)], 'MED', True)
        xm = (x0 + x1) / 2; V.line((xm, b - 0.3), (xm, a + 0.3), 'THIN')
        for sg in (-1, 1): V.line((xm, a + 0.3), (xm + sg * 0.25, a + 0.75), 'THIN')
    m = st['mid_landing']; V.pline([(x0, m[0]), (x1, m[0]), (x1, m[1]), (x0, m[1])], 'MED', True)
    if labels:
        q = V.P(((x0 + x1) / 2, (st['runs'][0][0] + st['runs'][0][1]) / 2))
        s.text(q[0], q[1] + 2.6, st['id'], 2.0, ha='c', va='b', bold=True, kind='tag', mask=True); s.tag('stair', st['id'])
