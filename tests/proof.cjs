const {chromium}=require('playwright');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try {
 const page=await browser.newPage({viewport:{width:1366,height:850}});
 page.on('pageerror',err=>{throw err});
 await page.goto(require('node:url').pathToFileURL(process.argv[2]).href);
 await page.evaluate(async()=>{await document.fonts.ready});
 assert.equal(await page.evaluate(()=>[...document.fonts].filter(f=>f.status==='loaded').length),12);
 assert.equal(await page.locator('.sample').count(),6);
 await page.screenshot({path:'proof-shot.png'});
 await page.getByText('Greek',{exact:true}).click();
 assert.equal(await page.locator('#elTable tbody tr').count(),6);
 assert.match(await page.locator('#copy').inputValue(),/θερμότητα/);
 await page.getByText('Curves',{exact:true}).click();
 assert.match(await page.locator('#copy').inputValue(),/σ ω ώ/);
 await page.getByText('Clearance',{exact:true}).click();
 await page.locator('#noKern').click();
 assert.equal(await page.locator('.sample').first().evaluate(el=>getComputedStyle(el).fontKerning),'none');
 await page.locator('#noKern').click();
 await page.getByText('NFC / NFD',{exact:true}).click();
 const [nfc,nfd]=(await page.locator('#copy').inputValue()).split('\n');
 assert.notEqual(nfc,nfd);
 assert.equal(nfc,nfd.normalize('NFC'));
 await page.getByText('Equations',{exact:true}).click();
 assert.match(await page.locator('#copy').inputValue(),/Ψ/);
 await page.locator('#elTable button').first().click();
 assert.equal((await page.locator('#copy').inputValue()).length,2);
 await page.locator('#reset').click();
 await page.getByText('Joins',{exact:true}).click();
 await page.locator('#italic').click();
 await page.locator('#weight').selectOption('2');
 await page.getByText('Overlay',{exact:true}).click();
 assert.equal(await page.locator('.sample div').count(),2);
 await page.locator('#copy').fill('Őrmező ⌀16');
 assert.equal(await page.locator('.sample div').first().textContent(),'Őrmező ⌀16');
 await page.getByText('Switch',{exact:true}).click();
 await page.locator('#swap').click();
 assert.equal(await page.locator('.sample div').evaluate(el=>el.style.fontFamily),'proof1');
 await page.locator('#reset').click();
 await page.setViewportSize({width:390,height:844});
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),390);
 await page.locator('#numbers button').first().click();
 assert.equal(await page.locator('#copy').inputValue(),'n');
 console.log('Passed desktop, mobile, font loading, input, overlay, switch, reset, join inspection.');
 } finally {await browser.close()}
})()
