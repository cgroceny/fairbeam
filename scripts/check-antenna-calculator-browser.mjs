// Real Start screen and download flow, isolated data/profile, no solver runs.
import assert from 'node:assert/strict';
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';
import puppeteer from 'puppeteer-core';
import { chromePath, startStack } from './scenarios/stack.mjs';

const screenshots = process.env.FAIRBEAM_SCREENSHOT_DIR;
if (screenshots) await mkdir(screenshots, { recursive: true });
const stack = await startStack();
let browser;
try {
  browser = await puppeteer.launch({ executablePath: await chromePath(), headless: true,
    args: ['--no-sandbox', '--disable-dev-shm-usage'], timeout: 30000 });
  for (const lang of ['en','tr']) {
    const context = await browser.createBrowserContext(), page = await context.newPage();
    await page.evaluateOnNewDocument(l => {
      localStorage.setItem('fairbeam.generalSettings', JSON.stringify({language:l}));
      const original = URL.createObjectURL;
      URL.createObjectURL = function(blob) { window.calculatorDownload = blob; return original.call(this,blob); };
    },lang);
    const errors=[]; page.on('pageerror',e=>errors.push(e.message));
    await page.setViewport({width:1440,height:1000});
    await page.goto(stack.url,{waitUntil:'domcontentloaded',timeout:45000});
    await page.waitForSelector('.antenna-calculator summary',{visible:true,timeout:45000});
    await page.focus('.antenna-calculator summary'); await page.keyboard.press('Enter');
    await page.waitForSelector('.antenna-calc-results',{visible:true});
    const fill = async (index,text) => {
      const fields=await page.$$('.antenna-calculator input'); await fields[index].focus();
      const modifier=process.platform==='darwin'?'Meta':'Control';
      await page.keyboard.down(modifier); await page.keyboard.press('KeyA'); await page.keyboard.up(modifier);
      await page.keyboard.press('Backspace'); if(text) await page.keyboard.type(text);
    };
    await fill(0,'0');
    assert.equal(await page.$('.antenna-calc-results'),null);
    assert.equal(await page.$eval('.antenna-calculator button',b=>b.disabled),true);
    await fill(0,'-');
    assert.equal(await page.$('.antenna-calc-results'),null);
    await fill(0,'0,3');
    assert.equal(await page.$eval('.antenna-calculator input',e=>e.value),'0.3');
    await fill(1,'1');
    assert.match(await page.$eval('.antenna-calc-results',e=>e.textContent),/499\.6541/);
    await page.click('.antenna-calculator button');
    await page.waitForFunction(()=>!!window.calculatorDownload);
    const record=JSON.parse(await page.evaluate(()=>window.calculatorDownload.text()));
    assert.equal(record.inputs.frequencyGHz,.3); assert.equal(record.simulated,false);
    assert.equal(record.inputs.shortening,1); assert.equal(record.dimensions.armMm,record.dimensions.lengthMm/2);
    await page.select('.antenna-calculator select','monopole');
    assert.match(await page.$eval('.antenna-calc-results',e=>e.textContent),/249\.827/);
    await page.select('.antenna-calculator select','patch');
    await fill(0,'2.45');
    await page.waitForFunction(()=>document.querySelectorAll('.antenna-calc-results dd').length===5);
    await fill(2,'1000');
    assert.equal(await page.$('.antenna-calc-results'),null);
    await fill(2,'1.6');
    for (const width of [1440,390]) {
      await page.setViewport({width,height:width===390?1000:1000});
      await page.evaluate(()=>document.fonts.ready);
      const bounds=await page.$eval('.antenna-calculator',e=>({width:e.clientWidth,scroll:e.scrollWidth}));
      assert.ok(bounds.scroll<=bounds.width+1,`calculator overflow at ${width}/${lang}`);
      if(screenshots) await (await page.$('.antenna-calculator')).screenshot({path:join(screenshots,`calculator-${lang}-${width}.png`)});
    }
    await page.select('.antenna-calculator select','ocf');
    await fill(0,'0.3');
    assert.match(await page.$eval('.antenna-calc-results',e=>e.textContent),/166\.5514/);
    await page.select('.antenna-calculator select','quad');
    await page.focus('.antenna-tuning summary'); await page.keyboard.press('Enter');
    await fill(2,'0.4');
    assert.equal(await page.$eval('.antenna-tuning button',b=>b.disabled),true);
    await fill(2,'0.315');
    await fill(3,'200'); await fill(4,'0');
    assert.match(await page.$eval('.antenna-tuning ul',e=>e.textContent),/100 Ω/);
    for (const width of [390,1440]) {
      await page.setViewport({width,height:1000});
      assert.ok(await page.$eval('.antenna-tuning',e=>e.scrollWidth <= e.clientWidth+1));
      if(screenshots) await (await page.$('.antenna-tuning')).screenshot({path:join(screenshots,`tuning-${lang}-${width}.png`)});
    }
    await fill(3,'50'); await fill(4,'30');
    const choices = await page.$$eval('.antenna-tuning li',items=>items.map(e=>[
      e.querySelector('strong').textContent,e.querySelector('div').textContent]));
    assert.equal(choices.length,2);
    const [label, capacitance] = choices.find(c=>!c[1].includes('→'));
    assert.equal(label,lang==='en'?'Series':'Seri');
    assert.match(capacitance,/ pF$/);
    const residual = 30 - 1/(2*Math.PI*300e6*parseFloat(capacitance)*1e-12);
    assert.ok(Math.abs(residual)/Math.hypot(100,residual) <= 1e-6);
    await fill(3,'0.001'); await fill(5,'0.001'); await fill(4,'1000000');
    assert.equal(await page.$('.antenna-tuning ul'),null);
    assert.match(await page.$eval('.antenna-tuning',e=>e.textContent),lang==='en'?/No reliable match/:/güvenilir bir uyum bulunamadı/);
    await fill(5,'50'); await fill(3,'200'); await fill(4,'0');
    await page.click('.antenna-tuning button');
    assert.equal(await page.$('.antenna-tuning ul'),null);
    assert.deepEqual(await page.$$eval('.antenna-tuning input',a=>a.slice(0,3).map(e=>e.value)),['','','']);
    assert.equal(await page.$eval('.antenna-tuning button',b=>b.disabled),true);
    assert.match(await page.$eval('.antenna-calc-results',e=>e.textContent),/1049\.274/);
    await page.click('.nec-transfer summary');
    await page.click('.nec-transfer input[type="checkbox"]');
    await page.waitForFunction(()=>!document.querySelector('[data-testid="nec-create"]').disabled);
    const transfer = page.waitForResponse(r=>new URL(r.url()).pathname==='/api/nec/transfer');
    await page.click('[data-testid="nec-create"]');
    const response = await transfer;
    assert.equal(response.status(),200);
    const {model} = await response.json();
    assert.equal(model.wires.length,4);
    assert.equal(model.frequency_ghz.length,21);
    assert.equal(model.frequency_ghz[10],.3);
    assert.ok(Math.abs(model.wires[0].end_mm[2]*8 - 299.792458/.3*1.05)<1e-9);
    const kind = lang==='en' ? 'quad' : 'ocf';
    if(kind==='ocf') await page.select('.antenna-calculator select',kind);
    const created = page.waitForResponse(r=>new URL(r.url()).pathname==='/api/designs' && r.request().method()==='POST');
    await page.click('[data-testid="antenna-create"]');
    const saved = await created;
    assert.equal(saved.status(),201);
    const {validation,design} = await saved.json();
    assert.equal(validation.valid,true);
    assert.equal(design.params.find(p=>p.key==='k').default,kind==='quad'?1.05:1);
    assert.deepEqual(errors,[]);
    await context.close();
  }
  console.log('antenna calculator browser: EN/TR, keyboard disclosure, input errors/recovery, comma normalization, five types, matching, trim, NEC sweep, new drafts, JSON export, 1440/390 widths PASS');
} finally { await browser?.close(); await stack.stop(); }
