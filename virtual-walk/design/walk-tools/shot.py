import sys,subprocess,time,os
from playwright.sync_api import sync_playwright
d,out,cmds=sys.argv[1],sys.argv[2],sys.argv[3].split('|')
srv=subprocess.Popen(['python3','-m','http.server','8765','-d',d],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
time.sleep(1)
try:
  with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-gl=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
    pg=b.new_page(viewport={'width':1400,'height':900})
    pg.goto('http://localhost:8765/index.html'); pg.wait_for_function("document.getElementById('status').textContent===''",timeout=240000)
    for i,c in enumerate(cmds):
      pg.evaluate(c); time.sleep(4); pg.screenshot(path=out.replace('.jpg',f'_{i}.jpg'),type='jpeg',quality=80)
    b.close()
finally: srv.kill()
