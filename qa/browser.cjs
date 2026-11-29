const { chromium } = require('playwright-core');
const assert = require('node:assert/strict');
const fs = require('node:fs');
(async () => {
  const out = process.env.QA_OUT || '.artifacts/browser';
  fs.mkdirSync(out,{recursive:true});
  const browser = await chromium.launch({executablePath:process.env.CHROME_BIN || '/usr/bin/google-chrome',args:['--no-sandbox']});
  const page = await browser.newPage({viewport:{width:1360,height:900}, deviceScaleFactor:1, reducedMotion:'reduce'});
  const errors=[];page.on('pageerror',err=>errors.push(err.message));
  await page.goto(process.env.BENCH_URL || 'http://127.0.0.1:8123/');
  await page.locator('.lane').first().waitFor();
  await page.screenshot({path:out+'/desktop.png'});
  assert.equal(await page.locator('#scenario option').count(),6);
  assert.deepEqual(await page.locator('.count').allTextContents(),['0 / 12 accepted','8 / 12 accepted']);
  await page.getByRole('button',{name:'Play replay'}).click();
  await page.getByRole('button',{name:'Pause'}).waitFor();
  await page.keyboard.press('Escape');
  await page.getByRole('button',{name:'Play replay'}).waitFor();
  const go = async v=>{await page.locator('#tick').fill(String(v));};
  const cropBench = async name=>{await page.locator('.bench').screenshot({path:out+'/'+name+'.png'});};
  await go(0);
  for(let i=0;i<=20;i++){await go(i);await cropBench('tick-'+String(i).padStart(2,'0'));}
  await go(15);
  await page.locator('#ledger summary').click();
  assert(await page.locator('#receipt-body tr').count()>10);
  await page.locator('#ledger').scrollIntoViewIfNeeded();
  await page.screenshot({path:out+'/ledger.png'});
  await page.locator('#ledger summary').click();
  await page.locator('#scenario').selectOption('global pause');
  assert.deepEqual(await page.locator('.count').allTextContents(),['1 / 12 accepted','1 / 12 accepted']);
  await cropBench('global');
  for(const opt of await page.locator('#scenario option').evaluateAll(nodes=>nodes.map(n=>n.value))){
    await page.locator('#scenario').selectOption(opt); 
    const max=Number(await page.locator('#tick').getAttribute('max'));await go(max);
    assert.deepEqual(await page.locator('.count').allTextContents(),['12 / 12 accepted','12 / 12 accepted']);
  }
  await page.locator('#results').screenshot({path:out+'/results.png'});
  await page.locator('#results summary').click();await page.locator('#breakdown').screenshot({path:out+'/breakdown.png'});
  await page.locator('#theme').click();assert.equal(await page.locator('html').getAttribute('data-theme'),'dark');
  await page.setViewportSize({width:390,height:844});await page.locator('#scenario').selectOption('long local pause');
  await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:out+'/mobile.png',fullPage:true});
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),'mobile horizontal overflow');
  assert.deepEqual(errors,[]);
  console.log('PASS desktop and mobile, initial trace, play/pause, scrub, all six scenario endpoints, receipts, breakdown, theme, browser errors');
  await browser.close();
})().catch(e=>{console.error(e);process.exit(1);});
