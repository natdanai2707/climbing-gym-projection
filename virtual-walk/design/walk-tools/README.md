# Walk mode pipeline (virtual-walk/, the 360° panoramas, lightmaps)

These are the scripts used to build the current walk mode at https://hdy-active-space.vercel.app/ (walk) and its 360° spots. They were written in a scratch folder (`/home/claude/work`); several have that path hard-coded. Copy them into one working folder and fix the paths before running.

The walk mode is **still on the old design** (before the front L2 mezzanine work). The model page (`virtual-walk/model/`, mz19) is the source of truth.

## Live walk files (virtual-walk/)
| File | What |
|---|---|
| `index.html` | loads `pano.js?v=2`, `app.js?v=lm1` |
| `app.js` | three.js walk viewer. Loads `geo.glb?v=lm1`, the lightmaps `lm0.jpg` / `lm1.jpg` (uv channel 1, MeshBasicMaterial, `lightMapIntensity = π/scale`, day only) and `walk.json` (floors + collision). Renderer: ACES (toneMapping 4), exposure 1.2. Procedural items (plants, holds, gym kit, shop) are generated in JS |
| `geo.glb` | geometry packed in `extras.hdyPack` (chunks with the same p/n/i/c/b/mn/ex quantization as model `geo.json`, keys without the `layer#` prefix). `glb.load()` reads it |
| `walk.json` | `{walk:[[x0,x1,z0,z1,h]], col:[[x0,x1,z0,z1,a,b]]}` in three.js coords (x, -y) |
| `pano.js`, `pano/<spot>/{px,nx,py,ny,pz,nz}.jpg` | cube-map 360° viewer, 11 spots, 1280 px faces |

## Steps
1. **Geometry → walk glb.** `walkconv.py` maps walk chunks ↔ model layers (KD match on triangle centroids per material key). To move the walk to mz19, write the model chunks (all layers except roof/duct/services where the walk hides them) into a new hdyPack glb with the same chunk format, and keep the walk's procedural extras.
2. **Collision.** `walkgen.py` (`gen(C)`: floors per 0.1 m cell + vertical intervals) → `mkwalk.py` (walk) or `mkwalk_m.py` (model) → `walk.json`. Door openings are clipped via the `DOORS` list. `virtual_doors.json` is for the AC seal check only.
3. **Procedural items for Blender.** `exp3.js` / `exp3.py` export the live walk scene's JS-generated items (with foliage blade reconstruction from the iA/iB/iC instance attributes) to `proc_full.json`. That file is 124 MB and is not in git, so regenerate it from the live page.
4. **Panoramas.**
   - `blscene.py` builds `pano/scene.blend` with:
     - a 3 mm per-face normal offset, against self-shadowing of coincident faces
     - the `proc_full.json` items
     - a Nishita sky with sun disc, strength 0.05, and no sun lamp
   - `blcube.py` renders the 6 cube faces per spot. Run it through `runcube.sh`; the spots are in `spots.json`.
   - `blrender.py` renders an equirect image with auto exposure (median 0.42 with a clipping guard).
   - All of these use the `bpy` module from `python3 -c exec(...)`.
5. **Lightmaps.** Run the scripts in this order (`runbake.sh` chains steps b to e):
   1. `unwrap.py`: custom 26-direction box unwrap, 2 pages of 2048, about 7.8 cm per texel
   2. `bake_prep.py`: makes the faces point the right way by 7-sample voting
   3. `bake_run.py -- 64 2048`: diffuse direct + indirect bake
   4. `lmdenoise.py`: OIDN through the compositor (Blender 5 `scene.compositing_node_group`)
   5. `bake_export.py`: writes `lm0.jpg` / `lm1.jpg` and the glb with uv1, using an sRGB 0.82 power lift
   6. `patch_lm.py <app.js> <LMI>`: patches `app.js`
6. **Screenshots / tests.**
   - `wshot.py` takes walk screenshots. Its Playwright commands are split by `|`, so don't use `||` in the JS.
   - `shot.py` takes model screenshots.

## Pending fix (found, not deployed)
Walk mode looks too dark. The fix is Neutral tone mapping (toneMapping 7) plus an AmbientLight of about 1.0 for the procedural items in day mode.

## mz19 update run (29 Nov 2026), deployed
Work folder `/home/claude/work` (scripts keep that path). Order used:
1. `mkgeo.py`: `model/` (mz19) + real steel from `structure/out/layout.json` and `connections.json` (meshes via `structure/tools/export_dae.py` helpers) -> `mz19s/` (model format, used as `out_w`) and `walk_geo.glb`. Placeholder steel that lies along a real member is removed; stairs, guard rails, glass frames and the fascia stay architectural. 562 members + 1,046 plates.
2. `mkwalk_m.py mz19s walk_m.json`, then merge the old `lights`, updated `picks` and the new `spiral` (cx 1.31, cy 95.38, RI 0.09, R 1.4, sweep 220, aEnd 180) -> `walk.json`. `walktest.py` walks every stair and door with the engine's rules.
3. `/tmp/sig.json` = `[n, x, z, -y]` of the first vertex of every glb chunk; `exp3.py` -> `proc_full.json`; `blscene.py`; `unwrap.py 2048 2`; `bake_prep.py`; `runbake.sh` (34 min on 2 cores, LMSCALE 0.4346 -> lightMapIntensity 7.228).
4. `patch_mz19.py <src> <dst> <version>`: Neutral tone mapping, day-mode AmbientLight 1.0, lightmap intensity, cache-bust.
5. `runcube.sh` with 13 spots in `spots.json` (about 10 min per spot); add the 2 new spots to `pano.js`.

Findings of the walk test that come from the mz19 model itself: room door at (8.55, 90.15) is blocked; the opening from the scissor-stair landing to the front L2 is 0.61 m; the Edge front door (y 111.3) opens onto a 0.8 m drop to street level; the front L2 aisle between stools and chairs is 0.77 m.

Deployed 29 Nov 2026: commit f3dbe9a, Vercel deployment dpl_HFyehWrUhz5GQRpp21vPw9KFAPYt (production, READY, alias hdy-active-space.vercel.app), cache-bust mz19a. Pushing to virtual-walk does not auto-deploy; create the deployment from the commit. Next deploy must use a new cache-bust value.

## Light and sharpness round (29-30 Nov 2026), deployed 30 Nov (cache-bust mz19b)

Surf: too dark under the front L2 and under the L2 bouldering, 360 images not sharp, then "front must be bright, climbing walls must be bright, add lights", then "entrance door still dark, add more".

1. `downlights.json`: positions of the mz19 emissive fixtures (they had no light source).
2. `lights_plan.py` -> `lights2.json`: 21 wall-wash floods on drop rods, 16 up/down wall lights on the front columns; entrance and lobby downlights added by hand in the same file.
3. `addlights2.py <in.blend> <out.blend> 1000 300 2.0 500 200`: adds all sources and fixture boxes to the render scene and the bake scene, writes `fixtures2.json`.
4. `fixflip.py`, `fixflip2.py`: flip faces that baked black because the model winding points into a cavity (run on `pano/bake.blend` after a first bake).
5. Bake with `runbake.sh`, then `bake_export2.py` (highlight shoulder, walk mode has a fixed exposure). `lightMapIntensity = pi / LMSCALE`.
6. `addfix_glb.py <geo_lm.glb> <site/geo.glb>`: appends the fixture boxes to the walk model.
7. 360 renders: `cube_dev.py` in a background Blender on Surf's laptop (`D:\PR HDY\Blender\walk360`, `blender -b scene4.blend -P cube_dev.py -- 2048 12 <spots> out4 0.5`), 2048 px faces, exposure target 0.50. `blcube2.py` is the workspace version for low-res tests (env SCENE, OUT, TARGET).

The new fixtures are not in `model/` (build_model.py) and not in the BOQ yet. List: Project doc `claude/lighting-fixtures-added.md`.
