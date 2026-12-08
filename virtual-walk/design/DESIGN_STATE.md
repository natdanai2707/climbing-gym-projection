# Active Space Hat Yai: design state (model mz24, 30 Nov 2026)

Live 3D model: https://hdy-active-space.vercel.app/model/ (orbit, cut slider, layer toggles, walk mode)
Repo: github.com/natdanai2707/climbing-gym-projection, branch `virtual-walk`

## Where the data is
- AC: zone loads and the supplier scheme cross-check in `design/AC_BASIS.md`; supplier quotes / prices in `boq/eco/INTERNAL/ac_basis.json` + `boq/eco/INTERNAL/ac_quotes/` (git-ignored).

| Path | What |
|---|---|
| `virtual-walk/model/geo.json` + `geo.bin` | Current geometry (mz19), the source of truth |
| `virtual-walk/design/base/` | Base geometry before the front-L2 redesign |
| `virtual-walk/design/tools/build_model.py` | Builds mz19 from base (`SRC`, `OUT` env vars). Output is byte-identical to the live model |
| `virtual-walk/design/tools/geo.py` | `load(dir)` gives `(mats, chunks)`, `save(dir, mats, chunks)` |
| `virtual-walk/design/tools/comps.py` | `python3 comps.py <dir> x0,x1,y0,y1,z0,z1 [key filter]` lists connected parts with bounding boxes |
| `airtight.py`, `audit_*.py`, `overlap_chk.py` | AC seal check, floating-item, guardrail-gap and clash audits |

### geo format
- `geo.json`: `{mats:{key:{color,rough,metal,glass,emit,names}}, chunks:[{k,p,n,i,c,b,mn,ex,(t,tn)}]}`.
- Vertices are uint16, quantized in the box `mn..mn+ex`. Indices are u16, or u32 when `b=1`. `t`/`tn` hold instance offsets (foliage).
- The material key is `layer#(r, g, b)|rough|metal|glass|emit`.
  - Layers: roof, structure, upper, wall, ceiling, duct, climb, interior, services, outside, site.
  - Steel structure key: `structure#(0.1, 0.025, 0.025)|0.75|0|0|0`. Red steel (front L2, rails): `interior#(0.25, 0.025, 0.025)|0.75|0|0|0`.
- Coordinates are in metres, z-up (Blender). The viewer uses three.js `(x, z, -y)`.

## Coordinate system and levels
- x runs from the front facade (x = -4.99, street side, west) to the rear wall (x ≈ 17.0, east).
- y runs along the building. End walls are at y = 67.58 (climbing / south) and y = 117.63 (Edge / north).

| Level | Value |
|---|---|
| Street | +0.2 |
| Ground floor | +1.0 |
| Front L2 terraces (by y) | 66.1–74.9 +3.4 · 74.9–77.9 +3.6 · 77.9–82.4 +3.8 · 82.4–85.4 +4.0 · 85.4–100.62 +4.2 · 100.62–103.62 +4.0 · 103.62–108.12 +3.8 · 108.12–111.12 +3.6 · 111.12–119.1 +3.4 |
| L2 bouldering deck | +6.30 (slab 6.0–6.3, x -1.45–12.26, y 69.54–74.15) |
| Co-working mezzanine | +4.2 |
| WC block / Edge rooms | +3.6 |

## Main building frame (existing, from the model)
- Portal frames on grid y = 67.75, 74.65, 81.55, 88.45, 97.45, 104.05, 110.65, 117.25.
- Columns are H300-class at x = -4.84 (front) and x = 16.86 (rear). Span is about 21.7 m.
  - Climbing zone (y 67.75–88.45): columns to +15.0.
  - Low zone (y 97.45–117.25): columns to +7.0.
- Gable rafters: ridge at x = 6.0, 5° pitch. Rafter underside z = 7.53 - |x-6|·0.0888 on the low zone frames.
- The 9 m bay between 88.45 and 97.45 is the entrance / lobby.

## Front L2 (new steel mezzanine along the facade, designed in this model)
- Plan:
  - The red ribbon zig-zag edge is defined by `PLAN` in build_model.py (y, x_west, x_east). The inner edge runs from x -1.99 to x -0.09.
  - Inside the end walls the deck runs out to the facade line (x -4.99).
  - Wings overhang 1.5 m past both end walls, full width to x -4.99.
- Deck: finish + 12 mm plate, edge beams 100×200, joists 80×150 at ≤1.2 m, riser plates at the terrace steps.
- Supports:
  - Outer side: the building's own front columns.
  - Inner side: 150×150 columns on the building grid.
  - At the entrance bay: 2 columns on the glass line (x -1.85, y 91.0 and 95.0). The inner columns at y 91/95 were removed.
  - Cross beams 150×300 on every grid line, from the facade to the inner column.
- Fascia: 6 mm plate on the outer face only, z = und(y)+0.35 to und(y)+0.80, parallel to the original sloped soffit.
- Guards: 1.1 m on the front L2. L2 bouldering guards are 0.84 m to match the original.
- Barriers and partitions:
  - Full-height barrier at y 88.4 (central zone | climbing side).
  - Glass partition with a double door at y 97.56 (central | Edge side), with gypsum above it up to the rafter underside.
- AC: the front L2 is sealed. Glass runs up to the deck plate and glass sits behind the courtyard screens (airtight.py reports SEALED).

## Stairs
- Scissor stair inside the glass line. Climbing floor +1.0 up to a shared landing +3.8 at y 77.66–78.56. From the landing, the upper flight goes to the L2 bouldering edge (+6.3, y 74.15).
  - Lower flight: x -0.45–0.5.
  - Upper flight: x -1.45 to -0.5.
- Central spiral: centre (1.31, 95.38), R 1.4, 220° clockwise, +1.0 to +4.2. It arrives at the walkway (x -0.09–2.09, y 95.5–97.53, +4.2).

## Open items for the steel design
- None of the member sizes above are engineered. They are placeholders for look and coordination only.
- Pre-existing issues the audits flagged and left alone:
  - One WC grab bar floats at y 92.5.
  - Small rower parts are flagged (audit false positives).

## mz20 (30 Nov 2026)
Surf: "the red part must be climbing wall too, it looks like structure". Climbing panels painted B07 Copper Blaze in the design were in the structure layer (same key as the steel), with no holds. build_model.py now moves them to the climbing layer as CW_red and adds holds (about 2.5 per m2, seed 20): under the L2 bouldering deck (x 0.27..9.63, y 69.2..71.3), the east tall wall (x 14.67..15.38, y 69.3..77.3, z 2.6..12.2), the corner piece (x -1.45..0.92, y 68.7..69.5), plus the boulder plinth faces (no holds). 44 triangles moved, 75 holds added. Walk mode and 360 renders are NOT regenerated yet (still mz19 geometry).

## mz21 (30 Nov 2026)
Surf: "the white strips are climbing wall too". Strips painted B03 Apricot Glow sat in the interior layer under the "Dark Gray" key. Same build_model.py section now also moves them (5 parts: corner, under-deck wall, wall above the L2 bouldering deck, east tall wall) to CW_white. Totals: 44 tris to CW_red, 32 tris to CW_white, 121 holds added (new holds keep 0.35 m from existing ones). Walk mode and 360 renders still on mz19 geometry.

## mz22 (30 Nov 2026)
Surf: "why leave strips? the whole wall must be climbing wall". The painted strips were in the climbing layer but had no or few holds. build_model.py now tops up holds on every exposed climbing face (walls and overhangs; flat tops, soffits and faces hidden behind other panels skipped) to at least 4 holds per m2, spacing >= 0.30 m: 566 design holds + 121 (mz20/21) + 1,404 new. Walk mode and 360 renders still on mz19 geometry.

## mz23 (30 Nov 2026)
Surf's reference photo (real gym): paint in big diagonal bands across the panels, dense holds. build_model.py replaces the mz22 top-up:
- all old holds removed; every climbing panel face repainted by band: s = z + 0.5*(x + y - 69), period 11 m: white 0-4.6, red 4.6-7.0 (CW_band_red 0.6,0.03,0.03), coral 7.0-7.6, black 7.6-8.0, white 8.0-11. Faces are split along the band lines.
- 4,112 holds (rounded, 3 size classes: 55% 3-7 cm radius, 35% 7-12 cm, 10% 12-20 cm) at 7 per m2 on every exposed climbing face; 65 triangular volumes. Colour mix: orange 28%, purple 20%, grey 12%, blue 13%, black 8%, green 7%, others.
- outward side of a face = side with more free space (fixes the boulder, which got no holds at first). Faces hidden behind another panel (<1 m free both ways) are skipped.

## mz24 (30 Nov 2026)
Surf: "why does it go through here, the climbing wall must all connect". The wall above the L2 bouldering deck had an open diagonal strip (already missing in design/base): about 13 m long, x -1.45..12.25, y 69.1..70.5, z 6.7..10.0, between the panel edges listed in GAP_U / GAP_L in build_model.py. It is now closed with CW_white faces (zipper triangulation on the neighbouring panels' vertices), then painted and given holds like the rest. Open-edge check of all climbing panels (boundary edges not covered by a collinear edge): 0 left.

## Two plans (5 Dec 2026)
Surf: the front-L2 design is too expensive; go back to the version before the front L2, kept as an extra ECONOMY plan, and keep the front-L2 plan in case it is needed.
- ECONOMY (default on the model page, `/model/` or `/model/?plan=eco`): `model/eco/` = design/base (the model of commit 1f2e6e9, before the front-L2 redesign: original red ribbon, no front mezzanine, original climbing-zone spiral to the L2 bouldering deck) + the climbing-wall finish of mz20..mz24. Built by `design/tools/build_eco.py`; walk colliders `model/eco/walk.json` from walk-tools/mkwalk_m.py. Cache tag `eco1`.
- FULL (`/model/?plan=full`): `model/` = mz24, unchanged, still built by build_model.py (output byte-identical after the refactor).
- The climbing-wall steps now live in `design/tools/climbwall.py` (`apply(mats,C)`), shared by both builds.
- Not done for the economy plan: walk mode / 360 renders (root site), the iso Colour Studio page (still loads the full model), steel BIM and BOQ (structure/ was designed on the front-L2 model).

## Economy plan eco2 (5 Dec 2026)
Surf: keep the economy plan, cheapest materials possible; the front ribbon (walkway panel) = steel frame with painted gypsum board on top.
`design/tools/ribbon_eco.py` (called by build_eco.py): the 0.4 m solid red ribbon becomes
- 12 mm gypsum board, painted red, on the old top surface (106 m2), key GYP_board_painted_red;
- perimeter edge member 150 mm deep (old side faces cut down), structure layer;
- 44 cross joists 50x100 @ 1.2 m under the board; no bottom skin (frame exposed from below);
- 66 vertices of posts/items that met the old underside raised to the new frame underside.
The old climbing-zone spiral inside the ribbon box is left untouched. Cache tag eco2.

## Economy plan eco3 (5 Dec 2026)
Cladding per Surf: walls BlueScope COLORBOND white 0.47 mm, parapets / gable infill above the roof line BlueScope ZINCALUME 0.42 mm (`envelope_eco.py`, split along the roof line). Glass and internal wall spec in `design/ECO_SPEC.md` (thinnest safe tempered glass; every internal wall except toilets / wash rooms is metal stud + gypsum). Cache tag eco3.

## Construction audit eco6 (6 Dec 2026)
Audit of the economy model for real-construction faults (AC leaks, missing ceiling, overlaps, floating members).
Tools: `airtight.py` (AC envelope), `audit_support.py` (new: every part must reach the ground through touching parts, exact second pass), `structure/tools/clash_final.py`.
- AC envelope: SEALED. Eco plan has no suspended ceilings (gypsum ribbon bulkhead closed in eco5).
- Floating items fixed by `services_eco.py`: 19 pendant LEDs, 5 suspended AC units, lobby track lights, 11 WC bars. M10 galv rods to rafter flanges or 41x41 strut across two purlins; WC bars on wall brackets. Remaining "unsupported" = 75 fridge display stock (FF&E, not built).
- Clashes fixed by `fitout_eco.py` and structure layout:
  - rear climbing face moved forward to x 16.38 (column B inner flange - 70 mm), returns stop at the girt inner face 16.77, holds follow;
  - ledge and foot of the wall above the deck raised to +6.18 over the H300 deck joists (top 6.16), lip holds follow; holds on steel removed;
  - Edge rack run shifted -0.374 m clear of column B/7;
  - mezz west edge beam CMW 6.76 -> 6.81 (flush with the WC box wall), N-S deck bracing x -1.40 -> -1.30 (clear of the west panel).
- clash_final 49 -> 29. Remaining accepted as modelling tolerance (0.1 m solid arch walls vs columns/girts/glass, slab vs mezz beams, one joist end at the ledge slope): trim on site.
- Frame UR max 0.949 after resizing. Cache tag eco6.

## Mezz + spiral re-design eco7 (6 Dec 2026)
Surf: mezz beams too big; add columns where the walls are; spirals with plate / tube instead of H; check spiral levels.
- Co-working mezz +4.2 (`structure/tools/layout_eco.py` ECO_MEZZ, `sizing.py` cm_eco): E-W beams on grid 4, WC wall y 91.67,
  shower wall y 94.85, grid 5; 16 SHS100x100x4.5 columns inside the 100 mm walls (x 8.56 / 10.66 partitions, x 12.57 / 14.49 /
  16.30 on the WC / shower / grid 4 walls); N-S joists H200x100 span <= 3.22 m (fn 16 Hz). Beams: cantilever 1.75 m to the
  lobby edge + back span CM_K H244x175 (lines with the bridge ends) / CM_K1 H300x150, the rest CM_E H200x100 (= joist depth),
  grid 5 5.8 m span CM_N H250x125. Mezz steel 5.1 t -> 2.7 t. Columns on 1-pile caps (fdn.py).
- Spirals: tread arms RHS150x50x2.3 (was H150x75), n risers / n-1 treads, arm top = tread - 6 mm (the top arm stood 45 mm
  above the mezz floor), SP1 column top at the top tread (was 50 mm above the deck). Stair arms 810 -> 400 kg.
- Castellated / cellular / truss: not used, spans <= 3.2 m except grid 5 (5.8 m, H250).
- Members 57.5 t -> 54.6 t. Trade-off: 16 more pile caps and more connection plates offset most of the steel saving.
- Walls under the mezz beams stop at the beam underside (fitout_eco step 5). Cache tag eco7.

## Cheapest steel by family eco8 (6 Dec 2026)
Surf gave rough per-kg rates for rolled H, plate (+ fab) and box / tube and asked for the cheapest option.
- Rates live only in `structure/out_eco/INTERNAL/steel_rates.json` (git-ignored). Without that file eco sizing falls back
  to the lightest section, so a fresh clone does not reproduce eco8 sizes.
- `sizing.py` (eco only): `pick` ranks candidates by kg/m x family rate; frame pairs too. Small welded I (BH h 150-500,
  b 100-200, tw 4.5 / 6, tf 6-12, compact flanges, web h/tw <= 1.10 sqrt(kv E/Fy) so no shear buckling) join every
  rolled-H pick. Result: floor, deck, wind-post and bridge beams turn to BH (rolled H was dearer per metre).
  Depths held where the architecture sits tight: gable wind posts <= 250, deck joists <= 300 and b <= 150, deck girder
  <= 400, deck south beam <= 250. Stair stringers stay H / BH (no cold-formed C).
- Mezz column count study (members + plates + piles / caps, BOQ unit rates): 4 columns (old two-pile scheme) vs
  16 columns (eco7) vs 10 columns. 10 columns cheapest: columns only in the x 8.56 / 10.66 partitions and the east end
  x 16.30 of the WC and shower walls; the x 12.57 / 14.49 columns are dropped (one pile each cost more than the
  deeper 5.6 m beam). CM_E BH400x150, CM_K BH400x125, CM_K1 BH325x125, CM_N BH300x125, CM_J BH225x100,
  CM_CS SHS100x100x6 (Nu 214 kN, UR 0.84).
- Members 53.6 t, BOM incl. plates 56.6 t. UR max 0.949. Steel vs steel clashes 0; final clash 27 arch items, all
  pre-existing coordination items. Airtight sealed. Cache tag eco8.

## Guards shown in the eco model eco9 (7 Dec 2026)
Surf: the mezz edge guard was missing on the site. Cause: `steel_eco.py` removes the schematic arch steel on the mezz /
deck / bridge lines and added only the structural systems, not the MISC guards, so the mezz west edge, walkway south edge
and deck edges had no guard in the eco model since the lean steel. The rail audit missed it (no seed on the upper floors).
- `layout.py` guard_run (eco only): + bottom rail CHS48.6 100 mm above the floor + RB16 infill bars @ <= 110 mm (clear
  < 100 mm), welded to the rails. `sizing.py` MISC_HI check (0.22 kN infill load, UR 0.58).
- `steel_eco.py` adds every MISC member with 'guard' in its role (posts, rails, infill).
- `audit_rail.py` seeds on the mezz, walkway and deck floors: no gap on those floors.
- BOQ eco: railing priced once, per metre (05.25 mezz + walkway, 05.26 deck) from the guard run lengths; guard steel no
  longer also counted by kg in 05.67 (all plans). Cache tag eco9.

## Every guard structural, eco10 (7 Dec 2026)
Surf (steel view): guards still missing. Cause: the eco9 structural guards covered only the mezz west edge, walkway south
edge, deck west edge and 1.8 m of the deck north edge; the other guards were the architect's (design/base) only, not
calculated and invisible in the structure view. Audit: every arch baluster in model/eco not standing on a structural guard
line, grouped into lines, each line checked for a real drop edge (floor probe both sides).
- Deck: north guard full length x 0.58 -> 12.10 + x -1.35 -> -0.62, east guard x 12.10 y 70.50 -> 74.05 (0.84 like the
  arch). The eco9 north run x -0.48 -> 1.32 stood across the SP1 arrival and blocked the stair: removed.
- SP1 head landing (arch plate x -0.58..0.63, y 74.15..75.50, +6.3, had no steel): 3 bearers SP_LND (A chord edge
  cantilever from the column, B column -> deck girder, C deck girder -> A tip), column top raised to +6.18; guards on the
  east edge and the chord edge.
- Mezz: the model/eco slab runs to x 6.22 but the edge joist was at x 6.81 (0.5 m of slab on nothing). Edge joist moved to
  x 6.27 (CMW eco), beam cantilevers 2.29 m (CM_K / CM_K1 resized). Guards: west edge x 6.27, south edge on the grid 4 beam
  (open to the ground floor), walkway west end beside the SP2 arrival.
- WC block roof north of grid 5 (existing concrete slab +4.08, open to the mezz): guards west + north, posts anchored to
  the slab.
- `steel_eco.py` removes arch guard bars / rails that stand on a structural guard line (no double rails in the walk model).
- BOQ eco 05.25 / 05.26 from the new run lengths. Cache tag eco10.

## Ribbon step frame, eco11 (7 Dec 2026)
Surf: the Edge-side ribbon (+3.6) and the central ribbon (+4.2) frames did not connect. At the y 95.5 step the upper edge
members ended as cantilevers from the 92.95 cross beam and the lower ones as cantilevers from the grid 5 bracket, 0.6 m
apart with only the two trimmers. Added a vertical step riser RHS150x75 at each edge (outer / inner), welded rigid to the
upper and lower edge members: one kinked edge beam 92.95 -> 97.45 (4.5 m, inside the 6.9 m RIB_E check). Gypsum box at the
step was already closed. Cache tag eco11.
(Superseded by eco12: the step was not real, see below.)

## Co-working AC head wall, open ribbon top, ribbon frame level, eco12 (8 Dec 2026)
- Surf: close the space above the grid 5 glass (co-working +4.2, AC) with gypsum, not glass. `fitout_eco.py` step 6: C75 @600
  + 12 mm gypsum both faces on the glass line (y 97.565-97.665), glass head +6.30 to the roof sheet underside, x -0.09..16.91,
  cut around the bay 5-6 purlins and the eave strut (sealed there). 23.76 m2. airtight.py: SEALED.
- Surf: no top board on the front ribbon inside the building, frame exposed from above; underside + 0.6 m sides stay, the two
  outdoor ends keep their top. `ribbon_eco.py`: gypsum 231.2 -> 191.9 m2. The box is capped on the gable wall lines
  (`fitout_eco.py` step 7, y 68.15 / 117.0, 2.35 m2) so no air runs along the open box to the outdoor ends.
- Ribbon frame now drawn in the model (`steel_eco.py` ADD 'RIB').
- Bug found: north of y 95.5 `RIB_TOP` (layout_eco.py) had followed the box underside (flipped faces in design/base), so
  the frame hung 150 mm under the ribbon there and a false 0.6 m step sat at y 95.5. The box runs level through y 95.5
  (underside +3.6, top +4.2). RIB_TOP fixed to the box top, the eco11 step trimmers / risers removed (1187 members).
- Edge-side glass line (x -1.96) ran up into the box where its underside drops; glass head now stops at the underside.
- Grid 5 glass door (co-working -> WC roof terrace) is a walk opening (`mkwalk_m.py`, PLAN=eco). walk.json regenerated
  (last was eco2): terrace reachable.
- Cladding: some walls show ribs (original corrugated geometry: courtyard sides, corner strips), the converted
  COLORBOND faces are flat. Same sheet; BOQ uses the measured flat area once.
- Clash 25 (was 27), UR max 0.949, support audit unchanged. Cache tag eco12.

## AC head wall to the facade, open soffit top, eco13 (8 Dec 2026)
- Surf: close the gap beside the glass so AC does not leak, and leave the top of the white front soffit open.
- Head wall (`fitout_eco.py` step 6) now runs west past the Edge-side glass line to the facade soffit (x -4.89): outline
  soffit +4.20 -> glass line -> ribbon underside +3.60 -> glass head +6.30 -> roof sheet underside. Steel cut out with
  shapely. 35.03 m2 (was 23.76). zone check co-working | Edge above +4.35: SEPARATED.
- The white soffit (Material3, COLORBOND 0.47) was always a single exterior sheet, no top board. Its back framing is now
  drawn: GALV C-line runners @1.2 m (step 8, 38 pieces, clipped where they meet steel).
- BOQ: soffit sheet 134.7 m2 added as 07.71 (was missing); head wall item 09 uses 35.03 m2.
- Clash 25 (same as eco12), airtight SEALED, support audit unchanged (75), terrace reachable, UR max 0.949. Cache tag eco13.

## Soffit back colour, eco14 (8 Dec 2026)
- Surf asked to drop the white front soffit inside the building. Checked: the whole soffit lies outside the glass line
  (x -4.99..-1.9, glass at x -2.0); it is the exterior underside of the overhang over the front walkway and closes the
  envelope, so it stays. Its back, seen from inside above +4.2, read as a white ceiling.
- `fitout_eco.py` step 8: the back of the sheet is drawn in the COLORBOND backer grey (faces copied 1 mm up, facing up,
  layer wall), split fine with pieces touching steel dropped (sheet notched there). Street side stays white. No BOQ
  change. Clash 25, airtight SEALED, SEPARATED, support 75 unchanged, terrace reachable. Cache tag eco14.
