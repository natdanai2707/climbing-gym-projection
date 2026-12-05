# IFC4 export: members (IfcColumn / IfcBeam / IfcMember / IfcPlate) as profile extrusions, connection plates (IfcPlate),
# bolts and anchors (IfcMechanicalFastener), shop assemblies (IfcElementAssembly), storeys, material, property set AS_Steel.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import paths
import json, os, math, collections, uuid
import numpy as np
import ifcopenshell, ifcopenshell.api as api, ifcopenshell.guid
D = paths.OUT
L = json.load(open(os.path.join(D, 'layout.json'))); CN = json.load(open(os.path.join(D, 'connections.json'))); AS = json.load(open(os.path.join(D, 'assemblies.json')))
CALC = json.load(open(os.path.join(D, 'calc.json')))['calc']
SEC = L['sections']; MEM = L['members']; PARTS = {p['id']: p for p in CN['parts']}

f = api.run('project.create_file', version='IFC4')
proj = api.run('root.create_entity', f, ifc_class='IfcProject', name='Active Space Hat Yai · steel structure')
api.run('unit.assign_unit', f, length={'is_metric': True, 'raw': 'MILLIMETERS'})
ctx = api.run('context.add_context', f, context_type='Model')
body = api.run('context.add_context', f, context_type='Model', context_identifier='Body', target_view='MODEL_VIEW', parent=ctx)
site = api.run('root.create_entity', f, ifc_class='IfcSite', name='Hat Yai')
bldg = api.run('root.create_entity', f, ifc_class='IfcBuilding', name='Active Space')
api.run('aggregate.assign_object', f, relating_object=proj, products=[site]); api.run('aggregate.assign_object', f, relating_object=site, products=[bldg])
LEVELS = [('Foundation TOP -0.20', -0.2), ('Ground FFL +1.00', 1.0), ('Front L2 +3.40', 3.4), ('Mezz +4.20', 4.2), ('Bouldering +6.30', 6.3), ('Roof low +7.00', 7.0), ('Roof high +15.00', 15.0)]
ST = []
for nm, z in LEVELS:
    s = api.run('root.create_entity', f, ifc_class='IfcBuildingStorey', name=nm); s.Elevation = z * 1000
    api.run('geometry.edit_object_placement', f, product=s, matrix=np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, z * 1000], [0, 0, 0, 1.0]]))
    ST.append((z, s))
api.run('aggregate.assign_object', f, relating_object=bldg, products=[s for _, s in ST])
def storey(z): return max([s for s in ST if s[0] <= z + 0.05], key=lambda s: s[0], default=ST[0])[1]
MAT = {}
def material(grade):
    if grade not in MAT: MAT[grade] = api.run('material.add_material', f, name=grade, category='steel')
    return MAT[grade]

PROF = {}
def profile(name):
    if name in PROF: return PROF[name]
    p = SEC[name]; t = p['t']
    if t == 'H': pr = f.create_entity('IfcIShapeProfileDef', ProfileType='AREA', ProfileName=name, OverallWidth=p['b'], OverallDepth=p['h'], WebThickness=p['tw'], FlangeThickness=p['tf'])
    elif t == 'C': pr = f.create_entity('IfcCShapeProfileDef', ProfileType='AREA', ProfileName=name, Depth=p['h'], Width=p['b'], WallThickness=p['tw'], Girth=p['c'])
    elif t == 'SHS': pr = f.create_entity('IfcRectangleHollowProfileDef', ProfileType='AREA', ProfileName=name, XDim=p['b'], YDim=p['h'], WallThickness=p['tw'])
    elif t == 'CHS':
        pr = (f.create_entity('IfcCircleProfileDef', ProfileType='AREA', ProfileName=name, Radius=p['h'] / 2) if name.startswith('RB')
              else f.create_entity('IfcCircleHollowProfileDef', ProfileType='AREA', ProfileName=name, Radius=p['h'] / 2, WallThickness=p['tw']))
    elif t == 'PL': pr = f.create_entity('IfcRectangleProfileDef', ProfileType='AREA', ProfileName=name, XDim=p['b'], YDim=p['h'])
    PROF[name] = pr; return pr

def unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)
def place(el, origin, X, Z):
    X, Z = unit(X), unit(Z); Y = np.cross(Z, X)
    M = np.eye(4); M[:3, 0] = X; M[:3, 1] = Y; M[:3, 2] = Z; M[:3, 3] = np.asarray(origin) * 1000
    api.run('geometry.edit_object_placement', f, product=el, matrix=M, is_si=False)
def pset(el, props):
    ps = api.run('pset.add_pset', f, product=el, name='AS_Steel'); api.run('pset.edit_pset', f, pset=ps, properties=props)

CLS = {'C': 'IfcColumn', 'WP': 'IfcColumn', 'SC': 'IfcColumn', 'R': 'IfcBeam', 'B': 'IfcBeam', 'J': 'IfcBeam', 'P': 'IfcBeam', 'G': 'IfcBeam',
       'ES': 'IfcBeam', 'SB': 'IfcBeam', 'SS': 'IfcBeam', 'TR': 'IfcBeam', 'RB': 'IfcMember', 'VB': 'IfcMember', 'ST': 'IfcMember', 'SR': 'IfcMember',
       'HR': 'IfcMember', 'HP': 'IfcMember', 'GF': 'IfcMember', 'FP': 'IfcPlate', 'HN': 'IfcPlate'}
EL = {}
by_storey = collections.defaultdict(list)
for m in MEM:
    cls = CLS.get(m['pre'], 'IfcMember')
    el = api.run('root.create_entity', f, ifc_class=cls, name=f"{AS['amark'].get(m['id'], '')}/{m['id']}")
    el.ObjectType = m['role'][:60]
    u = unit(np.subtract(m['p1'], m['p0'])); w = unit(m['web']); w = unit(w - u * (w @ u))
    rep = api.run('geometry.add_profile_representation', f, context=body, profile=profile(m['sec']), depth=m['L'])
    api.run('geometry.assign_representation', f, product=el, representation=rep)
    place(el, m['p0'], np.cross(w, u), u)             # profile Y = web / depth direction
    if m.get('hn'):                                    # haunch web triangle as a second plate
        hn = m['hn']; web = api.run('root.create_entity', f, ifc_class='IfcPlate', name=f"{m['id']}-web")
        dx = (m['p1'][0] - m['p0'][0]) * 1000; h0 = (hn['top0'] - m['p0'][2]) * 1000
        pts = f.create_entity('IfcPolyline', [f.create_entity('IfcCartesianPoint', c) for c in ((0.0, 0.0), (dx, 0.0 + (m['p1'][2] - m['p0'][2]) * 1000), (0.0, h0), (0.0, 0.0))])
        pr = f.create_entity('IfcArbitraryClosedProfileDef', ProfileType='AREA', OuterCurve=pts)
        r2 = api.run('geometry.add_profile_representation', f, context=body, profile=pr, depth=hn['tw'], cardinal_point=None)
        api.run('geometry.assign_representation', f, product=web, representation=r2)
        place(web, [m['p0'][0], m['p0'][1] - hn['tw'] / 2, m['p0'][2]], [1, 0, 0], [0, 1, 0])
        by_storey[storey(m['p0'][2])].append(web); EL[m['id'] + '-web'] = web
    api.run('material.assign_material', f, products=[el], material=material(m['grade']))
    pset(el, dict(Mark=m['id'], AssemblyMark=AS['amark'].get(m['id'], ''), Profile=m['sec'], Grade=m['grade'], Length_mm=round(m['L'] * 1000, 1),
                  Weight_kg=m['kg'], System=m['sys'], Group=m.get('grp', ''), ErectionPhase=m['ph'], UR=float(CALC.get(m.get('grp', ''), {}).get('ur', 0) or 0)))
    by_storey[storey(min(m['p0'][2], m['p1'][2]))].append(el); EL[m['id']] = el
# connection plates
for p in CN['parts']:
    el = api.run('root.create_entity', f, ifc_class='IfcPlate', name=f"{AS['pmark'].get(p['id'], '')}/{p['id']}")
    pr = f.create_entity('IfcRectangleProfileDef', ProfileType='AREA', XDim=p['L'] * 1000, YDim=p['W'] * 1000)
    rep = api.run('geometry.add_profile_representation', f, context=body, profile=pr, depth=p['t'])
    api.run('geometry.assign_representation', f, product=el, representation=rep)
    u = np.array(p['u']); v = np.array(p['v']); n = np.cross(u, v)
    place(el, np.array(p['o']) - n * p['t'] / 2, u, n)
    api.run('material.assign_material', f, products=[el], material=material(p['grade']))
    pset(el, dict(PartMark=AS['pmark'].get(p['id'], ''), Connection=p['conn'], Thickness_mm=round(p['t'] * 1000), Weight_kg=p['kg']))
    by_storey[storey(p['o'][2])].append(el); EL[p['id']] = el
# bolts
for i, b in enumerate(CN['bolts']):
    el = api.run('root.create_entity', f, ifc_class='IfcMechanicalFastener', name=f"{'AB' if b['kind'] == 'anchor' else 'BOLT'} M{b['d']*1000:.0f}x{b['L']*1000:.0f} {b['grade']}")
    el.PredefinedType = 'ANCHORBOLT' if b['kind'] == 'anchor' else 'BOLT'; el.NominalDiameter = b['d'] * 1000; el.NominalLength = b['L'] * 1000
    pr = f.create_entity('IfcCircleProfileDef', ProfileType='AREA', Radius=b['d'] * 500)
    rep = api.run('geometry.add_profile_representation', f, context=body, profile=pr, depth=b['L'])
    api.run('geometry.assign_representation', f, product=el, representation=rep)
    a = unit(b['ax']); t = np.array([0, 0, 1.0]) if abs(a[2]) < 0.9 else np.array([1.0, 0, 0])
    place(el, np.array(b['p']) - a * b['L'] / 2, np.cross(t, a), a)
    by_storey[storey(b['p'][2])].append(el)
# shop assemblies (children are aggregated, the assembly is contained in the storey of its main member)
children = set(); ASM_ST = collections.defaultdict(list)
for a in AS['assemblies']:
    for k, mid in enumerate(a['members']):
        asm = api.run('root.create_entity', f, ifc_class='IfcElementAssembly', name=f"{a['mark']} ({k+1}/{a['qty']})")
        asm.AssemblyPlace = 'FACTORY'; asm.PredefinedType = 'USERDEFINED'; asm.ObjectType = 'shop assembly'
        kids = [EL[mid]] + [EL[s] for s in a['sub'] if s in EL] + [EL[s + '-web'] for s in a['sub'] if s + '-web' in EL]
        hp = [pid for pid, h in AS['host'].items() if h == mid or h in a['sub']]
        kids += [EL[p] for p in hp if p in EL]
        pset(asm, dict(AssemblyMark=a['mark'], UnitWeight_kg=a['unit_kg'], MainProfile=a['main_sec']))
        api.run('aggregate.assign_object', f, relating_object=asm, products=kids)
        children.update(k_.id() for k_ in kids)
        mm = next(x for x in MEM if x['id'] == mid); ASM_ST[storey(min(mm['p0'][2], mm['p1'][2]))].append(asm)
for s_, els in by_storey.items():
    rest = [e for e in els if e.id() not in children] + ASM_ST.pop(s_, [])
    if rest: api.run('spatial.assign_container', f, relating_structure=s_, products=rest)
for s_, els in ASM_ST.items(): api.run('spatial.assign_container', f, relating_structure=s_, products=els)
out = os.path.join(D, 'ActiveSpace_Steel.ifc'); f.write(out)
print('ifc', out, 'products', len(f.by_type('IfcProduct')), 'beams', len(f.by_type('IfcBeam')), 'columns', len(f.by_type('IfcColumn')),
      'plates', len(f.by_type('IfcPlate')), 'fasteners', len(f.by_type('IfcMechanicalFastener')), 'assemblies', len(f.by_type('IfcElementAssembly')))
