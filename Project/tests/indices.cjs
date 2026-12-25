// Compare the live Dash controls and Plotly traces with the verified baseline.
const assert = require("node:assert/strict");
const {chromium} = require("playwright");
const {observations, years, pairs} = require("../snapshot/report.json");
const indices = ["NDVI", "NDBI", "MNDWI"];
const cities = [...new Set(observations.map(r => r.city))];
const origin = "http://127.0.0.1:8050";

(async () => {
  const browser = await chromium.launch({executablePath: process.env.CHROME});
  try {
    const page = await browser.newPage({viewport: {width: 1366, height: 900}});
    page.setDefaultTimeout(12000);
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    page.on("response", r => {
      if (r.status() >= 400) errors.push(r.status() + " " + r.url());
    });
    const selectIndex = name => page.locator("#index label").nth(indices.indexOf(name)).click();
    const select = async (id, value) => {
      await page.locator("#" + id + " .Select-control").click();
      await page.locator("#" + id + " .VirtualizedSelectOption")
        .filter({hasText: String(value)}).click();
    };
    const navigate = label => page.getByRole("link", {name:label, exact:true}).click();
    await page.goto(origin + "/compare");
    await page.getByText("NDVI ranking").waitFor();
    await page.waitForSelector(".legendtext");
    await page.evaluate(() => document.fonts.ready);
    const clipped = await page.locator(".legend").first().evaluate(g => {
      const bounds = g.querySelector(".bg").getBoundingClientRect();
      return [...g.querySelectorAll(".legendtext")]
        .filter(t => t.getBoundingClientRect().right > bounds.right + 1)
        .map(t => t.textContent);
    });
    assert.deepEqual(clipped, [], "Clipped comparison legend");
    for (const year of [...years].reverse()) {
      if (year !== years.at(-1)) await select("year", year);
      for (const name of indices) {
        await selectIndex(name);
        const rows = observations.filter(r => r.year === year)
          .sort((a,b) => b.stats[name].mean - a.stats[name].mean);
        const names = rows.map(r => r.city);
        await page.waitForFunction(({name,year,first}) => {
          const plots = document.querySelectorAll("#content .js-plotly-plot");
          const url = document.querySelector("#download").href;
          return document.querySelector("#content").innerText.includes(name + " ranking")
            && document.querySelector("tbody")?.innerText.includes(year + "-")
            && url.includes("index=" + name) && url.includes("year=" + year)
            && plots[1]?.data?.[0]?.y?.[0] === first;
        }, {name,year,first:names[0]});
        const table = await page.locator("#content tbody tr").evaluateAll(trs =>
          trs.map(tr => Array.from(tr.cells, td => td.innerText)));
        assert.deepEqual(table.map(t => t[0]), names);
        rows.forEach((r, i) => {
          const t = table[i], stats = r.stats[name];
          assert.equal(t[1], r.date + (year === 2022 ? " *" : ""));
          for (const [j,key] of ["mean","median","std"].entries()) {
            assert.equal(Number(t[j+2]), Number(stats[key].toFixed(4)));
          }
          assert.equal(Number(t[5].replaceAll(",","")), stats.n);
        });
        const [bars, heat] = await page.locator(".js-plotly-plot").evaluateAll(gs =>
          gs.map(g => ({cities:g._fullLayout.yaxis._categories, traces:g.data})));
        assert.deepEqual(bars.cities, names);
        assert.deepEqual(heat.cities, names);
        assert.deepEqual(heat.traces[0].x, indices);
        assert.deepEqual(heat.traces[0].z, rows.map(r => indices.map(k => r.stats[k].mean)));
        for (const k of indices) {
          assert.deepEqual(bars.traces.find(t => t.name === k).x, rows.map(r => r.stats[k].mean));
        }
        const csv = await page.request.get(await page.locator("#download").evaluate(a => a.href));
        const [header,...lines] = (await csv.text()).trim().split(/\r?\n/).map(line => line.split(","));
        assert.deepEqual(lines.map(line => line[0]), names);
        for (const k of indices) {
          assert.deepEqual(lines.map(line => Number(line[header.indexOf(k)])), rows.map(r => r.stats[k].mean));
        }
      }
      console.log(year, "rankings, grouped bars, heatmaps and CSV verified");
    }

    await navigate("Trends");
    for (const name of ["MNDWI", "NDBI", "NDVI"]) {
      await selectIndex(name);
      const expected = cities.map(city => observations.filter(r => r.city === city).map(r => r.stats[name].mean));
      await page.waitForFunction(first => document.querySelector(".js-plotly-plot")?.data?.[0].y[0] === first, expected[0][0]);
      const trends = await page.locator(".js-plotly-plot").first().evaluate(g => g.data.map(t => t.y));
      assert.deepEqual(trends, expected);
    }
    console.log("All index trend points verified");

    await navigate("Maps");
    await select("year", 2025);
    for (const name of indices) {
      await selectIndex(name);
      await page.waitForFunction(name => {
        const imgs = document.querySelectorAll(".gallery .stage > img");
        return imgs.length === 9 && [...imgs].every(im => im.src.endsWith("/"+name) && im.naturalWidth);
      }, name);
      const links = await page.locator(".gallery .scene").evaluateAll(scenes => scenes.map(s =>
        [s.querySelector("h2").innerText, s.querySelector(".stage > img").getAttribute("src"),
         s.querySelectorAll(".scene-files a")[2].getAttribute("href")]));
      assert.deepEqual(links, observations.filter(r => r.year === 2025).map(r => {
        const path = "/scene/" + r.attempt + "/" + name;
        return [r.city, path, path + "?download=1"];
      }));
    }
    console.log("All nine satellite viewers and index export links verified");
    for (const [label, overlay] of [["Index only", null], ["Scene classes", "scl"], ["Valid pixels", "valid"]]) {
      await select("overlay", label);
      for (const name of ["NDBI", "MNDWI"]) {
        await selectIndex(name);
        await page.waitForFunction(({name, overlay}) => {
          const plots = [...document.querySelectorAll("#content .js-plotly-plot")];
          return plots.length === 9 && plots.every(g =>
            g.data?.[0]?.hovertemplate?.startsWith(name) &&
            g.data[0].zmin === -1 && g.data[0].zmax === 1 &&
            (overlay ? g.data[1]?.hovertemplate?.startsWith(overlay) : g.data.length === 1));
        }, {name, overlay});
      }
    }
    console.log("Index layers, shared scales and both overlays verified");

    await navigate("Change");
    await page.getByText("Common pixels", {exact:true}).waitFor();
    for (const city of cities) {
      await select("city", city);
      await page.getByText(city + " · satellite comparison").waitFor();
      const pair = pairs.find(p => p.city === city && p.base === 2020 && p.target === 2025);
      for (const name of ["NDBI", "MNDWI", "NDVI"]) {
        await selectIndex(name);
        await page.getByText(name + " · target minus baseline").waitFor();
        const m = pair.stats[name];
        await page.waitForFunction(hist => {
          const graphs = document.querySelectorAll(".js-plotly-plot");
          return JSON.stringify(graphs[3]?.data?.[0].y) === JSON.stringify(hist);
        }, m.hist);
        const values = await page.locator(".metric strong").allInnerTexts();
        assert.equal(Number(values[0]), Number(m.mean.toFixed(4)));
        assert.equal(Number(values[1].replaceAll(",","")), m.n);
        assert.equal(Number(values[3]), Number(m.median.toFixed(4)));
      }
    }
    console.log("All 27 baseline change summaries and histograms verified");
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
})().catch(err => {console.error(err); process.exitCode = 1;});
