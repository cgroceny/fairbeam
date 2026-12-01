// Actual Start-screen transmission-line flow. No solver, user project or OS profile changes.
import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
import { join } from "node:path";
import { tmpdir } from "node:os";
import puppeteer from "puppeteer-core";
import { chromePath, startStack } from "./scenarios/stack.mjs";
import { launchWithEvidence } from "./scenarios/launch-evidence.mjs";
import { TRANSMISSION_LINE_KINDS, analyzeTransmissionLine } from "../src/lib/transmissionLine.ts";

const screenshots = process.env.FAIRBEAM_SCREENSHOT_DIR;
if (screenshots) await mkdir(screenshots, { recursive: true });
const stack = await startStack({ niceSolver: false });
let browser;
const near = (a, b, tolerance = 1e-7) => assert.ok(Math.abs(a - b) <= tolerance * Math.max(1, Math.abs(b)), `${a} differs from ${b}`);
try {
  browser = await launchWithEvidence(puppeteer, { executablePath: await chromePath(), headless: true,
    args: ["--no-sandbox", "--disable-dev-shm-usage"], timeout: 30000 },
  { directory: screenshots ?? join(tmpdir(), "fairbeam-transmission-line-browser"), stack });
  for (const language of ["en", "tr"]) {
    const context = await browser.createBrowserContext();
    const page = await context.newPage();
    const pageErrors = []; page.on("pageerror", error => pageErrors.push(error.message));
    await page.evaluateOnNewDocument(lang => localStorage.setItem("fairbeam.generalSettings", JSON.stringify({ language: lang })), language);
    await page.setViewport({ width: 1440, height: 1000 });
    await page.goto(stack.url, { waitUntil: "domcontentloaded", timeout: 45000 });
    await page.waitForSelector(".txline-calculator summary", { visible: true, timeout: 45000 });
    await page.focus(".txline-calculator summary"); await page.keyboard.press("Enter");
    await page.waitForSelector("#txline-kind", { visible: true });
    const fill = async (name, value) => {
      const selector = `#txline-${name}`;
      await page.focus(selector);
      const modifier = process.platform === "darwin" ? "Meta" : "Control";
      await page.keyboard.down(modifier); await page.keyboard.press("KeyA"); await page.keyboard.up(modifier);
      await page.keyboard.press("Backspace");
      for (const key of value) {
        await page.keyboard.type(key);
        assert.equal(await page.$eval(selector, input => input === document.activeElement), true, `focus retained in ${name}/${language}`);
      }
    };
    const input = () => page.evaluate(() => {
      const number = key => Number(document.getElementById(`txline-${key}`).value);
      const kind = document.getElementById("txline-kind").value;
      return { kind, epsilonR: number("epsilonR"), heightMm: number("heightMm"), widthMm: number("widthMm"),
        gapMm: document.getElementById("txline-gapMm") ? number("gapMm") : 0,
        frequencyGHz: number("frequencyGHz"), lengthMm: number("lengthMm") };
    });
    const target = name => page.$eval(`#txline-${name}`, el => Number(el.value));
    const error = () => page.$eval("#txline-error", el => el.textContent.trim());

    // Typing, intermediate invalid values and locale normalization never recreate the field.
    await fill("widthMm", "0");
    assert.equal(await page.$('[data-testid="txline-impedance"]'), null);
    assert.notEqual(await error(), "");
    await fill("widthMm", "3,1");
    assert.equal(await page.$eval("#txline-widthMm", el => el.value), "3.1");
    await fill("lengthMm", "30");
    const expected = analyzeTransmissionLine(await input()); assert.equal(expected.ok, true);
    await page.click('[data-testid="txline-analyze"]');
    near(await target("targetImpedanceOhm"), expected.impedanceOhm);
    near(await target("targetPhaseDeg"), expected.phaseDeg);

    for (const kind of TRANSMISSION_LINE_KINDS) {
      await page.focus("#txline-kind"); await page.select("#txline-kind", kind);
      assert.equal(await error(), "", `valid ${kind} example/${language}`);
      assert.equal(await page.$eval("#txline-kind", el => el === document.activeElement), true, "line selection remains focused");
      const before = await input(), beforeResult = analyzeTransmissionLine(before);
      assert.equal(beforeResult.ok, true);
      near(await target("targetImpedanceOhm"), beforeResult.impedanceOhm);
      await fill("targetPhaseDeg", "90");
      await page.click('[data-testid="txline-synthesize"]');
      assert.equal(await error(), "", `synthesis ${kind}/${language}`);
      const after = await input(), afterResult = analyzeTransmissionLine(after);
      assert.equal(afterResult.ok, true);
      for (const held of ["kind", "epsilonR", "heightMm", "gapMm", "frequencyGHz"]) assert.equal(after[held], before[held], `${held} held for ${kind}`);
      near(afterResult.phaseDeg, 90); near(afterResult.impedanceOhm, beforeResult.impedanceOhm);
      // Invalid targets leave the accepted geometry intact and expose an actionable error.
      await fill("targetImpedanceOhm", "-1");
      await page.click('[data-testid="txline-synthesize"]');
      assert.notEqual(await error(), "");
      assert.deepEqual(await input(), after);
      await page.click('[data-testid="txline-analyze"]');
      assert.equal(await error(), "");
    }
    // Slotline has its own material admission, not a CPW fallback.
    await fill("epsilonR", "4.3");
    assert.notEqual(await error(), "");
    assert.equal(await page.$('[data-testid="txline-impedance"]'), null);
    assert.equal(await page.$eval("#txline-epsilonR", el => el.getAttribute("aria-invalid")), "true");
    await page.click(".txline-heading button");
    assert.equal(await error(), "");

    // Synthesis must leave the exact held input strings untouched, including more
    // precision than the result readouts display and user-entered trailing zeros.
    await page.select("#txline-kind", "cpw");
    const heldInputs = { epsilonR: "4.300000000000123", heightMm: "1.600000000000123",
      frequencyGHz: "1.000000000000123", gapMm: "0.20000000000012300" };
    for (const [field, value] of Object.entries(heldInputs)) await fill(field, value);
    await page.click('[data-testid="txline-analyze"]');
    await fill("targetPhaseDeg", "90");
    await page.click('[data-testid="txline-synthesize"]');
    assert.equal(await error(), "");
    for (const [field, value] of Object.entries(heldInputs)) {
      assert.equal(await page.$eval(`#txline-${field}`, el => el.value), value, `held ${field} retains input precision/${language}`);
    }

    // A valid geometry simultaneously on width/height=.01 and lambda_dielectric/20
    // must survive Analyze -> Synthesize without rounded targets or dimensions.
    await page.select("#txline-kind", "microstrip");
    const boundary = { epsilonR: 4.3, heightMm: .1, widthMm: .001,
      frequencyGHz: 299.792458 / (20 * Math.sqrt(4.3) * .1), lengthMm: 1 };
    for (const [field, value] of Object.entries(boundary)) await fill(field, value.toString());
    assert.equal(await error(), "", "accepted endpoint before synthesis");
    const boundaryResult = analyzeTransmissionLine(await input());
    assert.equal(boundaryResult.ok, true);
    await page.click('[data-testid="txline-analyze"]');
    assert.equal(await target("targetImpedanceOhm"), boundaryResult.impedanceOhm, "Analyze preserves target precision");
    await fill("targetPhaseDeg", "90");
    await page.click('[data-testid="txline-synthesize"]');
    assert.equal(await error(), "", "accepted endpoint remains valid after synthesis");
    const boundaryAfter = await input(), boundarySolved = analyzeTransmissionLine(boundaryAfter);
    assert.equal(boundarySolved.ok, true);
    for (const field of ["epsilonR", "heightMm", "frequencyGHz"]) assert.equal(boundaryAfter[field], boundary[field]);
    near(boundarySolved.phaseDeg, 90);
    near(boundaryAfter.widthMm, boundary.widthMm);
    await page.select("#txline-kind", "slotline");

    for (const width of [1440, 390]) {
      await page.setViewport({ width, height: 1000 });
      await page.evaluate(() => document.fonts.ready);
      const bounds = await page.$eval(".txline-calculator", el => ({ client: el.clientWidth, scroll: el.scrollWidth }));
      assert.ok(bounds.scroll <= bounds.client + 1, `no horizontal calculator overflow at ${width}/${language}`);
      assert.equal(await page.$$eval(".txline-calculator input, .txline-calculator select", elements => elements.every(el => el.labels?.length && el.getBoundingClientRect().width > 0)), true, "all fields have visible labels");
      assert.equal(await page.$eval(".txline-calculator", el => /txline\.[a-z]/.test(el.textContent)), false, "no untranslated keys");
      if (width === 390) {
        // Start lives in a scrolling .home container. An element screenshot taller than
        // that container can contain blank clipping, so inspect the actual viewport.
        const reveal = async (selector, block = "center") => {
          await page.$eval(selector, (el, align) => el.scrollIntoView({ block: align, inline: "nearest", behavior: "instant" }), block);
          await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
          const visible = await page.$eval(selector, el => {
            const r = el.getBoundingClientRect();
            let top = 0, bottom = innerHeight, left = 0, right = innerWidth;
            for (let p = el.parentElement; p; p = p.parentElement) {
              const css = getComputedStyle(p), box = p.getBoundingClientRect();
              if (/(auto|scroll|hidden|clip)/.test(css.overflowY)) {
                top = Math.max(top, box.top + p.clientTop);
                bottom = Math.min(bottom, box.top + p.clientTop + p.clientHeight);
              }
              if (/(auto|scroll|hidden|clip)/.test(css.overflowX)) {
                left = Math.max(left, box.left + p.clientLeft);
                right = Math.min(right, box.left + p.clientLeft + p.clientWidth);
              }
            }
            const hit = document.elementFromPoint((r.left + r.right) / 2, (r.top + r.bottom) / 2);
            return { fits: r.width > 0 && r.height > 0 && r.top >= top - 1 && r.bottom <= bottom + 1
              && r.left >= left - 1 && r.right <= right + 1, hit: !!hit && el.contains(hit) };
          });
          assert.deepEqual(visible, { fits: true, hit: true }, `${selector} can be scrolled fully into view at ${width}/${language}`);
        };
        await reveal(".txline-calculator > summary", "start");
        if (screenshots) await page.screenshot({ path: join(screenshots, `txline-${language}-${width}-top.png`) });
        await reveal(".txline-section");
        await reveal(".txline-output");
        await reveal(".txline-scope > p:last-child", "end");
        if (screenshots) await page.screenshot({ path: join(screenshots, `txline-${language}-${width}-bottom.png`) });
      } else if (screenshots) {
        await (await page.$(".txline-calculator")).screenshot({ path: join(screenshots, `txline-${language}-${width}.png`) });
      }
    }
    assert.deepEqual(pageErrors, []);
    await context.close();
  }
  console.log("transmission-line browser: EN/TR, five models, analysis/synthesis, fixed inputs, focus, error recovery, model admission, 1440/390 layouts PASS");
} finally { await browser?.close(); await stack.stop(); }
