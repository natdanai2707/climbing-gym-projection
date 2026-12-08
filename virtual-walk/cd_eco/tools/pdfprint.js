// usage: node pdfprint.js jobs.json   jobs = [[html, pdf], ...]
const { chromium } = require('playwright');
(async () => {
  const jobs = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
  const b = await chromium.launch(); const pg = await b.newPage();
  for (const [h, pdf] of jobs) {
    await pg.goto('file://' + h); await pg.evaluate(() => document.fonts.ready); await pg.waitForTimeout(200);
    await pg.pdf({ path: pdf, width: '420mm', height: '297mm', printBackground: true, margin: { top: 0, bottom: 0, left: 0, right: 0 } });
  }
  await b.close();
})();
