# Phase 5 step 1: shop assemblies, assembly / part marks, bolt holes.
# Every connection plate is assigned to the member it is shop-welded to (its host). An assembly = main member +
# shop-welded members (haunch under the rafter) + welded plates. Identical assemblies share a mark (C1, R1, B1 ...).
# Plates get part marks (p1, p2 ...) by size + hole pattern. Holes come from the bolts that pass through each plate/member.
# Output: out/assemblies.json
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import paths
import json, os, math, collections
import numpy as np

D = paths.OUT
L = json.load(open(os.path.join(D, 'layout.json'))); CN = json.load(open(os.path.join(D, 'connections.json')))
SEC = L['sections']; MEM = L['members']; BYID = {m['id']: m for m in MEM}
PARTS = {p['id']: p for p in CN['parts']}; CONN = {c['id']: c for c in CN['connections']}

def unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)
P0 = np.array([m['p0'] for m in MEM]); P1 = np.array([m['p1'] for m in MEM])
HALF = np.array([max(SEC[m['sec']]['h'], SEC[m['sec']].get('b', 0) or 0) / 2000 for m in MEM])
def seg_dist(q):
    d = P1 - P0; t = np.clip(((q - P0) * d).sum(1) / np.maximum((d * d).sum(1), 1e-12), 0, 1)
    return np.linalg.norm(P0 + d * t[:, None] - q, axis=1) - HALF
def nearest(q, exclude=(), prefer=None):
    dist = seg_dist(np.asarray(q, float)); order = np.argsort(dist)
    for i in order:
        m = MEM[i]
        if m['id'] in exclude: continue
        if prefer and m['pre'] not in prefer: continue
        return m['id'], float(dist[i])
    return None, 1e9

# ---------------------------------------------------------------- 1. hosts
host = {}
for c in CN['connections']:
    t = c['type']; mem = c['members']
    for pid in c['parts']:
        p = PARTS[pid]; nm = p['name']; o = np.array(p['o'])
        h = None
        if t in ('BPF', 'BPP', 'CP', 'SB', 'GP', 'EP', 'SE'): h = mem[0]
        elif t == 'KN':
            hn = BYID[mem[0]]
            if nm == 'end plate':      # welded to the rafter (haunch is part of the rafter assembly)
                h = nearest(o, exclude=[hn['id']], prefer=('R',))[0]
            else:
                h = nearest(o, prefer=('C',))[0]
        elif t == 'AP':
            side = 'A' if nm.endswith('A') else 'B'
            cands = [m for m in MEM if m['pre'] == 'R' and 'low rafter' not in m['role'] and abs(m['p0'][1] - o[1]) < 0.05 and m['role'].startswith(f'rafter {side}')]
            h = cands[0]['id'] if cands else nearest(o, prefer=('R',))[0]
        elif t == 'FP':
            beam = BYID[mem[0]]; u = unit(np.subtract(beam['p1'], beam['p0']))
            end = np.array(c['at']); s = 1 if np.linalg.norm(end - beam['p1']) < np.linalg.norm(end - beam['p0']) else -1
            h = nearest(end + u * s * 0.03, exclude=[beam['id']], prefer=('B', 'C', 'J', 'SS', 'WP'))[0]
        elif t == 'MS':
            ms = [BYID[x] for x in mem]
            q = o; h = min(ms, key=lambda m: min(np.linalg.norm(np.subtract(m['p0'], q)), np.linalg.norm(np.subtract(m['p1'], q))))['id']
            if nm.endswith('+') == (BYID[h]['p0'][1] + BYID[h]['p1'][1] < 2 * o[1]):     # plate on the other side -> neighbour
                h2 = nearest(o, exclude=[h], prefer=('B',))[0]; h = h2 or h
        elif t in ('GU', 'CL', 'WT'):
            excl = list(mem) if t != 'CL' else []
            if t == 'CL':
                excl = [nearest(o, prefer=('P', 'G'))[0]]
                h = nearest(o, exclude=excl, prefer=('R', 'C', 'WP'))[0]
            else:
                hh, dd = nearest(o, exclude=excl, prefer=('C', 'WP', 'R', 'B'))
                h = hh if dd < 0.4 else None
        host[pid] = h
# haunches belong to the rafter of the same grid / side
sub = collections.defaultdict(list)
for m in MEM:
    if m['pre'] == 'HN':
        side = 'A' if 'A/' in m['role'] else 'B'
        r = [x for x in MEM if x['pre'] == 'R' and 'low rafter' not in x['role'] and abs(x['p0'][1] - m['p0'][1]) < 0.05 and x['role'].startswith(f'rafter {side}')]
        sub[r[0]['id']].append(m['id'])
sub_of = {s: k for k, v in sub.items() for s in v}

# ---------------------------------------------------------------- 2. holes (bolt axis through plate / member)
def hits_plate(b, p):
    pa = np.array(b['p']); a = np.array(b['ax']); o = np.array(p['o']); u = np.array(p['u']); v = np.array(p['v']); n = np.cross(u, v)
    an = a @ n
    if abs(an) < 0.5: return None
    s0 = (o - pa) @ n / an
    if abs(s0) > b['L'] / 2 + p['t'] + 0.005: return None
    q = pa + a * s0; x = (q - o) @ u; y = (q - o) @ v
    if abs(x) <= p['L'] / 2 - 0.005 and abs(y) <= p['W'] / 2 - 0.005: return (round(x * 1000, 1), round(y * 1000, 1))
    return None
plate_holes = collections.defaultdict(list); member_holes = collections.defaultdict(list)
for bi, b in enumerate(CN['bolts']):
    if b['kind'] == 'anchor':
        for pid in CONN[b['conn']]['parts']:
            hp = hits_plate(b, PARTS[pid])
            if hp: plate_holes[pid].append((hp[0], hp[1], round(b['d'] * 1000 + 6)))
        continue
    dh = round(b['d'] * 1000) + (2 if b['d'] <= 0.024 else 3)
    for pid in CONN[b['conn']]['parts']:
        hp = hits_plate(b, PARTS[pid])
        if hp: plate_holes[pid].append((hp[0], hp[1], dh))
    # member holes: members whose envelope contains the bolt point (webs / flanges the bolt passes through)
    q = np.array(b['p']); dist = seg_dist(q)
    for i in np.where(dist < 0.004)[0]:
        m = MEM[i]
        if m['pre'] in ('HR', 'HP'): continue
        u = unit(np.subtract(m['p1'], m['p0'])); s = (q - np.array(m['p0'])) @ u
        if s < -0.01 or s > m['L'] + 0.01: continue
        if abs(np.array(b['ax']) @ u) > 0.3: continue          # bolt along the member axis passes an end plate, not the member
        w = unit(m['web']); w = unit(w - u * (w @ u)); f = np.cross(u, w)
        sp = SEC[m['sec']]; hh_, bb_ = sp['h'] / 2000, sp.get('b', sp['h']) / 2000; tf_ = (sp.get('tf') or sp.get('tw') or 6) / 1000
        ax_ = np.array(b['ax']); qw, qf = (q - np.array(m['p0'])) @ w, (q - np.array(m['p0'])) @ f
        lo_, hi_ = -b['L'] / 2, b['L'] / 2                       # shank extent along its axis
        face = None
        if abs(ax_ @ f) > 0.7 and sp['t'] in ('H', 'C'):          # web hole: shank crosses the web plane
            k = ax_ @ f; s0 = (0.0 - qf) / k
            if lo_ - 0.002 <= s0 <= hi_ + 0.002 and abs(qw) < hh_ - tf_: face = 'web'
        elif abs(ax_ @ w) > 0.7 and sp['t'] in ('H', 'C'):        # flange hole: shank crosses a flange plane
            k = ax_ @ w
            for zf in (hh_ - tf_ / 2, -hh_ + tf_ / 2):
                s0 = (zf - qw) / k
                if lo_ - 0.002 <= s0 <= hi_ + 0.002 and abs(qf) < bb_: face = 'flange'; qw = zf
        if face is None: continue
        member_holes[m['id']].append(dict(s=round(s * 1000, 1), w=round(qw * 1000, 1), f=round(qf * 1000, 1), d=dh, ax=face))

# ---------------------------------------------------------------- 3. part marks (plates)
psig = {}
for pid, p in PARTS.items():
    holes = sorted((round(abs(x)), round(abs(y)), d) for x, y, d in plate_holes.get(pid, []))
    dims = sorted([round(p['L'] * 1000), round(p['W'] * 1000)], reverse=True)
    psig[pid] = (round(p['t'] * 1000), dims[0], dims[1], p['grade'], tuple(holes))
pmark = {}; pm_list = []
for sig in sorted(set(psig.values()), key=lambda s: (-s[0], -s[1], -s[2], len(s[4]))):
    pm_list.append(sig)
for pid, sig in psig.items(): pmark[pid] = f'p{pm_list.index(sig) + 1}'

# ---------------------------------------------------------------- 4. assemblies
asm_parts = collections.defaultdict(list)
for pid, h in host.items():
    if h is None: continue
    h = sub_of.get(h, h); asm_parts[h].append(pid)
loose = [pid for pid, h in host.items() if h is None]
def local(m, pt):
    u = unit(np.subtract(m['p1'], m['p0'])); w = unit(m['web']); w = unit(w - u * (w @ u)); f = np.cross(u, w)
    q = np.subtract(pt, m['p0']); return (round(q @ u * 200) / 200, round(q @ w * 200) / 200, round(q @ f * 200) / 200)
ASM = []
for m in MEM:
    if m['id'] in sub_of: continue
    parts = asm_parts.get(m['id'], [])
    subm = sub.get(m['id'], [])
    sig = (m['pre'], m['sec'], round(m['L'] * 1000 / 5) * 5,
           tuple(sorted((pmark[p],) + local(m, PARTS[p]['o']) for p in parts)),
           tuple(sorted((BYID[s]['sec'], round(BYID[s]['L'] * 1000 / 5) * 5) for s in subm)),
           tuple(sorted((h['s'] // 5, h['ax']) for h in member_holes.get(m['id'], []))))
    ASM.append(dict(main=m['id'], sub=subm, parts=parts, sig=sig))
groups = collections.OrderedDict()
for a in sorted(ASM, key=lambda a: (a['sig'][0], a['sig'][1], a['sig'][2])):
    groups.setdefault(a['sig'], []).append(a)
PREFIX = {'C': 'C', 'R': 'R', 'WP': 'WP', 'B': 'B', 'J': 'J', 'P': 'P', 'G': 'G', 'SR': 'SR', 'ES': 'ES', 'RB': 'RB', 'VB': 'VB', 'ST': 'ST',
          'FP': 'FS', 'SS': 'SS', 'SB': 'SB', 'SC': 'SC', 'TR': 'TR', 'HP': 'HP', 'HR': 'HR', 'GF': 'GF'}
cnt = collections.Counter(); amark = {}; OUT = []
for sig, lst in groups.items():
    pre = PREFIX.get(sig[0], sig[0]); cnt[pre] += 1; mk = f'{pre}{cnt[pre]}'
    m0 = BYID[lst[0]['main']]
    wt = m0['kg'] + sum(BYID[s]['kg'] for s in lst[0]['sub']) + sum(PARTS[p]['kg'] for p in lst[0]['parts'])
    OUT.append(dict(mark=mk, qty=len(lst), members=[a['main'] for a in lst], sub=lst[0]['sub'], main_sec=m0['sec'], length=m0['L'],
                    grade=m0['grade'], role=m0['role'], sys=m0['sys'], ph=m0['ph'], grp=m0.get('grp', ''),
                    parts=[dict(pid=p, mark=pmark[p], name=PARTS[p]['name']) for p in lst[0]['parts']],
                    unit_kg=round(wt, 1), total_kg=round(wt * len(lst), 1)))
    for a in lst: amark[a['main']] = mk
    for a in lst:
        for s in a['sub']: amark[s] = mk
# loose plates (no host, e.g. floor-anchored gussets) -> LP marks
lp = collections.defaultdict(list)
for pid in loose: lp[pmark[pid]].append(pid)
for i, (pmk, pids) in enumerate(sorted(lp.items())):
    OUT.append(dict(mark=f'LP{i+1}', qty=len(pids), members=[], sub=[], main_sec='PL', length=PARTS[pids[0]]['L'], grade='SS400',
                    role=f'loose plate {PARTS[pids[0]]["name"]}', sys='MISC', ph=6, grp='LOOSE', parts=[dict(pid=pids[0], mark=pmk, name=PARTS[pids[0]]['name'])],
                    unit_kg=PARTS[pids[0]]['kg'], total_kg=round(PARTS[pids[0]]['kg'] * len(pids), 1), loose=pids))
    for pid in pids: amark['LP:' + pid] = f'LP{i+1}'
PM = []
for i, sig in enumerate(pm_list):
    pids = [pid for pid, s in psig.items() if s == sig]; p = PARTS[pids[0]]
    PM.append(dict(mark=f'p{i+1}', t=sig[0], L=sig[1], W=sig[2], grade=sig[3], qty=len(pids), kg=p['kg'], name=p['name'],
                   holes=plate_holes.get(pids[0], []), example=pids[0], conn_type=p['conn'].split('-')[0]))
json.dump(dict(assemblies=OUT, amark=amark, host=host, pmark=pmark, parts=PM, member_holes=member_holes,
               plate_holes={k: v for k, v in plate_holes.items()}), open(os.path.join(D, 'assemblies.json'), 'w'), separators=(',', ':'))
if __name__ == '__main__':
    by = collections.Counter(a['mark'].rstrip('0123456789') for a in OUT)
    print('assemblies', len(OUT), 'pieces', sum(a['qty'] for a in OUT), dict(by))
    print('part marks', len(PM), 'plates', len(PARTS), 'loose', len(loose), 'unhosted check', sum(1 for h in host.values() if h is None))
    print('total kg', round(sum(a['total_kg'] for a in OUT)))
