import sys,subprocess,time
from playwright.sync_api import sync_playwright
d,out,cmds=sys.argv[1],sys.argv[2],sys.argv[3].split('|')
cmds=[open(c[1:]).read() if c.startswith('@') else c for c in cmds]
srv=subprocess.Popen(['python3','-m','http.server','8766','-d',d],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
try:
  with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-gl=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
    pg=b.new_page(viewport={'width':1280,'height':800}); errs=[]
    pg.on('console',lambda m: errs.append(m.text) if m.type in('error','warning') else None); pg.on('pageerror',lambda e: errs.append(str(e)))
    pg.goto('http://localhost:8766/index.html'); pg.wait_for_function("window.__walk&&window.__walk.player",timeout=300000); time.sleep(8)
    for i,c in enumerate(cmds):
      r=pg.evaluate(c); print(i,r); time.sleep(5); pg.screenshot(path=out.replace('.jpg',f'_{i}.jpg'),type='jpeg',quality=80,timeout=240000)
    print('ERR',errs[:5]); b.close()
finally: srv.kill()
