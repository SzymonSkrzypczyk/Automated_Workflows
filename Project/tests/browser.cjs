// Run against the local Compose service with Playwright available to Node.
const {chromium} = require("playwright");
const assert = require("node:assert/strict");
const path = require("node:path");
(async () => {
  const output = path.resolve(process.env.TEST_OUTPUT || "D:/Automated_Workflows/cache");
  const browser = await chromium.launch({executablePath:process.env.CHROME, downloadsPath:output});
  try {
    const page = await browser.newPage({acceptDownloads:true,viewport:{width:1440,height:1000}});
    const errors = [];
    page.setDefaultTimeout(15000);
    page.on("pageerror",err=>errors.push(err.message));
    page.on("response",r=>{if(r.status()>=400) errors.push(r.status()+" "+r.url())});
    await page.goto("http://127.0.0.1:8050");
    const show = async (label, text) => {
      if(label) await page.getByRole("link",{name:label,exact:true}).click();
      await page.getByText(text,{exact:false}).first().waitFor();
      console.log(text);
    };
    await show(null,"Latest accepted observations");
    await page.waitForSelector(".map .main-svg");
    const checkBars = async () => {
      const bars = await page.locator(".ledger .score").evaluateAll(scores =>
        scores.map(score => {
          const track = score.querySelector(".bar");
          const {x,width} = track.getBoundingClientRect();
          const {left,right} = track.firstChild.getBoundingClientRect();
          return {
            value:Number(score.querySelector("b").textContent),
            zero:x+width/2, left, right,
            tick:getComputedStyle(track,"::after").width
          };
        })
      );
      assert.equal(bars.length,9);
      for (const {value,zero,left,right,tick} of bars) {
        assert.equal(tick,"1px");
        assert.ok(Math.abs((value < 0 ? right : left)-zero) < 1);
        assert.ok(value < 0 ? left < zero : right > zero);
      }
    };
    await checkBars();
    const capture=async (name) => {
      await page.evaluate(async () => {
        await document.fonts.ready;
        await Promise.all([...document.images].map(img=>img.decode()));
      });
      await page.waitForTimeout(450);
      const issues=await page.evaluate(()=>({
        width:innerWidth, content:document.documentElement.scrollWidth,
        clipped:[...document.querySelectorAll(".ledger .scroll")].filter(el=>el.scrollWidth>el.clientWidth+1).length,
        font:getComputedStyle(document.querySelector("h1")).fontFamily
      }));
      console.log(name,issues);
      await page.screenshot({path:path.join(output,name+".png")});
    };
    await capture("overview");
    await page.emulateMedia({reducedMotion:"reduce"});
    for (const [width,height,name] of [[375,812,"mobile"],[844,390,"landscape"],[1024,768,"tablet"]]){
      await page.setViewportSize({width,height});
      await capture(name);
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth+1));
    }
    await page.setViewportSize({width:1440,height:1000});
    await page.locator(".city-name").filter({hasText:"Kraków"}).click();
    await page.locator(".scene-head h2").filter({hasText:"Kraków"}).waitFor();
    const slider=page.getByRole("slider").first();
    const box=await slider.boundingBox();
    await page.mouse.move(box.x+box.width*.52,box.y+box.height*.5);
    await page.mouse.down();
    await page.mouse.move(box.x+box.width*.7,box.y+box.height*.5,{steps:5});
    await page.mouse.up();
    assert.equal(await slider.getAttribute("aria-valuenow"),"70");
    await slider.press("Home");
    assert.equal(await slider.getAttribute("aria-valuenow"),"0");
    await slider.press("ArrowRight");
    assert.equal(await slider.getAttribute("aria-valuenow"),"5");
    await page.getByRole("button",{name:"Split",exact:true}).click();
    await page.getByRole("button",{name:"Infrared",exact:true}).click();
    await page.waitForSelector('.curtain img[src$="/cir"]');
    await page.locator('[data-tool="expand"]').first().click();
    await page.waitForSelector(".viewer.expanded");
    await page.keyboard.press("Escape");
    assert.equal(await page.locator("[data-viewer-inert]").count(),0);
    await page.locator(".viewer.expanded").waitFor({state:"detached"});
    await page.locator(".scene-files summary").first().click();
    for(const text of ["Natural PNG","Infrared PNG","NDVI PNG","GeoTIFF · 20 m"]){
      const a=page.getByText(text,{exact:true});
      if(text.startsWith("GeoTIFF") && !await a.count()) continue;
      const event=page.waitForEvent("download");
      await a.click();
      const f=await event;
      assert.equal(await f.failure(),null);
      assert.ok(f.suggestedFilename().includes("2025-06-12"));
      await f.saveAs(path.join(output,"browser-"+f.suggestedFilename()));
      console.log(f.suggestedFilename());
    }
    await page.locator(".scene-files summary").first().click();
    for (const [position,index] of [[2,"MNDWI"],[1,"NDBI"]]) {
      await page.locator("#index label").nth(position).click();
      await show(null,index+" mean");
      await checkBars();
    }
    await page.locator("#content a").first().click();
    await show(null,"Provenance");
    await show(null,"Seasonal check");
    await show("Compare","NDBI ranking");
    await page.locator("#cities .Select-value-icon").first().click();
    await show(null,"8 of 8 selected");
    const dl=page.waitForEvent("download");
    await page.locator("#download").click();
    const file=await dl;
    assert.equal(file.suggestedFilename(),"urban-cores-2025.csv");
    assert.equal(await file.failure(),null);
    const saved=path.join(output,"browser-export.csv");
    await file.saveAs(saved);
    assert.equal(require("node:fs").readFileSync(saved,"utf8").trim().split("\n").length,9);
    await show("Maps","Overlay");
    await page.waitForSelector(".gallery .viewer");
    await capture("maps");
    await page.locator("#overlay").click();
    await page.getByText("Valid pixels",{exact:true}).click();
    await page.waitForFunction(()=>document.querySelector("#content .js-plotly-plot")?.data?.length===2);
    await show("Trends","Mean surface reflectance");
    await show("Change","Common pixels");
    await page.waitForSelector("#content .heatmaplayer image");
    await page.locator(".paired [data-tool=left]").click();
    assert.equal(await page.locator(".paired .swipe-hit").getAttribute("aria-valuenow"),"100");
    await page.locator(".paired [data-tool=reset]").click();
    await page.evaluate(()=>window.scrollTo(0,0));
    await page.waitForTimeout(1000);
    await page.screenshot({path:path.join(output,"change.png")});
    await show("QC centre","Insufficient clear coverage");
    await show(null,"Routine reports");
    await page.getByText("Simulate a missing summer").click();
    await show(null,"Withhold 2025");
    assert.equal((await page.request.get("http://127.0.0.1:8050/export/report.json")).status(),200);
    await page.setViewportSize({width:375,height:812});
    await show("Overview","Latest accepted observations");
    await page.waitForTimeout(800);
    await capture("phone-index");
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth+1));
    assert.deepEqual(errors,[]);
  } finally {await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
