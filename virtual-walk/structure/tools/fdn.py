# Foundation quantities from the frame base reactions (calc.json) and the secondary bases (connections.json).
# No prices here (git-tracked): cost.py and boq/eco/boq_eco.py price the quantities with the S-2000 table.
# Piles: I-0.22 x 15 m, 196 kN safe (20 t, S-2000 note "20-25 t"), tension 49 kN [ASSUMED, pending soil report].
# Main frames: pile caps of 2/3/4/6/8 piles sized for the worst service combo (D+L+Lr, D+0.75(L+Lr+W), 0.6D+W) incl. cap weight.
# Secondary bases: BD deck columns on a 2-pile cap; eco mezz wall columns (Nu <= 1 pile) on a 1-pile cap 0.7 x 0.7 x 0.6; wind posts, ribbon posts, bridge post and spiral columns on a
# 0.6 x 0.6 x 0.4 pad on the grade beam / slab, no pile [ASSUMED].
import json, os
QA, QT = 196.0, 49.0
CAPS = {1: (0.70, 0.70, 0.60, 0.0), 2: (1.30, 0.60, 0.60, 0.40), 3: (1.40, 1.30, 0.70, 0.40), 4: (1.40, 1.40, 0.70, 0.40), 6: (2.10, 1.40, 0.80, 0.75), 8: (2.80, 1.40, 0.90, 1.05)}
PAD = (0.6, 0.6, 0.4)
PED = (0.4, 0.4, 1.2)                          # pedestal from cap top to +1.00 (approx.)

def piles_for(N, M, fD=1.0):
    for n in (2, 3, 4, 6, 8):
        L, B, D, arm = CAPS[n]; Wc = 24 * L * B * (D + 0.3) * fD
        Nt = N + Wc; mrow = n / 2
        pmax = Nt / n + abs(M) / (2 * arm * mrow) * 2; pmin = Nt / n - abs(M) / (2 * arm * mrow) * 2
        if pmax <= QA and pmin >= -QT: return n
    return 8

def main_frames(calc):
    out = []
    for grp, rr in calc.items():
        for gy, cases in (rr.get('reactions') or {}).items():
            for side in ('A', 'B'):
                g = lambda c, i: cases.get(c, {}).get(side, [0, 0, 0])[i]
                D_, L_, Lr_ = g('D', 1), g('L', 1), g('Lr', 1); n = 2
                for w in ('W1', 'W2', 'W3', 'W4', 'W5'):
                    for N, M, fD in ((D_ + L_ + Lr_, g('D', 2) + g('L', 2) + g('Lr', 2), 1.0),
                                     (D_ + 0.75 * (L_ + Lr_ + g(w, 1)), g('D', 2) + 0.75 * (g('L', 2) + g('Lr', 2) + g(w, 2)), 1.0),
                                     (0.6 * D_ + g(w, 1), 0.6 * g('D', 2) + g(w, 2), 0.6)):
                        n = max(n, piles_for(N, M, fD))
                out.append(dict(grp=grp, grid=gy, side=side, piles=n))
    return out

def quantities(out_dir):
    """Foundation take-off for one structure output folder (structure/out or structure/out_eco)."""
    calc = json.load(open(os.path.join(out_dir, 'calc.json')))['calc']
    CN = json.load(open(os.path.join(out_dir, 'connections.json')))
    MF = main_frames(calc)
    sec_piled, sec_pad, sec_pile1 = [], [], []
    for c in CN['connections']:
        if c['type'] != 'BPP' or c['note'].startswith('pinned base'): continue       # pinned main-frame bases are in MF
        if 'mezz column in wall' in c['note']: sec_pile1.append(c['note']); continue        # light wall column: one pile
        (sec_piled if ('deck column' in c['note'] or 'mezz column' in c['note'] or 'L2 inner column' in c['note']) else sec_pad).append(c['note'])
    caps = [CAPS[f['piles']] for f in MF] + [CAPS[2]] * len(sec_piled) + [CAPS[1]] * len(sec_pile1)
    npile = sum(f['piles'] for f in MF) + 2 * len(sec_piled) + len(sec_pile1)
    vcap = sum(L * B * D for L, B, D, _ in caps); fcap = sum(2 * (L + B) * D for L, B, D, _ in caps)
    vpad = len(sec_pad) * PAD[0] * PAD[1] * PAD[2]; fpad = len(sec_pad) * 4 * PAD[0] * PAD[2]
    nped = len(caps); vped = nped * PED[0] * PED[1] * PED[2]; fped = nped * 4 * PED[0] * PED[2]
    vexc = sum((L + 0.6) * (B + 0.6) * (D + 0.3) for L, B, D, _ in caps) + len(sec_pad) * 1.2 * 1.2 * 0.6
    lean = sum((L + 0.2) * (B + 0.2) * 0.05 for L, B, D, _ in caps) + len(sec_pad) * 0.8 * 0.8 * 0.05
    return dict(n_main=len(MF), n_sec_piled=len(sec_piled), n_sec_pile1=len(sec_pile1), n_sec_pad=len(sec_pad), piles=npile, piles_main=sum(f['piles'] for f in MF),
                cap_m3=round(vcap + vpad, 2), ped_m3=round(vped, 2), form_m2=round(fcap + fpad + fped, 1), exc_m3=round(vexc, 1), lean_m3=round(lean, 2),
                rebar_kg=round(((vcap + vpad) * 90 + vped * 160) * 1.07, 1), main=MF, sec_piled=sec_piled, sec_pad=sec_pad, sec_pile1=sec_pile1)

if __name__ == '__main__':
    import sys
    for d in sys.argv[1:] or [os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out_eco')]:
        q = quantities(d); print(d, {k: v for k, v in q.items() if not isinstance(v, list)})
