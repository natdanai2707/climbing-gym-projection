# Economy plan: material spec (decided by Surf, 5 Dec 2026)

Applies to the economy plan (`model/eco/`, `design/tools/build_eco.py`). Use this for the lean structure and the new BOQ. Items marked [proposal] still need Surf's OK.

## External cladding
| Item | Spec | Model |
|---|---|---|
| Walls | BlueScope COLORBOND, white, 0.47 mm, on girts | material `COLORBOND_white_0.47` |
| Parapets and gable infill above the roof line (outer and inner face) | BlueScope ZINCALUME (bare zinc-aluminium), 0.42 mm | material `ZINCALUME_0.42_parapet` |

The roof line used to split them is in `envelope_eco.py`: 5° gable, ridge x 6.0. High zone (y <= 88.6, including the step wall on grid 4) +15.23 at the walls, +16.18 at the ridge; low zone +7.03 / +7.98. Model area, both faces counted: Colorbond about 2,478 m2, Zincalume about 552 m2; take net single-face areas for the BOQ.

## Glass: thinnest safe option
Always safety glass (tempered), as human-impact glazing.
- Front glass wall, ground floor, panels 2.6 m tall: tempered 8 mm. 6 mm only where a panel is 1.0 m wide or less. [proposal] The glass supplier confirms by wind-load and panel-size check.
- Internal glass partitions (main hall | Edge, no wind): tempered 6 mm in aluminium frame. [proposal]
- Glass doors: framed aluminium doors with tempered 6 mm. A frameless door would need 10–12 mm, so avoid frameless doors. [proposal]
- Previous spec was tempered 10 mm everywhere.

## Internal walls
Every internal wall except toilets and wash rooms is a light wall:
- metal stud C75 at 600 mm centres, 12 mm gypsum board both sides, joints taped, painted
- this covers the office, store rooms (incl. the climbing-zone store room), the Edge store and lining, and any other partitions
- Edge lining that faces the cladding: one face only
- Toilets and wash rooms stay AAC block 7.5 cm, plastered, tiled to 2.6 m.
- Front ribbon (walkway panel): closed 12 mm gypsum bulkhead on a light steel frame, painted red (`ribbon_eco.py`, eco5). Underside + 0.6 m sides; no top board where the facade soffit lies on it (no double ceiling). The glass head meets the underside, so the AC envelope is sealed (airtight.py: SEALED). The two ends that project outside the building use moisture-resistant board or fibre cement. [proposal]
