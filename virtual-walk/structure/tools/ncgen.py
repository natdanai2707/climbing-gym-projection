# DSTV NC1 files for CNC drilling / cutting: one file per assembly main profile and one per plate part mark.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import paths
import json, os, math
import numpy as np
D = paths.OUT; O = os.path.join(D, 'nc'); os.makedirs(O, exist_ok=True)
L = json.load(open(os.path.join(D, 'layout.json'))); AS = json.load(open(os.path.join(D, 'assemblies.json')))
SEC = L['sections']; BYID = {m['id']: m for m in L['members']}; MH = AS['member_holes']
def hdr(mark, grade, qty, prof, code, length, h, b, tf, tw, r, kgm, paint):
    f = ['ST', '** Active Space Hat Yai steel · generated from structure/tools', '  AS-HDY', f'  {mark}', '  1', f'  {mark}', f'  {grade}', f'  {qty}', f'  {prof}', f'  {code}',
         f'  {length:.2f}', f'  {h:.2f}', f'  {b:.2f}', f'  {tf:.2f}', f'  {tw:.2f}', f'  {r:.2f}', f'  {kgm:.3f}', f'  {paint:.3f}',
         '  0.000', '  0.000', '  0.000', '  0.000', '  -', '  -', '  -', '  -']
    return f
n = 0
for a in AS['assemblies']:
    if not a['members']: continue
    m = BYID[a['members'][0]]; p = SEC[m['sec']]
    code = {'H': 'I', 'C': 'U', 'SHS': 'M', 'CHS': 'RO', 'PL': 'B'}.get(p['t'], 'SO')
    h, b = p['h'], p.get('b', p['h']); tf = p.get('tf', p.get('tw', 0)); tw = p.get('tw', 0)
    paint = (4 * b + 2 * h - 2 * tw) / 1000 if code == 'I' else (2 * h + 4 * b) / 1000 if code == 'U' else 4 * h / 1000
    lines = hdr(a['mark'], a['grade'], a['qty'], m['sec'].replace('x', '*'), code, m['L'] * 1000, h, b, tf, tw, p.get('r', 0), SEC[m['sec']].get('kgm', 0), paint)
    holes = MH.get(m['id'], [])
    if holes and code in ('I', 'U'):
        lines.append('BO')
        for hh in holes:
            if hh['ax'] == 'web': lines.append(f"  v {hh['s']:10.2f}s{h / 2 + hh['w']:10.2f} {hh['d']:8.2f}")
            else: lines.append(f"  {'o' if hh['w'] > 0 else 'u'} {hh['s']:10.2f}s{b / 2 + hh['f']:10.2f} {hh['d']:8.2f}")
    lines.append('EN')
    open(os.path.join(O, f"{a['mark']}.nc1"), 'w').write('\n'.join(lines) + '\n'); n += 1
for pm in AS['parts']:
    Lp, Wp, t = pm['L'], pm['W'], pm['t']
    lines = hdr(pm['mark'], pm['grade'], pm['qty'], f'PL{t}*{Wp}', 'B', Lp, Wp, t, t, t, 0, pm['kg'] / max(Lp / 1000, 1e-6), 2 * Wp / 1000)
    lines += ['AK', f'  v {0:10.2f}u{0:10.2f}', f'  v {Lp:10.2f}u{0:10.2f}', f'  v {Lp:10.2f}u{Wp:10.2f}', f'  v {0:10.2f}u{Wp:10.2f}', f'  v {0:10.2f}u{0:10.2f}']
    if pm['holes']:
        lines.append('BO')
        for x, y, d in pm['holes']: lines.append(f'  v {x + Lp / 2:10.2f}u{y + Wp / 2:10.2f} {d:8.2f}')
    lines.append('EN')
    open(os.path.join(O, f"{pm['mark']}.nc1"), 'w').write('\n'.join(lines) + '\n'); n += 1
print('nc1 files', n)
