# BOQ take-off for model mz19

Quantities of the mz19 additions are taken from the same code that builds the model, so they cannot drift from the geometry.

| Step | Script | Output |
|---|---|---|
| 1 | `python3 trace_build.py` | runs `design/tools/build_model.py` unchanged (SRC = `design/base`) and logs every item it creates to `trace.json` (not in git, about 1 MB). Check: `/tmp/boq_chk/geo.bin` must equal `model/geo.bin` |
| 2 | `python3 takeoff.py` | `takeoff.json`: front L2 floor area by zone, fascia plate, guard lengths, glass, gypsum, stairs, downlights, front L2 furniture, treadmills |

Steel weights come from `structure/out/ActiveSpace_Steel_BOM.xlsx` (77.69 t, 28 Nov 2026), grouped by `System` and member prefix.

The priced BOQ: `boq_mz19.py` (28 Nov BOQ + steel BOM + takeoff.json -> `boq_mz19.json`) and `mkxlsx_mz19.py` (-> `ActiveSpace_BOQ_mz19.xlsx`). Prices are on hold until the walk-mode review is done (29 Nov 2026).

## Cross-checks (29 Nov 2026)
- Guard length from the model 80.4 m; BOM top rail CHS48.6 81.5 m.
- Fascia plate from the model 1,123 kg; BOM PL6x450 1,124 kg.
- Downlights 56 = 38 under the front L2 + 18 under the L2 bouldering slab.
