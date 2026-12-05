# Plan switch for the structure pipeline. PLAN=full (default): front-L2 model (model/) -> structure/out/
# PLAN=eco: economy model (model/eco/) -> structure/out_eco/  (lean redesign, Dec 2026)
import os
H = os.path.dirname(os.path.abspath(__file__))
PLAN = os.environ.get('PLAN', 'full')
assert PLAN in ('full', 'eco'), PLAN
ECO = PLAN == 'eco'
OUT = os.path.join(H, '..', 'out_eco' if ECO else 'out')
if os.environ.get('OUTDIR'): OUT = os.environ['OUTDIR']          # lean-study variants
MODEL = os.path.join(H, '..', '..', 'model', 'eco') if ECO else os.path.join(H, '..', '..', 'model')
os.makedirs(OUT, exist_ok=True)
# eco chosen lean set (Surf 5 Dec 2026: "เอาตัวเลือกที่ถูกสุด" = V12): built-up frames, Z lapped purlins @1.5, BD column +
# light deck floor. Defaults only; the lean study (LEAN_STUDY=1) runs each variant from the plain base.
if ECO and not os.environ.get('LEAN_STUDY'):
    for k_, v_ in dict(FRAME='built', PUR='Z', PUR_SP='1.5', BD='col', BD_FLOOR='light').items(): os.environ.setdefault(k_, v_)
