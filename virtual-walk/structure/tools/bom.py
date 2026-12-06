# BOM / weight take-off -> out/ActiveSpace_Steel_BOM.xlsx
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import paths
import json, os, collections
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
D = paths.OUT
L = json.load(open(os.path.join(D, 'layout.json'))); CN = json.load(open(os.path.join(D, 'connections.json'))); AS = json.load(open(os.path.join(D, 'assemblies.json')))
CALC = json.load(open(os.path.join(D, 'calc.json')))['calc']
SEC = L['sections']; MEM = L['members']; PARTS = {p['id']: p for p in CN['parts']}
SYSN = dict(MAIN='Main frames', ROOF='Roof (purlins, sag rods, eave struts)', BRACE='Bracing', WALL='Girts', FL2='Front L2 mezzanine', RIB='Front ribbon frame (eco, gypsum box)',
            BD='L2 bouldering deck +6.3', CM='Co-working mezzanine +4.2', BR='Bridge +4.2', STAIR='Stairs', MISC='Rails, glass frames', CY='Courtyard frame +4.2 .. +8.4')
wb = Workbook(); H = Font(bold=True, color='FFFFFF'); HF = PatternFill('solid', fgColor='3D5A6C'); B = Font(bold=True)
def sheet(ws, header, rows, widths=None, numfmt=None):
    ws.append(header)
    for c in ws[1]: c.font = H; c.fill = HF; c.alignment = Alignment(horizontal='center')
    for r in rows: ws.append(r)
    for i, w in enumerate(widths or [14] * len(header)): ws.column_dimensions[get_column_letter(i + 1)].width = w
    ws.freeze_panes = 'A2'
    if numfmt:
        for col, f in numfmt.items():
            for row in ws.iter_rows(min_row=2, min_col=col, max_col=col):
                for c in row: c.number_format = f
# --- summary
ws = wb.active; ws.title = 'Summary'
by_sys = collections.defaultdict(float)
for m in MEM: by_sys[m['sys']] += m['kg']
plates = sum(p['kg'] for p in CN['parts'])
rows = [[SYSN[k], round(v / 1000, 3)] for k, v in by_sys.items()]
rows += [['Connection plates (all)', round(plates / 1000, 3)], ['TOTAL steel (excl. bolts, welds ~1.5 %)', round((sum(by_sys.values()) + plates) / 1000, 3)]]
sheet(ws, ['System', 'Weight (t)'], rows, [46, 14], {2: '0.000'})
ws[f'A{len(rows) + 1}'].font = B; ws[f'B{len(rows) + 1}'].font = B
ws.append([]); ws.append(['Project', 'Active Space Hat Yai · steel structure']); ws.append(['Basis', 'AISC 360-16 LRFD · ' + ('eco plan (model/eco, lean set V12)' if paths.ECO else 'model mz19') + ' · structure/tools pipeline'])
ws.append(['Bolts (pcs)', CN['summary']['n_bolts']]); ws.append(['Assemblies (marks / pieces)', f"{len(AS['assemblies'])} / {sum(a['qty'] for a in AS['assemblies'])}"])
# --- by section
sec = collections.defaultdict(lambda: [0, 0.0, 0.0])
for m in MEM:
    t = sec[m['sec']]; t[0] += 1; t[1] += m['L']; t[2] += m['kg']
for p in CN['parts']:
    k = f"PL{p['t']*1000:.0f}"; t = sec[k]; t[0] += 1; t[1] += p['L'] * p['W']; t[2] += p['kg']
rows = [[k, v[0], round(v[1], 2), round(SEC[k]['kgm'], 2) if k in SEC else '', round(v[2], 1), 'm' if k in SEC else 'm²'] for k, v in sorted(sec.items(), key=lambda kv: -kv[1][2])]
sheet(wb.create_sheet('By section'), ['Section', 'Pieces', 'Total length / area', 'kg/m', 'Weight (kg)', 'Unit'], rows, [22, 10, 18, 10, 14, 8], {3: '0.00', 5: '#,##0.0'})
# --- assemblies
rows = []
for a in AS['assemblies']:
    ur = CALC.get(a['grp'], {}).get('ur', '')
    rows.append([a['mark'], a['qty'], a['main_sec'], round(a['length'] * 1000), a['grade'], a['role'], a['sys'], a['ph'], len(a['parts']), a['unit_kg'], a['total_kg'], ur, ' '.join(a['members'][:12])])
sheet(wb.create_sheet('Assemblies'), ['Mark', 'Qty', 'Main section', 'Length (mm)', 'Grade', 'Description', 'System', 'Erection phase', 'Welded parts', 'Unit kg', 'Total kg', 'UR', 'Member ids'],
      rows, [8, 6, 20, 12, 8, 48, 8, 8, 10, 10, 10, 6, 60], {10: '0.0', 11: '#,##0.0'})
# --- members (every piece)
rows = [[m['id'], AS['amark'].get(m['id'], ''), m['sec'], m['grade'], round(m['L'] * 1000), m['kg'], m['sys'], m['grp'], m['role'],
         *[round(v, 3) for v in m['p0']], *[round(v, 3) for v in m['p1']]] for m in MEM]
sheet(wb.create_sheet('Members'), ['Id', 'Assembly', 'Section', 'Grade', 'Length (mm)', 'kg', 'System', 'Group', 'Role', 'x0', 'y0', 'z0', 'x1', 'y1', 'z1'], rows,
      [8, 9, 20, 8, 11, 9, 8, 14, 46, 8, 8, 8, 8, 8, 8])
# --- plates (part marks)
rows = [[pm['mark'], pm['qty'], pm['t'], pm['W'], pm['L'], pm['grade'], len(pm['holes']), pm['kg'], round(pm['kg'] * pm['qty'], 1), pm['name'], pm['conn_type']] for pm in AS['parts']]
sheet(wb.create_sheet('Plates'), ['Part', 'Qty', 't (mm)', 'W (mm)', 'L (mm)', 'Grade', 'Holes', 'Unit kg', 'Total kg', 'Name', 'Connection type'], rows, [7, 6, 7, 8, 8, 8, 7, 9, 10, 24, 10])
# --- bolts
rows = [[('Anchor' if b['kind'] == 'anchor' else 'Bolt'), f"M{b['d']}", b['L'], b['grade'], b['n']] for b in CN['summary']['bolt_list']]
rows += [[k, '', '', '', v] for k, v in CN['rod_accessories'].items()]
sheet(wb.create_sheet('Bolts'), ['Type', 'Size', 'Length (mm)', 'Grade', 'Qty'], rows, [30, 8, 12, 16, 8])
# --- welds
rows = [[w['type'], w['size'] or '', round(w['L'], 1)] for w in CN['summary']['welds']]
sheet(wb.create_sheet('Welds'), ['Type', 'Size (mm)', 'Length (m)'], rows, [10, 10, 12])
# --- connections
rows = [[c['id'], c['type'], c['note'], c['ur'], '; '.join(f'{k}: {v}' for k, v in c.get('spec', {}).items()), *c['at']] for c in CN['connections']]
sheet(wb.create_sheet('Connections'), ['Id', 'Type', 'Description', 'UR', 'Specification', 'x', 'y', 'z'], rows, [10, 6, 60, 6, 80, 8, 8, 8])
p = os.path.join(D, 'ActiveSpace_Steel_BOM.xlsx'); wb.save(p); print('saved', p, round((sum(by_sys.values()) + plates) / 1000, 2), 't')
