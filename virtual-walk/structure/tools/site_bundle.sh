#!/bin/bash
# copy the viewer + data into a flat bundle for publishing (data/, arch/, img/); usage: site_bundle.sh <dest>
set -e
T="$(cd "$(dirname "$0")" && pwd)"; O="$T/../out"; DEST="${1:?destination}"
mkdir -p "$DEST/data" "$DEST/img" "$DEST/arch"
sed '1d' "$T/../viewer/index.html" > "$DEST/index.html"
cp "$O/layout.json" "$O/ur.json" "$O/calc.json" "$O/p3_summary.json" "$O/connections.json" "$O/deliverables.json" "$DEST/data/"
python3 - "$O/assemblies.json" "$DEST/data/assemblies.json" <<'E'
import json, sys
a = json.load(open(sys.argv[1]))
json.dump(dict(assemblies=[{k: v for k, v in x.items() if k != 'parts'} for x in a['assemblies']], amark=a['amark']), open(sys.argv[2], 'w'), separators=(',', ':'))
E
cp "$O/clash_P3-r1.json" "$DEST/data/clash.json"
cp "$O"/p3/*.png "$O"/p4/*.png "$O"/p5/*.png "$DEST/img/"
cp "$T/../../model/geo.json" "$DEST/arch/geo.json"; cp "$T/../../model/geo.bin" "$DEST/arch/geo.wasm"
cp "$O/ActiveSpace_Steel_ShopDrawings_A3.pdf" "$DEST/ShopDrawings_A3.pdf"
du -sh "$DEST"
