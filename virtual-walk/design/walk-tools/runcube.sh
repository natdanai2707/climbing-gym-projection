#!/bin/bash
cd /home/claude/work
python3 -c "import json;[print(s[0],s[2],s[3],s[4]) for s in json.load(open('spots.json'))]" | while read n x y z; do
  if [ -f cube/$n/ny.jpg ]; then continue; fi
  python3 -c "import sys;sys.argv=['x','--','$n','$x','$y','$z','1280','10'];exec(open('blcube.py').read())" 2>&1 | grep CUBE >> cube/log.txt
done
echo ALLDONE >> cube/log.txt
