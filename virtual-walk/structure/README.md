# Active Space Hat Yai: steel structure

Phase status (28 Nov 2026)

| Phase | Status | Output |
|---|---|---|
| 1 Load + check | done | build_model.py reproduces `model/geo.bin` byte-identical (sha256 b2231fa9…a8158); grids match |
| 2 Layout | done (r1 reviewed) | `out/p2/*.png` |
| 3 Sizing | done (accepted, BD fn 6 Hz) | `out/sizes.json`, `out/calc.json`, `out/members_ur.csv`, `out/reactions.csv`, `out/p3/*.png`, `out/clash_P3-r1.csv` |
| 4 Connections | done | `out/connections.json` (connections, plates, bolts, welds, checks), `out/p4/*.png` |
| 5 Drawings + export | **for review** | `out/ActiveSpace_Steel_ShopDrawings_A3.pdf`, `out/dwg/*.dxf`, `out/ActiveSpace_Steel_3D.dxf`, `out/ActiveSpace_Steel.ifc`, `out/nc/*.nc1`, `out/ActiveSpace_Steel_BOM.xlsx`, `out/clash_final.csv` |

`model/` is not touched. All structure work lives here.

## Run

```
cd structure/tools
./run_all.sh     # everything below, in order (about 5 min); log in out/run_log.txt
```
| Step | Script | Output |
|---|---|---|
| layout | `layout.py` | `out/layout.json` (sections from `out/sizes.json`; `PRELIM=1` ignores it) |
| sizing | `sizing.py` | `out/sizes.json`, `out/calc.json` (AISC 360-16 LRFD, DAM frames, floors, vibration DG11) |
| report | `p3_report.py` | frame M envelopes `out/p3/`, `members_ur.csv`, `reactions.csv` |
| connections | `connections.py` | `out/connections.json` (DG1 bases, DG16 end plates, fin / end / cap plates, splices, gussets, cleats) |
| assemblies | `assemble.py` | `out/assemblies.json` (shop-weld hosts, assembly + part marks, holes) |
| CNC | `ncgen.py` | `out/nc/*.nc1` (DSTV) |
| BOM | `bom.py` | `out/ActiveSpace_Steel_BOM.xlsx` |
| drawings | `shopdwg.py` | `out/ActiveSpace_Steel_ShopDrawings_A3.pdf`, `out/dwg/*.dxf` |
| IFC / DXF / SketchUp | `export_ifc.py`, `dxf3d.py`, `export_dae.py` | `out/ActiveSpace_Steel.ifc`, `out/ActiveSpace_Steel_3D.dxf`, `out/ActiveSpace_Steel_SketchUp*.dae` (steel only) and `out/ActiveSpace_Full_SketchUp.dae` (steel + full mz19 architecture, groups A01..A10) (Collada, Z up, metres, one group per piece) |
| clash | `clash.py`, `clash_final.py` | `out/clash_P3-r1.csv`, `out/clash_final.csv` |
| summary | `deliver.py` | `out/deliverables.json`, previews `out/p5/` |

Needs numpy, scipy, matplotlib, ezdxf, openpyxl, ifcopenshell; `pdftoppm` for previews. Viewer: serve `virtual-walk/` and open `/structure/viewer/`.

## Conventions
- Coordinates as mz19: metres, z-up, x front (street, -4.99) to rear (17.0), y along the building.
- Grids 1–8: y 67.75, 74.65, 81.55, 88.45, 97.45, 104.05, 110.65, 117.25. A x -4.84, B x 16.86, ridge x 6.0.
- Main columns sit flush with the outer cladding line (outer flange face x -4.98 / 17.00); grid lines stay as in architecture.
- Top of pedestal for main columns and wind posts -0.20 (base plates and anchors buried below the +0.20 street paving, P4 decision).
- Member record: `id` (mark), `pre` (C column, R rafter, HN haunch, WP wind post, P purlin, SR sag rod, ES eave strut, RB/VB roof/wall brace, ST strut, G girt, B beam, J joist, FP fascia plate, SS/SB/SC/TR stair parts, HP/HR guard post/rail, GF glass frame), `sys`, `asm`, `ph` (erection phase 1–6), `p0`/`p1` centroid line, `web` web direction, `sec`, `grade`, `L`, `kg`.
- Sections in phase 2 are PRELIMINARY. Phase 3 replaces them from calculation.

## Design basis (confirmed 28 Nov 2026)
- AISC 360-16 LRFD. SS400 hot-rolled, SM520 option for the +6.3 girder, cold-formed C to TIS 1228 SSC400 galvanised, rods SR24, HSFG F10T for moment joints, 8.8 secondary, anchors SS400.
- LL: gym / mezz / front L2 / stairs 5.0 kPa, guard 0.75 kN/m at +1.1, roof 0.30 kPa + 1.0 kN point on purlins.
- SDL: composite slab 120 mm 2.6 kPa, finishes + ceiling + services 1.0 kPa, roof sheet 0.15 kPa, duct zone 0.25 kPa.
- Wind มยผ. 1311-50: Songkhla group 4A, V50 25 m/s, TF 1.2, Iw 1.0 (verify table).
- Deflection L/360 LL, L/240 total, purlins L/180, climbing-zone drift H/200. Floor vibration AISC DG11, target fn ≥ 9 Hz for the bouldering deck.
- Climbing wall loads (proposal, EN 12572-1/-2 basis, to confirm with the wall builder and device manuals): wall DL 0.50 kPa of wall face; protection point 8.0 kN per lane; top anchor 12.0 kN per lane; auto-belay 12.0 kN per device; climber 1.0 kN per lane; global case falls in 1 of 2 adjacent lanes.

## Phase 3 decisions applied
- Climbing wall loads as proposed; composite metal deck (120 mm) on all floors, joists at <= 2.3 m.
- Line A X-brace moved to bay 3-4 (bays 1-2 / 7-8 clash with the L2 facade counters); low-zone line A force goes along the +7.0 eave strut to node A/4. Bay 3-4 (A and B) uses CHS X (tension + compression).
- Mezz columns moved to x 8.15 / 11.60 on grids 4 and 5 (clear of counter and WC partitions); primary beams cantilever 1.39 m to the slab edge.
- +4.2 slab south of grid 4 is a room roof: no steel. Edge/WC roof +3.6: light-weight wall system, not steel scope.
- Girts inset between column flanges (cladding sits on the column face).
- Bouldering deck girder: 9 Hz target needs 2 columns in the fall zone; criterion set to fn >= 6 Hz + ap/g <= 1.5 % (DG11), girder H800x300.
