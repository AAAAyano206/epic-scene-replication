const {chromium}=require('playwright'),fs=require('fs'),path=require('path'), {pathToFileURL}=require('url');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.TEST_SHELL,headless:true,args:['--enable-unsafe-swiftshader','--use-angle=swiftshader']});
 try {
 const page=await browser.newPage({viewport:{width:1216,height:700},deviceScaleFactor:1});
 const errors=[];page.on('pageerror',e=>errors.push(e.message));page.on('console',m=>{if(m.type()==='error')errors.push(m.text())});
 const dest=path.resolve('research/2026-12-14-vehicle-splats'), d=path.resolve('.runtime/splats');
 await page.goto(pathToFileURL(dest+'/outputs/inspect.html').href);
 const views=[];
 for(const [idx,k] of [53692,62029,49559].entries()){
  if(idx)await page.locator('#tabs button').nth(idx).click();
  await page.locator('#status').filter({hasText:k.toLocaleString('en-US')+' 高斯 · 已排序'}).waitFor({timeout:8000});
  const title=await page.locator('#title').innerText();
  const before=await page.screenshot({path:d+'/web-'+idx+'.png'});
  await page.mouse.move(651,362);await page.mouse.down();await page.mouse.move(890,430,{steps:5});await page.mouse.up();
  await page.mouse.wheel(0,-120);
  await page.waitForTimeout(380);
  const after=await page.screenshot({path:d+'/web-'+idx+'b.png'});
  if(before.equals(after)) throw Error('no visible response');
  await page.locator('#reset').click();await page.waitForTimeout(190);
  views.push({title,count:k,initial:before.length,dragged:after.length});
 }
 await page.setViewportSize({width:414,height:896});
 await page.screenshot({path:d+'/web-phone.png'});
 console.log(views,errors);
 if(errors.length)throw Error(JSON.stringify(errors));
 fs.writeFileSync(dest+'/logs/inspect-test.json',JSON.stringify({browser:browser.version(),views,errors},null,2));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
