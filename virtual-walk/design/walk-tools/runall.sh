#!/bin/bash
cd /home/claude/work
python3 -c "
import json;S=json.load(open('spots.json'))
for s in S: print(s[0],s[2],s[3],s[4])" | while read n x y z; do
  if [ -f pano/$n.jpg ]; then continue; fi
  python3 -c "import sys;sys.argv=['x','--','$n','$x','$y','$z','2048','24'];exec(open('blrender.py').read())" 2>&1 | grep -E "RENDERED|Error" >> pano/log.txt
done
echo ALLDONE >> pano/log.txt
