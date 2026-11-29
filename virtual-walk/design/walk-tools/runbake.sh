#!/bin/bash
cd /home/claude/work
python3 bake_run.py -- 64 2048 2>&1 | grep BAKED >> pano/bake.log
for g in 0 1; do python3 -c "import sys;sys.argv=['x','--','/home/claude/work/pano/LM$g.exr','/home/claude/work/pano/LM${g}_dn.exr'];exec(open('lmdenoise.py').read())" 2>&1 | grep DENOISED >> pano/bake.log; done
python3 bake_export.py 2>&1 | grep -E "LMSCALE|GLB|Error" >> pano/bake.log
echo ALLDONE >> pano/bake.log
