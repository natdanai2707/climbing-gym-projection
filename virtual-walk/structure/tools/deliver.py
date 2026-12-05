# Phase 5 summary: deliverable list, final clash tally, PNG previews of key sheets -> out/deliverables.json, out/p5/*.png
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import paths
import json, os, subprocess, collections
D = paths.OUT; P5 = os.path.join(D, 'p5'); os.makedirs(P5, exist_ok=True)
def size(p):
    if os.path.isdir(p): b = sum(os.path.getsize(os.path.join(p, f)) for f in os.listdir(p)); n = len(os.listdir(p)); return f'{n} files · {b/1e6:.1f} MB'
    return f'{os.path.getsize(p)/1e6:.2f} MB'
idx = json.load(open(os.path.join(D, 'dwg', 'index.json')))
AS = json.load(open(os.path.join(D, 'assemblies.json'))); CN = json.load(open(os.path.join(D, 'connections.json')))
FILES = [('ActiveSpace_Steel_ShopDrawings_A3.pdf', f'{len(idx)} A3 sheets: S-000 notes, S-101 anchor bolt plan, S-102..104 framing plans, S-105 base plate details, S-201..208 grid elevations, S-211/212 line elevations, A-xxx assembly drawings ({sum(1 for i in idx if i[0].startswith("A-"))}), P-xxx single parts ({sum(1 for i in idx if i[0].startswith("P-"))}), B-001 bolt + assembly list'),
         ('dwg/', 'DXF of every GA sheet (S-101..S-212), layers GRID / STEEL / BRACE / SECONDARY / PLATE / BOLT / TEXT / DIM'),
         ('ActiveSpace_Steel_3D.dxf', '3D DXF (mm): member solids, plates, bolts as MESH, centrelines, layers by system'),
         ('ActiveSpace_Steel.ifc', 'IFC4: IfcColumn / IfcBeam / IfcMember with real profiles, IfcPlate, IfcMechanicalFastener, IfcElementAssembly per piece, storeys, Pset AS_Steel (mark, grade, weight, UR)'),
         ('nc/', 'DSTV NC1 per assembly profile and per plate part (holes, contour) for CNC drilling / cutting'),
         ('ActiveSpace_Steel_BOM.xlsx', 'BOM: summary, by section, assemblies, members, plates, bolts, welds, connections'),
         ('clash_final.csv', 'final clash with coordinates (x, y, z) for every hit'),
         ('assemblies.json', 'assembly / part marks, shop-weld hosts, holes'),
         ('connections.json', 'connection design (forces, checks, UR) + plate / bolt geometry')]
files = [dict(name=n, what=w, size=size(os.path.join(D, n))) for n, w in FILES if os.path.exists(os.path.join(D, n))]
# final clash tally
rows = json.load(open(os.path.join(D, 'clash_final.json')))
cat = collections.Counter()
for r in rows:
    if r['group'] == 'arch': cat[('architecture', r['kind'])] += 1
    else: cat[('steel vs steel', r['kind'])] += 1
STATUS = {('architecture', 'member'): 'coordination items for the architect (list in clash_final.csv): furniture at columns, glass heads at L2 beams, downlights, wall tops; see P3 table',
          ('architecture', 'plate'): 'check list', ('architecture', 'bolt'): 'check list',
          ('steel vs steel', 'member-member'): 'check list', ('steel vs steel', 'plate-member'): 'check list'}
STATUS.update({('architecture', 'plate'): 'L2 splice plate at the grid 8 glass corner: glass head stops under the steel (interface)',
               ('architecture', 'bolt'): 'cap / fin plate bolts at the glass line and mezz edge fascia: interface, no change to steel'})
for k in (('steel vs steel', 'member-member'), ('steel vs steel', 'plate-member')): cat.setdefault(k, 0)
STATUS[('steel vs steel', 'member-member')] = 'resolved (rods offset, CHS X on crossing plates, outer edge beams stop at column webs)' if cat[('steel vs steel', 'member-member')] == 0 else 'open, see csv'
STATUS[('steel vs steel', 'plate-member')] = 'resolved (end plates on the beam side, caps under beams, girts trimmed, strut plates below flanges)' if cat[('steel vs steel', 'plate-member')] == 0 else 'open, see csv'
clash = [[k[0], k[1], v, STATUS.get(k, '')] for k, v in sorted(cat.items())]
# previews
PAGES = [('S-101', 'anchor bolt plan'), ('S-105', 'base plate + anchor details'), ('S-102', 'roof framing plan'), ('S-103', 'framing +3.40..+4.20'),
         ('S-202', 'elevation grid 2'), ('S-211', 'elevation line A')]
first_A = [i[0] for i in idx if i[0].startswith('A-')][:1]; first_P = [i[0] for i in idx if i[0].startswith('P-')][:1]
col_sheet = [i[0] for i in idx if i[0].startswith('A-') and ' C' in ' ' + i[1].split('ASSEMBLY ')[-1].replace(',', ' ')][:1]
for no, t in ([(c, 'assembly drawing (column)') for c in col_sheet] + [(a, 'assembly drawing') for a in first_A] + [(p, 'single part drawing') for p in first_P]):
    PAGES.append((no, t))
pages = []
pdf = os.path.join(D, 'ActiveSpace_Steel_ShopDrawings_A3.pdf')
for no, t in PAGES:
    k = [i for i, x in enumerate(idx) if x[0] == no]
    if not k: continue
    pg = k[0] + 1; out = os.path.join(P5, f'P5-{no}')
    subprocess.run(['pdftoppm', '-f', str(pg), '-l', str(pg), '-r', '90', '-png', '-singlefile', pdf, out], check=True)
    pages.append((f'P5-{no}.png', f'{no} · {t}'))
summ = (f"{len(idx)} sheets A3 · {len(AS['assemblies'])} assembly marks / {sum(a['qty'] for a in AS['assemblies'])} pieces · "
        f"{len(AS['parts'])} plate part marks / {len(CN['parts'])} plates · {CN['summary']['n_bolts']} bolts + anchors · "
        f"steel {round(sum(a['total_kg'] for a in AS['assemblies']) / 1000, 1)} t incl. plates")
json.dump(dict(files=files, clash=clash, pages=pages, summary=summ), open(os.path.join(D, 'deliverables.json'), 'w'), ensure_ascii=False)
print(summ); print(clash)
