// Render the document and its foldout from the same vector source.
const {chromium} = require('playwright');
const path = require('path');
const {pathToFileURL} = require('url');
const assert = require('node:assert/strict');
const dir = path.resolve(process.env.OUTPUT_DIR || path.join(__dirname, '..'));
const file = name => path.join(dir, name);
(async () => {
  const browser = await chromium.launch({executablePath:process.env.BROWSER, headless:true});
  try {
    const page = await browser.newPage({viewport:{width:1470,height:1080}});
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(pathToFileURL(file('workflow.html')).href);
    await page.evaluate(() => document.fonts.ready);
    await page.locator('#next').click();
    assert.equal(await page.locator('#status').innerText(), '2 / 22');
    await page.locator('#page2 .atlas-frame').click();
    await page.waitForFunction(() => document.querySelector('#original').naturalWidth > 0);
    await page.locator('#more').click();
    assert(await page.locator('#pan').evaluate(e => e.scrollWidth > 2*e.clientWidth));
    await page.locator('#fit').click();
    await page.locator('#closemap').click();
    await page.locator('#toc').selectOption('22');
    await page.locator('#page22 .atlas-frame').click();
    await page.waitForFunction(() => document.querySelector('#original').naturalWidth === 2160);
    await page.locator('#closemap').click();
    await page.locator('#toc').selectOption('16');
    assert.equal(await page.evaluate(async () => {
      const video = document.querySelector('video');
      video.load(); await video.play(); video.pause();
      return video.duration;
    }), 4);
    await page.locator('#dx').fill('10');
    assert.equal(await page.locator('#error').textContent(), '40.50');
    await page.locator('#dx').fill('15');
    await page.emulateMedia({media:'print'});
    const gaps = await page.locator('section:not(.atlas-page)').evaluateAll(ss =>
      ss.map(s=>s.querySelector('footer').getBoundingClientRect().top-s.querySelector('.inside').getBoundingClientRect().bottom));
    assert.equal(gaps.length, 20);
    assert(Math.min(...gaps) > 0,JSON.stringify(gaps));
    assert.deepEqual(errors, []);
    const opts={preferCSSPageSize:true, printBackground:true, tagged:true, outline:true};
    await page.pdf({...opts,path:file('workflow.pdf')});
    // Render a vector poster at twice the standard document size.
    const poster=await browser.newPage({viewport:{width:2880,height:1984}, deviceScaleFactor:2});
    const svg = require('fs').readFileSync(file('architecture.svg'),'utf8');
    await poster.setContent('<!doctype html><html lang="zh-Hans"><meta charset="utf-8"><title>电影级视频生成 · 九层制作与研究全景图</title><style>@page{size:2880px 1984px;margin:0}body{margin:0}svg{width:2880px;height:1984px;display:block}</style>'+svg+'</html>');
    await poster.evaluate(()=>document.fonts.ready);
    const overs = await poster.locator('text[data-limit]').evaluateAll(els =>
      els.filter(n=>n.getComputedTextLength()>Number(n.dataset.limit)).map(n=>n.textContent));
    assert.deepEqual(overs,[]);
    assert.equal(await poster.locator('g.operation').count(),42);
    await poster.pdf({...opts,path:file('architecture.pdf')});
    await poster.screenshot({path:file('workflow.png')});
    console.log('Checked navigation, poster zoom, 4s video, parallax, labels and page spacing.');
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
