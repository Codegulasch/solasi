// Vorschau ohne Server: Aufgezeichnete Antworten eines echten SOLASI mit erfundenem Haus (daten.js) antworten anstelle des Add-ons.
// Parameter: ?seite=steer|status|hogs|heat|stats  ?licht=hell|dunkel  ?zeitraffer=40 (ein Tag in 40 Sekunden)  ?um=12:30
(() => {
  const D = window.DEMO_DATEN, wahl = new URLSearchParams(location.search);
  const raffer = Number(wahl.get("zeitraffer") || 0), Echt = Date, t0 = performance.now();
  // Die Uhr steht auf dem Tag der Aufzeichnung, damit „heute“ und die Verläufe zusammenpassen.
  const rec = new Echt(D._jetzt * 1000), mitternacht = new Echt(rec).setHours(0, 0, 0, 0);
  const um = /^\d\d:\d\d$/.test(wahl.get("um") || "") ? wahl.get("um").split(":") : null;
  const basis = um ? new Echt(rec).setHours(+um[0], +um[1], 0, 0) : raffer ? mitternacht + 5.5 * 36e5 : rec.getTime();
  const jetzt = () => basis + (performance.now() - t0) * (raffer ? 86400 / raffer : 1);
  class Uhr extends Echt { constructor(...a) { if (a.length) super(...a); else super(jetzt()); } static now() { return Math.floor(jetzt()); } }
  window.Date = Uhr;
  if (raffer) { const si = window.setInterval.bind(window); window.setInterval = (f, ms, ...a) => si(f, ms === 2000 ? 250 : ms, ...a); }

  // Einstellungen der Vorschau bleiben im Arbeitsspeicher, nichts wird im Browser gespeichert.
  const merk = { solasi_start: wahl.get("seite") || "steer", solasi_welcome: "1", solasi_toured: "1" };
  try {
    Storage.prototype.getItem = function (k) { return k in merk ? merk[k] : null; };
    Storage.prototype.setItem = function (k, v) { merk[k] = String(v); };
    Storage.prototype.removeItem = function (k) { delete merk[k]; };
  } catch (e) {}
  const licht = wahl.get("licht");
  const farbe = (l) => {   // erzwingt Hell oder Dunkel, unabhängig vom Gerät
    for (const blatt of document.styleSheets) for (const r of blatt.cssRules) {
      if (!r.media) continue;
      if (r._m === undefined) r._m = r.media.mediaText;
      if (r._m.includes("prefers-color-scheme")) r.media.mediaText = l === "dunkel" ? "all" : l === "hell" ? "not all" : r._m;
    }
    if (l) document.documentElement.dataset.theme = l === "dunkel" ? "dark" : "light"; else delete document.documentElement.dataset.theme;
  };

  const kopie = (x) => JSON.parse(JSON.stringify(x));
  const S = kopie(D);
  function stand() {
    const s = S.status, h = (jetzt() - mitternacht) / 36e5 % 24, x = h * 12, i = Math.floor(x) % 288, j = (i + 1) % 288, k = x % 1;
    const misch = (n) => D._tag[i][n] + (D._tag[j][n] - D._tag[i][n]) * k;
    const wackel = 1 + 0.02 * Math.sin(jetzt() / 2300);
    const pv = Math.round(misch(0) * wackel), haus = Math.round(misch(1) * wackel), soc = misch(2);
    const rest = pv - haus, akku = rest > 0 ? (soc < 98.9 ? Math.min(rest, 1600) : 0) : (soc > 15.5 ? -Math.min(-rest, 800) : 0);
    const bat = Math.round(-akku), netz = Math.round(haus - pv - bat);
    Object.assign(s, { pv_w: pv, house_w: haus, bat_w: bat, grid_w: netz, avg_soc: Math.round(soc), kwh: Math.round(soc) / 10,
      ts: new Date().toTimeString().slice(0, 8), want: bat > 30 ? "Entladen" : bat < -30 ? "Laden" : "Bereit", t_target: pv + bat,
      flows: { solar_house: Math.min(pv, haus), solar_battery: Math.max(-bat, 0), battery_house: Math.max(bat, 0), grid_house: netz } });
    (s.units || []).forEach((u, n) => {
      const a = n ? 0.38 : 0.62, usoc = Math.max(15, Math.min(99, Math.round(soc + (n ? -6 : 4))));
      Object.assign(u, { pv: Math.round(pv * a), bat: Math.round(bat * a), ac: Math.round((pv + bat) * a), real: Math.round((pv + bat) * a), soc: usoc, set: Math.round((pv + bat) * a), plan: Math.round((pv + bat) * a), dir: "discharge", kwh: Math.round(usoc / 2) / 10 });
    });
    (s.mode_effect && s.mode_effect.units || []).forEach((m, n) => { if (s.units[n]) m.soc = s.units[n].soc; });
    const ph = s.phases && s.phases.phases;
    if (ph) Object.entries({ L1: 0.46, L2: 0.31, L3: 0.23 }).forEach(([p, a]) => { if (ph[p]) ph[p].w = Math.round(haus * a); });
    const f = s.phases && s.phases.fuse;
    if (f && f.loads) { Object.keys(f.loads).forEach((p) => { f.loads[p] = Math.round(ph[p].w / 23) / 10; }); f.a = f.loads[f.phase]; f.pct = Math.round(f.a / 35 * 100); s.phases.loads = { ...f.loads }; }
    return s;
  }

  function antwort(u, o) {
    const url = new URL(u, "http://demo/"), pfad = url.pathname.replace(/^.*\/api\//, "").replace(/^\/api\//, ""), q = url.searchParams;
    const post = o && o.method && o.method !== "GET";
    let body = {};
    try { body = JSON.parse((o && o.body) || "{}"); } catch (e) {}
    if (post) {
      if (pfad === "config") { S.config = body; return { ok: true }; }
      if (pfad === "modules") { S.config.modules = body; return { ok: true, modules: body }; }
      if (pfad === "kill" || pfad === "resume") { S.status.safety = { state: pfad === "kill" ? "stopped" : "active", reason: pfad === "kill" ? "Von Hand gestoppt" : "", since: null, source: "manual" }; return { ok: true }; }
      if (pfad === "goals/mode") { const m = (S.goals.modes || []).find((x) => x.id === body.id) || {}; Object.assign(S.status, { mode_id: m.id, mode_name: m.name, mode_icon: m.icon }); S.goals.mode = m.id; return { ok: true, ...S.goals }; }
      if (pfad === "heat/room") { const r = S.heat.rooms.find((x) => x.id === body.id); if (r) { if (body.temp != null) r.target = body.temp; if (body.mode) { r.mode = body.mode; r.boost_left = body.mode === "boost" ? 30 : 0; } r.heating = r.mode !== "off" && r.cur < r.target; } return { ok: true, ...S.heat }; }
      if (pfad === "heat/scene") { S.heat.house = { mode: body.scene, until: body.until || null, offset: 0 }; return { ok: true, ...S.heat }; }
      if (pfad === "heat/offset") { S.heat.house.offset = body.offset; return { ok: true, ...S.heat }; }
      return { ok: false, error: "In der Vorschau nicht möglich" };
    }
    if (pfad === "status") return stand();
    if (pfad === "stats") return S["stats?days=" + (q.get("days") || 30)] || S["stats?days=30"];
    if (pfad === "heat/trace") return S["heat/trace?hours=24" + (q.get("room") ? "&room=" + q.get("room") : "")];
    if (pfad === "heat/stats") return S["heat/stats?days=30"];
    if (pfad === "heat/power") return S["heat/power?source=oel&hours=6"];
    if (pfad === "hogs/curve") return S["hogs/curve?dev=" + q.get("dev")] || S["hogs/curve?dev=kuehl"];
    return S[pfad] || { ok: false, error: "In der Vorschau nicht vorhanden" };
  }
  window.fetch = async (u, o) => { const a = antwort(String(u), o); return new Response(JSON.stringify(kopie(a)), { status: 200, headers: { "Content-Type": "application/json" } }); };

  addEventListener("DOMContentLoaded", () => {
    farbe(licht);
    const stil = document.createElement("style");
    stil.textContent = "#savebar{display:none!important}.uhr{position:fixed;right:16px;bottom:16px;z-index:99;background:#1b1d22;color:#fff;border-radius:999px;padding:8px 18px;font:700 18px system-ui;font-variant-numeric:tabular-nums;box-shadow:0 6px 20px rgba(0,0,0,.25)}";
    document.head.append(stil);
    if (raffer) {   // im Zeitraffer läuft unten die Uhrzeit mit
      const uhr = document.createElement("div"); uhr.className = "uhr"; document.body.append(uhr);
      (function tick() { const d = new Date(); uhr.textContent = String(d.getHours()).padStart(2, "0") + ":" + String(Math.floor(d.getMinutes() / 10) * 10).padStart(2, "0") + " Uhr"; requestAnimationFrame(tick); })();
    }
  });
  addEventListener("message", (e) => {
    if (e.source !== window.parent) return;
    if (e.data.seite && typeof window.showPage === "function") { window.showPage(e.data.seite); window.scrollTo(0, 0); }
    if ("licht" in e.data) farbe(e.data.licht === "auto" ? "" : e.data.licht);
  });
})();
