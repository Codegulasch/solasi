// Macht die Bilder und Animationen für README und Vorschauseite aus der Demo.
// Aufruf:  npm i puppeteer-core && node tools/vorschau/bilder.cjs   (braucht Google Chrome, ffmpeg und Python mit Pillow; CHROME=… für einen anderen Pfad)
const puppeteer = require("puppeteer-core"), { execFileSync } = require("child_process"), fs = require("fs"), path = require("path"), os = require("os");
const ROOT = path.resolve(__dirname, "../.."), OUT = path.join(ROOT, "docs/bilder"), TMP = fs.mkdtempSync(path.join(os.tmpdir(), "solasi-bilder-"));
const DEMO = "file://" + path.join(ROOT, "docs/demo/index.html");
const CHROME = process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const warte = (ms) => new Promise((r) => setTimeout(r, ms));
const ffmpeg = (...a) => execFileSync("ffmpeg", ["-loglevel", "error", "-y", ...a]);

const PYTHON = process.env.PYTHON || "python3";
function film(bilder, ziel, breite, q = 72) {   // bilder: [{datei, dauer in s}]
  const liste = path.join(TMP, "liste.json");
  fs.writeFileSync(liste, JSON.stringify(bilder));
  execFileSync(PYTHON, [path.join(__dirname, "webp.py"), liste, path.join(OUT, ziel), String(breite), String(q)]);
}

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const b = await puppeteer.launch({ executablePath: CHROME, headless: true, args: ["--allow-file-access-from-files", "--hide-scrollbars"] });
  const seite = async (q, w, h, dpr) => {
    const p = await b.newPage();
    await p.setViewport({ width: w, height: h, deviceScaleFactor: dpr });
    await p.goto(DEMO + "?" + q, { waitUntil: "load" });
    await warte(2200);
    return p;
  };

  // 1. Ein Tag im Zeitraffer: nur das Energiefluss-Bild
  {
    const p = await seite("seite=steer&licht=dunkel&zeitraffer=24", 1100, 1100, 1);
    const clip = await p.evaluate(() => {
      const svg = [...document.querySelectorAll("#p-steer svg")].sort((a, c) => c.getBoundingClientRect().width - a.getBoundingClientRect().width)[0];
      const k = svg.closest(".hero, .card").getBoundingClientRect();
      return { x: k.x, y: k.y, width: k.width, height: k.height };
    });
    await p.addStyleTag({ content: ".uhr{display:none}" });
    await p.evaluate((c) => { const u = document.querySelector(".uhr"); u.style.cssText = `display:block;right:auto;bottom:auto;left:${c.x + c.width - 130}px;top:${c.y + 16}px`; }, clip);
    const bilder = [], start = Date.now();
    let vorher = start;
    while (Date.now() - start < 24000) {
      const datei = path.join(TMP, `tag${bilder.length}.png`);
      await p.screenshot({ path: datei, clip });
      await warte(60);
      const t = Date.now();
      bilder.push({ datei, dauer: (t - vorher) / 1000 });
      vorher = t;
    }
    film(bilder, "tag.webp", 900, 68);
    await p.close();
  }

  // 2. Handybilder hell und dunkel
  const HANDY = { start: "steer", speicher: "status", verlauf: "stats", geraete: "hogs", waerme: "heat" };
  for (const licht of ["hell", "dunkel"]) {
    for (const [name, s] of Object.entries(HANDY)) {
      const p = await seite(`seite=${s}&licht=${licht}&um=12:30`, 390, 800, 2);
      // Unter die Kopfleiste scrollen, damit der Inhalt zählt
      if (name === "start") await p.evaluate(() => window.scrollTo(0, 360));
      if (name === "geraete") await p.evaluate(() => window.scrollTo(0, 340));
      await warte(600);
      const png = path.join(TMP, `${name}-${licht}.png`);
      await p.screenshot({ path: png });
      film([{ datei: png, dauer: 0 }], `${name}-${licht}.webp`, 780, 82);
      await p.close();
    }
  }

  // 3. Rundgang: die Handyseiten wischen nacheinander durch
  {
    const namen = Object.keys(HANDY), bilder = [];
    for (let i = 0; i < namen.length; i++) {
      const a = path.join(TMP, `${namen[i]}-hell.png`), z = path.join(TMP, `${namen[(i + 1) % namen.length]}-hell.png`);
      bilder.push({ datei: a, dauer: 2.2 });
      ffmpeg("-loop", "1", "-t", "1", "-i", a, "-loop", "1", "-t", "1", "-i", z, "-filter_complex", "[0:v]fps=25[a];[1:v]fps=25[b];[a][b]xfade=transition=smoothleft:duration=0.48:offset=0", "-frames:v", "12", path.join(TMP, `w${i}_%02d.png`));
      for (let f = 1; f <= 12; f++) bilder.push({ datei: path.join(TMP, `w${i}_${String(f).padStart(2, "0")}.png`), dauer: 0.04 });
    }
    film(bilder, "rundgang.webp", 390, 78);
  }

  // 4. Breites Bild fürs Teilen
  {
    const p = await seite("seite=steer&licht=hell&um=12:30", 1280, 800, 1);
    await p.screenshot({ path: path.join(OUT, "breit.png") });
    await p.close();
  }
  await b.close();
  fs.rmSync(TMP, { recursive: true, force: true });
  for (const f of fs.readdirSync(OUT)) console.log(f, Math.round(fs.statSync(path.join(OUT, f)).size / 1024), "KB");
})();
