# Phase 5: shop drawings A3 (PDF, to scale) + the same GA sheets as DXF.
# Sheet coordinates in mm (A3 landscape 420 x 297). A Canvas draws every primitive to matplotlib and, for GA sheets, to ezdxf.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import paths
import json, os, math, collections, datetime
import numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import ezdxf

T = os.path.dirname(__file__); D = paths.OUT; OUTD = os.path.join(D, 'dwg'); os.makedirs(OUTD, exist_ok=True)
L = json.load(open(os.path.join(D, 'layout.json'))); CN = json.load(open(os.path.join(D, 'connections.json')))
AS = json.load(open(os.path.join(D, 'assemblies.json')))
SEC = L['sections']; MEM = L['members']; BYID = {m['id']: m for m in MEM}
PARTS = {p['id']: p for p in CN['parts']}; CONN = {c['id']: c for c in CN['connections']}
AMARK = AS['amark']; PMARK = AS['pmark']; MH = AS['member_holes']; PH = AS['plate_holes']
GY = list(L['grids']['y'].values()); GN = list(L['grids']['y'].keys())
PROJECT = 'ACTIVE SPACE HAT YAI · STEEL STRUCTURE'; REV = 'A'; DATE = '28.11.2026'
PT = 72 / 25.4      # points per mm
plt.rcParams.update({'font.family': 'DejaVu Sans'})

class Canvas:
    def __init__(self, title, no, scale_txt='', dxf=False):
        self.f = plt.figure(figsize=(420 / 25.4, 297 / 25.4)); self.ax = self.f.add_axes([0, 0, 1, 1])
        self.ax.set_xlim(0, 420); self.ax.set_ylim(0, 297); self.ax.set_aspect('equal'); self.ax.axis('off')
        self.title, self.no, self.scale = title, no, scale_txt
        self.doc = ezdxf.new('R2013', setup=True) if dxf else None
        if self.doc:
            for nm, col in (('GRID', 8), ('STEEL', 1), ('BRACE', 3), ('SECONDARY', 5), ('PLATE', 2), ('BOLT', 6), ('TEXT', 7), ('DIM', 4), ('ARCH', 9), ('FRAME', 7)):
                self.doc.layers.add(nm, color=col)
            self.msp = self.doc.modelspace()
        self.frame()
    def line(self, x0, y0, x1, y1, lw=0.25, c='k', ls='-', layer='STEEL'):
        self.ax.plot([x0, x1], [y0, y1], color=c, lw=lw * PT * 0.7, ls=ls, solid_capstyle='butt')
        if self.doc: self.msp.add_line((x0, y0), (x1, y1), dxfattribs={'layer': layer, 'linetype': 'DASHDOT' if ls not in ('-', 'solid') else 'CONTINUOUS'})
    def poly(self, pts, lw=0.25, c='k', fill=None, layer='STEEL', closed=True):
        xs = [p[0] for p in pts] + ([pts[0][0]] if closed else []); ys = [p[1] for p in pts] + ([pts[0][1]] if closed else [])
        if fill: self.ax.fill(xs, ys, color=fill, lw=0)
        self.ax.plot(xs, ys, color=c, lw=lw * PT * 0.7)
        if self.doc: self.msp.add_lwpolyline([(p[0], p[1]) for p in pts], close=closed, dxfattribs={'layer': layer})
    def rect(self, x0, y0, x1, y1, **k): self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], **k)
    def circle(self, x, y, r, lw=0.18, c='k', layer='BOLT', fill=None):
        self.ax.add_patch(plt.Circle((x, y), r, fill=bool(fill), fc=fill or 'none', ec=c, lw=lw * PT * 0.7))
        if self.doc: self.msp.add_circle((x, y), r, dxfattribs={'layer': layer})
    def text(self, x, y, s, h=2.5, ha='left', va='bottom', rot=0, c='k', bold=False, layer='TEXT'):
        self.ax.text(x, y, s, fontsize=h * PT * 1.25, ha=ha, va=va, rotation=rot, color=c, fontweight='bold' if bold else 'normal')
        if self.doc:
            al = {('left', 'bottom'): 'BOTTOM_LEFT', ('center', 'bottom'): 'BOTTOM_CENTER', ('right', 'bottom'): 'BOTTOM_RIGHT', ('left', 'center'): 'MIDDLE_LEFT',
                  ('center', 'center'): 'MIDDLE_CENTER', ('right', 'center'): 'MIDDLE_RIGHT', ('left', 'top'): 'TOP_LEFT', ('center', 'top'): 'TOP_CENTER', ('right', 'top'): 'TOP_RIGHT'}
            t = self.msp.add_text(s, height=h * 0.8, rotation=rot, dxfattribs={'layer': layer})
            t.set_placement((x, y), align=ezdxf.enums.TextEntityAlignment[al.get((ha, va), 'BOTTOM_LEFT')])
    def dim(self, x0, y0, x1, y1, off, txt=None, h=2.0, layer='DIM'):
        """aligned dimension between two points, offset perpendicular (+ left of direction)"""
        dx, dy = x1 - x0, y1 - y0; Ln = math.hypot(dx, dy)
        if Ln < 1e-6: return
        nx, ny = -dy / Ln, dx / Ln
        a = (x0 + nx * off, y0 + ny * off); b = (x1 + nx * off, y1 + ny * off)
        self.line(x0 + nx * off * 0.1, y0 + ny * off * 0.1, a[0] + nx * 1.5 * np.sign(off), a[1] + ny * 1.5 * np.sign(off), lw=0.13, c='#333', layer=layer)
        self.line(x1 + nx * off * 0.1, y1 + ny * off * 0.1, b[0] + nx * 1.5 * np.sign(off), b[1] + ny * 1.5 * np.sign(off), lw=0.13, c='#333', layer=layer)
        self.line(a[0], a[1], b[0], b[1], lw=0.13, c='#333', layer=layer)
        for p in (a, b): self.line(p[0] - 1, p[1] - 1, p[0] + 1, p[1] + 1, lw=0.25, c='#333', layer=layer)
        ang = math.degrees(math.atan2(dy, dx))
        if ang > 90 or ang < -90: ang += 180
        self.text((a[0] + b[0]) / 2 + nx * 0.6, (a[1] + b[1]) / 2 + ny * 0.6, txt, h=h, ha='center', va='bottom', rot=ang, c='#333', layer=layer)
    def frame(self):
        self.rect(10, 10, 410, 287, lw=0.5); self.rect(5, 5, 415, 292, lw=0.25)
        x0 = 250; y0 = 10
        self.rect(x0, y0, 410, 44, lw=0.35)
        for yy in (21, 32): self.line(x0, yy, 410, yy, lw=0.18)
        self.line(355, 10, 355, 44, lw=0.18); self.line(385, 10, 385, 32, lw=0.18)
        self.text(x0 + 2, 38, PROJECT, h=2.6, bold=True); self.text(x0 + 2, 34, 'Hat Yai, Songkhla · AISC 360-16 LRFD · ' + ('eco plan' if paths.ECO else 'model mz19'), h=1.8)
        self.text(x0 + 2, 25, self.title[:62], h=2.6, bold=True); self.text(x0 + 2, 22.3, self.title[62:124], h=1.9)
        self.text(x0 + 2, 13, f'SCALE {self.scale}' if self.scale else 'SCALE AS SHOWN', h=2.0)
        self.text(357, 13, f'DATE {DATE}', h=1.8); self.text(387, 25, f'REV {REV}', h=2.2); self.text(357, 25, 'A3', h=2.2)
        self.text(357, 34, 'DWG NO.', h=1.8); self.text(357, 37.5, self.no, h=3.2, bold=True)
        self.text(300, 13, 'units: mm, levels: m', h=1.6)
    def save(self, pdf):
        pdf.savefig(self.f); plt.close(self.f)
        if self.doc: self.doc.saveas(os.path.join(OUTD, f'{self.no}.dxf'))

SHEETS = []; BTYPES = []
def unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)
def frame_of(m):
    u = unit(np.subtract(m['p1'], m['p0'])); w = unit(m['web']); w = unit(w - u * (w @ u)); f = np.cross(u, w); return u, w, f
def grid_name(y):
    for g, n in zip(GY, GN):
        if abs(y - g) < 0.3: return n
    return None
def loc_txt(m):
    x, y = (m['p0'][0] + m['p1'][0]) / 2, (m['p0'][1] + m['p1'][1]) / 2
    gi = min(range(8), key=lambda i: abs(GY[i] - y)); return f'{GN[gi]}{"+" if y > GY[gi] else "-"}{abs(y - GY[gi]):.1f}/{"A" if x < 6 else "B"}'

# ================================================================ general notes / index
NOTES = ['GENERAL NOTES',
         '1. Steel: hot-rolled H, plates SS400 (TIS 1227 / JIS G3101, Fy 245). Lipped C purlins / girts TIS 1228 SSC400, galvanised Z275.',
         '   SHS STKR400, CHS STK400, round bars SR24. Optional SM520 for the +6.3 girder only if noted.',
         '2. Bolts: F10T (JIS B1186) fully pretensioned (turn-of-nut) at knees, apex, L2 splices. 8.8 snug-tight elsewhere. 4.6 for cleats.',
         '   Holes: d+2 (<= M24), d+3 (> M24). Anchor rods SS400 threaded, nuts + plate washers, 50 mm non-shrink grout.',
         '3. Welding: E70XX (AWS D1.1). Fillet sizes as shown; CJP = complete joint penetration, UT 100 %. Shop welds only unless noted.',
         '4. Top of pedestal TOP -0.20 for main columns and wind posts (base plates buried below the +0.20 street paving).',
         '5. Surface: SSPC-SP10 blast, zinc-rich primer 75 µm + intermediate 125 µm + finish (red RAL by architect for exposed L2 steel).',
         '6. Tolerances: AISC 303 / JIS Z 8318 fabrication; erection to AISC 303 section 7. Camber: none.',
         '7. Design: AISC 360-16 LRFD, DAM. Loads: Ministerial Reg. / DPT 1311-50 (zone 4A, V50 25 m/s, TF 1.2). LL 5.0 kPa floors, stairs.',
         '8. Climbing walls: anchors on line B columns / gable posts / +6.3 deck sized for 8 kN per protection point, 12 kN per top anchor',
         '   and per auto-belay. Wall builder to submit the subframe and its connection points for approval.',
         '9. Concrete f\'c 28 MPa assumed for pedestals. Anchor embedment and breakout to ACI 318 ch.17 by the foundation engineer.',
         '10. Do not scale from drawings. Grids and levels from ' + ('model/eco' if paths.ECO else 'model mz19 (virtual-walk/model)') + '.']

# ================================================================ GA sheets
COLS = dict(MAIN='#b0281a', ROOF='#1f6fb2', BRACE='#108060', WALL='#6d7a80', FL2='#c2560f', RIB='#d35400', BD='#7a3a9c', CM='#a5830a', BR='#a5830a', STAIR='#237a40', MISC='#55616b', CY='#2a8f99')
LAYER = dict(MAIN='STEEL', ROOF='SECONDARY', BRACE='BRACE', WALL='SECONDARY', FL2='STEEL', RIB='STEEL', BD='STEEL', CM='STEEL', BR='STEEL', STAIR='STEEL', MISC='SECONDARY', CY='STEEL')
def ga_plan(no, title, sel, scale, origin, zcut=None, marks=True, extra=None):
    cv = Canvas(title, no, f'1:{scale}', dxf=True); s = 1000 / scale
    ox, oy = origin
    X = lambda y: ox + (y - 64.5) * s; Y = lambda x: oy + (x + 6.5) * s
    for g, n in zip(GY, GN):
        cv.line(X(g), Y(-6.0), X(g), Y(18.0), lw=0.13, c='#888', ls=(0, (6, 2, 1, 2)), layer='GRID')
        cv.circle(X(g), Y(18.0) + 3.5, 3.2, c='#444', layer='GRID'); cv.text(X(g), Y(18.0) + 3.5, n, h=3, ha='center', va='center', layer='GRID')
    for x, n in ((-4.84, 'A'), (16.86, 'B')):
        cv.line(X(64.8), Y(x), X(120.2), Y(x), lw=0.13, c='#888', ls=(0, (6, 2, 1, 2)), layer='GRID')
        cv.circle(X(64.8) - 3.5, Y(x), 3.2, c='#444', layer='GRID'); cv.text(X(64.8) - 3.5, Y(x), n, h=3, ha='center', va='center', layer='GRID')
    for a, b in zip(GY[:-1], GY[1:]): cv.dim(X(a), Y(-6.0), X(b), Y(-6.0), -4, f'{(b-a)*1000:.0f}')
    cv.dim(X(GY[0]), Y(-6.0), X(GY[-1]), Y(-6.0), -10, f'{(GY[-1]-GY[0])*1000:.0f}')
    cv.dim(X(120.0), Y(-4.84), X(120.0), Y(16.86), -4, '21700')
    seen = set()
    for m in MEM:
        if not sel(m): continue
        c = COLS[m['sys']]; lw = 0.5 if m['pre'] in ('C', 'R', 'B', 'WP') else 0.25
        a, b = m['p0'], m['p1']
        if abs(a[0] - b[0]) < 1e-3 and abs(a[1] - b[1]) < 1e-3:
            p = SEC[m['sec']]; w = p['h'] / 1000 * s; f_ = p.get('b', p['h']) / 1000 * s
            wd = np.array(m['web'])
            ww, ff = (w, f_) if abs(wd[1]) > 0.7 else (f_, w)
            cv.rect(X(a[1]) - ww / 2, Y(a[0]) - ff / 2, X(a[1]) + ww / 2, Y(a[0]) + ff / 2, lw=0.35, c=c, fill=c, layer=LAYER[m['sys']])
            lbl = AMARK.get(m['id'], '')
            if marks and lbl: cv.text(X(a[1]) + 1.2, Y(a[0]) + 1.2, lbl, h=1.6, c=c)
            continue
        cv.line(X(a[1]), Y(a[0]), X(b[1]), Y(b[0]), lw=lw, c=c, ls='--' if m['pre'] in ('RB', 'VB', 'SR') else '-', layer=LAYER[m['sys']])
        lbl = AMARK.get(m['id'], '')
        if marks and lbl and m['pre'] not in ('SR', 'HP', 'HR') and m['L'] > 0.8:
            key = (lbl, round(a[0], 0), round((a[1] + b[1]) / 2, 0))
            if key in seen: continue
            seen.add(key); mx, my = X((a[1] + b[1]) / 2), Y((a[0] + b[0]) / 2)
            ang = math.degrees(math.atan2(Y(b[0]) - Y(a[0]), X(b[1]) - X(a[1])))
            if ang > 90 or ang < -90: ang += 180
            cv.text(mx, my + 0.4, lbl, h=1.5, ha='center', rot=ang, c=c)
    if extra: extra(cv, X, Y, s)
    cv.text(15, 280, title, h=4, bold=True)
    SHEETS.append(cv)

def anchor_extra(cv, X, Y, s):
    rows = []
    for c in CN['connections']:
        if c['type'] not in ('BPF', 'BPP'): continue
        m = BYID[c['members'][0]]
        for pid in c['parts']:
            p = PARTS[pid]
            if p['name'] != 'base plate': continue
            o = np.array(p['o']); u = np.array(p['u']); v = np.array(p['v'])
            corners = [o + u * a * p['L'] / 2 + v * b * p['W'] / 2 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            cv.poly([(X(q[1]), Y(q[0])) for q in corners], lw=0.35, c='#2c3e50', layer='PLATE')
        for bi in c['bolts']:
            b = CN['bolts'][bi]
            if b['kind'] == 'anchor': cv.circle(X(b['p'][1]), Y(b['p'][0]), max(0.35, b['d'] * 1000 / 2 * s / 1000 * 1.0), c='#8e44ad', fill='#8e44ad')
        lvl = c['at'][2]
        cv.text(X(c['at'][1]) + 1.5, Y(c['at'][0]) - 3.2, f'{c["id"]}  TOP {lvl - 0.0:+.2f}', h=1.3, c='#2c3e50')
        rows.append(c)
    # base type table
    typ = collections.OrderedDict()
    for c in rows:
        k = (c['type'], c['spec'].get('plate'), c['spec'].get('anchors'))
        typ.setdefault(k, []).append(c['id'])
    x0, y0 = 300, 262
    cv.text(x0, y0 + 3, 'BASE PLATE SCHEDULE (see S-105)', h=2.2, bold=True)
    for i, (k, ids) in enumerate(list(typ.items())[:40]):
        cv.text(x0, y0 - 3.3 * (i + 1), f'BT{i+1}  {k[1]}  {k[2].split(",")[0]}  x{len(ids)}', h=1.5)
    BTYPES[:] = list(typ.items())

def ga_elev(no, title, sel, scale, origin, axis, xlim, lbl_axis):
    cv = Canvas(title, no, f'1:{scale}', dxf=True); s = 1000 / scale; ox, oy = origin
    H = lambda p: ox + (p[axis] - xlim[0]) * s; V = lambda p: oy + (p[2] + 0.5) * s
    for zz, t in ((-0.2, 'TOP -0.20'), (0.2, '+0.20'), (1.0, 'FFL +1.00'), (3.4, '+3.40'), (4.2, '+4.20'), (6.3, '+6.30'), (7.0, '+7.00'), (15.0, '+15.00')):
        y = V([0, 0, zz]); cv.line(ox - 5, y, ox + (xlim[1] - xlim[0]) * s + 5, y, lw=0.1, c='#aaa', ls=':', layer='GRID')
        cv.text(ox + (xlim[1] - xlim[0]) * s + 6, y, t, h=1.6, va='center', layer='GRID')
    if axis == 1:
        for g, n in zip(GY, GN):
            if xlim[0] <= g <= xlim[1]:
                x = ox + (g - xlim[0]) * s; cv.line(x, V([0, 0, -0.5]), x, V([0, 0, 16.6]), lw=0.1, c='#888', ls=(0, (6, 2, 1, 2)), layer='GRID')
                cv.circle(x, V([0, 0, 16.6]) + 3.5, 3.2, c='#444', layer='GRID'); cv.text(x, V([0, 0, 16.6]) + 3.5, n, h=3, ha='center', va='center')
    else:
        for xx, n in ((-4.84, 'A'), (16.86, 'B'), (6.0, 'R')):
            x = ox + (xx - xlim[0]) * s; cv.line(x, V([0, 0, -0.5]), x, V([0, 0, 16.6]), lw=0.1, c='#888', ls=(0, (6, 2, 1, 2)), layer='GRID')
            cv.circle(x, V([0, 0, 16.6]) + 3.5, 3.2, c='#444', layer='GRID'); cv.text(x, V([0, 0, 16.6]) + 3.5, n, h=3, ha='center', va='center')
    seen = set()
    for m in MEM:
        if not sel(m): continue
        c = COLS[m['sys']]; p = SEC[m['sec']]
        a, b = m['p0'], m['p1']
        if abs(H(a) - H(b)) < 0.05 and abs(V(a) - V(b)) < 0.05:
            cv.circle(H(a), V(a), 0.5, c=c, layer=LAYER[m['sys']]); continue
        # draw section depth as a band when the web lies in the view plane
        u, w, f = frame_of(m); view_n = np.eye(3)[0 if axis == 1 else 1]
        if abs(w @ view_n) < 0.3 and m['pre'] in ('C', 'R', 'B', 'WP', 'J', 'HN'):
            d = (p['h'] if m['pre'] != 'HN' else p['b']) / 2000
            if m['pre'] == 'HN':
                hn = m['hn']; q = [m['p0'], m['p1'], [m['p1'][0], m['p1'][1], hn['top1']], [m['p0'][0], m['p0'][1], hn['top0']]]
                cv.poly([(H(z), V(z)) for z in q], lw=0.3, c=c, fill=c + '30', layer=LAYER[m['sys']])
            else:
                q = [np.add(a, w * d), np.add(b, w * d), np.subtract(b, w * d), np.subtract(a, w * d)]
                cv.poly([(H(z), V(z)) for z in q], lw=0.3, c=c, fill=c + '30', layer=LAYER[m['sys']])
        else:
            cv.line(H(a), V(a), H(b), V(b), lw=0.35 if m['pre'] in ('C', 'R', 'B', 'WP') else 0.2, c=c, ls='--' if m['pre'] in ('RB', 'VB', 'SR') else '-', layer=LAYER[m['sys']])
        lbl = AMARK.get(m['id'], '')
        if lbl and m['L'] > 1.0 and m['pre'] not in ('SR', 'HR', 'HP', 'G', 'P'):
            key = (lbl, round(H(a)), round(V(a)))
            if key in seen: continue
            seen.add(key)
            ang = math.degrees(math.atan2(V(b) - V(a), H(b) - H(a)))
            if ang > 90 or ang < -90: ang += 180
            cv.text((H(a) + H(b)) / 2, (V(a) + V(b)) / 2 + 0.6, lbl, h=1.6, ha='center', rot=ang, c=c)
    # plates of connections on this plane
    for pp in CN['parts']:
        o = np.array(pp['o'])
        if not sel_plane(o, axis, title): continue
        u = np.array(pp['u']); v = np.array(pp['v']); n_ = np.cross(u, v)
        cs = [o + u * a * pp['L'] / 2 + v * b_ * pp['W'] / 2 + n_ * c_ * pp['t'] / 2 for a in (-1, 1) for b_ in (-1, 1) for c_ in (-1, 1)]
        pts = np.array([(H(z), V(z)) for z in cs])
        hull = convex(pts)
        if len(hull) >= 3: cv.poly([tuple(x) for x in hull], lw=0.15, c='#2c3e50', fill='#2c3e5040', layer='PLATE')
    cv.text(15, 280, title, h=4, bold=True)
    SHEETS.append(cv)
PLANE = {}
def sel_plane(o, axis, title): return PLANE[title](o)
def convex(P):
    P = sorted(set(map(tuple, np.round(P, 3))))
    if len(P) < 3: return P
    def cr(o, a, b): return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in P:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(P):
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]

def base_details():
    cv = Canvas('BASE PLATE + ANCHOR DETAILS (types BT1..)', 'S-105', '1:10 / 1:20', dxf=True)
    n = len(BTYPES); cols = 5
    for i, (k, ids) in enumerate(BTYPES[:15]):
        c = CONN[ids[0]]; m = BYID[c['members'][0]]
        bp = [PARTS[p] for p in c['parts'] if PARTS[p]['name'] == 'base plate'][0]
        sc = 10 if bp['L'] <= 0.45 else 20; s = 1000 / sc
        cx = 15 + (i % cols) * 80 + 38; cy = 262 - (i // cols) * 80 - 34
        uu, vv = np.abs(bp['u']), np.abs(bp['v'])
        Lx, Wy = (uu[0] * bp['L'] + vv[0] * bp['W']) * s, (uu[1] * bp['L'] + vv[1] * bp['W']) * s
        cv.rect(cx - Lx / 2, cy - Wy / 2, cx + Lx / 2, cy + Wy / 2, lw=0.35, layer='PLATE')
        p = SEC[m['sec']]; hh, bb = p['h'] / 1000 * s, p.get('b', p['h']) / 1000 * s
        dx = (m['p0'][0] - bp['o'][0]) * s; dy = (m['p0'][1] - bp['o'][1]) * s
        if p['t'] == 'H':
            wd = np.array(m['web']); depth_x = abs(wd[0]) > 0.7
            H_, B_ = (hh, bb) if depth_x else (bb, hh)
            cv.rect(cx + dx - H_ / 2, cy + dy - B_ / 2, cx + dx + H_ / 2, cy + dy + B_ / 2, lw=0.18, c='#b0281a', layer='STEEL')
        else:
            cv.rect(cx + dx - hh / 2, cy + dy - bb / 2, cx + dx + hh / 2, cy + dy + bb / 2, lw=0.18, c='#b0281a', layer='STEEL')
        xs, ys = [], []
        for bi in c['bolts']:
            b = CN['bolts'][bi]
            if b['kind'] != 'anchor': continue
            ax_ = (b['p'][0] - bp['o'][0]) * s; ay_ = (b['p'][1] - bp['o'][1]) * s
            cv.circle(cx + ax_, cy + ay_, (b['d'] * 1000 + 6) / 2 / sc, lw=0.2); xs.append(round(b['p'][0] - bp['o'][0], 3)); ys.append(round(b['p'][1] - bp['o'][1], 3))
        cv.dim(cx - Lx / 2, cy - Wy / 2, cx + Lx / 2, cy - Wy / 2, -4, f'{Lx/s*1000:.0f}', h=1.5)
        cv.dim(cx + Lx / 2, cy - Wy / 2, cx + Lx / 2, cy + Wy / 2, -4, f'{Wy/s*1000:.0f}', h=1.5)
        ux = sorted(set(xs)); uy = sorted(set(ys))
        if len(ux) > 1: cv.dim(cx + ux[0] * s, cy + Wy / 2, cx + ux[-1] * s, cy + Wy / 2, 3, f'{(ux[-1]-ux[0])*1000:.0f}', h=1.4)
        if len(uy) > 1: cv.dim(cx - Lx / 2, cy + uy[0] * s, cx - Lx / 2, cy + uy[-1] * s, 3, f'{(uy[-1]-uy[0])*1000:.0f}', h=1.4)
        gx = min((-4.84, 16.86), key=lambda g: abs(g - m['p0'][0])); off = (m['p0'][0] - gx) * 1000
        cv.text(cx - 36, cy + 30, f'BT{i+1}  {c["type"]}  x{len(ids)}', h=2.2, bold=True)
        cv.text(cx - 36, cy + 27, f'{k[1]}  t={k[1].split("x")[0][2:]}', h=1.5)
        cv.text(cx - 36, cy + 24.5, k[2][:52], h=1.3)
        cv.text(cx - 36, cy - 32, f'col {m["sec"]} · CL x = grid {"A" if gx < 0 else "B"} {off:+.0f}' if abs(off) < 400 else f'col {m["sec"]}', h=1.3, c='#b0281a')
        cv.text(cx - 36, cy - 34.5, 'TOP ' + f'{m["p0"][2]:+.2f}' + ('  shear lug PL' + c['spec'].get('lug', '') if c['type'] == 'BPF' else ''), h=1.3)
    SHEETS.append(cv)

# ================================================================ assembly drawings
def assembly_sheet(cvs, slot, nslots, a):
    """draw one assembly in a horizontal band: elevation (u vs w) + plan (u vs f) + parts table"""
    m = BYID[a['members'][0]] if a['members'] else None
    top = 270 - slot * (250 / nslots); band = 250 / nslots
    cv = cvs
    if m is None:
        cv.text(15, top, f'{a["mark"]}  (loose plate)  x{a["qty"]}', h=3, bold=True); return
    u, w, f = frame_of(m); p0 = np.array(m['p0']); Ltot = m['L'] * 1000
    p = SEC[m['sec']]; dep = p['h']; wid = p.get('b', p['h'])
    allpts = [p0, np.array(m['p1'])]
    parts = [PARTS[x['pid']] for x in a['parts']]; subs = [BYID[s] for s in a['sub']]
    def loc(q): q = np.asarray(q) - p0; return np.array([q @ u * 1000, q @ w * 1000, q @ f * 1000])
    ext = [loc(z) for z in allpts]
    for pp in parts:
        o = np.array(pp['o']); uu = np.array(pp['u']); vv = np.array(pp['v']); nn = np.cross(uu, vv)
        for a_ in (-1, 1):
            for b_ in (-1, 1):
                for c_ in (-1, 1): ext.append(loc(o + uu * a_ * pp['L'] / 2 + vv * b_ * pp['W'] / 2 + nn * c_ * pp['t'] / 2))
    for sm in subs:
        ext += [loc(sm['p0']), loc(sm['p1'])]; hn = sm.get('hn')
        if hn: ext += [loc([sm['p0'][0], sm['p0'][1], hn['top0']])]
    E = np.array(ext)
    umin, umax = min(E[:, 0].min(), 0), max(E[:, 0].max(), Ltot)
    wmin, wmax = min(E[:, 1].min(), -dep / 2), max(E[:, 1].max(), dep / 2)
    fmin, fmax = min(E[:, 2].min(), -wid / 2), max(E[:, 2].max(), wid / 2)
    avail_w = 230; avail_h = band * 0.42
    span_u = umax - umin
    for sc in (5, 10, 15, 20, 25, 30, 40, 50, 75, 100):
        if span_u / sc <= avail_w and max(wmax - wmin, fmax - fmin) / sc <= avail_h: break
    s = 1 / sc; ox = 20 - umin * s
    yE = top - 10 - (wmax) * s; yP = yE + wmin * s - 12 - fmax * s
    cv.text(15, top, f'{a["mark"]}', h=4, bold=True)
    cv.text(38, top, f'x{a["qty"]}   {a["main_sec"]} {a["grade"]}  L={Ltot:.0f}   {a["unit_kg"]:.1f} kg/pc   1:{sc}   {a["role"][:50]}', h=2.0)
    locs = ', '.join(loc_txt(BYID[x]) for x in a['members'][:8]) + (' ...' if len(a['members']) > 8 else '')
    cv.text(38, top - 3.2, f'location (grid): {locs}', h=1.6, c='#555')
    # --- elevation (u horizontal, w vertical)
    def EV(q3): return (ox + q3[0] * s, yE + q3[1] * s)
    def PV(q3): return (ox + q3[0] * s, yP + q3[2] * s)
    def member_outline(view, mm, col):
        uu, ww, ff = frame_of(mm); a0 = loc(mm['p0']); a1 = loc(mm['p1']); pr = SEC[mm['sec']]
        if mm.get('hn'):
            hn = mm['hn']; q = [a0, a1, loc([mm['p1'][0], mm['p1'][1], hn['top1']]), loc([mm['p0'][0], mm['p0'][1], hn['top0']])]
            if view == 'E': cv.poly([EV(z) for z in q], lw=0.3, c=col)
            else: cv.rect(*PV(a0 - np.array([0, 0, hn['b'] * 500])), *PV(a1 + np.array([0, 0, hn['b'] * 500])), lw=0.3, c=col)
            return
        hw = pr['h'] / 2; hb = pr.get('b', pr['h']) / 2
        if view == 'E':
            cv.poly([EV(a0 + [0, hw, 0]), EV(a1 + [0, hw, 0]), EV(a1 - [0, hw, 0]), EV(a0 - [0, hw, 0])], lw=0.35, c=col)
            if pr['t'] == 'H':
                tf = pr['tf']
                for sg in (1, -1): cv.line(*EV(a0 + [0, sg * (hw - tf), 0]), *EV(a1 + [0, sg * (hw - tf), 0]), lw=0.13, c=col)
        else:
            cv.poly([PV(a0 + [0, 0, hb]), PV(a1 + [0, 0, hb]), PV(a1 - [0, 0, hb]), PV(a0 - [0, 0, hb])], lw=0.35, c=col)
            if pr['t'] == 'H':
                for sg in (1, -1): cv.line(*PV(a0 + [0, 0, sg * pr['tw'] / 2]), *PV(a1 + [0, 0, sg * pr['tw'] / 2]), lw=0.13, c=col, ls='--')
    member_outline('E', m, 'k'); member_outline('P', m, 'k')
    for sm in subs: member_outline('E', sm, '#333'); member_outline('P', sm, '#333')
    for pp in parts:
        o = np.array(pp['o']); uu = np.array(pp['u']); vv = np.array(pp['v']); nn = np.cross(uu, vv)
        cs = [loc(o + uu * a_ * pp['L'] / 2 + vv * b_ * pp['W'] / 2 + nn * c_ * pp['t'] / 2) for a_ in (-1, 1) for b_ in (-1, 1) for c_ in (-1, 1)]
        for view, fn in (('E', EV), ('P', PV)):
            h_ = convex(np.array([fn(z) for z in cs]))
            if len(h_) >= 3: cv.poly([tuple(x) for x in h_], lw=0.2, c='#1a5276', fill='#1a527622')
        c0 = loc(o); tx, ty = EV(c0)
        cv.text(tx, ty + 1, PMARK[pp['id']], h=1.5, c='#1a5276')
    # holes in the main member
    for hh in MH.get(m['id'], [])[:200]:
        if hh['ax'] == 'web': cv.circle(*EV([hh['s'], hh['w'], 0]), max(0.4, hh['d'] / 2 * s), lw=0.12, c='#7d3c98')
        else: cv.circle(*PV([hh['s'], 0, hh['f']]), max(0.4, hh['d'] / 2 * s), lw=0.12, c='#7d3c98')
    # dimensions: overall + part positions along u (chain under the elevation)
    cv.dim(*EV([0, wmin, 0]), *EV([Ltot, wmin, 0]), -5, f'{Ltot:.0f}')
    if Ltot > 12000:                                   # shop CJP splice (stock 12 m)
        sp = 10000 if m['pre'] == 'C' else round(Ltot / 2)
        cv.line(*EV([sp, wmax + 3 / s, 0]), *EV([sp, wmin - 3 / s, 0]), lw=0.35, c='#7b241c', ls='--')
        cv.text(*EV([sp, wmax, 0]), f'  SHOP SPLICE CJP @ {sp:.0f} (UT 100 %)', h=1.6, c='#7b241c')
    pos = sorted(set([0, round(Ltot)] + [round(loc(np.array(PARTS[x['pid']]['o']))[0]) for x in a['parts'] if 0 < loc(np.array(PARTS[x['pid']]['o']))[0] < Ltot]))
    if 2 < len(pos) <= 26:
        for a_, b_ in zip(pos[:-1], pos[1:]):
            if b_ - a_ > 20: cv.dim(*EV([a_, wmax, 0]), *EV([b_, wmax, 0]), 3, f'{b_-a_:.0f}', h=1.4)
    cv.text(*PV([umin, fmin, fmin]), '', h=1)
    cv.text(ox + umin * s, yE + wmax * s + 6 if len(pos) > 2 else yE + wmax * s + 2, 'ELEVATION', h=1.6, c='#555')
    cv.text(ox + umin * s, yP + fmax * s + 1.5, 'PLAN / FLANGE VIEW', h=1.6, c='#555')
    # parts table
    rows = collections.OrderedDict()
    rows[m['sec']] = [m['sec'], 1, f'{Ltot:.0f}', f'{m["kg"]:.1f}', m['grade']]
    for sm in subs: rows['sub' + sm['id']] = [f'{sm["sec"]} (haunch)', 1, f'{sm["L"]*1000:.0f}', f'{sm["kg"]:.1f}', 'SS400']
    for x in a['parts']:
        pp = PARTS[x['pid']]; mk = PMARK[x['pid']]
        if mk in rows: rows[mk][1] += 1
        else: rows[mk] = [f'{mk} PL{pp["t"]*1000:.0f}x{pp["W"]*1000:.0f}x{pp["L"]*1000:.0f}', 1, '', f'{pp["kg"]:.1f}', pp['grade']]
    tx = 262; ty = top - 2
    cv.text(tx, ty, 'PART', h=1.6, bold=True); cv.text(tx + 58, ty, 'QTY', h=1.6, bold=True); cv.text(tx + 70, ty, 'L', h=1.6, bold=True); cv.text(tx + 84, ty, 'kg', h=1.6, bold=True); cv.text(tx + 98, ty, 'GRADE', h=1.6, bold=True)
    for i, (k, r) in enumerate(list(rows.items())[:int(band / 3.2) - 3]):
        yy = ty - 3.0 * (i + 1)
        cv.text(tx, yy, r[0][:34], h=1.5); cv.text(tx + 58, yy, str(r[1]), h=1.5); cv.text(tx + 70, yy, r[2], h=1.5); cv.text(tx + 84, yy, r[3], h=1.5); cv.text(tx + 98, yy, r[4], h=1.5)
    # welds
    wl = collections.Counter()
    for x in a['parts']:
        for wd in CONN[PARTS[x['pid']]['conn']]['welds']: wl[('CJP' if wd['type'] == 'CJP' else f'FW{wd["size"]}') + ' ' + wd['where'][:28]] += 1
    yy = ty - 3.0 * (min(len(rows), int(band / 3.2) - 3) + 1.5)
    for k_, v_ in list(wl.items())[:4]:
        cv.text(tx, yy, f'weld {k_}', h=1.4, c='#7b241c'); yy -= 2.6
    hl = MH.get(m['id'], [])
    if hl:
        yy -= 1.5; cv.text(tx, yy, 'HOLES (s from start, face, offset, Ø)', h=1.4, bold=True); yy -= 2.6
        hl2 = sorted(hl, key=lambda h_: h_['s'])
        maxr = int((yy - (top - band + 6)) / 2.4)
        for h_ in hl2[:max(0, maxr * 2)][::1]:
            pass
        rows_h = [f'{h_["s"]:.0f}  {h_["ax"][:3]}  {(h_["w"] if h_["ax"] == "web" else h_["f"]):+.0f}  Ø{h_["d"]}' for h_ in hl2]
        for j in range(0, min(len(rows_h), max(0, maxr) * 3)):
            cv.text(tx + (j % 3) * 46, yy - 2.4 * (j // 3), rows_h[j], h=1.25, c='#7d3c98')
        if len(rows_h) > max(0, maxr) * 3: cv.text(tx, top - band + 6, f'... {len(rows_h)} holes, full list in NC file {a["mark"]}.nc1', h=1.3, c='#7d3c98')
    cv.line(10, top - band + 4, 245, top - band + 4, lw=0.13, c='#bbb')

def part_sheet(cv, i, pm):
    """single-part drawing in a 4 x 2 grid"""
    col, row = i % 4, i // 4
    x0, y0 = 15 + col * 98, 270 - row * 118
    Lp, Wp, t = pm['L'], pm['W'], pm['t']
    sc = 1
    for sc in (1, 2, 2.5, 4, 5, 8, 10, 15, 20):
        if Lp / sc <= 80 and Wp / sc <= 70: break
    s = 1 / sc
    cv.text(x0, y0, f'{pm["mark"]}', h=3.5, bold=True); cv.text(x0 + 14, y0, f'PL{t} x {Wp} x {Lp}   {pm["grade"]}   x{pm["qty"]}   {pm["kg"]:.2f} kg   1:{sc:g}', h=1.7)
    cv.text(x0 + 14, y0 - 3, f'{pm["name"]} ({pm["conn_type"]})', h=1.5, c='#555')
    cx, cy = x0 + 45, y0 - 50
    cv.rect(cx - Lp / 2 * s, cy - Wp / 2 * s, cx + Lp / 2 * s, cy + Wp / 2 * s, lw=0.35)
    hs = pm['holes']
    for (hx, hy, d) in hs[:60]: cv.circle(cx + hx * s, cy + hy * s, max(0.4, d / 2 * s), lw=0.15, c='#7d3c98')
    cv.dim(cx - Lp / 2 * s, cy - Wp / 2 * s, cx + Lp / 2 * s, cy - Wp / 2 * s, -5, f'{Lp}', h=1.5)
    cv.dim(cx + Lp / 2 * s, cy - Wp / 2 * s, cx + Lp / 2 * s, cy + Wp / 2 * s, -5, f'{Wp}', h=1.5)
    if hs:
        xs = sorted(set(round(h[0]) for h in hs)); ys = sorted(set(round(h[1]) for h in hs))
        if 1 < len(xs) <= 8:
            pts = [-Lp / 2] + xs + [Lp / 2]
            for a_, b_ in zip(pts[:-1], pts[1:]):
                if b_ - a_ > 5: cv.dim(cx + a_ * s, cy + Wp / 2 * s, cx + b_ * s, cy + Wp / 2 * s, 3, f'{b_-a_:.0f}', h=1.3)
        if 1 < len(ys) <= 8:
            pts = [-Wp / 2] + ys + [Wp / 2]
            for a_, b_ in zip(pts[:-1], pts[1:]):
                if b_ - a_ > 5: cv.dim(cx - Lp / 2 * s, cy + a_ * s, cx - Lp / 2 * s, cy + b_ * s, 3, f'{b_-a_:.0f}', h=1.3)
        dset = collections.Counter(h[2] for h in hs)
        cv.text(x0, y0 - 100, '  '.join(f'{n}-Ø{d}' for d, n in dset.items()), h=1.6, c='#7d3c98')

# ================================================================ build
def main():
    pdf_path = os.path.join(D, 'ActiveSpace_Steel_ShopDrawings_A3.pdf')
    idx = []
    with PdfPages(pdf_path) as pdf:
        # cover / notes
        cv = Canvas('COVER, DRAWING LIST, GENERAL NOTES', 'S-000')
        cv.text(15, 270, 'ACTIVE SPACE HAT YAI', h=9, bold=True); cv.text(15, 258, 'STEEL STRUCTURE · SHOP DRAWINGS (A3)', h=5)
        for i, t in enumerate(NOTES): cv.text(15, 240 - i * 5.2, t, h=2.2, bold=(i == 0))
        SHEETS.append(cv)
        # GA
        hi = lambda m: m['sys'] == 'ROOF' and m['pre'] in ('P', 'SR', 'ES') or m['sys'] == 'BRACE' and m['pre'] in ('RB', 'ST') and m['p0'][2] > 6.5 or m['pre'] == 'R' or m['pre'] == 'HN'
        ga_plan('S-101', 'ANCHOR BOLT PLAN · TOP -0.20 (main) / slab bases', lambda m: m['pre'] in ('C', 'WP', 'SC') and m['p0'][2] < 1.3, 200, (28, 95), extra=anchor_extra, marks=False)
        ga_plan('S-102', 'ROOF FRAMING PLAN · purlins, bracing, rafters', hi, 150, (30, 70))
        ga_plan('S-103', 'FRAMING PLAN +3.40 .. +4.20 · front L2, co-working mezz, bridge', lambda m: m['sys'] in ('FL2', 'RIB', 'CM', 'BR') and m['pre'] not in ('FP',) or (m['pre'] == 'C' and m['sys'] == 'MAIN'), 150, (30, 70))
        ga_plan('S-104', 'FRAMING PLAN +6.30 · bouldering deck, stairs', lambda m: m['sys'] in ('BD', 'STAIR') or (m['pre'] in ('C', 'WP') and m['sys'] == 'MAIN' and m['p0'][1] < 89), 150, (30, 70))
        for gi, (g, n) in enumerate(zip(GY, GN)):
            t = f'ELEVATION GRID {n} (y = {g})'
            PLANE[t] = (lambda gg: (lambda o: abs(o[1] - gg) < 0.45))(g)
            ga_elev(f'S-2{gi+1:02d}', t, (lambda gg: (lambda m: abs(m['p0'][1] - gg) < 0.45 and abs(m['p1'][1] - gg) < 0.45))(g), 100, (40, 60), 0, (-6.0, 18.0), 'x')
        for xx, n, no in ((-4.84, 'A', 'S-211'), (16.86, 'B', 'S-212')):
            t = f'ELEVATION LINE {n} (x = {xx})'
            PLANE[t] = (lambda x_: (lambda o: abs(o[0] - x_) < 0.7))(xx)
            ga_elev(no, t, (lambda x_: (lambda m: abs(m['p0'][0] - x_) < 0.7 and abs(m['p1'][0] - x_) < 0.7))(xx), 150, (20, 70), 1, (65.5, 120.0), 'y')
        base_details()
        for cvs in SHEETS:
            cvs.save(pdf); idx.append((cvs.no, cvs.title))
        # assembly sheets
        A = AS['assemblies']
        big = [a for a in A if a['members'] and (a['main_sec'].startswith('H') and (BYID[a['members'][0]]['L'] > 3.0 or len(a['parts']) > 3))]
        small = [a for a in A if a not in big]
        order = sorted(big, key=lambda a: (a['mark'].rstrip('0123456789'), int(''.join(ch for ch in a['mark'] if ch.isdigit()) or 0)))
        k = 0
        for i in range(0, len(order), 2):
            k += 1; no = f'A-{k:03d}'; cv = Canvas('ASSEMBLY ' + ', '.join(a['mark'] for a in order[i:i + 2]), no)
            for j, a in enumerate(order[i:i + 2]): assembly_sheet(cv, j, 2, a)
            cv.save(pdf); idx.append((no, cv.title))
        sm = sorted(small, key=lambda a: (a['mark'].rstrip('0123456789'), int(''.join(ch for ch in a['mark'] if ch.isdigit()) or 0)))
        for i in range(0, len(sm), 4):
            k += 1; no = f'A-{k:03d}'; cv = Canvas('ASSEMBLY ' + ', '.join(a['mark'] for a in sm[i:i + 4]), no)
            for j, a in enumerate(sm[i:i + 4]): assembly_sheet(cv, j, 4, a)
            cv.save(pdf); idx.append((no, cv.title))
        # single parts
        PM = AS['parts']
        for i in range(0, len(PM), 8):
            no = f'P-{i // 8 + 1:03d}'; cv = Canvas('SINGLE PARTS ' + f'{PM[i]["mark"]} .. {PM[min(i + 7, len(PM) - 1)]["mark"]}', no)
            for j, pm in enumerate(PM[i:i + 8]): part_sheet(cv, j, pm)
            cv.save(pdf); idx.append((no, cv.title))
        # bolt list
        cv = Canvas('BOLT LIST + ASSEMBLY LIST', 'B-001')
        cv.text(15, 275, 'BOLT / ANCHOR LIST', h=3, bold=True)
        for i, b in enumerate(CN['summary']['bolt_list']):
            cv.text(15, 268 - i * 4, f'{"ANCHOR" if b["kind"] == "anchor" else "BOLT"} M{b["d"]} x {b["L"]}  {b["grade"]}', h=2); cv.text(95, 268 - i * 4, f'{b["n"]}', h=2)
        yy = 268 - (len(CN['summary']['bolt_list']) + 1) * 4
        for k_, v_ in CN['rod_accessories'].items(): cv.text(15, yy, k_, h=2); cv.text(95, yy, str(v_), h=2); yy -= 4
        cv.text(130, 275, 'ASSEMBLY LIST (mark, qty, section, unit kg)', h=3, bold=True)
        for i, a in enumerate(A):
            c_, r_ = i // 58, i % 58
            if c_ > 3: break
            cv.text(130 + c_ * 70, 268 - r_ * 4.0, f'{a["mark"]:6s} x{a["qty"]:<3d} {a["main_sec"][:16]}  {a["unit_kg"]:.0f}', h=1.6)
        cv.save(pdf); idx.append(('B-001', cv.title))
        d_ = pdf.infodict(); d_['Title'] = 'Active Space Hat Yai steel shop drawings'; d_['Subject'] = 'A3 shop drawings'
    json.dump(idx, open(os.path.join(OUTD, 'index.json'), 'w'), ensure_ascii=False)
    print('pdf', pdf_path, 'sheets', len(idx))
if __name__ == '__main__':
    main()
