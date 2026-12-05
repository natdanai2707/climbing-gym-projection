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
