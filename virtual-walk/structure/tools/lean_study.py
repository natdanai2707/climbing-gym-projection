# Eco lean study (phase 3): runs layout -> sizing -> layout -> sizing -> layout for each option set, into
# $OUTDIR/<variant>/ and writes lean_study.json (tonnes by system, max UR per group, base reactions). No prices here:
# out/INTERNAL/lean_cost.py prices the result.
import json, os, subprocess, sys, collections
H = os.path.dirname(os.path.abspath(__file__))
ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(H, '..', 'out_eco', 'lean')
SEED = os.path.join(H, '..', 'out_eco', 'layout.json')
V = {
    'V1_base':      {},
    'V2_built':     {'FRAME': 'built'},   # run last (slow)
    'V3_pinned':    {'BASE_HI': 'pinned'},
    'V4_Zlap':      {'PUR': 'Z'},
    'V5_Zlap1.5':   {'PUR': 'Z', 'PUR_SP': '1.5'},
    'V6_bdcol':     {'BD': 'col'},
    'V7_bdlight':   {'BD_FLOOR': 'light'},
    'V8_bdcol_lt':  {'BD': 'col', 'BD_FLOOR': 'light'},
    'V9_LLcm2.5':   {'LL_CM': '2.5'},
    'V10_TF1.08':   {'TF': '1.08'},
    'V11_combo':    {'PUR': 'Z', 'PUR_SP': '1.5', 'BD': 'col', 'BD_FLOOR': 'light'},
    'V12_combo_bu': {'PUR': 'Z', 'PUR_SP': '1.5', 'BD': 'col', 'BD_FLOOR': 'light', 'FRAME': 'built'},
}
only = os.environ.get('ONLY')
res = json.load(open(os.path.join(ROOT, 'lean_study.json'))) if os.path.exists(os.path.join(ROOT, 'lean_study.json')) else {}
for name, env in V.items():
    if only and name not in only.split(','): continue
    d = os.path.join(ROOT, name); os.makedirs(d, exist_ok=True)
    for f in ('sizes.json', 'calc.json'):
        if os.path.exists(os.path.join(d, f)): os.remove(os.path.join(d, f))
    json.dump(json.load(open(SEED)), open(os.path.join(d, 'layout.json'), 'w'))
    e = dict(os.environ, PLAN='eco', OUTDIR=d, LEAN_STUDY='1', **env)
    log = open(os.path.join(d, 'log.txt'), 'w')
    for step in ('sizing.py', 'layout.py', 'sizing.py', 'layout.py'):
        subprocess.run([sys.executable, os.path.join(H, step)], env=e, stdout=log, stderr=subprocess.STDOUT, check=True)
    L = json.load(open(os.path.join(d, 'layout.json'))); C = json.load(open(os.path.join(d, 'calc.json')))
    by = collections.defaultdict(float); bygrp = collections.defaultdict(float)
    for m in L['members']: by[m['sys']] += m['kg']; bygrp[m['grp']] += m['kg']
    reac = {k: v.get('reactions') for k, v in C['calc'].items() if v.get('reactions')}
    res[name] = dict(env=env, kg_sys={k: round(v, 1) for k, v in by.items()}, kg_grp={k: round(v, 1) for k, v in bygrp.items()},
                     total_kg=round(sum(by.values()), 1), sizes=json.load(open(os.path.join(d, 'sizes.json'))),
                     ur={k: v['ur'] for k, v in C['calc'].items()}, reactions=reac,
                     notes={k: v['note'] for k, v in C['calc'].items()})
    print(f"{name:14s} {res[name]['total_kg']/1000:7.2f} t  " + ' '.join(f'{k}:{v/1000:.2f}' for k, v in sorted(by.items())), flush=True)
    json.dump(res, open(os.path.join(ROOT, 'lean_study.json'), 'w'), indent=1)
