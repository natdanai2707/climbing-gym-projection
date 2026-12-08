"""Load project.yaml + read-only sources (structure/out_eco, fdn.py) into one dict P. No numbers are retyped here."""
import sys; sys.dont_write_bytecode = True
import os, json, csv, yaml, math
HERE = os.path.dirname(os.path.abspath(__file__))
CD = os.path.normpath(os.path.join(HERE, '..'))
VW = os.path.normpath(os.path.join(CD, '..'))
SOUT = os.path.join(VW, 'structure', 'out_eco')
sys.path.insert(0, os.path.join(VW, 'structure', 'tools'))
import fdn

_P = None

def load():
    global _P
    if _P is not None: return _P
    P = yaml.safe_load(open(os.path.join(CD, 'data', 'project.yaml')))
    L = json.load(open(os.path.join(SOUT, 'layout.json')))
    P['layout'] = L
    P['sections'] = L['sections']
    P['members'] = L['members']
    P['ur'] = json.load(open(os.path.join(SOUT, 'ur.json')))
    P['calc_s'] = json.load(open(os.path.join(SOUT, 'calc.json')))
    P['conn'] = json.load(open(os.path.join(SOUT, 'connections.json')))
    P['members_ur'] = list(csv.DictReader(open(os.path.join(SOUT, 'members_ur.csv'))))
    P['reactions'] = list(csv.DictReader(open(os.path.join(SOUT, 'reactions.csv'))))
    P['fdn_q'] = fdn.quantities(SOUT)
    P['fdn_caps'] = dict(fdn.CAPS); P['fdn_caps'][2] = (1.40, 0.6, 0.6, 0.45); P['fdn_pad'] = fdn.PAD; P['fdn_ped'] = fdn.PED   # F3 1.30 -> 1.40: pile spacing 0.70 = 3.2D (R5-S11)
    P['gy'] = {k: float(v) for k, v in P['grid']['y'].items()}
    P['gx'] = {k: float(v) for k, v in P['grid']['x'].items()}
    _annex(P)
    _cm_c4(P)
    P['footings'] = footings(P)
    _P = P
    return P

def _annex(P):
    """F2: women's WC annex in R11. West row 7 stalls, rear row 6 stalls (column B/6 sits in the rear row: encased pier between
    stalls 2 and 3). Pitch 0.915 with 12 mm compact HPL partitions = 0.903 clear; 1.50 deep, corridor 1.15 (room clear 4.15)."""
    r = [r for r in P['rooms'] if r['id'] == 'R11'][0]
    xs = [p[0] for p in r['poly']]; ys = [p[1] for p in r['poly']]
    x0, x1, y0 = min(xs), max(xs), min(ys)
    pitch = 0.915; col = P['gy']['6']; pier = (round(col - 0.22, 3), round(col + 0.22, 3))   # column flange 0.20 + encasement 0.05 + gap
    wc = []
    for i in range(7):
        wc.append([round(x0 + 0.45, 3), round(y0 + pitch / 2 + i * pitch, 3)])          # west row, bowl faces +x
    rear = [y0 + pitch / 2 + i * pitch for i in range(2)] + [pier[1] + pitch / 2 + i * pitch for i in range(4)]
    wc += [[round(x1 - 0.45, 3), round(yc, 3)] for yc in rear]                             # rear row, bowl faces -x
    P['sanitary_fixtures']['WC']['women_annex'] = wc
    P['annex_rows'] = dict(x0=x0, x1=x1, y0=y0, pitch=pitch, depth=1.50, n=7, n_rear=6, pier=list(pier))

def _cm_c4(P):
    """F4: two extension columns CM_C4 (SHS100x100x6) at y 101.95 get the same base as the mezz columns in walls (BPP-030 type) on a 1-pile cap."""
    C = P['conn']['connections']
    if any(c['id'].startswith('BPP-C4') for c in C): return
    src = [c for c in C if c['id'] == 'BPP-030'][0]
    for k, x in (('A', 10.66), ('B', 16.30)):
        c = json.loads(json.dumps(src)); c['id'] = f'BPP-C4{k}'; c['at'] = [x, 101.95, 1.0]; c['members'] = []
        c['note'] = f'base mezz column in wall ext F4 x{x} (CM_C4 SHS100x100x6)'; C.append(c)

def grid_xy(label_y, side):
    P = load(); return (P['gx'][side], P['gy'][label_y])

def footings(P):
    """Footing list with positions. Main frames from fdn.main_frames (pile count), secondary from connections BPP/BPF."""
    q = P['fdn_q']; gy = P['gy']; gx = P['gx']
    inv = {round(v, 2): k for k, v in gy.items()}
    out = []
    bases = {}
    for c in P['conn']['connections']:
        if c['type'] in ('BPP', 'BPF'): bases[c['id']] = c
    def base_at(x, y):
        best = None
        for c in bases.values():
            d = math.hypot(c['at'][0] - x, c['at'][1] - y)
            if d < 0.6 and (best is None or d < best[0]): best = (d, c)
        return best[1] if best else None
    for f in q['main']:
        y = float(f['grid']); x = gx[f['side']]
        b = base_at(x, y)
        out.append(dict(kind='main', grid=f"{inv[round(y, 2)]}/{f['side']}", x=b['at'][0] if b else x, y=y, piles=f['piles'],
                        cap=P['fdn_caps'][f['piles']][:3], base=b['id'] if b else None, plate=(b or {}).get('spec', {}).get('plate'),
                        anchors=(b or {}).get('spec', {}).get('anchors'), grp=f['grp']))
    for c in bases.values():
        n = c['note']
        if n.startswith('fixed base') or n.startswith('pinned base'): continue
        if c['id'] == 'BPP-039': k, piles = 'piled2', 2          # C039 also carries CM_N4 + CM_J4 of the F4 extension: 2 piles (S_calc C039+)
        elif 'mezz column in wall' in n: k, piles = 'pile1', 1
        elif 'deck column' in n: k, piles = 'piled2', 2
        else: k, piles = 'pad', 0
        cap = P['fdn_caps'][piles][:3] if piles else P['fdn_pad']
        out.append(dict(kind=k, grid=None, x=c['at'][0], y=c['at'][1], piles=piles, cap=cap, base=c['id'], plate=c['spec'].get('plate'),
                        anchors=c['spec'].get('anchors'), note=n, z=c['at'][2]))
    # marks: F1.. by (piles, cap) type
    types = {}
    for f in out:
        key = (f['piles'], tuple(f['cap']))
        types.setdefault(key, []).append(f)
    order = sorted(types, key=lambda k: (-k[0], -k[1][0]))
    P['footing_types'] = []
    for i, k in enumerate(order):
        mark = f'F{i + 1}'
        P['footing_types'].append(dict(mark=mark, piles=k[0], cap=list(k[1]), n=len(types[k])))
        for f in types[k]: f['mark'] = mark
    return out

def room(P, rid): return [r for r in P['rooms'] if r['id'] == rid][0]

def poly_area(poly):
    a = 0
    for i in range(len(poly)):
        x0, y0 = poly[i]; x1, y1 = poly[(i + 1) % len(poly)]; a += x0 * y1 - x1 * y0
    return abs(a) / 2

def centroid(poly):
    from shapely.geometry import Polygon
    pg = Polygon(poly); p = pg.representative_point() if not pg.contains(pg.centroid) else pg.centroid
    return (p.x, p.y)

if __name__ == '__main__':
    P = load()
    print(len(P['members']), 'members;', len(P['footings']), 'footings;', P['footing_types'])
    for r in P['rooms']: print(r['id'], r['name'], round(poly_area(r['poly']), 1))
