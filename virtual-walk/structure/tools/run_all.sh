#!/bin/bash
# full structure pipeline: layout -> sizing -> layout -> report -> connections -> assemblies -> clash -> drawings
set -e
cd "$(dirname "$0")"
LOG=../out/run_log.txt; : > $LOG
python3 layout.py >> $LOG
python3 sizing.py >> $LOG
python3 layout.py >> $LOG
python3 p3_report.py >> $LOG
python3 connections.py >> $LOG
python3 assemble.py >> $LOG
python3 clash.py >> $LOG
PH=p3 python3 p2_drawings.py >> $LOG
grep -E "^TOTAL|^frame|^\{|URmax|^assemblies|^part marks|clash groups" $LOG
python3 assemble.py >> $LOG
python3 ncgen.py >> $LOG
python3 bom.py >> $LOG
python3 shopdwg.py >> $LOG 2>&1
python3 export_ifc.py >> $LOG
python3 dxf3d.py >> $LOG
python3 clash_final.py > ../out/clash_final_log.txt 2>&1
grep -E "^assemblies|^nc1|^saved|^pdf|^ifc|^dxf" $LOG; head -1 ../out/clash_final_log.txt
python3 deliver.py >> $LOG && tail -2 $LOG
python3 export_dae.py >> $LOG
[ -f ../out/INTERNAL/rates_S2000.csv ] && python3 cost.py >> $LOG || echo "cost.py skipped: no out/INTERNAL/rates_S2000.csv" >> $LOG
