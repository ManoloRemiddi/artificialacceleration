// Prints the visible text of one web page after its JavaScript ran. Used by pipeline/verify_offers.py.
const { launch } = require('./browser.js');
(async () => {
  const b = await launch();
  const p = await b.newPage({ userAgent: 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36 artificialacceleration.com price check' });
  try {
    await p.goto(process.argv[2], { timeout: 45000, waitUntil: 'domcontentloaded' });
    await p.waitForTimeout(5000);
    console.log(await p.evaluate(() => document.body.innerText));
  } catch (e) { console.error(String(e)); process.exitCode = 1; }
  await b.close();
})().catch(e => { console.error(e.message); process.exitCode = 1; });
