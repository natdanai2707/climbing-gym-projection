# Economy design (Surf, 5 Dec 2026): the building as it was BEFORE the front-L2 redesign (design/base = model of commit
# 1f2e6e9: no front L2 mezzanine, original red ribbon, original climbing-zone spiral to the L2 bouldering deck)
# + the climbing-wall finish of mz20..mz24 (climbwall.py). Output goes to model/eco/ ; the full design stays in model/.
import os,geo,climbwall,ribbon_eco,envelope_eco,fitout_eco,steel_eco,services_eco
SRC=os.environ.get('SRC',os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','base')); OUT=os.environ.get('OUT','out_eco')
mats,C=geo.load(SRC)
print('front ribbon -> closed gypsum bulkhead:',ribbon_eco.apply(mats,C))
climbwall.apply(mats,C)
print('cladding: Colorbond white walls, Zincalume parapets:',envelope_eco.apply(mats,C))
print('fit-out clear of the steel (climbing wall, ledge, holds, rack):',fitout_eco.apply(mats,C))
print('lean steel V12 from structure/out_eco:',steel_eco.apply(mats,C))
print('hangers / brackets for items with no load path (support_eco.json):',services_eco.apply(mats,C))
os.makedirs(OUT,exist_ok=True); geo.save(OUT,mats,C); print('saved',OUT)
