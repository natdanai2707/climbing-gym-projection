// typical connection close-ups from the local viewer (clash markers + architecture hidden), canvas only
const { chromium } = require('playwright');
(async () => {
  const out = process.argv[3];
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist'] });
  const p = await b.newPage({ viewport: { width: 1500, height: 1000 } });
  const NM = __dirname + '/npm/node_modules/three/';
  await p.route(/three\.min\.js$/, r => r.fulfill({ path: NM + 'build/three.min.js', contentType: 'text/javascript' }));
  await p.route(/OrbitControls\.js$/, r => r.fulfill({ path: NM + 'examples/js/controls/OrbitControls.js', contentType: 'text/javascript' }));
  await p.route(/fonts\.googleapis/, r => r.fulfill({ body: '', contentType: 'text/css' }));
  await p.goto(process.argv[2]);
  await p.waitForTimeout(9000);
  await p.evaluate(() => { for (const id of ['clash', 'arch']) { const e = document.getElementById(id); if (e.checked) e.click(); } });
  const views = [['Knee A/2', 'P4-01_knee'], ['ฐาน A/2', 'P4-02_base_fixed'], ['Apex 2', 'P4-03_apex'], ['Brace B3-4', 'P4-04_brace_gusset']];
  for (const [v, f] of views) {
    await p.evaluate(v => [...document.querySelectorAll('#views button')].find(b => b.textContent === v).click(), v);
    await p.waitForTimeout(1500);
    await (await p.$('.stage')).screenshot({ path: `${out}/${f}.png` });
  }
  await b.close();
})();
