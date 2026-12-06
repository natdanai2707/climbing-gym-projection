"""Eco model: per-member steel + utilization (UR) for the 3D model page (model/steelur.js), HQ style.
Reads structure/out_eco/layout.json + members_ur.csv + assemblies.json, writes model/eco/steel_ur.json.
Members steel_eco.py draws into the model (MAIN ROOF WALL BRACE BD CM BR) plus the frames not baked into geo: front ribbon RIB,
courtyard frame CY, stairs (spiral columns, arms, head tie) and MISC (guards, balusters, rails). No cost data."""
import json, csv, os
H = os.path.dirname(os.path.abspath(__file__)); S = os.path.join(H, '..', '..', 'structure', 'out_eco')
L = json.load(open(f'{S}/layout.json')); A = json.load(open(f'{S}/assemblies.json'))
U = {r['mark']: r for r in csv.DictReader(open(f'{S}/members_ur.csv', encoding='utf-8'))}
ADD = ('MAIN', 'ROOF', 'WALL', 'BRACE', 'BD', 'CM', 'BR', 'RIB', 'CY', 'STAIR', 'MISC')   # RIB: front ribbon (ceiling bulkhead) frame, inside the gypsum, not baked into geo
r3 = lambda v: [round(x, 3) for x in v]
M, used = [], set()
for m in L['members']:
    if m['sys'] not in ADD: continue
    u = U.get(m['id'], {}); ur = u.get('UR')
    x = dict(id=m['id'], s=m['sys'], sec=m['sec'], p0=r3(m['p0']), p1=r3(m['p1']), w=r3(m['web']), L=m['L'], kg=m['kg'],
             role=m.get('role', ''), g=m.get('grp', ''), asm=A['amark'].get(m['id'], m.get('asm', '')), gr=m.get('grade', ''),
             u=float(ur) if ur not in (None, '') else None, gov=u.get('governing', ''))
    if m['sys'] == 'ROOF' and m.get('grp') == 'PUR': x['z'] = 1
    if m.get('hn'): x['hn'] = m['hn']
    M.append(x); used.add(m['sec'])
out = dict(src='structure/out_eco P5 lean V12', sections={k: v for k, v in L['sections'].items() if k in used}, members=M,
           kg=round(sum(m['kg'] for m in M)))
p = os.path.join(H, '..', '..', 'model', 'eco', 'steel_ur.json')
json.dump(out, open(p, 'w'), ensure_ascii=False, separators=(',', ':'))
us = [m['u'] for m in M if m['u'] is not None]
print(len(M), 'members', out['kg'], 'kg', 'UR max', max(us), 'null', sum(m['u'] is None for m in M), os.path.getsize(p), 'bytes')
