// Click every control on the three built pages, on a desktop and a phone, in both themes.
// Usage, after python3 build/build_page.py:   node scripts/check_pages.js
// Needs playwright-core (set PLAYWRIGHT to its folder) and Chromium (set CHROMIUM). Exit 1 = problem.
const { chromium } = require(process.env.PLAYWRIGHT || '/home/manolo/jade-glade-v2/src/node_modules/playwright-core');
const base = 'file://' + require('path').resolve(__dirname, '..', 'site');
let failed = 0;
(async()=>{const b=await chromium.launch({executablePath:process.env.CHROMIUM||'/usr/bin/chromium',args:['--no-sandbox']});
const run=async(path,sels,w,theme)=>{const p=await b.newPage({viewport:{width:w,height:900}});const e=[];p.on('pageerror',x=>e.push(String(x)));p.on('console',m=>m.type()==='error'&&e.push(m.text()));
await p.goto(base+path);await p.waitForTimeout(500);if(theme)await p.evaluate(()=>document.documentElement.dataset.theme='light');let n=0;
for(const s of sels){const c=await p.evaluate(async s=>{let n=0;const k=document.querySelectorAll(s).length;for(let i=0;i<k;i++){const el=document.querySelectorAll(s)[i];if(el&&!el.closest('[hidden]')){el.click();n++;await new Promise(r=>setTimeout(r,25));}}return n;},s);n+=c;}
const bad=await p.evaluate(()=>{const t=document.body.innerText;return (t.match(/undefined|NaN|\[object|null%/g)||[]).slice(0,4)});
const sw=await p.evaluate(()=>[document.documentElement.scrollWidth,innerWidth]);console.log(path,w,theme?'light':'dark','clicks',n,'overflow',sw[0]>sw[1],'bad text',bad.join(',')||'none','errors',e.slice(0,2).join('|')||'none');if(e.length||bad.length||sw[0]>sw[1]||!n)failed++;await p.close();};
const F=['#winseg button','#modeseg button','#idxseg button','#gapseg button','#chips button','#winseg button'],H=['#mtabs .tab','#mmetric button','#mtax button','#mzoom button','#mx th[data-c]','#mx td.pn','#ptabs .tab','#taxseg button','#vchips .chip'],A=['#fkind button','#fopen button','#fmodels button','#factive button','#metric button','#rscale button','#bview button','.nt'];
await Promise.all([[`/index.html`,F],[`/hardware/index.html`,H],[`/harnesses/index.html`,A]].flatMap(([u,s])=>[run(u,s,1440),run(u,s,390,true)]));
console.log(failed?failed+' page(s) with problems: DO NOT PUBLISH':'pages ok');process.exitCode=failed?1:0;await b.close();})();
