# SketchUp-ready Collada (.dae): every member / plate is its own node (SketchUp imports each as a group named by mark),
# nodes grouped by system, one material (colour) per system, Z up, metres, outward face normals.
# Output: out/ActiveSpace_Steel_SketchUp.dae (steel incl. plates + bolts) and out/ActiveSpace_Steel_SketchUp_lite.dae (no bolts / cleats)
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import paths
import json, os, math, collections
import numpy as np
import collada
from collada import source, geometry, material, scene, asset
D = paths.OUT
L = json.load(open(os.path.join(D, 'layout.json'))); CN = json.load(open(os.path.join(D, 'connections.json'))); AS = json.load(open(os.path.join(D, 'assemblies.json')))
SEC = L['sections']
COL = dict(MAIN=(0.70, 0.16, 0.10), ROOF=(0.18, 0.44, 0.70), BRACE=(0.06, 0.55, 0.45), WALL=(0.48, 0.54, 0.56), FL2=(0.80, 0.37, 0.10), RIB=(0.83, 0.33, 0.0),
           BD=(0.50, 0.25, 0.65), CM=(0.68, 0.55, 0.05), BR=(0.75, 0.62, 0.10), STAIR=(0.15, 0.52, 0.27), MISC=(0.35, 0.40, 0.45), CY=(0.20, 0.55, 0.60),
           PLATE=(0.27, 0.30, 0.33), BOLT=(0.85, 0.70, 0.25))
SYSN = dict(MAIN='01 Main frames', ROOF='02 Roof purlins', BRACE='03 Bracing', WALL='04 Girts', FL2='05 Front L2', RIB='05 Front ribbon (eco)', BD='06 Bouldering deck +6.3',
            CM='07 Co-working mezz +4.2', BR='08 Bridge', STAIR='09 Stairs', MISC='10 Rails + glass frames', CY='10b Courtyard frame', PLATE='11 Connection plates', BOLT='12 Bolts + anchors')
def unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)
BOXF = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 2, 6, 4), (1, 5, 7, 3), (0, 4, 5, 1), (2, 3, 7, 6)]

class Mesh:
    def __init__(self): self.V = []; self.T = []
    def part(self, verts, faces):
        """convex part: triangulate, orient every triangle away from the part centroid (SketchUp front faces outward)"""
        b = len(self.V); P = np.array(verts); c = P.mean(0)
        self.V += [tuple(p) for p in verts]
        for f in faces:
            for k in range(1, len(f) - 1):
                tri = [f[0], f[k], f[k + 1]]; a, b_, d = P[tri[0]], P[tri[1]], P[tri[2]]
                n = np.cross(b_ - a, d - a)
                if n @ ((a + b_ + d) / 3 - c) < 0: tri = [tri[0], tri[2], tri[1]]
                self.T.append(tuple(b + i for i in tri))
    def box(self, o, u, w, f, L_, cw, cf, dw, df):
        vs = [o + u * t + w * (cw + a * dw / 2) + f * (cf + c_ * df / 2) for t in (0, L_) for a in (-1, 1) for c_ in (-1, 1)]
        self.part(vs, BOXF)
    def prism(self, o, u, w, f, L_, r, n=8):
        vs = []
        for k in range(n):
            a = 2 * math.pi * k / n
            for t in (0, L_): vs.append(o + u * t + w * r * math.cos(a) + f * r * math.sin(a))
        faces = [(2 * k, 2 * ((k + 1) % n), 2 * ((k + 1) % n) + 1, 2 * k + 1) for k in range(n)]
        faces += [tuple(2 * k for k in range(n)), tuple(2 * k + 1 for k in range(n))]
        self.part(vs, faces)

def rects(p):
    h, b = p['h'] / 1000, p.get('b', p['h']) / 1000; tw = (p.get('tw') or 0) / 1000; tf = (p.get('tf') or p.get('tw') or 0) / 1000
    if p['t'] == 'H': return [(h / 2 - tf / 2, 0, tf, b), (-h / 2 + tf / 2, 0, tf, b), (0, 0, h - 2 * tf, tw)]
    if p['t'] == 'C':
        c = p['c'] / 1000
        return [(0, -b / 2 + tw / 2, h, tw), (h / 2 - tw / 2, 0, tw, b), (-h / 2 + tw / 2, 0, tw, b), (h / 2 - c / 2, b / 2 - tw / 2, c, tw), (-h / 2 + c / 2, b / 2 - tw / 2, c, tw)]
    if p['t'] == 'SHS': return [(h / 2 - tw / 2, 0, tw, b), (-h / 2 + tw / 2, 0, tw, b), (0, b / 2 - tw / 2, h - 2 * tw, tw), (0, -b / 2 + tw / 2, h - 2 * tw, tw)]
    if p['t'] == 'PL': return [(0, 0, h, p['b'] / 1000)]
    return None
def member_mesh(m):
    M = Mesh(); p = SEC[m['sec']]; o = np.array(m['p0']); u = unit(np.subtract(m['p1'], m['p0'])); w = unit(m['web']); w = unit(w - u * (w @ u)); f = np.cross(u, w)
    rs = rects(p)
    if rs:
        for cw, cf, dw, df in rs: M.box(o, u, w, f, m['L'], cw, cf, dw, df)
    elif p['t'] == 'CHS' and not m['sec'].startswith('RB'):
        r = p['h'] / 2000; t = p['tw'] / 1000; M.prism(o, u, w, f, m['L'], r, 12)      # tube shown as solid outer shell
    else: M.prism(o, u, w, f, m['L'], p['h'] / 2000, 8)
    if m.get('hn'):
        hn = m['hn']; y = m['p0'][1]; t = hn['tw'] / 2
        A, B, C = (m['p0'][0], m['p0'][2]), (m['p1'][0], hn['top1']), (m['p0'][0], hn['top0'])
        vs = [np.array([q[0], y + s, q[1]]) for s in (-t, t) for q in (A, B, C)]
        M.part(vs, [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)])
    return M
def plate_mesh(pp):
    M = Mesh(); o = np.array(pp['o']); u = np.array(pp['u']); v = np.array(pp['v']); n = np.cross(u, v)
    M.box(o - u * pp['L'] / 2, u, v, n, pp['L'], 0, 0, pp['W'], pp['t']); return M
def bolt_mesh(b):
    M = Mesh(); a = unit(b['ax']); t = np.array([0, 0, 1.0]) if abs(a[2]) < 0.9 else np.array([1.0, 0, 0]); e1 = unit(np.cross(a, t)); e2 = np.cross(a, e1)
    M.prism(np.array(b['p']) - a * b['L'] / 2, a, e1, e2, b['L'], b['d'] / 2, 6); return M

def build(path, bolts=True, cleats=True, arch=False):
    dae = collada.Collada()
    dae.assetInfo.unitname = 'meter'; dae.assetInfo.unitmeter = 1.0; dae.assetInfo.upaxis = asset.UP_AXIS.Z_UP
    dae.assetInfo.contributors.append(asset.Contributor(author='structure/tools export_dae.py', authoring_tool='Active Space Hat Yai steel pipeline'))
    mats = {}
    for k, c in COL.items():
        eff = material.Effect(f'eff_{k}', [], 'lambert', diffuse=c + (1.0,), double_sided=False)
        mat = material.Material(f'mat_{k}', f'S-{k}', eff); dae.effects.append(eff); dae.materials.append(mat); mats[k] = mat
    groups = collections.defaultdict(list); gid = [0]
    def add(name, mesh, key, grp):
        if not mesh.T: return
        gid[0] += 1; i = gid[0]
        V = np.array(mesh.V, dtype=np.float32).ravel(); T = np.array(mesh.T, dtype=np.int32).ravel()
        src = source.FloatSource(f'v{i}', V, ('X', 'Y', 'Z'))
        g = geometry.Geometry(dae, f'g{i}', name, [src])
        il = source.InputList(); il.addInput(0, 'VERTEX', f'#v{i}')
        g.primitives.append(g.createTriangleSet(T, il, f'm_{key}')); dae.geometries.append(g)
        gn = scene.GeometryNode(g, [scene.MaterialNode(f'm_{key}', mats[key], inputs=[])])
        safe = ''.join(ch if ch.isalnum() or ch in '-_' else '_' for ch in name)[:60]
        groups[grp].append(scene.Node(f'n{i}_{safe}', children=[gn]))
    for m in L['members']:
        mk = AS['amark'].get(m['id'], '')
        add(f"{mk}_{m['id']}_{m['sec']}", member_mesh(m), m['sys'], m['sys'])
    for pp in CN['parts']:
        if not cleats and pp['conn'].startswith('CL'): continue
        add(f"{AS['pmark'].get(pp['id'], '')}_{pp['id']}", plate_mesh(pp), 'PLATE', 'PLATE')
    if bolts:                      # merge bolts per connection to keep the node count sane
        byc = collections.defaultdict(Mesh)
        for b in CN['bolts']:
            mm = bolt_mesh(b); M = byc[b['conn']]; off = len(M.V); M.V += mm.V; M.T += [tuple(off + i for i in t) for t in mm.T]
        for cid, M in byc.items(): add(f'bolts_{cid}', M, 'BOLT', 'BOLT')
    roots = []
    for k in SYSN:
        if groups.get(k): roots.append(scene.Node(f'grp_{k}', children=groups[k], transforms=[]))
        if groups.get(k): roots[-1].id = 'S' + SYSN[k].replace(' ', '_').replace('+', 'p').replace('.', '_')
    tops = [scene.Node('ActiveSpace_Steel', children=roots)]
    if arch: tops.append(arch_nodes(dae))
    sc = scene.Scene('scene', tops); dae.scenes.append(sc); dae.scene = sc
    dae.write(path)
    # SketchUp names groups from the node 'name' attribute: copy each node id (mark_member_section) into name
    import re
    txt = open(path).read()
    txt = re.sub(r'<node id="([^"]+)"(?! name=)', lambda mm: f'<node id="{mm.group(1)}" name="{re.sub(r"^n[0-9]+_", "", mm.group(1))}"', txt)
    open(path, 'w').write(txt)
    return gid[0]
# ---------------------------------------------------------------- architecture mz19 (all layers, real materials, instanced items as components)
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'design', 'tools')); import geo
ALAY = [('roof', 'A01 Roof + skylights'), ('wall', 'A02 Walls, facade, glass'), ('climb', 'A03 Climbing walls + holds'),
        ('interior', 'A04 Interior, rooms, floors, furniture, stairs, rails'), ('ceiling', 'A05 Ceilings'), ('duct', 'A06 Ducts (AC)'),
        ('services', 'A07 Services + lighting'), ('outside', 'A08 Outside, trees, street'), ('site', 'A09 Site'),
        ('structure', 'A10 OLD placeholder steel from mz19 (hide when using the new steel)')]
def arch_nodes(dae):
    MT, CH = geo.load(paths.MODEL)
    amats = {}
    def amat(key):
        if key in amats: return amats[key]
        rgb = [float(x) for x in key.split('#')[1].split('|')[0].strip('()').split(',')]
        parts = key.split('|'); glass = parts[3] == '1'; emit = parts[4] == '1'
        nm = ((MT.get(key) or {}).get('names') or ['mat'])[0]
        i = len(amats) + 1; safe = ''.join(ch if ch.isalnum() else '_' for ch in nm)[:30]
        eff = material.Effect(f'aeff{i}', [], 'lambert', diffuse=tuple(rgb) + (1.0,), emission=(tuple(rgb) + (1.0,)) if emit else None,
                              transparency=0.35 if glass else None, transparent=(1.0, 1.0, 1.0, 1.0) if glass else None, opaque_mode='A_ONE' if glass else None,
                              double_sided=True)
        mat = material.Material(f'amat{i}', f'{key.split("#")[0]}_{safe}_{i}', eff); dae.effects.append(eff); dae.materials.append(mat)
        amats[key] = mat; return mat
    groups = collections.defaultdict(list); k = 0
    for ch in CH:
        if len(ch['f']) == 0: continue
        lay = ch['k'].split('#')[0]; k += 1; mat = amat(ch['k'])
        V = ch['v'].astype(np.float32).ravel(); T = ch['f'].astype(np.int32).ravel()
        src = source.FloatSource(f'av{k}', V, ('X', 'Y', 'Z'))
        g = geometry.Geometry(dae, f'ag{k}', f'{lay}_{k}', [src])
        il = source.InputList(); il.addInput(0, 'VERTEX', f'#av{k}')
        g.primitives.append(g.createTriangleSet(T, il, f'am{k}')); dae.geometries.append(g)
        gn = scene.GeometryNode(g, [scene.MaterialNode(f'am{k}', mat, inputs=[])])
        nm = ''.join(c if c.isalnum() else '_' for c in (((MT.get(ch['k']) or {}).get('names') or ['part'])[0]))[:40]
        if ch['inst'] is None:
            groups[lay].append(scene.Node(f'a{k}_{nm}', children=[gn]))
        else:                                   # same geometry placed at every instance offset (SketchUp: one definition, many copies)
            kids = [scene.Node(f'a{k}_{nm}_{j}', children=[gn], transforms=[scene.TranslateTransform(float(t[0]), float(t[1]), float(t[2]))])
                    for j, t in enumerate(ch['inst'])]
            groups[lay].append(scene.Node(f'a{k}_{nm}_set', children=kids))
    roots = [scene.Node('A' + label.replace(' ', '_').replace(',', '').replace('+', 'p').replace('(', '').replace(')', '')[1:], children=groups[lay])
             for lay, label in ALAY if groups.get(lay)]
    return scene.Node('ActiveSpace_Architecture_mz19', children=roots)

n1 = build(os.path.join(D, 'ActiveSpace_Steel_SketchUp.dae'))
n2 = build(os.path.join(D, 'ActiveSpace_Steel_SketchUp_lite.dae'), bolts=False, cleats=False)
n3 = build(os.path.join(D, 'ActiveSpace_Full_SketchUp.dae'), bolts=False, cleats=True, arch=True)
for f in ('ActiveSpace_Steel_SketchUp.dae', 'ActiveSpace_Steel_SketchUp_lite.dae', 'ActiveSpace_Full_SketchUp.dae'):
    print(f, round(os.path.getsize(os.path.join(D, f)) / 1e6, 1), 'MB')
print('nodes', n1, n2)
