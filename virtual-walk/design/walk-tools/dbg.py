import subprocess,time,sys
from playwright.sync_api import sync_playwright
srv=subprocess.Popen(['python3','-m','http.server','8776','-d',sys.argv[1]],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
try:
  with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-gl=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
    pg=b.new_page(viewport={'width':400,'height':300}); errs=[]
    pg.on('console',lambda m: errs.append(m.type+': '+m.text[:300]) if m.type in('error',) else None); pg.on('pageerror',lambda e: errs.append('PAGEERR '+str(e)[:600]))
    pg.on('requestfailed',lambda r: errs.append('REQFAIL '+r.url[-60:]))
    pg.goto('http://localhost:8776/index.html'); t=time.time(); ok=False
    while time.time()-t<int(sys.argv[2]):
        time.sleep(5)
        if pg.evaluate("!!(window.__walk&&window.__walk.player)"): ok=True; break
    print('ready',ok,round(time.time()-t),errs[:6]); b.close()
finally: srv.kill()
