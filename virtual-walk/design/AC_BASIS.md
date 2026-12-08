# AC basis, eco plan (8 Dec 2026)

Prices, supplier quotes and the cost scaling are NOT in this file. They live in
`boq/eco/INTERNAL/ac_basis.json` and the source PDFs in `boq/eco/INTERNAL/ac_quotes/`, both git-ignored
(`.gitignore` and `.vercelignore`: `**/INTERNAL`). Never commit or deploy them.

## Zones
Two AC zones, split by the grid 5 glass line + gypsum head wall (y 97.56, `fitout_eco.py` step 6):
- South: climbing hall + central + co-working +4.2 + bouldering deck +6.3. Floor 817 m2 (GF 566, co-working 141, deck 110).
  Air volume 7,268 m3, roof up to +16.1.
- North: Edge (Hyrox). Floor 411 m2. Air volume 2,593 m3, roof up to +8.1.

## Load (tools: `design/tools/ac_geo_eco.py` -> `design/ac_geo_eco.json`, `design/tools/ac_load_eco.py [improved]`)
- Outdoor 35 C DB / 26.5 C WB (no ASHRAE station for Hat Yai; Nakhon Si Thammarat 0.4 % is 34.7 / 26.2), indoor 25 C 55 %.
- Envelope as designed: COLORBOND 0.47 walls uninsulated (U 5.5), roof sheet + PU 25 mm (U 0.87), skylight polycarbonate
  SHGC 0.5 (136 m2), front glass clear tempered under the 3 m soffit (U 5.8, SHGC 0.82). y+ = north, front faces west.
- People at peak: 60 climbers (170 W S / 255 W L), 20 central, 28 co-working seated; Edge 40 heavy exercise (210 / 315).
- Outdoor air ASHRAE 62.1 gym: 10 L/s/person + 0.3 L/s/m2 (South 991 L/s, North 523 L/s). Margin +10 %.

| | South | North (Edge) |
|---|---|---|
| As designed | 951,000 BTU/h (79 t, ~100 HP) | 498,000 BTU/h (42 t, ~52 HP) |
| Ducted FCU as designed | FXMQ250 x 10 | FXMQ250 x 4 + FXMQ200 x 2 |
| Walls 50 mm insulation (U 0.6) + skylight SHGC 0.25 | 624,000 BTU/h | 346,000 BTU/h |
| Ducted FCU, improved | FXMQ250 x 5 + FXMQ200 x 2, 1 x RXQ72 | FXMQ250 x 3 + FXMQ200 x 1 (~36 HP) |

Largest parts (as designed, South / North kW): uninsulated walls 77 / 30, skylights 39 / 30, outdoor air 36 / 19,
people 32 / 21, glass 31 / 10, roof 14 / 10.

## Cross-check with the supplier's earlier scheme (Daikin VRV, 7 May 2569)
Old scheme: whole building 60 x 20 x 8 m, two phases of 30 x 20 m, each 4 x FXMQ250 + 4 x FXMQ200 (687,600 BTU/h) on
1 x RXQ72BMY1S (689,000 BTU/h). 1,148 BTU/m2, 143 BTU/m3. This model gives 1,164 (South) / 1,212 (North) BTU/m2, total
1,449,000 vs 1,378,000 BTU/h (+5 %, all in the South zone: the climbing hall is +16 m tall, not 8 m, and has the mezzanines).

## Decision (Surf, 8 Dec 2026)
- Walls: PU 25 mm backed COLORBOND on all opaque perimeter walls (S 977 m2, N 391 m2). U ~0.87 instead of the 0.6 used above:
  +4 kW South, +1.5 kW North, inside the margin.
- Skylights: IR-reflective opal, SHGC <= 0.3, all 14 strips (136 m2), kept full size for daylight (lights mostly off 11:00-17:00).
- South: supply air low (~7-8 m) along the climbing walls, HVLS fan for the 8-13 m band. Edge: whole room (roof +7.3 to 8.0 m).
- Design loads with these: South ~557,000 BTU/h, North ~351,000 BTU/h.
- Both upgrades are gym-company (G) lines in BOQ eco: 07.73 / 07.74 wall insulation, 06.71 opal upgrade (factor ASSUMED, quote pending).
- AC lines 16.01 / 16.08 still carry 10 + 6 x 60,000 BTU/h (900 BTU/m2 rule), close to the loads above. System choice
  (VRV vs ducted split) open: VRV equipment price needed from Daikin.
