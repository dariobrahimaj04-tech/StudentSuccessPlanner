// render_slides.js - helper for build_presentation.py (you don't run this yourself).
//
// It opens the presentation in a headless Chromium browser, takes a sharp
// picture of every slide with all of its parts showing, and saves the
// speaker notes. Python then turns those pictures into the PDF and PowerPoint.
//
// Usage: node render_slides.js <presentation url> <output folder>
// Writes: slide-01.png ... slide-NN.png and notes.json in the output folder.
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const [url, outDir] = process.argv.slice(2);

(async () => {
  const browser = await chromium.launch();
  // 1304x744 leaves room for the deck's 12px margin, so the 1280x720 slide
  // is drawn at exactly full size. deviceScaleFactor 2 = extra sharp images.
  const page = await browser.newPage({ viewport: { width: 1304, height: 744 }, deviceScaleFactor: 2 });
  // "Reduced motion" makes every number and animation show its final state at once.
  await page.emulateMedia({ reducedMotion: "reduce" });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));

  await page.goto(url + "#export-s1");
  await page.waitForLoadState("networkidle");
  await page.evaluate(() => document.fonts.ready);
  const count = await page.$$eval(".slide", (s) => s.length);
  const notes = [];

  for (let n = 1; n <= count; n++) {
    // Changing only the "#..." part doesn't reload a page, so reload it on
    // purpose; the deck reads the slide number when it starts up.
    await page.goto(url + "#export-s" + n);
    await page.reload();
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(600);
    const slide = await page.$(".slide.active");
    await slide.screenshot({ path: path.join(outDir, `slide-${String(n).padStart(2, "0")}.png`) });
    notes.push(await slide.$eval("aside.notes", (a) => a.textContent.trim()).catch(() => ""));
  }
  fs.writeFileSync(path.join(outDir, "notes.json"), JSON.stringify(notes, null, 2));
  await browser.close();
  if (errors.length) { console.error("Page errors:", errors); process.exit(1); }
  console.log(`rendered ${count} slides`);
})();
