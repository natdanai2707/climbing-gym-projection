import subprocess,time,json
from playwright.sync_api import sync_playwright
srv=subprocess.Popen(['python3','-m','http.server','8775','-d','wsite2'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
try:
  with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-gl=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
    pg=b.new_page(viewport={'width':400,'height':300}); pg.goto('http://localhost:8775/index.html')
    pg.wait_for_function("window.__walk&&window.__walk.player",timeout=300000); pg.evaluate("document.getElementById('enter').click()"); time.sleep(15)
    print(pg.evaluate(open('/tmp/exp3.js').read().replace('__SIG__',open('/tmp/sig.json').read())))
    n=pg.evaluate("__X.length"); out=[pg.evaluate(f"__X[{k}]") for k in range(n)]
    json.dump({'g':out,'t':pg.evaluate("__XT")},open('proc_full.json','w'))
    b.close()
finally: srv.kill()
